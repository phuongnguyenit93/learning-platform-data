# Không gắn lệnh chờ của A với token tài khoản B

Một ứng dụng ghi chú Android cho phép người dùng soạn nội dung khi mất mạng. Khi tài khoản **A** đang đăng nhập, người dùng lưu ghi chú `n-42`; ứng dụng ghi nội dung và một **lệnh chờ đồng bộ** vào Room. Trước khi mạng trở lại, người dùng **đăng xuất A và đăng nhập B** trên cùng điện thoại. WorkManager sau đó đánh thức Worker để gửi những lệnh chưa hoàn thành.

Nếu Worker đọc command của **A** nhưng gọi hàm `currentAccessToken()`, nó có thể lấy **token của B**. Đây không chỉ là lỗi đồng bộ: payload chứa ghi chú của A có thể bị gửi trong ngữ cảnh xác thực B, tạo nguy cơ **rò rỉ dữ liệu, gán nhầm chủ sở hữu hoặc làm hỏng dữ liệu** nếu server và client thiếu kiểm tra quyền.

**Quy tắc trung tâm:** mỗi lệnh chờ phải mang **danh tính tài khoản bất biến**, và chỉ được gửi bằng credential đã được xác định **thuộc đúng tài khoản đó**. Nếu không có credential hợp lệ cho A, hãy **giữ lệnh của A trên thiết bị và chờ A xác thực lại**, không tự thay token B.

Bài thuộc chương **Phiên và tài khoản** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức màn hình qua **ViewModel và luồng dữ liệu**, lưu trữ bằng **Room**, đồng bộ ngoại tuyến bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm ở đây là ranh giới tài khoản của **hàng đợi đồng bộ**, từ lúc ghi giao dịch cục bộ đến khi nhận ACK server.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt **owner của command**, **tài khoản đang hiển thị trên UI**, **credential gửi request** và **chủ sở hữu tài nguyên trên server**.
2. Giải thích vì sao đọc một token toàn cục từ “phiên hiện tại” trong Worker là nguy hiểm.
3. Thiết kế outbox có `accountId` ổn định, `noteId`, `commandId`, snapshot nội dung, revision và trạng thái retry.
4. Ghi `NoteEntity` cùng `OutboxCommandEntity` vào **một Room transaction** với cùng account scope.
5. Truy vấn, claim, ACK và giải quyết lỗi command luôn có điều kiện **đúng account**.
6. Dùng **credential provider theo account**, không fallback sang token của tài khoản khác.
7. Phân biệt **không có credential A**, **token A hết hạn**, **server trả 401/403**, **mất mạng** và **xung đột 409/412**.
8. Quyết định chính sách khi **logout, đổi tài khoản, đăng nhập lại** trong khi Worker đang chạy.
9. Hiểu tại sao server vẫn phải xác minh quyền sở hữu, ngay cả khi client truyền accountId.
10. Tránh lặp lệnh khi Worker bị hủy sau khi request có thể đã đến server bằng `commandId`/idempotency.
11. Không để màn hình của B hiển thị Flow, draft hoặc trạng thái đồng bộ của A.
12. Xây dựng test chứng minh **không có một request A nào được gửi bằng credential B**.

## 2. Kịch bản lỗi xuyên tài khoản

Ta có hai tài khoản thực sự khác nhau:

```text
A: accountId = acct-A
B: accountId = acct-B
```

Tại thời điểm t0, điện thoại đang đăng nhập A và hoàn toàn ngoại tuyến:

```text
Room notes:
(accountId=acct-A, noteId=n-42, title="Ghi chú riêng của A")

Room outbox:
(commandId=cmd-A-7, accountId=acct-A,
 noteId=n-42, operation=UPSERT, status=PENDING)

Session:
activeAccountId = acct-A
```

Tại t1, người dùng đăng xuất A rồi đăng nhập B:

```text
Session:
activeAccountId = acct-B
accessToken = TOKEN_B
```

Tại t2, WorkManager chạy lại một request đã được tạo khi A còn đăng nhập.

### Cách viết sai

```kotlin
suspend fun sendPendingWrong(
    command: OutboxCommandEntity,
    session: GlobalSession,
    api: NotesApi
) {
    // SAI: token này chỉ là token tài khoản ĐANG đăng nhập.
    val token = session.currentAccessToken()

    api.upsert(
        accountId = command.accountId,
        noteId = command.noteId,
        authorization = "Bearer $token",
        idempotencyKey = command.commandId,
        body = NoteWriteDto(
            localRevision = command.localRevision,
            title = command.titleSnapshot,
            body = command.bodySnapshot
        )
    )
}
```

Nếu `session.currentAccessToken()` trả TOKEN_B, request có dạng:

```http
PUT /accounts/acct-A/notes/n-42
Authorization: Bearer TOKEN_B
Idempotency-Key: cmd-A-7
Content-Type: application/json

{"localRevision":7,"title":"Ghi chú riêng của A","body":"..."}
```

**Server phải từ chối** nếu TOKEN_B không có quyền với tài khoản A. Nhưng phía client vẫn đã gửi nội dung của A trong một ngữ cảnh không phù hợp, có thể làm lộ dữ liệu qua một server/proxy/telemetry cấu hình sai. Hơn nữa, nếu endpoint mặc định ghi theo danh tính trong token mà bỏ qua path account, dữ liệu còn có thể bị tạo dưới B.

### Hành vi đúng

```text
Lệnh cmd-A-7 thuộc acct-A.
         ↓
Credential provider tìm credential CHO acct-A.
         ↓
Có token A hợp lệ? ── Không ──→ NEEDS_AUTH cho acct-A.
         │                          Giữ lệnh, không gửi mạng.
        Có
         ↓
Kiểm tra account-bound credential và quyền.
         ↓
Gửi request A bằng token A.
         ↓
Server xác minh token và quyền trên note A.
         ↓
Chỉ ACK cmd-A-7 khi phản hồi hợp lệ.
```

**Không có đường tắt “nếu không lấy được token A thì dùng token hiện tại”.**

## 3. Bốn danh tính cần tách biệt

| Thành phần | Ví dụ | Có thể đổi theo thời gian? | Vai trò |
| --- | --- | --- | --- |
| **Command owner** | `cmd-A-7.accountId = acct-A` | **Không** trong cùng command | Xác định ý định của account đã tạo lệnh |
| **Active UI account** | `acct-B` | Có | Chọn dữ liệu người dùng được phép nhìn thấy trong giao diện |
| **Credential identity** | Token được cấp cho `acct-A` hoặc `acct-B` | Token đổi/hết hạn; chủ tài khoản không được nhầm | Xác thực request |
| **Resource owner/permission** | Server biết `notes/n-42` thuộc A | Có thể chịu chính sách chia sẻ/thu hồi quyền | Quyết định request có hợp lệ hay không |

Các trường này **có thể không trùng nhau** vào lúc WorkManager thực thi. Worker phải giải quyết chúng bằng **kiểm tra rõ ràng**, không suy từ biến toàn cục.

### Account ID từ đâu?

Ưu tiên ID nội bộ **ổn định do hệ thống danh tính cấp**. Không dùng display name/email mutable làm khóa chính dài hạn, và không chấp nhận accountId do deep link/Intent/URI cung cấp như bằng chứng đã xác thực.

Nếu hệ thống có tenant hoặc tổ chức, identity cần phản ánh đầy đủ namespace. Hai tenant có cùng user ID mà dữ liệu phải cách ly thì một chuỗi accountId trần có thể chưa đủ.

### Token có thể dùng cho nhiều tài khoản không?

Một số hệ thống có token cho người dùng được phép truy cập nhiều workspace. Khi đó “token thuộc A” trong bài có nghĩa chính xác hơn là **credential được phép thực hiện operation trong account/tenant A**, sau khi kiểm tra membership/scope phù hợp. Không tự giả định một token dùng được cho A chỉ vì người dùng từng đăng nhập A; chính sách quyền vẫn phải do server quyết định.

## 4. Các bất biến bắt buộc

1. **Owner không đổi:** một command A không bao giờ bị viết lại thành command B chỉ vì người dùng chuyển phiên.
2. **Payload ổn định:** request retry cùng `commandId` giữ ý định/payload tương ứng; nếu ý định mới thì tạo command mới.
3. **Credential đúng account:** chỉ chọn credential theo `command.accountId`, không theo active UI account.
4. **Không có credential thì không gửi:** giữ outbox, chuyển `NEEDS_AUTH` và thông báo cho A khi họ đăng nhập lại.
5. **Server vẫn kiểm quyền:** tài khoản client gửi trong URL không thay thế xác thực/ủy quyền phía server.
6. **DAO có account scope:** load/update/delete và ACK phải lọc bằng `accountId` khi có liên hệ tài khoản.
7. **Local và outbox nguyên tử:** người dùng lưu note A phải tạo command A trong một Room transaction.
8. **ACK theo revision:** server ACK revision 7 không biến revision 8 thành SYNCED.
9. **Đổi phiên không làm lộ UI:** màn hình B không render ghi chú hoặc conflict record của A.
10. **Worker sống lâu hơn màn hình:** token/cache/ủy quyền phải được kiểm tra lại tại thời điểm thực thi.
11. **Không có kết quả chắc chắn thì giữ lệnh:** timeout, stop, crash trước ACK không cho phép xóa command.
12. **Không tự đồng bộ lại bằng token khác:** refresh token A có thể cấp token A mới; refresh bằng token B không được coi là sửa lỗi cho A.

## 5. Các lớp dữ liệu của ứng dụng ngoại tuyến

```mermaid
flowchart TB
    A["Jetpack Compose: giao diện tài khoản đang chọn"] --> B["ViewModel: intent và UI state"]
    B --> C["Repository: xác minh ngữ cảnh tài khoản"]
    C --> D["Room transaction"]
    D --> E["notes: accountId + noteId"]
    D --> F["outbox: accountId + commandId"]
    F --> G["WorkManager: đánh thức việc nền"]
    G --> H["Worker: claim command"]
    H --> I{"Credential đúng accountId?"}
    I -- "Không" --> J["Room: NEEDS_AUTH, giữ payload"]
    I -- "Có" --> K["API: token + commandId"]
    K --> L["Server: kiểm quyền + idempotency"]
    L --> M["Room: ACK đúng account + revision"]
```

**Ranh giới quan trọng:** WorkManager điều phối thời điểm chạy. **Room mới là nơi giữ ý định chưa đồng bộ**, còn credential provider có nhiệm vụ lấy quyền truy cập hợp lệ. Không lưu token cùng payload chỉ để Worker “dùng lại cho tiện”.

## 6. Phân biệt tài khoản A và B trong Room

