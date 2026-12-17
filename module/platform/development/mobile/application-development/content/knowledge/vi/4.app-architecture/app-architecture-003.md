# Thiết kế state, event và side effect rõ trách nhiệm

## 1. Mục tiêu của việc phân định trách nhiệm

Một ứng dụng di động hiếm khi chỉ thực hiện một thao tác đồng bộ: màn hình gọi API, nhận phản hồi, chờ người dùng cấp quyền, lưu dữ liệu cục bộ, đồng bộ ở nền hoặc bị hệ điều hành đưa ra khỏi bộ nhớ. Nếu các thao tác này được viết lẫn vào mã giao diện, kết quả dễ là màn hình loading không kết thúc, gửi trùng yêu cầu, thông báo thành công quá sớm và mất dữ liệu khi ứng dụng khởi động lại.

Trong chương **Kiến trúc ứng dụng** của module **MOBILE_APPLICATION_DEVELOPMENT**, thiết kế ba khái niệm **state**, **event** và **side effect** là nền tảng để xây dựng ứng dụng Android/iOS có vòng đời rõ ràng, kiểm thử được, xử lý đúng quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền. Nguyên tắc này dùng được với SDK gốc (Kotlin/Swift), Flutter, React Native hoặc kiến trúc chia sẻ logic như Kotlin Multiplatform. Cú pháp và thư viện có thể thay đổi; cách phân chia trách nhiệm vẫn cần nhất quán.

Sau bài học, người học có thể:

- Giải thích state là gì, event ghi nhận điều gì, side effect làm gì và xác định chủ sở hữu của mỗi phần.
- Thiết kế luồng dữ liệu một chiều: sự kiện → xử lý logic → trạng thái mới → giao diện được cập nhật, đồng thời kích hoạt I/O đúng chỗ.
- Viết một reducer thuần và một lớp thực thi side effect có kết quả quay lại dưới dạng event.
- Xử lý các tình huống quan trọng trên di động: ứng dụng chuyển nền, kết quả bất đồng bộ đến trễ, quyền bị từ chối, đồng bộ offline và gửi trùng.
- Lập ma trận kiểm thử bao gồm trạng thái, sự kiện, side effect và các bất biến nghiệp vụ.

## 2. Ba khái niệm khác nhau ở điểm nào?

| Thành phần | Câu hỏi cần trả lời | Ví dụ màn hình gửi biên bản | Đặc điểm |
| --- | --- | --- | --- |
| **State** | “Hệ thống/màn hình đang ở tình trạng nào?” | Ghi chú hiện tại, biên bản đang lưu, còn chờ đồng bộ, thông báo lỗi | Là ảnh chụp tình trạng tại một thời điểm; giao diện có thể được vẽ lại từ state |
| **Event** | “Điều gì vừa xảy ra?” | Người dùng bấm Gửi, kho dữ liệu báo đã lưu, server xác nhận, quyền bị thu hồi | Là sự kiện đã xảy ra; có tên và dữ liệu đi kèm để xử lý |
| **Side effect** | “Cần tương tác gì với thế giới bên ngoài hoặc làm việc không thuần?” | Ghi SQLite, gọi HTTP, yêu cầu quyền camera, đăng ký job nền | Có tác động/đọc trạng thái bên ngoài reducer; thường bất đồng bộ, có thể thất bại |

Một sự kiện **“Gửi được nhấn”** không bảo đảm biên bản đã được gửi. Nó chỉ là đầu vào để hệ thống quyết định thử ghi dữ liệu và khởi động quá trình gửi. Một kết quả từ side effect như **“Máy chủ đã xác nhận”** mới là bằng chứng để chuyển sang state **đã đồng bộ**.

Phân biệt các lớp state thường gặp:

- **UI state:** dữ liệu và trạng thái vừa đủ để vẽ màn hình; ví dụ danh sách đơn, bộ lọc, có đang refresh không và cảnh báo lỗi.
- **Domain state:** tình trạng nghiệp vụ có ý nghĩa lâu dài; ví dụ đơn được giao, biên bản chờ duyệt, lệnh đang chờ đồng bộ.
- **Persisted state:** dữ liệu thực sự lưu trên thiết bị hoặc server; phải tồn tại qua việc app bị đóng nếu nghiệp vụ yêu cầu.
- **Ephemeral UI state:** chi tiết tạm thời như focus của một ô nhập, vị trí cuộn, bảng chọn đang mở; chỉ lưu bền vững nếu cần khôi phục trải nghiệm.

UI state **không phải** bản sao toàn bộ cơ sở dữ liệu; nó là mô hình trình bày được dẫn xuất từ domain/repository và tương tác của người dùng. Một thông điệp lỗi chỉ để hiển thị không nên trở thành nguồn xác định sự thành công của giao dịch.

## 3. Quy tắc luồng dữ liệu một chiều

Một kiến trúc dễ kiểm soát thường có các vai trò sau:

1. **View / UI:** hiển thị state hiện có, chuyển thao tác thành event; không tự ghi database hoặc tự quyết định một giao dịch đã hoàn tất.
2. **Store / ViewModel / Presenter:** nhận event, phối hợp logic, quản lý state của màn hình và vòng đời quan sát.
3. **Reducer hoặc hàm chuyển trạng thái:** từ state cũ và event trả về state mới, có thể kèm yêu cầu side effect; không gọi I/O trực tiếp.
4. **Effect handler / use case / repository:** thực thi tác vụ bên ngoài như API, DB, quyền, hệ thống tệp hoặc lập lịch nền.
5. **Nguồn dữ liệu đáng tin:** local database, server hoặc trạng thái hệ thống có thẩm quyền; thay đổi được phản ánh lại thành event/luồng dữ liệu cho UI.

~~~mermaid
flowchart TD
    U[Người dùng và vòng đời hệ điều hành] --> V[View: hiển thị State, phát Event]
    V --> E[Event / Intent]
    E --> R[Store + reducer: quyết định State và Command]
    R --> S[State mới]
    S --> V
    R --> C[Effect command]
    C --> H[Effect handler / use case]
    H --> D[Repository, mạng, DB, SDK thiết bị, tác vụ nền]
    D --> O[Kết quả, quan sát dữ liệu hoặc lỗi]
    O --> E
~~~

