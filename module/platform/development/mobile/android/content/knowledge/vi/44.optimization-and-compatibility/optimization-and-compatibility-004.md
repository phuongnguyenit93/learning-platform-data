# Điều chỉnh truy vấn cùng index theo kết quả đo

Một màn hình ghi chú Android có thể chạy rất mượt khi dữ liệu chỉ có vài chục bản ghi nhưng bắt đầu khựng khi người dùng lưu hàng chục nghìn ghi chú, chuyển qua nhiều tài khoản hoặc đồng bộ hàng loạt từ server. Phản ứng quen thuộc là **thêm index ngay** hoặc “tối ưu Compose”, trong khi nguyên nhân có thể nằm ở truy vấn Room: đọc quá nhiều cột, lọc sai thứ tự, sắp xếp bằng bảng tạm, phân trang dùng `OFFSET` lớn hoặc thực thi công việc nặng trên luồng không phù hợp.

Bài thuộc chương **Tối ưu và tương thích** của lộ trình xây dựng ứng dụng Android bằng **Kotlin, Jetpack Compose, ViewModel, Room, Flow và WorkManager**. Mục tiêu là xây dựng một quy trình **đo trước, thay đổi một giả thuyết, đo lại**: dùng dữ liệu có phân bố đại diện; đọc `EXPLAIN QUERY PLAN`; thiết kế **index ghép khớp điều kiện lọc và thứ tự sắp xếp**; viết lại truy vấn để tránh tải body/ảnh không cần thiết; kiểm chứng cả **latency, CPU, số hàng đọc, kích thước database, chi phí ghi, tính đúng dữ liệu và độ tương thích Android**. Một query plan tốt **không tự chứng minh** màn hình đã nhanh lên, và một biểu đồ đẹp **không chứng minh** dữ liệu hay thứ tự phân trang còn đúng.

## 1. Mục tiêu và tình huống xuyên suốt

Sau khi học, bạn có thể:

1. Thiết lập thí nghiệm có **baseline đo được** trên dữ liệu đủ lớn, phân biệt đo một câu SQL với đo độ mượt màn Compose thực tế.
2. Dùng `EXPLAIN QUERY PLAN` và đo thời gian thực thi để tìm **full table scan**, bảng tạm sắp xếp, index được sử dụng và index chỉ mang lại lợi ích một phần.
3. Hiểu **quy tắc leftmost prefix** của index ghép cùng tác động của `=`, điều kiện phạm vi, `ORDER BY` và thứ tự `ASC/DESC`.
4. Thiết kế index `(accountId, isDeleted, updatedAtMs DESC, noteId ASC)` cho truy vấn danh sách ghi chú có lọc và sắp xếp ổn định, rồi chứng minh nó được dùng trong môi trường thử.
5. Giảm I/O bằng **projection DTO** thay vì `SELECT *`, phân trang với cursor (keyset) khi phù hợp và giới hạn kết quả có chủ đích.
6. Đo **p50/p95, độ dao động, cold/warm cache, chi phí insert/update/delete, số byte database** trước và sau thay đổi.
7. Viết **Room entity, DAO, index/migration, test kết quả và test Query Plan** không phụ thuộc vào thời gian “máy nào cũng phải bằng 10 ms”.
8. Tránh tối ưu sai khi dữ liệu không đều giữa tài khoản, số lượng ghi chú đã xóa lớn, truy vấn tìm kiếm khác mẫu hoặc WorkManager đang ghi đồng thời.
9. Kiểm tra tính đúng của tài khoản, thứ tự khi timestamp trùng, dữ liệu mới đến trong lúc phân trang và tương thích với bản database cũ.
10. Chọn **giữ/sửa/bỏ index** dựa trên bằng chứng và trade-off chứ không thêm index vô hạn.

### 1.1. Fixture của ứng dụng sổ tay

Trong bài, Room lưu ghi chú ở bảng `notes`. Mỗi ghi chú có `accountId`, `noteId`, `title`, `body`, `updatedAtMs`, `isDeleted` và `localRevision`. Có hai tài khoản test hoàn toàn **giả**:

| Thuộc tính | Giá trị của fixture |
| --- | --- |
| `acct-A` | **50.000** ghi chú, trong đó **500** có `isDeleted=1` |
| `acct-B` | **10.000** ghi chú, trong đó **100** có `isDeleted=1` |
| Tổng bảng | **60.000** ghi chú, **59.400** ghi chú chưa xóa |
| Số ghi chú chưa xóa của A | **49.500** |
| Số ghi chú chưa xóa của B | **9.900** |
| Kích thước trang hiển thị | **30** ghi chú mỗi lần |
| Thứ tự UX | `updatedAtMs DESC, noteId ASC` |
| Mục tiêu UI | Màn danh sách không giật khi mở, cuộn hoặc đồng bộ |
| Quy tắc bảo mật | Chỉ đọc dữ liệu theo **accountId đã xác thực** |

**Các số trong fixture là dữ liệu thiết kế test**, không phải số đo hiệu năng trên thiết bị thật. Những bảng số liệu latency ở phần sau chỉ là **ví dụ giả định để luyện cách ra quyết định**, không phải kết quả đã chạy benchmark trong bài này.

Giả sử các note có timestamp cập nhật không đều, có nhiều note cùng một `updatedAtMs` và body dài ngắn khác nhau. Nếu test chỉ dùng 30 hàng có timestamp luôn khác nhau, bạn có thể vô tình viết phân trang thiếu tie-breaker mà không bao giờ thấy lỗi.

### 1.2. Vấn đề được phát hiện

Màn danh sách của A ban đầu chạy:

```sql
SELECT *
FROM notes
WHERE accountId = :accountId AND isDeleted = 0
ORDER BY updatedAtMs DESC
LIMIT 30 OFFSET :offset;
```

Query này có nhiều câu hỏi cần đo:

- Có index nào được SQLite dùng cho `accountId` và `isDeleted` không?
- SQLite có phải dựng **temporary B-tree** cho `ORDER BY` không?
- Vì sao `SELECT *` đọc cả body của 30 note trong khi list chỉ cần tiêu đề và metadata?
- `OFFSET=30000` có đắt hơn `OFFSET=0` không?
- Khi timestamp trùng, thiếu `noteId` làm tie-breaker có khiến trang 1/2 trùng hoặc bỏ sót note không?
- WorkManager đang ghi/sửa note có làm kết quả đo thay đổi không?

Không kết luận câu trả lời chỉ từ mặt chữ SQL. Cần xác định **schema/index thực**, phân bố dữ liệu, query plan và thời gian trên thiết bị.

## 2. Quy trình tối ưu dựa trên bằng chứng

```text
Mô tả chậm theo trải nghiệm
            │
            ▼
Xác định 1 query + tình huống người dùng + dữ liệu đầu vào
            │
            ▼
Đo baseline (p50/p95, cold/warm, rows, disk, writes)
            │
            ▼
EXPLAIN QUERY PLAN + kiểm tra index/schema thật
            │
            ▼
Đưa giả thuyết cụ thể
    "Index ghép có thể lọc account và trả ORDER BY
     mà không cần sort tạm"
            │
            ▼
Thay một biến: query / projection / index
            │
            ▼
Đo lại trên CÙNG điều kiện, kiểm tra result correctness
            │
            ├── Nhanh hơn đủ mức và không hỏng write/storage?
            │       → giữ và thêm test hồi quy
            │
            └── Không / regression
                    → ghi nhận bằng chứng và thử giả thuyết khác
```

### 2.1. Phân biệt ba lớp thời gian

| Lớp | Đo gì? | Công cụ/nguồn phù hợp | Không chứng minh |
| --- | --- | --- | --- |
| **SQL/query** | Thời gian thực thi query + cursor traversal, rows trả, query plan | `SupportSQLiteDatabase`, query trace, `SystemClock.elapsedRealtimeNanos()` | Toàn bộ màn Compose có thể vẽ mượt. |
| **Repository/Room** | Mapping entity/DTO, coroutine dispatcher, Flow emissions, transaction | App profiler/trace kiểm soát, test repository | Pixel render cuối cùng và thao tác cuộn. |
| **UI end-to-end** | Thời gian mở màn, frame timing, jank, scroll responsiveness | Macrobenchmark/FrameTiming, Perfetto, trace UI có chọn lọc | Chỉ một index chịu trách nhiệm toàn bộ cải thiện. |

Một query có thể nhanh hơn nhưng **Composable vẫn giật** vì tạo/lọc hàng nghìn item trên main thread. Ngược lại, một màn list được cache có thể mở nhanh trong lần thứ hai dù SQL gốc vẫn tốn thời gian khi cache miss. Đừng dùng một chỉ số thay cho cả ba lớp.

### 2.2. Baseline phải tái lập

Trước khi đổi code, ghi lại:

1. **App commit/build, Room/SQLite/Android API level**, loại thiết bị, RAM và phiên bản hệ điều hành.
2. Dữ liệu test thực tế: số rows, tỷ lệ deleted, số account, phân bố timestamp, tỷ lệ body dài.
3. Câu SQL đầy đủ với **tham số an toàn**; không đưa nội dung ghi chú hoặc account ID thật vào report.
4. Index hiện có, database version, có/không các background workers tạo tải cạnh tranh.
5. Warm-up, số lần đo, mức cache (cold/warm) và trạng thái sạc/thermal.
6. Latency **median/p95** và độ biến thiên; số hàng/byte được materialize; kích thước database/WAL.
7. Chính xác cùng một thao tác UX: mở list A 30 dòng, cuộn trang 50, refresh sau sync.

Nếu trước thay đổi đo trên dữ liệu 100 rows, sau thay đổi đo trên dữ liệu 50.000 rows, số liệu không cùng điều kiện. Nếu thay SQL và index **cùng lúc**, vẫn có thể biết phương án mới tốt hay không, nhưng **khó quy lợi ích cho từng thay đổi**. Khi cần tìm nguyên nhân, tạo các biến thể tách biệt.

### 2.3. Chọn giả thuyết có thể phủ định

Ví dụ:

> “Với list query lọc `accountId=:A AND isDeleted=0` và sắp `updatedAtMs DESC, noteId ASC`, thêm index ghép đúng thứ tự sẽ giảm nhu cầu sort tạm và giảm p95 khi đọc 30 dòng đầu, trong khi không làm insert/outbox ghi chậm quá ngưỡng chấp nhận.”

Để phủ định giả thuyết: nếu plan vẫn dùng temp sort, p95 không đổi đáng kể, hoặc chi phí ghi tăng quá cao thì phương án này **không đạt**. Mục tiêu tốc độ và budget write/storage nên được **đặt trước khi xem kết quả**, tránh sau khi thử mới chọn một metric có lợi.

## 3. Schema Room và truy vấn cơ sở trước khi tối ưu

### 3.1. Entity minh họa phiên bản đầu

```kotlin
// com.example.notes.data.NoteEntity.kt — Room schema v1 trong ví dụ.
package com.example.notes.data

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
    val updatedAtMs: Long,
    val isDeleted: Boolean,
    val localRevision: Long
)
```

`@Entity(primaryKeys = ["accountId","noteId"])` tạo ràng buộc PK ghép. **Không** suy ra nó đã có index tối ưu cho sort theo `updatedAtMs`. SQLite sử dụng B-tree của primary key/unique constraint để phục vụ một số lookup, nhưng nó không tương đương index ghép theo thứ tự của list query.

### 3.2. Query ban đầu chưa tối ưu

```kotlin
// com.example.notes.data.NoteDao.kt — baseline.
package com.example.notes.data

import androidx.room.Dao
import androidx.room.Query

@Dao
interface NoteDao {
    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND isDeleted = 0
        ORDER BY updatedAtMs DESC
        LIMIT :limit OFFSET :offset
    """)
    suspend fun listBaseline(
        accountId: String,
        limit: Int,
        offset: Int
    ): List<NoteEntity>
}
```

Vấn đề không phải `SELECT *` luôn sai. Nó **phù hợp** khi màn chi tiết thực sự cần tất cả cột của một note theo khóa chính. Nhưng với màn danh sách 30 item, phần lớn thời gian UI chỉ cần `noteId/title/updatedAtMs/localRevision`. Nếu body chứa văn bản dài, giảm số byte SQLite phải đọc và Kotlin phải cấp phát có thể mang lại lợi ích — **cần đo**.

### 3.3. Quy tắc bảo mật và tính đúng không được hy sinh

Không “tối ưu” bằng cách bỏ `WHERE accountId = :accountId`. Bảng chứa dữ liệu nhiều tài khoản và ứng dụng offline có thể giữ bản ghi từ phiên trước. Chỉ query theo `noteId` hoặc global `LIMIT 30` có thể làm lộ tên/nội dung ghi chú của tài khoản khác. Khi điều chỉnh index/query:

- Giữ account scope từ **session đã xác thực**, không lấy trực tiếp giá trị user truyền vào deep link.
- Giữ lọc soft delete nếu UX không được hiển thị đã xóa.
- Giữ thứ tự ổn định, có tie-breaker, để test phân trang.
- Không bỏ bảo vệ backend: SQL filter trong thiết bị **không thay** authorization server.
- Không log SQL bind args với title/body/account ID thật chỉ để so query plan.

**Tối ưu chỉ đạt khi đúng kết quả**: query nhanh nhất nhưng lộ dữ liệu account khác là một lỗi nghiêm trọng, không thể ghi PASS hiệu năng.

