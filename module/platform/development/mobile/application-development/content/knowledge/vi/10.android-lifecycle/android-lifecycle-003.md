# Xử lý configuration change và tái tạo giao diện

Khi người dùng xoay điện thoại, đổi sang chế độ tối, tăng kích thước chữ hoặc thay ngôn ngữ, hệ điều hành Android có thể thay đổi **configuration** của ứng dụng. Theo cơ chế mặc định với nhiều thay đổi cấu hình, Android sẽ hủy **Activity instance** hiện tại và tạo một instance mới để giao diện có thể nạp lại tài nguyên và bố cục phù hợp. Nếu dữ liệu chỉ được giữ trong biến của Activity, người dùng có thể mất nội dung đang nhập; nếu màn hình tải dữ liệu mỗi lần tạo mới mà không có chiến lược phù hợp, ứng dụng có thể gọi API lặp lại.

Một ứng dụng di động tốt phải phân biệt **giao diện được dựng lại** với **dữ liệu nghiệp vụ cần bảo toàn**. Dữ liệu đã xác nhận lưu một phiếu kiểm kê phải tồn tại sau khi ứng dụng mở lại, không chỉ sống qua một lần xoay màn hình. Trạng thái như tab đang chọn hoặc nội dung ô nhập chưa lưu lại có yêu cầu khác. Không phải cơ chế lưu trạng thái nào cũng có cùng giới hạn.

Bài thuộc chương **Vòng đời Android** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, quản lý vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Trọng tâm ở đây là **configuration change và tái tạo giao diện Android**; các nguyên tắc bảo toàn dữ liệu cũng hữu ích khi làm việc với SwiftUI, Flutter hoặc React Native, nhưng API vòng đời của từng nền tảng không tương đương trực tiếp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Kể tên các thay đổi cấu hình thường gặp và mô tả vì sao Activity có thể được tạo lại.
2. Phân biệt **recomposition**, **recreation do configuration change**, **process death** và **thoát màn hình có chủ đích**.
3. Chọn đúng nơi lưu **UI state ngắn hạn**, **trạng thái của màn hình** và **dữ liệu nghiệp vụ bền vững**.
4. Áp dụng **ViewModel**, **SavedStateHandle**, **onSaveInstanceState** và **rememberSaveable** đúng phạm vi.
5. Thiết kế UI theo resource qualifier, hướng màn hình và kích thước cửa sổ mà không mất trạng thái.
6. Tránh gọi mạng trùng lặp, đăng ký listener nhiều lần hoặc làm rò rỉ Activity khi tái tạo.
7. Viết kế hoạch kiểm thử cho xoay màn hình, đổi locale, night mode, multi-window, tiến trình bị kết thúc và lưu trữ ngoại tuyến.

## 2. Configuration là gì và khi nào thay đổi?

Android biểu diễn nhiều đặc điểm môi trường bằng đối tượng **Configuration**, liên quan đến tài nguyên, giao diện và cách hệ thống tổ chức cửa sổ. Một vài thay đổi thường gặp:

| Thay đổi | Ví dụ | Ảnh hưởng có thể thấy |
|---|---|---|
| **Orientation** | Portrait → landscape | Bố cục cần thích ứng với không gian ngang/dọc |
| **Screen/window size** | Xoay máy, mở split-screen, thay kích thước cửa sổ | Các ngưỡng chiều rộng, chiều cao và bố cục có thể thay đổi |
| **Locale / ngôn ngữ** | Tiếng Anh → tiếng Việt | Cần nạp lại chuỗi, định dạng, bố cục có nhãn dài |
| **UI mode** | Light → dark | Màu/theme/drawable có thể thay đổi |
| **Font scale** | Tăng cỡ chữ trong Settings | Chữ chiếm nhiều không gian hơn, cần kiểm tra cắt chữ |
| **Density/display** | Thay cấu hình hiển thị hoặc chuyển môi trường hỗ trợ | Kích thước logic, tài nguyên ảnh và layout có thể đổi |
| **Layout direction** | LTR ↔ RTL | Hướng bố cục và một số icon/điều hướng cần thích ứng |
| **Keyboard/navigation configuration** | Bàn phím vật lý hoặc thiết bị nhập khác | Một số resource/điều khiển cần phản ứng |

Danh sách không phải toàn bộ các trường của Configuration. Không phải mọi thay đổi trên mọi thiết bị đều **bắt buộc tạo lại Activity**: kết quả phụ thuộc chính sách Android, các thay đổi cụ thể, cấu hình manifest, loại cửa sổ và cách ứng dụng xử lý. Vì vậy, không nên ghi tiêu chí kiểm thử theo dạng “xoay màn hình luôn gọi onDestroy” mà không kiểm tra ngữ cảnh.

### 2.1. Thay đổi cấu hình liên quan đến resource qualifier

Android cho phép tạo các biến thể resource để giao diện phù hợp cấu hình:

~~~text
res/
  values/
    strings.xml
    colors.xml
    dimens.xml
  values-vi/
    strings.xml
  values-night/
    colors.xml
  values-sw600dp/
    dimens.xml
  layout/
    activity_inspection.xml
  layout-sw600dp/
    activity_inspection.xml
~~~

Ví dụ, cùng một **R.string.inspection_title** có thể hiển thị tiếng Việt hoặc tiếng Anh; cùng một layout có thể dùng khoảng cách khác trên vùng hiển thị rộng. Khi Activity được tạo lại với configuration mới, hệ thống sẽ chọn tài nguyên thích hợp. Nếu Activity được giữ lại và ứng dụng tự xử lý cấu hình, nhà phát triển chịu trách nhiệm cập nhật UI tương ứng.

**Resource phù hợp không tự giữ lại dữ liệu người dùng.** Một EditText thuộc bố cục mới vẫn cần được phục hồi nội dung nếu nội dung không được hệ thống tự khôi phục hoặc đã được ứng dụng quản lý riêng.

### 2.2. Kích thước thiết bị khác kích thước cửa sổ

Một tablet có thể mở ứng dụng trong cửa sổ hẹp; một điện thoại gập có thể thay đổi kích thước vùng hiển thị khi mở/gập. Không nên dựa duy nhất vào tên thiết bị, orientation hoặc một giá trị chiều rộng lấy một lần khi app khởi động.

Khi thay đổi giao diện dựa trên không gian có sẵn:

- Với View/XML có thể dùng **layout-sw600dp**, **layout-w600dp**, **values-sw600dp** hoặc giải pháp thích ứng thích hợp.
- Với Compose có thể đo vùng bố cục hiện tại, dùng window size class khi phù hợp hoặc API bố cục thích ứng theo thành phần.
- Với cả hai, cần kiểm thử thay đổi kích thước **khi người dùng đang nhập dữ liệu**.

Mốc 600 dp thường được dùng làm ví dụ ngưỡng bố cục rộng, nhưng không phải quy tắc bắt buộc cho mọi màn hình; chọn ngưỡng theo không gian thực và nội dung.

## 3. Activity recreation diễn ra như thế nào?

Với những configuration change mà ứng dụng không tự khai báo xử lý, Android thường hủy Activity hiện có rồi tạo Activity mới.

~~~mermaid
flowchart TD
    A["Activity A đang hiển thị"] --> B["Configuration thay đổi"]
    B --> C["A được đưa qua các callback tạm dừng/dừng"]
    C --> D["Trạng thái saveable được hệ thống lưu khi thích hợp"]
    D --> E["Activity A bị hủy"]
    E --> F["Activity B mới được tạo"]
    F --> G["Nạp resource theo configuration mới"]
    G --> H["Khôi phục state từ các cơ chế phù hợp"]
    H --> I["UI hiển thị và tiếp tục tương tác"]
