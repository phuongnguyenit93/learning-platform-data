# Tư duy giao diện là hàm của trạng thái

## Mục tiêu học tập

Sau bài học, người học có thể:

- Diễn giải mô hình **UI = f(state)** và chỉ ra điểm khác nhau giữa giao diện khai báo (declarative UI) với việc điều khiển View theo từng bước.
- Thiết kế **UI state** rõ ràng, bất biến theo từng ảnh chụp (snapshot) và có **nguồn sự thật duy nhất** cho mỗi dữ liệu.
- Tổ chức luồng **sự kiện → xử lý → trạng thái mới → giao diện mới**, tách thao tác bất đồng bộ và tác động ra ngoài (side effect) khỏi hàm dựng UI.
- Thực hiện những ví dụ cơ bản trong **Jetpack Compose (Android)** và **SwiftUI (iOS)**, hiểu state hoisting, Binding và ViewModel.
- Phân biệt trạng thái tồn tại trong bộ nhớ với dữ liệu cần lưu bền vững khi ứng dụng chuyển nền, bị tạo lại hoặc hệ điều hành kết thúc tiến trình.
- Kiểm thử màn hình tải dữ liệu, form có lỗi, đồng bộ ngoại tuyến và thay đổi quyền truy cập theo những trạng thái có thể dự đoán.

## 1. Từ điều khiển từng View sang mô tả giao diện

Trong phát triển ứng dụng di động **MOBILE_APPLICATION_DEVELOPMENT**, một màn hình có thể thay đổi vì người dùng nhập liệu, mạng bị ngắt, quyền camera bị từ chối, phiếu được lưu cục bộ hoặc máy chủ xác nhận đồng bộ. Cách tổ chức UI quyết định khả năng kiểm thử và độ ổn định của những chuyển đổi này trên Android và iOS.

Ở cách tiếp cận **mệnh lệnh (imperative)**, lập trình viên thường tìm một View đã tồn tại rồi cập nhật trực tiếp từng thuộc tính:

~~~text
Nhận phản hồi từ máy chủ:
  ẩn spinner
  hiện danh sách
  đổi tiêu đề
  tắt thông báo lỗi
  bật nút Đồng bộ
~~~

Nếu một nhánh lỗi quên ẩn spinner hoặc một callback cũ bật lại nút, UI có thể rơi vào tổ hợp mâu thuẫn: **vừa hiển thị “Đã đồng bộ” vừa báo “Không có mạng”**.

Trong **giao diện khai báo**, chương trình mô tả **giao diện nên trông như thế nào với trạng thái hiện tại**. Khi trạng thái thay đổi, framework tính toán và áp dụng những thay đổi cần thiết lên cây UI.

~~~text
State = Loading
    => hiển thị vùng tiến trình

State = Loaded(items)
    => hiển thị danh sách dữ liệu

State = Error(message)
    => hiển thị thông báo và nút Thử lại
~~~

Thay vì ra lệnh “ẩn A, hiện B” ở mọi nhánh, ta tạo một mô hình trạng thái mà từ đó giao diện được suy ra nhất quán.

### 1.1. Ý nghĩa của UI = f(state)

Ký hiệu:

\[
\mathrm{UI} = f(\mathrm{State})
\]

Đây là **mô hình tư duy**, không phải lời khẳng định toàn bộ ứng dụng là một hàm thuần túy trong thực tế. Cụ thể:

- **State** chứa thông tin cần thiết để quyết định những gì đang được thể hiện, ví dụ dữ liệu, trạng thái tải và lỗi.
- **f** là logic mô tả UI: với cùng dữ liệu đầu vào và cùng môi trường hiển thị, nó mô tả kết quả tương ứng.
- **UI** là giao diện mà framework thực hiện render/cập nhật theo các quy tắc của Compose hoặc SwiftUI.

Trong thực tế, giao diện còn chịu tác động của **kích thước màn hình, ngôn ngữ, accessibility, dark mode, phiên bản nền tảng và các thuộc tính môi trường**. Có thể xem chúng là đầu vào bổ sung:

\[
\mathrm{UI} = f(\mathrm{State}, \mathrm{Environment})
\]

Điểm chính không phải viết một hàm toán học có thể chạy độc lập khỏi thiết bị, mà là **tránh giấu dữ liệu quyết định UI trong các lệnh thay đổi View rời rạc**.

### 1.2. Một ví dụ trạng thái hiển thị

Ứng dụng quản lý phiếu hiện trường có thể hiển thị:

| Trạng thái | Tiêu đề | Nội dung chính | Nút hành động |
| --- | --- | --- | --- |
| Loading | “Đang tải phiếu” | Chỉ báo tiến trình | Thường vô hiệu hóa thao tác phụ thuộc dữ liệu |
| Empty | “Chưa có phiếu” | Hướng dẫn tạo phiếu | “Tạo phiếu” |
| Loaded | “Danh sách phiếu” | Danh sách có dữ liệu | “Tạo phiếu” / “Làm mới” |
| Error | “Không tải được dữ liệu” | Lý do an toàn, có thể hiểu | “Thử lại” |
| OfflineLoaded | “Dữ liệu đã lưu trên máy” | Bản cache và dấu thời gian phù hợp | “Thử đồng bộ” |

Nếu tất cả thông tin này được quản lý trong những cờ Boolean độc lập mà không có quy tắc, việc sinh ra tổ hợp sai sẽ rất dễ xảy ra.

## 2. Một chiều dữ liệu: sự kiện tạo trạng thái, trạng thái tạo giao diện

Mô hình phổ biến là **Unidirectional Data Flow (UDF)**:

~~~mermaid
flowchart LR
    U["Người dùng / hệ thống"] --> E["UI event"]
    E --> H["Event handler / ViewModel / use case"]
    H --> R["Reducer / state update"]
    R --> S["UI state mới"]
    S --> V["Compose / SwiftUI render"]
    V --> U
    H --> FX["Side effect: repository, network, SDK"]
    FX --> RE["Kết quả thành công / lỗi"]
    RE --> R
~~~

Ví dụ:

1. Người dùng nhập ghi chú → phát sự kiện **NotesChanged**.
2. ViewModel cập nhật bản sao UI state với ghi chú mới và trạng thái **Unsaved**.
3. Compose/SwiftUI dựng lại phần màn hình phụ thuộc dữ liệu đó.
4. Người dùng nhấn **Lưu nháp** → sự kiện **SaveClicked**.
5. Handler yêu cầu repository ghi vào kho bền vững.
6. Kết quả repository trả về **SaveSucceeded** hoặc **SaveFailed**.
7. UI state mới quyết định hiển thị “Đã lưu trên thiết bị” hay lỗi, không giả định thành công chỉ vì nút đã được bấm.

**Luồng dữ liệu một chiều không có nghĩa người dùng chỉ được nhập một chiều.** TextField vẫn nhận và hiển thị thay đổi; nhưng đường cập nhật phải rõ: **Value được đọc từ state, thao tác nhập tạo event, event tạo state mới**.

### 2.1. Phân biệt event, state và side effect

| Khái niệm | Ví dụ | Tính chất |
| --- | --- | --- |
| **Event / action** | NotesChanged("Máy rung"), SaveClicked, RetryClicked | Điều đã xảy ra hoặc ý định muốn thực hiện |
| **UI state** | notes="Máy rung", saveStatus=Unsaved | Ảnh chụp hiện tại đủ để biểu diễn UI |
| **Derived state** | Nút Lưu khả dụng khi notes hợp lệ và chưa saving | Tính từ những trường khác, không cần lưu trùng |
| **Side effect** | Ghi database, gọi HTTP API, mở camera, xin permission | Tác động tới môi trường ngoài hàm render |
| **Effect result** | SaveSucceeded, SaveFailed, PermissionDenied | Kết quả dùng để cập nhật state hoặc thực hiện hành động phù hợp |

