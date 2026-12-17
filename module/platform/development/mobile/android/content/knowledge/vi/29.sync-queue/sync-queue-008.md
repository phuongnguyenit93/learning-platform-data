# Dừng thử lại lỗi cần người dùng sửa hoặc đăng nhập lại

Trong một ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, người dùng có thể sửa ghi chú khi mất mạng. **Room** lưu nội dung cùng hàng đợi đồng bộ (*outbox*) trên thiết bị; **WorkManager** sẽ thử gửi các thay đổi tới máy chủ khi điều kiện phù hợp. Tự động thử lại rất hữu ích với lỗi mạng nhất thời, nhưng có những lỗi **không thể tự hết chỉ nhờ chờ thêm**: phiên đăng nhập đã hết hạn, tài khoản không có quyền sửa, dữ liệu không hợp lệ, hoặc phiên bản ghi chú trên máy chủ đã thay đổi.

Nếu worker liên tục gửi lại một yêu cầu không hợp lệ, ứng dụng sẽ tốn pin và mạng, có thể làm người dùng hiểu nhầm rằng dữ liệu vẫn đang được xử lý, và che khuất hành động thật sự cần làm: **đăng nhập lại, sửa thông tin hoặc giải quyết xung đột**. Bài thuộc chương **Hàng đợi đồng bộ** trình bày cách phân loại lỗi, **dừng tự động retry một cách có chủ đích nhưng vẫn giữ dữ liệu chưa gửi**, lưu lý do dừng trong Room và cho phép người dùng tiếp tục đúng lúc. Ví dụ xuyên suốt dùng ghi chú offline-first có ViewModel/Flow, Room, WorkManager và một API cập nhật theo phiên bản.

## 1. Mục tiêu học tập và tình huống

Sau bài này, bạn có thể:

1. Phân biệt lỗi **tạm thời có thể retry**, lỗi **cần đăng nhập lại**, lỗi **cần người dùng sửa dữ liệu**, lỗi **xung đột phiên bản** và lỗi **không thể xử lý trong phiên hiện tại**.
2. Giải thích vì sao `WorkManager.Result.retry()` không phù hợp cho mọi lỗi HTTP 4xx, và vì sao `Result.success()` của một Worker **không đồng nghĩa** server đã xác nhận mọi ghi chú trong hàng đợi.
3. Thiết kế trạng thái bền vững trong Room như `PENDING`, `IN_FLIGHT`, `RETRY_SCHEDULED`, `WAITING_AUTH`, `WAITING_EDIT`, `WAITING_RESOLUTION` và `PAUSED_RETRY_LIMIT`.
4. Gắn mỗi operation với `operationId`, tài khoản, nội dung snapshot và `serverVersion` để **retry cùng yêu cầu** an toàn khi kết quả mạng không chắc chắn.
5. Xử lý 401 bằng cơ chế refresh credential có giới hạn; chỉ yêu cầu người dùng đăng nhập lại khi phiên không thể phục hồi tự động.
6. Lưu kết quả xử lý lỗi và trạng thái dừng bằng transaction Room; phục hồi sau process death, logout, mở lại ứng dụng hoặc mạng trở lại.
7. Hiển thị hành động rõ ràng trong Compose và kiểm thử từng nhánh lỗi, bao gồm trường hợp nhiều worker và nhiều tài khoản.

**Bối cảnh minh họa:** tài khoản `acct-A` có ghi chú `note-42` được tải từ máy chủ với phiên bản `"v7"`. Người dùng offline sửa tiêu đề thành **“Lịch họp tuần tới”**; Room commit nội dung và một operation `op-101` để cập nhật máy chủ. Sau đó WorkManager chạy. Các mã và dữ liệu trong bài là **dữ kiện học tập**, không phải API hoặc project thật; các quyết định chính sách được nêu tường minh để người học có thể kiểm chứng.

## 2. Quyết định đúng trước tiên: thử lại hay chờ con người?

Thất bại khi đồng bộ là **kết quả của một attempt**, không mặc nhiên là lỗi vĩnh viễn của nội dung. Cần xem **nguyên nhân thực tế và hợp đồng API** trước khi quyết định WorkManager retry.

| Tình huống | Khả năng tự phục hồi | Quyết định mặc định trong bài | Hành động tiếp theo |
| --- | --- | --- | --- |
| Không có mạng, DNS/I/O timeout | Có thể phục hồi khi kết nối trở lại; chưa biết server đã commit hay chưa. | **Retry có backoff**, giữ operation. | WorkManager thử lại với cùng operationId, không xóa outbox. |
| HTTP 408, 429, 500–599 | Thường tạm thời; phải theo hợp đồng backend. | **Retry giới hạn**, tôn trọng `Retry-After` khi có. | Không tạo request mới với payload khác trong lúc retry. |
| HTTP 401, access token hết hạn nhưng refresh token hợp lệ | Có thể phục hồi không cần người dùng. | **Refresh credential một lần có kiểm soát**. | Gửi lại cùng operation khi có credential hợp lệ. |
| HTTP 401, refresh token hết hạn/bị thu hồi, hoặc không còn phiên | Không thể tự phục hồi từ credential hiện có. | **WAITING_AUTH**; dừng retry định kỳ. | Người dùng đăng nhập lại **đúng tài khoản**. |
| HTTP 403, không đủ quyền sửa | Không nên tự đổi tài khoản hoặc retry vô hạn. | **WAITING_PERMISSION** hoặc trạng thái dừng có lý do. | Hiển thị vấn đề quyền; người dùng liên hệ quản trị/chọn xuất bản nháp nếu cần. |
| HTTP 400/422 với lỗi **dữ liệu có thể sửa** theo hợp đồng | Chỉ người dùng/ứng dụng sửa payload mới giải quyết. | **WAITING_EDIT**. | Chỉ rõ trường sai, giữ bản local, nhận dữ liệu mới rồi tạo operation phù hợp. |
| HTTP 400 do client gửi request sai định dạng/cấu trúc | Người dùng có thể **không sửa được**. | **BLOCKED_CLIENT_ERROR**, không gán lỗi cho họ. | Ghi nhận an toàn cho phát triển/hỗ trợ; sửa ứng dụng. |
| HTTP 409/412 do phiên bản ghi chú đã thay đổi | Không giải quyết bằng retry y nguyên. | **WAITING_RESOLUTION**. | Tải bản server, giữ local, cho so sánh/hòa giải. |
| HTTP 404: ghi chú bị xóa hoặc không được tiết lộ | Cần đối soát trạng thái/quyền. | **WAITING_RESOURCE_DECISION**. | Không tự tạo lại ghi chú; hỏi/giải quyết theo nghiệp vụ. |
| HTTP 413: tệp/nội dung vượt giới hạn | Retry y nguyên thường vô ích. | **WAITING_EDIT** nếu có thể giảm kích thước; nếu không thì trạng thái không hỗ trợ. | Nén/chọn tệp nhỏ hơn theo chính sách. |
| SSL/certificate/configuration error | Có thể là lỗi an toàn/cấu hình, không phải mất mạng thông thường. | **Dừng và phân loại**; không bỏ kiểm tra TLS. | Cảnh báo an toàn hoặc sửa cấu hình ứng dụng/server. |

**Không áp công thức “mọi HTTP 4xx đều không retry, mọi 5xx đều retry” một cách mù quáng.** Ví dụ lỗi 401 có thể refresh token được; một số API dùng 409 cho trạng thái khóa tài nguyên tạm thời. Contract thực tế phải quyết định đâu là lỗi người dùng có thể sửa, đâu là lỗi server và bằng chứng nào cho phép tự gửi lại.

### 2.1. “Không tự retry” không có nghĩa “bỏ công việc”

Khi một operation đang chờ đăng nhập hoặc sửa dữ liệu:

- **Giữ bản nháp đã lưu trong Room**, không ghi đè bằng bản server hoặc xóa chỉ để làm hàng đợi trống.
- **Giữ operation hoặc lịch sử của nó** ở trạng thái bị chặn, gồm ID, account, note, lý do và dữ liệu cần xử lý.
- **Không tự động thử lại** cùng một request chắc chắn thất bại sau mỗi vài phút.
- **Hiển thị hành động rõ ràng**, ví dụ “Đăng nhập lại”, “Sửa ghi chú”, “Giải quyết xung đột”, thay vì spinner vô hạn.
- **Chỉ tiếp tục** khi có điều kiện thay đổi có ý nghĩa: credential đúng tài khoản đã được cập nhật, payload đã được sửa, quyền được khôi phục hoặc người dùng xác nhận hòa giải.

Một nút **“Thử lại”** chung cho mọi lỗi là chưa đủ: thử lại nội dung bị HTTP 422 từ chối mà không sửa trường nào thường chỉ lặp thất bại.

## 3. Mô hình trạng thái hàng đợi và quy tắc chuyển trạng thái

Để theo dõi chính xác sau khi ứng dụng bị hủy, trạng thái của mỗi operation phải được lưu **bền vững** thay vì chỉ nằm trong LiveData/StateFlow của màn hình.

| Trạng thái outbox | Ý nghĩa | WorkManager tự thử lại? | Lối ra |
| --- | --- | --- | --- |
| `PENDING` | Đã lưu yêu cầu local, chưa được claim/gửi. | Có. | Worker claim → `IN_FLIGHT`. |
| `IN_FLIGHT` | Worker đang/đã thử gửi; kết quả có thể chưa chắc chắn. | Không gửi trùng từ hai worker cùng lúc. | ACK, lỗi retryable hoặc trạng thái chặn. |
| `RETRY_SCHEDULED` | Có lỗi tạm thời; chờ thời điểm/constraint hợp lệ. | Có, theo backoff. | `IN_FLIGHT` khi đủ điều kiện. |
| `WAITING_AUTH` | Cần đăng nhập lại để có credential phù hợp. | **Không**. | Đăng nhập đúng tài khoản → `PENDING`. |
| `WAITING_PERMISSION` | Thiếu quyền thực thi yêu cầu. | **Không**. | Khi được cấp quyền thật và có xác minh → `PENDING` hoặc phương án khác. |
| `WAITING_EDIT` | Payload có trường sai/kích thước vượt giới hạn và user có thể sửa. | **Không**. | Sửa hợp lệ → đóng/bỏ operation cũ, tạo operation mới. |
| `WAITING_RESOLUTION` | Có xung đột giữa bản local với server. | **Không**. | Hòa giải/rebase → operation mới. |
| `WAITING_RESOURCE_DECISION` | Tài nguyên bị xóa/không truy cập được. | **Không**. | Người dùng chọn giữ local, xuất, hoặc tạo bản mới theo contract. |
| `BLOCKED_CLIENT_ERROR` | Lỗi cấu hình/hợp đồng không thể sửa trong UI. | **Không**. | Bản app sửa lỗi hoặc hỗ trợ xử lý. |
| `PAUSED_RETRY_LIMIT` | Lỗi tạm thời đã vượt hạn mức tự thử lại của sản phẩm. | **Không** đến khi có tín hiệu mới. | Người dùng chủ động thử lại hoặc hệ thống được phép mở lại theo chính sách. |
| **Đã ACK / hoàn tất** | Server commit được xác nhận, dữ liệu Room ghi nhận ACK. | Không. | Xóa operation đã ACK hoặc lưu bản ghi audit phù hợp. |

### 3.1. Sơ đồ các nhánh chính

