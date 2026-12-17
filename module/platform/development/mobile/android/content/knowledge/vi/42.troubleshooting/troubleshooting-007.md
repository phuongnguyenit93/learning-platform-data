# Đối chiếu Network Inspector và Database Inspector khi đồng bộ sai

> **Chương:** Chẩn đoán lỗi  
> **Bối cảnh:** Ứng dụng Android bằng **Kotlin và Jetpack Compose**, quản lý UI qua **ViewModel/StateFlow**, lưu ghi chú bằng **Room** và dùng **WorkManager** để đồng bộ khi có mạng. Bài tập trung vào cách đối chiếu **yêu cầu HTTP thực tế quan sát được bằng Network Inspector**, **bản ghi SQLite trong Database Inspector** và **trạng thái WorkManager/luồng ứng dụng** để tìm nơi tiến trình đồng bộ bị sai, thay vì chỉ nhìn thông báo “Đang đồng bộ…” trên màn hình.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Chọn đúng **app process, phiên chạy, database và thời gian quan sát** trong Android Studio khi debug một lỗi đồng bộ offline-first.
2. Sử dụng **Network Inspector** để nhận diện một yêu cầu đã thực sự đi ra mạng, phương thức/URL, thời gian, mã HTTP, header và request/response body khi công cụ hỗ trợ.
3. Sử dụng **Database Inspector** để xem trạng thái trước/sau của **notes**, **sync_outbox** và metadata đồng bộ trong Room bằng các truy vấn có **accountId/noteId/operationId**.
4. Phân biệt **đã lưu local**, **đã enqueue WorkManager**, **HTTP đã được gửi**, **server đã ACK nghiệp vụ**, **Room đã commit ACK** và **UI đã phản ánh trạng thái**.
5. Dựng **timeline bằng correlation ID** để đối chiếu một thao tác qua log, WorkInfo, Network Inspector và Database Inspector, kể cả khi request bị retry.
6. Chẩn đoán những nguyên nhân giống nhau về triệu chứng nhưng khác về tầng: không có request vì offline/constraint, HTTP 401, HTTP 409 conflict, HTTP 200 nhưng outbox còn PENDING, response timeout sau server commit, callback đến muộn, tài khoản bị trộn.
7. Kiểm tra **transaction, điều kiện UPDATE, Flow invalidation, process death và nhiều Worker** mà không sửa DB bừa bãi làm hỏng chứng cứ.
8. Thiết kế **test tái lập với Room in-memory, fake API/WorkManager**, rồi xác minh bằng Inspector trên thiết bị debug ở những bước cần network/framework thật.
9. Thu thập bằng chứng an toàn: **không chụp token, mật khẩu, body ghi chú riêng tư hoặc dữ liệu production**; biết giới hạn quan sát của hai Inspector.

**Nguyên tắc cốt lõi:** Network Inspector trả lời câu hỏi **“client đã gửi/nhận gì qua một kết nối được công cụ hỗ trợ?”**. Database Inspector trả lời câu hỏi **“database SQLite đang lưu gì trong process/database ta đang xem?”**. Hai ảnh chụp **không tự chứng minh** backend đã commit, Worker đã hoàn tất hay UI đã nhận sự kiện. Cần nối chúng bằng **ID, thời điểm, trạng thái và điều kiện bất biến** của ứng dụng.

## 2. Case xuyên suốt: ghi chú local đã sửa nhưng UI vẫn báo “Chờ đồng bộ”

Người dùng tài khoản **acct-A** sửa một ghi chú khi offline. App đã lưu vào Room, tạo một thao tác outbox rồi yêu cầu WorkManager gửi khi có mạng. Sau khi mạng trở lại, người dùng thấy API trả **HTTP 200**, nhưng chip UI vẫn ghi **“Chờ đồng bộ”**.

### 2.1. Dữ liệu cố định

| Trường | Giá trị minh họa |
| --- | --- |
| accountId | **acct-A** |
| noteId | **note-42** |
| operationId/idempotency key | **op-42-v8** |
| Thao tác | **UPSERT** nội dung note-42 |
| Phiên bản trên server trước thao tác | **7** |
| Phiên bản sửa local muốn gửi | **8** |
| Expected server version của request | **7** |
| DB file local | **offline_notebook.db** |
| Room table | **notes**, **sync_outbox** |
| Unique WorkManager work name | **sync-outbox:acct-A** |
| Network endpoint minh họa | **PUT /v1/accounts/acct-A/notes/note-42** |
| HTTP request-id minh họa | **req-42-attempt-1** |
| ACK hợp lệ kỳ vọng | **operationId=op-42-v8**, **serverVersion=8** |

Mọi giá trị là **dữ liệu giả dùng cho debug/test**, không phải endpoint hay credential thật. Payload ghi chú ví dụ chỉ có tiêu đề **“Ghi chú thử nghiệm”** và body **“Đã sửa ngoại tuyến”**. Các ca **401/409/timeout** ở phần sau là **những nhánh thử độc lập**, không cộng dồn tác dụng vào trạng thái của case thành công.

### 2.2. Bốn mốc trạng thái

| Mốc | Hành động | Notes local | Outbox local | Network |
| --- | --- | --- | --- | --- |
| **S0** | Trước khi sửa | localVersion=7, serverVersion=7, **SYNCED** | Không có op-42-v8 | Không có request mới |
| **S1** | Sửa offline và Room commit | localVersion=8, serverVersion=7, **PENDING** | op-42-v8 **PENDING** | Chưa có request do offline |
| **S2** | Có mạng, Worker gửi | localVersion=8, serverVersion=7, **PENDING** | op-42-v8 **SENDING** hoặc **PENDING chờ retry**, theo thời điểm | PUT attempt-1, có thể nhận HTTP 200 |
| **S3** | Server ACK hợp lệ và Room transaction commit | localVersion=8, serverVersion=8, **SYNCED** | op-42-v8 **ACKED** | 200 và response body chứa đúng ID/version |

**Chỉ khi đạt S3 sau local commit** mới nên nói với người dùng **“Ghi chú này đã đồng bộ”**. Nếu mạng đã trả 200 nhưng Room vẫn ở S1/S2, đó là **bất đồng cần điều tra**, không phải bằng chứng UI sai duy nhất.

### 2.3. Sơ đồ đường đi có điểm kiểm tra

~~~text
Người dùng bấm Lưu
        │
        ▼
ViewModel → Repository
        │
        ▼
Room transaction:
  notes(note-42)        localVersion=8 / PENDING
  sync_outbox(op-42-v8) PENDING
        │
        ├── Database Inspector: kiểm tra S1
        │
        ▼
WorkManager enqueue unique work theo acct-A
        │
        ▼
Constraints / quota / process lifecycle
        │
        ▼
CoroutineWorker đọc outbox theo acct-A
        │
        ▼
HTTP client (Retrofit + OkHttp, hoặc thư viện được hỗ trợ)
        │
        ├── Network Inspector: request/response attempt-1
        │
        ▼
Server auth + version check + idempotency + commit
        │
        ▼
Response ACK(op-42-v8, version=8)
        │
        ▼
Room transaction: ACKED + SYNCED
        │
        ├── Database Inspector: kiểm tra S3
        │
        ▼
Room Flow → ViewModel/StateFlow → Compose
        │
        ▼
Chip UI: “Đã đồng bộ”
~~~

**Nút thắt debug** có thể ở bất kỳ mũi tên nào. Một Inspector chỉ nhìn được một phần đường đi, vì vậy **chẩn đoán bằng cách đối chiếu**, không suy từ “có HTTP 200” sang “toàn bộ đồng bộ đã xong”.

## 3. Công cụ nào quan sát được gì?

| Công cụ/nguồn | Thấy được | Không thể tự kết luận |
| --- | --- | --- |
| **Network Inspector** | Các request từ thư viện network có hỗ trợ, endpoint, timing, HTTP status và chi tiết được capture. | Backend đã commit đúng ghi chú, mọi loại traffic đều được capture, Room đã ACK. |
| **Database Inspector** | Bảng/query SQLite của database app đang mở, bản ghi notes/outbox, thay đổi sau commit. | Server có dữ liệu đúng, transaction chưa commit từ connection khác đã thấy được, Worker đã chạy. |
| **WorkManager WorkInfo** | ENQUEUED/RUNNING/SUCCEEDED/FAILED/CANCELLED/BLOCKED, progress/attempt metadata nếu có. | Mọi outbox entry đã được server ACK hoặc không còn conflict. |
| **Logcat có correlation ID** | Thứ tự sự kiện do app chủ động log, exception, quyết định retry/skip. | Chính xác nội dung network/DB nếu log thiếu hoặc không được đối soát. |
| **Room Flow + ViewModel** | Trạng thái UI đang nhận/hiển thị, subscription và mapping. | DB hay server đúng chỉ vì UI render một chuỗi chữ. |
| **Backend/staging logs** | Xác minh request-id, auth, transaction commit, idempotency receipt, bản ghi server. | SQLite local đã update hay UI đã render. |

**Các kết luận có giá trị nhất** thường đòi hỏi ít nhất **hai nguồn độc lập**. Ví dụ “request PUT đã trả 200” + “outbox vẫn PENDING” chứng minh **đường network và trạng thái local chưa khớp**, nhưng vẫn cần thêm app log/transaction và response contract để xác định **vì sao**.

## 4. Chuẩn bị môi trường debug không làm sai chứng cứ

### 4.1. Chọn đúng thiết bị, process và database

1. Chạy **build debug** của ứng dụng trên thiết bị/emulator thử nghiệm, có dữ liệu fixture **acct-A/note-42/op-42-v8**.
2. Trong Android Studio, chọn **đúng process/package** của app đang chạy; một ứng dụng có nhiều process, biến thể applicationId hoặc test APK có thể hiển thị nhiều lựa chọn.
3. Mở **View → Tool Windows → App Inspection**. Tùy phiên bản Android Studio, dùng tab **Network Inspector** và **Database Inspector** (nhãn/cách bố trí UI có thể thay đổi).
4. Ở Database Inspector, chọn database **offline_notebook.db**, kiểm tra bảng **notes** và **sync_outbox**, tránh nhầm với **WorkManager internal database**, Room in-memory DB của test hoặc database của tài khoản/debug build khác.
5. Ở Network Inspector, theo dõi **process đúng, cửa sổ thời gian đúng**, rồi kích hoạt lại thao tác đồng bộ có kiểm soát. Một request do process khác hoặc thư viện không được hỗ trợ có thể không xuất hiện.
6. Ghi **mốc thời gian T0**, test accountId, noteId, operationId, work name và request ID trong biên bản để không ghép nhầm request của lần chạy khác.

**Điều kiện tương thích:** Những công cụ App Inspection phụ thuộc Android Studio, OS/API level, loại app/process và thư viện giao tiếp. Database Inspector thường cần thiết bị **Android 8.0 (API 26) trở lên** để hỗ trợ trực tiếp trong các phiên bản hiện đại; các chức năng Network Inspector cũng có giới hạn theo API/library. Kiểm tra tài liệu Android Studio phù hợp phiên bản bạn đang dùng nếu tab/chi tiết không xuất hiện; không mặc định mọi Android và mọi thư viện HTTP đều quan sát được giống nhau.

### 4.2. Bảo vệ dữ liệu khi debug

- Chỉ dùng **dữ liệu giả** trên debug/emulator/staging; tránh chụp giao diện hoặc export file chứa tên người dùng thật.
- HTTP Authorization header, cookie, session ID, refresh token, ghi chú và attachment có thể **xuất hiện** trong Inspector hoặc debug capture: **không chia sẻ nguyên bản**, không đưa token vào tài liệu/báo cáo/CI artifact.
- Nếu cần chứng cứ, giữ **method, path đã che ID nhạy cảm, status, operationId test, thời gian và tên field**, thay giá trị body/token bằng marker đã redacted.
- Không bật logging toàn bộ body/token ở production để giải quyết một bug. Nếu dùng OkHttp logging interceptor trong debug, cấu hình redaction và chỉ chạy trên fixture an toàn.
- **Database Inspector có thể thực thi SQL thay đổi dữ liệu thật của app đang debug**; ưu tiên SELECT. Việc UPDATE trực tiếp có thể bypass DAO/domain transaction/Flow behavior và làm bằng chứng không còn tái lập được.

### 4.3. Thu thập baseline trước khi bấm Sync

Trước khi tạo một retry, ghi lại:

~~~text
Run ID: debug-sync-case-42
Device/API: thiết bị test / API cần ghi lại thực tế
App process: com.example.notebook (debug)
Room DB: offline_notebook.db
Account: acct-A
Note: note-42
Operation: op-42-v8
Work name: sync-outbox:acct-A
Network window: từ T0
Network type: offline tại S1, sau đó online
Expected: S1 PENDING → request PUT → S3 ACKED/SYNCED
~~~

**Không reset database ngay khi thấy lỗi**, vì bạn có thể xóa chính outbox và phiên bản cần phân tích. Trước tiên giữ một bản ghi chứng cứ từ SELECT và mô tả cách tái hiện. Việc xóa sạch dữ liệu chỉ nên làm khi bắt đầu một lượt thử **mới**, có fixture seed được kiểm soát.

## 5. Lược đồ Room để quan sát chính xác một lần đồng bộ

Để hai Inspector có thể đối chiếu, cần một **định danh ổn định trên đường đi**:

- **accountId + noteId:** định danh ghi chú thuộc tài khoản nào.
- **operationId:** định danh **một ý định sửa đã được commit local**; giữ nguyên khi retry cùng ý định.
- **expectedServerVersion:** phiên bản mà thao tác dựa vào; giúp xác định xung đột lạc quan.
- **clientVersion:** phiên bản sửa local tương ứng với snapshot gửi đi.
- **state:** trạng thái nghiệp vụ của hàng đợi; không đồng nhất với WorkInfo.State.
- **attemptCount/lastErrorCode:** metadata để chẩn đoán; **không** dùng làm quyết định idempotency.

### 5.1. Entity mẫu cho notes và sync_outbox

~~~kotlin
package com.example.notebook.diagnostics

import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteRow(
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
    foreignKeys = [
        ForeignKey(
            entity = NoteRow::class,
            parentColumns = ["accountId", "noteId"],
            childColumns = ["accountId", "noteId"],
            onDelete = ForeignKey.NO_ACTION
        )
    ],
    indices = [
        Index(value = ["accountId", "noteId"]),
        Index(value = ["accountId", "state"])
    ]
)
data class OutboxRow(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val noteId: String,
    val mutationType: String,
    val expectedServerVersion: Long,
    val clientVersion: Long,
    val payloadTitle: String,
    val payloadBody: String,
    val state: String,
    val attemptCount: Int = 0,
    val lastHttpStatus: Int? = null,
    val lastErrorCode: String? = null,
    val nextAttemptAtMillis: Long? = null
)
~~~

**Vì sao giữ snapshot trong outbox?** Sau khi tạo op-42-v8, người dùng có thể sửa ghi chú lần nữa lên localVersion=9. Khi retry op-42-v8, **không** được âm thầm lấy body hiện tại của notes và gửi nó dưới operationId cũ. Snapshot trong outbox khiến cùng operationId luôn gắn cùng ý định/payload, có thể xử lý idempotency và debug rõ ràng.

**Cảnh báo nghiệp vụ:** Demo này dùng **NO_ACTION** trên foreign key; sản phẩm có lệnh DELETE cần **tombstone** hoặc cách quản lý outbox deletion riêng. Không copy `CASCADE` nếu xóa note sẽ làm mất thao tác chưa gửi server. Dữ liệu body có thể nhạy cảm: khi ghi test/biên bản chỉ dùng payload giả, không chụp cột body production.

### 5.2. DAO đọc trạng thái mà không ghép nhầm tài khoản

~~~kotlin
package com.example.notebook.diagnostics

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface SyncDiagnosticsDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertNote(note: NoteRow)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertOperation(operation: OutboxRow)

    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId AND noteId = :noteId LIMIT 1"
    )
    suspend fun findNote(
        accountId: String,
        noteId: String
    ): NoteRow?

    @Query(
        "SELECT * FROM sync_outbox " +
            "WHERE accountId = :accountId " +
            "AND operationId = :operationId LIMIT 1"
    )
    suspend fun findOperation(
        accountId: String,
        operationId: String
    ): OutboxRow?

    @Query(
        "SELECT * FROM sync_outbox " +
            "WHERE accountId = :accountId AND state = 'PENDING' " +
            "ORDER BY operationId"
    )
    suspend fun pending(accountId: String): List<OutboxRow>

    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId ORDER BY noteId"
    )
    fun observeNotes(accountId: String): Flow<List<NoteRow>>

    @Query(
        "SELECT * FROM sync_outbox " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "ORDER BY operationId"
    )
    fun observeOperations(
        accountId: String,
        noteId: String
    ): Flow<List<OutboxRow>>
}
~~~

**Không mở lối tắt “findOperation(operationId)” không accountId** cho đường UI và Worker: operationId duy nhất toàn bảng ở schema minh họa, nhưng account filter vẫn là một hàng rào giúp tránh xử lý nhầm tài khoản khi session thay đổi. **Điều kiện ở client không thay thế server authorization**; backend vẫn phải xác thực tài khoản có quyền với note.

### 5.3. Những trạng thái cần phân biệt

