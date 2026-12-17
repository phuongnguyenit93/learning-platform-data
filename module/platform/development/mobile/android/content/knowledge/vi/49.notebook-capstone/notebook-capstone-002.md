# Tích hợp danh sách, tìm kiếm, chỉnh sửa và lưu bản nháp

> **Chương:** Hoàn thiện sổ tay  
> **Dịch vụ:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình bằng ViewModel/luồng dữ liệu, lưu trữ Room, hỗ trợ sử dụng ngoại tuyến và chuẩn bị đồng bộ nền bằng WorkManager.  
> **Mục tiêu bài capstone:** Ghép các phần đã học thành một luồng sử dụng thực tế: **xem danh sách → tìm ghi chú → mở/chỉnh sửa → lưu bản nháp cục bộ → tiếp tục chỉnh sửa hoặc lưu chính thức → quay về danh sách**, không làm mất bản nháp đã xác nhận lưu khi Activity tái tạo hoặc process kết thúc.

## 1. Kết quả cần đạt

Hoàn thành bài này, người học có thể:

1. Thiết kế **nguồn sự thật trong Room** cho ghi chú đã lưu và bản nháp đang soạn, phân biệt nội dung đang hiện trên TextField với nội dung đã commit vào SQLite.
2. Biểu diễn danh sách **gồm cả ghi chú chính thức và bản nháp chưa xuất bản**, có nhãn nhận diện, cập nhật tự động từ Room Flow sau khi chỉnh sửa.
3. Lọc danh sách theo tiêu đề/nội dung bằng một ô **Search** trong Jetpack Compose; tránh tạo network request khi người dùng gõ hoặc Composable recompose.
4. Mở đúng ghi chú bằng **noteId** qua Navigation Compose, không chuyền toàn bộ nội dung ghi chú dài trong route.
5. Dùng **ViewModel + StateFlow** làm owner của trạng thái hiển thị/editor, xử lý loading, lỗi, lưu, xung đột sửa đổi và nút Back.
6. Tạo bản nháp mới có **ID bền**, hỗ trợ quay lại danh sách rồi mở tiếp; với ghi chú cũ, bản nháp được lưu **tách khỏi bản đã xuất bản**.
7. Thực hiện **Lưu bản nháp** và **Lưu ghi chú** bằng Room transaction, cập nhật revision để phát hiện thao tác cũ ghi đè dữ liệu mới.
8. Khi lưu chính thức, tạo một operation trong **Room outbox trong cùng transaction** để WorkManager có thể đồng bộ ngoại tuyến về sau.
9. Phân biệt thông báo **“Thay đổi chưa lưu”**, **“Đã lưu bản nháp trên thiết bị”**, **“Đã lưu ghi chú trên thiết bị, chờ đồng bộ”** và **“Đã đồng bộ”**.
10. Viết unit, Room instrumented và Compose UI tests cho tạo mới, tìm, sửa, lưu/khôi phục bản nháp, xung đột, process recreation và tài khoản A/B.

**Tiêu chí quan trọng:** Một thao tác được coi là **đã lưu bản nháp** chỉ khi transaction SQLite đã thành công. Giá trị hiện trong TextField nhưng chỉ nằm trong RAM/StateFlow **chưa phải bản nháp bền**; không được hiển thị thông điệp đã lưu trước khi Repository xác nhận commit.

## 2. Bài toán và dữ liệu giả định

Ta xây một ứng dụng thử nghiệm **Offline Notebook**. Người dùng đã đăng nhập vào tài khoản A; danh sách có ghi chú đã lưu và một số bản nháp.

| Thuộc tính | Dữ kiện mẫu |
| --- | --- |
| accountId | **acct-A** |
| Ghi chú có sẵn | **note-42** |
| Tiêu đề đã lưu | **Kế hoạch học Compose** |
| Nội dung đã lưu | **Ôn StateFlow và Room** |
| Revision local đã lưu | **7** |
| Phiên bản server đã biết | **6** (chỉ để minh họa nghĩa vụ sync) |
| Người dùng sửa nháp | Tiêu đề thành **Kế hoạch Compose tuần này** |
| Search query | **compose** |
| Bản nháp mới | UUID sinh trong ứng dụng, chưa có row chính thức |
| Database | **offline_notebook.db** |
| Điều kiện mạng | Có thể **offline hoàn toàn** |

**Lưu ý về phạm vi:** Đây là **fixture học tập**, không phải trạng thái thực của một dự án hay tài khoản. Các ví dụ độc lập bên dưới không tự cộng dồn revision, dữ liệu hay số lần thử; khi cần chuỗi trạng thái, bài sẽ ghi rõ theo mốc T0, T1, T2.

### 2.1. Luồng người dùng phải hoạt động

~~~text
[Danh sách ghi chú]
   ├── Search "compose" → lọc các thẻ hiện có
   ├── Chạm note-42 → [Editor note-42]
   │      ├── Sửa tiêu đề / nội dung
   │      ├── Lưu bản nháp → Room note_drafts
   │      ├── Back → danh sách thấy nhãn "Bản nháp"
   │      ├── Mở lại → hiện đúng nội dung nháp
   │      └── Lưu ghi chú → Room notes + sync_outbox,
   │                            xóa draft trong cùng transaction
   │
   └── Nhấn Tạo mới → sinh ID và draft rỗng trong Room
          ├── Soạn → Lưu bản nháp → có thể mở lại
          ├── Lưu ghi chú → notes + outbox
          └── Bỏ bản nháp → xóa draft theo lựa chọn rõ ràng
~~~

**Chưa cần Internet để hoàn thành luồng này.** HTTP/WorkManager là bước sau khi ghi chú đã commit; nếu mạng mất, editor vẫn phải báo lưu cục bộ thành công và danh sách vẫn cập nhật.

### 2.2. Ba khái niệm “đã lưu” không giống nhau

| Trạng thái | Vị trí dữ liệu | Người dùng nên thấy |
| --- | --- | --- |
| **Chưa lưu thay đổi mới** | TextField/ViewModel, có thể chỉ trong RAM | **Thay đổi chưa lưu**; Back cần xử lý rõ. |
| **Đã lưu bản nháp** | Row **note_drafts** đã commit trong Room | **Bản nháp trên thiết bị**; mở lại tiếp tục chỉnh sửa. |
| **Đã lưu ghi chú** | Row **notes** + outbox đã commit, draft tương ứng đã xóa | **Đã lưu trên thiết bị, chờ đồng bộ** nếu server chưa ACK. |
| **Đã đồng bộ** | Server ACK hợp lệ, Room đã cập nhật trạng thái | **Đã đồng bộ** theo đúng phiên bản của note. |

**Cấm lẫn nhãn:** Nút **Lưu bản nháp** không có nghĩa server đã nhận nội dung. Nút **Lưu ghi chú** hoàn tất local transaction cũng chưa phải server ACK. WorkInfo.SUCCEEDED không tự động có nghĩa tất cả note đã đồng bộ.

### 2.3. User stories và acceptance criteria

| Mã | User story | Điều kiện nghiệm thu |
| --- | --- | --- |
| US-01 | Tôi xem ghi chú gần cập nhật nhất. | Danh sách theo updatedAt/savedAt mới nhất, key ổn định, tự cập nhật khi Room đổi. |
| US-02 | Tôi tìm theo chữ trong title/body. | Query rỗng hiển thị tất cả; kết quả không trộn tài khoản, không gọi HTTP. |
| US-03 | Tôi mở một ghi chú. | Đúng noteId, đúng account; loading và not found có UI. |
| US-04 | Tôi sửa và lưu bản nháp. | Chỉ báo “Đã lưu bản nháp” **sau** Room commit; quay lại vẫn thấy nháp. |
| US-05 | Tôi sửa nháp rồi nhấn Back. | Có lựa chọn lưu nháp / bỏ thay đổi mới / tiếp tục chỉnh sửa. |
| US-06 | Tôi mở lại bản nháp sau process recreation. | Nội dung **đã commit** được nạp từ Room, không dựa vào ViewModel RAM. |
| US-07 | Tôi nhấn Lưu ghi chú. | notes mới và outbox mới commit cùng transaction, draft được xóa, danh sách cập nhật. |
| US-08 | Tôi bị mất mạng khi lưu. | Lưu vẫn thành công cục bộ; outbox chờ WorkManager. |
| US-09 | Tôi mở hai editor của cùng note ở hai cửa sổ. | Revision mismatch không âm thầm ghi đè bản mới. |
| US-10 | Tôi đổi từ acct-A sang acct-B. | UI/search/Room queries không hiển thị hoặc chỉnh sửa note của A. |

### 2.4. Definition of Done

Một bản triển khai chỉ được gọi là hoàn thành phần capstone này khi:

- Các màn **danh sách, tìm kiếm, editor** được kết nối qua ID và Room Flow.
- Tạo mới, lưu nháp, mở lại và lưu chính thức có thể **chạy offline**.
- Không có trường hợp nút Save hiển thị thành công **trước** transaction.
- Dữ liệu đã commit còn sau xoay máy và **process restart**.
- Những thay đổi chưa commit có cảnh báo hợp lý khi Back; không hứa khả năng lưu bền mà chưa có.
- Có test Room transaction, optimistic revision, định danh account, danh sách search và UI interaction.
- Bước trigger WorkManager **không nằm trong body Composable**; outbox đã ghi bền trước khi enqueue.

## 3. Kiến trúc tích hợp: một nguồn dữ liệu, nhiều màn

~~~text
            ┌───────────────────────────┐
            │  Navigation Compose       │
            │  notes / editor/{noteId}  │
            └─────────────┬─────────────┘
                          │
            ┌─────────────┴─────────────┐
            ▼                           ▼
    NotesListScreen               NoteEditorScreen
            │                           │
            ▼                           ▼
    NotesListViewModel           NoteEditorViewModel
            │                           │
            └─────────────┬─────────────┘
                          ▼
                   NotebookStore
                    (Repository)
                          │
            ┌─────────────┼─────────────┐
            ▼             ▼             ▼
       Room notes    Room note_drafts   Room sync_outbox
            │             │             │
            └──────┬──────┘             │
                   ▼                    ▼
           Flow danh sách          WorkManager wake-up
                   │                    │
                   ▼                    ▼
             Compose UI           HTTP / ACK sau này
~~~

**Ranh giới rõ:**

- **Composable:** render state, gửi event click/gõ phím, không truy cập Room/network trực tiếp.
- **ViewModel:** điều khiển trạng thái màn, loading, thay đổi chưa lưu và sự kiện điều hướng.
- **Repository:** quyết định quy tắc nghiệp vụ và transaction (draft/publish/conflict).
- **Room:** lưu bản đã commit, bản nháp và nghĩa vụ đồng bộ; nguồn dữ liệu bền.
- **WorkManager:** đọc outbox sau commit khi được hệ thống cho phép; không quyết định TextField đang gõ gì.

### 3.1. Vì sao không truyền nguyên note trong route?

Một note có thể dài hàng nghìn ký tự. Nếu truyền title/body dưới dạng query parameter/navigation argument:

- URL/route phải encode dữ liệu, có thể vượt kích thước hoặc gặp lỗi ký tự đặc biệt.
- Data copy dễ stale nếu Room đã thay đổi.
- Không tự giải quyết account isolation, version conflict.
- Dữ liệu riêng tư dễ xuất hiện trong log/debug navigation.

**Chỉ truyền noteId** (và account scope từ session đã xác thực). Editor đọc phiên bản đúng từ Repository. Không tin accountId do một deep link không đáng tin tự đặt; quyền truy cập vẫn phải kiểm ở tầng dữ liệu và backend.

### 3.2. Hai bảng notes và drafts để giải quyết vấn đề gì?

Ghi chú đã xuất bản có thể vẫn phải hiển thị **nội dung v7** trong lúc người dùng đang soạn nháp v8. Nếu mỗi lần gõ ghi đè trực tiếp notes, thao tác “Bỏ nháp” khó khôi phục bản chính thức và logic sync có thể gửi nội dung chưa được người dùng chọn Publish.

Với bảng riêng:

~~~text
notes(note-42)       title="Kế hoạch học Compose", revision=7
note_drafts(note-42) title="Kế hoạch Compose tuần này",
                     baseNoteRevision=7

Danh sách: ưu tiên preview từ draft, gắn badge "Bản nháp".
Editor: nạp draft nếu có, ngược lại nạp notes.
Lưu nháp: chỉ update note_drafts, KHÔNG tạo sync outbox.
Lưu chính thức: update notes, delete draft, insert outbox
                trong MỘT Room transaction.
~~~

**Đây là quyết định sản phẩm của bài học:** bản nháp chỉ tồn tại trên thiết bị, chưa sync tới server. Nếu sản phẩm yêu cầu nháp đa thiết bị, cần thiết kế loại operation riêng và chính sách đồng bộ bảo mật; không âm thầm coi nháp local là dữ liệu đã đồng bộ.

## 4. Khởi tạo môi trường và các thư viện cần dùng

Bài dùng một **Activity**, Navigation Compose, Material3, AndroidX Lifecycle, Room và coroutine Flow. Có thể tích hợp bằng Hilt hoặc manual factory; dưới đây chọn **manual factory** để làm rõ luồng dữ liệu và dễ đọc từng thành phần.

### 4.1. Nhóm dependencies ở module app

~~~kotlin
// app/build.gradle.kts: minh họa các nhóm dependency.
// Dùng versions/BOM tương thích với AGP, Kotlin và minSdk của dự án.
dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    implementation(libs.kotlinx.coroutines.android)

    // KSP Room compiler nếu dự án chọn KSP.
    ksp(libs.androidx.room.compiler)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.test.core)
    androidTestImplementation(libs.androidx.room.testing)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
}
~~~

**Lưu ý:** Các tên `libs.` giả định dự án sử dụng version catalog; chúng **không tự có** nếu bạn chưa khai báo aliases. Cần thêm plugin Android/Kotlin/KSP thích hợp, phiên bản Room/Navigation/Lifecycle tương thích và dependencies test theo cấu hình thật. Không ghim một BOM bất kỳ không được kiểm chứng rồi tuyên bố bản build đã chạy.

### 4.2. Manifest và Activity cơ bản

~~~xml
<application
    android:name=".NotebookApplication"
    android:allowBackup="true"
    android:label="Offline Notebook"
    android:supportsRtl="true"
    android:theme="@style/Theme.OfflineNotebook">

    <activity
        android:name=".MainActivity"
        android:exported="true">
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LAUNCHER" />
        </intent-filter>
    </activity>
</application>
~~~

**Đây là phần Manifest minh họa**, không phải toàn bộ file. Những app có tài khoản thực/nội dung ghi chú riêng tư cần cân nhắc **backup/data-extraction rules** và mã hóa phù hợp; không bật backup dữ liệu nhạy cảm chỉ vì ví dụ minh họa. Manifest phải có root, namespace và cấu hình Theme của dự án.

### 4.3. Tổ chức mã nguồn để dễ kiểm thử

~~~text
app/src/main/java/com/example/notebook/
  data/
    NotebookDatabase.kt
    NotebookEntities.kt
    NotebookDao.kt
    RoomNotebookStore.kt
  domain/
    NotebookStore.kt
    EditorModels.kt
  ui/list/
    NotesListViewModel.kt
    NotesListScreen.kt
  ui/editor/
    NoteEditorViewModel.kt
    NoteEditorScreen.kt
  nav/
    NotebookNavHost.kt
  MainActivity.kt
  NotebookApplication.kt
~~~

Các code block bên dưới được tách theo **trách nhiệm và package minh họa**; khi ghép dự án thật, đặt imports/namespace/class đúng một lần, không copy nhiều định nghĩa cùng tên vào một file. **Chưa có Gradle build được thực thi trong bước viết tài liệu này.**

## 5. Thiết kế Room: notes, note_drafts và sync_outbox

### 5.1. Những cột cần có

| Bảng | Khóa | Dữ liệu chính | Mục đích |
| --- | --- | --- | --- |
| **notes** | (accountId, noteId) | title, body, local revision, serverVersion, syncState, updatedAt | Phiên bản ghi chú **đã chọn Lưu chính thức**. |
| **note_drafts** | (accountId, noteId) | title, body, baseNoteRevision, savedAt | Nội dung **đã chọn Lưu bản nháp**, không gửi server ở bài này. |
| **sync_outbox** | operationId, có index accountId/noteId | snapshot, revision, state, timestamp | Nghĩa vụ đồng bộ sau lần lưu chính thức; WorkManager xử lý sau. |

**Tại sao khóa ghép có accountId?** Người dùng A và B có thể tạo noteId giống nhau do import hoặc backend migration. Mọi truy vấn, xóa bản nháp và lưu phải áp đúng account scope. Trong ứng dụng chỉ có một người dùng local, vẫn nên tạo một scope cố định rõ ràng thay vì vô tình coi mọi noteId là toàn cục.

### 5.2. Room entities

~~~kotlin
package com.example.notebook.data

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [Index(value = ["accountId", "updatedAtMillis"])]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val serverVersion: Long?,
    val syncState: String,
    val updatedAtMillis: Long
)

@Entity(
    tableName = "note_drafts",
    primaryKeys = ["accountId", "noteId"],
    indices = [Index(value = ["accountId", "savedAtMillis"])]
)
data class NoteDraftEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val baseNoteRevision: Long?,
    val savedAtMillis: Long
)

@Entity(
    tableName = "sync_outbox",
    indices = [
        Index(value = ["accountId", "noteId", "state"]),
        Index(value = ["accountId", "createdAtMillis"])
    ]
)
data class SyncOutboxEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val noteId: String,
    val noteRevision: Long,
    val expectedServerVersion: Long?,
    val snapshotTitle: String,
    val snapshotBody: String,
    val state: String = "PENDING",
    val createdAtMillis: Long
)
~~~

**Đây là schema dành cho bài capstone**, không phải hệ thống đồng bộ production đầy đủ. Outbox thực tế còn cần **attempt count, retry-at, idempotency receipt, CONFLICT/AUTH_REQUIRED, tombstone/delete, lease/ownership**. Không tự xóa outbox sau khi chỉ gọi enqueue WorkManager; chỉ ACK hợp lệ và Room transaction mới đánh dấu thành công.

**Không dùng Entity làm UI state trực tiếp**: việc sửa TextField cần bản sao tạm trong ViewModel, không mutate một Entity lưu trong Room khi chưa commit.

### 5.3. Projection cho danh sách

Danh sách cần ưu tiên nội dung nháp nếu có, nhưng vẫn giữ note chính thức riêng trong Room. Ngoài ra, bản nháp mới có thể **chưa có row notes**.

~~~kotlin
package com.example.notebook.data

data class NoteCardRow(
    val accountId: String,
    val noteId: String,
    val title: String,
    val previewBody: String,
    val editedAtMillis: Long,
    val hasDraft: Boolean,
    val syncState: String? = null
)
~~~

**Quy tắc render:** `hasDraft=true` nghĩa là có một row note_drafts đã commit, kể cả chưa có ghi chú chính thức. Nếu người dùng đang gõ nhưng chưa bấm Lưu bản nháp, danh sách ở màn khác vẫn chỉ thấy **bản nháp đã lưu trước đó**, không nên lấy UI buffer chưa commit làm sự thật.

## 6. Room DAO và truy vấn danh sách có cả bản nháp mới

### 6.1. DAO của notes

~~~kotlin
package com.example.notebook.data

import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)
}
~~~

### 6.2. DAO của bản nháp

~~~kotlin
package com.example.notebook.data

import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface NoteDraftDao {
    @Query(
        "SELECT * FROM note_drafts " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteDraftEntity?

    @Upsert
    suspend fun upsert(draft: NoteDraftEntity)

    @Query(
        "DELETE FROM note_drafts " +
            "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun delete(
        accountId: String,
        noteId: String
    ): Int
}
~~~

### 6.3. DAO danh sách kết hợp hai nguồn

~~~kotlin
package com.example.notebook.data

import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteListDao {
    @Query(
        """
        SELECT
            n.accountId AS accountId,
            n.noteId AS noteId,
            COALESCE(d.title, n.title) AS title,
            COALESCE(d.body, n.body) AS previewBody,
            COALESCE(d.savedAtMillis, n.updatedAtMillis)
                AS editedAtMillis,
            CASE WHEN d.noteId IS NULL THEN 0 ELSE 1 END
                AS hasDraft,
            n.syncState AS syncState
        FROM notes AS n
        LEFT JOIN note_drafts AS d
            ON d.accountId = n.accountId
           AND d.noteId = n.noteId
        WHERE n.accountId = :accountId

        UNION ALL

        SELECT
            d.accountId AS accountId,
            d.noteId AS noteId,
            d.title AS title,
            d.body AS previewBody,
            d.savedAtMillis AS editedAtMillis,
            1 AS hasDraft,
            NULL AS syncState
        FROM note_drafts AS d
        LEFT JOIN notes AS n
            ON n.accountId = d.accountId
           AND n.noteId = d.noteId
        WHERE d.accountId = :accountId
          AND n.noteId IS NULL

        ORDER BY editedAtMillis DESC, noteId
        """
    )
    fun observeCards(accountId: String): Flow<List<NoteCardRow>>
}
~~~

**Cách query hoạt động:**

1. Phần SELECT đầu lấy **mọi note đã lưu** của account và lấy nội dung draft nếu có, không tạo hai thẻ cho cùng note.
2. Phần sau lấy **những draft chưa có note chính thức**.
3. `UNION ALL` gộp hai nhóm không chồng lấn theo điều kiện `n.noteId IS NULL`.
4. `ORDER BY editedAtMillis DESC` đưa ghi chú/nháp cập nhật gần nhất lên trên; `noteId` là tie-breaker ổn định.
5. Room Flow phát dữ liệu mới khi các bảng được quan sát thay đổi qua các DAO/transaction phù hợp.

**Trạng thái đồng bộ ở danh sách:** `syncState` chỉ đến từ `notes`; draft mới chưa có note sẽ mang null. Nếu `hasDraft=true`, UI ưu tiên nhãn **Bản nháp** thay vì lấy status của phiên bản notes cũ. Sau Publish, draft bị xóa và notes có `syncState="PENDING"`, danh sách có thể hiển thị **Chờ đồng bộ**; sau ACK hợp lệ mới hiển thị **Đã đồng bộ**.

**Đừng so trực tiếp `localRevision == serverVersion` để quyết định SYNCED**. Hai con số có thể thuộc hai miền đánh số khác nhau; chỉ state đã được Repository/SyncEngine cập nhật sau ACK phù hợp mới quyết định label.

**Không dùng LEFT JOIN chỉ theo noteId** vì hai tài khoản có thể có cùng ID. Nếu bạn dùng SQL raw/connection ngoài Room, có thể cần invalidation handling riêng; không giả định mọi thay đổi bên ngoài đều được Room Flow theo dõi tự động.

### 6.4. DAO của outbox

~~~kotlin
package com.example.notebook.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query

@Dao
interface SyncOutboxDao {
    @Insert
    suspend fun insert(operation: SyncOutboxEntity)

    @Query(
        "SELECT COUNT(*) FROM sync_outbox " +
            "WHERE accountId = :accountId AND state = 'PENDING'"
    )
    suspend fun countPending(accountId: String): Int

    @Query(
        "SELECT * FROM sync_outbox " +
            "WHERE accountId = :accountId " +
            "ORDER BY createdAtMillis, operationId"
    )
    suspend fun snapshotForDiagnostics(
        accountId: String
    ): List<SyncOutboxEntity>
}
~~~

**Chỉ INSERT trong bài này**: engine Worker riêng mới có quyền claim/gửi/ACK và cần DAO bổ sung. Không đổi toàn bộ PENDING sang ACKED vì WorkInfo báo SUCCEEDED.

### 6.5. RoomDatabase

~~~kotlin
package com.example.notebook.data

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        NoteDraftEntity::class,
        SyncOutboxEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun draftDao(): NoteDraftDao
    abstract fun listDao(): NoteListDao
    abstract fun outboxDao(): SyncOutboxDao
}
~~~