### 3.4. Kỳ vọng của fixture

```sql
-- Đếm để xác minh độ lớn fixture (test IDs, không có PII).
SELECT accountId, isDeleted, COUNT(*)
FROM notes
GROUP BY accountId, isDeleted
ORDER BY accountId, isDeleted;
```

| Account | isDeleted=0 | isDeleted=1 | Tổng |
| --- | ---: | ---: | ---: |
| acct-A | 49.500 | 500 | 50.000 |
| acct-B | 9.900 | 100 | 10.000 |
| **Tổng** | **59.400** | **600** | **60.000** |

Một bài benchmark không nên dùng các giá trị này như thể chúng đã được đo trên dữ liệu production. Hãy dựng fixture test, kiểm tra count trước/sau, và ghi lại seed version để so sánh có ý nghĩa.

## 4. EXPLAIN QUERY PLAN: đọc dấu hiệu, không nhầm thành benchmark

SQLite có lệnh `EXPLAIN QUERY PLAN` trả mô tả **chiến lược dự kiến** cho một câu SELECT. Nó rất hữu ích để biết SQLite đang scan bảng, dùng index gì và có dùng bảng tạm cho ORDER BY hay không. **Nó không chạy đầy đủ query để đo latency**; số millis đo riêng.

### 4.1. Chạy query plan cho đúng câu SQL

```sql
EXPLAIN QUERY PLAN
SELECT accountId, noteId, title, updatedAtMs, localRevision
FROM notes
WHERE accountId = 'acct-A' AND isDeleted = 0
ORDER BY updatedAtMs DESC, noteId ASC
LIMIT 30;
```

**Chỉ dùng literal `acct-A` vì đây là account giả trong test**. Trong app thật, bind account ID theo session; không in giá trị bind ra log. Khi so plan, dùng **cùng SELECT, WHERE, ORDER BY, LIMIT** trước và sau thay đổi; nếu bạn giải thích plan của query A nhưng đo latency query B, kết luận dễ sai.

Một plan **có thể** hiện:

```text
SCAN notes
USE TEMP B-TREE FOR ORDER BY
```

Nghĩa là SQLite phải đọc nhiều row rồi dùng cấu trúc tạm để sắp xếp. Nhưng kết quả phụ thuộc schema, statistics, SQLite version và dữ liệu; nếu nó chọn index PK cho `accountId` thay vì `SCAN notes`, **không phải test lỗi**. Hãy ghi plan thực tế của thiết bị, tránh chép ví dụ minh họa thành “đã đo được”.

### 4.2. Ý nghĩa các cụm phổ biến

| Từ trong plan | Cách đọc | Cảnh báo khi kết luận |
| --- | --- | --- |
| `SCAN notes` | Quét bảng hoặc đường scan không tận dụng ràng buộc tìm kiếm như kỳ vọng. | Với bảng nhỏ, scan có thể vẫn nhanh hơn index. |
| `SEARCH notes USING INDEX ...` | Dùng index để tìm theo điều kiện. | Vẫn có thể cần fetch table rows hoặc sort. |
| `USING COVERING INDEX ...` | Cột cần trả đều lấy được từ index, không cần đọc bảng cho phần SELECT đó. | Không tự bảo đảm nhanh hơn trong mọi workload. |
| `USE TEMP B-TREE FOR ORDER BY` | SQLite phải dùng cấu trúc sắp xếp riêng. | Không có dòng này không bảo đảm latency tốt nếu vẫn scan quá nhiều rows. |
| `USING AUTOMATIC INDEX` | SQLite có thể tạo automatic index tạm cho một số query. | Đừng coi automatic index là thay thế ổn định cho index sản phẩm. |
| `MULTI-INDEX OR` | Một số OR query có thể dùng nhiều index. | Performance phụ thuộc thực tế, cần đo. |

**Không parse plan text như một API bảo đảm tương thích** ở production: câu mô tả là thông tin chẩn đoán, định dạng/chi tiết có thể đổi giữa phiên bản SQLite. Một test plan nên kiểm tra có ý nghĩa và ghi nhận sự khác biệt phiên bản, thay vì ràng buộc nguyên văn từng dòng/mã số plan.

### 4.3. Kiểm tra index hiện có

```sql
PRAGMA index_list('notes');
-- Với một index cụ thể:
PRAGMA index_xinfo('index_notes_accountId_isDeleted_updatedAtMs_noteId');
```

`index_list` cho biết index đang có trên bảng; `index_xinfo` cho thông tin các cột trong index, thứ tự và chiều sort theo khả năng phiên bản SQLite. Không tự suy từ tên index rằng các cột và hướng đã đúng: một index tên “notes_by_time” có thể chỉ chứa `updatedAtMs` và vẫn không tối ưu cho `accountId`.

### 4.4. Dùng EXPLAIN không đồng nghĩa QUERY đã chạy

Nếu `EXPLAIN QUERY PLAN` hiển thị `SEARCH ... USING INDEX`, cần bước tiếp theo:

1. Thực thi query thật với bind args/fixture.
2. Đọc **đủ các row** từ Cursor, không đo chỉ thời gian tạo Cursor.
3. So sánh p50/p95 và số rows thực nhận.
4. Kiểm tra đúng account, thứ tự và hàng đã xóa.
5. Đo cả chi phí ghi khi index được thêm.

**Tối ưu hóa dựa trên plan là một giả thuyết mạnh; tối ưu hóa được chấp nhận bằng kết quả đo và correctness.**

## 5. Nguyên lý index ghép: bộ lọc trước, thứ tự sau

SQLite dùng B-tree index để tìm kiếm và duyệt theo thứ tự khóa. Một index ghép là cấu trúc có thứ tự trên **nhiều cột**, ví dụ `(accountId, isDeleted, updatedAtMs DESC, noteId ASC)`. Cách chọn cột phải xuất phát từ câu SQL thật, không phải cứ đưa “cột hay được dùng” vào một index dài.

### 5.1. Leftmost prefix và dấu bằng

Với index:

```text
index(accountId ASC, isDeleted ASC, updatedAtMs DESC, noteId ASC)

Trình tự khóa logic:
  accountId
     └── isDeleted
            └── updatedAtMs giảm dần
                    └── noteId tăng dần
```

Query:

```sql
SELECT noteId, updatedAtMs
FROM notes
WHERE accountId = 'acct-A'
  AND isDeleted = 0
ORDER BY updatedAtMs DESC, noteId ASC
LIMIT 30;
```

Hai điều kiện bằng ở **các cột đầu** xác định một vùng nhỏ hơn của index. Trong vùng đó, các mục đã có thứ tự `updatedAtMs DESC, noteId ASC`, phù hợp với danh sách. SQLite **có thể** duyệt vùng tương ứng và dừng khi có đủ 30 hàng, thay vì sắp xếp tất cả note của A.

Nếu chỉ lọc `isDeleted = 0` mà **không có accountId**, index này thường **không tối ưu để seek trực tiếp** vào cột thứ hai, vì thiếu cột đứng đầu. Một số planner/version có thể dùng skip-scan sau thống kê phù hợp, nhưng **không mặc định** rằng mọi SQLite đều tận dụng được. Cần xem query plan trên phiên bản thực.

### 5.2. Tại sao thứ tự cột quan trọng?

| Index giả định | Query `accountId=? AND isDeleted=0 ORDER BY updatedAtMs DESC,noteId ASC` | Nhận xét |
| --- | --- | --- |
| `(updatedAtMs)` | Có thể duyệt theo thời gian nhưng phải kiểm tra account/flag từng row. | Khi nhiều account, có thể đọc nhiều hàng không thuộc A. |
| `(accountId)` | Lọc được một account, nhưng chưa đảm bảo sort theo time. | Có thể cần temp sort. |
| `(accountId, updatedAtMs DESC)` | Lọc account, hỗ trợ time order. | Bỏ `isDeleted` khỏi vùng equality, thiếu tie-breaker rõ. |
| `(accountId, isDeleted, updatedAtMs DESC, noteId ASC)` | Khớp equality prefix và toàn bộ sort. | Ứng viên mạnh cho query chính, cần đo chi phí duy trì index. |
| `(isDeleted, accountId, updatedAtMs DESC, noteId ASC)` | Cũng có thể hỗ trợ cả hai dấu bằng và sort trong query này. | Có thể hợp lệ; cần cân nhắc các query khác chỉ lọc account. |
| `(accountId, noteId)` | Giúp lookup theo account/note. | Không phải index sort theo updatedAtMs. |

**Đừng tuyệt đối hóa “cột có selectivity cao nhất phải đứng đầu”.** Với các điều kiện `=` trên cả hai cột, nhiều thứ tự có thể phục vụ query; chọn thứ tự bằng **workload tổng**, prefix được tái sử dụng, statistics và bằng chứng đo. Vì các màn hình khác cũng thường query theo account, `accountId` trước có thể hợp lý hơn trong ví dụ này.

### 5.3. Thứ tự ASC/DESC hỗn hợp

Yêu cầu UX:

```sql
ORDER BY updatedAtMs DESC, noteId ASC
```

Khác với:

```sql
ORDER BY updatedAtMs DESC, noteId DESC
```

Một B-tree index với hai cột cùng chiều có thể được SQLite scan ngược để đảo **cả hai chiều**. Nhưng với **thứ tự hỗn hợp DESC rồi ASC**, không thể giả định scan ngược một index `(updatedAtMs ASC, noteId ASC)` là tương đương. Thiết kế index có các order khớp query rồi kiểm tra `USE TEMP B-TREE`.

### 5.4. Khoảng giá trị, OR, LIKE và biểu thức

Một equality prefix thường tạo phạm vi truy xuất rõ. Sau khi gặp điều kiện **range** như `updatedAtMs < :time`, khả năng dùng tiếp các cột index để thu hẹp seek có thể hạn chế tùy điều kiện/plan. Các biểu thức `OR` phức tạp, `LOWER(title)`, `LIKE '%keyword%'`, hoặc biến đổi timestamp trong `WHERE` không tự động hưởng lợi như một query đơn giản lọc bằng.

Ví dụ:

```sql
-- Chưa chắc dùng index(updatedAtMs) hiệu quả để tìm substring.
SELECT noteId
FROM notes
WHERE title LIKE '%họp%';
```

Nếu màn tìm kiếm toàn văn là một workload riêng, cân nhắc **Room FTS** hoặc kiến trúc tìm kiếm phù hợp, nhưng nó cần index/chi phí ghi/test riêng. Đừng nhồi title/body vào index sort chỉ để chữa một truy vấn substring không cùng dạng.

### 5.5. Covering index và giới hạn thực tế

Một index được gọi là **covering** đối với *một query* khi nó chứa mọi cột cần thiết để kiểm tra và trả kết quả, nên engine có thể không đọc row ở bảng chính.

Với index bốn cột phía trên:

```sql
-- Có khả năng được phục vụ chỉ từ index:
SELECT noteId, updatedAtMs
FROM notes
WHERE accountId = 'acct-A' AND isDeleted = 0
ORDER BY updatedAtMs DESC, noteId ASC
LIMIT 30;
```

Nhưng:

```sql
-- Cần title, không nằm trong index hiện tại:
SELECT noteId, title, updatedAtMs
FROM notes
WHERE accountId = 'acct-A' AND isDeleted = 0
ORDER BY updatedAtMs DESC, noteId ASC
LIMIT 30;
```

Query thứ hai **không còn là covering** bởi index đó: nó thường phải đọc thêm row để lấy `title`. Không có nghĩa query sẽ chậm: chỉ lấy 30 title có thể hoàn toàn đáp ứng budget. **Đừng thêm body/title dài vào index chỉ để đạt nhãn COVERING INDEX**, vì index phình to, ghi đắt và ảnh hưởng nhiều workload.

## 6. Khai báo index đúng trong Room và migration cho người dùng cũ

### 6.1. Entity v2 với chỉ mục theo query đã đo

Giả sử sau khi đo và xác minh giả thuyết, đội phát triển quyết định thêm index vào Room v2:

```kotlin
// com.example.notes.data.NoteEntity.kt — bản v2.
package com.example.notes.data

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(
            value = [
                "accountId", "isDeleted",
                "updatedAtMs", "noteId"
            ],
            orders = [
                Index.Order.ASC, Index.Order.ASC,
                Index.Order.DESC, Index.Order.ASC
            ]
        )
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val updatedAtMs: Long,
    val isDeleted: Boolean,
    val localRevision: Long
)
```

**Phiên bản thư viện:** ví dụ minh họa cách khai báo `Index.orders` trong Room API có hỗ trợ thứ tự index; với project đang khóa version khác, đối chiếu annotation/API và exported schema **được Room compiler tạo thật** trước khi ship. Không tự giả định SQLite cũ hỗ trợ mọi dạng index mới mà không thử trên `minSdk`/device matrix.

### 6.2. SQL index tương ứng

```sql
CREATE INDEX index_notes_accountId_isDeleted_updatedAtMs_noteId
ON notes(
    accountId ASC,
    isDeleted ASC,
    updatedAtMs DESC,
    noteId ASC
);
```