Thiết kế một ghi chú có khóa ghép:

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val syncStatus: String
)
```

Hai tài khoản có thể cùng `noteId = "n-42"`:

```text
(acct-A, n-42) → "Ghi chú riêng của A"
(acct-B, n-42) → "Ghi chú công việc của B"
```

Nếu DAO chỉ dùng `noteId`, nó không thể biết row của ai. Vì vậy **khóa ghép phải đi xuyên đường đọc/ghi**, không chỉ xuất hiện trong annotation.

### NoteId không đồng nghĩa quyền truy cập

Việc một deep link chứa `n-42` hoặc một WorkRequest nhận `accountId=acct-A` chỉ cung cấp **thông tin định tuyến**, không chứng minh người gọi có quyền đọc/gửi ghi chú của A. Quyền cục bộ phải được kiểm soát theo phiên, còn server là nơi xác thực/ủy quyền cuối cùng.

## 7. Entity outbox: chủ sở hữu gắn với lệnh, không gắn với phiên hiện tại

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "outbox_commands",
    indices = [
        Index(value = [
            "accountId",
            "status",
            "createdAtEpochMillis"
        ]),
        Index(value = [
            "accountId",
            "noteId",
            "localRevision"
        ])
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey val commandId: String,
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val operation: String,
    val titleSnapshot: String,
    val bodySnapshot: String,
    val status: String,
    val claimToken: String?,
    val leaseUntilEpochMillis: Long,
    val createdAtEpochMillis: Long
)
```

### Giải thích từng thành phần

| Trường | Mục đích |
| --- | --- |
| `commandId` | ID ổn định cho cùng lệnh logic và idempotency key |
| `accountId` | Chủ sở hữu lệnh; **không thay khi switch session** |
| `noteId` | Định danh note bên trong namespace của account |
| `localRevision` | Phiên local đã tạo payload |
| `operation` | `UPSERT`/`DELETE` theo hợp đồng app |
| `titleSnapshot`/`bodySnapshot` | Payload cố định khi tạo command |
| `status` | `PENDING`, `IN_FLIGHT`, `NEEDS_AUTH`, `NEEDS_CONFLICT`, v.v. |
| `claimToken` | Bảo vệ khỏi Worker cũ cố ACK lệnh của Worker mới |
| `leaseUntilEpochMillis` | Cho phép nhận lại lệnh khi Worker bị stop/crash |
| `createdAtEpochMillis` | Quan sát tuổi command, sắp xếp queue |

**Không có trường `accessToken` hoặc `refreshToken` trong Entity này.** Không đặt token trong Room command, WorkManager `Data`, tên unique work, log hoặc HTTP request payload JSON.

### Vì sao snapshot lại chứa nội dung?

Một lệnh revision 7 phải có payload revision 7. Nếu người dùng tiếp tục sửa note lên revision 8 khi Worker đang gửi rev 7, việc đọc `notes` hiện tại để tạo lại payload có thể làm `commandId=cmd-A-7` gửi nội dung không còn đúng với ý định gốc. Snapshot ổn định giúp retry với cùng commandId một cách có nghĩa.

Vì snapshot chứa dữ liệu nhạy cảm, Room cần chính sách bảo vệ dữ liệu/backup tương ứng và không được log nội dung ra telemetry.

## 8. Lưu note A và command A trong cùng Room transaction

Khi người dùng A lưu ghi chú ngoại tuyến, repository phải lấy danh tính A từ **phiên đã xác thực** ở đầu thao tác rồi dùng cùng ID xuyên transaction.

### DAO ghi

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        """
        UPDATE notes
        SET syncStatus = 'SYNCED'
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND localRevision = :ackRevision
        """
    )
    suspend fun markSyncedIfCurrent(
        accountId: String,
        noteId: String,
        ackRevision: Long
    ): Int
}

@Dao
interface OutboxInsertDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(
        command: OutboxCommandEntity
    )
}
```

`OnConflictStrategy.ABORT` tránh thay thế lệnh cũ khi trùng `commandId`; không dùng REPLACE để “sửa” va chạm command ID.

### Database chung

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        OutboxCommandEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxInsertDao(): OutboxInsertDao
    abstract fun outboxSyncDao(): OutboxSyncDao
}
```

Đây là database mẫu độc lập để giải thích. Với app đã phát hành, phải bổ sung bảng/cột bằng **Room migration phù hợp schema thực**, không tăng version rồi bật destructive migration làm mất hàng đợi.

### Transaction tạo lệnh

```kotlin
import androidx.room.withTransaction
import java.util.UUID

suspend fun saveNoteForAccount(
    db: NotesDatabase,
    accountId: String,
    noteId: String,
    revision: Long,
    title: String,
    body: String,
    now: Long
) {
    require(accountId.isNotBlank())
    require(noteId.isNotBlank())
    require(revision > 0L)

    db.withTransaction {
        db.noteDao().upsert(
            NoteEntity(
                accountId = accountId,
                noteId = noteId,
                title = title,
                body = body,
                localRevision = revision,
                syncStatus = "PENDING"
            )
        )

        db.outboxInsertDao().insert(
            OutboxCommandEntity(
                commandId = UUID.randomUUID().toString(),
                accountId = accountId,
                noteId = noteId,
                localRevision = revision,
                operation = "UPSERT",
                titleSnapshot = title,
                bodySnapshot = body,
                status = "PENDING",
                claimToken = null,
                leaseUntilEpochMillis = 0L,
                createdAtEpochMillis = now
            )
        )
    }
}
```

**Điều kiện tiên quyết:** `accountId` truyền vào use case phải được **ràng buộc với phiên hợp lệ**, không lấy tùy tiện từ một TextField/deep link. Ví dụ chỉ thể hiện transaction; production cần thêm chính sách tăng revision không trùng và xử lý các command liên tiếp cùng note.

Nếu Room transaction thất bại ở bước tạo outbox, thao tác ghi note trong cùng transaction cũng rollback. Không được báo “đã lưu và sẽ đồng bộ” khi chỉ có note mà command không được commit.

## 9. Tại sao không lấy token ngay khi tạo command?

Một phản xạ phổ biến: lưu token A vào command lúc offline để WorkManager dùng về sau.

**Không nên làm như vậy.** Token có vòng đời khác command:

- Access token có thể hết hạn trước khi có mạng.
- Credential có thể bị thu hồi khi logout hoặc thay đổi mật khẩu.
- Token là secret nhạy cảm; sao chép vào Room/outbox làm tăng nơi cần bảo vệ.
- Một bản backup database có thể vô tình mang secret sang thiết bị mới.
- User có thể đổi account nhưng command vẫn chờ hàng ngày.

Thay vào đó, **lưu account ID, không lưu token**, và hỏi credential provider ở **lúc sắp gửi request**. Nếu quyền không còn hợp lệ, chuyển command thành `NEEDS_AUTH`.

### WorkManager inputData cũng không phải nơi lưu secret

`Data` hữu ích cho ID nhỏ hoặc tham số điều phối. Nó không phải kho bí mật được mã hóa theo mặc định.

```kotlin
// Có thể dùng làm selector, nhưng KHÔNG là chứng cứ quyền.
workDataOf("accountId" to "acct-A")

// KHÔNG làm:
workDataOf("accessToken" to "eyJ...")
```

Ngay cả `accountId` trong WorkManager Data cũng phải được kiểm lại ở Room/credential provider; một chuỗi caller cung cấp không tự cấp quyền.

## 10. Credential provider phải nhận accountId cụ thể

Hợp đồng cần tránh thiết kế như sau:

```kotlin
interface BadCredentials {
    suspend fun currentAccessToken(): String?
}
```

Vì nó chỉ cho biết token phiên **đang active**, không cho biết token tương ứng với **owner của command**.

### Hợp đồng an toàn hơn

```kotlin
data class AccountCredential(
    val accountId: String,
    val accessToken: String
)

interface AccountScopedCredentialProvider {
    // Chỉ trả credential đã xác định gắn với accountId.
    // Không fallback sang current UI account.
    suspend fun credentialFor(
        accountId: String
    ): AccountCredential?
}
```

Khi gọi:

```kotlin
val credential =
    provider.credentialFor(command.accountId)

if (credential == null ||
    credential.accountId != command.accountId
) {
    // Dừng gửi, giữ command và chờ xác thực lại.
}
```

### Trách nhiệm của provider thật

- Lưu credential theo chính sách an toàn của ứng dụng.
- Chỉ trả credential cho đúng tài khoản được phép.
- Kiểm tra expiration/refresh theo cơ chế xác thực.
- Không dùng token B để “chữa” việc thiếu token A.
- Nếu hệ thống cho phép nhiều tài khoản đăng nhập song song, tách credential từng account.
- Nếu chỉ hỗ trợ **một active session**, trả `null` cho mọi account không active, kể cả A vẫn còn command.
- Khi refresh token A, token mới vẫn phải gắn với A.
- Xử lý lỗi/thu hồi quyền/401 và cập nhật trạng thái auth riêng.

**Quan trọng:** đọc payload của JWT rồi so `sub` bằng cách decode Base64 **không phải xác thực token**. Client có thể dùng metadata danh tính đã được **nhà cung cấp xác thực tin cậy** cung cấp; server phải tự kiểm tra chữ ký, audience, issuer, expiry, membership và quyền phù hợp.

## 11. Chính sách một tài khoản active hay nhiều tài khoản?

Có hai kiến trúc hợp lệ:

| Chính sách | Account A logout, B login | Command pending A |
| --- | --- | --- |
| **Single-active-account** | Credential A bị hủy hoặc không còn được dùng | Chuyển `NEEDS_AUTH`, đợi đăng nhập lại A |
| **Multi-account session đã được thiết kế rõ** | Credential A có thể vẫn hợp lệ và được phép chạy nền | Có thể gửi bằng **credential A**, không dùng B; vẫn tách UI/permission |

Trong bài học, ta dùng **single-active-account** để minh họa đường an toàn dễ kiểm thử: **logout A làm command A bị chặn**, không tự động đồng bộ trong phiên B.

### Không âm thầm đổi policy

Nếu app từng nói “đăng xuất sẽ dừng đồng bộ tài khoản đó” nhưng sau đó vẫn giữ token A và gửi nền, đó là thay đổi về quyền riêng tư cần thông báo/chấp thuận phù hợp. Ngược lại, nếu sản phẩm hỗ trợ quản lý nhiều tài khoản và đồng bộ nền độc lập, thiết kế credential store đa account phải được review kỹ.

### Khi A đăng nhập lại

1. Hệ thống xác thực A và trả credential mới hợp lệ.
2. Repository tìm command `NEEDS_AUTH` của **A**.
3. Chuyển chúng lại trạng thái có thể gửi theo transaction, giữ nguyên `commandId`/payload.
4. Scheduler đánh thức Worker của **A**.
5. Worker kiểm tra credential cho A lần nữa ngay trước HTTP.

