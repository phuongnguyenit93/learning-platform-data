# Chẩn đoán lỗi mất trạng thái, chạy trùng và memory leak liên quan vòng đời

> **Chương:** Vòng đời Android  
> **Phạm vi:** Ứng dụng Android viết bằng Kotlin với Activity, Fragment, ViewModel, Jetpack Compose và các thành phần Jetpack; cách kiểm tra tương ứng khi Android là phần native của Flutter, React Native hoặc giải pháp đa nền tảng. Tập trung vào chẩn đoán, sửa và kiểm chứng lỗi trong thao tác UI, lưu trữ ngoại tuyến và công việc nền.

Một lỗi khó tái hiện thường có dạng: nhân viên nhập một biên bản, xoay màn hình thì nội dung biến mất; nhấn Lưu một lần nhưng server nhận hai yêu cầu; rời màn hình camera nhiều lần rồi ứng dụng ngày càng chiếm RAM. Ba triệu chứng này liên quan tới **vòng đời**, nhưng nguyên nhân và biện pháp sửa khác nhau: **mất trạng thái**, **tác vụ/chủ thể quan sát chạy trùng**, và **đối tượng bị giữ trong bộ nhớ quá thời gian cần thiết**.

Điểm chung là sự thay đổi của Android: một màn hình có thể bị hủy rồi tạo lại, một Fragment có thể có **vòng đời view ngắn hơn vòng đời Fragment**, một tiến trình có thể bị hệ thống kết thúc, và tác vụ chạy nền không thể dựa vào việc một Activity còn tồn tại. Để xử lý triệt để, phải xác định rõ **trạng thái thuộc đâu, công việc thuộc ai và khi nào cần giải phóng tài nguyên**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **configuration change**, **chuyển nền**, **điều hướng**, **process death**, **force stop** và các đường khôi phục khác nhau.
2. Phân loại trạng thái thành **UI tạm thời**, **trạng thái màn hình cần tái tạo** và **dữ liệu nghiệp vụ phải lưu bền vững**.
3. Sử dụng hợp lý **rememberSaveable**, **SavedStateHandle**, **ViewModel**, **Room/DataStore** và repository mà không nhầm khả năng sống sót của chúng.
4. Tìm nguyên nhân khiến **collector, callback, side effect, request mạng và WorkManager job** chạy trùng.
5. Nhận biết memory leak do **Context, ViewBinding, listener, coroutine, closure/lambda, singleton** và giải phóng tài nguyên đúng vòng đời.
6. Thiết lập một quy trình chẩn đoán có bằng chứng bằng **Logcat, Android Studio Profiler, heap dump, LeakCanary, kiểm thử và thiết bị thật**.
7. Thiết kế luồng lưu biên bản và đồng bộ ngoại tuyến có thể phục hồi, hạn chế tạo request trùng và kiểm chứng trên nhiều phiên bản Android.

## 1. Nhìn triệu chứng để chọn đúng giả thuyết

Không nên gọi mọi lỗi xảy ra sau khi người dùng xoay máy là “lỗi lifecycle”. Trước tiên phải mô tả **điều gì không đúng** và **dưới điều kiện nào**.

| Nhóm lỗi | Triệu chứng dễ gặp | Giả thuyết ban đầu | Bằng chứng cần thu thập |
| --- | --- | --- | --- |
| **Mất trạng thái UI** | Ô tìm kiếm trống sau khi xoay máy; tab đang chọn trở về đầu. | State chỉ nằm trong instance View/Activity cũ, không có chính sách khôi phục. | Log tạo/hủy instance, giá trị state trước/sau recreation. |
| **Mất dữ liệu nghiệp vụ** | Biên bản đã báo “Đã lưu” nhưng biến mất sau khi app bị hệ thống kết thúc. | Chưa commit database/tệp; dữ liệu chỉ nằm trong ViewModel/Bundle/RAM. | Transaction cục bộ, tệp và dữ liệu đọc sau restart. |
| **Chạy trùng** | Mỗi lần mở màn hình, số API calls tăng; một lần bấm Gửi tạo hai request. | Đăng ký listener/collector lặp, side effect đặt sai vị trí, nhiều worker hoặc retry thiếu idempotency. | Số subscription, request ID, WorkManager ID, timestamp. |
| **Memory leak** | Mở/đóng màn hình camera 10 lần thì nhiều Activity cũ vẫn còn trong heap. | Singleton/callback/coroutine giữ Activity/View sau khi kết thúc vòng đời. | Đường tham chiếu tới GC root, retained objects sau GC. |
| **Tốn bộ nhớ nhưng không leak** | Mở nhiều ảnh độ phân giải cao khiến app OOM. | Tải bitmap lớn, cache hoặc giải mã ảnh thiếu giới hạn. | Heap allocations, kích thước bitmap, cache policy, memory pressure. |

**Không đánh đồng “OOM” với “memory leak”.** Một chương trình có thể giải phóng mọi object đúng vòng đời nhưng vẫn hết RAM do một lần giải mã ảnh quá lớn. Ngược lại, leak có thể âm thầm tăng cho đến nhiều phiên sử dụng sau mới gây OOM.

### 1.1. Tình huống xuyên suốt: biên bản R-101

Giả sử ứng dụng Android **FieldNotes** cho phép kỹ thuật viên lập biên bản **R-101**, nhập ghi chú, chụp ảnh và lưu cục bộ khi mạng yếu. Một thành phần đồng bộ sẽ gửi dữ liệu khi có điều kiện mạng và hệ điều hành cho phép.

Ta cần đảm bảo:

- Xoay máy hoặc chuyển qua màn hình khác **không làm mất nội dung đã được quy định cần giữ**.
- Sau khi UI hiển thị **“Đã lưu trên thiết bị”**, bản ghi và ảnh phải tồn tại bền vững.
- Một lần gửi có thể bị thử lại, nhưng không tạo bản ghi trùng trên server.
- Mở/đóng màn hình nhiều lần không giữ các Activity, Fragment view, listener hay ảnh lớn cũ.

Các ID, thời gian, thiết bị và số lần thử trong ví dụ bên dưới là **giả định học tập**, không phải số liệu đo sản phẩm thật.

## 2. Bản đồ vòng đời: đối tượng nào đang sống?

### 2.1. Activity lifecycle và các tình huống tạo lại

Một Activity thông thường có các callback chính:

~~~mermaid
stateDiagram-v2
    [*] --> Created: onCreate
    Created --> Started: onStart
    Started --> Resumed: onResume
    Resumed --> Started: onPause
    Started --> Created: onStop / onRestart rồi onStart
    Started --> Destroyed: onStop rồi onDestroy khi được hủy
    Created --> Destroyed: onDestroy
    Destroyed --> [*]
~~~

Sơ đồ này **đơn giản hóa** đường chuyển trạng thái và không phải cam kết mọi callback đều xuất hiện trước khi hệ thống giết tiến trình. Đặc biệt, **onDestroy không được bảo đảm chạy khi tiến trình bị kết thúc**. Một số chuỗi callback hoặc cách xử lý còn tùy phiên bản Android, nhiều cửa sổ, điều hướng và các điều kiện hệ thống.

| Tình huống | Điều thường xảy ra | Không nên giả định |
| --- | --- | --- |
| **Configuration change** như xoay, đổi ngôn ngữ, thay đổi kích thước | Activity có thể bị hủy rồi tạo lại nếu ứng dụng không tự xử lý thay đổi đó theo cấu hình thích hợp. | Instance Activity và view cũ còn nguyên; ViewModel bị xóa theo mọi recreation. |
| **Nhấn Home/chuyển ứng dụng** | Activity thường tạm dừng, dừng hiển thị theo điều kiện. | Tiến trình đã bị kill; dữ liệu RAM đã mất ngay. |
| **Trở lại Activity từ back stack** | Activity/view có thể vẫn còn hoặc đã được tạo lại. | onCreate luôn được gọi hoặc không bao giờ được gọi. |
| **Process death** khi app không còn foreground và hệ thống thu hồi tài nguyên | Tiến trình và các object trong RAM biến mất; lần mở lại cần khởi tạo lại. | onDestroy hoặc callback dọn dẹp chắc chắn chạy; ViewModel sống qua tiến trình. |
| **Force stop** bởi người dùng/ADB | Đưa app vào trạng thái bị dừng theo quy tắc hệ thống; có thể ảnh hưởng lịch job và khả năng nhận sự kiện. | Giống hệt process death do áp lực bộ nhớ. |

**ViewModel thường tồn tại qua configuration change** khi có chủ sở hữu phù hợp, nhưng **không sống qua process death**. SavedStateHandle có thể giúp tái tạo dữ liệu nhỏ được hệ thống lưu theo cơ chế saved state; dữ liệu nghiệp vụ quan trọng vẫn cần database hoặc tệp.

### 2.2. Fragment có hai vòng đời liên quan

Một Fragment có **lifecycle của chính Fragment** và **lifecycle của view do nó tạo**. Trong một số trường hợp, Fragment còn tồn tại sau khi **onDestroyView()** đã được gọi; view mới có thể được tạo ở lần hiển thị kế tiếp.

~~~mermaid
flowchart TD
    F["Fragment instance"] --> V1["View hierarchy lần 1"]
    V1 --> D["onDestroyView: giải phóng tham chiếu view"]
    F --> V2["onCreateView: view hierarchy lần 2"]
    V2 --> C["Collector/listener thuộc view mới"]
    F --> O["State và logic không phụ thuộc view"]
~~~

Một collector được khởi tạo trong **onViewCreated** nhưng gắn với **lifecycleScope của Fragment** có thể tiếp tục giữ view cũ khi Fragment chưa bị hủy. Khi view mới được tạo, nếu lại đăng ký collector thứ hai, cả hai có thể chạy. Với việc cập nhật view, nên gắn công việc với **viewLifecycleOwner**, không chỉ vòng đời Fragment.

