# Flow, StateFlow và luồng dữ liệu theo thời gian

Ứng dụng di động không chỉ đọc dữ liệu một lần rồi hiển thị mãi. Người dùng mở danh sách phiếu kiểm kê; vài giây sau một phiếu được lưu cục bộ, một ảnh mới được đính kèm, trạng thái đồng bộ chuyển từ **Chờ gửi** sang **Đã gửi**, rồi hệ thống mạng ngắt và kết nối trở lại. Nếu mỗi lần thay đổi đều tự viết callback để tìm View rồi sửa, mã nguồn trở nên khó kiểm soát, nhất là khi người dùng chuyển màn hình hoặc Android tái tạo Activity.

Trong Kotlin, **Flow** thuộc thư viện Kotlin Coroutines biểu diễn một **chuỗi giá trị được phát ra theo thời gian**. **StateFlow** là một luồng nóng đặc biệt giữ **trạng thái hiện tại**, hữu ích để màn hình Android quan sát dữ liệu đã được chuẩn bị. Bài này giải thích cách dữ liệu đi từ nguồn liên tục (Room, DataStore, repository, mạng, cảm biến) tới state holder và UI, cách hủy đúng theo lifecycle, cách xử lý dữ liệu đến muộn và cách kiểm thử. Chủ đề thuộc chương **Đồng thời và bất đồng bộ** của module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc chọn giải pháp đa nền tảng.

**Flow là công cụ truyền và biến đổi giá trị theo thời gian, không phải cơ chế tự động lưu dữ liệu, không bảo đảm giao sự kiện exactly-once và không thay thế vòng đời của OS**. Một luồng có thể đúng cú pháp nhưng sai về quyền sở hữu state, hủy công việc, số collector hoặc hiệu ứng nghiệp vụ.

> **Phạm vi phiên bản:** ví dụ dùng Kotlin Coroutines Flow, AndroidX ViewModel/Lifecycle, Jetpack Compose và Room theo các API phổ biến; dependency và availability có thể thay đổi theo phiên bản. Kiểm tra Kotlin/Coroutines/AndroidX/Room đang dùng, minSdk/targetSdk và yêu cầu opt-in trước khi sao chép mã. Flow bản thân thuộc Kotlin Coroutines, không phải API riêng của Android.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **luồng giá trị theo thời gian** khác một hàm trả về đúng một kết quả.
2. Phân biệt **cold Flow**, **hot flow**, **StateFlow** và **SharedFlow** theo thời điểm chạy, số collector và dữ liệu được giữ.
3. Tạo Flow bằng **flow**, quan sát bằng **collect**, và chọn **map**, **filter**, **combine**, **debounce**, **flatMapLatest** phù hợp.
4. Giải thích **cancellation**, **flowOn**, **buffer**, **conflate** và **collectLatest** theo một dòng thời gian.
5. Dùng **MutableStateFlow/StateFlow**, **stateIn** và **SharingStarted.WhileSubscribed** để biểu diễn state.
6. Dùng **shareIn/SharedFlow** khi cần chia sẻ một upstream nhiều collector; nhận diện rủi ro replay và sự kiện bị mất/lặp.
7. Tạo đường dữ liệu **Room/Repository → Flow → ViewModel → Compose/Views** theo vòng đời.
8. Thiết kế màn hình có trạng thái loading/content/empty/error và dữ liệu offline-first.
9. Kiểm thử diễn biến trạng thái, hủy, số lần subscription và tính đúng thứ tự bằng coroutine test/fake flows.
10. Giới hạn vai trò Flow khi so sánh với cách quan sát dữ liệu bất đồng bộ trên iOS.

## 2. Từ một giá trị tới một chuỗi giá trị

Một hàm suspend trả về một kết quả sau khi hoàn thành:

~~~kotlin
suspend fun loadInspection(id: String): Inspection {
    // Đọc một lần từ repository.
    TODO("Repository implementation")
}
~~~

Nếu cần thấy cập nhật mới mà không nhấn Refresh, UI quan sát dòng thay đổi:

~~~text
Thời gian:      t0       t1         t2         t3
                |        |          |          |
Repository: [] ----> [A] ----> [A,B] ----> [A*,B]
                                         A đổi trạng thái
UI:         Rỗng     1 phiếu    2 phiếu    Badge A đổi
~~~

Một hợp đồng API:

~~~kotlin
fun observeInspections(): Flow<List<Inspection>>
~~~

Flow mô tả khả năng phát các **snapshot danh sách** theo thời gian; chữ ký không tự cho biết dữ liệu đến từ database, server hay RAM. Với danh sách nghiệp vụ, repository có thể phát trạng thái hiện hành thay vì từng event nhỏ như “thêm A”, “xóa B”.

### 2.1. Sơ đồ dữ liệu tới giao diện

~~~mermaid
flowchart LR
    DB["Room: bản ghi đã lưu"] --> R["Repository Flow"]
    API["Worker/API: kết quả đồng bộ"] --> DB
    R --> V["ViewModel: map, combine, stateIn"]
    V --> S["StateFlow UiState"]
    S --> UI["Compose / Android Views"]
    UI -- "User intent" --> VM["ViewModel actions"]
    VM --> R
~~~

**UI phát ý định, repository nắm nguồn sự thật nghiệp vụ**. Không nên biến một recomposition thành lệnh tạo phiếu hoặc coi màu badge là bằng chứng server đã nhận dữ liệu.

### 2.2. Các khái niệm có liên hệ nhưng khác nhau

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Giá trị** | Hiện tại là gì? | 12 phiếu |
| **Suspend function** | Một yêu cầu bất đồng bộ trả về gì? | Tải phiếu theo ID |
| **Flow** | Những giá trị nào phát theo thời gian? | Danh sách sau mỗi thay đổi |
| **StateFlow** | Trạng thái hiện tại và giá trị người mới nhận được? | UiState mới nhất |
| **SharedFlow** | Phát tới nhiều subscriber với replay/buffer nào? | Telemetry hoặc hiệu ứng UI theo policy |
| **Repository** | Ai có thẩm quyền và lưu bền vững? | Room + outbox |
| **Lifecycle** | Khi nào UI nên quan sát? | STARTED/STOPPED của màn hình |

## 3. Cold Flow: flow builder, emit và collect

Flow được tạo bằng **flow { ... }**; block có thể gọi suspend function và phát từng giá trị bằng **emit**. Với cold Flow thông thường, tạo đối tượng Flow **chưa chạy block**; block được thực thi khi collector bắt đầu thu thập.

### 3.1. Ví dụ Kotlin Coroutines

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.runBlocking

fun inspectionCounts(): Flow<Int> = flow {
    emit(0)
    delay(100)
    emit(1)
    delay(100)
    emit(3)
}

fun main() = runBlocking {
    inspectionCounts().collect { count ->
        println("Số phiếu hiện có: $count")
    }
}
~~~

Kết quả mong đợi:

~~~text
Số phiếu hiện có: 0
Số phiếu hiện có: 1
Số phiếu hiện có: 3
~~~

**delay** tạm dừng coroutine theo cách hợp tác thay vì giữ thread bận chờ như Thread.sleep. **collect** là terminal operator; nó kết thúc khi Flow phát hết hoặc bị hủy/lỗi. Một Flow phát liên tục có thể khiến collect chạy suốt vòng đời collector.

### 3.2. Tại sao nói cold?

~~~kotlin
val counts = inspectionCounts()

// Chưa collect: builder chưa chạy.

counts.collect { println("Lần 1: $it") }
counts.collect { println("Lần 2: $it") }
~~~

Hai lần collect trong ví dụ sẽ chạy lại các thao tác emit/delay; mỗi collector có lần thực thi upstream riêng. Nếu upstream gọi API tốn chi phí, nhiều collector có thể tạo nhiều request. Nếu upstream là Room observable query, nhiều collection có thể tạo nhiều subscription/truy vấn theo cơ chế của nguồn. **Cold không có nghĩa mỗi emission lại gọi API; nó nói về quan hệ giữa collection và upstream.**

### 3.3. Flow<List<T>> khác Flow<T>

- **Flow<List<Inspection>>** phát những **snapshot danh sách** ở các thời điểm.
- **Flow<Inspection>** có thể phát từng phiếu riêng lẻ.
- **List<Flow<Inspection>>** là một danh sách các stream.

Chọn kiểu theo hợp đồng đọc: UI danh sách thường thích snapshot, còn cảm biến có thể phát từng mẫu.

### 3.4. Flow không đồng nghĩa chạy ở background

Một sai lầm: “Đã dùng Flow thì tự động chạy trên IO thread”. Flow không tự bảo đảm dispatcher phù hợp; truy vấn chặn main thread vẫn có thể gây giật. Cần chọn API suspend/non-blocking, dispatcher và chuyển context có chủ đích. **flowOn** sẽ được phân tích ở phần sau.

## 4. Collector là một công việc có vòng đời

**collect** là suspend function. Nếu Flow không hoàn thành, code bên dưới collect trong cùng coroutine có thể không chạy cho tới khi collector kết thúc.

~~~kotlin
suspend fun observeForever(flow: Flow<Int>) {
    flow.collect { value ->
        println(value)
    }

    // Chỉ tới đây khi Flow hoàn thành bình thường.
}
~~~

Muốn thu thập song song công việc khác, cần **CoroutineScope** được sở hữu phù hợp và structured concurrency.

### 4.1. Đừng tạo GlobalScope để giữ Flow mãi

~~~kotlin
// Anti-pattern:
// GlobalScope.launch {
//     repository.observeInspections().collect { updateUI(it) }
// }
~~~

Một collector không có owner có thể sống lâu hơn Activity/View, giữ reference UI cũ và tiếp tục truy vấn vô ích. Chọn scope theo ai cần kết quả: **viewModelScope** cho ViewModel, **lifecycleScope/viewLifecycleOwner** cho UI, hoặc scope ứng dụng/service được quản lý khi thực sự cần chia sẻ lâu hơn một màn hình.

### 4.2. Hủy collection là hủy gì?

Khi coroutine collect bị cancel:

1. Suspend points hợp tác sẽ nhận hủy.
2. Builder/operator có thể chạy **finally** để dọn listener.
3. Network callback ngoài coroutine chỉ dừng nếu wrapper hỗ trợ cancellation.
4. Hủy collector UI **không được xóa bản ghi/outbox** hay tự hủy nhiệm vụ nghiệp vụ đã lưu.

~~~kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.isActive
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.flow

fun ticks() = flow {
    var count = 0
    try {
        while (currentCoroutineContext().isActive) {
            emit(count++)
            delay(500)
        }
    } finally {
        println("Đã dọn nguồn tick")
    }
}
~~~

**finally** dọn tài nguyên của collection, không chứng minh một thao tác Save/Upload đã rollback hoặc hoàn tất. Với socket/file/listener phải có close/unregister phù hợp.

## 5. Toán tử biến đổi: map, filter, distinct và debounce

Toán tử trung gian thường **không làm cold Flow chạy ngay**; chúng mô tả chuỗi xử lý, hoạt động khi có terminal collection.

### 5.1. map, filter và onEach

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onEach