Tên index là tên mặc định thường được Room tạo theo các cột trong `Index.value`; **đối chiếu tên, thứ tự, kiểu và chiều sort trong file schema v2 xuất thực tế**. Nếu đã đặt `name=...` tùy chỉnh trong entity, migration phải tạo **đúng tên đó**. Đừng sửa tên trong SQL nhưng quên sửa annotation, vì Room sẽ báo schema mismatch khi mở database từ bản cũ.

### 6.3. Bump schema version và migration (1→2)

Việc thêm index là một **schema change**. Đối với database production đã có người dùng, không thể chỉ thêm `@Index` vào entity v1 rồi bỏ qua migration.

```kotlin
// com.example.notes.data.NotesDatabase.kt
package com.example.notes.data

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 2,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

```kotlin
// com.example.notes.data.Migrations.kt
package com.example.notes.data

import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL("""
            CREATE INDEX
                index_notes_accountId_isDeleted_updatedAtMs_noteId
            ON notes(
                accountId ASC, isDeleted ASC,
                updatedAtMs DESC, noteId ASC
            )
        """.trimIndent())
    }
}
```

**Không tự thêm `IF NOT EXISTS` để che mọi lỗi cấu trúc.** Trong ví dụ v1 chưa có index này, vì vậy lệnh tạo phải thành công một lần theo Room migration. Nếu một bản release lịch sử đã có index khác cùng tên hoặc schema có biến thể, cần điều tra/reconcile chính xác chứ không lẳng lặng bỏ qua. Migration phải tạo index khớp entity v2 và file schema v2.

### 6.4. Đăng ký migration trong databaseBuilder

```kotlin
// Thiết lập trong dependency injection/application layer.
val database = Room.databaseBuilder(
    applicationContext,
    NotesDatabase::class.java,
    "notes.db"
)
    .addMigrations(MIGRATION_1_2)
    .build()
```

Thêm import `androidx.room.Room` ở file khởi tạo. Đây là minh họa Room v2 **chỉ có bảng notes** để tập trung vào index; ứng dụng thật còn attachments/outbox cần giữ nguyên trong danh sách entities và schema migration tương ứng. **Không** dùng `fallbackToDestructiveMigration()` để “cài lại index nhanh” khi database chứa ghi chú offline chưa đồng bộ.

### 6.5. Verify schema v1/v2 và giữ dữ liệu

Trước khi đổi index:

1. Commit `1.json` do Room v1 xuất từ bản đã phát hành.
2. Thêm index và tăng `@Database(version=2)`, build để Room xuất `2.json`.
3. Viết `MIGRATION_1_2` và đăng ký trong databaseBuilder thật.
4. Dùng `MigrationTestHelper.createDatabase(name,1)` tạo DB theo exported schema v1 rồi chèn fixture.
5. Chạy `runMigrationsAndValidate(name,2,true,MIGRATION_1_2)`.
6. So sánh đủ notes trước/sau, kể cả `accountId,noteId,title,updatedAtMs,isDeleted,localRevision`, và kiểm tra index thật.
7. Mở lại database bằng Room v2 DAO để xác nhận query và Flow hoạt động, không chỉ schema validation.

```kotlin
// Phần lõi trong Android instrumented migration test;
// helper được cấu hình bằng đúng NotesDatabase và schemas assets.
val oldDb = helper.createDatabase("notes-index-migration.db", 1)
// Chèn rows v1 theo fixture qua bind args tại đây.
oldDb.close()

val upgraded = helper.runMigrationsAndValidate(
    "notes-index-migration.db", 2, true, MIGRATION_1_2
)
try {
    // Kiểm tra counts + từng row + PRAGMA index_xinfo ở đây.
} finally {
    upgraded.close()
}
```

**Đây là fragment**, không phải file test chạy độc lập; `helper`, assets `1.json/2.json` và fixture cần cấu hình tương ứng. Nếu chỉ nâng trên **database trống**, bạn chưa chứng minh dữ liệu của người dùng v1 được giữ nguyên. Thay đổi index thường không cần copy bảng, nhưng vẫn có thể lỗi do đầy dung lượng hoặc thiếu đường migration; phải test rollback và không xóa dữ liệu.

### 6.6. Chi phí migration index trên thiết bị thật

Tạo index trên 60.000 rows cần duyệt dữ liệu và ghi một B-tree mới; với database lớn hơn, việc này có thể tiêu tốn CPU, disk và thời gian trong lần mở ứng dụng sau cập nhật. Đừng mặc định “thêm index chỉ tốn một vài ms”. Cần đo:

- Thời gian mở Room **lần đầu** sau upgrade, không chỉ query latency khi index đã tạo.
- Dung lượng trống cần thiết và database/WAL sau migration.
- Gián đoạn startup: UI nên có trạng thái loading khi database đang open/migrate, không chạy SQL nặng trên main thread.
- Thành công/rollback nếu storage gần đầy; dữ liệu cũ phải không bị xóa khi tạo index thất bại.
- Test từ **schema version cũ nhất còn được hỗ trợ**, không chỉ v1→v2 nếu sản phẩm thực có nhiều version.

## 7. Chỉnh truy vấn: projection vừa đủ, LIMIT đúng và thứ tự ổn định

Index không sửa được mọi vấn đề. Nếu app chỉ hiển thị 30 dòng mà DAO vẫn trả toàn bộ 49.500 ghi chú, rồi ViewModel mới `sortedByDescending` và `take(30)`, SQLite vẫn phải đọc/map rất nhiều hàng. **Đưa lọc, sort và limit xuống SQL** thường là bước quan trọng không kém tạo index.

### 7.1. DTO riêng cho màn danh sách

```kotlin
// com.example.notes.data.NoteListRow.kt
package com.example.notes.data

data class NoteListRow(
    val noteId: String,
    val title: String,
    val updatedAtMs: Long,
    val localRevision: Long
)
```

```kotlin
// Phương thức bổ sung trong NoteDao của mục 3.
@Query("""
    SELECT noteId, title, updatedAtMs, localRevision
    FROM notes
    WHERE accountId = :accountId AND isDeleted = 0
    ORDER BY updatedAtMs DESC, noteId ASC
    LIMIT :pageSize
""")
suspend fun firstPage(
    accountId: String,
    pageSize: Int
): List<NoteListRow>
```

DTO cần được ánh xạ từ các cột tương ứng. Khi ghép snippet vào một DAO thật, cần import `@Query`/type và giới hạn đầu vào `pageSize` trước khi gọi. Ví dụ repository áp dụng `require(pageSize in 1..100)` hoặc quy tắc tương đương; không cho một deep link tùy ý truyền `pageSize = 1_000_000` làm truy vấn chiếm toàn bộ RAM.

**Lợi ích dự kiến:** tránh đọc `body` cho màn list; chỉ tải body khi user mở màn Editor/chi tiết. Tuy nhiên query này vẫn lấy `title` từ bảng chính nên **không mặc nhiên là covering index** với index bốn cột ở trên. Hãy kiểm tra plan và đo. Trên màn list có nhiều thumbnail/ảnh, tối ưu metadata ảnh bằng query riêng/batching hoặc paging; đừng đọc bitmap BLOB cùng rows nếu UI chưa cần.

### 7.2. Sửa thứ tự để tất định khi timestamp trùng

Baseline:

```sql
ORDER BY updatedAtMs DESC
```

Với 10 ghi chú có cùng timestamp, SQLite **không có hợp đồng thứ tự cố định giữa 10 ghi chú đó** nếu không có tie-breaker. Nó có thể có thứ tự “trông ổn” trên một DB/device, rồi thay đổi khi index hoặc query plan đổi. Màn list/paging phải dùng:

```sql
ORDER BY updatedAtMs DESC, noteId ASC
```

Điều kiện để cặp này là thứ tự toàn phần trong một account: `noteId` **duy nhất trong account**. Với primary key `(accountId,noteId)`, điều kiện đó được đảm bảo cho dữ liệu hợp lệ. Nếu sản phẩm dùng ID không duy nhất, bổ sung một tie-breaker thật sự duy nhất khác; không chọn title vì nhiều note có thể trùng title.

### 7.3. SELECT * khi mở chi tiết lại có thể hợp lý

```kotlin
@Query("""
    SELECT * FROM notes
    WHERE accountId = :accountId AND noteId = :noteId
    LIMIT 1
""")
suspend fun findForEditor(
    accountId: String,
    noteId: String
): NoteEntity?
```

Đây là lookup **theo cặp khóa chính**, trả tối đa một row, và màn editor thật sự cần body. “Không dùng `SELECT *`” không phải quy tắc tuyệt đối; **đọc đúng cột đúng thời điểm** mới là mục tiêu. Nếu body/attachment rất lớn, vẫn cần thiết kế riêng cho việc tải từng phần.

### 7.4. Flow có thể phát nhiều lần dù SQL nhanh

Room `Flow<List<NoteListRow>>` phát khi các bảng liên quan invalidated; một worker update `localRevision` liên tiếp có thể kích hoạt nhiều lần query, còn Compose collect rồi vẽ lại list. Cần:

- Phân biệt **latency một query** với **tần suất query**.
- Dùng `distinctUntilChanged()` khi mô hình giá trị/equals phù hợp và số lần phát không cần thiết, nhưng không hy vọng nó ngăn SQL thực thi upstream.
- Tránh tạo một Flow mới trong mỗi lần recomposition nếu có thể giữ ở repository/ViewModel theo account scope.
- Đo số emissions và thời gian mapping/UI riêng với thời gian SQLite.
- Không “tối ưu” bằng cách bỏ update có ý nghĩa và để UI hiển thị trạng thái sync cũ.

Đối với list lớn hơn 30 rows, dùng Paging 3/Room PagingSource khi phù hợp, nhưng vẫn cần **index/schema** đúng; framework paging không làm phép `ORDER BY` sai trở nên tất định.

### 7.5. Truy vấn COUNT và lọc thuộc workload riêng

```sql
-- Một màn hiển thị số ghi chú chưa xóa của account:
SELECT COUNT(*)
FROM notes
WHERE accountId = 'acct-A' AND isDeleted = 0;
```

Index equality prefix của ví dụ có thể giúp COUNT này, nhưng **COUNT không phải miễn phí** nếu vẫn phải đếm hàng chục nghìn mục. Nếu UI không cần số chính xác ngay trong mỗi frame, có thể cập nhật theo thời điểm hoặc hiển thị bucket/trạng thái, song cần đảm bảo UX không nói số liệu sai. Với count cache, phải giải quyết invalidation khi Room ghi/xóa; không thay bằng biến `count++` rời rạc không transaction rồi gọi đó là tối ưu.

## 8. OFFSET sâu và keyset pagination: đừng trả lại bản ghi trùng

`LIMIT 30 OFFSET 30000` về ý nghĩa yêu cầu SQLite bỏ qua 30.000 hàng đủ điều kiện rồi mới trả 30 hàng tiếp theo. **Ngay cả khi index đã đúng**, engine vẫn thường phải duyệt một lượng lớn entries để bỏ qua OFFSET; latency có thể tăng cùng độ sâu.

### 8.1. Vì sao OFFSET là vấn đề với dữ liệu lớn?

```sql
SELECT noteId, title, updatedAtMs, localRevision
FROM notes
WHERE accountId = 'acct-A' AND isDeleted = 0
ORDER BY updatedAtMs DESC, noteId ASC
LIMIT 30 OFFSET 30000;
```

Với 49.500 note chưa xóa của A, đây là một trang có thể đạt được; nhưng `OFFSET 30000` buộc query đi qua vùng đầu của list. Với feed thường xuyên thêm/sửa note, các hàng đứng trước offset có thể thay đổi giữa hai lượt và khiến:

- Một note ở trang trước xuất hiện lại ở trang sau.
- Một note bị bỏ qua.
- Người dùng thấy item nhảy vị trí khi revision/updatedAtMs đổi.

Vấn đề thứ nhất là **hiệu năng**, vấn đề thứ hai là **tính nhất quán của paging**. Chỉ thêm index không tự giải quyết được sự thay đổi của tập dữ liệu giữa nhiều page.

### 8.2. Keyset cursor gồm hai thành phần

Với order `updatedAtMs DESC, noteId ASC`, giả sử **hàng cuối cùng đã hiển thị** của trang trước là:

```text
lastUpdatedAtMs = 1700000000000
lastNoteId      = "note-042"
```

Trang tiếp theo phải gồm:

- Các row có timestamp **nhỏ hơn** `lastUpdatedAtMs`; hoặc
- Các row có **cùng timestamp** nhưng `noteId` **lớn hơn** `lastNoteId`.

```sql
SELECT noteId, title, updatedAtMs, localRevision
FROM notes
WHERE accountId = :accountId
  AND isDeleted = 0
  AND (
      updatedAtMs < :lastUpdatedAtMs
      OR (
          updatedAtMs = :lastUpdatedAtMs
          AND noteId > :lastNoteId
      )
  )
