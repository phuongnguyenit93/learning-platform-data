# Kiểm thử DAO theo khóa ghép khi hai tài khoản A và B cùng có ghi chú N01

Một ứng dụng Android đa tài khoản có thể lưu dữ liệu của nhiều người dùng trong cùng cơ sở dữ liệu **Room** trên thiết bị. Giả sử tài khoản **A** và tài khoản **B** đều có ghi chú với mã **`N01`**. Với A, `N01` có tiêu đề **“Kotlin Flow”**; với B, cũng `N01` nhưng tiêu đề là **“Jetpack Compose”**. Nếu thiết kế Room chỉ dùng `noteId` làm khóa chính hoặc viết DAO truy vấn thiếu `accountId`, một lần sửa ghi chú A có thể sửa nhầm dữ liệu của B.

Bài **“Kiểm thử DAO theo khóa ghép khi hai tài khoản A và B cùng có ghi chú N01”** thuộc chương **Room**, trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Chúng ta xây dựng Entity với **khóa chính ghép `(accountId, noteId)`**, DAO truy vấn theo đầy đủ hai thành phần khóa, rồi kiểm thử bằng **Room in-memory database** với **AndroidJUnit4**. Phần mở rộng kết nối Repository, **ViewModel/StateFlow**, **Jetpack Compose**, **WorkManager** và bài toán đồng bộ offline-first.

> **Kết luận cần chứng minh bằng test:** `(A, N01)` và `(B, N01)` là **hai bản ghi khác nhau**, dù cùng có `noteId = N01`. Mọi thao tác đọc, sửa, xóa theo định danh ghi chú phải chọn **đúng cặp khóa**, và việc đổi tài khoản không được làm lộ dữ liệu của tài khoản trước.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khóa chính ghép (*composite primary key*) và phạm vi duy nhất của một `noteId`.
2. Khai báo `@Entity(primaryKeys = ["accountId", "noteId"])`, chọn index hỗ trợ truy vấn theo tài khoản.
3. Viết DAO với `@Upsert`, `@Query`, `Flow` và các điều kiện `WHERE` có đủ `accountId`, `noteId`.
4. Xây test fixture chứa **hai bản ghi cùng `N01`** mà không vi phạm ràng buộc database.
5. Kiểm thử thao tác **thêm, đọc, upsert, cập nhật và xóa** của tài khoản này không chạm tài khoản kia.
6. Hiểu giới hạn của test Flow: Room có thể thông báo invalidation ở cấp bảng dù kết quả truy vấn của tài khoản khác không đổi.
7. Kiểm thử chuyển tài khoản ở Repository/ViewModel và tránh màn hình Compose hiển thị dữ liệu cũ trong lúc chuyển phiên.
8. Nhận ra lỗi migration từ khóa đơn sang khóa ghép và tầm quan trọng của kiểm thử dữ liệu cũ.
9. Giữ khóa ghép nhất quán qua bảng liên quan, Room outbox và Worker đồng bộ.
10. Phân biệt **cách ly dữ liệu cục bộ bằng SQL** với **phân quyền truy cập phía ứng dụng và server**.

## 2. Dữ kiện trung tâm: A và B đều có N01

Giả sử các định danh thực tế được cung cấp từ phiên đăng nhập đã xác thực:

| accountId | noteId | title | body | updatedAtMillis |
| --- | --- | --- | --- | ---: |
| `A` | `N01` | Kotlin Flow | Nội dung riêng của A | 100 |
| `B` | `N01` | Jetpack Compose | Nội dung riêng của B | 200 |

Trong suốt bài:

- **`accountId = "A"`** đại diện tài khoản A, **`accountId = "B"`** đại diện tài khoản B.
- **`noteId = "N01"`** chỉ duy nhất **trong phạm vi một tài khoản** theo hợp đồng dữ liệu giả định.
- Hai tài khoản có quyền khác nhau và không được vô tình đọc/sửa/xóa ghi chú của nhau.
- `updatedAtMillis` là số thời gian minh họa để sắp xếp; `100` và `200` không phải timestamp thực tế của một ứng dụng phát hành.
- Room có thể lưu cả hai hàng trên cùng thiết bị, ví dụ người dùng đã đăng nhập luân phiên các tài khoản và sản phẩm có chính sách giữ cache phù hợp.

**Kết quả bắt buộc:**

```text
Tra (A, N01) -> "Kotlin Flow"
Tra (B, N01) -> "Jetpack Compose"

Sửa (A, N01) -> Chỉ thay hàng A
Sửa (B, N01) -> Chỉ thay hàng B

Xóa (A, N01) -> (B, N01) vẫn còn
```

Những mệnh đề này là **bất biến nghiệp vụ**. Ta phải kiểm tra chúng bằng test trên database thật, không chỉ bằng cách nhìn code.

### 2.1. Vì sao tiêu đề không thể thay thế khóa?

Tiêu đề có thể trùng hoặc đổi sau khi người dùng chỉnh sửa. Dùng `title` để tìm bản ghi không bảo đảm đúng note; dùng `noteId` đơn lẻ cũng không đủ trong hệ thống định danh theo tài khoản. Khóa logic của bài là:

\[
\mathrm{NoteKey} = (\mathrm{accountId},\mathrm{noteId})
\]

Trong đó **cả hai thành phần** mới xác định duy nhất một ghi chú.

## 3. Lỗi thiết kế cần tránh: noteId là primary key duy nhất

Một Entity sai với hợp đồng bài học:

```kotlin
// PHẢN VÍ DỤ: noteId chỉ duy nhất trong từng account,
// nhưng Entity lại yêu cầu duy nhất trên toàn bảng.
@Entity(tableName = "notes")
data class WrongNoteEntity(
    @PrimaryKey val noteId: String,
    val accountId: String,
    val title: String,
    val body: String
)
```

Nếu Room dùng `noteId` làm khóa chính duy nhất:

- Chèn `(A, N01)` rồi chèn `(B, N01)` có thể bị **xung đột khóa**.
- Nếu dùng `OnConflictStrategy.REPLACE`, dữ liệu của A có thể bị thay thế bởi B.
- Một truy vấn `WHERE noteId = 'N01'` không thể diễn đạt bạn đang muốn lấy ghi chú thuộc account nào.

### 3.1. Đoạn DAO sai dễ lọt qua test một tài khoản

```kotlin
// PHẢN VÍ DỤ: thiếu điều kiện accountId.
@Query("SELECT * FROM notes WHERE noteId = :noteId LIMIT 1")
suspend fun findByNoteIdOnly(noteId: String): NoteEntity?

@Query("DELETE FROM notes WHERE noteId = :noteId")
suspend fun deleteByNoteIdOnly(noteId: String): Int

@Query(
    "UPDATE notes SET body = :newBody " +
    "WHERE noteId = :noteId"
)
suspend fun updateBodyForAllAccounts(
    noteId: String,
    newBody: String
): Int
```

Sau khi dùng khóa ghép, bảng có thể chứa cả `(A,N01)` và `(B,N01)`. Khi đó:

- `SELECT ... LIMIT 1` không có `accountId` có thể trả **một trong hai bản ghi**, không nên dựa vào thứ tự vật lý.
- `DELETE ... WHERE noteId = 'N01'` có thể xóa **cả hai hàng**.
- `UPDATE ... WHERE noteId = 'N01'` có thể cập nhật **cả hai hàng**.

Một bộ test chỉ có `(A,N01)` sẽ không phát hiện các lỗi này. **Dữ liệu test bắt buộc phải có ít nhất hai tài khoản dùng chung ID.**

## 4. Entity đúng: khóa chính ghép accountId và noteId