Không chuyển command của A vào queue B dù người dùng mong “tiếp tục đồng bộ”.

## 12. DAO claim command đúng account và đúng owner

Khi Worker chọn account, mọi SQL của outbox phải có account scope.

```kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface OutboxSyncDao {

    @Query(
        """
        SELECT * FROM outbox_commands
        WHERE accountId = :accountId
          AND (
               status = 'PENDING'
               OR (
                    status = 'IN_FLIGHT'
                    AND leaseUntilEpochMillis <= :now
               )
          )
        ORDER BY createdAtEpochMillis, commandId
        LIMIT 1
        """
    )
    suspend fun findClaimable(
        accountId: String,
        now: Long
    ): OutboxCommandEntity?

    @Query(
        """
        UPDATE outbox_commands
        SET status = 'IN_FLIGHT',
            claimToken = :claimToken,
            leaseUntilEpochMillis = :leaseUntil
        WHERE accountId = :accountId
          AND commandId = :commandId
          AND (
               status = 'PENDING'
               OR (
                    status = 'IN_FLIGHT'
                    AND leaseUntilEpochMillis <= :now
               )
          )
        """
    )
    suspend fun claimIfEligible(
        accountId: String,
        commandId: String,
        claimToken: String,
        now: Long,
        leaseUntil: Long
    ): Int

    @Query(
        """
        UPDATE outbox_commands
        SET status = 'NEEDS_AUTH',
            claimToken = NULL,
            leaseUntilEpochMillis = 0
        WHERE accountId = :accountId
          AND commandId = :commandId
          AND status = 'IN_FLIGHT'
          AND claimToken = :claimToken
        """
    )
    suspend fun markNeedsAuthIfOwned(
        accountId: String,
        commandId: String,
        claimToken: String
    ): Int

    @Query(
        """
        DELETE FROM outbox_commands
        WHERE accountId = :accountId
          AND commandId = :commandId
          AND status = 'IN_FLIGHT'
          AND claimToken = :claimToken
        """
    )
    suspend fun deleteAckedIfOwned(
        accountId: String,
        commandId: String,
        claimToken: String
    ): Int

    @Query(
        """
        UPDATE outbox_commands
        SET status = 'PENDING'
        WHERE accountId = :accountId
          AND status = 'NEEDS_AUTH'
        """
    )
    suspend fun reopenAfterAuthentication(
        accountId: String
    ): Int

    @Query(
        """
        SELECT COUNT(*) FROM outbox_commands
        WHERE accountId = :accountId
          AND status = 'NEEDS_AUTH'
        """
    )
    fun observeNeedsAuthCount(
        accountId: String
    ): kotlinx.coroutines.flow.Flow<Int>
}
```

### Vì sao nhiều điều kiện như vậy?

`WHERE accountId = :accountId AND commandId = :commandId` bảo vệ khỏi truy cập theo ID đơn.

`claimToken` bảo vệ khỏi **lượt Worker cũ** xóa/đổi trạng thái khi lượt mới đã claim cùng command sau khi lease hết.

`status = 'IN_FLIGHT'` yêu cầu ACK chỉ khi lệnh đang thực sự thuộc lượt xử lý hợp lệ.

Đối với ứng dụng có nhiều command cùng note, cần thêm chính sách **thứ tự revision hoặc gộp command an toàn**; ví dụ DAO tập trung vào account isolation và claim.

## 13. Repository claim và ACK trong transaction

### Model claim

```kotlin
data class ClaimedCommand(
    val command: OutboxCommandEntity,
    val claimToken: String
)
```

### Claim có điều kiện

```kotlin
import androidx.room.withTransaction
import java.util.UUID

class AccountOutboxRepository(
    private val db: NotesDatabase
) {
    private val outbox = db.outboxSyncDao()

    suspend fun claimNext(
        accountId: String,
        now: Long
    ): ClaimedCommand? = db.withTransaction {
        val candidate =
            outbox.findClaimable(accountId, now)
                ?: return@withTransaction null

        check(candidate.accountId == accountId)

        val token = UUID.randomUUID().toString()
        val changed = outbox.claimIfEligible(
            accountId = accountId,
            commandId = candidate.commandId,
            claimToken = token,
            now = now,
            leaseUntil = now + 120_000L
        )

        if (changed == 1) {
            ClaimedCommand(candidate, token)
        } else null
    }

    suspend fun markNeedsAuth(
        claim: ClaimedCommand
    ): Boolean =
        outbox.markNeedsAuthIfOwned(
            accountId = claim.command.accountId,
            commandId = claim.command.commandId,
            claimToken = claim.claimToken
        ) == 1

    suspend fun acknowledge(
        claim: ClaimedCommand
    ): Boolean = db.withTransaction {
        val command = claim.command

        val deleted = outbox.deleteAckedIfOwned(
            accountId = command.accountId,
            commandId = command.commandId,
            claimToken = claim.claimToken
        )

        if (deleted != 1) {
            return@withTransaction false
        }

        db.noteDao().markSyncedIfCurrent(
            accountId = command.accountId,
            noteId = command.noteId,
            ackRevision = command.localRevision
        )
        true
    }

    suspend fun resumeAuthenticatedAccount(
        accountId: String
    ): Int = db.withTransaction {
        outbox.reopenAfterAuthentication(accountId)
    }
}
```

Giá trị lease 120 giây chỉ **minh họa**, không phải timeout chuẩn. Cần recovery cho claim hết hạn, xử lý đồng hồ thay đổi và, nếu request có thể kéo dài, chính sách gia hạn lease hoặc giới hạn timeout.

### Tại sao `acknowledge` trả true dù markSynced cập nhật 0 row?

Nếu server ACK revision 7 nhưng người dùng vừa sửa note lên revision 8, command rev 7 đã hoàn tất. Xóa command rev 7 là hợp lệ; **không** được đánh dấu note rev 8 thành SYNCED. Vì vậy `markSyncedIfCurrent` có thể trả 0 trong một trường hợp đúng. Hệ thống phải còn outbox cho revision 8.

Một sản phẩm thật có thể dùng `ACKED` thay vì xóa command ngay để phục vụ idempotency/audit. Điều quan trọng là không đánh mất lệnh chưa xác nhận.

## 14. Phân biệt “không có command” và “command đang bị chặn”

Khi Worker account B quét queue B và không có command, không có nghĩa **toàn thiết bị đã đồng bộ**: queue A có thể chứa dữ liệu A đang `NEEDS_AUTH`.

Đồng thời, khi Worker A không tìm được command `PENDING` vì row A đang `IN_FLIGHT` với lease chưa hết, nó **không được coi A đã đồng bộ**.

### Phân loại trạng thái

```kotlin
sealed interface QueueDecision {
    data class Ready(
        val claim: ClaimedCommand
    ) : QueueDecision

    data object NoWorkForAccount : QueueDecision

    data object WaitingForLease : QueueDecision

    data object NeedsAuthentication : QueueDecision
}
```

Ở tầng điều phối:

- `NoWorkForAccount`: không còn command có thể xử lý của account này.
- `WaitingForLease`: có command chưa ACK nhưng chưa thể claim; cần cơ chế đánh thức/reconcile sau lease.
- `NeedsAuthentication`: credential không hợp lệ; chờ đúng account xác thực.
- `Ready`: có command và claim hợp lệ để xử lý.

**Không đổi một command A thành B chỉ để loại khỏi trạng thái blocked.**

## 15. Retrofit API và xác thực trên server

Ví dụ API có namespace account rõ ràng:

```kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.PUT
import retrofit2.http.Path

data class NoteWriteDto(
    val localRevision: Long,
    val title: String,
    val body: String
)

data class NoteAckDto(
    val accountId: String,
    val noteId: String,
    val commandId: String,
    val localRevision: Long
)

interface NotesApi {
    @PUT("accounts/{accountId}/notes/{noteId}")
    suspend fun upsert(
        @Path("accountId")
        accountId: String,
        @Path("noteId")
        noteId: String,
        @Header("Authorization")
        authorization: String,
        @Header("Idempotency-Key")
        idempotencyKey: String,
        @Body
        body: NoteWriteDto
    ): Response<NoteAckDto>
}
```

**Giả định của ví dụ:** khi server trả HTTP 2xx cho UPSERT, body phải có `NoteAckDto` tương ứng. Nếu API thật trả 204 hoặc dùng response header, thay đổi validation theo hợp đồng đó. Không xem `null` body là ACK hợp lệ trong hợp đồng ví dụ.

### Server phải xác minh gì?

Khi nhận request tới `/accounts/acct-A/notes/n-42`, server cần:

1. Xác minh token hợp lệ (signature/session, issuer, audience, expiry theo hệ thống).
2. Xác định principal và quyền đối với **acct-A**, không chỉ đọc chuỗi acct-A do client gửi.
3. Kiểm tra principal được phép sửa `note n-42` trong account đó.
4. Kiểm tra điều kiện phiên bản/ETag nếu nhiều thiết bị có thể sửa đồng thời.
5. Thực thi idempotency trong namespace phù hợp `(principal/account, commandId)`.
6. Trả phản hồi để client biết operation nào đã được ACK.

Nếu token B không được phép sửa A, **trả 403 hoặc lỗi ủy quyền tương ứng**, không được âm thầm ghi dưới B. Client account-scope chỉ là một lớp phòng thủ; **server authorization là bắt buộc**.

### Không log Authorization

Không ghi `authorization`, token, toàn bộ body hoặc response chứa ghi chú cá nhân vào log debug/telemetry. Với interceptor HTTP, phải redaction phù hợp ở mọi build variant.

## 16. Chọn credential A trước khi gửi request

Đây là lõi của hành vi đúng. Một worker/use case không gọi `currentAccessToken()`, mà gọi:

```kotlin
val accountId = claim.command.accountId
val credential =
    credentialProvider.credentialFor(accountId)

if (credential == null ||
    credential.accountId != accountId
) {
    repository.markNeedsAuth(claim)
    // Dừng lệnh của A; không dùng token account B.
    return SyncStep.NeedsAuthentication
}
```

### Định nghĩa kết quả đồng bộ

```kotlin
sealed interface SyncStep {
    data object Applied : SyncStep
    data object NoCommands : SyncStep
    data object NeedsAuthentication : SyncStep
    data object RetryLater : SyncStep
    data object NeedsConflictResolution : SyncStep
}
```

Một `SyncStep.Applied` chỉ có nghĩa **một command đã ACK**. Nó không tự chứng minh cả queue đã trống. Worker có thể xử lý nhiều bước có giới hạn hoặc lên lịch lại để tiếp tục.

### Biện pháp chống fallback nguy hiểm

Code sai:

```kotlin
val token = provider.credentialFor(
    command.accountId
)?.accessToken ?: session.currentAccessToken()
```

Code đúng:

```kotlin
val credential = provider.credentialFor(
    command.accountId
) ?: return SyncStep.NeedsAuthentication

check(credential.accountId == command.accountId)
```

Ngay cả khi account A và B đều do cùng một người quản lý, **chúng vẫn là hai phạm vi tài nguyên khác nhau**, trừ khi mô hình quyền server nói rõ điều ngược lại.

## 17. Use case gửi đúng một command

Ví dụ dưới đây diễn tả kiểm tra credential, gọi Retrofit, kiểm tra ACK và phân loại lỗi cơ bản.

```kotlin
import kotlinx.coroutines.CancellationException
import java.io.IOException

class SyncOneAccountCommand(
    private val outbox: AccountOutboxRepository,
    private val credentials: AccountScopedCredentialProvider,
    private val api: NotesApi,
    private val clockMillis: () -> Long
) {
    suspend fun execute(
        accountId: String
    ): SyncStep {
        val claim = outbox.claimNext(
            accountId = accountId,
            now = clockMillis()
        ) ?: return SyncStep.NoCommands

        val cmd = claim.command
        check(cmd.accountId == accountId)

        return try {
            val auth = credentials.credentialFor(
                cmd.accountId
            )

            if (auth == null ||
                auth.accountId != cmd.accountId
            ) {
                outbox.markNeedsAuth(claim)
                return SyncStep.NeedsAuthentication
            }

            val response = api.upsert(
                accountId = cmd.accountId,
                noteId = cmd.noteId,
                authorization =
                    "Bearer ${auth.accessToken}",
                idempotencyKey = cmd.commandId,
                body = NoteWriteDto(
                    localRevision = cmd.localRevision,
                    title = cmd.titleSnapshot,
                    body = cmd.bodySnapshot
                )
            )

            when {
                response.isSuccessful -> {
                    val ack = response.body()
                    val validAck =
                        ack != null &&
                        ack.accountId == cmd.accountId &&
                        ack.noteId == cmd.noteId &&
                        ack.commandId == cmd.commandId &&
                        ack.localRevision ==
                            cmd.localRevision

                    if (!validAck) {
                        // ACK thiếu/sai: không xóa command.
                        SyncStep.RetryLater
                    } else {
                        if (outbox.acknowledge(claim)) {
                            SyncStep.Applied
                        } else {
                            // Claim đã đổi hoặc command không còn
                            // thuộc worker này: cần reconcile.
                            SyncStep.RetryLater
                        }
                    }
                }

                response.code() == 401 ||
                response.code() == 403 -> {
                    outbox.markNeedsAuth(claim)
                    SyncStep.NeedsAuthentication
                }

                response.code() == 409 ||
                response.code() == 412 -> {
                    // Cần lưu conflict/rebase trong Room.
                    // Không tự gửi lại payload cũ vô hạn.
                    SyncStep.NeedsConflictResolution
                }

                response.code() == 429 ||
                response.code() in 500..599 -> {
                    SyncStep.RetryLater
                }

                else -> {
                    // Cần phân loại validation/permanent error
                    // và lưu BLOCKED thay vì retry vô hạn.
                    SyncStep.NeedsConflictResolution
                }
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (io: IOException) {
            // Không biết server đã nhận request chưa.
            // Giữ command để retry/reconcile cùng commandId.
            SyncStep.RetryLater
        }
    }
}
```

### Những gì ví dụ cố ý chưa hiện thực

- Với 401, có thể thực hiện **refresh credential cho đúng A** một lần theo hợp đồng; không gọi refresh của B. Trong ví dụ, giữ `NEEDS_AUTH` để tránh lặp vô hạn.
- Với 403, cần phân biệt **không có quyền** và **token hết hạn**. Không cho rằng re-login chắc chắn sửa được lỗi ủy quyền.
- Với 409/412, production phải **lưu conflict hoặc rebase** đúng trạng thái Room và đưa command ra khỏi retry mù; đoạn code trả kết quả domain để giải thích, **chưa tự ghi conflict record**.
- Với HTTP 400/422 và lỗi vĩnh viễn, nên lưu `BLOCKED_VALIDATION` có chẩn đoán an toàn; không gắn nhãn conflict nội dung một cách máy móc.
- Nếu `claimNext` trả null vì có `IN_FLIGHT` chưa hết lease, phải phân biệt **WaitingForLease** với queue rỗng và có cơ chế quét lại.
- Nếu HTTP timeout, claim cần được release best-effort hoặc nhận lại sau lease. Lỗi tạm **không được làm mất command**.
- Một batch nhiều command cùng note cần đảm bảo **thứ tự revision** hoặc kế hoạch gộp có kiểm chứng.

Mục tiêu phần code là làm rõ **bất biến account owner và credential**, không trình bày như một đồng bộ production hoàn chỉnh.

## 18. Worker chạy muộn: account selector không phải quyền truy cập

Một WorkRequest có thể tồn tại lâu hơn phiên đăng nhập tạo ra nó. Ví dụ scheduler truyền `accountId`:

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

private const val KEY_ACCOUNT_ID = "accountId"

class AccountSyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync(accountId: String) {
        val request =
            OneTimeWorkRequestBuilder<AccountSyncWorker>()
                .setInputData(
                    workDataOf(
                        KEY_ACCOUNT_ID to accountId
                    )
                )
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .build()

        workManager.enqueueUniqueWork(
            "notes-sync:$accountId",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

**`accountId` trong WorkManager Data chỉ là selector**, không phải chứng cứ rằng account A còn xác thực. Worker phải truy vấn Room và credential provider khi thực thi.

`ExistingWorkPolicy.KEEP` tránh nhân nhiều work cùng unique name, nhưng có race khi một Worker sắp kết thúc; outbox cần thêm **reconciliation/startup scan** để phát hiện pending còn tồn tại dù enqueue bị lỡ.

### Worker minh họa

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

class AccountSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val syncOne: SyncOneAccountCommand
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString(
            KEY_ACCOUNT_ID
        )?.takeIf { it.isNotBlank() }
            ?: return Result.failure()

        return try {
            repeat(10) {
                currentCoroutineContext().ensureActive()

                when (syncOne.execute(accountId)) {
                    SyncStep.Applied -> Unit

                    SyncStep.NoCommands ->
                        return Result.success()

                    SyncStep.RetryLater ->
                        return Result.retry()

                    SyncStep.NeedsAuthentication ->
                        return Result.success()

                    SyncStep.NeedsConflictResolution ->
                        return Result.success()
                }
            }
            Result.retry()
        } catch (cancel: CancellationException) {
            throw cancel
        }
    }
}
```

### Giới hạn của Worker ví dụ

- Worker có dependency `syncOne` thêm vào constructor: cần **WorkerFactory/Hilt integration** phù hợp.
- `Result.success()` khi `NeedsAuthentication` chỉ có nghĩa WorkRequest **tạm kết thúc**; lệnh vẫn nằm trong Room `NEEDS_AUTH`. Sau khi A xác thực lại, scheduler phải tạo lượt mới.
- Nếu còn command của note khác mà một note bị blocked, production nên tiếp tục những note độc lập thay vì kết thúc cả queue.
- Với `NoCommands` thực tế còn row `IN_FLIGHT` có lease chưa hết, cần trạng thái WaitingForLease và lịch reconcile; ví dụ chưa bao quát.
- Không tạo công việc mới bất cứ khi nào UI B mở lên chỉ vì còn command A, nếu policy của app là single-active-account.
- Không gọi `cancelUniqueWork` cho queue A rồi **xóa luôn outbox**. Hủy lịch chạy và hủy dữ liệu người dùng là hai hành động khác nhau.

## 19. Logout A: cần một chính sách có thứ tự

Khi người dùng bấm **Đăng xuất A**, hành vi an toàn phụ thuộc chính sách sản phẩm, nhưng không được tự chuyển các command A sang B.

### Một trình tự hợp lý cho single-active-account

1. Chặn những thao tác ghi mới của editor A và vô hiệu hóa UI của A.
2. Yêu cầu các tác vụ đồng bộ A dừng/cancel theo chính sách, đồng thời không khởi tạo request A mới.
3. Thu hồi hoặc xóa credential A theo quy trình auth, không để token A trở thành “token B”.
4. Giữ outbox A ở trạng thái chờ xác thực, hoặc thực hiện phương án xóa dữ liệu A **chỉ khi người dùng có lựa chọn/được thông báo phù hợp**.
5. Cập nhật session thành SignedOut rồi cho đăng nhập B.
6. Dọn các ViewModel/cache/back stack của A khỏi UI B.
7. Khi B đăng nhập, chỉ xử lý command B bằng credential B.

### Không giả định cancel work thu hồi HTTP đã gửi

Nếu request A đã rời thiết bị trước khi logout, WorkManager/coroutine cancellation **không đảm bảo server chưa xử lý**. Nếu sản phẩm yêu cầu ngăn mọi thao tác sau logout, cần thiết kế **thu hồi phiên/token phía server** và điều phối request đang bay; ngay cả vậy vẫn có race với request đã được server commit trước khi thu hồi.

Do đó, ứng dụng phải giữ đủ **idempotency/reconciliation** để biết command A đã được xử lý hay chưa khi A đăng nhập lại.

### Không dùng logout để “chữa lỗi hàng đợi”

Ví dụ sai:

```kotlin
// SAI: người dùng logout A và app âm thầm đổi owner.
outboxDao.updateAccountId(
    oldAccountId = "acct-A",
    newAccountId = "acct-B"
)
```

Đây là việc **chuyển chủ dữ liệu**, không phải đổi phiên. Nếu sản phẩm có tính năng chuyển ghi chú từ A sang B, cần quy trình import/copy được ủy quyền, tạo note/command mới dưới B, xử lý trùng ID và ghi rõ nguồn dữ liệu. Không thực hiện bằng một câu UPDATE outbox ngầm.

## 20. Race: token thay đổi khi Worker đang gửi

Kịch bản:

```text
t0: Worker claim cmd-A-7.
t1: Provider cấp credential A hợp lệ.
t2: Worker chuẩn bị/gửi HTTP A.
t3: Người dùng logout A.
t4: Người dùng login B.
t5: Response HTTP A đến muộn.
```

Cần phân biệt hai việc:

- **Danh tính request t1/t2:** request đã được tạo bằng credential A, không có lý do tự đổi sang B.
- **Chính sách session t3/t4:** app phải ngăn khởi tạo request mới trái với policy sau logout, và không hiện note A trong UI B.

### Làm gì với response A đến muộn?

Nếu server xác nhận một command của A đã được thực hiện hợp lệ **trước khi quyền bị thu hồi**, xử lý ACK cục bộ vẫn cần account scope/claim token/revision; không được “ACK note n-42 của B”. Nếu policy yêu cầu hủy mọi xử lý A sau logout, có thể giữ command A để reconcile vào lần đăng nhập sau thay vì commit kết quả lúc này.

**Dù chọn policy nào, không thay token A trong request bằng token B và không gán ACK A cho B.**

### Đồng bộ với session generation khi cần

Với app yêu cầu nghiêm ngặt chỉ active account mới được gửi, có thể thêm `sessionGeneration` hoặc một epoch của phiên và kiểm tra lại trước khi bắt đầu request. Nếu session đã đổi, ngừng gửi và đánh dấu chờ auth.

Tuy nhiên, kiểm tra generation **một lần** không thể xóa hết race giữa kiểm tra và network send. Muốn có bảo đảm chặt hơn cần cơ chế điều phối thao tác in-flight, cùng chính sách server token revocation/authorization; đừng tuyên bố một phép so sánh cục bộ giải quyết được toàn bộ.

## 21. 401, 403, mất mạng và xung đột là các loại lỗi khác nhau

| Tín hiệu | Ý nghĩa có thể có | Hành vi |
| --- | --- | --- |
| Không tìm được credential cho A | A không còn phiên hợp lệ trong local policy | Giữ lệnh A, `NEEDS_AUTH`, không dùng B |
| Token A hết hạn | Cần refresh token **của A** hoặc đăng nhập lại | Refresh đúng A; thất bại thì `NEEDS_AUTH` |
| HTTP 401 | Token thiếu/hết hạn/không hợp lệ theo API | Làm theo flow auth cho A, không retry vô hạn cùng token |
| HTTP 403 | Principal không được phép với tài nguyên | Giữ/đánh dấu blocked, giải thích quyền; re-login có thể không đủ |
| Timeout/`IOException` | Không chắc server đã xử lý | Retry/reconcile cùng commandId khi được phép |
| HTTP 409/412 | Xung đột trạng thái hoặc precondition | Fetch remote, three-way merge, yêu cầu người dùng nếu cần |
| HTTP 422 | Payload không hợp lệ | Chờ sửa/validation, không gửi lại nguyên văn vô hạn |
| 2xx với ACK đúng command | Operation được xác nhận theo hợp đồng | Commit ACK có điều kiện account + revision |
| 2xx với ACK không khớp account/command | Phản hồi sai hoặc lỗi server/client | **Không ACK**, giữ command để chẩn đoán/reconcile |

**Không biến mọi lỗi HTTP thành “token B không đúng”**. Tách lỗi xác thực, ủy quyền, version, validation và mạng mới giúp tránh retry vô ích hoặc mất dữ liệu.

## 22. Server-side authorization mới là ranh giới cuối

Client cần đúng account scope, nhưng server phải **kiểm tra độc lập**:

```text
Incoming:
  PUT /accounts/acct-A/notes/n-42
  Authorization: TOKEN_B