ORDER BY updatedAtMs DESC, noteId ASC
LIMIT :pageSize;
```

**Kiểm tra dấu:** với timestamp DESC, trang sau dùng dấu `<`; với noteId ASC trong cùng timestamp, trang sau dùng dấu `>`. Đổi nhầm một dấu có thể làm mất hoặc lặp note, dù query trả rất nhanh.

### 8.3. DAO cho keyset

```kotlin
// Một phần của NoteDao.
@Query("""
    SELECT noteId, title, updatedAtMs, localRevision
    FROM notes
    WHERE accountId = :accountId
      AND isDeleted = 0
      AND (
          updatedAtMs < :lastUpdatedAtMs
          OR (
              updatedAtMs = :lastUpdatedAtMs
              AND noteId > :lastNoteId
          )
      )
    ORDER BY updatedAtMs DESC, noteId ASC
    LIMIT :pageSize
""")
suspend fun pageAfter(
    accountId: String,
    lastUpdatedAtMs: Long,
    lastNoteId: String,
    pageSize: Int
): List<NoteListRow>
```

Lần đầu dùng `firstPage()`; lấy `updatedAtMs/noteId` từ **row cuối** trang trước làm cursor cho `pageAfter()`. Không lấy `noteId` từ một row khác hay từ note đang được highlight.

### 8.4. Keyset không tự động nhanh trong mọi query plan

Điều kiện `OR` trong ví dụ biểu diễn đúng thứ tự cursor, nhưng SQLite planner có thể xử lý nó bằng chiến lược khác nhau theo phiên bản/statistics. **Không khẳng định** keyset luôn seek được đúng vị trí mà không quét một phần prefix; hãy so `EXPLAIN QUERY PLAN` và p95 ở trang sâu. Với workload cực lớn, có thể thử biến thể dùng hai nhánh điều kiện, thay đổi cấu trúc sort key hoặc cơ chế Paging/RemoteMediator — nhưng mỗi biến thể phải qua **correctness tests** với timestamp trùng.

### 8.5. Dữ liệu thay đổi giữa các lần lấy page

Keyset tránh phụ thuộc OFFSET và thường làm giảm nguy cơ dịch trang, nhưng không tạo **snapshot bất biến**:

- Nếu một ghi chú đã hiển thị được cập nhật và nhảy lên đầu, nó có thể đổi vị trí.
- Nếu một ghi chú chưa hiển thị được cập nhật tới thời điểm mới hơn cursor, nó có thể không xuất hiện trong các trang tiếp theo của lượt đọc hiện tại.
- Nếu sync import thêm rows, tập dữ liệu sau cursor thay đổi.
- Nếu user đổi account, cursor của A **không hợp lệ cho B**.

Tùy UX, có thể chọn **refresh toàn bộ PagingSource và dedupe theo khóa**, dùng một snapshot token/version logic, hoặc hiển thị nút “Có ghi chú mới” rồi refresh. Không giữ transaction Room mở trong nhiều phút chỉ để có snapshot xuyên hàng chục lần cuộn UI. **Định nghĩa rõ tính nhất quán cần có** và test nó.

### 8.6. Test dấu so sánh ở timestamp trùng

Giả sử tất cả thuộc account A, `isDeleted=0`, thứ tự:

| updatedAtMs | noteId |
| ---: | --- |
| 300 | `note-b` |
| 300 | `note-c` |
| 300 | `note-d` |
| 200 | `note-a` |
| 100 | `note-z` |

Nếu trang đầu có 2 hàng, nó phải là `(300,note-b)` và `(300,note-c)`. Cursor lấy `(300,note-c)`; trang hai **phải bắt đầu bằng** `(300,note-d)`, rồi `(200,note-a)`. Nếu chỉ lưu `lastUpdatedAtMs=300` và dùng `updatedAtMs < 300`, bạn **bỏ sót note-d**. Nếu dùng `noteId >= 'note-c'`, có thể lặp `note-c`.

### 8.7. Phân trang theo account và soft delete

Một cursor không nên là chuỗi tự do từ deep link để thay đổi account. Repository:

1. Lấy accountId từ session hiện tại.
2. Chỉ dùng cursor của cùng query definition (cùng account, sort, filter).
3. Áp giới hạn page size.
4. Khi user thay filter hoặc đổi account, **reset cursor**.
5. Khi xóa/khôi phục note, invalidation/refresh theo policy.

**Bảo mật và tính đúng được đo cùng hiệu năng:** không chấp nhận chỉ vì keyset đạt p95 thấp mà trang mới bắt đầu trả các note đã xóa hoặc note của tài khoản khác.

## 9. Đo thời gian SQL thật trên thiết bị: baseline, p50 và p95

`EXPLAIN QUERY PLAN` hỗ trợ giải thích, còn quyết định giữ index/query cần dữ liệu thời gian. Tránh lấy **một** lần chạy lúc vừa khởi động app làm “độ trễ trung bình của người dùng”. Nên có các lượt warm-up, số mẫu đủ lớn, báo median/p95 và phân tách cold/warm.

### 9.1. Đo toàn bộ Cursor consumption, không chỉ tạo Cursor

Một lỗi benchmark phổ biến:

```kotlin
// SAI nếu gọi đây là thời gian đọc hết dữ liệu:
// val start = SystemClock.elapsedRealtimeNanos()
// val cursor = db.query(sql)
// val elapsed = SystemClock.elapsedRealtimeNanos() - start
// cursor.close()
```

Một số công việc có thể được hoãn tới khi Cursor được duyệt. Để đo query hữu ích cho list, hãy đọc **tất cả các row và các cột cần dùng** trong khoảng đo, sau đó đóng Cursor bằng `use`.

### 9.2. Bộ đo Kotlin minh họa

```kotlin
// com.example.notes.performance.SqlBench.kt
package com.example.notes.performance

import android.os.SystemClock
import androidx.sqlite.db.SimpleSQLiteQuery
import androidx.sqlite.db.SupportSQLiteDatabase
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class SqlSample(
    val durationNs: Long,
    val rowsRead: Int,
    val titleCharsRead: Int
)

private const val LIST_SQL = """
    SELECT noteId, title, updatedAtMs, localRevision
    FROM notes
    WHERE accountId = ? AND isDeleted = 0
    ORDER BY updatedAtMs DESC, noteId ASC
    LIMIT ?
"""

private fun executeListSample(
    db: SupportSQLiteDatabase,
    accountId: String,
    pageSize: Int
): SqlSample {
    val statement = SimpleSQLiteQuery(
        LIST_SQL,
        arrayOf(accountId, pageSize)
    )
    val started = SystemClock.elapsedRealtimeNanos()
    var count = 0
    var titleChars = 0

    db.query(statement).use { cursor ->
        while (cursor.moveToNext()) {
            // Tiêu thụ đủ cột mà UI DTO cần.
            cursor.getString(0)  // noteId
            titleChars += cursor.getString(1).length
            cursor.getLong(2)    // updatedAtMs
            cursor.getLong(3)    // localRevision
            count += 1
        }
    }
    return SqlSample(
        durationNs =
            SystemClock.elapsedRealtimeNanos() - started,
        rowsRead = count,
        titleCharsRead = titleChars
    )
}

suspend fun sampleListQuery(
    db: SupportSQLiteDatabase,
    accountId: String,
    pageSize: Int = 30,
    warmups: Int = 10,
    repeats: Int = 50
): List<SqlSample> = withContext(Dispatchers.IO) {
    require(pageSize in 1..100)
    require(warmups in 0..100)
    require(repeats in 10..500)

    repeat(warmups) {
        executeListSample(db, accountId, pageSize)
    }
    List(repeats) {
        executeListSample(db, accountId, pageSize)
    }
}
```

**Giới hạn:** đây là **harness minh họa**, không phải phép benchmark đã chạy. Nó đo query + bước đọc Cursor trong một connection/trạng thái cụ thể. Nó không đo mapping qua DAO/Flow, network, Compose render hay thermal drift. Dùng database **test riêng**, không chạy benchmark nhiều vòng trên ghi chú riêng của người dùng, không log accountId thật. Đảm bảo không có thread khác đóng database trong lúc harness đang đọc.

### 9.3. Tính p50/p95 bằng một quy ước rõ

Để không mập mờ percentile, ví dụ dùng **nearest-rank**:

```kotlin
// Tiếp nối các declarations của SqlBench.kt.
import kotlin.math.ceil

data class SqlSummary(
    val p50Ms: Double,
    val p95Ms: Double,
    val minMs: Double,
    val maxMs: Double,
    val samples: Int
)

fun summarize(samples: List<SqlSample>): SqlSummary {
    require(samples.isNotEmpty())
    val sortedMs = samples
        .map { it.durationNs / 1_000_000.0 }
        .sorted()

    fun nearestRank(p: Double): Double {
        val rank = ceil(p * sortedMs.size).toInt()
        return sortedMs[(rank - 1).coerceIn(sortedMs.indices)]
    }
    return SqlSummary(
        p50Ms = nearestRank(0.50),
        p95Ms = nearestRank(0.95),
        minMs = sortedMs.first(),
        maxMs = sortedMs.last(),
        samples = sortedMs.size
    )
}
```

Khi ghép vào file Kotlin thật, **đặt import ở đầu file** (snippet tách để dễ đọc). “p95” theo nearest-rank có thể khác chút so với công thức nội suy của profiler khác; ghi rõ quy ước khi so số liệu. Không đo một mẫu rồi báo p95; với 50 mẫu, p95 vẫn khá nhiễu, nên lặp thí nghiệm nhiều lượt/thiết bị khi ra quyết định quan trọng.

### 9.4. Query plan có bind args

```kotlin
// Chỉ chạy trong test/diagnostics với dữ liệu giả,
// KHÔNG log bind args của người dùng thật.
import androidx.sqlite.db.SimpleSQLiteQuery
import androidx.sqlite.db.SupportSQLiteDatabase

