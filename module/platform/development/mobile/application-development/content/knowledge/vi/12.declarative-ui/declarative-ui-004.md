# Quản lý state hoisting và luồng sự kiện của component

> **Chương:** Giao diện khai báo  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; làm việc với SDK gốc, vòng đời, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **state**, **event**, **state holder**, **state hoisting** và **unidirectional data flow (UDF)** trong giao diện khai báo.
2. Phân biệt component **stateful** và **stateless**, biết khi nào nên giữ state nội bộ và khi nào cần đưa state lên component cha, screen hoặc ViewModel.
3. Áp dụng nguyên tắc **state đi xuống, sự kiện đi lên** bằng cặp tham số **value/onValueChange** và các callback có tên rõ nghĩa.
4. Tổ chức màn hình Android bằng **Jetpack Compose**, **ViewModel**, **StateFlow** và xử lý event, đồng thời tránh nhân bản nguồn dữ liệu.
5. Đối chiếu cùng nguyên lý với **SwiftUI @State, @Binding** và mô hình quan sát state hiện đại trên iOS.
6. Thiết kế một form lưu bản nháp ngoại tuyến có trạng thái **đang sửa / đang lưu / đã lưu local / lỗi**, tránh nhấn Lưu trùng và tránh hiển thị “Đã lưu” cho phiên bản vừa sửa nhưng chưa được ghi.
7. Kiểm thử component, event handler, khôi phục state, recomposition và các trường hợp bất đồng bộ mà không phụ thuộc vào thiết bị thật ở mọi phép thử.

## 1. Bài toán: một ô nhập nhưng ba nơi cần biết giá trị

Ứng dụng bảo trì có màn hình **Sửa phiếu #42**:

- Component **Mã thiết bị** hiển thị và cho nhập mã.
- Component **Tóm tắt phiếu** hiển thị mã và ghi chú hiện tại.
- Nút **Lưu trên thiết bị** cần kiểm tra dữ liệu rồi yêu cầu repository ghi bản nháp.
- Khi mất mạng, phiếu đã lưu vẫn phải được hiển thị là **Chờ đồng bộ**, không phải **Đã đồng bộ**.

Nếu component nhập mã giữ một bản state riêng, tóm tắt giữ một bản khác và ViewModel còn lưu bản thứ ba, chúng có thể khác nhau:

~~~text
Ô nhập:        "EQ-042"
Tóm tắt:       "EQ-041"    <- không được cập nhật
Dữ liệu lưu:   "EQ-040"    <- handler đọc state cũ
~~~

Lỗi này không nằm ở TextField, mà ở **quyền sở hữu dữ liệu** và đường truyền thay đổi.

Cách tiếp cận giao diện khai báo:

1. Một nơi **sở hữu state** làm nguồn sự thật tại phạm vi thích hợp.
2. Component con nhận state hiện tại để **render**.
3. Khi người dùng thao tác, component con phát **event**.
4. Owner xử lý event, có thể áp dụng quy tắc nghiệp vụ hoặc gọi repository.
5. Owner phát state mới và framework cập nhật UI tương ứng.

**Không phải mọi giá trị đều cần đưa lên ViewModel.** Một dropdown chỉ mở/đóng cục bộ có thể giữ state trong chính component. Hoisting cần đúng **phạm vi sử dụng**, không phải “đẩy tất cả lên cao nhất”.

## 2. State và event là hai loại thông tin khác nhau

### 2.1. State trả lời: UI hiện là gì?

**State** là dữ liệu mô tả UI tại một thời điểm:

- Ô nhập đang chứa **EQ-042**.
- Bộ lọc được chọn là **Chờ đồng bộ**.
- Nút Lưu đang **disabled** vì request đang chạy.
- Màn hình đang **loading**, **error**, **ready** hoặc **empty**.
- Bản nháp được xác nhận lưu local tới revision **5**.

State thường cần **quan sát được**, để giao diện khai báo nhận thay đổi và cập nhật đúng phần UI phụ thuộc nó.

### 2.2. Event trả lời: điều gì vừa xảy ra hoặc được yêu cầu?

**Event** là thông tin về hành động:

- Người dùng nhập **EQ-042**.
- Người dùng chạm **Lưu**.
- Người dùng chọn một phiếu trong danh sách.
- Hệ thống báo không còn mạng.
- Repository trả kết quả lưu thành công/thất bại.
- Người dùng bấm **Thử lại**.

Một event **không tự động là state mới**. Ví dụ chạm Lưu có thể bị từ chối nếu đang lưu, dữ liệu không hợp lệ hoặc quyền không đủ.

### 2.3. Effect là tác động ra ngoài

Ngoài chuyển state, event handler có thể tạo **side effect**:

- Ghi database.
- Gọi API.
- Yêu cầu quyền camera.
- Điều hướng.
- Hiển thị snackbar hoặc mở sheet.
- Đưa công việc vào hàng đợi đồng bộ.

Cần phân biệt **mô hình UI state** với **thao tác có tác động bên ngoài**. Hệ thống giao diện có thể render lại nhiều lần; việc render **không** được tự động gọi ghi file hay gửi mạng.

## 3. Unidirectional Data Flow (UDF): state xuống, event lên

~~~mermaid
flowchart TD
    U["Người dùng tương tác"] --> E["Component phát event"]
    E --> H["State holder / ViewModel xử lý"]
    H --> B{"Cần logic hoặc I/O?"}
    B -->|"Không"| S["Tạo state mới"]
    B -->|"Có"| R["Repository / nghiệp vụ"]
    R --> S
    S --> V["Component nhận state"]
    V --> UI["UI khai báo được cập nhật"]
    UI --> U
~~~

**Hai chiều giao tiếp không đồng nghĩa dữ liệu có hai owner.** Trong UDF, state được truyền từ owner xuống con; event/request được gửi từ con lên owner.

Một vòng đơn giản:

~~~text
State: code = "EQ-04"
    ↓
TextField(value = code)
    ↓ user nhập '2'
onValueChange("EQ-042")                <- event
    ↑
Owner kiểm tra, cập nhật code
    ↓
State: code = "EQ-042"
    ↓
TextField render giá trị mới
~~~

Điểm quan trọng: **TextField đề xuất giá trị mới, không quyết định dữ liệu nghiệp vụ đã được lưu**.

### Vì sao UDF có ích?

| Lợi ích | Ý nghĩa trong app di động |
|---|---|
| **Single source of truth** | Tóm tắt và ô nhập không hiển thị hai mã thiết bị khác nhau |
| **Dễ dự đoán** | Có thể truy ngược từ thao tác → handler → state → UI |
| **Dễ kiểm thử** | Component con kiểm tra đầu vào/đầu ra bằng tham số và callback |
| **Phân quyền trách nhiệm** | UI không cần biết database và quy tắc phân quyền backend |
| **Xử lý bất đồng bộ rõ** | Trạng thái saving/error/saved được mô hình hóa thay vì thay text ngẫu nhiên |
| **Tương thích kiến trúc nhiều nền tảng** | Cùng ý tưởng áp dụng cho Jetpack Compose, SwiftUI và những framework khai báo khác |

Nhưng UDF cũng có chi phí: nếu đẩy mọi event qua một đối tượng khổng lồ hoặc dùng callback quá chung chung, luồng dễ khó đọc. Vì vậy cần thiết kế **phạm vi owner** và **tên event** có ý nghĩa.

## 4. State hoisting là gì?

**State hoisting** là đưa state ra khỏi component con và giao cho một component/đối tượng bao ngoài sở hữu. Component con trở thành **stateless đối với phần state đó**: nhận một giá trị và một cách báo yêu cầu thay đổi.

Trong Jetpack Compose, mẫu rất phổ biến:

~~~kotlin
@Composable
fun DeviceCodeField(
    value: String,
    onValueChange: (String) -> Unit
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text("Mã thiết bị") },
        singleLine = true
    )
}
~~~

**DeviceCodeField** không lưu mã trong một **remember** riêng; nó chỉ hiển thị **value** được truyền vào và gọi **onValueChange** khi người dùng gõ.

Owner:

~~~kotlin
@Composable
fun DeviceCodeEditor() {
    var code by rememberSaveable {
        mutableStateOf("")
    }

    Column {
        DeviceCodeField(
            value = code,
            onValueChange = { requestedCode ->
                code = requestedCode
            }
        )

        Text(text = "Đang nhập: $code")
    }
}
~~~

Hai UI con cùng đọc **code** do **DeviceCodeEditor** sở hữu. Khi nhập, một owner cập nhật giá trị và các nơi hiển thị được render theo state mới.