Một lỗi quan trọng là trộn hai nhiệm vụ:

~~~text
Hàm render:
    nếu có ghi chú chưa gửi:
        tự gọi API lưu
    hiển thị TextField
~~~

Hàm dựng UI có thể được chạy lại nhiều lần. Nếu mỗi lần render đều gọi API, một thao tác người dùng có thể tạo nhiều request trùng.

## 3. Nguồn sự thật duy nhất và state bất biến theo ảnh chụp

**Single source of truth** nghĩa là đối với một thông tin cụ thể, ứng dụng xác định rõ **nguồn có thẩm quyền** thay vì duy trì nhiều bản sao cập nhật độc lập không có quy tắc.

Ví dụ một bản nháp phiếu:

- **Repository/database** là nguồn sự thật của nội dung đã lưu trên thiết bị.
- **UI state** là ảnh chụp để vẽ màn hình, có thể bao gồm phần người dùng đang nhập chưa commit.
- **Backend** là nguồn xác nhận rằng phiếu đã được hệ thống nghiệp vụ chấp nhận.

Điều này **không** có nghĩa chỉ được có một biến State cho toàn ứng dụng. Mỗi cấp phạm vi có thể sở hữu state phù hợp, nhưng phải xác định mối quan hệ và quy tắc đồng bộ.

### 3.1. Vì sao không nên giữ nhiều cờ độc lập?

Xét thiết kế:

~~~text
isLoading = true
hasError = true
isEmpty = true
hasItems = true
~~~

Nếu cả bốn cờ được cập nhật bởi những callback khác nhau, UI có thể đồng thời vẽ spinner, lỗi, empty state và danh sách.

Một mô hình loại trừ lẫn nhau sẽ rõ hơn:

~~~kotlin
sealed interface ListContentState {
    data object Loading : ListContentState
    data object Empty : ListContentState
    data class Items(val rows: List<InspectionRow>) : ListContentState
    data class Failure(val message: String) : ListContentState
}
~~~

Ví dụ trên yêu cầu phiên bản Kotlin hỗ trợ **data object**. Nếu dự án sử dụng Kotlin cũ hơn, có thể dùng **object** thông thường. Tên **InspectionRow** là kiểu dữ liệu giả định được định nghĩa trong dự án.

Với mô hình này, màn hình danh sách có thể ở **một** trong các trạng thái nội dung. Nếu nghiệp vụ cần đồng thời hiển thị dữ liệu cũ và spinner cập nhật nhỏ, hãy mô hình hóa thành những trục độc lập **có ý nghĩa** như content và refreshStatus, thay vì ép mọi trường hợp vào một enum không diễn đạt đủ.

### 3.2. Snapshot bất biến, không sửa danh sách tại chỗ

Một UI state kiểu immutable:

~~~kotlin
data class InspectionUiState(
    val draftId: String,
    val notes: String = "",
    val photoIds: List<String> = emptyList(),
    val saveStatus: SaveStatus = SaveStatus.Unsaved
)

enum class SaveStatus {
    Unsaved, Saving, Saved, Failed
}
~~~

Khi có sự kiện mới, tạo bản state mới:

~~~kotlin
val updated = current.copy(
    notes = "Kiểm tra ổ trục",
    saveStatus = SaveStatus.Unsaved
)
~~~

Không nên đưa một **MutableList** có thể bị thay đổi tùy ý từ lớp khác vào state rồi sửa tại chỗ và kỳ vọng mọi bộ quan sát tự nhận được. Trạng thái nên được cập nhật qua cơ chế observable của framework bằng **giá trị mới** hoặc loại collection có quy tắc quan sát rõ.

**Bất biến ở đây là nguyên tắc thiết kế snapshot**, không phải mọi object trong ứng dụng đều bắt buộc bất biến. Các store và repository có thể có state nội bộ thay đổi, nhưng UI nên nhận một phiên bản kết quả nhất quán.

## 4. Trạng thái nào thật sự cần được lưu?

Cần phân loại theo vòng đời và mức độ quan trọng:

| Phân loại | Ví dụ | Sở hữu phù hợp | Có cần lưu bền vững? |
| --- | --- | --- | --- |
| **Ephemeral UI** | Menu đang mở, animation, hiệu ứng nhấn | Composable/View hoặc state cục bộ | Thường không |
| **Screen UI** | Ghi chú đang nhập, tab, bộ lọc, trạng thái lưu | Screen state/ViewModel hoặc model quan sát | Tùy ý nghĩa nghiệp vụ |
| **Restorable UI** | Draft ID đang mở, tab hoặc vị trí cuộn | Saved state/SceneStorage theo nền tảng | Khôi phục có điều kiện, không phải database |
| **Durable domain data** | Phiếu đã lưu, ảnh, outbox | Room/SQLite/SwiftData/Core Data/tệp | Có |
| **Remote-confirmed state** | Máy chủ xác nhận phiếu, phiên bản server | Backend và bản sao local có kiểm soát | Có theo hợp đồng đồng bộ |
| **Secrets** | Token, khóa bảo mật | Android Keystore/giải pháp kho bảo vệ, iOS Keychain | Bảo vệ theo threat model |

**Không vì UI = f(state) mà chuyển cả database vào ViewModel hoặc @State.** Giao diện nhận **hình chiếu** (projection) dữ liệu cần để vẽ; nguồn bền vững vẫn sống trong repository.

### 4.1. State được lưu trong RAM có giới hạn

Android có thể hủy process khi app ở nền, và iOS có thể suspend/terminate ứng dụng. ViewModel Android hay ObservableObject của SwiftUI không tự sống qua mọi lần process death. Khi màn hình xuất hiện trong process mới, UI state có thể được tái tạo từ database/tệp và trạng thái UI nhỏ đã khôi phục được theo cơ chế tương ứng.

Khi người dùng nhấn **Lưu**, cần đợi repository xác nhận commit trước khi dựng trạng thái **Saved**. Một giao diện đã được render ở trạng thái Saved khi dữ liệu chưa commit sẽ là lời khẳng định sai với người dùng.

## 5. Jetpack Compose: UI là kết quả của state hiện tại

**Jetpack Compose** là bộ công cụ UI khai báo của Android. Composable mô tả giao diện dựa trên tham số và state; khi state được theo dõi thay đổi, Compose có thể thực hiện **recomposition** cho những phần cần cập nhật.

### 5.1. Ví dụ nhỏ: TextField lấy giá trị từ state

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun NoteEditor() {
    var note by rememberSaveable { mutableStateOf("") }

    Column {
        OutlinedTextField(
            value = note,
            onValueChange = { newValue -> note = newValue },
            label = { Text("Ghi chú kiểm tra") }
        )
        Text(text = "Số ký tự: " + note.length)
    }
}
~~~

Khi người dùng nhập, **onValueChange** cập nhật note. Compose quan sát thay đổi và cập nhật TextField lẫn số ký tự. Không cần trực tiếp tìm TextView và gọi setText mỗi lần.

**rememberSaveable** có thể giữ một số dữ liệu UI có thể lưu được qua những trường hợp recreation/khôi phục được framework hỗ trợ, nhưng **không phải kho dữ liệu nghiệp vụ bền vững**, không phù hợp với ảnh lớn hoặc hàng đợi đồng bộ. Nếu ghi chú cần sống qua process death theo cam kết sản phẩm, phải có chiến lược lưu repository.

### 5.2. State hoisting: tách dữ liệu khỏi phần vẽ

Một composable có thể nhận **state và callback** thay vì tự giữ mọi thứ:

~~~kotlin
@Composable
fun NoteField(
    value: String,
    onValueChange: (String) -> Unit
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text("Ghi chú") }
    )
}

@Composable
fun NoteEditorRoute() {
    var note by rememberSaveable { mutableStateOf("") }
    NoteField(
        value = note,
        onValueChange = { note = it }
    )
}
~~~