~~~

Các callback liên quan thường là **onPause**, **onStop**, **onDestroy**, rồi ở Activity mới là **onCreate**, **onStart**, **onResume**. Có thể có callback lưu/khôi phục state như **onSaveInstanceState** và **onRestoreInstanceState**. Thời điểm tương đối giữa onSaveInstanceState và onStop không nên bị giả định cố định trên mọi phiên bản Android; chỉ nên dựa vào hợp đồng API.

Trong một lượt recreation điển hình:

- **Activity instance cũ** không còn là đối tượng UI hiện hành.
- View tree của Activity cũ được thay bằng view tree của instance mới.
- Các biến thành viên thông thường trong Activity mới nhận giá trị khởi tạo mới.
- **ViewModel** gắn với một ViewModelStoreOwner có thể được giữ qua recreation do configuration change; dữ liệu trong ViewModel không phải được lưu vào Bundle một cách tự động.
- **Saved state** có thể được cung cấp cho Activity/fragment/Compose để phục hồi những giá trị nhỏ đã được ghi nhận đúng thời điểm.
- **Repository/persistent storage** là nơi phù hợp với dữ liệu nghiệp vụ đã xác nhận cần tồn tại lâu dài.

Cần phân biệt việc “Activity được hủy do rotation” với việc “app process bị hệ thống kết thúc”. Khi process không còn, đối tượng ViewModel trong RAM cũng không còn.

### 3.1. Log callback để quan sát

Ví dụ Activity tối giản:

~~~kotlin
class InspectionActivity : AppCompatActivity() {
    private val tag = "InspectionLifecycle"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Log.d(tag, "onCreate, restored=" + (savedInstanceState != null))
        setContentView(R.layout.activity_inspection)
    }

    override fun onStart() {
        super.onStart()
        Log.d(tag, "onStart")
    }

    override fun onResume() {
        super.onResume()
        Log.d(tag, "onResume")
    }

    override fun onPause() {
        Log.d(tag, "onPause")
        super.onPause()
    }

    override fun onStop() {
        Log.d(tag, "onStop")
        super.onStop()
    }

    override fun onDestroy() {
        Log.d(tag, "onDestroy, changingConfig=" + isChangingConfigurations)
        super.onDestroy()
    }
}
~~~

Đây là ví dụ quan sát lifecycle, không phải mẫu bắt buộc về thứ tự gọi super trong mọi callback. **isChangingConfigurations** hỗ trợ nhận biết một số trường hợp Activity bị hủy để tái tạo do cấu hình; không phải cờ đảm bảo được chạy trong mọi sự cố. Khi hệ điều hành kết thúc tiến trình đột ngột, có thể **không có onDestroy** và không có cơ hội ghi dữ liệu lúc đó.

Vì vậy, không nên viết logic lưu phiếu quan trọng chỉ trong onDestroy.

## 4. Bốn tình huống phải tách biệt

Các cơ chế state thường bị chọn sai vì mọi thay đổi giao diện đều bị gọi chung là “màn hình tải lại”.

| Tình huống | Ví dụ | Điều gì có thể sống sót? | Điều không nên giả định |
|---|---|---|---|
| **Recomposition (Compose)** | State Compose thay đổi, composable chạy lại | Các giá trị trong remember còn trong cùng composition nếu vị trí/khóa thích hợp | Mọi remember đều sống qua Activity recreation |
| **Activity recreation** | Xoay máy, đổi UI mode hoặc locale theo cơ chế recreate | ViewModel còn theo owner, saved state có thể khôi phục, dữ liệu bền vững còn | Biến thành viên Activity cũ còn nguyên |
| **System process death** | App bị đưa nền và OS thu hồi process để giải phóng bộ nhớ | Dữ liệu đã lưu bền vững; một phần saved state nếu hệ thống đã lưu và điều kiện phục hồi phù hợp | ViewModel hoặc biến RAM còn, onDestroy chắc chắn được gọi |
| **Người dùng chủ động kết thúc luồng** | Nhấn Back thoát màn hình, app gọi finish, xóa tác vụ | Dữ liệu đã lưu bền vững theo thiết kế | Hệ thống phải phục hồi state của màn hình đã bị loại khỏi back stack |

**Force-stop** từ Settings hoặc lệnh hệ thống không tương đương hoàn toàn với system-initiated process death có khả năng restore task state. Do đó, thử nghiệm force-stop không thể thay thế kiểm thử process death.

### 4.1. Process death không phải trường hợp đặc biệt của rotation

Một phép thử chỉ xoay màn hình có thể cho kết quả rất tốt vì ViewModel được giữ. Nhưng khi Android thu hồi process, ViewModel mất. Nếu dữ liệu đang nhập chỉ ở ViewModel, ứng dụng có thể không khôi phục được phần đó, trừ khi có SavedStateHandle hoặc lưu bền vững đúng chính sách. Nếu người dùng đã bấm “Lưu trên thiết bị”, dữ liệu cần nằm trong kho bền vững như database/file, không chỉ Bundle.

### 4.2. Màn hình bị gỡ khỏi navigation back stack

Một màn hình đã được người dùng hoàn tất và loại khỏi back stack không nhất thiết phải lưu mọi state tạm của nó để lần sau tự khôi phục. Thực tế, dữ liệu nghiệp vụ quan trọng thường đã được lưu qua repository; trạng thái chọn tab, vị trí scroll hoặc biểu mẫu đang nhập có thể được reset tùy yêu cầu sản phẩm.

Vì vậy, hãy định nghĩa trước **state nào được khôi phục** khi người dùng quay lại, khi app được hệ thống phục hồi và khi người dùng chủ động bắt đầu một phiếu mới.

## 5. Phân loại state để chọn nơi lưu

### 5.1. Ba nhóm chính

**Nhóm A — UI element state ngắn hạn**

Ví dụ vị trí scroll, tab đang chọn, bộ lọc, trạng thái mở menu, nội dung text field đang nhập chưa xác nhận. Phần lớn là giá trị nhỏ; có thể sử dụng cơ chế saved state phù hợp.

**Nhóm B — Screen UI state được tính toán hoặc cần tồn tại khi UI bị tái tạo**

Ví dụ danh sách phiếu đang được tải, trạng thái loading/error, lựa chọn một phiếu, kết quả xử lý của use case. Thường được quản lý trong ViewModel và nhận dữ liệu từ repository. Khi Activity recreation, UI mới đăng ký quan sát lại.

**Nhóm C — Dữ liệu nghiệp vụ bền vững**

Ví dụ phiếu đã lưu cục bộ, outbox đồng bộ, tệp ảnh biên bản, dữ liệu tài khoản, trạng thái gửi có xác nhận. Phải lưu vào Room/database/file hoặc kho bền vững phù hợp, với kiểm tra lỗi ghi và quyền truy cập. **Không dùng ViewModel/Bundle để bảo đảm tính bền vững của dữ liệu này.**