data class InspectionSummary(
    val id: String,
    val title: String,
    val pendingSync: Boolean,
)

fun pendingTitles(
    source: Flow<List<InspectionSummary>>,
): Flow<List<String>> =
    source
        .map { items -> items.filter { it.pendingSync } }
        .map { pending -> pending.map { it.title } }
        .onEach { titles ->
            println("Có " + titles.size + " phiếu pending")
        }
~~~

Lưu ý **List.filter** ở đây lọc item *bên trong* snapshot, trong khi toán tử **Flow.filter** có thể loại **cả emission** nếu predicate không thỏa. **onEach** phù hợp ghi nhận/debug có kiểm soát; không đặt thao tác Create/Delete nghiệp vụ trong onEach mà sẽ chạy lặp khi upstream được collect lại.

### 5.2. distinctUntilChanged và equality

~~~kotlin
val titles: Flow<List<String>> =
    source
        .map { items -> items.map { it.title } }
        .distinctUntilChanged()
~~~

Nếu hai snapshot bằng nhau theo equality, distinctUntilChanged bỏ emission sau. Cần đảm bảo model/list có semantics equality phù hợp; không sửa tại chỗ một MutableList rồi mong diff tự phát hiện. Ưu tiên snapshot bất biến.

**StateFlow vốn có equality-based conflation**, nên distinctUntilChanged trực tiếp trên StateFlow thường không hữu ích; API còn có operator fusion liên quan. Trên cold Flow sau khi map, distinct có thể tránh làm lại phần cập nhật UI không cần thiết.

### 5.3. debounce phù hợp search input

~~~kotlin
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged

@OptIn(FlowPreview::class)
val debouncedQuery =
    MutableStateFlow("")
        .debounce(300)
        .distinctUntilChanged()
~~~

Nhập “m” → “má” → “máy”, debounce có thể chỉ để giá trị cuối đi qua sau một khoảng yên lặng. **Debounce không nên dùng cho lệnh tạo phiếu, thanh toán, xóa hay thông báo lỗi cần được nhận đủ**. Nếu search query rỗng, có thể thiết kế policy để reset kết quả ngay thay vì trì hoãn.

### 5.4. first, take và single

~~~kotlin
val firstSnapshot = repository.observeInspections().first()
~~~

**first()** lấy emission đầu và kết thúc collection ấy, không bảo đảm đó là snapshot cuối cùng. **take(n)** giới hạn số emission; **single()** yêu cầu source có đúng một emission. Không dùng first() để giả vờ đang liên tục quan sát thay đổi.

## 6. Ghép nhiều nguồn: combine, zip và flatMapLatest

Một màn hình thường cần kết hợp Room lưu phiếu, DataStore lưu bộ lọc và tín hiệu kết nối. Chọn operator theo **ngữ nghĩa cập nhật**, không theo độ ngắn của code.

### 6.1. combine dùng các giá trị mới nhất

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

data class FilterSettings(
    val pendingOnly: Boolean,
)

fun visibleInspections(
    inspections: Flow<List<InspectionSummary>>,
    filter: Flow<FilterSettings>,
): Flow<List<InspectionSummary>> =
    combine(inspections, filter) { items, settings ->
        if (settings.pendingOnly) {
            items.filter { it.pendingSync }
        } else {
            items
        }
    }
~~~

**combine** bắt đầu phát khi mỗi source đã phát ít nhất một giá trị, sau đó tính lại bằng các giá trị mới nhất khi nguồn thay đổi. Nó phù hợp UI suy từ nhiều trạng thái hiện hành.

~~~text
Inspections: [A] -------- [A,B] -------- [A*,B]
Filter:      all ---- pendingOnly --------------
Combined:    các snapshot tương ứng với nguồn mới nhất
~~~

### 6.2. zip ghép từng cặp

**zip** ghép emission thứ nhất của A với thứ nhất của B, thứ hai với thứ hai... Khi một source phát ít hơn hoặc kết thúc, zip có thể chờ/kết thúc theo quy tắc. Nó không phù hợp cho “danh sách hiện tại + kết nối hiện tại” vì hai nguồn đổi ở tốc độ khác nhau; **combine** thường đúng hơn.

### 6.3. flatMapLatest chuyển inner Flow theo ID mới

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest

@OptIn(ExperimentalCoroutinesApi::class)
fun detailForSelectedId(
    selectedId: Flow<String>,
    repository: InspectionRepository,
): Flow<Inspection?> =
    selectedId.flatMapLatest { id ->
        repository.observeInspection(id)
    }
~~~

Khi người dùng chuyển từ phiếu A sang B, flatMapLatest hủy collection inner Flow trước để chọn luồng mới theo ID B. Nó hữu ích cho **đọc/search/preview** có thể thay thế, nhưng **không được dùng để ngầm hủy thao tác Save/Pay/Upload** chỉ vì người dùng đổi lựa chọn. Upstream callback ngoài coroutine vẫn cần hỗ trợ hủy thực sự.

## 7. Producer nhanh hơn consumer: buffer, conflate và collectLatest

Một nguồn telemetry có thể phát 100 mẫu/giây, trong khi UI chỉ có thể render với tốc độ phù hợp màn hình. Cần đặt câu hỏi: **mỗi mẫu có bắt buộc phải xử lý đủ hay chỉ cần trạng thái mới nhất?**

### 7.1. Flow cơ bản tuần tự

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.flow

val numbers = flow {
    repeat(3) { value ->
        emit(value)
        delay(50)
    }
}

numbers.collect { value ->
    delay(200)
    println("Đã xử lý $value")
}
~~~

Trong trường hợp builder thông thường này, collector chậm có thể khiến upstream phải đợi. Không suy ra mọi nguồn đặc biệt như SharedFlow/StateFlow có cùng buffering.

### 7.2. buffer cho phép pipeline chồng thời gian

~~~kotlin
numbers
    .buffer(capacity = 8)
    .collect { value ->
        delay(200)
        println(value)
    }
~~~

Buffer có giới hạn cho phép upstream chạy trước; đổi lại có thể chứa dữ liệu tồn đọng và tiêu thụ bộ nhớ. **Buffer không phải queue bền vững**. Nếu phải bảo đảm mỗi lệnh nghiệp vụ được ghi, dùng DB/outbox/transaction phù hợp.

### 7.3. conflate ưu tiên snapshot mới

~~~kotlin
numbers
    .conflate()
    .collect { value ->
        renderLatestSnapshot(value)
    }
~~~

**conflate** có thể bỏ các giá trị trung gian khi consumer chậm. Phù hợp nhiều trường hợp UI chỉ cần snapshot mới nhất; không phù hợp dòng sự kiện mà **mỗi phần tử phải được xử lý**, như đơn hàng hoặc thanh toán.

### 7.4. collectLatest hủy xử lý cũ

~~~kotlin
itemsFlow.collectLatest { items ->
    renderPreview(items)
}
~~~

Khi emission mới đến, block xử lý giá trị cũ bị hủy rồi chạy cho giá trị mới. Nó thích hợp xử lý search preview hoặc cập nhật hiển thị có thể bỏ dở, không thích hợp một giao dịch lưu dữ liệu đã cam kết. Khi dùng, phải biết suspend function bên trong có hợp tác cancellation hay không.

### 7.5. Bảng quyết định

| Công cụ | Cơ chế | Khi phù hợp | Rủi ro |
|---|---|---|---|
| Mặc định | Dễ suy luận tuần tự | Stream nhỏ, xử lý nhanh | Consumer chậm |
| **buffer** | Cho producer chạy trước trong giới hạn | Tác vụ phát nhanh có backlog ngắn | RAM/tồn đọng |
| **conflate** | Bỏ emission trung gian | State snapshot, slider | Không nhận đủ mẫu |
| **collectLatest** | Hủy xử lý giá trị trước | Search preview, refresh có thể bỏ | Side effect bị ngắt |
| **debounce** | Chờ khoảng yên lặng | Gõ tìm kiếm | Bỏ event cần xử lý |
| **StateFlow** | Giá trị mới nhất, equality conflation | Trạng thái màn hình | Không đếm đủ mọi event |

**Quy tắc:** nếu bỏ emission t1 nhưng đã nhận t2, người dùng và dữ liệu nghiệp vụ có còn đúng không? Nếu không, đừng chọn toán tử cố ý bỏ giá trị.

## 8. Cold Flow, StateFlow và SharedFlow: ba hợp đồng khác nhau

**Cold/hot** mô tả cách hoạt động của nguồn phát so với subscriber. **StateFlow/SharedFlow** là các kiểu cụ thể trong Kotlin Coroutines với semantics riêng.

### 8.1. Cold Flow

~~~text
Flow = flow { callAPI(); emit(result) }

Collector A ----> chạy upstream A ----> value A
Collector B ----> chạy upstream B ----> value B
~~~

Một cold Flow thường chạy lại builder hoặc pipeline upstream cho mỗi collector. Điều này có lợi khi mỗi collector cần một truy vấn độc lập, nhưng có thể gây request/truy vấn lặp nếu nhiều nơi cùng thu thập nguồn tốn kém.

### 8.2. Hot shared source

~~~text
                   Shared producer
                  /       |        \
           Collector A  Collector B  Collector C
~~~

Một hot flow **có thể tiếp tục tồn tại độc lập với từng collector** trong phạm vi scope/owner của nó. Không có nghĩa nó sẽ chạy mãi mãi: với **stateIn/shareIn** và chính sách WhileSubscribed, upstream được bật/dừng theo số subscriber; nhưng chính đối tượng StateFlow/SharedFlow vẫn có identity và trạng thái khác với mỗi lần collection cold riêng.

### 8.3. Bảng so sánh

| Thuộc tính | Cold Flow từ builder thông thường | StateFlow | SharedFlow |
|---|---|---|---|
| Cách bắt đầu upstream | Thường khi collect | Giá trị state do owner cập nhật, hoặc do stateIn sharing | Producer phát qua MutableSharedFlow hoặc shareIn |
| Luôn có giá trị hiện tại? | Không | **Có**, thuộc tính value | Không bắt buộc |
| Người mới subscribe | Chạy pipeline của mình | Nhận **giá trị hiện tại** | Nhận tối đa replay cache đã cấu hình |
| Phát lặp giá trị bằng nhau | Theo upstream/toán tử | Có **equality-based conflation** | Theo cấu hình; không tự đồng nhất với StateFlow |
| Completion | Cold Flow có thể hoàn thành | StateFlow không hoàn thành bình thường | SharedFlow không hoàn thành bình thường |
| Nguồn phù hợp | Query/transform/stream đọc | UI state hiện tại, trạng thái kết nối hiện hành | Fan-out telemetry, sự kiện có policy replay |
| Rủi ro chính | Nhiều collect làm upstream chạy lặp | Event bị diễn giải sai thành state và replay | Mất event khi không có collector hoặc replay effect |
| Vòng đời | Collector và upstream | Scope sở hữu/update/share | Scope producer/share và subscribers |

**Không dùng StateFlow để biểu diễn “mỗi lần có sự kiện phải được đếm đủ”**: nếu hai giá trị bằng nhau xuất hiện liên tiếp, hoặc collector chậm hơn writer, các trạng thái trung gian có thể không được thấy. Nó biểu diễn **mới nhất**, không phải một event log.