fun explainPlan(
    db: SupportSQLiteDatabase,
    accountId: String,
    limit: Int
): List<String> {
    val statement = SimpleSQLiteQuery(
        """
        EXPLAIN QUERY PLAN
        SELECT noteId, title, updatedAtMs, localRevision
        FROM notes
        WHERE accountId = ? AND isDeleted = 0
        ORDER BY updatedAtMs DESC, noteId ASC
        LIMIT ?
        """.trimIndent(),
        arrayOf(accountId, limit)
    )
    return db.query(statement).use { cursor ->
        val detailColumn = cursor.getColumnIndexOrThrow("detail")
        buildList {
            while (cursor.moveToNext()) {
                add(cursor.getString(detailColumn))
            }
        }
    }
}
```

`detail` là phần mô tả của `EXPLAIN QUERY PLAN`; **không** phụ thuộc nguyên văn text trong logic ứng dụng. Các chuỗi query plan thu trên **test fixture** không nên bao gồm note content/ID thật; còn chính SQL text hoặc bind args của production cũng phải có chính sách logging nghiêm ngặt.

### 9.5. Cold vs warm: nói đúng điều đã làm

- **Warm query:** chạy lại cùng một truy vấn trên một database đang mở, sau warm-up; nhiều page/index có thể còn trong cache.
- **Cold-ish open/query:** đóng database rồi mở lại, tạo test process mới hoặc dùng cơ chế benchmark có kiểm soát; lưu ý OS page cache **vẫn có thể còn**, nên không tự gọi là cold toàn phần.
- **First open after migration:** bao gồm thời gian Room tạo index/schema validation; không so trực tiếp với warm SQL execution vì đó là phép đo khác.
- **UI cold start:** bao gồm Application, DI, Activity/Compose, Room open, data render và có thể WorkManager; cần test end-to-end riêng.

Đừng thử ép “cold” bằng cách reboot liên tục hoặc xóa cache hệ thống trên thiết bị người dùng. Sử dụng test device/emulator có thể reset, ghi rõ thủ tục, và không đem con số cold từ một setup khác vào bảng so sánh không giải thích.

### 9.6. Các nhiễu có thể làm sai kết quả

| Nguồn nhiễu | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Warm OS page cache | Lần 2 nhanh hơn hẳn lần 1. | Báo cold/warm riêng, cùng warm-up trong cả hai biến thể. |
| CPU throttling/thiết bị nóng | Những mẫu cuối chậm dần. | Cố định điều kiện nhiệt, nghỉ giữa lượt, theo dõi clocks khi cần. |
| WorkManager sync đang ghi | P95 nhảy vọt giữa lượt. | Đo isolated baseline trước; tạo thêm workload cạnh tranh có kiểm soát. |
| Dữ liệu thay đổi giữa hai benchmark | Rows/deleted count khác. | Reset fixture từ cùng seed, verify counts/checksum cấu trúc. |
| Logging/Debugger/Profiler overhead | Thời gian lệch và nhiều I/O phụ. | Đo release-like build, tắt logging không cần thiết, ghi môi trường. |
| Cursor không được đọc hết | Query trông “gần 0 ms”. | Consume tất cả rows/cột theo nhu cầu thực. |
| Thử nghiệm chỉ có 30 note | Index không tạo khác biệt có nghĩa. | Dùng 60.000 rows fixture và dữ liệu/size phân bố thực tế. |
| Mỗi lần test dùng account khác | Tỷ lệ note A/B khác 5 lần. | So đúng account hoặc báo các workload riêng. |

## 10. Đọc kết quả: nhanh hơn bao nhiêu, đổi lấy điều gì?

### 10.1. Bảng giả định minh họa cách đánh giá

**Lưu ý: mọi con số dưới đây là giả định để học cách phân tích, KHÔNG phải benchmark đã chạy.** Giả sử cùng thiết bị, fixture A 50.000 ghi chú, đọc 30 row đầu, 50 mẫu mỗi biến thể:

| Biến thể | Query | p50 (ms) | p95 (ms) | Plan minh họa |
| --- | --- | ---: | ---: | --- |
| V0 — baseline | `SELECT *`, ORDER BY chỉ time | 74 | 140 | Index PK theo account + sort tạm |
| V1 — projection + tie-breaker | Chỉ 4 cột + order ổn định | 35 | 70 | Lọc account, vẫn cần sort |
| V2 — V1 + index ghép | 4 cột + index theo filter/sort | 9 | 18 | Search index, không cần temp sort |

Từ V0 tới V2 trong ví dụ giả định:

- p50 giảm `74 - 9 = 65 ms`, tức **khoảng 87,8%**.
- p95 giảm `140 - 18 = 122 ms`, tức **khoảng 87,1%**.
- Tuy nhiên **không** suy rằng app thật sẽ nhanh hơn 88%. Nếu thiết bị/fixture khác hoặc cache đã warm, lợi ích có thể nhỏ hơn nhiều.

Chỉ khi có **kết quả đo thật**, test team mới thay bảng giả định này bằng số liệu được ghi lại có nguồn, build và thiết bị. Không dùng số ví dụ để trình bày “đã tối ưu thành công” trong release note.

### 10.2. Tách V1 khỏi V2 để biết lợi ích từ đâu

Nếu chỉ so V0 → V2, có ít nhất hai thay đổi: projection và index. Bảng có thêm V1 giúp thấy:

- Projection có thể giảm thời gian đọc/map body, dù index chưa đúng.
- Index giúp giảm scan/sort, đặc biệt khi account có nhiều rows.
- Cả hai thay đổi có thể tương tác; lợi ích cộng không nhất thiết bằng tổng riêng lẻ.

Muốn so index thực sự, giữ **chính xác cùng SQL V1** trên hai database có cùng fixture, khác nhau **chỉ ở index**. Không dùng kết quả `EXPLAIN` của V2 để chứng minh V1 kém nếu V1 đo query khác.

### 10.3. Trade-off ghi và dung lượng (giả định)

Giả sử cũng trong một bài đo **giả định**:

| Metric | Trước index | Sau index | Ý nghĩa |
| --- | ---: | ---: | --- |
| File DB sau checkpoint (MB) | 18 | 21 | Index tiêu thụ thêm disk. |
| Insert note p95 (ms) | 2,4 | 2,8 | Ghi cần duy trì thêm index. |
| Update `updatedAtMs` p95 (ms) | 3,2 | 4,5 | Cột nằm trong index, update có thể tốn hơn. |
| Delete batch thời gian (ms) | 28 | 34 | B-tree cần update khi row bị xóa. |
| List first-page p95 (ms) | 70 | 18 | Read path cải thiện lớn trong ví dụ. |

Đây **không** là kết quả thực, chỉ minh họa rằng thêm index có thể đánh đổi read latency lấy **write amplification, storage và thời gian upgrade**. Chú ý kích thước database SQLite có thể còn **free pages** sau khi drop index; kiểm tra thêm `PRAGMA page_count`, `PRAGMA freelist_count` và trạng thái WAL/checkpoint trước khi kết luận index tăng đúng bao nhiêu MB. Đừng dùng `VACUUM` trên production chỉ để benchmark thuận mắt: nó có chi phí và điều kiện an toàn riêng.

### 10.4. Đặt budget trước khi chấp nhận

Một nhóm phát triển có thể đặt **ngưỡng ví dụ**, cần hiệu chỉnh theo thiết bị và UX:

```text
Workload: 49.500 notes chưa xóa của account A, pageSize=30
Read first page: p95 <= 35 ms (benchmark SQL + Cursor)
Scroll page sâu: p95 <= 50 ms (query riêng)
Write p95 regression: <= 25% so với V1
DB growth sau checkpoint: <= 20% so với V1
Correctness: 0 sai account, 0 duplicate/skip do tie khi data cố định
Migration: thành công và giữ 100% fixture v1
```

Đây là **mục tiêu giả định**, không phải chuẩn Android. Nếu index giúp read từ 70 xuống 18 nhưng update latency tăng hơn budget, đội phát triển có thể cân nhắc index khác, chính sách batch writes, hoặc đổi UX. Không che regression write bằng cách chỉ báo p50 read.

### 10.5. P95 chưa mô tả toàn bộ jank

Frame rendering ở Compose chịu ảnh hưởng của nhiều giai đoạn: Room, mapping, Diff/Compose state updates, layout/measure/draw, image decode và scheduler. Một query p95 18 ms **không đảm bảo** mọi frame 60 Hz kịp 16,7 ms; cũng không có nghĩa mỗi frame phải chờ query đó. Hãy đo **frame timing/jank** ở test UI riêng, nhất là khi WorkManager đồng bộ nhiều note và Room Flow invalidated liên tục.

## 11. Chọn index cho toàn hệ thống, không chỉ một câu SELECT

Sổ tay có nhiều query: danh sách ghi chú, tìm một note, lọc đã xóa, outbox retry, sắp theo pin, tìm kiếm text. Một index tốt cho danh sách **không thay thế** các index cần thiết khác, nhưng thêm nhiều index tương tự cũng làm chi phí ghi tăng.

### 11.1. Workload inventory trước khi tạo index mới

| Workload | SQL đại diện | Gợi ý đo |
| --- | --- | --- |
| List chưa xóa theo thời gian | `WHERE accountId=? AND isDeleted=0 ORDER BY updatedAtMs DESC,noteId ASC LIMIT ?` | Index ghép 4 cột của bài. |
| Editor mở một note | `WHERE accountId=? AND noteId=?` | PK ghép có thể đã đủ, đo lookup. |
| Trang Trash | `WHERE accountId=? AND isDeleted=1 ORDER BY updatedAtMs DESC,...` | Index 4 cột cũng có thể hỗ trợ, nhưng đo phân bố deleted. |
| Đếm note chưa xóa | `COUNT(*) WHERE accountId=? AND isDeleted=0` | Equality prefix có ích, đo tần suất. |
| Outbox đến hạn retry | `WHERE accountId=? AND state='PENDING' AND nextAttemptAtMs<=? ORDER BY nextAttemptAtMs` | Bảng khác; có thể cần index riêng `(accountId,state,nextAttemptAtMs)`. |
| Tìm kiếm full text | `title/body contains query` | Index list không giải quyết; xem FTS/thư viện search. |
| Notes ưu tiên pinned | `ORDER BY isPinned DESC, updatedAtMs DESC,...` | Thứ tự khác, cần thử plan/giải pháp riêng. |

**Không tự tạo tất cả index trong bảng trên ngay.** Chỉ tạo khi workload có ích, query plan/latency/chi phí chứng minh; ghi index owner và lý do để sau này dọn các index không còn dùng.

### 11.2. Quá nhiều index có thể làm sync chậm

WorkManager có thể tải một batch 200 note rồi upsert vào Room. Mỗi index của `notes` cần được duy trì khi cột liên quan thay đổi. Nếu app tạo bảy index phần lớn trùng tiền tố, thời gian ghi/WAL có thể tăng, khiến UI Flow nhận update chậm và cuối cùng **màn list vẫn lag**.

Một chiến lược:

1. Đo read workload chính.
2. Thêm **một** index mục tiêu.
3. Đo insert/upsert batch khi WorkManager đang sync.
4. Kiểm tra index thừa có cùng prefix; không drop chỉ vì tên “trông giống”, xem query workload.
5. Chỉ loại bỏ index cũ bằng schema migration rõ ràng và đo regression của mọi query còn phụ thuộc nó.

### 11.3. Partial index, expression index và tương thích

SQLite có **partial indexes** (ví dụ chỉ chứa row chưa xóa) và **expression indexes** (ví dụ trên biểu thức chuẩn hóa), nhưng việc dùng chúng phụ thuộc phiên bản SQLite Android thực tế, cấu hình Room và khả năng kiểm chứng schema. Ví dụ SQL ý tưởng:

```sql
-- Ý tưởng cần kiểm tra support Room + SQLite thực tế,
-- KHÔNG copy nguyên vào migration khi chưa xác minh.
CREATE INDEX idx_visible_notes_by_account_time
ON notes(accountId, updatedAtMs DESC, noteId ASC)
WHERE isDeleted = 0;
```

Với fixture chỉ 1% note bị xóa, lợi ích giảm kích thước index so với index đầy đủ **có thể nhỏ**, trong khi query Trash vẫn cần giải pháp khác. Room `@Index` thông thường không phải API để khai báo mọi partial index tùy ý; nếu tạo một index thủ công “ngoài schema Room mong đợi”, việc validate migration có thể bị mismatch. Không triển khai partial/expression index vào production khi chưa thiết kế rõ **Room schema ownership**, migration và API-level matrix.

### 11.4. Thống kê planner và ANALYZE

SQLite có thể chọn plan không như bạn kỳ vọng nếu statistics không phản ánh phân bố dữ liệu. `ANALYZE`/cơ chế thống kê liên quan giúp query optimizer đưa ra quyết định dựa trên dữ liệu đã quan sát. Trên một số SQLite version, các pragma tối ưu hóa có thể khác nhau. Quy trình an toàn:

- So sánh query plan trên fixture đủ lớn trước/sau khi thống kê được cập nhật trong **môi trường thử**.
- Ghi rõ SQLite version/Android API.
- Không gọi `ANALYZE` hay `PRAGMA optimize` ở mỗi Compose recomposition hoặc mỗi lần màn list mở.
- Không cho planner-hint ép index như một “sửa tất cả” khi chưa đo across workload.
- Nếu production cần chính sách maintenance cho DB lớn, thử thời gian/chi phí và migration impact riêng.

**Index không phải lời hứa SQLite luôn chọn nó.** Kết quả đo phải quan sát **plan thực trên thiết bị và dữ liệu cụ thể**, không chỉ nhìn annotation đã có trong source.

## 12. Kết nối kết quả SQL với ViewModel, Compose và WorkManager

SQL có index đúng nhưng ứng dụng vẫn có thể lag khi dùng state sai phạm vi hoặc tạo nhiều truy vấn không cần thiết. Việc tối ưu cần đi từ database lên **repository, ViewModel, Compose** và tách rõ tác động của **WorkManager**.

### 12.1. Repository chỉ lấy page nhỏ theo session

```kotlin
// Phương thức query thêm trong NoteDao.
@Query("""
    SELECT noteId, title, updatedAtMs, localRevision
    FROM notes
    WHERE accountId = :accountId AND isDeleted = 0
    ORDER BY updatedAtMs DESC, noteId ASC
    LIMIT 30
""")
fun observeFirstPage(
    accountId: String
): kotlinx.coroutines.flow.Flow<List<NoteListRow>>
```

`LIMIT 30` được cố định trong ví dụ để Flow không phát cả 49.500 rows. Với màn có paging cuộn sâu, có thể dùng `PagingSource<Int,NoteListRow>`, Paging 3 và Room Paging tùy dự án; **không** tải tất cả rows vào Flow rồi `.take(30)` trên bộ nhớ. Nếu UX cho chọn page size, giới hạn đầu vào ở repository.

### 12.2. ViewModel không giữ dữ liệu account cũ khi user đổi phiên

```kotlin
// com.example.notes.ui.NoteListViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.NoteListRow
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

data class CurrentSession(
    val accountId: String
)

interface CurrentSessionSource {
    val session: Flow<CurrentSession?>
}

interface NoteListSource {
    fun observeFirstPage(
        accountId: String
    ): Flow<List<NoteListRow>>
}

data class NotesListUiState(
    val accountId: String? = null,
    val rows: List<NoteListRow> = emptyList()
)

