# Tạo index theo điều kiện lọc và thứ tự danh sách

Một ứng dụng sổ tay Android dùng **Room** để lưu các ghi chú trên thiết bị. Màn hình danh sách cho phép người dùng chọn tài khoản, lọc ghi chú chưa lưu trữ, ghim các ghi chú quan trọng và sắp xếp theo thời điểm sửa gần nhất. Khi chỉ có 20 ghi chú, một truy vấn SQLite có thể chạy rất nhanh ngay cả khi chưa được tối ưu. Nhưng khi có **hàng chục nghìn bản ghi**, mỗi lần mở màn hình hoặc thay bộ lọc có thể khiến ứng dụng phải đọc rất nhiều dòng rồi sắp xếp lại.

**Index (chỉ mục) giúp SQLite tìm các dòng phù hợp và, khi bố trí đúng thứ tự cột, có thể trả kết quả theo `ORDER BY` mà không cần tạo một lượt sắp xếp riêng.** Nhưng index không phải “thuốc tăng tốc mọi truy vấn”: nó chiếm dung lượng, làm thao tác ghi phải cập nhật thêm cấu trúc dữ liệu và đôi khi không được query planner lựa chọn.

Bài thuộc chương **Room** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức UI qua ViewModel/Flow, lưu bền vững bằng Room, hoạt động khi mất mạng và đồng bộ bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng trước khi phát hành qua Google Play. Ta sẽ thiết kế index từ **truy vấn danh sách thực tế** thay vì thêm index ngẫu nhiên vào mọi cột.

> **Phạm vi API:** Các ví dụ sử dụng `androidx.room.Entity`, `Index`, `Dao`, `Query` và `Flow` của Room theo cách dùng phổ biến ở Room 2.x. `Index.orders` và `Index.Order.ASC/DESC` được hỗ trợ từ Room **2.4.0**. Khi dự án dùng API Room mới hơn hoặc một SQLite driver khác, đối chiếu tài liệu phiên bản đang chọn trước khi áp dụng ví dụ migration/test liên quan `SupportSQLiteDatabase`. Không chạy Gradle trong bước biên soạn bài này.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích index của SQLite giúp truy vấn `WHERE` và `ORDER BY` như thế nào.
2. Xác định **truy vấn màn hình được dùng thường xuyên** trước khi tạo index.
3. Khai báo index một cột và **index tổng hợp** trong `@Entity(indices = [...])` của Room.
4. Áp dụng nguyên tắc **tiền tố trái (leftmost prefix)** khi lựa chọn thứ tự các cột trong composite index.
5. Sắp xếp các cột lọc bằng phép bằng (`=`) trước nhóm cột dùng cho thứ tự kết quả.
6. Sử dụng `Index.orders` để biểu diễn thứ tự `ASC` và `DESC`, nhất là khi sắp xếp nhiều cột theo hướng khác nhau.
7. Hiểu vì sao index có thể đáp ứng `ORDER BY updatedAtMillis DESC` bằng cách quét ngược và khi nào không thể tránh sắp xếp.
8. Kết hợp index với `LIMIT`, thứ tự ổn định và phân trang theo khóa (keyset pagination).
9. Đọc `EXPLAIN QUERY PLAN` để nhận diện `SEARCH`, `SCAN`, `USING INDEX` và `USE TEMP B-TREE FOR ORDER BY`.
10. Tạo migration khi bổ sung index cho database đang được người dùng sử dụng; không xóa dữ liệu bằng destructive migration để sửa schema.
11. Kiểm tra hành vi sắp xếp của DAO bằng test và đánh giá hiệu năng trên lượng dữ liệu thực tế.
12. Phân biệt chi phí đọc và chi phí ghi, những trường hợp không nên tạo index, cũng như giới hạn của `LIKE` và tìm kiếm toàn văn.
13. Đưa kết quả từ Room `Flow` tới ViewModel và Compose mà không tải/sắp xếp mọi thứ trên UI thread.
14. Cân nhắc trạng thái dữ liệu ngoại tuyến/đồng bộ mà không phá index hoặc ghi đè bản sửa cục bộ.

## 2. Bài toán sổ tay: lọc và sắp xếp ghi chú

Ta thiết kế bảng `notes`. Mỗi ghi chú có:

| Cột trong bảng | Kiểu lưu ở SQLite | Ý nghĩa |
| --- | --- | --- |
| `id` | TEXT, khóa chính | ID ổn định của ghi chú. |
| `ownerId` | TEXT | Tài khoản sở hữu ghi chú, ví dụ `user-a`. |
| `title` | TEXT | Tiêu đề. |
| `body` | TEXT | Nội dung. |
| `isArchived` | INTEGER (0/1) | Đã lưu trữ hay chưa. |
| `isPinned` | INTEGER (0/1) | Có ghim hay không. |
| `updatedAtMillis` | INTEGER | Thời điểm sửa dưới dạng epoch milliseconds. |
| `pendingSync` | INTEGER (0/1) | Đang có thay đổi cục bộ chờ đồng bộ. |

Dùng `Long` cho thời gian cập nhật giúp thứ tự số học rõ ràng. Đừng lưu chuỗi ngày đã định dạng như “Hôm qua, 14:30” làm khóa sắp xếp chính: chuỗi đó phụ thuộc locale, múi giờ và thời điểm hiển thị.

### 2.1. Những màn hình/truy vấn cần đáp ứng

Giả sử sản phẩm có bốn kiểu danh sách:

**A — Ghi chú chưa lưu trữ, mới sửa lên trước**

```sql
SELECT *
FROM notes
WHERE ownerId = :ownerId
  AND isArchived = 0
ORDER BY updatedAtMillis DESC, id DESC
LIMIT :limit;
```

**B — Ghi chú chưa lưu trữ, ghim lên trước rồi mới sửa lên trước**

```sql
SELECT *
FROM notes
WHERE ownerId = :ownerId
  AND isArchived = 0
ORDER BY isPinned DESC, updatedAtMillis DESC, id DESC
LIMIT :limit;
```

**C — Chỉ ghi chú được ghim, mới sửa lên trước**

```sql
SELECT *
FROM notes
WHERE ownerId = :ownerId
  AND isArchived = 0
  AND isPinned = 1
ORDER BY updatedAtMillis DESC, id DESC
LIMIT :limit;
```

**D — Kho lưu trữ, mới sửa lên trước**

```sql
SELECT *
FROM notes
WHERE ownerId = :ownerId
  AND isArchived = 1
ORDER BY updatedAtMillis DESC, id DESC
LIMIT :limit;
```

Bốn truy vấn này là **đầu vào để quyết định index**. Chúng có hai yếu tố lặp lại:

- Lọc theo `ownerId` và `isArchived` bằng phép **bằng**.
- Sắp xếp theo thời điểm và ID, đôi khi thêm `isPinned` ở trước.

**Không cần tạo một index cho mỗi màn hình**. Một index tổng hợp có thể phục vụ nhiều truy vấn nếu thứ tự cột phù hợp.

### 2.2. Dữ liệu thực hành để tự kiểm tra

| ID | Owner | Archived | Pinned | updatedAtMillis | Tiêu đề |
| --- | --- | --- | --- | --- | --- |
| `note-01` | `user-a` | 0 | 1 | 120 | Kế hoạch Compose |
| `note-02` | `user-a` | 0 | 0 | 170 | Họp nhóm |
| `note-03` | `user-a` | 0 | 1 | 150 | Quan trọng |
| `note-04` | `user-a` | 1 | 1 | 200 | Đã lưu trữ A |
| `note-05` | `user-b` | 0 | 1 | 210 | Tài khoản B |
| `note-06` | `user-a` | 0 | 0 | 170 | Ghi chú mới |
| `note-07` | `user-a` | 0 | 0 | 90 | Việc cũ |
| `note-08` | `user-a` | 1 | 0 | 100 | Đã lưu trữ B |

Đơn vị `updatedAtMillis` trong bảng là **giá trị số giả định để so sánh thứ tự**, không phải một timestamp thời gian thực. Khi code sản xuất, nó sẽ chứa epoch milliseconds thực.

Các kết quả chuẩn để tự đối chiếu:

- Truy vấn **A**, `user-a`: `note-06, note-02, note-03, note-01, note-07`.
- Truy vấn **B**, `user-a`: `note-03, note-01, note-06, note-02, note-07`.
- Truy vấn **C**, `user-a`: `note-03, note-01`.
- Truy vấn **D**, `user-a`: `note-04, note-08`.
- `note-05` thuộc `user-b` nên **không** xuất hiện trong những kết quả của `user-a`.

Lưu ý `note-02` và `note-06` có cùng thời điểm `170`. Cột `id DESC` tạo thứ tự phụ ổn định, nên `note-06` đứng trước `note-02`. Không để thứ tự các dòng trùng timestamp phụ thuộc tình cờ vào cách SQLite quét bảng.

## 3. Index là gì trong SQLite?

Một index thông thường của SQLite là cấu trúc tra cứu có sắp xếp, thường dựa trên **B-tree**, giúp tìm vị trí các dòng theo một hoặc nhiều cột.

Giả sử có một index trên `updatedAtMillis`:

```text
Index theo updatedAtMillis tăng dần
  90  → note-07
 100  → note-08
 120  → note-01
 150  → note-03
 170  → note-02
 170  → note-06
 200  → note-04
 210  → note-05
```

Khi cần `ORDER BY updatedAtMillis DESC`, SQLite **có thể quét index theo chiều ngược lại** thay vì lấy tất cả dòng rồi sort, tùy truy vấn và chi phí mà planner tính toán.

Nhưng index chỉ theo thời gian **không đủ** để tìm nhanh riêng các ghi chú của `user-a` chưa lưu trữ khi bảng có rất nhiều tài khoản và trạng thái. SQLite vẫn có thể phải duyệt nhiều entry không phù hợp.

### 3.1. Index hỗ trợ hai việc khác nhau

1. **Lọc (`WHERE`):** tìm phạm vi các dòng thoả điều kiện mà không phải quét toàn bộ bảng.
2. **Thứ tự (`ORDER BY`):** đọc các dòng theo trật tự có sẵn trong index, có thể tránh một lượt sort.

Điểm mạnh nhất trong bài là **kết hợp cả hai**: tìm nhanh nhóm `ownerId = 'user-a'` và `isArchived = 0`, rồi đi tiếp trong index theo thứ tự `updatedAtMillis DESC`.

### 3.2. Index không phải bản sao toàn bộ bảng

Index lưu các giá trị khóa được chỉ định cùng thông tin đủ để liên hệ tới dòng trong bảng. Nếu `SELECT *` yêu cầu `body` mà `body` không nằm trong index, SQLite thường cần đọc dòng thực ở bảng.

Khái niệm **covering index** là trường hợp index chứa đủ tất cả các cột cần cho truy vấn, cho phép lấy kết quả ngay từ index. Nhưng thêm cả `body` dài vào index để “cover” danh sách thường **không hợp lý** vì tăng dung lượng và chi phí ghi.

**Mục tiêu không phải mọi truy vấn đều phải là covering.** Hãy ưu tiên index giải quyết nhóm lọc/sắp xếp được gọi nhiều nhất.

### 3.3. Index có chi phí

Mỗi lần bạn:

- Thêm ghi chú.
- Xóa ghi chú.
- Đổi `isPinned` hoặc `isArchived`.
- Cập nhật `updatedAtMillis`.
- Chuyển dữ liệu giữa các tài khoản nếu ứng dụng cho phép.

