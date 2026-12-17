# Tách cập nhật từng trường để không ghi đè dữ liệu mới

## 1. Bài toán: người dùng ghim ghi chú nhưng nội dung mới bị mất

Bạn đang xây dựng một ứng dụng sổ tay học tập trên Android bằng **Kotlin và Jetpack Compose**. Người học mở ghi chú số **42**, chỉnh sửa nội dung và bật công tắc **Ghim**. Ứng dụng dùng **Room** để lưu dữ liệu trên thiết bị, **ViewModel** và **Flow/StateFlow** để hiển thị màn hình, **WorkManager** để đồng bộ khi có mạng.

Một lỗi khó phát hiện xuất hiện khi hai thao tác gần nhau cùng lưu **toàn bộ đối tượng ghi chú**:

1. Màn danh sách đọc một bản ghi cũ, trong đó nội dung là **“Bản A”** và `isPinned = false`.
2. Màn chỉnh sửa lưu nội dung mới **“Bản B”** thành công.
3. Một callback công tắc Ghim dùng đối tượng cũ ở bước 1, gọi `oldNote.copy(isPinned = true)`, rồi `@Upsert` nguyên entity.
4. Room nhận toàn bộ các trường từ bản cũ; trạng thái Ghim được cập nhật, nhưng nội dung bị đưa trở lại **“Bản A”**.

Người dùng chỉ yêu cầu **thay đổi cờ Ghim**, nhưng một trường **không liên quan** bị ghi đè. Đây là một dạng **lost update** (mất cập nhật) do quyết định ghi dữ liệu dựa trên snapshot đã cũ.

Bài học **“Tách cập nhật từng trường để không ghi đè dữ liệu mới”** thuộc chương **Room** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Mô-đun hướng tới việc xây dựng ứng dụng Kotlin/Jetpack Compose, tổ chức màn hình bằng ViewModel và luồng dữ liệu, lưu bền vững với Room, đồng bộ offline qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play.

**Sau bài này, bạn có thể:**

1. Dựng timeline gây mất cập nhật khi dùng `@Update` hoặc `@Upsert` với **entity toàn phần đã cũ**.
2. Tách các thao tác như **đổi tiêu đề, cập nhật nội dung, bật Ghim** thành câu lệnh Room chỉ sửa những cột cần thiết.
3. Phân biệt **cập nhật khác trường** với **cạnh tranh cập nhật cùng một trường**.
4. Dùng `UPDATE ... WHERE version = :expectedVersion` và số dòng bị ảnh hưởng để kiểm soát ghi đè cùng trường.
5. Biết lúc nào dùng một câu `UPDATE` nguyên tử, lúc nào cần `@Transaction` hoặc `RoomDatabase.withTransaction`.
6. Giữ UI draft tách với giá trị đã lưu trong Room, tránh Flow cũ làm mất phần người dùng đang soạn.
7. Đồng bộ offline mà không đánh dấu **phiên bản mới** là đã đồng bộ chỉ vì server xác nhận **phiên bản cũ**.
8. Viết kiểm thử Room và ma trận race để chứng minh dữ liệu mới không bị ghi đè.

> **Phạm vi:** Các ví dụ mô tả ứng dụng Android dùng Room và database SQLite trên một thiết bị. Nếu nhiều thiết bị cùng sửa một ghi chú, bạn còn cần phiên bản phía server và chính sách giải quyết xung đột; câu `UPDATE` cục bộ không tự bảo đảm đồng bộ phân tán.

## 2. Đọc timeline lỗi trước khi sửa mã

### 2.1. Trạng thái ban đầu

Giả sử Room đang có một hàng:

| Thời điểm | `id` | `title` | `body` | `isPinned` | `localRevision` |
| --- | ---: | --- | --- | --- | ---: |
| T0 | 42 | Ghi chú Room | **Bản A** | `false` | 10 |

Hai màn hoặc hai tác vụ cùng đọc snapshot T0. Người dùng trên màn A sửa `body`, còn màn B bật Ghim.

### 2.2. Cách dễ làm sai: ghi lại cả entity

~~~kotlin
// Đoạn mã CỐ TÌNH SAI VỀ ĐỒNG THỜI.
fun onPinClicked(oldNote: NoteEntity) {
    viewModelScope.launch {
        // oldNote có thể được lấy từ Flow emission trước đó.
        dao.upsert(oldNote.copy(isPinned = true))
    }
}
~~~

Nếu `oldNote.body` vẫn là **Bản A**, `upsert` nguyên entity sẽ ghi cả **body = Bản A**, mặc dù callback chỉ muốn đổi cờ.

~~~mermaid
sequenceDiagram
    participant UIA as Màn sửa nội dung
    participant UIB as Nút Ghim
    participant DB as Room
    UIA->>DB: Đọc note 42 body=A, pinned=false
    UIB->>DB: Đọc cùng snapshot body=A, pinned=false
    UIA->>DB: Lưu body=B, revision=11
    DB-->>UIA: COMMIT
    UIB->>DB: Upsert bản cũ copy(pinned=true)
    DB-->>UIB: COMMIT
    Note over DB: Lỗi: body trở lại A
~~~

| Thời điểm | Hành động | Kết quả nếu upsert toàn phần từ snapshot cũ |
| --- | --- | --- |
| T1 | Màn A lưu `body = Bản B` | Room có `body = Bản B` |
| T2 | Màn B ghi nguyên entity cũ, chỉ đổi `isPinned` | Room có `body = Bản A`, `isPinned = true` |
| T3 | Flow phát dữ liệu đã lưu | Cả hai màn nhìn thấy nội dung bị lùi |

**Bản ghi sau cùng hợp lệ về mặt SQL nhưng sai về nghiệp vụ.** SQLite không biết rằng một phần dữ liệu trong entity đến từ snapshot cũ; việc mất cập nhật do **cách ứng dụng xác định tập trường cần ghi**.

### 2.3. Cách đúng cho hai trường độc lập

Nếu thao tác chỉ muốn đổi cờ Ghim, lệnh SQL chỉ nên đổi cờ Ghim và metadata đi kèm:

~~~sql
UPDATE notes
SET isPinned = 1
WHERE id = 42;
~~~

Lệnh **không gán lại `body` hay `title`**. Ngay cả khi người dùng sửa nội dung trước đó, thao tác Ghim không tự khôi phục giá trị cũ của nội dung.

**Bất biến cần giữ:**

> Một lệnh cập nhật chỉ có quyền ghi những trường thuộc phạm vi nghiệp vụ của chính lệnh đó, trừ những metadata buộc phải thay đổi như revision, thời điểm cập nhật và trạng thái chờ đồng bộ.

## 3. Phân biệt ba loại cạnh tranh

Không phải mọi lost update đều giải quyết bằng một câu `UPDATE` ngắn. Cần xác định **trường nào** bị cạnh tranh.

| Loại cạnh tranh | Ví dụ | Tại sao nguy hiểm? | Cách xử lý |
| --- | --- | --- | --- |
| **Khác trường** | Tác vụ A đổi `body`; B đổi `isPinned` | Ghi entity toàn phần làm B chép body cũ | `UPDATE` chỉ cột cần sửa |
| **Cùng trường** | Hai màn cùng đổi `title` từ bản cũ | Hai `UPDATE title` vẫn có thể ghi đè theo thứ tự thực thi | Optimistic concurrency bằng version/CAS, hoặc quy tắc conflict rõ |
| **Nhiều bảng/trường phải nhất quán** | Lưu note và tạo một outbox event cùng lúc | Một bước thành công, bước còn lại thất bại | Transaction bao trùm toàn bộ nhóm thay đổi |
| **Server và local cùng sửa** | Worker kéo bản server cũ trong khi local đang có draft/pending | Mất cập nhật từ phía người dùng hoặc phá vỡ trạng thái sync | Version server, merge theo field, chính sách xung đột và không upsert mù |

**Câu SQL chỉ sửa `isPinned`** ngăn ghi đè `body` mới, nhưng **không bảo đảm** hai yêu cầu đổi Ghim liên tiếp sẽ được áp dụng theo thứ tự người dùng mong muốn nếu chúng được gửi đồng thời. Cần xử lý serialization, version cho cờ Ghim hoặc chủ động quyết định last-write-wins tùy sản phẩm.

### Nguyên tắc “trường liên quan” không phải lúc nào cũng là một cột

Một hành động **Lưu nội dung ghi chú** có thể cần cập nhật đồng thời:

- `body`: nội dung mới.
- `bodyVersion`: phiên bản riêng của trường nội dung.
- `localRevision`: số phiên bản tổng của bản lưu cục bộ.
- `pendingSync`: yêu cầu đồng bộ phiên bản mới.
- `updatedAtMillis`: thời gian cập nhật.

Đó vẫn là một **cập nhật từng trường theo ý định**, bởi vì toàn bộ các cột trên đều liên quan tới **cùng một thay đổi nghiệp vụ**. Điều cần tránh là vô tình ghi lại `title` và `isPinned` từ snapshot cũ.