### 8.4. Một định nghĩa đúng về “hot”

Một đối tượng **MutableStateFlow** đã tồn tại dù chưa có subscriber, có thể được owner cập nhật ngay lập tức. Còn một **Flow.stateIn(scope, started, initialValue)** tạo StateFlow mà việc chạy upstream phụ thuộc **SharingStarted**. Hai trường hợp đều được gọi là state/hot flow nhưng bạn phải đọc **sharing policy** để biết upstream đang chạy hay chưa.

## 9. StateFlow: giữ state hiện tại có chủ sở hữu

StateFlow có thể đọc giá trị ngay bằng **value** và collector mới quan sát giá trị hiện tại. **MutableStateFlow** cho phép thay đổi, còn **StateFlow** cung cấp API chỉ đọc cho consumer.

### 9.1. Mẫu ViewModel đơn giản

~~~kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class InspectionFilterUiState(
    val searchText: String = "",
    val pendingOnly: Boolean = false,
    val selectedId: String? = null,
)

class InspectionFilterViewModel : ViewModel() {
    private val mutableUiState =
        MutableStateFlow(InspectionFilterUiState())

    val uiState: StateFlow<InspectionFilterUiState> =
        mutableUiState.asStateFlow()

    fun onSearchChanged(text: String) {
        mutableUiState.update { old ->
            old.copy(searchText = text)
        }
    }

    fun onPendingOnlyChanged(enabled: Boolean) {
        mutableUiState.update { old ->
            old.copy(pendingOnly = enabled)
        }
    }

    fun onInspectionSelected(id: String?) {
        mutableUiState.update { old ->
            old.copy(selectedId = id)
        }
    }
}
~~~

Điểm đáng học:

- **ViewModel là chủ sở hữu** MutableStateFlow, UI chỉ nhận StateFlow để đọc.
- **update** thực hiện cập nhật dựa trên giá trị hiện tại theo cơ chế nguyên tử; phù hợp khi nhiều thao tác có thể cập nhật state. Lambda update có thể được đánh giá lại khi tranh chấp, nên **không đặt side effect** như gọi API hoặc tăng bộ đếm ở bên ngoài vào trong lambda.
- **copy** tạo một object state mới thay vì thay đổi thuộc tính của một List mutable cũ.
- **selectedId** là state UI của mục được chọn, không phải event “push trang chi tiết” được tự thực thi mỗi lần collect.

### 9.2. StateFlow thực sự phát khi nào?

~~~kotlin
val counter = MutableStateFlow(0)

counter.value = 0  // Không tạo khác biệt theo equality.
counter.value = 1
counter.value = 2
~~~

Collector mới nhận giá trị mới nhất, ví dụ **2**. Collector đang chạy có thể không nhận đủ **0 → 1 → 2** nếu cập nhật quá nhanh; StateFlow **conflates** dựa trên equality và tiến độ collector. Nếu bạn cần đếm **mọi thao tác Save** hoặc log đầy đủ thứ tự event, StateFlow không phải queue.

### 9.3. State bất biến giúp tránh race khó thấy

Một anti-pattern:

~~~kotlin
data class BadState(
    val items: MutableList<String> = mutableListOf(),
)

// Không nên:
val state = MutableStateFlow(BadState())
state.value.items.add("A")
~~~

Bạn đã thay đổi một đối tượng lồng bên trong mà không gán state mới; equality/notification có thể không hoạt động như mong đợi. Sửa bằng cách tạo snapshot mới:

~~~kotlin
data class GoodState(
    val items: List<String> = emptyList(),
)

val state = MutableStateFlow(GoodState())

state.update { old ->
    old.copy(items = old.items + "A")
}
~~~

**List** trong kiểu Kotlin là read-only interface, không tự bảo đảm deep immutability nếu tham chiếu underlying mutable bị chia sẻ. Khi cần an toàn cao, tránh chia sẻ mutable reference hoặc dùng persistent immutable collections theo thư viện phù hợp.

### 9.4. StateFlow và snapshot UI

~~~kotlin
sealed interface InspectionsUiState {
    data object Loading : InspectionsUiState

    data class Content(
        val items: List<InspectionSummary>,
        val offline: Boolean,
    ) : InspectionsUiState

    data class Failure(
        val message: String,
    ) : InspectionsUiState
}
~~~

Ví dụ dùng **data object** cần phiên bản Kotlin hỗ trợ; với toolchain cũ, thay bằng object thông thường. Màn hình nên phân biệt **Loading**, **Content(emptyList)** và **Failure**, vì “không có phiếu” không đồng nghĩa “không đọc được phiếu”.

## 10. stateIn: chuyển cold upstream thành StateFlow chia sẻ

Một ViewModel thường có cold Flow từ Room và DataStore nhưng UI muốn một **StateFlow UiState** có giá trị khởi tạo, được chia sẻ và có thời gian sống theo ViewModel.

### 10.1. Ví dụ xây UI state từ repository

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn

class InspectionListViewModel(
    private val repository: InspectionRepository,
    private val settings: FilterSettingsRepository,
) : ViewModel() {
    val uiState: StateFlow<InspectionsUiState> =
        combine(
            repository.observeSummaries(),
            settings.observePendingOnly(),
        ) { items, pendingOnly ->
            val visible = if (pendingOnly) {
                items.filter { it.pendingSync }
            } else {
                items
            }

            val next: InspectionsUiState =
                InspectionsUiState.Content(
                    items = visible,
                    offline = false,
                )
            next
        }
            .catch { error ->
                emit(
                    InspectionsUiState.Failure(
                        message = "Không tải được dữ liệu",
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(
                    stopTimeoutMillis = 5_000,
                ),
                initialValue = InspectionsUiState.Loading,
            )
}
~~~

**Điều kiện để snippet được nối vào dự án:** định nghĩa InspectionRepository.observeSummaries() trả **Flow<List<InspectionSummary>>**, FilterSettingsRepository.observePendingOnly() trả **Flow<Boolean>**, và các types UI ở mục 9; dùng dependencies của AndroidX ViewModel/Coroutines phù hợp. Giá trị **offline=false** chỉ là placeholder cho mô hình; sản phẩm thật cần source trạng thái mạng/offline riêng, không hardcode false rồi coi đó là triển khai hoàn chỉnh. Catch cần xử lý cancellation như giải thích ở mục sau; không biến mọi lỗi thành lỗi UI rồi mất stack trace trong logging nội bộ.

### 10.2. Diễn giải ba tham số quan trọng

- **scope = viewModelScope**: sharing job được sở hữu bởi ViewModel; khi ViewModel bị clear, job bị hủy.
- **started = WhileSubscribed(stopTimeoutMillis = 5_000)**: upstream sẽ bắt đầu khi có subscribers; khi subscriber cuối rời đi, nó có thể chờ khoảng 5 giây trước khi dừng. Đây là ví dụ tham số UX/performance, không phải quy định hệ điều hành.
- **initialValue = Loading**: UI có giá trị để render ngay cả trước emission đầu từ Room/DataStore.

**stateIn không tự lưu state qua process death.** Nếu tiến trình chết, ViewModel, StateFlow và in-memory cache không còn; dữ liệu nghiệp vụ lấy lại từ Room/file/backend, route/selection khôi phục theo cơ chế thích hợp.

### 10.3. SharingStarted có những lựa chọn nào?

| Chế độ | Khi upstream thường chạy | Cân nhắc |
|---|---|---|
| **Eagerly** | Bắt đầu ngay khi sharing coroutine được khởi động | Hữu ích nếu dữ liệu cần cập nhật dù chưa có UI; tốn tài nguyên hơn |
| **Lazily** | Bắt đầu khi có subscriber đầu tiên; không chủ động dừng do hết subscriber | Có thể giữ công việc upstream sau khi UI rời đi |
| **WhileSubscribed** | Khi có subscriber, dừng sau timeout cấu hình nếu không còn | Phù hợp nhiều UI screens; phải hiểu restart và cache |

Một số overload có **replayExpirationMillis** để điều chỉnh thời gian giữ replay/state sau khi upstream dừng; mặc định thường giữ replay lâu dài theo policy, nên không mặc định rằng ngừng subscribe sẽ reset state về Loading. Kiểm phiên bản API và lựa chọn retention phù hợp khi **đổi tài khoản** để tránh UI tạm hiển thị dữ liệu của người trước.

### 10.4. Nhiều collector nhưng một upstream

~~~text
Room Flow (cold)
     |
     v
stateIn(viewModelScope, WhileSubscribed)
     |
     +--> Compose screen collector
     +--> Dialog/toolbar collector
     +--> Một phần View khác
~~~

Các subscriber StateFlow nhận state chia sẻ mà **không tự tạo từng Room collection độc lập từ đường stateIn này**. Điều đó không có nghĩa mọi ViewModel trong app cùng share một upstream: nếu tạo ba ViewModel, mỗi ViewModel gọi stateIn riêng, có thể tồn tại ba sharing jobs.

### 10.5. Giá trị đang cache và độ mới của dữ liệu

Nếu UI rời màn hình, upstream dừng theo WhileSubscribed và repository thay đổi, StateFlow có thể còn giữ snapshot trước đó. Khi UI quay lại và subscription bắt đầu, source hoạt động lại rồi cập nhật snapshot. Đây là hành vi bình thường, nhưng với **thông tin nhạy cảm theo tài khoản**, đừng hiển thị cache của người dùng cũ trong khi auth đang đổi. Thiết kế có thể dùng account-scoped ViewModel, reset state hoặc kết hợp auth state để chặn render ngoài quyền.

## 11. SharedFlow: phát tới nhiều consumer với replay/buffer rõ ràng

**SharedFlow** là hot flow tổng quát. **MutableSharedFlow** cho phép producer phát qua **emit** (suspend) hoặc **tryEmit** (không suspend). Số giá trị được replay/buffer do cấu hình và trạng thái subscriber quyết định.

### 11.1. Ví dụ fan-out dữ liệu quan sát

~~~kotlin
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow

class UploadTelemetry {
    private val mutableEvents =
        MutableSharedFlow<Int>(
            replay = 1,
            extraBufferCapacity = 16,
        )

    val progress: SharedFlow<Int> = mutableEvents.asSharedFlow()

    suspend fun report(percent: Int) {
        mutableEvents.emit(percent.coerceIn(0, 100))
    }
}
~~~

Đây chỉ là ví dụ fan-out để học **SharedFlow**, không tự bảo đảm mỗi bước tiến độ được nhận đúng một lần. Nếu màn hình chỉ cần **phần trăm tiến độ mới nhất**, StateFlow có thể thích hợp và đơn giản hơn. Với SharedFlow replay=1, subscriber mới nhận bản ghi replay cuối (nếu có), nhưng SharedFlow không cung cấp một thuộc tính value tương đương StateFlow.

### 11.2. replay=0 có nghĩa gì khi không có subscriber?

~~~kotlin
val events = MutableSharedFlow<String>(
    replay = 0,
    extraBufferCapacity = 10,
)
~~~

Không nên suy rằng extraBufferCapacity=10 sẽ “giữ 10 event cho UI đang STOPPED”. **Khi không có subscriber, SharedFlow chỉ giữ tối đa replay cache; extra buffer không đóng vai trò hàng đợi cho subscriber tương lai**. Với replay=0, event được phát lúc không ai thu thập có thể mất. Điều này đặc biệt quan trọng với navigation, thanh toán, kết quả Save và một thông báo bắt buộc phải được user đọc.

### 11.3. replay=1 cũng có rủi ro

Nếu SharedFlow phát **OpenDetails(A)** với replay=1, một collector mới được tạo sau rotation có thể nhận lại event và gọi navigate(A) lần nữa, tạo hai entry trong back stack. Nếu dùng một stream event, cần giao thức **event ID + owner + acknowledgement + router idempotent**; hoặc biểu diễn route/pending intent như state.

### 11.4. emit và tryEmit

- **emit(value)** là suspend function; nó có thể tạm dừng tùy buffering và subscriber.
- **tryEmit(value)** trả về Boolean cho biết giá trị được chấp nhận theo policy hiện tại; điều này **không chứng minh một subscriber đã xử lý event**. Ví dụ với không subscriber, tryEmit có thể trả true nhưng giá trị không tới được ai khi replay=0.
- Các cấu hình BufferOverflow như SUSPEND, DROP_OLDEST, DROP_LATEST làm rõ việc backpressure/overflow được xử lý thế nào khi có subscriber.

Đừng lấy kết quả true của tryEmit làm bằng chứng server đã lưu bản ghi hoặc UI đã điều hướng thành công.

### 11.5. Khi nào dùng SharedFlow cho effect UI?

Các effect như snackbar, mở picker hoặc navigation không có một giải pháp duy nhất. Chọn theo hợp đồng:

- **Mất event khi không có UI có chấp nhận được không?** Ví dụ rung/animation không quan trọng có thể mất.
- **Subscriber mới có nên nhận event cũ?** Nếu có, phải tránh thực thi lặp.
- **Ai là consumer duy nhất?** Một SharedFlow mặc định phát tới tất cả active subscribers, không tự chọn một screen.
- **Sau process death cần phục hồi không?** SharedFlow trong RAM không đủ.
- **Cùng event có thể bị source gửi lại không?** Phải có eventID/ack nếu tác dụng không được lặp.

Với thông báo thành công không quan trọng, effect stream không replay có thể hợp lý. Với deep link cần mở sau login, một **pending navigation intent** gắn identity và lifecycle rõ ràng thường đáng tin cậy hơn.

## 12. shareIn: chia sẻ một cold upstream thành SharedFlow

Khi nhiều consumer cần cùng một stream upstream đắt tiền, **shareIn** có thể giảm subscription lặp:

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.shareIn

fun sharedReadings(
    sensorReadings: Flow<Int>,
    scope: CoroutineScope,
): SharedFlow<Int> =
    sensorReadings.shareIn(
        scope = scope,
        started = SharingStarted.WhileSubscribed(
            stopTimeoutMillis = 2_000,
        ),
        replay = 0,
    )
~~~

Khi hai màn hình dùng cùng **đối tượng SharedFlow đã được tạo từ một shareIn**, chúng chia sẻ một upstream collection trong thời gian sharing job đang hoạt động theo policy. Nếu mỗi màn hình tự gọi shareIn một lần, lại có hai sharing jobs.

### 12.1. shareIn khác stateIn

- **shareIn** trả SharedFlow, có replay tùy chọn; không yêu cầu initial value và không có thuộc tính value.
- **stateIn** trả StateFlow, yêu cầu initial value trong overload phổ biến và có giá trị hiện tại/equality semantics.
- **replay=1 của shareIn không biến SharedFlow thành StateFlow**: không tự có value, equality conflation và API state riêng.

### 12.2. Scope của shareIn quyết định tuổi thọ

Nếu sensor pipeline chỉ phục vụ một màn hình, sharing scope nên gắn với screen/feature owner. Nếu pipeline thật sự là service toàn ứng dụng, cần scope có cơ chế tạo/hủy rõ và xử lý permission/network/lifecycle. Không dùng GlobalScope chỉ vì muốn cache luôn nóng.

### 12.3. Tránh tạo lại shareIn trong mỗi lần lấy Flow

~~~kotlin
// Thiết kế không tối ưu:
fun observeShared(): SharedFlow<Int> =
    expensiveUpstream.shareIn(newScope(), SharingStarted.Eagerly, replay = 1)
~~~

Mỗi lần gọi có thể tạo sharing job và scope mới. Thay bằng property được tạo một lần theo owner hoặc dependency injection với vòng đời xác định; tránh rò rỉ tài nguyên khi nhiều consumers đến/đi.

## 13. Repository offline-first: Room phát dữ liệu đã commit

Một ứng dụng kiểm kê cần hiển thị phiếu đã lưu ngay cả khi mất mạng. **Room** thường phù hợp lưu dữ liệu có cấu trúc; DAO có thể trả **Flow<List<Entity>>** để quan sát query khi database bị invalidation.

### 13.1. Định nghĩa Entity và DAO

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "inspections")
data class InspectionEntity(
    @PrimaryKey val id: String,
    val title: String,
    val pendingSync: Boolean,
    val updatedAt: Long,
)

@Dao
interface InspectionDao {
    @Query(
        "SELECT * FROM inspections ORDER BY updatedAt DESC"
    )
    fun observeAll(): Flow<List<InspectionEntity>>

    @Query(
        "SELECT * FROM inspections WHERE id = :id LIMIT 1"
    )
    fun observeById(id: String): Flow<InspectionEntity?>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(item: InspectionEntity)
}
~~~

Đây là sơ đồ dữ liệu tối giản. Để chạy, dự án phải cấu hình Room database, compiler/plugin phù hợp, DI và migration. **OnConflictStrategy.REPLACE** chỉ là một lựa chọn demo; với dữ liệu phức tạp và foreign keys, cần chiến lược upsert/transaction đúng để tránh mất quan hệ và dữ liệu khác. **updatedAt** cần quy định múi giờ/nguồn thời gian và không dùng làm ID.

### 13.2. Repository map entity thành model UI-friendly

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class RoomInspectionRepository(
    private val dao: InspectionDao,
) {
    fun observeSummaries(): Flow<List<InspectionSummary>> =
        dao.observeAll().map { entities ->
            entities.map { entity ->
                InspectionSummary(
                    id = entity.id,
                    title = entity.title,
                    pendingSync = entity.pendingSync,
                )
            }
        }
}
~~~

Mỗi emission từ DAO được map sang model read-only. Nếu background worker cập nhật **pendingSync** của A trong Room, DAO có thể phát snapshot mới, ViewModel nhận và UI đổi badge. **Room invalidation không phải cam kết mỗi transaction sinh đúng một emission tới mọi collector**; dữ liệu cuối cùng nên đúng, còn các trạng thái trung gian có thể bị conflated/deduped tùy pipeline.

### 13.3. Dòng thời gian khi lưu ngoại tuyến

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Android UI
    participant VM as ViewModel
    participant R as Repository
    participant DB as Room
    participant W as Sync Worker
    participant API as Server
    U->>UI: Nhấn "Lưu trên thiết bị"
    UI->>VM: saveDraft(input)
    VM->>R: Giao dịch lưu phiếu + outbox
    R->>DB: Commit
    DB-->>R: Thành công
    DB-->>VM: Flow phát snapshot mới khi quan sát
    VM-->>UI: UiState "Chờ đồng bộ"
    W->>R: Lấy công việc pending theo policy
    W->>API: Gửi operationId
    API-->>W: Server xác nhận
    W->>DB: Commit trạng thái synced
    DB-->>VM: Flow phát snapshot đã synced
    VM-->>UI: Cập nhật badge "Đã đồng bộ"
~~~

Một lần Save thành công **phải được xác nhận bởi transaction repository** trước khi UI báo đã lưu; việc DAO phát snapshot là kênh làm mới dữ liệu chứ không phải bảo đảm lệnh Create chỉ chạy một lần. Công việc sync cần **operation ID/idempotency** và có thể retry theo chính sách OS. **Hủy collector của màn hình không xóa outbox**.

### 13.4. “Luồng dữ liệu theo thời gian” không đồng nghĩa “mọi thay đổi được push từ server”

Trong offline-first, Room có thể là **nguồn sự thật cục bộ**, còn server/worker cập nhật Room. Nếu một kết nối realtime bị mất hoặc app rời foreground, UI vẫn đọc snapshot cục bộ. Muốn dữ liệu từ server đồng bộ kịp thời, cần cơ chế sync/poll/push phù hợp và xử lý conflict; Flow chỉ giúp những phần dữ liệu đã nhận được truyền đến UI.

## 14. DataStore: cài đặt hiện hành cùng với dữ liệu Room

Ví dụ người dùng chọn “Chỉ hiển thị phiếu chờ đồng bộ”. Cài đặt nhỏ, không nhạy cảm có thể được lưu trong **DataStore**, phát qua DataStore.data Flow; Room lưu phiếu; ViewModel combine hai nguồn.

### 14.1. DataStore Preferences đọc và ghi

~~~kotlin
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class FilterSettingsRepository(
    private val dataStore: DataStore<Preferences>,
) {
    private val pendingOnlyKey =
        booleanPreferencesKey("pending_only")

    fun observePendingOnly(): Flow<Boolean> =
        dataStore.data.map { prefs ->
            prefs[pendingOnlyKey] ?: false
        }

    suspend fun setPendingOnly(enabled: Boolean) {
        dataStore.edit { prefs ->
            prefs[pendingOnlyKey] = enabled
        }
    }
}
~~~

Mã giả định instance DataStore được tạo/quản lý một cách an toàn trong application/DI. Không tự tạo nhiều DataStore instance cho cùng file trong cùng process rồi mong mọi thao tác đều hợp lệ; tham khảo cách khởi tạo được thư viện khuyến nghị. **DataStore không phải kho cho toàn bộ danh sách phiếu hay ảnh lớn**.

### 14.2. Kết hợp dữ liệu cục bộ và cài đặt

~~~text
Room:        [A pending, B synced]
DataStore:   pendingOnly = false
UI:          A, B

DataStore:   pendingOnly = true
UI:          A

Worker:      A thành synced trong Room
Room:        [A synced, B synced]
UI:          danh sách rỗng theo bộ lọc
~~~

Màn hình trống ở bước cuối là **đúng theo bộ lọc**, không có nghĩa repository bị xóa phiếu hoặc tải dữ liệu lỗi. UI cần hiển thị ngữ cảnh “Không có phiếu đang chờ”, không phải “Chưa có phiếu nào” nếu còn nhiều phiếu synced.

### 14.3. Xử lý lỗi DataStore đúng loại

DataStore.data có thể phát lỗi I/O; một pattern xử lý có chọn lọc:

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map

fun observePendingOnlySafely(): Flow<Boolean> =
    dataStore.data
        .catch { error ->
            if (error is IOException) {
                emit(emptyPreferences())
            } else {
                throw error
            }
        }
        .map { prefs ->
            prefs[pendingOnlyKey] ?: false
        }
~~~

Đoạn mã đặt **bên trong lớp có dataStore và pendingOnlyKey**; cần import **androidx.datastore.preferences.core.emptyPreferences**. Việc trả default khi I/O lỗi chỉ phù hợp nếu product policy cho phép và lỗi được ghi nhận; với cài đặt quyền/bảo mật không nên âm thầm coi lỗi đọc thành “được phép”. Phải phân biệt lỗi I/O, lỗi corruption và lỗi nghiệp vụ, không bắt tất cả Throwable để trôi qua.

## 15. Android UI quan sát StateFlow theo lifecycle

Khi người dùng chuyển màn hình, mở notification shade hoặc Activity/Fragment đi vào background, UI không nhất thiết cần tiếp tục render từng snapshot. **Lifecycle-aware collection** giúp gắn collector vào thời gian UI đang được phép hiển thị/cập nhật.

### 15.1. Jetpack Compose: collectAsStateWithLifecycle

~~~kotlin
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun InspectionListRoute(
    viewModel: InspectionListViewModel,
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = uiState) {
        InspectionsUiState.Loading -> {
            CircularProgressIndicator()
        }

        is InspectionsUiState.Content -> {
            Text("Số phiếu hiển thị: " + current.items.size)
        }

        is InspectionsUiState.Failure -> {
            Text(current.message)
        }
    }
}
~~~

