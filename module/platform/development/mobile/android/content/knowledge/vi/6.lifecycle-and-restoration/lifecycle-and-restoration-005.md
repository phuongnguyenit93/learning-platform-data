# Chọn nơi giữ dữ liệu theo thời gian cần tồn tại

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **recomposition**, **tái tạo màn hình do thay đổi cấu hình**, **tiến trình bị hệ thống kết thúc** và **mở lại ứng dụng**; giải thích mỗi tình huống ảnh hưởng thế nào đến dữ liệu.
2. Chọn đúng nơi giữ trạng thái bằng **`remember`**, **`rememberSaveable`**, **ViewModel** hoặc **`SavedStateHandle`** theo thời gian trạng thái cần tồn tại.
3. Nhận biết khi nào cần lưu **Room**, **DataStore** hoặc **tệp**, và khi nào **WorkManager** chỉ đảm nhiệm lên lịch công việc.
4. Thiết kế cách lưu bản nháp, bộ lọc, ghi chú đã chỉnh sửa và hàng đợi đồng bộ trong ứng dụng Android dùng **Kotlin, Jetpack Compose, Room và WorkManager**.
5. Kiểm tra khả năng phục hồi dữ liệu bằng các tình huống cụ thể, không nhầm việc xoay màn hình với việc hệ thống kết thúc tiến trình.

## 1. Một dữ liệu cần tồn tại đến khi nào?

Giả sử bạn xây dựng ứng dụng **sổ tay ngoại tuyến**: người dùng xem danh sách ghi chú trong **Jetpack Compose**, chỉnh sửa ghi chú, tìm kiếm, ghim mục quan trọng và đồng bộ khi có mạng. Bạn sẽ gặp nhiều loại dữ liệu khác nhau:

- Mục giao diện đang mở rộng, trạng thái hiệu ứng hoặc thao tác tạm thời.
- Nội dung người dùng vừa gõ vào ô tìm kiếm hoặc form chỉnh sửa.
- Danh sách ghi chú đã được tải, trạng thái tải và lỗi hiện tại.
- Ghi chú người dùng đã lưu, kể cả khi tắt và mở lại ứng dụng.
- Tùy chọn giao diện như chế độ tối.
- Thay đổi chưa đồng bộ cần gửi lên máy chủ sau khi mạng trở lại.

Đặt mọi thứ vào ViewModel sẽ không bảo đảm còn dữ liệu sau khi tiến trình bị kết thúc. Đặt mọi thứ vào Room lại gây thêm I/O, thiết kế lược đồ không cần thiết và lưu các trạng thái giao diện vốn chỉ có ý nghĩa tức thời.

Câu hỏi cốt lõi trước khi chọn API là:

> **Nếu người dùng rời màn hình, xoay máy, hệ thống giải phóng tiến trình hoặc người dùng mở lại ứng dụng ngày mai, giá trị này có bắt buộc còn không?**

Câu trả lời xác định **phạm vi sở hữu**, **thời gian tồn tại** và **cơ chế phục hồi** thích hợp.

### Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Trạng thái giao diện (UI state)** | Giá trị cần để hiển thị màn hình ở thời điểm hiện tại: từ khóa, tab được chọn, dữ liệu đang tải, thông báo lỗi. |
| **Trạng thái phiên màn hình (screen/session state)** | Giá trị gắn với một màn hình hoặc một mục trong navigation back stack; có thể cần giữ khi màn hình bị tái tạo. |
| **Dữ liệu bền vững (durable data)** | Dữ liệu nghiệp vụ hoặc cấu hình người dùng cần tồn tại sau khi ứng dụng/tiến trình kết thúc, thiết bị khởi động lại hay ứng dụng được mở lại. |

Cùng là một chuỗi `String`, nhưng **từ khóa tìm kiếm tạm thời** và **nội dung ghi chú đã lưu** có yêu cầu tồn tại khác nhau, nên nơi lưu cũng khác nhau.

## 2. Các mốc thời gian trong vòng đời Android

```mermaid
flowchart TB
    A["Recomposition của Compose<br/>Hàm UI được gọi lại"] --> B["Activity bị tái tạo<br/>Ví dụ đổi cấu hình"]
    B --> C["Tiến trình app bị hệ thống kết thúc<br/>Sau đó hệ thống tái tạo task"]
    C --> D["Người dùng đóng/mở lại app<br/>Một phiên mới"]
    D --> E["Khởi động lại thiết bị"]
    E --> F["Xóa dữ liệu hoặc gỡ cài đặt"]

    A -.-> G["remember có thể giữ qua A"]
    B -.-> H["ViewModel giữ qua B theo đúng scope"]
    B -.-> I["rememberSaveable và SavedStateHandle<br/>có thể phục hồi B/C khi có saved state"]
    C -.-> J["Room/DataStore/tệp còn dữ liệu đã ghi"]
    D -.-> J
    E -.-> J
```

*Sơ đồ diễn tả các mốc kiểm tra, không có nghĩa tất cả sự kiện bắt buộc xảy ra theo thứ tự.* Đặc biệt, hệ thống không bảo đảm luôn có saved state để phục hồi sau mọi cách đóng ứng dụng. Sự kiện **xóa dữ liệu ứng dụng** và **gỡ cài đặt** có ý nghĩa riêng; dữ liệu cục bộ không được mặc nhiên giữ qua các sự kiện đó.

### 2.1. Recomposition

Compose có thể chạy lại một composable khi trạng thái đầu vào thay đổi. Nếu cùng vị trí trong composition còn được duy trì, `remember` giúp giá trị tồn tại qua những lần chạy lại này. Nhưng nếu composable bị loại khỏi composition rồi được tạo mới, giá trị của `remember` thông thường bị mất.