```text
Người dùng Lưu → transaction Room + outbox(PENDING)
                              │
                       đủ mạng/điều kiện
                              ▼
                         IN_FLIGHT
                              │
             ┌────────────────┼─────────────────┐
             │                │                 │
       ACK server thật   Lỗi tạm thời       Không thể tự sửa
             │                │                 │
             ▼                ▼                 ▼
      ACK + xóa op      RETRY_SCHEDULED   Phân loại nguyên nhân
                             │                ├── 401 → WAITING_AUTH
                         Backoff              ├── 422 → WAITING_EDIT
                             │                ├── 409 → WAITING_RESOLUTION
                             └──→ IN_FLIGHT    └── 403 → WAITING_PERMISSION
                                              │
                               Người dùng/phiên thay đổi đúng cách
                                              │
                                  phục hồi/tạo operation mới
                                              ▼
                                           PENDING
```

### 3.2. Những bất biến phải giữ

1. **Không có ACK thì không ghi “Đã đồng bộ”.** HTTP 202 (chỉ được tiếp nhận), worker được enqueue hoặc việc phát request đều không đủ.
2. **Trạng thái chặn không làm mất nội dung.** Một ghi chú đang `WAITING_EDIT` vẫn có thể đọc và xuất từ Room; chỉ operation gửi bị chặn.
3. **Retry cùng một attempt logic dùng cùng operationId và cùng snapshot payload.** Nếu nội dung thay đổi, tạo operation mới hoặc làm một quy trình thay thế có transaction và audit; không tái sử dụng idempotency key cũ cho payload khác.
4. **Dừng phải được ghi bền trước khi worker kết thúc.** Nếu worker trả thành công rồi app chết trước khi lưu `WAITING_AUTH`, lần khởi động mới sẽ không biết vì sao hàng đợi ngừng.
5. **Không tự unblock khi chỉ có internet.** `WAITING_AUTH` cần credential mới; `WAITING_EDIT` cần payload mới; `WAITING_RESOLUTION` cần kết quả hòa giải.
6. **Đúng tài khoản và đúng revision.** Một operation của tài khoản A không thể tự dùng token B sau khi người dùng chuyển tài khoản.

### 3.3. Dừng một operation hay cả queue?

Không nhất thiết phải dừng **toàn bộ hàng đợi của mọi tài khoản** vì một ghi chú có lỗi. Cần xác định **phụ thuộc nghiệp vụ**:

- Một ghi chú có nhiều operation có thứ tự, operation 1 bị conflict thì **không gửi operation 2** của cùng ghi chú như thể không có vấn đề.
- Một ghi chú khác của cùng tài khoản, không phụ thuộc vào ghi chú bị lỗi, có thể vẫn được gửi.
- Nếu **phiên của cả tài khoản** hết hạn, tất cả operations cần credential của tài khoản đó phải tạm dừng; operations của tài khoản khác chỉ được chạy với phiên hợp lệ riêng.
- Nếu server báo hạn mức tài khoản, tốc độ gửi của đúng phạm vi tài khoản/endpoint cần được điều tiết; không tự cấm đồng bộ mọi tài khoản khi không có bằng chứng.

## 4. Room: lưu lý do chặn và operation ID qua nhiều lần khởi chạy

Để tiếp tục sau process death, database cần lưu **snapshot của thay đổi cần gửi**, trạng thái công việc và nguyên nhân dừng. Ví dụ dưới đây là một mô hình học tập cho thao tác cập nhật ghi chú đã có trên server. Nó không bao gồm toàn bộ cấu trúc cho CREATE/DELETE, đa thiết bị hay attachment; các thao tác đó cần payload và chính sách riêng.

### 4.1. Entity hàng đợi

```kotlin
// com.example.notes.data.local.SyncOperationEntity.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.Index

object QueueState {
    const val PENDING = "PENDING"
    const val IN_FLIGHT = "IN_FLIGHT"
    const val RETRY_SCHEDULED = "RETRY_SCHEDULED"
    const val WAITING_AUTH = "WAITING_AUTH"
    const val WAITING_PERMISSION = "WAITING_PERMISSION"
    const val WAITING_EDIT = "WAITING_EDIT"
    const val WAITING_RESOLUTION = "WAITING_RESOLUTION"
    const val WAITING_RESOURCE_DECISION = "WAITING_RESOURCE_DECISION"
    const val BLOCKED_CLIENT_ERROR = "BLOCKED_CLIENT_ERROR"
    const val PAUSED_RETRY_LIMIT = "PAUSED_RETRY_LIMIT"
}

@Entity(
    tableName = "sync_operations",
    primaryKeys = ["accountId", "operationId"],
    indices = [
        Index(value = ["accountId", "status", "nextAttemptAtMs"]),
        Index(value = ["accountId", "noteId", "createdAtMs"])
    ]
)
data class SyncOperationEntity(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val localRevision: Long,
    val payloadTitle: String,
    val payloadBody: String,
    val baseServerVersion: String,
    val status: String = QueueState.PENDING,
    val blockingReason: String? = null,
    val lastHttpCode: Int? = null,
    val attemptCount: Int = 0,
    val nextAttemptAtMs: Long? = null,
    val leaseOwner: String? = null,
    val leaseUntilMs: Long? = null,
    val createdAtMs: Long,
    val updatedAtMs: Long
)
```

Giải thích:

- **Khóa chính `(accountId, operationId)`:** mỗi operation có danh tính ổn định trong đúng tài khoản. `noteId` có thể trùng giữa các tài khoản; mọi thao tác phải scope theo account.
- **Snapshot payload:** `payloadTitle/payloadBody` là dữ liệu của revision được gửi, không phải title hiện thời trong UI. Người dùng sửa tiếp sẽ có một thay đổi mới.
- **`baseServerVersion`:** token dùng trong điều kiện cập nhật `If-Match`; giữ nguyên trong **các retry cùng operation**. Sau khi hòa giải hoặc rebase, tạo operation mới khi cần.
- **`blockingReason`:** mã máy đọc được như `TOKEN_REVOKED`, `INVALID_TITLE`, `VERSION_MISMATCH`. Không nhét nguyên JSON lỗi có chứa thông tin bí mật vào cột này.
- **`lastHttpCode`:** hỗ trợ phân tích, không phải nguồn quyết định duy nhất; timeout không có HTTP status.
- **`attemptCount` và `nextAttemptAtMs`:** phục vụ backoff/giới hạn tự retry; đồng hồ thiết bị có thể thay đổi, nên phải kết hợp với WorkManager và chính sách thời gian phù hợp.
- **`leaseOwner/leaseUntilMs`:** minh họa nguyên tắc chỉ một consumer claim một operation tại một thời điểm; một lease hết hạn cần cơ chế recovery và idempotency server, **không bảo đảm exactly-once**.

**Bảo mật:** payload chứa nội dung ghi chú có thể nhạy cảm. Room là nơi lưu dữ liệu ở app-private storage; cần chính sách mã hóa, backup, logout và bảo vệ tài khoản theo mức độ dữ liệu. Không đưa access token/refresh token vào `SyncOperationEntity` hay WorkManager `InputData`.

### 4.2. DAO xem queue và cập nhật điều kiện

```kotlin
// com.example.notes.data.local.SyncOperationDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface SyncOperationDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(op: SyncOperationEntity)

    @Query("""
        SELECT * FROM sync_operations
        WHERE accountId = :accountId
          AND status IN ('PENDING', 'RETRY_SCHEDULED')
          AND (nextAttemptAtMs IS NULL
               OR nextAttemptAtMs <= :nowMs)
        ORDER BY createdAtMs ASC, operationId ASC
        LIMIT 1
    """)
    suspend fun nextRunnable(
        accountId: String,
        nowMs: Long
    ): SyncOperationEntity?

    @Query("""
        SELECT * FROM sync_operations
        WHERE accountId = :accountId
          AND status IN (
              'WAITING_AUTH', 'WAITING_PERMISSION',
              'WAITING_EDIT', 'WAITING_RESOLUTION',
              'WAITING_RESOURCE_DECISION',
              'BLOCKED_CLIENT_ERROR', 'PAUSED_RETRY_LIMIT'
          )
        ORDER BY updatedAtMs DESC
    """)
    fun observeBlocked(
        accountId: String
    ): Flow<List<SyncOperationEntity>>

    @Query("""
        SELECT * FROM sync_operations
        WHERE accountId = :accountId AND operationId = :operationId
        LIMIT 1
    """)
    suspend fun find(
        accountId: String,
        operationId: String
    ): SyncOperationEntity?

    @Query("""
        UPDATE sync_operations
        SET status = 'IN_FLIGHT',
            leaseOwner = :workerId,
            leaseUntilMs = :leaseUntilMs,
            attemptCount = attemptCount + 1,
            updatedAtMs = :nowMs
        WHERE accountId = :accountId
          AND operationId = :operationId
          AND (
             (status IN ('PENDING','RETRY_SCHEDULED')
              AND (nextAttemptAtMs IS NULL
                   OR nextAttemptAtMs <= :nowMs))
             OR (status = 'IN_FLIGHT'
                 AND leaseUntilMs < :nowMs)
          )
    """)
    suspend fun tryClaim(
        accountId: String,
        operationId: String,
        workerId: String,
        leaseUntilMs: Long,
        nowMs: Long
    ): Int

    @Query("""
        UPDATE sync_operations
        SET status = :newStatus,
            blockingReason = :reason,
            lastHttpCode = :httpCode,
            nextAttemptAtMs = :nextAttemptAtMs,
            leaseOwner = NULL,
            leaseUntilMs = NULL,
            updatedAtMs = :nowMs
        WHERE accountId = :accountId
          AND operationId = :operationId
          AND status = 'IN_FLIGHT'
          AND leaseOwner = :workerId
    """)
    suspend fun finishAttempt(
        accountId: String,
        operationId: String,
        workerId: String,
        newStatus: String,
        reason: String?,
        httpCode: Int?,
        nextAttemptAtMs: Long?,
        nowMs: Long
    ): Int

    @Query("""
        DELETE FROM sync_operations
        WHERE accountId = :accountId
          AND operationId = :operationId
          AND status = 'IN_FLIGHT'
          AND leaseOwner = :workerId
    """)
    suspend fun deleteAfterAck(
        accountId: String,
        operationId: String,
        workerId: String
    ): Int
}
```

DAO cho phép **một worker claim** bằng câu UPDATE có điều kiện rồi kiểm tra số hàng:

- Kết quả **1:** claim thành công, worker có thể tiến hành gửi.
- Kết quả **0:** operation đã đổi state, bị worker khác claim, chưa tới thời điểm retry hoặc đã được xử lý; không gửi request dựa trên snapshot cũ vừa đọc.

Sau HTTP response, `finishAttempt()` chỉ được phép đổi trạng thái nếu operation **vẫn là IN_FLIGHT và leaseOwner khớp**. Điều này tránh một worker đến muộn xóa trạng thái do worker khác mới ghi. Các field `nextAttemptAtMs` và lease chỉ là ví dụ; sản phẩm cần chính sách timeout/heartbeat nếu request dài, vì lease hết hạn trong lúc HTTP vẫn chạy có thể cho consumer thứ hai gửi cùng operation. Backend **idempotency** vẫn cần thiết.

### 4.3. Database và yêu cầu transaction

```kotlin
// com.example.notes.data.local.SyncDatabase.kt
package com.example.notes.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [SyncOperationEntity::class],
    version = 1,
    exportSchema = true
)
abstract class SyncDatabase : RoomDatabase() {
    abstract fun syncOperationDao(): SyncOperationDao
}
```

Trong ứng dụng hoàn chỉnh, `SyncDatabase` có thể bao gồm bảng `notes`, phiên bản server, conflict snapshot và outbox trong **cùng một database Room** để cập nhật note + operation nguyên tử. Ví dụ tách bảng trên để làm rõ trạng thái queue; **không** tách note và outbox vào hai database nếu yêu cầu một transaction nhất quán mà chưa có thiết kế thay thế an toàn.