| Dữ liệu | Hướng lưu phù hợp | Lý do |
|---|---|---|
| Vị trí cuộn một danh sách | Saveable UI state hoặc cơ chế lưu scroll của UI toolkit | Nhỏ, chỉ phục vụ trải nghiệm |
| Tab/bộ lọc đang chọn | rememberSaveable/SavedStateHandle/onSaveInstanceState theo kiến trúc | Cần khôi phục khi recreate |
| Danh sách phiếu từ kho dữ liệu | Repository + ViewModel quan sát | Có thể dựng lại từ nguồn dữ liệu |
| ID phiếu đang chỉnh sửa | Navigation argument/SavedStateHandle | Nhỏ, dùng để tải lại từ repository |
| Nội dung tiêu đề nháp chưa lưu | SavedStateHandle hoặc rememberSaveable nếu nhỏ; autosave bền vững khi cần | Trải nghiệm nhập liệu; chọn mức khôi phục dựa trên yêu cầu |
| Ảnh gốc từ camera | File/URI có quản lý vòng đời phù hợp | Dữ liệu lớn, không được đưa vào Bundle |
| Phiếu đã được báo “Đã lưu” | Room/database hoặc kho bền vững có giao dịch phù hợp | Phải sống qua process death và app restart |
| Tác vụ đồng bộ chờ gửi | Outbox bền vững + cơ chế lập lịch thích hợp | Không thể dựa vào Activity hoặc timer sống mãi |
| Kết quả tải mạng có thể lấy lại | Cache/repository theo chính sách | Không cần giữ toàn bộ trong saved state |

### 5.2. Quy tắc về nguồn sự thật duy nhất

Ví dụ một màn hình có hai biến isSaved và isSynced ở Activity là dễ gây mâu thuẫn. Thay vào đó, repository nắm trạng thái nghiệp vụ **PENDING → UPLOADING → SYNCED/NEEDS_ATTENTION**, ViewModel biến trạng thái thành UI state, Activity/Composable chỉ render.

~~~mermaid
flowchart LR
    A["Room / repository / outbox"] --> B["ViewModel: UI state"]
    B --> C["Activity hoặc Composable render"]
    C --> D["Ý định: Save, Retry, Edit"]
    D --> B
    B --> A
    E["SavedStateHandle: draft ID, filter nhỏ"] --> B
~~~

Khi Activity mới được dựng, nó nhận lại cùng ViewModel (trong config recreation điển hình) hoặc một ViewModel mới tải lại từ repository và saved state nếu process được khôi phục. UI không phải tự quyết định “đã đồng bộ” chỉ vì trước khi xoay máy có hiển thị spinner.

## 6. ViewModel: giữ state của màn hình qua recreation

AndroidX **ViewModel** được thiết kế để giữ và quản lý dữ liệu liên quan UI theo vòng đời của **ViewModelStoreOwner**. Với Activity/Fragment thông thường, ViewModel được giữ qua configuration change khi owner được tái tạo theo cơ chế chuẩn. Khi owner kết thúc thật sự, ViewModel có thể được xóa và **onCleared** được gọi theo lifecycle. Nếu toàn bộ process bị hệ thống kết thúc, không thể giả định callback onCleared sẽ được gọi.

### 6.1. Ví dụ ViewModel cho biểu mẫu kiểm kê

~~~kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

data class InspectionUiState(
    val title: String = "",
    val isSaving: Boolean = false,
    val errorMessage: String? = null,
)

class InspectionViewModel : ViewModel() {
    private val mutableState = MutableStateFlow(InspectionUiState())
    val uiState: StateFlow<InspectionUiState> = mutableState

    fun onTitleChanged(value: String) {
        mutableState.value = mutableState.value.copy(
            title = value,
            errorMessage = null,
        )
    }
}
~~~

Nếu ViewModel thực sự gắn với Activity và được khôi phục đúng bởi framework, biến **title** ở StateFlow có thể sống qua xoay màn hình. Nhưng ví dụ này **không** lưu title vào SavedStateHandle hoặc database: **process death sẽ làm mất nó**.

Trong sản phẩm thực, cấu trúc ViewModel còn cần repository, kiểm tra dữ liệu, coroutine và trạng thái save; ví dụ chỉ tập trung vào ý nghĩa lưu state.

### 6.2. Kết nối Activity với ViewModel

Một Activity có thể sở hữu ViewModel như sau:

~~~kotlin
import androidx.activity.viewModels
import androidx.appcompat.app.AppCompatActivity

class InspectionActivity : AppCompatActivity() {
    private val viewModel: InspectionViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_inspection)

        // Tìm các view và quan sát uiState từ viewModel.
        // Đăng ký listener cho instance view mới, không giữ view cũ.
    }
}
~~~

Cú pháp **by viewModels()** yêu cầu thành phần AndroidX thích hợp. Mỗi lần Activity được tạo lại, UI tree mới cần đăng ký listener/collector tương ứng; không giữ reference đến View cũ trong ViewModel. Khi sử dụng Fragment, hãy xác định rõ scope của ViewModel theo Fragment, Activity hoặc navigation graph, vì lựa chọn scope quyết định khi nào state còn tồn tại.

### 6.3. ViewModel không phải bộ nhớ lâu dài

Nếu người dùng mở phiếu đã lưu, ViewModel nên nắm **ID phiếu** và quan sát dữ liệu từ repository. Khi process mới được tạo, nó có thể lấy ID từ navigation argument hoặc SavedStateHandle rồi tải lại dữ liệu. Không nên xem biến đã được giữ qua rotation là lý do bỏ Room/file persistence.

## 7. SavedStateHandle: giá trị nhỏ để dựng lại màn hình

**SavedStateHandle** là một API của AndroidX lifecycle/saved state, thường được cung cấp cho ViewModel theo cách tạo ViewModel đúng framework. Nó cho phép lưu một số trạng thái nhỏ vào cơ chế saved state để hỗ trợ khôi phục màn hình sau khi Activity/process được tái tạo trong điều kiện hệ thống có lưu state.

Ví dụ:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.StateFlow

class InspectionEditorViewModel(
    private val savedStateHandle: SavedStateHandle,
) : ViewModel() {
    val draftTitle: StateFlow<String> =
        savedStateHandle.getStateFlow("draft_title", "")

    fun onTitleChanged(value: String) {
        savedStateHandle["draft_title"] = value
    }
}
~~~

Ưu điểm:

- ViewModel dùng một API thống nhất cho **giá trị nhỏ** cần khôi phục.
- Khi Activity bị recreate, màn hình có thể nhận lại state đã lưu qua handle theo cơ chế AndroidX.
- Nếu hệ thống đã ghi saved state và sau đó thu hồi process, handle có thể được khôi phục khi màn hình được tái tạo đúng đường đi.

Giới hạn:

- **Không bảo đảm sống qua mọi cách đóng ứng dụng**, đặc biệt trường hợp người dùng chủ động kết thúc/loại task hoặc force-stop.
- Dữ liệu được ghi vào SavedStateHandle khi owner đã ở trạng thái dừng có thể chưa được hệ thống lưu nếu không có chu kỳ lưu state tiếp theo; đừng coi đây là một database transaction.
- Không để ảnh lớn, toàn bộ danh sách hàng nghìn bản ghi, bitmap hoặc thông tin bí mật trong saved state.
- Cần xử lý schema/kiểu dữ liệu và trường hợp key không tồn tại hoặc giá trị không hợp lệ.
- Nếu phiếu phải tồn tại sau khi người dùng đã bấm Lưu, hãy **ghi database/file bền vững**.

### 7.1. Nên lưu ID thay vì toàn bộ dữ liệu

Một thiết kế hợp lý:

~~~text
SavedStateHandle:
    draftId = "draft-42"
    selectedTab = 2