**NoteField** gần với một hàm vẽ nhận đầu vào; **Route** sở hữu state ở phạm vi được chọn. Kỹ thuật này gọi là **state hoisting**. Nó giúp:

- Dùng lại cùng UI với dữ liệu giả hoặc thật.
- Test tương tác qua callback.
- Chuyển quyền sở hữu state lên ViewModel khi màn hình trở nên phức tạp.
- Tránh hai vùng UI giữ hai bản sao giá trị TextField mà không đồng bộ.

Không phải state nào cũng phải hoist lên toàn ứng dụng. Một hiệu ứng mở/đóng nhỏ chỉ liên quan một component có thể được giữ tại chỗ.

## 6. Compose với ViewModel, StateFlow và repository

Ứng dụng thực thường có mạng, database và những thao tác cần xử lý lỗi. Một cách tổ chức là **ViewModel xuất một StateFlow của UI state**, còn composable vẽ từ state đó và phát event.

### 6.1. ViewModel sở hữu trạng thái màn hình

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class DraftSaveStatus { Unsaved, Saving, Saved, Failed }

data class DraftUiState(
    val draftId: String,
    val notes: String = "",
    val status: DraftSaveStatus = DraftSaveStatus.Unsaved
)

interface DraftRepository {
    suspend fun saveNotes(draftId: String, notes: String)
}

class DraftViewModel(
    private val repository: DraftRepository
) : ViewModel() {
    private val _uiState = MutableStateFlow(
        DraftUiState(draftId = "demo-draft-1")
    )
    val uiState: StateFlow<DraftUiState> = _uiState.asStateFlow()

    private var saveJob: Job? = null

    fun onNotesChanged(value: String) {
        _uiState.update {
            it.copy(notes = value, status = DraftSaveStatus.Unsaved)
        }
    }

    fun onSaveClicked() {
        if (saveJob?.isActive == true) return
        val snapshot = _uiState.value

        saveJob = viewModelScope.launch {
            _uiState.update { it.copy(status = DraftSaveStatus.Saving) }
            try {
                repository.saveNotes(snapshot.draftId, snapshot.notes)
                _uiState.update { current ->
                    if (
                        current.draftId == snapshot.draftId &&
                        current.notes == snapshot.notes
                    ) {
                        current.copy(status = DraftSaveStatus.Saved)
                    } else {
                        current.copy(status = DraftSaveStatus.Unsaved)
                    }
                }
            } catch (error: Exception) {
                _uiState.update { current ->
                    if (current.notes == snapshot.notes) {
                        current.copy(status = DraftSaveStatus.Failed)
                    } else {
                        current.copy(status = DraftSaveStatus.Unsaved)
                    }
                }
            }
        }
    }
}
~~~

Đây là ví dụ **luồng state và mốc lưu**, không phải module đầy đủ để chạy ngay. Dự án cần cấu hình dependency ViewModel/Kotlin Coroutines, tạo repository thật và cung cấp draft ID đúng theo điều hướng hoặc kho bền vững. Trong production còn phải xử lý cancel, nhiều lần lưu liên tiếp, version của bản ghi, lỗi thiếu dung lượng và vòng đời của các thao tác chưa hoàn tất.

**Điểm quan trọng:** nếu người dùng sửa ghi chú trong khi repository đang lưu ảnh chụp cũ, khi request hoàn tất, ViewModel không đánh dấu những ký tự vừa nhập thêm là **Saved**. Để bảo đảm không ghi ngược phiên bản, repository cũng cần serialize hoặc kiểm tra version, nhất là khi có nhiều màn hình/worker sửa cùng một bản ghi.

### 6.2. Composable chỉ dựng UI và phát event

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun DraftRoute(viewModel: DraftViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column {
        OutlinedTextField(
            value = state.notes,
            onValueChange = viewModel::onNotesChanged,
            label = { Text("Ghi chú") }
        )

        Button(
            onClick = viewModel::onSaveClicked,
            enabled = state.status != DraftSaveStatus.Saving
        ) {
            Text("Lưu nháp")
        }

        val message = when (state.status) {
            DraftSaveStatus.Unsaved -> "Có thay đổi chưa lưu"
            DraftSaveStatus.Saving -> "Đang lưu..."
            DraftSaveStatus.Saved -> "Đã lưu trên thiết bị"
            DraftSaveStatus.Failed -> "Lưu thất bại, thử lại"
        }
        Text(text = message)
    }
}
~~~

**collectAsStateWithLifecycle** nằm trong thư viện lifecycle-compose tương ứng và là lựa chọn phổ biến để thu thập Flow theo vòng đời trong Android Compose. UI không được tự gọi repository.save ngay trong body của composable; nó chỉ chuyển ý định từ người dùng tới ViewModel.

Để test giao diện, ta có thể tách tiếp **DraftRoute** (kết nối với ViewModel) khỏi **DraftScreen(state, onNotesChanged, onSaveClicked)** (thành phần hiển thị thuần hơn). Khi đó Preview và UI test có thể truyền state giả mà không cần database thật.

## 7. SwiftUI: View mô tả giao diện từ dữ liệu quan sát

**SwiftUI** đưa tư duy khai báo vào iOS, iPadOS và các nền tảng Apple hỗ trợ. Một View là mô tả giao diện. Khi dữ liệu do framework theo dõi thay đổi, hệ thống đánh giá lại những phần cần thiết để cập nhật UI.

### 7.1. Ví dụ @State và Binding

~~~swift
import SwiftUI

struct NoteEditorView: View {
    @State private var note = ""

    var body: some View {
        VStack(alignment: .leading) {
            TextField("Ghi chú kiểm tra", text: $note)
                .textFieldStyle(.roundedBorder)

            Text("Số ký tự: \(note.count)")
        }
        .padding()
    }
}
~~~

**@State** sở hữu trạng thái cục bộ theo vòng đời View identity mà SwiftUI quản lý. **$note** tạo Binding để TextField đọc và cập nhật cùng giá trị; giá trị trong TextField không phải một bản sao độc lập tự chỉnh không liên quan nguồn.

Có thể tách một component nhận Binding:

~~~swift
struct NoteInput: View {
    @Binding var note: String

    var body: some View {
        TextField("Ghi chú", text: $note)
            .textFieldStyle(.roundedBorder)
    }
}

struct NoteScreen: View {
    @State private var note = ""

    var body: some View {
        NoteInput(note: $note)
    }
}
~~~

**@Binding** không sở hữu dữ liệu; nó kết nối tới nguồn state nằm ở nơi khác. Điều này gần với state hoisting trong Compose: component con nhận dữ liệu và cách thay đổi dữ liệu từ owner phù hợp.

### 7.2. Model quan sát khi có nghiệp vụ bất đồng bộ

Một ví dụ sử dụng **ObservableObject/@Published**:

~~~swift
import SwiftUI

enum DraftSaveStatus {
    case unsaved
    case saving
    case saved
    case failed
}

struct DraftState {
    var notes = ""
    var status: DraftSaveStatus = .unsaved
}

protocol DraftSaving {
    func save(draftID: String, notes: String) async throws
}

@MainActor
final class DraftModel: ObservableObject {
    @Published private(set) var state = DraftState()

    private let repository: any DraftSaving
    private let draftID: String
    private var saving = false

    init(draftID: String, repository: any DraftSaving) {
        self.draftID = draftID
        self.repository = repository
    }

    func editNotes(_ notes: String) {
        state.notes = notes
        state.status = .unsaved
    }

    func save() {
        guard !saving else { return }
        saving = true
        let submitted = state.notes
        state.status = .saving

        Task {
            defer { saving = false }
            do {
                try await repository.save(
                    draftID: draftID,
                    notes: submitted
                )
                if state.notes == submitted {
                    state.status = .saved
                } else {
                    state.status = .unsaved
                }
            } catch {
                state.status = state.notes == submitted
                    ? .failed
                    : .unsaved
            }
        }
    }
}

