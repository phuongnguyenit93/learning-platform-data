# Thiết kế interface cho storage, network và API thiết bị

> **Chương:** Chia sẻ mã và tích hợp  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, dùng SDK gốc, quản lý vòng đời và quyền, lưu trữ ngoại tuyến, tác vụ nền; đánh giá khi nào nên chia sẻ mã bằng giải pháp đa nền tảng.  
> **Mục tiêu:** Thiết kế những **hợp đồng interface (port)** mà nghiệp vụ có thể dựa vào, trong khi storage, HTTP và API thiết bị được cài đặt bằng **adapter phù hợp từng platform**; giữ vững semantics về dữ liệu bền, lỗi, hủy tác vụ, phiên đăng nhập, quyền riêng tư và khả năng kiểm thử.  
> **Lưu ý bằng chứng:** Ví dụ Android/Kotlin, Swift/iOS, Kotlin Multiplatform và pseudocode ở đây là mẫu học tập; **không build, chạy trên thiết bị, gọi cloud, thử SDK hay thực hiện STEP 6 QA** trong bước soạn. Kỳ vọng trong ma trận thử nghiệm không được gọi là kết quả đã chạy.

**Tình huống dẫn nhập.** Ứng dụng FieldNotes cho nhân viên tạo biên bản `R-101`, sửa nháp `D-17`, đính kèm ảnh, chọn vị trí, làm việc khi mất mạng và đồng bộ sau khi kết nối lại. Phiên bản Android lưu nháp bằng Room, gửi API bằng OkHttp/Retrofit và chọn ảnh qua Android Photo Picker; phiên bản iOS dùng cơ chế lưu local, `URLSession`, `PhotosPicker` và Core Location. Nếu ViewModel hoặc UI điều khiển trực tiếp từng SDK, mã đồng bộ bị lặp, unit test cần thiết bị thật, thay HTTP client có thể ảnh hưởng validation và xử lý quyền sẽ rải khắp màn hình.

Giải pháp không phải tạo một interface bao trọn mọi API hệ điều hành, cũng không phải chia sẻ **100% mã nguồn**. Cần chọn **ranh giới ổn định về ý nghĩa nghiệp vụ**, mô tả rõ điều gì chắc chắn xảy ra sau một lệnh `save`, `upload`, `pickPhoto` hoặc `currentLocation`, và để adapter xử lý khác biệt của Android/iOS. Bài tập trung vào ba cổng chính — **storage**, **network**, **device APIs** — cùng cách dùng chúng trong ứng dụng native, Kotlin Multiplatform (KMP), Flutter hoặc React Native.

## 1. Vấn đề cần giải: phụ thuộc SDK làm mờ hợp đồng nghiệp vụ

### 1.1. Một lớp phụ thuộc cả ba nền tảng rất khó bảo trì

Ví dụ *pseudocode chống mẫu*:

~~~text
ReportScreen:
  opens Android SQLite database or iOS persistent container
  calls platform HTTP client with raw bearer token
  reads Photos permission and constructs a media file path
  schedules a background job when the screen disappears
  marks "synced" if upload progress reaches 100%
~~~

Trong một màn hình như vậy, rất khó test: sau khi người dùng lưu nháp offline rồi thoát app, dữ liệu có còn không? Nếu OS thu hồi quyền ảnh, UI có hiểu đây không phải network failure? Nếu HTTP request hoàn tất sau khi đổi tài khoản, kết quả có được ghi vào cache của account mới không?

### 1.2. Ranh giới cần bảo vệ là semantics, không phải tên thư viện

| Điều nghiệp vụ cần | Hợp đồng đáng tin | Chi tiết adapter được phép thay |
| --- | --- | --- |
| Mở nháp | Đọc đúng `draftId` trong `account/workspace` | Room, SQLite, Core Data, SwiftData, SQLDelight. |
| Lưu nháp | Durable commit hoặc báo lỗi, có revision/check conflict | Transaction API, dispatcher, serialization. |
| Đồng bộ | Trả về server receipt xác nhận hoặc lỗi có phân loại | Retrofit, OkHttp, Ktor, `URLSession`. |
| Chọn ảnh | Người dùng chọn/cancel, app nhận handle hợp lệ theo quyền | Photo Picker, PhotosPicker, document provider. |
| Lấy vị trí | Fix có độ chính xác/timestamp hoặc denied/unavailable | Fused Location, Core Location, manual map pin. |
| Làm nền | Lưu ý định công việc; OS có thể trì hoãn thực thi | WorkManager, BGTaskScheduler, background URLSession. |

Một interface có tên `DatabaseInterface` nhưng expose `SupportSQLiteQuery` lên domain vẫn khóa nghiệp vụ vào Android. Một interface `HttpService` chỉ bọc `get(url)` chưa thể hiện quyền tài khoản hay idempotency của lệnh tạo báo cáo.

### 1.3. Dependency Inversion Principle (DIP)

Quy tắc:

- **Nghiệp vụ cấp cao** (tạo biên bản, lưu nháp, đồng bộ) không import SDK cụ thể.
- **Port** được định nghĩa bằng ngôn ngữ nghiệp vụ mà use case cần.
- **Adapter cấp thấp** (Room, `URLSession`, picker, location) triển khai port, được gắn ở composition root.
- Thay platform adapter không được âm thầm thay postcondition của use case.

~~~mermaid
flowchart TD
    UI["Android Compose / UIKit / SwiftUI / Flutter UI"] --> UC["Use case: SaveDraft, AttachPhoto, SyncReport"]
    UC --> SP["DraftStore port"]
    UC --> NP["ReportSync port"]
    UC --> DP["PhotoPicker / Location port"]
    SP -.implements.-> SA["Room / SQLite / Core Data adapter"]
    NP -.implements.-> NA["Retrofit-Ktor / URLSession adapter"]
    DP -.implements.-> DA["Photo Picker / PhotosPicker / Core Location"]
    NA --> API["Authenticated backend + report ACL"]
~~~

Mũi tên `implements` trong sơ đồ là quan hệ triển khai; khi vẽ kiến trúc, hướng phụ thuộc **source code** đi từ adapter đến interface, còn luồng gọi runtime có thể đi từ use case tới adapter.

### 1.4. Phân biệt port, adapter, repository, gateway, service

Tên gọi không quan trọng bằng trách nhiệm:

| Thuật ngữ | Trách nhiệm điển hình | Ví dụ |
| --- | --- | --- |
| Port | Hợp đồng nghiệp vụ hoặc capability | `DraftStore`, `ReportSyncPort`. |
| Adapter | Kết nối hợp đồng với SDK/transport | `RoomDraftStore`, `UrlSessionReportSync`. |
| Repository | Cung cấp collection/domain aggregate, có thể phối hợp local/remote | `ReportRepository`. |
| Gateway | Bề mặt vào một hệ thống khác | `ReportApiGateway`, `PhotoPickerGateway`. |
| Use case | Ra quyết định business, phối hợp các port | `SaveDraftAndEnqueueSync`. |
| Composition root | Chọn implementation, vòng đời, cấu hình và injection | Android Application, iOS App bootstrapping. |

Không tạo một `CommonPlatformManager` có hàng chục method không liên quan rồi buộc mọi unit test fake toàn bộ camera, database, network và notifications.

### 1.5. Ba lớp dữ liệu không được trộn

1. **Domain data:** `ReportId`, `Draft`, `Revision`, trạng thái sync và lỗi nghiệp vụ, không chứa `Uri`/`CLLocation`/`HTTPURLResponse`.
2. **Boundary DTO:** payload JSON, database row, upload intent và platform handle; conversion ở adapter.
3. **Infrastructure resource:** database connection, OS permission callback, HTTP response stream, Keychain item; owner/lifetime nằm ở adapter.

Nếu đưa `android.net.Uri` vào shared KMP domain, iOS không thể dùng chung. Nếu đưa JSON body thô vào ViewModel, một field backend đổi tên có thể buộc sửa cả UI.

### 1.6. Không phải mọi logic đều nên chia sẻ

Business validation, conflict resolution, idempotency, error policy và mapping DTO thường hữu ích khi chia sẻ. Permission prompts, photo picker UI, biometric/device auth, window lifecycle và background OS scheduling có semantics riêng, nên **giữ native adapter**. Nếu chia sẻ UI trong Flutter/Compose Multiplatform, vẫn cần chỗ xử lý tài nguyên hệ thống và quyền.

### 1.7. Học xong cần trả lời được

- Interface cho `saveDraft` phải cam kết những gì khi hết dung lượng?
- `ReportSyncPort` có nên expose raw `OkHttp Response` hay một receipt đã xác minh?
- `PhotoPickerPort` phải phân biệt `cancel`, `denied` và lỗi đọc URI thế nào?
- Khi OS kill app giữa server commit và ACK, port nào chịu trách nhiệm retry đúng một logical operation?
- Swift/Android/KMP sẽ triển khai cùng ý nghĩa nghiệp vụ ra sao mà không giả API OS giống hệt nhau?
- Test nào chạy bằng fake và test nào buộc phải dùng database/HTTP server/thiết bị thật?

## 2. Xác định ranh giới interface trước khi chọn SDK

### 2.1. Bắt đầu từ user journey

Đường đi của một thao tác lưu báo cáo:

~~~text
User taps "Lưu nháp" on R-101
  -> Validate fields and current session/account ownership
  -> Save draft revision in local durable transaction
  -> Create one durable sync intent OP-17 in same transaction
  -> UI displays "Đã lưu trên thiết bị"
  -> Scheduler may run when OS/network allows
  -> Network adapter authenticates and submits OP-17
  -> Backend validates user/report ACL and idempotency
  -> Server returns verified receipt
  -> Local transaction marks OP-17 ACKED
~~~

Chia thành **business command**, **local commit**, **deferred scheduling**, **remote effect** và **receipt reconciliation**. Không gộp mọi bước thành một `saveEverything(): Boolean` để UI không biết bản nháp đã lưu local nhưng chưa online.

### 2.2. Bảng ownership

| Resource/decision | Owner đúng | Không nên thuộc |
| --- | --- | --- |
| Draft revision và validation | Domain/use case + local store contract | Photo picker SDK. |
| Local transaction/foreign keys | Storage adapter | UI timer. |
| HTTP request, serializer, TLS | Network adapter | Compose screen. |
| Token refresh, session generation | Auth/session owner | Raw JSON mapper. |
| Permission request/callback | Device adapter với lifecycle host | Shared domain singleton. |
| Outbox idempotency key | Use case/local store; server honors | OS task ID hoặc UI view ID. |
| User/report authorization | Backend | Public client key hoặc client-side owner string. |
| OS scheduling | Platform job adapter | Common `delay(1000)` loop. |

### 2.3. Đặt interface gần phía sử dụng

Nếu use case chỉ cần `getDraft` và `saveAndQueue`, đừng bắt buộc triển khai toàn bộ database CRUD/SQL transaction primitives. Interface phải ổn định theo **ngữ nghĩa app**; adapter chịu trách nhiệm tạo DB schema, migrations và SDK exception translation. Port nên sống trong domain/application module độc lập.

### 2.4. Một bảng quyết định shared vs platform

| Năng lực | Khả năng chia sẻ | Vì sao |
| --- | --- | --- |
| Validate title/coordinates/revision | Cao | Pure logic, deterministic. |
| State machine `LOCAL_SAVED → PENDING_SYNC → ACKED` | Cao | Business invariant giống Android/iOS. |
| JSON schema/HTTP error taxonomy | Cao, cần version contract | Backend chung, transport có thể khác. |
| DB schema/migrations | Tùy stack | SQLDelight/KMP chia được, Room/Core Data native thì adapter riêng. |
| Token/key secure storage | Interface chung, impl native | Android Keystore và iOS Keychain khác lifecycle. |
| Camera/Photo picker | Business outcome chung, UI native | Permission/UI/result payload khác. |
| Location fix | Domain `GeoFix` chung, adapter native | Location services, accuracy/permissions khác. |
| Background task | Intent và retry policy chung, scheduler native | OS có quyền trì hoãn/kill. |

### 2.5. Dependency graph phải rõ test seam

~~~mermaid
flowchart LR
    D["Domain types and invariants"] --> P["Ports"]
    U["Use cases"] --> P
    A["Android adapters"] --> P
    I["iOS adapters"] --> P
    F["Fake adapters in tests"] --> P
    A --> ASDK["Android SDK / libraries"]
    I --> ISDK["Apple SDK / libraries"]
    U --> D
~~~

Không tạo vòng import giữa module domain và module platform. Với code native hoàn toàn tách Android+iOS, **hai bộ interface tương đương theo contract** có thể được viết bằng Kotlin và Swift; không nhất thiết phải có một KMP module.

### 2.6. Chọn mức hạt interface

`LocationFixPort` cho one-shot location khác `LocationTrackingPort` cho stream nhiều giờ; `PhotoPickerPort` khác `CameraCapturePort`; `ReportSyncPort` khác `TokenIssuer`. Tách vì **quyền, lifetime, policy và testing** khác nhau, không tách mỗi SDK class một interface vô nghĩa.

### 2.7. Đặt tên theo business outcome

**Ưu tiên:** `saveDraftAndQueue`, `submitReport`, `pickEvidencePhoto`, `getCurrentFix`.  
**Thận trọng:** `executeRawSql`, `sendHttpRequest(url)`, `openCamera2()` trong use case — những tên này lộ chi tiết infrastructure và khiến mọi caller phải biết policy.

### 2.8. Có cần wrapper cho chính ngôn ngữ chuẩn không?

Không cần tạo interface cho `String`, `List` hoặc pure function chỉ để đạt 100% abstraction. Tạo seam khi nó **đổi theo OS, có side effect, khó giả lập, là ngoại vi hoặc cần kiểm soát bảo mật**. Quá nhiều abstraction tăng lỗi wiring, allocation và cognitive load.

## 3. Thiết kế contract: đầu vào, kết quả, lỗi, thời gian và quyền

### 3.1. Đừng bắt đầu bằng `suspend fun save(): Boolean`

`Boolean` không nói save local hay remote, có durable commit chưa, revision conflict hay disk full, caller có cần retry không. Định nghĩa:

- **Preconditions:** account scope, revision, data validation, permission và lifecycle.
- **Postconditions:** dữ liệu đã bền ở đâu, nhận server receipt chưa, outcome cụ thể.
- **Error classes:** những lỗi caller cần quyết định khác nhau.
- **Concurrency:** có được gọi hai lần/cùng ID? trạng thái sau cancellation?
- **Ownership:** ai release stream/file/permission, scope theo session hay app?
- **Observability:** log ID/trạng thái nào, dữ liệu nào không được log?

### 3.2. Kiểu định danh có ý nghĩa

~~~kotlin
@JvmInline
value class ReportId(val value: String)

@JvmInline
value class OperationId(val value: String)

data class AccountScope(
    val accountId: String,
    val workspaceId: String
)

data class Draft(
    val id: String,
    val reportId: ReportId,
    val title: String,
    val revision: Long
)
~~~

Đây là ví dụ Kotlin/JVM, **chưa build**, dùng `@JvmInline` khi target hỗ trợ; shared KMP có constraints riêng theo compiler/version. Trong production, validate ID tại boundary (nonblank/format) và phân biệt **scope local** với identity verified server: một `accountId` trong client DB không phải bằng chứng được server phân quyền.

### 3.3. Typed result với trạng thái đủ thông tin

~~~kotlin
sealed interface SaveOutcome {
    data class SavedLocally(
        val draftId: String,
        val newRevision: Long,
        val queuedOperationId: OperationId
    ) : SaveOutcome

    data class RevisionConflict(
        val expected: Long,
        val current: Long
    ) : SaveOutcome

    data object NoSpace : SaveOutcome
    data object Locked : SaveOutcome
}
~~~

`NoSpace` và `Locked` không được đánh đồng với authentication failure phía backend. Với Kotlin version cũ chưa hỗ trợ `data object`, dùng `object`; lựa chọn syntax phụ thuộc toolchain. Type này phân biệt **local business outcome** và exception do bug/system faults.

### 3.4. Domain error taxonomy

| Loại | Ví dụ | Chính sách điển hình |
| --- | --- | --- |
| `Validation` | Title rỗng, file không phù hợp | UI gợi ý sửa, không retry tự động. |
| `LocalStorageFull` | Ghi DB/file thất bại do dung lượng | Báo save chưa thành công, tránh false ACK. |
| `LocalConflict` | `expectedRevision` cũ | Hiển thị conflict/reload, không silent overwrite. |
| `Offline` | Mạng hiện không dùng được | Lưu outbox bền, thử lại khi điều kiện phù hợp. |
| `Timeout` | Request không nhận response | Có thể server đã commit, **reconcile bằng operationId**. |
| `Unauthenticated` | User token hết hạn/invalid | Refresh có kiểm soát hoặc yêu cầu login lại. |
| `Forbidden` | B không được sửa R-101 | Không retry mãi; backend là nguồn quyền. |
| `ServerConflict` | ETag/revision conflict | Merge hoặc cho user lựa chọn. |
| `RateLimited` | HTTP 429 | Honor Retry-After/backoff, tránh spam. |
| `PermissionDenied` | Photo/location grant không có | Giải thích, manual fallback/Settings. |
| `DeviceUnavailable` | Camera busy, location service off | Cho retry phù hợp hoặc fallback. |
| `Cancelled` | User huỷ picker/tác vụ | Không tự báo “lỗi hệ thống”. |

**Lỗi thật của SDK/OS** có thể giữ `cause` cho debug nội bộ nhưng không expose raw exception, SQL query, HTTP headers hoặc token lên UI/log analytics.

### 3.5. Cancellation khác failure

Trong Kotlin coroutines, `CancellationException` phải được **ném tiếp** nếu catch rộng, không biến thành `NetworkError` để worker retry khi user đã huỷ scope. Trong Swift `Task.cancel()` là cooperative; `CancellationError` cần xử lý như cancel của operation hiện tại. Nhưng cancellation sau khi request đến server **không hủy chắc chắn side effect server** — vẫn phải reconcile.

### 3.6. Timeout không chứng minh remote không đổi

~~~text
POST /reports/R-101/submit with operationId OP-17
Server commits operation and generates receipt REC-17
Response is lost due to network timeout
Client receives Timeout (unknown server outcome)
Client queries receipt or retries SAME OP-17
Server returns the same logical effect, never a second report
~~~

Một interface `submit(): Boolean` không thể biểu diễn **unknown outcome** và dễ tạo double submit. Contract cần idempotency + server ledger, không chỉ timeout parameter.

### 3.7. Transaction semantics phải có trong tên hoặc tài liệu

`saveDraftAndQueue` cam kết **draft và outbox cùng commit hoặc cùng rollback** trong một local database transaction. Nếu DB và attachment file khác filesystem, atomicity giữa file và DB không tự có; sử dụng staged file + atomic move/transaction record + recovery cleanup theo hệ thống file. Không khẳng định cross-system distributed transaction nếu không triển khai thật.

### 3.8. Thời gian, đơn vị và nguồn tin cậy

Location fix dùng `timestamp`/accuracy có đơn vị xác định; timeout/backoff dùng milliseconds/seconds rõ, monotonic clock cho elapsed nếu phù hợp. Server receipt timestamp không tự đồng bộ với wall clock client. Test bằng injected clock/virtual scheduler; tránh test flaky dựa `Thread.sleep` hoặc `Task.sleep` không kiểm soát.

### 3.9. Versioning của interface

Thay `saveDraft(draft)` thành `saveDraft(draft, expectedRevision)` là breaking change với adapter/caller. Khi cần, thêm API version/adapter default có kiểm, migrate các call sites, và chạy contract tests trên cả Android/iOS. Tránh thêm hàng chục tham số nullable `options` để giả backward-compatible trong khi semantics đã đổi.

## 4. Storage port: dữ liệu bền, giao dịch và phân vùng theo tài khoản

### 4.1. “Storage” không chỉ là một hàm get/set

Với ứng dụng mobile có offline-first workflow, storage thường gồm **database**, **attachment files**, **cache**, **credentials** và **outbox**. Các loại dữ liệu này có policy khác nhau:

| Loại | Tính bền và nguồn sự thật | Xóa khi nào? | Vấn đề nếu nhầm |
| --- | --- | --- | --- |
| Draft và revision | Durable, dữ liệu người dùng chưa sync | Theo user deletion/retention. | Mất biên bản khi OS kill app. |
| Outbox operation | Durable tới khi server receipt/reconcile | Sau ACK và retention phù hợp. | Gửi trùng hoặc mất công việc. |
| Cached thumbnails | Evictable, có thể tải/tái tạo | Theo memory/storage budget. | Xóa nhầm file gốc pending. |
| Session credential | Bảo vệ bằng OS secure storage | Logout/revoke/rotation policy. | Token A dùng sau B login. |
| Temporary picker handle | Có OS-grant lifetime | Khi sử dụng xong hoặc copy an toàn. | URI không đọc được sau background. |
| Configuration public | Có thể đóng gói trong client | Khi đổi version/config. | Coi client ID là secret. |

Một `KeyValueStore<String,String>` chung cho tất cả khiến caller dễ lưu bearer token như user preference hoặc xóa nhầm outbox khi dọn cache.

### 4.2. Hợp đồng local draft tối thiểu

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface DraftStore {
    suspend fun getDraft(
        scope: AccountScope,
        draftId: String
    ): Draft?

    fun observeDraft(
        scope: AccountScope,
        draftId: String
    ): Flow<Draft?>

    suspend fun saveAndQueue(
        scope: AccountScope,
        draft: Draft,
        expectedRevision: Long,
        operationId: OperationId
    ): SaveOutcome
}
~~~