@OptIn(ExperimentalCoroutinesApi::class)
class NoteListViewModel(
    sessions: CurrentSessionSource,
    source: NoteListSource
) : ViewModel() {
    val state: StateFlow<NotesListUiState> =
        sessions.session.flatMapLatest { current ->
            if (current == null) {
                flowOf(NotesListUiState())
            } else {
                source.observeFirstPage(current.accountId)
                    .map { rows ->
                        NotesListUiState(current.accountId, rows)
                    }
                    .onStart {
                        // Không tiếp tục hiện các note của account cũ
                        // trong lúc Room query account mới chưa phát.
                        emit(NotesListUiState(current.accountId))
                    }
            }
        }.stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            NotesListUiState()
        )
}
```

**Giới hạn:** `CurrentSessionSource` phải phản ánh **session đã xác thực**. Mã trên chỉ giới hạn UI; repository và backend cũng phải kiểm tra scope. `flatMapLatest` cancel subscription cũ nhưng các thao tác viết đã bắt đầu ở tầng khác cần session-generation guard. Không tự mở query không giới hạn để “ngăn flash dữ liệu cũ”.

### 12.3. Compose chỉ vẽ danh sách đã được phân trang

```kotlin
// com.example.notes.ui.NoteListScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteListRoute(
    viewModel: NoteListViewModel,
    onOpenNote: (String) -> Unit
) {
    val state = viewModel.state.collectAsStateWithLifecycle().value
    LazyColumn {
        items(
            items = state.rows,
            key = { row -> state.accountId + ":" + row.noteId }
        ) { row ->
            Column(
                modifier = Modifier.clickable {
                    onOpenNote(row.noteId)
                }
            ) {
                Text(row.title)
                Text("Revision: " + row.localRevision)
            }
        }
    }
}
```

**Vì sao key gồm accountId?** Hai tài khoản có thể cùng `noteId`; chỉ dùng `noteId` làm key trong một list vượt qua account switch có thể làm state của item Compose bị tái sử dụng sai. Nếu sản phẩm hiển thị thông tin riêng tư, ngoài reset rows khi session đổi còn cần kiểm tra navigation, cached previews và session authorization.

LazyColumn chỉ compose item cần hiển thị; nhưng nếu DAO trả 49.500 `NoteEntity` trước khi LazyColumn vẽ 30 dòng, **chi phí query/mapping vẫn đã phát sinh**. Phải giới hạn từ SQL/DAO ngay từ đầu.

### 12.4. Đo UI đúng cách

Để xác minh tối ưu mang lại tác dụng với người dùng:

1. Mở list từ **cùng trạng thái app** trên cùng thiết bị/fixture.
2. Đo thời gian từ user action tới item đầu xuất hiện và có thể thao tác, không chỉ từ ViewModel call tới Flow emitted.
3. Đo jank/FrameTiming khi cuộn nhiều trang và khi quay về list sau editor Save.
4. Dùng test-only trace markers/metrics không chứa nội dung ghi chú.
5. Ghi separate cases khi WorkManager chưa chạy và khi đang upsert batch.
6. Giữ đúng tài khoản A/B và số rows; không so màn A với màn B rồi quy chênh lệch cho index.

Macrobenchmark có thể đo startup/frame timing theo kịch bản trên thiết bị, còn **SQL microbenchmark** giúp cô lập phần SQLite. Khi đo Macrobenchmark, cấu hình build release-like/profileable/benchmark runner đúng; đo khi debugger/verbose log tắt và ghi model/thermal.

### 12.5. WorkManager cạnh tranh I/O với list query

WorkManager có thể đồng bộ 200 note một đợt, cập nhật `updatedAtMs` hoặc `localRevision` và khiến Room Flow invalidated. Với index theo updatedAtMs:

- Cập nhật cột trong index có chi phí B-tree maintenance.
- Transaction ghi dài có thể làm read latency tăng tùy journal/WAL và locking.
- Nhiều emissions liên tục khiến ViewModel/Compose xử lý nhiều list snapshots.
- Nếu WorkManager update note theo account B trong khi user đang xem A, test nên kiểm tra UI A không phát/đổi dữ liệu không cần thiết; Room invalidation theo bảng không nhất thiết phân biệt từng account, nên query có thể vẫn chạy lại.

Giải pháp không phải “tắt Flow” hoặc dùng dữ liệu stale vô hạn. Đo độ nhạy với sync batch, kiểm soát transaction size, coalesce domain updates nếu hợp lệ, dùng dispatcher/structured concurrency phù hợp và xây UX khi dữ liệu thay đổi. **Bất kỳ thay đổi nào cũng phải giữ tính nhất quán note + outbox và tránh mất revision.**

### 12.6. Không khóa main thread để đo hoặc migrate

Chạy 50 lượt SQL liên tiếp trên main thread có thể tạo jank/ANR và làm sai phép đo. App thực dùng Room suspend/Flow cho database work, benchmark test dùng `Dispatchers.IO` hoặc runner thích hợp. Với index migration, chuẩn bị màn loading khi lần mở DB đầu tiên cần tạo index lớn; **không** gọi database synchronously trong Composition.

## 13. Kiểm thử correctness và hiệu năng cùng nhau

Tốc độ không có ý nghĩa nếu query bị sai một row, tạo duplicates khi timestamp trùng hoặc bỏ sót dữ liệu của người dùng cũ sau migration. Phần này đưa ra những test nhỏ có thể làm nền cho instrumented/CI.

### 13.1. Một query test trên năm row cố định

Dùng data sau, cùng `acct-A`, `isDeleted=0`:

| accountId | noteId | updatedAtMs | title |
| --- | --- | ---: | --- |
| acct-A | note-b | 300 | B |
| acct-A | note-c | 300 | C |
| acct-A | note-d | 300 | D |
| acct-A | note-a | 200 | A |
| acct-A | note-z | 100 | Z |

Thêm **hai row độc lập gây nhiễu**:

- `acct-B/note-x` có `updatedAtMs=9999`, `isDeleted=0`, để bắt lỗi thiếu account filter.
- `acct-A/note-hidden` có `updatedAtMs=9998`, `isDeleted=1`, để bắt lỗi thiếu soft-delete filter.

**Expected trang đầu pageSize=2 của A:** `note-b, note-c`. **Expected trang hai theo cursor cuối (300,note-c):** `note-d,note-a`. **Expected trang ba:** `note-z`. Query phải **không trả** `note-x` hoặc `note-hidden`.

### 13.2. Instrumented DAO test với fixture nhỏ

```kotlin
// src/androidTest/.../NotePagingDaoTest.kt
package com.example.notes.data

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import android.content.Context

@RunWith(AndroidJUnit4::class)
class NotePagingDaoTest {
    @Test
    fun paginationKeepsStableOrderAndAccountScope() = runBlocking {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val db = Room.inMemoryDatabaseBuilder(
            context, NotesDatabase::class.java
        ).build()
        try {
            fun note(
                account: String,
                id: String,
                time: Long,
                deleted: Boolean = false
            ) = NoteEntity(
                accountId = account, noteId = id,
                title = id, body = "",
                updatedAtMs = time,
                isDeleted = deleted, localRevision = 1
            )
            val rows = listOf(
                note("acct-A","note-b",300),
                note("acct-A","note-c",300),
                note("acct-A","note-d",300),
                note("acct-A","note-a",200),
                note("acct-A","note-z",100),
                note("acct-B","note-x",9999),
                note("acct-A","note-hidden",9998,true)
            )
            rows.forEach { db.noteDao().insertForTest(it) }

            val first = db.noteDao().firstPage("acct-A",2)
            assertEquals(
                listOf("note-b","note-c"),
                first.map { it.noteId }
            )
            val last = first.last()
            val second = db.noteDao().pageAfter(
                "acct-A",
                last.updatedAtMs, last.noteId, 2
            )
            assertEquals(
                listOf("note-d","note-a"),
                second.map { it.noteId }
            )
            val last2 = second.last()
            val third = db.noteDao().pageAfter(
                "acct-A",
                last2.updatedAtMs, last2.noteId, 2
            )
            assertEquals(listOf("note-z"),third.map { it.noteId })
        } finally {
            db.close()
        }
    }
}
```

Bổ sung vào `NoteDao` test-compatible:

```kotlin
@Insert(onConflict = OnConflictStrategy.ABORT)
suspend fun insertForTest(note: NoteEntity)
```

**Điều kiện để dùng snippet:** cần đặt import `androidx.room.Insert`, `OnConflictStrategy` trong file DAO và đã ghép `firstPage/pageAfter` ở các mục trước. Ở production, không nhất thiết giữ phương thức insertForTest trong DAO chính; có thể dùng DAO insert phù hợp sẵn có hoặc fixture setup qua test-only helper. **In-memory test trên chỉ chứng minh correctness SQL/Room**, không chứng minh performance hay persistence qua process death.

### 13.3. Test index thật và schema migration trên disk

Thêm test với `MigrationTestHelper` như mục 6 và kiểm tra:

```sql
PRAGMA index_list('notes');
PRAGMA index_xinfo('index_notes_accountId_isDeleted_updatedAtMs_noteId');
PRAGMA user_version;
```

Đối chiếu thứ tự:

| Cột (key) | Hướng kỳ vọng |
| --- | --- |
| accountId | ASC |
| isDeleted | ASC |
| updatedAtMs | DESC |
| noteId | ASC |

Trong `PRAGMA index_xinfo`, xem các hàng có `key=1`, tên cột và cờ `desc`; không nhầm các hàng phụ/rowid thành cột key của index. Schema validation từ Room phải PASS sau migration; row count, nội dung, ID account và revision từ v1 phải giữ nguyên.

### 13.4. Test ngưỡng timing không quá cứng

**Không** viết test unit/JUnit dạng `assertTrue(elapsedMs < 5)` rồi chạy trên mọi emulator. Thời gian SQLite phụ thuộc thiết bị, thermal, file cache và CI. Một chiến lược:

- **Correctness tests** chạy ở mọi commit: deterministic, kết quả dữ liệu/schema phải chính xác.
- **Benchmark trên thiết bị chuẩn** chạy theo lịch/đợt release: đo p50/p95, report confidence và so baseline trên **cùng phần cứng**.
- **Alert regression** nếu vượt budget đã phê duyệt qua nhiều lần đo; xem trace trước khi quy lỗi cho index.
- Lưu số liệu benchmark có build hash, data seed version, Android API, Room version, SQLite version và điều kiện chạy.

Một test EXPLAIN có thể đánh dấu “cần xem plan” khi plan đổi nhưng không nên mặc định fail mọi Android version chỉ vì chữ `SCAN` xuất hiện với bảng nhỏ. Quan sát **kết quả đo + correctness** là tiêu chí chính.

### 13.5. Ma trận 24 phép thử

| ID | Thiết lập / workload | Kỳ vọng |
| --- | --- | --- |
| Q01 | 60.000 rows fixture, account A/B | Count đúng 50.000/10.000, deleted 500/100. |
| Q02 | First page A, 30 rows | Toàn bộ row thuộc A, `isDeleted=0`. |
| Q03 | Query baseline không index mới | Ghi plan/p50/p95 thực, không chép plan minh họa. |
| Q04 | Projection 4 cột | Không đọc body; kết quả list giống baseline theo khóa. |
| Q05 | Index bốn cột đúng chiều | Room validation và index_xinfo đúng. |
| Q06 | V1→V2 migration | Tất cả row và revision cũ còn nguyên. |
| Q07 | SQLite query plan V2 | Quan sát index/sort; lưu trace theo môi trường. |
| Q08 | Warm read p50/p95 V1 vs V2 | Cùng fixture/build/device/measurement. |
| Q09 | Deep OFFSET 30.000 | So latency riêng với OFFSET 0. |
| Q10 | Keyset page sâu | Đúng thứ tự, không skip/duplicate khi DB tĩnh. |
| Q11 | Nhiều timestamp trùng | Tie-breaker noteId ASC được áp dụng. |
| Q12 | Row account B có updatedAtMs rất mới | Không xuất hiện trên trang A. |
| Q13 | Row deleted của A rất mới | Không xuất hiện trên list active. |
| Q14 | Cursor A được dùng cho B | Repository reset/không chấp nhận scope sai. |
| Q15 | Thay filter/sort đang cuộn | Reset cursor, không giữ page từ query definition cũ. |
| Q16 | Update một note đã hiển thị | Refresh/dedupe theo policy, không giả định snapshot tĩnh. |
| Q17 | WorkManager sync 200 notes | Đo p95 đọc trong khi ghi, đảm bảo revision/outbox đúng. |
| Q18 | Insert/update/delete batch trước/sau index | Báo chi phí ghi, không bỏ qua regression. |
| Q19 | Dung lượng DB/WAL trước/sau | So sau checkpoint theo quy trình giống nhau. |
| Q20 | Cold-ish Room reopen | Đo riêng, ghi OS cache có thể còn. |
| Q21 | First open v1→v2 sau upgrade | Đo thời gian tạo index và rollback khi lỗi. |
| Q22 | UI Compose mở list/scroll | Đo frame/jank, không chỉ SQL latency. |
| Q23 | User logout A/login B | UI không hiện rows A trong lúc loading B. |
| Q24 | Thiết bị Android API khác nhau | Plan/latency ghi theo version, không ép text giống hệt. |

**Các case là độc lập khi so số liệu**, cần tạo/reset fixture thích hợp. Đặc biệt Q16 thay đổi dữ liệu trong lúc paging, không lấy kết quả đó làm expected của Q10 vốn giả định database tĩnh.

### 13.6. Test độ tương thích Android và phiên bản SQLite

SQLite được cung cấp trong môi trường Android và cũng có thể được triển khai qua các thư viện/driver tùy cấu hình Room, nên engine/version thực tế quan trọng. Khi có index hướng sort hỗn hợp, pragma hoặc migration:

1. Chọn ít nhất một thiết bị/emulator tại **minSdk thật** và một bản Android mới trong danh sách hỗ trợ.
2. Ghi `sqlite_version()` tại runtime test và Room version/build.
3. Kiểm tra `CREATE INDEX`, schema validation và actual query plan trên từng môi trường.
4. Đo SQL performance, đặc biệt với corpus lớn và trang sâu.
5. Đối chiếu item order/page contents theo cùng fixture.
6. Không viết logic product phụ thuộc vào nội dung chuỗi `EXPLAIN QUERY PLAN` cụ thể từng version.

```sql
SELECT sqlite_version();
PRAGMA user_version;
PRAGMA index_list('notes');
```

Nếu một thiết bị cũ gặp lỗi hỗ trợ index/driver, cần sửa migration/chiến lược theo compatibility matrix thật; không “fix” bằng cách drop toàn bộ database của người dùng đã có dữ liệu.

## 14. Những lỗi thường gặp khi điều chỉnh truy vấn và index

| Sai lầm | Vì sao nguy hiểm hoặc kết luận sai | Hướng sửa/kiểm chứng |
| --- | --- | --- |
| Thấy UI giật và lập tức thêm index. | Có thể bottleneck ở image decode, Compose layout, HTTP hoặc mapping. | Trace theo SQL/repository/UI trước; tìm đúng hotspot. |
| Dùng 30 rows thử rồi kết luận “không cần index”. | Dữ liệu nhỏ không phản ánh 50.000 rows. | Fixture theo phân bố/scale đại diện, đo account nhỏ và lớn. |
| Đo một lần rồi báo p95. | p95 cần phân bố mẫu, một lần chạy không có ý nghĩa. | Nhiều mẫu/lượt, ghi percentile method/thiết bị. |
| Đo Cursor creation nhưng không traverse rows. | Bỏ sót chi phí đọc/decode. | Đọc đủ rows và cột, đóng Cursor bằng `use`. |
| Đo trước ở debug nóng, sau ở release lạnh. | Không cùng điều kiện. | So trên cùng build mode/device/cache/thermal hoặc tách rõ nhóm. |
| Đo V0 query khác V2 nhưng quy mọi cải thiện cho index. | Thay cả projection/tie-breaker/limit. | A/B test cùng SQL khác index; tách các biến thể. |
| Gọi `EXPLAIN QUERY PLAN` là benchmark. | Plan không cho latency thật. | Đo SQL + cursor p50/p95; dùng plan để giải thích. |
| Hard-code nguyên văn plan text vào logic ứng dụng. | SQLite version khác có thể đổi mô tả. | Chỉ dùng plan trong test/diagnostics, kiểm tra ý nghĩa. |
| Thấy `USING INDEX` rồi kết luận đã covering. | Có thể vẫn đọc bảng để lấy title/body. | Phân biệt `USING INDEX` với `USING COVERING INDEX` và đo I/O. |
| Dùng index chỉ `updatedAtMs` cho query đa account. | Có thể quét nhiều hàng account khác rồi mới lọc. | Đo index có equality prefix `accountId,isDeleted`. |
| Thêm `(accountId,isDeleted)` nhưng quên order. | Có thể vẫn temp sort hàng chục nghìn notes. | Xem `ORDER BY` và index theo suffix sort. |
| Đảo hướng sort noteId trong index mà không test. | `DESC,ASC` khác `DESC,DESC` khi timestamp trùng. | Test index_xinfo + kết quả paging/trang trùng time. |
| Mọi index đều đặt cột “selectivity cao” đầu tiên. | Bỏ qua prefix được các workload khác dùng. | Xem equality/range/order, query inventory và actual plan. |
| Giả định SQLite luôn chọn index mới. | Planner dựa vào statistics/version/dữ liệu. | Quan sát EXPLAIN thật, p95 và phân bố input. |
| Dùng `SELECT *` ở list rồi convert sang DTO trong Kotlin. | SQLite vẫn đọc body lớn trước khi bỏ. | Projection trong SQL chỉ lấy field list cần. |
| Load toàn bộ rows rồi `take(30)` trong ViewModel. | Tốn I/O, mapping và RAM không cần thiết. | `LIMIT`/PagingSource ở DAO. |
| Chỉ sort `updatedAtMs DESC`, không có tie-breaker. | Thứ tự khi timestamp trùng không xác định. | `ORDER BY updatedAtMs DESC,noteId ASC`. |
| Dùng `LIMIT/OFFSET` rất sâu mà không đo. | Engine vẫn phải duyệt nhiều row để skip. | So p95 ở trang sâu; xem keyset hoặc UX load hơn. |
| Dùng keyset chỉ với timestamp. | Bỏ các note có timestamp bằng cursor. | Cursor gồm `updatedAtMs` và `noteId`, đúng dấu. |
| Dùng `noteId >= lastId` trong keyset ASC. | Dễ lặp hàng cuối trang trước. | Dùng `noteId > lastId` khi timestamp bằng. |
| Cho rằng keyset bảo đảm snapshot khi sync đang sửa rows. | Row có thể đổi vị trí giữa các lần đọc. | Chọn refresh/dedupe/snapshot policy và test concurrency. |
| Tái sử dụng cursor A cho account B. | Sai thứ tự và có nguy cơ scope dữ liệu. | Bind cursor vào query definition/session, reset khi đổi. |
| Bỏ `isDeleted=0` để query nhanh hơn. | Hiển thị ghi chú đã xóa. | Correctness gating bắt buộc, đo alternative index. |
| Bỏ account filter để dùng index thời gian. | Có thể lộ ghi chú của tài khoản khác. | Session-scoped WHERE, test account B timestamp rất mới. |
| Thêm `title/body` dài vào covering index. | Index phình, ghi chậm, storage tăng. | Chấp nhận fetch 30 title; đo thay vì chạy theo nhãn covering. |
| Chỉ tối ưu read, bỏ qua upsert WorkManager. | Batch sync và startup có thể chậm hơn đáng kể. | Đo insert/update/delete p95 và WAL/size. |
| Tạo nhiều index trùng prefix vì từng màn cần nhanh. | Write amplification và migration cost tăng. | Kiểm kê workload/index, đo tổng chi phí và dọn đúng cách. |
| Tạo manual SQL index nhưng quên `@Index`/Room schema. | Room validation/migration mismatch. | DDL khớp annotation và exported schema. |
| Thêm `@Index` nhưng không tăng DB version. | App nâng cấp có thể không có index trên disk. | Bump version, migration và test v1→v2. |
| Dùng `fallbackToDestructiveMigration()` để sửa lỗi index. | Mất ghi chú offline/outbox chưa sync. | Giữ dữ liệu, sửa migration và rollback đúng. |
| Chỉ thử migration trên database trống. | Không chứng minh người dùng cũ được giữ note. | Tạo fixture v1 đủ rows, compare dữ liệu trước/sau. |
| Không đo lần mở đầu sau tạo index. | Thời gian index build có thể gây loading dài. | Benchmark upgrade riêng, disk-space/rollback test. |
| Lấy file size khi WAL chưa checkpoint rồi so vô điều kiện. | File `-wal`/free pages thay đổi, số MB dễ hiểu sai. | Đo cùng checkpoint protocol, file DB/WAL, page_count/freelist. |
| Gọi `ANALYZE` mỗi lần vào list. | Bổ sung I/O không cần thiết, có thể chặn UI. | Test thống kê/maintenance theo policy phù hợp. |
| Tạo partial index bằng SQL mà bỏ qua Room schema ownership. | Index không đúng validation/compatibility. | Thiết kế schema, migration, minSdk/version test rõ. |
| Viết benchmark trên main thread của app. | Chính phép đo tạo jank/ANR. | Test runner/Dispatchers.IO, release-like build. |
| Chỉ xem p50, không xem p95. | Tail latency vẫn có thể gây giật. | Báo p50, p95, min/max, outliers và frame timing. |
| Giảm p95 nhưng sai thứ tự/thiếu rows. | Performance PASS không có ý nghĩa. | Correctness tests phải chặn release trước. |
| Hard-code số liệu giả định thành báo cáo “đã chạy”. | Đánh lừa quyết định kỹ thuật. | Gắn rõ giả định và thay bằng run records có nguồn. |

### 14.1. Cây chẩn đoán đơn giản

```text
Màn danh sách chậm
       │
       ▼