**Lưu ý migration:** `version=1` là phiên bản database mới trong demo, **không phải** lời khuyên reset phiên bản của ứng dụng đã phát hành. Nếu dự án đã có Room schema v7, phải viết migration v7→v8 và test bảo toàn ghi chú/outbox; không dùng `fallbackToDestructiveMigration()` để tránh phải xử lý schema.

### 6.6. Các bất biến dữ liệu trong Room

~~~text
DB1. (accountId,noteId) là khóa ghi chú và bản nháp.
DB2. Một note có tối đa một draft được lưu cùng account.
DB3. Một draft mới có thể chưa có row notes.
DB4. Lưu bản nháp không tự tạo outbox upload.
DB5. Lưu chính thức cập nhật notes, xóa draft, chèn outbox
     trong một Room transaction.
DB6. Revision của notes tăng khi lưu chính thức.
DB7. Không ghi đè notes nếu editor dựa trên revision cũ.
DB8. WorkManager không phải nơi lưu bản nháp đang gõ.
DB9. OperationId của outbox độc lập noteId, bền để retry.
DB10. Query danh sách không trộn dữ liệu hai account.
~~~

**Một bug ở DB5 hoặc DB7 có thể làm mất nội dung người dùng dù UI nhìn bình thường.** Các bất biến này cần test trực tiếp với SQLite/Room, không chỉ test bằng fake ViewModel.

## 7. Hợp đồng Repository: màn hình không biết SQL

Repository cung cấp các hành động nghiệp vụ, giúp ViewModel và Compose không phụ thuộc trực tiếp Room DAO.

### 7.1. Model kết quả mở editor

~~~kotlin
package com.example.notebook.domain

data class EditorDocument(
    val noteId: String,
    val title: String,
    val body: String,
    val baseNoteRevision: Long?,
    val hasStoredDraft: Boolean,
    val draftIsStale: Boolean
)

sealed interface EditorLoadResult {
    data class Ready(
        val document: EditorDocument
    ) : EditorLoadResult

    data object NotFound : EditorLoadResult
}

sealed interface EditorWriteResult {
    data object DraftStored : EditorWriteResult
    data object AlreadySaved : EditorWriteResult

    data class Published(
        val noteRevision: Long,
        val operationId: String
    ) : EditorWriteResult

    data object Conflict : EditorWriteResult
    data object NotFound : EditorWriteResult

    data class Invalid(
        val reason: String
    ) : EditorWriteResult
}
~~~

**baseNoteRevision** là phiên bản của notes mà người dùng đã bắt đầu chỉnh sửa. Với draft hoàn toàn mới và chưa có note, giá trị này **null**. Với note cũ revision 7, draft cũng mang baseNoteRevision=7 để repository nhận ra nếu note bị thay thành revision 8 ở một phiên khác.

### 7.2. Interface NotebookStore

~~~kotlin
package com.example.notebook.domain

import com.example.notebook.data.NoteCardRow
import kotlinx.coroutines.flow.Flow

interface NotebookStore {
    fun observeCards(
        accountId: String
    ): Flow<List<NoteCardRow>>

    suspend fun createNewDraft(accountId: String): String

    suspend fun loadEditor(
        accountId: String,
        noteId: String
    ): EditorLoadResult

    suspend fun storeDraft(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        baseNoteRevision: Long?
    ): EditorWriteResult

    suspend fun publish(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        baseNoteRevision: Long?
    ): EditorWriteResult

    suspend fun discardStoredDraft(
        accountId: String,
        noteId: String
    ): Boolean
}
~~~

**Repository API không có `saveToServer()` trong màn editor**. Khi user nhấn **Lưu ghi chú**, app commit local; hệ thống đồng bộ xử lý outbox về sau. Điều này tránh spinner phụ thuộc mạng và giúp test bài capstone hoàn toàn offline.

### 7.3. Đồng hồ và ID có thể thay thế trong test

~~~kotlin
package com.example.notebook.domain

fun interface NotebookClock {
    fun nowMillis(): Long
}

fun interface NotebookIdFactory {
    fun newId(): String
}

fun interface SyncScheduler {
    fun requestAccountSync(accountId: String)
}
~~~

**Vì sao inject?** Test có thể dùng `NotebookClock { 2_000L }`, `NotebookIdFactory { "note-new" }` và fake scheduler để assert chính xác transaction mà không phụ thuộc thời gian hay UUID ngẫu nhiên. Ứng dụng thật dùng **UUID.randomUUID()** hoặc ID đủ duy nhất theo contract.

## 8. Repository Room: tạo, mở và lưu bản nháp

### 8.1. Bổ sung INSERT cho draft mới

Để tạo ID mới không âm thầm ghi đè row cũ nếu xảy ra ID collision, thêm phương thức vào `NoteDraftDao`:

~~~kotlin
import androidx.room.Insert
import androidx.room.OnConflictStrategy

// Đặt bên trong interface NoteDraftDao của mục 6.2:
@Insert(onConflict = OnConflictStrategy.ABORT)
suspend fun insertNew(draft: NoteDraftEntity)
~~~

`@Upsert` vẫn dùng để cập nhật draft đã có. **Không copy phương thức rời trên thành top-level Kotlin function**: Room cần nó nằm trong DAO để KSP tạo implementation.

### 8.2. Tạo Repository

~~~kotlin
package com.example.notebook.data

import androidx.room.withTransaction
import com.example.notebook.domain.EditorDocument
import com.example.notebook.domain.EditorLoadResult
import com.example.notebook.domain.EditorWriteResult
import com.example.notebook.domain.NotebookClock
import com.example.notebook.domain.NotebookIdFactory
import com.example.notebook.domain.NotebookStore
import com.example.notebook.domain.SyncScheduler
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow

class RoomNotebookStore(
    private val db: NotebookDatabase,
    private val clock: NotebookClock,
    private val ids: NotebookIdFactory,
    private val scheduler: SyncScheduler
) : NotebookStore {

    override fun observeCards(
        accountId: String
    ): Flow<List<NoteCardRow>> {
        require(accountId.isNotBlank())
        return db.listDao().observeCards(accountId)
    }

    override suspend fun createNewDraft(
        accountId: String
    ): String {
        require(accountId.isNotBlank())
        val id = ids.newId()
        require(id.isNotBlank())

        db.draftDao().insertNew(
            NoteDraftEntity(
                accountId = accountId,
                noteId = id,
                title = "",
                body = "",
                baseNoteRevision = null,
                savedAtMillis = clock.nowMillis()
            )
        )
        return id
    }

    override suspend fun loadEditor(
        accountId: String,
        noteId: String
    ): EditorLoadResult = db.withTransaction {
        val note = db.noteDao().find(accountId, noteId)
        val draft = db.draftDao().find(accountId, noteId)

        when {
            draft != null -> EditorLoadResult.Ready(
                EditorDocument(
                    noteId = noteId,
                    title = draft.title,
                    body = draft.body,
                    baseNoteRevision = draft.baseNoteRevision,
                    hasStoredDraft = true,
                    draftIsStale =
                        note?.localRevision != draft.baseNoteRevision
                )
            )

            note != null -> EditorLoadResult.Ready(
                EditorDocument(
                    noteId = noteId,
                    title = note.title,
                    body = note.body,
                    baseNoteRevision = note.localRevision,
                    hasStoredDraft = false,
                    draftIsStale = false
                )
            )

            else -> EditorLoadResult.NotFound
        }
    }

    override suspend fun storeDraft(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        baseNoteRevision: Long?
    ): EditorWriteResult = db.withTransaction {
        val note = db.noteDao().find(accountId, noteId)
        val priorDraft = db.draftDao().find(accountId, noteId)

        if (note == null && priorDraft == null) {
            return@withTransaction EditorWriteResult.NotFound
        }
        if (note?.localRevision != baseNoteRevision) {
            return@withTransaction EditorWriteResult.Conflict
        }
        if (title.length > 200 || body.length > 20_000) {
            return@withTransaction EditorWriteResult.Invalid(
                "Tiêu đề hoặc nội dung vượt giới hạn demo."
            )
        }

        db.draftDao().upsert(
            NoteDraftEntity(
                accountId = accountId,
                noteId = noteId,
                title = title,
                body = body,
                baseNoteRevision = baseNoteRevision,
                savedAtMillis = clock.nowMillis()
            )
        )
        EditorWriteResult.DraftStored
    }

    // publish và discardStoredDraft được bổ sung ở mục 9.
}
~~~

**Quan trọng về Kotlin:** Ở mã thực, thêm hai override `publish` và `discardStoredDraft` ở mục tiếp theo **vào cùng class RoomNotebookStore**, thay dòng chú thích ở cuối. Snippet mục 8 và mục 9 là những phần liên tiếp của **một class duy nhất**, không phải hai class trùng tên.

### 8.3. Quy tắc khi load editor

- Có draft: ưu tiên đọc **title/body trong draft**. Nếu `baseNoteRevision` khác revision hiện tại của notes, đặt **draftIsStale=true** và yêu cầu xử lý xung đột.
- Không có draft, có note: mở nội dung chính thức.
- Không có cả hai: trả **NotFound**. Không tự tạo một row note mới chỉ vì deep link chứa noteId lạ.
- Bản nháp mới có `baseNoteRevision=null` và chưa có note; so sánh null với null **không tạo conflict giả**.
- Truy vấn theo **accountId + noteId**. Một noteId trùng giữa A và B không được tự mở nội dung tài khoản khác.

### 8.4. Vì sao lưu bản nháp cũng cần revision check?

Nếu một thiết bị/cửa sổ khác đã lưu chính thức notes từ revision 7 lên 8 trong lúc editor cũ đang soạn draft dựa trên revision 7, việc âm thầm viết draft rồi tự publish có thể ghi đè phiên bản mới.

~~~text
T0: Editor A mở note-42 revision 7.
T1: Editor B mở note-42 revision 7.
T2: B lưu chính thức → notes revision 8.
T3: A nhấn Lưu bản nháp dựa trên revision 7.
T4: Repository trả Conflict, không tự ghi đè.
~~~

**Giới hạn của ví dụ:** Hai editor cùng ghi **một draft** và cùng base revision, nhưng notes chưa thay revision, vẫn có thể xảy ra **last-writer-wins của draft**. Muốn đa cửa sổ/đa thiết bị sản phẩm thật, bổ sung **draftRevision hoặc owner/lease + optimistic compare-and-set**. Ở bài capstone, ưu tiên **một editor active cho mỗi note trong một tài khoản**, đồng thời không giả vờ schema đơn giản đã giải quyết mọi concurrency.

### 8.5. Bản nháp có được tự lưu mỗi lần gõ không?

Bạn có thể thêm autosave bằng **debounce + serialized transaction**, nhưng:

1. Có khoảng chờ debounce nên một số ký tự cuối **chưa commit** trước process death.
2. Các lượt ghi song song có thể **đến sai thứ tự** nếu không có owner/serialization và revision.
3. `onStop`/`onDispose` không bảo đảm được gọi khi process bị kill; không dùng callback đó như cơ chế lưu bền duy nhất.
4. Nếu UI viết **“Đã lưu bản nháp”** ngay sau `onValueChange`, thông báo sai.

**Bài thực hành chọn “Lưu bản nháp” explicit** và cảnh báo khi Back có thay đổi chưa lưu. Đây là phương án đơn giản để đảm bảo người dùng hiểu chính xác lúc nào dữ liệu đã bền. Có thể mở rộng autosave sau khi test time/race/process-death.

## 9. Lưu chính thức: commit notes, xóa draft và ghi outbox nguyên tử

### 9.1. Hợp đồng khi user nhấn “Lưu ghi chú”

Nếu note-42 đang có revision 7 và editor đã nạp từ base revision 7:

~~~text
BEGIN Room transaction
  1. Đọc notes của acct-A/note-42.
  2. So current.localRevision với editor.baseNoteRevision.
  3. Nếu mismatch → Conflict, không thay đổi dữ liệu.
  4. Upsert notes với nội dung editor và localRevision=8.
  5. Xóa note_drafts của acct-A/note-42.
  6. Insert sync_outbox operationId mới, payload snapshot revision 8.
COMMIT

Sau commit:
  7. Yêu cầu scheduler đánh thức sync WorkManager (nếu có).
  8. ViewModel báo đã lưu trên thiết bị và điều hướng về danh sách.
~~~

**Điểm nguyên tử:** Nếu INSERT outbox thất bại, transaction phải rollback cả notes và xóa draft. Không để UI báo đã lưu và draft bị xóa trong khi nghĩa vụ đồng bộ chưa tồn tại.

### 9.2. Phương thức publish để ghép vào RoomNotebookStore

Thay comment cuối `RoomNotebookStore` ở mục 8 bằng hai override dưới đây:

~~~kotlin
// Đặt BÊN TRONG class RoomNotebookStore của mục 8.
override suspend fun publish(
    accountId: String,
    noteId: String,
    title: String,
    body: String,
    baseNoteRevision: Long?
): EditorWriteResult {
    val result: EditorWriteResult = db.withTransaction {
        val current = db.noteDao().find(accountId, noteId)
        val draft = db.draftDao().find(accountId, noteId)

        if (current == null && draft == null) {
            return@withTransaction EditorWriteResult.NotFound
        }
        if (current?.localRevision != baseNoteRevision) {
            return@withTransaction EditorWriteResult.Conflict
        }
        if (title.isBlank() && body.isBlank()) {
            return@withTransaction EditorWriteResult.Invalid(
                "Ghi chú rỗng: hãy nhập tiêu đề hoặc nội dung."
            )
        }
        if (title.length > 200 || body.length > 20_000) {
            return@withTransaction EditorWriteResult.Invalid(
                "Tiêu đề hoặc nội dung vượt giới hạn demo."
            )
        }
        if (current != null &&
            current.title == title &&
            current.body == body
        ) {
            // Không tăng revision/tạo outbox khi không có
            // thay đổi nghiệp vụ. Draft tương đương được bỏ.
            db.draftDao().delete(accountId, noteId)
            return@withTransaction EditorWriteResult.AlreadySaved
        }

        val nextRevision =
            (current?.localRevision ?: 0L) + 1L
        val operationId = ids.newId()
        val now = clock.nowMillis()

        db.noteDao().upsert(
            NoteEntity(
                accountId = accountId,
                noteId = noteId,
                title = title,
                body = body,
                localRevision = nextRevision,
                serverVersion = current?.serverVersion,
                syncState = "PENDING",
                updatedAtMillis = now
            )
        )
        db.draftDao().delete(accountId, noteId)
        db.outboxDao().insert(
            SyncOutboxEntity(
                operationId = operationId,
                accountId = accountId,
                noteId = noteId,
                noteRevision = nextRevision,
                expectedServerVersion = current?.serverVersion,
                snapshotTitle = title,
                snapshotBody = body,
                state = "PENDING",
                createdAtMillis = now
            )
        )
        EditorWriteResult.Published(
            noteRevision = nextRevision,
            operationId = operationId
        )
    }

    if (result is EditorWriteResult.Published) {
        try {
            scheduler.requestAccountSync(accountId)
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: RuntimeException) {
            // Notes + outbox đã commit; không đánh mất dữ liệu.
            // Reconciler phải tìm PENDING và enqueue sau.
        }
    }
    return result
}

override suspend fun discardStoredDraft(
    accountId: String,
    noteId: String
): Boolean =
    db.draftDao().delete(accountId, noteId) > 0
~~~

**Khi ghép code:** Cần import `CancellationException` và các models theo mục 8; phương thức nằm **bên trong cùng class**. Không viết hai class RoomNotebookStore khác nhau. Nếu dùng Clock/ID factory thực, `ids.newId()` phải sinh ID operation **mới cho mỗi lần publish**, không reuse noteId.

### 9.3. Lỗi scheduler sau commit không phải lỗi lưu dữ liệu

Room transaction đã commit, sau đó có thể xảy ra process death trước khi WorkManager ghi yêu cầu enqueue vào database nội bộ. Vì thế:

- `notes` và `sync_outbox` **phải tồn tại dù enqueue lỗi**.
- Cơ chế **reconcile** ở app startup/WorkManager thích hợp sẽ tìm pending operations và đề nghị sync lại.
- Không gọi **Lưu ghi chú thất bại** chỉ vì server offline hoặc scheduler không chạy ngay; phải phân biệt local save và remote sync.
- Việc catch lỗi scheduler phải có **diagnostics redacted**, không nuốt tất cả sự cố vĩnh viễn rồi quên outbox.

**Tính chính xác:** WorkManager và Room nghiệp vụ không nằm trong một transaction nguyên tử chung. Vì thế không thể hứa một lần gọi `enqueueUniqueWork` luôn tồn tại bền ngay sau commit; **reconciliation là một phần bắt buộc của thiết kế production**.

### 9.4. Ghi chú khác bản nháp và operation như thế nào sau Save?

| Mốc | notes | note_drafts | sync_outbox |
| --- | --- | --- | --- |
| T0: note v7, chưa có nháp | revision=7, title cũ | Không có | Có thể có outbox từ lịch sử. |
| T1: editor sửa, chưa bấm Lưu nháp | Không đổi | Không đổi | Không đổi |
| T2: bấm Lưu bản nháp | Không đổi v7 | title/body nháp, base=7 | Không tạo operation. |
| T3: bấm Lưu ghi chú | revision=8, title/body mới, PENDING | Row nháp bị xóa | Có operation v8 mới PENDING. |
| T4: server ACK v8 | revision=8, SYNCED sau Room ACK transaction | Không có | Operation v8 ACKED. |

Ở bài này **T4 không được thực thi trong Repository editor**; phần đồng bộ nền cần một Worker/API layer riêng theo contract. Từ T3, UI chỉ có quyền nói **“Đã lưu trên thiết bị, chờ đồng bộ”**.

**Ngoại lệ không có thay đổi:** Nếu người dùng nhấn Lưu ghi chú khi nội dung title/body **giống hệt** notes đã có, Repository có thể xóa một bản draft tương đương rồi trả `AlreadySaved`, **không** tăng local revision và **không** tạo operation HTTP vô ích. Với ghi chú mới chưa có row notes, vẫn phải tạo notes + outbox khi nội dung không rỗng.

### 9.5. Bỏ bản nháp và bỏ những thay đổi chưa commit là hai việc khác

- **Bỏ thay đổi chưa lưu và Back:** rời editor, giữ lại **bản nháp đã commit gần nhất** nếu có; không thay đổi Room.
- **Xóa bản nháp đã lưu:** user xác nhận hành động rõ, gọi `discardStoredDraft`; nếu note chính thức tồn tại thì danh sách trở lại nội dung notes, nếu draft là bản mới chưa có note thì thẻ biến mất.
- **Xóa ghi chú chính thức:** là nghiệp vụ khác, cần tombstone/outbox DELETE nếu đã đồng bộ; **không** thực hiện bằng cách xóa draft.

**Không đổi nhãn “Bỏ thay đổi mới” thành “Xóa ghi chú”**: hậu quả dữ liệu khác nhau và dễ khiến người dùng mất nội dung không mong muốn.

## 10. Danh sách và tìm kiếm tại chỗ với ViewModel

Danh sách có thể lấy từ Room Flow và lọc **trên tập dữ liệu đã nạp** cho demo nhỏ. Khi dữ liệu tăng lên hàng chục nghìn ghi chú, nên chuyển sang Room FTS/index/Paging; không tải tất cả bodies vào RAM chỉ để search.

### 10.1. State của danh sách

~~~kotlin
package com.example.notebook.ui.list

import com.example.notebook.data.NoteCardRow

sealed interface NotesListUiState {
    data object Loading : NotesListUiState

    data class Ready(
        val query: String,
        val cards: List<NoteCardRow>,
        val totalCards: Int
    ) : NotesListUiState

    data class Error(
        val message: String
    ) : NotesListUiState
}
~~~

**Không dùng list mutable toàn cục** làm nguồn sự thật: Room Flow emit state mới sau transaction, ViewModel map thành Ready, Composable chỉ render. Nếu không có bản ghi, `Ready(cards=emptyList())` khác `Loading` và `Error`.

### 10.2. ViewModel danh sách có query và event điều hướng

~~~kotlin
package com.example.notebook.ui.list

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notebook.domain.NotebookStore
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class NotesListViewModel(
    private val accountId: String,
    private val store: NotebookStore
) : ViewModel() {
    val query = MutableStateFlow("")
    val createError = MutableStateFlow<String?>(null)
    private val creating = MutableStateFlow(false)
    val isCreating: StateFlow<Boolean> = creating

    private val opens = Channel<String>(Channel.BUFFERED)
    val openEditorEvents: Flow<String> = opens.receiveAsFlow()

    val ui: StateFlow<NotesListUiState> =
        combine(
            store.observeCards(accountId),
            query
        ) { allCards, rawQuery ->
            val normalized = rawQuery.trim()
            val visible = if (normalized.isBlank()) {
                allCards
            } else {
                allCards.filter { card ->
                    card.title.contains(
                        normalized, ignoreCase = true
                    ) || card.previewBody.contains(
                        normalized, ignoreCase = true
                    )
                }
            }
            NotesListUiState.Ready(
                query = rawQuery,
                cards = visible,
                totalCards = allCards.size
            ) as NotesListUiState
        }
            .catch {
                emit(NotesListUiState.Error(
                    "Không thể đọc danh sách ghi chú."
                ))
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000L),
                initialValue = NotesListUiState.Loading
            )

    fun onQueryChanged(value: String) {
        query.value = value
    }

    fun openExisting(noteId: String) {
        if (noteId.isNotBlank()) {
            opens.trySend(noteId)
        }
    }

    fun createNewDraft() {
        if (creating.value) return
        creating.value = true
        createError.value = null
        viewModelScope.launch {
            try {
                val noteId = store.createNewDraft(accountId)
                opens.send(noteId)
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                createError.value =
                    "Không thể tạo bản nháp. Hãy thử lại."
            } finally {
                creating.value = false
            }
        }
    }
}
~~~