**Tính một chiều** nằm ở quan hệ phụ thuộc và cập nhật: giao diện đọc state, gửi event; tác vụ I/O trả lại kết quả có thể xử lý. Nó không buộc mọi lớp phải đặt tên “Reducer” hoặc phải dùng một thư viện cụ thể. MVVM, MVI, Redux-like Store, Bloc/Cubit đều có thể tổ chức theo tinh thần này nếu trách nhiệm và nguồn dữ liệu rõ ràng.

Một quy ước thực tế: **UI không ra quyết định nghiệp vụ chỉ từ callback một lần của API**. Phản hồi có thể đến muộn, bị lặp hoặc mất; store/repository cần quyết định cách đưa kết quả đó vào trạng thái hiện tại.

## 4. Thiết kế state có thể hiểu, bất biến và khôi phục

### 4.1. State phải đủ để dựng lại phần giao diện

Ví dụ màn hình “Đơn được phân công” có thể cần:

| Field trong UI state | Ý nghĩa | Cần lưu lâu dài? |
| --- | --- | --- |
| `orders` | Danh sách đang hiển thị | Thường dẫn xuất từ repository; cache có thể nằm trong DB |
| `query` / `filter` | Tìm kiếm và bộ lọc đang chọn | Tùy trải nghiệm; có thể lưu vào saved state |
| `initialLoad` | Có đang tải lần đầu không | Thường là trạng thái tạm; phải kiểm tra dữ liệu khi mở lại |
| `isRefreshing` | Có đang làm mới dữ liệu hiện có không | Tạm thời; không nên khôi phục vô hạn sau restart |
| `refreshError` | Lỗi lần cập nhật gần nhất | Thường tạm; phải cập nhật theo tác vụ hiện hành |
| `lastUpdatedAt` | Thời điểm dữ liệu thực sự được cập nhật | Nên dẫn xuất từ metadata của dữ liệu đã lưu |
| `canCreateOrder` | Người dùng có quyền tạo đơn? | Dẫn xuất từ chính sách quyền, không tin vào cờ UI làm căn cứ bảo mật |

Hai khía cạnh **nội dung đã có** và **yêu cầu đang diễn ra** có thể cùng đúng. Nếu danh sách có dữ liệu cũ và đang refresh, không cần thay cả màn hình bằng spinner. Nếu refresh lỗi nhưng có cache, hiển thị dữ liệu cùng cảnh báo “Chưa cập nhật được”.

### 4.2. Tránh các tổ hợp cờ không hợp lệ

Đối tượng gồm `isLoading`, `isSuccess`, `isError`, `isEmpty` có thể cùng đúng nếu không đặt quy tắc. Một **kiểu dữ liệu đại số** như sealed class/enum với dữ liệu đi kèm giúp mô tả các trạng thái loại trừ nhau. Với những thuộc tính trực giao (ví dụ có danh sách cũ **và** đang làm mới), kết hợp chúng một cách có chủ đích:

~~~kotlin
sealed interface InitialLoad {
    data object NotStarted : InitialLoad
    data object Loading : InitialLoad
    data object Complete : InitialLoad
    data class Failed(val reason: String) : InitialLoad
}

data class OrdersUiState(
    val orders: List<OrderSummary> = emptyList(),
    val filter: String = "",
    val initialLoad: InitialLoad = InitialLoad.NotStarted,
    val isRefreshing: Boolean = false,
    val refreshMessage: String? = null
)

data class OrderSummary(val id: String, val title: String)
~~~

Đây là một ví dụ mô hình; hệ thống thực nên thống nhất bất biến như: **`isRefreshing` chỉ có ý nghĩa khi đang hiển thị nội dung có thể refresh**, và lý do lỗi tải lần đầu không được dùng để thông báo danh sách “thực sự rỗng”.

**State nên bất biến theo mỗi lần cập nhật.** Khi xảy ra event, tạo state mới (ví dụ Kotlin `copy(...)`) giúp việc render, so sánh, log và test dễ dự đoán hơn. Dữ liệu tham chiếu chứa tập hợp có thể bị sửa từ nơi khác cần được quản lý cẩn thận; chỉ khai báo `val` bên ngoài chưa đủ bảo đảm mọi đối tượng con đều bất biến.

### 4.3. Xác định “single source of truth”

Mỗi dữ kiện nghiệp vụ quan trọng cần một nơi đáng tin để truy xuất:

- Danh sách dữ liệu offline và trạng thái gửi: repository/DB là nguồn khôi phục.
- Kết quả thanh toán: hệ thống thanh toán/backend, không phải giá trị biến `paymentSucceeded` trên UI.
- Quyền truy cập camera/vị trí: trạng thái thực tế do hệ điều hành cung cấp, không phải lựa chọn “Đã cấp quyền” được lưu từ phiên trước.
- Vị trí thanh tab đang mở: UI state hoặc saved state có thể là nguồn phù hợp.

Khi thông tin đến từ nhiều nguồn, hãy quy định nơi nào có thẩm quyền và cách hòa giải sau khi app hoạt động trở lại.

## 5. Thiết kế event rõ nguồn phát, ý nghĩa và dữ liệu

### 5.1. Phân loại event

| Loại | Nguồn phát | Ví dụ tên event | Lưu ý |
| --- | --- | --- | --- |
| **User intent** | Giao diện | `SearchChanged(query)`, `SubmitPressed(operationId)` | Mô tả điều người dùng yêu cầu, không ngầm khẳng định thành công |
| **Effect result** | Repository/handler | `DraftCommitted(id)`, `SyncFailed(id, reason)` | Chứa thông tin để đối chiếu tác vụ tương ứng |
| **System/lifecycle** | App/OS/SDK | `AppResumed`, `PermissionChanged`, `ConnectionChanged` | Cần xác minh trạng thái hệ thống hiện tại khi sử dụng |
| **Domain update** | Luồng dữ liệu/cập nhật backend | `OrderChanged(order)`, `OutboxStatusChanged(id, status)` | Giúp state của UI theo sát nguồn dữ liệu có thẩm quyền |

Không nên đặt event tên `DoHttpRequest` hoặc `SaveToDatabase` nếu đó là **lệnh thực thi**. Event là thông báo một việc đã xảy ra hoặc một yêu cầu người dùng vừa đưa ra; quyết định thực thi nằm ở logic xử lý và command.

### 5.2. Nội dung event đủ để tránh nhầm lẫn

Một event thường cần ID bản ghi, ID thao tác hoặc request token. Ví dụ người dùng đổi bộ lọc rất nhanh:

1. `SearchChanged("A")` khiến app gửi request R1.
2. `SearchChanged("AB")` khiến app gửi request R2.
3. R2 trả về trước; UI hiển thị kết quả “AB”.
4. R1 trả về muộn; nếu không so khớp request/query hiện hành, kết quả “A” có thể ghi đè UI.

Có thể hủy request cũ khi thích hợp, dùng phiên bản yêu cầu, hoặc bỏ qua kết quả đã lỗi thời. **Hủy request không thay thế cơ chế kiểm tra phiên bản**, vì hủy có thể không ngăn phản hồi hoặc side effect đã được máy chủ xử lý.

Với event từ thiết bị như vị trí hoặc BLE, cần nhận diện đơn vị đo, thời điểm thu thập, quyền truy cập và nguồn dữ liệu; không xem một giá trị cảm biến cũ như giá trị mới chỉ vì callback vừa được kích hoạt.

### 5.3. Đừng biến event thành nơi chứa logic tùy tiện

Event cần đơn giản, có thể được ghi log ở mức an toàn và kiểm thử. Đừng đưa callback UI, tham chiếu Activity/ViewController, đối tượng context không có vòng đời phù hợp hoặc thông tin bí mật vào event lưu bền vững. Logic kiểm tra đầu vào, quyền nghiệp vụ và chuyển trạng thái thuộc lớp xử lý phù hợp, không nằm rải rác ở từng nút bấm.

## 6. Side effect: mọi thứ tương tác với bên ngoài logic thuần

**Side effect** ở đây bao gồm truy cập mạng, CSDL, tệp, sensor/SDK, quyền hệ điều hành, đồng hồ, tạo ID ngẫu nhiên, lịch nền, analytics, điều hướng hoặc gửi tín hiệu hiển thị không bền vững. Không phải side effect nào cũng chậm, nhưng nó làm cho một hàm không còn phụ thuộc chỉ vào đầu vào khai báo.

| Tác vụ | Lớp nên sở hữu | Kết quả đưa về luồng trạng thái |
| --- | --- | --- |
| HTTP lấy đơn hàng | Repository/network client | Danh sách mới, lỗi hoặc trạng thái cache |
| Lưu bản nháp và outbox | Use case + local repository | Lưu thành công/thất bại với operation ID |
| Đồng bộ ở nền | Outbox worker + bộ lập lịch OS | Trạng thái đồng bộ được ghi vào DB và phát cho người quan sát |
| Xin quyền camera | Bộ điều phối SDK/quyền gần với UI | Quyền được cấp/từ chối/hạn chế, sau đó mới mở camera |
| Đọc cảm biến | Adapter cho API native | Dữ liệu có timestamp hoặc mã lỗi/không khả dụng |
| Điều hướng màn hình | Navigation coordinator / UI | Route state hoặc tín hiệu điều hướng theo hợp đồng xác định |
| Gửi analytics | Adapter quan sát | Không thay đổi tính đúng sai nghiệp vụ nếu analytics thất bại |

**Tách “quyết định làm gì” khỏi “thực thi như thế nào”.** Một reducer có thể sinh command `CommitDraftToOutbox`; handler mới biết SQLite, Room, Core Data hoặc thư viện lưu trữ nào đang dùng. Khi I/O xong, handler phát event `DraftCommitted` hoặc lỗi phù hợp.

Cần phân biệt thêm:

- **Business effect:** ghi dữ liệu, gửi yêu cầu, thay đổi quyền truy cập hoặc lưu transaction; có thể cần độ bền và idempotency.
- **UI effect ngắn hạn:** rung, snackbar, haptic feedback hoặc điều hướng; thường gắn với lifecycle của màn hình.
- **External system observation:** theo dõi thay đổi DB, Bluetooth, trạng thái cấp quyền; nên được chuyển thành dữ liệu quan sát hoặc event có kiểm soát.

Không nên ép mọi side effect vào một hàng đợi duy nhất: công việc ghi dữ liệu cần độ tin cậy khác một thông báo “Đã sao chép”.

## 7. Ví dụ Kotlin: reducer thuần điều phối việc lưu và đồng bộ

Giả sử một nhân viên giao hàng nhập ghi chú và bấm “Gửi biên bản”. Ứng dụng phải lưu bản ghi vào hàng đợi bền vững khi offline, sau đó đồng bộ khi có điều kiện. Ta đặt các mốc riêng:

- **Persisting:** đang thử lưu tại thiết bị.
- **PendingSync:** đã lưu bền vững vào outbox; server chưa xác nhận.
- **Syncing:** đang thực sự gửi từ outbox.
- **Confirmed:** server xác nhận xử lý biên bản.
- **LocalSaveError / SyncError:** lỗi trước hoặc sau mốc đã lưu bền vững.

Ví dụ sau tập trung vào **hàm chuyển trạng thái thuần**. Phần thực thi command, sinh operation ID và repository được triển khai ngoài reducer.

~~~kotlin
enum class SubmitStatus {
    Ready, Persisting, PendingSync, Syncing,
    Confirmed, LocalSaveError, SyncError
}

data class ReportState(
    val note: String = "",
    val status: SubmitStatus = SubmitStatus.Ready,
    val operationId: String? = null,
    val message: String? = null
)

sealed interface ReportEvent {
    data class NoteChanged(val value: String) : ReportEvent
    data class SubmitPressed(val operationId: String) : ReportEvent
    data class OutboxCommitted(val operationId: String) : ReportEvent
    data class LocalCommitFailed(
        val operationId: String, val reason: String
    ) : ReportEvent
    data class SyncStarted(val operationId: String) : ReportEvent
    data class SyncConfirmed(
        val operationId: String, val serverRef: String
    ) : ReportEvent
    data class SyncFailed(
        val operationId: String, val reason: String
    ) : ReportEvent
    data class RetrySyncPressed(val operationId: String) : ReportEvent
}

sealed interface ReportCommand {
    data class CommitToOutbox(
        val operationId: String, val note: String
    ) : ReportCommand

    data class RequestSync(val operationId: String) : ReportCommand
}

data class Transition(
    val state: ReportState,
    val commands: List<ReportCommand> = emptyList()
)

