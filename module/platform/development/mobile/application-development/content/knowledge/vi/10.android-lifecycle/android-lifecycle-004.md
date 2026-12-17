# Giữ trạng thái màn hình bằng ViewModel và cơ chế lưu trạng thái phù hợp

## Mục tiêu và bối cảnh

Người dùng đang nhập một phiếu kiểm kê, xoay điện thoại để xem rõ hơn, nhận cuộc gọi rồi quay lại ứng dụng. Đôi khi Android tạo lại `Activity`; đôi khi tiến trình ứng dụng bị hệ thống kết thúc khi đang ở nền. Nếu giao diện lưu mọi thứ trong biến của `Activity`, nội dung vừa nhập và dữ liệu đã tải có thể biến mất. Nếu giải quyết bằng cách giữ tất cả trong singleton hoặc `ViewModel`, lỗi **mất dữ liệu sau process death** vẫn còn.

Bài học thuộc chương **Vòng đời Android** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS; sử dụng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên dùng giải pháp đa nền tảng. Trọng tâm ở đây là **chọn cơ chế giữ và khôi phục trạng thái tương ứng với thời gian sống và tầm quan trọng của dữ liệu** trên Android.

Sau bài, bạn có thể:

- Phân biệt `Activity`/Fragment recreation, configuration change, process death và thao tác kết thúc màn hình.
- Giải thích chính xác `ViewModel` giữ được gì và **không** bảo đảm điều gì.
- Sử dụng `SavedStateHandle`, `rememberSaveable` hoặc `onSaveInstanceState` cho trạng thái UI nhỏ, có thể tuần tự hóa.
- Kết hợp Jetpack Compose hoặc Fragment với `StateFlow` và quan sát có nhận biết lifecycle.
- Lưu dữ liệu quan trọng bằng Room/DataStore hoặc giải pháp lưu trữ phù hợp; khôi phục state sau khi tiến trình bị hủy.
- Tách đồng bộ ngoại tuyến khỏi màn hình bằng hàng đợi bền vững và WorkManager, xử lý quyền thiết bị sau khi quay lại ứng dụng.
- Viết kiểm thử xoay màn hình, khôi phục trạng thái đã được hệ thống lưu, điều hướng, đồng bộ và các trường hợp không được bảo đảm phục hồi.

## 1. Vì sao một màn hình bị tạo lại?

Trên Android, **`Activity` là một instance có vòng đời**, không phải hộp chứa dữ liệu được hệ điều hành hứa giữ mãi. Một ứng dụng có thể gặp:

| Tình huống | Điều có thể xảy ra | Tác động đến dữ liệu trong RAM |
|---|---|---|
| Xoay màn hình hoặc đổi cấu hình | Android có thể hủy và tạo `Activity` mới để áp dụng cấu hình | Trường của Activity cũ bị mất; `ViewModel` đúng scope thường được giữ |
| Chuyển app về nền, rồi quay lại khi tiến trình còn | Activity có thể đi qua `onPause`/`onStop` và quay lại | Object RAM thường còn, nhưng không được xem là dữ liệu bền vững |
| Hệ thống thu hồi tiến trình khi app ở nền | Toàn bộ object trong tiến trình bị xóa; lần mở lại tạo tiến trình mới | **ViewModel và singleton đều mất**; có thể khôi phục saved state nếu hệ thống đã lưu và cho phép |
| Người dùng bấm Back và màn hình bị loại khỏi back stack | Chủ sở hữu màn hình kết thúc | ViewModel của owner tương ứng được giải phóng; state của entry đã pop không phải dữ liệu lâu dài |
| Người dùng force-stop app | Ứng dụng bị dừng theo cơ chế riêng của hệ thống | Không được giả định saved state hay lịch chạy nền được khôi phục theo cách thông thường |
| Thiết bị khởi động lại, ứng dụng bị gỡ hoặc xóa dữ liệu | Bối cảnh lưu trữ và hoạt động khác nhau | RAM mất; dữ liệu trên đĩa còn hay không phụ thuộc thao tác và cơ chế lưu |

**Phân biệt quan trọng:** *configuration change* thường làm thay **instance Activity**, còn *process death* làm mất **toàn bộ tiến trình**. `ViewModel` hỗ trợ trường hợp thứ nhất trong owner phù hợp, nhưng không sống sót qua trường hợp thứ hai. Saved instance state có thể hỗ trợ khôi phục một phần trạng thái UI nếu Android thực sự tạo và lưu snapshot; nó **không thay thế** database.

### 1.1. Sơ đồ vòng đời và hướng khôi phục

```mermaid
flowchart TB
    A["Màn hình đang hiển thị"] --> B{"Điều gì xảy ra?"}
    B -->|"Configuration change"| C["Activity cũ bị hủy, Activity mới được tạo"]
    C --> D["ViewModel của cùng owner thường được giữ"]
    D --> E["UI thu thập lại state và render"]
    B -->|"Process death khi nền"| F["Mất Activity, ViewModel, singleton trong RAM"]
    F --> G["Tạo tiến trình và UI mới"]
    G --> H["Đọc saved-state snapshot nếu hệ thống có lưu"]
    G --> I["Đọc dữ liệu nghiệp vụ từ lưu trữ bền vững"]
    B -->|"Back: loại entry"| J["Owner của màn hình kết thúc"]
    J --> K["Không hứa khôi phục draft chỉ lưu trong UI"]
    I --> E
    H --> E
```

`onDestroy()` không được bảo đảm chạy khi tiến trình bị kết thúc. Đừng lấy `onDestroy()` làm nơi duy nhất ghi những thay đổi quan trọng. Những dữ liệu cần sống lâu hơn màn hình phải được commit vào bộ nhớ bền vững **ngay theo điểm hoàn thành nghiệp vụ thích hợp**.

## 2. Có những loại trạng thái nào cần giữ?

Để chọn cơ chế đúng, cần tách các lớp trạng thái thay vì xem “state” là một danh sách biến chung.

| Loại trạng thái | Ví dụ của ứng dụng kiểm kê | Tính chất | Nơi phù hợp |
|---|---|---|---|
| **Hiển thị thoáng qua** | Trạng thái animation, tooltip đang mở | Có thể tái tạo hoặc mất mà không ảnh hưởng công việc | `remember`/View-local state |
| **UI element state nhỏ** | TextField đang nhập, tab đang chọn, vị trí cuộn | Cần khôi phục trải nghiệm, kích thước nhỏ | `rememberSaveable` hoặc `SavedStateHandle` theo owner |
| **Screen UI state đã tổng hợp** | Danh sách phiếu và trạng thái loading/error | Có thể dựng lại từ repository, không nên lưu toàn bộ snapshot lớn | `ViewModel`, `Flow`/`StateFlow` |
| **UI state có ý nghĩa nghiệp vụ** | Mã hàng và số lượng của phiếu đang nhập quan trọng | Có thể cần tồn tại ngay cả khi người dùng thoát app | Database/nháp bền vững; saved state chỉ là tiện ích thêm |
| **Dữ liệu đã lưu** | Phiếu kiểm kê đã xác nhận lưu trên máy | Phải sống qua process death và lần mở app sau | Room/SQLite hoặc nơi lưu phù hợp |
| **Cấu hình người dùng** | Ưu tiên giao diện, tùy chọn đồng bộ | Cần giữ giữa các phiên mở app | DataStore/giải pháp cấu hình bền vững |
| **Thao tác chờ đồng bộ** | Outbox chứa `operationId` | Cần phục hồi và gửi lại an toàn | Database + WorkManager/scheduler |
| **Thông tin nhạy cảm** | Token, khóa, dữ liệu cá nhân bí mật | Cần chính sách lưu và quyền truy cập đặc biệt | Lưu trữ bảo mật phù hợp; không đặt trong Bundle chỉ vì tiện |

