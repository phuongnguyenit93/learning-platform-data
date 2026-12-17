# Phân biệt trạng thái tạm thời, trạng thái màn hình và dữ liệu bền vững

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **trạng thái UI tạm thời**, **trạng thái của một màn hình/luồng điều hướng** và **dữ liệu nghiệp vụ phải được lưu bền vững** bằng thời gian sống, phạm vi sở hữu và hậu quả khi mất dữ liệu.
2. Chọn cách giữ/khôi phục state hợp lý trên **Android (Jetpack Compose, ViewModel, SavedStateHandle, Room, DataStore)** và **iOS (SwiftUI, @State, @SceneStorage, @StateObject, repository, UserDefaults/Keychain)**.
3. Tổ chức **một nguồn sự thật**, luồng dữ liệu một chiều, state hoisting, sự kiện điều hướng và state machine cho các tình huống loading, lỗi, offline và đồng bộ.
4. Giải thích khác nhau giữa **xoay màn hình, đổi tab, app vào nền, scene bị đóng, tiến trình bị chấm dứt và người dùng đăng xuất**.
5. Thiết kế và kiểm thử luồng lưu nháp/đồng bộ offline để không mất giao dịch, không nhân đôi bản ghi và không nhầm “đã lưu trên thiết bị” với “đã đồng bộ”.

Trong **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android và iOS thường có nhiều màn hình, dùng SDK gốc, phải xin quyền, lưu dữ liệu khi offline và phối hợp tác vụ nền. Gần như mọi lỗi khó chịu trong điều hướng đều có câu hỏi nền tảng: **state này thực sự thuộc về ai, cần tồn tại bao lâu, và nguồn nào được quyền quyết định giá trị đúng?**

Ví dụ, người dùng đang nhập từ khóa tìm phiếu, mở màn hình chi tiết và chỉnh sửa số lượng trong kho khi mất mạng. Nếu app xoay màn hình, từ khóa có thể nên được giữ; nếu app bị hệ điều hành chấm dứt, phiếu đã nhấn **Lưu** nhất định phải còn; nếu server xác nhận đồng bộ, mọi màn hình đang mở phải phản ánh đúng trạng thái đó. Không thể giải quyết tất cả bằng một biến `@State`, `remember` hay một singleton.

**Nguyên tắc:** *phạm vi và thời gian sống của state phải phù hợp với giá trị của thông tin*. Một dữ liệu có thể được **hiển thị** ở màn hình nhưng có **nguồn sự thật** nằm trong database. Cần tách hai khái niệm này.

## 1. Ba nhóm state và câu hỏi phân loại

### 1.1. Trạng thái tạm thời (ephemeral UI state)

Đây là giá trị phục vụ **tương tác tức thời** của một component hoặc vùng UI: một menu đang mở, tab đang hover/được chọn, hiệu ứng kéo thả, trạng thái focus, animation, phần tử đang được highlight hoặc popup thông báo.

Đặc điểm:

- Thường được sở hữu bởi **view/composable/component**.
- Có thể tái tạo hoặc mất đi mà không vi phạm cam kết lưu dữ liệu nghiệp vụ.
- Không nên được gửi lên backend, ghi vào DB hoặc chia sẻ giữa nhiều màn hình nếu không có yêu cầu cụ thể.
- Một số giá trị có thể được **khôi phục nhẹ** khi xoay màn hình, nhưng điều đó không biến chúng thành dữ liệu bền vững.

Ví dụ: `isFilterMenuExpanded = true`. Nếu app bị tắt và mở lại, menu đóng không làm sai một đơn hàng nào.

### 1.2. Trạng thái màn hình (screen / presentation state)

Đây là **bức tranh hiện tại của một màn hình hoặc một luồng**: ID phiếu đang xem, bộ lọc tìm kiếm, trạng thái đang tải, danh sách hiển thị, lỗi cần báo, lựa chọn người dùng chưa xác nhận, trạng thái điều hướng và một số bản nháp đang chỉnh sửa.

Đặc điểm:

- Thường do **screen state holder/ViewModel/presenter** hoặc owner của một navigation flow quản lý.
- Có thể là **giá trị được suy ra từ repository**, chứ không nhất thiết là dữ liệu riêng cần lưu.
- Phạm vi có thể kéo dài khi view được tạo lại, nhưng không tự động bền vững qua **process death**.
- Cần xác định phần nào nên restore từ state nhỏ và phần nào phải **tải lại** từ kho dữ liệu chính.

Ví dụ: `DocumentScreenState.Content(document, isRefreshing, errorMessage)`. `document` lấy từ repository; `isRefreshing` do luồng đang hoạt động quyết định; `errorMessage` là phản hồi UI. Không nên lấy toàn bộ object màn hình làm cơ sở dữ liệu.

### 1.3. Dữ liệu bền vững (durable / persistent data)

Đây là thông tin **phải tồn tại theo cam kết nghiệp vụ** dù view đóng, app chuyển nền, tiến trình bị hệ điều hành dừng hoặc thiết bị khởi động lại: phiếu đã lưu, file ảnh đã chụp, bản nháp phải giữ, hàng đợi gửi dữ liệu, trạng thái xác nhận server và dữ liệu cần đồng bộ.

Đặc điểm:

- Nằm trong **repository** với cơ chế lưu trữ phù hợp như database, file và kho credential.
- Có hợp đồng đọc/ghi, xác thực, migration, phân quyền, xử lý lỗi và đồng bộ.
- Không lấy RAM, `ViewModel`, `SavedStateHandle` hay `@SceneStorage` làm bản sao duy nhất.
- “Bền vững” không đồng nghĩa “vĩnh viễn”: xóa tài khoản, logout, hết hạn lưu giữ hoặc người dùng xóa dữ liệu vẫn phải theo chính sách sản phẩm.

### 1.4. Bảng phân loại trực quan

| Giá trị | Nhóm phù hợp | Owner / nguồn sự thật | Nếu app bị chấm dứt |
| --- | --- | --- | --- |
| Menu bộ lọc đang mở | Tạm thời | UI component | Có thể đóng lại. |
| Focus của ô tìm kiếm | Tạm thời | UI component | Thường không cần khôi phục tuyệt đối. |
| Từ khóa tìm kiếm chưa xác nhận | Màn hình hoặc UI tạm thời | State holder của màn hình | Khôi phục nếu UX yêu cầu; không phải giao dịch. |
| ID phiếu đang xem | Màn hình/điều hướng | Route/Navigation state | Có thể lưu ID nhỏ, sau đó tải lại và kiểm tra quyền. |
| Danh sách phiếu đang hiển thị | Màn hình **dẫn xuất** | Repository + phép lọc/sắp xếp | Đọc lại nguồn chính, không cần lưu cả danh sách trong navigation. |
| Spinner đang chạy | Màn hình/tạm thời | State của thao tác hiện hành | Phải **tính lại**, không restore là đang tải mãi. |
| Lỗi “Không có mạng” vừa hiển thị | Màn hình | State kết quả thao tác | Có thể thử lại; không nhất thiết hiển thị sau cold launch. |
| Đơn hàng đã nhấn Lưu khi offline | **Bền vững** | Local DB/repository | Vẫn phải có. |
| Ảnh biên nhận đã ghi thành công | **Bền vững** | File storage + metadata repository | Vẫn có hoặc có chính sách xử lý lỗi rõ. |
| Số lượng phiếu chờ đồng bộ | Màn hình **dẫn xuất** | Query từ DB/outbox | Tính lại từ kho bền vững. |
| Trạng thái `pending/synced` của giao dịch | **Bền vững** | DB và xác nhận server | Không thay đổi chỉ vì UI bị tái tạo. |
| Chủ đề sáng/tối do người dùng chọn | Thiết lập bền theo ứng dụng | DataStore/UserDefaults hoặc settings repository | Khôi phục sau khởi động. |
| Token đăng nhập | Dữ liệu nhạy cảm có chính sách lưu | Android secure storage/Keystore; iOS Keychain | Phụ thuộc chính sách phiên, tuyệt đối không nhét vào route. |