### 2.2. Thay đổi cấu hình

Xoay màn hình, thay đổi cấu hình ngôn ngữ hoặc một số thay đổi hệ thống có thể khiến Activity bị hủy và tạo lại theo cơ chế Android. **ViewModel** gắn đúng phạm vi có thể tồn tại qua quá trình tái tạo này; `rememberSaveable` và `SavedStateHandle` có thể phục hồi trạng thái nhỏ nhờ cơ chế saved instance state.

Không giả định mọi thay đổi cấu hình đều khiến Activity khởi tạo lại: Android có thể xử lý khác tùy cấu hình và cách ứng dụng khai báo. Khi học nên kiểm tra trường hợp Activity thực sự bị tái tạo.

### 2.3. Tiến trình bị hệ thống kết thúc

Khi ứng dụng ở nền, Android có thể kết thúc tiến trình để thu hồi bộ nhớ. Đối tượng Kotlin, ViewModel, singleton và cache trong RAM đều mất. Khi người dùng quay lại một task được khôi phục, hệ thống **có thể cấp saved instance state đã ghi trước đó** để dựng lại trạng thái nhỏ.

Đây là **khả năng phục hồi có điều kiện**, không phải cơ chế lưu dữ liệu nghiệp vụ bảo đảm. Nếu người dùng bắt buộc không được mất bản nháp sau khi tiến trình chết, hãy **lưu bản nháp vào nơi bền vững**.

### 2.4. Mở lại ứng dụng, khởi động lại thiết bị, xóa dữ liệu

Khi người dùng chủ động kết thúc một luồng màn hình hoặc bắt đầu một phiên ứng dụng mới, đừng dựa vào ViewModel hay saved instance state của phiên trước. Dữ liệu trong **Room, DataStore hoặc tệp nội bộ** vẫn tồn tại nếu đã ghi thành công và chưa bị xóa khỏi bộ nhớ ứng dụng.

Xóa dữ liệu ứng dụng sẽ xóa dữ liệu trong sandbox ứng dụng. Gỡ cài đặt thường xóa dữ liệu ứng dụng tại máy; **không được thiết kế theo giả định dữ liệu chắc chắn sống qua uninstall/reinstall**, vì việc khôi phục từ bản sao lưu phụ thuộc cấu hình và môi trường thiết bị.

## 3. Bảng quyết định nhanh theo thời gian tồn tại

| Nhu cầu và sự kiện | `remember` | `rememberSaveable` | ViewModel | `SavedStateHandle` | Room / DataStore / tệp |
| --- | --- | --- | --- | --- | --- |
| Giữ giá trị khi **recomposition** tại cùng vị trí | Có | Có | Có, nếu cùng scope | Có, thông qua ViewModel | Có, có thể tải/quan sát lại |
| Giữ khi Activity **bị tái tạo do cấu hình** | Không | Có, nếu giá trị lưu được và cơ chế saved state hoạt động | Có, nếu scope tiếp tục | Có, nếu được phục hồi | Có |
| Hệ thống **kết thúc tiến trình rồi tái tạo task với saved state** | Không | Có điều kiện | Không, ViewModel cũ mất | Có điều kiện; tạo ViewModel mới | Có, với dữ liệu đã ghi |
| Người dùng **kết thúc task hoặc mở một phiên mới** | Không bảo đảm | Không bảo đảm | Không | Không bảo đảm | Có, với dữ liệu đã ghi |
| Ứng dụng cần dữ liệu sau **khởi động lại thiết bị** | Không | Không bảo đảm | Không | Không bảo đảm | Có, với dữ liệu đã ghi |
| Dùng cho danh sách ghi chú và thay đổi nghiệp vụ quan trọng | Không phù hợp | Không phù hợp | Giữ bản hiển thị, chưa phải nơi lưu bền vững | Chỉ lưu khóa/trạng thái nhỏ | **Nơi lưu chính** |
| Dữ liệu rất lớn, ảnh hay nội dung dài | Không nên | Không | Không nên giữ toàn bộ nếu không cần | Không | Room/tệp phù hợp theo dạng dữ liệu |

**Đọc đúng bảng:** “Có” ở cột Room/DataStore/tệp nghĩa là **dữ liệu đã ghi thành công được giữ trên bộ nhớ**, còn màn hình phải thực hiện thao tác đọc lại hoặc quan sát luồng để dựng giao diện. Nó không có nghĩa Android tự khôi phục mọi đối tượng UI trong RAM.

**WorkManager không có cột ngang hàng trong bảng**: công cụ này lưu **yêu cầu chạy công việc bền vững** và điều phối việc thực thi. Nó không thay thế cơ sở dữ liệu chứa ghi chú hoặc nội dung bản nháp.

## 4. `remember`: trạng thái chỉ cần trong composition hiện tại

Ví dụ một hàng ghi chú có nút mở rộng phần mô tả:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue

@Composable
fun ExpandableNote(summary: String, details: String) {
    var expanded by remember { mutableStateOf(false) }

    Text(text = summary)

    TextButton(onClick = { expanded = !expanded }) {
        Text(if (expanded) "Thu gọn" else "Xem thêm")
    }

    if (expanded) {
        Text(text = details)
    }
}
```

Khi người dùng bấm nút, thay đổi `expanded` gây recomposition và `remember` giữ giá trị qua lần vẽ lại ở cùng vị trí.

**Khi nào chọn?** Khi trạng thái có thể quay về mặc định nếu màn hình bị tạo lại, ví dụ một hiệu ứng chỉ dùng trong lần hiển thị hiện tại hoặc một vùng mở rộng không quan trọng.

**Giới hạn:** `remember` không tự lưu trạng thái qua Activity recreation hoặc process death. Nếu trạng thái mở rộng cần được khôi phục sau xoay màn hình, thay `remember` bằng `rememberSaveable` cho kiểu dữ liệu hỗ trợ.

### Trạng thái dẫn xuất không nhất thiết phải lưu

Giả sử `notes` và `query` đã tồn tại, danh sách được lọc có thể tính lại:

```kotlin
val filteredNotes = notes.filter { note ->
    note.title.contains(query, ignoreCase = true)
}
```

Không nhất thiết cần cất cả `filteredNotes` trong một trạng thái mutable nữa. Giữ **nguồn dữ liệu gốc và đầu vào lọc**, sau đó tính kết quả dẫn xuất sẽ tránh việc hai bản dữ liệu lệch nhau.

## 5. `rememberSaveable`: lưu trạng thái UI nhỏ để khôi phục

Với ô tìm kiếm danh sách ghi chú, việc mất từ khóa chỉ vì xoay màn hình gây khó chịu. `rememberSaveable` là lựa chọn hợp lý:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

data class NoteRow(val id: Long, val title: String)

@Composable
fun NotesScreen(notes: List<NoteRow>) {
    var query by rememberSaveable { mutableStateOf("") }

    val visibleNotes = notes.filter {
        it.title.contains(query.trim(), ignoreCase = true)
    }

    Column {
        OutlinedTextField(
            value = query,
            onValueChange = { query = it },
            label = { Text("Tìm ghi chú") }
        )

        LazyColumn {
            items(visibleNotes, key = { it.id }) { note ->
                Text(note.title)
            }
        }
    }
}
```

Giá trị `query` là một `String` nhỏ; Compose có thể lưu nó bằng cơ chế `SaveableStateRegistry` và saved instance state của Android. `rememberSaveable` hữu ích khi:

- Giá trị thực sự là **trạng thái nhập liệu/điều hướng nhỏ của UI**.
- Giá trị thuộc kiểu được cơ chế saveable hỗ trợ, hoặc có **`Saver`** phù hợp.
- Mất giá trị nếu hệ thống không cung cấp saved state vẫn chấp nhận được theo nghiệp vụ.

Đừng lưu vào `rememberSaveable` danh sách hàng nghìn ghi chú, bitmap lớn, đối tượng Repository, kết nối mạng, database hoặc toàn bộ đồ thị object. Saved instance state được chuyển qua cơ chế Bundle có **giới hạn kích thước và chi phí tuần tự hóa**; nhồi dữ liệu lớn có thể gây lỗi giao dịch hoặc hiệu năng kém.

### Phục hồi không đồng nghĩa dữ liệu được lưu vĩnh viễn

`rememberSaveable` có thể phục hồi sau configuration change và trong trường hợp hệ thống tái tạo một task có saved state. Tuy nhiên, giá trị này **không phải nơi lưu đáng tin cho nội dung người dùng cần giữ qua nhiều phiên**. Khi người dùng thoát hẳn khỏi task hoặc hệ thống không có checkpoint phù hợp, giá trị có thể trở lại mặc định.

Nếu từ khóa tìm kiếm chỉ là tiện ích, mất nó trong các trường hợp đó là chấp nhận được. Nếu đây là **bản nháp nội dung người dùng đã soạn trong thời gian dài**, cần một chiến lược bền vững hơn.

## 6. ViewModel: trạng thái màn hình qua thay đổi cấu hình

**ViewModel** giữ trạng thái và điều phối logic trình bày trong phạm vi chủ sở hữu vòng đời (`ViewModelStoreOwner`) như Activity, Fragment hoặc navigation back stack entry. Khi Activity bị tái tạo do thay đổi cấu hình, ViewModel cùng scope thường được giữ.

Ví dụ, ViewModel quan sát dữ liệu ghi chú từ Repository:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

// Giả định repository cung cấp Flow<List<NoteRow>>.
class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {

    val notes: StateFlow<List<NoteRow>> =
        repository.observeNotes()
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = emptyList()
            )
}
```

`NotesRepository` trong ví dụ là một giao diện do ứng dụng cung cấp; việc khởi tạo ViewModel qua factory hoặc dependency injection không được trình bày ở đây. Điều quan trọng là ViewModel **quan sát nguồn dữ liệu**, không tự trở thành cơ sở dữ liệu.

Khi xoay màn hình, ViewModel được giữ cùng scope có thể tiếp tục giữ `StateFlow` và công việc xử lý hiện tại. Nhưng:

- **Khi tiến trình chết**, đối tượng ViewModel trong RAM biến mất. Khi ứng dụng được tạo lại, một ViewModel mới sẽ được khởi tạo.
- **Khi một màn hình bị pop khỏi navigation back stack**, ViewModel gắn với entry đó có thể được dọn dẹp dù Activity vẫn đang sống.
- **Khi ứng dụng bị đóng và mở lại**, đừng trông chờ ViewModel cũ tiếp tục tồn tại.

Muốn dữ liệu còn sau process death, ViewModel phải **khôi phục trạng thái nhỏ từ SavedStateHandle** hoặc **đọc lại dữ liệu nghiệp vụ từ Room/DataStore/server**.

### Phạm vi ViewModel phải tương ứng với phạm vi dữ liệu

| Phạm vi | Phù hợp giữ gì? |
| --- | --- |
| ViewModel của màn hình danh sách | Bộ lọc, trạng thái tải và dữ liệu hiển thị cho màn hình danh sách. |
| ViewModel của màn hình sửa ghi chú | ID ghi chú, trạng thái chỉnh sửa, lỗi nhập liệu của một phiên sửa. |
| ViewModel của một luồng điều hướng | Trạng thái dùng chung giữa một số màn hình thuộc luồng đó. |
| ViewModel gắn Activity | Trạng thái cần chia sẻ trên phạm vi Activity, nếu thực sự cần. |

Đừng mở rộng mọi ViewModel thành singleton ứng dụng chỉ nhằm tránh mất trạng thái. Hãy chọn phạm vi theo **thời gian sống cần thiết** của màn hình hoặc luồng.

## 7. `SavedStateHandle`: phục hồi phần trạng thái nhỏ của ViewModel

Khi ViewModel cần ghi nhớ **từ khóa tìm kiếm, ID ghi chú đang mở, tab đã chọn hoặc đoạn nhập liệu ngắn** qua quá trình tạo lại với saved state, dùng `SavedStateHandle`.

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.StateFlow

class NoteEditorViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    val draftTitle: StateFlow<String> =
        savedStateHandle.getStateFlow("draft_title", "")

    fun onTitleChanged(newTitle: String) {
        savedStateHandle["draft_title"] = newTitle
    }
}
```