struct DraftScreen: View {
    @ObservedObject var model: DraftModel

    var body: some View {
        VStack {
            TextField(
                "Ghi chú",
                text: Binding(
                    get: { model.state.notes },
                    set: { model.editNotes($0) }
                )
            )
            Button("Lưu nháp") {
                model.save()
            }
            .disabled(model.state.status == .saving)

            Text(statusText)
        }
        .padding()
    }

    private var statusText: String {
        switch model.state.status {
        case .unsaved: return "Có thay đổi chưa lưu"
        case .saving: return "Đang lưu..."
        case .saved: return "Đã lưu trên thiết bị"
        case .failed: return "Lưu thất bại"
        }
    }
}
~~~

Đây là mẫu **minh họa**, cần tạo repository và owner cho model trong ứng dụng thực. Khi View cha **sở hữu** model theo vòng đời phù hợp, có thể dùng **@StateObject**; View con nhận model qua **@ObservedObject** như ở trên. Với các API Observation mới hơn, ứng dụng có thể dùng các cơ chế như **@Observable** theo deployment target và kiến trúc đã chọn. Không trộn nhiều cơ chế quan sát mà không xác định ai sở hữu state.

**@MainActor** giúp bảo vệ cập nhật UI state ở đúng actor. Tuy nhiên, không có nghĩa mọi phép ghi database/network phải chặn main thread. Repository nên dùng bất đồng bộ và cơ chế điều phối phù hợp; snapshot cũ không được ghi đè thay đổi mới.

### 7.3. SwiftUI body không phải nơi đặt side effect nghiệp vụ

Thuộc tính **body** có thể được đánh giá lại nhiều lần. Vì vậy không nên thực hiện:

~~~text
Trong body:
  gọi API để tạo phiếu mới
  gửi request thanh toán
  ghi database với tác động không thể lặp lại
~~~

Các hành động có hệ quả nên được kích hoạt bởi **event người dùng**, **task/handler có chủ đích** hoặc mô hình nghiệp vụ có quy tắc idempotency. SwiftUI không bảo đảm body chỉ chạy đúng một lần.

## 8. Quyền sở hữu state: Compose và SwiftUI tương đồng ở đâu?

| Nhu cầu | Android/Compose | iOS/SwiftUI | Điều phải chú ý |
| --- | --- | --- | --- |
| State cục bộ nhỏ | remember + mutableStateOf | @State | Sống theo phạm vi UI được framework quản lý |
| State nhỏ cần khôi phục UI | rememberSaveable, SavedStateHandle khi phù hợp | @SceneStorage khi phù hợp | Không thay database cho dữ liệu quan trọng |
| Hoist giá trị lên owner | Tham số value + onValueChange | @Binding / callback | Một nguồn sở hữu, UI con không tự tạo bản sao lệch nhau |
| State cấp màn hình | ViewModel + StateFlow | Model quan sát / ObservableObject hoặc Observation | Cần phân biệt dữ liệu RAM và dữ liệu bền vững |
| Theo dõi vòng đời | Lifecycle, collectAsStateWithLifecycle | ScenePhase, task/scene lifecycle | Không gán mọi lifecycle event với process death |
| Dữ liệu bền vững | Room/SQLite, DataStore, tệp | SwiftData/Core Data/SQLite, tệp | Phải có commit, migration, error handling |
| Công việc nền có thể hoãn | WorkManager khi phù hợp | BackgroundTasks khi phù hợp | OS quyết định thời điểm; cần outbox và retry |
| Quyền camera/ảnh | Android permission + Activity Result API | Authorization và PhotosPicker/camera API | Chỉ sử dụng dữ liệu đã được người dùng/hệ thống cho phép |

Không ép thuật ngữ một-một một cách máy móc. **Compose recomposition** và **SwiftUI body evaluation** có cơ chế thực thi, tối ưu và vòng đời chi tiết khác nhau, dù cùng phục vụ tư duy UI khai báo.

## 9. Trạng thái dẫn xuất: tính từ dữ liệu hiện tại thay vì lưu dư

Giả sử một form có **notes** và **deviceID**. Nút Lưu chỉ được bật khi hai trường hợp lệ và chưa đang lưu.

Tốt hơn là suy ra:

~~~kotlin
val canSave =
    state.deviceId.isNotBlank() &&
    state.notes.isNotBlank() &&
    state.status != DraftSaveStatus.Saving
~~~

Hoặc Swift:

~~~swift
var canSave: Bool {
    !state.deviceID.isEmpty &&
    !state.notes.isEmpty &&
    state.status != .saving
}
~~~

Nếu giữ một biến **canSave** riêng, mọi nơi cập nhật notes/deviceID/status đều phải nhớ cập nhật canSave. Một nhánh quên cập nhật tạo ra UI sai.

### 9.1. Khi nào cần cache derived state?

Không cần tối ưu mọi phép tính nhỏ. Các biểu thức như kiểm tra chuỗi rỗng rất rẻ và có thể tính khi render.

Nếu biểu thức tốn kém hoặc liên quan cuộn danh sách lớn, có thể cân nhắc các API tối ưu thích hợp của Compose/SwiftUI, chẳng hạn **derivedStateOf** trong trường hợp phù hợp hoặc cấu trúc model tính trước và cập nhật theo nguồn dữ liệu. Nhưng chỉ dùng khi có vấn đề hiệu năng thực và hiểu cách framework nhận biết dependency.

**Không trộn việc gọi network vào phép tính derived state.** Một property có thể được đọc nhiều lần; nó nên biểu diễn kết quả từ dữ liệu đã có, không phát sinh tác động bên ngoài.

## 10. Side effect: ranh giới quan trọng của UI khai báo

Một UI khai báo có thể dựng lại nhiều lần mà không đổi ý định nghiệp vụ. Tác động như **gọi API, ghi tệp, xin quyền, mở camera, điều hướng** phải được tổ chức có điều kiện.

### 10.1. Jetpack Compose: effect API có mục đích

Compose cung cấp những API như:

- **LaunchedEffect**: chạy coroutine gắn với vòng đời của một vị trí composable và các key; có thể hủy/tạo lại khi key thay đổi.
- **DisposableEffect**: quản lý tài nguyên cần đăng ký/dọn như listener.
- **SideEffect**: công bố một thay đổi đồng bộ với cơ chế composition thành công, chỉ dùng khi hiểu hợp đồng; không dùng thay mọi event handler.
- **rememberUpdatedState**: giúp effect dài sống đọc được giá trị callback mới trong những trường hợp cần thiết.

Ví dụ hợp lý: gọi một hành động làm mới theo **ID phiếu** khi màn hình chuyển sang phiếu khác, đồng thời lưu ý rằng lifecycle có thể khiến effect khởi chạy lại.

~~~kotlin
@Composable
fun InspectionRoute(
    draftId: String,
    viewModel: InspectionViewModel
) {
    LaunchedEffect(draftId) {
        viewModel.loadDraft(draftId)
    }

    // Dựng màn hình từ uiState được quan sát.
}
~~~

Trong ví dụ, **InspectionViewModel.loadDraft** là API giả định. Nếu loadDraft gọi mạng hoặc có thao tác không idempotent, ViewModel/repository phải kiểm soát việc gọi lặp, hủy request và cache theo ID phù hợp. **LaunchedEffect không bảo đảm load chỉ chạy đúng một lần trong toàn bộ đời ứng dụng**.

### 10.2. SwiftUI: .task và .onAppear không phải bảo đảm “một lần”

SwiftUI hỗ trợ **.task** và **.task(id:)** cho công việc bất đồng bộ gắn với View identity/ID. Tác vụ có thể bị hủy khi View biến mất hoặc ID thay đổi; View có thể xuất hiện lại nhiều lần.

~~~swift
struct InspectionDetailView: View {
    let draftID: String
    let load: (String) async -> Void

