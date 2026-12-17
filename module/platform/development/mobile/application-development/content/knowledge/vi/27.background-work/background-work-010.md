# Hủy tác vụ khi người dùng đăng xuất hoặc thay đổi dữ liệu

## Bối cảnh, phạm vi và mục tiêu

Ứng dụng **Kiểm Kê Nhanh** cho nhân viên tạo phiếu, chụp ảnh hàng hóa và lưu nháp khi mất mạng. Một **tác vụ nền** được lên lịch để gửi phiếu, ảnh và cập nhật trạng thái khi có Internet. Trong lúc tải ảnh, nhân viên A **đăng xuất** và nhân viên B **đăng nhập trên cùng điện thoại**. Ở tình huống khác, người dùng vẫn ở tài khoản A nhưng sửa số lượng trên phiếu trong lúc một job cũ đang chuẩn bị gửi phiên bản trước. Nếu ứng dụng chỉ gọi `cancel()` rồi coi đã an toàn, một request có thể vẫn đến server; nếu chỉ xóa token mà không bảo vệ database, callback đến muộn có thể ghi `SYNCED` lên phiếu mới hoặc thao tác bằng quyền của tài khoản khác.

Bài thuộc chương **Tác vụ nền** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời ứng dụng, quyền, dữ liệu ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng. Đề bài trực tiếp là **hủy tác vụ khi người dùng đăng xuất hoặc thay đổi dữ liệu**. Ví dụ dùng upload phiếu/ảnh, đồng bộ offline outbox và tác vụ kiểm tra dữ liệu để minh họa các quy tắc; không giả định bất kỳ công cụ lập lịch nào cho phép ứng dụng chạy tùy ý sau khi OS đã đóng tiến trình.

Sau bài học, bạn có thể:

1. Phân biệt **hủy lịch chạy**, **hủy một coroutine/task đang chạy**, **vô hiệu hóa quyền thực thi**, **ngăn kết quả cũ ghi dữ liệu** và **đảo ngược thao tác phía server**.
2. Xây mô hình **account scope + session generation/epoch + entity revision + operation ID** để ngăn tác vụ của tài khoản hoặc phiên bản dữ liệu cũ tiếp tục gây tác động sai.
3. Dùng **Android WorkManager** (unique work, tags, `CoroutineWorker`, cancellation, constraints, retry) theo hợp đồng **at-least-once và idempotency**, không coi `cancelWork` là giao dịch rollback.
4. Dùng **iOS `BGTaskScheduler`**, `BGProcessingTask`, `BGAppRefreshTask`, `expirationHandler`, Swift concurrency và background `URLSession` theo giới hạn OS, phân biệt pending request với task thực tế đang chạy.
5. Xử lý tình huống **logout A → login B → login lại A**, request đang tải, process death, token refresh, sửa/xóa bản ghi, chỉnh sửa nhiều lần và callback đến muộn.
6. Thiết kế **outbox bền vững** và giao thức backend có idempotency, revision checks, authorization, response reconciliation và chính sách giữ/xóa dữ liệu offline khi đăng xuất.
7. Viết unit/integration/device tests bao phủ các race conditions, không chỉ kiểm tra nút “Hủy” đổi trạng thái.

## 1. Hủy tác vụ không phải một hành động duy nhất

Một job đang “đồng bộ” có thể nằm ở nhiều lớp khác nhau: **được lên lịch nhưng chưa chạy**, **đang đọc DB**, **đang chuẩn bị request**, **đã gửi bytes lên mạng**, **server đã xử lý**, hoặc **client nhận response rồi chưa commit local**. Hủy ở mỗi thời điểm có ý nghĩa khác nhau.

### 1.1. Sáu câu hỏi khi yêu cầu hủy

| Câu hỏi | Ví dụ | Ai thực thi |
|---|---|---|
| **Ngừng lên lịch lần tới?** | Không khởi động upload tài khoản A sau logout | WorkManager/BGTaskScheduler + scheduler owner |
| **Đề nghị dừng công việc hiện tại?** | Hủy coroutine/Swift Task, đóng HTTP stream khi có thể | Worker/task owner, transport |
| **Ngăn quyền truy cập tiếp tục?** | Token A không dùng để gửi thêm request | Session/auth provider và backend |
| **Ngăn commit kết quả cũ?** | Callback A không đổi phiếu B sang SYNCED | Repository/DB transaction có điều kiện |
| **Đã có side effect trên server chưa?** | POST của A có thể đã tạo phiếu dù client cancel | Backend idempotency/status API |
| **Giữ hay xóa dữ liệu local?** | Nháp offline của A có bị xóa khi sign out? | Product retention policy, account-scoped storage |

**Hủy transport không bảo đảm server chưa xử lý request.** HTTP request có thể đã tới server trước khi mobile nhận signal cancellation. Ngược lại, xóa một job queued **không đồng nghĩa xóa nháp trong database**. Một quy trình logout đúng phải giải quyết **từng lớp**.

### 1.2. Từ lịch chạy đến đồng bộ: ranh giới thất bại

```mermaid
flowchart TD
    USER["User saves local edit"] --> TX["DB transaction: form + outbox"]
    TX --> Q["Scheduler: queued background work"]
    Q --> BOOT["Worker starts later"]
    BOOT --> GATE["Account/session/revision guard"]
    GATE -->|"Stale / signed out"| DROP["Do not send; mark obsolete/park"]
    GATE -->|"Valid"| SEND["Network request with operation ID"]
    SEND --> S{"Server committed?"}
    S -->|"No / retryable"| RETRY["Retry same logical operation if still valid"]
    S -->|"Yes"| RESP["Server response / reconciliation"]
    RESP --> CHECK["Guard again before local DB update"]
    CHECK -->|"Still valid"| COMMIT["Commit server ACK to correct row"]
    CHECK -->|"Generation/revision changed"| STALE["Ignore old local completion; reconcile server effect"]
```

Hãy để ý có **hai điểm kiểm tra**: **trước khi gửi** và **trước khi ghi kết quả**. Chỉ kiểm tra ở đầu worker không giải quyết race `logout`/sửa dữ liệu xảy ra sau khi request đã bắt đầu.

### 1.3. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Không phải |
|---|---|---|
| `Cancellation requested` | Scheduler/owner muốn dừng | Bằng chứng HTTP/DB đã rollback |
| `Cooperative cancellation` | Code kiểm tra cancel và ngừng ở các điểm có thể ngắt | Khả năng dừng tức thời mọi I/O hoặc server |
| `Session invalidation` | Một phiên đăng nhập cũ không còn được phép tạo tác động mới | Xóa ngay mọi side effect đã xảy ra |
| `Revision invalidation` | Công việc dựa vào dữ liệu cũ không còn khớp bản hiện hành | Bỏ mọi thao tác nghiệp vụ hợp lệ đã hoàn tất |
| `Idempotency` | Gửi lại cùng logical operation không tạo tác động trùng | Tự ngăn gửi payload sai version |
| `Reconciliation` | Đối chiếu kết quả server khi response/ACK không rõ | Gửi lại bản khác tùy ý |
| `Compensation` | Thực hiện thao tác nghiệp vụ sửa/đảo hậu quả đã commit | OS cancel scheduler |

### 1.4. Tình huống “cancel thành công nhưng server vẫn lưu”

```text
T0: Worker A gửi POST /inventory/forms với operation O-17.
T1: Server commit thành công và chuẩn bị response.
T2: User logout; app gọi cancel work/request.
T3: Client không nhận response do connection bị đóng.

Thực tế:
    Local có thể ghi trạng thái "chưa biết".
    Server đã có kết quả cho O-17.
    Retry/lookup theo O-17 cần xác định đã xử lý hay chưa.
```

**Không xóa outbox/đánh dấu “chưa gửi” chỉ vì cancel ở T2.** Nếu một thao tác đã được server xác nhận, client cần đồng bộ trạng thái hoặc chạy compensation **theo quy định nghiệp vụ**; không thể giả server chưa thấy request.

## 2. Bốn định danh để chống việc cũ ghi đè việc mới

Chỉ dùng `userId` để tách công việc chưa đủ. Một người có thể **logout rồi login lại cùng tài khoản A**, và một phiếu có thể được sửa nhiều lần trong cùng phiên. Cần phân biệt **tài khoản**, **phiên hiện tại**, **phiên bản dữ liệu** và **thao tác logic**.

### 2.1. Account scope

`accountScope` là khóa nội bộ cho phạm vi dữ liệu, lý tưởng bao gồm tenant/account hoặc một opaque key được quản lý an toàn. Ví dụ:

```text
accountScope = tenant_T7/user_A
```

Trong code/telemetry không nhất thiết hiển thị định danh thật; có thể dùng internal opaque account key. Tác vụ của A **không được gửi bằng token B**, và database phải lọc theo account scope ở mọi truy vấn nhạy cảm.

### 2.2. Session generation (epoch)

Một **session generation** tăng khi phiên có tác động tới quyền đồng bộ thay đổi, ví dụ logout, chuyển account hoặc thay thông tin xác thực theo chính sách. Có thể biểu diễn là số tăng bền vững hoặc UUID ngẫu nhiên khác nhau cho mỗi session.

```text
Session A lần 1: generation = G11
User logout A: G11 bị invalid
Session B: generation = G12
User logout B, login lại A: generation = G13

Worker được enqueue dưới G11
    != session G13, dù cùng account A
    -> không được tự tiếp tục như một request cùng phiên.
```

Giữ generation ở **nguồn dữ liệu session bền vững**, không chỉ trong ViewModel RAM. Khi process chết và worker được OS chạy lại, nó vẫn phải phát hiện G11 không còn hợp lệ. **Không lưu token/secret** trong WorkManager `Data`, `UserDefaults` hoặc tên job.

### 2.3. Entity revision

Mỗi đối tượng nghiệp vụ có **revision/version**. Ví dụ:

```text
Phiếu F-19, revision=7, quantity=12
Worker W7 được tạo cho revision=7
User sửa quantity=15, revision=8

W7 không được ghi đè revision=8 hoặc đánh dấu
F-19 revision=8 là đã đồng bộ chỉ vì response W7 thành công.
```

Revision có thể là số local tăng, server ETag/version hoặc sự kết hợp; cần contract rõ. Khi nhiều thao tác tạo revision, **update DB và outbox phải cùng một transaction local**, tránh worker đọc dữ liệu mới nhưng giữ operation ID cũ. Không chỉ so `updatedAt` dựa trên đồng hồ client vì timestamp có thể trùng/đổi giờ.

### 2.4. Operation ID và idempotency key

`operationID` đại diện cho **một logical mutation**, không đại diện cho account hay entity. Retry cùng thao tác giữ cùng operationID và cùng payload/version:

```text
F-19 revision=7 -> operation O7, payload P7
HTTP timeout -> retry O7, P7 (không tạo O7b)

F-19 revision=8 -> operation O8, payload P8
Mutation mới -> operation ID mới.
```

Backend nên có **idempotency key được scope theo account và operation**; nếu nhận lại O7 sau timeout, trả lại kết quả đã ghi hoặc trạng thái hiện hành theo hợp đồng. **Không dùng một key cho hai payload khác nhau**, vì server khó phân biệt duplicate thật với overwrite sai.

### 2.5. Bảng quyết định khi job thức dậy

| Kiểm tra | Nếu không đạt | Nếu đạt |
|---|---|---|
| Session active của đúng account | Không gửi, park/cancel obsolete work | Tiếp |
| Generation của worker bằng current session | Không dùng credential của phiên mới để “cứu” worker cũ | Tiếp |
| Form/media thuộc đúng account | Không đọc/cross-tenant upload | Tiếp |
| Operation còn `PENDING/RETRYABLE` | Không gửi lại ACKed/cancelled/deleted operation | Tiếp |
| Entity revision theo contract | Obsolete hoặc replan từ revision mới | Tiếp |
| User đã xác nhận thao tác và dữ liệu tồn tại | Không tự tạo request thiếu file/phiếu | Tiếp |
| Network/OS constraints phù hợp | Retry/defer theo policy | Gửi có guard |

Sau response, **lặp lại các kiểm tra quan trọng trước khi ghi local**, vì tất cả điều kiện có thể đã thay đổi khi request đang chạy.

## 3. Logout là một giao thức có thứ tự, không chỉ xóa token

### 3.1. Thứ tự khuyến nghị

```mermaid
sequenceDiagram
    actor U as User
    participant AUTH as Session coordinator
    participant DB as Local DB
    participant SCHED as Background scheduler
    participant NET as Network + backend
    U->>AUTH: Logout account A
    AUTH->>DB: Atomically fence session G11 + stop new enqueue
    AUTH->>SCHED: Cancel queued/running account A jobs
    AUTH->>NET: Best-effort revoke server session if contract requires
    AUTH->>AUTH: Clear credentials / stop refresh
    AUTH->>DB: Apply account-specific retention/purge policy
    Note over NET,DB: In-flight request may already have committed remotely
    NET-->>DB: Late completion cannot mutate another generation/account
    AUTH-->>U: Signed out; offline data policy explained
```

**Điểm bảo vệ đầu tiên là fence quyền thực thi**, không phải chỉ gọi scheduler cancel. Khi logout được chấp nhận, scheduler không được enqueue job mới cho G11; worker cũ phải không còn khả năng lấy credential hợp lệ từ session provider.

Thứ tự chi tiết giữa revoke server và clear token phụ thuộc protocol: nếu phải gọi revocation endpoint dùng credential hiện có, cần thực hiện **best effort với quyền được kiểm soát**, nhưng không giữ session locally active trong lúc chờ mạng vô hạn. Local fence phải có hiệu lực ngay; server-side revoke có thể thất bại khi offline, cần token lifetime/refresh token revocation policy rõ.

### 3.2. Ba chính sách cho nháp chưa đồng bộ sau logout

| Chính sách | Khi phù hợp | Điều bắt buộc |
|---|---|---|
| **Giữ riêng theo account** | Cho phép user login lại A để tiếp tục offline draft | Encryption/ownership, không gửi dưới B, cleanup theo retention |
| **Xóa dữ liệu nhạy cảm theo quy định** | Thiết bị dùng chung, yêu cầu sign-out purge | Xóa DB/files/credentials đúng account, xử lý pending server effects |
| **Yêu cầu đồng bộ/xác nhận trước logout** | Có rủi ro mất dữ liệu khi offline | Hiển thị rõ có N bản ghi pending, không chặn logout vô hạn trái ý user |

**Không tự giả logout luôn đồng nghĩa xóa tất cả dữ liệu**, cũng không tự giữ tất cả bản ghi sau khi logout nếu thiết bị dùng chung và privacy policy đòi xóa. Quy tắc phải được sản phẩm/bảo mật xác định, rồi code/thông điệp UI làm đúng.

### 3.3. Không enqueue công việc mới trong quá trình logout

Một race dễ bỏ sót:

```text
T0: Form view chuẩn bị schedule upload.
T1: User nhấn logout.
T2: App gọi cancelAllWorkByTag(A).
T3: Form view enqueue một job A mới bằng trạng thái đăng nhập đã cache.
```

Để đóng race này, **`enqueue` phải đi qua một session-aware scheduling gate**, đọc session hiện tại trong cùng mô hình đồng bộ với việc tạo outbox/đổi trạng thái logout. Lệnh cancel riêng không chặn job được thêm **sau khi cancel**. Nếu không thể transaction trên cả DB và scheduler, đặt trạng thái job trong **DB outbox**, scheduler là tín hiệu đánh thức; worker chỉ thực hiện khi DB cho phép.

### 3.4. Không tin callback đến sau logout

Nếu client đóng kết nối và server vẫn trả ACK muộn:

```text
Result:
    account = A
    generation = G11
    operationID = O7
    ack = accepted

Current session:
    account = B
    generation = G12

Không:
    update selectedForm.synced = true

Có:
    reconcile O7 dưới scope A và policy lưu trữ
    KHÔNG render hoặc ghi vào form của B
```

**Nếu dữ liệu A đã được purge**, không phục hồi payload nhạy cảm từ callback cũ vào DB B. Backend cần hỗ trợ query/reconciliation theo owner khi A đăng nhập lại, nếu sản phẩm yêu cầu.

## 4. Android WorkManager: dừng lịch, dừng worker và giữ quyền dữ liệu

**WorkManager** phù hợp cho công việc **bền vững, có thể trì hoãn** như gửi phiếu offline khi có mạng. WorkManager có thể lưu work specification để thực hiện lại theo ràng buộc hệ thống, nhưng **không bảo đảm thời điểm chạy chính xác**, không cho phép thực hiện công việc nền vô hạn và không cung cấp một transaction bao trùm cả backend.

### 4.1. Những thao tác hủy có ý nghĩa khác nhau

| API/hành động | Tác dụng | Không bảo đảm |
|---|---|---|
| `cancelWorkById(id)` | Yêu cầu hủy work cụ thể, ngăn việc chạy theo lịch khi có thể | Request HTTP đã gửi được rollback |
| `cancelAllWorkByTag(tag)` | Hủy các works mang tag đó | Không động đến work không được gắn tag; không tự vô hiệu hóa token |
| `cancelUniqueWork(name)` | Hủy chuỗi công việc có unique name | Không phải hủy mọi work của một account khác name |
| `cancelAllWork()` | Hủy **mọi** công việc của app dưới WorkManager | Quá rộng khi chỉ muốn logout A |
| `CoroutineWorker` cancellation | Hủy coroutine được Worker quản lý khi stopped | I/O không hợp tác hoặc server side effect có thể vẫn xảy ra |
| DB session fence | Worker không được bắt đầu tác vụ mới với epoch cũ | Không tự tác động vào lịch đã gửi của OS |

`cancelAllWorkByTag` là **yêu cầu bất đồng bộ**, trả về WorkManager `Operation`. UI không nên coi thao tác này là chứng nhận toàn bộ HTTP đã dừng trước đó. Dù nhận WorkInfo `CANCELLED`, backend vẫn có thể đã commit một request gửi trước.

### 4.2. WorkManager Data chỉ truyền khóa tham chiếu

Không đưa vào `inputData`:

- Access token, refresh token, mật khẩu, API secret.
- Toàn bộ ảnh, audio, blob hoặc payload lớn.
- Một bản sao form không khớp với revision hiện tại mà không có version check.

Chỉ nên truyền **opaque account key, session generation, operation ID hoặc work type**. Khi Worker chạy, đọc dữ liệu bền vững theo scope với quyền hợp lệ và kiểm tra revision. WorkManager `Data` có kích thước giới hạn; file/phiếu nằm trong app-private storage và DB, không phải một đối tượng `Data` lớn.

### 4.3. Lên lịch theo account, gắn tag đúng ownership

```kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.Data
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

// opaqueAccountKey là khóa an toàn do app cấp, không phải token.
fun enqueueAccountOutboxDrain(
    context: Context,
    opaqueAccountKey: String,
    sessionEpoch: String
) {
    val group = "outbox-account-" + opaqueAccountKey
    val input = Data.Builder()
        .putString("ACCOUNT_KEY", opaqueAccountKey)
        .putString("SESSION_EPOCH", sessionEpoch)
        .build()

    val request = OneTimeWorkRequestBuilder<ScopedOutboxWorker>()
        .setInputData(input)
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .addTag(group)
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        group,
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`ScopedOutboxWorker` được định nghĩa ở mục sau; đoạn code cần dependencies WorkManager và `WorkerFactory`/DI tương ứng của dự án. `opaqueAccountKey` phải được kiểm soát nội bộ, không dùng email hoặc token trong tên/tag vì hệ thống debug có thể lộ metadata. Khi **logout A**, chỉ hủy nhóm A, không `cancelAllWork()` khiến tác vụ public data/thiết bị hoặc các account khác bị mất.

**Cẩn thận với `ExistingWorkPolicy.KEEP`:** khi một drain đang chạy, enqueue mới có thể được bỏ qua; nếu drain cũ vừa kiểm tra thấy outbox rỗng rồi kết thúc, một operation mới có thể còn chờ mà không có wake-up sau đó. Cần thiết kế **drain loop đọc tới khi hết, durable pending rows và cơ chế schedule/re-schedule khi cần** (hoặc cách điều phối unique work khác được kiểm thử). Scheduler chỉ là cơ chế **đánh thức**; DB outbox mới là nguồn dữ liệu đúng.

### 4.4. Logout: fence ở DB rồi yêu cầu hủy đúng account

```kotlin
import android.content.Context
import androidx.work.WorkManager

interface SessionGate {
    // Phải cập nhật trạng thái bền vững, ngăn enqueue
    // và khiến mọi epoch cũ không còn eligible.
    suspend fun invalidateActiveSession(
        opaqueAccountKey: String,
        expectedEpoch: String
    )
}

suspend fun logoutAndCancelAccountWork(
    context: Context,
    accountKey: String,
    epoch: String,
    gate: SessionGate
) {
    // BƯỚC 1: invalidate quyền chạy mới trước.
    gate.invalidateActiveSession(accountKey, epoch)

    // BƯỚC 2: hủy work của account; không hủy tất cả app.
    WorkManager.getInstance(context).cancelAllWorkByTag(
        "outbox-account-" + accountKey
    )

    // BƯỚC 3 do AuthCoordinator thực hiện:
    // stop token refresh, server revoke best-effort,
    // clear credentials, apply account data policy.
}
```

**Đây là hàm phác thảo**, không phải toàn bộ logout workflow. `invalidateActiveSession` phải có semantics rõ khi epoch đã đổi; ví dụ dùng DB transaction compare-and-set để một callback logout G11 không vô hiệu hóa nhầm G12. Lệnh cancel gửi tới WorkManager **không chặn ngay mọi request đang chạy**; nếu cần chờ quan sát trạng thái, xử lý `Operation`/WorkInfo bất đồng bộ, đồng thời bảo đảm auth/data fence có hiệu lực dù OS không báo dừng ngay.

### 4.5. CoroutineWorker: đừng nuốt CancellationException

Một `CoroutineWorker` có coroutine scope được WorkManager quản lý. Khi work bị stopped, cancellation thường lan theo cơ chế coroutine. **Không bắt mọi `Exception` rồi trả `Result.retry()`**, vì `CancellationException` biểu thị yêu cầu hủy và cần được truyền lên.

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import java.io.IOException

class ScopedOutboxWorker(
    appContext: Context,
    params: WorkerParameters,
    private val outbox: OutboxGateway,
    private val transport: UploadTransport
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val account = inputData.getString("ACCOUNT_KEY")
            ?: return Result.failure()
        val epoch = inputData.getString("SESSION_EPOCH")
            ?: return Result.failure()

        // Không dùng credential/payload trong inputData.
        val snapshot = outbox.findNextEligible(
            accountKey = account,
            expectedEpoch = epoch
        ) ?: return Result.success()

        return try {
            currentCoroutineContext().ensureActive()

            // Re-check ngay trước send trong session-aware gateway.
            val receipt = transport.submitIfSessionValid(
                accountKey = account,
                epoch = epoch,
                operation = snapshot
            )

            currentCoroutineContext().ensureActive()

            // Trong DB transaction: compare account, epoch,
            // operationID, entityID, entityRevision và state.
            outbox.commitAckIfStillCurrent(
                accountKey = account,
                epoch = epoch,
                operation = snapshot,
                receipt = receipt
            )
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: IOException) {
            // Chỉ retry nếu dữ liệu/epoch vẫn eligible.
            if (outbox.isStillEligible(account, epoch, snapshot)) {
                Result.retry()
            } else {
                Result.success()
            }
        } catch (error: PermanentUploadFailure) {
            outbox.markNeedsAttentionIfCurrent(
                account, epoch, snapshot, error
            )
            Result.success()
        }
    }
}
```

**Các tên `OutboxGateway`, `UploadTransport`, `PermanentUploadFailure` là interfaces/kiểu do dự án định nghĩa**, không thuộc WorkManager. Để inject constructor bổ sung vào Worker, cần cấu hình **`WorkerFactory`/DI (ví dụ Hilt WorkManager integration)**; WorkManager mặc định không tự biết tham số repository/transport. Mục đích đoạn code là cách đặt **guards và cancellation**, không phải mẫu copy-build hoàn chỉnh.

**Bất biến quan trọng:**

1. `findNextEligible` phải đọc từ **DB bền vững và account-scope**, kiểm session epoch, operation state, entity revision.
2. `submitIfSessionValid` phải lấy credential đúng account/epoch và kiểm lại trước request; do có race sau guard, cần server-side revocation/authorization. Không trả về token A đã cache vô hạn.
3. `commitAckIfStillCurrent` phải là **compare-and-set trong transaction**. Nếu revision đổi khi HTTP đang chạy, không gắn ACK của revision cũ lên bản mới.
4. `Result.retry()` chỉ cho lỗi tạm thời còn eligible. **Không retry vô hạn một POST 403 hoặc payload đã obsolete.**
5. `Result.success()` khi job không còn eligible nghĩa **scheduler attempt kết thúc**, không chứng minh operation phía server đã hoàn tất.
6. Worker mẫu chỉ xử lý **một operation**; với real outbox drain cần lặp các records có giới hạn, xử lý pagination/fairness và re-schedule khi còn pending. Không dùng `while(true)` vô hạn trong một `doWork()`.
7. Nếu `transport.submitIfSessionValid` bị huỷ giữa network I/O, backend có thể vẫn commit. Không xóa operation làm mất khả năng đối soát.

### 4.6. Một kiểu gateway minh họa ranh giới transaction

```kotlin
data class OperationSnapshot(
    val operationId: String,
    val entityId: String,
    val entityRevision: Long,
    val payloadHash: String,
    val payload: ByteArray
)

data class UploadReceipt(
    val operationId: String,
    val serverEntityId: String,
    val serverRevision: Long
)

interface OutboxGateway {
    suspend fun findNextEligible(
        accountKey: String,
        expectedEpoch: String
    ): OperationSnapshot?

    suspend fun commitAckIfStillCurrent(
        accountKey: String,
        epoch: String,
        operation: OperationSnapshot,
        receipt: UploadReceipt
    ): Boolean

    suspend fun isStillEligible(
        accountKey: String,
        epoch: String,
        operation: OperationSnapshot
    ): Boolean

    suspend fun markNeedsAttentionIfCurrent(
        accountKey: String,
        epoch: String,
        operation: OperationSnapshot,
        failure: PermanentUploadFailure
    )
}

interface UploadTransport {
    suspend fun submitIfSessionValid(
        accountKey: String,
        epoch: String,
        operation: OperationSnapshot
    ): UploadReceipt
}

class PermanentUploadFailure(message: String) : Exception(message)
```

API `commitAckIfStillCurrent` trả `false` là dấu hiệu **một kết quả cũ không được áp dụng**, không nhất thiết request phía server chưa thành công. Repository cần lưu/đối soát trạng thái server ở scope phù hợp; nếu đã purge account A, không tái tạo dữ liệu A trong database hiện tại của B.

### 4.7. `onStopped` không thể thay transactional guard

WorkManager có thể báo work bị stopped vì cancel, constraints hoặc OS. `onStopped()`/stop reason (tùy WorkManager version) hỗ trợ telemetry/cleanup, nhưng **không nên làm thao tác mạng quan trọng hoặc phụ thuộc vào việc callback cleanup luôn hoàn tất** trước process death. Công việc có thể bị hủy khi app không còn sống; trên lần chạy lại, **session/revision checks trong DB** vẫn phải đúng.

Một request bị hủy sau khi server commit vẫn cần idempotency/reconciliation. Nếu code chỉ đặt `isCancelled` trong ViewModel và Worker đọc flag đó từ RAM, worker chạy sau process death sẽ không còn biết user đã logout.

### 4.8. CancellationException, timeout và Result.retry

```kotlin
// SAI: bắt cả cancellation rồi retry như lỗi mạng.
try {
    upload()
} catch (error: Exception) {
    return Result.retry()
}

// ĐÚNG VỀ CƠ CHẾ:
try {
    upload()
} catch (cancel: CancellationException) {
    throw cancel
} catch (error: IOException) {
    return if (operationStillEligible()) {
        Result.retry()
    } else {
        Result.success()
    }
}
```

`operationStillEligible()` là hàm nghiệp vụ ví dụ, không phải Android API. Thực tế cần phân loại HTTP 401/403/409/412/422/429/500/503, deadline và token refresh:

- **401:** có thể cần refresh token **cho đúng active session**, không dùng B refresh cho A.
- **403:** không retry để “thử lấy quyền”.
- **409/412:** conflict/revision mismatch, thực hiện reconciliation.
- **422:** validation failure theo dữ liệu, đòi sửa payload chứ không retry vô hạn.
- **429/503/network timeout:** có thể retry với backoff/jitter/Retry-After theo contract **nếu operation còn eligible**.
- **Cancellation:** dừng logic hiện tại và không publish result dưới phiên mới.

### 4.9. Không thay toàn bộ hàng đợi bằng `REPLACE` vô điều kiện

Nếu mọi lần sửa một phiếu đều gọi:

```text
enqueueUniqueWork("upload-all", REPLACE, newJob)
```

thì một request khác có thể đang upload ảnh không liên quan và bị cancel giữa chừng; server vẫn có thể nhận được. Thiết kế tốt hơn là **outbox rows có operation IDs/revisions**, worker drain theo account, schedule coalescing và **chỉ invalidate thao tác phụ thuộc dữ liệu cũ**. Unique work là cơ chế điều phối, **không phải business transaction scheduler**.

## 5. iOS: BGTaskScheduler, Swift Task và background URLSession

Trên iOS, cần phân biệt:

1. **BGTaskScheduler request**: đề nghị OS cho ứng dụng một thời gian chạy nhiệm vụ nền vào dịp thích hợp.
2. **Swift concurrency `Task`**: một đơn vị thực thi bất đồng bộ có cơ chế `cancel()` hợp tác.
3. **URLSession background transfer**: OS có thể điều hành việc tải file lên/xuống qua background session với những giới hạn cụ thể, kể cả lúc app không còn foreground trong các điều kiện được hỗ trợ.

Hủy một trong ba **không đồng nghĩa hủy hai cái còn lại**. Một BGProcessingTask có thể đã hoàn thành phần lập lịch nhưng request mạng từ background URLSession vẫn còn được OS quản lý; ngược lại, cancel pending BGTaskScheduler request không đảm bảo sửa được những HTTP requests đã đến server.

### 5.1. BGTaskScheduler không phải đồng hồ hẹn giờ chính xác

| Cơ chế | Mục đích | Giới hạn |
|---|---|---|
| `BGAppRefreshTaskRequest` | Cập nhật ngắn khi OS tạo cơ hội | Không được bảo đảm chạy theo giờ chính xác |
| `BGProcessingTaskRequest` | Nhiệm vụ trì hoãn có thể cần tài nguyên/năng lượng, theo điều kiện | Cần cấu hình capability/identifier, có expiration và OS scheduling |
| `BGTaskScheduler.cancel(taskRequestWithIdentifier:)` | Hủy **yêu cầu còn chờ** với identifier | Không rollback request mạng hoặc thay thế hủy Swift Task đang chạy |
| `BGTaskScheduler.cancelAllTaskRequests()` | Hủy mọi yêu cầu còn chờ của app | Quá rộng cho logout một account |
| `BGTask.expirationHandler` | Cơ hội báo code dừng trước khi hết lượt chạy | Không bảo đảm cleanup sẽ có thời gian vô hạn |

Identifiers cho BGTaskScheduler thường được khai báo trước trong `Info.plist` với **`BGTaskSchedulerPermittedIdentifiers`**; không thiết kế **identifier động cho mỗi account bất kỳ** nếu chưa có cấu hình/điều kiện phù hợp. Cách an toàn hơn là đăng ký một **identifier thuộc loại công việc** rồi để handler đọc **outbox/active session** từ persistent store và lọc account/epoch/revision.

### 5.2. Cấu hình task request và hủy pending request

```swift
import BackgroundTasks

enum BackgroundIdentifiers {
    static let sync =
        "com.example.inventory.sync"
}

func scheduleProcessingIfNeeded() {
    let request = BGProcessingTaskRequest(
        identifier: BackgroundIdentifiers.sync
    )
    request.requiresNetworkConnectivity = true
    request.requiresExternalPower = false
    // earliestBeginDate chỉ là mốc sớm nhất được yêu cầu,
    // KHÔNG phải thời điểm OS cam kết sẽ chạy.

    do {
        try BGTaskScheduler.shared.submit(request)
    } catch {
        // Log lỗi cấu hình/scheduler không nhạy cảm.
        // Outbox vẫn là nguồn dữ liệu bền vững.
    }
}

func cancelPendingSyncRequest() {
    BGTaskScheduler.shared.cancel(
        taskRequestWithIdentifier: BackgroundIdentifiers.sync
    )
}
```

**Chú ý:** `cancelPendingSyncRequest()` trong ví dụ hủy pending request chung của app. Nếu sản phẩm hỗ trợ nhiều account hoạt động độc lập, **không được hủy yêu cầu đồng bộ hợp lệ của B chỉ vì A logout**; thay vào đó fence A trong DB, điều phối lại pending request cho những account được phép và kiểm tra từng operation trong handler.

Thành công của `submit` không xác nhận OS sẽ chạy task ngay hoặc chạy đủ lâu để hoàn thành upload. Tương tự, sau logout và cancel pending request, nếu ứng dụng được OS đánh thức do một task đã chạy, **handler vẫn phải kiểm tra session fence**.

### 5.3. Đăng ký BGProcessingTask: owner và expiration

```swift
import Foundation
import BackgroundTasks

protocol EligibleSyncEngine: Sendable {
    // Đọc active session + account scoped outbox từ disk;
    // kiểm tra epoch/revision trước gửi và trước commit.
    func drainOnlyEligibleOperations() async throws
}

final class BackgroundSyncHandler {
    private let engine: any EligibleSyncEngine

    init(engine: any EligibleSyncEngine) {
        self.engine = engine
    }

    func registerAtLaunch() {
        BGTaskScheduler.shared.register(
            forTaskWithIdentifier: BackgroundIdentifiers.sync,
            using: nil
        ) { [weak self] task in
            guard let self, let processing = task as? BGProcessingTask
            else {
                task.setTaskCompleted(success: false)
                return
            }
            self.handle(processing)
        }
    }

    private func handle(_ task: BGProcessingTask) {
        let engine = self.engine
        let running = Task {
            do {
                try Task.checkCancellation()
                try await engine.drainOnlyEligibleOperations()
                try Task.checkCancellation()
                task.setTaskCompleted(success: true)
            } catch {
                task.setTaskCompleted(success: false)
            }
        }

        task.expirationHandler = {
            running.cancel()  // Cooperative cancellation.
        }
    }
}
```

**Đây là bộ khung kiến trúc**, giả định dự án thiết kế `EligibleSyncEngine` để kiểm tra persisted session/operation. Cần cấu hình **`BGTaskSchedulerPermittedIdentifiers`**, background modes phù hợp và đăng ký identifier lúc khởi động ứng dụng theo yêu cầu Apple. Chọn API, dispatch queue và Swift 6 concurrency isolation theo deployment target và SDK đang dùng.

**Quan trọng:** production cần một coordinator bảo đảm **`setTaskCompleted(success:)` được gọi đúng một lần** cho mỗi BGTask đã nhận, kể cả khi expiration/cancellation/error đua nhau; không có giả định rằng code bắt `CancellationError` luôn được resume trước khi OS kết thúc lượt chạy. Snippet minh họa ý chính, chưa có state machine đầy đủ cho đồng bộ nhiều operations, timeout cứng, re-schedule hoặc Swift actor isolation.

### 5.4. Swift Task.cancel() chỉ hợp tác

```swift
import Foundation

struct SyncOwner: Sendable {
    let accountKey: String
    let sessionEpoch: UUID
    let entityID: UUID
    let revision: Int
}

protocol AccountAwareUploader: Sendable {
    func submitWhenEligible(owner: SyncOwner) async throws
}

actor ForegroundSyncCoordinator {
    private var running: Task<Void, Never>?
    private let uploader: any AccountAwareUploader

    init(uploader: any AccountAwareUploader) {
        self.uploader = uploader
    }

    func start(owner: SyncOwner) {
        running?.cancel()
        let uploader = self.uploader
        running = Task {
            do {
                try Task.checkCancellation()
                try await uploader.submitWhenEligible(owner: owner)
                try Task.checkCancellation()
            } catch is CancellationError {
                // Dừng attempt này; không tự xóa operation.
            } catch {
                // Phân loại retryable/permanent theo outbox policy.
            }
        }
    }

    func cancelCurrentAttempt() {
        running?.cancel()
        running = nil
    }
}
```

`running?.cancel()` đặt cờ cancellation; một tác vụ đã gửi request tới server có thể vẫn được server xử lý. `submitWhenEligible` **phải kiểm tra persisted session/epoch và revision từ store**, không chỉ tin `SyncOwner` ban đầu; sau response phải commit có điều kiện. `cancelCurrentAttempt` **không là logout hoàn chỉnh** nếu DB vẫn cho phép BGTaskScheduler khởi động lại operation cũ.

Trong thực tế, `Task` được giữ trong coordinator actor nên actor lifecycle, task ownership và kết quả callback phải được kiểm tra. Không tạo `Task.detached` tùy tiện để “đẩy xuống nền” rồi mất cancellation/structured concurrency. `Task` tồn tại trong process không phải lịch chạy bền vững khi process bị OS kill.

### 5.5. Background URLSession: hủy transfer cụ thể

Với upload file kích thước lớn, **background `URLSession`** có thể chuyển một phần điều phối truyền file cho hệ thống trong điều kiện được hỗ trợ. Phải dùng session/configuration/delegate được thiết kế cho background transfers, và thường dùng **file-backed uploads**, không coi một `Data` trong RAM là nguồn bền vững sau process death.

```swift
import Foundation

func makeBackgroundUploadConfiguration() -> URLSessionConfiguration {
    let config = URLSessionConfiguration.background(
        withIdentifier: "com.example.inventory.uploads"
    )
    config.waitsForConnectivity = true
    return config
}

func cancelTransfersForAccount(
    session: URLSession,
    accountKey: String,
    ownerByTaskID: [Int: String]
) {
    session.getAllTasks { tasks in
        for task in tasks {
            guard ownerByTaskID[task.taskIdentifier] == accountKey
            else { continue }
            task.cancel()
        }
    }
}
```

**Đây chỉ là ví dụ lọc và hủy task**, không phải background uploader hoàn chỉnh:

- `ownerByTaskID` phải được **duy trì bền vững** cùng background session identifier và kiểm tra lại khi app được OS khởi động; dictionary RAM sẽ mất sau process death.
- `taskIdentifier` chỉ có nghĩa trong scope background session tương ứng; không dùng làm business operation ID.
- Việc user logout phải **fence session/account trong DB ngay**; `getAllTasks` callback có thể chạy sau khi B login, nên không suy task cancellation thành security boundary.
- **Không dùng `invalidateAndCancel()` trên session dùng chung** nếu có transfers của account khác mà không chủ đích hủy.
- Một `URLSessionTask.cancel()` có thể không ngăn server đã nhận và xử lý bytes; cần operation idempotency và reconciliation.
- `URLSessionConfiguration.background` có quy tắc riêng khi user force-quit app, thiết bị thiếu pin, tắt background execution hoặc OS policy; không hứa upload luôn hoàn thành sau khi app bị buộc dừng.

### 5.6. Chỉ dùng taskDescription như metadata hỗ trợ

`URLSessionTask.taskDescription` có thể hữu ích để ánh xạ một transfer tới opaque media/operation ID, nhưng **không đưa token, email, tên khách hàng hoặc raw file path nhạy cảm** vào mô tả. Đồng thời phải có **bảng DB persisted** liên kết:

```text
backgroundSessionID
urlSessionTaskID
operationID
accountScope
sessionGeneration
entityRevision
transferState
```

Khi delegate callback đến, không update phiếu đang mở theo “current account” mà phải lookup **operationID và owner của transfer**, kiểm tra account/session/revision rồi mới commit. URLSession delegate có thể chạy khi ứng dụng được kích hoạt lại sau thời gian dài, không cùng user session khi task bắt đầu.

### 5.7. Khi app chuyển nền hoặc bị OS kết thúc

```text
Swift Task trong app process:
    có thể bị dừng khi process kết thúc

BGTaskScheduler:
    OS quyết định có cho chạy và thời lượng

Background URLSession file upload:
    có thể được OS tiếp tục theo chính sách background transfer

Persistent outbox:
    trạng thái nghiệp vụ còn sau process death
```

**Không chọn BGTaskScheduler hay URLSession chỉ để tránh phải thiết kế outbox**. Các API này là cơ chế thực thi, không giải quyết tự động idempotency, account isolation, late callbacks hay dữ liệu đã thay đổi.

### 5.8. iOS logout A trong khi B vẫn được phép đồng bộ

Nếu scheduler dùng một identifier chung `com.example.inventory.sync`, logout A không nên tự gọi `cancelAllTaskRequests()` rồi bỏ cả B. Quy tắc:

1. Đánh dấu **epoch A invalid** và chặn A mới enqueue trong persistent store.
2. Hủy in-process Swift tasks **thuộc A**; cancel transfers URLSession **được DB xác nhận thuộc A**.
3. Chỉ hủy hoặc reschedule shared BGTaskScheduler request theo tình trạng pending work còn eligible của B, không dựa duy nhất vào “A đã logout”.
4. Handler khi được OS đánh thức luôn lọc account/generation/revision từ store.
5. Quyết định giữ/xóa pending data A theo chính sách privacy; không dùng credential B để gửi A.

## 6. Khi dữ liệu thay đổi: hủy job cũ hay tạo một operation mới?

Logout làm mất quyền của **phiên**; sửa nội dung làm thay đổi **phiên bản dữ liệu**. Đây là hai nguyên nhân vô hiệu hóa khác nhau. Một worker thuộc đúng account/epoch vẫn có thể trở nên **obsolete** vì người dùng vừa thay đổi phiếu hoặc xóa ảnh.

### 6.1. Bốn mốc của một mutation

Giả sử phiếu `F-19` có `revision=7`, số lượng 12; worker W7 chuẩn bị gửi `O7/P7`. Người dùng sửa thành số lượng 15, `revision=8`, tạo `O8/P8`.

| W7 đang ở đâu khi user sửa? | Hướng xử lý | Điều không được làm |
|---|---|---|
| **Chưa dequeue** | Mark O7 obsolete, enqueue/signal O8 trong local transaction | Gửi P7 và đánh dấu revision 8 là SYNCED |
| **Đã đọc DB nhưng chưa gửi** | Kiểm revision trước transport, bỏ O7 nếu invalid | Dùng snapshot W7 khi form đã revision 8 |
| **Đã gửi request, chưa rõ server xử lý** | Cancel best-effort + giữ trạng thái uncertain/reconcile O7 | Giả O7 chưa bao giờ tới server |
| **Server đã ACK O7, trước khi client nhận** | Ghi nhận kết quả O7 đúng scope, tiếp tục O8 theo server revision/concurrency contract | Ghi ACK O7 lên form revision 8 hoặc drop ACK rồi retry P7 với ID khác |

**Không nhất thiết phải dừng tất cả công việc khi một field thay đổi.** Một upload ảnh bất biến không phụ thuộc số lượng có thể tiếp tục đúng nếu hợp đồng media upload tách khỏi form revision; nhưng công việc tính tổng/submit toàn phiếu phụ thuộc quantity phải được invalidated hoặc cập nhật theo revision.

### 6.2. Quan hệ phụ thuộc giữa dữ liệu và job

```text
Form F:
    quantity rev 8
    note rev 3
    photo PH-7 immutable contentHash=H1

Jobs:
    submitForm(revision=8) -> phụ thuộc quantity,note,photo ref
    uploadPhoto(media=PH-7,hash=H1) -> không phụ thuộc quantity
    generateLocalThumbnail(media=PH-7,hash=H1) -> không phụ thuộc quantity

User sửa quantity thành rev 9:
    submitForm rev 8 -> obsolete/reconcile
    uploadPhoto PH-7 H1 -> vẫn có thể hợp lệ
    thumbnail PH-7 H1 -> vẫn hợp lệ
```