`Draft`/`AccountScope`/`SaveOutcome` được định nghĩa trong application/domain module; adapter có thể dùng Room, SQLDelight, Core Data hoặc SQLite. `observeDraft` cần **đảm bảo chỉ phát record trong scope** và ngừng phát khi collector bị cancel; không giữ global hot stream chứa dữ liệu account A qua session B.

### 4.3. Save outcome chỉ hợp lệ sau commit

Một `SavedLocally` response phải xuất hiện sau khi transaction lưu draft và một outbox intent đã commit. Không trả success ngay sau khi update UI state hoặc enqueue coroutine chưa chạy. Tại UI:

~~~text
User types a new title
  -> optimistic field text updates
  -> user presses Save
  -> validation succeeds
  -> local transaction commits draft + OP-17
  -> UI may show "Đã lưu trên thiết bị"
  -> remote sync remains PENDING
~~~

Nếu local I/O fails, UI cần báo “Chưa lưu được trên thiết bị”, không tiếp tục upload từ dữ liệu chưa bền rồi báo thành công giả.

### 4.4. Optimistic concurrency và revision

Cho `D-17.revision=5`. Hai màn hình A1 và A2 cùng sửa:

~~~text
A1 reads revision 5, prepares "Trạm bơm khu A".
A2 reads revision 5, prepares "Trạm bơm khu B".
A1 saveAndQueue(expectedRevision=5) -> revision 6.
A2 saveAndQueue(expectedRevision=5) -> RevisionConflict(5, 6).
~~~

Adapter phải thực hiện **conditional update hoặc transaction có kiểm revision**, không chỉ `SELECT` rồi `UPDATE` ở hai bước không khóa. Conflict là business outcome; việc nào merge, retry hoặc hỏi người dùng thuộc use case, không phải UI phải hiểu SQL.

### 4.5. Transaction chung cho draft và outbox

Pseudocode storage adapter:

~~~text
BEGIN LOCAL TRANSACTION
  read draft with accountId, workspaceId, draftId
  assert expectedRevision == actualRevision
  update draft revision + 1
  insert outbox(operationId, accountId, reportId, state=PENDING)
    ON CONFLICT operationId: honor same-payload idempotency policy
COMMIT
return SavedLocally(newRevision, operationId)
~~~

Nếu insert outbox thất bại, không commit draft một mình khi contract là `saveAndQueue`; nếu product cho phép lưu nháp chưa cần queue, thiết kế **một command khác** với postcondition rõ.

### 4.6. Android Room adapter

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.withTransaction

@Dao
interface DraftDao {
    @Query("""
        SELECT * FROM drafts
        WHERE accountId = :accountId
          AND workspaceId = :workspaceId
          AND id = :draftId
        LIMIT 1
    """)
    suspend fun find(
        accountId: String,
        workspaceId: String,
        draftId: String
    ): DraftEntity?

    @Query("""
        UPDATE drafts SET title = :title, revision = revision + 1
        WHERE id = :draftId AND accountId = :accountId
          AND workspaceId = :workspaceId AND revision = :expectedRevision
    """)
    suspend fun updateIfRevision(
        draftId: String,
        accountId: String,
        workspaceId: String,
        title: String,
        expectedRevision: Long
    ): Int
}

// In an Android adapter, use database.withTransaction { ... }
// to updateIfRevision, insert an outbox row and commit together.
~~~

**Mẫu không tự compile**: `DraftEntity`, `OutboxDao`, Room database/migrations và conversion cần định nghĩa. `updateIfRevision()` trả số row update; **0** phải map thành conflict/not-found theo policy. `withTransaction` không tự bảo đảm atomicity với file/camera provider hay HTTP server.

### 4.7. iOS storage adapter với actor và transaction owner

Một adapter Swift dùng Core Data/SQLite/SwiftData phải bảo toàn isolation theo executor/context. Tránh cho domain giữ `NSManagedObject` rồi truy cập từ actor khác; chuyển thành immutable `Draft` DTO. Nếu dùng Core Data, thao tác save theo managed object context, xử lý merge conflict/rollback và ownership theo framework. Nếu dùng SQLite, giữ transaction boundaries cùng connection/queue đúng cách.

~~~swift
import Foundation

struct DraftRecord: Sendable, Equatable {
    let id: String
    let reportId: String
    let title: String
    let revision: Int64
}

protocol DraftStorePort: Sendable {
    func load(
        accountId: String,
        draftId: String
    ) async throws -> DraftRecord?

    func saveAndQueue(
        accountId: String,
        draft: DraftRecord,
        expectedRevision: Int64,
        operationId: String
    ) async throws -> Int64
}
~~~

Mẫu trên dùng `async throws` nên adapter phải map typed errors như `revisionConflict`, `storageFull` (không trả revision nếu chưa durable commit). `Sendable` yêu cầu implementation concurrency-safe; actor là lựa chọn tự nhiên cho owner của mutable persistence resources, nhưng database transactions vẫn cần tuân theo semantics của driver.

### 4.8. File attachment và transaction không đồng nhất

Ảnh từ picker có thể có **URI/URL grant ngắn hạn**; trước khi outbox dùng file sau OS kill, adapter cần copy tới vị trí do app sở hữu và kiểm content/dung lượng/định danh. Vì file move + DB transaction thường không atomic chung:

~~~text
1. Reserve attachmentId and temporary path.
2. Stream/copy into app-owned staging file, validate count/digest.
3. Atomically move/rename staged file if supported.
4. Transaction: persist attachment metadata + pending outbox.
5. On failure: cleanup orphan file; on restart: reconcile orphans.
~~~

Đừng lưu raw system picker URI vào durable outbox mà không biết lifetime/persistable grant. Đừng giữ bản ảnh gốc không giới hạn nếu retention/privacy policy yêu cầu xóa sau ACK.

### 4.9. Caching là interface khác với durable storage

`ThumbnailCache.evict()` có thể xóa mọi thumbnail của scope, nhưng `DraftStore.deleteAll()` là thao tác phá dữ liệu. Không đặt hai tác vụ dưới một `clearCache()` mơ hồ. Cache keys phải gồm owner/tenant và content revision; cache invalidation khi logout/revoke không thể làm lộ dữ liệu A dưới B.

### 4.10. Credential store phải tách khỏi domain database

~~~text
SessionCredentialStore port:
  readCurrentRefreshCredential(account)
  rotateCredentialAtomically(oldVersion, newVersion)
  clearCredential(account)

Android adapter: Keystore-backed encryption or supported secure store.
iOS adapter: Keychain with proper accessibility and account keys.
~~~

**Không** đưa global service-account key vào app rồi giấu ở Keychain/Keystore. User-scoped refresh token có khác biệt về quyền/lifetime và cần server-side revoke/rotation. Backup/reinstall/key invalidation phải được xử lý bằng reauth, không một plaintext fallback.

### 4.11. Database migration là một phần contract

Khi thêm `workspaceId` vào local key, phải migrate dữ liệu cũ, đảm bảo queries không quên tenant predicate và test `old schema → new schema` với draft/outbox hiện hữu. Đổi SQL library không được thay business guarantees về revision, uniqueness và atomicity.

### 4.12. Storage contract tests quan trọng nhất

Với cả Android/iOS adapters:

- Save returns only after durable commit; relaunch reads same revision.
- Concurrent updates from same expected revision tạo **một winner**, một conflict.
- Transaction không để draft lưu mà outbox thiếu khi insert fail.
- Đọc account B không thấy D-17 của A dù biết ID.
- Observe stream bị dispose/cancel không leak account A.
- Low disk, corrupted record và schema migration có lỗi rõ/recovery policy.
- File copy fail không tạo attachment “ready” thiếu bytes.

## 5. Network port: giao thức nghiệp vụ thay vì HTTP client trần

### 5.1. Hai tầng network interface

Một hệ thống có thể cần:

1. **Transport adapter nội bộ**: tạo `GET/POST`, encode/decode JSON, TLS, redirect, timeouts, request IDs.
2. **Business gateway/port**: `fetchReport`, `submitOperation`, `getUploadIntent`, trả type có ý nghĩa cho use case.

Domain thường phụ thuộc **(2)**. Không expose `ResponseBody`/URLSessionTask/Retrofit `Call` tới use case khi logic chỉ cần report DTO và receipt.

### 5.2. Network contract dạng typed results

~~~kotlin
sealed interface SyncResult {
    data class Accepted(
        val operationId: OperationId,
        val serverReceiptId: String,
        val serverRevision: Long
    ) : SyncResult

    data class Conflict(
        val serverRevision: Long
    ) : SyncResult

    data object Unauthenticated : SyncResult
    data object Forbidden : SyncResult
    data object RetryLater : SyncResult
    data object OutcomeUnknown : SyncResult
}

interface ReportSyncPort {
    suspend fun submitPending(
        scope: AccountScope,
        operation: PendingReportOperation
    ): SyncResult
}
~~~

`PendingReportOperation` là domain type lưu `operationId`, `reportId`, payload và expected revision, chưa được định nghĩa đầy đủ trong đoạn này. `OutcomeUnknown` khác `RetryLater`: khi timeout sau gửi request, server **có thể đã commit**, nên phải tìm receipt/retry **cùng operationId**. Chỉ server mới quyết định ACL; `scope` tại client giúp partition work, không thay bearer authentication.

### 5.3. HTTP status không hoàn toàn là business outcome

| Tín hiệu | Network adapter map | Use case ứng xử |
| --- | --- | --- |
| 2xx với receipt hợp lệ | `Accepted` | Đối chiếu operationId, commit local ACK. |
| 2xx nhưng receipt thiếu/malformed | Protocol violation | **Không** đánh ACKED. |
| 401 | `Unauthenticated` | Refresh hợp lệ/single-flight hoặc reauth. |
| 403 | `Forbidden` | Dừng retry quyền, báo user/admin policy. |
| 404 | Not found/hidden by ACL theo API contract | Phân biệt report deleted/unauthorized phù hợp. |
| 409/412 | `Conflict` | Reconcile revision, không overwrite bừa. |
| 429 | `RetryLater` kèm delay nếu hợp lệ | Honor `Retry-After`/rate-limit. |
| 5xx trước khi biết kết quả | Retryable/unknown theo method và side effects | Idempotency + receipt lookup. |
| Timeout/drop after send | `OutcomeUnknown` | Không tạo operation mới. |
| TLS/cert failure | Security/transport failure | Không disable TLS validation. |
| Cancelled by caller | Cancellation | Dừng local work hợp tác, reconcile remote nếu cần. |

Một API có thể dùng status schema khác; mapping phải theo **contract thực** và được test với mock server, không mặc định mọi 2xx đồng nghĩa đã ghi DB.

### 5.4. Backend authentication thuộc adapter/session owner

Một `ReportSyncPort` không nhất thiết nhận raw access token từ UI. Network adapter lấy token của session đã xác thực từ `SessionCredentialProvider`, gắn header **chỉ cho approved API origin**, kiểm session generation trước gửi/áp response. Refresh policy tập trung, không mỗi screen tự dùng token cached.

~~~text
Use case with owner scope A
  -> ReportSyncPort
  -> SessionTokenProvider(valid token for A, generation G7)
  -> HTTP client restricted to FieldNotes backend host
  -> server validates issuer/audience/expiry and per-report ACL
  -> response mapped to business result
  -> caller checks current generation/owner before applying state
~~~

Không đưa user bearer token vào upload signed URL của object store nếu hostname khác; storage capability có method/header/signature riêng.

### 5.5. Kotlin network adapter minh họa với Ktor

~~~kotlin
import io.ktor.client.HttpClient
import io.ktor.client.request.post
import io.ktor.client.request.header
import io.ktor.client.request.setBody
import io.ktor.http.HttpHeaders
import io.ktor.http.ContentType
import io.ktor.http.contentType
import kotlinx.coroutines.CancellationException

class KtorReportSyncAdapter(
    private val client: HttpClient,
    private val apiOrigin: String,
    private val tokens: SessionTokenProvider
) : ReportSyncPort {
    override suspend fun submitPending(
        scope: AccountScope,
        operation: PendingReportOperation
    ): SyncResult {
        val token = tokens.validAccessTokenFor(scope)
        val path = "/reports/" + encodePathSegment(operation.reportId) + "/operations"
        return try {
            val response = client.post(apiOrigin + path) {
                contentType(ContentType.Application.Json)
                header(HttpHeaders.Authorization, "Bearer " + token)
                header("Idempotency-Key", operation.operationId.value)
                setBody(operation.toTransportDto())
            }
            mapHttpResponseAndReceipt(response, operation)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            classifyNetworkException(error)
        }
    }
}
~~~

**Skeleton chưa build/test:** `SessionTokenProvider`, `PendingReportOperation`, `encodePathSegment`, serializers, `mapHttpResponseAndReceipt` và `classifyNetworkException` là placeholders. Trong production, **encode path segments an toàn**, enforce HTTPS/host allowlist, configure JSON/content negotiation/response validation, phân biệt timeout before/after send và xử lý token redaction. Không log `Authorization` hoặc idempotency key nếu nó chứa PII.

### 5.6. Không dùng `catch Exception` để nuốt cancellation

Kotlin `CancellationException` là biểu hiện structured cancellation; adapter phải rethrow trước mapping exception. Nếu `catch (e: Throwable)` bao gồm fatal errors, nguy cơ cao hơn; tránh “bắt mọi thứ thành Offline”. Swift URLSession `CancellationError` hoặc `URLError.cancelled` cần phân biệt do user cancel/session disposal với lỗi kết nối thực sự.

### 5.7. Network resilience không thuộc UI spinner

Retries nên có **bounded exponential backoff + jitter**, theo operation policy và OS scheduler. `GET` idempotent thường an toàn để retry với giới hạn; `POST` thay đổi dữ liệu cần **idempotency key được backend hỗ trợ**. Không retry vĩnh viễn lỗi 403 hoặc validation, không tắt Retry-After của 429. Timeout không tự phát sinh một `operationId` mới.

### 5.8. Protocol version và schema compatibility

Thay JSON `draftTitle` thành `title` cần xử lý ở network DTO mapping; domain model ổn định khi business semantics không đổi. Nếu backend đổi meaning `status=OK` thành “request accepted but asynchronous”, cần đổi contract/adapter để UI không đánh ACKED trước server receipt. Test backward-compatible payloads và unknown fields theo version.

### 5.9. Cache GET phải gắn tài khoản

HTTP cache 304/ETag chỉ hợp lệ nếu cached response thuộc **đúng actor, tenant, endpoint và authorization context**. Không dùng cache của A khi B đăng nhập, kể cả server trả 304 hoặc cùng URL path. Tách cache storage theo account/session hoặc disable cross-account shared caching cho responses nhạy cảm.

### 5.10. Streaming/upload không ép đọc toàn bộ bytes vào RAM

Nếu ảnh 25 MB, một `ByteArray` duy nhất cho mọi platform có thể tốn memory và dễ OOM. Port nên nhận **opaque durable file handle/local attachment ID** và streaming semantics; adapter xử lý ContentResolver stream, file URL, background URLSession hoặc resumable protocol. Hợp đồng cần thể hiện progress là **byte transfer progress**, không phải server business completion.

### 5.11. Phân tách upload intent và finalize

~~~text
Request upload intent with authorized R-101/OP-17.
Backend returns scoped temporary URL for exactly one object.
Adapter uploads to storage with method/headers required.
Client calls backend finalize using uploadId and OP-17.
Backend validates object/ACL and returns durable receipt.
Only then local outbox transitions to ACKED.
~~~

Signed URL là bearer capability trong TTL: không ghi đầy đủ vào logs, crash telemetry hoặc offline outbox lâu dài; nếu hết hạn thì **request new capability after reauth**, không lấy cloud admin key từ mobile assets.

### 5.12. Contract tests phải mô phỏng network không hoàn hảo

Test 200 valid receipt, 200 body malformed, 401 refresh succeeds/fails, 403, 409, 429 Retry-After, 503, timeout before send, lost response **after server commit**, partial upload và TLS failure. Fake network trả một `Accepted` cố định rất hữu ích cho use-case unit test nhưng **không chứng minh HTTP adapter map statuses đúng**.

## 6. Device APIs: interface theo use case, không giả permission giống nhau

### 6.1. Ba loại device interaction

- **One-shot user action:** chọn ảnh, chụp ảnh, lấy vị trí một lần. Cần UI host/permission flow và cancellation rõ.
- **Continuous subscription:** location stream, accelerometer/step listener. Cần resource ownership, unregister khi lifecycle kết thúc và policy background riêng.
- **System-scheduled work:** push, notifications và background tasks. OS có quyền trì hoãn/giết process; adapter không hứa callback đúng giây.

Một interface `DeviceManager.getAllSensors()` thường quá rộng và không cho caller biết permission/lifecycle của từng capability.

### 6.2. Photo picker port: hủy là kết quả hợp lệ

~~~kotlin
sealed interface PhotoPickOutcome {
    data class Picked(
        val attachment: LocalAttachmentRef
    ) : PhotoPickOutcome

    data object UserCancelled : PhotoPickOutcome
    data object TemporarilyUnavailable : PhotoPickOutcome
    data object AccessDenied : PhotoPickOutcome
}

data class LocalAttachmentRef(
    val opaqueId: String,
    val mediaType: String,
    val sizeBytes: Long
)

interface PhotoPickerPort {
    suspend fun pickOneImage(): PhotoPickOutcome
}
~~~

`Picked` chỉ nên được trả về sau khi adapter xác minh quyền đọc cần thiết, và nếu contract hứa dùng trong background thì **đã copy vào app-owned durable storage**. Đừng trả raw Android `Uri` hoặc Swift `PhotosPickerItem` vào common domain, vì lifetime/permission không đồng nhất.

### 6.3. Phân biệt picker với camera

Đối với chọn ảnh **không cần broad gallery access** khi system picker đủ. Camera capture nội bộ lại có permission/resource lifecycle khác. Tách `PhotoPickerPort` và `CameraCapturePort`: một bên có `UserCancelled`, bên kia còn camera busy, interrupted, capture failure, orientation. UI quyết định fallback sau khi nhận typed outcome, không thể tự đoán từ một `null`.

### 6.4. Location port có accuracy và timestamp

~~~kotlin
data class GeoFix(
    val latitudeDegrees: Double,
    val longitudeDegrees: Double,
    val accuracyMeters: Double,
    val timestampEpochMillis: Long
)

sealed interface LocationOutcome {
    data class Available(val fix: GeoFix) : LocationOutcome
    data object PermissionDenied : LocationOutcome
    data object ServicesOff : LocationOutcome
    data object TimedOut : LocationOutcome
    data object NoFix : LocationOutcome
}

interface CurrentLocationPort {
    suspend fun oneShotFix(
        requirePrecise: Boolean,
        maxAgeMillis: Long
    ): LocationOutcome
}
~~~

Minh họa chưa chạy; `requirePrecise` phải được **business policy** định nghĩa, không tự ép user bật precise nếu approximate/manual location vẫn phục vụ chức năng. `GeoFix` cần validate lat trong [-90,90], lon trong [-180,180], accuracy hữu hạn/không âm, freshness với clock source và consent. `0,0` là tọa độ thực có thể xảy ra, **không dùng làm sentinel cho lỗi**.

### 6.5. Thao tác hỏi quyền ở thời điểm có ý nghĩa

App cần giải thích mục đích rồi request permission **sau hành động người dùng**, khi Android Activity/iOS presentation context còn hợp lệ. API request thường gắn màn hình/lifecycle; không cho background worker bất chợt bật permission dialog sau khi account đã đổi. Dùng adapter/hook phù hợp để chuyển trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Rationale: User chooses device action
    Rationale --> Requesting: Permission actually needed
    Rationale --> Available: No OS permission needed for system picker
    Requesting --> Available: Granted and usable resource
    Requesting --> Denied: User denies
    Requesting --> Restricted: OS policy / settings restriction
    Available --> Unavailable: Resource off or timeout
    Denied --> Idle: Manual fallback / later user action
~~~

Permission `granted` không bảo đảm dịch vụ camera/location hoạt động; có thể hardware unavailable, GPS chưa có fix hoặc media grant đã hết lifetime. Adapter nên kiểm điều kiện **resource use** thực tế.

### 6.6. Stream subscription phải có đường dừng rõ

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface MotionSamplesPort {
    fun observeSamples(
        requestedRateHz: Int
    ): Flow<MotionSample>
}
~~~

Nếu adapter dùng callback SDK, phải **register khi collect và unregister trong `awaitClose`/finally**; khi app background cần policy riêng. `requestedRateHz` là mong muốn, không chứng minh sample thực ra đúng tần số hay OS được phép chạy nền. Dòng sensor cần timestamps/clock semantics và source IDs nếu nghiệp vụ xử lý dữ liệu nhiều thiết bị.

### 6.7. Notification không phải `sendPushFromMobile()`

Thiết bị có thể xin quyền, đăng ký token và xử lý tap; **server provider key cho FCM/APNs không thuộc client**. Interface tách:

~~~text
NotificationPermissionPort:
  currentAuthorization()
  requestAfterUserAction()

DevicePushRegistrationPort:
  observeDeviceTokenChanges()
  registerWithAuthenticatedBackend(accountScope)

NotificationNavigationPort:
  parseOpaqueTargetId()
  recheckSessionAndBackendAuthorization()
~~~

Provider accepted, device delivered, OS displayed và user tapped là bốn giai đoạn khác nhau; port không được tuyên bố “notification delivered” chỉ từ HTTP 200 server.

### 6.8. Cấu trúc callback→suspend/async cần bảo toàn hủy

