# Phân biệt đổi cấu hình, hệ thống hủy tiến trình và người dùng buộc dừng

Trong ứng dụng Android, một màn hình có thể biến mất rồi xuất hiện lại vì **thiết bị xoay**, vì **hệ thống thu hồi tiến trình đang chạy nền**, hoặc vì **người dùng chọn Buộc dừng (Force stop)**. Cả ba tình huống có thể khiến Activity được tạo lại, nhưng khác nhau về nguyên nhân, trạng thái tiến trình, cơ chế khôi phục và khả năng chạy công việc nền.

Phân biệt đúng các tình huống này giúp bạn thiết kế ứng dụng bằng **Kotlin và Jetpack Compose** để không làm mất dữ liệu quan trọng. Với một ứng dụng ghi chú dùng **ViewModel**, **Room** và **WorkManager**, câu hỏi cần trả lời không chỉ là “màn hình có được mở lại hay không”, mà còn là:

- Bản nháp chưa lưu có quay lại không?
- Danh sách ghi chú đã lưu còn nguyên không?
- Coroutine và trạng thái trong `ViewModel` có còn không?
- WorkManager có thể tiếp tục hoặc lên lịch lại công việc đồng bộ không?
- Có thể dựa vào `onDestroy()` hoặc `onSaveInstanceState()` để lưu dữ liệu trước khi tiến trình chết không?

Bài này thuộc chương **Vòng đời và phục hồi**, tập trung vào ba nguyên nhân thay đổi trạng thái trên và cách chọn cơ chế lưu, phục hồi, kiểm thử tương ứng.

## 1. Kết quả học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **tái tạo Activity do đổi cấu hình**, **process death do hệ thống** và **Force stop do người dùng**.
2. Dự đoán vòng đời Activity, tuổi thọ `ViewModel`, trạng thái Compose và dữ liệu lưu trên đĩa ở từng trường hợp.
3. Dùng `rememberSaveable`, `SavedStateHandle` và Room đúng mục đích, hiểu điều kiện mà saved state có thể được phục hồi.
4. Hiểu giới hạn của `WorkManager` sau khi tiến trình chết và sau Force stop.
5. Thử các tình huống bằng thao tác trên thiết bị, tùy chọn Developer options và ADB mà không nhầm lẫn kết quả.
6. Tránh những giả định nguy hiểm: mọi lần đóng app đều gọi `onDestroy()`, `ViewModel` sống mãi, hoặc Force stop tương đương xoay màn hình.

## 2. Phân biệt Activity, tiến trình và tác vụ

Trước khi phân tích ba trường hợp, cần tách các khái niệm:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Activity instance** | Một đối tượng `Activity` cụ thể được tạo qua `onCreate()` và có vòng đời riêng. |
| **Process (tiến trình)** | Tiến trình hệ điều hành chứa mã, heap và các đối tượng đang sống của ứng dụng. |
| **Task / back stack** | Ngữ cảnh điều hướng gồm các Activity; có thể được hệ thống giữ thông tin để tái tạo giao diện. |
| **ViewModel** | Giữ trạng thái và xử lý logic của một `ViewModelStoreOwner` như Activity hoặc một entry điều hướng. |
| **Saved instance state** | Trạng thái nhỏ do hệ thống lưu thông qua `Bundle`/`SavedStateRegistry` để hỗ trợ tái tạo trong những điều kiện phù hợp. |
| **Persistent storage** | Dữ liệu bền vững trên đĩa, chẳng hạn Room hoặc DataStore; không phụ thuộc tuổi thọ một Activity/process. |
| **WorkManager** | Lập lịch công việc có thể trì hoãn, có cơ chế lưu thông tin công việc và khôi phục theo điều kiện của hệ thống. |

Một Activity có thể bị **tạo lại trong cùng tiến trình**; ngược lại, một tiến trình có thể bị **hủy mà không gọi đầy đủ callback vòng đời Activity**. Khi một tiến trình mới khởi chạy, các đối tượng `ViewModel`, singleton và biến `companion object`/`object` trong bộ nhớ của tiến trình cũ không tồn tại nữa.

### Ba tình huống nhìn từ bên ngoài

```mermaid
flowchart TD
    A["Màn hình ghi chú đang mở"] --> B{"Điều gì xảy ra?"}
    B --> C["Đổi cấu hình<br/>ví dụ xoay thiết bị"]
    B --> D["Hệ thống hủy tiến trình<br/>khi ứng dụng ở nền"]
    B --> E["Người dùng Buộc dừng<br/>trong Settings"]
    C --> F["Activity cũ bị hủy<br/>Activity mới được tạo<br/>thường cùng process"]
    D --> G["Process cũ biến mất<br/>nếu task/state còn phù hợp,<br/>Android có thể khởi tạo lại"]
    E --> H["Process bị dừng và package<br/>ở trạng thái stopped<br/>cần mở lại rõ ràng"]
    F --> I["ViewModel có thể được giữ<br/>qua configuration change"]
    G --> J["ViewModel mới<br/>đọc saved state nếu có<br/>và nạp dữ liệu bền vững"]
    H --> K["Không dựa vào saved state;<br/>khởi tạo lại từ dữ liệu bền vững"]
```