Server:
  - Xác minh token thật sự cấp cho ai.
  - Kiểm tra scope/membership với acct-A.
  - Kiểm tra quyền sửa n-42.
  - Từ chối nếu không được phép.
  - Không âm thầm chuyển note vào acct-B.
```

### Vì sao cần cả hai phía?

- **Client account-binding** giảm nguy cơ gửi dữ liệu sai và bảo đảm lệnh không đổi chủ trong ứng dụng.
- **Server authorization** ngăn request giả mạo, client bị sửa, token bị lộ và lỗi định tuyến.

Nếu server chỉ kiểm tra có token bất kỳ mà bỏ qua `accountId`/ownership, một client đúng cũng không bù được lỗ hổng đó.

### Kiểm tra tài khoản từ token có giới hạn

Một access token JWT có thể chứa `sub`, `aud` hoặc claims tenant; nhưng không phải token nào cũng là JWT, và claim có thể đại diện user thay vì account. Dựa vào hợp đồng xác thực đã được chứng minh, không tự suy tài khoản từ format token không chuẩn.

## 23. Idempotency để chống request được gửi lại

Nếu Worker A bị stop **sau khi server đã xử lý cmd-A-7 nhưng trước khi Room ACK**, lần sau cần retry/reconcile an toàn.

### Bất biến

- **Cùng một lệnh logic:** giữ `commandId=cmd-A-7` và payload ổn định.
- **Lệnh merge/thay đổi mới:** tạo command ID mới, không tráo payload dưới ID cũ.
- **Idempotency được scope theo account:** key của A không tác động đến namespace B.
- **Server lưu kết quả đủ lâu:** nếu record idempotency hết hạn trước thời gian retry có thể xảy ra, cần thêm version check/reconcile.

### Luồng

```mermaid
sequenceDiagram
    participant Room as Room Outbox A
    participant Worker as Worker A
    participant Auth as Credential Provider
    participant Server as Server
    Room->>Worker: cmd-A-7, accountId=A
    Worker->>Auth: credentialFor(A)
    Auth-->>Worker: token A
    Worker->>Server: PUT A, token A, key cmd-A-7
    Server->>Server: Commit + lưu idempotency
    Note over Worker: Process chết trước ACK Room
    Room->>Worker: cmd-A-7 còn pending/in-flight
    Worker->>Auth: credentialFor(A)
    Auth-->>Worker: token A mới/hợp lệ
    Worker->>Server: Retry same cmd-A-7
    Server-->>Worker: Kết quả đã xử lý, không apply lại
    Worker->>Room: ACK account A, revision 7
```

### Không có exactly-once tự động

Room và WorkManager không thể tạo một transaction nguyên tử với server. **At-least-once attempts** cộng với **idempotency/reconcile** là cách thiết kế thực tế để đạt hiệu ứng nghiệp vụ lặp an toàn.

Nếu request API có version precondition `If-Match`, nó bổ sung bảo vệ lost update; idempotency một mình không xử lý hai thiết bị cùng sửa note.

## 24. ACK đúng account và local revision

Nhìn lại DAO:

```sql
UPDATE notes
SET syncStatus = 'SYNCED'
WHERE accountId = :accountId
  AND noteId = :noteId
  AND localRevision = :ackRevision;