fun reduce(state: ReportState, event: ReportEvent): Transition {
    fun unchanged() = Transition(state)

    return when (event) {
        is ReportEvent.NoteChanged -> {
            if (state.status == SubmitStatus.Ready ||
                state.status == SubmitStatus.LocalSaveError
            ) Transition(state.copy(note = event.value))
            else unchanged()
        }

        is ReportEvent.SubmitPressed -> {
            val editable = state.status == SubmitStatus.Ready ||
                state.status == SubmitStatus.LocalSaveError
            if (!editable || state.note.isBlank()) unchanged()
            else Transition(
                state.copy(
                    status = SubmitStatus.Persisting,
                    operationId = event.operationId,
                    message = "Đang lưu trên thiết bị"
                ),
                listOf(ReportCommand.CommitToOutbox(
                    operationId = event.operationId,
                    note = state.note
                ))
            )
        }

        is ReportEvent.OutboxCommitted -> {
            if (state.operationId != event.operationId ||
                state.status != SubmitStatus.Persisting
            ) unchanged()
            else Transition(
                state.copy(
                    status = SubmitStatus.PendingSync,
                    message = "Đã lưu trên thiết bị, chờ đồng bộ"
                ),
                listOf(ReportCommand.RequestSync(event.operationId))
            )
        }

        is ReportEvent.LocalCommitFailed -> {
            if (state.operationId != event.operationId ||
                state.status != SubmitStatus.Persisting
            ) unchanged()
            else Transition(state.copy(
                status = SubmitStatus.LocalSaveError,
                message = "Chưa lưu được biên bản trên thiết bị"
            ))
        }

        is ReportEvent.SyncStarted -> {
            val canStart = state.status == SubmitStatus.PendingSync ||
                state.status == SubmitStatus.SyncError
            if (state.operationId != event.operationId || !canStart)
                unchanged()
            else Transition(state.copy(
                status = SubmitStatus.Syncing,
                message = "Đang đồng bộ biên bản"
            ))
        }

        is ReportEvent.SyncConfirmed -> {
            val awaiting = state.status == SubmitStatus.PendingSync ||
                state.status == SubmitStatus.Syncing ||
                state.status == SubmitStatus.SyncError
            if (state.operationId != event.operationId || !awaiting)
                unchanged()
            else Transition(state.copy(
                status = SubmitStatus.Confirmed,
                message = "Đã gửi; mã xác nhận: " + event.serverRef
            ))
        }

        is ReportEvent.SyncFailed -> {
            val awaiting = state.status == SubmitStatus.PendingSync ||
                state.status == SubmitStatus.Syncing
            if (state.operationId != event.operationId || !awaiting)
                unchanged()
            else Transition(state.copy(
                status = SubmitStatus.SyncError,
                message = "Chưa đồng bộ được; dữ liệu vẫn được lưu"
            ))
        }

        is ReportEvent.RetrySyncPressed -> {
            if (state.operationId != event.operationId ||
                state.status != SubmitStatus.SyncError
            ) unchanged()
            else Transition(
                state.copy(
                    status = SubmitStatus.PendingSync,
                    message = "Đang chờ thử đồng bộ lại"
                ),
                listOf(ReportCommand.RequestSync(event.operationId))
            )
        }
    }
}
~~~

### 7.1. Đọc mã theo một chuỗi sự kiện

| Sự kiện | State sau reducer | Command hoặc hành vi |
| --- | --- | --- |
| `NoteChanged("Giao tại quầy")` | Sửa ghi chú, vẫn `Ready` | Không ghi I/O |
| `SubmitPressed("op-17")` | `Persisting`, operation ID = `op-17` | `CommitToOutbox("op-17", note)` |
| `OutboxCommitted("op-17")` | `PendingSync`, hiển thị “Đã lưu trên thiết bị” | `RequestSync("op-17")` |
| `SyncStarted("op-17")` | `Syncing` | Không phát command mới |
| `SyncFailed("op-17", ...)` | `SyncError`, vẫn còn bản ghi outbox | Không tự tạo bản ghi mới |
| `RetrySyncPressed("op-17")` | `PendingSync` | Yêu cầu đồng bộ lại cùng operation ID |
| `SyncConfirmed("op-17", "BB-204")` | `Confirmed` | Hiển thị xác nhận từ server |

Nếu `SyncConfirmed("op-16", ...)` đến muộn khi giao diện đang xử lý `op-17`, reducer bỏ qua sự kiện đó ở **màn hình hiện tại**. Repository vẫn phải lưu kết quả của `op-16` vào bản ghi tương ứng; không dùng logic của một màn hình để làm rơi dữ liệu nghiệp vụ.

Nếu handler thực hiện command thất bại, nó phát event lỗi tương ứng. Nếu handler không thể xác định bản ghi đã commit hay chưa (ví dụ ứng dụng bị kill giữa chừng), không vội coi là `LocalCommitFailed` và sinh ID khác: **tra cứu trạng thái outbox theo operation ID trước**.

### 7.2. Giới hạn có chủ ý của ví dụ

Reducer trên chỉ minh họa logic của **một biên bản đang hiển thị**, không phải toàn bộ hệ thống đồng bộ. Trong ứng dụng thật, worker và repository phải ghi trạng thái transaction; UI khởi động lại bằng cách quan sát dữ liệu lưu bền vững rồi ánh xạ thành state. `RequestSync` là lời đề nghị kích hoạt worker khi điều kiện cho phép, **không bảo đảm hệ điều hành sẽ chạy ngay**. Mã ví dụ không thiết kế chính sách gửi tự động/giới hạn số lần thử lại, xác thực người dùng và xử lý xung đột; các chính sách đó thuộc lớp nghiệp vụ và repository.

## 8. Effect handler và outbox bền vững

Một trình thực thi command có thể có hình thức khái niệm sau:

~~~text
Khi nhận CommitToOutbox(operationId, note):
  1. Kiểm tra dữ liệu và quyền nghiệp vụ cần thiết.
  2. Bắt đầu transaction trên local database.
  3. Lưu biên bản với operationId duy nhất.
  4. Lưu outbox record có cùng operationId, trạng thái PENDING.
  5. Commit transaction.
  6. Chỉ sau khi commit: phát OutboxCommitted(operationId).

Khi nhận RequestSync(operationId):
  1. Báo bộ đồng bộ rằng có công việc, không chờ UI mở mãi.
  2. Worker đọc outbox chưa gửi từ database.
  3. Gửi request kèm idempotency key ổn định.
  4. Ghi lại ACK/ERROR trong database bằng transaction thích hợp.
  5. Luồng quan sát DB cập nhật giao diện nếu màn hình đang hoạt động.
