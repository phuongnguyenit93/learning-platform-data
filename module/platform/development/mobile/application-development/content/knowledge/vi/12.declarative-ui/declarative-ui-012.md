# Phân tích cập nhật giao diện thừa và trạng thái không nhất quán

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **recomposition** trong Jetpack Compose, **đánh giá lại View body** trong SwiftUI, **layout/draw** và **side effect bị thực thi lặp**.
- Nhận diện nguyên nhân cập nhật UI thừa từ phạm vi quan sát rộng, phép tính nặng khi render, key không ổn định, state/equality không phù hợp.
- Phân tích trạng thái mâu thuẫn, cập nhật bị bỏ qua, request bất đồng bộ trả về sai thứ tự và dữ liệu local/server không nhất quán.
- Sử dụng **single source of truth, state hoisting, immutable snapshot, unidirectional data flow** và những ràng buộc nghiệp vụ rõ.
- Quan sát, đo và tái hiện vấn đề bằng công cụ của Android Studio/Compose, Xcode/SwiftUI và kiểm thử phù hợp.
- Thiết kế màn hình có quyền truy cập, lưu trữ ngoại tuyến và đồng bộ nền để không đánh dấu “Đã lưu” hoặc “Đã đồng bộ” sai.

## 1. Đặt vấn đề: cập nhật nhiều không đồng nghĩa cập nhật sai

Trong lĩnh vực **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android/iOS có thể thay đổi giao diện khi người dùng nhập liệu, mạng bị ngắt, quyền camera bị thu hồi, local database phát dữ liệu mới hoặc tác vụ nền nhận xác nhận máy chủ. Compose và SwiftUI đều mô tả giao diện từ **state**, nhưng cách framework đánh giá lại mô tả không nhất thiết trùng với cách thiết bị vẽ những pixel thực tế.

Cần phân biệt:

1. **Cập nhật giao diện thừa:** có thao tác tính toán, layout, draw hoặc gọi lại side effect không cần thiết, làm tăng chi phí xử lý. Đây chủ yếu là vấn đề **hiệu năng**.
2. **Trạng thái không nhất quán:** UI thể hiện dữ liệu sai hoặc tổ hợp trạng thái không hợp lệ, ví dụ đồng thời “Đang lưu” và “Đã lưu”, hoặc báo “Đã đồng bộ” khi backend chưa xác nhận. Đây là vấn đề **tính đúng đắn**, có thể dẫn đến mất hoặc trùng dữ liệu.

Hai vấn đề có thể liên quan nhưng không đồng nhất. **Recomposition nhiều lần chưa chắc có jank**; ngược lại, một MutableList bị sửa tại chỗ có thể khiến UI **không cập nhật**, dù số lần recomposition thấp.

| Triệu chứng | Giả thuyết cần kiểm tra | Không kết luận vội |
| --- | --- | --- |
| Log composable xuất hiện mỗi khi đồng hồ đổi | State biến động nhanh được đọc ở phạm vi rộng | Không mặc định toàn màn hình được vẽ lại |
| Cuộn danh sách giật | I/O, decode ảnh, layout hoặc tính toán nặng | Không quy hết cho recomposition |
| Một lần mở màn hình tạo hai request | Side effect gắn sai nơi hoặc lifecycle | Không phải cứ giảm render là hết |
| Thêm hàng nhưng danh sách không đổi | Mutation không observable, equality bỏ qua cập nhật | Không mặc định do framework hỏng |
| Hàng được chọn chuyển sang hàng khác sau sort | Key/identity gắn với index | Không chỉ là lỗi hiển thị |
| Nút Lưu bật dù form không hợp lệ | Invariant không được mô hình hóa | Memoization không chữa được |
| Request A trả sau B làm UI quay về A | Race condition bất đồng bộ | Không chỉ là lỗi mạng |
| Phiếu offline hiển thị Synced | Nhầm xác nhận local với server | Không phải tối ưu giao diện |

### 1.1. Mô hình UI là hàm của trạng thái

\[
\mathrm{UI}=f(\mathrm{State},\mathrm{Environment})
\]

**State** chứa dữ liệu và trạng thái quyết định nội dung. **Environment** có thể gồm kích thước màn hình, ngôn ngữ, cỡ chữ, dark mode, focus và khả năng thiết bị. Framework sẽ dựa trên những đầu vào đó để cập nhật UI.

Mô hình này **không có nghĩa ứng dụng là một hàm thuần không có side effect**. Network, database, camera, permission và navigation phải có ranh giới thực thi rõ, thay vì bị kích hoạt vô điều kiện khi mô tả UI được đánh giá.

~~~mermaid
flowchart LR
    A["Người dùng hoặc hệ thống"] --> B["UI event"]
    B --> C["ViewModel / model / use case"]
    C --> D["Cập nhật state"]
    D --> E["Compose / SwiftUI"]
    E --> A
    C --> F["Repository / SDK / backend"]
    F --> G["Success / Failure / Progress"]
    G --> D
~~~

### 1.2. Năm khái niệm phải tách

| Khái niệm | Ý nghĩa |
| --- | --- |
| **State update** | Dữ liệu nguồn đã thay đổi theo cơ chế quan sát được |
| **Recomposition** | Compose đánh giá lại những phạm vi composable chịu ảnh hưởng và có thể skip phần phù hợp |
| **SwiftUI body evaluation** | SwiftUI đánh giá lại mô tả View theo dependency/identity |
| **Layout/draw** | Hệ thống đo vị trí, kích thước và vẽ nội dung khi cần |
| **Side effect** | Tác động ngoài render như gọi API, lưu DB, mở camera, điều hướng |

Một lệnh log trong body **không đo được số lần GPU thực sự vẽ toàn màn hình**. Cập nhật animation thường xuyên có thể hoàn toàn hợp lý; ngược lại, một thao tác tìm kiếm dùng CPU lớn trong body có thể gây giật dù số lần đánh giá không nhiều.

## 2. Quy trình chẩn đoán trước khi tối ưu

1. **Tái hiện một tình huống cụ thể:** nhập một ký tự, sort danh sách, đổi permission, chuyển app sang nền hoặc làm request trả lệch thứ tự.
2. **Kiểm tra tính đúng:** UI có báo sai trạng thái, mất dữ liệu hoặc hiển thị item sai không?
3. **Ghi event và state trước/sau:** draft ID, revision, request generation, save status và sync status. Không log thông tin khách hàng hay token.
4. **Đo phạm vi cập nhật:** composable/View nào bị đánh giá lại, chi phí main thread, frame timing và I/O.
5. **Lần theo nguồn dữ liệu:** cái gì thay đổi state, observer nào thu thập, dữ liệu có được cập nhật theo cơ chế observable không?
6. **Lần theo side effect:** có API call, listener, WorkRequest hoặc task bị chạy lặp do key/identity/lifecycle không?
7. **Sửa nguyên nhân nhỏ nhất** rồi kiểm thử lại chính tình huống cũ và các tình huống liên quan.