**Lưu ý về ngôn ngữ:** “trạng thái màn hình” mô tả **chức năng**, không phải một loại storage. Một state màn hình có thể bao gồm tham chiếu tới **dữ liệu đã lưu bền vững**. Điều cần phân biệt là **bản sao hiển thị** so với **nguồn sự thật**.

## 2. Cách quyết định state nên ở đâu

Với mỗi giá trị, hãy hỏi lần lượt:

1. **Nếu giá trị mất khi đóng view, người dùng có mất công hoặc mất dữ liệu đã cam kết không?** Nếu có, cân nhắc lưu nháp/giao dịch bền vững.
2. **Có nhiều màn hình/scene cùng cần giá trị và cần nhất quán không?** Nếu có, chủ sở hữu thường ở một state holder chia sẻ hoặc repository, không phải một view con.
3. **Có thể tính lại từ dữ liệu khác không?** Nếu có, ưu tiên **derived state**, đừng lưu thêm một bản sao khó đồng bộ.
4. **Có phải trạng thái thuần UI không?** Ví dụ menu mở/đóng; giữ gần component nhất có thể.
5. **Có cần phục hồi sau thay đổi cấu hình hay process death không?** Chọn cơ chế restore cho **tham số nhỏ**, nhưng dữ liệu nghiệp vụ phải có storage bền.
6. **Có liên quan đến bảo mật/quyền không?** Credential, quyền truy cập và ownership của tài khoản phải do thành phần thích hợp xác minh, không tin dữ liệu từ route hoặc cờ UI.

### 2.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Một giá trị cần giữ"] --> B{"Là dữ liệu nghiệp vụ phải tồn tại sau khi app tắt?"}
    B -->|Có| C["Repository + DB / File / Secure Storage"]
    B -->|Không| D{"Cần chia sẻ / giữ xuyên nhiều màn hình?"}
    D -->|Có| E["Screen/Flow state holder hoặc owner ở cấp điều hướng"]
    D -->|Không| F["UI component state"]
    E --> G{"Có thể tính từ repository?"}
    G -->|Có| H["Derived state: observe rồi render"]
    G -->|Không| I["Giữ state phù hợp, restore tham số nhỏ khi cần"]
    F --> J{"Cần giữ qua cấu hình/recreation?"}
    J -->|Có| K["rememberSaveable / @SceneStorage khi phù hợp"]
    J -->|Không| L["remember / @State"]
```

Sơ đồ chỉ hướng dẫn phân loại. Một chức năng có thể chứa cả ba loại cùng lúc; ví dụ màn hình chỉnh sửa phiếu có **focus tạm thời**, **trạng thái form màn hình** và **bản nháp đã autosave vào DB**.

### 2.2. Phân biệt thời gian sống và phạm vi truy cập

**Thời gian sống** nói giá trị cần tồn tại bao lâu. **Phạm vi** nói ai được quyền đọc/ghi nó. Một từ khóa tìm kiếm có thể cần sống qua xoay màn hình nhưng chỉ thuộc một màn hình. Một phiếu đã lưu cần sống qua app restart nhưng không vì vậy mà mọi tài khoản trên thiết bị đều được đọc.

Không đẩy tất cả state lên singleton để “giữ lâu hơn”: singleton dễ vô tình sống cùng tiến trình, giữ controller/context cũ, gây rò rỉ và tạo **chia sẻ ngoài ý muốn giữa nhiều scene**. Cũng không lưu mọi biến vào database chỉ để đối phó với việc app đóng.

## 3. Luồng dữ liệu một chiều và nguồn sự thật

Một mô hình phổ biến khi tổ chức Android Compose hoặc iOS SwiftUI:

```mermaid
flowchart TD
    U["User action: Lưu / Tìm / Mở phiếu"] --> P["UI Event / Presenter / ViewModel"]
    P --> D["Use case: validation và quy tắc"]
    D --> R["Repository: single source of truth"]
    R --> DB["Local DB + Files + Outbox"]
    R --> NET["API / Sync Engine khi có điều kiện"]
    DB --> R
    NET --> R
    R --> S["Screen State / Derived State"]
    S --> V["SwiftUI View / Compose UI"]
    V -->|Sự kiện tiếp theo| U
```

**Luồng dữ liệu một chiều** (*unidirectional data flow*) không nhất thiết yêu cầu một thư viện kiến trúc duy nhất. Nó làm rõ:

- **Sự kiện:** người dùng bấm Lưu, chọn phiếu, thay đổi bộ lọc.
- **Ý định/command:** ViewModel yêu cầu use case thực hiện thao tác.
- **Kết quả nghiệp vụ:** repository ghi hoặc đọc dữ liệu, có thể phát trạng thái mới.
- **State render:** UI nhận snapshot hiện tại và mô tả giao diện.
- **Hiệu ứng một lần:** điều hướng, hiển thị snackbar/haptic, yêu cầu hệ thống.

### 3.1. Không nhân bản nguồn sự thật

**Phản mẫu:**

```text
Compose screen A: document.isSynced = true
SwiftUI / UIKit screen B: document.isSynced = false
Repository: document.pending = true
```

Nếu ba nơi đều có quyền sửa trường `isSynced`, trạng thái trở nên khó xác định. Thay vào đó, repository lưu `SyncStatus` và phát thay đổi cho mọi màn hình; các UI chuyển đổi nó thành nhãn, icon và màu.

**Ví dụ:** khi network request hoàn tất, không cho callback trực tiếp gán màu xanh cho một widget rồi bỏ qua database. Hãy cập nhật kết quả nghiệp vụ ở repository, sau đó UI render lại theo trạng thái mới.

### 3.2. State và event không giống nhau

| Loại | Ví dụ | Xử lý |
| --- | --- | --- |
| **State** | `DocumentUiState.Content(document)`, `isLoading`. | Có thể được quan sát và render lại nhiều lần. |
| **Event từ UI** | `SaveClicked`, `RefreshRequested`. | Chuyển thành command có xử lý. |
| **Side effect một lần** | Mở trang chi tiết, thông báo “Đã lưu”, rung phản hồi. | Có owner và cơ chế tiêu thụ hợp lệ; không phát lại chỉ vì UI recomposition. |
| **Kết quả nghiệp vụ bền vững** | Phiếu đã ghi vào DB, server xác nhận đồng bộ. | Ghi vào repository và phát trạng thái hiện tại. |

Đặc biệt, **một snack bar không nên được lưu như “state hiển thị vĩnh viễn” nếu cứ render lại là hiện lại**. Tuy nhiên cũng không biến lỗi ghi dữ liệu quan trọng thành event mất đi được: lỗi cần hành động có thể phải giữ trong screen state cho đến khi người dùng xử lý.

## 4. Android Compose: trạng thái tạm thời và state hoisting

Compose thường mô tả UI qua `@Composable`, sử dụng `remember` cho giá trị tạm thời gắn với vị trí/identity trong composition.

### 4.1. Trạng thái tạm thời bằng remember

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue

@Composable
fun FilterMenuExample() {
    var expanded by remember { mutableStateOf(false) }
    Column {
        Button(onClick = { expanded = !expanded }) {
            Text(if (expanded) "Đóng bộ lọc" else "Mở bộ lọc")
        }
        if (expanded) Text("Nội dung bộ lọc")
    }
}
```

Biến `expanded` là **UI state**, không có lý do ghi database. Nếu composable rời composition và xuất hiện lại, state có thể được tạo mới. Nếu xoay màn hình cần giữ lựa chọn, xem `rememberSaveable`; tuy nhiên đừng dùng nó chỉ vì sợ mất mọi biến.

### 4.2. rememberSaveable dành cho state UI nhỏ

```kotlin
import androidx.compose.material3.OutlinedTextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun DocumentSearchBox() {
    var query by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = query,
        onValueChange = { query = it },
        label = { androidx.compose.material3.Text("Tìm phiếu") }
    )
}
```

`rememberSaveable` dùng cơ chế lưu/khôi phục state **nhỏ, phù hợp saveability**. Nó có thể hỗ trợ recreation và một số kịch bản hệ thống khôi phục state sau process death, nhưng **không bảo đảm dữ liệu nghiệp vụ được ghi vĩnh viễn** và không thay `Room`/repository. Không đưa bitmap, danh sách hàng nghìn phiếu hoặc secret vào saved state `Bundle`; giới hạn giao tiếp và quy tắc khôi phục có thể gây lỗi.