**Không gọi HTTP trong onQueryChanged.** Với demo vài trăm thẻ, lọc `contains(ignoreCase=true)` trong memory là đủ để người học thấy cách tích hợp. Tìm kiếm này **không tự bỏ dấu tiếng Việt**, không làm stemming/token ranking và chưa tối ưu cho hàng chục nghìn records. Khi chuyển sang Room FTS/SQL `LIKE`, phải thiết kế index và escape ký tự tìm kiếm thay vì nối SQL từ input người dùng.

**Tại sao không debounce ở bản danh sách này?** Lọc một list nhỏ local có chi phí thấp, UX thường tốt hơn khi phản hồi ngay. Debounce phù hợp hơn khi mỗi query kích hoạt **SQL FTS nặng hoặc remote search**. Không thêm `debounce(350)` một cách máy móc chỉ để trông giống tối ưu network.

### 10.3. Không tạo hai bản nháp vì hai lần bấm quá nhanh

`creating` giúp chặn lần nhấn + kế tiếp trong khi coroutine đang INSERT draft; `createError` cung cấp feedback nếu thao tác thất bại. Đây là UI state tạm trong ViewModel, không phải một khóa multi-process. Khi ứng dụng khởi động lại, Repository vẫn phải kiểm tra dữ liệu thực trong Room; đối với sản phẩm đòi tạo exactly-once qua nhiều process, cần transaction/unique key phù hợp.

Tương tự, `openEditorEvents` là kênh sự kiện, không phải cơ sở dữ liệu và không lưu lịch sử navigation qua process death. Sau process restart, Navigation/SavedStateHandle phục hồi route theo cơ chế thích hợp; editor **tự đọc Room bằng noteId**, không cần event cũ được phát lại.

## 11. Compose danh sách: SearchField, LazyColumn, bản nháp và Empty State

### 11.1. Một màn chỉ render StateFlow

~~~kotlin
package com.example.notebook.ui.list

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.notebook.data.NoteCardRow

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotesListScreen(
    viewModel: NotesListViewModel,
    onOpenEditor: (String) -> Unit
) {
    val searchText by
        viewModel.query.collectAsStateWithLifecycle()
    val state by
        viewModel.ui.collectAsStateWithLifecycle()
    val createError by
        viewModel.createError.collectAsStateWithLifecycle()
    val isCreating by
        viewModel.isCreating.collectAsStateWithLifecycle()

    LaunchedEffect(viewModel) {
        viewModel.openEditorEvents.collect { noteId ->
            onOpenEditor(noteId)
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(title = { Text("Sổ tay ngoại tuyến") })
        },
        floatingActionButton = {
            FloatingActionButton(
                onClick = viewModel::createNewDraft,
                modifier = Modifier.testTag("notes.create")
            ) {
                Text(if (isCreating) "Đang tạo..." else "Tạo")
            }
        }
    ) { insets ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(insets)
        ) {
            OutlinedTextField(
                value = searchText,
                onValueChange = viewModel::onQueryChanged,
                label = { Text("Tìm ghi chú") },
                singleLine = true,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 8.dp)
                    .testTag("notes.search")
            )
            createError?.let { message ->
                Text(
                    message,
                    modifier = Modifier
                        .padding(horizontal = 16.dp)
                        .testTag("notes.createError")
                )
            }

            when (val current = state) {
                NotesListUiState.Loading -> {
                    Text(
                        "Đang tải ghi chú...",
                        modifier = Modifier.padding(16.dp)
                    )
                }

                is NotesListUiState.Error -> {
                    Text(
                        current.message,
                        modifier = Modifier.padding(16.dp)
                    )
                }

                is NotesListUiState.Ready -> {
                    if (current.cards.isEmpty()) {
                        Text(
                            if (current.query.isBlank()) {
                                "Chưa có ghi chú. Chọn Tạo để bắt đầu."
                            } else {
                                "Không tìm thấy ghi chú phù hợp."
                            },
                            modifier = Modifier
                                .padding(16.dp)
                                .testTag("notes.empty")
                        )
                    } else {
                        LazyColumn(
                            contentPadding = PaddingValues(
                                bottom = 88.dp
                            ),
                            verticalArrangement =
                                Arrangement.spacedBy(4.dp),
                            modifier = Modifier
                                .fillMaxSize()
                                .testTag("notes.list")
                        ) {
                            items(
                                items = current.cards,
                                key = { it.accountId + ":" + it.noteId }
                            ) { card ->
                                NoteCard(
                                    card = card,
                                    onClick = {
                                        viewModel.openExisting(
                                            card.noteId
                                        )
                                    }
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun NoteCard(
    card: NoteCardRow,
    onClick: () -> Unit
) {
    ListItem(
        modifier = Modifier
            .clickable(onClick = onClick)
            .testTag("notes.item." + card.noteId),
        headlineContent = {
            Text(
                card.title.ifBlank { "Không có tiêu đề" }
            )
        },
        supportingContent = {
            Text(
                card.previewBody
                    .lineSequence()
                    .joinToString(" ")
                    .take(120),
                maxLines = 2
            )
        },
        trailingContent = {
            if (card.hasDraft) {
                Text(
                    "Bản nháp",
                    color = MaterialTheme.colorScheme.primary
                )
            } else {
                when (card.syncState) {
                    "PENDING" -> Text("Chờ đồng bộ")
                    "SYNCED" -> Text("Đã đồng bộ")
                    "CONFLICT" -> Text("Cần xử lý xung đột")
                }
            }
        }
    )
}
~~~

**Điểm chính trong màn hình:**

- Composable **không tự gọi DAO hoặc network**; chỉ `collectAsStateWithLifecycle` và gửi sự kiện cho ViewModel.
- `LazyColumn` có **key ổn định theo accountId/noteId** để giảm nhầm state khi thay thứ tự.
- SearchField hiển thị text đang nhập ngay, còn danh sách cập nhật khi Room Flow/query đổi.
- Thẻ có **nhãn “Bản nháp”** nếu nội dung đang xem là bản đã lưu trong note_drafts.
- Query rỗng và query không có kết quả có **hai empty state** khác nhau.
- Preview chỉ hiển thị trong màn app; **không đưa toàn bộ nội dung ghi chú lên Logcat/notification hoặc analytics**.

**Khi tích hợp Material3:** Một số API như TopAppBar có thể yêu cầu `@OptIn(ExperimentalMaterial3Api::class)` tùy phiên bản library được dự án chọn. Hãy theo IDE/tài liệu phiên bản đó, không giả định API ổn định đồng đều trên mọi BOM.

### 11.2. Tránh tạo lại request khi danh sách recompose

~~~text
Người dùng gõ SearchField
     ▼
viewModel.onQueryChanged()
     ▼
MutableStateFlow query phát giá trị
     ▼
combine(query, Room observeCards)
     ▼
NotesListUiState.Ready(cards filtered)
     ▼
LazyColumn recompose
~~~

**Không có HTTP request ở pipeline này.** Nếu sau này thêm remote search, đặt trong repository hoặc use-case có debounce/cancellation và query scope theo tài khoản, **không gọi trực tiếp trong body của NoteCard hoặc LazyColumn items**.

### 11.3. Trạng thái draft trong kết quả tìm kiếm

Ví dụ:

~~~text
notes:
  note-42 title = "Kế hoạch học Compose"
  body = "Ôn StateFlow và Room"

note_drafts:
  note-42 title = "Kế hoạch Compose tuần này"
  body = "Ôn StateFlow, Room và Navigation"

Search "navigation":
  THẤY note-42 vì từ nằm trong draft body.
  Label = "Bản nháp".

Search "stateflow":
  THẤY note-42 vì từ nằm trong draft body.

Search "không tồn tại":
  Empty state = "Không tìm thấy ghi chú phù hợp".
~~~

Trong thiết kế này, danh sách ưu tiên **draft preview** khi đã có draft. Vì vậy từ chỉ xuất hiện trong bản **notes cũ**, nhưng không còn trong draft mới, có thể không match kết quả; đây là lựa chọn nhất quán với nội dung đang render. Nếu muốn search cả phiên bản published và draft độc lập, cần xác định UX rõ để tránh kết quả gây hiểu nhầm.

## 12. Trạng thái ViewModel cho editor

Một editor có nhiều hơn hai trường title/body. Nó còn phải biết **đang tải**, **đã sửa gì chưa**, **đã commit draft chưa**, **đang ghi xuống Room**, **draft stale**, **lỗi** và **sau publish cần điều hướng đi đâu**.

### 12.1. State model

~~~kotlin
package com.example.notebook.ui.editor

sealed interface NoteEditorUiState {
    data object Loading : NoteEditorUiState
    data object NotFound : NoteEditorUiState

    data class Error(
        val message: String
    ) : NoteEditorUiState

    data class Editing(
        val noteId: String,
        val title: String,
        val body: String,
        val baseNoteRevision: Long?,
        val hasStoredDraft: Boolean,
        val isDirty: Boolean = false,
        val isBusy: Boolean = false,
        val isStale: Boolean = false,
        val message: String? = null
    ) : NoteEditorUiState
}

sealed interface EditorEffect {
    data object ReturnToList : EditorEffect
}
~~~

**isDirty=true** nghĩa là người dùng đã thay đổi buffer so với nội dung hiện được coi là đã nạp/commit trong ViewModel. Demo đặt dirty khi có sự kiện gõ (có thể conservative nếu user gõ rồi xóa trở về giá trị ban đầu). Một phiên bản production có thể so với **lastPersistedSnapshot** để không cảnh báo sai khi nội dung thực không đổi.

### 12.2. Khởi tạo editor và nhận sự kiện gõ

~~~kotlin
package com.example.notebook.ui.editor

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notebook.domain.EditorLoadResult
import com.example.notebook.domain.EditorWriteResult
import com.example.notebook.domain.NotebookStore
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val accountId: String,
    private val noteId: String,
    private val store: NotebookStore
) : ViewModel() {
    private val _ui =
        MutableStateFlow<NoteEditorUiState>(
            NoteEditorUiState.Loading
        )
    val ui: StateFlow<NoteEditorUiState> = _ui.asStateFlow()

    private val effectChannel =
        Channel<EditorEffect>(Channel.BUFFERED)
    val effects = effectChannel.receiveAsFlow()

    init {
        reload()
    }

    private fun reload() {
        viewModelScope.launch {
            try {
                _ui.value = NoteEditorUiState.Loading
                _ui.value = when (
                    val loaded = store.loadEditor(accountId, noteId)
                ) {
                    EditorLoadResult.NotFound ->
                        NoteEditorUiState.NotFound

                    is EditorLoadResult.Ready -> {
                        val doc = loaded.document
                        NoteEditorUiState.Editing(
                            noteId = doc.noteId,
                            title = doc.title,
                            body = doc.body,
                            baseNoteRevision =
                                doc.baseNoteRevision,
                            hasStoredDraft = doc.hasStoredDraft,
                            isStale = doc.draftIsStale
                        )
                    }
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _ui.value = NoteEditorUiState.Error(
                    "Không thể đọc ghi chú."
                )
            }
        }
    }

    fun onTitleChanged(value: String) {
        _ui.update { current ->
            if (current is NoteEditorUiState.Editing &&
                !current.isBusy && !current.isStale
            ) {
                current.copy(
                    title = value,
                    isDirty = true,
                    message = null
                )
            } else current
        }
    }

    fun onBodyChanged(value: String) {
        _ui.update { current ->
            if (current is NoteEditorUiState.Editing &&
                !current.isBusy && !current.isStale
            ) {
                current.copy(
                    body = value,
                    isDirty = true,
                    message = null
                )
            } else current
        }
    }

    // saveDraft/publish/discard sẽ được ghép ở mục 13.
}
~~~

**Quy tắc quan trọng:** `ViewModel` giữ buffer trong RAM để TextField không ghi SQLite ở mỗi recomposition. Chỉ hành động rõ ràng **Save Draft/Save Note** mới commit trong phiên bản capstone này. Tình huống app bị kill **trước khi lưu** có thể mất những ký tự cuối chưa commit; đây là giới hạn **được thông báo trung thực**, không phải lỗi Room.

### 12.3. Tại sao ViewModel không nhận Context/Activity làm state?

ViewModel không nên giữ reference trực tiếp tới Activity, NavController hoặc Composable callback dài hạn vì có thể gây leak và làm lifecycle khó kiểm soát. ViewModel phát **EditorEffect.ReturnToList**; route đang active quyết định `navController.popBackStack()`. Repository chịu trách nhiệm IO, không phải màn hình.

### 12.4. Khi draft stale

Giả sử:

~~~text
notes revision=8
note_drafts baseNoteRevision=7
~~~

Editor phải hiển thị trạng thái **“Bản ghi chú gốc đã thay đổi”** và tạm khóa Save Draft/Publish theo code demo. Không tự đổi baseNoteRevision sang 8 rồi publish vì có thể ghi đè nội dung người khác vừa lưu.

Một sản phẩm đầy đủ nên có **Resolve Conflict**: so bản draft với notes mới, cho user xem khác biệt và chọn merge/rebase, sau đó tạo snapshot mới với baseRevision hợp lệ. Bài capstone chỉ trình bày bước phát hiện/chặn an toàn; không giả vờ đã triển khai auto-merge xung đột.

## 13. ViewModel lưu bản nháp, publish và xử lý lỗi

### 13.1. Lưu nháp: khóa thao tác trong lúc transaction chạy

Bổ sung các phương thức dưới đây **bên trong cùng class NoteEditorViewModel** ở mục 12:

~~~kotlin
// Đặt bên trong NoteEditorViewModel.
fun saveDraft(exitAfterSaving: Boolean = false) {
    val snapshot =
        _ui.value as? NoteEditorUiState.Editing ?: return
    if (snapshot.isBusy || snapshot.isStale) return

    _ui.value = snapshot.copy(
        isBusy = true,
        message = null
    )

    viewModelScope.launch {
        try {
            when (
                val result = store.storeDraft(
                    accountId = accountId,
                    noteId = noteId,
                    title = snapshot.title,
                    body = snapshot.body,
                    baseNoteRevision = snapshot.baseNoteRevision
                )
            ) {
                EditorWriteResult.DraftStored -> {
                    _ui.update { current ->
                        if (current is NoteEditorUiState.Editing) {
                            current.copy(
                                hasStoredDraft = true,
                                isDirty = false,
                                isBusy = false,
                                message =
                                    "Đã lưu bản nháp trên thiết bị."
                            )
                        } else current
                    }
                    if (exitAfterSaving) {
                        effectChannel.send(
                            EditorEffect.ReturnToList
                        )
                    }
                }

                EditorWriteResult.Conflict -> {
                    markEditorFailure(
                        "Ghi chú gốc đã thay đổi. Cần đối soát.",
                        conflict = true
                    )
                }

                EditorWriteResult.NotFound -> {
                    _ui.value = NoteEditorUiState.NotFound
                }

                is EditorWriteResult.Invalid -> {
                    markEditorFailure(result.reason)
                }

                is EditorWriteResult.Published -> {
                    markEditorFailure(
                        "Kết quả không hợp lệ khi lưu nháp."
                    )
                }

                EditorWriteResult.AlreadySaved -> {
                    markEditorFailure(
                        "Kết quả không hợp lệ khi lưu nháp."
                    )
                }
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            markEditorFailure(
                "Không lưu được bản nháp. Hãy thử lại."
            )
        }
    }
}

private fun markEditorFailure(
    message: String,
    conflict: Boolean = false
) {
    _ui.update { current ->
        if (current is NoteEditorUiState.Editing) {
            current.copy(
                isBusy = false,
                isStale = current.isStale || conflict,
                message = message
            )
        } else current
    }
}
~~~

**Trình tự quan trọng:** `_ui.value.isBusy=true` được đặt **trước** khi khởi chạy coroutine. TextFields/Save buttons sẽ bị vô hiệu khi isBusy để người dùng không thay đổi buffer trong lúc ta đang commit snapshot. Chỉ khi Repository trả `DraftStored` mới xóa dirty và hiển thị “Đã lưu bản nháp”.

**Giới hạn cần biết:** Nếu process bị hủy đúng sau Room commit nhưng trước lúc ViewModel cập nhật state, dữ liệu **đã nằm trong Room**, dù UI có thể chưa kịp hiện thông báo. Khi mở lại editor, luôn load từ Room để khôi phục; không coi `onDispose` hay kết quả UI callback là bằng chứng dữ liệu bền.

### 13.2. Lưu chính thức: không đợi server

~~~kotlin
// Đặt bên trong NoteEditorViewModel.
fun publishNote() {
    val snapshot =
        _ui.value as? NoteEditorUiState.Editing ?: return
    if (snapshot.isBusy || snapshot.isStale) return

    _ui.value = snapshot.copy(
        isBusy = true,
        message = null
    )

    viewModelScope.launch {
        try {
            when (
                val result = store.publish(
                    accountId = accountId,
                    noteId = noteId,
                    title = snapshot.title,
                    body = snapshot.body,
                    baseNoteRevision = snapshot.baseNoteRevision
                )
            ) {
                is EditorWriteResult.Published -> {
                    // Room notes + outbox đã commit.
                    // WorkManager và server ACK thuộc giai đoạn sau.
                    effectChannel.send(
                        EditorEffect.ReturnToList
                    )
                }

                EditorWriteResult.AlreadySaved -> {
                    // Nội dung không khác notes; nếu có draft
                    // tương đương, Repository đã xóa draft.
                    effectChannel.send(
                        EditorEffect.ReturnToList
                    )
                }

                EditorWriteResult.Conflict -> {
                    markEditorFailure(
                        "Phiên bản ghi chú đã thay đổi.",
                        conflict = true
                    )
                }

                EditorWriteResult.NotFound -> {
                    _ui.value = NoteEditorUiState.NotFound
                }

                is EditorWriteResult.Invalid -> {
                    markEditorFailure(result.reason)
                }

                EditorWriteResult.DraftStored -> {
                    markEditorFailure(
                        "Kết quả không hợp lệ khi lưu ghi chú."
                    )
                }
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            markEditorFailure(
                "Lưu ghi chú thất bại. Nội dung đang soạn còn " +
                    "trên màn hình; hãy kiểm tra và thử lại."
            )
        }
    }
}
~~~

**Màn hình không gọi HTTP**, kể cả khi người dùng nhấn Lưu. Publish chỉ xác nhận local transaction và outbox, sau đó phát event trở về danh sách. Danh sách quan sát Room Flow sẽ cập nhật từ draft sang note chính thức.

**Đừng tạo outbox mới cho một lần bấm Lưu không thay đổi nội dung** khi nghiệp vụ không yêu cầu audit mỗi lần bấm. Nhánh `AlreadySaved` tránh upload trùng và chỉ được trả khi Repository đã đối chiếu nội dung/current revision trong transaction.

### 13.3. Xóa draft đã lưu theo quyết định rõ ràng

~~~kotlin
// Đặt bên trong NoteEditorViewModel.
fun deleteStoredDraftAndExit() {
    val snapshot =
        _ui.value as? NoteEditorUiState.Editing ?: return
    if (snapshot.isBusy || !snapshot.hasStoredDraft) return

    _ui.value = snapshot.copy(isBusy = true)
    viewModelScope.launch {
        try {
            store.discardStoredDraft(accountId, noteId)
            effectChannel.send(
                EditorEffect.ReturnToList
            )
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            markEditorFailure(
                "Không xóa được bản nháp. Hãy thử lại."
            )
        }
    }
}
~~~

**Hành động này xóa toàn bộ bản nháp đã commit**, không phải chỉ bỏ vài ký tự người dùng vừa sửa sau lần lưu gần nhất. Vì thế UI bắt buộc hiện **dialog xác nhận** trước khi gọi. Nếu ghi chú chính thức tồn tại, nó **không bị xóa**.

### 13.4. Khi xung đột, ViewModel làm gì?

Nếu Repository trả Conflict, `isStale=true`, disable Save và nêu rõ lý do. Để tiếp tục:

1. Đọc note chính thức hiện tại và draft cũ bằng một use-case **Resolve Conflict**.
2. Cho user so sánh title/body; không tự bỏ nội dung đã soạn.
3. Sau khi user chọn merge/replace có hiểu biết, tạo snapshot hợp lệ với base revision mới.
4. Ghi bằng transaction có điều kiện và test hai phiên chỉnh sửa đồng thời.

**Trong ví dụ capstone, Resolve Conflict chưa được triển khai**. Nút lưu bị khóa có chủ đích, không tự “chữa” bằng cách gán baseRevision mới cho một draft cũ rồi ghi đè.

### 13.5. Ranh giới UX khi quá trình lưu đang chạy

Khi `isBusy=true`, màn editor:

- Vô hiệu TextField và các nút Save để tránh thay đổi sau khi snapshot được lấy.
- Cho người dùng biết “Đang lưu trên thiết bị...”.
- Back không nên tự rời màn khi transaction chưa biết kết quả; UI có thể chặn Back hoặc giải thích đang lưu.
- Không có vòng network spinner dài vô hạn vì Room transaction là local; nếu bị chậm, debug IO/query/lock và threading.
- Nếu save thất bại, giữ nguyên title/body trong `Editing`, `isDirty=true` để user thử lại.

**Không bắt mọi Exception rồi nói “Đã lưu”**: báo thành công chỉ với kết quả `DraftStored` hoặc `Published` tương ứng.

## 14. Compose editor: thao tác, Back và cảnh báo mất dữ liệu

### 14.1. Màn editor đầy đủ với các hành động

~~~kotlin
package com.example.notebook.ui.editor

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NoteEditorScreen(
    viewModel: NoteEditorViewModel,
    onBackToList: () -> Unit
) {
    val state by
        viewModel.ui.collectAsStateWithLifecycle()
    var showBackDialog by remember {
        mutableStateOf(false)
    }
    var showDeleteDialog by remember {
        mutableStateOf(false)
    }

    LaunchedEffect(viewModel) {
        viewModel.effects.collect { effect ->
            if (effect == EditorEffect.ReturnToList) {
                onBackToList()
            }
        }
    }

    BackHandler(enabled = true) {
        val editing = state as? NoteEditorUiState.Editing
        when {
            editing?.isBusy == true -> Unit
            editing?.isDirty == true ->
                showBackDialog = true
            else -> onBackToList()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Chỉnh sửa ghi chú") }
            )
        }
    ) { padding ->
        when (val current = state) {
            NoteEditorUiState.Loading -> {
                Text(
                    "Đang tải bản ghi chú...",
                    modifier = Modifier.padding(padding)
                )
            }

            NoteEditorUiState.NotFound -> {
                Text(
                    "Không tìm thấy ghi chú trong tài khoản này.",
                    modifier = Modifier.padding(padding)
                )
            }

            is NoteEditorUiState.Error -> {
                Text(
                    current.message,
                    modifier = Modifier.padding(padding)
                )
            }

            is NoteEditorUiState.Editing -> {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(padding)
                        .verticalScroll(
                            rememberScrollState()
                        )
                        .padding(16.dp),
                    verticalArrangement =
                        Arrangement.spacedBy(12.dp)
                ) {
                    if (current.isStale) {
                        Text(
                            "Bản gốc đã thay đổi. " +
                                "Cần giải quyết xung đột trước khi lưu."
                        )
                    }

                    OutlinedTextField(
                        value = current.title,
                        onValueChange =
                            viewModel::onTitleChanged,
                        label = { Text("Tiêu đề") },
                        singleLine = true,
                        enabled = !current.isBusy &&
                            !current.isStale,
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("editor.title")
                    )

                    OutlinedTextField(
                        value = current.body,
                        onValueChange =
                            viewModel::onBodyChanged,
                        label = { Text("Nội dung") },
                        enabled = !current.isBusy &&
                            !current.isStale,
                        minLines = 6,
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("editor.body")
                    )

                    Text(
                        when {
                            current.isBusy ->
                                "Đang lưu trên thiết bị..."
                            current.isDirty ->
                                "Thay đổi chưa được lưu."
                            current.hasStoredDraft ->
                                "Đang xem bản nháp đã lưu."
                            else ->
                                "Đang xem ghi chú đã lưu."
                        },
                        modifier = Modifier.testTag(
                            "editor.saveState"
                        )
                    )

                    current.message?.let { message ->
                        Text(
                            message,
                            modifier = Modifier.testTag(
                                "editor.message"
                            )
                        )
                    }

                    Row(
                        horizontalArrangement =
                            Arrangement.spacedBy(8.dp)
                    ) {
                        Button(
                            enabled = !current.isBusy &&
                                !current.isStale,
                            onClick = {
                                viewModel.saveDraft()
                            },
                            modifier = Modifier.testTag(
                                "editor.saveDraft"
                            )
                        ) {
                            Text("Lưu bản nháp")
                        }

                        Button(
                            enabled = !current.isBusy &&
                                !current.isStale,
                            onClick = viewModel::publishNote,
                            modifier = Modifier.testTag(
                                "editor.publish"
                            )
                        ) {
                            Text("Lưu ghi chú")
                        }
                    }

                    if (current.hasStoredDraft) {
                        TextButton(
                            enabled = !current.isBusy,
                            onClick = {
                                showDeleteDialog = true
                            }
                        ) {
                            Text("Xóa bản nháp đã lưu")
                        }
                    }
                }
            }
        }
    }

    if (showBackDialog) {
        AlertDialog(
            onDismissRequest = {
                showBackDialog = false
            },
            title = {
                Text("Thay đổi chưa lưu")
            },
            text = {
                Text(
                    "Bạn muốn lưu bản nháp trước khi rời màn " +
                        "hay bỏ các thay đổi chưa lưu?"
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        showBackDialog = false
                        viewModel.saveDraft(
                            exitAfterSaving = true
                        )
                    }
                ) {
                    Text("Lưu nháp và thoát")
                }
            },
            dismissButton = {
                Row {
                    TextButton(
                        onClick = {
                            showBackDialog = false
                            onBackToList()
                        }
                    ) {
                        Text("Bỏ thay đổi mới")
                    }
                    TextButton(
                        onClick = {
                            showBackDialog = false
                        }
                    ) {
                        Text("Ở lại")
                    }
                }
            }
        )
    }

    if (showDeleteDialog) {
        AlertDialog(
            onDismissRequest = {
                showDeleteDialog = false
            },
            title = {
                Text("Xóa bản nháp đã lưu?")
            },
            text = {
                Text(
                    "Bản ghi chú đã lưu chính thức sẽ được giữ " +
                        "nguyên, nếu đã tồn tại."
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        showDeleteDialog = false
                        viewModel.deleteStoredDraftAndExit()
                    }
                ) {
                    Text("Xóa bản nháp")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = {
                        showDeleteDialog = false
                    }
                ) {
                    Text("Hủy")
                }
            }
        )
    }
}
~~~

**Chú ý bố cục trên thiết bị:** `Column.verticalScroll` phù hợp editor demo nhưng trên điện thoại nhỏ/IME mở, hai nút Save có thể không còn vừa một Row. Sản phẩm cần responsive layout, dùng `WindowInsets/imePadding` thích hợp và test font scale lớn, gesture navigation, TalkBack; **không chỉ nhìn screenshot khi bàn phím đóng**.

### 14.2. Quy tắc Back theo trạng thái

| Trạng thái | Khi người dùng Back |
| --- | --- |
| Loading/Error/NotFound | Quay về danh sách (sau khi không có thao tác IO đang commit). |
| Editing, dirty=false | Quay về; bản draft đã commit trước đó vẫn ở Room. |
| Editing, dirty=true | Mở xác nhận **Lưu nháp và thoát / Bỏ thay đổi mới / Ở lại**. |
| Editing, isBusy=true | Tạm chặn Back hoặc cung cấp trạng thái chờ; không rời trước khi rõ kết quả transaction. |
| Editing, isStale=true | Hiển thị cảnh báo, khóa Save và chuyển tới luồng resolve nếu có. |

**“Bỏ thay đổi mới” ở dialog Back không xóa draft đã commit.** Nó bỏ **buffer chưa lưu** và quay về danh sách. Muốn xóa draft đã lưu phải qua nút **Xóa bản nháp đã lưu** và xác nhận riêng.

### 14.3. Không hứa process death sẽ gọi onDispose

Khi người dùng bấm **Lưu nháp và thoát**, UI chờ Repository commit rồi nhận event ReturnToList. Nếu process bị kill **trước commit**, không có lời hứa bản nháp cuối đã bền. Nếu process chết **sau commit**, Row trong Room còn và được load khi mở lại. **Không đặt một `DisposableEffect.onDispose` gọi suspend save rồi tin nó luôn chạy hoàn tất**: hệ điều hành có thể kết thúc process đột ngột.

### 14.4. SavedStateHandle khác Room

`SavedStateHandle` có thể hỗ trợ khôi phục UI state ngắn hạn từ hệ thống theo điều kiện Android, nhưng:

- Không phải database hoặc kho nội dung dài đáng tin cho ghi chú.
- Không dùng để truyền toàn bộ body lớn qua navigation saved state.
- Dữ liệu được khôi phục phụ thuộc lifecycle/process/task; không bảo đảm sau force-stop/uninstall.
- **Row draft đã commit trong Room** mới là nguồn phục hồi nội dung mà người dùng đã xác nhận lưu.

Một giải pháp nâng cao có thể kết hợp `SavedStateHandle` cho **cursor position, selected tab hoặc draft buffer nhỏ** và Room cho nội dung đã commit, nhưng phải truyền đạt rõ **dữ liệu nào là bền**.

## 15. Navigation Compose: danh sách và editor dùng chung Repository

### 15.1. Routes nhận noteId, không nhận body

~~~text
notes                  → NotesListScreen
editor/{noteId}        → NoteEditorScreen

notes → [Tạo mới]
      → Repository tạo note_drafts row có UUID mới
      → nav.navigate("editor/<id>")

notes → [Chạm thẻ]
      → nav.navigate("editor/<noteId>")

editor → [Lưu ghi chú thành công]
       → event ReturnToList
       → nav.popBackStack()
       → Room Flow trên notes list phát bản mới
~~~

**Bắt buộc tạo bản nháp mới trước navigation.** Nếu chỉ tự phát UUID trong route rồi điều hướng nhưng không tạo row, Repository `loadEditor()` sẽ trả NotFound. Ngược lại, nếu vừa tạo row xong nhưng navigation thất bại, row draft còn bền và có thể hiện trên danh sách để mở sau.

### 15.2. Factory cho hai ViewModel

~~~kotlin
package com.example.notebook.nav

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.example.notebook.domain.NotebookStore
import com.example.notebook.ui.editor.NoteEditorViewModel
import com.example.notebook.ui.list.NotesListViewModel

object NotebookViewModelFactories {
    fun list(
        accountId: String,
        store: NotebookStore
    ): ViewModelProvider.Factory =
        object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(
                modelClass: Class<T>
            ): T {
                require(
                    modelClass.isAssignableFrom(
                        NotesListViewModel::class.java
                    )
                )
                return NotesListViewModel(
                    accountId, store
                ) as T
            }
        }

    fun editor(
        accountId: String,
        noteId: String,
        store: NotebookStore
    ): ViewModelProvider.Factory =
        object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(
                modelClass: Class<T>
            ): T {
                require(
                    modelClass.isAssignableFrom(
                        NoteEditorViewModel::class.java
                    )
                )
                return NoteEditorViewModel(
                    accountId, noteId, store
                ) as T
            }
        }
}
~~~

Factory trên đơn giản để người học thấy dependency được cấp từ bên ngoài, không gọi `Room.databaseBuilder` trong từng ViewModel. Khi hệ thống dùng Hilt/DI có sẵn, dùng ViewModel assisted injection/SavedStateHandle phù hợp; **không bắt buộc tạo manual factory nếu dự án đã có DI chuẩn**.

### 15.3. NavHost dùng ViewModel theo NavBackStackEntry

~~~kotlin
package com.example.notebook.nav

import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.example.notebook.domain.NotebookStore
import com.example.notebook.ui.editor.NoteEditorScreen
import com.example.notebook.ui.editor.NoteEditorViewModel
import com.example.notebook.ui.list.NotesListScreen
import com.example.notebook.ui.list.NotesListViewModel

@Composable
fun NotebookNavHost(
    accountId: String,
    store: NotebookStore
) {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "notes"
    ) {
        composable("notes") { entry ->
            val factory = remember(accountId, store) {
                NotebookViewModelFactories.list(
                    accountId, store
                )
            }
            val listVm: NotesListViewModel = viewModel(
                viewModelStoreOwner = entry,
                factory = factory
            )

            NotesListScreen(
                viewModel = listVm,
                onOpenEditor = { noteId ->
                    navController.navigate(
                        "editor/" + Uri.encode(noteId)
                    )
                }
            )
        }

        composable("editor/{noteId}") { entry ->
            val noteId =
                entry.arguments?.getString("noteId")
                    ?: return@composable
            val factory = remember(
                accountId, noteId, store
            ) {
                NotebookViewModelFactories.editor(
                    accountId, noteId, store
                )
            }
            val editorVm: NoteEditorViewModel = viewModel(
                viewModelStoreOwner = entry,
                factory = factory
            )

            NoteEditorScreen(
                viewModel = editorVm,
                onBackToList = {
                    navController.popBackStack()
                }
            )
        }
    }
}
~~~

**Điểm kỹ thuật:**

- ViewModel được scope vào `NavBackStackEntry`, không được khởi tạo tay mỗi lần Composable recompose.
- NoteId có `Uri.encode` trước khi chèn vào route để ký tự đặc biệt không phá đường dẫn; trong demo UUID thường đủ an toàn nhưng vẫn nên làm đúng.
- **Không đưa accountId từ route chưa được xác thực** làm nguồn quyền truy cập; `accountId` đến từ session/host hợp lệ.
- Khi editor bị tạo lại do process recreation, ViewModel mới gọi `loadEditor(accountId,noteId)` và lấy nội dung **đã commit trong Room**.
- Với app multi-account, khi session đổi A→B phải **reset/re-key graph và ViewModelStore** hoặc chuyển account trong owner rõ ràng, tránh reuse editor A ở màn B.

### 15.4. Khởi tạo một RoomDatabase cho application

~~~kotlin
package com.example.notebook

import android.app.Application
import androidx.room.Room
import com.example.notebook.data.NotebookDatabase
import com.example.notebook.data.RoomNotebookStore
import com.example.notebook.domain.NotebookClock
import com.example.notebook.domain.NotebookIdFactory
import com.example.notebook.domain.NotebookStore
import com.example.notebook.domain.SyncScheduler
import java.util.UUID

class NotebookApplication : Application() {
    val database: NotebookDatabase by lazy {
        Room.databaseBuilder(
            applicationContext,
            NotebookDatabase::class.java,
            "offline_notebook.db"
        ).build()
    }

    val store: NotebookStore by lazy {
        RoomNotebookStore(
            db = database,
            clock = NotebookClock {
                System.currentTimeMillis()
            },
            ids = NotebookIdFactory {
                UUID.randomUUID().toString()
            },
            scheduler = SyncScheduler { _ ->
                // CHẾ ĐỘ DEMO LOCAL:
                // notes + outbox lưu trong Room.
                // Chưa kết nối backend/Worker thật.
            }
        )
    }
}
~~~

**Cảnh báo minh bạch:** Scheduler trong đoạn trên là **No-op chỉ dành cho demo local**, nên sau Publish, outbox vẫn PENDING đến khi bạn tích hợp Worker thật. Không đánh dấu SYNCED hoặc tuyên bố đã đồng bộ server vì đoạn code này. Ứng dụng production phải thay bằng WorkManager scheduler và engine API đã kiểm thử, kèm cơ chế reconcile pending.

### 15.5. MainActivity và account scope ví dụ

~~~kotlin
package com.example.notebook

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import com.example.notebook.nav.NotebookNavHost

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val app = application as NotebookApplication

        setContent {
            MaterialTheme {
                NotebookNavHost(
                    accountId = "acct-A",
                    store = app.store
                )
            }
        }
    }
}
~~~