## 4. Thiết kế schema Room cho ví dụ chạy xuyên suốt

Tạo một entity `notes`. Các version và metadata bên dưới giúp minh họa đồng thời và đồng bộ.

~~~kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String,
    val isPinned: Boolean,
    val titleVersion: Long,
    val bodyVersion: Long,
    val localRevision: Long,
    val pendingSync: Boolean,
    val updatedAtMillis: Long
)
~~~

| Cột | Ý nghĩa |
| --- | --- |
| `id` | ID ổn định; không đổi khi tiêu đề/nội dung đổi |
| `title` | Tiêu đề đã commit trong Room |
| `body` | Nội dung đã commit trong Room |
| `isPinned` | Trạng thái ghim |
| `titleVersion` | Phiên bản **riêng của tiêu đề** để chặn một lưu tiêu đề dựa trên bản cũ |
| `bodyVersion` | Phiên bản **riêng của nội dung** |
| `localRevision` | Phiên bản **toàn ghi chú cục bộ** cho đồng bộ; tăng mỗi lần thay đổi có ý nghĩa |
| `pendingSync` | Đã commit cục bộ nhưng bản hiện tại chưa được server ACK |
| `updatedAtMillis` | Thời gian ghi gần nhất phục vụ hiển thị/sắp xếp, **không phải khóa chống race** |

**Vì sao có nhiều version?**

- `localRevision` phân biệt **bản ghi cục bộ tổng thể**: server ACK revision 12 không được đánh dấu revision 13 đã đồng bộ.
- `titleVersion` cho phép lưu tiêu đề nếu tiêu đề chưa bị sửa từ lúc mở draft.
- `bodyVersion` làm điều tương tự cho nội dung.
- Đổi cờ Ghim có thể làm `localRevision` tăng mà **không làm `titleVersion` tăng**. Vì vậy người đang sửa tiêu đề không phải nhận conflict giả chỉ vì một tác vụ ghim ghi chú.

Đây là **một lựa chọn thiết kế nâng cao để học về concurrency**. App đơn giản hơn có thể dùng một global version; khi đó mọi thay đổi ở cột bất kỳ đều khiến optimistic CAS của các cột khác bị conflict. Muốn giảm false conflict, version theo trường/nhóm trường như trong ví dụ hữu ích, nhưng schema và logic phức tạp hơn.

### Quy ước phiên bản

Giả sử lúc tạo ghi chú:

~~~text
id=42
title="Ghi chú Room"
body="Bản A"
isPinned=false
titleVersion=1
bodyVersion=1
localRevision=1
pendingSync=false
~~~

Mỗi lần cập nhật thành công:

- `updatePin`: tăng `localRevision`, **không** tăng version của title/body.
- `saveTitleIfUnchanged`: tăng `titleVersion` và `localRevision`.
- `saveBodyIfUnchanged`: tăng `bodyVersion` và `localRevision`.
- `markSyncedIfCurrent`: chỉ sửa `pendingSync` khi server ACK đúng `localRevision`; **không** tự biến thao tác ACK thành một phiên bản nội dung mới.

**Lưu ý:** `localRevision` là version do **thiết bị này** quản lý; nó không thể dùng làm trật tự tuyệt đối giữa nhiều thiết bị. Để xử lý conflict phân tán cần thêm server revision/ETag và hợp đồng đồng bộ.

## 5. Viết DAO: một hành động, một tập cột cập nhật

Đây là phần cốt lõi của bài. Thay vì gọi một `@Upsert` với object đã copy, tạo các API DAO rõ ý nghĩa.

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    fun observeById(id: Long): Flow<NoteEntity?>

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun getById(id: Long): NoteEntity?

    // Chỉ tạo ghi chú mới; không ghi đè hàng đã tồn tại.
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertInitial(note: NoteEntity)

    @Query(
        """
        UPDATE notes
        SET isPinned = :pinned,
            localRevision = localRevision + 1,
            pendingSync = 1,
            updatedAtMillis = :now
        WHERE id = :id
        """
    )
    suspend fun setPinned(
        id: Long,
        pinned: Boolean,
        now: Long
    ): Int

    @Query(
        """
        UPDATE notes
        SET title = :newTitle,
            titleVersion = titleVersion + 1,
            localRevision = localRevision + 1,
            pendingSync = 1,
            updatedAtMillis = :now
        WHERE id = :id
          AND titleVersion = :expectedTitleVersion
        """
    )
    suspend fun saveTitleIfUnchanged(
        id: Long,
        newTitle: String,
        expectedTitleVersion: Long,
        now: Long
    ): Int

    @Query(
        """
        UPDATE notes
        SET body = :newBody,
            bodyVersion = bodyVersion + 1,
            localRevision = localRevision + 1,
            pendingSync = 1,
            updatedAtMillis = :now
        WHERE id = :id
          AND bodyVersion = :expectedBodyVersion
        """
    )
    suspend fun saveBodyIfUnchanged(
        id: Long,
        newBody: String,
        expectedBodyVersion: Long,
        now: Long
    ): Int

    @Query(
        """
        SELECT * FROM notes
        WHERE pendingSync = 1
        ORDER BY updatedAtMillis
        LIMIT :limit
        """
    )
    suspend fun pendingNotes(limit: Int): List<NoteEntity>

    @Query(
        """
        UPDATE notes
        SET pendingSync = 0
        WHERE id = :id
          AND localRevision = :sentRevision
          AND pendingSync = 1
        """
    )
    suspend fun markSyncedIfCurrent(
        id: Long,
        sentRevision: Long
    ): Int
}
~~~

### 5.1. Điều đáng chú ý ở ba câu UPDATE

**Đổi Ghim:**

~~~sql
UPDATE notes
SET isPinned = ?, localRevision = localRevision + 1, pendingSync = 1,
    updatedAtMillis = ?
WHERE id = ?;
~~~

Không có dòng `body = ...` hay `title = ...`. Vì vậy callback Ghim không có quyền đưa hai trường này về snapshot cũ.

**Lưu tiêu đề:**

~~~sql
UPDATE notes
SET title = ?, titleVersion = titleVersion + 1,
    localRevision = localRevision + 1, pendingSync = 1,
    updatedAtMillis = ?
WHERE id = ? AND titleVersion = ?;
~~~

Đây là một dạng **compare-and-set (CAS)**: chỉ cập nhật khi phiên bản tiêu đề trong DB vẫn bằng phiên bản người dùng đã đọc để bắt đầu soạn.

**Lưu nội dung:** tương tự nhưng chỉ sửa `body`, `bodyVersion` cùng metadata. Một cập nhật nội dung không chép lại tiêu đề hoặc cờ Ghim.

### 5.2. Dùng số dòng bị ảnh hưởng để phát hiện conflict

Các phương thức `@Query UPDATE` trong DAO có thể trả về `Int` là **số hàng được cập nhật**:

| Giá trị | Diễn giải ở ví dụ một ID |
| --- | --- |
| `1` | Có một hàng khớp điều kiện và nhận update |
| `0` ở `setPinned` | Không có hàng khớp ID tại thời điểm update |
| `0` ở `saveTitleIfUnchanged` | Hàng không còn tồn tại **hoặc** `titleVersion` đã thay đổi |
| `0` ở `markSyncedIfCurrent` | Không có hàng khớp, đã sync rồi, **hoặc** đã có revision cục bộ mới hơn |

Đừng tự động gọi kết quả `0` là “không có ghi chú”. Với CAS, nó có thể chính là tín hiệu **ngăn thành công một overwrite nguy hiểm**.

Nếu cần phân biệt xóa hàng với version conflict, repository có thể đọc lại bản mới nhất để phản hồi phù hợp. Nhưng việc đọc lại là một **snapshot mới**, không đảm bảo hàng không bị xóa một lần nữa ngay sau đó. Logic chính vẫn dựa vào điều kiện nguyên tử của UPDATE.

## 6. Tại sao một câu UPDATE đủ nguyên tử cho một field patch?

Một câu `UPDATE` của SQLite áp dụng **các thay đổi cột và điều kiện WHERE cùng trong một statement nguyên tử**. Trong ví dụ:

~~~sql
UPDATE notes
SET body = ?, bodyVersion = bodyVersion + 1,
    localRevision = localRevision + 1, pendingSync = 1
WHERE id = ? AND bodyVersion = ?;
~~~

Giữa việc kiểm tra `bodyVersion` và tăng version **không có một khoảng hở ở phía Kotlin** để hai coroutine cùng đọc version rồi ghi lại sai. Điều kiện WHERE được database đánh giá tại thời điểm statement thực thi.

So sánh cách sai:

~~~kotlin
// CỐ TÌNH SAI: read-modify-write bằng entity cũ.
suspend fun wrongSetPinned(id: Long, pinned: Boolean) {
    val note = dao.getById(id) ?: return

    // Một tác vụ khác có thể sửa title/body tại đây.

    dao.upsert(note.copy(isPinned = pinned))
}
~~~