**Ví dụ yêu cầu:** project đã bật Jetpack Compose và Material TextField/Column/Text tương ứng; cần các import từ Compose Runtime, Saveable, Foundation và Material. Đoạn code chỉ minh họa component, không phải file Android project độc lập.

### “Stateless” không có nghĩa hoàn toàn không có state

Một component có thể **stateless đối với deviceCode** nhưng vẫn giữ state riêng cho chi tiết nội bộ như có mở tooltip hay không. Hoisting là **quyết định cho từng state**, không phải nhãn tuyệt đối cho toàn bộ component.

## 5. Chọn owner: thấp nhất nhưng đủ dùng

Nguyên tắc hữu ích: đưa state lên **lowest common ancestor** của các component cần đọc/ghi nó, trừ khi **business logic** yêu cầu state holder rộng hơn như screen-level ViewModel.

~~~mermaid
flowchart TD
    SC["Màn hình Sửa phiếu (screen owner)"] --> F["Form nhập liệu"]
    SC --> SM["Tóm tắt + trạng thái Lưu"]
    F --> CODE["DeviceCodeField"]
    F --> NOTE["NoteField"]
    SC --> BTN["Nút Lưu"]
    CODE -. "CodeChanged" .-> SC
    NOTE -. "NoteChanged" .-> SC
    BTN -. "SaveClicked" .-> SC
    SC --> REP["Repository"]
~~~

Ví dụ:

- **Tooltip** chỉ xuất hiện trong **DeviceCodeField** → để local.
- **Mã thiết bị** dùng trong field, summary và validation → đặt ở owner chung của các phần đó.
- **Kết quả lưu database**, **quyền người dùng**, **trạng thái đồng bộ** → thường cần state holder của screen/feature với data layer.
- **Bộ lọc áp dụng cho hai tab độc lập** → owner ở cấp cha chứa hai tab hoặc state holder rộng hơn nếu cần persist/logic nghiệp vụ.
- **Token phiên đăng nhập** → không nằm trong UI component, mà ở tầng auth/storage phù hợp.

### Bảng quyết định nhanh

| Loại state | Owner thường hợp lý | Cơ chế ví dụ |
|---|---|---|
| Mở/đóng tooltip của một ô | Component đó | remember |
| Một nút đang có hiệu ứng pressed/animation nội bộ | UI component | remember / effect thích hợp |
| Giá trị một ô mà sibling cần đọc | Component cha chung | rememberSaveable + callback |
| Form có validation từ repository | Screen-level state holder | ViewModel + UI state |
| Loading/error của tác vụ ghi phiếu | ViewModel/use case tương ứng | StateFlow + repository |
| Bản nháp đã lưu local | Repository/database | Room/DataStore/file phù hợp |
| Hàng đợi chờ đồng bộ nhiều màn hình | Data layer, background scheduler | Database + WorkManager nếu phù hợp |
| Quyền camera/vị trí | Platform API + owner của tính năng | Android permission/ActivityResult API |
| Navigation | Navigation owner | NavController/event callback phù hợp |

Không nhất thiết state holder nào cũng là ViewModel. Có thể dùng một **plain Kotlin state holder** cho logic giao diện phức tạp nhưng không cần truy cập data layer, hoặc **SwiftUI view/model** ở mức phù hợp.

## 6. Component stateful và stateless: khi nào dùng mỗi loại?

### 6.1. Stateful dễ dùng ngay

~~~kotlin
@Composable
fun ExpandableHint() {
    var expanded by remember {
        mutableStateOf(false)
    }

    Column {
        TextButton(onClick = { expanded = !expanded }) {
            Text("Xem gợi ý")
        }

        if (expanded) {
            Text("Ví dụ: EQ-042")
        }
    }
}
~~~

Đây là state nhỏ, chỉ dùng nội bộ; không có yêu cầu cho component khác đọc **expanded**. Giữ state trong **ExpandableHint** hợp lý.

### 6.2. Stateless dễ dùng lại và test

~~~kotlin
@Composable
fun ExpandableHint(
    expanded: Boolean,
    onExpandedChange: (Boolean) -> Unit
) {
    Column {
        TextButton(
            onClick = { onExpandedChange(!expanded) }
        ) {
            Text(if (expanded) "Ẩn gợi ý" else "Xem gợi ý")
        }

        if (expanded) {
            Text("Ví dụ: EQ-042")
        }
    }
}
~~~

Caller có thể:

- Cho nhiều component mở/đóng đồng bộ.
- Ghi nhận sự kiện mở trợ giúp.
- Khóa thao tác theo quyền hoặc trạng thái screen.
- Viết test xác nhận callback được gọi mà không cần tạo state bên trong component.

### 6.3. Cung cấp cả hai lớp API khi cần

Một thư viện component có thể có:

- **Stateless core**: nhận value và callback.
- **Stateful convenience wrapper**: tự tạo owner bằng remember/rememberSaveable rồi gọi stateless core.

Không bắt mọi người sử dụng một API khó chịu khi không cần chia sẻ state. Nhưng **không** tạo hai nguồn state cho cùng một giá trị rồi cố giữ chúng bằng effect.

## 7. Event API nên mô tả ý nghĩa, không chỉ mô tả click

Các callback phổ biến:

~~~kotlin
onValueChange: (String) -> Unit
onSaveRequested: () -> Unit
onDeleteConfirmed: (String) -> Unit
onPhotoSelected: (Uri) -> Unit
onRetry: () -> Unit
~~~

**onSaveRequested** truyền ý định rõ hơn **onClick** khi đó là hành động nghiệp vụ. Tuy nhiên, ở component nút dùng chung, **onClick** vẫn là API tự nhiên; caller quyết định ý nghĩa hành động.

### Cần truyền dữ liệu gì?

- Sự kiện **CodeChanged** nên chứa **mã được đề nghị**, không chứa toàn bộ ViewModel.
- **PhotoSelected** nên chứa tham chiếu URI/tệp đúng API và điều kiện quyền.
- **SaveClicked** có thể không có payload nếu owner đã nắm state form mới nhất.
- **OpenDetail** nên chứa **ID ổn định**, tránh truyền đối tượng UI mutable xuyên màn hình.
- Không truyền **Activity/Context** hoặc repository vào component thuần render chỉ để phát một event.

### Khi callback được phép từ chối giá trị

Một component con gọi **onValueChange("EQ-042!")**, owner có thể:

1. Chấp nhận nguyên giá trị để người dùng sửa sau.
2. Chuẩn hóa chữ hoa hoặc khoảng trắng theo yêu cầu UX.
3. Từ chối ký tự không hợp lệ và tiếp tục truyền giá trị cũ xuống.
4. Lưu giá trị gốc nhưng hiển thị validation riêng.

Đây là lợi ích của hoisting: component không tự quyết định policy dữ liệu.

**Cẩn trọng:** chuẩn hóa mạnh ở mỗi ký tự có thể làm nhảy con trỏ/IME composition, nhất là nhập tiếng Việt. Phân biệt **raw input state** với **normalized/validated domain value**; nhiều quy tắc nên áp dụng khi blur hoặc submit thay vì ép text ngay khi gõ.

## 8. Kiến trúc Compose: tách Route và Screen

Một quy ước hữu ích:

- **Route/container composable:** lấy ViewModel qua dependency injection/factory, thu thập state theo lifecycle, nối callback.
- **Screen/stateless composable:** nhận **uiState** và **onAction**, chỉ render và phát event.
- **Reusable component:** nhận phần state nhỏ và callback mà nó cần.
- **ViewModel:** điều phối logic, validation, gọi repository, tạo UI state.
- **Repository:** chịu trách nhiệm lưu cục bộ, đồng bộ và truy cập dữ liệu.

~~~text
DraftRoute(viewModel)
  └── DraftScreen(uiState, onAction)
        ├── DeviceCodeField(value, onValueChange)
        ├── NoteField(value, onValueChange)
        ├── SaveStatus(text)
        └── Button(onClick)
              ↓ action
        DraftViewModel
              ↓
        DraftRepository
              ↓
        Local database / network
~~~

### Vì sao không truyền ViewModel vào từng ô?

~~~kotlin
// Cách dễ tạo phụ thuộc chặt:
@Composable
fun DeviceCodeField(viewModel: DraftViewModel) {
    // Component buộc phải biết state và nghiệp vụ của toàn screen.
}
~~~

Một component như vậy khó xem preview, khó test riêng, dễ trùng dependencies và khó chuyển sang màn hình khác.

Thay bằng:

~~~kotlin
@Composable
fun DeviceCodeField(
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier,
        label = { Text("Mã thiết bị") },
        singleLine = true
    )
}
~~~

Component chỉ biết giá trị và event, không biết repository hay token phiên đăng nhập.

## 9. Ví dụ Compose: UI state và các hành động của form

Ta xây mô hình **lưu một phiếu nháp ngoại tuyến** có mã thiết bị và ghi chú. Ví dụ giả định app đã có Kotlin, AndroidX ViewModel, Compose, Lifecycle Compose và coroutine/StateFlow tương thích.

### 9.1. Mô hình immutable UI state

~~~kotlin
data class DraftUiState(
    val deviceCode: String = "",
    val note: String = "",
    val revision: Long = 0L,
    val savedRevision: Long? = null,
    val savingRevision: Long? = null,
    val errorMessage: String? = null
) {
    val isSaving: Boolean
        get() = savingRevision != null

    val canSave: Boolean
        get() = deviceCode.isNotBlank() && !isSaving

    val statusText: String
        get() = when {
            isSaving -> "Đang lưu trên thiết bị..."
            errorMessage != null -> "Lưu thất bại: $errorMessage"
            savedRevision == revision ->
                "Đã lưu trên thiết bị — chờ đồng bộ"
            else -> "Có thay đổi chưa lưu"
        }
}
~~~

**Vì sao dùng revision?**

- Người dùng sửa form → **revision** tăng.
- Khi bấm Lưu → lưu một **snapshot** của revision đó.
- Nếu người dùng sửa tiếp trong khi thao tác lưu đang chạy, **revision hiện tại** có thể khác revision đã đưa vào repository.
- Khi lưu thành công, chỉ cập nhật **savedRevision** theo snapshot đã ghi; **không** tuyên bố form hiện tại đã được lưu nếu phiên bản mới chưa ghi.

Đây là mô hình minh họa cho bài học state/event. Ứng dụng sản phẩm cần định danh bản ghi, version/transaction, concurrency và chiến lược xử lý xung đột rõ hơn.

### 9.2. Hành động từ UI

~~~kotlin
sealed interface DraftAction {
    data class CodeChanged(val value: String) : DraftAction
    data class NoteChanged(val value: String) : DraftAction
    data object SaveRequested : DraftAction
    data object ErrorDismissed : DraftAction
}
~~~

**data object** đòi hỏi phiên bản Kotlin hỗ trợ cú pháp này. Nếu dự án cũ, có thể dùng **object SaveRequested** và **object ErrorDismissed** thay thế.

Ý nghĩa:

- **CodeChanged/NoteChanged** là hành động người dùng thay đổi giá trị.
- **SaveRequested** chỉ là yêu cầu; handler còn phải kiểm tra hợp lệ và trạng thái đang lưu.
- **ErrorDismissed** cho phép dọn lỗi hiển thị, không có nghĩa lỗi hạ tầng đã được sửa.

Không cần tạo 100 kiểu event cho mọi thành phần. Nếu screen nhỏ, các callback có tên rõ nghĩa như **onCodeChange/onSave** có thể dễ đọc hơn một sealed hierarchy.

### 9.3. Data contract

~~~kotlin
data class DraftRecord(
    val deviceCode: String,
    val note: String,
    val revision: Long
)

interface DraftRepository {
    suspend fun saveLocal(record: DraftRecord)
}
~~~

Đây là **giao diện hợp đồng**. Phần triển khai thật có thể dùng Room/database hoặc storage phù hợp; phải commit thành công trước khi hàm trả về bình thường. Nếu lưu lỗi, hàm ném exception để state holder báo lại.

**Không giả định** interface trên tự sinh database hay khả năng đồng bộ. Nhãn **“chờ đồng bộ”** chỉ có ý nghĩa khi hệ thống thật có một mô hình queue/trạng thái đồng bộ tương ứng.

### 9.4. ViewModel: owner của screen state

~~~kotlin
class DraftViewModel(
    private val repository: DraftRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(DraftUiState())
    val uiState: StateFlow<DraftUiState> = _uiState.asStateFlow()

    fun onAction(action: DraftAction) {
        when (action) {
            is DraftAction.CodeChanged -> {
                _uiState.update { state ->
                    state.copy(
                        deviceCode = action.value,
                        revision = state.revision + 1,
                        errorMessage = null
                    )
                }
            }

            is DraftAction.NoteChanged -> {
                _uiState.update { state ->
                    state.copy(
                        note = action.value,
                        revision = state.revision + 1,
                        errorMessage = null
                    )
                }
            }

            DraftAction.SaveRequested -> saveCurrentDraft()

            DraftAction.ErrorDismissed -> {
                _uiState.update { it.copy(errorMessage = null) }
            }
        }
    }

    private fun saveCurrentDraft() {
        val snapshot = _uiState.value

        if (snapshot.isSaving) return

        if (snapshot.deviceCode.isBlank()) {
            _uiState.update {
                it.copy(errorMessage = "Vui lòng nhập mã thiết bị")
            }
            return
        }

        // Chốt phiên bản cần lưu trước khi bắt đầu bất đồng bộ.
        val record = DraftRecord(
            deviceCode = snapshot.deviceCode.trim(),
            note = snapshot.note,
            revision = snapshot.revision
        )

        _uiState.update {
            it.copy(
                savingRevision = snapshot.revision,
                errorMessage = null
            )
        }

        viewModelScope.launch {
            try {
                repository.saveLocal(record)

                _uiState.update { state ->
                    state.copy(
                        savingRevision = null,
                        savedRevision = snapshot.revision
                    )
                }
            } catch (cancelled: CancellationException) {
                _uiState.update {
                    it.copy(savingRevision = null)
                }
                throw cancelled
            } catch (error: Exception) {
                _uiState.update { state ->
                    state.copy(
                        savingRevision = null,
                        errorMessage = if (
                            state.revision == snapshot.revision
                        ) {
                            "Không thể ghi bản nháp"
                        } else {
                            null // Người dùng đã sửa sang revision khác.
                        }
                    )
                }
            }
        }
    }
}
~~~

**Các import dự kiến:** AndroidX Lifecycle ViewModel/viewModelScope, Kotlin coroutines (**CancellationException**, **launch**), **MutableStateFlow**, **StateFlow**, **asStateFlow**, **update**. Để tạo ViewModel có tham số repository, project phải có **ViewModelProvider.Factory** hoặc cơ chế dependency injection; không thể gọi **viewModel()** mặc định nếu chưa cấu hình factory phù hợp.

**Thiết kế minh họa có giới hạn:**

1. Chưa có cơ chế tải bản nháp từ database khi screen được mở.
2. Chưa phân biệt trạng thái đồng bộ server; savedRevision chỉ có nghĩa **lưu local thành công**.
3. Chưa xử lý nhiều lệnh ghi đồng thời từ các tiến trình/worker khác, ID phiếu, retry hoặc migration.
4. Khi người dùng sửa tiếp trong lúc lưu, form vẫn cho nhập; revision mới không bị gán nhầm là đã lưu.
5. Lỗi được chuyển thành state có thể kiểm thử; không hiển thị trực tiếp exception chứa thông tin nhạy cảm.
6. Không nuốt **CancellationException** để coroutine có thể hủy theo lifecycle.

**Lưu ý về cạnh tranh cập nhật:** phần kiểm tra **snapshot.isSaving** và cập nhật **savingRevision** giả định handler UI chạy tuần tự trên main thread. Nếu có event từ nhiều thread hoặc nguồn cập nhật song song, cần đưa mọi mutation về một actor/dispatcher hoặc cơ chế tuần tự hóa phù hợp và kiểm thử race.

## 10. Compose Screen: chỉ render và phát event

~~~kotlin
@Composable
fun DraftScreen(
    state: DraftUiState,
    onAction: (DraftAction) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text(
            text = "Phiếu bảo trì",
            style = MaterialTheme.typography.headlineSmall
        )

        DeviceCodeField(
            value = state.deviceCode,
            onValueChange = {
                onAction(DraftAction.CodeChanged(it))
            }
        )

        OutlinedTextField(
            value = state.note,
            onValueChange = {
                onAction(DraftAction.NoteChanged(it))
            },
            label = { Text("Ghi chú") },
            minLines = 3
        )

        Text(text = state.statusText)

        Button(
            enabled = state.canSave,
            onClick = {
                onAction(DraftAction.SaveRequested)
            }
        ) {
            Text("Lưu trên thiết bị")
        }
    }
}
~~~