SQLite cần duy trì các index liên quan. Nhiều index làm **ghi chậm hơn**, tăng file database, tăng chi phí migration và backup.

Một index đáng giữ khi **lợi ích đọc trong workload thực tế** lớn hơn chi phí cập nhật/lưu trữ, không chỉ vì “trông có vẻ hay”.

## 4. Tạo index trong Room bằng `@Entity(indices)`

Room cho phép khai báo index ngay trên Entity bằng annotation `@Index`.

### 4.1. Index một cột

Ví dụ tối thiểu:

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [
        Index(
            value = ["updatedAtMillis"],
            name = "idx_notes_updated_at"
        )
    ]
)
data class SimpleNoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val updatedAtMillis: Long
)
```

**Đây là ví dụ độc lập để hiểu cú pháp.** Nếu Entity tên `SimpleNoteEntity` có `tableName = "notes"`, không khai báo đồng thời nó và Entity chính phía dưới vào cùng một `@Database`, vì hai Entity cùng đại diện một bảng.

Room sẽ tạo cấu trúc index tương ứng khi tạo schema mới. Khai báo này có thể hỗ trợ truy vấn sắp xếp thời gian, nhưng nó chưa tận dụng được điều kiện owner/archived của bài toán.

### 4.2. `Index.value` và `Index.name`

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `value` | Danh sách tên cột theo đúng thứ tự index. | `["ownerId", "isArchived", "updatedAtMillis"]` |
| `orders` | Hướng `ASC`/`DESC` của từng cột. | `[ASC, ASC, DESC]` |
| `name` | Tên index trong schema SQLite. | `idx_notes_recent` |
| `unique` | Có cưỡng chế duy nhất trên tổ hợp khóa không. | `false` cho index sắp xếp của bài. |

**Không đặt `unique = true`** chỉ để mong tăng tốc `ORDER BY`. Unique index là một **ràng buộc dữ liệu**: nếu hai ghi chú cùng owner, archived, updated timestamp, Room sẽ có thể từ chối dữ liệu hợp lệ nếu index unique được định nghĩa sai.

### 4.3. Index theo nhiều cột (composite index)

```kotlin
Index(
    value = ["ownerId", "isArchived", "updatedAtMillis"],
    name = "idx_notes_filter_sort"
)
```

Thứ tự cột quan trọng:

```text
(ownerId, isArchived, updatedAtMillis)

ownerId = "user-a"
    ├── isArchived = 0
    │     ├── updatedAtMillis = 90
    │     ├── updatedAtMillis = 120
    │     └── ...
    └── isArchived = 1
          └── ...

ownerId = "user-b"
    └── ...
```

Index gom nhóm theo owner trước, rồi theo archived, rồi theo thời gian. Nhờ vậy, một truy vấn có hai điều kiện `=` bên trái có cơ hội đọc trực tiếp phạm vi phù hợp rồi trả kết quả theo thời gian.

## 5. Nguyên tắc tiền tố trái: thứ tự cột quyết định hiệu quả

Đối với index:

```sql
CREATE INDEX idx_demo
ON notes(ownerId, isArchived, updatedAtMillis);
```

Các cột bên trái tạo thứ tự phân nhóm cho các cột ở bên phải.

| Điều kiện truy vấn | Mức phù hợp thường thấy |
| --- | --- |
| `WHERE ownerId = ?` | Có thể tận dụng tiền tố trái `ownerId`. |
| `WHERE ownerId = ? AND isArchived = ?` | Có thể tận dụng cả hai cột đầu. |
| `WHERE ownerId = ? AND isArchived = ? ORDER BY updatedAtMillis` | Rất phù hợp với cả lọc và thứ tự. |
| `WHERE isArchived = ?` | Không có điều kiện trên cột đầu; index này không phải lựa chọn tối ưu mặc định. |
| `WHERE updatedAtMillis > ?` | Thiếu tiền tố trái; thường khó tận dụng index này để seek hiệu quả. |
| `WHERE ownerId = ? ORDER BY updatedAtMillis` | Các giá trị `isArchived` có thể xen giữa thứ tự thời gian; chưa chắc tránh sort toàn cục. |

**Chú ý:** Đây là nguyên tắc để thiết kế index, **không phải quy tắc tuyệt đối “SQLite không bao giờ dùng index nếu bỏ cột đầu”**. Các phiên bản SQLite có những tối ưu như skip-scan, full index scan và cost-based planning. Muốn biết trên dữ liệu thật phải dùng `EXPLAIN QUERY PLAN`.

### 5.1. Vì sao `ownerId` và `isArchived` đứng trước thời gian?

Truy vấn chủ lực có hai phép bằng:

```sql
WHERE ownerId = :ownerId
  AND isArchived = 0
ORDER BY updatedAtMillis DESC
```

Đặt hai điều kiện bằng ở đầu giúp chọn một vùng liên tục của index. `updatedAtMillis` đứng sau để sắp xếp các ghi chú trong vùng đó.

Nếu đặt thời gian đầu tiên:

```text
(updatedAtMillis, ownerId, isArchived)
```

SQLite sẽ có các dòng được sắp theo thời gian toàn bảng, nhưng việc lọc chính xác theo owner/archived có thể phải duyệt qua nhiều bản ghi không liên quan.

### 5.2. Có phải cứ cột có độ chọn lọc cao nhất đứng trước?

Không đơn giản như vậy. Với **nhiều điều kiện bằng** và yêu cầu `ORDER BY`, thứ tự index phải xét:

- Những prefix thường xuất hiện trong truy vấn khác.
- Cột nào luôn có điều kiện bằng.
- Sau các cột bằng, cột nào phục vụ thứ tự hoặc phép range.
- Dữ liệu phân bố thế nào giữa các tài khoản/trạng thái.
- Những index khác có thể thay thế.
- Kết quả query planner trên workload thật.

Vì thế không có một công thức “luôn đặt cột phân biệt nhiều giá trị nhất lên trước” áp dụng cho mọi cơ sở dữ liệu.

## 6. Kết hợp lọc và sắp xếp trong một index

Truy vấn A:

```sql
SELECT id, title, updatedAtMillis
FROM notes
WHERE ownerId = 'user-a'
  AND isArchived = 0
ORDER BY updatedAtMillis DESC, id DESC
LIMIT 20;
```

Ta tạo composite index theo thứ tự:

```text
ownerId ASC
isArchived ASC
updatedAtMillis DESC
id DESC
```

Vì `ownerId` và `isArchived` được cố định bởi `=`, phần còn lại của index có thứ tự giảm dần đúng theo yêu cầu của `ORDER BY`.

### 6.1. Vì sao thêm `id` sau timestamp?

Hai ghi chú có thể sửa cùng một mili giây (đặc biệt khi import, đồng bộ hoặc test). Nếu chỉ:

```sql
ORDER BY updatedAtMillis DESC
```

thứ tự giữa những bản ghi cùng timestamp **không được xác định**. Điều này có thể làm:

- Item đổi vị trí ngoài ý muốn sau refresh.
- Trang 1 và trang 2 trùng hoặc thiếu item khi dùng cursor không đầy đủ.
- UI test so sánh thứ tự không ổn định.

Bổ sung:

```sql
ORDER BY updatedAtMillis DESC, id DESC
```

với `id` duy nhất giúp tạo thứ tự tổng xác định cho cùng tập dữ liệu. Không cần ID “mới hơn” đứng trước về mặt nghiệp vụ; ở đây nó chỉ là **tie-breaker**.

### 6.2. ASC index có đọc DESC được không?

Có. SQLite có thể quét B-tree ngược chiều. Ví dụ index một cột `updatedAtMillis ASC` vẫn có thể hỗ trợ `ORDER BY updatedAtMillis DESC`.

Nhưng với **nhiều cột có hướng trộn**, không phải chỉ đảo toàn bộ index là đủ:

```sql
ORDER BY isPinned DESC,
         updatedAtMillis ASC
```

Cặp hướng `DESC, ASC` không tương đương `ASC, ASC` quét ngược (sẽ thành `DESC, DESC`). Khi dùng index nhiều cột, có thể chỉ định hướng theo từng cột với `Index.orders`.

### 6.3. Chọn hướng index theo truy vấn chủ lực

Đối với bài toán, chọn:

- `ownerId ASC`, `isArchived ASC`: các cột lọc bằng; hướng ít ý nghĩa trong phạm vi một giá trị.
- `updatedAtMillis DESC`, `id DESC`: đúng thứ tự danh sách mới sửa.
- `isPinned DESC`: ghim trước chưa ghim, khi xây index pinned-first.

Đừng chỉ tin rằng Room sẽ “đoán” hướng theo `ORDER BY`; hãy khai báo tường minh và kiểm tra schema được tạo.

## 7. Entity Room hoàn chỉnh với hai index chủ lực

Ta cần hỗ trợ cả danh sách **mới sửa trước** và **ghim trước**:

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [
        Index(
            value = [
                "ownerId",
                "isArchived",
                "updatedAtMillis",
                "id"
            ],
            orders = [
                Index.Order.ASC,
                Index.Order.ASC,
                Index.Order.DESC,
                Index.Order.DESC
            ],
            name = "idx_notes_recent"
        ),
        Index(
            value = [
                "ownerId",
                "isArchived",
                "isPinned",
                "updatedAtMillis",
                "id"
            ],
            orders = [
                Index.Order.ASC,
                Index.Order.ASC,
                Index.Order.DESC,
                Index.Order.DESC,
                Index.Order.DESC
            ],
            name = "idx_notes_pinned_first"
        )
    ]
)
data class NoteEntity(
    @PrimaryKey
    val id: String,
    val ownerId: String,
    val title: String,
    val body: String,
    val isArchived: Boolean,
    val isPinned: Boolean,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)
```

Cấu trúc này được thiết kế từ **truy vấn A, B, C, D** ở mục 2:

- `idx_notes_recent`: hỗ trợ lọc theo `ownerId`/`isArchived` và sắp thứ tự timestamp/id.
- `idx_notes_pinned_first`: hỗ trợ lọc theo owner/archived, nhóm ghim lên trước rồi sắp thời gian/id. Khi `isPinned = 1` cũng có thể hỗ trợ truy vấn chỉ lấy ghi chú ghim.
- Hai index **không phải** trường hợp một index là tiền tố nguyên vẹn của index kia: sau `ownerId, isArchived`, index thứ nhất có `updatedAtMillis` còn index thứ hai có `isPinned`.

### 7.1. Vì sao không tạo index trên mọi cột?

`title` và `body` đang được hiển thị, nhưng truy vấn A/B/C/D **không lọc hay sort theo chúng**. Không có lý do để ngay lập tức tạo index riêng cho `body`.

`pendingSync` có thể cần index ở một **truy vấn của worker** như “lấy thay đổi cần đồng bộ”, nhưng đó là workload khác. Hãy khảo sát tần suất/chi phí query thực tế trước khi thêm. Chỉ mục chuyên cho công việc đồng bộ nên được đánh giá riêng với màn hình danh sách.

### 7.2. Tên index ổn định giúp migration dễ kiểm tra

Room có thể tự tạo tên nếu không khai báo `name`. Nhưng dùng:

```text
idx_notes_recent
idx_notes_pinned_first
```