| notes.syncState | sync_outbox.state | Ý nghĩa |
| --- | --- | --- |
| SYNCED | Không có operation mới / ACKED | Phiên bản local đã nhận ACK hợp lệ; không còn thay đổi cần gửi cho note đó theo policy. |
| PENDING | PENDING | Đã ghi local và có thao tác chưa gửi hoặc cần retry. |
| PENDING | SENDING | Worker đã claim thao tác; chưa chứng minh server ACK. |
| PENDING | WAITING_RETRY | Có lỗi tạm thời/điều kiện, đang chờ lần gửi kế tiếp. |
| PENDING | AUTH_REQUIRED | Không có credential hợp lệ; cần đăng nhập lại đúng tài khoản. |
| NEEDS_ATTENTION | CONFLICT | Server trả xung đột phiên bản cần giải quyết nghiệp vụ. |
| NEEDS_ATTENTION | PERMANENT_FAILURE | Request không thể tự retry theo contract; cần xử lý rõ. |

**Không gộp** mọi trạng thái chưa đồng bộ thành **FAILED**: một operation có thể nằm trong Room offline hàng giờ nhưng hoàn toàn hợp lệ. Ngược lại, không tự xóa CONFLICT hoặc AUTH_REQUIRED chỉ vì WorkManager hết một lượt và trả Result.success() nhằm ngừng retry tự động.

### 5.4. Seed case S1 bằng Room transaction

Trước khi kiểm tra network, cần có một snapshot S1 nhất quán: note localVersion=8 và outbox op-42-v8 xuất hiện **cùng lúc**. Ví dụ repository thử nghiệm:

~~~kotlin
package com.example.notebook.diagnostics

import androidx.room.RoomDatabase
import androidx.room.withTransaction

suspend fun seedPendingEdit(
    database: RoomDatabase,
    dao: SyncDiagnosticsDao
) {
    database.withTransaction {
        dao.insertNote(
            NoteRow(
                accountId = "acct-A",
                noteId = "note-42",
                title = "Ghi chú thử nghiệm",
                body = "Đã sửa ngoại tuyến",
                localVersion = 8L,
                serverVersion = 7L,
                syncState = "PENDING",
                updatedAtMillis = 1_700_000_000_000L
            )
        )
        dao.insertOperation(
            OutboxRow(
                operationId = "op-42-v8",
                accountId = "acct-A",
                noteId = "note-42",
                mutationType = "UPSERT",
                expectedServerVersion = 7L,
                clientVersion = 8L,
                payloadTitle = "Ghi chú thử nghiệm",
                payloadBody = "Đã sửa ngoại tuyến",
                state = "PENDING"
            )
        )
    }
}
~~~

**Chỉ sử dụng seed với database fixture trống của từng lượt thử.** Nếu note-42 đã tồn tại, Insert(ABORT) phải báo lỗi thay vì ghi đè một note production hoặc giả vờ trạng thái S1 được tạo thành công. Timestamp cố định là dữ liệu minh họa, không đại diện thời điểm hiện tại; debug timeline thật phải dùng thời gian quan sát của lượt chạy.

## 6. Database Inspector: query cùng ID ở S0 → S3

### 6.1. Query theo khóa, không lôi tất cả note vào màn hình

Trong tab **Database Inspector**, chọn đúng file database, mở console/query và chạy các câu **SELECT**:

~~~sql
-- Q1: trạng thái ghi chú tại thời điểm quan sát
SELECT accountId, noteId, title,
       localVersion, serverVersion, syncState,
       updatedAtMillis
FROM notes
WHERE accountId = 'acct-A' AND noteId = 'note-42';

-- Q2: trạng thái thao tác ra mạng
SELECT accountId, noteId, operationId,
       mutationType, expectedServerVersion, clientVersion,
       state, attemptCount, lastHttpStatus,
       lastErrorCode, nextAttemptAtMillis
FROM sync_outbox
WHERE accountId = 'acct-A'
  AND operationId = 'op-42-v8';

-- Q3: số operation chưa ACK của đúng ghi chú
SELECT state, COUNT(*) AS operations
FROM sync_outbox
WHERE accountId = 'acct-A' AND noteId = 'note-42'
GROUP BY state
ORDER BY state;
~~~

**Không SELECT body/payloadBody nếu không cần** trong biên bản debug. Trên máy test với payload giả, có thể kiểm tra body để xác minh snapshot; trên môi trường chứa PII, hạn chế query và **redact trước khi chia sẻ**.

### 6.2. Mẫu chứng cứ kỳ vọng

| Mốc | Q1 notes | Q2 sync_outbox | Q3 số lượng |
| --- | --- | --- | --- |
| S0 (trước sửa) | version 7/7, SYNCED | **0 rows** | Không có op-42-v8 |
| S1 (sau lưu offline) | version 8/7, PENDING | op-42-v8 PENDING, attempts=0 | PENDING: 1 |
| S2 (đang gửi, sau claim) | version 8/7, PENDING | SENDING, attempts=1 | SENDING: 1 |
| S3 (sau local ACK commit) | version 8/8, SYNCED | ACKED, attempts=1, status=200 | ACKED: 1 |

**Cách đọc bảng:** Q2 ở S0 có thể trả **không có row** thay vì null, vì operation chưa được tạo. Q3 đếm **tất cả operation liên quan note-42**, kể cả operation cũ nếu database fixture không sạch; để so sánh chính xác S0–S3, dùng fixture riêng hoặc lọc thêm operationId khi cần.

### 6.3. Vì sao phải chạy lại query?

Database Inspector có thể có các chức năng **Live updates**, refresh bảng và run query tùy phiên bản Android Studio. **Một result set được mở từ trước không nhất thiết tự refresh** khi Worker commit ở background. Khi đối chiếu trước/sau:

1. Ghi lại result Q1/Q2 ở S1.
2. Khởi động WorkManager/đợi network event.
3. Sau khi transaction hoàn tất hoặc khi app log báo xong, **run query lại** (hoặc refresh đúng chức năng).
4. Ghi lại Q1/Q2/Q3 với thời điểm quan sát mới.

**Đừng kết luận “Room không đổi” từ một bảng đang hiển thị bản snapshot cũ.** Nhưng cũng không mặc định “bật Live updates” sẽ cho thấy ngay mọi thao tác nếu process/database/transaction/connection không phù hợp.

### 6.4. Không thấy bảng có thể vì nhìn nhầm database

Các trường hợp phổ biến:

- App có database **offline_notebook.db**, còn WorkManager tạo database nội bộ để lập lịch. WorkManager tables **không phải** outbox nghiệp vụ.
- Bản debug và bản release có applicationId khác nhau; chỉ một process đang chạy với dữ liệu fixture.
- Room có thể tạo nhiều database theo user profile hoặc account scope; cần chọn đúng file.
- Test dùng **in-memory Room** hoặc một process riêng nên database không giống database file đã mở.
- Ứng dụng vừa clear data, chạy migration hoặc đang dùng account B thay vì A.

**Quy trình kiểm tra:** xác nhận package/process → DB filename → schema → accountId → operationId → thời điểm. Không đi từ kết luận “network không có lỗi” sang tự sửa toàn bộ database.

## 7. Network Inspector: yêu cầu nào thực sự đã đi ra mạng?

### 7.1. Mở Network Inspector đúng thời điểm

Trong **App Inspection → Network Inspector**, chọn phiên chạy/app process và khoảng thời gian tương ứng với lần sync. Khi WorkManager hoạt động, tìm request có:

~~~text
Method: PUT
Path: /v1/accounts/acct-A/notes/note-42
Operation ID trong request body/header: op-42-v8
Expected version: 7
Attempt: 1 (từ metadata/log test, không phải field HTTP mặc định)
~~~

Bạn có thể xem **timeline/độ dài request**, status, headers, request/response data **nếu thư viện/kiểu kết nối/phiên bản Android Studio hỗ trợ capture**. Network Inspector thường hoạt động tốt với lưu lượng qua những thư viện Android được hỗ trợ như **OkHttp** và **HttpsURLConnection**; nhiều app dùng **Retrofit trên OkHttp** cũng quan sát được. Không mặc định bắt được mọi traffic từ native sockets, Cronet, gRPC, WebSocket, một process khác hoặc các kết nối qua stack riêng.

**Nếu không có request trong Network Inspector, chưa đủ kết luận app không gửi mạng.** Có thể WorkManager chưa chạy, không có mạng, request gửi từ process khác, traffic không được công cụ instrument hoặc bạn đang nhìn sai cửa sổ thời gian.

### 7.2. HTTP request minh họa

~~~http
PUT /v1/accounts/acct-A/notes/note-42 HTTP/1.1
Host: api.example.invalid
Content-Type: application/json
Idempotency-Key: op-42-v8
X-Request-ID: req-42-attempt-1
Authorization: Bearer <REDACTED>

{
  "operationId": "op-42-v8",
  "noteId": "note-42",
  "expectedServerVersion": 7,
  "clientVersion": 8,
  "title": "Ghi chú thử nghiệm",
  "body": "Đã sửa ngoại tuyến"
}
~~~

**Đây là giao thức API minh họa** để thực hành chẩn đoán, không phải định dạng chuẩn bắt buộc của Retrofit/Room. `api.example.invalid` là tên miền ví dụ, không phải endpoint đang hoạt động. Nếu server thực tế nhận PATCH, /sync/batch, ETag/If-Match hoặc protobuf thì đọc contract thật và map các field tương ứng.

**Tại sao cần operationId?** Nó nối Q2 Database Inspector với payload đã gửi; đồng thời là idempotency key để backend nhận biết retry **cùng một ý định**. Chỉ nhìn URL **note-42** chưa đủ khi cùng ghi chú có nhiều lần chỉnh sửa.

### 7.3. HTTP response thành công minh họa

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: req-42-attempt-1

{
  "operationId": "op-42-v8",
  "noteId": "note-42",
  "serverVersion": 8,
  "result": "APPLIED"
}
~~~

Một ACK **hợp lệ theo contract minh họa** đòi hỏi:

1. HTTP status thuộc nhóm success theo API contract, ở đây **200**.
2. **operationId = op-42-v8**, không phải ACK của request khác.
3. **noteId = note-42**, đúng account/server scope.
4. **serverVersion = 8**, phiên bản đã được backend xác nhận cho thao tác này.
5. Response đã được **client parse/validate**; không phải lỗi JSON, empty body trái contract, hoặc response không matching.
6. Ứng dụng ghi kết quả vào Room **thành công trong transaction** trước khi chuyển chip UI sang SYNCED.

**HTTP 200 không tự có nghĩa “server đã áp dụng sửa đổi”.** Có API trả 200 kèm `result=QUEUED`, `accepted=false`, lỗi trong JSON, hoặc trả 202 để báo xử lý bất đồng bộ. Vì vậy phải kiểm tra cả **hợp đồng response**, không suy từ mã HTTP duy nhất. Ngược lại, 204 không body cũng có thể là success ở API khác; không ép parse JSON giống ví dụ nếu backend không cam kết.

### 7.4. Trường hợp request được gửi lại

Nếu mạng đứt sau khi server commit nhưng trước khi app nhận response, lần tiếp theo có thể xuất hiện:

~~~text
Request 1:
  X-Request-ID = req-42-attempt-1
  Idempotency-Key = op-42-v8
  Outcome tại client: timeout
  Server có thể đã commit

Request 2:
  X-Request-ID = req-42-attempt-2
  Idempotency-Key = op-42-v8   ← KHÔNG ĐỔI
  Payload snapshot v8         ← KHÔNG ĐỔI
  Outcome tại client: 200 + ACK đã biết
~~~

**Request ID và operation ID khác vai trò**:

| ID | Thay đổi khi retry? | Dùng làm gì? |
| --- | --- | --- |
| **operationId** | **Không** với cùng thao tác | Idempotency, nối Room outbox với server receipt. |
| **requestId** | Thường **có** theo mỗi HTTP attempt | Phân biệt request trên Network Inspector/log/backend. |
| **WorkRequest ID** | Có thể khác nếu scheduler tạo work mới | Theo dõi một lần thực thi/lịch WorkManager. |
| **noteId** | Không đổi trong vòng đời note | Định danh tài nguyên, **không** đủ làm idempotency key. |
| **accountId** | Giữ đúng scope của operation | Authorization và dữ liệu multi-account. |

Một **retry** không được tạo `op-42-v9` hoặc lấy body note phiên bản 9 nếu thực tế đang retry **op-42-v8**. Thao tác chỉnh sửa mới là một ý định mới; cần operationId khác và chính sách xếp tuần tự/rebase rõ.

### 7.5. Vì sao timeline request có thể sai lệch?

- Network Inspector có thể hiển thị **request start/end** theo thời gian/cơ chế capture riêng, còn log dùng system wall clock và WorkInfo dùng timestamp khác.
- Ứng dụng có thể **batch nhiều operation** trong một HTTP request; không được gán một 200 cho mọi operation chỉ vì URL là /sync.
- Interceptor có thể retry hoặc redirect ở tầng HTTP client; số lần request/network event có thể khác số lần Worker do WorkManager chạy.
- Caching, conditional requests, proxy, compression và TLS/library instrumentation có thể làm body/header không hiển thị đầy đủ.
- Lưu lượng từ một process/library không được hỗ trợ **không có trong Network Inspector** nhưng vẫn có thể đi qua mạng thật.

**Nên dùng operationId + requestId + mã trạng thái + khoảng thời gian**, không ghép hai ảnh dựa trên việc chúng ở gần nhau trong thanh timeline.

## 8. WorkManager: nối khoảng trống giữa Room và network

Khi S1 đã có PENDING nhưng Network Inspector không thấy PUT, **WorkManager là nơi kiểm tra trước**.

### 8.1. Mapping cơ bản WorkInfo → trạng thái nghiệp vụ

| WorkInfo.State | Điều scheduler biết | Điều **không** được tự suy ra |
| --- | --- | --- |
| ENQUEUED | Work đang chờ chạy/đủ điều kiện. | Đã gửi HTTP hoặc server đã ACK. |
| RUNNING | Worker được thực thi. | Network request đã thành công. |
| SUCCEEDED | Worker trả `Result.success()` cho work đó. | Mọi outbox entry đều ACKED. |
| FAILED | Worker trả failure không tự retry theo work đó. | Mọi note local mất hoặc phải xóa. |
| CANCELLED | Work bị hủy. | HTTP request đã rollback trên server. |
| BLOCKED | Work chờ prerequisite chưa hoàn thành. | Có xung đột version hoặc lỗi quyền backend. |

**WorkManager lưu metadata thực thi trong database riêng**, nhưng bạn nên quan sát WorkInfo qua API của WorkManager/đường debug phù hợp trước khi tự giải thích cấu trúc bảng nội bộ. Mức độ ổn định của bảng WorkManager **không được coi là contract nghiệp vụ** của Room outbox.

### 8.2. Theo dõi unique work name

~~~kotlin
package com.example.notebook.diagnostics

import androidx.work.WorkInfo
import androidx.work.WorkManager
import kotlinx.coroutines.flow.Flow

fun syncWorkInfos(
    manager: WorkManager,
    accountId: String
): Flow<List<WorkInfo>> =
    manager.getWorkInfosForUniqueWorkFlow(
        "sync-outbox:" + accountId
    )
~~~

**Đoạn code áp dụng cho bản AndroidX WorkManager có API Flow tương ứng**. Với bản cũ, dùng LiveData/Future và adapter thích hợp. Một unique work name có thể liên kết nhiều WorkSpec lịch sử; không lấy phần tử đầu tiên một cách mù quáng mà kết luận đó là lượt đang chạy. Khi phân tích, ghi lại **workId, state, runAttemptCount và tags** của bản ghi phù hợp.

**Không gọi work query trong Composable mỗi lần recomposition.** Đặt việc observe/merge WorkInfo ở ViewModel/Repository hoặc công cụ debug, nhưng kết quả nghiệp vụ của note vẫn được quyết định từ Room.

### 8.3. Câu hỏi “tại sao không có PUT?”

Nếu Q2 có PENDING mà Network Inspector trống, kiểm tra theo thứ tự:

1. Repository đã gọi **enqueueUniqueWork** sau Room commit chưa? Có exception hoặc process chết giữa commit và enqueue không?
2. Có **Constraints(NetworkType.CONNECTED)** nhưng thiết bị vẫn offline/metered/đang đợi điều kiện không?
3. WorkInfo là **ENQUEUED/BLOCKED** hay **RUNNING**?
4. Có tên unique work sai tài khoản, ví dụ `sync-outbox:acct-B` trong khi outbox thuộc A không?
5. Có một Worker cũ RUNNING/KEEP làm **lượt đánh thức mới bị bỏ**, rồi Worker đó đã quét outbox trước khi operation mới được commit không?
6. Worker có trả sớm vì thiếu credential/account session, hoặc query outbox theo accountId khác không?
7. Nếu Worker đã thực sự gọi HTTP client, Network Inspector có hỗ trợ thư viện/process đó không? Dùng thêm log an toàn/backend tracing nếu cần.

**Không tăng tần suất enqueue vô hạn** để chữa biểu hiện “không có request”. Việc đó có thể tạo duplicate workers, tiêu pin và làm khó xác định root cause. Trước hết xác định chính xác **mũi tên bị đứt**.

### 8.4. Khi Worker báo SUCCEEDED mà outbox còn PENDING