Ngay cả khi `dao.getById` và `dao.upsert` đều là hàm `suspend`, chúng vẫn là **hai thao tác riêng**. Không có bảo đảm snapshot `note` chưa bị thay đổi bởi transaction khác.

### Khi nào dùng `@Transaction` hoặc `withTransaction`?

Một statement đơn lẻ đã có tính nguyên tử của statement; không cần bọc thêm transaction chỉ để thay một cờ. Nhưng nếu thao tác phải cập nhật **nhiều bảng/hàng**, ví dụ:

1. Đổi `body`;
2. Thêm một event vào bảng `sync_outbox`;
3. Cập nhật một chỉ mục thống kê phụ;

thì ba bước phải cùng **commit hoặc rollback**.

~~~kotlin
import androidx.room.withTransaction

suspend fun saveBodyAndOutbox(
    database: NotesDatabase,
    noteDao: NoteDao,
    outboxDao: SyncOutboxDao,
    id: Long,
    text: String,
    expectedBodyVersion: Long,
    now: Long
): Boolean = database.withTransaction {
    val changed = noteDao.saveBodyIfUnchanged(
        id = id,
        newBody = text,
        expectedBodyVersion = expectedBodyVersion,
        now = now
    )

    if (changed == 1) {
        // Một record outbox bền vững, cần schema + ID riêng.
        outboxDao.enqueueBodyChanged(id)
        true
    } else {
        false
    }
}
~~~

`SyncOutboxDao` ở đây là **interface phụ chưa được định nghĩa** vì bài tập trung vào field updates; khi tích hợp thật, bảng outbox phải có khóa idempotency, trạng thái và migration phù hợp. Do hai câu lệnh nằm trong cùng `withTransaction`, lỗi ở bước enqueue có thể khiến giao dịch rollback thay vì để note và outbox lệch nhau.

**Transaction không tự biết object Kotlin đang cũ.** Nếu vẫn đọc snapshot trước khi vào transaction rồi upsert toàn bộ entity cũ, bạn vẫn có thể ghi đè dữ liệu mới. Cần kết hợp **phạm vi cột cần ghi** và **version check** khi cạnh tranh cùng field.

## 7. So sánh @Insert, @Update, @Upsert và @Query UPDATE

Các API Room giải quyết các nhu cầu khác nhau.

| API | Mục đích | Rủi ro trong bài toán mất cập nhật |
| --- | --- | --- |
| `@Insert` | Thêm hàng mới | `REPLACE` có thể thay cả hàng khi trùng khóa; `ABORT` hữu ích khi phải bảo vệ insert lần đầu |
| `@Update` với entity toàn phần | Cập nhật các trường của entity | Nếu tham số đến từ snapshot cũ, các cột không liên quan vẫn có thể bị ghi lại |
| `@Upsert` với entity toàn phần | Thêm hoặc cập nhật dựa vào khóa | Không tự thực hiện merge theo ý định; object cũ có thể overwrite dữ liệu mới |
| `@Query("UPDATE ... SET col=...")` | Cập nhật rõ **tập cột** của một nghiệp vụ | Phù hợp nhất để kiểm soát field patch và điều kiện version |
| `@Update(entity = ...)` với POJO một phần | Room có thể sinh update chỉ các trường thuộc POJO patch | Có ích cho patch đơn giản, nhưng cần thêm logic CAS/revision/outbox khi có cạnh tranh |

### 7.1. `@Upsert` không có nghĩa “merge các giá trị mới nhất”

`@Upsert` dựa trên khóa hàng để insert hoặc update; nó **không biết** một giá trị `body` trong entity là mới hay cũ. Nếu bạn truyền cả `NoteEntity`, Room không tự xác định ý định của người dùng chỉ là đổi `isPinned`.

Không nên gán một thuộc tính không có trong dữ kiện của người dùng bằng cách copy từ entity stale rồi giả định Room sẽ “giữ field nào mới hơn”.

### 7.2. Partial entity của Room — khi nào có thể dùng?

Với phiên bản Room hỗ trợ cập nhật **partial entity**, bạn có thể định nghĩa POJO chứa khóa chính và trường được sửa:

~~~kotlin
data class NotePinPatch(
    val id: Long,
    val isPinned: Boolean
)

@Dao
interface SimpleNotePatchDao {

    @androidx.room.Update(entity = NoteEntity::class)
    suspend fun updatePinOnly(patch: NotePinPatch): Int
}
~~~

Mẫu này minh họa rằng Room có thể dùng **chỉ những trường có trong patch POJO** thay vì toàn bộ `NoteEntity`. Tuy nhiên:

- API trên **không tự tăng** `localRevision`, không đặt `pendingSync` và không bảo vệ một lần ghi Ghim cùng trường dựa trên snapshot đã cũ.
- Để cập nhật cùng lúc field nghiệp vụ, revision và pending flag như mục 5, `@Query UPDATE` rõ ràng và dễ review hơn.
- Nếu project có quy tắc field-level authorization hoặc optimistic locking, phải thể hiện chúng thành điều kiện/nghiệp vụ cụ thể.
- Quy tắc của `@Update(entity=...)` và cấu hình codegen có thể tùy phiên bản Room; hãy dùng Room hiện hành của dự án và test database thật.

**Đừng nhầm “partial entity” với “patch HTTP”.** Server có thể xử lý JSON PATCH theo quy tắc khác, gồm giá trị null, omit field và version/ETag. Cần thống nhất hợp đồng hai phía.

## 8. Không phải mọi cặp trường đều được tách hoàn toàn

Một số trường là **một nhóm bất biến**. Ví dụ hệ thống lưu `completedAtMillis` và `isCompleted` theo quy tắc:

- Khi `isCompleted = true`, `completedAtMillis` phải có giá trị.
- Khi `isCompleted = false`, phải có chính sách rõ về thời điểm hoàn thành cũ.

Nếu bạn cập nhật hai trường này bằng **hai câu UPDATE độc lập** mà không có transaction, một collector Flow hoặc một truy vấn khác có thể quan sát trạng thái không nhất quán sau bước thứ nhất.

Một statement kết hợp hợp lý hơn:

~~~sql
UPDATE lessons
SET isCompleted = 1,
    completedAtMillis = :completedAt,
    localRevision = localRevision + 1,
    pendingSync = 1
WHERE id = :lessonId;
~~~

Đây vẫn là **“cập nhật từng trường có chủ đích”**: ta ghi **đúng nhóm trường nghiệp vụ** phải nhất quán. Không nhất thiết tạo một DAO function cho mỗi cột; hãy tạo function theo **hành động người dùng và bất biến dữ liệu**.

Ví dụ nhóm trường tương ứng khác:

- `currencyCode` và `amountMinorUnits` khi một nghiệp vụ phải đảm bảo đơn vị tiền.
- `latitude` và `longitude` nếu tọa độ chỉ có ý nghĩa theo cặp.
- `documentStatus` và `approvedAt` khi trạng thái phê duyệt phải ghi cùng timestamp.
- `title` và một `normalizedTitle` được tính từ nó nếu ứng dụng lưu index riêng.

**Nguyên tắc:** Tách để tránh viết lại dữ liệu không thuộc ý định, **không tách đến mức phá vỡ tính toàn vẹn của một lệnh nghiệp vụ**.

## 9. Cập nhật cùng trường: optimistic concurrency và chính sách xung đột

Hai phép cập nhật có thể **đều chỉ sửa `title`** mà vẫn đè lên nhau:

~~~text
T0: title="A", titleVersion=4
T1: Editor X mở title="A", version=4
T2: Editor Y mở title="A", version=4
T3: X lưu title="B" -> titleVersion=5
T4: Y lưu title="C" dựa trên version=4
~~~

Nếu DAO chỉ dùng:

~~~sql
UPDATE notes SET title = :newTitle WHERE id = :id;
~~~

thì Y có thể ghi đè **B** bằng **C**. Thao tác đã tách đúng field nhưng **chưa chống stale write cùng field**.

### 9.1. CAS theo titleVersion

DAO ở mục 5 dùng:

~~~sql
WHERE id = :id AND titleVersion = :expectedTitleVersion
~~~

Kết quả:

| Bước | Giá trị trong Room | Yêu cầu | Số dòng thay đổi |
| --- | --- | --- | ---: |
| T0 | title A, version 4 | — | — |
| T3 | title B, version 5 | X gửi expected 4 | **1** |
| T4 | title B, version 5 | Y gửi expected 4 | **0** |

**0 dòng là một kết quả có ý nghĩa:** ứng dụng không ghi đè tiêu đề mới hơn. UI cần thông báo có thay đổi khác, cho người dùng xem bản hiện tại và **chọn giữ bản nào**, thay vì im lặng ghi lại.

### 9.2. Version theo từng field giảm conflict không cần thiết

Vẫn dùng ca T0, nhưng trong khi người dùng Y chỉnh title, một tác vụ khác chỉ đổi Ghim:

~~~text
titleVersion = 4
localRevision = 10
    |
    +-- Đổi isPinned -> localRevision = 11,
    |                     titleVersion vẫn = 4.
    |
    +-- Người dùng lưu title với expectedTitleVersion = 4
          -> cập nhật thành công, titleVersion = 5,
             localRevision = 12.
~~~

Nếu CAS chỉ dùng một `localRevision` tổng, thao tác đổi Ghim đã làm revision tăng, khiến lưu tiêu đề bị từ chối dù **không ai sửa tiêu đề**. Version riêng cho title/body cho phép hai trường độc lập không tranh nhau vô cớ.

**Đổi lại:** schema, migration và kiểm thử phức tạp hơn. Với một app ít người dùng hoặc không có sửa song song, một version tổng có thể đủ và dễ bảo trì hơn; chọn dựa trên yêu cầu thực tế.

### 9.3. Kết quả 0 cần thông báo, không tự retry mù

Khi CAS trả `0`, có các lựa chọn:

1. **Tải lại bản hiện tại** và hiện khác biệt giữa draft với giá trị đã lưu.
2. **Merge có chủ đích** nếu nghiệp vụ cho phép (ví dụ thêm tag mới vào set tags).
3. **Yêu cầu người dùng xác nhận overwrite**; sau xác nhận, dùng version mới và một lệnh update có kiểm soát.
4. **Retry có giới hạn** nếu biến đổi là phép toán có tính giao hoán và được định nghĩa chặt.

Không tự làm:

~~~kotlin
// SAI: conflict thì bỏ điều kiện version để ép lưu.
if (dao.saveTitleIfUnchanged(...) == 0) {
    dao.updateTitleWithoutVersion(id, staleTitle)
}
~~~

Cách này biến cơ chế chống overwrite thành **một bước trang trí vô tác dụng**.

## 10. Repository: hợp đồng field patch và trách nhiệm đồng bộ

UI không nên trực tiếp gọi DAO hoặc biết SQL. Tạo repository diễn đạt **ý định** chứ không yêu cầu truyền cả `NoteEntity`.

~~~kotlin
import kotlinx.coroutines.flow.Flow

sealed interface SaveTitleResult {
    data object Saved : SaveTitleResult
    data object ConflictOrMissing : SaveTitleResult
}

interface NoteSyncScheduler {
    fun requestSync()
}

class RoomNoteRepository(
    private val dao: NoteDao,
    private val syncScheduler: NoteSyncScheduler,
    private val nowMillis: () -> Long
) {
    fun observeNote(id: Long): Flow<NoteEntity?> =
        dao.observeById(id)

    suspend fun setPinned(id: Long, pinned: Boolean): Boolean {
        val updatedRows = dao.setPinned(
            id = id,
            pinned = pinned,
            now = nowMillis()
        )

        if (updatedRows == 1) scheduleBestEffort()

        return updatedRows == 1
    }

    suspend fun saveTitle(
        id: Long,
        newTitle: String,
        expectedTitleVersion: Long
    ): SaveTitleResult {
        val updatedRows = dao.saveTitleIfUnchanged(
            id = id,
            newTitle = newTitle,
            expectedTitleVersion = expectedTitleVersion,
            now = nowMillis()
        )

        if (updatedRows == 1) {
            scheduleBestEffort()
            return SaveTitleResult.Saved
        }

        return SaveTitleResult.ConflictOrMissing
    }

    private fun scheduleBestEffort() {
        try {
            syncScheduler.requestSync()
        } catch (cancel: kotlinx.coroutines.CancellationException) {
            throw cancel
        } catch (error: Exception) {
            // Không kết luận lưu Room thất bại vì chỉ scheduler lỗi.
            android.util.Log.w(
                "NoteSync",
                "Unable to schedule sync; note remains pending",
                error
            )
        }
    }
}
~~~

### Vì sao không truyền nguyên NoteEntity từ UI?

Một API như `repository.saveNote(note: NoteEntity)` làm giao diện dễ truyền một snapshot **có nhiều trường không chủ ý sửa**. Hợp đồng:

~~~kotlin
repository.setPinned(id = 42, pinned = true)

repository.saveTitle(
    id = 42,
    newTitle = "Ghi chú về Flow",
    expectedTitleVersion = 4
)
~~~

thể hiện **phạm vi ghi** ngay tại call site và dễ kiểm thử hơn.

Điều này cũng có lợi nếu sau này UI chuyển từ XML Views sang Compose: API repository không phụ thuộc vào dạng View hay state holder cụ thể.

### Khi scheduler lỗi

`dao.setPinned(...)` đã commit trước khi `scheduleBestEffort()` được gọi. Nếu việc enqueue WorkManager gặp lỗi, **thao tác lưu cục bộ vẫn đã thành công**; Room giữ `pendingSync=1` để hệ thống có thể phát hiện và enqueue lại về sau.

Tuy nhiên, vì **enqueue WorkManager và Room transaction không nguyên tử với nhau**, thiết kế offline-first cần cơ chế **reconciliation** khi ứng dụng khởi động/sự kiện nền thích hợp, hoặc **outbox bền vững** ghi trong transaction cùng note. Không được hứa eventual sync chỉ vì đã gọi `requestSync()` đúng một lần.

### Cần phân biệt lưu thành công với bản server xác nhận

`SaveTitleResult.Saved` chỉ nói rằng CAS update **trong Room** thành công. Nó **không có nghĩa server đã nhận** title mới. Thành phần đồng bộ và phần UI sẽ tiếp tục nhận `pendingSync` qua Flow.

## 11. ViewModel: giữ bản nháp title tách với bản đã commit

Một lỗi UI phổ biến khác: Room Flow phát một entity mới sau khi tác vụ khác đổi Ghim, rồi ViewModel **ghi đè tất cả ô nhập** từ entity đó. Nếu người dùng đang gõ title chưa lưu, nội dung draft có thể biến mất dù DAO chưa gây lỗi.

Ví dụ luồng:

~~~text
Room title = "Tiêu đề A"
User đang gõ draft = "Tiêu đề AB" (chưa lưu)
Một tác vụ khác đổi isPinned
Room Flow phát note mới (title vẫn "Tiêu đề A")
Nếu UI gán draftTitle = note.title vô điều kiện:
    draft bị lùi về "Tiêu đề A".
~~~

Cần tách:

- **`storedNote`:** bản đã commit trong Room và phát qua Flow.
- **`titleDraft`:** bản đang gõ, chưa chắc đã commit.
- **`titleDirty`:** draft khác bản nền và cần lưu.
- **`expectedTitleVersion`:** phiên bản title mà người dùng đang dựa vào khi sửa.
- **`editSequence`:** số lần sửa ở UI để không xóa trạng thái dirty của một draft **mới hơn** khi lượt lưu cũ hoàn tất.

### 11.1. State cấp màn hình

~~~kotlin
data class NoteEditorUiState(
    val loaded: Boolean = false,
    val storedNote: NoteEntity? = null,
    val titleDraft: String = "",
    val expectedTitleVersion: Long? = null,
    val titleDirty: Boolean = false,
    val savingTitle: Boolean = false,
    val editSequence: Long = 0,
    val message: String? = null
)
~~~

State này mô tả **ý định người dùng** và **dữ liệu đã lưu** mà không ép hai thứ luôn trùng nhau ở mọi emission Flow.

