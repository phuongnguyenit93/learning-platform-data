# So sánh cách thu thập StateFlow theo vòng đời với hủy tác vụ khi rời màn hình SwiftUI

Một ứng dụng sổ tay có màn hình **Chi tiết ghi chú**. Người dùng mở ghi chú N-102, đọc nội dung, bấm **Lưu**, chuyển sang ghi chú N-103, đưa ứng dụng xuống nền rồi quay lại. Trong lúc đó, database có thể đổi, yêu cầu tải ảnh có thể đang chạy, và một thao tác đồng bộ đã lưu trong outbox có thể chưa gửi đến server. Nếu gom mọi việc vào “một coroutine/Task của màn hình” rồi hủy hoặc giữ nó vô thời hạn, ứng dụng dễ gặp một trong hai lỗi: **tiếp tục cập nhật giao diện đã rời khỏi màn hình**, hoặc **hủy nhầm công việc nghiệp vụ cần hoàn tất**.

Android và iOS đều dùng lập trình bất đồng bộ, nhưng hai cơ chế được so sánh trong bài **không tương đương một-một**:

- Trên **Android**, một **StateFlow** nắm trạng thái hiện tại; **collectAsStateWithLifecycle** trong Jetpack Compose hoặc **repeatOnLifecycle** trong Android Views điều khiển *khoảng thời gian UI thu thập* dòng trạng thái, thường theo trạng thái lifecycle của chủ sở hữu giao diện.
- Trên **SwiftUI**, **.task** hoặc **.task(id:)** tạo tác vụ bất đồng bộ gắn với vòng đời và danh tính View; hệ thống có thể **hủy Task** khi View biến mất hoặc giá trị id thay đổi. **Hủy là cooperative**: code và API bên dưới phải hợp tác, kiểm Task cancellation và dọn subscriptions/tài nguyên.
- **StateFlow không tự động hủy mọi công việc trong ViewModel khi UI rời màn hình**; **.task không tự bảo đảm backend hay tác vụ lưu bền vững đã ngừng**. Muốn so sánh đúng, cần tách **producer, collector, owner, state, tác vụ đọc có thể bỏ dở, và tác vụ ghi cần bảo đảm**.

Bài thuộc chương **Sổ tay trên Android và iOS** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi gồm thiết kế, kiểm thử, phát hành ứng dụng native Android/iOS, làm việc với SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền, đồng thời nhận diện lúc nào nên chia sẻ logic qua giải pháp đa nền tảng. Các ví dụ dùng **Kotlin Coroutines/StateFlow, AndroidX Lifecycle, Jetpack Compose, Room** và **Swift concurrency/SwiftUI, AsyncSequence, ObservableObject/Observation**, theo kiến trúc minh họa mang tên **NativeNotes**.

> **Lưu ý về phiên bản:** tên dependency và overload API của AndroidX, Kotlin Coroutines, SwiftUI và Observation thay đổi theo SDK/toolchain. Ví dụ dùng những API phổ biến và có ghi rõ phần giả định, không là project hoàn chỉnh để build ngay. Cần chọn minSdk, targetSdk và iOS deployment target của sản phẩm trước khi tích hợp; đặc biệt **@Observable** yêu cầu nền tảng hỗ trợ Observation, còn ví dụ **@StateObject/@Published** dùng mô hình SwiftUI kết hợp ObservableObject. Không coi các dòng thời gian trong bài là số liệu đo từ thiết bị thực.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Mô tả luồng dữ liệu **database/repository → ViewModel/state holder → UI**, phân biệt nguồn dữ liệu bền vững với state chỉ sống trong RAM.
2. Giải thích **cold Flow, StateFlow, stateIn, SharingStarted.WhileSubscribed** và vì sao **giữ giá trị hiện tại** khác **giữ collector đang hoạt động**.
3. Tạo collector Android an toàn bằng **collectAsStateWithLifecycle**, **viewLifecycleOwner.repeatOnLifecycle** và hiểu lúc nào **viewModelScope** tiếp tục hoạt động.
4. Dùng **SwiftUI .task(id:)** để quan sát dữ liệu theo note ID, giải thích khi nào Task được tạo lại và tại sao **Task.cancel không bảo đảm hủy tức thì**.
5. Xử lý vòng đời **mở ghi chú → rời màn hình → quay lại**, **đổi ID nhanh**, **đưa app xuống nền**, **rotation/window resize** và **process termination** trên hai nền tảng.
6. Thiết kế đúng ranh giới: **đọc/tải preview có thể hủy theo màn hình**, còn **Save, outbox và đồng bộ cần chủ sở hữu bền vững**.
7. Nhận diện race do response đến muộn, collector trùng, Task không có owner, rò listener và state của tài khoản trước được hiển thị lại.
8. Viết test có thể tái hiện việc start/stop collection, Task cancellation, restart, state hồi phục, network error và offline mode.
9. So sánh cách chọn native SDK hay shared domain/repository khi dùng Kotlin Multiplatform hoặc framework đa nền tảng.

## 2. Kiến trúc ứng dụng sổ tay dùng làm ví dụ

NativeNotes có bốn màn hình/chức năng: danh sách ghi chú, chi tiết, chỉnh sửa và trạng thái đồng bộ. Mỗi ghi chú có **localId** ổn định, **serverId** tùy chọn, nội dung và **syncStatus**; khi user nhấn Save, repository ghi ghi chú và operation ID vào storage cục bộ, còn worker/sync coordinator gửi khi đủ điều kiện.

### 2.1. Hợp đồng dữ liệu giả định

~~~text
Note
  localId: "N-102"
  serverId: null hoặc ID do server cấp
  title: "Ghi chú bảo trì"
  body: "Đã kiểm tra máy bơm..."
  revision: 4
  syncStatus: pending | synced | needsAttention
  updatedAt: thời điểm theo chính sách dữ liệu

Outbox
  operationId: "OP-102-4"
  noteLocalId: "N-102"
  action: upsert
  deliveryStatus: pending

UI
  selectedNoteId: "N-102"
  detailState: loading | content | missing | error
~~~

Các ID là **dữ liệu học tập giả định**. Việc note là pending không có nghĩa server chưa từng biết nó; policy và operation ID phải đủ rõ để tránh tạo trùng khi retry.

### 2.2. Sơ đồ nguồn dữ liệu và hai kiểu collection

~~~mermaid
flowchart TD
    DB["SQLite / Room hoặc SQLite / Core Data"] --> REP["NoteRepository.observeNote(id)"]
    REP --> A["Android ViewModel: StateFlow"]
    REP --> I["iOS model: AsyncSequence / observation"]
    A --> AC["Compose collectAsStateWithLifecycle hoặc repeatOnLifecycle"]
    I --> IT["SwiftUI .task(id:) / Task"]
    AC --> UIA["Android NoteDetailScreen"]
    IT --> UII["SwiftUI NoteDetailView"]
    UIA -- "Save intent" --> ACTION["Repository transaction + outbox"]
    UII -- "Save intent" --> ACTION
    ACTION --> DB
    WORK["Worker / sync service có owner riêng"] --> DB
    WORK --> API["Server API"]
~~~

Đây là **sơ đồ trách nhiệm**, không phải cùng một binary Kotlin repository có thể sử dụng trực tiếp trên iOS. Android dùng Flow/StateFlow; iOS có thể quan sát một AsyncSequence/AsyncStream được tạo bởi adapter của Core Data, SwiftData hoặc SQLite. Khi cả hai cùng dùng shared Kotlin Multiplatform repository, vẫn cần bridge tới Swift concurrency và kiểm ownership.

### 2.3. Đặt đúng câu hỏi trước khi viết code

| Câu hỏi | Ví dụ và câu trả lời |
|---|---|
| Dữ liệu có phải tồn tại sau process death? | Body và outbox: **Có**, lưu trong DB/file. |
| Có cần quan sát khi màn hình không hiển thị? | Re-render UI: **Không**; còn sync cần owner riêng. |
| Người xem mới cần trạng thái nào? | Snapshot mới nhất của ghi chú N-102, không phải mọi intermediate event. |
| Nếu đổi từ N-102 sang N-103? | Dừng nguồn chi tiết cũ; không được hiển thị response N-102 đến muộn. |
| Nếu Save được nhấn rồi user nhấn Back? | Kết quả Save phải do repository/owner xử lý, không phụ thuộc collector UI còn sống. |
| Nếu mạng mất? | Đọc ghi chú từ cache/DB, status pending; không báo synced trước ACK. |
| Nếu session đổi tài khoản? | Không để state cache cũ lộ ghi chú ngoài quyền. |

## 3. Phân biệt producer, collector, owner và cancellation

**Producer** tạo hoặc phát dữ liệu. **Collector/subscriber** thu thập để nhận các giá trị. **Owner** quyết định phạm vi sống của producer/collector/Task. **Cancellation** là yêu cầu dừng công việc được quản lý bởi owner; ở cả Kotlin Coroutines và Swift concurrency, code phải hợp tác để dừng đúng.

### 3.1. Hai luồng rất khác nhau

~~~text
[A] UI observation (có thể dừng rồi khởi động lại)

Room / Local Repository ---> Stream of NoteSnapshot
                                  |
                            Android Collector
                                  |
                              UI render

[B] Nghiệp vụ đã ghi (không nên phụ thuộc UI observer)

User Save intent --> Repository transaction --> Note + Outbox
                                                   |
                                              Sync scheduler
                                                   |
                                              Server ACK
                                                   |
                                            Database update
~~~

Dừng **A** không được ngầm hủy **B**. Khi tác vụ B đã được persist trong outbox, một navigation action không được xóa operation khỏi database chỉ vì View biến mất.

### 3.2. Bốn khái niệm dễ nhầm

| Khái niệm | Thực tế | Không nên suy |
|---|---|---|
| StateFlow tồn tại | Có object chứa **value** hiện tại | Có ít nhất một UI collector hoạt động |
| UI lifecycle STOPPED | UI collector có thể bị hủy theo policy | ViewModel hay worker đều bị hủy |
| SwiftUI View biến mất | .task gắn với View có thể bị hủy | Mọi Task từng được tạo từ View đều dừng |
| Task đã bị cancel | Cancellation flag đã được yêu cầu/đặt | API callback/CPU loop đã dừng ngay lập tức |

### 3.3. Một dòng thời gian điển hình

~~~text
T0: Mở màn hình N-102     -> UI bắt đầu observe.
T1: Database phát bản mới -> UI cập nhật "pending".
T2: Chuyển sang N-103     -> observation N-102 không còn cần.
T3: Server ACK cho N-102 -> worker cập nhật DB (không cần UI N-102).
T4: Quay lại N-102        -> UI nhận snapshot mới: "synced".
~~~

Trên Android, **StateFlow có value** giúp collector mới nhận trạng thái gần nhất; với Room + **stateIn/WhileSubscribed**, producer upstream có thể ngừng trong thời gian không có collector và chạy lại sau đó. Trên SwiftUI, **.task** bị hủy và tạo lại theo view identity; nguồn quan sát mới phải đọc được snapshot mới từ repository, **không trông chờ AsyncStream cũ vẫn còn phát**.

## 4. Kotlin Flow/StateFlow trong một màn hình chi tiết

Một repository Android có thể đưa ra API:

~~~kotlin
import kotlinx.coroutines.flow.Flow

data class Note(
    val localId: String,
    val title: String,
    val body: String,
    val syncStatus: String,
)

interface NoteRepository {
    fun observeNote(localId: String): Flow<Note?>

    suspend fun saveDraft(
        localId: String,
        newBody: String,
        operationId: String,
    )
}
~~~

Với Room, observeNote có thể được thực hiện bằng DAO trả **Flow<NoteEntity?>**, rồi repository map sang **Note**. Đây là **cold Flow** khi chưa qua sharing: mỗi lần collect có thể kích hoạt upstream subscription riêng. Một cold Flow phù hợp làm nguồn của ViewModel.

### 4.1. StateFlow giữ trạng thái hiện tại

~~~kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

val mutableStatus = MutableStateFlow("loading")
val status: StateFlow<String> = mutableStatus.asStateFlow()

mutableStatus.value = "pending"
mutableStatus.value = "synced"
~~~

Collector mới đọc được giá trị hiện tại (ví dụ “synced”), nhưng **không được đảm bảo sẽ nhận đầy đủ cả “pending” lẫn “synced” nếu cập nhật nhanh**. StateFlow sử dụng equality-based conflation và biểu diễn **current state**, không phải queue bảo đảm giao từng sự kiện.