**collectAsStateWithLifecycle** thuộc AndroidX Lifecycle Compose và cần dependency phù hợp. Nó biến emission thành Compose state và quản lý collection theo lifecycle của owner trong composition (theo cấu hình API), giúp tránh thu thập dữ liệu UI khi lifecycle không ở trạng thái active cần thiết. Nó **không tự tạo persistent storage** hoặc ngăn một hành động nghiệp vụ bị phát nhiều lần.

Không viết trực tiếp:

~~~kotlin
@Composable
fun BadScreen(viewModel: InspectionListViewModel) {
    // Anti-pattern:
    // viewModel.uiState.collect { updateUI(it) }
    // Không gọi suspend collect trực tiếp trong render body.
}
~~~

Composable body có thể được đánh giá lại; một collector cần được quản lý bởi lifecycle hoặc effect có identity, không được tạo mới vô điều kiện ở mỗi lần render.

### 15.2. Compose side effect và navigation event

Một **StateFlow UiState** có thể được quan sát bằng collectAsStateWithLifecycle. Tuy nhiên, một trường như **navigateToDetails = A** trong UiState không nên tự làm Composable gọi NavController.navigate mỗi lần được render, vì StateFlow gửi lại state hiện tại khi collector khởi động lại.

Thiết kế đúng hơn:

- View render **state**.
- Người dùng phát **Open(A)** qua callback hoặc ViewModel action.
- **Navigation owner** quyết định route và chống duplicate theo ID/route/ack.
- Một request cần tồn tại qua background/auth thì có **pending intent state** rõ ràng; đừng trông vào một SharedFlow replay=0 giữ event không có subscriber.
- **LaunchedEffect(requestID)** có thể thực hiện một hiệu ứng theo identity trong composition, nhưng router vẫn phải idempotent nếu effect bị nhận lại hoặc lifecycle làm restart.

### 15.3. Android Views: Fragment và repeatOnLifecycle

~~~kotlin
import android.os.Bundle
import android.view.View
import android.widget.TextView
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch

class InspectionFragment : Fragment(R.layout.fragment_inspection) {
    private val viewModel: InspectionListViewModel by viewModels()

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)

        val statusText = view.findViewById<TextView>(R.id.statusText)

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                viewModel.uiState.collect { state ->
                    statusText.text = when (state) {
                        InspectionsUiState.Loading ->
                            "Đang tải"

                        is InspectionsUiState.Content ->
                            "Có " + state.items.size + " phiếu"

                        is InspectionsUiState.Failure ->
                            state.message
                    }
                }
            }
        }
    }
}
~~~

Đoạn mã cần imports **androidx.fragment.app.viewModels**, **android.widget.TextView**, layout **fragment_inspection** có statusText và dependencies phù hợp. String nên lấy từ resources trong sản phẩm thực. **viewLifecycleOwner** quan trọng: View của Fragment có lifecycle ngắn hơn Fragment instance. Nếu giữ một collector cập nhật View sau onDestroyView, app có thể crash hoặc giữ reference rò rỉ.

**repeatOnLifecycle(STARTED)** chạy block khi lifecycle đạt ít nhất STARTED và hủy/restart block khi trạng thái thay đổi. Một Flow từ Room hoặc stateIn có thể được collect lại. Điều đó tốt cho state hiện tại, nhưng các **one-off effects** phải có delivery policy riêng.

### 15.4. Không tạo collector trùng vì gọi onStart nhiều lần

Một anti-pattern khác là khởi chạy lifecycleScope.launch mới trong mỗi **onStart** mà không quản lý job, khiến số collector tích lũy. Tốt hơn là đăng ký một lần ở **onViewCreated** (Fragment) hoặc **onCreate** theo owner đúng và để repeatOnLifecycle làm start/stop block. Nếu cần nhiều collectors trong cùng block, hãy launch từng child coroutine thay vì gọi liên tiếp hai collect vô hạn khiến collect thứ hai không bao giờ chạy.

~~~kotlin
viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
    launch {
        viewModel.uiState.collect { state ->
            renderState(state)
        }
    }
    launch {
        viewModel.permissionState.collect { state ->
            renderPermission(state)
        }
    }
}
~~~

Đây là khung logic trong một coroutine scope thuộc Fragment; **renderState/renderPermission** là hàm UI của app. Hai launch là child tasks được hủy khi lifecycle rời STARTED. Nếu gọi collect thứ nhất rồi collect thứ hai tuần tự mà source đầu không kết thúc, phần sau sẽ không chạy.

### 15.5. Khác nhau giữa hủy UI collector và dừng upstream

Nếu ViewModel dùng **stateIn(viewModelScope, WhileSubscribed(...))**, khi UI không còn subscriber, upstream có thể dừng sau timeout và khởi chạy lại khi UI xuất hiện. Nhưng **MutableStateFlow** chứa state do ViewModel cập nhật vẫn có thể được cập nhật dù không ai collect.

Khi một **background worker** ghi kết quả vào Room trong lúc UI không active, dữ liệu đã commit vẫn còn. Khi UI quay lại, nó đọc snapshot mới. **Không dùng sự tồn tại của UI collector làm điều kiện chạy upload nghiệp vụ**.

## 16. Dispatcher, flowOn, lỗi và retry

Flow không tự quyết định mọi phép tính ở thread nào. Các toán tử có thể nằm trên main, IO hoặc Default tùy context và cách chuyển.

### 16.1. flowOn ảnh hưởng upstream, không kéo UI xuống background

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.map

fun expensiveTitles(
    summaries: Flow<List<InspectionSummary>>,
): Flow<List<String>> =
    summaries
        .map { items ->
            items.map { item -> item.title.uppercase() }
        }
        .flowOn(Dispatchers.Default)
~~~

**flowOn(Dispatchers.Default)** chuyển context của những thao tác upstream theo phạm vi mà operator tác động; collection downstream vẫn ở coroutine context của collector. Đây là ví dụ cho CPU transform; nếu upstream là Room DAO hoặc Retrofit suspend API, thư viện đã có cách xử lý thread riêng, không tự động bọc mọi nơi bằng Dispatchers.IO.

### 16.2. Không emit từ context tùy tiện trong flow builder

~~~kotlin
// Anti-pattern: vi phạm context preservation của flow builder.
// flow {
//     withContext(Dispatchers.IO) {
//         emit(value)
//     }
// }
~~~

Nếu cần chạy công việc upstream ở dispatcher khác, dùng **flowOn** hoặc gọi công việc suspend trong context thích hợp rồi **emit ở context của flow builder**. Với API chặn thread không hỗ trợ suspend, dùng dispatcher phù hợp và kiểm tra không làm block main. Với API callback nhiều thread, **callbackFlow** thích hợp hơn flow builder đơn giản.

### 16.3. catch xử lý upstream errors

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map

sealed interface ResultState {
    data class Value(val count: Int) : ResultState
    data class Error(val message: String) : ResultState
}

fun observeCount(
    source: Flow<List<InspectionSummary>>,
): Flow<ResultState> =
    source
        .map { items ->
            val result: ResultState = ResultState.Value(items.size)
            result
        }
        .catch { error ->
            if (error is CancellationException) throw error
            emit(ResultState.Error("Không đọc được dữ liệu"))
        }
~~~

**catch** bắt lỗi từ những toán tử **upstream** của nó, không bắt exception trong lambda của **collect** nằm sau catch. Cancellation phải được truyền đúng; không dùng **catch(Throwable) rồi nuốt CancellationException**. Nếu cần hiển thị thông điệp, tránh đưa stack trace và dữ liệu nhạy cảm ra cho người dùng; vẫn log an toàn theo yêu cầu vận hành.

### 16.4. retryWhen có điều kiện và backoff

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.retryWhen

val retried = networkFlow.retryWhen { cause, attempt ->
    if (cause is IOException && attempt < 2L) {
        delay((attempt + 1) * 1_000L)
        true
    } else {
        false
    }
}
~~~

Đoạn này giả định **networkFlow** là một Flow do app cung cấp. Với attempt bắt đầu từ 0, ví dụ thử lại tối đa hai lần sau các lỗi IO thích hợp. Không retry vô hạn lỗi xác thực 401, lỗi validation hoặc permission denied. Lưu ý retryWhen **thu thập lại upstream**; nếu upstream chứa side effect **không idempotent**, retry có thể tạo bản ghi trùng hoặc tính tiền hai lần. Request tạo bản ghi cần operation ID/idempotency key từ repository/server.

### 16.5. Một lỗi không nhất thiết kết thúc mọi UI state

Nếu Flow từ remote request thất bại, có thể chọn giữ dữ liệu cục bộ cũ và gắn thông báo “Đang ngoại tuyến” thay vì thay mọi thứ bằng trang Error rỗng. Cách này cần **mô hình state** như:

~~~text
UiState {
  data: danh sách snapshot cục bộ
  isRefreshing: true/false
  syncHealth: online/offline/needsAttention
  message: thông tin lỗi phù hợp
}
~~~

Đừng đưa một exception transient vào pipeline theo cách khiến toàn bộ Room observation dừng vĩnh viễn và không có khả năng refresh. Tách lỗi network và lỗi đọc database/parse quan trọng; xác định đường retry rõ ràng.

## 17. callbackFlow: chuyển API callback thành Flow an toàn

Android SDK đôi khi cung cấp callback/listener thay vì suspend function. **callbackFlow** là builder thiết kế cho trường hợp nhiều callback có thể phát từ bên ngoài coroutine, đồng thời có **awaitClose** để unregister khi collection bị cancel.

### 17.1. Ví dụ nguồn đọc cảm biến giả định

~~~kotlin
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.distinctUntilChanged

fun interface ReadingListener {
    fun onReading(value: Int)
}