### 11.2. ViewModel đọc Flow nhưng không đè draft bẩn

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: RoomNoteRepository
) : ViewModel() {

    private val noteId: Long =
        checkNotNull(savedStateHandle["noteId"])

    private val _state = MutableStateFlow(NoteEditorUiState())
    val state = _state.asStateFlow()

    init {
        viewModelScope.launch {
            repository.observeNote(noteId).collect { stored ->
                _state.update { previous ->
                    val keepDraft =
                        previous.titleDirty || previous.savingTitle

                    previous.copy(
                        loaded = true,
                        storedNote = stored,
                        titleDraft = if (keepDraft) {
                            previous.titleDraft
                        } else {
                            stored?.title.orEmpty()
                        },
                        expectedTitleVersion = if (keepDraft) {
                            previous.expectedTitleVersion
                        } else {
                            stored?.titleVersion
                        }
                    )
                }
            }
        }
    }

    fun onTitleChange(newText: String) {
        _state.update { current ->
            current.copy(
                titleDraft = newText,
                titleDirty = true,
                editSequence = current.editSequence + 1,
                message = null
            )
        }
    }

    fun saveTitle() {
        val snapshot = _state.value
        val expected = snapshot.expectedTitleVersion ?: return

        if (!snapshot.loaded || !snapshot.titleDirty ||
            snapshot.savingTitle) {
            return
        }

        _state.update {
            it.copy(savingTitle = true, message = null)
        }

        viewModelScope.launch {
            try {
                when (
                    repository.saveTitle(
                        id = noteId,
                        newTitle = snapshot.titleDraft,
                        expectedTitleVersion = expected
                    )
                ) {
                    SaveTitleResult.Saved -> {
                        _state.update { current ->
                            val editedAgain =
                                current.editSequence !=
                                    snapshot.editSequence

                            current.copy(
                                savingTitle = false,
                                titleDirty = editedAgain,
                                // Lượt lưu này đã tăng titleVersion 1.
                                expectedTitleVersion = expected + 1L,
                                message = if (editedAgain) {
                                    "Bản trước đã lưu; còn sửa đổi mới."
                                } else {
                                    "Đã lưu trên thiết bị."
                                }
                            )
                        }
                    }

                    SaveTitleResult.ConflictOrMissing -> {
                        _state.update {
                            it.copy(
                                savingTitle = false,
                                titleDirty = true,
                                message = "Tiêu đề đã thay đổi ở nơi khác. " +
                                    "Hãy kiểm tra bản mới trước khi lưu."
                            )
                        }
                    }
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _state.update {
                    it.copy(
                        savingTitle = false,
                        titleDirty = true,
                        message = "Lưu thất bại. Bản nháp vẫn còn."
                    )
                }
            }
        }
    }

    fun setPinned(pinned: Boolean) {
        viewModelScope.launch {
            repository.setPinned(noteId, pinned)
        }
    }
}
~~~

**Giải thích cụ thể:**

1. `storedNote` được cập nhật theo Room Flow.
2. Nếu người dùng **đang gõ** hoặc **đang lưu**, emission Flow không được đè `titleDraft`.
3. `saveTitle()` chốt snapshot gồm text, version và `editSequence` khi nhấn nút.
4. Nếu trong lúc chờ DAO người dùng gõ thêm, `editSequence` đã thay đổi. Kết quả lưu snapshot cũ **không xóa `titleDirty` của bản mới**.
5. Khi CAS thất bại, ViewModel **giữ draft**, hiện thông báo cần kiểm tra dữ liệu mới; **không tự bỏ điều kiện version để ghi cưỡng bức**.
6. `setPinned` là event riêng và gọi DAO **chỉ sửa cờ Ghim**.

**Giới hạn mẫu:** Đây là ví dụ học thuật một màn, một lượt lưu title tại một thời điểm. Nó chưa giải quyết tình huống nhiều editor, đăng xuất/chuyển account, autosave bị hủy, xử lý lỗi `setPinned`, hoặc phiên bản title do server thay đổi giữa các lần thử. Ứng dụng thật cần chính sách UI cho merge/conflict và lưu draft có giá trị cao khi process death; ViewModel **không** thay thế Room cho dữ liệu bền vững.

### Tại sao không gọi save từ thân Composable?

Compose có thể recomposition nhiều lần. Một hàm ghi DB trong thân composable có thể chạy lại ngoài ý định. Hãy dùng **callback sự kiện** như `Button(onClick = viewModel::saveTitle)` hoặc một effect có key/ownership được thiết kế rõ khi thật sự cần autosave.

## 12. Compose hiển thị state, không dựng entity stale để upsert

Một màn Compose rút gọn:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorScreen(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    if (!state.loaded) {
        CircularProgressIndicator()
        return
    }

    val note = state.storedNote
    if (note == null) {
        Text("Không tìm thấy ghi chú.")
        return
    }

    Column(modifier = Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = state.titleDraft,
            onValueChange = viewModel::onTitleChange,
            label = { Text("Tiêu đề") }
        )

        Button(
            enabled = state.titleDirty && !state.savingTitle,
            onClick = viewModel::saveTitle
        ) {
            Text(
                if (state.savingTitle) "Đang lưu..." else "Lưu tiêu đề"
            )
        }

        Row {
            Text("Ghim ghi chú")
            Switch(
                checked = note.isPinned,
                onCheckedChange = viewModel::setPinned
            )
        }

        Text(
            if (note.pendingSync) {
                "Đã lưu cục bộ, chờ đồng bộ"
            } else {
                "Bản đã lưu đã được đồng bộ"
            }
        )

        state.message?.let { Text(it) }

        Text("Nội dung đã lưu: " + note.body)
    }
}
~~~

Đây là ví dụ trình bày dòng dữ liệu, chưa có bố cục thích ứng, validation cho title, sự kiện lỗi Ghim hoặc bản dịch đa ngôn ngữ. Trong dự án thật, đưa các chuỗi UI vào `strings.xml`, xử lý TalkBack/accessibility và định nghĩa **loading, empty, error** rõ ràng.

**Không viết:**

~~~kotlin
// CỐ TÌNH SAI: copy entity snapshot của UI rồi upsert toàn bộ.
Switch(
    checked = note.isPinned,
    onCheckedChange = { pinned ->
        viewModel.saveWholeNote(note.copy(isPinned = pinned))
    }
)
~~~

Nếu `note` bị chậm so với Room tại thời điểm click, `body` và `title` trong object có thể cũ. Việc cập nhật cờ Ghim phải chuyển thành **lời gọi theo ý định** `setPinned(id, pinned)`.

### Room Flow không chỉ phát đúng một cột

Tách `UPDATE title`, `UPDATE body`, `UPDATE isPinned` **không có nghĩa Room sẽ phát ba dòng Flow “chỉ trường thay đổi”**. Room thường theo dõi invalidation ở **cấp bảng** cho query: khi bảng `notes` thay đổi, một query quan sát note có thể chạy lại và phát entity mới.

Do đó:

- ViewModel phải tách draft bẩn khỏi entity phát lại.
- UI có thể dùng model state nhỏ hơn, `map`/`distinctUntilChanged` khi phù hợp để tránh xử lý không cần thiết.
- Không đồng nhất “cập nhật theo cột trong SQL” với “Flow phát theo cột”.
- Quan trọng nhất là **không lấy emission mới làm lý do ghi lại toàn bộ entity cũ**.

## 13. WorkManager và việc server xác nhận phiên bản cũ

Tách field update cục bộ là nửa đầu của vấn đề. Nửa sau xuất hiện khi một worker đang gửi một bản ghi đã lưu nhưng người dùng **tiếp tục chỉnh sửa**.

### 13.1. Timeline ACK đến muộn

~~~text
T0: Room note 42 có localRevision=10, pendingSync=true.
T1: Worker đọc snapshot revision 10 và gửi server.
T2: Người dùng sửa title -> Room revision 11, pendingSync=true.
T3: Server xác nhận đã nhận revision 10.
T4: Worker muốn đánh dấu đã đồng bộ.
~~~

**Cách sai:**

~~~sql
UPDATE notes SET pendingSync = 0 WHERE id = 42;
~~~

Nó đánh dấu **revision 11** đã đồng bộ dù server mới nhận **revision 10**.

**Cách đúng trong DAO của bài:**

~~~sql
UPDATE notes
SET pendingSync = 0
WHERE id = :id AND localRevision = :sentRevision AND pendingSync = 1;
~~~

Khi worker gửi `sentRevision=10` nhưng Room đã là 11, câu lệnh cập nhật **0 dòng**, giữ `pendingSync=true` cho bản mới.

~~~mermaid
sequenceDiagram
    participant UI as Compose
    participant DB as Room
    participant W as WorkManager Worker
    participant API as Server

    DB-->>W: Đọc note rev=10 pending=true
    W->>API: Gửi bản rev=10
    UI->>DB: Lưu title mới, rev=11 pending=true
    API-->>W: ACK rev=10
    W->>DB: markSyncedIfCurrent(id=42, sentRevision=10)
    DB-->>W: 0 rows
    Note over DB: rev=11 vẫn pending=true
    W->>API: Gửi bản rev=11 theo lịch/chính sách tiếp theo
    API-->>W: ACK rev=11
    W->>DB: markSyncedIfCurrent(id=42, sentRevision=11)
    DB-->>W: 1 row
    Note over DB: rev=11 pending=false
~~~

Đây là **sơ đồ điều kiện**; worker thực tế có thể được enqueue lại qua WorkManager, đọc pending mới và chạy theo ràng buộc mạng. Không hứa rằng một worker sẽ luôn gửi ngay bản mới sau khi nhận ACK bản cũ.

### 13.2. Worker phải lấy dữ liệu đã commit, không lấy draft UI

WorkManager có thể chạy sau khi Activity/Fragment đã bị hủy hoặc tiến trình app được tạo lại. Vì vậy worker đọc ghi chú **đã commit trong Room/outbox**, không giữ reference tới ViewModel, Compose state hoặc `Editable` trong TextField.

Một skeleton rút gọn về cách đọc pending:

~~~kotlin
suspend fun syncOne(
    dao: NoteDao,
    api: NotesRemoteApi,
    note: NoteEntity
) {
    // note là snapshot đã đọc từ Room.
    api.sendNote(
        id = note.id,
        title = note.title,
        body = note.body,
        pinned = note.isPinned,
        clientRevision = note.localRevision
    )

    // Chỉ đánh dấu synced sau ACK của server.
    dao.markSyncedIfCurrent(
        id = note.id,
        sentRevision = note.localRevision
    )
}