Room hỗ trợ khai báo nhiều trường làm primary key bằng `primaryKeys` trên `@Entity`.

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAtMillis"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long
)
```

**Điểm cần hiểu:**

- Hai trường `accountId` và `noteId` cùng tạo **một** primary key.
- Cặp `(A,N01)` và `(B,N01)` khác nhau nên cùng tồn tại.
- Chèn **hai lần cùng cặp `(A,N01)`** là xung đột khóa; cách xử lý tùy `@Insert`/`@Upsert`.
- `@Index(value = ["accountId", "updatedAtMillis"])` là index phụ hỗ trợ các truy vấn lọc theo tài khoản và sắp theo thời gian. Nó **không tạo ràng buộc duy nhất toàn cục cho `noteId`**.
- SQLite/Room đảm bảo tính duy nhất của **cặp khóa**, không tự bảo đảm quyền truy cập của một account.

### 4.1. Không thêm unique index trên noteId đơn lẻ

Đoạn sau **không phù hợp** khi A và B đều có N01:

```kotlin
// Không thêm index unique toàn cục như thế này.
Index(value = ["noteId"], unique = true)
```

Ràng buộc này sẽ ngăn hai hàng có cùng `noteId`, dù `accountId` khác nhau. Bản thân **composite primary key đã đủ** đảm bảo cặp `(accountId,noteId)` không trùng; index phụ nên được lựa chọn dựa trên mẫu truy vấn thực tế.

### 4.2. Khóa phải có giá trị hợp lệ

Kotlin `String` không nullable khiến Room lưu hai cột khóa ở dạng `NOT NULL`, nhưng chuỗi rỗng `""` vẫn là một giá trị chuỗi. Do đó cần kiểm tra ở boundary trước khi ghi:

```kotlin
data class NoteKey(
    val accountId: String,
    val noteId: String
) {
    init {
        require(accountId.isNotBlank())
        require(noteId.isNotBlank())
    }
}
```

Trong app thật, `accountId` nên là **ID ổn định từ hệ thống xác thực**, không phải email hoặc tên hiển thị có thể đổi. `noteId` cần được chuẩn hóa theo hợp đồng server/client; không tùy tiện đổi chữ hoa/thường nếu backend xem `N01` và `n01` là hai ID khác nhau.

## 5. DAO đúng: mọi thao tác theo ghi chú đều dùng đủ hai khóa

Một DAO dễ kiểm thử nên cung cấp các thao tác có nghĩa rõ ràng:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "LIMIT 1"
    )
    suspend fun findByKey(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "ORDER BY updatedAtMillis DESC, noteId ASC"
    )
    fun observeByAccount(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        "UPDATE notes " +
        "SET body = :newBody, updatedAtMillis = :updatedAtMillis " +
        "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun updateBody(
        accountId: String,
        noteId: String,
        newBody: String,
        updatedAtMillis: Long
    ): Int

    @Query(
        "DELETE FROM notes " +
        "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun deleteByKey(
        accountId: String,
        noteId: String
    ): Int

    @Query(
        "SELECT COUNT(*) FROM notes " +
        "WHERE accountId = :accountId"
    )
    suspend fun countByAccount(
        accountId: String
    ): Int
}
```

### 5.1. Cần nắm rõ ý nghĩa từng method

| Method | Trách nhiệm | Phòng ngừa lỗi nào? |
| --- | --- | --- |
| `upsert(note)` | Chèn hoặc cập nhật theo composite primary key của entity. | Không coi `N01` của B là hàng `N01` của A. |
| `findByKey(A,N01)` | Lấy đúng một hàng theo cặp khóa. | Không đọc nhầm account. |
| `observeByAccount(A)` | Luồng danh sách chỉ thuộc A. | Không đưa hàng của B vào UI A. |
| `updateBody(A,N01,...)` | Chỉ cập nhật hàng khớp **cả hai** khóa. | Không sửa dữ liệu B. |
| `deleteByKey(A,N01)` | Chỉ xóa hàng khớp cặp khóa. | Không xóa N01 của B. |
| `countByAccount(A)` | Đếm ghi chú của A. | Không dùng tổng số bản ghi của nhiều account làm số của A. |

`updateBody` và `deleteByKey` trả về **số hàng bị ảnh hưởng**. Test có thể kiểm tra `1` khi tồn tại đúng cặp và `0` khi cặp không tồn tại. Với `UPDATE`, một câu lệnh hợp lệ có thể báo số hàng phù hợp theo SQLite kể cả khi dữ liệu mới bằng cũ; trong bài tập, ta dùng nội dung khác thật để ý nghĩa dễ quan sát.

**Lưu ý:** `@Upsert` cần phiên bản Room có hỗ trợ annotation này. Nếu dự án đang ở Room quá cũ, cần nâng đúng bộ dependencies hoặc thiết kế `@Insert`/`@Update` theo API thực tế; không lấy `REPLACE` làm thay thế mà chưa xét hệ quả xóa/chèn, trigger và foreign key.

### 5.2. Không viết câu Query thiếu accountId vì tiện

Kể cả khi UI lúc đó chỉ hỗ trợ một tài khoản, API DAO nên thể hiện đúng **phạm vi định danh**. Dùng `findByKey(noteId)` rồi lấy account từ biến global mơ hồ sẽ khiến test khó kiểm soát và dễ sai khi chuyển tài khoản.

Ở tầng Repository có thể nhận `NoteKey` để giảm lỗi gọi nhầm:

```kotlin
class LocalNoteDataSource(
    private val dao: NoteDao
) {
    suspend fun load(key: NoteKey): NoteEntity? =
        dao.findByKey(
            accountId = key.accountId,
            noteId = key.noteId
        )

    suspend fun remove(key: NoteKey): Int =
        dao.deleteByKey(
            accountId = key.accountId,
            noteId = key.noteId
        )
}
```

**Tuy nhiên, một `NoteKey` từ Intent không tin cậy không được tự coi là hợp lệ để truy cập dữ liệu tài khoản khác.** Repository phải xây hoặc kiểm tra accountId dựa trên phiên đăng nhập được phép.

## 6. RoomDatabase và môi trường test

Để kiểm thử SQLite thật, cần khai báo một `RoomDatabase` cho Entity và DAO.

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

`version = 1` là phiên bản **khởi đầu** cho ví dụ mới. Nếu ứng dụng thực tế đã tồn tại với schema cũ, **không hạ version về 1** hoặc dùng destructive migration để tránh viết migration; phần 16 sẽ bàn cách nâng schema có dữ liệu người dùng.

### 6.1. Tại sao test bằng in-memory Room thay vì fake List?

Một fake DAO dựa trên `mutableListOf` có thể giúp test Repository, nhưng **không kiểm tra được ràng buộc khóa SQL thật**, SQL `WHERE` và cơ chế invalidation của Room. Vì mục tiêu bài này là chứng minh hai hàng `N01` có thể cùng tồn tại và không bị cập nhật chéo, phải dùng **Room với SQLite thật**.

Room in-memory database:

- Có schema và constraints giống DAO/Entity đã định nghĩa.
- Chỉ tồn tại trong vòng đời test database.
- Không làm bẩn dữ liệu ứng dụng trên thiết bị.
- Cho phép kiểm thử `@Query`, `@Upsert`, `@Transaction` và `Flow` trong môi trường Android thực.

### 6.2. Dependencies test cần có

Một cấu hình Gradle Kotlin DSL **minh họa**:

```kotlin
dependencies {
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)

    androidTestImplementation(
        libs.androidx.test.ext.junit
    )
    androidTestImplementation(
        libs.androidx.test.core
    )
    androidTestImplementation(
        libs.androidx.test.runner
    )
    androidTestImplementation(
        libs.kotlinx.coroutines.test
    )
}
```

Các alias `libs.*` là tên **ví dụ** trong version catalog; dự án thực phải định nghĩa chúng và cấu hình KSP, Kotlin, AGP, Room tương thích. Với những phiên bản Room mới hơn, API và artifact KTX có thể được tích hợp khác; hãy theo cấu hình Room của dự án, tránh thêm dependency trùng hoặc phiên bản lệch nhau.

Trong module Android, cần cấu hình instrumentation runner phù hợp, ví dụ:

```kotlin
android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }
}
```

Đặt các test có `AndroidJUnit4` trong **`src/androidTest/java` hoặc `src/androidTest/kotlin`**. Đây là chỉ dẫn cho người học áp dụng trong dự án riêng, không yêu cầu tạo các tệp đó ở nhiệm vụ viết bài này.