Khi người dùng nhấn Lưu, repository nên dùng `db.withTransaction { updateNote(); insertOperation() }`. Chỉ khi transaction thành công mới có thể hiển thị “Đã lưu trên thiết bị — Chờ đồng bộ”. Việc enqueue WorkManager xảy ra **sau commit**, và một cơ chế phục hồi khi app mở lại phải phát hiện hàng pending nếu chết trước khi enqueue.

## 5. Phân loại kết quả: chỉ retry khi có lý do

Đặt quyết định xử lý lỗi ở một tầng **policy tập trung** thay vì mỗi worker tự viết `catch (Exception) { Result.retry() }`. Đầu vào của policy có thể là HTTP status, lỗi ứng dụng chuẩn hóa hoặc lỗi mạng; đầu ra là một quyết định rõ ràng.

```kotlin
// com.example.notes.sync.SyncFailurePolicy.kt
package com.example.notes.sync

sealed interface FailureDecision {
    data object RetryTransient : FailureDecision
    data object NeedsTokenHandling : FailureDecision
    data class Block(val state: String, val reason: String) :
        FailureDecision
}

object SyncFailurePolicy {
    fun fromHttpCode(
        code: Int,
        hasEditableFieldErrors: Boolean = false
    ): FailureDecision = when {
        code == 401 ->
            FailureDecision.NeedsTokenHandling
        code == 403 ->
            FailureDecision.Block(
                "WAITING_PERMISSION", "FORBIDDEN"
            )
        code == 409 || code == 412 ->
            FailureDecision.Block(
                "WAITING_RESOLUTION", "VERSION_MISMATCH"
            )
        code == 404 ->
            FailureDecision.Block(
                "WAITING_RESOURCE_DECISION", "RESOURCE_NOT_FOUND"
            )
        code == 413 ->
            FailureDecision.Block(
                "WAITING_EDIT", "PAYLOAD_TOO_LARGE"
            )
        code == 400 || code == 422 ->
            if (hasEditableFieldErrors) {
                FailureDecision.Block(
                    "WAITING_EDIT", "INVALID_USER_INPUT"
                )
            } else {
                FailureDecision.Block(
                    "BLOCKED_CLIENT_ERROR", "INVALID_API_REQUEST"
                )
            }
        code == 408 || code == 429 || code in 500..599 ->
            FailureDecision.RetryTransient
        else ->
            FailureDecision.Block(
                "BLOCKED_CLIENT_ERROR", "UNEXPECTED_HTTP_STATUS"
            )
    }
}
```

Đây là **policy ví dụ** cho API cập nhật ghi chú đã có. Nó không đủ để phân loại mọi response của mọi backend. Chỉ đặt `hasEditableFieldErrors=true` khi server cung cấp lỗi có cấu trúc, trường cụ thể **người dùng thực sự có thể sửa** và client đã xác minh response hợp lệ. HTTP 400 vì thiếu header bắt buộc là lỗi ứng dụng, **không** nên hiển thị “Bạn nhập sai” cho người dùng.

### 5.1. Phân loại ngoại lệ trước khi gọi policy

| Ngoại lệ/tín hiệu | Ý nghĩa | Quyết định |
| --- | --- | --- |
| `java.io.IOException` do đứt kết nối/timeout | Kết quả HTTP chưa xác định. | Giữ operation, retry có idempotency/backoff. |
| `retrofit2.HttpException` | Đã có HTTP status; parse error body theo giới hạn/hợp đồng. | Gọi policy status + loại lỗi cụ thể. |
| `CancellationException` | Coroutine đang bị hủy. | **Ném lại**, không gán thành lỗi mạng hay lỗi người dùng. |
| Lỗi parse JSON bất ngờ | Có thể server không tuân contract hoặc phiên bản client sai. | Ghi dấu lỗi kỹ thuật/diagnostic, không retry vô hạn. |
| `SecurityException` / lỗi TLS nghiêm trọng | Có thể là vấn đề permission hoặc an toàn. | Không tắt kiểm tra bảo mật để tiếp tục gửi. |

Nếu `IOException` xảy ra **sau khi server đã commit nhưng trước khi client nhận ACK**, retry an toàn phụ thuộc vào cách server xử lý **cùng operationId và cùng payload**, không chỉ phụ thuộc vào việc WorkManager hỗ trợ thử lại.

### 5.2. Một test thuần Kotlin cho chính sách

```kotlin
// src/test/.../SyncFailurePolicyTest.kt
package com.example.notes.sync

import org.junit.Assert.assertEquals
import org.junit.Test

class SyncFailurePolicyTest {
    @Test
    fun validationErrorWaitsForUserCorrection() {
        assertEquals(
            FailureDecision.Block(
                "WAITING_EDIT", "INVALID_USER_INPUT"
            ),
            SyncFailurePolicy.fromHttpCode(
                422, hasEditableFieldErrors = true
            )
        )
    }

    @Test
    fun authAndTemporaryErrorsAreDifferent() {
        assertEquals(
            FailureDecision.NeedsTokenHandling,
            SyncFailurePolicy.fromHttpCode(401)
        )
        assertEquals(
            FailureDecision.RetryTransient,
            SyncFailurePolicy.fromHttpCode(503)
        )
    }

    @Test
    fun conflictDoesNotBecomeNetworkRetry() {
        assertEquals(
            FailureDecision.Block(
                "WAITING_RESOLUTION", "VERSION_MISMATCH"
            ),
            SyncFailurePolicy.fromHttpCode(412)
        )
    }
}
```

Test này chứng minh **mapping quyết định**; nó chưa chứng minh Room lưu trạng thái đúng, credential có được refresh an toàn hay WorkManager sẽ ngừng chạy. Các tầng đó cần kiểm thử bổ sung ở phần sau.

## 6. HTTP 401: thử phục hồi phiên hợp lệ trước khi yêu cầu đăng nhập lại

Một request có thể trả 401 vì access token hết hạn **nhưng refresh token vẫn hợp lệ**. Nếu mỗi 401 đều buộc người dùng đăng nhập, trải nghiệm sẽ tệ. Ngược lại, nếu WorkManager retry liên tục bằng chính access token bị từ chối, việc đồng bộ không tiến triển và có thể làm server giới hạn yêu cầu.

Luồng quyết định nên rõ:

```text
HTTP 401 trong operation của acct-A
                 │
                 ▼
       Có khả năng refresh token?
           ┌─────┴─────┐
          Có          Không / đã bị thu hồi
           │                  │
           ▼                  ▼
  Một lần refresh có      Room WAITING_AUTH
  kiểm soát cho acct-A        │
           │                  │
    ┌──────┴──────┐      UI "Đăng nhập lại"
  Thành công     Thất bại      │
    │         có phân loại     │
    ▼              │           ▼
  Retry cùng      ├── refresh token bị thu hồi
  operation       │         → WAITING_AUTH
  với token mới   └── network tạm thời
                      → RETRY_SCHEDULED
```

**Giới hạn số lần refresh:** trong một lượt xử lý request bị 401, client chỉ được phép refresh theo chính sách rõ ràng (ví dụ một lần) rồi đánh giá kết quả. Nếu server vẫn trả 401 với credential mới, dừng ở `WAITING_AUTH`; không tạo vòng 401 → refresh → retry → 401 vô hạn.

### 6.1. Trạng thái refresh token cần được phân biệt

```kotlin
// com.example.notes.auth.TokenRefreshOutcome.kt
package com.example.notes.auth

sealed interface TokenRefreshOutcome {
    data object Refreshed : TokenRefreshOutcome
    data object NeedsSignIn : TokenRefreshOutcome
    data object TemporaryUnavailable : TokenRefreshOutcome
}

interface AccountCredentialManager {
    suspend fun refreshOnce(accountId: String): TokenRefreshOutcome
    suspend fun hasUsableSession(accountId: String): Boolean
}
```

Triển khai thật có thể dùng OkHttp `Authenticator` hoặc một auth layer tương đương để tránh nhiều request cùng refresh token. Không được refresh cùng lúc vô hạn cho một account, và không lưu token bí mật vào Room outbox để worker đọc lại nhiều ngày sau. Nếu token được lưu lâu dài, phải dùng cơ chế bảo mật phù hợp với threat model và chính sách đăng xuất.

### 6.2. Worker phải dùng đúng phiên của operation

Giả sử khi hàng đợi của `acct-A` ở `WAITING_AUTH`, người dùng đăng nhập `acct-B`. Sự kiện B đăng nhập **không làm cho operation A được phép gửi**. Trước khi unblock:

1. Xác nhận session hiện có thuộc **đúng `accountId` của operation**.
2. Đảm bảo backend tiếp tục cho phép tài khoản đó thực hiện thao tác tương ứng; 401 và 403 có nghĩa khác nhau.
3. Đảm bảo người dùng đã hoàn thành bước đăng nhập/ủy quyền cần thiết, không chỉ bấm một nút “Thử lại”.
4. Nếu tài khoản A không còn quyền, giữ bản local và đưa sang trạng thái phù hợp (ví dụ `WAITING_PERMISSION`), không dùng credential B để “cứu” operation A.
5. Khi phiên A hợp lệ, mới đổi `WAITING_AUTH → PENDING` theo transaction và enqueue đồng bộ lại.

### 6.3. Đăng nhập lại không đồng nghĩa xóa bản nháp

Khi phiên đã hết hạn, nội dung người dùng sửa offline vẫn là dữ liệu trên thiết bị. **Không xóa** `sync_operations` chỉ vì access token hết hạn. Một nút “Đăng nhập lại” phải mở luồng xác thực có chủ đích, giữ operation trong Room nếu người dùng hủy đăng nhập, và chỉ resume sau kết quả xác thực đúng account. Nếu chính sách ứng dụng yêu cầu xóa dữ liệu khi logout, phải có quy tắc rõ cho dữ liệu chưa đồng bộ (cảnh báo, xuất, giữ an toàn hoặc xóa theo quyết định chính sách), không coi đó là hệ quả đương nhiên của lỗi 401.

## 7. Từ phân loại lỗi đến trạng thái bền vững: ghi trước khi dừng

Sau một attempt thất bại, không đủ để ViewModel hiển thị Snackbar “Lỗi”. Trạng thái operation phải được **ghi vào Room** để tồn tại sau khi Activity đóng và WorkManager kết thúc.

### 7.1. Ghi WAITING_EDIT/WAITING_AUTH có điều kiện

Ví dụ repository xử lý một quyết định bị chặn, **chỉ khi worker còn là chủ lease** của operation:

```kotlin
// com.example.notes.data.SyncQueueRepository.kt
package com.example.notes.data

import com.example.notes.data.local.QueueState
import com.example.notes.data.local.SyncDatabase
import com.example.notes.sync.FailureDecision

class SyncQueueRepository(
    private val db: SyncDatabase
) {
    suspend fun markBlocked(
        accountId: String,
        operationId: String,
        workerId: String,
        decision: FailureDecision.Block,
        httpCode: Int?,
        nowMs: Long
    ): Boolean {
        val allowed = setOf(
            QueueState.WAITING_AUTH,
            QueueState.WAITING_PERMISSION,
            QueueState.WAITING_EDIT,
            QueueState.WAITING_RESOLUTION,
            QueueState.WAITING_RESOURCE_DECISION,
            QueueState.BLOCKED_CLIENT_ERROR,
            QueueState.PAUSED_RETRY_LIMIT
        )
        require(decision.state in allowed)

        return db.syncOperationDao().finishAttempt(
            accountId = accountId,
            operationId = operationId,
            workerId = workerId,
            newStatus = decision.state,
            reason = decision.reason,
            httpCode = httpCode,
            nextAttemptAtMs = null,
            nowMs = nowMs
        ) == 1
    }
}
```

