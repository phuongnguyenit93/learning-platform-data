# Dùng debugger tìm trạng thái không nhất quán giữa UI và repository

## Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Phân biệt **trạng thái UI đang hiển thị**, **StateFlow của ViewModel**, **dữ liệu Repository**, **bản ghi Room** và **trạng thái server** thay vì xem mọi lớp là một biến `note`.
2. Tái hiện một tình huống giao diện Compose hiển thị thông tin cũ trong khi Repository đã ghi dữ liệu mới, rồi đặt giả thuyết có thể kiểm chứng.
3. Dùng **Android Studio Debugger** để đặt breakpoint ở event handler, ViewModel, mapper, Repository, DAO và điểm phát StateFlow; quan sát call stack, variables, Watches và Evaluate Expression một cách an toàn.
4. Biết lúc nào dùng breakpoint **Suspend: Thread** hay **Suspend: All**, và vì sao dừng toàn bộ process có thể làm thời gian thực, socket, transaction hoặc coroutine thay đổi hành vi.
5. Truy vết coroutine chạy trên Main/IO và sự kiện Flow/StateFlow mà không giả định thứ tự **launch** cũng là thứ tự **completion**.
6. Phát hiện lỗi `remember` thiếu key, state bị sao chép rồi ngừng quan sát, collector không theo lifecycle, `StateFlow` bị gán giá trị bằng nhau hoặc mapper làm mất field.
7. Phân biệt Room transaction **đã commit**, Room Flow **đã phát giá trị**, ViewModel **đã nhận**, Compose **đã recompose**, và backend **đã ACK**.
8. Dùng conditional breakpoints, logpoints và request/session generation để tìm race condition khi thao tác nhanh, mất mạng hoặc A logout/B login.
9. Phát hiện nhiều nguồn chân lý cạnh tranh: local optimistic state, Room Flow, remote response và trạng thái WorkManager được gán lên cùng một UI field.
10. Đọc một stack trace/coroutine stack có giới hạn: hiểu các inline/suspend frames và lý do việc Step Over không nhất thiết tiến qua toàn bộ tác vụ bất đồng bộ.
11. Viết thông tin chẩn đoán an toàn, không làm lộ nội dung ghi chú, token đăng nhập hoặc thông tin cá nhân vào log/ảnh debugger.
12. Xây checklist điều tra, ma trận kiểm thử hồi quy và sửa lỗi ở đúng tầng, không chữa bằng `delay()`, `Thread.sleep()` hoặc `notifyDataSetChanged()` vô cớ.
13. Phân biệt chức năng debug đang chạy với việc xây tài liệu: mã minh họa chỉ là mẫu, phải điều chỉnh theo schema/versions khi tích hợp project thật.

## 1. Bối cảnh: ứng dụng sổ tay offline-first hiển thị sai

Dịch vụ **ANDROID_APPLICATION_DEVELOPMENT** tập trung phát triển Android bằng Kotlin và Jetpack Compose, tổ chức màn hình qua ViewModel/Flow, lưu dữ liệu bằng Room, đồng bộ khi offline bằng WorkManager, kiểm thử trên thiết bị, tối ưu hiệu năng và phát hành Google Play.

Trong chương **Chẩn đoán lỗi**, tình huống nghiên cứu là **“Dùng debugger tìm trạng thái không nhất quán giữa UI và repository”**. Đây là lỗi quan sát trạng thái, không chỉ là lỗi cú pháp Kotlin hay crash hiển nhiên.

Giả sử tài khoản **A** mở ghi chú **N01**. Người dùng sửa tiêu đề:

| Thuộc tính | Trước khi sửa | Sau khi bấm Lưu |
| --- | --- | --- |
| Account | `A` | `A` |
| Note ID | `N01` | `N01` |
| Title | “Lịch làm việc” | “Lịch làm việc mới” |
| Room revision | `7` | `8` |
| Room state | `SYNCED` | `PENDING` |
| Outbox command | Không có | `C42` chờ gửi |
| Backend revision | `7` | Vẫn là `7` trước ACK |
| Compose title kỳ vọng | “Lịch làm việc” | **“Lịch làm việc mới”** |
| Badge kỳ vọng | “Đã đồng bộ” | **“Chờ đồng bộ”** |

Một bug xảy ra: Room thật sự có title mới và revision 8, nhưng Compose tiếp tục hiện title cũ và badge **“Đã đồng bộ”**.

**Đừng kết luận ngay “Room không phát Flow” hoặc “Compose bị lỗi”.** Từng lớp có thể chính xác, trong khi mapper ở giữa làm mất state, một Composable nhớ giá trị cũ hoặc một remote callback đến muộn ghi đè UI.

### Phạm vi dữ liệu ví dụ

- N01, C42 và account A/B chỉ là **mã giả cho bài học**.
- Giao dịch local save và server ACK là **hai mốc khác nhau**.
- B không được nhìn thấy note của A nếu không có quyền.
- Nội dung từ server chỉ được xem là hợp lệ khi được backend xác thực và đối chiếu revision.
- Không sử dụng tài khoản, ghi chú, auth token hay dữ liệu riêng tư thật trong log chẩn đoán.

## 2. Triệu chứng khác nhau thường đến từ những lớp khác nhau

| Triệu chứng | Giả thuyết đầu tiên cần kiểm | Không nên làm ngay |
| --- | --- | --- |
| Room có title mới, UI vẫn cũ | StateFlow/mapper/Compose remember | Xóa database |
| UI có title mới, Room vẫn cũ | Optimistic UI chưa commit hoặc transaction lỗi | Tự đánh dấu SYNCED |
| UI hiện badge “Synced” khi outbox còn PENDING | Mapper gộp sai local save/remote ACK | Thêm `delay(500)` |
| UI nhảy về title cũ khi response server đến | Stale response không kiểm revision/generation | Chặn tất cả callback |
| Note của A lóe lên sau B login | StateFlow/cache không scope account | Chỉ ẩn item bằng UI |
| Room Flow không emit như kỳ vọng | Query sai, transaction rollback, collector không active | Tự gọi DAO lại liên tục |
| UI báo “Đã lưu” nhưng Room không có C42 | Repository trả thành công quá sớm hoặc outbox ghi ngoài transaction | Bỏ test offline |
| Spinner không tắt | State Loading không được reset khi lỗi/cancel | Sleep dài rồi tắt spinner |
| Chỉ lỗi sau xoay màn | State được giữ ở sai phạm vi | Thêm singleton UI state |
| Chỉ lỗi trên thiết bị chậm | Race và schedule không xác định | Tăng timeout vô hạn |

**Mục tiêu của debugger là xác minh hoặc bác bỏ từng giả thuyết dựa trên bằng chứng.** Đừng đoán từ một ảnh màn hình.

## 3. Sơ đồ luồng dữ liệu cần theo dõi

```mermaid
flowchart TD
    U["Người dùng bấm Lưu N01"] --> C["Compose onClick"]
    C --> VM["ViewModel.save()"]
    VM --> R["Repository.saveLocal()"]
    R --> TX["Room transaction"]
    TX --> NOTE[("notes: N01 revision 8")]
    TX --> CMD[("outbox: C42 PENDING")]
    NOTE --> F["Room Flow / DAO"]
    F --> MAP["Repository map domain model"]
    MAP --> S["ViewModel StateFlow"]
    S --> COLL["collectAsStateWithLifecycle"]
    COLL --> UI["Compose render title và badge"]
    CMD --> WM["WorkManager"]
    WM --> BACK["Backend verify+ACK"]
    BACK --> ACK["Room syncState SYNCED, revision"]
    ACK --> F
```

Một điểm quan trọng: **Flow từ Room có thể phát sau khi transaction commit**, rồi ViewModel mới map thành UI state; Compose nhận state sau đó. Thời gian của từng mốc không đồng nhất. Khi breakpoint đặt ở event handler, chưa có lý do để Room phải mang title mới ngay lập tức.

### Năm câu hỏi chẩn đoán căn bản

1. **Sự kiện:** ai gọi `save()`, với note/account nào?
2. **Lệnh:** Repository đã nhận giá trị mới chưa? Transaction đã commit hay rollback?
3. **Nguồn phát:** DAO Flow có phát bản ghi revision 8 không?
4. **Ánh xạ:** ViewModel StateFlow phát `title="Lịch làm việc mới"` và `sync=PENDING` chưa?
5. **Render:** Composable có đọc chính state đó, hay đang dùng một bản nhớ/cached state khác?

## 4. Chuẩn hóa điều kiện tái hiện trước khi mở debugger

Debugger chỉ hữu ích khi lỗi có thể tái hiện. Ghi lại trình tự và điều kiện tối thiểu, không chụp dữ liệu nhạy cảm.

```text
Thiết bị / Emulator: debug build của ứng dụng
Phiên: đăng nhập A
Note: N01, revision=7, title="Lịch làm việc"
Mạng: OFFLINE
Hành động:
  1) Mở N01
  2) Sửa title -> "Lịch làm việc mới"
  3) Bấm Lưu một lần
  4) Quan sát UI vẫn title cũ
Kỳ vọng:
  Room note N01 revision=8
  Outbox C42=PENDING
  UI title mới, badge "Chờ đồng bộ"
Không kỳ vọng:
  Backend ACK hoặc badge SYNCED khi offline
```

### Kiểm tra nguyên nhân môi trường

- Đúng **build variant** và đúng APK đang chạy?
- IDE đã attach debugger vào **đúng process** (app có thể có multiprocess)?
- Code được build với debug information và source đang tương ứng APK?
- Có dữ liệu cũ trong Room từ lần test trước không?
- Auto-sync hoặc WorkManager có thể chạy ngay khi mở mạng lại không?
- Có nhiều tài khoản cùng `noteId="N01"` không?
- Đã bật/giữ network inspector, developer options hoặc debug-only flags làm thay đổi timing chưa?

**Không dùng destructive migration hay xóa dữ liệu thật** để “làm sạch lỗi”. Với fixture thử nghiệm, có thể reset riêng môi trường test theo quy trình.

## 5. Định nghĩa invariant: điều gì phải luôn đúng?