Sơ đồ mô tả **trường hợp điển hình**. Kết quả cụ thể còn phụ thuộc phiên bản Android, vòng đời task, trạng thái trước khi sự kiện xảy ra và cách người dùng mở lại ứng dụng.

## 3. Tình huống A — Đổi cấu hình (configuration change)

Các thay đổi như **xoay màn hình**, đổi ngôn ngữ hoặc thay kích thước cửa sổ có thể khiến Android tái tạo Activity để nạp tài nguyên phù hợp cấu hình mới. Trong hành vi thông thường với Activity không tự nhận xử lý thay đổi đó qua `android:configChanges`:

1. Activity cũ đi qua các callback vòng đời phù hợp để dừng và hủy.
2. Android tạo **Activity mới** và gọi `onCreate()`.
3. Tiến trình ứng dụng **thường vẫn còn**, nên không cần tạo lại toàn bộ bộ nhớ tiến trình.
4. `ViewModel` gắn với Activity được giữ qua configuration change, miễn là scope `ViewModelStoreOwner` tương ứng được giữ.

Một chuỗi callback hay gặp là:

```text
Activity cũ: onPause → onStop → onDestroy
Activity mới: onCreate → onStart → onResume
```

Đây là **minh họa thứ tự điển hình**, không phải cam kết rằng mọi trường hợp đều có chính xác những dòng log này. Hệ thống có thể gọi `onSaveInstanceState()` trong quá trình lưu trạng thái phục vụ tái tạo.

### `ViewModel` sau khi xoay

Giả sử `NotesViewModel` có:

```kotlin
class NotesViewModel : ViewModel() {
    private val _selectedFilter = MutableStateFlow("all")
    val selectedFilter = _selectedFilter.asStateFlow()

    fun setFilter(value: String) {
        _selectedFilter.value = value
    }
}
```

Nếu Activity được tái tạo do đổi cấu hình và vẫn dùng cùng scope `viewModel()` phù hợp, `ViewModel` sẽ được giữ. Giá trị `selectedFilter` vì vậy tiếp tục là giá trị trước khi xoay.

Tuy nhiên, **không được xem `ViewModel` là kho lưu trữ bền vững**. Nếu tiến trình chết sau đó, một `ViewModel` hoàn toàn mới sẽ được tạo; `MutableStateFlow("all")` sẽ quay lại giá trị mặc định nếu bạn không có cơ chế phục hồi khác.

### Trạng thái Compose cần xét riêng

`remember` giữ giá trị trong quá trình recomposition của cùng composition, nhưng không tự đảm bảo giữ giá trị khi Activity bị tái tạo. Với trạng thái UI nhỏ cần giữ qua tái tạo, Compose cung cấp `rememberSaveable`:

```kotlin
@Composable
fun NoteSearchField() {
    var query by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = query,
        onValueChange = { query = it },
        label = { Text("Tìm ghi chú") }
    )
}
```

Ở đây `query` là trạng thái UI nhỏ (chuỗi tìm kiếm). `rememberSaveable` dùng cơ chế lưu/khôi phục trạng thái phù hợp với `SaveableStateRegistry`; ví dụ này dùng kiểu `String` có thể lưu trực tiếp. Các lớp phức tạp có thể cần `Saver` phù hợp.

Trong ví dụ, giả định đã có các import Compose:

```kotlin
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
```

**Điểm cần nhớ:** `rememberSaveable` phù hợp cho UI state nhỏ, không thay thế Room để lưu ghi chú thật. Dung lượng saved state dựa trên cơ chế `Bundle` có giới hạn; không lưu danh sách lớn, ảnh bitmap hoặc dữ liệu nhị phân lớn trong đó.

## 4. Tình huống B — Hệ thống hủy tiến trình (system process death)

Khi ứng dụng chạy nền và hệ thống cần giải phóng bộ nhớ, Android có thể hủy tiến trình của ứng dụng. Đây là hành vi quản lý tài nguyên; nó **không đồng nghĩa người dùng đã yêu cầu xóa dữ liệu hoặc Force stop**.

Cần phân biệt hai thời điểm:

- **Trước khi bị hủy:** Activity có thể đã vào trạng thái nền (`onStop()`), và hệ thống có thể đã lưu trạng thái để phục hồi task.
- **Lúc tiến trình bị hủy:** không được trông chờ `onDestroy()`, `ViewModel.onCleared()` hay một callback cuối cùng để ghi dữ liệu.

Nếu người dùng trở lại task và Android còn thông tin cần thiết, hệ thống có thể tạo tiến trình mới, Activity mới và khôi phục một phần saved state. **Khôi phục saved state không được đảm bảo trong mọi kiểu kết thúc tiến trình**: phụ thuộc hệ thống đã lưu state hay chưa và task còn được khôi phục hay không.

### Dữ liệu nào còn?