### 4.3. Nâng state lên owner phù hợp (state hoisting)

Khi thành phần con cần thay đổi bộ lọc do màn hình sở hữu, truyền **value + callback**:

```kotlin
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.foundation.layout.Row
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun PendingFilter(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    Row {
        Text("Chỉ phiếu chờ đồng bộ")
        Switch(checked = checked, onCheckedChange = onCheckedChange)
    }
}

@Composable
fun DocumentListFilters() {
    var pendingOnly by rememberSaveable { mutableStateOf(false) }
    PendingFilter(
        checked = pendingOnly,
        onCheckedChange = { pendingOnly = it }
    )
}
```

Đây là ví dụ **state hoisting**: `PendingFilter` là thành phần thuần giao diện, parent quyết định state. Khi bộ lọc trở thành một phần của route/screen state, owner có thể chuyển lên ViewModel hoặc navigation state holder, nhưng không cần lập tức đưa nó vào DB.

### 4.4. Recomposition không phải sự kiện nghiệp vụ

Compose có thể thực hiện **recomposition** khi state/theme thay đổi. Không viết code gọi API trực tiếp mỗi lần composable được dựng lại. Side effect nên nằm trong event handler, ViewModel hoặc effect được gắn key/vòng đời đúng.

```kotlin
// Phản mẫu: không gọi lưu phiếu trong thân composable.
@Composable
fun WrongDocumentScreen(repository: DocumentRepository) {
    // repository.saveDocument(...)  // Có thể bị gọi lại vì recomposition.
}
```

Nếu dùng `LaunchedEffect(documentId)`, chỉ dùng cho **tác vụ có quan hệ rõ với identity và lifecycle**; đừng để việc đổi theme, scroll hoặc một update UI bất kỳ tạo bản ghi mới. Các công việc cần hoàn tất bền vững phải được điều phối độc lập với composition.

## 5. Android: ViewModel, SavedStateHandle và screen state

`ViewModel` là nơi thường phù hợp để tổ chức **presentation logic và state của một màn hình**. Trong Android, ViewModel thường được giữ qua **configuration changes** như xoay màn hình, nhưng **không tồn tại qua process death**.

`SavedStateHandle` hỗ trợ lưu/khôi phục những **tham số nhỏ và state UI** theo cơ chế saved state, ví dụ document ID hoặc bộ lọc. Khi hệ thống có cơ hội lưu state, dữ liệu có thể được khôi phục sau khi tạo lại màn hình, nhưng **không nên coi SavedStateHandle là database** hoặc cam kết lưu sau mọi dạng đóng app/force-stop.

### 5.1. Ví dụ state của màn hình chi tiết

```kotlin
sealed interface DocumentUiState {
    data object Loading : DocumentUiState
    data class Content(val document: DocumentRecord) : DocumentUiState
    data object NotFound : DocumentUiState
    data class Failure(val message: String) : DocumentUiState
}

data class DocumentRecord(
    val id: Long,
    val title: String,
    val syncStatus: SyncStatus
)

enum class SyncStatus { LOCAL_PENDING, SYNCING, SYNCED, FAILED }
```

Mô hình này biểu diễn **trạng thái render**, nhưng `DocumentRecord` nên đến từ repository. Không tạo một trường `isSynced` thứ hai ở ViewModel rồi cho phép hai trường mâu thuẫn.

### 5.2. ViewModel quan sát repository theo route ID

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

interface DocumentRepository {
    fun observeDocument(id: Long): Flow<DocumentRecord?>
    suspend fun saveQuantity(id: Long, quantity: Int): Result<Unit>
}

class DocumentViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: DocumentRepository
) : ViewModel() {
    // Ví dụ một route truyền id dạng String.
    private val documentId =
        savedStateHandle.get<String>("documentId")?.toLongOrNull()

    private val source: Flow<DocumentUiState> =
        if (documentId == null || documentId <= 0L) {
            flowOf(DocumentUiState.NotFound)
        } else {
            repository.observeDocument(documentId)
                .map { document: DocumentRecord? ->
                    if (document == null) DocumentUiState.NotFound
                    else DocumentUiState.Content(document)
                }
        }

    val uiState: StateFlow<DocumentUiState> = source
        .catch {
            emit(DocumentUiState.Failure("Không đọc được phiếu"))
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000L),
            initialValue = DocumentUiState.Loading
        )
}
```

Đoạn code minh họa hợp đồng **repository phát Flow** và ViewModel chuyển dữ liệu thành state. Cần dependency injection/Factory để tạo ViewModel với `DocumentRepository`, route phải cấu hình khóa `documentId` tương ứng, và implementation database cần phát dữ liệu sau khi ghi. `Data object` yêu cầu phiên bản Kotlin hỗ trợ cú pháp; nếu project cũ, thay bằng `object`. Ví dụ chưa có giao diện đầy đủ, validation quyền xem phiếu hay cơ chế ghi.

Trong screen Compose:

```kotlin
@Composable
fun DocumentDetailRoute(
    model: DocumentViewModel,
    onBack: () -> Unit
) {
    val state by model.uiState.collectAsStateWithLifecycle()
    when (val screen = state) {
        DocumentUiState.Loading -> CircularProgressIndicator()
        DocumentUiState.NotFound -> Text("Không tìm thấy phiếu")
        is DocumentUiState.Failure -> Text(screen.message)
        is DocumentUiState.Content ->
            DocumentContent(document = screen.document, onBack = onBack)
    }
}
```

Đoạn hiển thị là **khung mã sử dụng**: giả định project đã import Compose Material 3, `getValue`, Lifecycle Compose và định nghĩa `DocumentContent`. `collectAsStateWithLifecycle` giúp điều chỉnh việc collect state theo lifecycle UI; nó **không** biến Flow hay biến UI thành storage bền vững.

### 5.3. Khôi phục trạng thái sau process death

Ví dụ màn hình chi tiết cần khôi phục:

1. Navigation lưu/khôi phục **ID phiếu** phù hợp trong route và saved state.
2. ViewModel mới được tạo khi app khởi chạy lại, đọc `documentId` từ route/SavedStateHandle.
3. Repository đọc phiếu từ **Room/database** hoặc nguồn lưu bền.
4. Screen render loading → content/not found/error.
5. Nếu phiếu thuộc tài khoản khác hoặc đã bị xóa, không hiển thị dữ liệu cũ chỉ vì route ID tồn tại.

**ViewModel sống qua xoay màn hình ≠ ViewModel sống qua process death.** Tương tự, việc `SavedStateHandle` có thể khôi phục ID không có nghĩa toàn bộ tài liệu chưa lưu trong RAM đã an toàn.

## 6. Android: lưu dữ liệu bền vững ở đúng công cụ

| Công cụ | Dữ liệu phù hợp | Không nên lạm dụng |
| --- | --- | --- |
| **Room / SQLite** | Phiếu, quan hệ dữ liệu, outbox đồng bộ, timestamp/version và transaction. | Không cần lưu trạng thái menu hover hay spinner. |
| **File storage trong sandbox** | Ảnh/biên nhận lớn, tệp xuất, cache có chính sách dọn. | Không truyền toàn bộ bytes file qua saved state. |
| **DataStore** | Cài đặt nhỏ như chọn theme, chế độ hiển thị mặc định, tùy chọn không nhạy cảm. | Không thay một DB quan hệ cho nhiều phiếu và không lưu token thô thiếu bảo vệ. |
| **Keystore và cơ chế lưu credential an toàn** | Khóa mã hóa/credential theo mô hình bảo vệ đã chọn. | Không đặt bí mật vào extras, route, logs hay plain UserPreferences. |
| **SavedStateHandle / rememberSaveable** | ID và state UI nhỏ cần khôi phục. | Không coi là nguồn nghiệp vụ bền vững. |
| **WorkManager** | Điều phối công việc nền có thể trì hoãn và cần sống qua khởi động lại theo điều kiện. | Không bảo đảm thực thi ngay, không thay outbox/DB. |

### 6.1. Ví dụ entity và DAO cho phiếu offline

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "documents")
data class DocumentEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val localRevision: Long,
    val syncStatus: String
)

@Dao
interface DocumentDao {
    @Query("SELECT * FROM documents WHERE id = :id")
    fun observeDocument(id: Long): Flow<DocumentEntity?>

    @Query("SELECT COUNT(*) FROM documents WHERE syncStatus = 'PENDING'")
    fun observePendingCount(): Flow<Int>
}
```