### 2.3. Bảng chủ sở hữu và thời gian sống

| Chủ sở hữu | Thường phù hợp với | Dừng/hủy khi |
| --- | --- | --- |
| **Composable/view** | Hiệu ứng giao diện ngắn hạn, callback tương tác, state hiển thị. | Composable rời composition hoặc view bị hủy; tùy cơ chế effect. |
| **Fragment view lifecycle** | ViewBinding, adapter, collector trực tiếp cập nhật view. | onDestroyView / trạng thái lifecycle phù hợp. |
| **Activity/Fragment lifecycle** | Logic gắn với một instance component. | Component bị destroy; không bảo đảm callback khi process kill. |
| **ViewModel** | UI state và thao tác của màn hình/nav destination theo phạm vi ViewModelStoreOwner. | ViewModel bị clear khi phạm vi sở hữu thực sự kết thúc; không sống qua process death. |
| **Application/repository** | Dịch vụ và nguồn dữ liệu chia sẻ không phụ thuộc một màn hình. | Theo vòng đời tiến trình; dữ liệu trong RAM vẫn mất khi process kill. |
| **Room/DataStore/tệp** | Dữ liệu có thể đọc lại sau khi tạo tiến trình mới. | Tồn tại theo chính sách lưu/xóa, không do một view quyết định. |
| **WorkManager** | Công việc có thể hoãn, cần tồn tại trong hệ thống lịch công việc. | Theo trạng thái và chính sách scheduling; có thể bị hoãn/hủy theo quy tắc OS. |

**Lifecycle-aware không đồng nghĩa persistent.** Một lifecycleScope giúp tự hủy coroutine đúng hạn, nhưng không tự lưu một biên bản vào database; WorkManager có cơ chế lưu công việc bền vững, nhưng bản thân nó cũng không bảo đảm chạy ngay hoặc chạy chính xác giờ.

## 3. Chẩn đoán lỗi mất trạng thái: tìm nguồn sự thật

Hãy chia trạng thái thành ba tầng, thay vì đặt mọi thứ vào Activity hoặc ViewModel.

| Tầng | Ví dụ trong FieldNotes | Cơ chế thường dùng | Giới hạn |
| --- | --- | --- | --- |
| **UI state tạm thời** | Tab đang chọn, vị trí cuộn, nội dung một ô tìm kiếm nhỏ. | remember/rememberSaveable, state trong view, saved state theo màn hình. | Có thể bị tái tạo; không phải kho dữ liệu nghiệp vụ. |
| **Trạng thái màn hình** | Bản ghi đang tải, trạng thái đang lưu, ID biên bản hiện hành. | ViewModel, StateFlow, SavedStateHandle cho dữ liệu nhỏ cần khôi phục. | ViewModel không sống qua process death; SavedStateHandle có hạn chế và điều kiện lưu. |
| **Dữ liệu nghiệp vụ bền vững** | Biên bản R-101, ảnh, trạng thái hàng đợi và phiên bản đồng bộ. | Room/SQLite, DataStore cho thiết lập thích hợp, tệp trong storage. | Cần giao dịch, schema, chính sách lỗi/quyền và sao lưu/khôi phục. |

### 3.1. remember, rememberSaveable và ViewModel

Trong **Jetpack Compose**:

- **remember** giữ state qua recomposition khi vị trí/composition tương ứng còn tồn tại; **không tự sống qua Activity recreation hay process death**.
- **rememberSaveable** có thể lưu các giá trị phù hợp qua cơ chế saved instance state (thường thông qua Bundle), hỗ trợ một số tình huống recreation và khôi phục do hệ thống; không phải database, không đảm bảo sau mọi loại kết thúc tiến trình hoặc thao tác người dùng.
- **ViewModel** phù hợp xử lý trạng thái và nghiệp vụ ở phạm vi màn hình hoặc navigation graph, giúp không phải tải lại vô ích khi configuration change.
- **SavedStateHandle** hỗ trợ một số giá trị nhỏ để khởi tạo lại ViewModel sau khi tiến trình được tái tạo trong những điều kiện khôi phục được hệ thống hỗ trợ.

Ví dụ UI state nhỏ:

~~~kotlin
@Composable
fun ReportFilter() {
    var keyword by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = keyword,
        onValueChange = { keyword = it },
        label = { Text("Tìm biên bản") }
    )
}
~~~

Đây là ví dụ trong Compose, giả định dự án có các import Compose Material cần thiết. **keyword** là một chuỗi ngắn phục vụ lọc; không dùng rememberSaveable để giữ hàng chục MB ảnh hoặc danh sách biên bản lớn.

### 3.2. SavedStateHandle giữ ID, không giữ cả database

Giả sử một màn hình chi tiết nhận **reportID** và cần mở lại sau khi tiến trình bị hệ thống thu hồi. Thiết kế tốt là giữ **ID nhỏ** trong state cần khôi phục, rồi **tải dữ liệu thật từ repository**:

~~~kotlin
class ReportViewModel(
    private val savedStateHandle: SavedStateHandle,
    private val repository: ReportRepository
) : ViewModel() {

    val reportId: StateFlow<String> =
        savedStateHandle.getStateFlow("reportId", "")

    val report: StateFlow<Report?> =
        reportId
            .filter { it.isNotBlank() }
            .flatMapLatest { id -> repository.observeReport(id) }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = null
            )

    fun selectReport(id: String) {
        savedStateHandle["reportId"] = id
    }
}
~~~

Mã là **phác thảo kiến trúc Kotlin**: giả định đã có kiểu **Report**, giao diện **ReportRepository.observeReport(id): Flow&lt;Report?&gt;** và các import Jetpack/Kotlin Coroutines phù hợp. Nếu navigation đã cung cấp **reportId** bằng arguments cho SavedStateHandle thì có thể không cần phương thức selectReport. Cần phân biệt **null do đang tải/chưa có dữ liệu** bằng UI state riêng nếu sản phẩm yêu cầu trạng thái rõ ràng.

**Không** nhét cả bản ghi có ảnh lớn hoặc đối tượng database vào SavedStateHandle. Saved state được truyền/lưu qua cơ chế hệ thống, có giới hạn kích thước và chính sách khôi phục; dữ liệu lớn có thể gây lỗi hoặc chậm. **ID + repository** tạo ra mô hình dễ kiểm thử và có thể khôi phục.

### 3.3. Save khi nào để không mất biên bản?

Một lỗi điển hình là chỉ lưu vào database trong **onDestroy()** hoặc **onStop()**. Android không bảo đảm callback cuối cùng được gọi trong mọi tình huống, và việc ghi đĩa cần xử lý lỗi bất đồng bộ. Đúng hơn, cần xác định **thời điểm sản phẩm hứa dữ liệu được bảo vệ**:

1. Khi người dùng nhấn **Lưu**, kiểm tra dữ liệu và thực hiện **ghi bền vững** qua repository.
2. Chỉ sau khi database/tệp xác nhận thành công mới hiển thị **“Đã lưu trên thiết bị”**.
3. Nếu sản phẩm cần **tự động lưu bản nháp**, xây chính sách lưu theo thao tác hoặc debounce/thời điểm thích hợp, xử lý hủy và lỗi; không chỉ tin vào một lifecycle callback.
4. Nếu ảnh được camera đưa về URI tạm, sao chép hoặc quản lý quyền truy cập/đường dẫn theo cơ chế storage phù hợp **trước khi** coi biên bản đã an toàn.
5. Khi tiến trình được tạo lại, đọc biên bản đã cam kết từ storage; những thay đổi chưa lưu có thể cần giải thích/khôi phục theo đặc tả.

**DataStore** phù hợp với thiết lập/các giá trị cấu hình nhỏ, còn **Room** thích hợp dữ liệu có cấu trúc như biên bản và hàng đợi giao dịch. Tệp phù hợp với nội dung ảnh/dữ liệu nhị phân. Không dùng DataStore để thay thế database quan hệ tùy tiện.

### 3.4. Minh họa chuyển trạng thái lưu

~~~mermaid
flowchart LR
    A["Người dùng chỉnh sửa"] --> B["UI State: DRAFT"]
    B --> C["Sự kiện Save"]
    C --> D["Repository ghi DB + ảnh"]
    D --> E{"Commit thành công?"}
    E -->|Có| F["State: SAVED_LOCALLY / QUEUED"]
    E -->|Không| G["State: SAVE_FAILED"]
    F --> H["Worker đọc hàng đợi"]
    H --> I{"Server xác nhận?"}
    I -->|Có| J["DB: SYNCED"]
    I -->|Không| K["DB: giữ QUEUED/RETRY"]
~~~

Một **notification rằng đã nhấn Save** không thay thế được kết quả **commit**. Các lần retry đồng bộ có thể chạy sau khi Activity bị hủy; dữ liệu pending vì thế phải nằm ngoài vòng đời màn hình.

## 4. Chẩn đoán chạy trùng: collector, callback hay công việc nền?

“Chạy trùng” không chỉ là thấy hai dòng log giống nhau. Có thể là:

- Một **listener** được đăng ký hai lần khiến một sự kiện được xử lý hai lần.
- Hai **collector** cùng quan sát một Flow hoặc một lần tạo view mới kéo theo collector cũ chưa dừng.
- Một **side effect Compose** được thực thi lại khi key thay đổi hoặc khi Composable trở lại composition.
- Một lần bấm nút tạo request mạng, sau đó **onResume** hoặc hàm khởi tạo cũng tự phát cùng request.
- **WorkManager** có hai WorkRequest cho cùng nghiệp vụ hoặc một công việc được **retry**; server xử lý chúng như hai yêu cầu mới.

Trước khi sửa, hãy gắn **event ID**, **report ID**, **request ID**, **tên component instance** và **thời điểm** cho log. Hai sự kiện khác nhau mang cùng kết quả là vấn đề khác với **một sự kiện bị xử lý hai lần**.