~~~mermaid
flowchart TD
    A["Quan sát bất thường"] --> B{"UI hiển thị sai dữ liệu?"}
    B -->|Có| C["Kiểm tra invariant, state owner, revision, async result"]
    B -->|Không| D{"Có jank/CPU/I-O thừa?"}
    D -->|Không| E["Không tối ưu chỉ vì log tăng"]
    D -->|Có| F["Dùng profiler/trace xác định việc nặng"]
    C --> G["Sửa state model và chuyển trạng thái"]
    F --> H["Thu hẹp observer, loại công việc thừa"]
    G --> I["Test correctness"]
    H --> I
    I --> J["Đo lại trong điều kiện tương đương"]
~~~

Khi đo trước/sau, hãy dùng cùng build type, thiết bị, số bản ghi và kịch bản tương tác. Log quá nhiều, trình debug đang đính kèm hoặc dữ liệu cache khác nhau có thể làm sai lệch phép đo.

## 3. Jetpack Compose: recomposition diễn ra như thế nào?

Compose theo dõi các **snapshot state** được đọc trong quá trình composition. Khi state thay đổi, nó có thể lập lịch recomposition ở phạm vi cần thiết. Một lời gọi con có thể được **skip** khi compiler/framework thấy có thể tái sử dụng kết quả theo những điều kiện phù hợp; khả năng này phụ thuộc phiên bản compiler, tính ổn định của tham số và cách tổ chức cây UI.

**Không có quy tắc tuyệt đối “cha recomposed thì mọi con đều phải recomposed”.** Cũng không có bảo đảm rằng một composable chỉ chạy đúng một lần từ lúc màn hình mở.

### 3.1. Trạng thái thay đổi nhanh ở phạm vi rộng

Ví dụ:

~~~kotlin
@Composable
fun Dashboard(
    timeLabel: String,
    rows: List<InspectionRow>
) {
    Column {
        Text("Thời gian: " + timeLabel)
        InspectionList(rows)
    }
}
~~~

Nếu nơi sở hữu Dashboard cập nhật **timeLabel** mỗi giây, Dashboard có thể bị đánh giá lại thường xuyên. Tuy nhiên, việc **InspectionList** có được skip hay không cần xem tham số và công cụ đo, không chỉ suy ra từ cây cha-con.

Một lựa chọn có phạm vi rõ:

~~~kotlin
@Composable
fun Dashboard(rows: List<InspectionRow>) {
    Column {
        ClockSection()
        InspectionList(rows)
    }
}

@Composable
fun ClockSection() {
    val timeLabel by rememberClockState()
    Text("Thời gian: " + timeLabel)
}
~~~

Trong ví dụ, **rememberClockState** là hàm giả định cần tự định nghĩa bằng nguồn state quan sát được. Ý chính là **nơi đọc state thay đổi nhanh** có thể đặt gần phần UI duy nhất cần nó. Tách thành nhiều composable không tự tạo lợi ích nếu mỗi phần vẫn nhận cùng object lớn thay đổi liên tục.

### 3.2. Mutation làm UI không cập nhật

Một vấn đề thường gặp khi dùng StateFlow:

~~~kotlin
data class ListUiState(val rows: List<InspectionRow>)

private val _state = MutableStateFlow(
    ListUiState(rows = mutableListOf())
)

fun appendIncorrectly(row: InspectionRow) {
    val rows = _state.value.rows as MutableList<InspectionRow>
    rows.add(row) // Thay đổi object đang được StateFlow giữ.
    _state.value = _state.value.copy(rows = rows)
}
~~~

Đây là **anti-pattern**: ép kiểu cũng có thể thất bại nếu list vốn không mutable. Khi danh sách cũ bị sửa tại chỗ và gán lại trong một đối tượng có equality tương đương, **MutableStateFlow** có thể không phát state mới như lập trình viên mong đợi.

Cách rõ hơn:

~~~kotlin
fun append(row: InspectionRow) {
    _state.update { previous ->
        previous.copy(rows = previous.rows + row)
    }
}
~~~

Ví dụ giả định đã import API **kotlinx.coroutines.flow.update** và kiểu InspectionRow. Dùng snapshot danh sách mới giúp framework/observer nhìn thấy dữ liệu cập nhật theo hợp đồng. Với dữ liệu lớn, có thể cân nhắc persistent collection hoặc snapshot state collection, nhưng vẫn cần xác định nguồn sự thật.

### 3.3. Equality: không phát cập nhật hoặc phát quá nhiều

MutableStateFlow dựa trên **equality** để hợp nhất những giá trị tương đương. Compose state có những chính sách so sánh và invalidation riêng. Nếu equality bỏ qua trường dữ liệu mà UI cần, thay đổi có thể không tới observer. Nếu liên tục phát những object mà không có thay đổi ý nghĩa, hệ thống có thể thực hiện công việc không cần thiết.

**Đừng thêm distinctUntilChanged hoặc custom equality một cách máy móc.** Cần xác định trạng thái nào thực sự tương đương theo nghiệp vụ; bỏ qua trường **revision, permission hoặc error** có thể làm UI stale hay sai chức năng.

## 4. Compose: key, identity và danh sách

Khi danh sách có thể sắp xếp, lọc, chèn hoặc xóa, mỗi item nên có một **ID nghiệp vụ ổn định**:

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

data class InspectionRow(
    val id: String,
    val title: String
)

@Composable
fun InspectionList(rows: List<InspectionRow>) {
    LazyColumn {
        items(
            items = rows,
            key = { row -> row.id }
        ) { row ->
            Text(row.title)
        }
    }
}
~~~

Nếu lưu **selectedIndex=1** rồi sort danh sách, index 1 có thể trỏ sang phiếu khác. Nên lưu **selectedDraftId** và dùng key theo **row.id**. Không tạo một UUID mới cho cùng item mỗi lần API trả kết quả; identity không ổn định có thể làm state cục bộ, animation và effect bị reset.

Key ổn định **không giải quyết** phép tính nặng, dữ liệu mutable sai, observer quá rộng hoặc request bị gọi trong mỗi hàng. Nó chỉ giải quyết một phần hợp đồng identity.

### 4.1. remember và cache có điều kiện

~~~kotlin
@Composable
fun FilteredInspectionList(
    rows: List<InspectionRow>,
    query: String
) {
    val normalized = remember(query) {
        query.trim().lowercase()
    }
    val filtered = remember(rows, normalized) {
        rows.filter { it.title.lowercase().contains(normalized) }
    }
    InspectionList(filtered)
}
~~~

**remember** lưu một kết quả theo phạm vi composition và key. Nếu nguồn rows bị sửa tại chỗ mà không có state update đúng, cache có thể giữ kết quả cũ. Với dữ liệu lớn hoặc nhiều yêu cầu lọc, có thể tính ở ViewModel/repository thay vì trong composable.

**remember không phải database**, không bảo đảm giữ dữ liệu quan trọng qua process death. Đừng sử dụng nó như giải pháp lưu bản nháp ngoại tuyến.

### 4.2. derivedStateOf chỉ khi mẫu thay đổi phù hợp

**derivedStateOf** hữu ích khi đầu vào đổi thường xuyên nhưng kết quả mà UI thực sự cần đổi ít hơn. Ví dụ hiển thị nút “Lên đầu” chỉ khi người dùng đã cuộn qua hàng đầu:

~~~kotlin
@Composable
fun ScrollToTopButton(
    listState: LazyListState,
    onClick: () -> Unit
) {
    val visible by remember(listState) {
        derivedStateOf {
            listState.firstVisibleItemIndex > 0
        }
    }
    if (visible) {
        Button(onClick = onClick) { Text("Lên đầu") }
    }
}
~~~

Ví dụ giả định đã import các API Compose liên quan. Với điều kiện rẻ như **notes.isNotBlank()**, tính trực tiếp thường rõ hơn và có thể nhanh hơn việc tạo derived state không cần thiết.

### 4.3. @Stable/@Immutable là hợp đồng, không phải phép màu

Compose có cơ chế phân tích **stability** của tham số; annotation như **@Stable/@Immutable** thể hiện cam kết mà lập trình viên phải tuân thủ. Nếu gắn @Immutable lên object bị mutate ngầm, framework có thể skip dựa trên giả định sai, dẫn tới **UI không cập nhật**.

Khả năng skip và chính sách tối ưu có thể thay đổi theo phiên bản Compose compiler. Ưu tiên **snapshot bất biến, identity rõ và số đo thực tế** trước khi can thiệp annotation hoặc cấu hình compiler.

## 5. Quan sát Compose bằng công cụ

### 5.1. Layout Inspector và số lần recomposition

Tùy bản Android Studio/Compose, **Layout Inspector** có thể hiển thị cây UI, thông tin **recomposition counts/skips** và dữ liệu giúp định vị phạm vi cập nhật. Tên menu và tính năng cụ thể tùy công cụ đang dùng.

Quy trình đo:

1. Mở màn hình có dữ liệu xác định, quan sát trước khi thao tác.
2. Gõ **một ký tự** hoặc thay đổi **một filter**.
3. Quan sát vùng nào bị đánh giá lại và nội dung nào thay đổi.
4. Kiểm tra có DB query hoặc network request ngoài ý định không.
5. So sánh cùng một thao tác sau khi sửa ranh giới state.

**Số recomposition không phải số frame được vẽ**, cũng không phản ánh đầy đủ chi phí layout, đo ảnh, network hay garbage collection.

### 5.2. SideEffect chỉ dùng quan sát debug

~~~kotlin
@Composable
fun DebugHeader(title: String) {
    Text(title)
    SideEffect {
        Log.d("UIProbe", "Header composition committed")
    }
}
~~~

Ví dụ cần import SideEffect và android.util.Log; chỉ dùng cho chẩn đoán. **SideEffect chạy sau composition thành công, không đo số lần GPU draw**. Đừng tăng một state được chính composable đọc ngay trong SideEffect: việc đó có thể tạo **vòng lặp cập nhật**. Log dày đặc cũng có thể làm nhiễu kết quả đo hiệu năng.

### 5.3. Đo frame và công việc thật

Ngoài Layout Inspector, có thể dùng công cụ profile, **System Trace/Perfetto**, phép đo jank hoặc benchmark phù hợp với phiên bản nền tảng. Khi so sánh, ghi build, thiết bị/API level, số item, trạng thái cache và frame timing.

Một composable đánh giá thêm một lần nhưng rẻ hơn việc decode ảnh có thể không đáng tối ưu. **Đo đúng nút thắt** rồi mới chọn sửa state owner, truy vấn dữ liệu, hình ảnh hay layout.

## 6. SwiftUI: body evaluation khác với layout/draw

SwiftUI mô tả View từ dữ liệu quan sát được và identity. Khi dependency thay đổi, hệ thống có thể đánh giá lại **body**, sau đó xác định những thay đổi cần áp dụng vào giao diện. **Một dòng print trong body không chứng minh toàn màn hình bị vẽ lại**.

### 6.1. Phép tính lớn trong body

~~~swift
struct InspectionListView: View {
    let rows: [InspectionRow]
    let query: String

    var body: some View {
        List(
            rows.filter {
                $0.title.localizedCaseInsensitiveContains(query)
            }
        ) { row in
            Text(row.title)
        }
    }
}
~~~

Lọc như trên có thể hoàn toàn phù hợp với danh sách nhỏ. Với hàng nghìn item và nhiều nguồn state khiến body thường xuyên đánh giá lại, nên **đo chi phí** rồi cân nhắc chuyển lọc/sort sang model/repository hoặc cache dẫn xuất theo input. Không tối ưu sớm chỉ dựa trên việc thấy body chạy lại.

### 6.2. Identity phải gắn với bản ghi

~~~swift
struct InspectionRow: Identifiable {
    let id: String
    let title: String
}

struct InspectionRowsView: View {
    let rows: [InspectionRow]

    var body: some View {
        List(rows) { row in
            Text(row.title)
        }
    }
}
~~~

Khi sort, SwiftUI có thể giữ identity theo row.id. Trái lại:

~~~swift
ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
    Text(row.title)
}
~~~

Trong danh sách thay đổi thứ tự, dùng offset làm ID có thể khiến state của View đi theo **vị trí**, không phải phiếu. Đừng tạo ID ngẫu nhiên mới mỗi lần dựng View để ép refresh.

## 7. SwiftUI: owner, observation và Equatable

| Cơ chế | Vai trò | Lỗi thường gặp |
| --- | --- | --- |
| **@State** | State cục bộ theo identity của View | Coi ghi chú trong RAM là bản nháp đã lưu |
| **@Binding** | View con đọc/ghi dữ liệu thuộc owner khác | Tạo hai bản sao cùng thay đổi độc lập |
| **@StateObject** | View sở hữu ObservableObject theo vòng đời identity | Tạo mới liên tục object đáng lẽ được giữ |
| **@ObservedObject** | View quan sát object được tạo/sở hữu ở nơi khác | Dùng để sở hữu object mới khai báo trong View |
| **@Observable/Observation** | Theo dõi property qua cơ chế Observation ở hệ điều hành/SDK hỗ trợ | Không xét deployment target và phạm vi property đã đọc |

Ví dụ mô hình owner cho ObservableObject:

~~~swift
struct InspectionScreen: View {
    @StateObject private var model = InspectionModel()

    var body: some View {
        InspectionContent(model: model)
    }
}

struct InspectionContent: View {
    @ObservedObject var model: InspectionModel

    var body: some View {
        Text(model.title)
    }
}
~~~

Đoạn này giả định InspectionModel tuân thủ ObservableObject và có thuộc tính title. View cha **sở hữu** object, View con **quan sát** cùng object. Trong các bản SwiftUI có Observation mới, lựa chọn API có thể khác; không trộn cơ chế chỉ vì mục tiêu giảm body calls.

### 7.1. .id và equatable() có thể làm state stale

**.id(value)** ảnh hưởng identity của View. Nếu giá trị đổi liên tục hoặc dùng UUID mới, SwiftUI có thể reset state và khởi chạy lại effect. Đừng dùng ID ngẫu nhiên như một “nút refresh”.

Các kỹ thuật dùng **Equatable/equatable()** chỉ có ích khi equality phản ánh **đầy đủ những dữ liệu ảnh hưởng UI**. Nếu bỏ qua permission, locale hay dữ liệu ảnh, giao diện có thể bị skip sai.

### 7.2. Đo SwiftUI bằng Instruments