### 4.2. Tự cập nhật MutableStateFlow và stateIn không cùng kiểu owner

**MutableStateFlow** có owner chủ động gán value; không cần subscriber để setter thay đổi giá trị. Còn **stateIn** chuyển cold upstream thành StateFlow chia sẻ; **việc chạy upstream** có thể phụ thuộc SharingStarted policy. Đây là khác biệt nền tảng để hiểu tại sao màn hình STOPPED không nhất thiết đồng nghĩa repository hay ViewModel ngừng hoạt động.

### 4.3. Snapshot dữ liệu và một sự kiện Save

Nếu **Note** cập nhật từ pending sang synced, màn hình chỉ cần snapshot mới nhất. Nếu người dùng nhấn **Save** hai lần, không được dùng số lần emission StateFlow để quyết định đã ghi hai lần hay chưa. Lệnh Save phải có **operation ID/idempotency** tại tầng repository và giao diện báo kết quả dựa trên transaction, không dựa một boolean “vừa phát sinh event”.

## 5. Android Lifecycle: CREATED, STARTED, RESUMED, STOPPED, DESTROYED

Android có LifecycleOwner với các trạng thái **INITIALIZED, CREATED, STARTED, RESUMED, DESTROYED**. Các callback như onStop không phải một trạng thái Lifecycle độc lập; khi Activity/Fragment dừng hiển thị, trạng thái lifecycle giảm khỏi STARTED theo quy tắc nền tảng.

### 5.1. Bản đồ gần đúng cho màn hình sổ tay

~~~text
Mở màn hình:
  ON_CREATE -> CREATED
  ON_START  -> STARTED
  ON_RESUME -> RESUMED

Ứng dụng bị che/dừng:
  ON_PAUSE -> quay về STARTED
  ON_STOP  -> quay về CREATED

Mở lại:
  ON_START -> STARTED
  ON_RESUME -> RESUMED

Hủy:
  ON_DESTROY -> DESTROYED
~~~

Đây là **giản đồ**; thứ tự/sự kiện thực tế còn chịu ảnh hưởng task, navigation, multi-window, fragment view lifecycle và process death. **Không viết test bằng cách giả định mọi lần rời màn hình đều chạy y nguyên chuỗi callback này**, đặc biệt khi tiến trình bị kill mà không có callback dọn dẹp cuối.

### 5.2. Tại sao mặc định thu thập ở STARTED?

Nếu một collector chỉ phục vụ render nội dung của View, có thể không cần tiếp tục làm UI work khi lifecycle ở dưới STARTED. Khi màn hình trở lại STARTED, việc thu thập có thể bắt đầu lại và nhận current state. Tuy nhiên, có màn hình cần observer ở RESUMED (ví dụ effect cần tương tác khi thực sự foreground); phải chọn threshold theo yêu cầu chứ không mặc định mọi thứ giống nhau.

### 5.3. ViewModel và Fragment View không sống như nhau

- **ViewModel** sống theo ViewModelStoreOwner, thường qua cấu hình xoay màn hình nếu owner còn tồn tại; nó bị clear khi owner tương ứng bị hủy vĩnh viễn, không phải mỗi lần onStop.
- **Fragment instance** có thể tồn tại sau khi **View** đã onDestroyView. Collector cập nhật binding của View cần theo **viewLifecycleOwner**, không phải lifecycle của Fragment instance.
- **Composable** có vòng đời trong composition; cùng một ViewModel có thể còn tồn tại dù Composable rời composition hoặc không còn được hiển thị.
- **Process death** xóa toàn bộ StateFlow RAM và ViewModel; không thể dùng nó để đảm bảo dữ liệu bền vững.

## 6. Android Compose: collectAsStateWithLifecycle

**collectAsStateWithLifecycle** thu thập StateFlow/Flow như Compose State với nhận biết LifecycleOwner, thường dùng từ AndroidX Lifecycle Runtime Compose. Khi lifecycle đạt **minActiveState** (mặc định thường là STARTED), collection có thể chạy; khi lifecycle xuống thấp hơn ngưỡng, collection tạm ngừng bằng cách hủy active collection; khi lên ngưỡng, có thể bắt đầu lại.

### 6.1. Route chi tiết ghi chú

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteDetailRoute(
    viewModel: NoteDetailViewModel,
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    when (val state = uiState) {
        NoteDetailUiState.Loading -> {
            CircularProgressIndicator()
        }

        NoteDetailUiState.Missing -> {
            Text("Ghi chú không còn tồn tại")
        }

        is NoteDetailUiState.Content -> {
            Column {
                Text(state.note.title)
                Text(state.note.body)
                Text("Đồng bộ: " + state.note.syncStatus)
            }
        }

        is NoteDetailUiState.Failure -> {
            Text(state.message)
        }
    }
}
~~~

Các type **NoteDetailViewModel** và **NoteDetailUiState** được định nghĩa ở mục sau. Trong production, văn bản cần string resources, accessibility semantics, trạng thái offline và thao tác retry. Đoạn này tập trung vào **thời gian thu thập** chứ chưa là màn hình hoàn chỉnh.

### 6.2. Điều collectAsStateWithLifecycle làm và không làm

**Có làm:**

- Tạo Compose State để UI render theo emission.
- Quan sát LifecycleOwner trong composition theo ngưỡng active phù hợp.
- Giảm công việc thu thập để **render UI** khi lifecycle không active.
- Thu thập lại khi owner vào trạng thái active; với StateFlow, current value được cung cấp.

**Không tự làm:**

- Không dừng mọi coroutine trong **viewModelScope**.
- Không rollback những transaction repository đã hoàn tất.
- Không giữ dữ liệu qua process death.
- Không biến StateFlow thành event queue.
- Không tự xử lý mọi navigation effect bị phát lại khi collector restart.
- Không bảo đảm nguồn Room/HTTP chỉ còn một collector nếu từng màn hình tự tạo pipeline riêng.

### 6.3. Anti-pattern: tạo collector trong Composable body

~~~kotlin
@Composable
fun IncorrectNoteDetail(viewModel: NoteDetailViewModel) {
    // Sai về vòng đời: không gọi suspend collect trực tiếp
    // trong thân hàm render hoặc tạo GlobalScope collector.
    //
    // GlobalScope.launch {
    //     viewModel.uiState.collect { render(it) }
    // }
}
~~~

Một Composable có thể **recompose nhiều lần**, và View reference có thể đổi. Việc tạo collector không có owner rõ dễ trùng subscription, rò tài nguyên và làm công việc khi màn hình đã rời đi. Dùng **collectAsStateWithLifecycle** cho data→UI, hoặc một effect như LaunchedEffect khi thật sự cần logic suspend có identity cụ thể.

## 7. Android ViewModel: stateIn và WhileSubscribed

Một pattern phổ biến là **Room Flow (cold)** → map sang **UiState** → **stateIn(viewModelScope, SharingStarted.WhileSubscribed, initialValue)**. ViewModel không nhất thiết tự cập nhật MutableStateFlow cho những dữ liệu đã có nguồn sự thật là Room.

### 7.1. Xây state holder cho ghi chú

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

sealed interface NoteDetailUiState {
    data object Loading : NoteDetailUiState
    data object Missing : NoteDetailUiState

    data class Content(
        val note: Note,
    ) : NoteDetailUiState

    data class Failure(
        val message: String,
    ) : NoteDetailUiState
}

class NoteDetailViewModel(
    savedStateHandle: SavedStateHandle,
    repository: NoteRepository,
) : ViewModel() {
    private val noteId: String =
        checkNotNull(savedStateHandle.get<String>("noteId"))

    val uiState: StateFlow<NoteDetailUiState> =
        repository.observeNote(noteId)
            .map { note ->
                val next: NoteDetailUiState =
                    if (note == null) {
                        NoteDetailUiState.Missing
                    } else {
                        NoteDetailUiState.Content(note)
                    }
                next
            }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(
                    NoteDetailUiState.Failure(
                        "Không đọc được ghi chú"
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    stopTimeoutMillis = 5_000,
                ),
                initialValue = NoteDetailUiState.Loading,
            )
}
~~~

**Điều kiện tích hợp:** navigation phải cung cấp đúng argument **noteId** cho SavedStateHandle, NoteRepository là dependency do DI/factory chuyển vào ViewModel, và Room/Coroutine dependencies cần tương thích. **checkNotNull** ở đây là hợp đồng nội bộ: nếu route thiếu ID, màn hình nên có một đường lỗi điều hướng an toàn trong sản phẩm thật thay vì crash.

### 7.2. Ý nghĩa của ba tham số stateIn

| Tham số | Câu hỏi trả lời | Tác dụng |
|---|---|---|
| **viewModelScope** | Ai sở hữu sharing coroutine? | Khi ViewModel thật sự bị clear, job bị cancel |
| **SharingStarted.WhileSubscribed** | Khi nào upstream bắt đầu/dừng? | Khi có collector; dừng sau timeout nếu không còn |
| **initialValue** | Màn hình render gì khi chưa có emission? | Có Loading trước khi dữ liệu Room phát |

**stopTimeoutMillis=5_000** là ví dụ chính sách, **không phải API bắt buộc chờ 5 giây**. Khoảng đệm này có thể tránh tắt/bật source liên tục khi rotation hoặc chuyển tạm màn hình, nhưng cũng giữ một upstream thêm một khoảng ngắn khi không còn collector. Chọn bằng đo và test.

### 7.3. Trong vòng đời STOPPED, giá trị StateFlow có thể là gì?

~~~text
T0 UI STARTED:
  uiState.value = Content(N-102, pending)

T1 UI STOPPED:
  UI collector được hủy theo lifecycle.
  StateFlow object vẫn thuộc ViewModel.
  WhileSubscribed có thể tiếp tục trong stopTimeout.

T2 Hết timeout, không subscriber:
  upstream Room observation có thể bị dừng.
  uiState.value có thể vẫn giữ snapshot "pending".

T3 Worker ghi N-102 = synced vào Room:
  dữ liệu bền vững đã đổi.
  StateFlow trong RAM có thể còn snapshot cũ khi upstream đang dừng.

T4 UI STARTED lại:
  subscription mới; upstream được thu thập lại.
  Room phát snapshot hiện hành; uiState thành Content(..., synced).
~~~

Như vậy, **StateFlow còn value không chứng minh value luôn “mới nhất từ database” khi không có subscriber**. Trên UI có thể có một khoảng rất ngắn thấy cached value trước khi upstream refresh; nếu dữ liệu nhạy cảm bị đổi quyền, không được render cache cũ trong khoảng chuyển tài khoản. Cần account-scoped owner và trạng thái authorization/loading đủ nghiêm.

### 7.4. Khi nào không chọn WhileSubscribed?

Một source rẻ, quan trọng cần thu liên tục trong thời gian ViewModel sống, hoặc có nhiều consumer ngoài UI có thể cần policy khác. **SharingStarted.Eagerly** bắt đầu sớm, **Lazily** bắt đầu ở subscriber đầu rồi không tự dừng do mất subscriber; mỗi cách có trade-off tài nguyên. Không đổi sang Eagerly chỉ để “giữ mạng sync” — **business sync không nên thuộc Flow UI này**.

### 7.5. ViewModel tự launch công việc vẫn có thể hoạt động khi UI STOPPED

~~~kotlin
viewModelScope.launch {
    val result = repository.loadExpensivePreview(noteId)
    // Công việc này không được tự động hủy chỉ vì
    // collectAsStateWithLifecycle ngừng thu thập.
}
~~~

Mã minh họa. Nếu preview không còn ai cần, cần quản lý job/cancellation theo selected ID hoặc subscription policy rõ. Ngược lại, nếu user đã nhấn Save và tác vụ chưa persist, **viewModelScope có thể bị hủy khi ViewModel bị clear sau pop**. Vì vậy không thể suy “đã launch trong ViewModel nên Save chắc chắn hoàn tất” nếu UI điều hướng rời quá nhanh.

## 8. Android Views: repeatOnLifecycle và viewLifecycleOwner

Với Fragment + RecyclerView/TextView, **repeatOnLifecycle** là pattern được khuyến nghị để thu thập stream theo trạng thái lifecycle. Nó chạy block khi owner đạt ít nhất một trạng thái, hủy block khi xuống dưới ngưỡng, rồi chạy lại khi đủ điều kiện.