### 4.1. Sai lầm ở Fragment: dùng sai lifecycle owner

**Ví dụ phản diện** khi dùng ViewBinding với Fragment:

~~~kotlin
override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)

    // Không nên gắn collector trực tiếp cập nhật view vào
    // lifecycleScope của Fragment khi vòng đời view có thể ngắn hơn.
    lifecycleScope.launch {
        viewModel.uiState.collect { state ->
            binding.statusText.text = state.message
        }
    }
}
~~~

Nếu Fragment vẫn còn tồn tại nhưng view của nó đã bị phá hủy, collector này không tự kết thúc chỉ vì **onDestroyView()** xảy ra. Khi tạo view mới, đăng ký mới có thể đồng thời chạy với đăng ký cũ; tham chiếu binding hoặc view cũ có nguy cơ bị giữ hoặc truy cập không hợp lệ.

**Mẫu phù hợp hơn**:

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)

    viewLifecycleOwner.lifecycleScope.launch {
        viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            viewModel.uiState.collect { state ->
                binding.statusText.text = state.message
            }
        }
    }
}
~~~

Với ví dụ này, coroutine ngoài cùng thuộc **vòng đời view**; khối **repeatOnLifecycle** chỉ thu thập trong trạng thái từ STARTED trở lên và hủy collector khi xuống dưới STARTED, sau đó chạy lại khi view đủ điều kiện. Khi view bị destroy, công việc của viewLifecycleOwner được hủy.

**Điểm quan trọng:** repeatOnLifecycle **được thiết kế để chạy lại block** theo vòng đời, nên việc log “collector started” nhiều lần sau khi app quay lại foreground **không tự chứng minh bug**. Bug xảy ra khi có nhiều collector không mong muốn chạy đồng thời, hoặc mỗi lần bắt đầu collection lại kích hoạt một side effect không idempotent như gửi biên bản.

Không nên dùng **launchWhenStarted** để thay thế một cách máy móc; tùy API và kiểu Flow, cách tạm dừng mà không hủy upstream có thể gây tiêu thụ tài nguyên không mong muốn. Với Android lifecycle-aware collection, nên tuân thủ API mới được tài liệu Android khuyến nghị.

### 4.2. StateFlow phát lại giá trị mới nhất: tránh nhầm state với lệnh

**StateFlow** nắm một giá trị hiện tại và đưa giá trị đó cho collector mới. Nếu ViewModel có state **saveSucceeded = true**, một màn hình mới bắt đầu collect có thể thấy lại true và **điều hướng thêm lần nữa**.

~~~text
Lưu thành công -> StateFlow(saveSucceeded=true)
    |
    +-- Collector của màn hình hiện tại -> gọi navigate()
    |
    +-- Màn hình tạo lại và bắt đầu collect -> lại thấy true
                                             -> gọi navigate() lần nữa
~~~

**State** nên biểu diễn sự thật hiện tại (“đã lưu trên thiết bị”, “đang chờ gửi”); **one-time event** như “đóng màn hình editor này” cần chính sách tiêu thụ/định tuyến có ý thức. Không có cơ chế duy nhất luôn đúng cho mọi app:

- Với **navigation**, ưu tiên gắn nó với hành động do người dùng khởi tạo và trạng thái điều hướng phù hợp với back stack.
- Nếu dùng luồng **effect/event**, xác định có cần replay không, observer chưa hoạt động thì sự kiện sẽ ra sao và làm thế nào tránh thực thi hai lần.
- Với việc **lưu dữ liệu**, phải kiểm tra repository và idempotency; không coi việc đã tiêu thụ một UI event là bằng chứng request chỉ được thực thi một lần.

**SharedFlow** có các tham số replay/buffer; **Channel** có các đặc điểm phân phối và hủy riêng. Chọn sai cũng có thể mất sự kiện khi collector không hoạt động. Vì vậy, không chỉ đổi StateFlow thành SharedFlow rồi bỏ qua bài toán lifecycle.

### 4.3. Jetpack Compose: recomposition không phải sự kiện nghiệp vụ

Composable có thể được gọi/tính lại nhiều lần để phản ánh state mới. Không đặt thao tác có side effect trực tiếp trong **body**:

~~~kotlin
@Composable
fun ReportScreen(viewModel: ReportViewModel) {
    // Sai: gọi tải dữ liệu ngay trong body có thể lặp khi recomposition.
    viewModel.fetchFromServer()
    Text("Biên bản")
}
~~~

**Mẫu tốt hơn** nếu đúng yêu cầu là tải lại theo **reportID** của màn hình:

~~~kotlin
@Composable
fun ReportScreen(
    reportId: String,
    viewModel: ReportViewModel
) {
    LaunchedEffect(reportId) {
        viewModel.ensureReportLoaded(reportId)
    }
    Text("Biên bản")
}
~~~

Đây là ví dụ kiến trúc: **ensureReportLoaded** phải kiểm tra cache/trạng thái/in-flight request hoặc được định nghĩa sao cho gọi lặp an toàn. **LaunchedEffect(reportId)** thường không chạy lại chỉ vì recomposition khi key không đổi; nhưng có thể chạy lại khi key đổi hoặc Composable rời rồi trở lại composition. Nó **không bảo đảm đúng một lần trong toàn bộ đời ứng dụng**.

Nếu dữ liệu được quản lý qua repository/Flow, thường hợp lý hơn để **ViewModel quan sát dữ liệu nguồn**, còn Compose chỉ thu thập state:

~~~kotlin
@Composable
fun ReportSummary(viewModel: ReportSummaryViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    Text("Biên bản chờ: " + state.pendingCount)
}
~~~

Mã giả định dự án có dependency **lifecycle-runtime-compose**, import cần thiết và ViewModel cung cấp uiState thích hợp. **collectAsStateWithLifecycle()** giúp ràng buộc việc collect với lifecycle của giao diện, nhưng không tự ngăn hai nơi **cùng gửi request** nếu logic nghiệp vụ được đặt sai tầng.

### 4.4. Khác biệt các effect Compose

| Cơ chế | Khi dùng | Cạm bẫy |
| --- | --- | --- |
| **LaunchedEffect(keys)** | Chạy coroutine gắn với composition và các key. | Key đổi hoặc Composable tái nhập có thể chạy lại; không phù hợp với công việc phải tồn tại sau khi màn hình biến mất. |
| **DisposableEffect(keys)** | Đăng ký listener rồi hủy đúng khi key thay đổi hoặc Composable rời composition. | Quên onDispose hoặc đăng ký ở cả nơi khác khiến callback lặp. |
| **SideEffect** | Đẩy một thay đổi có kiểm soát ra đối tượng không phải Compose sau composition thành công. | Không dùng làm nơi gửi request mạng mỗi lần recomposition. |
| **rememberCoroutineScope()** | Tạo coroutine do sự kiện UI kích hoạt, scope gắn với composition. | Công việc có thể bị hủy khi Composable không còn; không làm hàng đợi gửi bền vững. |
| **ViewModel.viewModelScope** | Logic màn hình cần sống qua cấu hình thay đổi trong cùng ViewModel scope. | Không sống qua process death và có thể bị clear khi navigation destination bị loại bỏ. |

Ví dụ **DisposableEffect** với một listener của đối tượng giả định:

~~~kotlin
@Composable
fun ConnectivityStatus(
    monitor: ConnectivityMonitor
) {
    var connected by remember { mutableStateOf(monitor.isConnected()) }

    DisposableEffect(monitor) {
        val listener: (Boolean) -> Unit = { connected = it }
        monitor.addListener(listener)

        onDispose {
            monitor.removeListener(listener)
        }
    }

    Text(if (connected) "Có kết nối" else "Mất kết nối")
}
~~~

**ConnectivityMonitor** trong ví dụ là interface giả định của ứng dụng, không phải lớp Android SDK mặc định. Mục đích là minh họa một listener **được đăng ký một lần theo key và giải phóng trong onDispose**. Cơ chế theo dõi mạng thực tế phải tuân thủ API ConnectivityManager, quyền và vòng đời phù hợp; “có kết nối mạng” cũng không chứng minh API server đang hoạt động.

### 4.5. Listener được đăng ký nhưng không tháo

Các API thường có cặp hành động:

- **addListener/removeListener** hoặc **registerCallback/unregisterCallback**;
- **observe/removeObservers** theo owner phù hợp;
- **registerReceiver/unregisterReceiver** khi ứng dụng tự đăng ký BroadcastReceiver động;
- **addOnDestinationChangedListener/removeOnDestinationChangedListener** khi dùng Navigation component;
- **addObserver/removeObserver** với lifecycle hoặc các hệ thống callback khác.

Nếu callback gắn với view hoặc màn hình, đặt đăng ký ở lifecycle chính xác và tháo khi không còn quan tâm. Cẩn thận khi **register trong onStart và unregister trong onStop**: phải xử lý các trường hợp lỗi và không đăng ký lặp trong nhiều đường code. Với API có cơ chế lifecycle-aware, ưu tiên tận dụng chủ sở hữu lifecycle thay vì tự quản lý mọi callback.

### 4.6. Duplicate trong API: bấm một lần không phải đúng một request

Một nút có thể thực thi hai nhánh: **onClick** gọi API và **onResume** phát request “resume pending”. Hoặc trạng thái loading bị render lại tạo request mới. Vì vậy, cần **dồn điều phối vào một nơi**:

~~~mermaid
flowchart TD
    A["UI: người dùng nhấn Gửi"] --> B["ViewModel / Use case"]
    B --> C["Repository: kiểm tra trạng thái + ghi hàng đợi"]
    C --> D["Scheduler: đăng ký công việc duy nhất phù hợp"]
    D --> E["Worker: lấy bản ghi pending"]
    E --> F["API: requestId ổn định"]
    F --> G["Ghi kết quả về DB"]
    G --> H["UI quan sát DB / state mới"]
