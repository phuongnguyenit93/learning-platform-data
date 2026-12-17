# Giữ cả hai bản sửa khi R2 dựa trên phiên bản 4 nhưng máy chủ đã có phiên bản 5

Trong ứng dụng sổ tay Android, người dùng có thể chỉnh ghi chú **khi không có mạng**. Một máy tính bảng đã gửi bản sửa **R1** lên máy chủ và nâng ghi chú từ **phiên bản 4 lên 5**. Cùng lúc, điện thoại vẫn ở trạng thái offline: người dùng tạo bản sửa **R2** trên dữ liệu **phiên bản 4**, lưu thành công trong **Room** và đưa lệnh vào hàng đợi **WorkManager**. Khi điện thoại kết nối lại, máy chủ đã có phiên bản 5.

Nếu điện thoại gửi nguyên bản R2 và máy chủ ghi đè không kiểm tra, **R1 có thể mất**. Nếu ứng dụng chỉ nhận bản 5 và xóa lệnh R2, **R2 có thể mất**. Nếu Worker retry mãi một lệnh đã xung đột, ứng dụng không thể đồng bộ dù mạng ổn định.

**Bài học thuộc chương “Hoàn thiện sổ tay” của lộ trình ANDROID_APPLICATION_DEVELOPMENT**, ứng dụng xây dựng bằng **Kotlin và Jetpack Compose**, quản lý trạng thái với **ViewModel/StateFlow**, lưu trữ bằng **Room**, đồng bộ offline-first và xử lý tác vụ nền bằng **WorkManager**, có kiểm thử thiết bị và khả năng phát hành qua Google Play. Nội dung tập trung vào việc **giữ cả hai bản sửa của R1 và R2** khi gặp xung đột phiên bản — theo nghĩa bảo toàn dữ liệu, tạo bản hợp nhất an toàn khi có thể, và lưu hai nhánh riêng khi cần người dùng lựa chọn.

> **Quy ước và giới hạn:** R1/R2, note A/n-42, nội dung ghi chú, phiên bản 4/5/6 và các API endpoint đều là dữ liệu tình huống **giả định**, không phải quy ước bắt buộc của Room hoặc WorkManager. Server contract, database schema và các đoạn code được giải thích đầy đủ để người học hiểu, nhưng các lớp mẫu không tạo thành một dự án Android build được ngay nếu chưa bổ sung dependencies, DI, converters, API service và tests. Không dùng timestamp đơn lẻ làm cơ chế giải quyết xung đột.

## 1. Kết quả mong đợi của bài capstone

Sau bài, bạn có thể:

1. Phân biệt **server version** với **local edit revision** và ID của lệnh đồng bộ.
2. Diễn tả rõ **R1 tạo v5**, còn **R2 được tạo dựa trên v4**.
3. Chứng minh vì sao **last-write-wins mù quáng** làm mất bản sửa.
4. Dùng **optimistic concurrency** với version hoặc **ETag/If-Match** để chặn ghi đè sai.
5. Phân loại HTTP **200/201/204, 409, 412, 401/403, 404, 429, 5xx** đúng ngữ nghĩa.
6. Lưu bền **base snapshot v4**, **local R2**, **server snapshot v5**.
7. Phát hiện trường nào R1 và R2 thay đổi so với v4.
8. Dùng **three-way merge** để giữ cả hai sửa đổi **không trùng trường**.
9. Nhận biết hai bản cùng sửa một trường thì **không được tự chọn thắng**.
10. Cung cấp lựa chọn **giữ cả hai thành hai ghi chú**, không mất nội dung nào.
11. Biểu diễn conflict và quyết định của người dùng trong **Room** theo transaction.
12. Bảo đảm **note + outbox command** cùng commit trước khi UI thông báo “Đã lưu trên máy”.
13. Giữ **account scope A** xuyên suốt command, token, server resource và UI.
14. Chặn response cũ hoặc ACK trễ ghi đè bản nháp mới hơn.
15. Dùng WorkManager retry đúng với lỗi tạm thời; đưa xung đột nghiệp vụ sang `NEEDS_RESOLUTION`.
16. Dùng **idempotency key** để xử lý timeout sau khi server đã commit.
17. Thiết kế UI Compose so sánh hai/ba phiên và thông báo rõ ý nghĩa lưu cục bộ.
18. Bảo vệ dữ liệu khi process death, đăng xuất, chuyển tài khoản hoặc app update.
19. Kiểm tình huống nhiều thiết bị đồng thời, phiên bản server thay đổi lần nữa trước khi người dùng nhấn Merge.
20. Viết tests cho **no lost updates, no duplicate writes, no cross-account data leak** và quyết định release.

## 2. Một tình huống duy nhất, ba bản dữ liệu

**Tài khoản A**, ghi chú `n-42`; tất cả ví dụ ban đầu nói về cùng `(accountId=A, noteId=n-42)`.

| Bản | serverVersion được biết | Tiêu đề | Nội dung |
| --- | ---: | --- | --- |
| **Base B** | **4** | “Lịch cuối tuần” | “Mua cà phê; Gọi mẹ” |
| **R1 trên máy tính bảng** | đọc từ 4 rồi ghi thành **5** | **“Kế hoạch cuối tuần”** | “Mua cà phê; Gọi mẹ” |
| **R2 trên điện thoại offline** | **dựa trên 4**; chưa có version server mới | “Lịch cuối tuần” | **“Mua cà phê; Gọi mẹ; Mang áo mưa”** |

Giả định R1 chỉ đổi **tiêu đề**, R2 chỉ đổi **nội dung**. Đối với trường hợp này, một bản merge an toàn có thể là:

| Server version sau khi merge | Tiêu đề | Nội dung |
| --- | --- | --- |
| **6** *(nếu máy chủ chấp nhận cập nhật có điều kiện từ v5)* | “Kế hoạch cuối tuần” | “Mua cà phê; Gọi mẹ; Mang áo mưa” |

**Cả hai bản sửa được giữ lại**: tiêu đề của R1 và nội dung của R2. Máy chủ **không tự tạo version 6 chỉ vì app phát hiện conflict**; thiết bị phải gửi một lệnh giải quyết mới có **precondition server vẫn là v5**, và server phải chấp nhận.

## 3. Timeline phải được giữ đúng

```mermaid
sequenceDiagram
    participant Tablet as Tablet (R1)
    participant Server as Server
    participant Phone as Phone (R2)
    participant DB as Room on phone
    participant Worker as SyncWorker

    Server->>Tablet: GET note n-42, version 4
    Server->>Phone: GET note n-42, version 4
    Note over Phone: Goes offline
    Tablet->>Server: PUT R1, If-Match version 4
    Server-->>Tablet: 200 OK, version 5
    Phone->>DB: Save R2 and outbox command basedOnVersion=4
    DB-->>Phone: Local transaction committed
    Phone->>Phone: Show "Đã lưu trên máy"
    Note over Phone: Network returns
    Worker->>Server: PUT R2, expected version 4
    Server-->>Worker: 412 Precondition Failed, current version 5
    Worker->>Server: GET current version 5
    Server-->>Worker: Server snapshot v5
    Worker->>DB: Persist base v4 + R2 + server v5 as conflict evidence
    Phone->>Phone: Three-way merge or ask user
    Phone->>Server: PUT merged content, expected version 5
    Server-->>Phone: 200 OK, version 6
```

**Mốc bất biến:** R2 có `baseServerVersion=4` lúc được tạo. Sau khi phát hiện v5, không được sửa metadata lịch sử của R2 thành “R2 đã dựa trên v5”. Có thể tạo **lệnh giải quyết mới** dựa trên v5, nhưng phải giữ quan hệ nguồn gốc R2→B4 để kiểm toán và phục hồi.

## 4. Version là một thông tin về nhân quả, không phải thứ tự đồng hồ

Server version 4, 5, 6 tượng trưng cho thứ tự thay đổi được **máy chủ xác nhận** trên một note.

- `serverVersion=4`: snapshot mà R2 đã đọc trước khi chỉnh.
- `serverVersion=5`: snapshot mới hơn do R1 được server chấp nhận.
- `baseServerVersion=4` trên R2: tiền điều kiện mà R2 dự kiến.
- `localRevision=12` chẳng hạn: số lần sửa được xác nhận **trong Room trên điện thoại**, không phải server v12.
- `commandId=cmd-r2`: định danh idempotency của thao tác được queue, không phải noteId hay serverVersion.

### Vì sao không dùng đồng hồ?

Điện thoại offline có thể đặt sai giờ, hai thiết bị có lệch múi giờ, và thứ tự “edit at” không phản ánh thứ tự server commit. Một timestamp của R2 “muộn hơn” R1 **không cho phép ghi đè R1**.

**Server version/ETag là precondition chống lost update.** Timestamp có thể dùng để hiển thị lịch sử cho người dùng, không đủ để quyết định quyền thắng.

## 5. Bốn bất biến của việc “giữ cả hai”

1. **Không mất dữ liệu:** giữ được R1 đã lên server và R2 đã lưu cục bộ.
2. **Không ghi đè mù:** R2 dựa trên v4 không tự thay thế v5.
3. **Không giả đồng bộ:** UI chỉ ghi `Synced` khi server ACK đúng phiên bản/nội dung hoặc lệnh đã được đối chiếu.
4. **Không dùng sai tài khoản:** command A/n-42 không được xử lý bằng token B sau khi đăng xuất A.

### Một bất biến mở rộng

**Sửa đổi người dùng tạo trong lúc conflict đang mở (R3)** cũng phải được giữ. Khi user đang xem màn merge, một Worker/thiết bị khác có thể thay đổi dữ liệu. Không được commit quyết định dựa trên snapshot đã cũ mà ghi đè R3 hoặc server v6.

## 6. Mất bản sửa thường xảy ra theo hai hướng

**Hướng thứ nhất — R1 mất trên server:**

```text
Server v5 = title(R1), body(base)
R2 payload = title(base), body(R2)
Server accepts unconditional PUT R2
→ Server v6 = title(base), body(R2)
→ R1's title disappears.
```

**Hướng thứ hai — R2 mất trên máy:**

```text
R2 saved locally with PENDING command.
Sync receives server v5.
Repository replaces entire Room row with v5.
Deletes pending R2 command as "already synchronized".
→ Local body(R2) disappears.
```

Đây là **lost update**. Cả hai đều có thể khiến màn hình trông “đã đồng bộ” dù nội dung người dùng biến mất.

## 7. Xung đột là điều kiện nghiệp vụ, không phải lỗi mạng

Xung đột phiên bản nghĩa là:

```text
expectedVersion (R2) = 4
currentServerVersion = 5
expectedVersion != currentServerVersion
```

Đó là kết quả hợp lệ của **optimistic concurrency**. Không phải exception bất thường cần retry vô hạn.

So với:

- Mạng mất: chưa biết server có nhận thao tác chưa.
- HTTP 429/503: server tạm chưa xử lý, có thể retry/backoff.
- HTTP 401: credential hết hạn/sai account, cần xử lý auth.
- HTTP 403: không có quyền, không thể “giải quyết conflict” để vượt quyền.
- HTTP 412: tiền điều kiện `If-Match` không thỏa, cần đọc bản mới và xử lý.
- HTTP 409: server có thể dùng mã conflict ở business API, phụ thuộc hợp đồng.

**Không phải mọi 409 là version conflict** và không phải mọi 412 đều có nội dung server version 5 sẵn trong body. Client phải hiểu hợp đồng API đang dùng.

## 8. Optimistic concurrency control (OCC)

OCC cho phép nhiều client đọc và sửa mà không khóa server dài hạn:

```text
1. Client reads note version 4.
2. Client edits offline.
3. Client sends update if current server version still 4.
4. Server checks precondition atomically.
5a. If still 4 → commit update and advance version.
5b. If now 5 → reject without changing server.
```

Điểm quan trọng nhất là **bước kiểm phiên bản và ghi phải nguyên tử ở máy chủ**. Không được làm “GET kiểm version rồi PUT vô điều kiện” vì một client khác có thể cập nhật giữa hai request.

### Gợi ý server transaction

```sql
UPDATE notes
SET title = :title,
    body = :body,
    version = version + 1
WHERE account_id = :accountId
  AND note_id = :noteId
  AND version = :expectedVersion;
```

Nếu `rowsUpdated=0`, server cần phân biệt “không tìm thấy/không có quyền” và “version mismatch” theo policy. Phải kiểm quyền trước/đồng thời truy cập dữ liệu; **không tiết lộ note người khác** qua thông tin conflict.

