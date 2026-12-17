# Hợp nhất thay đổi không xung đột và phát hiện phần cần người dùng chọn

Ứng dụng sổ tay ngoại tuyến cho phép người dùng chỉnh sửa ghi chú trên điện thoại khi mất mạng. Cùng lúc đó, họ có thể chỉnh sửa chính ghi chú ấy trên máy tính bảng. Khi điện thoại kết nối lại, **không nên mặc định bản sửa sau cùng theo đồng hồ thiết bị sẽ thắng**: có những thay đổi có thể kết hợp an toàn, nhưng cũng có những phần mà chỉ người dùng mới biết nội dung đúng.

Ví dụ, điện thoại sửa **tiêu đề** ghi chú “Kế hoạch cuối tuần”, còn máy tính bảng sửa **nội dung**. Hai thay đổi độc lập có thể được hợp nhất. Nhưng nếu điện thoại đổi tiêu đề thành “Đi Đà Lạt”, còn máy tính bảng đổi thành “Đi Vũng Tàu”, ứng dụng không thể tự kết luận lựa chọn nào đúng. Nó cần **phát hiện đúng trường xung đột, giữ cả hai phương án và cho người dùng chọn hoặc biên tập lại**, thay vì âm thầm ghi đè.

Bài thuộc chương **Hàng đợi đồng bộ** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/StateFlow** để tổ chức màn hình, **Room** để lưu dữ liệu và hàng đợi ngoại tuyến, **WorkManager** để xử lý đồng bộ nền, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm ở đây là thuật toán hợp nhất, ranh giới quyết định của con người và cách đưa kết quả trở lại hàng đợi đồng bộ một cách an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **hợp nhất không xung đột** với chiến lược **last-write-wins**.
2. Giải thích vì sao so sánh hai bản local/remote là chưa đủ và cần **base** chung.
3. Áp dụng **three-way merge** theo trường cho `title`, `body` và `colorKey`.
4. Xử lý trường hợp **một phía sửa**, **cả hai sửa giống nhau** và **cả hai sửa khác nhau**.
5. Hiểu giới hạn của hợp nhất ở cấp trường với dữ liệu có phụ thuộc ngữ nghĩa, nội dung dài, danh sách và thao tác xóa.
6. Thiết kế các model `MergePlan`/`FieldConflict` để không tự gửi bản hợp nhất còn xung đột lên server.
7. Lưu **baseline**, bản local và thông tin lệnh pending trong Room/outbox mà không đánh mất nội dung chưa đồng bộ.
8. Dùng **HTTP ETag / If-Match** hoặc cơ chế version tương đương của server để tránh ghi đè khi có cập nhật cạnh tranh.
9. Đưa các trường cần lựa chọn vào trạng thái **NEEDS_USER_DECISION**, lưu bền vững và hiển thị trong Compose.
10. Ghi nhận lựa chọn của người dùng rồi tạo **lệnh đồng bộ mới**, có version check và idempotency key ổn định.
11. Xử lý race với autosave, Worker, đổi tài khoản, deletion, attachment, phiên server mới hơn và process death.
12. Kiểm thử thuật toán merge, Room transaction, giao diện quyết định xung đột và đường đồng bộ đầy đủ.

## 2. Bài toán: hai thiết bị cùng thay đổi một ghi chú

Giả sử server đang giữ ghi chú `n-42`, version 8:

| Trường | Bản gốc đã đồng bộ — **base** |
| --- | --- |
| Tiêu đề | `Mua sữa` |
| Nội dung | `Hai hộp` |
| Màu | `gray` |
| Server version | `8` |

Sau đó hai thiết bị rẽ nhánh:

- **Điện thoại (local):** đổi tiêu đề thành “Mua sữa và bánh”; nội dung, màu giữ nguyên.
- **Máy tính bảng (remote):** đổi nội dung thành “Ba hộp”; tiêu đề, màu giữ nguyên; server lên version 9.

Lúc điện thoại đồng bộ, hai bản không hoàn toàn giống nhau, nhưng **không sửa cùng trường**. Kết quả có thể là:

| Trường | Local | Remote v9 | Kết quả |
| --- | --- | --- | --- |
| Tiêu đề | `Mua sữa và bánh` | `Mua sữa` | Chọn **local** |
| Nội dung | `Hai hộp` | `Ba hộp` | Chọn **remote** |
| Màu | `gray` | `gray` | Giữ nguyên |

Kết quả: **“Mua sữa và bánh” / “Ba hộp” / gray**. Đây là **hợp nhất tự động** với dữ liệu rõ ràng, không phải đoán theo thiết bị nào cập nhật gần đây.

### Tình huống cần hỏi người dùng

Cùng base tiêu đề `Mua sữa`:

- Local: `Mua sữa và bánh`.
- Remote: `Mua sữa và trứng`.

Cả hai phía đều thay tiêu đề và **giá trị khác nhau**. Ứng dụng không thể xác định đó là hai danh sách thay thế hay người dùng muốn kết hợp cả bánh lẫn trứng. Cần giữ:

```text
Base:    "Mua sữa"
Local:   "Mua sữa và bánh"
Remote:  "Mua sữa và trứng"
Status:  NEEDS_USER_DECISION
```

**Không** chọn bản có `updatedAt` lớn hơn khi đồng hồ thiết bị có thể lệch; ngay cả khi timestamp chính xác, “mới hơn” vẫn không chứng minh một lựa chọn phản ánh ý định người dùng.

## 3. Ba phiên bản: base, local, remote

### Định nghĩa

| Tên | Nguồn | Ý nghĩa |
| --- | --- | --- |
| **Base** | Snapshot server gần nhất mà local đã xác nhận biết trước khi sửa | Điểm xuất phát chung để xác định ai đã thay đổi gì |
| **Local** | Trạng thái ghi chú có sửa đổi chưa được server xác nhận, lưu trong Room | Ý định mới trên thiết bị đang đồng bộ |
| **Remote** | Trạng thái mới nhất được đọc từ server tại thời điểm kiểm tra xung đột | Những thay đổi đã được server chấp nhận từ thiết bị/phiên khác |

### Vì sao không chỉ so local và remote?

Nếu chỉ thấy:

```text
Local title  = "Mua sữa và bánh"
Remote title = "Mua sữa"
```

bạn không biết:

- Local đã sửa tiêu đề và remote chưa sửa; **hay**
- Remote đã cố ý đổi tiêu đề về giá trị cũ từ một base khác.

Cần base để xác định **hướng thay đổi**, không chỉ khác biệt hiện tại.

### Baseline không nhất thiết là note ban đầu từ ngày đầu

Base là **phiên bản gần nhất hai nhánh có thể quy chiếu**, ví dụ snapshot của version 8 đã được điện thoại đồng bộ lần cuối. Sau khi hợp nhất và server xác nhận version 10, base tiếp theo phải được cập nhật theo **nội dung version 10 đã xác nhận**.

**Tuyệt đối không cập nhật base thành local chưa được server ACK**: làm vậy sẽ khiến thuật toán đánh mất sự khác biệt giữa ý định chưa gửi và trạng thái server đã chấp nhận.

## 4. Bảng quyết định three-way merge theo từng trường

Với một trường có giá trị `B` (base), `L` (local), `R` (remote):

| Điều kiện | Kết luận | Hành động |
| --- | --- | --- |
| `L == R` | Hai phía cùng giá trị cuối | Dùng giá trị đó |
| `L == B` và `R != B` | Chỉ remote sửa | Dùng remote |
| `R == B` và `L != B` | Chỉ local sửa | Dùng local |
| `L != B`, `R != B` và `L != R` | Cả hai sửa thành giá trị khác nhau | **Cần lựa chọn** |

Thứ tự kiểm tra quan trọng: kiểm tra `L == R` trước, vì hai thiết bị có thể cùng đổi một trường thành **cùng một giá trị**. Đó không phải xung đột thực.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Một trường: B, L, R"] --> C{"L == R?"}
    C -- "Có" --> D["Chọn giá trị chung"]
    C -- "Không" --> E{"L == B?"}
    E -- "Có" --> F["Chọn R"]
    E -- "Không" --> G{"R == B?"}
    G -- "Có" --> H["Chọn L"]
    G -- "Không" --> I["NEEDS_USER_DECISION"]
```

Đây là quy tắc **mặc định an toàn cho trường độc lập có phép so sánh bằng nhau xác định**. Nó chưa chứng minh mọi thay đổi ở các trường khác nhau đều độc lập về **ngữ nghĩa**. Ví dụ thay `startTime` và `endTime` ở hai thiết bị có thể tạo khoảng thời gian kết thúc trước khi bắt đầu dù không trùng trường.

## 5. Những gì có thể hợp nhất tự động

### Ví dụ A — Hai trường riêng biệt

Base:

```text
title = "Mua sữa"
body  = "Hai hộp"
color = "gray"
```

Local sửa `title`; remote sửa `body` → chọn mỗi thay đổi từ phía tương ứng.

### Ví dụ B — Cùng sửa thành một giá trị

Base: `colorKey = "gray"`.

Local: `colorKey = "blue"`. Remote: `colorKey = "blue"`.

Vì `L == R`, dùng `blue`; không cần hỏi người dùng.

### Ví dụ C — Remote không đổi

Base và remote đều có `body = "Hai hộp"`, local đổi thành `"Ba hộp"`. Dùng local; khác biệt với remote không có nghĩa là xung đột.

### Ví dụ D — Local không đổi

Base và local đều có `title = "Mua sữa"`, remote đổi thành `"Mua sữa buổi chiều"`. Dùng remote, kể cả nếu timestamp local là giờ mới hơn do người dùng chỉ mở note mà chưa sửa.

### Các giới hạn quan trọng

- Nếu cả hai phía sửa cùng một trường thành **khác giá trị**, không tự chọn.
- Nếu local xóa hẳn ghi chú nhưng remote vẫn sửa, đó là xung đột ở cấp **thực thể**, không phải một field rỗng.
- Với các trường phụ thuộc lẫn nhau, cần **validation liên trường** sau khi hợp nhất.
- Với danh sách có thứ tự, file đính kèm hoặc dữ liệu có hoạt động riêng (thêm, xóa, đổi tên), cần mô hình merge phù hợp hơn string equality.

## 6. Thiết kế thuật toán thuần Kotlin

Để dễ kiểm thử, đặt thuật toán three-way merge vào hàm Kotlin **không phụ thuộc Room, Retrofit hay Compose**.

### Model nội dung

```kotlin
data class NoteContent(
    val title: String,
    val body: String,
    val colorKey: String
)
```

`NoteContent` chỉ gồm những trường sẽ được so sánh. Các metadata như `accountId`, `noteId`, `ETag`, revision cục bộ và timestamp không được “merge” như nội dung text.

### Kết quả một trường

```kotlin
sealed interface FieldMerge<out T> {
    data class Merged<T>(
        val value: T
    ) : FieldMerge<T>

    data class NeedsChoice<T>(
        val base: T,
        val local: T,
        val remote: T
    ) : FieldMerge<T>
}
```

### Hàm cốt lõi

```kotlin
fun <T> mergeField(
    base: T,
    local: T,
    remote: T
): FieldMerge<T> =
    when {
        local == remote ->
            FieldMerge.Merged(local)

        local == base ->
            FieldMerge.Merged(remote)

        remote == base ->
            FieldMerge.Merged(local)

        else ->
            FieldMerge.NeedsChoice(
                base = base,
                local = local,
                remote = remote
            )
    }