~~~

**Điểm chốt:** ghi dữ liệu và outbox trong cùng transaction tránh tình trạng biên bản lưu rồi nhưng không có nhiệm vụ đồng bộ. Kể cả process chết sau bước 5 và trước khi bước 6 phát event, bản ghi vẫn có trong outbox; lần khởi chạy sau worker có thể tiếp tục. Trên server, dùng idempotency key hoặc cơ chế tương đương để thử lại không tạo giao dịch trùng.

Không nên gắn kết quả nghiệp vụ vào riêng lời hứa của một coroutine/promise đang sống trong bộ nhớ màn hình. Một số side effect phải sống dài hơn màn hình hoặc được khôi phục sau khi app bị hủy; repository và nền tảng OS là nơi thực thi phù hợp.

## 9. Xử lý vòng đời Android/iOS và tính bất đồng bộ

### 9.1. Android

Ở Android với Jetpack Compose hay giao diện truyền thống, ViewModel thường giữ UI state; UI thu thập StateFlow theo vòng đời thích hợp và gửi hành động trở lại ViewModel. Không đặt HTTP request trực tiếp trong hàm render/composable vì render có thể xảy ra nhiều lần. Với tác vụ cần chạy bền vững, cân nhắc WorkManager theo loại công việc, cùng outbox và trạng thái lưu DB.

Không suy ra WorkManager bảo đảm chạy đúng giây đã yêu cầu. Chế độ tiết kiệm pin, ràng buộc mạng, giới hạn chạy nền và phiên bản Android có thể ảnh hưởng thời điểm thực thi. Foreground Service chỉ phù hợp với loại công việc và chính sách nền tảng cho phép; không phải cách lách mọi giới hạn nền.

### 9.2. iOS

Trong iOS/SwiftUI, `Observable`/`ObservableObject` hoặc cơ chế quan sát tương đương có thể cung cấp UI state; thay đổi UI cần diễn ra trong ngữ cảnh thực thi phù hợp với hệ thống giao diện. Task gắn với view có thể bị hủy khi view biến mất; yêu cầu nghiệp vụ dài hạn nên được quản lý ở repository/actor/dịch vụ thích hợp.

BGTaskScheduler chỉ đề nghị lịch cho những loại công việc nền được hỗ trợ; iOS quyết định thời điểm thực thi, và ứng dụng có thể bị tạm dừng. Vì vậy state “đang đồng bộ” trong UI cần đến từ hoạt động thực tế hoặc quan sát dữ liệu, không suy ra từ việc gọi đăng ký background task thành công.

### 9.3. Khi màn hình quay lại

Khi app được resume hoặc mở lại:

1. Tải state cục bộ cần thiết từ nguồn lưu bền vững.
2. Đọc trạng thái phiên đăng nhập, quyền truy cập và điều kiện mạng hiện tại.
3. Quan sát DB hoặc truy vấn lại server khi cần để đối chiếu kết quả.
4. Chỉ hiển thị “Đã gửi” nếu nhận được ACK đúng operation ID; hiển thị “Chờ đồng bộ” nếu outbox còn PENDING.
5. Cập nhật UI theo trạng thái hiện tại mà không phát lại thao tác gửi chỉ vì màn hình được tạo lại.

Đừng serialize toàn bộ cờ `isLoading = true` rồi khôi phục vô điều kiện sau restart. Trạng thái loading của một request cũ không chứng minh request đó còn chạy.

## 10. Quyền thiết bị và các UI effect chỉ xảy ra một lần

Quyền camera, vị trí, Bluetooth hay micro cần tương tác với SDK. Cần tách hai việc:

- **Event yêu cầu tính năng:** người dùng bấm “Quét mã” hoặc “Gắn vị trí”.
- **Effect kiểm tra/xin quyền:** kiểm tra khả năng thiết bị và quyền hiện tại, mở UI cấp quyền đúng thời điểm phù hợp.
- **Event kết quả:** `PermissionGranted`, `PermissionDenied`, `DeviceUnavailable` hoặc mã kết quả cụ thể.
- **State tiếp theo:** hiển thị camera/định vị khi đủ điều kiện; nếu không, giải thích và cung cấp đường khắc phục phù hợp.

**Không lưu “đã cấp quyền” như chân lý vĩnh viễn.** Người dùng có thể thu hồi quyền ở phần cài đặt, hệ điều hành có thể thay đổi khả năng API, và một số loại quyền có giới hạn theo trạng thái app.

### 10.1. Snackbar, toast và điều hướng nên đặt ở đâu?

“Hiện snackbar” hoặc “đi tới màn hình chi tiết” đôi khi được gọi là **one-shot UI effect**, khác với effect I/O nghiệp vụ. Chúng không phải lúc nào cũng cần xuất hiện trong state lâu dài:

- Thông báo mang tính phụ (“Đã sao chép”) có thể phát qua kênh UI effect với ngữ nghĩa nhận một lần; nếu UI vắng mặt, việc bỏ qua đôi khi chấp nhận được.
- Thông báo **quan trọng, cần xem lại** (“Biên bản chưa lưu”, “Thanh toán chưa xác nhận”) nên được giữ trong state/dữ liệu cho đến khi người dùng có thể thấy, không dựa hoàn toàn vào snackbar có thể mất.
- Điều hướng là quyết định UI. Nếu route phải được khôi phục khi process bị kill, route/deep link nên được mô hình hóa bằng trạng thái có thể tái dựng; nếu chỉ là phản ứng tạm, có thể điều phối bằng tín hiệu giao diện.
- Dùng cơ chế xác nhận đã xử lý nếu một hiệu ứng không được lặp lại khi UI re-subscribe; không tự giả định kênh sự kiện luôn cung cấp đúng một lần giữa việc xoay máy/đổi lifecycle.

Không nhầm **event người dùng** “Nhấn mở chi tiết” với **effect điều hướng** “Thực hiện navigate”. Tầng xử lý có thể kiểm tra quyền hoặc dữ liệu trước khi tạo điều hướng.

## 11. Cạnh tranh bất đồng bộ, retry và xử lý lỗi

### 11.1. Bảo vệ state trước kết quả đến trễ