giúp dễ đọc log, `EXPLAIN QUERY PLAN`, `PRAGMA index_list` và script migration. Nếu schema đã phát hành có tên index cụ thể, thay tên index cũng là **thay đổi schema** cần migration thích hợp.

### 7.3. Thứ tự cột phải khớp cách khai báo

Số phần tử `orders` phải khớp số cột trong `value`. Mỗi phần tử `Index.Order` mô tả hướng của cột ở cùng vị trí. Nếu không truyền `orders`, mặc định các cột theo `ASC`.

Tài liệu chính thức:
- [Room `Index` API reference](https://developer.android.com/reference/kotlin/androidx/room/Index).
- [Room `Index.Order` API reference](https://developer.android.com/reference/kotlin/androidx/room/Index.Order).

## 8. DAO: biến điều kiện màn hình thành truy vấn có index hỗ trợ

Định nghĩa một `Dao`:

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {

    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND isArchived = 0
        ORDER BY updatedAtMillis DESC, id DESC
        LIMIT :limit
        """
    )
    fun observeRecentActive(
        ownerId: String,
        limit: Int
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND isArchived = 0
        ORDER BY isPinned DESC,
                 updatedAtMillis DESC,
                 id DESC
        LIMIT :limit
        """
    )
    fun observePinnedFirst(
        ownerId: String,
        limit: Int
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND isArchived = 0
          AND isPinned = 1
        ORDER BY updatedAtMillis DESC, id DESC
        LIMIT :limit
        """
    )
    fun observePinnedOnly(
        ownerId: String,
        limit: Int
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND isArchived = 1
        ORDER BY updatedAtMillis DESC, id DESC
        LIMIT :limit
        """
    )
    fun observeArchived(
        ownerId: String,
        limit: Int
    ): Flow<List<NoteEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertForDemo(note: NoteEntity)
}
```

`@Insert(onConflict = REPLACE)` chỉ là đường ghi mẫu phục vụ bài test nhỏ. Trong ứng dụng thật, cân nhắc `@Upsert`, chính sách merge, trigger/foreign key và tránh REPLACE nếu thao tác xóa-rồi-thêm của SQLite làm thay đổi semantics mong muốn. Để test đúng index, **không cần dùng REPLACE**.

### 8.1. Những điểm chính

- `@Query` chứa SQL tường minh; **Room không tự thêm điều kiện lọc hoặc ORDER BY** chỉ vì có index.
- `Flow<List<NoteEntity>>` phát giá trị khi các bảng liên quan bị invalidated; Room cập nhật danh sách cho ViewModel.
- `limit` là tham số để tránh vô tình tải toàn bộ bảng.
- `ORDER BY` quyết định đúng thứ tự người dùng thấy, ngay cả khi SQLite chọn query plan không dùng index.
- `ownerId` được truyền từ phạm vi user hiện tại. Việc lọc ở client **không thay thế** kiểm tra quyền truy cập từ server khi có đồng bộ/tài khoản.
- Bảng ghi chú trong Room là **source of truth cục bộ**; truy vấn không cần biết Retrofit hoặc WorkManager.

### 8.2. Query A và D có thể dùng cùng index

Truy vấn A có `isArchived = 0` và D có `isArchived = 1`. Vì cả hai là **điều kiện bằng** trên cột index thứ hai, `idx_notes_recent` phù hợp với cả hai. Không phải tạo thêm `idx_archived_recent` chỉ vì giá trị lọc đổi từ 0 thành 1.

### 8.3. Query C có thể dùng index pinned-first

Truy vấn C thêm `isPinned = 1`. Index:

```text
(ownerId, isArchived, isPinned, updatedAtMillis DESC, id DESC)
```

có tiền tố ba cột được cố định, và hai cột sau phục vụ sắp xếp. Đây là ví dụ một index phục vụ **hai kiểu lọc/sắp xếp**.

## 9. Kiểm tra kết quả SQL trên dữ liệu ví dụ

Với bảng dữ liệu tám ghi chú ở mục 2, các query có thứ tự:

**Danh sách A (mới sửa trước):**

```text
note-06 (170, unpinned)
note-02 (170, unpinned)
note-03 (150, pinned)
note-01 (120, pinned)
note-07 ( 90, unpinned)
```

**Danh sách B (ghim trước):**

```text
note-03 (pinned, 150)
note-01 (pinned, 120)
note-06 (unpinned, 170)
note-02 (unpinned, 170)
note-07 (unpinned,  90)
```

**Danh sách C (chỉ ghim):**

```text
note-03 (150)
note-01 (120)
```

**Danh sách D (đã lưu trữ):**

```text
note-04 (200)
note-08 (100)
```

Điểm thú vị: ở danh sách **B**, một ghi chú ghim có timestamp `120` đứng trước một ghi chú không ghim có timestamp `170`. Đây không phải lỗi index; đó là chính sách `ORDER BY isPinned DESC, updatedAtMillis DESC` được yêu cầu.

### 9.1. Index tối ưu tốc độ, không đổi ý nghĩa SQL

Nếu bỏ hết index, SQL với `WHERE` và `ORDER BY` vẫn phải trả **cùng các dòng và đúng thứ tự**. Khác biệt là SQLite có thể phải quét/sort nhiều hơn.

Không dùng index như một cơ chế để “sửa” thứ tự khi truy vấn thiếu `ORDER BY`. **Không có `ORDER BY` thì thứ tự dòng không được bảo đảm**, kể cả hôm nay query plan tình cờ trả đúng như mong muốn.

## 10. Index và `ORDER BY`: các trường hợp dễ nhầm

### 10.1. Trùng cột nhưng khác thứ tự chưa chắc dùng tốt

Index:

```sql
CREATE INDEX idx_wrong_for_recent
ON notes(updatedAtMillis, ownerId, isArchived);
```

chứa các cột đúng tên, nhưng thứ tự **khác** nhu cầu:

```sql
WHERE ownerId = ?
  AND isArchived = 0
ORDER BY updatedAtMillis DESC
```

SQLite có thể quét index theo thời gian rồi loại bỏ những owner không phù hợp. Với nhiều user, cách này thường kém hơn việc đưa owner/archived ra đầu index.

### 10.2. Điều kiện `WHERE` dùng range

Ví dụ:

```sql
SELECT *
FROM notes
WHERE ownerId = 'user-a'
  AND isArchived = 0
  AND updatedAtMillis >= 100
ORDER BY updatedAtMillis DESC, id DESC;
```

Sau hai cột bằng, `updatedAtMillis` vừa là điều kiện range vừa là cột sắp xếp. Index `idx_notes_recent` vẫn có thể giúp xác định vùng thời gian và duyệt theo thứ tự. Nhưng khi thêm nhiều cột range, `OR` hoặc phép tính trên cột, hành vi query planner phức tạp hơn; kiểm tra bằng `EXPLAIN QUERY PLAN`.

### 10.3. Điều kiện `OR` tùy chọn

Một truy vấn viết “tiện”:

```sql
SELECT *
FROM notes
WHERE ownerId = :ownerId
  AND (:archivedFilter IS NULL
       OR isArchived = :archivedFilter)
ORDER BY updatedAtMillis DESC;
```

Có thể khiến SQLite khó dùng đồng thời tiền tố index và thứ tự vì điều kiện thứ hai là `OR` với tham số runtime. Trong một số trường hợp, planner vẫn có tối ưu, nhưng **không mặc định** được lợi như truy vấn có `isArchived = 0` cố định.

Nếu ứng dụng chỉ có hai tab rõ ràng **Đang hoạt động / Đã lưu trữ**, các DAO method riêng hoặc query variant có SQL rõ thường dễ đo và tối ưu hơn.

### 10.4. Sắp xếp có hàm/biểu thức

```sql
ORDER BY LOWER(title) ASC
```

Một index thường trên `title` **không mặc định** đồng nghĩa có thể đáp ứng thứ tự của biểu thức `LOWER(title)`. Với SQLite, để tối ưu expression/collation phải có index khớp kiểu so sánh và biểu thức, hoặc cột khóa sắp xếp được lưu sẵn.

Tương tự `DATE(updatedAtMillis)` hoặc biểu thức chuyển timestamp ngay trong `ORDER BY` có thể làm index theo số nguyên timestamp kém hữu ích.

### 10.5. Sắp xếp thời gian ổn định

`ORDER BY updatedAtMillis DESC` thường có tính ứng dụng cao. Nhưng nếu dữ liệu được import từ nhiều nguồn có timestamp bằng nhau, phải thêm tie-breaker:

```sql
ORDER BY updatedAtMillis DESC, id DESC
```

Cả `@Query` lẫn index nên phản ánh tiêu chí này khi màn hình có phân trang.

## 11. Chỉ mục đơn và composite: có cần giữ cả hai?

Giả sử bạn đã tạo:

```sql
CREATE INDEX idx_owner
ON notes(ownerId);

CREATE INDEX idx_owner_archived
ON notes(ownerId, isArchived);
```

Trong nhiều tình huống SQLite có thể dùng index thứ hai cho truy vấn chỉ lọc `ownerId` vì nó chứa prefix `ownerId`. Index `idx_owner` có thể dư thừa.

Tài liệu SQLite nêu quy tắc kinh nghiệm: **tránh hai index mà một index là tiền tố của index còn lại**, nếu không có nhu cầu đặc biệt đã được đo. Tuy nhiên, quyết định cuối phụ thuộc kích thước, loại truy vấn, chi phí index lớn hơn và query planner. Đừng xóa index cũ của sản phẩm chỉ dựa vào một khẩu quyết khi chưa đo.

### 11.1. Vì sao hai index của bài không trùng vai trò?

```text
idx_notes_recent:
    ownerId → isArchived → updatedAtMillis → id

idx_notes_pinned_first:
    ownerId → isArchived → isPinned → updatedAtMillis → id
```

Index `pinned_first` không thể bảo đảm thứ tự thời gian toàn bộ các ghi chú active vì trước timestamp còn có `isPinned` chia dữ liệu thành hai nhóm. Do đó nó không mặc định thay thế `idx_notes_recent` cho Query A.

Ngược lại `idx_notes_recent` không có `isPinned` ở trước timestamp nên không phục vụ tốt thứ tự pinned-first khi số lượng lớn.

### 11.2. Có bao nhiêu index là đủ?

Không có con số chung. Bắt đầu từ **một hoặc hai truy vấn đọc quan trọng nhất**, sau đó:

- Đo query plan trên DB gần với thực tế.
- Đo thời gian truy vấn và dung lượng.
- Kiểm tra số lượng ghi/cập nhật của worker đồng bộ.
- Chỉ thêm index khác khi có bằng chứng workload cần.

Với ghi chú cá nhân vài chục bản ghi, index ngoài khóa chính có thể **không tạo khác biệt đáng kể**. Với hàng trăm nghìn ghi chú chia theo nhiều tài khoản, index thích hợp có thể rất hữu ích.

## 12. `EXPLAIN QUERY PLAN`: không đoán, hãy xem SQLite làm gì

SQLite có lệnh:

```sql
EXPLAIN QUERY PLAN
SELECT id, title, updatedAtMillis
FROM notes
WHERE ownerId = 'user-a'
  AND isArchived = 0
ORDER BY updatedAtMillis DESC, id DESC
LIMIT 20;
```

Bạn có thể chạy qua công cụ **Database Inspector** trong Android Studio hoặc trong bài test/instrumentation phù hợp. Kết quả chứa nhiều cột, trong đó trường `detail` mô tả cách planner dự định thực hiện.

### 12.1. Các dấu hiệu thường gặp

| Dòng trong plan | Cách đọc |
| --- | --- |
| `SEARCH notes USING INDEX idx_notes_recent (...)` | Planner tìm phạm vi trong index có tên tương ứng. |
| `SEARCH notes USING COVERING INDEX ...` | Index có thể cung cấp đủ cột của truy vấn. |
| `SCAN notes` | Quét bảng; không nhất thiết là lỗi khi bảng rất nhỏ hoặc truy vấn rộng. |
| `SCAN notes USING INDEX ...` | Quét index; có thể hữu ích cho thứ tự dù không seek lọc chặt. |
| `USE TEMP B-TREE FOR ORDER BY` | Có bước sort tạm cho ORDER BY hoặc phần ORDER BY. |
| `USE TEMP B-TREE FOR GROUP BY` | Có bước xử lý nhóm tạm, không phải ORDER BY. |

Ví dụ **minh họa**, không phải kết quả đo thật của một thiết bị cụ thể:

```text
SEARCH notes USING INDEX idx_notes_recent
(ownerId=? AND isArchived=?)
```

Kết quả thuận lợi thường là tìm bằng index phù hợp và **không cần `USE TEMP B-TREE FOR ORDER BY`**. Nhưng planner chọn cách nào còn phụ thuộc dữ liệu, thống kê, phiên bản SQLite, lựa chọn projection/limit và index cạnh tranh.

### 12.2. Khi thấy TEMP B-TREE

Nếu plan có:

```text
USE TEMP B-TREE FOR ORDER BY
```

hãy lần lượt xem:

1. Có điều kiện bằng trên các cột tiền tố index không?
2. `ORDER BY` có khớp thứ tự/chiều của các cột còn lại không?
3. Có một cột trung gian (`isPinned`) chưa được cố định làm cản thứ tự không?
4. Có `COLLATE NOCASE`/`LOWER(title)` khác index không?
5. Có `OR` hoặc biểu thức tính toán ảnh hưởng khả năng dùng index không?
6. `ORDER BY` có tie-breaker không?
7. Có phải SQLite đang chọn một index khác để lọc hiệu quả hơn dù phải sort không?

Không phải mọi dòng TEMP B-TREE đều đòi bạn lập tức thêm một index mới. Query planner có thể chấp nhận sort vì tổng chi phí ước tính thấp hơn cách khác.

### 12.3. Kiểm tra index tồn tại và hướng cột

Trong công cụ truy vấn SQLite:

```sql
PRAGMA index_list('notes');

PRAGMA index_xinfo('idx_notes_recent');

PRAGMA index_xinfo('idx_notes_pinned_first');
```

- `index_list` hiển thị danh sách index của bảng.
- `index_xinfo` cho biết các cột trong index, vị trí và metadata như hướng sort; chi tiết kết quả phụ thuộc phiên bản SQLite.
- Không nhầm tên index do Room tạo với tên bạn dự định; phải kiểm tra schema thực tế.

### 12.4. Không dùng `EXPLAIN` để kết luận chính xác thời gian

`EXPLAIN QUERY PLAN` giải thích **kế hoạch**, không trực tiếp đo latency. Muốn so sánh hiệu năng cần:

- Tạo dữ liệu đủ lớn và phân bố gần workload thật.
- Chạy nhiều lần, tách warm/cold cache nếu cần.
- Đo ở thiết bị có điều kiện nhất quán.
- Theo dõi cả ghi, storage và chi phí migration.
- Tránh microbenchmark chỉ trên 8 dòng rồi khẳng định index nhanh gấp 100 lần.

Tài liệu: [SQLite Query Planner](https://www.sqlite.org/queryplanner.html) và [EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html).

## 13. Một ví dụ thử kế hoạch truy vấn trong instrumented test

Để kiểm tra planner sử dụng index nào, có thể dùng Room với Android SQLite backend hỗ trợ `SupportSQLiteDatabase`:

```kotlin
import androidx.sqlite.db.SimpleSQLiteQuery

fun explainRecentQuery(
    database: NotesDatabase,
    ownerId: String
): List<String> {
    val sql = """
        EXPLAIN QUERY PLAN
        SELECT id, title, updatedAtMillis
        FROM notes
        WHERE ownerId = ?
          AND isArchived = 0
        ORDER BY updatedAtMillis DESC, id DESC
        LIMIT 20
    """.trimIndent()

    return database.openHelper
        .readableDatabase
        .query(SimpleSQLiteQuery(sql, arrayOf(ownerId)))
        .use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    // Cột detail thường ở vị trí 3.
                    add(cursor.getString(3))
                }
            }
        }
}
```

**Điều kiện áp dụng:** Đây là mẫu cho Room 2.x dùng `SupportSQLiteOpenHelper`. Với Room/SQLiteDriver mới, API truy cập connection có thể khác; tra tài liệu của backend bạn chọn. Hàm trên là truy vấn đồng bộ, nên dùng trong **test/background context**, không gọi trên UI thread.

### 13.1. Vì sao không assert cứng chuỗi plan?

Test kiểu:

```kotlin
assertEquals(
    "SEARCH notes USING INDEX idx_notes_recent (ownerId=?)",
    detail
)
```

rất dễ vỡ vì SQLite có thể:

- Chọn kế hoạch khác khi số bản ghi ít.
- Dùng covering index hoặc bỏ index khi hiệu quả tương đương.
- Thay đổi cách in chuỗi giữa các phiên bản.
- Thay đổi thống kê dẫn tới lựa chọn khác.

**Cách kiểm thử hợp lý:**

- Kiểm tra **kết quả SQL và thứ tự** là bài test chức năng.
- Kiểm tra index đã tồn tại và migration đúng schema là bài test cấu trúc.
- Dùng `EXPLAIN QUERY PLAN` để **chẩn đoán/đánh giá có mục tiêu**, không phụ thuộc chi tiết format khi không cần.
- Với benchmark riêng, dùng cùng dataset và đo thời gian thực tế.

### 13.2. Plan trên dữ liệu nhỏ có thể là SCAN

SQLite có cost-based planner. Với bảng 8 dòng, quét trực tiếp và sắp xếp đôi khi rẻ hơn đi qua index rồi lookup bảng. **SCAN không chứng minh bạn viết index sai**. Hãy thử trên dữ liệu lớn hơn và xem toàn bộ truy vấn/thiết bị trước khi kết luận.

## 14. `LIMIT` và phân trang: index làm việc nhiều hơn “sắp xếp”

Màn hình Compose hiển thị các ghi chú trong `LazyColumn`. Dù `LazyColumn` chỉ **vẽ** những item đang thấy, nếu DAO chạy `SELECT *` không có `LIMIT` và trả 100.000 dòng, app vẫn có thể phải đọc, map và giữ một danh sách rất lớn.

### 14.1. `LIMIT` cho danh sách đầu

```sql
SELECT id, title, isPinned, updatedAtMillis
FROM notes
WHERE ownerId = :ownerId
  AND isArchived = 0