interface NotesRemoteApi {
    suspend fun sendNote(
        id: Long,
        title: String,
        body: String,
        pinned: Boolean,
        clientRevision: Long
    )
}
~~~

`sendNote` là API giả định, không phải lời hứa server hiểu `clientRevision` như một version toàn cầu. API thật cần **idempotency**, authentication, server version và xử lý conflict. WorkManager có thể retry, nên request phải chịu được việc gửi lặp theo hợp đồng backend.

### 13.3. Nguy cơ mới: đồng bộ từ server kéo một entity toàn phần về Room

Nếu server trả một bản note **cũ hơn local pending**, worker không nên gọi `dao.upsert(serverNote.toEntity())` vô điều kiện. Điều đó có thể xóa cả title/body người dùng vừa sửa offline.

Tối thiểu cần:

1. Xem local `pendingSync` và version liên quan.
2. Xác định server revision/ETag hoặc timestamp có hợp đồng đáng tin.
3. Phân biệt **field nào được phép server làm nguồn sự thật** và field nào đang có sửa đổi local chưa gửi.
4. Cập nhật từng trường hoặc merge trong transaction có điều kiện; nếu conflict, lưu trạng thái để người dùng/logic nghiệp vụ xử lý.
5. Chỉ xác nhận sync sau khi server đã ACK **đúng bản** và Room update có điều kiện thành công.

**Không dùng `updatedAtMillis` đơn lẻ như trọng tài tuyệt đối** khi đồng bộ nhiều thiết bị, bởi vì đồng hồ thiết bị có thể sai và timestamp có thể trùng nhau. Sử dụng server version/ETag hoặc một protocol conflict resolution rõ ràng khi có nhiều nguồn sửa.

## 14. Khi nào cần cập nhật hàng loạt hoặc migration?

### 14.1. Cập nhật cùng một field trên nhiều hàng

Ví dụ cần đặt `isPinned=false` cho một nhóm ghi chú do người dùng chọn:

~~~sql
UPDATE notes
SET isPinned = 0,
    localRevision = localRevision + 1,
    pendingSync = 1
WHERE id IN (:ids);
~~~

Đây là một thao tác hàng loạt **có chủ đích**, không phải upsert toàn bộ các entities cũ. Cần kiểm tra:

- Danh sách ID đã xác thực theo quyền người dùng chưa?
- Có cần thay `updatedAtMillis` hoặc version riêng cho pinned không?
- Số hàng cập nhật có đúng với số ID hợp lệ không?
- Khi có sync, làm sao phát event/outbox cho từng note?
- Nếu một phần ID không tồn tại, phải rollback tất cả hay chấp nhận phần có thật?

Chính sách nghiệp vụ quyết định cần transaction nhóm hay một UPDATE đủ.

### 14.2. Bổ sung version vào database đang dùng

Khi hệ thống đã phát hành với bảng `notes` **chưa có** `titleVersion` và `bodyVersion`, thêm cột không được tự coi là tương thích schema. Cần tạo **Room migration** tương ứng với version database mới, xác định giá trị khởi tạo cho hàng cũ và **test migration**.

Ví dụ dữ liệu cũ không có version:

~~~text
id=42, title="A", body="B", isPinned=false
~~~

Một chính sách migration có thể khởi tạo:

~~~text
titleVersion=0
bodyVersion=0
localRevision=0
pendingSync=false
~~~

Nhưng `pendingSync=false` chỉ đúng nếu nhóm đã xác định dữ liệu cũ chắc chắn đồng bộ; nếu không, cần đánh giá lại trạng thái trước khi chọn default. **Không xóa database hoặc dùng destructive migration trên dữ liệu thật chỉ để bổ sung vài cột.**

### 14.3. Ghi đè chủ đích vẫn có chỗ dùng

Có những thao tác nghiệp vụ **muốn thay cả bản ghi**: khôi phục backup, nhập bản ghi từ nguồn authoritative sau khi xác nhận không có local pending, hoặc reset dữ liệu theo yêu cầu người dùng. Khi đó full entity write có thể hợp lệ, nhưng phải:

- Nêu rõ ai/nguồn nào là authoritative.
- Không dùng stale snapshot của UI làm nguồn thay thế.
- Kiểm tra version/ownership hoặc thực hiện transaction phù hợp.
- Bảo vệ các trường khác (server ack, sync metadata, permissions).
- Có kiểm thử khôi phục/rollback nếu thay nhiều trường/hàng.

**Không quy kết `@Upsert` luôn sai.** Nó phù hợp cho insert/bootstrap hoặc dữ liệu mà toàn bộ entity mới thực sự là nguồn sự thật. Bài tập trung vào trường hợp **thao tác chỉ muốn đổi vài trường** nhưng lại ghi toàn bộ bản cũ.

## 15. Kiểm thử Room: chứng minh không còn lost update

Phép thử tốt cần cố tình tạo **snapshot cũ** và thay đổi các trường theo thứ tự có thể tái hiện, không chỉ nhấn một nút rồi kiểm tra app không crash.

### 15.1. Cấu hình database test

Database của ví dụ:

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

`exportSchema=false` chỉ dùng cho ví dụ tối giản. Dự án production nên xuất schema và kiểm thử migrations. Để test DAO, dùng **in-memory Room database** hoặc tệp database test được cô lập.

### 15.2. Instrumentation test với dữ liệu cụ thể

~~~kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteDaoPatchTest {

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

    private fun initialNote() = NoteEntity(
        id = 42L,
        title = "Tiêu đề A",
        body = "Bản A",
        isPinned = false,
        titleVersion = 4,
        bodyVersion = 5,
        localRevision = 10,
        pendingSync = false,
        updatedAtMillis = 1000L
    )

    @Test
    fun pinPatchDoesNotOverwriteNewerBody() = runTest {
        dao.insertInitial(initialNote())

        // Một tác vụ vừa lưu body mới.
        assertEquals(
            1,
            dao.saveBodyIfUnchanged(
                id = 42L,
                newBody = "Bản B",
                expectedBodyVersion = 5,
                now = 2000L
            )
        )

        // Một UI cũ chỉ yêu cầu bật ghim.
        assertEquals(
            1,
            dao.setPinned(
                id = 42L,
                pinned = true,
                now = 3000L
            )
        )

        val stored = requireNotNull(dao.getById(42L))

        assertEquals("Bản B", stored.body)
        assertTrue(stored.isPinned)
        assertEquals(6L, stored.bodyVersion)
        assertEquals(12L, stored.localRevision)
        assertTrue(stored.pendingSync)
    }

    @Test
    fun staleTitleEditCannotOverwriteNewerTitle() = runTest {
        dao.insertInitial(initialNote())

        assertEquals(
            1,
            dao.saveTitleIfUnchanged(
                id = 42L,
                newTitle = "Tiêu đề B",
                expectedTitleVersion = 4,
                now = 2000L
            )
        )

        // Editor khác vẫn dựa vào phiên bản tiêu đề 4.
        assertEquals(
            0,
            dao.saveTitleIfUnchanged(
                id = 42L,
                newTitle = "Tiêu đề C",
                expectedTitleVersion = 4,
                now = 3000L
            )
        )

        val stored = requireNotNull(dao.getById(42L))

        assertEquals("Tiêu đề B", stored.title)
        assertEquals(5L, stored.titleVersion)
        assertEquals(11L, stored.localRevision)
    }

    @Test
    fun oldServerAckCannotClearNewLocalPending() = runTest {
        dao.insertInitial(initialNote())

        // Worker đã giữ bản rev 10.
        val sentRevision = 10L

        // Người học bật ghim, tạo bản rev 11.
        dao.setPinned(id = 42L, pinned = true, now = 2000L)

        // Server mới xác nhận bản rev 10.
        assertEquals(
            0,
            dao.markSyncedIfCurrent(
                id = 42L,
                sentRevision = sentRevision
            )
        )

        assertTrue(requireNotNull(dao.getById(42L)).pendingSync)

        // Khi server ACK đúng rev 11, mới được chuyển synced.
        assertEquals(
            1,
            dao.markSyncedIfCurrent(
                id = 42L,
                sentRevision = 11L
            )
        )

        assertFalse(requireNotNull(dao.getById(42L)).pendingSync)
    }
}
~~~

**Các điểm xác minh:**

- Test 1: body đổi **A → B** trước; cập nhật `isPinned` không đưa body về A.
- Test 2: lần save title từ `titleVersion=4` thứ hai nhận **0 dòng**, không ghi đè B.
- Test 3: server ACK revision 10 không xóa `pendingSync` của revision 11; ACK đúng version mới thành công.

Test đang gọi DAO thực qua Room trên Android runtime, nên thuộc **instrumented test**; cần dependency AndroidX Test, Room và coroutine test phù hợp. Bài không chạy Gradle hoặc bộ test trên dự án cụ thể.