### 8.1. Fragment ví dụ

~~~kotlin
import android.os.Bundle
import android.view.View
import android.widget.TextView
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

class NoteDetailFragment : Fragment(R.layout.fragment_note_detail) {
    private val viewModel: NoteDetailViewModel by viewModels()

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?,
    ) {
        super.onViewCreated(view, savedInstanceState)

        val noteText = view.findViewById<TextView>(R.id.note_text)

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                viewModel.uiState.collect { state ->
                    noteText.text = when (state) {
                        NoteDetailUiState.Loading -> "Đang mở..."
                        NoteDetailUiState.Missing -> "Không tìm thấy"
                        is NoteDetailUiState.Content ->
                            state.note.body
                        is NoteDetailUiState.Failure ->
                            state.message
                    }
                }
            }
        }
    }
}
~~~

Mã cần layout/ID **fragment_note_detail/note_text**, ViewModel factory/DI và imports phụ thuộc project. Văn bản nên lấy từ resources cho localization. Đăng ký collector **một lần tại onViewCreated**, gắn với **viewLifecycleOwner** để khi Fragment View bị phá hủy không còn collector giữ tham chiếu TextView cũ.

### 8.2. Vì sao không thu thập trực tiếp từ launch khi View chỉ STOPPED?

~~~kotlin
// Anti-pattern có thể vẫn collect khi View đã STOPPED:
viewLifecycleOwner.lifecycleScope.launch {
    viewModel.uiState.collect { state ->
        render(state)
    }
}
~~~

**lifecycleScope** tự hủy khi owner DESTROYED, nhưng **không tự tạm dừng collection khi STOPPED**. Nếu cần tiết kiệm UI work ở STOPPED, dùng repeatOnLifecycle hoặc một cơ chế lifecycle-aware tương đương. Đây là khác biệt quan trọng giữa **hủy lúc DESTROYED** và **start/stop theo STARTED**.

### 8.3. Có hai collector trong cùng block?

~~~kotlin
viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
    launch {
        viewModel.uiState.collect { updateNoteUi(it) }
    }
    launch {
        viewModel.syncUiState.collect { updateSyncBadge(it) }
    }
}
~~~

Đoạn này là **khung logic** trong lifecycleScope coroutine có owner đúng; updateNoteUi/updateSyncBadge là functions của Fragment. Hai **launch** là child coroutines được hủy khi repeatOnLifecycle block rời vùng active. Nếu viết hai **collect** vô hạn tuần tự, collect thứ hai sẽ không chạy.

### 8.4. Khi lifecycle quay lại STARTED có bị đăng ký thêm collector không?

**repeatOnLifecycle** dùng một block được gọi lại với cancellation giữa các phiên active; nó không có nghĩa luôn giữ nhiều bản chạy song song của cùng block. Tuy vậy, nếu bạn đặt **một lời gọi lifecycleScope.launch { repeatOnLifecycle... } mới ở mỗi onStart**, bạn có thể tích lũy nhiều repeaters. Hãy đăng ký pattern đúng một lần theo owner (onCreate/onViewCreated) và kiểm số active collectors trong test.

### 8.5. Cẩn thận Android navigation/back stack

Khi một Destination Compose/Fragment đi vào back stack, lifecycle của NavBackStackEntry và View có thể thay đổi; **ViewModel có thể còn tồn tại** để bảo toàn state và scroll. Khi destination bị pop vĩnh viễn, ViewModelStoreOwner tương ứng có thể clear. Không giả định chỉ từ việc user nhìn thấy trang khác rằng scope ViewModel đã hủy, và cũng không mặc định tất cả worker jobs dừng.

## 9. Android: LaunchedEffect và DisposableEffect có giống SwiftUI .task không?

Trong Compose, **LaunchedEffect(key)** khởi chạy coroutine khi Composable vào composition; nó hủy/relaunch coroutine khi key thay đổi và hủy khi effect rời composition. Đây là cơ chế có nét tương tự với SwiftUI **.task(id:)** theo view identity, **nhưng không giống collectAsStateWithLifecycle về ngưỡng STARTED/STOPPED**.

### 9.1. Ví dụ preview có thể bỏ dở

~~~kotlin
@Composable
fun NotePreview(
    noteId: String,
    previewService: PreviewService,
) {
    var preview by remember(noteId) {
        mutableStateOf<String?>(null)
    }

    LaunchedEffect(noteId) {
        preview = null
        preview = previewService.fetchPreview(noteId)
    }

    Text(preview ?: "Đang tải bản xem trước...")
}
~~~

Mã cần imports Compose **remember, mutableStateOf, LaunchedEffect, Text** và interface PreviewService. Khi **noteId đổi** hoặc Composable rời composition, LaunchedEffect coroutine cũ bị cancel. Nếu fetchPreview là suspend function hợp tác cancellation, nó có thể ngừng kịp thời; nếu wrapper network callback bỏ qua cancellation, kết quả cũ vẫn có thể tới lớp ngoài và cần guard danh tính.

### 9.2. DisposableEffect để gỡ callback

~~~kotlin
@Composable
fun NoteConnectivityIndicator(
    monitor: ConnectivityMonitor,
) {
    DisposableEffect(monitor) {
        val handle = monitor.registerListener()
        onDispose {
            handle.unregister()
        }
    }
}
~~~

Đây là pattern lifecycle của **composition** cho callback, không mặc nhiên chỉ hoạt động khi Activity STARTED. Nếu chỉ muốn quan sát khi STARTED, kết hợp lifecycle-aware source/collection hoặc owner thích hợp. Việc gỡ listener nên test được bằng fake monitor.

### 9.3. Bảng phân biệt ba cơ chế Android

| Cơ chế | Owner chính | Khi nào dừng? | Mục đích thường gặp |
|---|---|---|---|
| **collectAsStateWithLifecycle** | Composable + LifecycleOwner | Tạm dừng/restart collection theo minActiveState; rời composition cũng kết thúc | Thu thập state để render |
| **repeatOnLifecycle** | LifecycleOwner + scope của caller | Hủy/relaunch block theo ngưỡng lifecycle | Android Views, nhiều collectors |
| **LaunchedEffect(key)** | Composition và key | Rời composition hoặc key đổi | Tác vụ UI/preview/effect tied to composable |
| **viewModelScope** | ViewModel | ViewModel cleared | State holder work, không phải UI visibility gate |
| **WorkManager** | OS-scheduled durable work request | Theo constraints/OS policy, không theo lifecycle View | Đồng bộ cần survive app exit theo chính sách |

Không dùng **LaunchedEffect** để thực thi một lệnh POST tạo bản ghi từ mỗi lần state Content được phát. Effect có thể chạy lại khi identity thay đổi; nghiệp vụ phải có owner và idempotency.

## 10. SwiftUI: View identity, lifecycle và .task(id:)

SwiftUI mô tả UI khai báo: giá trị View có thể được tạo lại thường xuyên, nhưng **identity của View trong cây render** quyết định state wrappers và những tác vụ gắn với View được duy trì hay tái tạo. **.task** là modifier gắn một tác vụ bất đồng bộ với View, **.task(id:)** còn yêu cầu tái tạo Task khi giá trị **id (Equatable)** thay đổi.

### 10.1. .task là nơi bắt đầu tác vụ quan sát theo màn hình

~~~swift
import SwiftUI

struct SimpleNoteView: View {
    let noteID: String
    let repository: any NoteReading

    @State private var title = "Đang mở..."

    var body: some View {
        Text(title)
            .task(id: noteID) {
                do {
                    let note = try await repository.loadNote(
                        id: noteID
                    )
                    try Task.checkCancellation()
                    title = note.title
                } catch is CancellationError {
                    // Chuyển màn hình/đổi ID: không báo lỗi.
                } catch {
                    if !Task.isCancelled {
                        title = "Không tải được ghi chú"
                    }
                }
            }
    }
}
~~~

**NoteReading** là protocol giả định có method **func loadNote(id: String) async throws -> NoteSnapshot**. Với SwiftUI hiện đại, body updates và state mutation cần tuân thủ actor isolation/MainActor theo toolchain; repo có thể chạy async ở context thích hợp. Đoạn này minh họa *one-shot load*, chưa phải stream liên tục.

### 10.2. Khi user đổi noteID

~~~text
T0: View noteID=N-102
    .task(id: "N-102") chạy load N-102.

T1: noteID đổi thành N-103 trong cùng view identity
    SwiftUI yêu cầu hủy Task trước và chạy Task mới cho N-103.

T2: Request cũ N-102 về chậm
    Task.checkCancellation() / kiểm ID phải ngăn ghi title N-102.

T3: Request N-103 hoàn tất
    UI hiển thị title N-103.
~~~

Hủy Task là **tín hiệu**, không chứng minh URLSession/custom callback sẽ dừng tức thì. Nếu code có unstructured Task con hoặc callback không tham gia cancellation, vẫn phải có identity/generation guard trước khi commit state.

### 10.3. .task không phải onAppear + Task tự tạo

~~~swift
// Anti-pattern minh họa:
.onAppear {
    Task {
        await model.observe(noteID)
    }
}
~~~

Task tạo ra thủ công như vậy **không được .task modifier tự quản lý**, và nếu không lưu handle/cancel đúng, nó có thể tiếp tục sau onDisappear. **onAppear** có thể chạy nhiều lần; tạo một Task mới mỗi lần khiến duplicate subscriptions. Dùng **.task(id:)** khi công việc gắn với identity/view, hoặc chủ động giữ/cancel Task handle trong owner có hợp đồng rõ.

### 10.4. .onDisappear có bảo đảm sẽ chạy trước mọi app exit không?

Không. SwiftUI view lifecycle không phải cơ chế commit/rollback nghiệp vụ, và process có thể bị hệ điều hành kết thúc không có thời gian cleanup UI. **onDisappear không phải lời hứa** rằng tác vụ upload sẽ được hoàn thành, callback được gọi trên mọi trường hợp, hoặc database được ghi bền vững. Tác vụ quan trọng phải có thiết kế repository/outbox/background scheduler thích hợp.

### 10.5. View biến mất không đồng nghĩa state holder bị hủy cùng lúc

**@StateObject** có thể được SwiftUI giữ theo identity của View, **@ObservedObject** do owner bên ngoài cung cấp, còn **@Observable** thuộc mô hình Observation mới. Một View có thể rời UI, task bị cancel nhưng model object còn được owner khác giữ; hoặc view identity được thay và model mới được tạo. Đừng suy một đối tượng ObservableObject còn sống thì Task UI vẫn đang collect, cũng đừng suy Task bị cancel thì Model/DB bị xóa.

## 11. Swift concurrency: cancellation là hợp tác

Khi Task bị hủy, Swift concurrency đặt trạng thái cancellation. Các hàm như **Task.checkCancellation()** có thể throw CancellationError; **Task.isCancelled** cho phép kiểm khi đang chạy. Những API suspend hiểu cancellation có thể xử lý dừng; nhưng CPU loop không check hoặc callback ngoài hệ thống Task sẽ không tự ngừng.

### 11.1. Một tác vụ có check cancellation

~~~swift
import Foundation

func buildPreview(
    note: String
) async throws -> String {
    var result = ""

    for line in note.split(separator: "\n") {
        try Task.checkCancellation()

        // Mô phỏng bước xử lý.
        result += String(line)
        await Task.yield()
    }

    return result
}
~~~

**Task.yield()** nhường cơ hội cho scheduler, nhưng không thay thế check cancellation hoặc bảo đảm tác vụ được hủy. Với dữ liệu lớn, đặt kiểm định kỳ phù hợp chi phí; với API callback, wrapper phải truyền cancellation tới underlying operation.

### 11.2. Error do cancel không phải lỗi tải dữ liệu

~~~swift
do {
    try await model.load(noteID)
} catch is CancellationError {
    // Màn hình đổi/biến mất: thường không hiện banner.
} catch {
    // Lỗi thật: network, decode, permission...
}
~~~

Không biến một lần cancel chủ động thành toast “Không tải được” khi người dùng chỉ mở một ghi chú khác. Tương tự Kotlin **CancellationException** cần được rethrow ở Flow.catch và coroutine error boundary để không phá structured cancellation.

### 11.3. Không “fire-and-forget” bằng Task.detached cho mọi việc