DAO có load > số row thực UI cần không?
       │
       ├── Có → projection/LIMIT/paging; đo lại.
       │
       └── Không
              ▼
          Query plan có scan/sort tạm không?
              │
              ├── Có → thử index theo filter+ORDER BY.
              │        Đo read/write/storage.
              │
              └── Không
                     ▼
               p95 SQL vẫn cao?
                     │
                     ├── Có → kiểm tra dữ liệu lớn,
                     │        cursor decode, concurrency, disk.
                     │
                     └── Không → đo repository/Flow/Compose,
                                images, layout, frame timing.
```

**Lưu ý:** mỗi nhánh là gợi ý **thử nghiệm**, không phải kết luận. Có khi query plan dùng index nhưng vẫn chậm do truy xuất hàng trăm nghìn rows; có khi scan nhỏ nhanh hơn seek. Một bài đo tốt giữ cả query plan và latency để tránh kết luận một chiều.

### 14.2. Khi nên từ chối thêm index

Không phải mọi ý tưởng index đều cần ship. Có thể **không thêm** nếu:

- Query chỉ chạy rất hiếm và latency đã dưới budget.
- Đọc nhanh thêm không đáng kể trên thiết bị mục tiêu, nhưng write p95 tăng cao.
- Index gần trùng với index hiện có và planner/benchmark không chứng minh lợi ích.
- Kích thước index quá lớn so với dữ liệu quan trọng/offline cache.
- Lần migrate cần quá nhiều disk trên thiết bị minSdk/thiết bị cấu hình thấp.
- Workload thay đổi (màn mới không còn query đó), index không còn owner rõ.

Nếu quyết định **bỏ** index đã phát hành, vẫn cần migration tạo/drop đúng schema version, test query khác và measure trên bản nâng cấp. Không xóa index khỏi annotation rồi hy vọng Room tự dọn file database đang dùng.

### 14.3. Khi phải ưu tiên correctness và quyền riêng tư

Trong mọi biến thể, các bất biến sau **không thể thương lượng để lấy tốc độ**:

- Row thuộc tài khoản A không hiển thị trong màn B.
- Row đã soft-delete không xuất hiện trong list active.
- Hai row có cùng timestamp có thứ tự tất định.
- Không mất note/outbox khi tạo index lỗi hoặc app update.
- Backend vẫn kiểm tra quyền truy cập, không dựa vào SQLite trên điện thoại.
- Không ghi nội dung ghi chú vào log benchmark/EXPLAIN/CI artifacts.

Nếu một thử nghiệm đạt p95 5 ms nhưng vi phạm một bất biến, **đánh FAIL** dù nhanh hơn 20 lần.

## 15. Bài thực hành: quyết định điều chỉnh query và index từ bảng đo

**Đề bài.** Bạn đang tối ưu màn danh sách ghi chú của ứng dụng Kotlin/Jetpack Compose dùng Room/Flow và WorkManager đồng bộ offline. Người dùng phản ánh: cuộn sâu chậm, mở màn danh sách sau sync bị giật. Team đã chuẩn bị một database **giả** và một bản đo **giả định dùng để luyện phân tích**, chưa phải dữ liệu benchmark thực tế.

### 15.1. Dữ kiện chung (giả định để giải bài)

| Dữ kiện | Giá trị |
| --- | --- |
| Room table | `notes(accountId,noteId,title,body,updatedAtMs,isDeleted,localRevision)` |
| Primary key | `(accountId,noteId)` |
| Account A | 50.000 notes, trong đó 500 đã xóa |
| Account B | 10.000 notes, trong đó 100 đã xóa |
| List active | Chỉ `isDeleted=0` của account đang xác thực |
| Page size | 30 |
| Thứ tự UX | `updatedAtMs DESC, noteId ASC` |
| Màn Editor | Cần đủ body cho đúng một note theo composite PK |
| Outbox | Thuộc account, WorkManager có thể update notes sau sync |
| Index ứng viên | `(accountId ASC,isDeleted ASC,updatedAtMs DESC,noteId ASC)` |
| Read budget p95 | Tối đa **35 ms** cho query list first page trong môi trường đo của đề |
| Write p95 regression budget | Tối đa **25%** so với V1 |
| DB-size budget | Tối đa **20%** tăng kích thước sau checkpoint cùng điều kiện |

Các biến thể dữ liệu ở bảng sau là **kết quả đo giả định**, không ghi là kết quả đã chạy trên thiết bị của người học:

| Biến thể | Câu SQL/Index | p50 read | p95 read |
| --- | --- | ---: | ---: |
| V0 | `SELECT *`, ORDER BY chỉ time, chưa có index ứng viên | 74 ms | 140 ms |
| V1 | SELECT 4 cột, ORDER BY time DESC/noteId ASC, chưa có index ứng viên | 35 ms | 70 ms |
| V2 | Như V1, có index ứng viên | 9 ms | 18 ms |

Kết quả **write/storage giả định** khi so V1 → V2:

| Metric | V1 | V2 |
| --- | ---: | ---: |
| Update note `updatedAtMs` p95 | 3,2 ms | 4,5 ms |
| Database sau checkpoint | 18 MB | 21 MB |

**Quy ước:** các ca A–H **độc lập**, bắt đầu lại fixture đã nêu cho mỗi ca, trừ khi dữ kiện của một ca nói rõ “lần lượt”. Đừng cộng dồn việc đã xóa/cập nhật/tạo index trong một ca vào ca sau. Mỗi câu hỏi phải trả lời riêng **correctness** và **performance**.

### 15.2. Ca A — Đọc bảng đo, tách lợi ích projection và index

Bạn có bảng V0/V1/V2 ở trên.

**Câu hỏi:**

1. p95 từ V0 → V1 giảm bao nhiêu ms, bao nhiêu phần trăm?
2. p95 từ V1 → V2 giảm bao nhiêu ms, bao nhiêu phần trăm?
3. Từ V0 → V2 p50 và p95 giảm bao nhiêu phần trăm?
4. Biến thể nào đạt read budget 35 ms của đề?
5. Có thể kết luận toàn bộ phần tăng tốc V0→V2 là nhờ index không?
6. Nếu các số chỉ là ví dụ giả định, phải làm gì để đưa V2 vào quyết định phát hành thật?

### 15.3. Ca B — Query nhanh hơn nhưng update write chậm

Độc lập với A: dữ kiện write/storage V1 và V2 như trên. Giả sử hiệu năng ghi là metric bắt buộc, không thể bỏ qua vì WorkManager thường xuyên cập nhật `updatedAtMs`.

**Câu hỏi:**

1. Update p95 tăng bao nhiêu ms và phần trăm từ 3,2 lên 4,5?
2. DB size tăng bao nhiêu MB và phần trăm từ 18 lên 21?
3. Với budget write regression tối đa 25%, V2 có đạt mọi điều kiện phê duyệt không?
4. Nếu không, có nên xóa luôn index mà không đo thêm? Nêu hai hướng thử tiếp hợp lý.
5. Vì sao `INDEX.updatedAtMs` ảnh hưởng update khi worker cập nhật timestamp?

### 15.4. Ca C — Phân trang có timestamp trùng

Độc lập với A/B, dùng **năm** row thuộc account A chưa xóa:

| updatedAtMs | noteId |
| ---: | --- |
| 300 | `note-b` |
| 300 | `note-c` |
| 300 | `note-d` |
| 200 | `note-a` |
| 100 | `note-z` |

Page size=2; trang đầu đã trả `note-b,note-c`.

**Câu hỏi:**

1. Cursor đúng lấy từ hàng nào, gồm những giá trị gì?
2. Viết điều kiện SQL cho trang kế tiếp với order `updatedAtMs DESC,noteId ASC`.
3. Trang hai và trang ba phải gồm những note nào?
4. Chuyện gì xảy ra nếu chỉ dùng `updatedAtMs < 300`?
5. Chuyện gì xảy ra nếu dùng `noteId >= 'note-c'` trong nhánh timestamp bằng?
6. Nếu note-d được cập nhật thành timestamp 400 giữa hai lần lấy trang, keyset còn bảo đảm snapshot không?

### 15.5. Ca D — Query nhanh nhưng không an toàn

Độc lập với A–C: một lập trình viên đề xuất bỏ `accountId=?` khỏi SQL và bỏ điều kiện `isDeleted=0` vì khi đó engine dễ duyệt index thời gian. Trong fixture có:

- `acct-B/note-x` có `updatedAtMs=9999`, chưa xóa.
- `acct-A/note-hidden` có `updatedAtMs=9998`, đã xóa.

Màn hiện tại đang mở bằng phiên **acct-A**.

**Câu hỏi:**

1. Hai note giả trên có thể xuất hiện sai ở list A như thế nào?
2. Vi phạm nào nghiêm trọng hơn giữa slow query và lộ note B?
3. Query tối ưu đúng phải giữ những điều kiện gì?
4. Nguồn accountId nên là deep link hay session đã xác thực?
5. Test correctness nào phải fail nếu query trả dữ liệu B dù p95 chỉ còn 5 ms?

### 15.6. Ca E — Index mới trên máy đã cài bản v1

Độc lập với A–D: ứng dụng đã có Room v1 và 60.000 notes. Team thêm `@Index(value=[...],orders=[...])` vào entity, nhưng **không tăng database version** và không viết migration.

**Câu hỏi:**

1. Khi user cũ mở database trên disk, có chắc index mới đã được tạo không?
2. Cần đổi `@Database(version=...)` thế nào trong ví dụ v1→v2?
3. Migration tối thiểu là câu SQL nào?
4. Vì sao cần giữ exported `1.json` và xuất `2.json` thật của Room?
5. Nếu migration tạo index thất bại do disk full, có nên dùng `fallbackToDestructiveMigration()` để app mở được không?
6. Viết tên ba nhóm assertion tối thiểu sau upgrade (schema/index, data correctness, runtime query).

### 15.7. Ca F — Kết luận khi chưa đo đủ

Độc lập với A–E: team chỉ có một ảnh chụp query plan cho thấy `USING INDEX index_notes_...`, một lần chạy 9 ms, không có p95, không có số liệu ghi/dung lượng, fixture thực tế chỉ có 30 notes.

**Câu hỏi:**

1. Có thể kết luận index đạt mục tiêu performance trên 50.000 notes không?
2. Có thể gọi nó là covering index chỉ vì thấy `USING INDEX` không?
3. Còn thiếu những thông số nào trước khi ship?
4. Vì sao phải đo một trang sâu riêng với trang đầu?
5. Kết luận phù hợp của vòng thử này là PASS, FAIL hay INCONCLUSIVE?

### 15.8. Ca G — WorkManager đang đồng bộ cùng lúc

Độc lập với A–F: khi không có worker, V2 cho p95 read=18 ms. Khi WorkManager upsert 200 ghi chú cùng account A, read p95 tăng lên 85 ms, màn Compose có jank, nhưng notes/outbox vẫn đúng. Dữ kiện 85 ms là **số giả định của ca**.

**Câu hỏi:**

1. Có được tuyên bố index “không có tác dụng” chỉ từ p95 khi worker đang ghi không?
2. Những nhóm nguyên nhân nào có thể gây p95 tăng trong tình huống này?
3. Cần tách ít nhất hai benchmark nào?
4. Có nên tắt Flow/WorkManager vĩnh viễn chỉ để UI trơn tru?
5. Kết quả nào chứng minh một tối ưu transaction/batch thực sự an toàn?

### 15.9. Ca H — Room nhanh nhưng Compose vẫn jank

Độc lập với A–G: SQL query đầu trang đạt p95 18 ms như V2, nhưng user thấy giật khi cuộn. Profiling cho thấy màn List đang đọc body và decode ảnh thumbnail lớn, dù phần tử visible chỉ cần title + ngày sửa.

**Câu hỏi:**

1. Có hợp lý khi tạo thêm index thứ năm vào notes mà chưa sửa đường decode không?
2. Nên thay DAO projection và xử lý ảnh thế nào?
3. Cần đo metric UI nào bên cạnh SQL p95?
4. Nếu LazyColumn chỉ hiển thị 30 rows nhưng ViewModel đã load 49.500 notes, vấn đề nằm ở đâu?
5. Vì sao chỉ dùng `SELECT *` để mở một note trong Editor lại có thể hợp lý?

### 15.10. Gợi ý tự đối chiếu

| Ca | Kết luận đúng |
| --- | --- |
| A — V0→V1 p95 | `140 − 70 = 70 ms`, giảm **50%**. |
| A — V1→V2 p95 | `70 − 18 = 52 ms`, giảm khoảng **74,3%**. |
| A — V0→V2 p50 | `(74 − 9)/74 ≈ 87,8%`. |
| A — V0→V2 p95 | `(140 − 18)/140 ≈ 87,1%`. |
| A — Budget | Chỉ V2 đạt giả định **p95 ≤ 35 ms**; chưa đủ điều kiện nếu write/storage không đạt. |
| A — Attribution | V0→V1 có projection/tie-breaker khác; V1→V2 cô lập index tốt hơn. |
| A — Phát hành | Chạy benchmark thật cùng build/device/fixture, kiểm tra p50/p95, correctness và trade-offs. |
| B — Write | `4,5 − 3,2 = 1,3 ms`, tăng khoảng **40,6%**, vượt budget 25%. |
| B — DB size | `21 − 18 = 3 MB`, tăng khoảng **16,7%**, trong budget 20%. |
| B — Quyết định | V2 **chưa đạt toàn bộ budget**; cần điều tra update frequency, transaction batching, index alternatives/UX rồi đo lại. |
| C — Cursor | Row cuối trang 1 là **(300,note-c)**. |
| C — WHERE | `updatedAtMs < 300 OR (updatedAtMs=300 AND noteId>'note-c')`. |
| C — Các trang | Trang 2: **note-d,note-a**; trang 3: **note-z**. |
| C — Lỗi dấu | Chỉ `<300` bỏ note-d; `>=note-c` có thể lặp note-c. |
| C — Data thay đổi | Keyset không đảm bảo snapshot nếu cập nhật time giữa các lần page; refresh/dedupe theo policy. |
| D — Account/soft-delete | Query phải có `accountId=:current AND isDeleted=0`; không trả note-x B hoặc note-hidden. |
| D — Bảo mật | Lộ note B là lỗi privacy/authorization nghiêm trọng; p95 thấp không cứu được. |
| E — Migration | Tăng Room v1→v2, thêm index đúng DDL trong `MIGRATION_1_2`, giữ/export JSON schemas. |
| E — Data | Test helper schema + row values/count + query qua DAO Room v2. |
| E — Disk full | Mở thất bại/rollback và bảo toàn dữ liệu; không destructive fallback. |
| F — Thiếu evidence | **INCONCLUSIVE**: một plan/một thời gian/30 rows không chứng minh p95 trên 50.000. |
| F — Covering | `USING INDEX` chưa chắc covering, đọc cột `title` ngoài index vẫn có thể fetch table row. |
| G — Concurrent load | Phải đo isolated và sync-contention riêng; xem WAL, batch writes, invalidations, scheduler, thermal. |
| G — Safety | Không tắt sync bắt buộc; giữ note/outbox/revision và kiểm tra cùng account. |
| H — Bottleneck | Tách SQL projection khỏi body/ảnh, chỉ tải thumbnail cần thiết, đo UI jank/frame timing. |
| H — SELECT * | Hợp lý hơn ở Editor lookup theo composite PK khi thật sự cần body của một row. |

### 15.11. Checklist áp dụng trong dự án Android thật

1. **Mô tả triệu chứng:** chậm mở list, cuộn sâu, refresh sau sync hay startup.
2. **Chọn query cụ thể** và bộ fixture đủ lớn, nhiều account/deleted/timestamp trùng.
3. **Đo baseline** với query + Cursor p50/p95, query plan, result count và UX.
4. **Không lấy ví dụ giả làm measurement:** mọi số thực phải có build/thiết bị/seed/run metadata.
5. **Đọc EXPLAIN**, hiểu scan/search/temp sort/covering; không xem plan là thời gian.
6. **Kiểm tra index hiện có** bằng Room schema và PRAGMA.
7. **Thiết kế composite index** phù hợp equality prefix và mixed sort directions.
8. **Projection ở SQL:** đừng tải body cho list khi chỉ cần title/metadata.
9. **Phân trang đúng:** ORDER BY có tie-breaker, cursor khớp DESC/ASC, reset khi đổi filter/account.
10. **Đo page sâu:** OFFSET và keyset bằng cùng fixture, kiểm tra no skip/no duplicate khi DB tĩnh.
11. **Giữ security:** WHERE accountId từ session đúng và soft-delete filter luôn có.
12. **Room migration:** bump version, export schema, add migration và readback fixture cũ.
13. **Kiểm tra chi phí:** p95 insert/update/delete, disk/WAL, thời gian tạo index lần đầu.
14. **Test WorkManager concurrent:** batch sync, invalidation Flow và idempotency outbox.
15. **Test Compose:** LazyColumn/Paging, UI frame timing, image decode, account switch và state.
16. **Test compatibility:** Android minSdk/phiên bản mới, SQLite version/index/migration trên device matrix.
17. **Phân biệt cold/warm:** cùng warm-up, không so số từ môi trường khác mà không ghi chú.
18. **Không thêm index vô hạn:** inventory các workload, bỏ index chỉ sau khi đo và migrate an toàn.
19. **Chọn budget trước:** latency read, write regression, DB growth, data correctness.
20. **PASS/FAIL/INCONCLUSIVE trung thực:** dữ liệu/query đúng là điều kiện bắt buộc, số liệu chưa đo không phải PASS.

### 15.12. Tài liệu kỹ thuật tham khảo khi triển khai

- [Android Developers — Room](https://developer.android.com/training/data-storage/room): entity, DAO, truy vấn, Flow và schema.
- [Android Developers — Migrate Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions): viết migration, exported schema và kiểm thử version cũ.
- [Android Developers — App performance](https://developer.android.com/topic/performance): profiler, benchmark và performance trên thiết bị.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo luồng UX, startup/frame timing trên Android.
- [SQLite — EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html): hiểu output tìm kiếm, scan, sort.
- [SQLite — Query optimizer overview](https://www.sqlite.org/optoverview.html): nguyên tắc optimizer, index, prefix, range và OR.
- [SQLite — Query planner](https://www.sqlite.org/queryplanner.html): B-tree index và sắp xếp.
- [SQLite — Indexing](https://www.sqlite.org/lang_createindex.html): tạo index, thứ tự cột, chiều sort.

**Kết luận:** **điều chỉnh truy vấn cùng index theo kết quả đo** không phải chỉ thêm `@Index` và nhìn thấy `USING INDEX`. Cần kiểm tra số rows thực, loại bỏ dữ liệu không cần cho màn list, giữ `accountId/isDeleted`, sắp xếp ổn định bằng `updatedAtMs DESC,noteId ASC`, thử index ghép phù hợp rồi **đo lại p50/p95 của query thật**. Khi dùng phân trang sâu, so sánh OFFSET và keyset với test dấu cursor/timestamp trùng. Khi thay schema, người dùng cũ phải nâng cấp Room **không mất một ghi chú nào**, còn WorkManager vẫn phải đồng bộ đúng account/revision. Cuối cùng, quyết định giữ index chỉ có giá trị khi nó **đạt budget read nhưng không tạo regression không chấp nhận được ở write, storage, startup, tính đúng hay quyền riêng tư**. Một tối ưu đủ tốt là tối ưu có thể đo, tái hiện và bác bỏ bằng bằng chứng — không phải một giả định về việc SQLite “chắc chắn nhanh hơn”.