```

Hàm dùng `==` của Kotlin, trong trường hợp `String` là so sánh nội dung. Với số thực, thời gian hoặc object tùy biến, cần định nghĩa phép so sánh phù hợp với nghiệp vụ; không mặc định mọi representation khác nhau đều là thay đổi có ý nghĩa.

### Gộp ba trường vào một kế hoạch

```kotlin
data class NoteMergePlan(
    val title: FieldMerge<String>,
    val body: FieldMerge<String>,
    val colorKey: FieldMerge<String>
) {
    val needsUserDecision: Boolean
        get() = listOf(
            title,
            body,
            colorKey
        ).any { it is FieldMerge.NeedsChoice<*> }

    fun autoMergedOrNull(): NoteContent? {
        val mergedTitle = when (val value = title) {
            is FieldMerge.Merged -> value.value
            is FieldMerge.NeedsChoice -> return null
        }
        val mergedBody = when (val value = body) {
            is FieldMerge.Merged -> value.value
            is FieldMerge.NeedsChoice -> return null
        }
        val mergedColor = when (val value = colorKey) {
            is FieldMerge.Merged -> value.value
            is FieldMerge.NeedsChoice -> return null
        }

        return NoteContent(
            title = mergedTitle,
            body = mergedBody,
            colorKey = mergedColor
        )
    }
}

fun planNoteMerge(
    base: NoteContent,
    local: NoteContent,
    remote: NoteContent
): NoteMergePlan =
    NoteMergePlan(
        title = mergeField(
            base.title, local.title, remote.title
        ),
        body = mergeField(
            base.body, local.body, remote.body
        ),
        colorKey = mergeField(
            base.colorKey,
            local.colorKey,
            remote.colorKey
        )
    )
```

### Điểm bảo vệ quan trọng

`autoMergedOrNull()` trả `null` nếu **bất kỳ trường nào cần lựa chọn**. Như vậy caller không vô tình tạo request với một bản ghi có trường chưa được giải quyết.

Nếu muốn vẫn hiển thị các trường đã tự hợp nhất, dùng `NoteMergePlan` làm **preview**. Nhưng không tự động gửi preview chưa hoàn chỉnh lên server.

### Ví dụ chạy

```kotlin
val base = NoteContent(
    title = "Mua sữa",
    body = "Hai hộp",
    colorKey = "gray"
)

val local = base.copy(
    title = "Mua sữa và bánh"
)

val remote = base.copy(
    body = "Ba hộp"
)

val plan = planNoteMerge(base, local, remote)

check(!plan.needsUserDecision)

check(
    plan.autoMergedOrNull() == NoteContent(
        title = "Mua sữa và bánh",
        body = "Ba hộp",
        colorKey = "gray"
    )
)
```

### Ví dụ tạo xung đột

```kotlin
val conflictingRemote = base.copy(
    title = "Mua sữa và trứng"
)

val plan = planNoteMerge(
    base = base,
    local = local,
    remote = conflictingRemote
)

check(plan.needsUserDecision)
check(plan.title is FieldMerge.NeedsChoice)
check(plan.autoMergedOrNull() == null)
```

Phần mã này đủ để tách rõ **thuật toán merge** khỏi chuyện retry, phiên server và UI. Đây là ranh giới có ích: sửa UI không làm thay đổi quy tắc merge; thay Retrofit cũng không làm kết quả merge tự đổi.

## 7. Những trường hợp cần người dùng quyết định

| Trường hợp | Vì sao không tự hợp nhất? | Hướng UX |
| --- | --- | --- |
| Cả local/remote đổi title thành hai giá trị khác nhau | Không biết ý định tên gọi | Chọn local, remote hoặc nhập tiêu đề mới |
| Cả hai sửa body khác nhau | Không biết đoạn nào thay thế đoạn nào | So sánh bản, cho biên tập |
| Local xóa note, remote chỉnh sửa note | Xung đột giữa xóa và giữ | Hỏi giữ hay xóa |
| Local sửa note, remote xóa note | Không biết hồi sinh hay chấp nhận xóa | Hỏi khôi phục thành bản sao hay bỏ thay đổi |
| Hai thiết bị đổi ngày nhắc việc liên quan nội dung | Có thể tạo cặp giá trị vô nghĩa | Xem như nhóm trường cần quyết định |
| Local thêm attachment, remote xóa note | Không thể suy đoán quy trình file | Hỏi quyết định ở cấp note |
| Hai phía chỉnh sửa cùng một đoạn text | Chèn/xóa có thể giao nhau về vị trí/ý nghĩa | Diff preview, quyết định thủ công |
| Server từ chối do quyền truy cập | Không chỉ là xung đột nội dung | Xác thực/quyền, không hiển thị lựa chọn ghi đè |
| Dữ liệu cùng ID thuộc tài khoản khác | Không phải cùng thực thể | Không merge; cách ly và kiểm tra account |

**Không đồng nhất HTTP 409 với “người dùng phải chọn”**. Một 409 có thể là lỗi nghiệp vụ khác theo hợp đồng API; và một 412 do ETag lệch có thể được giải quyết **hoàn toàn tự động** nếu hai nhánh sửa các field độc lập.

## 8. Vì sao phải giữ snapshot base?

Với offline-first, nếu chỉ giữ bản note local hiện tại và ETag server, khi request bị từ chối bạn không biết local đã sửa những trường nào từ base. Cần snapshot server đã xác nhận.

### Mô hình lưu trữ khái niệm

```text
Room:
  notes
    accountId, noteId, local title/body/color,
    localRevision, syncStatus

  note_sync_baselines
    accountId, noteId,
    baseTitle/baseBody/baseColor,
    serverEtag

  sync_commands
    commandId, accountId, noteId,
    localRevision, requestSnapshot,
    baseServerEtag, status, attemptCount

  note_conflicts
    conflictId, accountId, noteId,
    localRevisionAtDetection, remoteEtag,
    base/local/remote snapshots,
    conflictingFields, status
```

Đây là sơ đồ vai trò, không phải yêu cầu phải có đúng bốn bảng. Có ứng dụng lưu base trong command, có ứng dụng lưu bản snapshot server riêng và tham chiếu qua version. Nhưng cần bảo đảm **không mất base cần thiết cho một thao tác chưa ACK**.

### Căn cứ tạo base

Sau một lần tải hoặc đồng bộ thành công:

1. Nhận **server response** đã xác nhận.
2. Lưu nội dung server đã xác nhận cùng ETag/version vào bảng baseline.
3. Đánh dấu local là SYNCED **chỉ nếu không có sửa đổi local mới hơn**.
4. Khi người dùng sửa tiếp, giữ baseline cố định cho các lệnh chưa đồng bộ.
5. Sau auto-merge và server ACK, cập nhật baseline thành phiên server mới nhất.

Không sao chép local thành base ngay khi người dùng nhấn Lưu. Làm vậy khiến thuật toán tưởng local không có thay đổi.

## 9. Entity Room minh họa cho ba nguồn dữ liệu

Các entity sau minh họa thiết kế có account scope và version cục bộ. Chúng không bao gồm mọi chỉ mục/migration của một sản phẩm lớn.

### Note hiện hiển thị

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
    val colorKey: String,
    val localRevision: Long,
    val syncStatus: String
)
```

### Server baseline đã xác nhận

```kotlin
@Entity(
    tableName = "note_sync_baselines",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteBaselineEntity(
    val accountId: String,
    val noteId: String,
    val baseTitle: String,
    val baseBody: String,
    val baseColorKey: String,
    val serverEtag: String
)
```

`serverEtag` dùng kiểu `String` vì HTTP ETag là opaque validator, không phải luôn là số nguyên. Giữ giá trị ETag theo cú pháp được server phát hành (ví dụ `"rev-8"` có dấu ngoặc kép ở giá trị HTTP). **Không tự thêm/bỏ dấu ngoặc kép, ép thành số hay tự tạo ETag từ timestamp** khi chưa có hợp đồng rõ.

### Outbox command đã được commit

```kotlin
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "sync_commands",
    indices = [
        Index(value = ["accountId", "noteId"]),
        Index(value = ["status", "createdAtEpochMillis"])
    ]
)
data class SyncCommandEntity(
    @PrimaryKey val commandId: String,
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val baseServerEtag: String,
    val titleSnapshot: String,
    val bodySnapshot: String,
    val colorKeySnapshot: String,
    val status: String,
    val createdAtEpochMillis: Long
)
```

Status có thể gồm `PENDING`, `IN_FLIGHT`, `SUPERSEDED`, `NEEDS_USER_DECISION` hoặc `ACKED` tùy nghiệp vụ. Dùng enum/type converter nếu cần để tránh chuỗi tùy ý, nhưng giữ mã ổn định trong storage và kiểm thử migration.

### Vì sao giữ snapshot trong lệnh?

Giả sử ghi chú local lên revision 6 khi command revision 5 đang gửi. Worker phải biết **chính xác payload của command 5**, không đọc note hiện tại revision 6 rồi lại dùng command ID/version của revision 5 để gửi.

Command mang snapshot và baseEtag giúp mỗi lượt gửi có **ý nghĩa ổn định**. Khi muốn gửi một bản merge khác nội dung, tạo **một lệnh logic mới**, không âm thầm đổi payload dưới cùng idempotency key.

## 10. Thêm conflict record để khôi phục sau khi đóng app

Nếu cả hai sửa cùng field, thông tin xung đột phải được lưu **bền vững**, vì người dùng có thể đóng ứng dụng trước khi quyết định.

```kotlin
@Entity(
    tableName = "note_conflicts",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteConflictEntity(
    val accountId: String,
    val noteId: String,
    val localRevisionAtDetection: Long,
    val baseEtag: String,
    val remoteEtag: String,

    val baseTitle: String,
    val baseBody: String,
    val baseColorKey: String,

    val localTitle: String,
    val localBody: String,
    val localColorKey: String,

    val remoteTitle: String,
    val remoteBody: String,
    val remoteColorKey: String,

    val conflictFields: String,
    val status: String
)
```

`conflictFields` trong ví dụ là metadata minh họa, có thể lưu dưới dạng enum/string đã chuẩn hóa hoặc bảng con liên kết thay vì một chuỗi tự nối. Nếu lưu danh sách bằng converter/JSON, cần format version và migration. Quan trọng là **ba nội dung base/local/remote và remote version** được bảo toàn khi app bị hủy.

### Tại sao lưu cả ba nội dung thay vì chỉ text lỗi?

Để UI có thể hiển thị:

- Bản gốc trước khi hai nhánh thay đổi.
- Bản người dùng vừa sửa trên điện thoại.
- Bản server đang có.
- Danh sách trường cần lựa chọn.

Nếu chỉ lưu `errorMessage = "Conflict"` thì khi người dùng mở lại, ứng dụng có thể không còn đủ dữ kiện để đưa ra quyết định. Bắt buộc tải lại remote lúc đó cũng có thể cho một version **khác** với lúc lỗi xảy ra, nên cần kiểm tra version lại khi lưu quyết định.