**`"acct-A"` là scope giả định chỉ phục vụ bài học.** Khi làm app thật, lấy accountId từ SessionRepository/đăng nhập đã xác thực, reset graph khi đổi account và kiểm tra quyền truy cập trên backend. Không lấy account từ một Intent extra tùy ý để mở dữ liệu của người khác.

### 15.6. Điều gì xảy ra khi Activity tái tạo?

~~~text
T0: user mở editor note-42; note_drafts đã commit bản D1.
T1: Activity bị tạo lại vì rotation.
T2: Navigation khôi phục route editor/note-42 theo điều kiện.
T3: ViewModel/editor mới nếu cần đọc Room.
T4: note_drafts D1 được load.
T5: TextField hiện nội dung bản nháp D1.
~~~

**Nếu T1 xảy ra khi user vừa gõ ký tự mới chưa bấm lưu nháp**, D1 vẫn tồn tại nhưng ký tự mới có thể chỉ ở ViewModel RAM và mất khi process bị kill. Rotation thông thường có thể giữ ViewModel, nhưng **không được hứa mọi thay đổi chưa lưu tồn tại sau mọi kiểu process death**.

### 15.7. Tác dụng của remember trong thiết kế này

- `rememberNavController()` giữ controller trong composition theo lifecycle của NavHost.
- `remember(accountId,noteId,store)` tránh tạo factory mới mỗi recompose.
- `remember { mutableStateOf(showBackDialog) }` chỉ giữ **trạng thái dialog UI tạm**, không giữ nội dung ghi chú lâu dài.
- `StateFlow` từ ViewModel giữ TextField buffer trong phiên editor.
- **Room** mới giữ **draft/note đã commit**.

**Không dùng `rememberSaveable` thay thế Room cho body ghi chú dài**; nội dung lớn có thể vượt giới hạn saved-state Bundle và không đáp ứng yêu cầu dữ liệu bền sau force-stop.

## 16. Ranh giới với WorkManager và đồng bộ ngoại tuyến

Bài đang tập trung vào **danh sách, tìm kiếm, editor và draft**. Tuy vậy, khi nhấn **Lưu ghi chú**, ứng dụng offline-first vẫn cần một **nghĩa vụ đồng bộ** được ghi bền. Vì vậy Repository đã INSERT row vào `sync_outbox` trong cùng transaction với note.

### 16.1. Minh họa việc nối scheduler thực

Nếu dự án đã có một `NotebookOutboxWorker` được triển khai đúng với engine đồng bộ của các chương trước, `SyncScheduler` có thể dùng WorkManager:

~~~kotlin
package com.example.notebook.sync

import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import com.example.notebook.domain.SyncScheduler

class WorkManagerSyncScheduler(
    context: Context
) : SyncScheduler {
    private val manager =
        WorkManager.getInstance(
            context.applicationContext
        )

    override fun requestAccountSync(accountId: String) {
        require(accountId.isNotBlank())
        val work =
            OneTimeWorkRequestBuilder<NotebookOutboxWorker>()
                .setInputData(
                    workDataOf("accountId" to accountId)
                )
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .addTag("notebook-sync:" + accountId)
                .build()

        manager.enqueueUniqueWork(
            "notebook-sync:" + accountId,
            ExistingWorkPolicy.KEEP,
            work
        )
    }
}
~~~

**Đây là adapter tích hợp**, **không phải Worker đầy đủ**: ký hiệu `NotebookOutboxWorker` là class **phải được cài đặt trong module đồng bộ riêng**, với backend API, token account, DAO claim/ACK, retry/backoff, WorkerFactory và reconciliation. Đừng copy adapter rồi tuyên bố đồng bộ server đã hoạt động khi Worker chưa tồn tại.

### 16.2. Worker thật cần những trách nhiệm gì?

~~~text
Worker nhận accountId đã được host/WorkData gắn scope
               │
               ▼
Đọc outbox actionables của accountId
               │
               ▼
Không có việc? → Kết thúc nhanh, không gọi HTTP
               │
               ▼
Có việc → claim operation, giữ operationId + snapshot
               │
               ▼
Lấy credential ĐÚNG accountId
               │
               ▼
Gửi HTTP theo contract (batch nếu được)
               │
               ▼
Nhận ACK (đúng account/note/operation/revision?)
               │
               ▼
Room transaction update ACKED / note SYNCED nếu phù hợp
               │
               ▼
Reconcile thêm pending / retry nếu cần
~~~

**Không dùng `ExistingWorkPolicy.KEEP` như chứng minh không bao giờ bị sót một thao tác**: Work cũ có thể RUNNING lúc user publish note mới, enqueue mới bị bỏ ngay sau lần quét cuối. Cần **queue drain và reconciliation sau work/app startup**, hoặc một chiến lược lập lịch có bằng chứng đáp ứng yêu cầu thực tế.

### 16.3. Không biến bản nháp thành operation sync ngoài ý muốn

~~~text
onTitleChanged / onBodyChanged  → chỉ ViewModel state
saveDraft()                     → note_drafts Room
publishNote()                   → notes + sync_outbox Room
sync Worker                     → đọc sync_outbox, không đọc RAM TextField
~~~

**Chính sách của bài:** Draft local không được upload. Nếu ứng dụng thực tế có “đồng bộ bản nháp giữa thiết bị”, cần thiết kế rõ **privacy, conflict, retention, idempotency và server representation** cho draft, thay vì âm thầm đưa mọi chữ người dùng đang gõ lên network.

### 16.4. 401, 409, timeout không được ảnh hưởng lưu local

| Điều kiện server | Notes/draft sau Publish | Outbox | UI nên hiển thị |
| --- | --- | --- | --- |
| Offline hoặc timeout | Notes đã local commit; draft đã xóa | PENDING/WAITING_RETRY | “Đã lưu trên thiết bị, chờ đồng bộ”. |
| HTTP 401 | Notes còn nguyên | AUTH_REQUIRED theo engine | “Cần đăng nhập lại để đồng bộ”. |
| HTTP 409/412 | Notes local vẫn còn | CONFLICT theo engine | “Cần xử lý xung đột”. |
| HTTP 200 ACK đúng | Notes cập nhật serverVersion, SYNCED nếu revision phù hợp | ACKED | “Đã đồng bộ”. |
| HTTP 200 nhưng ACK sai operationId | Không mark SYNCED | Vẫn chờ/flag lỗi | Không tuyên bố hoàn tất. |
| Server commit rồi client mất response | Notes local còn | Retry cùng operationId/payload | Chờ ACK hợp lệ, không tạo side effect mới. |

**Trạng thái của bảng chỉ minh họa hợp đồng sync**, vì schema Outbox của bài mới có state cơ bản; engine production phải bổ sung cột error/retry và lưu transition bằng transaction. Học viên không được sửa trực tiếp `syncState="SYNCED"` chỉ để có nhãn xanh trong danh sách.

### 16.5. App bị kill giữa Room commit và enqueue

~~~text
T0: Room notes + outbox COMMIT.
T1: Process bị kill trước scheduler.requestAccountSync.
T2: Không có WorkRequest mới, nhưng outbox PENDING tồn tại.
T3: App mở lại hoặc cơ chế reconcile được đánh thức.
T4: Đọc outbox có operation actionable, enqueue lại đúng account.
T5: Worker gửi khi được phép và xử lý ACK.
~~~

**Không giữ một flag `alreadyEnqueued=true` chỉ trong ViewModel** để quyết định bỏ qua tất cả reconcile; flag biến mất sau process death và không phản ánh database của WorkManager.

### 16.6. Cách bảo vệ dữ liệu theo tài khoản

Khi user logout A rồi login B:

- Editor/NavHost của A phải không được reuse trong scope B.
- Room query **WHERE accountId=:accountId**, và input work name có scope account rõ.
- Worker không lấy token của “người dùng đang foreground” nếu operation thuộc A.
- Draft body, cache và search của A không xuất hiện trong UI B.
- Nếu xóa dữ liệu A theo yêu cầu user, cần policy rõ cho **draft + notes + pending outbox** (không vô tình sync lại một bản mà user yêu cầu xóa).
- Với server, backend luôn kiểm tra authorization; filter SQLite ở client **không thay thế quyền server**.

## 17. Vòng đời draft: đúng những gì được và chưa được khôi phục

### 17.1. Sáu mốc để phân biệt RAM với Room

~~~text
S0: Note v7 đã lưu; không có draft.

S1: Editor mở note v7.
    ViewModel title/body nạp từ Room.
    Không có thay đổi mới.

S2: User gõ title/body mới.
    ViewModel isDirty=true.
    Room notes v7 không đổi, draft chưa có nội dung mới.

S3: User nhấn "Lưu bản nháp".
    Room note_drafts commit.
    ViewModel hasStoredDraft=true, isDirty=false.