Trước khi bấm Run/Debug, viết **bất biến** để biết breakpoint ở tầng nào.

| Bất biến | Cách kiểm |
| --- | --- |
| Sau local save commit, Room của A/N01 có revision 8, title mới | DAO query theo account + note |
| Room note và outbox C42 cùng commit | Room transaction / DB inspection |
| `SavedLocal` không đồng nghĩa `Synced` | UI state mapping |
| ViewModel không công bố revision 7 như “mới hơn” revision 8 | State/revision comparison |
| UI không render note khác account đang đăng nhập | Session generation/account check |
| Mọi lần ACK được xác minh đúng command/revision | Repository sync processor |
| Lỗi mạng không xóa bản ghi local | Room/outbox state |
| Response cũ không ghi đè thay đổi mới | Request ID/base revision guard |

Ví dụ quy tắc nghiệp vụ:

```text
UI(A, N01).title = Room(A, N01).title
  khi màn đang hiển thị bản ghi local mới nhất
  và không còn bản edit chưa lưu đang được người dùng chỉnh.

Room(A, N01).syncState = SYNCED
  chỉ sau khi backend ACK hợp lệ được ghi bền.
```

**Ngoại lệ có chủ đích:** khi người dùng đang nhập **bản nháp chưa lưu**, TextField nên hiển thị text draft, không bị Room Flow ghi đè từng ký tự. Vì vậy cần phân biệt `draftTitle` (UI) với `savedTitle` (Room).

## 6. Đánh dấu các mốc bằng state thay vì đoán thời gian

Các mốc kiểm thử cho N01:

```text
T0  UI Editing  : user thay draft title
T1  UI Saving   : ViewModel gọi repository
T2  Room commit : note rev8 + command C42
T3  DAO Flow    : emit note rev8 PENDING
T4  StateFlow   : emit UI SavedLocal + title mới
T5  Compose     : render title mới, badge Pending
T6  WorkManager : gửi C42 khi có mạng/đúng account
T7  Backend ACK : xác nhận revision hợp lệ
T8  Room commit : note syncState=SYNCED
T9  Compose     : badge Synced
```

Khi offline, **T6–T9 có thể chưa xảy ra**. Không dùng debugger để buộc đồng bộ sớm hơn hay coi trạng thái PENDING là lỗi. Lỗi đang điều tra là **T2/T3 đã có giá trị mới nhưng T4/T5 không phản ánh đúng**, hoặc ngược lại.

## 7. Cách khởi động Debugger trong Android Studio

Với ứng dụng Android có build variant debug:

1. Mở cấu hình Run/Debug của app; chọn thiết bị/emulator test.
2. Sử dụng **Debug** thay vì Run hoặc **Attach debugger to Android process** nếu app đã chạy.
3. Xác định **đúng process**, thread và breakpoint tại đoạn code được APK thực thi.
4. Đặt breakpoint bằng cách nhấp vào gutter cạnh dòng Kotlin. Khi code chạy tới đó, IDE hiển thị stack, thread, locals và Watches.
5. Dùng **Resume Program** để tiếp tục, **Step Over** qua lệnh hiện tại, **Step Into** vào hàm và **Step Out** ra caller.
6. Theo dõi **Coroutine Debugger** nếu phiên bản IDE/kotlinx.coroutines hỗ trợ: danh sách coroutine, trạng thái và stack frames.
7. Nếu breakpoint không trúng, kiểm lại biến thể build, đường code đang chạy, minification/optimization, coroutine đã chạy trước khi attach và có bật/tắt breakpoints không.

**Lưu ý phiên bản:** tên tab hoặc hành vi debugger có thể thay đổi giữa các bản Android Studio/IntelliJ. Bản chất vẫn là debug process, source breakpoint, stack/variables và coroutine inspection.

### Debug build và production build khác nhau

- Debugger thường dễ quan sát với **debuggable build**, phù hợp fixture và dữ liệu giả.
- Không bật `android:debuggable="true"` cho bản release chỉ để chẩn đoán.
- Với bản release đã obfuscate, stacktrace có thể cần mapping file, nhưng đây là luồng điều tra khác.
- Thông tin Variables/Evaluate có thể chứa nội dung nhạy cảm; không chia sẻ nguyên ảnh/tệp dump ngoài môi trường được phép.

## 8. Bảng kế hoạch breakpoint theo ranh giới dữ liệu

| Điểm | Dòng cần dừng | Giá trị phải quan sát |
| --- | --- | --- |
| B1 — Compose | `onClick = { onSave(...) }` | noteId, draft title, account UI |
| B2 — ViewModel | `fun save()` / trước launch | current session generation, draft |
| B3 — Repository | `saveLocal(...)` entry | noteId, account, revision/base revision |
| B4 — Room | trước `withTransaction` | note update + outbox C42 |
| B5 — Repository | sau transaction thành công | DB operation completed; trạng thái local |
| B6 — DAO Flow | ở `map { entity -> ... }` | title/revision/sync state đã emit |
| B7 — ViewModel | `_uiState.value = ...` | StateFlow trước/sau, version |
| B8 — Compose | nơi render `Text(ui.title)` | ui.title thực tế, state được collect |
| B9 — Sync Worker | trước/ sau backend call | command owner, revision, ACK result |
| B10 — ACK transaction | khi set `SYNCED` | ACK đã xác minh hay chỉ HTTP 200 |

**Không cần đặt tất cả breakpoint cùng lúc.** Bắt đầu từ tầng gần sự khác biệt nhất và mở rộng ra hai phía. Ví dụ Room rev8 đúng nhưng StateFlow rev7 → xem B6/B7 trước; StateFlow rev8 đúng nhưng UI rev7 → xem B8/remember/collector.

## 9. Breakpoint ở thao tác Compose: kiểm draft hay dữ liệu đã lưu?

Đây là một mẫu UI có state rõ ràng:

```kotlin
data class NoteEditorUiState(
    val accountId: String,
    val noteId: String,
    val savedTitle: String,
    val draftTitle: String,
    val localRevision: Long,
    val syncState: NoteSyncState,
    val isSaving: Boolean
)

enum class NoteSyncState {
    PENDING, SENDING, SYNCED, CONFLICT, AUTH_REQUIRED
}
```

Composable:

```kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.runtime.Composable

@Composable
fun NoteEditorContent(
    ui: NoteEditorUiState,
    onTitleChange: (String) -> Unit,
    onSave: () -> Unit
) {
    TextField(
        value = ui.draftTitle,
        onValueChange = onTitleChange,
        label = { Text("Tiêu đề") }
    )

    Text(
        text = "Đã lưu: " + ui.savedTitle
    )

    Text(
        text = when (ui.syncState) {
            NoteSyncState.PENDING -> "Chờ đồng bộ"
            NoteSyncState.SENDING -> "Đang đồng bộ"
            NoteSyncState.SYNCED -> "Đã đồng bộ"
            NoteSyncState.CONFLICT -> "Xung đột dữ liệu"
            NoteSyncState.AUTH_REQUIRED -> "Cần đăng nhập lại"
        }
    )

    Button(onClick = onSave, enabled = !ui.isSaving) {
        Text(if (ui.isSaving) "Đang lưu…" else "Lưu")
    }
}
```

Khi breakpoint ở `onSave` được gọi:

- `draftTitle` nên là **“Lịch làm việc mới”**.
- `savedTitle` có thể vẫn là **“Lịch làm việc”** tại đúng T1; đây **chưa phải lỗi**.
- `localRevision` lúc bắt đầu có thể là **7**, trước commit 8.
- `syncState` có thể còn SYNCED đến khi transaction và Flow cập nhật; nếu UI lâu dài giữ SYNCED sau T2/T3 mới là bất thường.
- Nếu `draftTitle` đã sai ở B1, hãy sửa đường input state trước khi tra DAO.

### Tránh kết luận sai từ một snapshot debugger

Debugger dừng ở một dòng nghĩa là **thời gian tại breakpoint**; các tác vụ bất đồng bộ có thể chưa chạy. So sánh snapshot cần đặt cạnh **mốc hoàn tất xác định**, không dựa vào cảm giác “lẽ ra lúc này xong rồi”.

## 10. Breakpoint trong ViewModel: xem capture, coroutine và state source

