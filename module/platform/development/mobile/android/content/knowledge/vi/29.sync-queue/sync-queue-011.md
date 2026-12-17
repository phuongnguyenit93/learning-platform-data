# Đối chiếu xung đột khi máy chủ và thiết bị cùng sửa N01

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **thay đổi cục bộ chưa đồng bộ**, **thay đổi trên máy chủ** và **xung đột thực sự** của ghi chú **N01**.
2. Lưu và sử dụng ba phiên bản **base – local – remote** để đối chiếu thay đổi, thay vì chỉ nhìn thời điểm cập nhật hoặc áp dụng *last-write-wins* vô điều kiện.
3. Gửi yêu cầu cập nhật có **ETag/If-Match** và hiểu lý do máy chủ trả **412 Precondition Failed**; phân biệt với **409 Conflict** và lỗi mạng.
4. Thiết kế **Room Entity, DAO, outbox và conflict snapshot** để giữ nguyên nội dung người dùng đang sửa khi kết nối mạng đứt hoặc máy chủ đã thay đổi.
5. Thực hiện **three-way merge** cho các trường độc lập, biết khi nào có thể hợp nhất tự động và khi nào phải yêu cầu người dùng giải quyết.
6. Giải quyết xung đột theo **transaction**, tạo lệnh mới với revision phù hợp, không vô tình gửi lại lệnh cũ hoặc ghi đè thay đổi trên máy chủ.
7. Tổ chức **WorkManager, Repository, ViewModel, StateFlow và Jetpack Compose** cho quy trình phát hiện – đối chiếu – hiển thị – lựa chọn – đồng bộ.
8. Kiểm thử tính đúng của **N01** bằng unit test, Room in-memory test và MockWebServer, cả khi có nhiều thiết bị, nhiều lần mất mạng và chuyển tài khoản.

## 1. Bài toán: hai nơi cùng sửa ghi chú N01

Ứng dụng sổ tay Android dùng Kotlin, Jetpack Compose, ViewModel, Room và WorkManager. Người dùng có ghi chú **N01** đã tải về thiết bị trước khi mất mạng.

Ở thời điểm ban đầu, **máy chủ và thiết bị đều có phiên bản 7**:

| Trường của N01 | Bản gốc chung — base, revision 7 |
| --- | --- |
| `noteId` | `N01` |
| `accountId` | `A` |
| `title` | `Kế hoạch học tập` |
| `body` | `Ôn Kotlin` |
| `ETag` | `"v7"` |
| Trạng thái local | `SYNCED` |

Sau đó hai nơi sửa độc lập:

- **Thiết bị Android** bị mất mạng, người dùng đổi `body` thành **“Ôn Kotlin và Flow”** và lưu vào Room. App tạo lệnh outbox **cmd-N01-A**, chờ gửi.
- **Máy chủ** nhận một chỉnh sửa khác từ trình duyệt, đổi `body` thành **“Ôn Kotlin và Room”**, tăng revision thành **8**, trả ETag mới `"v8"`.
- Android kết nối lại và gửi bản local dựa trên ETag `"v7"`. Máy chủ kiểm tra điều kiện phiên bản và trả **412**.

Đây là **xung đột cùng trường `body`**: hai phía đều sửa nội dung từ cùng một base, nhưng sửa thành hai giá trị khác nhau. Không thể khẳng định bản nào đúng hơn chỉ từ timestamp.

### Ba phiên bản cần giữ

| Trường | Base (v7) | Local (chưa gửi) | Remote (v8) |
| --- | --- | --- | --- |
| `title` | Kế hoạch học tập | Kế hoạch học tập | Kế hoạch học tập |
| `body` | Ôn Kotlin | Ôn Kotlin và Flow | Ôn Kotlin và Room |
| Metadata | ETag `"v7"` | Dựa trên `"v7"` | ETag `"v8"` |

**Không xóa bản local khi nhận 412.** Bản sửa của người dùng phải còn trong Room, cùng thông tin cần thiết để đối chiếu và chọn cách xử lý.

### Kết quả học tập cần phân biệt

- **Đã lưu trên thiết bị:** Room đã ghi bản sửa và lệnh cần đồng bộ.
- **Đang gửi:** Worker đã bắt đầu xử lý command; chưa chắc server nhận.
- **Có xung đột:** server từ chối bản cập nhật vì tiền điều kiện không khớp; đã thu thập snapshot để so sánh.
- **Đã giải quyết xung đột ở local:** người dùng chọn nội dung mong muốn, app tạo lệnh mới; **chưa chắc server đã nhận**.
- **Đã đồng bộ:** server ACK lệnh hợp lệ và trạng thái cuối được commit về Room.

## 2. Xung đột không phải mọi lần hai nơi sửa gần nhau

Hai phía có thể cùng chỉnh sửa một ghi chú nhưng **không nhất thiết xung đột ở cùng một trường**.

Ví dụ độc lập:

| Trường | Base v7 | Local | Remote v8 |
| --- | --- | --- | --- |
| `title` | Kế hoạch học tập | Kế hoạch học tập **tháng 12** | Kế hoạch học tập |
| `body` | Ôn Kotlin | Ôn Kotlin | Ôn Kotlin **và Room** |

Local chỉ sửa `title`, remote chỉ sửa `body`. Một thuật toán **three-way merge theo trường** có thể tạo:

```json
{
  "noteId": "N01",
  "title": "Kế hoạch học tập tháng 12",
  "body": "Ôn Kotlin và Room"
}
```

Nhưng **hợp nhất tự động chưa đồng nghĩa đã lưu trên server**: phải gửi bản đã hợp nhất với **ETag remote mới**, xử lý trường hợp remote thay đổi thêm trong khi đang gửi.

### Phân loại xung đột

| Tình huống | Ví dụ | Quyết định ban đầu |
| --- | --- | --- |
| Thay đổi **chỉ ở local** | Local sửa title, remote giữ title base | Có thể lấy title local |
| Thay đổi **chỉ ở remote** | Remote sửa body, local giữ body base | Có thể lấy body remote |
| Cả hai sửa **cùng giá trị** | Local và remote cùng đặt title giống hệt | Không xung đột theo giá trị |
| Cả hai sửa **khác giá trị** | Local body = Flow, remote body = Room | Cần quyết định hoặc chiến lược merge rõ |
| Remote **xóa ghi chú**, local **sửa** | N01 bị xóa trên web khi Android đang offline | Xung đột xóa – sửa, không tự phục hồi/xóa |
| Trạng thái server không rõ | Client timeout sau PUT | **Chưa thể kết luận** xung đột; cần đối soát request |
| Không có quyền | Server trả 403 | Lỗi ủy quyền, không phải three-way merge |
| Server tạm lỗi | 503/timeout | Lỗi khả dụng, không tự ghi đè hay xóa N01 |

**Giới hạn:** so sánh theo từng trường chỉ phù hợp khi các trường có thể hợp nhất độc lập. Hai thay đổi không cùng trường vẫn có thể **mâu thuẫn về ngữ nghĩa** (ví dụ title nói “Công việc đã hoàn tất” nhưng body nói “Chưa bắt đầu”). Với dữ liệu pháp lý, tài chính hay tài liệu cần tính toàn vẹn cao, có thể yêu cầu xác nhận thủ công ngay cả khi algorithm trả kết quả ghép.

## 3. Dòng thời gian N01 và thời điểm phát hiện xung đột

```mermaid
sequenceDiagram
    participant U as Người dùng Android
    participant DB as Room
    participant W as WorkManager
    participant API as Máy chủ
    participant WEB as Trình duyệt

    Note over DB,API: N01 ở base revision 7 / ETag v7
    U->>DB: Sửa body="Ôn Kotlin và Flow"
    DB->>DB: Commit N01 PENDING + cmd-N01-A
    DB-->>U: Đã lưu trên thiết bị
    WEB->>API: Sửa body="Ôn Kotlin và Room"
    API->>API: Revision 8 / ETag v8
    W->>DB: Claim cmd-N01-A
    W->>API: PUT N01, If-Match: "v7"
    API-->>W: 412 Precondition Failed
    W->>API: GET N01 / fetch latest
    API-->>W: Remote v8 + ETag "v8"
    W->>DB: Transaction lưu conflict snapshot
    DB-->>U: Có xung đột N01
    U->>DB: Chọn cách giải quyết
    DB->>DB: Commit lựa chọn + command mới
    W->>API: PUT N01, If-Match: "v8"
    API-->>W: 200 / ETag "v9" (nếu thành công)
    W->>DB: Commit ACK, chỉ SYNCED khi hết lệnh chờ
```

**Không xem sơ đồ như bảo đảm request cuối luôn thành công.** Nếu trình duyệt sửa N01 lần nữa giữa `GET` và `PUT` mới, server có thể tiếp tục trả 412 với ETag v9/v10. Ứng dụng phải có giới hạn thử và cơ chế quay lại đối chiếu.

### Tại sao phải lưu snapshot conflict trong Room?

Người dùng có thể:

- Rời màn hình để gọi điện.
- Đưa ứng dụng xuống nền khi chưa chọn giải pháp.
- Mất mạng trở lại.
- Bị hệ thống kết thúc tiến trình.
- Mở lại ứng dụng vài giờ sau.

Nếu chỉ giữ bản remote trong biến ViewModel, ngữ cảnh để giải quyết xung đột có thể mất. Lưu cả **base, local, remote, ETag và commandId** trong Room giúp tiếp tục quy trình một cách có kiểm soát.

## 4. Hợp đồng API minh họa: GET, PUT, If-Match và ETag

Bài dùng một API ghi chú **giả định**; tên host chỉ minh họa, không phải endpoint dịch vụ thật.

### 4.1. Đọc N01 cùng phiên bản

```http
GET /v1/notes/N01 HTTP/1.1
Host: api.notes.example
Authorization: Bearer <test-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v7"

{
  "id": "N01",
  "title": "Kế hoạch học tập",
  "body": "Ôn Kotlin",
  "revision": 7
}
```

**ETag là opaque validator**: ở ví dụ này tên `"v7"` khiến revision dễ hiểu, nhưng production client không được tự tạo ETag bằng cách nối `v` và số. Giá trị dùng trong `If-Match` phải được lấy từ server; phân biệt strong/weak ETag theo hợp đồng.

### 4.2. Gửi bản local dựa trên v7

```http
PUT /v1/notes/N01 HTTP/1.1
Authorization: Bearer <test-token>
Content-Type: application/json
If-Match: "v7"
Idempotency-Key: cmd-N01-A

{
  "title": "Kế hoạch học tập",
  "body": "Ôn Kotlin và Flow"
}
```

Nếu máy chủ hiện đã có ETag `"v8"`, theo hợp đồng của ví dụ nó trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json
ETag: "v8"

{
  "error": {
    "code": "NOTE_VERSION_CONFLICT",
    "message": "Ghi chú đã được cập nhật trên máy chủ.",
    "requestId": "req-n01-conflict"
  }
}
```

Máy chủ không chấp nhận ghi đè bằng payload dựa trên v7. Ứng dụng dùng **GET được xác thực** để lấy bản remote phù hợp quyền truy cập và lưu snapshot xung đột.

### 4.3. Sau khi giải quyết xung đột

Nếu người dùng chọn giữ local `body="Ôn Kotlin và Flow"`, app **không xóa If-Match**. Nó tạo một thao tác ghi mới dựa trên snapshot remote mới:

```http
PUT /v1/notes/N01 HTTP/1.1
Authorization: Bearer <test-token>
Content-Type: application/json
If-Match: "v8"
Idempotency-Key: cmd-N01-resolve-1

{
  "title": "Kế hoạch học tập",
  "body": "Ôn Kotlin và Flow"
}
```

Một phản hồi thành công **giả định**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v9"

{
  "id": "N01",
  "title": "Kế hoạch học tập",
  "body": "Ôn Kotlin và Flow",
  "revision": 9
}
```