Repository:
    draft-42 -> nội dung phiếu, ảnh, trạng thái đồng bộ

ViewModel:
    theo draftId tải/quan sát phiếu từ repository
    biến dữ liệu đó thành UI state
~~~

Nếu process bị kết thúc rồi được phục hồi hợp lệ, app chỉ cần ID để dựng lại màn hình. Nếu người dùng vào ứng dụng từ đầu sau một lần không có saved state, danh sách phiếu đã lưu trong repository vẫn tồn tại và có thể được mở lại theo điều hướng bình thường.

## 8. onSaveInstanceState: lưu trạng thái instance nhỏ

Với UI dùng View/XML, Activity có thể lưu một số giá trị nhỏ vào **Bundle**:

~~~kotlin
class InspectionActivity : AppCompatActivity() {
    private var selectedFilter = "all"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        selectedFilter = savedInstanceState?.getString(
            "selected_filter"
        ) ?: "all"

        setContentView(R.layout.activity_inspection)
        // Render selectedFilter vào view sau khi inflate.
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString("selected_filter", selectedFilter)
        super.onSaveInstanceState(outState)
    }
}
~~~

Khi Android cung cấp **savedInstanceState** cho Activity mới, mã lấy lại bộ lọc. Trên một lần mở màn hình hoàn toàn mới không có saved state, giá trị mặc định được sử dụng.

**Không coi onSaveInstanceState là callback lưu dữ liệu nghiệp vụ:**

- Hệ điều hành không hứa gọi nó trong mọi cách đóng Activity.
- Dữ liệu Bundle có giới hạn kích thước; đưa bitmap hoặc danh sách lớn vào có thể dẫn đến lỗi giao dịch dữ liệu, ví dụ TransactionTooLargeException.
- Việc ghi vào Bundle không thay thế commit database/file.
- Các View Android có ID và hỗ trợ save/restore state có thể tự bảo toàn một số trạng thái; không nên lưu hai bản giá trị xung đột rồi khôi phục theo thứ tự không xác định.
- Khi UI được thiết kế theo mô hình state holder, nên tránh để Activity và ViewModel cùng là hai nguồn sự thật độc lập cho một giá trị.

### 8.1. Khi nào dùng Bundle trực tiếp?

Phù hợp với một số Activity/Fragment View truyền thống cần lưu vài giá trị như filter, tab hoặc trạng thái tạm và chưa có ViewModel state holder phù hợp. Nếu dự án đã quản lý UI state bằng ViewModel + SavedStateHandle, việc đưa mọi giá trị vào Bundle ở Activity có thể tạo trùng lặp.

**Cần chọn một nơi chịu trách nhiệm chính cho mỗi giá trị** và xác định cách phục hồi vào UI.

## 9. Jetpack Compose: remember và rememberSaveable

Compose có thêm khái niệm **recomposition**: khi state quan sát được thay đổi, các Composable có thể được thực thi lại để cập nhật giao diện mà không cần hủy Activity.

### 9.1. remember khác rememberSaveable

| Công cụ | Phù hợp với | Qua recomposition | Qua Activity recreation | Qua process death |
|---|---|---|---|---|
| **remember** | State UI chỉ cần tồn tại trong composition hiện tại | Thường có, nếu vị trí/identity của state còn | **Không được bảo đảm** | Không |
| **rememberSaveable** | State UI nhỏ có thể lưu qua Bundle bằng Saver thích hợp | Có | Thường có khi state được save/restore đúng | Có thể có nếu hệ thống đã lưu state và phục hồi phù hợp |
| **ViewModel** | State màn hình và logic trình bày | Không phụ thuộc vòng đời riêng của một lần recomposition | Có trong trường hợp owner được giữ qua config change | **Không** tự tồn tại qua process death |
| **ViewModel + SavedStateHandle** | State màn hình nhỏ cần dựng lại | Có theo việc UI quan sát state | Có theo cơ chế owner/handle | Có thể được khôi phục khi system saved state hợp lệ |
| **Repository bền vững** | Phiếu đã lưu, outbox, file | Có | Có | Có, theo chính sách lưu trữ và tính toàn vẹn dữ liệu |

Không nên nhầm “Compose recomposed” với “Activity bị recreate”. **remember** đủ cho nhiều trạng thái UI tạm thời trong cùng composition, nhưng không có cam kết sống qua rotation khi Activity bị tạo lại.

### 9.2. Ví dụ rememberSaveable

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun LocalDraftTitleField() {
    var title by rememberSaveable {
        mutableStateOf("")
    }

    TextField(
        value = title,
        onValueChange = { title = it },
        label = { Text("Tiêu đề nháp") },
    )
}
~~~

Nếu Activity tái tạo do configuration change và state được save/restore đúng, **title** có thể được khôi phục. Nhưng đây chỉ là một biến text nhỏ trong UI. Không nên báo “Đã lưu phiếu” cho người dùng chỉ vì title còn qua một lần xoay màn hình.

Với dữ liệu không thuộc loại Bundle-saveable mặc định, cần **Saver** phù hợp hoặc chỉ lưu ID/primitive rồi khôi phục từ repository. Nếu một composable bị loại khỏi composition và không còn được quản lý bởi owner thích hợp, rememberSaveable không phải bảo đảm vô điều kiện giữ state của màn hình đó mãi.

### 9.3. Kết hợp Compose và ViewModel/SavedStateHandle

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

@Composable
fun InspectionEditorScreen(
    editorViewModel: InspectionEditorViewModel = viewModel(),
) {
    val title by editorViewModel.draftTitle
        .collectAsStateWithLifecycle()

    TextField(
        value = title,
        onValueChange = editorViewModel::onTitleChanged,
        label = { Text("Tiêu đề phiếu") },
    )
}
~~~

Ví dụ giả định dự án có dependency AndroidX Lifecycle Compose tương ứng và ViewModel được tạo bằng factory/creation extras hỗ trợ SavedStateHandle. **collectAsStateWithLifecycle** quan sát Flow gắn với lifecycle để UI không tiếp tục thu thập không cần thiết khi màn hình ở trạng thái không hoạt động. Nội dung nghiệp vụ đã lưu vẫn cần repository.

### 9.4. State hoisting và trách nhiệm UI

Một Composable dễ test thường **nhận state và callback** thay vì biết trực tiếp cách đọc/ghi database:

~~~kotlin
@Composable
fun InspectionTitleInput(
    title: String,
    onTitleChanged: (String) -> Unit,
) {
    TextField(
        value = title,
        onValueChange = onTitleChanged,
        label = { Text("Tiêu đề") },
    )
}
~~~

ViewModel hoặc state holder quyết định title nằm ở đâu và callback cập nhật gì. Nhờ vậy, khi Activity recreate, giao diện chỉ render lại từ state chứ không tự thực hiện lại hàng loạt thao tác I/O.

## 10. Giao diện View/XML: khôi phục đúng khi inflate lại

Với Android Views, Activity recreation thường inflate lại layout. Các View tiêu chuẩn có ID ổn định và hỗ trợ save/restore có thể tự lưu một số trạng thái. Tuy nhiên, trạng thái từ API, hình ảnh, luồng nghiệp vụ hoặc dữ liệu có kích thước lớn không tự được bảo toàn.

Ví dụ layout:

~~~xml
<!-- res/layout/activity_inspection.xml -->
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp">

    <EditText
        android:id="@+id/titleInput"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:hint="@string/inspection_title" />

    <Button
        android:id="@+id/saveButton"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="@string/save_action" />