## 9. Version number và ETag/If-Match là hai cách biểu đạt

Hai hợp đồng thường gặp:

**Custom numeric version:**

```http
PUT /api/v1/accounts/A/notes/n-42
Content-Type: application/json
Idempotency-Key: cmd-r2

{
  "expectedVersion": 4,
  "title": "Lịch cuối tuần",
  "body": "Mua cà phê; Gọi mẹ; Mang áo mưa"
}
```

**HTTP conditional request (ETag):**

```http
PUT /api/v1/accounts/A/notes/n-42
If-Match: "v4-opaque-etag"
Idempotency-Key: cmd-r2
Content-Type: application/json

{"title":"Lịch cuối tuần","body":"Mua cà phê; Gọi mẹ; Mang áo mưa"}
```

Giá trị `"v4-opaque-etag"` chỉ là ví dụ **ETag strong**. **Không coi ETag là numeric version hoặc tự dựng từ số 4 trong production**; dùng chính xác giá trị `ETag` server trả.

Khi server ETag hiện tại khác, server có thể trả `412 Precondition Failed`. Nếu API tự định nghĩa `expectedVersion`, nó có thể trả `409 Conflict`, phải tuân thủ contract.

Nguồn tham khảo: [MDN — If-Match](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/If-Match), [MDN — 412 Precondition Failed](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/412).

## 10. 412/409 không phải lời mời gửi lại cùng body vô điều kiện

Một phản ứng sai:

```kotlin
// SAI: mất R1 nếu server cho PUT không điều kiện.
if (response.code() == 412) {
    api.putNoteWithoutPrecondition(localR2)
}
```

Một phản ứng đúng:

1. Giữ R2 và base v4.
2. Đọc snapshot/ETag server v5.
3. Xác minh **cùng account/note** và quyền truy cập.
4. So sánh ba bản (base, local, server).
5. Nếu không xung đột trường, tạo **merged candidate**.
6. Gửi request **mới** với `If-Match`/`expectedVersion=5`.
7. Nếu server đã lên v6 trước khi gửi, **lặp lại quy trình đọc–so–giải quyết**, không xóa bất kỳ nhánh nào.
8. Nếu xung đột cùng trường, lưu trạng thái chờ người dùng, không đánh dấu đã sync.

## 11. Vì sao cần đủ ba bản B, L, S?

Ba input của phép merge:

| Ký hiệu | Diễn giải | Được lưu ở đâu? |
| --- | --- | --- |
| **B** | Base v4 mà R2 đã xem | Snapshot/historical base trong Room |
| **L** | Local R2 đã sửa dựa trên B | Local revision/outbox payload |
| **S** | Server v5 sau khi R1 commit | GET server, lưu snapshot conflict |

Nếu chỉ giữ L và S, bạn không biết trường nào đã thay đổi so với B.

### Ví dụ

```text
L.title = "Lịch cuối tuần"
S.title = "Kế hoạch cuối tuần"
```

Nếu không biết B.title là gì, không thể xác định L **không sửa title** (chỉ giữ title cũ) hay L cố ý **đổi title về “Lịch cuối tuần”**. Việc xác định ý định thay đổi là lý do nền tảng của three-way merge.

## 12. Three-way merge: quy tắc cho một trường

Với mỗi trường `field`:

| Local (L) so với Base (B) | Server (S) so với Base (B) | Kết quả |
| --- | --- | --- |
| L == B | S == B | Giữ B |
| L == B | S != B | Giữ S (chỉ server sửa) |
| L != B | S == B | Giữ L (chỉ local sửa) |
| L != B | S != B và L == S | Giữ giá trị chung |
| L != B | S != B và L != S | **Xung đột cần xử lý** |

### Đừng nhầm “L khác S” là đủ để báo conflict

Ví dụ L giữ title cũ, S đổi title thì L != S nhưng **local không đổi title**. Có thể nhận title S và body L an toàn.

### Đừng nhầm “sửa ở hai thời điểm khác nhau” là an toàn

Nếu cả R1 và R2 cùng sửa body, timestamp mới hơn không chứng minh câu nào nên thắng. Phải có policy merge nội dung đáng tin hoặc đưa người dùng lựa chọn.

## 13. Thực hiện merge an toàn cho tình huống B4/R1/R2

```text
B4:
  title = Lịch cuối tuần
  body  = Mua cà phê; Gọi mẹ

S5 (from R1):
  title = Kế hoạch cuối tuần      [CHANGED]
  body  = Mua cà phê; Gọi mẹ     [UNCHANGED]

L/R2 (based on B4):
  title = Lịch cuối tuần         [UNCHANGED]
  body  = Mua cà phê; Gọi mẹ; Mang áo mưa [CHANGED]
```

Kết quả trường:

- `title`: L==B, S!=B ⇒ lấy title của S5.
- `body`: S==B, L!=B ⇒ lấy body của L/R2.
- `tags` nếu cả hai không sửa ⇒ giữ B hoặc bản snapshot tương đương.
- `serverVersion` của candidate **chưa là 6**. Đó là nội dung **chuẩn bị** gửi dựa trên S5.

Nếu server chấp nhận CAS với expected 5, server tạo v6. Nếu server từ chối vì đã có v6, thực hiện đối chiếu lần nữa.

## 14. Code thuần Kotlin cho merge một trường

```kotlin
sealed interface FieldMerge<out T> {
    data class Value<T>(val value: T) : FieldMerge<T>
    data class Conflict<T>(
        val base: T,
        val local: T,
        val server: T
    ) : FieldMerge<T>
}

fun <T> mergeField(
    base: T,
    local: T,
    server: T
): FieldMerge<T> = when {
    local == base -> FieldMerge.Value(server)
    server == base -> FieldMerge.Value(local)
    local == server -> FieldMerge.Value(local)
    else -> FieldMerge.Conflict(base, local, server)
}
```

### Đặc điểm quan trọng

- Hàm **pure**; không có network/Room, dễ unit test.
- Không có ngầm định “local thắng” hoặc “server thắng”.
- `==` là equality theo model. Nếu model mutable hoặc so sánh sai, merge có thể sai; ưu tiên **immutable value objects**.
- Không tự hiểu JSON order, CRDT, lịch sử thao tác hoặc cấu trúc Rich Text.
- Với trường `Boolean archived` hay attachments, cần policy domain riêng vì cập nhật/vô hiệu hóa cũng có ý nghĩa nghiệp vụ.

## 15. Merge model note với kết quả có thể kiểm

```kotlin
data class NoteValue(
    val title: String,
    val body: String,
    val archived: Boolean
)

data class NoteMergeView(
    val title: FieldMerge<String>,
    val body: FieldMerge<String>,
    val archived: FieldMerge<Boolean>
) {
    val hasConflicts: Boolean
        get() = listOf(title, body, archived).any {
            it is FieldMerge.Conflict<*>
        }
}

fun threeWay(
    base: NoteValue,
    local: NoteValue,
    server: NoteValue
): NoteMergeView = NoteMergeView(
    title = mergeField(base.title, local.title, server.title),
    body = mergeField(base.body, local.body, server.body),
    archived = mergeField(
        base.archived, local.archived, server.archived
    )
)
```

Một bước sau kiểm `!hasConflicts` mới dùng các `FieldMerge.Value` để dựng candidate. **Không cast liều** khi có `Conflict`; UI phải nhận thông tin trường bất đồng và cho lựa chọn.

### Scope

Ví dụ có ba field đơn giản. Trong app thật, cần chính sách cho tags, attachments, delete, lịch sửa, rich text, access control. Không tự dùng `data class equals` cho một JSON blob lớn rồi tin rằng tất cả fields đã merge an toàn.

## 16. Khi cả hai cùng sửa body, “giữ cả hai” nghĩa là gì?

Giả sử:

```text
B4.body = "Mua cà phê; Gọi mẹ"
S5.body = "Mua cà phê; Gọi mẹ; Đặt vé tàu"      // R1
L.body  = "Mua cà phê; Gọi mẹ; Mang áo mưa"      // R2
```

Cả R1 và R2 đều sửa cùng `body`. Phép merge theo whole-field ở mục 14 trả **Conflict**.

### Ba lựa chọn nghiệp vụ hợp lệ

1. **Người dùng tự hợp nhất body**, xem cả hai nội dung và bấm lưu.
2. **Giữ cả hai thành hai ghi chú riêng**: giữ canonical server note và tạo local copy/fork riêng cho R2.
3. **Đưa nội dung vào history/variant review** và tiếp tục tạm offline cho đến khi người dùng quyết.

Tuyệt đối không silently chọn R2 vì sửa “sau” hoặc chọn S5 vì “server đúng” rồi xóa R2. Một trình merge văn bản từng dòng có thể giúp nhưng cần xử lý thay đổi cùng vị trí, dấu tiếng Việt, thứ tự mục và ý định người dùng.

## 17. “Giữ cả hai bản” có hai kết quả UI khác nhau

| Loại conflict | Phương án khả thi | Dữ liệu cuối |
| --- | --- | --- |
| R1 title, R2 body | Three-way merge và CAS | **Một note v6** chứa cả title R1 và body R2 |
| R1 body, R2 body khác nhau | Manual merge | **Một note v6+** theo quyết định người dùng |
| R1 body, R2 body khác nhau | Keep both as copy | **Server note** + **bản sao R2 có ID mới** |
| Server deleted, R2 edited | Restore as copy hoặc user quyết | **Tombstone vẫn đúng** + bản mới nếu được phép |
| Account/permission mismatch | Không merge | **Giữ local data**, chặn sync trái phép, yêu cầu xử lý auth |

**Nói “giữ cả hai” không nhất thiết có nghĩa tạo hai note cho mọi xung đột.** Khi hai thay đổi độc lập có thể hòa giải thành một note, merge giúp giữ một identity. Khi thay đổi cùng trường mang ý nghĩa khác nhau, bản sao riêng thường minh bạch hơn ép chọn một bên.

## 18. Bốn trạng thái cần hiển thị rõ với người dùng

- **Đã lưu trên máy:** Room transaction đã commit local note + outbox.
- **Đang đồng bộ:** Worker được schedule/đang xử lý, chưa có xác nhận server.
- **Có xung đột — cần xem lại:** R2 được giữ; server có bản mới hơn.
- **Đã đồng bộ:** server xác nhận đúng nội dung/revision, local state đã reconcile an toàn.

### Không dùng một boolean `isSynced` cho mọi trạng thái

`isSynced=false` không nói được đang mất mạng, bị 401, conflict hay backend lỗi 503. Nên dùng trạng thái tường minh `LOCAL_PENDING / RETRYING / NEEDS_RESOLUTION / AUTH_REQUIRED / SYNCED` với source-of-truth trong Room.

### Cam kết UX

Không hiển thị “Đã đồng bộ” ngay sau `enqueueUniqueWork`. WorkManager schedule được job **không có nghĩa server nhận R2**.

## 19. Thiết kế dữ liệu: note, outbox, base snapshot và conflict

Một phương án dữ liệu tối thiểu gồm **bốn loại bản ghi**:

```mermaid
flowchart LR
    NOTE["Room NoteEntity<br/>current local projection"] --> OUT["OutboxCommand<br/>R2 immutable request"]
    OUT --> BASE["BaseSnapshot<br/>server v4"]
    OUT --> CON["ConflictRecord<br/>base v4 + local R2 + server v5"]
    CON --> RES["ResolutionCommand<br/>new expected v5"]
    RES --> API["Server CAS and idempotency"]
    API --> NOTE
```

| Bảng | Bản ghi gì? | Tại sao cần? |
| --- | --- | --- |
| `notes` | Giá trị hiển thị cục bộ, edit revision, confirmed server version | UI đọc offline |
| `note_bases` | Snapshot đầy đủ của phiên bản **B4** | So local/server với base đã chỉnh |
| `outbox_commands` | R2: commandId, accountId, noteId, basedOnVersion, payload/revision, status | Retry, idempotency, không mất thao tác |
| `note_conflicts` | Server S5, base B4 và local R2/command liên quan, loại xung đột | Khôi phục UI giải quyết kể cả process death |

### Quy tắc lưu

- Mọi khóa chính liên quan ghi chú phải có **`accountId`**.
- Bảng outbox không thay server version “dựa trên 4” thành “dựa trên 5” sau lỗi.
- Mỗi bản sửa local đang chờ có payload **bất biến** hoặc được version hóa; không sửa lén nội dung đã gửi mà vẫn dùng lại `commandId`.
- Không lưu token/credential trong command.
- Base snapshot phải được giữ đến khi không còn thao tác nào phụ thuộc vào nó.