Nếu `markBlocked()` trả false, caller **không được báo thành công dừng operation đó** mà không tìm nguyên nhân; có thể lease đã bị worker khác chiếm, operation bị người dùng xóa hoặc đã ACK. Cần đối soát trạng thái Room hiện thời và đảm bảo không còn một Worker khác tự gửi cùng payload. Trong ví dụ, `finishAttempt()` là một lệnh UPDATE nguyên tử nên không cần bọc transaction riêng để đổi đúng hàng; với việc đồng thời ghi metadata note/hiển thị UI hoặc trạng thái tài khoản, dùng `db.withTransaction` để bảo toàn các bất biến liên bảng.

### 7.2. Tại sao phải ghi lỗi trước khi trả WorkManager Result?

Hai trình tự có kết quả khác nhau:

```text
ĐÚNG:
HTTP 422 → Room cập nhật WAITING_EDIT + INVALID_USER_INPUT
            → Worker hoàn tất lần chạy
            → Compose nhận Flow và hiện nút Sửa

SAI:
HTTP 422 → Worker trả Result.failure()
            → process bị hủy / UI chưa đọc WorkInfo
            → Room vẫn ghi IN_FLIGHT
            → app không biết user cần làm gì
```

Trong mô hình này, **Room là nguồn sự thật cho lý do bị chặn**; WorkManager `WorkInfo` chỉ mô tả vòng đời của một request công việc nền. Có thể một WorkRequest xử lý nhiều operation khác nhau, vì vậy trạng thái worker **không tương ứng một-một** với trạng thái từng ghi chú.

### 7.3. Giữ ranh giới giữa “bị chặn” và “đã được ACK”

Khi 422/401/412:

- Không xóa hàng outbox.
- Không tăng `acknowledgedRevision` hay `serverVersion` chỉ vì phát hiện lỗi.
- Không thay title/body local bằng response server.
- Không phát lại operation cùng payload/base sai sau khi đã đánh dấu `WAITING_EDIT`/`WAITING_RESOLUTION`.
- Khi user sửa dữ liệu, tạo operation mới hoặc thực hiện thao tác thay thế có transaction; **operationId cũ không được dùng cho payload khác**.

Nếu app chỉ lưu lỗi vào ViewModel và kết thúc Worker, sau process death người dùng sẽ mất thông điệp và hàng đợi có thể nằm mãi ở trạng thái `IN_FLIGHT`. Vì vậy lý do chặn phải là dữ liệu bền, và cần cơ chế phục hồi lease cho các trường hợp worker chết khi chưa biết kết quả mạng.

## 8. WorkManager: trả đúng Result và ngăn vòng retry vô ích

WorkManager có ba kết quả thường dùng trong `CoroutineWorker.doWork()`:

| Kết quả | Ý nghĩa ở tầng WorkManager | Dùng khi nào trong bài? |
| --- | --- | --- |
| `Result.success()` | WorkRequest hiện tại hoàn tất thành công theo **phạm vi nhiệm vụ đã định nghĩa**. | Queue đã drain hết việc có thể xử lý **hoặc** đã lưu trạng thái bị chặn và không còn việc phù hợp phải retry ở lượt này. Không đồng nghĩa mọi operation đã ACK. |
| `Result.retry()` | WorkManager sẽ lập lịch thử lại WorkRequest theo backoff/constraints. | Có lỗi **có thể tự phục hồi** mà vẫn còn một request cần gửi; trạng thái outbox giữ và có thể resume. |
| `Result.failure()` | WorkRequest thất bại và **không tự retry** theo cơ chế backoff thông thường. | Lỗi không thể xử lý ở phạm vi chính Worker, ví dụ input bị sai nặng và đã ghi đủ trạng thái bền phù hợp; không dùng làm nơi lưu lý do lỗi người dùng duy nhất. |

**Lựa chọn có chủ đích:** khi worker đã cập nhật một operation thành `WAITING_AUTH`, có thể trả `Result.success()` vì **nhiệm vụ phân loại/dừng lượt xử lý này đã hoàn tất**. Điều đó không nói rằng tài liệu đã được sync; Room vẫn giữ operation đang chờ user. Nếu use case cần báo WorkInfo là “failed”, `Result.failure()` cũng có thể được dùng sau khi lưu trạng thái, nhưng phải bảo đảm UI không dựa vào “worker failed” làm lý do duy nhất và không tự re-enqueue bởi một observer khác.

### 8.1. Worker orchestration bằng kết quả domain rõ ràng

Thay vì để Worker tự biết mọi SQL, tạo use case:

```kotlin
// com.example.notes.sync.QueueDrainOutcome.kt
package com.example.notes.sync

sealed interface QueueDrainOutcome {
    // Không còn operation runnable trong lượt này.
    // Có thể vẫn còn các operation WAITING_USER.
    data object NoRunnableWork : QueueDrainOutcome

    // Có lỗi transient còn có thể phục hồi tự động.
    data object RetryTransient : QueueDrainOutcome

    // Lỗi cấu hình công việc không thể xử lý ở worker.
    data object InvalidWorkInput : QueueDrainOutcome
}

interface SyncQueueDrain {
    suspend fun runForAccount(accountId: String): QueueDrainOutcome
}
```

```kotlin
// com.example.notes.sync.SyncQueueWorker.kt
package com.example.notes.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

class SyncQueueWorker(
    context: Context,
    params: WorkerParameters,
    private val drain: SyncQueueDrain
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()

        return try {
            when (drain.runForAccount(accountId)) {
                QueueDrainOutcome.NoRunnableWork ->
                    Result.success()
                QueueDrainOutcome.RetryTransient ->
                    Result.retry()
                QueueDrainOutcome.InvalidWorkInput ->
                    Result.failure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
```

**Đây là cấu trúc học tập**, không phải Worker có thể chạy ngay mà không cấu hình. Vì constructor nhận `drain`, app cần `WorkerFactory`/Hilt WorkManager integration hoặc cơ chế DI tương thích để tạo instance. `runForAccount()` chịu trách nhiệm đọc Room, claim operation, gửi HTTP, phân loại, ghi trạng thái/ACK và điều phối các operation khác.

### 8.2. Một WorkRequest có thể xử lý nhiều operation

Giả sử account A có:

```text
op-101 (note-42): WAITING_EDIT        ← không runnable
op-102 (note-78): PENDING             ← độc lập
op-103 (note-79): RETRY_SCHEDULED     ← chưa tới thời điểm
op-104 (note-90): PENDING             ← độc lập
```

Queue drainer có thể bỏ qua op-101, xử lý op-102/op-104, sau đó trả `NoRunnableWork`. Không được kết luận **“toàn tài khoản đã đồng bộ”** chỉ vì WorkRequest trả success. Các operation bị chặn vẫn tồn tại trong Room để UI hiển thị và để tiếp tục khi điều kiện đã thay đổi.

Nếu một operation cùng ghi chú có phụ thuộc vào operation đang bị chặn, drainer phải **không nhảy qua nó** chỉ vì truy vấn `nextRunnable` trả hàng khác. Ví dụ `op-105` của `note-42` cần dựa vào kết quả của `op-101`; phải bảo đảm thứ tự theo note hoặc đánh dấu phụ thuộc. Truy vấn DAO ở mục 4 **chưa tự giải quyết** dependency giữa nhiều operations; production cần thêm quy tắc chọn phần tử sẵn sàng.

### 8.3. Enqueue unique work không thay cho phân loại lỗi

```kotlin
// com.example.notes.sync.SyncScheduler.kt
package com.example.notes.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.Data
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class SyncScheduler(context: Context) {
    private val manager = WorkManager.getInstance(context)

    fun scheduleAccount(accountId: String) {
        val request = OneTimeWorkRequestBuilder<SyncQueueWorker>()
            .setInputData(
                Data.Builder().putString("accountId", accountId).build()
            )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30,
                TimeUnit.SECONDS
            )
            .build()

        manager.enqueueUniqueWork(
            "sync-account-" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

**Hai lưu ý khi áp dụng:**

1. `ExistingWorkPolicy.KEEP` tránh tạo một chuỗi work mới nếu một unique work còn đang pending/running, nhưng nếu một thay đổi mới được commit **trong lúc work cũ sắp hoàn thành**, có thể bị bỏ một tín hiệu enqueue. Drainer cần đọc queue đến trạng thái ổn định và/hoặc có bước reconciliation/scheduling khi app khởi chạy, sau khi ghi mới hay khi worker kết thúc. Không giả định `KEEP` tự bảo đảm mọi operation mới được xử lý.
2. `NetworkType.CONNECTED` chỉ xác nhận hệ thống báo có mạng, **không bảo đảm backend reachable hoặc token hợp lệ**. Khi 401/422, thêm constraints mạng không sửa được lỗi. Cũng không đưa access token vào `InputData`; worker cần lấy credential hợp lệ của đúng account khi chạy.

Với `Retry-After`, WorkManager không mặc nhiên biến mọi giá trị header thành lịch tùy ý đúng theo yêu cầu server. Cần tính thời điểm được phép gửi tiếp, lưu `nextAttemptAtMs` và điều phối lịch thích hợp, kết hợp backoff WorkManager và giới hạn của hệ thống. Tránh vòng “WorkRequest kết thúc success rồi enqueue ngay lại” khi chưa tới thời điểm retry — đó chỉ là busy loop dưới tên khác.

## 9. Tiếp tục đúng lúc: đăng nhập lại, sửa dữ liệu và giải quyết xung đột

Vòng đời không kết thúc ở việc ghi `WAITING_AUTH` hoặc `WAITING_EDIT`. Phải định nghĩa **sự kiện nào cho phép chuyển lại PENDING**, ai phát sự kiện đó, điều kiện xác minh và xử lý operation cũ. Nếu chỉ có nút “Thử lại” gọi `WorkManager.enqueue` nhưng Room vẫn giữ `WAITING_EDIT`, drainer đúng cách sẽ không xử lý nó — đây là **hành vi an toàn**, không phải lỗi.

### 9.1. Sau đăng nhập lại đúng tài khoản

Luồng đề xuất:

```text
Room WAITING_AUTH(accountId=acct-A, operationId=op-101)
                  │
                  ▼
Compose: "Cần đăng nhập lại tài khoản A"
                  │ người dùng chọn
                  ▼
Auth flow xác thực thành công
                  │
                  ▼
Kiểm tra session identity == acct-A
                  │ không khớp: giữ WAITING_AUTH
                  │ khớp
                  ▼
Transaction Room: WAITING_AUTH → PENDING
                  │
                  ▼
Enqueue queue sync đúng tài khoản A
                  │
                  ▼
Worker đọc lại operation/snapshot và kiểm tra quyền
```

Một DAO cập nhật theo điều kiện, dùng **chỉ sau khi tầng auth đã xác nhận phiên A hợp lệ**, có thể là:

```kotlin
// Phương thức thêm vào SyncOperationDao.
@Query("""
    UPDATE sync_operations
    SET status = 'PENDING',
        blockingReason = NULL,
        lastHttpCode = NULL,
        nextAttemptAtMs = NULL,
        updatedAtMs = :nowMs
    WHERE accountId = :accountId
      AND status = 'WAITING_AUTH'
""")
suspend fun resumeAfterSuccessfulSignIn(
    accountId: String,
    nowMs: Long
): Int
```

Đây là phương thức **được gọi bởi application use case**, không phải code mà bất kỳ nút UI nào được phép chạy. Nó chỉ đổi trạng thái operations đang WAITING_AUTH của đúng account; không biến 403, conflict hay lỗi validation thành runnable. Nếu server vẫn trả 401/403 sau đăng nhập hợp lệ, operation lại chuyển vào trạng thái cần người dùng/hỗ trợ xử lý, không tạo vòng retry.

### 9.2. Sau lỗi validation: dữ liệu mới cần operation mới

Giả sử `op-101` gửi tiêu đề rỗng và API trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "VALIDATION_ERROR",
  "fields": {
    "title": "Tiêu đề phải có ít nhất một ký tự"
  }
}
```