`draftTitle` phản ánh giá trị đã được ghi vào `SavedStateHandle`. Khi hệ thống tái tạo ViewModel cùng saved state, nó có thể phục hồi giá trị của khóa `"draft_title"` thay vì quay về chuỗi rỗng.

**Hai giới hạn phải nhớ:**

1. `SavedStateHandle` vẫn dựa vào **cơ chế saved instance state**; nó không phải dữ liệu lưu bền vững qua mọi cách thoát ứng dụng. Những thay đổi xảy ra sau khi hệ thống đã chụp trạng thái có thể không được ghi vào checkpoint.
2. Chỉ nên giữ **giá trị nhỏ, lưu được bằng saved state**. Với ghi chú dài, nhiều ảnh hoặc bản nháp không được phép mất, hãy lưu bản ghi vào Room; trong SavedStateHandle chỉ cần lưu **ID bản nháp** và một vài thuộc tính UI cần thiết.

### Khôi phục bằng khóa, thay vì cất toàn bộ đối tượng

Ví dụ người dùng chọn ghi chú ID 42. Cách thực tế là lưu **`noteId = 42`** qua navigation argument hoặc `SavedStateHandle` và dùng Repository đọc lại ghi chú:

```text
SavedStateHandle:
    noteId = 42
          |
          v
ViewModel mới khi khôi phục
          |
          v
Repository.observeNote(42)
          |
          v
Room → dữ liệu hiện tại của ghi chú 42
```

Lợi ích: saved state nhỏ, dữ liệu nghiệp vụ chỉ có **một nguồn sự thật** là Room. Nếu nội dung ghi chú thay đổi trong khi màn hình được tái tạo, ViewModel mới đọc bản ghi hiện hành, không dựa vào một bản sao cũ được tuần tự hóa.

## 8. Room: dữ liệu nghiệp vụ cần tồn tại qua nhiều phiên

Nếu người dùng bấm **Lưu ghi chú**, mong đợi là mở ứng dụng ngày mai vẫn thấy nội dung. Dữ liệu này phải được ghi vào nơi bền vững như **Room**, không dừng ở `rememberSaveable` hay ViewModel.

Ví dụ mô hình entity và DAO:

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY updatedAtMillis DESC")
    fun observeNotes(): Flow<List<NoteEntity>>

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    fun observeNote(id: Long): Flow<NoteEntity?>

    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

*Đây là ví dụ về lớp dữ liệu; dự án thực tế còn cần cấu hình Room database, dependency và Repository. `@Upsert` yêu cầu phiên bản Room có hỗ trợ annotation này.*

### Tại sao `Flow` là lựa chọn phù hợp?

Khi DAO trả `Flow<List<NoteEntity>>`, dữ liệu có thể được phát lại khi những bảng mà truy vấn phụ thuộc bị thay đổi. ViewModel thu luồng đó, chuyển thành UI state, Compose hiển thị.

```mermaid
flowchart LR
    A["Người dùng lưu ghi chú"] --> B["ViewModel"]
    B --> C["Repository"]
    C --> D["Room DAO.upsert()"]
    D --> E["SQLite trên thiết bị"]
    E --> F["Flow từ DAO"]
    F --> G["ViewModel UI state"]
    G --> H["Jetpack Compose"]
```

Sau khi ghi thành công, dữ liệu có thể được đọc lại khi mở ứng dụng, khi Activity bị tạo lại hoặc khi tiến trình mới được khởi tạo. Room quản lý dữ liệu trên bộ nhớ thiết bị, còn **ViewModel và Compose dựng lại trạng thái hiển thị** từ dữ liệu đó.

### Bản nháp dài: thời gian tồn tại quan trọng hơn tên gọi “draft”

Giả sử người dùng đang viết một ghi chú dài 2.000 ký tự. Có hai yêu cầu nghiệp vụ khác nhau:

- **Bản nháp không quan trọng**, chỉ muốn giữ khi xoay máy: SavedStateHandle hoặc `rememberSaveable` có thể phù hợp nếu kích thước nhỏ và chấp nhận mất trong một số cách đóng ứng dụng.
- **Bản nháp phải khôi phục sau khi ứng dụng bị đóng hoặc máy hết pin**: phải ghi bản nháp vào Room hoặc một nơi lưu bền vững khác trước khi sự kiện xảy ra.

Với yêu cầu thứ hai, có thể có một trạng thái `DRAFT` trong bảng ghi chú hoặc bảng `note_drafts` riêng và lưu định kỳ. Cần đưa ra quy tắc khi nào hoàn tất ghi: theo thao tác **Lưu nháp**, sau một khoảng dừng nhập, hoặc ở thời điểm thích hợp trong luồng chỉnh sửa. **Chỉ dùng debounce mà chưa ghi kịp xuống đĩa thì những ký tự mới nhất vẫn có thể mất khi tiến trình chết**. Mức bảo đảm thực sự phụ thuộc thời điểm commit và cách xử lý lỗi ghi.