## 20. Room `NoteEntity`: local revision khác server revision

Một model ví dụ, lược bỏ converters/indexes:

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
    val archived: Boolean,
    // Server version confirmed by the last matching ACK/pull:
    val confirmedServerVersion: Long,
    // Local monotonic sequence; independent of server version:
    val localRevision: Long,
    val syncState: String
)
```

### Ví dụ giá trị

```text
accountId=A, noteId=n-42
confirmedServerVersion=4
localRevision=12
syncState=LOCAL_PENDING
title="Lịch cuối tuần"
body="Mua cà phê; Gọi mẹ; Mang áo mưa"
```

Không dùng `confirmedServerVersion=5` chỉ vì một GET báo server đang ở v5: bản local chưa được **server ACK**. Nếu muốn lưu “latest remote known”, thêm field riêng hoặc `note_conflicts.serverVersion` để không trộn với “revision đã được đồng bộ”.

### Điều quan trọng

`confirmedServerVersion=4` là phiên cuối mà local note trước khi sửa được xác nhận. `basedOnServerVersion=4` của R2 là tiền điều kiện riêng. Sau sync/pull, chúng có thể lệch trong lúc có pending changes, nên không suy luận hai giá trị luôn bằng nhau.

## 21. Room `OutboxCommandEntity`: ghi lại R2 bất biến

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "outbox_commands",
    primaryKeys = ["accountId", "commandId"],
    indices = [
        Index(value = ["accountId", "noteId"]),
        Index(value = ["accountId", "status"])
    ]
)
data class OutboxCommandEntity(
    val accountId: String,
    val commandId: String,
    val noteId: String,
    val basedOnServerVersion: Long,
    val sourceLocalRevision: Long,
    val payloadJson: String,
    val status: String, // PENDING, IN_FLIGHT, CONFLICT, ACKED...
    val createdAtMillis: Long,
    val attempt: Int
)
```

**Payload JSON minh họa** phải chứa **các trường đã chỉnh hoặc snapshot R2 đầy đủ theo server contract**, với schemaVersion. Nếu dùng full-state PUT, three-way merge phải tránh ghi đè trường thay đổi từ server; nếu dùng field-level PATCH, cần định nghĩa rõ semantics cho xóa/đổi thứ tự.

### Phân biệt

- `commandId` là unique trên phạm vi account; server phải hiểu idempotency scope.
- `noteId` là identity của note, không thay bằng title (có thể trùng).
- `sourceLocalRevision` giúp nhận diện nếu user đã sửa tiếp sau khi R2 được queue.
- `attempt` chỉ phục vụ scheduling/observability, không được dùng quyết định “lệnh mới hơn là thắng”.
- `createdAtMillis` giúp hiển thị thời gian theo UI, không dùng làm concurrency guard.

## 22. Giữ snapshot B4 để ba bên có chung điểm gốc

```kotlin
@Entity(
    tableName = "note_bases",
    primaryKeys = ["accountId", "noteId", "serverVersion"]
)
data class BaseSnapshotEntity(
    val accountId: String,
    val noteId: String,
    val serverVersion: Long,
    val payloadJson: String,
    val checksum: String
)
```

### Khi nào tạo B4?

Khi lần đầu lưu note local dựa trên server v4, **trước khi sửa projection**, giữ một snapshot v4 có thể dùng để đối chiếu. Tốt nhất snapshot được lưu khi pull server v4 rồi liên kết bất biến vào command R2 trong cùng transaction cần thiết.

### Dữ liệu cần đảm bảo

- Snapshot có `accountId/noteId/version` đúng.
- Bao gồm những fields cần so (title/body/archived/tags...).
- Không dùng canonical JSON checksum làm semantic merge trừ khi normalization được định nghĩa.
- Nếu nhiều command cùng dựa trên v4, snapshot được giữ tới khi chúng đều resolved/ACKed.
- Cleanup chỉ sau khi refcount/trạng thái các commands phù hợp, không xóa vì “bản v4 quá cũ” khi còn R2 chờ.

## 23. Lưu conflict đủ dữ liệu để hồi phục

```kotlin
@Entity(
    tableName = "note_conflicts",
    primaryKeys = ["accountId", "commandId"]
)
data class NoteConflictEntity(
    val accountId: String,
    val commandId: String,
    val noteId: String,
    val baseServerVersion: Long,
    val serverVersionSeen: Long,
    val baseJson: String,
    val localJson: String,
    val serverJson: String,
    val serverEtag: String?,
    val resolutionState: String, // OPEN / RESOLVING / RESOLVED
    val detectedAtMillis: Long
)
```

Ba payloads có thể chứa nội dung ghi chú nhạy cảm, vì vậy:

- Dùng chính sách lưu trữ cục bộ/backup tương ứng; Room mặc định không tự mã hóa toàn bộ database.
- Không đưa chúng vào analytics/logs/bugreport dưới dạng raw.
- Không trộn tài khoản A/B trong query, UI, backup hoặc dữ liệu chia sẻ.
- Nếu đồng bộ file đính kèm, snapshot cần xác định **tham chiếu đến attachment còn tồn tại**.
- Xóa record khi giải quyết phải theo transaction có proof of ACK hoặc lưu lịch sử tối thiểu theo retention policy.

### Invariant sau khi nhận 412

```text
ConflictRecord for A/cmd-r2 exists with:
  B4 = original server snapshot
  L  = R2 immutable edit
  S5 = latest server snapshot fetched
Outbox A/cmd-r2 status = CONFLICT
Note local projection still contains R2 (or explicit draft variant)
No data is silently discarded.
```

## 24. Lưu edit R2 và outbox trong cùng Room transaction

Mẫu DAO transaction (bổ sung methods/entities theo dự án):

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction

@Dao
abstract class NoteWriteDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :accountId AND noteId = :noteId"
    )
    protected abstract suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    protected abstract suspend fun upsertNote(
        note: NoteEntity
    )

    @Insert(onConflict = OnConflictStrategy.ABORT)
    protected abstract suspend fun insertCommand(
        command: OutboxCommandEntity
    )

    @Transaction
    open suspend fun saveLocalEdit(
        accountId: String,
        noteId: String,
        nextTitle: String,
        nextBody: String,
        commandId: String,
        payloadJson: String
    ) {
        val current = requireNotNull(find(accountId, noteId))
        val nextLocal = current.localRevision + 1L

        upsertNote(
            current.copy(
                title = nextTitle,
                body = nextBody,
                localRevision = nextLocal,
                syncState = "LOCAL_PENDING"
            )
        )

        insertCommand(
            OutboxCommandEntity(
                accountId = accountId,
                commandId = commandId,
                noteId = noteId,
                basedOnServerVersion =
                    current.confirmedServerVersion,
                sourceLocalRevision = nextLocal,
                payloadJson = payloadJson,
                status = "PENDING",
                createdAtMillis = System.currentTimeMillis(),
                attempt = 0
            )
        )
    }
}
```

### Cảnh báo để dùng đúng

- Đây là ví dụ tối giản; trong production phải kiểm `accountId` từ authenticated session, chỉnh `archived`, validate payload và tạo/lưu **BaseSnapshot B4** trước khi local projection thay đổi.
- `upsertNote` dùng `REPLACE` được minh họa cho code ngắn; khi có foreign keys/triggers, `REPLACE` có semantics delete+insert và có thể không phù hợp. Dùng `@Upsert` hoặc `UPDATE` có điều kiện theo schema.
- Nếu note đã có **pending commands R1/R2** trước đó, không mặc định lệnh mới đều dựa trên `confirmedServerVersion` mà có thể gửi độc lập; cần quản lý dependency ordering/coalescing.
- `commandId` phải unique và được tạo ngoài khi người dùng khởi tạo một thao tác logic; retry không tạo ID mới.
- Nhiều thao tác ghi đồng thời cần mutex/DB transaction constraints và revision check để không làm mất edit giữa editor và Worker.
- `@Transaction` đảm bảo cả ghi note và outbox hoặc commit, hoặc rollback; nó không đảm bảo server đã chấp nhận.

## 25. Vì sao không nên ghi note trước rồi queue sau?

Anti-pattern:

```kotlin
room.noteDao().update(localR2)   // First commit.
workManager.enqueue(syncWork)    // Separate operation.
```

Nếu process chết giữa hai thao tác hoặc WorkManager không được enqueue do exception, note có thể đang ở local nhưng **không có outbox** để sau này đồng bộ.

### Mẫu đúng

```text
BEGIN Room transaction
  save Note local R2
  persist OutboxCommand cmd-r2
  persist Base B4 if first pending command
COMMIT
schedule / wake WorkManager
```

Nếu schedule Worker thất bại sau DB commit, app cần có đường **reconcile/scheduler** quét outbox pending khi khởi động/khi network thay đổi để tạo lại work. **DB outbox là nguồn sự thật về lệnh chưa gửi**, không phải một WorkManager request đơn lẻ.

## 26. Khi nhận 412, ghi conflict theo transaction

Sau phản hồi 412 và GET server v5, xử lý một transaction:

```text
Read cmd-r2 from Room:
  accountId A, noteId n-42, basedOn=4
Read base B4 and local R2 by immutable payload.
Verify server snapshot belongs to A/n-42 and is v5.
Check cmd-r2 still eligible/unchanged by id+status.
Insert NoteConflict(B4, R2, S5).
Set cmd-r2 status = CONFLICT.
Keep Note local projection unchanged if newer edits exist.
Commit.
```

### Tại sao kiểm lại trạng thái lệnh?

Trong lúc GET v5:

- UI có thể tạo R3 với localRevision mới.
- Một Worker khác có thể đã ACK/resolve command.
- Người dùng có thể đăng xuất.
- Process có thể chết và WorkManager restart.
- Server có thể đã trả response cũ sau retry song song.

Transaction cần **conditional update** theo `accountId, commandId, status, sourceLocalRevision` hoặc trạng thái claim/lease phù hợp; không cho response muộn xóa conflict/lệnh đã được giải quyết.

## 27. GET server snapshot v5 là bước riêng, không sửa note local ngay

Khi nhận 412, client có thể:

```http
GET /api/v1/accounts/A/notes/n-42
Authorization: Bearer <A-scoped-token>
```

Phản hồi giả định:

```http
HTTP/1.1 200 OK
ETag: "v5-opaque-etag"
Content-Type: application/json

{
  "accountId": "A",
  "noteId": "n-42",
  "version": 5,
  "title": "Kế hoạch cuối tuần",
  "body": "Mua cà phê; Gọi mẹ"
}
```

**GET không đủ để chứng minh server sẽ mãi ở v5.** Nó chỉ cung cấp snapshot tại thời điểm response. Hãy giữ ETag/version để gửi request CAS mới; server chịu trách nhiệm kiểm atomically trước commit.

### Không làm

- `noteDao.upsert(serverV5)` vô điều kiện nếu local R2 đang pending.
- `outboxDao.deleteAllForNote(n-42)` sau GET.
- Log HTTP response chứa note body hoặc bearer token.
- Fetch note bằng token B khi command thuộc A.

## 28. Hợp đồng server: xử lý version và idempotency trong cùng transaction

Giả định request:

```http
PUT /api/v1/accounts/A/notes/n-42
If-Match: "v5-opaque-etag"
Idempotency-Key: resolution-cmd-008
Content-Type: application/json

{
  "title": "Kế hoạch cuối tuần",
  "body": "Mua cà phê; Gọi mẹ; Mang áo mưa"
}
```

Server nên:

1. Xác thực principal và quyền truy cập `A/n-42`.
2. Tìm idempotency record theo **account/principal + operationId + payload fingerprint**.
3. Nếu request đã xử lý thành công trước đó, trả **cùng outcome** theo chính sách, không tạo lần ghi mới.
4. Nếu là request mới, kiểm `If-Match` phiên bản/ETag **nguyên tử** với cập nhật.
5. Nếu ETag không khớp, trả 412 mà **không ghi đè**.
6. Nếu khớp, ghi nội dung, tăng version (trong kịch bản này 5→6) và lưu kết quả idempotency atomically.
7. Trả version/ETag mới và dữ liệu canonical cần thiết.

### Vì sao thứ tự “idempotency trước OCC” quan trọng?

Timeout có thể xảy ra **sau khi server đã commit**. Retry cùng idempotency key khi version đã lên 6 phải nhận lại ACK của lệnh cũ chứ không bị phân loại nhầm là một conflict mới. Đây là hợp đồng **được thiết kế**, không phải behavior mặc định của mọi REST server.

## 29. Bản 6 chỉ hình thành khi server thật sự ACK

Một state machine phía client:

```mermaid
stateDiagram-v2
    [*] --> LOCAL_PENDING
    LOCAL_PENDING --> IN_FLIGHT: Worker claims cmd-r2
    IN_FLIGHT --> SYNCED: server ACK exact command
    IN_FLIGHT --> RETRYING: network/429/503
    RETRYING --> IN_FLIGHT: backoff + network
    IN_FLIGHT --> CONFLICT: 412 or version conflict 409
    CONFLICT --> RESOLUTION_PENDING: user/auto safe merge
    RESOLUTION_PENDING --> SYNCED: new CAS ACK
    RESOLUTION_PENDING --> CONFLICT: server changed again
    IN_FLIGHT --> AUTH_REQUIRED: 401/403 policy
    AUTH_REQUIRED --> IN_FLIGHT: proper A authorization restored