### 2.1. Quy tắc chọn nhanh

Hãy hỏi theo thứ tự:

1. **Mất trạng thái này có ảnh hưởng dữ liệu/công việc của người dùng không?** Nếu có, cần lưu bền vững; `ViewModel` và Bundle không đủ.
2. **Có thể dựng lại từ nguồn khác không?** Nếu có, thường chỉ giữ ID, bộ lọc, trang hiện tại; tải lại nội dung từ repository.
3. **Giá trị có nhỏ, tuần tự hóa được và thực sự thuộc UI không?** Nếu có, `rememberSaveable` hoặc `SavedStateHandle` là ứng viên.
4. **Ai sở hữu giá trị đó?** Composable, ViewModel, destination, navigation graph hay toàn ứng dụng?
5. **Khi owner bị loại khỏi back stack hoặc người dùng thoát hẳn, trạng thái có cần còn không?** Nếu có, đừng chỉ lưu trong saved instance state.

## 3. ViewModel giữ trạng thái qua thay đổi cấu hình

`androidx.lifecycle.ViewModel` giữ state và logic điều phối màn hình tách khỏi `Activity`/Fragment. Khi owner được hệ thống tạo lại vì configuration change và kho `ViewModelStore` liên quan vẫn được giữ, cùng instance ViewModel có thể được sử dụng bởi Activity/Fragment mới.

### 3.1. ViewModel không phải một nơi lưu trữ vĩnh viễn

Một số điểm cần nhớ:

- `ViewModel` **không nắm giữ dữ liệu sau process death**. Android tạo ViewModel mới; muốn khôi phục state phải nhận từ saved state, database hoặc nguồn khác.
- `ViewModel` có scope theo **`ViewModelStoreOwner`**: Activity, Fragment, navigation destination hoặc navigation graph tùy cách lấy. Hai màn hình không mặc nhiên có chung ViewModel.
- Nếu Activity thực sự kết thúc hoặc navigation entry bị loại bỏ vĩnh viễn, ViewModel của scope đó sẽ được clear trong vòng đời phù hợp. **Không dựa vào `onCleared()` để ghi dữ liệu quan trọng khi tiến trình chết.**
- ViewModel không nên giữ `Activity`, `View`, `Fragment` hoặc callback UI lâu dài. Nó có thể sống lâu hơn instance màn hình.
- `viewModelScope` giúp hủy coroutine khi ViewModel được clear; nó **không biến coroutine thành công việc bền vững**.
- ViewModel có thể giữ `UiState` và gọi use case/repository, nhưng không phải nơi duy nhất lưu một phiếu đã xác nhận.

### 3.2. Ví dụ ViewModel lưu trạng thái màn hình trong RAM

```kotlin
data class SearchUiState(
    val query: String = "",
    val isLoading: Boolean = false,
    val errorText: String? = null
)

class SearchViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(SearchUiState())
    val uiState: StateFlow<SearchUiState> = _uiState.asStateFlow()

    fun onQueryChanged(value: String) {
        _uiState.update { it.copy(query = value) }
    }
}
```

Đây là ví dụ lược giản: dự án cần import `androidx.lifecycle.ViewModel`, các kiểu coroutine Flow liên quan và cấu hình phụ thuộc phù hợp. Trong trường hợp configuration change với cùng ViewModel owner, `query` thường không mất. Nhưng khi hệ thống tạo **tiến trình mới**, `_uiState` được tạo lại từ `SearchUiState()`, do đó `query` trở về chuỗi rỗng.

Nếu chỉ cần giữ một bộ lọc nhỏ sau khi hệ thống tái tạo tiến trình, thêm `SavedStateHandle` thay vì cố gắng làm ViewModel “bất tử”.

## 4. SavedStateHandle: khôi phục trạng thái UI nhỏ cho ViewModel

`SavedStateHandle` cung cấp một container các cặp khóa–giá trị gắn với hệ thống saved instance state và ViewModel owner. Nó giúp một ViewModel mới đọc lại những giá trị nhỏ mà Android đã lưu trước khi tái tạo owner, **nếu** saved-state restoration diễn ra.

### 4.1. Ví dụ tìm kiếm có thể khôi phục

```kotlin
class SearchViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {
    companion object {
        private const val KEY_QUERY = "search_query"
    }

    val query: StateFlow<String> =
        savedStateHandle.getStateFlow(KEY_QUERY, "")

    fun onQueryChanged(newQuery: String) {
        savedStateHandle[KEY_QUERY] = newQuery
    }
}
```

Hãy chú ý:

- `getStateFlow(KEY_QUERY, "")` cho UI quan sát state và đọc giá trị mặc định nếu chưa có.
- Ghi `savedStateHandle[KEY_QUERY]` cập nhật giá trị cùng khóa và phát thay đổi cho StateFlow.
- Khi Activity được tạo lại sau configuration change, ViewModel có thể vẫn là instance cũ.
- Khi ViewModel phải tạo mới sau process death và hệ thống đã lưu state của owner, giá trị `search_query` **có thể được phục hồi**.
- Nếu người dùng kết thúc màn hình và destination bị pop, hoặc ứng dụng không có saved-state snapshot để phục hồi, không được hứa vẫn có `query`.

Một nhà máy ViewModel/DI phải truyền `SavedStateHandle` thông qua cơ chế lifecycle và saved-state phù hợp. Không tạo một `SavedStateHandle()` tùy ý rồi nghĩ rằng nó tự được Android đăng ký khôi phục.

### 4.2. SavedStateHandle không phải database nhỏ

Nó thích hợp cho ID bản ghi đang sửa, từ khóa tìm kiếm, tab, bộ lọc, lựa chọn hoặc nội dung nhập nhỏ. **Không** nên đưa danh sách hàng nghìn phiếu, ảnh, file lớn, token, payload JSON lớn hay toàn bộ kết quả API vào handle.