Người dùng mở ghi chú và sửa thành **“Lịch họp tuần tới”**. Không được chỉ đổi trạng thái `op-101: WAITING_EDIT → PENDING` mà giữ snapshot tiêu đề rỗng. Có hai cách hợp lệ, tùy chính sách lịch sử:

1. **Thay thế operation cũ có lưu dấu:** transaction Room đánh dấu op-101 là `SUPERSEDED/RESOLVED` (hoặc lưu audit và xóa hàng nếu thiết kế cho phép), cập nhật ghi chú mới rồi tạo **op-102** với `operationId` mới, payload đúng và phiên bản nền hợp lệ.
2. **Hủy và tạo mới rõ ràng:** đóng operation cũ trong một transaction cùng với việc thêm operation mới; không để drainer còn khả năng gửi cả hai, đồng thời không xóa bản nháp trước khi thao tác thay thế thành công.

Nếu ứng dụng cho phép sửa nội dung trước khi backend báo lỗi, cần làm rõ khi nào một snapshot được coi là **đã bắt đầu gửi** và không bao giờ tái sử dụng idempotency key cho nội dung khác. Nếu lỗi do **cấu trúc request của app**, user không có trường nào có thể sửa; khi đó phải vào `BLOCKED_CLIENT_ERROR` chứ không hiển thị form validation giả.

### 9.3. Sau 409/412: version nền phải được hòa giải

Ví dụ A tạo operation dựa trên server version `v7`, nhưng thiết bị B đã sửa ghi chú lên `v8`. Retry mãi với `If-Match: "v7"` không làm phiên bản v7 trở lại. Luồng phù hợp:

1. Giữ **local snapshot và toàn bộ thay đổi chưa gửi** trong Room; đánh dấu `WAITING_RESOLUTION`.
2. Tải bản mới nhất từ server với credential có quyền, lưu **conflict snapshot riêng** để so sánh; không upsert thẳng vào bản local đang chỉnh.
3. Cho người dùng chọn **giữ bản server**, **giữ bản local** hoặc **hợp nhất**; giải thích tác động tới nội dung chưa đồng bộ.
4. Khi người dùng chọn giữ local hoặc hợp nhất, tạo **operation mới** dựa trên serverVersion hiện hành. Nếu version đã tiếp tục thay đổi trong lúc hòa giải, server có thể trả conflict lần nữa và cần đối soát lại.
5. Khi người dùng chọn bỏ local, đánh dấu **discard** rõ ràng; không tự tăng `acknowledgedRevision` như thể server đã ACK một nội dung chưa từng nhận.

Đây là một **quyết định người dùng** hoặc một chính sách merge đã được sản phẩm công bố, không phải “retry thêm ba lần”. Nếu ghi chú chứa thông tin quan trọng, tránh dùng **last-write-wins âm thầm**.

### 9.4. Sau 403/404: quyền và tài nguyên cần quyết định riêng

Nếu tài khoản A không có quyền ghi, việc A đăng nhập lại **không nhất thiết** khôi phục quyền. UI có thể hiển thị “Bạn không còn quyền sửa ghi chú này” và cho người dùng xuất/bảo lưu nội dung local theo chính sách, hoặc liên hệ người quản lý tài nguyên. Không cố gửi dữ liệu bằng credential tài khoản khác.

Nếu server báo ghi chú không còn tồn tại, đừng tự POST tạo một ghi chú mới với ID cũ chỉ để làm queue trống. Người dùng có thể chọn lưu thành **bản sao mới** theo endpoint/hợp đồng CREATE riêng. Hành động đó phải cấp operationId mới và quyết định rõ dữ liệu nào được giữ.

## 10. ViewModel và Compose: lỗi nào cần nút hành động nào?

Room phát `Flow<List<SyncOperationEntity>>` của các operation bị chặn. ViewModel biến nó thành StateFlow cho màn hình; Composable chỉ hiển thị **mô tả và hành động thích hợp**, không điều khiển HTTP/retry trực tiếp. Hành động đăng nhập lại phải đi qua tầng authentication; hành động sửa ghi chú phải mở editor, rồi chỉ resume khi đã có payload hợp lệ.

### 10.1. ViewModel quan sát vấn đề của một tài khoản

```kotlin
// com.example.notes.ui.SyncAttentionViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.local.SyncDatabase
import com.example.notes.data.local.SyncOperationEntity
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class SyncAttentionViewModel(
    accountId: String,
    db: SyncDatabase
) : ViewModel() {
    val blocked: StateFlow<List<SyncOperationEntity>> =
        db.syncOperationDao()
            .observeBlocked(accountId)
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                emptyList()
            )
}
```

Ví dụ giữ accountId cố định **trong scope của ViewModel**. Khi người dùng đổi tài khoản, app phải hủy/recreate scope và đảm bảo state cũ của A không xuất hiện ở màn B. Nếu ứng dụng dùng một ViewModel sống qua nhiều phiên, cần `flatMapLatest` theo session đã xác thực, đồng thời gate UI theo account hiện hành để không hiển thị snapshot cũ tạm thời.

### 10.2. Tạo thông điệp theo lý do chặn

```kotlin
// com.example.notes.ui.SyncProblemText.kt
package com.example.notes.ui

import com.example.notes.data.local.QueueState
import com.example.notes.data.local.SyncOperationEntity

data class SyncProblemText(
    val description: String,
    val actionLabel: String?
)

fun problemText(op: SyncOperationEntity): SyncProblemText =
    when (op.status) {
        QueueState.WAITING_AUTH ->
            SyncProblemText(
                "Cần đăng nhập lại để đồng bộ ghi chú.",
                "Đăng nhập lại"
            )
        QueueState.WAITING_PERMISSION ->
            SyncProblemText(
                "Tài khoản hiện không có quyền sửa ghi chú này.",
                "Xem phương án xử lý"
            )
        QueueState.WAITING_EDIT ->
            SyncProblemText(
                "Dữ liệu cần được sửa trước khi gửi lên máy chủ.",
                "Sửa ghi chú"
            )
        QueueState.WAITING_RESOLUTION ->
            SyncProblemText(
                "Có phiên bản khác trên máy chủ cần được hòa giải.",
                "Giải quyết xung đột"
            )
        QueueState.WAITING_RESOURCE_DECISION ->
            SyncProblemText(
                "Ghi chú trên máy chủ không còn sẵn sàng.",
                "Xem phương án xử lý"
            )
        QueueState.PAUSED_RETRY_LIMIT ->
            SyncProblemText(
                "Đã tạm dừng sau nhiều lần thử không thành công.",
                "Thử lại có kiểm soát"
            )
        QueueState.BLOCKED_CLIENT_ERROR ->
            SyncProblemText(
                "Không thể gửi do lỗi ứng dụng hoặc hợp đồng API.",
                "Xem hỗ trợ"
            )
        else ->
            SyncProblemText("Đang xử lý đồng bộ.", null)
    }
```

Không hiển thị nguyên error body hoặc access token, và không dùng `blockingReason` như một chuỗi bất kỳ từ server gắn thẳng vào UI. Nên chuẩn hóa mã lỗi, ánh xạ sang **chuỗi đã địa phương hóa** và chỉ hiện field errors có thể sửa. Với tài liệu riêng tư, không hiển thị nội dung ghi chú trong notification khi người dùng chưa mở khóa/đăng nhập đúng phiên.

### 10.3. Màn hình Compose cho các mục cần chú ý

```kotlin
// com.example.notes.ui.SyncAttentionScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.notes.data.local.QueueState
import com.example.notes.data.local.SyncOperationEntity

@Composable
fun SyncAttentionScreen(
    viewModel: SyncAttentionViewModel,
    onSignIn: (String) -> Unit,
    onEdit: (SyncOperationEntity) -> Unit,
    onResolve: (SyncOperationEntity) -> Unit,
    onSeeOptions: (SyncOperationEntity) -> Unit,
    onManualRetry: (SyncOperationEntity) -> Unit
) {
    val blocked by viewModel.blocked.collectAsStateWithLifecycle()

    Column(modifier = Modifier.padding(16.dp)) {
        Text("Các thay đổi cần chú ý")
        if (blocked.isEmpty()) {
            Text("Không có thao tác đang chờ người dùng.")
        } else {
            LazyColumn(
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                items(
                    items = blocked,
                    key = { it.accountId + ":" + it.operationId }
                ) { op ->
                    val problem = problemText(op)
                    Column(
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Text("Ghi chú: " + op.noteId)
                        Text(problem.description)
                        if (problem.actionLabel != null) {
                            Button(
                                onClick = {
                                    when (op.status) {
                                        QueueState.WAITING_AUTH ->
                                            onSignIn(op.accountId)
                                        QueueState.WAITING_EDIT ->
                                            onEdit(op)
                                        QueueState.WAITING_RESOLUTION ->
                                            onResolve(op)
                                        QueueState.PAUSED_RETRY_LIMIT ->
                                            onManualRetry(op)
                                        else -> onSeeOptions(op)
                                    }
                                }
                            ) {
                                Text(problem.actionLabel)
                            }
                        }
                    }
                }
            }
        }
    }
}
```

Các callback cần được nối với **hành động thực** của app:

- `onSignIn`: mở luồng auth, **không** tự đổi status ngay khi nút được bấm.
- `onEdit`: mở màn sửa dữ liệu; sau khi lưu payload mới theo contract, use case thay thế operation rồi mới enqueue.
- `onResolve`: mở màn so sánh local/server, không âm thầm gửi lại bản cũ.
- `onManualRetry`: kiểm tra lại điều kiện/giới hạn và nhận một hành động retry có chủ đích; không bật lại mọi lỗi khác.
- `onSeeOptions`: đưa ra phương án xử lý quyền/tài nguyên/ hỗ trợ, tránh “Retry” mù.

**Trải nghiệm truy cập:** nội dung nút và text cần có ý nghĩa với TalkBack, không chỉ dùng biểu tượng màu đỏ. Khi font lớn, danh sách phải cuộn được và hành động vẫn truy cập được. Nếu có hàng nghìn operations, nên nhóm hoặc dùng danh sách phân trang; ví dụ hiện toàn bộ chỉ để giải thích dữ liệu qua Flow.

### 10.4. Trạng thái đồng bộ và trạng thái lưu cục bộ là hai điều khác nhau

Khi người dùng sửa ghi chú chưa hợp lệ rồi bấm Lưu, ứng dụng có thể:

- Lưu **draft mới vào Room** để bảo vệ nội dung người dùng, nếu chính sách cho phép.
- Chưa gửi lên server; operation trước đó vẫn ở `WAITING_EDIT` hoặc được thay thế hợp lệ trong transaction.
- Hiển thị **“Đã lưu trên thiết bị — Cần sửa trước khi đồng bộ”** thay vì “Đã đồng bộ”.

Việc server chưa nhận không đồng nghĩa ghi chú biến mất. Tách thông báo **lưu trên máy** và **đồng bộ lên máy chủ** giúp người dùng tự tin rằng bản nháp của họ chưa bị mất, đồng thời hiểu công việc còn cần làm.

## 11. Retry có giới hạn: backoff, Retry-After và kết quả không chắc chắn

Lỗi mạng có thể tự hết nhưng **không nên retry vô hạn không kiểm soát**. Cần phân biệt việc hệ thống quyết định khi nào thử lại với việc product quyết định còn được phép thử bao nhiêu lần và khi nào phải cho người dùng biết.

### 11.1. Backoff là giảm nhịp, không phải chữa mọi lỗi

Với chiến lược exponential backoff, các khoảng thử minh họa có thể là 30 giây, 60 giây, 120 giây, 240 giây; thời điểm thực tế do WorkManager và hệ thống điều phối, có thể trễ vì constraints, tiết kiệm pin hoặc mạng. **Không cam kết Worker chạy đúng tại giây được tính toán**.