Mã trên là **schema tối giản** để hiểu thời gian sống và quan sát dữ liệu; ứng dụng thực phải có migration, thao tác ghi thông qua DAO, kiểm soát transaction, versioning, bảo vệ dữ liệu và mapping sang domain model. Việc lưu trạng thái là chuỗi `"PENDING"` trong ví dụ chỉ để minh họa query; production nên thống nhất một hợp đồng enum/adapter và dữ liệu lịch sử khi đổi schema.

### 6.2. Transaction và outbox

Khi lưu phiếu cần đồng bộ:

1. Xác thực dữ liệu.
2. Ghi bản ghi local và **đánh dấu pending**.
3. Ghi một **outbox operation** mô tả việc cần gửi, với ID/idempotency key thích hợp.
4. Đảm bảo các bước liên quan được ghi **trong một transaction** hoặc có cơ chế nhất quán tương đương.
5. Chỉ báo “Đã lưu trên thiết bị” khi ghi đã thành công; đồng bộ sau bằng service nền khi điều kiện cho phép.

Nếu app crash sau khi ghi phiếu nhưng trước khi ghi outbox, dữ liệu có thể không bao giờ được gửi. Nếu ghi outbox trước mà không ghi phiếu, hàng đợi có thể tham chiếu dữ liệu không tồn tại. Đây là lý do **transaction nghiệp vụ** quan trọng hơn việc gọi WorkManager ngay khi user bấm Lưu.

## 7. iOS SwiftUI: @State, @Binding, @SceneStorage và state holder

SwiftUI thường tạo giao diện từ `View` value, có thể đánh giá lại `body` nhiều lần. State phải được gắn vào owner/identity phù hợp thay vì hy vọng một biến cục bộ trong hàm `body` được giữ mãi.

### 7.1. State nhỏ nằm ở View

```swift
import SwiftUI

struct DocumentFilterView: View {
    @State private var isFilterPresented = false

    var body: some View {
        Button("Bộ lọc") {
            isFilterPresented = true
        }
        .sheet(isPresented: $isFilterPresented) {
            Text("Các tiêu chí lọc")
                .padding()
        }
    }
}
```

`@State` rất hợp với Boolean điều khiển sheet. Không lưu Boolean đó vào database chỉ vì có cơ chế lưu. Nếu view bị loại khỏi cây, state có thể bị mất theo identity; đối với menu lọc, mất state có thể là hành vi mong đợi.

### 7.2. @Binding: view con đọc/ghi state của parent

```swift
import SwiftUI

struct PendingOnlyToggle: View {
    @Binding var isOn: Bool

    var body: some View {
        Toggle("Chỉ phiếu chờ đồng bộ", isOn: $isOn)
    }
}

struct ListFilterScreen: View {
    @State private var pendingOnly = false

    var body: some View {
        PendingOnlyToggle(isOn: $pendingOnly)
    }
}
```

Đây là state hoisting trên SwiftUI: view con không giữ một bản Boolean riêng và tự đồng bộ tay. Nếu bộ lọc cần khôi phục riêng cho từng cửa sổ, parent có thể chọn `@SceneStorage` theo nhu cầu.

### 7.3. @SceneStorage có phạm vi và bảo đảm khác database

```swift
import SwiftUI

struct DocumentSceneRoot: View {
    @SceneStorage("selectedDocumentID")
    private var selectedDocumentID = 0

    var body: some View {
        VStack {
            Text("Phiếu đang xem: \(selectedDocumentID)")
            Button("Mở phiếu 42") {
                selectedDocumentID = 42
            }
        }
    }
}
```

`@SceneStorage` dùng cho **state UI nhỏ theo scene**, giúp hệ thống khôi phục trong những tình huống phù hợp. Một iPad có nhiều cửa sổ có thể có **ID đang xem khác nhau**. Đây không phải cơ sở dữ liệu offline, không phải nơi lưu mã truy cập, và không nên chứa cả phiếu hoặc file ảnh. Sau restore, phải **đọc lại phiếu từ repository và kiểm tra quyền truy cập**.

### 7.4. @StateObject, @ObservedObject và Observation

| Công cụ | Ai sở hữu state? | Dùng khi |
| --- | --- | --- |
| `@State` | SwiftUI view sở hữu giá trị UI. | Menu, field đơn giản, sheet, selection. |
| `@Binding` | Owner khác cung cấp kết nối đọc/ghi. | Component con sửa state do cha quản lý. |
| `@StateObject` | View sở hữu `ObservableObject` truyền thống theo identity. | Màn hình khởi tạo presentation model và cần giữ qua các lần cập nhật `View`. |
| `@ObservedObject` | Owner bên ngoài sở hữu `ObservableObject`. | Parent/coordinator inject model. |
| `@EnvironmentObject` | Object được inject trong cây môi trường. | State chung trong phạm vi được thiết kế; phải bảo đảm injection. |
| `@Observable` / `@Bindable` | Observation hiện đại, với yêu cầu phiên bản iOS tương ứng (đặc biệt từ iOS 17). | Dự án chọn hệ Observation và deployment target phù hợp. |
| `@AppStorage` | Thiết lập đơn giản qua UserDefaults. | Lựa chọn theme hoặc cài đặt không nhạy cảm. |

**Không có wrapper nào tự biến mọi giá trị thành dữ liệu bền vững.** `@StateObject` giúp object được duy trì theo identity của view, nhưng khi tiến trình bị chấm dứt, object trong RAM vẫn biến mất.

### 7.5. Ví dụ model iOS tách khỏi nơi lưu

```swift
import Foundation
import SwiftUI

struct DocumentSnapshot {
    let id: Int
    let title: String
    let isPending: Bool
}

protocol DocumentStore {
    func loadDocument(id: Int) async throws -> DocumentSnapshot?
}

@MainActor
final class DocumentDetailModel: ObservableObject {
    enum ScreenState {
        case loading
        case content(DocumentSnapshot)
        case notFound
        case error(String)
    }

    @Published private(set) var state: ScreenState = .loading
    private let store: any DocumentStore
    private let documentID: Int
    private var generation = 0

    init(documentID: Int, store: any DocumentStore) {
        self.documentID = documentID
        self.store = store
    }

    func reload() async {
        generation += 1
        let expected = generation
        state = .loading

        do {
            let snapshot = try await store.loadDocument(id: documentID)
            guard !Task.isCancelled, generation == expected else { return }
            if let snapshot {
                state = .content(snapshot)
            } else {
                state = .notFound
            }
        } catch is CancellationError {
            // Không coi một lần hủy có chủ đích là lỗi mạng.
        } catch {
            guard !Task.isCancelled, generation == expected else { return }
            state = .error("Không đọc được phiếu")
        }
    }
}
```

Đoạn mã minh họa model **trình bày**, chưa gồm storage implementation hoặc điều hướng. `DocumentStore` phải dùng dữ liệu bền vững (ví dụ SwiftData/Core Data/file tùy yêu cầu), và actor/thread của implementation cần tuân thủ hợp đồng concurrency được chọn. `generation` giúp không nhận kết quả cũ khi nhiều lần reload; nếu task bị hủy giữa chừng, UI cũng cần chính sách reset/loading phù hợp để không đứng mãi ở trạng thái không có đường phục hồi.

View nhận model:

```swift
import SwiftUI

struct DocumentDetailScreen: View {
    @StateObject private var model: DocumentDetailModel

    init(documentID: Int, store: any DocumentStore) {
        _model = StateObject(
            wrappedValue: DocumentDetailModel(
                documentID: documentID,
                store: store
            )
        )
    }

    var body: some View {
        Group {
            switch model.state {
            case .loading:
                ProgressView("Đang tải phiếu…")
            case .notFound:
                Text("Không tìm thấy phiếu")
            case .error(let message):
                Text(message)
            case .content(let document):
                VStack {
                    Text(document.title)
                    Text(document.isPending
                         ? "Đã lưu trên thiết bị · Chờ đồng bộ"
                         : "Trạng thái khác")
                }
            }
        }
        .task {
            await model.reload()
        }
    }
}
```

**Giới hạn ví dụ:** `isPending == false` không đủ để kết luận server đã xác nhận, vì có thể là trạng thái đang gửi hoặc lỗi; màn hình production nên dùng enum `SyncStatus` đầy đủ. Khi màn hình điều hướng sang **documentID khác** mà instance được SwiftUI tái sử dụng, phải có chiến lược identity/model update phù hợp; đừng cho model của phiếu A hiển thị dưới route B.

## 8. iOS: UserDefaults, Keychain, database và file

| Nguồn lưu | Phù hợp với | Không phù hợp với |
| --- | --- | --- |
| **SwiftData / Core Data / SQLite** | Dữ liệu nghiệp vụ, quan hệ, truy vấn, phiên bản hóa và migration theo thiết kế. | Animation, trạng thái focus hoặc menu mở. |
| **File storage trong sandbox** | Ảnh, PDF, dữ liệu lớn có chính sách bảo vệ/dọn dẹp. | Một trường Bool UI đơn giản. |
| **UserDefaults / @AppStorage** | Thiết lập nhỏ như theme, bộ lọc mặc định, tùy chọn không nhạy cảm. | Hàng đợi nghiệp vụ phức tạp, token/mật khẩu hoặc file lớn. |
| **Keychain** | Credential và dữ liệu bí mật theo chính sách bảo vệ truy cập. | Trạng thái UI tạm hoặc database giao dịch lớn. |
| **@SceneStorage** | Route ID, selection hoặc state UI nhỏ thuộc một scene. | Nguồn dữ liệu nghiệp vụ hoặc cơ chế giao dịch. |
| **BGTaskScheduler / background URLSession** | Cơ chế thực thi nền đúng trường hợp và điều kiện hệ thống. | Không phải storage, không bảo đảm chạy ngay hoặc đúng giờ. |

**Chú ý iPad đa cửa sổ:** mỗi `WindowGroup` scene có thể đang ở route/bộ lọc khác nhau, nhưng **repository và database dùng chung** phải có quy tắc nhất quán. Nếu một cửa sổ sửa phiếu, cửa sổ khác cần quan sát hoặc tải lại state từ nguồn chính, không lưu hai bản độc lập rồi âm thầm ghi đè.

### 8.1. Autosave bản nháp: chọn đúng thời điểm

Một form nhập số lượng có thể bắt đầu bằng state tạm:

```swift
@State private var quantityText = ""
@State private var isDirty = false
```

Nhưng nếu người dùng được hứa **“bản nháp sẽ được giữ khi đóng ứng dụng”**, cần thêm cơ chế ghi **vào kho bền vững**. Ví dụ:

- Debounce thay đổi để không ghi mỗi ký tự nếu I/O tốn kém.
- Khi người dùng bấm “Lưu nháp”, ghi có xác nhận và báo kết quả.
- Khi rời màn hình, cho biết còn thay đổi chưa lưu hoặc kích hoạt lưu theo chính sách rõ ràng.
- Khi app bị chấm dứt trước một lần autosave chưa được cam kết, phải minh bạch rằng phần chưa lưu **có thể mất**.
- Khi form mở lại, nạp bản nháp từ repository, không chỉ dựa vào `@State` của màn hình cũ.

Không gắn lời hứa bảo toàn bản nháp vào `sceneDidEnterBackground`, vì callback dọn dẹp không bảo đảm xảy ra trước crash/process termination.

## 9. Điều hướng mang tham số, không mang cả dữ liệu nghiệp vụ

Điều hướng là một loại **screen/flow state**: màn hình hiện tại, back stack, route đang mở, màn hình modal và các tham số định tuyến. Nó có thể cần restore, nhưng không nên biến navigation path thành nơi lưu toàn bộ object.

### 9.1. Chỉ gửi ID hoặc tham số nhỏ

**Android Navigation Compose:** route có thể mang ID:

```kotlin
// Ví dụ dạng String route; cần khai báo pattern và xử lý URI đúng.
navController.navigate("documents/$documentId")
```

**iOS SwiftUI:** `NavigationStack` có thể dùng dữ liệu định danh:

```swift
import SwiftUI

enum AppRoute: Hashable {
    case document(id: Int)
    case settings
}

struct DocumentListNavigation: View {
    @State private var path: [AppRoute] = []

    var body: some View {
        NavigationStack(path: $path) {
            Button("Mở phiếu 42") {
                path.append(.document(id: 42))
            }
            .navigationDestination(for: AppRoute.self) { route in
                switch route {
                case .document(let id):
                    Text("Tải phiếu số \(id) từ repository")
                case .settings:
                    Text("Cài đặt")
                }
            }
        }
    }
}
```

Đoạn mã chỉ thể hiện cách lưu **route**; màn hình chi tiết thật phải đọc dữ liệu từ repository, xử lý loading/not found và kiểm tra phân quyền. `NavigationStack` đòi hỏi phiên bản iOS hỗ trợ (iOS 16 trở lên). Không suy rằng `path` ở `@State` chắc chắn được khôi phục sau mọi dạng process death; muốn restore cần chọn cơ chế lưu route nhỏ tương thích và kiểm tra tính hợp lệ khi mở lại.

### 9.2. Phân biệt navigation state và dữ liệu mở từ route

```text
Route: documents/42
  ↓
ViewModel nhận ID 42
  ↓
Repository kiểm tra user và đọc Document #42
  ↓
UI render: Loading / Content / NotFound / Forbidden / Error
```

Nếu phiếu 42 đã bị xóa, người dùng đổi tài khoản hoặc quyền truy cập thay đổi, route vẫn có thể được restore nhưng **không được tái hiển thị dữ liệu cũ thiếu kiểm tra**. Một ID từ deep link/notification không phải bằng chứng được phép truy cập.

### 9.3. Side effect điều hướng không phải state database

Một nút `Save` có thể tạo hai kết quả:

1. Repository ghi thành công → state của phiếu được cập nhật.
2. UI quyết định quay về màn hình danh sách và hiện thông báo “Đã lưu”.

Nếu việc ghi thất bại, không điều hướng như đã thành công. Nếu framework render lại, không được tự chạy lại điều hướng vì một Boolean `shouldNavigate = true` chưa được tiêu thụ đúng. Hãy thiết kế event/navigation owner hoặc route state có quy tắc rõ, đặc biệt khi dùng nhiều scene.

## 10. Vòng đời thực tế: khi nào state còn, khi nào mất?

### 10.1. Android

| Tình huống | UI tạm thời | ViewModel/screen state | Dữ liệu repository |
| --- | --- | --- | --- |
| Recomposition | `remember` thường giữ nếu identity còn. | StateFlow vẫn cung cấp snapshot. | Không đổi. |
| Xoay màn hình / đổi configuration | `remember` thông thường có thể bị tạo lại; `rememberSaveable` hỗ trợ restore nhỏ. | ViewModel thường được giữ qua configuration change. | Không đổi. |
| Màn hình rời back stack | State gắn với màn hình có thể mất. | ViewModel theo navigation entry có thể bị hủy. | Không đổi. |
| Process bị hệ thống chấm dứt | RAM mất; saved state nhỏ có thể khôi phục trong điều kiện phù hợp. | ViewModel mới, không phải object cũ. | DB/file vẫn tồn tại nếu ghi thành công. |
| Người dùng xóa dữ liệu ứng dụng | UI và lưu trữ riêng của app bị xóa theo hành vi hệ thống. | Tạo lại từ đầu. | Dữ liệu local có thể mất; cần hiểu chính sách sync/backup. |

### 10.2. iOS