~~~

Không đặt lời gọi API trực tiếp ở mọi lớp **Activity, Fragment, ViewModel và Worker** chỉ vì các lớp đều thấy trạng thái “pending”. Một yêu cầu gửi phải có **một chủ sở hữu nghiệp vụ**, dù nhiều màn hình có thể quan sát kết quả.

## 5. WorkManager, retry và “chạy đúng một lần”

**WorkManager** thích hợp cho nhiều loại công việc Android **có thể hoãn**, cần được hệ thống quản lý và có thể tồn tại qua việc tiến trình ứng dụng được tạo lại. Tuy nhiên:

- Worker **có thể được thử lại** sau lỗi hoặc gián đoạn; không có nghĩa lời gọi mạng chỉ thực thi đúng một lần.
- Các điều kiện như network/battery và Doze/app standby có thể làm **hoãn thời điểm chạy**.
- **Unique Work** ngăn một số trường hợp enqueue trùng theo tên và policy, nhưng không tạo “exactly-once delivery” ở server.
- Người dùng **force stop** hoặc các chính sách hệ thống có thể ảnh hưởng việc lập lịch/khởi chạy trở lại.

### 5.1. Enqueue unique work cho đồng bộ

Ví dụ minh họa API WorkManager:

~~~kotlin
fun schedulePendingSync(context: Context) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<SyncPendingReportsWorker>()
        .setConstraints(constraints)
        .build()

    WorkManager.getInstance(context.applicationContext)
        .enqueueUniqueWork(
            "sync-pending-reports",
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

Mã giả định **SyncPendingReportsWorker** đã được định nghĩa và các import/dependency WorkManager tương ứng có sẵn. **ExistingWorkPolicy.KEEP** không enqueue công việc mới nếu một unique work phù hợp đang pending; đây chỉ là một chính sách. Nếu yêu cầu sản phẩm cần làm mới, nối tiếp hoặc thay thế công việc cũ, phải chọn policy khác và giải thích hệ quả.

Quan trọng hơn, khi worker đang chạy và có biên bản mới được lưu, một lệnh **KEEP** có thể không tạo worker mới. Vì vậy, worker/repository cần có chiến lược **quét hàng đợi đúng thời điểm**, nhận biết còn pending và lên lịch lại khi cần; không coi tên unique work là toàn bộ kiến trúc đồng bộ.

### 5.2. Idempotency: yếu tố cần ngay cả khi chỉ có một Worker

Giả sử worker gửi R-101, server đã ghi thành công nhưng kết nối đứt **trước khi client nhận response**. WorkManager có thể retry và gửi lại yêu cầu. Nếu server tạo biên bản mới cho mỗi request, người dùng sẽ thấy dữ liệu trùng dù trên Android chỉ có một worker đang chạy.

Thiết kế có thể dùng:

~~~text
reportId: R-101
version: 4
requestId: stable-id-for-R-101-version-4
state: QUEUED | SENDING | SYNCED | RETRY
~~~

Trong đó **requestId được lưu bền vững** và giữ ổn định cho **cùng thao tác nghiệp vụ** qua các lần retry. Server phải có cơ chế nhận biết/đảm bảo xử lý trùng theo hợp đồng API; client chỉ phát requestId không tự làm server idempotent. Nếu người dùng sửa biên bản thành phiên bản 5, yêu cầu của phiên bản 4 vẫn phải có nội dung và trạng thái riêng để callback muộn không đánh dấu nhầm phiên bản 5.

### 5.3. Worker và lifecycle của UI

Một **CoroutineWorker** phù hợp cho công việc dựa trên coroutine, nhưng nên đọc dữ liệu đã ghi từ repository khi thực thi, thay vì nắm giữ **ViewModel, Activity, Fragment hoặc ViewBinding**. Worker nhận application context và dependency thích hợp; nếu cần phần ảnh lớn, truyền **ID/URI bền vững** thay vì nhét dữ liệu ảnh vào WorkManager Data vốn có giới hạn kích thước.

~~~kotlin
class SyncPendingReportsWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        // Cần inject hoặc lấy repository theo cấu trúc DI của ứng dụng.
        // Chỉ minh họa các nhánh kết quả; KHÔNG phải worker thực thi hoàn chỉnh.
        return try {
            // 1. Đọc hàng đợi bền vững.
            // 2. Dùng requestId/version ổn định khi gọi server.
            // 3. Commit trạng thái mới sau xác nhận.
            Result.success()
        } catch (error: IOException) {
            Result.retry()
        } catch (error: IllegalArgumentException) {
            Result.failure()
        }
    }
}
~~~

Các nhóm lỗi ở ví dụ chỉ mang tính minh họa: trong hệ thống thật, cần phân loại HTTP 4xx/5xx, lỗi kết nối, lỗi dữ liệu và backoff, đồng thời quan sát cancellation/stop signal theo WorkManager. **Không swallow mọi exception rồi trả success**, vì như vậy có thể xóa cơ hội retry hợp lệ. **Không retry vô hạn lỗi dữ liệu vĩnh viễn** mà không có chính sách xử lý.

### 5.4. Những cách chạy trùng dễ bị bỏ sót

| Nguồn trùng | Ví dụ | Cách kiểm chứng và sửa |
| --- | --- | --- |
| **Hai nơi enqueue** | Activity và ConnectivityReceiver đều gọi enqueue mỗi khi mạng có lại. | Log unique name/work ID, đặt điều phối tại repository/scheduler. |
| **Hai worker cùng quét một bảng** | Cơ chế cũ và WorkManager mới cùng chạy. | Quan sát worker logs, chỉ định chủ sở hữu, transaction claim/lease nếu cần. |
| **Retry sau timeout** | Server đã nhận nhưng response mất. | Xác minh idempotency tại server và requestId ổn định. |
| **Recreation khi upload** | Compose LaunchedEffect chạy lại khi quay về màn hình. | Tách upload ra khỏi UI, chỉ quan sát trạng thái pending. |
| **Hai người dùng bấm nhanh** | Hai sự kiện click trước khi UI kịp disable. | Trạng thái đang xử lý + khóa nghiệp vụ/transaction; không chỉ rely vào disable button. |
| **Nhiều biên bản cùng ID/version** | Hai luồng cập nhật ghi đè. | Version/optimistic concurrency, transaction và phân tách thao tác nghiệp vụ. |

**Disable nút Gửi** là cải tiến UX tốt nhưng không thay thế idempotency. Hệ thống phải chịu được retry, phản hồi muộn và việc tiến trình bị kết thúc sau khi server đã xử lý yêu cầu.

## 6. Chẩn đoán memory leak: vì sao màn hình cũ vẫn còn trong heap?

**Memory leak** xảy ra khi bộ nhớ/tài nguyên không còn cần thiết nhưng vẫn được giữ lại, thường do có một đường tham chiếu từ **GC root** đến đối tượng đáng lẽ được giải phóng. Với Android, những đối tượng có vòng đời ngắn như Activity, Fragment view hoặc bitmap lớn đặc biệt dễ gây hậu quả khi bị giữ bởi singleton, listener hoặc công việc kéo dài.

### 6.1. Đường giữ tham chiếu gây leak

~~~mermaid
flowchart LR
    R["GC root / service còn sống"] --> S["Singleton hoặc callback registry"]
    S --> L["Listener/lambda"]
    L --> A["Activity hoặc Fragment cũ"]
    A --> B["ViewBinding"]
    B --> V["Cây View cũ"]
    V --> M["Bitmap / tài nguyên UI"]
~~~

Nếu người dùng mở/đóng màn hình nhiều lần, mỗi lần lại tạo một đường giữ tương tự, heap có thể chứa **nhiều phiên bản màn hình đã kết thúc**. Thay vì đoán rằng “Garbage Collector chưa chạy”, hãy kiểm tra object còn được tham chiếu từ đâu và vì sao chủ sở hữu chưa giải phóng.

### 6.2. Giữ Activity Context trong singleton

**Ví dụ phản diện**:

~~~kotlin
object ReportImages {
    var currentActivity: Activity? = null
}

// Trong Activity:
ReportImages.currentActivity = this
~~~

Singleton sống trong tiến trình có thể giữ Activity cũ sau khi xoay màn hình. Activity lại giữ view hierarchy và nhiều tài nguyên khác. Với dịch vụ chỉ cần context phục vụ thao tác cấp ứng dụng, nên dùng **applicationContext** khi API đó chấp nhận:

~~~kotlin
class ReportFileStore(context: Context) {
    private val appContext = context.applicationContext

    fun internalReportsDirectory(): File {
        return File(appContext.filesDir, "reports")
    }
}
~~~

Đây chỉ là ví dụ truy cập đường dẫn; nếu ứng dụng thật ghi file, cần tạo thư mục, kiểm tra lỗi, quyền truy cập và giao dịch/phương án an toàn dữ liệu tương ứng.

**Không thay mọi Context bằng applicationContext một cách máy móc.** Một số việc liên quan **theme, UI, dialog, Activity Result API hoặc vòng đời hiển thị** cần đúng Activity/Context thích hợp. Giải pháp là **không giữ Activity quá lâu**, phân chia lifetime đúng, chứ không phải dùng Application Context cho mọi thứ.

### 6.3. ViewBinding trong Fragment: dọn khi view bị hủy

Mẫu thông dụng cho Fragment sử dụng ViewBinding:

~~~kotlin
class ReportListFragment : Fragment(R.layout.fragment_report_list) {

    private var _binding: FragmentReportListBinding? = null
    private val binding: FragmentReportListBinding
        get() = requireNotNull(_binding)

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)

        _binding = FragmentReportListBinding.bind(view)

        // Gắn collector trực tiếp cập nhật view vào viewLifecycleOwner.
        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.uiState.collect { state ->
                    binding.statusText.text = state.message
                }
            }
        }
    }

    override fun onDestroyView() {
        // Tháo adapter/listener giữ tham chiếu view nếu có.
        binding.reportRecyclerView.adapter = null
        _binding = null
        super.onDestroyView()
    }
}
~~~