**Tại sao commandId mới?** Vì đây là **quyết định nghiệp vụ mới** sau khi người dùng xử lý xung đột; payload/tiền điều kiện đã khác lệnh cũ. Trong khi đó, **retry của cùng một lệnh đã tạo** phải giữ nguyên commandId/idempotency key và payload.

### 4.4. Phân biệt status đúng nghĩa

| HTTP status hoặc lỗi | Đọc hiểu | Hành vi với N01 |
| --- | --- | --- |
| 200/204 có ACK hợp lệ | Lệnh được xác nhận theo contract | Commit trạng thái tương ứng; 204 cần quy ước nhận ETag/revision hoặc bước đối soát |
| **412** | `If-Match` không còn khớp | Thu remote snapshot và đối chiếu; giữ sửa local |
| **409** | Xung đột quy tắc nghiệp vụ khác | Giữ local, xử lý theo `error.code` |
| 401 | Cần xác thực | Park lệnh hoặc refresh token theo chính sách |
| 403 | Không có quyền | Không hiển thị remote data trái quyền; không retry vô hạn |
| 404 | Không thấy N01 theo quyền/định danh | Xác định xóa–sửa hay không có quyền công bố; không tự xóa local |
| 422 | Payload không hợp lệ | Giữ nội dung, cần người dùng sửa hoặc khắc phục bug |
| 429, 503 | Quá tải/tạm không sẵn sàng | Giữ hàng đợi, backoff/Retry-After |
| IOException, timeout | Không có response chắc chắn | Đối soát/idempotency, không tự tạo lệnh mới |
| 2xx body thiếu trường bắt buộc | Phản hồi không đủ để ACK | Không đánh dấu SYNCED giả |

## 5. Snapshot base: điều kiện để biết ai đã sửa gì

Chỉ có **local** và **remote** là không đủ để quyết định một cách có căn cứ.

Ví dụ:

```text
Local title : "Kế hoạch tháng 12"
Remote title: "Kế hoạch học tập"
```

Có thể local sửa title, cũng có thể remote sửa title ngược lại từ một base khác. Phải biết **base** là gì.

### Quy ước ba phiên bản

- **Base:** snapshot cuối cùng mà client và server đã thống nhất trước khi bắt đầu các thao tác local đang chờ. Lưu cùng ETag/revision.
- **Local:** trạng thái người dùng muốn có trên thiết bị; Room là nguồn đọc giao diện. Có thể có thay đổi sau khi command đã được tạo.
- **Remote:** snapshot mới nhất được máy chủ trả về **trong quá trình đối chiếu** và được lưu cùng ETag của nó.

Khi đã có ba phiên bản, ta có thể tính:

```text
changedLocal(field)  = local[field]  != base[field]
changedRemote(field) = remote[field] != base[field]
```

Quy tắc cơ bản:

1. Hai bên bằng nhau → chọn giá trị đó.
2. Local bằng base → chỉ remote thay đổi → chọn remote.
3. Remote bằng base → chỉ local thay đổi → chọn local.
4. Local khác base, remote khác base và local khác remote → **xung đột cùng trường**.

**Không dùng timestamp thiết bị để mặc nhiên chọn bên thắng.** Đồng hồ thiết bị có thể sai và thời điểm lưu không chứng minh ý định của người dùng.

### Base không được cập nhật khi local chỉ vừa lưu

Một lỗi thường gặp là làm:

```kotlin
note.copy(
    body = newBody,
    baseBody = newBody // SAI: chưa được server xác nhận
)
```

Nếu base bị cập nhật theo local, three-way merge sẽ hiểu nhầm bản sửa chưa gửi thành dữ liệu server từng xác nhận. Khi nhận remote v8, bạn có thể vô tình chọn remote và đánh mất ý định cục bộ.

**Đúng:** giữ base v7 và base ETag `"v7"` tới khi server ACK phù hợp hoặc khi bắt đầu một hành động giải quyết xung đột được kiểm soát.

## 6. Thuật toán three-way merge thuần Kotlin

Bắt đầu bằng model đơn giản:

```kotlin
data class NoteText(
    val title: String,
    val body: String
)

sealed interface FieldMerge {
    data class Value(val text: String) : FieldMerge

    data class Conflict(
        val base: String,
        val local: String,
        val remote: String
    ) : FieldMerge
}

fun mergeField(
    base: String,
    local: String,
    remote: String
): FieldMerge = when {
    local == remote -> FieldMerge.Value(local)
    local == base -> FieldMerge.Value(remote)
    remote == base -> FieldMerge.Value(local)
    else -> FieldMerge.Conflict(
        base = base,
        local = local,
        remote = remote
    )
}
```

Cho kết quả đầy đủ:

```kotlin
data class NoteMergePlan(
    val title: FieldMerge,
    val body: FieldMerge
) {
    val hasConflict: Boolean
        get() = title is FieldMerge.Conflict ||
            body is FieldMerge.Conflict

    fun autoMergedOrNull(): NoteText? {
        val t = title as? FieldMerge.Value ?: return null
        val b = body as? FieldMerge.Value ?: return null
        return NoteText(t.text, b.text)
    }
}

fun compareVersions(
    base: NoteText,
    local: NoteText,
    remote: NoteText
): NoteMergePlan = NoteMergePlan(
    title = mergeField(base.title, local.title, remote.title),
    body = mergeField(base.body, local.body, remote.body)
)
```

### Áp dụng cho N01 có xung đột

```kotlin
val base = NoteText(
    title = "Kế hoạch học tập",
    body = "Ôn Kotlin"
)
val local = base.copy(body = "Ôn Kotlin và Flow")
val remote = base.copy(body = "Ôn Kotlin và Room")

val plan = compareVersions(base, local, remote)

check(plan.hasConflict)
check(plan.autoMergedOrNull() == null)
check(plan.body is FieldMerge.Conflict)
```

**Diễn giải:** title không xung đột; body cần người dùng xác nhận hoặc giải pháp domain riêng.

### Áp dụng cho N01 khi sửa ở hai trường khác nhau

```kotlin
val base = NoteText("Kế hoạch học tập", "Ôn Kotlin")
val local = base.copy(title = "Kế hoạch tháng 12")
val remote = base.copy(body = "Ôn Kotlin và Room")

val plan = compareVersions(base, local, remote)

check(!plan.hasConflict)
check(
    plan.autoMergedOrNull() == NoteText(
        title = "Kế hoạch tháng 12",
        body = "Ôn Kotlin và Room"
    )
)
```

**Giới hạn của thuật toán:**

- So sánh `String` theo giá trị chính xác; khác khoảng trắng, chữ hoa hoặc định dạng vẫn là khác.
- Không xử lý xung đột **bên trong cùng chuỗi body** (ví dụ hai bên sửa hai đoạn khác nhau). Muốn hợp nhất theo đoạn, cần thuật toán text diff/merge đáng tin và kiểm thử tình huống phức tạp.
- Không tự phân biệt xóa–sửa, attachment, thứ tự phần tử, tag, bảng phụ và metadata không có trong `NoteText`.
- Không tự gửi API hoặc cập nhật Room. Nó chỉ là **bước đối chiếu thuần**, dễ test.
- Kể cả khi `autoMergedOrNull()` khác null, vẫn cần kiểm ngữ nghĩa và gửi bản mới dựa trên **ETag remote**, có xử lý race 412 tiếp theo.

## 7. Những bất biến không được phá khi N01 xung đột

Một hệ thống đồng bộ đáng tin phải giữ các quy tắc sau:

- **I1 — N01 luôn có owner:** mọi truy vấn/command gắn với đúng `accountId`. Người dùng B không được nhìn snapshot N01 của A.
- **I2 — Bản local không mất khi API lỗi:** không DELETE hoặc overwrite nội dung cục bộ chỉ vì 412/409/timeout.
- **I3 — Base xác thực:** ETag/revision của base có nguồn từ ACK server, không lấy từ clock điện thoại.
- **I4 — Một command, một idempotency key:** retry cùng command không tự sinh ID mới.
- **I5 — Xung đột bền vững:** lưu base/local/remote cùng command và remote ETag trong Room.
- **I6 — Command bị conflict không tự gửi tiếp:** trạng thái CONFLICT được park tới khi có quyết định phù hợp.
- **I7 — Không bỏ qua lệnh phụ thuộc:** một UPDATE mới không được vượt một CREATE hay conflict của cùng N01.
- **I8 — Không cho ACK cũ ghi đè mới:** response của lệnh trước không được thay title/body được người dùng sửa sau đó.
- **I9 — Xử lý xung đột tạo hành động mới:** quyết định sau khi đọc remote mới được lưu local trước, rồi phát command mới có base ETag mới.
- **I10 — Không tự nhận SYNCED:** chỉ khi ACK hợp lệ được commit và không còn thay đổi local chưa gửi.
- **I11 — Transaction nhất quán:** dữ liệu ghi chú, conflict snapshot và trạng thái outbox phải chuyển cùng nhau trong các mốc nghiệp vụ nguyên tử.
- **I12 — Không giả exactly-once:** WorkManager có thể chạy lại; tính idempotent phải được backend và tầng client phối hợp.

Một app chỉ “hiển thị hai đoạn text để người dùng chọn” nhưng xóa command cũ hoặc ghi SYNCED ngay sau khi chọn **chưa giải quyết xong xung đột**.

## 8. Room schema: giữ bản ghi chính, outbox và conflict snapshot

Ví dụ này dùng N01 là ID ghi chú **trong phạm vi tài khoản A**. Để nhiều tài khoản cùng có ID `N01` mà không ghi đè nhau, bảng notes và note_conflicts có khóa kết hợp `(accountId, noteId)`.

### 8.1. Bản ghi ghi chú

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "syncState"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val baseTitle: String,
    val baseBody: String,
    val baseEtag: String,
    val baseRevision: Long,
    val syncState: String, // SYNCED | PENDING | CONFLICT
    val localEditVersion: Long
)
```

- `title/body` là bản **local hiện tại**, dùng để render và sửa.
- `baseTitle/baseBody/baseEtag` là snapshot server đã được xác nhận trước thao tác local chưa gửi.
- `baseRevision` là metadata phụ trợ của ví dụ; nguồn HTTP precondition thực là `baseEtag`.
- `localEditVersion` tăng sau mỗi lần local edit để phát hiện thao tác/response đến muộn.
- `syncState` chỉ là trạng thái tổng hợp; outbox vẫn là nguồn sự thật về lệnh cụ thể.

Với một ghi chú **chưa từng sync**, không thể giả định `baseEtag` có giá trị. Ứng dụng thực tế cần trạng thái tạo mới riêng và có thể để `baseEtag` nullable. Bài tập N01 **đã đồng bộ revision 7**, nên trường base ETag là bắt buộc trong ví dụ.

### 8.2. Hàng đợi lệnh UPDATE

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "outbox_commands",
    indices = [
        Index(value = ["commandId"], unique = true),
        Index(value = ["accountId", "noteId", "sequence"])
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey(autoGenerate = true)
    val sequence: Long = 0L,
    val commandId: String,
    val accountId: String,
    val noteId: String,
    val commandType: String,
    val payloadVersion: Int,
    val payloadTitle: String,
    val payloadBody: String,
    val baseEtag: String,
    val status: String, // PENDING | SENDING | CONFLICT | DONE | SUPERSEDED
    val createdAtMillis: Long
)
```

**Command lưu payload theo thời điểm bấm Lưu.** Nếu người dùng sửa N01 thêm trong khi Worker đang gửi, không thay `payloadTitle/payloadBody` của lệnh đã claim. Lệnh tiếp theo mang snapshot mới và phải chờ điều kiện version/thứ tự phù hợp.

Dữ liệu bài này chỉ gồm UPDATE cho N01 đã có remote ID. Với CREATE/DELETE, cần payload, precondition, idempotency và quy tắc xóa riêng.