| Tình huống | @State / UI state | Model màn hình | Repository |
| --- | --- | --- | --- |
| `body` được đánh giá lại | `@State` thường giữ nếu identity còn. | `@StateObject` giữ object theo identity phù hợp. | Không đổi. |
| Điều hướng làm view biến mất | State có thể mất khi view bị loại khỏi cây. | Model có thể được giải phóng theo owner. | Không đổi. |
| Một scene inactive/background | UI có thể còn trong RAM hoặc bị ảnh hưởng lifecycle. | Task gắn view có thể bị hủy, tùy ngữ cảnh. | Dữ liệu đã ghi vẫn còn. |
| Scene bị disconnect/cửa sổ đóng | State riêng scene có thể được restore nếu cơ chế hỗ trợ. | Không giả định object cũ vẫn tồn tại. | Dữ liệu dùng chung không được xóa theo scene. |
| Process death/cold launch | Các object RAM biến mất. | Tạo lại từ nguồn và route hợp lệ. | DB/file/Keychain vẫn theo chính sách lưu. |

**Không đánh đồng:** người dùng bấm Back, scene chuyển background, process death và logout. Bốn sự kiện có hậu quả khác nhau. Ví dụ logout có thể phải xóa credential và cache nhạy cảm theo chính sách, trong khi đóng một scene iPad **không được** tự đăng xuất mọi cửa sổ.

### 10.3. Trạng thái phục hồi chỉ là “gợi ý”, không phải dữ liệu chính

Khi hệ thống restore route hoặc form UI:

- Kiểm tra ID còn tồn tại và thuộc đúng tài khoản.
- Đọc snapshot mới nhất từ repository.
- Tính lại loading, quyền truy cập và trạng thái kết nối.
- Không restore spinner như thể task cũ còn chạy.
- Nếu UI state và DB không khớp, **ưu tiên quy tắc của repository/domain**, không âm thầm ghi đè dữ liệu bền vững bằng bản copy trong saved state.

## 11. Offline-first: tách đã lưu, đang gửi và đã đồng bộ

Một state machine giúp tránh hiểu sai trải nghiệm:

```mermaid
stateDiagram-v2
    [*] --> Editing: Người dùng bắt đầu sửa
    Editing --> SavingLocal: Bấm Lưu
    SavingLocal --> SaveError: Ghi local thất bại
    SaveError --> SavingLocal: Thử lại
    SavingLocal --> LocalPending: DB + outbox đã ghi
    LocalPending --> Syncing: Có cơ hội đồng bộ
    Syncing --> Synced: Server xác nhận
    Syncing --> LocalPending: Mất mạng / timeout / thử lại
    Synced --> [*]
```

**Trạng thái bền vững** thuộc repository/outbox: `LOCAL_PENDING`, `SYNCING` (nếu cần phục hồi chính xác), `SYNCED` và lỗi đồng bộ theo mô hình cụ thể. Trong nhiều sản phẩm, `Syncing` là trạng thái chạy tạm và khi process death cần đánh dấu lại để thử an toàn; không giữ mãi `Syncing` sau khởi động nếu không còn worker thực tế.

### 11.1. Ví dụ một luồng đã nhấn Lưu

```mermaid
sequenceDiagram
    participant UI as Màn hình
    participant VM as ViewModel/Presenter
    participant DB as Local Repository
    participant S as Sync Engine
    participant API as Server
    UI->>VM: SaveClicked(documentId, changes)
    VM->>DB: Transaction: ghi phiếu + outbox
    DB-->>VM: Local commit thành công
    VM-->>UI: Đã lưu trên thiết bị · Chờ đồng bộ
    S->>DB: Đọc outbox khi có điều kiện
    S->>API: Gửi operation có idempotency key
    API-->>S: Xác nhận phiên bản giao dịch
    S->>DB: Transaction: đánh dấu Synced
    DB-->>UI: State được quan sát thay đổi
    UI->>UI: Hiển thị Đã đồng bộ
```

Nếu mất mạng trước khi server xác nhận, **không** được xóa outbox hoặc hiển thị thành công giả. Nếu server đã xử lý nhưng phản hồi bị mất, retry cần dùng **idempotency key** hoặc cơ chế deduplication phía máy chủ để tránh tạo hai đơn hàng.

### 11.2. Đừng dùng screen state làm hàng đợi đồng bộ

**Phản mẫu:** lưu một danh sách `pendingRequests` trong Android `ViewModel` hoặc SwiftUI `@StateObject`, rồi khi app trở lại foreground lặp qua để gửi. Khi tiến trình bị chấm dứt, danh sách mất; khi có hai scene, hai bản sao có thể gửi trùng.

**Thiết kế tốt:** outbox được lưu bền, worker/service đọc theo transaction, có trạng thái retry và giới hạn tần suất. Android WorkManager hoặc các API nền thích hợp trên iOS **điều phối cơ hội chạy**, không phải nơi duy nhất giữ dữ liệu. Cơ chế nền có thể bị hoãn; sản phẩm cần hiển thị pending trung thực.

### 11.3. Remote snapshot cũ không được ghi đè local pending

Giả sử server đang chứa phiếu phiên bản 3; người dùng sửa offline thành phiên bản 4 trên thiết bị. Khi app foreground, API trả bản 3. Nếu ViewModel thay toàn bộ phiếu bằng response server, phiên bản 4 mất.

Repository cần có quy tắc:

- Theo dõi **local revision**, phiên bản server hoặc operation ID.
- Bảo vệ thay đổi chưa đồng bộ khi merge dữ liệu.
- Phát hiện xung đột và cung cấp chiến lược nghiệp vụ: ưu tiên cục bộ, ưu tiên server, merge theo trường hoặc yêu cầu người dùng quyết định.
- Đánh dấu `Synced` khi server đã xác nhận **phiên bản hiện hành**, không chỉ khi nhận bất kỳ response thành công nào.

Giải pháp cụ thể phụ thuộc domain; một quy tắc “last write wins” đơn giản có thể làm mất số lượng đã kiểm kê.

## 12. Bản nháp, undo và thời điểm cam kết dữ liệu

Không phải mọi ô nhập đều cần lưu mỗi ký tự. Nhưng nếu sản phẩm quảng bá “không mất bản nháp”, lựa chọn state phải đáp ứng cam kết đó.

### 12.1. Ba kịch bản nhập liệu

| Kịch bản | Thiết kế hợp lý | Trường hợp thất bại phải xử lý |
| --- | --- | --- |
| Tìm kiếm nhanh trong danh sách | Query trong state màn hình; tính lại kết quả từ repository. | Khi rời màn hình, có thể reset nếu UX định nghĩa như vậy. |
| Chỉnh sửa phiếu và bấm Lưu rõ ràng | Field values trong screen state; commit qua repository khi bấm Lưu. | Trước khi rời màn hình, cảnh báo thay đổi chưa lưu nếu cần. |
| Bản nháp nhiều bước phải giữ dù app chết | Autosave phiên bản nháp vào repository, có debouncing/transaction. | Ghi lỗi, xung đột, draft của tài khoản khác và xử lý crash giữa chừng. |

### 12.2. Undo không nhất thiết là rollback database

Một nút “Hoàn tác” cho thao tác UI có thể chỉ quay về giá trị trước khi người dùng bấm Lưu. Nhưng hoàn tác **sau khi đã commit** cần use case đảo giao dịch hoặc ghi phiên bản mới, có kiểm tra quyền và đồng bộ. Không chỉ đặt lại TextField bằng một giá trị cũ rồi báo rằng server đã hoàn tác.

Đối với thao tác có hậu quả thực tế (xóa đơn hàng, xác nhận giao hàng), cần phân biệt:

1. **Thay đổi UI chưa cam kết.**
2. **Giao dịch cục bộ đã cam kết nhưng chưa đồng bộ.**
3. **Thao tác đã được server xác nhận.**

Mỗi mức có chính sách hủy/rollback và thông báo khác nhau. Đây là một trong những lý do screen state và durable state không nên nhập làm một.

## 13. Quyền truy cập, phiên đăng nhập và tính riêng tư

Một route hoặc state cũ có thể tồn tại khi quyền đã thay đổi. Ví dụ người dùng mở phiếu #42, chuyển sang Settings thu hồi quyền camera rồi quay về; hoặc đăng xuất khỏi tài khoản A và đăng nhập tài khoản B.