**Giả định:** fragment đã có ViewModel được khai báo đúng, layout chứa những view tương ứng và dự án thêm imports/dependencies của Fragment, ViewBinding, Lifecycle. Đây là ví dụ cấu trúc để minh họa **_binding = null tại onDestroyView**, không phải file Kotlin hoàn chỉnh có thể chạy độc lập.

Một số lưu ý:

- Chỉ truy cập **binding** khi view tồn tại; callback đến muộn sau onDestroyView không được tiếp tục chạm vào binding cũ.
- Tháo **adapter, listener hoặc reference view** nếu chúng được giữ bởi đối tượng có lifetime dài hơn view.
- Nếu Fragment cần lưu trạng thái màn hình sau khi view hủy, dùng **ViewModel/repository**, không giữ view hierarchy trong biến Fragment.
- Không dùng **requireActivity()** hoặc **binding** trong một callback bất đồng bộ không kiểm tra lifecycle; Fragment có thể đã detach hoặc view đã bị hủy.

### 6.4. ViewModel giữ view hoặc Activity

**Sai về ownership:**

~~~kotlin
class BadReportViewModel : ViewModel() {
    var rootView: View? = null
    var activity: Activity? = null
}
~~~

ViewModel có thể sống qua **configuration change**, nhưng Activity và cây view cũ cần được giải phóng. Lưu Activity/View vào ViewModel có thể giữ lại instance cũ và làm rò rỉ tài nguyên.

Thay vào đó, ViewModel nên giữ **UI state dạng dữ liệu**, gọi repository và phát kết quả cho UI:

~~~kotlin
data class ReportStatusUiState(
    val message: String = "",
    val isSaving: Boolean = false
)

class ReportStatusViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(ReportStatusUiState())
    val uiState: StateFlow<ReportStatusUiState> = _uiState.asStateFlow()

    fun showSaving() {
        _uiState.value = ReportStatusUiState(
            message = "Đang lưu...",
            isSaving = true
        )
    }
}
~~~

Đây là model tối giản, không có chức năng persistence. UI quan sát state từ ViewModel và tự quyết định cách vẽ trên view hiện tại. Nếu ViewModel cần dịch vụ sử dụng Context lâu dài, cân nhắc injection một service sử dụng **applicationContext** đúng mục đích, thay vì truyền Activity.

### 6.5. Listener, callback và coroutine sống quá lâu

Các lỗi phổ biến:

- **observeForever** trên LiveData nhưng không **removeObserver** khi chủ sở hữu không còn.
- **GlobalScope.launch** để làm công việc phụ thuộc màn hình; coroutine không còn gắn với lifecycle nên có thể giữ callback hoặc tham chiếu UI cũ.
- Đăng ký **sensor/location/network callback** rồi không hủy, khiến service hệ thống hoặc registry vẫn gọi về component đã đóng.
- Lambda/lớp **inner** giữ mạnh Activity/Fragment trong một đối tượng lâu sống.
- **Handler.postDelayed**, timer hoặc callback tải ảnh giữ view cũ mà không được hủy/loại bỏ theo hợp đồng.

**Ví dụ không nên**:

~~~kotlin
GlobalScope.launch {
    val result = repository.loadReport("R-101")
    activity.runOnUiThread {
        oldTextView.text = result.title
    }
}
~~~

Coroutine không thuộc một scope vòng đời được quản lý; **activity** và **oldTextView** có thể là object cũ sau recreation. Dù callback hoàn thành đúng, nội dung có thể được đặt lên view không còn hiển thị và làm giữ bộ nhớ quá lâu.

**Thiết kế đúng hơn:** chạy logic tải dữ liệu trong **viewModelScope** hoặc repository theo chính sách phù hợp, phát immutable state; UI sử dụng **viewLifecycleOwner** hoặc **collectAsStateWithLifecycle()**. Với công việc phải sống qua process death, dùng storage/WorkManager thay vì một coroutine không quản lý.

### 6.6. Compose có bị leak không?

Compose giảm một số thao tác quản lý view thủ công, nhưng **không ngăn mọi leak**:

- Một Composable đăng ký listener với service rồi quên unregister khi rời composition.
- Một singleton giữ callback capture Activity/View hoặc **NavController**.
- Một **remember** đang giữ đối tượng rất lớn lâu hơn kỳ vọng do composition còn tồn tại.
- Coroutine chạy ngoài lifecycle không được hủy, vẫn giữ object của màn hình cũ.
- Một **AndroidView** hoặc thư viện bên thứ ba có lifecycle nội bộ chưa được quản lý khi Composable biến mất.

Những đối tượng cần cleanup nên được xử lý bằng **DisposableEffect**, API quản lý lifecycle phù hợp, hoặc chuyển ownership về component thích hợp. Không coi một effect chỉ chạy một lần trong một composition là **lifetime toàn ứng dụng**.

### 6.7. Khi nào GC chưa giải phóng là bình thường?

Android/ART có thể giữ object trong heap một thời gian trước khi thu gom. Cache có chủ đích cũng có thể giữ dữ liệu để cải thiện hiệu năng. Vì vậy, một ảnh chụp heap cho thấy object còn tồn tại **không tự chứng minh leak**.

Cần kết hợp:

1. Thao tác lặp lại cùng kịch bản mở/đóng màn hình.
2. Quan sát xu hướng **retained instances/retained heap** sau khi có cơ hội GC.
3. Phân tích **reference chain tới GC root**.
4. Xác định rõ **lifetime mong muốn** của object.
5. Sửa đường tham chiếu rồi đo lại cùng điều kiện.

Nếu heap tăng vì ảnh, kiểm tra cả **kích thước bitmap, cache, việc giải mã ảnh** và cách thư viện quản lý bộ nhớ; không chỉ tìm reference tới Activity.

## 7. Công cụ chẩn đoán: bằng chứng quan trọng hơn suy đoán

### 7.1. Logcat và định danh instance

Để phân biệt instance Activity cũ/mới, có thể log một mã ngắn tại những callback then chốt. Ví dụ:

~~~kotlin
private val instanceTag =
    Integer.toHexString(System.identityHashCode(this))

override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    Log.d("ReportLifecycle", "onCreate instance=" + instanceTag
        + " pid=" + android.os.Process.myPid())
}

override fun onStart() {
    super.onStart()
    Log.d("ReportLifecycle", "onStart instance=" + instanceTag)
}

override fun onStop() {
    Log.d("ReportLifecycle", "onStop instance=" + instanceTag)
    super.onStop()
}

override fun onDestroy() {
    Log.d("ReportLifecycle", "onDestroy instance=" + instanceTag)
    super.onDestroy()
}
~~~

**Đây là các phần của lớp Activity**, không phải một tệp hoạt động độc lập. **identityHashCode** chỉ dùng làm nhãn tạm để điều tra instance, không phải ID nghiệp vụ hoặc khóa không bao giờ trùng. Khi process restart, PID đổi; nếu process chưa bị kết thúc, PID vẫn có thể giữ nguyên dù Activity được tạo lại.

**Log hữu ích nên có:** thời điểm, process ID, instance tag, event/request ID và kết quả. Không ghi access token, ảnh riêng tư, định danh nhạy cảm hoặc nội dung biên bản khách hàng. Khi chia sẻ lỗi, che serial thiết bị/ID người dùng không cần thiết.

### 7.2. Các phép thử bằng Android Studio và ADB

Trước tiên, chạy ứng dụng **Debug** trên emulator hoặc thiết bị thật. Xác minh ADB thấy đúng thiết bị:

~~~bash
adb devices -l
~~~

Trong trường hợp có nhiều thiết bị, thêm **-s SERIAL** vào lệnh tương ứng. Ví dụ mở Logcat theo dòng thời gian:

~~~bash
adb -s SERIAL logcat -v threadtime
~~~

Nên lọc log trong **Android Studio Logcat** theo process/package/tag để không bị ngập bởi thông báo của toàn hệ thống.

Để **tái tạo Activity do configuration change**, có thể xoay màn hình hoặc thay đổi kích thước nếu thiết bị hỗ trợ. Tùy khai báo **configChanges** và loại UI, thay đổi đó không nhất thiết khiến Activity bị tạo lại; hãy xác minh **onCreate/instance tag** thực sự thay đổi thay vì tự mặc định đã diễn ra recreation.

Để thử **tiến trình bị hệ thống kết thúc trong khi app ở nền**, có thể:

1. Mở màn hình và lưu bản ghi thử.
2. Nhấn Home để app ra nền.
3. Trong môi trường debug kiểm soát, thử lệnh:

~~~bash
adb -s SERIAL shell am kill com.example.fieldnotes
~~~

4. Xác minh **PID cũ đã biến mất**; trên một số phiên bản/điều kiện, lệnh có thể không kết thúc tiến trình nếu hệ thống không coi nó có thể kill.
5. Mở lại từ launcher/Recents theo kịch bản và xác minh dữ liệu đã cam kết được khôi phục.

**com.example.fieldnotes** là package minh họa; thay bằng package thật. Lệnh **am kill** được minh họa như một cách thử với app ở nền, **không bảo đảm mọi thiết bị đều thực thi giống nhau**. Tránh dùng nó trên ứng dụng có dữ liệu quan trọng chưa sao lưu.

**Không dùng các phép thử sau như thể chúng tương đương:**

