# Kiểm thử DAO với từ khóa tiếng Việt có dấu, tiêu đề trùng và ghi chú đã lưu trữ

Một ứng dụng ghi chú offline-first dùng **Kotlin**, **Jetpack Compose**, **ViewModel/StateFlow**, **Room** và **WorkManager** có màn hình tìm kiếm ghi chú. Người dùng nhập **“ca phe”** nhưng muốn tìm được ghi chú **“Cà phê sáng”**; đồng thời có thể có **hai ghi chú khác nhau cùng tiêu đề** và một ghi chú **đã lưu trữ (archived)** không được xuất hiện trong kết quả mặc định. Nếu chỉ thử DAO bằng dữ liệu tiếng Anh “Hello”, một note và không có trạng thái lưu trữ, các lỗi này rất dễ lọt sang sản phẩm thật.

Bài thuộc chương **Kiểm thử dữ liệu** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Ta sẽ xây một schema Room nhỏ, một chính sách tìm kiếm được mô tả rõ ràng, và bộ kiểm thử đọc/ghi bằng **SQLite thật trên Android**, thay vì mock DAO để “test chính mình”. Các ví dụ tập trung vào hành vi có thể chứng minh: **Unicode tiếng Việt**, **tiêu đề trùng**, **ghi chú ACTIVE/ARCHIVED/DELETED**, **phạm vi tài khoản**, **escape từ khóa SQL**, **thứ tự kết quả**, **Flow invalidation** và **khả năng bảo toàn dữ liệu sau cập nhật**.

> **Mấu chốt:** Room chỉ thực thi câu SQL và ánh xạ dữ liệu. Nó không tự hiểu “không dấu”, không bảo đảm tìm theo Unicode theo kỳ vọng người Việt, và không tự suy rằng “đã lưu trữ” phải bị loại khỏi mọi truy vấn. **Chính sách nào được yêu cầu thì phải hiện diện trong DAO, dữ liệu chuẩn hóa và phép kiểm thử.**

## 1. Kết quả học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt kiểm thử **DAO thật** với mock repository hoặc kiểm thử UI.
2. Đưa yêu cầu người dùng vào các **bất biến tìm kiếm** có thể assert.
3. Giải thích vì sao `SQLite LIKE` không tự bảo đảm tìm kiếm tiếng Việt không dấu, NFC/NFD tương đương hay Unicode case folding đầy đủ.
4. Xây trường **search key** tách khỏi title/body hiển thị, có xử lý dấu tiếng Việt và chữ `đ/Đ`.
5. Escape các ký tự `%`, `_` và ký tự escape để từ khóa người dùng được hiểu là **literal**, không phải wildcard.
6. Kiểm tra tiêu đề **có thể trùng** nhưng ghi chú vẫn phân biệt bằng khóa ổn định.
7. Kiểm mặc định chỉ hiện `ACTIVE`, không hiện `ARCHIVED` hoặc `DELETED` trong tìm kiếm thông thường.
8. Kiểm người dùng mở bộ lọc “Đã lưu trữ” chỉ thấy ghi chú thuộc **đúng tài khoản**.
9. Kiểm thứ tự `updatedAt` khi bằng nhau có tie-breaker để không đảo kết quả.
10. Dùng `Room.inMemoryDatabaseBuilder`, `AndroidJUnit4` và các hàm DAO `suspend` trong instrumentation test.
11. Kiểm `Flow` phát kết quả mới khi insert, sửa tiêu đề, archive/unarchive và delete.
12. Kiểm thao tác sửa tiêu đề cập nhật **cả raw title lẫn search key**, không để dữ liệu tìm kiếm cũ.
13. Kiểm transaction, rollback, conflict policy và hành vi idempotent của thao tác archive.
14. Phân biệt bài test DAO với migration test, WorkManager test, Compose UI test và server sync test.
15. Tạo ma trận đầu vào có dấu/kết hợp dấu, ký tự đặc biệt, account A/B, duplicate title và ghi chú đã lưu trữ.
16. Nhận biết giới hạn index khi truy vấn `LIKE '%keyword%'`, cách đo hiệu năng mà không đánh đổi độ chính xác.
17. Viết test giúp phát hiện lỗi phân quyền cục bộ và không tự coi Room filter là đủ thay thế ủy quyền trên server.

## 2. Bài toán xuyên suốt: tìm ghi chú tiếng Việt

Giả sử ứng dụng có hai tài khoản và các bản ghi:

| Account | noteId | Title hiển thị | Status | updatedAt |
| --- | --- | --- | --- | --- |
| A | `n-01` | “Cà phê sáng” | ACTIVE | 2000 |
| A | `n-02` | “Cà phê sáng” | ACTIVE | 2000 |
| A | `n-03` | “Cà phê với bạn” | ARCHIVED | 3000 |
| A | `n-04` | “Điện thoại cũ” | ACTIVE | 1500 |
| A | `n-05` | “Hà Nội” | DELETED | 4000 |
| B | `n-01` | “Cà phê sáng” | ACTIVE | 5000 |
| A | `n-06` | “Danh_sách 100%” | ACTIVE | 1000 |

Giả định `updatedAt` là số nguyên timestamp do test kiểm soát; đơn vị không quan trọng cho việc so thứ tự, miễn mọi row dùng cùng đơn vị.

### Các yêu cầu cần được kiểm chứng

- Tài khoản **A** tìm `ca phe`, mặc định chỉ thấy `n-01` và `n-02`, **không thấy n-03 đã archived** và không thấy `B/n-01`.
- A tìm `cà phê`, `CÀ PHÊ` hoặc các dạng Unicode tổ hợp/được dựng sẵn cũng ra cùng nhóm như `ca phe`, theo **chính sách chuẩn hóa được cài**.
- Hai tiêu đề “Cà phê sáng” **không bị gộp thành một row**.
- Khi archive `A/n-02`, tìm kiếm mặc định chỉ còn `A/n-01`; màn archived nhìn thấy `n-02` và `n-03`.
- Khi unarchive `A/n-02`, note có mặt lại; ID và nội dung được bảo toàn.
- Tìm `100%` hoặc `Danh_sách` **không được hiểu ký tự %/_ là wildcard**.
- Nếu hai row cùng timestamp, thứ tự vẫn ổn định theo `noteId`.
- Không có truy vấn nào trả note của B chỉ vì `noteId` hoặc title trùng với A.

Những điều kiện này là **đặc tả hành vi**, không nên chỉ kiểm bằng screenshot.

## 3. DAO test kiểm điều gì?

`DAO = Data Access Object` do Room sinh implementation từ `@Dao`, `@Query`, `@Insert` và những annotation khác. Một DAO test tốt dùng **SQLite thực tế** và kiểm observable behavior:

- Insert row thành công hay bị từ chối đúng khóa.
- SQL WHERE có áp dụng account/status.
- SQL ORDER BY có ổn định.
- LIKE literal có xử lý wildcard.
- Mapping sang entity có giữ Unicode và timestamp.
- UPDATE có đúng số row bị ảnh hưởng.
- Flow có phát sau invalidation không.
- Transaction có rollback khi một bước lỗi không.

### Các tầng test khác nhau

| Tầng | Nên kiểm | Không chứng minh |
| --- | --- | --- |
| Hàm normalize/escape thuần Kotlin | Đúng quy tắc biến đổi Unicode và literal pattern | SQL thật có dùng trường này |
| DAO instrumentation | SQL thực, mapping, index, WHERE/ORDER, Flow | API server, quyền truy cập mạng |
| Repository test | Transaction nghiệp vụ, search key cập nhật, outbox | Toàn bộ giao diện Compose |
| WorkManager test | Lịch đồng bộ, retry, kết quả Worker | Điều kiện trạng thái archive trong DAO nếu chỉ mock DAO |
| Migration test | Dữ liệu từ schema cũ được chuyển giữ nguyên | Unicode behavior nếu fixture không có tiếng Việt |
| Compose UI test | Nhập từ khóa, chọn filter, hiển thị kết quả | SQL đúng nếu fake repository đã trả dữ liệu giả |

**Điểm quan trọng:** test một mock `NoteDao` do bạn tự cài không xác minh SQL annotation của Room; với bài này, các test trọng tâm phải thực thi câu SQL thật trên môi trường Android.

## 4. Mô hình dữ liệu: khóa ghi chú không phải tiêu đề

Một người có thể tạo hai ghi chú cùng title vì chúng khác nội dung, thời điểm hoặc ngữ cảnh.

Sai nếu schema đặt:

```kotlin
@Entity
data class NoteWrong(
    @PrimaryKey val title: String,
    val body: String
)
```

Với thiết kế đó, bản ghi có title trùng có thể gây xung đột hoặc bị overwrite tùy insert policy. Người dùng mất ghi chú mặc dù về nghiệp vụ chúng là hai thực thể khác nhau.