Android lưu saved instance state thông qua cơ chế Bundle và có giới hạn dung lượng khi truyền trạng thái. Gói quá lớn có thể gây `TransactionTooLargeException`, tốn thời gian tuần tự hóa hoặc làm việc khôi phục kém tin cậy. Không có một “dung lượng an toàn tuyệt đối” được bảo đảm cho từng giá trị; ưu tiên lưu những khóa nhỏ rồi dựng lại dữ liệu.

Các kiểu hỗ trợ thường bao gồm giá trị tương thích Bundle: số, `String`, `Parcelable`, `Serializable` phù hợp và các kiểu được cơ chế saved state hỗ trợ. Với cấu trúc phức tạp, cần `Saver`/adapter thích hợp hoặc lưu bền vững bên ngoài và chỉ giữ định danh.

### 4.3. Giới hạn khi ứng dụng đi vào nền

Saved state được Android **chụp tại những thời điểm lifecycle nhất định**, không liên tục ghi mọi thay đổi xuống đĩa. Các cập nhật `SavedStateHandle` khi owner đã ở trạng thái stopped, rồi bị hệ thống kết thúc trước một chu kỳ save thích hợp, **có thể không có trong snapshot khôi phục**. Ngoài ra, Android không bắt buộc lưu state khi người dùng chủ động kết thúc màn hình theo một số đường đi.

Vì thế, với biểu mẫu quan trọng mà người dùng có thể nhập trong thời gian dài, cơ chế đúng là **lưu nháp trong storage bền vững** theo chính sách sản phẩm; saved state chỉ hỗ trợ phục hồi nhanh trải nghiệm UI.

## 5. Compose: remember, rememberSaveable và ViewModel

Jetpack Compose dùng state để render giao diện. Cần phân biệt **state gắn với composition** và **state gắn với owner/lifecycle của màn hình**.

### 5.1. Ba cách lưu state thường gặp

| Cơ chế | Giữ được gì | Khi nào phù hợp |
|---|---|---|
| `remember { mutableStateOf(...) }` | Giữ qua recomposition khi cùng vị trí composition còn tồn tại | Trạng thái UI tạm như mở/đóng tooltip, animation/điều khiển nhỏ |
| `rememberSaveable { mutableStateOf(...) }` | Giữ qua recomposition và có thể khôi phục qua Activity recreation/saved-state restoration | TextField hoặc lựa chọn nhỏ, có thể lưu qua Bundle |
| `ViewModel` + `SavedStateHandle` | State và điều phối màn hình theo ViewModel owner; khôi phục giá trị nhỏ khi có snapshot | Bộ lọc, nội dung form và hành vi được nhiều composable dùng; cần gọi use case |

**Không đồng nhất recomposition với Activity recreation.** Compose có thể gọi lại composable nhiều lần mà Activity không bị hủy; `remember` xử lý trường hợp này. `rememberSaveable` bổ sung cơ chế lưu/khôi phục khi saved state phù hợp, không biến UI thành nơi lưu trữ bền vững.

### 5.2. Ví dụ một ô nhập chỉ cần state tại composable

```kotlin
@Composable
fun SmallFilterField() {
    var text by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = text,
        onValueChange = { text = it },
        label = { Text("Lọc theo mã hàng") }
    )
}
```

Đoạn mã trên minh họa ô lọc **chỉ có một nơi sở hữu giá trị** và dùng các import Compose tương ứng. Với dạng chuỗi nhỏ, `rememberSaveable` là đủ nếu không có quy tắc nghiệp vụ hoặc yêu cầu chia sẻ state với ViewModel. Không cần tạo ViewModel cho mọi checkbox hay bộ lọc ngắn.

### 5.3. Đừng tạo hai nguồn chân lý cho cùng một trường

Ví dụ sai về tổ chức:

```kotlin
@Composable
fun ConflictingDraft(viewModel: DraftViewModel) {
    var localCode by rememberSaveable { mutableStateOf("") }
    val codeFromViewModel by viewModel.code.collectAsStateWithLifecycle()

    // Sai: localCode và codeFromViewModel cùng đại diện một mã hàng
    // nhưng có thể khác nhau sau khi khôi phục hoặc điều hướng.
}
```

Nếu `DraftViewModel` đã là owner của trường `code`, composable **đọc từ ViewModel** và gửi `onCodeChanged()`; không tạo thêm bản sao saveable làm nguồn dữ liệu thứ hai. Ngược lại, nếu trường hoàn toàn cục bộ thì có thể giữ trong composable và chỉ chuyển dữ liệu hoàn chỉnh qua use case.

### 5.4. State hoisting và render theo một chiều

Luồng khuyến nghị:

```mermaid
flowchart LR
    UI["Compose UI: đọc state, hiển thị"] -->|"onValueChange / onSave"| VM["ViewModel"]
    VM -->|"SavedStateHandle: giá trị nhỏ"| SMALL["Saved state"]
    VM -->|"Use case / repository"| DATA["Dữ liệu bền vững"]
    VM -->|"StateFlow<UiState>"| UI
```

**State đi xuống UI, sự kiện đi lên ViewModel** giúp giao diện dễ tái tạo, dễ kiểm thử và tránh giữ tham chiếu View trong repository. Những gì phải giữ bền vững vẫn do Data layer xử lý, không thay bằng `rememberSaveable`.

## 6. Ví dụ xuyên suốt: phiếu kiểm kê đang nhập

Ứng dụng **Kiểm Kê Nhanh** trên Android có màn hình nhập mã hàng và số lượng, cho phép lưu phiếu khi mất mạng, xem lại sau khi mở app và đồng bộ sau. Ta tách:

- **Trạng thái nhập đang chỉnh sửa:** mã hàng và chuỗi số lượng nhỏ; ViewModel dùng `SavedStateHandle` để khôi phục UI khi hệ thống hỗ trợ.
- **Danh sách phiếu:** lấy lại từ Room qua repository; không nhét toàn bộ danh sách vào Bundle.
- **Phiếu đã Lưu:** transaction ghi vào database, cùng bản ghi outbox để chờ đồng bộ.
- **Trạng thái đồng bộ:** dữ liệu bền vững trên từng phiếu, được UI quan sát qua repository.
- **Permission camera:** kiểm tra tại thời điểm thực hiện quét, không tin một boolean đã lưu từ lần cấp quyền trước.

### 6.1. ViewModel sở hữu bản nháp nhỏ