Một Worker có thể định nghĩa `Result.success()` là **“đã thực hiện một lượt quét và xử lý các mục đủ điều kiện”**, không phải **“mọi mục đã lên server”**. Nếu logic bỏ qua operation AUTH_REQUIRED/CONFLICT, WorkInfo.SUCCEEDED vẫn hợp lý theo contract scheduling, nhưng UI không nên báo “Tất cả đã đồng bộ”.

Trong trường hợp đó, **Q2 và số lượng pending** là bằng chứng còn việc nghiệp vụ:

~~~sql
SELECT accountId, state, COUNT(*) AS n
FROM sync_outbox
WHERE accountId = 'acct-A'
GROUP BY accountId, state
ORDER BY state;
~~~

Nếu WorkInfo.SUCCEEDED nhưng còn PENDING ngoài ý muốn, điều tra **worker query/filter**, race enqueue, transaction update hoặc chính sách retry; **không** đổi tất cả PENDING thành ACKED chỉ vì WorkInfo hiện màu xanh.

### 8.5. WorkManager không bảo đảm chạy đúng giờ

Doze, App Standby, constraints, quota, pin yếu và chính sách Android/WorkManager có thể trì hoãn công việc. Trên Android mới, một số loại foreground work và user-initiated data transfer có API/giới hạn riêng. **Network Inspector không có PUT trong một khoảng ngắn không đủ chứng minh bug** nếu work hợp lệ đang chờ điều kiện.

Khi test hành vi cần quyết định, dùng **WorkManager testing/TestDriver** hoặc fake scheduler để điều khiển constraints; khi test scheduling thực tế, ghi Android API/thiết bị/network/power state và chấp nhận đặc tính hệ thống theo contract.

## 9. Quy trình đối chiếu S1 → S3 bằng cùng một operationId

Thay vì mở hai Inspector rồi chụp ảnh ngẫu nhiên, hãy dùng **một trình tự có thể lặp lại**.

### Bước 1 — Chứng minh local commit đã xảy ra

Trong Database Inspector, chạy Q1/Q2 khi thiết bị còn offline. Kỳ vọng:

~~~text
Q1:
accountId=acct-A  noteId=note-42
localVersion=8   serverVersion=7
syncState=PENDING

Q2:
operationId=op-42-v8
expectedServerVersion=7   clientVersion=8
state=PENDING             attemptCount=0
~~~

Nếu **Q1 chưa lên v8** hoặc **Q2 không có op-42-v8**, lỗi đã nằm **trước network**: lệnh save/Room transaction/outbox seed thất bại, query nhầm account, hoặc một transaction chưa commit. Không cần xem HTTP để kết luận server chưa nhận **operation đó**, vì nó còn chưa được tạo bền ở local.

### Bước 2 — Kiểm tra lịch WorkManager

Xác nhận unique work `sync-outbox:acct-A` đã được yêu cầu enqueue; ghi WorkInfo phù hợp với account:

~~~text
workId = (UUID của work cần kiểm tra)
uniqueName = sync-outbox:acct-A
state = ENQUEUED hoặc RUNNING
runAttemptCount = số lượt thực thi báo bởi WorkInfo
constraints = connected network nếu có
~~~

Nếu ENQUEUED do offline, điều đó **phù hợp S1**. Nếu không có work nào nhưng outbox PENDING, kiểm tra đoạn **Room commit → enqueue** và cơ chế reconciliation khi process chết ở giữa.

### Bước 3 — Bật mạng rồi ghi request

Cho môi trường debug trở lại trạng thái online, theo dõi **Network Inspector** và xác minh:

~~~text
PUT  /v1/accounts/acct-A/notes/note-42
operationId = op-42-v8
clientVersion = 8
expectedServerVersion = 7
requestId = req-42-attempt-1
response status = 200
response.operationId = op-42-v8
response.serverVersion = 8
~~~

Nếu chỉ nhìn HTTP 200 mà không đọc **ACK ID/version**, còn thiếu bằng chứng để đánh dấu S3. Nếu request không có trong Inspector, xem WorkInfo và hỗ trợ capture trước khi kết luận không gửi.

### Bước 4 — Query Room lần thứ hai, sau khi client xử lý ACK

Chạy lại Q1/Q2. Kỳ vọng:

~~~text
Q1:
localVersion=8
serverVersion=8
syncState=SYNCED

Q2:
operationId=op-42-v8
state=ACKED
lastHttpStatus=200
attemptCount=1
~~~

Nếu Network Inspector cho thấy 200 nhưng Q2 vẫn SENDING, có thể app crash/exception giữa **nhận response và Room commit**. Nếu Q2 ACKED nhưng Q1 PENDING, điều tra **logic transaction/điều kiện cập nhật** và trường hợp đã có edit mới; không vội kết luận lỗi nếu note đã lên v9 khi ACK v8 đến.

### Bước 5 — Chứng minh UI đang phản ánh Room state

Màn hình Compose nên collect Flow từ Room qua ViewModel. Khi Q1 đã SYNCED:

- Nếu UI vẫn ghi PENDING, kiểm tra UI đang quan sát **accountId/noteId** nào, có `stateIn`/Flow collector còn hoạt động hay không.
- Kiểm tra map trạng thái và việc lifecycle tạm dừng collector.
- Kiểm tra có dùng một cache/ViewModel khác, account switch, memo hóa sai hoặc UI chỉ render giá trị lần đầu.
- Nếu Room ghi SYNCED **rồi lại PENDING**, có thể có edit mới hoặc một callback cũ ghi đè; kiểm tra version/operationId mới chứ không chỉ text chip.

### 9.1. Timeline chứng cứ mẫu

**Các mốc thời gian dưới đây chỉ là thứ tự tương đối của một lần demo**, không tuyên bố độ trễ thực tế của thiết bị hay backend.

| Mốc | Bằng chứng | Kết luận hợp lệ |
| --- | --- | --- |
| T0 | Room S1: v8/7, outbox PENDING | Edit đã commit local và chờ gửi. |
| T1 | WorkInfo ENQUEUED (network constraint unmet) | Chưa cần có request. |
| T2 | WorkInfo RUNNING, outbox SENDING/attempts=1 | Worker bắt đầu gửi hoặc đang xử lý; chưa có ACK. |
| T3 | Network Inspector: PUT op-42-v8, 200, body ACK v8 | Client nhận phản hồi có vẻ thành công theo contract; cần xác minh parse/commit. |
| T4 | Room: op-42-v8 ACKED, note v8/8 SYNCED | Local đã ghi trạng thái sau ACK. |
| T5 | Compose chip đổi “Đã đồng bộ” | UI theo đúng kết quả Room. |

**Đừng đảo mối quan hệ nhân quả:** T3 không thay cho T4; T4 không thay cho T5. Nếu T5 đến chậm, cần xem lỗi quan sát/mapping; nếu T4 không có, cần debug vùng T3→T4.

### 9.2. Mẫu biên bản kiểm tra có thể sao chép

~~~text
CASE: sync-note-42
BUILD: debug / applicationId đã xác minh
DEVICE/API: (ghi đúng thực tế)
PROCESS: (ghi đúng thực tế)
ACCOUNT: acct-A (test-only)
NOTE: note-42
OPERATION: op-42-v8
EXPECTED_VERSION: 7
CLIENT_VERSION: 8

DB_NAME: offline_notebook.db
DB_BEFORE:
  note.localVersion=8, note.serverVersion=7
  note.syncState=PENDING
  outbox.state=PENDING, attemptCount=0

WORK:
  uniqueName=sync-outbox:acct-A
  workId=(UUID của lượt thực thi)
  state/attempts=(ghi đúng quan sát)

NETWORK:
  supportedCapture=(yes/no/unknown)
  requestId=(ghi ID đã redacted nếu cần)
  method/path=PUT /v1/accounts/.../notes/...
  operationId=op-42-v8
  status=200
  ack.operationId=op-42-v8
  ack.serverVersion=8
  token/body=(REDACTED)

DB_AFTER:
  note.localVersion=(thực đo)
  note.serverVersion=(thực đo)
  note.syncState=(thực đo)
  outbox.state=(thực đo)
  outbox.lastHttpStatus=(thực đo)

UI:
  visibleAccount=(thực đo)
  chip=(thực đo)

FINDING:
  Mũi tên bị đứt: (ghi 1 đoạn cụ thể)
  Giả thuyết + bằng chứng: (...)
  Bước tái hiện/test: (...)
~~~

**Biên bản có giá trị** khi phân biệt **expected** và **observed**. Không điền ACK v8 vào cột observed chỉ vì đó là kết quả bạn mong đợi.

## 10. Cây quyết định: phát hiện vùng lỗi trước khi sửa code

~~~text
UI vẫn hiện "Chờ đồng bộ"
           │
           ▼
Q1/Q2 Database Inspector có local edit và outbox không?
     ├── KHÔNG → lỗi Save/Room transaction/account DB
     │
     └── CÓ
          │
          ▼
WorkManager có work đúng account không?
     ├── KHÔNG → lỗi enqueue/reconcile/unique name
     └── CÓ
          │
          ▼
Work có được phép chạy/đang RUNNING không?
     ├── ENQUEUED/BLOCKED → constraints/quota/prerequisite
     └── RUNNING/terminal
          │
          ▼
Network Inspector có PUT đúng op không?
     ├── KHÔNG
     │    ├── Worker chưa gọi client → auth/query/logic
     │    └── Client đã gọi → kiểm tra hỗ trợ capture/process/backend
     │
     └── CÓ
          │
          ▼
Response là gì?
     ├── 401/403 → credential/quyền/account
     ├── 409/412 → version conflict/ETag
     ├── timeout/5xx/429 → retry/backoff/idempotency
     └── 2xx với ACK đúng
          │
          ▼
Q1/Q2 đã commit SYNCED/ACKED đúng version chưa?
     ├── CHƯA → parse/transaction/condition/race
     └── RỒI
          │
          ▼
Compose vẫn hiện PENDING?
     ├── CÓ → Flow/StateFlow/lifecycle/cache/account mapping
     └── KHÔNG → đường đồng bộ hoàn tất theo contract
~~~

**Cách dùng:** Chọn nhánh từ **bằng chứng quan sát**, không chọn từ cảm giác. Mỗi nhánh có một bài test đối chứng độc lập để xác minh nguyên nhân. Ví dụ, một HTTP 401 và một timeout có thể cùng tạo chip “Chờ đồng bộ”, nhưng xử lý đúng **khác nhau hoàn toàn**.

### 10.1. Hai lỗi có cùng ảnh chụp màn hình

**Ca A:** Q1 PENDING, Q2 PENDING, WorkInfo ENQUEUED, Network Inspector trống. Do không có mạng, đây có thể là **hành vi hợp lệ**.

**Ca B:** Q1 PENDING, Q2 SENDING, WorkInfo RUNNING, Network Inspector hiện HTTP 200 với ACK đúng, nhưng DB không chuyển ACKED. Đây **không còn là vấn đề kết nối**; ưu tiên kiểm tra vùng parse/transaction/race sau HTTP.

**Không chữa cả hai bằng cách gọi enqueue 20 lần.** Việc retry tùy tiện che dấu vùng lỗi, tăng request trùng và có thể tạo thêm race.

### 10.2. Một HTTP 200 chưa đủ khi server dùng batch API

Nếu app gửi một batch chứa **op-A**, **op-B**, **op-C**:

~~~json
{
  "results": [
    {"operationId":"op-A","status":"APPLIED"},
    {"operationId":"op-B","status":"CONFLICT"},
    {"operationId":"op-C","status":"RETRY_LATER"}
  ]
}
~~~

HTTP status tổng thể có thể là 200 nhưng **chỉ op-A** được ACK. Database Inspector phải đối chiếu **từng operationId**; không được `UPDATE sync_outbox SET state='ACKED' WHERE accountId='acct-A'` chỉ vì batch HTTP thành công ở transport.

## 11. Room transaction: tại sao HTTP 200 không tự làm outbox ACKED?

Đường network và database **không cùng một transaction nguyên tử**. Server có thể commit, gửi ACK, nhưng client bị kill trước khi ghi Room. Do đó cần **quy tắc ACK an toàn và có thể chạy lại** thay vì chỉ gọi:

~~~kotlin
// PSEUDOCODE SAI: mạng trả 200 là đổi tất cả ghi chú sang SYNCED.
if (response.isSuccessful) {
    showSyncedSnackbar()
    dao.markAllSynced()
}
~~~

### 11.1. DAO cập nhật có điều kiện

Thêm các hàm sau vào DAO dành cho xử lý trạng thái (có thể gộp vào SyncDiagnosticsDao ở mục 5 khi tích hợp):

~~~kotlin
package com.example.notebook.diagnostics

import androidx.room.Dao
import androidx.room.Query

@Dao
interface SyncTransitionDao {

    @Query(
        "UPDATE sync_outbox " +
            "SET state = 'SENDING', " +
            "attemptCount = attemptCount + 1, " +
            "lastErrorCode = NULL " +
            "WHERE accountId = :accountId " +
            "AND operationId = :operationId " +
            "AND state IN ('PENDING', 'WAITING_RETRY')"
    )
    suspend fun claim(
        accountId: String,
        operationId: String
    ): Int

    @Query(
        "UPDATE sync_outbox " +
            "SET state = 'ACKED', lastHttpStatus = :httpStatus, " +
            "lastErrorCode = NULL, nextAttemptAtMillis = NULL " +
            "WHERE accountId = :accountId " +
            "AND operationId = :operationId " +
            "AND state = 'SENDING'"
    )
    suspend fun markOperationAcked(
        accountId: String,
        operationId: String,
        httpStatus: Int
    ): Int

    @Query(
        "UPDATE notes SET serverVersion = :newServerVersion, " +
            "syncState = 'SYNCED' " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "AND localVersion = :sentClientVersion " +
            "AND serverVersion = :expectedOldServerVersion " +
            "AND syncState = 'PENDING'"
    )
    suspend fun markNoteSyncedIfUnchanged(
        accountId: String,
        noteId: String,
        sentClientVersion: Long,
        expectedOldServerVersion: Long,
        newServerVersion: Long
    ): Int

    @Query(
        "UPDATE sync_outbox " +
            "SET state = 'WAITING_RETRY', " +
            "lastHttpStatus = :status, lastErrorCode = :code, " +
            "nextAttemptAtMillis = :retryAtMillis " +
            "WHERE accountId = :accountId " +
            "AND operationId = :operationId " +
            "AND state = 'SENDING'"
    )
    suspend fun scheduleRetry(
        accountId: String,
        operationId: String,
        status: Int?,
        code: String,
        retryAtMillis: Long
    ): Int

    @Query(
        "UPDATE sync_outbox " +
            "SET state = 'CONFLICT', lastHttpStatus = 409, " +
            "lastErrorCode = 'VERSION_CONFLICT' " +
            "WHERE accountId = :accountId " +
            "AND operationId = :operationId " +
            "AND state = 'SENDING'"
    )
    suspend fun markConflict(
        accountId: String,
        operationId: String
    ): Int
}
~~~

**Ý nghĩa số hàng bị đổi:** `claim() == 1` chứng tỏ Worker **đã chuyển trạng thái** của đúng operation từ một trạng thái cho phép; `claim() == 0` nghĩa là operation đã bị Worker khác claim, đã terminal, sai account hoặc không tồn tại. Không tự gửi request khi không claim được.

**Giới hạn mẫu:** Một ứng dụng production còn cần **lease/heartbeat**, recovery cho SENDING sau process death, chính sách retry count/nextAttempt, khóa theo account và xung đột nhiều operation trên cùng note. Một cột state đơn giản không đảm bảo exactly-once trên nhiều process; ví dụ chỉ minh họa cách dùng **conditional UPDATE** để tránh lỗi phổ biến.

### 11.2. Kiểm tra ACK trước khi commit

~~~kotlin
package com.example.notebook.diagnostics

data class SyncAck(
    val operationId: String,
    val noteId: String,
    val serverVersion: Long,
    val result: String
)

sealed interface ApplyAckResult {
    data object SyncedCurrentEdit : ApplyAckResult
    data object AckedButNewerEditExists : ApplyAckResult
    data object AlreadyAcked : ApplyAckResult
    data object NotApplicable : ApplyAckResult
    data object InvalidAck : ApplyAckResult
}
~~~

Ví dụ repository chịu trách nhiệm việc chuyển trạng thái khi response có 200 và body hợp đồng hợp lệ:

~~~kotlin
package com.example.notebook.diagnostics

import androidx.room.RoomDatabase
import androidx.room.withTransaction