```

Giả sử:

```text
A / n-42 / revision 7  → Server ACK
A / n-42 / revision 8  → Người dùng vừa sửa thêm
B / n-42 / revision 2  → Ghi chú khác của B
```

Khi ACK revision 7 của A:

- **Không** đánh dấu A revision 8 là SYNCED.
- **Không** ảnh hưởng B `n-42`.
- Có thể xóa/đánh dấu command revision 7 đã ACK nếu đúng claim.
- Phải giữ command revision 8 và lịch đồng bộ phù hợp.

**Cả accountId, noteId và revision đều cần xuất hiện ở ranh giới ACK.**

## 25. Không chỉ lọc ở UI: Repository/DAO cũng phải cách ly

Một lỗi phổ biến:

```kotlin
// UI đã chọn account B nhưng DAO vẫn truy vấn toàn bộ.
@Query("SELECT * FROM notes")
fun observeAllNotes(): Flow<List<NoteEntity>>
```

Nếu ViewModel dùng một shared `StateFlow` hoặc cache, UI của B có thể lóe ghi chú A sau account switch.

### DAO an toàn

```kotlin
@Dao
interface AccountNoteReadDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY noteId
        """
    )
    fun observeForAccount(
        accountId: String
    ): kotlinx.coroutines.flow.Flow<List<NoteEntity>>
}
```

### Đổi luồng khi session đổi

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf

interface AccountSessionFlow {
    val activeAccountId: Flow<String?>
}

@OptIn(ExperimentalCoroutinesApi::class)
fun observeVisibleNotes(
    sessions: AccountSessionFlow,
    dao: AccountNoteReadDao
): Flow<List<NoteEntity>> =
    sessions.activeAccountId.flatMapLatest {
        accountId ->
        if (accountId == null) {
            flowOf(emptyList())
        } else {
            dao.observeForAccount(accountId)
        }
    }
```

`flatMapLatest` chuyển collector khi account đổi, nhưng một `StateFlow` đã cache danh sách A vẫn có thể replay giá trị cũ khi UI B xuất hiện. Nên **gắn accountId vào UI snapshot** và chỉ render khi account ID trùng phiên hiện tại.

### UI state có identity

```kotlin
sealed interface NotesUiState {
    data object SignedOut : NotesUiState

    data class Loading(
        val accountId: String
    ) : NotesUiState

    data class Ready(
        val accountId: String,
        val notes: List<NoteEntity>
    ) : NotesUiState
}
```

Host/route phải từ chối render `Ready(A)` trong phiên B, dọn màn hình chi tiết A khỏi back stack và xóa những selection/preview thuộc A theo chính sách.

## 26. Compose hiển thị chính xác trạng thái command

Trạng thái một ghi chú:

```kotlin
sealed interface NoteSyncUiState {
    data object Synced : NoteSyncUiState
    data object Pending : NoteSyncUiState
    data object Syncing : NoteSyncUiState
    data object NeedsCorrectAccountLogin : NoteSyncUiState
    data object NeedsConflictResolution : NoteSyncUiState
    data object RetryLater : NoteSyncUiState
}
```

Trong UI của account A sau khi A đăng nhập lại:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NoteSyncStatus(
    status: NoteSyncUiState
) {
    val message = when (status) {
        NoteSyncUiState.Synced ->
            "Đã đồng bộ"

        NoteSyncUiState.Pending ->
            "Đã lưu trên thiết bị, chờ đồng bộ"

        NoteSyncUiState.Syncing ->
            "Đang đồng bộ"

        NoteSyncUiState.NeedsCorrectAccountLogin ->
            "Cần đăng nhập lại đúng tài khoản để đồng bộ"

        NoteSyncUiState.NeedsConflictResolution ->
            "Có thay đổi cần bạn lựa chọn"

        NoteSyncUiState.RetryLater ->
            "Đồng bộ bị gián đoạn, sẽ thử lại"
    }
    Text(message)
}
```

Không hiển thị trạng thái command A trong UI B. Nếu chính sách bảo vệ riêng tư không cho B biết A có dữ liệu cục bộ, thậm chí badge “A có 3 lệnh chưa đồng bộ” cũng phải ẩn khỏi B.

### Không nói “Đã đồng bộ” quá sớm

- Room commit chỉ là **đã lưu cục bộ**.
- WorkManager bắt đầu chỉ là **đang xử lý**.
- HTTP request được gửi chưa chứng minh server commit.
- ACK revision cũ không chứng minh revision hiện tại đã sync.
- Chỉ hiển thị SYNCED khi server ACK đã được Room xác nhận **đúng account/revision**.

## 27. Tái đăng nhập A và khôi phục hàng đợi

Khi A quay lại:

```mermaid
flowchart TD
    A["A đăng nhập và xác thực thành công"] --> B["Credential provider cho A hợp lệ"]
    B --> C["Room: NEEDS_AUTH(A) → PENDING(A)"]
    C --> D["Commit trạng thái queue"]
    D --> E["Enqueue WorkManager cho A"]
    E --> F["Worker kiểm credentialFor(A) lần nữa"]
    F --> G{"Credential còn hợp lệ?"}
    G -- "Không" --> H["NEEDS_AUTH(A), không dùng B"]
    G -- "Có" --> I["PUT A, idempotencyKey cũ"]
    I --> J["ACK account A + revision"]
```

### Chỉ mở lại command đúng account

```kotlin
suspend fun afterLogin(
    accountId: String,
    outbox: AccountOutboxRepository,
    scheduler: AccountSyncScheduler
) {
    // Gọi sau khi Auth đã xác minh accountId.
    outbox.resumeAuthenticatedAccount(accountId)
    scheduler.requestSync(accountId)
}
```

Mã này minh họa bước nghiệp vụ sau login. Không gọi với accountId do input UI tùy ý trước khi xác thực.

### Mất mạng ngay khi A login?

Không sao. Room vẫn giữ command PENDING; WorkManager có thể chờ `NetworkType.CONNECTED`. Không coi “đăng nhập thành công” là “mọi command đã lên server”.

### Nếu A logout lần nữa ngay sau login?

Worker phải tra lại credential đúng A khi chạy. Khi phiên bị thu hồi, không được gửi thêm bằng B. Các request A đã in-flight vẫn tuân theo race và chính sách server ở mục 20.

## 28. Xử lý token refresh: không bao giờ refresh nhầm account

Nhiều hệ thống có access token ngắn hạn và refresh token. Một cách làm nguy hiểm:

```kotlin
suspend fun refreshForCommandWrong(
    command: OutboxCommandEntity,
    authStore: GlobalAuthStore
): String {
    // SAI: refresh phiên đang active, có thể là B.
    return authStore.refreshCurrentSessionToken()
}
```

Khi command A đang chạy mà phiên hiện tại đã là B, code có thể trả token B mới hợp lệ rồi gửi note A.

### Hợp đồng đúng

```kotlin
interface AccountTokenRefresher {
    suspend fun refreshForAccount(
        accountId: String
    ): AccountCredential?
}
```

Lúc nhận 401 của command A:

1. Kiểm tra local policy vẫn cho phép credential của A hoạt động.
2. Nếu refresh credential cho A được phép, refresh **riêng A**.
3. Kiểm tra kết quả đã ràng buộc với A.
4. Chỉ retry request A với token A mới.
5. Nếu refresh thất bại hoặc phiên A bị thu hồi, chuyển `NEEDS_AUTH`.

### Không tạo nhiều lượt refresh đồng thời

Nếu nhiều command A cùng nhận 401, nên phối hợp refresh (ví dụ mutex theo account và double-check token generation) để tránh race làm token mới bị ghi đè bởi token cũ. **Mutex phải theo account/credential record**, không phải một biến `latestToken` chung cho toàn ứng dụng.

### Không tự lưu refresh token vào outbox

Dù Worker cần hoạt động sau process death, secret vẫn phải được lưu và quản lý trong credential storage phù hợp chính sách. Outbox chỉ giữ **tham chiếu account**, không sao chép token.

## 29. Logout có xóa command A không?

Có ít nhất ba chính sách sản phẩm:

| Chính sách | Điều xảy ra với note/outbox A | Điều phải truyền đạt |
| --- | --- | --- |
| **Giữ cục bộ, chờ A đăng nhập lại** | Room giữ command A ở `NEEDS_AUTH` | Ghi chú chưa đồng bộ chỉ ở máy cho đến khi A trở lại |
| **Xóa dữ liệu A khi logout** | Xóa cache/queue theo quy trình có xác nhận hoặc chính sách rõ | Những thay đổi chưa sync có thể mất |
| **Cho phép nhiều tài khoản lưu/đồng bộ nền** | Giữ credential A có kiểm soát, xử lý riêng A | Nêu rõ app tiếp tục giữ phiên A theo chính sách |

Bài dùng chính sách đầu tiên. Không khuyến nghị xóa dữ liệu đang pending chỉ để làm giản đơn xử lý logout.

### Cảnh báo dữ liệu chưa đồng bộ

Nếu người dùng chọn **“Xóa dữ liệu tài khoản A khỏi thiết bị”**, app nên cảnh báo những thay đổi chưa server ACK có thể **không khôi phục được**. Một lựa chọn “Đăng xuất” không nên âm thầm được hiểu là chấp thuận mất mọi bản nháp ngoại tuyến, trừ khi sản phẩm đã mô tả và thực thi chính sách đó một cách rõ ràng.

### Khi có yêu cầu bảo mật doanh nghiệp

Có tổ chức yêu cầu xóa cache khi tài khoản bị thu hồi quyền, kể cả còn outbox. Đây là một quyết định quyền riêng tư/chính sách doanh nghiệp. Khi đó phải giải thích hậu quả độ bền và không cố giữ dữ liệu trái quyền được cấp.

## 30. Process death và lease không làm đổi chủ command

Worker đang xử lý A thì hệ thống hủy tiến trình. Khi app được mở lại dưới B:

- Outbox A vẫn có `accountId=A`.
- Lease/claim cũ có thể cần hết hạn để cho worker mới claim.
- Credential provider trả `null` cho A theo single-active-account.
- Command A chuyển hoặc được giữ ở trạng thái chờ auth.
- Không tự “sửa” command thành account B.
- UI B không đọc payload A.

### Lease bảo vệ điều gì?

Một command `IN_FLIGHT` có lease giúp Worker mới có cơ hội nhận lại sau khi tiến trình cũ chết, đồng thời `claimToken` ngăn một Worker cũ ACK row đã được Worker mới nhận.

Nó **không chứng minh quyền gửi account A**: quyền phải được kiểm tra bởi credential provider và server.

### Crash giữa Room commit và enqueue

Có thể xảy ra:

```text
db.withTransaction { note A + command A }
process kill
scheduler.requestSync("acct-A") chưa chạy
```

Khi app khởi động, thực hiện **reconciliation** tìm command pending cho account đang được phép xác thực và lên lịch work. Với command A trong phiên B, không gọi credential B; chỉ đánh dấu chờ A hoặc xử lý theo multi-account policy nếu được hỗ trợ.

## 31. Đừng để Worker của A dùng DataStore active account của B

Preferences DataStore thường được dùng để giữ tùy chọn hoặc thông tin phiên nhỏ. Nếu một `SessionStore` chỉ có:

```text
currentAccountId = acct-B
```

thì nó **không phải nguồn xác định chủ sở hữu cmd-A-7**. Chủ sở hữu nằm trong command và database; active session chỉ cho biết app hiện cho phép account nào trên UI.

### Ví dụ sai tầng dữ liệu

```kotlin
val command = outbox.nextPending()
val active = dataStore.currentAccountId.first()
val token = authStore.tokenForActiveAccount()
api.send(command.noteId, active, token)
```

Code này có thể trộn ba nguồn thành một request không nhất quán. Thay bằng:

```kotlin
val command = outbox.nextPendingForAccount(
    authorizedAccountId
)
val credential = credentialProvider.credentialFor(
    command.accountId
)
// Nếu không có credential cho command.accountId:
// không gọi API.
```

Đây là **pseudocode** minh họa ranh giới account. Tên `nextPendingForAccount` là API repository ví dụ, không phải API có sẵn của Room.

### DataStore không tự mã hóa token

Nếu DataStore giữ token dưới dạng preference mặc định, phải đánh giá bảo mật và backup policy; bản thân DataStore không tự biến secret thành nội dung mã hóa. Không đưa token vào DataStore chỉ vì “Worker cần đọc khi nền”.

## 32. Xung đột hai thiết bị cũng phải giữ account scope

Giả sử A dùng điện thoại và tablet cùng sửa `n-42`. Khi server trả 412 do ETag cũ:

- Ba bản **base/local/remote** phải đều thuộc A và cùng note ID trong namespace A.
- Hợp nhất những field độc lập nếu có căn cứ.
- Nếu cả hai sửa cùng field khác nhau, lưu conflict record A trong Room.
- Không hiển thị conflict A khi B đang active.
- Không dùng token B để fetch remote A.
- Khi A xác thực lại, mới tiếp tục giải quyết và gửi lệnh merge đúng account.

### Không biến HTTP 403 thành lựa chọn “ghi đè”

Nếu server từ chối truy cập note A với token B, đó là **lỗi quyền** chứ không phải “hai phiên bản title khác nhau”. Không hiển thị nút “Giữ bản điện thoại rồi ghi đè server” để vượt authorization.

## 33. Import/restore dữ liệu không được tái gán owner ngầm

Người dùng có thể khôi phục database/backup cũ chứa:

```text
note.accountId = acct-A
command.accountId = acct-A
```

Sau khi restore, tài khoản active là B.

Hành vi đúng:

1. Giữ metadata account A của dữ liệu được khôi phục, **không tự đổi thành B**.
2. Kiểm tra bản backup/restore có nguồn gốc, cấu trúc và phạm vi dữ liệu hợp lệ.
3. Không hiển thị payload A trong UI B khi chưa có quyền.
4. Không gửi command A bằng token B.
5. Nếu sản phẩm muốn người dùng **chuyển dữ liệu từ A sang B**, thiết kế quy trình import/copy được ủy quyền: bản mới thuộc B có note ID/command ID mới theo chính sách, không “tiếp tục command A như B”.

### Nếu dữ liệu cũ chưa có accountId?

Không tự lấy `currentAccountId = B` làm chủ sở hữu. Cần cách ly hoặc quy trình xác minh quyền sở hữu dữ liệu legacy trước khi claim. Việc thêm trường accountId bằng migration **không tự chứng minh** account nào là chủ row cũ.

## 34. Kiểm thử thuật toán phân quyền mà không cần Android

Một kiểm thử quan trọng ở tầng domain: provider chỉ có token B, command thuộc A; **API không bao giờ được gọi**.

### Fake credential

```kotlin
class FakeCredentials(
    private val byAccount: Map<String, AccountCredential>
) : AccountScopedCredentialProvider {
    override suspend fun credentialFor(
        accountId: String
    ): AccountCredential? =
        byAccount[accountId]
}
```

### Tình huống cần assert

```text
Given:
  command.accountId = acct-A
  provider.byAccount = { acct-B → TOKEN_B }

When:
  execute("acct-A")

Then:
  credentialFor("acct-A") = null
  markNeedsAuth(cmd-A-7)
  apiCalls = 0
  command owner vẫn acct-A
```

### Vì sao không chỉ assert kết quả là NEEDS_AUTH?

Nếu use case **đã gửi request nhầm bằng token B rồi mới trả NEEDS_AUTH**, kết quả domain cuối đúng nhưng dữ liệu đã bị lộ. Vì vậy test phải ghi nhận **mọi HTTP call** và assert **zero calls** cho A khi chỉ có credential B.

### Một ca rất quan trọng khác

Provider bị lỗi trả `AccountCredential(accountId="acct-B", token="TOKEN_B")` khi được hỏi A.

Use case phải **từ chối**, không coi “provider không null” là hợp lệ. Đây là defense-in-depth nếu credential store mapping bị sai.

## 35. Ma trận kiểm thử đa tài khoản

| Dữ kiện | Hành động | Kết quả bắt buộc |
| --- | --- | --- |
| A có command, chỉ B đang login | Worker xử lý queue A | Không gửi HTTP; command A `NEEDS_AUTH` |
| A và B cùng có `noteId=n-42` | Gửi command A bằng credential A | Chỉ tài nguyên A bị tác động |
| A có command và credential A hợp lệ | Worker chạy | Request accountId A, token A |
| Credential provider trả token B khi hỏi A | Worker kiểm tra mapping | Không gửi, báo provider mismatch |
| A logout giữa lúc Worker chuẩn bị gửi | Session policy đổi | Không tự fallback B; xử lý race đúng policy |
| A đã gửi request, server ACK khi B đang login | Worker nhận ACK muộn | Không cập nhật note B |
| 401 token A | Refresh/re-auth | Chỉ refresh A hoặc chờ A |
| 403 tài khoản A bị thu hồi quyền | Worker nhận lỗi | Không dùng B để vượt quyền |
| 412 của note A | Fetch/rebase | Dùng quyền A; không gọi đây là token lỗi |
| A re-login, B có queue riêng | Reopen `NEEDS_AUTH(A)` | Chỉ command A đổi trạng thái |
| B login, có Flow cache A | Compose render | Không lóe note A |
| Worker bị kill sau request A, trước ACK | App mở dưới B | Giữ command A, không retry bằng B |
| Backed-up command A được restore | Phiên B hiện tại | Không tự claim sang B |
| API trả ACK account B cho cmd A | Client validate ACK | Không ACK command A |
| Server nhận TOKEN_B cho path A | Server auth | Từ chối, không ghi vào A hoặc B |

### Các assert bắt buộc

Đối với mỗi test liên quan request:

- `authorization` là token đúng account hay **không có request**.
- `accountId` trong path/body phù hợp command.
- `Idempotency-Key` giữ nguyên cho cùng ý định retry.
- Note và command ở Room không bị đổi account.
- ACK chỉ tác động đúng account/note/revision.
- Không có payload A trong màn hình/log/telemetry của B.

## 36. Test Room thật cho account scope và transaction

Tạo một `Room.inMemoryDatabaseBuilder` với `NotesDatabase` đã khai báo và hai note trùng `noteId`:

```text
acct-A / n-42 / title = "A-private" / revision 7
acct-B / n-42 / title = "B-private" / revision 2
```

Insert command:

```text
cmd-A-7 → acct-A / n-42 / revision 7
cmd-B-2 → acct-B / n-42 / revision 2
```

Test:

1. `claimNext("acct-A", now)` trả **chỉ cmd-A-7**.
2. `claimNext("acct-B", now)` trả **chỉ cmd-B-2**.
3. ACK cmd-A-7 không xóa cmd-B-2.
4. `markSyncedIfCurrent("acct-A","n-42",7)` không ảnh hưởng note B.
5. Nếu A local tăng revision 8 trước ACK rev 7, note A vẫn PENDING.
6. `resumeAuthenticatedAccount("acct-A")` không chuyển `NEEDS_AUTH` của B.
7. Một command trùng ID vi phạm ABORT khiến transaction save note + command **rollback**.

### Test race claim token

1. Worker A claim command với token t1.
2. Lease hết hạn, Worker A2 claim lại với t2.
3. Worker t1 cố xóa/ACK → **0 row**.
4. Worker t2 ACK hợp lệ → **1 row**.
5. Không có command nào được đổi owner để “đáp ứng claim”.

Các test SQLite thật xác minh ràng buộc/SQL; mock DAO không kiểm tra được atomicity hoặc behavior của câu `WHERE`.

## 37. Test HTTP/Worker với fake server

Có thể dùng MockWebServer hoặc một fake API có khả năng ghi lại mọi request. Cần mô phỏng:

```text
Client A:
  PUT /accounts/acct-A/notes/n-42
  Authorization: Bearer TOKEN_A
  Idempotency-Key: cmd-A-7

Server:
  Reply 200, ACK accountId=acct-A,
  noteId=n-42, commandId=cmd-A-7, localRevision=7
```

Các tình huống quan trọng:

- **Chỉ TOKEN_B có sẵn:** số request phải bằng 0.
- **TOKEN_A hết hạn:** server 401, provider không fallback token B.
- **Server ACK sai accountId:** outbox A vẫn còn.
- **Timeout sau khi server commit:** retry cùng cmd-A-7, server không apply lần hai.
- **Đổi account giữa hai lần attempt:** lần đầu token A, lần sau thiếu token A thì block; không dùng token B.
- **Lỗi quyền 403:** request không được gửi lại bằng một quyền account khác.
- **Process death:** tạo WorkRequest/Room trên file-backed DB; mở app dưới B vẫn không gửi A bằng B.

### WorkManager TestDriver không thay test account isolation

WorkManager testing có thể giả lập work đủ điều kiện để chạy, nhưng không tự chứng minh credential provider đã scope đúng account. Test cần kiểm tra **tham số request và body thật** bằng fake server/HTTP recorder, cộng với Room state sau xử lý.

## 38. Test Compose và Navigation khi đổi account

Với một app có màn hình danh sách ghi chú:

1. Đăng nhập A, mở note A `n-42`.
2. Tạo một sửa đổi A chưa sync.
3. Đăng xuất A.
4. Đăng nhập B.
5. Kiểm tra list B không hiển thị note A.
6. Dùng Back: không được quay về destination chi tiết note A.
7. Mở một deep link chứa `n-42`: repository tìm theo **B/n-42** hoặc từ chối nếu không có note B.
8. Kiểm tra những Flow/StateFlow cũ của A không render dù emit muộn.
9. Kiểm tra UI B không hiển thị notification/snackbar chứa nội dung hoặc conflict record A.
10. Đăng nhập lại A: đúng note A và trạng thái `NEEDS_AUTH/PENDING` được phục hồi theo policy.

### Accessibility và thông báo

Các thông báo “Cần đăng nhập lại đúng tài khoản để đồng bộ” phải có ngữ cảnh rõ và không đổ lỗi chung chung “mất mạng”. Dùng tài nguyên chuỗi phù hợp, trạng thái truy cập được bằng TalkBack và tránh hiển thị email/tên tài khoản nhạy cảm trên màn hình khóa nếu chính sách không cho phép.

## 39. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách sửa |
| --- | --- | --- |
| Worker đọc `currentToken` toàn cục | Command A có thể gửi bằng token B | `credentialFor(command.accountId)` |
| Fallback token B khi không tìm thấy A | Rò nội dung hoặc gán sai dữ liệu | `NEEDS_AUTH(A)`, không network |
| Command chỉ lưu `noteId` | Không biết thuộc account nào | Outbox có `accountId` bất biến |
| Truy vấn Room chỉ `WHERE noteId=:id` | Trộn note A/B cùng ID | Composite key + account filter |
| Logout A đổi tất cả owner thành B | Chuyển chủ không được ủy quyền | Không sửa accountId của command |
| Lưu token A trong outbox | Secret lan vào DB/backup/log | Credential store riêng theo account |
| Worker inputData chứa token | WorkManager Data không phải kho bí mật | Chỉ selector account ID, kiểm quyền lúc chạy |
| 401 của A thì refresh phiên active B | Retry bằng token sai account | Refresh đúng A hoặc chặn |
| 403 của A được hiểu là “thiếu token” | Dùng quyền khác để vượt quyền | Phân loại authorization error |
| Server tin accountId do client gửi | API có thể bị truy cập chéo | Xác minh token + quyền tài nguyên |
| Gửi lại bằng commandId mới sau timeout | Side effect lặp | Retry/reconcile cùng ID |
| ACK rev 7 làm rev 8 SYNCED | Hiển thị sai, mất pending change | Guard revision trong SQL |
| ACK command A theo ID rồi xóa note B | Sai owner | Account ID cả claim/ACK/note update |
| WorkManager success = mọi note SYNCED | Trạng thái nghiệp vụ sai | Đọc Room ACK theo revision |
| B hiển thị cached StateFlow A | Rò dữ liệu trong UI | Snapshot có accountId + reset graph |
| Hủy Worker rồi xóa luôn command | Mất thay đổi offline | Tách lịch chạy và dữ liệu |
| Dùng token từ một JWT chưa xác minh để cấp quyền | Sai ranh giới tin cậy | Tin identity provider + server auth |
| Credential provider mapping A→B lỗi mà không kiểm | Gửi sai request | Validate credential.accountId |
| Re-login B làm reopen `NEEDS_AUTH(A)` | Worker A chạy sai thời điểm | Reopen theo account đã xác thực |
| Xóa tất cả dữ liệu A lúc logout không cảnh báo | Mất ghi chú chưa đồng bộ | Chính sách rõ, thông báo tác động |
| Process kill làm lệnh `IN_FLIGHT` mãi | Không có đường phục hồi | Claim lease + reconciliation |
| Server ACK sai command vẫn được tin | Ghi nhận hoàn thành giả | Validate ACK account, note, command, rev |

## 40. Quy trình triển khai an toàn

Một kế hoạch áp dụng theo thứ tự:

1. **Định nghĩa danh tính ổn định** cho account/tenant, note và command.
2. **Chọn chính sách phiên:** một tài khoản active hay nhiều tài khoản đồng thời.
3. **Phân loại dữ liệu nhạy cảm:** nội dung ghi chú, token, outbox và logs.
4. **Thiết kế Room schema** với `accountId` trong notes/outbox/conflicts.
5. **Viết migration** cho các database đã phát hành; không tự gán dữ liệu legacy cho current account.
6. **Đặt nguồn account tại use case** đã được xác thực khi người dùng lưu.
7. **Ghi note và outbox nguyên tử** với cùng account ID và revision.
8. **Thiết kế credential provider theo account** và loại bỏ mọi fallback sang active token.
9. **Worker claim theo account**, dùng token đúng owner, kiểm tra lại trước HTTP.
10. **Server kiểm quyền** theo token, account và tài nguyên.
11. **ACK có account + claim token + revision**; giữ command chưa xác nhận.
12. **Logout/login state machine:** dừng tác vụ A, giữ/quản lý command A theo chính sách, không đưa A vào UI B.
13. **Idempotency và lease recovery** để retry sau timeout/process death.
14. **Kiểm thử** không có request A bằng TOKEN_B, kể cả đổi account giữa lúc chạy.
15. **Quan sát an toàn:** theo dõi command bị chặn mà không log nội dung note/secret.

## 41. Bài thực hành

### Bài 1 — Phát hiện lệnh bị gắn token sai

Có command:

```text
commandId = cmd-A-7
accountId = acct-A
noteId = n-42
status = PENDING
```

Người dùng đã chuyển từ A sang B. Worker dùng `session.currentAccessToken()` và nhận TOKEN_B.

Giải thích lỗi, các điều kiện phải kiểm trước khi gọi API và trạng thái Room mong đợi nếu không có token A.

### Bài 2 — Thiết kế bảng

Hãy viết Entity/DDL Room cho note và command với account ID. Hai tài khoản A, B cùng có `noteId=n-42`.

Lệnh của A phải có những field nào để retry một request revision 7 mà không cần đọc payload của note B?

### Bài 3 — Sửa câu query

```kotlin
@Query(
    "SELECT * FROM outbox_commands WHERE status='PENDING' LIMIT 1"
)
suspend fun nextCommand(): OutboxCommandEntity?
```

Tại sao truy vấn này không đủ an toàn cho Worker được lên lịch để xử lý account A? Hãy sửa để chọn theo account và giải thích cần kiểm credential ở bước nào.

### Bài 4 — Token refresh nhầm

Command A nhận 401. Code gọi `refreshCurrentSessionToken()` sau khi user đã login B.

Đề xuất interface refresh đúng account, và giải thích chuyện gì xảy ra nếu A không còn refresh token hợp lệ.

### Bài 5 — Timeout và idempotency

Worker gửi `cmd-A-7` với TOKEN_A, server có thể đã xử lý nhưng client timeout. Khi A đăng nhập lại, có nên tạo `cmd-A-8` thay thế chỉ vì retry không? Phải phối hợp với server để tránh side effect lặp như thế nào?

### Bài 6 — ACK phiên bản cũ

A note `n-42` đã lên local revision 8; command rev 7 mới nhận ACK. B cũng có note `n-42` revision 3.

Viết câu UPDATE/điều kiện Room để không đánh dấu A rev 8 hoặc B rev 3 thành SYNCED.

### Bài 7 — Logout giữa HTTP

Tại t1 Worker đã gửi request A bằng token A; t2 user logout A, login B; t3 server trả response A.

Cần tránh những điều gì khi xử lý response? Việc cancel coroutine có đảm bảo server chưa commit không?

### Bài 8 — Test không có request

Fake provider chỉ có `acct-B → TOKEN_B`. Lệnh cần xử lý là `acct-A`.

Nêu các assert để chứng minh client không hề gửi dữ liệu A đi, chứ không chỉ trả về `NeedsAuthentication`.

### Bài 9 — Account B có noteId trùng

Dùng Room test với:

```text
A / n-42 / "Ghi chú A"
B / n-42 / "Ghi chú B"
```

Gửi/ACK một command của A. Cần kiểm tra những dòng nào trong notes/outbox để chứng minh B không bị tác động?

### Bài 10 — Session UI bị replay

ViewModel danh sách A giữ một `StateFlow<List<NoteEntity>>` đã cache nội dung A. Khi user login B, frame đầu tiên của màn hình B vẫn hiển thị danh sách A.

Hãy mô tả cách gắn account ID với snapshot, thay luồng bằng `flatMapLatest` và reset Navigation back stack.

### Bài 11 — Quyền server

Client gửi path `/accounts/acct-A` cùng TOKEN_B. Nếu server kiểm token hợp lệ nhưng không kiểm token đó có quyền truy cập A, nguy cơ gì xảy ra? Server cần những bước ủy quyền nào?

### Bài 12 — Thiết kế state machine cho logout

Viết sơ đồ trạng thái cho command A gồm `PENDING`, `IN_FLIGHT`, `NEEDS_AUTH` và `ACKED` khi user logout A, login B rồi login A lần nữa. Chỉ ra điểm nào không được tự đổi `accountId`.

### Bài 13 — Nâng cấp dữ liệu cũ

Database cũ có commands chỉ lưu `noteId` mà không lưu `accountId`. App mới hỗ trợ đa tài khoản.

Có được gán tất cả commands cũ cho tài khoản đang đăng nhập hiện tại không? Đề xuất cách cách ly dữ liệu chưa xác định chủ sở hữu và bước xác minh trước khi cho sync.

### Bài 14 — Kiểm thử end-to-end

Thiết kế tối thiểu tám ca kiểm thử, gồm:

- Chỉ B login nhưng outbox A còn.
- A/B trùng note ID.
- Credential provider trả sai account ID.
- Token A hết hạn.
- Logout giữa HTTP.
- Timeout sau server commit.
- ACK sai account/revision.
- Worker bị kill giữa claim và ACK.
- Restore backup chứa command A khi đang ở B.
- Conflict 412 của A khi UI là B.

Với mỗi ca, xác định **có request hay không, token account nào, trạng thái Room sau cùng và thông báo UI hợp lệ**.

### Tự đối chiếu

**Bài 1:** Command A phải yêu cầu credential A. Nếu không có, không gọi API, giữ command A và đưa sang `NEEDS_AUTH` theo policy. Token B không thay thế được.

**Bài 2:** Notes dùng khóa `(accountId,noteId)`. Command lưu accountId, noteId, commandId, revision, operation, payload snapshot, status và claim metadata; token không lưu trong outbox.

**Bài 3:** Query theo `accountId=:accountId AND status='PENDING'`, có xử lý IN_FLIGHT lease; claim theo account trong transaction. Trước HTTP vẫn kiểm credentialFor(command.accountId).

**Bài 4:** `refreshForAccount(accountId)` phải chỉ trả credential đúng A. Nếu A không còn quyền refresh, lưu `NEEDS_AUTH(A)`, không lấy token B.

**Bài 5:** Retry/reconcile cùng `cmd-A-7` và payload, dùng idempotency server theo account để server không áp dụng lại; đổi ID khi ý định logic mới thực sự được tạo.

**Bài 6:** `UPDATE notes SET syncStatus='SYNCED' WHERE accountId='acct-A' AND noteId='n-42' AND localRevision=7`. Nếu row A đã rev 8, trả 0; B không bị ảnh hưởng.

**Bài 7:** Không đổi token/owner sang B, không ACK note B hoặc hiển thị nội dung A trong UI B. Cancel không thể thu hồi một request đã được server commit; cần idempotency/reconcile.

**Bài 8:** Assert provider được hỏi A, API call count = 0, command vẫn account A, trạng thái NEEDS_AUTH, không có B token trong request/log. Nếu provider sai mapping, vẫn không gửi.

**Bài 9:** Command A bị ACK/xóa theo đúng claim; note A chỉ chuyển SYNCED nếu revision còn khớp; note B và command B giữ nguyên.

**Bài 10:** `Ready(accountId,notes)` đi theo identity; UI B không render `Ready(A)`. `flatMapLatest` hủy nguồn A nhưng replay cache vẫn cần guard. Xóa destination A khỏi back stack khi đổi account.

**Bài 11:** Token B hợp lệ nhưng không chứng minh có quyền với account A. Server phải xác minh principal, membership/scope/tenant, resource ownership và operation permission; nếu không hợp lệ thì từ chối.

**Bài 12:** Logout làm pending/in-flight A được chặn theo policy, không đổi owner. Login B không reopen A. Login A sau xác thực có thể chuyển NEEDS_AUTH(A)→PENDING(A), retry đúng command và ACK đúng revision.

**Bài 13:** Không tự gán account hiện tại; cần metadata quyền sở hữu đáng tin hoặc quarantine/unassigned rồi xác minh trước claim/migrate/sync. Nếu không chứng minh được, không gửi.

**Bài 14:** Mọi ca đều phải xác nhận request không bao giờ kết hợp owner A với TOKEN_B; Room không đổi owner, chỉ ACK đúng revision và UI không hiện payload A trong phiên B. Các test HTTP cần ghi toàn bộ requests, không chỉ return code.

## 42. Checklist trước phát hành

| Hạng mục | Điều phải xác minh |
| --- | --- |
| Owner gắn với command | `accountId` không bị thay khi switch session |
| Room notes | Khóa ghép `(accountId,noteId)` |
| Room outbox | Truy vấn/claim/ACK theo account + token |
| Local transaction | Note và command cùng account, commit nguyên tử |
| Credential provider | Lấy theo account, không fallback currentToken |
| Auth refresh | Refresh đúng account, ngăn race |
| Logout | Có chính sách rõ với pending commands A |
| Multi-account | Nếu hỗ trợ thì credential store tách từng account |
| WorkManager | Selector account không phải chứng cứ quyền |
| Lease/recovery | Pending/in-flight không mắc kẹt sau crash |
| Retry | Giữ commandId/payload khi cùng ý định |
| Server | Xác minh token, scope, tenant, quyền tài nguyên |
| ACK | Khớp accountId, commandId, noteId, revision |
| UI StateFlow | Không replay ghi chú A trong B |
| Navigation | Không back về màn hình riêng của A từ phiên B |
| HTTP tests | Assert **không request A với TOKEN_B** |
| Backup/migration | Không tự claim command cũ vào account hiện tại |
| Security logging | Không ghi token hoặc nội dung note |
| Local unsynced data | Chính sách xóa/giữ khi logout rõ ràng |
| Content QA | Kiểm tra chuyên môn riêng ở bước sau |

## 43. Ghi nhớ

**Lệnh chờ đồng bộ là một ý định gắn với chủ sở hữu cố định, không phải một tác vụ được phép dùng bất kỳ token nào đang có khi nó thức dậy.** Command của **A** phải lưu `accountId=A`, `noteId`, `commandId`, revision và payload snapshot; khi WorkManager chạy, nó phải hỏi **credentialFor(A)**. Nếu hiện tại người dùng đăng nhập **B** nhưng không có credential hợp lệ cho A, **giữ lệnh của A và chờ A xác thực lại** — tuyệt đối không dùng token B.

Ứng dụng **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager** cần bảo vệ ranh giới này xuyên suốt: **Room composite keys và transaction**, **claim/ACK có account + revision**, **credential provider đúng tài khoản**, **WorkManager không giữ secret**, **ViewModel không render dữ liệu A trong phiên B** và **server authorization độc lập**. Retry dùng cùng command ID nếu ý định không đổi; logout/process death không cho phép đổi owner và cũng không tự chứng minh request đã thất bại.

**Bất biến cần kiểm thử mạnh nhất:** khi chỉ TOKEN_B tồn tại, một lệnh pending của A phải dẫn đến **không có request mạng nào chứa payload A**. Đây là điều kiện cốt lõi để sổ tay ngoại tuyến có nhiều tài khoản không làm rò rỉ hoặc gán nhầm dữ liệu khi người dùng chuyển phiên.