```kotlin
sealed interface SaveUiState {
    data object Idle : SaveUiState
    data object Saving : SaveUiState
    data object InvalidInput : SaveUiState
    data object SavedLocally : SaveUiState
    data object LocalWriteFailed : SaveUiState
}

interface InventoryRepository {
    suspend fun saveLocally(code: String, quantity: Int)
    fun observeForms(): Flow<List<InventoryForm>>
}

class InventoryViewModel(
    private val savedStateHandle: SavedStateHandle,
    private val repository: InventoryRepository
) : ViewModel() {
    companion object {
        private const val CODE_KEY = "draft_code"
        private const val QUANTITY_KEY = "draft_quantity"
    }

    val code: StateFlow<String> =
        savedStateHandle.getStateFlow(CODE_KEY, "")
    val quantityText: StateFlow<String> =
        savedStateHandle.getStateFlow(QUANTITY_KEY, "1")

    private val _saveState = MutableStateFlow<SaveUiState>(SaveUiState.Idle)
    val saveState: StateFlow<SaveUiState> = _saveState.asStateFlow()

    fun onCodeChanged(value: String) {
        savedStateHandle[CODE_KEY] = value
    }

    fun onQuantityChanged(value: String) {
        savedStateHandle[QUANTITY_KEY] = value
    }

    fun save() {
        if (_saveState.value == SaveUiState.Saving) return
        val normalizedCode = code.value.trim()
        val quantity = quantityText.value.toIntOrNull()

        if (normalizedCode.isEmpty() || quantity == null || quantity <= 0) {
            _saveState.value = SaveUiState.InvalidInput
            return
        }

        viewModelScope.launch {
            _saveState.value = SaveUiState.Saving
            try {
                repository.saveLocally(normalizedCode, quantity)
                // Repository chỉ trả về khi DB đã commit dữ liệu + outbox.
                savedStateHandle[CODE_KEY] = ""
                savedStateHandle[QUANTITY_KEY] = "1"
                _saveState.value = SaveUiState.SavedLocally
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: LocalStorageFailure) {
                _saveState.value = SaveUiState.LocalWriteFailed
            }
        }
    }
}
```

Đây là **ví dụ cấu trúc**: `InventoryForm`, `LocalStorageFailure` và implementation repository là các kiểu ứng dụng cần định nghĩa; import ViewModel, SavedStateHandle, Flow, StateFlow và coroutine cần có trong dự án. Tầng Data phải chuẩn hóa lỗi lưu trữ thành `LocalStorageFailure`; không để lỗi không được xử lý tạo trạng thái `Saving` treo vô hạn. Trong sản phẩm, nên xây thêm nhánh lỗi không xác định, log an toàn và mapping thông điệp qua resource localization.

**Hợp đồng quan trọng:** `saveLocally()` thành công chỉ khi phiếu **và** thao tác outbox đã commit. Lời hứa “Đã lưu trên thiết bị” không được dựa vào việc chỉ thêm vào danh sách RAM.

### 6.2. UI Compose lấy giá trị từ ViewModel

```kotlin
@Composable
fun InventoryEditor(viewModel: InventoryViewModel) {
    val code by viewModel.code.collectAsStateWithLifecycle()
    val quantity by viewModel.quantityText.collectAsStateWithLifecycle()
    val saveState by viewModel.saveState.collectAsStateWithLifecycle()

    Column {
        OutlinedTextField(
            value = code,
            onValueChange = viewModel::onCodeChanged,
            label = { Text("Mã hàng") }
        )
        OutlinedTextField(
            value = quantity,
            onValueChange = viewModel::onQuantityChanged,
            label = { Text("Số lượng") }
        )
        Button(
            enabled = saveState != SaveUiState.Saving,
            onClick = viewModel::save
        ) {
            Text("Lưu phiếu")
        }
        when (saveState) {
            SaveUiState.InvalidInput -> Text("Kiểm tra mã và số lượng")
            SaveUiState.SavedLocally -> Text("Đã lưu trên thiết bị")
            SaveUiState.LocalWriteFailed -> Text("Chưa lưu được, thử lại")
            else -> Unit
        }
    }
}
```

`collectAsStateWithLifecycle()` (từ AndroidX Lifecycle Compose) thu thập `Flow` theo trạng thái lifecycle phù hợp, tránh tiếp tục xử lý mọi cập nhật UI khi host không ở trạng thái cần thiết. Ví dụ giả định `viewModel` đã được cung cấp từ một `ViewModelStoreOwner` phù hợp bằng cơ chế DI/navigation; không tự tạo `InventoryViewModel()` trong composable.

Việc lưu `SaveUiState.SavedLocally` bằng `MutableStateFlow` thuần RAM là đủ để thông báo **ở phiên màn hình hiện tại**, nhưng nếu muốn ứng dụng tái tạo hiển thị trạng thái “đang chờ đồng bộ”, phải **đọc trạng thái đó từ database**, không dựa vào `SavedLocally` luôn còn sau process death.

### 6.3. Danh sách phiếu được dựng lại từ repository

```kotlin
// Trong ViewModel, thêm một luồng từ repository:
val forms: StateFlow<List<InventoryForm>> =
    repository.observeForms().stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = emptyList()
    )
```

Đây là mảnh mã đặt **bên trong `InventoryViewModel`** và yêu cầu các import Flow/coroutines cần thiết. `SharingStarted.WhileSubscribed(5_000)` cho phép tạm dừng chia sẻ luồng khi không còn collector sau một khoảng chờ ngắn; **không phải cơ chế giữ state qua process death**.

Sau khi tiến trình bị hủy và tạo lại, repository đọc Room/SQLite, Flow phát danh sách mới. UI không cần saved-state snapshot của hàng trăm phiếu; chỉ cần dữ liệu thật đã lưu bền vững.

### 6.4. Transaction lưu phiếu và outbox

```text
saveLocally(code, quantity):
    transaction {
        formId = generateStableFormId()
        database.insertForm(formId, code, quantity, syncStatus="PENDING")
        database.insertOutbox(
            operationId = generateStableOperationId(),
            formId = formId,
            action = "CREATE",
            state = "PENDING"
        )
    }
    return success only after commit
```

Đây là **giả mã**, không đại diện cú pháp một ORM cụ thể. Nếu viết phiếu thành công nhưng crash trước khi ghi outbox, dữ liệu có thể không được đồng bộ. Transaction bảo đảm hai thay đổi cục bộ cùng thành công hoặc cùng thất bại.

Khi đồng bộ, server có thể đã nhận yêu cầu nhưng phản hồi bị mất. Worker gửi lại **cùng `operationId`**; backend phải có chính sách idempotency để tránh tạo trùng. Không cho rằng `WorkManager` hoặc `ViewModel` tự giải quyết tính nhất quán của server.

### 6.5. Vì sao việc lưu nháp cần quyết định riêng?

Giả sử nhân viên đã nhập 60 dòng kiểm kê nhưng **chưa nhấn Lưu**, rồi bấm Back hoặc ứng dụng bị dừng theo cách không có saved-state snapshot. `SavedStateHandle` không phải lời hứa sẽ giữ nháp đó. Nếu yêu cầu sản phẩm là “không bao giờ mất dữ liệu đang nhập”, cần thiết kế **lưu nháp tự động** vào storage, ví dụ sau mỗi thay đổi quan trọng hoặc theo chính sách debounce có xử lý tình huống đóng đột ngột.

Lưu nháp cần có định danh, thời điểm cập nhật, chủ sở hữu tài khoản và quy tắc khi đổi tài khoản/đăng xuất. Có thể dùng một bảng nháp trong Room; khi người dùng xác nhận, chuyển nháp thành phiếu chính thức bằng transaction phù hợp. Cân nhắc quyền riêng tư và việc xóa nháp theo yêu cầu.