**Task.detached** tách khỏi actor/context/structured relationship theo cách có chủ đích; nếu không quản lý handle, dữ liệu và permission, nó có thể làm công việc ngoài vòng đời mong muốn. Nó **không tự biến việc ghi dữ liệu thành durable background work**, không bảo đảm tiếp tục khi process bị kết thúc. Trong ứng dụng ghi chú, dùng detached chỉ khi thực sự cần independent execution và đã thiết kế owner/cancellation/cleanup, không để né .task hủy.

## 12. SwiftUI model quan sát AsyncSequence

Trên iOS, một repository có thể phát các snapshot theo **AsyncSequence**, ví dụ **AsyncThrowingStream** được tạo từ sự kiện thay đổi trong SQLite/Core Data, hoặc một API stream phù hợp. Không được tự suy rằng AsyncStream có cùng replay/equality semantics với StateFlow: những điều đó phụ thuộc **repository implementation**.

### 12.1. Định nghĩa nguồn và state

~~~swift
import Foundation

struct NoteSnapshot: Identifiable, Sendable, Equatable {
    let id: String
    let title: String
    let body: String
    let syncStatus: String
}

protocol NoteObserving: Sendable {
    func observeNote(
        id: String
    ) -> AsyncThrowingStream<NoteSnapshot?, Error>
}

enum NoteDetailState {
    case loading
    case missing
    case content(NoteSnapshot)
    case failed(String)
}
~~~

Đây là **hợp đồng ví dụ**: repo observeNote phải có ý nghĩa rõ là stream phát **snapshot hiện tại trước**, rồi phát các thay đổi; cần chú ý completion, error, buffering và subscription cleanup. Nếu stream chỉ phát *delta events* mà không phát current snapshot, model mới không tự biết note mới nhất. Với actor/database abstraction, factory stream có thể mang chữ ký async tùy kiến trúc thực.

### 12.2. Model cập nhật trên MainActor

~~~swift
import Combine
import Foundation

@MainActor
final class NoteDetailModel: ObservableObject {
    @Published private(set) var state: NoteDetailState = .loading

    private let repository: any NoteObserving

    init(repository: any NoteObserving) {
        self.repository = repository
    }

    func observe(noteID: String) async {
        state = .loading

        do {
            let stream = repository.observeNote(id: noteID)

            for try await note in stream {
                try Task.checkCancellation()

                if let note {
                    state = .content(note)
                } else {
                    state = .missing
                }
            }
        } catch is CancellationError {
            return
        } catch {
            if !Task.isCancelled {
                state = .failed("Không đọc được ghi chú")
            }
        }
    }
}
~~~

**@MainActor** bảo vệ state được dùng để render SwiftUI. Nó không bảo đảm stream implementation không phát dữ liệu nhạy cảm từ tài khoản khác, và không ngăn việc response cũ đến sau nếu cancellation/identity được xử lý sai. Dữ liệu cần được kiểm theo user/session scope ở repository và query. Production có thể dùng **@Observable** thay ObservableObject trên nền tảng hỗ trợ, nhưng cách sở hữu Task và cancellation vẫn phải được thiết kế tương đương.

### 12.3. SwiftUI View sở hữu model và .task(id:)

~~~swift
import SwiftUI

struct NoteDetailScreen: View {
    let noteID: String

    @StateObject private var model: NoteDetailModel

    init(
        noteID: String,
        repository: any NoteObserving
    ) {
        self.noteID = noteID
        _model = StateObject(
            wrappedValue: NoteDetailModel(
                repository: repository
            )
        )
    }

    var body: some View {
        Group {
            switch model.state {
            case .loading:
                ProgressView("Đang mở ghi chú...")

            case .missing:
                Text("Không tìm thấy ghi chú")

            case .content(let note):
                VStack(alignment: .leading) {
                    Text(note.title).font(.headline)
                    Text(note.body)
                    Text("Đồng bộ: " + note.syncStatus)
                }

            case .failed(let message):
                Text(message)
            }
        }
        .task(id: noteID) {
            await model.observe(noteID: noteID)
        }
    }
}
~~~

**Điều kiện tích hợp:** NoteDetailModel cần được khởi tạo trong View identity phù hợp; nếu **repository/account identity** thay đổi nhưng View được giữ identity cũ, StateObject có thể giữ repository cũ. Để tránh cross-account exposure, quản lý model theo account scope hoặc thay identity của parent/owner khi session đổi, đồng thời chặn render dữ liệu cũ ngay khi quyền bị thay đổi.

### 12.4. Phân biệt SwiftUI @StateObject, @ObservedObject và .task

| Cơ chế | Giữ gì? | Có tự cancel Task khi View biến mất? |
|---|---|---|
| **@StateObject** | Sở hữu ObservableObject theo identity View | Không phải bộ quản lý mọi Task của model |
| **@ObservedObject** | Quan sát object do owner khác cung cấp | Không tự cancel công việc trong object |
| **@Observable** | Cơ chế Observation cho state model trên OS hỗ trợ | Không biến Task độc lập thành view-scoped |
| **.task(id:)** | Tác vụ bất đồng bộ gắn với View và id | Framework yêu cầu cancel khi view rời/ id đổi |
| **Task handle do model giữ** | Công việc do model quản lý rõ ràng | Phải tự chọn lúc cancel và cleanup |

**Điểm so sánh đúng:** Android **collectAsStateWithLifecycle** là cơ chế render-StateFlow theo LifecycleOwner và ngưỡng active; SwiftUI **.task(id:)** là cơ chế sở hữu tác vụ theo View identity. Khi muốn “giống Android STARTED/STOPPED” trên SwiftUI, phải bổ sung **scenePhase/visibility policy** nếu yêu cầu sản phẩm đòi dừng khi background — chỉ có .task không mô phỏng đầy đủ các trạng thái Android.

## 13. Scene phase trên iOS khác LifecycleOwner của Android

SwiftUI cung cấp **scenePhase** để mô tả trạng thái của scene như **active, inactive, background**. Đây là một tín hiệu về vòng đời scene/app, **không phải một bản sao của Android Activity/Fragment lifecycle**, và không tự mô tả chính xác một View chi tiết đang nằm ở đâu trong NavigationStack.

### 13.1. Hai loại chuyển trạng thái khác nhau

~~~text
Trường hợp A — SwiftUI navigation:
  NoteDetail N-102 rời cây View
    -> .task của NoteDetail bị yêu cầu cancel
    -> Scene có thể vẫn active (app đang ở foreground)

Trường hợp B — iPhone chuyển app xuống nền:
  Scene: active -> inactive -> background
    -> View có thể vẫn thuộc cây UI
    -> không được suy rằng mọi .task đều tự cancel chỉ vì background

Trường hợp C — Android:
  LifecycleOwner: STARTED -> CREATED (ON_STOP)
    -> collectAsStateWithLifecycle tạm dừng collect theo minActiveState
    -> ViewModel và repository vẫn có thể tồn tại
~~~

Trạng thái thực tế phụ thuộc navigation, scene management, đa cửa sổ và OS. Không viết một phép ánh xạ cứng kiểu **Android ON_STOP = SwiftUI .onDisappear = SwiftUI scenePhase.background**.

### 13.2. Chủ động dừng observation khi scene không active

Nếu sản phẩm cần dừng **truy vấn đọc tốn tài nguyên** khi scene không active, có thể đưa trạng thái scene vào identity của .task:

~~~swift
import SwiftUI

private struct NoteObservationKey: Equatable {
    let noteID: String
    let sceneIsActive: Bool
}

struct SceneAwareNoteScreen: View {
    let noteID: String

    @Environment(\.scenePhase)
    private var scenePhase

    @StateObject
    private var model: NoteDetailModel

    init(noteID: String, repository: any NoteObserving) {
        self.noteID = noteID
        _model = StateObject(
            wrappedValue: NoteDetailModel(
                repository: repository
            )
        )
    }

    var body: some View {
        Text("Chi tiết ghi chú")
            .task(
                id: NoteObservationKey(
                    noteID: noteID,
                    sceneIsActive: scenePhase == .active
                )
            ) {
                guard scenePhase == .active else {
                    return
                }

                await model.observe(noteID: noteID)
            }
    }
}
~~~

Đây là **một chính sách ví dụ**: khi scenePhase đổi từ active sang inactive/background, key đổi khiến Task đang observe bị yêu cầu cancel; khi active trở lại, Task mới bắt đầu. Không áp dụng máy móc cho mọi màn hình: nếu cần cập nhật qua cửa sổ/scene chưa active hoặc cần xử lý một luồng nghiệp vụ có background entitlement, chọn owner khác. Trong sản phẩm thật, có thể chọn **.active** hoặc chính sách khác theo UX, quyền và tài nguyên.

### 13.3. iPad multi-window và Android multi-window

Một ứng dụng có thể có nhiều scene/cửa sổ. Nếu hai cửa sổ cùng mở N-102:

- Mỗi View có thể có **Task/collector riêng** nếu không dùng nguồn chia sẻ.
- Mỗi scene có **scenePhase** riêng; đừng dùng một flag “app foreground” toàn cục thay quyền sở hữu của từng cửa sổ.
- Tầng repository có thể chia sẻ query cache nếu thiết kế cho nhiều readers; database phải xử lý transactions/observers an toàn.
- Một scene rời màn hình **không được hủy sync nghiệp vụ** đang phục vụ scene khác hoặc user.
- Tương tự, nhiều Activity/Fragment Android không nên dùng một GlobalScope vô chủ chỉ để tránh nhiều subscriptions.

### 13.4. Hệ điều hành có thể kết thúc process mà không chạy cleanup mong đợi

App có thể bị kill vì memory, crash, force-stop hoặc những điều kiện khác. Không thiết kế tính bền vững bằng cách đợi **onStop, onDisappear, deinit hoặc onTermination** rồi mới lưu phần dữ liệu quan trọng. Chúng giúp cleanup runtime, nhưng **dữ liệu nghiệp vụ phải commit trước khi báo thành công**.

## 14. Cleanup upstream: callbackFlow và AsyncStream

Nếu repository quan sát một nguồn callback, hủy collector/Task chỉ thật sự tiết kiệm tài nguyên nếu **adapter gỡ listener**. Mức độ quan trọng: nếu người dùng mở/đóng N-102 mười lần mà vẫn còn mười listeners, ứng dụng có thể tiếp tục đọc DB/nhận sensor update dù không ai nhìn màn hình.

### 14.1. Android callbackFlow có awaitClose

Giả định một nguồn dữ liệu có API callback:

~~~kotlin
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow

interface NoteListenerHandle {
    fun dispose()
}

interface NoteChangeSource {
    fun subscribe(
        noteId: String,
        onChange: (Note?) -> Unit,
    ): NoteListenerHandle
}

fun observeCallbackNotes(
    source: NoteChangeSource,
    noteId: String,
): Flow<Note?> = callbackFlow {
    val handle = source.subscribe(noteId) { note ->
        trySend(note)
    }

    awaitClose {
        handle.dispose()
    }
}
~~~

**callbackFlow** tạo channel cho callback ngoài coroutine; **awaitClose** là nơi cleanup khi producer/collection bị cancel hoặc đóng. **trySend** có kết quả; app có thể cần chính sách buffer/overflow tùy tần suất update. Code giả định source.subscribe được phép gọi trên thread/context hiện tại; API thật có thể yêu cầu main thread hoặc queue riêng. Khi có nhiều collectors trên cold callbackFlow, mỗi collector có thể đăng ký listener mới.

### 14.2. iOS AsyncStream cần onTermination khi bridge callback

Đường tương ứng trên Swift có thể như sau (mã **sơ đồ adapter**, không ràng buộc vào một API Core Data cụ thể):

~~~swift
import Foundation

protocol NoteSubscription: Sendable {
    func cancel()
}

protocol CallbackNoteSource: Sendable {
    func subscribe(
        id: String,
        onChange: @escaping @Sendable (NoteSnapshot?) -> Void
    ) -> any NoteSubscription
}

struct CallbackNoteRepository: Sendable {
    let source: any CallbackNoteSource

    func observe(id: String) -> AsyncStream<NoteSnapshot?> {
        AsyncStream { continuation in
            let subscription = source.subscribe(id: id) { note in
                continuation.yield(note)
            }

            continuation.onTermination = { @Sendable _ in
                subscription.cancel()
            }
        }
    }
}
~~~