### Quyền riêng tư

Conflict record có thể chứa **ba bản sao** của một ghi chú nhạy cảm. Không ghi nội dung này vào log, crash report hoặc backup không được phép; cần chính sách dọn sau khi server ACK, account isolation và kiểm thử migration.

## 11. DAO và transaction giữ nguyên các bất biến

Một số query Room liên quan:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        """
        UPDATE notes
        SET title = :title,
            body = :body,
            colorKey = :colorKey,
            localRevision = :nextRevision,
            syncStatus = :nextSyncStatus
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND localRevision = :expectedRevision
        """
    )
    suspend fun updateIfRevisionMatches(
        accountId: String,
        noteId: String,
        expectedRevision: Long,
        nextRevision: Long,
        title: String,
        body: String,
        colorKey: String,
        nextSyncStatus: String
    ): Int
}
```

`updateIfRevisionMatches` trả số row thay đổi. Nếu `expectedRevision` là 5 nhưng local đã lên 6 khi một network response đến muộn, kết quả là 0. Không được tiếp tục đánh dấu note revision 6 như thể request revision 5 đã xử lý hết.

### DAO baseline/outbox khái niệm

```kotlin
@Dao
interface NoteBaselineDao {
    @Query(
        """
        SELECT * FROM note_sync_baselines
        WHERE accountId = :accountId
          AND noteId = :noteId
        """
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteBaselineEntity?

    @Upsert
    suspend fun upsert(
        baseline: NoteBaselineEntity
    )
}

@Dao
interface SyncCommandDao {
    @Query(
        """
        SELECT * FROM sync_commands
        WHERE commandId = :commandId LIMIT 1
        """
    )
    suspend fun find(
        commandId: String
    ): SyncCommandEntity?

    @Upsert
    suspend fun upsert(
        command: SyncCommandEntity
    )

    @Query(
        """
        UPDATE sync_commands
        SET status = 'SUPERSEDED'
        WHERE commandId = :commandId
          AND status = 'IN_FLIGHT'
        """
    )
    suspend fun markSuperseded(
        commandId: String
    ): Int
}
```

Mẫu có `status = IN_FLIGHT` để diễn tả lệnh đang được Worker xử lý. Trong môi trường có nhiều Worker, cần thêm **claim token/lease** để chỉ chính người đang giữ claim hợp lệ được thay đổi trạng thái. Không coi `markSuperseded` minh họa đủ để chống hai Worker cùng xử lý.

### Nguyên tắc transaction

Khi chuyển một lệnh từ pending sang cần người dùng quyết định, hoặc thay bằng lệnh merge mới:

1. Kiểm tra local note/revision hiện tại.
2. Kiểm tra command và ownership.
3. Ghi note đã merge hoặc conflict record.
4. Cập nhật trạng thái command cũ.
5. Thêm command mới nếu cần.
6. Commit **cùng một transaction Room**.

Không làm lần lượt mỗi bước trong các transaction độc lập vì app có thể bị hủy ở giữa.

## 12. Máy chủ phát hiện cập nhật đồng thời bằng version

Ứng dụng không thể tự bảo đảm không ghi đè ghi chú trên máy chủ nếu server cho phép ghi vô điều kiện.

Một cách phổ biến là **optimistic concurrency control** với HTTP `ETag` và `If-Match`.

### Ví dụ

```http
GET /notes/n-42
Authorization: Bearer <token>

HTTP/1.1 200 OK
ETag: "rev-8"
Content-Type: application/json

{"title":"Mua sữa","body":"Hai hộp","colorKey":"gray"}
```

Client biết base có ETag `"rev-8"`. Nó chuẩn bị cập nhật và gửi:

```http
PUT /notes/n-42
If-Match: "rev-8"
Idempotency-Key: cmd-57
Content-Type: application/json

{"title":"Mua sữa và bánh","body":"Hai hộp","colorKey":"gray"}
```

Nếu server đã chuyển thành version 9:

```http
HTTP/1.1 412 Precondition Failed
```

Request bị từ chối theo điều kiện `If-Match` vì phiên bản cơ sở không còn khớp. Client cần đọc remote mới, lập kế hoạch merge và quyết định tiếp theo.

### HTTP 409 khác 412 như thế nào?

- **412 Precondition Failed:** điều kiện HTTP, chẳng hạn `If-Match`, không thỏa.
- **409 Conflict:** server thông báo xung đột trạng thái; cách dùng cụ thể phụ thuộc API.
- **428 Precondition Required:** server yêu cầu client gửi điều kiện như `If-Match`.

Nếu API dùng numeric `version` trong request thay ETag, nguyên tắc vẫn là **update có điều kiện trên server**. Đừng tự gán mọi HTTP 409 thành “title conflict”; phải đọc hợp đồng API và, khi cần, **fetch remote** rồi so sánh base/local/remote.

### Tại sao không gửi PUT mới với version cũ?

Dù trường hợp merge tự động, server đã thay đổi. Bản hợp nhất phải được gửi với **ETag của remote version vừa đọc**, ví dụ `"rev-9"`, để tránh ghi đè một thay đổi khác xảy ra trong lúc client suy luận.

Nếu ngay sau đó server lên version 10, PUT `If-Match: "rev-9"` lại bị từ chối; phải **rebase/re-merge** thay vì bỏ điều kiện.

## 13. Retrofit API và ETag

Ví dụ interface:

```kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.PUT
import retrofit2.http.Path

data class NoteDto(
    val title: String,
    val body: String,
    val colorKey: String
)

interface NotesApi {
    @GET("notes/{noteId}")
    suspend fun getNote(
        @Path("noteId") noteId: String
    ): Response<NoteDto>