## 7. saved instance state, onSaveInstanceState và Bundle

`onSaveInstanceState(outState: Bundle)` là một cơ chế truyền thống để Activity/Fragment cung cấp trạng thái UI nhỏ cho hệ thống lưu và dùng lại khi tái tạo. Jetpack `SavedStateHandle` và Compose `rememberSaveable` **được xây trên hệ sinh thái saved state này**, nên các giới hạn chung vẫn có ý nghĩa.

### 7.1. Ví dụ tối giản với Activity

```kotlin
class SearchActivity : ComponentActivity() {
    private var searchQuery: String = ""

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString("search_query", searchQuery)
        super.onSaveInstanceState(outState)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        searchQuery = savedInstanceState?.getString("search_query").orEmpty()
        // Dựng UI và áp dụng lại searchQuery.
    }
}
```

Mẫu trên có thể hữu ích trong mã Android View cũ, nhưng khi dùng ViewModel/Compose, thường ưu tiên cơ chế tích hợp như `SavedStateHandle` hoặc `rememberSaveable` để tránh sao chép nhiều nơi. Không lưu cùng một giá trị bằng nhiều cơ chế độc lập mà không xác định **nguồn chân lý**.

### 7.2. Giới hạn cần biết

- Saved instance state **không phải cơ chế lưu lâu dài hoặc sao lưu dữ liệu**.
- `onSaveInstanceState` không phải callback đảm bảo chạy trên mọi đường ứng dụng kết thúc.
- Bundle chỉ phù hợp với dữ liệu nhỏ và kiểu được hệ thống hỗ trợ; tránh Bitmap lớn, ảnh, danh sách bản ghi, token và dữ liệu cá nhân nhạy cảm.
- Việc restore phụ thuộc vào task/back stack, owner và tình huống hệ thống; không bảo đảm khi người dùng chủ động loại màn hình.
- Nếu chỉ giữ ID đối tượng, cần bảo đảm đối tượng thật đã lưu trong repository và có thể đọc lại sau tạo tiến trình mới.
- Không làm I/O nặng trong `onSaveInstanceState`; với dữ liệu cần ghi bền vững, xác định một đường lưu riêng.

## 8. Fragment, Navigation và scope của ViewModel

Một Android app có thể gồm nhiều Fragment hoặc nhiều destination trong Navigation Compose. **Scope** quyết định khi nào ViewModel được tạo và khi nào bị clear.

### 8.1. Các scope thường gặp

| Cách sở hữu | Phạm vi | Hậu quả khi điều hướng |
|---|---|---|
| Activity-scoped ViewModel | Nhiều Fragment thuộc cùng Activity có thể chia sẻ | Tồn tại khi Activity owner còn; đừng biến thành nơi chứa mọi state toàn app |
| Fragment-scoped ViewModel | Một Fragment instance/owner phù hợp | Khi Fragment được loại bỏ vĩnh viễn, ViewModel được clear |
| Destination-scoped ViewModel | Một navigation back stack entry | Entry bị pop có thể làm mất state/ViewModel của destination |
| Navigation-graph-scoped ViewModel | Các destination thuộc một graph có thể chia sẻ | State sống theo graph entry, không phải toàn tiến trình |
| Application/service singleton | Không phải ViewModel scope | Chỉ dùng cho dịch vụ dài hạn phù hợp, không giữ UI context hay nháp nhạy cảm không cần thiết |

**Cần xem owner thực tế**, không chỉ tên API `viewModel()`. Ví dụ một Composable lấy `viewModel()` trong một `NavHost` thường gắn với destination entry do navigation cung cấp; gọi ở vị trí khác có thể lấy owner khác. Khi chuyển màn hình, phải biết state nào cần chia sẻ và state nào phải kết thúc.

### 8.2. Lưu trạng thái khi đi tới chi tiết rồi quay lại

Ví dụ người dùng đang lọc danh sách theo mã `SP-001`, mở màn chi tiết, rồi bấm Back trở về danh sách. Nếu list destination vẫn còn trên back stack, ViewModel/state của entry thường có thể tiếp tục được dùng. Nếu app đã bỏ destination bằng `popUpTo(... inclusive = true)` hoặc tạo một graph mới, không nên kỳ vọng state cũ vẫn tồn tại.

Với Jetpack Navigation, một số tùy chọn `saveState`/`restoreState` có thể dùng để lưu và khôi phục state của back stack khi chuyển tab hoặc luồng điều hướng theo thiết kế. Phải xác định **đúng entry và API navigation**; đừng coi `saveState` của navigation là cách lưu dữ liệu nghiệp vụ vĩnh viễn.

### 8.3. Fragment View có vòng đời ngắn hơn Fragment

Nếu dùng Fragment với View Binding và Flow, quan sát state nên gắn với **`viewLifecycleOwner`**, không giữ binding sau `onDestroyView()`.

```kotlin
class InventoryFragment : Fragment(R.layout.fragment_inventory) {
    private val viewModel: InventoryViewModel by viewModels()
    private var _binding: FragmentInventoryBinding? = null
    private val binding get() = requireNotNull(_binding)

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        _binding = FragmentInventoryBinding.bind(view)

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.code.collect { value ->
                    binding.codeField.setTextIfDifferent(value)
                }
            }
        }
    }

    override fun onDestroyView() {
        _binding = null
        super.onDestroyView()
    }
}
```

Đây là **mẫu minh họa**: `FragmentInventoryBinding` được sinh từ layout có View Binding, `setTextIfDifferent` là helper cần định nghĩa để tránh cập nhật TextWatcher lặp và mất vị trí con trỏ, và ViewModel cần factory/DI phù hợp. Mục đích là thể hiện **collector theo vòng đời View** và không giữ View cũ. Mã UI thực tế phải đồng bộ ngược thay đổi TextField về ViewModel bằng listener phù hợp, không tạo vòng lặp cập nhật.

## 9. Sự kiện một lần, lỗi màn hình và tính nhất quán khi khôi phục

Không phải mọi thông tin nên đưa vào `SavedStateHandle`. Phân biệt:

- **State có thể quan sát lại:** giá trị form, bộ lọc, dữ liệu đã tải, trạng thái lỗi còn ảnh hưởng màn hình, trạng thái đồng bộ.
- **Sự kiện một lần:** mở màn hình khác sau khi hoàn tất, hiển thị snackbar ngắn, mở hệ thống chọn ảnh.
- **Kết quả nghiệp vụ bền vững:** phiếu đã commit, thao tác pending, xung đột cần xử lý.

Nếu lưu `shouldNavigate = true` vào SavedStateHandle mà không có cơ chế tiêu thụ, sau restore UI có thể điều hướng lặp. Nếu chỉ phát một event không lưu bất cứ trạng thái nào, trong một số tình huống event có thể bị bỏ lỡ khi collector không hoạt động. Lựa chọn mô hình event/effect cần có **quy tắc tiêu thụ, hủy và khôi phục** rõ ràng.

