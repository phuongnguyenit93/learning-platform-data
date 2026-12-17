# Ngăn gửi trùng và cho phép hủy thao tác mạng đang chờ

## 1. Bài toán: người dùng chỉ muốn lưu một lần

Trong một ứng dụng Android hoặc iOS, người dùng nhập biểu mẫu **Tạo ghi chú công việc**, nhấn **Lưu** rồi đợi máy chủ phản hồi. Mạng yếu khiến màn hình đứng ở trạng thái “Đang gửi”, nên người dùng nhấn thêm vài lần hoặc chuyển khỏi màn hình. Sau đó, máy chủ xuất hiện **ba ghi chú giống nhau**. Một tình huống khác: người dùng bấm **Hủy** trong khi đang gửi, app báo “Đã hủy”, nhưng một ghi chú vẫn được tạo trên máy chủ.

Hai lỗi có nguyên nhân khác nhau:

- **Gửi trùng (duplicate submission):** một ý định của người dùng bị chuyển thành nhiều request hoặc nhiều tác động nghiệp vụ.
- **Hủy thao tác mạng đang chờ (cancel pending request):** app dừng chờ/hủy một request phía client, nhưng **không chắc** máy chủ đã dừng xử lý hoặc hoàn tác dữ liệu.

Đây là nội dung thuộc chương **Biểu mẫu và nhập liệu** của module **MOBILE_APPLICATION_DEVELOPMENT**. Khi thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, cần hiểu đồng thời UI state, coroutine/task, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và dịch vụ backend. Nếu ứng dụng dùng Flutter hoặc React Native, những **quy tắc về ý định, idempotency và trạng thái server** vẫn áp dụng dù API giao diện khác.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại những nguồn tạo request trùng: double tap, callback lặp, timeout, retry, tái tạo màn hình, offline queue và mạng tự gửi lại.
2. Xây **state machine** cho biểu mẫu: editing, validating, submitting, success, failure, cancel requested và **unknown outcome**.
3. Phân biệt **khóa nút gửi**, **single-flight**, **debounce/throttle**, **idempotency key** và **ràng buộc duy nhất trong database**.
4. Tổ chức tác vụ có thể hủy với Kotlin coroutines/Retrofit trên Android và Swift concurrency/URLSession trên iOS.
5. Giải thích vì sao **cancel ≠ rollback** và cách xử lý khi không biết request trước có được máy chủ áp dụng hay chưa.
6. Thiết kế retry an toàn, offline-first, thông báo trạng thái tiếp cận được và kiểm thử tình huống mạng chậm/lỗi.

### Ví dụ xuyên suốt

Ứng dụng **Sổ tay công việc** có biểu mẫu:

| Trường | Mẫu | Ý nghĩa |
|---|---|---|
| Tiêu đề | `Kiểm tra thiết bị` | Không được trống sau khi trim. |
| Nội dung | `Kiểm tra cảm biến và pin` | Có thể nhập văn bản nhiều dòng. |
| Tài khoản | `U-17` | Lấy từ phiên đã xác thực, không tin ID do URL/biểu mẫu tự khai. |
| Hành động | `Tạo ghi chú` | Có thể gây thêm một bản ghi trên server. |
| Hành động thứ hai | `Dừng chờ` | Có thể hủy request client, **không hứa xóa bản ghi** nếu server đã tạo. |

Giả định backend có endpoint `POST /v1/notes` hỗ trợ một **idempotency key** cho cùng một ý định tạo ghi chú. Nếu dịch vụ thực tế **không hỗ trợ idempotency**, client không thể tự cam kết “chắc chắn không tạo trùng” chỉ bằng disable button.

## 2. Gửi trùng có nhiều nguồn, không chỉ double tap

| Tình huống | Cách phát sinh trùng | Vì sao chỉ vô hiệu hóa nút chưa đủ? |
|---|---|---|
| Người dùng chạm nhanh hai lần. | Hai event `onClick` được xử lý gần nhau. | State/logic có thể cập nhật muộn, hoặc nhiều entry point vẫn gọi use case. |
| Người dùng nhấn cả nút Lưu và phím Enter. | Hai handler cùng gọi submit. | Disable một nút không chặn action trên bàn phím/toolbar. |
| Màn hình vừa được tái tạo. | Code gọi submit trong `onCreate`/`onAppear` hoặc effect khi view được dựng lại. | Event không được gắn vào ý định cụ thể của user. |
| Mạng timeout sau khi server tạo bản ghi. | Client không nhận ACK, retry bằng request mới. | Server đã có side effect dù client không biết. |
| Client tự retry lỗi 5xx/connection reset. | Library/interceptor/work queue gửi lại POST. | Có nhiều đường retry ngoài nút người dùng. |
| App offline rồi kết nối lại. | Hàng đợi gửi và thao tác thủ công cùng xử lý một mục. | Hai worker/consumer khác nhau có thể gửi cùng intent. |
| Hai thiết bị hoặc hai cửa sổ. | Cùng một biểu mẫu/command được kích hoạt từ hai nguồn. | State disabled chỉ thuộc một instance UI. |
| Callback đến muộn. | Kết quả cũ làm UI kết luận đã lưu một draft mới và user thử tiếp. | Không có **operation identity** gắn result với request. |
| App process bị hệ điều hành kết thúc. | State “đang gửi” trong RAM mất, app khởi động và gửi lại. | Cần lưu ID/queue bền vững nếu thao tác phải tồn tại qua process death. |

**Thế nào là “trùng”?** Không phải hai request giống byte luôn là lỗi. Nếu người dùng chủ ý tạo **hai ghi chú giống nội dung**, đó có thể là **hai ý định hợp lệ**, mỗi ý định phải có **key khác nhau**. Ngược lại, nếu user retry cùng một ý định sau timeout, phải **giữ key cũ** và không tạo một ghi chú thứ hai.

### 2.1. Ba mức bảo vệ

1. **UI guard:** chỉ cho phép một event submit đang xử lý trong cùng state holder; hiển thị progress và tránh click nhầm.
2. **Request/operation identity:** gán một ID duy nhất cho mỗi **ý định**, tái sử dụng ID khi retry cùng payload.
3. **Backend atomic dedupe:** server nhận ra cùng key + cùng payload theo phạm vi đã quy định và chỉ tạo **một kết quả nghiệp vụ**.

~~~mermaid
flowchart TB
    Tap[Người dùng nhấn Tạo] --> Guard{Đang submit?}
    Guard -->|Có| Ignore[Không khởi tạo request thứ hai]
    Guard -->|Không| Attempt[Tạo/giữ operation ID + snapshot dữ liệu]
    Attempt --> API[POST có Idempotency-Key]
    API --> Server{Server đã xử lý key?}
    Server -->|Chưa| Tx[Atomic create + ghi kết quả idempotency]
    Server -->|Đã hoàn tất| Replay[Trả kết quả nhất quán của intent trước]
    Server -->|Đang xử lý| InFlight[Trả trạng thái đang xử lý theo contract]
    Tx --> UI[Hiển thị kết quả]
    Replay --> UI
    InFlight --> Check[Chờ / truy vấn / retry an toàn]
~~~

Khóa giao diện **giảm số lần gửi không cần thiết**; idempotency server **giảm tác dụng phụ bị lặp** khi request thực sự được gửi hai lần. Không thay thế một lớp bằng lớp kia.

## 3. Định nghĩa một ý định gửi và vòng đời của nó

Trước khi viết API call, cần thống nhất giữa mobile, backend và sản phẩm:

- **Operation ID/idempotency key:** định danh cho một ý định tạo/sửa/xác nhận, không phải ID của một lần TCP connection.
- **Payload snapshot:** dữ liệu đã được kiểm tra và đóng băng ở thời điểm người dùng nhấn Gửi.
- **Owner:** screen ViewModel, workflow coordinator hoặc hàng đợi dữ liệu theo tính chất thao tác.
- **Kết quả:** thành công, thất bại xác định, đang xử lý hoặc **không rõ đã áp dụng chưa**.
- **Quy tắc hủy:** hủy chỉ việc chờ tại client, hay có một API riêng để yêu cầu hủy nghiệp vụ trước khi commit?

### 3.1. State machine khuyến nghị

~~~mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> Validating: Người dùng chọn Gửi
    Validating --> Editing: Dữ liệu không hợp lệ
    Validating --> Submitting: Snapshot + operation ID
    Submitting --> Succeeded: Server xác nhận thành công
    Submitting --> Rejected: 4xx nghiệp vụ xác định
    Submitting --> Unknown: Timeout / đứt kết nối / hủy chờ
    Submitting --> CancelRequested: Người dùng chọn Dừng chờ
    CancelRequested --> Unknown: Không có xác nhận rollback
    CancelRequested --> Cancelled: Server xác nhận hủy trước commit
    Unknown --> Submitting: Retry cùng intent/key
    Unknown --> Succeeded: Truy vấn trạng thái thấy đã commit
    Unknown --> Rejected: Truy vấn thấy từ chối xác định
    Rejected --> Editing: Người dùng sửa dữ liệu
    Succeeded --> [*]
    Cancelled --> Editing
~~~

Không phải backend nào cũng có **CancelRequested → Cancelled**. Nếu không có API hủy nghiệp vụ và xác nhận commit boundary, nên coi trạng thái khi dừng chờ là **Unknown**. Tên nút **“Dừng chờ”** hoặc **“Dừng gửi từ thiết bị”** chính xác hơn lời hứa **“Hủy tạo ghi chú”** trong tình huống server có thể đã nhận yêu cầu.

### 3.2. Những trạng thái UI cần thể hiện

| State | Nút gửi | Nút dừng | Thông báo hợp lý |
|---|---|---|---|
| `Editing` | Bật khi hợp lệ. | Ẩn. | Nhập nội dung ghi chú. |
| `Validating` | Khóa trong thời gian kiểm tra nếu cần. | Tùy quy trình. | “Đang kiểm tra dữ liệu”. |
| `Submitting` | Khóa, có progress indicator. | Hiện nếu tác vụ cho phép hủy chờ. | “Đang gửi yêu cầu tạo ghi chú”. |
| `Succeeded` | Khóa/đổi sang màn hình chi tiết theo policy. | Ẩn. | “Đã tạo ghi chú N-101”. |
| `Rejected` | Cho sửa hoặc thử lại đúng điều kiện. | Ẩn. | Lỗi validation/permission cụ thể. |
| `Unknown` | Không tự tạo key mới khi retry cùng intent. | Ẩn hoặc cho tra cứu. | “Chưa xác định yêu cầu đã hoàn tất hay chưa”. |
| `CancelRequested` | Khóa trong lúc xác định trạng thái (nếu có API hủy server). | Đổi thành “Đang dừng”. | “Đang gửi yêu cầu dừng”. |
| `Cancelled` (đã xác nhận) | Theo flow sản phẩm. | Ẩn. | Chỉ báo “Đã hủy” khi có chứng cứ từ backend. |

### 3.3. Gửi lệnh và tạo một bản ghi là hai sự kiện khác nhau

~~~text
t0: User nhấn Gửi, client tạo key K-1, payload P-1.
t1: POST(K-1, P-1) đi đến server.
t2: Server commit ghi chú N-101.
t3: Response bị mất do mạng timeout.
t4: Client nhìn thấy lỗi mạng, không có bằng chứng chưa tạo.
t5: User retry POST(K-1, P-1).
t6: Server nhận key K-1, trả kết quả của N-101; không tạo N-102.
~~~

Nếu tại `t5` client tạo **key K-2**, server có thể xem đó là ý định **mới** và tạo N-102. Tương tự, nếu server chỉ lưu key **sau** khi tạo xong ghi chú mà không có transaction/constraint đủ chặt, hai request đến đồng thời vẫn có thể cùng commit.

## 4. Phân biệt hủy UI, hủy network và hủy nghiệp vụ

Từ “Hủy” có ít nhất bốn nghĩa, cần chọn **một nghĩa rõ ràng** trong yêu cầu sản phẩm.

| Hành động | Tác dụng chắc chắn | Điều **không** được hứa |
|---|---|---|
| **Đóng dialog/ẩn spinner** | UI không còn hiển thị trạng thái đang chờ. | Request mạng hoặc xử lý server tự dừng. |
| **Cancel coroutine/Swift Task** | Đánh dấu tác vụ client bị hủy; các điểm hỗ trợ cancellation phản ứng tương ứng. | Server chắc chắn chưa nhận/commit request. |
| **Cancel URLSessionTask/HTTP call** | Yêu cầu networking stack ngừng tác vụ ở client. | Hoàn tác transaction đã commit ở server. |
| **Yêu cầu hủy nghiệp vụ qua API** | Gửi lệnh đến server để dừng một operation. | Hủy thành công trước khi server xác nhận và bảo đảm được ranh giới commit. |

### 4.1. Một cuộc đua không thể giải bằng giao diện

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Mobile client
    participant S as Backend
    U->>C: Nhấn Gửi
    C->>S: POST(K-1, P-1)
    U->>C: Nhấn Dừng chờ
    C--xS: Hủy kết nối phía client
    S->>S: Có thể đã commit trước / sau tín hiệu hủy
    Note over C,S: Client không thể tự suy ra kết quả server
    U->>C: Mở lại, truy vấn / retry cùng K-1
    C->>S: GET trạng thái hoặc POST(K-1, P-1)
    S-->>C: Kết quả nhất quán theo API contract
~~~

**Không khẳng định “đã hủy tạo” khi chỉ mới gọi `job.cancel()` hoặc `task.cancel()`.** Có thể nói “Đã dừng chờ trên thiết bị. Đang kiểm tra trạng thái ghi chú” nếu quy trình hỗ trợ truy vấn.

### 4.2. Hủy là một yêu cầu hợp tác (cooperative cancellation)

Kotlin coroutines và Swift Task không có phép “giết” mọi đoạn code hoặc tự roll back I/O/database. Để hủy có tác dụng, adapter I/O phải tôn trọng tín hiệu cancel, code không được nuốt exception hủy, và các tác vụ dài cần có điểm kiểm tra cancellation. Nếu gọi một SDK callback không có API cancel, phải dùng request token/operation ID để **bỏ kết quả lỗi thời**, và cân nhắc chuyển sang SDK có hỗ trợ hủy nếu chi phí cao.