| Nơi giữ dữ liệu | Sau system process death |
| --- | --- |
| Biến trong Activity, `remember` | Mất cùng process/Activity cũ. |
| Biến và `StateFlow` trong `ViewModel` | Mất; một `ViewModel` mới được tạo khi Activity/owner mới xuất hiện. |
| `rememberSaveable` | Có thể được khôi phục nếu saved state đã được lưu và task được phục hồi thích hợp. |
| `SavedStateHandle` trong `ViewModel` mới | Có thể nhận lại những giá trị được lưu qua cơ chế saved state, với cùng các điều kiện phục hồi. |
| Ghi chú đã commit trong Room | Vẫn nằm trong database, trừ khi dữ liệu bị xóa hoặc phát sinh hỏng/lỗi lưu trữ. |
| Giá trị đã ghi bền vững bằng DataStore | Có thể đọc lại khi process mới khởi động. |
| Coroutine đang chạy trong `viewModelScope` | Chấm dứt cùng process; không tự tiếp tục tại dòng lệnh cũ. |
| Công việc đã được lên lịch hợp lệ bằng WorkManager | Có cơ chế lưu lịch và lên lịch lại theo điều kiện; không đồng nghĩa một phép tính đang chạy được nối tiếp nguyên trạng. |

Một ghi chú đã lưu qua giao dịch Room là **dữ liệu ứng dụng**, nên không cần dựa vào `onSaveInstanceState()` để tồn tại sau process death. Với bản nháp chưa lưu, bạn cần chọn chính sách: lưu một phần nhỏ vào saved state, hoặc tự động lưu vào database nếu bản nháp phải tồn tại ổn định qua nhiều lần mở ứng dụng.

### Vì sao không nên lưu dữ liệu quan trọng trong `onDestroy()`?

Mẫu dễ sai:

```kotlin
override fun onDestroy() {
    // Cố lưu toàn bộ ghi chú ở phút cuối
    saveAllDrafts()
    super.onDestroy()
}
```

Đoạn này không bảo đảm dữ liệu tồn tại khi Android kết thúc tiến trình đột ngột. `onDestroy()` **không phải callback đáng tin cậy cho việc lưu dữ liệu bền vững**; thực hiện một thao tác ghi bất đồng bộ ở đây càng không có bảo đảm sẽ hoàn tất.

Thay vào đó, hãy lưu dữ liệu tại **thời điểm nghiệp vụ thích hợp**: người dùng nhấn Lưu, thay đổi đủ quan trọng cần autosave, hoặc một luồng ghi nhất quán vào Room/DataStore. Khi dữ liệu cần có ngay sau sự cố, hãy chờ thao tác ghi bền vững hoàn thành trước khi xác nhận “Đã lưu”.

## 5. Tình huống C — Người dùng buộc dừng (Force stop)

**Force stop** là thao tác rõ ràng của người dùng (thường tại **Cài đặt → Ứng dụng → [Tên ứng dụng] → Buộc dừng**) hoặc thao tác mô phỏng bằng ADB:

```bash
adb shell am force-stop com.example.notes
```

Thay `com.example.notes` bằng **application ID** của bản ứng dụng được cài trên thiết bị.

Khi Force stop:

- Hệ thống dừng tiến trình và đưa gói ứng dụng vào trạng thái **stopped**.
- Các tác vụ, alarm và cơ chế kích hoạt nền chịu tác động theo quy định của hệ thống; **không dựa vào một callback dọn dẹp cuối cùng**.
- Ứng dụng thông thường **không được tự khởi chạy trở lại để làm công việc nền như trước**, cho đến khi trạng thái stopped được gỡ nhờ hành động khởi chạy rõ ràng thích hợp của người dùng.
- Khi ứng dụng được mở lại, nó phải tạo các đối tượng trong bộ nhớ như một lần khởi động mới và đọc dữ liệu bền vững.

**Không được mặc định saved instance state được phục hồi sau Force stop.** Đây không phải tình huống mà `rememberSaveable` hay `SavedStateHandle` có thể bảo đảm trả lại bản nháp. Nếu bắt buộc giữ bản nháp qua Force stop, hãy **ghi bản nháp vào lưu trữ bền vững**.

### WorkManager khi Force stop

`WorkManager` là lựa chọn phù hợp cho các công việc nền có thể trì hoãn như đồng bộ ghi chú sau khi có mạng. Nó lưu thông tin công việc để có thể phục hồi/lên lịch lại trong những tình huống hệ thống cho phép. Tuy nhiên:

- Sau **system process death**, WorkManager có thể tiếp tục hoặc lên lịch lại những công việc còn đủ điều kiện; công việc cũ không nhất thiết tiếp tục từ chính câu lệnh đang dở.
- Sau **Force stop**, không nên kỳ vọng WorkManager chạy công việc nền trong khi ứng dụng còn ở trạng thái stopped. Khi ứng dụng được người dùng mở lại, cơ chế khởi tạo/phát hiện Force stop của WorkManager có thể hỗ trợ khôi phục lịch cho những công việc còn đủ điều kiện.
- Việc đồng bộ thực tế còn phụ thuộc constraints, retry, giới hạn hệ điều hành, tình trạng mạng và chính sách ứng dụng. Không nên khẳng định một công việc chắc chắn sẽ chạy ngay khi mở app.