class AckRepository(
    private val database: RoomDatabase,
    private val diagnostics: SyncDiagnosticsDao,
    private val transitions: SyncTransitionDao
) {
    suspend fun applySuccessfulAck(
        accountId: String,
        operationId: String,
        ack: SyncAck,
        httpStatus: Int
    ): ApplyAckResult = database.withTransaction {
        val operation = diagnostics.findOperation(
            accountId, operationId
        ) ?: return@withTransaction ApplyAckResult.NotApplicable

        if (operation.state == "ACKED") {
            return@withTransaction ApplyAckResult.AlreadyAcked
        }

        if (operation.state != "SENDING") {
            return@withTransaction ApplyAckResult.NotApplicable
        }

        if (
            ack.operationId != operation.operationId ||
            ack.noteId != operation.noteId ||
            ack.result != "APPLIED" ||
            ack.serverVersion <= operation.expectedServerVersion ||
            httpStatus !in 200..299
        ) {
            return@withTransaction ApplyAckResult.InvalidAck
        }

        val acked = transitions.markOperationAcked(
            accountId, operationId, httpStatus
        )
        if (acked != 1) {
            return@withTransaction ApplyAckResult.NotApplicable
        }

        val updated = transitions.markNoteSyncedIfUnchanged(
            accountId = accountId,
            noteId = operation.noteId,
            sentClientVersion = operation.clientVersion,
            expectedOldServerVersion =
                operation.expectedServerVersion,
            newServerVersion = ack.serverVersion
        )

        if (updated == 1) {
            ApplyAckResult.SyncedCurrentEdit
        } else {
            // Ví dụ localVersion đã lên 9 khi ACK v8 tới.
            // Không được báo note hiện tại là SYNCED.
            ApplyAckResult.AckedButNewerEditExists
        }
    }
}
~~~

**Tác dụng chẩn đoán:** Trong Database Inspector bạn thấy cả **outbox ACKED** và **note vẫn PENDING** khi có edit mới. Trường hợp này **không nhất thiết là lỗi**: operation v8 đã được ACK, nhưng note local hiện tại có thể là v9 và đang chờ một operation tiếp theo.

**Đặc biệt quan trọng:** `AckedButNewerEditExists` cần được đưa vào **quy trình đối soát version**. Nếu note đã lên v9, metadata serverVersion của note và expectedServerVersion của operation v9 có thể cần được rebase/serialise theo contract. **Không tự mutate payload/idempotency key của operation đã gửi**; với operation chưa gửi, có thể lập kế hoạch rebase an toàn, hoặc xử lý conflict theo thiết kế offline-first. Đoạn mã minh họa **không** phải một engine xử lý mọi chuỗi edit cạnh tranh.

### 11.3. Cập nhật ACK và ghi chú phải cùng Room transaction

Nếu làm hai bước độc lập:

~~~text
T0: outbox state = ACKED, COMMIT
T1: process chết
T2: notes vẫn PENDING, serverVersion=7
~~~

App có thể lâm vào trạng thái không khớp mà không còn operation PENDING để quét lại. Dùng `database.withTransaction` cho nhóm cập nhật có liên quan và ghi đủ metadata để reconcile khi có thế hệ edit mới. **Room transaction đảm bảo tính nguyên tử giữa các bảng local**, không đảm bảo HTTP + server + Room là một transaction chung.

### 11.4. Đối chiếu điều kiện UPDATE bằng số hàng

Một sai lầm hay gặp là gọi DAO update nhưng **không kiểm tra số row**:

~~~kotlin
val affected = transitions.markNoteSyncedIfUnchanged(
    accountId, noteId, sentClientVersion,
    expectedOldServerVersion, newServerVersion
)

if (affected == 0) {
    // Tìm hiểu: accountId/noteId khác? localVersion khác?
    // serverVersion đã thay? state không còn PENDING?
}
~~~

**Không đổi WHERE sang chỉ noteId để “UPDATE được một row”.** Làm vậy có thể tạo bug dữ liệu A/B hoặc ghi đè một edit mới. Hãy dùng SELECT đối chiếu **tất cả giá trị trong WHERE** rồi sửa logic nguyên nhân.

### 11.5. Không dùng Network Inspector để suy số lần commit local

Một HTTP request có thể kéo theo nhiều DAO calls, một batch transaction hoặc không có cập nhật nào nếu ACK bị từ chối. Để tìm lỗi transaction, cần:

1. Bằng chứng response/ack.operationId, ack.version.
2. Log redacted cho **ACK validation accepted/rejected** với reason code.
3. Kết quả **DAO affected rows** và transaction success/failure.
4. Q1/Q2 sau commit, đã chạy lại để tránh snapshot cũ.

**Không log payload body của ghi chú thật** để debug lỗi `affected=0`; accountId/noteId/operationId giả hoặc đã redacted, revision và trạng thái thường đủ.

## 12. Vì sao HTTP 200 nhưng outbox vẫn PENDING?

Đây là trọng tâm của case được giao. Các nguyên nhân phải phân biệt bằng bằng chứng:

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm chứng bổ sung |
| --- | --- | --- |
| 200 thuộc **op khác** | Có request đồng bộ khác chạy gần đó. | So operationId trong body và Q2. |
| 200 nhưng `result=QUEUED` | Server chỉ nhận vào hàng đợi, chưa áp dụng. | Đọc contract, kiểm tra receipt/polling. |
| 200 có ACK đúng, app log parse lỗi | Response schema/version không tương thích client. | Exception và body đã redacted; contract test. |
| 200 ACK đúng, DB vẫn SENDING | Crash/cancel/exception trước local commit. | Timeline T3–T4, stack trace/Room error. |
| 200 ACK đúng, `affectedRows=0` | WHERE account/version/state không khớp. | SELECT Q1/Q2 và log affected count. |
| Outbox ACKED nhưng note PENDING | Note đã sửa thêm lên v9 hoặc transaction/mapping sai. | Kiểm tra localVersion và operation v9. |
| Q1/Q2 đã S3 nhưng UI PENDING | Flow/StateFlow/Compose đang dùng cache, sai account hoặc không collect. | Observe Room Flow, ViewModel state, lifecycle. |
| Inspector báo PENDING dù log DB commit | Result set cũ hoặc nhầm database/process. | Rerun query, kiểm tra DB filename/process/account. |
| HTTP 200 nhưng server vẫn có v7 | Contract server đã trả accepted nhưng chưa commit, hoặc bug server. | Backend receipt/transaction log theo request ID. |

**Không “sửa nhanh” bằng cách đổi state từ PENDING sang SYNCED trong Database Inspector.** Điều đó làm mất chính bằng chứng cần phân tích và có thể khiến một operation chưa gửi bị bỏ qua. Thay bằng một test tái lập với fake ACK, DAO affected-row check và Room transaction.

## 13. Các kịch bản HTTP lỗi: cùng chip UI, nhiều nguyên nhân

Những kịch bản dưới đây **độc lập**, đều bắt đầu từ **S1** trừ khi được nói rõ: note-42 localVersion=8/serverVersion=7/PENDING, outbox op-42-v8/PENDING, không có ACK trước đó. Không cộng dồn attemptCount, version hoặc hậu quả giữa các ca.

### 13.1. Ca HTTP 401: token hết hạn hoặc thiếu xác thực

**Network Inspector:**

~~~http
PUT /v1/accounts/acct-A/notes/note-42 HTTP/1.1
Idempotency-Key: op-42-v8
Authorization: Bearer <REDACTED>

HTTP/1.1 401 Unauthorized
~~~

**Database Inspector kỳ vọng sau khi client xử lý lỗi:**

~~~text
notes:
  localVersion=8, serverVersion=7, syncState=PENDING

sync_outbox:
  operationId=op-42-v8
  state=AUTH_REQUIRED
  lastHttpStatus=401
  lastErrorCode=AUTH_EXPIRED hoặc AUTH_REQUIRED theo contract
~~~

**Không xóa note và outbox chỉ vì 401.** Người dùng đã lưu bản sửa local; UI có thể hiển thị “Đã lưu trên thiết bị, cần đăng nhập lại để đồng bộ”. Quyết định refresh token, yêu cầu đăng nhập hoặc tạm treo work phụ thuộc security policy. Không retry 401 vô hạn với cùng credential lỗi.

**Cần phân biệt:** HTTP **401** thường là vấn đề authentication; HTTP **403** thường thể hiện yêu cầu có danh tính nhưng không đủ quyền theo chính sách server. Tuy nhiên **backend contract mới là nguồn định nghĩa**: không suy chắc chắn chỉ từ status nếu server ánh xạ lỗi khác. Với 403, càng không tự dùng tài khoản B/token B để gửi thao tác của A.

**Checklist:** Q1 vẫn v8/7; Q2 không ACKED; WorkManager không tuyên bố toàn bộ đã sync; UI yêu cầu xử lý auth đúng tài khoản.

### 13.2. Ca HTTP 409/412: phiên bản cạnh tranh

Giả sử khi op-42-v8 được gửi, server đã lên **version 9** do một thiết bị khác sửa note-42.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "noteId": "note-42",
  "serverVersion": 9,
  "reason": "VERSION_CONFLICT"
}
~~~

**Nếu API dùng ETag/If-Match**, lỗi kiểm tra precondition có thể là **412 Precondition Failed** thay vì 409. Cả hai đều phải được hiểu theo hợp đồng server thực tế.

**Chuyển trạng thái hợp lệ:**

~~~text
Q1 notes: localVersion=8, serverVersion=7,
          syncState=NEEDS_ATTENTION

Q2 outbox: op-42-v8, state=CONFLICT,
           lastHttpStatus=409
~~~

**Không retry mãi op-42-v8 với expectedVersion=7** nếu server giữ version 9 và không có chiến lược merge. App cần lấy dữ liệu server theo account/authorization, cho người dùng chọn phiên bản hoặc thực hiện merge có quy tắc; sau đó tạo **ý định mới** với expectedVersion phù hợp, không âm thầm gắn payload mới vào operationId đã gửi.

**Database Inspector cho biết local còn gì; Network Inspector cho biết server trả conflict gì.** Nếu không giữ cả hai phía, bạn không xác định được người dùng cần giải quyết mâu thuẫn nào.

### 13.3. Ca HTTP 429 và 5xx: chờ retry có backoff

~~~text
Attempt #1:
  PUT op-42-v8
  HTTP 429 Too Many Requests
  Retry-After: 60 (nếu server có header theo contract)

Hoặc:
  HTTP 503 Service Unavailable
~~~

**Trạng thái local đúng:**

~~~text
notes: PENDING
outbox: WAITING_RETRY
lastHttpStatus: 429 hoặc 503
nextAttemptAtMillis: deadline do client tính hợp lệ
operationId: op-42-v8 (không đổi)
~~~

WorkManager có thể retry theo backoff, constraints/quota. **Không dùng Busy Loop** gọi API ngay hàng trăm lần, không chuyển SYNCED chỉ vì máy online. Với 429, chú ý Retry-After nếu server gửi; với 5xx cần giới hạn retry/giám sát theo chính sách. **nextAttemptAtMillis** trong bảng là metadata nghiệp vụ; không bảo đảm WorkManager chính xác chạy vào mili-giây đó.

### 13.4. Ca HTTP timeout sau commit: không thể suy server chưa xử lý

~~~text
T0: Worker gửi op-42-v8.
T1: Server đã ghi phiên bản 8 và idempotency receipt.
T2: Kết nối đứt trước khi client nhận HTTP response.
T3: Client thấy IOException/timeout, không có ACK hợp lệ.
T4: Room giữ outbox WAITING_RETRY, notes PENDING.
T5: Retry cùng op-42-v8, server trả receipt v8 đã lưu.
T6: Client nhận ACK, Room commit ACKED/SYNCED.
~~~

**Chứng cứ trên Network Inspector:** Có thể thấy request đầu **bị abort/timeout**, request thứ hai trả 200; cũng có thể không có chi tiết response đầu nếu kết nối mất. **Không có response ≠ không có server commit**.

Nếu retry tạo operationId mới, backend có thể coi đó là ý định khác và thực hiện side effect trùng. Vì vậy cần **idempotency key được giữ bền trong Room outbox** và backend lưu receipt/kiểm tra cùng payload theo contract. Không tuyên bố hệ thống “exactly once” chỉ vì fake test đã chạy một lần.

### 13.5. Ca offline: không có HTTP là đúng

~~~text
Network state: offline
Room:
  notes v8/7 PENDING
  outbox op-42-v8 PENDING
WorkInfo:
  ENQUEUED (chờ NetworkType.CONNECTED)
Network Inspector:
  không có request của op-42-v8
UI:
  "Đã lưu trên thiết bị, chờ đồng bộ"
~~~

**Hành vi này có thể hoàn toàn đúng.** Mục tiêu UI offline-first là không mất bản sửa local, không phải luôn có HTTP request ngay sau khi bấm Lưu. Khi online, một WorkManager scheduling test khác mới đánh giá việc đồng bộ được đánh thức.

### 13.6. Ca HTTP 200 nhưng body không khớp operationId

~~~json
{
  "operationId": "op-42-v7",
  "noteId": "note-42",
  "serverVersion": 8,
  "result": "APPLIED"
}
~~~

Mặc dù HTTP 200, đây **không phải ACK hợp lệ cho op-42-v8**. Client phải từ chối đánh dấu ACKED; ghi log redacted về mismatch và điều tra backend/client mapping. Không “sửa” bằng cách lấy `serverVersion=8` rồi cập nhật bất kỳ outbox entry của note-42.

### 13.7. Ca mạng trả thành công nhưng Room transaction lỗi

~~~text
Network Inspector: HTTP 200, ACK op-42-v8 v8.
Room transaction: SQLiteConstraintException
                  hoặc DB closed/locked trong môi trường lỗi.
Q1/Q2 sau refresh: PENDING/SENDING như trước.
~~~

Điểm cần kiểm tra **không nằm ở endpoint**; hãy xem stack trace/redacted diagnostics, DAO affected row, transaction và DB lifecycle. Outbox cần còn cơ chế reconcile/retry an toàn khi client hồi phục. **Không tự đẩy HTTP request mới với payload khác** vì server có thể đã commit thao tác cũ.

### 13.8. Ca đổi tài khoản khi Worker còn chạy

~~~text
T0: acct-A có op-42-v8 PENDING.
T1: Worker A bắt đầu gửi.
T2: Người dùng logout A, login acct-B.
T3: Server trả ACK của A.
~~~

Ở T3, mọi write local phải có điều kiện **accountId='acct-A'**; UI B **không** được render note A hoặc nhận thông báo “Ghi chú của B đã đồng bộ” từ kết quả A. Worker A phải dùng credential A hợp lệ (hoặc dừng theo chính sách single-active-account), không lấy token B chỉ vì B đang mở màn hình.

**Hai Inspector giúp xác minh cả hai phía**: Network Inspector cho thấy request target acct-A/credential scope theo dấu vết đã redacted; Database Inspector kiểm tra Q2 của **A** và đối chứng các bảng **B không đổi**. Ở production, authorization vẫn phải được server thực thi.

## 14. Những trạng thái dễ đánh lừa khi nhìn một Inspector

### 14.1. Outbox SENDING nhưng Network Inspector chưa có request

Worker thường chuyển PENDING → SENDING **trước khi** gọi HTTP. Giữa hai bước có thể có:

- Không có credential hợp lệ/refresh token thất bại.
- Process death/coroutine bị hủy.
- Serialization payload hoặc validation thất bại.
- Lock/semaphore chờ một upload trước đó.
- HTTP client đang chờ connection/TLS/DNS.

**Không kết luận SENDING = request đã tới server.** Thêm log correlation ở điểm trước/sau HTTP call và thời gian bắt đầu. Nếu SENDING tồn tại lâu sau process death, cần **lease/reconcile** để đưa vào trạng thái có thể retry theo policy.

### 14.2. HTTP request xuất hiện hai lần nhưng WorkInfo chỉ RUNNING một lượt

Một Worker có thể gửi retry nội bộ ở tầng HTTP client/interceptor, hoặc WorkManager runAttemptCount không phải số request gửi. Tách:

~~~text
Work execution #1
  ├── HTTP attempt #1 → timeout
  └── HTTP attempt #2 → success
~~~

Đối chiếu `operationId` bất biến và **requestId theo từng HTTP attempt**; không giả định một WorkInfo.RUNNING bằng một dòng request trong Network Inspector.

### 14.3. WorkInfo.SUCCEEDED nhưng SQL count(PENDING) > 0

Điều này có thể do Worker chỉ xử lý một batch, bỏ qua operation đang chờ user hoặc có race: một operation mới được commit sau khi Worker quét hàng đợi nhưng trước khi work kết thúc. Một chiến lược **KEEP unique work** có thể làm lượt enqueue mới không tạo work bổ sung nếu old work vẫn RUNNING.

**Không sửa bằng cách ép tất cả operation ACKED.** Thêm cơ chế reconcile pending khi app khởi động/khi Worker hoàn tất, hoặc thiết kế queue-drain/đánh thức có kiểm chứng. Test race bằng fake scheduler và Room, chứ không chỉ bắt Worker chạy nhanh hơn.

### 14.4. Database Inspector hiển thị bản ghi khác với UI

Một số nguyên nhân khác nhau:

| SQL Q1 | UI | Hướng kiểm tra |
| --- | --- | --- |
| SYNCED v8/8 | PENDING | Room Flow collector, StateFlow mapping, lifecycle, cache, nhầm tài khoản. |
| PENDING v8/7 | SYNCED | UI dựa vào HTTP 200/WorkInfo thay vì Room commit; lỗi UX nghiêm trọng. |
| SYNCED v8/8 | SYNCED | Đúng hiện tại, nhưng còn outbox operation khác? Kiểm tra Q3. |
| PENDING v9/8 | PENDING | Có thể **đúng** vì người dùng vừa sửa sau ACK v8. |
| Không có row A | UI hiển thị note A | Có thể UI cache stale, database khác, account mismatch hoặc dữ liệu test còn trong memory. |