| Phép thử | Có thể giúp xác minh | Không chứng minh |
| --- | --- | --- |
| **ActivityScenario.recreate()** | Recreation Activity trong test; quan sát UI/state khi tạo lại. | Toàn bộ quy trình process death thực do OS. |
| **Xoay máy** | Configuration change và khả năng khôi phục với cấu hình hiện tại. | Tất cả trạng thái khi app bị kill. |
| **Developer option “Don't keep activities”** | Những trường hợp Activity bị destroy khi rời màn hình. | Process death hay xử lý công việc nền trong mọi tình huống. |
| **adb shell am kill** | Thử kết thúc một tiến trình có thể kill khi ở nền nếu hệ thống cho phép. | Đường đi giống force stop hoặc áp lực bộ nhớ trên mọi phiên bản. |
| **adb shell am force-stop** | Kiểm tra app sau trạng thái force-stop khi phù hợp. | Hành vi giống OS tự thu hồi process; lịch công việc có thể chịu ảnh hưởng khác. |
| **Xóa dữ liệu ứng dụng** | Cài đặt ban đầu/số liệu sau reset. | Khả năng khôi phục một bản ghi đã lưu trước đó, vì chính dữ liệu đó đã bị xóa. |

**Cần ghi chính xác điều kiện thử** thay vì ghi chung chung “đã kill app và vẫn chạy”. Với Android/iOS, đây là ranh giới quan trọng khi đánh giá tính năng offline và tác vụ nền.

### 7.3. Android Studio Memory Profiler

Để phân tích leak:

1. Gắn profiler vào process ứng dụng và xác định **baseline** sau khi app ổn định.
2. Mở và đóng màn hình nghi ngờ một số lần, chẳng hạn **5–10 vòng** trong môi trường thử, ghi rõ số vòng.
3. Quan sát **heap usage, allocation pattern** và số instance có khả năng bị giữ.
4. Thu **heap dump** khi phù hợp; so sánh retained objects và phân tích **references/GC roots**.
5. Xem liệu **Activity/Fragment/view đã kết thúc** còn được giữ bởi singleton, listener, coroutine hay adapter hay không.
6. Thay đổi một nguyên nhân, chạy lại kịch bản tương tự và so sánh.

Chỉ số heap có thể dao động theo hoạt động GC, bộ nhớ native, bitmap, cache và cách runtime cấp phát. Một đường biểu diễn tăng tạm thời không đủ kết luận leak. **Memory Profiler giúp nêu bằng chứng**, không thay thế việc hiểu owner của mỗi đối tượng.

### 7.4. LeakCanary

**LeakCanary** là công cụ hỗ trợ phát hiện object bị giữ ngoài lifetime kỳ vọng, thường dùng ở **bản debug** nếu phù hợp với dự án. Nó có thể cung cấp **leak trace** để lần theo chuỗi tham chiếu.

Ví dụ cách đọc kết quả giả định:

~~~text
GC Root
  -> AppSingleton.listenerRegistry
  -> callback
  -> ReportActivity (đã destroy)
  -> decorView / view hierarchy
~~~

Đường tham chiếu gợi ý rằng listener registry giữ callback, callback giữ Activity, từ đó giữ cây view. Cách xử lý không phải “gọi System.gc()”, mà là **đăng ký/hủy listener theo lifetime** hoặc thay đổi ownership. Sau sửa, cần lặp lại kịch bản và xác minh trace không còn xuất hiện trong điều kiện tương đương.

LeakCanary là công cụ bổ trợ, không phải một bước tự động chứng minh ứng dụng không có leak. Cần kiểm tra phiên bản/dependency và chính sách sử dụng của dự án, tránh chèn công cụ debug hoặc dữ liệu heap nhạy cảm vào bản phát hành công khai mà không kiểm soát.

### 7.5. Kiểm tra hệ quả của leak và duplicate

Ngoài heap, nên quan sát:

- **Số callback/collector đang hoạt động** sau nhiều lần tạo view.
- **Số request mạng** theo một lần thao tác và **requestId** do client tạo.
- **WorkManager state/ID**, số lần attempt và kết quả trả về.
- **Số bản ghi server** được tạo cho một biên bản/version khi có retry.
- **Độ trễ UI, jank**, crash liên quan bộ nhớ hoặc ANR sau sử dụng kéo dài.
- **Dữ liệu có thể khôi phục** sau khi tiến trình bị kết thúc trong điều kiện kiểm thử.

Không dùng việc “số call tới API là 2” để lập tức kết luận “có hai collector”: một call có thể là retry mạng hợp lệ. Phải so requestId, operation/version, worker attempt và các sự kiện đã được log để truy ngược nguyên nhân.

## 8. Quy trình chẩn đoán có thể lặp lại

Khi một lỗi có vẻ “chỉ xảy ra thỉnh thoảng”, việc đầu tiên không phải thêm nhiều workaround. Hãy thiết kế **thí nghiệm nhỏ** để kiểm tra một giả thuyết cụ thể, ghi bằng chứng và so sánh trước/sau.

### 8.1. Cây quyết định

~~~mermaid
flowchart TD
    A["Có lỗi sau thao tác vòng đời"] --> B{"Triệu chứng chính?"}
    B -->|Mất state| C["Phân loại UI tạm / ViewModel / dữ liệu bền vững"]
    B -->|Chạy trùng| D["Đếm subscriptions, click, requestId và Work IDs"]
    B -->|Tăng RAM| E["Profiler, heap dump, retained objects"]
    C --> F{"Có tái hiện ở config change hay process death?"}
    F --> G["Chọn saved state / repository đúng phạm vi"]
    D --> H{"Collector trùng hay retry hợp lệ?"}
    H --> I["Sửa lifecycle owner / effect / unique work / idempotency"]
    E --> J{"Có đường tham chiếu giữ object cũ?"}
    J --> K["Sửa ownership, cleanup hoặc xử lý cache/bitmap"]
    G --> L["Lặp lại điều kiện thử và kiểm tra hồi quy"]
    I --> L
    K --> L
~~~

### 8.2. Sáu bước điều tra

1. **Mô tả lỗi có điều kiện**: thiết bị/Android API level, build Debug hay Release, màn hình, trạng thái mạng, quyền, thao tác gây lỗi, tần suất.
2. **Phân loại vòng đời**: Activity recreation, Fragment view recreation, navigation, process death, force stop hay WorkManager retry. Không ghi chung “app restart”.
3. **Khoanh chủ sở hữu**: state thuộc Composable, Fragment view, ViewModel, repository hay database? Job/listener thuộc scope nào?
4. **Thu bằng chứng**: lifecycle callbacks, instance ID, requestId/version, worker attempt, heap trace hoặc bản ghi database.
5. **Sửa đúng một lớp có nguyên nhân**: chẳng hạn đổi sang viewLifecycleOwner, thêm transaction lưu, tháo listener, hoặc thiết kế requestId ổn định.
6. **Xác minh và kiểm thử hồi quy**: lặp lại cùng thí nghiệm, sau đó thêm các biến thể nền tảng như xoay máy, đi nền và mạng chập chờn.

### 8.3. Ví dụ phân tích log “Gửi hai lần”

Log giả định đã được đơn giản hóa và bỏ thông tin nhạy cảm:

~~~text
10:00:01.120  UI click: send R-101 version=3
10:00:01.130  Queue saved: requestId=req-R101-v3
10:00:01.180  Worker id=W-1 attempt=0
10:00:02.300  HTTP requestId=req-R101-v3 timeout
10:00:08.420  Worker id=W-1 attempt=1
10:00:08.500  HTTP requestId=req-R101-v3 success
~~~

Đây **chưa phải bằng chứng collector bị đăng ký trùng**. Hai request có cùng requestId vì lần đầu timeout rồi worker retry. Điều cần kiểm tra là server có xử lý idempotency hay không, trạng thái database có khớp kết quả và retry policy có đúng không.

So sánh với:

~~~text
10:00:01.120  UI click: send R-101 version=3
10:00:01.130  Fragment observer#1 enqueues requestId=req-A
10:00:01.131  Fragment observer#2 enqueues requestId=req-B
10:00:01.180  Worker id=W-1 attempt=0
10:00:01.182  Worker id=W-2 attempt=0
~~~

Hai observer sinh hai request IDs độc lập cho **cùng một thao tác** khiến phải kiểm tra **đăng ký collector trùng**, việc tạo work ở nhiều nơi và cơ chế claim/unique work. Sau sửa, một sự kiện Save nên tạo **một ý định nghiệp vụ bền vững**; nếu có retry, nó tiếp tục dùng mã định danh ổn định theo quy tắc sản phẩm.

### 8.4. Khi sửa một lỗi lại tạo lỗi khác

| Cách sửa vội | Tác dụng nhìn thấy trước mắt | Rủi ro về sau |
| --- | --- | --- |
| Đặt biến global **alreadySaved = true** trong process. | Có thể chặn lặp một lần. | Mất trạng thái sau process death, dễ chặn nhầm phiên bản khác. |
| Đổi mọi collector thành **collectLatest**. | Hủy xử lý trước khi giá trị mới đến. | Không giải quyết số lượng collector; nếu side effect đã gửi API thì không thể “thu hồi” request chỉ bằng hủy collector. |
| Chỉ disable nút khi loading. | Người dùng khó bấm nhanh hai lần. | Retry/network hoặc nhiều worker vẫn có thể tạo request trùng. |
| Dùng **GlobalScope** để tránh job bị hủy. | Một số tác vụ tiếp tục chạy sau khi rời màn hình. | Leak và kết quả ghi vào UI cũ; không bền vững qua process death. |
| Đặt mọi dữ liệu trong SavedStateHandle. | Một số trường được khôi phục sau recreation. | Bundle lớn, dữ liệu lỗi thời, mất dữ liệu trong trường hợp không được khôi phục. |
| Giữ **Activity Context** trong singleton “để khỏi mất”. | Truy cập được Activity cũ. | Memory leak và thao tác trên màn hình không còn hiện. |
| Gọi **System.gc()** khi đóng màn hình. | Đôi khi heap giảm tạm. | Không giải quyết đường tham chiếu giữ object, có thể làm giảm hiệu năng. |

