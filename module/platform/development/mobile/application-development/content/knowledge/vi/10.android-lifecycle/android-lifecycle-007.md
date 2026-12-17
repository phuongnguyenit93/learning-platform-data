# Thu thập luồng dữ liệu theo trạng thái hiển thị của màn hình

## 1. Bài toán: ứng dụng còn chạy nhưng màn hình đã rời tầm nhìn

Một ứng dụng Android có thể bị che bởi cuộc gọi, chuyển sang bản đồ, đưa vào nền, mở màn hình khác hoặc bị hệ điều hành kết thúc tiến trình. Trong những khoảng thời gian ấy, repository vẫn có thể nhận dữ liệu từ cơ sở dữ liệu cục bộ hoặc thay đổi trạng thái đồng bộ. Nếu một màn hình **thu thập (collect) Flow** liên tục cả khi không còn hiển thị, nó có thể cập nhật UI không cần thiết, giữ listener tốn tài nguyên hoặc tham chiếu vào View đã bị hủy. Ngược lại, nếu không thu thập lại khi người dùng quay về, màn hình có thể hiển thị dữ liệu cũ.

Bài học thuộc chương **Vòng đời Android**, tập trung vào cách **thu thập Kotlin Flow theo trạng thái AndroidX Lifecycle**, chủ yếu qua **repeatOnLifecycle** với Activity/Fragment và **collectAsStateWithLifecycle** trong Jetpack Compose.

Ví dụ xuyên suốt là ứng dụng **FieldNotes** cho kỹ thuật viên hiện trường. Màn hình “Báo cáo” quan sát các bản nháp lưu trong thiết bị và trạng thái **Đã lưu trên thiết bị**, **Chờ đồng bộ**, **Đang đồng bộ**, **Đã đồng bộ**. Người dùng có thể nhận cuộc gọi khi đang xem danh sách; dữ liệu được worker cập nhật trong lúc ứng dụng ở nền. Khi quay lại, màn hình phải phản ánh trạng thái mới nhưng việc **lưu, gửi và chống tạo báo cáo trùng** không được phụ thuộc màn hình đang collect.

Trong phát triển ứng dụng di động Android/iOS, đây là một ranh giới quan trọng giữa **SDK vòng đời gốc, thư viện hỗ trợ, quản lý UI, lưu trữ ngoại tuyến và tác vụ nền**. Các khái niệm tương tự cũng cần được tính đến nếu dùng giải pháp đa nền tảng, mặc dù API AndroidX của bài không chạy trực tiếp trên iOS.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **Activity lifecycle**, **Fragment lifecycle**, **Fragment view lifecycle** và lifecycle của destination Compose.
2. Giải thích khác biệt giữa **Flow lạnh**, **StateFlow** và **SharedFlow** khi màn hình ngừng nghe rồi thu thập lại.
3. Sử dụng **repeatOnLifecycle(STARTED)** và **collectAsStateWithLifecycle** đúng ngữ cảnh.
4. Chọn **STARTED/RESUMED** theo khả năng hiển thị và tương tác thực tế.
5. Tách **render theo lifecycle** khỏi **lệnh lưu dữ liệu, đồng bộ và công việc nền**.
6. Tránh lỗi tạo collector trùng, thu thập hai flow tuần tự, event bị mất/phát lại, cancellation và giữ View cũ.
7. Xây ma trận thử nghiệm stop/start, process death, offline và cập nhật repository.

## 2. Hiểu LifecycleOwner và ngưỡng hoạt động

**AndroidX Lifecycle** mô tả trạng thái của một chủ sở hữu vòng đời (**LifecycleOwner**). Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa khái quát | Điều cần lưu ý khi collect |
|---|---|---|
| **INITIALIZED** | Vừa tạo chủ sở hữu, chưa CREATED | Không dùng làm ngưỡng collect cho repeatOnLifecycle. |
| **CREATED** | Đã tạo nhưng chưa chắc đủ điều kiện hiển thị | Thường chưa collect dữ liệu để vẽ UI. |
| **STARTED** | Chủ sở hữu đã bắt đầu, được xem là đủ điều kiện hiển thị theo lifecycle | Mốc phổ biến để thu thập trạng thái giao diện. |
| **RESUMED** | Hoạt động ở mức tương tác cao hơn STARTED | Hữu ích với công việc chỉ nên chạy khi tương tác/focus. |
| **DESTROYED** | Vòng đời của owner đã kết thúc | Công việc gắn owner phải được hủy. |

Trong hệ trạng thái này, **RESUMED đạt ngưỡng STARTED**. Khi dùng ngưỡng STARTED, block thu thập chạy khi owner STARTED hoặc RESUMED và bị hủy khi owner xuống dưới STARTED.

**Đừng đồng nhất onPause với màn hình biến mất hoàn toàn.** Trong một số trường hợp đa cửa sổ hoặc bị giao diện khác che một phần, Activity có thể đang STARTED nhưng không RESUMED. Nếu dữ liệu vẫn cần hiển thị, STARTED có thể phù hợp hơn RESUMED. Ngược lại, một tác vụ liên quan focus hay camera preview có thể cần chính sách chặt hơn; lựa chọn phải dựa trên hành vi chứ không phải mẹo nhớ tên callback.

### 2.1. Activity, Fragment và Fragment View

**Activity** có lifecycle riêng. **Fragment** có một lifecycle của Fragment, và **View của Fragment** còn có lifecycle khác. Khi điều hướng, View cũ có thể bị hủy qua **onDestroyView** trong khi instance Fragment vẫn còn sống.

| Vị trí hiển thị | LifecycleOwner thường cần dùng để collect phục vụ UI | Lý do |
|---|---|---|
| Activity với Views | **Activity lifecycle** | UI thuộc Activity tương ứng. |
| Fragment có XML/View Binding | **viewLifecycleOwner** | Không được cập nhật View đã bị hủy khi Fragment vẫn tồn tại. |
| Compose trong Activity hoặc Navigation | LifecycleOwner của phần UI/destination phù hợp | Không đồng nhất mọi destination với Activity đang STARTED. |
| Tác vụ gửi dữ liệu độc lập với UI | Không dùng UI LifecycleOwner làm chủ sở hữu chính | Công việc phải tuân theo chính sách repository/worker. |

Nếu binding chỉ hợp lệ trong lifetime của Fragment View, dùng **fragment.lifecycleScope** để cập nhật binding có thể giữ tham chiếu cũ. **viewLifecycleOwner.lifecycleScope** mới gắn chính xác với vòng đời cây View đó.

### 2.2. Mô hình STARTED/STOPPED rút gọn