**Dữ liệu đầu vào của job phải được mô hình hóa theo dependency**. Nếu cứ hủy mọi background task của một form mỗi lần user gõ một ký tự, upload ảnh lớn sẽ bị hủy liên tục, tốn pin/mạng và làm tăng partial uploads trên server.

### 6.3. Coalesce khi chưa gửi, không sửa payload của operation đang chạy

Các thao tác **chưa gửi** có thể được gộp theo chính sách:

```text
Draft local edits:
    quantity=12 -> 13 -> 14 -> 15 (chưa gửi)

Nếu server chỉ cần trạng thái cuối:
    submit revision=8 (quantity=15)
    previous unsent operations obsolete
```

Nhưng nếu server cần audit từng chuyển động tồn kho, bốn thay đổi có thể đều là các **business events** riêng không được coalesce. Khi một operation đã có khả năng đến server, **không tái sử dụng idempotency key cho payload mới**. Nếu gộp O7 thành P8 trong khi O7 đã gửi P7, backend có thể coi P8 là duplicate của P7 hoặc trả lỗi mismatch.

### 6.4. Chỉnh sửa liên tục: revision atomic với outbox

```text
Transaction local:
    UPDATE form SET quantity=15, revision=8 WHERE ...
    MARK unsent revision=7 operation OBSOLETE (nếu policy cho)
    INSERT operation O8:
        account=A
        entityID=F-19
        entityRevision=8
        payloadHash=hash(P8)
        state=PENDING
Commit

Outside DB transaction:
    notify/schedule background runner
```

**Không viết** “update form → enqueue WorkManager → insert outbox” trong ba bước rời nhau rồi gọi đó là một transaction. Nếu process bị kill ở giữa, có thể có job nhưng không có payload hoặc có form mới nhưng không bao giờ được gửi. DB outbox giúp **phục hồi và retry**; WorkManager/BGTaskScheduler chỉ là wake-up mechanism.

### 6.5. Server version/ETag và conflict

Với tài liệu có sửa đồng thời từ nhiều thiết bị:

```http
PUT /forms/F-19
Authorization: Bearer <token-for-account-A>
Idempotency-Key: O8
If-Match: "server-revision-23"
Content-Type: application/json

{"quantity":15,"localRevision":8}
```

Request này minh họa hợp đồng HTTP, **không phải endpoint thật**. `If-Match`/server revision ngăn client âm thầm ghi đè bản đã được thiết bị khác cập nhật. Nếu trả **412 Precondition Failed** hoặc business **409 Conflict**, job không nên retry cùng payload vô hạn; cần fetch revision server và áp dụng chính sách merge/ask-user/resolve conflict.

**Một revision local (8) không tự bằng server revision (23).** Cần lưu cả hai mốc hoặc version vector phù hợp. Kể cả khi cancel O7, server có thể đã commit nó trước O8; backend phải có ordering/version/idempotency đủ rõ.

### 6.6. Xóa bản ghi trong lúc job đang chạy

```text
T0: U tải ảnh PH-7 (upload operation O-photo).
T1: User xóa ảnh khỏi phiếu F.
T2: App cancel upload O-photo best-effort.
T3: Server đã có thể nhận PH-7.

Correct workflow:
    DB tombstone/mark deleted at new revision
    prevent new uploads from stale snapshot
    if server PH-7 existed -> schedule permitted remote delete
    if upload state uncertain -> reconcile/cleanup later
```

**Xóa local file ngay khi bắt đầu cancel network** có thể gây lỗi một transfer còn đang đọc tệp, đặc biệt background URLSession hoặc uploader đang có file handle. Thiết kế **file lease/reference count hoặc state machine** để chỉ xóa vật lý khi không còn consumer hợp lệ, theo privacy policy và khả năng OS. Với yêu cầu bảo mật xóa ngay, cần chính sách rủi ro riêng và cleanup server-side.

### 6.7. Bản ghi bị thay mới khi đang upload

Nếu user thay ảnh P1 bằng P2:

- P1 và P2 là **hai immutable media assets** có ID/hash khác nhau.
- Không ghi đè bytes của `P1` tại một path đang được URLSession/WorkManager đọc; sẽ phá vỡ snapshot bất biến.
- Tạo file P2, media record mới và revision form mới trong DB transaction.
- Obsolete upload P1 nếu còn pending; nếu đã chạy/ACK thì reconcile và xóa remote khi policy.
- Khi P2 upload xong, callback P1 đến muộn **không được** đặt thumbnail/file P1 thành current.

### 6.8. Hàm quyết định tính hợp lệ của work

```kotlin
data class WorkOwnerSnapshot(
    val accountKey: String,
    val sessionEpoch: String,
    val entityId: String,
    val entityRevision: Long,
    val operationId: String,
    val payloadHash: String
)

data class CurrentDomainSnapshot(
    val accountKey: String,
    val sessionEpoch: String,
    val active: Boolean,
    val entityId: String,
    val entityRevision: Long,
    val operationId: String,
    val payloadHash: String,
    val pending: Boolean
)

fun isEligible(
    worker: WorkOwnerSnapshot,
    current: CurrentDomainSnapshot
): Boolean =
    current.active &&
    worker.accountKey == current.accountKey &&
    worker.sessionEpoch == current.sessionEpoch &&
    worker.entityId == current.entityId &&
    worker.entityRevision == current.entityRevision &&
    worker.operationId == current.operationId &&
    worker.payloadHash == current.payloadHash &&
    current.pending
```

Đây là **hàm pure Kotlin** minh họa quyết định. Trong app thật, dữ liệu `CurrentDomainSnapshot` phải được đọc trong một **transaction/isolation có định nghĩa**, không lấy từ một snapshot UI cũ. Backend và local queries cũng phải ràng buộc **accountKey + entityID + operationID**, vì nhiều thực thể có thể cùng revision.

### 6.9. ACK không nên làm mất trạng thái đã chỉnh sửa

```text
Local:
    form F-19, currentRevision=8, syncState=PENDING

Response:
    operation=O7, revision=7, server ACK=OK

Wrong:
    UPDATE forms SET syncState='SYNCED' WHERE formID='F-19'

Correct:
    UPDATE outbox SET state='ACKED' WHERE op='O7' AND account='A'
    DO NOT set form revision 8 SYNCED.
    Reconcile O8 using server revision/concurrency policy.
```

Nếu user logout giữa HTTP response và local DB update, còn cần **session epoch guard**; ACK cũ chỉ được ghi vào scope cho phép theo policy. Không gửi token của phiên mới để “hoàn thiện” nghiệp vụ của phiên cũ mà chưa re-authorize.

## 7. Durable outbox: nguồn sự thật khác với scheduler

### 7.1. Model dữ liệu gợi ý

```text
SessionState:
    accountKey
    epoch (opaque UUID or monotonic generation)
    status: ACTIVE | SIGNING_OUT | SIGNED_OUT
    policyVersion

Entity:
    accountKey
    entityID
    localRevision
    serverRevision?
    mutableContent
    deletedAt?

OutboxOperation:
    accountKey
    operationID (stable UUID/idempotency key)
    sessionEpochAtCreation
    entityID
    entityRevision
    operationType: UPSERT | DELETE | MEDIA_UPLOAD
    payloadVersion
    immutablePayloadRef / payloadHash
    state:
        PENDING | IN_FLIGHT | ACKED | OBSOLETE |
        NEEDS_RECONCILIATION | CONFLICT | FAILED_PERMANENT
    attemptCount
    nextAttemptAt?
    lastErrorClass?

BackgroundTransfer:
    schedulerKind: WORK_MANAGER | BG_TASK | URL_SESSION
    schedulerID / uniqueName
    operationID
    accountKey
    epoch
    mediaFileRef?
```

**Vì sao lưu `sessionEpochAtCreation`?** Worker chạy muộn không được tự “nhặt” dữ liệu cũ của A sau khi A đăng nhập bằng phiên mới. Nếu sản phẩm cho phép giữ nháp A và tiếp tục ở session mới, cần bước **reauthorization/resume riêng** có kiểm tra quyền và trạng thái server, không âm thầm tin epoch cũ.

### 7.2. Outbox transition có trạng thái uncertain

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT: Eligible, send begins
    PENDING --> OBSOLETE: Data revised before send
    PENDING --> PARKED: Session invalid
    IN_FLIGHT --> ACKED: Verified server receipt
    IN_FLIGHT --> NEEDS_RECONCILIATION: Timeout / canceled after send
    IN_FLIGHT --> CONFLICT: Server rejects revision
    IN_FLIGHT --> FAILED_PERMANENT: Validation forbidden/policy
    NEEDS_RECONCILIATION --> ACKED: Status lookup confirms
    NEEDS_RECONCILIATION --> PENDING: Safe retry same op and payload
    NEEDS_RECONCILIATION --> CONFLICT: Revision mismatch
    PARKED --> PENDING: Explicit reauthorization under new epoch
    ACKED --> [*]
    OBSOLETE --> [*]
```

`PARKED` là trạng thái ứng dụng có thể chọn khi **giữ nháp sau logout**; nếu policy yêu cầu xóa, chuyển sang `PURGED` theo retention/deletion workflow. Không mặc định mọi app phải giữ dữ liệu. `NEEDS_RECONCILIATION` cần phân biệt với retry đơn thuần vì request có thể đã được server commit.

### 7.3. Room transaction: commit ACK bằng so sánh có điều kiện

```kotlin
import androidx.room.withTransaction

// Tất cả DAO/Entity/SessionStore là kiểu của ứng dụng.
suspend fun commitAckOnlyForCurrentRevision(
    db: AppDatabase,
    accountKey: String,
    epoch: String,
    snapshot: OperationSnapshot,
    receipt: UploadReceipt
): Boolean = db.withTransaction {
    val session = db.sessionDao().currentFor(accountKey)
    val operation = db.outboxDao().byId(
        accountKey, snapshot.operationId
    )
    val entity = db.formDao().byId(
        accountKey, snapshot.entityId
    )

    val eligible = session?.active == true &&
        session?.epoch == epoch &&
        operation?.state == "IN_FLIGHT" &&
        operation?.entityRevision == snapshot.entityRevision &&
        operation?.payloadHash == snapshot.payloadHash &&
        entity?.localRevision == snapshot.entityRevision &&
        receipt.operationId == snapshot.operationId

    if (!eligible) return@withTransaction false

    db.outboxDao().markAcked(
        accountKey,
        snapshot.operationId,
        receipt.serverRevision
    )
    db.formDao().markRevisionSynced(
        accountKey,
        snapshot.entityId,
        snapshot.entityRevision
    )
    true
}
```

Đây là **snippet minh họa transaction**, cần định nghĩa `AppDatabase`, các DAO và schema. Để chống race, **logout cũng phải cập nhật cùng session DB trong transaction**, và operation/entity queries phải ràng buộc account scope; nếu session lưu ở nơi khác, cần một thiết kế đồng bộ/locking có bảo đảm tương đương. Khi epoch khác sau logout, hàm trả false; ACK của operation cũ có thể vẫn phải được **đối soát riêng** trong scope phù hợp.

### 7.4. Không chuyển `IN_FLIGHT` thành `PENDING` mù quáng sau crash

```text
DB operation O7 = IN_FLIGHT
App process dies
Server may have accepted O7
App relaunches
```

Khôi phục:

1. Kiểm session/epoch/account và chính sách giữ dữ liệu.
2. Query operation status từ backend **nếu endpoint hỗ trợ**, hoặc retry **cùng operationID/payload** theo idempotency guarantee.
3. Không sinh operationID mới chỉ vì process khởi động lại.
4. Không tự đánh dấu ACKed nếu chưa có chứng cứ từ server.
5. Nếu server trả conflict/permanent error, chuyển đúng state.

Chỉ cần WorkManager/BGTaskScheduler reschedule không giải quyết được một HTTP operation có kết quả chưa chắc chắn.

### 7.5. Tách media upload khỏi form submit

Khi một form có ba ảnh:

```text
Upload M1 hash H1 -> operation OM1
Upload M2 hash H2 -> operation OM2
Upload M3 hash H3 -> operation OM3
Submit form F rev 8 -> operation OF8
```

Form submit có thể phụ thuộc server asset IDs của ba uploads. Nếu user xóa M2 trước khi gửi, OM2 và dependency cần được invalidated; OM1/M3 vẫn có thể hoàn thành. **Không cứ sửa form là hủy mọi upload media bất biến**; cũng không submit form tham chiếu file M2 đã bị xóa.

### 7.6. Cancellation không tạo exactly-once execution

Mạng và mobile OS thường dẫn tới **at-least-once attempts**, có thể retry sau timeout hoặc process death. Backend phải giúp đạt **exactly-once logical effect** trong phạm vi idempotency contract. Không hứa:

```text
OneTimeWorkRequest -> exactly one server transaction
BGTaskScheduler request -> exactly one execution
URLSessionTask.cancel -> exactly zero remote writes
```

Điều có thể thiết kế là **mỗi logical operation có ID/payload bất biến**, backend kiểm idempotency và account authorization, client reconcile khi cần, và local DB không nhận completion sai scope/revision.

## 8. Server contract: cancel ở mobile không tự hủy hậu quả từ xa

### 8.1. Idempotency theo tài khoản và operation

Một backend nhận mutation nên phân biệt:

```text
idempotency scope:
    (tenantID, accountID, operationID)

server records:
    payloadHash
    operation status
    server resource ID/revision
    replayable result/receipt
