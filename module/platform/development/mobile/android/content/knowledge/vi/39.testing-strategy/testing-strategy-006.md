# Thiết kế fixture theo tài khoản để tránh trạng thái rò giữa ca thử

> **Chương:** Chiến lược kiểm thử  
> **Ngữ cảnh:** Ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/StateFlow** cho màn hình, **Room** cho ghi chú ngoại tuyến, **WorkManager** để đồng bộ khi có mạng, kiểm thử trên thiết bị và phát hành qua Google Play. Bài tập trung vào **test fixture được giới hạn theo tài khoản** để một lần kiểm thử không vô tình dùng dữ liệu, phiên đăng nhập, hàng đợi hay trạng thái bất đồng bộ của tài khoản/ca khác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **fixture**, **test isolation**, **account scope**, **tenant scope** và **state leakage** bằng ví dụ của ứng dụng sổ tay offline-first.
2. Thiết kế **AccountFixture** tạo hai tài khoản giả A/B, ghi chú và outbox với **danh tính ổn định trong ca thử**, nhưng không đụng dữ liệu của ca thử khác.
3. Đặt khóa **accountId** vào DAO, repository, HTTP fake, WorkManager và UI state, thay vì chỉ lọc ở Compose.
4. Dùng **Room in-memory** cho test độc lập, transaction để seed dữ liệu, và đóng database/collector sau khi chạy.
5. Tiêm **FakeSessionStore, FakeCredentialProvider, FakeSyncApi, RecordingScheduler và test dispatcher** nhằm kiểm soát logout, đăng nhập, response chậm, retry và các tác vụ còn chạy.
6. Viết **positive tests** cho quyền đọc đúng tài khoản và **negative tests** phát hiện truy cập chéo A/B, kể cả khi hai tài khoản dùng cùng noteId.
7. Test **A → B → A**, process death/recreate, WorkManager retry, timeout sau server commit và những callback đến muộn, không chấp nhận dữ liệu của A xuất hiện trong phiên B.
8. Xử lý **fixture teardown, test chạy song song, unique work names, SharedPreferences/DataStore và singleton caches** không để dữ liệu từ test trước ảnh hưởng test sau.
9. Phân biệt **môi trường fake**, **database test** và **kiểm thử tích hợp bảo mật với backend thật**; hiểu vì sao test pass chưa đủ chứng minh server đã phân quyền chính xác.

**Tư tưởng chính:** Một ca test phải tự tạo **toàn bộ dữ liệu và dependency mà nó sở hữu**, kiểm tra **ranh giới tài khoản** ở từng tầng, sau đó hủy tài nguyên do nó tạo. Chỉ đặt tên note khác nhau không đủ: bug sẽ bị che giấu nếu mọi test chỉ dùng một tài khoản và một ghi chú duy nhất.

## 2. Tình huống xuyên suốt: hai người dùng, hai vùng dữ liệu

Ứng dụng hỗ trợ tài khoản A và B trên cùng một thiết bị. Mỗi tài khoản có ghi chú, hàng đợi đồng bộ, token phiên và tùy chọn hiển thị.

Để buộc ứng dụng thật sự lọc theo tài khoản, fixture **cố tình dùng cùng một noteId** cho cả A và B:

| Thuộc tính | Account A | Account B |
| --- | --- | --- |
| accountId | acct-A | acct-B |
| noteId | shared-note-1 | shared-note-1 |
| title | Kế hoạch của A | Nhật ký của B |
| body | Nội dung riêng A | Nội dung riêng B |
| operationId | op-A-create-1 | op-B-create-1 |
| outbox state | PENDING | PENDING |
| fake credential | fake-token-A | fake-token-B |

**Các giá trị trên chỉ là dữ liệu minh họa**, không phải tài khoản hay token thật. Trong mã fixture có namespace riêng theo từng test để tránh va chạm khi chạy song song; hậu tố A/B vẫn giữ vai trò.

### 2.1. Kết quả đúng cần chứng minh

Khi người dùng A đang đăng nhập:

- DAO của A trả ghi chú **Kế hoạch của A**, không trả body B.
- ViewModel/Compose của A hiển thị trạng thái A.
- Worker xử lý outbox A với credential A, không đọc operation B.
- Hủy/sửa ghi chú A không đụng ghi chú B có cùng noteId.

Khi chuyển A → B:

- UI không giữ danh sách của A trong màn hình B, kể cả trong khoảnh khắc đợi Flow B.
- Một HTTP response hoặc callback của A đến muộn không được ghi đè dữ liệu/phiên B.
- Work của A có thể được hủy, tạm dừng hoặc tiếp tục **chỉ với account scope và credential A hợp lệ**, tùy policy; không được dùng token B.

Khi ca thử kết thúc, ca kế tiếp **không thấy** A, B, PendingWork, DataStore preferences hay fake API history của ca trước.

### 2.2. Trạng thái rò thường nằm ở đâu?

~~~text
Test #1 tạo A, B
    │
    ├── Room database
    ├── Session / token cache
    ├── WorkManager jobs + tags + unique names
    ├── Fake backend requests / receipts
    ├── DataStore / SharedPreferences
    ├── ViewModel / StateFlow / coroutine scope
    ├── Notification / app widget / pending intent
    └── Process singleton / static mutable object
                 │
                 ▼
         Test #1 kết thúc
                 │
                 ▼
    Test #2 dùng lại process / test runner
                 │
                 ▼
    Nếu không reset hoặc cách ly:
      Test #2 đọc dữ liệu A/B từ Test #1
~~~

**State leakage giữa ca thử** không chỉ là dữ liệu database. Một Worker còn chạy hoặc một singleton giữ session A cũng có thể làm test B thất bại ngẫu nhiên. Thậm chí một test kiểm tra đúng một chiều (A không thấy B) có thể pass do thứ tự test, dù chiều ngược lại bị lỗi.

## 3. Fixture là gì và ranh giới cần bảo đảm

**Fixture** là tập dữ liệu, dependency, trạng thái và quy trình setup/teardown dùng để đặt hệ thống vào một điều kiện kiểm thử xác định. Với Android đa tài khoản, một fixture tốt gồm:

- **Identity:** accountId/tenantId, userId giả, một session generation.
- **Data:** note, attachment, outbox, sync receipt và dữ liệu đã ACK nếu đề test cần.
- **Execution:** fake clock, deterministic dispatcher, network fake, scheduler/WorkManager test.
- **Configuration:** UI preferences, feature flags, permission decisions mô phỏng.
- **Ownership:** tất cả tài nguyên thuộc về ca test cụ thể, không dùng dữ liệu production.

### 3.1. Ba loại cách ly khác nhau

| Loại | Câu hỏi bắt buộc | Dấu hiệu đạt |
| --- | --- | --- |
| **Cách ly giữa tài khoản** | A và B cùng tồn tại; A có thấy/sửa/gửi dữ liệu B không? | Mọi truy vấn, cập nhật, ACK có đúng account scope. |
| **Cách ly giữa ca thử** | Test kế tiếp có dùng dữ liệu, Worker, clock, token của test trước không? | Fixture được tạo mới, teardown sạch và kết quả không phụ thuộc thứ tự. |
| **Cách ly giữa lần chạy CI** | Hai job/shard cùng chạy có đè database/server/unique work name không? | Namespace riêng, dữ liệu backend test phân vùng và cleanup đúng sở hữu. |

Chỉ dùng **Room in-memory mới cho mỗi test** giải quyết một phần loại thứ hai, **không tự bảo đảm** tầng backend, singleton, WorkManager hoặc DataStore cũng độc lập.

### 3.2. Bất biến cần viết rõ trước code

~~~text
I1. Mọi NoteRow thuộc đúng accountId và có noteId duy nhất
    trong phạm vi account đó.

I2. Bất kỳ DAO update/delete nào làm thay đổi dữ liệu người dùng
    phải lọc accountId từ scope đáng tin cậy.

I3. Một PendingOperation thuộc account A chỉ được xử lý
    bằng credential/authorization của A.

I4. UI trong phiên B không thể xuất bản note list của A.

I5. Cancel/ACK của một operation không tác động operation
    cùng tên hiển thị của tài khoản khác.

I6. Mỗi ca test có DB, coroutine scope, fake request log và
    lịch công việc do chính nó sở hữu.

I7. Sau teardown, không còn coroutine/DB observer đang dùng
    các dependency đã đóng.
~~~

**Đặt điều kiện cách ly vào DAO và repository**, không chỉ ở màn hình. Nếu query trả mọi note rồi Compose lọc theo account, fake UI test có thể che việc dữ liệu B đã đi vào bộ nhớ A trước khi render.

## 4. Thiết kế AccountFixture với dữ liệu cố ý gây xung đột ID

### 4.1. Cấu trúc fixture tối thiểu

~~~kotlin
package com.example.notebook.testing

data class AccountFixture(
    val accountId: String,
    val noteId: String,
    val operationId: String,
    val title: String,
    val body: String,
    val fakeToken: String
)

class AccountFixtureFactory(
    private val namespace: String
) {
    init {
        require(namespace.isNotBlank())
    }

    fun account(label: String): AccountFixture {
        require(label == "A" || label == "B")

        val accountId = namespace + ":acct-" + label
        return AccountFixture(
            accountId = accountId,
            // Cố tình trùng noteId giữa A và B.
            noteId = "shared-note-1",
            operationId = namespace + ":op-" + label + "-create-1",
            title = if (label == "A") {
                "Kế hoạch của A"
            } else {
                "Nhật ký của B"
            },
            body = if (label == "A") {
                "Nội dung riêng A"
            } else {
                "Nội dung riêng B"
            },
            fakeToken = "fake-test-token:" + accountId
        )
    }
}
~~~

**Mục đích dùng cùng noteId:** Nếu DAO truy vấn chỉ theo noteId, nó sẽ không xác định được đúng tài khoản; một số trường hợp còn gây lỗi “more than one row” hoặc ghi đè khi upsert. Dùng ID khác nhau cho mọi tài khoản thường khiến một lỗi thiếu điều kiện accountId khó bị lộ.

**Mục đích namespace:** Trong một test đơn, cố định namespace như **case-001** giúp kỳ vọng dễ đọc. Khi nhiều test cùng dùng server test/WorkManager chung, cấp namespace duy nhất cho mỗi invocation hoặc shard, ví dụ tên test cộng một mã run, **không** dùng thông tin nhạy cảm hay tên người dùng thật.

### 4.2. Deterministic nhưng không collision

Hai yêu cầu đôi khi bị hiểu là mâu thuẫn:

- **Deterministic:** cùng fixture và cùng seed trong một ca cho kết quả kỳ vọng có thể tái lập.
- **Unique giữa các ca:** không để hai test song song cùng ghi/sửa/xóa một tài khoản fake trên staging.

Giải pháp: dùng **run namespace** unique, còn dữ liệu bên trong namespace **cố định theo label A/B**. Ví dụ:

~~~text
run=ci-042/test-account-switch:
  account A = ci-042/test-account-switch:acct-A
  account B = ci-042/test-account-switch:acct-B
  noteId cả hai = shared-note-1

run=ci-043/test-account-switch:
  account A = ci-043/test-account-switch:acct-A
  account B = ci-043/test-account-switch:acct-B
  noteId cả hai = shared-note-1
~~~

Không mặc định namespace unique ở local có nghĩa fake account từ server staging đã bị xóa; nếu có API tạo dữ liệu remote, phải có teardown/TTL rõ.

### 4.3. Fixture không sử dụng token sản xuất

**fakeToken là chuỗi placeholder thuộc test.** Với test authorization backend thật, sử dụng danh tính thử nghiệm do môi trường test cấp theo chính sách, không copy access token thật từ log/thiết bị người dùng sang fixture. Không ghi token vào WorkManager inputData, snapshot Gradle log hoặc test failure message.

## 5. Khóa tài khoản phải nằm trong Room schema và DAO

Đây là lỗi thường gặp:

~~~sql
-- SAI trong ứng dụng nhiều tài khoản:
SELECT * FROM notes WHERE noteId = 'shared-note-1';

-- ĐÚNG về scope:
SELECT * FROM notes
WHERE accountId = :accountId AND noteId = :noteId;
~~~

Một tài khoản A có thể sở hữu noteId trùng với B. Vì thế **khóa định danh nghiệp vụ** của note trong local database thường cần là **(accountId, noteId)** hoặc một khóa khác vẫn giữ ràng buộc tài khoản tương đương.

### 5.1. Entity minh họa

~~~kotlin
package com.example.notebook.data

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
    val revision: Long = 1L
)

