# Giảm công việc mạng và nền không cần thiết

> **Chương:** Tối ưu và tương thích  
> **Phạm vi:** Ứng dụng Android bằng **Kotlin và Jetpack Compose**, màn hình dùng **ViewModel/StateFlow**, dữ liệu ghi chú được lưu bằng **Room**, đồng bộ ngoại tuyến qua **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và chuẩn bị phát hành qua Google Play. Bài này tập trung vào việc **loại bỏ yêu cầu mạng, lần đánh thức nền và tác vụ trùng không tạo thêm giá trị**, nhưng vẫn giữ tính bền vững, bảo mật và khả năng đồng bộ chính xác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **công việc cần làm ngay**, **công việc có thể trì hoãn**, **công việc thừa** và **công việc bắt buộc để giữ tính đúng của dữ liệu**.
2. Nhận diện các nguồn request/Worker thừa: mạng được gọi từ Composable khi recompose, tìm kiếm theo từng ký tự, refresh trùng màn hình, polling liên tục, enqueue cho từng thao tác lưu, retry không kiểm soát và Worker không có việc.
3. Tách **lưu trên thiết bị** khỏi **đồng bộ với server**: commit Room trước; outbox là nguồn sự thật cho những thay đổi chưa ACK.
4. Dùng **debounce**, **distinctUntilChanged**, **flatMapLatest**, cache HTTP, **ETag/If-None-Match**, phân trang và **batching** ở những vị trí thích hợp; biết khi nào các kỹ thuật này có thể làm mất dữ liệu.
5. Lập lịch qua **WorkManager unique work**, cấu hình **NetworkType** và những constraints phù hợp; hiểu Doze, App Standby, quota, thời gian chạy không chính xác và giới hạn tác vụ expedited.
6. Thiết kế **coalescing outbox** an toàn: cùng một ghi chú có nhiều bản sửa chưa gửi có thể được gộp khi **chưa bắt đầu gửi**, còn operation đã gửi phải giữ **operationId/payload bất biến** để retry.
7. Xử lý race giữa Room commit và enqueue, giữa một Worker RUNNING và thao tác mới, cùng trường hợp server commit nhưng client mất phản hồi; không dùng `ExistingWorkPolicy.KEEP` như một bảo đảm tuyệt đối.
8. Đo **HTTP request count, bytes, wakeups/Worker executions, retry rate, thời gian pending, pin, jank và độ trễ người dùng thấy** trên một kịch bản có baseline.
9. Viết test với **fake clock/network/scheduler/Room**, kiểm tra không tạo request thừa, nhưng không đánh đổi mất note, trễ đồng bộ vô hạn hoặc sai tài khoản.

**Thông điệp trọng tâm:** Tối ưu không có nghĩa “càng ít request càng tốt” bất kể hậu quả. Đúng hơn, **mỗi hoạt động mạng/nền phải gắn với một thay đổi, một yêu cầu người dùng hoặc một nghĩa vụ đồng bộ đã được xác định**, và phải có bằng chứng rằng loại bỏ hoạt động thừa **không làm mất dữ liệu hay phá hợp đồng độ trễ**.

## 2. Tình huống xuyên suốt: sổ tay offline-first đang tiêu tốn pin và dữ liệu

Người dùng chỉnh sửa một ghi chú trong Compose, ứng dụng tự lưu local, có chức năng tìm kiếm server, tải danh sách và đồng bộ ghi chú qua WorkManager. Một bản triển khai ban đầu có các biểu hiện:

- Mỗi lần người dùng gõ một ký tự, ViewModel gửi một HTTP request và một Worker được enqueue.
- Mở lại màn danh sách hoặc đổi theme làm fetch danh sách mới dù Room không đổi.
- Hai màn cùng quan sát ghi chú tạo hai kết nối polling giống nhau.
- Khi offline, nút **Lưu** quay spinner đợi server, dù Room có thể lưu ngay.
- Khi mạng trở lại, nhiều WorkRequest trùng nhau gửi cùng một operation.
- HTTP timeout dẫn tới tạo operation ID mới cho cùng ý định, gây sửa trùng trên server.
- Không có thay đổi nào mà Worker vẫn được đánh thức định kỳ, mở Room, gọi /sync và nhận danh sách rỗng.

### 2.1. Dữ liệu ví dụ có giới hạn rõ

**Tất cả số liệu trong bài là giả định học tập, không phải số đo hệ thống đang chạy.**

| Tham số | Giá trị minh họa |
| --- | --- |
| accountId | **acct-A** |
| noteId | **note-42** |
| Bản local ban đầu | version **7**, đã đồng bộ |
| Kịch bản nhập | **120** thay đổi nội dung trong **120 giây** |
| Tình huống mạng | Giai đoạn đầu offline, sau đó online |
| Outbox operation tại thời điểm chụp | **op-42-v8** |
| Search text nhập | **“jetpack compose”** |
| Khoảng debounce minh họa cho ô tìm kiếm | **350 ms** |
| Lô đồng bộ minh họa | Tối đa **20** operations/request |
| Room database | **offline_notebook.db** |

Không lấy số **350 ms** hoặc **20** làm chuẩn áp dụng cho mọi sản phẩm. Chọn chúng bằng đo độ trễ UX, tải server, độ dài payload và khả năng chịu lỗi. Các phép so sánh bên dưới cần dùng **cùng một script thao tác, dữ liệu và cấu hình thiết bị**.

### 2.2. Hành vi mong muốn

~~~text
Người dùng nhập / sửa / tìm kiếm
                │
                ├── Đọc/ghi local Room ngay khi cần
                │        │
                │        └── Flow → ViewModel → Compose
                │
                └── Phát sinh nhu cầu mạng?
                         │
                  ┌──────┴───────┐
                  │              │
                 Không           Có
                  │              │
             Không enqueue    Một lịch work
               / gọi HTTP      hợp lệ / fetch
                                 │
                         constraints + policy
                                 │
                            API theo batch
                                 │
                       ACK/version per operation
                                 │
                       Room commit và UI update
~~~

Kết quả quan trọng nhất là **khả năng sửa ghi chú không phụ thuộc mạng**, và khi có thể gửi, **đúng các thay đổi còn pending được gửi với ID không đổi**. Không tạo lịch đồng bộ chỉ vì Composable recompose hoặc người dùng cuộn một danh sách local.

## 3. Xác định công việc thật sự cần thiết trước khi tối ưu

Một hoạt động nền có thể là bắt buộc dù không hiện ngay trên màn hình, ví dụ retry để đưa ghi chú offline lên server. Ngược lại, một hoạt động có thể trông “vô hại” nhưng diễn ra hàng trăm lần do mỗi lần recompose.

### 3.1. Bốn nhóm công việc

| Nhóm | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| **Tức thời, tương tác** | Người dùng bấm Tìm, mở chi tiết thiếu dữ liệu hoặc nhấn Refresh. | Phục vụ thao tác hiện tại, có thể hủy request lỗi thời. |
| **Bền vững, có thể trì hoãn** | Gửi outbox đã commit, upload attachment theo lựa chọn. | WorkManager với constraints, retry và idempotency. |
| **Định kỳ có lý do** | Đồng bộ kiểm tra thay đổi server khi app không có cơ chế push, theo nhu cầu được phê duyệt. | Tần suất thận trọng, WorkManager periodic không chính xác giờ, đo giá trị thực. |
| **Không cần thiết** | Fetch lại vì recomposition, polling khi không ai quan tâm, work khi pending=0, duplicate requests. | Loại bỏ hoặc gộp sau khi xác định ownership và tính đúng. |

**Không tự suy** một lần gọi API là vô ích chỉ vì trả HTTP 304 hoặc response rỗng: request kiểm tra phiên bản có thể đáp ứng nhu cầu nhất quán. Mục tiêu là **tránh kiểm tra trùng với tần suất không mang lại giá trị**, không cấm mọi lần refresh.

### 3.2. Bản đồ nguồn gây tốn tài nguyên

~~~text
Compose recomposition
     └─ side effect gọi fetch không có key → request lặp

TextField query update
     └─ không debounce → request mỗi ký tự

Room change observer
     └─ mỗi emission enqueue ngay → work trùng

WorkManager
     ├─ unique name sai → nhiều chain cùng account
     ├─ retry liên tục → nhiều attempt
     ├─ constraints quá lỏng → upload lớn trên metered
     └─ job “kiểm tra” không có pending → wakeup vô ích

Network client
     ├─ thiếu cache validators / conditional GET
     ├─ tải toàn bộ collection thay vì phân trang / delta
     └─ không gom small operations → HTTP overhead lớn
~~~

### 3.3. Nguồn sự thật cho UI và nghĩa vụ đồng bộ

- **Room notes:** nguồn sự thật của ghi chú local và trạng thái hiển thị.
- **Room outbox:** những thay đổi local **chưa được server ACK**, cần gửi khi có cơ hội.
- **WorkManager:** cơ chế **thực thi theo lịch**, không phải nơi duy nhất lưu dữ liệu nghiệp vụ.
- **Network/API:** nguồn nhận bản cập nhật server, không phải điều kiện để nút Lưu local hoàn tất.
- **ViewModel/StateFlow:** trạng thái presentation, không giữ outbox nghiệp vụ bền qua process death.

Nếu người dùng lưu offline rồi process chết, **Room notes + outbox phải còn**. Việc giảm enqueue không được xóa nghĩa vụ phải đồng bộ về sau.

## 4. Đo baseline và đặt bất biến

Trước khi thay code, tạo một **kịch bản tái lập**: dùng tài khoản thử nghiệm acct-A, note-42, dữ liệu giả, máy Android cố định, thời gian thao tác đã định. Không ghi token hoặc nội dung thật vào log.

### 4.1. Các số đo có nghĩa

| Chỉ số | Đơn vị | Lý do cần đo |
| --- | --- | --- |
| HTTP request count | requests/kịch bản | Có request thừa vì typing, refresh hoặc retry không? |
| Request/response bytes | bytes/kịch bản | Batch/cache có giảm lưu lượng hay chỉ giảm số lần gọi? |
| Worker executions | lượt thực thi/kịch bản | Có Worker được đánh thức khi không có pending? |
| Retry count | attempts/operation | Có retry storm hoặc lỗi không phân loại? |
| Outstanding outbox | rows và tuổi pending | Có đang “tiết kiệm” bằng cách không bao giờ đồng bộ? |
| Time to local-save | ms, percentile | Lưu offline có nhanh và độc lập mạng không? |
| Time from online to ACK | giây/phút, percentile | Đồng bộ có đạt nhu cầu sản phẩm không? |
| Battery/energy | theo profiler và thiết bị | Wakeups/network/sensor/CPU có thực sự giảm tiêu thụ? |
| Jank / frame time | frames và ms | UI có mượt hơn hay bị nghẽn do batch quá lớn? |
| Error/duplicate side effects | số lần và loại | Tối ưu có làm mất, nhân đôi hoặc ghi sai dữ liệu không? |

**Network Inspector** giúp quan sát request và kích thước/timing trong phạm vi thư viện được hỗ trợ. **Database Inspector** kiểm tra outbox/notes. **WorkInfo** cho biết trạng thái lịch. Đo pin thực tế cần **Android Studio Profiler, Battery Historian/system tracing hoặc các công cụ đánh giá năng lượng phù hợp**; chỉ nhìn số request giảm chưa chứng minh pin giảm theo tỷ lệ tương ứng.

### 4.2. Phép tính minh họa phải gắn giả định

Giả sử một thiết kế cũ gửi **đúng một request cho mỗi 120 lần thay đổi nội dung**:

\[
N_{\mathrm{HTTP,cu}}=120 \text{ requests}
\]

Nếu **cả 120 thay đổi đều xảy ra trước khi mạng trở lại**, và chính sách đồng bộ chỉ cần **phiên bản cuối cùng của cùng một ghi chú**, một outbox coalesced chưa gửi có thể tạo **1 request** sau khi online:

\[
N_{\mathrm{HTTP,moi}}=1,\qquad
\frac{120-1}{120}\times100\%\approx 99{,}17\%
\]

**Đây là mức giảm số request trong một kịch bản giả định**, không phải cam kết giảm pin 99,17%. Nếu có các thao tác khác note, attachment, audit history bắt buộc giữ, hoặc một số edits đã gửi trước khi coalescing, số operation/request cần nhiều hơn. Nếu mỗi request có overhead khác nhau, số bytes cũng không giảm cùng tỷ lệ.

### 4.3. Bất biến trước và sau tối ưu

~~~text
I1. User thấy "Đã lưu trên thiết bị" chỉ sau Room commit.
I2. Mọi thay đổi cần đồng bộ có outbox bền vững.
I3. Không xóa/gộp operation đã gửi làm mất idempotency.
I4. Retry giữ nguyên operationId và payload của lần gửi đó.
I5. Worker A chỉ dùng account/token A, không tráo sang B.
I6. Server ACK đúng operation/version trước khi local đánh SYNCED.
I7. Không đánh SYNCED cho bản local mới hơn ACK vừa nhận.
I8. Có cách phục hồi pending sau process death/missed enqueue.
I9. Giảm request không làm độ trễ vượt yêu cầu người dùng.
I10. Dữ liệu pending không bị mất chỉ vì hạn chế pin/mạng.
~~~

**Nếu không thể chứng minh I1–I10 bằng test**, một thay đổi giảm số request vẫn có thể là regression nghiêm trọng.

## 5. Không gọi mạng từ đường render của Compose

Jetpack Compose có thể **recompose rất nhiều lần** khi state thay đổi, animation chạy hoặc parent cập nhật. Recomposition **không đại diện cho một hành động người dùng mới**. Nếu gọi network ngay trong body Composable, số request không còn nằm dưới kiểm soát.

### 5.1. Anti-pattern: fetch trong Composable

~~~kotlin
@Composable
fun BadNotesScreen(
    repository: RemoteNotesRepository
) {
    // SAI: gọi side effect khi Composable chạy lại.
    repository.startRefresh()

    Text("Danh sách ghi chú")
}
~~~

Trong ví dụ này `startRefresh()` là một hàm tự khởi chạy công việc, nên mỗi lần body được thực thi có thể tạo một request. Ngay cả việc đổi theme, thao tác scroll hay thay đổi state không liên quan cũng có thể gây thêm network.

**Không dùng `remember` để gọi một side effect từ initializer như một mẹo né recomposition**: `remember` dùng cho giá trị state/cache trong composition, không bảo đảm refresh nghiệp vụ có lifecycle, retry hoặc owner chính xác.

### 5.2. ViewModel sở hữu sự kiện refresh

~~~kotlin
package com.example.notebook.optimization

interface RemoteNotesRepository {
    suspend fun refreshAccount(accountId: String): RefreshResult
    suspend fun searchRemote(
        accountId: String,
        query: String
    ): List<SearchHit>
}

data class SearchHit(
    val noteId: String,
    val title: String
)

sealed interface RefreshResult {
    data object UpToDate : RefreshResult
    data class Updated(val count: Int) : RefreshResult
    data object AuthRequired : RefreshResult
    data class RetryLater(val reason: String) : RefreshResult
}
~~~

Repository đại diện cho **nhiệm vụ nghiệp vụ**. Bên trong có thể dùng Retrofit/OkHttp và Room transaction, nhưng Composable chỉ phát **sự kiện** hoặc collect **state**. Một lần người dùng bấm Refresh có thể gửi một yêu cầu, còn recomposition không tự phát yêu cầu mới.

### 5.3. Side effect có key đúng khi thật sự cần khởi tạo

~~~kotlin
@Composable
fun NotesRoute(
    accountId: String,
    viewModel: NotesRefreshViewModel
) {
    LaunchedEffect(accountId) {
        viewModel.onAccountVisible(accountId)
    }

    // Thu thập StateFlow của ViewModel và render nội dung.
}
~~~

**LaunchedEffect(accountId)** chạy khi effect bước vào composition hoặc key thay đổi, **không chạy với mọi lần recompose**. Nhưng nó **có thể chạy lại** nếu route rời rồi vào composition, Activity được tạo lại, back stack thay đổi hoặc process khôi phục. Vì vậy `onAccountVisible()` vẫn phải có **chính sách freshness/in-flight dedup**; không suy rằng “LaunchedEffect chỉ chạy một lần trong đời ứng dụng”.

**Cũng không nên fetch mọi lần Activity.onResume** nếu dữ liệu vừa được lấy và vẫn mới. Nếu sản phẩm cần refresh sau một thời gian, dùng TTL/freshness policy và đồng hồ có thể giả lập.

### 5.4. Tránh hai màn tạo cùng request

~~~text
Screen List ─┐
             ├── cùng account + cùng yêu cầu refresh
Screen Home ─┘
                    │
                    ▼
       Repository single-flight/cache policy
                    │
                    ▼
           Một request in-flight
                    │
                    ▼
         Room transaction + Flow
                    │
           ┌────────┴────────┐
           ▼                 ▼
      Screen List         Screen Home
~~~

Nếu hai màn yêu cầu cùng một refresh, nên có **một owner chung** ở repository/application scope với cancellation/TTL chính xác. **Không làm singleton global cho mọi tài khoản mà không gắn accountId**; B không được nhận kết quả/cache của A.

### 5.5. Chỉ collect khi lifecycle phù hợp

Trong Compose, ưu tiên `collectAsStateWithLifecycle()` cho StateFlow màn hình. Khi màn không còn active, UI collector có thể dừng, giảm xử lý không cần thiết. Tuy nhiên:

- **Ngừng UI collect** không đồng nghĩa **hủy nghĩa vụ outbox đã commit**.
- WorkManager có scope khác, tiếp tục theo điều kiện hệ thống.
- Nếu ViewModel dùng `stateIn(SharingStarted.WhileSubscribed(...))`, upstream có thể tạm dừng khi hết subscriber; chọn timeout theo UX và tránh tạo nguồn network lại liên tục.
- Một **hot stream shared** có thể tiếp tục chạy nếu được application scope sở hữu; phải có lý do rõ.

## 6. Giảm request tìm kiếm khi người dùng đang gõ

Đây là trường hợp điển hình cho `debounce`, `distinctUntilChanged` và `flatMapLatest`. Chúng **phù hợp để giảm truy vấn xem trước hoặc search**, nhưng **không được dùng để làm mất các thao tác chỉnh sửa chưa lưu**.

### 6.1. Quy tắc ba toán tử

| Toán tử | Tác dụng | Rủi ro nếu dùng sai |
| --- | --- | --- |
| `debounce(350)` | Đợi khoảng lặng 350 ms trước khi lấy query cuối. | Có thể tăng độ trễ; nếu áp lên sự kiện cần bền, có thể bỏ thao tác. |
| `distinctUntilChanged()` | Không xử lý lại cùng giá trị sau khi chuẩn hóa. | Có thể bỏ refresh chủ ý nếu người dùng muốn chạy lại cùng query. |
| `flatMapLatest` | Ngừng/cancel công việc cũ khi query mới đến. | Chỉ thích hợp khi kết quả cũ không còn giá trị; **không dùng để hủy upload đã được server commit**. |