Cần các import Compose Foundation layout/scroll, **rememberScrollState**, **verticalScroll**, Material 3 và **Modifier**. **DeviceCodeField** là component từ phần 8.

Điểm đáng chú ý:

- UI chỉ đọc **state**.
- Thao tác gọi **onAction**.
- Không có code ghi file/network trong thân composable.
- Nút có trạng thái disabled khi đang lưu.
- Nội dung có thể cuộn khi bàn phím hoặc cỡ chữ lớn gây thiếu chỗ.

### Route thu thập StateFlow

~~~kotlin
@Composable
fun DraftRoute(viewModel: DraftViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    DraftScreen(
        state = state,
        onAction = viewModel::onAction
    )
}
~~~

Cần thư viện **androidx.lifecycle.compose.collectAsStateWithLifecycle** và import delegate **getValue**. ViewModel được cung cấp từ owner/factory ở tầng điều hướng, thay vì tạo một instance mới trong từng lần recomposition.

**collectAsStateWithLifecycle** giúp state được thu thập theo vòng đời Android phù hợp. Nó không biến dữ liệu trong ViewModel thành lưu trữ bền vững sau process death.

## 11. Luồng event thực tế khi người dùng nhấn Lưu

~~~mermaid
sequenceDiagram
    participant P as Người dùng
    participant C as DraftScreen
    participant V as DraftViewModel
    participant R as DraftRepository
    participant D as Local database
    P->>C: Nhấn "Lưu"
    C->>V: SaveRequested
    V->>V: Kiểm tra form, chốt revision
    V-->>C: state(savingRevision != null)
    V->>R: saveLocal(snapshot)
    R->>D: commit dữ liệu
    alt Ghi thành công
        D-->>R: confirmed
        R-->>V: return
        V-->>C: state(savedRevision = snapshot.revision)
    else Ghi thất bại
        D-->>R: error
        R-->>V: exception
        V-->>C: state(errorMessage)
    end
~~~

**Nếu người dùng tiếp tục nhập trong lúc đang lưu**, owner vẫn có revision mới. Khi repository xác nhận revision cũ:

~~~text
revision hiện tại = 6
savingRevision     = 5
savedRevision      = null

Repository hoàn tất lưu revision 5:

revision hiện tại = 6
savingRevision     = null
savedRevision      = 5

Kết luận: form hiện tại (revision 6) vẫn có thay đổi chưa lưu.
~~~

Tránh code ngây thơ:

~~~kotlin
repository.saveLocal(snapshot)
_uiState.update { it.copy(isSaved = true) }
~~~

Nếu không theo dõi phiên bản, **isSaved=true** có thể áp dụng nhầm cho giá trị mới người dùng vừa sửa trong lúc chờ kết quả.

### Những lựa chọn khi đang lưu

- **Khóa các field:** đơn giản hơn, nhưng người dùng phải chờ; phù hợp giao dịch ngắn.
- **Cho sửa tiếp + revision:** linh hoạt hơn nhưng owner phải biết snapshot nào được ghi.
- **Autosave có debounce:** phù hợp biểu mẫu nhập dài, nhưng phải tránh ghi trùng, race và lỗi im lặng.
- **Lưu ngay local rồi sync nền:** thường tốt cho offline-first, nhưng cần cơ chế durable queue và trạng thái server riêng.

Không có lựa chọn duy nhất cho mọi ứng dụng. Hãy chọn dựa trên tính chất dữ liệu và điều kiện mạng/thời gian thao tác.

## 12. Event UI một lần: snackbar, điều hướng và dialog

**State bền vững** và **hiệu ứng chỉ nên xảy ra một lần** dễ bị nhầm:

- **State:** form đang lỗi, nút đang disabled, bản nháp local đã lưu.
- **Effect/UI action:** hiển thị một snackbar, điều hướng đến trang chi tiết, mở chia sẻ ảnh.

Nếu tạo event **NavigateToList** rồi lưu như một giá trị UI state không có quy trình tiêu thụ, lần recomposition hoặc tái tạo màn hình có thể làm điều hướng **nhiều lần**.

### 12.1. Ưu tiên state giải thích được UI

Ví dụ, sau khi lưu local thành công, trạng thái **savedRevision** cho phép hiển thị dòng **“Đã lưu trên thiết bị”**. Đó là **state**, không cần phát lại snackbar mỗi lần View được tạo.

Nếu sản phẩm cần chuyển màn hình khi người dùng bấm **“Hoàn tất”**, callback của thao tác có thể được giao cho **navigation owner** để gọi NavController. Trong nhiều luồng, thiết kế **kết quả thao tác ở state** và để UI chuyển khi có hành động rõ ràng sẽ an toàn hơn emit event điều hướng tự động trên mọi thay đổi dữ liệu.

### 12.2. Khi thật sự cần sự kiện one-off

Có thể có hợp đồng riêng giữa ViewModel và UI để phát một effect dạng một lần, ví dụ một **SharedFlow/Channel** được thu thập theo lifecycle. Nhưng cần giải quyết:

- Event có được giữ khi UI stopped không?
- Khi collector không tồn tại thì event bị mất hay replay?
- Nếu process chết, có cần phục hồi event không?
- Có nguy cơ xử lý lại sau rotation không?
- UI đang ở destination nào và có còn quyền điều hướng không?

**Không coi SharedFlow/Channel là giải pháp mặc định cho mọi notification của UI.** Trước tiên xác định thông tin là **state** hay **action**. Với kết quả quan trọng, biểu diễn bằng state bền vững thường an toàn hơn.

## 13. Recomposition: không phải event mới và không được tạo side effect

Compose có thể gọi lại hàm composable để tính UI khi state thay đổi. Đây gọi là **recomposition**.

**Sai:**

~~~kotlin
@Composable
fun DraftScreenBad(state: DraftUiState) {
    if (state.deviceCode.isNotBlank()) {
        sendDraftToServer(state.deviceCode) // Side effect trong render!
    }

    Text(state.deviceCode)
}
~~~

Recomposition có thể xảy ra nhiều lần, nên API bị gọi lặp mà không do người dùng yêu cầu. Hàm **sendDraftToServer** chỉ là tên minh họa; không nên xuất hiện trực tiếp trong phần render.

**Đúng về nguyên tắc:**

~~~kotlin
@Composable
fun DraftScreenGood(
    state: DraftUiState,
    onSaveRequested: () -> Unit
) {
    Column {
        Text(state.deviceCode)
        Button(onClick = onSaveRequested) {
            Text("Lưu")
        }
    }
}
~~~

**Side effect** cần được kích hoạt bởi event handler hoặc effect API có lifecycle/keys rõ ràng, chứ không được chạy tự do khi framework render UI.

### Những API effect nên hiểu

| API Compose | Mục đích | Cảnh báo |
|---|---|---|
| **LaunchedEffect(keys)** | Chạy coroutine gắn với composition và key | Khi key đổi, effect có thể hủy rồi chạy lại |
| **DisposableEffect(keys)** | Đăng ký/hủy listener theo vòng đời composition | Luôn cung cấp onDispose thích hợp |
| **SideEffect** | Xuất state Compose ra đối tượng bên ngoài sau một composition thành công | Không dùng để ghi database/mạng tùy tiện |
| **rememberUpdatedState** | Lấy callback/giá trị mới nhất bên trong effect có vòng đời không cần restart | Không giải quyết mọi race/cancel |
| **derivedStateOf** | Tạo state dẫn xuất khi hữu ích để giảm tính toán/thay đổi quan sát | Không dùng để bọc mọi biểu thức đơn giản |
| **snapshotFlow** | Chuyển việc đọc Compose snapshot state thành Flow | Cân nhắc debounce/collect và tránh viết vòng lặp phản hồi |

### Ví dụ DisposableEffect

~~~kotlin
@Composable
fun ConnectivityListener(
    register: ((Boolean) -> Unit) -> Unit,
    unregister: () -> Unit,
    onConnectivityChanged: (Boolean) -> Unit
) {
    val latestCallback by rememberUpdatedState(
        onConnectivityChanged
    )

    DisposableEffect(register, unregister) {
        register { isConnected ->
            latestCallback(isConnected)
        }

        onDispose {
            unregister()
        }
    }
}
~~~

Đây là mô hình **API minh họa**, giả định **register/unregister** thực sự là một cặp quản lý cùng listener. Trong mã sản phẩm, callback object cần được giữ để unregister đúng instance, và source kết nối nên đi qua repository/service lifecycle phù hợp. Không triển khai listener mạng thật bằng cách bỏ qua hợp đồng callback của Android.