### Room không thay thế quản lý vòng đời giao diện

Cất tất cả trạng thái vào Room, kể cả việc một nút có đang rung hay hộp thoại ngắn có đang mở, có thể khiến dữ liệu phức tạp và gây I/O không cần thiết. Room nên giữ **dữ liệu người dùng, nội dung bản nháp cần bền vững, hàng đợi nghiệp vụ và metadata quan trọng**, còn UI state ngắn hạn do Compose/ViewModel quản lý.

## 9. DataStore: lựa chọn cho các tùy chọn ứng dụng bền vững

Một tùy chọn như **chế độ tối**, **sắp xếp mặc định** hoặc **bật thông báo trong ứng dụng** cần được nhớ qua các phiên, nhưng không phải một danh sách bản ghi quan hệ. **Jetpack DataStore** phù hợp với loại dữ liệu này.

Ví dụ với Preferences DataStore:

```kotlin
import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

// Khai báo một lần ở top-level, không tạo DataStore mới cho từng màn hình.
private val Context.settingsDataStore by preferencesDataStore(
    name = "user_settings"
)

private val DARK_MODE = booleanPreferencesKey("dark_mode")

class SettingsRepository(private val context: Context) {

    val darkModeEnabled: Flow<Boolean> =
        context.settingsDataStore.data.map { preferences ->
            preferences[DARK_MODE] ?: false
        }

    suspend fun setDarkModeEnabled(enabled: Boolean) {
        context.settingsDataStore.edit { preferences ->
            preferences[DARK_MODE] = enabled
        }
    }
}
```

DataStore ghi lựa chọn xuống bộ nhớ theo cơ chế bất đồng bộ, cho phép các thành phần quan sát giá trị thông qua `Flow`. Ví dụ chọn chế độ tối một lần, lần mở sau vẫn đọc được lựa chọn đã lưu.

### Room hay DataStore?

| Loại dữ liệu | Lựa chọn hợp lý | Lý do |
| --- | --- | --- |
| Hàng nghìn ghi chú, truy vấn theo ID/ngày/thẻ | **Room** | Dữ liệu có cấu trúc, truy vấn, chỉ mục, quan hệ và transaction. |
| Cờ `darkMode`, tùy chọn sắp xếp mặc định | **DataStore** | Tập cấu hình nhỏ dạng key-value hoặc kiểu dữ liệu có cấu trúc phù hợp. |
| Ảnh đính kèm, tệp PDF, bản ghi âm | **Tệp nội bộ / cơ chế lưu media phù hợp**; Room giữ đường dẫn hoặc metadata | Nội dung nhị phân lớn không nên nhồi vào saved instance state hay một mục preference. |
| Thông tin xác thực/secret | **Thiết kế lưu trữ bảo mật phù hợp** | `BuildConfig` và DataStore Preferences mặc định không phải két bí mật tự mã hóa. |

DataStore có lựa chọn **Preferences** và **Proto** theo nhu cầu định kiểu và cấu trúc dữ liệu. Với dữ liệu quan hệ, cập nhật nhiều bản ghi hoặc truy vấn phức tạp, Room phù hợp hơn.

## 10. WorkManager: giữ yêu cầu thực hiện công việc, không giữ toàn bộ dữ liệu

Ứng dụng sổ tay ngoại tuyến cho phép sửa ghi chú khi không có mạng. Người dùng mong muốn thay đổi được **đồng bộ khi mạng trở lại**, kể cả khi Activity không còn mở.

Đây là lúc **WorkManager** phù hợp để yêu cầu một công việc nền bền vững:

```kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun scheduleNotesSync(context: Context) {
    val networkConstraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setConstraints(networkConstraints)
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "sync-notes",
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

Ví dụ giả định ứng dụng đã triển khai `SyncNotesWorker` (chẳng hạn một `CoroutineWorker`) và khai báo dependency WorkManager. `ExistingWorkPolicy.KEEP` tránh thêm một công việc mới khi có unique work cùng tên đang chờ hoặc chạy; lựa chọn chính sách khác phụ thuộc yêu cầu nghiệp vụ.

### Dữ liệu phải lưu ở đâu khi đồng bộ?

```text
Người dùng sửa ghi chú
    |
    v
Repository + Room:
    ghi nội dung mới và pendingSync = true
    |
    v
WorkManager:
    lưu yêu cầu "chạy đồng bộ khi có kết nối"
    |
    v
SyncNotesWorker:
    đọc những bản ghi pendingSync từ Room
    gọi API bằng HTTPS khi đủ điều kiện
    chỉ đánh dấu đã đồng bộ sau khi có xác nhận hợp lệ