Nếu ghi chú đã được commit trong Room rồi nhưng chưa đồng bộ, UI có thể hiển thị **“Đã lưu trên thiết bị, đang chờ đồng bộ”**. Force stop không biến một lần lưu Room thành thất bại; nó làm ảnh hưởng khả năng chạy tác vụ nền trong thời gian ứng dụng bị dừng.

### Force stop khác vuốt ứng dụng khỏi Recent Apps

Đừng dùng thuật ngữ “người dùng đóng app” để gom tất cả thành một loại:

| Hành động | Có tương đương Force stop không? |
| --- | --- |
| Nhấn **Home** | Không; Activity chuyển nền, process có thể vẫn còn. |
| Nhấn **Back** để thoát màn hình | Không; Activity có thể kết thúc hoặc điều hướng theo logic app. |
| Vuốt task khỏi màn hình **Recent Apps** | Không mặc định tương đương Force stop theo cơ chế Android; kết quả phụ thuộc hệ thống và nhà sản xuất. |
| Android Studio **Stop** ứng dụng | Là hành động phục vụ phát triển, không nên dùng để kết luận toàn bộ hành vi Force stop của người dùng. |
| Chọn **Buộc dừng / Force stop** trong Settings | Có; hệ thống đưa package vào trạng thái stopped. |
| `adb shell am force-stop <applicationId>` | Mô phỏng trực tiếp Force stop của package chỉ định. |

Một số ROM/thiết bị có thêm chính sách tiết kiệm pin hoặc quản lý app riêng. Khi điều tra lỗi nền trên thiết bị thực, hãy ghi nhận **cách ứng dụng bị kết thúc** và phiên bản hệ điều hành thay vì suy đoán từ biểu hiện giao diện.

## 6. So sánh ba tình huống trên cùng ứng dụng ghi chú

Giả sử người dùng đã:

1. Lưu ghi chú **“Mua sữa”** thành công vào Room.
2. Mở màn hình chỉnh sửa và nhập bản nháp **“Gọi khách hàng”**, chưa nhấn Lưu.
3. Đặt bộ lọc danh sách là **“Chưa hoàn thành”** chỉ trong `ViewModel`.
4. Tạo công việc đồng bộ ghi chú bằng WorkManager, đang chờ kết nối mạng.

Kết quả có thể khác nhau:

| Điều quan sát | Đổi cấu hình | System process death | Force stop |
| --- | --- | --- | --- |
| Activity cũ | Thường bị hủy để tái tạo | Mất cùng process | Bị dừng cùng package |
| Tiến trình | Thường giữ nguyên | Bị hủy, khởi tạo mới khi app trở lại | Bị dừng; cần mở lại rõ ràng |
| `ViewModel` cũ | Thường được giữ trong scope phù hợp | Không còn | Không còn |
| Bản nháp chỉ ở `remember` | Mất khi composition/Activity tái tạo | Mất | Mất |
| Bản nháp ở `rememberSaveable` hoặc `SavedStateHandle` | Có thể được khôi phục nếu cơ chế saved state áp dụng | Có thể được khôi phục nếu task và saved state còn phù hợp | Không được bảo đảm |
| Bộ lọc chỉ ở `ViewModel` | Được giữ khi ViewModel được giữ | Về mặc định nếu không phục hồi | Về mặc định nếu không lưu bền vững |
| Ghi chú “Mua sữa” đã commit trong Room | Vẫn còn | Vẫn còn | Vẫn còn |
| WorkManager | Tiếp tục theo scheduler/constraints | Có thể được lên lịch lại | Không giả định chạy khi stopped; xem xét phục hồi sau mở lại |

**Đọc bảng theo điều kiện:** Những ô “có thể” nói đến việc hệ thống có thông tin và hoàn cảnh thích hợp để phục hồi. Nếu bạn thiết kế yêu cầu “bản nháp phải còn sau mọi lần mở lại”, chỉ saved state là chưa đủ.

## 7. Chọn nơi giữ trạng thái: `remember`, `rememberSaveable`, `SavedStateHandle` hay Room?

Không có một công cụ giải quyết mọi loại trạng thái. Hãy phân biệt **UI state tạm thời**, **trạng thái cần phục hồi** và **dữ liệu nghiệp vụ cần bền vững**.

| Dữ liệu | Nơi lưu đề xuất | Lý do |
| --- | --- | --- |
| Một hiệu ứng mở/đóng tạm thời của composable | `remember` nếu chỉ cần trong composition | Đơn giản, không yêu cầu phục hồi sau Activity recreation |
| Giá trị ô tìm kiếm, tab đang chọn | `rememberSaveable` nếu màn hình sở hữu trạng thái | UI state nhỏ, có thể lưu/khôi phục qua cơ chế saved state |
| ID ghi chú đang chỉnh sửa, bộ lọc mà ViewModel quản lý | `SavedStateHandle` | ViewModel tạo lại có thể nhận dữ liệu định danh nhỏ khi saved state được phục hồi |
| Danh sách ghi chú đã lưu | **Room** | Cần tồn tại sau khi process kết thúc hoặc người dùng mở lại app |
| Thiết lập ứng dụng như chế độ sắp xếp mặc định | **DataStore** | Cần tồn tại qua các phiên chạy |
| Danh sách công việc đồng bộ chờ thực hiện | **Room + WorkManager** khi phù hợp | Room giữ dữ liệu/outbox; WorkManager lên lịch thực hiện theo điều kiện |