~~~mermaid
stateDiagram-v2
    [*] --> CREATED: onCreate
    CREATED --> STARTED: onStart
    STARTED --> RESUMED: onResume
    RESUMED --> STARTED: onPause
    STARTED --> CREATED: onStop
    CREATED --> DESTROYED: onDestroy
    DESTROYED --> [*]
    note right of STARTED
      repeatOnLifecycle STARTED:
      active tại STARTED và RESUMED.
    end note
~~~

Sơ đồ chỉ thể hiện **ngưỡng collect**, không bao quát mọi đường chuyển trạng thái. Khi hệ điều hành kết thúc tiến trình ở nền, ứng dụng không được bảo đảm nhận đủ mọi callback cuối; dữ liệu quan trọng phải được lưu **trước đó** theo cam kết nghiệp vụ.

## 3. Phân biệt ba loại luồng dữ liệu

| Đặc trưng | Cold Flow | StateFlow | SharedFlow |
|---|---|---|---|
| Khi nào nguồn hoạt động? | Thông thường mỗi collector bắt đầu một lượt thực hiện riêng | Là hot flow, lưu một giá trị trạng thái hiện tại | Là hot flow phát dữ liệu tới subscriber theo cấu hình |
| Có giá trị hiện tại bắt buộc? | Không | **Có**, truy cập qua **value** | Không, tùy replay/buffer |
| Khi UI ngừng rồi collect lại | Có thể chạy lại upstream từ đầu | Nhận trạng thái mới nhất | Có thể bỏ lỡ giá trị khi không nghe hoặc nhận giá trị replay |
| Hợp với | Chuỗi lấy dữ liệu theo mỗi lần yêu cầu | Trạng thái liên tục của màn hình | Broadcast/hiệu ứng có quy tắc giao nhận được xác định |
| Rủi ro | Thực hiện lại network hoặc side effect không mong muốn | Giá trị trung gian có thể bị gộp; không phải event log | Bỏ lỡ sự kiện hoặc phát lại sự kiện cũ |

### 3.1. Cold Flow có thể thực thi lại mã khi collect

~~~kotlin
val reportsFlow = flow {
    emit(repository.fetchReports())
}
~~~

Nếu **reportsFlow** là một cold Flow, mỗi lần collector bắt đầu có thể thực hiện lại **fetchReports()**. Điều này có thể hợp lý với việc refresh, nhưng không hợp lý nếu mã bên trong lại **tạo đơn, gửi báo cáo hoặc ghi giao dịch** mỗi khi màn hình STARTED.

**Quy tắc:** dòng dữ liệu phục vụ UI nên chủ yếu **phản ánh trạng thái**; thao tác nghiệp vụ được bắt đầu qua command có kiểm soát, không dựa vào số lần màn hình được hiển thị.

### 3.2. StateFlow giữ trạng thái mới nhất

~~~kotlin
data class ReportsUiState(
    val isLoading: Boolean = true,
    val drafts: List<ReportDraft> = emptyList(),
    val showError: Boolean = false
)
~~~

**ReportDraft** là kiểu dữ liệu miền do dự án định nghĩa. Với StateFlow, collector mới nhận **giá trị state hiện tại** để render ngay. StateFlow có đặc trưng cập nhật trạng thái, không bảo đảm người nghe sẽ nhận mọi biến đổi trung gian khi giá trị đổi rất nhanh. Do vậy, không dùng StateFlow làm bộ đếm sự kiện bắt buộc chính xác nếu không có thiết kế bổ sung.

### 3.3. SharedFlow không mặc nhiên bảo đảm sự kiện

SharedFlow có thể dùng cho các sự kiện như “hiển thị snackbar” hoặc “phát hiệu ứng ngắn”. Với **replay = 0**, màn hình STOPPED có thể **bỏ lỡ** sự kiện được phát trong thời gian không collect. Với replay dương, collector trở lại có thể **nhận lại sự kiện cũ**; điều này nguy hiểm nếu sự kiện là “mở trang” hoặc “xóa một đối tượng”.

Đối với thông báo **phải được người dùng nhận và xử lý**, như xác thực lại hoặc lỗi lưu bản nháp, ưu tiên **trạng thái bền vững hoặc trạng thái UI có quy tắc xác nhận** hơn là một event thoáng qua dễ mất.

## 4. Sai lầm đầu tiên: lifecycleScope.launch thuần túy

~~~kotlin
// Không khuyến nghị để collect Flow liên tục chỉ phục vụ render.
lifecycleScope.launch {
    viewModel.uiState.collect { state ->
        render(state)
    }
}
~~~

**lifecycleScope** tự hủy khi LifecycleOwner DESTROYED; nó **không tự hủy collection khi owner STOPPED**. Màn hình đã không còn đủ điều kiện hiển thị nhưng vẫn có thể nhận state và gọi render, hoặc vẫn duy trì upstream tốn tài nguyên. Dù đôi khi một coroutine riêng tồn tại trong cả lifetime Activity là hợp lý, với **thu thập để vẽ UI**, nên dùng công cụ lifecycle-aware.

Hậu quả thường gặp:

- UI bị cập nhật sau khi rời màn hình hoặc khi View đã bị hủy.
- Listener hoặc truy vấn tốn công việc không cần thiết.
- Fragment sử dụng binding đã hết hiệu lực.
- Nhiều collector nếu lập trình viên tự tạo thêm một job ở mỗi onStart.
- Các hoạt động nghiệp vụ bị nối sai với số lượt hiển thị của màn hình.

## 5. repeatOnLifecycle: bắt đầu, hủy và chạy lại

**repeatOnLifecycle(minActiveState)** chạy một block coroutine mỗi khi lifecycle đạt ngưỡng, **hủy block** khi xuống dưới ngưỡng, và **chạy lại** block khi đạt ngưỡng trở lại.

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
~~~

Đối với UI StateFlow, đây là mẫu phổ biến:

1. Coroutine ngoài nằm trong **lifecycleScope** của owner.
2. Khi lifecycle dưới STARTED, block không hoạt động.
3. Khi đạt STARTED, **collect** bắt đầu và UI nhận trạng thái.
4. Sau **onStop**, block bị hủy cùng collection.
5. Khi quay lại **onStart**, block được thực hiện lại; StateFlow cung cấp giá trị hiện tại.
6. Khi owner DESTROYED, không còn collection gắn với nó.

### 5.1. Phân biệt hủy block và hủy toàn bộ nguồn