Android Activity Result callbacks và iOS delegates có thể đến khi user đổi màn hình, app bị background hoặc action đã bị hủy. Adapter cần request token/operation generation để bỏ **late callbacks**, release continuation đúng một lần và không cập nhật UI của session cũ. Một SDK callback đôi khi không hỗ trợ cancel request thực; vẫn phải tránh ghi kết quả không còn được ủy quyền.

### 6.9. Mỗi nền tảng phải có fallback

| Capability | Android | iOS | Fallback theo nghiệp vụ |
| --- | --- | --- | --- |
| Chọn ảnh | Photo Picker/SAF/ContentResolver | PhotosPicker/PHPicker/file importer | Chụp mới hoặc bỏ qua ảnh. |
| Vị trí hiện tại | Fused/provider LocationManager | Core Location | Nhập địa chỉ/chọn pin thủ công. |
| Credentials | Keystore-backed secure storage | Keychain/Secure Enclave theo policy | Reauth nếu key unavailable. |
| Background sync | WorkManager/OS jobs | BGTasks/background URLSession khi phù hợp | Durable outbox + foreground retry. |
| Push routing | NotificationManager/intent | UNUserNotificationCenter/scene | Mở inbox/report từ app. |

Hợp đồng chung là **user-level outcome**, không phải mọi OS trả đúng cùng quyền, đối tượng hay thời điểm.

### 6.10. Permission tests phải kiểm hậu quả

UI test chọn “Allow” chỉ chứng minh popup đã nhận sự kiện. Contract test/e2e còn phải bảo đảm: ảnh dùng được sau process death, location có accuracy hợp lệ, user cancel không tạo attachment rỗng, device callback A không áp vào session B, và OS Settings revoke không gây vòng lặp prompt.

## 7. Kotlin Multiplatform: chia sẻ contract, use case và logic thuần

### 7.1. Bản đồ source sets phù hợp

Một KMP module điển hình:

~~~text
shared/
  src/commonMain/kotlin/
    domain/Report.kt
    domain/Validation.kt
    ports/DraftStore.kt
    ports/ReportSyncPort.kt
    ports/PhotoPickerPort.kt
    usecase/SaveDraftUseCase.kt
    usecase/SyncPendingUseCase.kt
  src/commonTest/kotlin/
    SaveDraftUseCaseTest.kt
    SyncPendingUseCaseTest.kt
  src/androidMain/kotlin/
    adapters/RoomDraftStore.kt
    adapters/KtorOrRetrofitReportSync.kt
  src/iosMain/kotlin/
    adapters/IosDraftStore.kt
    adapters/IosReportSync.kt
~~~

Đây là **sơ đồ tổ chức**, không phải kết quả đọc dự án thật. `iosMain` và những target source sets thực tế phụ thuộc Gradle/Kotlin plugin, framework exports và hệ thống DI; adapter iOS cũng có thể được viết trong Swift và truyền qua bridge.

### 7.2. `commonMain` chỉ import API thực sự đa nền tảng

Shared domain có thể dùng Kotlin stdlib, coroutines/serialization khi versions hỗ trợ các targets, và models không gắn Android `Context` hay iOS `UIViewController`. Nếu domain có `java.io.File` hoặc `android.net.Uri`, shared code không thực sự platform-neutral. Thay file path bằng `LocalAttachmentRef(opaqueId,...)`, resolution thuộc adapter.

### 7.3. Mẫu use case SaveDraft

~~~kotlin
class SaveDraftUseCase(
    private val drafts: DraftStore
) {
    suspend fun execute(
        scope: AccountScope,
        edited: Draft,
        expectedRevision: Long,
        operationId: OperationId
    ): SaveOutcome {
        require(edited.id.isNotBlank()) { "draftId is required" }
        require(edited.title.isNotBlank()) { "title is required" }
        require(expectedRevision >= 0)
        return drafts.saveAndQueue(
            scope = scope,
            draft = edited,
            expectedRevision = expectedRevision,
            operationId = operationId
        )
    }
}
~~~

Mẫu khái niệm: adapter phải bảo vệ duplicate `operationId`/revision atomically và map storage errors. `require` lỗi validation programmer/data ở ví dụ; trong sản phẩm có thể trả `ValidationError` typed để UI nhận thông điệp hợp lý, không crash app vì title rỗng do người dùng nhập. Business code **không import Room/Core Data**.

### 7.4. Tách value types khỏi IO

~~~kotlin
data class ReportSummary(
    val id: ReportId,
    val title: String,
    val revision: Long,
    val localState: LocalReportState
)

enum class LocalReportState {
    EDITING,
    LOCAL_SAVED,
    PENDING_SYNC,
    ACKED,
    CONFLICT,
    AUTH_REQUIRED
}
~~~

Adapter storage mapping database columns sang summary; adapter remote mapping JSON sang server receipt. `ReportSummary` không chứa `SQLiteCursor`, JSON DOM, HTTP response hoặc platform-specific location object. Enum thể hiện trạng thái **nghiệp vụ**, không đính vào chi tiết background job.

### 7.5. `expect/actual` hay dependency injection?

| Kỹ thuật | Phù hợp khi | Cân nhắc |
| --- | --- | --- |
| Port interface + constructor injection | Hành vi có thể fake/test, nhiều implementation. | Cần composition root từng target. |
| `expect/actual` declarations | API nhỏ có implementation bắt buộc platform-specific. | Ít linh hoạt với multiple test implementations nếu lạm dụng. |
| KMP library có native backend | Thư viện thực hỗ trợ tất cả targets. | Kiểm semantics/permissions/SDK versions. |
| Swift-written adapter qua bridge | iOS team cần dùng native frameworks và idiomatic Swift. | Swift/Kotlin concurrency/Flow bridging, lifetime và exports. |

Không cần viết `expect class Database` chỉ để domain gọi duy nhất một database; một `DraftStore` interface và inject adapter thường dễ test và đảo implementation hơn.

### 7.6. Composition root cho KMP

~~~kotlin
data class PlatformPorts(
    val drafts: DraftStore,
    val remote: ReportSyncPort,
    val picker: PhotoPickerPort,
    val location: CurrentLocationPort
)

class ReportFeature(ports: PlatformPorts) {
    val saveDraft = SaveDraftUseCase(ports.drafts)
    // Sync and attach use cases receive only the ports they require.
}
~~~

Android bootstrap có thể dựng `PlatformPorts` từ Room/HTTP client/Activity result host; iOS bootstrap từ SQLite/Core Data/URLSession/Photos picker and Core Location. **UI lifecycle-bound ports** như picker có thể cần inject qua một host/screen scope, không giữ trong application singleton sống vĩnh viễn.

### 7.7. KMP Flow và Swift observation không tự tương đương

`Flow<Draft?>` hoạt động trong Kotlin coroutines; SwiftUI thường dùng `@Observable`, `ObservableObject`, `AsyncSequence` hoặc Combine theo deployment targets. Cách expose KMP suspend/Flow sang Swift phụ thuộc toolchain, wrappers và bridging library; không hứa một `Flow` tự động chuyển thành `AsyncStream` đúng cancellation. Cần test:

- Subscribe khi view active và unsubscribe khi deinit/scene off.
- Main actor updates cho SwiftUI.
- Không phát state account A sau khi B thành current.
- Không retain view/controller qua closure vô hạn.
- Error/completion/cancellation được truyền rõ.

### 7.8. Kotlin/Native memory và concurrency

Mô hình memory manager của Kotlin/Native và coroutine interoperability thay đổi theo phiên bản toolchain. Không dựa tài liệu `freeze()` cũ như một quy tắc chung mọi phiên bản; kiểm Kotlin plugin/Swift concurrency hiện hành và giữ mutable state qua owners rõ. `Dispatchers.Main` cần native main dispatcher phù hợp; I/O không chặn UI.

### 7.9. Có thể chia sẻ storage SQL nhưng vẫn cần device test

SQLDelight hoặc multiplatform data layer có thể tái sử dụng migrations/queries. Dù SQL giống nhau, DB file protection, background availability, backup/restore, locking, process death và inter-process semantics khác theo OS. Contract tests chạy trên common fake **và** adapter với database thật/OS target.

### 7.10. Lộ chi tiết platform qua error type là dấu hiệu thiết kế chưa kín

Nếu common `CurrentLocationPort` trả Android `SecurityException` hoặc iOS `CLError` trực tiếp, UI shared phải biết cả hai. Adapter nên map thành `PermissionDenied/ServicesOff/NoFix/TimedOut` và giữ raw error ở diagnostics nội bộ đã scrub. **Không loại bỏ thông tin cần xử lý**: precise/reduced, last fix freshness và user cancellation vẫn là domain-relevant.

### 7.11. Kiểm thử một bộ contract trên mọi target

`commonTest` có thể dùng fake cho logic pure, còn `androidInstrumentedTest` và iOS host tests dùng adapters thật. Khi cùng một contract được triển khai nhiều lần, test assertions phải giống business postconditions, không nhất thiết giống internal SQL câu lệnh hay callback order. Đây là giá trị thực của chia sẻ contract.

## 8. Android adapters: Room, HTTP, Activity Result và background work

### 8.1. Android app không nên chuyển `Context` vào domain

Android `Context` phù hợp khi mở Room DB, đăng ký ActivityResult launcher, truy cập ContentResolver, WorkManager hoặc permission APIs. Nhưng `SaveDraftUseCase` không cần biết Activity đang tồn tại. Inject `DraftStore` vào use case; adapter nhận `Context` trong Android-specific module.

### 8.2. Android data adapter: query theo owner từ tầng SQL

Không chỉ lọc owner trong Compose sau khi DB query trả mọi record: API của `DraftStore.getDraft(scope, draftId)` phải filter `accountId`/`workspaceId` **ở query**, không expose row account khác qua hot cache/Flow. Khi app B login, close/cancel collectors account A, clear visible state và tạo repository view theo B.

### 8.3. Transaction không vượt khỏi `RoomDatabase`

Room `withTransaction` có thể gộp nhiều DAO writes trên cùng database. Mẫu adapter:

~~~kotlin
class RoomDraftStore(
    private val db: FieldNotesDatabase,
    private val dao: DraftDao,
    private val outbox: OutboxDao
) : DraftStore {
    override suspend fun saveAndQueue(
        scope: AccountScope,
        draft: Draft,
        expectedRevision: Long,
        operationId: OperationId
    ): SaveOutcome = db.withTransaction {
        val changed = dao.updateIfRevision(
            draftId = draft.id,
            accountId = scope.accountId,
            workspaceId = scope.workspaceId,
            title = draft.title,
            expectedRevision = expectedRevision
        )
        if (changed != 1) {
            return@withTransaction conflictOrMissing(draft, expectedRevision)
        }
        outbox.insertOrConfirmSamePayload(
            operationId = operationId.value,
            accountId = scope.accountId,
            reportId = draft.reportId.value
        )
        SaveOutcome.SavedLocally(
            draftId = draft.id,
            newRevision = expectedRevision + 1,
            queuedOperationId = operationId
        )
    }
}
~~~

**Pseudocode Kotlin chưa compile:** `FieldNotesDatabase`, `OutboxDao`, `conflictOrMissing` và `observeDraft/getDraft` implementation thiếu; cần xử lý unique constraints/duplicate intent/DB exceptions. Một outbox insert lỗi phải **throw/rollback** trong transaction, không trả `NoSpace` từ giữa transaction khi DB đã sửa mà không rollback. Map disk-full sau transaction failure ở outer boundary.

### 8.4. Activity Result adapter có lifecycle owner

AndroidX `registerForActivityResult`/Compose `rememberLauncherForActivityResult` quản lý platform picker lifecycle. Đừng tạo launcher trong application-wide singleton. Một tổ chức:

~~~text
ReportScreen/Activity:
  owns Activity Result registration and current request ID
  -> user taps Attach
  -> launches PickVisualMedia
  -> callback receives URI or null
  -> attachment stager streams URI to app-owned file
  -> creates LocalAttachmentRef
  -> invokes AttachPhotoUseCase if session/request still current
~~~

Callback `uri == null` thường biểu thị user cancel/no selection, không phải `PermissionDenied` mặc định. Nếu OS revoke URI giữa callback và copy, adapter phải trả typed `AccessDenied/Unavailable`. Khi copy file lớn, dùng I/O dispatcher và progress/cancel; **không giữ Activity reference trong long-lived worker**.

### 8.5. ContentResolver không nằm trong repository nghiệp vụ

~~~kotlin
interface AndroidAttachmentStager {
    suspend fun stageFromPickedUri(
        uri: android.net.Uri,
        owner: AccountScope
    ): LocalAttachmentRef
}
~~~

Đây là **Android-only** adapter interface, không đặt ở `commonMain`. Implementation phải dùng `ContentResolver.openInputStream()`/open file descriptor theo provider, streaming copy có giới hạn dung lượng, MIME checks, cleanup orphan và verify file durable. Domain chỉ nhận `LocalAttachmentRef`.

### 8.6. Một session generation ngăn callback cũ áp vào UI mới

~~~text
T0: A taps "Chọn ảnh", request ticket (A, generation 4, P-17).
T1: user A logs out, generation increments.
T2: user B logs in, generation 5.
T3: OS picker callback for P-17 returns.
Adapter/host:
  verify ticket still belongs to current authorized session;
  if not, dispose temporary resource per policy;
  do not attach photo to B report or render A data.
~~~

Không tin việc `Activity` còn sống đồng nghĩa session cũ còn quyền. Server vẫn kiểm account/report authorization nếu attachment upload tới backend.

### 8.7. Location providers không luôn có Google Play services

`FusedLocationProviderClient` phù hợp nhiều thiết bị có Play services; Android `LocationManager`/các provider khác có khả năng và giới hạn khác. Nếu app phân phối trên thiết bị thiếu Play services, adapter cần availability detection và fallback hoặc thông báo rõ. Port `CurrentLocationPort` không được hứa location ngay tức thì; null fix, permission revoked, ServicesOff, timeout, stale fix và approximate đều là tình huống cần test.

### 8.8. Background sync có scheduler adapter riêng

~~~kotlin
interface BackgroundSyncScheduler {
    fun requestSync(
        scope: AccountScope
    )
}
~~~

Android adapter có thể enqueue WorkManager unique work theo account/workspace; nhưng kết quả `requestSync()` **chỉ là yêu cầu lịch**, không cam kết worker đã chạy hoặc sync hoàn tất. Để hiển thị trạng thái thực, UI quan sát outbox DB và server receipt. Nếu OS kill process, WorkManager khôi phục theo contract, backend idempotency vẫn bắt buộc.

### 8.9. WorkManager không nên nhận serialized access token

Một Worker durable giữ `operationId`, `ownerId`, report reference, không lưu raw refresh/access token trong `Data`. Khi chạy, nó yêu cầu credential mới từ `SessionOwner` đúng account và kiểm session generation; nếu A đã logout và B login, không dùng B token cho OP-17. Work request cancellation cũng không chứng minh HTTP server chưa commit.

### 8.10. Android composition root và scopes

Phân loại:

- **App-scoped:** database handle, HTTP client, serialized token refresh owner (có partition account), clock/logging policy.
- **Session-scoped:** active user/workspace repository view, in-flight requests, pending activity route.
- **Screen/Activity-scoped:** permission launcher, picker/biometric dialog, foreground location action.
- **Job-scoped:** retry attempt, temporary upload capability, cancellation token.

Dùng Hilt/Koin/manual DI tùy dự án; framework DI không tự chọn đúng scope. Một `@Singleton PickerAdapter(activity)` sẽ dễ giữ Activity sau recreate và gây memory leak.

### 8.11. Android instrumentation tests cần dùng adapter thật

Chạy Room adapter bằng database test; exercise transaction/revision, query owner, migration. Chạy picker trên emulator/device với permission states; kiểm ContentResolver grant sau relaunch. WorkManager TestDriver hữu ích logic constraints nhưng **không đại diện Doze/OEM battery policy**; cần device tests cho timing/lifecycle. Network adapter dùng MockWebServer/fake Ktor engine để kiểm headers/redirect/receipt parsing.

### 8.12. Phân biệt Application context với UI context

`applicationContext` có thể phù hợp DB, cache dir và WorkManager; UI permission prompt/picker cần host foreground hợp lệ. Nếu một interface yêu cầu Activity để mở DB, đó là dấu hiệu coupling sai; nếu picker adapter được gọi từ background worker, đó là sai lifecycle và UX.

## 9. iOS adapters: Swift protocols, URLSession, Keychain và Photos/Core Location

### 9.1. Swift protocol tương đương về semantics, không nhất thiết về cú pháp

Khi iOS native viết riêng bằng Swift, định nghĩa các hợp đồng theo domain tương tự Kotlin. Swift hỗ trợ `protocol`, `async throws`, actors và typed enums; có thể dùng chúng thay vì cố dịch byte-for-byte một interface Java/Kotlin.

~~~swift
import Foundation

struct AccountScope: Sendable, Hashable {
    let accountId: String
    let workspaceId: String
}

struct DraftRecord: Sendable, Equatable {
    let id: String
    let reportId: String
    let title: String
    let revision: Int64
}

enum SaveError: Error, Sendable {
    case invalidInput
    case revisionConflict(expected: Int64, actual: Int64)
    case noSpace
    case unavailable
}

protocol DraftStoring: Sendable {
    func load(
        scope: AccountScope,
        draftId: String
    ) async throws -> DraftRecord?

    func saveAndQueue(
        scope: AccountScope,
        draft: DraftRecord,
        expectedRevision: Int64,
        operationId: String
    ) async throws -> Int64
}
~~~

**Skeleton chưa build:** `saveAndQueue` return revision mới **chỉ sau** khi draft/outbox commit cùng transaction. Error mapping cần cụ thể khi SQLite/Core Data/SwiftData gặp lỗi, `Sendable` yêu cầu implementation concurrency-safe, và các APIs thuộc Apple SDK phải đối chiếu theo toolchain/deployment target thực.

### 9.2. Actors cho owner của mutable state

~~~swift
import Foundation

actor FakeDraftStore: DraftStoring {
    private var drafts: [String: DraftRecord] = [:]
    private var operations: Set<String> = []

    private func key(
        scope: AccountScope,
        id: String
    ) -> String {
        scope.accountId + "/" + scope.workspaceId + "/" + id
    }

    func load(
        scope: AccountScope,
        draftId: String
    ) async throws -> DraftRecord? {
        drafts[key(scope: scope, id: draftId)]
    }

    func saveAndQueue(
        scope: AccountScope,
        draft: DraftRecord,
        expectedRevision: Int64,
        operationId: String
    ) async throws -> Int64 {
        let k = key(scope: scope, id: draft.id)
        let current = drafts[k]?.revision ?? 0
        guard current == expectedRevision else {
            throw SaveError.revisionConflict(
                expected: expectedRevision,
                actual: current
            )
        }
        guard !operations.contains(operationId) else {
            throw SaveError.unavailable
        }
        let next = expectedRevision + 1
        drafts[k] = DraftRecord(
            id: draft.id,
            reportId: draft.reportId,
            title: draft.title,
            revision: next
        )
        operations.insert(operationId)
        return next
    }
}
~~~

Đây là **fake in-memory để dạy actor isolation**: không bền qua app kill, không có DB transaction, scoped key dạng nối chuỗi chỉ là minh họa (production dùng structured/composite key), và duplicate `operationId` cần policy idempotency tinh tế hơn. Dù actor serialize access, một `await` giữa hai ghi có thể cho actor reentrancy; cần actual database transaction để đạt atomicity/persistence. **Không dùng FakeDraftStore làm production adapter.**

### 9.3. Local persistence với Core Data/SwiftData/SQLite

Các lựa chọn:

- **Core Data:** context isolation, merge policies, persistent store migration, faulting và save semantics.
- **SwiftData:** models/model containers, actor/isolation, migration plans và deployment constraints.
- **SQLite/GRDB-like layer:** explicit SQL transactions/queries/migrations, dễ giữ composite owner/revision checks.
- **SQLDelight/KMP adapter:** SQL shared và native driver, nhưng iOS DB location/data protection vẫn phải cấu hình.

Không expose `NSManagedObject`/SwiftData live model qua layer không sở hữu context; map sang immutable `DraftRecord` trước khi trả cho UI/use case.

### 9.4. URLSession gateway cho report operation

~~~swift
import Foundation

struct SubmitPayload: Encodable, Sendable {
    let operationId: String
    let reportId: String
    let title: String
    let expectedRevision: Int64
}

struct ServerReceipt: Decodable, Sendable {
    let operationId: String
    let receiptId: String
    let revision: Int64
}

protocol AccessTokenSource: Sendable {
    func token(for scope: AccountScope) async throws -> String
}

struct UrlSessionReportGateway {
    let baseURL: URL
    let session: URLSession
    let tokens: any AccessTokenSource

    func submit(
        scope: AccountScope,
        payload: SubmitPayload
    ) async throws -> ServerReceipt {
        let token = try await tokens.token(for: scope)
        let endpoint = baseURL
            .appendingPathComponent("reports")
            .appendingPathComponent(payload.reportId)
            .appendingPathComponent("operations")
        var request = URLRequest(url: endpoint)
        request.httpMethod = "POST"
        request.setValue(
            "Bearer " + token, forHTTPHeaderField: "Authorization"
        )
        request.setValue(
            payload.operationId,
            forHTTPHeaderField: "Idempotency-Key"
        )
        request.setValue(
            "application/json", forHTTPHeaderField: "Content-Type"
        )
        request.httpBody = try JSONEncoder().encode(payload)
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse,
              (200...299).contains(http.statusCode) else {
            throw URLError(.badServerResponse)
        }
        let receipt = try JSONDecoder().decode(
            ServerReceipt.self, from: data
        )
        guard receipt.operationId == payload.operationId else {
            throw URLError(.cannotParseResponse)
        }
        return receipt
    }
}
~~~