### 13.1. Chia theo nơi có thẩm quyền

| Thông tin | Nguồn có thẩm quyền | Đừng làm |
| --- | --- | --- |
| Quyền camera/vị trí/Photos | API authorization của OS. | Dùng Bool trong `remember`/`@State` như giấy phép vĩnh viễn. |
| Quyền xem/sửa phiếu | Domain/backend và chính sách session. | Tin `documentId` hoặc `isAdmin` truyền từ route. |
| Credential/token | Auth service + secure storage. | Lưu token vào navigation path, saved state hoặc log. |
| Dữ liệu đã lưu của tài khoản | Repository có partition/account scope rõ ràng. | Cho một scene của tài khoản mới thấy cache nhạy cảm tài khoản cũ. |
| Trạng thái dialog xin quyền | UI/screen state. | Coi việc dialog đóng là đã được cấp quyền. |

Khi app quay lại foreground, **kiểm tra quyền thực tế tại thời điểm sử dụng tài nguyên**, không lấy cached UI state làm bằng chứng. Khi logout, auth service cần phát sự kiện trạng thái phiên để các màn hình phản ánh đúng; dữ liệu nhạy cảm được xử lý theo chính sách xóa/thu hồi, độc lập với việc một dialog đang mở hay không.

### 13.2. Deep link và restore navigation có thể gây rò rỉ

Nếu app khôi phục `documents/42` sau khi người dùng đổi tài khoản:

1. Route có thể vẫn là `documents/42`.
2. Repository **không** tự cho phép đọc dữ liệu cache của tài khoản trước.
3. Router phải kiểm tra phiên và quyền; có thể đưa người dùng đến đăng nhập, màn hình không có quyền hoặc trang phù hợp.
4. Các màn hình đang mở nhận biết sự thay đổi session và hủy tác vụ/chọn lại dữ liệu nếu cần.

**Saved state không phải cơ chế phân quyền.** Dù dữ liệu route được lưu chính xác, quyền truy cập vẫn phải được xác minh ở lần sử dụng mới.

## 14. Tình huống xuyên suốt: ứng dụng kiểm kê Android và iOS

### 14.1. Bối cảnh

Một nhóm làm ứng dụng kiểm kê trên Android (Jetpack Compose) và iOS (SwiftUI). Nhân viên:

1. Mở danh sách 300 phiếu, nhập từ khóa tìm kiếm và bật bộ lọc “Chưa đồng bộ”.
2. Mở phiếu #42, chỉnh số lượng từ 5 lên 6 trong kho không có mạng.
3. Bấm **Lưu**; app phải thông báo đã lưu trên thiết bị và xếp hàng đồng bộ.
4. Chuyển app sang nền rồi quay lại; trên iPad còn có cửa sổ khác đang xem cùng phiếu.
5. Sau đó mạng trở lại, server xác nhận hoặc có thể từ chối do xung đột.

### 14.2. Phân loại mọi state trong luồng

| Dữ liệu/trạng thái | Nhóm | Owner đề xuất |
| --- | --- | --- |
| Menu lọc đang mở | Tạm thời | Compose `remember` / SwiftUI `@State`. |
| Từ khóa tìm kiếm | Screen state | Screen state holder; restore nhỏ khi UX cần. |
| Bộ lọc “Chưa đồng bộ” | Screen/scene state | State holder của danh sách; có thể lưu preference nếu sản phẩm yêu cầu. |
| Route tới phiếu #42 | Navigation state | Android back stack/route, SwiftUI NavigationStack/scene owner. |
| Số lượng đang gõ “6” trước khi lưu | Screen draft | State form; autosave nếu có yêu cầu giữ nháp. |
| Phiếu #42 đã commit số lượng 6 | Dữ liệu bền vững | Database/repository. |
| Tệp ảnh liên quan | Dữ liệu bền vững | File storage và metadata DB. |
| Spinner khi nhấn Lưu | Presentation state | ViewModel/presenter; tắt theo kết quả. |
| “Đã lưu local · Chờ đồng bộ” | Dữ liệu bền vững được render | Outbox/repository, hiển thị qua state holder. |
| “Đang đồng bộ” | Domain/runtime state có quy tắc phục hồi | Sync engine và metadata nếu cần; không giữ mãi sau process death. |
| “Đã đồng bộ” | Dữ liệu bền vững có xác nhận | Repository cập nhật sau server ack. |
| Snackbar “Đã lưu” | Hiệu ứng UI một lần | Screen event handler, tránh phát lại. |

### 14.3. Hai lỗi có thể phát sinh cùng lúc

**Lỗi A – mất phiếu sau app restart:** nhóm chỉ thay `@State private var quantity = 6` nhưng chưa ghi database. UI hiện “Đã lưu” khi state đổi. Sau process death, phiếu trở lại số lượng 5. Đây là lỗi **cam kết nghiệp vụ không có durable write**.

**Lỗi B – phiếu 6 bị ghi đè thành 5:** đã lưu local đúng, nhưng khi app foreground API tải snapshot server cũ (số lượng 5) rồi repository ghi đè bản local pending. Đây là lỗi **quy tắc merge/versioning**, không phải lỗi riêng của Compose hay SwiftUI.

Để sửa:

- **A:** chỉ báo lưu thành công sau transaction DB/outbox; thử kịch bản crash/restart.
- **B:** lưu local revision/operation ID; khi refresh cần bảo vệ pending và xử lý xung đột theo domain.
- Với cả hai: mọi màn hình observe repository; UI state không được tự thay đổi trạng thái nghiệp vụ.

### 14.4. Sơ đồ quyền sở hữu hoàn chỉnh

```mermaid
flowchart TD
    A["Danh sách: filter/query UI"] --> B["Navigation: ID phiếu 42"]
    B --> C["Màn hình chi tiết: form + loading/error"]
    C -->|SaveClicked| D["Use case"]
    D --> E["Repository / Local DB + Outbox"]
    E -->|Observed state| C
    E -->|Observed state| A
    E --> F["Sync service theo điều kiện OS"]
    F --> G["Backend xác nhận phiên bản"]
    G --> E
    H["Scene khác trên iPad"] -->|Đọc state cùng nguồn| E
```

Không có mũi tên “màn hình đóng → xóa repository”. Đóng UI chỉ nhả tài nguyên của UI; dữ liệu bền vững tiếp tục tồn tại theo chính sách.

## 15. Kiểm thử và chẩn đoán state

### 15.1. Ma trận thử nghiệm

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Android Compose recomposition do đổi theme | Menu/state hợp lý, không gọi lưu phiếu mới hoặc gửi API trùng. |
| Android xoay màn hình | ViewModel được quản lý đúng, state nhỏ restore khi thiết kế yêu cầu; DB không mất dữ liệu. |
| Android process death và hệ thống restore route | Tạo ViewModel mới, dùng ID tải từ repository; không phụ thuộc object cũ. |
| iOS SwiftUI `body` đánh giá lại | Không tự ghi DB hoặc khởi chạy tác vụ mới ngoài ý muốn. |
| iOS một scene đóng, scene khác còn mở | UI state riêng; repository dùng chung không bị xóa. |
| iOS cold launch sau khi app bị dừng | Phiếu/outbox đã ghi còn, route chỉ khôi phục nếu hợp lệ. |
| Nhấn Lưu khi offline | Chỉ hiện “Đã lưu trên thiết bị” khi transaction local thành công. |
| Ghi DB thất bại hoặc thiếu dung lượng | Không báo đã lưu; cho thử lại hoặc khôi phục phù hợp. |
| Server nhận nhưng response bị mất | Retry không tạo phiếu trùng; trạng thái cuối thống nhất. |
| API trả snapshot cũ sau khi có thay đổi offline | Pending local không bị ghi đè sai. |
| Người dùng sửa cùng phiếu ở hai cửa sổ | Có version/conflict policy; không âm thầm mất sửa đổi. |
| Logout A rồi login B khi route cũ còn | Không lộ phiếu/cache/token A; route được xác thực lại. |
| Thay đổi quyền Camera trong Settings | UI kiểm tra authorization hiện tại, không tin giá trị lưu trong màn hình. |
| Tăng Dynamic Type/font scale, bật VoiceOver/TalkBack | Trạng thái loading/pending/error được đọc rõ, không chỉ biểu đạt bằng màu. |
| Build Release trên thiết bị thật | Dữ liệu bền vững, migration, signing và lifecycle đúng như thiết kế. |