### 6.2. ViewModel tìm kiếm có thể kiểm thử

~~~kotlin
package com.example.notebook.optimization

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

sealed interface SearchUiState {
    data object Idle : SearchUiState
    data object Loading : SearchUiState
    data class Results(
        val query: String,
        val hits: List<SearchHit>
    ) : SearchUiState
    data object RetryAvailable : SearchUiState
}

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
class NotesSearchViewModel(
    private val accountId: String,
    private val repository: RemoteNotesRepository
) : ViewModel() {
    val query = MutableStateFlow("")

    fun onQueryChange(text: String) {
        query.value = text
    }

    val ui: StateFlow<SearchUiState> =
        query
            .debounce(350L)
            .map { it.trim() }
            .distinctUntilChanged()
            .flatMapLatest { normalized ->
                if (normalized.isBlank()) {
                    flowOf(SearchUiState.Idle)
                } else {
                    flow<SearchUiState> {
                        emit(SearchUiState.Loading)
                        val result = repository.searchRemote(
                            accountId, normalized
                        )
                        emit(SearchUiState.Results(
                            normalized, result
                        ))
                    }.catch { error ->
                        if (error is CancellationException) {
                            throw error
                        }
                        emit(SearchUiState.RetryAvailable)
                    }
                }
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000L),
                initialValue = SearchUiState.Idle
            )
}
~~~

**Giới hạn:** `accountId` là phiên được xác thực/định scope bởi host, không lấy tùy tiện từ Intent. Ví dụ coi search remote là **nhiệm vụ có thể hủy**, không phải lưu note hay gửi outbox. Khi đổi tài khoản, tạo ViewModel theo account scope mới hoặc chuyển nguồn qua SessionStore và reset state, không dùng kết quả search của A ở màn B.

**Một lần search bị hủy ở client không có nghĩa server chắc chắn chưa xử lý request**. Nhưng với **GET/search read-only**, bỏ kết quả lỗi thời là hợp lý; điều đó khác thao tác POST/PUT có side effect.

### 6.3. Compose chỉ cập nhật query

~~~kotlin
package com.example.notebook.optimization

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun SearchScreen(viewModel: NotesSearchViewModel) {
    val query by viewModel.query.collectAsStateWithLifecycle()
    val state by viewModel.ui.collectAsStateWithLifecycle()

    Column {
        OutlinedTextField(
            value = query,
            onValueChange = viewModel::onQueryChange,
            label = { Text("Tìm ghi chú") },
            singleLine = true
        )

        when (val s = state) {
            SearchUiState.Idle -> Text("Nhập nội dung tìm.")
            SearchUiState.Loading -> Text("Đang tìm...")
            is SearchUiState.Results ->
                Text("Tìm thấy " + s.hits.size + " kết quả.")
            SearchUiState.RetryAvailable ->
                Text("Không tìm được, có thể thử lại.")
        }
    }
}
~~~

**ViewModel state quyết định request**, Composable không tự gọi HTTP. Khi sử dụng nhiều nguồn local/remote, có thể **tìm trong Room trước để phản hồi nhanh**, rồi remote search khi query đủ điều kiện; state cần phân biệt kết quả cache và kết quả server nếu sự khác nhau quan trọng với người dùng.

### 6.4. Mốc thời gian minh họa

Giả sử người dùng nhập ba chữ `a`, `an`, `and` tại:

~~~text
t=0 ms:     a
t=100 ms:   an
t=220 ms:   and
t=570 ms:   debounce(350) phát "and"
~~~

Với giả định không có input khác trong khoảng 350 ms, **chỉ một search** được phát. Nếu người dùng dừng giữa các ký tự lâu hơn 350 ms thì có nhiều request hơn, và đó có thể là hành vi đúng. **Không hứa mọi lần gõ 120 ký tự chỉ tạo đúng 1 request**.

### 6.5. Refresh chủ ý phải là một event riêng

Khi người dùng nhấn **Thử lại** cho cùng query đã thất bại, `distinctUntilChanged()` sẽ không phát lại nếu text không đổi. Thiết kế đúng là có **event refresh riêng**, hoặc luồng điều khiển query+refresh generation, thay vì thay query thành rỗng rồi gán lại để đánh lừa distinct.

**Không dùng debounce để trì hoãn nút “Gửi ngay” theo cách không có feedback**. Các thao tác do người dùng chủ động yêu cầu nên có trạng thái Loading/progress và khả năng hủy hợp lý, còn đồng bộ bền vững thuộc WorkManager.

## 7. Dùng Room để tránh fetch lại dữ liệu đã có

### 7.1. Local-first không có nghĩa “không bao giờ refresh”

Với danh sách ghi chú, màn hình cần **hiển thị nhanh từ Room** rồi cập nhật khi server có dữ liệu mới theo chính sách. Nếu mỗi lần mở màn tự gọi GET và chờ mạng trước khi render, người dùng mất khả năng đọc offline và phát sinh request lặp.

~~~text
Composable
     │
     ▼
ViewModel/StateFlow
     │
     ▼
Repository.observeNotes(account)
     │
     ▼
Room DAO Flow ───────────> UI có dữ liệu local
     ▲
     │
API refresh có freshness policy
     │
     ▼
Room upsert transaction → Flow tự phát kết quả mới
~~~

Các thành phần khác nhau có nhiệm vụ khác nhau: **Room lưu dữ liệu**, **Repository quyết định khi nào refresh**, **WorkManager lo đồng bộ bền và có thể hoãn**, **Compose không tự gửi request**.

### 7.2. TTL chỉ là heuristic, không phải chứng cứ dữ liệu đúng

Giả sử bạn quyết định một danh sách được coi là đủ mới trong **2 phút**. Repository có thể kiểm tra:

~~~kotlin
package com.example.notebook.optimization

fun shouldRefresh(
    lastSuccessfulRefreshAtMillis: Long?,
    nowMillis: Long,
    maxAgeMillis: Long,
    userForced: Boolean
): Boolean {
    if (userForced) return true
    if (lastSuccessfulRefreshAtMillis == null) return true
    if (maxAgeMillis <= 0L) return true
    if (nowMillis < lastSuccessfulRefreshAtMillis) return true
    return nowMillis - lastSuccessfulRefreshAtMillis >=
        maxAgeMillis
}
~~~

**Những giả định phải ghi rõ:**

- Timestamp này là **thời gian refresh đã thành công**, không phải thời gian cuối cùng thử rồi timeout.
- Wall clock có thể bị chỉnh; ở một process có thể dùng monotonic elapsed realtime cho throttle ngắn hạn. Đối với timestamp bền qua reboot, cần chính sách xử lý clock skew và trạng thái lưu.
- TTL 2 phút là **ví dụ**; với dữ liệu giá, trạng thái cấp quyền hoặc một tài liệu cùng sửa nhiều thiết bị, thời hạn hợp lệ có thể khác.
- User pull-to-refresh chủ ý có thể **bỏ qua TTL**, nhưng vẫn nên dedup với yêu cầu đang chạy.
- **Auth/tenant scope:** freshness của A không được sử dụng như last refresh của B.

### 7.3. Repository không nên tạo hai refresh cùng account

Một chính sách **single-flight** đảm bảo hai màn gọi refresh cùng lúc không tự động tạo hai GET giống nhau. Mẫu interface:

~~~kotlin
interface AccountRefreshCoordinator {
    suspend fun refreshIfNeeded(
        accountId: String,
        force: Boolean = false
    ): RefreshResult
}
~~~

Coordinator phải kiểm tra **scope account, freshness, request in-flight và cancellation**. Với một Mutex trên một account:

1. Vào vùng khóa.
2. **Kiểm tra lại freshness** sau khi được khóa; không tin check cũ từ bên ngoài.
3. Nếu dữ liệu đủ mới và không forced, không gọi API.
4. Nếu cần, gọi fetch (hoặc tham gia request in-flight), validate response, commit Room.
5. Chỉ ghi `lastSuccessfulRefresh` sau khi dữ liệu/metadata hợp lệ được xử lý.

**Đừng giữ một global Mutex cho mọi tài khoản** rồi vô tình làm B đợi A lâu hoặc cho kết quả A vào cache B. Với IO chậm, cần tránh giữ khóa trên main thread; dùng `Mutex.withLock` trong coroutine và đặt owner rõ. Nếu server yêu cầu một request per user, khóa theo user/account là hợp lý hơn.

### 7.4. Room Flow không nên biến thành trigger gọi API cho mỗi emission

Anti-pattern:

~~~text
Room Flow emits updated notes
         │
         ▼
Repository gọi API refresh
         │
         ▼
API response upsert vào Room
         │
         ▼
Room Flow emits again
         │
         ▼
Repository gọi API refresh lại → loop
~~~

**Không gọi network trực tiếp từ `observeNotes().onEach { refresh() }` nếu không có điều kiện/phạm vi dừng**. Dùng sự kiện refresh explicit, lần mở màn có freshness policy, hoặc lịch nền có điều kiện; Room Flow dành để **quan sát sự thay đổi đã có**.

### 7.5. Invalidations không đồng nghĩa payload thật thay đổi

Room Flow có thể emit lại sau table invalidation ngay cả khi dữ liệu liên quan màn không thay đổi theo phép so sánh domain. Với UI:

~~~kotlin
fun observeTitles(
    dao: NoteListDao,
    accountId: String
): Flow<List<String>> =
    dao.observeTitles(accountId)
        .distinctUntilChanged()
~~~

Ví dụ trên cần:

~~~kotlin
package com.example.notebook.optimization

import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged

@Dao
interface NoteListDao {
    @Query(
        "SELECT title FROM notes " +
            "WHERE accountId = :accountId ORDER BY noteId"
    )
    fun observeTitles(accountId: String): Flow<List<String>>
}
~~~

`distinctUntilChanged()` chỉ giảm **xử lý downstream khi list bằng nhau**; nó **không ngăn Room phải chạy query** hoặc giải quyết mọi invalidation. Nếu danh sách rất lớn, thiết kế query/indices/projection/Paging và đo trên thiết bị, đừng dùng một toán tử Flow như bảo đảm hiệu năng.

## 8. Giảm lưu lượng GET bằng cache validator và tải theo thay đổi

Không chỉ số request: kích thước JSON/ảnh và số byte tải về có ảnh hưởng pin, thời gian và dữ liệu di động.

### 8.1. Conditional GET với ETag

Khi server hỗ trợ:

~~~http
GET /v1/accounts/acct-A/notes HTTP/1.1
Authorization: Bearer <REDACTED>

HTTP/1.1 200 OK
ETag: "notes-acct-A-rev-101"
Content-Type: application/json

{"notes":[{"noteId":"note-42","title":"Ví dụ"}]}
~~~

Lượt kiểm tra tiếp:

~~~http
GET /v1/accounts/acct-A/notes HTTP/1.1
If-None-Match: "notes-acct-A-rev-101"
Authorization: Bearer <REDACTED>

HTTP/1.1 304 Not Modified
ETag: "notes-acct-A-rev-101"
~~~

**304 không chứa bản JSON mới** theo cách phản hồi conditional GET thông thường. Client có thể giữ dữ liệu đã lưu theo contract, cập nhật metadata freshness và tránh tải lại toàn bộ danh sách. Nếu backend trả 200 với ETag mới, validate/commit dữ liệu cập nhật. Nếu cache local không có body tương ứng ETag hoặc đã bị xóa, không cố hiển thị dữ liệu “không đổi” từ bộ nhớ không tồn tại; cần fetch full.

**Các điểm cần nhớ:**

- ETag là opaque validator do server định nghĩa, **không tự coi là bản version number có thể cộng 1**.
- Scope validator phải gắn **URL, account, auth/tenant, filters/pagination và representation**; ETag của A không dùng cho B.
- Đối với response có dữ liệu người dùng, cần xem xét **Cache-Control: private/no-store** và quy tắc bảo vệ cache trên thiết bị, không lưu body nhạy cảm vào cache công cộng.
- Nếu dùng OkHttp cache, tuân theo HTTP cache headers và chính sách credential. **OkHttp không tự tạo ETag/TTL đúng cho server thiếu contract**.
- 304 **vẫn là một HTTP request**; giảm bytes thường lớn hơn giảm request count. Muốn giảm cả hai, còn cần freshness/TTL và không refresh thừa.

### 8.2. Chọn chiến lược GET phù hợp

| Chiến lược | Khi phù hợp | Cần test |
| --- | --- | --- |
| **Room-only cho mở màn** | Có bản local hữu dụng, chưa đến thời điểm refresh. | Mở màn offline vẫn hiện dữ liệu. |
| **Conditional GET** | Server có ETag/Last-Modified đáng tin. | 304 không làm xóa cache, 200 thay đổi version đúng. |
| **Delta sync/cursor** | Server cung cấp token “thay đổi kể từ…” và tombstones. | Không bỏ sót delete, cursor hết hạn xử lý full sync. |
| **Paging** | Danh sách lớn, không cần tải 5.000 item một lần. | Scroll/filter/account switch không nhân đôi query/nhầm item. |
| **Push/FCM làm tín hiệu invalidation** | Server hỗ trợ thông báo khi có thay đổi. | Mất push/process death vẫn có reconciliation; push không phải dữ liệu nguồn sự thật. |
| **Periodic refresh** | Cần phát hiện thay đổi ngay cả khi không có push. | Lịch hợp lệ, không spam khi không cần, không hứa chính xác theo phút. |

**Không dùng push/FCM như hệ thống đảm bảo giao mọi event đúng một lần.** Notification có thể trễ, bị gộp hoặc mất; app cần cơ chế query/reconcile dựa trên server state khi thích hợp.

### 8.3. Tải ảnh và attachments có chính sách khác text

Một ảnh 8 MB trên metered connection có chi phí khác một JSON vài KB. Khi tối ưu:

- Hiển thị **thumbnail** trong danh sách, không tải ảnh gốc ở mọi row.
- Dùng thư viện ảnh có memory/disk cache và lifecycle phù hợp, ví dụ Coil khi dự án chọn dùng.
- Hạn chế số upload lớn song song, cân nhắc `NetworkType.UNMETERED` nếu người dùng chấp nhận chờ Wi-Fi.
- Cho user kiểm soát “Chỉ đồng bộ tệp lớn khi Wi-Fi”, và giải thích có thể trễ.
- Tránh tự động prefetch tệp nhạy cảm hoặc tệp mà người dùng chưa yêu cầu.
- Cache tệp theo **accountId/quyền**, xóa hoặc làm mất hiệu lực khi logout theo chính sách.

**Không áp cùng một constraint** cho mọi operation: note text vài trăm byte có thể cần sync sớm khi có mạng, attachment hàng chục MB có thể đợi unmetered/charging. Gộp tất cả thành một Worker buộc charging có thể trì hoãn cả ghi chú nhỏ không cần thiết.

## 9. Không polling khi UI không còn cần dữ liệu

Polling liên tục dễ phát sinh công việc không cần thiết, nhất là khi app bị đưa vào background.

### 9.1. Khi nào polling thật sự cần?

Polling có thể phù hợp nếu sản phẩm cần **một phiên foreground theo dõi tiến độ upload đang chạy** và server không hỗ trợ push, hoặc phải kiểm tra một job được người dùng vừa yêu cầu. Nhưng cần:

- Có **owner lifecycle** rõ: chỉ chạy trong màn hình/phiên liên quan.
- **Backoff khi lỗi** và giới hạn tổng số lần thử/thời hạn.
- **Đừng polling khi không có pending job**.
- Không sử dụng `while(true) { delay(1000); httpGet() }` trong một scope ứng dụng tồn tại vô hạn.
- Dừng khi job terminal, màn rời foreground hoặc người dùng hủy phiên.
- Hạn chế poll trùng từ nhiều màn bằng shared stream/coordinator.

### 9.2. Không biến WorkManager thành polling mỗi vài giây

**PeriodicWorkRequest** có khoảng lặp tối thiểu ở mức phút (AndroidX WorkManager thường có **minimum repeat interval 15 phút**), chạy **không chính xác thời điểm** do constraints/Doze/quotas. Nó không phải timer 1–5 giây hay cron chạy đúng giờ. Không dùng recursive one-time WorkRequest để lách giới hạn và đánh thức nền liên tục.

Nếu phiên foreground thật sự cần trạng thái gần realtime, thiết kế cơ chế foreground có lifecycle phù hợp hoặc server push/websocket trong phạm vi được phép, cân nhắc dữ liệu/pin. Nếu cần dữ liệu bền nhưng có thể trì hoãn, WorkManager thường phù hợp hơn.

### 9.3. Tách poll state khỏi outbox upload

~~~text
Outbox upload:
  Có local changes cần gửi → công việc bền, retry khi có điều kiện

Remote freshness/poll:
  Có lý do cần xem server có thay đổi → fetch có TTL/cursor/cache

Foreground status:
  User đang xem tiến trình dài → theo dõi theo lifecycle,
  dừng khi terminal, không kéo dài vô hạn trong background
~~~

**Một spinner không đủ lý do để liên tục đánh thức modem radio**. Nếu dữ liệu đã được Room commit, UI có thể hiện “Đã lưu trên thiết bị, chờ đồng bộ” và cập nhật khi Worker thực sự ACK, không phải gọi GET /status liên tục chỉ để đổi nhãn.

## 10. WorkManager chỉ chạy khi có nghĩa vụ đồng bộ

WorkManager được thiết kế cho **công việc cần thực hiện đáng tin cậy dù ứng dụng rời foreground**, không phải vòng lặp chạy liên tục. Khi người dùng lưu note ngoại tuyến, cần bảo đảm **local commit và outbox tồn tại**; rồi yêu cầu scheduler đánh thức một Worker theo account khi điều kiện phù hợp.

### 10.1. Một tài khoản, một unique work name có nghĩa

~~~kotlin
package com.example.notebook.optimization

interface SyncScheduler {
    fun requestAccountSync(accountId: String)
}

data class ScheduleRecord(
    val accountId: String,
    val workName: String
)

class RecordingSyncScheduler : SyncScheduler {
    val requests = mutableListOf<ScheduleRecord>()

    override fun requestAccountSync(accountId: String) {
        requests += ScheduleRecord(
            accountId = accountId,
            workName = "notes-sync:" + accountId
        )
    }
}
~~~