**Minh họa chưa build/run, chưa phải adapter production đầy đủ.** Cần validate HTTPS/base host và URL path encoding, map 401/403/409/429/timeout thành typed outcomes, không log auth header, check server receipt schema/ownership, kiểm session generation, retry idempotent và cancellation semantics. `URLSession.data(for:)` không bảo đảm request đã bị server rollback khi caller cancel; recheck receipt nếu kết quả không rõ.

### 9.5. `@MainActor` cho picker/permission presentation

Một `PhotosPicker`/camera/permission dialog gắn UI scene; adapter có thể được quản lý bởi `@MainActor` host/presentation coordinator, trong khi copy file lớn sang app-owned storage cần chạy I/O an toàn không chặn main actor. `async` không tự chuyển CPU-heavy work sang background thread. Dùng transfer/loading APIs phù hợp với kích thước file và bảo vệ quyền.

### 9.6. Swift PhotosPicker không đồng nghĩa có file path dài hạn

Một `PhotosPickerItem`/transferable result có thể cần load/copy vào app sandbox theo policy; không lưu item object như key bền của outbox. Định nghĩa `LocalAttachmentRef` Swift chỉ chứa opaque ID/media type/byte count và cung cấp `AttachmentFileStore` adapter để giải quyết ID thành file URL **khi còn quyền và owner hợp lệ**.

### 9.7. Core Location delegate và one-shot request

`CLLocationManager` dùng authorization/callbacks; adapter one-shot phải:

1. Kiểm service availability và current authorization/accuracy.
2. Gắn request với purpose, user action, scene/session ticket.
3. Chỉ request permission khi user chưa quyết định và app có context thích hợp.
4. Sau khi được phép, request location, validate accuracy/timestamp.
5. Map `denied`/`restricted`/services off/no fix/timeout riêng.
6. Cancel/ignore callback muộn, không gọi continuation hoàn thành hai lần.

Không hứa authorization callback trả vị trí ngay. Một request precise tạm thời có thể cần purpose key/OS-specific flow, phải dùng đúng Info.plist & SDK contract; không tự xin Always cho one-shot báo cáo.

### 9.8. Keychain port nên che `SecItem` details

~~~swift
protocol RefreshCredentialStore: Sendable {
    func loadRefreshCredential(
        accountId: String
    ) async throws -> Data?

    func rotateRefreshCredential(
        accountId: String,
        expectedVersion: Int64,
        replacement: Data
    ) async throws

    func clear(
        accountId: String
    ) async throws
}
~~~

Keychain adapter chọn `kSecAttrAccessible`, account/service key, `ThisDeviceOnly` theo background/restore/retention policy. `rotate` mong muốn optimistic-concurrency version ở **session owner**; Security framework updates không cung cấp nguyên một compare-and-swap high-level cho mọi record, nên thiết kế actor/serialization và recovery khi process chết giữa response refresh và local write. Không ghi raw credentials vào UserDefaults.

### 9.9. URLSession background transfer khác foreground request

`URLSessionConfiguration.background(withIdentifier:)` có callback/lifecycle và file-based upload contract riêng; không thể chỉ lấy `UrlSessionReportGateway.submit` rồi tin nó chạy mãi khi app suspended. Thiết kế `BackgroundAttachmentTransferPort` riêng, preserve operation ID/file reference, xử lý relaunch delegate và finalize backend. Thời điểm scheduler/transfer do OS quyết định, **không cam kết chính xác**.

### 9.10. SwiftUI task cancellation và scope

UI có thể dùng `task(id: reportId)` để fetch report; khi ID đổi view task có thể cancel, nhưng adapter còn phải quản lý cleanup, callbacks và account generation. Đừng để `Task.detached` fire-and-forget tiếp tục cập nhật screen cũ; use case async trả outcome và repository quyết định gắn state hiện tại.

### 9.11. Swift protocol versioning/bridging

Khi đổi protocol requirement, mọi conformer bao gồm mocks, test fakes và wrappers KMP phải cập nhật. Với Swift strict concurrency, một class mutable không mặc định `Sendable`; dùng actors hoặc isolation, không gắn `@unchecked Sendable` chỉ để im compiler khi chưa chứng minh thread safety.

### 9.12. iOS integration proof

Test với TestFlight-like build/device: Keychain locked/unlocked, Photos limited/cancel, background URLSession callbacks sau process exit theo OS contract, Core Location reduced accuracy, scene multitasking nếu hỗ trợ, và report sync với authenticated backend. Swift unit tests chỉ chứng minh fake logic, không chứng minh OS permissions và data protection lifecycle.

## 10. Concurrency, cancellation, session generation và tài nguyên vòng đời

### 10.1. Shared interface không loại bỏ race condition

Khi port trả `suspend`/async, caller có thể tạm dừng. Trong thời gian đó:

~~~text
T0: A begins fetching R-101, session generation G4.
T1: user A logs out.
T2: B logs in, session generation G5.
T3: HTTP response for A arrives.
T4: UI is already displaying B/R-202.
~~~

Nếu handler T3 ghi đè một `MutableStateFlow<Report>` singleton mà không xác minh owner, B sẽ thấy thông tin A. Adapter có interface đẹp **nhưng security vẫn sai**. Cần scope/generation ở cả use case và cache, và backend ACL độc lập.

### 10.2. Session ticket là snapshot, không là quyền server

~~~kotlin
data class SessionTicket(
    val account: AccountScope,
    val generation: Long
)

interface SessionOwner {
    suspend fun currentTicketOrNull(): SessionTicket?
    suspend fun isCurrent(ticket: SessionTicket): Boolean
}
~~~

Use case tạo ticket trước request và kiểm lại sau mỗi `await` có thể áp state vào UI/local active cache. Ticket không nên chứa token; backend vẫn lấy actor từ verified credential. `generation` tăng khi logout, login, đổi workspace hoặc revoke; không tái sử dụng generation cho account khác.

### 10.3. Kotlin example: ngăn late response

~~~kotlin
class OpenReportUseCase(
    private val sessions: SessionOwner,
    private val reports: ReportReadPort
) {
    suspend fun open(reportId: ReportId): ReportSummary? {
        val ticket = sessions.currentTicketOrNull() ?: return null
        val report = reports.fetch(
            scope = ticket.account,
            reportId = reportId
        )
        if (!sessions.isCurrent(ticket)) return null
        return report
    }
}
~~~

`ReportReadPort` là placeholder chưa định nghĩa; **mã minh họa chưa build/run**. UI cần thêm ticket/owner guard tại thời điểm commit UI state nếu có asynchronous dispatch sau return (tránh check rồi mới apply khi account đổi tiếp). Tốt hơn có session-scoped state owner với atomic compare-and-apply hoặc structured scope cancellation.

### 10.4. Kotlin coroutine scope theo lifetime

Android ViewModel có `viewModelScope`; khi screen bị hủy, các UI reads có thể cancel. Background durable outbox **không phụ thuộc ViewModel**: lưu operation vào DB trước, WorkManager/OS task khi thích hợp sẽ tiếp tục. Không dùng `GlobalScope.launch` để “không bao giờ cancel” mà không có owner hoặc shutdown path.

### 10.5. Swift actor session owner

~~~swift
import Foundation

struct SessionTicket: Sendable {
    let accountId: String
    let generation: Int64
}

actor SessionOwner {
    private var accountId: String?
    private var generation: Int64 = 0

    func switchAccount(to newAccount: String?) {
        generation += 1
        accountId = newAccount
    }

    func ticket() -> SessionTicket? {
        guard let id = accountId else { return nil }
        return SessionTicket(accountId: id, generation: generation)
    }

    func isCurrent(_ ticket: SessionTicket) -> Bool {
        ticket.accountId == accountId &&
        ticket.generation == generation
    }
}
~~~

Actor protects state access, nhưng `await` ở caller có thể xen request giữa các lần kiểm; phải recheck lúc apply. Đây là **session identity test seam**, không phải authorization service. Swift `Task` cancellation và actor isolation tùy toolchain/Swift strict concurrency, code chưa build.

### 10.6. Cancellation trong một giao dịch local khác cancellation remote

| Thời điểm cancel | Có thể dừng điều gì? | Điều không thể giả định |
| --- | --- | --- |
| Trước local transaction | Không commit nếu chưa bắt đầu. | Không có dữ liệu draft đã có sẵn. |
| Trong DB transaction | Driver có thể rollback nếu cancellation/error đúng policy. | Mọi driver tự rollback chính xác như nhau. |
| Sau local commit | UI subscription có thể dừng, outbox vẫn durable. | Hủy UI tự xóa operation. |
| Trước HTTP send | Có thể chưa gửi gì. | Timeout chắc chắn là before-send. |
| Sau HTTP send trước response | Client hủy chờ response. | Server chắc chắn chưa commit. |
| Sau server commit trước ACK | Client cần reconcile. | Có thể tạo một operation mới để retry. |

**Không dùng cancellation như một cơ chế exactly-once**. Chính operation ID và backend idempotency quyết định số business effects.

### 10.7. Continuation từ SDK callback phải resume một lần

Khi bridge Android Activity Result/iOS delegate thành `suspend`/Swift continuation:

- Bind một request token với một pending continuation.
- Nếu user cancel/screen disposed, quyết định trả `UserCancelled` hay throw cancellation và cleanup tài nguyên.
- Callback đến sau cancel không được resume continuation đã hoàn thành.
- Timeout, permission revoke và OS error không được cùng hoàn thành request hai lần.
- Mỗi terminal path unregister/remove delegates/subscription nếu SDK yêu cầu.

Không bọc toàn bộ platform callback thành `runBlocking` trên main thread; nguy cơ deadlock và ANR/hang.

### 10.8. Flow/AsyncSequence cần backpressure

Location/motion streams có thể phát nhanh; UI hoặc DB không nhất thiết xử lý tất cả samples. Có thể sử dụng `conflate`, bounded buffers, sampling/throttling **khi phù hợp nghiệp vụ**, nhưng không âm thầm bỏ mẫu nếu chức năng cần fidelity (đếm bước, audit). Contract nói rõ delivery semantics: all events/best effort/latest snapshot, timestamps và source sequence.

### 10.9. Background callback sau logout

Worker có thể thức dậy sau vài giờ, token đã hết hạn hoặc account khác login. Nó không được request permission dialog, không được dùng B credentials cho A operation. Trả `AUTH_REQUIRED`, giữ/xóa A outbox theo policy, và cho UI báo cần A login lại nếu được phép. Backend luôn verify ACL tại request time.

### 10.10. Threading là trách nhiệm adapter và caller

Storage/HTTP/file streaming không chặn Android main looper/iOS main actor. UI state emission chạy trên UI scheduler phù hợp; adapter có thể dùng Room suspend queries, Ktor/URLSession async. Đừng thêm `withContext(Dispatchers.IO)` quanh mọi câu lệnh mà không biết library đã async, nhưng **CPU decode/large file copy** phải tránh main; sử dụng profiler khi cần.

### 10.11. Tránh API `listenForever`

Một interface `listenLocation(callback)` mà không trả disposable/cancel token khiến user rời màn hình nhưng sensors vẫn hoạt động. Đổi thành Flow/AsyncStream hoặc subscription handle có `close`, test cancellation unregister. Đối với iOS delegate, giữ lifecycle owner rõ; đối với Android sensors, unregister receiver/listener trong cuối collection.

### 10.12. Lập bảng race như một phần contract

Test các chuỗi:

~~~text
R1: A fetch starts -> B login -> response A arrives.
R2: User presses Save twice -> one revision/operation policy.
R3: local commit -> OS kill -> relaunch offline.
R4: server commits -> response dropped -> retry same operationId.
R5: picker opened -> permission revoke -> callback.
R6: iOS scene close -> delegate callback.
R7: token refresh R1->R2 -> process kill before durable replacement.
~~~

Đây là **ca độc lập**, không phải một timeline duy nhất. Chúng cần simulated scheduling/fake clock trong unit tests và integration/device tests cho khả năng tương tác với OS.

## 11. Offline-first phối hợp storage, network và scheduler

### 11.1. Không gộp local save và remote submit thành một “thành công”

~~~mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> LocalSaved: Draft + outbox commit
    Editing --> LocalFailed: Disk/validation failure
    LocalSaved --> PendingSync: Durable work intent
    PendingSync --> Syncing: OS/network/session available
    Syncing --> Acked: Verified server receipt
    Syncing --> PendingSync: Retryable/unknown outcome
    Syncing --> AuthRequired: Invalid/revoked session
    Syncing --> Conflict: Server revision conflict
    Conflict --> PendingSync: User resolves and new valid operation
~~~

“Đã lưu trên thiết bị” là trạng thái đúng sau durable commit; “Đã đồng bộ” chỉ khi có server receipt. Nếu màn hình đóng, retry vẫn dựa DB outbox chứ không dựa coroutine sống theo view.

### 11.2. Thiết kế `OutboxPort`

~~~kotlin
data class PendingReportOperation(
    val operationId: OperationId,
    val owner: AccountScope,
    val reportId: ReportId,
    val expectedRevision: Long,
    val payloadDigest: String
)

interface OutboxPort {
    suspend fun nextReady(
        scope: AccountScope,
        limit: Int
    ): List<PendingReportOperation>

    suspend fun markAcknowledged(
        scope: AccountScope,
        operationId: OperationId,
        receiptId: String
    )

    suspend fun markForRetry(
        scope: AccountScope,
        operationId: OperationId,
        afterEpochMillis: Long
    )
}
~~~

`PendingReportOperation` cùng tên đã dùng ở section network như placeholder, đây là **định nghĩa mẫu bổ sung**; muốn chạy cần gộp vào một model. Production phải có lease/attempt ownership hoặc DB constraint để hai workers không đồng thời thực hiện same operation mà không kiểm; `markAcknowledged` kiểm receipt belongs to operation/owner.

### 11.3. Outbox scheduling khác storage truth

WorkManager hoặc BGTask chỉ quyết định **khi nào được thử**. Outbox quyết định **điều gì đang chờ và thuộc ai**. Nếu OS mất job enqueue state nhưng DB vẫn có PENDING, app có thể re-enqueue khi foreground/restart theo policy. Nếu scheduler báo success nhưng server chưa ACK, DB không được chuyển ACKED.

### 11.4. Crash-safe transitions

~~~text
Before remote:
  DB: OP-17 PENDING, owner A, report R-101
After begin attempt:
  DB: OP-17 IN_FLIGHT with bounded lease/attempt ID (optional)
After server receipt REC-17:
  DB transaction: OP-17 ACKED, receiptId REC-17
If app dies at any point:
  another authorized attempt reconciles OP-17, never creates OP-18
~~~

Một lease có timeout/owner policy riêng để worker crash không để operation `IN_FLIGHT` mãi; **không dùng `IN_FLIGHT` vô hạn** như source of truth. Backend giữ ledger keyed by idempotency scope và payload consistency.

### 11.5. Server-side idempotency có ràng buộc

`operationId` phải duy nhất theo contract (ví dụ tenant/user/workspace + ID), gắn với **payload/report/semantic operation**. Request cùng key và payload khác phải reject/conflict, không âm thầm dùng lại. Concurrent duplicate requests phải được xử lý bằng transaction/unique key phía server, không chỉ `if (!exists) insert()` thiếu khóa.

### 11.6. Network có thể online nhưng backend unavailable

`NetworkType.CONNECTED` hoặc reachability chỉ là tín hiệu transport; không tự bảo đảm DNS, TLS, user auth và backend API hoạt động. `ReportSyncPort` phải map timeout/503/401/403 riêng, dùng retry policy phù hợp. Không push raw API error body chứa PII lên UI.

### 11.7. Attachment cần durable local file

Nếu ảnh được chọn qua picker và OS process bị kill trước upload, app phải có **persistable content grant hợp lệ hoặc bản sao app-owned**. Storage port chịu trách nhiệm bảo toàn file reference, quota/disk errors và cleanup orphan. Scheduler không được dựa vào temporary picker callback object tồn tại khi worker chạy.

### 11.8. Chuyển tài khoản khi outbox còn pending

~~~text
Account A: D-17 + OP-17 pending.
A logout -> B login.
Worker sees OP-17 but current session is B.
Expected: no B token used for A operation.
Local A data remains isolated or is purged per explicit policy.
B reads only R-202; backend denies B access to R-101.
A login again -> permitted reconciliation with same OP-17.
~~~

Policy giữ A drafts khi logout tùy sản phẩm/privacy; dù giữ hay purge, **không chuyển owner sang B** để “giải quyết upload”.

### 11.9. Offline conflict không phải transport failure

Khi server revision tăng bởi thiết bị khác, trả `Conflict(serverRevision)` để use case merge hoặc yêu cầu user giải quyết. Không retry mãi `409` như timeout. Có thể tạo operation mới sau khi user sửa merge, nhưng phải liên kết với business intent mới/expected revision theo server contract.

### 11.10. Đồng bộ có thể dùng upload signed URL

Network port xin capability từ backend sau auth, streaming upload dưới host/storage credential scope, finalize với server receipt. URL ngắn hạn không lưu nhiều ngày trong offline outbox; khi hết TTL, adapter xin mới. **Không cài cloud admin key trong Kotlin/Swift/Dart/JS** để worker làm được khi offline — offline work vẫn cần mạng ở thời điểm sync.

### 11.11. Atomic data + enqueue là một business invariant

Với `saveAndQueue`, test crash ở ranh giới transaction: sau reopen, hoặc cả draft revision mới và OP-17 đều có, hoặc cả hai không. Với file staging ngoài DB, có thể có orphan cần cleanup; không thể đảm bảo file+DB atomicity mà không có recovery protocol.

### 11.12. Background task không là lời hứa về thời gian

Android và iOS đều có policy hoãn tác vụ theo pin, mạng, chế độ tiết kiệm và user settings. Nếu business yêu cầu “đã gửi trước 16:00”, UI phải hiện trạng thái **pending** và chỉ báo server ACK khi nhận thật; nếu cần deadline bắt buộc phải có user-visible/foreground/online workflow hoặc giới hạn cam kết sản phẩm.

## 12. Dependency injection, composition root và lifecycle của adapter

### 12.1. DI không tự sửa hợp đồng sai

Hilt/Koin/Dagger ở Android, factories/initializer ở iOS, hoặc DI library KMP có thể giúp wiring dependencies. Nhưng nếu `DraftStore.save()` trả true trước commit, một DI framework không làm semantics bền hơn. **Thiết kế contract trước, chọn DI sau.**

### 12.2. Phân cấp lifetime

~~~mermaid
flowchart TD
    APP["Application lifetime"] --> S["Account/session scope"]
    APP --> DB["DB engine / configured HTTP clients"]
    S --> F["Feature/use-case scope"]
    F --> UI["Screen/scene scope"]
    UI --> P["Photo picker / permission request"]
    S --> JOB["Background work context: owner-bound"]
~~~

OS process death có thể kết thúc toàn bộ object graph. Dữ liệu nghiệp vụ dài hạn nằm trong durable DB/outbox, **không phụ thuộc graph memory**. Khi session thay đổi, tất cả streams/caches của owner cũ phải được dispose hoặc phân vùng.

### 12.3. Android composition root có thể dùng manual DI

~~~kotlin
class ReportContainer(
    val drafts: DraftStore,
    val remote: ReportSyncPort,
    val sessions: SessionOwner,
    val scheduler: BackgroundSyncScheduler
) {
    val saveDraft by lazy { SaveDraftUseCase(drafts) }
    val openReport by lazy {
        OpenReportUseCase(
            sessions = sessions,
            reports = createReadPort(remote)
        )
    }
}
~~~

Mẫu minh họa; `createReadPort(remote)` là placeholder, chưa build. Điều quan trọng: `PhotoPickerPort` có thể được inject từ Activity/Composable host **sau** khi UI tồn tại thay vì ép vào một application singleton. Đừng lưu `Activity` hoặc `UIViewController` trực tiếp trong service app-scoped.

### 12.4. iOS app composition root

Ví dụ tổ chức:

~~~text
AppBootstrap:
  builds PersistenceActor and KeychainCredentialStore
  builds URLSession-backed authenticated gateway
  builds SessionOwner actor
  exposes ReportRepository/use cases

Scene/UIViewController/SwiftUI view:
  owns presentation and photo/location permission coordinator
  passes typed results to use cases

Background transfer delegate:
  restores account-bound operation ID and reconciles receipt
  does not retain the previous screen or reuse B credentials
~~~

Đừng dùng một global `SharedManager.currentUser` mutable không có generation/actor isolation: multiwindow và callback out-of-order có thể làm A/B cross-talk.

### 12.5. Environment-specific ports

| Environment | Storage | Network | Device |
| --- | --- | --- | --- |
| Unit test | In-memory fake mô phỏng revision/transaction | Scripted fake outcomes | Fake picker/location scenarios. |
| Contract integration | Temporary actual Room/SQLite/Core Data store | Mock HTTP server / fake Ktor engine | Controlled platform test harness. |
| Staging device | Real secure storage/files/DB | Staging backend/IdP với test users | OS prompts, camera/location thật. |
| Production | Managed persistent storage | Production authenticated backend | Real SDK adapters/permissions. |

Không để app release tự động chuyển sang `FakeAuthPort` chỉ vì remote config, hoặc để một mock route bypass backend security.

### 12.6. Feature flags không thay interface semantics

Một flag có thể chọn `NewPhotoPickerAdapter` vs `LegacyPickerAdapter`, nhưng cả hai phải thỏa `PhotoPickerPort` contract. Nếu flag chọn mode offline-only, `ReportSyncPort` không được giả `Accepted`; phải trả `RetryLater`/pending và giữ local data. Test cả flag on/off.