interface ReadingSource {
    fun subscribe(listener: ReadingListener)
    fun unsubscribe(listener: ReadingListener)
}

fun readings(source: ReadingSource): Flow<Int> =
    callbackFlow {
        val listener = ReadingListener { value ->
            trySend(value)
        }

        source.subscribe(listener)

        awaitClose {
            source.unsubscribe(listener)
        }
    }.distinctUntilChanged()
~~~

Đây là một contract mô phỏng API callback, không gọi sensor phần cứng thật. Nó minh họa ba phần:

1. **subscribe** khi collection bắt đầu.
2. **trySend** phát từ callback có thể ở thread khác, có kết quả cho biết việc gửi được chấp nhận hay không.
3. **awaitClose** dọn listener khi collection đóng/cancel.

Nếu callback kết thúc hoặc có lỗi, app cần đường **close/cancel** và chiến lược buffer/overflow phù hợp. Nếu source yêu cầu unregister trên một thread nhất định, phải đáp ứng điều kiện đó. Chọn buffer đủ theo tốc độ, không giữ tất cả sample cảm biến nếu UI chỉ cần giá trị mới.

### 17.2. Vì sao flow { } đơn giản không phù hợp cho callback nhiều thread?

Builder flow thông thường bảo toàn coroutine context và không cho tùy ý emit từ callback ở thread khác. **callbackFlow** có channel được thiết kế cho giao tiếp callback với coroutine, hỗ trợ việc gửi từ các callback theo hợp đồng an toàn. Đừng tạo một coroutine scope không được quản lý trong mỗi callback chỉ để gọi emit.

### 17.3. Android connectivity không phải cam kết Internet thực

Nếu dùng **ConnectivityManager.NetworkCallback** chuyển thành Flow, việc thiết bị có network default hoặc capability báo available **không chứng minh server cụ thể đang truy cập được**. Một captive portal hoặc server outage vẫn có thể tồn tại. UI có thể dùng tín hiệu network để gợi ý “Có thể offline” nhưng **trạng thái Synced** phải dựa vào kết quả repository/server thật.

### 17.4. Đăng ký và hủy listener là một phần của test

Nếu màn hình subscribe 10 lần rồi rời đi, cần kiểm số listener đã được unregister, không chỉ xem UI có đúng text hay không. Với multiple collectors trên cold callbackFlow, mỗi collector có thể đăng ký một listener mới; nếu việc đăng ký tốn kém, dùng shareIn với scope/chính sách rõ và test điều kiện stop.

## 18. State, effect và giao dịch nghiệp vụ: không nhầm đường dữ liệu

Một cách tách quan trọng trong ứng dụng mobile:

~~~text
User taps Save
     |
     v
ViewModel.action(input)
     |
     v
Repository.commit(input + operationID)
     |
     +----> Kết quả save thành công/thất bại cho action caller
     |
     +----> Room/Flow phát snapshot nghiệp vụ mới
                 |
                 v
           ViewModel.StateFlow.UiState
                 |
                 v
           UI render trạng thái hiện tại
~~~

### 18.1. StateFlow không phải event queue

Nếu một luồng “ShowSnackbar(Saved)” được gán vào StateFlow và không reset, collector mới có thể hiển thị lại snackbar sau rotation. Nếu reset quá sớm, UI STOPPED có thể không đọc được. Tương tự “NavigateToDetails(A)” phát từ SharedFlow(replay=0) có thể mất khi không có collector.

Chọn cách dựa vào **ngữ nghĩa yêu cầu**:

| Thông tin | Cách thường hợp lý |
|---|---|
| Danh sách phiếu hiện tại | Room Flow → StateFlow UiState |
| Bộ lọc hiện hành | StateFlow hoặc DataStore Flow |
| Trạng thái upload mới nhất | StateFlow theo ID/operation |
| Mẫu telemetry được nhiều nơi quan sát | SharedFlow/shareIn nếu thật sự cần |
| Snackbar không quan trọng khi UI vắng | Effect stream với delivery policy rõ |
| Deep link cần chờ login | Pending navigation state + route ID + ack |
| Lệnh Create/Delete/Sync bắt buộc tin cậy | Repository transaction/outbox/idempotency |
| Gửi push khi app background | Cơ chế push/notification và lifecycle của OS, không chỉ Flow trong RAM |

### 18.2. “Một lần nhận” không phải “một lần thực hiện”

Một event có thể bị phát lại khi lifecycle đổi hoặc nhiều collector cùng subscribe. Hãy đảm bảo logic **action** chạy theo ý định người dùng, không chạy từ **onEach của state snapshot** mỗi khi Room phát update.

Ví dụ sai:

~~~kotlin
// Sai: Mỗi emission Room có thể gây lệnh upload lặp.
// dao.observeAll().onEach { items ->
//     for (item in items) upload(item)
// }.launchIn(uiScope)
~~~

Đúng hơn: repository lưu outbox theo operation ID; background worker/foreground use case xử lý pending theo chính sách, có retry và idempotency; Room Flow chỉ cung cấp **trạng thái đã ghi** tới UI. Để ngăn hai lần Save, dùng state processing/unique constraint/operation key, không trông chờ StateFlow bỏ giá trị trùng.

### 18.3. Không log dữ liệu nhạy cảm của Flow

**onEach { println(it) }** có thể vô tình ghi tên, vị trí, thông tin người dùng, token và nội dung phiếu. Trong sản phẩm, chỉ log ID đã ẩn danh, event type, số lượng item, timestamp và error category khi cần. Kiểm rằng crash report/telemetry không tự thu thập nội dung cá nhân từ data class.toString().

### 18.4. Đổi tài khoản và cache StateFlow

Khi user logout/đăng nhập tài khoản mới, một StateFlow có thể vẫn giữ snapshot cuối của user cũ cho đến khi upstream mới phát. Cần **cô lập theo session** và có trạng thái Loading/Unauthorized hoặc làm trống state **trước khi UI render thông tin không còn quyền**. Repository/query phải lọc account đúng; cache replay không phải quyền truy cập.

## 19. Kiểm thử Flow bằng thời gian ảo và fake repository

Stream theo thời gian khó kiểm bằng cách thêm **Thread.sleep** rồi hy vọng kết quả xuất hiện. Kotlin Coroutines cung cấp thư viện **kotlinx-coroutines-test** với **runTest** và **TestCoroutineScheduler** để điều khiển thời gian coroutine; thư viện **Turbine** là một lựa chọn bên thứ ba phổ biến để kiểm emission theo thứ tự.

### 19.1. Test cold Flow hữu hạn

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.runTest

class InspectionFlowTest {
    @Test
    fun emitsSnapshotsInOrder() = runTest {
        val source = flow {
            emit(emptyList<String>())
            delay(1_000)
            emit(listOf("A"))
            delay(1_000)
            emit(listOf("A", "B"))
        }

        val actual = source.toList()

        assertEquals(
            listOf(
                emptyList(),
                listOf("A"),
                listOf("A", "B"),
            ),
            actual,
        )
    }
}
~~~

Với **delay** thuộc coroutine test scheduler, runTest có thể điều khiển thời gian ảo mà không cần chờ hai giây thực. Ví dụ dùng cold Flow **hữu hạn**. Đừng gọi **toList()** trên StateFlow hoặc một hot flow không bao giờ hoàn thành mà không giới hạn/cancel: test có thể treo hoặc hết timeout.

### 19.2. Test StateFlow với Turbine

~~~kotlin
import app.cash.turbine.test
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest

class FilterStateTest {
    @Test
    fun publishesLatestSelection() = runTest {
        val selected = MutableStateFlow<String?>(null)

        selected.test {
            assertEquals(null, awaitItem())

            selected.value = "A"
            assertEquals("A", awaitItem())

            selected.value = "B"
            assertEquals("B", awaitItem())

            cancelAndIgnoreRemainingEvents()
        }
    }
}
~~~

Turbine phải được khai báo trong test dependencies, không thuộc Kotlin Coroutines chuẩn. Test chờ **từng emission sau khi collector đã hoạt động**; nếu writer cập nhật rất nhanh nhiều lần không nhường lịch, StateFlow có quyền conflation và test không nên giả định mọi giá trị trung gian đều được quan sát. Khi cần xác minh **đúng một lần Save**, kiểm action/repository calls riêng chứ không đếm UiState emissions.

### 19.3. Test hủy và cleanup

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertTrue
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest

class CancellationTest {
    @Test
    fun cancelsProducerWhenCollectorStops() = runTest {
        var released = false

        val source = flow {
            try {
                emit(1)
                awaitCancellation()
            } finally {
                released = true
            }
        }

        val job = launch {
            source.collect()
        }

        runCurrent()
        job.cancelAndJoin()

        assertTrue(released)
    }
}
~~~

Test này xác nhận finally của **cold flow builder** được chạy khi collector hủy. Nó không chứng minh mọi thư viện bên ngoài đã đóng socket đúng; đối với callbackFlow cần fake source kiểm **unsubscribe đã gọi đúng số lần**.

### 19.4. Test stateIn với WhileSubscribed

Một kịch bản cần kiểm:

~~~text
1. Tạo fake upstream có biến subscriptionCount.
2. Tạo stateIn(testScope, WhileSubscribed(5_000), Loading).
3. Chưa subscribe: kiểm upstream có chưa bắt đầu theo policy.
4. Subscribe collector: upstream bắt đầu, Content được phát.
5. Hủy collector cuối: chưa dừng ngay nếu còn timeout.
6. Tiến thời gian ảo vượt 5_000 ms: upstream dừng.
7. Subscriber mới: upstream chạy lại và cập nhật snapshot.
8. Nếu Room đã đổi trong lúc không subscriber, Content mới phải xuất hiện.
~~~

Để chạy test thật, dùng TestScope/backgroundScope và các hàm scheduler như **runCurrent/advanceTimeBy** phù hợp phiên bản coroutines-test. Phải thu dọn các jobs hot không kết thúc; nếu không, runTest có thể chờ vô hạn. Đừng viết assert “upstream chạy đúng một lần vĩnh viễn” khi sharing policy cho phép stop/restart.

### 19.5. Fake repository giúp kiểm thứ tự dữ liệu

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow

class FakeInspectionSource {
    private val rows =
        MutableStateFlow<List<InspectionSummary>>(emptyList())

    fun observe(): Flow<List<InspectionSummary>> = rows

    fun publish(items: List<InspectionSummary>) {
        rows.value = items.toList()
    }
}
~~~

Có thể gọi **publish([A])**, **publish([A,B])**, **publish([A synced,B])** và kiểm ViewModel biến đổi thành UiState hợp lý. **toList()** tạo snapshot list mới, nhưng nếu từng item là mutable object đang chia sẻ vẫn cần copy item hoặc dùng model bất biến để tránh dữ liệu thay đổi ngoài ý muốn.

### 19.6. Ma trận kiểm thử phải bao quát hành vi thực