ORDER BY updatedAtMillis DESC, id DESC
LIMIT 30;
```

Với index đúng, SQLite có thể đọc vùng dữ liệu theo thứ tự và dừng sau đủ dòng cần thiết. Vì thế **index + LIMIT** thường hiệu quả hơn chỉ thêm index mà vẫn yêu cầu tất cả dòng.

`LazyColumn` giải quyết phần dựng giao diện, không thay thế giới hạn dữ liệu ở DAO.

### 14.2. Hạn chế của `OFFSET`

Một cách phân trang cơ bản:

```sql
SELECT *
FROM notes
WHERE ownerId = :ownerId
  AND isArchived = 0
ORDER BY updatedAtMillis DESC, id DESC
LIMIT 30 OFFSET 30000;
```

SQLite thường vẫn phải đi qua nhiều entry trước vị trí `OFFSET 30000`. Càng đến trang sâu, chi phí có thể tăng.

`OFFSET` hữu ích cho phân trang đơn giản và tập dữ liệu nhỏ; với danh sách lớn hoặc thời gian cập nhật liên tục, cân nhắc **keyset pagination** hoặc Paging 3 tùy kiến trúc.

### 14.3. Keyset pagination với timestamp và ID

Sau khi tải trang đầu có phần tử cuối:

```text
updatedAtMillis = 150
id = "note-03"
```

trang sau của truy vấn thời gian giảm dần dùng điều kiện:

```sql
SELECT *
FROM notes
WHERE ownerId = :ownerId
  AND isArchived = 0
  AND (
        updatedAtMillis < :lastTime
        OR (
            updatedAtMillis = :lastTime
            AND id < :lastId
        )
      )