**Điều kiện rất quan trọng:** contract **NoteSubscription: Sendable** phải thực sự triển khai cancel một cách thread-safe/idempotent. Nếu underlying Core Data context hoặc listener chỉ cho phép unsubscribe ở một actor/queue cụ thể, triển khai subscription phải tự dispatch tới actor/queue đó; không tự gọi API không Sendable trên arbitrary thread. Đây là adapter minh họa với data model Sendable; chưa bao gồm initial snapshot, close(error), buffer policy, stream termination khi repository bị xóa hoặc multiple subscribers.

### 14.3. Khi nguồn callback không tự phát current value

Một callback source chỉ phát sự kiện thay đổi mới **không mặc định phát snapshot lúc subscribe**. Nếu màn hình N-102 mở lần đầu mà chưa có thay đổi, UI có thể mắc ở Loading. Repository nên định nghĩa rõ:

~~~text
observeNote(id):
  - đăng ký listener / transaction snapshot theo protocol nguồn
  - cung cấp current snapshot ngay hoặc theo hợp đồng
  - tiếp tục phát update khi DB đổi
  - cleanup khi subscription bị cancel
~~~

**Có một race khó:** nếu đọc snapshot trước rồi đăng ký listener, dữ liệu có thể đổi giữa hai bước và bị bỏ lỡ. Cần dùng cơ chế quan sát/transaction/notification của database để đảm bảo một đường nhận consistent state, hoặc thiết kế read-recheck/reconciliation. **StateFlow có value** ở Android đã giải quyết việc người subscribe mới có current state của *state holder*, nhưng vẫn cần source repository đảm bảo value đúng/không lộ tài khoản.

### 14.4. Tránh rò listeners bằng đếm subscription

~~~text
Test setup:
  Fake source tracks activeSubscriptions.

Open N-102:
  activeSubscriptions = 1.

Navigate away:
  sau cancellation/cleanup, activeSubscriptions = 0.

Open N-102 again:
  activeSubscriptions = 1, không phải 2.

Switch N-102 -> N-103:
  source N-102 = 0, source N-103 = 1.

End:
  activeSubscriptions = 0.
~~~

Các con số là **expected của test với một màn hình và một collector**, không phải metrics của mọi app: một repository shared source có thể giữ một listener theo cache policy ngay cả khi tạm không có UI subscriber. Khi kiểm shared source, xác định rõ owner và timeout (ví dụ WhileSubscribed 5 giây) rồi chờ đúng theo scheduler ảo thay vì khẳng định phải bằng 0 tức thì.

## 15. So sánh trực tiếp: bảng hành vi theo thời gian

Hai nền tảng khác nhau về API nhưng có thể được kiểm bằng **cùng một contract của màn hình**.

### 15.1. Bảng đối chiếu

| Tình huống | Android StateFlow + Lifecycle | SwiftUI .task(id:) + AsyncSequence |
|---|---|---|
| Màn hình vừa xuất hiện | Collector bắt đầu khi lifecycle đạt threshold; StateFlow có initial/current value | .task bắt đầu với View identity; repository phải phát snapshot đầu nếu là stream |
| Database cập nhật khi đang xem | Flow phát; UI collect và render | AsyncSequence phát; model cập nhật state trên MainActor |
| UI ngừng hiển thị tạm | Collector dừng nếu dưới minActiveState | View .task bị cancel khi View rời; scene background cần policy riêng |
| Quay lại màn hình | Collector được tạo lại; StateFlow cung cấp value rồi upstream có thể refresh | .task mới; repository cần đọc lại state từ DB/cache |
| Đổi note ID | ViewModel/destination owner hoặc Flow flatMapLatest phải đổi source đúng ID | .task(id:) hủy Task cũ, tạo mới theo ID; guard response cũ |
| Rotation/recreation | ViewModel có thể sống qua config change; collector View được tạo lại | View identity/state ownership có quy tắc SwiftUI riêng; không quy đổi 1:1 từ rotation |
| View bị pop vĩnh viễn | ViewModel có thể bị clear theo NavBackStackEntry/owner; scope bị hủy | Task gắn View bị yêu cầu cancel; model có thể còn được owner khác giữ |
| App vào background | Lifecycle owner có thể xuống dưới STARTED, collector dừng | ScenePhase thay đổi; .task không phải thay thế lifecycle threshold |
| Process death | StateFlow/ViewModel mất; Room/outbox phải khôi phục | Task/model RAM mất; Core Data/SQLite/outbox phải khôi phục |
| Lỗi khi observe | Flow.catch/UiState Failure, rethrow CancellationException | catch CancellationError riêng; error state nếu lỗi thật |
| Chia sẻ upstream | stateIn/shareIn với scope và SharingStarted | Repository/actor/publisher có ownership và replay policy riêng |
| Lưu phiếu khi rời màn hình | Không dựa UI collector; transaction/WorkManager | Không dựa .task; transaction/background scheduling theo OS |
| Kiểm rò tài nguyên | Đếm active collectors/listeners, test lifecycle start/stop | Đếm active Tasks/stream subscriptions, check onTermination |

### 15.2. Không có ánh xạ API nào là hoàn toàn 1:1

Sai:

~~~text
StateFlow = AsyncStream
repeatOnLifecycle = .task
viewModelScope = @StateObject
WorkManager = Task.detached
~~~

Đúng hơn:

~~~text
StateFlow:
  Một hợp đồng current state và hot observation của Kotlin.

AsyncStream:
  Một loại AsyncSequence; replay/current value phụ thuộc producer.

repeatOnLifecycle:
  Kiểm soát block dựa ngưỡng LifecycleOwner.

.task(id:):
  Sở hữu một Task theo View identity và Equatable id.

viewModelScope:
  CoroutineScope do ViewModelStoreOwner quản lý.

@StateObject:
  Cách SwiftUI sở hữu object state theo View identity.

WorkManager / BGTaskScheduler:
  Những cơ chế OS-scheduled work với ràng buộc/độ tin cậy riêng,
  không thể thay bằng in-memory Task tùy ý.
~~~

Đặc biệt, **SwiftUI Task có thể đang chạy ngay cả khi state model không đổi**; và **StateFlow có thể tồn tại dù không có collector**. So sánh phải dựa vào **behavior và owner**, không phải đặt hai tên API cạnh nhau.

## 16. Đổi ghi chú rất nhanh: hủy và response đến muộn

Đây là tình huống thường lộ bug trên hai nền tảng: user chạm N-102, request đọc nội dung/preview bắt đầu; 30 ms sau họ chạm N-103; response N-103 về sớm, rồi response N-102 về muộn.

### 16.1. Dòng thời gian

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Detail UI
    participant R as Repository
    U->>UI: Chọn N-102
    UI->>R: Observe/Fetch N-102, gen=7
    U->>UI: Chọn N-103
    UI->>UI: Hủy gen=7, tạo gen=8
    UI->>R: Observe/Fetch N-103, gen=8
    R-->>UI: N-103 trả về trước
    UI->>UI: Nhận gen=8, render N-103
    R-->>UI: N-102 trả về muộn
    UI->>UI: Từ chối gen=7, không render N-102
~~~

Hủy request cũ là điều nên làm để tiết kiệm tài nguyên, **nhưng correctness đòi thêm kiểm identity** nếu callback cũ còn đường commit vào state.

### 16.2. Android: switch source theo ID bằng flatMapLatest

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest

@OptIn(ExperimentalCoroutinesApi::class)
fun selectedNoteStream(
    selectedId: Flow<String>,
    repository: NoteRepository,
): Flow<Note?> =
    selectedId.flatMapLatest { id ->
        repository.observeNote(id)
    }
~~~

Khi ID đổi, flatMapLatest hủy inner Flow của ID cũ và chuyển sang ID mới. Nếu callback bridge không cleanup hoặc có external side effect, phải bổ sung cancellation/error policy tại source. **Không dùng flatMapLatest để tự hủy một lệnh Save đã bắt đầu** chỉ vì selectedId đổi.

### 16.3. SwiftUI: .task(id:) cộng guard

Ở mục 12, **Task.checkCancellation()** sau khi lấy emission sẽ ngăn nhiều loại cập nhật sai. Khi dữ liệu đến từ callback không hợp tác hủy, cần bảo vệ identity của operation ở tầng model hoặc adapter:

~~~swift
@MainActor
final class LatestNoteLoader: ObservableObject {
    @Published private(set) var current: NoteSnapshot?

    private let service: any NoteLoading
    private var generation = 0

    init(service: any NoteLoading) {
        self.service = service
    }

    func load(id: String) async {
        generation += 1
        let myGeneration = generation

        do {
            let note = try await service.fetchNote(id: id)

            guard !Task.isCancelled,
                  myGeneration == generation,
                  note.id == id else {
                return
            }

            current = note
        } catch is CancellationError {
            return
        } catch {
            guard myGeneration == generation,
                  !Task.isCancelled else {
                return
            }

            current = nil
        }
    }
}
~~~

**NoteLoading** là protocol dự kiến có async **fetchNote(id:) throws -> NoteSnapshot**. Logic này dùng generation ở model để không commit response cũ, **với giả định các lời gọi load mới được gửi tới cùng instance model**. Nếu ViewModel/model bị thay và hai model cùng ghi một global store khác, generation cục bộ không đủ; cần giữ state ownership theo tài khoản/màn hình và commit guard ở đúng tầng.

### 16.4. Vì sao chỉ cancel chưa đủ?

- Cancellation là cooperative, code phải check hoặc API hỗ trợ.
- Một callback ngoài Task có thể gọi handler ngay cả sau khi Task bị cancel.
- Repository có thể có cache writer sống lâu hơn view task; phải kiểm revision/query scope trước khi ghi.
- Nếu Task con được tạo bằng **Task { }** nhưng không được await/giữ handle, nó có thể tiếp tục bất chấp outer .task kết thúc.
- Nếu callback giữ reference model cũ, kết quả có thể đi vào state toàn cục dù màn hình đã rời.

**Câu hỏi review:** “Có đường nào để response của N-102 vẫn sửa state đang hiển thị N-103 sau khi source cũ được cancel không?” Nếu có, cần guard identity/version ở nơi ghi.

## 17. Save và đồng bộ: công việc nào không được hủy khi rời màn hình?

Quan sát nội dung để render là **read-side subscription**. Save là một **mutation nghiệp vụ**. Khi user nhấn Back, không thể coi hành vi hủy collector hoặc Task UI là quyết định rollback transaction hoặc xóa operation chờ gửi.

### 17.1. Thiết kế an toàn theo thứ tự commit

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as NoteEditor
    participant R as Repository
    participant DB as Local DB
    participant W as Sync Worker
    participant API as Server
    U->>UI: Nhấn Lưu N-102
    UI->>R: Save với operationID=OP-102-4
    R->>DB: Transaction note + outbox
    DB-->>R: Commit confirmed
    R-->>UI: SavedLocally / pending sync
    U->>UI: Rời màn hình
    W->>DB: Lấy pending OP-102-4
    W->>API: Gửi cùng operationID
    API-->>W: ACK
    W->>DB: Commit synced
    Note over DB,UI: UI có thể không tồn tại khi Worker chạy
~~~

**Ranh giới thành công:** UI chỉ thông báo **Đã lưu trên thiết bị** sau transaction commit; **Đã đồng bộ** chỉ khi có ACK server được ghi nhận. Khi người dùng rời màn hình, worker/outbox vẫn tồn tại theo quyền và chính sách OS; không đòi màn hình đang observe để thực thi.

### 17.2. Android: viewModelScope chưa chắc đủ cho Save chưa commit

Nếu Save chạy như sau:

~~~kotlin
fun onSaveTapped(
    body: String,
) {
    viewModelScope.launch {
        repository.saveDraft(
            localId = noteId,
            newBody = body,
            operationId = stableOperationId,
        )
    }
}
~~~

Đây là khung ví dụ với **stableOperationId** phải được định nghĩa/duy trì. Nếu user pop destination làm ViewModel bị clear **trước khi saveDraft commit**, coroutine có thể bị cancel. Bản ghi chưa được lưu không tự nhiên trở thành durable. Các cách thiết kế cần cân nhắc:

1. **Chờ Save commit** rồi mới cho điều hướng với trạng thái SavedLocally.
2. Với auto-save, lưu theo transaction khi người dùng chỉnh sửa theo chính sách, không đợi onStop.
3. Nếu cần Save tiếp tục sau khi editor rời, chuyển ý định Save tới **use case/repository có owner app phù hợp**, với lifecycle và transaction được thiết kế rõ; vẫn phải chịu process death trước commit.
4. Khi transaction hoàn tất, **schedule worker/WorkManager** để xử lý outbox theo constraints; không đặt upload dài vào collector.
5. Khi user nhấn Save nhiều lần, bảo đảm **stable operationID và unique constraint** để không nhân bản.

### 17.3. SwiftUI: .task chỉ nên sở hữu việc quan sát/preview

Nếu dùng .task(id:) để chạy code như **saveDraft()** từ một state flag, View biến mất có thể cancel operation ở thời điểm bất ngờ. Một UI Save có thể gọi async use case qua Task được owner quản lý, nhưng **Task được tạo ra vẫn không bền vững qua process death**. Cần kiểm kết quả repository commit trước khi navigate hoặc dùng một dịch vụ có policy rõ:

~~~swift
@MainActor
final class NoteEditorModel: ObservableObject {
    @Published private(set) var isSaving = false
    @Published private(set) var savedLocally = false

    private let writer: any NoteWriting

    init(writer: any NoteWriting) {
        self.writer = writer
    }

    func save(
        localId: String,
        body: String,
        operationId: String
    ) async {
        guard !isSaving else { return }
        isSaving = true
        savedLocally = false

        defer { isSaving = false }

        do {
            try await writer.saveDraft(
                id: localId,
                body: body,
                operationId: operationId
            )
            savedLocally = true
        } catch {
            savedLocally = false
        }
    }
}
~~~

**NoteWriting** là contract giả định; production phải trả lỗi có kiểu và thông điệp UX, phân biệt cancellation, storage full, permission, conflict. Trong ví dụ, **isSaving** chỉ là UI guard; khả năng idempotent thực phụ thuộc repository/DB. Nếu Task gọi save bị hủy khi view biến mất mà function không hoàn tất commit, **savedLocally phải không bị gán true** trừ khi commit đã được xác nhận; cần xử lý cancellation và outcome không rõ bằng đối soát theo operationID.

### 17.4. iOS background work không đồng nghĩa Task.detached

iOS có các cơ chế nền tảng như **BGTaskScheduler**, background URLSession cho những loại upload/download phù hợp, background execution modes có điều kiện và các giới hạn của hệ điều hành. Không có cơ chế nào mặc định cho phép một Task bất kỳ **chạy mãi** khi app đi background. Khi cần bảo đảm nhiệm vụ đồng bộ sống qua app exit theo mức OS cho phép, lưu outbox bền vững, schedule đúng loại công việc và **khôi phục/reconcile** khi app chạy lại. Đừng quảng bá background Task như bảo đảm thời điểm gửi chính xác.

### 17.5. Mất mạng không làm UI observation trở thành sync engine

Khi offline, Room/Core Data/SQLite có thể vẫn phát snapshot từ local edits; màn hình hiển thị pending. Khi mạng quay lại và server ACK, repository cập nhật database; UI nếu đang xem sẽ render synced, nếu đã rời thì lần mở sau đọc trạng thái mới. Cả hai nền tảng đều cần phân biệt **“đã ghi locally”** với **“đã được server xác nhận”**.

## 18. Lỗi, quyền truy cập và dữ liệu tài khoản cũ

Lifecycle và cancellation không chỉ liên quan performance mà còn liên quan **privacy và correctness** khi người dùng đăng xuất hoặc đổi tài khoản.

### 18.1. Không phát lại trạng thái không còn quyền

StateFlow có thể giữ **Content(N-102)** từ tài khoản A khi account đổi sang B; SwiftUI @StateObject cũng có thể giữ **state = .content(N-102)** khi repo được thay nhưng model identity chưa đổi. Cả hai cần:

- Query/repository có **account scope** và kiểm authorization.
- Khi đổi session, **invalidate/clear screen state** trước khi cho tài khoản mới nhìn thấy dữ liệu cũ.
- Không giữ cache state UI cũ trong khoảng chờ source mới nếu dữ liệu nhạy cảm.
- Đảm bảo in-flight result của session A **không commit** vào state dùng cho B (generation/account ID check).
- Không dùng raw note body trong logs/metrics, kể cả khi xác minh cancellation.

### 18.2. Android Flow.catch phải giữ hủy

~~~kotlin
val uiState =
    repository.observeNote(noteId)
        .map { note ->
            note?.let { NoteDetailUiState.Content(it) }
                ?: NoteDetailUiState.Missing
        }
        .catch { error ->
            if (error is CancellationException) throw error
            emit(NoteDetailUiState.Failure("Không đọc được"))
        }
~~~

Snippet minh họa operator; có thể cần chú thích type **Flow<NoteDetailUiState>** để Kotlin suy luận đúng khi các nhánh trả nhiều subtype. **catch** xử lý upstream exceptions, không bắt exception ở collect lambda nằm phía sau catch. Không log dữ liệu ghi chú trong error string.

### 18.3. SwiftUI Task cancellation không phải network error

~~~swift
do {
    try await repository.refreshNote(id: noteID)
} catch is CancellationError {
    // Rời màn hình / đổi noteID: thường là điều kiện bình thường.
} catch {
    // Lỗi network, decode, server, permission...
}
~~~

Đây là khung minh họa với method refreshNote giả định. Không hiển thị Alert mỗi khi Task bị cancel. Nếu là lỗi **403/unauthorized**, app phải xử lý session/permission, không retry không giới hạn chỉ vì một UI task được khởi động lại.

### 18.4. Nếu publisher/stream kết thúc thật thì sao?

Một cold Flow có thể hoàn thành hoặc throw. **StateFlow không hoàn thành bình thường**, do đó nếu một lần subscription được hủy rồi quay lại, state hiện tại vẫn có thể được đọc. **AsyncThrowingStream** có thể kết thúc vì producer gọi finish hoặc lỗi; khi đó **for await** kết thúc, và nếu UI vẫn muốn quan sát, cần policy re-subscribe/refresh có kiểm soát. Đừng tự tạo vòng lặp vô hạn restart stream trên mọi lỗi (401, invalid permission, broken schema) mà không có điều kiện.

## 19. Kiểm thử lifecycle và cancellation theo từng tầng

Kiểm thử thành công **không chỉ kiểm Text có đúng**, mà còn đo **active collectors, active subscriptions, số lần upstream được chạy, response đến muộn bị bỏ, và tình trạng outbox sau navigation/process death**.

### 19.1. Chia các tầng test

| Tầng | Công cụ/đầu vào | Cần chứng minh | Giới hạn |
|---|---|---|---|
| Kotlin Flow unit | kotlinx-coroutines-test, fake Flow | StateFlow, cancellation, SharingStarted semantics | Không thay Android lifecycle thực |
| Android lifecycle | TestLifecycleOwner/FragmentScenario | STARTED/STOPPED có collector đúng | Không thay OS process kill |
| Android Compose UI | Compose UI test + fake repository | Screen render StateFlow, navigation đúng | Cần kiểm listener cleanup riêng |
| Swift concurrency unit | XCTest async, fake AsyncSequence/actor | Task cancel, error, generation guard | Không thay SwiftUI view identity thực |
| SwiftUI integration/UI | XCUITest/hosted View + fake store | View xuất hiện/biến mất, task restart | Không tự chứng minh scheduler nền |
| Database + outbox | Room/Core Data/SQLite fixture | Save/reopen và pending operations bền vững | Không tự chứng minh server ACK |
| E2E offline/sync | Fake server + network switching | Rời màn hình không mất Save/ACK | Cần điều kiện/thiết bị tái hiện |

**Lưu ý:** một unit test cancel job chỉ chứng minh job đó phản ứng đúng; nó không chứng minh mọi đường callback SDK và mọi lifecycle của hệ điều hành đều được bao phủ.

### 19.2. Test StateFlow luôn có current value

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest

class CurrentStateTest {
    @Test
    fun lateSubscriberSeesLatestValue() = runTest {
        val status = MutableStateFlow("loading")
        status.value = "pending"
        status.value = "synced"

        val seen = status.first()

        assertEquals("synced", seen)
    }
}
~~~

Test chứng minh một collector mới lấy **current value** theo semantics StateFlow. Nó **không kiểm đầy đủ mọi emission trung gian** và không chứng minh Room phát update trong lúc UI STOPPED.

### 19.3. Test WhileSubscribed ngừng nguồn theo timeout

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest

class SharingPolicyTest {
    @Test
    fun stopsUpstreamAfterLastSubscriberLeaves() = runTest {
        var activeProducers = 0

        val upstream = flow {
            activeProducers += 1
            try {
                emit("pending")
                awaitCancellation()
            } finally {
                activeProducers -= 1
            }
        }

        val state = upstream.stateIn(
            scope = backgroundScope,
            started = SharingStarted.WhileSubscribed(
                stopTimeoutMillis = 1_000,
            ),
            initialValue = "loading",
        )

        assertEquals(0, activeProducers)

        val collector = backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            state.collect()
        }

        runCurrent()
        assertEquals(1, activeProducers)

        collector.cancel()
        advanceTimeBy(1_001)
        runCurrent()

        assertEquals(0, activeProducers)
    }
}
~~~

Test minh họa **kotlinx-coroutines-test** với scheduler ảo và backgroundScope được dọn ở cuối test; API/opt-in tùy phiên bản library. Nó đo **upstream sharing job**, không đo riêng LifecycleOwner của một Activity. Nếu cần đúng hành vi STARTED/STOPPED, phải dùng test lifecycle độc lập ở mục sau.

### 19.4. Android lifecycle test bằng fake subscription counter

Kịch bản nên triển khai bằng TestLifecycleOwner/FragmentScenario và fake NoteRepository:

~~~text
Fixture:
  repository.activeCollectors = 0
  uiState có Loading rồi Content(N-102)

L0 Owner ở CREATED:
   Không có active UI collection theo STARTED policy.

L1 Move tới STARTED:
   active UI collection = 1
   UI nhận current Content(N-102).

L2 Move về CREATED tương đương dưới STARTED:
   active UI collection = 0 sau khi cancellation cleanup hoàn tất.

L3 Repository thay N-102 từ pending sang synced:
   DB/fake source đã đổi dù UI không active.

L4 Move tới STARTED:
   active UI collection = 1
   UI render synced, không cần mở lại item bằng lệnh Save.

L5 DESTROY view:
   active UI collection = 0, không giữ TextView/Binding cũ.
~~~

Nếu ViewModel đang dùng **stateIn(WhileSubscribed, stopTimeout=5s)**, số **upstream DB collectors** có thể tiếp tục là 1 trong 5 giây sau L2; đừng ghi assertion 0 cho producer tức thì. Phải phân biệt **UI collector count** và **upstream producer count** trong fake/test.

### 19.5. Swift XCTest: giả lập response đến muộn

Để kiểm .task(id:) và model chống ghi đè theo generation, fake NoteLoading có thể giữ hai requests:

~~~text
S0: model.load(N-102) bắt đầu; fake chưa trả.
S1: model.load(N-103) bắt đầu; generation đổi.
S2: fake trả N-103 -> model.current = N-103.
S3: fake trả N-102 -> model.current vẫn = N-103.
S4: Model/Task bị cancel khi View rời -> không còn listener.
~~~

Một fake dùng **actor hoặc checked continuations** cần đảm bảo mỗi continuation được resume **đúng một lần**, bao gồm cancellation cleanup, tránh test treo. Với XCTest UI test, có thể mở detail, điều hướng Back, mở lại, kiểm active stream count thông qua dependency test-only; không chỉ dựa vào việc ứng dụng không crash.

### 19.6. Test subscription cleanup là phép đo riêng

~~~text
Source mock tracks:
  registerCount
  unregisterCount
  currentlyActive

Open N-102:
  registerCount = 1, currentlyActive = 1.

Switch N-103:
  N-102.unregisterCount = 1;
  N-103 currentlyActive = 1.

Pop detail:
  N-103.unregisterCount = 1;
  currentlyActive = 0.
~~~

Nếu dùng shared source với WhileSubscribed timeout, expected phải tính timeout và chính sách chia sẻ; không áp số đếm này cho mọi kiến trúc. Cần test adapter **callbackFlow.awaitClose** và **AsyncStream.onTermination** bằng nguồn giả có canary counters.