| ID | Tình huống | Kết quả cần kiểm |
|---|---|---|
| F01 | Cold Flow có hai collector | Mỗi collector có upstream riêng khi chưa share |
| F02 | stateIn có hai collector | Cùng chia sẻ một upstream job theo policy |
| F03 | StateFlow gán cùng giá trị | Không yêu cầu emission mới cho equality bằng nhau |
| F04 | Emission rất nhanh | Collector có thể bỏ trạng thái trung gian |
| F05 | combine với hai source | Phát khi cả hai có giá trị; dùng giá trị mới nhất |
| F06 | zip với source chậm | Ghép theo cặp, không thay combine |
| F07 | Search A rồi B rất nhanh | flatMapLatest bỏ kết quả đọc A không còn cần |
| F08 | buffer giới hạn | Không tăng backlog vô hạn |
| F09 | collectLatest xử lý cũ bị hủy | Preview mới nhất xuất hiện, không gây side effect sai |
| F10 | Collector bị cancel | callbackFlow unsubscribe, không còn cập nhật View cũ |
| F11 | UI STOPPED rồi STARTED | State mới nhất hiển thị, không có collector trùng |
| F12 | WhileSubscribed timeout | Upstream start/stop/restart đúng chính sách |
| F13 | SharedFlow replay=0, UI vắng | Không giả định event được giữ cho subscriber mới |
| F14 | SharedFlow replay=1, recreate | Không điều hướng trùng do event phát lại |
| F15 | Room cập nhật khi UI ở nền | Quay lại hiển thị snapshot mới từ DB |
| F16 | Offline, Save thành công | UI báo đã lưu cục bộ/pending, không báo synced |
| F17 | Worker đồng bộ hoàn tất | Room đổi status, UI badge phản ánh server ack |
| F18 | Database I/O failure | Có lỗi đọc rõ, không biến nhầm thành empty |
| F19 | Login tài khoản mới | Không lộ StateFlow cache từ tài khoản cũ |
| F20 | Nguồn callback phát sau cancel | Không đẩy vào UI đã hủy; cleanup đúng |
| F21 | Retry network gặp 401 | Không retry vô hạn hoặc che lỗi quyền |
| F22 | Process death | UI dựng lại từ Room, không trông vào StateFlow RAM |

### 19.7. Ghi bằng chứng kiểm thử

~~~text
Test ID      : FLOW-LIFECYCLE-03
Build        : phiên bản thử nghiệm cụ thể
OS/device    : Android và phiên bản OS cụ thể
Source       : Fake Room repository + Fake settings
Sequence     : UI STARTED -> STOPPED -> repository publish A ->
               UI STARTED -> observe latest snapshot
Expected     : A xuất hiện đúng một lần trong state hiện hành;
               không có hai collectors UI cùng cập nhật;
               không có thao tác nghiệp vụ Save lặp
Observed     : [Điền khi chạy]
Evidence     : trace subscription/UiState đã ẩn dữ liệu nhạy cảm
~~~

Không ghi “PASS” dựa trên việc đọc code. Một phép đo đúng có **điều kiện tái hiện, giá trị mong đợi, giá trị quan sát và phiên bản chạy thực**.

## 20. Liên hệ với iOS và kiến trúc đa nền tảng

**Flow/StateFlow là công nghệ Kotlin Coroutines**, thường hiện diện trong ứng dụng Android và dự án Kotlin Multiplatform. iOS không sử dụng Kotlin Flow như API Swift thuần theo mặc định; các cơ chế tương đương ở mức tư duy gồm **AsyncSequence/AsyncStream**, **Combine Publisher**, **ObservableObject/@Published** và Observation/SwiftUI state tùy deployment target.

### 20.1. Swift AsyncSequence: xử lý dòng giá trị

~~~swift
import Foundation

func makeCounts() -> AsyncStream<Int> {
    AsyncStream { continuation in
        continuation.yield(0)
        continuation.yield(1)
        continuation.yield(3)
        continuation.finish()
    }
}

func observeCounts() async {
    for await count in makeCounts() {
        print("Số phiếu: \(count)")
    }
}
~~~

Ví dụ tạo một AsyncStream hữu hạn có các giá trị được phát ngay trong builder; nó minh họa **for await** để đọc tuần tự. Không kết luận AsyncStream có cùng cold/hot/replay/equality semantics với StateFlow: những điều đó phụ thuộc cách producer được tạo, scope, buffering và bridge.

Với stream dài hạn/callback, cần quản lý Task cancellation và termination handler khi thích hợp. Khi cập nhật UI iOS, state holder cần tuân thủ MainActor/Swift concurrency isolation; không đưa trực tiếp phép tính nặng vào MainActor chỉ vì View cần nhận kết quả.

### 20.2. SwiftUI: UI quan sát trạng thái hiện hành

~~~swift
import SwiftUI
import Combine

@MainActor
final class InspectionScreenModel: ObservableObject {
    @Published var count = 0
    @Published var isOffline = false
}

struct InspectionSummaryScreen: View {
    @StateObject private var model = InspectionScreenModel()

    var body: some View {
        VStack {
            Text("Số phiếu: \(model.count)")
            Text(
                model.isOffline
                    ? "Đang ngoại tuyến"
                    : "Có thể đồng bộ"
            )
        }
    }
}
~~~

Mẫu này minh họa model quan sát được, **không chứa repository hoặc việc sync thật**. Hệ thống Observation mới hơn có thể dùng **@Observable** và state wrappers tương ứng trên OS hỗ trợ. Khi so sánh, trọng tâm là **source of truth, lifecycle và current UI state**, không chỉ so cú pháp @Published với MutableStateFlow.

### 20.3. Nếu dùng Kotlin Multiplatform

Một Kotlin Multiplatform shared module có thể cung cấp **Flow** cho data/domain layer, nhưng Swift consumption cần một bridge/wrapper/framework hỗ trợ rõ ràng về:

- Chuyển giá trị và lỗi từ Kotlin sang Swift.
- Coroutine cancellation khi view/Task của iOS kết thúc.
- Replay/current state semantics, đặc biệt khi muốn UI nhận giá trị hiện tại.
- Thread/actor isolation trước khi cập nhật SwiftUI.
- Vòng đời shared owner và cách dispose subscriptions.
- Khả năng khôi phục data từ persistence khi process chết.

Không nên giả định “cùng một Flow được share qua Android/iOS” nghĩa là hai OS có UI lifecycle, thread safety và hành vi navigation giống nhau. Tầng dữ liệu có thể dùng chung nhưng **platform adapters** vẫn phải tôn trọng đặc tính native.

## 21. Các lỗi thiết kế thường gặp

**1. Nhầm suspend với Flow.** Suspend function thường trả một kết quả; Flow phát nhiều giá trị theo thời gian.

**2. Cho rằng cold Flow chạy khi được tạo.** Builder thường chỉ chạy khi collect, nhiều collectors có thể chạy lại upstream.

**3. Cho rằng mọi Flow mặc định chạy trên IO.** Phải kiểm dispatcher/API và đặt flowOn/withContext đúng chỗ.

**4. Dùng MutableStateFlow làm event log.** StateFlow có equality conflation và chỉ giữ giá trị mới nhất, không đếm đủ mọi event.

**5. Đặt lệnh tạo phiếu trong onEach của Room Flow.** Mỗi subscription/emission có thể tạo side effect nghiệp vụ lặp.

**6. Dùng SharedFlow replay=0 để “đảm bảo giữ event cho UI background”.** Không có subscriber thì replay=0 không giữ event cho collector tương lai.

**7. Bật replay=1 cho navigation rồi không ack.** Collector mới có thể mở màn hình trùng.

**8. Đặt extraBufferCapacity rồi coi là persistent queue.** Buffer trong RAM không thay outbox/database.

**9. Tạo shareIn/stateIn mới ở mỗi màn hình.** Mỗi lần có thể sinh sharing job riêng, không còn tác dụng chia sẻ upstream.

**10. Tạo GlobalScope cho collector UI.** Không có owner rõ, dễ rò rỉ View hoặc truy vấn khi màn hình đã đóng.

**11. Collect trực tiếp trong Composable render.** Compose có thể recomposition, side effect phải có lifecycle/effect hợp lệ.

**12. Collect trong Fragment.lifecycleScope rồi cập nhật view binding cũ.** Fragment View có lifecycle riêng; dùng viewLifecycleOwner phù hợp.

**13. Coi WhileSubscribed là hủy repository/sync.** Nó quản lý upstream collection, không xóa giao dịch đã commit hoặc outbox.

**14. Sửa MutableList trong StateFlow mà không tạo state mới.** Equality/notification có thể không phát như mong đợi.

**15. Thêm debounce/conflate cho lệnh phải xử lý đủ.** Có thể bỏ Save/Delete hoặc trạng thái quan trọng.

**16. Dùng flatMapLatest để hủy side effect nghiệp vụ.** Phù hợp đọc/search, không tự phù hợp lệnh tạo/chi trả.

**17. Bắt mọi Throwable và nuốt CancellationException.** Có thể làm hủy coroutine không còn hiệu quả, dẫn đến job rò rỉ.

**18. Đặt catch sau collect và mong bắt lỗi phía UI.** catch xử lý upstream của nó; exception ở collector phải xử lý tại phạm vi tương ứng.

**19. Dùng retryWhen vô hạn với lỗi 401 hoặc side effect không idempotent.** Gây tốn mạng hoặc thao tác trùng.

**20. Hiểu tryEmit(true) là subscriber đã xử lý.** Nó chỉ phản ánh trạng thái nhận vào SharedFlow theo policy, không phải ack của consumer.

**21. Gọi toList trên hot StateFlow vô hạn trong test.** Không kết thúc; cần take/cancel/Turbine và scope test có dọn.

**22. Tin network available nghĩa là server đã nhận dữ liệu.** Connectivity không thay server confirmation.

**23. Giữ StateFlow cache tài khoản cũ khi đổi session.** Có thể lộ dữ liệu không còn quyền trong thời gian chuyển tài khoản.

**24. Cho rằng Flow tự động tồn tại qua process death.** Flow trong RAM biến mất; repository/database mới là nguồn phục hồi.

## 22. Bài tập thực hành: luồng phiếu ngoại tuyến theo thời gian

### 22.1. Bối cảnh và dữ kiện

Xây màn hình **FieldNotes** cho kỹ thuật viên hiện trường bằng Kotlin + AndroidX/Room/Compose. Màn hình hiển thị danh sách phiếu, bộ lọc **Chỉ phiếu chờ đồng bộ**, số lượng pending và trạng thái online/offline. Khi worker đồng bộ thành công, badge phải đổi mà không yêu cầu người dùng nhấn Refresh.

**Dữ kiện giả định của bài tập:**

| ID | Tiêu đề | Trạng thái ban đầu | Đã lưu cục bộ |
|---|---|---|---|
| **A** | Kiểm tra bơm nước | pending | Có |
| **B** | Thay bộ lọc | synced | Có |
| **C** | Kiểm tra tủ điện | pending | Có |
| **D** | Ghi nhận áp suất | needsAttention | Có |

Giả định các bản ghi có **ID ổn định**, không chứa dữ liệu bí mật trong log. Repository cục bộ là source of truth cho nội dung và trạng thái sync. Khi người dùng bấm Lưu một phiếu mới E, database và outbox được commit trong transaction; worker gửi operationID tới server theo quy tắc retry/idempotency. Đây là tình huống học tập, không phải kết quả benchmark thiết bị thật.