### 12.7. Singleton chỉ cho resource thật sự shareable

DB engine/connection pool và HTTP client thường cần tái sử dụng hợp lý. UI delegates, scene-bound permissions và request continuations không phải app singleton. Session tokens phải có account ownership/single-flight refresh; cache toàn cục phải partition context. Tạo HTTP client mới cho mọi request gây chi phí/thiếu connection reuse, nhưng share client với Authorization interceptor không hạn chế origin gây leak.

### 12.8. Tạo app graph một lần nhưng rebuild session graph

~~~text
Application graph: DB, network transport, logger, time provider.
Session graph for account A: authenticated repository, A cache subscriptions.
Logout: cancel A UI requests/subscriptions and apply A retention policy.
Login B: new session generation and B scope, no reused A token.
Background job OP-17 (A): never silently attaches to B graph.
~~~

Use case dùng ticket từ session owner đúng thời điểm, không nhận string `currentUserId` do UI tự lưu rồi mặc định luôn đúng.

### 12.9. Kiểm wiring chéo OS

Một project Android+iOS có hai composition roots: test cả hai. Ví dụ Android dùng `RoomDraftStore` nhưng iOS vô ý dùng `FakeDraftStore` vì build config; test app relaunch ngay lập tức phát hiện iOS mất dữ liệu. DI component graph compile PASS không chứng minh adapter được cấu hình bền/đúng quyền.

### 12.10. Thay adapter có đường rollback

Khi chuyển Room→SQLDelight hoặc `URLSession`→Ktor, giữ contract tests và migration bridge. Nếu production rollout gặp data loss, không chỉ đổi DI binding trở lại adapter cũ khi schema đã migrate; cần forward-compatible schema/backup/recovery plan. “Swappable implementation” không đồng nghĩa **khôi phục dữ liệu tùy ý không rủi ro**.

## 13. Flutter, React Native và native modules: chia sẻ ở lớp nào?

### 13.1. Flutter: repository Dart và plugin channel

Flutter có thể chia sẻ UI, state/repository logic bằng Dart. Android/iOS plugins vẫn xử lý picker, secure storage, background và permission bằng SDK native. Có thể định nghĩa Dart interface:

~~~dart
abstract interface class DraftStore {
  Future<LocalSaveResult> saveAndQueue({
    required String accountId,
    required String workspaceId,
    required Draft draft,
    required int expectedRevision,
    required String operationId,
  });
}

abstract interface class EvidencePicker {
  Future<PickResult> pickOneImage();
}
~~~

`Draft`, `LocalSaveResult` và `PickResult` là domain types giả định, code **chưa chạy**. Plugin dùng `PlatformException` cần map thành typed domain error và xử lý cancellation/nullable result. Không đưa raw OS paths vào shared state khi chỉ cần opaque attachment ID.

### 13.2. Dart isolates và platform channels

Background isolate/plugin callbacks có registration/lifecycle riêng; không giả mọi MethodChannel có UI host khi app headless. Nếu picker cần screen foreground, gọi từ UI isolate/presentation scope; nếu worker cần upload, dùng durable file reference và platform-supported background mechanisms. Đừng dựa `Timer.periodic` của Dart để đồng bộ vô hạn khi app suspended.

### 13.3. React Native: TypeScript contract

~~~typescript
type PickEvidenceResult =
  | { kind: "picked"; attachmentId: string; byteCount: number }
  | { kind: "cancelled" }
  | { kind: "denied" }
  | { kind: "unavailable"; reason: string };

interface EvidencePicker {
  pickOne(): Promise<PickEvidenceResult>;
}

interface ReportGateway {
  submit(
    owner: { accountId: string; workspaceId: string },
    operation: { id: string; reportId: string; revision: number }
  ): Promise<SyncOutcome>;
}
~~~

`SyncOutcome` chưa được định nghĩa trong snippet; đây là interface shape. Native module/JSI/TurboModule hoặc thư viện picker phải trả discriminated unions theo contract, không để mọi lỗi thành `null`/generic string. **Token và server ACL không được tin chỉ vì TypeScript type-check pass.**

### 13.4. JS bridge có serialization/version semantics

Native module đổi field `attachmentId` thành `filePath` là breaking contract cho JS callers, dù Kotlin/Swift vẫn build được. Ghi schema version và defaults, test Android/iOS boundaries, error mapping, numeric precision (timestamps, sizes, revisions) và Unicode. JavaScript number có giới hạn safe integer: với ID 64-bit lớn, dùng string/BigInt protocol phù hợp thay vì silently mất precision.

### 13.5. Android/iOS lifecycle vẫn tồn tại dưới framework UI

Flutter Widgets/RN Components có lifecycle của framework, không thay Android Activity/process hoặc iOS scene/URLSession/Keychain. Một state management library có thể lưu pending operation in-memory, nhưng OS kill app vẫn xóa RAM. Durable outbox và background scheduler native phải có test riêng.

### 13.6. KMP có thể cùng tồn tại với native SwiftUI và Compose

Một cấu hình thực dụng:

~~~text
KMP common module: validation, report state machine, retry policy.
Android app: Compose, Room adapter, Activity Result, WorkManager.
iOS app: SwiftUI, Core Data/SQLite adapter, PhotosPicker,
         Keychain, URLSession, BackgroundTasks.
Shared backend: same authenticated report API and idempotency.
~~~

KMP không buộc chia sẻ UI. Nếu app native đã có UI tốt, chia sẻ domain/network models có thể đủ; nếu plugin/native APIs nhiều và business logic ít, chi phí KMP bridge có thể vượt lợi ích.

### 13.7. Code sharing có chi phí phiên bản

Khi nâng Android/iOS SDK, Flutter engine/RN architecture/Kotlin plugin, các wrappers/plugin binary có thể cần cập nhật. Interface giúp giảm **blast radius về semantics**, nhưng vẫn phải test platform adapters theo OS versions. Không coi upstream “plugin supports iOS” là evidence của flow bảo mật/offline của FieldNotes.

### 13.8. Chọn abstraction theo ownership team

Nếu mobile Android/iOS do hai nhóm native độc lập bảo trì, có thể chia sẻ **API contract, test cases và domain spec** trước khi chia sẻ binary/source. Nếu một nhóm duy trì shared KMP module, Kotlin commonMain hữu ích cho logic phức tạp; cân nhắc Swift interop/CI/toolchain. Không ép toàn tổ chức dùng một stack chỉ vì một interface có tên “shared”.

### 13.9. Bảng lựa chọn tối giản

| Context | Có thể chọn | Rủi ro cần kiểm |
| --- | --- | --- |
| Business logic nhiều, UI native | KMP shared domain/port contracts | Swift concurrency interop và native adapter tests. |
| UI tương đồng, team Dart | Flutter + typed repositories/plugins | Plugin OS semantics/background/permission. |
| Team web/JS, native modules ổn | React Native + TS interfaces | JS/native bridge/callback/headless tasks. |
| OS-specific advanced features là chủ đạo | Native Kotlin/Swift + shared API spec | Duplicate business logic, cần contract tests đối xứng. |

Không có lựa chọn “nhanh nhất/an toàn nhất” cho mọi app; đo theo feature risk, team skill, binary size, maintenance burden và platform support horizon.

### 13.10. Quyền riêng tư không nằm trong framework

Một Dart/TS/Kotlin type `GeoFix` không bảo đảm user consent, data minimization hoặc quyền account. Device adapter phải xin quyền theo OS, use case chỉ gửi dữ liệu khi cần và backend phải kiểm ACL/retention. Nếu một plugin tự động upload vị trí từ client, review network endpoints và privacy disclosures.

## 14. Lỗi, observability và trải nghiệm người dùng qua các ranh giới

### 14.1. Một hệ thống nhiều adapter dễ có “unknown outcome”

Người dùng nhấn Save, local DB commit; OS background; HTTP timeout; server có thể đã commit. UI cần biết **mỗi bước đã hoàn thành tới đâu**, không chỉ `isLoading` và `errorMessage`.

~~~text
EDITING:
  local changes not yet durable
LOCAL_SAVED:
  DB+outbox commit complete, remote not confirmed
PENDING_SYNC:
  job eligible when network/session/OS allow
SYNCING:
  transfer attempt active, not a business receipt
ACKED:
  backend receipt verified and local state recorded
CONFLICT:
  human/business merge required
AUTH_REQUIRED:
  session not currently authorized
LOCAL_FAILED:
  disk/validation write did not commit
~~~

Nếu UI chỉ hiện “Đã lưu” thì phải nêu rõ **trên thiết bị** hay **đã đồng bộ lên máy chủ**.

### 14.2. Port nên map lỗi đủ để hướng dẫn hành động

`Error(code=500)` trên mọi lớp không giải thích:

- “Thiết bị gần hết dung lượng, chưa lưu được nháp.”
- “Không có mạng; nháp đã lưu trên thiết bị, sẽ đồng bộ sau.”
- “Cần đăng nhập lại để gửi báo cáo.”
- “Bạn không có quyền sửa biên bản này.”
- “Hệ thống chưa nhận được xác nhận; đang kiểm tra lại để tránh gửi trùng.”
- “Bạn đã hủy chọn ảnh; không có tệp nào được thêm.”

Đây là **UI copy minh họa**, cần localization/accessibility review. Không đưa raw SQL/stack trace/HTTP body vào snackbar.

### 14.3. Request/operation correlation qua storage và network

Một logical operation nên có `operationId` bền, còn từng HTTP attempt có request/trace ID riêng:

~~~text
operationId=OP-17
localCommitId=LC-17
attemptId=AT-1 -> timeout after send
attemptId=AT-2 -> server returns receipt REC-17
finalState=ACKED
~~~

Không kết luận “hai attempts” là “hai business effects”. Server idempotency ledger xác minh. Nếu operation ID có thể lộ identity, dùng opaque random ID và hạn chế retention/log exposure.

### 14.4. Logging ở boundary nên scrub có chủ đích

| Được phép ghi khi phù hợp policy | Không ghi thô |
| --- | --- |
| Event type, stage, duration, requestId. | `Authorization` header, refresh token. |
| Status family (2xx/4xx/5xx) và domain error code. | Full presigned URL/query signature. |
| App version, OS build, adapter implementation ID. | Ảnh, location chính xác, tên người dùng. |
| Pseudonymous operation/tenant ID theo retention. | Raw HTTP JSON nếu chứa dữ liệu cá nhân. |
| Retry count, bytes processed, result state. | Keychain/Keystore material và provider credentials. |

Một exception stack có thể chứa URL/body; cần redaction **trước khi gửi telemetry**, không chỉ che trong màn hình xem logs.

### 14.5. Quan sát không nên làm đổi hành vi

Logging phải không block main thread hoặc làm HTTP retry vô hạn khi logger lỗi. Không giữ `InputStream`/binary payload chỉ để log. Sample/correlation phù hợp privacy; test log failure và debug logging toggles không in tokens.

### 14.6. Port response phải có đủ trạng thái trong error paths

Nếu `ReportSyncPort` timeout và caller không biết server outcome, trả `OutcomeUnknown` hoặc typed error và giữ outbox. Đừng mặc định `RetryLater` có nghĩa server chưa xử lý; policy retry phải luôn dùng same idempotency key. Các OS device callbacks có thể đến muộn; ticket/session guard cũng cần ghi outcome “discarded stale callback” (không kèm dữ liệu nhạy cảm).

### 14.7. Error budget và alert theo business milestone

Metrics hữu ích:

~~~text
local_draft_save_success_rate
local_storage_full_count
outbox_pending_age_p95_by_os_cohort
remote_submit_accepted_receipt_rate
auth_required_rate
permission_denied_vs_picker_cancelled_rate
stale_callback_discarded_count
duplicate_business_effect_count (must remain zero by contract)
~~~

Một bộ metrics không thể đồng nhất Android/iOS device resource timing, nhưng có thể so **business outcomes chung**. Telemetry phải có sampling, alert thresholds và GDPR/local privacy requirements tùy địa phương/khách hàng.

### 14.8. Diễn giải crash và ANR

Nếu adapter `RoomDraftStore` vô tình dùng blocking query trên main looper, Android có thể ANR; nếu Swift adapter decode ảnh lớn trên main actor, iOS có thể hang. Trace phải liên hệ **stage/business operation** với thread, không chỉ blame “UI freeze” hoặc “network slow”.

### 14.9. Debugging interface mismatch

Khi fake test PASS nhưng device FAIL:

1. Kiểm fake có phản ánh đúng postcondition không.
2. Chạy adapter contract test với real DB/mock HTTP/test device.
3. Kiểm lifecycle/permission/timeout state chưa được fake mô phỏng.
4. Đối chiếu event log qua operationId đã scrub.
5. Cập nhật test contract trước khi đổi business policy.

Đừng chỉ sửa fake để bắt chước implementation bug rồi claim domain spec đúng.

## 15. Security và privacy: interface là ranh giới chính sách

### 15.1. Client-side account scope không phải server authorization

`AccountScope(accountId="A")` giúp local storage query đúng và tạo cache partition, nhưng **caller có thể tạo giá trị giả trong một client bị điều khiển**. Server phải xác minh session token, user/tenant/report ACL, revision và quota. Một `ReportSyncPort.submitPending(scope, operation)` không được gửi body `actorId=A` như duy nhất cơ sở cấp quyền.

### 15.2. Public client không thể giữ server secret

Ứng dụng Android/iOS, dù native hay Flutter/RN/KMP, đều là **public client**. Không nhúng service-account JSON, OAuth confidential-client secret, APNs provider signing private key, storage admin key hoặc payment webhook secret vào binary, `BuildConfig`, `Info.plist`, JS/Dart bundle, native C++ hay remote config trả về client. Keystore/Keychain bảo vệ **user/device credentials**, không biến master key chia cho mọi bản cài thành an toàn.

### 15.3. Network host allowlist

API client có bearer token chỉ gửi tới trusted FieldNotes backend origin với TLS validation. Storage signed URL thuộc host khác dùng HTTP client riêng **không tự gắn** FieldNotes `Authorization`. Kiểm redirect host policy, HTTP logs và request retries. Một generic `sendAnyUrlWithToken(url)` đi ngược principle of least privilege.

### 15.4. Least privilege theo interface

`ReportReadPort` nên chỉ expose read reports được phép; `ReportSyncPort` chỉ submit operations; `PhotoPickerPort` không cần full Photos library permission khi system picker đủ; `CurrentLocationPort` one-shot không xin Always/background tracking. **Interface có ít methods** không tự bảo đảm backend IAM ít quyền, nhưng giúp kiến trúc nhìn rõ phạm vi.

### 15.5. Local data classification

| Dữ liệu | Bảo vệ |
| --- | --- |
| Nháp biên bản và ảnh chứng cứ | App sandbox, at-rest protection theo OS/policy, backup và account scope. |
| Credential phiên | Secure storage với rotation/revoke; không ghi log. |
| Location | Consent/purpose, minimization, accuracy/timestamp, retention. |
| Thumbnails | Cache có thể xóa, không để lộ giữa tài khoản. |
| Signed URL | Temporary bearer capability, TTL/scope, không persist/log lâu. |
| Public API client ID | Có thể có trong config, vẫn kiểm API restrictions/quota. |

Không lưu ảnh chứng cứ nhạy cảm trong public gallery/cache mặc định nếu sản phẩm yêu cầu private, và không giữ bản copy vĩnh viễn sau khi account bị revoke nếu policy cấm.

### 15.6. Permission không được cache như chân lý

User có thể revoke quyền trong Settings, OS auto-reset permission hoặc đổi approximate/limited access. Port adapter phải kiểm trạng thái thực khi thực hiện action, xử lý `SecurityException`/`CLError` tương ứng và cung cấp manual fallback. Một Boolean `hasPhotoPermission` trong domain DB có thể lỗi thời; không bỏ qua OS check.

### 15.7. Cross-account bug có thể đến từ cache, worker hoặc callback

Thử A logout→B login ở mọi layer:

~~~text
Local: B cannot query A's D-17 by ID.
UI: late network/photo callback from A not rendered under B.
Worker: pending OP-17 owned by A not sent with B token.
Network: HTTP response cache not reused across A/B.
Backend: B token denied access to A's R-101.
~~~

Không chỉ ẩn UI của A rồi coi privacy test PASS; backend/object ACL phải được kiểm bằng request riêng trên staging có quyền.

### 15.8. Path/URI injection và media validation

`LocalAttachmentRef.opaqueId` không nên được client dùng trực tiếp làm arbitrary filesystem path, cho phép `../` traversal. Adapter resolve ID qua authorized DB record, canonical/app-owned base dir theo contract và file owner. Backend validate media type/size/content khi finalize; client MIME/extension là hint, không đủ tin cậy.

### 15.9. Logout và backup/restore

Logout phải clear/revoke user tokens theo policy, dispose session observers và không áp callback cũ. Backup restore có thể giữ encrypted ciphertext nhưng mất Android Keystore key hoặc khác iOS Keychain accessibility; thiết kế **reauth/recovery** chứ không hardcode shared AES key. Phải test reinstall/restore/account switch trên target platforms.

### 15.10. Threat modeling cho adapter/plugin

Một SDK/plugin third-party có thể tự thu thập analytics, network telemetry hoặc truy cập quyền rộng hơn app cần. Kiểm source/provider reputation, permissions, data flows, update policy và supply chain; port adapter cho phép thay plugin nếu nó không còn đáp ứng privacy/security, nhưng không loại bỏ việc audit backend và distribution artifact.

### 15.11. Security gate không thể mock toàn bộ

Fake `ReportSyncPort` trả `Forbidden` cho B chỉ chứng minh use-case UI xử lý lỗi; **không chứng minh backend thật từ chối B**. Cần authenticated integration tests với A/B fixtures. Fake device permission denied không chứng minh iOS Info.plist/Android Manifest chính xác; phải kiểm trên thiết bị/hệ điều hành thật.

## 16. Hiệu năng và khả năng mở rộng của abstraction

### 16.1. Abstraction có chi phí nhưng thường không phải nút thắt chính

Chi phí gọi qua một interface thường nhỏ so với DB I/O, decode ảnh, network RTT, camera startup hoặc Core Location fix. Không bỏ DIP chỉ vì đoán dynamic dispatch chậm; đo profiler đúng môi trường. Rủi ro hiệu năng lớn hơn thường là **interface thiếu batch/stream semantics**.

### 16.2. Tránh N+1 storage calls

Một UI list 1.000 reports gọi `DraftStore.getDraft(id)` 1.000 lần có thể gây N+1 query/load overhead. Thêm `listSummaries(scope, pageCursor, limit)` hay query Flow/paging khi use case cần; giữ filter account ở SQL. **Không** xuất database cursor thô lên UI để né interface.

### 16.3. Large attachment: stream hoặc file handle

Một ảnh decoded RGBA 4000×3000 pixels xấp xỉ `4000×3000×4=48.000.000 bytes` (~48 MB decimal) cho một buffer; **8 ảnh** có thể chiếm ~384 MB nếu decode cùng lúc, chưa kể overhead/GPU. Nên thumbnail/downsample và upload bằng stream/file-based transfer, không `ByteArray`/Swift `Data` của mọi ảnh trong shared state.

### 16.4. Mô hình streaming có backpressure

`observeSamples(): Flow` và image/network progress streams cần chính sách buffer, conflation, completion, cancellation. Với UI chỉ cần % mới nhất, có thể drop intermediate progress; với audit events, bỏ mẫu là lỗi. Contract phải nêu **lossy vs lossless** để adapter không tự chọn buffer size tùy tiện.

### 16.5. Reuse HTTP clients/connections an toàn

Tạo new OkHttp/URLSession client mỗi request có thể làm mất connection reuse và tăng tài nguyên. Dùng shared transport được cấu hình đúng, **tách auth headers theo request/origin**, tránh global mutable `currentToken` không khóa. HTTP cache tùy policy, partition account và đừng cache signed URLs dài hạn.

### 16.6. Observation frequency và battery

Một `LocationTrackingPort` high-frequency tăng pin/CPU/permissions risk; nếu FieldNotes chỉ cần one-shot fix lúc Save, không mở continuous GPS stream vô hạn. Background scheduler với pending DB outbox tốt hơn polling 1 giây khi app nền; Android/iOS có constraints cụ thể, không hứa timing.

### 16.7. Scope của interface tránh startup overhead

Không khởi tạo camera, Core Location, Photos permission host hoặc heavy DB migration ở startup nếu user chưa vào feature — trừ khi startup workflow yêu cầu. Lazy initialize theo feature/lifecycle, nhưng đảm bảo các migration phải hoàn tất **trước khi** đọc schema mới. Measure TTMC thay vì chỉ đo splash display.

### 16.8. Chọn metrics theo layer

| Layer | Metric hợp lý |
| --- | --- |
| Storage | Transaction duration, conflict rate, DB size/page read, migration time. |
| Network | P50/P95 RTT, retries, payload bytes, timeout/outcome unknown, receipts. |
| Device | Time-to-photo, location fix latency/accuracy, permission cancel rate. |
| UI | Frame hitches, tappable latency, accessible focus order. |
| Background | Pending outbox age, verified ACK rate, OS scheduling delays. |
| End-to-end | Save-to-local committed latency, report ready and sync confirmed. |

Một P95 RTT cải thiện không chứng minh save-to-ACK cải thiện nếu backend finalization chậm. Ngược lại UI có thể mượt nhưng dữ liệu không bền; metrics phải có correctness assertions.

### 16.9. So sánh native và shared platform công bằng

Đo cùng user journey, dataset, OS build/device class, release-like builds, backend, network/thermal condition và N đủ. Flutter/RN/KMP có metrics riêng; tổng hợp business milestones nhưng báo device frame/native memory riêng. Không suy “một interface chung nhanh hơn” từ số dòng code giảm.