Nếu API trả HTTP 429 cùng `Retry-After`, client nên tôn trọng hạn mức theo contract. Header có thể biểu diễn **số giây trì hoãn** hoặc **ngày HTTP**, cần parse có kiểm tra và xử lý giá trị vô lý; không ép chuỗi nào cũng thành integer bằng cách lấy mặc định 0. Với thời điểm server tuyệt đối, clock của thiết bị có thể lệch; cần chính sách thời gian nhất quán và giới hạn bảo vệ.

| Attempt | Kết quả ví dụ | Quyết định |
| ---: | --- | --- |
| 1 | Timeout, chưa có ACK. | Giữ request, retry theo backoff. |
| 2 | HTTP 503. | Còn retry được, không xóa outbox. |
| 3 | HTTP 429 + `Retry-After`. | Đợi tối thiểu theo chính sách server/rate limit; không gửi dồn. |
| 4 | HTTP 200 theo contract ACK. | Ghi ACK đúng operation, kết thúc. |
| Trường hợp khác | Lặp lỗi tạm quá ngưỡng sản phẩm. | `PAUSED_RETRY_LIMIT`, giữ dữ liệu và cho hành động retry có chủ đích. |

Một **ngưỡng tối đa** như 5 hoặc 8 attempt chỉ là **chính sách ví dụ**, không phải giới hạn mặc định của Android. Nên tính cả số lần thử được lưu trong Room vì WorkRequest mới có thể có bộ đếm `runAttemptCount` mới; tránh reset giới hạn mỗi khi app khởi động hoặc re-enqueue.

### 11.2. Giới hạn tự retry khác dừng vì lỗi phải sửa

- HTTP 422 với field không hợp lệ: **không cần đợi hết 5 lần**; dừng ngay lần đầu có bằng chứng, chờ người dùng sửa.
- HTTP 401 không thể refresh: **không cần thử lại mỗi 30 giây**; chờ user xác thực đúng tài khoản.
- HTTP 412 version mismatch: **không tăng attempt để mong version cũ tự hợp lệ**; chuyển xử lý conflict.
- HTTP 503 kéo dài: có thể thử một số lần rồi `PAUSED_RETRY_LIMIT` để tránh tốn pin/mạng; đây không phải lỗi validation, nên nút hành động là “Thử lại khi có thể” hoặc “Kiểm tra kết nối”, không phải “Sửa ghi chú”.

Nếu server trả response quá hạn 202/processing, phải thực hiện **đối soát trạng thái operation** theo contract; đừng chỉ để Worker retry việc tạo cùng thao tác nếu API không hỗ trợ idempotency.

### 11.3. Timeout sau khi server commit: không được tạo operationId mới

Một tình huống khó:

```text
Worker gửi PATCH note-42
Idempotency-Key: op-101
If-Match: "v7"
                 │
                 ▼
Server COMMIT, trả version "v8"
                 │
             Response bị mất
                 │
                 ▼
Worker nhận IOException/timeout
Room vẫn chưa có ACK (outbox op-101 chưa xóa)
                 │
                 ▼
Retry op-101 CÙNG payload và baseVersion
                 │
                 ▼
Server nhận diện request trùng, trả kết quả đã lưu
Client mới ghi ACK version v8 trong Room
```

Để điều này đúng, backend phải có **idempotency contract**: khóa ràng buộc với tài khoản/tài nguyên/payload và lưu kết quả đủ lâu, hoặc có endpoint đối soát cho client mutation ID. Nếu backend chỉ kiểm tra `If-Match: "v7"` mà không nhớ `op-101` đã commit, lần retry có thể trả 412 dù chính op-101 đã được áp dụng. Khi đó client không thể kết luận tự động đó là conflict thật với thiết bị khác nếu chưa đối soát.

**ACK phải được ghi trong transaction cùng việc đánh dấu/xóa đúng operation**, không phải chỉ dựa trên việc Retrofit nhận 200. Nếu người dùng đã sửa ghi chú lên localRevision mới hơn trong lúc op-101 gửi, ACK cũ không được xóa thay đổi mới hoặc hiển thị trạng thái đã đồng bộ hết.

### 11.4. Những tín hiệu cần ghi cho vận hành

Có thể thu thập **thống kê tổng hợp** mà không lộ nội dung nhạy cảm:

- Số operation theo `status` và `blockingReason`.
- Độ tuổi hàng đợi, thời gian từ local save tới ACK.
- Số lần retry theo nhóm lỗi mạng, rate limit, server 5xx.
- Tỷ lệ 401 phục hồi sau refresh so với tỷ lệ phải đăng nhập lại.
- Tỷ lệ conflict 409/412 cần người dùng hòa giải.
- Tỷ lệ operations bị kẹt `IN_FLIGHT` sau khi lease hết hạn.

Không log access token, full request body ghi chú, full URI đính kèm, mã phiên chứa bí mật hoặc nội dung error response tùy ý. Với nhiều tài khoản, metric và luồng hỗ trợ phải tôn trọng phân vùng account/tenant.

## 12. Process death, lease, nhiều worker và dữ liệu đến muộn

### 12.1. IN_FLIGHT còn lại sau khi app bị hủy

Giả sử worker đã cập nhật Room `IN_FLIGHT` nhưng process bị hệ thống thu hồi trước khi gửi hoặc trước khi nhận response. Lần mở app mới không thể suy rằng request chắc chắn thất bại, vì server **có thể đã commit**. Cần một cơ chế **recovery**:

1. Quét những operation `IN_FLIGHT` có lease hết hạn theo quy tắc sản phẩm.
2. Kiểm tra có work/request còn sống hay không; tránh hai consumer cùng xử lý vì scheduler chậm.
3. Nếu có thể, tra cứu trạng thái operation bằng operationId ở backend trước khi gửi lại.
4. Nếu cần retry, giữ **operationId, payload và baseServerVersion** đã dùng lần đầu.
5. Khi ACK đến, update đúng operation và revision trong Room; không coi ACK của worker cũ là quyền ghi đè state mới của người dùng.

**Lease là cơ chế chống tranh chấp cục bộ, không là khóa phân tán hoàn hảo.** Worker có thể bị tạm dừng lâu hơn dự kiến, mạng có thể chậm bất thường hoặc nhiều process cùng truy cập Room. Cần thiết kế lease timeout/renewal và kiểm tra owner tại mỗi bước ghi trạng thái; backend idempotency và kiểm tra version vẫn là lớp bảo vệ cần thiết.

### 12.2. Hai worker cùng đụng operation

Sự kiện:

```text
W1 đọc op-101 PENDING
W2 đọc op-101 PENDING
W1 UPDATE claim → 1 hàng thành công
W2 UPDATE claim → 0 hàng
W1 được gửi
W2 phải dừng/đọc lại, KHÔNG gửi request vừa đọc
```

Nếu W1 nhận HTTP 422 và ghi `WAITING_EDIT`, W2 không được dùng kết quả lỗi mạng cũ để chuyển lại `RETRY_SCHEDULED`. Điều kiện `status = 'IN_FLIGHT' AND leaseOwner = :workerId` trong DAO giúp chặn stale writer thông thường, nhưng vẫn cần xử lý khi W1 và W2 có cùng owner ID do cấu hình sai; owner cần **đủ duy nhất cho lần claim**.

### 12.3. Nhiều operation cùng ghi chú có phụ thuộc thứ tự

Giả sử `op-101` sửa title rev1, `op-102` sửa body rev2 của cùng ghi chú. Nếu `op-101` ở `WAITING_EDIT`, worker **không được tự gửi op-102** với `baseServerVersion` của rev1 chưa ACK và coi đã xong. Một thiết kế phải chọn rõ:

- **Tuần tự theo note/revision:** chỉ operation đầu tiên chưa kết thúc của một ghi chú được gửi; các operation sau đợi.
- **Gộp pending chưa gửi:** tạo snapshot mới đại diện nội dung cuối, nhưng phải có quy tắc thay thế operation ID/audit, và không thay operation đã bắt đầu gửi.
- **Operation có phụ thuộc rõ:** mỗi operation biết predecessor cần được ACK/resolved trước khi runnable.

Đơn thuần `SELECT status = 'PENDING' ORDER BY createdAtMs LIMIT 1` trong một queue toàn account có thể **bỏ qua operation bị chặn** và chọn một operation sau cùng note. Bởi vậy DAO `nextRunnable()` ở mục 4 là ví dụ truy vấn **thô**, phải được kết hợp với kiểm tra dependency khi triển khai thật.

### 12.4. Khi người dùng bấm “Sửa” đúng lúc worker đang gửi

Không nên cho một thao tác sửa payload in-place trên bản operation đang `IN_FLIGHT`. Có thể:

1. Giữ một bản draft riêng trong Room/UI.
2. Lưu sửa đổi thành **revision mới và operation mới** với ID mới.
3. Đợi ACK hoặc conflict của operation trước, sau đó xử lý operation mới dựa trên serverVersion mới nhất.
4. Nếu người dùng yêu cầu hủy, phối hợp dừng work/lease và đối soát kết quả HTTP đã có thể commit trước khi discard; `cancelWorkById()` không đảo ngược request đã tới server.

Điều này giữ ranh giới giữa **điều người dùng vừa sửa** và **request mạng đã phát**. Nếu không, retry cùng operationId nhưng body khác là vi phạm idempotency contract và có thể gây lỗi khó phục hồi.

### 12.5. Khác biệt giữa force-stop và process bị hệ thống thu hồi

Khi kiểm thử phục hồi, `adb shell am force-stop` có tác động riêng đến việc chạy nền và lịch WorkManager. Nó không hoàn toàn tương đương trường hợp Android tự kill process do thiếu bộ nhớ. Hãy ghi cụ thể cách mô phỏng, phiên bản Android, trạng thái kết nối và thời điểm worker được phép chạy lại. Không viết test kỳ vọng WorkManager **luôn chạy ngay** khi Wi-Fi bật, vì có constraints, backoff và giới hạn pin/nền.

### 12.6. Thêm một lớp xác minh khi mở lại ứng dụng

Ứng dụng có thể thực hiện reconciliation có giới hạn:

```text
App mở / phiên được xác nhận
    │
    ├── PENDING → có thể enqueue nếu hợp lệ
    ├── RETRY_SCHEDULED → kiểm tra nextAttemptAtMs
    ├── IN_FLIGHT hết lease → đối soát/recover
    ├── WAITING_AUTH → chỉ chờ đăng nhập đúng account
    ├── WAITING_EDIT → hiện yêu cầu sửa dữ liệu
    ├── WAITING_RESOLUTION → hiện màn hòa giải
    ├── WAITING_PERMISSION → không spam request cũ
    └── PAUSED_RETRY_LIMIT → chờ hành động/điều kiện theo chính sách
```

Không biến mọi trạng thái về `PENDING` khi app khởi động: như vậy toàn bộ cơ chế **dừng thử lại** sẽ bị vô hiệu hóa.

## 13. Kiểm thử phân loại, dừng retry và mở lại khi đủ điều kiện

Một bộ test có ý nghĩa phải chứng minh **cả hai chiều**: operation bị chặn **không còn tự gửi**, nhưng sau hành động hợp lệ của người dùng, operation **có thể tiếp tục** mà không mất dữ liệu. Test đơn giản “Worker trả Failure khi 422” là chưa đủ.

### 13.1. Ma trận kiểm thử theo tín hiệu