```

Khi nhận lại một operationID:

- **Cùng payload:** trả kết quả đã biết hoặc trạng thái operation theo contract.
- **Khác payload:** báo lỗi vi phạm idempotency contract, không âm thầm ghi đè.
- **Account khác:** không tiết lộ dữ liệu/receipt của account cũ, luôn authorization.
- **Operation còn pending server-side:** trả trạng thái phù hợp như accepted/pending, không tự coi đã hoàn tất.

Idempotency records cũng có **retention/expiry policy**. Mobile không thể giả key sẽ được server giữ mãi; cần xử lý khi operation đã ngoài cửa sổ idempotency và reconciliation không còn khả dụng.

### 8.2. Endpoint tra trạng thái operation

```http
GET /sync-operations/O7
Authorization: Bearer <credential-of-correct-account>
```

Backend có thể trả:

```json
{
  "operationID": "O7",
  "state": "COMMITTED",
  "resourceID": "F-19",
  "serverRevision": 23,
  "payloadHash": "hash-of-P7"
}
```

Các URL/response trên là **hợp đồng minh họa**. Client phải đối chiếu account, operationID, payload hash và revision trước khi gắn receipt vào local state. **Một HTTP 200 trả trang lỗi HTML hoặc một body không khớp operationID không phải ACK hợp lệ.**

### 8.3. Phân biệt trạng thái lỗi để retry đúng

| Kết quả | Hành vi | Lưu ý |
|---|---|---|
| Kết nối chưa gửi được request | Retry khi eligible | Giữ cùng operationID/payload |
| Timeout sau khi gửi | Reconcile hoặc retry idempotent | Server có thể đã commit |
| 401 | Kiểm phiên, refresh **đúng account/epoch** nếu còn hợp lệ | Không refresh cho account khác |
| 403 | Dừng/NeedsAttention | Không thử thay account để vượt quyền |
| 409/412 | Conflict, fetch server revision theo policy | Không retry mãi payload obsolete |
| 422 | Payload invalid/permanent cho operation này | Cần sửa dữ liệu → operation mới |
| 429/503 | Deferred/retryable theo policy | Backoff, Retry-After, deadline và eligibility |
| 200/201 với receipt hợp lệ | Commit ACK có guard | Không gán SYNCED cho revision mới |
| 202 Accepted | Server nhận job async, chưa chắc committed | Query trạng thái thay vì giả đã hoàn tất |
| Client task cancelled | Không rõ server đã xử lý chưa | Giữ trạng thái unknown nếu đã gửi |

### 8.4. Compensation phải là operation riêng

Nếu server đã commit O7, nhưng user xóa phiếu trước khi client nhận ACK:

```text
O7: CREATE form on server -> COMMITTED
User deletes local form -> new revision/tombstone
O8: DELETE form (authorized) -> separate operation
```

Không thể dùng WorkManager `cancelWorkById` hoặc `Task.cancel()` để xóa form trên server. Cần một **compensating mutation** riêng, có account authorization và idempotency. Nếu chính sách sản phẩm cho phép undo trong một khoảng thời gian, phải thiết kế undo ở **mức nghiệp vụ/backend**, không mượn cancellation của scheduler.

### 8.5. Token refresh và logout đồng thời

Một race nguy hiểm:

```text
T0: Worker A cần refresh token A.
T1: Logout A invalidates epoch G11.
T2: Refresh endpoint trả token mới cho G11.
T3: Worker A dùng token mới gửi request.
```

Auth repository phải **compare epoch khi lưu token mới**; nếu G11 đã invalid, không lưu/lộ token vừa nhận vào active store. Sau đó request gate phải xác minh epoch **ngay trước network send**. Server nên có cơ chế revocation/session verification và không cho token thuộc session đã revoke thực hiện thao tác trái phép. Không bảo đảm tuyệt đối “không request nào đến sau logout” chỉ bằng một flag client vì network có độ trễ và request đang in flight.

### 8.6. Không để token trong persistent scheduler payload

Android WorkManager DB, iOS background transfer metadata, error logs và task identifiers **không phải vault lưu bí mật**. Credential cần lưu trong cơ chế bảo vệ phù hợp từng OS (Android Keystore-backed secure storage nếu cần, iOS Keychain theo policy), nhưng lưu an toàn **không loại bỏ nhu cầu kiểm session epoch khi sử dụng**. Không kéo một token cũ từ job payload rồi dùng lại sau khi logout.

## 9. UX: trạng thái “đã hủy” phải nói chính xác điều gì?

Khi người dùng đăng xuất trong lúc có upload chưa hoàn tất, UI không nên âm thầm xóa phiếu, hoặc hứa “mọi dữ liệu đã hủy gửi tới máy chủ” nếu không có bằng chứng. Thông điệp cần phân biệt **đã dừng lên lịch**, **đã giữ nháp local**, **kết quả request đang chưa rõ** và **dữ liệu remote đã được commit**.

### 9.1. Quyết định trước khi logout

```text
┌────────────────────────────────────────────────────────┐
│ Đăng xuất khỏi tài khoản A                             │
│                                                        │
│ 3 phiếu chưa đồng bộ và 2 ảnh đang chờ tải lên.        │
│ Các tác vụ gửi mới sẽ dừng khi bạn đăng xuất.          │
│ Một request đã gửi có thể vẫn được máy chủ xử lý.       │
│                                                        │
│ Nháp chưa đồng bộ: sẽ được giữ riêng cho A              │
│ theo chính sách thiết bị này.                          │
│                                                        │
│ [Quay lại]                       [Đăng xuất]            │
└────────────────────────────────────────────────────────┘
```

Đây là giao diện **minh họa cho chính sách giữ nháp**; nếu sản phẩm bắt buộc xóa dữ liệu nhạy cảm khi sign-out, phải thay nội dung thông báo cho đúng. Không thiết kế hộp thoại mập mờ “Tất cả đã được lưu đám mây” khi đang offline.

### 9.2. Trạng thái dễ hiểu cho user

| Trạng thái dữ liệu | Diễn giải đúng | Không nên nói |
|---|---|---|
| `SavedLocally` | Đã commit file/DB local | “Đã gửi xong” |
| `Queued` | Chờ scheduler hoặc điều kiện mạng | “Đang upload chắc chắn” |
| `Uploading` | Một attempt đang truyền | “Server đã lưu” |
| `CancelRequested` | Đã yêu cầu dừng attempt | “Server chưa nhận gì” |
| `PausedForSignOut` | Chưa được phép tự gửi trong phiên hiện tại | “Dữ liệu đã bị xóa” |
| `NeedsReconciliation` | Request có thể đã commit, chưa có ACK rõ | “Gửi thất bại chắc chắn” |
| `ObsoleteRevision` | Có bản mới thay thế; operation cũ không còn được gửi bình thường | “Đã đồng bộ revision mới” |
| `Conflict` | Server/local không cùng version | “Cứ thử lại là được” |
| `Synced` | Đã có receipt đúng operation/revision | “Mọi bản nháp khác đều đã đồng bộ” |

### 9.3. Sau logout và login lại cùng tài khoản

Nếu policy giữ nháp:

```text
User A logout (G11) -> 3 drafts preserved, work parked.
User B login (G12)  -> không thấy dữ liệu A.
User B logout.
User A login (G13)  -> "Có 3 nháp chưa đồng bộ."
                       [Xem nháp] [Đồng bộ khi có mạng]
```

Ứng dụng phải xác minh **G13 được phép đọc/đồng bộ dữ liệu A**, đối soát những operation có thể đã đến server từ G11, rồi mới **chuyển các draft/operations được phép sang một lệnh đồng bộ mới**. Không chỉ gỡ cờ `isCancelled` trong WorkManager cũ và tin toàn bộ credentials của G11 lại đúng.

### 9.4. Khi người dùng sửa phiếu

Nếu một phiếu chưa được gửi, UI có thể đơn giản hiển thị **“Đã lưu thay đổi trên thiết bị; chờ đồng bộ”** sau transaction. Nếu phiếu đang upload bản cũ, chỉ hiện bản mới là `PENDING`, không chờ ACK của bản cũ rồi đổi sang `SYNCED`.

Khi user xóa ảnh trong lúc upload, UI có thể báo **“Đang ngừng tải ảnh này; bản trên máy chủ (nếu đã nhận) sẽ được xử lý theo chính sách xóa”**. Không hứa remote delete hoàn tất nếu app đang offline.

### 9.5. Accessibility và bảo vệ thao tác

- Nút Đăng xuất/Hủy/Tiếp tục không dùng màu làm thông tin duy nhất.
- Trạng thái offline/sync/pending cần hiển thị bằng chữ, tương thích TalkBack/VoiceOver, Dynamic Type và font scaling.
- Không phát thông báo retry mỗi giây khi OS đang trì hoãn scheduler.
- Dialog xác nhận logout phải cho user biết nháp chưa đồng bộ **được giữ hay bị xóa**, không ép chọn mà không có giải thích.
- Nút Retry cần kiểm eligibility và **không tạo operation ID mới** cho cùng một upload retry.
- Không hiển thị tên/ảnh/phiếu A khi B đang đăng nhập, kể cả trong notifications, widgets và system task previews.

## 10. Lỗi thường gặp trong worker và scheduler

### 10.1. Vì sao chỉ dùng một biến `isLoggedIn` sẽ hỏng?

```text
T0: G11 account A authenticated = true
T1: A logout -> false
T2: B login -> true
T3: Worker A nhận callback

Guard lỗi:
    if (isLoggedIn) { commitAck() }

Guard đúng:
    account==A &&
    epoch==G11 &&
    operationID==O7 &&
    revision==7 &&
    session still active for same owner
```

Boolean `isLoggedIn` không biết **ai** đang đăng nhập và **phiên** nào đã tạo công việc. Kể cả account ID bằng A sau khi login lại, epoch phải khác để không hồi sinh công việc cũ ngoài ý định.

### 10.2. Đánh dấu `CANCELLED` không chứng minh request chưa gửi

WorkInfo hoặc Swift Task có thể cho thấy trạng thái cancel. Nhưng thứ tự:

```text
server commits -> mobile sends cancel -> transport closes
```

vẫn hợp lệ. Chỉ server-side receipt/idempotency/reconciliation mới giúp xác định tác động thực. Nếu sản phẩm đòi **không bao giờ có tác động sau logout**, phải thiết kế revocation/authorization transaction/lease ở backend và xác định rõ ý nghĩa “sau logout” theo thời điểm nào; client OS cancellation không đủ.

### 10.3. Lỗi token và credential

| Anti-pattern | Hậu quả |
|---|---|
| Đưa token vào WorkManager Data | Credentials nằm trong persistent scheduler DB |
| Dùng singleton “current token” khi job A chạy | Có thể vô tình gửi A với token B |
| Refresh token sau logout nhưng vẫn persist | Session cũ được hồi sinh |
| Logout chỉ xóa UI navigation | Worker vẫn có thể gọi API |
| Revoke server bị lỗi mạng rồi giữ local session active | App tưởng logout nhưng vẫn cho gửi |
| Gửi 401 thì retry vô hạn | Work loop tiêu hao mạng/pin, không giải quyết auth |
| Log raw account/credential trong tag/name | Rò định danh qua debug/telemetry |

### 10.4. Lỗi dữ liệu và revision

| Anti-pattern | Hậu quả |
|---|---|
| Đọc payload bằng entity ID mà không pin revision | Job O7 gửi nội dung revision 8 với key O7 |
| ACK O7 gắn trực tiếp vào current form | Revision 8 bị đánh dấu SYNCED sai |
| Dùng `updatedAt` client làm version duy nhất | Clock skew/cùng millisecond gây lost update |
| Hủy mọi ảnh khi chỉ sửa quantity | Tốn băng thông, partial uploads không cần |
| Xóa file ảnh trước khi transport ngừng đọc | Upload hỏng, mất local accepted file |
| Coalesce tất cả nghiệp vụ thành trạng thái cuối | Mất audit events nếu sản phẩm yêu cầu từng event |
| Dùng cùng idempotency key cho payload khác | Backend trả duplicate sai hoặc mismatch |
| Retry với operationID mới sau timeout | Duplicate server-side mutation |
| Local DB transaction không bao gồm outbox row | Có nội dung mới nhưng không có việc đồng bộ |

### 10.5. Lỗi lifecycle và background

| Anti-pattern | Hậu quả |
|---|---|
| ViewModel RAM giữ cờ cancel duy nhất | Process death làm quên logout/revision |
| `Result.retry()` cho mọi exception | Nuốt `CancellationException` và permanent failure |
| `cancelAllWork()` mỗi logout | Hủy toàn bộ công việc không liên quan của app |
| `cancelAllTaskRequests()` khi B vẫn cần sync | Làm lỡ cơ hội chạy shared scheduler |
| Dùng dynamic BGTaskScheduler identifiers tùy user | Không phù hợp cấu hình identifiers theo OS |
| Coi BGProcessingTask là cron chính xác | Tính năng phụ thuộc vào thời gian không được bảo đảm |
| Không xử lý `expirationHandler` | Task tiếp tục ngoài budget, chưa hoàn tất state |
| Coi `Task.cancel()` là rollback URLSession | Request vẫn có thể đã gửi |
| Chỉ lưu transfer map trong RAM | Callback background sau relaunch không biết owner |
| Dùng `WorkManager.enqueueUniqueWork(KEEP)` mà bỏ race wake-up | Operation mới nằm pending nhưng không có lần wake phù hợp |
| Lập trình worker infinite loop | OS sẽ dừng, pin và tài nguyên bị ảnh hưởng |

## 11. Bảo mật, quyền riêng tư và xóa dữ liệu

### 11.1. Scope phải có ở mọi tầng

```text
OS scheduler work ID
    -> outbox operationID
    -> accountScope + sessionEpoch
    -> entityID + revision + payloadHash
    -> credential lookup for SAME active session
    -> backend tenant/account authorization
    -> conditional local receipt commit