### 9.1. Không dùng toast làm bằng chứng đã lưu

Trường hợp lưu cục bộ thành công rồi app bị hủy trước khi Snackbar xuất hiện, người dùng có thể không thấy thông điệp. Khi mở lại, database vẫn chứa phiếu; UI nên hiển thị phiếu và trạng thái đồng bộ thực tế. Không dựa vào việc Snackbar/toast có phát hay không để quyết định ghi lại dữ liệu, vì có thể tạo phiếu trùng.

### 9.2. Chống bấm lặp không thay idempotency

ViewModel có thể vô hiệu hóa nút Lưu khi `Saving` và giảm yêu cầu trùng do người dùng bấm nhanh. Tuy nhiên, một sự kiện mạng có thể đã tới server rồi mất phản hồi, hoặc Worker có thể gửi lại sau process death. Vì vậy cần `operationId` ổn định, outbox bền vững và xử lý idempotent phía server. **State UI trong ViewModel không phải cơ chế đảm bảo exactly-once trên mạng.**

## 10. Quyền truy cập và API hệ điều hành sau khi khôi phục

App kiểm kê có nút mở camera. Nếu người dùng cấp quyền rồi chuyển sang Settings để thu hồi, `SavedStateHandle["cameraGranted"] = true` sẽ trở thành **thông tin sai**. Quyền hệ điều hành phải được hỏi lại qua API phù hợp tại thời điểm dùng tính năng hoặc khi quay lại foreground.

Ví dụ nguyên tắc:

```text
Người dùng bấm "Quét mã":
    đọc trạng thái quyền camera hiện tại
    nếu được cấp -> mở scanner
    nếu chưa quyết định -> xin quyền qua Activity/Fragment host
    nếu từ chối/hạn chế -> cho nhập mã thủ công hoặc hướng dẫn phù hợp

Khi quay lại màn hình:
    không tin boolean quyền lưu từ phiên trước
    kiểm tra điều kiện cần và cập nhật khả năng mở scanner
```

Thông tin như **“người dùng chọn tab Quét”** có thể lưu để khôi phục UI; nhưng **“ứng dụng có quyền quét”** phải phản ánh trạng thái thật của OS. API runtime permission yêu cầu một UI host phù hợp; ViewModel không nên giữ `Activity` chỉ để mở hộp thoại cấp quyền.

Với tác vụ nền, không tự mở Activity từ Worker để yêu cầu quyền hoặc giải quyết xung đột. Thay vào đó, lưu trạng thái cần can thiệp và cho UI xử lý khi người dùng mở ứng dụng theo cơ chế nền tảng.

## 11. Room, DataStore và WorkManager: không thay thế lẫn nhau

Ba công cụ thường xuất hiện khi nói “khôi phục trạng thái”, nhưng phục vụ những mục tiêu khác nhau.

| Thành phần | Mục đích | Không phù hợp để |
|---|---|---|
| `ViewModel` | Điều phối màn hình, giữ UI state qua configuration change | Bảo đảm dữ liệu sống sau process death |
| `SavedStateHandle`/`rememberSaveable` | Giữ giá trị UI nhỏ khi Android lưu được saved state | Lưu hàng nghìn bản ghi hoặc dữ liệu bắt buộc phải còn |
| `Room`/SQLite | Dữ liệu nghiệp vụ có cấu trúc, giao dịch và quan sát thay đổi | Trực tiếp điều hướng hoặc mở hộp thoại UI |
| `DataStore` | Cấu hình/giá trị nhỏ bền vững theo phương pháp phù hợp | Thay relational database cho dữ liệu có transaction phức tạp |
| `WorkManager` | Lên lịch công việc bền vững có điều kiện/khả năng retry | Giữ màn hình hay hứa chạy đúng một thời điểm tuyệt đối |
| Repository | Hợp đồng truy cập/ghi dữ liệu, ẩn chi tiết nguồn | Trở thành owner của Activity hoặc TextField |

### 11.1. Luồng phục hồi dữ liệu sau process death

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Activity/Compose
    participant VM as ViewModel
    participant SS as SavedStateHandle
    participant DB as Room + Outbox
    participant W as WorkManager
    U->>UI: Nhập mã và số lượng
    UI->>VM: onCodeChanged / onQuantityChanged
    VM->>SS: Ghi giá trị UI nhỏ
    U->>UI: Bấm Lưu
    UI->>VM: save()
    VM->>DB: Transaction phiếu + outbox
    DB-->>VM: Commit thành công
    VM-->>UI: Đã lưu trên thiết bị
    Note over UI,W: Activity/tiến trình có thể bị hệ thống hủy
    U->>UI: Mở app trở lại
    UI->>VM: ViewModel mới khi cần
    VM->>SS: Đọc draft nếu có snapshot
    VM->>DB: Observe phiếu đã lưu
    DB-->>UI: Dữ liệu bền vững được render lại
    W->>DB: Đọc outbox khi được chạy