## 9. Thiết kế phép kiểm thử hồi quy

Một bài sửa lifecycle chỉ được coi là có cơ sở khi kiểm tra **điều kiện ban đầu**, **tác động vòng đời** và **kết quả thực tế**.

### 9.1. Ma trận kiểm thử chính

| Mã | Kịch bản | Thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| **L01** | Xoay màn hình khi đang tìm kiếm. | Nhập từ khóa ngắn, xoay hai lần. | Text/bộ lọc cần lưu được khôi phục theo đặc tả, UI không bị reset vô cớ. |
| **L02** | Tạo lại Activity. | Dùng ActivityScenario.recreate() ở môi trường test. | State dùng ViewModel/saved state phù hợp; không tạo hai collector đồng thời. |
| **L03** | Fragment view bị hủy/tạo lại. | Điều hướng qua lại hoặc thao tác lifecycle cho Fragment. | Không truy cập ViewBinding cũ; listener thuộc view cũ được giải phóng. |
| **L04** | App bị hệ thống thu hồi tiến trình. | Đưa app nền, dùng công cụ thử phù hợp và xác minh PID thay đổi. | Biên bản đã commit còn tồn tại; màn hình có thể tải lại từ repository. |
| **L05** | Mất mạng khi lưu. | Tắt kết nối thật, lưu biên bản. | Có thể lưu local; UI báo “Chờ đồng bộ” đúng thời điểm, không mất ảnh. |
| **L06** | Gửi rồi timeout. | Giả lập server đã nhận nhưng response client bị mất. | Retry dùng cùng requestId; không tạo biên bản trùng trên server. |
| **L07** | Bấm Gửi liên tiếp. | Bấm nhanh hai lần hoặc phát hai event UI gần nhau. | Một ý định gửi theo business rule; có cơ chế bảo vệ ở repository/server. |
| **L08** | Recomposition nhiều lần. | Thay đổi state của Compose/di chuyển giữa màn hình. | Không phát thêm request chỉ vì recomposition. |
| **L09** | Dừng và tiếp tục collector. | Chuyển app ra nền rồi quay lại nhiều vòng. | Không có nhiều collector đồng thời; UI đọc state hiện tại. |
| **L10** | Memory leak sau mở/đóng màn hình. | Lặp 5–10 lần mở/đóng màn hình có ảnh. | Activity/Fragment view cũ không bị giữ ngoài lifetime; retained heap ổn định khi có điều kiện GC tương đương. |
| **L11** | Quyền camera bị từ chối/thu hồi. | Từ chối, đổi quyền trong Settings rồi quay lại. | Không crash; màn hình phản ánh quyền mới, resource camera được giải phóng phù hợp. |
| **L12** | App không có Activity đang hiển thị. | Chạy thử sync trong điều kiện nền tảng cho phép. | Worker dùng repository và dữ liệu bền vững, không cần tham chiếu Activity. |

**Không sử dụng một con số “RAM phải bằng 0 sau khi đóng màn hình”** làm điều kiện đạt. Runtime có cache và GC. Đối với memory leak, kỳ vọng hợp lý là **object cần giải phóng không còn đường giữ không mong muốn** và xu hướng retained memory không tăng không kiểm soát theo mỗi vòng thử.

### 9.2. Unit test cho saved state và dữ liệu nghiệp vụ

Một kế hoạch unit/integration test có thể gồm:

1. **SavedStateHandle:** đặt reportId, tái tạo ViewModel với giá trị đã khôi phục mô phỏng; xác minh repository được truy vấn bằng ID đúng.
2. **Repository:** khi transaction thành công, biên bản có thể đọc lại bằng DAO; khi transaction thất bại, không đánh dấu SAVED_LOCALLY.
3. **ViewModel:** nhận trạng thái từ repository và tạo UI state phù hợp, không phụ thuộc Activity Context.
4. **Sync use case:** với requestId cũ bị retry, không tạo yêu cầu nghiệp vụ mới; callback version 3 không đánh dấu version 4 đã được đồng bộ.
5. **Worker:** nếu mạng lỗi, trả kết quả retry theo chính sách; nếu dữ liệu vĩnh viễn không hợp lệ, xử lý theo nhánh lỗi xác định, không báo success giả.

**Không thể chứng minh process death chỉ bằng cách khởi tạo ViewModel mới trong unit test.** Unit test xác minh logic tái tạo; integration/device test phải kiểm tra khả năng khôi phục trong điều kiện hệ điều hành thực.

### 9.3. UI test về recreation

Trong các trường hợp phù hợp, **ActivityScenario.recreate()** hoặc công cụ UI testing có thể giúp xác minh một Activity được tái tạo và UI trở lại trạng thái đúng.

Giả mã kịch bản:

~~~text
launchActivity(ReportEditor)
typeNote("Kiểm tra van A-17")
rotateOrRecreateActivity()
assertVisibleNote("Kiểm tra van A-17")
save()
assertLocalDatabaseContainsReport()
~~~

Đây là **giả mã kiểm thử**, không phải cú pháp của một framework cụ thể. Với Compose, AndroidX Test và Espresso, API để nhập liệu/assert khác nhau. Khi kiểm tra lưu cục bộ, dùng tầng dữ liệu thực hoặc môi trường thử rõ ràng; không chỉ xác minh một label “Lưu thành công” được cập nhật.

### 9.4. Kiểm thử WorkManager và môi trường mạng

Trong unit/integration test, có thể dùng các tiện ích WorkManager test phù hợp để kiểm tra logic worker và constraints. Nhưng độ trễ thật của OS (Doze, app standby, network, background restrictions) cần thử trên thiết bị/phiên bản Android mục tiêu.

Một kết quả test worker **Result.success()** không chứng minh máy chủ không tạo request trùng. Cần có **integration test với server hoặc mock server có lưu trạng thái idempotency**, cố tình tạo timeout sau khi server ghi và xác minh kết quả vẫn nhất quán.

### 9.5. Build Debug và Release có thể khác

Leak, race và callback lặp có thể thay đổi mức độ khi chạy **Release** do tối ưu hóa, timing, logging và tính năng nền tảng. Không nên dựa vào breakpoint để kết luận không có race condition, vì pause tại debugger thay đổi thứ tự thực thi. Với lỗi chỉ xuất hiện khi chạy lâu/ở nền, thử **bản phù hợp không attach debugger** và ghi rõ điều kiện phát hiện.

## 10. Trường hợp dùng Flutter, React Native hoặc KMP

Ứng dụng đa nền tảng không tự miễn nhiễm với Android lifecycle. Dù UI viết bằng Dart hoặc JavaScript, Android vẫn quản lý **Activity/Fragment, tiến trình, permission, camera, background jobs và bộ nhớ native**.

| Công nghệ | Điểm dễ gặp lỗi | Nguyên tắc kiểm tra |
| --- | --- | --- |
| **Flutter** | Native plugin giữ Activity quá lâu, stream subscription không hủy, callback từ platform channel đến khi Widget đã dispose, ảnh lớn. | Kiểm tra lifecycle của Widget/Dart subscription **và** Activity/plugin Android; native plugin có cơ chế attach/detach phù hợp nếu cần. |
| **React Native** | Event listener đăng ký lặp, effect thiếu cleanup, callback native module tới JS sau khi màn hình unmount, bridge/module giữ Activity cũ. | Kiểm tra useEffect cleanup, AppState, lifecycle của native module và cách lưu bền vững ở native/storage. |
| **Kotlin Multiplatform** | Shared repository Flow có nhiều collector, Android ViewModel giữ context sai, job dùng sai coroutine scope. | Dữ liệu chung có owner rõ; Android adapter dùng lifecycle-aware collection, xử lý cancellation và process death. |
| **Hybrid/WebView** | JavaScript listener/cầu nối gọi lặp, WebView/Activity cũ được giữ bởi singleton, trạng thái chỉ nằm trong web runtime. | Kiểm tra cả JS lifecycle và Android WebView/activity lifecycle; lưu dữ liệu quan trọng ngoài runtime UI. |

Không thể khẳng định “framework A luôn leak hơn framework B” chỉ từ một ví dụ. Hãy đo **đúng đường code và phiên bản plugin đang dùng**, đặc biệt ở camera, media, Bluetooth, mạng nền và quyền truy cập. Khi plugin dùng Android SDK gốc, lỗi ownership có thể xuất hiện ở tầng native dù phần giao diện đa nền tảng không có code giữ Activity trực tiếp.

## 11. Bài tập thực hành: điều tra ba lỗi trong FieldNotes

**Bối cảnh giả định:** Một nhóm phát triển ứng dụng Android FieldNotes bằng Kotlin, dùng một Activity chứa màn hình Compose và một Fragment cũ có ViewBinding cho chức năng chọn ảnh. Biên bản **R-101** có **a.jpg** và **b.jpg** đã được lưu cục bộ, đang **QUEUED** chờ gửi lên server. Ứng dụng có một repository dùng Room và một worker để đồng bộ; những phần này hiện đang có lỗi cần chẩn đoán.

Nhóm nhận ba báo cáo:

1. Người dùng nhập ghi chú **“Bơm có tiếng ồn”**; khi xoay điện thoại, ghi chú bị xóa. Nếu vừa nhấn Lưu rồi thoát app, đôi khi UI vẫn nói “Đã lưu” nhưng biên bản không có trong database.
2. Người dùng bấm **Gửi** một lần, đôi lúc server thấy **hai yêu cầu tạo biên bản**; tình huống xảy ra nhiều hơn sau khi đi vào/ra màn hình hoặc khi mạng phục hồi.
3. Sau khi mở và đóng màn hình chọn ảnh nhiều lần, RAM có xu hướng tăng; heap dump cho thấy **ReportPhotoFragment** và một số view cũ còn được tham chiếu từ listener registry.