    @PUT("notes/{noteId}")
    suspend fun putNote(
        @Path("noteId") noteId: String,
        @Header("If-Match") etag: String,
        @Header("Idempotency-Key")
        commandId: String,
        @Body body: NoteDto
    ): Response<NoteDto>
}
```

Ở đây, response body và ETag phụ thuộc hợp đồng server minh họa. Một API có thể trả `204 No Content` sau PUT và cung cấp ETag trong header; khi đó client **không được coi body null là lỗi** nếu 204 hợp lệ.

### Đọc ETag đúng cách

```kotlin
val response = api.getNote("n-42")

if (!response.isSuccessful) {
    // Xử lý HTTP status theo API.
}

val content = response.body()
    ?: error("GET thành công nhưng thiếu body")

val etag = response.headers()["ETag"]
    ?: error("API yêu cầu ETag nhưng response thiếu")

// Cần giữ nguyên giá trị ETag theo hợp đồng server.
```

Các lệnh `error(...)` ở ví dụ chỉ để nêu hợp đồng trong đoạn code học tập. Ở ứng dụng thật, nên phân loại **invalid response** thành kết quả có mã lỗi rõ, không crash UI và không đưa exception nguyên văn lên màn hình.

**Không sử dụng một ETag dạng weak (`W/"..."`) cho phép so sánh mạnh theo `If-Match` rồi giả định sẽ khớp**; theo ngữ nghĩa HTTP, `If-Match` dùng strong comparison. Với server API tự thiết kế, phát hành validator thích hợp và test conditional writes.

## 14. Luồng WorkManager khi server báo xung đột phiên bản

Một Worker xử lý lệnh đồng bộ thường theo thứ tự:

```mermaid
flowchart TD
    A["Claim một command PENDING"] --> B["Gửi PUT If-Match: base ETag"]
    B --> C{"HTTP result?"}
    C -- "2xx, ACK" --> D["Room transaction: ACK + baseline mới"]
    C -- "412 / version conflict" --> E["GET remote + ETag mới"]
    C -- "Timeout / transport / 5xx" --> F["Retry có backoff, cùng commandId"]
    C -- "401 / 403" --> G["Dừng, xử lý xác thực/quyền"]
    E --> H["Plan three-way: base, local, remote"]
    H --> I{"Có trường cần chọn?"}
    I -- "Không" --> J["Room transaction: lưu merge + lệnh mới"]
    I -- "Có" --> K["Room transaction: lưu conflict + NEEDS_USER_DECISION"]
    J --> L["Gửi tiếp với If-Match: remote ETag"]
    K --> M["UI cho người dùng chọn khi mở app"]
    L --> C
```

**Phải giới hạn số lượt tự merge/retry**, nhất là khi server bị ghi liên tục bởi thiết bị khác. Sau nhiều lần từ chối liên tiếp, có thể hoãn và thông báo cho người dùng; không chạy vòng vô hạn trong một Worker.

### Khi nào không mở màn hình xung đột?

Nếu `GET remote` cho thấy những field thay đổi khác nhau hoặc cả hai sửa cùng một giá trị, thuật toán có thể tạo merge tự động. Lúc đó UI chỉ cần hiển thị trạng thái đồng bộ phù hợp; không làm phiền người dùng bằng dialog không cần thiết.

### Khi nào phải dừng đồng bộ tự động một note?

Khi `MergePlan.needsUserDecision == true` hoặc phát hiện xung đột xóa-sửa, danh tính tài khoản hoặc ràng buộc nghiệp vụ không thể tự quyết, command tương ứng phải ở trạng thái **chờ người dùng**. Không tiếp tục retry cùng payload cũ một cách vô hạn.

Các note khác **không có xung đột** vẫn có thể tiếp tục đồng bộ; một lỗi của note `n-42` không nhất thiết phải khóa toàn bộ outbox của tài khoản.

## 15. Bảo vệ thay đổi mới trong lúc Worker đang hợp nhất

Đây là một race rất thường gặp:

```text
t0: Room note localRevision = 5.
t1: Worker lấy snapshot local rev 5, base ETag rev-8.
t2: Worker nhận 412, bắt đầu GET remote rev-9.
t3: Người dùng sửa note trên điện thoại → localRevision = 6.
t4: GET remote rev-9 hoàn tất.
t5: Worker tạo merge từ local rev 5.
```

Nếu Worker áp bản merge của rev 5 lên Room mà **không kiểm tra localRevision**, nó có thể ghi đè chữ người dùng vừa nhập ở rev 6.

### Quy tắc

Trong transaction commit kế hoạch merge:

1. Đọc lại note local hiện tại.
2. So `localRevision == revision dùng trong kế hoạch`.
3. So command và baseline có còn đúng liên hệ không.
4. Nếu bất kỳ điều kiện nào không khớp, **không ghi kết quả merge cũ**.
5. Lấy local mới và tính lại kế hoạch merge nếu cần.

Một câu cập nhật có điều kiện:

```sql
UPDATE notes
SET title = :newTitle,
    body = :newBody,
    colorKey = :newColorKey,
    localRevision = :nextRevision,
    syncStatus = 'PENDING'
WHERE accountId = :accountId
  AND noteId = :noteId
  AND localRevision = :expectedRevision;
```

Nếu số hàng ảnh hưởng là `0`, Worker phải coi đây là **stale local snapshot**, không phải thành công. Không xóa/supersede command trong một transaction theo cách có thể mất lệnh mới hơn.

## 16. Dữ liệu trả về từ Worker không phải quyết định cuối cùng

WorkManager cung cấp `Result.success()`, `Result.retry()` và `Result.failure()`, nhưng đó là trạng thái **của work request**, không phải toàn bộ nghiệp vụ ghi chú.

Ví dụ khi phát hiện cần người dùng chọn:

- Worker đã hoàn thành việc phát hiện và **lưu conflict record**.
- Nó có thể trả `Result.success()` để dừng retry không cần thiết.
- Nhưng `NoteEntity.syncStatus` vẫn là `NEEDS_USER_DECISION`.
- UI cần đọc trạng thái từ Room và cho phép người dùng xử lý.

Ngược lại, Worker có thể được reschedule bằng `Result.retry()` do mất mạng nhưng chưa có xung đột nội dung nào. Không hiển thị “Có xung đột ghi chú” cho mọi `IOException`.

### Phân loại kết quả đề xuất

```kotlin
sealed interface SyncStep {
    data object Synced : SyncStep
    data object NoPending : SyncStep
    data object PreparedAutoMerge : SyncStep
    data object RequiresUserChoice : SyncStep
    data object RetryLater : SyncStep
    data object NeedsAuthentication : SyncStep
}
```

Một Worker có thể xử lý các `SyncStep` theo chính sách và tiếp tục những note độc lập. Kịch bản `RequiresUserChoice` thường không cần retry cùng command cho đến khi được giải quyết.

## 17. Transaction thay lệnh cũ bằng lệnh merge mới

Giả sử command `cmd-57` gửi local revision 5 với base ETag `"rev-8"`, server trả 412 và client tải remote ETag `"rev-9"`.

Nếu thuật toán tự hợp nhất:

1. Tạo nội dung merge mới từ base/local/remote.
2. Bắt đầu Room transaction.
3. Kiểm tra note vẫn ở revision 5, command `cmd-57` còn hợp lệ và cùng account.
4. Ghi note nội dung merge với revision mới.
5. Lưu baseline remote version 9 (là **điểm xuất phát mới cho lệnh tiếp theo**), hoặc ghi base tương ứng vào lệnh mới theo mô hình đã chọn.
6. Đánh dấu `cmd-57` đã được thay thế do **server chắc chắn không chấp nhận payload cũ** trong phản hồi version conflict.
7. Insert command **mới** `cmd-58` với snapshot merged, base ETag `"rev-9"` và idempotency key mới.
8. Commit toàn bộ.

Sau commit, Worker mới có thể gửi `cmd-58`. Nếu server lại cập nhật trước, re-merge với remote mới.

### Vì sao tạo command ID mới?

Retry một request **cùng nội dung, cùng ý định logic** sau timeout nên giữ `commandId`. Nhưng lệnh merge có **payload hoặc base version khác**, là một yêu cầu ghi mới; tái sử dụng idempotency key cũ có thể khiến server phát lại kết quả cũ hoặc từ chối mismatch payload.

Quy tắc:

| Hành động | Command ID |
| --- | --- |
| Timeout và gửi lại cùng request logic | **Giữ** ID |
| WorkManager bị dừng sau khi server đã có thể nhận request | **Giữ** ID để reconcile/retry |
| Tạo request merge mới thay thế một PUT chắc chắn bị từ chối | **Tạo** ID mới |
| Người dùng sửa quyết định conflict thành nội dung mới | **Tạo** ID cho thao tác logic mới |
| Thay đổi ETag nhưng không đổi nội dung mà server yêu cầu version mới | Xem là **request mới theo hợp đồng idempotency của API**; không âm thầm đổi request dưới ID cũ |

### Transaction khái niệm

```kotlin
db.withTransaction {
    // Phải thuộc cùng RoomDatabase.
    // 1. Xác minh note.localRevision còn như snapshot.
    // 2. Xác minh command + claim còn hợp lệ.
    // 3. Upsert note với nội dung merge.
    // 4. Lưu baseline = remote vừa tải + ETag.
    // 5. SUPERSEDE command version cũ.
    // 6. Insert command merge mới, ID mới, payload ổn định.
}
```

Đây là pseudocode định hướng. Các DAO cụ thể, claim token và cấu trúc baseline khác nhau theo ứng dụng. Không tạo transaction Room rồi gọi HTTP trong block này.

## 18. Khi có xung đột: lưu lại thay vì ghi đè

Đối với các field cần người dùng chọn:

```text
Base:
  title = "Mua sữa"
Local:
  title = "Mua sữa và bánh"
Remote:
  title = "Mua sữa và trứng"

MergePlan.title = NeedsChoice(...)
```

Ứng dụng nên làm trong một transaction:

- Kiểm tra note/command/revision như lúc lập kế hoạch.
- Ghi `NoteConflictEntity` chứa base/local/remote và ETag.
- Đánh dấu note hoặc command `NEEDS_USER_DECISION`.
- Giữ nội dung local chưa đồng bộ, không thay bằng remote.
- Dừng retry tự động **của note đó**.
- Để UI quan sát Room và hiển thị khi người dùng mở màn hình.

### Trạng thái hiển thị

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PENDING` | Có thay đổi local chưa được server xác nhận |
| `SYNCING` | Đang thử gửi |
| `WAITING_FOR_NETWORK` | Chưa thể kết nối; không đồng nghĩa conflict |
| `NEEDS_USER_DECISION` | Có thay đổi khác nhau cần lựa chọn |
| `SYNCED` | Server đã xác nhận revision phù hợp |
| `NEEDS_AUTH` | Phiên/ quyền chưa hợp lệ |
| `FAILED_VALIDATION` | Server từ chối dữ liệu; người dùng phải sửa |

**Không đánh đồng “NEEDS_USER_DECISION” với “SYNC_FAILED”**. Mạng có thể hoạt động hoàn toàn tốt; chỉ là ý định của hai người dùng/thiết bị không thể kết hợp tự động.

## 19. Giao diện chọn từng trường, không buộc chọn toàn bộ note

Nếu chỉ tiêu đề xung đột nhưng body được tự hợp nhất, không nên buộc người dùng chọn “toàn bộ bản điện thoại” hoặc “toàn bộ bản server”. Làm vậy có thể vô tình bỏ đi thay đổi hợp lệ ở những trường khác.

Một mô hình UI:

```text
Ghi chú: Mua sữa

Đã tự hợp nhất:
  Nội dung: "Ba hộp"
  Màu: gray

Cần bạn chọn — Tiêu đề
  [ ] Bản trên điện thoại:
      "Mua sữa và bánh"

  [ ] Bản trên máy chủ:
      "Mua sữa và trứng"

  [ ] Tự nhập tiêu đề mới:
      ___________________

 [Xem bản gốc]   [Lưu lựa chọn]
```

### Lựa chọn phải là hành động rõ ràng

- **Dùng bản tôi sửa:** lấy local của **trường xung đột** đó.
- **Dùng bản trên máy chủ:** lấy remote của trường đó.
- **Tự chỉnh lại:** người dùng cung cấp giá trị mới, có thể kết hợp ý định.
- **Để sau:** giữ conflict record trong Room, không xóa snapshot.

Một nút “Luôn lấy bản mới nhất” không phù hợp khi khác biệt mang ý nghĩa cá nhân hoặc khi đồng hồ khác nhau.

## 20. Model lựa chọn của người dùng

Một cách biểu diễn rõ ràng:

```kotlin
enum class NoteFieldKey {
    TITLE,
    BODY,
    COLOR
}

sealed interface UserFieldChoice {
    data object UseLocal : UserFieldChoice
    data object UseRemote : UserFieldChoice
    data class Manual(
        val value: String
    ) : UserFieldChoice
}
```

Mỗi `NoteFieldKey` đang conflict có một `UserFieldChoice`. Những field đã merge an toàn được lấy từ `NoteMergePlan`; không yêu cầu người dùng quyết định lại chúng.

### Hàm hoàn tất plan

```kotlin
fun resolveField(
    result: FieldMerge<String>,
    choice: UserFieldChoice?
): String? =
    when (result) {
        is FieldMerge.Merged ->
            result.value

        is FieldMerge.NeedsChoice ->
            when (choice) {
                UserFieldChoice.UseLocal ->
                    result.local

                UserFieldChoice.UseRemote ->
                    result.remote

                is UserFieldChoice.Manual ->
                    choice.value

                null -> null
            }
    }

fun resolveNoteMerge(
    plan: NoteMergePlan,
    choices: Map<NoteFieldKey, UserFieldChoice>
): NoteContent? {
    val title = resolveField(
        plan.title,
        choices[NoteFieldKey.TITLE]
    ) ?: return null

    val body = resolveField(
        plan.body,
        choices[NoteFieldKey.BODY]
    ) ?: return null

    val color = resolveField(
        plan.colorKey,
        choices[NoteFieldKey.COLOR]
    ) ?: return null

    return NoteContent(
        title = title,
        body = body,
        colorKey = color
    )
}
```

Ở đây `null` nghĩa là **chưa đủ lựa chọn**, không phải giá trị nội dung rỗng. Vì ba field là `String` không-null, chuỗi rỗng `""` vẫn được phép đi qua hàm và sau đó phải được **validation theo nghiệp vụ**.

### Cần validation sau khi người dùng chọn

Ví dụ:

- Title có được rỗng không?
- Độ dài body có vượt giới hạn server không?
- Color key có thuộc bảng giá trị cho phép không?
- Các trường thời gian có còn nhất quán không?
- Note có còn thuộc tài khoản hiện tại không?

Một lựa chọn của người dùng **không tự miễn trừ validation** hoặc quyền truy cập phía server.

## 21. Compose: một trường xung đột có thể chọn ba cách

Ví dụ UI chỉ cho **một field**. Có thể lặp thành phần này với `title`/`body`/`colorKey`.

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun ConflictFieldPicker(
    label: String,
    conflict: FieldMerge.NeedsChoice<String>,
    manualText: String,
    onManualTextChange: (String) -> Unit,
    onChoose: (UserFieldChoice) -> Unit
) {
    Column(Modifier.padding(12.dp)) {
        Text("Cần chọn: $label")
        Text("Bản gốc: ${conflict.base}")
        Text("Điện thoại: ${conflict.local}")
        Text("Máy chủ: ${conflict.remote}")

        Row {
            TextButton(
                onClick = {
                    onChoose(UserFieldChoice.UseLocal)
                }
            ) {
                Text("Giữ bản tôi sửa")
            }

            TextButton(
                onClick = {
                    onChoose(UserFieldChoice.UseRemote)
                }
            ) {
                Text("Dùng bản máy chủ")
            }
        }

        OutlinedTextField(
            value = manualText,
            onValueChange = onManualTextChange,
            label = {
                Text("Tự nhập nội dung hợp nhất")
            }
        )

        TextButton(
            onClick = {
                onChoose(
                    UserFieldChoice.Manual(manualText)
                )
            }
        ) {
            Text("Dùng nội dung tôi nhập")
        }
    }
}
```

**Giới hạn của ví dụ:** đây là thành phần UI minh họa, chưa có trạng thái lựa chọn được đánh dấu, chưa kiểm soát trường body dài, chưa xử lý accessibility đầy đủ và chưa cung cấp màn so sánh diff. Trong app phát hành, cần cho người dùng nhìn thấy lựa chọn đang áp dụng, thông báo các field còn thiếu, hỗ trợ TalkBack/font lớn và **không gửi ngay HTTP khi người dùng chỉ bấm chọn một trường**.

### Nên giữ state ở đâu?

- **ViewModel/StateFlow:** trạng thái chọn local/remote/manual của từng field và tính hợp lệ.
- **Room conflict record:** base/local/remote và metadata phải tồn tại qua app restart.
- **Room optional decision draft:** nếu muốn giữ cả lựa chọn đang nhập khi user rời màn hình, lưu chúng như draft bền vững theo chính sách.
- **Compose local state:** chỉ nên giữ trạng thái hiển thị nhỏ, không phải bản sao duy nhất của quyết định.

`collectAsStateWithLifecycle()` giúp UI đọc `StateFlow` theo vòng đời. Không gọi network/Room trực tiếp trong thân composable, vì recomposition có thể chạy nhiều lần.

## 22. ViewModel trình bày đúng lý do cần lựa chọn

Một UI state phù hợp:

```kotlin
sealed interface ConflictUiState {
    data object Loading : ConflictUiState
    data object NoConflict : ConflictUiState