S4: User rời app rồi mở lại từ list.
    Room trả draft đã lưu, editor khôi phục đúng nội dung S3.

S5: User nhấn "Lưu ghi chú".
    Room transaction notes v8, delete draft, insert outbox.
    List cập nhật theo Flow.
~~~

**Process death ở S2** có thể mất thay đổi chưa commit; **process death sau S3** không được làm mất draft đã ghi Room (trừ vấn đề storage hỏng, user xóa data hoặc logic migration không an toàn). Không gắn nhãn “đã lưu nháp” trong S2.

### 17.2. Tạo mới và bản nháp rỗng

Ngay khi user bấm **+**, Repository tạo row draft rỗng để route editor có thể mở và để user quay lại tìm bản nháp. Nếu người dùng thoát ngay mà không gõ, danh sách có thể hiển thị **“Không có tiêu đề — Bản nháp”**.

Đây là một lựa chọn UX hợp lệ, nhưng có thể phát sinh nhiều draft rỗng nếu người dùng bấm + liên tục. Những cách xử lý:

1. Khi tạo mới, disable nút + trong lúc tạo và chờ event điều hướng.
2. Khi Back một draft mới **rỗng và không thay đổi**, hỏi có muốn hủy draft trống không.
3. Định nghĩa cleanup draft rỗng cũ **có giới hạn và có khả năng người dùng hiểu/kiểm soát**.
4. Không dọn draft có nội dung chỉ vì “đã 7 ngày” nếu chưa có retention policy được thông báo.

**Bài demo giữ draft rỗng** cho dễ kiểm thử và vì tạo draft đã commit. Người học có thể thực hiện bài tập bổ sung cleanup có confirm.

### 17.3. Auto-save và “chống mất dữ liệu” là hai lời hứa khác nhau

Nếu bạn thêm autosave mỗi 500 ms:

~~~text
User gõ:     A ── B ── C ───(ngừng)─── D
Debounce:                  save ABC      (chưa save D)
Process kill ngay sau D:
  Room có ABC, chưa chắc có D.
~~~

Muốn tuyên bố **“mỗi ký tự được lưu bền”**, cần ghi đúng thời điểm, có ack commit và xử lý thứ tự IO; điều đó có chi phí DB và độ trễ. Một thiết kế thực dụng thường có:

- Autosave theo debounce để giảm nguy cơ mất dữ liệu.
- Nút **Lưu bản nháp** explicit và chỉ xác nhận sau commit.
- Cảnh báo thay đổi chưa lưu khi Back.
- Trạng thái **“Đang lưu…” / “Đã lưu lúc…”** phản ánh kết quả commit.
- Tests process death ở trước/trong/sau transaction.

**Không dùng autosave để bỏ hết quy tắc khi Back hoặc xung đột**: một coroutine save có thể bị cancel, lỗi database hoặc ghi đè dữ liệu phiên khác.

### 17.4. Xung đột sau khi lưu một bản nháp cũ

~~~text
T0: Notes acct-A/note-42 revision=7.
T1: Editor A tạo draft baseNoteRevision=7, lưu bản nháp D.
T2: Editor B (cùng account) publish nội dung khác → notes rev=8.
T3: Editor A mở lại draft D.
T4: loadEditor() phát hiện 7 != 8 → draftIsStale=true.
T5: UI chặn Save/Publish, yêu cầu resolve.
~~~

**Không tự “bump” draft baseRevision thành 8 trong SQLite chỉ để qua điều kiện WHERE.** Điều đó che xung đột có thể làm mất thay đổi được B lưu. Tính năng hoàn chỉnh cần hiển thị so sánh và cho user chọn merge/rewrite theo chính sách.

### 17.5. Backup/restore và dữ liệu nhạy cảm

Draft có thể chứa thông tin chưa sẵn sàng công bố. Vì vậy:

- Không log body/title thật vào Crashlytics, WorkData, analytics hoặc screenshot public.
- Xem xét Android backup/data-extraction rules, mã hóa lưu trữ và security policy nếu app lưu dữ liệu nhạy cảm.
- Nếu app có tài khoản, logout/account deletion cần định nghĩa xử lý draft local và những operation chưa sync.
- RoomDatabase file có thể nằm trong backup nếu bạn cho phép; **đừng mặc định bản nháp riêng tư được mã hóa chỉ vì dùng Room**.
- Khi dùng SAF import/tệp đính kèm, lưu URI grant/metadata hợp lệ, không coi content URI là đường dẫn filesystem vô hạn.

**Đặc biệt:** “Lưu nháp trên thiết bị” là một hành động về quyền riêng tư; không tự thêm sync cloud cho draft khi product chưa giải thích/cho người dùng kiểm soát.

## 18. Room instrumented tests: giao dịch và dữ liệu thật

**Một unit test fake Repository không chứng minh SQL transaction đúng.** Các bất biến notes/drafts/outbox cần được chạy với Room + SQLite thực trong **androidTest**. Ví dụ sau dùng Room in-memory để mỗi @Test có dữ liệu riêng, không phá database người dùng.

### 18.1. Khởi tạo Room in-memory

~~~kotlin
package com.example.notebook

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.notebook.data.NotebookDatabase
import com.example.notebook.data.NoteEntity
import com.example.notebook.data.SyncOutboxEntity
import com.example.notebook.data.RoomNotebookStore
import com.example.notebook.domain.EditorWriteResult
import com.example.notebook.domain.NotebookClock
import com.example.notebook.domain.NotebookIdFactory
import com.example.notebook.domain.SyncScheduler
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookRepositoryRoomTest {
    private lateinit var db: NotebookDatabase
    private val syncRequests = mutableListOf<String>()

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context, NotebookDatabase::class.java
        ).build()
        syncRequests.clear()
    }

    @After
    fun tearDown() {
        if (::db.isInitialized) db.close()
    }

    private fun repository(
        nextId: () -> String
    ): RoomNotebookStore = RoomNotebookStore(
        db = db,
        clock = NotebookClock { 2_000L },
        ids = NotebookIdFactory { nextId() },
        scheduler = SyncScheduler {
            syncRequests.add(it)
        }
    )

    @Test
    fun newDraftIsVisibleAndPublishCreatesOutbox() = runBlocking {
        val ids = listOf("note-new", "operation-new")
        var next = 0
        val store = repository { ids[next++] }

        val noteId = store.createNewDraft("acct-A")
        assertEquals("note-new", noteId)

        val before = store.observeCards("acct-A").first()
        assertEquals(1, before.size)
        assertTrue(before.single().hasDraft)
        assertEquals("note-new", before.single().noteId)

        val draftResult = store.storeDraft(
            accountId = "acct-A",
            noteId = noteId,
            title = "Ý tưởng Compose",
            body = "Thiết kế màn hình chính",
            baseNoteRevision = null
        )
        assertEquals(
            EditorWriteResult.DraftStored,
            draftResult
        )
        assertEquals(null, db.noteDao().find("acct-A", noteId))
        assertEquals(
            "Ý tưởng Compose",
            db.draftDao().find("acct-A", noteId)?.title
        )

        val publish = store.publish(
            accountId = "acct-A",
            noteId = noteId,
            title = "Ý tưởng Compose",
            body = "Thiết kế màn hình chính",
            baseNoteRevision = null
        )
        assertTrue(publish is EditorWriteResult.Published)

        val note = db.noteDao().find("acct-A", noteId)
        assertEquals(1L, note?.localRevision)
        assertEquals("PENDING", note?.syncState)
        assertEquals(
            null,
            db.draftDao().find("acct-A", noteId)
        )

        val outbox =
            db.outboxDao().snapshotForDiagnostics("acct-A")
        assertEquals(1, outbox.size)
        assertEquals(
            "operation-new", outbox.single().operationId
        )
        assertEquals(1L, outbox.single().noteRevision)
        assertEquals("PENDING", outbox.single().state)
        assertEquals(listOf("acct-A"), syncRequests)

        val after = store.observeCards("acct-A").first()
        assertEquals(1, after.size)
        assertFalse(after.single().hasDraft)
        assertEquals(
            "Ý tưởng Compose", after.single().title
        )
    }
}
~~~

**Đây là test mẫu hoàn chỉnh cho happy path Room**, nhưng cần các dependencies trong mục 4, Room KSP, AndroidJUnit runner và cấu hình build thực. Nó xác minh tạo draft mới, lưu nháp không tạo note, publish tạo notes/outbox, xóa draft và trả về danh sách có nhãn đúng.

**Chú ý:** `syncRequests` là fake scheduler; `listOf("acct-A")` chỉ chứng minh Repository yêu cầu schedule đúng account, không chứng minh WorkManager đã chạy hay backend đã ACK.

### 18.2. Test cập nhật ghi chú cũ v7 → v8

Trong class test ở trên, thêm:

~~~kotlin
@Test
fun editingExistingNoteKeepsOriginalUntilPublish() = runBlocking {
    db.noteDao().upsert(
        NoteEntity(
            accountId = "acct-A",
            noteId = "note-42",
            title = "Kế hoạch học Compose",
            body = "Ôn StateFlow và Room",
            localRevision = 7L,
            serverVersion = 6L,
            syncState = "SYNCED",
            updatedAtMillis = 1_000L
        )
    )
    val store = repository { "op-42-v8" }

    val savedDraft = store.storeDraft(
        "acct-A", "note-42",
        title = "Kế hoạch Compose tuần này",
        body = "Ôn Navigation và StateFlow",
        baseNoteRevision = 7L
    )
    assertEquals(
        EditorWriteResult.DraftStored, savedDraft
    )

    val before = db.noteDao().find("acct-A", "note-42")
    assertEquals(7L, before?.localRevision)
    assertEquals(
        "Kế hoạch học Compose", before?.title
    )
    assertEquals(
        "Kế hoạch Compose tuần này",
        store.observeCards("acct-A").first().single().title
    )
    assertTrue(
        store.observeCards("acct-A").first().single().hasDraft
    )
    assertTrue(syncRequests.isEmpty())

    val published = store.publish(
        "acct-A", "note-42",
        title = "Kế hoạch Compose tuần này",
        body = "Ôn Navigation và StateFlow",
        baseNoteRevision = 7L
    )
    assertTrue(published is EditorWriteResult.Published)

    val after = db.noteDao().find("acct-A", "note-42")
    assertEquals(8L, after?.localRevision)
    assertEquals(
        "Kế hoạch Compose tuần này", after?.title
    )
    assertEquals(
        null,
        db.draftDao().find("acct-A", "note-42")
    )
    assertEquals(1, db.outboxDao().countPending("acct-A"))
    assertEquals(listOf("acct-A"), syncRequests)
}
~~~

**Test phải phân biệt:** Lưu bản nháp **không tăng revision của notes** và **không enqueue sync**. Lưu chính thức mới tăng revision 7→8, tạo một outbox operation và cập nhật danh sách bằng Room Flow.

### 18.3. Test xung đột revision

~~~kotlin
@Test
fun staleEditorCannotOverwriteNewerPublishedNote() = runBlocking {
    db.noteDao().upsert(
        NoteEntity(
            "acct-A", "note-42",
            title = "Bản mới từ editor B",
            body = "Nội dung v8",
            localRevision = 8L,
            serverVersion = 7L,
            syncState = "PENDING",
            updatedAtMillis = 3_000L
        )
    )
    val store = repository { "op-should-not-be-used" }
    val result = store.publish(
        "acct-A", "note-42",
        title = "Editor A cũ",
        body = "Nội dung dựa trên v7",
        baseNoteRevision = 7L
    )

    assertEquals(EditorWriteResult.Conflict, result)
    assertEquals(
        "Bản mới từ editor B",
        db.noteDao().find("acct-A", "note-42")?.title
    )
    assertEquals(
        0, db.outboxDao().countPending("acct-A")
    )
    assertTrue(syncRequests.isEmpty())
}
~~~

**Điều cần assert:** Một editor stale **không làm note v8 trở lại v7**, không xóa draft của người khác và không tạo outbox giả. Test này chỉ kiểm chứng conflict ở bản notes chính thức; đa-editor draft concurrent writes cần cơ chế draft revision riêng.

### 18.4. Test transaction rollback nếu insert outbox lỗi

Nếu Repository update notes/xóa draft nhưng INSERT outbox không thành công, tất cả phải rollback. Fixture có thể cố tình dùng operationId đã tồn tại:

~~~kotlin
@Test
fun failedOutboxInsertRollsBackNotesAndDraftRemoval() =
    runBlocking {
        db.noteDao().upsert(
            NoteEntity(
                "acct-A", "note-42",
                title = "Phiên bản v7",
                body = "Nội dung cũ",
                localRevision = 7L,
                serverVersion = 6L,
                syncState = "SYNCED",
                updatedAtMillis = 1_000L
            )
        )
        val store = repository { "duplicate-operation" }
        store.storeDraft(
            "acct-A", "note-42",
            title = "Bản nháp quan trọng",
            body = "Nội dung chưa xuất bản",
            baseNoteRevision = 7L
        )

        db.outboxDao().insert(
            SyncOutboxEntity(
                operationId = "duplicate-operation",
                accountId = "acct-A",
                noteId = "another-note",
                noteRevision = 1L,
                expectedServerVersion = null,
                snapshotTitle = "Fixture",
                snapshotBody = "Fixture",
                state = "ACKED",
                createdAtMillis = 1_000L
            )
        )

        var failedAsExpected = false
        try {
            store.publish(
                "acct-A", "note-42",
                title = "Bản nháp quan trọng",
                body = "Nội dung chưa xuất bản",
                baseNoteRevision = 7L
            )
        } catch (expected: Exception) {
            failedAsExpected = true
        }

        assertTrue(failedAsExpected)
        assertEquals(
            7L,
            db.noteDao().find("acct-A", "note-42")
                ?.localRevision
        )
        assertEquals(
            "Phiên bản v7",
            db.noteDao().find("acct-A", "note-42")
                ?.title
        )
        assertEquals(
            "Bản nháp quan trọng",
            db.draftDao().find("acct-A", "note-42")
                ?.title
        )
        assertTrue(syncRequests.isEmpty())
    }
~~~

**Vì `sync_outbox.operationId` là primary key**, INSERT cùng ID phải thất bại và transaction Room phải rollback. Test bắt lỗi để đối chiếu state; code production không nên dùng try/catch rộng rồi nuốt exception như thể Publish thành công. Có thể thu hẹp expectation về exception SQLite cụ thể theo Room driver/phiên bản dự án.

### 18.5. Test cách ly tài khoản

Một test độc lập nên:

1. Seed `notes(acct-A,note-42)` và `notes(acct-B,note-42)`, **khác title/body**.
2. Lưu draft A và Publish A.
3. Query B vẫn giữ title/body/revision cũ, không có draft/outbox của A.
4. `store.observeCards("acct-A")` chỉ chứa item A; tương tự B.
5. Khi B mở editor bằng `noteId="note-42"`, Repository phải dùng accountId B.

**Không dùng noteId duy nhất làm WHERE trong DAO**. Điều kiện account scope là một phần của bất biến bảo mật, không chỉ là cách tổ chức code.

### 18.6. Test dữ liệu sau process recreation

Room in-memory test không chứng minh process restart vì database sẽ mất khi process kết thúc. Để kiểm tra bản nháp bền qua process death:

- Dùng **on-disk test database riêng**, không xóa giữa hai lần mở database theo trình tự test.
- Commit `note_drafts` và đóng DB/kill process theo kịch bản instrumentation/device.
- Khởi tạo lại app/Room instance và mở lại editor theo noteId.
- Assert title/body của draft trùng bản đã commit.
- Sau cùng cleanup **chỉ dữ liệu fixture của test**.

**Không lấy kết quả “state vẫn còn khi xoay máy” làm bằng chứng đủ cho process death**: ViewModel có thể sống qua configuration change, còn process recreation phụ thuộc Room persistence.

### 18.7. Test AlreadySaved không tạo operation thừa

Thêm test sau vào `NotebookRepositoryRoomTest` để xác minh nhánh khi user bấm Save nhưng nội dung không đổi:

~~~kotlin
@Test
fun publishingUnchangedContentRemovesEquivalentDraftOnly() =
    runBlocking {
        db.noteDao().upsert(
            NoteEntity(
                accountId = "acct-A",
                noteId = "note-42",
                title = "Học Compose",
                body = "Ôn Room",
                localRevision = 7L,
                serverVersion = 6L,
                syncState = "SYNCED",
                updatedAtMillis = 1_000L
            )
        )
        val store = repository {
            error("Không được tạo operationId khi không đổi.")
        }
        assertEquals(
            EditorWriteResult.DraftStored,
            store.storeDraft(
                "acct-A", "note-42",
                "Học Compose", "Ôn Room",
                baseNoteRevision = 7L
            )
        )

        val outcome = store.publish(
            "acct-A", "note-42",
            "Học Compose", "Ôn Room",
            baseNoteRevision = 7L
        )

        assertEquals(EditorWriteResult.AlreadySaved, outcome)
        assertEquals(
            7L, db.noteDao().find("acct-A", "note-42")
                ?.localRevision
        )
        assertEquals(
            null, db.draftDao().find("acct-A", "note-42")
        )
        assertEquals(0, db.outboxDao().countPending("acct-A"))
        assertTrue(syncRequests.isEmpty())
    }
~~~

**Điều chứng minh:** Nhấn Save khi nội dung không khác `notes` không nên tăng revision hoặc tạo work/network vô ích. Nếu người dùng có bản draft tương đương với nội dung chính thức, Repository xóa draft trong transaction để danh sách trở lại nhãn của note chính thức.

## 19. Unit test danh sách, search và sự kiện điều hướng

**Tách ViewModel test khỏi Room test** giúp biết một kết quả tìm kiếm sai do query/projection hay do filter UI. Fake NotebookStore cung cấp những thẻ có account scope cụ thể để kiểm tra `NotesListViewModel`.

### 19.1. Fake Repository cho unit test

~~~kotlin
package com.example.notebook.ui.list

import com.example.notebook.data.NoteCardRow
import com.example.notebook.domain.EditorLoadResult
import com.example.notebook.domain.EditorWriteResult
import com.example.notebook.domain.NotebookStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map

class FakeListNotebookStore : NotebookStore {
    val cards = MutableStateFlow<List<NoteCardRow>>(
        emptyList()
    )
    var createdDraftCount = 0
        private set

    override fun observeCards(
        accountId: String
    ): Flow<List<NoteCardRow>> =
        cards.map { all ->
            all.filter { it.accountId == accountId }
        }

    override suspend fun createNewDraft(
        accountId: String
    ): String {
        createdDraftCount++
        return "new-draft-id"
    }

    override suspend fun loadEditor(
        accountId: String,
        noteId: String
    ): EditorLoadResult = EditorLoadResult.NotFound

    override suspend fun storeDraft(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        baseNoteRevision: Long?
    ): EditorWriteResult = EditorWriteResult.NotFound

    override suspend fun publish(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        baseNoteRevision: Long?
    ): EditorWriteResult = EditorWriteResult.NotFound

    override suspend fun discardStoredDraft(
        accountId: String,
        noteId: String
    ): Boolean = false
}
~~~

**Fake lọc accountId một cách cố ý**. Với Room production, Repository đã lọc trong DAO. Test này tập trung vào cách ViewModel kết hợp Flow và query; test an toàn dữ liệu đa tài khoản thật vẫn cần DAO/Repository SQLite test.

### 19.2. Test tìm kiếm không cần network

~~~kotlin
package com.example.notebook.ui.list

import com.example.notebook.data.NoteCardRow
import androidx.lifecycle.ViewModelStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotesListViewModelTest {
    @Test
    fun searchMatchesDraftAndNeverShowsAnotherAccount() =
        runTest {
            Dispatchers.setMain(
                StandardTestDispatcher(testScheduler)
            )
            val holder = ViewModelStore()
            try {
                val fake = FakeListNotebookStore()
                val vm = NotesListViewModel("acct-A", fake)
                holder.put("notes", vm)

                val collectJob = backgroundScope.launch(
                    UnconfinedTestDispatcher(testScheduler)
                ) {
                    vm.ui.collect { /* active subscriber */ }
                }

                fake.cards.value = listOf(
                    NoteCardRow(
                        "acct-A", "note-42",
                        "Compose tuần này",
                        "Chỉnh sửa giao diện",
                        editedAtMillis = 2_000L,
                        hasDraft = true
                    ),
                    NoteCardRow(
                        "acct-A", "note-10",
                        "WorkManager",
                        "Xử lý tác vụ nền",
                        editedAtMillis = 1_000L,
                        hasDraft = false
                    ),
                    NoteCardRow(
                        "acct-B", "note-private",
                        "Compose riêng tư của B",
                        "Không thuộc tài khoản A",
                        editedAtMillis = 3_000L,
                        hasDraft = false
                    )
                )

                vm.onQueryChanged("  compose  ")
                runCurrent()

                val state =
                    vm.ui.value as NotesListUiState.Ready
                assertEquals(1, state.cards.size)
                assertEquals(
                    "note-42", state.cards.single().noteId
                )
                assertEquals(
                    true, state.cards.single().hasDraft
                )
                assertEquals(2, state.totalCards)

                collectJob.cancel()
            } finally {
                holder.clear()
                Dispatchers.resetMain()
            }
        }
}
~~~

**Giải thích test:** Tài khoản B có tiêu đề chứa “Compose”, nhưng `observeCards("acct-A")` không đưa thẻ B vào list, nên search chỉ còn **note-42 của A**. Không cần Internet, không có HTTP client; test đo **logic filter**, không chứng minh backend authorization.

### 19.3. Test tạo draft và open event

Với fake trên, có thể thêm:

~~~kotlin
@Test
fun createActionEmitsNewDraftId() = runTest {
    Dispatchers.setMain(
        StandardTestDispatcher(testScheduler)
    )
    val holder = ViewModelStore()
    try {
        val fake = FakeListNotebookStore()
        val vm = NotesListViewModel("acct-A", fake)
        holder.put("notes", vm)

        val opened = mutableListOf<String>()
        val job = backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            vm.openEditorEvents.collect {
                opened += it
            }
        }

        vm.createNewDraft()
        runCurrent()

        assertEquals(1, fake.createdDraftCount)
        assertEquals(listOf("new-draft-id"), opened)
        job.cancel()
    } finally {
        holder.clear()
        Dispatchers.resetMain()
    }
}
~~~

**Điều test không nói:** Fake `createNewDraft()` trả ID cố định nhưng không ghi SQLite. Test Room mục 18 mới chứng minh row draft thật đã commit trước navigation. Hai test bổ sung cho nhau.

### 19.4. Search tiếng Việt và quy mô lớn