Một callback từ mạng hoặc SDK có thể trở về sau khi người dùng đổi màn hình, đổi bộ lọc hoặc thao tác khác. Dùng các cơ chế có mục đích rõ:

- **Correlation ID/request version:** kết quả chỉ cập nhật phần state còn phù hợp.
- **Cancelation:** hủy việc không còn cần thiết nếu API hỗ trợ, đồng thời vẫn kiểm tra kết quả đến muộn.
- **Serializing updates:** chuyển state theo thứ tự xác định để tránh hai event đua nhau ghi cùng một field.
- **Repository canonical data:** cập nhật lâu dài vào bản ghi đúng ID; UI hiện tại quan sát dữ liệu tương ứng thay vì biến một kết quả tới muộn thành thao tác hiện hành.

Đừng khóa mọi UI cho tất cả request; có thể đồng thời giữ danh sách cũ và làm mới. Ngược lại, khi người dùng đang gửi dữ liệu quan trọng, cần chặn hoặc hợp nhất các lần bấm lặp để không phát hai command ghi giống nhau.

### 11.2. Retry phải biết tác vụ có thể lặp an toàn không

| Tình huống | Retry hợp lý | Điều kiện an toàn |
| --- | --- | --- |
| Lấy danh sách đơn (read) | Thường có thể gọi lại | Bỏ qua phản hồi cũ, tôn trọng bộ lọc hiện hành |
| Đồng bộ biên bản từ outbox | Gửi lại cùng operation ID | Server chống trùng/idempotency, repository giữ trạng thái |
| Lưu file bị hết dung lượng | Cho sửa tình huống rồi thử lưu lại | Chỉ tạo dữ liệu khi đã xác minh giao dịch trước chưa hoàn tất |
| Đặt hàng/thanh toán | Không gửi lại mù quáng | Phải tra cứu kết quả, dùng khóa chống trùng và quy tắc nghiệp vụ |
| Quyền bị từ chối | Cho người dùng quyết định lại | Không bật liên tục hộp thoại xin quyền, tôn trọng OS và lựa chọn |

**Effect có thể thất bại, bị chạy lại hoặc hoàn thành sau khi UI không còn tồn tại.** Thiết kế event/status và lớp thực thi phải chấp nhận điều này. State machine không tự tạo tính chính xác nếu kho dữ liệu và API không có cơ chế nhất quán.

## 12. Bố trí trách nhiệm trong kiến trúc ứng dụng

Một cấu trúc tham khảo ở mức phụ thuộc:

~~~text
presentation/
  ReportScreen / ReportView          -> render UI state, phát user event
  ReportViewModel / ReportStore      -> nhận event, cập nhật state
  ReportReducer                      -> chuyển state thuần
domain/
  SubmitReportUseCase                -> quy tắc nghiệp vụ, kết quả có nghĩa
  ReportRepository (interface)       -> hợp đồng truy cập dữ liệu
data/
  LocalReportRepository              -> database, outbox, giao dịch
  RemoteReportClient                 -> API backend và idempotency
platform/
  CameraPermissionGateway            -> Android/iOS permissions
  SyncScheduler                      -> cơ chế nền của hệ điều hành
~~~

Đây là **ví dụ phân vai**, không bắt buộc số lượng folder/lớp. Một ứng dụng nhỏ có thể ít lớp hơn; điều cốt lõi là phân biệt logic chuyển trạng thái, I/O và mã render. Không thêm kiến trúc chỉ để có nhiều file.

Với Flutter, reducer/store có thể viết bằng Dart và gọi plugin thông qua adapter. Với React Native, state logic có thể nằm ở TypeScript, còn native module thực hiện tương tác SDK đặc thù. Với Kotlin Multiplatform, domain/reducer/repository interface có thể chia sẻ; các adapter Android/iOS thực thi quyền, storage và background theo nền tảng. **Khả năng chia sẻ code không loại bỏ giới hạn vòng đời và quyền của Android/iOS.**

Các quyết định cần đánh giá khi chọn giải pháp native hay đa nền tảng:

| Câu hỏi | Khi nào đặc biệt quan trọng |
| --- | --- |
| Logic state và domain có thể chia sẻ bao nhiêu? | App nhiều luồng nghiệp vụ tương tự trên hai OS |
| Side effect phụ thuộc SDK gốc đến mức nào? | BLE đặc thù, NFC, camera xử lý mức thấp, extension OS |
| Framework/plugin xử lý lifecycle và permission ra sao? | Điều hướng nhiều màn hình, tác vụ kéo dài, quyền bị thu hồi |
| Có người duy trì adapter native và kiểm thử thiết bị thật không? | Tăng version OS, thay đổi hành vi background |
| Quy tắc offline và server idempotency có được thực thi đồng nhất không? | Giao dịch có rủi ro trùng hoặc mất dữ liệu |

Đừng chọn framework chỉ từ API của state management: kiến trúc thành công còn phụ thuộc thiết kế dữ liệu bền vững, năng lực đội ngũ và nền tảng phát hành.

## 13. Tình huống xuyên suốt: gửi biên bản khi mạng chập chờn

Giả sử ứng dụng dành cho nhân viên giao hàng hỗ trợ Android và iOS; họ nhập ghi chú, chụp ảnh, gửi biên bản và có thể mất mạng. Bản ghi và ảnh cần lưu trên thiết bị trước khi đồng bộ. Mỗi biên bản có **operation ID ổn định** và endpoint backend hỗ trợ chống trùng. Đây là **giả định để luyện thiết kế**, không phải cấu hình mặc định của mọi API.

| Mốc | Event quan sát | State trên UI | Side effect / lưu trữ |
| --- | --- | --- | --- |
| 1. Nhập ghi chú | `NoteChanged` | Text mới, `Ready` | Không |
| 2. Nhấn gửi | `SubmitPressed(op-17)` | `Persisting` | Lưu biên bản + bản ghi outbox trong một transaction |
| 3. Ghi DB thành công | `OutboxCommitted(op-17)` | `PendingSync` | Đề nghị scheduler thử đồng bộ |
| 4. Mạng không sẵn sàng | Sự kiện mạng hoặc quan sát outbox | Vẫn `PendingSync` | Worker đợi điều kiện phù hợp, không mất outbox |
| 5. Có điều kiện chạy | `SyncStarted(op-17)` | `Syncing` | HTTP kèm `op-17` |
| 6. Không nhận được phản hồi | `SyncFailed(op-17)` hoặc trạng thái chưa xác định | Chưa được phép hiển thị `Confirmed` | Tra cứu kết quả, lên lịch thử lại an toàn |
| 7. Backend xác nhận | `SyncConfirmed(op-17, BB-204)` | `Confirmed` | Ghi ACK và server ref vào DB |
| 8. App khởi động lại | Quan sát DB/outbox | Phục hồi từ trạng thái đã lưu | Không gửi lại theo cờ loading cũ |