Đây là dữ liệu của **một tình huống thực hành**; các báo cáo chưa đủ để khẳng định nguyên nhân cuối cùng. Hãy lập kế hoạch thu bằng chứng rồi mới sửa.

### 11.1. Nhiệm vụ A — Phân tầng state

Với các giá trị dưới đây, chỉ rõ **owner**, nơi khôi phục khi configuration change, nơi khôi phục khi process death và hành động khi ghi thất bại:

| Dữ liệu | Owner/khôi phục do người học đề xuất |
| --- | --- |
| Nội dung ô tìm kiếm danh sách. | ? |
| Chuỗi ghi chú đang nhập, chưa được người dùng xác nhận lưu. | ? |
| ID biên bản hiện đang mở. | ? |
| Hai ảnh a.jpg, b.jpg và URI bền vững của chúng. | ? |
| Trạng thái QUEUED/SYNCED và mã requestId. | ? |
| Loading indicator trong khi gọi saveLocally(). | ? |
| Vị trí cuộn của một danh sách. | ? |

Nêu rõ **vì sao ViewModel và SavedStateHandle không thể thay thế Room/tệp** cho ảnh và hàng đợi đồng bộ.

### 11.2. Nhiệm vụ B — Tìm duplicate

Một Fragment có đoạn mã:

~~~kotlin
override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
    super.onViewCreated(view, savedInstanceState)

    lifecycleScope.launch {
        viewModel.sendEvents.collect {
            scheduleUpload()
        }
    }
}
~~~

Hãy trả lời:

1. Nếu vòng đời view ngắn hơn vòng đời Fragment, điều gì có thể xảy ra với các collector sau nhiều lần tạo view?
2. Có nên đưa **scheduleUpload()** vào mọi lần collect một state hay không? Nếu không, cơ chế nào nên sở hữu việc enqueue?
3. Khi WorkManager retry vì timeout, làm thế nào phân biệt retry hợp lệ với hai công việc khác nhau cùng gửi?
4. Nếu server đã tạo R-101 nhưng response bị mất, cần hợp đồng idempotency nào để không tạo bản ghi trùng?

Viết lại thiết kế sao cho màn hình **chỉ quan sát trạng thái**, còn repository/scheduler quản lý hàng đợi bền vững và worker gửi theo requestId ổn định.

### 11.3. Nhiệm vụ C — Tìm leak

Heap trace giả định:

~~~text
GC Root
  -> Application singleton
  -> PhotoListenerRegistry
  -> callback
  -> ReportPhotoFragment
  -> old ViewBinding
  -> old ImageView
~~~

Hãy giải thích đường tham chiếu nào đang giữ Fragment/view cũ, đề xuất nơi **đăng ký/hủy listener** và cách đặt/cắt tham chiếu ViewBinding. Đưa ra ít nhất hai cách xác minh sau sửa, trong đó một cách phải dựa trên **Memory Profiler/heap dump hoặc LeakCanary** và một cách dựa trên **lặp thao tác mở/đóng màn hình**.

### 11.4. Nhiệm vụ D — Ma trận kiểm thử

Thiết kế tối thiểu **8 ca kiểm thử** thuộc các nhóm:

- Xoay máy và tạo lại Activity.
- Process death có điều kiện, đối chiếu PID và dữ liệu lưu.
- Fragment view bị phá hủy rồi tạo lại.
- Một lần nhấn Gửi nhưng mạng timeout.
- Hai thao tác gửi sát nhau.
- WorkManager được hoãn rồi retry.
- Màn hình chọn ảnh được mở/đóng nhiều lần.
- Camera bị từ chối quyền và ứng dụng quay lại từ Settings.

Với mỗi ca, nêu **trạng thái ban đầu, thao tác, quan sát cần thu và tiêu chí PASS/FAIL**. Ghi rõ ca nào là unit test, ca nào cần instrumentation/device test, ca nào cần server giả lập xử lý idempotency.

### 11.5. Gợi ý tự đối chiếu

Một thiết kế có cơ sở thường gồm:

- **State nhỏ cần khôi phục UI** nằm trong rememberSaveable/SavedStateHandle khi phù hợp; dữ liệu nghiệp vụ cam kết được lưu trong Room/tệp. Không báo “Đã lưu” chỉ vì gọi hàm save.
- **ViewModel** giữ dữ liệu/trạng thái có thể quan sát và không giữ Activity, Fragment, ViewBinding. Màn hình thu thập state theo lifecycle tương ứng.
- **Fragment collector cập nhật view** gắn với **viewLifecycleOwner** và dùng repeatOnLifecycle khi cần; listener có cặp đăng ký/hủy.
- **Tác vụ gửi** được tạo từ một ý định nghiệp vụ bền vững, có unique scheduling/claim phù hợp; worker đọc hàng đợi, server có chính sách idempotency. Retry dùng requestId ổn định cho cùng version.
- **Memory leak** được phân tích qua đường tới GC root; sau sửa cần xác minh object cũ được giải phóng theo lifetime mong muốn, không chỉ thấy RAM giảm tạm thời.
- **Process death** và **force stop** được báo cáo như hai điều kiện riêng, không đánh đồng.

Không tự điền “đã kiểm thử thành công trên thiết bị thật” nếu mới lập kế hoạch hoặc chỉ chạy mock. Kết quả phải dựa trên bằng chứng tương ứng.

## 12. Checklist chẩn đoán trước khi đóng lỗi

- [ ] Báo cáo có **bước tái hiện**, thiết bị, phiên bản Android, build, mạng, quyền và loại lifecycle event.
- [ ] Đã phân biệt **configuration change, navigation, process death, force stop** và trạng thái Activity/Fragment view.
- [ ] Mỗi loại state có nguồn sự thật và chiến lược khôi phục rõ ràng; không lưu ảnh lớn trong Bundle/SavedStateHandle.
- [ ] ViewModel không giữ Activity/ViewBinding; state cần bền vững được lưu trong repository/database/tệp.
- [ ] Chỉ hiển thị **đã lưu trên thiết bị** sau khi thao tác ghi bền vững thành công.
- [ ] Collector/callback thuộc đúng lifecycle owner; không còn nhiều đăng ký hoạt động cùng lúc ngoài thiết kế.
- [ ] Side effect Compose dùng đúng key/effect và không gọi API trực tiếp trong body khi recomposition.
- [ ] Đã phân biệt **state replay** với **one-time command**; không điều hướng hoặc enqueue lặp chỉ vì collector bắt đầu lại.
- [ ] WorkManager được enqueue theo chính sách phù hợp, có trạng thái pending bền vững và không phụ thuộc Activity.
- [ ] Các request có **reportId/version/requestId** phù hợp; server xử lý idempotency và response cũ không ghi đè bản mới.
- [ ] Listener, adapter, receiver, subscription, coroutine hoặc resource camera được giải phóng tại đúng lifetime.
- [ ] Leak được phân tích bằng **retained objects và đường tham chiếu**, không suy ra chỉ từ một phép đo RAM.
- [ ] Có kiểm thử **xoay màn hình, background/foreground, process recreation, offline/retry và nhiều phiên mở/đóng màn hình**.
- [ ] Đã so sánh trước/sau sửa theo cùng kịch bản và lưu bằng chứng từ Logcat, database, worker hoặc heap.
- [ ] Đã kiểm tra những chức năng liên quan permission, ảnh, bộ nhớ và background trên thiết bị Android thật.
- [ ] Log/heap dump được bảo vệ và loại bỏ dữ liệu người dùng không cần thiết trước khi chia sẻ.

## 13. Tài liệu tham khảo

Ưu tiên tài liệu chính thức và đối chiếu theo **phiên bản Android, AndroidX, Kotlin và công cụ build** của dự án:

- [Android Developers – The activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle): trạng thái Activity và các callback vòng đời.
- [Android Developers – Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle): khác biệt giữa vòng đời Fragment và vòng đời view.
- [Android Developers – Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): lựa chọn saved instance state, ViewModel và lưu trữ.
- [Android Developers – ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): phạm vi và vòng đời ViewModel.
- [Android Developers – SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): khôi phục trạng thái nhỏ sau khi tiến trình được tái tạo trong điều kiện phù hợp.
- [Android Developers – State in Compose](https://developer.android.com/develop/ui/compose/state) và [Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving): remember, rememberSaveable và state holder.
- [Android Developers – Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects): LaunchedEffect, DisposableEffect và các effect khác.
- [Android Developers – StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): hành vi replay và quan sát trạng thái.
- [Android Developers – WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): yêu cầu công việc bền vững và điều kiện lập lịch.
- [Android Developers – Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work và các chính sách quản lý.
- [Android Developers – Memory Profiler](https://developer.android.com/studio/profile/memory-profiler): phân tích cấp phát, heap và retained objects.
- [LeakCanary Documentation](https://square.github.io/leakcanary/): công cụ debug để tìm các đối tượng Android bị giữ ngoài lifecycle mong muốn.
- [Android Developers – Guide to app architecture](https://developer.android.com/topic/architecture): phân tách UI, domain và data; single source of truth.

**Kết luận:** Ba lỗi thường gặp có ba câu hỏi chẩn đoán khác nhau: **state nào cần khôi phục sau sự kiện vòng đời?**, **ai sở hữu một lần thực thi nghiệp vụ?**, và **đối tượng nào đang giữ tài nguyên quá lâu?** Trên Android, ViewModel/SavedStateHandle giúp quản lý một phần trạng thái màn hình, lifecycle-aware collection giúp giới hạn observer, WorkManager và idempotency giúp quản lý retry, còn profiler/heap trace giúp tìm memory leak. Nhưng với biên bản, ảnh và hàng đợi ngoại tuyến, **repository cùng lưu trữ bền vững vẫn là nguồn sự thật** bất kể Activity hoặc tiến trình có còn sống hay không.