### 8.3. Snapshot xung đột

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "note_conflicts",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteConflictEntity(
    val accountId: String,
    val noteId: String,
    val commandId: String,

    val baseTitle: String,
    val baseBody: String,
    val baseEtag: String,

    val localTitle: String,
    val localBody: String,
    val observedLocalEditVersion: Long,

    val remoteTitle: String,
    val remoteBody: String,
    val remoteEtag: String,
    val remoteRevision: Long,

    val detectedAtMillis: Long
)
```

Snapshot trong bảng này giúp người dùng mở lại màn hình sau process death. Nó không thay thế note local: nếu người dùng tiếp tục gõ trong khi conflict đang hiển thị, ViewModel phải kiểm `localEditVersion` và xây lại lựa chọn trên dữ liệu mới nhất trước khi commit.

**Không dùng `remoteEtag` của tài khoản A cho một request của tài khoản B.** Mọi thao tác phải scope theo cả account và note ID.

## 9. DAO: quan sát N01 và chuyển trạng thái có điều kiện

DAO ghi chú:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observe(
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
    suspend fun getOnce(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

DAO outbox:

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(command: OutboxCommandEntity)

    @Query(
        """
        SELECT * FROM outbox_commands
        WHERE accountId = :accountId
          AND status = 'PENDING'
        ORDER BY sequence ASC
        LIMIT 1
        """
    )
    suspend fun firstPending(
        accountId: String
    ): OutboxCommandEntity?

    @Query(
        """
        SELECT * FROM outbox_commands
        WHERE accountId = :accountId AND commandId = :commandId
        LIMIT 1
        """
    )
    suspend fun getById(
        accountId: String,
        commandId: String
    ): OutboxCommandEntity?

    @Query(
        """
        UPDATE outbox_commands
        SET status = 'SENDING'
        WHERE accountId = :accountId
          AND commandId = :commandId
          AND status = 'PENDING'
        """
    )
    suspend fun claimPending(
        accountId: String,
        commandId: String
    ): Int

    @Query(
        """
        UPDATE outbox_commands
        SET status = :nextStatus
        WHERE accountId = :accountId
          AND commandId = :commandId
          AND status = :expectedStatus
        """
    )
    suspend fun moveStatus(
        accountId: String,
        commandId: String,
        expectedStatus: String,
        nextStatus: String
    ): Int

    @Query(
        """
        SELECT COUNT(*) FROM outbox_commands
        WHERE accountId = :accountId AND noteId = :noteId
          AND status IN ('PENDING','SENDING','CONFLICT')
        """
    )
    suspend fun unresolvedForNote(
        accountId: String,
        noteId: String
    ): Int
}
```

**Cẩn trọng:** `firstPending()` chưa kiểm các lệnh SENDING/CONFLICT nằm trước theo `sequence`. Đây là DAO thành phần, **không được dùng một mình để gửi HTTP**. Processor phải kiểm thứ tự, dependency, claim nguyên tử và recovery sau crash. Phần đồng bộ sẽ bổ sung giới hạn này.