</LinearLayout>
~~~

Nếu Activity mới inflate một layout biến thể như **layout-sw600dp**, cần bảo đảm những ID mà mã cần truy cập vẫn tồn tại hoặc code có nhánh xử lý hợp lý. Ví dụ nếu tablet có vùng detailPane nhưng điện thoại không có, đừng giả định findViewById(detailPane) luôn khác null.

### 10.1. Rủi ro lặp listener

Không nên đăng ký thêm listener vào một singleton hay đối tượng tồn tại lâu mỗi lần Activity onCreate mà không hủy đăng ký theo vòng đời. Mỗi lần xoay có thể dẫn đến:

- Cùng một event được xử lý nhiều lần.
- Giữ tham chiếu Activity/View cũ gây rò rỉ bộ nhớ.
- Hai đoạn UI tranh nhau cập nhật state.
- Gọi API lưu/gửi lặp lại, có nguy cơ phát sinh tác dụng nghiệp vụ trùng.

Listener gắn trực tiếp với View mới có vòng đời cùng View thường được thay theo Activity; listener lên repository, event bus, callback toàn cục hoặc receiver đăng ký thủ công cần quy tắc hủy đăng ký tương ứng.

### 10.2. Đừng khôi phục text bằng hai nguồn không nhất quán

Ví dụ EditText tự phục hồi text, nhưng code onCreate lại đặt text thành chuỗi mặc định hoặc response mạng cũ. Kết quả có thể xóa dữ liệu nhập sau rotation. Hãy chọn nguồn state chính:

- Nếu UI tự quản state nhỏ, dùng cơ chế View state restoration có ID và thiết kế nhất quán.
- Nếu ViewModel là nguồn sự thật, UI luôn render từ ViewModel; khi text đổi gửi action về ViewModel.
- Nếu dữ liệu đã lưu, lấy từ repository; tránh ghi đè thay đổi đang nhập bởi response mạng đến muộn.

## 11. Không gọi lại I/O hoặc tác vụ nền vô điều kiện khi tái tạo

Một anti-pattern thường gặp:

~~~kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    setContentView(R.layout.activity_inspection)

    // Sai về kiến trúc nếu mỗi recreation lại gửi yêu cầu nghiệp vụ:
    uploadDraftToServer()
}
~~~

Mỗi lần Activity được tạo mới có thể phát một upload nữa. Nếu lần gửi đầu đã thành công nhưng phản hồi chưa tới, hệ thống còn có nguy cơ tạo phiếu trùng.

### 11.1. Bên nào sở hữu tác vụ?

| Công việc | Nơi phù hợp thường gặp | Vì sao? |
|---|---|---|
| Render layout, gắn listener cho View mới | Activity/Fragment/Composable | Phụ thuộc instance giao diện |
| Tải dữ liệu màn hình, kết hợp nguồn state | ViewModel + repository | Tránh phụ thuộc Activity instance |
| Lưu nháp bền vững và quản lý outbox | Repository/DB/file | Phải tồn tại qua process death |
| Đồng bộ cần chạy khi app ở nền và có thể trì hoãn | WorkManager hoặc giải pháp nền phù hợp | Không buộc Activity đang sống; chịu scheduling của OS |
| Thao tác rất ngắn, chỉ có ý nghĩa khi UI hiện diện | Coroutine gắn với lifecycle UI | Dừng/hủy khi UI không còn phù hợp |
| Thực thi hành động người dùng có side effect | Use case/repository với ID thao tác ổn định | Có thể xử lý retry mà không tạo kết quả trùng |

**viewModelScope** thích hợp cho coroutine gắn với vòng đời ViewModel; khi Activity recreate và ViewModel được giữ, coroutine có thể tiếp tục phù hợp. Nhưng viewModelScope không thay thế WorkManager cho công việc phải có khả năng thực hiện sau process death, và không hứa process sẽ sống mãi.

### 11.2. Quan sát Flow theo lifecycle

Ví dụ trong Activity:

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

// Bên trong onCreate, sau khi có viewModel và view:
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
~~~

Ở đây **render(state)** là hàm của Activity để cập nhật View theo state. **repeatOnLifecycle** bắt đầu thu thập khi đạt trạng thái chỉ định và hủy/restart block khi lifecycle chuyển ra/vào trạng thái tương ứng. Điều này giảm việc thu thập khi UI không cần hiển thị, nhưng không phải cơ chế chống gọi API trùng nếu code khởi động side effect ngay trong collector. Repository/ViewModel phải tách **state stream** khỏi thao tác có tác dụng nghiệp vụ.

### 11.3. Phân biệt state với one-off event

Một trạng thái **Đã lưu trên máy** có thể được render nhiều lần mà vẫn đúng. Nhưng sự kiện “Mở hộp thoại yêu cầu xác nhận một lần” hoặc “Điều hướng tới phiếu vừa tạo” cần có ngữ nghĩa tiêu thụ rõ; nếu UI mới subscribe sau rotation và phát lại event cũ, app có thể điều hướng hai lần.

Không nên lưu sự kiện tiêu thụ một lần dưới dạng Boolean isNavigate = true kéo dài trong ViewModel mà không có chiến lược reset/acknowledge. Nên mô hình hóa hành vi bằng state điều hướng hoặc event được phát/tiêu thụ theo vòng đời và bảo đảm side effect quan trọng có ID/kiểm soát lặp.

## 12. Configuration change khi đang dùng camera, quyền và điều hướng

Những luồng di động phụ thuộc hệ điều hành cần đặc biệt chú ý khi Activity có thể được tạo lại giữa chừng.

### 12.1. Quyền truy cập

Nếu người dùng nhấn Chụp ảnh và hệ thống mở UI xin quyền, app có thể đi qua các trạng thái tạm dừng/tiếp tục hoặc bị tái tạo. Đừng giữ “đang chờ quyền camera cho phiếu số 42” chỉ trong một biến Activity không có đường khôi phục.

Một thiết kế tốt:

- Dùng cơ chế đăng ký kết quả Activity theo lifecycle như **Activity Result API** khi phù hợp.
- Đăng ký launcher ổn định theo lifecycle để hệ thống có thể đưa kết quả về đúng callback sau khi component được tạo lại.
- Lưu ID phiếu hoặc trạng thái nghiệp vụ nhỏ ở SavedStateHandle/navigation argument.
- Khi nhận kết quả, kiểm tra quyền thực tế; người dùng có thể đã từ chối hoặc thu hồi.
- Không coi được cấp quyền là đã chụp ảnh thành công; việc tạo file/URI và lưu ảnh còn cần kiểm tra riêng.

### 12.2. Chọn ảnh/tài liệu

Khi mở trình chọn tài liệu hoặc Photo Picker:

- Nếu nội dung cần dùng sau khi app bị đóng, xem xét sao chép dữ liệu vào kho của ứng dụng hoặc xin/giữ quyền truy cập URI theo hợp đồng của API được sử dụng.
- Không tự giả định mọi URI được cấp quyền truy cập vĩnh viễn.
- Lưu URI/metadata nhỏ phù hợp, không đưa bitmap lớn vào saved state.
- Sau khi Activity recreate, UI có thể dùng ID tệp/phiếu để hiển thị lại ảnh đã được lưu bền vững.

### 12.3. Navigation