## 7. Test fixture: hai tài khoản cùng N01

Một bộ test nhỏ nhưng có khả năng phát hiện lỗi cross-account bắt đầu từ hai hàng khác nhau rõ rệt.

```kotlin
private fun makeNote(
    accountId: String,
    noteId: String,
    title: String,
    body: String,
    updatedAtMillis: Long
) = NoteEntity(
    accountId = accountId,
    noteId = noteId,
    title = title,
    body = body,
    updatedAtMillis = updatedAtMillis
)
```

Test fixture chuẩn:

```kotlin
val aN01 = makeNote(
    accountId = "A",
    noteId = "N01",
    title = "Kotlin Flow",
    body = "Nội dung riêng của A",
    updatedAtMillis = 100L
)

val bN01 = makeNote(
    accountId = "B",
    noteId = "N01",
    title = "Jetpack Compose",
    body = "Nội dung riêng của B",
    updatedAtMillis = 200L
)
```

**Vì sao nội dung khác nhau?** Nếu cả hai hàng có `title` và `body` giống hệt, test kiểm tra một bản ghi nhầm có thể vô tình vẫn xanh. Dữ liệu A/B có dấu nhận biết riêng giúp phát hiện đọc sai nguồn.

### 7.1. Bộ khung instrumentation test hoàn chỉnh

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteDaoCompositeKeyTest {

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

    private fun note(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        time: Long
    ): NoteEntity = NoteEntity(
        accountId = accountId,
        noteId = noteId,
        title = title,
        body = body,
        updatedAtMillis = time
    )

    @Test
    fun twoAccountsCanStoreSameNoteId() = runTest {
        dao.upsert(
            note(
                "A", "N01",
                "Kotlin Flow", "Nội dung A", 100L
            )
        )
        dao.upsert(
            note(
                "B", "N01",
                "Jetpack Compose", "Nội dung B", 200L
            )
        )

        val fromA = dao.findByKey("A", "N01")
        val fromB = dao.findByKey("B", "N01")

        assertEquals("Kotlin Flow", fromA?.title)
        assertEquals("Jetpack Compose", fromB?.title)
        assertNotEquals(fromA, fromB)
        assertEquals(1, dao.countByAccount("A"))
        assertEquals(1, dao.countByAccount("B"))
    }
}
```

**Đây là test cốt lõi.** Nó kiểm tra rằng database cho phép hai bản ghi có `noteId = "N01"` và lưu đúng nội dung riêng biệt. `runTest` hỗ trợ gọi các DAO `suspend` trong test; các truy vấn Room chạy qua cơ chế executor riêng của Room.

Mọi test tiếp theo có thể đặt **trong cùng class** `NoteDaoCompositeKeyTest`, tái sử dụng `dao`, `note(...)` và fixture. Khi hướng dẫn bên dưới nói “thêm test”, không phải tạo lại một class test trùng tên.

## 8. Test 1: đọc theo cặp khóa, không theo noteId đơn lẻ

Khi cả hai tài khoản có N01:

```kotlin
@Test
fun getByKeyReturnsCorrectOwner() = runTest {
    dao.upsert(
        note(
            "A", "N01",
            "A title", "A secret", 10L
        )
    )
    dao.upsert(
        note(
            "B", "N01",
            "B title", "B secret", 20L
        )
    )

    assertEquals(
        "A secret",
        dao.findByKey("A", "N01")?.body
    )
    assertEquals(
        "B secret",
        dao.findByKey("B", "N01")?.body
    )

    assertNull(dao.findByKey("A", "N99"))
    assertNull(dao.findByKey("C", "N01"))
}
```

**Điều test này bắt được:**

- DAO vô tình chỉ tìm `WHERE noteId = :noteId`.
- DAO truyền nhầm `accountId` trong câu SQL.
- DAO trả bản ghi đầu tiên khớp N01 thay vì bản ghi thuộc chủ sở hữu được yêu cầu.

`assertNull` với cặp chưa có giúp bảo vệ trường hợp tìm nhầm từ account khác, không chỉ kiểm tra “có bản ghi trả về”.

### 8.1. Thử đảo thứ tự insert

Một test bổ sung nên tạo `B,N01` trước `A,N01`, sau đó vẫn yêu cầu A và B độc lập. Điều này giảm nguy cơ test xanh tình cờ do SQLite thường trả hàng được chèn trước khi truy vấn thiếu `accountId`.

**Không dựa vào thứ tự tự nhiên của `SELECT` không có `ORDER BY`.** SQL không cam kết thứ tự đó.

## 9. Test 2: upsert A không làm thay đổi B

Để kiểm tra xung đột khóa đúng phạm vi, hãy insert cả hai rồi upsert lại **cùng cặp `(A,N01)`**.

```kotlin
@Test
fun upsertingAccountAOnlyChangesAN01() = runTest {
    dao.upsert(
        note("A", "N01", "A cũ", "A v1", 100L)
    )
    dao.upsert(
        note("B", "N01", "B cũ", "B v1", 200L)
    )

    dao.upsert(
        note("A", "N01", "A mới", "A v2", 300L)
    )

    val a = dao.findByKey("A", "N01")
    val b = dao.findByKey("B", "N01")

    assertEquals("A mới", a?.title)
    assertEquals("A v2", a?.body)
    assertEquals(300L, a?.updatedAtMillis)

    assertEquals("B cũ", b?.title)
    assertEquals("B v1", b?.body)
    assertEquals(200L, b?.updatedAtMillis)

    assertEquals(1, dao.countByAccount("A"))
    assertEquals(1, dao.countByAccount("B"))
}
```

### 9.1. Vì sao đếm hàng vẫn quan trọng?

Giả sử một implementation DAO sai tạo một hàng mới thay vì cập nhật `(A,N01)`, giao diện có thể hiển thị trùng ghi chú. Kiểm tra `countByAccount("A") == 1` xác nhận sau upsert vẫn chỉ có một N01 thuộc A. Kiểm tra B đảm bảo upsert A không “chiếm” khóa của B.

Với dữ liệu nhiều account, cần cả hai kiểu assertion:

1. **Dữ liệu của đúng account đã thay đổi.**
2. **Dữ liệu của account khác không thay đổi.**

Chỉ kiểm tra điểm (1) chưa đủ để chứng minh cách ly dữ liệu.

## 10. Test 3: UPDATE phải có cả accountId và noteId

Một câu `UPDATE` sai như `WHERE noteId = 'N01'` có thể cập nhật hai hàng. Kiểm thử cần xác nhận **số hàng ảnh hưởng** và dữ liệu cuối cùng của cả A lẫn B.

```kotlin
@Test
fun updateBodyAffectsExactlyOneCompositeKey() = runTest {
    dao.upsert(
        note("A", "N01", "A", "Body A", 100L)
    )
    dao.upsert(
        note("B", "N01", "B", "Body B", 200L)
    )

    val updated = dao.updateBody(
        accountId = "A",
        noteId = "N01",
        newBody = "Body A phiên bản 2",
        updatedAtMillis = 300L
    )

    assertEquals(1, updated)

    assertEquals(
        "Body A phiên bản 2",
        dao.findByKey("A", "N01")?.body
    )
    assertEquals(
        "Body B",
        dao.findByKey("B", "N01")?.body
    )
}
```

Nếu câu SQL vô tình chỉ có `WHERE noteId = :noteId`, `updated` có thể là **2**, và nội dung B bị thay đổi. Đây là trường hợp thất bại cần test phát hiện ngay.

### 10.1. Test khi cặp khóa không tồn tại

```kotlin
@Test
fun updateDoesNothingWhenPairDoesNotExist() = runTest {
    dao.upsert(
        note("B", "N01", "B", "B vẫn giữ", 10L)
    )

    val count = dao.updateBody(
        accountId = "A",
        noteId = "N01",
        newBody = "Không được ghi",
        updatedAtMillis = 20L
    )

    assertEquals(0, count)
    assertEquals(
        "B vẫn giữ",
        dao.findByKey("B", "N01")?.body
    )
}
```

**Tình huống này rất giá trị:** A không có N01 nhưng B có N01. Một DAO thiếu điều kiện account sẽ sửa B dù lệnh xuất phát từ A. Bộ test chỉ dùng tài khoản A không bao giờ bắt được lỗi đó.

## 11. Test 4: DELETE của A không xóa N01 của B

```kotlin
@Test
fun deleteAN01KeepsBN01() = runTest {
    dao.upsert(
        note("A", "N01", "A", "A private", 100L)
    )
    dao.upsert(
        note("B", "N01", "B", "B private", 200L)
    )

    val deleted = dao.deleteByKey(
        accountId = "A",
        noteId = "N01"
    )

    assertEquals(1, deleted)
    assertNull(dao.findByKey("A", "N01"))

    val stillInB = dao.findByKey("B", "N01")
    assertEquals("B private", stillInB?.body)

    assertEquals(0, dao.countByAccount("A"))
    assertEquals(1, dao.countByAccount("B"))
}
```

Sau khi xóa `(A,N01)`, bản ghi `(B,N01)` phải tồn tại với nội dung nguyên vẹn. Lỗi thiếu `accountId` ở câu DELETE có thể làm `deleted == 2`, test sẽ thất bại.

### 11.1. Không dùng câu xóa toàn bảng khi logout

Khi tài khoản A đăng xuất, nếu chính sách yêu cầu xóa **cache của A**, câu xóa phải được scoped theo A:

```kotlin
@Query("DELETE FROM notes WHERE accountId = :accountId")
suspend fun deleteAccountCache(
    accountId: String
): Int
```

Đây là một hành động **khác** với `deleteByKey`: nó chủ ý xóa mọi ghi chú của đúng một account. Cần gọi thông qua quy trình logout/data retention đã được thiết kế và kiểm thử A bị xóa nhưng B còn nguyên; không gọi `DELETE FROM notes` không có `WHERE` nếu sản phẩm chỉ muốn xóa cache A.

## 12. Test 5: truy vấn danh sách và Flow phải lọc theo tài khoản

Giao diện danh sách chỉ nên nhận các hàng của tài khoản đang hoạt động.

Đã có DAO:

```kotlin
@Query(
    "SELECT * FROM notes " +
    "WHERE accountId = :accountId " +
    "ORDER BY updatedAtMillis DESC, noteId ASC"
)
fun observeByAccount(
    accountId: String
): Flow<List<NoteEntity>>
```

### 12.1. Kiểm tra snapshot từ Flow

Thêm import `kotlinx.coroutines.flow.first`:

```kotlin
@Test
fun listFlowContainsOnlyRequestedAccount() = runTest {
    dao.upsert(
        note("A", "N01", "A1", "A body 1", 100L)
    )
    dao.upsert(
        note("B", "N01", "B1", "B body 1", 200L)
    )
    dao.upsert(
        note("A", "N02", "A2", "A body 2", 300L)
    )

    val listA = dao.observeByAccount("A").first()
    val listB = dao.observeByAccount("B").first()

    assertEquals(2, listA.size)
    assertEquals(
        listOf("N02", "N01"),
        listA.map { it.noteId }
    )
    assertTrue(listA.all { it.accountId == "A" })

    assertEquals(1, listB.size)
    assertEquals("N01", listB.single().noteId)
    assertEquals("B1", listB.single().title)
    assertTrue(listB.all { it.accountId == "B" })
}
```

### 12.2. Vì sao test cả danh sách, không chỉ findByKey?

Một DAO có thể viết `findByKey` đúng nhưng `observeByAccount` sai:

```kotlin
// PHẢN VÍ DỤ: UI của A sẽ nhìn thấy cả ghi chú B.
@Query("SELECT * FROM notes ORDER BY updatedAtMillis DESC")
fun observeAllNotes(): Flow<List<NoteEntity>>
```

Màn chi tiết sẽ đúng nhưng màn danh sách vẫn rò dữ liệu. **Mỗi đường truy cập data phải được kiểm tra phạm vi account của chính nó.**

### 12.3. Flow invalidation không đồng nghĩa bản ghi của B đã đổi

Room theo dõi invalidation dựa trên bảng hoặc tập bảng tham gia truy vấn. Khi hàng `(A,N01)` được sửa, truy vấn `observeByAccount("B")` **có thể được đánh thức và chạy lại** do bảng `notes` đã thay đổi, dù danh sách dữ liệu B vẫn y hệt.

Vì vậy **không viết test sai** như “sửa A thì Flow B chắc chắn không emit bất kỳ giá trị nào”. Điều cần kiểm tra là:

- Kết quả dành cho B **không chứa hàng A**.
- Nội dung B **không bị sửa**.
- UI B không hiển thị sai nội dung A.
- Nếu tránh recomposition dư thừa, có thể dùng `distinctUntilChanged()` theo kết quả/mô hình phù hợp ở tầng Flow; không nhầm việc emit lại một danh sách tương đương với rò rỉ dữ liệu.

## 13. Test 6: nhận thay đổi qua Flow

Ta cần chứng minh quan sát Room phản ánh cập nhật sau khi database thay đổi. Không chỉ gọi `first()` sau khi mọi thao tác hoàn tất rồi tuyên bố đã kiểm thử tính phản ứng.

### 13.1. Đợi kết quả mới bằng predicate

Đặt các import này trong file test:

```kotlin
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeout
```

Test:

```kotlin
@Test
fun aFlowEventuallyShowsUpdatedAWithoutChangingB() =
    runTest {
        dao.upsert(
            note("A", "N01", "A", "A cũ", 100L)
        )
        dao.upsert(
            note("B", "N01", "B", "B không đổi", 200L)
        )

        val observedA = async(
            start = CoroutineStart.UNDISPATCHED
        ) {
            withTimeout(5_000L) {
                dao.observeByAccount("A").first { rows ->
                    rows.singleOrNull()?.body == "A mới"
                }
            }
        }

        val updated = dao.updateBody(
            accountId = "A",
            noteId = "N01",
            newBody = "A mới",
            updatedAtMillis = 300L
        )
        assertEquals(1, updated)

        val resultA = observedA.await()
        assertEquals("A mới", resultA.single().body)

        assertEquals(
            "B không đổi",
            dao.findByKey("B", "N01")?.body
        )
    }