DAO conflict:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteConflictDao {
    @Query(
        """
        SELECT * FROM note_conflicts
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observe(
        accountId: String,
        noteId: String
    ): Flow<NoteConflictEntity?>

    @Query(
        """
        SELECT * FROM note_conflicts
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun getOnce(
        accountId: String,
        noteId: String
    ): NoteConflictEntity?

    @Upsert
    suspend fun upsert(conflict: NoteConflictEntity)

    @Query(
        """
        DELETE FROM note_conflicts
        WHERE accountId = :accountId AND noteId = :noteId
          AND commandId = :commandId
        """
    )
    suspend fun deleteForCommand(
        accountId: String,
        noteId: String,
        commandId: String
    ): Int
}
```

### Tại sao để Room phát Flow cho màn đối chiếu?

- Người dùng có thể rời màn hình và quay lại.
- WorkManager có thể ghi remote snapshot mới.
- Người dùng có thể sửa nội dung local từ màn khác.
- Khi conflict được giải quyết trong transaction, query Flow tự phát trạng thái mới.

Tuy nhiên **Flow phát một snapshot kết quả**, không đảm bảo mỗi lệnh SQL có đúng một emission. Không kích hoạt hành động ghi hoặc gọi API vô điều kiện trong mỗi collector emission.

## 10. Database chung và điều kiện khởi tạo

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        OutboxCommandEntity::class,
        NoteConflictEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
    abstract fun conflictDao(): NoteConflictDao
}
```

**Version 1** ở đây chỉ mô tả một **schema học tập độc lập** của N01. Nếu ứng dụng thực tế đã có Room database v1/v2 khác, phải dùng version hiện tại và **migration** bảo toàn notes, draft, outbox, conflict; không hạ version hoặc bật destructive migration để bỏ dữ liệu offline.

Một database instance được tạo qua DI/application scope; không gọi `Room.databaseBuilder()` trong mỗi lần Compose recomposition. Room sử dụng compiler/KSP hoặc cấu hình tương ứng theo version dự án, cùng thư viện Flow/WorkManager đã cài. Các ví dụ tiếp theo giả định đã inject `NotebookDatabase` này.

## 11. Lưu chỉnh sửa local và outbox trong cùng transaction

Khi đang ngoại tuyến, người dùng sửa N01. Việc lưu ở thiết bị **không được chờ server**. Repository cập nhật note local và tạo command UPDATE trong một transaction.

```kotlin
import androidx.room.withTransaction
import java.util.UUID

class NoteLocalWriter(
    private val db: NotebookDatabase
) {
    suspend fun saveEdit(
        accountId: String,
        noteId: String,
        newTitle: String,
        newBody: String,
        nowMillis: Long
    ): String {
        require(accountId.isNotBlank())
        require(noteId == "N01") // Chỉ để nhấn mạnh dữ liệu bài học.
        require(newTitle.isNotBlank())

        val commandId = UUID.randomUUID().toString()

        db.withTransaction {
            val note = requireNotNull(
                db.noteDao().getOnce(accountId, noteId)
            ) { "N01 không tồn tại trong tài khoản." }

            check(note.syncState != "CONFLICT") {
                "Hãy lưu bản nháp và giải quyết xung đột trước."
            }

            db.noteDao().upsert(
                note.copy(
                    title = newTitle.trim(),
                    body = newBody,
                    syncState = "PENDING",
                    localEditVersion = note.localEditVersion + 1
                    // Giữ nguyên toàn bộ baseTitle/baseBody/baseEtag!
                )
            )

            db.outboxDao().insert(
                OutboxCommandEntity(
                    commandId = commandId,
                    accountId = accountId,
                    noteId = noteId,
                    commandType = "UPDATE",
                    payloadVersion = 1,
                    payloadTitle = newTitle.trim(),
                    payloadBody = newBody,
                    baseEtag = note.baseEtag,
                    status = "PENDING",
                    createdAtMillis = nowMillis
                )
            )
        }

        return commandId
    }
}
```

**Giải thích:**

- Mốc **“Đã lưu trên thiết bị”** chỉ được đưa ra sau khi `withTransaction()` trả thành công.
- Nếu thêm command thất bại, SQLite rollback cả thay đổi note.
- **Base không đổi** khi người dùng mới sửa local.
- Command chứa bản sao nội dung cần gửi; Worker không lấy tùy tiện nội dung mới nhất từ NoteEntity rồi gửi dưới commandId cũ.
- Việc gán `noteId == "N01"` chỉ phục vụ bài tập cố định; Repository tổng quát nên nhận ID bất kỳ thuộc đúng tài khoản.
- Nếu N01 đang CONFLICT, snippet ngăn ghi thêm command để tránh nhiều lệnh chồng chéo. Ứng dụng thật có thể cho tiếp tục nhập vào **bảng draft**; sau khi đối chiếu, người dùng mới xác nhận lệnh mới.
- Nếu đã có nhiều command PENDING của N01, hệ thống phải xử lý theo thứ tự và **rebase tiền điều kiện** sau mỗi ACK; không tự gửi song song các PUT cùng ghi chú.

### Nếu mạng mất giữa lúc nhấn Lưu

Không liên quan đến kết quả transaction cục bộ: Room vẫn ghi nếu storage hoạt động. Khi có mạng, WorkManager sẽ cố gửi hàng đợi. Lỗi lập lịch Worker cũng **không xóa bản lưu local**: cần cơ chế quét outbox chưa xử lý khi ứng dụng khởi động hoặc kết thúc một lượt xử lý.

### Không tạo command mới cho cùng một lần retry

Nếu người dùng nhấn Lưu **một lần**, tạo một `commandId`. Worker retry command đó với ID/payload cũ. Không tái gọi `saveEdit()` khi một request timeout: hành động đó tạo command mới và làm lịch sử khó đối soát.

## 12. Xử lý queue theo thứ tự và claim có điều kiện

Trước khi gửi N01, Worker phải đảm bảo không có command trước đó đang **SENDING, CONFLICT hoặc RECONCILE**. Một queue đơn giản xử lý tuần tự theo account là đủ cho bài học.

Bổ sung vào **cùng interface OutboxDao**, không tạo interface trùng:

```kotlin
@Query(
    """
    SELECT * FROM outbox_commands
    WHERE accountId = :accountId
      AND status IN ('PENDING','SENDING','CONFLICT','RECONCILE')
    ORDER BY sequence ASC
    LIMIT 1
    """
)
suspend fun firstUnresolved(
    accountId: String
): OutboxCommandEntity?

@Query(
    """
    UPDATE outbox_commands
    SET baseEtag = :newEtag
    WHERE accountId = :accountId
      AND noteId = :noteId
      AND sequence > :afterSequence
      AND status = 'PENDING'
      AND baseEtag = :oldEtag
    """
)
suspend fun rebaseLaterPending(
    accountId: String,
    noteId: String,
    afterSequence: Long,
    oldEtag: String,
    newEtag: String
): Int
```

Ví dụ hàm claim an toàn hơn việc query rồi gửi trực tiếp:

```kotlin
import androidx.room.withTransaction

sealed interface ClaimResult {
    data object QueueEmpty : ClaimResult
    data object Blocked : ClaimResult

    data class Claimed(
        val command: OutboxCommandEntity
    ) : ClaimResult
}

suspend fun claimNext(
    db: NotebookDatabase,
    accountId: String
): ClaimResult = db.withTransaction {
    val first = db.outboxDao().firstUnresolved(accountId)
        ?: return@withTransaction ClaimResult.QueueEmpty

    if (first.status != "PENDING") {
        return@withTransaction ClaimResult.Blocked
    }

    val changed = db.outboxDao()
        .claimPending(accountId, first.commandId)

    if (changed != 1) {
        ClaimResult.Blocked
    } else {
        ClaimResult.Claimed(
            first.copy(status = "SENDING")
        )
    }
}
```

**Tính đúng của ví dụ:** `firstUnresolved()` và `claimPending()` được gọi trong **cùng Room transaction**, và lệnh `UPDATE` kiểm trạng thái cũ. Nếu hai Worker cùng tìm một command, chỉ một bên được phép claim thành công theo SQLite transaction và điều kiện.

**Giới hạn cần bổ sung trong sản phẩm:** khóa/lease cho command SENDING, phục hồi sau process death, nhiều process, policy cho command nhiều tài khoản, và cơ chế phát hiện lệnh nào bị block do 401, 412 hay timeout. `ExistingWorkPolicy.KEEP` giúp hạn chế lập lịch trùng nhưng không phải khóa distributed trên server.

### Vì sao không gửi nhiều UPDATE N01 song song?

Nếu gửi cmd-1 từ base v7 và cmd-2 cũng từ base v7 cùng lúc, server có thể nhận cmd-2 trước, ACK revision 8; cmd-1 sau đó nhận 412 hoặc ghi sai ý định. Đối với một ghi chú, phải **serialize** những thao tác cần thứ tự.

Khi cmd-1 được ACK, Repository có thể cập nhật `baseEtag` của các **lệnh PENDING phía sau** từ ETag đã biết sang ETag mới trong cùng transaction. Điều này chỉ hợp lệ nếu:

- Các lệnh thực sự cùng chuỗi thao tác cục bộ của N01.
- Chưa có lệnh phía sau ở trạng thái SENDING.
- Server vừa ACK đúng request ở vị trí trước trong chuỗi.
- Mọi lệnh khác chưa được xử lý có quy tắc phụ thuộc rõ ràng.

Nếu một command đã CONFLICT, không tự rebase hàng loạt rồi gửi tiếp.

## 13. Khi nhận 412: lấy remote snapshot và ghi conflict bền vững

### Hai bước ngoài và trong transaction

1. Worker gửi PUT N01 bằng `If-Match` của command; nhận **412** theo contract.
2. Trước khi kết luận là một conflict mới, xác định **request trước đó có thể đã được xử lý nhưng mất ACK** hay không. Nếu có idempotency/operation lookup, đối soát theo `commandId`.
3. Nếu đúng là tiền điều kiện stale, gửi GET N01 với quyền của account A, lấy **remote snapshot và ETag**.
4. Mở transaction Room, kiểm command còn đúng trạng thái, đọc **local mới nhất**, lưu conflict snapshot và chuyển command/note sang CONFLICT.
5. UI quan sát Room và hiển thị màn đối chiếu.

**Không gọi GET trong `db.withTransaction()`**: mạng có thể timeout hoặc mất kết nối, làm giữ SQLite transaction lâu.

### DTO snapshot server

```kotlin
data class RemoteNoteSnapshot(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val etag: String,
    val revision: Long
)
```

Một hàm lưu conflict sau khi đã GET và xác minh response:

```kotlin
import androidx.room.withTransaction

suspend fun recordConflict(
    db: NotebookDatabase,
    commandId: String,
    remote: RemoteNoteSnapshot,
    nowMillis: Long
) {
    require(remote.noteId == "N01")
    require(remote.etag.isNotBlank())
    require(remote.revision > 0)

    db.withTransaction {
        val command = requireNotNull(
            db.outboxDao().getById(
                remote.accountId,
                commandId
            )
        )

        check(command.noteId == remote.noteId)
        check(command.status == "SENDING")

        val note = requireNotNull(
            db.noteDao().getOnce(
                remote.accountId,
                remote.noteId
            )
        )

        // Lưu local MỚI NHẤT, không ghi đè bằng payload cũ.
        db.conflictDao().upsert(
            NoteConflictEntity(
                accountId = remote.accountId,
                noteId = remote.noteId,
                commandId = command.commandId,

                baseTitle = note.baseTitle,
                baseBody = note.baseBody,
                baseEtag = command.baseEtag,

                localTitle = note.title,
                localBody = note.body,
                observedLocalEditVersion = note.localEditVersion,

                remoteTitle = remote.title,
                remoteBody = remote.body,
                remoteEtag = remote.etag,
                remoteRevision = remote.revision,
                detectedAtMillis = nowMillis
            )
        )

        check(
            db.outboxDao().moveStatus(
                remote.accountId,
                commandId,
                expectedStatus = "SENDING",
                nextStatus = "CONFLICT"
            ) == 1
        )

        db.noteDao().upsert(
            note.copy(syncState = "CONFLICT")
        )
    }
}
```

### Bất biến và giới hạn

- `command.baseEtag` chứa precondition mà PUT đã sử dụng. Ví dụ giả định `note.baseTitle/baseBody` vẫn là snapshot tương ứng với precondition đó; nếu hệ thống có nhiều lệnh được rebase, **phải lưu riêng base snapshot theo từng command** hoặc bảo đảm thứ tự/metadata khớp. Không ghép một ETag cũ với nội dung base mới.
- Khi GET remote thất bại vì 503/mất mạng, **không tự gán conflict với remote rỗng**. Command cần vào trạng thái chờ đối soát/retry fetch và vẫn giữ bản local.
- Nếu bản local đã thay đổi khi GET đang chạy, hàm đọc lại `localEditVersion` trong transaction. UI giải quyết conflict phải tiếp tục kiểm version này.
- Nếu có conflict snapshot cũ và người dùng đã có quyết định khác trong lúc GET trả về, không được blind upsert; phải kiểm **commandId**, trạng thái note và vòng đời yêu cầu. Ví dụ tập trung vào một lần phát hiện conflict của N01.
- Khi server trả 403/404, không gán nội dung remote được truy vấn bằng token tài khoản khác vào conflict của A.
- **Đừng log title/body của N01** vào telemetry có thể lộ dữ liệu người dùng.

## 14. Đối chiếu tự động và thao tác cần người dùng

Sau khi conflict snapshot tồn tại, ViewModel có thể chạy `compareVersions()` ở mục 6:

```kotlin
fun planFromConflict(conflict: NoteConflictEntity): NoteMergePlan =
    compareVersions(
        base = NoteText(
            conflict.baseTitle,
            conflict.baseBody
        ),
        local = NoteText(
            conflict.localTitle,
            conflict.localBody
        ),
        remote = NoteText(
            conflict.remoteTitle,
            conflict.remoteBody
        )
    )
```

Với N01 có hai thay đổi khác nhau ở `body`, `plan.hasConflict` là `true`.

### Cách ứng dụng nên trình bày

| Thành phần UI | Nội dung với N01 |
| --- | --- |
| Tiêu đề | “Ghi chú N01 có thay đổi từ hai nơi” |
| Bản trên thiết bị | Body: “Ôn Kotlin và Flow” |
| Bản trên máy chủ | Body: “Ôn Kotlin và Room” |
| Bản gốc | Body: “Ôn Kotlin” — giúp người dùng nhận ra khác biệt |
| Lựa chọn 1 | Giữ bản trên thiết bị, gửi lại dựa trên phiên bản server mới |
| Lựa chọn 2 | Dùng bản trên máy chủ, bỏ **ý định sửa local** sau khi người dùng xác nhận |
| Lựa chọn 3 | Tự chỉnh/hợp nhất nội dung và lưu lựa chọn mới |
| Tác vụ phụ | “Để sau” — giữ snapshot/command ở trạng thái CONFLICT |

**Đừng đặt hai nút mơ hồ “Ghi đè” và “Hủy”** mà không cho biết bên nào được giữ. Lựa chọn có thể phá hủy nội dung cần được diễn giải rõ và có thể yêu cầu xác nhận.

### Auto-merge khi không có trường xung đột

Nếu thuật toán trả đủ giá trị, ứng dụng có thể đề xuất bản hợp nhất sẵn. Tuy nhiên cần phân biệt:

- **Đề xuất tự động**: đã có nội dung hợp nhất local để người dùng xem.
- **Chấp nhận đề xuất**: một quyết định có thể được commit ở Room.
- **Đồng bộ thành công**: server ACK PUT mới với ETag còn hợp lệ.

Chỉ đánh dấu `SYNCED` ở bước cuối, trừ khi người dùng chủ động chọn bản remote **không cần gửi thay đổi** và hệ thống xác nhận mọi lệnh local liên quan đã được xử lý/supersede an toàn.

## 15. Giải quyết conflict bằng transaction và command mới

Để ví dụ đủ rõ, giả sử N01 có **một command gây conflict** và **không có command PENDING/SENDING phụ thuộc phía sau**. Nếu đã có nhiều lệnh, cần **rebase toàn bộ chuỗi** hoặc đưa các lệnh sau vào trạng thái chờ trước khi cho phép commit.

Bổ sung vào `OutboxDao` một query để ngăn bỏ qua các command khác:

```kotlin
@Query(
    """
    SELECT COUNT(*) FROM outbox_commands
    WHERE accountId = :accountId AND noteId = :noteId
      AND commandId != :commandId
      AND status IN ('PENDING','SENDING','CONFLICT','RECONCILE')
    """
)
suspend fun countOtherUnresolved(
    accountId: String,
    noteId: String,
    commandId: String
): Int
```

### Quy ước lựa chọn

```kotlin
sealed interface ConflictChoice {
    data object KeepLocal : ConflictChoice
    data object UseRemote : ConflictChoice

    data class Custom(
        val title: String,
        val body: String
    ) : ConflictChoice
}
```

### Hàm commit lựa chọn

```kotlin
import androidx.room.withTransaction
import java.util.UUID

suspend fun resolveN01(
    db: NotebookDatabase,
    accountId: String,
    choice: ConflictChoice,
    nowMillis: Long
): String? = db.withTransaction {
    val noteId = "N01"

    val conflict = requireNotNull(
        db.conflictDao().getOnce(accountId, noteId)
    )
    val note = requireNotNull(
        db.noteDao().getOnce(accountId, noteId)
    )

    // Không áp dụng quyết định trên bản local đã thay đổi.
    check(note.syncState == "CONFLICT")
    check(
        note.localEditVersion ==
            conflict.observedLocalEditVersion
    )
    check(
        db.outboxDao().countOtherUnresolved(
            accountId, noteId, conflict.commandId
        ) == 0
    )

    val currentCommand = requireNotNull(
        db.outboxDao().getById(
            accountId, conflict.commandId
        )
    )
    check(currentCommand.status == "CONFLICT")

    val chosen = when (choice) {
        ConflictChoice.KeepLocal ->
            NoteText(note.title, note.body)

        ConflictChoice.UseRemote ->
            NoteText(
                conflict.remoteTitle,
                conflict.remoteBody
            )

        is ConflictChoice.Custom ->
            NoteText(choice.title, choice.body)
    }
    require(chosen.title.isNotBlank())

    check(
        db.outboxDao().moveStatus(
            accountId,
            conflict.commandId,
            expectedStatus = "CONFLICT",
            nextStatus = "SUPERSEDED"
        ) == 1
    )

    val remoteText = NoteText(
        conflict.remoteTitle,
        conflict.remoteBody
    )
    val requiresUpload = chosen != remoteText

    db.noteDao().upsert(
        note.copy(
            title = chosen.title,
            body = chosen.body,
            baseTitle = conflict.remoteTitle,
            baseBody = conflict.remoteBody,
            baseEtag = conflict.remoteEtag,
            baseRevision = conflict.remoteRevision,
            syncState = if (requiresUpload) {
                "PENDING"
            } else {
                "SYNCED"
            },
            localEditVersion = note.localEditVersion + 1
        )
    )

    check(
        db.conflictDao().deleteForCommand(
            accountId, noteId, conflict.commandId
        ) == 1
    )

    if (!requiresUpload) {
        // Người dùng chọn đúng bản server đã đọc:
        // không cần tạo lệnh ghi dữ liệu khác server.
        null
    } else {
        val newCommandId = UUID.randomUUID().toString()

        db.outboxDao().insert(
            OutboxCommandEntity(
                commandId = newCommandId,
                accountId = accountId,
                noteId = noteId,
                commandType = "UPDATE",
                payloadVersion = 1,
                payloadTitle = chosen.title,
                payloadBody = chosen.body,
                baseEtag = conflict.remoteEtag,
                status = "PENDING",
                createdAtMillis = nowMillis
            )
        )

        newCommandId
    }
}
```

### Diễn giải hai nhánh kết quả

**Chọn KeepLocal/Custom khác remote:**

1. Ghi phiên bản người dùng muốn giữ vào note local.
2. Đặt base thành **remote snapshot vừa đối chiếu**.
3. Đánh dấu lệnh conflict cũ là SUPERSEDED — không gửi lại nó.
4. Tạo **commandId mới** và `If-Match=remoteEtag`.
5. Ghi `PENDING`; đợi Worker gửi và server ACK.

**Chọn UseRemote:**

1. Người dùng chấp nhận bỏ bản sửa local và dùng đúng snapshot server đã được xác thực.
2. Ghi nội dung remote vào Room.
3. Không cần request PUT mới nếu **không có thay đổi phụ thuộc khác**.
4. Đánh dấu SYNCED cho snapshot đã chọn. Nếu remote đã đổi thêm ngay sau GET, Room chỉ phản ánh **bản server đã biết**; lần refresh kế tiếp sẽ phát hiện phiên bản mới.

### Lưu ý đặc biệt về trạng thái SUPERSEDED

Trong ví dụ, command 412 là lệnh **đã được server từ chối** và đã được đối soát đúng. Khi người dùng giải quyết, lệnh cũ có thể trở thành SUPERSEDED vì đã có quyết định mới. **Không được tự supersede một command chỉ gặp timeout và chưa biết server có xử lý hay chưa**. Với trường hợp mơ hồ, cần tra cứu idempotency key/operation status hoặc quy trình hòa giải bổ sung.

**Không coi hàm này là hệ thống xử lý nhiều lệnh hoàn chỉnh.** Nó cố ý `check(countOtherUnresolved == 0)` để từ chối trường hợp còn command liên quan; sản phẩm cần UI/Repository xử lý chuỗi outbox dài trước khi cho phép ghi. Khi check thất bại, giữ conflict/draft và thông báo xử lý sau, không tự xóa queue.

## 16. ACK lệnh đã giải quyết: giữ local mới hơn và cập nhật base

Sau khi cmd mới được server chấp nhận, Worker cần commit ACK:

- Lệnh tương ứng chuyển `SENDING → DONE`.
- Server ETag/revision mới được lưu như **base đã xác nhận**.
- Nếu người dùng sửa N01 thêm trong khi request đang bay, **title/body local vẫn là bản mới**.
- Chỉ SYNCED khi không còn command chưa giải quyết và không có bản sửa local ngoài queue.

Một bản khung:

```kotlin
data class UpdateAck(
    val accountId: String,
    val noteId: String,
    val commandId: String,
    val etag: String,
    val revision: Long,
    val title: String,
    val body: String
)
```

```kotlin
import androidx.room.withTransaction

suspend fun recordUpdateAck(
    db: NotebookDatabase,
    ack: UpdateAck
) {
    require(ack.noteId == "N01")
    require(ack.etag.isNotBlank())
    require(ack.revision > 0)

    db.withTransaction {
        val command = requireNotNull(
            db.outboxDao().getById(
                ack.accountId,
                ack.commandId
            )
        )
        check(command.noteId == ack.noteId)
        check(command.status == "SENDING")
        check(command.payloadTitle == ack.title)
        check(command.payloadBody == ack.body)

        check(
            db.outboxDao().moveStatus(
                ack.accountId,
                ack.commandId,
                expectedStatus = "SENDING",
                nextStatus = "DONE"
            ) == 1
        )

        val note = requireNotNull(
            db.noteDao().getOnce(
                ack.accountId,
                ack.noteId
            )
        )

        val unresolved = db.outboxDao().unresolvedForNote(
            ack.accountId, ack.noteId
        )

        db.noteDao().upsert(
            note.copy(
                // Không ghi đè title/body đang hiển thị!
                baseTitle = ack.title,
                baseBody = ack.body,
                baseEtag = ack.etag,
                baseRevision = ack.revision,
                syncState = if (unresolved == 0) {
                    "SYNCED"
                } else {
                    note.syncState
                }
            )
        )

        // Trên hệ thống có nhiều command: cập nhật baseEtag
        // của các PENDING phía sau theo quy tắc thứ tự.
        db.outboxDao().rebaseLaterPending(
            accountId = ack.accountId,
            noteId = ack.noteId,
            afterSequence = command.sequence,
            oldEtag = command.baseEtag,
            newEtag = ack.etag
        )
    }
}
```

**Giới hạn quan trọng của ví dụ:**

- Cần kiểm server ACK thuộc đúng request/identity bằng phương thức, status, auth và schema hợp lệ. `UpdateAck` được coi là đối tượng **đã validate** trong tầng network.
- Nếu response có normalization khác so với payload (ví dụ server chuẩn hóa title), so sánh payload như trên sẽ từ chối: khi đó phải xây contract rõ cho representation server và điều chỉnh validation; không tự tin nhận bất kỳ body nào.
- Sau ACK, một lệnh chưa gửi phía sau có thể cần rebase **ETag và base snapshot** theo server ACK, không chỉ cập nhật ETag; schema ví dụ lưu base snapshot tập trung trong NoteEntity nên một chuỗi lệnh phức tạp cần dữ liệu per-command để merge chuẩn.
- Nếu note vẫn ở CONFLICT vì một thao tác khác, không thể tự chuyển thành SYNCED khi nhận ACK cũ; cần kiểm lại conflict snapshot và owner.
- `unresolved==0` phải đi cùng bất biến **mọi local change đều tạo command**. Nếu có chỉnh sửa form chưa commit, nó không nằm trong note Room; không coi đó là đã được server đồng bộ.

## 17. WorkManager: phát hiện, park và tiếp tục đúng trạng thái

Worker được lên lịch với ràng buộc mạng, nhưng **mạng khả dụng không bảo đảm server chấp nhận request**.

### Kết quả xử lý một command

```kotlin
sealed interface SyncStepResult {
    data object Applied : SyncStepResult
    data object QueueEmpty : SyncStepResult
    data object RetryLater : SyncStepResult
    data object WaitingForResolution : SyncStepResult
    data object NeedsAuthentication : SyncStepResult
    data object NeedsReconciliation : SyncStepResult
}
```

Bảng quyết định:

| Kết quả | Trạng thái Room | Hành vi Worker |
| --- | --- | --- |
| ACK hợp lệ | DONE; cập nhật base/note | Tiếp tục command kế tiếp |
| 412 đã GET và lưu conflict | CONFLICT | Park, không retry PUT cũ vô hạn |
| 409 nghiệp vụ | CONFLICT hoặc mã lỗi riêng | Park theo chính sách |
| 401/403 | Giữ command | Chờ xác thực/quyền, không dùng tài khoản khác |
| 429/503 | Giữ dữ liệu, cập nhật retry metadata | `Result.retry()` theo backoff/policy |
| Timeout với idempotency đáng tin | Giữ commandId/payload, có thể retry | `Result.retry()` hoặc đối soát |
| Timeout không có idempotency | SENDING/RECONCILE theo quy tắc recovery | Không gửi trùng mù |
| GET remote khi conflict thất bại | Giữ local, trạng thái chờ fetch/reconcile | Thử lại fetch có giới hạn |
| User chưa chọn cách giải quyết | CONFLICT snapshot bền trong Room | Kết thúc lượt xử lý, chờ hành động |
| Không còn command | Không tự thay note | Thành công của lượt Worker |

### Khung Worker

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

interface NoteSyncProcessor {
    suspend fun processNext(
        accountId: String
    ): SyncStepResult
}

class NoteSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val processor: NoteSyncProcessor
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()

        repeat(20) {
            when (processor.processNext(accountId)) {
                SyncStepResult.Applied -> Unit
                SyncStepResult.QueueEmpty ->
                    return Result.success()
                SyncStepResult.RetryLater ->
                    return Result.retry()

                SyncStepResult.WaitingForResolution,
                SyncStepResult.NeedsAuthentication,
                SyncStepResult.NeedsReconciliation ->
                    return Result.success()
            }
        }

        return Result.retry()
    }
}
```

**Chú ý:** constructor có tham số `processor` cần DI/WorkerFactory tương ứng; không thể mặc định WorkManager tự tạo được. `Result.success()` ở nhánh chờ người dùng nghĩa là **lượt Worker hoàn tất việc ghi trạng thái chờ**, **không phải ghi chú N01 đã đồng bộ**.

Khi người dùng giải quyết conflict bằng `resolveN01()`, Repository có thể enqueue unique work mới cho đúng account. Dữ liệu outbox vẫn là nguồn bền vững nếu việc enqueue thất bại: app phải có cơ chế quét/lập lịch lại lệnh chưa xử lý, không phụ thuộc vào việc Activity còn mở.

### WorkManager không giải quyết xung đột hộ người dùng

WorkManager không thể biết đoạn nào người dùng muốn giữ. Nó có thể:

1. Gửi yêu cầu.
2. Ghi nhận status 412.
3. Đọc remote với auth đúng.
4. Tính merge plan.
5. Tự xử lý **chỉ khi policy cho phép**, hoặc park conflict.
6. Ghi Room cho UI hiển thị.

Không tự xóa bản local, bỏ `If-Match`, hay gán `SYNCED` vì Worker đã chạy xong.

## 18. ViewModel: kết hợp Room Flow thành trạng thái đối chiếu

Một màn đối chiếu nên được điều khiển bởi **Room**: NoteEntity (bản local) và NoteConflictEntity (base/remote). Vì hai Flow có thể phát khác thời điểm, cần xây UI state có thể biểu diễn trạng thái chuyển tiếp.

```kotlin
sealed interface N01ConflictUiState {
    data object Loading : N01ConflictUiState
    data object NoConflict : N01ConflictUiState