```

**Không nhồi toàn bộ nội dung nhiều ghi chú vào `WorkRequest.inputData`.** WorkManager `Data` dành cho các tham số nhỏ và có giới hạn kích thước; nên lưu dữ liệu nghiệp vụ trong Room, truyền **ID hoặc tham số ngắn** cho worker khi cần.

WorkManager có thể lưu yêu cầu công việc để tiếp tục điều phối qua lần tiến trình bị kết thúc và sau khi thiết bị khởi động lại, tùy điều kiện và cơ chế hệ thống. Tuy nhiên:

- Lịch thực thi **không chính xác đến từng giây**; ràng buộc pin, Doze và chính sách hệ thống có thể trì hoãn.
- Điều kiện `NetworkType.CONNECTED` không chứng minh máy chủ thực sự truy cập được. Worker cần xử lý timeout, lỗi mạng và `Result.retry()` cho lỗi tạm thời.
- Worker không nên báo thành công trước khi ghi nhận kết quả đồng bộ thực tế. Cần thiết kế **idempotency**, tránh gửi trùng và xử lý xung đột theo hợp đồng API.
- Không giả định công việc vẫn tồn tại sau khi người dùng gỡ cài đặt hoặc xóa dữ liệu ứng dụng.

**Phân biệt:** dữ liệu `pendingSync` sống trong Room; WorkManager quản lý **thời điểm và cơ chế thử thực hiện thao tác đồng bộ**.

## 11. Chọn nơi lưu trong một ứng dụng sổ tay hoàn chỉnh

| Dữ liệu hoặc trạng thái | Yêu cầu tồn tại | Nơi lưu đề xuất | Phục hồi như thế nào? |
| --- | --- | --- | --- |
| Trạng thái mở rộng một phần mô tả không quan trọng | Qua recomposition | `remember` | Có thể trở về mặc định khi composable bị tạo lại. |
| Từ khóa tìm kiếm ngắn của màn hình | Qua xoay máy; ưu tiên khôi phục khi hệ thống tái tạo | `rememberSaveable` hoặc `SavedStateHandle` | Saved state khôi phục nếu được hệ thống cung cấp. |
| Tab đang chọn trên màn hình | Qua thay đổi cấu hình | `rememberSaveable` / `SavedStateHandle` | Khôi phục mã hoặc chỉ số tab. |
| ID ghi chú đang chỉnh sửa | Qua tạo lại màn hình | Navigation argument / `SavedStateHandle` | Dùng ID đọc lại dữ liệu từ Room. |
| Danh sách ghi chú đang hiển thị | Khi màn hình còn sống; dựng lại sau process death | ViewModel quan sát `Flow` từ Room | Tạo ViewModel mới và quan sát lại Room. |
| Trạng thái `isLoading` của một request | Khi request đang diễn ra | ViewModel UI state | Tính lại theo request mới, không cố khôi phục “đang tải” cũ. |
| Nội dung ghi chú đã bấm Lưu | Sau mở lại ứng dụng, khởi động lại thiết bị | **Room** | DAO tải/quan sát dữ liệu đã ghi. |
| Bản nháp người dùng yêu cầu không bị mất | Sau tiến trình chết, mở lại ứng dụng | **Room hoặc tệp bền vững** | Lưu draft và khôi phục từ storage. |
| Chế độ tối mặc định | Qua nhiều phiên | **DataStore** | Quan sát giá trị preference/Proto đã lưu. |
| Ảnh đính kèm dung lượng lớn | Qua nhiều phiên | **Tệp/media storage phù hợp**, Room giữ metadata | Đọc lại tệp và đường dẫn/URI đã quản lý. |
| Cờ ghi chú chờ đồng bộ | Sau mất mạng, sau app restart | **Room** | Worker đọc và xử lý bản ghi chờ đồng bộ. |
| Yêu cầu chạy đồng bộ khi có mạng | Qua process death/reboot khi được hỗ trợ | **WorkManager** | Hệ thống điều phối lại yêu cầu công việc đã được lưu. |
| Dữ liệu dùng trên nhiều thiết bị | Qua thiết bị khác hoặc cài đặt lại | **Dịch vụ từ xa + đồng bộ/backup được thiết kế rõ ràng** | Xác thực và tải/synchronize dữ liệu từ hệ thống nguồn. |

Một giá trị đôi khi có **hai lớp biểu diễn**. Ví dụ, nội dung ghi chú đang sửa có thể tồn tại trong `TextFieldValue` hoặc `String` của Compose để nhập liệu tức thời, trong khi bản lưu bền vững nằm ở Room. Khi dùng hai lớp, phải định nghĩa rõ **khi nào ghi**, **lúc nào hiển thị bản đã ghi** và **cách xử lý thay đổi đồng thời**.

### Sơ đồ luồng dữ liệu gợi ý

```mermaid
flowchart TB
    UI["Compose UI"]
    VM["ViewModel + SavedStateHandle"]
    REPO["Repository"]
    ROOM["Room / SQLite"]
    SETTINGS["DataStore"]
    WM["WorkManager"]
    REMOTE["API từ xa"]

    UI <-->|"Tương tác / UI state"| VM
    VM <-->|"Đọc / cập nhật ghi chú"| REPO
    REPO <-->|"Dữ liệu offline, pendingSync"| ROOM
    VM -->|"Đọc cấu hình hiển thị"| SETTINGS
    REPO -->|"Yêu cầu chạy sync"| WM
    WM -->|"Worker đọc bản ghi cần sync"| ROOM
    WM -->|"Worker thông qua Repository / client"| REMOTE
    REMOTE -->|"Phản hồi, xác nhận"| REPO