Ở bước 6, mất phản hồi không chứng minh server **chưa** xử lý. Chính vì vậy retry phải dùng cùng operation ID hoặc tra cứu lại trạng thái giao dịch. Nếu server đã hoàn tất, lần thử tiếp theo không được tạo thêm biên bản thứ hai.

### Ranh giới trách nhiệm trong tình huống

- **View:** nhập ghi chú, hiển thị “Đã lưu trên thiết bị” hoặc “Đã đồng bộ”, cho thao tác thử lại.
- **Reducer/Store:** quyết định state nào hợp lệ sau từng event, chặn gửi lặp và kiểm tra operation ID.
- **Repository:** giữ biên bản, ảnh, outbox, ACK trong dữ liệu bền vững; xác định trạng thái đúng sau restart.
- **Effect handler/Sync worker:** thực hiện giao dịch DB, gọi backend, xử lý thất bại và điều kiện chạy nền.
- **Hệ điều hành:** cấp quyền và điều phối thời điểm chạy nền theo giới hạn của Android/iOS.

Nếu ảnh chưa được lưu thành công nhưng UI đã hiện “Đã gửi”, lỗi nằm ở **mốc chuyển state**; nếu app mất bản ghi khi bị kill trước đồng bộ, lỗi nằm ở **độ bền của side effect/repository**. Phân định như vậy giúp định vị lỗi chính xác hơn.

## 14. Kiểm thử theo state machine, không chỉ theo màn hình

Một thiết kế state/event/effect tốt phải kiểm thử được bằng cách đưa event vào reducer và so sánh state/command tạo ra. Reducer thuần cho phép kiểm thử không cần mạng, database hoặc thiết bị thật. Bên cạnh đó, effect handler phải được kiểm tra bằng fake repository/SDK và bằng kiểm thử tích hợp trên nền tảng thực.

### 14.1. Kiểm thử logic chuyển trạng thái

| Test | State ban đầu | Event | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| T1 | `Ready`, note hợp lệ | `SubmitPressed(op-17)` | `Persisting`, phát đúng một command `CommitToOutbox` |
| T2 | `Persisting(op-17)` | `SubmitPressed(op-18)` | Không phát command thứ hai |
| T3 | `Persisting(op-17)` | `OutboxCommitted(op-17)` | `PendingSync`, phát `RequestSync(op-17)` |
| T4 | `PendingSync(op-17)` | `SyncConfirmed(op-16, ...)` | State của op-17 không đổi |
| T5 | `Syncing(op-17)` | `SyncFailed(op-17)` | `SyncError`, không báo “Đã gửi” |
| T6 | `SyncError(op-17)` | `RetrySyncPressed(op-17)` | Gửi lại với chính op-17, không tạo bản ghi mới |
| T7 | `Confirmed(op-17)` | `SyncFailed(op-17)` đến muộn | Không hạ trạng thái đã xác nhận |
| T8 | `Ready`, note chỉ có khoảng trắng | `SubmitPressed(op-18)` | Không commit, giữ state hoặc hiển thị validation lỗi theo thiết kế |

T1–T8 là kiểm thử logic ví dụ; bổ sung kiểm thử bất biến như **đã xác nhận không chuyển ngược về chưa xác nhận do callback cũ** và **không có lệnh ghi khi submit không hợp lệ**.

### 14.2. Kiểm thử side effect và tích hợp

- **Local transaction:** mô phỏng lỗi ở giữa lưu biên bản và tạo outbox; xác minh không có dữ liệu dở dang bị coi là “đã lưu”.
- **App bị kết thúc:** lưu vào outbox, dừng app, khởi động lại; kiểm tra pending vẫn tồn tại và có thể đồng bộ lại.
- **Phản hồi đến sai thứ tự:** server trả về yêu cầu cũ sau yêu cầu mới; UI hiện hành không bị ghi đè.
- **Thử lại khi chưa biết kết quả:** backend trả timeout sau khi đã xử lý; lần thử sau không tạo bản ghi trùng.
- **Quyền bị thu hồi:** từ Settings thu hồi quyền camera/vị trí; UI phát event quyền tương ứng và có đường phục hồi.
- **Chuyển nền:** khóa màn hình khi đồng bộ, mở lại rồi đối chiếu state thực tế; không giả định worker chắc chắn đã chạy.
- **Trợ năng:** TalkBack/VoiceOver phải công bố trạng thái “Đang lưu”, “Chờ đồng bộ”, “Đã gửi” theo mức độ quan trọng, không lặp thông báo liên tục.

Nếu dùng các thư viện state management khác nhau giữa Android và iOS, vẫn có thể áp dụng cùng bảng sự kiện/kết quả kỳ vọng để đánh giá hành vi nghiệp vụ tương đương.

## 15. Các lỗi kiến trúc thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi API từ hàm render/composable | Render lại có thể phát request trùng; khó quản lý vòng đời | Đưa I/O sang effect handler hoặc lớp nghiệp vụ |
| Để UI tự sửa trực tiếp nhiều bản sao dữ liệu | State không nhất quán giữa màn hình và DB | Chọn nguồn dữ liệu đáng tin và luồng quan sát |
| Dùng một cờ `isLoading` cho cả app | Khóa thao tác không liên quan, mất dữ liệu đang hiển thị | Phân vùng state theo tác vụ và phạm vi UI |
| Phát `Success` ngay sau khi bấm nút | Người dùng tin một giao dịch chưa hoàn tất | Chuyển theo mốc ACK/lưu bền vững được xác minh |
| Dùng UI event tạm thời để giữ kết quả nghiệp vụ | Mất thông tin khi xoay màn hình/khởi động lại | Lưu trạng thái lâu dài trong repository hoặc state có thể khôi phục |
| Retry gửi lại với ID mới khi timeout | Có thể tạo giao dịch trùng | ID ổn định, idempotency và đối chiếu server |
| Không đối chiếu callback với request ID | Phản hồi cũ ghi đè màn hình mới | Correlation ID/version, hủy khi hợp lý |
| Đặt toàn bộ logic trong ViewModel | Khó kiểm thử, nhiều phụ thuộc SDK | Tách reducer thuần, use case, repository và adapter OS |
| Coi tác vụ nền luôn chạy đúng giờ | Loading kéo dài hoặc dữ liệu đồng bộ không đúng hẹn | Outbox bền vững, scheduler theo giới hạn OS, khôi phục khi app mở |
| Một kênh snackbar cho mọi lỗi | Lỗi quan trọng biến mất khi UI không quan sát | Đưa lỗi cần xử lý vào state/dữ liệu bền vững |