Với nhiều màn hình, hãy phân biệt trạng thái của **mỗi destination** với trạng thái của Activity chứa navigation host. Một ViewModel scoped vào Activity có thể tồn tại lâu hơn một màn hình; một ViewModel scoped vào navigation entry có thể bị xóa khi entry bị pop. Chọn owner phù hợp để không giữ dữ liệu nhạy cảm/không cần thiết quá lâu.

Trong Compose Navigation hoặc Fragment Navigation, có thể dùng SavedStateHandle/navigation arguments cho ID và state nhỏ. Khi recreation, navigation component thường có cơ chế lưu back stack riêng; vẫn phải kiểm thử đường đi khi deep link, task restore và process death.

## 13. Có nên chặn Activity recreation bằng android:configChanges?

Trong manifest, Android cho phép khai báo một số thay đổi cấu hình mà Activity sẽ tự xử lý thay vì bị tái tạo theo cơ chế mặc định, ví dụ:

~~~xml
<activity
    android:name=".InspectionActivity"
    android:configChanges="orientation|screenSize" />
~~~

Khi các thay đổi đã khai báo xảy ra và Activity không bị recreate vì thay đổi đó, hệ thống có thể gọi:

~~~kotlin
override fun onConfigurationChanged(newConfig: Configuration) {
    super.onConfigurationChanged(newConfig)

    // Tự xử lý cập nhật tài nguyên, bố cục, insets hoặc state cần thiết.
    // Đừng giả định View cũ tự đổi sang layout XML khác.
}
~~~

**Không nên bật configChanges chỉ để tránh lỗi mất state.** Đó là cách che đi một vấn đề kiến trúc; state vẫn có thể mất khi process death hoặc Activity bị hủy vì lý do khác. Khi tự xử lý, ứng dụng phải cập nhật giao diện, resource và trạng thái cho những thay đổi đã nhận trách nhiệm; không có cam kết mọi configuration change đều nằm trong danh sách khai báo.

Một số thư viện/framework có lý do kỹ thuật cụ thể để quản lý thay đổi cấu hình theo cách riêng; nên tuân thủ hợp đồng của framework và vẫn giữ nguyên yêu cầu phục hồi dữ liệu. Với ứng dụng Android native thông thường, ưu tiên **state management đúng + UI thích ứng + cơ chế recreation mặc định** trước khi xem xét cấu hình đặc biệt.

### 13.1. Rủi ro khi xử lý thủ công

- UI giữ chuỗi ngôn ngữ cũ sau khi locale đã đổi.
- Màu sáng/tối không cập nhật vì View chỉ nạp resource lúc tạo.
- Bố cục không phản ứng đúng với split-screen hoặc màn hình gập.
- Hướng màn hình được cập nhật nhưng window insets và bàn phím vẫn sai.
- Không có test ở một loại configuration khác chưa khai báo.
- Một thư viện con giả định Activity lifecycle chuẩn bị phá vỡ do cách xử lý riêng.

Nếu chọn xử lý thủ công, cần tài liệu rõ về **configuration nào**, **callback nào**, **resource nào**, **state nào** và **test nào** bảo đảm hành vi.

## 14. Chiến lược lưu dữ liệu ngoại tuyến khi configuration thay đổi

Giả sử ứng dụng hiện trường có biểu mẫu gồm tiêu đề, mô tả, hai ảnh và nút Lưu; người dùng làm việc trong vùng sóng yếu.

### 14.1. Đường đi đúng với dữ liệu chưa lưu

- Người dùng nhập tiêu đề → ViewModel/SavedStateHandle giữ giá trị nhỏ để UI render.
- Người dùng xoay thiết bị → Activity mới hiển thị text đã nhập từ state phù hợp.
- Nếu ứng dụng yêu cầu khôi phục cả khi bị hệ thống kết thúc tiến trình, lưu state nhỏ bằng saved state hoặc autosave vào kho bền vững tùy mức cam kết.
- Ảnh đã chụp cần được lưu ở file/URI có vòng đời phù hợp, không chỉ giữ Bitmap trong ViewModel.

### 14.2. Đường đi đúng khi người dùng bấm Lưu

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Activity/Compose
    participant VM as ViewModel
    participant R as Repository
    participant DB as DB + outbox
    U->>UI: Nhấn Lưu
    UI->>VM: Save(draft)
    VM->>R: Lưu bền vững cục bộ
    R->>DB: Giao dịch ghi phiếu + outbox
    DB-->>R: Commit thành công
    R-->>VM: SavedLocally
    VM-->>UI: Đã lưu trên thiết bị, chờ đồng bộ
    Note over UI: Xoay máy -> UI instance mới
    UI->>VM: Quan sát state lại
    VM->>R: Tải/quan sát dữ liệu theo draftId
    R-->>VM: Phiếu còn trong DB
~~~

Trong thực tế, repository phải thiết kế transaction và lỗi phù hợp với công nghệ lưu trữ; đoạn sơ đồ giả định phiếu và outbox có thể được ghi nhất quán. Nếu ghi thất bại vì hết dung lượng, ứng dụng **không được báo đã lưu**, bất kể trước đó UI đã xoay bao nhiêu lần.

### 14.3. Đồng bộ nền không phụ thuộc Activity còn sống

Nếu phiếu đã ghi vào outbox, một cơ chế lập lịch nền thích hợp như **WorkManager** có thể điều phối đồng bộ khi điều kiện mạng, pin và hệ điều hành cho phép. Android có thể trì hoãn công việc; app phải giữ trạng thái chờ và thử lại an toàn. Việc đổi orientation không phải tín hiệu “gửi lại ngay” và không được làm phát sinh tác dụng nghiệp vụ trùng.

### 14.4. Điều kiện bất biến cần kiểm thử

1. Nếu app hiển thị **Đã lưu trên thiết bị**, dữ liệu đã được commit vào kho bền vững.
2. Recreation không làm thêm một phiếu trong database.
3. Process death sau khi commit không làm mất phiếu.
4. Chưa có xác nhận server thì UI không hiển thị **Đã đồng bộ**.
5. Retry an toàn khi mạng bị ngắt sau khi server xử lý; dùng mã thao tác ổn định và quy tắc chống trùng ở server.
6. Ảnh/tệp liên quan tồn tại đúng với nội dung phiếu hoặc có trạng thái lỗi được xử lý.

## 15. Kiểm thử configuration change và tái tạo giao diện

Một lần xoay màn hình thành công không đủ chứng minh toàn bộ vòng đời. Cần tách kiểm thử **recreation**, **saved-state restoration**, **process death**, **lifecycle background/foreground** và **persistence**.

### 15.1. Ma trận theo loại cấu hình