    var body: some View {
        Text("Chi tiết phiếu")
            .task(id: draftID) {
                await load(draftID)
            }
    }
}
~~~

Hàm **load** cần chịu được việc gọi lại và xử lý cancellation phù hợp. Không dùng .task để **tạo một phiếu mới mỗi lần View xuất hiện** nếu thao tác đó phải chỉ xảy ra khi người dùng bấm Tạo phiếu.

### 10.3. Sự kiện một lần: Snackbar, navigation và permission

Không phải mọi thứ nên lưu vĩnh viễn trong UI state:

- **State** mô tả điều đang đúng: phiếu đã lưu, form đang lỗi, quyền hiện tại bị từ chối.
- **One-off effect/event** là yêu cầu một hành động: hiện Snackbar, điều hướng, mở picker.

Nếu giữ Boolean **navigateNow=true** rồi không có cơ chế tiêu thụ/xóa, UI dựng lại có thể điều hướng nhiều lần. Ngược lại, nếu một one-off event chỉ phát qua stream không replay và UI chưa quan sát, thông báo có thể bị bỏ lỡ. Phải chọn hợp đồng phù hợp:

1. Điều hướng quan trọng nên xuất phát từ thao tác hoặc state có ý nghĩa và được xử lý nhất quán.
2. Thông báo tạm thời có thể dùng event channel/queue được tiêu thụ có chủ đích.
3. Trạng thái lỗi cần người dùng sửa thường nên nằm trong state, không chỉ là một Toast/Snackbar thoáng qua.
4. Chức năng camera/permission phải xét lifecycle và kết quả callback từ SDK, không chỉ phát dialog khi composable/body được gọi.

## 11. Bất đồng bộ: kết quả cũ không được ghi đè trạng thái mới

Một màn hình tìm kiếm có thể gặp race condition:

~~~text
Người dùng gõ "ABC" -> request A bắt đầu
Người dùng gõ "ABCD" -> request B bắt đầu
Request B trả trước -> UI hiển thị kết quả "ABCD"
Request A trả sau -> nếu không kiểm soát, UI quay lại kết quả "ABC"
~~~

UI khai báo **không tự giải quyết** race condition này. Cần đặt quy tắc ở ViewModel/model:

- Hủy request không còn cần thiết khi có query mới nếu API cho phép.
- Dùng request sequence/version và bỏ qua kết quả không khớp ý định mới nhất.
- Tránh khởi tạo request từ body hoặc từ logic render.
- Khi có dữ liệu cache và mạng, xác định rõ nguồn nào ưu tiên và khi nào dữ liệu cũ chỉ được hiển thị với nhãn phù hợp.

### 11.1. Một mô hình request ID

~~~text
onSearchChanged(query):
    state.query = query
    requestVersion += 1
    version = requestVersion
    async search(query)
        if version != requestVersion:
            bỏ qua kết quả cũ
        else:
            cập nhật state.items hoặc state.error
~~~

Đây là pseudo-code, không chỉ định framework. Trong thực tế cần xét cancellation, timeout, phân trang, retry và test luồng trả kết quả ngược thứ tự.

### 11.2. Optimistic UI phải có khả năng khôi phục

Một số thao tác cho phép cập nhật UI sớm để tăng cảm giác phản hồi, ví dụ đánh dấu sao một mục. Nếu backend thất bại, cần **rollback hoặc đưa vào hàng đợi**, tùy hợp đồng.

Với thao tác **gửi phiếu chính thức**, không nên vẽ “Đã đồng bộ” theo optimistic update nếu nghiệp vụ yêu cầu server xác nhận. Có thể hiển thị **“Đã lưu trên thiết bị / Chờ đồng bộ”** sau khi ghi local thành công.

## 12. Tình huống thực hành: trạng thái phiếu ngoại tuyến

Xây ứng dụng Android/iOS cho kỹ thuật viên kiểm tra thiết bị. Người dùng:

1. Mở phiếu đã tải trước.
2. Điền ghi chú, chọn/chụp ảnh.
3. Lưu nháp khi không có mạng.
4. Bấm Hoàn tất, yêu cầu đồng bộ.
5. App chuyển sang nền rồi process bị kết thúc; sau đó app mở lại.
6. Server có thể nhận phiếu nhưng trả phản hồi thất lạc.

### 12.1. Mô hình state không đánh đồng lưu local và xác nhận server

Một state minh họa:

~~~kotlin
data class InspectionScreenState(
    val draftId: String,
    val deviceCode: String,
    val notes: String,
    val photoIds: List<String>,
    val editingStatus: EditingStatus,
    val syncStatus: SyncStatus,
    val errorMessage: String? = null
)

enum class EditingStatus {
    Dirty, Saving, LocalSaved, SaveFailed
}

enum class SyncStatus {
    NotQueued, Pending, Syncing, Synced, NeedsAuth, Conflict
}
~~~

Tách **editingStatus** và **syncStatus** có ý nghĩa vì một phiếu có thể đã lưu local nhưng chưa được server xác nhận. Cần đặt thêm **invariant**: không cho syncStatus=Synced đối với nội dung đã chỉnh sửa mà chưa được gửi/được xác nhận đúng version. Có thể thêm revision để ràng buộc những trạng thái này.

### 12.2. Trạng thái chuyển theo sự kiện

| Sự kiện | Trạng thái sau xử lý | Side effect | Điều không được tự suy ra |
| --- | --- | --- | --- |
| Người dùng sửa ghi chú | Dirty | Có thể autosave theo chính sách | Dữ liệu đã được ghi DB |
| Nhấn Lưu nháp | Saving | Repository ghi database/tệp | Bấm nút là ghi thành công |
| Repository commit thành công | LocalSaved | Có thể cập nhật metadata | Backend đã nhận |
| Nhấn Hoàn tất offline | LocalSaved + Pending | Ghi outbox và yêu cầu scheduler | Scheduler đã chạy |
| Worker bắt đầu gửi | Syncing | API call và cập nhật trạng thái | Server đã commit |
| Server xác nhận đúng thao tác/version | Synced | Cập nhật DB local | Mọi bản sửa sau đó cũng đã được sync |
| Mất phản hồi sau khi server xử lý | Pending/NeedsReconcile | Retry/idempotency/đối soát | Server chắc chắn chưa nhận |
| Token không hợp lệ | NeedsAuth | Điều hướng/nhắc đăng nhập theo luồng phù hợp | Phải xóa phiếu local |
| Xung đột phiên bản | Conflict | Hiển thị lựa chọn xử lý | Tự ghi đè server được phép |

### 12.3. Sơ đồ luồng dữ liệu cho form ngoại tuyến

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Compose / SwiftUI
    participant VM as ViewModel / State owner
    participant DB as Local repository + Outbox
    participant S as Scheduler / Worker
    participant API as Backend
    U->>UI: Nhập ghi chú
    UI->>VM: NotesChanged
    VM-->>UI: UI state mới = Dirty
    U->>UI: Lưu nháp
    UI->>VM: SaveClicked
    VM->>DB: Ghi phiếu, tham chiếu ảnh
    DB-->>VM: Commit thành công
    VM-->>UI: LocalSaved
    U->>UI: Hoàn tất phiếu
    UI->>VM: SubmitClicked
    VM->>DB: Ghi yêu cầu gửi với operation ID ổn định
    DB-->>VM: Pending
    VM->>S: Yêu cầu thử đồng bộ khi phù hợp
    Note over UI,S: App có thể chuyển nền / process bị kết thúc
    S->>DB: Đọc outbox từ kho bền vững
    S->>API: Gửi kèm operation ID
    alt Backend xác nhận
        API-->>S: Đã chấp nhận
        S->>DB: Ghi Synced theo version
    else Timeout / mất phản hồi
        API-->>S: Không có xác nhận chắc chắn
        S->>DB: Giữ Pending/đối soát
    end
    DB-->>VM: Trạng thái thực khi app hoạt động
    VM-->>UI: Render từ snapshot mới