```

Để tránh hiểu sai:

- `SYNCED` ở đây áp dụng **cho command/revision được server ACK**, không phải tự động cho những R3 mới hơn đang pending.
- `CONFLICT` là trạng thái có dữ liệu lưu bền, không nên retry nóng liên tục.
- `AUTH_REQUIRED` có thể cần UI yêu cầu đúng tài khoản A; `403` có thể permanent.
- Một `Result.success()` của WorkManager có thể nghĩa là Worker đã xử lý đúng việc **ghi conflict và dừng retry**, **không** nghĩa note đã synced.

## 30. Bảng xử lý HTTP có ý nghĩa nghiệp vụ

| Response/điều kiện | Hành động trên command R2 | Có xóa R2 không? |
| --- | --- | --- |
| 200/204 ACK hợp lệ | Đối chiếu command ID/revision/server state; mark ACKED | Chỉ cleanup khi không còn cần |
| 201 (create/copy) | Ghi note ID/version canonical mới từ server | Không xóa nhánh trước khi ACK |
| 412 precondition failed | GET server, lưu conflict evidence | **Không** |
| 409 version conflict theo contract | Resolve tương tự 412 nếu đúng conflict type | **Không** |
| 401 | Refresh/re-auth **cùng account A** | Không |
| 403 | Block/permission UI, lưu local draft an toàn | Không |
| 404 note không tồn tại | Xem delete/tombstone, ownership và restore-as-copy | Không tự xóa |
| 408/network timeout | Retry **cùng idempotency key** | Không |
| 429/5xx | Backoff/retry theo headers/policy | Không |
| JSON/malformed response | Không commit ACK giả; log an toàn | Không |
| Process death | Outbox/Conflict còn trong Room | Không |

### Không bao giờ suy “request không trả 200” ⇒ retry vô hạn

Có lỗi cần **người dùng quyết**, lỗi cần **quyền hợp lệ**, lỗi **vĩnh viễn**, lỗi có thể **retry an toàn**. Classify đúng để không tạo ANR/retry storm và không dùng token tài khoản sai.

## 31. Retry cùng commandId nhưng không gửi body bị đổi

Nếu retry `cmd-r2` sau timeout, server phải nhận đúng logic operation mà commandId này định danh:

```text
cmd-r2:
  account=A
  note=n-42
  basedOn=4
  body snapshot=R2
  payloadHash=h(R2)
```

Nếu UI phát sinh R3:

```text
cmd-r3:
  account=A
  note=n-42
  basedOn/dependency=after-R2
  payloadHash=h(R3)
```

### Sai

Mutate `cmd-r2.payloadJson=R3` rồi gửi lại cùng idempotency key `cmd-r2`. Server có thể coi đây là request trùng và bỏ thay đổi, hoặc trả lỗi reuse-key-with-different-payload.

### Đúng

Giữ immutable command, tạo command mới/đường coalescing có thể chứng minh không mất thao tác, và chỉ đổi command ID khi đó là **một operation logic mới**.

## 32. Transaction Room không bao giờ ôm theo network call

Sai:

```kotlin
db.withTransaction {
    val note = noteDao.loadForUpdate(...)
    api.putNote(note) // Network I/O inside DB transaction: SAI.
    noteDao.markSynced(...)
}
```

Vấn đề:

- Network delay giữ transaction/DB locks.
- UI có thể bị tắc khi cần đọc/ghi cùng DB.
- Worker bị cancel mà transaction treo lâu.
- Dễ gây ANR, database contention và deadlock phụ thuộc.
- Room transaction **không tạo distributed transaction** với server.

### Đúng

```text
Room tx: claim command + read immutable payload
→ COMMIT
HTTP request outside transaction
→ Room tx: conditional ACK / record conflict / mark retry
→ COMMIT
```

Một vài DB transactions ngắn và rõ ràng đáng tin hơn việc cố làm client/server commit trong một “transaction” không thể có atomicity xuyên mạng.

## 33. Worker và cấu hình công việc bền vững

Worker chủ yếu là **scheduler/executor**, còn dữ liệu thật ở Room:

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.ExistingWorkPolicy
import java.util.concurrent.TimeUnit

val syncWork = OneTimeWorkRequestBuilder<SyncOutboxWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .setBackoffCriteria(
        BackoffPolicy.EXPONENTIAL,
        30L, TimeUnit.SECONDS
    )
    .addTag("outbox-sync")
    .build()

workManager.enqueueUniqueWork(
    "outbox-sync", // Scheduler scope, not a command identity.
    ExistingWorkPolicy.KEEP,
    syncWork
)
```

### Quan trọng

- `KEEP` tránh enqueue duplicate work khi một request cùng unique name đang tồn tại, nhưng **không đủ đảm bảo mọi edit mới được xử lý** nếu Worker đã kết thúc đúng lúc command mới được tạo.
- Có thể dùng scheduler/reconciler theo lifecycle để quét pending commands và schedule lại.
- Worker phải kiểm **account ownership** per command, không dựa vào “current selected account”.
- Khi account A logout, theo policy có thể block commands A cho đến khi có token A; không gửi bằng B.
- WorkManager có thể dừng/retry theo constraints, quota và OS. Không kỳ vọng chạy tức thì.
- `Result.retry()` dùng cho lỗi tạm, còn conflict đã lưu bền cần dừng hot retry và đợi resolution.

## 34. Pseudocode Worker xử lý R2

```kotlin
// Dạy luồng xử lý; không phải CoroutineWorker compile-ready.
suspend fun processNextCommand(
    command: ImmutableOutboxCommand
) {
    val token = credentials.forAccount(command.accountId)
        ?: return markAuthRequired(command)

    val response = api.conditionalUpdate(
        accountId = command.accountId,
        noteId = command.noteId,
        expectedVersion = command.basedOnServerVersion,
        idempotencyKey = command.commandId,
        payload = command.payload,
        token = token
    )

    when (response) {
        is UpdateResponse.Accepted ->
            database.ackIfStillCurrent(
                command = command,
                server = response.serverState
            )

        is UpdateResponse.VersionConflict -> {
            val server = api.fetchCurrent(
                command.accountId,
                command.noteId,
                token
            )
            database.persistConflictIfCurrent(
                command = command,
                base = database.baseFor(command),
                local = command.payload,
                server = server
            )
        }

        is UpdateResponse.TemporaryFailure ->
            database.deferForRetry(command)

        is UpdateResponse.AuthFailure ->
            database.markAuthRequired(command)

        is UpdateResponse.PermanentFailure ->
            database.markNeedsAttention(command)
    }
}
```

`ImmutableOutboxCommand`, `UpdateResponse`, `credentials`, `api` và DAO functions là abstraction cần tự triển khai. Trong thực tế phải xử lý exceptions mạng và cancellation; **không catch `CancellationException` rồi biến thành success**.

### Phần API bắt buộc thực hiện

- AuthN/AuthZ **server-side** per note/account.
- Atomic CAS version/ETag + write.
- Idempotency record có fingerprint payload.
- Không tiết lộ version/data của note người khác khi 403/404.
- Phân loại lỗi ổn định để Worker không retry vô hạn.

## 35. Conflict là trạng thái dừng riêng của một note, không chặn toàn hàng đợi

Khi `cmd-r2` của `A/n-42` xung đột:

- Đánh dấu `CONFLICT` và lưu evidence.
- Chặn **các command phụ thuộc R2 trên cùng note** nếu không thể gửi an toàn.
- Các note độc lập `A/n-99` vẫn có thể được đồng bộ nếu không có dependency và policy cho phép.
- Commands của B phải chạy trong context/token B riêng, không chia sẻ mutable “currentToken”.
- Không để một command conflict khiến Worker `Result.retry()` lặp vô hạn, chặn các lệnh khác.
- UI nên hiện badge “1 ghi chú cần xem lại”, không hiển thị “mạng lỗi”.
- Khi người dùng resolve, tạo operation mới và đánh thức scheduler.

### Phân biệt blocked vs queued

`PENDING` có thể tiếp tục xử lý khi mạng có. `CONFLICT` **không tự đủ điều kiện** để retry mà chưa giải quyết. `AUTH_REQUIRED` cần credentials đúng quyền, `FAILED_PERMANENT` cần điều tra hoặc sửa dữ liệu.

## 36. Khi timeout sau commit, exactly-once là điều phải thiết kế

Timeline:

```text
Worker sends cmd-r2 with If-Match 4.
Server accepts command and writes version 5.
Server's 200 response is lost in network.
Worker times out, local cmd-r2 stays IN_FLIGHT.
Worker retries same cmd-r2.
Server is now version 5, no longer version 4.
```

Nếu server chỉ kiểm version trước, retry bị 412 dù **chính R2 đã được chấp nhận**. Vì vậy:

- **Idempotency key + server record** giúp nhận lại ACK của request đã hoàn tất.
- Client không tự suy 412 nghĩa có R1 khác đã thắng.
- Với retries sau crash, dùng same command ID và immutable payload.
- Nếu server không hỗ trợ idempotency, cần một **operation-status endpoint** hoặc cơ chế reconciliation có đủ bằng chứng để phân biệt “đã áp dụng” với “người khác sửa”.
- Không thể bảo đảm exactly-once qua mạng chỉ bằng WorkManager `enqueueUniqueWork`.
- “At-least-once delivery” kết hợp **idempotent server processing** là chiến lược thực tế thường dùng.

### So với tình huống chính

Trong bài chính, máy chủ v5 do **R1** tạo trước R2 nên 412 là conflict thật. Trong ví dụ timeout này, v5 có thể do **R2 được nhận**. Hai tình huống cùng thấy server version 5 nhưng kết luận khác; **idempotency proof** quyết định.

## 37. UI Compose phải cho thấy cả bản server và bản offline

Một màn hình giải quyết conflict nên hiển thị ba vùng, không che dữ liệu nào:

```text
Ghi chú n-42 — Có hai bản sửa chưa hòa giải

[Máy chủ v5 / từ R1]
  Tiêu đề: Kế hoạch cuối tuần
  Nội dung: Mua cà phê; Gọi mẹ

[Trên điện thoại / R2 dựa trên v4]
  Tiêu đề: Lịch cuối tuần
  Nội dung: Mua cà phê; Gọi mẹ; Mang áo mưa

[Đề xuất giữ cả hai]
  Tiêu đề: Kế hoạch cuối tuần  (từ R1)
  Nội dung: Mua cà phê; Gọi mẹ; Mang áo mưa  (từ R2)

[Kiểm tra & hợp nhất] [Giữ thành 2 ghi chú] [Để sau]
```

### Nguyên tắc trình bày

- Ghi rõ nguồn **server v5** và **local R2**; đừng gọi bên nào “sai”.
- Khi three-way merge không có conflicting fields, có thể hiện bản đề xuất và nút xác nhận.
- Khi cùng một trường thay đổi khác nhau, đòi hỏi lựa chọn người dùng hoặc thuật toán merge có chứng cứ đúng.
- `Để sau` phải giữ Room conflict và command, không xóa R2.
- Sau khi nhấn hành động, hiển thị “đang đồng bộ”, không báo Synced khi chưa có ACK.
- Không dùng timestamp mới hơn để tự chọn một bản.
- Nếu xử lý offline, người dùng vẫn cần xem và giữ bản của mình trong Room.

## 38. ViewModel state cho màn giải quyết