| Trường hợp | Thiết lập | Kỳ vọng |
|---|---|---|
| **Xoay màn hình** | Đang nhập phiếu ở portrait → landscape → portrait | Text, lựa chọn, trạng thái tải phù hợp; không gửi API/phiếu trùng |
| **Đổi light/dark** | Đang ở màn hình chi tiết → bật/tắt UI mode | Màu, icon, theme mới; không reset dữ liệu |
| **Đổi locale** | Nhập dở → chuyển tiếng Anh/tiếng Việt theo cách app hỗ trợ | Label đổi đúng ngôn ngữ; ID/dữ liệu nghiệp vụ giữ nguyên |
| **Tăng cỡ chữ** | Font scale lớn | Text và nút không bị cắt; state không bị mất |
| **Multi-window / resize** | Thay kích thước cửa sổ khi đang dùng | Layout thích ứng, scroll/focus hợp lý, không mất nội dung |
| **Thiết bị gập / vùng rộng** | Thay đổi không gian hiện có theo khả năng thiết bị | Không giả định một thiết bị luôn có kích thước cố định |
| **Background rồi foreground** | Chuyển sang app khác rồi quay lại | Collector hoạt động theo lifecycle, không nhân đôi listener |
| **Tạo lại Activity** | Dùng công cụ test yêu cầu recreate | ViewModel/saved state khôi phục theo kỳ vọng |
| **Process death sau khi app ở nền** | Mô phỏng theo phương pháp test phù hợp | Dữ liệu đã lưu bền vững còn, state nhỏ khôi phục nếu có snapshot |
| **Đóng màn hình chủ động** | Back hoặc finish | State được xử lý theo yêu cầu, không tự khôi phục mọi UI state ngoài ý muốn |
| **Mạng mất khi xoay** | Bấm Lưu rồi xoay khi offline | Không báo server đã nhận, không thêm bản ghi trùng |
| **Camera/Photo Picker đang mở** | Nhận kết quả sau khi UI thay đổi | ID/URI và kết quả được xử lý an toàn, không mất phiếu |

### 15.2. Test tự động cho Activity recreation

Với dự án dùng AndroidX Test, **ActivityScenario.recreate()** giúp kiểm tra trường hợp instance Activity được tạo lại:

~~~kotlin
@Test
fun selectedFilterSurvivesActivityRecreation() {
    ActivityScenario.launch(InspectionActivity::class.java).use { scenario ->
        scenario.onActivity { activity ->
            activity.selectFilterForTest("pending")
        }

        scenario.recreate()

        scenario.onActivity { activity ->
            assertEquals(
                "pending",
                activity.currentFilterForTest(),
            )
        }
    }
}
~~~

Các phương thức **selectFilterForTest** và **currentFilterForTest** là test hooks giả định, cần được thay bằng thao tác UI/test helper thực tế trong dự án. Ví dụ minh họa hình thức test, không phải mã chạy độc lập nếu chưa có Activity và các helper tương ứng.

**ActivityScenario.recreate() kiểm tra recreation, không mô phỏng đầy đủ process death.** Test có thể xanh vì ViewModel vẫn tồn tại; phải thêm kiểm thử mất process nếu dữ liệu cần khôi phục từ nguồn bền vững hoặc saved state.

### 15.3. Kiểm thử process death đúng ngữ nghĩa

Một cách khảo sát thủ công:

1. Khởi chạy app, tạo phiếu, bấm Lưu và xác nhận lưu cục bộ.
2. Đưa app vào nền; ghi nhận trạng thái hiện tại.
3. Dùng phương pháp mô phỏng hệ thống thu hồi process phù hợp với môi trường kiểm thử.
4. Quay lại app qua task/đường khôi phục mà môi trường cho phép.
5. Đối chiếu phiếu với database và trạng thái UI.

**Developer option “Don't keep activities”** hữu ích để ép Activity bị hủy sau khi rời màn hình, nhưng **không phải** bằng chứng đầy đủ cho system process death. **Force-stop** cũng không tương đương cơ chế thu hồi process thông thường và có thể thay đổi hành vi khôi phục task/background. Không nên dùng các thao tác đó như phép thử duy nhất rồi kết luận state sống qua mọi trường hợp.

Với ứng dụng quan trọng, có thể tạo kiểm thử tích hợp tách process hoặc dùng harness của CI/thiết bị để xác minh persistence; kết quả nên ghi rõ cách tái hiện, phiên bản Android và thiết bị.

### 15.4. Kiểm tra không tạo side effect trùng

Một test hữu ích là dùng fake repository ghi lại số lượt thực thi hành động Save và số bản ghi được lưu:

~~~text
Given người dùng có một phiếu nháp và repository giả có bộ đếm saveCalls = 0
When người dùng nhấn Lưu một lần
 And Activity được recreate hai lần
Then không có lệnh Save mới chỉ vì recreation
 And số bản ghi nghiệp vụ không tăng do việc tạo lại UI
 And trạng thái trên UI vẫn thể hiện kết quả lưu thực tế
~~~

Số callback render có thể tăng là bình thường; **số tác dụng nghiệp vụ** không được tăng nếu người dùng không đưa ra hành động mới. Tính exactly-once qua mạng không tự có; một hệ thống thực cần idempotency/reconciliation để xử lý retry.

## 16. Những sai lầm phổ biến

**1. Lưu dữ liệu quan trọng trong biến Activity.** Xoay máy tạo instance mới sẽ làm biến reset. Dùng ViewModel/saved state cho UI, repository bền vững cho dữ liệu nghiệp vụ.

**2. Cho rằng ViewModel sống qua process death.** ViewModel giữ được qua config recreation theo scope, nhưng process bị kết thúc sẽ mất object trong RAM. Cần SavedStateHandle cho state nhỏ và repository cho dữ liệu lâu dài.

**3. Dùng onSaveInstanceState như autosave database.** Callback không có bảo đảm cho mọi cách thoát và Bundle có giới hạn kích thước. Không đặt ảnh lớn, outbox hoặc phiếu đã xác nhận vào Bundle.

**4. Đổi configChanges để che lỗi khôi phục.** Bỏ recreation không có nghĩa ứng dụng miễn nhiễm với process death, locale hay thay đổi cửa sổ khác.

**5. Mỗi onCreate lại chạy lệnh Save/Upload.** Tái tạo UI có thể gửi dữ liệu trùng hoặc tạo side effect. Tách event người dùng khỏi rendering và dùng idempotency khi cần.

**6. Coi recomposition là Activity recreation.** remember có thể sống qua recomposition nhưng không tự sống qua một Activity mới.

**7. Cập nhật UI từ callback còn giữ Activity cũ.** Có nguy cơ leak, crash hoặc vẽ vào View không còn tồn tại. Dùng lifecycle-aware observation và owner phù hợp.

**8. Để spinner hoặc thông báo thành công làm nguồn sự thật.** Một spinner hiển thị lại sau recreation không nói server đã nhận; chỉ trạng thái repository/API có ý nghĩa nghiệp vụ.

**9. Lưu bitmap, tệp hoặc toàn bộ danh sách vào saved state.** Tăng bộ nhớ/Bundle và có thể gây lỗi; lưu tệp ở kho bền vững và giữ URI/ID nhỏ nếu cần.

**10. Chỉ thử xoay màn hình trên một emulator.** Còn locale, night mode, font scale, multi-window, process death, quyền, camera và thiết bị thật.

**11. Nhầm back stack lifecycle.** ViewModel scoped theo destination có thể bị xóa khi pop; không kỳ vọng state tạm luôn còn khi người dùng đã rời luồng.

**12. Giữ text của locale cũ trong singleton.** Khi locale thay đổi, resource string cần được đọc lại theo configuration/Context phù hợp; không dùng cache bất biến cho văn bản UI đã dịch.

## 17. Bài tập thực hành

### 17.1. Bối cảnh

Nhóm phát triển ứng dụng **ghi nhận công việc kỹ thuật viên hiện trường** trên Android. Màn hình tạo phiếu có:

- Tiêu đề, mô tả, danh sách ảnh đã chụp.
- Bộ lọc trạng thái phiếu đang xem: Tất cả / Chờ đồng bộ / Đã đồng bộ.
- Nút **Lưu trên thiết bị** và **Gửi khi có mạng**.
- Bản tiếng Việt/tiếng Anh, light/dark mode.
- Một bố cục một cột cho vùng hẹp và hai pane cho vùng rộng.