~~~

**Điểm thiết kế:** UI state được tạo từ repository; repository giữ bản nháp/outbox bền vững; scheduler là cơ hội thực thi, không phải nguồn xác nhận. Mã thao tác ổn định phải được giữ qua process restart và backend cần có cơ chế idempotency hoặc đối soát để tránh tạo phiếu trùng.

### 12.4. Một lời hứa UX đúng mức

Giao diện có thể hiển thị:

- **Chưa lưu thay đổi** khi người dùng đang sửa mà chưa commit.
- **Đang lưu…** khi repository đang ghi.
- **Đã lưu trên thiết bị** sau commit thành công.
- **Chờ đồng bộ** khi yêu cầu còn trong outbox.
- **Đang đồng bộ** khi thực sự có attempt đang diễn ra.
- **Đã đồng bộ** khi server xác nhận đúng nội dung/version.

Không gọi một phiếu **Synced** chỉ vì có Wi-Fi hoặc Android WorkManager/iOS BackgroundTasks đã nhận lịch.

## 13. Validation và form: tránh mâu thuẫn giữa UI và quy tắc nghiệp vụ

Một form thường có **giá trị người dùng nhập**, **lỗi validation**, **trạng thái cho phép bấm**, **trạng thái đang lưu** và **kết quả lưu**.

Nên tách:

- **Validation cục bộ có thể tính nhanh**: trường bắt buộc, giới hạn số ký tự, số ảnh tối đa.
- **Validation từ domain/server**: quyền chỉnh sửa phiếu, trạng thái khóa phiếu, mã thiết bị còn hợp lệ không.
- **Thông báo lỗi hiển thị**: có thể chỉ hiện sau khi người dùng chạm trường hoặc nhấn Lưu, không nhất thiết hiển thị ngay khi form còn trống.

Ví dụ một kiểm tra thuần:

~~~kotlin
data class FormErrors(
    val deviceCode: String? = null,
    val notes: String? = null
)

fun validate(
    deviceCode: String,
    notes: String
): FormErrors {
    return FormErrors(
        deviceCode = if (deviceCode.isBlank()) "Cần chọn thiết bị" else null,
        notes = if (notes.length > 500) "Ghi chú quá dài" else null
    )
}
~~~

Logic này không phụ thuộc Compose/SwiftUI nên có thể unit test trực tiếp. UI dùng kết quả để quyết định thông báo và nút hành động. Khi server từ chối một điều kiện nghiệp vụ mới, state cũng phải biểu diễn lỗi đó thay vì chỉ tạo một Toast rồi quên.

### 13.1. Quyền truy cập cũng là trạng thái

Trước khi mở camera hoặc Photos picker, UI có thể phải xử lý trạng thái:

| Permission state | UI nên biểu diễn |
| --- | --- |
| Chưa quyết định / chưa yêu cầu | Giải thích tại sao cần tính năng và mở API hợp lệ khi người dùng chọn |
| Được cấp hoặc picker trả nội dung được phép | Cho người dùng tiếp tục luồng ảnh |
| Bị từ chối | Thông báo rõ, cho phương án thay thế nếu có |
| Bị thu hồi sau khi dùng | Kiểm tra lại, không dùng giả định cũ |
| Không có phần cứng hoặc API không khả dụng | Hiển thị phương án khác, không crash |

**Tư duy khai báo không thay thế quy trình quyền gốc** của Android hoặc iOS. Permission result phải trở thành sự kiện/state mới, trong khi API xin quyền được kích hoạt bằng một hành động phù hợp, không nằm trong hàm render.

## 14. Vòng đời và phục hồi giao diện

### 14.1. Android

Compose có thể **recompose** nhiều lần trong một Activity còn sống. Activity cũng có thể bị **recreate** do thay đổi cấu hình. Android có thể kết thúc process khi app ở nền.

- **remember**: giữ state theo vòng đời composition tương ứng, không hứa sống qua mọi lần recreation.
- **rememberSaveable**: lưu state nhỏ có thể lưu được qua những đường khôi phục được framework hỗ trợ.
- **ViewModel**: có thể sống qua một số thay đổi cấu hình, nhưng không qua process death.
- **SavedStateHandle**: hỗ trợ lưu tham chiếu/UI state nhỏ qua cơ chế saved state.
- **Room/SQLite/tệp**: dữ liệu nghiệp vụ phải được ghi bền vững.

**Đừng đợi Activity.onDestroy** để lưu phiếu. Callback không được bảo đảm trước mọi lần process bị kết thúc.

### 14.2. iOS

SwiftUI có **@State**, **@Binding**, model quan sát và các cơ chế lưu state scene nhỏ như **@SceneStorage**. Một scene có thể chuyển inactive/background, app có thể bị suspend/terminated mà không nhận callback cuối đủ thời gian để ghi dữ liệu lớn.

- **State/observable model**: phục vụ UI và presentation.
- **SceneStorage**: tham chiếu/trạng thái UI nhỏ có thể phục hồi trong những luồng hệ thống hỗ trợ.
- **SwiftData/Core Data/SQLite/tệp**: nội dung phiếu, ảnh và outbox bền vững.
- **Keychain**: bí mật cần chính sách truy cập phù hợp.

Không dùng SwiftUI body, scenePhase hoặc **applicationWillTerminate** làm điểm lưu duy nhất. Lưu theo mốc nghiệp vụ; callback lifecycle chỉ hỗ trợ bổ sung.

### 14.3. UI đồng bộ trở lại từ nguồn sự thật

Khi ứng dụng mở lại:

~~~text
App/screen được tạo mới
  -> lấy draft ID từ route hoặc saved state nếu còn
  -> hỏi repository xem phiếu có tồn tại không
  -> đọc phiên bản dữ liệu và trạng thái outbox
  -> dựng UI snapshot tương ứng
  -> nếu phù hợp, yêu cầu làm mới/đồng bộ
  -> xử lý kết quả bằng state mới
~~~

Không tự tạo một phiếu mới mỗi lần màn hình được khởi tạo. Phải phân biệt **không có bản nháp**, **có bản nháp** và **có bản nháp nhưng không đọc được**.

## 15. Hiệu năng: recomposition/body evaluation không phải lỗi

Trong UI khai báo, framework có thể đánh giá lại composable hoặc View body nhiều lần. Việc này là một phần của cơ chế cập nhật UI, không phải dấu hiệu ứng dụng sai. Vấn đề nảy sinh khi code dựng UI:

- Làm phép tính nặng không cần thiết mỗi lần.
- Tạo object có tài nguyên lớn và không quản lý vòng đời.
- Gọi network/database hoặc tạo phiếu mới một cách không idempotent.
- Đọc dữ liệu thay đổi không theo dõi được khiến UI cũ không cập nhật.
- Dùng key không ổn định cho danh sách làm mất state của item.

### 15.1. Danh sách và identity

Với danh sách thay đổi thứ tự hoặc phần tử, mỗi item nên có **ID ổn định**:

~~~kotlin
@Composable
fun InspectionList(
    items: List<InspectionRow>
) {
    LazyColumn {
        items(items, key = { row -> row.id }) { row ->
            Text(text = row.title)
        }
    }
}
~~~

Ví dụ giả định đã import API LazyColumn/items/Text và có kiểu InspectionRow phù hợp. Trong SwiftUI, dùng **ForEach** với **Identifiable/id** ổn định:

~~~swift
ForEach(inspections, id: \.id) { inspection in
    Text(inspection.title)
}
~~~

Nếu dùng chỉ số danh sách làm identity trong một danh sách có thể sắp xếp/xóa/chen, UI state của một hàng có thể bị gán nhầm sang hàng khác. Chọn ID phản ánh bản ghi nghiệp vụ.