**Fake scheduler** giúp unit test xác minh “đã yêu cầu lập lịch cho A, không phải B”. Nó không mô phỏng độ trễ Doze, WorkManager database hay việc request cuối cùng chạy thật. Không tạo một `RecordingSyncScheduler` singleton cho cả bộ test nếu muốn so số lần gọi chính xác.

### 10.2. WorkManager adapter với constraints

~~~kotlin
package com.example.notebook.optimization

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class WorkManagerSyncScheduler(
    context: Context
) : SyncScheduler {
    private val manager = WorkManager.getInstance(
        context.applicationContext
    )

    override fun requestAccountSync(accountId: String) {
        require(accountId.isNotBlank())

        val work = OneTimeWorkRequestBuilder<NotesOutboxWorker>()
            .setInputData(
                workDataOf("accountId" to accountId)
            )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30L,
                TimeUnit.SECONDS
            )
            .addTag("notes-sync:" + accountId)
            .build()

        manager.enqueueUniqueWork(
            "notes-sync:" + accountId,
            ExistingWorkPolicy.KEEP,
            work
        )
    }
}
~~~

**Giải thích:**

- `NetworkType.CONNECTED` yêu cầu hệ thống có **kết nối mạng phù hợp**, nhưng **không bảo đảm DNS/server/HTTP 200**; Worker vẫn phải xử lý IO errors.
- `ExistingWorkPolicy.KEEP` giúp tránh tạo nhiều WorkRequest trùng nếu unique work chưa hoàn tất. **Không bảo đảm outbox sẽ luôn được xử lý đến rỗng**, vì race “work cũ vẫn RUNNING → enqueue mới bị bỏ” có thể xảy ra.
- `setBackoffCriteria` dùng cho Worker trả `Result.retry()`; WorkManager còn điều chỉnh lịch theo các giới hạn hệ thống. **Không hứa** retry sẽ chạy chính xác sau 30 giây.
- `enqueueUniqueWork()` trả về một đối tượng `Operation` biểu diễn yêu cầu enqueue bất đồng bộ. **Việc gọi phương thức không đủ chứng minh lịch đã được ghi bền và Worker đã chạy**; khi cần xác minh hãy quan sát `Operation`/WorkInfo tương ứng.
- Chỉ truyền **accountId phi bí mật** trong WorkData; token không nằm trong WorkData, được lấy đúng tài khoản khi Worker thực thi.

Để dùng ví dụ, phải tạo `NotesOutboxWorker` và cấu hình dependency injection/WorkerFactory theo dự án. Không cần khởi động foreground service chỉ vì “có công việc background” nếu WorkManager loại thông thường đáp ứng yêu cầu.

### 10.3. Chọn constraints theo giá trị người dùng

| Công việc | Constraint minh họa | Đánh đổi |
| --- | --- | --- |
| Đồng bộ vài KB nội dung ghi chú | CONNECTED | Gửi khi có mạng, có thể dùng dữ liệu di động. |
| Upload video/tệp lớn mà user đồng ý đợi | UNMETERED, có thể thêm CHARGING nếu thích hợp | Tiết kiệm dữ liệu/pin nhưng có thể đợi lâu. |
| Backup định kỳ không cấp bách | CONNECTED + BATTERY_NOT_LOW theo chính sách | Có thể trì hoãn trên thiết bị pin yếu. |
| Xử lý tính toán nặng không cần mạng | CHARGING/BATTERY_NOT_LOW khi cần | Tránh công việc đắt đỏ khi pin yếu. |
| Tác vụ người dùng cần kết quả ngay khi app đang foreground | Coroutine có lifecycle/UX phù hợp hoặc WorkManager nếu bền | Không áp một lịch background chậm cho mọi tương tác. |

**Không áp CHARGING + UNMETERED cho toàn bộ đồng bộ note text nhỏ** nếu người dùng có thể không bao giờ sạc khi có Wi-Fi: sẽ làm pending quá lâu. Ngược lại, không upload 500 MB video trên mạng di động khi sản phẩm hứa “chỉ dùng Wi-Fi”.

**NetworkType.UNMETERED** là phân loại mạng theo hệ thống, không đồng nghĩa tên Wi-Fi luôn rẻ hay luôn có Internet. Tùy phiên bản Android, một mạng Wi-Fi có thể bị đánh dấu metered; kiểm thử theo trạng thái thực, không suy chỉ từ biểu tượng Wi-Fi.

### 10.4. Periodic work là cơ chế dự phòng, không phải máy bơm liên tục

Nếu sản phẩm cần một **reconciliation định kỳ có chi phí thấp** cho những outbox có thể bị bỏ sót sau process death, có thể dùng `PeriodicWorkRequest` với khoảng thời gian hợp lý và chỉ thao tác khi dữ liệu thực sự pending. Không dùng PeriodicWorkRequest cứ 15 phút tải toàn bộ ghi chú nếu app đã có cơ chế push/cursor và ít thay đổi.

~~~text
Periodic/entry-point reconciliation:
  đọc COUNT(outbox actionable) trong Room
           │
      ┌────┴──────┐
      ▼           ▼
     =0          >0
      │           │
      ▼           ▼
  return      request work
  success     theo account
~~~

Nếu mục tiêu chỉ là **đánh thức công việc khi có pending**, event-driven enqueue sau commit + reconcile khi ứng dụng bắt đầu hoặc khi Worker kết thúc thường hiệu quả hơn việc polling không ngừng. Một đợt periodic reconciliation hiếm hơn có thể là **lớp an toàn bổ sung**, nhưng cần đo mức tiêu hao/giá trị thực và chấp nhận không có SLA chính xác theo giờ.

### 10.5. Expedited work chỉ dành cho trường hợp thích hợp

WorkManager có **expedited work** cho những công việc ngắn, quan trọng và gần với thao tác người dùng, nhưng có **quota/giới hạn**. Không đánh dấu **mọi lần lưu một ký tự** là expedited chỉ để “đồng bộ nhanh”.

Nếu dùng expedited, chọn `OutOfQuotaPolicy` phù hợp (ví dụ hạ xuống non-expedited thay vì thất bại theo policy) và test dưới quota hạn chế. Với Android mới, foreground-service restrictions và các cơ chế user-initiated data transfer có điều kiện riêng; **không dùng foreground service/exact alarm để lách Doze cho một vòng đồng bộ thông thường**.

### 10.6. Lỗi “KEEP làm mất lượt đánh thức”

~~~text
T0 Worker A RUNNING, quét outbox thấy không còn PENDING.
T1 Người dùng lưu edit mới, Room commit op-v9 PENDING.
T2 Repository gọi enqueueUniqueWork("notes-sync:acct-A", KEEP).
T3 KEEP không tạo WorkRequest mới vì work A đang RUNNING.
T4 Worker A kết thúc sau lần quét cuối.
T5 Outbox op-v9 vẫn PENDING nhưng không còn work active.
~~~

Đây là **race hợp lệ cần xử lý** của kiến trúc, không phải bug của WorkManager. Những cách giảm rủi ro:

1. Worker thực hiện **drain** nhiều lô và kiểm tra pending theo account trước khi hoàn thành.
2. Có **reconcile pending** ở điểm vào ứng dụng, sau khi online/sự kiện phù hợp và/hoặc định kỳ thưa.
3. Chọn chính sách unique work/chain khác sau khi phân tích ưu nhược; `REPLACE` có thể cancel work đang gửi, `APPEND` có thể tạo chain ngày càng dài và phụ thuộc prerequisite.
4. Viết test với **scheduler fake** chủ động chèn op mới giữa lần quét cuối và bước Worker hoàn thành.

**Không có một lựa chọn unique policy duy nhất giải quyết mọi race.** Kiểm chứng outbox bền và đường phục hồi mới là bất biến cần thiết.

## 11. Room outbox: giảm work mà không mất thao tác

Muốn gửi ít request, hãy bắt đầu từ **nghĩa vụ đồng bộ đã lưu**. WorkManager không bảo đảm một callback sẽ chạy ngay sau từng lần sửa, nên phải có dữ liệu bền vững để Worker tìm lại công việc khi được hệ thống cho phép.

### 11.1. Schema đơn giản có phiên bản và snapshot

~~~kotlin
package com.example.notebook.optimization

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localVersion: Long,
    val serverVersion: Long,
    val syncState: String,
    val updatedAtMillis: Long
)

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["operationId"],
    indices = [
        Index(value = ["accountId", "noteId", "state"]),
        Index(value = ["accountId", "createdAtMillis"])
    ]
)
data class OutboxEntity(
    val operationId: String,
    val accountId: String,
    val noteId: String,
    val clientVersion: Long,
    val expectedServerVersion: Long,
    val snapshotTitle: String,
    val snapshotBody: String,
    val state: String = "PENDING",
    val attemptCount: Int = 0,
    val createdAtMillis: Long,
    val nextAttemptAtMillis: Long? = null
)
~~~

**Đừng đồng nhất `notes` và `sync_outbox`**. Một note có thể ở localVersion=9 nhưng outbox chứa operation v8 đang retry và operation v9 chưa gửi. Nếu cứ lấy `notes.body` hiện tại để gửi cho operation v8, retry sẽ thay payload nhưng **giữ ID cũ**, vi phạm idempotency.

### 11.2. DAO chỉ chọn công việc cần làm