**Không chỉ so chuỗi chữ “SYNCED/PENDING”.** Đối chiếu cả **localVersion/serverVersion/operationId** và accountId để xác định UI đang phản ánh edit nào.

## 15. Transaction, WAL và “dữ liệu chưa kịp cập nhật”

### 15.1. Database Inspector chỉ thấy dữ liệu đã commit theo quy tắc SQLite

Một transaction Room có thể đang giữ nhiều thao tác chưa commit:

~~~text
T0: beginTransaction
T1: UPDATE notes SET syncState='SYNCED' ...
T2: UPDATE sync_outbox SET state='ACKED' ...
T3: commit
~~~

Nếu Database Inspector truy vấn từ **connection khác trước T3**, bình thường nó không thể coi hai UPDATE chưa commit là dữ liệu đã hoàn tất; SQLite bảo đảm isolation theo chế độ giao dịch. Khi bạn rerun sau T3, nó mới phải nhìn thấy trạng thái mới theo phạm vi connection/database đúng.

**Không cố dừng debugger vô hạn giữa hai UPDATE** rồi nhìn Database Inspector và kết luận “outbox đã sai”. Việc giữ breakpoint trong transaction còn có thể giữ lock và làm thay đổi timing, gây timeout hoặc làm UI/Worker khác bị chậm.

### 15.2. WAL không phải một database thứ hai chứa sự thật khác

Room/SQLite có thể dùng **Write-Ahead Logging (WAL)**. Bạn có thể thấy các file có hậu tố `-wal` và `-shm`; bản ghi đã commit có thể nằm trong WAL trước khi được checkpoint về main DB file. Vì vậy:

- **Không chỉ copy file .db chính khi app còn đang ghi** rồi suy luận bản ghi bị mất, nếu snapshot không xử lý WAL/connection đúng cách.
- **Không xóa .db-wal hoặc .db-shm thủ công** để “sửa” việc Inspector không thấy dữ liệu; làm vậy có thể làm hỏng database.
- Dùng Database Inspector/SQLite connection phù hợp hoặc API backup/snapshot nhất quán của database khi cần tạo bản sao chẩn đoán.
- `RoomDatabase.withTransaction` commit local khác `WorkManager.Result.success()` và khác HTTP ACK.

**Khi phát hiện DB cũ trong Inspector:** Trước hết rerun query, xác minh process và file; chỉ sau đó mới xem vấn đề WAL/checkpoint, không lấy WAL làm lời giải thích mặc định cho mọi lỗi.

### 15.3. Mở Inspector có thể làm thay đổi timing

Tùy công cụ/phiên bản, việc chạy query trực tiếp, breakpoint, đóng/mở process hoặc ghi dữ liệu từ Inspector có thể ảnh hưởng lock/timing của ứng dụng. Một bug race chỉ xuất hiện khi chạy không có debugger có thể biến mất khi Inspector đang mở.

**Chiến lược:** Kết hợp:

1. Test tái lập bằng fake network/Room với scheduler kiểm soát được.
2. Log correlation redacted tại ranh giới transaction.
3. Inspector để xác minh trạng thái thực tế **trước và sau** những mốc có ý nghĩa.
4. Chạy lại không attach debugger để xác định race có bị thay đổi bởi công cụ hay không.

### 15.4. Direct SQL trong Database Inspector có thể bỏ qua luật nghiệp vụ

Nếu gõ:

~~~sql
-- KHÔNG chạy để "chữa" lỗi trong dữ liệu thật:
UPDATE sync_outbox
SET state = 'ACKED'
WHERE operationId = 'op-42-v8';
~~~

bạn có thể biến một operation chưa được server ACK thành ACKED, bỏ qua kiểm tra account, serverVersion, transaction và idempotency. Câu UPDATE trực tiếp có thể kích hoạt hoặc không kích hoạt luồng cập nhật UI theo cách bạn kỳ vọng, tùy connection/invalidation; **không dùng nó làm bằng chứng hành vi DAO production**.

Khi cần thử sửa SQL có chủ đích, tạo **database fixture riêng**, ghi rõ “đã can thiệp trực tiếp bằng SQL”, tái seed để trở lại trạng thái chuẩn sau thử nghiệm. Chẩn đoán nguyên nhân ban đầu nên dùng **SELECT read-only**.

### 15.5. Cần kiểm tra nhiều database khi ứng dụng tách user

Một số hệ thống dùng một file DB cho mỗi account; những hệ thống khác dùng một DB chung có **accountId trong khóa**. Do đó:

- Với database chung: mọi query phải lọc accountId.
- Với database tách file: xác minh đường dẫn tên DB và user profile đúng, không mở file của account trước.
- Với process riêng cho sync: xác minh Worker dùng cùng storage/context và DB schema/migration đúng.
- Với app có direct boot/device-protected storage: có thể có vùng lưu trữ khác với credential-protected storage; không nhầm dữ liệu đã mở khóa với dữ liệu trước unlock.

**Không suy rằng “cùng package name” là cùng database đã được mở**, đặc biệt khi test APK, app variants, multiple users hoặc process life cycle phức tạp.

## 16. Correlation log: nối các mảnh chứng cứ mà không lộ bí mật

Hai Inspector có thể không hiển thị đầy đủ **lý do** một DAO update trả 0 rows hoặc vì sao Worker skip một operation. App nên có debug logging/structured diagnostics chứa **định danh giả hoặc đã redacted**, mốc và reason code, không chứa toàn bộ HTTP body.

### 16.1. Các sự kiện tối thiểu nên có

| Event code | Trường cần ghi | Mục đích |
| --- | --- | --- |
| LOCAL_EDIT_COMMITTED | account scope, noteId, operationId, localVersion | Khẳng định Room đã có S1. |
| WORK_ENQUEUED | unique name, workId nếu có | Tìm khoảng commit → scheduling. |
| WORK_STARTED | workId, runAttemptCount, account scope | Nối WorkInfo với batch xử lý. |
| OP_CLAIMED | operationId, affectedRows | Biết Worker có thực sự claim operation. |
| HTTP_ATTEMPT_STARTED | operationId, requestId, method/path đã redacted | Biết có vào HTTP client. |
| HTTP_RESPONSE_RECEIVED | requestId, status, ack operationId/version | Nối Network Inspector với app parse. |
| HTTP_ATTEMPT_FAILED | requestId, mã lỗi/loại timeout | Phân biệt không có ACK với 4xx. |
| ACK_VALIDATED | operationId, accepted/reason code | Tìm lỗi contract ID/version. |
| ACK_ROOM_COMMITTED | operationId, note affectedRows, outbox affectedRows | Khẳng định client đã commit S3. |
| OP_RETRY_SCHEDULED | operationId, reason, next eligible time | Điều tra backoff/WAITING_RETRY. |
| UI_STATE_OBSERVED | account/note scope, state, revision | Tìm lỗi Room Flow → ViewModel → Compose. |

**Không bắt buộc log mọi sự kiện ở release**. Dùng cơ chế debug/staging có kiểm soát, sampling và redaction theo chính sách dữ liệu cá nhân. Chỉ giữ các chỉ số cần thiết cho root cause, không tạo một kho body ghi chú thứ hai trong Logcat.

### 16.2. Logger Kotlin nhận metadata, không nhận body

~~~kotlin
package com.example.notebook.diagnostics

data class SyncDiagnosticEvent(
    val event: String,
    val operationId: String,
    val accountScope: String,
    val noteId: String,
    val requestId: String? = null,
    val httpStatus: Int? = null,
    val affectedRows: Int? = null,
    val reasonCode: String? = null
)

fun interface SyncDiagnosticSink {
    fun record(event: SyncDiagnosticEvent)
}

class InMemoryDiagnosticSink : SyncDiagnosticSink {
    private val recorded = mutableListOf<SyncDiagnosticEvent>()

    override fun record(event: SyncDiagnosticEvent) {
        recorded.add(event)
    }

    fun snapshot(): List<SyncDiagnosticEvent> = recorded.toList()
}
~~~

Đây là fake/debug sink dùng trong **test một luồng**. Nếu nhiều Worker ghi đồng thời, cần sink an toàn đa luồng hoặc kênh sự kiện có owner rõ; không đưa `MutableList` không đồng bộ vào singleton production. `accountScope` trong log thật nên là **alias/redacted identifier**, không phải email hay token.

### 16.3. Biên bản log minh họa không chứa secret

~~~text
T0 LOCAL_EDIT_COMMITTED
   scope=acct-A-test note=note-42 op=op-42-v8 v=8
T1 WORK_ENQUEUED
   scope=acct-A-test work=sync-outbox:acct-A
T2 WORK_STARTED
   scope=acct-A-test attempt=0
T3 OP_CLAIMED
   op=op-42-v8 affectedRows=1
T4 HTTP_ATTEMPT_STARTED
   op=op-42-v8 request=req-42-attempt-1 method=PUT
T5 HTTP_RESPONSE_RECEIVED
   request=req-42-attempt-1 status=200
T6 ACK_VALIDATED
   op=op-42-v8 accepted=true version=8
T7 ACK_ROOM_COMMITTED
   op=op-42-v8 outboxRows=1 noteRows=1
T8 UI_STATE_OBSERVED
   scope=acct-A-test note=note-42 state=SYNCED
~~~

**WorkManager runAttemptCount** có thể bắt đầu từ **0** trong lượt chạy đầu theo API; nó không bằng cột attemptCount của outbox nếu app tăng cột này khi gửi request. Không dùng hai con số như nhau nếu contract không đảm bảo chúng có chung định nghĩa.

### 16.4. Phân biệt idempotency với correlation

Một request ID dùng theo dõi **attempt**; operationId dùng xác định **ý định nghiệp vụ**. Backend nên scope idempotency key theo **account/tenant**, đồng thời kiểm tra payload tương thích với receipt đã có, để không nhận lại key giống nhưng payload khác như một lệnh mới bất ngờ.

**Lỗi khó phát hiện:** log mỗi lần retry với requestId khác và không log operationId, khiến bạn tưởng có ba bản sửa riêng. Trong khi đó Database Inspector chỉ có một outbox row. Thêm operationId test vào cả log và request sẽ giải thích được sự khác biệt.

## 17. Đường dữ liệu Compose: Room SYNCED nhưng chip vẫn PENDING

Khi Q1/Q2 đã chính xác ở S3, đừng tiếp tục retry HTTP chỉ để làm UI đổi chữ. Hãy kiểm tra **Room Flow → ViewModel StateFlow → Compose lifecycle**.

### 17.1. ViewModel quan sát nguồn sự thật local

~~~kotlin
package com.example.notebook.diagnostics

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

sealed interface NoteSyncUiState {
    data object Loading : NoteSyncUiState
    data object NotFound : NoteSyncUiState
    data class Ready(
        val noteId: String,
        val localVersion: Long,
        val serverVersion: Long,
        val syncState: String
    ) : NoteSyncUiState
}

class NoteSyncViewModel(
    accountId: String,
    private val noteId: String,
    dao: NoteFlowDao
) : ViewModel() {
    val ui: StateFlow<NoteSyncUiState> =
        dao.observeNote(accountId, noteId)
            .map { note ->
                if (note == null) {
                    NoteSyncUiState.NotFound
                } else {
                    NoteSyncUiState.Ready(
                        noteId = note.noteId,
                        localVersion = note.localVersion,
                        serverVersion = note.serverVersion,
                        syncState = note.syncState
                    )
                }
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(0L),
                NoteSyncUiState.Loading
            )
}
~~~

DAO tương ứng:

~~~kotlin
package com.example.notebook.diagnostics

import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteFlowDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "LIMIT 1"
    )
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteRow?>
}
~~~

**Khi tích hợp Room:** Khai báo cả `SyncDiagnosticsDao`, `SyncTransitionDao` và `NoteFlowDao` trong abstract RoomDatabase cụ thể cùng entities, compiler/version hợp lệ. Các snippets đang được tách để nhấn mạnh các trách nhiệm; không phải project build sẵn.

### 17.2. Compose render chip từ local state

~~~kotlin
package com.example.notebook.diagnostics

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteSyncChip(viewModel: NoteSyncViewModel) {
    val state by viewModel.ui.collectAsStateWithLifecycle()

    when (val current = state) {
        NoteSyncUiState.Loading ->
            Text("Đang đọc trạng thái...")
        NoteSyncUiState.NotFound ->
            Text("Không tìm thấy ghi chú.")
        is NoteSyncUiState.Ready -> {
            val label = when (current.syncState) {
                "SYNCED" ->
                    if (
                        current.localVersion ==
                        current.serverVersion
                    ) "Đã đồng bộ" else "Cần đối soát phiên bản"
                "PENDING" -> "Đã lưu, chờ đồng bộ"
                "NEEDS_ATTENTION" -> "Cần xử lý xung đột"
                else -> "Đang xử lý"
            }
            Text(label)
        }
    }
}
~~~

**Chỉ minh họa logic chip:** app thật nên dùng resource string cho localization, mã enum/sealed domain state thay vì chuỗi rải khắp code và các nhãn phân biệt AUTH_REQUIRED/WAITING_RETRY. **Không gọi Network Inspector hay WorkManager từ Composable**; Compose chỉ nhận StateFlow.

### 17.3. Điểm kiểm tra khi UI vẫn sai

- ViewModel đang quan sát **accountId='acct-A'** hay account hiện tại đã đổi?
- Có tạo ViewModel mới mỗi lần recompose khiến flow mới quay về Loading?
- `collectAsStateWithLifecycle` đã active chưa hay màn hình STOPPED?
- StateFlow có map **syncState** từ Room hay từ field HTTP success chưa commit?
- Có dùng `remember { derivedStateOf... }` sai key khiến nhãn không theo giá trị mới?
- Room update có được thực hiện qua DAO/connection mà Room tracking có thể invalidation, hay có SQL external/direct-write làm luồng quan sát không nhận thông báo như kỳ vọng?
- Có hai process hoặc hai DB instance khiến invalidation không được cấu hình/quan sát phù hợp?
- Có một pending edit **v9** sau ACK v8, nên UI PENDING thực chất đúng?

**Một test fake UI state** giúp xác định Compose có render SYNCED khi được cấp đúng state. **Một Room instrumented test** giúp xác định Flow phát update sau DAO commit. Nếu cả hai pass nhưng app thật vẫn sai, kiểm tra **wiring/DI/account/lifecycle/process**, đừng nhảy ngay sang lỗi backend.

## 18. Tái hiện bằng test: kiểm tra từng ranh giới, không chờ mạng thật

Inspector quan trọng để nhìn app đang chạy, nhưng một lỗi race/timeout có thể khó tái hiện bằng thao tác thủ công. Hãy tạo **test cùng dữ kiện S1**, chủ động điều khiển response rồi xác nhận Room. Các test dưới đây **không** tự tạo network traffic để Network Inspector xem; chúng giúp cô lập logic trước khi lặp lại case trên thiết bị.

### 18.1. Database Room in-memory cho Android instrumented tests

~~~kotlin
package com.example.notebook.diagnostics

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteRow::class, OutboxRow::class],
    version = 1,
    exportSchema = false
)
abstract class SyncTestDatabase : RoomDatabase() {
    abstract fun diagnostics(): SyncDiagnosticsDao
    abstract fun transitions(): SyncTransitionDao
    abstract fun noteFlows(): NoteFlowDao
}
~~~

**Đây là database dành cho test**, không phải hướng dẫn đổi phiên bản Room production thành 1 hoặc dùng destructive migration. Khi đặt test, cần Room compiler/KSP, AndroidX Test và dependency phù hợp.

### 18.2. Test ACK đúng chuyển cả hai bảng

~~~kotlin
package com.example.notebook.diagnostics

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AckRepositoryInstrumentedTest {
    private lateinit var db: SyncTestDatabase
    private lateinit var repository: AckRepository

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context, SyncTestDatabase::class.java
        ).build()
        repository = AckRepository(
            db, db.diagnostics(), db.transitions()
        )
    }

    @After
    fun tearDown() {
        if (::db.isInitialized) db.close()
    }

    @Test
    fun validAckMakesOutboxAckedAndNoteSynced() = runBlocking {
        seedPendingEdit(db, db.diagnostics())

        assertEquals(
            1,
            db.transitions().claim("acct-A", "op-42-v8")
        )

        val result = repository.applySuccessfulAck(
            accountId = "acct-A",
            operationId = "op-42-v8",
            ack = SyncAck(
                operationId = "op-42-v8",
                noteId = "note-42",
                serverVersion = 8L,
                result = "APPLIED"
            ),
            httpStatus = 200
        )
        assertEquals(
            ApplyAckResult.SyncedCurrentEdit,
            result
        )

        val note = db.diagnostics().findNote(
            "acct-A", "note-42"
        )
        assertNotNull(note)
        assertEquals(8L, note?.localVersion)
        assertEquals(8L, note?.serverVersion)
        assertEquals("SYNCED", note?.syncState)

        val op = db.diagnostics().findOperation(
            "acct-A", "op-42-v8"
        )
        assertEquals("ACKED", op?.state)
        assertEquals(200, op?.lastHttpStatus)
        assertEquals(1, op?.attemptCount)
    }

    @Test
    fun ackFromWrongOperationCannotUpdateNote() = runBlocking {
        seedPendingEdit(db, db.diagnostics())
        db.transitions().claim("acct-A", "op-42-v8")

        val result = repository.applySuccessfulAck(
            accountId = "acct-A",
            operationId = "op-42-v8",
            ack = SyncAck(
                operationId = "op-OTHER",
                noteId = "note-42",
                serverVersion = 8L,
                result = "APPLIED"
            ),
            httpStatus = 200
        )

        assertEquals(ApplyAckResult.InvalidAck, result)
        assertEquals(
            "SENDING",
            db.diagnostics()
                .findOperation("acct-A", "op-42-v8")
                ?.state
        )
        assertEquals(
            "PENDING",
            db.diagnostics()
                .findNote("acct-A", "note-42")
                ?.syncState
        )
    }

    @Test
    fun wrongAccountCannotClaimOperation() = runBlocking {
        seedPendingEdit(db, db.diagnostics())
        assertEquals(
            0,
            db.transitions().claim("acct-B", "op-42-v8")
        )
        assertEquals(
            "PENDING",
            db.diagnostics()
                .findOperation("acct-A", "op-42-v8")
                ?.state
        )
    }
}
~~~