    data class WaitingForDecision(
        val accountId: String,
        val noteId: String,
        val plan: NoteMergePlan,
        val remoteEtag: String,
        val choices: Map<
            NoteFieldKey,
            UserFieldChoice
        > = emptyMap(),
        val isSubmitting: Boolean = false,
        val errorMessage: String? = null
    ) : ConflictUiState

    data class Finished(
        val noteId: String
    ) : ConflictUiState
}
```

ViewModel có thể quan sát conflict row trong Room theo `(accountId,noteId)`, lập lại `NoteMergePlan` từ ba snapshot và cập nhật `choices` khi người dùng chọn.

### Không có conflict row không nhất thiết đã đồng bộ

`NoConflict` có thể nghĩa là:

- Note không có conflict hiện tại.
- Note đang chờ mạng.
- Note đã đồng bộ.
- Người dùng chưa có note.

Vì vậy UI trạng thái đồng bộ tổng thể nên đọc thêm `NoteEntity.syncStatus` hoặc domain state, không suy “không có conflict” là “SYNCED”.

### Không tự điều hướng vì network callback cũ

Sau khi người dùng đã chuyển account/note khác, một callback `Finished(noteId)` đến muộn không được tự mở màn hình của tài khoản trước. Kiểm tra account identity và owner lifecycle khi phát navigation effect.

## 23. Lưu lựa chọn người dùng an toàn

Khi người dùng đã chọn đủ các field:

1. ViewModel lấy lựa chọn cuối và tạo `NoteContent` bằng `resolveNoteMerge(...)`.
2. Kiểm tra hợp lệ theo domain.
3. Gửi yêu cầu repository thực hiện **transaction cục bộ**.
4. Repository kiểm tra conflict record còn đúng **local revision và remote ETag**.
5. Nếu local note đã đổi từ lúc conflict được phát hiện, **không ghi đè**. Yêu cầu lập plan mới.
6. Nếu hợp lệ, ghi note đã giải quyết, tạo command mới dựa trên remote version, đánh dấu conflict đã được giải quyết.
7. Commit transaction.
8. Sau commit, WorkManager được đánh thức để gửi lệnh mới với `If-Match: remote ETag`.

### Vì sao không gọi API trực tiếp từ nút “Lưu lựa chọn”?

- Kết nối có thể mất ngay sau khi người dùng chọn.
- Nếu HTTP request thành công nhưng app bị hủy trước khi ghi Room, local/server lệch nhau.
- Một lệnh outbox bền vững giúp retry với idempotency key thích hợp.
- UI có thể báo “**Đã lưu quyết định trên thiết bị, chờ đồng bộ**” ngay sau commit, thay vì bắt người dùng đợi mạng.

### Giải quyết trên server vẫn có thể bị từ chối

Nếu server đã lên version 10 trước khi lệnh của người dùng dùng ETag version 9 được gửi, request tiếp tục nhận 412. Phải **fetch remote v10 và rebase lựa chọn**. Không gửi PUT không điều kiện vì “người dùng đã chọn rồi”; một lựa chọn đúng cho v9 chưa chắc giải quyết mọi thay đổi xuất hiện ở v10.

## 24. Không xóa dữ liệu conflict trước khi server ACK

Cần phân biệt hai mốc:

- **DECISION_SAVED_LOCALLY:** người dùng đã chọn, repository commit note và outbox mới.
- **SYNC_ACKED:** server đã nhận lệnh mới và ứng dụng đã ghi nhận ACK.

Có thể giữ conflict record ở trạng thái `RESOLVED_PENDING_SYNC` cho đến khi server ACK, hoặc giữ history bằng schema riêng. Không xóa cả base/local/remote ngay lúc người dùng bấm chọn nếu sau đó phải rebase lại do 412.

### Nếu Worker bị kill sau khi server nhận lệnh

- Command ID phải giữ ổn định cho cùng request.
- Outbox còn, Worker/recovery tiếp tục xử lý.
- ACK được ghi vào Room transaction, cập nhật baseline và sync state có điều kiện localRevision.
- Không tự đánh dấu SYNCED chỉ vì HTTP call đã bắt đầu.

**Exactly-once** không tự đến từ Room + WorkManager; idempotency/reconcile phía server mới giúp retry mà không tạo thao tác trùng.

## 25. Hợp nhất text dài: field-level không đủ

`body` có thể là một văn bản hàng nghìn dòng. Ở mức field-level, nếu cả local và remote đều sửa body khác nhau, ta đánh dấu conflict. Điều đó **an toàn nhưng thận trọng**; hai phía có thể chỉ sửa hai đoạn không liên quan.

### Khi nào có thể cân nhắc merge theo đoạn/dòng?

- Body dùng **một format có ranh giới ổn định** (các block có ID, ví dụ paragraph IDs).
- Có thuật toán three-way diff/merge được kiểm thử kỹ.
- Các thay đổi không chồng lấn theo cấu trúc được định nghĩa.
- Sau merge có validation và preview phù hợp.
- Không làm sai cú pháp định dạng như Markdown, checklist, bảng hoặc mention.

Ví dụ:

```text
Base:
  - Mua sữa
  - Thanh toán hóa đơn

Local:
  - Mua sữa và bánh
  - Thanh toán hóa đơn

Remote:
  - Mua sữa
  - Thanh toán hóa đơn điện

Kết quả có thể hợp lý:
  - Mua sữa và bánh
  - Thanh toán hóa đơn điện
```

Nhưng **không đơn thuần dùng `String.replace` hai phía**. Những thay đổi như di chuyển dòng, xóa đoạn, chèn cùng vị trí hoặc sửa cú pháp có thể làm kết quả bị hỏng ý nghĩa.

### Bản án kỹ thuật nên bảo thủ

Nếu không chắc hai thay đổi **không giao nhau và không mâu thuẫn ngữ nghĩa**, hãy gắn `NeedsChoice`. Một false-positive conflict khiến người dùng cần chọn là bất tiện; một false-negative auto-merge có thể **làm mất nội dung không thể khôi phục**.

## 26. Danh sách, nhãn và checkbox không giống một String

Giả sử ghi chú có `tags = {"work", "urgent"}`.

### Các thao tác độc lập

Base: `{"work"}`.

Local thêm `"urgent"`, remote thêm `"project"`. Một mô hình **set theo ID ổn định** có thể hợp nhất thành:

```text
{"work", "urgent", "project"}
```

Tuy nhiên cần hỏi:

- Thứ tự tag có quan trọng không?
- Tag là string hay thực thể có ID?
- “Đổi tên tag” được coi là remove+add hay thao tác riêng?
- Có quy tắc số lượng tag hoặc tag loại trừ nhau không?
- Có xóa đồng thời với sửa thuộc tính tag không?

### Đừng áp union cho mọi trường hợp

Nếu base có `{"work","urgent"}`, local **xóa urgent**, còn remote giữ unchanged, phép union đơn giản sẽ **đưa urgent trở lại** dù người dùng đã xóa.

Một mô hình hợp nhất đúng cần lưu **base + các thao tác add/remove** hoặc three-way merge theo phần tử, không chỉ `localTags union remoteTags`.

### Checklist có ID từng mục

Với checklist, mỗi item có thể có `itemId`, `text`, `isChecked` và thứ tự. Two-way merge toàn bộ danh sách rất dễ đánh dấu conflict không cần thiết hoặc mất một thao tác. Three-way merge theo **itemId** có thể xử lý mục độc lập, nhưng khi cả hai sửa text của cùng item hoặc một bên xóa item trong lúc bên kia sửa, vẫn phải giải quyết theo nghiệp vụ.

**Bài này dùng title/body/colorKey để thuật toán chính rõ ràng.** Danh sách có thứ tự và collaborative editing quy mô lớn là bài toán phức tạp hơn, có thể cần operation log/CRDT/OT được thiết kế riêng.

## 27. Xóa so với sửa: conflict ở cấp thực thể

Nếu local xóa note trong khi remote sửa title, không thể coi xóa là `title=""` và chạy mergeField thông thường. **Xóa là thay đổi trạng thái tồn tại của thực thể**.

### Ma trận ví dụ

| Base | Local | Remote | Xử lý |
| --- | --- | --- | --- |
| Note tồn tại | Note bị xóa | Remote vẫn base không đổi | Có thể gửi DELETE có điều kiện |
| Note tồn tại | Note bị xóa | Remote đã sửa | Cần người dùng chọn xóa hay giữ/sao chép |
| Note tồn tại | Local sửa body | Remote bị xóa | Cần quyết định khôi phục thành note mới hay chấp nhận xóa |
| Note tồn tại | Cả hai xóa | Server báo đã xóa phù hợp hợp đồng | Có thể coi là đã hội tụ sau khi xác minh |
| Note chưa có trên server | Hai phía tạo cùng ID khác nội dung | Tranh chấp tạo/idempotency | Không đè bằng last-write-wins |

### Tombstone

Ứng dụng ngoại tuyến thường dùng tombstone để ghi **ý định xóa** trong Room và outbox, thay vì hard-delete ngay rồi mất bằng chứng phải gửi DELETE. Khi phát hiện xung đột delete-vs-edit:

- Giữ snapshot local/remote cần thiết.
- Đánh dấu `NEEDS_USER_DECISION`.
- Không xóa ngay outbox/tombstone.
- Cho người dùng chọn và tạo một lệnh mới đúng ngữ nghĩa.
- Dùng version precondition để bảo đảm không xóa một bản remote vừa được sửa ngoài ý muốn.

## 28. Các trường phụ thuộc nhau phải được kiểm tra sau merge

Field-level merge giả định mỗi trường độc lập, nhưng điều này có thể sai.

Ví dụ ghi chú nhắc việc có:

```text
startTime = 09:00
endTime   = 10:00
```

Local sửa start thành 11:00; remote sửa end thành 10:30. Theo quy tắc field-level, mỗi trường chỉ bị một phía sửa nên auto-merge tạo:

```text
startTime = 11:00
endTime   = 10:30
```

Kết quả **sai quy tắc start <= end**.

Vì thế, ngoài `planNoteMerge` cần:

1. **Validation toàn bộ đối tượng sau merge**.
2. Quy tắc các field phải giải quyết cùng nhau (field group).
3. Nếu validation thất bại, tạo **domain conflict** hoặc yêu cầu người dùng sửa.
4. Không tự gửi một NoteContent mà server chắc chắn từ chối hoặc gây hỏng dữ liệu.

### Không dùng mỗi HTTP 422 làm kiểm tra duy nhất

Client nên phát hiện mâu thuẫn dễ kiểm trước khi gửi để người dùng hiểu lỗi. Server vẫn phải validate độc lập vì client không phải nguồn tin cậy về quy tắc nghiệp vụ và dữ liệu đồng thời.

## 29. Idempotency, thứ tự outbox và ETag cùng bảo vệ điều gì?

Ba cơ chế giải quyết **ba vấn đề khác nhau**:

| Cơ chế | Vấn đề chính |
| --- | --- |
| **Idempotency key / commandId** | Retry cùng thao tác không tạo tác dụng lặp không mong muốn |
| **Outbox + transaction** | Ý định chưa gửi không mất sau crash và các thay đổi local liên quan được ghi nhất quán |
| **ETag / If-Match / server CAS** | Không ghi đè khi remote version đã đổi |

Chỉ có idempotency **không ngăn lost update giữa hai thiết bị**. Chỉ có If-Match **không bảo đảm lưu ý định gửi sau khi app bị dừng**. Chỉ có outbox **không ngăn server chấp nhận một request stale**.

### Thứ tự command cùng note

Giả sử:

```text
cmd-1: sửa title ở local revision 4
cmd-2: sửa body ở local revision 5
```

Không được tự gửi cmd-2 dựa trên base cũ trong khi cmd-1 còn đang in-flight và rồi cho cmd-1 ghi đè lên nội dung mới. Tùy API, có thể:

- Chỉ cho một command active mỗi note.
- Gửi tuần tự theo local revision.
- Gộp các trạng thái chưa gửi vào một snapshot command mới trước khi claim, khi an toàn.
- Dùng ETag preconditions và rebase khi version thay đổi.

Các note khác có thể xử lý song song nếu độc lập, nhưng claim/lease vẫn cần chống hai worker cùng xử lý một command.

## 30. Retry khi xung đột khác retry khi mất mạng

| Trạng thái | Hành vi |
| --- | --- |
| `SocketTimeoutException` khi GET/PUT | Có thể retry với backoff nếu request an toàn và idempotency được thiết kế |
| DNS/mất kết nối | Giữ lệnh, thử lại khi điều kiện mạng phù hợp |
| HTTP 429/503 | Tôn trọng `Retry-After`/backoff, có giới hạn |
| HTTP 412 do ETag cũ | **Fetch remote → three-way merge**, không retry y nguyên vô hạn |
| HTTP 409 do version conflict theo API | Như trên sau khi xác định đúng nguyên nhân |
| `NeedsChoice` ở một field | **Dừng retry tự động note đó**, yêu cầu người dùng |
| HTTP 401/403 | Xử lý xác thực/quyền, không gọi đây là conflict nội dung |
| HTTP 422 | Validation, xem lại payload/field, không tự ghi đè |

### WorkManager và kết quả xử lý

Khi Worker trả `Result.retry()`, WorkManager sẽ lên lịch chạy lại theo chính sách. Nhưng **xung đột cần con người quyết định** không phải lỗi mạng transient; trả retry liên tục cho một command đã lưu `NEEDS_USER_DECISION` chỉ tốn pin, gây spam và có thể không bao giờ giải quyết được.

Nên để Worker xử lý những command khác rồi kết thúc lượt. Khi người dùng lưu quyết định, repository tạo command mới và scheduler có thể enqueue unique work để tiếp tục. Vẫn cần cơ chế quét outbox/recovery khi enqueue bị lỡ giữa commit và lịch chạy.

## 31. Không giữ transaction Room trong lúc GET/PUT

Không làm:

```kotlin
db.withTransaction {
    val local = noteDao.find(...)
    val remote = api.getNote(...) // Không nên
    val plan = planNoteMerge(...)
    noteDao.upsert(...)
}
```

Network call có thể chậm, timeout hoặc cần retry. Giữ transaction Room qua HTTP khiến tài nguyên database bị giữ lâu, không thể làm cho server và client trở thành một giao dịch nguyên tử.

### Thay bằng hai giai đoạn

**Giai đoạn A — đọc và tính toán ngoài transaction mạng:**

1. Claim command an toàn.
2. Đọc snapshot local/base đã xác định.
3. Gửi PUT; nhận 412.
4. Fetch remote với ETag.
5. Tính `NoteMergePlan` thuần Kotlin.

**Giai đoạn B — transaction cục bộ ngắn:**

1. Kiểm tra lại localRevision và claim.
2. Ghi nội dung merge **hoặc** conflict record.
3. Đổi trạng thái command/baseline liên quan.
4. Commit.
5. Scheduler đánh thức Worker khi có command mới.

**Điều quan trọng:** nếu dữ liệu thay đổi giữa A và B, giai đoạn B phải từ chối kế hoạch cũ và tính lại, không bỏ qua kiểm tra chỉ để giảm số truy vấn.

## 32. Tình huống server cập nhật tiếp khi người dùng đang chọn

Một xung đột được tạo khi remote ở ETag `"rev-9"`. Người dùng mở màn hình và mất vài phút để so sánh. Trong lúc đó, máy tính bảng gửi thay đổi mới, server lên `"rev-10"`.

Khi điện thoại đã lưu lựa chọn:

- Repository tạo command dựa trên rev-9 như kế hoạch cũ.
- Worker PUT với `If-Match: "rev-9"`.
- Server từ chối 412 vì rev-10 đang là bản hiện tại.
- App fetch remote rev-10 và lập kế hoạch mới.

### Có phải hỏi lại mọi field?

Không nhất thiết. Nếu khác biệt mới chỉ ở field chưa xung đột, có thể tự hợp nhất. Nhưng **không được coi lựa chọn của người dùng cho rev-9 là sự đồng ý ghi đè mọi thay đổi của rev-10**.

Phần đã giải quyết có thể được coi như **một local snapshot mới với baseline rev-9**, rồi merge ba phía với remote rev-10. Nếu có xung đột mới, hỏi lại **những phần thực sự cần quyết định**.

### Tránh vòng lặp vô hạn

Nếu có quá nhiều lần remote thay đổi liên tục, nên giới hạn số lần rebase tự động, đánh dấu cần chờ và cung cấp tùy chọn mở trình giải quyết sau. Không giữ người dùng trong spinner vô tận hay tự gửi PUT không điều kiện để “cho xong”.

## 33. Đồng bộ theo tài khoản: không ghép ghi chú của hai người

Với Room key `(accountId, noteId)`, hai tài khoản có thể cùng có `noteId = "n-42"`.

Không được merge:

```text
Local (acct_A, n-42)
Remote (acct_B, n-42)
```

dù title giống nhau. Đó **không phải hai version của cùng thực thể**.

### Quy tắc

- Command/outbox giữ `accountId` gốc.
- Baseline, local và remote phải thuộc cùng namespace tài khoản/tenant.
- Credential dùng khi GET/PUT phải phù hợp account của command.
- Khi logout A và login B, Worker không dùng token B để gửi command A.
- Conflict record của A không được hiển thị qua Flow của B.
- Navigation argument/deep link không tự cấp quyền xem nội dung.
- Server kiểm tra authorization trên từng request, không tin account ID do client tự gửi.

### Không tự đổi scope khi restore

Nếu người dùng import backup của tài khoản A trong phiên B, không tự gán note A sang B rồi chạy merge. Cần quy trình chuyển dữ liệu được phép, xác minh quyền và giải quyết collision riêng.

## 34. Quy tắc dữ liệu khi app bị hủy giữa lúc giải quyết xung đột

| Thời điểm app bị dừng | Dữ liệu vẫn phải còn | Phản ứng khi mở lại |
| --- | --- | --- |
| Trước khi lưu conflict record | Local note + outbox cũ | Worker/recovery tiếp tục phát hiện |
| Sau khi lưu `NEEDS_USER_DECISION` | Local + base + remote snapshot + conflict record | Mở danh sách “Cần giải quyết” |
| Khi người dùng đang nhập lựa chọn chưa lưu | Conflict record gốc; lựa chọn có thể mất nếu chưa persist | Khôi phục conflict, không tự đoán lựa chọn |
| Sau khi commit quyết định nhưng trước enqueue | Note + outbox mới | Recovery quét PENDING và lên lịch |
| Sau PUT server ACK nhưng trước Room ACK | Outbox chưa được đánh dấu xong | Reconcile/retry cùng command ID theo hợp đồng |
| Sau Room ACK | Baseline mới và syncStatus phù hợp | Hiển thị SYNCED nếu không có revision local mới |

**Bất biến:** trong mọi tình huống, không xóa local note hoặc thông tin cần thiết để tái tạo ý định người dùng chỉ vì một transaction/Worker chưa hoàn thành.

## 35. Kiểm thử thuật toán merge thuần Kotlin

Bảng test đầu tiên nên kiểm tra các tổ hợp `B/L/R`:

| Base | Local | Remote | Kỳ vọng |
| --- | --- | --- | --- |
| A | A | A | Auto A |
| A | B | A | Auto B |
| A | A | C | Auto C |
| A | B | B | Auto B |
| A | B | C | NeedsChoice(base=A,local=B,remote=C) |
| Chuỗi rỗng | “Mới” | Chuỗi rỗng | Auto “Mới” |
| “Cũ” | Chuỗi rỗng | “Đổi” | NeedsChoice; không coi rỗng là xóa note |
| Màu gray | blue | gray | Auto blue |

### Unit test cơ bản

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ThreeWayMergeTest {

    @Test
    fun independentFieldEditsAutoMerge() {
        val base = NoteContent(
            "Mua sữa", "Hai hộp", "gray"
        )
        val local = base.copy(
            title = "Mua sữa và bánh"
        )
        val remote = base.copy(
            body = "Ba hộp"
        )

        val plan = planNoteMerge(
            base, local, remote
        )

        assertEquals(
            NoteContent(
                "Mua sữa và bánh",
                "Ba hộp",
                "gray"
            ),
            plan.autoMergedOrNull()
        )
    }

    @Test
    fun sameFieldDifferentEditsNeedChoice() {
        val base = NoteContent(
            "Mua sữa", "Hai hộp", "gray"
        )
        val local = base.copy(
            title = "Mua sữa và bánh"
        )
        val remote = base.copy(
            title = "Mua sữa và trứng"
        )

        val plan = planNoteMerge(
            base, local, remote
        )

        assertTrue(plan.needsUserDecision)
        assertTrue(
            plan.title is FieldMerge.NeedsChoice
        )
        assertNull(plan.autoMergedOrNull())
    }

    @Test
    fun identicalConcurrentEditsConverge() {
        val merged = mergeField(
            base = "gray",
            local = "blue",
            remote = "blue"
        )

        assertEquals(
            FieldMerge.Merged("blue"),
            merged
        )
    }
}
```

Các test dùng phép so sánh của Kotlin data class. Không cần Android emulator vì `planNoteMerge` và `mergeField` là hàm Kotlin thuần.

### Test lựa chọn của người dùng

```kotlin
@Test
fun userCanCombineConflictingTextManually() {
    val base = NoteContent(
        "Mua sữa", "Hai hộp", "gray"
    )
    val local = base.copy(
        title = "Mua sữa và bánh"
    )
    val remote = base.copy(
        title = "Mua sữa và trứng"
    )

    val plan = planNoteMerge(
        base, local, remote
    )

    val resolved = resolveNoteMerge(
        plan,
        mapOf(
            NoteFieldKey.TITLE to
                UserFieldChoice.Manual(
                    "Mua sữa, bánh và trứng"
                )
        )
    )

    assertEquals(
        "Mua sữa, bánh và trứng",
        resolved?.title
    )
    assertEquals("Hai hộp", resolved?.body)
}
```

Bài tập mở rộng: kiểm tra `resolveNoteMerge` trả `null` nếu thiếu lựa chọn cho bất kỳ field conflict nào; những field auto-merged vẫn giữ đúng giá trị.

## 36. Kiểm thử Room transaction và revision race

Unit test thuật toán chưa chứng minh outbox không mất lệnh hoặc conflict được lưu khi ứng dụng bị hủy. Dùng Room in-memory hoặc database test thực cho tầng repository.

### Các tình huống tối thiểu

1. **Auto merge commit:** note được cập nhật; baseline/command cũ và command mới có trạng thái nhất quán.
2. **Conflict commit:** local note không bị ghi đè, conflict record tồn tại và command không còn retry mù.
3. **Insert command mới lỗi:** transaction rollback, note/baseline không được cập nhật một nửa.
4. **Local revision đổi sau GET remote:** transaction từ chối kế hoạch cũ.
5. **Claim token đổi:** Worker cũ không được supersede/ACK command do Worker mới nhận.
6. **App restart:** record `NEEDS_USER_DECISION` vẫn có đủ base/local/remote.
7. **Resolve xong nhưng enqueue lỗi:** outbox mới vẫn PENDING và recovery có thể quét.
8. **ACK command cũ sau khi note rev mới:** không đánh dấu note rev mới SYNCED.
9. **Đổi account:** không ghi conflict A vào note B dù noteId trùng.
10. **Migration:** dữ liệu note/outbox/conflict còn nguyên qua nâng cấp schema.

### Ví dụ SQL guard

```sql
UPDATE notes
SET syncStatus = 'SYNCED'
WHERE accountId = :accountId
  AND noteId = :noteId
  AND localRevision = :ackLocalRevision;
```

Nếu số row cập nhật bằng 0, không được kết luận toàn bộ note đã sync. Có thể command cũ đã được ACK nhưng note hiện tại có local revision mới. Command ACK và baseline cần được cập nhật nhất quán theo contract đã chọn.

### Test rollback bằng lỗi có chủ đích

Trong môi trường test, có thể làm insert outbox vi phạm primary key với `OnConflictStrategy.ABORT`. Khi thao tác nằm trong `RoomDatabase.withTransaction` và exception thoát khỏi block, các thay đổi note liên quan phải rollback. Không chỉ mock DAO rồi tuyên bố đã kiểm tra atomicity SQLite.

## 37. Test Retrofit/OkHttp bằng mock server

Dùng mock server (ví dụ OkHttp MockWebServer) để tái hiện thứ tự phản hồi:

```text
Client PUT If-Match "rev-8"
Server → 412

Client GET note
Server → 200, ETag "rev-9", body remote

Client phân loại:
  nếu merge tự động → chuẩn bị PUT If-Match "rev-9"
  nếu có conflict → lưu Room, không gửi PUT ngay

Giả lập server đổi tiếp:
Client PUT If-Match "rev-9"
Server → 412 (remote đã rev-10)
Client GET rev-10 và re-merge
```

### Các test cần có

| Kịch bản | Điều phải quan sát |
| --- | --- |
| PUT version cũ → 412 | Client không ghi đè server không điều kiện |
| GET remote có ETag mới | Base/local/remote được dùng đúng |
| GET remote có body invalid | Không xóa local và không gắn nhãn conflict nội dung giả |
| Cả hai sửa field khác nhau | Tạo auto-merge với ETag mới |
| Cả hai sửa cùng field khác nhau | Không tự gửi PUT; lưu conflict |
| HTTP 401/403 | Không hiển thị “chọn bản local” để vượt quyền |
| Timeout sau PUT | Retry/reconcile cùng command ID, không tạo lệnh ngẫu nhiên |
| Remote đổi giữa merge và PUT | 412 lần nữa, rebase có giới hạn |
| GET remote trả 404 | Phân biệt remote deletion với lỗi endpoint/permission theo API |
| HTTP 429/503 | Backoff và header Retry-After theo chính sách |

Không dùng server Internet công cộng làm unit test chính: test phải tái hiện status/body/ETag và thứ tự request có thể điều khiển được.

## 38. Test Compose cho người dùng chọn đúng phần

UI test nên xác nhận:

- Khi chỉ `title` conflict, màn hình chỉ bắt người dùng chọn title; body auto-merged vẫn được giữ.
- Khi có hai field conflict, nút **Lưu lựa chọn** bị vô hiệu hoặc báo thiếu cho đến khi cả hai được xử lý.
- Có tùy chọn **Giữ bản tôi sửa**, **Dùng bản máy chủ**, **Tự nhập**.
- Mỗi lựa chọn có trạng thái được đánh dấu, có accessible label rõ.
- Nếu người dùng chọn “Để sau”, conflict record vẫn còn.
- Sau lưu cục bộ, hiển thị **Đã lưu quyết định, chờ đồng bộ** chứ không báo server ACK.
- Nếu repository báo stale local revision, màn hình yêu cầu cập nhật kế hoạch, không xóa những lựa chọn trước đó một cách âm thầm.
- Đổi tài khoản khi dialog mở phải ẩn dữ liệu tài khoản cũ.
- Với body dài, màn hình hỗ trợ cuộn, font lớn, TalkBack và bàn phím ảo.
- Không hiển thị lỗi hệ thống/token hoặc nội dung nhạy cảm trong crash log khi test.

### Kiểm thử sau process death

1. Gây conflict bằng fake server.
2. Đợi Room commit `NEEDS_USER_DECISION`.
3. Đưa app ra nền và cho tiến trình kết thúc bằng kịch bản test.
4. Mở lại app, vào danh sách “Cần giải quyết”.
5. Mở note đúng account/noteId.
6. Kiểm tra ba snapshot và các field conflict như trước.
7. Chọn cách giải quyết, lưu.
8. Kiểm tra outbox command mới được commit và Worker chỉ gửi với phiên phù hợp.

`ActivityScenario.recreate()` chủ yếu kiểm tra Activity recreation, **không thay cho test process death hoặc mở DB file-backed sau cold start**.

## 39. Quan sát và chẩn đoán xung đột trong sản phẩm

Telemetry không nên ghi nội dung ghi chú, nhưng có thể ghi metadata đã được cho phép:

| Metric | Ý nghĩa |
| --- | --- |
| `merge_attempt_count` | Số lần lập kế hoạch merge |
| `auto_merge_count` | Số trường hợp được hợp nhất tự động |
| `user_decision_count` | Số trường hợp cần quyết định |
| `conflict_field_count` | Số field cần chọn trong một note |
| `etag_retry_count` | Số lượt rebase do server đổi version |
| `decision_age_ms` | Thời gian chờ người dùng quyết định |
| `sync_ack_latency_ms` | Thời gian từ commit local đến server ACK |
| `stale_local_plan_count` | Số kế hoạch bị từ chối vì localRevision đổi |
| `outbox_pending_count` | Số lệnh còn chờ |
| `conflict_reopen_count` | Số lần phải mở lại conflict vì remote đổi thêm |

**Không log** `title`, `body`, base/local/remote snapshots hoặc token xác thực. Ngay cả account ID hay note ID cũng có thể nhạy cảm, nên chỉ ghi khi cần và theo chính sách riêng tư/retention của sản phẩm.

### Khi tỷ lệ xung đột tăng

Không vội dùng last-write-wins để giảm số popup. Cần tìm nguyên nhân:

- Hai client đồng bộ quá thưa khiến diverge lâu.
- Baseline không được cập nhật đúng sau ACK.
- App gộp mọi nội dung dài vào một field.
- Worker gửi request stale dù đã có pending local revision mới.
- Xung đột giả do cách so sánh định dạng không ổn định.
- Một lệnh được retry với payload thay đổi nhưng giữ command ID cũ.

Chẩn đoán đúng nguyên nhân sẽ giảm xung đột mà không đánh đổi dữ liệu của người dùng.

## 40. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng timestamp mới nhất để ghi đè | Mất ý định bên còn lại | Three-way merge + server version |
| So local và remote mà không có base | Không biết phía nào thật sự sửa | Giữ baseline đã ACK |
| Cả hai sửa cùng giá trị nhưng vẫn báo conflict | UX thừa | Kiểm tra `L == R` trước |
| Cả hai sửa khác nhau nhưng tự lấy local | Mất remote | Tạo `NeedsChoice` |
| Auto-merge các trường phụ thuộc mà không validate | Tạo note không hợp lệ | Validate toàn bản/field group |
| Xem xóa note là body trống | Mất ngữ nghĩa DELETE | Tombstone + entity-level conflict |
| Luôn union tag set | Phục hồi tag người dùng đã xóa | Three-way theo phần tử/op log |
| Gán local vào baseline trước ACK | Không còn base đúng | Baseline chỉ theo server đã xác nhận |
| Gửi PUT không có If-Match | Lost update trên server | Optimistic concurrency |
| Dùng ETag cũ sau khi merge remote mới | Tiếp tục 412 hoặc ghi sai | If-Match remote version đã đọc |
| Dùng weak ETag tùy tiện với If-Match | Validator không phù hợp | Dùng cơ chế concurrency đúng HTTP/API |
| GET remote ở trong Room transaction | Giữ DB lock lâu | Network ngoài transaction |
| Worker ghi merge rev 5 đè rev 6 | Mất sửa đổi local mới | Guard `localRevision` trong transaction |
| Thay payload mới dưới command ID cũ | Phá hợp đồng idempotency | Lệnh logic mới có ID mới |
| Retry 409/412 y nguyên vô hạn | Không giải quyết version | Fetch, rebase hoặc hỏi người dùng |
| Xóa conflict ngay khi người dùng chọn | Mất dữ kiện nếu PUT lại bị 412 | Giữ dữ liệu đến ACK/reconcile |
| Dùng token B gửi command A | Rò rỉ xuyên tài khoản | Scope account xuyên outbox/Worker |
| Conflict của một note khóa toàn queue | Các note khác không sync | Tạm dừng riêng note đó |
| Lưu conflict trong ViewModel RAM | Mất sau process death | Room conflict record |
| Hiển thị “Đã đồng bộ” sau Room commit | Thông báo sai trạng thái | Chờ ACK server phù hợp revision |
| Chỉ test thuật toán, bỏ test transaction | Có thể mất outbox/conflict khi crash | Room tests + cold start |
| Tự động đè server sau quá nhiều lần 412 | Chuyển sự cố thành mất dữ liệu | Giới hạn retry, yêu cầu xử lý |
| Merge note IDs trùng của hai tài khoản | Vi phạm quyền riêng tư | Khóa (accountId,noteId) |

## 41. Quy trình triển khai theo từng bước

Một quy trình kỹ thuật đủ nhỏ để áp dụng cho dự án:

1. **Định nghĩa phạm vi:** loại note, account ID, version server và loại field có thể merge.
2. **Xác định baseline:** nơi lưu snapshot đã được server xác nhận trước local edit.
3. **Tách thuật toán thuần:** viết `mergeField` và `planNoteMerge`, kiểm thử đủ case.
4. **Định nghĩa kết quả:** `Merged` hay `NeedsChoice`, không trả một chuỗi “error” chung.
5. **Rà soát tính phụ thuộc:** nhóm các field không được merge độc lập; phân biệt deletion.
6. **Bổ sung Room schema:** notes, baselines, commands, conflicts hoặc mô hình tương đương.
7. **Migration:** giữ dữ liệu offline/outbox cũ, test từ schema đã phát hành.
8. **Server versioning:** dùng ETag/If-Match hoặc conditional update có semantics rõ.
9. **WorkManager pipeline:** claim → PUT → 412/409 → GET remote → merge → transaction.
10. **Guard revision/claim:** từ chối kế hoạch đã cũ.
11. **Compose resolution UI:** chỉ yêu cầu field thực sự conflict, cho phép thủ công/để sau.
12. **Lưu quyết định:** transaction note + command mới; network sau commit.
13. **ACK:** cập nhật baseline và syncStatus theo revision, không ảnh hưởng thay đổi mới hơn.
14. **Test:** thuật toán, SQL rollback, race, HTTP, process death, account isolation.
15. **Quan sát:** theo dõi số lần auto-merge, conflict, retry và thời gian chờ quyết định.

**Không cần triển khai CRDT phức tạp ngay từ đầu** nếu phạm vi ứng dụng chủ yếu là ghi chú có vài field. Three-way merge theo trường, version server và UI giải quyết xung đột là một thiết kế dễ kiểm thử hơn khi đáp ứng đúng yêu cầu sản phẩm.

## 42. Bài thực hành

### Bài 1 — Hợp nhất hai trường độc lập

Cho base:

```text
title = "Việc cần làm"
body  = "A, B"
color = "gray"
```

Local sửa `title = "Việc nhà"`; remote sửa `body = "A, B, C"`. Hãy lập bảng B/L/R và nội dung kết quả auto-merge. Có cần người dùng chọn không?

### Bài 2 — Hai phía cùng sửa giống nhau

Base có `color = "gray"`. Local và remote đều sửa thành `"yellow"`. Theo thứ tự điều kiện của `mergeField`, hàm trả gì? Vì sao không nên báo conflict?

### Bài 3 — Cần quyết định ở một trường

Base title `"Kế hoạch"`. Local title `"Kế hoạch nghỉ lễ"`, remote title `"Kế hoạch làm việc"`. Body chỉ remote sửa; color không đổi.

Hãy chỉ ra chính xác field nào cần chọn. Nếu người dùng chọn tiêu đề tự nhập `"Kế hoạch nghỉ lễ và làm việc"`, body cuối cùng lấy từ đâu?

### Bài 4 — Missing base

Một Worker chỉ giữ local NoteEntity và remote response, không có snapshot server trước khi local edit.

Giải thích vì sao nó không thể kết luận chắc local/remote khác nhau ở field nào là xung đột thực. Đề xuất schema hoặc cách giữ base phù hợp.

### Bài 5 — If-Match và ETag

Client có base ETag `"rev-8"`, server đã lên `"rev-9"`. Client PUT với `If-Match: "rev-8"` và server trả 412.

Mô tả đường xử lý đúng đến khi có lệnh merge mới. ETag của lệnh mới phải lấy từ đâu, và nếu server lên rev-10 trước lúc gửi thì sao?

### Bài 6 — Local revision thay đổi giữa GET và commit

Worker lập kế hoạch dựa trên note local revision 5. Trong khi nó fetch remote, người dùng sửa note lên revision 6.

Câu SQL điều kiện nào cần có? Khi update ảnh hưởng 0 row, Worker có được đánh dấu command là SYNCED không?

### Bài 7 — Retry và idempotency

Command `cmd-100` gửi PUT bị timeout, chưa biết server đã nhận hay chưa. Sau đó một lệnh merge mới được lập với payload khác và ETag khác.

Hai tình huống này dùng command ID cũ hay mới? Vì sao đổi payload nhưng giữ nguyên idempotency key có thể gây lỗi?

### Bài 8 — Xóa so với sửa

Base có một note. Local đặt tombstone DELETE, remote sửa body.

Có nên coi DELETE là chuỗi rỗng và chạy `mergeField`? Thiết kế cách lưu hai trạng thái và những lựa chọn người dùng cần có.

### Bài 9 — Hợp nhất có vẻ độc lập nhưng không hợp lệ

Base có `startTime=09:00`, `endTime=10:00`. Local đổi start thành 11:00, remote đổi end thành 10:30.

Three-way merge theo từng field trả gì? Vì sao kết quả vẫn không được gửi ngay? Đề xuất bước kiểm tra bổ sung.

### Bài 10 — Tag có thao tác xóa

Base tags = `{"work","urgent"}`; local xóa `urgent`; remote không sửa tags.

Vì sao `localTags union remoteTags` là thuật toán sai? Kết quả đúng theo three-way merge với base là gì?

### Bài 11 — Kiểm thử hàng đợi đồng bộ

Thiết kế ít nhất tám test gồm:

- Hai field được sửa độc lập.
- Hai phía cùng sửa thành một giá trị.
- Cùng field khác giá trị.
- HTTP 412 và fetch remote.
- Local revision đổi giữa fetch và commit.
- Outbox insert mới lỗi và transaction rollback.
- Người dùng chọn một field, app bị kill trước khi sync.
- Server đổi tiếp rev-9 → rev-10.
- Conflict của note A không chặn note B.
- Đổi account khi conflict screen đang mở.

Với mỗi test, nêu kết quả merge, trạng thái Room, quyết định Worker và điều UI hiển thị.

### Bài 12 — UX giải quyết xung đột

Thiết kế màn hình cho note có body đã auto-merge nhưng title cần chọn. Màn hình phải cho người dùng:

1. Xem bản gốc, local và remote của title.
2. Chọn giữ local, giữ remote hoặc tự nhập.
3. Không mất body đã auto-merge.
4. Lưu quyết định cục bộ khi offline.
5. Trở lại giải quyết sau khi app được mở lại.

Nêu một thông báo thành công đúng và một thông báo **không nên** dùng.

### Bài 13 — Đánh giá giới hạn của thuật toán

Ứng dụng có đoạn Markdown dài với checkbox, ảnh và bảng. Local sửa một dòng ở đầu, remote sửa một dòng ở cuối.

Có được tự động merge bằng `String.replace` không? Hãy đề xuất các điều kiện tối thiểu nếu muốn dùng thuật toán diff3 theo đoạn hoặc block ID.

### Tự đối chiếu

**Bài 1:** Auto title local, body remote, color base; không cần chọn nếu các trường độc lập và toàn bản hợp lệ.

**Bài 2:** `local == remote` nên trả `FieldMerge.Merged("yellow")`; hai phía hội tụ về cùng giá trị.

**Bài 3:** Chỉ title cần chọn. Body đã tự merge từ remote, color giữ nguyên. Người dùng nhập title mới thì phải giữ body đã merge, không lấy trọn note local.

**Bài 4:** Không có base không xác định được phía nào đã thay đổi so với điểm chung. Lưu baseline đã ACK riêng hoặc snapshot base trong command, gắn server ETag/version.

**Bài 5:** GET remote rev-9 và ETag, lập `planNoteMerge(base,local,remote)`. Nếu không conflict, lưu note + command mới dựa trên rev-9 trong transaction. Nếu rev-10 xuất hiện, PUT với If-Match rev-9 tiếp tục 412 và phải rebase.

**Bài 6:** `WHERE accountId=:accountId AND noteId=:noteId AND localRevision=5`. Update 0 row nghĩa là kế hoạch stale; không đánh dấu rev 6 SYNCED, cần tính lại từ local mới.

**Bài 7:** Timeout cùng request logic phải giữ `cmd-100` khi retry/reconcile. Lệnh merge mới nội dung/điều kiện khác phải có ID mới; dùng lại key cũ không phản ánh một request logic ổn định.

**Bài 8:** DELETE là thao tác cấp thực thể, không phải string rỗng. Giữ tombstone, local/remote snapshots và cho người dùng chọn chấp nhận xóa, giữ remote hoặc khôi phục thành bản mới theo chính sách.

**Bài 9:** Field-level auto tạo 11:00–10:30, vi phạm ràng buộc. Validation toàn đối tượng hoặc field group phải chuyển sang domain conflict/NeedsChoice trước khi gửi.

**Bài 10:** Union sẽ đem `urgent` trở lại, phá ý định xóa. Với base và remote không đổi, local xóa tag nên kết quả không có urgent.

**Bài 11:** Có thể dùng bảng ở mục 35–38. Mỗi test phải xác nhận **kết quả thuật toán + transaction Room + policy Worker + UI**, không chỉ mã lỗi HTTP.

**Bài 12:** Chỉ bắt chọn title; body giữ từ auto-merge; conflict record bền vững. Thông báo đúng: “Đã lưu lựa chọn trên thiết bị, chờ đồng bộ”. Không nói “Đã đồng bộ” khi chưa có server ACK.

**Bài 13:** Không tự dùng `String.replace` vì vị trí/thứ tự/Markdown structure có thể thay đổi. Cần format/block IDs ổn định, diff3 được kiểm thử, validation và preview, xử lý thao tác chèn/xóa/chuyển block; khi không chắc thì hỏi người dùng.

## 43. Ghi nhớ

**Hợp nhất an toàn dựa trên ba phiên bản: base, local và remote.** Với mỗi trường độc lập, nếu hai phía cùng giá trị thì dùng giá trị chung; nếu chỉ một phía sửa so với base thì dùng phía đó; nếu cả hai sửa **khác nhau** thì tạo `NeedsChoice` và để người dùng quyết định. **Không dùng timestamp hoặc last-write-wins** làm phương pháp mặc định cho nội dung có giá trị.

Trong ứng dụng **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, hãy giữ **baseline đã server ACK**, lưu local/outbox/conflict trong Room, dùng **ETag/If-Match** để bảo vệ cập nhật cạnh tranh và tạo lệnh mới sau khi hợp nhất. Worker chỉ retry tự động những lỗi phù hợp; khi có xung đột phải **lưu ba bản snapshot, tạm dừng riêng note và mở UI chọn đúng trường cần thiết**. Mọi quyết định được commit cục bộ trước khi gửi mạng; ACK sau cùng phải kiểm tra revision để không ghi đè sửa đổi mới hơn.

**Ưu tiên bảo toàn ý định người dùng hơn giảm số lần hiển thị xung đột.** Một bản merge có vẻ thuận tiện nhưng âm thầm mất dữ liệu nguy hiểm hơn một màn hình yêu cầu người dùng lựa chọn rõ ràng.