```

Không giả định chuỗi callback theo sơ đồ luôn xảy ra đúng thứ tự trong mọi tình huống lifecycle. **Điều được bảo đảm bởi thiết kế** là dữ liệu đã commit tồn tại độc lập với UI và có thể được repository khôi phục. SavedStateHandle chỉ bổ sung tiện ích khi snapshot khả dụng.

### 11.2. Tại sao không khởi chạy đồng bộ trong một ViewModel duy nhất?

`viewModelScope.launch` phù hợp cho thao tác UI và yêu cầu tải dữ liệu thuộc màn hình. Nếu chỉ đồng bộ từ scope này, việc người dùng rời màn hình làm ViewModel bị clear có thể hủy request; tiến trình bị kết thúc càng làm mất mọi job trong RAM.

Đối với thao tác cần retry:

1. Commit dữ liệu + outbox vào database.
2. Yêu cầu scheduler phù hợp (ví dụ `WorkManager`) chạy khi có điều kiện, như mạng hợp lệ.
3. Worker đọc outbox và gửi cùng operation ID đã lưu.
4. Cập nhật trạng thái bền vững khi server xác nhận, hoặc giữ pending/lỗi cần can thiệp.
5. UI quan sát trạng thái từ repository và thể hiện chính xác.

**Lưu ý:** WorkManager có điều kiện và giới hạn; lịch chạy có thể bị hoãn do pin, mạng, force-stop hoặc OS. Nó không đảm bảo mọi request chạy đúng 5 phút sau khi bấm Lưu. Việc gửi lại phải an toàn và không phụ thuộc màn hình còn mở.

## 12. Kiểm thử: xoay, khôi phục, điều hướng và process death

Một test ViewModel với `SavedStateHandle` giả chỉ chứng minh logic đọc/ghi của ViewModel. **Nó chưa chứng minh** hệ thống thực sự khôi phục trạng thái qua vòng đời Android. Cần kiểm thử ở nhiều cấp:

| Cấp | Phép thử | Điều xác nhận |
|---|---|---|
| Unit – ViewModel | `onCodeChanged` cập nhật `SavedStateHandle` | StateFlow phát giá trị đúng |
| Unit – ViewModel | Tạo ViewModel mới với các giá trị saved-state đã biết | Logic khôi phục dùng đúng default/keys |
| Unit – domain | Phiếu thiếu mã hoặc số lượng sai | Không ghi database; trả lỗi phù hợp |
| UI – configuration | `ActivityScenario.recreate()` hoặc xoay thực tế | TextField/bộ lọc còn đúng, không giữ Activity cũ |
| UI – navigation | Từ danh sách → chi tiết → Back; sau đó pop entry | State tồn tại/biến mất theo owner và chủ đích |
| Instrumented – saved state | Tái tạo host qua cơ chế saved state phù hợp | `rememberSaveable`/`SavedStateHandle` thực sự phục hồi |
| Integration – persistence | Ghi phiếu rồi khởi tạo lại DB/repository | Dữ liệu đã commit còn, không phụ thuộc ViewModel |
| Integration – outbox | DB lỗi giữa transaction; server đã ghi nhưng mất ACK | Không lưu nửa chừng; retry không tạo trùng |
| Device – process death | Chuyển app xuống nền rồi mô phỏng hệ thống kết thúc tiến trình | UI dựng lại từ database; draft khôi phục nếu có snapshot |
| Device – force-stop | Force-stop rồi mở app lại | Không giả định snapshot hoặc Worker vẫn chạy như bình thường |
| Device – quyền camera | Thu hồi quyền trong Settings rồi quay lại app | Kiểm tra lại quyền, fallback nhập thủ công |
| Release – nâng cấp | Cài bản cũ, nâng lên bản mới giữ dữ liệu | Migration DB đúng; cấu hình tài khoản và outbox an toàn |

### 12.1. Unit test SavedStateHandle

```kotlin
@Test
fun query_is_read_from_saved_state_and_updated() {
    val handle = SavedStateHandle(
        mapOf("search_query" to "SP-001")
    )
    val vm = SearchViewModel(handle)

    assertEquals("SP-001", vm.query.value)

    vm.onQueryChanged("SP-002")

    assertEquals("SP-002", vm.query.value)
    assertEquals("SP-002", handle.get<String>("search_query"))
}
```

Ví dụ giả định test dùng JUnit và class `SearchViewModel` từ mục trước; cần import Test/Assertion và AndroidX Lifecycle theo cấu hình module. Nó xác minh **logic tại lớp ViewModel**, không mô phỏng Android tự lưu và phục hồi toàn bộ task.

### 12.2. Kiểm thử configuration change

Quy trình thực tế:

1. Mở màn hình nhập, nhập `SP-001` và số lượng `12`.
2. Xoay thiết bị hoặc gọi recreation trong kiểm thử instrumented.
3. Xác nhận TextField vẫn có đúng dữ liệu và không có hai ViewModel/observer chạy trùng.
4. Nhập tiếp, bấm Lưu, kiểm tra database có đúng một phiếu.
5. Rời màn hình và mở lại theo luồng navigation, kiểm tra hành vi của draft theo yêu cầu: giữ khi entry còn hay xóa khi entry bị pop.

Nếu `remember` thuần không đủ giữ giá trị sau recreate, đó là kết quả phù hợp với thiết kế của `remember`; sửa bằng `rememberSaveable` hoặc hoist vào ViewModel, không tự thêm một singleton giữ Activity.

### 12.3. Kiểm thử process death: tránh kết luận sai

Quy trình gợi ý:

1. Dùng một build thử có dữ liệu không nhạy cảm và thiết bị/emulator phù hợp.
2. Nhập một draft nhỏ; lưu một phiếu hoàn chỉnh và xác nhận đã commit.
3. Đưa app về nền, để hệ thống có cơ hội lưu saved-state snapshot khi thích hợp.
4. Sử dụng phương pháp **mô phỏng hệ thống hủy tiến trình** trong môi trường test, rồi mở lại qua task phù hợp.
5. Kiểm tra phiếu đã lưu vẫn tồn tại; draft được khôi phục **nếu** hệ thống và đường thử đã cung cấp saved state.
6. Lặp phép thử riêng với `force-stop` và với người dùng chủ động thoát màn hình, nhưng **không coi chúng tương đương** với hệ thống thu hồi tiến trình.

Chỉ thao tác “xoay màn hình” không đủ kiểm tra process death vì ViewModel có thể đã được giữ. Ngược lại, `adb shell am force-stop` tạo trạng thái package bị dừng có các tác động riêng lên lịch chạy nền và task; không dùng nó làm bằng chứng rằng SavedStateHandle luôn thất bại trong mọi process death. Ghi rõ công cụ, bước thử, OS và cách mở lại.

### 12.4. Những bất biến cần bảo vệ

```text
UI nói "Đã lưu trên thiết bị"
    => phiếu đã commit vào storage bền vững

UI nói "Đã đồng bộ"
    => đã có xác nhận hợp lệ từ server

ViewModel được tạo mới
    => danh sách phiếu có thể dựng lại từ repository

Navigation entry bị pop
    => state chỉ thuộc entry không bắt buộc tồn tại nữa

Camera permission được lưu trong một lần trước
    => KHÔNG thay thế việc kiểm tra quyền hiện tại

Retry đồng bộ sau process death
    => không sinh operation ID mới cho cùng thao tác
```

## 13. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Tin rằng `ViewModel` sống sau process death | Mất draft/phiếu khi app được tạo tiến trình mới | SavedStateHandle cho UI nhỏ, DB cho dữ liệu quan trọng |
| Lưu toàn bộ list lớn vào `SavedStateHandle` | Bundle phình to, khôi phục chậm hoặc lỗi | Chỉ giữ ID/bộ lọc; tải lại list từ repository |
| Dùng `remember` cho input cần giữ qua xoay | TextField trở về mặc định | `rememberSaveable` hoặc state hoisted |
| Lưu cùng TextField ở `rememberSaveable` và ViewModel | Hai nguồn chân lý, UI hiển thị giá trị cũ | Chọn một owner cho từng giá trị |
| Ghi dữ liệu khi `onDestroy()` | Không đảm bảo callback khi process death | Commit theo hành động nghiệp vụ hoặc auto-save |
| Đưa `Activity` vào ViewModel | Leak và callback dùng UI đã hủy | UI nhận state; domain/repository không giữ Activity |
| Dùng `viewModelScope` như job nền bền vững | Job bị hủy khi owner kết thúc hoặc process chết | Outbox + WorkManager |
| Dùng `saveState` navigation để giữ dữ liệu nghiệp vụ lâu dài | Pop/remove entry làm state mất | DB/repository và chính sách lưu nháp |
| Lưu token/quyền camera trong Bundle để tái dùng | Rủi ro bảo mật và quyền đã thay đổi | Lưu token theo chính sách bảo mật; kiểm tra quyền thực tế |
| Báo “đã đồng bộ” ngay sau ghi DB | Người dùng hiểu sai trạng thái server | Tách `SavedLocally` và `Synced` |
| Test force-stop rồi kết luận mọi process death giống nhau | Đánh giá sai khả năng khôi phục | Test tách biệt từng đường lifecycle và mô tả rõ điều kiện |
| Luôn tự retry network mà không idempotency | Có thể tạo bản ghi trùng | Operation ID cố định và backend xử lý gửi lặp |

## 14. Bài thực hành: sửa màn hình đang làm mất phiếu

### Đề bài

Một ứng dụng Android quản lý phiếu giao hàng. Nhân viên nhập mã kiện, số lượng và ghi chú, sau đó bấm **Lưu**. Khi offline, app phải ghi phiếu cục bộ và đồng bộ sau. Nhóm hiện có:

```kotlin
class DeliveryActivity : ComponentActivity() {
    private var packageCode = ""
    private val pending = mutableListOf<String>()