| Cấp thực thi | Ai quản lý? | Khi màn hình STOPPED |
|---|---|---|
| **UI collector** | repeatOnLifecycle | Bị hủy vì xuống dưới ngưỡng. |
| **Cold Flow riêng của collector** | Coroutine của lượt collect | Thường bị hủy theo collector nếu upstream hợp tác với cancellation. |
| **Shared upstream qua stateIn/shareIn** | Scope và SharingStarted của nguồn chia sẻ | Có thể còn chạy theo chính sách sharing; không nhất thiết dừng ngay. |
| **WorkManager/repository sync** | Worker và tầng dữ liệu | Không được mặc định bị hủy chỉ vì UI dừng collect. |

Cancellation trong coroutines là **hợp tác**; một đoạn blocking không hỗ trợ hủy có thể khiến cleanup chậm. Ngoài ra, các block lặp lại của cùng một lời gọi repeatOnLifecycle được xử lý **nối tiếp**: lượt mới có thể đợi lượt trước thực sự hoàn tất cleanup. Tránh dùng **finally** chặn vô hạn.

Không yêu cầu **repeatOnLifecycle(INITIALIZED)**: trạng thái này không phải ngưỡng hợp lệ. Đừng dùng các callback onStart/onStop thủ công để nhân bản logic mà API đã cung cấp.

### 5.2. Dòng thời gian ví dụ

~~~text
Mở Báo cáo       Chuyển sang app khác       Quay về        Đóng màn hình
    |                    |                     |                  |
  STARTED             STOPPED                STARTED           DESTROYED
    |                    |                     |                  |
 collect bắt đầu  cancel collect        collect mới      kết thúc owner
    |                    |                     |                  |
  render A        không render UI       nhận state B         ---

Repository/database vẫn có thể đổi A -> B trong lúc không có UI collector.
~~~

## 6. Ví dụ Activity với Android Views

Đặt lời gọi repeatOnLifecycle **một lần trong onCreate**, sau khi cấu hình giao diện:

~~~kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

class ReportsActivity : ComponentActivity() {

    private val viewModel: ReportsViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_reports)

        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.uiState.collect { state ->
                    renderReports(state)
                }
            }
        }
    }

    private fun renderReports(state: ReportsUiState) {
        // Cập nhật loading, danh sách, empty state, lỗi trên View hiện tại.
    }
}
~~~

Đoạn mã minh họa vị trí collect, chưa phải project chạy độc lập: cần có **R.layout.activity_reports**, ReportsViewModel và ReportsUiState. Nếu gọi cùng setup này ở mỗi onStart, rất dễ tạo nhiều coroutine cha còn tồn tại. Cấu trúc **đăng ký một lần, tự lặp theo lifecycle** làm việc dễ kiểm tra hơn.

## 7. Fragment: gắn collection với vòng đời View

Fragment dùng XML, View Binding hoặc RecyclerView cần đặc biệt tránh giữ View cũ sau **onDestroyView**. Hãy collect qua **viewLifecycleOwner.lifecycleScope** và **viewLifecycleOwner.repeatOnLifecycle** trong **onViewCreated**.

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

class ReportsFragment : Fragment(R.layout.fragment_reports) {

    private val viewModel: ReportsViewModel by viewModels()

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.uiState.collect { state ->
                    renderInto(view, state)
                }
            }
        }
    }

    private fun renderInto(root: View, state: ReportsUiState) {
        // Chỉ cập nhật View được tạo ở lần onViewCreated này.
    }
}
~~~

Khi View bị hủy, View lifecycle DESTROYED nên các collector phục vụ View cũ kết thúc. Nếu dùng View Binding, vẫn phải **đặt biến binding thành null ở onDestroyView theo quy ước dự án**, không giữ tham chiếu view trong ViewModel.

### 7.1. Hai Flow không được collect tuần tự vô hạn

~~~kotlin
// Sai nếu cả hai flow liên tục phát và không hoàn tất.
repeatOnLifecycle(Lifecycle.State.STARTED) {
    viewModel.uiState.collect { renderState(it) }
    viewModel.bannerFlow.collect { renderBanner(it) }
}
~~~

Lệnh **collect** đầu có thể không bao giờ trả về nên luồng thứ hai không được thu thập. Cách đúng là **launch hai coroutine con**:

~~~kotlin
repeatOnLifecycle(Lifecycle.State.STARTED) {
    launch {
        viewModel.uiState.collect { renderState(it) }
    }
    launch {
        viewModel.bannerFlow.collect { renderBanner(it) }
    }
}
~~~

Các coroutine con thuộc block repeatOnLifecycle nên cùng được hủy khi STOPPED. Nếu các luồng cùng tạo nên một trạng thái nhất quán của màn hình, cân nhắc **combine ở ViewModel** thay vì phân tán logic kết hợp ở UI.

## 8. flowWithLifecycle và launchWhenStarted

Với một Flow, AndroidX có **flowWithLifecycle** để thêm ngưỡng lifecycle vào pipeline:

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.flowWithLifecycle
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch

lifecycleScope.launch {
    viewModel.uiState
        .flowWithLifecycle(lifecycle, Lifecycle.State.STARTED)
        .collect { state -> render(state) }
}
~~~

**Khi nào dùng?** Với một luồng cần nối operator và lifecycle-aware collection. Tuy nhiên, **flowWithLifecycle** có hành vi của một flow trung gian; vị trí các operator trước/sau nó có thể ảnh hưởng công việc tiếp tục trong lúc lifecycle dừng. Với **nhiều Flow độc lập**, repeatOnLifecycle cùng các launch con thường rõ ràng và ít gây nhầm lẫn hơn.

Những API cũ như **launchWhenStarted/launchWhenResumed** không được khuyến nghị làm mẫu mặc định cho collection hiện đại: chúng có thể **tạm dừng coroutine** thay vì hủy upstream như repeatOnLifecycle, khiến nguồn dữ liệu vẫn giữ tài nguyên khi màn hình không hiển thị. Không sửa lỗi này bằng một vòng polling tự kiểm tra lifecycle.

## 9. Compose: collectAsStateWithLifecycle

Với **Jetpack Compose**, thông thường không cần viết repeatOnLifecycle để vẽ StateFlow. AndroidX cung cấp **collectAsStateWithLifecycle** trong **lifecycle-runtime-compose**, giúp chuyển Flow/StateFlow thành Compose State và thu thập theo lifecycle.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun ReportsScreen(viewModel: ReportsViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column {
        if (state.isLoading) {
            CircularProgressIndicator()
        }
        Text("Số bản nháp: " + state.drafts.size)
        if (state.showError) {
            Text("Không tải được dữ liệu")
        }
    }
}
~~~

Đây là mẫu tối giản về collection; chuỗi UI thật phải bản địa hóa, đồng thời bổ sung trạng thái danh sách rỗng, offline và accessibility phù hợp.

### 9.1. Tác dụng của collectAsStateWithLifecycle