@Entity(
    tableName = "sync_outbox",
    foreignKeys = [
        ForeignKey(
            entity = NoteRow::class,
            parentColumns = ["accountId", "noteId"],
            childColumns = ["accountId", "noteId"],
            onDelete = ForeignKey.CASCADE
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
    val payloadSnapshot: String,
    val state: String = "PENDING"
)
~~~

**Composite foreign key** giúp tránh outbox trỏ đến một note không tồn tại ở **đúng account** khi schema và giao dịch được thực hiện hợp lệ. Nó không thay thế authorization: ứng dụng vẫn phải kiểm tra người dùng hiện tại có quyền thao tác với accountId này.

**Cảnh báo về xóa dữ liệu:** Ví dụ dùng **CASCADE** để đơn giản hóa quan hệ minh họa. Trong ứng dụng offline-first, nếu outbox có lệnh DELETE/tombstone cần gửi server, xóa note ngay và cascade outbox có thể làm mất thao tác chưa đồng bộ. Production nên thiết kế tombstone/retention riêng, thay vì copy CASCADE máy móc.

### 5.2. DAO bắt buộc lọc theo accountId

~~~kotlin
package com.example.notebook.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteRow)

    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteRow?

    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId ORDER BY noteId"
    )
    fun observeForAccount(accountId: String): Flow<List<NoteRow>>

    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId ORDER BY noteId"
    )
    suspend fun listForAccount(accountId: String): List<NoteRow>

    @Query(
        "UPDATE notes SET title = :newTitle, " +
            "revision = revision + 1 " +
            "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun rename(
        accountId: String,
        noteId: String,
        newTitle: String
    ): Int

    @Query(
        "DELETE FROM notes " +
            "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun deleteLocal(
        accountId: String,
        noteId: String
    ): Int
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(operation: OutboxRow)

    @Query(
        "SELECT * FROM sync_outbox " +
            "WHERE accountId = :accountId AND state = 'PENDING' " +
            "ORDER BY operationId"
    )
    suspend fun pendingForAccount(
        accountId: String
    ): List<OutboxRow>

    @Query(
        "SELECT * FROM sync_outbox " +
            "WHERE accountId = :accountId AND operationId = :operationId " +
            "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        operationId: String
    ): OutboxRow?

    @Query(
        "UPDATE sync_outbox SET state = 'ACKED' " +
            "WHERE accountId = :accountId " +
            "AND operationId = :operationId AND state = 'PENDING'"
    )
    suspend fun ack(
        accountId: String,
        operationId: String
    ): Int
}
~~~

Trong repository, **accountId không nên lấy từ một tham số Intent không đáng tin rồi dùng thẳng**. Nó phải liên hệ với phiên/tenant được xác thực và quy tắc truy cập. Nhưng **có accountId trong mọi truy vấn** vẫn là bước kỹ thuật cần thiết để tránh trộn hàng dữ liệu local.

### 5.3. Database dành cho kiểm thử

~~~kotlin
package com.example.notebook.data

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteRow::class, OutboxRow::class],
    version = 1,
    exportSchema = false
)
abstract class NotebookFixtureDb : RoomDatabase() {
    abstract fun notes(): NoteDao
    abstract fun outbox(): OutboxDao
}
~~~

**Đây là schema học tập**, không phải lớp database production của một dự án đã tồn tại. Tên lớp, version, migrations, encryption/retention và entity được chọn riêng cho bài để người học tự chạy test trên module Android của mình. Không dùng destructive migration trên dữ liệu ghi chú của người dùng.

## 6. Fixture builder seed A/B bằng một transaction

Một fixture tốt nên có **một lối vào seed** để không có test tự tạo A khác quy ước, quên tạo outbox hoặc tạo B bằng cách copy nhầm accountId A.

### 6.1. Seed dữ liệu nhất quán

~~~kotlin
package com.example.notebook.testing

import androidx.room.withTransaction
import com.example.notebook.data.NoteRow
import com.example.notebook.data.NotebookFixtureDb
import com.example.notebook.data.OutboxRow

class AccountFixtureSeeder(
    private val db: NotebookFixtureDb
) {
    suspend fun seed(vararg accounts: AccountFixture) {
        require(accounts.map { it.accountId }.distinct().size ==
            accounts.size) {
            "Mỗi fixture phải có accountId riêng."
        }

        db.withTransaction {
            for (fixture in accounts) {
                db.notes().insert(
                    NoteRow(
                        accountId = fixture.accountId,
                        noteId = fixture.noteId,
                        title = fixture.title,
                        body = fixture.body
                    )
                )
                db.outbox().insert(
                    OutboxRow(
                        operationId = fixture.operationId,
                        accountId = fixture.accountId,
                        noteId = fixture.noteId,
                        payloadSnapshot = fixture.body
                    )
                )
            }
        }
    }
}
~~~

**Dùng transaction cho seed:** Nếu insert outbox B lỗi, cả lần seed được rollback, không để A đã tồn tại còn B chưa tồn tại. Từ đó bài test bắt đầu với trạng thái rõ ràng, thay vì một fixture nửa vời rất khó chẩn đoán.

**Đừng seed bằng đường UI** cho mọi test. Nếu đang test DAO/repository, seed trực tiếp bằng fixture sẽ nhanh hơn và cô lập nguyên nhân. Chỉ dùng UI để tạo dữ liệu khi **quy trình tạo dữ liệu qua UI chính là mục tiêu bài test**.

### 6.2. Readback seed trước khi chạy assertion chính

Đôi khi bug nằm ngay ở fixture: B vô tình được tạo với accountId A. Hãy phân biệt **setup validation** và **hành vi cần test**:

~~~kotlin
// Trong một Android instrumented test, sau seed:
val aRows = db.notes().listForAccount(a.accountId)
val bRows = db.notes().listForAccount(b.accountId)

check(aRows.size == 1 && bRows.size == 1)
check(aRows.single().body == "Nội dung riêng A")
check(bRows.single().body == "Nội dung riêng B")
~~~

Nếu setup sai, test phải fail sớm, không tiếp tục và báo “repository bị rò” dựa trên dữ liệu fixture đã hỏng.

## 7. Instrumented test: Room in-memory mới cho mỗi test

Trong **androidTest**, tạo một Room in-memory DB **mới trong @Before** và đóng nó trong **@After**. Không tái sử dụng file database thật của app và không gọi xóa toàn bộ dữ liệu ứng dụng của người dùng.

### 7.1. Lớp test kiểm tra đọc/sửa theo account

~~~kotlin
package com.example.notebook.testing

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.notebook.data.NotebookFixtureDb
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AccountIsolationRoomTest {
    private lateinit var db: NotebookFixtureDb
    private lateinit var a: AccountFixture
    private lateinit var b: AccountFixture

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context,
            NotebookFixtureDb::class.java
        ).build()

        val fixture = AccountFixtureFactory("room-isolation-test")
        a = fixture.account("A")
        b = fixture.account("B")
    }

    @After
    fun tearDown() {
        if (::db.isInitialized) db.close()
    }

    @Test
    fun overlappingNoteIdsRemainAccountScoped() = runBlocking {
        AccountFixtureSeeder(db).seed(a, b)

        assertEquals(a.noteId, b.noteId)
        assertEquals(
            a.body,
            db.notes().find(a.accountId, a.noteId)?.body
        )
        assertEquals(
            b.body,
            db.notes().find(b.accountId, b.noteId)?.body
        )

        val changed = db.notes().rename(
            accountId = a.accountId,
            noteId = a.noteId,
            newTitle = "A đã đổi tiêu đề"
        )

        assertEquals(1, changed)
        assertEquals(
            "A đã đổi tiêu đề",
            db.notes().find(a.accountId, a.noteId)?.title
        )
        assertEquals(
            b.title,
            db.notes().find(b.accountId, b.noteId)?.title
        )
    }

    @Test
    fun outboxAckCannotCrossAccount() = runBlocking {
        AccountFixtureSeeder(db).seed(a, b)

        val wrongAck = db.outbox().ack(
            accountId = b.accountId,
            operationId = a.operationId
        )
        assertEquals(0, wrongAck)
        assertEquals(
            "PENDING",
            db.outbox().find(a.accountId, a.operationId)?.state
        )

        val validAck = db.outbox().ack(
            accountId = a.accountId,
            operationId = a.operationId
        )
        assertEquals(1, validAck)
        assertEquals(
            "ACKED",
            db.outbox().find(a.accountId, a.operationId)?.state
        )
        assertEquals(
            "PENDING",
            db.outbox().find(b.accountId, b.operationId)?.state
        )
    }

    @Test
    fun accountBDoesNotSeeAccountAOnlyNote() = runBlocking {
        // Test này seed riêng A, không cần tạo B để lộ rò.
        AccountFixtureSeeder(db).seed(a)

        assertNotNull(db.notes().find(a.accountId, a.noteId))
        assertNull(db.notes().find(b.accountId, a.noteId))
        assertEquals(
            emptyList<com.example.notebook.data.NoteRow>(),
            db.notes().listForAccount(b.accountId)
        )
    }
}
~~~

**Kết quả kỳ vọng:** Trong test đầu, A/B có cùng noteId nhưng tiêu đề/body khác nhau; sửa A không sửa B. Test thứ hai thử ACK **operation A bằng account B** phải trả số row bị đổi = 0. Test thứ ba buộc query B không trả note thuộc A dù noteId trùng nếu B chưa có note đó.

**Không yêu cầu test phải chạy theo thứ tự nào:** Mỗi phương thức được JUnit tạo DB mới trước khi test; một test seed cả hai, test khác seed chỉ A. Kết quả của test thứ hai không phụ thuộc test thứ nhất đã chạy hay chưa.

### 7.2. Vì sao không dùng một Room database singleton cho cả test class?

Nếu class chia sẻ DB và mỗi test tự seed/xóa một phần:

~~~text
test01 seed A và B
test02 chỉ xóa notes của A, quên outbox
test03 dùng B nhưng thấy outbox từ test01
test04 fail nếu chạy sau test03, pass nếu chạy riêng
~~~

**Fixture per-test** thường rẻ hơn việc điều tra test flaky và an toàn hơn so với việc làm sạch thủ công một database dùng chung. Với migration test cần file database thật, tạo tên file **riêng cho mỗi test**, đóng DB rồi xóa file thuộc fixture sau khi các connection đã dừng; không bao giờ xóa database production chỉ để setup test.

## 8. FakeSessionStore: kiểm tra A → B → A, không giữ phiên cũ

Room đã lọc theo account nhưng một ViewModel có thể vẫn lộ dữ liệu nếu **StateFlow giữ danh sách A** trong lúc chuyển sang B. Đó là lỗi ở tầng presentation/session, không thể phát hiện chỉ bằng test DAO.

### 8.1. Tách session identity khỏi dữ liệu ghi chú

~~~kotlin
package com.example.notebook.session

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class SessionSnapshot(
    val accountId: String,
    val generation: Long
)

interface SessionReader {
    val currentSession: StateFlow<SessionSnapshot?>
}

class FakeSessionStore : SessionReader {
    private val mutableSession =
        MutableStateFlow<SessionSnapshot?>(null)

    override val currentSession: StateFlow<SessionSnapshot?> =
        mutableSession.asStateFlow()

    private var nextGeneration = 0L

    fun signIn(accountId: String) {
        require(accountId.isNotBlank())
        nextGeneration += 1
        mutableSession.value = SessionSnapshot(
            accountId = accountId,
            generation = nextGeneration
        )
    }

    fun signOut() {
        nextGeneration += 1
        mutableSession.value = null
    }
}
~~~

**Generation** ngăn nhầm một phiên A cũ với phiên A mới sau chuỗi **A → B → A**. So sánh chỉ accountId không đủ nếu một callback thuộc lần đăng nhập A đầu tiên về sau khi người dùng đã đăng nhập lại A với credential/policy khác.

**Fake session không phải hệ thống xác thực**. Trong production, session được tạo qua quy trình login/token hợp lệ, có expires/revocation. Không sử dụng một giá trị accountId từ Intent để tự tuyên bố người dùng đã đăng nhập.

### 8.2. Repository trả Flow theo account

~~~kotlin
package com.example.notebook.presentation

import com.example.notebook.data.NoteDao
import com.example.notebook.data.NoteRow
import kotlinx.coroutines.flow.Flow

interface AccountNotesReader {
    fun observeForAccount(accountId: String): Flow<List<NoteRow>>
}

class RoomAccountNotesReader(
    private val notes: NoteDao
) : AccountNotesReader {
    override fun observeForAccount(
        accountId: String
    ): Flow<List<NoteRow>> =
        notes.observeForAccount(accountId)
}
~~~

Tầng này có thể thay bằng fake trong JVM test, còn DAO thật được kiểm tra độc lập bằng instrumented test ở mục 7.

### 8.3. ViewModel xóa state cũ ngay khi đổi session

~~~kotlin
package com.example.notebook.presentation

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notebook.data.NoteRow
import com.example.notebook.session.SessionReader
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

sealed interface NotesUiState {
    data object SignedOut : NotesUiState

    data class Loading(
        val accountId: String,
        val generation: Long
    ) : NotesUiState

    data class Ready(
        val accountId: String,
        val generation: Long,
        val notes: List<NoteRow>
    ) : NotesUiState
}

@OptIn(ExperimentalCoroutinesApi::class)
class AccountNotesViewModel(
    private val session: SessionReader,
    private val reader: AccountNotesReader
) : ViewModel() {
    val ui: StateFlow<NotesUiState> =
        session.currentSession.flatMapLatest { active ->
            flow<NotesUiState> {
                if (active == null) {
                    emit(NotesUiState.SignedOut)
                } else {
                    // Quan trọng: che dữ liệu cũ trước khi Flow B trả kết quả.
                    emit(
                        NotesUiState.Loading(
                            active.accountId,
                            active.generation
                        )
                    )
                    emitAll(
                        reader.observeForAccount(active.accountId)
                            .map { rows ->
                                NotesUiState.Ready(
                                    accountId = active.accountId,
                                    generation = active.generation,
                                    notes = rows
                                )
                            }
                    )
                }
            }
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(0L),
            initialValue = NotesUiState.SignedOut
        )
}
~~~