### 15.2. Tối ưu sau khi xác định nút thắt

Không áp dụng memoization, derivedStateOf hay chia View thành hàng chục phần chỉ vì sợ render lại. Trước tiên xác định:

1. Khi state thay đổi, phần nào được cập nhật?
2. Có phép tính, I/O hoặc cấp phát quá nặng trong phần dựng UI không?
3. Có danh sách thiếu stable key không?
4. Có data class/state thay đổi quá rộng khiến nhiều UI không cần thiết bị cập nhật không?
5. Có thể dùng công cụ profiler, layout inspector hoặc log có kiểm soát để xác nhận không?

**Thiết kế state đúng và không phát side effect từ render thường quan trọng hơn tối ưu vi mô sớm.**

## 16. Kiểm thử UI theo state thay vì phụ thuộc thời điểm

Một lợi ích lớn của UI=f(state) là có thể kiểm thử những tình huống không phụ thuộc backend đang thực sự lỗi hoặc mạng đang yếu. Truyền state giả trực tiếp vào UI và kiểm tra màn hình tương ứng.

### 16.1. Ma trận kiểm thử

| ID | State/điều kiện | Kỳ vọng |
| --- | --- | --- |
| DEC-01 | Loading | Có chỉ báo tải, không đồng thời xuất hiện thông báo “Không có dữ liệu” giả |
| DEC-02 | Empty | Có nội dung rỗng và hành động phù hợp |
| DEC-03 | Loaded với nhiều bản ghi | Hiển thị đúng danh sách và ID ổn định |
| DEC-04 | Error khi còn cache cũ | Chính sách UI xác định rõ là lỗi cập nhật hay mất toàn bộ dữ liệu |
| DEC-05 | Người dùng sửa ghi chú | TextField hiển thị đúng, status chuyển Unsaved |
| DEC-06 | Repository đang lưu | Có Saving, ngăn thao tác gây ghi trùng theo thiết kế |
| DEC-07 | Repository commit thành công | Mới hiển thị LocalSaved |
| DEC-08 | Repository báo thiếu dung lượng | Hiển thị SaveFailed, giữ dữ liệu chưa lưu để thử lại |
| DEC-09 | Network timeout khi đang gửi | Không tự chuyển Synced |
| DEC-10 | Request A trả sau request B | Không ghi đè kết quả mới bằng dữ liệu cũ |
| DEC-11 | Người dùng thu hồi camera permission | Hiển thị nhánh từ chối, không crash |
| DEC-12 | Activity/scene được tạo lại | State UI cần giữ được khôi phục theo hợp đồng |
| DEC-13 | Process bị kết thúc rồi mở lại | Phiếu đã commit vẫn còn từ repository |
| DEC-14 | Server đã nhận nhưng client mất phản hồi | Outbox/idempotency không tạo trùng |
| DEC-15 | Dark mode, chữ lớn, đổi ngôn ngữ | UI mô tả đúng với Environment và vẫn dễ sử dụng |

### 16.2. Test reducer/use case thuần

Nếu tách phần chuyển state khỏi Android/iOS UI toolkit, có thể test đầu vào và đầu ra dễ dàng. Pseudo-code:

~~~text
given:
  state = { notes: "", saveStatus: Saved }
when:
  NotesChanged("Ổ trục có tiếng ồn")
expect:
  state.notes == "Ổ trục có tiếng ồn"
  state.saveStatus == Unsaved

when:
  SaveClicked và repository trả lỗi
expect:
  UI không đánh dấu Saved
  state thể hiện lỗi có thể thử lại
~~~

Đối với Compose/SwiftUI, test UI còn cần kiểm tra **semantics/accessibility**, thao tác bàn phím, lựa chọn focus và phản hồi cho screen reader. Kiểm thử hình ảnh (screenshot) bổ sung nhưng không thay thế test hành vi.

### 16.3. Đừng dùng sleep cố định để “đợi UI”

Test bất đồng bộ dễ flaky nếu luôn chờ một số giây cố định. Tốt hơn là điều khiển fake repository và đợi **trạng thái cụ thể** hoặc công cụ đồng bộ kiểm thử mà framework hỗ trợ. Như vậy, test có thể tái hiện các nhánh Saved/Failed/Timeout mà không phụ thuộc tốc độ máy.

## 17. Những sai lầm phổ biến

**“UI khai báo nghĩa là không cần quản lý state.”** Sai: framework giảm nhu cầu thay đổi View thủ công, nhưng trách nhiệm định nghĩa state, owner và chuyển trạng thái vẫn thuộc ứng dụng.

**“UI=f(state) nghĩa là không có side effect.”** Sai: ứng dụng vẫn gọi API, ghi database và xin quyền; tác động phải đặt ở ranh giới phù hợp, không phát sinh tùy tiện từ hàm dựng UI.

**“Composable hoặc SwiftUI body chỉ được gọi một lần.”** Sai: có thể được chạy lại nhiều lần, không dùng để thực hiện thao tác không idempotent.

**“Càng nhiều Boolean state càng dễ.”** Sai: các tổ hợp không hợp lệ có thể sinh ra; nên dùng mô hình biểu diễn đúng nghiệp vụ và bất biến cần thiết.

**“StateFlow/@Published tự lưu dữ liệu xuống đĩa.”** Sai: đó là cơ chế quan sát state, không thay thế kho bền vững.

**“rememberSaveable/@SceneStorage là database.”** Sai: dùng cho UI state nhỏ theo các điều kiện khôi phục, không phải ảnh và outbox.

**“ViewModel sống qua mọi lần ứng dụng bị kết thúc.”** Sai: khi process bị hệ thống kill, object RAM mất; cần đọc lại repository.

**“Binding nghĩa là dữ liệu được cập nhật ở hai nguồn độc lập.”** Sai: binding nối phần tử UI với owner, không phải hai bản sao cần đồng bộ bằng tay.

**“LaunchedEffect hoặc .task luôn chỉ chạy một lần.”** Sai: vòng đời/key/identity có thể khiến effect chạy lại hoặc bị hủy; side effect cần chịu được điều này.

**“Dữ liệu có mạng là đã đồng bộ.”** Sai: mạng khả dụng và scheduler đã enqueue không phải xác nhận backend.

**“Trạng thái cũ từ request đến sau có thể ghi đè state mới.”** Sai về thiết kế: cần cancellation, version hoặc chính sách quyết định kết quả nào được nhận.

**“Dùng index làm ID item trong danh sách thay đổi thứ tự luôn an toàn.”** Sai: có thể khiến state của item bị gán nhầm.

**“Dark mode, ngôn ngữ và cỡ chữ không liên quan UI state.”** Không chính xác: đây là những giá trị môi trường đầu vào quyết định cách hiển thị; UI phải phản ứng phù hợp.

## 18. Quy trình xây một màn hình khai báo có thể bảo trì

Khi bắt đầu một màn hình mới, thực hiện lần lượt:

1. **Liệt kê những điều UI cần biểu diễn:** loading, content, empty, error, quyền, form dirty/saving/saved, offline/syncing/synced.
2. **Xác định chủ sở hữu dữ liệu:** UI cục bộ, ViewModel/model, repository, backend hay SDK nền tảng.
3. **Thiết kế kiểu state** chỉ chứa dữ liệu cần biểu diễn và tránh các tổ hợp mâu thuẫn.
4. **Liệt kê user events:** đổi trường, bấm lưu, thử lại, chọn ảnh, mở chi tiết.
5. **Xác định nơi đặt side effect:** repository, camera adapter, permission API, scheduler; không đặt trong hàm render.
6. **Định nghĩa các bất biến:** Saved chỉ sau commit, Synced chỉ sau xác nhận, trạng thái mới không bị kết quả cũ ghi đè.
7. **Thiết kế khôi phục:** saved state giữ ID nhỏ, database/tệp giữ dữ liệu thật, app có thể dựng lại màn hình sau process restart.
8. **Viết UI từ state và callback**; tách phần kết nối state với phần hiển thị khi cần preview/test.
9. **Viết test cho từng state và chuyển đổi**, bao gồm lỗi mạng, quyền, dữ liệu cũ, process death và accessibility.
10. **Đo hiệu năng thực tế**, tối ưu những nơi có bằng chứng chậm hoặc render sai.