Hãy lưu **khóa hoặc ID** của bản ghi trong saved state và đọc bản ghi tương ứng từ Room, thay vì đưa cả đối tượng lớn và toàn bộ danh sách vào `Bundle`.

### Ví dụ 1 — Trạng thái nhỏ ở Compose

```kotlin
@Composable
fun NotesFilter() {
    var selectedTab by rememberSaveable { mutableStateOf(0) }

    Row {
        Button(onClick = { selectedTab = 0 }) { Text("Tất cả") }
        Button(onClick = { selectedTab = 1 }) { Text("Chưa hoàn thành") }
    }

    Text(
        if (selectedTab == 0) "Đang xem tất cả ghi chú"
        else "Đang xem ghi chú chưa hoàn thành"
    )
}
```

`selectedTab` được lưu qua saveable state. Khi người dùng đổi cấu hình, `rememberSaveable` thường khôi phục lựa chọn này; sau process death chỉ khôi phục được nếu hệ thống có saved state phù hợp.

### Ví dụ 2 — `ViewModel` giữ bản nháp với `SavedStateHandle`

Đây là ví dụ đầy đủ cho **trạng thái màn hình chỉnh sửa nhỏ**, chưa triển khai lưu Room:

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.flow.StateFlow

class NoteEditorViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {
    companion object {
        private const val DRAFT_KEY = "note_draft"
    }

    val draft: StateFlow<String> =
        savedStateHandle.getStateFlow(DRAFT_KEY, "")

    fun onDraftChange(newText: String) {
        savedStateHandle[DRAFT_KEY] = newText
    }
}

@Composable
fun NoteEditorScreen(
    viewModel: NoteEditorViewModel = viewModel()
) {
    val draft by viewModel.draft.collectAsStateWithLifecycle()

    Column(modifier = Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = draft,
            onValueChange = viewModel::onDraftChange,
            label = { Text("Nội dung bản nháp") }
        )

        Text("Độ dài: ${draft.length} ký tự")
    }
}
```

Ví dụ giả định dự án đã cài đặt Jetpack Compose, Material 3, `lifecycle-viewmodel-compose` và `lifecycle-runtime-compose`. Cách `viewModel()` được cung cấp tự động qua factory mặc định có thể khởi tạo ViewModel nhận `SavedStateHandle` trong cấu hình AndroidX phù hợp. Khi dùng dependency injection/factory riêng, bạn phải cấu hình để `SavedStateHandle` được cấp đúng.

**Cơ chế phục hồi:**

1. Trong cùng `ViewModel`, `getStateFlow(DRAFT_KEY, "")` phát giá trị khi `savedStateHandle[DRAFT_KEY]` thay đổi.
2. Nếu Activity bị tái tạo do đổi cấu hình, ViewModel thường được giữ nên bản nháp vẫn còn.
3. Nếu tiến trình bị hệ thống hủy nhưng saved state của task đã được lưu và còn hợp lệ, ViewModel mới có thể khôi phục giá trị `DRAFT_KEY`.
4. Sau Force stop, **không dựa vào ví dụ này để bảo đảm bản nháp được phục hồi**; muốn cam kết giữ bản nháp, phải lưu bền vững.

`SavedStateHandle` phù hợp cho dữ liệu nhỏ, có thể đưa vào saved state; không dùng để giữ ảnh, blob hay cả bảng Room. Các thay đổi ngay trước lúc tiến trình chết có thể chưa được ghi vào snapshot saved state phù hợp, nên không thể xem đây là cơ chế autosave bền vững.

### Ví dụ 3 — Dữ liệu nghiệp vụ trong Room

Mẫu dùng Room cho ghi chú đã lưu:

```kotlin
@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val title: String,
    val body: String
)

@Dao
interface NoteDao {
    @Insert
    suspend fun insert(note: NoteEntity): Long

    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeAll(): Flow<List<NoteEntity>>
}
```

Các `import` cần thiết tùy tổ chức file:

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow
```

Repository có thể gọi `dao.insert()` từ một coroutine phù hợp. Khi giao dịch hoàn tất thành công, dữ liệu được lưu trong database riêng của ứng dụng; Activity hoặc process được tạo lại vẫn có thể đọc lại qua `observeAll()`. `Flow` nhận từ Room giúp UI cập nhật khi dữ liệu thay đổi, không yêu cầu sao chép toàn bộ danh sách vào `SavedStateHandle`.

Trong app offline-first, lưu cục bộ thành công và đồng bộ máy chủ thành công là **hai mốc khác nhau**; đừng chỉ dựa vào tình trạng WorkManager để kết luận ghi chú đã được lưu hay chưa.

## 8. Callback vòng đời không phải cơ chế đảm bảo khôi phục

Để quan sát thực tế, bạn có thể thêm log vào Activity:

```kotlin
class MainActivity : ComponentActivity() {

    private fun trace(event: String) {
        Log.d(
            "ActivityTrace",
            "$$event pid=${android.os.Process.myPid()} " +
                "instance=${System.identityHashCode(this)}"
        )
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        trace("onCreate savedState=${savedInstanceState != null}")

        setContent {
            MaterialTheme {
                NoteEditorScreen()
            }
        }
    }

    override fun onStart() {
        super.onStart()
        trace("onStart")
    }

    override fun onResume() {
        super.onResume()
        trace("onResume")
    }

    override fun onPause() {
        trace("onPause")
        super.onPause()
    }

    override fun onStop() {
        trace("onStop")
        super.onStop()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        trace("onSaveInstanceState")
        super.onSaveInstanceState(outState)
    }

    override fun onDestroy() {
        trace("onDestroy changingConfig=$isChangingConfigurations")
        super.onDestroy()
    }
}
```

Đây là đoạn Activity dùng để **theo dõi hành vi khi thực hành**, giả định import `android.os.Bundle`, `android.util.Log`, `androidx.activity.ComponentActivity`, `androidx.activity.compose.setContent` và các hàm Compose được sử dụng.

Các trường log có ý nghĩa:

- `pid`: mã tiến trình; khi process thực sự được tạo mới, PID thường khác lần trước.
- `instance`: định danh đối tượng Activity trong **một tiến trình**; chỉ dùng để so sánh trong cùng lượt chạy, không phải định danh bền vững.
- `savedInstanceState != null`: cho thấy Activity nhận được một `Bundle` phục hồi, nhưng không chứng minh mọi giá trị bạn muốn đã được lưu trong đó.
- `isChangingConfigurations`: có ích khi `onDestroy()` thực sự được gọi để nhận biết một trường hợp Activity bị hủy do đổi cấu hình.

**Giới hạn quan trọng:** Không có log `onDestroy()` **không có nghĩa** hệ thống đã làm sai vòng đời. Khi tiến trình bị hủy đột ngột, callback có thể không chạy. Và `onSaveInstanceState()` được gọi không bảo đảm bản nháp mới nhất đã được lưu bền vững.

### `ViewModel.onCleared()` có chạy khi tiến trình bị hủy không?

`ViewModel.onCleared()` được gọi khi `ViewModelStoreOwner` kết thúc vĩnh viễn và Store được xóa theo cách bình thường. Khi cấu hình thay đổi, ViewModel được giữ nên `onCleared()` thường **không chạy**. Khi toàn bộ process bị hệ điều hành kết thúc, **không được dựa vào `onCleared()`** để thực thi cleanup hoặc ghi dữ liệu.

Vì vậy, không đặt logic “lưu bản nháp duy nhất” ở `onCleared()`.

## 9. Kiểm thử ba tình huống trên thiết bị hoặc máy ảo

Mục tiêu thực hành là **đo hành vi thật** theo từng nguyên nhân. Trước khi thử, tạo một ứng dụng có:

- Màn hình Compose với một ô nhập bản nháp trong `SavedStateHandle` (mục 7).
- Một bản ghi Room đã được lưu thành công.
- Log `ActivityTrace` từ mục 8.
- Nếu có, một WorkManager task đồng bộ đang chờ mạng.

**Lưu ý:** Các lệnh ADB dưới đây cần Android SDK Platform-Tools, thiết bị/máy ảo đã kết nối và thay `com.example.notes` bằng application ID thật. Chúng là hướng dẫn cho người học tự chạy.

### 9.1. Thử đổi cấu hình

1. Mở app, nhập `"Đọc tài liệu Kotlin"` nhưng chưa lưu vào Room.
2. Ghi lại bộ lọc UI và log `pid`.
3. Xoay thiết bị (hoặc thay orientation từ máy ảo).
4. Kiểm tra Activity mới có được tạo không, `pid` còn như cũ không, bản nháp có còn không.
5. Mở lại log để xem `onDestroy changingConfig=true` nếu callback xảy ra theo con đường tái tạo thông thường.

**Kết quả mong đợi:** Khi Activity thật sự tái tạo vì đổi cấu hình, process thường còn, `ViewModel` có thể được giữ và bản nháp theo `SavedStateHandle` tiếp tục có giá trị. Nếu hệ thống xử lý đổi cấu hình mà **không tái tạo Activity** (ví dụ thay đổi cụ thể được Activity nhận xử lý), sẽ không có cùng chuỗi callback; hãy kiểm tra thực tế.

### 9.2. Thử system process death có kiểm soát

Một cách mô phỏng gần với hệ thống thu hồi process nền là đưa app ra nền rồi dùng `am kill` với package:

```bash
adb shell input keyevent KEYCODE_HOME
adb shell pidof com.example.notes
adb shell am kill com.example.notes
adb shell pidof com.example.notes
```

Sau đó mở lại ứng dụng từ Recent Apps nếu task còn trong danh sách.

**Đọc kết quả đúng cách:**