ORDER BY updatedAtMillis DESC, id DESC
LIMIT :pageSize;
```

Điều kiện nói rằng các dòng của trang sau phải **đứng sau khóa cuối cùng** theo thứ tự `(updatedAtMillis DESC, id DESC)`.

Giới hạn:

- Cursor phải chứa **cả timestamp và id**.
- `OR` có thể khiến planner chọn phương án khác tùy SQLite/index; phải đo.
- Nếu bản ghi bị sửa thời gian/ghim giữa các lần tải, có thể dịch chuyển qua các trang. Cần snapshot/versioning hoặc chiến lược refresh của Paging phù hợp khi sản phẩm yêu cầu nhất quán mạnh.
- Với pinned-first, cursor phải bổ sung `isPinned` theo đầy đủ thứ tự sort; không dùng cursor chỉ có timestamp.

### 14.4. Paging 3 và Room

Room hỗ trợ DAO trả `PagingSource` khi có dependency Paging/Room tương thích. Ví dụ hướng tích hợp:

```kotlin
@Query(
    """
    SELECT * FROM notes
    WHERE ownerId = :ownerId AND isArchived = 0
    ORDER BY updatedAtMillis DESC, id DESC
    """
)
fun pageRecentActive(
    ownerId: String
): PagingSource<Int, NoteEntity>
```

Cần import `androidx.paging.PagingSource` và dependency Room/Paging cho phiên bản dự án. PagingSource cho phép tầng UI chỉ tải các trang cần thiết; index vẫn quan trọng để SQLite tìm và sắp xếp dữ liệu nhanh.

Bài không triển khai đầy đủ `Pager`, `PagingData` và Compose `LazyPagingItems`, nhưng với danh sách lớn nên cân nhắc chúng thay vì tạo một `Flow<List<NoteEntity>>` không giới hạn.

## 15. Room Database và vị trí khai báo Entity

Một database dùng Entity và DAO:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

Đây là **schema phiên bản 1 mới tạo từ đầu** với các index ở mục 7. Nếu database của ứng dụng đã phát hành trước đó ở phiên bản 1 **chưa có index**, hãy dùng phiên bản schema mới (ví dụ 2) và migration ở mục 16 — **không chỉ chỉnh Entity rồi giữ nguyên version 1**.

### 15.1. Khởi tạo Room một lần ở tầng hạ tầng

```kotlin
val database = Room.databaseBuilder(
    applicationContext,
    NotesDatabase::class.java,
    "notes.db"
).build()
```

Cấu hình này thuộc application-level container/DI, không đặt trong `@Composable` hoặc mỗi lần mở màn hình.

Room DAO trả `Flow` có thể được thu thập trong ViewModel và chuyển thành UI state. Nếu dùng Android Room 2.x với KSP, dự án cần cấu hình compiler cùng xuất schema JSON theo hướng dẫn Room, để migration được kiểm chứng và review khi phát hành.

### 15.2. Index không giải quyết mọi vấn đề data layer

Ngay cả với index đúng, ứng dụng cần:

- Migrations bảo toàn dữ liệu.
- Transaction cho thao tác phức tạp.
- Ranh giới giữa Room Entity và domain model nếu cần.
- Đồng bộ offline và xử lý xung đột.
- Kiểm soát thread/coroutine phù hợp.
- Không truy xuất dữ liệu khác tài khoản chỉ dựa vào client query thiếu quyền server.

Index là một **phần của schema và hiệu năng truy vấn**, không phải thay thế cho kiến trúc lưu trữ.

## 16. Thêm index vào ứng dụng đã phát hành: migration bắt buộc

Đây là điểm thường bị bỏ sót.

Giả sử phiên bản ứng dụng cũ có **Room database version 1**, bảng `notes` đã tồn tại nhưng chưa có hai index mới. Khi thêm `@Entity(indices = [...])`, cấu trúc schema thay đổi. Bạn phải:

1. Tăng version database từ `1` lên `2`.
2. Tạo migration `1 → 2` để tạo hai index đúng tên, đúng cột và đúng hướng.
3. Đăng ký migration vào `Room.databaseBuilder`.
4. Kiểm tra mở DB cũ vẫn giữ nguyên ghi chú và query hoạt động.
5. Xuất/review schema để Room kiểm tra tính nhất quán.

### 16.1. Khai báo Database version mới

```kotlin
@Database(
    entities = [NoteEntity::class],
    version = 2,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

**Chỉ áp dụng version 2 khi bạn thật sự đang nâng schema 1 → 2** như tình huống. Trong project đã ở version 5, bạn phải tạo migration từ version hiện tại sang version kế tiếp, không tự đặt lại version về 2.

### 16.2. Migration tạo hai index

Ví dụ theo API Room 2.x với `SupportSQLiteDatabase`:

```kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(
        db: SupportSQLiteDatabase
    ) {
        db.execSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_notes_recent
            ON notes(
                ownerId ASC,
                isArchived ASC,
                updatedAtMillis DESC,
                id DESC
            )
            """.trimIndent()
        )

        db.execSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_notes_pinned_first
            ON notes(
                ownerId ASC,
                isArchived ASC,
                isPinned DESC,
                updatedAtMillis DESC,
                id DESC
            )
            """.trimIndent()
        )
    }
}
```

Mỗi `CREATE INDEX` phải **khớp schema mà Room kỳ vọng** từ `@Entity(indices)`: tên index, danh sách cột và hướng sort. `IF NOT EXISTS` không phải cơ chế tự sửa một index có **cùng tên nhưng sai định nghĩa**; phải kiểm tra schema đúng và migration test.

Khi Room dùng driver/API migration mới hơn, chữ ký `Migration.migrate` có thể thay đổi; kiểm tra phiên bản đang dùng trước khi copy.

### 16.3. Đăng ký migration

```kotlin
val database = Room.databaseBuilder(
    applicationContext,
    NotesDatabase::class.java,
    "notes.db"
)
    .addMigrations(MIGRATION_1_2)
    .build()
```

Chỉ thay annotation Entity nhưng quên `addMigrations` có thể làm app không mở được database cũ vì Room phát hiện thiếu đường migration.

### 16.4. Không sử dụng destructive fallback để “chạy được”

`fallbackToDestructiveMigration` có thể khiến Room xóa và tạo lại bảng khi không có migration phù hợp trong một số cấu hình, dẫn đến **mất ghi chú cục bộ chưa đồng bộ**.

Với sổ tay offline-first, đây là rủi ro nghiêm trọng. Migration tạo index thường có thể thực hiện mà **không phải xóa bảng**. Hãy kiểm thử thay vì xóa dữ liệu người dùng chỉ để schema mới vượt qua validation.

### 16.5. Chi phí tạo index khi nâng cấp

Trên database lớn, `CREATE INDEX` cần quét dữ liệu hiện có, xây index và ghi thêm dung lượng. Lần mở ứng dụng đầu sau cập nhật có thể chậm hơn. Vì thế trước bản phát hành:

- Đo migration trên DB có kích thước thực tế.
- Kiểm tra thiết bị dung lượng gần đầy.
- Bảo đảm schema export và migration path đầy đủ.
- Duy trì nội dung không mất sau migration.
- Tránh tạo index không có lợi nhưng làm bản cập nhật tốn nhiều thời gian.

**Việc migration thành công về mặt cú pháp chưa chứng minh hiệu năng cải thiện.** Cần đo query plan và latency sau nâng cấp.

## 17. Kiểm thử kết quả truy vấn với Room in-memory

Mục tiêu đầu tiên là **đúng lọc và đúng thứ tự**, không phải chứng minh index luôn được dùng.

Ví dụ test Android instrumented dùng Room:

```kotlin
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import android.content.Context
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesDaoOrderTest {

    private lateinit var db: NotesDatabase
    private lateinit var dao: NotesDao

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()

        dao = db.notesDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun recentActiveOrderIsStable() = runTest {
        val rows = listOf(
            row("note-01", "user-a", false, true, 120L),
            row("note-02", "user-a", false, false, 170L),
            row("note-03", "user-a", false, true, 150L),
            row("note-04", "user-a", true, true, 200L),
            row("note-05", "user-b", false, true, 210L),
            row("note-06", "user-a", false, false, 170L),
            row("note-07", "user-a", false, false, 90L),
            row("note-08", "user-a", true, false, 100L)
        )

        rows.forEach { dao.upsertForDemo(it) }

        val result = dao.observeRecentActive(
            ownerId = "user-a",
            limit = 20
        ).first()

        assertEquals(
            listOf(
                "note-06",
                "note-02",
                "note-03",
                "note-01",
                "note-07"
            ),
            result.map { it.id }
        )
    }

    private fun row(
        id: String,
        owner: String,
        archived: Boolean,
        pinned: Boolean,
        updatedAt: Long
    ) = NoteEntity(
        id = id,
        ownerId = owner,
        title = id,
        body = "Dữ liệu test",
        isArchived = archived,
        isPinned = pinned,
        updatedAtMillis = updatedAt,
        pendingSync = false
    )
}
```

Phần test cần các dependency phù hợp: Room runtime/compiler, `androidx.test`, JUnit, `kotlinx-coroutines-test` và Android test runner. Nó chỉ xác nhận Query A của bài. Hãy mở rộng bằng các test B, C, D và ca dữ liệu trùng timestamp.

**Lưu ý quan trọng về Room version:** Ví dụ test gọi `Room.inMemoryDatabaseBuilder` theo Room 2.x thông dụng; test một migration trên dữ liệu cũ phải sử dụng file database/schema fixture phù hợp thay vì chỉ tạo database mới trong bộ nhớ.

### 17.1. Kiểm thử pinned-first

Sau khi seed bộ dữ liệu giống test trên, chạy:

```kotlin
val pinnedFirst = dao.observePinnedFirst(
    ownerId = "user-a",
    limit = 20
).first()

assertEquals(
    listOf(
        "note-03",
        "note-01",
        "note-06",
        "note-02",
        "note-07"
    ),
    pinnedFirst.map { it.id }
)
```

Đoạn này chạy trong `runTest` hoặc một coroutine thích hợp; biến `dao` đã được tạo như test ở mục 17. Nếu đặt trong một test độc lập, phải **seed lại dữ liệu** vì các ca test không chia sẻ trạng thái ngầm.

### 17.2. Kiểm thử chỉ ghim và archived

```kotlin
val pinnedOnly = dao.observePinnedOnly(
    ownerId = "user-a",
    limit = 20
).first()

val archived = dao.observeArchived(
    ownerId = "user-a",
    limit = 20
).first()

assertEquals(
    listOf("note-03", "note-01"),
    pinnedOnly.map { it.id }
)
assertEquals(
    listOf("note-04", "note-08"),
    archived.map { it.id }
)
```

Không chỉ so sánh `result.size`: hai danh sách cùng độ dài nhưng **sai thứ tự** sẽ làm UI hiển thị sai chính sách.

## 18. Migration test: bảo toàn dữ liệu và chỉ mục

Với DB đã phát hành, nên dùng `MigrationTestHelper` hoặc giải pháp kiểm tra migration tương thích với phiên bản Room hiện tại.

Một kế hoạch test:

1. Tạo cơ sở dữ liệu **version 1** từ schema đã export của bản phát hành trước.
2. Chèn dữ liệu mẫu gồm ghi chú active, archived, pinned, pending sync.
3. Đóng DB version 1.
4. Mở lại qua version 2, đăng ký `MIGRATION_1_2`.
5. Xác nhận **tất cả dòng cũ vẫn còn**.
6. Kiểm tra hai index mới bằng `PRAGMA index_list('notes')`.
7. Kiểm tra sort direction bằng `PRAGMA index_xinfo(...)` hoặc schema SQL.
8. Chạy các DAO query A–D, so sánh kết quả chuẩn.
9. Kiểm tra `pendingSync` và nội dung bản nháp chưa đồng bộ không thay đổi.

### 18.1. Vì sao test “DB mới version 2” chưa đủ?

Database tạo mới từ Entity version 2 có index được Room tự tạo. Nhưng người dùng thật đang có DB version 1; nếu migration viết sai tên cột hoặc quên index, ứng dụng có thể chỉ lỗi khi mở DB sau nâng cấp.

**Test tạo mới kiểm tra schema mới; test migration kiểm tra đường chuyển từ schema cũ sang mới.** Hai thứ cần kiểm chứng riêng.

### 18.2. Giữ schema JSON của Room

Với `exportSchema = true`, bạn nên cấu hình nơi xuất schema theo hướng dẫn Room/KSP, version-control schema tương ứng và cho migration test đọc được schema cũ.

Không sửa migration của một phiên bản đã phát hành chỉ vì thay đổi entity trong bản hiện tại. Thay schema tiếp theo phải có migration mới từ version trước; kế hoạch upgrade cần xét người dùng bỏ qua nhiều phiên bản ứng dụng.

### 18.3. Thêm index không đổi dữ liệu nghiệp vụ

Trong tình huống bài, các cột và bản ghi giữ nguyên, migration chỉ tạo cấu trúc index. Sau khi upgrade:

- `id` và `ownerId` không đổi.
- Ghi chú archived/pinned không đổi.
- `pendingSync` không đổi.
- Dữ liệu body còn nguyên.
- Chỉ thay đổi cách SQLite **tìm và sắp xếp** hiệu quả hơn.

Vì vậy, nếu người dùng mất ghi chú sau migration thêm index, phải xem lại thao tác destructive migration, schema mismatch hoặc logic import/merge khác; **index không có ý nghĩa xóa dữ liệu**.

## 19. Sắp xếp theo tiêu đề và quy tắc ngôn ngữ

Ứng dụng có thể có tùy chọn “Tiêu đề A → Z”:

```sql
SELECT *
FROM notes
WHERE ownerId = :ownerId
  AND isArchived = 0
ORDER BY title ASC, id ASC;
```

Để hỗ trợ truy vấn này, một index có thể bắt đầu bằng:

```kotlin
Index(
    value = ["ownerId", "isArchived", "title", "id"],
    name = "idx_notes_title"
)
```

Nhưng điều đó chỉ nói tới thứ tự so sánh SQLite **mặc định** theo cột/collation, không phải bảo đảm sắp xếp tiếng Việt theo quy tắc ngôn ngữ mà người dùng kỳ vọng.

### 19.1. `BINARY` và `NOCASE` không tương đương so sánh theo locale

SQLite có các collations như `BINARY` và `NOCASE`. `NOCASE` mặc định chủ yếu hỗ trợ so sánh không phân biệt hoa/thường cho ASCII, không phải bộ so sánh đầy đủ cho mọi chữ tiếng Việt.

Ví dụ: tên ghi chú chứa `Á`, `Â`, `Đ`, `Ê` hoặc tổ hợp dấu Unicode có thể không có thứ tự phù hợp tiếng Việt nếu chỉ dùng `ORDER BY title COLLATE NOCASE`.

Nếu sản phẩm đòi thứ tự theo locale:

- Định nghĩa rõ quy tắc sắp xếp.
- Cân nhắc cột `titleSortKey` được chuẩn hóa/tính trước theo chiến lược phù hợp và lưu trong bảng.
- Lập index theo key được lưu.
- Khi app/locale thay đổi quy tắc, cần chính sách tái tính sort key và migration phù hợp.
- Kiểm thử nhiều chuỗi tiếng Việt, chữ hoa/thường, dấu và ký tự Unicode kết hợp.

### 19.2. Không mặc định index trên `title` hỗ trợ `LOWER(title)`

```sql
ORDER BY LOWER(title)
```

là một biểu thức. Index thường trên `title` không mặc định có cùng ngữ nghĩa sắp xếp. SQLite có khả năng expression index nhưng Room `@Index` là cách khai báo theo **tên cột**; nếu cần expression/collation index đặc biệt, phải thiết kế schema/migration phù hợp và kiểm tra Room schema validation cho phiên bản tương ứng.

**Không gắn thêm index bằng SQL thủ công rồi nghĩ Room tự hiểu đó là một `@Index` tương ứng.** Cần xem giới hạn hỗ trợ của Room và quản lý đúng schema qua migration.

## 20. Khi lọc từ khóa: index thông thường khác FTS

Một ô tìm kiếm ghi chú thường cho phép người dùng gõ một từ khóa trong tiêu đề hoặc nội dung:

```sql
SELECT *
FROM notes
WHERE title LIKE '%' || :query || '%'
   OR body LIKE '%' || :query || '%';
```

Dù có index trên `title`, truy vấn chứa mẫu `'%từ_khóa%'` (wildcard ở đầu) thường **không thể tận dụng B-tree index thường để tìm prefix trực tiếp**. Tìm trong body dài cũng không được giải quyết hiệu quả chỉ bằng việc thêm index thường vào `body`.

### 20.1. Tìm prefix khác tìm substring

- Prefix search: `title LIKE 'Compose%'` có thể tối ưu hơn trong điều kiện collation và thiết lập SQLite phù hợp.
- Substring search: `title LIKE '%Compose%'` thường đòi quét nhiều dòng.
- Full-text search: cần giải pháp **FTS** hoặc cấu trúc tìm kiếm phù hợp.

SQLite hỗ trợ FTS, và Room có hỗ trợ Entity FTS theo các phiên bản tương ứng. Đây là **chủ đề khác với index B-tree cho danh sách lọc/sắp xếp**.

### 20.2. Kết hợp tìm kiếm với sắp xếp

Nếu kết quả tìm kiếm cần hiển thị theo thời gian:

```sql
... WHERE <điều kiện tìm kiếm>
ORDER BY updatedAtMillis DESC, id DESC
```

SQLite có thể phải cân bằng chi phí tìm kiếm và sắp xếp. Không giả định index thời gian và index title sẽ luôn được kết hợp tự động để giải quyết mọi điều kiện. Khi dùng FTS, có thể cần query/join chuyên biệt và xem query plan thực tế.

### 20.3. Debounce ở UI không thay thế index

Trong Compose, ViewModel có thể dùng `debounce` và `distinctUntilChanged` cho ô tìm kiếm để tránh chạy query trên mỗi ký tự. Điều đó giảm **số lần gọi**, nhưng mỗi truy vấn vẫn cần chiến lược index/FTS thích hợp khi bảng lớn.

Ngược lại, index tốt cũng không sửa được vấn đề UI phát yêu cầu vô hạn do vòng lặp state/callback.

## 21. Data layer, ViewModel và Compose nhận danh sách theo Flow

Sau khi tối ưu DAO, tầng trên không cần biết index nào đã được SQLite chọn. Repository có thể expose domain model:

```kotlin
data class NoteListItem(
    val id: String,
    val title: String,
    val isPinned: Boolean,
    val updatedAtMillis: Long
)

interface NotesListRepository {
    fun observeRecent(
        ownerId: String,
        limit: Int
    ): Flow<List<NoteListItem>>
}
```

Đây là hợp đồng domain/data boundary; cần import `kotlinx.coroutines.flow.Flow`. Implementation đọc DAO và map Entity thành model hiển thị.

### 21.1. Repository sử dụng DAO

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class RoomNotesListRepository(
    private val dao: NotesDao
) : NotesListRepository {
    override fun observeRecent(
        ownerId: String,
        limit: Int
    ): Flow<List<NoteListItem>> {
        return dao.observeRecentActive(ownerId, limit)
            .map { rows ->
                rows.map { row ->
                    NoteListItem(
                        id = row.id,
                        title = row.title,
                        isPinned = row.isPinned,
                        updatedAtMillis = row.updatedAtMillis
                    )
                }
            }
    }
}
```

Repository không cần lấy mọi ghi chú rồi `sortedByDescending` trong Kotlin, bởi SQL đã định nghĩa `ORDER BY` và database có index để tối ưu.

### 21.2. ViewModel đổi nguồn Flow khi bộ lọc thay đổi

Ví dụ rút gọn:

```kotlin
data class NotesFilter(
    val ownerId: String,
    val sortMode: SortMode
)

enum class SortMode {
    RECENT,
    PINNED_FIRST
}
```

Khi người dùng chuyển `RECENT` sang `PINNED_FIRST`, ViewModel chọn đúng repository/DAO query. Với nhiều filter thay đổi theo thời gian, `flatMapLatest` có thể giúp dừng collector của truy vấn cũ và quan sát kết quả của lựa chọn mới.

**Không** thực hiện logic lọc toàn bộ `100.000` ghi chú bằng `notes.filter { ... }.sortedBy { ... }` trong composable; hãy đẩy điều kiện xuống SQL khi có thể.

### 21.3. Compose chỉ vẽ dữ liệu đã được query sắp xếp

```kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NotesListContent(
    notes: List<NoteListItem>
) {
    LazyColumn {
        items(
            items = notes,
            key = { it.id }
        ) { note ->
            Text(note.title)
        }
    }
}
```

`key = { it.id }` giữ identity của item ổn định khi danh sách đổi thứ tự, rất hữu ích nếu người dùng ghim/bỏ ghim ghi chú. Nhưng **stable Compose key không thay thế `ORDER BY`/index SQL**; chúng giải quyết hai vấn đề ở hai tầng khác nhau.

### 21.4. Thời điểm cập nhật và đồng bộ nền

Khi người dùng sửa một ghi chú:

1. ViewModel/Use case cập nhật Room.
2. `updatedAtMillis` có thể thay đổi theo chính sách nghiệp vụ.
3. SQLite cập nhật index tương ứng khi transaction commit.
4. DAO `Flow` phát danh sách theo thứ tự mới.
5. Compose có thể di chuyển item theo kết quả đã sắp xếp.

Nếu WorkManager đồng bộ với server sau đó, cần tránh sửa `updatedAtMillis` liên tục chỉ vì worker retry mà không có thay đổi nội dung thực sự; điều đó làm item nhảy vị trí và gây ghi/index churn không cần thiết.

## 22. Index và dữ liệu offline-first

Ứng dụng sổ tay có thể có hai thời điểm:

- `updatedAtMillis`: thời điểm ghi chú được sửa (theo chính sách thời gian).
- `lastSyncedAtMillis`: thời điểm đồng bộ được server xác nhận.

Không nhầm chúng. Truy vấn “Mới sửa gần đây” thường theo `updatedAtMillis`, không phải theo thời điểm worker chạy lại.

### 22.1. Những cột cập nhật nhiều ảnh hưởng index nhiều

Cột `isPinned` thường thay đổi ít. `isArchived` cũng thay đổi theo thao tác. Nhưng `updatedAtMillis` có thể đổi thường xuyên khi auto-save bản nháp.

Nếu mỗi phím bấm đều ghi Room và thay timestamp:

- Index gần đây bị cập nhật liên tục.
- Flow phát danh sách liên tục.
- Item có thể thay đổi vị trí nhiều lần.
- Database bị tăng I/O và năng lượng tiêu thụ.

Cân nhắc chính sách lưu bản nháp, debounce, transaction hoặc thời điểm chỉ cập nhật “last edited” khi thích hợp. **Index đúng không giải quyết được tần suất ghi quá cao**.

### 22.2. Có cần index `pendingSync`?

Một worker có thể chạy:

```sql
SELECT *
FROM notes
WHERE pendingSync = 1
ORDER BY updatedAtMillis ASC
LIMIT 50;
```

Đây là truy vấn **khác** với màn hình danh sách. Nếu bảng lớn và worker chạy thường xuyên, một index như `(pendingSync, updatedAtMillis)` có thể hữu ích, nhưng phải đo:

- Số ghi chú pending so với tổng.
- Số lần sync/ghi.
- Phân bố pending giữa các tài khoản.
- Có cần `ownerId` ở đầu index không.

Đừng thêm nó vào Entity của ví dụ chỉ vì tồn tại WorkManager trong ứng dụng. **Thiết kế index theo truy vấn thực tế, không theo tên công nghệ**.

### 22.3. Không ghi đè bản sửa chưa đồng bộ

Một response mạng đến muộn có thể chứa trạng thái ghi chú cũ. Repository phải có chính sách merge/revision, không đơn giản upsert remote đè một bản ghi `pendingSync = true`. Điều này là trách nhiệm **đồng bộ dữ liệu**, không do index giải quyết.

## 23. Đo hiệu năng: dữ liệu, thiết bị và cách so sánh

Đừng lấy độ trễ trên 8 bản ghi để quyết định triển khai production. Lập kế hoạch đo trên:

- 1.000 ghi chú.
- 10.000 ghi chú.
- 100.000 ghi chú (nếu phù hợp với sản phẩm).
- Nhiều tài khoản, nhiều trạng thái pinned/archived.
- Những ghi chú có `body` dài và có cập nhật `updatedAtMillis` thường xuyên.

Các con số này là **quy mô test đề xuất**, không phải kết quả benchmark đã đo.

### 23.1. Bài đo cần so sánh gì?

| Nhóm | Không có index thích hợp | Có index phù hợp |
| --- | --- | --- |
| Truy vấn `WHERE ownerId... ORDER BY updatedAt` | Đo plan và latency. | Đo cùng query/data, so sánh. |
| Truy vấn pinned-first | Đo sort và latency. | Đo cùng thứ tự pinned. |
| Thời gian insert/upsert | Baseline write. | Đánh giá overhead bảo trì index. |
| Thời gian đổi isPinned | Baseline update. | Đánh giá overhead index liên quan. |
| Kích thước database | Baseline storage. | Đo mức tăng do index. |
| Migration dữ liệu cũ | Chưa có thao tác. | Đo chi phí xây index lần đầu. |
| Frame khi mở danh sách | Quan sát tốc độ hiển thị. | Phối hợp DB time và Compose frame time. |

### 23.2. Quy trình so sánh công bằng

1. Chuẩn bị **cùng một bộ dữ liệu** và phân bố cho cả hai phương án.
2. So sánh SQL giống nhau, chỉ thay index.
3. Không thực hiện đo trên main thread của bản phát hành.
4. Đo nhiều lần, tránh bị ảnh hưởng bởi lần mở đầu và cache.
5. Ghi phiên bản SQLite/Room, thiết bị, Android version và dung lượng dữ liệu.
6. Quan sát `EXPLAIN QUERY PLAN` ở cả hai phương án.
7. Đo cả ghi và dung lượng, không chỉ thời gian đọc.
8. Tránh tuyên bố con số “nhanh gấp X lần” nếu chưa thực sự đo.

Với Android Studio, có thể dùng Database Inspector để nhìn schema/query và profiler/benchmark tùy nhu cầu. Với bài đánh giá chuyên sâu, tạo benchmark reproducible trên thiết bị mục tiêu.

### 23.3. Đừng tối ưu nhầm tầng

Nếu query SQLite trả 30 dòng trong thời gian rất nhỏ nhưng UI vẫn giật, nguyên nhân có thể nằm ở:

- Image decoding trên main thread.
- Compose layout/render quá phức tạp.
- ViewModel mapping nặng.
- Truy vấn chạy nhiều lần do collector/refresh sai.
- Ghi dữ liệu liên tục khiến Flow phát quá nhiều.

Index chỉ là một thành phần. Cần đo đúng nơi nghẽn.

## 24. Lỗi phổ biến và hướng sửa

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Query có index nhưng vẫn `SCAN notes`. | Bảng nhỏ; planner thấy scan rẻ hơn; query không khớp prefix. | Kiểm tra `EXPLAIN`, dataset và WHERE/ORDER BY. |
| Có `USE TEMP B-TREE FOR ORDER BY`. | Index không khớp hướng/thứ tự, thiếu điều kiện tiền tố hoặc query có biểu thức. | Sắp lại index theo query chủ lực, rồi đo lại. |
| `WHERE isArchived = 0` không tận dụng index bắt đầu bằng ownerId. | Thiếu điều kiện cột trái. | Xem truy vấn toàn tài khoản; cân nhắc index khác nếu cần. |
| Ghim trước nhưng note không ghim lên đầu. | SQL ORDER BY chỉ theo thời gian. | Thêm `isPinned DESC` trước timestamp. |
| Mới sửa trước nhưng note có timestamp bằng nhau đảo vị trí. | Thiếu tie-breaker. | Thêm `id DESC` vào ORDER BY và index. |
| Có index trên `title` nhưng tìm `'%abc%'` vẫn chậm. | Wildcard đầu và substring search. | Xem FTS; index B-tree không giải quyết mọi tìm kiếm. |
| Tiêu đề tiếng Việt được sắp thứ tự kỳ lạ. | SQLite collation không theo locale mong muốn. | Thiết kế sort key/collation và kiểm thử Unicode. |
| Quá nhiều index khiến ghi chậm. | Mọi upsert phải cập nhật nhiều B-tree. | Loại index dư, đo read/write trade-off. |
| Index trên `body` chiếm nhiều dung lượng. | Index text lớn ít phục vụ query chủ lực. | Chỉ index cột cần thiết; cân nhắc FTS nếu tìm nội dung. |
| `limit` âm hoặc bằng 0 tạo kết quả không mong muốn. | Caller chưa ràng buộc giá trị. | Validate page size ở repository/use case. |
| Query dùng `OR` tùy chọn khiến index không hiệu quả. | Query shape động khó dùng prefix. | Tách các query variant quan trọng, đo kế hoạch. |
| Thêm `@Index` nhưng người dùng cũ không mở được app. | Quên tăng version/migration. | Tạo và đăng ký migration, kiểm thử DB cũ. |
| Database trống sau khi cập nhật app. | Dùng destructive migration hoặc logic thay schema xóa bảng. | Không destructive với dữ liệu ghi chú; test migration bảo toàn. |
| Migration báo index/schema mismatch. | Tên/cột/thứ tự/hướng index không khớp Entity schema. | So sánh schema export và SQL tạo index. |
| Test `EXPLAIN` thay đổi kết quả giữa thiết bị. | Cost-based planner/SQLite version/statistics khác nhau. | Không assert format plan cứng; đo trên môi trường mục tiêu. |
| RecyclerView/LazyColumn bị lag dù có index. | Đang trả `SELECT *` quá nhiều dòng hoặc xử lý UI nặng. | `LIMIT`/Paging, projection và profiling. |
| Trang phân trang bị lặp note. | Chỉ dùng timestamp làm cursor, thiếu id tie-breaker. | Dùng thứ tự tổng ổn định và cursor đầy đủ. |
| Ghi chú từ user-b hiện trong user-a. | Query thiếu owner filter hoặc trộn state tài khoản. | Lọc đúng owner, reset state khi đổi tài khoản, kiểm tra quyền backend. |
| Worker làm item nhảy liên tục. | Mỗi retry sync đổi timestamp “edited”. | Phân biệt thời gian chỉnh sửa và thời gian sync. |
| Một bản sửa offline bị ghi đè từ server. | Không có merge/conflict policy. | Bảo vệ pendingSync; quản lý revision/transaction. |

### 24.1. Các câu hỏi gỡ lỗi cần đặt đúng thứ tự

Khi một danh sách Room chậm hoặc hiển thị sai thứ tự, hãy hỏi:

1. SQL thực sự của DAO có `WHERE` và `ORDER BY` đúng chưa?
2. Có lọc đúng `ownerId` và `isArchived` không?
3. Thứ tự cần ghim trước hay thời gian trước?
4. Có thêm tie-breaker khi timestamp trùng không?
5. `@Index.value` và `orders` có khớp query không?
6. Cột bên trái của index có được dùng bằng điều kiện `=` không?
7. `EXPLAIN QUERY PLAN` có báo sử dụng index và sort tạm không?
8. Query có `LOWER`/`COLLATE`/`OR`/`LIKE '%...'` không?
9. Có đang trả quá nhiều dòng cho `LazyColumn` không?
10. Index có tồn tại trên database sau migration hay chỉ có trong code Entity mới?
11. Database có bao nhiêu dòng, nhiều user và tỷ lệ archived/pinned thế nào?
12. Thời gian nghẽn nằm ở SQLite, mapper, Flow emission hay UI?
13. Thêm index có làm write/migration/size tăng vượt lợi ích không?

## 25. Bài thực hành: thiết kế index cho sổ tay lọc và sắp xếp

**Bối cảnh:** Ứng dụng Kotlin/Compose có Room chứa nhiều ghi chú của các tài khoản khác nhau. Màn hình danh sách cần ba chế độ: Mới sửa trước, Ghim trước và Chỉ ghim. Ngoài ra có tab Đã lưu trữ. Khi dữ liệu tăng, nhóm muốn tối ưu bằng index đúng cách **mà không mất dữ liệu người dùng đã có**.

### 25.1. Đầu vào

Dùng các trường:

```text
id             TEXT (primary key)
ownerId        TEXT
title          TEXT
body           TEXT
isArchived     INTEGER (Boolean)
isPinned       INTEGER (Boolean)
updatedAtMillis INTEGER (Long)
pendingSync    INTEGER (Boolean)
```

Dùng 8 bản ghi của mục 2 làm **bộ dữ liệu chức năng**. Các giá trị `updatedAtMillis` là số thử nghiệm, không cần tự quy đổi thành ngày giờ thực.

Yêu cầu query:

- **A:** `ownerId = user-a, isArchived = 0`; sắp `updatedAtMillis DESC, id DESC`.
- **B:** `ownerId = user-a, isArchived = 0`; sắp `isPinned DESC, updatedAtMillis DESC, id DESC`.
- **C:** thêm `isPinned = 1` vào A.
- **D:** `ownerId = user-a, isArchived = 1`; sắp theo thời gian giảm dần.
- Giới hạn `LIMIT = 20` cho bộ dữ liệu nhỏ.

### 25.2. Yêu cầu triển khai

1. Tạo `NoteEntity` với các cột và kiểu dữ liệu đã cho.
2. Thêm index `idx_notes_recent` theo `ownerId, isArchived, updatedAtMillis, id` với hướng phù hợp.
3. Thêm index `idx_notes_pinned_first` có thêm `isPinned` ở trước timestamp.
4. Viết bốn phương thức DAO nhận ownerId và limit, trả `Flow<List<NoteEntity>>`.
5. Seed 8 bản ghi độc lập và so sánh kết quả A–D.
6. Giải thích vì sao `idx_notes_pinned_first` không hoàn toàn thay thế `idx_notes_recent`.
7. Chạy `EXPLAIN QUERY PLAN` trên A và B; ghi nhận plan thực tế.
8. Dùng `PRAGMA index_list` và `index_xinfo` kiểm tra index đã được tạo.
9. Thêm các ghi chú có timestamp trùng, kiểm tra `id DESC`.
10. Thử query chỉ có `WHERE isArchived = 0` và nêu lý do index owner-first có thể không phù hợp.
11. Thử `ORDER BY LOWER(title)` và giải thích giới hạn của index thường.
12. Nếu đã có schema version 1, viết migration lên version tiếp theo tạo index, kiểm tra dữ liệu vẫn còn.
13. Đo thời gian/chi phí trước–sau trên dataset lớn hơn; không rút kết luận tốc độ từ 8 dòng.
14. Nêu cách chuyển từ danh sách có `LIMIT` sang Paging 3 nếu sản phẩm có nhiều trang.
15. Nêu tác động của cập nhật `isPinned`/`updatedAtMillis` tới index và `Flow` trong ứng dụng offline-first.

### 25.3. Ma trận ghi nhận

| Mã | Kiểm tra | Kỳ vọng | Quan sát | PASS/FAIL |
| --- | --- | --- | --- | --- |
| I01 | Query A: active recent | `06, 02, 03, 01, 07`. | [Điền] | [Điền] |
| I02 | Query B: pinned first | `03, 01, 06, 02, 07`. | [Điền] | [Điền] |
| I03 | Query C: only pinned | `03, 01`. | [Điền] | [Điền] |
| I04 | Query D: archived | `04, 08`. | [Điền] | [Điền] |
| I05 | Ghi chú `user-b` | Không hiện trong danh sách `user-a`. | [Điền] | [Điền] |
| I06 | Hai note có timestamp 170 | `note-06` trước `note-02` ở query A. | [Điền] | [Điền] |
| I07 | PRAGMA index_list | Có index recent và pinned-first. | [Điền] | [Điền] |
| I08 | PRAGMA index_xinfo | Hướng các cột khớp Entity. | [Điền] | [Điền] |
| I09 | EXPLAIN query A | Ghi plan thực, đánh giá sort tạm. | [Điền] | [Điền] |
| I10 | EXPLAIN query B | Ghi plan thực, đánh giá sort tạm. | [Điền] | [Điền] |
| I11 | Upgrade DB cũ | Không mất bản ghi/pendingSync. | [Điền] | [Điền] |
| I12 | Upsert/đổi isPinned | Flow phát danh sách mới đúng thứ tự. | [Điền] | [Điền] |
| I13 | SELECT * không LIMIT với dữ liệu lớn | Nhận biết chi phí, thêm LIMIT/Paging. | [Điền] | [Điền] |
| I14 | Đo write trước/sau index | Có số đo overhead, không chỉ cảm giác. | [Điền] | [Điền] |
| I15 | App offline, worker sync | Sắp theo editedAt, không theo retry time. | [Điền] | [Điền] |

Các ca là các thử nghiệm độc lập; khi thay đổi index hoặc schema để đo, hãy giữ dữ liệu test giống nhau và ghi rõ biến nào thay đổi. Nếu chạy các query liên tiếp trên cùng một DB mà không sửa dữ liệu, kết quả A–D phải khớp bảng.

### 25.4. Đầu ra cần nộp

Một báo cáo ngắn kèm:

- Entity có hai index được khai báo rõ.
- DAO có bốn query đúng thứ tự.
- Test kết quả với 8 bản ghi.
- Ít nhất hai output `EXPLAIN QUERY PLAN` thực tế và giải thích.
- Bảng PRAGMA cho biết index đã tồn tại.
- Migration test nếu giả định cơ sở dữ liệu cũ đã phát hành.
- Một bảng so sánh đọc/ghi hoặc nêu rõ **chưa đo** nếu chưa chạy benchmark.

**Không giả định trong bài rằng mọi máy sẽ chọn index giống nhau.** Nộp kế hoạch thực tế thu được thay vì chế tạo số liệu.

### 25.5. Tiêu chí hoàn thành

- Có index tổng hợp bắt đầu bằng cột lọc bắt buộc, theo sau là cột sort.
- Có index riêng phù hợp pinned-first, không nhầm với recent-first.
- `WHERE`/`ORDER BY` tường minh trong DAO.
- Kết quả chức năng A–D chính xác, kể cả tie-breaker timestamp.
- Đọc được plan và phân biệt `SEARCH`/`SCAN`/`TEMP B-TREE`.
- Thêm index cho DB đã phát hành có migration, không destructive.
- Nhận biết trade-off đọc/ghi/dung lượng; không thêm index mọi cột.
- Dữ liệu người dùng và trạng thái pendingSync được giữ qua nâng cấp.
- UI/ViewModel không tự sắp toàn bộ dữ liệu đã có SQL tối ưu.
- Có cách mở rộng sang paging khi danh sách lớn.

## 26. Câu hỏi tự kiểm tra

1. Index trong SQLite chủ yếu giúp hai loại thao tác nào?
2. Vì sao muốn tối ưu danh sách phải bắt đầu từ `WHERE` và `ORDER BY` thay vì đặt index trên mọi cột?
3. Với `(ownerId, isArchived, updatedAtMillis)`, query chỉ lọc `isArchived` có luôn được seek hiệu quả không?
4. `Index.value` và `Index.orders` khác nhau như thế nào?
5. Vì sao nên đưa hai phép bằng `ownerId = ?` và `isArchived = ?` trước timestamp trong index?
6. Nếu index `updatedAtMillis ASC`, SQLite có thể hỗ trợ `ORDER BY updatedAtMillis DESC` không?
7. Tại sao index `(isPinned ASC, updatedAtMillis ASC)` quét ngược không đáp ứng `isPinned DESC, updatedAtMillis ASC` một cách đơn giản?
8. Vì sao query A và B có thể cần hai index khác nhau?
9. Tại sao `ORDER BY updatedAtMillis DESC, id DESC` tốt hơn chỉ dùng timestamp?
10. `CREATE UNIQUE INDEX` có phải chỉ là index nhanh hơn không?
11. `SCAN notes` luôn là dấu hiệu lỗi không?
12. `USE TEMP B-TREE FOR ORDER BY` chỉ ra điều gì?
13. `EXPLAIN QUERY PLAN` có trực tiếp đo số mili giây query không?
14. Tại sao index rất hiệu quả trên 100.000 dòng có thể không được chọn trên 8 dòng?
15. Vì sao `LIMIT` và Paging vẫn hữu ích dù đã tạo index?
16. Tại sao `OFFSET 30000` có thể tốn hơn phân trang theo khóa?
17. Vì sao cần cột id trong cursor khi nhiều ghi chú trùng timestamp?
18. `LIKE '%Compose%'` có được tăng tốc chắc chắn bởi B-tree index trên title không?
19. `COLLATE NOCASE` của SQLite có chắc sắp đúng ngôn ngữ tiếng Việt không?
20. Vì sao thay đổi `@Entity(indices)` cần migration khi database đã phát hành?
21. `IF NOT EXISTS` có sửa một index trùng tên nhưng sai cột không?
22. Vì sao không nên dùng destructive migration cho ứng dụng ghi chú offline?
23. Test DAO bằng Room in-memory đã đủ để chứng minh migration 1→2 đúng chưa?
24. Tại sao thêm nhiều index có thể làm WorkManager sync/upsert chậm hơn?
25. Khi `updatedAtMillis` đổi, Room Flow sẽ hiển thị thứ tự mới bằng cách nào?
26. Tại sao sắp theo thời gian worker retry có thể là chính sách sai?
27. Có nên luôn thêm cột body vào index để tạo covering index không?
28. Nếu `SELECT *` trả 100.000 dòng, `LazyColumn` có tự giới hạn số dòng từ SQLite không?
29. Khi SQLite dùng một index để lọc nhưng vẫn sort kết quả, có chắc thêm index nữa luôn nhanh hơn không?
30. Vì sao cần đo cả thời gian đọc, ghi, migration và dung lượng cơ sở dữ liệu?

### 26.1. Gợi ý tự đối chiếu

1. Lọc và sắp xếp.
2. Index có chi phí; chỉ nên thêm theo truy vấn/workload thực tế.
3. Không mặc định; thiếu điều kiện trên tiền tố trái, dù planner có các tối ưu khác.
4. `value` là thứ tự cột; `orders` là hướng sort của mỗi cột.
5. Hai phép bằng giới hạn một vùng index, sau đó timestamp giúp đọc đúng thứ tự.
6. Có thể quét ngược.
7. Quét ngược đảo **cả hai** chiều, thành `DESC, DESC` chứ không phải `DESC, ASC`.
8. Query B cần `isPinned` trước timestamp; query A cần timestamp liên tục trong nhóm active.
9. ID là tie-breaker tạo thứ tự tổng ổn định.
10. Không; unique còn cưỡng chế không cho các khóa trùng.
11. Không; trên bảng nhỏ scan có thể rẻ hơn.
12. SQLite đang cần cấu trúc tạm để thực hiện một phần/toàn bộ ORDER BY.
13. Không; cần benchmark riêng.
14. Cost-based planner chọn theo ước tính chi phí và dữ liệu.
15. Index không giới hạn lượng kết quả được trả; paging giảm dữ liệu tải/giữ.
16. OFFSET sâu thường phải bỏ qua nhiều dòng trước khi trả trang.
17. Cursor cần chỉ ra chính xác vị trí trong thứ tự tổng.
18. Không; wildcard đầu thường ngăn tìm prefix hiệu quả.
19. Không mặc định; Unicode/locale cần kiểm thử/thiết kế phù hợp.
20. Schema SQLite thực tế thay đổi; Room cần đường nâng cấp DB người dùng.
21. Không; nó chỉ bỏ qua việc tạo nếu tên đã tồn tại.
22. Có nguy cơ mất ghi chú và bản sửa chưa đồng bộ.
23. Chưa; phải thử nâng từ schema cũ thật.
24. Mỗi write/update cần bảo trì các index liên quan.
25. SQLite duy trì index mới, query `ORDER BY` phát qua Room Flow, UI nhận state mới.
26. Retry không phải thời điểm người dùng sửa nội dung; nó làm danh sách nhảy sai.
27. Không; body dài tăng index size và write overhead, thường không cần cho list.
28. Không; LazyColumn chỉ lazy render, còn DAO đã tải theo câu SQL.
29. Không chắc; planner có thể chọn kế hoạch rẻ hơn và việc thêm index làm tăng write/storage.
30. Vì tối ưu tổng hệ thống, không chỉ một truy vấn đọc.

## 27. Ghi nhớ

- **Index là một phần của thiết kế truy vấn**: đọc `WHERE`, `ORDER BY`, `LIMIT` rồi mới chọn cột/chiều index.
- Composite index tuân theo **tiền tố trái**: cột lọc bằng nằm đầu; cột phục vụ sort/range theo sau trong nhiều truy vấn quan trọng.
- **Thứ tự cột và hướng ASC/DESC quan trọng**, nhất là khi sort nhiều cột khác chiều nhau.
- Với danh sách sổ tay, hai index `idx_notes_recent` và `idx_notes_pinned_first` giải quyết hai cách sắp xếp khác nhau.
- **Luôn viết `ORDER BY` tường minh**. Index không tạo ra cam kết thứ tự kết quả nếu truy vấn không có ORDER BY.
- Thêm `id` làm tie-breaker để phân trang và hiển thị ổn định khi timestamp trùng.
- `EXPLAIN QUERY PLAN` giúp kiểm tra lựa chọn `SEARCH/SCAN` và `USE TEMP B-TREE`, nhưng **không phải benchmark latency**.
- `LIMIT`/Paging giảm lượng dữ liệu tải; `LazyColumn` chỉ giảm công việc vẽ UI.
- `LIKE '%...%'`, `LOWER(title)` và so sánh theo tiếng Việt có bài toán index/collation riêng; không giả định B-tree thông thường giải quyết được tất cả.
- **Index làm tăng chi phí ghi/dung lượng**. Chỉ giữ index phục vụ workload đã chứng minh.
- **Thêm index vào database đã phát hành phải có migration và test bảo toàn dữ liệu**, không dùng destructive migration để “chữa” lỗi schema.
- Room `Flow` và ViewModel/Compose tiếp tục hoạt động như cũ; index tối ưu database, không thay trách nhiệm của UI.
- Trong offline-first, WorkManager/Retrofit đồng bộ theo chính sách riêng; index không giải quyết conflict hoặc biến bản ghi chưa đồng bộ thành bản ghi đã đồng bộ.

### Tài liệu tham khảo chính thức

- [Android Developers — Define data using Room entities (indices)](https://developer.android.com/training/data-storage/room/defining-data).
- [Android Developers — Room Index API reference](https://developer.android.com/reference/kotlin/androidx/room/Index).
- [Android Developers — Room Index.Order API reference](https://developer.android.com/reference/kotlin/androidx/room/Index.Order).
- [Android Developers — Access data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data).
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions).
- [Android Developers — Test and debug your Room database](https://developer.android.com/training/data-storage/room/testing-db).
- [Android Developers — Room and Kotlin Flow](https://developer.android.com/training/data-storage/room/async-queries).
- [SQLite — Query Planning](https://www.sqlite.org/queryplanner.html).
- [SQLite — EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html).
- [SQLite — Partial Indexes](https://www.sqlite.org/partialindex.html).
- [SQLite — Query Optimizer Overview](https://www.sqlite.org/optoverview.html).
- [Android Developers — Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview).
- [Android Developers — Data layer and offline-first](https://developer.android.com/topic/architecture/data-layer).