```kotlin
sealed interface ResolveUiState {
    data object Loading : ResolveUiState

    data class Ready(
        val accountId: String,
        val noteId: String,
        val commandId: String,
        val baseVersion: Long,
        val serverVersionSeen: Long,
        val base: NoteValue,
        val local: NoteValue,
        val server: NoteValue,
        val merge: NoteMergeView,
        val isSubmitting: Boolean
    ) : ResolveUiState

    data class StillOffline(
        val accountId: String,
        val noteId: String
    ) : ResolveUiState

    data class Error(val message: String) : ResolveUiState
}
```

### Vì sao cần `serverVersionSeen`?

Candidate được chuẩn bị trên server v5. Nếu server đã là v6 khi user xác nhận, request với precondition 5 phải bị từ chối để tránh ghi đè thay đổi mới. UI/repository sẽ cập nhật server snapshot rồi xét lại, **không ép overwrite**.

### Vì sao có `accountId`?

Màn conflict của A có thể nằm trên back stack lúc người dùng B đăng nhập. Room record A phải được giữ đúng chính sách, nhưng UI session B **không được render nội dung A**; route args không phải authorization.

## 39. Room Flow là nguồn sự thật của màn conflict

```text
Room NoteConflictEntity(A, cmd-r2)
     ↓ observeConflict(A, cmd-r2)
Repository maps B4 + R2 + S5 to UI state
     ↓ StateFlow
ViewModel
     ↓ collectAsStateWithLifecycle
Compose screen
```

### ViewModel skeleton

```kotlin
class ResolveConflictViewModel(
    private val repository: ConflictRepository,
    savedStateHandle: SavedStateHandle
) : ViewModel() {
    private val accountId: String =
        checkNotNull(savedStateHandle["accountId"])

    private val commandId: String =
        checkNotNull(savedStateHandle["commandId"])

    val uiState: StateFlow<ResolveUiState> =
        repository.observeUi(accountId, commandId)
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                ResolveUiState.Loading
            )

    fun confirmMerge() {
        viewModelScope.launch {
            repository.resolveSafely(accountId, commandId)
        }
    }
}
```

`ConflictRepository`, DI/imports và luồng errors phải được triển khai theo dự án. `SavedStateHandle` chỉ giữ IDs; **không nhét toàn bộ note body vào route/Bundles**. Sau process death, đọc lại conflict snapshots từ Room và xác thực session hiện tại đúng account.

## 40. Compose skeleton: không gửi network trong composition

```kotlin
@Composable
fun ConflictRoute(viewModel: ResolveConflictViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val s = state) {
        ResolveUiState.Loading -> CircularProgressIndicator()

        is ResolveUiState.Ready -> {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                Text("Ghi chú có hai bản sửa")
                Text("Bản trên máy chủ v${s.serverVersionSeen}")
                Text(s.server.title)
                Text(s.server.body)
                Text("Bản lưu trên thiết bị từ v${s.baseVersion}")
                Text(s.local.title)
                Text(s.local.body)

                Button(
                    onClick = viewModel::confirmMerge,
                    enabled = !s.isSubmitting &&
                        !s.merge.hasConflicts
                ) {
                    Text("Hợp nhất an toàn")
                }
                // Thêm các hành động giải quyết thủ công,
                // lưu bản sao, và Để sau theo policy.
            }
        }

        is ResolveUiState.StillOffline ->
            Text("Chưa có mạng. Hai bản sửa vẫn được giữ.")

        is ResolveUiState.Error ->
            Text(s.message)
    }
}
```

Đây là **skeleton UI**, cần imports, navigation, loading/error, permission/account checks và event one-shot hoàn chỉnh. Không thu thập nội dung này vào analytics/screenshots. Khi sắp xếp hai bản dài, cần accessibility, ngôn ngữ, font scale và đánh dấu rõ version.

## 41. Hành động “Hợp nhất an toàn” là một lệnh mới

```text
User confirms proposal B4/R2/S5
  → validate authorized account A
  → Room transaction:
      create ResolutionCommand "cmd-merge-008"
      expectedServerVersion=5
      mergedPayload=title(R1)+body(R2)
      link original cmd-r2, keep conflict evidence
  → schedule WorkManager
  → worker PUT conditional(expected=5)
  → server atomically CAS 5→6 and records idempotency
  → Room transaction conditional ACK
  → mark only affected revision synced
  → delete/retain conflict snapshots per lifecycle policy
```

### Quan trọng

- **R2 vẫn là command lịch sử dựa trên v4**, không sửa thành lệnh dựa trên v5.
- `cmd-merge-008` có payload bất biến và **idempotency key mới**.
- Room lưu lệnh giải quyết **trước khi network request**, để app chết không làm mất quyết định.
- Nếu server 412 vì đã lên v6, giữ bản chọn và mở lại cơ chế rebase, không lặp PUT vô điều kiện.

## 42. “Giữ cả hai thành hai ghi chú” khi không merge cùng trường

Nếu R1 và R2 đều sửa body, UI có thể chọn tạo hai note:

```text
Canonical server note:
  A/n-42, version 5, body from R1

Local copy:
  A/<new-note-id>, body from R2, title with "(bản trên máy)"
  linkedOrigin=A/n-42, originCommand=cmd-r2
```

### Transaction cục bộ

1. Kiểm người dùng có quyền tạo ghi chú mới dưới account A.
2. Tạo **noteId mới** (không dùng title làm identity).
3. Copy full R2 payload/attachments theo chính sách vào local note ID mới.
4. Trong cùng Room transaction, tạo **CreateNote outbox** cho ID mới và ghi quyết định nguồn R2.
5. Báo **“Đã lưu hai bản trên thiết bị”**, chưa báo server đã nhận.
6. Worker gửi create-if-absent (ví dụ `If-None-Match: *` với server hỗ trợ) và idempotency.
7. Sau ACK, server giữ note R1 và bản copy R2 có ID riêng.
8. Không cleanup source R2 trước khi bản copy đã bền, ACK hoặc đã được giữ theo retention.

### Tại sao phải tạo ID mới?

Hai bản nội dung cùng `A/n-42` không thể được trình bày như hai ghi chú độc lập nếu database/API định danh duy nhất bằng `(accountId,noteId)`. Tạo ID khác và link nguồn giúp tránh mất một bản hoặc gộp nhầm hai bản có title trùng.

## 43. Manual merge không đồng nghĩa nối hai chuỗi

Cùng một trường `body` có thể được cả R1 và R2 sửa:

```text
B4: "Mua cà phê; Gọi mẹ"
S5: "Mua cà phê; Gọi mẹ; Đặt vé tàu"
L2: "Mua cà phê; Gọi mẹ; Mang áo mưa"
```

Một UI hợp lệ cho phép:

- Đọc body server và body local song song.
- Chọn riêng từng đoạn hoặc tự viết bản cuối.
- Xem bản preview trước khi gửi.
- Giữ cả hai thành hai note nếu không muốn chọn.
- Thấy server version đang là 5 và cảnh báo nếu nó thay đổi.

### Cảnh báo

`serverBody + "\n" + localBody` một cách cơ học có thể **lặp nội dung B4**, sai thứ tự danh sách, khôi phục dữ liệu đã xóa và gây lỗi rich-text/attachments. Chỉ auto-merge nội dung nếu thuật toán theo vùng sửa đã được kiểm đủ trường hợp, không phải vì dòng nào cũng khác nhau.

## 44. R3 được sửa tiếp khi conflict R2 đang mở

```text
R2: localRevision=12, basedOnServerVersion=4.
Dialog shows R2 and S5.
User edits again → R3, localRevision=13.
ACK for resolution of R2 arrives after R3 was saved.
```

Nếu ACK handler cập nhật toàn bộ `NoteEntity` theo kết quả R2, **R3 sẽ bị ghi đè**.

### Guard cần ở Room transaction

```text
Read Note + Outbox by accountId/noteId/commandId.
If note.localRevision == command.sourceLocalRevision:
  apply canonical server snapshot and confirmedVersion.
  mark only that revision SYNCED.
Else if note.localRevision > command.sourceLocalRevision:
  update confirmed server metadata for ACKed command.
  DO NOT overwrite local title/body of R3.
  keep note LOCAL_PENDING and rebase dependent R3 safely.
```

`localRevision=13` không thể so với `serverVersion=6` như cùng một counter. Cần lưu quan hệ nhân quả giữa commands và kiểm status hiện hành để tránh ACK/response cũ xóa bản nháp mới.

## 45. Server lên v6 trước khi user xác nhận merge

```text
T1: Phone GET S5, prepare merged candidate.
T2: Tablet commits server version 6.
T3: User confirms merged candidate expected 5.
T4: Server returns 412 because current version is 6.
```

### Quy trình

- Giữ **B4 + R2 + S5 + lựa chọn merge của user**.
- GET S6 và xác minh account/resource/ETag.
- Nếu S6 không chồng lấn với các edit chưa được áp dụng, tạo candidate/rebase mới.
- Nếu S6 chồng lấn, yêu cầu review lại hoặc chọn keep-both-copy.
- Không gửi lại candidate cũ không có `If-Match`.
- Chặn infinite retry khi nhiều thiết bị liên tục thay đổi note; chuyển `NEEDS_RESOLUTION`.

**Chỉ server atomic CAS bảo đảm không có lost update khi có race.**

## 46. Archive/delete/attachments có luật merge riêng

**Archive:** server R1 thay `archived=false→true` còn local R2 sửa body. Có thể giữ archived=true và body R2, yêu cầu chọn restore hoặc tạo copy, tùy policy. Không tự lấy false từ local B4 để bỏ archive server.

**Delete/tombstone:** nếu server đã xóa note, không tự PUT để hồi sinh cùng noteId. Có thể cung cấp “Khôi phục thành ghi chú mới” (ID mới) sau khi kiểm quyền. Tombstone/server version giúp chặn resurrection từ lệnh cũ.

**Attachments:** nếu R1 thêm ảnh X, R2 thêm Y, union theo attachment IDs có thể hợp lệ nếu không có xóa. Nếu R1 xóa X còn R2 sửa metadata X, cần review. Với `content://` phải giữ URI permission/app-private copy; không xóa blob khi conflict còn tham chiếu. Upload blob và cập nhật note metadata cần idempotency/reference counts tương ứng.

## 47. Account A/B không phải một trường được merge

`(A,n-42)` và `(B,n-42)` là **hai note khác nhau**, dù cùng noteId/title.

- Room query/update/conflict/outbox phải lọc `accountId`.
- Token được lấy theo `command.accountId`, không lấy `session.currentToken` tùy tiện.
- Server xác thực principal và quyền note, không tin accountId trong JSON một mình.
- Route argument không phải quyền; khi B login phải ẩn data A.
- Idempotency key scope theo account/principal + commandId.
- Log không được chứa raw note body, token hoặc thông tin nhận diện nhạy cảm.
- Khi A logout, giữ command A đúng retention policy, đánh `AUTH_REQUIRED`, không gửi bằng token B.

**Lỗi gửi command A bằng token B là sự cố quyền truy cập**, không chỉ bug đồng bộ.

## 48. Account switch xảy ra trong khi Worker đang chờ mạng

Sai:

```kotlin
val command = dao.nextCommandForAccount("A")
val token = session.currentToken // Có thể đã đổi sang B.
api.submit(command, token)
```

Ý tưởng đúng:

```kotlin
val command = dao.claimNextReady()
val token = credentialProvider.getForAccount(command.accountId)
    ?: return dao.markAuthRequired(command.accountId, command.commandId)

api.conditionalUpdate(
    accountId = command.accountId,
    noteId = command.noteId,
    expectedVersion = command.basedOnServerVersion,
    commandId = command.commandId,
    token = token,
    payload = command.payload
)
```

Kiểm credential đúng account và quyền server trước request. Khi response về, Room update theo owner bất biến của command; nếu UI đã sang B, không render data A. Hàm minh họa cần triển khai DI, error handling và cancellation.

## 49. UX conflict phải dễ hiểu và dùng được khi offline

- Nhãn rõ **“Bản máy chủ”**, **“Bản trên thiết bị”**, **“Bản đề xuất”**; không chỉ mã màu.
- Scroll cho body dài, TalkBack/keyboard focus, font tiếng Việt có dấu, vùng chạm đủ lớn.
- Ba lựa chọn rõ: **Hợp nhất**, **Giữ thành 2 ghi chú**, **Để sau**.
- `Để sau` và Back không xóa bản nháp; process death đọc lại Room.
- Nếu chọn keep-both, nêu rõ tạo **note ID mới**, không phải đổi title là đủ.
- Notification ngoài màn khóa chỉ nói có xung đột, không hiển thị body.
- Sau transaction local: “Đã lưu trên thiết bị; sẽ đồng bộ khi có mạng.”
- Sau server ACK đúng: “Hai bản đã đồng bộ.”
- Nếu hết dung lượng thiết bị hoặc Room write thất bại, không giả báo đã lưu.