    data class Comparing(
        val base: NoteText,
        val local: NoteText,
        val remote: NoteText,
        val plan: NoteMergePlan,
        val remoteRevision: Long,
        val isLocalSnapshotCurrent: Boolean
    ) : N01ConflictUiState

    data class Error(
        val message: String
    ) : N01ConflictUiState
}
```

Kết hợp trong ViewModel (giả định DAO đã inject từ Repository hoặc qua use case):

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn

class N01ConflictViewModel(
    noteDao: NoteDao,
    conflictDao: NoteConflictDao,
    accountId: String
) : ViewModel() {

    val uiState: StateFlow<N01ConflictUiState> =
        combine(
            noteDao.observe(accountId, "N01"),
            conflictDao.observe(accountId, "N01")
        ) { note, conflict ->
            when {
                note == null ->
                    N01ConflictUiState.Error(
                        "Không tìm thấy N01 trong tài khoản."
                    )

                conflict == null ->
                    N01ConflictUiState.NoConflict

                else -> {
                    val plan = planFromConflict(conflict)

                    N01ConflictUiState.Comparing(
                        base = NoteText(
                            conflict.baseTitle,
                            conflict.baseBody
                        ),
                        local = NoteText(note.title, note.body),
                        remote = NoteText(
                            conflict.remoteTitle,
                            conflict.remoteBody
                        ),
                        plan = plan,
                        remoteRevision = conflict.remoteRevision,
                        isLocalSnapshotCurrent =
                            note.localEditVersion ==
                                conflict.observedLocalEditVersion
                    )
                }
            }
        }
            .catch { error ->
                if (error is CancellationException) throw error

                emit(
                    N01ConflictUiState.Error(
                        "Không thể đọc trạng thái xung đột."
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = N01ConflictUiState.Loading
            )
}
```

### Điểm cần đặc biệt chú ý

- `planFromConflict(conflict)` ở đoạn trên tính kế hoạch theo **snapshot khi phát hiện**. Nếu `isLocalSnapshotCurrent=false`, UI không được dùng kế hoạch đó để commit, vì người dùng đã thay đổi note sau khi snapshot được lưu. Một implementation hoàn chỉnh nên **tính lại plan từ local mới nhất** hoặc yêu cầu mở lại màn/refresh.
- `combine` nhận emissions độc lập, có thể thấy một cặp note/conflict chuyển tiếp giữa các transaction. Nếu yêu cầu **snapshot tuyệt đối nhất quán** của nhiều bảng, Repository nên cung cấp một truy vấn/transaction đọc hợp nhất hoặc trạng thái dữ liệu rõ ràng, không tự giả định mọi kết hợp Flow tương ứng một transaction.
- `StateFlow` có `Loading` ban đầu; `NoConflict` chỉ nghĩa không có conflict snapshot đang mở, **không tự xác nhận mọi lệnh đã SYNCED**.
- ViewModel thực tế nên lấy DAO qua Repository/use case thay vì phụ thuộc trực tiếp vào cấu trúc Room; snippet ở đây làm rõ nguồn dữ liệu.