**Nguyên tắc:** effect có vòng đời riêng, không phải nơi thay thế kiến trúc repository.

## 14. State dẫn xuất và giá trị có thể tính lại

Không phải giá trị nào trên UI cũng cần được lưu như một biến mutable.

Ví dụ:

~~~kotlin
val canSave = deviceCode.isNotBlank() && !isSaving
val title = if (isOffline) "Chế độ ngoại tuyến" else "Đang kết nối"
~~~

Nếu **canSave** có thể tính từ **deviceCode/isSaving**, giữ thêm một **MutableStateFlow<Boolean>** độc lập dễ tạo trạng thái mâu thuẫn:

~~~text
deviceCode = ""
isSaving = false
canSave = true      <- sai nhưng vẫn có thể xảy ra nếu cập nhật thiếu
~~~

Thay vì lưu **canSave** riêng, tính nó từ nguồn state khi cần; ví dụ **DraftUiState.canSave** là thuộc tính dẫn xuất.

### derivedStateOf dùng khi nào?

Khi một giá trị dẫn xuất cần tối ưu tần suất cập nhật hoặc tính toán có điều kiện trong Compose, **derivedStateOf** có thể hữu ích:

~~~kotlin
@Composable
fun ScrollHint(listState: LazyListState) {
    val showTopButton by remember {
        derivedStateOf {
            listState.firstVisibleItemIndex > 0
        }
    }

    if (showTopButton) {
        Text("Đã cuộn qua phần đầu")
    }
}
~~~

Ví dụ giả định listState được cung cấp ổn định từ component đang sở hữu list. **derivedStateOf** không tự bảo đảm một composable nhanh hơn; dùng đúng khi dữ liệu đầu vào thay đổi thường xuyên hơn tần suất phần UI cần cập nhật.

## 15. State, list và danh tính item

Một danh sách phiếu có thể thêm/xóa/sắp xếp khi đồng bộ. Nếu UI dùng index làm danh tính, state của dòng có thể bị gắn sai khi danh sách đổi thứ tự.

Trong LazyColumn:

~~~kotlin
LazyColumn {
    items(
        items = tickets,
        key = { ticket -> ticket.id }
    ) { ticket ->
        TicketRow(
            title = ticket.title,
            onOpen = { onOpenTicket(ticket.id) }
        )
    }
}
~~~

**Giả định:** **tickets** có ID ổn định, **TicketRow** và **onOpenTicket** là API được project cung cấp; cần import items của LazyListScope đúng phiên bản Compose.

Điểm học:

- State của danh sách **nên đến từ owner**, không giữ các bản sao mutable khác nhau giữa từng hàng và màn hình.
- **Key ổn định** giúp Compose xác định danh tính item khi sắp xếp/chèn/xóa.
- Callback phát **ticket.id**, không phát index có thể thay đổi.
- Khi người dùng xóa item, handler/repository quyết định cập nhật dữ liệu; component con không tự xóa khỏi danh sách nguồn.

### Không dùng MutableList thường mà kỳ vọng Compose tự nhận thay đổi

Nếu chỉ giữ **mutableListOf** rồi sửa trong đó mà không cập nhật đối tượng state được Compose quan sát, UI có thể không render lại như mong đợi. Chọn:

- Danh sách bất biến trong **StateFlow** và phát instance mới.
- Hoặc snapshot state collection phù hợp ở UI layer.
- Nguồn dữ liệu database + Flow với mapping rõ ràng.

Mọi lựa chọn vẫn cần xác định owner và tính nhất quán.

## 16. SwiftUI: @State và @Binding theo cùng một nguyên lý

State hoisting không chỉ dành cho Kotlin. Trong SwiftUI, view cha thường dùng **@State** sở hữu dữ liệu và view con dùng **@Binding** khi cần đề nghị cập nhật dữ liệu đó.

### Ví dụ component nhận Binding

~~~swift
import SwiftUI

struct DeviceCodeField: View {
    @Binding var value: String

    var body: some View {
        TextField("Mã thiết bị", text: $value)
            .textInputAutocapitalization(.characters)
    }
}

struct DraftEditorView: View {
    @State private var deviceCode = ""

    var body: some View {
        VStack(spacing: 16) {
            DeviceCodeField(value: $deviceCode)

            Text("Đang nhập: \(deviceCode)")
        }
        .padding()
    }
}
~~~

**Ý nghĩa:**

- **@State** trong DraftEditorView là owner của chuỗi mã.
- **@Binding** trong DeviceCodeField trỏ đến nguồn state đã được owner cung cấp.
- View con không tạo một bản sao @State khác cho mã.
- Khi TextField thay đổi giá trị qua Binding, view cha và các nơi đọc giá trị được cập nhật theo hệ thống quan sát state của SwiftUI.

**@Binding hai chiều ở API không đồng nghĩa hai nguồn sự thật.** Binding là một kết nối đọc/ghi với **state được sở hữu ở nơi khác**.

### 16.1. Callback rõ nghĩa cho hành động nghiệp vụ

Ở SwiftUI, không nhất thiết mọi event phải dùng Binding:

~~~swift
import SwiftUI

struct SaveDraftButton: View {
    let isSaving: Bool
    let onSaveRequested: () -> Void

    var body: some View {
        Button("Lưu trên thiết bị") {
            onSaveRequested()
        }
        .disabled(isSaving)
    }
}
~~~

**Binding** thích hợp cho control giá trị nhập/toggle. **Callback** thích hợp cho hành động như lưu, xóa, chụp ảnh, điều hướng hoặc thử lại. Không truyền thẳng repository vào một nút thuần UI để nó tự quyết định nghiệp vụ.

## 17. SwiftUI: Observable model và giới hạn của Binding

Với các phiên bản SwiftUI/Observation hiện đại (thường iOS 17+), một model dùng **@Observable** có thể cung cấp state cho nhiều view. Ở đây minh họa pattern giữ state model ở parent, rồi gửi event vào method của model.

~~~swift
import SwiftUI
import Observation

@MainActor
@Observable
final class DraftEditorModel {
    private(set) var deviceCode = ""
    private(set) var note = ""
    private(set) var message = "Có thay đổi chưa lưu"

    func codeChanged(_ value: String) {
        deviceCode = value
        message = "Có thay đổi chưa lưu"
    }

    func noteChanged(_ value: String) {
        note = value
        message = "Có thay đổi chưa lưu"
    }
}

struct DraftEditorRoute: View {
    @State private var model = DraftEditorModel()

    var body: some View {
        VStack {
            TextField(
                "Mã thiết bị",
                text: Binding(
                    get: { model.deviceCode },
                    set: { model.codeChanged($0) }
                )
            )

            TextField(
                "Ghi chú",
                text: Binding(
                    get: { model.note },
                    set: { model.noteChanged($0) }
                )
            )

            Text(model.message)
        }
        .padding()
    }
}
~~~

**Giải thích:** ví dụ dùng **@Observable** để model phát thay đổi được SwiftUI quan sát; **@State** ở Route giữ tham chiếu model như owner; **Binding(get:set:)** chuyển sự thay đổi của TextField thành method có tên để model áp dụng policy.

**Giới hạn:** model mới xử lý UI state, chưa làm I/O hoặc lưu phiếu. Khi thêm lưu bất đồng bộ, cần repository/service, xử lý concurrency trên actor phù hợp và biểu diễn saving/error/saved như state.

### Khi nào dùng @Bindable?

Trong ứng dụng dùng **@Observable**, **@Bindable** có thể tạo bindings đến các thuộc tính mutable của model trong một view cần kết nối UI form. Cần cân nhắc:

- Với **giá trị UI đơn giản**, Binding trực tiếp có thể hợp lý.
- Với **business validation**, audit hoặc normalization cần chạy qua method, tạo binding với **get/set** hoặc callback riêng giúp quy tắc rõ ràng.
- Với model cũ dùng **ObservableObject/@Published**, những wrapper như **@StateObject/@ObservedObject** vẫn có phạm vi áp dụng; không trộn các cơ chế mà không hiểu lifecycle/ownership.

**Một binding không tự tạo transaction database.** Thay đổi TextField chỉ cập nhật model UI cho tới khi lớp lưu trữ xác nhận ghi.

## 18. So sánh Compose và SwiftUI