UI phải hiển thị được cả R1 và R2 ngay cả khi mạng mới mất lại; server snapshot S5 đã được lưu trong conflict record và chỉ được đọc khi account có quyền.

## 50. Fixture kiểm thử cố định: B4, R1, R2 và B/n-42

| Bản | Owner | ID | Version/revision | Tiêu đề | Nội dung |
| --- | --- | --- | --- | --- | --- |
| **B4** | A | n-42 | Server v4 | Lịch cuối tuần | Mua cà phê; Gọi mẹ |
| **S5/R1** | A | n-42 | Server v5 | **Kế hoạch cuối tuần** | Mua cà phê; Gọi mẹ |
| **L/R2** | A | n-42 | Local rev12, base v4 | Lịch cuối tuần | **Mua cà phê; Gọi mẹ; Mang áo mưa** |
| **Other** | B | n-42 | Server v9 | Sổ tay của B | Nội dung riêng B |

Bản B/n-42 chỉ để test **account isolation**, không được gộp vào note A/n-42.

### Mock API cho đường chính

```text
GET A/n-42 → B4 version 4.
R1 PUT expected=4 → S5 version 5.
R2 PUT expected=4 → 412, no server write.
GET A/n-42 → S5 version 5.
Merge(B4, R2, S5) → title R1 + body R2.
Resolution PUT expected=5 → ACK S6 version 6.
GET → S6, both changes present.
```

Mỗi test phải reset server/Room fixture, không dùng trạng thái từ test trước.

## 51. Unit test merge hai trường độc lập

```kotlin
@Test
fun r1TitleAndR2BodyAreBothPreserved() {
    val base = NoteValue(
        title = "Lịch cuối tuần",
        body = "Mua cà phê; Gọi mẹ",
        archived = false
    )
    val server = base.copy(title = "Kế hoạch cuối tuần")
    val local = base.copy(
        body = "Mua cà phê; Gọi mẹ; Mang áo mưa"
    )
    val result = threeWay(base, local, server)

    assertFalse(result.hasConflicts)
    assertEquals(
        FieldMerge.Value("Kế hoạch cuối tuần"),
        result.title
    )
    assertEquals(
        FieldMerge.Value("Mua cà phê; Gọi mẹ; Mang áo mưa"),
        result.body
    )
}
```

Đây là test **pure merge**, chưa kiểm server CAS và Room ACK. Muốn chứng minh không mất R1/R2 phải có integration test nhận v6 đúng nội dung.

## 52. Unit test cùng trường phải trả conflict

```kotlin
@Test
fun bothChangeBody_doesNotAutomaticallyChooseWinner() {
    val base = NoteValue("Lịch cuối tuần", "Nội dung cũ", false)
    val server = base.copy(body = "Nội dung R1")
    val local = base.copy(body = "Nội dung R2")
    val result = threeWay(base, local, server)

    assertTrue(result.hasConflicts)
    assertTrue(result.body is FieldMerge.Conflict<*>)
}
```

Test thêm truth table:

- L==B, S!=B ⇒ nhận server.
- L!=B, S==B ⇒ nhận local.
- L==S!=B ⇒ nhận giá trị chung.
- Cả hai không đổi ⇒ base.
- Cả hai cùng đổi khác nhau ⇒ conflict.

Không tự dùng normalize text Unicode/whitespace để che một chỉnh sửa có ý nghĩa mà chưa định nghĩa policy.

## 53. Room transaction tests: note + outbox + conflict

```text
Given:
  A/n-42 server v4 stored locally; B4 snapshot exists.

When user saves R2:
  Note localRevision increases, body=R2.
  Outbox cmd-r2 exists, basedOnVersion=4.
  Both changes committed atomically.

When inserting cmd-r2 deliberately fails:
  Note write rolls back; no false "Saved locally".

When 412 + GET S5:
  Store Conflict(B4,R2,S5), command status=CONFLICT.
  Keep local R2 projection intact.

After process death:
  Recreate repository/ViewModel.
  Conflict screen still shows base, server, local.
  Original R2 remains basedOn=4.
```

Đây là test bảo đảm **đường phục hồi dữ liệu**, không chỉ UI sau một lần click.

## 54. Server contract: CAS phải nguyên tử

```text
Given server version=5.

When R2 expected=4:
  Respond 409/412 per contract, no write.
  R1's title remains.

When merged expected=5:
  Commit server v6 with title R1 + body R2.

When other client commits v6 just before merged request:
  Reject expected=5, no overwrite of v6.
```

Một service làm `SELECT version` rồi `UPDATE` không có CAS/transaction có thể đọc cùng số 5 từ hai clients và ghi đè nhau. Test concurrent requests và xác minh câu SQL/transaction dùng `WHERE version=:expected` hoặc kỹ thuật tương đương.

## 55. Timeout mất ACK sau commit: test idempotency

Một case **khác** với bài chính:

```text
Server initially v4.
Client sends cmd-r2 with expected=4.
Server accepts R2 and becomes v5.
ACK response is lost.
Client retries same cmd-r2/payload/commandId.
```

Kỳ vọng:

- Server tìm idempotency record và trả lại outcome v5 (hoặc operation status hợp lệ).
- Không ghi thêm lần nữa, không tăng version lên 6.
- Không coi đây là conflict R1/R2, vì **R2 tự tạo v5**.
- Client chỉ ACK command khi có proof, không suy diễn từ body trùng.
- Nếu server chưa có idempotency support, phải thiết kế operation-status/reconciliation an toàn.

## 56. Worker stop/retry sau process death

```text
Worker claims cmd-r2 and sends request.
Server may or may not have committed.
Process dies before Room stores ACK.
OS eventually reschedules work.
Worker reads persisted outbox/lease.
Worker retries same command ID and immutable payload.
Server idempotently returns known outcome or processes once.
Room commits ACK/conflict in a new transaction.
```

### Các biến thể cần kiểm

- Network mất khi gửi; WorkManager `Result.retry()` theo backoff.
- Server 503/429 rồi hồi phục.
- Server 412; app persist conflict và không retry nóng.
- Constraints mất khi Worker đang chạy.
- Lệnh mới tạo đúng lúc một Worker vừa kết thúc; scheduler quét outbox để không bỏ sót.
- Hai Worker cùng tìm command; DB claim/lease và unique constraints ngăn double execution.
- Không giữ transaction Room trong toàn bộ HTTP call.

Đường retry đúng **không đồng nghĩa chạy đúng một lần**; cần idempotency server để đạt hiệu ứng chỉ áp dụng một lần.

## 57. Test A logout/B login trong lúc command A chờ

Fixture có note `A/n-42` và `B/n-42` với noteId trùng.

1. Login A, lưu R2; kiểm outbox row chứa owner A.
2. Worker đang chờ network hoặc credential provider.
3. User logout A, login B.
4. Cho Worker tiếp tục.
5. Assert **không có request A/n-42 với token B**.
6. Assert UI B không hiển thị body hoặc conflict record A.
7. Command A vẫn tồn tại, chuyển `AUTH_REQUIRED` nếu thiếu A token.
8. B/n-42 được sửa/sync bằng token B độc lập.
9. Khi A được xác thực lại, tiếp tục conflict R2 của A mà không mất nhánh.

Nếu server trả 403, không thử token B hoặc thay `accountId` để “cho request qua”.

## 58. Server lên v6 khi dialog đang mở

```text
Given user sees S5 and local R2 in conflict dialog.
Another device updates same note to S6.
User confirms proposal computed against S5.

Then:
  PUT If-Match v5 must be rejected.
  Preserve user's chosen resolution draft.
  Fetch S6, rebase/review.
  Never send unconditional PUT.
```

Kiểm thêm: user double-tap `Giữ cả hai` không tạo nhiều bản copy; tạo local copy có noteId mới trong transaction; server create dùng idempotency key. Khi mạng lại mất, bản copy vẫn nằm trong Room với status PENDING, không bị ẩn hoặc xóa.

## 59. Room migration giữ conflict qua app update

Giả sử conflict R2 tồn tại khi ứng dụng nâng DB schema 7→8.

### Bất biến sau update

- `note_bases` còn B4 với account ID và version 4.
- `outbox_commands` vẫn có immutable cmd-r2 dựa trên 4.
- `note_conflicts` còn S5 và local R2; không đổi thành SYNCED do default values.
- `notes` không mất localRevision hoặc body R2.
- Không gom nhầm `confirmedServerVersion=4` với `serverVersionSeen=5`.
- Có thể mở ConflictRoute sau process restart.
- Migration test dùng DB cũ có outbox và conflict thật về **cấu trúc**, nội dung fixture giả.
- Không dùng destructive migration chỉ để đưa màn hình về trạng thái không có conflict.

## 60. Observability đủ điều tra mà không lộ dữ liệu

Ví dụ log event có cấu trúc, không chứa note body:

```text
event=OUTBOX_CONFLICT_DETECTED
commandType=UPDATE_NOTE
clientBaseVersion=4
observedServerVersion=5
retryAttempt=1
resolution=FIELD_MERGE_PENDING
httpStatus=412
durationBucket=200-500ms
appVersion=...
accountScope=pseudonymous-id-per-policy
```

Không log raw title/body, attachments, authorization headers, query strings hoặc raw account IDs ra dashboard công khai. Local conflict snapshots chứa dữ liệu nhạy cảm: dùng retention, access controls và backup/restore policy phù hợp.

### Metrics có ích

- Số commands PENDING/RETRYING/CONFLICT/AUTH_REQUIRED.
- Tuổi command lâu nhất, số note đang chờ review.
- Tỷ lệ conflict trên **valid update attempts** theo định nghĩa rõ.
- Thời gian từ conflict detection tới user resolution.
- Số lần server idempotency deduplicated do retry.
- Lỗi backoff vô hạn/401 repeated.
- Các sự cố **mất bản nháp/cross-account send** có severity cao dù app không crash.

## 61. Checklist chấp nhận capstone trước release

| Kiểm tra | Điều kiện PASS |
| --- | --- |
| Base | B4 snapshot tồn tại, đúng account/note |
| R2 history | basedOnServerVersion=4 không bị sửa lịch sử |
| Local Save | Note + outbox commit atomically |
| Server CAS | R2 expected=4 không đè S5 |
| Three-way merge | R1 title + R2 body được giữ nếu không chồng |
| Same-field conflict | Không auto chọn local/server |
| Keep-both-copy | Note gốc + noteId mới, không mất bản |
| Resolution | Command mới expected=5, server ACK v6 |
| Server race | Nếu đã v6 thì refetch/rebase, không overwrite |
| R3 protection | ACK R2 không làm mất localRevision mới |
| Retry | Timeout dùng cùng immutable commandId |
| Work lifecycle | Process death/constraints không mất outbox |
| Account isolation | Command A không dùng token B |
| Authorization | Server kiểm quyền trên từng note |
| Room migration | Giữ outbox/base/conflict sau upgrade |
| UI | ViewModel/StateFlow/Compose từ Room source of truth |
| Accessibility | Hai bản dễ đọc, TalkBack/locale/font scale |
| Offline | Conflict vẫn xem được, Save vs Sync khác nhau |
| Privacy | Logs không chứa note body/token |
| End-to-end tests | B4→S5→R2→merge→S6 đúng |
| Release | Không có mất dữ liệu hoặc xung đột bị ghi đè |

**Release gate:** không chấp nhận tối ưu nếu test cho thấy một bản sửa biến mất, command gửi bằng token sai tài khoản hoặc server chấp nhận R2 stale mà không kiểm precondition.

## 62. Bài thực hành: giữ cả R1 và R2

**Hướng dẫn:** Mỗi bài là **một tình huống độc lập** trừ khi đề dùng lại fixture B4/R1/R2 được nhắc rõ. Không cộng phiên bản/số lệnh giữa các ca độc lập. Trước khi đọc lời giải, tự điền **Base → Local → Server → Conflict? → Kết quả giữ dữ liệu → Kiểm thử cần có**.

### Bài 1 — Chỉ sửa hai trường độc lập

B4 có title `“Lịch cuối tuần”`, body `“Mua cà phê”`. R1 được server nhận thành v5, đổi **title** thành `“Kế hoạch cuối tuần”`. R2 dựa trên v4, đổi **body** thành `“Mua cà phê; Mang áo mưa”`, title vẫn cũ.