Ngay cả khi TCP connection bị đóng sớm, server có thể đã đưa công việc vào queue hoặc hoàn tất commit. Đó là lý do **cancel semantics** và **idempotency semantics** phải được thiết kế cùng nhau.

### 4.3. Hủy có ý nghĩa khác nhau theo nghiệp vụ

- **Tìm kiếm khi gõ:** thường an toàn hủy request cũ; không có thao tác ghi. Có thể bỏ kết quả cũ và hiển thị kết quả cho query mới nhất.
- **Lấy danh sách ảnh/địa điểm:** hủy tiết kiệm pin/mạng; cache có thể vẫn dùng cho màn hình khác.
- **Tạo ghi chú mới:** cancel client không chứng minh ghi chú chưa tạo; cần operation ID/idempotency và trạng thái Unknown.
- **Đặt hàng/thanh toán/chuyển tiền:** phải có idempotency và một **quy trình xác nhận/hủy nghiệp vụ từ backend**; nút Dừng chờ tuyệt đối không được tạo lời hứa hoàn tiền hoặc hủy giao dịch.
- **Upload tệp:** có thể hủy truyền dữ liệu, nhưng cần xác định server đã lưu phần nào, có tài nguyên tạm và cleanup/tạm dừng/tiếp tục hay không.

## 5. Thiết kế phòng ngừa nhiều lớp

### 5.1. UI guard: vô hiệu hóa và phản hồi ngay

Khi người dùng nhấn Gửi, UI cần chuyển nhanh sang `Submitting` và vô hiệu hóa tất cả các đường gửi trùng trong cùng màn hình, bao gồm button, keyboard action và toolbar item. Nếu chỉ hiển thị spinner **sau khi request kết thúc**, hai tap đầu có thể cùng chạy.

Không nên khóa nút mãi khi mạng chậm: hãy cung cấp **tiến trình**, **Dừng chờ** khi thích hợp, timeout theo policy và đường xử lý trạng thái không rõ. Một nút disabled mà không giải thích có thể làm người dùng nghĩ ứng dụng bị treo.

### 5.2. Single-flight: một operation đang chạy theo owner

Single-flight nghĩa là không bắt đầu nhiều request cho **cùng một intent đang xử lý**. Có thể đặt guard trong ViewModel/coordinator hoặc repository, tùy scope cần bảo vệ:

~~~text
if (same operation already inFlight) return existing result / ignore duplicate event
else create attempt with stable key and payload snapshot
~~~

Nếu cùng nội dung được hai màn hình gửi một lúc, guard chỉ ở màn hình A **không chặn** màn hình B. Với thao tác quan trọng, **backend** phải xử lý duplicate và concurrency, đồng thời mobile có thể dùng một coordinator scoped theo account hoặc entity.

### 5.3. Debounce và throttle không thay idempotency

- **Debounce** hữu ích cho truy vấn tìm kiếm: chỉ gửi sau khi người dùng ngừng gõ một khoảng ngắn. Không dùng nó làm bằng chứng “một giao dịch đúng một lần”; hai click cách nhau đủ lâu vẫn sinh hai request.
- **Throttle** giới hạn số lần phát event trong một khoảng thời gian, nhưng vẫn có thể gửi hai request khi khoảng thời gian trôi qua.
- **Disable button + single-flight** ngăn request trong một instance UI, nhưng không ngăn process recreation/queue retry.
- **Idempotency key + server transaction** giải quyết nhiều lần giao cùng ý định ở backend trong phạm vi và thời gian lưu key đã cam kết.

### 5.4. Một kiến trúc có ranh giới rõ

~~~mermaid
flowchart LR
    Form[Android Compose / Views hoặc SwiftUI / UIKit] --> Event[Submit / Stop waiting]
    Event --> Holder[Screen state holder]
    Holder --> UseCase[CreateNote use case]
    UseCase --> Repo[Repository + persistent attempt]
    Repo --> Transport[Retrofit/OkHttp hoặc URLSession]
    Transport --> Backend[Authenticated API]
    Backend --> Dedupe[Idempotency registry + DB transaction]
    Dedupe --> Backend
    Repo --> Holder
    Holder --> Form
~~~

Các tầng có nhiệm vụ khác nhau:

| Tầng | Đảm nhận | Không nên làm |
|---|---|---|
| View/UI | Nhập, validation hiển thị, progress, nút Dừng chờ, accessible feedback. | Lưu thông tin nghiệp vụ duy nhất trong `remember`/`@State` rồi coi là đã commit. |
| State holder | Single-flight, snapshot payload, state machine, điều phối cancel, tránh result cũ. | Tự hứa rollback server sau khi hủy Task. |
| Use case/repository | Kiểm tra input, giữ operation ID, ghi pending bền vững nếu cần, hiểu retry/HTTP response. | Tạo key mới khi retry cùng intent không rõ kết quả. |
| HTTP adapter | Gửi key/header/payload, propagate cancel/timeout và parse status. | Nuốt `CancellationException` hoặc tái gửi POST với key ngẫu nhiên. |
| Backend | Auth, authorization, idempotency, transaction, unique business constraints và status query/cancel khi có. | Chỉ dựa vào button disabled ở mobile để chặn trùng. |

**Thông điệp chính:** thiết kế biểu mẫu tốt vừa bảo vệ trải nghiệm người dùng, vừa thừa nhận **mạng phân tán không cho client biết chắc mọi request đã tạo tác động hay chưa** khi response bị mất.

## 6. Android: state holder với single-flight và cancellation

Trên Android, một `ViewModel` có thể sở hữu trạng thái của biểu mẫu và tác vụ mạng đang chờ. `viewModelScope` thường sống qua thay đổi cấu hình khi ViewModel còn được giữ và **bị hủy khi ViewModel được clear**. Nó không phải hệ thống hàng đợi bền vững qua mọi trường hợp process death.

### 6.1. Mô hình dữ liệu và kết quả

~~~kotlin
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Job
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope

data class NoteDraft(
    val title: String,
    val body: String
)

data class CreatedNote(val id: String)

interface CreateNoteRepository {
    suspend fun create(
        draft: NoteDraft,
        idempotencyKey: String
    ): CreatedNote
}

// Chỉ ném khi backend có xác nhận rằng intent không được commit.
class DefinitiveRejection(
    val userMessage: String
) : Exception(userMessage)

sealed interface SubmitUiState {
    data object Editing : SubmitUiState
    data class Invalid(val message: String) : SubmitUiState
    data class Submitting(val key: String) : SubmitUiState
    data class Saved(val noteId: String) : SubmitUiState
    data class Rejected(val message: String) : SubmitUiState
    data class Uncertain(val message: String) : SubmitUiState
}

private data class Attempt(
    val draft: NoteDraft,
    val key: String
)
~~~

`DefinitiveRejection` trong ví dụ là **loại lỗi thuộc hợp đồng backend riêng**: repository chỉ được ném nếu chắc chắn ý định không commit. **Không tự động xem mọi HTTP 4xx/5xx đều chứng minh không có tác động phụ** nếu API có hành vi đặc biệt; các lỗi `409` hoặc `422` liên quan idempotency còn phải được phân loại đúng.

### 6.2. ViewModel: một request đang chạy theo intent

~~~kotlin
class CreateNoteViewModel(
    private val repository: CreateNoteRepository
) : ViewModel() {

    private val _ui = MutableStateFlow<SubmitUiState>(
        SubmitUiState.Editing
    )
    val ui = _ui.asStateFlow()

    // Các hàm điều khiển được gọi từ UI/Main thread.
    private var inFlight: Job? = null
    private var unresolved: Attempt? = null

    fun submit(title: String, body: String) {
        // Không mở request mới khi coroutine cũ chưa kết thúc,
        // kể cả khi người dùng vừa nhấn Dừng chờ.
        if (inFlight?.isCompleted == false) return

        val draft = NoteDraft(
            title = title.trim(),
            body = body
        )
        if (draft.title.isEmpty()) {
            _ui.value = SubmitUiState.Invalid(
                "Vui lòng nhập tiêu đề"
            )
            return
        }

        // Không được tái sử dụng key cũ với payload khác.
        val previous = unresolved
        if (previous != null && previous.draft != draft) {
            _ui.value = SubmitUiState.Uncertain(
                "Yêu cầu cũ chưa rõ kết quả. " +
                    "Kiểm tra trước khi tạo nội dung mới."
            )
            return
        }

        val attempt = previous ?: Attempt(
            draft = draft,
            key = UUID.randomUUID().toString()
        ).also { unresolved = it }

        _ui.value = SubmitUiState.Submitting(attempt.key)

        // LAZY bảo đảm inFlight được gán trước khi block chạy.
        val job = viewModelScope.launch(
            start = CoroutineStart.LAZY
        ) {
            try {
                val result = repository.create(
                    attempt.draft,
                    attempt.key
                )
                coroutineContext.ensureActive()
                if (unresolved?.key == attempt.key) {
                    _ui.value = SubmitUiState.Saved(result.id)
                    unresolved = null
                }
            } catch (cancelled: CancellationException) {
                if (unresolved?.key == attempt.key) {
                    _ui.value = SubmitUiState.Uncertain(
                        "Đã dừng chờ trên thiết bị. " +
                            "Máy chủ có thể đã tạo ghi chú."
                    )
                }
                throw cancelled
            } catch (rejected: DefinitiveRejection) {
                if (unresolved?.key == attempt.key) {
                    unresolved = null
                    _ui.value = SubmitUiState.Rejected(
                        rejected.userMessage
                    )
                }
            } catch (other: Exception) {
                if (unresolved?.key == attempt.key) {
                    _ui.value = SubmitUiState.Uncertain(
                        "Chưa xác định ghi chú đã được tạo. " +
                            "Có thể kiểm tra hoặc thử lại cùng yêu cầu."
                    )
                }
            } finally {
                if (inFlight === coroutineContext[Job]) {
                    inFlight = null
                }
            }
        }
        inFlight = job
        job.start()
    }

    fun stopWaiting() {
        if (inFlight?.isCompleted == false) {
            _ui.value = SubmitUiState.Uncertain(
                "Đang dừng chờ. Kết quả phía máy chủ " +
                    "có thể chưa được xác định."
            )
            inFlight?.cancel()
        }
    }
}
~~~

**Giải thích kỹ thuật:**

- Cả `submit()` và `stopWaiting()` giả định được gọi từ UI trên **main thread** của Android. Nếu nhiều thread cùng gọi state holder, cần serialize qua Main dispatcher, `Mutex` hoặc một actor/command processor có hợp đồng rõ; `Job?` không tự bảo vệ truy cập đa luồng.
- Guard `inFlight?.isCompleted == false` chặn yêu cầu khác khi job cũ **chưa kết thúc**, kể cả vừa bị gọi `cancel()`. Điều này giảm race khi một task bị hủy nhưng vẫn đang chạy `finally`.
- `CoroutineStart.LAZY` chỉ nhằm bảo đảm `inFlight` được gán trước khi coroutine chạy; không phải cơ chế background scheduling.
- `unresolved` giữ **cùng key và cùng payload** cho lần retry sau lỗi mạng hoặc cancel. Khi backend trả kết quả thành công mới xóa attempt. Nếu người dùng muốn thay payload trong khi kết quả cũ không rõ, cần **một bước giải quyết/xác nhận intent mới** ở use case; không tự lặng lẽ đổi key.
- `CancellationException` phải được **ném lại** để giữ ngữ nghĩa coroutine cancellation. Không bắt mọi `Exception` rồi nuốt tín hiệu hủy.
- `coroutineContext.ensureActive()` ngăn việc áp dụng kết quả UI như “Saved” khi task đã bị hủy đúng lúc trả về. Dù vậy, backend vẫn có thể đã commit: lúc này state **Uncertain** là phù hợp.

**Giới hạn quan trọng:** code là mô hình **in-memory** cho một màn hình. Nó chưa có lưu `unresolved` qua process death, backend status query, retry backoff, auth, full error mapping, quản lý navigation hay transaction offline. Do đó **chưa đủ** để hứa không tạo trùng qua mọi lần app được khởi động lại. Mẫu cố ý phân biệt “đã dừng chờ” với “đã hủy ở server”.

### 6.3. Không gắn submit với việc Compose recompose

Ví dụ **sai**:

~~~kotlin
@Composable
fun BadForm(viewModel: CreateNoteViewModel, title: String) {
    if (title.isNotBlank()) {
        viewModel.submit(title, "")
    }
    TextField(
        value = title,
        onValueChange = {}
    )
}
~~~

Composable có thể bị chạy lại; khi một lần gửi xong, điều kiện vẫn đúng nên một recomposition khác có thể **tạo ý định mới**. Tương tự, đặt `submit()` trong `LaunchedEffect(Unit)` không biến nó thành “chỉ gửi một lần suốt đời ứng dụng”, vì effect có thể chạy lại khi màn hình rời rồi trở lại composition.

**Gửi chỉ khi có event người dùng hoặc một command được lưu/điều phối có chủ đích**, không vì UI được render.

## 7. Android Compose: biểu mẫu ngăn gửi trùng và cho dừng chờ

`collectAsStateWithLifecycle()` biến `StateFlow` của ViewModel thành state Compose theo vòng đời màn hình. Form nhận trạng thái từ ViewModel và chỉ phát **callback** khi người dùng thao tác.

~~~kotlin
@Composable
fun CreateNoteRoute(viewModel: CreateNoteViewModel) {
    val state by viewModel.ui.collectAsStateWithLifecycle()
    var title by rememberSaveable { mutableStateOf("") }
    var body by rememberSaveable { mutableStateOf("") }

    val isSubmitting = state is SubmitUiState.Submitting

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            enabled = !isSubmitting,
            label = { Text("Tiêu đề") },
            modifier = Modifier.fillMaxWidth()
        )
        OutlinedTextField(
            value = body,
            onValueChange = { body = it },
            enabled = !isSubmitting,
            label = { Text("Nội dung") },
            modifier = Modifier.fillMaxWidth()
        )

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(
                onClick = { viewModel.submit(title, body) },
                enabled = !isSubmitting && title.isNotBlank()
            ) {
                Text("Tạo ghi chú")
            }
            if (isSubmitting) {
                OutlinedButton(
                    onClick = viewModel::stopWaiting
                ) {
                    Text("Dừng chờ")
                }
            }
        }

        when (val current = state) {
            SubmitUiState.Editing -> Unit
            is SubmitUiState.Submitting -> {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    CircularProgressIndicator()
                    Text("Đang gửi yêu cầu...")
                }
            }
            is SubmitUiState.Invalid -> Text(current.message)
            is SubmitUiState.Rejected -> Text(current.message)
            is SubmitUiState.Uncertain -> {
                Text(current.message)
                Text("Thử lại cùng nội dung sẽ dùng cùng mã yêu cầu.")
            }
            is SubmitUiState.Saved -> {
                Text("Đã tạo ghi chú " + current.noteId)
            }
        }
    }
}
~~~