### 18.1. Checklist trước khi merge

- [ ] Mỗi dữ liệu có một nguồn sự thật được xác định rõ.
- [ ] UI không phụ thuộc vào những lệnh ẩn/hiện View rải rác để giữ tính nhất quán.
- [ ] Logic render không thực hiện upload, ghi tệp hoặc API call có thể lặp vô ý.
- [ ] State phân biệt nội dung đã lưu local và đã được backend xác nhận.
- [ ] Không đánh dấu Saved/Synced trước khi hợp đồng xác nhận thành công.
- [ ] Request cũ không ghi đè state mới khi hoàn tất lệch thứ tự.
- [ ] Phần tử danh sách có ID ổn định; state được cập nhật bằng cơ chế quan sát hợp lệ.
- [ ] Dữ liệu quan trọng tồn tại qua process restart; UI state nhỏ được khôi phục theo khả năng nền tảng.
- [ ] Lỗi permission, thiếu dung lượng, mạng yếu có đường xử lý.
- [ ] Có test loading/empty/error/loaded và thao tác nghiệp vụ chính.

## 19. Bài tập thực hành

### Bài tập 1 — Chuyển UI mệnh lệnh thành UI khai báo

Một màn hình đang có ba lệnh độc lập: **showSpinner()**, **showError()**, **showList()**. Nhiều callback có thể gọi chúng không theo thứ tự, gây trường hợp spinner và error cùng hiện.

Hãy đề xuất kiểu **ListContentState** có những biến thể đủ rõ và mô tả hàm render đối với mỗi biến thể. Nếu danh sách cũ còn hiển thị trong lúc refresh, cần thay đổi mô hình state ra sao?

### Bài tập 2 — Tìm nguồn sự thật

Một ứng dụng có **ViewModel.notes**, **TextField.localNotes**, **repository.savedNotes** và **server.notes**, nhưng khi bấm Lưu thì chỉ cập nhật ViewModel. Hãy chỉ ra rủi ro, phân biệt dữ liệu đang nhập với dữ liệu đã commit và xác định khi nào UI được hiển thị **Đã lưu**.

### Bài tập 3 — Compose state hoisting

Viết composable nhận **value: String** và **onValueChange: (String) -> Unit** để hiển thị ô ghi chú. Một ViewModel sở hữu notes và phát state qua StateFlow. Hãy mô tả cách nối event từ TextField về ViewModel và cách ViewModel đưa snapshot mới tới UI.

### Bài tập 4 — SwiftUI @Binding

Tạo một View con **InspectionNoteField** nhận Binding của String và một View cha sở hữu @State. Khi yêu cầu lưu bền vững xuất hiện, bạn sẽ bổ sung repository/observable model như thế nào để không coi @State là database?

### Bài tập 5 — Side effect bị lặp

Một lập trình viên đặt lời gọi **createInspection()** trực tiếp trong composable body (hoặc SwiftUI body). Mỗi lần state khác thay đổi, một phiếu mới có thể được tạo. Hãy chỉ ra lỗi và thiết kế lại luồng **CreateClicked → handler → repository → result → UI state**.

### Bài tập 6 — Đồng bộ ngoại tuyến

Kỹ thuật viên đã lưu phiếu cục bộ, WorkManager/BGTaskScheduler mới nhận yêu cầu đồng bộ; server nhận phiếu nhưng phản hồi bị mất. Hãy biểu diễn các state và event để UI không nói “Đã đồng bộ” quá sớm. Cần lưu những dữ liệu nào để thử lại sau process death?

### Bài tập 7 — Kết quả bất đồng bộ lệch thứ tự

Người dùng nhập tìm kiếm “AB” và ngay sau đó “ABC”. Request “ABC” kết thúc trước, rồi request “AB” trả kết quả. Thiết kế một cơ chế bảo vệ state và viết ít nhất hai ca test để chứng minh UI không quay về kết quả cũ.

### Bài tập 8 — Chọn phép thử

Hãy đề xuất ma trận test tối thiểu cho màn hình nhập phiếu có: validation, lưu local, đính kèm ảnh, quyền camera bị từ chối, offline và đồng bộ. Phân chia test reducer/unit, Compose/SwiftUI UI test và kiểm thử trên thiết bị thật.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Dùng trạng thái Loading, Empty, Items và Failure thay vì ba lệnh độc lập. Nếu vừa hiện dữ liệu cũ vừa refreshing, tách content khỏi trạng thái refresh để hai trục biểu diễn đúng yêu cầu, nhưng vẫn kiểm soát các tổ hợp bất hợp lệ.

**Bài 2:** Dữ liệu đang nhập ở screen state; repository là nguồn bản nháp đã commit; backend xác nhận bản nghiệp vụ cuối. UI chỉ hiển thị Đã lưu sau repository commit. Tránh TextField.localNotes và ViewModel.notes được cập nhật độc lập không có giao thức.

**Bài 3:** Composable con nhận value và callback; Route thu thập StateFlow theo vòng đời. onValueChange gửi NotesChanged; ViewModel cập nhật snapshot bất biến, Compose vẽ lại từ state mới. Không gọi lưu API trực tiếp từ body.

**Bài 4:** @State của View cha là owner của giá trị cục bộ, @Binding kết nối tới View con. Khi cần dữ liệu bền vững, model/repository quản lý save, lỗi và khôi phục; UI phản ánh kết quả commit, không hứa @State sống qua process death.

**Bài 5:** Render có thể chạy lại; createInspection là side effect phải gắn với user event và có mã thao tác/logic chống lặp phù hợp. Khi repository trả kết quả, cập nhật UI state, không tự tạo bản ghi trong hàm dựng View.

**Bài 6:** Tách LocalSaved, PendingSync, Syncing, Synced và các lỗi. Outbox lưu bản ghi, mã thao tác ổn định và trạng thái, backend hỗ trợ idempotency hoặc đối soát. Chỉ Synced sau xác nhận hợp lệ.

**Bài 7:** Hủy request A hoặc dùng generation ID để bỏ kết quả không khớp truy vấn hiện tại. Test cho phản hồi A sau B và cho lỗi A đến sau khi B thành công; UI phải giữ trạng thái tương ứng B.

**Bài 8:** Unit test validation/reducer/trạng thái Saved; UI test loading/error/empty/form và quyền bị từ chối; integration/device test camera thực, lưu qua process death, dung lượng thấp và background scheduling trong điều kiện Android/iOS phù hợp.

</details>

## Tổng kết

**Tư duy giao diện là hàm của trạng thái** giúp thiết kế UI có thể dự đoán: **sự kiện dẫn tới xử lý, xử lý tạo ra trạng thái mới, còn Compose/SwiftUI biểu diễn trạng thái đó**. Lợi ích không nằm ở việc viết ít câu lệnh ẩn/hiện View, mà ở **một nguồn sự thật rõ ràng, state bất biến theo snapshot, side effect được kiểm soát và khả năng kiểm thử từng tình huống**. Khi phát triển ứng dụng di động có quyền truy cập, lưu trữ ngoại tuyến và công việc nền, cần nhớ rằng state để vẽ UI khác với dữ liệu đã được lưu bền vững hoặc được máy chủ xác nhận. Kết hợp UI khai báo với repository, xử lý lỗi, lifecycle và đồng bộ đúng hợp đồng sẽ giúp sản phẩm Android/iOS nhất quán, dễ mở rộng và đáng tin ngay cả khi mạng hoặc tiến trình bị gián đoạn.