**Yêu cầu:** Three-way merge lấy từng trường từ bản nào? Gửi request với expected server version nào? Nếu chấp nhận, version mới là bao nhiêu trong hợp đồng tăng một đơn vị?

### Bài 2 — Hai bên sửa cùng title khác nhau

B4.title = `“Bản nháp”`; S5/R1.title = `“Kế hoạch A”`; R2.title = `“Kế hoạch B”`.

**Yêu cầu:** Có được tự chọn R2 vì lưu sau không? Cho hai phương án giữ cả hai bản có tính đúng về identity.

### Bài 3 — Hai bên sửa thành cùng giá trị

B4.archived=false. R1 server v5 đặt archived=true. R2 offline cũng đặt archived=true dựa trên v4.

**Yêu cầu:** Đây có phải conflict không thể merge không? `mergeField` trả gì? Cần chú ý gì khi gửi lệnh resolution?

### Bài 4 — Server đã v5, R2 vẫn expected v4

Điện thoại gửi `PUT R2(expectedVersion=4)`. Server currentVersion=5 và dùng contract `409 Conflict` cho version mismatch.

**Yêu cầu:** Có nên đổi header thành 5 và gửi lại **nguyên payload R2** không? Phải làm gì trước?

### Bài 5 — HTTP 412 với ETag

Client có strong ETag `"etag-v4"`, server hiện `"etag-v5"`. Request `If-Match: "etag-v4"` bị 412.

**Yêu cầu:** Điều gì được bảo đảm bởi server nếu endpoint làm đúng conditional request? Khi nào có thể gửi `If-Match: "etag-v5"`?

### Bài 6 — Thiếu snapshot B4

Ứng dụng chỉ lưu `R2.title="Lịch cuối tuần"` và `S5.title="Kế hoạch cuối tuần"`, không còn B4.

**Yêu cầu:** Có thể biết local chưa đổi title hay cố ý sửa lại từ một giá trị khác không? Cần đổi thiết kế dữ liệu thế nào?

### Bài 7 — Room note commit nhưng command chưa tồn tại

`noteDao.update(localR2)` đã commit; process chết trước khi code enqueue WorkManager.

**Yêu cầu:** Rủi ro gì? Transaction tối thiểu nên chứa những bản ghi nào? Khi schedule WorkManager thất bại sau transaction phải làm gì?

### Bài 8 — Worker retry mãi một conflict

Server luôn trả 412 cho R2, Worker trả `Result.retry()` mỗi lần và không lưu conflict; mỗi lần bật mạng lại tải dữ liệu.

**Yêu cầu:** Phân loại bug, state transition đúng và cách không chặn các note khác trong outbox.

### Bài 9 — ACK R2 bị mất sau server commit

Server v4 nhận `cmd-r2`, ghi thành v5, nhưng response thất lạc. Retry cùng command nhận 412 nếu server kiểm version trước, trong khi không có R1.

**Yêu cầu:** Giải thích khác biệt với conflict chính của bài và hợp đồng server cần thiết.

### Bài 10 — Idempotency key trùng nhưng payload khác

Sau timeout, user đã sửa tiếp R3; code mutate payload của `cmd-r2` thành R3 rồi retry với cùng `Idempotency-Key: cmd-r2`.

**Yêu cầu:** Rủi ro gì? Tách hai operations như thế nào?

### Bài 11 — Server v6 trước khi user nhấn merge

Dialog hiện S5, user chuẩn bị candidate R1+R2. Tablet đẩy R3 server thành v6. User bấm merge với expected 5.

**Yêu cầu:** Server phải trả gì? Client giữ dữ liệu nào và xử lý tiếp ra sao?

### Bài 12 — Local R3 trong khi chờ ACK cũ

R2 có `localRevision=12`; user lưu R3 tăng localRevision=13. Một ACK cho resolution của R2 tới và mang server version 6.

**Yêu cầu:** Điều kiện nào cho phép cập nhật note projection từ ACK? Nếu localRevision đã là 13, cập nhật trường nào và giữ gì?

### Bài 13 — Hai tài khoản trùng noteId

A và B đều có note `n-42`. Command R2 thuộc A. Trong lúc Worker chờ token, A logout rồi B login.

**Yêu cầu:** Worker có được dùng token B không? Những lớp nào phải kiểm account ownership?

### Bài 14 — 401, 403 và 503

Trong ba lần chạy **độc lập**, API lần lượt trả `401 Unauthorized`, `403 Forbidden` và `503 Service Unavailable`.

**Yêu cầu:** State/đường xử lý của mỗi response? Vì sao không retry vô hạn cả ba?

### Bài 15 — User chọn giữ cả hai thành hai note

Server canonical `A/n-42` chứa R1 v5. R2 cùng sửa body nhưng người dùng muốn giữ nguyên body R2 **thành ghi chú riêng**.

**Yêu cầu:** Local transaction tạo gì? Server phải bảo đảm gì khi request tạo copy bị timeout và retry?

### Bài 16 — Server xóa note trước khi R2 lên mạng

Server có tombstone cho `A/n-42`, còn điện thoại giữ R2 dựa trên v4. PUT update trả 404/410 theo API.

**Yêu cầu:** Có nên tự phục hồi note ID cũ? Phương án giữ R2 an toàn là gì?

### Bài 17 — Hai attachment thay đổi trái chiều

R1 xóa attachment X khỏi server, R2 dựa trên v4 thay caption của X và thêm attachment Y.

**Yêu cầu:** Có thể union mọi attachments không? Những thông tin nào phải giữ đến khi user quyết?

### Bài 18 — App update làm mất conflict records

Trước khi update, Room có B4, R2 và S5. Sau migration schema 7→8, màn conflict rỗng dù outbox `cmd-r2` chưa ACK.

**Yêu cầu:** Vì sao đây không phải “conflict đã được giải quyết”? Những invariant migration tests nào phải bắt?

### Bài 19 — UI báo đã đồng bộ sau enqueue

`saveLocalEdit()` transaction commit, `enqueueUniqueWork()` thành công, màn ghi `“Đã đồng bộ”`. Nhưng server chưa nhận R2 vì mạng mất.

**Yêu cầu:** Nhãn nào đúng? Khi nào mới được báo SYNCED? Nêu cách phân biệt UX.

### Bài 20 — Thiết kế end-to-end giải quyết capstone

Cho fixture chuẩn: B4 là title `“Lịch cuối tuần”`, body `“Mua cà phê; Gọi mẹ”`; R1 server v5 đổi title thành `“Kế hoạch cuối tuần”`; R2 offline dựa trên v4 đổi body thêm `“Mang áo mưa”`. B/n-42 là note khác thuộc B. Hãy đưa ra kế hoạch ít nhất **12 bước** từ local save tới server v6 và field verification, có ít nhất **10 assertions** về concurrency, Room, WorkManager, account isolation, timeout, process death, server race, UX và dữ liệu.

## 63. Đáp án và tự đối chiếu

**Bài 1:** Title lấy từ **S5/R1** vì L.title==B.title; body lấy từ **R2** vì S.body==B.body. Candidate chứa `“Kế hoạch cuối tuần”` và `“Mua cà phê; Mang áo mưa”`. Tạo command giải quyết mới expectedVersion=5 (ETag của S5) và chỉ khi server CAS chấp nhận mới có **version 6**. R2 lịch sử vẫn basedOn=4.

**Bài 2:** Không chọn R2 theo timestamp. Hai bên đều sửa title khác nhau ⇒ `FieldMerge.Conflict`. Giữ cả hai bằng (a) UI cho manual merge thành title mới và CAS v5; bảo lưu hai bản tới ACK, hoặc (b) giữ server note v5 và tạo **note copy có ID mới** chứa R2. Tuyệt đối không dùng title làm identity.

**Bài 3:** `mergeField(false,true,true)` trả `FieldMerge.Value(true)` vì L==S, nên không có divergent conflict ở field này. Có thể nhận ra server đã phản ánh giá trị mong muốn, nhưng vẫn phải xác minh outcome/command qua server contract; không đánh dấu toàn bộ R2 ACKED chỉ từ một giá trị field giống nhau. Request mới vẫn cần precondition phù hợp nếu có write.

**Bài 4:** Không. Sửa expectedVersion từ 4 thành 5 rồi gửi **full payload R2** sẽ ghi title cũ lên server, làm mất R1. Giữ B4 và R2, GET S5, three-way merge để lấy title R1 và body R2, rồi tạo resolution command expected=5. Nếu cùng field khác nhau, yêu cầu review hoặc tạo copy.

**Bài 5:** Server tuân HTTP `If-Match` trả `412` khi strong ETag không khớp và không áp dụng request vào note. Chỉ dùng ETag v5 **sau khi đọc S5 và xây candidate từ B4/R2/S5**. Không tự dựng strong ETag từ số 4, không dùng weak ETag cho precondition này, và không gửi vô điều kiện.

**Bài 6:** Không đủ thông tin để xác định L.title cũ vì người dùng giữ nguyên hay cố tình đổi lại. Phải lưu **base snapshot B4** tại thời điểm edit, link vào command bất biến, giữ tới khi các lệnh phụ thuộc được giải quyết. Nếu mất B4, UI cần review thủ công và thông báo không thể auto merge chắc chắn.

**Bài 7:** Đây là local edit “mồ côi”: note được cập nhật nhưng không có outbox để sync. Ghi **Note + Outbox + BaseSnapshot** cần thiết trong một Room transaction. Schedule Worker sau commit; nếu enqueue fail, reconciler đọc pending outbox lúc app restart/kết nối lại và schedule lại.

**Bài 8:** 412 là **business conflict**, không phải network transient. GET S5, lưu `Conflict(B4,R2,S5)` và mark cmd-r2 `CONFLICT/NEEDS_RESOLUTION` trong transaction; dừng retry nóng. Worker có thể xử lý note độc lập khác; khi user chọn merge/copy mới tạo command resolution.

**Bài 9:** Trong bài chính, R1 tạo v5 trước R2, vì thế R2 nhận 412 là conflict thật. Trong bài này, **chính R2 tạo v5** rồi ACK mất; retry cùng ID phải được server **deduplicate** (account/commandId/payload fingerprint) và trả original outcome. Nếu không có idempotency, client cần operation-status/reconciliation đủ bằng chứng, không suy từ version=5.

**Bài 10:** Mutate `cmd-r2` thành R3 nhưng giữ key cũ có thể làm server bỏ qua R3 vì coi là duplicate, hoặc từ chối payload mismatch. Giữ `cmd-r2` immutable; tạo `cmd-r3` và sourceLocalRevision mới, có dependency/rebase logic khi R2 chưa ACK. Chỉ coalesce nếu bảo đảm đúng lịch sử và không thay một request đã phát đi.

**Bài 11:** Server phải trả precondition mismatch (`412` hay `409` theo contract) và giữ v6. Client giữ B4, R2, snapshot S5 và **draft resolution** của user; GET S6, xét lại các thay đổi, gửi command mới expected=6 nếu an toàn. Nếu không, hiện conflict mới; không retry vô điều kiện.

**Bài 12:** ACK chỉ có thể thay Note projection nếu current `localRevision` đúng revision được ACK và command/account/status vẫn hợp lệ. Khi current=13 còn ACK phản ánh revision12, chỉ update confirmed server metadata/command status, **giữ title/body R3**, tiếp tục `LOCAL_PENDING` và rebase/sync R3.

**Bài 13:** Tuyệt đối không gửi R2 A với token B. Worker lấy credential theo `command.accountId=A` hoặc đánh `AUTH_REQUIRED`. Room DAO lọc account; server authorize A/n-42; UI B không render A. Account B/n-42 là note độc lập, không được dùng để giải quyết conflict A.

**Bài 14:** `401`: refresh/re-auth đúng **A** với giới hạn hoặc `AUTH_REQUIRED`. `403`: quyền từ chối, `PERMISSION_BLOCKED/NEEDS_ATTENTION`, không bypass bằng token B. `503`: retry giữ command ID/payload cùng backoff/constraints và observability. Retry vô hạn các lỗi vĩnh viễn khiến queue kẹt và không giải quyết quyền.

**Bài 15:** Trong Room transaction tạo note **A/newId** là copy full R2 + outbox `CREATE_COPY` với commandId mới và link nguồn `A/n-42/cmd-r2`. Giữ canonical R1 A/n-42; UI báo hai bản đã lưu cục bộ. Server cần create-if-absent và idempotency, nên timeout/retry không tạo nhiều copies; chỉ khi ACK mới báo đã đồng bộ.