**Vì sao phải emit Loading(B) trước?** Nếu chỉ thay đổi source Flow, một StateFlow giữ giá trị mới nhất có thể tiếp tục phát trạng thái Ready(A) trong một khoảng ngắn. Màn hình B không được dùng danh sách A làm placeholder. State theo cặp **accountId + generation** giúp UI/navigation kiểm tra đúng phiên.

**Ranh giới bổ sung:** Khi đổi tài khoản, navigation host nên có account-scoped key/back-stack rõ; không để một màn chi tiết A được tái sử dụng như màn B rồi chỉ đổi text tiêu đề. Mẫu ViewModel xử lý state presentation, không thay quyền truy cập của backend.

### 8.4. Compose chỉ render khi đúng session

~~~kotlin
package com.example.notebook.presentation

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun AccountNotesScreen(vm: AccountNotesViewModel) {
    val state by vm.ui.collectAsStateWithLifecycle()

    Column {
        when (val current = state) {
            NotesUiState.SignedOut ->
                Text("Vui lòng đăng nhập.")

            is NotesUiState.Loading ->
                Text("Đang tải ghi chú của tài khoản hiện tại...")

            is NotesUiState.Ready -> {
                Text("Số ghi chú: " + current.notes.size)
                current.notes.forEach { note ->
                    Text(note.title)
                }
            }
        }
    }
}
~~~

Trong ứng dụng thật, host nên cấp account/session tới route và từ chối render **Ready** có accountId/generation không khớp phiên host hiện tại. Điều này đặc biệt quan trọng khi đổi tài khoản ở nhiều cửa sổ, chuyển back-stack hoặc trả lời asynchronous từ màn chi tiết đã đóng.

## 9. JVM tests cho session switching và sự kiện về muộn

### 9.1. Fake reader có thể trì hoãn từng account

~~~kotlin
package com.example.notebook.testing

import androidx.lifecycle.ViewModelStore
import com.example.notebook.data.NoteRow
import com.example.notebook.presentation.AccountNotesReader
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow

class ControlledNotesReader : AccountNotesReader {
    private val channels =
        mutableMapOf<String, MutableSharedFlow<List<NoteRow>>>()

    private fun channel(accountId: String) =
        channels.getOrPut(accountId) {
            MutableSharedFlow(extraBufferCapacity = 8)
        }

    override fun observeForAccount(
        accountId: String
    ): Flow<List<NoteRow>> = channel(accountId)

    suspend fun respond(
        accountId: String,
        rows: List<NoteRow>
    ) {
        channel(accountId).emit(rows)
    }
}
~~~

**Cảnh báo về SharedFlow:** Mặc định replay=0, nên test phải kích hoạt collection trước khi gọi respond. Fake trên được dùng **trong một test scope**, không phải singleton chung giữa test classes; MutableSharedFlow không thay thế quyền server.

### 9.2. Test ViewModel không trả dữ liệu A vào phiên B

~~~kotlin
package com.example.notebook.testing

import com.example.notebook.data.NoteRow
import com.example.notebook.presentation.AccountNotesViewModel
import com.example.notebook.presentation.NotesUiState
import com.example.notebook.session.FakeSessionStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class AccountNotesViewModelTest {
    @Test
    fun switchingToBDoesNotDisplayNotesFromA() = runTest {
        Dispatchers.setMain(
            UnconfinedTestDispatcher(testScheduler)
        )
        val store = ViewModelStore()
        try {
            val fixtures =
                AccountFixtureFactory("viewmodel-switch")
            val a = fixtures.account("A")
            val b = fixtures.account("B")
            val session = FakeSessionStore()
            val reader = ControlledNotesReader()
            val viewModel = AccountNotesViewModel(session, reader)
            store.put("account-notes", viewModel)

            val collector = backgroundScope.launch(
                UnconfinedTestDispatcher(testScheduler)
            ) {
                viewModel.ui.collect { /* giữ Flow hoạt động */ }
            }

            session.signIn(a.accountId)
            runCurrent()
            reader.respond(
                a.accountId,
                listOf(
                    NoteRow(a.accountId, a.noteId, a.title, a.body)
                )
            )
            runCurrent()
            assertEquals(
                a.accountId,
                (viewModel.ui.value as NotesUiState.Ready).accountId
            )

            session.signIn(b.accountId)
            runCurrent()
            val waitingB = viewModel.ui.value
            assertTrue(waitingB is NotesUiState.Loading)
            assertEquals(
                b.accountId,
                (waitingB as NotesUiState.Loading).accountId
            )

            // Phát thêm từ A sau khi đã switch B: không có người
            // subscribe source A nên state B không đổi.
            reader.respond(
                a.accountId,
                listOf(
                    NoteRow(a.accountId, a.noteId, "A muộn", a.body)
                )
            )
            runCurrent()
            assertEquals(waitingB, viewModel.ui.value)

            reader.respond(
                b.accountId,
                listOf(
                    NoteRow(b.accountId, b.noteId, b.title, b.body)
                )
            )
            runCurrent()

            val readyB = viewModel.ui.value as NotesUiState.Ready
            assertEquals(b.accountId, readyB.accountId)
            assertEquals(1, readyB.notes.size)
            assertEquals(b.body, readyB.notes.single().body)

            collector.cancelAndJoin()
        } finally {
            store.clear()
            Dispatchers.resetMain()
        }
    }
}
~~~

**Test yêu cầu:** JUnit4, kotlinx-coroutines-test và Lifecycle ViewModel tương thích. Dùng backgroundScope để collector nóng được dọn theo test. Nó không chứng minh Room DAO đã lọc đúng—vì dùng fake reader—nên phải giữ test DAO riêng ở mục 7.

**Kiểm tra sâu hơn:** Thêm test **A → B → A** và giữ lại generation đầu tiên của A. Một callback trước lần đăng nhập A thứ hai không được coi là thuộc generation mới, dù accountId giống nhau.

### 9.3. Không chỉ test tài khoản đích sau cùng

Giả sử sau khi switch B, UI hiển thị **Ready(A)** 20 ms rồi mới **Ready(B)**. Test chỉ assert trạng thái cuối Ready(B) có thể pass dù đã lộ thông tin A trên màn hình B. Với test yêu cầu riêng tư, hãy **ghi nhận chuỗi state** trong thời điểm switch và assert không có Ready(A) sau khi session B được công bố; dùng Turbine hoặc một collector kiểm soát bằng test dispatcher.

Đặc biệt, **StateFlow giữ replay=1** là trạng thái gần nhất; chính vì vậy emission **Loading(B)** là một chuyển tiếp quan trọng. Đừng dùng Loading nhưng vẫn giữ nội dung A ở một field phụ kiểu previousNotes trừ khi có chính sách xác định người dùng hiện tại vẫn được phép xem.

## 10. Token, fake backend và ranh giới authorization

Nếu một bài test chỉ kiểm tra dữ liệu Room nhưng Worker dùng token của **tài khoản đang foreground**, thao tác A có thể bị gửi bằng token B sau khi người dùng đổi phiên. Fixture cần tách rõ **account ownership** và **credential dùng để gửi**.

### 10.1. Credential provider theo tài khoản

~~~kotlin
package com.example.notebook.sync

interface AccountCredentialProvider {
    suspend fun tokenFor(accountId: String): String?
}

class FakeAccountCredentials(
    private val tokens: MutableMap<String, String> =
        mutableMapOf()
) : AccountCredentialProvider {

    fun install(accountId: String, fakeToken: String) {
        require(accountId.isNotBlank())
        tokens[accountId] = fakeToken
    }

    fun revoke(accountId: String) {
        tokens.remove(accountId)
    }

    override suspend fun tokenFor(accountId: String): String? =
        tokens[accountId]
}
~~~

**Đây là credential giả cho test**, không phải ví dụ lưu access token production trong MutableMap. Trong ứng dụng thật, token phải được quản lý và bảo vệ theo chính sách, refresh/revocation đúng tài khoản và không xuất hiện trong WorkData hoặc Logcat.

### 10.2. Fake API kiểm tra cả account của operation và token

~~~kotlin
package com.example.notebook.sync

import com.example.notebook.data.OutboxRow

data class SyncRequestRecord(
    val targetAccountId: String,
    val operationId: String,
    val sourceAccountId: String
)

sealed interface SyncApiResult {
    data object Confirmed : SyncApiResult
    data object Unauthorized : SyncApiResult
    data object TransientError : SyncApiResult
    data object Conflict : SyncApiResult
}

interface AccountScopedSyncApi {
    suspend fun send(
        accountId: String,
        token: String,
        operation: OutboxRow
    ): SyncApiResult
}

class RecordingFakeSyncApi : AccountScopedSyncApi {
    val requests = mutableListOf<SyncRequestRecord>()

    override suspend fun send(
        accountId: String,
        token: String,
        operation: OutboxRow
    ): SyncApiResult {
        requests += SyncRequestRecord(
            targetAccountId = accountId,
            operationId = operation.operationId,
            sourceAccountId = operation.accountId
        )

        if (
            accountId != operation.accountId ||
            token != "fake-test-token:" + accountId
        ) {
            return SyncApiResult.Unauthorized
        }
        return SyncApiResult.Confirmed
    }
}
~~~

Không ghi token vào **requests** để fake logs và assertion output ít chứa secret hơn. Một fake có thể ghi cờ **tokenMatchesExpected** nếu thật sự cần kiểm tra token; không nên snapshot hoặc print giá trị token vào báo cáo test.

**Giới hạn an toàn:** Fake kiểm tra contract được **client mong đợi**, không chứng minh backend thật đã xác minh JWT, tenant membership, refresh token, role hoặc quyền ghi note. Cần có **backend integration/security tests** riêng sử dụng tài khoản thử nghiệm thực sự được cấp quyền.

### 10.3. Coordinator flush đúng account

~~~kotlin
package com.example.notebook.sync

import com.example.notebook.data.OutboxDao

enum class FlushOutcome {
    DONE,
    RETRY_LATER,
    AUTH_REQUIRED,
    NEEDS_ATTENTION
}

class AccountOutboxFlusher(
    private val outbox: OutboxDao,
    private val credentials: AccountCredentialProvider,
    private val api: AccountScopedSyncApi
) {
    suspend fun flush(accountId: String): FlushOutcome {
        val token = credentials.tokenFor(accountId)
            ?: return FlushOutcome.AUTH_REQUIRED

        for (operation in outbox.pendingForAccount(accountId)) {
            // Phòng vệ lớp thứ hai, bên cạnh DAO filter.
            if (operation.accountId != accountId) {
                return FlushOutcome.NEEDS_ATTENTION
            }

            when (
                api.send(
                    accountId = accountId,
                    token = token,
                    operation = operation
                )
            ) {
                SyncApiResult.Confirmed -> {
                    outbox.ack(accountId, operation.operationId)
                }
                SyncApiResult.TransientError ->
                    return FlushOutcome.RETRY_LATER
                SyncApiResult.Unauthorized ->
                    return FlushOutcome.AUTH_REQUIRED
                SyncApiResult.Conflict ->
                    return FlushOutcome.NEEDS_ATTENTION
            }
        }
        return FlushOutcome.DONE
    }
}
~~~

**Không dùng token từ session đang hiện trên Compose** để gửi một operation A. Worker phải lấy credential **cho accountId của operation**, hoặc dừng lại nếu A không còn credential hợp lệ. Nếu sản phẩm chỉ hỗ trợ **một phiên hoạt động**, logout A có thể khiến work A chuyển sang AUTH_REQUIRED; nếu hỗ trợ nhiều phiên, mỗi account có token riêng nhưng vẫn không tráo token.

**Độ tin cậy của outbox:** Mẫu flush này là một khung minh họa. Production cần idempotency key, payload bất biến, timeout handling, retry/backoff, giới hạn batch, xử lý HTTP 429/5xx, auth refresh, xung đột phiên bản và transaction phù hợp khi ghi ACK. Mất response sau khi server commit không đồng nghĩa lệnh thất bại; giữ operationId để retry an toàn.

### 10.4. Test A không dùng token B và B không bị ACK nhầm

~~~kotlin
// Chèn trong một test runBlocking sau khi seed A và B.
val credentials = FakeAccountCredentials()
credentials.install(b.accountId, b.fakeToken)
// A đã logout: không còn token A.

val api = RecordingFakeSyncApi()
val flusher = AccountOutboxFlusher(
    db.outbox(), credentials, api
)

val result = flusher.flush(a.accountId)
check(result == FlushOutcome.AUTH_REQUIRED)
check(api.requests.isEmpty())
check(
    db.outbox().find(a.accountId, a.operationId)?.state ==
        "PENDING"
)
check(
    db.outbox().find(b.accountId, b.operationId)?.state ==
        "PENDING"
)
~~~

**Ca đối chứng:** Cài token A và B đúng vào fake credential store, chạy flush(A), kiểm tra fake API nhận **chỉ operation của A**, ACK của A và B vẫn PENDING. Sau đó chạy flush(B) và xác minh B được ACK; không dựa vào thứ tự chạy để sinh dữ liệu.

### 10.5. A logout, request A trả kết quả muộn

Có hai chính sách hợp lệ, tùy thiết kế:

1. **Single-active-account:** Khi logout A, dừng/tạm treo work A, xoá credential A theo policy. Response muộn của A phải không cập nhật **UI B**; nếu được ghi ACK A, nó phải có **receipt hợp lệ** và cập nhật đúng row thuộc A, không đụng B.
2. **Multi-account:** Work A có thể tiếp tục nếu auth của A vẫn hợp lệ và người dùng đã đồng ý; response của A chỉ tác động dữ liệu A. UI B không được dùng result A để hiển thị hoặc định quyền.

**Đừng đưa ra chính sách giả định “mọi work A luôn bị hủy khi logout”** nếu sản phẩm cần offline notes của A được giữ để login lại, hoặc có nhiều account được đăng nhập đồng thời. Fixture phải test **chính sách sản phẩm đã chọn**, không dùng một teardown xóa dữ liệu người dùng như giải pháp lười.

## 11. Fake retry: server commit rồi response bị mất

Một trong các nguồn rò trạng thái giữa test là **fake backend giữ receipt từ test trước**. Nếu fake singleton ghi nhớ operationId, ca sau có thể tưởng operation đã được xử lý rồi.

### 11.1. Fake server idempotency có state riêng mỗi test

~~~kotlin
package com.example.notebook.sync

import com.example.notebook.data.OutboxRow
import java.io.IOException

class CommitThenTimeoutFakeApi : AccountScopedSyncApi {
    private val committedKeys =
        mutableSetOf<Pair<String, String>>()

    var failResponseOnce = true
    var committedSideEffectCount = 0
        private set

    override suspend fun send(
        accountId: String,
        token: String,
        operation: OutboxRow
    ): SyncApiResult {
        if (
            accountId != operation.accountId ||
            token != "fake-test-token:" + accountId
        ) {
            return SyncApiResult.Unauthorized
        }

        val key = accountId to operation.operationId
        if (committedKeys.add(key)) {
            committedSideEffectCount++
        }
        if (failResponseOnce) {
            failResponseOnce = false
            throw IOException("Simulated lost response")
        }
        return SyncApiResult.Confirmed
    }
}
~~~

**Kịch bản:** Lượt 1 server fake commit, rồi ném IOException để giả lập response mất. Outbox local vẫn PENDING nếu flusher/Worker xử lý exception đúng. Lượt 2 gửi **cùng operationId, cùng snapshot**; fake chỉ tăng committedSideEffectCount một lần.

Ở production, backend phải lưu receipt/idempotency key đủ bền và xử lý concurrent requests, payload mismatch, TTL và quyền tenant. Fake này chỉ diễn giải **ý tưởng chống lệnh trùng**, không phải backend bảo mật production hay bằng chứng exactly-once trên mạng.

### 11.2. Test không cho state server giả rò sang test khác

Không tạo:

~~~kotlin
// SAI: singleton state dùng chung cả test suite.
object SharedFakeBackend {
    val receipts = mutableSetOf<String>()
}
~~~

Thay bằng **new CommitThenTimeoutFakeApi() trong mỗi fixture/test**. Khi chạy test độc lập, committedSideEffectCount phải bắt đầu bằng 0. Nếu cần fake server HTTP chạy chung giữa các job CI, phải namespace hóa path/tenant và reset đúng tài nguyên của từng run.

### 11.3. Test nhận đúng exception, không nuốt cancellation

Khi test retry, tránh:

~~~kotlin
// SAI:
try {
    api.send(accountId, token, operation)
} catch (error: Exception) {
    // Biến mọi lỗi thành retry, gồm cả cancellation/auth/conflict.
}
~~~

Một **CoroutineWorker** nên phân biệt IOException/timeout có thể retry, unauthorized cần login, conflict cần giải quyết, còn CancellationException phải được truyền tiếp. Không chỉ assert số lần gọi fake API; assert **outbox state**, **credential scope** và **ID/snapshot của operation** qua các lần gọi.

## 12. WorkManager fixture: lịch công việc cũng có account scope

WorkManager lưu lịch độc lập với ViewModel và không bị xóa chỉ vì một màn hình Compose rời foreground. Trong test tích hợp, WorkRequest của ca trước có thể còn trong cùng app process/test environment.

### 12.1. Unique work name và inputData phải được giới hạn

~~~text
Fixture case-001
  accountId = case-001:acct-A
  uniqueName = sync-outbox:case-001:acct-A
  inputData = { accountId: case-001:acct-A }

Fixture case-002
  accountId = case-002:acct-A
  uniqueName = sync-outbox:case-002:acct-A
  inputData = { accountId: case-002:acct-A }
~~~

**Không lấy unique work name là một hằng duy nhất cho cả tài khoản A/B** nếu thực hiện chúng độc lập; cũng không dùng tên work vô tình trùng giữa các test song song.

### 12.2. Scheduler contract có thể thay bằng fake

~~~kotlin
package com.example.notebook.sync

interface AccountSyncScheduler {
    fun requestSync(accountId: String)
}

data class ScheduledSync(
    val accountId: String,
    val uniqueWorkName: String
)

class RecordingAccountScheduler : AccountSyncScheduler {
    val scheduled = mutableListOf<ScheduledSync>()

    override fun requestSync(accountId: String) {
        scheduled += ScheduledSync(
            accountId = accountId,
            uniqueWorkName = "sync-outbox:" + accountId
        )
    }
}
~~~

Test thuần có thể kiểm tra:

~~~kotlin
val fixtures = AccountFixtureFactory("case-scheduler")
val a = fixtures.account("A")
val b = fixtures.account("B")
val scheduler = RecordingAccountScheduler()

scheduler.requestSync(a.accountId)
scheduler.requestSync(b.accountId)

check(scheduler.scheduled.size == 2)
check(scheduler.scheduled[0].accountId == a.accountId)
check(scheduler.scheduled[1].accountId == b.accountId)
check(
    scheduler.scheduled[0].uniqueWorkName !=
        scheduler.scheduled[1].uniqueWorkName
)
~~~

**Ý nghĩa:** Fake này kiểm tra quyết định **enqueue cho account nào**, không kiểm tra Doze, quotas, constraints hay WorkerFactory. Với phần lớn unit tests của Repository, fake scheduler là đủ và tránh tạo WorkManager thật gây rò lịch giữa test.

### 12.3. WorkManager production adapter minh họa