Các phiên bản Xcode/Instruments có thể hỗ trợ công cụ chuyên về **SwiftUI updates**, **Time Profiler**, **Hangs** và system trace. Tên template và chi tiết thay đổi theo phiên bản Xcode/iOS. Hãy đo trên đúng thiết bị/build, xác định thời gian thực nằm ở phép lọc, decode ảnh, database, layout hay cập nhật model.

**MainActor không đồng nghĩa phép tính CPU nặng được phép làm ở main thread.** MainActor giúp cập nhật state UI an toàn; repository và tác vụ dài cần API bất đồng bộ hoặc cơ chế thực thi phù hợp.

## 8. State model có tổ hợp không hợp lệ

Một form có thể có các cờ:

~~~text
isSaving = true
isSaved = true
hasUnsavedChanges = true
saveError = "Lưu thất bại"
~~~

Nếu cùng đúng mà không có quy tắc, UI có thể hiện các thông điệp mâu thuẫn. Giảm số lần body chạy **không thể sửa** lỗi mô hình nghiệp vụ.

Một hướng là dùng kiểu trạng thái loại trừ lẫn nhau:

~~~kotlin
sealed interface SavePhase {
    data object Dirty : SavePhase
    data class Saving(val revision: Long) : SavePhase
    data class Saved(val revision: Long) : SavePhase
    data class Failed(
        val revision: Long,
        val message: String
    ) : SavePhase
}
~~~

**Saved(revision)** chỉ hợp lệ sau khi repository đã commit đúng revision ấy. Nếu người dùng sửa tiếp trong lúc Saving(7), kết quả SaveSucceeded(7) không thể coi nội dung revision 8 là đã lưu.

### 8.1. Ràng buộc bằng revision

~~~kotlin
data class DraftUiState(
    val draftId: String,
    val notes: String,
    val editRevision: Long,
    val savedRevision: Long?,
    val serverAckRevision: Long?,
    val savePhase: SavePhase
) {
    val latestEditIsSaved: Boolean
        get() = savedRevision == editRevision

    val latestEditIsSynced: Boolean
        get() = serverAckRevision == editRevision
}
~~~

**savedRevision/serverAckRevision** có thể là null nếu chưa từng xác nhận. Khi có bản sửa mới, revision phải đổi. Định nghĩa **editRevision** cần nhất quán với version trong repository; không tự tạo hai bộ đếm không có hợp đồng liên hệ.

### 8.2. Những bất biến quan trọng

| Bất biến | Điều kiện |
| --- | --- |
| Saved chỉ sau local commit | Repository xác nhận đúng draft ID và revision |
| Synced chỉ sau server ack | Backend xác nhận operation/revision tương ứng |
| PermissionGranted chỉ khi hệ thống cấp | Không suy ra từ manifest/Info.plist hay cache Boolean cũ |
| Selected item theo ID | Sort/filter không đổi bản ghi được chọn |
| Error đúng với thao tác hiện tại | Lỗi request cũ không ghi đè kết quả mới |
| User edit mới không bị mất | Refresh/repository không tự thay thế buffer Dirty |

Nên chuyển những quy tắc này thành **unit test/reducer test**, thay vì chỉ nhìn ảnh chụp giao diện.

## 9. Race condition: kết quả request cũ ghi đè state mới

Một màn hình tìm kiếm có thể gặp:

~~~text
t0: Người dùng nhập "AB"
t1: Request A tìm "AB" bắt đầu
t2: Người dùng nhập "ABC"
t3: Request B tìm "ABC" bắt đầu
t4: Request B trả trước; UI hiển thị danh sách ABC
t5: Request A trả sau; nếu không kiểm tra, UI quay về AB
~~~

Framework khai báo sẽ **vẽ đúng theo state mà model cung cấp**. Nếu model nhận một kết quả đã lỗi thời, UI có thể hiển thị sai rất trơn tru. Đây không phải vấn đề giảm recomposition.

### 9.1. Giải pháp: generation ID và hủy công việc khi thích hợp

Một ví dụ ViewModel Kotlin rút gọn:

~~~kotlin
data class SearchUiState(
    val query: String = "",
    val rows: List<String> = emptyList(),
    val loading: Boolean = false,
    val error: String? = null
)

interface SearchRepository {
    suspend fun search(query: String): List<String>
}