```

Không có tầng nào được “đoán” account từ màn hiện tại hoặc token gần nhất khi có request cũ. Một job có thể chạy khi app không hiển thị UI; account đang mở thậm chí có thể không tồn tại.

### 11.2. Dữ liệu còn khi sign-out

Đối với thiết bị dùng chung:

- Xác định retention: giữ nháp theo account hay purge khi logout.
- Nếu giữ, cô lập DB/media, mã hóa theo nhu cầu và không để B truy cập A.
- Nếu purge, tính cả outbox, files, thumbnails, cached API responses và credential, nhưng không xóa mù những records có nghĩa vụ audit/legal retention riêng.
- Nếu HTTP upload có thể đã commit, ghi nhận khả năng **remote copy còn tồn tại**; cần server delete/retention workflow.
- Không hiển thị notifications/push nội dung A trên phiên B nếu policy cấm.
- Không ghi raw content/credentials trong scheduler tags, task descriptions, analytics hoặc crash logs.

**Quy trình xóa dữ liệu có thể đòi xác minh khác với hủy task.** `cancelAllWorkByTag` chỉ nói về scheduler, không gửi yêu cầu xóa server và không đảm bảo tệp trong app sandbox đã bị xóa.

### 11.3. Giới hạn của mã hóa local

Mã hóa/Keychain/Keystore bảo vệ dữ liệu lưu trữ theo threat model, nhưng không thay thế:

- Account authorization khi đọc bản ghi.
- Epoch guard trước gửi network.
- Revision guard khi commit.
- Idempotency backend.
- Chính sách user-facing về dữ liệu chưa đồng bộ.

Nếu khóa bị thu hồi/xóa khi logout, cần xác định khả năng **khôi phục các nháp được giữ**. Không tuyên bố “được giữ cho lần đăng nhập sau” khi cơ chế xóa khóa khiến tệp mã hóa không còn giải mã được.

### 11.4. Quyền công việc và đồng ý người dùng

Logout phải có ý nghĩa rõ: người dùng không muốn app tiếp tục tạo thao tác mới thay mặt phiên cũ. Nhưng công việc **đã được người dùng xác nhận trước logout** có thể đã commit trên server; không sửa lịch sử theo giả định. Với nghiệp vụ cần audit, tách:

- **Ý định tạo thay đổi đã được user xác nhận**.
- **Thời điểm máy gửi và server commit**.
- **Thời điểm phiên bị vô hiệu hóa**.
- **Hành động đền bù/xóa sau đó**, nếu được phép.

Đừng ghi `createdBy=currentUser` lúc ACK trả về; phải giữ principal đúng lúc operation được tạo và server xác minh authorization trong request.

## 12. Native và đa nền tảng: chia sẻ business contract, không giả scheduler giống nhau

| Trách nhiệm | Android | iOS | Có thể chia sẻ? |
|---|---|---|---|
| Durable outbox/schema | Room/SQLite hoặc store phù hợp | SQLite/Core Data/SwiftData hoặc store phù hợp | **Có**, ở cấp domain protocol |
| Scheduled deferred work | WorkManager | BGTaskScheduler | Chia sẻ ý định, **không** bảo đảm thời điểm |
| Account-scoped cancellation | WorkManager tags/IDs + epoch DB | Swift Tasks, BGTask requests, background URLSession + epoch DB | Chia sẻ invariant, native adapters khác |
| In-process cancellation | CoroutineWorker/coroutines | Swift Task cancellation | Cùng nguyên lý cooperative, API khác |
| Background network transfer | HTTP stack/WorkManager và OS policies | Background URLSession | Khác constraints/lifecycle |
| Local ACK transaction | Room transaction | Persistent store transaction | Cùng CAS guards |
| Backend idempotency/concurrency | HTTP/API contract | Cùng API contract | **Có**, nên giống nhau |
| Account security | Android secure credentials + backend | iOS Keychain + backend | Cùng policy, platform storage khác |
| OS background eligibility | Android scheduler/FGS rules | iOS budget/expiration/force-quit policy | **Không** thể giả tương đương |

**Khi đánh giá Flutter/React Native/Kotlin Multiplatform:** có thể chia sẻ thuật toán kiểm epoch/revision, outbox state machine và API contract. Tuy nhiên cần native bridge cập nhật đúng cho WorkManager/BackgroundTasks/URLSession, app relaunch, permissions và session lifecycle; không chọn một plugin vì nó có nút `cancel()` rồi kết luận đã giải quyết mọi race.

### 12.1. Proof of concept tối thiểu

POC đáng tin nên chứng minh:

1. Android queued/running WorkManager job A không gửi dưới token B khi logout/login.
2. iOS BGTask handler thức dậy sau A logout đọc persisted fence và không gửi A.
3. Một background URLSession task của A bị hủy đúng mapping; callback đến muộn không ghi B.
4. Một thao tác của A đã tới server trước cancel vẫn được reconcile đúng operation.
5. User sửa F rev 7 → 8 trong lúc network request; ACK rev 7 không mark rev 8 Synced.
6. Process death/restart bảo toàn DB epoch/outbox, không hồi sinh token bị xóa.
7. Retry 503 cùng key/payload không tạo resource mới.
8. Không mất những công việc của account khác hoặc các công việc công khai không liên quan.

## 13. Ma trận kiểm thử hủy tác vụ và dữ liệu thay đổi

Kiểm thử nên có **unit tests cho pure eligibility/state machine**, **integration tests cho DB transaction/outbox/backend giả**, và **device/OS tests** cho lifecycle WorkManager, BackgroundTasks, URLSession. Fake cancellation giúp kiểm logic, nhưng không chứng minh OS sẽ dừng network thực ở thời điểm giống giả lập.

### 13.1. Account, epoch và logout

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| BW-01 | Worker A G11 bắt đầu, A vẫn active G11 | Qua account/session gate nếu operation còn eligible |
| BW-02 | A logout trước worker start | Worker không gửi request dù scheduler đánh thức |
| BW-03 | A logout và B login cùng thiết bị | Worker A không dùng token/DB B |
| BW-04 | A logout rồi login lại A G13 | Worker G11 không tự hồi sinh dưới G13 |
| BW-05 | Logout A khi B có work hợp lệ | B không bị cancel hoặc bỏ dữ liệu |
| BW-06 | Logout lặp hai lần cho G11 | Idempotent fence, không vô hiệu hóa nhầm G12 |
| BW-07 | Callback của G11 đến sau B login | Không update UI/outbox B |
| BW-08 | Logout trước khi enqueue vừa bắt đầu | Enqueue gate từ chối job G11 mới |
| BW-09 | Token refresh của G11 trả sau logout | Không persist token vừa nhận vào active auth store |
| BW-10 | Server revoke lỗi do offline | Local fence vẫn có hiệu lực; remote trạng thái chưa rõ |
| BW-11 | Worker đang giữ token cũ khi G11 invalid | Client cố hủy; server vẫn authorization/revoke theo policy |
| BW-12 | User chọn giữ nháp khi logout | Dữ liệu A được park/cô lập, B không xem |

### 13.2. Sửa/xóa dữ liệu và revision

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| BW-13 | F revision 7 chưa gửi, user sửa thành 8 | O7 obsolete; tạo O8 theo contract |
| BW-14 | W7 đọc snapshot, chưa send; user sửa revision 8 | Pre-send guard chặn W7 |
| BW-15 | W7 đã gửi, user sửa revision 8 | W7 uncertain/reconciliation, không rewrite O7 payload |
| BW-16 | ACK O7 đến sau revision 8 | O7 receipt không mark F rev 8 Synced |
| BW-17 | User sửa quantity nhưng photo hash không đổi | Upload ảnh có thể tiếp tục |
| BW-18 | User thay photo file nhưng giữ cùng filename | Immutable media ID/hash tránh gửi nội dung sai |
| BW-19 | User xóa ảnh khi upload đang đọc file | File lease/cleanup policy tránh hỏng consumer |
| BW-20 | User xóa form đã có POST in-flight | Tombstone + remote compensation/reconcile |
| BW-21 | DB update revision thành công nhưng insert outbox lỗi | Transaction rollback toàn bộ, không mất đồng bộ |
| BW-22 | Một server operationID được dùng cho payload khác | Backend reject mismatch |
| BW-23 | Multi-device cập nhật cùng server ETag | 409/412 conflict, không overwrite mù |
| BW-24 | Ba edits được coalesce khi chưa gửi | Giữ final intent nếu policy cho, không mất audit bắt buộc |

### 13.3. Android WorkManager

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| BW-25 | Work A queued với tag riêng | `cancelAllWorkByTag(A)` chỉ chạm nhóm A |
| BW-26 | Work A running khi cancel | Coroutine cooperatively stop; network side effect chưa biết |
| BW-27 | `CancellationException` xảy ra trong upload | Không bị map thành `Result.retry()` |
| BW-28 | Network `IOException` khi operation còn eligible | `Result.retry()` và same operationID |
| BW-29 | Network `IOException` sau epoch bị invalid | Không retry operation G11 |
| BW-30 | HTTP 403 khi worker submit | Permanent/NeedsAttention, không vô hạn retry |
| BW-31 | HTTP 409 sau revision change | Conflict/reconciliation, không fake success |
| BW-32 | Worker request inputData có secret | Security test phát hiện thiết kế sai |
| BW-33 | `ExistingWorkPolicy.KEEP` giữa hai enqueue sát nhau | Pending operation cuối vẫn được drain/reschedule |
| BW-34 | Process chết rồi WorkManager chạy lại | Persisted session/revision được re-check |
| BW-35 | Logout A gọi `cancelAllWork()` | Test phải phát hiện B/public work bị hủy sai |
| BW-36 | WorkInfo báo CANCELLED sau server commit | Không suy remote rollback |

### 13.4. iOS BackgroundTasks và Swift concurrency

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| BW-37 | BGTask identifier chưa được cấu hình | Release check phát hiện, app có fallback outbox |
| BW-38 | BGTaskScheduler accepted submit | UI không hứa task chạy đúng giờ |
| BW-39 | A logout, pending task B còn eligible | Không `cancelAllTaskRequests()` phá B |
| BW-40 | BGProcessingTask được OS đánh thức sau logout | Handler đọc persisted fence, không gửi A |
| BW-41 | `expirationHandler` gọi trong lúc send | Swift Task cancel, operation không bị xóa mù |
| BW-42 | Swift Task hủy trước request | No new send, không ACK giả |
| BW-43 | Swift Task hủy sau request | Reconcile outcome có thể đã commit |
| BW-44 | Swift concurrency Task trong RAM, app process kill | Dữ liệu vẫn ở outbox, không hứa Task còn sống |
| BW-45 | `setTaskCompleted` bị gọi hai lần do race | Coordinator chống double completion |
| BW-46 | BGTaskScheduler request đang pending bị cancel | Không đồng nghĩa running URLSession bị cancel |
| BW-47 | Session epoch được lưu chỉ trong view model | Test relaunch phát hiện mất fence |
| BW-48 | Task handler chạy không có active account | Không lấy token cũ/không upload |

### 13.5. iOS background URLSession và HTTP

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| BW-49 | Background transfer task thuộc A | Mapping taskID/sessionID → A persisted |
| BW-50 | A logout, có tasks B/public dùng chung session | Chỉ cancel transfers A |
| BW-51 | Callback background upload đến sau relaunch | Lookup persisted mapping, không dùng current screen |
| BW-52 | User force-quit app | Không tuyên bố background upload luôn tiếp tục |
| BW-53 | A task bị cancel sau khi request hoàn tất server | Reconcile remote commit |
| BW-54 | HTTP timeout sau full POST | Retry same operationID/payload hoặc status lookup |
| BW-55 | HTTP 200 nhưng body operationID khác | Không commit ACK vào local row |
| BW-56 | HTTP 202 accepted để xử lý async | Chưa tự mark resource committed |
| BW-57 | HTTP 422 của file bị quá dung lượng | Permanent until user sửa/tạo operation mới |
| BW-58 | HTTP 503 với active operation | Retry/backoff theo policy |
| BW-59 | Idempotency record server hết hạn | Client có policy reconciliation/escalation |
| BW-60 | API truy vấn operation của account A bằng B token | Backend 403/không lộ receipt A |

### 13.6. Outbox, process death và ordering

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| BW-61 | App kill sau DB commit, trước enqueue | Startup/reconciliation đánh thức outbox |
| BW-62 | Worker start nhưng outbox row đã ACKED | Không gửi duplicate vô nghĩa |
| BW-63 | Worker stop sau mark IN_FLIGHT | Recovery phân biệt unknown với never-sent |
| BW-64 | Server ACK lost nhưng DB vẫn IN_FLIGHT | Reconcile idempotently |
| BW-65 | Logout A + session DB update trong transaction | Guard đọc epoch khác và từ chối |
| BW-66 | Worker commit ACK cạnh tranh logout DB transaction | Không commit dưới invalid epoch |
| BW-67 | Worker commit ACK cạnh tranh entity revision change | Không mark revision mới Synced |
| BW-68 | Form đã xóa nhưng stale media callback đến | Không phục hồi attachment |
| BW-69 | Worker A không có quyền đọc file nữa | No send, NeedsAttention/cleanup theo policy |
| BW-70 | Một work drain hoàn tất trước khi enqueue mới | Outbox pending không bị stranded |
| BW-71 | Operation bị retry liên tục khi 403 | Test phát hiện infinite retry và chặn |
| BW-72 | Scheduler mất thông tin vì app upgrade | Outbox/schema migration/re-enqueue giữ nguyên operation IDs |

### 13.7. Quyền riêng tư, UI và data retention

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| BW-73 | User logout A trên máy dùng chung | Không hiển thị nháp A trong UI của B |
| BW-74 | User chọn purge theo policy | Local DB/media A được xử lý đúng phạm vi |
| BW-75 | User chọn giữ nháp A | Key/metadata vẫn cho A reauthorize ở G13 khi policy cho |
| BW-76 | Clear thumbnails cache | Không xóa original accepted media |
| BW-77 | Log/telemetry background task | Không có token, ảnh/raw payload, account secret |
| BW-78 | Notification sync A xuất hiện khi B active | Nội dung nhạy cảm không lộ cho B |
| BW-79 | CancelRequested vừa được gửi | UI không nói “server đã rollback” |
| BW-80 | User chỉnh form trong lúc upload | Current UI vẫn Pending rev mới, không Synced từ ACK cũ |
| BW-81 | TalkBack/VoiceOver và font lớn | Nút logout/sync state đọc/nhấn được |
| BW-82 | App offline sau logout | Vẫn ngăn gửi A khi network trở lại |
| BW-83 | Logout remote revoke thất bại | Local UI signout đúng, không hứa server session đã revoke |
| BW-84 | User xóa lịch sử có server copy | Workflow xóa local/remote riêng, không chỉ cancel task |

### 13.8. Race/stress tests đa phiên

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| BW-85 | Enqueue 50 jobs A đồng thời với logout | Không job mới chạy dưới G11 sau fence |
| BW-86 | Logout A, login B, logout B, login A trong thời gian ngắn | Không callback chéo giữa G11/G12/G13 |
| BW-87 | 100 completion callbacks cũ đến sau revision change | Không mark current revision Synced |
| BW-88 | WorkManager cancel A và B đang upload | Không ảnh hưởng B nếu scheduler scoping đúng |
| BW-89 | BGTaskScheduler expiration khi 2 transfers in-flight | Cleanup/cancel theo owner, không xóa DB bừa |
| BW-90 | URLSession task delegate đến sau session logout | Auth/epoch guard kiểm tra lại trước local commit |
| BW-91 | Multipart upload partly received, user xóa asset | Remote orphan cleanup/reconciliation theo contract |
| BW-92 | Một request trễ đến server sau request revision mới | Server version/order checks ngăn lost update |
| BW-93 | Worker refresh token khi app đang sign out | Token refresh result bị discard |
| BW-94 | App chuyển nền/mở lại nhiều lần khi offline | Không tạo n operation IDs cho cùng intent |
| BW-95 | Server 200 success, local DB commit thất bại | Reconcile receipt, không tạo duplicate op |
| BW-96 | User xóa form rồi undo trước khi server xử lý | Business workflow/version và compensation rõ, không dựa vào scheduler cancel |

## 14. Unit test: quyết định eligibility mà không cần scheduler

### 14.1. Kotlin: cùng account nhưng khác epoch phải bị chặn

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BackgroundWorkEligibilityTests {
    private val original = WorkOwnerSnapshot(
        accountKey = "A",
        sessionEpoch = "G11",
        entityId = "F-19",
        entityRevision = 7L,
        operationId = "O7",
        payloadHash = "H7"
    )

    private fun current(
        account: String = "A",
        epoch: String = "G11",
        revision: Long = 7L
    ) = CurrentDomainSnapshot(
        accountKey = account,
        sessionEpoch = epoch,
        active = true,
        entityId = "F-19",
        entityRevision = revision,
        operationId = "O7",
        payloadHash = "H7",
        pending = true
    )

    @Test
    fun acceptsExactlyMatchingOwner() {
        assertTrue(isEligible(original, current()))
    }

    @Test
    fun rejectsSameAccountAfterRelogin() {
        assertFalse(
            isEligible(original, current(epoch = "G13"))
        )
    }

    @Test
    fun rejectsRevisionChange() {
        assertFalse(
            isEligible(original, current(revision = 8L))
        )
    }

    @Test
    fun rejectsDifferentAccount() {
        assertFalse(
            isEligible(original, current(account = "B"))
        )
    }
}
```