## 19. Compose: giao diện giúp người dùng đưa ra quyết định rõ ràng

Màn hình cần hiển thị ba giá trị của N01 với nhãn dễ hiểu, không chỉ hiện mã 412:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun N01ConflictPanel(
    state: N01ConflictUiState,
    onKeepLocal: () -> Unit,
    onUseRemote: () -> Unit,
    onEditMerge: () -> Unit
) {
    when (state) {
        N01ConflictUiState.Loading ->
            Text("Đang mở thông tin N01...")

        N01ConflictUiState.NoConflict ->
            Text("Không có xung đột cần giải quyết.")

        is N01ConflictUiState.Error ->
            Text(state.message)

        is N01ConflictUiState.Comparing -> {
            Column(modifier = Modifier.padding(16.dp)) {
                Text("N01 có thay đổi trên hai nơi")
                Text("Bản gốc: " + state.base.body)
                Text("Trên thiết bị: " + state.local.body)
                Text("Trên máy chủ: " + state.remote.body)
                Text("Phiên bản máy chủ: " + state.remoteRevision)

                if (!state.isLocalSnapshotCurrent) {
                    Text(
                        "Bản sửa trên thiết bị đã thay đổi. " +
                            "Cần đối chiếu lại trước khi lưu."
                    )
                } else {
                    Button(onClick = onKeepLocal) {
                        Text("Giữ bản trên thiết bị")
                    }
                    Button(onClick = onUseRemote) {
                        Text("Dùng bản trên máy chủ")
                    }
                    Button(onClick = onEditMerge) {
                        Text("Tự hợp nhất nội dung")
                    }
                }

                Text(
                    "Chưa đồng bộ: lựa chọn chỉ được xác nhận " +
                        "trên máy chủ khi gửi lệnh thành công."
                )
            }
        }
    }
}
```

**Chú ý:** callback chỉ gọi use case qua ViewModel, không tự sửa Room trong Composable. Màn thực tế nên:

- Hiển thị **title và body**, không chỉ body.
- Làm rõ ba cột/bản khác nhau trên màn hình rộng; trên màn nhỏ có thể dùng tab/một bảng so sánh cuộn.
- Cung cấp preview/sửa bản hợp nhất và xác nhận khi bỏ bản sửa thiết bị.
- Có nút **Để sau** để giữ conflict bền vững.
- Cho phép accessibility đọc được nhãn bản gốc/local/remote theo thứ tự.
- Chuyển chuỗi cố định sang `stringResource()` để hỗ trợ localization.
- Báo trạng thái **Đã lưu lựa chọn trên thiết bị · Chờ đồng bộ** sau khi `resolveN01()` tạo command, thay vì hiển thị thành công server ngay.

## 20. Ranh giới phân quyền, thay đổi đến muộn và lỗi kết nối

### N01 của tài khoản A không được hiển thị cho B

Mọi bảng/DAO đang dùng `accountId`. Nếu người dùng A đăng xuất và B đăng nhập trong lúc Worker của A gọi GET remote:

- Không gửi token B để fetch N01 thuộc A.
- Không hiển thị snapshot remote A trong ViewModel của B.
- Nếu callback đến sau logout, transaction ghi phải kiểm command/owner A và chính sách xóa dữ liệu A.
- Nếu A không còn được phép truy cập N01, UI không nên hiển thị nội dung server cho người đã bị thu hồi quyền; dữ liệu local được giữ/xóa theo chính sách riêng tư đã định.

### Request đến muộn

Khi người dùng đã giải quyết conflict từ remote v8, nhưng một response GET cũ từ v7 tới sau, Repository không được ghi đè conflict mới dựa trên request cũ. Cần kiểm:

1. `commandId` của lượt xử lý.
2. `accountId` và `noteId`.
3. `localEditVersion` của bản local đã đọc.
4. ETag/revision tương ứng với snapshot đang xử lý.
5. Trạng thái của command còn cho phép chuyển sang CONFLICT hay không.

Đối với request HTTP không phản hồi, đừng coi lỗi transport là mã 412: nếu đã có `Idempotency-Key` và backend hỗ trợ, hãy đối soát trước khi quyết định gửi lại.

### Xóa – sửa không phải text merge thông thường

Nếu remote báo N01 đã bị xóa, trong khi local có sửa chưa gửi, **không tạo một remote body rỗng giả rồi gọi `compareVersions()`**. Đây là một conflict nghiệp vụ riêng:

- Giữ bản sửa local như một draft/phiên bản phục hồi.
- Hiển thị “N01 đã bị xóa ở nơi khác”.
- Cho phép người dùng tạo ghi chú mới từ nội dung đang giữ, hoặc chấp nhận xóa theo chính sách.
- Nếu tạo lại thành ghi chú mới, dùng ID/command mới, không đoán quyền hồi sinh remote ID đã xóa.

### Đính kèm cũng có thể xung đột

Nếu N01 có ảnh/tệp, merge `title/body` không đủ. Attachment có ID, metadata, quyền URI, trạng thái upload và thể chứa dữ liệu nhị phân. Nên xây quy tắc đối chiếu theo attachment ID/version, giữ nội dung local chưa đồng bộ; không dùng tên file giống nhau để tự khẳng định hai attachment là một.

## 21. Unit test thuật toán ba phiên bản

Đây là tầng dễ kiểm thử nhất: không cần Room, Internet, thiết bị hay WorkManager. Mỗi case tạo **base/local/remote độc lập**.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class N01ThreeWayMergeTest {

    private val base = NoteText(
        title = "Kế hoạch học tập",
        body = "Ôn Kotlin"
    )

    @Test
    fun onlyLocalChanges_bodyUsesLocal() {
        val local = base.copy(body = "Ôn Kotlin và Flow")
        val remote = base

        val plan = compareVersions(base, local, remote)

        assertFalse(plan.hasConflict)
        assertEquals(local, plan.autoMergedOrNull())
    }

    @Test
    fun onlyServerChanges_bodyUsesRemote() {
        val local = base
        val remote = base.copy(body = "Ôn Kotlin và Room")

        val plan = compareVersions(base, local, remote)

        assertFalse(plan.hasConflict)
        assertEquals(remote, plan.autoMergedOrNull())
    }

    @Test
    fun differentFields_canCombine() {
        val local = base.copy(
            title = "Kế hoạch học tập tháng 12"
        )
        val remote = base.copy(
            body = "Ôn Kotlin và Room"
        )

        val plan = compareVersions(base, local, remote)

        assertFalse(plan.hasConflict)
        assertEquals(
            NoteText(
                title = "Kế hoạch học tập tháng 12",
                body = "Ôn Kotlin và Room"
            ),
            plan.autoMergedOrNull()
        )
    }

    @Test
    fun sameFieldDifferentValues_requiresChoice() {
        val local = base.copy(body = "Ôn Kotlin và Flow")
        val remote = base.copy(body = "Ôn Kotlin và Room")

        val plan = compareVersions(base, local, remote)

        assertTrue(plan.hasConflict)
        assertTrue(plan.body is FieldMerge.Conflict)
        assertNull(plan.autoMergedOrNull())
    }

    @Test
    fun bothChangedToSameValue_doesNotConflict() {
        val local = base.copy(body = "Ôn Kotlin nâng cao")
        val remote = base.copy(body = "Ôn Kotlin nâng cao")

        val plan = compareVersions(base, local, remote)

        assertFalse(plan.hasConflict)
        assertEquals(local, plan.autoMergedOrNull())
    }
}
```

### Vì sao có test “cùng giá trị”?

Nếu cả thiết bị và server đều đổi body thành **chính xác cùng chuỗi**, thì dù cả hai có thay đổi so với base, không có giá trị trái ngược cần chọn cho trường đó.

Nhưng “cùng một body” không đồng nghĩa toàn bộ ghi chú giống nhau: title, attachment, trạng thái xóa hoặc permission vẫn có thể khác. Three-way merge phải được áp dụng cho **các trường có contract**, không chỉ một chuỗi text.

### Test dữ liệu biên

Nên bổ sung:

- Chuỗi rỗng được phép trong body, nhưng title không được rỗng theo validation của app.
- Nội dung có tiếng Việt, emoji, nhiều dòng, tab và dấu xuống dòng.
- Hai bản chỉ khác một dấu cách — thuật toán thuần đánh dấu khác nhau.
- Nội dung rất dài — tính merge ở dispatcher phù hợp nếu thuật toán phức tạp.
- Base không phải v7 — code không hardcode số version cho logic so sánh.
- Một trường có thay đổi ngữ nghĩa nhưng giá trị giống sau normalize — chỉ normalize khi hợp đồng cho phép, không tự sửa payload người dùng.

## 22. Room integration test: từ local save đến conflict và giải quyết

Một bài test hữu ích phải dùng **Room thật**, không chỉ fake Flow. Nó cần chứng minh transaction thay đổi note và outbox đồng thời, snapshot conflict tồn tại, và quyết định người dùng sinh **command mới**.

Ví dụ Android instrumentation với `Room.inMemoryDatabaseBuilder()`:

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class N01ConflictDatabaseTest {

    private lateinit var db: NotebookDatabase

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotebookDatabase::class.java
        ).build()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun detectAndResolve_keepsLocalAndCreatesNewCommand() =
        runBlocking {
            // N01 được server xác nhận revision 7.
            db.noteDao().upsert(
                NoteEntity(
                    accountId = "A",
                    noteId = "N01",
                    title = "Kế hoạch học tập",
                    body = "Ôn Kotlin",
                    baseTitle = "Kế hoạch học tập",
                    baseBody = "Ôn Kotlin",
                    baseEtag = "\"v7\"",
                    baseRevision = 7L,
                    syncState = "SYNCED",
                    localEditVersion = 0L
                )
            )

            val commandId = NoteLocalWriter(db).saveEdit(
                accountId = "A",
                noteId = "N01",
                newTitle = "Kế hoạch học tập",
                newBody = "Ôn Kotlin và Flow",
                nowMillis = 1_000L
            )

            val claimed = claimNext(db, "A")
            assertTrue(claimed is ClaimResult.Claimed)

            // Server từ chối If-Match v7 và GET trả v8.
            recordConflict(
                db = db,
                commandId = commandId,
                remote = RemoteNoteSnapshot(
                    accountId = "A",
                    noteId = "N01",
                    title = "Kế hoạch học tập",
                    body = "Ôn Kotlin và Room",
                    etag = "\"v8\"",
                    revision = 8L
                ),
                nowMillis = 2_000L
            )

            val localBefore = db.noteDao()
                .getOnce("A", "N01")

            assertEquals(
                "Ôn Kotlin và Flow",
                localBefore?.body
            )
            assertEquals("CONFLICT", localBefore?.syncState)

            val snapshot = db.conflictDao()
                .getOnce("A", "N01")

            assertNotNull(snapshot)
            assertEquals(
                "Ôn Kotlin",
                snapshot?.baseBody
            )
            assertEquals(
                "Ôn Kotlin và Room",
                snapshot?.remoteBody
            )

            // Người dùng chọn giữ bản Android.
            val newCommandId = resolveN01(
                db = db,
                accountId = "A",
                choice = ConflictChoice.KeepLocal,
                nowMillis = 3_000L
            )

            assertNotNull(newCommandId)
            assertTrue(newCommandId != commandId)
            assertNull(
                db.conflictDao().getOnce("A", "N01")
            )

            val after = db.noteDao()
                .getOnce("A", "N01")

            assertEquals("Ôn Kotlin và Flow", after?.body)
            assertEquals("PENDING", after?.syncState)
            assertEquals("\"v8\"", after?.baseEtag)

            val oldCommand = db.outboxDao()
                .getById("A", commandId)
            assertEquals("SUPERSEDED", oldCommand?.status)

            val newCommand = db.outboxDao()
                .getById("A", requireNotNull(newCommandId))

            assertEquals("PENDING", newCommand?.status)
            assertEquals("\"v8\"", newCommand?.baseEtag)
            assertEquals(
                "Ôn Kotlin và Flow",
                newCommand?.payloadBody
            )
        }
}
```

### Điều mà test xác minh

- N01 ở Room v7 được sửa cục bộ, **không phụ thuộc mạng**.
- Sau claim và ghi nhận 412/GET remote, local body vẫn giữ **“Ôn Kotlin và Flow”**.
- Conflict snapshot chứa base và remote riêng biệt.
- Sau `KeepLocal`, command cũ **không còn runnable**, command mới có ETag `"v8"`.
- Ghi chú vẫn **PENDING**, chưa tự chuyển SYNCED.
- Bản người dùng chọn vẫn tồn tại trong Room sau khi conflict snapshot bị xóa.

### Test transaction rollback và phiên local đến muộn

Các test cần bổ sung:

1. Làm insert command mới thất bại bằng `commandId` trùng (inject ID generator trong use case), xác minh **note và conflict/outbox vẫn giữ trạng thái cũ** do transaction rollback.
2. Tăng `note.localEditVersion` giữa lúc hiển thị conflict và lúc `resolveN01()`; xác minh use case **từ chối quyết định stale**, không xóa snapshot.
3. Có thêm command PENDING cho N01: `countOtherUnresolved` khác 0; không được xóa/supersede một phần queue.
4. Với lựa chọn `UseRemote` khi chỉ có một command conflict: không tạo command mới; note phản ánh remote v8 và SYNCED.
5. Chèn note N01 của tài khoản B; API/DAO của A không nhìn hoặc thay B/N01.
6. Thử lặp `recordConflict()` khi command đã SUPERSEDED: phải từ chối, không tạo lại conflict cũ.
7. Một ACK sai commandId/remoteId không được chuyển N01 sang SYNCED.

## 23. MockWebServer test: 412 phải giữ đúng request và ETag

**MockWebServer** mô phỏng server HTTP để kiểm xem ứng dụng đã gửi gì và nhận về phản hồi nào.

Khai báo Retrofit API độc lập với Room:

```kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.PUT
import retrofit2.http.Path