### 15.3. Kiểm thử ViewModel bằng fake repository

Để kiểm tra UI không đè draft sau một Flow emission:

1. Fake repository phát `title="A"`, `titleVersion=4`.
2. Người dùng nhập `titleDraft="AB"`, UI đặt `titleDirty=true`.
3. Fake phát một entity mới có **`isPinned=true`** nhưng title vẫn A.
4. Assert `titleDraft` vẫn **AB**.
5. Người dùng nhấn Lưu; fake giữ kết quả chờ bằng `CompletableDeferred`.
6. Khi đang chờ, người dùng gõ thêm **ABC**.
7. Fake trả `Saved` cho snapshot AB; assert UI vẫn `titleDirty=true` và draft **ABC**.
8. Với fake trả `ConflictOrMissing`, assert draft không bị xóa và UI có thông báo xử lý conflict.

Dùng `kotlinx-coroutines-test` để điều khiển dispatcher và scheduler. **Không** dựa vào `Thread.sleep(...)` để tạo race một cách may rủi.

### 15.4. Kiểm thử offline và UI

Trong end-to-end test:

- Bật airplane mode; sửa title và ghim note; kiểm tra Room vẫn commit và `pendingSync=true`.
- Khôi phục mạng; worker gửi note hiện hành và chỉ xóa pending sau ACK đúng revision.
- Đóng Activity rồi mở lại; nội dung đã commit được khôi phục từ Room.
- Xoay màn hình khi title draft đang bẩn; quyết định rõ dự thảo có được lưu qua `SavedStateHandle`/`rememberSaveable` hoặc cơ chế autosave riêng không.
- Dùng Compose UI Test kiểm tra nút Lưu, thông báo conflict và giao diện không tự quay về title cũ khi bật Ghim.
- Kiểm tra account isolation nếu ứng dụng hỗ trợ đăng xuất/chuyển tài khoản; pending note của tài khoản A không được đồng bộ bằng token B.

## 16. Bảng race và tiêu chí nghiệm thu

Một ma trận kiểm thử giúp hiểu **vì sao giải pháp bảo vệ được field cụ thể**.

| Tình huống | Thứ tự thực thi | Kỳ vọng |
| --- | --- | --- |
| **R1: body rồi Ghim** | `saveBody(B)` → `setPinned(true)` | body B vẫn còn, pinned true |
| **R2: Ghim rồi body** | `setPinned(true)` → `saveBody(B)` | pinned true vẫn còn, body B |
| **R3: hai tiêu đề cùng version** | X lưu B(version 4), Y lưu C(version 4) | X update 1 dòng; Y 0 dòng |
| **R4: đổi Ghim trong khi soạn title** | `setPinned` tăng localRevision, không tăng titleVersion | Lưu title với expectedTitleVersion cũ vẫn thành công nếu title chưa bị sửa |
| **R5: server ACK cũ** | Gửi rev10, local lên rev11, nhận ACK rev10 | pending rev11 vẫn true |
| **R6: UI Flow phát trong lúc gõ** | draft AB, Flow note mới do đổi Ghim | draft AB không bị đè bởi title A |
| **R7: lỗi DB khi lưu** | DAO ném exception/transaction rollback | Giữ draft và báo lưu thất bại |
| **R8: scheduler lỗi sau commit** | DAO ghi thành công, enqueue worker lỗi | Lưu cục bộ vẫn thành công; pending được reconciliation |
| **R9: hai lần bật/tắt Ghim rất nhanh** | Hai thao tác cùng field, thứ tự hoàn tất thay đổi | Chọn serialize, pinVersion CAS hoặc last-write-wins có chủ đích |
| **R10: server trả entity cũ** | Local đang pending, server pull bản cũ | Không upsert mù, áp dụng conflict/merge policy |
| **R11: process death sau commit** | DB đã commit, Activity/VM mất | Room còn dữ liệu; worker không phụ thuộc UI |
| **R12: thao tác nhiều bảng** | Lưu body và ghi outbox | Transaction tất cả hoặc rollback |

### Một số yêu cầu nghiệm thu có thể đo

- Không có code ở callback chỉ đổi Ghim mà gọi `@Upsert` toàn bộ `NoteEntity` lấy từ UI.
- Mỗi hành động có DAO method với **danh sách cột được SET minh bạch**.
- Có test chứng minh body B không bị lùi về A sau khi bật Ghim.
- Có CAS hoặc conflict policy tường minh cho trường có thể được sửa đồng thời.
- Có guard version cho ACK của worker nếu sync diễn ra trong khi local tiếp tục sửa.
- UI phân biệt bản nháp chưa lưu, bản đã lưu Room và bản đã sync server.
- Không mất dữ liệu đã commit sau activity recreation/process death trong các điều kiện lưu trữ bình thường.
- Schema migration được kiểm thử khi bổ sung các cột version cho dữ liệu production.

## 17. Các lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Hướng sửa |
| --- | --- | --- |
| Bật Ghim khiến body quay về bản cũ | `@Upsert(note.copy(...))` từ snapshot stale | `@Query UPDATE` chỉ `isPinned` + metadata |
| Hai editor cùng sửa title, bản sau đè bản trước | Cùng field, không có CAS | `WHERE titleVersion=:expected` và xử lý 0 dòng |
| Đổi Ghim khiến lưu title bị conflict vô cớ | CAS theo global revision | Nếu cần, dùng version riêng cho title |
| Flow phát update làm mất text đang nhập | ViewModel copy mọi field từ Room vào draft | Chỉ đồng bộ draft khi chưa dirty/saving |
| Worker báo synced cho bản mới chưa gửi | `UPDATE pendingSync=0 WHERE id=:id` | Guard bằng `localRevision=:sentRevision` |
| Không mạng thì app báo “Lưu thất bại” dù Room đã commit | Ghép local save với server ack thành một trạng thái | Tách `SavedLocally` và `PendingSync` |
| `@Transaction` đã thêm nhưng vẫn mất dữ liệu | Transaction ghi một snapshot cũ toàn phần | Sửa field scope và version; transaction không thay business semantics |
| DAO trả 0 dòng bị xem là insert thành công | Không kiểm tra return value | Xử lý missing/conflict đúng |
| Tăng revision ở ViewModel | Hai request dùng cùng revision snapshot | Tăng trong cùng câu SQL update |
| Dùng `updatedAtMillis` để chọn bản thắng khi lệch đồng hồ | Timestamp không phải concurrency token đáng tin | Dùng version/ETag/conflict policy |
| Đồng bộ server overwrite local pending | Blind upsert entity server | Merge/version/conditional update có chủ đích |
| Lưu body và outbox tách hai transaction | Crash tạo trạng thái không nhất quán | `withTransaction` hoặc durable outbox |
| Debug test chỉ chạy một đường click | Không tạo race stale snapshot | Viết ca R1–R12 có điều kiện/version cụ thể |
| Test sai bản Room sau migration | Schema thay đổi không có migration test | Export schema, MigrationTestHelper/Room migration tests |

### Không nhầm các cơ chế

- **Room transaction:** đảm bảo nhóm thao tác DB cùng commit/rollback.
- **SQL partial UPDATE:** đảm bảo **chỉ cột trong SET** được ghi theo một hành động.
- **CAS/version:** đảm bảo một write **không được thực hiện** nếu bản dữ liệu cùng phạm vi đã thay đổi.
- **Flow:** cung cấp **dữ liệu đã commit mới nhất** cho UI theo cơ chế quan sát, không bảo vệ draft đang gõ.
- **WorkManager:** đảm bảo công việc nền được lên lịch bền vững theo chính sách, **không** giải quyết xung đột version thay backend.
- **Server ETag/version/idempotency:** bảo vệ các tương tác phân tán qua nhiều thiết bị, điều mà `localRevision` đơn thuần không giải quyết.

## 18. Bài thực hành tổng hợp: cập nhật trường nào, giữ trường nào?

### Đề bài

Bạn có một ghi chú tại T0:

~~~text
id = 42
title = "Kotlin cơ bản"
body = "Bản A"
isPinned = false
titleVersion = 4
bodyVersion = 5
localRevision = 10
pendingSync = false
~~~

**Các sự kiện nối tiếp trong cùng một ca:**

1. Màn A mở ghi chú, giữ snapshot T0.
2. Màn B sửa body thành **“Bản B”** và gọi DAO với `expectedBodyVersion=5`.
3. Màn A dùng snapshot T0, bật `isPinned=true`.
4. Người dùng **bắt đầu soạn** title mới **“Kotlin Flow”**, dựa trên `titleVersion=4`, nhưng chưa nhấn Lưu.
5. Trước khi title được lưu, một tác vụ khác **chỉ** bật/tắt Ghim thêm một lần.
6. Người dùng **nhấn Lưu tiêu đề** với `expectedTitleVersion=4`.
7. Worker đọc snapshot phiên bản hiện tại và gửi lên server.
8. Trong khi worker chờ ACK, người dùng sửa body tiếp thành **“Bản C”** với `bodyVersion` hiện tại rồi lưu.
9. Server ACK **phiên bản worker đã đọc**, trong khi Room đã có revision lớn hơn.