Đây là unit tests cho **pure function** đã định nghĩa ở mục 6. Không cần WorkManager hay permission, nhưng **không thay** test race trong DB/network. Nếu tác vụ được tạo từ snapshot hợp lệ rồi session invalid ngay sau phép kiểm, vẫn phải có **guard lần hai và server authorization**.

### 14.2. Swift: kiểm session epoch trước operation

```swift
import Foundation
import XCTest

struct WorkEnvelope: Equatable {
    let account: String
    let epoch: UUID
    let documentRevision: Int
    let operationID: UUID
}

func mayExecute(
    work: WorkEnvelope,
    activeAccount: String?,
    activeEpoch: UUID?,
    currentRevision: Int
) -> Bool {
    activeAccount == work.account &&
    activeEpoch == work.epoch &&
    currentRevision == work.documentRevision
}

final class BackgroundSessionGuardTests: XCTestCase {
    func testOldEpochRejectedEvenWhenSameUserLogsBackIn() {
        let g11 = UUID()
        let g13 = UUID()
        let w = WorkEnvelope(
            account: "A",
            epoch: g11,
            documentRevision: 7,
            operationID: UUID()
        )
        XCTAssertFalse(
            mayExecute(
                work: w,
                activeAccount: "A",
                activeEpoch: g13,
                currentRevision: 7
            )
        )
    }

    func testRevision8RejectsWorkForRevision7() {
        let epoch = UUID()
        let w = WorkEnvelope(
            account: "A",
            epoch: epoch,
            documentRevision: 7,
            operationID: UUID()
        )
        XCTAssertFalse(
            mayExecute(
                work: w,
                activeAccount: "A",
                activeEpoch: epoch,
                currentRevision: 8
            )
        )
    }
}
```

Ví dụ không chứa networking, BGTaskScheduler hay file transfer. Trong ứng dụng thật, còn phải kiểm operation ID, payload hash, record ownership và outbox status dưới DB transaction; không dùng pure test làm bằng chứng side effects server bị rollback.

### 14.3. Integration test: race giữa ACK cũ và revision mới

```text
Arrange:
    Account A, epoch G11 active
    Form F-19 localRevision=7
    Outbox O7, payload P7, state=IN_FLIGHT

Act:
    Freeze network ACK for O7.
    User changes form quantity, localRevision=8.
    DB creates O8/P8 and marks O7 obsolete/reconciliation.
    Release ACK for O7.

Assert:
    O7 remote receipt is tracked/reconciled under A.
    Form F-19 revision 8 stays PENDING.
    No update "F-19 SYNCED" without revision compare.
    O8 remains with its own operationID/payload.
```

### 14.4. Integration test: logout và request đang chạy

```text
Arrange:
    Worker WA: A/G11, operation O7.
    Fake server delays response after commit.

Act:
    Start WA; server commits O7.
    User logs out A; persisted epoch G11 invalid.
    Login B/G12.
    Release server response for O7.

Assert:
    No B form/outbox changes from O7.
    No token B used to retry O7.
    Remote effect O7 is not assumed absent.
    Pending A state follows retention/reconciliation policy.
```

### 14.5. Thử nghiệm thật không thể thay bằng mock

WorkManager/BackgroundTasks và URLSession phụ thuộc OS scheduler, mạng, pin, background settings, thiết bị và phiên bản SDK. Unit tests có thể mô phỏng cancellation và fake server, nhưng **không đo được đầy đủ** việc OS dừng worker, relaunch background URLSession hoặc thời điểm BGProcessingTask được cấp thời gian. Test trên máy thật với **airplane mode, force-stop, logout, app kill, app upgrade, network toggles và thiết bị dùng chung** theo chính sách nền tảng.

## 15. Bài thực hành: logout, sửa phiếu và đồng bộ ngoại tuyến

### 15.1. Bối cảnh và giả định chung

Ứng dụng **Kiểm Kê Nhanh** có Android và iOS. Nhân viên tạo phiếu kiểm kê và ảnh tại kho khi mạng yếu. Khi có điều kiện, tác vụ nền tải lên backend. Hệ thống có:

- Tài khoản **A**, **B**, tách tenant/account scope và local data.
- Mỗi lần đăng nhập tạo một **session epoch mới**; A lần một dùng **G11**, B dùng **G12**, A đăng nhập lại dùng **G13**.
- Phiếu F-19 có revision local, mỗi mutation có **operationID** và **payload bất biến**. Backend hỗ trợ idempotency scope theo account/operation và kiểm server revision.
- Android dùng **WorkManager** với account tags; iOS dùng **BGTaskScheduler** chung cho feature sync và background URLSession cho file-backed upload.
- Logout làm **invalidate epoch bền vững trước**, hủy jobs/transfers hợp scope, dừng refresh credentials và áp dụng chính sách giữ/xóa dữ liệu.
- Trong bài này, giả định policy **giữ nháp chưa đồng bộ của A một cách cô lập** để có thể reauthorize khi A đăng nhập lại; không tự bật lại job G11.
- Một `cancel()` phía client không xóa kết quả đã commit ở backend.
- Một ACK cho revision cũ **không** đánh dấu revision mới là Synced.

**Các nhánh A–F dưới đây độc lập với nhau**: không cộng số phiếu, work IDs, timestamps hoặc trạng thái giữa các nhánh; nếu có server ACK/commit phải được nói rõ trong chính nhánh.

### 15.2. Nhánh A — Logout A, login B rồi login lại A

Ở nhánh này:

```text
T0: User A/G11 đang có worker WA gửi operation O7.
T1: A logout; app invalidate G11.
T2: App gọi WorkManager cancelAllWorkByTag(A).
T3: B/G12 login trên cùng thiết bị.
T4: WA nhận callback từ network; server báo ACK O7.
T5: B logout; A login lại bằng G13.
```

Câu hỏi:

1. Ở T1, thao tác nào là **security/data fence**, thao tác nào là **scheduler cancellation**?
2. T4 callback có được update phiếu đang mở của B hoặc dùng token B không?
3. T5 cùng account A nhưng epoch G13: worker WA/G11 có được tự resume không?
4. ACK O7 có thể cho biết điều gì về server, và vì sao cancel ở T2 không biến O7 thành “chưa gửi”?
5. Nếu user muốn tiếp tục nháp A/G11 dưới G13, cần thêm bước gì trước khi lên lịch đồng bộ?
6. Nếu thiết bị thực tế là máy dùng chung có policy xóa nháp khi logout, giải pháp có thể thay đổi thế nào?

### 15.3. Nhánh B — Revision 7 đang gửi, user sửa thành 8

```text
T0: Form F-19 account A, revision=7, quantity=12.
T1: Worker W7 gửi P7 với operationID=O7,
    server revision dự kiến=22 (If-Match).
T2: User đổi quantity=15; local transaction tạo revision=8,
    operation O8/payload P8, hash H8; O7 không còn current.
T3: Server thực sự commit O7 và tăng server revision=23.
T4: ACK O7 đến client sau T2.
```

Câu hỏi:

1. W7 có phải **hoàn toàn không có tác động từ xa** vì user đã sửa ở T2 không?
2. Có được dùng ACK O7 để gắn `F-19 revision=8 SYNCED` không?
3. O8 có nên giữ operationID O7 không? Tại sao?
4. Nếu O8 còn dùng `If-Match: 22`, server có thể trả gì và app phải làm gì?
5. Nếu một ảnh đã upload với immutable hash H1 vẫn hợp lệ cho cả revision 7 và 8, có bắt buộc hủy upload ảnh không?
6. Nếu hệ thống bắt buộc lưu audit mọi thay đổi quantity, có được coalesce O7/O8 thành một operation duy nhất tùy tiện không?

### 15.4. Nhánh C — Đếm trạng thái của 48 outbox rows

Tại thời điểm đầu của một lần đồng bộ độc lập, outbox của **tài khoản A/G11** có **48 operations**, chia **bốn nhóm không chồng lấn**:

| Nhóm ban đầu | Số operation | Trạng thái |
|---|---:|---|
| Đã ACKED từ trước | 10 | Không cần gửi lại |
| Đã OBSOLETE trước khi gửi | 8 | Bị thay bằng revision mới |
| Thiếu file nguồn chưa thể xử lý | 6 | NEEDS_ATTENTION, không gửi |
| Eligible và đang PENDING | 24 | Có thể gửi khi còn G11 hợp lệ |

Trong 24 operations eligible, worker đã **bắt đầu gửi đúng 15**, còn **9 chưa gửi**. Trong 15 đã gửi, các kết quả **không chồng lấn**:

- **12 operations** có ACK commit hợp lệ từ server.
- **2 operations** nhận lỗi `503` tạm thời; theo giả định của riêng bài tập, server có xác nhận rõ **chưa commit** hai operations này, nên được xem là retryable nếu epoch còn hợp lệ.
- **1 operation** nhận `409` conflict, cần xử lý revision.

Ngay sau đó, A logout làm G11 invalid. Policy giữ dữ liệu của A nhưng không được gửi jobs G11 nữa.

Câu hỏi:

1. Ban đầu có bao nhiêu operations **không eligible để gửi**?
2. Tỷ lệ operations eligible trong tổng 48 là bao nhiêu phần trăm?
3. Sau batch 15 requests, còn bao nhiêu trong nhóm 24 **chưa từng gửi**?
4. Trong tổng 48, lúc ngay trước logout có bao nhiêu **ACKED**, **OBSOLETE**, **NEEDS_ATTENTION**, **ACK 503 retryable**, **CONFLICT** và **chưa bắt đầu gửi**?
5. Sau logout, bao nhiêu operations từ nhóm **503 retryable + chưa gửi** phải được **parked**, không retry bằng G11?
6. Khi A login lại G13, có được cho scheduler chạy cả 11 operations đó ngay mà không reauthorize/reconcile không?
7. Vì sao một attempt `503` ngoài thực tế thường vẫn cần xem xét **server state/idempotency**, dù bài tập đã cho giả định “chưa commit”?

### 15.5. Nhánh D — Android hủy theo tag

Một thiết bị có **7 WorkManager works** được gắn ownership rõ:

| Nhóm | Số work | Trạng thái |
|---|---:|---|
| Account A | 4 | 2 queued, 2 running |
| Account B | 2 | 1 queued, 1 running |
| Public maintenance | 1 | queued |

User A logout và gọi `cancelAllWorkByTag(accountA)`. Giả định tất cả bốn jobs A đều được gắn đúng tag, các jobs khác không mang tag A. **Một trong hai requests đang chạy của A đã tới server trước khi client hủy**, chưa biết commit hay chưa.

Câu hỏi:

1. Có bao nhiêu works được **nhắm mục tiêu cancel**?
2. Bao nhiêu works của B và public **không phải mục tiêu cancel**?
3. Có thể kết luận bao nhiêu operations của A chắc chắn **không có remote side effect** chỉ dựa vào status `CANCELLED`?
4. Nếu một màn hình vẫn enqueue một work A mới sau cancel, loại guard nào cần ngăn?
5. Có nên dùng `cancelAllWork()` thay `cancelAllWorkByTag(A)` không?
6. Nếu WorkManager dùng KEEP và work cũ vừa dừng, cách nào bảo đảm operation mới trong DB không bị stranded?

### 15.6. Nhánh E — iOS có background transfers dùng chung session

Một iPhone có **9 active background URLSession tasks**, mapping bền vững theo session/task ID:

| Chủ sở hữu | Số transfer |
|---|---:|
| Account A | 5 |
| Account B | 3 |
| Public maintenance | 1 |

App còn có một **BGProcessingTaskRequest identifier chung** dùng để đánh thức outbox drain. A logout; B vẫn active và có pending operations.

Câu hỏi:

1. Bao nhiêu URLSession tasks cần **target cancel** khi A logout?
2. Bao nhiêu tasks của B/public cần được giữ?
3. `BGTaskScheduler.cancel(taskRequestWithIdentifier:)` có tự cancel cả 5 background URLSession transfers A không?
4. Nếu hủy shared pending BGTask request, ảnh hưởng gì đến operations B?
5. Nếu app được OS khởi động lại để nhận delegate callback transfer A, cần dữ liệu nào để xác định đúng owner?
6. Khi URLSession task A đã gửi hết bytes trước khi `cancel()`, có thể khẳng định server không lưu không?

### 15.7. Nhánh F — Không rõ server đã nhận bao nhiêu

Một đợt thử độc lập có **7 logical operations** của A:

- **3 operations** đã nhận receipt từ server, được xác nhận COMMITTED.
- **2 operations** bị user hủy **trước khi transport bắt đầu**, có chứng cứ chưa gửi request.
- **2 operations** đã được gửi, nhưng user logout trong lúc chờ response; kết quả backend **chưa rõ**.

Câu hỏi:

1. Tối thiểu bao nhiêu operations **đã commit phía server**?
2. Tối đa bao nhiêu operations **có thể đã commit**, dựa đúng dữ kiện?
3. Có được đưa cả 7 về “đã hủy thành công” hoặc “đều chưa gửi” không?
4. Hai operations không rõ kết quả cần dùng cơ chế gì để xác định trạng thái?
5. Nếu phải gửi lại, idempotency key/payload nên xử lý thế nào?
6. Nếu logout A rồi B login, hai operations chưa rõ có được reconcile bằng token B không?

### 15.8. Sản phẩm người học cần nộp

Thiết kế gồm:

1. **Logout state machine** từ ACTIVE → SIGNING_OUT → SIGNED_OUT, có session epoch.
2. Sơ đồ **Android WorkManager cancellation + DB fence** theo account.
3. Sơ đồ **iOS BGTaskScheduler + background URLSession owner mapping**.
4. **Revision-aware outbox** có operation ID và immutable payload hash.
5. **Conditional ACK transaction** so account, epoch, entity ID, revision, operation.
6. **Server idempotency/status protocol** cho timeout, conflict và compensation.
7. Chính sách **keep/purge offline draft** và UX trước/sau logout.
8. Đáp án số liệu của nhánh C, D, E, F có đủ công thức/số lượng.
9. Ba unit tests, ba integration tests, tám device/OS tests; tối thiểu có một case **logout/login B**, một **revision ACK đến muộn**, một **process death**, một **server-committed-before-cancel** và một **iOS URLSession relaunch**.

## 16. Đáp án và gợi ý tự đối chiếu

### 16.1. Nhánh A — Đúng tài khoản chưa đủ, phải đúng epoch

| Thời điểm | Quyết định đúng |
|---|---|
| T1 logout A/G11 | Persistently invalidate G11 trước; ngừng scheduler enqueue và refresh token G11 |
| T2 WorkManager cancel | Chỉ là yêu cầu hủy jobs có scope A; không bảo đảm rollback server |
| T3 B/G12 active | Mọi callback A/G11 bị chặn khỏi UI/DB của B |
| T4 ACK O7 đến | Receipt có thể chứng minh server đã commit O7; ghi nhận/đối soát dưới scope A nếu policy cho, không gắn vào B |
| T5 A/G13 login lại | G11 vẫn invalid dù account bằng A; cần reauthorize/resume nháp A một cách tường minh |