Tách lớp quá mức cũng có hại: nếu một thao tác đơn giản phải đi qua nhiều đối tượng không tạo thêm quy tắc hay khả năng kiểm thử, nên giảm lớp trung gian. **Mục tiêu là trách nhiệm rõ, dữ liệu đúng và đường khôi phục tin cậy**, không phải đạt một số lượng interface nhất định.

## 16. Bài luyện thiết kế state–event–effect

### Đề bài

Thiết kế một màn hình **check-in hiện trường** trên Android và iOS với các yêu cầu giả định:

1. Nhân viên nhập mã công việc và bấm “Lấy vị trí”. Vị trí chỉ được lấy khi người dùng chủ động thao tác; quyền có thể bị từ chối hoặc thu hồi.
2. Nhân viên bấm “Lưu check-in”. Nếu không có mạng, thông tin vẫn phải được lưu bền vững trên thiết bị và đưa vào hàng đợi gửi khi có kết nối.
3. Máy chủ chỉ xác nhận check-in khi kiểm tra mã công việc hợp lệ. Khi chưa có ACK, UI không được hiển thị “Đã check-in thành công trên hệ thống”.
4. Người dùng có thể bấm Lưu hai lần, xoay màn hình, chuyển app xuống nền hoặc mở lại sau khi hệ điều hành kết thúc process.
5. Mỗi lần gửi có operation ID duy nhất và server hỗ trợ tránh xử lý trùng theo ID đó.

Hãy thực hiện:

- Đề xuất kiểu dữ liệu `CheckInUiState` gồm phần nhập liệu, dữ liệu vị trí, trạng thái lưu cục bộ và đồng bộ. Chỉ rõ trường nào cần lấy lại từ repository/OS khi app mở lại.
- Liệt kê user event, system event và effect-result event; xác định payload cần có.
- Liệt kê command/effect cho xin quyền, lấy vị trí, commit outbox, đồng bộ và đối chiếu server.
- Vẽ luồng ít nhất bốn tình huống: quyền được cấp, quyền bị từ chối, lưu offline rồi gửi thành công, và retry sau timeout không rõ kết quả.
- Viết ít nhất sáu trường hợp kiểm thử reducer và ba trường hợp kiểm thử handler/OS; xác định mốc duy nhất được phép báo thành công cuối cùng.

### Gợi ý tự đối chiếu

**State:** có thể dùng `locationStatus` riêng (not requested / requesting permission / fetching / ready / denied / failed), `form` và `submitStatus` (ready / persisting / pending sync / syncing / confirmed / failed). Không nên ghép mọi thứ vào một enum bốn trạng thái vì có thể đồng thời đang có vị trí và đang lưu.

**Event:** `LocationPressed`, `PermissionResult`, `LocationReceived`, `LocationFailed`, `SavePressed(operationId)`, `OutboxCommitted`, `SyncConfirmed`, `SyncFailed`, `AppResumed`. Tên và kiểu cụ thể do nhóm thống nhất; mọi event kết quả bất đồng bộ phải có dữ liệu định danh phù hợp.

**Effect:** kiểm tra/xin quyền qua SDK; đọc vị trí có độ chính xác/thời gian rõ; ghi biên bản và outbox trong một transaction; yêu cầu worker đọc outbox; gửi cùng operation ID; đối chiếu trạng thái server sau tình huống chưa rõ kết quả.

**Bất biến:** không thu thập vị trí khi chưa đủ điều kiện quyền; không mất nội dung khi offline; không biến “đã lưu cục bộ” thành “server đã xác nhận”; không phát hai command ghi khi bấm liên tiếp; không cho callback cũ làm sai state; chỉ hiển thị `Confirmed` sau khi repository có bằng chứng backend xác nhận đúng check-in.

## 17. Danh sách kiểm tra trước khi chốt kiến trúc

- [ ] Với mỗi màn hình, state đủ để render lại đúng sau khi có kết quả I/O mới; các tổ hợp trạng thái không hợp lệ được loại trừ hoặc có quy tắc rõ.
- [ ] Mọi hành động quan trọng của người dùng được mô hình hóa bằng event có tên và dữ liệu cần thiết.
- [ ] Reducer/chuyển trạng thái có thể kiểm thử bằng input/output, không trực tiếp thực hiện network, DB hoặc SDK.
- [ ] Side effect có chủ sở hữu, xử lý kết quả thành công/lỗi và cơ chế hủy/khôi phục phù hợp.
- [ ] Dữ liệu nghiệp vụ cần tồn tại qua restart được lưu vào repository, không chỉ giữ trong ViewModel/Store.
- [ ] Các tác vụ ghi có cơ chế chống lặp, đối chiếu kết quả đến trễ và xử lý trường hợp không rõ server đã nhận chưa.
- [ ] Permission, background và lifecycle được kiểm chứng riêng trên Android/iOS mục tiêu; không giả định framework đa nền tảng tự đảm bảo.
- [ ] Các thông tin quan trọng sau một lần thao tác có thể được nhìn thấy lại khi UI tạm dừng hoặc được tạo lại.
- [ ] Có kiểm thử reducer, handler, transaction, server retry, thiết bị thật và phục hồi sau restart.

**Kết luận:** hãy mô hình hóa **state** như điều cần biết để trình bày đúng, **event** như điều vừa xảy ra, và **side effect** như việc phải làm bên ngoài logic thuần. Khi các trách nhiệm này có hợp đồng rõ ràng và dữ liệu bền vững làm nguồn sự thật, ứng dụng Android/iOS dễ kiểm thử, ít lỗi vòng đời và đáng tin hơn ngay cả khi mất mạng hoặc chạy nền bị hạn chế.