### 16.10. Memory leaks thường ở resource ownership

Activity Result launcher/CLLocationManager delegate/notification observer nếu giữ reference sau view disposal có thể leak Activity/UIViewController; streams không cancel tạo retained closures. Dùng leak detection/Memory Profiler/Instruments, test screen recreate/multiple scenes, đảm bảo `close/unregister` trên mọi terminal path.

## 17. Kiểm thử theo hợp đồng: fake, contract suite, integration và thiết bị thật

### 17.1. Ba mức bằng chứng

| Lớp | Test cái gì | Không chứng minh được |
| --- | --- | --- |
| Domain unit + fake | Validation, conflict policy, state transitions, retries, account generation | Room/Core Data transaction, actual HTTP/OS permissions. |
| Adapter contract/integration | DB persistence, HTTP status mappings, serialization, driver cancellation | Camera/GPS/Doze/Keychain trên device thật. |
| Device + staging end-to-end | Permission prompts, URI lifetime, OS lifecycle, background behavior, authenticated ACL | Mọi OEM/OS/user cohort ngoài mẫu đã thử. |

Các mức có thể bổ trợ, không thể dùng 100 unit fakes để tuyên bố đã kiểm toàn bộ Android/iOS.

### 17.2. Fake phải mô phỏng **ngữ nghĩa**, không chỉ trả dữ liệu cố định

Một `FakeDraftStore.saveAndQueue()` luôn trả `SavedLocally` dù `expectedRevision` sai sẽ khiến test bỏ qua tình huống conflict. Một fake đáng tin cần:

- DB logic in-memory có owner/workspace partition.
- Conditional revision, unique operation ID và same-payload policy.
- Atomic operation simulation hoặc fault injection trước commit.
- Faults disk-full/locked, cancel, restart simulation.
- Query/observe behavior trong session generation.

**Nhưng fake không bền qua OS kill thật**; test real database/restore là bắt buộc khi claim durability.

### 17.3. Kotlin contract test skeleton

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertIs
import kotlinx.coroutines.test.runTest

class DraftPortContractTest {
    @Test
    fun sameExpectedRevisionCannotOverwriteSilently() = runTest {
        val store: DraftStore = StrictInMemoryDraftStore()
        val scope = AccountScope("A", "W-1")
        val initial = Draft(
            id = "D-17",
            reportId = ReportId("R-101"),
            title = "Đầu ca",
            revision = 0
        )
        val first = store.saveAndQueue(
            scope, initial, expectedRevision = 0,
            operationId = OperationId("OP-17")
        )
        assertIs<SaveOutcome.SavedLocally>(first)
        val second = store.saveAndQueue(
            scope,
            initial.copy(title = "Sửa sau", revision = 0),
            expectedRevision = 0,
            operationId = OperationId("OP-18")
        )
        assertIs<SaveOutcome.RevisionConflict>(second)
        assertEquals(1L, store.getDraft(scope, "D-17")?.revision)
    }
}
~~~

**Đây là test mẫu chưa chạy**, cần `StrictInMemoryDraftStore` implementation và dependencies; giả định fake coi revision 0 là create-first và tạo revision 1. Nếu production không cho insert qua saveAndQueue, test phải có setup explicit insert; **không tự sửa contract để làm snippet pass**. Dùng cùng assertions với Room/iOS adapters sau điều chỉnh test harness.

### 17.4. Swift actor fake unit test skeleton

~~~swift
import XCTest

final class DraftAdapterTests: XCTestCase {
    func testRevisionConflict() async throws {
        let store = FakeDraftStore()
        let owner = AccountScope(accountId: "A", workspaceId: "W-1")
        let draft = DraftRecord(
            id: "D-17",
            reportId: "R-101",
            title: "Nháp",
            revision: 0
        )
        let revision = try await store.saveAndQueue(
            scope: owner, draft: draft,
            expectedRevision: 0, operationId: "OP-17"
        )
        XCTAssertEqual(revision, 1)

        do {
            _ = try await store.saveAndQueue(
                scope: owner, draft: draft,
                expectedRevision: 0, operationId: "OP-18"
            )
            XCTFail("Expected conflict")
        } catch SaveError.revisionConflict {
            // Expected.
        }
    }
}
~~~

Đây là test cho **fake in-memory**, không chứng minh SQLite/Core Data bền; Swift `catch` pattern và strict concurrency cần kiểm theo compiler thực. Dùng database-backed integration test để xác minh transaction/restore, không chỉ actor serialization.

### 17.5. Room/SQLite contract tests

Test trên database thật hoặc in-memory driver theo điều kiện:

~~~text
Given scope A/W-1 and D-17 rev5:
  saveAndQueue(expectedRev5, OP-17) -> rev6 + one outbox row.
  query B/W-2, same draft ID -> no row.
  force outbox insert exception -> draft revision stays rev5.
  concurrent expectedRev5 attempts -> at most one winner.
  close/reopen DB -> durable expected record, actual file-based test.
~~~

In-memory DB có thể kiểm transaction/SQL nhưng **không kiểm persistence across process death**; test on-disk DB và app restart riêng. Không làm `PRAGMA foreign_keys=OFF` trong test để né constraints mà production bật.

### 17.6. HTTP adapter contract tests

Với MockWebServer/Ktor MockEngine/custom local stub/URLProtocol theo stack, test:

1. Headers đúng host: `Authorization` chỉ cho backend, không storage host.
2. JSON encode/decode và path/query encoding.
3. `operationId` không đổi qua timeout/503/retry.
4. 200 có receipt đúng; 200 thiếu/mismatched receipt không ACK.
5. 401 → refresh once/single-flight hoặc reauth.
6. 403 → Forbidden, không retry vô hạn.
7. 409/412 → revision conflict.
8. 429 → bounded retry theo `Retry-After`.
9. Network lost after server commit → remote outcome unknown/reconcile.
10. HTTP redirect tới external origin không mang bearer token.

Fake HTTP mock không có quyền chứng minh real backend đã enforce report ACL; test staging server bằng A/B credentials giả riêng.

### 17.7. Device adapter contract tests

Trên emulator/simulator và thiết bị thật khi cần:

- Picker cancellation trả `UserCancelled`, không tạo empty attachment.
- Selected URI/Photos item copy xong có durable file hoặc lỗi rõ.
- Permission Denied/Restricted/ServicesOff/Approximate được map đúng.
- Location fix stale/invalid accuracy bị reject; manual fallback.
- Scene/Activity recreation không gọi callback hai lần.
- Stream sensor unregister sau cancel.
- Background task được hoãn mà outbox không mất.
- Keychain/Keystore missing/locked ⇒ reauth, không hardcoded fallback.

Tự động hóa OS permission text có thể khác ngôn ngữ/OEM, nên test app-visible outcomes và test lab evidence; **không cần hack platform permission prompts** để chứng minh adapter.

### 17.8. Inject fake clock và scheduler

~~~kotlin
interface Clock {
    fun nowEpochMillis(): Long
}

interface RetryDelay {
    suspend fun waitMillis(delayMillis: Long)
}

class FakeClock(var time: Long) : Clock {
    override fun nowEpochMillis(): Long = time
}
~~~

Với coroutine test scheduler/virtual time, kiểm retry/backoff mà không chờ thời gian thật. **Không test background OS scheduling deadline bằng virtual clock**: OS có quyền trì hoãn WorkManager/BGTasks, cần device evidence riêng.

### 17.9. Fault injection theo giai đoạn

| Điểm chèn lỗi | Expected |
| --- | --- |
| Trước DB transaction | Không thay revision/outbox. |
| Sau update draft nhưng trước insert outbox | Rollback tất cả, không SavedLocally. |
| Sau DB commit trước UI response | Reopen thấy draft/outbox, UI reconcile. |
| File copy giữa chừng | Dọn staged file; không attachment ready. |
| HTTP commit server xong trước response | Retry cùng operation ID, no duplicate effect. |
| Revoke permission khi picker callback pending | Không đọc không phép, trả typed outcome. |
| Logout A khi request in-flight | B không nhận dữ liệu/token A. |
| OS kill khi upload đã gửi bytes | Sau restart vẫn cần server receipt. |

### 17.10. Không xem test fakes tự động là contract compliance

Một mock generated từ interface sẽ compile dù method trả sai semantics; phải có **contract test suite tái dùng** chạy cùng postconditions với mỗi implementation. Nếu adapter mới không thể thỏa contract do OS khác biệt, **đổi contract có chủ đích** và cập nhật use cases/tests, không che bằng catch generic.

### 17.11. Test data độc lập để tránh false pass

Mỗi test reset fake/DB/staging operation ledger theo case; dùng IDs riêng hoặc teardown. Nếu test B dùng lại `OP-17` đã ACK trong test A, kết quả có thể phụ thuộc order. Đừng chạy parallel integration tests dùng cùng mutable tenant/report mà không isolation.

### 17.12. Coverage report cần status thực

~~~text
Test ID:
Contract/port:
Adapter implementation:
OS/device/app/backend build:
Fixture owner/operation:
Precondition:
Action:
Expected:
Actual:
Evidence: redacted trace/DB row/receipt/screenshots
Result: PASS / FAIL / NOT RUN / N/A
Limitations:
~~~

Test code được viết nhưng chưa chạy = **NOT RUN**. Mock-backed unit PASS không chứng minh OS permissions/Keystore/Keychain hoặc backend BOLA/ACL, cần phân lớp evidence chính xác.

## 18. Ma trận 80 ca IF01–IF80: contract, adapter và end-to-end

**Tất cả IF01–IF80 là ca kiểm thử đề xuất, chưa được thực thi.** Mỗi ca có fixture độc lập, trừ khi các bước của riêng ca mô tả một timeline; không cộng kết quả qua các ca. Khi chạy, ghi platform/OS build, adapter/library version, test fixture, expected/actual, evidence đã scrub và trạng thái `PASS/FAIL/NOT RUN/N/A`.

### 18.1. IF01–IF10: kiểm ranh giới và ngữ nghĩa

| ID | Trường hợp | Expected và bằng chứng |
| --- | --- | --- |
| **IF01** | `SaveDraftUseCase` import trực tiếp Android `Context`. | Architecture test FAIL: chuyển SDK dependency xuống adapter. |
| **IF02** | Kotlin commonMain import `android.net.Uri`. | Không thể coi module độc lập Android/iOS; đổi thành opaque ID. |
| **IF03** | `ReportSyncPort` trả raw `HttpResponse` lên domain. | Review boundary: domain cần typed business outcome/receipt. |
| **IF04** | PhotoPicker trả `null` cho cancel, denied và unavailable. | Contract thiếu trạng thái; thêm distinct outcome types. |
| **IF05** | `saveDraft()` trả success trước local commit. | Test durability semantics FAIL, UI không được báo đã lưu. |
| **IF06** | Upload 100% bytes nhưng backend chưa finalize. | Outbox chưa ACKED; UI phân biệt uploaded/pending. |
| **IF07** | `CurrentLocationPort` trả lat/lon 0,0 khi lỗi. | Không dùng sentinel tọa độ; lỗi typed outcome. |
| **IF08** | Domain muốn địa chỉ thủ công, adapter bắt xin precise GPS. | Interface/policy sai: manual fallback không cần quyền rộng. |
| **IF09** | Đổi Room→SQLite adapter trong test. | Cùng contract postconditions/revision/owner đạt. |
| **IF10** | Interface thêm tham số revision mà fake chưa hỗ trợ. | Compiler/contract suite báo breaking semantics, update có kiểm. |

### 18.2. IF11–IF20: local storage và giao dịch

| ID | Trường hợp | Expected và bằng chứng |
| --- | --- | --- |
| **IF11** | `D-17` revision 5, save expected5. | New revision6, một durable operation ID. |
| **IF12** | Hai save đồng thời expected5. | Một winner, một conflict hoặc policy tương đương rõ. |
| **IF13** | Outbox insert fail sau draft UPDATE. | Transaction rollback, không SavedLocally. |
| **IF14** | Local DB thiếu dung lượng khi save. | Typed storage failure, không false local success. |
| **IF15** | A/W-1 query D-17. | Đọc đúng record thuộc scope A/W-1. |
| **IF16** | B/W-2 query D-17 của A bằng ID. | Không thấy record, kể cả qua observe stream/cache. |
| **IF17** | Close/reopen persistent DB sau commit. | Draft/revision/outbox còn; fake RAM test không thay thế. |
| **IF18** | Migration schema thêm workspace scope. | Data mapping/ownership đúng, không destructive fallback. |
| **IF19** | Observe Flow khi screen bị dispose. | Collector cancel, không giữ Activity/Scene subscription. |
| **IF20** | Evict thumbnail cache. | Không xóa durable draft hay original attachment pending. |

### 18.3. IF21–IF30: file, credentials và restore

| ID | Trường hợp | Expected và bằng chứng |
| --- | --- | --- |
| **IF21** | Picker URI chỉ tạm, background upload sau process kill. | Có durable file copy/persisted grant hợp lệ hoặc reselect UX. |
| **IF22** | User cancel khi đang chọn ảnh. | Không tạo attachment record/file rỗng. |
| **IF23** | File copy fail giữa chừng. | Cleanup staged file, no ready attachment. |
| **IF24** | File MIME/size không phù hợp. | Validation error, không tin extension. |
| **IF25** | Attachment ID chứa path traversal. | Resolve qua authorized record/app-owned sandbox, reject unsafe path. |
| **IF26** | Android Keystore key bị mất sau restore. | Reauth/recovery, không hardcoded decrypt key. |
| **IF27** | iOS Keychain item chưa accessible khi device locked. | Deferred/reauth path theo policy, không đọc thô trong UI. |
| **IF28** | Token refresh R1→R2 đồng thời hai requests. | Single-flight/serialized rotation, không resurrect stale token. |
| **IF29** | Logout A rồi B login, credential local còn trong cache. | Không gửi A token trong request của B; sessions isolated. |
| **IF30** | Cloud master key được giấu trong secure store client. | Kiến trúc FAIL; master secret server-only. |

### 18.4. IF31–IF40: HTTP, auth và idempotency

| ID | Trường hợp | Expected và bằng chứng |
| --- | --- | --- |
| **IF31** | HTTP 200 chứa valid receipt OP-17. | Map Accepted, check operationId/revision, mark ACKED. |
| **IF32** | HTTP 200 body thiếu/mismatched receipt. | Protocol error, không ACK. |
| **IF33** | HTTP 401 với refresh token còn hợp lệ. | Một controlled refresh, retry có owner check. |
| **IF34** | HTTP 401 khi session revoked. | AUTH_REQUIRED, không retry vĩnh viễn. |
| **IF35** | HTTP 403 khi B submit R-101. | Forbidden; server ACL denial được test độc lập. |
| **IF36** | HTTP 409/412 revision conflict. | Typed conflict, không overwrite hay retry blind. |
| **IF37** | HTTP 429 có Retry-After. | Bounded backoff theo policy, không spam. |
| **IF38** | Server commits OP-17 nhưng response lost. | OutcomeUnknown; retry same OP-17, one business effect. |
| **IF39** | HTTP redirect sang third-party host. | Không forward FieldNotes bearer token. |
| **IF40** | Storage signed URL upload expired. | Xin capability mới sau auth, không dùng admin key. |

### 18.5. IF41–IF50: Android/iOS device APIs

| ID | Trường hợp | Expected và bằng chứng |
| --- | --- | --- |
| **IF41** | Android Photo Picker returns URI. | Local durable handle hoặc explicit error, không raw URI ở common domain. |
| **IF42** | Android partial-media grant revoked trong Settings. | Device adapter detect, fallback/reselect, không crash. |
| **IF43** | iOS PhotosPicker user cancels. | Typed Cancelled, không gọi save/upload. |
| **IF44** | iOS Photos limited access thay đổi khi app background. | Check actual access, no stale entitlement. |
| **IF45** | Android location permission denied. | PermissionDenied, manual pin fallback theo product policy. |
| **IF46** | iOS Core Location reduced accuracy. | Fix accuracy/time được cung cấp và validate theo use case. |
| **IF47** | Location services off dù permission granted. | ServicesOff, không return (0,0). |
| **IF48** | Location returns stale/negative-accuracy/NaN fix. | Reject invalid fix/typed error, không gửi lên backend. |
| **IF49** | Motion stream collector cancelled. | Unregister listener, no background battery leak. |
| **IF50** | Push provider accepted nhưng system denied display. | Không claim user saw notification; inbox/deep link vẫn kiểm ACL. |

### 18.6. IF51–IF60: race, cancellation và background

| ID | Trường hợp | Expected và bằng chứng |
| --- | --- | --- |
| **IF51** | HTTP response A đến sau B login. | Stale ticket discarded, B screen không hiện A report. |
| **IF52** | Callback photo picker A về sau B session. | Không tạo B attachment từ A picker result. |
| **IF53** | Android Activity recreate khi picker đang mở. | One result, lifecycle host hợp lệ, không duplicate continuation. |
| **IF54** | iOS Scene A đóng nhưng async operation còn. | Cancel/dispose đúng, không update Scene B sai owner. |
| **IF55** | Kotlin coroutine cancel trong HTTP adapter. | `CancellationException` propagated, không map thành Offline. |
| **IF56** | Swift Task cancelled sau server POST sent. | Không tin server rollback; reconcile same operation ID. |
| **IF57** | OS kill sau local commit trước UI confirmation. | On restart, DB/outbox bền và không duplicate. |
| **IF58** | WorkManager job pending khi B login. | A work không dùng B token, AUTH_REQUIRED/retention đúng. |
| **IF59** | BGTask/WorkManager bị OS hoãn. | Durable PENDING, không assert fixed execution deadline. |
| **IF60** | Two workers concurrently pick same OP-17. | DB lease/unique key và server idempotency ngăn duplicate effect. |

### 18.7. IF61–IF70: chia sẻ mã và bridge

| ID | Trường hợp | Expected và bằng chứng |
| --- | --- | --- |
| **IF61** | KMP commonMain interface không import Android/iOS SDK. | Build target Android/iOS hoặc gap được nêu rõ. |
| **IF62** | KMP `Flow` exposed sang Swift và screen deinit. | Subscription dispose/cancel, no retained UI leak. |
| **IF63** | `expect/actual` hoặc DI swapped Android adapter. | Same contract tested; no hidden global service locator. |
| **IF64** | iOS Swift adapter actor có async reentrancy. | DB transaction vẫn atomic; actor alone không đủ. |
| **IF65** | Flutter `EvidencePicker` native plugin user cancel. | Dart typed union correct, no empty attachment. |
| **IF66** | Flutter background isolate tries showing picker UI. | UI-only action rejected/deferred, no silent permission popup. |
| **IF67** | RN bridge receives 64-bit revision beyond JS safe integer. | String/compatible serialization giữ precision. |
| **IF68** | RN app suspended khi JS timer sync pending. | Durable native outbox policy, no reliance on infinite timer. |
| **IF69** | Plugin upgraded on new iOS/Android SDK. | Native device tests for URI/permission/background, not just common tests. |
| **IF70** | Native Kotlin and Swift implement same API contract. | Business-level results agree; platform-specific errors mapped properly. |

### 18.8. IF71–IF80: security, performance và release

| ID | Trường hợp | Expected và bằng chứng |
| --- | --- | --- |
| **IF71** | B knows A's report ID and calls backend. | Server denies by token/tenant/report ACL independent client. |
| **IF72** | Local cache returns report A to B. | Partition/invalidate; privacy blocker until fixed. |
| **IF73** | HTTP logs signed URLs and bearer token on 503. | Redaction FAIL; scrub all error/success paths. |
| **IF74** | Upload 25 MB via in-memory `ByteArray`. | Memory/profile and streaming design review; no main-thread OOM. |
| **IF75** | N+1 DB reads for a large list. | Paged/batched query with owner scope; measure latency. |
| **IF76** | Debug build fast but release-like build fails native plugin. | Test actual distributable on device; debug PASS insufficient. |
| **IF77** | Fake save always success while disk is full on device. | Contract divergence; adapter device/storage failure tests required. |
| **IF78** | OS restore loses secure key while DB draft exists. | Reauth/recovery policy, preserve owner/data according to retention. |
| **IF79** | Only unit fake tests PASS, no backend ACL/device tests. | Mark missing layers NOT RUN, no full compatibility claim. |
| **IF80** | Final candidate Android/iOS contract + E2E suite. | Review evidence, P0 blockers, owner, residual risks, release decision. |

### 18.9. Mẫu evidence IF38: remote outcome unknown

~~~text
Case: IF38
Layer: staging backend integration, authorized test account A
Precondition: operation OP-17 for A/W-1/R-101, pending locally
Server setup: commit OP-17 and receipt REC-17, drop first response
Action: client observes timeout then retries SAME OP-17
Expected: server ledger has exactly one logical effect;
          client gets receipt REC-17 and marks ACKED once;
          no OP-18 generated, no wrong-account request.
Actual: [fill after execution]
Evidence: redacted request IDs + server ledger assertions
Status: PASS / FAIL / NOT RUN
~~~

### 18.10. Các lớp được đánh giá độc lập

~~~text
LAYER 1: Domain model and use-case tests
LAYER 2: Fake contract conformance
LAYER 3: Actual Android database and HTTP adapters
LAYER 4: Actual iOS database and HTTP adapters
LAYER 5: Android camera/picker/location/background on device
LAYER 6: iOS Photos/Keychain/Core Location/BGTask on device
LAYER 7: Staging backend auth, ACL, receipt and idempotency
LAYER 8: Release-like artifacts, privacy and performance
~~~