Tìm `compose` trong `Compose tuần này` có thể làm bằng `contains(ignoreCase=true)`. Tuy nhiên:

- **“ghi chú”** và **“ghi chu”** không tự match khi khác dấu.
- Search không có ranking/tokenization; chuỗi dài có thể chứa từ không liên quan.
- Mỗi lần nhập ký tự lọc toàn bộ `List<NoteCardRow>` trong memory.
- `NoteCardRow.previewBody` đang chứa body đầy đủ từ SQL; nếu có hàng chục nghìn note dài, chi phí bộ nhớ cao.

**Hướng mở rộng:** Dùng Room FTS4/FTS5 tùy khả năng hỗ trợ, chuẩn hóa chỉ mục/từ khóa theo ngôn ngữ, projection chỉ lấy preview cần hiển thị, Paging và debounce cho truy vấn nặng. Luôn dùng **bound parameters** của Room; không nối query string trực tiếp thành SQL chưa escape.

## 20. Compose UI test: các nút thể hiện đúng trạng thái lưu

Room test chứng minh transaction; UI test kiểm tra **nút Save Draft gửi đúng sự kiện và thông báo sau khi fake Repository xác nhận**.

### 20.1. Fake Repository cho editor

~~~kotlin
package com.example.notebook.ui.editor

import com.example.notebook.data.NoteCardRow
import com.example.notebook.domain.EditorDocument
import com.example.notebook.domain.EditorLoadResult
import com.example.notebook.domain.EditorWriteResult
import com.example.notebook.domain.NotebookStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf

class FakeEditorNotebookStore : NotebookStore {
    var lastSavedTitle: String? = null
        private set
    var savedDraftCount = 0
        private set

    override fun observeCards(
        accountId: String
    ): Flow<List<NoteCardRow>> = flowOf(emptyList())

    override suspend fun createNewDraft(
        accountId: String
    ): String = "unused"

    override suspend fun loadEditor(
        accountId: String,
        noteId: String
    ): EditorLoadResult = EditorLoadResult.Ready(
        EditorDocument(
            noteId = noteId,
            title = "Tiêu đề cũ",
            body = "Nội dung cũ",
            baseNoteRevision = 7L,
            hasStoredDraft = false,
            draftIsStale = false
        )
    )

    override suspend fun storeDraft(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        baseNoteRevision: Long?
    ): EditorWriteResult {
        lastSavedTitle = title
        savedDraftCount++
        return EditorWriteResult.DraftStored
    }

    override suspend fun publish(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        baseNoteRevision: Long?
    ): EditorWriteResult =
        EditorWriteResult.Published(
            noteRevision = 8L,
            operationId = "op-42-v8"
        )

    override suspend fun discardStoredDraft(
        accountId: String,
        noteId: String
    ): Boolean = true
}
~~~

### 20.2. Compose test cho editor

~~~kotlin
package com.example.notebook.ui.editor

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextReplacement
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NoteEditorComposeTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun saveDraftShowsConfirmationAfterRepositoryResult() {
        val fake = FakeEditorNotebookStore()
        val vm = NoteEditorViewModel(
            accountId = "acct-A",
            noteId = "note-42",
            store = fake
        )

        rule.setContent {
            MaterialTheme {
                NoteEditorScreen(
                    viewModel = vm,
                    onBackToList = {}
                )
            }
        }

        rule.waitUntil(timeoutMillis = 5_000L) {
            rule.onAllNodesWithTag("editor.title")
                .fetchSemanticsNodes()
                .isNotEmpty()
        }

        rule.onNodeWithTag("editor.title")
            .performTextReplacement("Tiêu đề bản nháp")
        rule.onNodeWithTag("editor.saveDraft")
            .performClick()

        rule.waitUntil(timeoutMillis = 5_000L) {
            fake.savedDraftCount == 1
        }
        rule.onNodeWithTag("editor.message")
            .assertTextContains("Đã lưu bản nháp")
        rule.runOnIdle {
            assertEquals(
                "Tiêu đề bản nháp",
                fake.lastSavedTitle
            )
        }
    }
}
~~~

**Phạm vi test:** Nó xác minh flow UI gọi `storeDraft` và chỉ hiện thông báo sau fake result; **không chứng minh SQLite thật đã commit** (đã có Room test riêng ở mục 18). Bản production nên thêm test khi fake Repository **trả Invalid/Conflict/ném exception**, đảm bảo không bao giờ hiện “Đã lưu” giả.

### 20.3. Dialog Back và thao tác delete cần test riêng

Thêm các Compose UI cases:

1. Sửa title nhưng chưa Save → Back hiện dialog với 3 lựa chọn.
2. Bấm **Ở lại** → editor vẫn giữ buffer.
3. Bấm **Bỏ thay đổi mới** → event back, draft đã commit trước đó vẫn còn Room.
4. Bấm **Lưu nháp và thoát** → đợi `storeDraft` thành công rồi back; fake báo lỗi thì ở lại.
5. Bấm **Xóa bản nháp đã lưu** → hiện dialog xác nhận rõ; Hủy không gọi delete.
6. Khi `isBusy=true`, TextField và Save disabled; Back không rời editor trước khi xong.
7. Khi `isStale=true`, Save disabled; message conflict có thể đọc bằng TalkBack.

**Không kiểm thử Back chỉ bằng cách gọi trực tiếp `onBackToList()`**; test cần kích hoạt hành động Back hoặc dialog tương đương qua Compose/AndroidX testing phù hợp. Trên Android mới, kiểm thử thêm **predictive gesture back** trên thiết bị thực.

### 20.4. Test UI có thể gặp timing không ổn định

Khi ViewModel thực thi coroutine, không nên dùng `Thread.sleep(200)` để chờ; ưu tiên Compose test rule `waitUntil`, idling resources, fake dispatcher hoặc test store chủ động hoàn thành operation. Đảm bảo test **tạo ViewModel/Repository mới mỗi lần** và cleanup collectors/Room DB sau test, tránh state từ test trước.

## 21. Accessibility, localization và tương thích các kích thước màn

Một luồng editor dùng được trong demo trên một emulator chưa đủ. Với ứng dụng sổ tay phát hành thực tế, **nút lưu, cảnh báo thay đổi chưa lưu và nhãn bản nháp** phải có thể truy cập được khi người dùng dùng TalkBack, phóng to chữ hoặc bật bàn phím.

### 21.1. Mô tả ngữ nghĩa rõ hơn biểu tượng

Nút FAB chỉ hiển thị ký tự `+` có thể bị trình đọc màn hình đọc là “dấu cộng”. Trong ví dụ hiện tại đã dùng chữ **Tạo**; với sản phẩm hoàn chỉnh, có thể cung cấp semantics:

~~~kotlin
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics

val createButtonModifier = Modifier.semantics {
    contentDescription = "Tạo bản nháp mới"
}
~~~

Khi dùng `Icon`, cung cấp `contentDescription` khi icon mang ý nghĩa riêng; nếu icon chỉ trang trí bên cạnh Text đã mô tả rõ, tránh đọc trùng. **testTag không thay thế accessibility label**. Mỗi trạng thái “Đã lưu bản nháp”, “Chưa lưu”, “Bản gốc thay đổi” cần thông điệp dễ hiểu, không chỉ thay màu icon.

### 21.2. Text và chuỗi tiếng Việt

~~~xml
<resources>
    <string name="notes_screen_title">Sổ tay ngoại tuyến</string>
    <string name="notes_search_hint">Tìm ghi chú</string>
    <string name="note_draft_badge">Bản nháp</string>
    <string name="note_save_draft">Lưu bản nháp</string>
    <string name="note_publish">Lưu ghi chú</string>
    <string name="note_draft_saved">Đã lưu bản nháp trên thiết bị</string>
    <string name="note_local_saved">Đã lưu trên thiết bị, chờ đồng bộ</string>
    <string name="note_unsaved_warning">Thay đổi chưa được lưu</string>
</resources>
~~~

**Đây là mẫu resources**, không phải toàn bộ bản dịch. Trong production, chuyển các chuỗi hardcoded của Composable sang `stringResource(R.string...)`, hỗ trợ font scale lớn và những locale được ứng dụng công bố. Đừng coi `ignoreCase=true` là tìm kiếm không dấu tiếng Việt; **“ghi chu” và “ghi chú”** cần normalization/token search policy riêng nếu sản phẩm muốn match.

### 21.3. Insets, IME và các hành động Save

Trên Android 15/16, edge-to-edge/IME handling có thể làm hàng nút Save nằm dưới navigation bar hoặc bàn phím:

- Dùng **Scaffold/insets** theo phiên bản Compose/Material3, không cộng padding hai lần.
- Cho nội dung editor cuộn tới nút Save khi IME mở.
- Kiểm tra gesture navigation và 3-button navigation.
- Test **landscape, tablet, foldable, split-screen, font scale lớn và display cutout**.
- Không dựa vào chiều rộng cố định cho Row hai nút; có thể chuyển thành Column/FlowRow theo window size.
- Back gesture khi đang có dirty buffer phải hiển thị xác nhận, không thoát mất nội dung.

**Một lần screenshot khi bàn phím đóng không chứng minh editor dùng được**. Hãy nhập bản ghi chú đủ dài rồi mở IME, cuộn tới cuối và thao tác với TalkBack.

### 21.4. Thời gian lưu và feedback

Khi user bấm Lưu nháp:

~~~text
Button press
    ▼
isBusy=true, disable input/save
    ▼
Room withTransaction
    ├── success → "Đã lưu bản nháp trên thiết bị"
    └── failure → giữ buffer, "Không lưu được, thử lại"
~~~

Với các thao tác local nhanh, spinner có thể nhấp nháy; có thể dùng UX delay hợp lý để tránh flicker **nhưng không trì hoãn commit chỉ để có animation**. Nếu Room Save lâu, kiểm tra contention/query và dispatcher chứ không thay feedback bằng thông báo thành công sớm.

### 21.5. Kịch bản phụ trợ cần thử

| Kịch bản | Kỳ vọng |
| --- | --- |
| Dùng TalkBack từ thẻ ghi chú tới editor | Đọc đúng title, nhãn draft và nút lưu. |
| Search bằng bàn phím tiếng Việt có dấu | Title/body được giữ nguyên Unicode khi tìm và lưu. |
| Font scale 200% | Nội dung và Save vẫn thao tác được, không che nhau. |
| Rotation khi có bản nháp đã commit | Nạp lại đúng title/body và noteId. |
| Multi-window với hai editor cùng note | Conflict không bị bỏ qua; không ghi đè mất bản chính thức. |
| Từ chối notification permission | Tạo/lưu draft local vẫn chạy. |
| Trình quản lý nhập liệu khác nhau | Không mất ký tự do state sync sai, không crash khi IME đóng/mở. |
| App đang offline | Không có dialog mạng ngăn người dùng lưu bản nháp. |

## 22. Hiệu năng: khi danh sách đạt 10.000 ghi chú

Thiết kế ở mục 6–11 ưu tiên **dễ học** và phù hợp demo quy mô nhỏ. Khi có hàng nghìn ghi chú, không nên đọc body của mọi note rồi lọc full list trong RAM mỗi lần gõ.

### 22.1. Những chỗ có thể chậm

| Hiện tại trong demo | Khi dữ liệu lớn | Hướng cải thiện |
| --- | --- | --- |
| `observeCards()` SELECT nội dung đầy đủ | Nhiều hàng/body dài trong memory. | Projection preview giới hạn, query theo trang. |
| `contains(query)` trên mọi card | CPU lặp theo từng phím gõ. | SQLite FTS/index, debounce nếu truy vấn đắt. |
| `UNION ALL` danh sách đầy đủ | Sort lớn và invalidation nhiều. | Đánh index, Paging3, đo query plan. |
| `verticalScroll` editor text dài | Render nhiều dòng/IME layout tốn chi phí. | Text editing composable phù hợp, giới hạn nội dung, profiling. |
| Save draft mỗi ký tự nếu tự thêm autosave | SQLite writes dày, pin và khóa DB. | Serialized/debounced saves với minh bạch khoảng chưa commit. |
| Multiple WorkRequests lúc Publish liên tiếp | Work trùng, pin/network thừa. | Unique work + batch + reconciliation. |

### 22.2. Search không dấu không tự xuất hiện từ SQLite

Ví dụ query:

~~~text
Các title:
  "Ghi chú học Compose"
  "Kế hoạch Android"
  "Room và StateFlow"

User nhập:
  "ghi chu"

Search contains(ignoreCase=true):
  Không chắc match "Ghi chú" vì thiếu dấu.
~~~

Nếu product yêu cầu **không dấu, không phân biệt chữ hoa, fuzzy search**, cần định nghĩa normalization khi ghi/chỉ mục và khi truy vấn, kiểm tra Unicode tiếng Việt, accent folding và thứ tự ranking. Không thay bằng SQL `LOWER(title)` rồi hứa xử lý đầy đủ Unicode: SQLite mặc định có giới hạn case mapping trong nhiều cấu hình.

### 22.3. Cân nhắc Room FTS và Paging

Một thiết kế mở rộng:

~~~text
Room notes + note_drafts
         │
         ▼
Search index / FTS / normalized tokens
         │
         ▼
DAO search query với bound parameter
         │
         ▼
PagingSource
         │
         ▼
Pager / Flow<PagingData<NoteCard>>
         │
         ▼
LazyPagingItems trong Compose
~~~

**Không copy nguyên SQL UNION của bản demo rồi dùng làm FTS engine**. Đầu tiên xác định tìm trên bản đã publish, bản nháp hay cả hai, cách update index khi draft được Save/Discard, tài khoản và nội dung riêng tư. Test migration và performance trên tập dữ liệu đại diện.

### 22.4. Đo trước/sau với fixture xác định

~~~text
Device/API: (ghi thật)
Build: (ghi versionCode/variant)
Room schema version: (ghi thật)
Fixture: 10.000 notes, 300 drafts, title/body giả
Action:
  - mở màn list
  - nhập "compose"
  - scroll 100 rows
  - mở note dài, lưu nháp, quay lại

Metrics:
  - first list render latency
  - search typing-to-results p50/p95
  - DB query time / count
  - allocations / memory / GC
  - frame time / jank
  - draft save latency p50/p95
  - number of HTTP requests (kỳ vọng 0 cho local search)
  - pending outbox count sau Publish
~~~

**Không tự suy “10.000 ghi chú vẫn mượt”** từ việc query nhỏ trên emulator chạy nhanh. Dùng Android Studio Profiler, SQLite EXPLAIN QUERY PLAN, Macrobenchmark/JankStats hoặc công cụ đo phù hợp; lặp lại nhiều lần trên thiết bị đại diện và có baseline trước tối ưu.

### 22.5. Giảm writes mà không mất dữ liệu

Nếu muốn autosave, thử một chính sách:

1. Editor giữ state theo event gõ.
2. Một **writer owner duy nhất** nhận snapshot mới, debounce 300–600 ms theo đo UX.
3. Lưu draft vào Room transaction và nhận commit result.
4. Chỉ hiển thị **“Đã lưu”** khi snapshot mới nhất đã commit; nếu user gõ tiếp, trở lại trạng thái **“Đang có thay đổi chưa lưu”**.
5. Cho user chọn Save Draft explicit để flush ngay, không phụ thuộc timer.
6. Chặn Back có dirty buffer và có recovery sau lỗi.

**Giới hạn thiết kế:** Debounce không bảo đảm các ký tự cuối trước process death. Nếu sản phẩm yêu cầu bền mọi phím gõ, cần thay đổi mức lưu/quy trình và benchmark chi phí; không che giới hạn bằng một label “autosaved” không đúng thực tế.

## 23. Chẩn đoán khi danh sách, tìm kiếm và editor không khớp

Trước khi sửa code, xác định **mũi tên dữ liệu nào đang sai**:

~~~text
User event
   │
   ▼
ViewModel buffer
   │
   ▼
Repository transaction
   │
   ▼
Room notes / note_drafts / sync_outbox
   │
   ▼
Room Flow / StateFlow
   │
   ▼
Composable list / editor
~~~

### 23.1. SQL read-only để xác nhận dữ liệu đã commit

Mở **Database Inspector** của Android Studio với build debug phù hợp, chọn đúng database `offline_notebook.db`, sau đó chạy các query **chỉ đọc**:

~~~sql
-- Ghi chú chính thức theo account và noteId:
SELECT accountId, noteId, title,
       localRevision, serverVersion,
       syncState, updatedAtMillis
FROM notes
WHERE accountId = 'acct-A'
  AND noteId = 'note-42';

-- Bản nháp đã lưu:
SELECT accountId, noteId, title,
       baseNoteRevision, savedAtMillis
FROM note_drafts
WHERE accountId = 'acct-A'
  AND noteId = 'note-42';

-- Những nghĩa vụ đồng bộ sau Publish:
SELECT accountId, noteId, operationId,
       noteRevision, expectedServerVersion,
       state, createdAtMillis
FROM sync_outbox
WHERE accountId = 'acct-A'
  AND noteId = 'note-42'
ORDER BY createdAtMillis, operationId;

-- Số bản nháp trong tài khoản:
SELECT COUNT(*) AS draftCount
FROM note_drafts
WHERE accountId = 'acct-A';
~~~

**Không cần SELECT title/body thật** nếu chỉ điều tra version/trạng thái và dữ liệu riêng tư. Trong ví dụ dùng fixture giả. Rerun query sau khi Save transaction hoàn tất, kiểm tra đúng process/database và không sửa trực tiếp state bằng UPDATE chỉ để có kết quả đẹp.

### 23.2. Ba ảnh chụp có thể cùng vẻ ngoài nhưng khác lỗi

**Ca A: Editor hiện “Đã lưu bản nháp”, Database Inspector không có row.** Có thể UI báo thành công sớm hoặc nhìn nhầm DB/account. Kiểm tra `EditorWriteResult.DraftStored`, transaction commit và query đúng scope.

**Ca B: Room có draft mới, danh sách vẫn hiện title cũ.** Có thể query list không ưu tiên `COALESCE(d.title,n.title)`, join sai account, Room Flow bị ngắt hoặc màn UI giữ một cache không invalidated.

**Ca C: Publish trả thành công, notes revision đã tăng, draft chưa xóa.** Nếu transaction không gộp notes+delete draft, hoặc đoạn code update sai WHERE, sẽ tạo trạng thái không nhất quán. Kiểm tra một Room transaction chung, affected rows và test rollback.

### 23.3. Mẫu biên bản lỗi

~~~text
CASE: notebook-draft-42
Build: (variant, version, hash)
Device/API: (ghi đúng môi trường)
Database: offline_notebook.db
Account scope: acct-A (fixture)
NoteId: note-42

USER ACTIONS:
  1. Mở note revision 7
  2. Sửa title
  3. Lưu bản nháp
  4. Back và mở lại

EXPECTED:
  notes revision=7, title cũ
  note_drafts baseNoteRevision=7, title mới
  sync_outbox không có operation mới do Save Draft
  list badge="Bản nháp"
  editor mở lại title nháp

OBSERVED:
  (điền kết quả thật, không sao chép EXPECTED)

EVIDENCE:
  - Room SELECT đúng account
  - ViewModel state/result
  - Compose test/semantics screenshot đã redact

ROOT CAUSE HYPOTHESIS:
  (một hoặc nhiều giả thuyết có căn cứ)

FIX + REGRESSION TEST:
  (mô tả và link kết quả)
~~~

**Không lấy việc màn hình hiển thị nháp làm bằng chứng Room đã commit**; có thể ViewModel đang giữ state RAM. Phải mở lại sau process recreation hoặc kiểm tra trực tiếp Room.

### 23.4. Ba công cụ, ba tầng sự thật

| Công cụ | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| **Database Inspector** | Notes/drafts/outbox trong SQLite local ở thời điểm đọc. | Server đã ACK, editor buffer chưa commit đã bền. |
| **Network Inspector** | HTTP request/response thuộc HTTP client/process được hỗ trợ. | Mọi nháp đã sync, transaction Room đã commit. |
| **WorkInfo/WorkManager inspector** | Trạng thái enqueue/running/succeeded của work. | Mỗi operation đã ACK đúng version. |
| **Compose UI test** | State được render và event được gửi đúng. | Room migration/HTTP backend luôn đúng. |
| **Room instrumented test** | Query, transaction, rollback và account scope trên SQLite. | Play release artifact sẽ chạy trên mọi thiết bị. |

**Trong capstone này, list/search/edit/draft là phần trọng tâm**; Network Inspector và WorkManager chỉ trở thành bằng chứng khi nối thêm engine đồng bộ.

### 23.5. 30 lỗi thường gặp và cách xử lý