```

`async(start = CoroutineStart.UNDISPATCHED)` bắt đầu coroutine quan sát ngay cho đến điểm suspend đầu tiên. `first { ... }` đợi tới khi dữ liệu A đáp ứng điều kiện; `withTimeout` giúp test không treo mãi khi DAO hoặc truy vấn sai.

**Giới hạn rõ ràng:** Test này chứng minh Flow **cuối cùng** cung cấp dữ liệu mới và B không bị thay. Nó không chứng minh Flow đã phát **mỗi trạng thái trung gian**, vì các lần invalidation nhanh có thể được hợp nhất theo lịch chạy. Nếu sản phẩm yêu cầu kiểm tra một chuỗi event cụ thể, cần điều phối từng bước và dùng công cụ test Flow thích hợp.

## 14. Repository: xây NoteKey từ phiên đăng nhập đáng tin

Khóa ghép trong database chưa đủ bảo vệ nếu tầng ứng dụng nhận `accountId` tùy ý từ Intent, link hoặc tham số do người dùng kiểm soát.

### 14.1. Sai lầm ở boundary API

```kotlin
// PHẢN VÍ DỤ: caller tùy ý yêu cầu dữ liệu B.
suspend fun openNote(
    accountIdFromLink: String,
    noteId: String
): NoteEntity? =
    dao.findByKey(accountIdFromLink, noteId)
```

Nếu Activity nhận một deep link chứa `accountId=B` rồi truyền thẳng vào DAO trong khi người dùng đăng nhập A, SQL vẫn thực hiện đúng truy vấn **B,N01** — tức là app đã tự vượt ranh giới tài khoản.

### 14.2. Repository gắn accountId theo session

```kotlin
interface CurrentAccount {
    suspend fun requireSignedInAccountId(): String
}