Nếu policy giữ nháp, A/G13 có thể được xem danh sách phiếu chưa đồng bộ **sau khi xác minh quyền sở hữu** và đối soát O7; những operations còn hợp lệ có thể được **reattach với session mới theo transaction đã thiết kế**. Không sửa tùy tiện operation đã gửi thành payload mới. Nếu policy xóa dữ liệu signout, phải purge đúng phạm vi account/credentials/files và thông báo rằng **side effect trên server trước logout có thể vẫn còn**; nếu được phép, xử lý remote deletion/compensation riêng.

### 16.2. Nhánh B — ACK rev 7 không xác nhận rev 8

Ở T3, server **đã commit O7/P7** dù user sửa local ở T2, vì request tới server trước khi client hủy hoặc đánh dấu obsolete.

```text
O7:
    local revision 7
    quantity 12
    server ACK revision 23

O8:
    local revision 8
    quantity 15
    pending until its own operation is verified
```

Không được đánh dấu F rev 8 là Synced nhờ ACK O7. **O8 phải có operationID riêng** và payload/hash P8 bất biến. Nếu gửi O8 với `If-Match: "22"` trong khi server đã ở revision 23, backend hợp chuẩn có thể trả **412 Precondition Failed** hoặc conflict; client phải fetch server revision, rebase/merge hoặc hỏi người dùng theo policy, không dùng `force overwrite` hoặc retry vô hạn.

Ảnh hash H1 không đổi **không bắt buộc hủy upload** khi chỉ quantity thay đổi. Ngược lại, nếu từng quantity change là audit event bắt buộc, **không coalesce** làm mất lịch sử. Quyết định dựa vào operation semantics.

### 16.3. Nhánh C — 48 operations và sáu trạng thái

Ban đầu:

```text
All operations         = 48
ACKED already          = 10
OBSOLETE               = 8
NEEDS_ATTENTION        = 6
Eligible PENDING       = 24

Initially not eligible = 10 + 8 + 6
                       = 24

Eligible percentage    = 24 / 48 * 100%
                       = 50%
```

Trong 24 eligible, có **15** đã bắt đầu request, **9** chưa bắt đầu:

```text
Started = 12 ACK + 2 retryable 503 + 1 conflict 409
        = 15
Not started = 24 - 15 = 9

At time just BEFORE logout:
    ACKED = 10 + 12 = 22
    OBSOLETE = 8
    NEEDS_ATTENTION (source file missing) = 6
    RETRYABLE (503, explicitly not committed) = 2
    CONFLICT = 1
    PENDING and not started = 9

Total = 22 + 8 + 6 + 2 + 1 + 9 = 48
```

Sau logout, **2 retryable + 9 chưa gửi = 11 operations phải được park/không gửi bằng G11**. 22 ACK không tự cần gửi lại; 8 obsolete không được resurrect; 6 missing source vẫn cần can thiệp; 1 conflict cần giải quyết revision. Khi A/G13 login lại, không “bật lại 11 jobs” ngay; phải kiểm tra account, data revisions, server state, retention policy và **reattach/replan** những operations còn được phép.

**Vì sao nhánh này nêu rõ 503 chưa commit?** Trên hệ thống thật, một 503 hoặc timeout từ proxy/service **không phải lúc nào cũng xác nhận transaction chưa commit ở backend**. Client phải dùng idempotency/status lookup và có thể giữ `NEEDS_RECONCILIATION`. Đề bài đã cung cấp giả định đặc biệt để phép đếm tách bạch; không biến giả định đó thành quy luật chung.

### 16.4. Nhánh D — Hủy bốn WorkManager jobs thuộc A

```text
Total WorkManager works = 7
Account A tagged        = 4 (2 queued, 2 running)
Account B tagged        = 2
Public work             = 1

Cancellation targets A  = 4
Not targeted            = 2 + 1 = 3
```

`cancelAllWorkByTag(A)` **nhắm 4 works**, không chủ đích hủy 3 works còn lại. **Không thể tính được bao nhiêu remote effects đã không xảy ra** từ trạng thái `CANCELLED`, vì ít nhất một A request đã tới server và chưa biết commit. Hai jobs A còn queued nếu chưa hề bắt đầu transport thì có thể không có side effect, nhưng muốn kết luận cho từng operation phải kiểm tra thực trạng và chứng cứ tương ứng.

Để tránh enqueue sau cancel, dùng **persisted session fence + account-aware scheduling gate**. Không dùng `cancelAllWork()` vì nó hủy cả jobs B/public không liên quan. Với KEEP coalescing race, dùng **durable outbox** và cơ chế re-schedule/drain-lại khi còn pending, kèm integration test tại ranh giới worker vừa kết thúc.

### 16.5. Nhánh E — Hủy năm URLSession transfers của A

```text
Total background transfers = 9
Account A                  = 5
Account B                  = 3
Public                     = 1

Cancel targeted A          = 5
Not targeted              = 3 + 1 = 4
```

Hủy pending BGTaskScheduler request bằng `cancel(taskRequestWithIdentifier:)` **không tự cancel background URLSession tasks**. Nếu hủy request chung, B có thể mất cơ hội được OS đánh thức để drain outbox. Cần giữ/điều phối lại shared BGTask request theo các operations B còn eligible, và hủy **đúng năm transfer A** qua session task API được mapping theo account.

Nếu OS relaunch app và delegate callback đến, đọc mapping **backgroundSessionID + taskID → operationID + accountScope + sessionEpoch + revision** từ persistent storage; không đoán owner bằng tài khoản đang mở UI. Client cancel sau khi gửi hết bytes **không chứng minh server chưa lưu**; reconcile như một operation có outcome uncertain.

### 16.6. Nhánh F — Khoảng kết quả phía server, không phải một con số chắc chắn

```text
Total logical operations = 7
Confirmed COMMITTED      = 3
Confirmed not sent       = 2
Sent, no ACK             = 2

Minimum possible server commits = 3
Maximum possible server commits = 3 + 2 = 5
```

Hai operations chắc chắn chưa gửi **không thể đã commit do chính attempts này** theo giả định. Hai operations đã gửi nhưng chưa ACK có thể:

- Cả hai chưa commit → tổng 3.
- Một đã commit → tổng 4.
- Cả hai đã commit → tổng 5.

Không được kết luận **0 hoặc 7**, và cũng không được đánh dấu toàn bộ là “đã hủy thành công”. Với hai outcomes không rõ, dùng **server operation-status lookup** hoặc retry **cùng operation ID/payload bất biến** nếu idempotency contract cho phép. Khi B đang active, không dùng token B để truy vấn hoặc gửi thao tác của A.

### 16.7. Bộ kiểm thử gợi ý nộp cùng lời giải

**Unit tests:**

1. Worker A/G11 bị reject dưới A/G13 dù account bằng nhau.
2. Worker F rev 7 bị reject khi current revision=8.
3. Eligibility reject khi operation state=ACKED, obsolete hoặc payload hash khác.

**Integration tests:**

1. Logout A và login B trong lúc HTTP ACK của A bị giữ lại, bảo đảm B không nhận completion.
2. Sửa form rev 7→8 trong lúc worker đã send P7; ACK O7 không mark rev 8 SYNCED.
3. Process death sau `IN_FLIGHT`, server có thể commit; retry/lookup cùng operationID, không tạo duplicate.

**Device/OS tests:**

1. Android WorkManager queued A, logout rồi mạng bật lại: worker không gửi A.
2. Android WorkManager running khi logout: không commit local sai epoch; kiểm server.
3. Android A/B work chung thời điểm: hủy A không hủy B.
4. Android DB outbox có row mới sát thời điểm KEEP worker kết thúc: row không bị stranded.
5. iOS BGTaskScheduler request được cancel nhưng background URLSession task riêng: phân biệt hai kết quả.
6. iOS background URLSession callback sau app relaunch: mapping persisted đúng account.
7. iOS expiration của BGProcessingTask: cooperative cancellation và outbox được giữ.
8. Thiết bị offline → logout → login lại cùng A epoch mới: có hướng dẫn reauthorize nháp và không tự dùng token cũ.

## 17. Checklist triển khai và phát hành

1. **Xác định ý nghĩa logout:** dừng tác vụ mới, hủy attempt hiện tại, retention nháp và remote revoke.
2. **Phân biệt queued/running/sent/committed/ACKed**; không có một boolean “cancelled” thay hết.
3. **Account scope có ở DB, work spec, transport và backend**.
4. **Session epoch bền vững**, thay khi logout/đổi session và kiểm khi worker chạy lại.
5. **Entity revision/payload hash rõ**, công việc không dựa vào snapshot UI cũ.
6. **OperationID ổn định cho retry**, payload bất biến đối với cùng ID.
7. **Không lưu token trong scheduler inputs**, tags hoặc taskDescription.
8. **Token lookup kiểm đúng account/epoch**, refresh result không hồi sinh epoch đã invalid.
9. **Logout fence trước cancel**, ngăn work mới enqueue sau cancel.
10. **Cancel scoped**, không hủy mọi work của app khi chỉ account A logout.
11. **WorkManager tags/unique names được quản lý**, không rò thông tin nhạy cảm.
12. **`CoroutineWorker` không nuốt `CancellationException`** và không retry permanent failure.
13. **Retry chỉ khi operation còn eligible**, backoff/jitter và server rate limits được tôn trọng.
14. **`ExistingWorkPolicy.KEEP` race được kiểm thử**, outbox row không bị stranded.
15. **Worker có kiểm tra trước send và trước local commit**.
16. **Conditional ACK trong transaction**, so account/epoch/entity/revision/operation.
17. **Mọi DB mutation và outbox insert cùng transaction** khi cần atomicity.
18. **Process death không làm mất logout fence/outbox**, không dùng RAM flag duy nhất.
19. **In-flight result có outcome uncertain**, không xóa idempotency metadata bừa bãi.
20. **Server hỗ trợ idempotency và authorization**, không giả cancellation là remote rollback.
21. **Server revision/ETag hoặc conflict protocol** ngăn stale write overwrite bản mới.
22. **Xóa bản ghi khi upload** có tombstone/remote cleanup và bảo vệ file đang được đọc.
23. **Không hủy media bất biến không phụ thuộc field vừa sửa** trừ khi policy yêu cầu.
24. **iOS BGTaskScheduler có identifier hợp lệ**, register/configuration theo yêu cầu OS.
25. **iOS expiration handler có bounded cleanup và completion coordination**.
26. **BGTaskScheduler không được giả chạy đúng giờ hoặc chắc chắn chạy sau force-quit**.
27. **Background URLSession mapping persisted**, relaunch callback kiểm đúng owner.
28. **URLSession task cancellation không gộp với BGTaskScheduler cancellation**.
29. **Giữ/xóa nháp khi logout theo privacy policy**, không tự phát minh retention.
30. **Original accepted media không bị xóa do clear cache** hoặc scheduler cancel chung.
31. **Không thông báo B về nháp/ảnh A** trong UI/widgets/notifications.
32. **Error states rõ:** 401, 403, 409/412, 422, 429/503, timeout, cancellation.
33. **Phân biệt SavedLocally, PendingUpload, NeedsReconciliation, Synced**, không báo quá khả năng xác minh.
34. **Thử nghiệm nhiều phiên A→B→A**, logout khi HTTP đã gửi và khi chưa gửi.
35. **Đối chiếu WorkManager, Android FGS/background rules, iOS BackgroundTasks/URLSession và chính sách store hiện hành** với SDK mục tiêu.

### 17.1. Tài liệu nền tảng để đối chiếu khi triển khai

| Chủ đề | API/tài liệu chính thức |
|---|---|
| Android scheduled work | Android Developers — WorkManager, OneTimeWorkRequest, Constraints, ExistingWorkPolicy |
| Android cancel và coroutine | Android Developers — `WorkManager.cancelWorkById`, `cancelAllWorkByTag`, `CoroutineWorker` |
| Android Room transaction | Android Developers — Room `withTransaction`, database transaction consistency |
| Kotlin structured cancellation | Kotlin Coroutines — `CancellationException`, `ensureActive`, cooperative cancellation |
| iOS background scheduling | Apple Developer — BackgroundTasks, `BGTaskScheduler`, `BGProcessingTask`, task expiration |
| Swift structured concurrency | Apple Developer — Swift `Task.cancel`, `Task.checkCancellation`, actors |
| iOS background transfers | Apple Developer — background `URLSessionConfiguration`, `URLSessionTask`, relaunch/session delegate |
| Server idempotency | API contract/docs của backend — stable operation IDs, payload hashes, ETag/If-Match và operation status |
| Privacy/retention | Android/iOS secure storage guidance và chính sách dữ liệu doanh nghiệp |

**Lưu ý phiên bản:** API của WorkManager, Kotlin coroutines, BackgroundTasks, URLSession và những hạn chế background có thể thay đổi theo Android/iOS release, target/deployment SDK hoặc policy cửa hàng. Trước khi triển khai, kiểm tra tài liệu chính thức cho **phiên bản thư viện/OS trong dự án**, chạy POC với thiết bị thật và không suy từ một demo foreground rằng background execution được OS bảo đảm.

## 18. Tổng kết

Hủy tác vụ khi người dùng đăng xuất hoặc thay đổi dữ liệu là bài toán **nhất quán và quyền sở hữu**, không đơn thuần là gọi `cancel()`. **Scheduler cancellation** chỉ điều phối các lần thực thi; **persisted session epoch/account fence** ngăn thao tác sai phiên, **entity revision** chặn snapshot cũ ghi đè bản mới, **operation ID/payload bất biến** hỗ trợ retry không tạo duplicate, và **backend authorization/idempotency** xử lý request đã vượt qua ranh giới mạng.

Trên Android, WorkManager thích hợp để đánh thức outbox theo điều kiện nhưng cần cancel đúng tag, xử lý `CoroutineWorker` cancellation và kiểm dữ liệu lúc chạy. Trên iOS, `BGTaskScheduler`, Swift Tasks và background `URLSession` có những vai trò/hạn chế khác nhau, đều cần owner mapping bền vững và guard khi được OS chạy lại. Không có hệ điều hành nào bảo đảm một yêu cầu hủy từ mobile sẽ tự đảo ngược transaction đã được server commit.

**Điểm cần nhớ:** **Hủy lần chạy không đồng nghĩa hủy tác động; đăng xuất không đồng nghĩa xóa dữ liệu; và ACK của phiên bản cũ không đồng nghĩa phiên bản mới đã đồng bộ.** Thiết kế đúng cần kiểm account, epoch, revision và operation **trước lẫn sau network**, lưu outbox có thể phục hồi, phân quyền backend và thông báo trạng thái trung thực cho người dùng.