| Ca | Sự kiện | Trạng thái Room sau xử lý | WorkManager / UI |
| --- | --- | --- | --- |
| A | Mất mạng trước khi gửi. | `RETRY_SCHEDULED`, payload và operationId không đổi. | Retry/backoff; UI “Chờ đồng bộ”. |
| B | Server 503. | `RETRY_SCHEDULED` với lần thử tăng. | Có thể retry, không hiện form sửa. |
| C | Server 429 + Retry-After hợp lệ. | Lưu thời điểm thử lại phù hợp. | Không gửi trước hạn do server quy định. |
| D | HTTP 401, refresh thành công. | Operation vẫn có thể gửi với credential mới của đúng account. | Retry có giới hạn, không buộc đăng nhập lại. |
| E | HTTP 401, refresh token bị thu hồi. | `WAITING_AUTH`, reason `TOKEN_REVOKED`. | Lượt work kết thúc không retry mù; UI có nút đăng nhập. |
| F | Người dùng đăng nhập nhầm account B. | Operation account A vẫn `WAITING_AUTH`. | Không enqueue A bằng token B. |
| G | Người dùng đăng nhập lại đúng account A. | `WAITING_AUTH → PENDING` sau khi xác minh session. | Enqueue lại, không thay operationId/payload. |
| H | HTTP 422 với title rỗng. | `WAITING_EDIT`, lưu mã lỗi cụ thể. | Không tự retry; UI mở editor. |
| I | User sửa title hợp lệ. | Operation lỗi cũ được đóng/thay thế, operation mới `PENDING`. | Gửi **payload mới với operationId mới**. |
| J | HTTP 400 do ứng dụng thiếu header. | `BLOCKED_CLIENT_ERROR`. | Không đổ lỗi cho người nhập, cung cấp thông tin hỗ trợ. |
| K | HTTP 412 khi serverVersion đã đổi. | `WAITING_RESOLUTION`, giữ local draft. | Hiển thị bản local/server và lối hòa giải. |
| L | HTTP 403. | `WAITING_PERMISSION`. | Không thử lại liên tục bằng cùng credential. |
| M | Server đã xóa ghi chú, trả 404. | `WAITING_RESOURCE_DECISION`. | Không tự tạo lại ghi chú. |
| N | Timeout sau khi server commit. | Vẫn chưa ACK; giữ operationId/base/payload. | Retry/đối soát idempotency, không tạo bản trùng. |
| O | Hai worker cùng claim. | Chỉ một claim trả 1 hàng. | Worker thua claim không gửi request. |
| P | Worker trả success sau khi chặn op lỗi nhưng có op khác độc lập. | Op lỗi vẫn WAITING; op độc lập có thể đã xử lý. | Không báo toàn bộ queue đã ACK. |
| Q | Process chết sau ghi WAITING_EDIT. | Room vẫn có reason, local payload. | UI hiện đúng trạng thái sau mở lại. |
| R | Reconciliation khi app mở. | Các state chặn **không tự chuyển PENDING**. | Không sinh vòng retry 401/422. |
| S | Retry vượt ngưỡng sản phẩm. | `PAUSED_RETRY_LIMIT`. | UI cho retry có chủ đích; không tự chạy vô tận. |
| T | App cập nhật Room schema. | Note và outbox cùng lý do chặn vẫn nguyên. | Migration không xóa dữ liệu pending. |

**Lưu ý:** các ca độc lập cần tạo dữ liệu ban đầu riêng. Không lấy kết quả “sau refresh token thành công” của ca D làm đầu vào ngầm cho ca E hoặc F; nếu không, test sẽ không chứng minh đúng tình huống cần thử.

### 13.2. Instrumented test Room: operation bị chặn không còn runnable

Ví dụ test trên emulator/thiết bị với Room in-memory. Test không gọi server thật; nó chứng minh SQL/state transition ở tầng lưu trữ:

```kotlin
// src/androidTest/.../SyncQueueRoomTest.kt
package com.example.notes.data.local

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class SyncQueueRoomTest {
    private lateinit var db: SyncDatabase
    private lateinit var dao: SyncOperationDao

    @Before
    fun setUp() {
        val context = ApplicationProvider
            .getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context,
            SyncDatabase::class.java
        ).build()
        dao = db.syncOperationDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun invalidDataStopsAutomaticRetryWithoutDeletingPayload() = runTest {
        val operation = SyncOperationEntity(
            accountId = "acct-A",
            operationId = "op-101",
            noteId = "note-42",
            localRevision = 1,
            payloadTitle = "",
            payloadBody = "Bản nháp giữ trên máy",
            baseServerVersion = "v7",
            createdAtMs = 1000L,
            updatedAtMs = 1000L
        )
        dao.insert(operation)

        assertEquals(1, dao.tryClaim(
            accountId = "acct-A",
            operationId = "op-101",
            workerId = "worker-1",
            leaseUntilMs = 10000L,
            nowMs = 2000L
        ))

        assertEquals(1, dao.finishAttempt(
            accountId = "acct-A",
            operationId = "op-101",
            workerId = "worker-1",
            newStatus = QueueState.WAITING_EDIT,
            reason = "INVALID_TITLE",
            httpCode = 422,
            nextAttemptAtMs = null,
            nowMs = 3000L
        ))

        assertNull(dao.nextRunnable("acct-A", 50000L))
        val saved = dao.find("acct-A", "op-101")!!
        assertEquals(QueueState.WAITING_EDIT, saved.status)
        assertEquals("INVALID_TITLE", saved.blockingReason)
        assertEquals("Bản nháp giữ trên máy", saved.payloadBody)

        val blocked = dao.observeBlocked("acct-A").first()
        assertTrue(blocked.any {
            it.operationId == "op-101" &&
                it.status == QueueState.WAITING_EDIT
        })
    }

    @Test
    fun wrongLeaseCannotOverrideUserAttentionState() = runTest {
        dao.insert(
            SyncOperationEntity(
                "acct-A", "op-101", "note-42", 1,
                "Tiêu đề", "Nội dung", "v7",
                createdAtMs = 1000L,
                updatedAtMs = 1000L
            )
        )
        assertEquals(
            1,
            dao.tryClaim("acct-A", "op-101",
                "worker-1", 10000L, 2000L)
        )
        assertEquals(
            1,
            dao.finishAttempt(
                "acct-A", "op-101", "worker-1",
                QueueState.WAITING_AUTH, "TOKEN_REVOKED",
                401, null, 3000L
            )
        )
        assertEquals(
            0,
            dao.finishAttempt(
                "acct-A", "op-101", "worker-2",
                QueueState.RETRY_SCHEDULED, "TIMEOUT",
                null, 4000L, 3500L
            )
        )
        assertEquals(
            QueueState.WAITING_AUTH,
            dao.find("acct-A", "op-101")!!.status
        )
    }
}
```

Test này xác nhận **lý do chặn được ghi bền trong Room** và DAO không chọn operation bị chặn như một tác vụ retry tự động. Nó chưa kiểm tra **kết nối mạng**, token refresh, server idempotency hay WorkManager scheduler. Những phần đó cần test tương ứng.

### 13.3. Kiểm thử WorkManager và API cùng nhau

Trong một test có fake backend và fake authentication:

1. Cho `SyncQueueDrain` gặp 422 → ghi WAITING_EDIT → Worker trả kết quả cuối theo chính sách, **không** retry request y nguyên.
2. Cho gặp 401, refresh thành công một lần → HTTP retry bằng token mới **đúng tài khoản**, operationId/payload không đổi.
3. Cho gặp 401, refresh bị thu hồi → WAITING_AUTH; observer UI thấy trạng thái và nút đăng nhập.
4. Mô phỏng user đăng nhập B trong khi A chờ → A vẫn bị chặn; đăng nhập A → A được requeue đúng.
5. Cho 429/503 → WorkRequest còn retryable, obey constraints/backoff; không mất outbox.
6. Cho 409/412 → WAITING_RESOLUTION; UI giữ dữ liệu local, không gọi PATCH lại trước khi hòa giải.
7. Cho server ACK nhưng mất HTTP response → retry cùng idempotency key; fake server trả lại kết quả cũ, Room ghi ACK một lần.
8. Sau process death/scheduler restart, xác minh WAITING_EDIT/AUTH không bị chuyển lại thành PENDING bởi code khởi tạo.

Có thể dùng các API kiểm thử WorkManager của phiên bản tương thích để điều khiển constraints và chạy Worker trong instrumented/unit test. **Không khẳng định đã test scheduling thật chỉ từ việc gọi trực tiếp `doWork()`**: cần xác nhận kết quả Room, WorkInfo và hành vi lên lịch theo môi trường thử nghiệm. Với server thật, kiểm tra backend có thực sự xử lý idempotency/ETag nguyên tử, không chỉ fake trả HTTP code theo kịch bản.

### 13.4. Kiểm thử giao diện và trợ năng

Với Compose UI test, chuẩn bị state:

- Một item WAITING_AUTH phải hiển thị mô tả cần đăng nhập và **hành động Đăng nhập lại**; nhấn nút chỉ bắt đầu auth flow, không tự đổi Room state.
- Một item WAITING_EDIT phải hiển thị **Sửa ghi chú**, không chỉ “Retry”.
- Một item WAITING_RESOLUTION phải có đường đến giao diện so sánh/merge.
- Khi WorkManager retry network, UI có trạng thái “Chờ đồng bộ” thay vì spinner “Đang gửi” kéo dài cả ngày.
- Khi tăng font scale/TalkBack, các nút còn truy cập được và trạng thái không chỉ được phân biệt bằng màu.

Nếu đang đăng nhập B, UI test cần chứng minh một item bị chặn thuộc A **không xuất hiện** từ Flow/cache của A sau chuyển phiên. Kiểm tra quyền truy cập backend vẫn là test riêng, không được suy từ kết quả UI.