class NotesRepository(
    private val dao: NoteDao,
    private val currentAccount: CurrentAccount
) {
    suspend fun openNote(noteId: String): NoteEntity? {
        require(noteId.isNotBlank())

        val accountId =
            currentAccount.requireSignedInAccountId()

        return dao.findByKey(
            accountId = accountId,
            noteId = noteId
        )
    }
}
```

Ở đây caller chỉ chọn `noteId`; account lấy từ phiên đăng nhập đáng tin. Trong sản phẩm nhiều tài khoản có quyền chia sẻ chéo, việc chọn account hoặc workspace phải được **xác thực quyền** theo mô hình nghiệp vụ, không đơn giản cấm mọi truy cập khác account.

**Điểm an ninh:** Room không thay thế authorization trên server. Nếu dữ liệu B đã có trong local DB và ứng dụng cho phép đọc trực tiếp bằng một session A, SQL chính xác về mặt kỹ thuật vẫn có thể gây lộ dữ liệu. Phải có ranh giới session, cache và phân quyền rõ ràng.

### 14.3. AccountId cần ổn định qua app restart

Không dùng email hiển thị làm account key nếu email có thể đổi. Với một ứng dụng có logout/login, quy tắc giữ hoặc xóa cache của tài khoản cũ cần rõ ràng. Nếu dữ liệu nhạy cảm, cân nhắc mã hóa dữ liệu ở trạng thái lưu và xử lý xóa khóa/đăng xuất theo yêu cầu bảo mật.

## 15. Chuyển tài khoản: không để UI Compose chớp dữ liệu A khi đang vào B

Một lỗi khó phát hiện là ViewModel đang hiển thị danh sách A, người dùng đổi account sang B, nhưng `StateFlow` vẫn giữ danh sách A **trong một khoảng ngắn** trước khi Room trả dữ liệu B. Điều này có thể làm UI lóe thông tin của tài khoản trước.

### 15.1. Flow đổi nguồn theo account hiện tại

Một thiết kế minh họa:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart

sealed interface AccountNotesState {
    data object SignedOut : AccountNotesState

    data class Loading(
        val accountId: String
    ) : AccountNotesState

    data class Content(
        val accountId: String,
        val items: List<NoteEntity>
    ) : AccountNotesState
}

class AccountNotesSource(
    private val dao: NoteDao,
    private val activeAccountId: StateFlow<String?>
) {
    @OptIn(ExperimentalCoroutinesApi::class)
    fun observe(): Flow<AccountNotesState> =
        activeAccountId.flatMapLatest { accountId ->
            if (accountId == null) {
                flowOf(AccountNotesState.SignedOut)
            } else {
                dao.observeByAccount(accountId)
                    .map<List<NoteEntity>, AccountNotesState> {
                        rows ->
                        AccountNotesState.Content(
                            accountId = accountId,
                            items = rows
                        )
                    }
                    .onStart {
                        emit(
                            AccountNotesState.Loading(accountId)
                        )
                    }
            }
        }
}
```

`flatMapLatest` hủy việc collect nguồn của A khi nguồn account đổi sang B, rồi bắt đầu collect Room của B. `Loading(B)` giúp UI không xem danh sách A là dữ liệu đã sẵn sàng của B. Code ví dụ trả Entity để tập trung minh họa account scope; trong app thật nên map sang **domain/UI model** trước khi expose ra màn hình.

### 15.2. Vẫn cần chặn state cũ tại boundary hiển thị

`StateFlow` được tạo từ `stateIn` có thể giữ một giá trị trước đó đến khi emission mới tới. Để tránh lộ thông tin trong lúc chuyển session:

- Gắn **`accountId` vào state**.
- Ở UI hoặc route, chỉ render `Content` khi `state.accountId` khớp account đang được xác thực.
- Khi account đổi, ưu tiên trạng thái **Loading/SignedOut** trước khi nội dung account mới được xác minh.
- Nếu session thay đổi trong lúc một thao tác đang chạy, phản hồi cũ không được tự áp vào tài khoản mới.

Ví dụ điều kiện:

```kotlin
@Composable
fun AccountNotesContent(
    activeAccountId: String?,
    state: AccountNotesState
) {
    when (state) {
        AccountNotesState.SignedOut ->
            Text("Hãy đăng nhập")

        is AccountNotesState.Loading ->
            Text("Đang tải ghi chú")

        is AccountNotesState.Content -> {
            if (state.accountId != activeAccountId) {
                Text("Đang chuyển tài khoản")
            } else {
                Text(
                    "Số ghi chú: " + state.items.size
                )
                // Render danh sách thực bằng UI model.
            }
        }
    }
}
```

Thực tế, `activeAccountId` nên được lấy từ một nguồn session đáng tin, được đồng bộ với cơ chế ViewModel lifecycle; không lấy nó từ tham số tùy ý trong deep link. Sau khi dùng `collectAsStateWithLifecycle` trong Compose, màn vẫn cần guard theo account tại thời điểm hiển thị nếu giữ state xuyên phiên.

## 16. Transaction và migration khi thay khóa từ đơn sang ghép

Một ứng dụng mới có thể tạo Entity khóa ghép ngay từ version đầu. Nhưng nếu app đã phát hành với khóa chính `noteId`, thay `@Entity` mà không có migration có thể khiến Room từ chối mở database cũ.

### 16.1. Rủi ro ở schema cũ

Giả sử schema version 1:

```sql
CREATE TABLE notes (
    noteId TEXT NOT NULL PRIMARY KEY,
    accountId TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    updatedAtMillis INTEGER NOT NULL
);
```

Khóa `noteId` toàn cục làm A và B không thể cùng có N01. Version 2 cần composite primary key:

```sql
CREATE TABLE notes_new (
    accountId TEXT NOT NULL,
    noteId TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    updatedAtMillis INTEGER NOT NULL,
    PRIMARY KEY (accountId, noteId)
);
```

### 16.2. Quy trình migration cấu trúc

SQLite không có một lệnh đơn giản thay trực tiếp primary key trong mọi cấu hình. Một migration có thể:

1. Tạo bảng `notes_new` với composite primary key và các cột tương thích.
2. Sao chép các hàng hiện có từ `notes` sang `notes_new`.
3. Xóa bảng cũ **sau khi** đã sao chép trong một transaction.
4. Đổi tên `notes_new` thành `notes`.
5. Tạo lại index, foreign keys, triggers liên quan theo schema mới.
6. Xác minh schema Room nhận đúng sau migration.

SQL minh họa phần cốt lõi:

```sql
INSERT INTO notes_new (
    accountId,
    noteId,
    title,
    body,
    updatedAtMillis
)
SELECT
    accountId,
    noteId,
    title,
    body,
    updatedAtMillis
FROM notes;

DROP TABLE notes;
ALTER TABLE notes_new RENAME TO notes;

CREATE INDEX index_notes_accountId_updatedAtMillis
ON notes(accountId, updatedAtMillis);
```

**Đây là các statement minh họa bên trong một migration transaction**, không phải script độc lập để chạy trên dữ liệu người dùng. Implementation cần API Migration tương thích với phiên bản Room đang dùng, schema export và test nâng cấp.

### 16.3. Không thể khôi phục dữ liệu đã bị ghi đè ở version cũ

Giả sử do `noteId` là PK toàn cục, một lần `REPLACE` đã thay `(A,N01)` bằng `(B,N01)` trước khi migration. Khi nâng schema, database **chỉ còn dữ liệu B**; migration không thể tự tái tạo nội dung A đã mất.

Vì vậy:

- **Migration sửa cấu trúc hiện tại**, không tự phục hồi dữ liệu đã bị xóa.
- Nếu sản phẩm có server, cần chiến lược tải/đối soát lại dữ liệu từ nguồn được phép.
- Không dùng `fallbackToDestructiveMigration()` như phương án mặc định cho ghi chú người dùng quan trọng.

### 16.4. Bài test migration cần chứng minh điều gì?

Một test với `MigrationTestHelper` hoặc cơ sở dữ liệu version cũ được chuẩn bị sẵn nên:

1. Tạo schema version 1 và chèn dữ liệu hợp lệ ở đó.
2. Chạy migration lên version 2.
3. Mở bằng Room schema version 2.
4. Kiểm tra không mất hàng, nội dung đúng và index đúng.
5. Chèn thêm `(B,N01)` khi `(A,N01)` đã tồn tại sau migration.
6. Chứng minh hai bản ghi mới cùng tồn tại và thao tác theo cặp khóa không ảnh hưởng chéo.

Không được dùng test in-memory version 2 thay thế hoàn toàn **migration test từ version 1**: hai bài test xác minh hai điều khác nhau.

## 17. Bảng liên quan cũng phải tham chiếu đủ khóa ghép

Giả sử ứng dụng có bảng **tệp đính kèm** của ghi chú. Nếu tệp đính kèm chỉ chứa `noteId`, một file của `(A,N01)` có thể bị gắn nhầm vào `(B,N01)`.

### 17.1. Foreign key phải gồm hai cột

```kotlin
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index

@Entity(
    tableName = "note_attachments",
    primaryKeys = [
        "accountId",
        "noteId",
        "attachmentId"
    ],
    foreignKeys = [
        ForeignKey(
            entity = NoteEntity::class,
            parentColumns = [
                "accountId",
                "noteId"
            ],
            childColumns = [
                "accountId",
                "noteId"
            ],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [
        Index(value = ["accountId", "noteId"])
    ]
)
data class NoteAttachmentEntity(
    val accountId: String,
    val noteId: String,
    val attachmentId: String,
    val fileName: String
)
```

Với cấu trúc này, attachment `(A,N01,img-1)` tham chiếu đúng ghi chú `(A,N01)`, không tham chiếu `(B,N01)`. Khi xóa `(A,N01)`, `onDelete = CASCADE` chỉ tác động đến các attachment gắn với **cặp khóa đó** theo quan hệ đã khai báo.

### 17.2. Test xóa cha và dữ liệu con

Trong app có attachments, nên có thêm test:

- Tạo A:N01 và B:N01.
- Thêm attachment A:N01 và B:N01 có tên khác nhau.
- Xóa A:N01.
- Xác nhận attachment A bị xóa theo cascade.
- Xác nhận ghi chú B:N01 **và attachment B:N01** vẫn còn.

Nếu chuyển khóa chính sang composite nhưng quên sửa foreign key, các ràng buộc dữ liệu liên quan vẫn có thể sai hoặc migration không mở được DB.

## 18. Room outbox và WorkManager cũng cần accountId

Trong ứng dụng offline-first, người dùng có thể sửa ghi chú khi mất mạng. Room lưu ghi chú và một mutation trong **outbox**; WorkManager gửi thay đổi sau đó.

```mermaid
flowchart LR
    UI[Compose: sửa N01] --> VM[ViewModel]
    VM --> REP[Repository theo account]
    REP --> TX[Room transaction]
    TX --> NOTES[(notes: accountId + noteId)]
    TX --> OUT[(outbox: accountId + mutationId)]
    OUT --> WORK[WorkManager]
    WORK --> API[API theo phiên hợp lệ]
    API --> ACK[ACK đúng mutation]
    ACK --> TX
    NOTES --> FLOW[Room Flow → StateFlow → Compose]
```

**Tình huống nguy hiểm:** A sửa N01 khi offline, sau đó người dùng chuyển sang B và WorkManager mới chạy. Nếu Worker chỉ đọc `noteId = N01` rồi lấy token B, nó có thể gửi **nội dung A vào tài khoản B**.

### 18.1. Outbox phải giữ danh tính tài khoản

Một entity minh họa:

```kotlin
@Entity(
    tableName = "note_outbox",
    primaryKeys = ["accountId", "mutationId"],
    indices = [Index(value = ["accountId", "noteId"])]
)
data class NoteOutboxEntity(
    val accountId: String,
    val mutationId: String,
    val noteId: String,
    val clientRevision: Long,
    val payloadJson: String,
    val state: String
)
```

`mutationId` là định danh một thao tác logic và có thể làm idempotency key nếu server hỗ trợ. `accountId` là phạm vi chủ sở hữu. `clientRevision` giúp phân biệt ACK của bản cũ với bản mới.

### 18.2. Các quy tắc đồng bộ tối thiểu

- Worker lấy các mutation theo **accountId xác định** và kiểm tra credential đúng account khi gửi.
- Không lấy mutation A rồi dùng token hoặc quyền B chỉ vì B đang là tài khoản foreground.
- Khi server cấp remote ID, cập nhật đúng hàng có composite key `(A,N01)`.
- ACK của revision cũ không được đánh dấu revision mới hơn là đã đồng bộ.
- Ghi note local và outbox liên quan trong **Room transaction** để tránh mất mutation.
- Nếu đăng xuất, worker của account đó phải tuân chính sách hủy/defer và bảo mật của sản phẩm.
- Một job unique như `"notes-sync-" + accountId` có thể hữu ích, nhưng uniqueness của WorkManager **không thay thế** truy vấn Room và xác thực phía server.

**Khóa ghép cần xuyên suốt pipeline**, không chỉ ở bảng `notes`. Nếu một data source, outbox hoặc URI điều hướng lại rút khóa còn `N01`, rủi ro đọc/ghi chéo vẫn còn.

## 19. Những test cần có ngoài DAO

Test DAO là điều kiện cần, không phải toàn bộ hệ thống bảo mật đa tài khoản.

| Tầng | Test nên có | Lỗi muốn bắt |
| --- | --- | --- |
| Room Entity + DAO | A:N01 và B:N01 cùng tồn tại. | Khóa chính/unique index sai. |
| DAO update/delete | Chỉ một cặp khóa bị ảnh hưởng. | `WHERE` thiếu accountId. |
| DAO list/Flow | Truy vấn A không chứa hàng B. | Rò dữ liệu trong danh sách. |
| Repository | Session A không truy xuất tùy ý B. | Tin accountId từ nguồn không đáng tin. |
| ViewModel | Chuyển A → B không hiển thị state A. | StateFlow giữ dữ liệu session cũ. |
| Compose | Màn B không render tiêu đề A trong lúc loading. | Lộ thông tin qua UI. |
| Migration | Nâng schema từ khóa đơn sang ghép. | App lỗi mở DB hoặc mất dữ liệu. |
| Foreign key | Xóa A không xóa file của B. | Quan hệ thiếu accountId. |
| WorkManager | Worker A không gửi với credential B. | Đồng bộ chéo tài khoản. |
| Server API | Token A không đọc/sửa dữ liệu B. | Thiếu authorization phía backend. |

### 19.1. Kiểm thử dữ liệu thực tế phải tôn trọng quyền riêng tư

Không sao chép ghi chú thật của người dùng vào test fixture hoặc log CI. Dùng các chuỗi mô phỏng như “Nội dung riêng của A” và “Nội dung riêng của B”. Test thất bại không nên dump dữ liệu nhạy cảm hoặc access token ra log.

### 19.2. Kiểm tra trường hợp tài khoản bị thu hồi quyền

Có thể Room còn cache của B sau khi người dùng đang đăng nhập A. Khóa ghép và DAO scoped giúp tránh query nhầm, nhưng **quyền offline** cần một chính sách rõ. Tùy sản phẩm, cache có thể phải bị xóa, mã hóa, khóa truy cập hoặc chỉ mở khi quyền đã được xác nhận phù hợp. Không suy “có trong Room” đồng nghĩa “được phép xem”.

## 20. Ma trận nghiệm thu DAO theo khóa ghép

Bảng này có thể chuyển thành một bộ test tự động hoặc checklist code review.