class SearchViewModel(
    private val repository: SearchRepository
) : ViewModel() {
    private val _uiState = MutableStateFlow(SearchUiState())
    val uiState: StateFlow<SearchUiState> =
        _uiState.asStateFlow()

    private var generation = 0L

    // Được gọi từ UI/main thread theo hợp đồng.
    fun onQueryChanged(query: String) {
        generation += 1
        val requestGeneration = generation
        _uiState.update {
            it.copy(query = query, loading = true, error = null)
        }

        viewModelScope.launch {
            try {
                val rows = repository.search(query)
                if (requestGeneration != generation) return@launch
                _uiState.update {
                    it.copy(rows = rows, loading = false)
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                if (requestGeneration != generation) return@launch
                _uiState.update {
                    it.copy(
                        loading = false,
                        error = "Không tải được kết quả"
                    )
                }
            }
        }
    }
}
~~~

Ví dụ cần import các loại/API **ViewModel, viewModelScope, MutableStateFlow, StateFlow, asStateFlow, update, launch, CancellationException** và tạo repository thật. Nó minh họa **chỉ nhận kết quả của lần tìm kiếm mới nhất**; bản production nên xem xét debounce, cancellation, phân trang và xử lý cấu hình/lifecycle.

**Lưu ý thread-safety:** generation ở ví dụ được cập nhật theo hợp đồng main-thread; nếu nhiều thread cùng thay đổi thì phải đồng bộ. Việc hủy request phía client cũng không bảo đảm server chưa xử lý yêu cầu đã gửi.

### 9.2. SwiftUI cũng có bài toán tương tự

Model SwiftUI có thể giữ **Task** hiện hành, hủy khi query đổi và đối chiếu generation trước khi nhận kết quả:

~~~swift
@MainActor
final class SearchModel: ObservableObject {
    @Published private(set) var query = ""
    @Published private(set) var results: [String] = []

    private var task: Task<Void, Never>?
    private var generation = 0
    private let search: (String) async throws -> [String]

    init(search: @escaping (String) async throws -> [String]) {
        self.search = search
    }

    func updateQuery(_ text: String) {
        query = text
        generation += 1
        let expected = generation
        task?.cancel()

        task = Task {
            do {
                let rows = try await search(text)
                try Task.checkCancellation()
                guard generation == expected else { return }
                results = rows
            } catch {
                // Cancellation không phải lỗi cần báo cho query mới.
            }
        }
    }
}
~~~

Mẫu này chưa bao gồm loading/error UI. **Generation ID** chặt hơn chỉ so sánh chuỗi query: người dùng có thể nhập “AB” → “ABC” → “AB”, khi đó hai request “AB” thuộc hai thời điểm khác nhau.

### 9.3. Với thao tác ghi, cancellation chưa đủ

Nếu client gửi **SubmitClicked** rồi hủy request vì rời màn hình, server **vẫn có thể đã commit**. Một lần gửi lại có thể tạo phiếu trùng. Vì thế:

- Đối với tìm kiếm, bỏ kết quả cũ có thể đủ để bảo vệ UI.
- Đối với ghi dữ liệu nghiệp vụ, cần **operation ID ổn định, trạng thái outbox và hợp đồng idempotency/đối soát** với backend.
- UI không kết luận “chưa gửi” chỉ vì không nhận được response.

## 10. Side effect bị lặp khi UI được đánh giá lại

Một sai lầm nghiêm trọng hơn recomposition thừa là đặt **network call hoặc tạo bản ghi** trong thân composable/SwiftUI body:

~~~text
UI render:
    nếu status == Pending:
        enqueueUpload()
    render status
~~~

Một trạng thái Pending không tự chứng minh có quyền tạo một **công việc mới mỗi lần render**. Chỉ cần clock, theme hoặc một trường khác thay đổi, code có thể gửi hàng loạt yêu cầu.

### 10.1. Tách render và intent nghiệp vụ

~~~mermaid
flowchart LR
    CLICK["SubmitClicked"] --> CASE["Submit use case"]
    CASE --> STORE["Ghi outbox và operation ID"]
    STORE --> QUEUE["Coordinator lên lịch hợp lệ"]
    QUEUE --> WORK["Worker / background task"]
    WORK --> API["Backend"]
    API --> STORE
    STORE --> STATE["StateFlow / observable model"]
    STATE --> VIEW["Render trạng thái"]
~~~

Render chỉ đọc state. Việc lên lịch đến từ **event hoặc coordinator** có hợp đồng riêng, không phải một side effect phát sinh tùy tiện vì View bị đánh giá lại.

### 10.2. LaunchedEffect và .task không bảo đảm chỉ chạy một lần

Trong Compose, **LaunchedEffect(key)** có thể bị hủy/chạy lại khi key thay đổi hoặc composable rời rồi vào composition:

~~~kotlin
@Composable
fun InspectionRoute(
    draftId: String,
    viewModel: InspectionViewModel
) {
    LaunchedEffect(draftId) {
        viewModel.loadDraft(draftId)
    }
    // Dựng màn hình từ state.
}
~~~

**InspectionViewModel.loadDraft** là API giả định. Nếu loadDraft gây I/O, ViewModel/repository phải xử lý gọi lại, cancellation và cache theo ID phù hợp.

SwiftUI có **.task(id:)**:

~~~swift
struct InspectionDetailView: View {
    let draftID: String
    let load: (String) async -> Void

    var body: some View {
        Text("Chi tiết phiếu")
            .task(id: draftID) {
                await load(draftID)
            }
    }
}
~~~

View identity thay đổi hoặc ID mới có thể khiến task chạy lại. **Không dùng .task để tạo bản ghi mới mỗi lần màn hình xuất hiện**, nếu tạo bản ghi phải gắn với thao tác người dùng và có chống lặp.

### 10.3. Vòng lặp state → effect → state

~~~text
UI đọc state
  -> effect luôn ghi một state mới
  -> state thay đổi khiến effect chạy lại
  -> effect lại ghi state mới
  -> ...
~~~

Giải pháp là:

- Có **điều kiện rõ** để chạy effect và key ổn định theo nghiệp vụ.
- Không cập nhật liên tục chính state đang dùng để quyết định chạy effect.
- Không đặt **UUID mới, Date() hoặc object mới** làm key nếu không có lý do.
- Dùng event/coordinator cho hành động nghiệp vụ; model phải chống tác vụ đồng thời khi cần.
- Không đẩy quyền xin camera, navigation hay alert từ body mà không có hợp đồng tiêu thụ.

## 11. Nhiều nguồn state: ai là nguồn sự thật?

Một ô ghi chú có thể xuất hiện ở:

~~~text
TextField editing buffer
ViewModel.notes
Repository.savedNotes
Backend.notes
~~~

Điều này chỉ an toàn khi có **quan hệ sở hữu rõ**:

| Dữ liệu | Nguồn có thẩm quyền |
| --- | --- |
| Ký tự đang nhập chưa commit | Owner của editing state ở màn hình |
| Bản nháp đã xác nhận lưu cục bộ | Repository/database |
| Yêu cầu còn chờ gửi | Outbox bền vững |
| Phiếu đã được server chấp nhận | Backend + trạng thái local dựa trên xác nhận |
| Quyền camera/ảnh hiện hành | API permission/authorization của hệ điều hành |

Một callback refresh cũ có thể trả **notes="A"**, trong khi người dùng đã nhập thêm thành **"AB"** và form vẫn Dirty. Nếu ViewModel gán thẳng response vào TextField, ký tự B mất. **UI re-render hoàn toàn đúng theo dữ liệu sai**.

### 11.1. Chính sách với dữ liệu mới đến khi form đang Dirty

Có một số lựa chọn, tùy nghiệp vụ:

1. **Giữ editing buffer hiện hành**, chỉ cập nhật metadata không xung đột.
2. **Thông báo có bản mới** và cho người dùng quyết định dùng bản local hay remote.
3. **Merge theo field/version** nếu có quy tắc rõ ràng.
4. **Khóa chỉnh sửa** nếu server đã chuyển trạng thái không cho sửa, đồng thời giữ dữ liệu người dùng chưa lưu để có phương án xử lý.

Không có chiến lược “dùng luôn response mới nhất” đúng cho mọi ứng dụng. Cần dùng **revision**, **timestamp theo hợp đồng** hoặc token đồng bộ để tránh lost update, không dựa vào thời gian client một cách tùy tiện.

### 11.2. Phép đo recomposition không nói được nguồn sai

Nếu có hai observer cùng ghi **MutableStateFlow** nhưng nguồn dữ liệu không có hợp đồng ưu tiên, giảm số observer có thể tình cờ làm lỗi ít xuất hiện hơn nhưng không giải quyết nguyên nhân. Cần quy tắc rõ **ai được cập nhật trường nào trong tình trạng nào**.

## 12. Offline: “Đã lưu trên máy” khác “Đã đồng bộ”

Ứng dụng phiếu kiểm tra ngoại tuyến cần tách **trục lưu local** khỏi **trục xác nhận server**.

| State | Khi nào đúng | Thông điệp UI |
| --- | --- | --- |
| **Dirty** | Có thay đổi chưa commit | Chưa lưu thay đổi |
| **Saving** | Repository đang ghi | Đang lưu… |
| **LocalSaved** | DB/file đã ghi thành công theo hợp đồng | Đã lưu trên thiết bị |
| **PendingSync** | Outbox còn yêu cầu chờ | Chờ đồng bộ |
| **Syncing** | Worker đang thực hiện attempt | Đang đồng bộ |
| **Synced** | Backend đã xác nhận operation/revision | Đã đồng bộ |
| **NeedsAuth** | Cần đăng nhập lại để tiếp tục | Cần xác thực |
| **Conflict** | Có thay đổi không thể tự hợp nhất | Cần xem lại |
| **SaveFailed** | Không commit được local | Chưa lưu được |

Các tổ hợp như **LocalSaved + PendingSync + Offline** có thể hoàn toàn hợp lệ. **Dirty(revision=9) + Synced(revision=9)** là không hợp lệ nếu revision 9 chưa được commit và server chưa xác nhận.

### 12.1. Luồng trạng thái qua background và process death

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant UI as Compose/SwiftUI
    participant VM as State owner
    participant DB as Database + Outbox
    participant W as Worker / BackgroundTask
    participant API as Backend
    U->>UI: Sửa phiếu
    UI->>VM: NotesChanged
    VM-->>UI: Dirty
    U->>UI: Lưu nháp
    UI->>VM: SaveClicked
    VM->>DB: Ghi nội dung/revision
    DB-->>VM: Commit thành công
    VM-->>UI: LocalSaved
    U->>UI: Hoàn tất
    UI->>VM: SubmitClicked
    VM->>DB: Ghi outbox + operationID
    DB-->>VM: PendingSync
    VM->>W: Yêu cầu thực thi hợp lệ
    Note over UI,W: Hệ điều hành có thể suspend/kill process
    W->>DB: Đọc yêu cầu bền vững
    W->>API: Gửi với operationID ổn định
    alt Server xác nhận
        API-->>W: Accepted
        W->>DB: Ghi serverAckRevision
    else Mất phản hồi
        API-->>W: Không có xác nhận chắc chắn
        W->>DB: Giữ Pending/đối soát
    end
    DB-->>VM: Snapshot mới
    VM-->>UI: Render theo dữ liệu thật
~~~

**WorkManager Android và BackgroundTasks iOS không bảo đảm lịch chạy chính xác**. Khi scheduler nhận yêu cầu, chưa thể hiện server đã chấp nhận phiếu. Nếu phản hồi mạng bị mất sau khi server commit, retry cần **cùng operation ID** và cơ chế idempotency/đối soát phía backend.

### 12.2. Local DB, file ảnh và UI state phải nhất quán

Một phiếu có thể đã lưu metadata vào database nhưng ảnh chưa ghi xong vào tệp. Sau process death, UI có thể đọc được phiếu nhưng hiển thị ảnh hỏng. Cần:

- Ghi ảnh vào vị trí tạm theo quy trình và xác minh kết quả.
- Chuyển tới nơi lưu bền vững phù hợp, cập nhật metadata theo thứ tự nhất quán.
- Có cơ chế phát hiện tệp mồ côi hoặc tham chiếu thiếu ảnh sau khôi phục.
- Chỉ báo **“Đã lưu”** theo mốc đáp ứng hợp đồng của tính năng, không theo một biến @State đã đổi.

Giao dịch database đơn lẻ không tự tạo giao dịch nguyên tử cho cả hệ thống tệp.

## 13. Permission và lifecycle cũng là nguồn cập nhật trạng thái

### 13.1. Quyền có thể bị thu hồi khi app ở nền

Trên Android/iOS, người dùng có thể từ chối, giới hạn hoặc thu hồi quyền camera/ảnh. Nếu UI giữ **cameraGranted=true** qua một lần chuyển sang Settings rồi quay về, nó có thể bật nút camera sai.

| Permission state | Hành vi UI |
| --- | --- |
| Unknown/NotDetermined | Giải thích và gọi API xin quyền đúng thời điểm |
| Granted/Limited | Thực hiện trong phạm vi được cấp |
| Denied | Thông báo và cho phương án thay thế khi có |
| Restricted/Unavailable | Hiển thị giới hạn của thiết bị/chính sách |

**Permission result cần được đưa về state owner như event**, không được mặc định luôn đúng vì manifest/Info.plist đã khai báo. Khi quay lại từ Settings, kiểm tra trạng thái thực theo API.

### 13.2. Recomposition khác Activity recreation/process restart

Trong Android:

- Composable có thể recompose nhiều lần trong cùng Activity.
- Activity có thể recreate do thay đổi cấu hình.
- ViewModel thường hỗ trợ một số configuration changes nhưng không sống qua process death.
- rememberSaveable/SavedStateHandle chỉ phục vụ state UI nhỏ trong phạm vi khôi phục phù hợp.
- Room/SQLite/tệp là nơi lưu nghiệp vụ bền vững.

Trong iOS:

- SwiftUI body có thể đánh giá lại nhiều lần trong một scene.
- Scene có thể inactive/background; app có thể bị suspend/terminate.
- @State, model quan sát và @SceneStorage không tự lưu mọi dữ liệu nghiệp vụ.
- SwiftData/Core Data/SQLite/tệp giữ bản nháp đã commit; Keychain cho bí mật.

**Không dùng Activity.onDestroy hoặc applicationWillTerminate làm điểm lưu cuối đáng tin.** Khi process mới được tạo, UI phải tái dựng từ repository và ID bản ghi có ý nghĩa.

### 13.3. Cross-platform không xóa khác biệt này

Trong Flutter/React Native/Kotlin Multiplatform, cùng một màn hình có thể sử dụng logic dùng chung nhưng mỗi nền tảng vẫn có lifecycle, permission, scheduling và cơ chế rendering khác. Một cách tối ưu UI Android không tự là cách tối ưu SwiftUI. Đối với dữ liệu nghiệp vụ, nguyên tắc state owner, revision, outbox và xác nhận backend có thể chia sẻ về **thiết kế**, nhưng adapter cần kiểm thử riêng.

## 14. Ví dụ điều tra: Dashboard 300 phiếu bị giật và chọn sai

Giả sử ứng dụng có:

- **300 phiếu** đã lưu cục bộ.
- Đồng hồ cập nhật mỗi giây ở header.
- Bộ lọc/tìm kiếm và sắp xếp danh sách.
- Checkbox chọn phiếu.
- Badge Pending và nút đồng bộ.

Nhóm thấy ba vấn đề: gõ lọc bị khựng; sort xong checkbox chuyển sang phiếu khác; khi request refresh về chậm, Pending tạm chuyển 0 rồi trở lại.

### 14.1. Phân tích từng triệu chứng

| Triệu chứng | Giả thuyết | Bằng chứng cần thu | Biện pháp |
| --- | --- | --- | --- |
| Gõ một ký tự thì UI khựng | Lọc/sort 300 item trên main thread mỗi lần body đánh giá | Profiler cho thấy thời gian ở filter/sort | Tách phạm vi quan sát, debounce/caching hoặc chuyển tính toán |
| Checkbox chuyển phiếu khi sort | selectedIndex hoặc key theo index | Log selectedId trước/sau sort | Chọn theo stable draft ID |
| Pending thoáng về 0 | Refresh xóa local state trước response hoặc request cũ ghi đè | Event/revision DB/API cho thấy thứ tự | Tách content/cache khỏi refresh status, kiểm soát kết quả cũ |

### 14.2. Trước và sau ở mức tổ chức state

**Trước**:

~~~text
DashboardState:
  clockTime
  rows
  selectedIndex
  isLoading
  isError
  isEmpty
  pendingCount

Trong render:
  sort rows
  filter rows
  nếu pendingCount > 0:
    enqueueUpload()
~~~

**Sau**:

~~~text
ClockSection:
  chỉ đọc clockTime

ListState:
  rowsSnapshot
  query
  sortOrder
  selectedDraftId
  contentState
  refreshStatus

SyncState:
  pendingCount lấy từ outbox
  syncStatus gắn với revision/backend

Event handlers:
  FilterChanged -> cập nhật query hợp lệ
  SelectDraft -> cập nhật selectedDraftId
  SubmitClicked -> ghi outbox và điều phối công việc

Render:
  mô tả UI từ snapshot
  không gửi request
  item có key theo draftId
~~~

Mô hình sau không bảo đảm tự động nhanh hơn trong mọi môi trường; nó cung cấp **ranh giới đúng để đo và sửa**.

### 14.3. Bảng đo trước/sau (không điền số tưởng tượng)

| Chỉ số | Trước | Sau | Điều kiện |
| --- | --- | --- | --- |
| Thời gian lọc khi gõ một ký tự | Đo thực tế | Đo thực tế | Cùng dữ liệu/thiết bị |
| Frame jank khi cuộn | Đo thực tế | Đo thực tế | Cùng build type |
| DB query phát sinh từ một thao tác | Đếm trace | Đếm trace | Không dùng log quá dày |
| Lần enqueue cho một SubmitClicked | Đếm | Đếm | Một ý định, retry có hợp đồng |
| Sai ID sau sort | Có/không | Có/không | Test với ID ổn định |
| State cũ ghi đè state mới | Có/không | Có/không | Fake response trả ngược thứ tự |

Tối ưu được coi có ý nghĩa khi **tính đúng không suy giảm** và phép đo có thể lặp lại.

## 15. Kiểm thử state inconsistency và hiệu năng

### 15.1. Test reducer/logic thuần

~~~text
Given:
  notes="A", editRevision=4, savedRevision=4

When:
  NotesChanged("AB")

Expect:
  editRevision=5
  savePhase=Dirty

When:
  SaveSucceeded(revision=4) đến muộn

Expect:
  KHÔNG đánh dấu revision 5 là Saved
~~~

Test tương tự với tìm kiếm:

~~~text
1. Search("AB") -> giữ request A
2. Search("ABC") -> giữ request B
3. Trả B -> hiển thị ABC
4. Trả A -> vẫn hiển thị ABC
5. Lỗi A đến muộn -> không hiện lỗi cho ABC
~~~

### 15.2. Ma trận test tích hợp và UI

| ID | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| CONS-01 | Gõ ký tự rồi đợi save | TextField và model nhất quán, Saved chỉ sau commit |
| CONS-02 | Edit tiếp khi Saving | SaveSucceeded cũ không đánh dấu bản sửa mới là Saved |
| CONS-03 | Lỗi ghi do thiếu dung lượng | SaveFailed hiển thị, giữ dữ liệu đang nhập |
| CONS-04 | Request tìm kiếm trả lệch thứ tự | Query mới không bị kết quả/lỗi cũ ghi đè |
| CONS-05 | Sort/filter danh sách | Selection và state hàng bám theo stable ID |
| CONS-06 | Refresh lỗi khi còn cache | UI theo chính sách giữ cache/lỗi đã thiết kế |
| CONS-07 | Camera permission bị thu hồi | UI cập nhật theo quyền thật, không crash |
| CONS-08 | Android Activity recreate | Trạng thái UI nhỏ được khôi phục đúng hợp đồng |
| CONS-09 | iOS scene thay đổi | Không tạo yêu cầu lưu/gửi lặp vô ý |
| CONS-10 | Process bị kết thúc rồi mở lại | Phiếu đã commit/ảnh còn trong repository |
| CONS-11 | Server nhận phiếu nhưng phản hồi thất lạc | Outbox/idempotency không tạo phiếu trùng |
| CONS-12 | Header clock thay đổi | Không tạo DB query/upload không cần thiết |
| CONS-13 | Danh sách lớn + nhập filter | Đo frame timing/CPU, không lỗi tính đúng |
| CONS-14 | Đổi ngôn ngữ, dark mode, cỡ chữ | UI thay đổi hợp lệ; không bị ép skip |

### 15.3. Performance test không thay correctness test

Một thay đổi có thể làm số lần recomposition thấp đi nhưng **bỏ qua cập nhật quyền camera**. Vì thế, mỗi tối ưu phải vượt qua:

- Test **tính đúng**: invariant, revision, race, permission, lifecycle và dữ liệu offline.
- Test **hiệu năng**: frame timing, main-thread work, request thừa, DB query và CPU trên môi trường phù hợp.

Không dùng sleep cố định để “đợi kết quả” trong mọi UI test; nếu có thể, fake repository để điều khiển thời điểm trả success/error và đợi **state cụ thể** qua công cụ kiểm thử của framework.

## 16. Những sai lầm phổ biến

**“Composable được gọi lại là bug.”** Sai. Recomposition là hoạt động bình thường; cần đo chi phí thực.

**“SwiftUI body gọi nhiều nghĩa là GPU redraw toàn màn hình.”** Sai. Body evaluation khác layout/draw.

**“Tách View là luôn nhanh hơn.”** Không chắc. Phạm vi state, tham số và công việc thực mới quyết định.

**“Thêm remember cho mọi phép tính.”** Không phù hợp. Cache key thiếu dependency có thể khiến UI stale.

**“derivedStateOf nên dùng cho mọi Boolean.”** Sai. Có chi phí và chỉ có lợi khi kiểu thay đổi phù hợp.

**“Gắn @Immutable thì UI sẽ đúng và nhanh.”** Sai. Đó là hợp đồng stability; mutate ngầm có thể làm skip sai.

**“MutableList trong StateFlow có thể sửa tại chỗ.”** Không đáng tin. Equality có thể không phát snapshot mới.

**“Dùng index làm key là ổn khi danh sách sort.”** Sai. State/selection có thể bám theo vị trí.

**“Đặt UUID mới trong .id để SwiftUI refresh.”** Có thể reset state và effect, gây thêm việc.

**“@ObservedObject tự sở hữu model mới trong View.”** Cần phân biệt object owner với observer; lựa chọn sai có thể tạo lại model và request.

**“Chỉ cần nhiều Boolean isSaving/isSaved/isError.”** Sai nếu các tổ hợp mâu thuẫn không được loại trừ.

**“Cancel request đồng nghĩa server chưa xử lý.”** Sai. Với ghi dữ liệu cần idempotency/đối soát.

**“LaunchedEffect hoặc .task chỉ chạy đúng một lần.”** Sai; identity/key/lifecycle có thể khiến chạy lại.

**“Có kết nối mạng là đã Synced.”** Sai. Cần xác nhận nghiệp vụ từ backend.

**“Để giảm render, bỏ theo dõi permission.”** Sai. Làm UI cũ và có thể tạo lỗi bảo mật.

**“Chỉ đo tốc độ cuộn là đủ.”** Không đủ. Cần kiểm thử dữ liệu, state, lifecycle và offline.

## 17. Quy trình khắc phục và checklist trước khi merge

1. **Định nghĩa chính xác triệu chứng.** Ví dụ “khi sort, checkbox chuyển từ draft B sang A”.
2. **Phân loại correctness/performance**; ưu tiên tính đúng nếu dữ liệu sai.
3. **Vẽ luồng state** từ API/DB đến repository, ViewModel/model và UI; xác định owner.
4. **Ghi snapshot/revision/event** để tái hiện mà không lộ thông tin người dùng.
5. **Đo trên công cụ phù hợp** trước khi tối ưu render.
6. **Xác định nguyên nhân:** state bị mutate, equality sai, request stale, effect trong body, key/index không ổn định, I/O ở main thread.
7. **Sửa nguyên nhân gốc**, không chỉ thêm thủ thuật ép UI refresh.
8. **Viết test regression** cho lỗi và các đường lifecycle liên quan.
9. **Đo lại cùng điều kiện**, xác nhận không mất cập nhật hợp lệ.
10. **Kiểm tra quyền, offline và background** để chắc rằng không phát sinh trạng thái sai.

### Checklist

- [ ] Phân biệt recomposition/body evaluation với layout/draw và tác vụ ngoài UI.
- [ ] Không tối ưu chỉ dựa trên số dòng log.
- [ ] Mỗi giá trị có state owner và nguồn sự thật rõ ràng.
- [ ] Observable collection cập nhật đúng cách, không mutate ngầm.
- [ ] Equality/stability không bỏ qua dữ liệu quan trọng.
- [ ] Item có ID bền, không gắn selection vào index khi có sort/filter.
- [ ] Không có API/network/database side effect vô điều kiện trong render.
- [ ] Request trả muộn không ghi đè ý định mới.
- [ ] Saved/Synced được chứng minh bằng commit/ack và revision.
- [ ] Permission phản ánh trạng thái hệ thống hiện tại.
- [ ] App khôi phục dữ liệu đã commit sau process restart.
- [ ] Có kiểm thử correctness và số đo hiệu năng với môi trường tái hiện được.

## 18. Bài tập thực hành

### Bài 1 — Có cần giảm recomposition?

Một header Compose hiển thị đồng hồ đổi mỗi giây. Layout Inspector cho thấy recomposition count tăng nhưng UI vẫn mượt và không phát sinh I/O thừa. Bạn có cần tối ưu không? Những chỉ số nào nên xem trước khi quyết định?

### Bài 2 — Mutation không được quan sát

ViewModel giữ MutableStateFlow(ListUiState(rows)) và sửa một MutableList tại chỗ rồi gán lại state với cùng danh sách. Vì sao UI có thể không thấy phiếu mới? Viết hướng thay đổi state bằng immutable snapshot.

### Bài 3 — Selection theo index

Ban đầu:

~~~text
0: Phiếu A
1: Phiếu B (đang chọn)
2: Phiếu C
~~~

Sau sort:

~~~text
0: Phiếu C
1: Phiếu A
2: Phiếu B
~~~

Nếu selectedIndex=1, UI sẽ chọn phiếu nào? Hãy sửa bằng ID và đề xuất test.

### Bài 4 — derivedStateOf

So sánh việc tính **notes.isNotBlank()** với việc xác định **firstVisibleItemIndex > 0** khi danh sách cuộn liên tục. Trường hợp nào phù hợp với derivedStateOf? Vì sao không dùng cho mọi state?

### Bài 5 — Request về sai thứ tự

Người dùng tìm “AB”, rồi “ABC”. Request ABC trả thành công trước; lỗi AB về sau. Hãy dùng generation ID/cancellation để giữ đúng kết quả và không hiển thị lỗi sai.

### Bài 6 — LocalSaved và Synced

Phiếu revision 9 đã được lưu local, còn outbox Pending. Backend mới xác nhận revision 8. UI có thể hiển thị Synced không? Những trường revision/operation ID nào cần lưu?

### Bài 7 — SwiftUI ownership

Một View tạo mới model có network request trong init bằng @ObservedObject, khiến form reset khi View được tạo lại. Phân biệt @StateObject và @ObservedObject và xác định nơi sở hữu model.

### Bài 8 — Side effect trong body

Composable thấy syncStatus=Pending rồi gọi enqueueUpload trong body. Theme và đồng hồ đổi khiến yêu cầu lặp. Hãy thiết kế event SubmitClicked, outbox, coordinator và retry có hợp đồng.

### Bài 9 — Điều tra danh sách chậm

Danh sách 500 item bị giật khi nhập filter. Hãy mô tả cách tái hiện, công cụ đo cho Android và iOS, ba nguyên nhân có thể không phụ thuộc số lần body được đánh giá và cách đối chiếu trước/sau.

### Bài 10 — Thiết kế ma trận test

Ứng dụng có camera permission, bản nháp offline, lưu lỗi do thiếu dung lượng, request cũ trả muộn và process restart. Đề xuất ít nhất sáu test; phân loại reducer/unit, UI integration và thiết bị thật.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Cập nhật header là hợp lệ. Chỉ tối ưu khi có chi phí đã đo; xem frame timing, CPU, phạm vi recomposition và I/O ngoài ý định.

**Bài 2:** Mutation cùng object có thể khiến StateFlow equality-based conflation bỏ qua phát state. Dùng update với rows mới, ví dụ previous.copy(rows = previous.rows + row), hoặc collection observable đúng hợp đồng.

**Bài 3:** selectedIndex=1 sẽ chỉ A sau sort, sai B. Dùng selectedDraftId="B", key theo ID; test sort/chèn/xóa vẫn giữ B.

**Bài 4:** isBlank rẻ, tính trực tiếp; trạng thái cuộn đổi rất thường xuyên còn Boolean qua item đầu thay đổi ít hơn, derivedStateOf có thể hữu ích. Đo trước.

**Bài 5:** Generation mới vô hiệu hóa kết quả/lỗi của request cũ. Test cả response cũ và lỗi cũ đến sau request mới.

**Bài 6:** Chưa thể Synced(9); cần LocalSaved(9) + PendingSync, lưu ID thao tác bền vững và chỉ Synced khi backend xác nhận revision 9.

**Bài 7:** Owner ObservableObject dùng StateObject theo lifetime identity phù hợp; child quan sát qua ObservedObject. Side effect phải được tổ chức để không tạo request ngoài ý định khi View mới được tạo.

**Bài 8:** Body chỉ render; SubmitClicked gọi use case ghi outbox và scheduler theo hợp đồng. Operation ID và backend idempotency xử lý retry; UI recomposition không tự enqueue.

**Bài 9:** Kiểm tra filter/sort ở main thread, decode ảnh, DB query mỗi ký tự, identity và observer rộng; dùng Layout Inspector/profiler/Perfetto hoặc Instruments/Time Profiler, đo cùng build/device/dữ liệu.

**Bài 10:** Unit cho invariant và generation; UI cho SaveFailed, camera denied, danh sách sort; integration/device cho camera thật, dữ liệu qua process death, server timeout và idempotency.

</details>

## Tổng kết

**Cập nhật giao diện thừa** và **trạng thái không nhất quán** là hai vấn đề khác nhau. Trong Compose, recomposition không đồng nghĩa vẽ lại toàn màn hình; trong SwiftUI, body evaluation không đồng nghĩa mọi pixel thay đổi. Cần **đo công việc thực** trước khi tối ưu. Với tính đúng đắn, hãy xác định **nguồn sự thật**, dùng snapshot observable, giữ identity ổn định, kiểm soát kết quả bất đồng bộ bằng ID/revision và không chạy tác vụ nghiệp vụ tùy tiện trong render. Khi ứng dụng Android/iOS sử dụng quyền, lưu trữ ngoại tuyến và tác vụ nền, những invariant như **“Saved sau local commit”** và **“Synced sau xác nhận backend”** phải còn đúng qua thay đổi Activity/scene và process death. Mục tiêu cuối là giao diện **đúng dữ liệu, phản hồi mượt và nhất quán trong mọi điều kiện thiết bị**, không phải giảm một bộ đếm render bằng mọi giá.