- Với **StateFlow**, giá trị ban đầu là **value** hiện tại của flow.
- Với **Flow** chưa có state sẵn, overload có thể cần **initialValue** theo ngữ nghĩa giao diện.
- Mặc định trên Android thường dùng **minActiveState = STARTED**, có thể thay đổi có chủ đích nếu tác vụ cần.
- Khi lifecycle xuống dưới ngưỡng, collection bị hủy; khi đạt ngưỡng trở lại, nó tiếp tục bằng một lượt thu thập mới.
- Compose State mới khiến các composable cần thiết được **recompose**.

**Đừng nhầm recomposition với lifecycle restart:** một composable có thể recompose nhiều lần khi state thay đổi, nhưng không có nghĩa tự tạo một collector mới mỗi lần với API phù hợp. Khi một destination rời composition rồi trở lại, collector có thể được tạo lại; sở hữu ViewModel/repository tùy phạm vi điều hướng.

### 9.2. collectAsState khác gì?

**collectAsState** thông thường gắn collection với composition, nhưng **không tự áp dụng ngưỡng Android Lifecycle** như collectAsStateWithLifecycle. Có ngữ cảnh khác có thể phù hợp với collectAsState, nhưng với state màn hình Android, ưu tiên cách thu thập lifecycle-aware khi sử dụng AndroidX Lifecycle.

Trong **Navigation Compose**, mỗi destination/back stack entry có thể có lifecycle riêng. Không nên cố truyền một Activity LifecycleOwner làm lifecycle cho mọi destination nếu phần UI đã có owner thích hợp; Activity vẫn STARTED không có nghĩa mọi màn hình nằm trong back stack đang hiển thị.

## 10. Tạo StateFlow trong ViewModel từ repository

Một cấu trúc dễ duy trì:

~~~mermaid
flowchart TD
    DB["Room / nguồn dữ liệu cục bộ"] --> REPO["ReportRepository.observeDrafts"]
    SERVER["Máy chủ"] --> SYNC["Cơ chế đồng bộ theo chính sách"]
    SYNC --> DB
    REPO --> VM["ViewModel: map, combine, stateIn"]
    VM --> SF["StateFlow<ReportsUiState>"]
    SF --> UI["UI collect khi lifecycle >= STARTED"]
    UI --> RENDER["Render đúng dữ liệu"]
    UI --> ACTION["Lệnh người dùng: Lưu / Gửi"]
    ACTION --> REPO
    ACTION --> SYNC
~~~

Luồng **quan sát để render** là khác với luồng **thực hiện lệnh**. Worker đồng bộ có thể cập nhật database khi màn hình không hiển thị; khi trở lại, StateFlow mới nhất được thu thập để render. UI không cần liên tục hoạt động để bảo toàn dữ liệu nghiệp vụ.

### 10.1. Ví dụ Kotlin: Flow của repository → StateFlow của ViewModel

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

data class ReportDraft(
    val id: String,
    val title: String,
    val isSynced: Boolean
)

data class ReportsUiState(
    val isLoading: Boolean = true,
    val drafts: List<ReportDraft> = emptyList(),
    val showError: Boolean = false
)

interface ReportRepository {
    fun observeDrafts(): Flow<List<ReportDraft>>
    suspend fun saveDraft(draft: ReportDraft)
}