### Dùng khóa ghép theo tài khoản + ID

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "state", "updatedAtMillis"]),
        Index(value = ["accountId", "state", "titleSearchKey"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val titleSearchKey: String,
    val bodySearchKey: String,
    val state: String,
    val createdAtMillis: Long,
    val updatedAtMillis: Long
)
```

Ở bài này, `state` dùng các giá trị chính xác:

```text
ACTIVE   : ghi chú đang sử dụng
ARCHIVED : ghi chú đã lưu trữ, có thể khôi phục
DELETED  : tombstone hoặc trạng thái đã xóa mềm
```

Trong sản phẩm, có thể dùng enum với type converter/constraint kiểm hợp lệ. Không nên để trạng thái sai chính tả `ARCHIVE` lọt vào database và biến mất khỏi mọi filter.

### Invariant schema

```text
PRIMARY KEY = (accountId, noteId)
NOT UNIQUE(title)
NOT UNIQUE(titleSearchKey)
```

**Index `titleSearchKey` ở đây không phải unique index.** Hai note trùng title/raw/search key phải được phép tồn tại.

## 5. Unicode: cùng chữ trông giống nhau có thể khác chuỗi

Ví dụ chữ “à” có thể được biểu diễn bằng:

- Unicode dựng sẵn `U+00E0`: `à`.
- Unicode tổ hợp: `a` + dấu huyền `U+0300`.

Hai chuỗi có thể hiển thị giống nhau nhưng **không có cùng chuỗi code point**. Nếu DAO tìm bằng so sánh literal không chuẩn hóa, một kết quả dễ bị bỏ sót.

### Thêm dấu tiếng Việt

Cụm `“Cà phê”` và `“ca phe”` có thể được xem là tương đương trong **tìm kiếm không dấu**, nhưng không tương đương về dữ liệu hiển thị. Không được sửa mất dấu title gốc để tiện tìm kiếm.

### Chữ `đ` là trường hợp riêng

`Normalizer.Form.NFD` phân tách nhiều nguyên âm có dấu, nhưng **không tự biến chữ đ thành d**. Nếu sản phẩm muốn tìm `“điện thoại”` bằng `“dien thoai”`, cần quy tắc riêng cho `Đ/đ`.

### Case folding

SQLite `LIKE` thường có cách case-insensitive chỉ được bảo đảm đối với **ASCII** ở cấu hình mặc định; không nên dựa vào `LOWER()` hay `COLLATE NOCASE` của SQLite để biến toàn bộ chữ có dấu thành một khóa tìm kiếm tiếng Việt đúng ý sản phẩm.

**Giải pháp trong bài:** tạo **search key** từ raw title/body ở tầng Kotlin khi ghi/sửa; chuẩn hóa query bằng **cùng một hàm**.

## 6. Chính sách tìm kiếm: định nghĩa rõ, không suy từ “thông minh”

Ta chọn quy tắc minh họa sau:

1. Giữ nguyên `title` và `body` để hiển thị/đồng bộ.
2. Chuẩn hóa search key bằng **Unicode NFD**.
3. Xóa các ký tự thuộc nhóm Unicode **combining mark**.
4. Thay `đ/Đ` thành `d/D`.
5. Chuyển chữ về lowercase bằng `Locale.ROOT`.
6. Chuẩn hóa khoảng trắng liên tiếp thành một space và trim đầu/cuối.
7. Tìm chuỗi con bằng SQL `LIKE` trên search key đã chuẩn hóa.
8. Escape `%`, `_`, `!` để query được hiểu là literal.
9. Mặc định tìm **chỉ ACTIVE** trong đúng một account.
10. Chỉ khi người dùng chọn filter archived mới tìm **chỉ ARCHIVED**, không nhầm với DELETED.

### Ví dụ mong đợi

| Raw | Search key |
| --- | --- |
| `Cà phê sáng` | `ca phe sang` |
| `ĐIỆN THOẠI` | `dien thoai` |
| `Thủy điện` | `thuy dien` |
| `Thuỷ điện` | `thuy dien` |
| `Hà Nội` | `ha noi` |
| `Học tập` (dạng tổ hợp) | `hoc tap` |
| `Dữ liệu – Room` | `du lieu – room` |
| `Danh_sách 100%` | `danh_sach 100%` |

Đây là **tìm kiếm không dấu kiểu đơn giản**, không phải bộ máy tìm kiếm ngôn ngữ Việt hoàn chỉnh. Nó không tự tạo từ đồng nghĩa, token stemming, thứ tự từ bất kỳ, fuzzy match hoặc khả năng tìm “cà-phê” bằng “cà phê” khi dấu nối khác khoảng trắng.

## 7. Hàm chuẩn hóa tiếng Việt có thể kiểm thử độc lập

```kotlin
import java.text.Normalizer
import java.util.Locale

object VietnameseSearchNormalizer {
    private val combiningMarks =
        Regex("\\p{M}+")
    private val whitespace =
        Regex("\\s+")

    fun normalize(raw: String): String {
        val decomposed =
            Normalizer.normalize(
                raw,
                Normalizer.Form.NFD
            )

        return decomposed
            .replace(combiningMarks, "")
            .replace('đ', 'd')
            .replace('Đ', 'D')
            .lowercase(Locale.ROOT)
            .replace(whitespace, " ")
            .trim()
    }
}
```

### Vì sao phải dùng `Locale.ROOT`?

Tìm kiếm nội bộ trong database cần kết quả nhất quán, không đổi tùy ngôn ngữ của thiết bị. Một số phép thay đổi chữ hoa/thường có kết quả phụ thuộc locale. `Locale.ROOT` giúp giảm biến thiên và phù hợp với mục tiêu normalize kỹ thuật, dù không thay thế đầy đủ Unicode case-folding.

### Vì sao không chỉ dùng `lowercase()`?

`"Cà phê".lowercase()` vẫn còn dấu, không khớp `"ca phe"`. Muốn hỗ trợ không dấu cần các bước NFD/xóa mark/chữ đ được thiết kế trước.

### Quy tắc bảo toàn dữ liệu

`titleSearchKey` và `bodySearchKey` là cột **phát sinh**, không phải bản sao dùng hiển thị. Chuyển tiêu đề `“ĐẶNG”` thành `“dang”` trong cột search key là hợp lệ; ghi đè `title = "dang"` làm mất dấu là lỗi dữ liệu.

## 8. Unit test cho normalization

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class VietnameseSearchNormalizerTest {

    @Test
    fun removesVietnameseToneAndDiacritics() {
        assertEquals(
            "ca phe sang",
            VietnameseSearchNormalizer.normalize(
                "Cà phê sáng"
            )
        )
    }

    @Test
    fun mapsUppercaseDStrokeToD() {
        assertEquals(
            "dien thoai",
            VietnameseSearchNormalizer.normalize(
                "ĐIỆN THOẠI"
            )
        )
    }

    @Test
    fun canonicalVariantsAreEquivalent() {
        val precomposed = "Hà Nội"
        val decomposed = "Hà Nội"

        assertEquals(
            VietnameseSearchNormalizer.normalize(
                precomposed
            ),
            VietnameseSearchNormalizer.normalize(
                decomposed
            )
        )
    }

    @Test
    fun normalizesAlternativeTonePlacements() {
        assertEquals(
            VietnameseSearchNormalizer.normalize(
                "Thuỷ điện"
            ),
            VietnameseSearchNormalizer.normalize(
                "Thủy điện"
            )
        )
    }

    @Test
    fun collapsesWhitespaceButPreservesRawSeparators() {
        assertEquals(
            "du lieu – room",
            VietnameseSearchNormalizer.normalize(
                "  Dữ   liệu   –  Room  "
            )
        )
    }
}
```

### Giới hạn cần ghi nhớ

- Unit test chỉ xác nhận **hàm Kotlin**, chưa chứng minh DAO đang dùng search key.
- Chuỗi mẫu tổ hợp trong source phải thật sự chứa các code point tổ hợp; có thể bổ sung test xây explicit `"\u0061\u0300"` nếu editor tự normalize khi lưu.
- Hàm xóa Unicode marks rộng, nên có thể thay đổi nghĩa của một số ngôn ngữ ngoài tiếng Việt. Với sản phẩm đa ngôn ngữ, định nghĩa policy riêng và kiểm test corpus.
- Tên `VietnameseSearchNormalizer` không có nghĩa nó giải quyết dấu câu, từ đồng nghĩa, typo hay fuzzy searching.

## 9. Escape ký tự % và _ trong SQLite LIKE

SQLite `LIKE` có ký tự đại diện:

- `%` khớp **0 hoặc nhiều ký tự**.
- `_` khớp **đúng một ký tự**.
- Nếu dùng `ESCAPE '!'`, ký tự `!` đứng trước một ký tự đặc biệt để hiểu nó là literal.

Giả sử người dùng tìm đúng `“100%”`. Nếu app tạo mẫu `"%100%%"`, dấu `%` của user sẽ được hiểu như wildcard, làm xuất hiện kết quả không phù hợp.

### Hàm escape một chuỗi đã normalize

```kotlin
object SearchLikePattern {
    fun containsLiteral(rawQuery: String): String? {
        val normalized =
            VietnameseSearchNormalizer.normalize(rawQuery)

        if (normalized.isEmpty()) return null

        return buildString {
            append('%')
            normalized.forEach { char ->
                if (
                    char == '%' ||
                    char == '_' ||
                    char == '!'
                ) {
                    append('!')
                }
                append(char)
            }
            append('%')
        }
    }
}
```

Ví dụ:

| Query | SQL pattern |
| --- | --- |
| `ca phe` | `%ca phe%` |
| `100%` | `%100!%%` |
| `danh_sach` | `%danh!_sach%` |
| `a!b` | `%a!!b%` |
| `""` hoặc chỉ space | `null` |

### Hai điều kiện cùng bắt buộc

1. Sử dụng **parameter binding** `LIKE :pattern`, không ghép chuỗi input vào raw SQL.
2. Trong SQL có **`ESCAPE '!'`** tương ứng cách escape ở Kotlin.

Nếu thiếu (2), `!` có thể trở thành ký tự thường và kết quả search literal sai. Nếu thiếu (1), ứng dụng có rủi ro SQL injection khi tự ghép query.

## 10. Test hàm tạo LIKE pattern

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SearchLikePatternTest {

    @Test
    fun wrapsNormalizedTextWithContainsWildcard() {
        assertEquals(
            "%ca phe%",
            SearchLikePattern.containsLiteral(
                "Cà Phê"
            )
        )
    }

    @Test
    fun escapesLiteralPercent() {
        assertEquals(
            "%100!%%",
            SearchLikePattern.containsLiteral(
                "100%"
            )
        )
    }

    @Test
    fun escapesLiteralUnderscore() {
        assertEquals(
            "%danh!_sach%",
            SearchLikePattern.containsLiteral(
                "Danh_sách"
            )
        )
    }

    @Test
    fun escapesTheEscapeCharacterItself() {
        assertEquals(
            "%a!!b%",
            SearchLikePattern.containsLiteral(
                "a!b"
            )
        )
    }

    @Test
    fun blankQueryMeansNoSearchFilter() {
        assertNull(
            SearchLikePattern.containsLiteral("   ")
        )
    }
}
```

**Không để một unit test pattern đẹp đánh lừa rằng SQL đã đúng.** Phần instrumentation sẽ lưu dữ liệu thật rồi thử search `"100%"`, `"danh_sách"` và `"a!b"` với các row dễ gây false positive.

## 11. Khởi tạo entity đúng từ đầu

Thay vì bắt Activity điền `titleSearchKey` bằng tay, dùng factory:

```kotlin
fun newNote(
    accountId: String,
    noteId: String,
    title: String,
    body: String = "",
    state: String = "ACTIVE",
    createdAtMillis: Long = 1000L,
    updatedAtMillis: Long = createdAtMillis
): NoteEntity {
    require(accountId.isNotBlank())
    require(noteId.isNotBlank())
    require(state in setOf(
        "ACTIVE",
        "ARCHIVED",
        "DELETED"
    ))

    return NoteEntity(
        accountId = accountId,
        noteId = noteId,
        title = title,
        body = body,
        titleSearchKey =
            VietnameseSearchNormalizer.normalize(title),
        bodySearchKey =
            VietnameseSearchNormalizer.normalize(body),
        state = state,
        createdAtMillis = createdAtMillis,
        updatedAtMillis = updatedAtMillis
    )
}
```

### Bất biến của factory

```text
note.titleSearchKey ==
    normalize(note.title)

note.bodySearchKey ==
    normalize(note.body)
```

**Nhưng factory không tự bảo đảm mọi UPDATE sau này duy trì invariant.** Nếu API cho ghi trực tiếp `@Update(note)` hoặc SQL update raw title mà quên search key, DAO có thể search sai. Cần đặt đường ghi/sửa trong repository hoặc transaction có kiểm thử.

## 12. DAO tìm ghi chú ACTIVE

Tạo DAO với truy vấn mặc định chỉ tìm ghi chú đang hoạt động trong một account.

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND state = 'ACTIVE'
          AND (
              :pattern IS NULL
              OR titleSearchKey LIKE :pattern ESCAPE '!'
              OR bodySearchKey LIKE :pattern ESCAPE '!'
          )
        ORDER BY updatedAtMillis DESC, noteId ASC
        """
    )
    suspend fun searchActive(
        accountId: String,
        pattern: String?
    ): List<NoteEntity>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND state = 'ACTIVE'
          AND (
              :pattern IS NULL
              OR titleSearchKey LIKE :pattern ESCAPE '!'
              OR bodySearchKey LIKE :pattern ESCAPE '!'
          )
        ORDER BY updatedAtMillis DESC, noteId ASC
        """
    )
    fun observeActive(
        accountId: String,
        pattern: String?
    ): Flow<List<NoteEntity>>
}
```

### Điều DAO cố ý làm

- `accountId` là tham số bắt buộc, không có search toàn bộ tài khoản.
- `state = 'ACTIVE'` nằm trong SQL, không ẩn bằng một filter ở Compose.
- `NULL pattern` có nghĩa “hiện toàn bộ note ACTIVE của account”.
- Pattern được chuẩn hóa/escape trước khi gọi DAO.
- `ORDER BY updatedAtMillis DESC, noteId ASC` giải quyết tình huống timestamp bằng nhau.
- `INSERT ABORT` làm lộ xung đột khóa note thật; không âm thầm ghi đè.

### Điều DAO không làm

- Không tự loại duplicate title.
- Không tự ghép dữ liệu nhiều account.
- Không tự cấp quyền server.
- Không tối ưu full-text search phức tạp.
- Không tự điều chỉnh search key khi title/body bị sửa từ code ngoài.

## 13. DAO cho màn hình Archived và tombstone

Một màn “Đã lưu trữ” không phải màn “Thùng rác”. Hai trạng thái cần truy vấn tách biệt.

```kotlin
@Dao
interface ArchivedNoteReadDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND state = 'ARCHIVED'
          AND (
              :pattern IS NULL
              OR titleSearchKey LIKE :pattern ESCAPE '!'
              OR bodySearchKey LIKE :pattern ESCAPE '!'
          )
        ORDER BY updatedAtMillis DESC, noteId ASC
        """
    )
    suspend fun searchArchived(
        accountId: String,
        pattern: String?
    ): List<NoteEntity>
}
```

Nếu ứng dụng có màn Thùng rác, tạo DAO/filter riêng cho `DELETED` theo chính sách, không gộp archived và deleted vì cả hai “không còn xuất hiện trong danh sách thường”.

### Trường hợp “Tìm trong tất cả”

Nếu UX cho phép người dùng chọn “Bao gồm đã lưu trữ”, hãy định nghĩa phạm vi **ACTIVE + ARCHIVED** rõ ràng, vẫn loại `DELETED`. Tránh viết `WHERE state != 'DELETED'` nếu tồn tại những state khác (ví dụ `QUARANTINED`) không được phép hiển thị.

## 14. DAO cập nhật trạng thái Archived/Active idempotent

Thêm method vào `NoteDao` theo thiết kế (đặt trong cùng interface khi triển khai):

```kotlin
@Query(
    """
    UPDATE notes
    SET state = 'ARCHIVED',
        updatedAtMillis = :updatedAt
    WHERE accountId = :accountId
      AND noteId = :noteId
      AND state = 'ACTIVE'
    """
)
suspend fun archiveIfActive(
    accountId: String,
    noteId: String,
    updatedAt: Long
): Int

@Query(
    """
    UPDATE notes
    SET state = 'ACTIVE',
        updatedAtMillis = :updatedAt
    WHERE accountId = :accountId
      AND noteId = :noteId
      AND state = 'ARCHIVED'
    """
)
suspend fun unarchiveIfArchived(
    accountId: String,
    noteId: String,
    updatedAt: Long
): Int
```

> Các `@Query` trên là **method để thêm vào interface `NoteDao`**, không phải những function top-level có thể đặt riêng ngoài `@Dao`. Trong dự án thật, đặt chúng cùng các khai báo của interface ở mục trước.

### Giá trị trả về có nghĩa

`Int` là số row chịu tác động:

- Archive note ACTIVE hiện có: mong đợi `1`.
- Archive lần thứ hai: mong đợi `0`; không tạo thay đổi mới.
- Archive note đã DELETED: mong đợi `0`.
- Archive note A bằng account B: mong đợi `0`.
- Unarchive note ARCHIVED đúng account: mong đợi `1`.

**Test idempotent** không chỉ đếm số row. Nên kiểm note ID, title/body, timestamp và search key vẫn nguyên vẹn theo policy.

## 15. DAO sửa title/body phải sửa search key cùng lúc

Nếu UI đổi title `“Cà phê sáng”` thành `“Điện thoại mới”` nhưng `titleSearchKey` vẫn là `"ca phe sang"`, query cũ sẽ cho kết quả sai.

Thêm các method sau vào `NoteDao`:

```kotlin
@Query(
    """
    UPDATE notes
    SET title = :rawTitle,
        titleSearchKey = :normalizedTitle,
        updatedAtMillis = :updatedAt
    WHERE accountId = :accountId
      AND noteId = :noteId
      AND state IN ('ACTIVE', 'ARCHIVED')
    """
)
suspend fun renameNote(
    accountId: String,
    noteId: String,
    rawTitle: String,
    normalizedTitle: String,
    updatedAt: Long
): Int

@Query(
    """
    UPDATE notes
    SET body = :rawBody,
        bodySearchKey = :normalizedBody,
        updatedAtMillis = :updatedAt
    WHERE accountId = :accountId
      AND noteId = :noteId
      AND state IN ('ACTIVE', 'ARCHIVED')
    """
)
suspend fun editBody(
    accountId: String,
    noteId: String,
    rawBody: String,
    normalizedBody: String,
    updatedAt: Long
): Int
```

### Repository áp invariant

```kotlin
class NoteEditorRepository(
    private val dao: NoteDao
) {
    suspend fun rename(
        accountId: String,
        noteId: String,
        newTitle: String,
        updatedAt: Long
    ): Boolean {
        val changed = dao.renameNote(
            accountId = accountId,
            noteId = noteId,
            rawTitle = newTitle,
            normalizedTitle =
                VietnameseSearchNormalizer.normalize(newTitle),
            updatedAt = updatedAt
        )
        return changed == 1
    }
}
```

**Tuy nhiên:** ví dụ chưa xử lý optimistic concurrency, outbox hoặc server revision. Khi app đồng bộ ngoại tuyến, mọi sửa ghi chú cần bảo toàn invariant của chính ứng dụng, thường thêm transaction note + outbox.

## 16. Vì sao dùng timestamp cố định trong test?

Một test chỉ dùng `System.currentTimeMillis()` có thể trở nên không ổn định:

- Hai insert liên tiếp xảy ra trong cùng millisecond.
- Thiết bị/emulator có độ phân giải thời gian khác.
- Màn sort thay đổi theo tốc độ CPU.
- Sau retry, timestamp thay đổi ngoài mong đợi.

### Dữ liệu điều khiển hoàn toàn

```kotlin
val first = newNote(
    accountId = "A",
    noteId = "n-01",
    title = "Cà phê sáng",
    updatedAtMillis = 2_000L
)

val second = newNote(
    accountId = "A",
    noteId = "n-02",
    title = "Cà phê sáng",
    updatedAtMillis = 2_000L
)
```

Test hai row cùng timestamp để chứng minh `ORDER BY ... noteId ASC` là tie-breaker thật. Nếu test chỉ có timestamps khác nhau, thiếu `noteId ASC` vẫn có thể vô tình cho ra thứ tự mong muốn.

## 17. Không dùng title làm khóa của Compose LazyColumn

DAO có thể trả hai row cùng title. Nếu Compose UI dùng:

```kotlin
LazyColumn {
    items(
        notes,
        key = { it.title } // SAI nếu title trùng.
    ) { note ->
        Text(note.title)
    }
}
```

Hai phần tử có key trùng sẽ gây lỗi hoặc nhận state không đúng khi Compose cập nhật. Key cần duy nhất trong danh sách:

```kotlin
LazyColumn {
    items(
        notes,
        key = { "${it.accountId}:${it.noteId}" }
    ) { note ->
        Text(note.title)
    }
}
```

Tầng DAO test phải chứng minh **cả hai row còn tồn tại**. Tầng Compose UI test tiếp tục chứng minh UI dùng khóa ổn định; một lỗi ở tầng này không nên chữa bằng `SELECT DISTINCT title` làm mất ghi chú.

## 18. Chống lỗi SQL injection và wildcard match

Sai:

```kotlin
val sql =
    "SELECT * FROM notes WHERE titleSearchKey LIKE '%$query%'"
```

Đây là ví dụ **mã sai**: ghép input vào SQL string có thể tạo SQL injection và xử lý ký tự đặc biệt sai.

Đúng là DAO:

```kotlin
@Query(
    """
    SELECT * FROM notes
    WHERE accountId = :accountId
      AND state = 'ACTIVE'
      AND titleSearchKey LIKE :pattern ESCAPE '!'
    """
)
suspend fun searchTitleOnly(
    accountId: String,
    pattern: String
): List<NoteEntity>
```

Với `pattern` do `SearchLikePattern.containsLiteral(userQuery)` tạo ra, SQL driver binding tham số chứ không diễn giải input thành một đoạn SQL. ESCAPE giúp `%`/`_` từ user giữ nghĩa literal.

### Test phải có đối chứng âm

Nếu chỉ insert `"100% công việc"` rồi tìm `"100%"`, cả query đúng lẫn query wildcard sai đều có thể trả kết quả đó. Cần thêm note `"1000 công việc"` (hoặc `"100abc công việc"`) và assert **không** nằm trong kết quả tìm literal `100%`.

## 19. Tại sao test “hai tiêu đề trùng” phải có ID khác nhau?

`INSERT` row A/n-01 title “Cà phê sáng” và A/n-02 cùng title phải thành công. Nhưng nếu test chèn **cùng primary key** hai lần, lỗi xung đột khóa là hoàn toàn hợp lý.

### Hai tình huống riêng

| Tình huống | Kết quả mong đợi |
| --- | --- |
| `(A,n-01)` và `(A,n-02)` cùng title | Có **hai** row |
| `(A,n-01)` insert lần thứ hai với cùng PK + `ABORT` | Ném constraint exception, row cũ không bị overwrite |
| `(A,n-01)` và `(B,n-01)` | Hai row độc lập theo account |
| `(A,n-01)` và `(B,n-01)` cùng title | Hai row ở hai namespace |
| `SELECT DISTINCT title` để “dọn duplicate” | **Sai** nếu người dùng thực sự có hai note |

**Phân biệt duplicate business key (title) và duplicate primary key** là một invariant cốt lõi của DAO.

## 20. Archived không phải Deleted

Một ghi chú `ARCHIVED`:

- Vẫn tồn tại trong Room.
- Thường được loại khỏi danh sách tìm kiếm mặc định.
- Vẫn có thể xem/khôi phục từ màn “Đã lưu trữ”.
- Không được xóa chỉ vì người dùng muốn dọn danh sách.
- Có thể tiếp tục đồng bộ trạng thái archived qua outbox.

Một ghi chú `DELETED` là tombstone hoặc đã xóa mềm:

- Không nằm trong ACTIVE search.
- Không nằm trong ARCHIVED search.
- Có thể cần tồn tại tới khi server ACK xóa, để tránh note “sống lại” trên thiết bị khác.
- Chỉ được dọn vật lý khi chính sách đồng bộ/retention cho phép.

### Lỗi phổ biến

```sql
SELECT * FROM notes
WHERE accountId = :accountId
  AND state != 'ACTIVE'
```

Truy vấn này sẽ trả **cả ARCHIVED lẫn DELETED**, trái với kỳ vọng màn “Đã lưu trữ”. Query theo `state='ARCHIVED'` sẽ rõ nghĩa hơn.

## 21. Mỗi truy vấn phải scope account ngay tại SQL

Lấy tất cả note rồi lọc ở Compose là nguy hiểm:

```kotlin
// Không nên để raw note của B đi tới UI A.
val allNotes = dao.searchAllAccounts(...)
val visible = allNotes.filter {
    it.accountId == currentAccountId
}
```

Tốt hơn: DAO yêu cầu `accountId` và thêm `WHERE accountId=:accountId`. Điều này giảm nguy cơ lộ dữ liệu cục bộ khi StateFlow/Flow replay sau đổi tài khoản.

### Bảo mật server vẫn độc lập

Dù SQLite filter đúng, client **không có thẩm quyền cấp phép truy cập dữ liệu remote**. Backend sync/API vẫn cần kiểm auth principal và quyền với note theo account; WorkManager không được dùng token B để gửi outbox A.

### Bài test A/B bắt buộc

Với cùng `noteId=n-01` ở A và B, search của A không bao giờ được nhìn thấy B/n-01, archive A/n-01 không ảnh hưởng B/n-01, và update B/n-01 không làm Flow của A hiển thị row B.

## 22. Tạo Room database kiểm thử độc lập

Với `@Dao`, hãy dùng SQLite thật qua Room trên Android. Một database tối thiểu:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class TestNotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun archivedNoteReadDao(): ArchivedNoteReadDao
}
```

### Tích hợp vào dự án

- `TestNotesDatabase` là mô hình bài học, không được thay thế database production đã có migration/đa bảng.
- Nếu sản phẩm đã có `NotesDatabase`, test chính database/schema production là lựa chọn tốt hơn khi kiểm invariant thật.
- Cần Room runtime/processor KSP hoặc KAPT, AndroidX Test và JUnit theo cấu hình hiện có.
- Không đổi database version của sản phẩm thành 1 hoặc bật destructive migration để test dễ hơn.
- Lưu exported schema thật của sản phẩm khi kiểm migration.
- Các method `archiveIfActive`, `unarchiveIfArchived` và `renameNote` ở mục trước phải được đặt **bên trong interface NoteDao**.

### Method đọc riêng một row để assert

Thêm vào `NoteDao`:

```kotlin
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
    SELECT COUNT(*) FROM notes
    WHERE accountId = :accountId
      AND state = :state
    """
)
suspend fun countByState(
    accountId: String,
    state: String
): Int
```

Đây không phải function top-level: đặt các khai báo `@Query` vào trong `@Dao` khi sao chép vào code.

## 23. AndroidJUnit4 với database in-memory

Tạo instrumentation test trong `src/androidTest`:

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteDaoIntegrationTest {
    private lateinit var db: TestNotesDatabase
    private lateinit var dao: NoteDao
    private lateinit var archivedDao: ArchivedNoteReadDao

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            TestNotesDatabase::class.java
        ).build()

        dao = db.noteDao()
        archivedDao = db.archivedNoteReadDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun smokeTestSearchWithoutAccents() = runBlocking {
        dao.insert(
            newNote("A", "n-01", "Cà phê sáng")
        )

        val found = dao.searchActive(
            "A",
            SearchLikePattern.containsLiteral("ca phe")
        )

        assertEquals(
            listOf("n-01"),
            found.map { it.noteId }
        )
    }
}
```

### Vì sao dùng Room thật?

- `Room.inMemoryDatabaseBuilder` chạy SQL thật và mapping entity thật; mock DAO không chứng minh `LIKE`/`WHERE`/`ORDER BY`.
- Mỗi test tạo DB mới và `tearDown` đóng tài nguyên, tránh leak dữ liệu test.
- In-memory database mất khi close: **không** kiểm process death hoặc migration; dùng file-backed DB ở test riêng.
- `runBlocking` hỗ trợ gọi DAO `suspend` từ test runner; không thực thi query nặng trên Android main thread.
- Đừng bật `allowMainThreadQueries()` chỉ để che một lỗi production.
- Để mã biên dịch, dự án cần khai báo tất cả DAO methods/entity đã phân tích ở phần trước trong đúng interface.

## 24. Tạo fixture có archived, deleted và hai tài khoản

Một fixture cần chứa cả row **nên xuất hiện** và row **phải bị loại**:

```kotlin
suspend fun seedSearchFixture(dao: NoteDao) {
    dao.insert(
        newNote(
            "A", "n-01", "Cà phê sáng",
            body = "Ghi chú một",
            updatedAtMillis = 2_000L
        )
    )
    dao.insert(
        newNote(
            "A", "n-02", "Cà phê sáng",
            body = "Ghi chú hai",
            updatedAtMillis = 2_000L
        )
    )
    dao.insert(
        newNote(
            "A", "n-03", "Cà phê với bạn",
            state = "ARCHIVED",
            updatedAtMillis = 3_000L
        )
    )
    dao.insert(
        newNote(
            "A", "n-04", "Điện thoại cũ",
            updatedAtMillis = 1_500L
        )
    )
    dao.insert(
        newNote(
            "A", "n-05", "Hà Nội",
            state = "DELETED",
            updatedAtMillis = 4_000L
        )
    )
    dao.insert(
        newNote(
            "B", "n-01", "Cà phê sáng",
            updatedAtMillis = 5_000L
        )
    )
    dao.insert(
        newNote(
            "A", "n-06", "Danh_sách 100%",
            updatedAtMillis = 1_000L
        )
    )
}
```

### Lý do từng nhóm dữ liệu có mặt

- `A/n-01` và `A/n-02` cùng title, cùng timestamp, khác ID → kiểm duplicate title và stable sort.
- `A/n-03` archived có cùng từ khóa → bắt lỗi thiếu filter state.
- `A/n-05` deleted → bắt lỗi màn Archived dùng `state != ACTIVE`.
- `B/n-01` cùng ID/title với A → bắt lỗi thiếu filter account.
- `n-06` chứa `_` và `%` → bắt lỗi wildcard.
- Các timestamps cố định giúp test quyết định kết quả mà không phụ thuộc đồng hồ hệ thống.

## 25. Test 1 — Cà phê tìm được bằng ca phe

Thêm method vào `NoteDaoIntegrationTest`:

```kotlin
@Test
fun vietnameseAccentsAreSearchableWithoutDiacritics() =
    runBlocking {
        seedSearchFixture(dao)

        for (query in listOf(
            "ca phe",
            "CÀ PHÊ",
            "Cà phê",
            "cà phê"
        )) {
            val found = dao.searchActive(
                "A",
                SearchLikePattern.containsLiteral(query)
            )

            assertEquals(
                listOf("n-01", "n-02"),
                found.map { it.noteId }
            )
            assertTrue(
                found.all { it.accountId == "A" }
            )
        }
    }
```

Kiểm cả **ID và account**. Nếu chỉ assert số lượng bằng 2, query sai có thể trả một note A và một note B mà vẫn xanh.

## 26. Test 2 — Đ/đ không bị bỏ sót

```kotlin
@Test
fun dStrokeMatchesPlainD() = runBlocking {
    dao.insert(
        newNote(
            "A", "n-d",
            "ĐIỆN THOẠI thông minh"
        )
    )

    val found = dao.searchActive(
        "A",
        SearchLikePattern.containsLiteral("dien thoai")
    )

    assertEquals(1, found.size)
    assertEquals("n-d", found.single().noteId)
    assertEquals(
        "ĐIỆN THOẠI thông minh",
        found.single().title
    )
}
```

Nếu bỏ quy tắc `Đ→D` và `đ→d`, `Normalizer.Form.NFD` không đủ làm test này xanh. Đồng thời kiểm raw title còn đúng dấu, không bị biến thành `dien thoai` trong database.

## 27. Test 3 — Tiêu đề trùng không được gộp

```kotlin
@Test
fun duplicateTitlesAreTwoIndependentNotes() =
    runBlocking {
        dao.insert(
            newNote(
                "A", "id-first",
                "Học Kotlin", "Nội dung A"
            )
        )
        dao.insert(
            newNote(
                "A", "id-second",
                "Học Kotlin", "Nội dung B"
            )
        )

        val found = dao.searchActive(
            "A",
            SearchLikePattern.containsLiteral("hoc kotlin")
        )

        assertEquals(2, found.size)
        assertEquals(
            setOf("id-first", "id-second"),
            found.map { it.noteId }.toSet()
        )
        assertEquals(
            setOf("Nội dung A", "Nội dung B"),
            found.map { it.body }.toSet()
        )
    }
```

### Anti-pattern được phát hiện

- Đặt `@PrimaryKey` hoặc `UNIQUE` lên title.
- Dùng `SELECT DISTINCT title` và đánh rơi row.
- Dùng Map theo title rồi chỉ giữ một giá trị.
- Trong UI dùng title làm `LazyColumn` stable key.

**Trùng title là hợp lệ; trùng cặp `(accountId, noteId)` mới là xung đột identity.**

## 28. Test 4 — Trùng primary key không overwrite

```kotlin
@Test
fun samePrimaryKeyIsRejectedWithoutOverwriting() =
    runBlocking {
        dao.insert(
            newNote(
                "A", "id-1",
                "Tiêu đề đầu",
                "Nội dung gốc"
            )
        )

        val attempt = runCatching {
            dao.insert(
                newNote(
                    "A", "id-1",
                    "Tiêu đề mới",
                    "Không được ghi đè"
                )
            )
        }

        assertTrue(attempt.isFailure)

        val stored = dao.find("A", "id-1")
        assertNotNull(stored)
        assertEquals("Tiêu đề đầu", stored!!.title)
        assertEquals("Nội dung gốc", stored.body)
    }
```

Với `@Insert(onConflict = ABORT)`, cùng primary key phải báo lỗi constraint thay vì tự thay dữ liệu. Trong suite thực, thêm assert loại lỗi constraint theo phiên SQLite driver đang dùng, để tránh một lỗi khác bất ngờ cũng được coi là “đúng”.

## 29. Test 5 — Account A/B có cùng noteId vẫn độc lập

```kotlin
@Test
fun compositeKeyKeepsAccountsSeparate() =
    runBlocking {
        dao.insert(
            newNote(
                "A", "same-id",
                "Cà phê của A"
            )
        )
        dao.insert(
            newNote(
                "B", "same-id",
                "Cà phê của B"
            )
        )

        val resultA = dao.searchActive(
            "A",
            SearchLikePattern.containsLiteral("ca phe")
        )

        assertEquals(1, resultA.size)
        assertEquals("A", resultA.single().accountId)
        assertEquals(
            "Cà phê của A",
            resultA.single().title
        )

        assertEquals(
            1,
            dao.archiveIfActive(
                "A", "same-id", 5_000L
            )
        )

        assertEquals(
            "ARCHIVED",
            dao.find("A", "same-id")?.state
        )
        assertEquals(
            "ACTIVE",
            dao.find("B", "same-id")?.state
        )
    }
```

Nếu UPDATE thiếu `accountId`, test sẽ phát hiện B cũng bị archive. Backend đồng bộ vẫn cần tự kiểm principal/token; Room account filter không thay ủy quyền server.

## 30. Test 6 — ACTIVE và ARCHIVED không trộn

```kotlin
@Test
fun archivedNotesAreExcludedFromDefaultSearch() =
    runBlocking {
        seedSearchFixture(dao)

        val active = dao.searchActive(
            "A",
            SearchLikePattern.containsLiteral("ca phe")
        )
        val archived = archivedDao.searchArchived(
            "A",
            SearchLikePattern.containsLiteral("ca phe")
        )

        assertEquals(
            listOf("n-01", "n-02"),
            active.map { it.noteId }
        )
        assertEquals(
            listOf("n-03"),
            archived.map { it.noteId }
        )
    }
```

Tìm trong màn Archived không được “mất” bản ghi đã archive; ngược lại, search mặc định không được hiện note archived. Test cả hai giúp kiểm hành vi từ hai màn hình.

## 31. Test 7 — Archive, bấm lặp, rồi Unarchive

```kotlin
@Test
fun archiveAndUnarchivePreserveNoteIdentity() =
    runBlocking {
        dao.insert(
            newNote(
                "A", "id-77",
                "Đọc sách", "Chương ba",
                updatedAtMillis = 1_000L
            )
        )

        assertEquals(
            1,
            dao.archiveIfActive(
                "A", "id-77", 2_000L
            )
        )
        assertEquals(
            0,
            dao.archiveIfActive(
                "A", "id-77", 3_000L
            )
        )

        assertEquals(
            2_000L,
            dao.find("A", "id-77")!!.updatedAtMillis
        )
        assertTrue(
            dao.searchActive(
                "A",
                SearchLikePattern.containsLiteral("doc sach")
            ).isEmpty()
        )
        assertEquals(
            "id-77",
            archivedDao.searchArchived(
                "A",
                SearchLikePattern.containsLiteral("doc sach")
            ).single().noteId
        )

        assertEquals(
            1,
            dao.unarchiveIfArchived(
                "A", "id-77", 4_000L
            )
        )

        val restored = dao.find("A", "id-77")!!
        assertEquals("ACTIVE", restored.state)
        assertEquals("Đọc sách", restored.title)
        assertEquals("Chương ba", restored.body)
        assertEquals(4_000L, restored.updatedAtMillis)
    }
```

### Idempotency cần quan sát đến từng side effect

Archive lần hai phải trả 0 **và không sửa timestamp thành 3000**. Nếu ứng dụng có outbox, thao tác lặp cũng không tạo hai lệnh archive cho cùng ý định logic.

## 32. Test 8 — DELETED không hiện trong archived

```kotlin
@Test
fun deletedTombstoneIsNotArchivedNote() =
    runBlocking {
        dao.insert(
            newNote(
                "A", "dead-id",
                "Bí mật cũ",
                state = "DELETED"
            )
        )
        dao.insert(
            newNote(
                "A", "archive-id",
                "Bí mật cũ",
                state = "ARCHIVED"
            )
        )

        val result = archivedDao.searchArchived(
            "A",
            SearchLikePattern.containsLiteral("bi mat")
        )

        assertEquals(
            listOf("archive-id"),
            result.map { it.noteId }
        )
        assertEquals(
            0,
            dao.archiveIfActive(
                "A", "dead-id", 9_999L
            )
        )
    }
```

Một DAO dùng `state != 'ACTIVE'` cho màn archived sẽ fail test vì trả cả tombstone. Đây là lỗi dữ liệu, không phải một lựa chọn giao diện vô hại.

## 33. Test 9 — Ký tự % và _ phải là literal

```kotlin
@Test
fun percentAndUnderscoreAreLiteralSearchInput() =
    runBlocking {
        dao.insert(
            newNote(
                "A", "percent",
                "Tiến độ 100% hoàn thành"
            )
        )
        dao.insert(
            newNote(
                "A", "not-percent",
                "Tiến độ 1000 hoàn thành"
            )
        )
        dao.insert(
            newNote(
                "A", "underscore",
                "Danh_sách ghi chú"
            )
        )
        dao.insert(
            newNote(
                "A", "not-underscore",
                "Danh sách ghi chú"
            )
        )

        assertEquals(
            listOf("percent"),
            dao.searchActive(
                "A",
                SearchLikePattern.containsLiteral("100%")
            ).map { it.noteId }
        )
        assertEquals(
            listOf("underscore"),
            dao.searchActive(
                "A",
                SearchLikePattern.containsLiteral("danh_sach")
            ).map { it.noteId }
        )
    }
```

Chỉ chèn một row có dấu `%` là test quá yếu. **Phải có đối chứng** `1000`, và với `_` là `danh sach`, để test fail nếu query vô tình dùng ký tự wildcard.

## 34. Test 10 — Dấu ! cũng phải escape

```kotlin
@Test
fun escapeCharacterMatchesLiterally() =
    runBlocking {
        dao.insert(
            newNote(
                "A", "with-bang", "Mã a!b"
            )
        )
        dao.insert(
            newNote(
                "A", "without-bang", "Mã a_b"
            )
        )

        val result = dao.searchActive(
            "A",
            SearchLikePattern.containsLiteral("a!b")
        )

        assertEquals(
            listOf("with-bang"),
            result.map { it.noteId }
        )
    }
```

Nếu `!` không được nhân đôi thành `!!`, pattern có thể bị giải nghĩa khác với ý người dùng hoặc tạo lỗi ESCAPE.

## 35. Test 11 — Query rỗng vẫn giữ filter account và status

```kotlin
@Test
fun blankQueryReturnsOnlyActiveNotesOfA() = runBlocking {
    seedSearchFixture(dao)

    val pattern = SearchLikePattern.containsLiteral("   ")
    assertNull(pattern)

    val result = dao.searchActive("A", pattern)
    assertEquals(
        listOf("n-01", "n-02", "n-04", "n-06"),
        result.map { it.noteId }
    )
    assertTrue(
        result.all {
            it.accountId == "A" && it.state == "ACTIVE"
        }
    )
}
```

Khi người dùng xóa từ khóa tìm kiếm, không được quên điều kiện `accountId` hoặc `state='ACTIVE'`. Hai note có timestamp 2000 phải đứng theo `noteId`; note archived/deleted và account B không có trong kết quả.

## 36. Test 12 — Sửa title phải cập nhật search key

```kotlin
@Test
fun renamingInvalidatesOldKeyword() = runBlocking {
    dao.insert(
        newNote("A", "rename-1", "Cà phê sáng")
    )

    val repository = NoteEditorRepository(dao)
    assertTrue(
        repository.rename(
            "A", "rename-1",
            "Điện thoại mới",
            updatedAt = 7_000L
        )
    )

    assertTrue(
        dao.searchActive(
            "A",
            SearchLikePattern.containsLiteral("ca phe")
        ).isEmpty()
    )

    val updated = dao.searchActive(
        "A",
        SearchLikePattern.containsLiteral("dien thoai")
    ).single()

    assertEquals("Điện thoại mới", updated.title)
    assertEquals(
        "dien thoai moi",
        updated.titleSearchKey
    )
    assertEquals(7_000L, updated.updatedAtMillis)
}
```

Kiểm cả hai chiều: **không còn match từ khóa cũ** và **có match từ khóa mới**. Nếu chỉ kiểm raw title sau UPDATE, bug search key stale có thể lọt qua.

### Trường hợp body

Với title `“Cuộc họp”`, body `“Thảo luận dữ liệu”`, tìm `du lieu` phải ra note. Sau khi cập nhật body thành `“Kết thúc dự án”`, tìm `du lieu` không ra, `ket thuc` phải ra. Thêm test tương ứng `editBody` để đảm bảo raw body và `bodySearchKey` thay đổi cùng một SQL UPDATE.

## 37. Test 13 — Từ khóa nằm trong nội dung ghi chú

```kotlin
@Test
fun searchesBodyWhenTitleDoesNotMatch() = runBlocking {
    dao.insert(
        newNote(
            "A",
            "body-1",
            title = "Cuộc họp",
            body = "Thảo luận dữ liệu thử nghiệm"
        )
    )

    val found = dao.searchActive(
        "A",
        SearchLikePattern.containsLiteral("du lieu")
    )

    assertEquals(
        listOf("body-1"),
        found.map { it.noteId }
    )
}
```

Một DAO chỉ kiểm `titleSearchKey LIKE :pattern` có thể vượt toàn bộ test title nhưng fail test này. Khi UX nói “Tìm trong ghi chú”, cả title và body phải được kiểm theo yêu cầu đã định nghĩa.

## 38. Test 14 — Thứ tự ổn định khi updatedAt bằng nhau

```kotlin
@Test
fun equalTimestampsUseNoteIdTieBreaker() = runBlocking {
    dao.insert(
        newNote(
            "A", "z-note", "Ghi chú Z",
            updatedAtMillis = 3_000L
        )
    )
    dao.insert(
        newNote(
            "A", "a-note", "Ghi chú A",
            updatedAtMillis = 3_000L
        )
    )
    dao.insert(
        newNote(
            "A", "m-note", "Ghi chú M",
            updatedAtMillis = 4_000L
        )
    )

    assertEquals(
        listOf("m-note", "a-note", "z-note"),
        dao.searchActive("A", null)
            .map { it.noteId }
    )
}
```

Không dựa vào thứ tự insert/rowid của SQLite. Nếu dùng Paging hoặc cursor-based pagination, cặp `(updatedAtMillis,noteId)` cũng phải nằm trong logic cursor để không lặp/bỏ item khi nhiều timestamp bằng nhau.

## 39. Test 15 — Unicode dạng tổ hợp qua Room round-trip

```kotlin
@Test
fun decomposedUnicodePreservesRawTitle() = runBlocking {
    val raw = "Ha\u0300 No\u0323\u0302i"

    dao.insert(
        newNote("A", "unicode-1", raw)
    )

    val stored = dao.find("A", "unicode-1")!!
    assertEquals(raw, stored.title)
    assertEquals("ha noi", stored.titleSearchKey)

    val found = dao.searchActive(
        "A",
        SearchLikePattern.containsLiteral("Hà Nội")
    )
    assertEquals("unicode-1", found.single().noteId)
}
```

Chữ có thể trông giống nhau trên màn hình dù chuỗi code point khác nhau. Test này chứng minh title gốc không bị thay đổi và search key làm được nhiệm vụ tương thích NFC/NFD.

## 40. Test 16 — Room Flow cập nhật sau archive

Khi Compose UI quan sát `Flow` của Room, kết quả cần thay đổi sau transaction UPDATE:

```kotlin
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout

@Test
fun activeFlowEmitsEmptyResultAfterArchive() = runBlocking {
    dao.insert(
        newNote(
            "A", "live-note", "Cà phê chiều"
        )
    )

    val pattern =
        SearchLikePattern.containsLiteral("ca phe")

    val before = dao.observeActive(
        "A", pattern
    ).first()
    assertEquals(
        listOf("live-note"),
        before.map { it.noteId }
    )

    val waitingForEmpty = async(
        start = CoroutineStart.UNDISPATCHED
    ) {
        withTimeout(5_000L) {
            dao.observeActive("A", pattern)
                .first { notes -> notes.isEmpty() }
        }
    }

    dao.archiveIfActive(
        "A", "live-note", 8_000L
    )

    assertTrue(waitingForEmpty.await().isEmpty())
}
```

`withTimeout` ngăn test treo vô hạn nếu Flow không phát. Không dùng `Thread.sleep` để đợi Room. Test này chứng minh SQL + Flow invalidation, **không** chứng minh Compose đã dùng `collectAsStateWithLifecycle` và cập nhật màn đúng lifecycle.

## 41. Test 17 — Cập nhật note B không làm lộ B trong Flow A

```kotlin
@Test
fun updateOfBDoesNotLeakIntoAccountA() = runBlocking {
    dao.insert(
        newNote("A", "same", "Cà phê A")
    )
    dao.insert(
        newNote("B", "same", "Cà phê B")
    )

    dao.renameNote(
        accountId = "B",
        noteId = "same",
        rawTitle = "Dữ liệu của B",
        normalizedTitle =
            VietnameseSearchNormalizer.normalize(
                "Dữ liệu của B"
            ),
        updatedAt = 9_000L
    )

    val result = dao.observeActive(
        "A",
        SearchLikePattern.containsLiteral("ca phe")
    ).first()

    assertEquals(
        listOf("A" to "same"),
        result.map { it.accountId to it.noteId }
    )
}
```

Room có thể invalidation ở phạm vi **bảng**, khiến Flow của A đọc lại khi row B đổi nhưng kết quả không đổi. Đừng viết test mặc định rằng “Flow A tuyệt đối không emit khi B thay đổi”; invariant cần kiểm là **không rò row B và không thay identity của A**.

## 42. Archive và outbox phải commit nguyên tử

Ứng dụng offline-first không chỉ đổi `notes.state`. Khi archive, nó thường ghi lệnh chờ cho WorkManager:

```text
T0: UPDATE note.state=ARCHIVED → commit.
T1: Process bị kill.
T2: INSERT outbox ARCHIVE chưa xảy ra.
T3: Server vẫn cho rằng note đang ACTIVE.
```

Để tránh khoảng hở, dùng `RoomDatabase.withTransaction`.

### Entity outbox minh họa

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "note_outbox",
    indices = [
        Index(value = ["accountId", "state"]),
        Index(value = ["accountId", "noteId"])
    ]
)
data class NoteOutboxEntity(
    @PrimaryKey val commandId: String,
    val accountId: String,
    val noteId: String,
    val operation: String,
    val state: String,
    val createdAtMillis: Long
)
```

### Transaction repository (mở rộng trên DB thật)

```kotlin
import androidx.room.withTransaction
import java.util.UUID

suspend fun archiveWithOutbox(
    database: NotesDatabase,
    accountId: String,
    noteId: String,
    now: Long
): Boolean = database.withTransaction {
    val changed = database.noteDao()
        .archiveIfActive(
            accountId,
            noteId,
            now
        )
    if (changed != 1) {
        return@withTransaction false
    }

    database.noteOutboxDao().insert(
        NoteOutboxEntity(
            commandId = UUID.randomUUID().toString(),
            accountId = accountId,
            noteId = noteId,
            operation = "ARCHIVE",
            state = "PENDING",
            createdAtMillis = now
        )
    )
    true
}
```

`NotesDatabase`, `noteOutboxDao()` và `NoteOutboxEntity` là **mở rộng nghiệp vụ** chưa nằm trong `TestNotesDatabase` chỉ có NoteEntity. Để chạy, phải khai báo thêm entity/DAO, version và migration hợp lệ vào database thật.

### Test rollback

1. Tạo note ACTIVE và outbox hợp lệ.
2. Cố ý làm insert outbox thất bại bằng một `commandId` trùng với unique key.
3. Gọi transaction archive; assert exception và note vẫn ACTIVE.
4. Không có command archive mới được ghi.
5. Chạy lại với ID hợp lệ; assert note ARCHIVED và đúng một outbox command.
6. Archive thêm lần nữa; assert không tạo thêm command vì `archiveIfActive` trả 0.

Việc kiểm rollback cần dùng Room thật, không dùng fake repository luôn trả success.

## 43. WorkManager không được làm note đã archive “sống lại”

```text
T0: A/n-01 ACTIVE, đã sync.
T1: User archive → Room ARCHIVED, outbox ARCHIVE.
T2: WorkManager gửi ARCHIVE, server chấp nhận.
T3: Một response cũ chứa trạng thái ACTIVE tới trễ.
```

Nếu Worker ghi đè row không kiểm version/revision, note có thể bất ngờ xuất hiện lại trong kết quả search ACTIVE.

### Bất biến kiểm thử tích hợp

- Response cũ không được ghi đè revision mới hơn.
- ACK archive phải gắn đúng account/noteId/commandId.
- WorkManager không dùng token của B cho outbox A.
- Retry cùng command không làm archive/unarchive lặp sai.
- Server ID và local note ID được mapping đúng.
- DAO sau sync vẫn phân biệt ACTIVE, ARCHIVED và DELETED theo query.
- Khi có conflict, repository lưu trạng thái rõ thay vì tự đè dữ liệu user.

DAO test bảo đảm phần đọc/ghi SQLite; việc sắp thứ tự request và conflict resolution cần kiểm ở repository/worker/server fake.

## 44. Migration khi bổ sung cột tìm kiếm

Nếu schema cũ chỉ lưu `title`/`body`, version mới thêm `titleSearchKey`/`bodySearchKey` nhưng không backfill:

```text
Raw title của note cũ: "Cà phê sáng"
titleSearchKey mặc định: ""
User tìm "ca phe" → không có kết quả
```

Migration đúng cần:

1. Bổ sung cột theo schema Room mới.
2. Với từng row cũ, tạo search key theo **chính sách normalize hiện hành**.
3. Không thay raw title/body/state/identity.
4. Bảo toàn duplicate title và các account khác nhau.
5. Xác minh indices/FKs/schemas với Room migration test.
6. Kiểm hành vi tìm kiếm DAO trên dữ liệu legacy sau migration.

### Bẫy: dùng SQLite LOWER để backfill

```sql
-- Không tương đương chính sách tiếng Việt không dấu.
UPDATE notes
SET titleSearchKey = LOWER(title);
```

`LOWER()` trong SQLite mặc định không biến `ĐIỆN THOẠI` thành `dien thoai`. Cần quy trình backfill có khả năng xử lý Unicode đúng policy, có checkpoint/batch nếu dữ liệu lớn.

### Không chọn destructive migration

Trên ứng dụng ghi chú offline-first, `fallbackToDestructiveMigration()` có thể xóa dữ liệu người dùng chưa đồng bộ. Nó không phải giải pháp đơn giản để test qua.

## 45. Dữ liệu migration cần có tiếng Việt và archived

| Account | ID | Title legacy | State |
| --- | --- | --- | --- |
| A | legacy-1 | Cà phê sáng | ACTIVE |
| A | legacy-2 | Cà phê sáng | ACTIVE |
| A | legacy-3 | ĐIỆN THOẠI | ARCHIVED |
| B | legacy-1 | Cà phê sáng | ACTIVE |
| A | legacy-4 | Hà Nội (Unicode tổ hợp) | DELETED |

Sau migration, assert:

- Search `ca phe` của A trả legacy-1, legacy-2; không trả B/legacy-1.
- Search archived `dien thoai` của A trả legacy-3.
- DELETED không rò vào ACTIVE/ARCHIVED.
- Hai title trùng vẫn là hai note.
- Raw title legacy-4 không đổi code point.
- Định danh và trạng thái không bị map sai.
- Schema validation qua `MigrationTestHelper` thành công.
- Truy vấn tìm kiếm thật hoạt động; không chỉ test “mở DB không lỗi”.

### Khi thay đổi search policy lần nữa

Nếu phiên sau coi dấu nối là space, search key cũ phải được rebuild từ raw title. Chỉ thay `VietnameseSearchNormalizer.normalize()` mà không rebuild row cũ tạo sai khác giữa note mới và note trước upgrade.

## 46. Hiệu năng: LIKE contains và index

```sql
titleSearchKey LIKE '%ca phe%' ESCAPE '!'
```

Pattern bắt đầu bằng `%` thường không tận dụng B-tree index như prefix range scan. Index `(accountId,state,titleSearchKey)` có thể hỗ trợ phần account/state nhưng **không bảo đảm contains search nhanh** trên một database rất lớn.

### Cách đo có ý nghĩa

- Tạo dữ liệu representative: 10k–50k note, nhiều account và archived.
- Kiểm kết quả đúng trước, rồi đo median/p95 latency.
- Tách warmup/cold query và dùng build phù hợp.
- Kiểm query plan, allocations, database footprint, I/O và frame jank.
- Không assert “mọi emulator phải trả dưới 5ms” trong DAO unit test.
- Nếu cần FTS4/FTS5 hoặc search index riêng, phải chạy lại **cùng corpus Unicode/duplicate/archived/account**.
- Không giả định tokenizer FTS tự map `đ/Đ` và xử lý dấu như policy Kotlin.

**Đúng dữ liệu là điều kiện trước tối ưu.** Một query rất nhanh nhưng bỏ ghi chú trùng hoặc trả note archived vẫn là lỗi.

## 47. Những test xanh giả cần chủ động tránh

| Test yếu | Vì sao vô dụng hoặc dễ xanh sai | Bản test mạnh |
| --- | --- | --- |
| Chỉ có một note ACTIVE | Không bắt lỗi lọt archived | Thêm archived/deleted cùng từ khóa |
| Mọi title khác nhau | Không bắt unique title | Hai title hệt nhau, ID khác |
| Chỉ dùng ASCII | Không thấy lỗi dấu Unicode | NFC/NFD, Đ/đ, tone marks |
| Tìm đúng dấu từ raw title | Không chứng minh không dấu | Query ca phe, dien thoai |
| Chỉ assert size | Account B có thể thay A trong kết quả | Assert accountId + noteId |
| Không có %/_ trong query | SQL wildcard bug vô hình | 100%, danh_sach và đối chứng |
| Chỉ insert, không rename | Search key stale | Search old/new sau update |
| Timestamp luôn khác nhau | Tie-breaker không được kiểm | Cùng timestamp, ID khác |
| Fake DAO trả sẵn List | Không kiểm SQL thật | Room instrumentation |
| In-memory DB cho migration | Không có schema cũ trên disk | File-backed MigrationTestHelper |
| Sleep cố định 200ms chờ Flow | Flaky theo máy | first(predicate)+timeout |
| Archived nhưng không có deleted | Màn archived lọt tombstone | Cả ARCHIVED và DELETED |
| Chỉ chạy test qua màn Compose | UI mock che lỗi DAO | DAO test riêng và UI riêng |

## 48. Phân tầng trách nhiệm giữa DAO và UI

DAO có thể trả hai note cùng title nhưng Compose UI lại làm:

```kotlin
val byTitle = notes.associateBy { it.title }
// Sai: hai note cùng title chỉ còn một entry.
```

Hoặc:

```kotlin
LazyColumn {
    items(notes, key = { it.title }) {
        note -> Text(note.title)
    }
}
```

Những lỗi này không sửa bằng `SELECT DISTINCT title`. Cần giữ identity ở DAO và dùng key `(accountId,noteId)` trong UI; viết Compose test để kiểm cả hai item hiển thị/chọn đúng ID.

### Các tầng kiểm thử bổ sung

- Repository: Flow của account A bị hủy/switch khi login B.
- ViewModel: từ khóa nhập nhanh được debounce/cancel kết quả cũ.
- Compose: list hai title trùng có hai item, key ổn định.
- Navigation: click từng item mở đúng note ID.
- WorkManager: đồng bộ archived theo account và revision.
- Migration: preserved Unicode/search key trên dữ liệu cũ.

Không ép mọi assertion vào một DAO test khổng lồ; test đúng tầng giúp xác định nguyên nhân khi fail.

## 49. Ma trận kiểm thử tối thiểu trước khi triển khai thật

| Nhóm | Dữ liệu đầu vào | Kỳ vọng |
| --- | --- | --- |
| Có dấu | `Cà phê sáng`, tìm `Cà phê` | Tìm đúng ACTIVE thuộc account |
| Không dấu | `Cà phê sáng`, tìm `ca phe` | Kết quả tương đương |
| Chữ hoa/thường | `ĐIỆN THOẠI`, tìm `dien thoai` | Match sau normalize |
| Unicode tổ hợp | `Ha\u0300 No\u0323\u0302i`, tìm `Hà Nội` | Match và giữ raw title |
| Biến thể dấu | `Thuỷ điện`/`Thủy điện` | Cùng search key theo policy |
| Title trùng | Hai row A/n-01 và A/n-02 cùng title | Trả cả hai ID |
| PK trùng | Insert lại A/n-01 với ABORT | Constraint failure; không overwrite |
| Account trùng ID | A/n-01 và B/n-01 | Không cross-account |
| ARCHIVED | A/n-03 với từ khóa chung | Không có trong ACTIVE |
| DELETED | A/n-05 | Không có trong ACTIVE/ARCHIVED |
| Restore | ARCHIVED → ACTIVE | Row trở lại đúng ID/content |
| Archive lặp | Archive row đã ARCHIVED | Update 0, không đổi timestamp |
| SQL LIKE % | `100%` và `1000` | Từ khóa literal chỉ match `100%` |
| SQL LIKE _ | `danh_sach` và `danh sach` | Từ khóa literal chỉ match underscore |
| SQL ESCAPE | `a!b` và `a_b` | Match đúng dấu ! |
| Blank query | `"   "` | Chỉ ACTIVE cùng account |
| Search body | Từ khóa chỉ có ở body | Match đúng note |
| Rename | Title thay nhưng search key cũ | Keyword cũ biến mất, mới xuất hiện |
| Body edit | Body thay | Tương tự rename |
| Sorting tie | timestamp trùng | `noteId ASC` |
| Room Flow | Archive row đang quan sát | Observer trả List mới |
| Transaction | Outbox insert lỗi | Rollback note update |
| Migration | Schema cũ có Unicode + archived | Search mới vẫn đúng |
| Sync stale | Response ACTIVE cũ sau archive | Không ghi đè state mới |
| UI duplicate | 2 note trùng title | Hiển thị/chọn được 2 identity |
| Large dataset | >10k note có nhiều account | Đúng dữ liệu trước, đo p95 sau |

**Mỗi test nên có cả ví dụ dương và ví dụ âm**, không chỉ assert rằng có một note bất kỳ được trả về. Đó là cách bắt những query trả “gần đúng” nhưng vẫn làm sai dữ liệu người dùng.

## 50. Test fixture không nên phụ thuộc thiết bị, locale hoặc đồng hồ

Một test dễ tái lập nên:

1. Dùng accountId/noteId cố định như `A/n-01`.
2. Tạo timestamps cố định, không dùng `System.currentTimeMillis()` để assert thứ tự.
3. Không phụ thuộc Locale mặc định của máy; normalize bằng `Locale.ROOT`.
4. Tạo chuỗi Unicode tổ hợp bằng escape explicit khi cần.
5. Không phụ thuộc network, Google Play hay server thật trong DAO test.
6. Không dùng một database chung cho mọi test; reset state ở `@Before`.
7. Đóng database và collector/coroutine để không leak test sau.
8. Khi cần test concurrency, sử dụng barrier/transaction hoặc scheduler có kiểm soát.
9. Assert đúng row/account/state, không chỉ số lượng.
10. Không dùng `Thread.sleep` hoặc polling vô hạn.

### Vì sao dataset nhỏ có giá trị?

Một fixture 7–12 row có chủ đích thường phát hiện nhiều lỗi logic hơn một dataset 10.000 row ngẫu nhiên nhưng không có archived, duplicate title hoặc chữ đ. Performance test lớn là bước riêng, **không thay thế bộ invariant test nhỏ**.

## 51. Bài thực hành

Các bài dưới đây độc lập trừ khi có nói rõ dùng chung fixture. Hãy tự viết **Given – When – Then** và kết quả cụ thể trước khi xem đáp án.

### Bài 1 — Search không dấu

Room có note ACTIVE `A/n-01` title `“Cà phê sáng”`. User nhập `"ca phe"`.

**Yêu cầu:** giải thích tại sao truy vấn `WHERE title LIKE '%ca phe%'` trên raw title có thể không tìm được và phải sửa mô hình dữ liệu/DAO thế nào.

### Bài 2 — Đ/đ

Một note title `“ĐIỆN THOẠI”` được lưu. User nhập `“dien thoai”`.

**Yêu cầu:** nêu một bước chuẩn hóa mà Unicode NFD/xóa combining marks **không tự làm**.

### Bài 3 — NFC và NFD

Hai chuỗi `“Hà Nội”` hiển thị giống nhau nhưng một bên lưu `à` dựng sẵn, bên kia là `a` + dấu huyền.

**Yêu cầu:** viết một test chứng minh search khớp và raw title không mất dữ liệu.

### Bài 4 — Duplicate title

`(A,n-01)` và `(A,n-02)` cùng title `“Học Room”`, khác body. Một developer thêm `UNIQUE(title)` để “tránh duplicate”.

**Yêu cầu:** chỉ ra vì sao sai và thiết kế khóa đúng.

### Bài 5 — Duplicate primary key

Đã có `(A,n-01)`, một insert mới cũng dùng `(A,n-01)` với title khác.

**Yêu cầu:** với `@Insert(ABORT)` phải xảy ra gì; tại sao test nên kiểm dữ liệu cũ còn nguyên?

### Bài 6 — Archived default

Dữ liệu A có một note ACTIVE `“Cà phê”` và một note ARCHIVED `“Cà phê với bạn”`. User tìm `ca phe` tại màn chính.

**Yêu cầu:** trả những note nào, cần WHERE gì? Khi mở màn Archived thì sao?

### Bài 7 — Deleted khác Archived

Một DAO cho màn Archived dùng `WHERE state != 'ACTIVE'`. Database có một row ARCHIVED và một row DELETED.

**Yêu cầu:** kết quả sai là gì và sửa SQL thế nào?

### Bài 8 — Trùng ID qua account

Có `A/n-01` và `B/n-01`. Worker hoặc UI gửi yêu cầu archive `A/n-01`, DAO chỉ lọc `WHERE noteId='n-01'`.

**Yêu cầu:** lỗi nào có thể xảy ra, hãy sửa WHERE và thiết kế test.

### Bài 9 — LIKE % là wildcard

Có title `“Tiến độ 100%”` và `“Tiến độ 1000”`. User tìm `100%`.

**Yêu cầu:** làm sao chỉ trả note thật sự chứa dấu phần trăm?

### Bài 10 — LIKE _ là wildcard

Có `“Danh_sách”` và `“Danh sách”`. User tìm `danh_sach`.

**Yêu cầu:** pattern được tạo thế nào để dấu `_` không match dấu cách?

### Bài 11 — Escape chính ký tự !

Một note chứa `"a!b"`. App dùng `ESCAPE '!'` trong câu SQL.

**Yêu cầu:** pattern chứa literal `!` phải được viết thế nào?

### Bài 12 — Query rỗng

Người dùng xóa toàn bộ từ khóa. Database còn 4 ACTIVE, 1 ARCHIVED, 1 DELETED và các note account khác.

**Yêu cầu:** query rỗng trả row nào; có nên bỏ WHERE account/state không?

### Bài 13 — Sort khi timestamps trùng

Ba note A với ID `z`/`a`/`m`, timestamp tương ứng 3000/3000/4000.

**Yêu cầu:** nếu ORDER BY `updatedAt DESC, noteId ASC`, thứ tự phải là gì? Tại sao chỉ ORDER BY timestamp có thể gây flaky UI?

### Bài 14 — Search key stale sau rename

User đổi title `“Cà phê”` thành `“Điện thoại”`, nhưng DAO chỉ UPDATE cột title.

**Yêu cầu:** mô tả hai triệu chứng tìm kiếm và sửa DAO/repository.

### Bài 15 — Flow sau archive

`observeActive("A","ca phe")` đang emit một note. User bấm Archive.

**Yêu cầu:** dùng coroutine test cách chờ emission mới mà không `sleep(500)`.

### Bài 16 — Transaction cùng outbox

Repository gọi `archiveIfActive` rồi `outbox.insert` ở hai transaction; process chết giữa hai bước.

**Yêu cầu:** hỏng điều gì trong offline sync; thiết kế transaction/test rollback.

### Bài 17 — Migration bổ sung search key

Dữ liệu legacy có `“ĐIỆN THOẠI”`, `“Cà phê”` và note archived. Migration dùng `LOWER(title)` để tạo cột search.

**Yêu cầu:** có đủ cho query `dien thoai`/`ca phe` không? Cần test gì sau migration?

### Bài 18 — Tối ưu tìm kiếm

App có 50.000 note và truy vấn `LIKE '%ca phe%'` chậm. Một developer nghĩ thêm index trên `titleSearchKey` là chắc chắn giải quyết.

**Yêu cầu:** giải thích vấn đề leading wildcard, hướng đo và chọn FTS/index phù hợp; giữ bất biến nào khi thay công cụ?

### Bài 19 — Compose chỉ hiện một trong hai title trùng

DAO trả đủ hai note cùng title, nhưng Compose chỉ còn một item vì UI dùng `associateBy { it.title }`.

**Yêu cầu:** sửa ở tầng nào và stable key nên là gì?

### Bài 20 — Thiết kế bộ test cho sản phẩm

Hãy đề xuất tối thiểu **12 ca** gồm Unicode NFC/NFD, chữ Đ, wildcard, duplicate title, PK conflict, archived, deleted, account A/B, rename, Flow update, transaction rollback, migration và test hiệu năng.

**Yêu cầu:** với mỗi ca, chỉ rõ fixture có gì, thao tác nào chạy, assertion nào phải được chứng minh ở DAO/repository/UI.

## 52. Tự đối chiếu và hướng giải

**Bài 1:** SQLite LIKE trên raw title không bảo đảm coi `“Cà phê”` là `“ca phe”`. Tạo `titleSearchKey="ca phe sang"` bằng hàm normalize khi insert, query normalize+escape pattern; giữ title gốc có dấu để hiển thị.

**Bài 2:** NFD/xóa combining marks không tự map `đ/Đ` thành `d/D`. Cần thay riêng theo policy trước lowercase; test query `dien thoai` và assert raw title vẫn `ĐIỆN THOẠI`.

**Bài 3:** Tạo title bằng `"\u0061\u0300"` hoặc chuỗi NFD explicit, lưu rồi so raw title byte/code points qua Room; query dạng NFC qua search key phải ra đúng ID.

**Bài 4:** Title trùng là hợp lệ. Unique index trên title gây constraint hoặc ghi đè dữ liệu. Dùng primary key ghép `(accountId,noteId)`; title/searchKey không unique; test assert hai note có ID/body khác.

**Bài 5:** Cùng PK với `ABORT` phải fail constraint; dữ liệu cũ vẫn giữ. Test failure + `find` trả title/body gốc. Không dùng `REPLACE` để “sửa trùng title”.

**Bài 6:** Màn chính chỉ trả note ACTIVE. `WHERE accountId=:accountId AND state='ACTIVE'`. Màn Archived dùng `state='ARCHIVED'`, vẫn cùng account.

**Bài 7:** `state != 'ACTIVE'` trả cả ARCHIVED và DELETED. Dùng `state = 'ARCHIVED'` để tránh lộ tombstone vào màn lưu trữ.

**Bài 8:** Thiếu accountId có thể archive cả hai row A/B cùng noteId. Dùng `WHERE accountId=:accountId AND noteId=:noteId`; assert B vẫn ACTIVE sau archive A.

**Bài 9:** Escape literal `%` thành `!%`, dùng pattern `%100!%%` và câu SQL `LIKE :pattern ESCAPE '!'`; thêm row `1000` làm đối chứng âm.

**Bài 10:** Escape `_` thành `!_`; pattern `%danh!_sach%`, không được match `“danh sach”`.

**Bài 11:** Literal `!` cần `!!` trong pattern, ví dụ `%a!!b%`. Dùng cùng escape symbol trong helper và SQL.

**Bài 12:** Không có text filter nhưng vẫn giữ `accountId` và `state=ACTIVE`. Trả 4 ACTIVE đúng account theo ORDER BY ổn định, không trả archived/deleted/account B.

**Bài 13:** `m` trước vì timestamp 4000; `a` rồi `z` vì cùng 3000 và ID tăng dần. Không có tie-breaker khiến thứ tự item không được bảo đảm.

**Bài 14:** Title hiển thị mới nhưng tìm “ca phe” vẫn thấy note, còn tìm “dien thoai” lại không ra. Trong cùng UPDATE, ghi raw title mới và `normalize(newTitle)` vào search key.

**Bài 15:** Dùng `withTimeout { observeActive(...).first { it.isEmpty() } }` sau khi collector đã bắt đầu, rồi gọi archive; không ngủ tùy ý. Kết hợp test riêng cho UI lifecycle.

**Bài 16:** Note local archived nhưng không có command gửi server. Dùng `RoomDatabase.withTransaction` cho note state + outbox insert; tạo lỗi insert và assert rollback cả hai.

**Bài 17:** Không đủ: SQLite LOWER mặc định không chuyển dấu tiếng Việt/đ thành dạng không dấu. Backfill bằng hàm normalize có kiểm soát, giữ raw title; migration test query lại bằng DAO mới trên dữ liệu legacy gồm archived/duplicate/account.

**Bài 18:** Pattern bắt đầu `%` hạn chế B-tree range scan. Đo latency/query plan, cân nhắc FTS hoặc search index phù hợp; không đánh đổi Unicode, account, archived, duplicate title và literal wildcard.

**Bài 19:** DAO đúng; sửa UI: không `associateBy(title)`, dùng danh sách note IDs và `LazyColumn` key từ `accountId:noteId`. Kiểm Compose navigation chọn từng note đúng.

**Bài 20:** Một bộ mạnh gồm: normalize unit (có dấu, không dấu, Đ, NFD), LIKE literal với đối chứng, DAO insert/title duplicate + PK conflict, ACTIVE/ARCHIVED/DELETED filters, A/B isolation, rename old/new search, sort ties, Room Flow invalidation, archive+outbox rollback, migration legacy và benchmark riêng. Assert cả identity/state, không chỉ count.

## 53. Checklist hoàn thành DAO test

| Hạng mục | Kết quả mong muốn |
| --- | --- |
| Schema | `PRIMARY KEY(accountId,noteId)`, title không unique |
| Search key | Hàm normalize được unit test |
| NFD/NFC | Cùng cách tìm, raw title được giữ |
| Chữ Đ/đ | `dien thoai` tìm đúng `Điện thoại` |
| LIKE | Escape đúng `%`, `_`, `!` |
| Parameter binding | Không ghép raw user query vào SQL |
| Default search | Chỉ ACTIVE cùng account |
| Archived search | Chỉ ARCHIVED cùng account |
| Tombstone | DELETED không rò vào ACTIVE/ARCHIVED |
| Duplicate title | Hai note khác ID đều hiện |
| Duplicate PK | ABORT không overwrite |
| Body text | Có thể tìm theo nội dung |
| Rename/edit | Raw và search key cập nhật cùng nhau |
| Sorting | `updatedAt DESC, noteId ASC` |
| Empty query | Chỉ bỏ text filter, không bỏ scope |
| Flow | Emit kết quả mới sau UPDATE |
| Transaction | Archive + outbox rollback cùng nhau |
| A/B | Không chỉnh/hiện note B khi user A đang dùng |
| Sync | Snapshot cũ không làm sống lại archived |
| Migration | Backfill search key cho dữ liệu cũ |
| Performance | Đo LIKE contains trước khi đổi FTS |
| Unit test | Chạy normalize/escape không cần Android |
| Instrumentation | Test SQL thật qua Room SQLite |
| UI test | Stable key, hai title trùng vẫn chọn đúng note |
| Release | Không destructive migrate làm mất note offline |

## 54. Tài liệu tham khảo và phạm vi áp dụng

- [Android Developers — Test and debug your Room database](https://developer.android.com/training/data-storage/room/testing-db): khái niệm instrumented tests, Room database và truy vấn thật.
- [Android Developers — Accessing data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): `@Dao`, `@Query`, `@Insert` và luồng dữ liệu.
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): migration và schema preservation.
- [SQLite — Expressions, LIKE/GLOB](https://www.sqlite.org/lang_expr.html#the_like_glob_regexp_match_and_extract_operators): wildcard, ESCAPE và SQL comparison semantics.
- [Java Normalizer API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): Unicode normalization forms và canonical equivalence.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): phân tách UI, repository và data layer.

> **Ghi chú kỹ thuật:** Mã trong bài là ví dụ học tập để ghép vào một dự án Android dùng Room. Một số `@Query` được trình bày như các **method bổ sung** và phải đặt vào interface DAO; phần outbox còn cần entity/DAO/schema thật của sản phẩm. Bài chưa chạy Gradle/instrumented tests trong STEP 4; việc kiểm thử toàn bộ và rà soát API/library theo cấu hình dự án được thực hiện ở quy trình QA tiếp theo.

## 55. Ghi nhớ

**Kiểm thử DAO không chỉ là kiểm `SELECT` trả về vài dòng đúng trong trường hợp dễ.** Với ứng dụng ghi chú tiếng Việt, lỗi thường nằm ở những thứ trông rất nhỏ: dấu tổ hợp Unicode, chữ `đ`, ký tự `%`/`_` trong từ khóa, hai ghi chú trùng title, thiếu filter archived, hoặc một câu UPDATE thiếu accountId.

Để có kết quả đáng tin cậy, hãy **chuẩn hóa search key bằng Kotlin theo một chính sách rõ**, giữ nguyên raw title/body cho người dùng, escape pattern `LIKE` và dùng **Room SQLite thật** trong instrumented tests. Chèn cả đối chứng âm: ghi chú archived chứa cùng từ khóa, tombstone, account B có cùng noteId, title trùng nhưng body khác, title cũ sau rename và row chứa ký tự wildcard. Assert **cặp `accountId/noteId` và nội dung/state**, không chỉ result count.

Trong kiến trúc **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, DAO bảo đảm dữ liệu/query; repository bảo đảm transaction note + outbox; WorkManager phục hồi/đồng bộ; Compose render đúng các identity. Sau khi archive một note, search mặc định không được hiện nó, nhưng màn Archived phải khôi phục được note ấy. Khi hai note có cùng title, cả hai vẫn tồn tại; và khi tài khoản đổi từ A sang B, không được có đường nào làm dữ liệu B bị đọc/sửa bởi thao tác của A.

**Bất biến cuối cùng:** với cùng một corpus tiếng Việt, mọi lần chạy DAO test phải cho ra **đúng note, đúng account, đúng trạng thái và thứ tự ổn định**, không phụ thuộc locale của máy, thứ tự insert hoặc việc người dùng từng mở màn hình nào trước đó.