Ví dụ ViewModel tối giản để chẩn đoán:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val repository: NoteRepository,
    private val session: SessionProvider
) : ViewModel() {

    private val mutable =
        MutableStateFlow<EditorScreenState>(
            EditorScreenState.Loading
        )

    val uiState = mutable.asStateFlow()

    fun saveDraft(
        noteId: String,
        title: String
    ) {
        val snapshot = session.currentSnapshot()
        if (snapshot == null) {
            mutable.value = EditorScreenState.SignedOut
            return
        }

        viewModelScope.launch {
            mutable.value = EditorScreenState.Saving(
                snapshot.accountId, noteId
            )

            try {
                repository.saveLocal(
                    accountId = snapshot.accountId,
                    noteId = noteId,
                    title = title
                )

                // Chỉ là ví dụ trạng thái "local save done".
                // Không tuyên bố backend SYNCED tại đây.
                if (session.currentSnapshot() == snapshot) {
                    mutable.value = EditorScreenState.SavedLocal(
                        snapshot.accountId, noteId
                    )
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                if (session.currentSnapshot() == snapshot) {
                    mutable.value = EditorScreenState.SaveFailed(
                        snapshot.accountId, noteId
                    )
                }
            }
        }
    }
}
```

Những type `NoteRepository`, `SessionProvider` và `EditorScreenState` cần được dự án định nghĩa. Đây là ví dụ ranh giới state, không phải ViewModel production hoàn chỉnh.

**Đặt breakpoint** trước `repository.saveLocal`, sau khi hàm trả về, và ở cả nhánh `catch`. Kiểm:

- `snapshot.accountId`, `snapshot.generation` còn hợp lệ không?
- `title` đã được copy đúng từ TextField chưa?
- ViewModel có `launch` rồi gán SavedLocal **ngoài** coroutine quá sớm không?
- `CancellationException` có bị catch và biến thành Error không?
- Có coroutine khác cùng ghi `mutable.value` từ collector Room không?
- Sau khi save, `SavedLocal` chỉ báo thao tác local; phần render title thực phải lấy từ Room Flow hoặc state đã được cập nhật nhất quán.

### Lỗi "launch không có nghĩa hoàn thành"

```kotlin
// SAI: ghi state Saved ngay sau khi chỉ lên lịch công việc.
fun save() {
    viewModelScope.launch {
        repository.saveLocal(...)
    }
    mutable.value = EditorScreenState.SavedLocal(...)
}
```

Dòng cuối chạy trước khi `saveLocal()` nhất thiết hoàn tất, có thể dẫn tới UI báo “Đã lưu” trong khi transaction thất bại.

## 11. Repository và Room transaction: xác định đã commit hay chưa

Repository nên phân biệt local save với backend sync. Ví dụ theo chuẩn Room:

```kotlin
import androidx.room.withTransaction

class RoomNoteRepository(
    private val database: NotebookDatabase
) : NoteRepository {
    override suspend fun saveLocal(
        accountId: String,
        noteId: String,
        title: String
    ) {
        database.withTransaction {
            val note = database.noteDao()
                .findById(accountId, noteId)
                ?: throw IllegalStateException("Note not found")

            database.noteDao().updateTitleAndState(
                accountId = accountId,
                noteId = noteId,
                newTitle = title,
                newRevision = note.localRevision + 1,
                newSyncState = NoteSyncState.PENDING.name
            )

            database.outboxDao().insertSaveCommand(
                accountId = accountId,
                noteId = noteId,
                commandId = newCommandId()
            )
        }
    }
}
```

Các DAO methods (bao gồm `findById()`), `NotebookDatabase` và `newCommandId()` là **mã minh họa cần định nghĩa**. SQLite không có cú pháp `SELECT ... FOR UPDATE` giống PostgreSQL; tính nguyên tử ở đây đến từ **Room transaction**, không phải tên một hàm query. Ý chính là **ghi note và outbox trong cùng một transaction**, không phải cấu trúc schema cố định.

### Tại breakpoint trước / sau transaction

- **Trước**: `note.localRevision=7`, title cũ; transaction chưa commit.
- **Trong**: DAO có thể thấy các thay đổi chưa commit theo ngữ cảnh transaction; observer bên ngoài chưa chắc nhận được.
- **Sau khi `withTransaction` trả thành công**: transaction hoàn tất; nếu throw, không được báo SavedLocal.
- **Sau transaction nhưng trước Room Flow emission**: UI vẫn có thể ở state cũ trong một khoảng hợp lệ.
- Nếu `outbox.insert` lỗi, transaction phải rollback cả update note; nếu không rollback, thiết kế transaction chưa đúng.

**Không dùng debugger để tự chạy lại `updateTitleAndState()` trong Evaluate Expression**: thao tác đó có side effect, làm kết quả điều tra không còn đáng tin.

## 12. Một bảng timeline giúp biết phải dừng ở đâu

Lưu các mốc theo giá trị (không cần dùng đồng hồ chính xác tuyệt đối):

| Mốc | Local revision | Room sync | StateFlow title | Compose title | Kết luận |
| --- | --- | --- | --- | --- | --- |
| B1 onClick | 7 | SYNCED | Cũ | Cũ | Hợp lý trước save |
| B3 repo entry | 7 | SYNCED | Cũ | Cũ | Hợp lý |
| B5 sau commit | 8 | PENDING | Có thể cũ | Có thể cũ | Chưa kết luận UI |
| B6 Flow emit rev8 | 8 | PENDING | Có thể cũ | Có thể cũ | Kiểm collector/mapper |
| B7 StateFlow emit rev8 | 8 | PENDING | Mới | Có thể cũ | Kiểm Compose collect |
| B8 Compose render | 8 | PENDING | Mới | **Phải mới** | Nếu cũ → lỗi UI state |
| B9 trước ACK | 8 | PENDING | Mới | Mới | Badge không được Synced |
| B10 sau ACK rev8 | 8 | SYNCED | Mới | Mới | Có thể hiển thị Synced |

**Phân loại lỗi:** Room rev8/Flow rev8 nhưng UI rev7 tại thời điểm render ổn định → vấn đề từ mapper/StateFlow/Compose. Nếu Room thực tế còn rev7, trở lại ViewModel/Repository/transaction. Nếu Room bị hạ rev7 sau khi từng là rev8, kiểm remote merge và concurrency.


## 13. Room Flow: kiểm chứng phát dữ liệu ở ranh giới DAO

Một lỗi thường bị gán nhầm cho Compose là **DAO không phát dữ liệu sau transaction**. Bắt đầu bằng query có account và note chính xác:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>
}
```

`NoteEntity` là type do project khai báo theo Room schema thực. Query phải scope theo account: nếu chỉ lọc `noteId`, hai account có cùng N01 có thể tạo dữ liệu lẫn nhau.

### Breakpoint ở ranh giới mapper

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

data class NoteSnapshot(
    val accountId: String,
    val noteId: String,
    val title: String,
    val localRevision: Long,
    val syncState: NoteSyncState
)

fun observeSnapshot(
    dao: NoteDao,
    accountId: String,
    noteId: String
): Flow<NoteSnapshot?> =
    dao.observeNote(accountId, noteId).map { entity ->
        // B6: breakpoint ở đây. Kiểm entity?.
        entity?.let {
            NoteSnapshot(
                accountId = it.accountId,
                noteId = it.noteId,
                title = it.title,
                localRevision = it.localRevision,
                syncState = enumValueOf(it.syncState)
            )
        }
    }
```

Tại B6, kiểm `entity` có revision 8, title mới và PENDING không. Nếu **có**, dữ liệu đã qua DAO; nếu **không**, kiểm transaction, query, account scope, database instance, invalidation và collector thực sự active.

### Dùng Database Inspector đúng cách

Android Studio **App Inspection / Database Inspector** có thể giúp xem các row của ứng dụng đang chạy trên môi trường hỗ trợ.

- Query theo **accountId + noteId**.
- Hiểu rằng một transaction đang bị dừng có thể **chưa commit**; inspector có snapshot/connection riêng.
- Không sửa row bằng tay trong lúc tái hiện race, vì điều đó tạo hiệu ứng không thuộc đường code đang điều tra.
- Kiểm ViewModel/Repository đang dùng **đúng database instance** và đúng owner.
- SQL logging/inspection có overhead, có thể thay timing; tái chạy không attach debugger sau khi sửa.

**Không kết luận DAO hỏng chỉ vì inspector thấy revision 8 còn UI là revision 7.** Kiểm tiếp B6/B7/B8.

## 14. StateFlow: dữ liệu bên trong và emission khác nhau

ViewModel nên dùng **immutable UI state** từ Repository:

```kotlin
data class NoteDetailUi(
    val accountId: String,
    val noteId: String,
    val title: String,
    val localRevision: Long,
    val syncState: NoteSyncState
)

fun NoteSnapshot.toUi(): NoteDetailUi =
    NoteDetailUi(
        accountId = accountId,
        noteId = noteId,
        title = title,
        localRevision = localRevision,
        syncState = syncState
    )
```

Tại mapper/StateFlow breakpoint, xem snapshot và UI state có cùng title/revision/sync không. Nếu B6 rev8 nhưng B7 rev7, đây là vùng nghi ngờ mapper hoặc concurrent writers; không thể chữa ở `Text()`.

### Bug mutate state tại chỗ

```kotlin
// SAI: sửa object mutable rồi gán cùng reference.
data class NoteHit(val id: String, val title: String)

data class BadScreenState(
    val visibleNotes: MutableList<NoteHit>
)

fun mutateInPlace(
    state: MutableStateFlow<BadScreenState>,
    hit: NoteHit
) {
    val current = state.value
    current.visibleNotes.add(hit)
    state.value = current
}
```

`StateFlow` conflates các giá trị bằng nhau theo `equals`. Nếu cùng object đã bị mutate rồi gán lại, có thể **không phát thay đổi**. Debugger thấy list chứa item mới không đủ chứng minh collectors đã nhận emission.

Sửa với state bất biến:

```kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update

data class GoodScreenState(
    val visibleNotes: List<NoteHit>
)

fun addHit(
    state: MutableStateFlow<GoodScreenState>,
    hit: NoteHit
) {
    state.update { current ->
        current.copy(
            visibleNotes = current.visibleNotes + hit
        )
    }
}
```

`update {}` an toàn hơn kiểu read/copy/write rời rạc khi nhiều coroutine cập nhật, nhưng **không tự xử lý account mismatch hay revision conflict**.

### Khi hai state bằng nhau

Khi giá trị mới bằng giá trị cũ theo `equals`, `StateFlow` có thể không emit: đây là hành vi bình thường. Nếu sync state hoặc revision khác mà UI state không biểu đạt được, **sửa model/mapper**, không thêm timestamp ngẫu nhiên chỉ để ép recomposition.

## 15. Compose remember thiếu key: UI vẫn giữ title cũ

Composable lỗi:

```kotlin
@Composable
fun BrokenNoteHeader(ui: NoteDetailUi) {
    val title = remember {
        ui.title
    }
    Text(title)
}
```

`remember` giữ giá trị qua recomposition tại cùng vị trí. Khi `ui.title` đổi từ “Lịch làm việc” sang “Lịch làm việc mới”, block bên trong **không chạy lại**. Debugger B7 thấy title mới, B8 đọc biến `title` cũ.

Sửa nếu chỉ hiển thị dữ liệu:

```kotlin
@Composable
fun NoteHeader(ui: NoteDetailUi) {
    Text(ui.title)
}
```

Hoặc nếu phải cache một phép tính:

```kotlin
@Composable
fun DerivedNoteHeader(ui: NoteDetailUi) {
    val label = remember(ui.title) {
        "Ghi chú: " + ui.title
    }
    Text(label)
}
```

**Không dùng `remember(ui.noteId)` làm key duy nhất** nếu cùng note vẫn thay đổi title. Khi chỉ là phép nối chuỗi rẻ, đọc trực tiếp state thường dễ đúng hơn.

### Draft TextField là ngoại lệ

Draft người dùng đang nhập **có thể cần giữ độc lập** với title trong Room để Flow không ghi đè từng ký tự. Với trường đó, nên dùng `ViewModel` làm state holder hoặc `rememberSaveable` được scope theo note/account đúng cách. Khi đổi note/account, reset/restore theo chính sách; khi save xong, tránh ghi đè bản nháp mới bằng ACK của lần save cũ.

**Câu hỏi debugger:** B8 đang render `ui.title` từ ViewModel, hay một bản copy được nhớ từ frame cũ?

## 16. rememberSaveable và phạm vi khôi phục sai

Ví dụ không phù hợp để hiển thị canonical title:

```kotlin
@Composable
fun BrokenNoteTitle(ui: NoteDetailUi) {
    var shownTitle by rememberSaveable {
        mutableStateOf(ui.title)
    }
    Text(shownTitle)
}
```

`rememberSaveable` có thể giữ giá trị qua activity recreation, nhưng không tự đồng bộ với Room Flow mới. Nó tốt cho **draft UI có chủ đích**, không phù hợp cho savedTitle.

Kiểm:

- `rememberSaveable` được scope theo note và account hay không?
- Màn điều hướng mới có dùng lại slot Compose của note cũ?
- `LaunchedEffect(ui.noteId)` có thiếu account khi reset draft?
- Nếu user chưa lưu, reset dựa vào mỗi Flow emission có làm mất edit hợp lệ?
- `SavedStateHandle` có giữ dữ liệu của session đã logout không?

**Bài học:** xác định nguồn chân lý cho từng field. Draft thuộc UI, saved data thuộc Repository/Room; chúng không có lifecycle giống nhau.

## 17. collectAsStateWithLifecycle và collector chưa hoạt động

Một Route phổ biến:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteDetailRoute(viewModel: NoteDetailViewModel) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    NoteDetailContent(ui)
}
```

`NoteDetailViewModel` và `NoteDetailContent` là type thuộc project.

Nếu Room Flow/StateFlow đã có rev8 nhưng UI còn rev7:

1. Compose đang đọc **cùng ViewModel instance** với debugger không?
2. Lifecycle owner đang **STARTED** hoặc trạng thái tối thiểu mà collector yêu cầu?
3. Màn có ở back stack/inactive, hay đã rời composition?
4. Producer có dùng `stateIn(SharingStarted.WhileSubscribed(...))` và đang thiếu subscriber không?
5. Một collector khác có ghi đè `_uiState` sau khi rev8 đến không?
6. Composable con có copy state bằng `remember` thiếu key không?

`collectAsStateWithLifecycle()` có thể **tạm dừng collection khi lifecycle không active**, đó không phải mất dữ liệu. Khi quay lại, `StateFlow` thường cung cấp giá trị hiện tại. Điều quan trọng là **đúng owner, producer và state model**.

### Không đặt collector trong Composable body

```kotlin
// SAI nếu thực hiện trên mỗi recomposition.
viewModelScope.launch {
    repository.observeNote(...).collect {
        mutable.value = it.toUi()
    }
}
```

Việc này có thể tạo nhiều collectors. Dùng `stateIn`, `flatMapLatest`, `LaunchedEffect` có key đúng hoặc một scope ViewModel có lifecycle xác định.

## 18. ViewModel có hai producer ghi đè nhau

Giả sử có hai coroutine:

```kotlin
// Producer 1: Room Flow
viewModelScope.launch {
    repository.observeNote(accountId, noteId).collect { note ->
        _ui.value = note.toUi()
    }
}

// Producer 2: save result từ snapshot cũ
viewModelScope.launch {
    repository.saveLocal(accountId, noteId, title)
    _ui.value = oldUi.copy(isSaving = false)
}
```

Nếu `oldUi` được chụp trước khi Room emit rev8, coroutine save có thể **gán lại rev7** sau khi collector vừa đưa rev8 vào StateFlow.

### Tìm writer cuối cùng

- Đặt breakpoint ở **mọi điểm ghi** `_ui.value` và `_ui.update()`.
- Khi title “nhảy về cũ”, kiểm **Call Stack** của writer vừa chạy.
- Theo dõi revision và source `ROOM_FLOW` / `SAVE_COMPLETION`.
- Xem `oldUi` được capture lúc nào.
- Kiểm coroutine thuộc **đúng account/session** không.
- Chứng minh bằng test response save đến sau DAO emission.

Sửa tối thiểu: chỉ cập nhật phần operation mà coroutine save **sở hữu**, không thay cả note snapshot.

```kotlin
_ui.update { current ->
    current.copy(isSaving = false)
}
```

Đây là mẫu khi `_ui` có type phù hợp với `copy(isSaving=...)`; thực tế phải kiểm session generation trước khi update. Giải pháp tốt hơn là tách `NoteSnapshot` và `SaveOperationState` thành hai nguồn rồi **combine**.

## 19. Combine Room snapshot và trạng thái thao tác

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

data class SaveOperationState(
    val isSaving: Boolean,
    val errorCode: String?
)

data class CombinedNoteUi(
    val note: NoteSnapshot?,
    val operation: SaveOperationState
)

fun combinedNoteState(
    notes: Flow<NoteSnapshot?>,
    saves: Flow<SaveOperationState>
): Flow<CombinedNoteUi> =
    combine(notes, saves) { note, save ->
        CombinedNoteUi(note, save)
    }
```

- Room quyết định saved title, revision và sync state.
- Operation Flow quyết định loading/error của **lần save hiện tại**.
- Draft chưa lưu cần state riêng.
- Không cho callback save thay lại title từ snapshot cũ.

**Giới hạn:** `combine()` không tự tạo transaction nguyên tử giữa hai nguồn độc lập. Nếu cần note + outbox thống nhất tuyệt đối, thiết kế transaction/projection Room tương ứng.

## 20. Coroutine Debugger: Step Over không đồng nghĩa đã hoàn thành

Một suspend function có thể tiếp tục ở thread khác:

```kotlin
viewModelScope.launch {
    val before = repository.loadNote("A", "N01")
    val remoteNote = remote.refresh("N01") // suspend
    repository.mergeIfNewer(before, remoteNote)
}
```

Tại breakpoint ở `remote.refresh()`:

- Main thread có thể suspend, trong khi I/O chạy ở dispatcher/OkHttp threads khác.
- Coroutine tiếp tục sau khi response đến; **thứ tự hoàn tất** không bị ràng buộc bởi thứ tự `launch`.
- Step Over có thể đi qua generated frames hoặc quay lại sau suspension với call stack khác.
- Breakpoint trên một thread có thể để thread khác tiếp tục thay Room/Flow.

Android Studio có thể hiển thị **Coroutine Debugger** tùy version/cấu hình: active/suspended coroutine, job và stack, giúp tìm coroutine cũ sau điều hướng. **Đừng chỉ dùng tên thread để định danh request**; dùng `requestId`, `accountId` và `generation`.

## 21. Breakpoint suspend: All khác Thread

| Chế độ | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| **Suspend: All** | Chụp nhiều thread gần một thời điểm | Đóng băng event loop/locks, có thể gây timeout hoặc deadlock |
| **Suspend: Thread** | Thread khác tiếp tục xử lý | State có thể đổi trong lúc inspect |
| **Logpoint không suspend** | Ghi thứ tự gần thực tế hơn | Có overhead, có thể reorder |
| **Exception breakpoint** | Bắt nơi lỗi xuất hiện | Nhiều exception mong đợi; cần filter |

Ví dụ: thread A đang giữ mutex và bị suspend tại breakpoint, thread B chờ mutex để hoàn tất Repository. Debugger có thể khiến app “treo” dù không có bug trong luồng không debug.

**Khi điều tra race:** tìm writer bằng breakpoint, tái hiện bằng fake gate/MockWebServer, sau sửa chạy test **không attach debugger**. Tăng timeout không giải quyết deadlock do chính breakpoint gây ra.

## 22. Conditional breakpoints và logpoints

Breakpoint tại DAO mapper có thể dừng hàng trăm note. Dùng condition theo locals (nếu có):

```kotlin
// accountId == "A" && noteId == "N01"
```

Hoặc:

```kotlin
// entity?.accountId == "A" && entity?.noteId == "N01"
```

Đó là biểu thức ví dụ; scope/type phải khớp vị trí breakpoint. Kotlin inline/suspend code hoặc tối ưu hóa có thể khiến condition không evaluate được, **không đồng nghĩa code chưa chạy**.

Một logpoint an toàn trong fixture:

```text
event=NOTE_FLOW_EMIT
fixtureAccount=A
fixtureNote=N01
localRevision=8
syncState=PENDING
origin=ROOM
sessionGeneration=21
```

Với dữ liệu người dùng thật, ngay cả IDs cũng có thể nhạy cảm; cần policy redaction/retention. Không in note body, email, auth token hoặc URL có credentials.

## 23. Watches và Evaluate Expression: tránh can thiệp state

Watches giúp đọc:

- `uiState.value`, `note.localRevision`.
- `request.sessionGeneration`, `request.accountId`.
- `job.isActive`/`job.isCancelled`.
- `note.syncState` và giá trị mapper.

**Không phải mọi Evaluate Expression đều không có side effects.** Tránh:

```kotlin
repository.syncNow()             // Gửi network.
dao.deleteAll()                   // Xóa dữ liệu.
mutable.value = staleUi           // Phá bằng chứng.
runBlocking { repository.saveLocal(...) } // Có thể deadlock.
```

Getter có thể chạy SQL hoặc kích lazy initialization. Khi process đang pause ở Main, một lời gọi blocking từ Evaluate có thể làm treo app. Đọc immutable locals trước; chỉ dùng expression thuần, ngắn và có thể lặp.

### Bảng bằng chứng ngắn

| Breakpoint | Account | Note | Revision | UI title đúng? |
| --- | --- | --- | --- | --- |
| B5 Room commit | A | N01 | 8 | Chưa cần |
| B6 Flow map | A | N01 | 8 | Dữ liệu đúng |
| B7 StateFlow | A | N01 | 8 | State đúng |
| B8 nhớ `remember` | A | N01 | 7 | **Không** |

Từ bảng này, sửa Compose state có cơ sở hơn sửa ngẫu nhiên Room.

## 24. Response server cũ ghi đè local edit mới

Một bug ở Repository tạo triệu chứng tương tự:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant Repo as Repository
    participant DB as Room
    participant API as Backend

    Repo->>API: GET N01 khi local rev7
    U->>Repo: Sửa title và Lưu
    Repo->>DB: Transaction rev8 PENDING
    DB-->>U: UI title mới
    API-->>Repo: Response cũ rev7
    Repo->>DB: SAI: upsert rev7 không kiểm dirty
    DB-->>U: UI trở lại title cũ
```

Đặt breakpoint trước GET, khi local save rev8, khi response rev7 đến và trước `dao.upsert(remote)`. Nếu mã ghi remote snapshot không kiểm **pending local edit/base server revision/conflict**, có nguy cơ hạ dữ liệu.

**Đừng so `remoteRevision > localRevision` một cách máy móc**: local revision và server revision có thể thuộc hai không gian số khác nhau. Dùng base server revision, dirty/outbox state, request generation và conflict policy phù hợp. Khi local N01 đang PENDING, một response fetch cũ không được xóa thay đổi mới của người dùng.


## 25. WorkManager: không xem HTTP 200 là quyền sửa trạng thái SYNCED

Một phần khác của N01 là command C42 trong outbox. Khi có mạng, WorkManager được lên lịch xử lý. Các biến cố không đồng bộ:

```text
Room note A/N01 rev8 PENDING
Room outbox C42 PENDING
WorkManager nhận C42 -> SENDING
HTTP PATCH note N01 / base server revision 7
Backend trả ACK hợp lệ (có commandId/revision)
Repository ghi ACK trong Room transaction
Room Flow emit syncState SYNCED
Compose hiển thị "Đã đồng bộ"
```

### Điểm breakpoint trong SyncWorker

- `doWork()` bắt đầu với WorkRequest/input nào?
- Command owner có đúng `A` không? Command ID có đúng C42?
- User A còn đăng nhập hay worker bị park do `AUTH_REQUIRED`?
- HTTP request có dùng token **của đúng chủ sở hữu** không?
- Backend ACK trả command ID và revision phù hợp không?
- Room transaction ACK đã commit hay throw/cancel?
- Worker trả `Result.success()` sau khi thực sự xử lý command hay chỉ “không có tác vụ khả thi”?

**Chỉ `WorkInfo.State.SUCCEEDED` không đủ chứng minh N01 đã SYNCED**: Worker có thể kết thúc bình thường nhưng để command chờ login/quyền/điều kiện. Trạng thái UI cần dựa vào **DB/outbox và ACK đã kiểm**, không dựa vào một Boolean `workerFinished`.

### Một snippet chẩn đoán Worker

```kotlin
data class SyncDiagnostic(
    val commandId: String,
    val ownerAccountId: String,
    val noteId: String,
    val attempt: Int,
    val outcome: SyncOutcome
)

enum class SyncOutcome {
    ACK_VERIFIED,
    RETRY_NETWORK,
    AUTH_REQUIRED,
    REVISION_CONFLICT,
    NO_ELIGIBLE_COMMAND
}
```

Đây là **domain diagnostic** để ghi event code an toàn trong fixture; không nhét raw note body, bearer token hoặc server response vào `Logcat`.

### Kiểm lời gọi ACK update

Một bug phổ biến:

```kotlin
// SAI: network request đã trả 200 thì lập tức báo UI SYNCED,
// bất kể Room ACK transaction còn pending hoặc dữ liệu mismatch.
_ui.value = _ui.value.copy(syncState = NoteSyncState.SYNCED)
repository.applyAcknowledgementAsync(...)
```

Sửa: để Repository verify và commit ACK, sau đó **Room Flow** phản ánh `SYNCED`. Nếu UI muốn hiển thị feedback trước đó, đặt một state operation riêng như `serverResponseReceived`, không dùng cùng `syncState` bền.

## 26. Account A → B: kết quả đến muộn không được nhập nhằng

Giả sử A lưu N01, sau đó A logout/B login trên cùng thiết bị; một coroutine/HTTP callback của A đến sau. Tình huống này là lỗi **nhất quán giữa session và Repository**, đôi khi nhìn giống lỗi Compose giữ cache.

### Session snapshot gắn generation

```kotlin
data class SessionSnapshot(
    val accountId: String,
    val generation: Long
)

data class NoteOperationContext(
    val session: SessionSnapshot,
    val noteId: String,
    val requestId: Long
)

fun isOperationCurrent(
    request: NoteOperationContext,
    active: SessionSnapshot?,
    visibleNoteId: String?
): Boolean =
    request.session == active &&
        request.noteId == visibleNoteId
```

### Điểm cần kiểm trong debugger

1. Trước `launch`: lưu `SessionSnapshot(A, generation=21)`.
2. Sau logout/login B: `SessionSnapshot(B, generation=22)`.
3. Response A đến muộn: locals vẫn mang A/generation 21 hay đã bị thay bằng mutable `currentAccount` B?
4. Trước commit state/UI: code có kiểm `isOperationCurrent()` không?
5. Repository có ghi vào bảng account A đúng owner, hay dùng account hiện hành B từ singleton?
6. Room Flow của màn B có lắng nghe `observeNote(B,N01)` hay vẫn collector của A?
7. WorkManager C42 có dùng access token A/park command theo policy, **không dùng token B**?

### Không chỉ giấu UI sai

Nếu backend trả note của A khi B gọi API hoặc Room DAO trả A do query thiếu account scope, ẩn nội dung ở Composable không phải bảo vệ đủ. Cần sửa **backend authorization và local account namespace**, ngoài state guard ở UI.

**Tình huống đặc biệt:** A có thể đăng nhập lại ngay; accountId vẫn “A” nhưng generation khác. So accountId thôi chưa đủ để quyết định một response cũ thuộc phiên hiện tại.

## 27. Lifecycle, navigation và các ViewModel cùng tồn tại

Một màn đôi khi không thiếu Flow, mà đang collect **khác ViewModel instance** với instance vừa xử lý save.

Dấu hiệu:

- Breakpoint trong `NoteEditorViewModel.save()` trúng, nhưng màn detail đang dùng `NoteDetailViewModel` khác chưa được cập nhật.
- Navigation sang màn khác rồi back làm title đúng trở lại.
- Xoay màn hoặc process recreation khiến dữ liệu đúng dù UI trước đó stale.
- `SavedStateHandle` trả một `noteId` cũ vì back stack entry khác.
- Hai Nav destinations tạo nhiều ViewModel có keys/scopes khác nhau.

### Quy trình tìm scope

1. Từ Compose Route, xem `viewModel` được tạo bằng `viewModel()`, `hiltViewModel()` hay inject thủ công.
2. Kiểm **ViewModelStoreOwner** tương ứng Activity, NavBackStackEntry hoặc flow-level nav graph.
3. Dùng debugger so sánh instance identity **tại save** và **tại render** (chỉ với fixture; tránh dùng hash tùy tiện làm logic nghiệp vụ).
4. Xác nhận người dùng chuyển Note A/N01 sang B/N01 có tái dùng saved UI state ngoài ý định không.
5. Kiểm `collectAsStateWithLifecycle()` với lifecycle owner của màn đang active.
6. Đọc Room khi quay lại màn để biết nguồn canonical có đúng không.

**Đừng ép scope ViewModel thành Activity singleton để “giữ dữ liệu”.** Điều này có thể khiến state của A tồn tại xuyên logout và làm tăng rủi ro lộ dữ liệu.

## 28. Flow operator và dispatcher làm dữ liệu tới chậm hoặc biến mất

Những operator như `map`, `distinctUntilChanged`, `flatMapLatest`, `combine`, `stateIn` và `flowOn` có hành vi khác nhau.

| Operator | Có thể gây hiểu nhầm gì khi debug? | Điều cần kiểm |
| --- | --- | --- |
| `map` | Mapper bỏ/mapping sai field | Snapshot trước/sau map |
| `distinctUntilChanged` | Giá trị equals giống nên không emit | Equality model có phản ánh revision/state? |
| `flatMapLatest` | Query/note đổi làm hủy Flow trước | Key account/note có chính xác? |
| `combine` | Các nguồn phát ở nhịp khác nhau | Field nào thuộc source nào? |
| `stateIn` | Producer hoạt động theo SharingStarted | Có subscriber, initial value, replay? |
| `flowOn` | Upstream chuyển dispatcher | Thread nào chạy mapper/DAO? |
| `catch` | Có thể chuyển exception thành fallback cũ | Có nuốt cancellation/giấu nguyên nhân? |
| `debounce` | UI nhận sự kiện sau khoảng chờ | Có dùng đúng cho input hay nhầm cho DB change? |

### Một pipeline theo account/note

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map

data class ActiveNoteKey(
    val accountId: String,
    val noteId: String
)

fun observeActiveNote(
    activeKey: Flow<ActiveNoteKey?>,
    repository: NoteRepository
): Flow<NoteSnapshot?> =
    activeKey.flatMapLatest { key ->
        if (key == null) {
            kotlinx.coroutines.flow.flowOf(null)
        } else {
            repository.observeNote(
                key.accountId,
                key.noteId
            )
        }
    }
```

Hàm dùng `flatMapLatest` để **chuyển collection** khi khóa account/note đổi; import đúng `flowOf` ở production. Nhưng nếu một callback khác chạy ngoài collection và vẫn ghi Room/state, `flatMapLatest` không tự rollback side effect đã xảy ra. Vì vậy guard ở Repository/commit vẫn cần thiết.

### Đừng catch CancellationException như Network Error

```kotlin
// Sai nếu catch cả cancellation rồi emit UI Error.
try {
    repository.observeNote(...).collect { ... }
} catch (error: Exception) {
    uiState.value = Error
}
```

Đúng là giữ semantics cancellation:

```kotlin
catch (cancel: CancellationException) {
    throw cancel
} catch (error: Exception) {
    // Map error hợp lệ sang UI state.
}
```

Một coroutine bị hủy khi rời màn **không** có nghĩa Repository gặp lỗi mạng; nếu bị map sai, UI có thể chuyển Error/Loading sai sau navigation.

## 29. Quy trình dùng Debugger theo giả thuyết, không theo cảm giác

### Tình huống 1: UI title cũ, Room đúng

1. Tái hiện A/N01 offline, save revision 8.
2. Dùng Database Inspector/DAO read-back kiểm Room rev8 và C42 PENDING.
3. Breakpoint B6 ở mapper để xác nhận Flow emission rev8.
4. B7 ở nơi tạo `NoteDetailUi`: có title mới?
5. B8 ở Composable: biến đang render có đến từ `ui.title` hay `remember { ... }`?
6. Nếu source ở B7 mới, B8 cũ → sửa Compose state.
7. Nếu B6 mới nhưng B7 cũ → sửa mapping/multiple writers/lifecycle.
8. Viết test hồi quy hiển thị title mới sau khi fake/Room emit.

### Tình huống 2: UI title mới rồi trở lại cũ

1. Trên timeline ghi đúng mốc UI từng hiển thị revision 8.
2. Đặt breakpoint ở **mọi write vào Room** liên quan N01, không chỉ ViewModel.
3. Gắn request ID/base revision vào fetch remote.
4. Dùng fake backend giữ response rev7 đến sau local commit rev8.
5. Xem code merge có chặn stale response khi local pending không.
6. Sửa guard/transaction và test request đảo thứ tự.

### Tình huống 3: badge Synced sai, title đúng

1. Kiểm outbox C42 còn PENDING/SENDING/ACKED.
2. Kiểm trạng thái Room note từ DAO.
3. Kiểm mapper từ Room `syncState` sang UI badge.
4. Đặt breakpoint trước ACK update trong WorkManager/Repository.
5. Xác minh đã có **backend ACK thực và hợp lệ**, không chỉ HTTP 200.
6. Không để save-completion coroutine tự gán SYNCED.

### Tình huống 4: chỉ lỗi khi A logout/B login

1. Gắn session generation và accountId tại event.
2. Bắt response thuộc A đến sau khi B active.
3. Kiểm nơi callback được phép cập nhật StateFlow/Room.
4. Kiểm NavGraph/rememberSaveable/Room query theo account.
5. Chặn dữ liệu A ở boundary session; backend vẫn phải authz.
6. Test B không thấy title/body/metadata A.

**Mẫu số chung:** tìm điểm đầu tiên xảy ra bất đồng giữa hai layer, rồi sửa đúng điểm đó.

## 30. Tạo test hồi quy: giữ Repository chưa hoàn tất để quan sát UI

Debugger giúp định vị lỗi; **kiểm thử xác định** giúp bảo đảm lỗi không quay lại. Ví dụ fake Repository trả snapshot với thời điểm do test quyết định:

```kotlin
import kotlinx.coroutines.CompletableDeferred

class ControlledNoteGateway {
    val requestStarted = CompletableDeferred<Unit>()
    private val gate = CompletableDeferred<NoteSnapshot>()

    suspend fun load(): NoteSnapshot {
        requestStarted.complete(Unit)
        return gate.await()
    }

    fun completeWith(snapshot: NoteSnapshot) {
        check(gate.complete(snapshot))
    }
}
```

Một test coroutine:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SnapshotPresentationTest {
    @Test
    fun lateResponseMustNotOverrideNewRevision() = runTest {
        val gateway = ControlledNoteGateway()
        var visibleRevision = 8L
        var localPending = true

        backgroundScope.launch {
            val remote = gateway.load()

            // Ví dụ policy: remote không được ghi đè
            // khi còn local edit PENDING.
            if (!localPending && remote.localRevision >= visibleRevision) {
                visibleRevision = remote.localRevision
            }
        }
        runCurrent()

        assertEquals(8L, visibleRevision)
        gateway.completeWith(
            NoteSnapshot(
                accountId = "A",
                noteId = "N01",
                title = "Lịch làm việc",
                localRevision = 7L,
                syncState = NoteSyncState.SYNCED
            )
        )
        runCurrent()

        assertEquals(8L, visibleRevision)
    }
}
```

**Giới hạn:** test trên là minh họa về policy ở tầng domain sử dụng một fake; nó **chưa chứng minh** Room transaction hoặc UI Compose thực chạy đúng. Ngoài ra trong sản phẩm thật, `localRevision` và `serverRevision` có thể là hai hệ số khác nhau, nên không so trực tiếp; cần một chính sách merge có base server revision.

### Tại sao test này tốt hơn Thread.sleep?

`CompletableDeferred` giữ response cũ cho tới khi test release. `runCurrent()` cho các coroutine trên TestScheduler chạy tới mốc cần kiểm, không đợi thời gian ngẫu nhiên. Dùng cách tương tự để test response A đến sau khi B đăng nhập và WorkManager/Room nhận ACK trễ.

## 31. Compose UI test chứng minh state mới được render

Để xác nhận sửa lỗi `remember` trong UI, cung cấp một `MutableState` cho Composable và cập nhật bằng test:

```kotlin
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class NoteHeaderComposeTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun titleUpdatesWhenRepositoryStateChanges() {
        val initial = NoteDetailUi(
            accountId = "A",
            noteId = "N01",
            title = "Lịch làm việc",
            localRevision = 7L,
            syncState = NoteSyncState.SYNCED
        )

        val state = mutableStateOf(initial)

        rule.setContent {
            NoteHeader(state.value)
        }

        rule.onNodeWithText("Lịch làm việc")
            .assertIsDisplayed()

        rule.runOnIdle {
            state.value = initial.copy(
                title = "Lịch làm việc mới",
                localRevision = 8L,
                syncState = NoteSyncState.PENDING
            )
        }

        rule.onNodeWithText("Lịch làm việc mới")
            .assertIsDisplayed()
    }
}
```

Nếu thay `NoteHeader` bằng `BrokenNoteHeader` dùng `remember { ui.title }`, assertion cuối dự kiến **thất bại**. Đây là bài test red/green giúp xác nhận nguyên nhân của UI stale.

**Không cần `Thread.sleep()`**: Compose Test Rule đồng bộ với composition theo semantics. Test này **không** chứng minh Room hoặc WorkManager hoạt động; nó chỉ kiểm đường state → Compose.

## 32. Chẩn đoán hiệu năng và “bẫy” của debugger

Một màn phản hồi chậm không phải lúc nào là dữ liệu sai. Debugger có thể làm mọi thứ chậm hơn.

### Những cách đo phù hợp

- **Logpoint có chọn lọc** để ghi event/revision/source mà không suspend process.
- **System Trace / Perfetto** để hiểu main thread, binder, I/O và lịch coroutine khi cần.
- **Compose Layout Inspector/Recomposition counters** để xem composition và các vùng recompose bất thường theo khả năng phiên bản IDE.
- **CPU Profiler** cho công việc nặng chiếm Main thread.
- **Room query profiling/inspector** khi nghi DAO/query chậm, nhưng không chỉnh DB fixture giữa chừng.
- **Network Inspector** khi nghi request gửi sai/response đến trễ; bảo vệ dữ liệu nhạy cảm trong traffic dump.

### Các dấu hiệu quan trọng

| Dấu hiệu | Giải thích khả dĩ | Việc nên kiểm |
| --- | --- | --- |
| `MutableStateFlow.value` đúng nhưng UI không recompose | UI không đọc state hoặc remember stale | Collector/key |
| UI recompose nhiều lần nhưng title vẫn cũ | State đưa vào UI đã cũ | Mapper/multiple writers |
| Main thread block hơn một frame | DB/network đang chạy sai dispatcher hoặc tính toán nặng | Main thread trace |
| Flow emit rev8 rồi rev7 | Race/remote merge hoặc producer ghi lùi | Writer timeline |
| UI chậm nhưng cuối cùng đúng | Scheduling/IO/backpressure | Trace thay vì sửa state vội |
| Lỗi chỉ khi debugger attach | Timing/suspend threads thay đổi | Test gate + non-debug run |

### Không lạm dụng in log mọi frame

Thêm `Log.d()` ở mọi composition có thể tạo hàng nghìn dòng và làm sai timing. Ghi **sự kiện dữ liệu thay đổi** thay vì mọi frame; dùng debug-only instrumentation, không commit raw note data.


## 33. Ca điều tra hoàn chỉnh: xác định nơi state bị lệch

Đây là một **mẫu nhật ký chẩn đoán giả lập**, không phải kết quả chạy debugger trên dự án thật. Nó minh họa cách đưa ra kết luận dựa trên bằng chứng.

### Hiện tượng

A mở N01 và lưu title “Lịch làm việc mới” khi offline. Room note rev8/PENDING, outbox C42=PENDING; Compose vẫn hiển thị “Lịch làm việc”, badge SYNCED.

### Bước 1 — khẳng định local save đã thực sự thành công

Ở B5, debugger cho biết `withTransaction` trả thành công. Database Inspector (trong fixture riêng) xác nhận:

```text
notes:
  accountId=A, noteId=N01
  title="Lịch làm việc mới"
  localRevision=8, syncState=PENDING

outbox:
  commandId=C42, accountId=A, noteId=N01
  state=PENDING
```

**Loại bỏ giả thuyết:** transaction chưa commit. Nhưng chưa loại bỏ nguyên nhân UI.

### Bước 2 — kiểm Flow và mapper

B6 dừng tại `observeSnapshot().map`:

```text
entity.title="Lịch làm việc mới"
entity.localRevision=8
entity.syncState=PENDING
mapped.title="Lịch làm việc mới"
mapped.localRevision=8
mapped.syncState=PENDING
```

**Loại bỏ giả thuyết:** DAO trả row cũ hoặc mapper làm mất title/revision. Tiếp tục B7.

### Bước 3 — kiểm StateFlow

B7:

```text
before NoteDetailUi:
  title="Lịch làm việc"
  revision=7, sync=SYNCED

after update:
  title="Lịch làm việc mới"
  revision=8, sync=PENDING
```

Collector nhận đúng state mới. Tuy nhiên sau đó có một lần gán cũ khác không? **Cần kiểm toàn bộ writer** hoặc quan sát giá trị B7 ở mốc render.

Giả sử kiểm xác nhận state mới **vẫn còn** tại lúc B8; sự lệch nằm ở UI.

### Bước 4 — đặt breakpoint ở Composable con

B8:

```text
ui.title="Lịch làm việc mới"
ui.localRevision=8
ui.syncState=PENDING

local rememberedTitle="Lịch làm việc"
local rememberedSync=SYNCED
```

Code đang dùng:

```kotlin
@Composable
fun BrokenNoteSummary(ui: NoteDetailUi) {
    val title = remember { ui.title }
    val sync = remember { ui.syncState }

    Text(title)
    Text(sync.name)
}
```

**Nguyên nhân gốc:** `remember` copy hai field **chỉ một lần**. Room/Flow/StateFlow đều đúng, nhưng UI render từ local cache không cập nhật.

### Bước 5 — sửa tối thiểu ở đúng tầng

```kotlin
@Composable
fun NoteSummary(ui: NoteDetailUi) {
    Text(ui.title)
    Text(
        when (ui.syncState) {
            NoteSyncState.PENDING -> "Chờ đồng bộ"
            NoteSyncState.SENDING -> "Đang đồng bộ"
            NoteSyncState.SYNCED -> "Đã đồng bộ"
            NoteSyncState.CONFLICT -> "Xung đột dữ liệu"
            NoteSyncState.AUTH_REQUIRED -> "Cần đăng nhập lại"
        }
    )
}
```

Không cần thay DAO/SQL, bỏ Room, dùng `Thread.sleep()` hay kích thủ công `recreate()` Activity.

### Bước 6 — hồi quy bằng Compose test và data test

- Compose test thay `NoteDetailUi` rev7 thành rev8 rồi assert Text/title/badge đúng.
- Repository test commit note + outbox cùng transaction.
- Unit test mapper bảo toàn `title/revision/syncState`.
- Test offline: sau local save UI là **PENDING**, không phải SYNCED.
- Test account switch A → B: cả `remember`/StateFlow được scope đúng, không hiện ghi chú A.

### Phân tích biến thể của cùng hiện tượng

Nếu B8 nhận `ui.title` rev7 dù B7 từng phát rev8, **đừng vội sửa remember**. Điều tra writer đến sau (mục 18), response remote ghi lùi (mục 24), lifecycle/instance (mục 27) và state equality (mục 14). Cùng một triệu chứng bên ngoài có thể có nhiều nguyên nhân khác nhau.

## 34. Bài thực hành: xác định điểm bất nhất đầu tiên

### Dữ kiện nền

Ứng dụng sổ tay Android có:

| Thành phần | Giá trị |
| --- | --- |
| User | **A** đang đăng nhập |
| Note | **N01** |
| Title cũ | “Lịch làm việc” |
| Title mới | “Lịch làm việc mới” |
| Local revision trước save | `7` |
| Local revision sau save | `8` |
| Trạng thái trước save | `SYNCED` |
| Trạng thái sau local save | `PENDING` |
| Outbox command | `C42` ở `PENDING` |
| Mạng | **Offline**, chưa có backend ACK |
| ViewModel | `StateFlow` |
| Database | Room, query theo accountId/noteId |
| UI | Jetpack Compose, `collectAsStateWithLifecycle()` |
| Worker | WorkManager chỉ sync khi điều kiện cho phép |
| Account B | Khác A, không có quyền đọc/sửa N01 |

**12 tình huống A–L là độc lập.** Mỗi tình huống bắt đầu lại từ dữ kiện nền, chỉ áp thay đổi riêng của câu đó. Không cộng dồn các response, account switch, ACK, crash hay sửa code giữa các câu.

### Câu A — không biết lỗi bắt đầu từ đâu

Sau local save, UI vẫn title cũ. Bạn có một breakpoint ở Composable và thấy title cũ. Có đủ căn cứ nói Room không commit không? Nên kiểm những mốc nào tiếp theo?

### Câu B — Flow mới, UI cũ

B5 Room rev8/PENDING, B6 DAO emit rev8/PENDING, B7 StateFlow rev8/PENDING. B8 `ui.title` mới nhưng `rememberedTitle` cũ. Lỗi ở lớp nào và sửa thế nào?

### Câu C — mutable list trong StateFlow

Một `MutableList` nằm trong `data class`; code gọi `list.add()` rồi gán lại đúng instance state cũ cho `MutableStateFlow.value`. Vì sao Compose có thể không được thông báo? Sửa ra sao?

### Câu D — hai producer cùng ghi UI

Room collector phát revision 8. Sau đó `saveLocal()` hoàn tất và coroutine save gán `_ui.value = oldUi.copy(isSaving=false)` với `oldUi.revision=7`. Debugger nên đặt ở đâu? Lỗi là gì?

### Câu E — backend response cũ

Một GET N01 khởi động khi rev7; A local save rev8/PENDING; GET trả rev7 muộn và Repository upsert vào Room. Chỉ kiểm “response cuối cùng thắng” có đúng không? Cần những guard nào?

### Câu F — sai badge

Room N01 rev8 và outbox C42=PENDING, nhưng UI hiển thị SYNCED do worker trả `Result.success()`. `SUCCEEDED` có đủ chứng minh đã ACK chưa?

### Câu G — coroutine cancellation

A rời màn khi coroutine đang fetch. Nó bị hủy và ném `CancellationException`, nhưng ViewModel hiển thị Error. Điều cần sửa là gì?

### Câu H — debugger dừng tất cả thread

Breakpoint `Suspend: All` ở Main khiến HTTP request timeout và worker không tiếp tục. Có thể kết luận app bị deadlock trong điều kiện không debug không? Cách tái hiện khác là gì?

### Câu I — cùng note ID nhưng khác account

A logout, B login, cả hai có một note `N01` riêng. Response của A đến sau và UI của B bị thay title A. Cần kiểm các trường/ranh giới nào?

### Câu J — lifecycle không active

`StateFlow` đã có rev8, nhưng màn đang ở back stack không STARTED nên `collectAsStateWithLifecycle()` chưa collect mới. Có phải mất dữ liệu Room không? Khi màn quay foreground nên xảy ra điều gì?

### Câu K — Evaluate Expression

Một developer dùng Evaluate Expression để gọi `repository.syncNow()` khi đang pause ở B8, rồi thấy UI đúng và kết luận “debugger đã chữa lỗi”. Cách này có đáng tin không? Vì sao?

### Câu L — cần test hồi quy

Bạn sửa lỗi `remember`. Cần ít nhất những test nào để chứng minh UI đã render rev8, local save bảo toàn C42, ACK không bị gán sớm và dữ liệu A/B không bị trộn?

## 35. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **Chưa đủ.** Kiểm B5 sau transaction, B6 DAO Flow, B7 StateFlow, B8 UI; tìm **điểm đầu tiên** giá trị diverge. |
| **B** | Lỗi **Compose remember thiếu key/giữ bản sao cũ**. Render trực tiếp `ui.title` và `ui.syncState`; chỉ `remember(input)` khi có phép tính thật cần cache. |
| **C** | Gán lại cùng instance có thể bị `StateFlow` equality conflation, không phát emission mới. Dùng immutable `List` và `state.update { copy(list = list + item) }`. |
| **D** | Đặt breakpoint mọi writer `_ui.value/update` và xem call stack. Coroutine save ghi **snapshot cũ** đè StateFlow mới; chỉ update field của save hoặc combine nguồn. |
| **E** | **Sai.** Trả muộn không đồng nghĩa mới hơn. Kiểm local dirty/outbox, base server revision, request/session generation và merge conflict policy; không overwrite rev8 PENDING. |
| **F** | **Không.** WorkInfo SUCCEEDED có thể chỉ là job kết thúc/park; SYNCED phải dựa vào **backend ACK hợp lệ và Room commit**. |
| **G** | Re-throw `CancellationException`; hủy do lifecycle không phải Network Error. Cần state chuyển hợp lý và không commit callback stale. |
| **H** | **Không thể kết luận.** Debugger đã thay scheduling/timeout. Dùng logpoints, fake gate, MockWebServer/TestDispatcher và test không attach debugger. |
| **I** | Kiểm accountId, session generation, noteId, repository/cache namespace, DAO query và backend authorization; kết quả A không được commit vào UI B. |
| **J** | **Không nhất thiết là lỗi.** Lifecycle-aware collection tạm dừng khi inactive. Khi quay active, StateFlow/producer phải cung cấp snapshot hiện hành đúng account/note. |
| **K** | **Không đáng tin.** Evaluate đã **tạo side effect** và thay state đang điều tra, thậm chí có thể gây deadlock; chỉ quan sát dữ liệu/biểu thức thuần. |
| **L** | Compose state rev7→rev8/badge PENDING; Room transaction note+C42; test HTTP ACK bị giữ không được báo SYNCED; test A→B callback cũ không lộ/ghi đè. |

### Bài tập lập trình mở rộng

1. Tạo fixture N01 rev7/SYNCED và thao tác local save rev8/PENDING.
2. Đặt các breakpoint B1–B8, ghi bảng revision/title/sync ở từng tầng.
3. Cố ý đưa `remember { ui.title }` vào Composable để tái hiện lỗi; sửa thành đọc trực tiếp.
4. Viết một test Compose red/green cho rev7→rev8.
5. Tạo hai coroutine ghi `_uiState` theo thứ tự đảo, xem writer nào ghi cuối.
6. Dùng `CompletableDeferred` giữ remote response rev7 đến sau save rev8.
7. Test Room transaction bảo đảm note update và outbox C42 là một commit.
8. Test worker ACK chưa tới thì UI vẫn PENDING, dù HTTP request đã gửi.
9. Test chuyển A→B với cùng noteId N01 và session generation khác.
10. Test cancellation không hiển thị lỗi giả.
11. Thử breakpoint Suspend: Thread/All rồi chạy test không debugger để so sánh.
12. Tạo bảng quyết định “Layer mismatch → breakpoint tiếp theo” cho dự án của bạn.

**Tiêu chí đạt:** người học nêu được **bằng chứng ở từng layer**, tìm được điểm sai đầu tiên, sửa đúng tầng và chứng minh bằng test thay vì chỉ làm UI trông đúng tạm thời.

## 36. Các lỗi chẩn đoán phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đọc UI cũ và kết luận Room hỏng | Sửa nhầm DAO/schema | Kiểm từ B5 → B8 theo thứ tự |
| Chỉ đặt breakpoint ở Compose | Không biết Repository đã commit chưa | Đặt thêm breakpoint ở transaction/Flow |
| Tin state ở trước một suspend là state sau suspend | Kết luận sai mốc | Theo mốc completion và revision |
| Mutate object rồi gán same StateFlow instance | Có thể không emit | Immutable copy/update |
| `remember { ui.title }` cho canonical data | UI stale | Đọc trực tiếp ui.title |
| Dùng `rememberSaveable` cho saved state không có policy | State cũ sống qua recreation | Scope theo note/account hoặc lấy từ Repository |
| Dùng `remember(noteId)` nhưng quên account | Hiện dữ liệu A trong B | Scope theo session/account và note |
| Tạo collector mỗi lần recomposition | Nhiều writers/race/leak | Lifecycle-aware collection và scope |
| Hai coroutine gán cả `_ui` | Snapshot cũ ghi đè mới | Tách nguồn, update field, combine |
| `collectAsStateWithLifecycle` ngừng lúc inactive | Tưởng Flow mất data | Kiểm lifecycle và producer state |
| Thấy debugger thread Main rồi cho rằng network chạy trên Main | Hiểu sai suspension | Inspect coroutine/dispatcher và stack |
| Suspend All trong khi giữ lock | Test/ứng dụng có thể treo | Chọn debug strategy, test không attach |
| Debug bằng Evaluate gọi mutating API | Làm mất bằng chứng | Chỉ evaluate biểu thức thuần |
| Gán `Synced` khi WorkManager SUCCEEDED | Báo đồng bộ sai | Đợi ACK hợp lệ cập nhật Room |
| Coi HTTP 200 là ACK của đúng command | Nhầm revision/account | Verify command ID/base revision/authz |
| Ghi remote rev7 đè rev8 local PENDING | Mất edit offline | Guard dirty/outbox và merge policy |
| So localRevision với serverRevision khác hệ | Loại/ghi data sai | Base server revision + policy rõ |
| Dùng `Thread.sleep` để “chữa race” | Flaky, chậm | Fake gate, TestScheduler, deterministic tests |
| Chỉ test một tài khoản | Không phát hiện leak A/B | Test session generation/owner |
| Chỉ kiểm log không kiểm DB | Không biết transaction rollback | DAO/Database Inspector/test |
| Log raw note body và token | Lộ dữ liệu | Safe diagnostic event code |
| Không kiểm build variant/source tương ứng | Breakpoint không trúng | Debug APK/process đúng |
| Luôn đặt tất cả breakpoints Suspend All | Thay timing và gây deadlock | Conditional/logpoints có chọn lọc |
| Test Compose đúng rồi kết luận backend đúng | Overclaim coverage | Tách UI/DAO/sync integration tests |

### Khi không thể tái hiện dưới debugger

Lỗi có thể biến mất khi attach debugger do race được làm chậm. Khi đó:

- Ghi các event nhỏ `requestId`/`revision`/`source` thay vì raw data.
- Dùng test-controlled gate để buộc response đến sai thứ tự.
- Chạy test nhiều lần **không attach debugger**, với fake dependency xác định.
- Thêm assertion tại boundary Repository/database để phát hiện state sai ngay gần nguồn.
- Nếu vẫn chỉ xuất hiện trên thiết bị cụ thể, dùng logs được bảo vệ, traces và phiên bản OS/SDK, không “giải pháp” bằng delay tùy tiện.

## 37. Checklist nghiệm thu kỹ thuật

- [ ] Chỉ dùng fixture giả A/N01, không ghi thông tin nhạy cảm vào log.
- [ ] Ghi đủ hiện tượng: bước tái hiện, build variant, thiết bị, mạng.
- [ ] Phân biệt draftTitle với savedTitle và note local với server copy.
- [ ] Xác định kỳ vọng local save rev8/PENDING, C42=PENDING khi offline.
- [ ] Đặt breakpoint event handler nhận đúng note/account/title.
- [ ] Xác minh ViewModel đã nhận đúng draft và session generation.
- [ ] Xác minh Repository gọi Room transaction đúng account/note.
- [ ] Xác minh note và outbox cùng commit/rollback.
- [ ] Không suy diễn transaction đã commit chỉ vì coroutine được launch.
- [ ] DAO Flow phát đúng revision/title/sync state.
- [ ] Mapper bảo toàn các field và owner.
- [ ] StateFlow có immutable state và phát giá trị khác khi dữ liệu đổi.
- [ ] Không mutate MutableList/đối tượng rồi gán cùng state instance.
- [ ] Kiểm tất cả writers của UI state nếu có race.
- [ ] Không để coroutine save gán snapshot cũ lên Room Flow mới.
- [ ] Compose Route collect đúng ViewModel instance và lifecycle owner.
- [ ] Không giữ canonical title bằng remember thiếu key.
- [ ] Draft được scope/khôi phục theo note/account, không bị reset sai.
- [ ] Điều hướng/rotation không làm dữ liệu A hiện trong B.
- [ ] Request và callback có owner/session generation hợp lệ.
- [ ] Remote response cũ không ghi đè local dirty edit.
- [ ] Không so remoteRevision và localRevision khi khác hệ số.
- [ ] WorkManager không dùng token B gửi command C42 của A.
- [ ] Badge SYNCED chỉ đến sau ACK đã xác minh và Room commit.
- [ ] Dùng conditional breakpoints/logpoints an toàn khi cần.
- [ ] Hiểu Suspend All/Thread có thể thay scheduling.
- [ ] Evaluate Expression không chạy hàm mutating/SQL write.
- [ ] CancellationException không bị biến thành lỗi nghiệp vụ.
- [ ] Test coroutine dùng fake gate/TestScheduler, không sleep.
- [ ] Test Compose kiểm rev7→rev8 và badge PENDING.
- [ ] Test repository commit note+outbox và rollback khi lỗi.
- [ ] Test response rev7 đến muộn sau local rev8.
- [ ] Test account switch A→B và query theo account.
- [ ] Test worker ACK trễ/không có ACK không báo Synced.
- [ ] Thu thập diagnostic state/revision/request ID có redaction.
- [ ] Chạy lại không attach debugger và xác minh lỗi không quay lại.
- [ ] Không kết luận QA học thuật/build thành công chỉ từ bản thảo STEP 4.

## 38. Ghi nhớ

- **UI, ViewModel, Repository, Room và backend không phải cùng một trạng thái.** Xem từng snapshot và thời điểm hoàn tất.
- **Debugger tốt bắt đầu bằng bất biến**, sau đó tìm **điểm đầu tiên dữ liệu sai** qua B1–B10.
- **Sau local save, N01 rev8/PENDING và C42=PENDING là hợp lệ**, không cần backend ACK để hiển thị title đã lưu.
- **Room Flow rev8 đúng nhưng UI rev7**: kiểm mapper, StateFlow emission, collector lifecycle, Compose `remember` và nhiều writers.
- **Mutate object trong StateFlow** có thể không phát giá trị mới; dùng state bất biến và `update {}`.
- **Compose remember là cache theo key**, không phải cơ chế tự đồng bộ canonical data từ Room.
- **Một coroutine launch không đồng nghĩa đã hoàn tất**, Step Over cũng không tự làm network/Room commit.
- **Debugger có thể làm race khác đi**; dùng fake gate/logpoints và test không attach sau khi sửa.
- **Response server đến muộn không được ghi đè local pending edit**, kể cả khi HTTP thành công.
- **WorkManager SUCCEEDED khác backend ACK**. SYNCED phải đến từ trạng thái đã xác minh và commit.
- **Session generation và account scope** ngăn response A ghi vào UI/Repository B.
- **Sửa đúng tầng, viết test hồi quy**, không khắc phục bằng delay hoặc gọi sync thủ công trong Evaluate Expression.
- **STEP 4 chỉ xác nhận nội dung đã ghi và readback**; QA chuyên môn STEP 6 và test build/thiết bị là công việc riêng.

### Tài liệu tham khảo

- [Android Developers — Debug your app](https://developer.android.com/studio/debug): breakpoint, debug process, variables và Evaluate Expression.
- [Android Developers — Inspect your database with Database Inspector](https://developer.android.com/studio/inspect/database): quan sát dữ liệu Room/SQLite trên thiết bị.
- [Android Developers — Inspect your app's UI with Layout Inspector](https://developer.android.com/studio/debug/layout-inspector): cấu trúc UI, Compose state/recomposition tùy công cụ.
- [Kotlin — Coroutine debugging](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html#debugging-coroutines-and-threads): thread/coroutine context và debug.
- [Android Developers — UI layer architecture](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state và state holder.
- [Android Developers — State production](https://developer.android.com/topic/architecture/ui-layer/state-production): kiến trúc state và nguồn dữ liệu.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): `remember`, `rememberSaveable` và observe state.
- [Android Developers — Lifecycle-aware state collection](https://developer.android.com/reference/kotlin/androidx/lifecycle/compose/package-summary): `collectAsStateWithLifecycle`.
- [Kotlin Coroutines — StateFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-state-flow/): equality conflation và contract.
- [Kotlin Coroutines — combine / flatMapLatest](https://kotlinlang.org/docs/flow.html): phối hợp Flow và hủy upstream.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO, Flow, transaction.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): xử lý nền và WorkInfo.
- [Android Developers — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): TestDispatcher, runTest và virtual time.
- [Android Developers — Testing Compose](https://developer.android.com/develop/ui/compose/testing): UI assertions và semantics.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/): fixture HTTP để chủ động điều khiển response.
- [Android Developers — App performance tracing](https://developer.android.com/topic/performance/tracing): quan sát scheduling/hiệu năng mà không lạm dụng breakpoint.