Đánh **NOT RUN** nếu chưa có evidence một lớp; không suy rằng tất cả 80 ca PASS vì đoạn code/interface đã được viết. Khi test không áp dụng, ghi lý do N/A kèm platform/feature scope. Kết quả của một fake không được copy sang adapter khác như Actual.

## 19. Bài thực hành FieldNotes: thiết kế, thay adapter và bảo vệ dữ liệu

### 19.1. Đề bài và fixture học tập

Hãy thiết kế một `ReportFeature` chạy trên Android và iOS. UI dùng chung semantics (không nhất thiết chung code), storage đảm bảo local draft, network gọi backend có xác thực, device APIs cung cấp ảnh và location theo hành động người dùng. Hai platform có thể dùng **Room + Retrofit/Ktor + Android Photo Picker** và **SQLite/Core Data + URLSession + PhotosPicker/Core Location**; các adapter phải thỏa cùng business postconditions.

| Dữ liệu giả | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Tenant | `T-1` | Test-only, không có dữ liệu thật. |
| Account A | `user-A` | Workspace `W-1`, có quyền R-101. |
| Account B | `user-B` | Workspace `W-2`, có quyền R-202, **không** R-101. |
| Report | `R-101` | Báo cáo hiện trường của A. |
| Draft | `D-17`, revision 5 | Thuộc A/W-1, title “Kiểm tra máy bơm”. |
| Op ID được đặt trước | `OP-17` | Một lần save/sync logical của A/R-101. |
| Op ID riêng cho cạnh tranh | `OP-18` | Một lệnh khác; không dùng khi retry OP-17. |
| Backend receipt | `REC-17` | Chỉ xuất hiện sau server commit. |
| Attachment | `IMG-17`, 2.000.000 bytes | Ảnh giả `image/jpeg`, không ảnh người thật. |
| Local data | File/draft được cấu hình theo scenario | Không mặc định file picker URI sống qua reboot. |
| Session ticket A | Generation `G4` | Trước logout. |
| Session ticket B | Generation `G5` | Sau account switch. |
| Location fix | Lat 10,123°, lon 106,543°, accuracy 18 m | Fix giả, không phải tọa độ người dùng. |
| Location fix timestamp | `2030-01-01T10:00:00Z` | Đồng hồ giả cho bài toán. |
| Current fake time | `2030-01-01T10:00:40Z` | +40 giây. |
| Max fix age | 30 giây | Chính sách freshness giả. |
| Base retry delay | 2 giây | Nhân đôi, cap 16 giây, không jitter cho bài tập số học. |

**Quy tắc:** Các phần A–M **độc lập**, trừ timeline ghi riêng trong từng phần. Trạng thái ban đầu là `D-17 revision 5`, **outbox chưa có OP-17**, trừ các phần E, F, K được nêu rõ seed OP-17 đã PENDING. Không tự cộng số revisions/operations giữa các phần. Không dùng credential/API key thật.

### 19.2. Phần A — Vẽ ports/adapters và dependency graph

Yêu cầu mô tả `DraftStore`, `ReportSyncPort`, `PhotoPickerPort`, `CurrentLocationPort` và `BackgroundSyncScheduler`, ghi:

1. Module chứa interface.
2. Caller nào được dùng.
3. Android adapter và iOS adapter.
4. Input/output typed, ai sở hữu lifecycle/tài nguyên.
5. Chỗ backend thực thi account/report ACL.

Vẽ dependency graph sao cho common domain không import `android.net.Uri` hoặc `CLLocation`, và API thiết bị không xuất raw SDK objects lên use case.

### 19.3. Phần B — Hai lệnh ghi cạnh tranh

Fixture B riêng:

~~~text
Start: D-17 revision 5, owner A/W-1.
Screen S1 prepares title "Máy bơm A", expectedRevision 5, OP-17.
Screen S2 prepares title "Máy bơm B", expectedRevision 5, OP-18.
Both call saveAndQueue concurrently.
~~~

Yêu cầu: chỉ ra số successful writes hợp lệ, revision sau cùng, số outbox operations nếu contract atomic, và outcome của caller thua. Thiết kế SQL conditional update/transaction để không có lost update.

### 19.4. Phần C — Local transaction thất bại

Fixture C reset về revision 5, chưa có OP-17:

~~~text
C0: BEGIN transaction.
C1: conditional draft UPDATE would raise revision 5 -> 6.
C2: INSERT outbox OP-17 fails due to storage/unique constraint.
C3: transaction exits via error/rollback.
~~~

Yêu cầu nêu revision persisted, số outbox rows và điều UI được phép hiển thị. Nếu file staging từ picker đã được copy ngoài DB, nêu recovery/cleanup orphan riêng.

### 19.5. Phần D — Picker, file staging và cancellation

Ba case D độc lập:

~~~text
D1: Android user cancels Photo Picker.
D2: iOS user selects IMG-17, then load/copy fails halfway.
D3: Android picker returns URI; app stores only URI in OP-17,
    OS later revokes grant before background worker starts.
~~~

Yêu cầu map `PhotoPickOutcome`, local DB/file state và UX reselect/fallback. Lưu ý cancel không phải permission denied; URI handle không tự có lifetime vô hạn.

### 19.6. Phần E — Network timeout sau server commit

Fixture E độc lập **đã seed `OP-17 PENDING`** cho A/W-1/R-101 và D-17 revision 6:

~~~text
E0: server receives POST OP-17 with valid token for A.
E1: server validates A owns R-101 and commits exactly one effect.
E2: server creates receipt REC-17.
E3: network drops response; client sees timeout.
E4: worker retries the SAME OP-17 after bounded backoff.
~~~

Yêu cầu giải thích `OutcomeUnknown`, số business effects mong đợi, server idempotency, local ACK rule và tại sao không tự tạo `OP-18` để “thử lại”.

### 19.7. Phần F — Callback A đến sau B login

Fixture F độc lập seed `OP-17 PENDING` cho A, nhưng chưa gửi:

~~~text
F0: A/G4 requests R-101 and picker P-17.
F1: A logs out, session ticket G4 becomes stale.
F2: B/W-2 logs in, generation G5; B opens R-202.
F3: HTTP response R-101 and photo picker callback P-17 arrive.
F4: background worker discovers old OP-17.
~~~

Yêu cầu: xác định request/callback nào được phép áp vào màn hình B, worker có được dùng token B không, A draft retention policy ra sao và backend phải từ chối yêu cầu B cho R-101 ở đâu. Tách client scope guard với server ACL.

### 19.8. Phần G — Kiểm fix location với đơn vị rõ

Fixture G dùng đồng hồ giả và policy:

~~~text
fix: (latitude=10.123 degrees, longitude=106.543 degrees)
accuracy = 18 meters
fix timestamp = 10:00:00 UTC
now = 10:00:40 UTC
max permitted fix age = 30 seconds
optional precise requirement: accuracy <= 10 meters
~~~

Yêu cầu: tính age, quyết định fix có hợp lệ theo freshness không, và nếu một hành động riêng yêu cầu accuracy tối đa 10 m thì fix đạt không. Khi thiếu precision, đưa ra alternative theo UX mà không tự yêu cầu background/Always permission.

### 19.9. Phần H — Mapping HTTP errors

Trong từng test case **độc lập**, backend mock trả:

~~~text
H1: 401 + valid session refresh route.
H2: 403 for authenticated B requesting R-101.
H3: 409 with server revision=7, local expectedRevision=5.
H4: 429 with valid Retry-After=8 seconds.
H5: 200 with missing receiptId field.
H6: timeout after request bytes transmitted.
~~~

Yêu cầu map typed `SyncResult`/errors, retry policy, trạng thái outbox và UI. Không dùng một generic “network failure, retry immediately” cho tất cả.

### 19.10. Phần I — Chọn `expect/actual` hay DI cho KMP

Yêu cầu thiết kế commonMain cho `SaveDraftUseCase` và `ReportSyncPort`, rồi lựa chọn cách kết nối:

~~~text
Android: Room + Ktor/Retrofit + Android Photo Picker.
iOS: SQLite/Core Data + URLSession + PhotosPicker/Core Location.
Test: strict fake store + scripted HTTP + fake location.
~~~

Nêu nơi khởi tạo dependencies, code nào được chia sẻ, code nào native; vì sao không để `Activity`/`UIViewController` trong KMP global singleton; hạn chế của Swift Flow bridging/cancellation.

### 19.11. Phần J — Flutter/React Native bridge errors

Hai scenario:

- J1: Flutter native picker trả một `PlatformException` cho user cancel; Dart code đang hiển thị “Có lỗi camera nghiêm trọng”.
- J2: RN bridge gửi revision 9.007.199.254.740.993 (lớn hơn `Number.MAX_SAFE_INTEGER=9.007.199.254.740.991`) dưới kiểu JS `number`.

Yêu cầu sửa semantics `cancelled` vs `unavailable`, và serialization revision thành string/protocol type để không mất precision. Nêu test bridge Android/iOS thực.

### 19.12. Phần K — Background scheduler không bảo đảm chạy ngay

Fixture K độc lập seed `OP-17 PENDING`, app background và OS policy hoãn job:

~~~text
K0: local DB contains D-17 revision 6 and OP-17 PENDING.
K1: app backgrounds with network available.
K2: OS defers WorkManager/BGTask for a while.
K3: user foregrounds/restarts, then worker gets an allowed slot.
K4: backend gives verified receipt REC-17.
~~~

Yêu cầu phân biệt result `requestSync()` với hoàn thành công việc, trạng thái người dùng thấy tại K2/K4 và cần test nào dùng fake scheduler vs device thật. Không tự đặt deadline đúng một phút nếu OS không hứa.

### 19.13. Phần L — Ảnh lớn và ngân sách RAM

Một scenario độc lập có **8 ảnh** kích thước **4000×3000 pixels**, mỗi pixel sau decode ở mô hình đơn giản chiếm **4 bytes**.

~~~text
One decoded buffer = width × height × bytesPerPixel.
Eight decoded buffers = 8 × one decoded buffer.
Use decimal MB (1 MB = 1,000,000 bytes) in this exercise.
~~~

Yêu cầu tính mức RAM tối thiểu chỉ riêng các buffers, giải thích vì sao JPEG file 2 MB không đồng nghĩa decoded RAM 2 MB, và đề xuất `AttachmentFileStore`/streaming/downsampling thay vì trả `ByteArray` lớn qua shared domain.

### 19.14. Phần M — Hồ sơ quyết định interface có thể phát hành

Soạn một `report` dạng:

~~~text
ID: FIELDNOTES-PORT-CONTRACT-REVIEW
Platform/builds: Android ... / iOS ...
Domain interfaces and owners:
Local save+outbox postconditions:
Database adapters and migration evidence:
Network transport, auth, idempotency and receipts:
Photo picker/device permission adapters:
Session switch/cancellation/process death:
Flutter/RN/KMP bridge, if applicable:
Privacy and secret-management review:
IF01–IF80 status PASS / FAIL / NOT RUN / N/A:
Outstanding adapter/OS/staging tests:
Decision: GO / LIMITED GO / NO-GO
Owners and residual risks:
~~~

Không điền PASS cho Room/Core Data/URLSession/OS permission chỉ vì example code trong bài trông hợp lý. Nếu chỉ có fake unit test, chỉ tầng fake có thể PASS sau khi thực chạy; những tầng khác NOT RUN.

## 20. Tự đối chiếu bài thực hành và cách chấm hợp đồng

### 20.1. Đáp án A — Graph và ownership

Use cases `SaveDraftUseCase`, `AttachEvidenceUseCase`, `SyncPendingUseCase` **phụ thuộc ports** `DraftStore`, `PhotoPickerPort`, `ReportSyncPort`, `CurrentLocationPort` và scheduler. Android: Room/ContentResolver/Photo Picker/WorkManager + HTTP adapter. iOS: SQLite/Core Data/PhotosPicker/Core Location/BGTask/URLSession adapters. Common domain chỉ giữ IDs, revisions, local/remote outcomes. **Backend** xác minh user token/tenant/report ACL và receipt; UI không phải nguồn phân quyền. Picker là screen scope, database có thể app scope, session-dependent repository là account scope.

### 20.2. Đáp án B — Concurrency revision

Từ revision 5, hai writes `expectedRevision=5` **không thể cùng thành công** nếu contract dùng conditional update đúng. Một winner tạo **revision 6** và **một outbox operation** (OP-17 *hoặc* OP-18 tùy lịch), caller còn lại nhận `RevisionConflict(expected=5,current=6)`. Kết quả nào thắng không xác định nếu scheduler không ràng buộc thứ tự; chỉ các bất biến mới cần đúng. Không có trường hợp revision 7 từ việc cả hai silently overwrite khi policy là optimistic concurrency.

### 20.3. Đáp án C — Transaction rollback

Outbox insert fail ⇒ transaction rollback, **revision persisted vẫn là 5, outbox có 0 row mới**; UI không được hiển thị `SavedLocally` hay “Đã lưu”. Exception có thể map sang storage full/constraint/conflict theo nguyên nhân. Nếu file IMG-17 đã staged trước DB transaction, file đó là **orphan có thể cần cleanup/reconcile**; file+database không tự atomic.

### 20.4. Đáp án D — Picker và grants

- **D1:** `UserCancelled`; không thêm attachment/outbox, không tự ghi permission denied.
- **D2:** File copy giữa chừng thất bại ⇒ `TemporarilyUnavailable`/typed staging error theo contract, xóa partial staged bytes, không đánh IMG-17 ready.
- **D3:** Một raw content URI có thể hết grant khi worker chạy ⇒ không đọc trái quyền, yêu cầu chọn lại hoặc dùng persisted grant/app-owned durable copy đã tạo hợp lệ. Không dùng arbitrary filesystem path để bypass.

### 20.5. Đáp án E — Unknown remote outcome

Timeout sau server commit chỉ cho biết **response không tới**, không cho kết luận POST chưa xử lý. Client giữ OP-17, retry/reconcile **cùng idempotency key và payload**, backend trả `REC-17` cho cùng một logical effect. Mong đợi **một business effect** và local `ACKED` sau receipt verified; **OP-18 không được tạo chỉ vì timeout**. Backend cần unique constraint/idempotency ledger có kiểm account/report/payload.

### 20.6. Đáp án F — Session generation

`G4` của A đã stale nên **không** áp HTTP response R-101 hoặc picker callback P-17 vào màn hình B/G5; bỏ/cleanup resources theo policy. Worker OP-17 thuộc A **không được dùng B token**. Có thể giữ A draft được bảo vệ hoặc purge theo retention policy, không gán sang B. Backend phải từ chối token B khi request R-101 dù B biết report ID; client owner guard là bổ trợ, không thay ACL.

### 20.7. Đáp án G — Location age/accuracy

\(10{:}00{:}40 - 10{:}00{:}00=40\) giây; **40 s > 30 s**, nên fix **stale** theo yêu cầu freshness, dù lat/lon hợp lệ. Nếu nghiệp vụ yêu cầu độ chính xác tối đa 10 m, **18 m > 10 m**, cũng không đạt. Không chuyển lỗi thành tọa độ (0,0). Có thể request fix mới sau user action, cho chọn pin/nhập địa chỉ nếu policy cho phép, và giải thích thiếu độ chính xác; không tự xin Always/background.

### 20.8. Đáp án H — HTTP mapping

| Mock response | Hướng xử lý |
| --- | --- |
| H1: 401 | Single-flight token refresh theo session nếu có quyền; nếu thất bại, `Unauthenticated/AUTH_REQUIRED`. |
| H2: 403 B→R-101 | `Forbidden`, không retry; server ACL deny, no data leaked. |
| H3: 409 rev7 vs expected5 | `Conflict(7)`, merge/reload/user decision; không auto overwrite. |
| H4: 429 Retry-After 8s | `RetryLater` và bounded delay **tối thiểu theo contract**; kiểm retry budget. |
| H5: 200 thiếu receiptId | Protocol error/unknown finalization; **không ACKED**. |
| H6: timeout after send | `OutcomeUnknown`; reconcile same operationId, không tạo operation mới. |

Các ca độc lập, không áp kết quả refresh H1 lên H2 hoặc giả H6 luôn thành công; HTTP status có nghĩa theo backend contract.

### 20.9. Đáp án I — KMP và DI

Một thiết kế phù hợp là `commonMain` chứa domain types, use cases, `DraftStore/ReportSyncPort/PhotoPickerPort/CurrentLocationPort`. Android composition root inject Room/Ktor/ActivityResult/Location; iOS inject SQLite/Core Data/URLSession/PhotosPicker/Core Location. `commonTest` dùng strict fake và scripted outcomes; platform integration tests dùng API thật. `expect/actual` có thể dùng cho hằng/primitive platform factory khi hữu ích nhưng không cần thay tất cả interface + constructor injection. Swift `Flow` bridging phải xử lý subscription lifetime/cancellation và main actor. UI presentation host là scene/Activity scoped, không KMP singleton.

### 20.10. Đáp án J — Bridge serialization

**J1:** User cancel là một `cancelled` result, không phải crash/camera unavailable; native module mapping `PlatformException` phải dựa error code/contract được định nghĩa, không đoán theo message string. **J2:** JS `Number` không biểu diễn chính xác mọi nguyên 64 bit vượt `2^{53}-1`; giá trị 9.007.199.254.740.993 có thể bị làm tròn. Chuyển revision/ID qua bridge dưới **decimal string** rồi parse/compare bằng type hỗ trợ BigInt/64-bit tại boundary, test round trip Android/iOS.

### 20.11. Đáp án K — Background scheduling

`requestSync()` chỉ yêu cầu OS lập lịch, **không trả ACK nghiệp vụ**. K2 UI còn `LOCAL_SAVED/PENDING_SYNC`; khi K4 nhận verified `REC-17` và local DB ghi receipt, mới `ACKED`. Unit fake scheduler kiểm state transitions và idempotency; thiết bị Android/iOS thật kiểm behavior khi background, battery saver và relaunch. OS không bắt buộc chạy đúng một thời điểm do app định.

### 20.12. Đáp án L — Decoded RAM

Một ảnh: \(4000\times3000\times4=48\,000\,000\) bytes = **48 MB thập phân**. Tám ảnh: \(8\times48=384\) MB thập phân chỉ cho decoded buffers; native/GPU copies, caches và metadata có thể làm tổng lớn hơn. JPEG 2 MB là **kích thước compressed trên đĩa**, không phải RGBA decoded memory. Dùng downsampling/thumbnails, file-based streaming và opaque attachment IDs, không giữ tám image buffers trong shared view state.

### 20.13. Đáp án M — Evidence và quyết định

Hồ sơ phải tách unit fake, storage adapter, HTTP adapter, OS device APIs và backend staging. Không có Actual thì **NOT RUN**, không đánh GO dựa trên snippet/expected. Với lỗi mất D-17, rò R-101 cho B, gửi duplicate attachment hoặc dùng token B cho job A, coi là **blocker cần sửa trước tuyên bố hỗ trợ**. Với hạn chế device API ít gặp, có thể `LIMITED GO` nếu có fallback/owner/risk approval và không làm sai dữ liệu/quyền.

### 20.14. Mười câu hỏi mở rộng

1. Tại sao một `DatabasePort` expose `SQLiteCursor` lại gây coupling?
2. Nếu file staging thành công nhưng DB transaction rollback, cleanup ở đâu?
3. Nếu user A logout ngay khi URL upload còn TTL, liệu URL có lập tức hết hiệu lực?
4. Một Swift actor có luôn bảo đảm local DB transaction không bị race khi chứa `await` không?
5. Tại sao fake HTTP Accepted không chứng minh server ACL?
6. Nếu KMP `Flow` vào SwiftUI, ai chịu trách nhiệm dispose collector?
7. Làm sao kiểm `POST` timeout sau send không tạo hai business effects?
8. Nếu Android OS có permission limited, vì sao Boolean `hasAccess` không đủ?
9. Vì sao report ID không được dùng làm raw file path hoặc chứng cứ auth?
10. Có cần chia sẻ camera picker UI giữa Android/iOS để được xem là “chia sẻ mã” không?

### 20.15. Rubric chấm bài

| Tiêu chí | Mức đạt |
| --- | --- |
| Boundary | Domain không phụ thuộc SDK, adapter mapping rõ. |
| Correctness | Local commit/revision/outbox/receipt semantics và retries đúng. |
| Security | Account isolation, backend ACL, token/URI/secret policy. |
| Concurrency | Cancel/late callback/session generations được xử lý. |
| Portability | Android/iOS implementation paths và bridge limits cụ thể. |
| Testability | Fake, contract, integration và device test layers tách bạch. |
| Evidence | Expected khác Actual; không claim run nếu chưa chạy. |

Một bài có class diagram đẹp nhưng thiếu transaction/idempotency hoặc cross-account guard **chưa đạt** tiêu chí thiết kế interface an toàn cho ứng dụng offline-first.

## 21. Checklist nghiệm thu, thay adapter và runbook khi contract bị phá

### 21.1. Checklist kiến trúc trước khi chia sẻ mã

- [ ] Mỗi use case chỉ phụ thuộc contracts nó cần, không import SDK/platform objects.
- [ ] Các ports ở domain/application module, adapters ở Android/iOS/infrastructure modules.
- [ ] `DraftStore`, `ReportSyncPort`, `PhotoPickerPort`, `CurrentLocationPort` có business postconditions.
- [ ] Không tạo một `PlatformManager` quá rộng hoặc generic SQL/HTTP interface cho toàn domain.
- [ ] Account/workspace ownership, data units, revision và operation ID được định nghĩa rõ.
- [ ] Domain DTO không chứa Android `Context/Uri`, `NSManagedObject/CLLocation` hoặc HTTP response thô.
- [ ] Version/API availability và SDK feature limitations được map ở adapter.
- [ ] Nếu dùng KMP, commonMain xây được trên Android+iOS targets; Flow/Swift bridge có lifecycle plan.
- [ ] Nếu không dùng KMP, Kotlin/Swift native implementations có cùng business contract và tests.
- [ ] Quyết định Flutter/RN/KMP/native có lý do về team, feature, maintenance và device needs.