| Mã | Dữ liệu đầu vào / hành động | Kỳ vọng |
| --- | --- | --- |
| PK01 | Insert A:N01, B:N01 | Hai hàng cùng tồn tại. |
| PK02 | Insert A:N01 rồi upsert A:N01 | Chỉ một hàng A:N01; B không liên quan. |
| PK03 | Tạo unique index `noteId` toàn cục | Cấu hình đó bị loại khỏi thiết kế. |
| RD01 | Find A:N01 | Trả ghi chú A. |
| RD02 | Find B:N01 | Trả ghi chú B. |
| RD03 | Find A:N99 khi B:N99 có | Trả `null`; không lấy hàng B. |
| LS01 | List A khi A có N01/N02, B có N01 | Danh sách chỉ có N01/N02 của A. |
| LS02 | List B khi A có N01, B có N01 | Danh sách chỉ có N01 của B. |
| UP01 | Update A:N01 | Số hàng ảnh hưởng 1, B:N01 không đổi. |
| UP02 | Update A:N01 khi chỉ B:N01 tồn tại | Số hàng ảnh hưởng 0, B không đổi. |
| DL01 | Delete A:N01 | A bị xóa, B:N01 vẫn còn. |
| DL02 | Delete A:N99 | Không xóa hàng B:N99. |
| FL01 | Observe A, sau đó update A | Flow A phát/cho phép đọc bản mới. |
| FL02 | Update A khi đang observe B | Dữ liệu B không đổi, dù Flow B có thể bị invalidated. |
| AC01 | Chuyển session A → B | UI không hiển thị nội dung A dưới nhãn B. |
| MG01 | Migration schema cũ → composite key | Dữ liệu còn nguyên, Room mở được. |
| FK01 | Xóa A:N01 có attachment | Chỉ attachment A bị cascade; B còn. |
| WK01 | Worker đồng bộ mutation A khi B foreground | Không gửi nội dung A bằng credential B. |

**PASS** không chỉ là “DAO không ném exception”. Các assertion phải chứng minh được **đúng nội dung của đúng cặp khóa** sau từng thao tác.

## 21. Bài thực hành: kiểm thử hai tài khoản trùng N01

### 21.1. Dữ kiện

Một cơ sở dữ liệu Room in-memory được tạo mới với Entity khóa ghép `(accountId,noteId)`. Ban đầu chèn các hàng:

| accountId | noteId | title | body | updatedAtMillis |
| --- | --- | --- | --- | ---: |
| `A` | `N01` | Flow A | A bản 1 | 100 |
| `B` | `N01` | Compose B | B bản 1 | 200 |
| `A` | `N02` | Room A | A bản 2 | 150 |
| `B` | `N03` | State B | B bản 3 | 250 |

**Chuỗi thao tác dưới đây được thực hiện tuần tự trên cùng database**, không phải bốn ca độc lập:

1. `upsert` lại `(A,N01)` với `title = "Flow A mới"`, `body = "A bản 1 mới"`, `updatedAtMillis = 300`.
2. Gọi `updateBody(B,N01,"B bản 1 mới",310)`.
3. Gọi `deleteByKey(A,N02)`.
4. Gọi `updateBody(A,N99,"Không được ghi",400)`.
5. Đọc `findByKey(A,N01)`, `findByKey(B,N01)`, danh sách A/B và đếm theo tài khoản.

Đề bài yêu cầu xét đúng **nội dung và cặp khóa**, không chỉ số hàng tổng cộng.

### 21.2. Nhiệm vụ

1. Tại sao ban đầu có thể lưu cả `(A,N01)` và `(B,N01)` nhưng không thể chèn hai hàng có cùng cặp `(A,N01)`?
2. Sau bước 1, B:N01 có bị đổi title/body không? Vì sao?
3. Bước 2 trả số hàng bị ảnh hưởng là bao nhiêu? Dữ liệu A:N01 ra sao?
4. Bước 3 trả số hàng bị xóa là bao nhiêu? Có xóa B:N01 không?
5. Bước 4 trả `0` hay `1`? Giải thích.
6. Sau toàn bộ bước, danh sách A/B mỗi tài khoản có bao nhiêu hàng và có những `noteId` nào?
7. Viết hai câu SQL cần có cho `findByKey` và `deleteByKey`.
8. Nếu ai đó sửa câu `updateBody` thành `WHERE noteId = :noteId`, test nào sẽ thất bại?
9. Nếu màn hình B đang collect `observeByAccount("B")`, cập nhật A có bắt buộc khiến Flow B **không bao giờ** emit không?
10. Khi người dùng từ A chuyển sang B, UI cần kiểm tra điều gì trước khi render StateFlow đang cache?
11. Nếu app hiện dùng `@PrimaryKey val noteId`, cần những thay đổi schema/migration nào?
12. Nếu có bảng attachment và Worker đồng bộ, các khóa nào cần theo accountId?
13. Đề xuất ít nhất sáu test tự động và một test về logout/đổi account.
14. Có nên cho client đọc B:N01 nếu app đang có phiên xác thực A nhưng deep link gửi `accountId = B` không?

### 21.3. Gợi ý kiểm thử tự viết

Bạn có thể bắt đầu bằng một test trong `NoteDaoCompositeKeyTest`:

```kotlin
@Test
fun practiceSequenceKeepsBothAccountsSeparated() =
    runTest {
        dao.upsert(
            note("A", "N01", "Flow A", "A bản 1", 100L)
        )
        dao.upsert(
            note("B", "N01", "Compose B", "B bản 1", 200L)
        )
        dao.upsert(
            note("A", "N02", "Room A", "A bản 2", 150L)
        )
        dao.upsert(
            note("B", "N03", "State B", "B bản 3", 250L)
        )

        dao.upsert(
            note(
                "A", "N01",
                "Flow A mới", "A bản 1 mới", 300L
            )
        )

        val updatedB = dao.updateBody(
            "B", "N01", "B bản 1 mới", 310L
        )
        val deletedA = dao.deleteByKey("A", "N02")
        val missing = dao.updateBody(
            "A", "N99", "Không được ghi", 400L
        )

        assertEquals(1, updatedB)
        assertEquals(1, deletedA)
        assertEquals(0, missing)

        assertEquals(
            "A bản 1 mới",
            dao.findByKey("A", "N01")?.body
        )
        assertEquals(
            "B bản 1 mới",
            dao.findByKey("B", "N01")?.body
        )

        assertEquals(1, dao.countByAccount("A"))
        assertEquals(2, dao.countByAccount("B"))
    }
```

Phần tự viết thêm nên kiểm tra **đầy đủ** title, body, updatedAtMillis, danh sách ID và `findByKey("A","N02") == null`, không chỉ các assertion có sẵn.

### 21.4. Đáp án tự đối chiếu

<details>
<summary>Xem lời giải và bảng dữ liệu cuối</summary>

**1.** Primary key là **cặp** `(accountId,noteId)`. `(A,N01)` và `(B,N01)` khác nhau; `(A,N01)` lặp lại là cùng một khóa nên upsert cập nhật hàng A.

**2.** B:N01 không đổi ở bước 1. Upsert có primary key `(A,N01)`, không khớp `(B,N01)`.

**3.** `updatedB = 1`. B:N01 được sửa thành “B bản 1 mới”, thời gian 310; A:N01 vẫn giữ dữ liệu đã upsert ở bước 1.

**4.** `deletedA = 1`. Chỉ `(A,N02)` bị xóa. B:N01 không đổi.

**5.** `missing = 0` vì không tồn tại `(A,N99)`. DAO không được cập nhật một hàng `N99` ở tài khoản khác.

**6.** Kết quả cuối:

| accountId | noteId | title | body | updatedAtMillis |
| --- | --- | --- | --- | ---: |
| A | N01 | Flow A mới | A bản 1 mới | 300 |
| B | N01 | Compose B | B bản 1 mới | 310 |
| B | N03 | State B | B bản 3 | 250 |

Danh sách A có **1 hàng N01**. Danh sách B có **2 hàng N01, N03**, theo `updatedAtMillis DESC` thì N01 đứng trước N03. `(A,N02)` đã bị xóa.

**7.** SQL:

```sql
SELECT * FROM notes
WHERE accountId = :accountId AND noteId = :noteId
LIMIT 1;

DELETE FROM notes
WHERE accountId = :accountId AND noteId = :noteId;
```

