# Xác minh kết quả đồng bộ cuối cùng thay vì kiểm tra thời điểm chạy cố định

## 1. Tình huống: bài test thất bại vì Worker chưa chạy đúng lúc người viết test mong đợi

Bạn xây dựng một ứng dụng học tập Android bằng **Kotlin và Jetpack Compose**. Người học chỉnh sửa ghi chú khi không có mạng. Ứng dụng lưu ghi chú vào **Room**, đánh dấu `pendingSync=true` và enqueue **WorkManager** để gửi dữ liệu lên server khi có kết nối phù hợp. Màn hình dùng **ViewModel và Flow/StateFlow** để hiển thị trạng thái “Đã lưu trên thiết bị, chờ đồng bộ” hoặc “Đã đồng bộ”.

Nhóm phát triển viết một bài kiểm thử như sau:

~~~kotlin
// CỐ TÌNH SAI: test phụ thuộc thời gian chờ cứng.
@Test
fun syncShouldRunAfterFiveSeconds() = runTest {
    repository.saveNote("N-42", "Bản B")
    delay(5_000)

    assertEquals(
        "Bản B",
        fakeServer.getBody("N-42")
    )
}
~~~

Test chạy thành công trên máy của lập trình viên nhưng thất bại trên CI hoặc emulator chậm. Có lần mạng chưa sẵn sàng; lần khác WorkManager chưa nhận điều kiện từ hệ thống; đôi khi Worker đã chạy nhưng HTTP response còn chờ; cũng có trường hợp Worker đã chạy **thành công cho phiên bản cũ** trong lúc người học vừa sửa ghi chú lần nữa.

Sai lầm không nằm ở con số **5 giây** cụ thể, mà ở việc xem **mốc thời gian trôi qua** như bằng chứng công việc đã hoàn thành.

Bài học **“Xác minh kết quả đồng bộ cuối cùng thay vì kiểm tra thời điểm chạy cố định”** thuộc chương **WorkManager**, trong mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Mô-đun này hướng tới xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

**Mục tiêu học tập**

Sau bài này, bạn có thể:

1. Giải thích vì sao **WorkManager là bộ lập lịch tác vụ bền vững, không phải đồng hồ hẹn giờ thực thi chính xác**.
2. Phân biệt **enqueue**, **RUNNING**, **SUCCEEDED**, **ACK từ server** và **Room không còn bản sửa đang pending**.
3. Thiết kế một **test oracle** dựa trên kết quả nghiệp vụ cuối cùng thay vì `sleep(5_000)` hay `delay(5_000)`.
4. Dùng `work-testing` và `TestDriver` để chủ động kích hoạt **constraints**, **initial delay** hoặc **period delay** trong test, không chờ giờ thật.
5. Quan sát `WorkInfo` và dữ liệu Room bằng `Flow`, với **timeout chỉ là giới hạn an toàn** tránh test treo.
6. Dựng test xác định cho tình huống **Worker gửi revision 7, người dùng lưu revision 8, ACK 7 đến muộn**.
7. Kiểm tra retry, offline, tiến trình bị hủy, unique work, periodic work và khả năng phục hồi sau crash.
8. Phân biệt kiểm thử **logic Worker**, **Room/HTTP integration**, **WorkManager orchestration** và **hành vi trên thiết bị thực**.
9. Trình bày kết quả kiểm thử bằng các bằng chứng về **phiên bản, nội dung, số hàng cập nhật và trạng thái pending**.
10. Biết giới hạn của phép kiểm tra cuối cùng khi vẫn có các chỉnh sửa mới tiếp tục đến.

> **Phạm vi:** Bài sử dụng một ứng dụng sổ tay học tập giả định với tài khoản `account-A` và ghi chú `N-42`. Tên endpoint, revision và thời gian là dữ kiện minh họa. Mọi kết quả được nêu đều giả định backend có hợp đồng ACK rõ ràng, xác thực đúng tài khoản và hỗ trợ idempotency hoặc conflict policy cần thiết.

## 2. WorkManager quyết định lúc nào được chạy, không cam kết chạy lúc mấy giờ

Một `OneTimeWorkRequest` bắt đầu ở trạng thái **ENQUEUED**, có thể chuyển sang **RUNNING** khi đáp ứng constraints và initial delay; kết thúc bằng **SUCCEEDED**, **FAILED** hoặc **CANCELLED**, hoặc trở lại **ENQUEUED** khi Worker yêu cầu retry.

~~~mermaid
stateDiagram-v2
    [*] --> ENQUEUED: enqueue
    ENQUEUED --> RUNNING: đủ điều kiện + scheduler chọn
    RUNNING --> SUCCEEDED: Result.success
    RUNNING --> FAILED: Result.failure
    RUNNING --> ENQUEUED: Result.retry + backoff
    ENQUEUED --> CANCELLED: cancel
    RUNNING --> CANCELLED: cancel/hủy
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Nếu work phụ thuộc một chain khác, nó còn có thể ở trạng thái **BLOCKED**. Sơ đồ trên tập trung vào một work request đơn lẻ.

### 2.1. Những yếu tố ảnh hưởng lịch chạy

| Yếu tố | Ý nghĩa đối với thời điểm chạy |
| --- | --- |
| `NetworkType.CONNECTED` | Hệ thống phải đánh giá ràng buộc mạng phù hợp; **không** có nghĩa server chắc chắn truy cập được |
| `setInitialDelay(...)` | Công việc không đủ điều kiện chạy **trước** initial delay tối thiểu; không hứa chạy chính xác ngay khi hết delay |
| `Result.retry()` | Work trở về chờ, được lên lịch theo backoff và điều kiện thực tế |
| Doze, pin yếu, tối ưu nền | Hệ thống có thể trì hoãn công việc vì chính sách thiết bị |
| App/process bị dừng hoặc khởi tạo lại | WorkManager lưu thông tin công việc để tiếp tục theo cơ chế hỗ trợ; không cam kết lập tức chạy |
| Số lượng công việc và điều phối của hệ thống | Thời điểm thực tế khác nhau giữa thiết bị, emulator, tải hệ thống |
| `PeriodicWorkRequest` | Có khoảng lặp/flex, không phải cron chạy đúng phút cố định |

Với periodic work, repeat interval tối thiểu là **15 phút** theo WorkManager; thời gian thực thi thực tế còn chịu constraints và tối ưu hệ thống. Không lập test đòi Worker chạy **đúng phút thứ 15**.

**Phân biệt quan trọng:** một request đến lúc “đủ điều kiện” không đồng nghĩa đã chạy; một Worker bắt đầu chạy không đồng nghĩa đã hoàn thành đồng bộ; một request HTTP hoàn tất không đồng nghĩa đã ACK **đúng phiên bản đang tồn tại trong Room**.

### 2.2. WorkInfo.State của one-time và periodic khác nhau

| Loại work | Các trạng thái thường gặp | Cách kiểm chứng |
| --- | --- | --- |
| **One-time** | ENQUEUED → RUNNING → SUCCEEDED hoặc FAILED/CANCELLED; retry quay ENQUEUED | Có thể chờ terminal state, rồi kiểm tra kết quả nghiệp vụ |
| **Chained work** | Có thể BLOCKED trước khi dependency hoàn tất | Kiểm tra cả prerequisite và chain outcome |
| **Periodic** | ENQUEUED ↔ RUNNING, có thể CANCELLED | **Không chờ SUCCEEDED** cho mỗi chu kỳ; quan sát hiệu ứng mỗi lần chạy |

**PeriodicWorkRequest không đi tới SUCCEEDED sau một chu kỳ**, vì công việc định kỳ vẫn được lên lịch lại. Test `await { workInfo.state == SUCCEEDED }` cho periodic work có thể chờ vô ích dù một lượt sync đã thực hiện xong.

## 3. Bốn tầng thành công không nên gộp thành một Boolean

Trong đồng bộ offline-first, cần ít nhất bốn tầng quan sát:

| Tầng | Dấu hiệu | Có chứng minh “bản hiện tại đã được đồng bộ” không? |
| --- | --- | --- |
| **Enqueue** | WorkManager nhận WorkRequest | **Không**; công việc có thể chưa chạy |
| **Execution** | WorkInfo chuyển RUNNING, Worker gọi API | **Không**; request có thể lỗi/ACK muộn |
| **Worker outcome** | WorkInfo SUCCEEDED cho one-time | **Chưa chắc**; tùy cách `doWork()` định nghĩa “success” và race xảy ra sau đó |
| **Domain outcome** | Server ACK đúng payload/revision và Room đánh dấu current revision synced | **Có**, đối với một snapshot mục tiêu đã được xác nhận và không còn thay đổi mới hơn tại thời điểm kiểm tra |

### 3.1. Test oracle là gì?

**Test oracle** là quy tắc cho phép test kết luận **đúng/sai** dựa trên bằng chứng. Với bài này, oracle của một lượt đồng bộ **revision 8** có thể là:

- Local Room vẫn chứa `body="Bản B"`, `localRevision=8`.
- Server/fake server đã xác nhận `revision=8` và mutation ID của đúng ghi chú/tài khoản.
- Room có `lastAckedRevision=8` và `pendingSync=false`.
- Không có phép ghi lại `body="Bản A"` do response cũ.
- Nếu đây là bài test **drain toàn queue**, không còn mutation đang pending trong scope cần kiểm tra.

**Kết luận:** test không nên tuyên bố thành công chỉ vì `workInfo.state == SUCCEEDED`. Nếu Worker được viết sai và return `Result.success()` sau khi bỏ qua revision mới, WorkInfo vẫn có thể là SUCCEEDED nhưng nghiệp vụ **chưa đồng bộ xong**.

### 3.2. Ba lớp kiểm thử có mục tiêu khác nhau

| Kiểm thử | Câu hỏi cần trả lời | Công cụ phù hợp |
| --- | --- | --- |
| **Logic thuần/processor** | Khi ACK cũ đến, có giữ pending revision mới không? | Fake API, Room DAO test, coroutine test |
| **WorkManager orchestration** | Khi constraints/delay được kích hoạt, Worker có chạy và trả trạng thái phù hợp không? | `work-testing`, `WorkManagerTestInitHelper`, `TestDriver` |
| **End-to-end trên thiết bị** | Khi mất mạng, process chết, app mở lại, cuối cùng server và Room có hội tụ không? | Instrumentation/UI test, backend giả lập có thể điều khiển, quan sát domain state |

Một suite tốt thường cần **cả ba**. Không sử dụng một bài test `WorkInfo.SUCCEEDED` để tuyên bố đã chứng minh sync đúng trên server trong mọi race.

## 4. Đặt mục tiêu cuối cùng theo phiên bản, không theo đồng hồ

Bắt đầu với dữ liệu rõ ràng:

~~~text
accountId             = account-A
noteId                = N-42
body                  = Bản A
localRevision         = 7
lastAckedRevision     = 6
pendingSync           = true
pendingMutationId     = op-7-abc
~~~

Đây là **một ca duy nhất** với các sự kiện nối tiếp:

| Mốc logic | Sự kiện | Room body | Room revision | Pending |
| --- | --- | --- | ---: | --- |
| **T0** | Có bản sửa A đang chờ | A | 7 | true |
| **T1** | Worker chụp snapshot A/rev7 và bắt đầu HTTP | A | 7 | true |
| **T2** | Người học sửa thành B/rev8/op8 và commit | B | 8 | true |
| **T3** | Server ACK đúng snapshot rev7/op7 | B | 8 | **true** |
| **T4** | Worker khác hoặc vòng drain tiếp theo gửi B/rev8 | B | 8 | true |
| **T5** | Server ACK rev8/op8; Room CAS cập nhật 1 hàng | B | 8 | **false** |

Không có cột “đợi 3 giây” trong phép chứng minh. Thứ quyết định là **các sự kiện và giá trị cuối cùng**.

### 4.1. Một bài test tệ và một bài test đúng hướng

~~~kotlin
// SAI: dùng thời gian trôi qua làm oracle.
repository.saveBody("account-A", "N-42", "Bản B")
delay(3_000)
assertEquals(1, fakeApi.callCount)
~~~

Vấn đề:

- WorkManager có thể chưa đủ constraints/được scheduler chọn.
- Fake API có thể trả error, nhưng callCount vẫn tăng.
- Hai lần retry là điều bình thường; callCount có thể là 2 dù sync thành công và idempotent.
- Một lần gọi API gửi **revision cũ** không chứng minh bản mới được đồng bộ.
- `delay` trong `runTest` có thể sử dụng **virtual time** của coroutine test, không điều khiển JobScheduler/WorkManager production.

Đúng hơn là kiểm tra **điều kiện nghiệp vụ**:

~~~kotlin
// Ý tưởng trong instrumentation test sau khi tự kích hoạt Worker.
val result = withTimeout(10_000) {
    dao.observeNote("account-A", "N-42")
        .filterNotNull()
        .first { note ->
            note.body == "Bản B" &&
                note.localRevision == 8L &&
                note.lastAckedRevision == 8L &&
                !note.pendingSync
        }
}

assertEquals("Bản B", result.body)
assertTrue(fakeApi.hasAccepted("account-A", "N-42", 8L))
~~~

Đoạn trên dùng `kotlinx.coroutines.withTimeout`, `kotlinx.coroutines.flow.filterNotNull` và `first`. `fakeApi.hasAccepted` là một hàm của **fake server do test xây dựng**, không phải API Android.

**Tại sao vẫn có 10.000 ms?** `withTimeout` ở đây là **giới hạn an toàn của test** để phát hiện deadlock hoặc điều kiện không bao giờ đúng; nó **không yêu cầu** Worker bắt đầu/chấm dứt vào giây thứ 10. Mục tiêu là chờ đến khi **điều kiện đúng**, và test fail nếu vượt mức chờ cho phép. Trong test điều khiển hoàn toàn bằng fake/TestDriver, thời gian này chỉ là guard; tránh dựa vào scheduler thật khi có thể.

**Cảnh báo:** Khi test có thể phát ra nhiều bản ghi, dùng `lastAckedRevision==8` để xác nhận **đúng revision mục tiêu**; không chỉ dùng `pendingSync=false` vì bản cũ (ví dụ rev6) cũng có thể từng ở trạng thái synced.

## 5. Kiến trúc để đo được kết quả cuối cùng

~~~mermaid
flowchart TD
    A["Compose: Lưu ghi chú"] --> B["ViewModel.saveBody"]
    B --> C["Repository: Room UPDATE body + revision + pending"]
    C --> D["Room Flow -> UI 'Đã lưu cục bộ, chờ đồng bộ'"]
    C --> E["Scheduler enqueue WorkManager"]
    E --> F["SyncWorker: lấy snapshot từ Room"]
    F --> G["NotesSyncApi gửi immutable payload + operation ID"]
    G --> H["Server ACK chính payload"]
    H --> I["Room conditional UPDATE WHERE revision/op còn khớp"]
    I --> J{"Rows updated?"}
    J -->|"1"| K["Room pending=false, lastAckedRevision=N"]
    J -->|"0"| L["Giữ bản mới hơn pending / kiểm tra lại"]
    K --> M["Room Flow -> UI 'Đã đồng bộ'"]
    L --> F
~~~

**Nguồn sự thật dùng cho UI là Room**, không phải thời gian trả callback của WorkManager. WorkManager điều phối việc chạy; backend xác nhận nội dung; Room quyết định liệu ACK còn áp dụng cho **phiên bản hiện tại** hay không.

### 5.1. Ba bất biến chính

**I1 — Lưu cục bộ nguyên tử:** mỗi sửa đổi nghiệp vụ cập nhật `body/title`, `localRevision`, `pendingSync` và mutation ID trong **cùng statement/transaction Room**.

**I2 — ACK có điều kiện:** chỉ clear pending khi ACK đúng `accountId`, `noteId`, `sentRevision` và `sentMutationId` của payload đã gửi **và** Room vẫn là revision đó.

**I3 — Pending còn thì work phải có đường tiếp tục:** một ACK cũ khiến CAS cập nhật 0 hàng không được làm mất dấu công việc còn lại; phải có **drain/re-enqueue/reconciliation** phù hợp.

### 5.2. Xác định điều kiện “cuối cùng” cẩn thận

“Không còn pending” phải gắn với một phạm vi:

- **Một note**: note N-42 có revision mục tiêu 8 đã ACK.
- **Một account**: toàn bộ pending rows của account A đã xử lý.
- **Một phiên thử nghiệm**: những mutation được tạo trước một checkpoint đã ACK.
- **Toàn ứng dụng đang tiếp tục thay đổi**: không thể yêu cầu một trạng thái queue **mãi mãi rỗng** nếu người dùng vẫn liên tục sửa.

Nếu test cần xác minh **revision 8**, có thể dùng dấu mốc revision/mutation ID 8 và dừng tạo thêm edit trước khi kiểm tra. Nếu trong thực tế người dùng tạo revision 9, test phải phân biệt “rev8 đã được server nhận” với “head rev9 còn chờ”; không tự tuyên bố bản hiện tại đã synced.

## 6. Room schema: lưu bằng chứng đồng bộ cùng ghi chú

Một entity tối giản trong cùng một account:

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val body: String,
    val localRevision: Long,
    val lastAckedRevision: Long,
    val pendingMutationId: String?,
    val pendingSync: Boolean,
    val lastServerRevision: String?,
    val updatedAtMillis: Long
)
~~~

**Giải thích cột:**

| Trường | Vai trò |
| --- | --- |
| `accountId`, `noteId` | Khóa bản ghi để phân vùng đúng tài khoản |
| `body` | Nội dung đã commit vào Room |
| `localRevision` | Phiên bản của bản ghi local hiện hành, tăng khi có sửa đổi mới |
| `lastAckedRevision` | Phiên bản local cuối cùng được server xác nhận theo cơ chế của bài |
| `pendingMutationId` | ID bất biến của mutation hiện hành đang chờ |
| `pendingSync` | True khi bản hiện hành cần gửi/xác nhận |
| `lastServerRevision` | Version/ETag do server cấp sau ACK thành công |
| `updatedAtMillis` | Thời điểm sửa nghiệp vụ, **không phải** concurrency token duy nhất |

`lastAckedRevision` và `localRevision` **không bắt buộc bằng nhau** trong lúc offline. `lastServerRevision` được server cấp, không được tính bằng cách cộng 1 từ `localRevision`.

**Giới hạn của mô hình:** Một hàng note chỉ giữ **snapshot mới nhất**, có thể gộp những lần sửa liên tiếp khi API cho phép thay thế trạng thái ghi chú. Nếu mỗi event có side effect riêng hoặc cần lịch sử đầy đủ, phải có **durable outbox** lưu mỗi mutation trong một transaction với dữ liệu; không xóa các event trung gian tùy tiện.