### 19.7. Kiểm end-to-end sau rời màn hình

~~~text
1. User mở N-102, chỉnh nội dung và nhấn Save.
2. Repository commit note + OP-102-4 vào DB.
3. UI nhận SavedLocally.
4. User nhấn Back, chi tiết rời màn hình.
5. App offline; worker không thể gửi ngay.
6. Tắt app/kill process theo kịch bản test phù hợp.
7. Mở lại; đọc DB thấy N-102 và OP-102-4 pending.
8. Bật mạng; fake server ACK OP-102-4.
9. Worker commit synced vào DB.
10. Mở lại N-102; UI thấy synced.
~~~

Đây là kịch bản yêu cầu thực thi, không phải kết quả đã chạy. Nếu **Save chưa commit ở bước 2** mà UI đã cho Back với thông báo thành công, bài test phải đánh dấu FAIL.

## 20. Ma trận kiểm thử Android/iOS

Ma trận sau tách **tác động lên UI observation** và **nghĩa vụ nghiệp vụ**, để không nhầm một test cancel thành việc đảm bảo data durability.

### 20.1. Lifecycle và trạng thái

| ID | Tình huống | Expected |
|---|---|---|
| **L01** | Android UI ở CREATED, policy STARTED | Chưa active UI collector |
| **L02** | Android vào STARTED | Thu current StateFlow value |
| **L03** | Android xuống dưới STARTED | UI collection bị cancel/cleanup |
| **L04** | Android trở lại STARTED | UI nhận snapshot hiện hành |
| **L05** | Rotation với ViewModel còn owner | Collector View mới, không giữ binding cũ |
| **L06** | Fragment onDestroyView | Không collector giữ View bị hủy |
| **L07** | Compose recomposition 20 lần | Không tạo 20 subscriptions ngoài ý muốn |
| **L08** | stateIn WhileSubscribed hết timeout | Upstream dừng theo policy, có thể restart |
| **L09** | stateIn cache sau upstream dừng | Không giả định cached value luôn latest |
| **L10** | SwiftUI .task xuất hiện | Task được tạo theo View identity |
| **L11** | SwiftUI .task(id:) đổi ID | Task cũ cancel, Task mới được tạo |
| **L12** | SwiftUI View rời navigation | Không giữ stream listener vô chủ |
| **L13** | SwiftUI onAppear bị gọi lặp | Không tạo nhiều Task tự do |
| **L14** | SwiftUI scene inactive/background | Theo policy khai báo, không suy từ .task mặc định |
| **L15** | Hai scene iPad cùng xem N-102 | Một scene rời không hủy data/sync của scene kia |

### 20.2. Cancellation, concurrency và dữ liệu

| ID | Tình huống | Expected |
|---|---|---|
| **C01** | Android flatMapLatest N-102→N-103 | Chỉ render N-103 sau switch |
| **C02** | Swift .task id N-102→N-103 nhanh | Kết quả N-102 muộn không ghi đè |
| **C03** | Swift Task.cancel trong CPU loop | Có check cancellation, loop dừng hợp tác |
| **C04** | Custom callback sau cancel | Adapter không mutate UI cũ |
| **C05** | callbackFlow cancel | awaitClose unregister đúng |
| **C06** | AsyncStream Task cancel | onTermination/adapter cleanup đúng |
| **C07** | StateFlow set cùng value | Không dùng emission count như event log |
| **C08** | AsyncSequence chưa có initial snapshot | UI có policy Loading, không mắc mãi |
| **C09** | Stream throw I/O | Failure UI, không coi Empty |
| **C10** | Cancel chủ động | Không hiển thị lỗi network giả |
| **C11** | Hai collectors dùng cùng stateIn | Một upstream sharing job theo policy |
| **C12** | Hai ViewModels/stateIn riêng | Không giả định chúng tự chia sẻ cùng job |
| **C13** | Đổi account khi response cũ còn pending | Không render note ngoài quyền |
| **C14** | Đổi repository của SwiftUI StateObject | Owner/identity được reset theo session |
| **C15** | Process bị hệ thống kết thúc | Dữ liệu lấy lại từ DB, không từ RAM Task |

### 20.3. Save, sync và UX

| ID | Tình huống | Expected |
|---|---|---|
| **S01** | User nhấn Save rồi Back sau commit | Note/outbox vẫn tồn tại |
| **S02** | User nhấn Back trước khi Save commit | Không báo Saved sai, có policy xử lý |
| **S03** | Offline sau SavedLocally | Note vẫn đọc được; badge pending |
| **S04** | Worker ACK khi detail đang đóng | Room/SQLite vẫn cập nhật synced |
| **S05** | Worker retry sau timeout | Giữ operationID, không tạo trùng |
| **S06** | SwiftUI .task bị cancel | Không tự xóa outbox |
| **S07** | Android STOPPED collector | Không hủy job sync độc lập |
| **S08** | Server không truy cập được | UI phân biệt pending/offline với synced |
| **S09** | Disk full lúc Save | Không báo Saved; giữ form nếu có thể |
| **S10** | Login tài khoản mới | Không lộ note cache của tài khoản trước |
| **S11** | Accessibility font lớn/VoiceOver/TalkBack | Loading/Error/Save status rõ, focus không nhảy sai |
| **S12** | Hai cửa sổ cùng sửa một note | Có revision/conflict policy, không silently overwrite |

**Tổng cộng:** 42 kịch bản (15 L + 15 C + 12 S). Đây là **kế hoạch kiểm thử**, chưa được đánh dấu PASS nếu chưa thực thi trên build và thiết bị cụ thể.

### 20.4. Mẫu ghi bằng chứng

~~~text
Test ID          : NATIVE-NOTES-L04
Build Android    : [điền]
OS/device        : [điền]
Note fixture     : N-102, revision=4, pending
Owner transition : STARTED -> CREATED -> STARTED
DB change        : N-102 syncStatus=pending -> synced lúc STOPPED
Expected UI      : quay lại hiển thị synced
Expected cleanup : một active UI collector, không giữ View cũ
Observed         : [chỉ điền sau khi chạy]
Evidence         : lifecycle trace, fake collector counter,
                   DB readback đã ẩn dữ liệu riêng tư
Status           : NOT_RUN
~~~

Khi test SwiftUI, thay owner transition bằng View identity/.task(id:) và scenePhase theo kịch bản; ghi số lần onTermination, trạng thái Task và noteID cuối. Đừng lẫn số lần SwiftUI tính lại View.body với số lần Task thực sự được tạo.

## 21. Bài tập thực hành: hai màn hình chi tiết ghi chú tương đương

### 21.1. Dữ liệu giả định của bài tập

Sổ tay có hai ghi chú:

| Ghi chú | Tiêu đề | Revision | Trạng thái ban đầu |
|---|---|---:|---|
| **N-102** | Kiểm tra máy bơm | 4 | pending |
| **N-103** | Kiểm tra tủ điện | 2 | synced |

Outbox ban đầu có **OP-102-4** gắn với N-102, chưa được server ACK. Repository của cả hai nền tảng dùng **nguồn sự thật cục bộ**. Android dùng Room Flow; iOS dùng SQLite/Core Data adapter phát AsyncSequence. **Cả hai repository contract trong bài đều phát current snapshot rồi tiếp tục phát thay đổi khi DB được cập nhật.**

Mỗi lần rời màn hình, **UI observation có thể dừng**, nhưng outbox và sync coordinator không phụ thuộc UI. Dữ liệu học tập **không phải thông tin người thật**. Đừng cộng dồn hậu quả của những biến thể lỗi độc lập nếu đề bài không yêu cầu.

### 21.2. Chuỗi sự kiện bắt buộc

~~~text
T0. Mở chi tiết N-102.
    Android Lifecycle STARTED; iOS View xuất hiện.
    Cả hai UI render N-102 pending.

T1. Người dùng chuyển nhanh sang N-103.
    Request/source N-102 phản hồi muộn hơn N-103.

T2. Người dùng quay lại N-102.
    UI render snapshot hiện hành từ repository.

T3. Ứng dụng rời foreground:
    Android owner xuống dưới STARTED.
    iOS ScenePhase chuyển background.
    N-102 được sync bằng worker/coordinator nếu OS cho phép.

T4. Database đã được cập nhật N-102 = synced.
    UI có thể chưa active.

T5. Ứng dụng trở lại, N-102 được mở.
    UI phải hiển thị synced mà không tạo lệnh Save mới.

T6. Người dùng sửa body N-102, nhấn Save.
    Repository commit Note + OP-102-5.
    User rời màn hình sau khi đã được báo SavedLocally.

T7. App bị hệ thống kết thúc rồi mở lại.
    Ghi chú revision mới và OP-102-5 còn trong DB.

T8. User đổi account sang người không có quyền N-102.
    Không UI nào được render note của account trước.
~~~

**Lưu ý:** T3 không có nghĩa iOS/Android chắc chắn được chạy upload ngay trong background. Test có thể dùng fake worker cập nhật DB trong khi view vắng, hoặc kiểm đường OS-scheduled work và reconciliation khi app quay lại. Không tự tuyên bố ACK đã xảy ra nếu chưa điều khiển hoặc quan sát server/worker thật.

### 21.3. Yêu cầu học viên

1. Vẽ sơ đồ lifecycle + data flow cho Android và iOS với owner của từng tác vụ.
2. Viết Android ViewModel dùng **repository.observeNote(id) → map → stateIn(WhileSubscribed)**.
3. Dùng **collectAsStateWithLifecycle** cho Compose và **repeatOnLifecycle** cho Fragment.
4. Dùng **SwiftUI .task(id: noteID)** gọi model.observe và cập nhật state trên MainActor.
5. Nêu vì sao AsyncStream không tự có current state khi adapter chỉ phát callback thay đổi.
6. Đưa policy cho iOS scene background và giải thích vì sao nó **không phải mặc định** tương đương Android STARTED.
7. Ở T1, chứng minh kết quả N-102 đến muộn không thể ghi đè N-103.
8. Ở T3–T5, phân biệt dừng collection và update DB bởi worker.
9. Ở T6, nêu đúng thời điểm thông báo SavedLocally và xử lý nếu user Back trước commit.
10. Ở T7, nêu dữ liệu phục hồi từ database và dữ liệu không còn trong RAM.
11. Ở T8, đề xuất cách isolate ViewModel/StateObject/repository theo tài khoản.
12. Viết ít nhất **8 test cases** từ ma trận mục 20; phải có leak counter, delayed response và process death.
13. Giải thích tại sao **Task.detached** không giải quyết yêu cầu outbox bền vững.
14. Nếu chọn Kotlin Multiplatform, nêu phần có thể shared và các adapter lifecycle/native bắt buộc giữ riêng.
15. Đề xuất một log schema không nhạy cảm đo số lần subscription/start-stop, không ghi body/title ghi chú.

### 21.4. Gợi ý tự đối chiếu T0–T5

- **T0:** Android collector bắt đầu ở STARTED, nhận StateFlow current value; iOS .task(id:) bắt đầu và repository stream phát snapshot đầu. Cả hai render pending.
- **T1:** Android có thể dùng flatMapLatest hoặc ViewModel scoped theo noteID; SwiftUI id đổi yêu cầu cancel task cũ. **Cả hai phải bảo vệ identity trước commit** nếu callback ngoài source không hợp tác cancellation.
- **T2:** Android StateFlow/Room cung cấp snapshot; iOS Task mới subscribe và lấy current snapshot. Không phát lại nghiệp vụ Save để “refresh”.
- **T3:** Android UI observer dừng theo threshold; iOS nếu cần dừng theo scene thì đưa scene active vào .task identity. **Worker không phụ thuộc UI observer.**
- **T4:** DB đã có synced từ server ACK. Nếu UI không active thì không cần render.
- **T5:** UI subscribe lại và nhận synced. Với Android WhileSubscribed, state holder có thể giữ cached pending ngắn trước khi Room phát synced; với dữ liệu nhạy cảm, cần policy tránh render cache không còn hợp lệ.

### 21.5. Gợi ý tự đối chiếu T6–T8