| # | Biểu hiện | Nguyên nhân hay gặp | Cách sửa/test |
| --- | --- | --- | --- |
| 01 | Mỗi lần mở danh sách đều gọi HTTP | Fetch trong Composable/recomposition | ViewModel/Repository làm owner, Room Flow local. |
| 02 | Search ra kết quả của tài khoản B | Query thiếu accountId | SQL WHERE accountId, fake và Room A/B test. |
| 03 | Search vẫn hiện item cũ sau lưu draft | Danh sách không JOIN draft | Dùng projection ưu tiên draft, rerun SQL. |
| 04 | Draft mới không xuất hiện | Chỉ navigate bằng UUID, chưa INSERT draft | Create draft trước navigate, test Room row. |
| 05 | Hai thẻ cùng một note | UNION không loại draft có notes tương ứng | LEFT JOIN + n.noteId IS NULL. |
| 06 | LazyColumn mất state khi sort | Không dùng key ổn định | Key accountId/noteId. |
| 07 | Query không khớp “ghi chu”/“ghi chú” | Search không bỏ dấu | Thiết kế normalization/FTS, không hứa tự match. |
| 08 | Lưu nháp ghi đè bản đã publish | Dùng chung notes row cho từng phím | Bảng drafts riêng, publish transaction. |
| 09 | UI báo đã lưu trước Room commit | Đặt status từ onClick trước suspend call | Chờ EditorWriteResult.DraftStored. |
| 10 | Process chết mất ký tự cuối | Ký tự chỉ ở ViewModel RAM | Lưu draft explicit, autosave có giới hạn minh bạch. |
| 11 | Rotation mất toàn bộ draft đã lưu | UI dựa vào remember, không reload Room | Load draft từ Room bằng ID. |
| 12 | Back làm mất thay đổi chưa lưu | Không kiểm tra isDirty | BackHandler/dialog 3 lựa chọn. |
| 13 | Bỏ thay đổi mới xóa cả draft cũ | Nhầm discard buffer với deleteStoredDraft | Hai hành động khác nhau, confirm xóa. |
| 14 | Xóa draft cũng xóa note chính thức | DELETE không đúng bảng/WHERE | Xóa note_drafts riêng, test notes không đổi. |
| 15 | Publish tăng revision nhưng chưa có outbox | Hai transaction riêng | notes+delete draft+insert outbox trong một transaction. |
| 16 | Insert outbox lỗi làm mất draft | Không rollback transaction | Test duplicate operationId, assert rollback. |
| 17 | Bấm Save không đổi nội dung vẫn tạo HTTP | Publish luôn tăng version/outbox | Nhánh AlreadySaved, không tạo operation thừa. |
| 18 | Editor cũ ghi đè revision mới | Không đối chiếu baseNoteRevision | Optimistic revision check trong transaction. |
| 19 | Hai editor lưu draft đè nhau | Chưa có draft revision/owner | Bổ sung CAS/lease khi hỗ trợ đa cửa sổ. |
| 20 | Save nháp tự đẩy lên server | Scheduler gọi ở storeDraft | Chỉ Publish tạo outbox. |
| 21 | Offline thì nút Lưu đợi mãi | Chờ API success trước local commit | Room commit trước, WorkManager xử lý sau. |
| 22 | WorkInfo SUCCEEDED → UI báo SYNCED giả | Nhầm scheduler với ACK | Chỉ ACK hợp lệ + Room commit được mark synced. |
| 23 | Account A logout, token B gửi op A | Worker đọc current token thay vì op account | Credential theo accountId, backend auth. |
| 24 | Editor mở noteId không tồn tại thành note mới | Tự tạo khi load NotFound | Create action riêng, unknown ID → NotFound. |
| 25 | Note title/body dài làm list lag | SELECT full body mọi row | Paging/projection/FTS, benchmark. |
| 26 | Gõ nhanh tạo 2 new drafts | Không chặn double-tap create | creating state/unique ID, test event. |
| 27 | Lưu lỗi nhưng nút bị khóa mãi | isBusy không được reset sau error | markEditorFailure, retry behavior. |
| 28 | Navigation event cũ chạy lại | Dùng state boolean làm event lâu dài | Channel/SharedFlow với lifecycle phù hợp. |
| 29 | Lỗi chỉ xuất hiện ở release | R8/DI/Room/manifest khác debug | Test signed release AAB, shrinker config. |
| 30 | Draft chứa dữ liệu riêng tư xuất hiện trong logs | Log title/body từ DAO/HTTP | Redaction và policy backup/account. |

**Đừng sửa lỗi bằng cách xóa database người dùng**. Nếu cần reset fixture để debug, chỉ xóa dữ liệu thử nghiệm trong môi trường được phép sau khi lưu bằng chứng; với dữ liệu thật, ưu tiên migration/sửa đúng nguyên nhân.

### 23.6. Cây quyết định khi “Tôi đã lưu nháp nhưng không tìm thấy”

~~~text
User nói đã bấm "Lưu bản nháp"
                  │
                  ▼
ViewModel nhận DraftStored từ Repository?
          ┌───────┴────────┐
         KHÔNG             CÓ
          │                 │
          ▼                 ▼
    Kiểm tra lỗi       Database Inspector:
    IO/validation      đúng account + noteId có draft?
                            │
                    ┌───────┴────────┐
                   KHÔNG             CÓ
                    │                 │
                    ▼                 ▼
            Sai DB/account?       Danh sách có card?
            Thông báo sai?          │
                            ┌───────┴────────┐
                           KHÔNG             CÓ
                            │                 │
                            ▼                 ▼
                       JOIN/Flow lỗi       Search filter?
                                                 │
                                      ┌──────────┴─────────┐
                                      │                    │
                                  Không match           Match
                                      │                    │
                                      ▼                    ▼
                                 Search UX /          Navigation ID,
                                 normalization         state cache,
                                                       Compose render
~~~

**Cách dùng:** Mỗi câu hỏi gắn với **một bằng chứng**. Nếu Room có draft đúng mà Search không thấy, không cần debug WorkManager hay HTTP. Nếu UI có draft nhưng Room không có row, ưu tiên kiểm tra save transaction và trạng thái nhầm account/database.

## 24. Ma trận 50 ca kiểm thử tích hợp sổ tay

**Mỗi ca là một thử nghiệm độc lập**, tạo fixture mới và chỉ dùng dữ kiện ghi trong ca; không cộng dồn revision, outbox hoặc number of attempts từ ca trước. Dữ liệu `acct-A/note-42` là ví dụ. Phân biệt **test dự kiến** với **PASS có bằng chứng**; bảng này là kế hoạch kiểm thử, không tuyên bố những ca đã chạy thực tế.

### 24.1. Danh sách, Search và điều hướng

| Ca | Đầu vào / hành động | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| 01 | Room chưa có notes và drafts | Empty state “Chưa có ghi chú”. | Room + UI |
| 02 | Room có 3 notes, 0 drafts | Danh sách có 3 thẻ không badge draft. | Room/Compose |
| 03 | Note-42 có cả notes và draft | Chỉ một thẻ note-42, lấy title/body draft, có badge. | Room query |
| 04 | Bản nháp mới chưa có notes row | Danh sách vẫn hiển thị draft và cho mở editor. | Room/Nav |
| 05 | Hai account có cùng noteId | A/B không trộn title/body/cards. | Room/security |
| 06 | Draft savedAt mới hơn note khác | Thẻ draft được sort mới trước, key ổn định. | Room/UI |
| 07 | Gõ Search “compose” | Chỉ các cards phù hợp trong account. | ViewModel |
| 08 | Xóa Search thành rỗng | Danh sách đầy đủ trở lại. | ViewModel/UI |
| 09 | Search không kết quả | Hiện “Không tìm thấy”, không nhầm Loading. | Compose |
| 10 | Search theo body draft mới | Note match dù body notes cũ không chứa query. | Room/ViewModel |
| 11 | Search có dấu và không dấu | Kết quả tuân đúng policy hiện tại, không hứa accent-folding khi chưa cài. | Search unit |
| 12 | Chạm một NoteCard | Nav route mang đúng noteId, không gửi toàn bộ body. | Nav/UI |

### 24.2. Tạo mới, editor và bản nháp

| Ca | Đầu vào / hành động | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| 13 | Bấm “Tạo” một lần | Insert draft rỗng trước navigation, có noteId duy nhất. | Room/VM |
| 14 | Bấm “Tạo” liên tiếp nhanh | Không tạo nhiều draft ngoài ý muốn từ cùng một thao tác đang chạy. | VM/UI |
| 15 | `createNewDraft` lỗi SQLite | UI báo lỗi và có đường thử lại, không navigate tới ID không có row. | Fake/VM |
| 16 | Editor mở ID không tồn tại | Hiện NotFound; không tự tạo ghi chú. | Repo/UI |
| 17 | Editor mở notes rev7 chưa có draft | Hiện title/body notes và baseRevision=7. | Room/VM |
| 18 | Editor mở notes rev7 có draft base7 | Hiện nội dung draft và hasStoredDraft=true. | Room/UI |
| 19 | Editor mở draft mới base=null | Không báo conflict vì note chưa tồn tại. | Room/VM |
| 20 | Gõ title/body nhưng chưa Save | isDirty=true, Room notes/drafts chưa ghi thay đổi mới. | ViewModel/Room |
| 21 | Bấm Lưu bản nháp | Draft Room commit, notes revision giữ nguyên. | Room transaction |
| 22 | Lưu draft xong Back rồi mở lại | TextField nạp đúng draft title/body từ Room. | Device/Room |
| 23 | Save Draft lỗi/không đủ dung lượng | Không hiển thị saved giả; giữ buffer và cho Retry. | Fake/VM/UI |
| 24 | Draft title/body > giới hạn demo | Trả Invalid, giữ buffer, không ghi dữ liệu sai. | Repo unit/Room |
| 25 | Back khi isDirty=true | Dialog lưu nháp/bỏ thay đổi/ở lại hiển thị. | Compose |
| 26 | Bỏ thay đổi mới sau một draft đã commit | Draft cũ còn, chỉ buffer chưa commit bị bỏ. | Room/UI |

### 24.3. Publish, transaction và xung đột

| Ca | Đầu vào / hành động | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| 27 | Publish new note có nội dung | Notes revision=1 + outbox PENDING, draft xóa nguyên tử. | Room |
| 28 | Publish note cũ rev7 có sửa | Notes rev8, title mới, outbox revision8. | Room |
| 29 | Publish title/body giống notes hiện có | AlreadySaved; không tăng revision/tạo operation mới. | Room |
| 30 | Publish note rỗng hoàn toàn | Invalid; không tạo notes/outbox mới. | Room |
| 31 | INSERT outbox gây unique conflict | Rollback notes/draft delete, không báo Published. | SQLite/Room |
| 32 | Editor A dựa rev7, notes nay rev8 | Conflict; không ghi đè rev8. | Room |
| 33 | Draft baseRev7, notes rev8 lúc mở | isStale=true, Save disabled, có hướng giải quyết. | Room/Compose |
| 34 | Hai cửa sổ lưu bản nháp cùng base revision | Hệ thống phải xác định/kiểm thử giới hạn last-writer-wins hoặc thêm CAS. | Concurrency |
| 35 | Xóa stored draft của note có notes | Note chính thức giữ nguyên, badge draft biến mất. | Room/UI |
| 36 | Xóa stored draft mới chưa publish | Draft biến mất khỏi danh sách, không tạo notes. | Room/UI |

### 24.4. Offline, lifecycle, WorkManager và quyền riêng tư

| Ca | Đầu vào / hành động | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| 37 | Thiết bị offline, bấm Lưu nháp | Draft commit, không gửi HTTP, UI đúng. | Room/device |
| 38 | Thiết bị offline, Publish | Notes + outbox PENDING, không đợi server. | Room/device |
| 39 | Process kill sau draft commit | Reopen app/DB vẫn đọc được draft đã commit. | Device/on-disk |
| 40 | Process kill trước draft commit | UI không được từng tuyên bố nội dung chưa commit đã bền. | Lifecycle/UX |
| 41 | Kill sau notes/outbox commit trước enqueue | Reconcile vẫn có đường xử lý pending. | Room/Work |
| 42 | Worker bị quota hoãn | Draft/note không mất, UI chờ sync rõ ràng. | Device/Work |
| 43 | Server commit rồi timeout | Retry giữ operationId/payload, không nhân đôi side effect. | API fake/staging |
| 44 | HTTP 401/409/429 độc lập | Không đổi note SYNCED giả, phân loại auth/conflict/retry đúng. | Sync integration |
| 45 | Ack v8 đến sau edit v9 | Không mark note v9 SYNCED bằng ACK v8. | Room/sync |
| 46 | A logout, B login khi A đang sync | Không lộ draft A, không dùng token B cho operation A. | Security/device |

### 24.5. Khả năng truy cập, hiệu năng và release

| Ca | Đầu vào / hành động | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| 47 | TalkBack + font scale lớn | Search, note card, Save, dialog có label và focus dùng được. | Device/a11y |
| 48 | Android 16 IME/edge-to-edge, editor dài | Nút Save còn chạm được, không bị bar che. | Device/UI |
| 49 | Fixture 10.000 notes/300 drafts, search/scroll | Có số đo p50/p95/jank/memory, không tự tuyên bố mượt. | Benchmark |
| 50 | Signed release AAB với R8 và Room migration | Màn, DB, Navigation, Save Draft/Publish hoạt động trên build phát hành. | Release test |

### 24.6. Bản đồ công cụ kiểm thử

| Phạm vi | Công cụ | Không nên suy ra |
| --- | --- | --- |
| Domain/Version comparison | JVM unit test, fake clock/IDs | Server đã ACK, Room SQL đã đúng. |
| ViewModel search/events | kotlinx-coroutines-test, fake Repository | Dữ liệu đã commit SQLite. |
| Room transaction/join | Android instrumented Room in-memory | On-disk process recreation đã pass. |
| Navigation/Compose | Compose UI test, semantics | Backend/WorkManager chạy đúng. |
| Process death/restart | On-disk DB + device test | Mọi platform/OEM đều có scheduling giống nhau. |
| Backend sync | Fake server và staging integration | Play production đã phê duyệt. |
| Performance | Profiler/Macrobenchmark/system tracing | Pin giảm chỉ vì request count giảm. |
| Final artifact | Signed AAB/internal Play track | Nội dung user thực tế đã an toàn nếu migration chưa test. |

**Nguyên tắc test:** Luôn có **setup → action → observed state → assertion → cleanup**. Với DB fixture, nhớ đóng RoomDatabase và chỉ xóa file test. Không reset dữ liệu người dùng thật để đạt PASS.

## 25. Bài tập thực hành

**Cách làm:** Các bài **độc lập**; khi đề nêu mốc S0–S3, chỉ cộng dồn trong **chính bài đó**. Dữ liệu `acct-A/note-42`, revision và account B chỉ là fixture. Nêu rõ điều kiện **đã commit** so với **chưa commit**, vì đó là ranh giới quan trọng nhất của bài capstone.

### Bài 1 — Chia trách nhiệm kiến trúc

Ứng dụng có hai màn `NotesListScreen`, `NoteEditorScreen`. Một developer đặt logic gọi DAO, xử lý HTTP và tạo WorkRequest trong body Composable.

Hãy vẽ lại các tầng **Compose → ViewModel → Repository → Room → WorkManager** và chỉ rõ từng tầng nhận sự kiện nào, không nên thực hiện việc gì, nguồn sự thật của nội dung đã lưu và nháp ở đâu.

### Bài 2 — Danh sách hợp nhất đúng một thẻ

Giả sử Room có:

~~~text
notes:
  acct-A/note-42, title="Học Compose", updatedAt=1000
  acct-A/note-10, title="Học Room", updatedAt=900

note_drafts:
  acct-A/note-42, title="Compose tuần này", savedAt=1200
  acct-A/note-new, title="Ý tưởng mới", savedAt=1100
~~~

Hãy xác định **số thẻ, thứ tự, title và hasDraft** mà danh sách cần hiển thị. Vì sao dùng `UNION ALL` không kiểm soát hoặc chỉ `JOIN` một bảng có thể sai?

### Bài 3 — Tài khoản A và B trùng ID

Hai tài khoản đều có noteId `note-42`, nhưng title/body khác nhau. User đang trong session **acct-B**, deep link chứa `note-42`.

Đặt điều kiện DAO cần dùng, nêu nguồn accountId tin cậy và cách test đảm bảo không hiển thị dữ liệu A. Chỉ dùng noteId trong WHERE có đủ không?

### Bài 4 — Tìm kiếm theo bản nháp

~~~text
notes: note-42 title="Kế hoạch Android", body="Room cơ bản".
drafts: note-42 title="Kế hoạch Compose", body="Navigation".
Query: "compose".
~~~

Note có xuất hiện trong kết quả không? Vì sao? Nếu user nhập `"  compose  "`, ViewModel nên làm gì với query để tìm nhưng vẫn giữ trải nghiệm TextField?

### Bài 5 — Search tiếng Việt có dấu

Tiêu đề được lưu là **“Ghi chú học Kotlin”**, người dùng nhập **“ghi chu”** không dấu. Với `contains(ignoreCase=true)`, có bảo đảm match không?

Đề xuất mở rộng tìm kiếm nếu product yêu cầu bỏ dấu và hỗ trợ nhiều nghìn ghi chú; nêu ít nhất hai kiểm thử Unicode/hiệu năng.

### Bài 6 — Tạo mới bằng UUID trước navigation

User nhấn **Tạo**, ViewModel sinh UUID và navigate sang `editor/{noteId}`, nhưng chưa INSERT row draft. Editor nạp dữ liệu và báo NotFound.

Tìm lỗi thứ tự thao tác, đề xuất flow mới và xử lý trường hợp INSERT draft lỗi hoặc user bấm Tạo hai lần rất nhanh.

### Bài 7 — Lưu bản nháp mà không thay ghi chú chính thức

Tại S0:

~~~text
notes acct-A/note-42:
  title="Học Compose", localRevision=7, syncState=SYNCED
note_drafts:
  không có
~~~

User sửa thành **“Kế hoạch Compose tuần này”** rồi bấm **Lưu bản nháp**. Nêu trạng thái Room của notes, note_drafts, sync_outbox sau commit. UI được phép hiện thông báo gì?

### Bài 8 — TextField khác Room

User mở note-42, gõ thêm chữ `ABC` trong TextField, `isDirty=true` nhưng chưa bấm Lưu nháp. App bị kill ngay sau đó.

Có được khẳng định `ABC` sẽ được khôi phục không? Phân biệt ViewModel RAM, SavedStateHandle và Room draft; đề xuất một chiến lược cải thiện mà không hứa sai.

### Bài 9 — Back với draft đã lưu và thay đổi mới

Ở thời điểm T0, note-42 có draft đã commit là **“Bản D1”**. User mở, sửa thành **“Bản D2”** nhưng chưa lưu, rồi nhấn Back.

Hãy mô tả hành vi của ba lựa chọn **Lưu nháp và thoát**, **Bỏ thay đổi mới**, **Ở lại**; sau mỗi lựa chọn, Room chứa nội dung nào? Có được xóa D1 chỉ vì user nhấn “Bỏ thay đổi mới” không?

### Bài 10 — Draft mới rỗng

User nhấn **Tạo** rồi Back ngay, chưa nhập ký tự nào. Bài capstone đã INSERT một draft rỗng trước navigation.

Thẻ đó có thể xuất hiện trên danh sách không? Nêu hai chính sách UX hợp lệ để giảm draft rỗng và một rủi ro nếu tự động xóa mọi draft cũ.

### Bài 11 — Publish notes + outbox

Tại S0:

~~~text
notes acct-A/note-42 revision=7, title="Cũ".
note_drafts acct-A/note-42:
  title="Mới", baseNoteRevision=7.
sync_outbox không có operation cho lần publish mới.
~~~

User bấm **Lưu ghi chú**. Hãy mô tả các thao tác trong Room transaction và kết quả ở notes, note_drafts, sync_outbox. Thời điểm nào mới được báo **“Đã đồng bộ”**?

### Bài 12 — INSERT outbox bị lỗi

Trong cùng một Publish, notes đã được upsert và draft đã bị xóa, nhưng INSERT outbox vi phạm unique operationId.

Nếu Repository dùng `RoomDatabase.withTransaction`, state cuối phải như thế nào? Nêu test với duplicate operationId và giải thích vì sao không nên dùng hai transaction riêng.

### Bài 13 — Lưu không thay nội dung

Note đã lưu `title="Compose", body="Room"`. User mở editor, không thay bất kỳ ký tự nào rồi nhấn **Lưu ghi chú**.

Theo nhánh `AlreadySaved`, notes revision/outbox cần thay đổi không? Nếu trước đó có một draft **giống hệt** notes, thao tác này xử lý draft ra sao?

### Bài 14 — Editor stale

~~~text
T0: Editor A mở note-42 revision 7.
T1: Editor B lưu chính thức một nội dung khác → revision 8.
T2: Editor A nhấn Publish, vẫn gửi baseNoteRevision=7.
~~~

Repository cần trả gì và vì sao? Có được sửa WHERE để update thành công bằng cách bỏ baseNoteRevision không? Mô tả bước user phải thực hiện để resolve.

### Bài 15 — Hai cửa sổ cùng ghi draft

Hai editor A/B cùng mở một note chính thức rev7, cả hai tạo bản nháp khác nhau dựa baseRevision=7. Notes chưa tăng revision. Khi cả hai bấm Save Draft, schema đơn giản của bài có chắc ngăn ghi đè nháp không?

Đề xuất một cột/chiến lược bổ sung để phát hiện xung đột draft và test chạy hai save gần nhau.

### Bài 16 — WorkManager không có mạng

User offline bấm Lưu ghi chú, Room notes+outbox đã commit. WorkManager chờ `NetworkType.CONNECTED`, UI vẫn báo chờ đồng bộ.

Đây có phải lỗi không? Khi nào mới được mark note SYNCED? WorkInfo.SUCCEEDED có đủ làm bằng chứng không?

### Bài 17 — HTTP timeout sau server commit

Một WorkManager Worker gửi operation `op-42-v8`; server đã commit nhưng response bị mất, client thấy timeout.

Khi retry, operationId và payload có được thay đổi không? Tại sao phải giữ outbox bền? Viết ít nhất hai assertion cho fake idempotent backend.

### Bài 18 — Migration và account isolation

Một update Play đổi schema Room, trước update app có một bản draft chưa publish của acct-A. Người dùng cập nhật app, rồi login acct-B.

Đề xuất test migration và session switch để chứng minh draft A **không mất** nhưng cũng **không xuất hiện trong UI B**. Vì sao test database rỗng không đủ?

### Bài 19 — Tối ưu 10.000 ghi chú

Demo dùng `Flow<List<NoteCardRow>>` với full body và `contains` mỗi lần gõ. Khi seed 10.000 notes/300 drafts, UI giật và bộ nhớ tăng.

Hãy đề xuất một hướng kiến trúc khác cho search/list (FTS/preview projection/Paging), kể tên ít nhất **sáu số đo** cần thu trước/sau, và nêu cách xử lý search của draft.

### Bài 20 — Kế hoạch nghiệm thu capstone

Lập một bảng **ít nhất 12 ca độc lập** có đủ:

1. Empty list và no-results search.
2. Join notes+drafts không trùng thẻ.
3. Search trong title/body draft.
4. Account A/B cùng noteId.
5. Tạo mới + UUID + điều hướng.
6. Lưu nháp explicit + mở lại.
7. Back với dirty buffer và ba lựa chọn.
8. Publish một Room transaction với outbox.
9. Rollback khi INSERT outbox lỗi.
10. Revision conflict/AlreadySaved.
11. Process death/offline/Worker retry.
12. Accessibility/IME/large screen và release build.

Với mỗi ca, ghi **fixture, hành động, expected Room/ViewModel/UI/WorkInfo (nếu liên quan), tầng test, thiết bị/API khi cần và điều kiện PASS**. Không dùng “app không crash” hoặc “đã gọi scheduler” làm tiêu chí duy nhất.

## 26. Gợi ý tự đối chiếu và đáp án

- **Bài 1:** Composable chỉ render/thu thập StateFlow và gửi event. ViewModel quản lý buffer/query/loading/dirty và event điều hướng. Repository thực hiện transaction và policy. Room là nguồn sự thật **notes + drafts + outbox đã commit**. WorkManager chỉ đọc nghĩa vụ từ outbox sau Publish, không đọc TextField RAM và không được gọi mỗi recomposition. HTTP ACK phải được xác minh trước khi đánh SYNCED.