class ReportsViewModel(
    repository: ReportRepository
) : ViewModel() {

    val uiState: StateFlow<ReportsUiState> =
        repository.observeDrafts()
            .map { drafts ->
                ReportsUiState(
                    isLoading = false,
                    drafts = drafts
                )
            }
            .catch {
                emit(
                    ReportsUiState(
                        isLoading = false,
                        showError = true
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = ReportsUiState()
            )
}
~~~

**Lưu ý triển khai:** ViewModel trên cần được tạo qua cơ chế factory/DI hỗ trợ tham số repository; không có constructor rỗng. Repository thực tế có thể dùng Room để phát Flow quan sát database. Khi phát sinh lỗi, dự án phải quyết định retry/khôi phục và không che mất dữ liệu cũ một cách không cần thiết; ví dụ **catch** chỉ minh họa chuyển lỗi upstream thành trạng thái UI.

### 10.2. Vì sao dùng stateIn và WhileSubscribed?

**stateIn** chuyển Flow upstream thành StateFlow được chia sẻ trong **viewModelScope**. Với **SharingStarted.WhileSubscribed(5_000)**:

1. Upstream được thu thập khi có subscriber theo chính sách sharing.
2. Khi subscriber cuối rời đi, upstream có thể tiếp tục khoảng **5 giây** rồi mới dừng.
3. Nếu người dùng trở lại trong khoảng ngắn, có thể tránh tắt/bật upstream không cần thiết.
4. StateFlow vẫn lưu giá trị hiện tại; khi UI collect trở lại, có state để vẽ.

Con số **5 giây là ví dụ cấu hình**, không phải một yêu cầu của Android. Chọn timeout dựa trên chi phí upstream và hành vi thực tế; không kéo dài timeout vô hạn chỉ để che một thiết kế repository phát request quá nhiều.

### 10.3. So sánh chế độ chia sẻ

| SharingStarted | Hành vi khái quát | Cần cân nhắc |
|---|---|---|
| **WhileSubscribed** | Upstream theo subscription và thời gian chờ cấu hình | Phù hợp với nhiều UI state nếu có thể ngừng upstream lúc không ai nghe. |
| **Eagerly** | Bắt đầu ngay trong scope chia sẻ | Có thể tốn tài nguyên ngay cả khi màn hình chưa mở. |
| **Lazily** | Khởi động khi có subscriber đầu tiên và duy trì theo lifetime scope | Không tự bảo đảm dừng khi UI đã rời đi. |

Một stateIn trong ViewModel **không làm dữ liệu sống qua process death**; dữ liệu cần được giữ trong repository/database, sau đó ViewModel mới được tạo có thể khôi phục.

## 11. Lựa chọn STARTED hoặc RESUMED có căn cứ

| Tác vụ | Ngưỡng/cơ chế thường phù hợp | Vì sao |
|---|---|---|
| Danh sách, trạng thái loading/error/offline | **STARTED** | Cần cập nhật khi màn hình đủ điều kiện hiển thị. |
| Compose hiển thị StateFlow | **collectAsStateWithLifecycle**, mặc định STARTED | Đúng vòng đời màn hình, giảm công việc khi stop. |
| Một hoạt động thực sự chỉ nên chạy lúc tương tác/focus | Có thể **RESUMED** | Cần quan sát cả điều kiện đa cửa sổ và các overlay. |
| Camera preview, sensor có chi phí lớn | Lifecycle theo tài nguyên/SDK cụ thể | Không chỉ dựa vào collector UI thông thường. |
| Lưu bản nháp sau người dùng bấm Lưu | **Repository/command**, không phụ thuộc collector | Không được cancel hoặc lặp chỉ do chuyển app. |
| Đồng bộ nền theo mạng | **Worker/dữ liệu bền vững** | Android hạn chế nền; UI chỉ xem kết quả đúng. |

Không dùng RESUMED như “mặc định tối ưu hơn” STARTED. Khi Activity chỉ PAUSED nhưng vẫn STARTED, giao diện có thể còn hiển thị và có lợi từ cập nhật. Ngược lại, không thu thập camera không cần thiết ở STARTED nếu chính SDK/hành vi sản phẩm yêu cầu quản lý chặt hơn.

## 12. Tách collection khỏi lưu dữ liệu và tác vụ nền

Đây là **phản ví dụ**:

~~~kotlin
// Sai: repeatOnLifecycle có thể chạy lại sau mỗi lần màn hình start.
repeatOnLifecycle(Lifecycle.State.STARTED) {
    repository.uploadPendingReports()
    viewModel.uiState.collect { render(it) }
}
~~~

Mỗi lần màn hình STOPPED rồi STARTED, block có thể gọi lại **uploadPendingReports()**. Nếu backend không có idempotency, có nguy cơ tạo dữ liệu trùng. Nếu người dùng rời màn hình lúc đang upload, công việc quan trọng có thể bị hủy giữa chừng theo lifecycle.

### 12.1. Phân chia nguồn sở hữu

| Công việc | Nơi bắt đầu/sở hữu | Điều kiện đúng |
|---|---|---|
| Render danh sách | UI collect StateFlow theo lifecycle | Ngừng cập nhật khi màn hình không đủ điều kiện hiển thị. |
| Lưu bản nháp | User action → ViewModel/repository | Chỉ báo đã lưu sau khi lưu bền vững thành công. |
| Xếp hàng gửi | Repository hoặc bộ điều phối công việc | Ghi nhận bền vững, tránh enqueue trùng. |
| Đồng bộ theo mạng | WorkManager hoặc cơ chế OS phù hợp | Có retry/backoff, idempotency và xử lý hết hạn xác thực. |
| Hiển thị trạng thái server | UI đọc nguồn dữ liệu đáng tin cậy | Không nhầm “đã gửi request” với “server đã nhận”. |

**WorkManager** lập lịch công việc nền theo ràng buộc và chính sách OS; nó **không bảo đảm chạy ngay hay đúng thời điểm chính xác**. Khi người dùng quay lại, UI cần hiển thị trạng thái đã lưu, chờ, đang xử lý hoặc đã xác nhận từ repository, chứ không đoán từ việc màn hình vừa được mở.

### 12.2. So sánh coroutine scope

- **lifecycleScope:** sống theo Activity/Fragment view owner; phù hợp thu thập phục vụ UI.
- **viewModelScope:** sống theo ViewModel, thường phù hợp xử lý state/các lệnh gắn màn hình; kết thúc khi ViewModel được clear.
- **Application scope riêng:** có thể sống lâu hơn màn hình nhưng vẫn chết cùng tiến trình; cần ownership, cancellation và error policy rõ.
- **Cơ sở dữ liệu/WorkManager:** quản lý dữ liệu và công việc theo cơ chế bền vững phù hợp hơn với yêu cầu qua process death.

Không dùng **GlobalScope** như giải pháp chữa nhanh cho việc lifecycleScope bị hủy; nó làm mất sở hữu cấu trúc, khó xử lý lỗi và không bảo đảm bền vững qua tiến trình.

## 13. Sự kiện thoáng qua, snackbar và điều hướng

Một StateFlow tốt cho danh sách/điều kiện hiển thị không nhất thiết phù hợp với một sự kiện “Mở trang chi tiết ngay” hoặc “Hiện snackbar một lần”.

| Loại dữ liệu | Hướng thiết kế | Rủi ro khi stop/start |
|---|---|---|
| Danh sách báo cáo và trạng thái đồng bộ | **StateFlow<UiState>** | Nhận lại state mới nhất khi quay lại, nhưng không phải mọi trạng thái trung gian. |
| Snackbar thông tin có thể bỏ qua | SharedFlow hoặc hiệu ứng UI theo policy | Sự kiện có thể rơi nếu UI đang STOPPED. |
| Lỗi lưu bắt buộc phải giải quyết | State có đánh dấu lỗi/chưa xác nhận | Không được để sự kiện biến mất khi app vào nền. |
| Cần đăng nhập lại | Authentication/session state | Không bỏ qua chỉ vì collector không nghe lúc hết phiên. |
| Điều hướng sau một lệnh | Navigation command có định danh/ràng buộc rõ | Dễ lặp nếu replay một event cũ khi tạo lại màn hình. |

### 13.1. Collect hiệu ứng trong Compose

Với một Flow sự kiện **cho phép bỏ lỡ** khi màn hình không hoạt động, có thể dùng LaunchedEffect và lifecycle:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.flow.Flow

@Composable
fun ReportMessageEffects(
    messages: Flow<String>,
    showMessage: suspend (String) -> Unit
) {
    val owner = LocalLifecycleOwner.current

    LaunchedEffect(owner, messages, showMessage) {
        owner.lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
            messages.collect { message ->
                showMessage(message)
            }
        }
    }
}
~~~

Đoạn này là **ví dụ cấu trúc**. Trong ứng dụng thật, callback/đối tượng SnackbarHostState phải có identity được quản lý đúng qua recomposition. Trường hợp việc giao nhận sự kiện là bắt buộc, đừng dùng sự kiện ephemeral như một cơ chế đảm bảo. Nếu SharedFlow cấu hình **replay = 1**, một sự kiện điều hướng cũ có thể bị phát lại sau khi quay lại; với **replay = 0**, sự kiện có thể mất. Giải pháp là quyết định **sự kiện hay trạng thái cần xác nhận**, không chỉ điều chỉnh replay.

## 14. Cancellation, upstream và lỗi thường gặp

### 14.1. CallbackFlow và listener

Nếu repository xây **callbackFlow** dựa trên listener, cần tháo đăng ký callback trong **awaitClose** khi flow không còn được thu thập và sở hữu callback đó. Nếu không, mỗi lần màn hình STARTED có thể đăng ký thêm một listener mà không giải phóng. Tuy nhiên, khi upstream đã được chia sẻ bằng **stateIn/shareIn**, việc UI ngừng collect không nhất thiết hủy listener **ngay**, vì chính sách SharingStarted còn quản lý subscription của nguồn.

### 14.2. Bảo toàn cancellation

Coroutines dùng **CancellationException** như một tín hiệu vòng đời, không phải lỗi mạng cần nuốt. Nếu viết catch thủ công, phải chuyển tiếp cancellation:

~~~kotlin
import kotlinx.coroutines.CancellationException

suspend fun loadSafely(): LoadResult {
    return try {
        LoadResult.Success(loadReports())
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (error: Exception) {
        LoadResult.Failure
    }
}
~~~

Đây là mã phác thảo; các kiểu **LoadResult** và hàm **loadReports** phải được dự án định nghĩa. Trong Flow, operator **catch** đã có semantics xử lý exception từ upstream và cancellation; vẫn cần kiểm tra các catch tự viết ở repository hoặc callback để không biến cancellation thành lỗi thông thường.

### 14.3. collectLatest không phù hợp cho mọi công việc

**collectLatest** hủy việc xử lý phần tử trước khi có phần tử mới. Nó có ích cho tính toán/trình bày có thể bỏ qua khi dữ liệu mới đến, nhưng **không thích hợp để dùng làm nơi ghi giao dịch quan trọng** vì một giá trị mới có thể hủy công việc cũ giữa chừng. Thao tác lưu, gửi, thanh toán phải là command với semantics rõ.

### 14.4. Thận trọng với request lặp

Nếu mỗi lần STARTED làm một cold Flow gọi mạng từ đầu, người dùng chuyển app nhiều lần có thể tạo nhiều request. Hãy thiết kế **cache, chính sách refresh, retry và chia sẻ upstream** ở nơi thích hợp. Không để lifecycle event vô tình điều khiển giao dịch. Nếu cần refresh chủ động khi trở lại, xác định rõ thời hạn dữ liệu và chống request đồng thời.

### 14.5. Không giữ reference UI ở tầng dữ liệu

ViewModel/repository không nên giữ Activity, Fragment binding hoặc View để render trực tiếp. Hãy phát **dữ liệu và trạng thái**, để UI theo vòng đời nhận và hiển thị. Giữ tham chiếu tới View cũ có thể gây memory leak và lỗi điều hướng.

## 15. Kết hợp nhiều nguồn thành một UI state

Màn hình có thể quan sát **Room drafts**, trạng thái mạng, trạng thái worker và bộ lọc. Nếu các nguồn cần được diễn giải cùng nhau, ViewModel có thể dùng **combine** để phát một UiState:

~~~kotlin
val combinedState = combine(
    repository.observeDrafts(),
    syncRepository.observeSyncStatus(),
    filterState
) { drafts, syncStatus, filter ->
    ReportsUiState(
        isLoading = false,
        drafts = applyFilter(drafts, filter),
        syncStatus = syncStatus
    )
}.stateIn(
    viewModelScope,
    SharingStarted.WhileSubscribed(5_000),
    ReportsUiState()
)
~~~

Đây là **phác thảo**, chưa phải đoạn mã độc lập: **syncStatus**, kiểu filter, hàm applyFilter và các repository phải được định nghĩa và bổ sung trường tương ứng vào ReportsUiState trước khi dùng. **combine** tạo trạng thái từ các giá trị mới nhất của các nguồn, giúp UI ít phải giữ logic kết hợp. Tuy nhiên, worker status **SUCCEEDED** không tự chứng minh bản ghi được backend xác nhận nếu quy trình nghiệp vụ chưa đối chiếu kết quả.

## 16. Bảng chọn API nhanh

| Tình huống | API/hướng thường phù hợp | Chú ý |
|---|---|---|
| Activity dùng Views, một Flow | **lifecycleScope + repeatOnLifecycle(STARTED)** | Đăng ký một lần ở onCreate. |
| Fragment cập nhật View | **viewLifecycleOwner.lifecycleScope + repeatOnLifecycle** | Không dùng Fragment lifecycle để giữ binding. |
| Nhiều Flow liên tục | **repeatOnLifecycle**, mỗi Flow một launch con | Không collect tuần tự vô hạn. |
| Compose hiển thị StateFlow | **collectAsStateWithLifecycle()** | Dùng LifecycleOwner của màn hình/destination phù hợp. |
| Compose hiển thị cold Flow không có giá trị sẵn | **collectAsStateWithLifecycle(initialValue = ...)** | Chọn initial state có ý nghĩa. |
| Một Flow và pipeline operator | **flowWithLifecycle** | Xem vị trí operator và lifetime trung gian. |
| Hiệu ứng UI không bắt buộc giao nhận | **LaunchedEffect + repeatOnLifecycle** hoặc thiết kế khác theo policy | Nhận diện nguy cơ miss/replay. |
| Công việc chỉ nên diễn ra lúc tương tác | Có thể dùng **RESUMED** | Đánh giá đa cửa sổ và khả năng còn hiển thị. |
| Lưu nháp và đồng bộ | **Repository/database/WorkManager** | Bền vững và idempotency, độc lập UI collection. |

**So với LiveData:** **LiveData.observe(owner, observer)** có cơ chế tự quản lý observer theo LifecycleOwner. Khi chuyển sang Flow, **lifecycleScope.launch { collect(...) }** không tự cho semantics giống LiveData; cần API lifecycle-aware như bài này.

## 17. Kiểm thử khi màn hình stop/start

### 17.1. Ma trận

| Tình huống | Cách kích hoạt | Kết quả mong đợi |
|---|---|---|
| UI chưa STARTED | Tạo owner ở CREATED | Không bắt đầu render UI Flow. |
| Lần đầu STARTED | Mở màn hình | Thu thập và hiển thị state hiện tại. |
| STOPPED | Chuyển ứng dụng, owner xuống dưới STARTED | Hủy collector UI, không render khi stop. |
| Quay lại STARTED | Khôi phục màn hình | Tạo lại collection và vẽ StateFlow mới nhất. |
| Fragment hủy View | Điều hướng gây onDestroyView | Collector của View cũ kết thúc, không giữ binding cũ. |
| Hai Flow song song | Đổi danh sách và banner | Cả hai được hiển thị khi active. |
| Cold Flow có log start | Stop/start hai lần | Có thể start lại upstream; không gửi lệnh ghi trùng. |
| stateIn WhileSubscribed | UI stop rồi quay ngay | Upstream có thể còn chạy trong timeout; không nhầm là leak. |
| Dữ liệu đổi khi app nền | Worker cập nhật Room | UI đọc được state mới khi quay lại. |
| Process death | Lưu nháp rồi để OS kết thúc tiến trình | Bản nháp phục hồi từ DB; không cần StateFlow cũ. |
| Mạng mất | UI ngừng collect trong khi upload chờ | Lưu trữ vẫn bền vững; trạng thái không báo gửi thành công sai. |
| Event snackbar khi STOPPED | Phát SharedFlow replay=0 | Cho phép bỏ lỡ nếu đó là policy; lỗi bắt buộc không được mất. |

### 17.2. Test với điều khiển lifecycle

Có thể dùng AndroidX **TestLifecycleOwner** trong thư viện kiểm thử vòng đời, kết hợp **kotlinx-coroutines-test** và một Flow giả. Kiểm thử nên chủ động điều khiển trạng thái:

~~~text
Given owner ở CREATED và StateFlow(value = A)
When chuyển owner sang STARTED
Then UI collector nhận A

When chuyển owner xuống CREATED
And cập nhật StateFlow sang B
Then render không chạy trong giai đoạn dưới STARTED

When chuyển owner lại STARTED
Then UI collector nhận B
And tổng số collector đang hoạt động không bị nhân đôi
~~~

Trong unit test, dùng test dispatcher/scheduler thích hợp để chạy coroutines và kiểm tra cancellation; **tránh Thread.sleep** làm phép kiểm thử phụ thuộc thời gian máy. Kiểm tra số lượt render, subscribe/cancel hoặc kết quả UI, không đòi StateFlow phát từng giá trị trung gian như event queue.

### 17.3. Gherkin mô tả hành vi người dùng

~~~gherkin
Feature: Thu thập dữ liệu theo vòng đời màn hình Android

  Scenario: Ngừng render khi Activity bị stop
    Given kỹ thuật viên đang xem màn hình Báo cáo
    And lifecycle của màn hình đang STARTED
    When kỹ thuật viên chuyển sang ứng dụng khác và màn hình bị STOPPED
    Then collection phục vụ UI bị hủy
    And không có cập nhật lên View đã bị hủy

  Scenario: Quay lại nhận trạng thái mới nhất
    Given màn hình Báo cáo không còn STARTED
    And repository đã cập nhật báo cáo A thành "Đã đồng bộ"
    When kỹ thuật viên quay lại màn hình
    Then UI hiển thị trạng thái mới nhất của A
    And không tạo hai collector trùng cho cùng màn hình

  Scenario: Bản nháp sống qua process death
    Given kỹ thuật viên đã lưu thành công một bản nháp trên thiết bị
    When hệ điều hành kết thúc tiến trình lúc app ở nền
    And kỹ thuật viên mở ứng dụng lại
    Then bản nháp được nạp từ nguồn lưu trữ bền vững
    And không cần giữ StateFlow của tiến trình cũ

  Scenario: Chuyển ứng dụng không tự tạo giao dịch gửi
    Given báo cáo A đang chờ đồng bộ
    When kỹ thuật viên stop và start màn hình nhiều lần
    Then collection không tự tạo thêm giao dịch upload trùng
    And chỉ hiển thị "Đã đồng bộ" sau xác nhận của máy chủ
~~~

### 17.4. Cần thử trên thiết bị thật

Emulator hữu ích để kiểm tra logic, nhưng nên thử thêm trên thiết bị Android thật:

1. Chuyển sang ứng dụng khác, mở notification shade, khóa màn hình; phân biệt PAUSED và STOPPED bằng log.
2. Điều hướng ra khỏi Fragment để hủy View, quay lại và kiểm tra binding không bị truy cập cũ.
3. Kiểm tra đa cửa sổ nếu thiết bị hỗ trợ; quyết định STARTED/RESUMED có phù hợp không.
4. Lưu nháp, đưa app vào nền, thử tình huống **process death** rồi mở lại để đối chiếu dữ liệu.
5. Mất mạng trong khi gửi, kiểm tra work status và xác nhận máy chủ sau khi có mạng.
6. Đảm bảo không rò thông tin báo cáo, token hoặc nội dung riêng tư trong log debug.

**Force stop do người dùng thực hiện** không đồng nhất với mọi trường hợp OS kill process vì thiếu tài nguyên; WorkManager và callback có thể chịu quy tắc khác nhau. Ghi rõ tình huống khi đánh giá kết quả.

## 18. Quan sát subscription khi debug

Để thấy một Flow được subscribe/cancel khi nào, có thể thêm log ở tầng cần chẩn đoán:

~~~kotlin
val debugFlow = repository.observeDrafts()
    .onStart { Log.d("ReportsFlow", "upstream subscribed") }
    .onCompletion { cause ->
        Log.d("ReportsFlow", "upstream completed or cancelled: " + cause)
    }
~~~

**Phân biệt log upstream với log UI collector:** nếu Flow được **stateIn(WhileSubscribed(5_000))** chia sẻ ở ViewModel, upstream có thể tiếp tục trong thời gian chờ sau khi UI ngừng collect. Điều này không tự chứng minh memory leak. Đặt log đúng tầng, đếm collector, theo dõi Job và đối chiếu thời điểm lifecycle để tìm nguyên nhân thật.

Không đưa nội dung bản nháp nhạy cảm, ảnh riêng tư hoặc token lên log. Chỉ log định danh kỹ thuật an toàn khi cần.

## 19. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| lifecycleScope.launch collect trực tiếp cho UI | Vẫn nhận dữ liệu sau STOPPED | Dùng repeatOnLifecycle hoặc collectAsStateWithLifecycle. |
| Fragment collect với Fragment lifecycle để cập nhật binding | Có thể chạm View đã hủy | Dùng viewLifecycleOwner. |
| Mỗi onStart tạo thêm collector | Có nguy cơ trùng subscription | Đăng ký một repeatOnLifecycle ở onCreate/onViewCreated. |
| Collect hai Flow tuần tự | Flow đầu vô hạn chặn Flow sau | Tạo launch con hoặc combine ở ViewModel. |
| Dùng launchWhenStarted như thay thế ngang bằng | Có thể chỉ suspend chứ không hủy upstream | Dùng API cancel/restart được khuyến nghị. |
| Đặt lệnh upload trong block repeat | Gửi lại khi màn hình STARTED | Tách command/worker và idempotency. |
| Lưu nháp trong StateFlow là đủ | Mất khi process death | Lưu xuống database/tệp bền vững. |
| SharedFlow replay=1 cho navigation event | Điều hướng lặp sau khi quay lại | Chọn route/state và policy tiêu thụ rõ. |
| SharedFlow replay=0 cho lỗi bắt buộc xử lý | Lỗi bị bỏ lỡ khi STOPPED | Biểu diễn thành trạng thái cần xác nhận. |
| Catch cancellation thành lỗi mạng | Phá cơ chế hủy có cấu trúc | Ném lại CancellationException. |
| collectLatest dùng để thực hiện giao dịch | Công việc có thể bị hủy giữa chừng | Đặt giao dịch ở repository/command thích hợp. |
| Coi stop UI collector là stop WorkManager | Thiết kế đồng bộ sai và mất trạng thái | Quản lý worker và database riêng. |
| Coi Activity lifecycle bằng mọi Compose destination | Màn hình back stack có thể thu thập sai | Dùng LifecycleOwner của destination phù hợp. |
| Chỉ test xoay màn hình | Không chứng minh STOPPED và process death | Test nhiều vòng đời và thiết bị thật. |

## 20. Bài thực hành: màn hình Báo cáo hiện trường

### Bối cảnh

Nhóm xây app **FieldNotes** bằng Kotlin, có một phần giao diện Jetpack Compose và một Fragment dùng XML. Nhân viên xem danh sách bản nháp, lưu báo cáo trong bộ nhớ bền vững, nhận cập nhật từ worker đồng bộ và thường xuyên chuyển ứng dụng để gọi điện hoặc tra cứu tài liệu.

Điều kiện bắt buộc:

- Bản nháp đã được báo **“Đã lưu trên thiết bị”** phải tồn tại sau process death.
- Trạng thái **“Đã đồng bộ”** chỉ xuất hiện sau xác nhận phù hợp từ máy chủ.
- Việc chuyển app nhiều lần không tạo giao dịch đồng bộ trùng lặp.
- Fragment không được cập nhật binding/View cũ sau onDestroyView.

### Nhiệm vụ

1. Vẽ sơ đồ **database → repository Flow → ViewModel StateFlow → UI** và chỉ rõ một đường riêng cho lệnh **Lưu** và đồng bộ.
2. Viết mẫu thu thập trong Activity theo **repeatOnLifecycle(STARTED)**.
3. Viết Fragment XML dùng **viewLifecycleOwner.lifecycleScope** và hai Flow thu thập song song.
4. Viết composable dùng **collectAsStateWithLifecycle** để hiển thị loading/drafts/error.
5. So sánh **cold Flow, StateFlow, SharedFlow** khi collector STOPPED và được tạo lại.
6. Giải thích khi nào **RESUMED** có thể hợp lý hơn STARTED, kèm rủi ro áp dụng đại trà.
7. Thiết kế một policy cho sự kiện snackbar và một policy cho lỗi bắt buộc người dùng xử lý.
8. Giải thích vì sao **WhileSubscribed(5_000)** có thể còn upstream subscription một lúc sau khi không còn UI collector.
9. Viết ít nhất **năm test case** gồm stop/start, onDestroyView, mất mạng, process death và sự kiện phát khi không có collector.
10. Đề xuất cách quan sát lỗi lặp request khi kỹ thuật viên liên tục chuyển app.

### Gợi ý tự đối chiếu

- Render là **consumer** của trạng thái, không phải nơi thực hiện giao dịch upload.
- StateFlow cho màn hình một **trạng thái hiện tại**; không bảo đảm giao nhận mọi event.
- Lựa chọn LifecycleOwner chính xác với UI đang sở hữu View.
- Có đúng một cơ chế thu thập sống theo màn hình, tránh nhân đôi listener.
- Bản nháp lưu bền vững và đồng bộ được quản lý tách khỏi lifetime collector.
- Kiểm thử dữ liệu ở repository và trên backend, không chỉ nhìn snackbar.
- Trường hợp retry phải chống trùng; công việc nền tuân theo giới hạn Android.

## 21. Câu hỏi tự kiểm tra

1. **Vì sao lifecycleScope.launch chưa đủ cho Flow cập nhật UI?** Vì lifecycleScope không tự dừng collection khi STOPPED.
2. **repeatOnLifecycle làm gì khi xuống dưới ngưỡng?** Hủy block thu thập và chạy lại khi lifecycle đạt ngưỡng.
3. **Vì sao Fragment cần viewLifecycleOwner?** Vì View có thể bị hủy trước Fragment.
4. **StateFlow có giữ mọi event khi UI dừng không?** Không; giữ state hiện tại, không phải hàng đợi sự kiện.
5. **Có nên đặt upload trong repeatOnLifecycle?** Không, block có thể được chạy lại gây upload trùng.
6. **WorkManager có bảo đảm đồng bộ đúng giờ khi UI stop không?** Không; OS và constraints quyết định thời điểm thích hợp.
7. **Compose API nào phù hợp để hiển thị StateFlow?** collectAsStateWithLifecycle.
8. **STARTED và RESUMED khác nhau thế nào?** RESUMED là trạng thái tương tác cao hơn; màn hình STARTED có thể vẫn hiển thị dù chưa resumed.
9. **Vì sao SharedFlow replay=1 nguy hiểm với lệnh điều hướng?** Có thể phát lại lệnh cũ khi collector được tạo lại.
10. **Dữ liệu nào phải sống qua process death?** Những dữ liệu nghiệp vụ đã được ứng dụng cam kết lưu, chẳng hạn bản nháp đã xác nhận ghi bền vững.

## 22. Nguồn tham khảo kỹ thuật

- [Android Developers — Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines): repeatOnLifecycle, flowWithLifecycle và các scope.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): StateFlow, SharedFlow, stateIn và chia sẻ upstream.
- [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state): thu thập trạng thái phục vụ render.
- [Android Developers — Lifecycle](https://developer.android.com/topic/libraries/architecture/lifecycle): LifecycleOwner và trạng thái vòng đời.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền và các ràng buộc.

Phiên bản thư viện AndroidX, Kotlin Coroutines, Compose và API kiểm thử có thể thay đổi. Khi áp dụng ví dụ, cần đối chiếu phiên bản trong dự án, yêu cầu minSdk và hướng dẫn migration phù hợp.

## 23. Tổng kết

**Thu thập dữ liệu theo trạng thái hiển thị giúp màn hình nhận đúng dữ liệu khi cần và ngừng công việc quan sát khi không phù hợp.** Với Android Views, dùng **repeatOnLifecycle(STARTED)**; với Fragment cập nhật View, dùng **viewLifecycleOwner**; với Jetpack Compose, ưu tiên **collectAsStateWithLifecycle** cho trạng thái giao diện. Phân biệt **cold Flow, StateFlow và SharedFlow** để hiểu việc hủy, tạo lại, nhận giá trị mới nhất hoặc bỏ lỡ event. Đồng thời, **không để công việc lưu bản nháp, xác nhận server hoặc đồng bộ nền phụ thuộc vào collection của màn hình**. Repository, lưu trữ bền vững, idempotency và kiểm thử đa tình huống là phần không thể thiếu để ứng dụng Android duy trì trải nghiệm nhất quán qua chuyển ứng dụng, cuộc gọi, mất mạng, onDestroyView và process death.