**8.** `updateBodyAffectsExactlyOneCompositeKey` sẽ phát hiện số hàng cập nhật là 2 và body B bị thay nếu cập nhật N01 theo noteId đơn lẻ. `updateDoesNothingWhenPairDoesNotExist` sẽ phát hiện trường hợp chỉ có B nhưng caller chọn A.

**9.** Không. Room có thể invalidated cả truy vấn liên quan bảng `notes`. Quan trọng là **giá trị bản ghi B vẫn đúng**, không phải cấm mọi emission.

**10.** State phải được gắn accountId và chỉ render khi khớp session đang hoạt động; khi chuyển phiên, hiển thị Loading/SignedOut hoặc state phù hợp cho đến khi có dữ liệu đúng tài khoản.

**11.** Cần migration từ khóa đơn sang khóa ghép, chép dữ liệu còn tồn tại, tái tạo index/foreign keys và test migration với Room schema export. Không thể tự cứu dữ liệu đã bị ghi đè bởi version cũ.

**12.** Attachment dùng foreign key `(accountId,noteId)`. Outbox lưu accountId, mutation ID và noteId; Worker chọn credential và mutation theo account.

**13.** Các test cần có: chèn A/B N01, đọc hai cặp, upsert A không sửa B, UPDATE A và B độc lập, DELETE A không xóa B, list/Flow chỉ có hàng đúng account, migration, foreign key và account switch.

**14.** Không. Deep link là dữ liệu không tin cậy. Repository/server phải xác minh quyền của phiên hiện tại; không để người dùng A tự yêu cầu dữ liệu B chỉ bằng cách thay tham số accountId.

</details>

## 22. Sai lầm thường gặp và cách phát hiện

| Sai lầm | Hậu quả | Test hoặc cách khắc phục |
| --- | --- | --- |
| Đặt `@PrimaryKey` riêng trên `noteId` | A và B không thể cùng lưu N01. | Test `twoAccountsCanStoreSameNoteId`. |
| Thêm unique index toàn cục trên `noteId` | Chèn B:N01 thất bại. | Kiểm tra schema/index và test hai account. |
| `findByKey` thiếu accountId | Lấy nội dung B khi đang ở A hoặc ngược lại. | Test hai hàng cùng ID, đảo thứ tự insert. |
| `UPDATE` chỉ dùng `noteId` | Sửa cả A và B. | Assert số hàng 1 và dữ liệu B nguyên vẹn. |
| `DELETE` chỉ dùng `noteId` | Xóa cả A và B. | Assert số hàng 1 và B vẫn còn. |
| Danh sách không lọc accountId | UI A lộ tiêu đề B. | Test `observeByAccount` với fixture A/B. |
| Chỉ kiểm tra `non-null` mà không so nội dung | Test xanh dù lấy nhầm account. | Dùng title/body khác nhau và assert cụ thể. |
| Test chỉ có một account | Không phát hiện xung đột cross-account. | Luôn dùng A:N01 và B:N01. |
| Test chỉ dùng fake list | Không kiểm tra SQLite PK và SQL WHERE thật. | Instrumented Room in-memory test. |
| Khẳng định Flow B không emit sau update A | Test hiểu sai table invalidation. | Assert kết quả/dữ liệu B, không cấm emission. |
| StateFlow giữ danh sách A trong khi session đã sang B | UI có thể lóe nội dung của A. | State có accountId, guard khi render, test account switching. |
| Tin accountId lấy từ URL | Caller tự chọn dữ liệu của account khác. | Repository dùng identity được xác thực. |
| Đổi Entity mà quên migration | Room từ chối mở DB cũ hoặc mất dữ liệu. | Migration tests từ version đã phát hành. |
| Foreign key chỉ tham chiếu noteId | Attachment bị gắn/xóa nhầm. | Composite foreign key và cascade tests. |
| Worker dùng token tài khoản foreground cho mọi item | Đồng bộ dữ liệu A vào B. | Outbox/credential scoped theo account. |
| Xóa toàn bảng khi logout A | Cache B cũng mất ngoài ý muốn. | Test xóa cache theo account. |
| Cho rằng khóa ghép là cơ chế bảo mật hoàn chỉnh | SQL đúng vẫn có thể lộ dữ liệu qua API/Repository. | Authorization/session enforcement và test server. |

## 23. Checklist trước khi phát hành

- [ ] `accountId` và `noteId` được xác định là cặp khóa logic của ghi chú.
- [ ] `@Entity(primaryKeys = ["accountId", "noteId"])` khai báo đúng.
- [ ] Không có unique index riêng trên `noteId` khi hợp đồng cho phép trùng giữa account.
- [ ] Khóa không null/rỗng, có quy tắc canonicalization phù hợp.
- [ ] DAO `SELECT` một ghi chú lọc **cả accountId và noteId**.
- [ ] DAO `UPDATE` và `DELETE` cũng lọc cả hai khóa, trả row count.
- [ ] Các truy vấn list/search/aggregate đều giới hạn account có chủ đích.
- [ ] Test Room in-memory dùng **A:N01 và B:N01** với nội dung phân biệt.
- [ ] Test cùng lúc các assertion “đúng account thay đổi” và “account kia không đổi”.
- [ ] Test cặp khóa không tồn tại trả `null`/`0`, không lấy nhầm hàng người khác.
- [ ] Test upsert không tạo bản ghi trùng cùng composite key.
- [ ] Test `Flow` cho danh sách theo account và dữ liệu sau update.
- [ ] Không giả định table invalidation chỉ emit cho hàng bị sửa.
- [ ] ViewModel/Compose không render state của account cũ dưới session mới.
- [ ] AccountId dùng từ session được xác thực; deep link không tự cấp quyền.
- [ ] Repository/server kiểm tra authorization và chính sách offline cache.
- [ ] Các bảng con tham chiếu composite key đầy đủ.
- [ ] Outbox/WorkManager giữ account scope, mutation/revision và credential đúng.
- [ ] Migration có kiểm thử từ những version đã phát hành.
- [ ] Không dùng destructive migration để che lỗi schema trên dữ liệu quan trọng.
- [ ] Test case logout/switch account và account B vẫn còn dữ liệu theo chính sách.
- [ ] CI chạy test DAO trên emulator/thiết bị phù hợp; không dựa vào fake DAO duy nhất.
- [ ] Test data không chứa ghi chú hoặc token thật của người dùng.
- [ ] Trước khi phát hành Google Play, kiểm tra thêm các luồng đa tài khoản và restore dữ liệu quan trọng.

## 24. Tài liệu tham khảo

- [Android Developers — Room entities](https://developer.android.com/training/data-storage/room/defining-data): khóa chính và ràng buộc Entity.
- [Android Developers — Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): `@Query`, `@Insert`, `@Update` và truy cập dữ liệu.
- [Android Developers — Test Room database](https://developer.android.com/training/data-storage/room/testing-db): in-memory database, DAO integration tests.
- [Android Developers — Room relationships](https://developer.android.com/training/data-storage/room/relationships): quan hệ bảng và khóa ngoại.
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): thay đổi schema và migration tests.
- [Android Developers — Asynchronous DAO queries](https://developer.android.com/training/data-storage/room/async-queries): `suspend`, `Flow` và truy vấn quan sát.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): Repository và nguồn dữ liệu.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): cache Room và đồng bộ offline.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): quan sát state và cập nhật UI.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ có kiểm soát trong nền.
- [Kotlin Coroutines — Testing](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest` và coroutine test.
- [SQLite — Composite primary key](https://www.sqlite.org/lang_createtable.html): cú pháp và ý nghĩa ràng buộc primary key trong SQLite.

**Ghi nhớ:** `N01` không đủ định danh một ghi chú trong hệ thống mà ID chỉ duy nhất **trong từng tài khoản**. **`(A,N01)` và `(B,N01)` phải là hai hàng Room độc lập.** Hãy khai báo khóa chính ghép, viết mọi câu DAO theo đủ hai khóa và kiểm thử trên SQLite thật với fixture có trùng `N01`. Sau đó bảo vệ ranh giới account ở Repository, ViewModel/Compose và WorkManager để dữ liệu A không rò vào B khi người dùng chuyển phiên hoặc đồng bộ offline.