- **T6:** Transaction lưu **N-102 + OP-102-5** hoàn tất rồi mới báo SavedLocally. Nếu user Back trước commit, có thể chờ Save/khóa điều hướng hợp lý hoặc chuyển operation cho owner app đã được thiết kế, nhưng **không được giả định ViewModelScope hoặc .task tự bảo đảm công việc sống qua process death**.
- **T7:** Sau process death, ViewModel/StateFlow và SwiftUI Task/@Published RAM không còn. DB/outbox/attachments được đọc lại từ persistent storage; UI tạo observer mới theo ID.
- **T8:** Repository lọc theo account; khi session đổi, clear state cũ, hủy query cũ, từ chối response cũ và tái tạo account-scoped owner. Không hiển thị N-102 chỉ vì StateFlow.value hay StateObject đang giữ cache.

### 21.6. Thang đánh giá bài tập

| Tiêu chí | Trọng số | Được điểm khi |
|---|---:|---|
| Owner và lifecycle | 20% | Phân biệt UI collector, ViewModel, SwiftUI task và worker |
| Cancellation/race | 20% | N-102 không ghi đè N-103, cleanup listeners đúng |
| Offline/commit/sync | 20% | SavedLocally/synced tách biệt, outbox bền vững |
| UI state và error | 15% | Loading/Content/Missing/Failure hợp lệ, cancel không thành network error |
| Kiểm thử có bằng chứng | 15% | Fake scheduler, lifecycle/Task traces, DB readback |
| Account và vận hành | 10% | Không lộ cache người cũ, log không nhạy cảm |

Tổng **100%**. Bài đạt khi có thể giải thích các expected và viết test phát hiện vi phạm, không chỉ chụp hai màn hình trông giống nhau.

### 21.7. Câu hỏi kiểm tra hiểu sâu

**Câu 1.** User rời màn hình Android, uiState StateFlow vẫn còn value N-102. Có chắc Room vẫn đang được collect không?

**Trả lời:** Không. Với WhileSubscribed và không còn subscribers, upstream có thể dừng sau timeout; StateFlow giữ value trong RAM. Khi subscriber mới đến, upstream chạy lại để phản ánh DB hiện hành.

**Câu 2.** SwiftUI .task bị cancel khi View biến mất. Có chắc custom callback không thể gửi một update cuối cùng?

**Trả lời:** Không. Cần onTermination/unregister trong adapter và kiểm cancellation/identity trước khi thay state. Cancel là yêu cầu hợp tác, không phải bằng chứng mọi callback đã dừng ngay.

**Câu 3.** Có nên cho Save chạy bên trong .task(id: noteID) chỉ vì View đã có Task?

**Trả lời:** Không nên ghép mutation với observation task. Khi id đổi hoặc View rời, .task bị yêu cầu cancel; Save cần transaction, owner và idempotency. UI báo thành công dựa kết quả repository commit.

**Câu 4.** Trên iPad hai cửa sổ cùng mở N-102, đóng cửa sổ A có nên hủy toàn bộ shared repository/sync?

**Trả lời:** Không. Cleanup subscription của A theo owner; B và công việc nền có scope riêng. Nếu repository chia sẻ nguồn đọc, nó phải quản lý số subscriber và lifetime hợp lệ.

**Câu 5.** Android repeatOnLifecycle dùng STARTED, SwiftUI .task(id:) có tự dừng khi app vào background mà View vẫn trong cây không?

**Trả lời:** Không được coi là đương nhiên. Nếu policy năng lượng/UX cần dừng ở background, dùng scenePhase/visibility gate và test trên scene/OS thực. Không quy đổi API bằng tên gọi.

**Câu 6.** Vì sao Android có thể hiển thị pending ngắn trước synced khi quay lại dù DB đã cập nhật?

**Trả lời:** StateFlow giữ cached value khi upstream dừng; sau subscription mới, Room phát snapshot hiện hành. Nếu dữ liệu nhạy cảm theo account hoặc trạng thái không được phép stale, cần policy xác thực/làm trống state trước render.

## 22. Chẩn đoán các anti-pattern thường gặp

1. **Đồng nhất lifecycle STOPPED với ViewModel bị hủy.** ViewModel có thể còn sống và stateIn có cached value.
2. **Thu thập Flow trong Composable body không có effect/owner.** Recomposition có thể tạo collector không được quản lý.
3. **Chỉ dùng lifecycleScope.launch + collect trong Fragment rồi cho rằng nó tự dừng ở STOPPED.** LifecycleScope thường sống tới DESTROYED; cần repeatOnLifecycle.
4. **Dùng Fragment.lifecycleScope để cập nhật View bị onDestroyView.** Có thể rò binding; dùng viewLifecycleOwner.
5. **Tạo repeatOnLifecycle repeater mới ở mỗi onStart.** Dễ tích lũy nhiều repeater.
6. **Coi stateIn(WhileSubscribed) là hủy mọi coroutine trong ViewModel.** Nó chỉ điều khiển sharing upstream của pipeline tương ứng.
7. **Dùng StateFlow làm event queue** và dựa số emission để đếm thao tác Save.
8. **Cho rằng StateFlow.value luôn khớp DB khi không có subscriber.** Có thể còn cached snapshot cũ.
9. **Dùng LaunchedEffect để gửi POST từ mỗi lần state Content xuất hiện.** Recomposition/key change có thể chạy lại logic.
10. **Tạo Task trong onAppear rồi không giữ handle/cancel.** Có thể tạo duplicate tasks và listener leaks.
11. **Nhầm @StateObject với owner của mọi Task.** State object sống không đồng nghĩa Task đang chạy.
12. **Cho rằng .task(id:) giống hoàn toàn repeatOnLifecycle(STARTED).** View identity và LifecycleOwner không phải cùng tín hiệu.
13. **Bắt CancellationError rồi hiện “Mạng lỗi”.** Rời màn hình bình thường bị thông báo sai.
14. **Tin Task.cancel dừng CPU loop/callback tức thì.** Cần cooperative check và cleanup.
15. **Không cài onTermination/awaitClose cho callback bridge.** Listener có thể sống lâu hơn màn hình.
16. **Đọc snapshot rồi đăng ký callback không xử lý race.** Có thể bỏ lỡ update giữa hai bước.
17. **Không kiểm identity khi kết quả tải N-102 về sau N-103.** UI bị ghi đè.
18. **Đặt Save vào observation Task gắn View.** Điều hướng có thể hủy mutation trước commit.
19. **Đặt upload bền vững vào viewModelScope hoặc Task.detached không có recovery.** Process death làm mất công việc chưa persist.
20. **Báo synced sau khi request đã gửi nhưng chưa ACK.** Offline/retry sẽ báo sai.
21. **Giữ cache ghi chú tài khoản A khi login B.** StateFlow/@StateObject replay có thể lộ dữ liệu.
22. **Lấy một lần rotation test làm chứng minh process-death recovery.** Hai tình huống khác nhau.
23. **Dựa vào onDisappear/onDestroy để commit dữ liệu quan trọng.** OS có thể kết thúc process mà không chạy cleanup mong đợi.
24. **Nhầm không có active UI collector với không có thay đổi DB.** Worker vẫn có thể cập nhật source of truth.

## 23. Checklist trước khi phát hành màn hình sổ tay native

### 23.1. Android StateFlow và lifecycle

- [ ] ViewModel có owner rõ; state từ repository không biến thành nguồn dữ liệu nghiệp vụ thứ hai.
- [ ] StateFlow có current value và không bị dùng như event queue.
- [ ] stateIn/shareIn scope và SharingStarted được chọn có lý do.
- [ ] WhileSubscribed stopTimeout được test, không suy “về nền là mọi job dừng”.
- [ ] Compose dùng collectAsStateWithLifecycle để render Flow/StateFlow khi phù hợp.
- [ ] Android Views dùng viewLifecycleOwner.repeatOnLifecycle hoặc pattern tương ứng.
- [ ] Không tạo subscriber trùng trong onStart hay Composable recomposition.
- [ ] LaunchedEffect(key) chỉ giữ UI-bound task có thể hủy, không làm mutation thiếu idempotency.
- [ ] Room source tiếp tục đúng sau rotation, back stack và process restoration.

### 23.2. SwiftUI Task và Observation

- [ ] Model dùng @StateObject/@ObservedObject hoặc @Observable đúng ownership.
- [ ] .task(id:) được gắn với noteID/view identity hợp lệ.
- [ ] CancellationError được xử lý riêng khỏi network/storage error.
- [ ] AsyncStream/AsyncThrowingStream có initial snapshot contract rõ.
- [ ] Callback bridge có onTermination và unregister đúng queue/actor.
- [ ] Task mới không nhận response từ ID/generation cũ.
- [ ] Khi yêu cầu tiết kiệm tài nguyên ở background, có scenePhase policy riêng.
- [ ] Không coi onAppear/onDisappear là đảm bảo bền vững dữ liệu.
- [ ] Không dùng Task.detached để thay BGTaskScheduler hoặc persistent outbox.
- [ ] Session/account change làm hủy source cũ và clear cached UI an toàn.

### 23.3. Offline, Save và đồng bộ

- [ ] Note + outbox được commit transaction trước thông báo SavedLocally.
- [ ] Nếu Save có thể bị cancel khi rời màn hình, UX/owner có policy rõ.
- [ ] OperationID/idempotency giúp tránh duplicate khi retry.
- [ ] Server ACK được xác nhận rồi mới báo synced.
- [ ] Worker/coordinator không phụ thuộc màn hình còn collect.
- [ ] Offline data được khôi phục sau process death từ DB, không từ RAM.
- [ ] N-102→N-103 và back/forward không làm ghi đè sai note.
- [ ] Nhiều cửa sổ/sessions có cache, revision và quyền truy cập phù hợp.

### 23.4. Kiểm thử và chất lượng

- [ ] Test Android STARTED/STOPPED/STARTED và view destruction.
- [ ] Test SwiftUI .task(id:) switch và View removal/cancellation.
- [ ] Đếm subscription/unsubscribe, tránh rò callback/listener.
- [ ] Test StateFlow cache vs Room new value khi UI nghỉ.
- [ ] Test Swift AsyncSequence initial state, termination và failure.
- [ ] Test delayed response, error vs cancellation và process death.
- [ ] Test Save commit/outbox/retry independent of UI navigation.
- [ ] Test account switching không lộ note cũ.
- [ ] Test TalkBack/VoiceOver, dynamic text size và trạng thái Save.
- [ ] Metrics chỉ ghi ID giả/hash, sự kiện lifecycle, active collectors, không log nội dung ghi chú.
- [ ] Chỉ đánh dấu test PASS khi có build/OS, expected, observed và bằng chứng.

### 23.5. Cây quyết định ngắn cho dự án thật

~~~text
Cần hiển thị current note từ DB theo vòng đời UI?
  Android: Room Flow -> StateFlow -> collectAsStateWithLifecycle
  iOS: DB observation -> AsyncSequence/Observation -> .task(id:)

Cần dừng preview khi user đổi ID hoặc rời màn hình?
  Android: LaunchedEffect/flatMapLatest theo owner phù hợp
  iOS: .task(id:) + Task cancellation + identity guard

Cần dừng đọc khi app/scene vào background?
  Android: Lifecycle minActiveState hoặc chính sách service
  iOS: scenePhase/visibility gate riêng

Cần lưu ghi chú hoặc đồng bộ dù user Back?
  Cả hai: commit local DB + outbox, owner nghiệp vụ rõ,
          work scheduling/recovery theo chính sách OS

Cần dữ liệu qua process death?
  Cả hai: persistence/restore, không trông vào StateFlow/Task RAM
~~~

**Kết luận:** **thu thập StateFlow theo vòng đời trên Android** và **hủy tác vụ khi rời màn hình SwiftUI** cùng giải quyết việc *không làm UI work không cần thiết*, nhưng áp dụng ở **những ranh giới sở hữu khác nhau**. Android lifecycle-aware collection bật/tắt **collector** theo LifecycleOwner và SharingStarted policy quyết định tuổi thọ upstream; SwiftUI .task(id:) sở hữu **Task** theo View identity và việc hủy cần sự hợp tác của AsyncSequence/adapter. Một ứng dụng sổ tay native đáng tin phải đồng thời **dừng đúng read-side observation, từ chối kết quả cũ, giữ Save/outbox bền vững, khôi phục từ storage và không lộ dữ liệu khi session thay đổi**. Những kết quả đó, chứ không phải sự giống nhau của cú pháp Kotlin và Swift, là tiêu chí so sánh kiến trúc Android–iOS.