data class NoteWire(
    val id: String?,
    val title: String?,
    val body: String?,
    val revision: Long?
)

data class PutNoteWire(
    val title: String,
    val body: String
)

interface NoteHttpApi {
    @GET("v1/notes/{noteId}")
    suspend fun get(
        @Path("noteId") noteId: String
    ): Response<NoteWire>

    @PUT("v1/notes/{noteId}")
    suspend fun update(
        @Path("noteId") noteId: String,
        @Header("If-Match") etag: String,
        @Header("Idempotency-Key") commandId: String,
        @Body body: PutNoteWire
    ): Response<NoteWire>
}
```

### Một test kiểm yêu cầu PUT

```kotlin
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

class N01HttpContractTest {
    @Test
    fun staleEtag_returns412_andClientKeepsCommandId() =
        runBlocking {
        val server = MockWebServer()
        server.start()

        try {
            server.enqueue(
                MockResponse()
                    .setResponseCode(412)
                    .setHeader("Content-Type", "application/json")
                    .setHeader("ETag", "\"v8\"")
                    .setBody(
                        """{"error":{"code":"NOTE_VERSION_CONFLICT"}}"""
                    )
            )

            val api = Retrofit.Builder()
                .baseUrl(server.url("/"))
                .addConverterFactory(GsonConverterFactory.create())
                .build()
                .create(NoteHttpApi::class.java)

            val response = api.update(
                noteId = "N01",
                etag = "\"v7\"",
                commandId = "cmd-N01-A",
                body = PutNoteWire(
                    title = "Kế hoạch học tập",
                    body = "Ôn Kotlin và Flow"
                )
            )

            assertFalse(response.isSuccessful)
            assertEquals(412, response.code())

            val request = requireNotNull(
                server.takeRequest(1, TimeUnit.SECONDS)
            )
            assertEquals("PUT", request.method)
            assertEquals("/v1/notes/N01", request.path)
            assertEquals(
                "\"v7\"",
                request.getHeader("If-Match")
            )
            assertEquals(
                "cmd-N01-A",
                request.getHeader("Idempotency-Key")
            )
            val posted = com.google.gson.JsonParser.parseString(
                request.body.readUtf8()
            ).asJsonObject
            assertEquals(
                "Ôn Kotlin và Flow",
                posted["body"].asString
            )
        } finally {
            server.shutdown()
        }
    }
}
```

**Cấp độ test:** đoạn trên kiểm Retrofit gửi request đúng và nhận status 412, **chưa chứng minh Repository lưu conflict đúng**. Phần đó được kiểm bằng Room integration test và test processor kết hợp MockWebServer.

Một test hợp đồng hoàn chỉnh còn nên xác minh:

- `Authorization` là token **giả** đúng account khi interceptor auth được cấu hình.
- JSON body có title/body đúng; nên parse và so sánh cấu trúc thay vì chỉ kiểm chuỗi không null.
- Sau 412, processor gọi **GET N01**, nhận ETag `"v8"` và lưu snapshot qua transaction.
- Nếu GET trả 503, **không tạo remote snapshot rỗng**; local và command vẫn được giữ.
- Nếu server trả 403, không đọc bản remote bằng token của tài khoản khác.
- Khi user chọn KeepLocal, PUT mới gửi `If-Match: "v8"` và **commandId mới**.
- Nếu server lại trả 412 với revision 9, ứng dụng vẫn giữ bản đã chọn và tiếp tục quy trình có kiểm soát.

### Tại sao MockWebServer dùng một test server riêng?

Nếu hai test dùng chung response queue, request từ test A có thể lấy nhầm fixture của B. Nên start/stop server riêng hoặc reset có kiểm soát; với request song song, dùng `Dispatcher` theo method/path/commandId thay vì FIFO đơn giản.

### Không nhầm lỗi timeout với 412

MockWebServer có thể mô phỏng socket bị ngắt hoặc response đến trễ. Với timeout/disconnect, client **không có HTTP status** để kết luận conflict. Test phải xác minh command vẫn giữ idempotency key và có đường đối soát, không tự tạo snapshot remote giả.

## 24. Kiểm thử WorkManager và race condition

Một bài test của `NoteSyncProcessor` phải dùng fake API hoặc MockWebServer để điều khiển các mốc:

| Thao tác | Lỗi cần phòng |
| --- | --- |
| App mất mạng trước khi gửi | Không tạo lại commandId hoặc mất local edit |
| Network rớt sau khi server xử lý | Không retry bằng key mới |
| 412 khi PUT | Không đánh dấu DONE; ghi conflict |
| GET remote timeout sau 412 | Không mất local; không coi remote chưa tải là giá trị rỗng |
| Hai worker muốn claim cùng command | Chỉ một claim thành công |
| User sửa N01 trong khi GET đang chạy | Snapshot dùng local mới nhất hoặc từ chối quyết định stale |
| User giải quyết conflict rồi GET cũ đến | Không ghi đè conflict/command mới |
| User chọn KeepLocal rồi server lại đổi | PUT mới có ETag cũ bị 412; bắt đầu vòng đối chiếu mới có giới hạn |
| User chọn UseRemote | Không PUT nếu không còn thay đổi local khác |
| ACK command cũ sau khi local sửa thêm | Không ghi đè title/body mới hơn |
| Có command sau đang PENDING | Không chuyển toàn N01 sang SYNCED sau ACK command đầu |
| Logout A, login B | Không hiển thị/đồng bộ N01 của A dưới tài khoản B |
| Worker hoàn tất do WaitingForResolution | WorkInfo success **không** nghĩa N01 đã synced |
| Process death khi status SENDING | Có recovery lease/reconcile; không gửi trùng mù |
| Lệnh conflict cũ SUPERSEDED | Không được lấy lại để gửi tiếp |
| Schema Room nâng cấp | Giữ conflict snapshot/outbox; không destructive migration |

### Vì sao cần test trên thiết bị ngoài unit test?

MockWebServer kiểm giao thức HTTP; Room in-memory test kiểm SQL/transaction. Chúng **không mô phỏng hoàn toàn** process death, Doze, WorkManager constraints, thay đổi mạng di động/Wi-Fi hoặc hành vi hệ thống khi app vào nền.

Trước phát hành qua Google Play, kiểm trên emulator và ít nhất một cấu hình thiết bị thực:

1. Tải N01 revision 7.
2. Tắt mạng, sửa local và lưu.
3. Sửa N01 trên backend/trình duyệt để có revision 8.
4. Bật mạng, chờ Worker phát hiện 412.
5. Xác nhận UI có đủ base/local/remote.
6. Đưa app xuống nền, khôi phục; conflict phải còn.
7. Chọn KeepLocal hoặc UseRemote, kiểm behavior server/Room.
8. Chạy lại khi mất mạng giữa các bước, đảm bảo không mất dữ liệu.

Không cần bật Internet thật trong phần **unit test thuần**; chỉ môi trường tích hợp/thiết bị mới cần kiểm radio/network phù hợp.

## 25. Những lỗi phổ biến khi đối chiếu xung đột

| Sai lầm | Hậu quả | Khắc phục |
| --- | --- | --- |
| So sánh mỗi local và remote, bỏ base | Không biết bên nào sửa trường nào | Lưu base snapshot theo revision |
| Tự đổi base khi người dùng mới lưu local | Three-way merge cho kết quả sai | Giữ base đến ACK hoặc bước rebase có kiểm soát |
| Chọn timestamp mới nhất làm bên thắng | Có thể xóa ý định người dùng do clock skew | Version/ETag + merge có policy |
| Coi 412 là không có Internet | Retry sai loại lỗi | 412 là precondition failure |
| Gửi lại PUT bỏ If-Match | Ghi đè thay đổi remote | Giải quyết rồi gửi với ETag mới |
| Coi mọi 409 như 412 | Nhầm xung đột nghiệp vụ với ETag | Đọc status/error code theo contract |
| Timeout rồi sinh commandId mới | Có thể gửi lại thao tác đã thực hiện | Retry cùng idempotency key, đối soát |
| Chỉ lưu conflict trong ViewModel | Mất ngữ cảnh khi process death | Snapshot bền trong Room |
| Ghi remote response trực tiếp lên local | Mất bản sửa offline | Giữ local và snapshot remote riêng |
| Không kiểm localEditVersion khi user nhấn chọn | Áp dụng quyết định stale, mất bản mới | Kiểm version trong transaction |
| Mark CONFLICT nhưng vẫn cho Worker resend | Retry vô hạn, gây spam server | Park command |
| Cho command phía sau vượt command CONFLICT | Thứ tự và revision sai | Queue ordering/dependency policy |
| Mark SYNCED sau khi user chọn KeepLocal | Server chưa ACK | Chỉ PENDING và enqueue mới |
| Đổi payload dưới commandId cũ | Vi phạm idempotency contract | Command mới cho quyết định mới |
| ACK cũ ghi đè title mới | Mất bản sửa sau | ACK cập nhật base/metadata, không overwrite local |
| AUTO merge không xem semantics | Ghép trường mâu thuẫn về nghiệp vụ | Kiểm hoặc yêu cầu xác nhận theo domain |
| Delete-vs-edit thành body rỗng | Không mô tả đúng trạng thái bị xóa | Conflict nghiệp vụ riêng |
| Dữ liệu A hiện ở phiên B | Lộ nội dung riêng tư | Scope account toàn bộ pipeline |
| Không lưu schema/command trong migration | Mất conflict/outbox khi nâng app | Migration giữ cả bảng phụ |
| Test chỉ thấy 412 | Không biết UI và Room xử lý đúng | Test request + Repository + UI + side effects |

## 26. Bài thực hành: đối chiếu N01 có số liệu cụ thể

Tất cả các câu **A–J độc lập** trừ khi câu nói rõ trình tự nội bộ của chính nó. Bắt đầu từ ghi chú **N01** thuộc **tài khoản A** và các dữ kiện sau:

| Trường | Bản gốc chung |
| --- | --- |
| `noteId` | `N01` |
| `title` | **Kế hoạch học tập** |
| `body` | **Ôn Kotlin** |
| `revision` | **7** |
| `ETag` | `"v7"` |
| Outbox ban đầu | Không có command |
| Quyền | A có quyền đọc/sửa N01 |

### Câu A — hai bên sửa cùng một trường

Android offline sửa body thành **“Ôn Kotlin và Flow”**. Trình duyệt sửa body thành **“Ôn Kotlin và Room”**, server lên revision 8/ETag `"v8"`. Kết quả so sánh ba phiên bản cho body là gì? App có được tự chọn bản có timestamp mới hơn không?

### Câu B — hai trường khác nhau

Android sửa title thành **“Kế hoạch học tập tháng 12”** nhưng giữ body gốc. Server đổi body thành **“Ôn Kotlin và Room”** nhưng giữ title gốc. Thuật toán merge theo từng trường cho kết quả gì? Kết quả đó đã SYNCED chưa?

### Câu C — cùng sửa thành một giá trị

Android và server đều sửa body thành **“Ôn Kotlin nâng cao”**. Với cùng base v7, thuật toán `mergeField()` trả `Value` hay `Conflict`?

### Câu D — PUT với ETag cũ

Android gửi `If-Match: "v7"` khi server đang là `"v8"`. Theo hợp đồng bài học, server trả status nào? Android cần làm gì trước khi gửi một thao tác mới?

### Câu E — người dùng chọn KeepLocal

Sau conflict câu A, người dùng muốn giữ **“Ôn Kotlin và Flow”**. Ứng dụng phải dùng ETag nào cho PUT mới, giữ hay thay commandId cũ, và hiển thị trạng thái gì ngay sau local transaction?

### Câu F — người dùng chọn UseRemote

Sau conflict câu A, người dùng chấp nhận **“Ôn Kotlin và Room”**, không có command phụ thuộc nào khác. Có cần PUT mới không? Phải xử lý command conflict cũ như thế nào?

### Câu G — timeout không có status

Worker gửi cmd-N01-A, mất kết nối trước khi nhận response. Có thể kết luận server đã từ chối bằng 412 không? Có thể tạo cmd mới và gửi ngay không?

### Câu H — chỉnh sửa khi màn conflict đang mở

Màn conflict lưu `observedLocalEditVersion=3`. Người dùng tiếp tục chỉnh sửa note, `localEditVersion=4`, sau đó nhấn “Giữ bản trên thiết bị” từ màn cũ. Có được commit ngay snapshot v3 không?

### Câu I — ACK cũ và lệnh mới

cmd-A gửi body **“Ôn Kotlin và Flow”**; trước ACK, người dùng sửa thêm body thành **“Ôn Kotlin, Flow và Room”**, tạo cmd-B. ACK của cmd-A đến. Body Room phải giữ giá trị nào? N01 đã SYNCED chưa?

### Câu J — hai tài khoản cùng có N01

A và B đều có note ID `N01` ở các không gian dữ liệu riêng. Người dùng chuyển từ A sang B khi request GET remote của A đang chạy. Có được hiển thị snapshot conflict của A trên màn B không?

### Đáp án tự đối chiếu

| Câu | Đáp án và lý do |
| --- | --- |
| **A** | `FieldMerge.Conflict` vì local, remote khác base và khác nhau; không dùng timestamp thay người dùng quyết định. |
| **B** | Merge thành title **“Kế hoạch học tập tháng 12”**, body **“Ôn Kotlin và Room”**. Chưa SYNCED: còn phải lưu quyết định và PUT với precondition mới, nhận ACK. |
| **C** | `FieldMerge.Value("Ôn Kotlin nâng cao")`: hai bản giống nhau ở trường đó. |
| **D** | **412 Precondition Failed** theo contract. Kiểm idempotency/ACK mơ hồ nếu từng timeout, GET remote có quyền, lưu snapshot và đối chiếu. |
| **E** | PUT mới với **`If-Match: "v8"`**, **commandId mới** cho quyết định mới; sau commit Room vẫn **PENDING** cho đến ACK. |
| **F** | Không cần PUT mới khi chấp nhận đúng remote và không có lệnh phụ thuộc. Supersede command conflict cũ có kiểm soát, cập nhật note theo snapshot remote v8. |
| **G** | **Không** có HTTP status để biết server đã xử lý hay chưa. Giữ cùng commandId/payload để đối soát hoặc retry theo idempotency contract; không gửi request mới thiếu kiểm soát. |
| **H** | **Không**. Version đã đổi từ 3 sang 4, snapshot/đề xuất cũ stale. Phải đọc local mới nhất và đối chiếu lại, không xóa bản vừa sửa. |
| **I** | Giữ **“Ôn Kotlin, Flow và Room”** trong note local; ACK cmd-A chỉ cập nhật base/metadata. cmd-B còn chờ, nên **chưa SYNCED**. |
| **J** | **Không**. Room, Worker, request và ViewModel phải scope theo account; không dùng token/snapshot A trong UI B. |

### Bài tập code mở rộng

Từ `NoteEntity`, `OutboxCommandEntity` và `NoteConflictEntity` ở mục 8:

1. Viết test `mergeField()` cho các ca A–C.
2. Viết transaction `saveEdit()` có rollback khi insert command thất bại.
3. Mock PUT N01 trả 412, tiếp theo GET trả revision 8 và ETag `"v8"`.
4. Kiểm conflict snapshot trong Room lưu đủ base/local/remote.
5. Viết unit test ViewModel hiển thị khác nhau cho `NoConflict`, `Comparing` và `Error`.
6. Viết UI test xác minh khi `isLocalSnapshotCurrent=false`, các nút quyết định không được kích hoạt.
7. Kiểm `resolveN01(KeepLocal)` tạo command mới với ETag v8, note PENDING.
8. Kiểm `resolveN01(UseRemote)` không tạo PUT mới khi không còn lệnh phụ thuộc.
9. Kiểm ACK cmd-A không ghi đè body do cmd-B vừa lưu.
10. Kiểm xung đột vẫn còn sau khi Activity bị tạo lại hoặc process bị kết thúc theo phương thức test phù hợp.

**Tiêu chí đạt:** không mất bản sửa N01; không dùng sai ETag; không gửi lại command đã SUPERSEDED; không hiển thị thông báo đồng bộ khi server chưa ACK; không trộn dữ liệu giữa hai tài khoản.

## 27. Checklist triển khai

- [ ] N01 có base snapshot và base ETag do server cung cấp.
- [ ] Local edits được lưu Room và outbox cùng transaction.
- [ ] Command có ID, payload, thứ tự và trạng thái bền vững.
- [ ] Worker chỉ gửi command đã claim hợp lệ, không vượt lệnh conflict phía trước.
- [ ] PUT dùng `If-Match` theo snapshot đã biết; không xóa header để né 412.
- [ ] 412 được phân biệt với 409, 401/403, 503 và IOException.
- [ ] Timeout được xử lý bằng idempotency/đối soát, không giả kết quả thất bại server.
- [ ] GET remote sau 412 được xác thực đúng account.
- [ ] Snapshot conflict có base/local/remote, commandId, localEditVersion, remote ETag/revision.
- [ ] Conflict được ghi trong Room transaction; không chỉ giữ trong ViewModel.
- [ ] Lệnh CONFLICT được park; không retry vô hạn.
- [ ] Three-way merge có unit test cho các trường hợp đổi cùng/khác trường.
- [ ] Auto-merge chỉ áp dụng khi field/domain policy cho phép.
- [ ] UI hiển thị rõ base/local/remote và nút KeepLocal/UseRemote/Custom.
- [ ] Người dùng có thể để sau; conflict vẫn còn khi app mở lại.
- [ ] Kiểm localEditVersion trước khi commit một quyết định từ UI.
- [ ] Dùng commandId mới cho **quyết định mới**, không cho **retry cùng command**.
- [ ] Chọn KeepLocal/Custom tạo PENDING, không đánh dấu SYNCED ngay.
- [ ] Chọn UseRemote không tạo PUT thừa khi không còn command khác.
- [ ] ACK được validate, commit trong transaction và không overwrite local mới hơn.
- [ ] Nếu có nhiều command cùng N01, rebase/chặn thứ tự có chính sách rõ.
- [ ] Nếu remote xóa N01 hoặc attachment đổi, dùng quy tắc conflict riêng.
- [ ] Auth/token/snapshot được scope theo tài khoản; không rò rỉ dữ liệu chéo.
- [ ] Room migration giữ notes, drafts, outbox và conflicts còn mở.
- [ ] Có kiểm thử Room thật, HTTP contract, Worker retry và thiết bị.
- [ ] UI có accessibility, hỗ trợ tiếng Việt/string resources và cảnh báo dễ hiểu.
- [ ] Không log token/nội dung ghi chú nhạy cảm trong telemetry.

## 28. Ghi nhớ

- **N01 xung đột khi bản sửa local dựa trên phiên bản server đã cũ và hai phía có thay đổi cần đối chiếu.** Status 412 là tín hiệu precondition không khớp, không tự kết luận phải chọn một bên.
- **Base – local – remote** là ba thông tin quan trọng để biết trường nào đã bị sửa. Chỉ so sánh local/remote hoặc dùng timestamp dễ làm mất dữ liệu.
- **Three-way merge** hợp nhất được những thay đổi độc lập theo trường; nếu cả hai sửa cùng trường thành hai giá trị khác nhau, cần quyết định nghiệp vụ/người dùng.
- **Room giữ ghi chú, lệnh outbox và conflict snapshot bền vững**. WorkManager là bộ thực thi lại khi có điều kiện, không thay thế trạng thái nghiệp vụ.
- **Nếu nhận 412**, đối soát request mơ hồ khi cần, GET remote có auth, lưu snapshot, park command CONFLICT. Không PUT bỏ `If-Match` để ghi đè.
- **Giải quyết conflict là một thao tác mới**: khi giữ local/hợp nhất khác remote, tạo command mới với ETag remote; không đánh dấu SYNCED cho tới khi ACK.
- **ACK cũ không được ghi đè bản sửa mới hơn**. LocalEditVersion, commandId và transaction giúp chống response đến muộn.
- **N01 của tài khoản A không phải N01 của B**; quyền truy cập phải được giữ suốt luồng dữ liệu, đồng bộ và UI.
- **Kiểm thử cả quyết định kỹ thuật lẫn nghiệp vụ:** request HTTP, ba snapshot, transaction, outbox thứ tự, WorkManager retry và màn đối chiếu.
- STEP 4 chỉ là hoàn thành bài Markdown; kiểm định nội dung chuyên môn và tích hợp project thực tế cần được thực hiện ở các bước QA/kiểm thử tương ứng.

### Tài liệu tham khảo

- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): đồng bộ, phân xử xung đột và nguồn dữ liệu cục bộ.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): Repository, ViewModel, UI state.
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room): Entity, DAO, Flow và transaction.
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): giữ dữ liệu qua thay đổi schema.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): UI và state trên Compose.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): thu Flow theo vòng đời.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc đồng bộ nền có điều kiện.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/testing): kiểm thử Worker và constraints.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ETag, If-Match, precondition và status 412.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/): mô phỏng request/response trong kiểm thử phía Android.
- [Retrofit](https://square.github.io/retrofit/): mô hình HTTP client của Android.