### 21.2. Checklist storage

- [ ] `saveAndQueue` trả success **sau local durable commit**, không trước.
- [ ] Transaction lưu draft revision + outbox cùng thành công hoặc cùng rollback.
- [ ] Concurrent expectedRevision checks không tạo lost update.
- [ ] Duplicate operation ID có same-payload idempotency policy, không silent overwrite.
- [ ] Query/list/observe luôn có account/tenant/workspace filter.
- [ ] Cached A report không hiện dưới session B sau logout/login.
- [ ] Database migration có fixture old schema và readback/rollback/recovery plan.
- [ ] Disk-full/corrupt/locked errors được map typed; không tự xóa data quan trọng.
- [ ] Attachment file staging có byte count, file ownership, cleanup orphan, durability.
- [ ] Secure token store khác local data store và cache, có rotation/key-loss policy.
- [ ] Cache eviction không xóa draft/original attachment chưa đồng bộ.
- [ ] Observer/connection/transaction được dispose theo scope; no leaked Activity/Scene.

### 21.3. Checklist network

- [ ] Domain không biết Retrofit `Call`, Ktor `HttpResponse`, URLSessionTask.
- [ ] DTO mapping và API status codes được kiểm theo backend contract/version.
- [ ] 200 thiếu receipt không tự trở thành `ACKED`.
- [ ] HTTP timeout sau send được xem **remote outcome unknown**, retry same operationId.
- [ ] 401/403/409/412/429/5xx có chính sách riêng, bounded retry.
- [ ] Token refresh có single-flight/rotation và session generation guard.
- [ ] Authorization headers chỉ đến approved backend origin qua TLS.
- [ ] Không forward bearer token sang storage signed URL domain/redirect.
- [ ] Signed URLs short-lived scoped; không log/persist dài; finalize kiểm object và ACL.
- [ ] Backend kiểm issuer/audience/expiry/tenant/report ACL, không tin client `accountId`.
- [ ] API staging integration test chứng minh B không sửa R-101 của A.
- [ ] HTTP client errors, full URLs/tokens/PII được redacted trong logs.

### 21.4. Checklist device APIs

- [ ] Picker `Picked/UserCancelled/AccessDenied/Unavailable` phân biệt rõ.
- [ ] Permission chỉ xin sau user action, có rationale và fallback.
- [ ] Android Photo Picker/ContentResolver URI lifetime được test sau process death.
- [ ] iOS PhotosPicker transferability/limited access được test trên target device.
- [ ] Camera capture và file picker là capabilities khác khi permission/lifecycle khác.
- [ ] CurrentLocation fix có lat/lon range, accuracy units và timestamp freshness.
- [ ] Denied/ServicesOff/NoFix/TimedOut/ReducedAccuracy không thành lat/lon 0,0.
- [ ] Continuous sensors unsubscribe khi cancel, không dùng background nếu không cần.
- [ ] Notification provider acceptance không giả là system/user delivery.
- [ ] App/Scene/Activity UI adapter không bị giữ trong application singleton.
- [ ] OS Settings revoke/one-time permissions/callback after cancellation có recovery.
- [ ] Accessibility/large text/VoiceOver/TalkBack trên flow lỗi và fallback.

### 21.5. Checklist concurrency và offline

- [ ] Session ticket/generation tạo trước async và recheck trước áp UI state.
- [ ] Late callback A không được cập nhật B view/cache/outbox.
- [ ] Coroutine/Task cancellation không bị map thành network failure và retry vô hạn.
- [ ] Cancel HTTP after send không được coi remote side effect chưa xảy ra.
- [ ] Outbox durable sau app/process kill; user action không phụ thuộc UI scope.
- [ ] WorkManager/BGTask chỉ schedule, không đồng nghĩa server ACK hoặc deadline.
- [ ] Job OP-17 của A không được chạy với credential B.
- [ ] Backend idempotency ledger/unique keys ngăn duplicate effects.
- [ ] Lease/attempt states có retry/recovery nếu worker chết.
- [ ] Conflict là business resolution, không blind repeat.
- [ ] Background upload có durable file handle, không temporary UI picker object.
- [ ] Hủy/đóng stream giải phóng listeners, delegates và native file descriptors.

### 21.6. Checklist test và phát hành

- [ ] Unit tests cho validation, state reducer, conflict và retry dùng fake clock/ports.
- [ ] Fake implements same error/transaction semantics, không always-success mock.
- [ ] Room/SQLite/Core Data/SwiftData adapter tests có data owner/transaction/migration.
- [ ] HTTP adapter tests có malformed receipt, auth/error mapping và lost ACK.
- [ ] Android/iOS device tests cho permission, picker, location, Keychain/Keystore và lifecycle.
- [ ] Backend staging test authenticated A/B ACL, receipt, idempotency, signed URL policy.
- [ ] Flutter/RN bridge round-trip and error/large integer tests khi áp dụng.
- [ ] Release-like APK/AAB/IPA được test, không chỉ debug build.
- [ ] IF01–IF80 có Expected/Actual/evidence/status thực, các lớp chưa chạy = NOT RUN.
- [ ] P0 data loss/cross-account leak/duplicate business effects không còn mở.
- [ ] Có release owner, rollback/feature mitigation và telemetry không lộ secret.

### 21.7. Runbook: mất nháp sau đổi adapter storage

~~~text
1. Stop the rollout/adapter switch for affected cohort.
2. Record app version, OS build, old/new schema, user fixture type.
3. Preserve sanitized DB/file evidence without dumping sensitive content.
4. Compare old adapter and new adapter local transaction semantics.
5. Inspect migration, account scope, revision and outbox invariants.
6. Check file staging and secure key restore, not just DB rows.
7. Reproduce with file-backed DB and process restart on target OS.
8. Fix migration/recovery; avoid destructive reset of user drafts.
9. Run backward/forward adapter contract suite before rollout.
10. Define user recovery and installed-base mitigation.
~~~

Không quy “do SQLite lỗi” chỉ từ UI trống; có thể là query thiếu workspace scope, Keychain unavailable, migration version mismatch hoặc cache state không reobserve.

### 21.8. Runbook: đồng bộ tạo duplicate sau retry

~~~text
1. Inspect server operation ledger for duplicated business effects.
2. Confirm idempotency key sent/received and scoped by actor/report.
3. Inspect client outbox: did retry reuse OP-17 or create OP-18?
4. Check whether timeout occurred after server commit.
5. Check concurrent WorkManager/BGTask workers and local leases.
6. Ensure server unique constraint/transaction handles concurrent duplicates.
7. Fix receipt reconciliation; do not ACK on bytes-only progress.
8. Reproduce using fault injection after commit/before HTTP response.
9. Verify one effect and sanitized receipt log.
~~~

Việc “tắt retry” có thể giảm duplicate tạm thời nhưng sẽ làm mất đồng bộ khi mạng chập chờn; sửa **idempotency và durable state** ở hai phía.

### 21.9. Runbook: ảnh không upload được sau OS kill

~~~text
1. Confirm attachmentRef is durable and owned by the correct account.
2. Check whether app persisted/copy-created media before UI closed.
3. Inspect Android URI grant or iOS PhotosPicker transfer lifetime.
4. Check actual local file exists, size/digest and sandbox permissions.
5. Check user revoke/settings, low storage, backup or cleanup policy.
6. Verify worker gets a valid current account credential.
7. If file unavailable, mark requires-reselect rather than false success.
8. Add test: select -> background -> OS kill -> restore -> upload.
~~~

Không “sửa” bằng xin quyền đọc toàn bộ gallery khi system picker/đúng file lifecycle đã đủ; đó là thay đổi privacy scope không cần thiết.

### 21.10. Runbook: callback của tài khoản cũ xuất hiện ở tài khoản mới

~~~text
1. Reproduce with synthetic A/G4 -> logout -> B/G5.
2. Record request/picker ticket and current generation.
3. Inspect late HTTP and device callbacks, not their sensitive payload.
4. Ensure stale callback discard and resource cleanup.
5. Partition local DB/cache and cancel A subscriptions on logout.
6. Ensure WorkManager/BGTask A outbox never uses B credentials.
7. Verify backend B token rejected for A report independently.
8. Add regression tests across Android/iOS and process recreation.
~~~

Đây có thể là **privacy/security blocker**, không phải cosmetic bug chỉ vì dữ liệu hiển thị thoáng qua rồi biến mất.

### 21.11. Runbook: KMP/Flutter/RN bridge không trả đúng error

~~~text
1. Capture platform-specific error type/code and operation ticket.
2. Check serialization/data type limits and bridge schema version.
3. Compare intended common-domain outcome with native API result.
4. Ensure cancellation is distinct from denied/network unavailable.
5. Re-test plugin on actual Android and iOS SDK/device versions.
6. Check subscription teardown, main thread/actor and memory leak.
7. Add contract test for each native implementation.
8. Keep raw exceptions and user data out of telemetry.
~~~

Không catch mọi native error rồi trả `false` vì UI sẽ không biết cần reselect, reauth, retry network hay resolve conflict.

### 21.12. Mười hai câu hỏi release gate

1. Port nào là **business contract** và adapter nào là chi tiết Android/iOS?
2. `saveAndQueue` có durable atomicity và revision check thật không?
3. File/DB/credentials/cache có lifetime và cleanup policy riêng không?
4. User B có thể đọc nháp hoặc backend report của A khi biết ID không?
5. `ReportSyncPort` có phân biệt timeout sau send, 403, 409 và 429 không?
6. Có idempotency key server-side để retry POST không tạo hai effects không?
7. UI có phân biệt local saved, pending và server ACK không?
8. PhotoPicker và location có typed cancel/permission/off/service outcomes không?
9. Stream/callback/continuation có dispose và session generation guard không?
10. KMP/Flutter/RN shared code có native device adapter tests theo OS không?
11. CI/staging device evidence có cho storage/network/API thiết bị, hay mới fake unit tests?
12. Nếu đổi adapter/SDK thất bại, có migration, recovery và rollback/mitigation plan không?

Nếu vẫn mất D-17 sau save, gửi OP-17 trùng, báo ACK khi server chưa xác nhận hoặc để B xem R-101, **không phát hành rộng chỉ vì mọi interface đã compile**.

## 22. Tài liệu tham khảo, cây quyết định và kết luận

### 22.1. Kiến trúc và Kotlin Multiplatform

- [Kotlin Multiplatform overview](https://kotlinlang.org/docs/multiplatform.html): mục đích chia sẻ code, targets và platform-specific implementations.
- [Kotlin Coroutines](https://kotlinlang.org/docs/coroutines-overview.html): structured concurrency, cancellation và asynchronous code.
- [Kotlin Flow](https://kotlinlang.org/docs/flow.html): cold streams, cancellation và stream operators.
- [Kotlin serialization](https://kotlinlang.org/docs/serialization.html): DTO serialization và data contracts khi dùng KMP.
- [Kotlin Multiplatform — compose/share code](https://www.jetbrains.com/kotlin-multiplatform/): điểm vào hệ sinh thái; xem phiên bản toolchain hiện hành và Swift interop guidance.

Các API/interop contracts thay đổi theo Kotlin/Native/Swift/compiler/plugin versions. **Không suy một `suspend` hoặc `Flow` tự động bảo toàn lifetime/cancellation trên SwiftUI** nếu chưa kiểm bridge và target toolchain.

### 22.2. Android adapters

- [Android Developers — Room](https://developer.android.com/training/data-storage/room): database, entities, DAOs, migrations và transactions.
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result): lifecycle-safe Activity results và launchers.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh và permission/URI semantics.
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider): document URIs và grants.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background work, constraints và testing.
- [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore): crypto key material, hardware support và lifecycle.
- [Android Developers — Permissions](https://developer.android.com/guide/topics/permissions/overview): runtime authorization, privacy và permission handling.
- [Android Developers — Location](https://developer.android.com/develop/sensors-and-location/location): vị trí, services, accuracy và user expectations.

Room/AndroidX/WorkManager/Photo Picker availability phụ thuộc versions và thiết bị. Kiểm `minSdk/targetSdk/compileSdk`, SDK dependencies và đường triển khai API thực, không coi mọi snippet trong bài là chương trình hoàn chỉnh.

### 22.3. Apple adapters và Swift concurrency

- [Apple Developer — Swift concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/): async/await, actors và structured tasks.
- [Apple Developer — Foundation URLSession](https://developer.apple.com/documentation/foundation/urlsession): networking và background transfer behavior.
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata): persistence, managed object contexts, migration và errors.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata): modern persistence APIs và deployment considerations.
- [Apple Developer — PhotosUI](https://developer.apple.com/documentation/photosui): PhotosPicker/PHPicker và transferable media.
- [Apple Developer — Core Location](https://developer.apple.com/documentation/corelocation): location service, authorization và accuracy.
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services): secure credential storage và accessibility controls.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): background scheduling theo system policy.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): unit/UI/async testing trên Apple platforms.

`Sendable`, actors, `Task` cancellation, Core Data/SwiftData migrations và Keychain classes cần được xác nhận với Swift/Xcode/iOS deployment target cụ thể. Một actor fake in-memory không tương đương database bền và một `Task.cancel()` không bảo đảm server chưa commit.

### 22.4. Flutter, React Native và API contracts

- [Flutter — Platform channels](https://docs.flutter.dev/platform-integration/platform-channels): Dart↔native Android/iOS message passing.
- [Flutter — Integration tests](https://docs.flutter.dev/testing/integration-tests): test user journeys trong app Flutter.
- [Flutter — Performance](https://docs.flutter.dev/perf/ui-performance): runtime performance và frame debugging.
- [React Native — Native platform](https://reactnative.dev/docs/native-platform): giao tiếp API native/SDK và cách tích hợp.
- [React Native — Performance overview](https://reactnative.dev/docs/performance): JS/native performance.
- [React Native — Native Modules](https://reactnative.dev/docs/native-modules-intro): entrypoint docs; kiểm new architecture/versions tương ứng trước khi triển khai.

Thư viện plugin có thể thay đổi method signatures, permission behavior và API support; test trên OS/device target thay vì chỉ đọc package README. Các trang tham khảo là điểm bắt đầu, không thay release notes của version cụ thể.

### 22.5. Network security và mobile security

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method semantics, status codes và caching.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): mobile public clients, redirects và secure authorization.
- [RFC 7636 — OAuth 2.0 PKCE](https://www.rfc-editor.org/rfc/rfc7636): verifier/challenge, authorization code interception mitigation.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): bảo vệ OAuth flow, tokens và clients.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security requirements.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): kiểm thử storage/cryptography/network và mobile platform behavior trong phạm vi được phép.

Chú ý: **HTTP idempotency key behavior là contract cụ thể của backend**, không phải HTTP tự biến mọi POST thành exactly-once. Authentication/session token ở app không thay backend per-report authorization.

### 22.6. Giới hạn của bài và cách đọc evidence

1. **Không chạy** Kotlin/Swift/Dart/TypeScript snippets, Gradle, Xcode, scanner hoặc test device trong bước viết Markdown này.
2. Một số snippets là skeleton có placeholder như `StrictInMemoryDraftStore`, `PendingReportOperation`, `mapHttpResponseAndReceipt`; chúng mô tả contract, **không phải project hoàn chỉnh có thể build**.
3. Tài liệu chính thức nêu trên là nguồn gợi ý tham khảo; **không được kiểm trực tuyến trong lượt này**. Người triển khai phải đối chiếu SDK/API release notes hiện hành và toolchain thực tế.
4. **IF01–IF80 là planned test cases**, không mang trạng thái PASS sẵn.
5. Bài thực hành A–M và các giá trị số đều là **fixture giả**, không chứng minh một backend, một thiết bị hoặc bản app production đã được kiểm tra.
6. STEP 6 chuyên kiểm tra/refactor học thuật là bước độc lập; kết quả hoàn thành STEP 4 chỉ xác nhận file được ghi và đọc lại đúng.

### 22.7. Mười câu hỏi quyết định mức abstraction

| Câu hỏi | Khi trả lời “có” | Thiết kế |
| --- | --- | --- |
| Use case có cần kết quả này không? | Có | Dùng business port nhỏ, có postcondition. |
| Hành vi phụ thuộc OS/SDK? | Có | Native adapter và device tests. |
| Có side effect/lifecycle khó test? | Có | DI seam, error/cancel contract. |
| Có dữ liệu quan trọng cần sống qua process kill? | Có | Durable transaction và recovery. |
| Có auth/owner context? | Có | Session ticket, partition, backend ACL. |
| Có mạng không chắc chắn? | Có | Outbox + idempotency + receipt. |
| Có user cancel/denied/unavailable khác nhau? | Có | Typed outcomes. |
| Có stream tốc độ cao? | Có | Backpressure/loss semantics + dispose. |
| Chia sẻ mã sẽ giữ được business invariants? | Có | KMP/Flutter/RN shared domain là ứng viên. |
| Adapter mới đã được thử bằng cùng contract? | Có | Cân nhắc rollout với device/staging evidence. |

Không tạo interface chỉ vì “mọi class cần interface”; hỏi **điều gì có thể thay đổi và điều gì tuyệt đối không được thay đổi**.

### 22.8. Cây quyết định thiết kế interface

~~~text
Is a feature pure business logic?
  -> Keep in shared/native domain, test with deterministic inputs.

Does it persist user data?
  -> DraftStore port with owner + revision + durable transaction.
  -> File staging and secure credential storage are separate concerns.

Does it call a backend?
  -> Typed ReportSyncPort; HTTP client stays in adapter.
  -> Backend verifies token and per-object authorization.
  -> Remote unknown outcome requires same operationId + receipt.

Does it use a device permission or UI picker?
  -> Capability-specific native adapter, lifecycle owner, typed outcome.
  -> Cancel/denied/no resource are different paths.

Does it run when the app is not foreground?
  -> Durable outbox + platform scheduler, not infinite UI timer.
  -> No exact OS execution-time guarantee.

Does it cross Kotlin/Swift/Dart/JS?
  -> Document serialized schema and error mapping.
  -> Test cancellation, integer precision, native lifetimes.

Is someone proposing to swap an adapter?
  -> Run same contract tests + migration + device/staging E2E.
  -> Preserve privacy, data durability and backend ACL.
~~~

### 22.9. Mười nguyên tắc thực hành

~~~text
DO:
  Model business operations, outcomes, errors and ownership explicitly.
  Use ports around durable storage, authenticated network and OS APIs.
  Keep Room/Core Data, HTTP clients, pickers and location out of domain.
  Make local save+outbox atomic; distinguish LOCAL_SAVED from ACKED.
  Reuse operationId after unknown remote outcome.
  Partition credentials, cache, data streams and jobs by account.
  Map OS permissions and cancellation into typed outcomes.
  Dispose callbacks/subscriptions and check session generations.
  Run fake + adapter contract + actual device/backend tests.
  Preserve exact Actual/evidence with scrubbed telemetry.

DO NOT:
  Expose raw platform objects through shared public domain models.
  Call a Boolean success before durable transaction/remote receipt.
  Treat timeout after send as proof server did not commit.
  Use user B token for A background outbox.
  Assume a photo URI, picker item or in-memory file persists forever.
  Put global cloud/API administrator secrets into distributed apps.
  Replace real integration tests with always-success mocks.
  Claim Kotlin/Swift/Dart/JS common code erases OS lifecycle differences.
  Report tests as PASS when only code/expected outcomes were written.
~~~

### 22.10. Kết luận

**Thiết kế interface cho storage, network và API thiết bị** không nhằm che giấu mọi chi tiết Android/iOS sau các lớp wrapper, mà nhằm **giữ ổn định ý nghĩa nghiệp vụ ở đúng ranh giới có side effect**. Storage port phải nói rõ khi nào dữ liệu thật sự được ghi bền, revision nào được cập nhật, outbox có commit cùng hay không và record thuộc account nào. Network port phải phân biệt HTTP transfer với server receipt, xác thực đúng session, map lỗi và cho phép retry **cùng operationId** khi kết quả từ xa chưa rõ. Device API port phải phản ánh chính xác user cancel/permission/resource availability, accuracy và callback lifecycle thay vì giả Android và iOS trả cùng SDK objects.

Kotlin Multiplatform, Flutter, React Native và mã native đều có thể áp dụng **Dependency Inversion, typed contracts và dependency injection**, nhưng khác nhau ở nơi đặt adapter, cách bridge async/Flow, quyền hệ điều hành và khả năng background. Chia sẻ logic có giá trị khi giảm lặp các business invariants; **không có nghĩa nên chia sẻ permission dialog, camera backend hay OS scheduling semantics**. Bảo mật vẫn yêu cầu backend per-report ACL, secure user/device credential handling, token/URL redaction và account isolation khi callback đến muộn.

Ma trận **IF01–IF80**, bài thực hành FieldNotes và checklist cho thấy chất lượng interface không được đo bằng số lớp hoặc phần trăm mã dùng chung. Chất lượng được chứng minh bằng **atomic local save, idempotent server effect, no cross-account leak, correct resource cleanup, offline recovery và evidence từ adapter/thiết bị thật**. Khi những điều kiện này chưa được xác minh, ghi **NOT RUN** thay vì tự suy PASS. Mục tiêu cuối cùng là **thay được implementation mà không thay sai lời hứa với người dùng**.