Trong ví dụ, `rememberSaveable` chỉ giữ **draft UI nhỏ** qua một số tình huống tái tạo. Nó không thay nơi lưu bền vững của `unresolved`. Mẫu này lược bỏ import, dependency Gradle, resource strings, xử lý accessibility error/focus và navigation.

**Hai cải tiến bắt buộc trước production:**

1. **Không cho tạo ý định mới vô tình sau thành công.** Ở mẫu trên, sau `Saved` nút vẫn có thể hiện lại vì `!isSubmitting`. App thật cần disable/điều hướng sang detail hoặc đưa người dùng vào hành động **“Tạo ghi chú khác”** rõ ràng và reset attempt/draft theo chính sách.
2. **Xử lý trạng thái Uncertain bằng UI chuyên biệt.** Ví dụ hiển thị hai lựa chọn: **“Kiểm tra trạng thái”**, **“Thử lại cùng yêu cầu”**, tránh một nút tạo mới dễ gây hiểu nhầm. Form cần khóa sửa payload gốc hoặc xác nhận ý định mới trước khi gửi payload khác.

### 7.1. Compose không tự ngăn event ở tầng backend

`Button(enabled = false)` giảm thao tác người dùng nhưng không bảo vệ:

- Một notification/deep link khác cũng gọi use case.
- WorkManager retry cùng operation trong lúc UI được mở.
- App khởi động lại và tạo UUID mới cho một submission chưa biết kết quả.
- Backend xử lý hai request song song trước khi một response về.

Vì vậy, **mỗi đường vào tạo dữ liệu đều phải dùng cùng operation identity nếu là cùng ý định**, và server phải thực hiện idempotency thực sự.

### 7.2. Android Views/XML cũng dùng cùng state holder

Nếu dùng `Activity`/`Fragment` và `Button` thay vì Compose:

~~~kotlin
saveButton.setOnClickListener {
    viewModel.submit(
        titleEditText.text.toString(),
        bodyEditText.text.toString()
    )
}
stopButton.setOnClickListener {
    viewModel.stopWaiting()
}

viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.ui.collect { state ->
            val sending = state is SubmitUiState.Submitting
            saveButton.isEnabled = !sending
            stopButton.isVisible = sending
            progressBar.isVisible = sending
        }
    }
}
~~~

Đoạn này nằm **bên trong Fragment** có các view/binding và import phù hợp; chi tiết xử lý text lỗi, khôi phục sau navigation và xóa observer được lược bỏ. Dùng `viewLifecycleOwner` để tránh cập nhật view đã bị hủy khi Fragment còn nằm trong back stack. Khi nút Lưu nhận event trong lúc UI chưa kịp render trạng thái mới, guard trong ViewModel vẫn chặn submit trùng.

## 8. Android: Retrofit, OkHttp và truyền tín hiệu hủy

### 8.1. Header idempotency và payload

Ví dụ Retrofit sử dụng API server có hợp đồng `POST /v1/notes`:

~~~kotlin
data class CreateNoteDto(
    val title: String,
    val body: String
)

data class CreatedNoteDto(val id: String)

interface NotesApi {
    @POST("v1/notes")
    suspend fun createNote(
        @Header("Idempotency-Key") keyHeader: String,
        @Body body: CreateNoteDto
    ): CreatedNoteDto
}

class RetrofitCreateNoteRepository(
    private val api: NotesApi
) : CreateNoteRepository {
    override suspend fun create(
        draft: NoteDraft,
        idempotencyKey: String
    ): CreatedNote {
        // Theo cú pháp Structured Field String của IETF draft:
        val header = "\"" + idempotencyKey + "\""
        val response = api.createNote(
            keyHeader = header,
            body = CreateNoteDto(draft.title, draft.body)
        )
        return CreatedNote(response.id)
    }
}
~~~

Giá trị `"uuid-value"` có dấu ngoặc kép trên wire trong ví dụ **theo cú pháp Structured Field String** của bản dự thảo IETF `Idempotency-Key` tháng 11/2026. **Hợp đồng backend là nguồn quyết định**: một số API triển khai idempotency trước đây nhận raw UUID không có dấu ngoặc kép hoặc dùng tên header riêng. Không đổi định dạng một cách tùy tiện nếu server đã công bố contract khác; client và server phải thống nhất cách parse và so sánh key.

Tài liệu tham khảo: [IETF HTTPAPI — Idempotency-Key Header Field (Internet-Draft, work in progress)](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/).

### 8.2. Cancellation của suspend function

Khi dùng Retrofit với hỗ trợ coroutine chuẩn và OkHttp phù hợp, một lời gọi `suspend` có thể được hủy theo coroutine. Tuy nhiên, **không phải mọi custom adapter/interceptor hoặc callback API tự động tôn trọng cancel**. Cần kiểm tra bằng integration test rằng request thực sự dừng/giải phóng tài nguyên và không cập nhật UI muộn.

Mẫu nguy hiểm:

~~~kotlin
suspend fun badCreate(repo: CreateNoteRepository) {
    try {
        repo.create(
            NoteDraft("A", "B"),
            "some-operation-key"
        )
    } catch (e: Exception) {
        // SAI: có thể nuốt CancellationException,
        // khiến coroutine tiếp tục chạy không đúng owner.
        logError(e)
    }
}
~~~

Một cách xử lý đúng hơn:

~~~kotlin
suspend fun safeCreate(
    repo: CreateNoteRepository,
    draft: NoteDraft,
    key: String
): CreatedNote {
    try {
        return repo.create(draft, key)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (e: Exception) {
        // Ánh xạ sang domain error, không coi timeout là chưa commit.
        throw e
    }
}
~~~

Ví dụ chỉ minh họa **truyền cancellation**; `safeCreate` chưa làm error mapping thực và có thể được rút gọn nếu không cần catch. Không gọi `withContext(NonCancellable)` quanh toàn bộ request mạng chỉ để “giữ giao dịch sống”, vì điều đó làm nút Dừng chờ trở nên kém hiệu quả; chỉ dùng phạm vi non-cancellable ngắn cho cleanup thật sự cần thiết và đúng hợp đồng.

### 8.3. Timeout và cancel không nhất thiết là cùng một state

Một timeout do client đặt ra có thể biểu thị **hết ngân sách chờ**, nhưng server đã commit. Nếu dùng `withTimeout` trong coroutine, `TimeoutCancellationException` là một dạng cancellation ở phạm vi timeout và có thể bị catch khác nhau tùy vị trí. Cần phân biệt trong tầng repository/state holder:

| Tín hiệu | Nghĩa chắc chắn ở client | Cách xử lý tạo ghi chú |
|---|---|---|
| Người dùng nhấn Dừng chờ. | Client chủ động yêu cầu hủy. | State Uncertain, tra cứu/retry cùng key theo policy. |
| Timeout mạng / hết thời gian chờ. | Chưa nhận kết quả đúng hạn. | **Không khẳng định chưa commit**; tra cứu/retry cùng key. |
| HTTP 400 validation xác định theo contract. | Backend từ chối input và cam kết chưa tạo dữ liệu. | Cho sửa; ý định mới/key mới nếu payload thay đổi. |
| HTTP 401/403. | Quyền hiện tại không cho phép hoặc cần xác thực lại. | Không retry vòng lặp vô hạn; xử lý auth, kiểm tra trạng thái nếu có bất định. |
| HTTP 409 “same key still processing”. | Server đã thấy operation key, request đang xử lý. | Chờ status/retry có backoff, không đổi key. |
| HTTP 422 “key reused with different payload”. | Vi phạm idempotency contract. | Không retry nguyên trạng; điều tra client hoặc tạo intent mới **có chủ đích**. |

Các mã 409/422 ở đây là **cách xử lý gợi ý của IETF HTTPAPI Internet-Draft**. API sản phẩm có thể dùng contract khác; phải đối chiếu HTTP status/body thực tế trước khi ánh xạ vào UI.

## 9. Kotlin concurrency: khóa tầng dữ liệu và phản hồi đến muộn

### 9.1. Khi nào cần Mutex?

Nếu repository được gọi từ **nhiều đường vào** (biểu mẫu, notification, worker), ViewModel guard không còn đủ. Có thể dùng một `Mutex` để serialize phần cập nhật **operation registry** trong tiến trình:

~~~kotlin
class LocalOperationCoordinator {
    private val mutex = Mutex()
    private val pendingKeys = mutableSetOf<String>()

    suspend fun tryEnter(key: String): Boolean =
        mutex.withLock { pendingKeys.add(key) }

    suspend fun leave(key: String) {
        mutex.withLock { pendingKeys.remove(key) }
    }
}
~~~

**Giới hạn:** mutex bảo vệ set **trong một tiến trình**. Nó không đủ khi app process được tạo lại, nhiều worker/process cùng truy cập, hai thiết bị gửi cùng command, hoặc server chạy nhiều instance. Nó cũng không bảo đảm **exactly-once** khi request timeout; backend phải có idempotency/unique constraint.

Không giữ mutex **trong suốt network call** nếu việc đó làm mọi operation khác bị chặn không cần thiết. Thay vào đó, lock phần cập nhật registry ngắn, phát hiện item đang thực hiện rồi quyết định chờ/cùng tham gia result.

### 9.2. Race khi cancellation và response cùng đến

~~~text
t0: Người dùng nhấn Gửi, operation K-1.
t1: Response HTTP thành công bắt đầu được xử lý.
t2: Người dùng nhấn Dừng chờ.
t3: Callback/continuation cũ cố ghi "Saved" lên màn hình đã hủy.
~~~

Cần **so operation identity** và kiểm tra task còn active/đúng owner trước khi cập nhật UI, đồng thời có nguồn kết quả bền vững để tra cứu khi response đã bị bỏ. Đối với xử lý có mutation dữ liệu, không đơn giản bỏ mọi response cũ mà không ghi nhận kết quả trong repository.

### 9.3. Result đến muộn không được thay state của form mới

Nếu user đã thực sự bắt đầu **ý định mới K-2** sau khi K-1 được giải quyết, một callback của K-1 không được chuyển UI K-2 sang `Saved(noteIdOfK1)`. Mỗi response cần gắn ID:

~~~text
if response.operationKey != currentUiOperationKey:
    record/reconcile result in repository
    do not overwrite current screen state
else:
    apply matching UI result
~~~

Trong code production, guard phải hoạt động trên một executor/actor/dispatcher đã serialize; kiểm tra rồi gán từ nhiều thread mà không đồng bộ vẫn có thể race.

## 10. Vòng đời Android: chọn owner cho request

| Cách khởi chạy | Lifetime | Phù hợp | Không phù hợp |
|---|---|---|---|
| `LaunchedEffect` trong Compose | Call site composition + key. | Tải dữ liệu hiển thị, focus/animation theo UI. | Tạo nghiệp vụ cần bảo đảm còn tồn tại sau khi màn hình đóng. |
| `rememberCoroutineScope` | Scope gắn composition. | Snackbar/scroll/animation từ UI event. | Upload/POST quan trọng có cam kết sau khi rời màn hình. |
| `lifecycleScope` / `viewLifecycleOwner.lifecycleScope` | Activity/Fragment view lifecycle. | Collector UI, observer và thao tác ngắn theo màn hình. | Công việc phải sống qua khi Fragment view bị hủy. |
| `viewModelScope` | ViewModel còn tồn tại; thường sống qua rotation. | Submit đang hiển thị với policy hủy khi screen bị bỏ. | Công việc bền vững qua process death. |
| Repository + Room + WorkManager | Ý định được persist, OS điều phối công việc được phép trì hoãn. | Gửi dữ liệu offline/sync khi mạng trở lại. | Đảm bảo chạy chính xác ngay tức thì hoặc hủy server chỉ bằng cancel worker. |

**Không có một scope dùng cho mọi biểu mẫu.** Với tra cứu mã bưu điện, tác vụ gắn màn hình có thể là đủ. Với đơn hàng đã được người dùng xác nhận và cần tiếp tục gửi khi mất mạng, phải ghi **operation ID + payload** vào storage bền vững, rồi mới lên lịch worker phù hợp.

Nếu người dùng bấm **Dừng chờ** đối với một work bền vững đã được queue, sản phẩm phải chọn rõ: **chỉ dừng màn hình theo dõi**, **tạm dừng hàng đợi** hay **thật sự yêu cầu hủy nghiệp vụ**. Không tự gọi `cancelUniqueWork` và coi nó là rollback của một transaction đã gửi đến server.

## 11. iOS: Swift concurrency và state holder cho biểu mẫu

Trên iOS, có thể đặt phần điều phối biểu mẫu trong `@MainActor` `ObservableObject`/state holder (hoặc mô hình Observation mới phù hợp deployment target). Swift `Task` cho phép thực hiện công việc bất đồng bộ và yêu cầu cancel, còn `URLSession` hỗ trợ API `async/await` để gửi request.

### 11.1. Model Swift tách intent khỏi view

~~~swift
import Foundation
import Combine

struct NoteDraft: Codable, Equatable, Sendable {
    let title: String
    let body: String
}

struct CreatedNote: Codable, Sendable {
    let id: String
}

@MainActor
protocol NoteCreating {
    func create(
        draft: NoteDraft,
        idempotencyKey: String
    ) async throws -> CreatedNote
}

private struct PendingAttempt {
    let draft: NoteDraft
    let key: String
}

@MainActor
final class CreateNoteModel: ObservableObject {
    enum Phase: Equatable {
        case editing
        case invalid(String)
        case submitting
        case saved(String)
        case rejected(String)
        case uncertain(String)
    }

    @Published private(set) var phase: Phase = .editing

    private let repository: any NoteCreating
    private var activeTask: Task<Void, Never>?
    private var busy = false
    private var unresolved: PendingAttempt?

    init(repository: any NoteCreating) {
        self.repository = repository
    }

    func submit(title: String, body: String) {
        guard !busy else { return }

        let draft = NoteDraft(
            title: title.trimmingCharacters(
                in: .whitespacesAndNewlines
            ),
            body: body
        )
        guard !draft.title.isEmpty else {
            phase = .invalid("Vui lòng nhập tiêu đề")
            return
        }

        if let previous = unresolved,
           previous.draft != draft {
            phase = .uncertain(
                "Yêu cầu cũ chưa rõ kết quả. " +
                "Hãy kiểm tra trước khi gửi nội dung mới."
            )
            return
        }

        let attempt = unresolved ?? PendingAttempt(
            draft: draft,
            key: UUID().uuidString
        )
        unresolved = attempt
        busy = true
        phase = .submitting

        activeTask = Task { [weak self] in
            guard let self else { return }
            defer {
                self.activeTask = nil
                self.busy = false
            }
            do {
                let created = try await repository.create(
                    draft: attempt.draft,
                    idempotencyKey: attempt.key
                )
                try Task.checkCancellation()
                if self.unresolved?.key == attempt.key {
                    self.unresolved = nil
                    self.phase = .saved(created.id)
                }
            } catch is CancellationError {
                self.phase = .uncertain(
                    "Đã dừng chờ; máy chủ có thể đã tạo ghi chú."
                )
            } catch {
                if Task.isCancelled {
                    self.phase = .uncertain(
                        "Đã dừng chờ; kết quả máy chủ chưa rõ."
                    )
                } else {
                    self.phase = .uncertain(
                        "Không nhận được kết quả chắc chắn. " +
                        "Kiểm tra hoặc thử lại cùng yêu cầu."
                    )
                }
            }
        }
    }

    func stopWaiting() {
        guard busy else { return }
        phase = .uncertain(
            "Đang dừng chờ; chưa xác định kết quả ở máy chủ."
        )
        activeTask?.cancel()
    }
}
~~~

**Diễn giải:**

- `@MainActor` serialize việc đọc/ghi `phase`, `busy`, `activeTask` và `unresolved` trên main actor cho state holder này. Nó **không có nghĩa** `URLSession.data(for:)` thực thi networking blocking trên main thread.
- `guard !busy` chặn double tap. Sau cancel, `busy` được giải phóng **khi coroutine kết thúc** trong `defer`, không cho một tác vụ mới chạy chồng ngay khi vừa nhấn Dừng.
- `unresolved` giữ **một snapshot draft + key** để retry không tự tạo ý định thứ hai. Nếu draft đã sửa khác, state holder từ chối gửi tùy tiện; production cần thêm thao tác “Giải quyết yêu cầu cũ” hoặc “Tạo ghi chú mới dù bản cũ có thể đã tạo”.
- `Task.checkCancellation()` đảm bảo không báo `saved` nếu tác vụ đã bị cancel ngay lúc kết quả trả về. **Nó không hoàn tác kết quả trên server**.
- `@MainActor` protocol ở ví dụ đơn giản hóa isolation khi dạy. Trong ứng dụng Swift 6 có strict concurrency, repository có thể là actor độc lập và dùng kiểu `Sendable` phù hợp; thiết kế isolation phải theo cấu trúc app thật.

**Giới hạn mẫu:** chưa có lưu pending attempt qua process death, phân loại lỗi xác định, truy vấn trạng thái server, đồng bộ offline, phân phối completion cho màn hình mới hoặc xử lý scene đóng. Ngoài ra, Task giữ đối tượng state holder còn sống trong lúc request đang chạy; khi cần hủy do rời màn hình, cần **owner/cleanup policy** rõ ràng, không dựa vào `deinit` như cơ chế bảo đảm nghiệp vụ.

### 11.2. SwiftUI: Button state và tiến trình

~~~swift
import SwiftUI

struct CreateNoteForm: View {
    @ObservedObject var model: CreateNoteModel

    @State private var title = ""
    @State private var body = ""

    private var submitting: Bool {
        if case .submitting = model.phase {
            return true
        }
        return false
    }

    var body: some View {
        Form {
            TextField("Tiêu đề", text: $title)
                .disabled(submitting)
            TextField("Nội dung", text: $body, axis: .vertical)
                .disabled(submitting)

            Button("Tạo ghi chú") {
                model.submit(title: title, body: body)
            }
            .disabled(submitting || title.trimmingCharacters(
                in: .whitespacesAndNewlines
            ).isEmpty)

            if submitting {
                ProgressView("Đang gửi yêu cầu")
                Button("Dừng chờ") {
                    model.stopWaiting()
                }
            }

            switch model.phase {
            case .editing: EmptyView()
            case .submitting: EmptyView()
            case .saved(let id):
                Text("Đã tạo ghi chú " + id)
            case .invalid(let message),
                 .rejected(let message),
                 .uncertain(let message):
                Text(message)
            }
        }
    }
}
~~~

`CreateNoteForm` nhận model từ parent/composition root, nên `@ObservedObject` là phù hợp trong ví dụ. Nếu view **tự tạo và sở hữu** model, có thể dùng `@StateObject` theo phiên bản/thiết kế phù hợp, tránh tạo object mới mỗi khi view được đánh giá.

**Lưu ý như Android:** sau trạng thái `saved`, ví dụ vẫn có thể cho phép nhấn tạo tiếp; trong sản phẩm thật, phải **khóa hoặc chuyển UI** đến màn hình chi tiết và chỉ cho một ý định mới bằng action rõ ràng. Không gọi `model.submit(...)` trong thân `body` hoặc `onAppear` nếu không có command/lifecycle policy xác định.

### 11.3. SwiftUI không có quyền hủy server transaction

Khi nút Dừng chờ gọi `activeTask?.cancel()`, đó là **tín hiệu hủy task đang chờ**, không phải lệnh xóa ghi chú đã tạo. Trong khi một `URLSession` task đang được hủy, hệ thống có thể đã gửi body xong; server có thể vẫn commit. Bởi vậy sau cancel nên **giữ key và cung cấp thao tác kiểm tra**, không hiện “Ghi chú chắc chắn chưa được tạo”.

## 12. iOS: URLSession, HTTP response và nhận kết quả

### 12.1. Ví dụ adapter gửi request

~~~swift
import Foundation

enum NoteNetworkError: Error {
    case invalidEndpoint
    case invalidResponse
    case httpStatus(Int)
}

@MainActor
final class URLSessionNoteRepository: NoteCreating {
    private let session: URLSession

    init(session: URLSession = .shared) {
        self.session = session
    }

    func create(
        draft: NoteDraft,
        idempotencyKey: String
    ) async throws -> CreatedNote {
        guard let url = URL(
            string: "https://api.example.org/v1/notes"
        ) else {
            throw NoteNetworkError.invalidEndpoint
        }

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue(
            "application/json",
            forHTTPHeaderField: "Content-Type"
        )
        request.setValue(
            "\"" + idempotencyKey + "\"",
            forHTTPHeaderField: "Idempotency-Key"
        )
        request.httpBody = try JSONEncoder().encode(draft)

        let (data, response) = try await session.data(
            for: request
        )
        guard let http = response as? HTTPURLResponse else {
            throw NoteNetworkError.invalidResponse
        }
        guard (200...299).contains(http.statusCode) else {
            throw NoteNetworkError.httpStatus(http.statusCode)
        }
        return try JSONDecoder().decode(
            CreatedNote.self,
            from: data
        )
    }
}
~~~

URL `api.example.org` và endpoint là **giả định đào tạo**, không phải server có sẵn. HTTP auth (token trong Keychain hoặc auth service), certificate policy, refresh token, retry, body validation và mapping response đều cần tích hợp vào sản phẩm thật.

Ví dụ cố tình ném `httpStatus` chung cho mọi response không thành công: lớp cao hơn **chưa được phép** tự suy đoán mọi lỗi có nghĩa server chưa commit. Trong một triển khai hoàn chỉnh, repository parse **problem details/status endpoint** theo hợp đồng để chuyển thành `definitive rejection`, `in progress` hoặc `unknown`.

### 12.2. Cancellation thực tế của URLSession

`URLSession.data(for:)` là API bất đồng bộ. Khi task Swift đang await bị hủy, đường thực thi có thể kết thúc bằng lỗi cancellation tương ứng; code có thể xử lý `CancellationError` hoặc lỗi `URLError.cancelled` tùy API/đường hủy. Cả hai phải được hiểu là **client stop**, không phải chứng cứ **server rollback**.

Với `URLSessionTask` truyền thống, `cancel()` **trả về ngay** sau khi đánh dấu yêu cầu hủy; callback hoàn tất hoặc một số callback khác có thể xuất hiện trước khi hệ thống ghi nhận hủy hoàn toàn. Đừng cập nhật màn hình cũ chỉ dựa vào callback sau khi người dùng đã mở form mới. Tài liệu: [Apple — URLSessionTask.cancel()](https://developer.apple.com/documentation/foundation/urlsessiontask/cancel%28%29).

### 12.3. UIKit ViewController có vòng đời khác workflow

Nếu dùng UIKit, nút Gửi có thể đặt:

~~~swift
@IBAction func didTapSave(_ sender: UIButton) {
    model.submit(title: titleField.text ?? "",
                 body: bodyField.text ?? "")
}

@IBAction func didTapStopWaiting(_ sender: UIButton) {
    model.stopWaiting()
}
~~~

View controller nên **render `phase` và disable controls** theo trạng thái model, không tạo một `URLSessionTask` mới từ mọi callback. Nếu người dùng dismiss controller, app cần quyết định workflow kết thúc hay tiếp tục ở repository/coordinator; **không hủy ngầm một giao dịch thanh toán chỉ vì màn hình biến mất**.

### 12.4. Khi nào cần background URLSession?

Với upload/download file có yêu cầu tiếp tục khi app ở background, iOS có **background URLSession** với các quy tắc và giới hạn riêng. Không tự suy ra một `Task { try await URLSession.shared.data(for:) }` trong SwiftUI sẽ sống vô hạn khi app bị đình chỉ. Đối với công việc đồng bộ có thể trì hoãn, cân nhắc BackgroundTasks cùng hàng đợi bền vững.

Nếu người dùng bấm Hủy trong lúc upload background, app phải có **hợp đồng riêng về hủy transfer và cleanup server**. Một upload hoàn tất rồi được server xử lý thành đơn hàng/ghi chú không thể đảo ngược chỉ bằng `URLSessionTask.cancel()`.

## 13. Backend: idempotency phải được bảo vệ bằng transaction

Giao diện có thể ngăn nhiều lần bấm, nhưng **backend mới là nơi xác định hiệu ứng nghiệp vụ**. Một header `Idempotency-Key` chỉ có ý nghĩa nếu server **thực sự lưu, kiểm tra và áp dụng** nó.

### 13.1. Hợp đồng tối thiểu cho API tạo ghi chú

Ví dụ yêu cầu:

~~~http
POST /v1/notes HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "a7a86a7e-3220-4a5f-82cd-39cb69f05ef5"

{"title":"Kiểm tra thiết bị","body":"Kiểm tra cảm biến"}
~~~

Đây là ví dụ giao thức **không chứa token thật**. Máy chủ xác thực danh tính từ `Authorization`, xác định tenant/account từ phiên và chặn request không được phép. Idempotency key **không phải credential** và không được dùng để vượt quyền.

Hợp đồng backend cần nêu:

1. **Phạm vi key**: ví dụ `(tenantId, userId, HTTP method, route template, key)`, không dùng key làm định danh toàn cục độc lập auth khi sản phẩm đa tài khoản.
2. **Thời hạn lưu key/response**: ví dụ hệ thống lưu một khoảng do API công bố; client phải biết khi nào retry có thể tạo operation mới.
3. **Payload fingerprint**: cùng key nhưng payload khác cần trả lỗi theo contract, không âm thầm áp payload mới.
4. **Kết quả khi trùng đã hoàn thành**: trả cùng resource/result hoặc response nhất quán, không tạo bản ghi mới.
5. **Kết quả khi cùng key đang xử lý đồng thời**: có thể trả `409 Conflict`/`202 Accepted` hay một dạng in-progress khác được công bố; client không được tự tạo key mới.
6. **Status query**: nếu có, cho phép truy vấn `operationId`/resource ID để giải quyết timeout/cancel.
7. **Khả năng hủy thực**: nếu hỗ trợ, phải xác định chính xác các state được phép hủy và commit boundary.

### 13.2. Data model cho registry

Một mô hình đơn giản hóa:

~~~text
idempotency_registry(
    tenant_id,
    principal_id,
    operation_kind,
    idempotency_key,
    request_fingerprint,
    state,                 -- PROCESSING | COMPLETED | REJECTED
    result_resource_id,
    response_status,
    response_body_ref,
    created_at,
    expires_at,
    UNIQUE(tenant_id, principal_id,
           operation_kind, idempotency_key)
)

notes(
    id,
    owner_id,
    title,
    body,
    client_operation_id,  -- nếu domain chọn unique theo intent
    ...
)
~~~

Đây là **schema minh họa**, không phải migration SQL có thể chạy trực tiếp. Cần quyết định lưu response nhạy cảm ra sao, giữ bao lâu, access control, index/partition, isolation level và cleanup expired keys.

### 13.3. Pseudocode xử lý trong transaction

~~~text
authenticate + authorize
validate payload schema
fingerprint = canonicalFingerprint(payload)

BEGIN TRANSACTION
    claim (account, operation, idempotencyKey) atomically

    if key exists AND fingerprint differs:
        reject according to API contract

    if key exists AND state == COMPLETED:
        return/replay recorded result safely

    if key exists AND state == PROCESSING:
        return in-progress/conflict response

    create note with required unique business constraints
    record result for same idempotencyKey
COMMIT

return stable created resource ID
~~~

**Ranh giới quan trọng:** trong một DB transaction/locking design thực tế, không thể đơn giản `SELECT` xem key tồn tại rồi `INSERT` mà không có **unique constraint/atomic claim**, vì hai request có thể cùng thấy “chưa có key” và cùng tạo note. Việc đánh dấu PROCESSING có thể cần transaction ngắn riêng và worker sau đó; nếu thực hiện nhiều transaction, cần trạng thái phục hồi sau crash, lease/fencing và một **quy tắc duy nhất cho commit nội dung**. Pseudocode chỉ thể hiện **invariant**, không phải một implementation database hoàn chỉnh.

Nếu hệ thống gọi một **dịch vụ bên ngoài** (như cổng thanh toán), DB transaction nội bộ không thể tự làm thao tác bên ngoài trở thành exactly-once. Khi đó cần **idempotency ở dịch vụ downstream**, outbox/inbox, status reconciliation hoặc workflow/saga phù hợp.

### 13.4. Bảng xử lý key theo thời điểm

| Key | Payload | Trạng thái server | Kết quả nên có |
|---|---|---|---|
| K-1 mới | P-1 | Chưa từng nhận. | Thực hiện một lần, ghi kết quả. |
| K-1 lặp | P-1 | Đã COMPLETED. | Trả kết quả N-101 tương ứng, không tạo N-102. |
| K-1 lặp | P-1 | Đang PROCESSING. | Trả in-progress/conflict hoặc chờ theo policy, không xử lý song song lần hai. |
| K-1 lặp | P-2 khác | Đã tồn tại K-1 cho P-1. | Từ chối key reuse sai payload. |
| K-2 mới | P-1 giống nội dung. | Chưa có K-2. | Có thể là **ý định mới hợp lệ**; backend cần quy tắc business riêng nếu cấm nội dung trùng. |
| K-1 cũ | P-1 | Registry đã hết TTL. | **Có nguy cơ tạo mới** nếu không có business ID/constraint hoặc cơ chế reconciliation khác. |

### 13.5. HTTP semantics và IETF Idempotency-Key

Theo HTTP semantics, các phương thức `GET`, `HEAD`, `OPTIONS`, `PUT` và `DELETE` có ý nghĩa idempotent ở cấp phương thức; **`POST` không idempotent mặc định**, và `PATCH` cũng không được xem là idempotent mặc định. Điều này **không có nghĩa** gọi `DELETE` lần hai luôn trả cùng mã HTTP, hoặc `PUT` luôn không có tác dụng phụ log/telemetry; ý nghĩa là **hiệu ứng dự kiến trên tài nguyên** của việc lặp theo semantics.

Tại thời điểm **15/12/2026**, `draft-ietf-httpapi-idempotency-key-header-09` (công bố **21/11/2026**) là **Internet-Draft đang trong quá trình chuẩn hóa, chưa phải RFC chính thức**. Dự thảo mô tả header kiểu Structured Field String, key unique, TTL/fingerprint và các tình huống phản hồi `400` khi thiếu key bắt buộc, `422` khi tái dùng cùng key với payload khác, `409` khi trùng request đang được xử lý. **API thực tế phải theo contract đã công bố của chính server**; không buộc server đang vận hành phải dùng y hệt mọi mã lỗi trong bản dự thảo. [Nguồn IETF datatracker](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/).

### 13.6. Có nên đặt UUID vào body thay vì header?

Có thể nếu backend đã định nghĩa `clientOperationId` trong JSON hoặc một header khác; **bảo đảm nằm ở server invariant**, không nằm ở tên field. Một ID do client cấp có thể là **business unique key** của yêu cầu tạo tài nguyên và hữu ích để tra cứu sau timeout.

Tuy nhiên, không sử dụng cùng UUID cho **hai ý định khác nhau**; cũng không tạo key từ title/timestamp dễ đoán, vì hai người dùng có thể gửi cùng title vào cùng giây và tạo collision. Dùng UUID ngẫu nhiên/ID độ entropy đủ lớn, theo phạm vi và độ dài server công bố.

## 14. Timeout, retry và kết quả không xác định

### 14.1. “Không nhận được response” không đồng nghĩa “server không làm gì”

Trong hệ thống phân tán, mobile thường không phân biệt được:

1. Request không rời khỏi thiết bị.
2. Request đến server nhưng bị từ chối trước khi commit.
3. Server tạo bản ghi rồi response bị mất.
4. Server vẫn đang xử lý khi client timeout.
5. Server nhận request hai lần do retry từ lớp transport, gateway hoặc worker.

Vì vậy, thông báo **“Không thể tạo ghi chú”** sau một `SocketTimeoutException`/`URLError.timedOut` có thể gây hiểu lầm. Thông báo an toàn hơn là **“Không nhận được xác nhận; đang kiểm tra kết quả”** nếu API có khả năng tra cứu, hoặc **“Chưa xác định yêu cầu đã hoàn tất hay chưa”** khi không có status endpoint.

### 14.2. Retry cùng key, cùng payload, có kiểm soát

Một thuật toán retry hợp lý chỉ khi backend **đã công bố idempotency**:

~~~text
attempt = load persisted / in-memory (key, frozenPayload)

if another sender is processing same attempt:
    attach observer / wait; do not create request in parallel

send attempt with same key and payload

if definitive success:
    mark COMPLETED, store resource ID
else if definitive validation/auth rejection:
    mark rejected or require user action
else if timeout / transient network failure:
    mark UNCERTAIN
    wait backoff + jitter and retry same key,
    or query operation status
else if key is already PROCESSING:
    poll with backoff or follow server Retry-After policy
~~~

**Không retry vô hạn**: có giới hạn số lần trong một phiên, tổng thời gian, thời hạn của key và các điều kiện mạng/pin. Nếu server báo `429 Too Many Requests` hoặc `503 Service Unavailable` với `Retry-After`, client cần tuân theo contract và điều kiện phù hợp. Không coi tất cả `4xx` là transient; `401` cần giải quyết auth, `403` cần quyền, `422` do reuse sai payload là lỗi logic cần sửa.

### 14.3. Exponential backoff với jitter

Một quy tắc minh họa:

~~~text
baseDelay = 1 giây
maxDelay = 30 giây
retry 1: tối đa 1 giây + jitter theo policy
retry 2: tối đa 2 giây + jitter
retry 3: tối đa 4 giây + jitter
...
không vượt maxDelay và tổng retry budget
~~~

Các giá trị này là **giả định ví dụ**, không phải chuẩn chung. Random jitter giúp tránh hàng nghìn client đồng loạt retry đúng một thời điểm khi server hồi phục. Nhưng **jitter không biến POST thành idempotent**: phải giữ operation ID và đúng payload.

Nếu user đã nhấn Dừng chờ, một worker/background queue **không được tự chạy lại ngay sau đó** nếu sản phẩm đã cam kết tạm dừng queue. Trạng thái thao tác và quyền retry phải được lưu ở data layer, không phụ thuộc một cờ `isLoading` chỉ thuộc UI.

### 14.4. Status endpoint là cách giảm sự mơ hồ

Nếu backend có:

~~~http
GET /v1/operations/a7a86a7e-3220-4a5f-82cd-39cb69f05ef5
Authorization: Bearer <access-token>
~~~

Nó có thể trả:

| Trạng thái trả về | Ý nghĩa | UI tương ứng |
|---|---|---|
| `PROCESSING` | Server biết ý định, chưa có kết quả cuối. | Chờ và cho dừng theo policy. |
| `COMPLETED(noteId=N-101)` | Đã commit. | Hiển thị/điều hướng đến N-101. |
| `REJECTED(reason)` | Bị từ chối xác định, không commit theo contract. | Cho sửa/thử lại bằng ý định mới khi thích hợp. |
| `CANCELLED` | Server cam kết chưa thực hiện nghiệp vụ hoặc đã hoàn tác theo contract. | Mới có thể nói “Đã hủy”. |
| `NOT_FOUND` | Server không biết key hoặc record đã hết TTL/partition. | **Không chắc chắn** request chưa từng commit; kiểm tra expiry/correlation và fallback. |

**Phải xác thực/ủy quyền status endpoint**: nếu biết operation ID mà có thể xem thông tin của tài khoản khác thì đó là lỗ hổng bảo mật. Operation ID không được xem như token truy cập.

### 14.5. Không dựa vào HTTP status đơn độc

Ví dụ `201 Created` thường cho biết tạo thành công; `200 OK` có thể là kết quả replay; `202 Accepted` có thể chỉ có nghĩa server **đã nhận để xử lý sau** chứ chưa commit tài nguyên. Client cần parse **body có resource ID/status** đúng contract và không chuyển thẳng sang `Saved` chỉ vì status nằm trong khoảng 2xx.

Với một dịch vụ bất đồng bộ, nên phân biệt `ACCEPTED`, `PROCESSING` và `COMMITTED` để tránh báo “Đã lưu” trước khi công việc hoàn tất.

## 15. Offline-first: gửi trùng có thể xảy ra từ hàng đợi

Ứng dụng thường cần hỗ trợ tạo ghi chú khi mất mạng. Có hai thiết kế nghiệp vụ khác nhau:

### 15.1. Thiết kế A: chỉ tạo sau khi server xác nhận

Người dùng gửi khi offline → app thông báo **chưa thể gửi** và cho lưu nháp cục bộ nếu sản phẩm muốn. Không được báo “đã tạo trên máy chủ”. Khi user thử lại, sử dụng **cùng attempt key** nếu đó vẫn là cùng ý định.

Thiết kế này đơn giản cho các tác vụ phải có server authorization tức thì, nhưng có thể làm trải nghiệm kém ở nơi mạng không ổn định.

### 15.2. Thiết kế B: local commit rồi đồng bộ sau

Người dùng nhấn Lưu:

1. Client tạo **`clientOperationId`** và snapshot dữ liệu.
2. Trong một transaction local, lưu ghi chú với **local ID** và mục outbox `PENDING` mang cùng operation ID.
3. UI thông báo **“Đã lưu trên thiết bị · Chờ đồng bộ”** — đây là kết quả **local**, không phải server success.
4. Scheduler xử lý outbox theo network constraints, gửi **cùng key + payload**.
5. Khi server trả ID/chấp nhận revision, repository gắn local record với server record, tránh tạo bản sao trong danh sách.
6. Nếu response mất, outbox vẫn giữ `UNCERTAIN` hoặc `RETRYABLE` và lần sau dùng lại **cùng key**, không tạo ý định mới.
7. Nếu user xóa ghi chú local trước khi sync, tạo quy tắc hủy outbox/tombstone rõ; nếu request đã tới server, có thể phải gửi command xóa/compensating operation.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Form
    participant DB as Local DB + outbox
    participant W as Worker / Sync service
    participant API as Backend
    U->>UI: Nhấn Lưu
    UI->>DB: Transaction(local note, operation K-1)
    DB-->>UI: Local commit OK
    UI-->>U: Đã lưu trên thiết bị
    Note over UI,W: UI có thể đóng hoặc app bị tái tạo
    W->>DB: Claim pending K-1
    W->>API: POST(K-1, frozen payload)
    API-->>W: ACK N-101 / unknown
    W->>DB: Update outbox, reconcile local ID
    DB-->>UI: Phát trạng thái mới khi UI hoạt động
~~~

**Quan trọng:** nếu client tạo một bản ghi local rồi server tạo một bản khác, UI có thể hiển thị trùng dù backend chỉ xử lý một request. Cần có **mapping localID ↔ serverID** và quy tắc merge để danh sách thể hiện **một thực thể logic**, không append hai lần.

### 15.3. Android WorkManager

WorkManager phù hợp với **công việc có thể trì hoãn và cần chạy đáng tin cậy theo chính sách OS**, ví dụ đồng bộ outbox khi có mạng. Một thiết kế có thể dùng:

~~~kotlin
val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "sync-notes-outbox",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

`SyncNotesWorker` là Worker do app định nghĩa, không có trong SDK mặc định. `ExistingWorkPolicy.KEEP` tránh enqueue unique work mới khi đã có work đang chờ/chạy, **nhưng không tự bảo đảm mọi item outbox thêm sau đó đều được xử lý**. Worker phải đọc queue hiện hành và scheduler cần bảo đảm vẫn có một lượt xử lý khi cần sau khi work hiện tại kết thúc. Dùng DB claim/lease để tránh hai Worker/instance cùng gửi một operation.

**WorkManager không cam kết chạy chính xác vào một thời điểm**. Nó cũng không biến `cancelWorkById` thành rollback của request server đã commit.

### 15.4. iOS BackgroundTasks và URLSession

iOS hỗ trợ `BGTaskScheduler` cho một số công việc có thể trì hoãn và background `URLSession` cho những loại transfer thích hợp. Cơ chế nào đúng phụ thuộc loại request, thời lượng, app lifecycle, năng lượng, điều kiện mạng và OS.

Nếu một ghi chú đã được local commit, dữ liệu/outbox phải **tồn tại ngoài SwiftUI View và Swift Task đang hiển thị**. Một lần background task không được chạy hoặc bị OS kết thúc thì dữ liệu vẫn còn để sync về sau. Đừng dựa vào `onDisappear` của SwiftUI để lưu duy nhất operation ID; tiến trình có thể bị kết thúc trước callback hoặc không có đủ thời gian để flush.

### 15.5. Người dùng chọn Hủy khi outbox đã tồn tại

Cần chính sách rõ ràng:

| Outbox state | Nút có thể hiển thị | Hậu quả dự kiến |
|---|---|---|
| `PENDING_NOT_SENT` | “Bỏ yêu cầu gửi” nếu sản phẩm cho phép. | Có thể xóa pending operation **trong transaction** khi chắc chắn chưa bị Worker claim/gửi. |
| `CLAIMED/IN_FLIGHT` | “Dừng chờ”, “Yêu cầu hủy”. | Không bảo đảm server chưa nhận; cần reconcile. |
| `COMMITTED` | “Xóa ghi chú”/“Hoàn tác” nếu nghiệp vụ hỗ trợ. | **Một nghiệp vụ mới** với auth/idempotency riêng, không đơn thuần cancel network. |
| `UNCERTAIN` | “Kiểm tra trạng thái” hoặc “Thử lại cùng yêu cầu”. | Giữ cùng key, xử lý đúng phạm vi TTL. |

Không để UI tự xóa mục outbox khi người dùng bấm Dừng chờ trong lúc Worker đã gửi request. Điều đó sẽ làm mất operation ID cần thiết để tra cứu và có thể gây **duplicate** khi người dùng gửi lại từ đầu.

## 16. Chuyển màn hình, nhiều cửa sổ, đăng xuất và session

### 16.1. Navigation không đồng nghĩa hủy nghiệp vụ

Khi user nhấn Back khỏi biểu mẫu:

- Nếu chỉ đang **tìm kiếm/gợi ý không có side effect**, có thể hủy request màn hình và bỏ kết quả đến muộn.
- Nếu đang **tạo ghi chú** nhưng chưa rõ server đã nhận chưa, cần quyết định: hiển thị xác nhận “Rời màn hình sẽ dừng theo dõi, yêu cầu có thể vẫn hoàn tất” hoặc tiếp tục xử lý trong coordinator.
- Nếu dữ liệu đã lưu offline vào outbox, rời màn hình **không xóa pending operation** trừ khi user có hành động bỏ bản nháp rõ ràng và được phép theo trạng thái outbox.

Trên Android, `onDestroyView` của Fragment có thể xảy ra khi còn ViewModel hoặc repository. Trên iOS, `onDisappear`/`viewDidDisappear` không chứng minh toàn app đã kết thúc. **Không đặt mọi hành động hủy server trong lifecycle callback của một view**, trừ khi đúng ngữ nghĩa sản phẩm.

### 16.2. Nhiều cửa sổ hoặc nhiều entry point

Trên iPadOS, hai window scenes có thể mở cùng màn hình tạo ghi chú; trên Android, notification, deep link, Activity hoặc Worker có thể cùng gọi service. Một state holder riêng cửa sổ **không thể ngăn** operation được gửi từ cửa sổ khác.

Chiến lược:

1. **Mỗi ý định người dùng có operation ID riêng**. Hai ý định thực sự khác nhau được phép tồn tại.
2. Nếu cùng **một workflow/session command** được hiển thị ở hai nơi, chúng phải nhận **cùng operation ID** từ shared coordinator/repository.
3. Backend dùng unique key theo account/operation để loại hiệu ứng lặp trong phạm vi hợp đồng.
4. Không dùng `globalIsSubmitting` cấm toàn ứng dụng tạo **mọi** ghi chú; điều đó có thể khóa những ý định độc lập.

### 16.3. Đăng xuất/đổi tài khoản trong khi đang gửi

Một request gửi bằng token của tài khoản U1 có thể nhận response sau khi người dùng đăng xuất và đăng nhập U2. Nếu callback U1 cập nhật màn hình U2 hoặc cache dùng chung mà không phân vùng, đây là rủi ro riêng tư.

Nên:

- Partition operation registry/outbox/cache theo **tenant/account**; không lấy account ID từ form để quyết định quyền.
- Khi logout, áp chính sách rõ cho pending operation: dừng, giữ an toàn cho lần đăng nhập lại hoặc xóa dữ liệu cục bộ theo yêu cầu.
- Chỉ trình bày kết quả trên UI nếu **session/operation identity** còn phù hợp.
- Không phát token/authorization header vào log; client phải lấy credential runtime qua auth service.
- Backend luôn xác thực/ủy quyền cho tạo, truy vấn status và hủy operation.

### 16.4. Không lưu mã bí mật trong key

Idempotency key là một **correlation value**, không phải access token. Hãy dùng UUID ngẫu nhiên hoặc ID theo policy server, **không nhét JWT, email, mật khẩu hoặc payload cá nhân vào key**. Log telemetry tối thiểu, redaction theo chính sách, và giới hạn quyền đọc registry/operation status.

## 17. UX và accessibility cho gửi/hủy

Một biểu mẫu có thể tránh trùng request về mặt kỹ thuật nhưng vẫn khiến người dùng thao tác sai nếu trạng thái không rõ. Thiết kế nên:

- **Phản hồi ngay:** khi nhấn Gửi, button chuyển sang disabled/progress đủ nhanh.
- **Dùng lời rõ nghĩa:** “Đang gửi”, “Đã tạo ghi chú”, “Đã dừng chờ; trạng thái máy chủ chưa rõ”, tránh chỉ đổi màu xanh/đỏ.
- **Không làm spinner quay vô hạn**: có timeout/chế độ kiểm tra khi backend chưa phản hồi; nêu kỳ vọng thao tác.
- **Chọn tên nút Hủy chính xác**: “Dừng chờ” nếu chỉ cancel mạng, “Hủy yêu cầu” nếu server có cancel API với xác nhận.
- **Đừng xóa draft ngay khi click**: chỉ reset khi có kết quả local/server thích hợp và đã lưu an toàn. Với Unknown, giữ bản nháp và operation ID.
- **Có đường tiếp tục:** “Kiểm tra trạng thái”, “Thử lại cùng yêu cầu” hoặc “Quay về danh sách”; không để user kẹt ở màn hình đỏ.
- **Giữ focus đúng chỗ:** khi validation lỗi, chuyển focus hợp lý đến trường đầu tiên cần sửa; khi submit, không làm layout nhảy và mất khả năng đọc trạng thái.
- **Tôn trọng Dynamic Type/font scale:** text lỗi/trạng thái có thể dài; nút Gửi/Dừng chờ phải có vùng chạm đủ lớn, không chồng lên nhau.

### 17.1. Trình đọc màn hình

Trên Android, các trạng thái có thể được diễn đạt bằng Text và semantics/live region `polite` khi thực sự cần thông báo một kết quả quan trọng. Trên iOS, SwiftUI accessibility values hoặc `UIAccessibility` notifications có thể thông báo kết quả phù hợp. **Không đọc to từng phần trăm tiến trình mạng** hoặc spam một thông báo “Đang gửi” trên mỗi recomposition.

Không chỉ dùng màu: một nút chuyển đỏ sang xanh hoặc spinner biến mất **không đủ** để truyền “đã lưu”. Các nhãn accessible và nội dung hiển thị phải khớp trạng thái domain.

### 17.2. Viết thông báo phù hợp mức độ chắc chắn

| Điều client thực sự biết | Thông báo nên dùng | Thông báo gây hiểu nhầm |
|---|---|---|
| Request vừa khởi tạo. | “Đang gửi yêu cầu”. | “Đã lưu”. |
| Local Room/Core Data đã commit, backend chưa nhận. | “Đã lưu trên thiết bị; chờ đồng bộ”. | “Đã đồng bộ”. |
| Server xác nhận tạo N-101. | “Đã tạo ghi chú N-101”. | “Có thể đã lưu”. |
| User nhấn cancel networking. | “Đã dừng chờ; kết quả phía máy chủ chưa rõ”. | “Đã hủy tạo ghi chú”. |
| Timeout sau khi gửi body. | “Không nhận được xác nhận; kiểm tra hoặc thử lại cùng yêu cầu”. | “Máy chủ chắc chắn không tạo”. |
| Server xác nhận cancel trước commit. | “Yêu cầu đã được hủy”. | “Đang chờ hủy”. |

Người dùng cần biết **điều gì đã xảy ra, điều gì chưa chắc chắn và thao tác tiếp theo là gì**. Thông tin chính xác làm giảm động cơ bấm Gửi lặp vì lo ứng dụng không phản hồi.

## 18. Bảo mật và quyền riêng tư

### 18.1. Idempotency không thay authorization

Một API có thể nhận key K-1 của U1 và lưu kết quả. Nếu U2 đoán hoặc lấy được K-1, server **không được trả nội dung/response nhạy cảm của U1**. Registry phải scope theo auth principal/tenant, hoặc ít nhất kiểm tra quyền trước khi replay response.

Những lỗi thường gặp:

- Đưa `idempotencyKey` vào URL chia sẻ hoặc analytics một cách không cần thiết.
- Chỉ kiểm tra key mà không kiểm tra user/account khi truy vấn status.
- Lưu raw request body có PII trong registry/log quá lâu.
- Tin thông tin `userId` từ client thay vì auth session.
- Dùng một key giống nhau cho thao tác khác nhau vì sinh từ `title`/timestamp.
- Để HTTP client tự retry các thao tác nhạy cảm bằng một key mới mà không báo use case.

### 18.2. Kiểm soát tài nguyên và lạm dụng

Kẻ tấn công có thể tạo hàng triệu key khác nhau để buộc backend lưu nhiều registry rows hoặc tạo nhiều request. Server cần:

- Rate limiting/quotas theo account, client và loại endpoint.
- Giới hạn độ dài, định dạng header và payload.
- TTL/cleanup registry nhất quán với retry window được công bố.
- Unique constraints và atomic claim chống race.
- Quan sát số request có cùng key, key mismatch, in-progress conflicts và error rate.
- Chặn hành vi retry storm khi mạng phục hồi; dùng backoff/jitter.

**Idempotency chỉ giúp chống lặp cùng key**, không tự chống spam nhiều key hoặc business abuse.

### 18.3. Mã hóa và vòng đời lưu pending operation

Khi lưu outbox/draft offline, áp dụng cơ chế bảo vệ dữ liệu phù hợp (Android Keystore khi cần quản lý khóa, iOS Keychain cho credential, data protection cho file, và bảo mật database theo threat model). Không đưa access token vào saved instance state/NSUserActivity/route params. Khi user logout hoặc đổi tài khoản, pending operation phải được xử lý theo chính sách dữ liệu và quyền riêng tư.

**Không hứa dữ liệu được bảo vệ chỉ vì dùng Room hoặc Core Data**: đó là lớp persistence, không tự giải quyết mọi yêu cầu mã hóa, thiết bị bị chiếm quyền hoặc chia sẻ dữ liệu giữa tài khoản.

## 19. Ma trận kiểm thử: phải chủ động tạo race và lỗi mạng

### 19.1. Các trường hợp quan trọng

| Tình huống | Cách kiểm thử | Kết quả mong muốn |
|---|---|---|
| **Double tap liên tiếp** | Hai event Gửi trong cùng frame/trước khi StateFlow cập nhật UI. | Một attempt, một request trong state holder, một key. |
| **Enter + click Gửi** | Hai handler khác nhau cùng submit. | Không tạo thêm attempt. |
| **Màn hình recompose** | Đổi theme, loading, font scale khi đang gửi. | Không sinh request mới vì render. |
| **Rotation/activity recreation** | Gửi rồi xoay màn hình. | Không nhân đôi; state được giữ/khôi phục theo scope. |
| **Rời màn hình** | Navigate back khi network pending. | Behavior theo policy; không báo cancel server giả. |
| **Cancel trước khi request đi** | Fake network chặn ở bước đầu, gọi cancel. | Nếu đã xác nhận không gửi, có thể hủy theo contract; UI không mất draft. |
| **Cancel sau server commit** | Server tạo note, response đến chậm; user nhấn Dừng. | Client có thể Uncertain, status/retry tìm được note đã tạo. |
| **Timeout trước khi response về** | Cho server commit rồi drop response. | Retry **cùng key/payload**, không tạo note mới. |
| **Retry với key cũ/payload cũ** | Gửi K-1/P-1 hai lần. | Tối đa một hiệu ứng tạo note trong phạm vi TTL/contract. |
| **Retry key cũ/payload mới** | Gửi K-1/P-2 sau P-1. | Backend từ chối reuse sai payload, không đổi nội dung note cũ. |
| **Hai POST cùng key đồng thời** | Dùng barrier để hai request tới server gần như cùng lúc. | Atomic claim/unique constraint chặn hai commit. |
| **Hai key khác nhau/same payload** | Gửi K-1/P-1 rồi K-2/P-1 như hai ý định hợp lệ. | Tạo hai note nếu domain cho phép; không dedupe nhầm theo title. |
| **HTTP 409 đang xử lý** | Request thứ hai K-1 khi đầu tiên PROCESSING. | UI giữ pending, backoff/status, không đổi key. |
| **HTTP 422 khác payload** | Reuse K-1 với P-2. | Thông báo lỗi logic/hợp đồng, không retry tự động vô hạn. |
| **HTTP 401/403** | Token hết hạn hoặc account không đủ quyền. | Xác thực/ủy quyền lại khi phù hợp, không leak response. |
| **HTTP 500 sau commit** | Server commit nhưng gateway báo 500. | Không khẳng định chưa tạo; reconciliation theo key. |
| **Process death** | App bị hệ thống kết thúc khi outbox pending. | Operation ID + payload còn trong DB, không tạo UUID mới khi restart. |
| **Hai worker** | Queue được xử lý đồng thời từ hai consumer. | Claim/lease + server idempotency, không duplicate. |
| **Offline → online** | Mất mạng sau local commit rồi nối lại. | Một note logic, status PENDING → SYNCED, không append bản sao. |
| **User logout/login account khác** | Response của U1 về khi UI thuộc U2. | Không ghi data/cache hoặc UI sang tài khoản sai. |
| **Nhiều cửa sổ** | Hai scene cùng theo dõi một operation. | Cùng status theo owner, không sinh hai intent khi dùng cùng command. |
| **Accessibility** | TalkBack/VoiceOver đọc nút Gửi/Dừng, text Unknown. | Có tên và trạng thái rõ, không chỉ đổi màu/progress. |

### 19.2. Android: unit test double tap với fake repository

Một fake repository có thể **giữ request chưa hoàn tất** để mô phỏng mạng chậm:

~~~kotlin
class DeferredCreateRepository : CreateNoteRepository {
    val observedKeys = mutableListOf<String>()
    val deferred = CompletableDeferred<CreatedNote>()

    override suspend fun create(
        draft: NoteDraft,
        idempotencyKey: String
    ): CreatedNote {
        observedKeys += idempotencyKey
        return deferred.await()
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class CreateNoteViewModelTest {

    @Test
    fun doubleTapStartsOneRequest() = runTest {
        val dispatcher = StandardTestDispatcher(testScheduler)
        Dispatchers.setMain(dispatcher)
        try {
            val fake = DeferredCreateRepository()
            val vm = CreateNoteViewModel(fake)

            vm.submit("Kiểm tra thiết bị", "Ghi chú")
            vm.submit("Kiểm tra thiết bị", "Ghi chú")
            runCurrent()

            assertEquals(1, fake.observedKeys.size)
            fake.deferred.complete(CreatedNote("N-101"))
            advanceUntilIdle()
            assertEquals(
                SubmitUiState.Saved("N-101"),
                vm.ui.value
            )
        } finally {
            Dispatchers.resetMain()
        }
    }
}
~~~

Ví dụ dùng `kotlinx-coroutines-test`, JUnit/kotlin-test, AndroidX ViewModel và các import tương ứng. Trong test suite thực tế, nên có một `MainDispatcherRule` hoặc một cơ chế thiết lập dispatcher thống nhất thay vì cài/khôi phục Main thủ công trong mọi test. Test này tập trung vào **một ViewModel instance**; nó không chứng minh backend idempotency hay process death.

### 19.3. Test hủy và giữ key

Một test bổ sung cần:

1. Fake request đầu tiên ghi lại key K-1 rồi **treo ở một suspend point có hỗ trợ cancellation**.
2. User nhấn Dừng, fake coroutine nhận cancel; ViewModel chuyển `Uncertain`.
3. Sau khi job cũ kết thúc, user nhấn retry **cùng payload**.
4. Fake ghi nhận request thứ hai cũng dùng **K-1**, không sinh UUID mới.
5. Giả lập backend trả lại `CreatedNote("N-101")`; UI chuyển `Saved("N-101")`.
6. Đổi payload khi K-1 còn Uncertain phải **không lặng lẽ gửi K-1 với payload khác**.

Với code ở mục 6, lưu ý retry chỉ được bắt đầu khi `inFlight` cũ đã hoàn tất; dùng test dispatcher và điều khiển thứ tự scheduler để quan sát chính xác race. Không gọi `Thread.sleep()` để mong “đủ thời gian” ở unit test coroutine.

### 19.4. Integration test backend: đồng thời thật

Unit test fake không thay thế một integration test đánh vào **database/HTTP thật ở môi trường cô lập**:

~~~text
Start barrier: chặn hai request trước khi server claim idempotency key.
Client A và B cùng gửi (U-17, POST /notes, K-1, P-1).
Nhả barrier đồng thời.
Đợi cả hai response theo policy.
Query database: có đúng 1 note liên quan operation K-1.
Query idempotency registry: 1 result/operation, không có trạng thái kẹt.
Gửi retry K-1/P-1: nhận cùng note N-101.
Gửi K-1/P-2: reject, không sửa N-101.
~~~

Nếu server chạy nhiều instance, test qua load balancer để xác minh **shared registry/DB unique constraint**, không chỉ khóa trong memory của một process.

### 19.5. iOS: test Swift concurrency và URLSession

Với `URLSession`, có thể dùng custom `URLProtocol` cho một `URLSessionConfiguration` kiểm thử để giả lập delayed response, dropped connection, HTTP 409/422 hoặc cancellation. Với `@MainActor CreateNoteModel`, dùng mock `NoteCreating` lưu key và trả kết quả theo điều khiển của test.

Các assertion cần có:

- Hai lần gọi `submit()` khi `busy` đúng tạo một invocation.
- `stopWaiting()` kích hoạt cancel task, **giữ unresolved key** và không báo server rollback.
- Retry cùng draft dùng lại key; gửi draft khác không âm thầm dùng lại key.
- Callback cũ không đổi phase của một operation mới.
- Model bị bỏ khỏi UI nhưng request có policy rõ; không giữ `UIViewController` trong HTTP delegate quá lifetime.
- VoiceOver/XCUITest thấy nút và trạng thái đúng. `isHittable` của nút không thay thế test backend exactly-once.

### 19.6. Dấu hiệu cần log/telemetry

Một log không nhạy cảm có thể ghi:

~~~text
event=note_submit_attempt
operation_id_hash=...
source=form_button
phase=submitting
retry_count=1
network_state=online
outcome=unknown_timeout
elapsed_ms=...
~~~

Không ghi trực tiếp toàn bộ note body, access token hoặc request URL có dữ liệu riêng tư. Khi phân tích duplicate, xem theo **operation ID, account scope, server note ID và thời điểm commit**. Một alert “có hai HTTP request” không đủ kết luận có hai ghi chú; ngược lại, một HTTP request cũng có thể bị một backend implementation sai ghi hai lần.

## 20. Bài thực hành có dữ kiện: form tạo ghi chú khi mạng chậm

### 20.1. Bối cảnh hệ thống

Đội Android/iOS phát triển biểu mẫu **Tạo ghi chú** cho tài khoản `U-17`. Backend hỗ trợ idempotency theo phạm vi `(U-17, POST /v1/notes, key)`, lưu key **24 giờ** trong tình huống bài tập, và trả kết quả đã commit của cùng key khi retry cùng payload trong TTL. Mỗi lần tạo thành công nhận một server note ID.

**Giả định bài tập:**

| Thông tin | Giá trị |
|---|---|
| Payload P-1 | `title="Kiểm tra thiết bị"`, `body="Cảm biến và pin"` |
| Key của ý định 1 | `K-101` |
| Payload P-2 | `title="Kiểm tra thiết bị - lần 2"`, `body="Cảm biến và pin"` |
| Key của ý định 2 (nếu user chủ ý tạo mới) | `K-202` |
| User | `U-17` |
| Server ID đã commit cho K-101/P-1 | `N-9001` |
| TTL của registry trong bài | **24 giờ**, bắt đầu theo policy server khi key được nhận |
| Endpoint tra cứu | `GET /v1/operations/{key}`, xác thực theo user |

Đây là **dữ liệu giả định học tập**, không phải quy định TTL 24 giờ cho mọi dịch vụ và không phải key có đủ entropy để dùng production. Ở hệ thống thật, sử dụng ID ngẫu nhiên đủ mạnh, không dùng `K-101` theo chuỗi tăng dễ đoán.

### 20.2. Chuỗi sự kiện

| Thời điểm | Sự kiện | Quan sát ở client |
|---|---|---|
| `t0` | User bấm Tạo ghi chú với P-1; client sinh K-101. | State `Submitting`. |
| `t1` | Server nhận POST(K-101,P-1), tạo và commit N-9001. | Chưa nhận response. |
| `t2` | Response bị mất; client timeout. | State `Unknown`. |
| `t3` | User bấm “Dừng chờ”. | Client không thể tự rollback N-9001. |
| `t4` | User bấm “Thử lại cùng yêu cầu” với P-1. | Client phải giữ **K-101**. |
| `t5` | Backend replay kết quả N-9001. | Client xác nhận thành công; không tạo note thứ hai. |
| `t6` | User sửa tiêu đề thành P-2 và chọn “Tạo ghi chú khác”. | Đây là **ý định mới**; dùng K-202. |
| `t7` | Một worker cũ cố gửi K-101/P-1. | Backend trả cùng N-9001, không tạo bản ghi mới trong TTL. |

### 20.3. Nhiệm vụ

1. Vẽ state machine của form cho `t0–t7`; chỉ rõ lúc nào user có thể sửa, retry, dừng chờ và tạo ý định mới.
2. Ở `t2`, tại sao không nên hiển thị “Tạo ghi chú thất bại” như một kết luận chắc chắn?
3. Ở `t3`, `Job.cancel()` hoặc `Task.cancel()` có xóa N-9001 được không? Muốn thật sự hủy nghiệp vụ cần backend hỗ trợ gì?
4. Ở `t4`, dùng key nào và payload nào? Điều gì xảy ra nếu dùng K-202 thay K-101?
5. Nếu request K-101/P-2 được gửi ở `t4`, server cần xử lý thế nào?
6. Khi user chọn tạo ghi chú **khác** ở `t6`, tại sao dùng key mới là đúng thay vì cấm mọi ghi chú có title gần giống?
7. Viết pseudocode guard cho Kotlin ViewModel và Swift state holder để hai tap liên tiếp khi request đang chạy chỉ tạo một invocation.
8. Viết ví dụ HTTP request có header idempotency đúng với contract của backend và không chứa credential trong key.
9. Tạo kế hoạch test khi server đã commit nhưng mạng làm mất response, gồm test hai request cùng key đến đồng thời.
10. Đưa ra hướng lưu operation ID và payload nếu form hỗ trợ offline-first, đồng thời giải thích cách dọn queue khi user chọn Hủy.
11. Sau 48 giờ, client tìm thấy một unresolved attempt K-101, trong khi bài tập chỉ bảo đảm TTL 24 giờ. Có thể retry mà chắc chắn không tạo trùng không?
12. User logout U-17 và login U-18 ngay trước khi callback K-101 về. UI và backend phải kiểm tra những gì?

### 20.4. Gợi ý giải và kết quả đúng

1. `t0–t1` là Submitting; `t2–t3` Uncertain; `t4` retry cùng attempt; `t5` Saved(N-9001); `t6` mới bắt đầu K-202/P-2, không trộn payload/key với attempt cũ.
2. Vì response bị mất **sau commit**. Client chỉ chắc **không nhận xác nhận**, không biết server chưa tạo.
3. Không. Cancel client chỉ yêu cầu dừng network/task; backend muốn hủy thật phải có command/cancel API, state machine và bảo đảm giao dịch chưa commit hoặc có compensating operation được xác nhận.
4. Dùng **K-101/P-1**. Dùng K-202/P-1 có thể được backend coi là ý định mới và tạo một ghi chú khác.
5. **Từ chối reuse sai payload**, không ghi đè nội dung của N-9001. Trong hợp đồng theo IETF draft, có thể trả `422`.
6. Một người dùng có quyền tạo hai ghi chú nội dung tương tự. Phân biệt **cùng ý định retry** và **ý định mới**, dùng operation ID tương ứng.
7. Guard ở state holder trước khi launch; UI chuyển submitting ngay; single-flight theo owner, backend giữ idempotency khi có nhiều đường gửi.
8. Header có key theo syntax server; draft IETF dùng Structured Field String `"K-101"` (trong thực tế dùng UUID). Authorization riêng, không đưa token hoặc email vào key.
9. Server fake trả timeout sau khi commit; retry cùng key và đếm số note = 1. Test concurrency bằng barrier/unique constraint, không chỉ click một lần.
10. Lưu local note/outbox với operation ID và frozen payload trong transaction; worker gửi cùng key. Nếu chưa gửi có thể xóa queue theo policy; nếu đã in-flight phải reconcile, không tự xóa mất ID.
11. **Không thể cam kết**. TTL hết nghĩa là server có thể không còn registry K-101. Cần status lookup/business key/tra cứu theo clientOperationId hoặc giải quyết thủ công, không retry mù với giả định vẫn được dedupe.
12. Operation và cache thuộc U-17; không render response trên màn hình U-18, không truy vấn status K-101 bằng quyền U-18 nếu không được phép. Backend xác thực theo principal/tenant.

### 20.5. Điều kiện nghiệm thu của thực hành

- Hai tap gần nhau tạo **một request tại ViewModel/state holder**.
- Retry sau timeout/cancel sử dụng **cùng key và payload** cho cùng intent.
- Backend dùng **atomic claim** và business constraints, không tạo hai bản ghi khi request song song.
- UI phân biệt local saved, server committed, Unknown và server-confirmed Cancelled.
- User có đường **tra cứu/trợ giúp** khi kết quả không rõ; không bị buộc tạo key mới để “thử xem”.
- Draft/pending ID không mất khi UI thay đổi cấu hình hoặc app bị tạo lại theo yêu cầu offline-first.
- Test kết quả đến muộn, logout và hai entry point không làm rò thông tin hoặc thay UI sai.

## 21. Các lỗi thường gặp khi triển khai biểu mẫu bất đồng bộ

| Sai lầm | Tại sao nguy hiểm? | Cách sửa |
|---|---|---|
| Chỉ disable nút Gửi trong UI. | Callback khác, retry và process recreation vẫn tạo request. | Guard ở state holder, operation ID bền vững khi cần, backend idempotency. |
| Sinh UUID mới cho mỗi lần thử lại. | Một ý định có thể tạo nhiều bản ghi sau timeout. | Giữ cùng key + frozen payload cho retry cùng intent. |
| Sinh key từ title + thời gian đến giây. | Dễ collision, đoán được và không biểu diễn chính xác ý định. | UUID/random ID đủ entropy, theo contract server. |
| Dùng cùng key cho payload đã sửa. | Backend có thể trả kết quả cũ hoặc từ chối; dữ liệu khác không được gửi. | Không tái dùng key với payload khác, giải quyết pending cũ trước. |
| Coi mọi POST “chỉ được gọi một lần” nhờ debounce 300 ms. | Hai tap cách nhau hơn 300 ms vẫn có thể gửi hai POST. | Single-flight + idempotency, debounce chủ yếu cho truy vấn. |
| Gửi request trong thân Composable/SwiftUI body. | Render/recomposition có thể làm request lặp. | Gửi từ event/use case, không gắn số lần render với nghiệp vụ. |
| Gửi từ `onAppear`/`onCreate` mà không có command identity. | Màn hình bị dựng lại làm submit lặp. | Khôi phục pending state, không mặc định re-submit khi recreate. |
| Hủy Task rồi hiện “Đã hủy tạo”. | Server có thể đã commit. | Phân biệt cancel client, Unknown và cancel nghiệp vụ có xác nhận. |
| Bắt `Exception` và nuốt `CancellationException`. | Coroutine không phản ứng đúng tín hiệu hủy. | Ném lại cancellation; map lỗi khác đúng ngữ nghĩa. |
| Catch mọi `URLError` rồi hiển thị “Chưa tạo”. | Timeout/cancel không chứng minh server chưa commit. | Giữ key, truy vấn/retry cùng key. |
| Đổi nút về enabled ngay khi gọi `cancel()` dù job chưa kết thúc. | Job cũ và mới có thể chồng, response ghi UI sai. | Chờ job hoàn tất/serialize owner; phân biệt intent cũ và mới. |
| Bỏ operation ID khi client đóng màn hình. | Không biết retry có tạo trùng không. | Lưu pending attempt/outbox khi cần business durability. |
| Lưu `inFlight` chỉ trong RAM cho thao tác offline quan trọng. | Process death mất trạng thái. | Transaction local lưu key/payload/status trong database. |
| Đọc response thành công của K-1 để cập nhật UI K-2. | UI báo sai tài liệu, có thể lộ dữ liệu account khác. | Kiểm tra operation/session identity, lưu kết quả theo đúng owner. |
| Server chỉ `SELECT` key rồi `INSERT` mà không có unique constraint. | Hai request đồng thời có thể đều tạo bản ghi. | Atomic claim/unique key/transaction hoặc cơ chế phân tán có bảo đảm. |
| Server lưu key sau commit bằng thao tác rời rạc. | Crash giữa commit và lưu registry, retry tạo trùng. | Thiết kế transaction/outbox/unique business key và recovery rõ. |
| Server tin key do client đưa là token quyền. | Người khác biết key có thể đọc response/cancel operation. | Auth/authorization trên mọi endpoint kể cả replay/status/cancel. |
| Retry `409 in progress` bằng key mới. | Có thể tạo operation thứ hai trong lúc cái đầu vẫn chạy. | Giữ key, backoff/status check theo contract. |
| Retry không giới hạn khi gặp 401/403/422. | Storm, sai quyền, loop vô ích. | Phân loại lỗi, hạn mức retry và thao tác người dùng phù hợp. |
| WorkManager enqueue một lần và tưởng mọi outbox item mới đều được quét. | Item có thể bị bỏ sót khi worker đã/đang chạy. | Thiết kế scheduler + queue state/claim và drain strategy. |
| Hủy worker rồi xóa queue ngay. | Mất ID của request đã có thể tới server. | Giữ Unknown/reconcile nếu operation đã được gửi. |
| Trả `202 Accepted` là báo “Đã lưu xong”. | 202 có thể chỉ xác nhận nhận vào queue. | Theo dõi `PROCESSING`/`COMMITTED` theo backend contract. |
| Báo lỗi/tiến trình chỉ bằng spinner hoặc đổi màu. | Người dùng không biết có chờ/hủy/sửa được không. | Nhãn trạng thái, accessible feedback và hành động rõ. |

## 22. Checklist triển khai trước phát hành

### 22.1. Hợp đồng nghiệp vụ/API

- [ ] Đã xác định ý nghĩa cụ thể của **Gửi**, **Thử lại**, **Dừng chờ** và **Hủy nghiệp vụ**.
- [ ] Có một operation ID ổn định cho **mỗi ý định**; cùng intent retry giữ cùng key/payload.
- [ ] Backend công bố phạm vi key (user/tenant/endpoint), TTL, fingerprint và response khi trùng.
- [ ] Có atomic unique constraint/claim và quy tắc xử lý hai request đồng thời.
- [ ] Có cách tra cứu hoặc reconcile một request không nhận ACK nếu nghiệp vụ đòi hỏi.
- [ ] Không thông báo server committed dựa trên HTTP `202`, timeout hoặc local commit.
- [ ] Các thao tác nhạy cảm có auth/authorization, rate limit, business uniqueness và audit phù hợp.
- [ ] Nếu có API cancel nghiệp vụ, đã định nghĩa điều kiện **có thể hủy trước commit** và trạng thái được xác nhận.

### 22.2. Android

- [ ] UI gọi submit **chỉ từ event/command hợp lệ**, không từ recomposition.
- [ ] ViewModel/state holder chặn double tap ngay cả khi UI chưa kịp disable.
- [ ] `CancellationException` được propagate, timeout/unknown được phân loại riêng.
- [ ] Coroutines/network adapter hỗ trợ cancel đúng hợp đồng; không leak callback khi Fragment view bị hủy.
- [ ] UI dùng `collectAsStateWithLifecycle`/`repeatOnLifecycle` phù hợp owner.
- [ ] Nếu outbox tồn tại qua process death, Room và WorkManager giữ cùng key/payload; không mutate intent sau khi queue.
- [ ] Đã test `ExistingWorkPolicy`, retry scheduling và item thêm khi worker đang chạy.
- [ ] Đã thử rotation, Back, app background và thiết bị mất mạng.

### 22.3. iOS/iPadOS

- [ ] State holder có owner rõ, không tạo Task mới trong mọi `body`/`onAppear` vô điều kiện.
- [ ] `Task.cancel()` hoặc `URLSessionTask.cancel()` được hiểu là **hủy client**, không phải rollback server.
- [ ] UI được cập nhật theo main actor/đúng isolation; callback muộn không ghi vào scene/view đã đóng.
- [ ] Trong ứng dụng hỗ trợ nhiều window scenes, operation và form state có scope hợp lý.
- [ ] Nếu cần chạy nền, chọn background transfer/task API phù hợp và lưu pending operation bền vững.
- [ ] Đã test `URLSession` delayed response/cancellation và SwiftUI/UIKit lifecycle.
- [ ] Nút Gửi/Dừng chờ có nhãn, đủ vùng chạm và phản hồi VoiceOver rõ ràng.

### 22.4. Trải nghiệm, bảo mật và chất lượng

- [ ] Form validation rõ và không làm mất nội dung khi server từ chối.
- [ ] UI có state `Unknown` và đường kiểm tra/trợ giúp, không ép người dùng tạo key mới.
- [ ] Có giới hạn retry/backoff/jitter; tôn trọng `Retry-After` khi API dùng.
- [ ] Server status/operation ID không phơi dữ liệu account khác; token không nằm trong key/log.
- [ ] Có test **timeout sau commit**, **two concurrent POST**, **process recreation** và **logout mid-flight**.
- [ ] Dữ liệu offline có mapping local ID ↔ server ID và không xuất hiện hai item sau sync.
- [ ] Các test accessibility kiểm tra loading, lỗi và hành động Hủy bằng TalkBack/VoiceOver.
- [ ] Telemetry phân biệt request count, operation count và business record count, không dùng một chỉ số thay cho cả ba.
- [ ] Quy trình rollback/migration backend giữ tương thích của idempotency registry trong khoảng retry/TTL đã cam kết.

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao chỉ vô hiệu hóa nút Gửi sau khi nhận click vẫn không đảm bảo không có hai ghi chú giống nhau trên server?

**Câu 2.** Debounce 300 ms có thể hữu ích cho loại yêu cầu nào? Vì sao nó không đủ để chống tạo hai đơn hàng?

**Câu 3.** Một POST đã commit ở server nhưng response bị mất. Client timeout. Có thể khẳng định “server không tạo gì” không? Cần giữ dữ liệu nào để retry an toàn?

**Câu 4.** Hai request có cùng payload P-1 nhưng khác key K-1 và K-2. Khi nào đây có thể là hai ý định hợp lệ, và khi nào đó là lỗi do client?

**Câu 5.** Sau khi user sửa tiêu đề biểu mẫu, client gửi lại cùng key K-1 nhưng payload thay đổi. Server nên xử lý thế nào khi có fingerprint?

**Câu 6.** Khi gọi `Job.cancel()`, `Task.cancel()` hoặc `URLSessionTask.cancel()`, những điều gì được yêu cầu phía client? Những điều gì **không được đảm bảo** phía server?

**Câu 7.** Trong Kotlin, tại sao `catch (e: Exception) { ... }` có thể phá cơ chế cancellation nếu không xử lý `CancellationException`?

**Câu 8.** `viewModelScope` trên Android và `Task` của SwiftUI có thể thay thế outbox bền vững qua process death không? Vì sao?

**Câu 9.** Một app báo “Tạo thành công” ngay khi server trả HTTP `202 Accepted`. Điều gì có thể sai nếu backend là hệ xử lý bất đồng bộ?

**Câu 10.** Một server dùng `SELECT idempotency_key` rồi `INSERT note` nhưng không có unique constraint. Khi hai request đồng thời, lỗi nào có thể xảy ra?

**Câu 11.** WorkManager có một `UniqueWork` đang chạy. Một outbox item mới được thêm khi worker sắp kết thúc. Có thể khẳng định item mới chắc chắn được gửi chỉ vì dùng `KEEP` không?

**Câu 12.** Khi người dùng nhấn Hủy một request thanh toán đã gửi, UI nên nói gì nếu không có xác nhận từ hệ thống thanh toán? Làm thế nào để hủy nghiệp vụ thật sự?

**Câu 13.** Một response của operation U1/K-1 đến khi user đã logout U1 và login U2. Cần kiểm tra gì trước khi cập nhật UI và cache?

**Câu 14.** Idempotency key có phải là credential hay không? Vì sao backend vẫn cần rate limit, authorization và TTL?

**Câu 15.** Một unit test xác nhận ViewModel chỉ gọi repository một lần sau double tap. Tại sao cần thêm integration test hai request HTTP đến server đồng thời?

**Câu 16.** Vì sao không nên xóa pending outbox ngay khi người dùng chọn “Dừng chờ” trong lúc request đã in-flight?

### Đáp án gợi ý

1. UI chỉ là một entry point: keyboard, retry, worker, nhiều cửa sổ, process recreation và backend race vẫn có thể gửi trùng. Cần single-flight + operation identity + server idempotency.
2. Debounce phù hợp truy vấn tìm kiếm khi gõ. Nó không đảm bảo một tác động nghiệp vụ duy nhất qua thời gian, thiết bị hoặc retry.
3. Không. Server có thể đã commit. Giữ **cùng idempotency key và frozen payload**, hoặc tra cứu trạng thái server theo ID.
4. Hai key khác nhau có thể là hai lần user chủ ý tạo cùng nội dung. Nếu một lần retry do timeout dùng key mới thì đó là lỗi có thể sinh duplicate.
5. Từ chối key reuse với payload khác; theo dự thảo IETF có thể là HTTP `422`. Không tự ghi đè kết quả của K-1/P-1.
6. Yêu cầu hủy task/network phía client theo API; không bảo đảm body chưa đến server, transaction chưa commit hoặc được hoàn tác.
7. `CancellationException` là một tín hiệu đặc biệt của coroutine cancellation. Nuốt nó có thể khiến coroutine tiếp tục thao tác không còn thuộc owner; nên ném lại.
8. Không. Cả hai gắn lifetime thực thi; process death có thể làm mất state in-memory. Cần database/outbox và scheduler cho thao tác phải tồn tại.
9. `202` có thể chỉ cho biết request được nhận vào queue, chưa tạo resource. Phải theo dõi trạng thái COMMITTED theo API contract.
10. Hai request có thể cùng đọc “chưa tồn tại” rồi cùng tạo note. Cần atomic claim, unique constraint và transaction/recovery phù hợp.
11. Không. `KEEP` chỉ giải quyết enqueue theo unique work policy; Worker/scheduler còn phải đảm bảo drain hoặc schedule lại khi có mục pending mới.
12. “Đã dừng chờ, giao dịch có thể vẫn hoàn tất; đang kiểm tra trạng thái”. Hủy thật phải thông qua endpoint/workflow hủy server với quyền, điều kiện và xác nhận.
13. So account/tenant/session, operation identity và quyền. Không render/copy dữ liệu của U1 vào UI/cache U2.
14. Không. Key dùng tương quan/dedupe; backend vẫn xác thực user và phòng lạm dụng nhiều key, hết TTL hoặc suy đoán key.
15. ViewModel guard không bảo vệ concurrent requests từ nhiều thiết bị/process/worker. Integration test kiểm tra backend atomic uniqueness thật.
16. Vì server có thể đã nhận hoặc commit. Xóa key/outbox làm mất khả năng reconcile, khiến user gửi lại với key mới và sinh trùng.

## 24. Tài liệu tham khảo và kết luận

### Android và Kotlin

- [Android Developers — Coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Side effects in Compose](https://developer.android.com/develop/ui/compose/side-effects)
- [Android Developers — Collect Flow in lifecycle-aware manner](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
- [Square Retrofit](https://square.github.io/retrofit/)
- [Square OkHttp](https://square.github.io/okhttp/)

### Apple, Swift và URL loading

- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession)
- [Apple Developer — URLSession.data(for:delegate:)](https://developer.apple.com/documentation/foundation/urlsession/data%28for%3Adelegate%3A%29)
- [Apple Developer — URLSessionTask.cancel()](https://developer.apple.com/documentation/foundation/urlsessiontask/cancel%28%29)
- [Apple Developer — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency)
- [Apple Developer — Task](https://developer.apple.com/documentation/swift/task)
- [Apple Developer — SwiftUI State and data flow](https://developer.apple.com/documentation/swiftui/state-and-data-flow)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background)

### HTTP và idempotency

- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [IETF HTTPAPI — Idempotency-Key HTTP Header Field (Internet-Draft)](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/)
- [IETF RFC 9651 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651)
- [IETF RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)

**Ghi chú cập nhật và phạm vi:** tại thời điểm bài được biên soạn (tháng 12/2026), tài liệu `Idempotency-Key` nói trên vẫn là **Internet-Draft**, không được mô tả như RFC đã hoàn tất. Một số dịch vụ thực tế có header, mã lỗi và TTL riêng. Các đoạn Kotlin/Swift/UI/HTTP trong bài là **mẫu giảng dạy**, lược bỏ import, cấu hình dependency, xác thực, quản lý key bền vững, kiểm thử các biến thể server và xử lý lỗi đầy đủ. Để triển khai production, phải kiểm tra tài liệu của SDK/backend đang sử dụng và test các kịch bản timeout sau commit, cancel race và process death trên hệ thống thật.

**Kết luận:** muốn ngăn gửi trùng phải phân biệt **ý định người dùng** với **số lần HTTP request được gửi**. UI guard và single-flight giúp người dùng không bấm gửi nhiều lần ngoài ý muốn; **idempotency key được giữ cùng payload**, cùng với atomic deduplication trên server, mới giúp retry an toàn khi response bị mất trong phạm vi hợp đồng. **Hủy coroutine/Task/URLSession request chỉ dừng hoặc yêu cầu dừng phía client, không chứng minh server đã rollback**. Thiết kế đúng phải có trạng thái **Unknown**, đường tra cứu/retry cùng intent, pending operation bền vững khi offline, phân quyền theo tài khoản và thông báo rõ ràng. Khi được kiểm thử với race, mạng chậm, thay đổi vòng đời và nhiều entry point, biểu mẫu Android/iOS trở nên đáng tin cậy mà không đánh đổi khả năng người dùng dừng chờ.