| Khái niệm | Jetpack Compose (Android) | SwiftUI (iOS) |
|---|---|---|
| State cục bộ view | remember/mutableStateOf | @State |
| State cục bộ có hỗ trợ khôi phục UI | rememberSaveable | @SceneStorage hoặc cơ chế phù hợp tùy loại state |
| Đưa value xuống component | value parameter | value property |
| Gửi event lên | onValueChange/onAction lambda | @Binding hoặc closure callback |
| Owner ở mức màn hình | ViewModel/plain state holder | @Observable model/ObservableObject hoặc container |
| Dữ liệu quan sát bất đồng bộ | StateFlow + collectAsStateWithLifecycle | Observation/ObservableObject và async model thích hợp |
| Render UI | Composable functions | View body |
| Side effect gắn view lifecycle | LaunchedEffect/DisposableEffect | .task/.onChange và API thích hợp |
| Dữ liệu bền vững | Room/DataStore/file storage | SwiftData/Core Data/UserDefaults/file storage |
| Background sync | WorkManager/Android background APIs | BGTaskScheduler/background URLSession theo trường hợp |

Đây là bảng **đối chiếu tư duy**, không phải khẳng định các API tương đương từng chi tiết về lifecycle, saved state hoặc background policy. Android và iOS có cơ chế hệ điều hành khác nhau; một kiến trúc UDF có thể dùng chung nguyên lý nhưng vẫn phải có kiểm thử riêng.

## 19. Lifecycle và state hoisting: giữ state ở nơi có tuổi thọ phù hợp

Nếu state nằm trong component con và component đó rời cây UI, state có thể biến mất. Hoisting giúp đưa state đến owner có vòng đời **ít ngắn hơn** khi cần, nhưng không biến ViewModel thành database.

| State | Giữ ở đâu? | Khi nào có thể mất? |
|---|---|---|
| Tooltip đang mở | State local của component | Khi component rời composition |
| Ô nhập chưa cần lưu lâu | rememberSaveable hoặc owner của form | Không bảo đảm sau mọi kiểu finish/force-stop |
| Form đang có validation nghiệp vụ | Screen ViewModel/UI state | ViewModel bị hủy theo scope hoặc process |
| ID phiếu đang mở | Navigation arguments/SavedStateHandle khi phù hợp | Phải có đường khôi phục từ link/route |
| Bản nháp đã được người dùng lưu | Repository/database | Theo quy tắc xóa dữ liệu/backup, không phụ thuộc UI instance |
| Tệp ảnh chưa đồng bộ | File storage bền vững và metadata | Phụ thuộc quyền URI, dung lượng và chính sách lưu |
| Hàng đợi operation sync | Database + background scheduling | Không gắn với một composable đang hiển thị |

### 19.1. ViewModel và process death

ViewModel giúp giữ state qua những thay đổi cấu hình được framework hỗ trợ, nhưng **không sống qua process death**. SavedStateHandle hoặc rememberSaveable có thể hỗ trợ **state UI nhỏ** trong một số trường hợp tái tạo của hệ thống, không bảo đảm cho dữ liệu nghiệp vụ đã cam kết.

Khi quay lại một màn hình sau process death:

1. Khôi phục định danh/route hợp lệ.
2. Lấy bản ghi từ repository local.
3. Map dữ liệu thành **DraftUiState**.
4. Nếu cần, bắt đầu đồng bộ theo chính sách; không cập nhật “đã đồng bộ” trước xác nhận server.

### 19.2. SwiftUI view recreation

**@State** có lifecycle gắn với identity của view trong hệ thống SwiftUI. Nếu identity hoặc cấu trúc view thay đổi, state có thể được tạo mới. **@SceneStorage** và cơ chế scene restoration có phạm vi riêng; không thay cho file/database.

Không lập luận “đã hoist lên cha, vậy an toàn qua gỡ app”: owner trong cây UI vẫn là state trong RAM/lifecycle của UI, trừ khi nó được ghi bền vững.

## 20. Event validation và trải nghiệm nhập tiếng Việt

Một ô nhập mã thiết bị khác một ô ghi chú tiếng Việt:

- **Mã thiết bị** có thể quy định chữ cái/số/dấu gạch ngang.
- **Ghi chú** cho phép Unicode, dấu tiếng Việt, khoảng trắng, xuống dòng, emoji nếu sản phẩm hỗ trợ.

Nếu owner ép **trim()** hoặc **uppercase()** mỗi lần onValueChange, người dùng có thể gặp lỗi con trỏ, chọn văn bản, bàn phím hoặc IME composition.

### Thiết kế tốt hơn

1. Giữ **rawInput** phản ánh những gì người dùng đang gõ.
2. Tính **validation message** theo quy tắc và thời điểm phù hợp.
3. Chuẩn hóa giá trị nghiệp vụ khi submit hoặc khi người dùng rời trường, nếu yêu cầu.
4. Hiển thị lỗi gần trường nhập, không chỉ trong snackbar biến mất.
5. Không thay text bằng kết quả từ server cũ trong lúc người dùng đang sửa.

Trong Compose, với các trường nhập phức tạp, cân nhắc API TextField state hiện đại và quy tắc biến đổi đầu vào/hiển thị phù hợp với phiên bản thư viện được dự án sử dụng. Đừng áp dụng một callback value string đơn giản như thể nó xử lý hoàn hảo mọi tình huống selection/IME.

### Xử lý validation như state dẫn xuất

~~~kotlin
fun validateDeviceCode(raw: String): String? {
    val value = raw.trim()
    return when {
        value.isEmpty() -> "Cần nhập mã thiết bị"
        value.length > 40 -> "Mã thiết bị quá dài"
        else -> null
    }
}
~~~

Đây chỉ là quy tắc minh họa. Không bịa quy định mã thiết bị của sản phẩm từ độ dài 40; bài thực tế cần đối chiếu domain requirements.

## 21. Ranh giới quyền và dữ liệu an toàn

UI hoisting không tự bảo đảm quyền truy cập, tính toàn vẹn dữ liệu hoặc bảo mật.

### 21.1. Không để component quyết định quyền nghiệp vụ

Một nút **Xóa phiếu** có thể bị disable trên UI theo state **canDelete**, nhưng backend và repository vẫn phải kiểm tra quyền. Người dùng không nên có thể bỏ qua kiểm tra chỉ bằng cách kích hoạt event từ một đường khác.

### 21.2. Không truyền secret qua mọi UI component

Credential/token cần nằm ở tầng authentication/storage phù hợp. Component hiển thị nút Lưu chỉ cần callback **onSaveRequested**, không cần token hoặc private key.

### 21.3. Kết nối dữ liệu ngoại tuyến

Khi backend offline:

- Event **SaveRequested** lưu một bản nháp local.
- State hiển thị **Đã lưu trên thiết bị — chờ đồng bộ** nếu commit thành công.
- Một operation queue bền vững ghi công việc cần gửi sau.
- Background worker chạy khi hệ điều hành cho phép.
- Chỉ khi backend xác nhận mới chuyển state nghiệp vụ thành **Đã đồng bộ**.

UI state phải biểu đạt chính xác dữ liệu được repository ghi nhận, không suy từ việc button đã được nhấn.

## 22. Tổ chức UI state ở app nhiều màn hình

Không phải màn hình nào cũng cần truy cập cùng một ViewModel.

### Quyền sở hữu theo luồng

| Scope | Ví dụ | Gợi ý |
|---|---|---|
| Component | Hộp gợi ý của một field | remember / @State |
| Một form | Các field và lỗi validation | Owner form |
| Một destination/screen | Form + thao tác lưu + trạng thái loading/error | ViewModel của destination |
| Navigation graph/feature | Wizard nhiều bước cùng bản nháp | Owner graph/feature với scope rõ |
| App/session | Tài khoản đang đăng nhập, trạng thái kết nối tổng hợp | Repository/session manager |
| Durable storage | Phiếu, ảnh, hàng đợi đồng bộ | Database/file |
| OS-level | Quyền truy cập, trạng thái foreground/background | Platform APIs |

### Tránh ViewModel toàn cục “biết mọi thứ”

Nếu một ViewModel toàn app sở hữu cả danh sách, form, đăng nhập, ảnh và camera, state dễ khó kiểm soát:

- Không rõ màn hình nào được quyền sửa phần nào.
- Rủi ro ghi đè khi nhiều screen cùng mở.
- Khó test, khó tái sử dụng.
- Có thể rò rỉ state của người dùng đã đăng xuất.
- Tốn tài nguyên khi UI rời màn hình nhưng owner vẫn sống.

Thay vào đó, chia theo trách nhiệm và cho các ViewModel dùng chung **repository**, không nhất thiết chia sẻ tất cả biến UI.

## 23. Hiệu năng: nhận biết recomposition không cần thiết