## 14. Các sai lầm thường gặp khi điều phối retry

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Mọi `Exception` đều trả `Result.retry()`. | 401/403/422/412 được gửi lặp vô hạn, tốn pin/mạng. | Phân loại theo contract; dừng ngay khi cần can thiệp. |
| Mọi HTTP 4xx đều bảo user sửa. | 401 có thể refresh, 400 có thể là bug client, 429 là rate limit. | Tách auth, validation, conflict, client error, rate limit. |
| HTTP 401 luôn gọi refresh token vô hạn. | Vòng lặp 401/refresh, server khóa hoặc rate limit. | Refresh có giới hạn, nếu không thành công thì WAITING_AUTH. |
| Bấm “Đăng nhập” thì lập tức requeue mọi account. | Worker A có thể dùng phiên B hoặc gửi khi auth chưa thành công. | Chỉ resume sau khi xác minh identity đúng account. |
| 403 bị coi là token hết hạn tạm. | Tự retry mãi dù tài khoản không có quyền. | WAITING_PERMISSION, xử lý quyền/đăng nhập phù hợp. |
| 422 field validation bị retry không sửa payload. | Không có tiến triển; UI chỉ thấy spinner. | WAITING_EDIT, mở form với lỗi hợp lệ, tạo operation mới. |
| 400 do client sai schema nhưng đổ lỗi cho user. | Người dùng không có cách sửa. | BLOCKED_CLIENT_ERROR và báo hỗ trợ an toàn. |
| Cập nhật payload nhưng giữ nguyên operationId đã gửi. | Vi phạm idempotency; backend có thể trả kết quả cho nội dung cũ. | Operation mới/key mới khi payload thay đổi. |
| 409/412 được coi là lỗi mạng. | Tự gửi lại precondition cũ, không bao giờ hòa giải. | WAITING_RESOLUTION, so sánh local và server. |
| Khi conflict, `@Upsert` bản server lên ghi chú local. | Mất bản nháp offline. | Lưu conflict snapshot riêng, cho người dùng quyết định. |
| 404 khiến app tự tạo lại ghi chú cũ. | Có thể vi phạm ý định xóa hoặc quyền truy cập. | WAITING_RESOURCE_DECISION, hỏi user và tuân thủ API CREATE riêng. |
| Trả `Result.success()` nhưng chưa ghi trạng thái chặn. | Process death làm mất nguyên nhân; hàng đợi bị kẹt. | Commit Room trước khi Worker kết thúc. |
| Dựa vào `WorkInfo.SUCCEEDED` để hiển thị “Đã đồng bộ tất cả”. | Worker có thể đã lưu WAITING_EDIT rồi kết thúc. | UI đọc ACK và trạng thái outbox theo từng operation. |
| Dừng WorkManager thì xóa outbox. | Bản local chưa được server ACK biến mất khỏi queue. | Giữ operation/draft bền; dừng chỉ là quyết định scheduling. |
| App mở lại tự đổi mọi status thành PENDING. | Gửi lại lỗi validation/401 không cần người dùng. | Reconcile theo từng state, giữ WAITING_* cho tới khi có sự kiện phù hợp. |
| Chỉ lưu số lần thử ở `runAttemptCount`. | WorkRequest mới có thể reset bộ đếm, retry nhiều hơn chính sách. | Lưu attemptCount bền theo operation, kiểm tra ngưỡng rõ. |
| Mọi retry dùng operationId mới. | Server nhận request trùng như thao tác mới. | Cùng operationId/payload/base cho retry; backend idempotency. |
| Gửi operation sau của cùng ghi chú dù operation trước bị chặn. | Sai causal order/serverVersion. | Kiểm tra dependency hoặc serialize theo note. |
| Lease hết hạn là bằng chứng request cũ chưa commit. | Có thể gửi trùng hoặc ACK đến muộn ghi đè state. | Đối soát và idempotency, CAS owner khi ghi kết quả. |
| Network CONNECTED được coi là chứng cứ token hợp lệ. | Worker lại thất bại 401/403 dù có mạng. | Phân loại lỗi auth và kiểm tra phiên đúng account. |
| Đặt token/secret vào InputData hoặc log nguyên error body. | Rò thông tin riêng tư hoặc credential. | Chỉ lưu ID cần thiết; lấy credential ở tầng auth an toàn. |
| Khi logout xóa hết dữ liệu offline chưa sync. | Mất bản nháp/operation chỉ còn ở thiết bị. | Chính sách rõ ràng, cảnh báo và bảo toàn khi được phép. |
| Dùng destructive migration để bỏ lỗi schema. | Mất outbox và lý do chặn sau nâng cấp. | Migration có test dữ liệu, giữ note/operations. |

## 15. Bài thực hành: quyết định đúng để dừng và tiếp tục đồng bộ

**Đề bài.** Ứng dụng Android Kotlin/Compose có một queue trong Room và Worker chạy khi có mạng. Ban đầu, tài khoản `acct-A` đã đăng nhập, ghi chú `note-42` tồn tại trên server version `"v7"`. Người dùng offline sửa tiêu đề thành **“Lịch họp tuần tới”**; Room lưu một operation:

| Trường | Giá trị ban đầu |
| --- | --- |
| `accountId` | `acct-A` |
| `operationId` | `op-101` |
| `noteId` | `note-42` |
| `payloadTitle` | `"Lịch họp tuần tới"` |
| `baseServerVersion` | `"v7"` |
| `status` | `PENDING` |
| `attemptCount` | 0 |
| `blockingReason` | null |
| `acknowledgedRevision` của ghi chú | Chưa được cập nhật cho thay đổi này |

**Các ca dưới đây độc lập.** Hãy **reset về trạng thái ban đầu** trước mỗi ca, trừ khi bước trong chính ca đó quy định rõ việc tiếp nối.

### 15.1. Ca A — HTTP 401 và đăng nhập lại

1. Worker claim `op-101` rồi gửi request và nhận **HTTP 401**. Credential manager không thể refresh vì refresh token đã bị thu hồi. Chọn trạng thái bền vững nào cho operation?
2. WorkManager nên tiếp tục `Result.retry()` vô hạn hay kết thúc lượt xử lý sau khi Room đã lưu trạng thái? Vì sao?
3. Người dùng đăng nhập `acct-B`, trong khi operation thuộc `acct-A`. Có được đổi `op-101` sang `PENDING` không?
4. Người dùng đăng nhập lại thành công **đúng `acct-A`**. Mô tả bước xác minh danh tính, cập nhật DAO theo điều kiện và enqueue work.
5. Ghi rõ những trường không được thay khi operation ban đầu vẫn cần được retry: `operationId`, payload snapshot và baseServerVersion.

### 15.2. Ca B — HTTP 422 và người dùng sửa tiêu đề

Server từ chối tiêu đề của operation với lỗi có cấu trúc:

```json
{
  "code": "VALIDATION_ERROR",
  "fields": {
    "title": "Tiêu đề không được chứa ký tự bị cấm"
  }
}
```

1. Đặt `status` và `blockingReason` cho `op-101`. Vì sao không dùng retry như lỗi timeout?
2. Compose nên hiển thị nội dung gì và hành động nào, thay vì chỉ một nút “Thử lại”?
3. Người dùng sửa thành **“Lịch họp nhóm”**. Giải thích vì sao không thể chỉ sửa `payloadTitle` của operation đã gửi rồi tiếp tục dùng `operationId=op-101`.
4. Mô tả transaction đóng/thay thế `op-101` và tạo `op-102` với nội dung đã sửa. Nêu lúc nào UI được nói “Đã lưu trên thiết bị” và lúc nào mới được nói “Đã xác nhận”.

### 15.3. Ca C — HTTP 412 và phiên bản server đã đổi

Thiết bị B có quyền sửa cùng ghi chú lên version `"v8"` trong khi A offline. Khi online, A gửi `op-101` với `If-Match: "v7"` và server trả 412:

1. Trạng thái nào phù hợp cho operation? Có được ghi đè bản local bằng bản server ngay không?
2. Cho người dùng ba lựa chọn: **Giữ bản server**, **Giữ bản local**, **Hợp nhất**. Với mỗi lựa chọn, nêu tác động tới bản nháp, serverVersion và operationId.
3. Khi giữ bản local, vì sao phải tạo operation mới với precondition theo v8 (sau khi đối soát), thay vì retry op-101 với v7?
4. Nếu sau lúc user chọn hòa giải, thiết bị B lại sửa server lên v9, điều gì có thể xảy ra và vì sao?

### 15.4. Ca D — HTTP 503, retry và server đã commit trước timeout

Đây là **hai nhánh độc lập**:

- **Nhánh D1:** API trả HTTP 503 ba lần liên tiếp; ngưỡng thử lại của sản phẩm là **5 attempts** (chỉ là dữ kiện riêng của đề). Hãy mô tả backoff, cách giữ operationId và điều kiện chuyển sang `PAUSED_RETRY_LIMIT` khi vượt chính sách. Không giả định phải dừng ngay tại attempt thứ 3.
- **Nhánh D2:** server đã commit `op-101` và trả version v8 nhưng phản hồi bị mất. Worker chỉ thấy timeout. Có được ghi ACK ngay không? Sau khi worker retry cùng operationId, backend cần trả gì để client xác nhận an toàn?

### 15.5. Ca E — Hai worker và công việc phụ thuộc

Tài khoản A có `op-101` cho `note-42` và `op-102` cho **cùng note-42**, trong đó op-102 được tạo sau op-101. Op-101 bị WAITING_EDIT. Đồng thời W1 và W2 cố claim op-102:

1. Vì sao không được gửi op-102 chỉ vì nó mang trạng thái PENDING?
2. Trong một ca claim độc lập, W1 cập nhật được 1 hàng, W2 cập nhật được 0 hàng. Worker nào có quyền gửi, worker nào phải đọc lại hoặc dừng?
3. Khi W1 đã chuyển một operation sang WAITING_AUTH, tại sao W2 không được ghi đè nó thành RETRY_SCHEDULED bằng response tới muộn?
4. Hãy nêu ít nhất hai bảo vệ cần có **ngoài** việc gọi `enqueueUniqueWork()`.

### 15.6. Gợi ý tự đối chiếu

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| A: 401, refresh không còn hợp lệ | `WAITING_AUTH`, giữ payload/outbox, Worker không retry vô hạn. |
| A: đăng nhập B | Không unblock operation A, không dùng token B để gửi nội dung A. |
| A: đăng nhập A thành công | Xác minh identity, cập nhật WAITING_AUTH → PENDING theo điều kiện, enqueue đúng account. |
| B: 422 có trường user sửa được | `WAITING_EDIT`, thông báo cụ thể; sau sửa tạo operation mới/ID mới. |
| B: local save thành công | Có thể nói “Đã lưu trên thiết bị”; chưa được nói “Đã xác nhận” trước ACK. |
| C: 412 | `WAITING_RESOLUTION`, giữ local, tải server snapshot riêng; không retry mù. |
| C: giữ local sau hòa giải | Operation mới dựa trên serverVersion hiện hành; có thể conflict lần nữa nếu server tiếp tục đổi. |
| D1: 503 và số attempts chưa vượt giới hạn | Retry với backoff; không đánh dấu lỗi validation. |
| D1: quá giới hạn sản phẩm | `PAUSED_RETRY_LIMIT`, giữ outbox và mở lối thử lại có chủ đích. |
| D2: timeout sau commit | Client chưa có ACK; retry cùng operationId/payload/base để backend idempotency đối soát. |
| E: op-102 phụ thuộc op-101 | Không được vượt qua operation đang bị chặn của cùng ghi chú. |
| E: claim W1=1, W2=0 | Chỉ W1 gửi; W2 không gửi bản ghi vừa đọc trước claim. |
| Worker trả success khi đã lưu WAITING_EDIT | Chỉ có nghĩa lượt xử lý worker hoàn tất; **không** có nghĩa operation đã đồng bộ. |

### 15.7. Checklist thực hành trước khi phát hành

Khi triển khai thật, hãy tự kiểm tra:

1. Có bảng Room **bền vững** lưu operationId/account/note/payload/baseVersion, trạng thái và reason không?
2. 401 được refresh giới hạn và chờ đăng nhập đúng tài khoản khi refresh không thể thực hiện không?
3. 400/422 được phân biệt giữa **lỗi người dùng sửa được** và **lỗi hợp đồng client** không?
4. 409/412 có giữ local draft và mở giao diện hòa giải không?
5. 403/404 có dừng đúng cách, không dùng tài khoản khác hoặc tạo tài nguyên mới trái ý người dùng không?
6. Network lỗi có retry/backoff/idempotency và giới hạn phù hợp không?
7. Worker ghi Room trước khi trả kết quả và không đồng nhất `Result.success()` với ACK không?
8. Sau đăng nhập/sửa/hòa giải, có sự kiện resume **có kiểm chứng** thay vì tự động requeue toàn bộ không?
9. Hai worker claim cùng operation, lease hết hạn hoặc response tới muộn có được xử lý theo ownership/version không?
10. Có migration/test bảo đảm update ứng dụng không làm mất ghi chú offline và operations bị chặn không?

**Kết luận:** thiết kế hàng đợi đồng bộ đáng tin cậy không phải là “thử lại càng nhiều càng tốt”. Cần **phân loại nguyên nhân**, chỉ retry các lỗi có khả năng tự phục hồi, và **dừng thử lại** khi cần đăng nhập, sửa dữ liệu, khôi phục quyền hoặc hòa giải phiên bản. Mỗi quyết định phải được ghi bền trong Room, giữ nguyên bản nháp/outbox và tạo hành động Compose rõ ràng. WorkManager đảm nhiệm việc chạy nền có constraints/backoff, còn bằng chứng server ACK mới quyết định trạng thái đã đồng bộ. Khi người dùng hoàn thành đúng bước cần thiết, ứng dụng mới cho operation tiếp tục mà không làm mất dữ liệu hoặc gửi nhầm tài khoản.