~~~kotlin
package com.example.notebook.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class WorkManagerAccountSyncScheduler(
    context: Context
) : AccountSyncScheduler {
    private val wm = WorkManager.getInstance(
        context.applicationContext
    )

    override fun requestSync(accountId: String) {
        val request = OneTimeWorkRequestBuilder<AccountOutboxWorker>()
            .setInputData(
                workDataOf("accountId" to accountId)
            )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30L,
                TimeUnit.SECONDS
            )
            .addTag("account-sync:" + accountId)
            .build()

        wm.enqueueUniqueWork(
            "sync-outbox:" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

**Vì sao KEEP trong ví dụ?** Để test một queue per account không tạo nhiều WorkRequest trùng khi enqueue gần nhau. Nhưng **KEEP có race missed wake-up** nếu Worker cũ đang RUNNING, đã quét thấy outbox rỗng, rồi một operation mới được commit trước khi work kết thúc. Production phải có **reconciliation/đánh thức bổ sung**, hoặc chọn chính sách xếp work có kiểm chứng như append/batching. Không coi KEEP là giải pháp bảo đảm mọi operation cuối cùng được gửi chỉ bằng một câu lệnh enqueue.

### 12.4. Worker chỉ nhận ID, không nhận token hiện tại

~~~kotlin
package com.example.notebook.sync

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject
import java.io.IOException
import kotlinx.coroutines.CancellationException

@HiltWorker
class AccountOutboxWorker @AssistedInject constructor(
    @Assisted context: Context,
    @Assisted params: WorkerParameters,
    private val flusher: AccountOutboxFlusher
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()

        return try {
            when (flusher.flush(accountId)) {
                FlushOutcome.DONE -> Result.success()
                FlushOutcome.RETRY_LATER -> Result.retry()
                FlushOutcome.AUTH_REQUIRED -> Result.failure()
                FlushOutcome.NEEDS_ATTENTION -> Result.failure()
            }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (network: IOException) {
            Result.retry()
        }
    }
}
~~~

**Dùng trong dự án thật cần cấu hình Hilt WorkerFactory**, WorkManager Configuration.Provider và dependency tương thích. Mã Worker nêu rõ trạng thái, nhưng chưa triển khai chính sách phân loại tất cả HTTP errors, quản lý phiên hết hạn hoặc tự khôi phục operation bị BLOCKED. **Result.failure() không có nghĩa xóa outbox**; khi cần đăng nhập lại, giữ operation để sau đó reconcile.

### 12.5. Test WorkManager thật có cô lập

Khi cần test constraints, lifecycle work và WorkerFactory, dùng thư viện **androidx.work:work-testing** và cơ chế **WorkManagerTestInitHelper/TestDriver** theo phiên bản:

1. Test manifest/configuration phải tránh việc **WorkManager production đã auto-initialize** rồi lại initialize test WorkManager trong cùng process.
2. Tạo database/session/fake API thuộc **một fixture run**; WorkerFactory phải nhận đúng dependency của fixture.
3. Enqueue WorkRequest gắn **accountId/unique name/tag riêng**.
4. Dùng TestDriver để đặt constraints được đáp ứng trong môi trường test; không chờ Wi-Fi thật thay đổi ngẫu nhiên.
5. Xác minh Worker A **không** dùng token B, outbox A ACK đúng và B không bị chạm.
6. Hủy/đợi kết thúc những work do fixture tạo; không dùng **cancelAllWork()** nếu còn test khác trong cùng process.
7. Test Doze, force-stop, reboot và quotas thực tế riêng trên thiết bị/emulator vì TestDriver không mô phỏng tất cả hành vi hệ điều hành.

**Cảnh báo:** WorkManager là singleton/application-scoped trong nhiều cấu hình. Không mặc định mỗi lần tạo một đối tượng scheduler fake hay gọi initializeTestWorkManager mới sẽ tạo ra **một WorkManager thật hoàn toàn riêng**. Với test chạy song song chung process, cấu hình khởi tạo/WorkManager DB chung có thể xung đột; nên phân tách process/test runner phù hợp hoặc làm phần lớn test bằng fake scheduler và chỉ chọn một số test tích hợp có cấu hình rõ.

### 12.6. Khi logout, cancel work đúng phạm vi

~~~text
Account A: work "sync-outbox:acct-A"
Account B: work "sync-outbox:acct-B"

Logout A (theo chính sách single-active-session):
  - thu hồi credential A
  - có thể cancel/tạm dừng riêng work của A
  - giữ outbox A nếu cần đăng nhập lại và đồng bộ sau
  - KHÔNG cancelAllWork() khiến cả B biến mất
~~~

Fixture test logout phải kiểm tra **lịch work, credential và dữ liệu Room**, không chỉ kiểm tra UI nút Đăng xuất. Trong chế độ nhiều tài khoản đang đăng nhập, có thể không hủy Worker A; điều bắt buộc là giữ ranh giới scope.

## 13. Những kho trạng thái khác cũng cần fixture riêng

### 13.1. DataStore / SharedPreferences

Một test thay theme, ngôn ngữ, lựa chọn **tự đồng bộ Wi-Fi** hoặc lastSelectedAccountId có thể ảnh hưởng test kế tiếp nếu cùng dùng preference file thật.

**Ưu tiên test logic với interface có fake:**

~~~kotlin
package com.example.notebook.settings

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class AccountSettings(
    val autoSync: Boolean = true,
    val showSensitiveTitles: Boolean = false
)

interface AccountSettingsStore {
    fun observe(accountId: String): StateFlow<AccountSettings>
    fun update(accountId: String, next: AccountSettings)
}

class FakeAccountSettingsStore : AccountSettingsStore {
    private val perAccount =
        mutableMapOf<String, MutableStateFlow<AccountSettings>>()

    private fun state(accountId: String) =
        perAccount.getOrPut(accountId) {
            MutableStateFlow(AccountSettings())
        }

    override fun observe(
        accountId: String
    ): StateFlow<AccountSettings> =
        state(accountId).asStateFlow()

    override fun update(
        accountId: String,
        next: AccountSettings
    ) {
        state(accountId).value = next
    }
}
~~~

Test:

~~~kotlin
val fixture = AccountFixtureFactory("case-settings")
val a = fixture.account("A")
val b = fixture.account("B")
val settings = FakeAccountSettingsStore()

settings.update(
    a.accountId,
    AccountSettings(autoSync = false)
)

check(!settings.observe(a.accountId).value.autoSync)
check(settings.observe(b.accountId).value.autoSync)
~~~

**Nếu kiểm thử DataStore thật:** Tạo **file preference riêng của mỗi ca test**, có CoroutineScope riêng, đóng/cancel scope sau test và dọn chính file fixture khi không còn DataStore instance đang sử dụng. Không dùng production delegate singleton hoặc gọi clear trên preference file người dùng.

**Tránh lỗi DataStore nhiều instance cho cùng file:** Nếu test đang giữ DataStore A và tạo thêm một instance DataStore B trỏ tới cùng file mà lifecycle còn chồng lấn, có thể gây lỗi consistency/exception. Vì thế tách tên file per-test và quản lý scope theo quyền sở hữu, không giải quyết bằng cách bắt exception rồi lờ đi.

### 13.2. Room cache và repository singleton

Nếu Repository dùng:

~~~kotlin
object GlobalNotesCache {
    val notesById = mutableMapOf<String, String>()
}
~~~

Key chỉ theo noteId sẽ trộn cùng noteId của A/B. Nếu cần cache chung, key phải có account scope:

~~~kotlin
data class ScopedNoteKey(
    val accountId: String,
    val noteId: String
)

val cache = mutableMapOf<ScopedNoteKey, String>()
~~~

Trong test, **tạo cache mới trong fixture** thay vì dọn một object global sau mỗi test. Cách ly bằng instance riêng còn giúp test chạy song song mà không giẫm chân nhau.

### 13.3. Notification và widget

Notification ID, group tag, PendingIntent requestCode và widget state cũng có thể rò qua test. Hai task của A/B không được vô tình dùng cùng ID/tag khi muốn tách riêng; bấm notification A khi B active phải kiểm tra account trước khi mở chi tiết.

Trong test, ghi lại ID/tag mà fixture tạo, chỉ hủy notification thuộc fixture. Không dùng NotificationManager.cancelAll() như cleanup mặc định trong môi trường có nhiều test cùng process, nhất là nếu có foreground service/test khác đang chạy.

### 13.4. Files, attachments và encrypted storage

Ảnh, file PDF, backup và key alias nếu không được namespace hóa có thể còn giữa các lần test. Nếu bài kiểm thử thật sự ghi file, dùng thư mục fixture dưới test-specific directory và chỉ xóa **thư mục do test tạo** khi đã đóng stream/FD.

Với Android Keystore, xóa key alias thật để “reset test” có thể làm dữ liệu người dùng không thể giải mã. Dùng alias **test-only unique**, tuyệt đối không trùng key production, và dọn đúng alias đó sau test nếu chính sách cho phép.

### 13.5. Network fake và MockWebServer

MockWebServer có thể mô phỏng request/response và ghi received requests. Dùng **new server per fixture/test** hoặc namespace rõ; đóng server sau khi các HTTP client/coroutines đã kết thúc. Không để request log của test A nằm trong queue assertion của test B.

Nếu dùng staging server chung cho CI, chỉ cleanup dữ liệu tạo bằng **run namespace**, không gọi endpoint xóa toàn bộ tenant test nếu có job khác đang chạy.

### 13.6. Đồng hồ và randomness

Các nguồn state ngầm khác là **clock, UUID, random seed, retry backoff và test dispatcher**. Tiêm Clock/IdGenerator vào Repository nếu kết quả cần assert ổn định. Một test không nên đòi timestamp đúng với wall-clock từng millisecond hoặc chờ mạng bằng Thread.sleep.

Không biến tất cả UUID production thành hằng số cố định chỉ để test; thay IdGenerator bằng fake xác định trong **test dependency graph** và giữ production generator ngẫu nhiên theo contract.

## 14. TestEnvironment sở hữu tài nguyên và teardown

Một cách tổ chức dễ bảo trì là tạo **một test environment per test**. Environment chịu trách nhiệm về DB, fake session, fake credentials, fake backend, scheduler và scope. Sau khi test xong, nó đóng mọi tài nguyên mà chính nó tạo.

### 14.1. Factory tạo environment

~~~kotlin
package com.example.notebook.testing

import android.content.Context
import androidx.room.Room
import com.example.notebook.data.NotebookFixtureDb
import com.example.notebook.session.FakeSessionStore
import com.example.notebook.sync.FakeAccountCredentials
import com.example.notebook.sync.RecordingAccountScheduler
import com.example.notebook.sync.RecordingFakeSyncApi
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancelAndJoin

class NotebookTestEnvironment private constructor(
    val namespace: String,
    val db: NotebookFixtureDb
) {
    val fixtureFactory = AccountFixtureFactory(namespace)
    val session = FakeSessionStore()
    val credentials = FakeAccountCredentials()
    val backend = RecordingFakeSyncApi()
    val scheduler = RecordingAccountScheduler()

    val scope = CoroutineScope(
        SupervisorJob() + Dispatchers.Default
    )

    companion object {
        fun create(
            context: Context,
            namespace: String
        ): NotebookTestEnvironment {
            val database = Room.inMemoryDatabaseBuilder(
                context.applicationContext,
                NotebookFixtureDb::class.java
            ).build()
            return NotebookTestEnvironment(namespace, database)
        }
    }

    suspend fun close() {
        try {
            // Các job test sở hữu phải kết thúc trước khi DB đóng.
            scope.coroutineContext[Job]?.cancelAndJoin()
        } finally {
            db.close()
        }
    }
}
~~~

**Giới hạn:** Environment không tự sở hữu toàn bộ WorkManager singleton, DataStore production hay server staging. Nếu ca test mở thêm resource (MockWebServer, camera, file hoặc permission launcher), cần đăng ký owner/cleanup tương ứng thay vì nghĩ rằng **db.close()** sẽ tự xử lý tất cả.

### 14.2. Setup/teardown trong JUnit

~~~kotlin
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import java.util.UUID
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Before
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookAccountFixtureExampleTest {
    private lateinit var environment: NotebookTestEnvironment

    @Before
    fun setUp() = runBlocking {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val namespace = "fixture-" + UUID.randomUUID().toString()
        environment = NotebookTestEnvironment.create(
            context, namespace
        )

        val a = environment.fixtureFactory.account("A")
        val b = environment.fixtureFactory.account("B")

        AccountFixtureSeeder(environment.db).seed(a, b)
        environment.credentials.install(a.accountId, a.fakeToken)
        environment.credentials.install(b.accountId, b.fakeToken)
    }

    @After
    fun tearDown() = runBlocking {
        if (::environment.isInitialized) {
            environment.close()
        }
    }
}
~~~

Đây là **khung lifecycle fixture**; bạn sẽ thêm các phương thức **@Test** tương ứng với điều kiện muốn kiểm tra. Không cần giả lập file hoặc account thật trên máy để chạy ví dụ Room in-memory.

**Vì sao dùng UUID ở namespace?** Dữ liệu A/B **xác định trong chính test**; UUID giúp các lần chạy song song trên staging/WorkManager không va ID khi tái sử dụng runner. Nếu muốn reproduce một lỗi CI, ghi **run namespace/seed phi bí mật** vào báo cáo test, không ghi token. Trong một test Room thuần tạo DB mới, namespace cố định theo tên test cũng đủ.

### 14.3. Thứ tự dọn dẹp để không tạo race

~~~text
Test kết thúc / exception xảy ra
             │
             ▼
Ngăn tạo công việc mới
             │
             ▼
Cancel và join mọi coroutine/observer do fixture sở hữu
             │
             ▼
Cancel/đợi task WorkManager do fixture tạo (nếu có)
             │
             ▼
Đóng HTTP client/server, stream, file và DataStore test
             │
             ▼
Đóng Room database
             │
             ▼
Xóa đúng file/key/notification ID của fixture (nếu được tạo)
             │
             ▼
Không còn resource thuộc test
~~~

Thứ tự thực tế tùy cấu trúc ownership: ví dụ Worker đang dùng DB thì phải dừng Worker **trước khi** đóng DB. **Junit @After vẫn chạy khi assertion ném lỗi** trong các điều kiện thông thường, nhưng không có cách cleanup ứng dụng nào bảo đảm được thực hiện nếu chính test process bị hệ điều hành kill bất ngờ. Với resource staging, dùng TTL và job cleanup an toàn theo namespace.

### 14.4. Fixture phải ngăn callback cũ làm bẩn test kế tiếp

Một fake HTTP server và callback có thể còn đang gửi sự kiện dù test đã assert pass. Nếu đóng Room trước khi callback bị hủy, callback có thể ném SQLiteException ở test tiếp theo hoặc cập nhật một singleton cũ.

Đừng chỉ viết:

~~~kotlin
@After
fun tearDown() {
    database.close()
}
~~~

trong khi còn job sống. Quản lý **job ownership** bằng test scope, cancel/join, close resource theo thứ tự và timeout khi có job không chịu hủy. Những kết nối ngoại vi/camera/receiver được tạo trong test cũng phải dọn tương ứng.

## 15. CI song song, thứ tự chạy và khả năng tái lập

### 15.1. Chạy từng ca độc lập với nhau

Một test tốt phải cho **cùng kết quả logic** khi:

- Chạy một mình từ IDE.
- Chạy toàn bộ test class.
- Chạy test class theo thứ tự khác.
- Chạy với CI shard/worker khác sau khi dữ liệu đã được namespace hóa.
- Chạy lại cùng fake seed.

Nếu test chỉ PASS khi chạy sau một test login A, đó là **dấu hiệu fixture thiếu setup**, không phải lý do phải thêm annotation ép thứ tự.

### 15.2. Tránh tài nguyên global khi chạy song song

| Tài nguyên | Nguy cơ khi hai test chạy đồng thời | Giải pháp |
| --- | --- | --- |
| SQLite file test cố định | Hai test cùng ghi/xóa file. | DB in-memory per test hoặc file unique theo namespace. |
| WorkManager singleton | Lịch, tags/unique work và initializer có thể xung đột. | Fake scheduler cho unit, test environment/process phù hợp cho integration. |
| SharedPreferences/DataStore file | Test B đọc cấu hình A. | Per-test file hoặc fake settings store. |
| MockWebServer dùng chung | Request queue lẫn lộn. | Server per-test hoặc request namespace + cleanup. |
| Staging tenant cố định | Job A xóa dữ liệu job B. | Tenant/account per run; cleanup chỉ trong phạm vi sở hữu. |
| Static MutableMap | Test B nhìn cache của A. | Instance per-test, key có account scope. |
| Clock/random global | Kết quả thay đổi theo thời gian/seed khác. | TestClock/IdGenerator riêng cho mỗi fixture. |
| Notification ID 1 | Test này xóa notification test khác. | ID/tag riêng trong test; cleanup theo owner. |

**Không giả định đổi tên test file hoặc tăng timeout** sẽ sửa lỗi race thật. Phải phân vùng **state và owner**.

### 15.3. Dùng test names có nghĩa nhưng không tiết lộ dữ liệu

Nên đặt tên như:

~~~text
whenAccountBActive_notesFromANeverRendered
ackOfAWithBAccount_doesNotChangeAnyOperation
logoutA_doesNotSendItsPendingWorkWithTokenB
recreatingFixture_doesNotReuseOldRequests
lateResponseFromOldGeneration_isIgnored
~~~

Tên test diễn đạt **bất biến**, không dùng email/ID thật của người dùng. Nếu báo cáo CI cần namespace, dùng mã run vô danh do test runner tạo.

### 15.4. Test hermetic và test integration không giống nhau

- **Hermetic test:** không gọi network thật, không phụ thuộc account ngoài, fake clock/UUID/scheduler, database test riêng. Tốc độ nhanh, phát hiện logic sai rõ ràng.
- **Instrumented Android test:** vẫn có tác động của OS, lifecycle, permissions, IPC và WorkManager singleton; cần cấu hình/tài nguyên đúng.
- **End-to-end test:** dùng staging backend, xác thực thật, database server và nhiều thiết bị; có thể chịu độ trễ ngoài, cần seeding/cleanup và policy dữ liệu bảo mật riêng.

Không cố biến mọi bài test thành E2E hoặc mọi bug thành fake test. **Chiến lược tốt là kết hợp những tầng khác nhau**, mỗi tầng có scope kiểm chứng rõ.

## 16. Bất biến chống rò: assert cái không được phép xảy ra

Một ca chỉ assert **A nhận note A** là chưa đủ. Phải assert **B không bị thay đổi**, **request không dùng token B cho A**, và **không còn tài nguyên của ca trước**.

### 16.1. Chốt trạng thái đối chứng

~~~kotlin
// Trong test Room instrumented sau khi seed A và B:
val bBefore = db.notes().find(b.accountId, b.noteId)
val bOutboxBefore =
    db.outbox().find(b.accountId, b.operationId)

// Thực hiện hành động chỉ thuộc A:
db.notes().rename(
    a.accountId,
    a.noteId,
    "Tiêu đề A đã sửa"
)

// Hệ quả đúng: B giữ nguyên.
val bAfter = db.notes().find(b.accountId, b.noteId)
val bOutboxAfter =
    db.outbox().find(b.accountId, b.operationId)

check(bBefore == bAfter)
check(bOutboxBefore == bOutboxAfter)
~~~

**Nếu assert duy nhất “A.title đã đổi”**, test vẫn có thể pass khi một câu UPDATE sai làm đổi cả A và B. So sánh snapshot đối chứng là cách hữu ích để phát hiện tác động phụ.

### 16.2. Assertions cho UI

Sau khi chuyển A → B, kiểm tra:

1. State lập tức thuộc **Loading(B)** hoặc SignedOut theo policy, không giữ Ready(A).
2. Ghi chú ở Ready(B) đều có accountId = B và nội dung B.
3. Callback A đến muộn không làm state về Ready(A).
4. Khi chuyển B → A, generation mới được ghi nhận, không dùng response từ generation A cũ.
5. Nếu B không có note, UI hiện **Empty(B)** hoặc Ready(B, emptyList), không hiển thị note A như dữ liệu thay thế.

### 16.3. Assertions cho Worker/API

Với một operation thuộc A:

~~~text
workData.accountId = A
outbox.accountId = A
credential.accountId = A
HTTP target tenant/account = A
HTTP idempotency key = operation A
local ACK update WHERE accountId = A AND operationId = op-A
~~~

Nếu một phần thuộc B, phải **dừng hoặc từ chối** thay vì âm thầm tiếp tục. Với công việc A mà credential A hết hạn, chưa được phép lấy token B chỉ vì B là tài khoản đang mở màn hình.

### 16.4. Bằng chứng teardown

Tại cuối test có thể kiểm tra:

- Các job do fixture sở hữu đã cancel/join.
- File/socket/server được đóng.
- WorkRequest của fixture đã terminal hoặc được cancel theo quy trình test.
- DB đã đóng và không còn collector dùng DB.
- Fake API request list **không** được mang sang test kế tiếp.
- Không có static singleton session/token hoặc mutable state rò giữa test cases.

Không cần tạo một test đọc database đã đóng để chứng minh teardown; thay vào đó dùng lifecycle assertions/counters, kiểm tra các owner và đảm bảo test kế tiếp có environment mới.

## 17. Ma trận kiểm thử theo tài khoản

Mỗi ca dưới đây bắt đầu từ **một fixture riêng**. Khi đề nêu A/B, dữ liệu A/B trong **ca đó** được seed cùng nhau; **không cộng dồn kết quả** giữa các ca hoặc giả định trạng thái từ ca trước vẫn tồn tại.

### 17.1. Room và dữ liệu cục bộ

| Ca | Setup và thao tác | Kết quả cần chứng minh |
| --- | --- | --- |
| 01 | Seed A và B có cùng noteId. | Truy vấn A trả A, truy vấn B trả B. |
| 02 | Chỉ seed A, query noteId đó dưới account B. | B không thấy note A. |
| 03 | Seed A/B, sửa title A. | Title A đổi, title B nguyên. |
| 04 | Seed A/B, cố UPDATE bằng account B và operation A. | 0 row bị cập nhật. |
| 05 | Seed A/B, xóa local note của A. | Không xóa note B có cùng noteId. |
| 06 | Seed A/B, kiểm tra FK outbox. | Outbox của A tham chiếu đúng note A, không trỏ note B. |
| 07 | Seed A/B, outbox B insert lỗi giữa transaction. | Cả transaction seed rollback; không còn nửa fixture. |
| 08 | Seed A/B, chạy ACK A. | Outbox A ACKED, B vẫn PENDING. |
| 09 | Seed A/B, chạy ACK A với account B. | Không ACK nhầm A hay B. |
| 10 | Thêm note A không thuộc B, query list B. | List B không có note A, kể cả khi UI chưa lọc. |

### 17.2. Phiên đăng nhập, ViewModel và Compose

| Ca | Setup và thao tác | Kết quả cần chứng minh |
| --- | --- | --- |
| 11 | Fake session chưa đăng nhập. | UI SignedOut, không hiển thị cached notes. |
| 12 | Login A, fake reader phát A. | Ready(A), không có body B. |
| 13 | A → B, Flow B trả chậm. | Loading(B) hoặc state B an toàn, không giữ Ready(A). |
| 14 | A → B, callback A về muộn. | Không làm UI B quay về Ready(A). |
| 15 | A → B → A. | Generation A mới khác generation A cũ. |
| 16 | A logout trong khi màn chi tiết còn mở. | Không tiếp tục hiển thị note riêng A khi không được phép. |
| 17 | B không có ghi chú. | Empty/Ready(B, emptyList), không dùng A làm placeholder. |
| 18 | Compose recompose sau session switch. | Không tự tạo note, HTTP request hoặc subscription ngoài ý muốn. |
| 19 | Hủy UI collector. | Job đã dừng, không còn observer rò sang test sau. |
| 20 | ViewModel được tạo lại với fixture mới. | Không tái sử dụng StateFlow/session fake của instance cũ. |

### 17.3. WorkManager, HTTP và outbox

| Ca | Setup và thao tác | Kết quả cần chứng minh |
| --- | --- | --- |
| 21 | Scheduler ghi nhận work của A và B. | Unique name/tag chứa scope đúng, không trùng. |
| 22 | Worker A khởi chạy khi chỉ B còn token. | AUTH_REQUIRED; không gửi bằng token B. |
| 23 | A/B đều có token, flush A. | Fake API chỉ nhận operations A. |
| 24 | Flush A thành công, B chưa sync. | A ACK, B PENDING. |
| 25 | Fake server timeout sau khi commit A. | Outbox A PENDING để retry đúng operation. |
| 26 | Retry cùng A operationId/snapshot. | Server fake chỉ thực hiện side effect một lần. |
| 27 | Server fake trả 401 cho A. | Không dùng B token và không xóa operation A. |
| 28 | Server fake trả 409 cho A. | A cần giải quyết conflict; B không bị block giả. |
| 29 | Room commit A xong nhưng scheduler lỗi. | Note/outbox A còn; lần reconcile enqueue lại. |
| 30 | A logout trong lúc work A chờ constraints. | Work A xử lý theo account policy, không lấy B session. |
| 31 | B sign in giữa lúc response A tới. | ACK chỉ thuộc A theo policy, UI B không bị ghi đè. |
| 32 | Reboot/process death rồi restore work. | Operation ID/account scope không thay đổi qua lượt chạy lại. |

### 17.4. State ngoài Room và tính độc lập test

| Ca | Setup và thao tác | Kết quả cần chứng minh |
| --- | --- | --- |
| 33 | Settings A autoSync=false, B mặc định true. | B không kế thừa preference A. |
| 34 | Cache có hai ScopedNoteKey cùng noteId. | Tra cứu A/B trả giá trị riêng. |
| 35 | Dùng hai MockWebServer/test instances. | Request history không lẫn lộn. |
| 36 | Chạy test X một mình và sau test Y. | Kết quả và expected state như nhau. |
| 37 | Hai CI shards dùng namespace khác nhau. | Không đụng ID/file/tenant backend. |
| 38 | Teardown khi assertion ném lỗi. | Những resource đã tạo vẫn được đóng theo owner. |
| 39 | Dùng DataStore file riêng, hủy scope rồi dọn. | Ca tiếp theo bắt đầu với settings mặc định của nó. |
| 40 | Notification của A và B có ID khác. | Cleanup A không xóa notification của B. |
| 41 | WorkManager test process đã khởi tạo production. | Không initialize test WorkManager đè một instance đang chạy. |
| 42 | Fake clock/UUID khác ở hai ca. | Ca sau không phụ thuộc state random/clock của ca trước. |

### 17.5. Phân chia công cụ kiểm thử

| Loại ca | Công cụ chính | Giới hạn |
| --- | --- | --- |
| FixtureFactory, FakeSession, fake API/scheduler | JUnit JVM, kotlinx-coroutines-test. | Không kiểm tra Android runtime/SQLite thật. |
| Room DAO/transaction/Flow | AndroidJUnit4 + Room in-memory. | Không chứng minh phân quyền backend. |
| ViewModel và StateFlow | JUnit JVM + fake reader + TestDispatcher. | Không kiểm tra toàn bộ Compose navigation. |
| Compose login/logout và rò dữ liệu | Compose UI test với repository/session fake. | Có thể không phát hiện server auth sai. |
| WorkManager và constraints | WorkManager test APIs, test WorkerFactory. | Không mô phỏng đầy đủ Doze/quota/force-stop. |
| API authorization giữa A/B | Staging integration/security tests. | Cần account thử nghiệm, namespace/cleanup. |
| Reboot, process kill, DataStore/file/Keystore | Instrumented và device/system tests. | Cần kiểm tra thiết bị/API level thực tế. |

**Bài kiểm thử chỉ đạt yêu cầu khi có expected state ở ít nhất những tầng thực sự liên quan**: Room, session, WorkInfo/scheduler, fake API và UI. “App không crash” là tiêu chí cần nhưng không đủ.

## 18. Những sai lầm phổ biến khi tạo fixture đa tài khoản

### Lỗi 1 — Chỉ dùng một account fixture cho mọi test

Test không có đối chứng nên không thể phát hiện cross-account leak. **Sửa:** tạo A/B với dữ liệu khác nhau và ít nhất một noteId trùng có chủ đích.

### Lỗi 2 — Mỗi tài khoản đều có noteId ngẫu nhiên hoàn toàn khác

Query thiếu accountId vẫn có thể vô tình trả đúng note vì ID không đụng nhau. **Sửa:** dùng noteId trùng giữa A/B trong test boundary, kết hợp unique operationId.

### Lỗi 3 — DAO lọc noteId nhưng không lọc accountId

Đọc/sửa/xóa note có thể ảnh hưởng người khác. **Sửa:** composite primary key và WHERE accountId + noteId; test thay đổi của A không ảnh hưởng B.

### Lỗi 4 — Chỉ lọc account trong Compose

Repository có thể đã đưa dữ liệu B vào bộ nhớ A trước khi màn hình lọc. **Sửa:** kiểm tra account ở DAO/repository/backend; Compose chỉ trình bày dữ liệu đã được cấp quyền.

### Lỗi 5 — Test đăng nhập B nhưng giữ StateFlow Ready(A)

Màn hình có thể lộ title/body A cho B trong lúc chờ Flow. **Sửa:** emit Loading(B)/SignedOut ngay, hủy Flow A bằng flatMapLatest và xác minh chuỗi state.

### Lỗi 6 — Chỉ kiểm tra trạng thái UI cuối cùng

Test pass dù Ready(A) xuất hiện vài frame sau switch. **Sửa:** ghi lại emission/khung hiển thị tại thời điểm chuyển phiên, assert không có trạng thái sai account.

### Lỗi 7 — Dùng một MutableStateFlow session singleton cho toàn suite

Test sau bắt đầu với tài khoản của test trước. **Sửa:** new FakeSessionStore per-test; thiết kế test graph độc lập.

### Lỗi 8 — Lấy token đang mở màn hình để gửi mọi operation

Worker A sau logout có thể gửi bằng token B. **Sửa:** credential provider theo accountId của operation, thiếu token A thì AUTH_REQUIRED; không tự đổi token.

### Lỗi 9 — Fake backend luôn Confirmed

Không kiểm tra được 401/403, conflict, account mismatch hay retry. **Sửa:** fake kiểm tra scope, cho trả failure và mô phỏng timeout sau commit.

### Lỗi 10 — Dùng token production trong fixture

Rò secret vào repository, test logs hoặc báo cáo. **Sửa:** fake token/identity test và credential staging riêng, không hardcode secret thật.

### Lỗi 11 — Outbox operation ID thay đổi khi Worker retry

Server có thể thực hiện lệnh trùng. **Sửa:** tạo ID lúc local commit, giữ payload snapshot bất biến và kiểm tra idempotency.

### Lỗi 12 — ACK theo operationId nhưng bỏ accountId

Nếu ID bị đoán/collision hoặc query sai, cập nhật nhầm row. **Sửa:** WHERE accountId + operationId và kiểm tra 0/1 rows.

### Lỗi 13 — Dùng một unique WorkManager name cho mọi tài khoản

Work A có thể bị B thay thế hoặc chain trộn. **Sửa:** name/tag có account scope; test song song có namespace riêng.

### Lỗi 14 — Gọi cancelAllWork trong @After

Có thể hủy cả work của ca khác chạy song song. **Sửa:** lưu work IDs/tags do fixture sở hữu, cancel/đợi đúng phạm vi; với test dùng chung WorkManager cần isolation process.

### Lỗi 15 — Cho rằng Room in-memory xử lý mọi state rò

Token cache, DataStore, WorkManager và fake API vẫn có thể còn. **Sửa:** môi trường test sở hữu tất cả dependency và cleanup theo lớp.

### Lỗi 16 — Tái sử dụng file DataStore production trong test

Test có thể thay preference thật của ứng dụng. **Sửa:** file riêng per-test hoặc fake interface; không dùng singleton delegate production.

### Lỗi 17 — MockWebServer/request queue dùng chung giữa ca thử

Test B đọc request do test A gửi. **Sửa:** server mới per-test, hoặc namespace/account và reset đúng owner.

### Lỗi 18 — Dùng static MutableMap keyed chỉ bởi noteId

Cache A/B trùng noteId gây trộn body. **Sửa:** ScopedNoteKey(accountId, noteId) và cache instance per fixture.

### Lỗi 19 — Dùng Thread.sleep để chờ WorkManager/Flow

Flaky do lịch hệ thống, máy CI chậm/nhanh. **Sửa:** kotlinx-coroutines-test virtual time, WorkManager TestDriver hoặc condition assertion có timeout rõ.

### Lỗi 20 — Không reset Dispatchers.Main sau test JVM

Test tiếp theo dùng dispatcher của ca trước, làm kết quả bất ổn. **Sửa:** setMain/resetMain trong rule/try-finally, hủy collector trước teardown.

### Lỗi 21 — Đóng Room trước khi dừng coroutine/Worker

Callback đến muộn chạm database đã đóng. **Sửa:** cancel/join job, stop work, đóng resource, cuối cùng mới đóng DB.

### Lỗi 22 — Xóa toàn bộ tenant staging để cleanup

Có thể xóa dữ liệu của job CI khác. **Sửa:** chạy với run namespace và cleanup chỉ records của run; có TTL dự phòng.

### Lỗi 23 — Ép test phụ thuộc thứ tự chạy

Test02 chỉ PASS nếu Test01 vừa login A. **Sửa:** self-contained fixture tại @Before/within test, chạy độc lập với thứ tự bất kỳ.

### Lỗi 24 — Chỉ assert A đúng, không assert B không bị thay đổi

UPDATE thiếu WHERE có thể làm cả A/B đổi cùng lúc. **Sửa:** chụp snapshot B trước/sau thao tác A và test negative paths.

### Lỗi 25 — Test fake pass rồi kết luận backend phân quyền đúng

Fake client không có vai trò xác thực JWT/tenant membership thật. **Sửa:** thêm integration/security test dùng identity staging thật và assert HTTP 403/404 theo hợp đồng.

### Lỗi 26 — Hủy Worker sau logout rồi xóa luôn outbox chưa sync

Dữ liệu ngoại tuyến của người dùng có thể mất. **Sửa:** tách cancel execution khỏi xóa dữ liệu, giữ outbox theo retention/logout policy.

### Lỗi 27 — Notification/PendingIntent mở note A khi B active

Notification là đường vào UI, không phải authorization. **Sửa:** route kiểm tra session/account, không mở dữ liệu thuộc tài khoản khác.

### Lỗi 28 — Không cô lập key alias/file tạm ở test bảo mật

Test có thể làm mất dữ liệu mã hóa thật. **Sửa:** dùng alias/directory test-only unique, dọn đúng tài nguyên do fixture tạo.

### Lỗi 29 — Kiểm tra A → B nhưng không kiểm tra A → B → A

Callback từ phiên A cũ có cùng accountId với phiên A mới, dễ lọt qua check accountId. **Sửa:** session generation và test sự kiện lỗi thời.

### Lỗi 30 — Một test vừa tạo dữ liệu qua UI vừa kiểm tra Room, network, WorkManager, notification

Khi fail khó biết nguyên nhân, teardown phức tạp. **Sửa:** chia unit/DAO/Worker/UI/integration tests, chỉ giữ một số E2E có độ bao phủ cần thiết.

## 19. Bài tập thực hành

**Quy tắc chung:** Mỗi bài là **một fixture độc lập**; nếu đề không nói khác, dùng hai account A/B có cùng **noteId = shared-note-1**, nhưng accountId và operationId khác nhau. Khi chạy song song, thêm namespace theo test run. Không cộng dồn số lượng note, WorkRequest hay request HTTP giữa các bài.

### Bài 1 — Thiết kế AccountFixture cho hai tài khoản

Tạo fixture cho:

~~~text
Namespace: case-001
Account A: accountId=case-001:acct-A
           noteId=shared-note-1
           body="Nội dung riêng A"
Account B: accountId=case-001:acct-B
           noteId=shared-note-1
           body="Nội dung riêng B"
~~~

Chọn operationId, token giả và các trường bắt buộc để seed Room. Giải thích vì sao **noteId cố ý trùng**, nhưng accountId và operationId phải không va chạm. Fixture nào thuộc test và fixture nào thuộc sản phẩm?

### Bài 2 — Sửa DAO thiếu điều kiện account

Một nhóm viết:

~~~sql
SELECT * FROM notes WHERE noteId = :noteId;
UPDATE notes SET title = :title WHERE noteId = :noteId;
DELETE FROM notes WHERE noteId = :noteId;
~~~

Hãy viết lại các truy vấn có account scope. Thiết kế test sao cho ba truy vấn sai trên chắc chắn có khả năng bị phát hiện, thay vì chỉ test với một account.

### Bài 3 — Sửa A không được sửa B

Seed A và B cùng noteId, tiêu đề A **“A trước”**, B **“B trước”**. Gọi rename(A, shared-note-1, “A sau”).

Nêu **tất cả assertions** cần có cho A và B. Nếu chỉ assert A.title = “A sau”, bug nào vẫn lọt?

### Bài 4 — Chỉ seed A, kiểm tra B

Một test không tạo B nhưng đăng nhập B rồi gọi find(B, shared-note-1).

Kết quả phải là gì? Tại sao test này cần tồn tại **bên cạnh** test seed cả A/B? Vì sao không được hiển thị A như empty-state placeholder của B?

### Bài 5 — Fake session A → B → A

Cho ba sự kiện:

~~~text
S1: signIn(A), generation=1
S2: signIn(B), generation=2
S3: signIn(A), generation=3
~~~

Một callback HTTP/Flow được tạo ở S1 về sau S3. Nếu chỉ so accountId, điều gì có thể xảy ra? Hãy đề xuất cơ chế generation và điều kiện bỏ sự kiện lỗi thời.

### Bài 6 — UI trong lúc chờ dữ liệu B

ViewModel đã hiển thị Ready(A, [Note A]). Người dùng đổi sang B, query Room/Flow B chưa trả kết quả.

UI nên chuyển sang state nào? Viết pseudocode dùng **flatMapLatest + Loading(B)** và một test kiểm tra **chuỗi emission**, không chỉ state cuối.

### Bài 7 — ACK sai tài khoản

Outbox có:

~~~text
op-A-create-1 | account A | PENDING
op-B-create-1 | account B | PENDING
~~~

Một callback nhận ACK của op-A nhưng repository truyền account B vào DAO. Kết quả câu UPDATE đúng phải là bao nhiêu row? Viết assertions bảo đảm cả A và B không bị đổi sai.

### Bài 8 — Token của B được đưa cho Worker A

Worker có input accountId = A; user logout A và login B. CredentialProvider chỉ còn token B.

Worker phải làm gì? Có được gọi API A bằng token B không? Room outbox A/B phải giữ trạng thái gì? Nêu hai chính sách hợp lệ cho ứng dụng single-active-account và multi-account.

### Bài 9 — Fake backend đã commit nhưng response timeout

Worker gửi op-A-create-1. Fake server commit, rồi ném IOException. Lượt retry gửi lại operation đã lưu.

Hãy xác định ID và payload của lượt retry; số side effect ở server fake kỳ vọng là bao nhiêu sau hai lượt? Cần gì ở backend thật để bảo đảm thuộc tính đó ngoài đời?

### Bài 10 — WorkManager tên trùng giữa A và B

Hai tài khoản gọi enqueueUniqueWork với tên **sync-all**.

Vì sao có thể gây tác động ngoài ý muốn? Viết quy tắc unique name/tag có account scope và run namespace cho integration tests. Khi logout A, vì sao không gọi cancelAllWork?

### Bài 11 — Race enqueue sau Room commit

~~~text
T0: Ghi Note A và Outbox A trong Room transaction.
T1: COMMIT thành công.
T2: Process chết trước khi WorkManager.enqueue().
~~~

Sau khi app được khởi chạy lại, những dữ liệu nào phải còn? Cơ chế nào phát hiện và enqueue lại? Có được tạo operationId mới cho cùng thao tác không?

### Bài 12 — Fixture setup lỗi nửa chừng

Seed A thành công, seed B lỗi vì operationId bị trùng.

So sánh hai cách: seed A và B bằng **hai transaction riêng** hoặc **một Room.withTransaction duy nhất**. Khi test bắt đầu, trạng thái nào ít gây nhầm lẫn hơn và vì sao?

### Bài 13 — SharedPreferences/DataStore rò giữa ca

Test01 đổi autoSync của A thành false. Test02 cần giá trị mặc định true nhưng vẫn thấy false.

Tìm nguồn rò. Hãy đề xuất một test dùng FakeAccountSettingsStore per-test và một integration test dùng file DataStore riêng per-test với teardown đúng.

### Bài 14 — Fake API singleton

Test01 dùng fake backend ghi receipt của op-A. Test02 dùng cùng fake singleton và tạo operationId trùng.

Test02 có thể gặp kết quả sai theo hướng nào? Hãy sửa cách tạo fake server và giải thích trường hợp nào cần thêm namespace/TTL dù fake đã được tạo mới.

### Bài 15 — Hai CI shards chạy cùng staging tenant

Shard X và Y đều tạo accountId=acct-A rồi mỗi shard chạy cleanup **DELETE /test-data/acct-A**.

Điều gì xảy ra khi X cleanup trước Y? Đề xuất cách tạo ID theo run namespace và cleanup chỉ dữ liệu được sở hữu, không hủy test khác.

### Bài 16 — Test teardown khi coroutine còn chạy

Một test dùng ViewModel.collect để nhận Room Flow rồi @After gọi db.close() ngay. Callback cũ tiếp tục chạy sau khi test kết thúc.

Những lỗi/flakiness nào có thể xảy ra? Hãy sắp xếp thứ tự **cancel/join, stop WorkManager, close HTTP/file/DataStore, db.close** và nêu giới hạn khi test process chết bất ngờ.

### Bài 17 — Static cache key bằng noteId

~~~kotlin
val notesCache = mutableMapOf<String, String>()
notesCache["shared-note-1"] = "Body của A"
notesCache["shared-note-1"] = "Body của B"
~~~

Vì sao Body A bị mất? Đề xuất scoped key và test kiểm tra đồng thời A/B. Nếu cache instance đã có account scope nhưng được chia sẻ giữa test cases, còn nguy cơ gì?

### Bài 18 — Chọn loại kiểm thử

Với các mục tiêu:

1. Kiểm tra AccountFixtureFactory tạo A/B đúng.
2. Kiểm tra composite primary key và transaction Room.
3. Kiểm tra ViewModel không lộ Ready(A) sau switch B.
4. Kiểm tra WorkManager network constraints.
5. Kiểm tra server thật từ chối token B khi gọi API A.
6. Kiểm tra reboot/process death và khôi phục outbox.

Hãy chọn **JVM/JUnit fake**, **Android instrumented**, **WorkManager testing** hoặc **staging E2E/security tests** và nêu giới hạn của mỗi loại.

### Bài 19 — Phân tích một bài test sai

~~~kotlin
// Pseudocode: nhiều sai lầm cố ý.
object SharedFixture {
    var accountId = "acct-A"
    val noteBodies = mutableMapOf<String, String>()
}

@Test
fun testSaveNote() {
    SharedFixture.noteBodies["note-1"] = "Body A"
    // Chỉ assert note-1 tồn tại.
}

@Test
fun testSwitchToB() {
    SharedFixture.accountId = "acct-B"
    // Không clear cache và không assert dữ liệu A biến mất.
}
~~~

Tìm ít nhất **sáu lỗi** về ownership, account scope, test order, assertions, data isolation và cleanup; viết lại chiến lược fixture thích hợp.

### Bài 20 — Viết kế hoạch kiểm thử hồi quy

Lập bảng ít nhất **12 ca** có đủ: A/B trùng noteId, đọc/sửa/xóa cross-account, ACK sai account, A → B → A, callback về muộn, logout khi Worker đang chạy, server commit rồi timeout, DataStore file riêng, test chạy song song, teardown khi exception và process death.

Mỗi ca cần ghi **setup fixture**, hành động, **expected state ở Room/session/scheduler/API/UI** và loại test cần chạy. Không chỉ dùng tiêu chí “PASS nếu không crash”.

## 20. Gợi ý tự đối chiếu

- **Bài 1:** Account A/B có accountId khác nhau nhưng cùng noteId để phát hiện DAO query thiếu account. OperationId nên chứa namespace + account + hành động để không collision; fakeToken có thể là chuỗi chỉ dành cho test, không phải secret thật. Tạo AccountFixture bằng factory thuộc một test environment, không đặt dữ liệu cố định vào database production.

- **Bài 2:** SELECT/UPDATE/DELETE đều phải có điều kiện **accountId = :accountId AND noteId = :noteId**. Seed A/B cùng noteId, sửa/xóa A rồi assert B còn nguyên. Nếu chỉ seed A với noteId duy nhất, query thiếu account có thể vẫn pass và che lỗi.

- **Bài 3:** Assert rename trả 1 row, title A là “A sau”, body/revision A theo contract; assert title/body/revision của B giữ nguyên và outbox B không bị chạm. Chỉ assert A đúng có thể bỏ qua một câu UPDATE đã sửa **cả A và B**.

- **Bài 4:** Query B phải trả null/list rỗng, không được fallback sang A. Test chỉ seed A chứng minh **non-owner cannot read**; test seed cả A/B chứng minh **composite key không bị trùng và A/B cùng tồn tại độc lập**. UI B không được dùng data của A như placeholder vì dữ liệu chưa được phép.

- **Bài 5:** Generation S3 phải khác S1 dù accountId cùng A. Callback mang generation=1 cần bị từ chối nếu session hiện tại generation=3, trừ khi nó là một thao tác account-scoped đã được thiết kế nhận/đối soát không phụ thuộc phiên UI. Không dùng chỉ accountId để cấp quyền render kết quả cũ.

- **Bài 6:** Ngay khi session B được công bố, phát Loading(B) và hủy observe(A) qua flatMapLatest; sau đó mới Ready(B). Dùng collector/Turbine ghi state trong lúc chuyển, assert **không có Ready(A)** sau thời điểm switch B, không chỉ assert state cuối Ready(B).

- **Bài 7:** UPDATE account B + operation A phải đổi **0 row**. A và B vẫn PENDING; sau ACK account A + operation A thì **chỉ A thành ACKED**, B vẫn PENDING. Không dùng ACK response như một lệnh DELETE toàn bộ outbox.

- **Bài 8:** Khi chỉ còn token B, Worker A trả AUTH_REQUIRED/defer theo policy, không gửi HTTP bằng B token, giữ outbox A. Single-active-account có thể dừng work A tới lúc A đăng nhập lại; multi-account có thể tiếp tục A nếu credential A vẫn còn và policy cho phép. Cả hai đều cần account scope đúng.

- **Bài 9:** Retry **cùng operationId op-A-create-1** và **cùng payload snapshot**, không tạo ý định mới. Fake sideEffectCount kỳ vọng = **1** sau hai lượt (lần đầu commit nhưng mất response). Server production cần durable idempotency receipt, phân phạm vi account/tenant, payload fingerprint và xử lý concurrent requests.

- **Bài 10:** Dùng một unique name **sync-all** khiến A/B có thể giữ/thay thế/append cùng chuỗi WorkManager không đúng phạm vi. Đặt **sync-outbox:{accountId}**, với accountId chứa namespace test; tag bổ sung để truy vấn/cleanup. Hủy riêng work A nếu chính sách yêu cầu, không cancelAllWork vì B hoặc test khác còn việc.

- **Bài 11:** Note A và outbox operation A vẫn tồn tại sau Room commit; chỉ lịch WorkManager có thể thiếu. Khi app/Worker có cơ hội khởi chạy lại, reconciler đọc PENDING rồi enqueue. **Không tạo operationId mới** cho cùng snapshot, vì backend có thể đã xử lý ý định trước đó.

- **Bài 12:** Hai transaction có thể để A tồn tại dù B seed fail, khiến fixture nửa vời. Một **Room.withTransaction** cho cả A/B rollback toàn bộ nếu bất kỳ insert lỗi, giúp test bắt đầu từ trạng thái rõ hoặc fail setup.

- **Bài 13:** Test01/02 dùng cùng preference file hoặc singleton settings khiến autoSync=false rò sang test sau. Với fake, tạo **new FakeAccountSettingsStore() per-test** và assert A=false, B=true. Với DataStore thật, cấp tên file/scope riêng, dừng scope rồi cleanup đúng file test, không dùng production settings.

- **Bài 14:** Fake receipt singleton có thể khiến test02 thấy “đã xử lý” dù chưa gửi, hoặc test phụ thuộc thứ tự. Tạo **new fake API per-test**; nếu dùng staging server chung, cần namespace/account/key unique, cleanup thuộc run và TTL cho trường hợp process chết.

- **Bài 15:** Khi shard X xóa cùng acct-A, shard Y mất fixture giữa test, tạo lỗi ngẫu nhiên. Sinh **ciRunId:acct-A**, **ciRunId:acct-B** riêng cho mỗi shard, cleanup có owner/namespace; không xóa toàn tenant test dùng chung.

- **Bài 16:** Callback có thể dùng DB đã đóng, exception rò sang test sau hoặc WorkManager ghi dữ liệu ngoài ý muốn. Dừng tạo work, cancel/join collectors, dừng work của fixture, đóng network/file/DataStore theo ownership, cuối cùng đóng DB. Process kill không bảo đảm teardown chạy, vì thế resource staging cần namespace/TTL bổ sung.

- **Bài 17:** Map key chỉ noteId, lần ghi B ghi đè A. Dùng key **ScopedNoteKey(accountId, noteId)** và instance cache mới per-test. Nếu cache có key đúng nhưng global giữa tests, state cũ vẫn rò và có thể làm test phụ thuộc thứ tự.

- **Bài 18:** FixtureFactory: JVM/JUnit. Composite Room và transaction: Android instrumented Room. ViewModel switch: JVM với fake reader/TestDispatcher, thêm Compose UI test nếu cần chứng minh rendering. WorkManager constraints: work-testing. Authorization backend: staging security test với account thử nghiệm thực. Reboot/process death: instrumented/system tests. Không loại nào thay hoàn toàn những loại còn lại.

- **Bài 19:** SharedFixture là singleton mutable; accountId không được xác thực; noteBodies key không có accountId; test phụ thuộc thứ tự; không seed B; không assert negative cross-account; không cleanup; không có data source/DAO fixture. Sửa bằng factory A/B, test environment mới mỗi test, scoped keys/DAO và teardown, assert cả A và B không bị ảnh hưởng ngoài scope.

- **Bài 20:** Chọn từ ma trận mục 17 ít nhất 12 ca, mô tả setup A/B rõ, expected state từng tầng và nơi kiểm thử. Ví dụ cross-account UPDATE phải assert số rows và snapshot B; late callback phải assert chuỗi state; Worker logout phải assert credential, request count và outbox; teardown phải chứng minh jobs đã ngừng và không đụng resource run khác.

**Tự chấm một bài:** Bài làm đúng không chỉ nêu “tạo fake”, mà phải trả lời **fake thuộc account nào, tồn tại bao lâu, ai reset nó, test nào bắt được dữ liệu vượt scope, và phần nào vẫn cần kiểm thử trên Android/backend thật**.

## 21. Checklist trước khi đưa fixture vào bộ kiểm thử

### Phạm vi và dữ liệu

- [ ] Mỗi ca có namespace/run ID phù hợp, không dùng credential hoặc account production.
- [ ] Có fixture A/B **cố ý trùng noteId** để lộ lỗi thiếu lọc account.
- [ ] AccountId và operationId khác nhau đúng quy ước; payload/body phân biệt rõ A/B.
- [ ] Không có phụ thuộc ngầm vào dữ liệu của test chạy trước.
- [ ] Có seed validation để phát hiện fixture sai trước khi assert nghiệp vụ.
- [ ] Seed các bảng liên quan trong một transaction khi cần trạng thái nhất quán.
- [ ] Dữ liệu và thông số ngẫu nhiên trong một ca có thể tái lập từ run seed.

### Room, repository và account isolation

- [ ] Note schema/DAO dùng composite key hoặc ràng buộc account tương đương.
- [ ] SELECT/UPDATE/DELETE đều được kiểm tra scope, không chỉ lọc tại Compose.
- [ ] Outbox có accountId, operationId và snapshot bền vững đúng chủ sở hữu.
- [ ] ACK theo accountId + operationId, test cross-account ACK trả 0 row.
- [ ] Có cả **positive tests A đúng** và **negative tests B không được chạm dữ liệu A**.
- [ ] Với mọi thao tác sửa/xóa A, snapshot B trước/sau được so sánh.
- [ ] Room in-memory được tạo mới/đóng sau mỗi test khi phù hợp.
- [ ] Với migration/file DB tests, tên file unique và không bao giờ xóa database người dùng.
- [ ] Không dùng destructive migration để che sai sót fixture hoặc làm mất outbox offline.

### Session và UI

- [ ] FakeSessionStore per-test có accountId và session generation.
- [ ] A → B lập tức che data A; B không dùng danh sách A làm placeholder.
- [ ] Đã test A → B → A và callback từ generation cũ.
- [ ] ViewModel chuyển source theo session bằng flatMapLatest/cancellation hoặc cơ chế tương đương.
- [ ] UI state mang accountId/generation và route kiểm tra quyền khi mở note.
- [ ] Test cả chuỗi emission, không chỉ state cuối cùng Ready(B).
- [ ] Compose không tạo operation HTTP/Room trong recomposition.
- [ ] ViewModelStore, coroutine collectors, fake flows được đóng theo test scope.

### WorkManager và network

- [ ] WorkData chỉ chứa ID phi bí mật, không chứa token.
- [ ] Unique work name/tag có account scope; test song song có namespace khác.
- [ ] Worker dùng credential đúng account của operation hoặc dừng khi không còn auth.
- [ ] Test logout A rồi login B trong lúc Worker A còn pending.
- [ ] Fake API kiểm tra accountId target, operation ownership và credential phù hợp.
- [ ] Fake hỗ trợ 401/403/409, transient errors và timeout sau server commit.
- [ ] Retry dùng lại operationId + payload snapshot, không tạo side effect trùng.
- [ ] Room commit trước enqueue; nếu enqueue thiếu, có reconcile.
- [ ] Test WorkManager real dùng WorkerFactory/TestDriver/configuration đúng, không initialize chồng chéo.
- [ ] Cleanup WorkManager chỉ hủy/đợi work thuộc fixture, không cancel toàn bộ của ca khác.
- [ ] WorkInfo thành công không được coi là mọi outbox đã ACK nếu repository còn pending.

### Tài nguyên khác và teardown

- [ ] DataStore/SharedPreferences per-test file hoặc fake settings; A và B có dữ liệu độc lập.
- [ ] Cache keyed theo account+note, được tạo mới cho mỗi fixture.
- [ ] MockWebServer/request log/receipt được tạo mới hoặc reset trong scope đúng.
- [ ] Notification, widget, PendingIntent, file tạm và Keystore test alias có định danh test riêng.
- [ ] Những coroutine, Flow observers, service callbacks đang hoạt động được cancel/join trước khi đóng dependency.
- [ ] DB/socket/file/DataStore scope đều được đóng/dọn bằng owner của fixture.
- [ ] Resource staging có namespace và TTL khi test process chết bất ngờ.
- [ ] CI shards không xóa account/tenant/test file do shard khác sở hữu.
- [ ] Không log access token, nội dung riêng tư hoặc định danh người dùng thật.

### Chất lượng bộ kiểm thử

- [ ] Test chạy riêng và chạy cả suite có kết quả logic tương đương.
- [ ] Test không cần ép thứ tự thực thi để có dữ liệu đầu vào.
- [ ] Unit test dùng fake/TestDispatcher, không phụ thuộc Thread.sleep ngẫu nhiên.
- [ ] Room transaction được thử trên Android/SQLite thực sự, không chỉ fake DAO.
- [ ] Compose UI test kiểm tra không render dữ liệu sai account sau switch.
- [ ] Backend integration/security test xác minh authorization thật, không chỉ fake token matching.
- [ ] Các tình huống quota, process death, force-stop, reboot được kiểm tra đúng tầng khả thi.
- [ ] Khi test fail, báo cáo cho biết **account, operation, test namespace và state** liên quan mà không làm lộ token/body.

## 22. Tài liệu tham khảo

Đối chiếu phiên bản Android, AndroidX và công cụ kiểm thử thực tế của dự án trước khi tích hợp ví dụ:

- **Android Developers — Fundamentals of testing Android apps:** https://developer.android.com/training/testing/fundamentals
- **Android Developers — Testing Room databases:** https://developer.android.com/training/data-storage/room/testing-db
- **Android Developers — Room persistence library:** https://developer.android.com/training/data-storage/room
- **Android Developers — Test Kotlin coroutines:** https://developer.android.com/kotlin/coroutines/test
- **Kotlin — kotlinx-coroutines-test:** https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/
- **Android Developers — ViewModel:** https://developer.android.com/topic/libraries/architecture/viewmodel
- **Android Developers — Test Jetpack Compose:** https://developer.android.com/develop/ui/compose/testing
- **Android Developers — WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers — Test workers and WorkManager:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing
- **Android Developers — Preferences and DataStore:** https://developer.android.com/topic/libraries/architecture/datastore
- **Android Developers — Hilt integration/testing:** https://developer.android.com/training/dependency-injection/hilt-testing
- **OkHttp — MockWebServer:** https://square.github.io/okhttp/features/mockwebserver/

**Giới hạn kỹ thuật:** Mã trong bài là những khối ví dụ theo lớp để học cách xây fixture, không phải một project Android hoàn chỉnh. Để biên dịch, cần đặt từng lớp vào package/source set phù hợp, thêm Room compiler/KSP, JUnit4/AndroidX Test, coroutines-test, WorkManager testing, Hilt và các dependency tương thích. Không tuyên bố đã chạy Gradle, emulator hoặc kiểm tra server production trong bước soạn tài liệu này; vòng QA học thuật và test integration thuộc các bước xác minh tiếp theo.

## 23. Ghi nhớ

**Fixture theo tài khoản** là một phần của chiến lược bảo đảm **A không thấy, sửa, xóa hoặc đồng bộ dữ liệu của B** và **ca test này không làm thay đổi điều kiện của ca test khác**. Hãy tạo hai tài khoản giả với **noteId cố ý trùng**, accountId/operationId riêng, dữ liệu khác nhau và phạm vi test run rõ ràng. Test phải assert cả hành vi **đúng tài khoản** lẫn hành vi **không tác động tài khoản còn lại**.

Với ứng dụng **Kotlin/Jetpack Compose**, nguồn sự thật tài khoản phải được giữ trong DAO/Repository, SessionStore và authentication provider, không chỉ ở UI. **ViewModel/Flow** cần hủy dữ liệu cũ khi A → B và chống callback từ generation cũ. **Room** nên dùng database test độc lập và transaction seed nhất quán; **WorkManager** phải có unique work name/account scope và xử lý retry bằng operationId bất biến, không dùng token của tài khoản đang hiện trên màn hình để gửi mọi outbox.

Cuối mỗi ca, đóng những tài nguyên nó sở hữu: coroutine collectors, Worker/test scheduler, HTTP fake, DataStore/file và Room. Đối với CI song song, phân vùng mọi tài nguyên dùng chung bằng namespace và cleanup có giới hạn. Kết hợp **JVM fake tests, Room instrumented tests, Compose/WorkManager tests và backend security tests** giúp kiểm tra đúng các tầng khác nhau trước khi đo hiệu năng và phát hành ứng dụng Android qua Google Play.