### 15.2. Unit test cho state và giao dịch

Đối với screen state holder:

1. Tạo repository giả có `DocumentRecord` với status `LOCAL_PENDING`.
2. Mở route ID 42, xác nhận render “Chờ đồng bộ”.
3. Giả lập việc repository phát một bản ghi có status `SYNCED` sau khi server ack; UI đổi nhãn đúng.
4. Gửi error từ một request phụ; nếu DB vẫn có dữ liệu hợp lệ, quyết định hiển thị lỗi không được xóa phiếu.
5. Tái tạo ViewModel/SwiftUI model từ cùng repository; giá trị nghiệp vụ vẫn đúng.

Đối với use case lưu offline:

1. Giả lập transaction local thất bại: **không** sinh thông báo “Đã lưu”.
2. Transaction thành công: phiếu và outbox cùng tồn tại.
3. Đồng bộ retry sau timeout: không tạo bản ghi server trùng khi có idempotency.
4. Remote version cũ: local pending được bảo vệ hoặc xung đột được báo có chủ đích.

Unit test nên điều khiển thứ tự response bằng test double thay vì `sleep` tùy ý, đặc biệt khi kiểm tra race/cancellation.

### 15.3. Checklist quan sát lỗi khi app quay lại foreground

- State hiện tại được render từ **nguồn nào**: biến UI, SavedStateHandle, cache hay database?
- Có action nào được phát lại từ `onAppear`, `LaunchedEffect` hoặc callback scene không?
- Có hai request cùng ghi vào một trường, phản hồi cũ đến sau không?
- Spinner được kết thúc trong nhánh thành công, lỗi và hủy chưa?
- Có nhiều observer/collector được đăng ký lặp lại không?
- Một scene inactive có vô tình làm reset state dùng chung của app không?
- Những giá trị cần restore có nhỏ và an toàn hay đang chứa object/file lớn?
- Dữ liệu offline đã thực sự được commit cùng outbox chưa?

Ghi log theo request ID, revision, loại nguồn (local/remote), thời điểm và scene/view owner. Không log credential, thông tin khách hàng hay dữ liệu phiếu nhạy cảm.

## 16. Bài tập thực hành

**Đề bài:** nhóm của bạn phát triển ứng dụng giao hàng trên Android và iOS với các chức năng danh sách đơn, tìm kiếm, lọc đơn chưa gửi, xem chi tiết, sửa số lượng, chụp ảnh xác nhận, lưu khi mất mạng và đồng bộ sau. Ứng dụng hỗ trợ Android Compose, iOS SwiftUI và mở nhiều cửa sổ khi iPad cho phép.

Ở bản thử nghiệm, QA báo bốn vấn đề:

1. Xoay Android làm mất từ khóa tìm kiếm.
2. Bấm Lưu offline, app báo thành công nhưng khi iOS bị dừng tiến trình, số lượng quay lại giá trị trước đó.
3. Mở lại app thì server response cũ ghi đè một ảnh mới vẫn pending local.
4. Đổi tài khoản trên iPad nhưng một cửa sổ tiếp tục hiển thị phiếu của tài khoản trước.

### 16.1. Nhiệm vụ

1. Phân loại các state: menu lọc, từ khóa, ID đơn, form sửa, ảnh đã lưu, pending outbox, loading, toast và quyền camera.
2. Chọn owner và giải pháp của Android: `remember`, `rememberSaveable`, ViewModel/`SavedStateHandle`, Room, DataStore, WorkManager.
3. Chọn owner và giải pháp của iOS: `@State`, `@Binding`, `@SceneStorage`, `@StateObject`, repository, UserDefaults, Keychain và cơ chế background khi cần.
4. Vẽ UDF cho thao tác lưu offline, từ sự kiện `SaveClicked` đến DB/outbox, UI và server acknowledgment.
5. Đề xuất cách chống response cũ, xử lý version/conflict và retry idempotent.
6. Giải thích vì sao khôi phục route ID và khôi phục dữ liệu phiếu là **hai công việc khác nhau**.
7. Viết ít nhất tám ca kiểm thử có xoay màn hình, process death, logout, đa scene, quyền camera và bản Release.

### 16.2. Gợi ý tự đối chiếu

- **Từ khóa:** screen state; nếu UX yêu cầu giữ qua xoay Android, dùng `rememberSaveable` hoặc ViewModel/SavedStateHandle theo owner, không cần DB chỉ cho một query tạm.
- **Mất số lượng:** lỗi chưa commit durable transaction; màn hình chỉ được báo đã lưu sau khi repository xác nhận.
- **Response server cũ:** phải xử lý theo revision/operation; không cho overwrite pending local và cần chính sách giải quyết xung đột.
- **Lộ phiếu tài khoản cũ:** auth/repository phải phân tách dữ liệu theo phiên, invalidation và kiểm tra quyền khi route restore; UI state không phải xác thực.
- **Android/iOS đều cần nguồn sự thật rõ**; tên API khác nhau nhưng cùng nguyên tắc owner, restore nhỏ, lưu bền và hiệu ứng điều hướng tách khỏi dữ liệu.
- **Camera:** quyền được quyết định bởi OS khi dùng SDK, không lấy cờ UI đã lưu làm bằng chứng.

## 17. Checklist phân biệt và quản lý state

- [ ] Mỗi giá trị có owner và thời gian sống được xác định; không lưu tất cả trong global singleton.
- [ ] Đã phân biệt tạm thời, presentation state, derived state và dữ liệu nghiệp vụ bền vững.
- [ ] Trạng thái chỉ phục vụ component nằm gần component; giá trị cần chia sẻ được hoist đúng phạm vi.
- [ ] ViewModel/ObservableObject là state holder, không được coi là database hoặc bảo đảm sống qua process death.
- [ ] SavedStateHandle, rememberSaveable và @SceneStorage chỉ dùng cho dữ liệu UI/route nhỏ, phù hợp.
- [ ] Điều hướng truyền ID/route; dữ liệu thật được tải từ repository với kiểm tra quyền.
- [ ] Loading, success, error, cancellation và side effect một lần có quy tắc riêng.
- [ ] Dữ liệu nghiệp vụ đã cam kết được ghi vào DB/file/secure storage thích hợp trước khi báo thành công.
- [ ] Dữ liệu offline và outbox được ghi nhất quán; đồng bộ không phụ thuộc một màn hình còn sống.
- [ ] Chỉ đánh dấu Synced khi server xác nhận đúng phiên bản dữ liệu.
- [ ] Có version/conflict/idempotency để không ghi đè dữ liệu local pending hoặc nhân đôi thao tác.
- [ ] Quyền camera/location/Photos và quyền nghiệp vụ được xác minh tại nguồn có thẩm quyền.
- [ ] Logout/đổi tài khoản xử lý cache, route và dữ liệu nhạy cảm ở mọi scene.
- [ ] Đã kiểm thử xoay, navigation, background/foreground, cold launch, process death và đa cửa sổ.
- [ ] Đã thử font lớn, VoiceOver/TalkBack và màn hình trạng thái không chỉ thể hiện bằng màu.
- [ ] Bản Release được thử trên thiết bị mục tiêu với dữ liệu offline và migration thực tế.

**Ghi nhớ:** **trạng thái tạm thời** mô tả tương tác tức thời; **trạng thái màn hình** tổ chức những gì UI đang trình bày, thường dựa vào dữ liệu được quan sát; **dữ liệu bền vững** là nguồn sự thật của các cam kết nghiệp vụ. Chọn đúng owner cho từng lớp, chỉ restore những tham số nhỏ cần thiết và giữ giao dịch trong repository sẽ giúp ứng dụng Android/iOS điều hướng nhất quán, không mất dữ liệu khi tiến trình bị dừng và đồng bộ trung thực khi mất mạng.