### 6.1. Room DAO cho ghi và đối chiếu kết quả

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertInitial(note: NoteEntity)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun getNote(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        """
        UPDATE notes
        SET body = :newBody,
            localRevision = localRevision + 1,
            pendingMutationId = :newMutationId,
            pendingSync = 1,
            updatedAtMillis = :now
        WHERE accountId = :accountId AND noteId = :noteId
        """
    )
    suspend fun saveBodyLocally(
        accountId: String,
        noteId: String,
        newBody: String,
        newMutationId: String,
        now: Long
    ): Int

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND pendingSync = 1
          AND pendingMutationId IS NOT NULL
        ORDER BY updatedAtMillis ASC, noteId ASC
        LIMIT :limit
        """
    )
    suspend fun pendingNotes(
        accountId: String,
        limit: Int
    ): List<NoteEntity>

    @Query(
        """
        SELECT COUNT(*) FROM notes
        WHERE accountId = :accountId AND pendingSync = 1
        """
    )
    suspend fun pendingCount(accountId: String): Int

    @Query(
        """
        UPDATE notes
        SET pendingSync = 0,
            pendingMutationId = NULL,
            lastAckedRevision = :sentRevision,
            lastServerRevision = :serverRevision
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND localRevision = :sentRevision
          AND pendingMutationId = :sentMutationId
          AND pendingSync = 1
        """
    )
    suspend fun acknowledgeIfCurrent(
        accountId: String,
        noteId: String,
        sentRevision: Long,
        sentMutationId: String,
        serverRevision: String
    ): Int
}
~~~

**Tính nguyên tử:** Câu `UPDATE ... WHERE localRevision = :sentRevision` chạy ở SQLite là một statement nguyên tử; không có khoảng hở kiểu “SELECT kiểm tra revision rồi UPDATE không điều kiện”. Hàm DAO trả về `Int` để test/worker biết **số hàng bị ảnh hưởng**.

### 6.2. 0 hàng khác 1 hàng ở đây như thế nào?

| Kết quả | Diễn giải |
| --- | --- |
| **1 hàng** | Room hiện có đúng revision + mutation ID đã được ACK; chuyển thành synced |
| **0 hàng** | Không có hàng khớp: có thể local đã có revision mới hơn, đã ACK trước đó, note bị xóa hoặc mutation ID không đúng |

Điểm cần học: **0 hàng có thể là kết quả bảo vệ dữ liệu thành công**, không tự động là lỗi database. Nhưng cũng **không nên luôn gọi 0 là “ACK cũ hơn”**; nếu cần biết chính xác nguyên nhân, đọc lại Room và phân loại.

Không tự sửa bằng:

~~~sql
-- SAI: ép xóa pending khi câu CAS ban đầu trả 0.
UPDATE notes
SET pendingSync = 0
WHERE accountId = :accountId AND noteId = :noteId;
~~~

### 6.3. CAS ở lúc lưu và CAS ở lúc ACK là hai vấn đề khác nhau

`saveBodyLocally` được viết để minh họa **revision ACK**; nó chưa kiểm tra một editor đang lưu từ bản nháp quá cũ. Nếu hai màn cùng sửa body từ snapshot cũ, cần thêm `expectedBodyVersion` hoặc `WHERE localRevision=:expected` vào câu lưu, rồi xử lý conflict khi 0 hàng.

- **CAS lúc lưu:** tránh một draft cũ ghi đè nội dung mới.
- **CAS lúc ACK:** tránh một xác nhận đồng bộ cũ xóa dấu pending của bản sửa mới.

Một ứng dụng có thể cần cả hai. Test cuối cùng của bài này chủ yếu chứng minh **CAS lúc ACK**.

## 7. Snapshot gửi phải bất biến, ACK phải khớp đúng request

Định nghĩa một payload được chụp từ Room **trước request mạng**:

~~~kotlin
data class NoteUpload(
    val accountId: String,
    val noteId: String,
    val body: String,
    val clientRevision: Long,
    val clientMutationId: String
)

fun NoteEntity.toUploadOrNull(): NoteUpload? {
    val mutationId = pendingMutationId ?: return null
    if (!pendingSync) return null

    return NoteUpload(
        accountId = accountId,
        noteId = noteId,
        body = body,
        clientRevision = localRevision,
        clientMutationId = mutationId
    )
}

data class NoteUploadAck(
    val accountId: String,
    val noteId: String,
    val acceptedClientRevision: Long,
    val acceptedMutationId: String,
    val serverRevision: String
)

interface NotesSyncApi {
    suspend fun upload(payload: NoteUpload): NoteUploadAck
}
~~~

**Quan trọng:** sau khi `NoteUpload` được tạo, `clientRevision` và `clientMutationId` của **chính payload đó** phải được dùng để đối chiếu ACK. Không đọc lại Room ở lúc response về rồi đem revision mới nhất gán vào tham số `sentRevision` của ACK cũ.

### 7.1. Processor: đối chiếu ACK, rồi cập nhật có điều kiện

~~~kotlin
enum class SyncStepResult {
    NO_PENDING,
    ACKED_CURRENT,
    ACKED_NOT_CURRENT
}

class UnexpectedAckException :
    IllegalStateException("ACK không khớp payload")

class NoteSyncProcessor(
    private val dao: NoteDao,
    private val api: NotesSyncApi
) {
    suspend fun syncOne(note: NoteEntity): SyncStepResult {
        val sent = note.toUploadOrNull()
            ?: return SyncStepResult.NO_PENDING

        val ack = api.upload(sent)

        if (
            ack.accountId != sent.accountId ||
            ack.noteId != sent.noteId ||
            ack.acceptedClientRevision != sent.clientRevision ||
            ack.acceptedMutationId != sent.clientMutationId
        ) {
            throw UnexpectedAckException()
        }

        val changed = dao.acknowledgeIfCurrent(
            accountId = sent.accountId,
            noteId = sent.noteId,
            sentRevision = sent.clientRevision,
            sentMutationId = sent.clientMutationId,
            serverRevision = ack.serverRevision
        )

        return if (changed == 1) {
            SyncStepResult.ACKED_CURRENT
        } else {
            // ACK đúng request, nhưng không khớp trạng thái head hiện tại.
            SyncStepResult.ACKED_NOT_CURRENT
        }
    }
}
~~~

**Ngữ nghĩa của processor:**

- `NO_PENDING`: bản ghi truyền vào không có mutation cần gửi; **không** có nghĩa toàn account đã synced.
- `ACKED_CURRENT`: server ACK đúng request và Room CAS tác động 1 hàng.
- `ACKED_NOT_CURRENT`: server ACK đúng request đã gửi, nhưng Room CAS tác động 0 hàng. Không xóa pending; đọc lại nếu cần phân loại missing, duplicate ACK hay edit mới.
- `UnexpectedAckException`: response không tương ứng với payload; không chấp nhận chỉ vì HTTP thành công.

API giả định server **echo metadata xác nhận**. Nếu server trả 204 không body hoặc 202 Accepted, phải định nghĩa lại contract đúng thực tế; không bịa rằng server đã áp dụng payload chỉ từ một mã HTTP không có đủ ý nghĩa.

### 7.2. Client-side CAS không bảo vệ thứ tự trên server

Nếu request rev8 đến server **trước** request rev7 và backend không có version/order guard, server có thể ghi rev7 lên trên rev8. Dù client từ chối ACK rev7 cho Room rev8, **server vẫn đang sai**.

Phải thiết kế thêm version/ETag hoặc `If-Match`/conflict handling, serialization phù hợp per note, và idempotency. `clientRevision` chỉ được so sánh trong đúng nguồn/account/device theo hợp đồng; không coi revision 8 trên hai điện thoại là một trật tự toàn cục.

### 7.3. Mất ACK không phải chưa server commit

Nếu API đã xử lý rev7 nhưng response bị timeout, WorkManager sẽ retry. Cùng mutation phải có **cùng operation ID và payload**, để server nhận biết retry và tránh side effect lặp. Không tạo mutation ID mới sau mỗi timeout; nó chỉ đổi khi người dùng **thực sự commit một mutation mới**.

## 8. Worker là bộ điều phối, không phải nguồn sự thật cuối cùng

Ví dụ Worker nhận một **runner được inject** qua WorkerFactory/DI. Chú ý WorkManager không tự tạo được class với constructor bổ sung nếu bạn chưa cấu hình factory tương ứng.

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import java.io.IOException
import kotlinx.coroutines.CancellationException

enum class DrainOutcome {
    DRAINED,
    MORE_PENDING,
    AUTH_REQUIRED,
    CONFLICT
}

interface NotesSyncRunner {
    suspend fun drainBounded(
        accountId: String,
        maxPasses: Int
    ): DrainOutcome
}

class NotesSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val runner: NotesSyncRunner
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()

        return try {
            when (runner.drainBounded(accountId, maxPasses = 3)) {
                DrainOutcome.DRAINED -> Result.success()
                DrainOutcome.MORE_PENDING -> Result.retry()
                DrainOutcome.AUTH_REQUIRED -> Result.failure()
                DrainOutcome.CONFLICT -> Result.failure()
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (network: IOException) {
            Result.retry()
        }
    }
}
~~~

**Diễn giải chính sách:**

- `DRAINED` nghĩa runner đã kiểm tra queue theo contract ở thời điểm kết thúc. `Result.success()` đóng one-time WorkRequest; **không chứng minh queue sẽ mãi rỗng khi user tiếp tục sửa**.
- `MORE_PENDING` trả retry trong ví dụ. Ứng dụng thật có thể lên lịch work kế tiếp theo chính sách khác, nhưng phải tránh retry nóng vô hạn.
- `AUTH_REQUIRED` và `CONFLICT` trong ví dụ dùng `Result.failure()` để dừng lượt hiện tại. Dữ liệu Room **vẫn pending**; thành phần phiên đăng nhập/conflict resolver phải có đường **enqueue lại** sau khi điều kiện được giải quyết. Không coi failure terminal của WorkInfo là “xóa sửa đổi”.
- `IOException` có thể được retry với backoff. Với lỗi 401/403/409/429, cần phân loại theo API contract thay vì coi tất cả là IOException.
- `CancellationException` được truyền đi; không biến hủy thành success.
- Số lần `maxPasses=3` là giới hạn minh họa; không phải giá trị tối ưu hoặc SLA.
- Logic thật của `NotesSyncRunner` phải chụp snapshot bằng DAO, gọi `NoteSyncProcessor`, đọc lại pending khi cần và đảm bảo account isolation.

### 8.1. Ví dụ enqueue theo account và constraints

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun enqueueNotesSync(
    workManager: WorkManager,
    accountId: String
) {
    val request = OneTimeWorkRequestBuilder<NotesSyncWorker>()
        .setInputData(workDataOf("accountId" to accountId))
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

    workManager.enqueueUniqueWork(
        "notes-sync-" + accountId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

`ExistingWorkPolicy.KEEP` ngăn tạo một work mới trùng tên khi đã có unfinished work, nhưng cần thiết kế **drain/reconciliation** để không bỏ một sửa đổi được commit **trong khi work cũ đang chạy**. Không đưa account ID nhạy cảm hoặc access token vào unique work name; dùng định danh nội bộ an toàn theo chính sách. WorkManager input chỉ chứa thông tin đủ để runner tra Room, không chứa body ghi chú hoặc thông tin đăng nhập.

### 8.2. Tránh lost wake-up khi WorkManager còn chạy

Timeline nguy hiểm:

~~~text
T0: Worker W1 đang chạy, gửi rev7.
T1: User commit rev8; enqueueUniqueWork(KEEP) được gọi.
T2: KEEP thấy W1 chưa kết thúc -> không tạo request W2.
T3: W1 ACK rev7 -> CAS trả 0 vì local là rev8.
T4: W1 kết thúc và trả Result.success().
Kết quả: rev8 còn pending nhưng chưa chắc có work kế tiếp!
~~~

Nếu test chỉ assert W1 **SUCCEEDED**, nó sẽ bỏ qua lỗi này.

Các thiết kế phục hồi có thể gồm **runner đọc lại pending**, work tiếp theo theo policy phù hợp, **reconciliation** khi app khởi động/đăng nhập lại, hoặc **durable outbox** được kiểm tra và enqueue theo một nguồn kích hoạt ổn định. Một truy vấn “queue rỗng” vẫn có race với edit ngay sau nó, nên phải đánh giá toàn bộ hợp đồng scheduler và nguồn trigger.

Không khẳng định việc enqueue một lần sau mỗi edit đảm bảo mọi pending row cuối cùng đều được gửi khi có unique work KEEP mà không kiểm thử trường hợp trên.


## 9. Ba kiểu test dễ viết nhưng không kiểm tra đúng vấn đề

### 9.1. Chờ “đủ lâu” bằng sleep

~~~kotlin
// CỐ TÌNH SAI: phụ thuộc wall-clock và tốc độ CI.
Thread.sleep(5_000)
assertEquals("Bản B", fakeServer.readBody("N-42"))
~~~

Test có thể thất bại trên thiết bị chậm hoặc **đỗ giả** nếu backend còn bản B từ lần test trước. Tăng sleep lên 30 giây chỉ làm suite chạy chậm hơn và không loại bỏ race cơ bản.

### 9.2. Kiểm tra WorkInfo SUCCEEDED rồi kết luận toàn queue đã đồng bộ

~~~kotlin
// CỐ TÌNH THIẾU: chỉ đo trạng thái WorkManager.
val info = workManager.getWorkInfoById(workId).get()

assertEquals(WorkInfo.State.SUCCEEDED, info.state)

// Chưa kiểm tra:
// - Worker đã ACK chính revision nào?
// - Room còn pending revision mới không?
// - Backend đã lưu đúng content/account chưa?
~~~

Đặc biệt với unique work hoặc nhiều sửa đổi trong lúc đang gửi, một request W1 **SUCCEEDED** không có nghĩa một request W2 đã xử lý bản sửa mới hơn.

### 9.3. Kiểm tra số lần gọi API cố định

~~~kotlin
// CỐ TÌNH SAI: retry/idempotency làm call count thay đổi.
assertEquals(1, fakeApi.numberOfCalls)
~~~

WorkManager có thể retry sau timeout; server đã xử lý nhưng ACK bị mất; hoặc người dùng tạo thêm revision khác trong lúc work chạy. “Gửi đúng **một lần**” thường là một kỳ vọng sai cho hệ thống có retry. Điều cần chứng minh là **idempotency và trạng thái dữ liệu cuối**, không phải callCount luôn bằng 1.

**Có thể assert callCount khi nào?** Trong **unit test phạm vi hẹp** mà bạn đã cố định chính xác hành vi processor (không có retry, chỉ một call), callCount có thể là một assertion phụ hợp lệ. Nhưng đừng dùng nó làm bằng chứng duy nhất của toàn bộ pipeline WorkManager.

## 10. Test quyết định bằng Fake API, không phụ thuộc scheduler của hệ điều hành

Mục tiêu của lớp test này là kiểm chứng **logic đồng bộ và CAS**. Ta trực tiếp gọi `NoteSyncProcessor` với Room in-memory và một API giả có cổng giữ phản hồi.

### 10.1. Fake API chủ động giữ ACK

~~~kotlin
import kotlinx.coroutines.channels.Channel

class PausedNotesSyncApi : NotesSyncApi {

    val requests = Channel<NoteUpload>(Channel.UNLIMITED)
    val responses = Channel<NoteUploadAck>(Channel.UNLIMITED)

    override suspend fun upload(
        payload: NoteUpload
    ): NoteUploadAck {
        requests.send(payload)
        return responses.receive()
    }
}
~~~

**Điều khiển thứ tự bằng sự kiện:**

1. Khởi chạy processor cho note revision 7.
2. Fake nhận payload, test **không trả ACK ngay**.
3. Test cập nhật Room thành revision 8.
4. Fake phát ACK revision 7.
5. Test kiểm tra Room vẫn pending revision 8.
6. Test kích hoạt processor cho revision 8 và phát ACK tương ứng.
7. Test chờ Room đạt **trạng thái đã đồng bộ revision 8**.

Không có lý do phải `Thread.sleep` để “cho Worker có thời gian chạy”; các kênh `Channel` giúp test biết chính xác request đã đến điểm nào.

### 10.2. Định nghĩa Room database trong test

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = false
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

`exportSchema=false` chỉ phù hợp ví dụ ngắn. Với Room production, nên export schema và kiểm thử migration; các cột revision mới đòi hỏi migration từ phiên bản database cũ.

### 10.3. Instrumentation test tạo race thực với Room SQL

~~~kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.withTimeout
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class FinalSyncOutcomeTest {

    private lateinit var database: NotesDatabase
    private lateinit var dao: NoteDao

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        database = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()

        dao = database.noteDao()
    }

    @After
    fun tearDown() {
        database.close()
    }

    @Test
    fun staleAckKeepsRevision8PendingUntilItIsAcknowledged() =
        runTest {
            dao.insertInitial(
                NoteEntity(
                    accountId = "account-A",
                    noteId = "N-42",
                    body = "Bản A",
                    localRevision = 7L,
                    lastAckedRevision = 6L,
                    pendingMutationId = "op-7-abc",
                    pendingSync = true,
                    lastServerRevision = "srv-6",
                    updatedAtMillis = 1000L
                )
            )

            val api = PausedNotesSyncApi()
            val processor = NoteSyncProcessor(dao, api)
            val note7 = requireNotNull(
                dao.getNote("account-A", "N-42")
            )

            // Gửi snapshot 7; fake giữ ACK lại.
            val first = async {
                processor.syncOne(note7)
            }

            val sent7 = api.requests.receive()
            assertEquals(7L, sent7.clientRevision)
            assertEquals("op-7-abc", sent7.clientMutationId)
            assertEquals("Bản A", sent7.body)

            // Người học lưu phiên bản mới trong khi request đang bay.
            assertEquals(
                1,
                dao.saveBodyLocally(
                    accountId = "account-A",
                    noteId = "N-42",
                    newBody = "Bản B",
                    newMutationId = "op-8-def",
                    now = 2000L
                )
            )

            // Server mới ACK đúng snapshot cũ 7.
            api.responses.send(
                NoteUploadAck(
                    accountId = sent7.accountId,
                    noteId = sent7.noteId,
                    acceptedClientRevision = sent7.clientRevision,
                    acceptedMutationId = sent7.clientMutationId,
                    serverRevision = "srv-7"
                )
            )

            assertEquals(
                SyncStepResult.ACKED_NOT_CURRENT,
                first.await()
            )

            val stillPending = requireNotNull(
                dao.getNote("account-A", "N-42")
            )
            assertEquals("Bản B", stillPending.body)
            assertEquals(8L, stillPending.localRevision)
            assertEquals(6L, stillPending.lastAckedRevision)
            assertEquals("op-8-def", stillPending.pendingMutationId)
            assertTrue(stillPending.pendingSync)

            // Lần xử lý sau gửi Bản B / revision 8.
            val note8 = stillPending
            val second = async {
                processor.syncOne(note8)
            }

            val sent8 = api.requests.receive()
            assertEquals(8L, sent8.clientRevision)
            assertEquals("Bản B", sent8.body)

            api.responses.send(
                NoteUploadAck(
                    accountId = sent8.accountId,
                    noteId = sent8.noteId,
                    acceptedClientRevision = sent8.clientRevision,
                    acceptedMutationId = sent8.clientMutationId,
                    serverRevision = "srv-8"
                )
            )

            assertEquals(
                SyncStepResult.ACKED_CURRENT,
                second.await()
            )

            // Chờ trạng thái nghiệp vụ, không chờ mốc giờ cứng.
            val finalNote = withTimeout(10_000) {
                dao.observeNote("account-A", "N-42")
                    .filterNotNull()
                    .first { note ->
                        note.body == "Bản B" &&
                            note.localRevision == 8L &&
                            note.lastAckedRevision == 8L &&
                            !note.pendingSync
                    }
            }

            assertEquals("Bản B", finalNote.body)
            assertEquals("srv-8", finalNote.lastServerRevision)
            assertEquals(null, finalNote.pendingMutationId)
            assertFalse(finalNote.pendingSync)
            assertEquals(0, dao.pendingCount("account-A"))
        }
}
~~~

**Giải thích ca test:**

- Bước 1 dùng **DAO thật trên Room in-memory**, nên điều kiện `WHERE localRevision=:sentRevision` được SQLite thực thi thật.
- `PausedNotesSyncApi` chỉ giả lập mạng và chủ động trả ACK; nó không phụ thuộc JobScheduler.
- `Channel.receive()` chứng minh request đã gửi, không phải “hy vọng 2 giây là đủ”.
- Khi ACK 7 tới sau edit 8, `SyncStepResult.ACKED_NOT_CURRENT` là kết quả mong đợi, **không** phải test failure.
- Sau ACK 8, test quan sát `Room Flow` tới khi đúng **body/revision/ACK/pending flag**.
- `withTimeout(10_000)` bảo vệ suite khỏi treo vô hạn, **không** quy định WorkManager chạy lúc giây thứ 10.
- Test chỉ chứng minh **logic client + SQL + fake ACK contract**. Nó chưa chứng minh server production có idempotency, lưu dữ liệu đúng quyền hoặc xử lý request đến sai thứ tự.

Một ý quan trọng: **test không đi qua WorkManager**. Điều đó không phải thiếu sót của tầng test này; ta cố ý cô lập business logic. Phần sau kiểm tra WorkManager orchestration bằng đúng công cụ của nó.

### 10.4. Trường hợp chỉ một ACK đúng

Nếu không có chỉnh sửa sau khi Worker chụp snapshot 7, ACK 7 hợp lệ phải:

~~~text
Before:
  body=A
  localRevision=7
  lastAckedRevision=6
  pendingSync=true
  pendingMutationId=op-7-abc

ACK sentRevision=7 + sentMutationId=op-7-abc

After:
  body=A
  localRevision=7
  lastAckedRevision=7
  pendingSync=false
  pendingMutationId=null
~~~

Trong test DAO, có thể assert `acknowledgeIfCurrent(...) == 1`. Một ACK trùng của cùng request sau đó phải cập nhật **0 hàng**, không gửi/ghi lại dữ liệu nếu không cần.

## 11. work-testing: chủ động kích hoạt constraints thay vì đợi lịch thật

Khi cần test **WorkManager thực sự nhận, giữ và chạy WorkRequest**, AndroidX cung cấp artifact **`androidx.work:work-testing`**.

Cấu hình dependency minh họa:

~~~kotlin
// app/build.gradle.kts (trích đoạn).
dependencies {
    implementation("androidx.work:work-runtime-ktx:<work-version>")
    androidTestImplementation("androidx.work:work-testing:<work-version>")
    androidTestImplementation(
        "androidx.test.ext:junit:<androidx-junit-version>"
    )
    androidTestImplementation(
        "androidx.test:core:<androidx-test-version>"
    )
}
~~~

Các chuỗi trong dấu `<...>` là **placeholder**; dự án phải dùng version catalog hoặc version tương thích. Không sao chép placeholder vào build rồi mong Gradle tải được.

### 11.1. WorkManagerTestInitHelper + SynchronousExecutor

Ở một instrumentation test, khởi tạo WorkManager test instance thay cho scheduler production:

~~~kotlin
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.work.Configuration
import androidx.work.WorkManager
import androidx.work.testing.SynchronousExecutor
import androidx.work.testing.WorkManagerTestInitHelper
import org.junit.Before
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class WorkManagerSchedulingTest {

    private lateinit var context: Context
    private lateinit var workManager: WorkManager

    @Before
    fun setUp() {
        context =
            ApplicationProvider.getApplicationContext()

        val config = Configuration.Builder()
            .setExecutor(SynchronousExecutor())
            .build()

        WorkManagerTestInitHelper.initializeTestWorkManager(
            context,
            config
        )

        workManager = WorkManager.getInstance(context)
    }

    // Test methods bên dưới đặt trong class này.
}
~~~

**Lưu ý khi ghép vào dự án:** class và test dưới đây cùng một `WorkManagerSchedulingTest`; snippet này chỉ trình bày phần setup. Cần bảo đảm **test initialization không xung đột với WorkManagerInitializer** của app và dọn dữ liệu test khi các ca cùng process. Với DI, cấu hình `WorkerFactory` test và không để Worker gọi backend production.

### 11.2. Worker đánh dấu chạy để test scheduling

Worker đơn giản không dùng mạng:

~~~kotlin
import android.content.Context
import androidx.work.Worker
import androidx.work.WorkerParameters
import androidx.work.workDataOf

class MarkerWorker(
    context: Context,
    params: WorkerParameters
) : Worker(context, params) {

    override fun doWork(): Result {
        return Result.success(
            workDataOf("marker" to "executed")
        )
    }
}
~~~

Nó không có logic sync, nên rất phù hợp để hỏi **“WorkManager có kích hoạt đúng worker khi điều kiện được đánh dấu đã thỏa?”**. Không dùng MarkerWorker để giả vờ đã xác minh Room/server.

### 11.3. Test initial delay và network constraint bằng TestDriver

~~~kotlin
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkInfo
import androidx.work.testing.WorkManagerTestInitHelper
import java.util.concurrent.TimeUnit
import org.junit.Assert.assertEquals
import org.junit.Test

// Các method này nằm trong WorkManagerSchedulingTest đã setup.
@Test
fun triggerConditionsThenInspectOutcome() {
    val request = OneTimeWorkRequestBuilder<MarkerWorker>()
        .setInitialDelay(10, TimeUnit.MINUTES)
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .build()

    // .result.get() chỉ xác nhận thao tác enqueue hoàn tất.
    workManager.enqueue(request).result.get()

    val driver = checkNotNull(
        WorkManagerTestInitHelper.getTestDriver(context)
    )

    // Chủ động báo test scheduler: delay và constraints đã thỏa.
    driver.setInitialDelayMet(request.id)
    driver.setAllConstraintsMet(request.id)

    val info = checkNotNull(
        workManager.getWorkInfoById(request.id).get()
    )

    assertEquals(WorkInfo.State.SUCCEEDED, info.state)
    assertEquals(
        "executed",
        info.outputData.getString("marker")
    )
}
~~~

**Điểm cốt lõi:**

- Test **không đợi thật 10 phút**; `setInitialDelayMet(request.id)` giúp test kiểm soát điều kiện initial delay.
- `setAllConstraintsMet(request.id)` đánh dấu ràng buộc WorkRequest đã thỏa trong test environment, không cần đổi cài đặt mạng của emulator.
- `SynchronousExecutor` giúp MarkerWorker đồng bộ thực thi cho ca test đơn giản.
- `workManager.enqueue(request).result.get()` là Future của **operation enqueue**, không phải Future xác nhận server sync.
- `WorkInfo.State.SUCCEEDED` chứng minh **MarkerWorker** đã return success. Để test NotesSyncWorker thật, vẫn cần fake API/Room và assert domain outcome.

**Với CoroutineWorker bất đồng bộ**, không nên mặc định `setAllConstraintsMet(...)` đã đồng nghĩa mọi coroutine/Room write hoàn tất tức thì. Sau khi kích hoạt điều kiện, quan sát `WorkInfo` và Room tới điều kiện cần bằng Flow/await; không đọc một trạng thái tức thời rồi kết luận lỗi chỉ vì coroutine chưa hoàn thành.

### 11.4. Nếu cần test worker không cần cả WorkManager

Tài liệu AndroidX cũng có `TestListenableWorkerBuilder` cho việc test implementation của `CoroutineWorker` (và `TestWorkerBuilder` cho các loại worker thích hợp). Cách này giúp trực tiếp chạy `doWork()` với input và fake dependencies, không khởi tạo WorkManager test scheduler mỗi ca.

Phân tầng như sau:

| Nhu cầu | Hướng kiểm thử |
| --- | --- |
| Logic processor + Room CAS | Gọi `NoteSyncProcessor` với fake API |
| Logic `CoroutineWorker.doWork()` và mapping Result | `TestListenableWorkerBuilder` + WorkerFactory/fake runner |
| Delay/constraint/unique work, WorkInfo | `WorkManagerTestInitHelper` + `TestDriver` |
| Chính sách nền thực tế trên thiết bị | Instrumentation/smoke test riêng, không đòi giờ chạy chính xác |

Không nên dùng test scheduler của coroutine để giả vờ mô phỏng toàn bộ JobScheduler thật. `runTest.advanceTimeBy(...)` điều khiển **virtual time của coroutine test**, không tự bảo WorkManager trên thiết bị đã qua 15 phút.

## 12. Quan sát WorkInfo đúng cách: chờ state thay đổi, không polling bằng sleep

Đối với one-time work, bạn có thể quan sát `getWorkInfoByIdFlow(workId)` (với WorkManager version cung cấp API này). Một đoạn minh họa trong test hoặc debug:

~~~kotlin
import androidx.work.WorkInfo
import androidx.work.WorkManager
import java.util.UUID
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeout

suspend fun awaitOneTimeTerminalState(
    manager: WorkManager,
    id: UUID
): WorkInfo = withTimeout(10_000) {
    manager.getWorkInfoByIdFlow(id)
        .filterNotNull()
        .first { info ->
            info.state == WorkInfo.State.SUCCEEDED ||
                info.state == WorkInfo.State.FAILED ||
                info.state == WorkInfo.State.CANCELLED
        }
}
~~~

**Những điều được và không được chứng minh:**

- Hàm chờ **một event WorkInfo terminal**, không ngủ khoảng thời gian cố định.
- `withTimeout` là safety bound của test, không phải chỉ thị lịch WorkManager.
- Nếu work kết thúc FAILED/CANCELLED, test phải **xem nguyên nhân**; không coi mọi terminal state là success.
- WorkInfo terminal **chỉ là kết quả của work request đó**. Muốn xác nhận server và Room đã hội tụ, vẫn phải đọc DB và xác minh ACK revision/payload.
- Đối với `PeriodicWorkRequest`, hàm này **không phù hợp**, vì periodic không chuyển SUCCEEDED sau một chu kỳ.

### 12.1. Quan sát hai loại state cùng nhau, nhưng không trộn nghĩa

Ví dụ một test integration cho one-time sync có thể thực hiện hai bước có điều kiện:

~~~kotlin
// Bước 1: WorkManager đã hoàn tất yêu cầu được kiểm thử.
val workInfo = awaitOneTimeTerminalState(
    manager = workManager,
    id = request.id
)
assertEquals(WorkInfo.State.SUCCEEDED, workInfo.state)

// Bước 2: Kết quả nghiệp vụ của revision mục tiêu đã đạt.
val actual = withTimeout(10_000) {
    dao.observeNote("account-A", "N-42")
        .filterNotNull()
        .first { note ->
            note.localRevision == 8L &&
                note.lastAckedRevision == 8L &&
                note.body == "Bản B" &&
                !note.pendingSync
        }
}
assertEquals("Bản B", actual.body)
assertTrue(fakeServer.wasAccepted("account-A", "N-42", 8L))
~~~

Đây là snippet **trong một test đã cấu hình** `workManager`, `request`, `dao` và `fakeServer`; `wasAccepted` là method tự tạo của fake backend. **Không** chạy đoạn đó trước khi `TestDriver` đã làm điều kiện đủ trong WorkManager test. Test có thể cần logic riêng nếu work bị `Result.retry()` hoặc unique work tạo nhiều request.

Nếu bạn chỉ chờ “DB không pending”, có thể đọc nhầm bản đã synced **trước khi tạo mutation**. Đoạn trên đòi đúng `localRevision=8` và `lastAckedRevision=8`, tránh false positive đó.

### 12.2. WorkInfo outputData có tác dụng gì?

Một Worker có thể trả:

~~~kotlin
Result.success(
    workDataOf("processedCount" to 3)
)
~~~

Output này hữu ích cho **debug/test orchestration**, nhưng `processedCount=3` không bảo đảm cả ba rows đã ACK **đúng revision hiện tại**, trừ khi Worker định nghĩa/kiểm thử chặt chẽ ý nghĩa của count. Không nhét token hoặc nội dung ghi chú vào `outputData` vì dữ liệu có thể được lưu/quan sát trong WorkManager database.

Với đồng bộ dữ liệu, Room/outbox và server ACK là nguồn bằng chứng đáng tin hơn một nhãn `"sync_ok"` tự tạo.

## 13. Periodic Work: kiểm tra hiệu ứng của từng chu kỳ, không chờ SUCCEEDED

Giả sử app có một periodic job rà các mutation pending mỗi 30 phút. Lịch này chỉ là **cơ chế phục hồi**, không phải sự đảm bảo mọi note được gửi đúng phút 30.

~~~kotlin
import androidx.work.PeriodicWorkRequestBuilder
import java.util.concurrent.TimeUnit

val recurringSync =
    PeriodicWorkRequestBuilder<NotesSyncWorker>(
        30, TimeUnit.MINUTES
    ).build()
~~~

**Thực tế về lịch:**

- 30 phút là repeat interval yêu cầu, không hứa mỗi execution bắt đầu đúng vào phút thứ 30, 60, 90...
- WorkManager có repeat interval tối thiểu 15 phút; constraints và chính sách nền có thể làm một lần chạy bị trì hoãn hoặc bỏ qua một chu kỳ.
- Một periodic request vẫn thường quay lại `ENQUEUED` sau một lần thực hiện; **không** assert `WorkInfo.State.SUCCEEDED`.
- Nếu muốn người dùng bấm “Đồng bộ ngay”, nên enqueue **one-time work** có chính sách thích hợp, không chờ periodic chu kỳ tiếp theo.

### 13.1. TestDriver điều khiển chu kỳ định kỳ

Trong WorkManager test mode, có thể gọi:

~~~kotlin
// Pseudocode bên trong WorkManagerSchedulingTest đã setup.
val request = PeriodicWorkRequestBuilder<MarkerWorker>(
    15, TimeUnit.MINUTES
).build()

workManager.enqueue(request).result.get()

val driver = checkNotNull(
    WorkManagerTestInitHelper.getTestDriver(context)
)
driver.setPeriodDelayMet(request.id)

// PeriodicWorkRequest không vào SUCCEEDED mỗi chu kỳ.
// Assert hiệu ứng đã xảy ra (fake/Room/marker), không assert
// số phút chạy thực tế hoặc SUCCEEDED.
~~~

Với MarkerWorker đơn giản, có thể quan sát `WorkInfo` sau lần chạy theo contract test mode. Tuy nhiên, **một trạng thái ENQUEUED ở cuối chu kỳ không chứng minh nội dung server đã được đồng bộ**. Nên kiểm tra một counter/test ledger, Room revision hoặc fake server ACK được ghi nhận.

### 13.2. Với periodic work, định nghĩa điều kiện hoàn thành nghiệp vụ riêng

Ví dụ mục tiêu là “revision 8 cuối cùng đã được ACK trong một trong các chu kỳ”:

~~~text
Không dùng:
  wait until periodic WorkInfo.state == SUCCEEDED

Dùng:
  TestDriver kích hoạt kỳ phù hợp
  -> fake server trả ACK
  -> Room Flow hiện lastAckedRevision==8
  -> Room pendingSync=false
  -> nếu có fake backend: xác minh body=B và mutation op8
~~~

Vì periodic không có terminal success per cycle, **trạng thái dữ liệu** là oracle tự nhiên hơn.

## 14. Test lỗi, retry và ranh giới của “hoàn thành”

Một test tốt không chỉ có đường mạng ổn định; còn phải biết điều gì xảy ra khi WorkManager **không thể đồng bộ ngay**.

| Tình huống | WorkInfo có thể như thế nào? | Điều phải kiểm tra trong Room/server |
| --- | --- | --- |
| Mất mạng trước khi Worker bắt đầu | ENQUEUED vì constraint | Room giữ pending; chưa gọi API |
| Request timeout | ENQUEUED trở lại sau Result.retry | Không clear pending; retry giữ mutation ID |
| Server xử lý, ACK bị mất | Có thể retry | Backend idempotency; Room vẫn pending cho tới ACK hợp lệ |
| Server 500 | Retry nếu policy cho phép | Không báo đã synced |
| Server 401 không thể refresh | Có thể FAILED hoặc chờ phiên mới theo policy | Giữ dữ liệu local; enqueue lại khi sign-in |
| Server 409/412 | Conflict workflow | Không clear pending và không overwrite body local |
| ACK đúng rev7 nhưng Room rev8 | Worker có thể tiếp tục drain hoặc retry | Rev8 còn pending, test phải chờ ACK 8 |
| Work bị CANCELLED | Terminal đối với one-time | Không tự xóa local mutation; phục hồi theo policy |
| Process chết sau Room commit trước enqueue | Chưa có WorkInfo cho edit mới | Reconciliation phát hiện pending |
| Enqueue KEEP bị bỏ trong lúc work cũ chạy | Work cũ có thể SUCCEEDED | Pending revision mới không được bỏ quên |
| Background job bị giới hạn/Doze | ENQUEUED lâu hơn dự kiến | Không có giả định giờ bắt đầu; kiểm thử thiết bị riêng |
| ACK không khớp account/op ID | Work lỗi giao thức | Room không bị sửa sai tài khoản/phiên bản |

### 14.1. Lỗi retry không phải assert exact backoff time

Một bài test kiểu:

~~~kotlin
// CỐ TÌNH SAI: đòi retry đúng mốc 30 giây thực.
Thread.sleep(30_000)
assertEquals(2, fakeApi.callCount)
~~~

vẫn phụ thuộc scheduler và tốc độ thiết bị. Thay bằng:

1. Dùng fake API cho **lần đầu ném IOException**.
2. Assert processor/Worker trả **Result.retry()** và Room vẫn pending.
3. Trong WorkManager test mode, chủ động đánh dấu điều kiện/delay thích hợp bằng TestDriver theo API và version đang dùng.
4. Fake API cho **lần sau ACK** đúng revision.
5. Assert **Room/đích server cuối cùng đúng** và không tạo mutation ID mới.

Nếu cần kiểm tra **backoff policy được cấu hình**, kiểm tra WorkRequest config hoặc thiết kế test ở tầng scheduler riêng, không dùng wall-clock sleep để khẳng định runtime thực thi chính xác.

### 14.2. Cancellation không phải lỗi nghiệp vụ

Một coroutine trong `CoroutineWorker` có thể bị hủy khi work bị stop/cancel hoặc ràng buộc thay đổi. Nếu bắt `Exception` mà quên truyền `CancellationException`, Worker có thể ghi sai trạng thái hoặc báo success giả.

~~~kotlin
try {
    processor.syncOne(snapshot)
} catch (cancel: kotlinx.coroutines.CancellationException) {
    throw cancel
} catch (io: java.io.IOException) {
    // Caller quyết định Result.retry theo policy.
    throw io
}
~~~

Không xóa pending trong `finally` chỉ vì “request đã kết thúc”; finally có thể chạy khi cancellation/timeout và server chưa ACK.

## 15. Khi chạy trên thiết bị thật: quan sát có giới hạn, không giả định SLA

Kiểm thử integration với `work-testing` cho hành vi có thể kiểm soát. Trên thiết bị thật, WorkManager còn chịu **Doze, điều kiện mạng, tối ưu pin và lịch hệ thống**, nên một bài acceptance test phải thận trọng.

Các phương án kiểm thử:

1. **Tầng domain được điều khiển:** Room in-memory/file test + fake HTTP + CoroutineWorker test; test chờ state cụ thể.
2. **Tầng WorkManager test scheduler:** dùng TestDriver điều khiển constraints/delay, xác nhận worker và Room.
3. **Tầng thiết bị với scheduler thật:** tạo dữ liệu kiểm thử riêng, đưa app xuống nền/đóng Activity, bật/tắt mạng theo quy trình, cuối cùng kiểm tra ghi chú khi điều kiện phù hợp; đặt **timeout hợp lý của môi trường kiểm thử** và báo nguyên nhân nếu chưa hoàn thành.
4. **Tầng production telemetry:** theo dõi backlog, tuổi pending, retry rate và thời gian từ local commit đến server ACK theo phân bố, không dùng một mốc làm tiêu chí correctness.

### 15.1. Mốc thời gian chỉ dùng ở đâu?

Thời gian vẫn có vai trò:

- Đặt **timeout của test** để tránh treo.
- Đặt **backoff/constraints** để tránh tiêu hao pin và retry nóng.
- Đo **độ trễ** như KPI (ví dụ percentile của thời gian sync).
- Định nghĩa **SLA/SLO sản phẩm** nếu có yêu cầu chính thức.

Nhưng **“đúng dữ liệu cuối cùng”** là điều kiện logic; **“đạt trong bao lâu”** là chỉ số hiệu năng/độ trễ riêng. Không trộn hai bài kiểm tra rồi kết luận một failure scheduler là lỗi nhất quán dữ liệu khi chưa có chứng cứ.

### 15.2. Không để bản test trước gây false positive

Một test có fake server đã chứa body B trước khi bắt đầu sẽ đỗ khi gọi `fakeServer.readBody() == "B"` dù **Worker hoàn toàn chưa chạy**. Vì vậy:

- Dùng account/note ID riêng cho từng test hoặc reset fixture đáng tin cậy.
- Khởi tạo Room note ở revision 7 và chờ ACK **revision 8 cụ thể**.
- Ghi nhận mutation ID của lượt edit hiện tại.
- Kiểm tra server đã nhận **đúng operation ID** trong ca mới.
- Cách ly WorkManager database và WorkRequest IDs/tags theo test.
- Không dùng một WorkInfo của lượt trước để làm bằng chứng của lượt mới.

**Một assertion có điều kiện mạnh** nên bao gồm identity + version + server ACK + Room pending, không chỉ so sánh chuỗi body giống nhau.

## 16. ViewModel/Compose: đọc trạng thái thực, không tính “đã đồng bộ” từ đồng hồ

UI không nên chuyển badge thành “Đã đồng bộ” vì 3 giây đã trôi qua từ khi nhấn Lưu. Nó phải quan sát **Room source of truth**.

### 16.1. State màn hình

~~~kotlin
sealed interface SyncBadgeState {
    data object Loading : SyncBadgeState
    data object Missing : SyncBadgeState

    data class Ready(
        val body: String,
        val revision: Long,
        val lastAckedRevision: Long,
        val pending: Boolean
    ) : SyncBadgeState
}
~~~

### 16.2. ViewModel

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

class NoteSyncBadgeViewModel(
    accountId: String,
    noteId: String,
    dao: NoteDao
) : ViewModel() {

    val uiState = dao.observeNote(accountId, noteId)
        .map { note ->
            if (note == null) {
                SyncBadgeState.Missing
            } else {
                SyncBadgeState.Ready(
                    body = note.body,
                    revision = note.localRevision,
                    lastAckedRevision = note.lastAckedRevision,
                    pending = note.pendingSync
                )
            }
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = SyncBadgeState.Loading
        )
}
~~~

### 16.3. Compose badge

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun SyncBadge(viewModel: NoteSyncBadgeViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        SyncBadgeState.Loading -> {
            Text("Đang đọc ghi chú...")
        }

        SyncBadgeState.Missing -> {
            Text("Không tìm thấy ghi chú.")
        }

        is SyncBadgeState.Ready -> {
            Text(
                when {
                    current.pending -> {
                        "Đã lưu trên thiết bị, chờ đồng bộ"
                    }
                    current.lastAckedRevision == current.revision -> {
                        "Đã đồng bộ phiên bản " + current.revision
                    }
                    else -> {
                        "Trạng thái xác nhận chưa khớp, cần kiểm tra"
                    }
                }
            )
        }
    }
}
~~~

Trong thiết kế production, chuỗi UI nên đặt ở `strings.xml`, hỗ trợ TalkBack và trạng thái lỗi/không có session. `pendingSync=true` có thể là đang chờ mạng, đang gửi, retry hoặc conflict; **không tự đồng nghĩa “đang truyền dữ liệu”**. Muốn hiển thị tiến trình phải có state riêng, không dựa vào thời gian sau nút Lưu.

Trong snippet, nhãn **“Đã đồng bộ”** còn yêu cầu `lastAckedRevision == revision`; một bản ghi `pendingSync=false` nhưng revision ACK không khớp sẽ không được hiển thị nhầm là synced. Nếu các metadata mâu thuẫn, app cần kiểm tra logic ghi/migration trước khi thông báo thành công.

### 16.4. WorkInfo có thể dùng để hiển thị trạng thái kỹ thuật

Nếu UX cần trạng thái “Đang thử kết nối lại...”, có thể kết hợp luồng `WorkInfo` của unique work hiện hành với Room state. Nhưng nhãn **“Đã đồng bộ”** vẫn phải dựa vào **ACK đúng bản + Room metadata**, không chỉ WorkInfo terminal. Với WorkManager periodic, một chu kỳ có thể đã chạy dù WorkInfo trở lại ENQUEUED.

**Không ghi vào Room trong thân Composable** để đồng bộ với WorkInfo: recomposition có thể gọi lại side effect. Tất cả thao tác ghi đi qua ViewModel/data layer, còn Compose render state.

## 17. Quan sát vận hành và chẩn đoán flakiness

Một log test hữu ích phải tập trung vào **sự kiện và revision**; không cần in nội dung ghi chú thật, credential hoặc payload nhạy cảm.

~~~text
test_case:          SYNC_AFTER_STALE_ACK
work_id:            test-request-47
account_scope:      account-A (fixture)
note_id:            N-42 (fixture)
sent_revision:      7
ack_revision:       7
room_revision:      8
cas_rows_affected:  0
room_pending:       true
next_sent_revision: 8
final_acked_revision: 8
final_pending:      false
verdict:            PASS
~~~

Trong ứng dụng production, account ID/note ID cần được pseudonymize/hash theo chính sách bảo mật. Không log Bearer token, refresh credential hay body ghi chú. Log một giá trị `workId` có ích để tra WorkInfo, nhưng chỉ workId **không chứng minh** bản ghi đã synced.

### 17.1. Khi một bài test timeout, cần phân loại nguyên nhân

| Hiện tượng trước timeout | Khả năng và bước kiểm tra |
| --- | --- |
| Work vẫn ENQUEUED | Constraints chưa thỏa, initial delay chưa kích hoạt, TestDriver chưa gọi, retry/backoff |
| Work BLOCKED | Dependency chain chưa hoàn thành |
| Work RUNNING mãi | Fake API chưa release ACK, deadlock, coroutine/test dispatcher bị chặn |
| Work FAILED | Worker mapping Result sai hoặc lỗi chưa xử lý |
| Work SUCCEEDED, Room vẫn pending | Runner bỏ qua revision mới, ACK stale, scheduler lost wake-up hoặc domain outcome chưa đạt |
| Room pending=false nhưng server chưa nhận revision mục tiêu | ACK contract sai hoặc dao clear pending không có revision check |
| Server có revision mới nhưng Room chưa ACK | Network response mất, CAS mismatch hoặc chưa xử lý completion |
| Work bị CANCELLED | App/test cancellation, policy unique work hoặc constraints thay đổi |
| Test “đỗ” quá sớm | Fixture server/Room cũ đã thỏa điều kiện, chưa gắn expected revision mới |
| Test thất bại thất thường trên CI | Dùng sleep/polling theo wall-clock hoặc dùng scheduler thật thay vì test driver |

**Cách sửa test:** thay câu “đợi bao nhiêu lâu?” bằng ba câu hỏi: *Đã chủ động kích hoạt điều kiện chạy chưa? Worker đã nhận/ACK mutation nào? Điều kiện dữ liệu cuối cùng đã đúng chưa?*

### 17.2. Các chỉ số production nên theo dõi

- Tuổi của mutation pending lâu nhất theo account và theo loại lỗi.
- Tỉ lệ pending được ACK trong các khoảng mục tiêu, báo theo percentile.
- Tỉ lệ retry và nguyên nhân HTTP/IO/auth/conflict.
- Số lần Room CAS trả 0 vì dữ liệu đã thay đổi.
- Số lần reconciliation phát hiện mutation bị bỏ qua khi unique work KEEP.
- Tỉ lệ server từ chối duplicate/stale operation.
- Số lượt work bị hủy do constraints/account switch.
- Thời gian từ **Room commit** tới **ACK của đúng revision**, không chỉ tới `doWork()` bắt đầu.

**Các chỉ số độ trễ giúp tối ưu vận hành; tiêu chí correctness vẫn là nội dung/version cuối đã ACK và pending được xử lý đúng.**


## 18. Bài thực hành tổng hợp: xác minh kết quả, không đếm giây

### Đề bài — Tình huống A: ACK phiên bản cũ tới sau khi người dùng sửa

Một app Android dùng Room, WorkManager và API sync ghi chú. Dữ liệu tại **T0**:

~~~text
accountId             = account-A
noteId                = N-42
body                  = Bản A
localRevision         = 7
lastAckedRevision     = 6
pendingMutationId     = op-7-abc
pendingSync           = true
lastServerRevision    = srv-6
~~~

WorkManager đang quản lý một **OneTimeWorkRequest** tên `notes-sync-account-A` với `ExistingWorkPolicy.KEEP` và yêu cầu `NetworkType.CONNECTED`. Backend có API ACK đúng mutation đã nhận.

**Chuỗi sự kiện của một ca duy nhất, theo thứ tự:**

1. **T1:** Worker **W7** đọc note và giữ snapshot **Bản A, revision 7, op-7-abc**, bắt đầu gửi HTTP.
2. **T2:** Trong khi W7 đang chờ phản hồi, người học sửa body thành **Bản B**. Room commit `localRevision=8`, `pendingMutationId=op-8-def`, `pendingSync=true`.
3. **T3:** Sau commit của revision 8, repository gọi enqueue unique work cùng tên bằng **KEEP**; vì W7 đang hoạt động, request mới có thể bị bỏ qua theo policy.
4. **T4:** Server ACK đúng **revision 7 / op-7-abc**, kèm `serverRevision=srv-7`.
5. **T5:** Một implementation cũ cho W7 **trả `Result.success()` ngay sau ACK** mà không đọc lại pending. WorkInfo của W7 chuyển thành **SUCCEEDED**.
6. **T6:** Một cơ chế reconciliation chạy khi app khởi động lại, phát hiện note vẫn pending và enqueue **W8**. W8 gửi đúng **Bản B / revision 8 / op-8-def**.
7. **T7:** Server ACK đúng revision 8/op-8-def với `serverRevision=srv-8`. W8 gọi Room CAS đúng điều kiện.
8. **T8:** Không có sửa đổi mới giữa T7 và lúc test đọc kết quả; test kiểm tra trạng thái cuối.

**Yêu cầu cho phần A:**

1. Định nghĩa một **test oracle** đủ mạnh để chứng minh **Bản B đã đồng bộ**. Liệt kê tối thiểu bốn điều kiện.
2. Giải thích vì sao `delay(5_000)` rồi assert server callCount là không đủ.
3. Tại T4, nếu `acknowledgeIfCurrent` của W7 dùng `sentRevision=7` và `sentMutationId=op-7-abc`, số hàng Room bị cập nhật là bao nhiêu?
4. W7 `SUCCEEDED` ở T5 có chứng minh toàn bộ queue đã đồng bộ chưa?
5. Trạng thái Room tại T5 phải là gì?
6. Vì sao `ExistingWorkPolicy.KEEP` có thể dẫn đến một “lost wake-up” nếu không có drain/reconciliation?
7. Tại T7, `acknowledgeIfCurrent` của W8 trả bao nhiêu hàng nếu Room chưa có edit mới?
8. Sau T8, test nên kiểm tra những field nào trong Room?
9. Server cần quy tắc nào nếu request rev8 đến **trước** rev7 trong một tình huống mạng khác?
10. Phác thảo test dùng `PausedNotesSyncApi` hoặc `CompletableDeferred`, có chủ động giữ/release ACK và **không dùng Thread.sleep**.

**Hãy điền bảng dưới đây trước khi xem lời giải:**

| Mốc | body | localRevision | lastAckedRevision | pendingSync | pendingMutationId |
| --- | --- | ---: | ---: | --- | --- |
| T0 | A | 7 | 6 | true | op-7-abc |
| T2: save B | ? | ? | ? | ? | ? |
| T4: ACK 7 | ? | ? | ? | ? | ? |
| T5: W7 SUCCEEDED | ? | ? | ? | ? | ? |
| T7/T8: ACK 8 | ? | ? | ? | ? | ? |

### Tình huống B — Test scheduling riêng, không cộng vào A

Một **MarkerWorker** đơn giản chạy với:

~~~text
OneTimeWorkRequest
Initial delay: 10 phút
Constraint: NetworkType.CONNECTED
Output: marker=executed
~~~

**Yêu cầu cho phần B:**

1. Dùng `work-testing` tạo WorkManager test instance.
2. Enqueue request, dùng `TestDriver` đánh dấu **initial delay met** và **constraints met**.
3. Assert `WorkInfo.State.SUCCEEDED` và output marker.
4. Giải thích tại sao không phải chờ thật 10 phút.
5. Nêu vì sao test này **chưa** chứng minh dữ liệu Room/server đã sync.

Đây là bài về **lập lịch**, khác với kết quả nghiệp vụ phần A.

### Tình huống C — Periodic work riêng, không cộng vào A/B

Một ứng dụng enqueue `PeriodicWorkRequest` mỗi 30 phút để rà các notes pending. Khi test gọi `TestDriver.setPeriodDelayMet(request.id)` và một lượt công việc đã chạy:

1. Có nên chờ `WorkInfo.State.SUCCEEDED` không?
2. Bằng chứng nào chứng minh note revision mục tiêu thực sự đã được server ACK?
3. Nếu constraints chưa được đánh dấu thỏa, nên kiểm tra điều gì?
4. Một lần periodic không chạy đúng mốc 30 phút có phải tự thân là lỗi dữ liệu đồng bộ không?

**Không** dùng kết quả A, B và C như một timeline chung; đây là ba bài toán có mục tiêu test khác nhau.

### Tự đối chiếu — đáp án phần A

**1. Oracle đủ mạnh:**

~~~text
accountId == account-A
noteId == N-42
Room.body == "Bản B"
Room.localRevision == 8
Room.lastAckedRevision == 8
Room.pendingSync == false
Room.pendingMutationId == null
Room.lastServerRevision == "srv-8"
Fake server nhận và xác nhận op-8-def/revision 8
~~~

Tùy phạm vi, có thể thêm `dao.pendingCount("account-A") == 0` nếu test kiểm tra toàn bộ queue account. Tuy nhiên, không yêu cầu queue của **mọi** tài khoản đều rỗng.

**2.** Đếm giây không xác định scheduler, constraints, HTTP ACK hoặc nội dung đã ACK. `callCount` có thể khác 1 do retry, hoặc W7 chỉ gửi revision cũ.

**3.** **0 hàng**. Room đã revision 8/op8; ACK revision 7/op7 không được clear pending của bản mới.

**4.** **Không.** WorkInfo SUCCEEDED chỉ nói W7 trả `Result.success()`. W7 có bug logic không quét pending rev8, nên `SUCCEEDED` không phải domain success.

**5.** Tại T5 Room vẫn giữ `body=Bản B`, `localRevision=8`, `lastAckedRevision=6`, `pendingSync=true`, `pendingMutationId=op-8-def`. `lastServerRevision` vẫn là `srv-6` theo mô hình CAS chỉ ghi metadata khi ACK khớp head.

**6.** KEEP có thể không enqueue W8 vì W7 đang unfinished ở T3. Nếu W7 kết thúc ngay sau ACK stale và không quét pending, không còn request tương ứng rev8. Reconciliation hoặc chính sách drain/enqueue an toàn cần phục hồi.

**7.** **1 hàng** nếu ACK rev8/op8 hợp lệ, Room vẫn rev8 và chưa có edit mới.

**8.** Assert đủ `accountId, noteId, body=Bản B, localRevision=8, lastAckedRevision=8, pendingSync=false, pendingMutationId=null` và server version `srv-8` nếu contract có. Đồng thời xác minh fake server **đã nhận/áp dụng đúng payload rev8/op8**, không chỉ HTTP callCount.

**9.** Cần backend idempotency và điều kiện version/ordering phù hợp per note/account/device, hoặc ETag/`If-Match` và giải quyết conflict. CAS ở Room không thể ngăn server ghi ngược từ B về A nếu request rev7 đến muộn.

**10.** Tạo fake có kênh nhận `requests` và `responses`, khởi chạy W7 processor bằng `async`, chờ `requests.receive()`, cập nhật Room lên rev8, trả ACK7 qua `responses.send(...)`, assert pending, sau đó chạy processor rev8, ACK8 và chờ Flow thỏa điều kiện bản cuối. Ví dụ hoàn chỉnh ở mục 10.3.

**Bảng kết quả phần A:**

| Mốc | body | localRevision | lastAckedRevision | pendingSync | pendingMutationId |
| --- | --- | ---: | ---: | --- | --- |
| T0 | A | 7 | 6 | true | op-7-abc |
| T2: save B | **B** | **8** | **6** | **true** | **op-8-def** |
| T4: ACK 7 | B | 8 | 6 | **true** | op-8-def |
| T5: W7 SUCCEEDED | B | 8 | 6 | **true** | op-8-def |
| T7/T8: ACK 8 | B | 8 | **8** | **false** | **null** |

**Không cộng thêm một lần tăng revision khi ACK.** ACK chỉ cập nhật metadata xác nhận. Sửa nội dung B mới làm revision tăng từ 7 lên 8.

### Đáp án phần B

1. Dùng `WorkManagerTestInitHelper.initializeTestWorkManager(context, config)` với executor test và `MarkerWorker`.
2. Enqueue request, rồi `TestDriver.setInitialDelayMet(id)` và `setAllConstraintsMet(id)`.
3. Chờ `WorkInfo.State.SUCCEEDED` nếu worker thực thi bất đồng bộ; kiểm tra `outputData["marker"] == "executed"`.
4. TestDriver **mô phỏng điều kiện đã đủ**, không chạy đồng hồ thật 10 phút.
5. MarkerWorker không có Room/NotesSyncApi, nên test chỉ chứng minh orchestration. Muốn khẳng định sync phải thêm oracle phần A.

### Đáp án phần C

1. **Không.** PeriodicWorkRequest không có terminal `SUCCEEDED` sau mỗi chu kỳ; thường quay ENQUEUED.
2. Kiểm tra server ACK đúng revision/mutation, Room `lastAckedRevision==target` và `pendingSync=false`, đúng account/note/body.
3. Dùng TestDriver đánh dấu constraints nếu test muốn ép chu kỳ chạy, hoặc quan sát nó đang chờ điều kiện theo WorkInfo; không ngủ chờ mốc giờ.
4. **Không tự động.** WorkManager không cam kết chạy đúng phút thứ 30; đó là vấn đề scheduling/timeliness, tách khỏi correctness. Chỉ kết luận lỗi theo contract và bằng chứng cụ thể.


## 19. Ma trận kiểm thử và tiêu chí nghiệm thu

| Test | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **E01** | ACK rev7 khi Room vẫn rev7 | Room CAS 1 hàng, pending=false, lastAcked=7 |
| **E02** | ACK rev7 khi Room đã rev8 | CAS 0 hàng, body B/rev8 còn pending |
| **E03** | W8 gửi và được ACK rev8 | Room rev8, lastAcked=8, pending=false |
| **E04** | ACK đúng revision nhưng sai mutation ID | Không clear pending |
| **E05** | A và B có cùng noteId | ACK account A không sửa bản của B |
| **E06** | Server đã xử lý nhưng response mất | Retry cùng operation ID, không nhân đôi side effects |
| **E07** | Network constraint chưa được thỏa | Work ENQUEUED, test kích hoạt bằng TestDriver |
| **E08** | Initial delay 10 phút | TestDriver kích hoạt Worker không cần sleep |
| **E09** | Periodic 30 phút | Kiểm tra hiệu ứng từng chu kỳ, không chờ SUCCEEDED |
| **E10** | Lần gửi đầu timeout, lần sau ACK | Giữ pending khi lỗi; ACK current sau retry |
| **E11** | W7 RUNNING, enqueue KEEP cho rev8 bị bỏ | Test phát hiện lost wake-up nếu W7 success sớm |
| **E12** | WorkInfo SUCCEEDED nhưng rev8 pending | Domain test FAIL, dù work state success |
| **E13** | Fixture ban đầu đã synced rev6 | Tạo rev8 mới, không đỗ sớm do dữ liệu cũ |
| **E14** | Work bị CANCELLED | Không tự xóa mutation đã commit |
| **E15** | Server trả 409/412 | Pending còn, cần conflict resolution |
| **E16** | Crash sau Room commit trước enqueue | Reconciliation tìm pending và tạo work |
| **E17** | Xóa note khi ACK cũ đang bay | Không dựng lại note; cần tombstone/outbox policy |
| **E18** | Server nhận rev8 trước rev7 | Backend chặn stale write, tránh lùi nội dung |
| **E19** | Compose recomposition liên tục | Không enqueue hoặc ghi DB từ thân composable |
| **E20** | App offline rồi mở lại | Room giữ bản đã commit và pending đúng |

**Tiêu chí nghiệm thu cốt lõi:** phải có test cố ý giữ ACK revision cũ trong lúc local đã có revision mới hơn, kiểm tra **0 hàng cập nhật từ ACK cũ** và chứng minh phiên bản mới sau đó thực sự được ACK. Test scheduler phải sử dụng API điều khiển WorkManager thay vì đồng hồ cứng.

## 20. Lỗi thường gặp và hướng sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `Thread.sleep(5_000)` rồi assert server | Phụ thuộc tốc độ CI/scheduler, dễ flaky | TestDriver + điều kiện nghiệp vụ cuối |
| `delay(...)` trong `runTest` để chờ WorkManager | Virtual coroutine time không điều khiển OS scheduler | Test theo lớp, không trộn hai scheduler |
| Chỉ assert `WorkInfo.SUCCEEDED` | Worker có thể chưa gửi phiên bản mới nhất | Kiểm tra Room + ACK đúng revision |
| Chờ `SUCCEEDED` cho periodic work | Periodic không có terminal success mỗi chu kỳ | Kiểm tra effect sau `setPeriodDelayMet` |
| Chỉ kiểm tra `pendingSync=false` | Có thể đang đọc state cũ đã synced | So account, expected revision/mutation |
| Assert đúng một HTTP request | Retry hợp lệ làm callCount thay đổi | Xác minh payload, idempotency và ACK |
| ACK cũ được dùng để clear current pending | Mất yêu cầu sync bản mới | Room UPDATE có WHERE revision/op ID |
| ACK ghi lại entity snapshot cũ | Có thể ghi đè nội dung mới | ACK chỉ cập nhật metadata có điều kiện |
| KEEP bảo đảm mọi edit sẽ được enqueue | Có thể mất wake-up khi work còn chạy | Drain/reconciliation và test race |
| 202 Accepted được coi là ACK cuối | Server có thể mới xếp hàng | Dùng hợp đồng xác nhận áp dụng cuối |
| Exception khiến code xóa pending | Mất dấu sửa đổi offline | Giữ pending, retry/conflict state |
| Timeout được coi là server chưa xử lý | Retry có thể tạo side effect trùng | Mutation ID và idempotency server |
| UI đổi badge theo timer | Báo synced dù chưa có ACK | Room Flow là nguồn sự thật |
| Test fake server dùng state từ ca trước | False positive | Reset/fixture riêng, expected version |
| CAS 0 hàng luôn kết luận “có revision mới” | Bỏ qua trường hợp missing/duplicate ACK | Đọc lại để phân loại khi cần |

### Checklist ngắn trước khi chấp nhận một test

- Dữ liệu ban đầu, account, noteId và **target revision/mutation ID** đã rõ chưa?
- Fake API có thể **giữ/release ACK** để tạo race xác định chưa?
- WorkManager test có điều khiển constraints và initial/period delay bằng `TestDriver` chưa?
- Kết quả được chờ bằng **Flow + điều kiện** với timeout guard, thay vì sleep chưa?
- Sau ACK, Room có đúng **body, localRevision, lastAckedRevision, pendingSync** không?
- Server/fake có bằng chứng đã chấp nhận **đúng mutation mục tiêu** không?
- Nếu `WorkInfo.SUCCEEDED` mà pending còn, test có **phát hiện thất bại** không?
- Nếu work periodic, test có tránh chờ SUCCEEDED không?
- Nếu logout/account switch hoặc HTTP 409, dữ liệu local có được giữ đúng không?
- Test có tránh tiết lộ token/body ghi chú thực trong log không?

## 21. Tổng kết và nguồn đọc thêm

~~~mermaid
flowchart TD
    A["Test đồng bộ"] --> B{"Cần chứng minh điều gì?"}
    B -->|"Scheduling"| C["WorkManagerTestInitHelper + TestDriver"]
    B -->|"ACK logic"| D["Fake API giữ ACK + Room CAS"]
    B -->|"Kết quả nghiệp vụ"| E["Room Flow: body + revision + pending"]
    B -->|"Server thật"| F["E2E: version, idempotency, authorization"]

    C --> G["WorkInfo states"]
    D --> H["ACK cũ: 0 hàng, pending mới vẫn còn"]
    E --> I["ACK revision mục tiêu: pending=false"]
    F --> I
    G --> J["SUCCEEDED của Worker không tự bằng synced"]
    H --> I
~~~

**Tám điều cần nhớ:**

1. **WorkManager không cam kết chạy đúng giờ cố định.** Constraints, backoff và tối ưu hệ thống ảnh hưởng thời điểm chạy.
2. **Enqueue, RUNNING, SUCCEEDED và server ACK là bốn sự kiện khác nhau.** Một one-time work thành công không bảo đảm không còn mutation mới đang pending.
3. **Test dữ liệu cuối, không đếm giây.** Xác minh account, note, payload, revision, mutation ID và Room pending.
4. **TestDriver điều khiển delay/constraints; fake API điều khiển ACK; Room Flow cung cấp state để chờ.**
5. **Timeout chỉ ngăn test treo.** Nó không phải lời hứa về thời điểm Worker thực thi.
6. **ACK cũ phải giữ pending mới.** Room CAS trả 0 hàng nếu revision/mutation ID đã thay đổi.
7. **Periodic work không vào SUCCEEDED sau mỗi chu kỳ.** Test hiệu ứng nghiệp vụ thay vì terminal success.
8. **Retry/crash/account/server ordering phải có policy riêng.** WorkManager là scheduler; version guards/idempotency bảo vệ dữ liệu.

### Tài liệu chính thức và tham khảo

1. [Android Developers — Work states](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/states) — trạng thái one-time, periodic và retry.
2. [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) — initial delay, constraints, backoff, periodic repeat.
3. [Android Developers — Integration tests with WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing) — `work-testing`, `WorkManagerTestInitHelper`, `SynchronousExecutor` và TestDriver.
4. [Android Developers — Testing Worker implementation](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl) — `TestWorkerBuilder` và `TestListenableWorkerBuilder`.
5. [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work) — WorkInfo, unique work, cancel và quan sát.
6. [Android Developers — Persistent work overview](https://developer.android.com/develop/background-work/background-tasks/persistent) — tổng quan WorkManager.
7. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — local source of truth, pending writes, đồng bộ.
8. [Android Developers — Room data access](https://developer.android.com/training/data-storage/room/accessing-data) — DAO, `UPDATE` và Flow.
9. [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions) — transaction và outbox.
10. [Android Developers — Kotlin Flow](https://developer.android.com/kotlin/flow) — luồng dữ liệu.
11. [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — state hoisting, UI recomposition.
12. [Android Developers — Android testing](https://developer.android.com/training/testing) — unit và instrumentation testing.
13. [Kotlin Coroutines — kotlinx-coroutines-test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/) — `runTest`, virtual time và TestDispatcher.
14. [RFC 9110 — Idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-idempotent-methods) — khái niệm idempotency HTTP và trách nhiệm riêng của API nghiệp vụ.

*Ghi chú tích hợp:* Những đoạn mã là các ví dụ Kotlin/Room/WorkManager/Compose phục vụ mục tiêu học tập. `NotesSyncRunner` và fake backend thể hiện hợp đồng minh họa; chúng chưa ghép thành một ứng dụng Android build-ready. Khi triển khai thực tế, phải thiết lập versions tương thích, WorkerFactory/DI, Room migration, xác thực/tách account, backend ACK/idempotency, bảo mật, và suite kiểm thử thiết bị phù hợp. Bước STEP 4 **chỉ viết Markdown và cập nhật status YAML sau khi đọc lại**, chưa chạy Gradle, instrumentation tests hay Content QA chuyên môn (STEP 6).