State hoisting làm dữ liệu tập trung hơn, nhưng có thể truyền state rộng qua nhiều lớp. Không nên vội dùng “một state object khổng lồ” hoặc “nhiều Flow cho mọi ký tự” mà chưa xác định vấn đề.

### 23.1. Dấu hiệu cần đo

- Khi gõ một ký tự, quá nhiều composable phức tạp cùng cập nhật.
- Danh sách dài giật dù chỉ một ô nhỏ thay đổi.
- Callback được tạo lại liên tục gây restart effect do key không ổn định.
- Component con nhận toàn bộ object UI state dù chỉ dùng một String.
- Có tác vụ I/O bị kích hoạt lại do recomposition.

### 23.2. Các cách cải thiện

1. Truyền **phần state nhỏ cần thiết** vào component con.
2. Giữ state UI cục bộ nếu không cần hoist.
3. Sử dụng cấu trúc immutable, key item ổn định và API collection phù hợp.
4. Chọn state holder ở mức phù hợp; business state ở ViewModel, UI logic nhẹ có thể giữ trong composition.
5. Dùng **derivedStateOf** khi có lợi ích rõ và các phương án đọc state phù hợp.
6. Đo bằng **Layout Inspector, Compose tooling, trace/profiler** theo phiên bản công cụ; không tối ưu dựa trên suy đoán.
7. Tránh đánh đổi tính đúng đắn của dữ liệu chỉ để giảm một số recomposition nhỏ.

### Property drilling có luôn xấu?

**Property drilling** là truyền value/callback qua nhiều component trung gian. Nó có thể làm chữ ký hàm dài, nhưng cũng làm rõ dependencies của component. Đừng tự động giấu tất cả state và event trong một đối tượng mơ hồ khiến trách nhiệm không còn rõ. Chỉ tạo grouping khi các tham số có quan hệ logic và có lợi ích thực.

## 24. Kiểm thử component mà không cần database thật

Một component stateless nhận **value + callback** dễ test vì nó có thể được render với giá trị giả và quan sát event.

### 24.1. Kiểm thử hàm validation thuần

~~~kotlin
@Test
fun emptyDeviceCodeHasError() {
    assertEquals(
        "Cần nhập mã thiết bị",
        validateDeviceCode("   ")
    )
}
~~~

Đoạn này cần môi trường unit test và import assertion/Test phù hợp. Nó không phụ thuộc emulator, ViewModel hoặc network.

### 24.2. Kiểm thử callback của component Compose

Ví dụ khái niệm với **Compose UI Test**:

~~~kotlin
@Test
fun inputChangeReachesParent() {
    var latestValue = ""

    composeTestRule.setContent {
        var code by remember { mutableStateOf("") }

        DeviceCodeField(
            value = code,
            onValueChange = {
                code = it
                latestValue = it
            }
        )
    }

    composeTestRule
        .onNodeWithText("Mã thiết bị")
        .performTextInput("EQ-042")

    composeTestRule.runOnIdle {
        assertEquals("EQ-042", latestValue)
    }
}
~~~

**Điều kiện:** test class đã cấu hình **composeTestRule** với Compose UI Testing, import **@Test**, assertions, **remember/mutableStateOf**, **performTextInput** và các API tương ứng. Với semantics tùy version, cách tìm node TextField có thể phải dùng testTag hoặc selector phù hợp. Đây là minh họa cấu trúc, không phải toàn bộ project unit/instrumentation test.

Tại sao ở test **owner vẫn giữ state**? Nếu ta truyền cố định **value = ""** mà không cập nhật nó khi onValueChange, TextField sẽ liên tục nhận giá trị rỗng từ caller và test gõ nhiều ký tự không mô phỏng đúng một control được điều khiển.

### 24.3. Kiểm thử ViewModel bằng fake repository

Một fake cho phép:

- Ghi nhận số lần gọi **saveLocal**.
- Cho kết quả thành công.
- Ném lỗi có kiểm soát.
- Tạm dừng lời gọi để mô phỏng người dùng sửa trong lúc saving.
- Kiểm tra lần bấm Lưu trùng khi đang lưu không tạo nhiều lệnh.
- Xác nhận **savedRevision** chỉ là snapshot đã ghi.

Các test coroutine cần **TestDispatcher/runTest** và quy trình kiểm soát **Dispatchers.Main** phù hợp. Không phụ thuộc vào sleep hoặc delay thời gian thực để đoán khi nào repository kết thúc.

### Ma trận test state/event

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| ST-01 | DeviceCodeField được cấp value “EQ-042” | TextField hiển thị chính xác value đó |
| ST-02 | Người dùng nhập ký tự | Callback phát giá trị đề nghị |
| ST-03 | Hai component cùng đọc code từ owner | Nội dung luôn nhất quán |
| ST-04 | Người dùng nhập mã rỗng rồi Lưu | Error state, không gọi repository |
| ST-05 | Nhấn Lưu hai lần khi request còn chạy | Không tạo hai thao tác ghi không mong muốn |
| ST-06 | Repository lưu thành công revision 5 | savedRevision = 5; hiển thị đã lưu nếu revision hiện tại = 5 |
| ST-07 | User sửa tiếp sang revision 6 trước khi save(5) hoàn tất | Không đánh dấu revision 6 đã lưu |
| ST-08 | Repository trả lỗi | Có state lỗi và cách thử lại |
| ST-09 | Rời màn hình/rotate | UI state nhỏ được khôi phục theo cơ chế hỗ trợ; dữ liệu bền vững không mất |
| ST-10 | Process death sau khi lưu local | App khôi phục bản nháp từ repository, không dựa vào ViewModel cũ |
| ST-11 | Offline | Lưu local có thể hoàn tất; trạng thái server vẫn pending |
| ST-12 | Bấm Save gây recomposition | Không sinh thêm request chỉ vì UI render lại |
| ST-13 | Snackbar/dialog được hiện một lần | Không lặp do event replay không kiểm soát |
| ST-14 | Danh sách bị sắp xếp lại | Row state gắn với ID, không gắn nhầm index |
| ST-15 | SwiftUI child dùng @Binding | Thay đổi cập nhật state owner; không tạo bản sao độc lập |

## 25. Debug: theo dõi một event từ chỗ phát đến nơi cập nhật state

Khi gặp lỗi **“ô nhập hiện đúng nhưng lưu sai”**, điều tra theo thứ tự:

1. **Component con:** callback có được gọi đúng value không?
2. **Owner:** có nhận event không; có áp dụng normalization/validation không?
3. **State holder:** state mới có được phát không?
4. **Repository:** save sử dụng snapshot của revision nào?
5. **Storage:** ghi thành công hay trả lỗi?
6. **UI:** trạng thái saved/error có phản ánh kết quả đúng không?
7. **Navigation/lifecycle:** screen có bị tạo lại, source of truth có bị reset không?
8. **Concurrency:** có request cũ đến sau ghi đè state mới không?

Có thể log **tên event, revision, ID bản ghi đã ẩn danh, trạng thái save** trong môi trường debug phù hợp. Tránh log toàn bộ nội dung phiếu, số điện thoại, token hoặc ảnh người dùng.

### Ví dụ log an toàn theo revision

~~~text
DraftAction.CodeChanged revision=5
DraftAction.SaveRequested snapshotRevision=5
DraftAction.NoteChanged revision=6
DraftRepository.saveLocal completed snapshotRevision=5
UI currentRevision=6 savedRevision=5 => UNSAVED_CHANGES
~~~

Nội dung là **dữ liệu minh họa**, không phải log của một app đã thực sự chạy.

### Không debug bằng cách bật collector trùng

Nếu mỗi lần vào lại màn hình bạn đăng ký thêm một Flow collector hoặc callback mà không hủy, có thể thấy:

- Event gửi hai lần.
- State cập nhật nhiều lần.
- Navigation bị gọi lặp.
- Dùng mạng/pin tăng.

Chọn **collectAsStateWithLifecycle** trong Compose, scope đúng, và xử lý lifecycle/effect có kiểm soát.

## 26. Bài tập thực hành: hai form, một nguồn dữ liệu

**Tình huống giả định:** Ứng dụng bảo trì trên Android có màn hình **Sửa phiếu #42** gồm hai ô nhập **mã thiết bị** và **ghi chú**, một component **Tóm tắt**, nút **Lưu trên thiết bị** và nhãn **Trạng thái đồng bộ**. Phiếu có thể được lưu khi offline, backend có thể nhận sau.

Mã nguồn ban đầu có thiết kế sau:

~~~kotlin
@Composable
fun BadForm() {
    var code by remember { mutableStateOf("") }

    DeviceCodeField(
        value = code,
        onValueChange = { code = it }
    )

    // SummaryWidget tự giữ state "deviceCode" khác.
    // SaveButton tự gọi repository với một biến riêng.
    // Ba nơi có thể hiểu "mã thiết bị" khác nhau.
}
~~~

### Yêu cầu

1. Giải thích vì sao ba bản state độc lập có thể tạo lỗi, kể cả khi TextField hoạt động bình thường.
2. Vẽ sơ đồ owner, state đi xuống và event đi lên cho **DeviceCodeField**, **SummaryWidget** và **SaveButton**.
3. Đề xuất component nào nên stateless và phần state nào có thể local. Nêu lý do cho từng quyết định.
4. Viết chữ ký Kotlin cho **DeviceCodeField**, **SummaryWidget**, **SaveButton** với value/callback rõ nghĩa.
5. Thiết kế **DraftUiState** có các trường để phân biệt editing, saving, lỗi và local-saved; không gộp server-synced vào local-saved.
6. Xử lý chuỗi: revision 4 → user bấm Lưu → repository đang chờ → user sửa thành revision 5 → repository xác nhận revision 4. UI nên hiển thị gì và vì sao?
7. Nếu app chuyển background rồi process bị hủy, những phần state nào cần lưu bằng rememberSaveable/SavedStateHandle và những phần nào bắt buộc từ repository?
8. Chuyển luồng nhập mã sang **SwiftUI @State/@Binding** theo cùng nguyên tắc. Tại sao Binding không tạo thêm một owner dữ liệu?
9. Nêu nguy cơ khi gọi API trong thân composable, và cách thay bằng callback/effect phù hợp.
10. Viết ít nhất sáu test case, trong đó có **lưu trùng**, **save hoàn thành trễ**, **repo lỗi**, **offline** và **recomposition**.

### Hướng dẫn tự đối chiếu

<details>
<summary>Mở đáp án gợi ý sau khi tự làm</summary>

**1.** Nếu input, summary và SaveButton giữ các bản state riêng thì một event có thể cập nhật một nơi nhưng không cập nhật nơi khác. Cần một nguồn sự thật tại owner chung.

**2.** Screen/ViewModel sở hữu **DraftUiState**; truyền **deviceCode** xuống cả field và summary; field phát **CodeChanged**, SaveButton phát **SaveRequested**; ViewModel xác thực, gọi repository và phát state mới.

**3.** DeviceCodeField/SummaryWidget/SaveButton nên stateless đối với dữ liệu nghiệp vụ. Một tooltip của field hoặc animation của button có thể local vì không cần sibling hay business logic đọc.

**4.** Ví dụ:

~~~kotlin
@Composable
fun DeviceCodeField(
    value: String,
    onValueChange: (String) -> Unit
)

@Composable
fun SummaryWidget(deviceCode: String, note: String)

@Composable
fun SaveButton(
    enabled: Boolean,
    onSaveRequested: () -> Unit
)
~~~

Đây là **chữ ký minh họa**, không phải mã Kotlin chạy độc lập vì chưa có function body.

**5.** Một mô hình có **deviceCode, note, revision, savingRevision, savedRevision, errorMessage** là đủ mô tả lab; trạng thái đồng bộ server cần field/model khác nếu thực hiện.

**6.** Sau khi revision 4 lưu thành công, savedRevision = 4 còn revision hiện tại = 5, nên UI vẫn báo **có thay đổi chưa lưu**. Không được set isSaved=true chung cho cả form.

**7.** Saved state cho ID phiếu, vị trí scroll hoặc nội dung UI nhỏ nếu cần; phiếu được người dùng xác nhận lưu, ảnh và queue đồng bộ phải từ storage bền vững. ViewModel không sống qua mọi process death.

**8.** Parent **@State var code**, child **@Binding var value**; Binding chỉ truy cập nguồn state parent. Với hành động nghiệp vụ dùng callback.

**9.** Recomposition gọi lại render; I/O trong body có thể phát lệnh trùng. Chuyển side effect vào event handler/ViewModel hoặc effect API có key/lifecycle đúng.

**10.** Có thể dùng ST-02, ST-04, ST-05, ST-07, ST-08, ST-11, ST-12 ở bảng ma trận, cộng thêm test callback và test restore.

</details>

## 27. Checklist thiết kế component dùng state hoisting

- [ ] Mỗi dữ liệu quan trọng có **owner rõ ràng** và tránh bản sao mutable không đồng bộ.
- [ ] State đặt tại **lowest common ancestor** đủ dùng; logic nghiệp vụ ở owner phù hợp.
- [ ] Component con nhận **value/state tối thiểu cần hiển thị**.
- [ ] Component con phát **event/callback** thay vì tự gọi repository nếu là presentational UI.
- [ ] **onValueChange** mang giá trị đề nghị, owner quyết định có chấp nhận không.
- [ ] Validation không gây lỗi con trỏ/IME khi nhập tiếng Việt.
- [ ] UI state tách biệt trạng thái lưu local và trạng thái server xác nhận.
- [ ] Loading/error/disabled/empty được biểu diễn bằng state dẫn xuất hoặc một UI state nhất quán.
- [ ] Không ghi database hay gọi mạng trong thân composable hoặc SwiftUI body.
- [ ] Các event một lần không bị replay làm điều hướng hoặc snackbar lặp ngoài ý muốn.
- [ ] Có xử lý double click và kết quả async về trễ theo snapshot/revision.
- [ ] Có xử lý CancellationException và policy retry/hủy phù hợp.
- [ ] ViewModel được scope và tạo qua factory/DI đúng, không tạo lại theo recomposition.
- [ ] Compose dùng lifecycle-aware collection và effect API có owner/keys chính xác.
- [ ] Danh sách dùng ID ổn định, không lưu state nghiệp vụ dựa vào index.
- [ ] State UI nhỏ có chiến lược saved state; dữ liệu cần lâu dài ở repository/database.
- [ ] SwiftUI xác định rõ @State owner, @Binding consumer; dùng callback cho hành động nghiệp vụ.
- [ ] Có unit test cho state reducer/validation, UI test cho callback và fake repository test cho lưu.
- [ ] Đã kiểm tra trên emulator và thiết bị thật các luồng bàn phím, vòng đời, offline và quyền cần thiết.
- [ ] Không đưa credential hoặc dữ liệu riêng tư vào log/event debug không kiểm soát.

## 28. Tài liệu tham khảo và mở rộng

Những nguyên tắc này được áp dụng trên phiên bản SDK/thư viện thực tế của dự án; hãy đối chiếu các tài liệu chính thức khi chọn API:

- [Android Developers — Where to hoist state](https://developer.android.com/develop/ui/compose/state-hoisting): owner của state, common ancestor và state holder.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): remember, state hoisting và quản lý state.
- [Android Developers — Compose UI architecture](https://developer.android.com/develop/ui/compose/architecture): unidirectional data flow.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel, state và events từ UI.
- [Android Developers — Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects): LaunchedEffect, DisposableEffect, SideEffect và derivedStateOf.
- [Android Developers — Lifecycle-aware state collection](https://developer.android.com/reference/kotlin/androidx/lifecycle/compose/package-summary): thu thập state theo vòng đời.
- [Apple Developer — Managing user interface state](https://developer.apple.com/documentation/swiftui/managing-user-interface-state/): owner của state, Binding và view hierarchy.
- [Apple Developer — Binding](https://developer.apple.com/documentation/swiftui/binding): kết nối view với state được sở hữu bên ngoài.
- [Apple Developer — Managing model data in your app](https://developer.apple.com/documentation/swiftui/managing-model-data-in-your-app/): Observation và cập nhật model.
- [Apple Developer — Observable](https://developer.apple.com/documentation/observation/observable()): mô hình quan sát cho Swift hiện đại.

**Kết luận:** **State hoisting** đưa quyền sở hữu state đến nơi có thể duy trì một nguồn sự thật đúng phạm vi; **UDF** cho state đi xuống để render và event đi lên để được xử lý. Trong Jetpack Compose, điều này thường thấy qua **value/onValueChange**, **uiState/onAction** và **ViewModel + StateFlow**; trong SwiftUI, qua **@State/@Binding**, callbacks và observable model. Điểm quyết định không phải framework nào dùng cú pháp gì, mà là **component không tự tạo nguồn dữ liệu đối nghịch, side effect chỉ chạy đúng lúc và kết quả lưu/đồng bộ luôn phản ánh giao dịch đã thực sự hoàn thành**.