**Mỗi @Test dùng DB mới** để `seedPendingEdit` không gặp duplicate primary key giữa các ca. Test thành công xác minh Q1/Q2 ở S3; test ACK sai ID xác minh **không đổi thành SYNCED**; test account B không thể claim operation A. Một unit test với fake DAO **không thể thay thế** hoàn toàn việc kiểm tra Room SQL WHERE và transaction trên SQLite thật.

**Giới hạn test:** Không có request HTTP thật trong ba test này, vì thế **Network Inspector không phải công cụ để xem chúng gửi PUT**. Dùng Network Inspector khi chạy adapter Retrofit/OkHttp trong app debug hoặc một integration test có network client được hỗ trợ.

### 18.3. Fake server timeout sau commit

~~~kotlin
package com.example.notebook.diagnostics

import java.io.IOException

data class FakeUploadCommand(
    val accountId: String,
    val noteId: String,
    val operationId: String,
    val expectedServerVersion: Long,
    val clientVersion: Long,
    val fakePayloadFingerprint: String
)

class FakeIdempotentSyncServer {
    private val receipts =
        mutableMapOf<Pair<String, String>,
            Pair<FakeUploadCommand, SyncAck>>()

    var failFirstResponse = true
    var sideEffectCount = 0
        private set

    suspend fun put(command: FakeUploadCommand): SyncAck {
        val key = command.accountId to command.operationId
        val prior = receipts[key]

        val ack = if (prior != null) {
            require(prior.first == command) {
                "Same operationId with changed payload"
            }
            prior.second
        } else {
            val created = SyncAck(
                operationId = command.operationId,
                noteId = command.noteId,
                serverVersion =
                    command.expectedServerVersion + 1L,
                result = "APPLIED"
            )
            receipts[key] = command to created
            sideEffectCount++
            created
        }

        if (failFirstResponse) {
            failFirstResponse = false
            throw IOException("Simulated lost HTTP response")
        }
        return ack
    }
}
~~~

Với fake này, **lượt đầu có side effect đã được ghi trong fake receipts**, nhưng client thấy IOException; lượt sau cùng key/payload trả lại receipt mà **không tăng sideEffectCount**. Nếu payload của cùng operationId thay đổi, fake báo lỗi để làm lộ việc retry sai.

**Fake chỉ biểu diễn chính sách idempotency.** Backend thật cần lưu idempotency receipt bền vững, kiểm tra account/tenant, payload fingerprint, transaction, concurrency và retention TTL. Một `MutableMap` trong test không chứng minh exactly-once trên hệ thống phân tán.

### 18.4. JVM test xác minh không tạo side effect trùng

~~~kotlin
package com.example.notebook.diagnostics

import java.io.IOException
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class FakeIdempotencyTest {
    @Test
    fun retrySameOperationDoesNotApplyTwice() = runTest {
        val server = FakeIdempotentSyncServer()
        val command = FakeUploadCommand(
            accountId = "acct-A",
            noteId = "note-42",
            operationId = "op-42-v8",
            expectedServerVersion = 7,
            clientVersion = 8,
            fakePayloadFingerprint = "fingerprint-of-fake-body-v8"
        )

        try {
            server.put(command)
            error("Lượt đầu phải timeout.")
        } catch (expected: IOException) {
            // Server fake có thể đã commit trước khi lỗi.
        }

        assertEquals(1, server.sideEffectCount)
        val ack = server.put(command)
        assertEquals("op-42-v8", ack.operationId)
        assertEquals(8L, ack.serverVersion)
        assertEquals(1, server.sideEffectCount)
    }
}
~~~

**Lưu ý:** Ví dụ import `assertThrows` để tham khảo khi muốn viết kiểu assertion khác nhưng không dùng trực tiếp trong code; IDE có thể bỏ import thừa. Điều quan trọng là test **không nhầm timeout với server chưa commit** và giữ nguyên operationId qua retry.

### 18.5. Test Room Flow phát trạng thái sau commit

Một test riêng có thể:

1. Seed S1 vào Room.
2. Bắt đầu collect `noteFlows().observeNote("acct-A","note-42")` bằng test scope.
3. Claim operation rồi gọi `applySuccessfulAck`.
4. Đợi/quan sát emission có `syncState=SYNCED, serverVersion=8`.
5. Hủy collector và đóng DB trong teardown.

**Đừng dùng Thread.sleep cố định** để “đợi Room Flow”; dùng coroutine test utilities, Turbine hoặc condition assertion có timeout rõ. Cần nhớ Room có thể gộp các cập nhật nhanh; test nên kiểm tra **trạng thái cuối đúng** và những transition được contract cam kết, không assert mỗi intermediate emission nếu không được bảo đảm.

### 18.6. Compose UI test xử lý SYNCED/PENDING

Chỉ render một `NoteSyncUiState.Ready` giả cho từng trường hợp:

~~~kotlin
val pending = NoteSyncUiState.Ready(
    noteId = "note-42",
    localVersion = 8,
    serverVersion = 7,
    syncState = "PENDING"
)

val synced = NoteSyncUiState.Ready(
    noteId = "note-42",
    localVersion = 8,
    serverVersion = 8,
    syncState = "SYNCED"
)
~~~

Nếu UI hiển thị sai ngay khi được cấp **synced**, bug ở phần render/mapping. Nếu UI render đúng bằng fake nhưng app thật không đổi sau Room commit, xem luồng Observe/DI/lifecycle/account. Cách chia tầng này hiệu quả hơn việc cố gắng **debug cả server + Room + Compose + WorkManager trong một E2E test duy nhất**.

## 19. Ma trận kiểm thử và chứng cứ cần thu thập

Mỗi ca trong ma trận **độc lập** và bắt đầu từ fixture được ghi ở cột đầu vào. Các kết quả là **kỳ vọng theo contract minh họa** của bài, không phải ảnh chụp từ một thiết bị thật. Khi thực hành, điền **quan sát thực tế** vào biên bản rồi mới đánh PASS/FAIL.

### 19.1. Đường thành công S0–S3

| Ca | Điều kiện | Network Inspector | Database Inspector | Kết luận cần đạt |
| --- | --- | --- | --- | --- |
| 01 | S0 note v7/7 SYNCED | Không có PUT v8 | Q1 SYNCED, Q2 không row | Không có edit pending. |
| 02 | Bấm Lưu offline → S1 | Không có PUT v8 | Q1 v8/7 PENDING, Q2 PENDING | Local save + outbox commit thành công. |
| 03 | S1, Work ENQUEUED offline | Không có PUT v8 | Q2 vẫn PENDING | Không phải lỗi network nếu constraint chờ mạng. |
| 04 | Worker claim khi online | Có thể chưa có request | Q2 SENDING, attempts=1 | SENDING chưa phải ACK. |
| 05 | PUT đúng op, server trả 200 ACK v8 | PUT + response operationId đúng | Q2 có thể vẫn SENDING trước commit | HTTP success không thay Room ngay. |
| 06 | ACK validation + Room commit | Request đã kết thúc | Q1 v8/8 SYNCED, Q2 ACKED | Đã đạt S3. |
| 07 | S3, Compose còn PENDING | Network đã thành công | Q1/Q2 đúng S3 | Kiểm tra UI/Flow/lifecycle. |
| 08 | Gọi lại cùng ACK sau S3 | Không yêu cầu request mới trong test ACK | Q1/Q2 không đổi | Duplicate ACK được xử lý idempotent. |

### 19.2. Transport, auth và conflict

| Ca | Điều kiện | Network Inspector | Database Inspector | Hướng xử lý |
| --- | --- | --- | --- | --- |
| 09 | Thiết bị offline | Không PUT | PENDING | Chờ constraints, không xóa local. |
| 10 | Work RUNNING nhưng HTTP client chưa gọi | Không PUT | SENDING có thể xuất hiện | Log auth/serialization/claim, tránh kết luận backend lỗi. |
| 11 | HTTP 401 | PUT → 401 | AUTH_REQUIRED; notes PENDING | Auth lại đúng acct-A. |
| 12 | HTTP 403 | PUT → 403 | Không ACKED | Kiểm tra authorization/role/tenant server. |
| 13 | HTTP 409 | PUT → 409 conflict | CONFLICT/NEEDS_ATTENTION | Merge/resolve/rebase có chính sách. |
| 14 | HTTP 412 do If-Match | PUT → 412 | Không ACKED | Kiểm tra ETag/version contract. |
| 15 | HTTP 429 | PUT → 429 | WAITING_RETRY | Tôn trọng Retry-After/backoff. |
| 16 | HTTP 503 | PUT → 503 | WAITING_RETRY | Retry theo policy và giới hạn. |
| 17 | Timeout trước response | Request có thể abort | Không ACKED; WAITING_RETRY | Không suy server chưa commit. |
| 18 | Server commit, response đầu mất, retry | Hai attempts cùng operationId | ACKED sau lần có receipt | Không nhân đôi side effect. |
| 19 | HTTP 200 với result=QUEUED | 200 nhưng chưa APPLIED | Không đánh SYNCED | Theo dõi receipt hoàn tất theo API. |
| 20 | HTTP 200 ACK nhầm op-OTHER | 200 body không khớp | op-42-v8 chưa ACK | Reject response mismatch, điều tra routing. |
| 21 | HTTP 200 với JSON parse lỗi | 200 nhưng schema sai | Không ACKED | Contract/serialization test. |
| 22 | Batch HTTP 200, chỉ op-A APPLIED | Một batch có nhiều result | Chỉ op-A ACKED | ACK theo từng operation, không all. |

### 19.3. Race, WorkManager và dữ liệu nhiều tài khoản

| Ca | Điều kiện | Bằng chứng bổ sung | Kỳ vọng |
| --- | --- | --- | --- |
| 23 | Người dùng sửa local v9 khi op v8 SENDING | Room Q1 v9, Q2 op v8 | ACK v8 không đánh note v9 SYNCED. |
| 24 | Hai Worker cùng claim op-42-v8 | DAO affected rows | Chỉ một claim từ PENDING thành SENDING. |
| 25 | Process chết sau local commit trước enqueue | Room outbox, WorkInfo trống | Reconciliation tìm PENDING, enqueue lại. |
| 26 | Process chết khi SENDING | DB SENDING lâu, Worker không active | Lease/reconcile cho retry an toàn. |
| 27 | Process chết sau server commit trước local ACK | Request/backend receipt, Room chưa ACK | Retry cùng operationId nhận receipt, commit. |
| 28 | WorkInfo.SUCCEEDED nhưng còn PENDING | Q3 count pending > 0 | Không nói toàn bộ sync xong; kiểm tra queue drain. |
| 29 | WorkInfo.BLOCKED bởi prerequisite | WorkInfo chain | Không coi là version conflict. |
| 30 | Enqueue KEEP khi work đang kết thúc | Timeline Room commit/work complete | Không bỏ sót operation mới; có reconcile. |
| 31 | Logout A, login B khi HTTP A đang chạy | account scope, credential scope | Không dùng token B cho A, không render A ở UI B. |
| 32 | ACK của A tới khi B đang mở | DB Q1/Q2 theo account A và B | Chỉ update dữ liệu A nếu policy cho phép. |
| 33 | NoteId trùng giữa A/B | Query WHERE accountId + noteId | Update/ACK không đổi note B. |
| 34 | Retry tạo operationId khác | Request log/receipt server | Test phải fail: vi phạm idempotency contract. |

### 19.4. Công cụ, môi trường và quyền riêng tư

| Ca | Điều kiện | Điều phải làm |
| --- | --- | --- |
| 35 | Network Inspector không thấy HTTP dù backend có request | Xác minh process, thư viện supported, time window và backend trace. |
| 36 | Database Inspector đang xem WorkManager DB | Chọn đúng offline_notebook.db và bảng notes/sync_outbox. |
| 37 | Query mở trước commit, không refresh | Run SELECT lại và ghi thời điểm mới. |
| 38 | Transaction tạm dừng ở breakpoint | Không coi dữ liệu chưa commit là trạng thái cuối. |
| 39 | SQLite dùng WAL, file .db copy thiếu WAL | Dùng snapshot/backup phù hợp, không xóa -wal/-shm. |
| 40 | App chạy nhiều process/build variants | Xác minh applicationId, process và DB file thực. |
| 41 | Screenshot network lộ Authorization | Redact/crop giá trị token trước báo cáo, không chia sẻ nguyên bản. |
| 42 | Database chứa ghi chú người dùng thật | Chỉ SELECT tối thiểu, không export payload nhạy cảm vào tài liệu/CI. |
| 43 | Đã UPDATE trực tiếp từ Inspector | Ghi lại can thiệp, tái seed lượt mới; không dùng dữ liệu đó làm chứng cứ production. |
| 44 | Debugger làm bug race biến mất | Tái hiện bằng test fake scheduler và log redacted khi chạy không attach debugger. |

### 19.5. Bản đồ kiểm thử theo tầng

| Tầng | Công cụ nên dùng | Bằng chứng |
| --- | --- | --- |
| Room transaction/DAO | Android instrumented Room in-memory. | 0/1 affected rows, trạng thái Q1/Q2, rollback/ACK. |
| Retry/idempotency | Kotlin/JUnit fake server, coroutine test. | Cùng operationId/payload, một side effect. |
| ViewModel/StateFlow | Fake DAO/reader và test dispatcher. | Chip map PENDING/SYNCED đúng, không stale account. |
| Compose | Compose UI test. | Nhãn, action và lifecycle-aware render. |
| WorkManager | work-testing/TestDriver và WorkerFactory test. | Constraint, execution state, retry policy. |
| HTTP client/App Inspection | Build debug trên thiết bị/emulator, supported library. | Request/path/status/headers/body đã redacted. |
| Server auth/idempotency | Integration/security tests trên staging có tenant riêng. | Backend xác thực account, commit/version/receipt thật. |
| Android lifecycle/power | Device/system test. | Process death, force-stop, reboot, quota/Doze. |

**Mỗi tầng chỉ xác nhận được phạm vi riêng.** Một UI test với fake trả SYNCED không chứng minh backend đã commit; một Network Inspector request 200 không chứng minh Room đã cập nhật; một Room in-memory test không chứng minh WorkManager sẽ chạy đúng thời điểm trên Android thật.

## 20. Lỗi chẩn đoán thường gặp và cách khắc phục

### Lỗi 1 — Thấy HTTP 200 là gọi toàn bộ workflow thành công

**Sai vì:** API có thể trả result khác APPLIED, batch partial ACK, body không khớp operation hoặc Room chưa commit. **Sửa:** xác minh operationId/result/serverVersion rồi query Q1/Q2 sau transaction.

### Lỗi 2 — Không có HTTP trong Network Inspector nên kết luận app không gửi mạng

**Sai vì:** Công cụ chỉ capture được một số thư viện/process/API và có giới hạn thời gian. **Sửa:** kiểm tra WorkInfo, process, library, Logcat correlation và backend trace.

### Lỗi 3 — Đọc WorkInfo.SUCCEEDED thành “mọi ghi chú đã đồng bộ”

**Sai vì:** WorkRequest có thể chỉ hoàn tất một lượt quét hoặc bỏ qua conflict. **Sửa:** Room outbox/count và server receipt mới xác định trạng thái nghiệp vụ.

### Lỗi 4 — Query sai database

**Sai vì:** WorkManager DB, Room nghiệp vụ, in-memory test DB và debug variant có thể khác nhau. **Sửa:** xác minh app/process/DB filename/schema/account.

### Lỗi 5 — Không rerun query sau Worker commit

**Sai vì:** Result set có thể là snapshot cũ. **Sửa:** refresh/run SELECT ở đúng mốc trước/sau.

### Lỗi 6 — Chụp màn hình Network Inspector rồi chia sẻ token

**Sai vì:** Header/body có thể chứa dữ liệu nhạy cảm. **Sửa:** dùng fixture giả, redact Authorization/Cookie/body và chỉ giữ metadata cần thiết.

### Lỗi 7 — Dùng UPDATE trực tiếp trong Inspector để chuyển PENDING thành ACKED

**Sai vì:** Bỏ qua API ACK, transaction và account/version condition; có thể mất outbox chưa gửi. **Sửa:** chỉ SELECT để chẩn đoán, thử direct-write trên DB fixture riêng với ghi chú rõ.

### Lỗi 8 — Ghép request và outbox chỉ bằng noteId