~~~kotlin
package com.example.notebook.optimization

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface NotesWriteDao {
    @Query(
        "SELECT * FROM notes WHERE accountId = :accountId " +
            "AND noteId = :noteId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)
}

@Dao
interface OutboxWriteDao {
    @Insert
    suspend fun insert(operation: OutboxEntity)

    @Query(
        "DELETE FROM sync_outbox " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "AND state = 'PENDING' AND attemptCount = 0"
    )
    suspend fun deleteNeverSentPending(
        accountId: String,
        noteId: String
    ): Int

    @Query(
        "SELECT * FROM sync_outbox " +
            "WHERE accountId = :accountId " +
            "AND (state = 'PENDING' OR " +
            "(state = 'WAITING_RETRY' AND " +
            "(nextAttemptAtMillis IS NULL OR " +
            "nextAttemptAtMillis <= :nowMillis))) " +
            "ORDER BY createdAtMillis, operationId LIMIT :limit"
    )
    suspend fun getDueOperations(
        accountId: String,
        nowMillis: Long,
        limit: Int
    ): List<OutboxEntity>

    @Query(
        "UPDATE sync_outbox " +
            "SET state = 'SENDING', " +
            "attemptCount = attemptCount + 1 " +
            "WHERE accountId = :accountId " +
            "AND operationId = :operationId " +
            "AND (state = 'PENDING' OR " +
            "(state = 'WAITING_RETRY' AND " +
            "(nextAttemptAtMillis IS NULL OR " +
            "nextAttemptAtMillis <= :nowMillis)))"
    )
    suspend fun claimDue(
        accountId: String,
        operationId: String,
        nowMillis: Long
    ): Int

    @Query(
        "SELECT COUNT(*) FROM sync_outbox " +
            "WHERE accountId = :accountId " +
            "AND state IN (" +
            "'PENDING', 'SENDING', 'WAITING_RETRY', " +
            "'AUTH_REQUIRED', 'CONFLICT')"
    )
    suspend fun countNotAcked(
        accountId: String
    ): Int
}
~~~

**`getDueOperations` không trả về những mục ACKED, CONFLICT hoặc AUTH_REQUIRED**; chúng cần đường xử lý riêng. `claimDue` trả số hàng đã đổi, chỉ gửi HTTP khi kết quả **1**. Nếu kết quả 0, operation đã bị một Worker khác claim hoặc trạng thái không hợp lệ; không được bỏ điều kiện state để “cho qua”.

**Hạn chế của schema mẫu:** Đây là mô hình học tập. Muốn production-safe còn cần recovery cho SENDING bị treo (lease/timestamp), quản lý thứ tự nhiều operation trên cùng note, tombstone cho DELETE, attachment và transaction commit ACK theo từng operation. `RoomDatabase` và migrations phải được khai báo đúng phiên bản dự án.

### 11.3. Lưu một lần bằng transaction, yêu cầu sync sau commit

~~~kotlin
package com.example.notebook.optimization

import androidx.room.RoomDatabase
import androidx.room.withTransaction
import java.util.UUID
import kotlinx.coroutines.CancellationException

fun interface Clock {
    fun epochMillis(): Long
}

fun interface OperationIdFactory {
    fun newId(): String
}

data class LocalSaveReceipt(
    val operationId: String,
    val noteVersion: Long,
    val localSaved: Boolean,
    val schedulingRequested: Boolean
)

class OfflineNotesRepository(
    private val database: RoomDatabase,
    private val notes: NotesWriteDao,
    private val outbox: OutboxWriteDao,
    private val scheduler: SyncScheduler,
    private val clock: Clock,
    private val ids: OperationIdFactory
) {
    suspend fun saveNote(
        accountId: String,
        noteId: String,
        title: String,
        body: String
    ): LocalSaveReceipt {
        require(accountId.isNotBlank() && noteId.isNotBlank())
        val operationId = ids.newId()
        val now = clock.epochMillis()

        val newVersion = database.withTransaction {
            val previous = notes.find(accountId, noteId)
            val next = (previous?.localVersion ?: 0L) + 1L

            notes.upsert(
                NoteEntity(
                    accountId = accountId,
                    noteId = noteId,
                    title = title,
                    body = body,
                    localVersion = next,
                    serverVersion = previous?.serverVersion ?: 0L,
                    syncState = "PENDING",
                    updatedAtMillis = now
                )
            )

            // Chỉ bỏ snapshot chắc chắn CHƯA gửi.
            outbox.deleteNeverSentPending(accountId, noteId)
            outbox.insert(
                OutboxEntity(
                    operationId = operationId,
                    accountId = accountId,
                    noteId = noteId,
                    clientVersion = next,
                    expectedServerVersion =
                        previous?.serverVersion ?: 0L,
                    snapshotTitle = title,
                    snapshotBody = body,
                    createdAtMillis = now
                )
            )
            next
        }

        // Không thể có một transaction nguyên tử trải qua
        // hai database: Room nghiệp vụ và WorkManager internal DB.
        val submitted = try {
            scheduler.requestAccountSync(accountId)
            true
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (failure: RuntimeException) {
            // Lưu local đã commit; reconciler sẽ tìm outbox.
            false
        }

        return LocalSaveReceipt(
            operationId = operationId,
            noteVersion = newVersion,
            localSaved = true,
            schedulingRequested = submitted
        )
    }
}
~~~

**Đúng thứ tự:** Ghi **note + outbox trong cùng Room transaction**; chỉ sau commit mới yêu cầu enqueue. Nếu scheduler lỗi, note và outbox **vẫn còn**, có thể reconcile. `schedulingRequested=true` chỉ có nghĩa đã gọi scheduler mà không gặp exception đồng bộ, **không hứa WorkManager persist xong hoặc server đã đồng bộ**.

**Điều quan trọng khi gộp:** Hàm `deleteNeverSentPending` chỉ xóa outbox ở trạng thái **PENDING với attemptCount=0**. Nó **không chạm** SENDING hoặc WAITING_RETRY đã có khả năng gửi ra server. Mỗi lần sửa mới được gán operationId mới; những ý định cũ chưa gửi có thể được thay bằng snapshot cuối cùng khi hợp đồng nghiệp vụ cho phép. **Nếu mỗi lần sửa là một hành động audit phải giữ**, hoặc ghi chú có những thao tác không thể gộp (thanh toán, toggle có side effect, DELETE/CREATE đặc biệt), **không dùng cách này**.

### 11.4. Ví dụ S1 và S2 khi offline

Giả sử ghi chú ban đầu version 7 đã ACK, rồi người dùng sửa 3 lần **trong lúc không có Worker nào claim**:

~~~text
T1: Save v8 → note v8 PENDING; outbox op-v8 PENDING
T2: Save v9 → xóa op-v8 CHƯA GỬI; insert op-v9 PENDING
T3: Save v10 → xóa op-v9 CHƯA GỬI; insert op-v10 PENDING

Khi online:
  note v10, serverVersion 7
  outbox chỉ op-v10 PENDING
  WorkManager có cơ hội gửi một snapshot cuối cùng
~~~

**Giả định bắt buộc:** Server chấp nhận **UPSERT full snapshot của ghi chú**, không cần mọi phiên bản trung gian, và **v8/v9 chưa từng được claim/gửi**. Nếu v8 đã được gửi, không được xóa nó chỉ vì user tiếp tục sửa: server có thể đã commit v8 trong khi response bị mất.

### 11.5. Khi một bản cũ đang SENDING

~~~text
T1: op-v8 chuyển SENDING, HTTP PUT đã bắt đầu.
T2: User sửa tiếp → note v9 PENDING.
T3: Repository tạo op-v9 mới, giữ op-v8 nguyên vẹn.
T4: ACK v8 đến.
T5: Cần giải quyết thứ tự/version cho op-v9 trước khi gửi.
~~~

Vì `op-v9.expectedServerVersion` có thể vẫn bằng **7** khi tạo tại T2, backend lúc T5 đã lên **8**. Không gửi op-v9 mù quáng với expected=7 nếu server yêu cầu optimistic concurrency; cần **serialize per-note updates** và **rebase operation chưa gửi khi hợp lệ** hoặc giải quyết conflict theo contract. **Không thay payload/idempotency key của op-v8 đã gửi**.

**Bài toán coalescing thật không chỉ là `debounce(350)` trên Flow.** Nó đụng version, server ACK, concurrency và khả năng khôi phục sau process death. Phân biệt rõ tối ưu **search preview có thể bỏ kết quả cũ** với tối ưu **sự kiện thay đổi dữ liệu cần lưu bền**.

### 11.6. Không xóa outbox vội vì “không có mạng”

Khi offline, một operation có thể ở PENDING hàng giờ. Đó không phải dấu hiệu cần xóa/bỏ. Việc tối ưu nên làm là **không đánh thức HTTP vô ích** trong thời gian không có kết nối phù hợp, trong khi vẫn giữ nghĩa vụ đồng bộ. UI cần phản ánh **“Đã lưu trên thiết bị, chờ đồng bộ”**, không quay spinner vô hạn và không báo SYNCED trước ACK.

## 12. Batch nhiều thay đổi để giảm overhead mạng

Nếu một tài khoản có 60 thao tác cập nhật **ở 60 ghi chú độc lập**, gửi 60 request có nhiều TCP/TLS/HTTP overhead và headers lặp. Nếu server hỗ trợ **batch API**, có thể chia thành các nhóm tối đa 20 thao tác:

\[
N_{\mathrm{requests}}=
\left\lceil\frac{60}{20}\right\rceil=3
\]

**So sánh 60 → 3 requests chỉ đúng với giả định API batch, mỗi operation hợp lệ và server chấp nhận xử lý 20 item/request.** Bytes có thể giảm ít hơn vì payload vẫn chứa 60 edits. Với attachment lớn, batch quá lớn có thể vượt request limit hoặc làm tăng thời gian retry; chọn kích thước dựa trên đo đạc và backend contract.

### 12.1. Lọc theo account và phiên bản trước khi batch

**Không chỉ lấy 20 hàng đầu trong outbox rồi gửi**. Nếu một note có v8 đang SENDING và v9 PENDING, không được gửi v9 trước khi biết v8 đã được ACK và expectedVersion đã hợp lệ.

Truy vấn minh họa chọn những operation đến hạn **không có phiên bản cũ hơn của cùng note chưa ACK**:

~~~sql
SELECT current.*
FROM sync_outbox AS current
WHERE current.accountId = :accountId
  AND (
      current.state = 'PENDING'
      OR (
          current.state = 'WAITING_RETRY'
          AND (
              current.nextAttemptAtMillis IS NULL
              OR current.nextAttemptAtMillis <= :nowMillis
          )
      )
  )
  AND NOT EXISTS (
      SELECT 1
      FROM sync_outbox AS older
      WHERE older.accountId = current.accountId
        AND older.noteId = current.noteId
        AND older.clientVersion < current.clientVersion
        AND older.state != 'ACKED'
  )
ORDER BY current.createdAtMillis, current.operationId
LIMIT :batchLimit;
~~~

**Đây là chính sách ví dụ** cho những cập nhật version tăng đều và mỗi note được gửi tuần tự. Trong sản phẩm thật có thể có tombstone/DELETE, superseded operations, dependency giữa entities và nhiều trạng thái terminal; SQL cần được điều chỉnh theo contract. Việc một operation **đủ thứ tự** chưa có nghĩa version precondition của nó đã được rebase sau ACK cũ.

### 12.2. Batch API có kết quả theo từng operation

~~~kotlin
package com.example.notebook.optimization

data class BatchItem(
    val operationId: String,
    val noteId: String,
    val expectedServerVersion: Long,
    val clientVersion: Long,
    val title: String,
    val body: String
)

data class BatchRequest(
    val accountId: String,
    val items: List<BatchItem>
)

sealed interface BatchItemResult {
    data class Applied(
        val operationId: String,
        val noteId: String,
        val serverVersion: Long
    ) : BatchItemResult

    data class RetryLater(
        val operationId: String,
        val reason: String
    ) : BatchItemResult

    data class Conflict(
        val operationId: String,
        val serverVersion: Long
    ) : BatchItemResult

    data class AuthRequired(
        val operationId: String
    ) : BatchItemResult
}

interface NotesBatchApi {
    suspend fun sendBatch(
        accountId: String,
        credential: String,
        request: BatchRequest
    ): List<BatchItemResult>
}
~~~

Ví dụ request có 3 operations:

~~~json
{
  "accountId": "acct-A",
  "items": [
    {"operationId":"op-1","noteId":"note-1","clientVersion":8},
    {"operationId":"op-2","noteId":"note-2","clientVersion":3},
    {"operationId":"op-3","noteId":"note-3","clientVersion":11}
  ]
}
~~~

Giả sử server trả HTTP 200 với kết quả nghiệp vụ:

~~~json
{
  "results": [
    {"operationId":"op-1","result":"APPLIED","serverVersion":8},
    {"operationId":"op-2","result":"CONFLICT","serverVersion":4},
    {"operationId":"op-3","result":"RETRY_LATER"}
  ]
}
~~~

**Chỉ `op-1` có thể ACKED**. `op-2` chuyển trạng thái cần giải quyết conflict; `op-3` chờ retry. **HTTP 200 tổng thể không có nghĩa cả batch đã được đồng bộ**, và giảm request count không được đổi lấy việc ACK nhầm tất cả.

### 12.3. Batch có thể gây lỗi tải lớn

- Server có thể từ chối do **body quá lớn** (ví dụ HTTP 413), quá nhiều items hoặc vượt timeout.
- Một payload lỗi có thể làm toàn bộ batch bị reject nếu API không hỗ trợ partial results.
- Gửi nhiều note cùng lúc có thể làm backend transaction/lock contention tăng, nhất là cùng tài khoản.
- Retry toàn batch sau timeout cần **idempotency per operation**, tránh gửi lại làm side effect trùng.
- Không batch vượt giới hạn privacy/authorization: request chứa dữ liệu A và B chung có thể tạo bug cấp quyền.

**Chọn `batchLimit` từ dữ liệu đo**, giới hạn số items và tổng bytes; khi server reject kích thước, giảm batch theo chính sách có điểm dừng, không retry cùng batch quá lớn mãi.

### 12.4. Transaction ACK theo từng item, không “all-or-nothing” giả

Trong mỗi kết quả `Applied`, repository phải:

1. Xác minh operationId và noteId được yêu cầu, thuộc đúng account.
2. Xác minh ACK theo contract và serverVersion hợp lệ.
3. Trong Room transaction, đánh dấu operation ACKED **có điều kiện**.
4. Cập nhật note SYNCED **chỉ nếu localVersion vẫn là bản vừa gửi**.
5. Nếu user sửa tiếp khi batch đang gửi, để note ở PENDING và xử lý version mới theo chính sách.

**Không lấy request count giảm làm bằng chứng đã giảm công việc CPU/DB**: batch lớn có thể làm transaction/JSON parse nặng hơn. Đo cả **bytes, CPU, thời gian pending và lỗi**, không chỉ requests.

## 13. Retry đúng lỗi, có backoff và không tạo vòng lặp nền

Không phải lỗi nào cũng nên retry tự động:

| Tình huống | Hành động gợi ý | Vì sao |
| --- | --- | --- |
| Offline, DNS/connection timeout, IOException tạm thời | Giữ operation, retry theo backoff + constraints. | Khi mạng trở lại có thể thành công. |
| HTTP 429 | Tôn trọng Retry-After nếu có và policy, giảm tốc. | Server đang giới hạn lưu lượng. |
| HTTP 5xx tạm thời | Retry có giới hạn/quy tắc. | Server có thể hồi phục. |
| HTTP 401 token hết hạn | Refresh auth hợp lệ hoặc AUTH_REQUIRED. | Retry mãi với token sai là công việc thừa. |
| HTTP 403 không có quyền | Dừng hoặc cần người dùng can thiệp. | Không đổi token account khác hay retry vô hạn. |
| HTTP 409/412 version conflict | Cần merge/rebase/resolve. | Backoff thời gian không làm expectedVersion tự đúng. |
| HTTP 400 payload sai vĩnh viễn | Ghi reason, sửa dữ liệu/contract. | Gửi lặp payload sai không giúp ích. |
| Server commit nhưng client timeout | Retry **cùng operationId/payload**. | Server có thể đã áp dụng; idempotency tránh trùng. |

**Cảnh báo về 401 và 403:** Cách diễn giải phụ thuộc API contract. Có hệ thống trả 404 để không tiết lộ sự tồn tại tài nguyên không được phép. Không dựa vào mã HTTP duy nhất để sửa quyền truy cập hoặc xóa dữ liệu.

### 13.1. Phân biệt retry của WorkManager và retry bên trong HTTP client

~~~text
Work attempt #1
   ├─ OkHttp attempt #1 → timeout
   └─ OkHttp attempt #2 → 503
Worker Result.retry()
           │
           ▼
Work attempt #2
   └─ OkHttp attempt #3 → success
~~~

Một WorkRequest có thể tạo nhiều network requests vì HTTP client tự retry/redirect hoặc adapter gọi lại. WorkManager `runAttemptCount` **không nhất thiết bằng** số HTTP requests. Đặt **requestId riêng mỗi lần HTTP attempt**, giữ **operationId không đổi**.

### 13.2. Không nuốt coroutine cancellation

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException

suspend fun attemptUpload(
    upload: suspend () -> Unit
): Boolean {
    return try {
        upload()
        true
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (network: IOException) {
        false
    }
}
~~~

**Ví dụ chỉ mô tả phân loại IOException**: một Boolean không đủ cho hệ thống production có AUTH_REQUIRED, CONFLICT, RETRY_LATER và các trường hợp đã ACK. Trong Worker, nên trả một **sealed outcome** hoặc error code domain; chỉ những outcome có thể hồi phục bằng thời gian/mạng mới chọn Result.retry().

### 13.3. Timeout không xóa operation

~~~text
T0: Room outbox op-42-v8 PENDING.
T1: Worker claim, gửi HTTP với Idempotency-Key=op-42-v8.
T2: Server commit phiên bản 8.
T3: Response mất, client thấy timeout.
T4: Outbox WAITING_RETRY, giữ snapshot/operationId.
T5: Worker retry op-42-v8.
T6: Server nhận idempotency key đã xử lý, trả ACK cũ.
T7: Room commit ACKED và note SYNCED nếu không có edit mới.
~~~

**Không tạo op-42-v9 ở T5 chỉ vì timeout.** Một operation mới là một ý định nghiệp vụ mới; retry không phải ý định mới.

### 13.4. Retry storm xuất hiện thế nào?

~~~text
Network lỗi 503
    │
    ├── HTTP interceptor retry liên tục
    ├── Coroutine loop retry không delay
    ├── Worker Result.retry()
    └── User mở màn, repository enqueue work khác
                  │
                  ▼
         Nhiều request trùng op
~~~

**Một nơi điều phối retry có trách nhiệm rõ** sẽ giảm storm: HTTP client chỉ retry trong giới hạn an toàn của nó, Worker xử lý backoff ở mức công việc, outbox giữ phiên bản/ID, UI không enqueue theo mỗi lần render. Kiểm tra trùng lặp bằng correlation ID và fake API đếm attempts.

### 13.5. Khi nào ngừng retry?

- Hết quyền: AUTH_REQUIRED/NEEDS_ATTENTION theo contract.
- Version conflict: cần giải quyết, không tự gửi lại mãi.
- Payload validation vĩnh viễn: giữ thông tin lỗi cho người dùng/diagnostics, không xóa dữ liệu thầm lặng.
- Người dùng xóa tài khoản hoặc yêu cầu ngừng đồng bộ: áp chính sách retention/xóa dữ liệu phù hợp, không gửi bằng credential người khác.
- Operation đã ACKED: không gửi lại vì một Worker cũ thức dậy; worker phải đọc lại trạng thái Room trước khi gửi.

**Không áp “retry tối đa 3 rồi xóa note”**: giới hạn lượt thử không được biến mất dữ liệu ngoại tuyến. Nếu WorkManager chuyển FAILED, outbox vẫn cần biểu diễn trách nhiệm chưa hoàn tất và đường khôi phục.

## 14. Worker chỉ xử lý những operation thật sự đủ điều kiện

Mẫu Worker nên **đọc outbox khi bắt đầu**, lấy credential của đúng account, xử lý một số lượng có giới hạn và phân loại kết quả. Không cần mở một mạng kết nối “cho chắc” khi queue rỗng.

### 14.1. Contract cho engine đồng bộ

~~~kotlin
package com.example.notebook.optimization

sealed interface SyncRunResult {
    data object NoWork : SyncRunResult
    data object Done : SyncRunResult
    data object Retry : SyncRunResult
    data object NeedsUserAction : SyncRunResult
}

interface AccountSyncEngine {
    suspend fun flushPending(accountId: String): SyncRunResult
}
~~~

`NoWork` khác `Done` ở mục đích giám sát: một Worker thức dậy mà không có pending có thể là bình thường sau race/dedup, nhưng tỷ lệ quá lớn cho thấy enqueue hoặc periodic schedule chưa tối ưu.

### 14.2. CoroutineWorker với dependency được inject

~~~kotlin
package com.example.notebook.optimization

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject
import java.io.IOException
import kotlinx.coroutines.CancellationException

@HiltWorker
class NotesOutboxWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted workerParams: WorkerParameters,
    private val engine: AccountSyncEngine
) : CoroutineWorker(appContext, workerParams) {
    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?.takeIf { it.isNotBlank() }
            ?: return Result.failure()

        return try {
            when (engine.flushPending(accountId)) {
                SyncRunResult.NoWork,
                SyncRunResult.Done -> Result.success()

                SyncRunResult.Retry -> Result.retry()

                // Nghĩa vụ vẫn nằm trong Room.
                SyncRunResult.NeedsUserAction -> Result.failure()
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (network: IOException) {
            Result.retry()
        }
    }
}
~~~

**Cấu hình cần thiết khi tích hợp:** WorkManager/Hilt WorkerFactory, plugin/dependencies tương thích, application Configuration, Manifest/network permission và Room DAO. Đây là một **Worker skeleton**: không xử lý tự động mọi loại lỗi server, không bảo đảm engine tách được các tài khoản chỉ nhờ một accountId trong InputData. Engine và backend phải thực thi scope/authorization.

**`Result.success()` không đồng nghĩa toàn bộ tài khoản đã đồng bộ** nếu engine chỉ làm một batch hoặc để lại AUTH_REQUIRED/CONFLICT. UI phải nhìn Room outbox/notes; công cụ đo phải có cả **pending count và tuổi pending** sau Worker kết thúc.

### 14.3. Engine phải làm gì trước HTTP?

~~~text
Worker start(accountId)
       │
       ▼
Đọc Room outstanding/outbox của accountId
       │
 ┌─────┴───────────┐
 │                 │
Không có due     Có due
 │                 │
 ▼                 ▼
NoWork        Credential đúng account?
                   │
            ┌──────┴──────┐
            │             │
           Không          Có
            │             │
            ▼             ▼
      NeedsUserAction   Claim từng operation
                         │
                         ▼
                 Batch theo contract
                         │
                         ▼
                 API + validate ACK
                         │
                         ▼
                 Room transaction
                         │
                         ▼
                 Recheck pending/reconcile
~~~

**Không đọc toàn bộ snapshot/body trước khi biết có credential hợp lệ** nếu làm vậy gây IO không cần thiết, nhưng phải biết có pending thuộc account nào để quyết định có work. Với dữ liệu nhỏ, một `COUNT` theo account thường rẻ hơn fetch 5.000 rows và parse JSON trước khi biết queue trống.

### 14.4. Giới hạn lượng công việc trong một lượt

Một Worker có thể bị giới hạn thời gian bởi hệ thống và WorkManager. Không giả định nó chạy vô hạn để drain cả triệu operations. Thiết kế:

- Xử lý các **batch có giới hạn items và bytes**.
- Tôn trọng cancellation và stop, không bắt Exception rồi tiếp tục HTTP âm thầm.
- Ghi progress/metrics nếu cần nhưng không đặt mọi body vào WorkData.
- Nếu còn due operations, lên kế hoạch một lượt tiếp theo **theo chính sách đáng tin**, không tạo vòng enqueue dày vô hạn.
- Nếu chỉ còn `WAITING_RETRY` chưa đến hạn, tránh chạy liên tục và trả `Result.retry()` ngay lập tức gây wakeups thừa; dùng cơ chế lịch/backoff phù hợp.

**Cẩn thận:** `Result.retry()` áp dụng lịch WorkManager cho cả work, không phải deadline chính xác riêng mỗi operation; nếu queue có nhiều operation với `nextAttemptAtMillis` khác nhau, thiết kế đồng bộ thời điểm đánh thức và trạng thái per-item phải được kiểm chứng.

### 14.5. Giới hạn số Worker song song

Một WorkManager process có thể chạy nhiều work types cùng lúc. Nếu app có **upload file lớn, backup, sync text**, cần giới hạn tài nguyên theo nhóm. Không dùng một coroutine `async` cho từng hàng outbox để gửi hàng nghìn request đồng thời.

| Tình huống | Chiến lược an toàn hơn |
| --- | --- |
| Nhiều note khác nhau, server có batch API | Batch với giới hạn và partial ACK. |
| Nhiều versions cùng một note | Serialize theo note, rebase/resolve trước khi gửi version sau. |
| Nhiều accounts đăng nhập | Credential/account scope riêng; giới hạn tổng throughput. |
| Upload attachment lớn | Queue riêng, số upload đồng thời nhỏ, constraints phù hợp. |
| Không có due operations | Kết thúc ngay, không khởi tạo HTTP session. |

## 15. Reconciliation: tránh tiết kiệm quá mức đến mức bỏ quên dữ liệu

Hai hệ thống **Room nghiệp vụ** và **WorkManager internal database** không nằm trong cùng một SQLite transaction của ứng dụng. Vì vậy có khoảng giữa **commit outbox** và **enqueue work**:

~~~text
T0: Room transaction commit note + outbox.
T1: Process bị kill / scheduler call gặp lỗi.
T2: Không có WorkRequest nào được enqueue.
T3: App mở lại, Room outbox vẫn PENDING.
~~~

Nếu bỏ qua reconciliation, app có thể không bao giờ gửi operation T0. Đây không phải “giảm công việc nền thành công”; đó là **mất tiến độ đồng bộ**.

### 15.1. Reconcile theo cơ hội phù hợp

~~~kotlin
package com.example.notebook.optimization

class PendingWorkReconciler(
    private val outbox: OutboxWriteDao,
    private val scheduler: SyncScheduler
) {
    suspend fun reconcileAccount(accountId: String) {
        if (outbox.countNotAcked(accountId) == 0) return
        scheduler.requestAccountSync(accountId)
    }
}
~~~

**Đây là khung minh họa**: `countNotAcked` bao gồm SENDING treo, CONFLICT và AUTH_REQUIRED; thực tế **không nên enqueue liên tục** khi chỉ còn những trạng thái không thể tự xử lý. Production nên kiểm tra **actionable state/due time**, lease recovery, quyền truy cập và lịch sẵn có để tránh đánh thức Worker vô ích.

### 15.2. Khi nào nên gọi reconcile?

- Sau khi người dùng đăng nhập đúng tài khoản và credentials hợp lệ.
- Khi mở ứng dụng/phiên làm việc mới, nhưng có **throttle/freshness** để không chạy lặp mỗi recomposition.
- Sau khi phát hiện scheduler enqueue thất bại hoặc work cũ vừa hoàn tất còn pending.
- Sau khi một operation chuyển từ AUTH_REQUIRED sang có thể gửi nhờ đăng nhập lại.
- Với một cơ chế bảo hiểm định kỳ **thưa** nếu có lý do nghiệp vụ và không làm nền vô ích.

**Đừng dùng BroadcastReceiver cho mọi connectivity change để đánh thức HTTP không kiểm soát**; Android giới hạn nhiều loại broadcast/background launches. Với công việc bền, WorkManager constraints là cơ chế chính. Reconcile cần thiết vì **sự tồn tại của outbox**, không vì UI vừa recompose.

### 15.3. Reconcile phải phân biệt trạng thái

| Outbox có gì? | Việc cần làm |
| --- | --- |
| Không có bất kỳ operation chưa ACK | Không enqueue. |
| Có PENDING được phép gửi | Enqueue/đảm bảo work đúng account. |
| Có WAITING_RETRY đã tới hạn | Hợp lệ để enqueue/retry có giới hạn. |
| Chỉ có WAITING_RETRY chưa tới hạn | Không đánh thức liên tục, sắp lịch theo policy. |
| Chỉ có AUTH_REQUIRED | Không upload bằng credential khác; chờ auth hợp lệ. |
| Chỉ có CONFLICT | Chờ giải quyết nghiệp vụ, không retry mù. |
| Chỉ có SENDING từ Worker chết | Kiểm tra lease/time window rồi recover sang trạng thái retry an toàn. |
| Có ACKED + PENDING | Chỉ gửi PENDING, không upload lại ACKED. |

**Một phép `COUNT(*)` tiện lợi chưa đủ thay policy**: nếu chỉ còn CONFLICT, gọi enqueue theo mỗi lần app resume vẫn là công việc nền không cần thiết.

### 15.4. Vòng đời của operation v8 sau crash

~~~text
T0: Room commit op-42-v8 PENDING.
T1: Work starts, claim op-v8 SENDING, gửi HTTP.
T2: Process kill trước khi nhận/ghi ACK.
T3: App mở lại: outbox SENDING bền.
T4: Lease recovery xác minh work cũ không còn chủ sở hữu hợp lệ.
T5: SENDING → WAITING_RETRY, GIỮ op-v8 và payload.
T6: Retry op-v8, server trả idempotent receipt nếu đã commit.
T7: Room ACKED và note SYNCED nếu không có edit mới.
~~~

**Không tự reset SENDING → PENDING ngay khi UI mở** nếu một Worker khác vẫn đang chạy, nhất là multi-process; phải có lease/claim ownership đáng tin hoặc thiết kế chỉ một Worker account được hoạt động. Trong đơn process app, process death loại bỏ coroutine cũ nhưng không chứng minh server đã rollback HTTP request.

### 15.5. Lượt WorkManager terminal nhưng outbox còn pending

WorkInfo.SUCCEEDED có thể chỉ nói **một lượt Worker đã chạy thành công**, trong khi server rate-limit hoặc đã phát sinh edit mới. UI không nên chỉ quan sát WorkInfo rồi báo “Đã đồng bộ”; hãy đọc Room outbox và so version của từng note.

**Invariant kiểm thử:** Sau một khoảng hoạt động hợp lệ, mọi actionable pending operation **hoặc được ACK**, **hoặc có đường retry/reconcile cụ thể với lý do**, không nằm im mãi vì một callback enqueue bị bỏ qua.

## 16. Tương thích Android: nền không phải môi trường chạy không giới hạn

Giảm công việc nền là cả **tối ưu tài nguyên** lẫn **tôn trọng chính sách hệ điều hành**. Android có nhiều cơ chế trì hoãn/bộ lập lịch, khác nhau theo API level, target SDK, thiết bị và trạng thái pin.

### 16.1. Doze, App Standby và lịch không chính xác

Khi thiết bị nhàn rỗi hoặc ứng dụng ít được sử dụng, hệ thống có thể trì hoãn network và jobs. WorkManager dựa vào các cơ chế scheduling phù hợp của Android; không bảo đảm một `OneTimeWorkRequest` chạy ngay lúc enqueue.

- **Doze** có thể trì hoãn truy cập mạng và xử lý nền.
- **App Standby buckets** ảnh hưởng quota/tần suất background jobs.
- **Battery Saver**, OEM restrictions và trạng thái mạng có thể làm lịch thay đổi.
- **PeriodicWorkRequest** không có nghĩa thực hiện chính xác mỗi mốc 15 phút; đây là khoảng tối thiểu/cadence xấp xỉ trong giới hạn hệ thống.
- **Force-stop** và process death có hành vi khác nhau; cần test phục hồi đúng API/thiết bị, không giả định mọi callback lifecycle đều được gọi.

**Không cố khắc phục bằng cách đánh thức điện thoại định kỳ qua exact alarms** cho sync bình thường. Exact alarm có giới hạn quyền/loại sử dụng và mục đích khác; sử dụng sai có thể ảnh hưởng pin và chính sách phân phối ứng dụng.

### 16.2. Foreground service không phải giải pháp cho mọi việc nền

Với một lô ghi chú vài KB có thể gửi khi có mạng, WorkManager thông thường thường phù hợp hơn việc mở foreground service kèm notification liên tục. Foreground service phù hợp cho những **tác vụ người dùng đang nhận thức và cần tiếp tục ngay** theo các điều kiện Android tương ứng, không phải “bật để chạy mọi lúc”.

Android các phiên bản mới giới hạn **khi nào được khởi chạy foreground service**, loại service, quyền và notification liên quan. Với thao tác truyền dữ liệu lớn trực tiếp do người dùng yêu cầu, cần đánh giá API user-initiated data transfer hoặc foreground work theo tài liệu Android hiện hành thay vì copy một mẫu service cũ.

### 16.3. Notification permission và nghĩa vụ đồng bộ khác nhau

Từ Android 13 (API 33), ứng dụng thường phải xin quyền **POST_NOTIFICATIONS** cho một số loại notification. Việc người dùng không cấp quyền notification **không tự động làm mất dữ liệu Room/outbox**. Tùy loại foreground service vẫn có yêu cầu/hiển thị hệ thống riêng; đừng lấy trạng thái notification làm nguồn sự thật cho đồng bộ.

**Kiểm thử độc lập:** Permission denied → ghi chú vẫn lưu local; work có thể chạy trong điều kiện được phép; UI hiển thị trạng thái local/ACK, không dựa vào một notification để cập nhật Room.

### 16.4. Network capability không bằng kết nối backend khỏe mạnh

Ngay cả khi `NetworkType.CONNECTED` thoả, server vẫn có thể timeout, DNS lỗi, captive portal, proxy, TLS error hoặc HTTP 429/503. **Không viết logic “CONNECTED → mark SYNCED”**; chỉ ACK server hợp lệ mới quyết định kết quả.

**Điều không nên làm:** tự polling `ConnectivityManager` mỗi giây bằng vòng lặp background. Để WorkManager kiểm tra constraints; nếu màn foreground cần thông tin online/offline cho UX, đăng ký callback có lifecycle/cleanup phù hợp và vẫn xử lý request failure.

### 16.5. Chính sách metered/roaming và quyền người dùng

Tùy sản phẩm:

- Đồng bộ text nhỏ có thể cho phép **metered network**, để nội dung không pending quá lâu.
- Đồng bộ attachment lớn có thể chỉ chạy trên **unmetered**, hoặc khi user chọn “Đồng bộ ngay” thì xử lý theo UX và policy.
- Roaming có thể có chi phí khác; không tự suy rằng mọi mạng di động đều như nhau.
- Với cơ chế tiết kiệm dữ liệu, trình bày rõ **cái gì đang chờ** và tại sao, tránh nhãn “Đang đồng bộ” vô hạn.

**Không đặt một constraint cứng quá mức** khiến ghi chú text bị kẹt khi người dùng chỉ có mạng metered trong nhiều ngày.

### 16.6. Giới hạn của thiết bị, OEM và target SDK

Một thiết bị thử nghiệm chạy Android cũ có thể cho phép công việc nền nhiều hơn Android mới. Kiểm thử trên ma trận đại diện:

| Môi trường | Cần quan sát |
| --- | --- |
| Android API thấp nhất ứng dụng hỗ trợ | WorkManager/permissions/network callback có API tương thích. |
| Android gần target SDK hiện hành | Foreground work, background restrictions, notification. |
| Emulator online/offline | Constraints, Room persistence, retry ổn định. |
| Thiết bị vật lý pin thấp | Battery Saver, job delay, UI feedback. |
| Mạng metered/unmetered | Upload text và attachment theo policy. |
| Process kill/reboot | Outbox tồn tại, reconcile hoạt động sau cơ hội chạy tiếp theo. |
| Thao tác đổi tài khoản | Credential/account scope không trộn, Worker cũ xử lý đúng. |

**Không rút ra kết luận “tương thích mọi Android”** từ một emulator với network luôn online và thiết bị luôn sạc.

## 17. Công cụ quan sát để tìm công việc thừa

### 17.1. Network Inspector: đếm request đúng loại

Trong Android Studio, **App Inspection → Network Inspector** có thể hiển thị requests/timing/body của những HTTP clients được hỗ trợ. Để debug một bản ghi note:

1. Mở build debug và chọn đúng process.
2. Ghi thời điểm bắt đầu kịch bản, accountId test và noteId test.
3. Thực hiện cùng một script typing/scroll/refresh.
4. Đếm requests theo **method/path/operationId**, không đếm mọi request của app như nhau.
5. Đánh dấu requests do user hành động, requests do refresh tự động, retry và cache revalidation.
6. So sánh sau tối ưu theo **cùng một khung thời gian và kịch bản**.

**Không thấy request trong Inspector chưa đủ chứng minh không gửi mạng**: có thể khác process/library, khoảng thời gian hoặc Network Inspector không capture stack đó. Với số đo đáng tin, kết hợp fake server/MockWebServer request logs và backend telemetry đã redacted.

### 17.2. Database Inspector: outbox và notes trước/sau

Các query minh họa khi app dùng schema mục 11:

~~~sql
-- Số operation của acct-A theo state:
SELECT state, COUNT(*) AS n
FROM sync_outbox
WHERE accountId = 'acct-A'
GROUP BY state
ORDER BY state;

-- Tất cả operations của note đang điều tra:
SELECT accountId, noteId, operationId,
       clientVersion, expectedServerVersion,
       state, attemptCount, nextAttemptAtMillis
FROM sync_outbox
WHERE accountId = 'acct-A'
  AND noteId = 'note-42'
ORDER BY createdAtMillis, operationId;

-- Phiên bản note local so với server:
SELECT accountId, noteId,
       localVersion, serverVersion, syncState
FROM notes
WHERE accountId = 'acct-A' AND noteId = 'note-42';
~~~

**Không cần SELECT snapshotBody chứa dữ liệu người dùng thật** để kiểm tra số lượng operation hoặc version. Query kết quả theo cùng file DB, process, account và thời điểm; rerun sau commit. Database Inspector thường cần thiết bị Android API 26+ cho chức năng SQLite inspection hiện đại; khả năng cụ thể tùy Android Studio/thiết bị.

### 17.3. WorkInfo: phân biệt đã enqueue và đã hoàn thành nghiệp vụ

Các trạng thái `ENQUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`, `BLOCKED` mô tả lịch thực thi. **WorkInfo.SUCCEEDED không bảo đảm mỗi outbox operation đều ACKED**.

Ghi:

~~~text
accountId=acct-A
uniqueWorkName=notes-sync:acct-A
workId=(UUID của WorkRequest)
state=ENQUEUED/RUNNING/...
runAttemptCount=(thực đo)
outboxPendingCount=(SQL cùng thời điểm)
httpAttemptCount=(quan sát được)
serverAckCount=(theo contract)
~~~

Nếu WorkInfo SUCCEEDED nhưng outbox còn PENDING, xem **batch size, queue drain, delayed retry, missed wake-up**, không tự gọi HTTP GET liên tục để cập nhật một màu trạng thái.

### 17.4. Structured metrics thay cho log body

~~~kotlin
package com.example.notebook.optimization

data class SyncMetric(
    val runId: String,
    val accountScope: String,
    val operationId: String?,
    val event: String,
    val attempts: Int = 0,
    val httpStatus: Int? = null,
    val bytesSent: Long = 0L,
    val bytesReceived: Long = 0L,
    val durationMillis: Long? = null
)

fun interface MetricsSink {
    fun record(metric: SyncMetric)
}

class RecordingMetricsSink : MetricsSink {
    val events = mutableListOf<SyncMetric>()
    override fun record(metric: SyncMetric) {
        events.add(metric)
    }
}
~~~

Fake trên phù hợp **unit test single-thread**. Với production/parallel workers cần sink/collector thread-safe, retention và privacy policy. `accountScope` nên dùng alias hoặc hashed identifier phù hợp, **không log token, email, note body, attachment hoặc raw personal data**.

### 17.5. Một lượt đo có đối chứng

~~~text
Run: debug-opt-001
Account: acct-A (test)
Task: nhập 120 thay đổi vào note-42 khi offline, sau đó online

BEFORE:
  httpRequests=(đếm thực tế)
  bytesSent=(đếm thực tế)
  bytesReceived=(đếm thực tế)
  workExecutions=(đếm thực tế)
  pendingAtEnd=(đếm thực tế)
  p95LocalSave=(đo thực tế)
  p95OnlineToAck=(đo thực tế)

AFTER:
  cùng kịch bản/thiết bị/OS/network profile
  ghi lại đúng các số đo trên

VALIDITY:
  room note body có đúng?
  operationId được retry an toàn?
  pending không bị kẹt vô hạn?
  account B không bị ảnh hưởng?
~~~

**Chỉ so “before = 120 requests, after = 1 request” nếu đã có phép đo thật.** Những con số ở mục 4 là giả định để luyện tính toán; không chuyển chúng thành báo cáo hiệu năng sản phẩm.

### 17.6. Đo pin và jank đúng công cụ

- Android Studio Profiler/energy profiling khi tương thích giúp nhìn chi phí CPU/network và hoạt động hệ thống.
- System tracing/Perfetto và Battery Historian hoặc công cụ đo pin phù hợp giúp phân tích wakeups, network và tiêu thụ năng lượng theo thiết bị.
- Macrobenchmark/JankStats dùng cho frame performance, scroll jank và startup khi có môi trường đo ổn định.
- Số liệu nên xem **phân phối (p50/p95), số lượt chạy và độ biến động**, không chỉ một điểm số duy nhất.

**Không tự suy tỷ lệ pin tiết kiệm từ tỷ lệ request giảm**. Đôi khi gửi một request lớn đúng lúc radio đang active tiết kiệm đáng kể; đôi khi batching tạo payload quá nặng làm CPU/DB tăng và jank UI tệ hơn. Chỉ benchmark thực tế mới cho câu trả lời.

## 18. Kiểm thử có điều khiển: chứng minh ít request nhưng không mất dữ liệu

Chia thành **ba tầng** để debug nhanh:

1. **JVM unit test:** ViewModel debounce/search, fake repository, backoff policy và scheduler decisions.
2. **Android instrumented Room test:** transaction ghi note/outbox, điều kiện claim và coalescing chưa gửi.
3. **WorkManager/API/thiết bị:** constraints, process death, actual HTTP request count, server idempotency và pin.

**Đừng gom cả ba vào một test End-to-End duy nhất** rồi ngủ 30 giây: khi fail sẽ khó biết do debounce, Room, WorkManager scheduling hay backend.

### 18.1. Fake Repository đếm lần gọi tìm kiếm

~~~kotlin
package com.example.notebook.optimization

class CountingRemoteNotesRepository : RemoteNotesRepository {
    val queries = mutableListOf<Pair<String, String>>()
    var refreshCalls = 0
        private set

    override suspend fun searchRemote(
        accountId: String,
        query: String
    ): List<SearchHit> {
        queries += accountId to query
        return listOf(SearchHit("note-42", "Ghi chú thử nghiệm"))
    }

    override suspend fun refreshAccount(
        accountId: String
    ): RefreshResult {
        refreshCalls++
        return RefreshResult.UpToDate
    }
}
~~~

Fake chỉ ghi lại các calls; không mở socket, không tạo Worker. Nó cần được **tạo mới mỗi test**, nếu không một test sau có thể thấy `queries` của test trước.

### 18.2. Coroutine test xác minh debounce và distinct

~~~kotlin
package com.example.notebook.optimization

import androidx.lifecycle.ViewModelStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotesSearchDebounceTest {
    @Test
    fun fastTypingCreatesOneQueryAfterIdleWindow() = runTest {
        Dispatchers.setMain(
            StandardTestDispatcher(testScheduler)
        )
        val store = ViewModelStore()
        try {
            val fake = CountingRemoteNotesRepository()
            val vm = NotesSearchViewModel("acct-A", fake)
            store.put("search", vm)

            val activeCollector = backgroundScope.launch(
                UnconfinedTestDispatcher(testScheduler)
            ) {
                vm.ui.collect { /* bật stateIn */ }
            }
            runCurrent()

            vm.onQueryChange("j")
            advanceTimeBy(100)
            vm.onQueryChange("je")
            advanceTimeBy(100)
            vm.onQueryChange("jet")

            advanceTimeBy(349)
            runCurrent()
            assertEquals(0, fake.queries.size)

            advanceTimeBy(1)
            runCurrent()
            assertEquals(
                listOf("acct-A" to "jet"),
                fake.queries
            )

            vm.onQueryChange("jet")
            advanceTimeBy(400)
            runCurrent()
            assertEquals(1, fake.queries.size)
            activeCollector.cancel()
        } finally {
            store.clear()
            Dispatchers.resetMain()
        }
    }
}
~~~

**Điểm đáng kiểm tra:** Không cần `Thread.sleep(350)` thật. `runTest` và virtual time giúp kiểm tra đúng mốc debounce mà không phụ thuộc tốc độ máy CI. Test xác minh **request count** và query cuối; không chứng minh server thực đã bị cancel hoặc pin giảm.

### 18.3. Test freshness policy theo clock giả

~~~kotlin
package com.example.notebook.optimization

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RefreshPolicyTest {
    @Test
    fun freshDataSkipsRequestUnlessUserForces() {
        val last = 1_000_000L
        val now = 1_050_000L
        val ttl = 120_000L

        assertFalse(
            shouldRefresh(last, now, ttl, userForced = false)
        )
        assertTrue(
            shouldRefresh(last, now, ttl, userForced = true)
        )
        assertTrue(
            shouldRefresh(
                last, 1_120_000L, ttl, userForced = false
            )
        )
        assertTrue(
            shouldRefresh(
                last, 900_000L, ttl, userForced = false
            )
        )
    }
}
~~~

**Ranh giới:** TTL phải được lưu/cập nhật sau successful refresh. Test này chỉ thử chính sách pure function, không tự bảo đảm Repository có single-flight Mutex hoặc HTTP cache đúng. Nếu API trả 304, xem contract để cập nhật freshness mà không xóa cached Room data.

### 18.4. Room test: hai lần lưu chưa gửi tạo một outbox mới nhất

Database fixture dành cho test:

~~~kotlin
package com.example.notebook.optimization

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, OutboxEntity::class],
    version = 1,
    exportSchema = false
)
abstract class OptimizationFixtureDatabase : RoomDatabase() {
    abstract fun notes(): NotesWriteDao
    abstract fun outbox(): OutboxWriteDao
}
~~~

Trong `src/androidTest`:

~~~kotlin
package com.example.notebook.optimization

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OutboxCoalescingRoomTest {
    private lateinit var db: OptimizationFixtureDatabase

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context, OptimizationFixtureDatabase::class.java
        ).build()
    }

    @After
    fun tearDown() {
        if (::db.isInitialized) db.close()
    }

    @Test
    fun onlyUnsentSnapshotIsReplaced() = runBlocking {
        db.notes().upsert(
            NoteEntity(
                accountId = "acct-A",
                noteId = "note-42",
                title = "Ghi chú thử",
                body = "Bản đã ACK v7",
                localVersion = 7L,
                serverVersion = 7L,
                syncState = "SYNCED",
                updatedAtMillis = 1_000L
            )
        )

        val requested = RecordingSyncScheduler()
        val newIds = listOf("op-42-v8", "op-42-v9")
        var nextId = 0
        val repository = OfflineNotesRepository(
            database = db,
            notes = db.notes(),
            outbox = db.outbox(),
            scheduler = requested,
            clock = Clock { 2_000L },
            ids = OperationIdFactory {
                newIds[nextId++]
            }
        )

        repository.saveNote(
            "acct-A", "note-42", "Ghi chú thử", "Bản v8"
        )
        repository.saveNote(
            "acct-A", "note-42", "Ghi chú thử", "Bản v9"
        )

        val due = db.outbox().getDueOperations(
            accountId = "acct-A",
            nowMillis = 2_001L,
            limit = 20
        )
        assertEquals(1, due.size)
        assertEquals("op-42-v9", due.single().operationId)
        assertEquals("Bản v9", due.single().snapshotBody)
        assertEquals(9L, due.single().clientVersion)
        assertEquals(
            9L, db.notes().find("acct-A", "note-42")
                ?.localVersion
        )

        assertTrue(
            db.outbox().getDueOperations(
                "acct-B", 2_001L, 20
            ).isEmpty()
        )
        assertEquals(2, requested.requests.size)
        assertEquals(
            requested.requests[0].workName,
            requested.requests[1].workName
        )
    }
}
~~~