```

*Sơ đồ chỉ minh họa ranh giới trách nhiệm.* Trong triển khai thực tế, Worker thường nhận Repository qua cơ chế tạo worker/injection, gọi API rồi cập nhật Room; phần đồng bộ có thể không gọi ngược trực tiếp qua cùng đối tượng Repository đang được ViewModel sử dụng.

## 12. Cách ra quyết định từng bước

Khi gặp một biến dữ liệu mới, hãy đi qua chuỗi câu hỏi:

1. **Dữ liệu có thể tính lại từ nguồn khác không?** Nếu là `isLoading` của request mới hoặc danh sách lọc từ dữ liệu đã lưu, thường nên tính lại thay vì persist.
2. **Dữ liệu chỉ cần giữ khi composable đang hiện diện?** Nếu có, dùng `remember`.
3. **Cần giữ trạng thái UI nhỏ khi cấu hình thay đổi hoặc hệ thống có thể phục hồi task?** Dùng `rememberSaveable` cho trạng thái cục bộ hoặc `SavedStateHandle` khi ViewModel sở hữu trạng thái đó.
4. **Logic cần tiếp tục khi Activity tái tạo trong cùng phiên màn hình?** Đặt logic và UI state trong **ViewModel đúng scope**.
5. **Người dùng cần giữ dữ liệu qua nhiều phiên hoặc sau khi khởi động lại máy?** Ghi vào **Room**, **DataStore** hoặc **tệp** tùy bản chất dữ liệu.
6. **Công việc cần chạy sau khi màn hình đóng và chỉ khi đáp ứng điều kiện?** Dùng **WorkManager** để điều phối; lưu dữ liệu nghiệp vụ trong storage phù hợp.
7. **Dữ liệu phải tồn tại sau khi đổi thiết bị/cài đặt lại?** Cần giải pháp **đồng bộ từ xa hoặc sao lưu/khôi phục** được thiết kế và kiểm thử; storage cục bộ đơn thuần không đủ.

Cách đặt câu hỏi này tránh việc chọn công nghệ chỉ theo tên tính năng. “Bản nháp” có thể là state tạm hoặc dữ liệu bền vững; điều quyết định là **yêu cầu tồn tại**, không phải nhãn “draft”.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ giữ ghi chú đã lưu trong ViewModel | Mất khi tiến trình kết thúc hoặc khởi động lại ứng dụng | Ghi Room, tạo ViewModel mới để đọc lại. |
| Dùng `remember` cho ô tìm kiếm cần giữ sau xoay màn hình | Từ khóa trở về mặc định | Dùng `rememberSaveable` hoặc state của ViewModel phù hợp. |
| Tin rằng ViewModel cũ còn sau process death | Đọc nhầm trạng thái RAM không còn tồn tại | Khôi phục khóa nhỏ bằng SavedStateHandle; tải lại dữ liệu từ Room. |
| Nhồi toàn bộ danh sách ghi chú vào `SavedStateHandle` | Saved state quá lớn và trùng dữ liệu | Lưu ID và các giá trị ngắn; dùng database làm nguồn sự thật. |
| Lưu cờ `isLoading = true` vĩnh viễn | Mở lại app thấy spinner kẹt | Dựa vào trạng thái của thao tác mới; lưu dữ liệu, không lưu một tiến trình đã chết. |
| Chỉ lên lịch WorkManager mà không lưu nội dung cần đồng bộ | Worker chạy sau nhưng không còn dữ liệu nghiệp vụ | Lưu thay đổi và trạng thái pending trong Room trước khi enqueue. |
| Coi `NetworkType.CONNECTED` là đồng bộ đã thành công | Có mạng nhưng server lỗi, dữ liệu chưa gửi | Kiểm tra HTTP response, xử lý retry và cập nhật trạng thái sau xác nhận. |
| Chỉ lưu bản nháp bằng debounce nhưng kỳ vọng không mất ký tự nào | Tiến trình bị kết thúc trước lần ghi kế tiếp | Thiết kế thời điểm commit và mức bảo đảm; lưu bền vững khi nghiệp vụ yêu cầu. |
| Dùng DataStore cho danh sách nhiều ghi chú cần truy vấn | Khó lọc/sắp xếp, truy vấn không hiệu quả | Dùng Room và chỉ lưu tùy chọn trong DataStore. |
| Nhầm `rememberSaveable` với backup | Người dùng xóa dữ liệu/cài lại và mất nội dung | Cần backup hoặc đồng bộ từ xa nếu yêu cầu. |

### Chú ý khi kiểm thử process death

**Xoay máy chưa chứng minh ứng dụng phục hồi đúng sau khi tiến trình bị kết thúc.** Kiểm thử nên tách các tình huống:

- Thay đổi cấu hình để kiểm tra `rememberSaveable`, ViewModel và logic đọc dữ liệu.
- Đưa ứng dụng về nền, tạo tình huống Android kết thúc tiến trình nền, rồi quay lại task để kiểm tra phục hồi từ saved state khi được cung cấp.
- Kết thúc task hoặc mở phiên mới để kiểm tra **Room/DataStore** có đủ dữ liệu đã ghi.
- Tắt mạng, tạo bản ghi chờ đồng bộ, đóng giao diện và kết nối mạng lại để xác nhận WorkManager và Repository hoạt động đúng.
- Khởi động lại thiết bị (trên môi trường thử nghiệm được phép) để kiểm tra dữ liệu bền vững và công việc nền được điều phối lại.

Lệnh **force-stop** hoặc thao tác đóng ứng dụng chủ động không phải mô phỏng tương đương cho mọi tình huống **hệ thống kết thúc tiến trình trong nền**: chúng có thể ảnh hưởng đến task/saved state và cách công việc nền được tiếp tục. Hãy ghi rõ tình huống kiểm thử thay vì chỉ viết “đã test process death”.

## 14. Bài thực hành: thiết kế thời gian sống dữ liệu cho ứng dụng sổ tay

Giả sử một ứng dụng có những yêu cầu sau. Hãy chọn nơi giữ dữ liệu cho từng mục và giải thích vì sao. Không cần xây dựng toàn bộ ứng dụng mới.

**Đề bài**

1. Người dùng mở rộng một thẻ ghi chú để đọc toàn bộ phần mô tả; khi mở màn hình lại, thẻ có thể thu gọn.
2. Người dùng nhập từ khóa tìm kiếm `"Room"`. Khi xoay máy, từ khóa cần được giữ; nếu người dùng thoát hẳn ứng dụng, không bắt buộc khôi phục.
3. Người dùng mở ghi chú ID 42, xoay màn hình và quay lại sau khi Android tái tạo task; ứng dụng cần biết ghi chú nào đang mở.
4. Người dùng sửa một ghi chú 30 phút nhưng chưa bấm nút hoàn tất; sản phẩm cam kết bản nháp còn sau khi mở ứng dụng ngày hôm sau.
5. Người dùng chọn chế độ tối; ứng dụng phải nhớ ở những phiên sau.
6. Người dùng chỉnh sửa ngoại tuyến 5 ghi chú và khóa màn hình. Khi có mạng, ứng dụng cần cố gắng đồng bộ, kể cả khi Activity đã bị dọn.
7. Người dùng đính kèm một tệp ảnh lớn vào ghi chú và muốn tệp vẫn còn sau khi khởi động lại thiết bị.

**Yêu cầu bổ sung:** Với trường hợp 4 và 6, phân biệt **dữ liệu cần lưu bền vững** với **công việc phải được thực thi**. Với trường hợp 3, nêu lý do chỉ giữ ID thường tốt hơn giữ nguyên toàn bộ đối tượng ghi chú trong saved state.

### Đáp án tự đối chiếu

| Trường hợp | Lựa chọn | Giải thích |
| --- | --- | --- |
| 1 | `remember` | Trạng thái mở rộng chỉ cần trong composition đang tồn tại. |
| 2 | `rememberSaveable` hoặc `SavedStateHandle` | Chuỗi tìm kiếm nhỏ; nhu cầu chính là khôi phục UI khi cấu hình thay đổi. |
| 3 | Navigation argument hoặc `SavedStateHandle` cho ID; Room cho nội dung | ID nhỏ và ổn định; dữ liệu chi tiết nên đọc lại từ nguồn sự thật. |
| 4 | **Room** cho bản nháp, ViewModel/Compose cho nội dung đang nhập | Cam kết qua nhiều phiên buộc phải ghi bản nháp xuống storage. Thời điểm commit quyết định khả năng mất ký tự mới nhất. |
| 5 | **DataStore** | Tùy chọn đơn giản, bền vững, cần phát thành luồng khi thay đổi. |
| 6 | **Room** lưu 5 thay đổi và trạng thái chờ; **WorkManager** điều phối yêu cầu đồng bộ | WorkManager có thể chạy khi thích hợp, nhưng phải đọc đúng dữ liệu pending từ Room và xác nhận từ server trước khi đánh dấu đồng bộ. |
| 7 | **Tệp/media storage phù hợp**; Room lưu URI/metadata | File lớn cần vùng lưu phù hợp, không cất nội dung nhị phân trong Bundle hay preference. |

### Bài tập mở rộng

Bạn đang triển khai một `NoteEditorViewModel`. Hãy liệt kê những biến cần thiết ở ba nhóm:

- **ViewModel/SavedStateHandle:** ID ghi chú, trạng thái nhập đang hiển thị và các giá trị nhỏ cần khôi phục UI.
- **Room:** nội dung ghi chú đã lưu, bản nháp cần tồn tại qua phiên, thời điểm sửa và cờ đồng bộ.
- **WorkManager:** tên công việc, điều kiện mạng, chính sách retry và cách worker tìm các bản ghi đang chờ trong Room.

Sau đó thực hành thử 4 tình huống: **xoay màn hình**, **tái tạo sau hệ thống giải phóng tiến trình**, **đóng/mở ứng dụng**, **mất mạng rồi có mạng lại**. Với mỗi tình huống, ghi lại dữ liệu nào giữ được, dữ liệu nào phải đọc lại, dữ liệu nào được phép làm mới.

## 15. Ghi nhớ

- **`remember`:** nhớ qua recomposition khi cùng composable còn trong composition.
- **`rememberSaveable`:** khôi phục **trạng thái UI nhỏ, saveable** khi Android/Compose có saved state phù hợp.
- **ViewModel:** giữ logic và trạng thái màn hình qua thay đổi cấu hình **trong đúng ViewModel scope**, nhưng **không tồn tại qua process death**.
- **`SavedStateHandle`:** ghi những **khóa và trạng thái nhỏ** để ViewModel mới có thể khôi phục trong tình huống hệ thống tái tạo với saved state.
- **Room:** lưu dữ liệu có cấu trúc, bản nháp bền vững và trạng thái đồng bộ ở local.
- **DataStore:** lưu tùy chọn người dùng bền vững; dùng `Flow` để quan sát thay đổi.
- **Tệp hoặc media storage:** lưu nội dung nhị phân lớn theo chính sách lưu trữ Android.
- **WorkManager:** điều phối tác vụ nền cần tiếp tục khi điều kiện phù hợp; dữ liệu nghiệp vụ mà worker xử lý vẫn nên có **nguồn lưu bền vững**.
- **API từ xa/backup:** cần thiết khi dữ liệu phải tồn tại qua thiết bị khác hoặc sau các tình huống xóa/cài lại theo yêu cầu sản phẩm.

**Nguyên tắc chọn nơi lưu:** xác định thời gian dữ liệu *phải còn*, mức độ chấp nhận mất dữ liệu và nơi tạo ra **nguồn sự thật**. Sau đó mới chọn API, thay vì chọn theo cách một biến đang được sử dụng trên màn hình.

### Tài liệu tham khảo

- [Android Developers — Saving UI states](https://developer.android.com/topic/libraries/architecture/saving-states): phạm vi và giới hạn UI state, saved state, ViewModel, dữ liệu bền vững.
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving): `rememberSaveable` và tích hợp với ViewModel.
- [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): `SavedStateHandle` và quá trình phục hồi.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): cơ sở dữ liệu quan hệ ở máy.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): lưu tùy chọn và dữ liệu đơn giản.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững theo ràng buộc.