Người dùng có thể xoay máy khi đang nhập, đổi ngôn ngữ, nhận cuộc gọi, mất mạng và mở lại sau khi hệ điều hành thu hồi tiến trình. Quy tắc nghiệp vụ: **phiếu đã được báo lưu cục bộ không được mất**, còn trạng thái “Đã đồng bộ” chỉ được hiển thị khi có xác nhận server.

### 17.2. Đề bài

1. Phân loại **tiêu đề đang nhập**, **bộ lọc**, **danh sách phiếu từ database**, **tệp ảnh**, **phiếu đã lưu**, **trạng thái upload** vào UI element state, screen UI state hoặc persistent domain state. Một loại có thể cần nhiều tầng, nhưng phải chỉ rõ nguồn sự thật.
2. Giải thích vì sao **ViewModel không đủ** nếu người dùng yêu cầu bản nháp đã xác nhận lưu tồn tại sau khi app bị kết thúc.
3. Viết một ViewModel có **SavedStateHandle** giữ ID phiếu và bộ lọc nhỏ; mô tả cách lấy dữ liệu nghiệp vụ từ repository.
4. Viết một Composable nhận **title** và callback **onTitleChanged**, không tự ghi database trong lúc render.
5. Lập ma trận ít nhất **sáu test cases** gồm recreation, night mode, locale, process death, offline và thay kích thước cửa sổ.
6. Mô tả lỗi nếu Activity tự gọi upload ở onCreate và người dùng xoay màn hình ba lần.
7. Nêu khi nào configChanges có thể được xem xét và vì sao nó không thay thế thiết kế state.

### 17.3. Gợi ý tự đối chiếu

| Giá trị | Chủ sở hữu hợp lý | Khôi phục |
|---|---|---|
| Bộ lọc đang chọn | SavedStateHandle/rememberSaveable | Sau config recreation và system restore khi có saved state |
| Tiêu đề chưa lưu, dữ liệu nhỏ | ViewModel + SavedStateHandle hoặc rememberSaveable; autosave nếu cần cam kết cao | Qua recreation; qua process death theo saved-state hoặc persistence |
| ID phiếu hiện tại | Navigation argument/SavedStateHandle | Tải lại từ repository |
| Danh sách phiếu | Repository + ViewModel quan sát | Khôi phục từ DB/cache và nguồn mạng khi cần |
| Tệp ảnh đã xác nhận | Kho tệp bền vững + URI/metadata trong DB | Không đặt bitmap trong Bundle |
| Phiếu đã lưu | DB/file có giao dịch phù hợp | Tồn tại sau app restart/process death |
| Trạng thái đồng bộ | Outbox/DB + phản hồi server | Không được suy từ việc UI vừa hiển thị toast |

Một ViewModel tham khảo:

~~~kotlin
class InspectionRouteViewModel(
    private val handle: SavedStateHandle,
) : ViewModel() {
    val selectedFilter: StateFlow<String> =
        handle.getStateFlow("selected_filter", "all")

    val draftId: String?
        get() = handle["draft_id"]

    fun selectFilter(value: String) {
        handle["selected_filter"] = value
    }

    // Nếu có draftId, repository tải dữ liệu bền vững bằng ID.
}
~~~

Một UI Compose nhận state:

~~~kotlin
@Composable
fun InspectionTitleField(
    title: String,
    onTitleChanged: (String) -> Unit,
) {
    TextField(
        value = title,
        onValueChange = onTitleChanged,
        label = { Text("Tiêu đề") },
    )
}
~~~

Các đoạn trên chỉ thể hiện trách nhiệm state, chưa bao gồm imports, repository/DI và xử lý lỗi đầy đủ.

**Lỗi onCreate upload:** mỗi lần Activity được tạo lại có thể gửi lại một tác vụ, khiến phiếu bị gửi nhiều lần và tạo dữ liệu trùng nếu server không có idempotency. Hãy chỉ upload do ý định rõ của người dùng hoặc outbox worker điều phối; rendering hoặc lifecycle recreation không tự đồng nghĩa với một yêu cầu upload mới.

**Kiểm thử tối thiểu:** xoay máy khi nhập; đổi locale; bật night mode; thu nhỏ window; bấm Lưu khi offline rồi process death; mạng phục hồi sau timeout khi server đã xử lý. Mỗi ca phải đối chiếu UI, nguồn dữ liệu và số side effect, không chỉ ảnh chụp màn hình.

## 18. Checklist trước khi bàn giao màn hình Android

### 18.1. Phân loại và phục hồi state

- [ ] Đã phân biệt UI element state, screen UI state và dữ liệu nghiệp vụ bền vững.
- [ ] ViewModel được scoped đúng Activity/Fragment/navigation destination.
- [ ] Trạng thái nhỏ cần restore được lưu qua SavedStateHandle, rememberSaveable hoặc cơ chế thích hợp.
- [ ] Không đưa ảnh, file lớn, danh sách hàng nghìn mục hoặc secret vào Bundle saved state.
- [ ] Dữ liệu đã xác nhận lưu được commit vào DB/file trước khi báo thành công.
- [ ] State mới được dựng từ nguồn sự thật; không có hai bản cập nhật mâu thuẫn giữa Activity và ViewModel.

### 18.2. Lifecycle và tài nguyên

- [ ] UI có thể được tạo lại với resource mới khi orientation/locale/night/font scale đổi.
- [ ] Listeners/collectors gắn với lifecycle và không giữ Activity/View cũ sau khi hủy.
- [ ] Không thực thi upload/save có tác dụng nghiệp vụ vô điều kiện trong onCreate hoặc Composable render.
- [ ] API quyền, camera, Photo Picker và navigation result được xử lý khi Activity recreation.
- [ ] Nếu có configChanges trong manifest, có lý do và test bao phủ các configuration đã tự xử lý.
- [ ] Layout hoạt động trên màn hình hẹp, rộng và multi-window trong phạm vi hỗ trợ.

### 18.3. Kiểm thử theo rủi ro

- [ ] Có test ActivityScenario.recreate hoặc phương pháp tương đương cho config recreation.
- [ ] Có kiểm thử process death/persistence riêng, không suy từ test xoay màn hình.
- [ ] Có kiểm thử light/dark, locale, font scale, insets và keyboard.
- [ ] Có test offline, retry, khôi phục sau gián đoạn và chống tạo phiếu trùng.
- [ ] Có bằng chứng kiểm tra trên thiết bị thực nếu tính năng liên quan tài nguyên, camera, pin hoặc vòng đời.
- [ ] Kết quả ghi rõ bản build, OS, cấu hình màn hình, cách mô phỏng và nguồn dữ liệu đối chiếu.

**Nguyên tắc cốt lõi:** Android có thể tạo lại giao diện bất cứ khi nào môi trường cấu hình thay đổi theo điều kiện của hệ thống. Đừng thiết kế chất lượng trải nghiệm dựa trên giả định rằng Activity instance luôn sống. Hãy để UI được dựng lại từ state có chủ sở hữu rõ ràng, lưu state nhỏ bằng cơ chế saved state, lưu nghiệp vụ bằng repository bền vững và kiểm thử riêng recreation với process death. Khi đó xoay màn hình, đổi ngôn ngữ, dark mode hoặc thay kích thước cửa sổ không còn là nguyên nhân làm người dùng mất công việc đã làm.