**Giải thích số liệu:** Vì hai snapshot đều **chưa claim/gửi**, thao tác thứ hai thay snapshot pending đầu nên database còn **một operation mới nhất**. Nhưng `RecordingSyncScheduler` vẫn ghi **hai lời gọi yêu cầu lập lịch**; ở production, `enqueueUniqueWork(KEEP)` có thể gộp lịch tương ứng. **Không đồng nhất số lần gọi fake scheduler với số HTTP requests thực tế hoặc số WorkRequest đã được persist**.

### 18.5. Test không coalesce operation đã gửi

Đề xuất ca test:

1. Seed note v7 đã ACK.
2. Gọi save v8, outbox có op-42-v8 PENDING.
3. Worker `claimDue("acct-A","op-42-v8",...)` trả **1**, op v8 chuyển SENDING/attemptCount=1.
4. Người dùng save v9.
5. Query outbox phải còn **op v8 SENDING** và **op v9 PENDING**.
6. Không được gửi op v9 cho server có optimistic concurrency trước khi rebase/giải quyết version theo contract.

**Một test chỉ assert còn hai rows chưa đủ**: cần xác minh cả **operationId/payload v8 bất biến**, tình trạng account và bản version mới không bị đánh dấu SYNCED bởi ACK cũ.

### 18.6. Test enqueue thất bại nhưng local vẫn tồn tại