**Hãy tự trả lời:**

1. Nếu ở bước 3 dùng `dao.upsert(oldNote.copy(isPinned=true))`, trường nào có thể bị mất cập nhật?
2. Viết câu SQL chỉ sửa Ghim, cập nhật `localRevision`, `pendingSync` và `updatedAtMillis`.
3. Sau bước 2, giả sử không có xung đột, `bodyVersion` và `localRevision` là bao nhiêu?
4. Sau bước 3 dùng **partial UPDATE**, body phải là A hay B?
5. Sau bước 5, vì chỉ Ghim thay đổi, title CAS ở bước 6 với `expectedTitleVersion=4` còn có thể thành công không?
6. Nếu một editor khác đã lưu title trước thành version 5, thao tác lưu title dựa trên version 4 cần trả bao nhiêu dòng?
7. Khi worker đã gửi revision N nhưng Room là revision N+1, lệnh ACK có được đặt `pendingSync=false` không?
8. Nếu thiết bị offline trong lúc Room đã lưu body C, UI được phép hiện trạng thái gì?
9. Khi Room Flow phát một entity mới vì Ghim thay đổi, ViewModel phải làm gì với `titleDraft` chưa lưu?
10. Nêu ít nhất **ba ca kiểm thử** chứng minh không mất cập nhật và một ca kiểm thử worker ACK cũ.

### Tự đối chiếu

**1.** Ghi nguyên `oldNote` có thể đưa `body` về **Bản A**, dù màn B vừa lưu **Bản B**. Nó cũng có thể ghi lại metadata `localRevision` cũ, khiến đồng bộ thêm nguy hiểm.

**2.** Một cập nhật Ghim có chủ đích:

~~~sql
UPDATE notes
SET isPinned = :pinned,
    localRevision = localRevision + 1,
    pendingSync = 1,
    updatedAtMillis = :now
WHERE id = :id;
~~~

**3.** Sau bước 2: `bodyVersion=6` và `localRevision=11`. `titleVersion` vẫn là 4.

**4.** Body vẫn **Bản B** sau bước 3. Ghim tạo revision 12, nhưng không có phép gán nào đụng `body`.

**5.** **Có.** Một thao tác đổi Ghim chỉ làm `localRevision` tăng, không sửa `titleVersion`. Do đó CAS của title dựa trên version 4 vẫn hợp lệ nếu **không có tác vụ nào thực sự sửa title**.

**6.** **0 dòng**, vì điều kiện `WHERE titleVersion=4` không còn đúng. Draft cần được giữ và người dùng xử lý conflict.

**7.** **Không.** DAO phải dùng `WHERE localRevision=:sentRevision`; khi version khác, cập nhật 0 dòng để bản mới còn pending.

**8.** **“Đã lưu trên thiết bị, chờ đồng bộ”** nếu Room đã commit thành công. Không được hiện “Đã đồng bộ” cho tới khi có ACK phù hợp.

**9.** Giữ nguyên `titleDraft` khi nó dirty hoặc đang lưu. Flow cập nhật `storedNote` và metadata mà không tự thay text chưa lưu của người dùng.

**10.** Test tiêu biểu: body B rồi Ghim vẫn body B; Ghim rồi body B vẫn giữ pinned; title CAS từ snapshot cũ trả 0; ACK revision cũ không xóa pending mới; test khi Room save lỗi giữ draft.

### Lập bảng trạng thái mong đợi

Các sự kiện dưới đây tính từ T0 và giả định các lệnh DB đều thành công: title được **soạn ở bước 4 nhưng chỉ commit ở bước 6**, còn thao tác Ghim bổ sung ở bước 5 là một lần cập nhật:

| Mốc | `titleVersion` | `bodyVersion` | `localRevision` | `pendingSync` |
| --- | ---: | ---: | ---: | --- |
| T0 | 4 | 5 | 10 | false |
| Sau lưu body B | 4 | 6 | 11 | true |
| Sau bật Ghim | 4 | 6 | 12 | true |
| Sau một lần cập nhật Ghim nữa | 4 | 6 | 13 | true |
| Sau lưu title “Kotlin Flow” | 5 | 6 | 14 | true |
| Worker đọc revision 14 | 5 | 6 | 14 | true |
| Sau lưu body C | 5 | 7 | 15 | true |
| Server ACK revision 14 | 5 | 7 | 15 | **true** |

**Cẩn thận với thứ tự:** Bản nháp title ở bước 4 **chưa làm tăng revision**; chỉ bước 6 mới commit. Vì vậy bước 5 tăng `localRevision` từ 12 lên 13 mà `titleVersion` vẫn là 4. Bước 6 tăng `titleVersion` lên 5 và `localRevision` lên 14, sau đó bước 8 tăng `bodyVersion` lên 7 và `localRevision` lên 15. Không cộng những tình huống thay thế khác vào cùng bảng.

## 19. Tổng kết và nguồn đọc thêm

**Sơ đồ nhớ nhanh:**

~~~mermaid
flowchart TD
    A["Người học sửa một trường"] --> B{"Hành động cần ghi gì?"}
    B -->|"Chỉ Ghim"| C["UPDATE isPinned + metadata"]
    B -->|"Title"| D["UPDATE title + titleVersion<br/>WHERE expectedTitleVersion"]
    B -->|"Body"| E["UPDATE body + bodyVersion<br/>WHERE expectedBodyVersion"]
    B -->|"Nhiều bảng cùng bất biến"| F["Room withTransaction"]
    C --> G["Room COMMIT"]
    D --> H{"Rows updated = 1?"}
    E --> H
    H -->|"Có"| G
    H -->|"Không"| I["Giữ draft; reload/merge/conflict"]
    F --> G
    G --> J["Room Flow → ViewModel → Compose"]
    G --> K["pendingSync/outbox → WorkManager"]
    K --> L["Server ACK revision N"]
    L --> M{"Room localRevision == N?"}
    M -->|"Có"| N["markSynced"]
    M -->|"Không"| O["Giữ pending cho revision mới"]
~~~

**Năm điều phải nhớ:**

1. **Tách update theo ý định:** chỉ ghi những cột thuộc thay đổi nghiệp vụ, không upsert toàn bộ stale entity khi người dùng chỉ đổi một field.
2. **Partial update giải quyết cạnh tranh khác field; CAS xử lý cạnh tranh cùng field.** Hai cơ chế hỗ trợ nhau nhưng không thay thế nhau.
3. **Tăng version ngay trong SQL**, không dựa vào snapshot version tăng trong ViewModel khi có concurrency.
4. **Giữ draft khỏi Room Flow emission:** state người dùng đang nhập khác với entity đã commit; chỉ đồng bộ khi hợp lệ.
5. **Guard server ACK bằng localRevision** để bản mới không bị đánh dấu synced bởi phản hồi dành cho bản cũ.

Nguồn Android Developers chính thức và tài liệu tham khảo:

1. [Room persistence library](https://developer.android.com/training/data-storage/room) — tổng quan Room, Entity, DAO và cơ chế lưu trữ.
2. [Accessing data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data) — `@Query`, update/delete, observable queries và coroutine.
3. [Room @Update API](https://developer.android.com/reference/androidx/room/Update) — cập nhật entity và partial entity.
4. [Room @Upsert API](https://developer.android.com/reference/androidx/room/Upsert) — cơ chế insert-or-update.
5. [Room transactions](https://developer.android.com/training/data-storage/room/transactions) — bảo đảm nguyên tử khi thay nhiều bảng/hàng.
6. [Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions) — bổ sung cột/version và kiểm thử migrations.
7. [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — local source of truth, pending writes và đồng bộ.
8. [Guide to app architecture](https://developer.android.com/topic/architecture) — phân tách data layer, ViewModel và UI.
9. [Kotlin Flow in Android](https://developer.android.com/kotlin/flow) — quan sát dữ liệu từ Room đến UI.
10. [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — quản lý state và state hoisting.
11. [WorkManager overview](https://developer.android.com/develop/background-work/background-tasks/persistent) — tác vụ nền bền vững và ràng buộc mạng.
12. [Android testing overview](https://developer.android.com/training/testing) — unit test, instrumented test và cách kiểm tra hành vi ứng dụng.

*Ghi chú tích hợp:* Các đoạn mã minh họa kiến trúc và DAO/Room ở một dự án giả định; cần cấu hình dependency Room/KSP hoặc KAPT, Lifecycle, Compose, Navigation, WorkManager, DI, migrations và schema phù hợp trước khi sử dụng trong ứng dụng thật. Không có thao tác chạy Gradle hay test trên repo ở bước viết bài này. Phạm vi hoàn thành chỉ là **ghi Markdown và cập nhật YAML**; **Content QA chuyên môn thuộc STEP 6**, được thực hiện sau.