    fun onCodeChanged(text: String) {
        packageCode = text
    }

    fun onSaveClicked() {
        pending.add(packageCode)
        Toast.makeText(this, "Đã lưu", Toast.LENGTH_SHORT).show()
        GlobalScope.launch {
            api.upload(packageCode)
        }
    }
}
```

Nhóm thấy khi xoay màn hình, trường mã kiện bị xóa; khi Android thu hồi tiến trình, những phiếu trong `pending` biến mất; đôi lúc server có bản ghi trùng. Tính năng quét camera còn bị lỗi sau khi nhân viên thay đổi quyền trong Settings.

Hãy thực hiện:

1. Chỉ ra **ít nhất sáu vấn đề** về vòng đời, state, dữ liệu, đồng bộ và quyền.
2. Phân loại `packageCode`, `pending`, phiếu đã lưu và quyền camera theo bảng cơ chế phù hợp.
3. Thiết kế `DeliveryViewModel` sở hữu `SavedStateHandle` và trạng thái UI; giải thích field nào cần thêm auto-save để tránh mất nháp quan trọng.
4. Thiết kế `DeliveryRepository.saveLocally()` có transaction phiếu + outbox, và mô tả hậu điều kiện để UI được báo “Đã lưu”.
5. Chỉ ra vai trò của Room, WorkManager và backend idempotency; giải thích vì sao `GlobalScope.launch` không đáp ứng yêu cầu bền vững.
6. Đề xuất **hai unit test, hai integration test và bốn thử nghiệm vòng đời/thiết bị**.
7. Mô tả trạng thái UI khi lưu cục bộ thành công nhưng đồng bộ server thất bại.

### Gợi ý tự đối chiếu

**Vấn đề có thể nhận ra:**

- Dữ liệu nhập là trường của Activity, nên mất khi instance được tạo lại.
- `pending` chỉ là danh sách RAM; không sống qua process death, không có transaction.
- Toast “Đã lưu” không có bằng chứng ghi bền vững.
- `GlobalScope` không gắn lifecycle đúng và không thay thế công việc nền bền vững.
- Không có outbox hoặc operation ID ổn định để retry an toàn.
- Callback mạng có thể chạy khi Activity bị hủy; không có mapping lỗi cho người dùng.
- Không kiểm tra lại quyền camera sau khi quay lại Settings.
- UI/data/permission bị trộn vào Activity; khó kiểm thử và khó thay framework.

**Phân lớp đề xuất:**

```text
Activity / Compose:
  render UiState, nhận nhập liệu, xin quyền camera qua UI host

DeliveryViewModel + SavedStateHandle:
  code, quantityText, bộ lọc nhỏ và trạng thái điều phối
  gọi SaveDeliveryUseCase; không giữ Activity

DeliveryRepository + Room:
  transaction { save delivery; enqueue outbox(operationId) }
  phát Flow dữ liệu đã lưu và trạng thái đồng bộ

WorkManager:
  khi được Android chạy, đọc outbox và gửi lại an toàn
  lỗi tạm thời -> pending / retry có kiểm soát
  xung đột / hết phiên -> yêu cầu xử lý phù hợp
```

**Kiểm thử đề xuất:** unit test `SavedStateHandle` lưu/khôi phục mã kiện; unit test validation; integration test atomic transaction và ACK bị mất; thiết bị thử xoay, background/process death, force-stop riêng, từ chối/thu hồi quyền camera và mở lại. Khi mạng lỗi sau commit, UI hiển thị **“Đã lưu trên thiết bị — Chờ đồng bộ”**, không phải “Mất phiếu” và cũng chưa phải “Đã đồng bộ”.

## 15. Checklist và kết luận

Trước khi triển khai một màn hình Android, hãy kiểm tra:

1. **Đã xác định owner?** State thuộc composable, ViewModel, navigation entry hay dữ liệu toàn ứng dụng?
2. **Đã phân biệt recreation và process death?** ViewModel giải quyết một phần thay đổi cấu hình, không tồn tại qua mọi lần tạo tiến trình.
3. **Dữ liệu UI nhỏ được lưu đúng chỗ?** Dùng `rememberSaveable` hoặc `SavedStateHandle`, không nhồi payload lớn vào Bundle.
4. **Chỉ có một nguồn chân lý?** Compose chỉ đọc và cập nhật state của ViewModel nếu ViewModel sở hữu giá trị.
5. **Dữ liệu nghiệp vụ có được commit bền vững?** Lưu vào Room/SQLite hoặc nơi lưu thích hợp trước khi báo “đã lưu”.
6. **Nháp quan trọng có cơ chế auto-save?** Không xem saved instance state là nơi duy nhất giữ một biểu mẫu dài.
7. **Đồng bộ tách khỏi UI?** Outbox + WorkManager và idempotency không phụ thuộc Activity đang mở.
8. **Quyền hệ điều hành được kiểm tra lại?** Không sử dụng boolean đã saved như trạng thái permission hiện hành.
9. **Navigation scope rõ ràng?** Pop destination có thể xóa ViewModel/state của entry; dữ liệu cần giữ phải nằm ngoài entry.
10. **Đã kiểm thử đúng tình huống?** Xoay, recreate, process death có saved snapshot, Back, force-stop, nâng cấp và thiết bị thật là các trường hợp khác nhau.

**Điểm cần nhớ:** `ViewModel` giúp màn hình giữ **state trong bộ nhớ** qua thay đổi cấu hình; `SavedStateHandle` và `rememberSaveable` giúp khôi phục **trạng thái UI nhỏ** khi Android có saved-state snapshot; Room/DataStore và những cơ chế lưu trữ phù hợp mới chịu trách nhiệm cho **dữ liệu cần bền vững**. Khi kết hợp đúng owner, lifecycle-aware collection, repository và WorkManager, màn hình có thể được tạo lại bao nhiêu lần mà không biến một thao tác người dùng đã lưu thành dữ liệu bị mất.