Tạo fake scheduler ném exception một lần:

~~~kotlin
val throwing = object : SyncScheduler {
    override fun requestAccountSync(accountId: String) {
        throw IllegalStateException(
            "Simulated enqueue failure"
        )
    }
}
~~~

Gọi Repository.saveNote trong Room test, assert:

- Receipt có `localSaved=true` và `schedulingRequested=false`.
- Notes có phiên bản mới, outbox vẫn PENDING.
- Khi thay scheduler bằng RecordingSyncScheduler và chạy reconciler, có yêu cầu sync đúng account.
- Không có operationId mới được tạo chỉ để gọi lại scheduler.

**Cẩn thận:** Nếu coroutine bị hủy sau Room commit, hàm có thể ném CancellationException trước khi trả receipt; dữ liệu đã commit vẫn bền. UI phải quan sát Room để biết trạng thái thật, không chỉ tin vào return value của một callback đã bị cancel.

### 18.7. Test WorkManager constraints và không tạo work vô ích

Đối với test tích hợp WorkManager, dùng **androidx.work:work-testing**, TestDriver và WorkerFactory đúng phiên bản. Cần kiểm tra:

- Khi CONNECTED constraint không đạt, Worker không gọi HTTP.
- Khi constraint đạt, Worker đọc Room và chỉ gửi actionable due operations.
- Nếu Room không có pending, Worker kết thúc với **NoWork** mà không mở API session.
- Với hai lần enqueue cùng unique name, không tạo hai lượt gửi trùng bất kể chain policy.
- Khi pending được thêm ngay lúc work cũ kết thúc, reconciliation bảo đảm còn đường xử lý.
- Nếu timeout/429/503, work theo retry/backoff và không xóa outbox.

**TestDriver không tái hiện hoàn toàn Doze, quota, force-stop hoặc battery drain**, nên cần device/system test bổ sung. Không gọi WorkManagerTestInitHelper để khởi tạo chồng lên WorkManager production đã auto-init trong cùng test process.

## 19. Đánh giá trade-off bằng một kịch bản đo có thể tái lập

Tối ưu phải được đánh giá trên **cùng dữ liệu, cùng máy và cùng tương tác**. Chỉ nhìn lượng request giảm có thể bỏ qua việc app pending lâu hơn hoặc UI khó dùng hơn.

### 19.1. Phân chia ba kịch bản benchmark

**Kịch bản A — Nhập nội dung, offline rồi online:**

~~~text
Precondition: note-42 phiên bản v7, đã ACK.
Network: offline.
Action: 120 thay đổi text trong 120 giây, lưu local.
After: bật mạng, cho WorkManager cơ hội chạy.
Expected:
  - local save không đợi server.
  - outbox bền, không mất bản cuối.
  - chỉ những operation còn nghĩa vụ mới được gửi.
  - ACK hợp lệ mới đổi local state.
~~~

**Kịch bản B — Mở màn danh sách và tìm kiếm:**

~~~text
Precondition: Room đã cache 150 ghi chú của acct-A.
Action: mở màn, đổi theme, scroll, nhập query "jetpack compose".
Expected:
  - recomposition/scroll không tự gọi GET.
  - search trong lúc typing giảm request theo debounce.
  - refresh chỉ khi TTL/forced event cho phép.
  - UI dùng Room khi offline.
~~~

**Kịch bản C — Outbox rỗng và ứng dụng ở nền:**

~~~text
Precondition: không có PENDING, SENDING, WAITING_RETRY actionable.
Action: app background trong khoảng theo kế hoạch test.
Expected:
  - không có vòng polling vô hạn.
  - không có Worker upload tự gửi HTTP chỉ để nhận empty result.
  - không có foreground service/exact alarm vô cớ.
  - nếu có periodic reconciliation hợp lệ, nó kết thúc nhanh.
~~~

### 19.2. Bảng so sánh minh họa, chưa phải benchmark thực

Các con số bên dưới là **giả định để học cách phân tích**:

| Chỉ số/kịch bản A | Trước tối ưu (giả định) | Sau tối ưu (giả định) | Cần kiểm chứng thêm |
| --- | ---: | ---: | --- |
| HTTP upload requests | 120 | 1 | Tất cả edits trung gian có được phép gộp? |
| Bytes payload upload | 36.000 B | 1.200 B | Có cùng dữ liệu cuối/overhead được tính đầy đủ? |
| Số operation local cuối | 120 | 1 | Có operation đã gửi hoặc cần audit riêng? |
| Worker enqueue calls | 120 | 120 hoặc ít hơn | KEEP có gộp work? Có bỏ sót wake-up? |
| Work executions thật | Cần đo | Cần đo | Không suy từ enqueue calls. |
| Time to local-save (p95) | Cần đo | Cần đo | Không được tăng quá mục tiêu UX. |
| Time online-to-ACK (p95) | Cần đo | Cần đo | Pending không bị trì hoãn quá mức. |
| Dữ liệu bị mất/duplicated | 0 theo yêu cầu | **Bắt buộc 0** | Test crash, timeout, conflict và retries. |

**Không nên tính phần trăm tiết kiệm pin từ bảng này**. Đặc biệt, một outbox được coalesced trong Room không có nghĩa WorkManager bị enqueue đúng một lần; scheduler được gọi nhiều lần nhưng unique work có thể gộp. Nếu cần giảm cả **enqueue calls**, có thể áp một coordinator/throttle event có bảo đảm reconciliation, nhưng không dựa vào một flag in-memory duy nhất có thể mất khi process death.

### 19.3. Tối ưu có thể làm tệ hơn nếu làm sai

| Cách “giảm request” | Hậu quả nếu thiếu ràng buộc |
| --- | --- |
| Cache mãi không refresh | Người dùng thấy dữ liệu stale và conflict. |
| Debounce mọi sự kiện save | Một số thay đổi không có outbox bền nếu app chết giữa chừng. |
| Gộp operation đã gửi | Server có thể đã áp dụng payload cũ; mất idempotency. |
| Chỉ chạy khi charging+unmetered | Ghi chú nhỏ chờ nhiều ngày. |
| Đặt periodic interval thật lớn | Thiếu đường phục hồi khi enqueue bị mất. |
| Chỉ dùng KEEP và không reconcile | Race bỏ sót operation phát sinh cuối lượt work. |
| Gộp 10.000 items/request | 413/timeout, CPU và memory spike. |
| Cancel HTTP sau mọi recompose | Có thể hủy liên tục và không có request hoàn thành. |
| Bỏ mọi status check | UI không biết đã ACK hoặc cần user action. |

**Tiêu chuẩn đánh giá:** Tăng hiệu quả trong **giới hạn trải nghiệm và tính đúng**, không cố ép một chỉ số về 0 rồi bỏ qua các chỉ số còn lại.

### 19.4. Quy trình thử nghiệm trước/sau

1. Tạo **fixture test-only** với cùng noteId, accountId, các phiên bản và số thao tác.
2. Cố định app build, Android version, thiết bị, chế độ pin, profile mạng và khoảng đo.
3. Chạy baseline nhiều lần, đo median/p95/độ biến động.
4. Áp **một nhóm tối ưu** tại một thời điểm: Compose/network dedup, cache, WorkManager hoặc batching.
5. Chạy lại cùng kịch bản, thu HTTP counts/bytes, Worker executions, pending age và UX metrics.
6. Thực hiện **regression tests**: offline, timeout sau commit, token hết hạn, 409 conflict, account A→B, process death.
7. Chỉ chấp nhận tối ưu nếu **không phá bất biến dữ liệu và độ trễ**.

**Không tự ghi số đo “PASS” từ lý thuyết**. Kết quả trong bài mô tả cách tổ chức benchmark; khi thực hành cần điền số đo thật và phiên bản thiết bị.

## 20. Ma trận kiểm thử giảm công việc mạng/nền

Mỗi ca là **một tình huống độc lập**; khi cần nhiều trạng thái, chúng thuộc cùng một ca đã định nghĩa. Không cộng dồn số operation hoặc retry từ ca trước. Các giá trị **350 ms**, **20 items**, **acct-A/note-42** chỉ là ví dụ học tập.

### 20.1. Compose, ViewModel và tìm kiếm

| Ca | Đầu vào và hành động | Kết quả cần xác minh |
| --- | --- | --- |
| 01 | Render Composable nhiều lần, không event refresh. | HTTP request count không tăng. |
| 02 | `LaunchedEffect(accountId)` khi recompose cùng key. | Không chạy lại effect chỉ vì recompose. |
| 03 | Rời route rồi vào lại. | Freshness policy kiểm tra và không refresh thừa. |
| 04 | Hai màn cùng gọi refresh acct-A. | Single-flight/dedup tránh hai HTTP trùng in-flight. |
| 05 | A→B khi A request chưa xong. | B không nhận cache/response của A. |
| 06 | Nhập j→je→jet với khoảng 100 ms, debounce 350 ms. | Chỉ query cuối được gửi sau khoảng lặng. |
| 07 | Dừng gõ lâu hơn debounce giữa ký tự. | Nhiều queries có thể hợp lệ; không assert luôn đúng một. |
| 08 | Cùng query được gửi lại qua state update y hệt. | distinctUntilChanged tránh request lặp không chủ ý. |
| 09 | Người dùng nhấn Thử lại cùng query. | Event retry riêng vẫn tạo request dù text không đổi. |
| 10 | Query A chậm, user nhập query B mới. | Kết quả A lỗi thời không ghi đè B. |
| 11 | Room Flow emit list bằng nhau sau invalidation. | Downstream mapping/render không lặp không cần thiết. |
| 12 | Error fetching nhưng Room có notes. | UI vẫn có dữ liệu local, phân biệt lỗi refresh. |

### 20.2. Cache, GET, dữ liệu lớn và polling

| Ca | Đầu vào và hành động | Kết quả cần xác minh |
| --- | --- | --- |
| 13 | TTL 120 giây, cache chỉ mới 50 giây. | Không GET tự động. |
| 14 | TTL hết, server trả 304. | Giữ Room data, cập nhật freshness hợp lệ, bytes thấp. |
| 15 | TTL hết, server trả 200 với ETag mới. | Commit dữ liệu mới và validator tương ứng. |
| 16 | Cache đã mất nhưng chỉ còn ETag. | Client full-fetch hợp lệ, không hiển thị cache không tồn tại. |
| 17 | A/B có URL note tương tự và ETag khác. | Validator/cache không trộn account. |
| 18 | 5.000 ghi chú, danh sách chỉ xem trang đầu. | Paging tránh tải toàn bộ khi không cần. |
| 19 | Server delta có tombstone xóa note. | Local không giữ note đã bị xóa vì delta bỏ sót tombstone. |
| 20 | FCM push đến muộn hoặc bị mất. | App vẫn có đường reconcile/fetch hợp lệ. |
| 21 | Không có job cần theo dõi nhưng màn foreground. | Không khởi động polling /status. |
| 22 | Người dùng rời màn progress. | Poll lifecycle ngừng; WorkManager nghĩa vụ vẫn bền. |
| 23 | Attachment lớn trên mạng metered. | Constraint/chính sách Wi-Fi hoặc lựa chọn người dùng được tôn trọng. |
| 24 | Ghi chú text nhỏ trên metered được phép. | Không bị giữ pending vì ràng buộc charging không liên quan. |

### 20.3. Outbox, WorkManager và retry

| Ca | Đầu vào và hành động | Kết quả cần xác minh |
| --- | --- | --- |
| 25 | Save offline v8, v9 chưa claim. | Outbox chỉ còn snapshot chưa gửi mới nhất nếu hợp đồng cho phép gộp. |
| 26 | Claim v8 rồi user lưu v9. | Operation v8 giữ nguyên, v9 tạo riêng. |
| 27 | Worker A, Room không có due pending. | Không gọi API, engine trả NoWork. |
| 28 | Hai lần requestAccountSync(A) khi work A đang active. | Không tạo hai upload trùng cho một operation. |
| 29 | Worker A RUNNING đã quét hết, operation mới commit. | Có reconcile/missed-wakeup recovery. |
| 30 | Process chết sau commit trước enqueue. | Outbox còn, phiên sau tìm được và enqueue. |
| 31 | Process chết khi SENDING. | Lease recovery, retry cùng operationId. |
| 32 | Server commit rồi timeout. | Retry cùng ID/payload, server side effect chỉ một lần. |
| 33 | Batch 20 items, chỉ 18 APPLIED. | Chỉ 18 operation ACKED; 2 còn xử lý theo result. |
| 34 | Batch payload quá lớn bị 413. | Chia batch/giới hạn bytes; không retry mù cùng kích thước. |
| 35 | HTTP 429 có Retry-After. | Backoff hợp lệ, không busy-loop. |
| 36 | HTTP 401/403. | Không dùng token B cho A hoặc retry vô hạn. |
| 37 | HTTP 409 expectedVersion stale. | Conflict/rebase, không chuyển SYNCED giả. |
| 38 | ACK v8 tới sau local v9. | v9 vẫn PENDING, không bị ACK nhầm. |
| 39 | WorkInfo.SUCCEEDED nhưng outbox PENDING. | UI không báo hết pending, có đường xử lý tiếp. |
| 40 | Queue chỉ chứa AUTH_REQUIRED/CONFLICT. | Reconcile không enqueue liên tục vô ích. |

### 20.4. Tương thích, chi phí và cách ly

| Ca | Đầu vào và hành động | Kết quả cần xác minh |
| --- | --- | --- |
| 41 | Android Doze/Battery Saver. | App chấp nhận work bị trì hoãn; local save không lỗi. |
| 42 | NetworkType.CONNECTED nhưng server DNS lỗi. | Worker retry theo policy, không đánh SYNCED. |
| 43 | Mạng metered/unmetered chuyển đổi. | Text/attachment theo constraint đã công bố. |
| 44 | Notification permission denied. | Room/outbox không mất; không suy sync state từ notification. |
| 45 | Một tài khoản logout, tài khoản khác login. | Work/token/DB phân account; không gửi A bằng token B. |
| 46 | Chạy lại test sau ca khác. | Fake counters/Room/scheduler không rò state giữa test. |
| 47 | Network Inspector không capture thư viện đang dùng. | Không kết luận “zero HTTP” mà chưa đối chiếu server log. |
| 48 | Thử giảm request theo kịch bản A. | So request/bytes/Worker/pending age và độ trễ, không chỉ số lần enqueue. |
| 49 | Stress 5.000 items/lớn body. | Đo memory/jank với benchmark, không chỉ “không crash”. |
| 50 | Process kill và app chạy lại. | Không mất outbox; không bắt buộc một callback finally đã chạy. |

### 20.5. Nơi test phù hợp

| Loại | Công cụ | Phạm vi xác minh |
| --- | --- | --- |
| Debounce/freshness | JUnit + kotlinx-coroutines-test | Virtual time, queries được gọi, decision logic. |
| Room outbox/coalescing | AndroidJUnit4 + Room in-memory | Transaction, SQL conditions, snapshot và version. |
| WorkManager enqueue/constraints | androidx.work:work-testing, TestDriver, WorkerFactory | Lập lịch, state, retry theo điều kiện test. |
| HTTP ETag/batch/timeout | MockWebServer hoặc fake API và contract tests | Request headers/payload/results, retry/idempotency ở client. |
| Backend idempotency/authorization | Staging integration/security tests | Server thực thi quyền và receipt bền. |
| Compose rendering/interaction | Compose UI test | Không gọi mạng do render, UI pending/synced đúng. |
| Pin/Doze/hiệu năng | Device profiling, Macrobenchmark/system tracing | Năng lượng, jank, scheduling thực tế. |