### 22.2. Diễn biến yêu cầu

~~~text
T0: Room phát [A pending, B synced, C pending, D needsAttention].
    Bộ lọc DataStore là pendingOnly=false.
    UI hiện 4 phiếu.

T1: User bật pendingOnly=true.
    UI hiện A, C. Repository vẫn có 4 phiếu.

T2: Worker sync A thành công; Room cập nhật A=synced.
    UI sau filter còn C, không hiện A.

T3: User tắt bộ lọc (pendingOnly=false), rồi chọn chi tiết C và ngay sau đó B.
    Chi tiết phải hiển thị B; kết quả đọc C về chậm không ghi đè B.

T4: UI chuyển STOPPED, worker sync C thành công.
    Dữ liệu Room đổi dù không có UI collector.

T5: UI STARTED trở lại.
    UI phản ánh C=synced theo bộ lọc và repository mới.

T6: Người dùng nhấn Lưu E khi offline.
    UI báo đã lưu cục bộ/pending sau commit, không báo server synced.

T7: Process bị hệ thống kết thúc rồi khởi động lại.
    Room vẫn có E; StateFlow/collector được tạo lại từ nguồn bền vững.
~~~

### 22.3. Bài làm cần thực hiện

1. Giải thích **Flow<List<Inspection>>** khác **List<Flow<Inspection>>**.
2. Tạo DAO Room trả **Flow<List<InspectionEntity>>** và repository map sang model có ID ổn định.
3. Tạo DataStore Flow cho pendingOnly, ghép với Room bằng **combine**.
4. Trong ViewModel, dùng **stateIn(viewModelScope, WhileSubscribed, Loading)** và exposed StateFlow.
5. Viết Compose screen dùng **collectAsStateWithLifecycle**; tách UI state Loading, Content(empty), Content(nonempty), Error.
6. Dùng **flatMapLatest** cho màn hình chi tiết thay đổi ID từ C sang B; giải thích vì sao không dùng nó để thực thi Save.
7. Giải thích màn hình STOPPED/STARTED ảnh hưởng subscriber/upstream như thế nào.
8. Viết đường Save E với repository transaction và outbox; tách trạng thái đã lưu cục bộ khỏi server confirmation.
9. Nếu có một luồng effect hiển thị Snackbar, xác định cách tránh replay hoặc mất thông điệp quan trọng.
10. Viết ít nhất **10 test cases** từ ma trận mục 19, bao gồm equality conflation, multiple collectors, offline, cancellation, retry, restore và đổi tài khoản.
11. Đề xuất cách đo số lần Room upstream subscription và hiệu năng filter trên danh sách dài.
12. Đối chiếu một giải pháp dùng Swift AsyncSequence/Observation trên iOS ở mức kiến trúc, nêu ít nhất hai điểm cần xử lý riêng.

### 22.4. Đáp án gợi ý tự đối chiếu

**Luồng dữ liệu chuẩn:**

~~~mermaid
flowchart TD
    DB["Room inspection snapshot"] --> Repo["Repository.observeSummaries"]
    Pref["DataStore pendingOnly"] --> Combine["combine"]
    Repo --> Combine
    Combine --> VM["ViewModel stateIn"]
    VM --> UI["Compose collectAsStateWithLifecycle"]
    UI -- "Save/Filter/Select" --> Actions["ViewModel actions"]
    Actions --> DB
    Actions --> Pref
    DB --> Out["Outbox + Worker"]
    Out --> API["Server confirmation"]
    API --> DB
~~~

Sơ đồ rút gọn; trong ứng dụng thật, DB và outbox transaction thuộc repository, API không trực tiếp gọi database, và worker nhận kết quả rồi cập nhật qua repository. Điều quan trọng là **UI không cần giữ collector active để outbox chạy**.

**Phân tích T0–T7:**

- **T0:** phát snapshot 4 item; ViewModel hiển thị 4 vì pendingOnly=false.
- **T1:** filter thay đổi; combine phát snapshot nhìn thấy A/C, không xóa B/D.
- **T2:** Room cập nhật A sau server ack; filter còn C.
- **T3:** Sau khi tắt bộ lọc, flatMapLatest đổi nguồn quan sát chi tiết từ C sang B, tránh hiển thị kết quả C không còn phù hợp nếu cancellation hợp tác.
- **T4:** UI collector có thể bị dừng theo lifecycle; Room/outbox không phụ thuộc.
- **T5:** collector khởi động lại, stateIn/upstream đọc giá trị mới, UI cập nhật.
- **T6:** transaction lưu E thành công mới báo SavedLocally/Pending; chưa có server ack.
- **T7:** không dựa vào StateFlow cũ; dữ liệu lấy lại từ Room.

**Vì sao không dùng SharedFlow replay=0 để lưu yêu cầu sync?** Vì yêu cầu sync có thể mất khi process chết hoặc không có subscriber. Lưu operation trong outbox có transaction và giao thức retry/idempotency; Flow chỉ đưa state hiện hành đến màn hình.

**Các test tối thiểu:** cold vs shared subscription, StateFlow gán giá trị bằng nhau, combine filter, flatMapLatest C→B, STARTED/STOPPED, SharedFlow replay, callbackFlow unregister, Room update khi UI nghỉ, offline Save và process recreation. Nên thêm login account switch và lỗi I/O.

### 22.5. Câu hỏi suy luận nâng cao

**Câu 1.** Nếu dùng StateFlow lưu số lượng pending = 2 rồi background worker thay trạng thái A và C gần như cùng lúc, UI có nhất thiết quan sát từng bước pending 2 → 1 → 0 không?

**Trả lời:** Không. StateFlow có thể conflation và Room/Flow pipeline có thể bỏ emission trung gian; UI phải đúng với **snapshot cuối**, không dùng số lần emission để tính số thao tác đã sync. Muốn nhật ký mọi thao tác, dùng kho sự kiện/operation records riêng.

**Câu 2.** Nếu có hai Composable trên cùng màn hình đều collect ViewModel.uiState, liệu Room có bị collect hai lần?

**Trả lời:** Nếu cả hai thật sự thu thập **cùng một instance StateFlow đã stateIn**, upstream sharing job của StateFlow đó được dùng chung theo policy. Nếu mỗi Composable tạo riêng một pipeline cold/stateIn, có thể phát sinh hai upstream subscriptions.

**Câu 3.** Khi người dùng rời màn hình, nên hủy coroutine upload E không?

**Trả lời:** Nếu upload là một nghiệp vụ đã được xếp outbox và cần hoàn tất bền vững, không được hủy chỉ vì View bị hủy; một worker/service/use case có owner và policy phù hợp điều phối nó. Chỉ hủy công việc **hiển thị** hoặc preview không còn cần thiết.

**Câu 4.** Tại sao kết quả SharedFlow.tryEmit(true) chưa đủ để hiển thị “Đã gửi”?

**Trả lời:** tryEmit chỉ cho biết việc đưa giá trị vào cơ chế SharedFlow được chấp nhận theo policy, không chứng minh consumer xử lý, database commit hoặc server ack. Trạng thái “Đã gửi” phải dựa vào nguồn dữ liệu đã xác nhận.

## 23. Checklist trước khi sử dụng Flow/StateFlow trong sản phẩm

### 23.1. Hợp đồng stream

- [ ] Biết source là cold hay hot và upstream chạy khi nào.
- [ ] Flow phát các snapshot hay event từng phần tử; kiểu dữ liệu đúng ngữ nghĩa.
- [ ] Có nguồn sự thật cho dữ liệu nghiệp vụ, không coi stream trong RAM là persistence.
- [ ] Biết StateFlow luôn có value và equality-based conflation.
- [ ] Không kỳ vọng StateFlow giữ mọi event hoặc SharedFlow tự bảo đảm exactly-once.
- [ ] SharedFlow replay/buffer/overflow được chọn theo delivery policy đã ghi rõ.

### 23.2. Operators và concurrency

- [ ] map/filter/combine/zip/flatMapLatest được chọn đúng hợp đồng.
- [ ] Debounce/conflate/collectLatest không bỏ thao tác nghiệp vụ bắt buộc.
- [ ] flowOn được đặt đúng để xử lý upstream, không chặn main thread.
- [ ] Cancellation truyền đúng qua coroutine/Flow; callback resources được unregister.
- [ ] catch chỉ xử lý đúng upstream exceptions; không nuốt cancellation.
- [ ] retryWhen có giới hạn/điều kiện và không nhân side effect nghiệp vụ.
- [ ] State model/list dùng immutable snapshots hoặc quy tắc update an toàn.

### 23.3. Owner, sharing và lifecycle

- [ ] MutableStateFlow được giữ private; consumer nhận StateFlow chỉ đọc.
- [ ] stateIn/shareIn có scope sở hữu rõ, không tạo lại mỗi lần đọc.
- [ ] SharingStarted/stopTimeout/replay expiration có lý do và được test.
- [ ] Compose dùng collectAsStateWithLifecycle khi phù hợp.
- [ ] Fragment dùng viewLifecycleOwner, repeatOnLifecycle; không giữ view cũ.
- [ ] Không launch collector UI trong GlobalScope hay trong render body.
- [ ] Khi không còn subscriber, repository/outbox vẫn có thể hoàn thành nghiệp vụ.
- [ ] StateFlow cache không lộ dữ liệu khi logout/đổi tài khoản.

### 23.4. Data, UX và kiểm thử

- [ ] Room/DataStore emit tới UI theo pipeline có thể kiểm thử.
- [ ] Loading, Empty, Content, Error, Offline và Pending/Synced không bị đánh đồng.
- [ ] UI báo đã lưu sau commit, đã sync sau server confirmation.
- [ ] Deep link/navigation effect có ID/owner/ack nếu có thể được nhận lại.
- [ ] Test cold/hot, multiple collectors, lifecycle restart và callback cleanup.
- [ ] Test dữ liệu đến muộn, equality conflation, buffer/conflate và lỗi mạng.
- [ ] Test process death bằng kho dữ liệu thật hoặc môi trường mô phỏng phù hợp.
- [ ] Test tránh dữ liệu tài khoản cũ và kiểm quyền khi state được replay.
- [ ] Các log/trace đã loại bỏ token, thông tin riêng tư và nội dung phiếu nhạy cảm.

**Kết luận:** **Flow** mô tả dữ liệu đổi theo thời gian; **StateFlow** diễn đạt trạng thái hiện tại có thể quan sát và chia sẻ; **SharedFlow** phục vụ các tình huống fan-out/replay được cấu hình rõ. Hiệu quả của một kiến trúc mobile không đến từ việc bọc mọi thứ trong Flow, mà từ **chọn đúng loại luồng, đúng nguồn dữ liệu, đúng phạm vi coroutine, đúng toán tử hủy và đúng vòng đời UI**. Khi repository nắm dữ liệu bền vững, StateFlow biểu diễn UI state và các tác vụ nền được điều phối độc lập, ứng dụng có thể cập nhật tự nhiên qua offline, thay đổi màn hình và vòng đời mà không đánh mất tính đúng đắn nghiệp vụ.