**Sai vì:** Một note có nhiều thao tác/retry, request có thể là v7/v8/v9. **Sửa:** nối bằng accountId + operationId + version + requestId.

### Lỗi 9 — Tạo operationId mới sau timeout

**Sai vì:** Server có thể đã commit trước khi client mất response. **Sửa:** retry cùng operationId/payload; backend idempotency receipt.

### Lỗi 10 — Dùng account hiện tại để lấy token cho mọi Worker

**Sai vì:** Work A còn chạy khi B login. **Sửa:** credential theo account của operation, thiếu auth A thì dừng/đợi chứ không dùng B token.

### Lỗi 11 — ACK update WHERE chỉ noteId

**Sai vì:** Nếu hai account có noteId trùng, B có thể bị cập nhật theo ACK của A. **Sửa:** điều kiện accountId + noteId + localVersion/serverVersion phù hợp.

### Lỗi 12 — Bỏ qua số hàng bị UPDATE

**Sai vì:** DAO có thể trả 0 row do stale version hoặc account sai; caller vẫn báo SYNCED. **Sửa:** kiểm tra affectedRows và ghi reason code không lộ body.

### Lỗi 13 — Ghi ACKED và SYNCED bằng hai transaction riêng

**Sai vì:** Process death giữa hai commit gây DB mất nhất quán. **Sửa:** transaction local cho các cập nhật liên quan, reconcile khi có edit mới.

### Lỗi 14 — ACK phiên bản cũ ghi đè một edit mới

**Sai vì:** User đã lên localVersion=9 khi ACK của v8 đến. **Sửa:** update có điều kiện localVersion và cách xử lý newer edit/rebase.

### Lỗi 15 — Bỏ qua serverVersion trong phản hồi

**Sai vì:** Cùng 200 có thể là ACK của version khác hoặc accepted chưa commit. **Sửa:** parse/validate theo contract và so với metadata outbox.

### Lỗi 16 — Coi HTTP 401 là mất dữ liệu local

**Sai vì:** Vấn đề credential không xóa bản sửa trong Room. **Sửa:** giữ PENDING/AUTH_REQUIRED, hiển thị cần đăng nhập, không retry token lỗi vô hạn.

### Lỗi 17 — Coi HTTP 409 là lỗi mạng tạm thời

**Sai vì:** Conflict version không tự biến mất nếu cứ gửi cùng expectedVersion. **Sửa:** trạng thái NEEDS_ATTENTION, xử lý merge/rebase theo hợp đồng.

### Lỗi 18 — Retry 429/503 liên tục không backoff

**Sai vì:** Có thể vi phạm rate limit, tốn pin và gây thêm lỗi. **Sửa:** WorkManager retry/backoff, tôn trọng Retry-After khi phù hợp.

### Lỗi 19 — Xóa WAL để “refresh” database

**Sai vì:** Có thể phá hủy transaction state. **Sửa:** dùng API backup/query đúng, để SQLite quản lý WAL/checkpoint.

### Lỗi 20 — Không phân biệt SENDING với request đã gửi

**Sai vì:** Worker có thể claim rồi bị dừng trước khi gọi client. **Sửa:** log OP_CLAIMED và HTTP_ATTEMPT_STARTED riêng.

### Lỗi 21 — Gắn requestId mới rồi tưởng operation mới

**Sai vì:** Request ID thay theo attempt, operation ID cố định. **Sửa:** lưu cả hai vào log/network metadata đã redacted.

### Lỗi 22 — Đọc một WorkManager runAttemptCount bằng số HTTP attempts

**Sai vì:** Một Worker có thể gọi HTTP nhiều lần, một HTTP client có thể retry nội bộ. **Sửa:** track requestId/operationId và WorkRequest ID tách biệt.

### Lỗi 23 — Dùng Thread.sleep để tái hiện race

**Sai vì:** Timing biến động theo CI/thiết bị. **Sửa:** fake response có điều khiển, coroutine test dispatcher và transaction assertions.

### Lỗi 24 — Không kiểm tra pending op mới sau Worker SUCCESS

**Sai vì:** KEEP/queue-drain race có thể bỏ sót lượt enqueue. **Sửa:** reconcile count(PENDING), thiết kế wake-up bảo đảm theo use case.

### Lỗi 25 — Chỉ sửa chip Compose trong khi Room đang sai

**Sai vì:** UI sẽ che dữ liệu chưa ACK và mất khả năng retry. **Sửa:** chẩn đoán Q1/Q2 trước, dùng Room Flow làm nguồn sự thật.

### Lỗi 26 — Chỉ sửa Worker trong khi UI còn nhìn cache khác

**Sai vì:** Worker/DB đã S3 nhưng UI vẫn PENDING do cache/lifecycle/DI. **Sửa:** test đường Room Flow → StateFlow → Compose riêng.

### Lỗi 27 — Ghi log toàn bộ request/response body ở production

**Sai vì:** Có thể lộ token, ghi chú riêng tư hoặc PII. **Sửa:** structured debug metadata, redaction, retention phù hợp.

### Lỗi 28 — Xóa sạch database trước khi chụp chứng cứ

**Sai vì:** Mất operation/payload/version cần debug. **Sửa:** SELECT baseline rồi mới seed một lượt test riêng nếu cần.

### Lỗi 29 — Khẳng định process death luôn chạy finally/cleanup

**Sai vì:** Process bị kill đột ngột không bảo đảm callback được chạy. **Sửa:** lease/reconcile trạng thái SENDING và giữ operation bền.

### Lỗi 30 — Dựa duy nhất vào inspector screenshot thay vì test có assertions

**Sai vì:** Screenshot có thể đúng một thời điểm nhưng không kiểm tra race, account scope hay dữ liệu sau process recreation. **Sửa:** Room/Worker/API/Compose tests theo bất biến, Inspector làm bằng chứng tích hợp.

## 21. Bài tập thực hành

**Quy tắc chung:** Mỗi bài là một tình huống **độc lập**, trừ khi bài nói rõ có chuỗi mốc trong cùng một ca. Dữ kiện mặc định là **acct-A/note-42/op-42-v8**, localVersion=8, serverVersion=7, expectedServerVersion=7, body giả **“Đã sửa ngoại tuyến”**. HTTP endpoint và thời gian chỉ là minh họa. **Không cộng dồn** attemptCount, version hay trạng thái giữa các bài.

### Bài 1 — Đối chiếu trước và sau local commit

Bạn được cho:

~~~text
S0: note-42 localVersion=7, serverVersion=7, SYNCED.
T1: người dùng lưu bản sửa localVersion=8 khi offline.
~~~

Hãy mô tả **Q1/Q2 kỳ vọng ở S1**, viết các SELECT theo accountId/noteId/operationId và giải thích vì sao Network Inspector chưa có PUT không phải bug.

### Bài 2 — Q1 PENDING nhưng Q2 không có operation

Database Inspector trả:

~~~text
Q1: note-42 v8/7 PENDING
Q2: 0 row cho op-42-v8
~~~

Đây là lỗi ở đoạn nào của pipeline? Hãy nêu **ít nhất ba giả thuyết** và một test Room transaction có thể giúp phát hiện. Có nên tạo request HTTP thủ công để “bù” không?

### Bài 3 — Không có PUT, WorkInfo ENQUEUED

Thiết bị offline, `Constraints(NetworkType.CONNECTED)`, WorkInfo ENQUEUED và Q2 PENDING. UI hiện “Đã lưu, chờ đồng bộ”.

Hãy đánh giá trạng thái này. Cần thao tác gì để kiểm tra tính năng chạy sau khi mạng trở lại? Vì sao chỉ quan sát Network Inspector 3 giây không đủ kết luận WorkManager lỗi?

### Bài 4 — WorkInfo RUNNING, outbox SENDING, Network Inspector trống

Worker đã claim op-42-v8, nhưng bạn không nhìn thấy PUT. Hãy đưa ra **bốn nguyên nhân** thuộc các tầng khác nhau và chỉ ra cần thêm bằng chứng nào trước khi khẳng định app không gọi HTTP.

### Bài 5 — HTTP 200 nhưng Room chưa ACK

Network Inspector hiển thị:

~~~text
PUT /v1/accounts/acct-A/notes/note-42
request.operationId=op-42-v8
HTTP 200
response.operationId=op-42-v8
response.serverVersion=8
response.result=APPLIED
~~~

Sau khi đã **rerun query**, Q1 vẫn v8/7 PENDING; Q2 vẫn SENDING.

Hãy khoanh vùng nguyên nhân và chọn **ba điểm log/transaction** cần kiểm tra. UI có nên báo “Đã đồng bộ” chỉ vì HTTP 200 không?

### Bài 6 — HTTP 200 body ACK của thao tác khác

Request gửi `op-42-v8`, nhưng response JSON ghi `operationId=op-42-v7`. Mã HTTP vẫn là 200.

Client có được mark ACKED cho v8 không? Viết điều kiện validation bắt buộc và giải thích tại sao chỉ so noteId là không đủ.

### Bài 7 — HTTP 401 sau logout

Người dùng A đã đăng nhập, lưu note-42 offline. Sau đó A logout, B login. Work của A thử gửi op-42-v8 và server trả 401.

Trạng thái Room của A/B, hành động của Worker và UI nên thế nào? Có được dùng token B để retry op của A không?

### Bài 8 — HTTP 409 khi serverVersion lên 9

Local muốn gửi op-42-v8 với expectedServerVersion=7, nhưng backend đang có version 9 và trả 409.

Hãy ghi trạng thái Q1/Q2 và chính sách UI; vì sao retry vô hạn cùng expectedVersion=7 không giải quyết vấn đề?

### Bài 9 — HTTP 429 có Retry-After

Server trả 429 với Retry-After: 60. App lập tức gửi lại 50 lần.

Nêu lỗi và chính sách retry/backoff; Q2 cần giữ trường nào để chẩn đoán? Có được hứa với người dùng rằng Worker sẽ chạy chính xác sau 60.000 ms không?

### Bài 10 — Timeout sau server commit

Lượt 1:

~~~text
requestId=req-42-attempt-1
operationId=op-42-v8
server đã commit version 8
client timeout trước response
~~~

Lượt 2 nên dùng requestId và operationId nào? Q1/Q2 trước và sau khi nhận lại ACK cần như thế nào? Fake server nên assert **sideEffectCount** bằng bao nhiêu?

### Bài 11 — Hai HTTP attempts trong một WorkRequest

Network Inspector có hai PUT; WorkInfo chỉ hiện một Work RUNNING và runAttemptCount=0.

Điều này có tự chứng minh WorkManager bị lỗi không? Hãy phân biệt **WorkRequest ID, requestId, operationId và HTTP retries bên trong client**.

### Bài 12 — ACK v8 đến sau khi local đã sửa v9

Ở T0 note-42 có localVersion=8. T1 người dùng tiếp tục sửa thành localVersion=9 và tạo operation mới. T2 response ACK của op-42-v8 đến.

Có được chuyển note hiện tại thành SYNCED không? Điều kiện UPDATE nào ngăn lỗi này? Phải xử lý version/operation mới ra sao?

### Bài 13 — DAO cập nhật 0 hàng

DAO gọi:

~~~sql
UPDATE notes
SET syncState='SYNCED', serverVersion=8
WHERE accountId='acct-A'
  AND noteId='note-42'
  AND localVersion=8
  AND serverVersion=7
  AND syncState='PENDING';
~~~

Kết quả **0 rows**, nhưng request có ACK đúng. Hãy liệt kê các lý do hợp lý cần kiểm tra bằng Q1/Q2. Có nên bỏ điều kiện localVersion để UPDATE đạt 1 row không?

### Bài 14 — WorkInfo.SUCCEEDED nhưng outbox còn 2 PENDING

~~~text
Q3:
ACKED = 3
PENDING = 2
WorkInfo.SUCCEEDED
~~~

Bạn có thể nói “Cả 5 thay đổi đã đồng bộ” không? Hãy đề xuất nhãn UI và hai hướng điều tra Worker.

### Bài 15 — Database Inspector nhìn nhầm database

Network Inspector thấy PUT của app debug, nhưng Database Inspector đang mở `androidx.work.workdb` (hoặc một WorkManager DB tương đương), không thấy bảng notes.

Bạn có thể kết luận Room chưa tạo bảng không? Quy trình xác minh đúng process/database/schema là gì?

### Bài 16 — WAL và copy file .db

Ứng dụng dùng WAL, một người copy riêng file `offline_notebook.db` khi app đang chạy mà không xử lý snapshot nhất quán, rồi không thấy ACK mới. Người đó đề nghị xóa file `-wal`.

Hãy phân tích sai lầm và cách thu thập dữ liệu an toàn hơn.

### Bài 17 — Dữ liệu account A lọt sang B

Tài khoản A và B đều có noteId=note-42. Worker gửi ACK cho A. Một câu UPDATE lọc chỉ noteId làm B cũng thành SYNCED.

Viết điều kiện UPDATE an toàn hơn và nêu test với hai account/noteId trùng cần assert những gì trước/sau.

### Bài 18 — Room đã S3, Compose vẫn hiện PENDING

Q1 v8/8 SYNCED và Q2 ACKED, nhưng UI còn “Chờ đồng bộ”.

Hãy đưa ra kế hoạch test theo **Room Flow, ViewModel StateFlow, Compose lifecycle và account scope**. Vì sao không nên phát thêm HTTP request?

### Bài 19 — Chứng cứ debug lộ secret

Một kỹ sư đính kèm screenshot Network Inspector chứa `Authorization: Bearer` thật và request body của ghi chú người dùng, rồi tải lên issue tracker.

Đề xuất cách ghi biên bản thay thế vẫn đủ để xác minh `op-42-v8` và HTTP ACK mà không để lộ secret/PII. Có nên yêu cầu quyền truy cập production DB chỉ để minh họa một ca trong bài học không?

### Bài 20 — Thiết kế kế hoạch chẩn đoán hoàn chỉnh

Ứng dụng gặp báo lỗi: **“Đã bật mạng nhưng ghi chú vẫn Chờ đồng bộ”**. Hãy xây bảng tối thiểu **12 ca kiểm thử độc lập** bao gồm:

1. Offline/constraint chưa thoả.
2. Enqueue thiếu sau Room commit.
3. Network Inspector không hỗ trợ capture.
4. HTTP 200 ACK đúng và Room S3.
5. HTTP 200 nhưng response mismatched.
6. HTTP 401, 409, 429 và timeout sau commit.
7. ACK v8 đến sau edit v9.
8. WorkInfo.SUCCEEDED nhưng còn PENDING.
9. Wrong account hoặc wrong DB.
10. UI stale sau Room commit.
11. Process death giữa các mốc.
12. Redaction/không làm bẩn chứng cứ.

Mỗi ca phải ghi **setup Room/WorkManager**, điều kỳ vọng trong Network Inspector, Q1/Q2/Q3, kết luận hợp lệ và **phạm vi kiểm thử** (fake/Room/device/staging). **Không coi “app không crash” là tiêu chí duy nhất**.

## 22. Gợi ý tự đối chiếu và đáp án kiểm tra

- **Bài 1:** Ở S1, Q1 trả note-42 localVersion=8, serverVersion=7, syncState=PENDING. Q2 trả op-42-v8, expectedServerVersion=7, clientVersion=8, state=PENDING, attemptCount=0. SELECT phải lọc accountId/noteId hoặc accountId/operationId. Offline và NetworkType.CONNECTED khiến Worker có thể đang ENQUEUED, vì vậy không có PUT là hợp lý.

- **Bài 2:** Có thể repository chỉ cập nhật note mà không ghi outbox, Room transaction không bao quanh hai cập nhật, query nhầm account/operationId hoặc outbox đã bị cleanup sai. Test seed/lưu trong một Room.withTransaction rồi assert **cả note v8 và outbox v8** tồn tại; nếu insert outbox lỗi phải rollback edit theo contract. Không tự phát HTTP trực tiếp vì bỏ qua outbox bền và idempotency.

- **Bài 3:** Đây có thể là trạng thái đúng. Đợi cơ hội scheduler được phép chạy khi mạng trở lại và quan sát WorkInfo/Network Inspector; trong test deterministic, dùng WorkManagerTestInitHelper/TestDriver hay fake scheduler để kiểm soát constraints. Một khoảng chờ 3 giây không phải SLA của WorkManager dưới Doze/quota.

- **Bài 4:** (1) Worker claim nhưng bị hủy trước network; (2) thiếu credential/serialization fail; (3) HTTP client đang ở DNS/TLS/connection wait; (4) Network Inspector không capture thư viện/process đó; (5) request gửi từ service/process khác. Kiểm tra log OP_CLAIMED, HTTP_ATTEMPT_STARTED, exception, hỗ trợ capture và backend trace trước khi kết luận.

- **Bài 5:** Network đã có ACK đúng nhưng DB chưa commit. Kiểm tra **ACK_VALIDATED**, **ACK_ROOM_COMMITTED/affectedRows**, Room transaction exception/process death và account/version trong WHERE. UI **không** nên báo “Đã đồng bộ” trước S3; request 200 chỉ chứng minh response ở tầng HTTP.

- **Bài 6:** Không được mark ACKED. Validate response.operationId == outbox.operationId, response.noteId == outbox.noteId, account scope đúng và result/serverVersion hợp lệ. NoteId một mình không đủ vì một note có nhiều phiên bản/operation.