**Đừng tự gán PASS cho bảng này trước khi test**. Nó là **ma trận để triển khai**; phần evidence phải được thu từ một lần chạy thật, có thông tin thiết bị/SDK và script thao tác.

## 21. Các lỗi tối ưu hóa thường gặp

### Lỗi 1 — Gọi API trực tiếp trong Composable body

Mọi lần recompose có thể tạo request mới. **Sửa:** event/LaunchedEffect có key đúng, ViewModel/Repository làm owner và freshness policy kiểm soát fetch.

### Lỗi 2 — Coi LaunchedEffect(Unit) chạy đúng một lần vĩnh viễn

Khi route được đưa vào composition lại, Activity recreation hoặc process phục hồi, effect có thể chạy mới. **Sửa:** Repository dùng TTL/in-flight dedup thay vì giả định effect lifetime là app lifetime.

### Lỗi 3 — Nhận mỗi ký tự TextField rồi lập tức gọi search API

Gõ nhanh tạo nhiều GET không cần thiết. **Sửa:** `debounce`, `distinctUntilChanged`, `flatMapLatest` cho search preview; tách user-forced refresh.

### Lỗi 4 — Dùng debounce cho thao tác ghi dữ liệu bền

App bị kill trước khoảng lặng, thay đổi chưa có trong Room/outbox. **Sửa:** định nghĩa chính sách lưu rõ; dữ liệu cần bền phải được commit đúng thời điểm, coalescing outbox sau commit theo contract.

### Lỗi 5 — Coi flatMapLatest cancellation là rollback server

Client dừng chờ kết quả nhưng request có side effect có thể đã được server xử lý. **Sửa:** dùng cho search/read-only; với mutation cần idempotency và outbox bền.

### Lỗi 6 — Dùng distinctUntilChanged làm mất nút Thử lại

Cùng query text không tạo emission mới. **Sửa:** nút retry là event riêng với generation/tín hiệu riêng, không dựa vào đổi text giả.

### Lỗi 7 — Fetch Room rồi vẫn GET toàn bộ ở mỗi lần mở màn

Cache local không giảm traffic. **Sửa:** freshness TTL, conditional GET/delta khi hợp lệ và explicit user refresh.

### Lỗi 8 — Dùng TTL global cho mọi tài khoản

Refresh acct-A làm acct-B tưởng cache còn mới. **Sửa:** freshness/cache/validators theo account và representation.

### Lỗi 9 — Coi ETag/HTTP 304 là dữ liệu mới

304 thường không có body JSON để upsert; nếu xóa Room data rồi “xử lý 304”, UI rỗng sai. **Sửa:** giữ cache tương ứng validator, cập nhật metadata freshness theo contract.

### Lỗi 10 — Chỉ đo số request, bỏ qua bytes và latency

Một batch 10 MB có thể tệ hơn 10 request nhỏ trong một số điều kiện. **Sửa:** đo request count, bytes, p95 latency, CPU, memory, jank và pin.

### Lỗi 11 — Polling mỗi giây dù không có việc

App đánh thức CPU/modem, tốn pin. **Sửa:** dừng khi job terminal, dùng lifecycle, push signal hoặc WorkManager/reconcile có điều kiện.

### Lỗi 12 — Dùng PeriodicWorkRequest như timer chính xác mỗi vài giây

Periodic work không phải cron chính xác; minimum repeat interval có giới hạn. **Sửa:** lịch nền thưa, chấp nhận Doze/quota; tương tác realtime có owner foreground phù hợp.

### Lỗi 13 — Mọi note text đều đòi UNMETERED và CHARGING

Chờ Wi-Fi/sạc vô hạn nếu user chỉ có mạng di động. **Sửa:** constraints theo kích thước/giá trị và tùy chọn người dùng, tách attachment khỏi text.

### Lỗi 14 — Mọi thao tác được đánh dấu expedited

Tiêu quota, không bảo đảm chạy ngay, có thể bị hạ ưu tiên. **Sửa:** chỉ expedited khi thực sự cấp bách, kiểm thử OutOfQuotaPolicy và fallback.

### Lỗi 15 — Khởi động foreground service cho một GET nhỏ

Tạo notification/tài nguyên và chạm giới hạn background service không cần thiết. **Sửa:** coroutine theo lifecycle hoặc WorkManager cho công việc bền.

### Lỗi 16 — Lưu note chỉ sau khi server trả HTTP 200

Offline user không lưu được. **Sửa:** Room local transaction trước, outbox bền, UI báo “Đã lưu trên thiết bị” sau commit.

### Lỗi 17 — Enqueue WorkManager trước Room commit

Worker có thể chạy trước khi outbox xuất hiện và kết thúc NoWork. **Sửa:** commit note + outbox trước, enqueue sau, có reconciliation cho khoảng gap.

### Lỗi 18 — Coi KEEP bảo đảm mọi operation được gửi

Work đang RUNNING có thể khiến enqueue mới bị bỏ ngay sau lần quét cuối. **Sửa:** drain/điểm đối soát/reconcile pending và test race đó.

### Lỗi 19 — Dùng REPLACE để “bắt buộc sync ngay” mọi lần lưu

Worker đang gửi có thể bị cancel lặp đi lặp lại, gây retry/side effects. **Sửa:** chọn unique policy theo workload, tránh thay work vô tội vạ và giữ operation idempotent.

### Lỗi 20 — Dùng một unique work name cho mọi tài khoản

Work A/B đè nhau hoặc tráo token. **Sửa:** unique name, Worker input, DAO và credential đều có account scope.

### Lỗi 21 — Xóa mọi outbox PENDING để giữ queue nhỏ

Có thể xóa nghĩa vụ đồng bộ của note khác hoặc thao tác audit không gộp. **Sửa:** chỉ coalesce snapshot chưa claim của **cùng account/note** khi domain cho phép.

### Lỗi 22 — Gộp operation SENDING/WAITING_RETRY đã từng gửi

Server có thể đã commit payload cũ, làm retry với cùng ID nhưng khác payload. **Sửa:** không đổi ID/payload sau khi gửi; operation mới phải có ID riêng và giải quyết thứ tự.

### Lỗi 23 — Gửi v9 trước ACK v8 cùng note

ExpectedServerVersion có thể stale, gây 409 hoặc ghi sai thứ tự. **Sửa:** serialize version per note và rebase/resolve đúng contract.

### Lỗi 24 — Batch HTTP 200 thì ACKED tất cả

Server có thể partial success. **Sửa:** đọc result theo từng operationId và commit đúng row.

### Lỗi 25 — Batch quá lớn làm server 413/timeout

Retry toàn bộ y nguyên chỉ tăng lưu lượng. **Sửa:** giới hạn items/bytes, chia lô và kiểm tra server contract.

### Lỗi 26 — Retry 401, 403, 409 như lỗi mạng tạm

Không có quyền/version conflict không tự hết do đợi. **Sửa:** AUTH_REQUIRED/NEEDS_ATTENTION, xử lý theo nghiệp vụ.

### Lỗi 27 — Timeout là tạo operationId mới

Server có thể đã commit, tạo side effect trùng. **Sửa:** giữ operationId/payload bất biến và backend idempotency.

### Lỗi 28 — Đánh SUCCEEDED cho Worker rồi xóa hết outbox

WorkInfo.SUCCESS không chứng minh server ACK. **Sửa:** chỉ mark ACKED sau response hợp lệ và transaction, giữ pending khác.

### Lỗi 29 — Không phục hồi SENDING sau process death

Operation có thể treo vĩnh viễn. **Sửa:** lease/owner, timeout recovery và reconcile giữ nguyên ID.

### Lỗi 30 — Reconcile gọi enqueue với cả CONFLICT/AUTH_REQUIRED

Worker thức dậy liên tục mà không có cách tự xử lý. **Sửa:** phân loại actionable pending, chỉ đánh thức khi có quyền/đến hạn.

### Lỗi 31 — Không tính cancellation/Scope của Flow

Màn hình đã đóng nhưng polling/search tiếp tục. **Sửa:** lifecycle-aware collector, sharing policy và cancellation propagate đúng.

### Lỗi 32 — Một single-flight cache bỏ qua accountId

Response A có thể được dùng cho B, là bug quyền riêng tư nghiêm trọng. **Sửa:** cache key theo account/auth/filters, reset khi logout/đổi phiên.

### Lỗi 33 — Lạm dụng Room Flow `distinctUntilChanged`

Cho rằng toán tử này ngăn Room query hoặc loại bỏ hoàn toàn CPU. **Sửa:** đo database queries, projection/index/Paging và map downstream.

### Lỗi 34 — Tin Network Inspector không có request nghĩa là không có HTTP

Inspector có giới hạn theo process/HTTP library/Android version. **Sửa:** kiểm tra WorkInfo, fake server/backend logs và đúng cửa sổ thời gian.

### Lỗi 35 — Một UI test pass được coi là benchmark pin

Không crash không chứng minh tiết kiệm pin. **Sửa:** đo trên thiết bị với profiler/tracing, pin/network profiles ổn định và có đối chứng.

### Lỗi 36 — Xóa dữ liệu pending khi người dùng tắt sync

Tắt đồng bộ chỉ là policy execution; không mặc định đồng nghĩa user muốn xóa local changes. **Sửa:** giữ outbox theo retention/consent policy và giải thích trạng thái.

### Lỗi 37 — Lưu token trong WorkData để “tiết kiệm fetch”

Token có thể bị lưu lâu trong WorkManager internal DB/log và hết hạn trước khi Worker chạy. **Sửa:** WorkData chỉ mang account/operation IDs phi bí mật, credential được lấy an toàn lúc chạy.

### Lỗi 38 — Tạo một Worker cho mỗi ký tự/đoạn gõ

Nhiều lịch và wakeups gây tốn pin, trong khi dữ liệu có thể coalesced. **Sửa:** local transaction + unique account sync + batch/reconcile; không gắn schedule với mỗi lần recompose.

### Lỗi 39 — Tối ưu làm mất khả năng quan sát

Không có correlation ID, không biết operations nào được gộp hay bị bỏ. **Sửa:** metrics redacted cho local commit, coalescing, WorkInfo, HTTP attempts và ACK.

### Lỗi 40 — Áp kết quả tối ưu từ một emulator cho mọi thiết bị

Doze/quota/OEM/network khác nhau. **Sửa:** thử Android API/device matrix, đo pin/latency trên thiết bị và đánh giá regression ở điều kiện kém thuận lợi.

## 22. Bài tập thực hành

**Quy tắc chung:** Mỗi bài là **một ca độc lập** trừ khi đề mô tả rõ chuỗi sự kiện trong cùng ca. Dữ liệu mặc định của bài học là **account acct-A**, **note-42**, bản server v7 và 120 lần sửa khi offline; đây là **fixture giả**, không có backend thật. Không cộng dồn số request, phiên bản hoặc trạng thái giữa các bài.

### Bài 1 — Tìm request phát sinh do recomposition

Một màn Compose gọi `repository.startRefresh()` ngay trong body. Người dùng mở màn, sau đó state animation thay đổi 20 lần, Composable recompose nhiều lượt.

Hãy giải thích vì sao lượng HTTP không còn gắn với hành động người dùng. Vẽ lại trách nhiệm **Composable → ViewModel → Repository** và chỉ ra một cách fetch có owner.

### Bài 2 — LaunchedEffect không phải chính sách cache

Developer chuyển fetch vào `LaunchedEffect(Unit)` rồi tuyên bố “app chỉ fetch đúng một lần”.

Nêu ba tình huống effect có thể chạy lại trong vòng đời ứng dụng. Đề xuất TTL, single-flight và forced refresh theo account để tránh request thừa.

### Bài 3 — Debounce 350 ms

Người dùng nhập query:

~~~text
t=0 ms:    "a"
t=100 ms:  "an"
t=220 ms:  "and"
t=570 ms:  không gõ thêm
~~~

Với `debounce(350)` và upstream collector đang hoạt động, có bao nhiêu query được phát tới backend trong khoảng này? Tại thời điểm nào? Nếu người dùng dừng 500 ms sau mỗi ký tự, đáp án thay đổi như thế nào?

### Bài 4 — distinctUntilChanged và nút Retry

Request search cho query `jetpack` bị lỗi. Người dùng bấm **Thử lại**, nhưng ViewModel chỉ set `query.value = "jetpack"`; không có request mới.

Vì sao? Thiết kế một event Retry riêng không cần sửa query giả.

### Bài 5 — Không dùng flatMapLatest cho outbox mutation

Một nhóm quyết định “chỉ gửi bản sửa mới nhất” bằng cách áp `flatMapLatest` trực tiếp lên Flow các sự kiện UPDATE gửi server; khi sự kiện mới đến, request cũ bị cancel.

Nêu **hai tình huống mất tính đúng** có thể xảy ra và kiến trúc Room outbox thay thế.

### Bài 6 — Cache GET với ETag

Server lần đầu trả **200 + ETag="rev-17"** và danh sách 150 note. Lượt tiếp theo client gửi `If-None-Match: "rev-17"`, server trả **304**.

Client có nên xóa Room và render emptyList không? Số request trong hai lượt là bao nhiêu và 304 giúp giảm chủ yếu chi phí nào?

### Bài 7 — TTL và refresh người dùng

Giả sử `lastSuccessfulRefreshAtMillis=1_000_000`, `nowMillis=1_050_000`, TTL=120.000 ms. Người dùng chưa yêu cầu refresh.

Có nên gọi GET? Nếu người dùng kéo để Refresh thì sao? Nếu đồng hồ thiết bị vừa lùi về 900.000 ms, policy trong bài đưa ra quyết định nào và vì sao?

### Bài 8 — Room Flow tạo vòng lặp network

Repository có `dao.observeNotes().onEach { remote.refreshAndWriteRoom() }`. Mỗi lần refresh ghi Room, Flow lại emit.

Hãy giải thích vòng lặp và tái cấu trúc khi nào refresh được phép xảy ra. Có thể dùng `distinctUntilChanged()` để thay thế mọi kiểm soát request không?

### Bài 9 — Coalescing khi offline

Note-42 ban đầu localVersion=7/serverVersion=7/SYNCED. Người dùng sửa ba lần offline tạo bản v8, v9, v10; chưa có operation nào được claim/sent. Backend chấp nhận snapshot cuối.

Hãy mô tả outbox sau mỗi lần nếu dùng `deleteNeverSentPending`, phiên bản nào được gửi cuối cùng và điều kiện nào khiến cách gộp này không còn an toàn.

### Bài 10 — Operation đã SENDING

WorkManager claim op-v8, gửi HTTP; user tiếp tục sửa tạo v9. Developer muốn xóa op-v8 và đổi payload của op-v8 thành v9 để giảm số row.

Hãy giải thích vì sao không được, điều gì có thể đã xảy ra trên server, và cách xử lý op-v9 có optimistic version.

### Bài 11 — Worker KEEP race

~~~text
T0 Work A RUNNING, quét hết outbox.
T1 User save op-v9, Room commit.
T2 enqueueUniqueWork KEEP cùng tên.
T3 Work A kết thúc.
~~~

Vì sao op-v9 có thể bị bỏ sót dù enqueue được gọi? Nêu hai cơ chế phục hồi và một test fake scheduler kiểm tra tình huống này.

### Bài 12 — Offline và điều kiện mạng

Thiết bị mất mạng, WorkManager có `NetworkType.CONNECTED`, Room còn op-42-v8 PENDING.

UI nên hiển thị gì? Có nên phát HTTP mỗi giây để kiểm tra mạng không? Từ CONNECTED có thể suy ra backend sẽ trả 200 không?

### Bài 13 — Constraints quá chặt

Ứng dụng yêu cầu **UNMETERED + CHARGING** cho mọi thao tác, kể cả note text 200 byte. Người dùng nhiều ngày chỉ dùng 4G và không sạc khi online.

Tối ưu pin/mạng này gây hậu quả gì? Đề xuất constraints khác nhau cho text và video 500 MB.

### Bài 14 — Batch 60 operations, tối đa 20 mỗi request

Giả sử **60 operations thuộc 60 note độc lập**, backend hỗ trợ batch size 20 và mỗi operation có một kết quả ACK riêng.

Cần bao nhiêu request tối thiểu theo phép chia lý tưởng? Nếu batch HTTP 200 nhưng 18/20 items APPLIED, 1 CONFLICT, 1 RETRY_LATER thì bao nhiêu items trong batch đó được ACK?

### Bài 15 — HTTP 429 và timeout sau commit

Cho hai nhánh độc lập:

1. Server trả 429 kèm Retry-After 60.
2. Server đã commit op-v8 nhưng client timeout trước response.

Chọn chiến lược retry cho từng nhánh. Khi retry nhánh (2), operationId và payload có được thay đổi không? Có thể tuyên bố WorkManager chạy chính xác sau 60 giây ở nhánh (1) không?

### Bài 16 — Không có due operations

Worker thức dậy khi Room outbox không có PENDING hoặc WAITING_RETRY đã đến hạn. Nhưng code vẫn tạo HTTP client và gọi POST /sync với `items=[]`.

Đề xuất cách giảm công việc. Cần đo hai chỉ số nào để xác nhận thay đổi có giá trị?

### Bài 17 — Reconciliation sau process death

~~~text
T0 Room commit note-42 v8 và outbox op-v8.
T1 Process bị kill trước WorkManager.enqueue().
T2 App mở lại.
~~~

Outbox phải ở trạng thái nào? Cơ chế nào tìm lại và yêu cầu work? Vì sao một biến `wasSyncQueued=true` chỉ nằm trong ViewModel không đủ?

### Bài 18 — A logout và B login

Worker đang xử lý outbox acct-A, user logout A rồi login acct-B. Một cache repository dùng key chỉ `"notes"` và Worker lấy token của “current account”.

Tìm hai lỗi chính và sửa scope của **cache, Worker input, credential provider và Room query**. Nêu test ngăn dữ liệu A xuất hiện ở B.

### Bài 19 — Khẳng định pin tiết kiệm

Một báo cáo nêu “HTTP requests giảm từ 120 xuống 1, vậy pin giảm 99,17%”.

Hãy đánh giá kết luận, nêu ít nhất **sáu chỉ số/điều kiện** cần đo trước/sau và một nguy cơ hiệu năng khi batch quá lớn.

### Bài 20 — Thiết kế kế hoạch tối ưu và hồi quy

Tạo một bảng **ít nhất 12 ca** có đủ:

1. Recomposition không gọi HTTP.
2. Debounce và retry search đúng.
3. Cache TTL/ETag 304.
4. Room source of truth khi offline.
5. Outbox coalescing chưa gửi.
6. Outbox đã SENDING không bị đổi payload.
7. Unique work/KEEP missed wake-up.
8. Empty outbox không gọi network.
9. Batch partial ACK.
10. 401/409/429 và timeout sau commit.
11. Process death/reconcile.
12. Account switch, metered/unmetered và đo hiệu năng.

Mỗi ca ghi **fixture**, **hành động**, **expected state Room/HTTP/WorkInfo/UI**, **tầng test** và **tài nguyên cần cleanup**. Không lấy “không crash” hoặc “số request ít” làm tiêu chí duy nhất.

## 23. Gợi ý tự đối chiếu

- **Bài 1:** Body Composable có thể chạy lại mà không có event mới, nên side effect trực tiếp phát request thừa. Composable chỉ render và gọi `viewModel.onRefreshClicked()`; ViewModel gọi Repository, Repository dùng freshness/single-flight. Một effect có key account phù hợp để khởi tạo nhưng Repository vẫn phải dedup.

- **Bài 2:** Effect có thể chạy lại khi route được đưa vào composition, Activity recreation hoặc account/key thay đổi; process khôi phục cũng tạo instance mới. Dùng `lastSuccessfulRefresh` theo account, single-flight cho request in-flight, và user-forced refresh bỏ qua TTL nhưng vẫn không tạo duplicate in-flight không cần thiết.

- **Bài 3:** Với input t=0,100,220 và debounce 350, query **“and”** được phát ở **t=570 ms**, nếu collector còn hoạt động và không có input khác. Nếu dừng trên 350 ms sau mỗi ký tự, có thể phát cả “a”, “an”, “and”, tức **ba** requests; đây là hành vi hợp lệ theo debounce policy, không phải bug.

- **Bài 4:** `MutableStateFlow` không emit lại cùng giá trị và `distinctUntilChanged` cũng lọc duplicates. Cần nút Retry phát một **event riêng** như SharedFlow hoặc tăng retry generation; engine phối hợp query hiện tại với event để gọi lại dù text không đổi.

- **Bài 5:** Server có thể đã commit mutation cũ dù client cancel; dữ liệu user có thể bị mất nếu sự kiện mới chưa commit và process chết. Thiết kế Room transaction lưu note + outbox; Worker gửi snapshot có ID bất biến, coalescing **chỉ với các operation chưa claim** khi domain cho phép.

- **Bài 6:** Không xóa Room khi nhận 304; giữ danh sách 150 note và cập nhật freshness hợp lệ. Có **hai HTTP requests** (lượt 200 và lượt conditional 304). Conditional GET giảm chủ yếu **response bytes/payload transfer**, không tự giảm request count; TTL/cache policy mới giảm lần gọi.

- **Bài 7:** Tuổi dữ liệu 50.000 ms nhỏ hơn TTL 120.000 ms nên `shouldRefresh` trả **false** khi không forced. Pull-to-refresh trả **true**. Nếu now lùi dưới last refresh, ví dụ policy xử lý clock skew bằng **true** để tránh coi cache mới mãi; production có thể dùng monotonic clock cho throttle trong một boot.

- **Bài 8:** Ghi response vào Room tạo invalidation, `onEach` lại refresh, thành vòng lặp. Chuyển refresh sang user event/lifecycle-aware freshness/periodic policy độc lập, Room Flow chỉ render. `distinctUntilChanged` giảm downstream duplicates nhưng **không thay được định nghĩa ai có quyền gọi network**.

- **Bài 9:** Sau v8: PENDING op-v8. Sau v9: xóa op-v8 chưa gửi, insert op-v9. Sau v10: xóa op-v9 chưa gửi, insert op-v10. Khi online có thể gửi **snapshot v10** với expectedServerVersion=7 nếu server cho phép bỏ lịch sử v8/v9. Không an toàn khi một operation đã SENDING/WAITING_RETRY hoặc mỗi edit mang side effect/audit riêng cần giữ.

- **Bài 10:** Server có thể đã commit op-v8, nên đổi payload giữ ID tạo collision/idempotency mismatch; không được xóa op-v8. Ghi v9 thành operation mới, giữ version/payload riêng và chỉ gửi khi thứ tự hợp lệ; sau ACK v8, rebase metadata v9 chưa gửi hoặc giải quyết conflict theo backend contract.

- **Bài 11:** KEEP thấy unique work A còn RUNNING nên không tạo work mới, trong khi lượt quét cuối đã qua. Cần **drain/recheck + reconcile sau work/app start** hoặc chiến lược queue phù hợp có bảo đảm. Fake cho phép chèn op-v9 sau last scan và assert vẫn có một đường enqueue/xử lý mới, không nằm PENDING vô thời hạn.

- **Bài 12:** UI nói “Đã lưu trên thiết bị, chờ đồng bộ”. Không polling HTTP mỗi giây; WorkManager constraints chờ mạng. CONNECTED không bảo đảm server khỏe vì DNS, TLS, auth, 429, 503 vẫn có thể lỗi; chỉ ACK hợp lệ mới đổi Room state.

- **Bài 13:** Text 200 byte bị pending quá lâu, UX không đạt. Text có thể chọn CONNECTED; attachment video 500 MB dùng UNMETERED/CHARGING theo lựa chọn và thông báo rõ độ trễ. Không ép một bộ constraints cho mọi loại dữ liệu.

- **Bài 14:** `ceil(60/20)=3` requests theo giả định tất cả lô hợp lệ và các note độc lập. Với batch HTTP 200 nhưng 18 APPLIED, chỉ **18 operations được ACK**; CONFLICT giữ trạng thái cần xử lý và RETRY_LATER chờ retry.

- **Bài 15:** 429 → tôn trọng Retry-After/backoff, có giới hạn và WorkManager schedule phù hợp; không hứa chạy chính xác 60 giây vì OS quota/constraints. Timeout sau commit → giữ operationId và payload, retry với một requestId mới, backend idempotency trả receipt cũ; không tạo side effect mới.

- **Bài 16:** Query due count/rows trước khi mở HTTP session, trả NoWork khi rỗng. Đo **số Worker executions không có việc** và **số HTTP requests/bytes trống** trước/sau; vẫn đo thời gian pending khi có dữ liệu để tránh tối ưu làm chậm công việc thật.

- **Bài 17:** Room đã commit nên note v8/outbox op-v8 còn PENDING sau process death. Khi app có cơ hội chạy tiếp theo, reconciler đọc outbox và yêu cầu work theo account; cũng có thể có periodic insurance có tần suất hợp lý. Biến trong ViewModel mất khi process bị kill và không phải kho trạng thái bền.

- **Bài 18:** Cache key “notes” trộn A/B; Worker dùng current token B để gửi operation A gây sai authorization. Sửa cache/freshness/ETag keys theo account, Worker input accountId của operation, credentials theo account và DAO WHERE accountId. Test A→B với callback A muộn, assert B không thấy dữ liệu A và không có HTTP dùng token B cho A.

- **Bài 19:** Giảm requests `(120-1)/120≈99,17%` **không phải** giảm pin bằng tỷ lệ đó. Cần đo requests, bytes, wakeups/Worker executions, CPU, memory/GC, jank/frame time, p95 local save, p95 online-to-ACK, retries/pending age và battery trên cùng device/OS/network/power profile. Batch quá lớn có thể gây 413/timeout, parse CPU spike hoặc tăng jank.

- **Bài 20:** Lập ít nhất 12 ca độc lập chọn từ ma trận mục 20, mỗi ca có expected evidence và teardown. Unit test dùng fake time/query, Room test chứng minh coalescing và giữ operation đã gửi, WorkManager tests kiểm tra constraints/reconcile, API tests kiểm tra 304/partial ACK/idempotency và device benchmarks kiểm tra pin/độ trễ.

**Cách tự đánh giá:** Câu trả lời tốt không chỉ viết “debounce + WorkManager”, mà còn chứng minh **khi nào công việc cần chạy**, **sự kiện nào có thể bị gộp**, **cách phục hồi sau crash**, **bằng chứng đo được** và **giới hạn tương thích Android**.

## 24. Checklist trước khi tối ưu và phát hành

### Thiết kế và nghiệp vụ

- [ ] Có định nghĩa cụ thể cho các công việc **tức thời, có thể hoãn, định kỳ và không cần thiết**.
- [ ] Không giảm mạng bằng cách bỏ nghĩa vụ đồng bộ đã commit.
- [ ] Có SLO/UX goal cho thời gian local save và online-to-ACK.
- [ ] Coalescing chỉ áp dụng cho thao tác full-state snapshot hợp lệ; không gộp audit/payment/non-idempotent effects.
- [ ] Operation đã gửi giữ nguyên ID và payload khi retry.
- [ ] Có hợp đồng backend cho version, authorization, idempotency và batch partial responses.
- [ ] Không đồng nhất WorkInfo.SUCCEEDED với server ACK.

### Compose, ViewModel và Flow

- [ ] Không gọi HTTP hoặc enqueue work trong body Composable/recomposition.
- [ ] Side effect khởi tạo có lifecycle/key đúng; Repository vẫn dùng freshness policy.
- [ ] Có debounce cho search preview theo số đo UX, không áp vào save bền sai chỗ.
- [ ] Có distinctUntilChanged cho query đã chuẩn hóa và event riêng cho Refresh/Retry.
- [ ] flatMapLatest chỉ hủy read-only search/request lỗi thời phù hợp contract.
- [ ] Màn hình collect StateFlow theo lifecycle, không giữ polling nền không có owner.
- [ ] Hai màn không tự nhân đôi cùng refresh network nếu Repository có single-flight.
- [ ] Room là nguồn sự thật UI, backend refresh ghi local, không tạo vòng onEach → refresh → Room.
- [ ] Cache/Flow/domain state theo account, không trộn A/B khi logout/login.

### Network và dữ liệu

- [ ] GET có freshness/cache policy, không tải lại toàn bộ nếu Room vẫn đủ mới.
- [ ] Đã đánh giá ETag/If-None-Match, 304, delta/cursor, Paging theo server contract.
- [ ] Không xóa Room data khi chỉ nhận 304 mà không có body.
- [ ] Cache validator và representation có account/auth scope đúng.
- [ ] Thumbnail và attachment được tải theo nhu cầu, không tải asset gốc vô ích.
- [ ] API batch có giới hạn items **và bytes**, kết quả theo từng operationId.
- [ ] Có xử lý 401/403/409/412/429/5xx/timeout khác nhau.
- [ ] Retry phân biệt HTTP client attempts với WorkManager attempts.
- [ ] Không log token, ghi chú, attachment hay PII trong metrics/capture chia sẻ.

### Room outbox và WorkManager

- [ ] Note + outbox được commit trong **một Room transaction**.
- [ ] Enqueue được yêu cầu **sau local commit**; có reconcile khi gap xảy ra.
- [ ] Dùng stable operationId và snapshot cho retry/idempotency.
- [ ] SQL query/claim/update đều lọc accountId và state/version khi cần.
- [ ] Không xóa PENDING của account/note khác hoặc SENDING/WAITING_RETRY đã gửi.
- [ ] Có thứ tự per-note, xử lý ACK cũ khi có local edit mới.
- [ ] Có unique work names/tags per account, hiểu trade-off KEEP/REPLACE/APPEND.
- [ ] Có test missed wake-up khi operation mới commit lúc Work RUNNING.
- [ ] Worker đọc due operations trước HTTP và kết thúc nhanh nếu không có việc.
- [ ] Có batch size/throughput cap, không spawn một request/Worker cho từng ký tự.
- [ ] Có retry/backoff theo loại lỗi, không retry auth/conflict vô hạn.
- [ ] Có recovery cho SENDING bị treo sau process death (lease/owner).
- [ ] Chỉ có actionable pending mới đánh thức Worker/reconcile; CONFLICT/AUTH_REQUIRED cần xử lý riêng.
- [ ] Không lưu access token trong WorkData hoặc tag/log công khai.

### Android compatibility và người dùng

- [ ] Constraints CONNECTED/UNMETERED/CHARGING được chọn theo loại payload và ý người dùng.
- [ ] Không chờ charging cho mọi note text nhỏ nếu UX cần sync sớm.
- [ ] Không dùng PeriodicWorkRequest như timer vài giây hoặc hứa chạy đúng phút.
- [ ] Không lạm dụng expedited/quota, foreground service hoặc exact alarm cho sync thường.
- [ ] Đã thử Doze/App Standby/Battery Saver, metered/unmetered và Android API matrix.
- [ ] Notification permission bị từ chối không làm Room mất dữ liệu.
- [ ] Process kill/force-stop/reboot được test với kỳ vọng phù hợp policy Android.
- [ ] UI phân biệt “Đã lưu trên thiết bị”, “Chờ đồng bộ”, “Cần đăng nhập” và “Đã đồng bộ”.
- [ ] User có lựa chọn/hướng dẫn khi attachment lớn chờ Wi-Fi.

### Đo lường và regression

- [ ] Có baseline HTTP requests, bytes và WorkManager executions theo kịch bản rõ.
- [ ] Có độ trễ p50/p95 cho local save và online-to-ACK.
- [ ] Có số pending/tuổi pending trước/sau, không để pending im mãi.
- [ ] Có fake unit tests cho debounce, TTL, event Retry và account scope.
- [ ] Có Room tests cho coalescing, transaction, claim race và ACK version.
- [ ] Có HTTP fake/staging tests cho 304, batch partial ACK, timeout sau server commit.
- [ ] Có WorkManager tests cho constraints, missed-wakeup/reconcile và NoWork.
- [ ] Có device profiling cho pin, jank, memory và tác động của large batch.
- [ ] Các so sánh trước/sau sử dụng cùng thiết bị/OS/network profile, số lần chạy và dữ liệu.
- [ ] Không tuyên bố tỷ lệ pin tiết kiệm dựa trên request count.
- [ ] Mỗi fixture có setup/teardown riêng, không rò work/cache giữa test cases.
- [ ] Tối ưu không làm xấu tính đúng, quyền tài khoản hoặc độ trễ theo yêu cầu.

## 25. Tài liệu tham khảo

Các link tài liệu chính thức dưới đây dùng để kiểm tra API/policy theo **phiên bản Android, AndroidX, Kotlin và công cụ test** hiện hành trong dự án:

- **Android Developers — WorkManager overview:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers — WorkManager persistent work:** https://developer.android.com/develop/background-work/background-tasks/persistent
- **Android Developers — WorkManager scheduling:** https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work
- **Android Developers — WorkManager constraints:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/define-work#work-constraints
- **Android Developers — Manage work and unique work:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work
- **Android Developers — Test WorkManager:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing
- **Android Developers — Doze and App Standby:** https://developer.android.com/training/monitoring-device-state/doze-standby
- **Android Developers — Foreground services:** https://developer.android.com/develop/background-work/services/fgs
- **Android Developers — Kotlin coroutines on Android:** https://developer.android.com/kotlin/coroutines
- **Kotlin — Flow and operators:** https://kotlinlang.org/docs/flow.html
- **Kotlin — Test coroutines:** https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/
- **Android Developers — State and side-effects in Compose:** https://developer.android.com/develop/ui/compose/side-effects
- **Android Developers — Lifecycle-aware collection:** https://developer.android.com/topic/libraries/architecture/coroutines
- **Android Developers — Room:** https://developer.android.com/training/data-storage/room
- **Android Developers — Test Room databases:** https://developer.android.com/training/data-storage/room/testing-db
- **Android Developers — Network Inspector:** https://developer.android.com/studio/debug/network-profiler
- **Android Developers — Database Inspector:** https://developer.android.com/studio/inspect/database
- **Android Developers — Macrobenchmark:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview
- **Android Developers — Performance and battery:** https://developer.android.com/topic/performance/power
- **HTTP Semantics — Conditional requests / caching:** https://httpwg.org/specs/rfc9110.html
- **OkHttp — Interceptors and HTTP cache:** https://square.github.io/okhttp/features/caching/

**Giới hạn triển khai:** Các đoạn code tách thành interface/model/DAO/Worker/Test để minh họa kiến trúc; không phải một dự án Android có thể chạy độc lập ngay khi copy tất cả vào một tệp. Dự án thật cần Android Gradle plugin, Kotlin/Compose BOM, Room compiler/KSP, AndroidX Lifecycle, WorkManager, Hilt WorkerFactory nếu dùng Hilt, HTTP stack, Manifest, schema migrations và cấu hình AndroidX Test. API và chính sách background có thể khác theo phiên bản Android/target SDK, vì vậy phải đối chiếu tài liệu tương ứng trước khi phát hành.

**Giới hạn xác minh:** Bài trình bày phương pháp thiết kế và kiểm thử, **không tuyên bố đã chạy Gradle/emulator/benchmark hoặc đo pin thật** khi soạn tài liệu. Những số request, thời gian debounce, kích thước batch và tỷ lệ giảm trong ví dụ là **giả định có giải thích**; kết quả production chỉ được công bố sau phép đo thực tế và kiểm thử hồi quy.

## 26. Ghi nhớ

**Giảm công việc mạng và nền không cần thiết** bắt đầu bằng việc xác định **ai có quyền tạo công việc và khi nào**: Composable render, ViewModel nhận sự kiện, Repository áp freshness và lưu Room, WorkManager chạy những nghĩa vụ outbox có thể trì hoãn. `debounce`, `distinctUntilChanged`, `flatMapLatest`, cache/ETag và Paging phù hợp cho **đọc/search**; không dùng chúng một cách mù quáng để bỏ các **mutation cần bền**.

Với đồng bộ offline-first, hãy **commit ghi chú và outbox trước**, chỉ coalesce operation chắc chắn **chưa gửi** nếu nghiệp vụ cho phép, giữ operationId/payload bất biến cho retry, batch có giới hạn và ACK theo **từng operation**. WorkManager unique work cùng constraints giúp giảm lịch trùng, nhưng **KEEP không loại bỏ race missed wake-up**; cần drain/reconcile/lease recovery để sau crash hoặc khi Work RUNNING vẫn không bỏ quên pending.

Cuối cùng, **tối ưu phải được chứng minh bằng dữ liệu**: số requests, bytes, Worker executions, độ trễ local-save/online-to-ACK, tuổi pending, pin và jank trên thiết bị đại diện. Nếu request giảm nhưng ghi chú bị mất, server nhận thao tác trùng, tài khoản bị trộn hoặc WorkManager trì hoãn ngoài nhu cầu người dùng, đó **không phải một tối ưu đạt yêu cầu**. Kiến trúc Kotlin/Jetpack Compose + Room + WorkManager đúng ranh giới sẽ vừa tiết kiệm tài nguyên vừa tin cậy, phù hợp để kiểm thử, đo hiệu năng và phát hành ứng dụng Android qua Google Play.