**Bài 16:** Không tự hồi sinh noteId đã bị xóa. Lưu R2 và tombstone/server info; cung cấp **restore-as-copy với ID mới** theo quyền và policy, hoặc giữ local chờ user. Không xóa R2 do 404/410; không dùng token khác để thử truy cập tài nguyên.

**Bài 17:** Không union mù. R1 xóa attachment X còn R2 sửa X là **delete-vs-edit conflict**; Y mới có thể merge nếu độc lập. Giữ B4 refs, tombstone/remove của R1, metadata R2, file bytes/URI permissions đến khi user quyết. Không cleanup blob trong khi conflict còn tham chiếu.

**Bài 18:** Conflict UI rỗng không chứng minh server ACK; có thể migration xóa/không load đúng `note_bases/outbox/note_conflicts`. Test nâng 7→8 từ DB có B4/R2/S5, giữ commandId/basedOn=4/localRevision/payload/account/status, không default `SYNCED`. Không dùng destructive migration.

**Bài 19:** Nhãn đúng là **“Đã lưu trên thiết bị; đang chờ đồng bộ”**. `enqueueUniqueWork` chỉ schedule. Chỉ sau server ACK đúng command/revision, hoặc reconciliation có chứng cứ và không có bản mới hơn, mới hiển thị `SYNCED` cho revision đó. UI phân biệt `PENDING/RETRYING/CONFLICT/AUTH_REQUIRED/SYNCED`.

**Bài 20:** (1) Seed B4 v4; (2) R1 CAS expected4→S5; (3) offline R2 note+outbox+B4 transaction; (4) báo local saved; (5) Worker lấy **token A**; (6) PUT cmd-r2 expected4; (7) server 412/no write; (8) GET S5; (9) persist Conflict(B4,R2,S5) và dừng retry nóng; (10) three-way giữ title R1/body R2; (11) tạo command merge expected5 trong Room; (12) Worker gửi CAS và idempotency; (13) server ACK v6; (14) transaction ACK conditional; (15) UI báo sync đúng revision; (16) theo dõi backlog/conflicts sau release. Assertions tối thiểu: B4 giữ, R2 basedOn4, Room atomic, 412 không ghi, S5 R1 giữ, R2 body giữ, same-field không auto winner, timeout ACK dedup, process death không mất outbox, server v6 race bị chặn, R3 không bị ghi đè, token B không dùng cho A, UI B không thấy A, copy có ID mới, log không có note/token. Chỉ chấp nhận khi **no lost edits/no duplicates/no cross-account leaks** và regression tests pass.

## 64. Bảng quyết định: hợp nhất, giữ bản sao hay chờ người dùng

| Điều quan sát được | Phân loại | Hành động giữ dữ liệu | Server write |
| --- | --- | --- | --- |
| R1 sửa title, R2 sửa body | Thay đổi không chồng | Three-way merge B4/L2/S5 | CAS expected v5 ⇒ v6 nếu hợp lệ |
| R1 sửa body, R2 sửa body khác | Cùng trường khác giá trị | UI manual merge hoặc giữ hai note | Chỉ sau user decision và precondition |
| R1 và R2 cùng sửa archived=true | Hai thay đổi cùng giá trị | Xác nhận state và command outcome | Có thể không cần thêm write nếu contract cho phép |
| R2 stale v4, server hiện v5 | Version mismatch | Giữ B4/L2, GET S5, persist conflict | **Không** resend full R2 vô điều kiện |
| GET v5, server lên v6 trước PUT | Race trong resolution | Giữ decision draft, refetch/rebase | CAS expected 5 bị 412 |
| Response ACK mất sau R2 được commit | Retry ambiguous | Giữ cmd-r2 immutable, kiểm idempotency | Duplicate được dedup, không tạo v6 sai |
| Người dùng lưu R3 sau R2 | Local revision mới hơn | Guard ACK theo localRevision | Không ghi đè R3 |
| R1 xóa note, R2 sửa nội dung | Delete-vs-edit | Tombstone + restore as copy nếu được phép | Không tự hồi sinh ID cũ |
| A logout, B login trong Worker | Auth context changed | Command A blocked chờ A | Không gửi token B |
| Room conflict sau process death | Recovery | Load lại B4/L2/S5 từ Room | Đợi resolution |
| Server 503 | Temporary failure | Backoff/retry same command | Không thay payload/idempotency |
| Server 403 | Permission denied | Giữ local evidence đúng policy; thông báo | Không bypass auth |

### Quy tắc quyết định

**Một thao tác chỉ được coi “đã đồng bộ” khi có bằng chứng server chấp nhận đúng command/revision.** Một field hiện giống nhau trong hai bản không phải bằng chứng rằng toàn bộ outbox đã được ACK.

### Tại sao ba bản không đủ với bài toán nâng cao?

Three-way merge sử dụng B4/L2/S5 phù hợp case bài. Nếu ứng dụng có multi-author rich-text editing, move/delete paragraphs, attachments phức tạp hoặc hàng trăm thao tác đồng thời, có thể cần **operation log, OT/CRDT, version vectors** hoặc merge domain-specific. Không tự ép toàn bộ cấu trúc thành một hàm `equals()` trên JSON; giữ requirement **không mất thay đổi**, rồi chọn thuật toán phù hợp.

## 65. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| R2 expected v4, server v5 ⇒ PUT không điều kiện | R1 mất | OCC/CAS + three-way merge |
| Nhận server S5 rồi upsert Room note vô điều kiện | R2 mất | Preserve local projection và conflict snapshots |
| Sửa R2 basedOnVersion=5 sau 412 | Mất lịch sử/ý định | Tạo resolution command mới expected v5 |
| Chỉ lưu L và S, xóa B4 | Không xác định trường nào do ai đổi | Lưu base snapshot cho mỗi edit pending |
| Dùng last-edit timestamp để chọn thắng | Đồng hồ lệch, lost updates | Server version/ETag + explicit merge |
| Gộp body bằng nối chuỗi | Trùng/xáo nội dung | Review/merge theo change regions |
| Dùng title làm note identity | Hai note cùng title bị gộp | Composite accountId+noteId |
| Gọi `Result.retry()` vô hạn cho 412 | Queue kẹt, hao pin | Persist conflict và chờ resolution |
| Gọi `Result.success()` nghĩa note đã sync | UI báo xanh giả | Tách Worker outcome và command status |
| Retry với commandId mới sau timeout | Duplicate server writes | Same ID/payload, server idempotency |
| Dùng commandId cũ cho R3 payload mới | R3 bị dedup/mất | Immutable commands và ID mới |
| Giữ Room transaction qua HTTP | Lock contention/ANR | Hai DB transactions ngắn quanh network |
| Lưu note trước, outbox sau | Process death tạo pending edit mồ côi | Cùng Room transaction |
| ACK R2 overwrite localRevision R3 | Mất bản nháp mới | Conditional ACK và local revision guard |
| Token currentAccount thay cho owner A | Rò dữ liệu giữa tài khoản | Token theo command.accountId và server AuthZ |
| Delete conflict ngay khi nhấn Merge | Mất dữ liệu nếu mạng fail | Giữ tới local decision bền/server ACK |
| Tự hồi sinh server note đã deleted | Phá tombstone | Restore-as-copy theo quyền |
| Dùng `rememberSaveable` lưu toàn bộ conflict | Bundle lớn, data recovery sai | Room source of truth |
| Log body/title/token trong crash report | Rủi ro privacy | Structured telemetry đã redact |
| Chỉ test debug với mạng ổn định | Không thấy race/proc death | Release-like offline/integration/device tests |

### Một câu hỏi kiểm cuối

*Nếu tắt mạng ngay trước một transaction, giết process ngay sau một HTTP commit, rồi đổi tài khoản khi WorkManager được lên lịch lại — liệu có bản sửa nào biến mất hoặc bị gửi nhầm owner không?* Nếu chưa trả lời bằng tests và bằng chứng, chưa thể nói hệ thống đã “giữ cả hai” một cách đáng tin.

## 66. Tài liệu chính thức và liên hệ kiến trúc Android

1. [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, lazy writes, sync/queue, conflict resolution và WorkManager.
2. [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): repositories, source of truth và main-safe data operations.
3. [Android Developers — Room database](https://developer.android.com/training/data-storage/room): entities, DAOs và data integrity.
4. [Android Developers — Access data using DAOs](https://developer.android.com/training/data-storage/room/accessing-data): `@Transaction`, `Flow`, queries và concurrency.
5. [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): migration bảo toàn note/outbox/conflict.
6. [Android Developers — Test Room](https://developer.android.com/training/data-storage/room/testing-db): migration và DAO tests.
7. [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): WorkManager constraints, `Result.retry` và backoff.
8. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background work, lifecycle và reliability.
9. [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): observable state/StateFlow/Compose lifecycle.
10. [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): ViewModel/repository/UI state boundaries.
11. [MDN — If-Match request header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/If-Match): optimistic locking qua strong ETag.
12. [MDN — 412 Precondition Failed](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/412): từ chối update khi request precondition sai.
13. [MDN — HTTP conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests): lost update và compare-before-write.
14. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional requests, headers, status codes.

### Ghi chú về tính chính xác khi áp dụng

- Hướng dẫn Android offline-first mô tả **last-write-wins** như một chiến lược phổ biến, **không bắt buộc**. Bài này cố ý dùng optimistic concurrency + three-way merge vì yêu cầu là **giữ cả R1 và R2**, không bỏ bản sửa nào.
- HTTP `If-Match` sử dụng ETag do server cung cấp, không tự thiết kế chuỗi từ version. API numeric `expectedVersion` có thể trả 409 theo hợp đồng; ETag mismatch thường trả 412.
- Room `@Transaction` bảo đảm atomicity **cục bộ**, không tạo transaction xuyên server. WorkManager `Result.retry()`/backoff không tạo exactly-once server effects.
- Các class `ConflictRepository`, `CredentialProvider`, `UpdateResponse`, `SyncOutboxWorker`, endpoint `/api/v1/accounts/A/notes/n-42`, schema/version và fixtures trong bài là **tự định nghĩa để dạy**. Cần bổ sung Gradle dependencies, DI, HTTP adapters, Room converters, accessibility, testing infrastructure trước khi chạy.
- Không dùng hai phiên bản cùng note ID trong một account để “giữ hai ghi chú”; copy phải có note ID mới. Tất cả command/token/query phải giữ nguyên owner account.
- Trong bước soạn STEP 4 này **không chạy Gradle, emulator, backend tests hay kiểm thử đồng bộ thực tế**. Content QA và mở rộng bài quiz/interview/case study là các bước tiếp theo của quy trình.

## 67. Ghi nhớ

**R2 dựa trên phiên bản 4, nhưng máy chủ đã ở phiên bản 5** không phải lý do để xóa R2 hoặc cho phép R2 ghi đè phiên bản 5. Đây là **optimistic concurrency conflict**: server phải từ chối cập nhật dựa trên version cũ, client phải giữ **base B4, local R2 và server S5** để biết hai phía đã sửa gì.

Trong ví dụ chính, **R1 thay title**, **R2 thay body**, nên phép **three-way merge** giữ được hai thay đổi trong **một ghi chú**. Tạo lệnh giải quyết **mới** dựa trên S5 và gửi CAS expected v5; chỉ khi server ACK mới có **v6** và được báo đồng bộ. Nếu R1/R2 cùng sửa một field khác nhau, **không tự chọn bản thắng**: cho người dùng manual merge hoặc **giữ thành hai ghi chú có ID khác nhau** với lịch sử rõ ràng.

Về kỹ thuật Android, Room lưu **note + outbox + snapshot cần thiết trong transaction**, WorkManager xử lý lệnh có **idempotency key** và backoff, network chạy ngoài transaction, UI Compose/ViewModel đọc conflict từ **Room Flow**. ACK muộn không được ghi đè R3; timeout sau commit không được tạo duplicate; server v6 đến trước quyết định merge phải dẫn tới 412/rebase chứ không ghi đè; command của **A không được gửi với token B**.

**Bất biến cuối cùng:** sau offline, retry, đổi tài khoản, process death, nâng phiên Room và nhiều thiết bị cùng sửa, hệ thống vẫn có thể chứng minh **không mất R1, không mất R2, không gửi sai tài khoản và không thông báo “đã đồng bộ” khi chưa được server xác nhận**. Đây là tiêu chuẩn hoàn thiện sổ tay offline-first đáng tin cậy.