- **Bài 7:** Outbox A nên giữ AUTH_REQUIRED hoặc PENDING chờ credential A; note A vẫn lưu local, B không bị thay đổi. Worker phải ngừng/tạm treo hoặc xin auth lại theo policy, **không dùng token B**. UI B không hiển thị dữ liệu A. Backend xác minh tài khoản A vẫn là yêu cầu bắt buộc.

- **Bài 8:** Q1 nên giữ localVersion=8/serverVersion=7 với syncState=NEEDS_ATTENTION (hoặc giữ PENDING kèm conflict riêng theo schema), Q2 state=CONFLICT, lastHttpStatus=409. UI yêu cầu xử lý xung đột. Retry expectedServerVersion=7 không giải quyết được khi serverVersion=9, trừ khi có thao tác merge/resolve tạo ý định mới.

- **Bài 9:** Gửi lại tức thì 50 lần vi phạm rate limiting và tốn pin. Giữ operationId, state WAITING_RETRY, lastHttpStatus=429, lastErrorCode/nextAttemptAtMillis và backoff; tôn trọng Retry-After khi hợp lệ. WorkManager không bảo đảm chạy đúng mili-giây deadline do constraints/quota/OS.

- **Bài 10:** Lượt 2 có **requestId mới**, ví dụ req-42-attempt-2, nhưng **operationId vẫn op-42-v8 và snapshot payload không đổi**. Trước ACK: note PENDING, outbox WAITING_RETRY. Sau ACK + Room transaction: note v8/8 SYNCED, outbox ACKED. Fake idempotent server chỉ tăng **sideEffectCount=1** qua hai lượt.

- **Bài 11:** Không tự chứng minh lỗi. WorkRequest là một job/lịch, runAttemptCount theo lần WorkManager thử chạy, còn HTTP client có thể gửi nhiều requests/redirect/retry trong một lần RUNNING. Ghi WorkRequest ID, requestId cho từng PUT và operationId cố định để đối chiếu.

- **Bài 12:** Không đánh dấu note hiện tại SYNCED chỉ vì ACK của v8. UPDATE cần `WHERE localVersion=8 AND serverVersion=7 AND accountId='acct-A' AND noteId='note-42'` (kèm state phù hợp). ACK operation v8 có thể được ghi riêng trong transaction, còn edit v9 tiếp tục PENDING; xử lý rebase/version theo backend contract, không tự gắn payload v9 vào op-42-v8.

- **Bài 13:** AffectedRows=0 có thể do localVersion đã lên 9, serverVersion đã đổi, state không PENDING, accountId/noteId sai, database khác hoặc row đã bị xóa. Query tất cả giá trị trong WHERE và operation metadata. **Không bỏ điều kiện localVersion/accountId** vì sẽ che stale ACK/cross-account bug.

- **Bài 14:** Không: còn 2 PENDING nên chỉ 3/5 operation đã ACK theo dữ kiện. UI nên hiển thị **“3 thay đổi đã đồng bộ, 2 đang chờ”** nếu chính sách cho phép và count là phạm vi đúng. Kiểm tra Worker batch limit/skip policy, queue-drain và missed wake-up do KEEP/reconcile.

- **Bài 15:** WorkManager DB không có bảng notes là bình thường. Xác minh **app process + applicationId + Room DB filename offline_notebook.db + schema + accountId**. Không kết luận Room chưa tạo bảng từ database của thư viện khác.

- **Bài 16:** WAL có thể giữ commit chưa checkpoint về main file. Copy chỉ .db trong khi app đang ghi có thể tạo snapshot thiếu/không nhất quán. Không xóa WAL/SHM. Dùng Database Inspector query đúng connection hoặc công cụ backup/snapshot SQLite phù hợp và đóng/quiesce app khi quy trình yêu cầu.

- **Bài 17:** UPDATE phải lọc **accountId + noteId + localVersion/serverVersion + state** theo ACK. Seed A/B trùng noteId, chụp snapshot B trước, thực hiện ACK A, assert A đổi đúng và B hoàn toàn không đổi, kể cả outbox/version. Server vẫn phải kiểm tra quyền account.

- **Bài 18:** Test DAO Room Flow từ PENDING → SYNCED sau local transaction; test ViewModel map đúng StateFlow, test Compose render chip khi được cấp SYNCED; kiểm tra accountId, ViewModelStore/lifecycle, cache, observer và stale edit v9. Đã đạt S3 thì gửi HTTP mới không giải quyết lỗi UI, có thể gây duplicate request.

- **Bài 19:** Không đưa screenshot nguyên bản lên issue tracker. Tạo fixture giả, dùng method/path đã che ID thật, operationId test, requestId đã redacted, HTTP status, ack result/serverVersion và Q1/Q2 không chứa body; xóa token/cookie/PII. Không cần truy cập production DB để minh họa case đã có dữ liệu giả và quy trình tái hiện.

- **Bài 20:** Chọn ít nhất 12 ca độc lập từ ma trận mục 19. Mỗi ca phải chứng minh được **đường nào của Room → WorkManager → network → ACK transaction → UI đã đạt hoặc chưa đạt**, và nêu điều quan sát trực tiếp so với giả định. Những ca server auth/idempotency cần staging integration tests; những ca Room transaction dùng Android instrumented; những ca scheduling dùng work-testing; những ca capture cần app debug trên thiết bị với HTTP stack được hỗ trợ.

### 22.1. Mẫu tự chấm cho một ca

| Mục | Đạt khi |
| --- | --- |
| Fixture | Có accountId/noteId/operationId và trạng thái ban đầu xác định. |
| Network evidence | Có/không có request được ghi đúng phạm vi; hiểu giới hạn capture. |
| DB evidence | Có Q1/Q2 trước và sau, đúng file DB và account. |
| Work evidence | Có WorkInfo đúng unique name và lịch thực thi liên quan. |
| Correlation | Nối cùng operationId, phân biệt requestId/WorkRequest ID. |
| Root cause | Chỉ ra đoạn pipeline có bằng chứng sai, không nêu phỏng đoán như kết luận. |
| Correction | Sửa ở tầng nguyên nhân, giữ dữ liệu offline và authorization. |
| Regression | Có test tái lập và assertions chứng minh không còn lỗi. |
| Privacy | Chỉ dùng dữ liệu giả hoặc giá trị đã redacted khi chia sẻ. |

**Một câu trả lời “Network Inspector có 200 nên mọi thứ đúng” chưa đạt**, vì thiếu đối chiếu Q1/Q2/ACK và quyền của tài khoản. **Một câu trả lời “Database Inspector còn PENDING nên phải retry ngay” cũng chưa đạt**, vì có thể đang có AUTH_REQUIRED, CONFLICT, process chưa có mạng hoặc response ACK chưa commit.

## 23. Checklist đối chiếu Network Inspector và Database Inspector

### Chuẩn bị môi trường

- [ ] Có build debug, app process và thiết bị/emulator được phép gỡ lỗi.
- [ ] Xác nhận đúng **applicationId, process và DB file** của dữ liệu đang kiểm tra.
- [ ] Ghi Android API/phiên bản Android Studio/HTTP library khi khả năng Inspector phụ thuộc môi trường.
- [ ] Dữ liệu dùng để chia sẻ là fixture giả, không chứa token hoặc nội dung người dùng thật.
- [ ] Ghi **accountId, noteId, operationId, work name và run ID** của ca.
- [ ] Mỗi lượt thử chỉ bắt đầu từ một baseline xác định; không cộng dồn trạng thái từ ca trước.
- [ ] Có thời điểm T0 và cách ghi lại các mốc T1–Tn.
- [ ] Không tự động clear app data trước khi lưu bằng chứng từ trạng thái lỗi ban đầu.

### Database Inspector

- [ ] Mở đúng **offline_notebook.db**, không nhầm WorkManager DB hoặc DB khác.
- [ ] Chạy Q1 theo accountId + noteId; ghi localVersion/serverVersion/syncState.
- [ ] Chạy Q2 theo accountId + operationId; ghi state/attemptCount/lastHttpStatus/error.
- [ ] Chạy Q3 khi cần đếm PENDING/ACKED/CONFLICT của đúng tài khoản/ghi chú.
- [ ] Đã **rerun query/refresh** sau mỗi mốc commit quan trọng.
- [ ] Không hiểu nhầm dữ liệu chưa commit từ connection khác là trạng thái hoàn tất.
- [ ] Không thực thi UPDATE/DELETE trực tiếp vào DB thật để tạo kết luận giả.
- [ ] Nếu có WAL, không xóa -wal/-shm hoặc copy thiếu file rồi suy luận database hỏng.
- [ ] Nếu app nhiều process/DB instance, xác minh đang quan sát đúng storage/context.
- [ ] Đã hạn chế query body/payload nhạy cảm khi không phục vụ câu hỏi chẩn đoán.

### Network Inspector

- [ ] Chọn đúng process và khoảng thời gian có thể xuất hiện request.
- [ ] Đã xác minh HTTP stack/library được công cụ hỗ trợ nếu muốn dựa vào việc “không có request”.
- [ ] Ghi method/path/status; redact authorization/cookie/query values nhạy cảm.
- [ ] Nối request với **operationId** thay vì chỉ noteId.
- [ ] Phân biệt **requestId per attempt** với operationId bất biến.
- [ ] Đọc **response body/result/ACK ID/version** theo backend contract, không chỉ mã HTTP.
- [ ] Với batch API, xử lý **từng operation result** thay vì coi 200 là ACK toàn batch.
- [ ] Với timeout, không tự suy server không commit; kiểm tra retry/idempotency.
- [ ] Với 401/403, xem auth/account; với 409/412, xem version; với 429/5xx, xem backoff.
- [ ] Nếu Inspector trống, đã đối chiếu WorkInfo, app log và backend trace trước khi khẳng định không có network.

### WorkManager và concurrency

- [ ] Unique work name/WorkInfo thuộc đúng accountId và WorkRequest ID.
- [ ] Đã phân biệt ENQUEUED, BLOCKED, RUNNING, SUCCEEDED, FAILED, CANCELLED.
- [ ] Không coi WorkInfo.SUCCEEDED đồng nghĩa tất cả outbox entries đã ACKED.
- [ ] Đã kiểm tra constraints, quota và lý do Worker không được chạy ngay.
- [ ] Không gửi operation khi claim từ PENDING/WAITING_RETRY thất bại.
- [ ] Retry giữ nguyên operationId và payload snapshot, không tạo yêu cầu nghiệp vụ mới.
- [ ] Có chiến lược recovery cho SENDING sau process death (lease/reconcile).
- [ ] Có chiến lược bổ sung cho operation PENDING sinh ra gần lúc unique work kết thúc.
- [ ] Worker không sử dụng credential của account đang foreground nếu operation thuộc account khác.
- [ ] Không ép cancel/retry liên tục để “kích hoạt” một network request khi chưa xác định nguyên nhân.

### Commit ACK và UI

- [ ] App chỉ ACK sau response đã validate operationId, noteId, result và serverVersion.
- [ ] Các UPDATE đều lọc accountId và điều kiện version/state phù hợp.
- [ ] Số hàng bị cập nhật được kiểm tra; 0 row không bị xem là success.
- [ ] Outbox ACK và trạng thái note được cập nhật trong Room transaction có chính sách cho edit cạnh tranh.
- [ ] ACK cũ v8 không chuyển edit mới v9 sang SYNCED.
- [ ] Các operation AUTH_REQUIRED/CONFLICT không bị xóa bởi retry hoặc WorkInfo.SUCCESS.
- [ ] Với Q1/Q2 ở S3, ViewModel/Compose nhận SYNCED từ Room Flow chứ không từ HTTP callback chưa commit.
- [ ] Khi chuyển tài khoản A→B, UI B không render dữ liệu A và ACK A không sửa row B.
- [ ] Có test riêng cho lỗi sau HTTP success nhưng trước local commit.
- [ ] Khi UI chưa cập nhật, đã kiểm tra flow collector/lifecycle/cache/DI trước khi gửi HTTP lần nữa.

### Kiểm thử, bảo mật và báo cáo

- [ ] Có Room in-memory tests cho S1→S3, ACK sai ID, sai account và affectedRows=0.
- [ ] Có fake API test timeout **sau** server commit, retry cùng operationId và một side effect.
- [ ] Có tests cho 401/409/429, batch partial ACK và process-death reconciliation.
- [ ] Có WorkManager work-testing cho constraints/WorkInfo khi cần, không dựa hoàn toàn vào timing thật.
- [ ] Có Compose/ViewModel test cho PENDING/SYNCED và account switching khi UI là triệu chứng.
- [ ] Có ít nhất một lần đối chiếu Inspector trên app debug với network stack được hỗ trợ.
- [ ] Với authorization và idempotency thật, có staging integration/security test riêng.
- [ ] Không log toàn bộ Authorization, cookie, note body hoặc dữ liệu tài khoản production.
- [ ] Biên bản phân biệt **Expected, Observed, Evidence, Hypothesis, Correction và Regression Test**.
- [ ] Sau khi giải quyết, **thử lại case gốc và một case đối chứng** để xác nhận không tạo lỗi mới.

## 24. Tài liệu tham khảo

Khi thực hành, đối chiếu **phiên bản Android Studio, Android SDK, AndroidX Room/WorkManager và HTTP client** của ứng dụng; màn hình menu và chi tiết capture có thể thay đổi theo phiên bản công cụ.

- **Android Developers — Network Inspector / Inspect network traffic:** https://developer.android.com/studio/debug/network-profiler
- **Android Developers — Database Inspector:** https://developer.android.com/studio/inspect/database
- **Android Developers — Room persistence library:** https://developer.android.com/training/data-storage/room
- **Android Developers — Testing Room databases:** https://developer.android.com/training/data-storage/room/testing-db
- **Android Developers — WorkManager overview:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers — Manage and observe work:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work
- **Android Developers — Testing WorkManager:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing
- **Android Developers — Kotlin Flow và lifecycle-aware collection:** https://developer.android.com/topic/libraries/architecture/coroutines
- **Android Developers — Jetpack Compose state:** https://developer.android.com/develop/ui/compose/state
- **Android Developers — Test Kotlin coroutines:** https://developer.android.com/kotlin/coroutines/test
- **Android Developers — App inspection/debug tools:** https://developer.android.com/studio/debug
- **SQLite — Write-Ahead Logging:** https://www.sqlite.org/wal.html
- **OkHttp — Interceptors:** https://square.github.io/okhttp/features/interceptors/

**Giới hạn ví dụ:** Các mẫu Kotlin/SQL/HTTP là những đoạn minh họa kiến trúc phục vụ **chẩn đoán**, không phải một dự án Android hoàn chỉnh. Để biên dịch/chạy cần tạo RoomDatabase cụ thể cho production, thêm các DAO, DI/Hilt/WorkerFactory, Retrofit/OkHttp hoặc HTTP client tương ứng, coroutine dependencies, constraints, migration và chính sách authorization/retention. Endpoint `api.example.invalid`, accountId và payload trong bài chỉ dành cho test. Các nghiệp vụ phức tạp như DELETE tombstone, merge conflict, multi-process lease và exactly-once server transaction cần hợp đồng riêng.

**Không nhầm bước soạn bài với bước xác minh trên thiết bị:** Bài học đưa ra quy trình và dữ liệu để người học thực hành bằng Android Studio, không tuyên bố Network Inspector hoặc Database Inspector đã được mở trên một ứng dụng đang chạy; cũng không tuyên bố những snippet đã được build Gradle, gửi HTTP hoặc benchmark. Việc QA chuyên môn và integration tests thực tế cần thực hiện ở vòng kiểm tra sau.

## 25. Ghi nhớ

**Network Inspector** cho thấy request/response đã được công cụ hỗ trợ ghi nhận; **Database Inspector** cho thấy trạng thái SQLite local tại thời điểm/query và database bạn đang xem. Khi đồng bộ sai, hãy nối hai nguồn bằng **accountId + noteId + operationId + phiên bản + thời điểm** rồi đối chiếu thêm **WorkInfo, log correlation và trạng thái Compose**. Không dùng một HTTP 200, một WorkInfo.SUCCEEDED hay một screenshot database để tuyên bố mọi thay đổi đã đồng bộ.

Với case **acct-A/note-42/op-42-v8**, thứ tự đúng là: **Room lưu sửa v8 và outbox PENDING → WorkManager được phép chạy → PUT đúng operation → server trả ACK hợp lệ → Room transaction chuyển outbox ACKED/note SYNCED → ViewModel/Compose hiển thị “Đã đồng bộ”**. Nếu một mốc không xảy ra, tìm **mũi tên bị đứt** trước khi sửa. Nếu response timeout, giữ operationId để retry an toàn; nếu 401, cần xác thực đúng tài khoản; nếu 409, cần xử lý xung đột; nếu ACK v8 đến sau edit v9, không đánh dấu bản v9 đã đồng bộ.

**Chẩn đoán tốt là tái lập được và không phá chứng cứ.** Dùng fixture giả, SELECT read-only, redaction, affected-row checks và tests tách tầng. Kết hợp Room transaction tests, fake server idempotency, WorkManager testing và UI tests sẽ giúp ứng dụng Android offline-first bằng Kotlin/Jetpack Compose giữ dữ liệu đúng, giải thích được lỗi và có nền tảng đáng tin cậy trước khi đo hiệu năng hoặc phát hành trên Google Play.