- **Bài 2:** Kỳ vọng **3 thẻ**: `note-42` title **Compose tuần này**, hasDraft=true, editedAt=1200; `note-new` title **Ý tưởng mới**, hasDraft=true, editedAt=1100; `note-10` title **Học Room**, hasDraft=false, editedAt=900. UNION không lọc có thể tạo hai thẻ note-42; chỉ JOIN notes làm mất draft mới chưa có row notes.

- **Bài 3:** Query cần cả `accountId='acct-B'` và `noteId='note-42'`. AccountId phải đến từ session/authenticated account scope của host, không chỉ từ deep link. Test seed A/B trùng noteId, mở từ B và assert body B đúng, body A không xuất hiện; backend vẫn kiểm tra authorization. NoteId một mình không đủ.

- **Bài 4:** Có, vì projection cho danh sách ưu tiên title draft **“Kế hoạch Compose”** và hasDraft=true. ViewModel dùng `query.trim()` cho filter, nhưng TextField có thể giữ raw input `"  compose  "` để người dùng chỉnh sửa tự nhiên. Không gọi remote search khi gõ trong bản demo.

- **Bài 5:** `contains(ignoreCase=true)` không bảo đảm accent-insensitive; **ghi chu** khác **Ghi chú**. Có thể xây normalized search tokens và Room FTS/indices/Paging theo nhu cầu. Test chữ hoa/thường, Unicode có dấu/không dấu, emoji/combining marks và tốc độ trên tập dữ liệu lớn. Không hứa SQL LOWER mặc định xử lý mọi Unicode.

- **Bài 6:** Phải INSERT draft bền trước `nav.navigate("editor/{noteId}")`. Nếu INSERT lỗi thì hiển thị lỗi/tùy chọn retry và **không navigate**; chặn nhấn Tạo lặp trong lúc `creating=true`, ID phải duy nhất. Editor load NotFound chỉ cho ID thực sự không tồn tại, không âm thầm tạo row từ mọi deep link.

- **Bài 7:** Notes vẫn giữ **title cũ, localRevision=7 và syncState ban đầu**; note_drafts có title mới, baseNoteRevision=7, savedAt mới; sync_outbox **không thêm operation** chỉ vì Save Draft. Sau transaction, UI được báo **“Đã lưu bản nháp trên thiết bị”**, không “Đã đồng bộ”.

- **Bài 8:** Không thể đảm bảo khôi phục `ABC` vì nó chỉ nằm trong ViewModel RAM. SavedStateHandle có thể hỗ trợ một số UI state nhỏ tùy lifecycle nhưng không phải cơ sở dữ liệu bền. Room draft đã commit mới chắc chắn được load theo contract. Có thể thêm autosave serialized/debounced, hiển thị đúng “Đang lưu/Chưa lưu” và Save Draft explicit, chấp nhận/giải thích khoảng ký tự cuối chưa commit.

- **Bài 9:** **Lưu nháp và thoát:** commit D2 → Room draft D2 rồi navigate. **Bỏ thay đổi mới:** bỏ buffer D2, draft Room vẫn là D1. **Ở lại:** giữ buffer D2, chưa commit. Không được xóa D1 chỉ vì chọn bỏ những thay đổi chưa lưu; muốn xóa draft đã lưu phải có confirm riêng.

- **Bài 10:** Có; draft rỗng đã INSERT nên danh sách có thẻ “Không có tiêu đề — Bản nháp”. Có thể hỏi người dùng có muốn hủy draft trống khi rời editor, hoặc cleanup **chỉ draft rỗng đã xác định rõ và thông báo**. Tự xóa mọi draft cũ có nguy cơ mất nội dung quý hoặc nháp người dùng cố tình giữ để tiếp tục.

- **Bài 11:** Với notes rev7/draft base7, transaction phải validate revision, upsert notes title mới rev8, delete draft, insert outbox operation mới với snapshot rev8. Nếu insert fail phải rollback toàn bộ. UI chỉ nói **“Đã lưu trên thiết bị, chờ đồng bộ”** sau commit; chỉ server ACK đúng + Room commit mới được nói “Đã đồng bộ”.

- **Bài 12:** `withTransaction` phải **rollback upsert notes và delete draft** nếu INSERT outbox vi phạm PK. Test seed một operationId trùng, assert notes vẫn revision cũ/title cũ, draft còn nguyên, scheduler chưa được gọi và không có operation mới. Hai transactions riêng có thể làm mất draft hoặc thiếu nghĩa vụ sync khi lỗi giữa chừng.

- **Bài 13:** Nếu title/body giống notes, `AlreadySaved` không tăng revision và không INSERT outbox. Nếu có draft tương đương, có thể xóa draft trong transaction để trở về nội dung notes đã publish. Đây là nhánh giảm công việc thừa mà không làm thay đổi nghiệp vụ.

- **Bài 14:** Repository trả **Conflict** vì baseRevision=7 không còn bằng currentRevision=8, không thay notes/outbox. Bỏ điều kiện revision sẽ che xung đột và ghi đè phiên bản mới. Cần xem note mới/draft cũ, cho user chọn merge/resolve, rồi tạo snapshot dựa trên revision mới qua transaction có điều kiện.

- **Bài 15:** Không. Hai draft cùng base note rev7 có thể last-writer-wins vì draft table chưa có `draftRevision`. Bổ sung draft version/token và DAO `UPDATE ... WHERE draftRevision=:expected`, kiểm tra affected rows; hoặc owner/lease theo phiên. Test hai writer cùng expected draft revision, chỉ một update thành công, writer còn lại nhận conflict thay vì mất dữ liệu.

- **Bài 16:** Đây có thể là trạng thái **đúng**: Room commit local hoàn tất, WorkManager chờ CONNECTED constraint. Server ACK sau HTTP mới xác định SYNCED, và Room cần ghi kết quả hợp lệ. WorkInfo.SUCCEEDED chỉ báo work hoàn tất theo contract scheduler, không bảo đảm mọi outbox entry ACKED.

- **Bài 17:** Giữ **op-42-v8 và payload snapshot v8**, chỉ requestId của HTTP attempt có thể đổi. Outbox bền cho phép retry sau process death/timeout. Fake backend nên assert **sideEffectCount=1** sau hai attempts cùng ID/payload và ACK trả đúng operationId/version; nếu cùng ID nhưng payload đổi thì phải reject theo idempotency policy.

- **Bài 18:** Seed DB theo schema live có note/draft A rồi chạy migration thật sang schema mới, assert nội dung/baseRevision/draft ID còn. Sau login B, `observeCards("acct-B")` và editor B không thấy draft A; khi quay lại A mới thấy. Test DB mới rỗng không chạy đường nâng cấp và không thể chứng minh bảo toàn dữ liệu cũ.

- **Bài 19:** Dùng projection preview có giới hạn, SQL/FTS hoặc normalized search index theo account/draft, và Paging3 thay vì lọc full bodies. Đo ít nhất **first-render latency, search p50/p95, Room query time, memory/GC, jank/frame time, scroll latency, draft save latency và số SQL queries**. Draft có nội dung riêng nên index phải được cập nhật khi lưu/xóa/publish, tuân thủ quyền riêng tư.

- **Bài 20:** Chọn tối thiểu 12 ca độc lập từ ma trận mục 24; mỗi ca phải xác nhận state Room, ViewModel và UI theo hợp đồng. Ví dụ test rollback cần SQLite thật; Back cần Compose/UI; process restart cần on-disk DB/device; WorkManager/backend cần fake/staging. **UNKNOWN/NOT_TESTED không phải PASS**. Kịch bản đổi account cần evidence cách ly cả danh sách và operations.

### 26.1. Tự đánh giá một câu trả lời

| Câu hỏi | Đạt khi câu trả lời... |
| --- | --- |
| **Draft đã bền chưa?** | Phân biệt RAM và Room transaction commit, không đoán từ TextField. |
| **Đúng account/note chưa?** | Có accountId + noteId xuyên DAO/VM/navigation. |
| **Search hoạt động theo dữ liệu nào?** | Nêu rõ published vs draft preview và quy tắc lọc. |
| **Save có nguyên tử không?** | Notes + delete draft + outbox cùng Room transaction. |
| **Có thể mất edit mới không?** | Có baseRevision check/conflict path. |
| **Back có an toàn không?** | Có dialog/ý nghĩa của bỏ thay đổi mới vs xóa draft. |
| **Offline có còn dùng được không?** | Room lưu cục bộ không đợi HTTP/Worker. |
| **Đã đồng bộ thật chưa?** | Chỉ server ACK hợp lệ + Room update mới SYNCED. |
| **Test gì để chứng minh?** | Chọn đúng Room/ViewModel/Compose/device/backend tầng test. |

**Khi làm bài, không lấy lời giải của một tình huống làm trạng thái đầu vào cho tình huống tiếp theo** nếu đề không nêu chuỗi mốc; như vậy sẽ khiến revision/số operation và kết luận bị sai.

## 27. Checklist hoàn thiện capstone

### 27.1. Dữ liệu và quyền truy cập

- [ ] Có bảng **notes** và **note_drafts** riêng, tránh viết đè nội dung chính thức khi user chỉ lưu nháp.
- [ ] Khóa notes/drafts gồm **accountId + noteId**; DAO không đọc/xóa dữ liệu của account khác.
- [ ] Draft mới có thể tồn tại dù notes chưa có row.
- [ ] Danh sách hợp nhất không tạo thẻ trùng cho note vừa có notes vừa có draft.
- [ ] Danh sách ưu tiên preview của draft khi đã commit; có nhãn “Bản nháp”.
- [ ] Room revision dùng để phát hiện stale editor, không tự ghi đè bản mới hơn.
- [ ] Đã xác định chính sách xử lý **hai cửa sổ cùng sửa một draft**; nếu hỗ trợ, có draft revision/CAS.
- [ ] Có kiểm soát giới hạn nội dung và thông báo invalid rõ.
- [ ] Không log title/body thật, token, attachment hay nội dung riêng tư vào analytics.
- [ ] Nếu dùng backup, các quy tắc backup/encryption/retention phù hợp chính sách dữ liệu.

### 27.2. Danh sách và tìm kiếm

- [ ] **Loading**, **Empty**, **No-results**, **Error** được render khác nhau.
- [ ] Tìm theo title/body phù hợp dữ liệu đang hiển thị, bao gồm bản nháp đã commit.
- [ ] Query rỗng/blank trả toàn bộ danh sách của account hiện hành.
- [ ] Search không tự gọi HTTP trong `onValueChange` hoặc Composable body.
- [ ] Không giả định `contains(ignoreCase=true)` là tìm kiếm bỏ dấu tiếng Việt.
- [ ] LazyColumn có **stable key** không phụ thuộc vị trí sort.
- [ ] Tạo bản nháp mới trước navigation và không double-create khi bấm nhanh.
- [ ] Nếu tạo mới thất bại, màn hiển thị lỗi và cho thử lại.
- [ ] Nếu danh sách lớn, có kế hoạch FTS/Paging/index/preview projection và benchmark.
- [ ] Account switch reset query/cache/nội dung phù hợp; không lộ note của account cũ.

### 27.3. Editor và lưu bản nháp

- [ ] Editor mở đúng noteId qua Navigation Compose, không truyền toàn bộ body trong route.
- [ ] Editor load từ **draft nếu có**, ngược lại từ notes.
- [ ] Editor có **Loading/NotFound/Error/Editing** rõ ràng.
- [ ] `onTitleChanged` và `onBodyChanged` chỉ sửa UI buffer, không hứa đã commit.
- [ ] `isDirty` phản ánh thay đổi chưa được lưu theo policy.
- [ ] Nút **Lưu bản nháp** gọi Repository và chỉ thông báo thành công sau Room commit.
- [ ] Lưu nháp không tăng revision notes hoặc tạo sync outbox.
- [ ] Khi Save đang chạy, tránh hai thao tác ghi cạnh tranh cùng buffer.
- [ ] Lưu lỗi giữ title/body và có trạng thái retry, không xóa buffer thầm lặng.
- [ ] Nút **Lưu ghi chú** validate nội dung, revision và user/account scope.
- [ ] Khi Publish thành công, notes update + xóa draft + chèn outbox **trong một transaction**.
- [ ] Khi nội dung không đổi, `AlreadySaved` không tạo operation sync thừa.
- [ ] Khi outbox insert lỗi, transaction rollback và draft còn nguyên.
- [ ] Stale editor báo Conflict, không tự đổi revision để ghi đè.
- [ ] Nút **Xóa bản nháp đã lưu** có xác nhận, không xóa notes chính thức.

### 27.4. Navigation, Back và lifecycle

- [ ] ViewModel scope vào đúng NavBackStackEntry, không tạo mới theo mỗi recompose.
- [ ] Quay về danh sách qua event/Navigation, danh sách cập nhật theo Room Flow.
- [ ] Back khi dirty hiển thị **Lưu nháp và thoát / Bỏ thay đổi mới / Ở lại**.
- [ ] “Bỏ thay đổi mới” chỉ bỏ buffer chưa commit, không xóa draft đã lưu trước.
- [ ] Khi isBusy=true, Back không bỏ màn trước khi có kết quả transaction.
- [ ] Bản nháp đã commit còn sau Activity recreation và process restart khi database tồn tại.
- [ ] Không coi remember/rememberSaveable/SavedStateHandle là database thay thế Room.
- [ ] Nếu autosave được thêm, UI phân biệt **đang lưu/đã lưu/chưa lưu**, test debounce/race/process death.
- [ ] Rotation/IME/predictive Back/large screen không làm mất một bản nháp đã commit.
- [ ] Unknown noteId/deep link không tự tạo note và không vượt account scope.

### 27.5. WorkManager và offline-first

- [ ] Publish cục bộ thành công được báo **độc lập với mạng**.
- [ ] Outbox operation chứa **ID duy nhất, accountId, noteId, revision và payload snapshot**.
- [ ] WorkManager chỉ gửi operation khi đủ điều kiện; không đọc buffer chưa commit.
- [ ] Lưu bản nháp không enqueue HTTP nếu policy chỉ cho sync ghi chú chính thức.
- [ ] Enqueue sau Room commit; có reconcile nếu process chết trước enqueue.
- [ ] WorkManager unique work/race không làm pending bị bỏ quên.
- [ ] Retry timeout giữ nguyên operationId/payload.
- [ ] Server ACK đúng operation/revision mới đánh notes SYNCED qua Room transaction.
- [ ] HTTP 401/409/429/5xx không làm mất note/draft local.
- [ ] Worker lấy token theo account operation, không dùng token account khác.
- [ ] Nếu app demo chỉ dùng No-op scheduler, UI không tuyên bố server đã đồng bộ.

### 27.6. Kiểm thử và release

- [ ] Unit tests cho list query/filter, account scope và navigation event.
- [ ] Room tests cho tạo nháp, đọc list, lưu nháp, publish, AlreadySaved, conflict, rollback.
- [ ] SQLite test xác minh notes cũ không đổi khi Save Draft.
- [ ] On-disk/process restart test cho bản nháp đã commit.
- [ ] Migration tests từ schema đã phát hành, không destructive reset dữ liệu thật.
- [ ] Compose UI tests cho Save/Back/dialog/status/error và các semantics testTags.
- [ ] Có regression test tài khoản A/B trùng noteId và callback đến muộn.
- [ ] Có WorkManager test cho offline/retry/missed wake-up nếu engine đồng bộ đã tích hợp.
- [ ] Có fake/staging test server idempotency nếu đã nối HTTP.
- [ ] Test TalkBack, font scale lớn, IME, gesture navigation, tablet/foldable trên thiết bị phù hợp.
- [ ] Có kịch bản fixture 10.000 notes/300 drafts để đo search/scroll/Room query khi mở rộng.
- [ ] Thử build **signed release AAB** và Room migration, không dựa hoàn toàn debug APK.
- [ ] Phân biệt **test dự kiến** với **test đã chạy PASS** trong biên bản.

### 27.7. Bảng bàn giao cuối bài

~~~text
FEATURE: Offline Notebook — List/Search/Edit/Drafts
BUILD: (versionCode, variant, artifact hash)
ACCOUNT SCOPE: (test fixture, không dùng PII thật)
ROOM SCHEMA: (version)

LIST + SEARCH: PASS / FAIL / NOT_TESTED
CREATE DRAFT: PASS / FAIL / NOT_TESTED
SAVE DRAFT: PASS / FAIL / NOT_TESTED
DRAFT RESTORE: PASS / FAIL / NOT_TESTED
PUBLISH ATOMIC: PASS / FAIL / NOT_TESTED
REVISION CONFLICT: PASS / FAIL / NOT_TESTED
OUTBOX PENDING: PASS / FAIL / NOT_TESTED
ACCOUNT ISOLATION: PASS / FAIL / NOT_TESTED
BACK + IME + ACCESSIBILITY: PASS / FAIL / NOT_TESTED
PROCESS RESTART: PASS / FAIL / NOT_TESTED
ROOM MIGRATION: PASS / FAIL / NOT_TESTED
SIGNED RELEASE AAB: PASS / FAIL / NOT_TESTED

BLOCKERS / KNOWN LIMITATIONS:
  - (ghi đúng trạng thái thật, ví dụ sync engine chưa tích hợp)

NEXT STEPS:
  - (nhiệm vụ và owner)

REVIEWER / DATE / EVIDENCE:
  - (điền sau khi chạy kiểm thử)
~~~

**Không đánh toàn bộ PASS chỉ vì đã copy code vào dự án.** Bản nháp có thể lưu đúng trong demo nhưng vẫn cần kiểm tra lifecycle, multiaccount, database migration và artifact release trước khi phân phối.

## 28. Tài liệu tham khảo

Khi tích hợp vào dự án cụ thể, đọc các tài liệu gốc dưới đây theo **phiên bản AndroidX/Compose/Room/AGP** thực tế. API và tên dependencies có thể thay đổi; không dùng một snippet minh họa như bằng chứng đã build.

- **Android Developers — Jetpack Compose state:** https://developer.android.com/develop/ui/compose/state
- **Android Developers — Compose side effects:** https://developer.android.com/develop/ui/compose/side-effects
- **Android Developers — Navigation with Compose:** https://developer.android.com/develop/ui/compose/navigation
- **Android Developers — ViewModel:** https://developer.android.com/topic/libraries/architecture/viewmodel
- **Android Developers — Coroutines and lifecycle-aware collection:** https://developer.android.com/topic/libraries/architecture/coroutines
- **Android Developers — Room persistence library:** https://developer.android.com/training/data-storage/room
- **Android Developers — Accessing data using Room DAOs:** https://developer.android.com/training/data-storage/room/accessing-data
- **Android Developers — Defining relationships with Room:** https://developer.android.com/training/data-storage/room/relationships
- **Android Developers — Testing Room databases and migrations:** https://developer.android.com/training/data-storage/room/testing-db
- **Android Developers — WorkManager overview:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers — WorkManager testing:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing
- **Android Developers — Compose UI testing:** https://developer.android.com/develop/ui/compose/testing
- **Android Developers — Paging 3 overview:** https://developer.android.com/topic/libraries/architecture/paging/v3-overview
- **Android Developers — Compose window insets:** https://developer.android.com/develop/ui/compose/system/insets
- **Android Developers — Database Inspector:** https://developer.android.com/studio/inspect/database
- **Android Developers — Network Inspector:** https://developer.android.com/studio/debug/network-profiler
- **Android Developers — Macrobenchmark:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview
- **Kotlin — Flow:** https://kotlinlang.org/docs/flow.html
- **Kotlin — Coroutines tests:** https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/

**Phạm vi kỹ thuật thực tế:** Các mã ví dụ minh họa liên kết chức năng; không phải một dự án đã đóng gói hoàn chỉnh. Để chạy cần tạo đúng file/source set, dependency aliases trong version catalog hoặc Gradle trực tiếp, Room KSP/compiler, Activity/Navigation Compose, Material3, Test runner, Manifest, theme/resources và DI/session scope. `NotebookOutboxWorker` ở phần adapter là **điểm nối với engine đồng bộ đã được triển khai riêng**, không có backend giả được coi là production.

**Giới hạn phiên bản và dữ liệu:** Giá trị ID, revision, accountId, ngưỡng length và số lượng bản ghi đều là **ví dụ học tập**. Thực tế phải chọn chính sách retention/draft syncing, bảo mật, migration, support Android API và tải dữ liệu phù hợp sản phẩm. Không đưa dữ liệu người dùng thật vào ví dụ công khai hoặc báo cáo testcase.

**Giới hạn kiểm chứng:** Việc soạn bài không đồng nghĩa đã chạy Gradle, emulator, device tests, SQLite migration suite, backend sync hay phát hành Google Play. Các bảng PASS/FAIL là mẫu để điền **sau khi thực thi**. Phần Content QA chuyên môn được thực hiện ở vòng riêng theo quy trình module, không phải trong bước viết Markdown hiện tại.

## 29. Ghi nhớ

**Danh sách, tìm kiếm và editor không phải ba bộ dữ liệu khác nhau.** Chúng phải cùng đi qua **Repository và Room**: danh sách quan sát Flow hợp nhất notes + drafts, ô tìm kiếm lọc nội dung đang được hiển thị, editor mở bằng accountId/noteId và ViewModel quản lý buffer đang gõ. Room transaction tạo ranh giới rõ ràng giữa **nội dung trong RAM** và **bản nháp đã lưu bền**.

Với bản nháp, **Lưu bản nháp** chỉ cập nhật note_drafts; Back khi còn thay đổi mới cần cho user chọn **lưu/không lưu/ở lại**. Với **Lưu ghi chú**, Repository phải so revision, commit **notes + delete draft + outbox** trong một transaction, rồi mới yêu cầu WorkManager đồng bộ khi có điều kiện. Nếu nội dung không đổi, không tạo operation sync thừa; nếu phiên bản đã thay, trả Conflict thay vì đè dữ liệu.

**Kiểm thử đúng là kiểm thử từng ranh giới:** Room test xác minh transaction/rollback, ViewModel test kiểm tra search và event, Compose test kiểm tra thao tác/nhãn, device test kiểm tra process death/IME/Back, còn fake/staging API test xác minh idempotency và ACK khi hệ thống đồng bộ đã nối. Không nói “đã đồng bộ” chỉ vì user đã lưu nháp hoặc WorkManager chạy xong.

Khi đạt các bất biến này, ứng dụng sổ tay Android bằng **Kotlin và Jetpack Compose** có một luồng **danh sách → tìm kiếm → chỉnh sửa → lưu bản nháp → lưu ghi chú** dễ dùng, bảo toàn dữ liệu ngoại tuyến và có nền tảng vững chắc để đo hiệu năng, xử lý đồng bộ nền và chuẩn bị phát hành trên Google Play.