- `am kill` chỉ yêu cầu kill những process ứng dụng đủ điều kiện (thường là đang ở nền). Nếu lệnh không khiến PID biến mất, **bài thử chưa tạo được process death**; đừng ghi nhận đó là thử nghiệm thành công.
- Sau khi mở lại, kiểm tra PID mới và `onCreate savedState=...`, đồng thời quan sát giá trị bản nháp.
- Dữ liệu đã commit vào Room phải đọc lại được; bản nháp trong `SavedStateHandle` **có thể** được khôi phục nếu saved state được hệ thống giữ.
- `am kill` là mô phỏng hữu ích cho process death, nhưng không tái hiện mọi đường đi của hệ thống quản lý bộ nhớ trên các phiên bản Android.

Một tùy chọn phát triển khác là **Developer options → Don't keep activities**. Tùy chọn này buộc Activity bị hủy khi không còn hiển thị, **không tương đương kill toàn bộ tiến trình**. Nó rất hữu ích để thử tái tạo Activity, nhưng **không phải phép thử thay thế** cho process death.

### 9.3. Thử Force stop

1. Nhập bản nháp và lưu ít nhất một ghi chú vào Room.
2. Mở **Settings → Apps → ứng dụng → Force stop**, hoặc dùng:

```bash
adb shell am force-stop com.example.notes
```

3. Không cố kết luận từ một lần nhấn Home hoặc vuốt Recent Apps.
4. Mở app lại **rõ ràng từ launcher**.
5. Kiểm tra giá trị bản nháp, ghi chú trong Room và trạng thái đồng bộ.

**Kết quả mong đợi:** Các đối tượng trong bộ nhớ đã biến mất; ghi chú đã được lưu bền vững vào Room vẫn có thể truy vấn. Bản nháp chỉ nằm ở saved state **không được bảo đảm** quay lại. Tác vụ nền của WorkManager cần được xem xét theo cơ chế phục hồi sau khi app mở lại, không giả định nó đã chạy khi package đang bị stopped.

### 9.4. Ghi bảng kết quả thử nghiệm

| Thử nghiệm | PID trước/sau | Activity được tạo lại? | Bản nháp có trở lại? | Ghi chú Room có còn? | Ghi chú khác |
| --- | --- | --- | --- | --- | --- |
| Xoay màn hình | Tự ghi | Tự ghi | Tự ghi | Tự ghi | Có/không `isChangingConfigurations` |
| `am kill` khi chạy nền | Tự ghi | Tự ghi | Tự ghi | Tự ghi | `savedInstanceState` nhận được? |
| Force stop và mở lại | Tự ghi | Tự ghi | Tự ghi | Tự ghi | WorkManager có lịch phù hợp sau mở lại? |

Ghi kết quả trên **một thiết bị cụ thể**, không quy kết một quan sát đơn lẻ là quy luật cho mọi phiên bản Android. Với ứng dụng thực tế, nên kiểm thử thêm thay đổi kích thước màn hình, đa cửa sổ, đa ngôn ngữ, chế độ pin và thiết bị OEM khi những yếu tố đó liên quan.

## 10. Các sai lầm phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Cho rằng `ViewModel` sống sau mọi lần app bị đóng | Bản nháp hoặc bộ lọc biến mất sau process death | Dùng saved state cho trạng thái nhỏ; Room/DataStore cho dữ liệu cần bền vững |
| Chỉ lưu ghi chú ở `onDestroy()` | Tiến trình chết đột ngột làm mất dữ liệu | Ghi bền vững tại thao tác lưu/autosave thích hợp, xác nhận sau khi commit |
| Đưa cả danh sách ghi chú vào `rememberSaveable`/`Bundle` | Trạng thái lớn, nguy cơ quá giới hạn Bundle | Lưu ID/bộ lọc nhỏ; truy vấn danh sách từ Room |
| Coi Force stop như rotation | Kỳ vọng ViewModel hoặc saved state vẫn được giữ | Xem Force stop như lần khởi động cần nạp dữ liệu bền vững |
| Coi vuốt Recent Apps là Force stop | Kết luận sai về khả năng chạy nền | Thử Force stop bằng Settings/`am force-stop`; ghi nhận hành vi OEM |
| Coi `Don't keep activities` là process death | Bỏ sót lỗi tạo mới singleton/ViewModel khi process chết | Dùng `am kill` khi app ở nền và xác nhận PID thực sự đổi |
| Khẳng định WorkManager chạy ngay sau Force stop | Đồng bộ có thể chậm hoặc không chạy khi stopped | Hiển thị trạng thái đồng bộ đúng, lưu outbox bền vững, phục hồi theo chính sách |
| Xóa dữ liệu Room rồi gọi đó là process death | Thử sai mục tiêu | Không dùng **Clear storage/data** trong bài kiểm thử process death |
| Hiển thị “Đã lưu” khi mới cập nhật `StateFlow` tạm | Mất dữ liệu khi process chết | Thông báo thành công sau bước ghi Room hoàn tất |
| Dựa vào `onCleared()` để save | Không chạy khi hệ thống kill process | Đưa lưu dữ liệu ra ngoài callback dọn dẹp |

## 11. Bài thực hành tự kiểm tra

### Bài 1 — Dự đoán trạng thái

Một ứng dụng Compose có các giá trị:

- `var search by remember { mutableStateOf("Kotlin") }`.
- `var tab by rememberSaveable { mutableIntStateOf(1) }`.
- `ViewModel` giữ `selectedNoteId = 42` bằng một biến thường.
- Room đã commit ghi chú ID `42`.

Hãy dự đoán giá trị nào được **giữ chắc chắn**, giá trị nào **có thể khôi phục có điều kiện**, và giá trị nào mất khi: (a) Activity tái tạo do xoay; (b) Android hủy process nền; (c) Force stop rồi mở từ launcher. Nêu cách sửa nếu `selectedNoteId` phải có khả năng phục hồi hợp lý sau system process death.

### Bài 2 — Phân tích một báo cáo lỗi

Người dùng nói: “Tôi nhấn Home, sau đó vào lại app từ Recent Apps; màn hình chỉnh sửa quay về đầu và bản nháp mất. Nhưng những ghi chú đã lưu vẫn còn.” Nhóm phát triển nói: “Chắc chắn hệ thống Force stop ứng dụng”.

Hãy chỉ ra vì sao kết luận đó chưa có bằng chứng, cần kiểm tra những giá trị/log nào và cách xử lý bản nháp.

### Bài 3 — Sửa thiết kế đồng bộ

Ứng dụng có một danh sách ghi chú đã ghi vào Room, nhưng còn chờ đồng bộ. Worker được lên lịch để gửi dữ liệu lên máy chủ khi có Internet. Người dùng Force stop ứng dụng trong vài giờ rồi tự mở lại.

Hãy đề xuất cách lưu trạng thái đồng bộ, khi nào UI được nói “Đã lưu”, khi nào nói “Đã đồng bộ”, và vì sao không nên dựa vào một coroutine đang chạy trong `ViewModel` để hoàn thành toàn bộ đợt đồng bộ.

### Bài 4 — Đối chiếu thử nghiệm ADB

Bạn chạy:

```bash
adb shell input keyevent KEYCODE_HOME
adb shell am kill com.example.notes
```

Nhưng `adb shell pidof com.example.notes` vẫn trả về PID ban đầu. Có được kết luận “process death đã được thử thành công và bản nháp sống sót” hay không? Nêu điều kiện phải xác nhận trước khi ghi nhận kết quả.

### Hướng dẫn tự đối chiếu

**Bài 1:** Biến `remember` không bảo đảm qua Activity recreation. `rememberSaveable` cho `tab` có thể khôi phục khi cơ chế saved state áp dụng; khi xoay thường giữ được. Biến thường `selectedNoteId` trong `ViewModel` thường được giữ qua configuration change, nhưng mất khi process chết hoặc Force stop; nên dùng `SavedStateHandle` cho ID nhỏ và đọc bản ghi lại từ Room. Ghi chú Room đã commit tồn tại độc lập với Activity/process.

**Bài 2:** Nhấn Home không phải Force stop. Ứng dụng có thể bị hệ thống thu hồi process, Activity được tái tạo hoặc app có logic khởi tạo lại sai. Cần xem PID, callback Activity, giá trị `savedInstanceState`, ViewModel scope và nơi lưu bản nháp. Nếu bản nháp quan trọng, dùng cơ chế autosave bền vững; `SavedStateHandle` chỉ là phục hồi có điều kiện.

**Bài 3:** Lưu ghi chú và hàng đợi/outbox đồng bộ trên đĩa bằng Room; WorkManager lên lịch công việc có constraints và cơ chế retry phù hợp. UI xác nhận “Đã lưu trên thiết bị” sau khi ghi Room thành công; chỉ nói “Đã đồng bộ” sau khi máy chủ xác nhận và trạng thái tương ứng được cập nhật. Coroutine trong `viewModelScope` sẽ chấm dứt khi process chết.

**Bài 4:** Chưa. Cần xác nhận process cũ thực sự đã kết thúc (PID biến mất hoặc thay đổi sau lần mở lại), rằng ứng dụng đã ở nền và task được phục hồi theo cách thử nghiệm dự kiến. Nếu process vẫn sống, bài thử chưa chứng minh điều gì về saved state sau process death.

## 12. Ghi nhớ

**Đổi cấu hình** chủ yếu là vấn đề tái tạo Activity trong khi tiến trình và `ViewModel` thường còn; **system process death** tạo lại tiến trình, mất đối tượng trong bộ nhớ nhưng có thể khôi phục saved state nếu task và trạng thái lưu còn phù hợp; **Force stop** là hành động buộc dừng package của người dùng, làm gián đoạn cơ chế chạy nền và không bảo đảm saved state của màn hình quay lại.

Đối với ứng dụng Android dùng Compose, ViewModel, Room và WorkManager, hãy đặt **UI state nhỏ** ở `rememberSaveable`/`SavedStateHandle` khi phù hợp, đặt **dữ liệu cần bền vững** ở Room/DataStore và đặt **công việc nền có thể trì hoãn** ở WorkManager. Khi kiểm thử, luôn xác định sự kiện đã diễn ra thật, kiểm tra PID và trạng thái lưu thay vì chỉ dựa vào việc giao diện có còn hiển thị dữ liệu hay không.
