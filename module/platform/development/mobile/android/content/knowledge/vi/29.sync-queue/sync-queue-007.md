# Giải quyết cập nhật và xóa cạnh tranh bằng phiên bản cùng dấu xóa

## Mục tiêu học tập

Một ứng dụng ghi chú **Android bằng Kotlin và Jetpack Compose** cho phép người dùng sửa, xóa và tạo ghi chú khi không có mạng. Nội dung lưu trong **Room**, giao diện lấy dữ liệu qua **ViewModel/StateFlow**, còn **WorkManager** gửi các thao tác đang chờ lên server và kéo thay đổi về. Khi một ghi chú được mở ở hai thiết bị, có thể xảy ra **cập nhật và xóa cạnh tranh**: thiết bị A sửa nội dung, thiết bị B xóa, cả hai hành động đều dựa trên bản ghi cũ.

Nếu chỉ ghi đè theo thời gian thiết bị, hoặc server xóa vật lý một row và client không biết row ấy từng tồn tại, một UPDATE cũ có thể **tạo lại ghi chú đã bị xóa**. Ngược lại, nếu server “xóa thắng” trong mọi trường hợp mà không bảo toàn nội dung A vừa soạn offline, người dùng mất công sức. Vấn đề không chỉ là đồng bộ dữ liệu, mà là **xác định phiên bản có thẩm quyền, ghi nhận việc xóa như một sự kiện, phát hiện xung đột và chọn chính sách nghiệp vụ minh bạch**.

Bài học thuộc chương **Hàng đợi đồng bộ** tập trung vào **giải quyết cập nhật và xóa cạnh tranh bằng phiên bản cùng dấu xóa (tombstone)**. Sau bài, bạn có thể:

- Giải thích **server revision/version**, **base revision**, **ETag/If-Match**, **tombstone**, **change sequence**, **operation ID** và điểm khác nhau giữa chúng.
- Thiết kế hợp đồng API cập nhật/xóa với **optimistic concurrency control**, trả lỗi **412 Precondition Failed** hoặc conflict theo contract.
- Phân tích **UPDATE rồi DELETE** và **DELETE rồi UPDATE**, không tự kết luận rằng “lệnh đến sau luôn đúng”.
- Chặn **stale update** hồi sinh ghi chú đã xóa, kể cả khi có retry, mất mạng hoặc client đã offline lâu.
- Dùng **Room transaction** ghi bản nháp local, hàng đợi outbox và trạng thái xóa nhất quán.
- Giữ nội dung chưa đồng bộ khi remote gửi tombstone, thay vì âm thầm overwrite.
- Dùng **WorkManager** gửi thao tác idempotent, xử lý 401/403/409/412/429/5xx và kiểm soát retry.
- Tải các thay đổi server dưới dạng delta, lưu **dữ liệu + tombstone + cursor** trong cùng transaction.
- Thiết kế **undo/restore** có chủ đích, chính sách giữ tombstone và snapshot bootstrap khi log hết hạn.
- Kiểm thử các thứ tự commit, crash, response trùng, đổi tài khoản và xung đột khó tái hiện.

> **Phạm vi minh họa:** ứng dụng ghi chú offline-first, tài khoản user-A có note-42 revision 7; các giá trị revision, sequence và endpoint là giả lập. Kotlin/Room/Retrofit/WorkManager snippets dùng để minh họa nguyên tắc, cần cấu hình dependency, serialization, DI, test và các lớp phụ trợ theo dự án thực tế. Không xem chúng là một backend hay Android app đã chạy được.

## 1. Một tình huống cụ thể: hai thiết bị có chung bản gốc

Giả sử server giữ:

~~~json
{
  "noteId": "note-42",
  "revision": 7,
  "deleted": false,
  "title": "Kế hoạch học Android",
  "body": "Học Room rồi WorkManager"
}
~~~

Cả hai thiết bị A và B đồng bộ được **revision 7**. Sau đó:

- **Thiết bị A:** mất mạng, sửa body thành “Học Room, Flow và WorkManager”, ghi vào Room và xếp một lệnh **UPDATE(baseRevision=7)** vào outbox.
- **Thiết bị B:** đang online, nhấn Xóa, gửi **DELETE(baseRevision=7)**.
- **Server:** nhận DELETE của B trước, tạo **tombstone revision 8**.
- **Thiết bị A:** có mạng trở lại và thử upload UPDATE dựa trên revision 7.

Nếu backend nhận UPDATE A như một lệnh UPSERT không điều kiện, note-42 có thể được tạo lại. Nếu backend từ chối UPDATE nhưng client xóa luôn bản nháp A, người dùng mất nội dung chưa gửi.

**Kết quả mong đợi:** server giữ tombstone revision 8; UPDATE A gặp conflict, không tự hồi sinh; bản nháp local A vẫn có thể khôi phục/đối chiếu với trạng thái xóa từ xa, và người dùng hoặc chính sách sản phẩm quyết định cách tiếp tục.

~~~mermaid
sequenceDiagram
    participant A as Android A offline
    participant B as Android B online
    participant S as Server
    A->>A: Room draft + outbox UPDATE(base 7)
    B->>S: DELETE note-42 If-Match rev 7
    S->>S: Commit tombstone rev 8
    S-->>B: Success rev 8
    A->>S: UPDATE note-42 If-Match rev 7
    S-->>A: 412 Precondition Failed
    A->>A: Giữ draft + lưu conflict
    A->>S: GET current note state
    S-->>A: Tombstone rev 8
    A->>A: Hiển thị lựa chọn giải quyết
~~~

### Câu hỏi quan trọng

**Ai quyết định revision 8?** Server (nguồn có thẩm quyền cho version remote) gán revision khi commit thao tác thành công. Client có thể có một **local version/draft generation**, nhưng không được gửi một con số tự tăng và giả định server đã công nhận.

**Xóa có phải “không còn record” không?** Không, trong giao thức đồng bộ, xóa cần được **ghi nhận đủ lâu** thành sự kiện/tombstone để những thiết bị chưa nhận biết. “Row không tồn tại” không cung cấp thông tin về version đã xóa.

**Vì sao không theo thời gian?** Đồng hồ thiết bị có thể sai, thao tác offline được upload sau và timestamps có thể trùng; **thời gian hiển thị không phải cơ chế CAS** để xác minh phiên bản.

## 2. Từ vựng cần phân biệt

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Server revision** | Số phiên bản theo từng ghi chú do server cấp cho mỗi thay đổi được chấp nhận | note-42 có revision 7 rồi 8 |
| **Base revision** | Phiên bản mà client dựa vào khi tạo thao tác | UPDATE A dựa trên 7 |
| **ETag** | HTTP validator của representation; có thể dùng với If-Match | "note-42-r7" |
| **If-Match** | Tiền điều kiện: chỉ thực hiện ghi khi representation còn đúng validator client biết | UPDATE chỉ nếu vẫn là r7 |
| **Tombstone** | Bản ghi/sự kiện chỉ ra đối tượng đã bị xóa cùng version, ID, scope | deleted=true, revision=8 |
| **Change sequence** | Thứ tự sự kiện trong luồng thay đổi toàn server/scope | event 105 là DELETE note-42 |
| **Download cursor** | Checkpoint đã áp các sự kiện server tới đâu | opaque cursor do server cấp |
| **Operation ID** | Định danh một lệnh client để retry idempotent | op-abc-123 |
| **Outbox** | Hàng đợi local ghi các lệnh chưa được server xác nhận | UPDATE note-42 |
| **Conflict record** | Lưu trạng thái hai phía không thể tự hợp nhất an toàn | draft A đối diện DELETE rev8 |
| **Hard delete** | Xóa vật lý dữ liệu/tombstone khỏi hệ thống | Sau retention + recovery policy |
| **Restore** | Tạo/khôi phục lại đối tượng theo thao tác rõ ràng | New revision với RESTORE policy |

### Revision của note khác sequence của change log

Một server có thể có:

~~~text
sequence=101: UPDATE note-42 -> revision=7
sequence=102: CREATE note-18 -> revision=1
sequence=103: DELETE note-42 -> revision=8
~~~

**Revision** dùng để so trạng thái của **note-42**. **Sequence/cursor** dùng để tải thay đổi trên toàn bộ stream. Không dùng **sequence** thay thế revision để cập nhật một note và không dùng revision của note-42 để “tiến cursor” toàn bộ dataset.

### Server revision có thể là số hay opaque token?

Bài học dùng **Long** tăng dần theo từng note để dễ giải thích. API thực tế có thể dùng ETag/version token opaque. Điều quan trọng không phải kiểu dữ liệu mà là server bảo đảm **so sánh đúng phiên bản có thẩm quyền** và thao tác cập nhật/xóa có điều kiện. Client không giải mã hay tự đoán token nếu contract quy định opaque.

## 3. Hai thứ tự cạnh tranh và điều gì được commit?

Giả sử A và B đều biết revision 7, server xử lý atomically từng write.

### Trường hợp A: DELETE đến trước UPDATE

| Thời điểm | Request | Server đang là | Kết quả |
|---|---|---|---|
| T0 | Chưa có thay đổi | Active r7 | Cả hai client biết r7 |
| T1 | B DELETE If-Match r7 | Active r7 | Commit tombstone r8 |
| T2 | A UPDATE If-Match r7 | Deleted r8 | **412**; không update, không restore |
| T3 | A giải quyết conflict | Deleted r8 | Giữ draft hoặc restore có chủ đích |

**Bảo đảm cần có:** một UPDATE dựa trên revision 7 **không** được tạo lại note đã có tombstone revision 8 chỉ vì path PUT/PATCH có upsert mặc định.

### Trường hợp B: UPDATE đến trước DELETE

| Thời điểm | Request | Server đang là | Kết quả |
|---|---|---|---|
| T0 | Chưa có thay đổi | Active r7 | Hai client biết r7 |
| T1 | A UPDATE If-Match r7 | Active r7 | Commit Active r8 |
| T2 | B DELETE If-Match r7 | Active r8 | **412**; không xóa ngầm |
| T3 | B giải quyết conflict | Active r8 | Xem lại nội dung mới trước khi xóa |

Nếu sản phẩm chọn chính sách **người dùng xác nhận xóa thắng cả khi note đã đổi**, B có thể đọc revision 8 rồi gửi một DELETE mới dựa trên revision 8. Server commit tombstone revision 9. Đây là **một hành động mới đã được xác nhận**, không phải thao tác cũ r7 được tự động chấp nhận.

### Không tự áp đặt một luật thắng thua cho mọi ứng dụng

| Chính sách | Ưu điểm | Rủi ro/cần thiết |
|---|---|---|
| **Conflict + người dùng chọn** | Bảo toàn ý định và nội dung hai phía | Cần màn hình giải quyết |
| **Delete-wins** (rõ ràng) | Xóa có ưu tiên, phù hợp vài bài toán quyền/riêng tư | Cần bảo toàn draft để tránh mất nội dung |
| **Update-wins** (rõ ràng) | Bảo vệ cập nhật khi delete cạnh tranh | Có thể khiến vật đã xóa xuất hiện trở lại trái mong đợi |
| **Field-level merge/CRDT** | Có thể hợp nhất tự động ở một số cấu trúc | Phức tạp, DELETE vs UPDATE vẫn cần semantics rõ |
| **Last-write-wins theo timestamp** | Cài đặt đơn giản bề ngoài | Clock skew/late upload có thể làm mất dữ liệu |

**Mặc định an toàn để học:** server thực thi **optimistic concurrency**, trả conflict khi baseRevision cũ, client **giữ bản nháp** và không tự restore. Một sản phẩm có thể thêm chính sách delete-wins, nhưng phải định nghĩa nó ở **cả server và client**, không chỉ trong UI.

## 4. Tombstone: dấu xóa là một trạng thái có phiên bản

Thay vì coi DELETE là **không còn một dòng nào**, server lưu tối thiểu:

~~~json
{
  "noteId": "note-42",
  "accountId": "user-A",
  "revision": 8,
  "deleted": true,
  "deletedAt": "2026-12-15T10:00:00Z"
}
~~~

**deletedAt** hữu ích để hiển thị/retention theo đồng hồ **server**, nhưng không thay thế revision và không phải bằng chứng duy nhất về thứ tự.

### Vì sao tombstone chặn hồi sinh?

Thiết bị C đã offline nhiều ngày giữ **Active r7**. Sau đó thiết bị này gửi lên một UPDATE(baseRevision=7). Nếu server đã xóa vật lý note và hỗ trợ PUT upsert không điều kiện, nó có thể chấp nhận cập nhật thành một bản ghi mới. Nếu server còn **tombstone r8**, kiểm tra version phát hiện **baseRevision 7 không phải revision hiện tại 8**, từ chối thao tác.

Tương tự, client đã apply tombstone r8 nhưng nhận lại một event UPSERT r7 do replay/out-of-order cần **bỏ qua bản cũ**, không làm note xuất hiện trở lại.

~~~text
Room: tombstone r8, deleted=true
Incoming event: UPSERT r7
Điều kiện: incoming.revision <= local.serverRevision
Kết quả: bỏ qua; tombstone r8 vẫn còn
~~~

### Tombstone khác “ẩn khỏi UI”

Một note có thể đang có **deleted=true** nhưng vẫn còn row để lưu revision, trạng thái pending, thời gian xóa hoặc dữ liệu cần undo. Query danh sách dùng **WHERE deleted=0** nên không hiển thị; việc **ẩn trên UI** không đòi hỏi xóa row khỏi database ngay.

**Nếu dữ liệu đã bị thu hồi quyền** (REMOVE_FROM_SCOPE), việc giữ content body có thể vi phạm quy tắc bảo mật, dù một tombstone metadata vẫn cần thiết. Khi xử lý revoke, phải theo chính sách quyền riêng và xóa/che dữ liệu nhạy cảm phù hợp; không dùng tombstone làm lý do giữ nội dung đã mất quyền.

### Delete tombstone cũng phải có phạm vi

Nếu note ID chỉ duy nhất trong một tài khoản, **(accountId, noteId)** là khóa thực sự. Không dùng tombstone của user-A để chặn create note có ID giống ở user-B. Server phải kiểm tra quyền độc lập với ID/cursor.

## 5. Thiết kế hợp đồng API: điều kiện phiên bản và idempotency

Một API có thể định nghĩa:

~~~http
GET /v1/notes/note-42
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response active:

~~~http
HTTP/1.1 200 OK
ETag: "note-42-r7"
Content-Type: application/json

{
  "noteId": "note-42",
  "revision": 7,
  "deleted": false,
  "title": "Kế hoạch học Android",
  "body": "Học Room rồi WorkManager"
}
~~~

Cập nhật có điều kiện:

~~~http
PUT /v1/notes/note-42
Authorization: Bearer <access-token>
If-Match: "note-42-r7"
Idempotency-Key: op-update-A-001
Content-Type: application/json

{
  "title": "Kế hoạch học Android",
  "body": "Học Room, Flow và WorkManager"
}
~~~

Xóa có điều kiện:

~~~http
DELETE /v1/notes/note-42
Authorization: Bearer <access-token>
If-Match: "note-42-r7"
Idempotency-Key: op-delete-B-001
~~~

**ETag** là validator do server cấp. Ví dụ sử dụng một **strong ETag** (có dấu nháy kép, không có tiền tố W/). HTTP If-Match có semantics của HTTP conditional request; trong ứng dụng thật, backend phải thực thi việc so khớp và atomically cập nhật theo đúng representation/version. Không chỉ kiểm header trong code rồi cập nhật row ở transaction khác.

### Response thành công

Backend có thể trả:

~~~http
HTTP/1.1 200 OK
ETag: "note-42-r8"
Content-Type: application/json

{
  "noteId": "note-42",
  "revision": 8,
  "deleted": true
}
~~~

Ở đây là response cho **DELETE** minh họa; với UPDATE, deleted=false và nội dung mới. Một backend khác có thể dùng **204 No Content** kèm ETag/metadata theo contract. **Client không được suy đoán revision mới bằng cách base + 1** nếu server không cấp theo cách đó; nhận version/validator server trả hoặc fetch lại.

### Response khi base version cũ

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{
  "code": "NOTE_VERSION_CONFLICT",
  "noteId": "note-42",
  "currentRevision": 8,
  "currentDeleted": true
}
~~~

**412** phù hợp khi **If-Match** không còn đúng. Một API có thể dùng **409 Conflict** cho xung đột nghiệp vụ khác; phải định nghĩa rõ từng mã. Client tuyệt đối không coi 412 là lỗi mạng tạm thời rồi **retry cùng request vô hạn**.

### Điều kiện idempotency

**Idempotency-Key** ở đây là header do **hợp đồng API riêng** định nghĩa, không phải phép màu HTTP tự áp dụng trên mọi server. Backend cần:

- Ghi nhận **operationId + account + loại thao tác + đối tượng + payload hash**.
- Với **cùng operationId, cùng payload**, trả lại kết quả đã ghi nhận khi client retry.
- Với **cùng operationId, payload khác**, từ chối yêu cầu vì vi phạm contract.
- Kiểm tra idempotency **trước khi** đánh giá lại precondition cho một retry đã được commit, để lần retry sau response bị mất không bị báo false conflict.
- Bảo đảm thời gian giữ thông tin dedupe phù hợp với retry policy; sau khi dedupe hết hạn, client phải có cách reconcile trước khi gửi lại một operation có nguy cơ sinh tác dụng mới.
- Không trộn operation ID giữa các tài khoản; không coi có ID là có quyền.

**DELETE HTTP là idempotent về trạng thái tài nguyên** theo HTTP semantics, nhưng response sau retry có thể khác nếu server không lưu operation receipt. Nếu app cần biết delete trước đã commit hay chưa để đồng bộ outbox chính xác, **operation ID hoặc truy vấn trạng thái** vẫn rất hữu ích.

## 6. Server phải thực thi compare-and-set nguyên tử

Một kiểm tra không đúng:

~~~text
1. SELECT revision FROM notes WHERE id='note-42'
2. Nếu revision == 7 thì nghĩ được ghi.
3. Transaction khác DELETE và commit tombstone r8.
4. UPDATE cũ vẫn tiếp tục ghi theo kết quả đọc ở bước 1.
~~~

Đây là lỗi **TOCTOU** (time-of-check to time-of-use). Backend cần khóa/transaction hoặc **conditional update** trong một thao tác có tính atomic.

Ví dụ SQL minh họa trên một database hỗ trợ transaction và phép cập nhật điều kiện:

~~~sql
-- Chỉ hợp lệ khi row đang active và đúng revision.
UPDATE notes
SET title = :title,
    body = :body,
    revision = revision + 1
WHERE account_id = :accountId
  AND note_id = :noteId
  AND deleted = FALSE
  AND revision = :baseRevision;
~~~

Nếu **affected rows = 0**, có thể do **revision đã đổi, note bị xóa hoặc không thuộc scope**; backend phải phân biệt lỗi theo quyền và contract trước khi trả response cho client. Việc cập nhật note và ghi **change log** phải nhất quán trong cùng transaction hoặc một cơ chế CDC/outbox server bảo đảm không mất sự kiện.

Xóa dạng soft delete:

~~~sql
UPDATE notes
SET deleted = TRUE,
    revision = revision + 1,
    deleted_at = :serverTime
WHERE account_id = :accountId
  AND note_id = :noteId
  AND deleted = FALSE
  AND revision = :baseRevision;
~~~

**Không tự suy ra rằng mỗi DB/ORM đều dùng đúng cú pháp SQL này**. Đây là mô hình giao dịch; dự án thật cần xét transaction isolation, unique constraint, kết quả zero-row, version token, change log và auth. Khi tạo/tái tạo record, cũng cần quy tắc không ghi đè tombstone cũ do ID tái sử dụng.

### Hai thao tác ở server vẫn phải có thứ tự có thể xác định

~~~mermaid
flowchart TD
    REQ["UPDATE hoặc DELETE với baseVersion=7"]
    CHECK["Transaction: kiểm active + revision==7"]
    REQ --> CHECK
    CHECK -->|Không khớp| FAIL["412 / Conflict, không commit"]
    CHECK -->|Khớp| WRITE["Ghi state mới + tăng revision"]
    WRITE --> LOG["Ghi change event/tombstone"]
    LOG --> COMMIT["Commit nguyên tử"]
    COMMIT --> ACK["Trả version mới + receipt"]
~~~

Nếu request khác đến sau nhưng cũng dựa trên r7, **nó thất bại đúng cách**. Server không để cả UPDATE và DELETE cùng claim rằng mình đã commit dựa trên một revision 7.

## 7. Room: ba khối dữ liệu local cần tách

Để hỗ trợ offline-first và không đánh mất bản nháp, client có thể tổ chức:

1. **NoteEntity**: projection hiện đang được UI hiển thị hoặc giữ tombstone, kèm server revision đã biết.
2. **OutboxOperationEntity**: lệnh local chưa nhận acknowledgement, chứa **baseRevision** và payload bất biến, operationId ổn định.
3. **NoteConflictEntity**: dữ liệu mô tả remote state đối diện lệnh local, để có thể giải quyết sau mà không bỏ sửa đổi.

Một thiết kế **cô lập theo account**:

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val serverRevision: Long,
    val deleted: Boolean,
    val dirty: Boolean
)
~~~

Outbox:

~~~kotlin
enum class PendingKind {
    UPDATE,
    DELETE
}

enum class PendingState {
    READY,
    IN_FLIGHT,
    CONFLICT,
    ACKED
}

@Entity(
    tableName = "sync_outbox",
    indices = [
        Index(value = ["accountId", "noteId"]),
        Index(value = ["accountId", "state"])
    ]
)
data class OutboxOperationEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val noteId: String,
    val kind: PendingKind,
    val baseRevision: Long,
    val title: String?,
    val body: String?,
    val state: PendingState,
    val createdOrder: Long
)
~~~

Conflict snapshot:

~~~kotlin
@Entity(
    tableName = "note_conflicts",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteConflictEntity(
    val accountId: String,
    val noteId: String,
    val operationId: String,
    val remoteRevision: Long,
    val remoteDeleted: Boolean,
    val remoteTitle: String?,
    val remoteBody: String?,
    val reason: String
)
~~~

**Lưu ý về Room:** Lưu enum trong Entity cần TypeConverter hoặc cơ chế mapping phù hợp với phiên bản Room đang dùng. **createdOrder** phải là một giá trị có thứ tự được quản lý đáng tin cậy cho queue local; không đơn giản dùng timestamp client để giải quyết thứ tự commit server. Các bảng có cùng **(accountId, noteId)** phải có khóa/foreign key phù hợp nếu thêm tham chiếu.

### Vì sao outbox cần payload bất biến?

Một lệnh **UPDATE(baseRevision=7, body="A")** đã được gửi thì **operationId** tương ứng với chính nội dung đó. Nếu người dùng tiếp tục sửa thành body="B", không được tùy tiện tái sử dụng **cùng idempotency key nhưng đổi payload**, vì server có thể đã ghi nhận operationId cũ. Có thể:

- Tạo operation mới sau operation hiện tại.
- Hoặc gộp những sửa đổi **chưa từng bắt đầu gửi** theo một chính sách coalescing atomically rõ ràng, cấp ID mới khi đổi nội dung.
- Với thao tác đã IN_FLIGHT nhưng client mất response, giữ payload/key cũ để reconcile an toàn.

### Dòng UI và dòng server là hai nguồn trạng thái khác nhau

- **dirty=true** nghĩa bản hiển thị local có thay đổi chưa upload, hoặc đang cần giải quyết; không tự có nghĩa server đã nhận.
- **serverRevision** là phiên bản remote cuối cùng đã xác nhận/quan sát, không tự tăng khi người dùng nhấn Save offline.
- **deleted=true** có thể là **local pending delete** hoặc **server tombstone**; trường dirty/outbox/conflict giúp phân biệt.
- Khi một remote UPDATE đến trong lúc local dirty, không tự overwrite nội dung local để tránh mất bản nháp.
- Khi một remote DELETE đến trong lúc local dirty, phải bảo toàn bản nháp dưới trạng thái bảo vệ/conflict phù hợp, không âm thầm biến mất không thể phục hồi.

**Các Entity là mẫu tối thiểu**, chưa là state machine đầy đủ của sản phẩm: có thể cần download cursor, server ETag, remote snapshot payload, audit, tombstone retention, retryCount, lastError, encrypted draft, note permission hoặc workflow state.

## 8. Ghi UPDATE và DELETE vào Room + outbox cùng transaction

Khi người dùng nhấn **Lưu**, app cần ghi **bản nháp local** và **lệnh upload** như một nghiệp vụ atomic. Nếu lưu note mà không tạo outbox, thay đổi có thể nằm lại mãi trên máy; nếu tạo outbox nhưng chưa lưu note, UI có thể không phản ánh ý định mới.

DAO minh họa:

~~~kotlin
@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE accountId = :account AND noteId = :note " +
            "LIMIT 1"
    )
    suspend fun find(
        account: String,
        note: String
    ): NoteEntity?

    @Upsert
    suspend fun upsert(value: NoteEntity)

    @Query(
        "SELECT * FROM notes WHERE accountId = :account " +
            "AND deleted = 0 ORDER BY noteId"
    )
    fun observeVisible(
        account: String
    ): Flow<List<NoteEntity>>
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(value: OutboxOperationEntity)

    @Query(
        "SELECT * FROM sync_outbox " +
            "WHERE accountId = :account AND state = :state " +
            "ORDER BY createdOrder, operationId LIMIT 1"
    )
    suspend fun nextForAccount(
        account: String,
        state: PendingState
    ): OutboxOperationEntity?

    @Query(
        "SELECT * FROM sync_outbox " +
            "WHERE operationId = :id LIMIT 1"
    )
    suspend fun findById(
        id: String
    ): OutboxOperationEntity?

    @Upsert
    suspend fun upsert(value: OutboxOperationEntity)
}

@Dao
interface ConflictDao {
    @Upsert
    suspend fun upsert(value: NoteConflictEntity)

    @Query(
        "SELECT * FROM note_conflicts " +
            "WHERE accountId = :account AND noteId = :note"
    )
    suspend fun find(
        account: String,
        note: String
    ): NoteConflictEntity?
}
~~~

RoomDatabase:

~~~kotlin
@Database(
    entities = [
        NoteEntity::class,
        OutboxOperationEntity::class,
        NoteConflictEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notes(): NotesDao
    abstract fun outbox(): OutboxDao
    abstract fun conflicts(): ConflictDao
}
~~~

### Tạo thao tác UPDATE local

~~~kotlin
class NoteEditingRepository(
    private val db: NotesDatabase,
    private val noteDao: NotesDao,
    private val outboxDao: OutboxDao
) {
    suspend fun saveDraft(
        account: String,
        noteId: String,
        title: String,
        body: String,
        operationId: String,
        queueOrder: Long
    ) {
        db.withTransaction {
            val old = requireNotNull(
                noteDao.find(account, noteId)
            ) {
                "Note chưa có baseline"
            }

            check(!old.deleted) {
                "Không sửa note đã xóa nếu chưa restore"
            }

            noteDao.upsert(
                old.copy(
                    title = title,
                    body = body,
                    dirty = true
                )
            )

            outboxDao.insert(
                OutboxOperationEntity(
                    operationId = operationId,
                    accountId = account,
                    noteId = noteId,
                    kind = PendingKind.UPDATE,
                    baseRevision = old.serverRevision,
                    title = title,
                    body = body,
                    state = PendingState.READY,
                    createdOrder = queueOrder
                )
            )
        }
    }
}
~~~

**Đây là ví dụ một note chưa có pending operation.** Khi có nhiều lần Save liên tiếp, không được tạo các UPDATE độc lập cùng baseRevision rồi upload tùy thứ tự. Cần **serialize per-note**, gộp các lệnh chưa gửi theo quy tắc hoặc nối thứ tự với baseRevision mới sau khi lệnh trước ack. Nếu nhiều thao tác cùng r7 đang chờ, lệnh thứ hai phải được **rebase** sau lệnh thứ nhất trước khi gửi, hoặc được biểu diễn dưới dạng intent được merge trước dispatch.

**operationId** nên được tạo ổn định ở boundary của lệnh (ví dụ UUID) và lưu trong outbox cùng payload. Không cấp UUID mới sau mỗi lần Worker retry cùng một lệnh đã gửi.

### Tạo thao tác DELETE local

~~~kotlin
suspend fun queueDelete(
    db: NotesDatabase,
    notes: NotesDao,
    outbox: OutboxDao,
    account: String,
    noteId: String,
    operationId: String,
    queueOrder: Long
) {
    db.withTransaction {
        val old = requireNotNull(
            notes.find(account, noteId)
        )

        notes.upsert(
            old.copy(
                deleted = true,
                dirty = true
            )
        )

        outbox.insert(
            OutboxOperationEntity(
                operationId = operationId,
                accountId = account,
                noteId = noteId,
                kind = PendingKind.DELETE,
                baseRevision = old.serverRevision,
                title = null,
                body = null,
                state = PendingState.READY,
                createdOrder = queueOrder
            )
        )
    }
}
~~~

Một **local delete** có thể ẩn note ngay để UI phản hồi nhanh, nhưng **server chưa chắc đã chấp nhận DELETE**. Nếu server trả conflict vì note đã được sửa từ thiết bị khác, app cần biết cách thể hiện trạng thái **đã xóa trên thiết bị này nhưng đang cần giải quyết** và có thể cho người dùng hoàn tác hoặc xác nhận xóa phiên bản mới.

**Cảnh báo:** Khi có một UPDATE pending trước DELETE trên cùng note, không được gửi DELETE r7 song song trong khi UPDATE r7 còn IN_FLIGHT. Nếu policy muốn “xóa thắng các sửa local chưa gửi”, có thể gộp lệnh chưa dispatch thành DELETE theo quy tắc rõ; với lệnh đã dispatch, phải đợi/reconcile receipt trước khi gửi delete dựa trên server revision thích hợp.

## 9. Local tombstone và remote tombstone khác nhau

Cùng một cờ **deleted=true** có thể mang hai ý nghĩa:

| Trạng thái | Deleted | Dirty | Remote revision | Ý nghĩa |
|---|---|---|---|---|
| Active đã đồng bộ | false | false | 7 | Ghi chú hiện hữu và server xác nhận r7 |
| Update pending | false | true | 7 | Nội dung local mới, chưa server ack |
| Delete pending | true | true | 7 | Người dùng đã yêu cầu xóa local, server vẫn có thể r7 |
| Remote deleted đã áp | true | false | 8 | Server đã xóa r8 và client đã nhận |
| Conflict local update vs remote delete | tùy UI | true | có thể giữ 7 ở note local | Có conflict snapshot r8 riêng |
| Restored và đã được server ack | false | false | 9+ | Server nhận thao tác restore mới |

**Không coi local dirty delete là remote tombstone đã được commit**. Điều đó làm client báo “Đã đồng bộ” sai và có thể xóa nội dung cần phục hồi khi server từ chối.

### Khi nhận DELETE từ remote

- **Không có local pending:** áp tombstone nếu revision mới hơn, ẩn note, giữ version.
- **Có local update dirty:** lưu **conflict** chứa remote tombstone và revision; giữ nội dung local để user giải quyết.
- **Có local delete dirty:** xác minh đây có phải cùng operation đã được server ack hay một delete khác; reconcile theo operation ID/remote revision thay vì giả định. Có thể đồng thuận về trạng thái deleted sau khi xác nhận nguồn.
- **Có local restore đang chờ:** remote tombstone có thể conflict; không tự chấp nhận restore cũ.

### Tombstone nên giữ dữ liệu gì?

Server tombstone ít nhất cần **ID, scope, revision, trạng thái deleted**, và đủ metadata để phục vụ đồng bộ, idempotency, retention. Không nhất thiết giữ nội dung người dùng đã xóa mãi mãi. Client có thể giữ một **draft snapshot riêng** khi cần giải quyết conflict, có thời hạn và chính sách truy cập rõ; điều này **không có nghĩa** giữ dữ liệu đã bị revoke bất chấp chính sách bảo mật.

## 10. Thứ tự outbox và idempotent retry

Khi mạng chập chờn, WorkManager có thể retry cùng một thao tác nhiều lần. **Operation ID không đổi**, payload không đổi, baseRevision không đổi trong phạm vi **một lần gửi logic**.

~~~text
A tạo UPDATE op-101 baseRevision=7.
Worker gửi op-101.
Server commit UPDATE rev8.
Response bị mất vì mạng.
Worker retry op-101 với cùng payload và ID.
Server trả lại receipt đã ghi cho op-101.
Client ghi nhận rev8; KHÔNG tạo UPDATE rev9 mới.
~~~

Nếu retry thay operation ID mới:

~~~text
Lần 1 op-101 commit rev8 (response mất).
Lần 2 op-202 gửi cùng nội dung nhưng If-Match r7.
Server từ chối 412, app tưởng có cạnh tranh.
~~~

Hệ thống vẫn có thể reconcile qua fetch, nhưng ID ổn định giảm ambiguity và tránh lặp side effect khi API đã triển khai idempotency đúng.

### Không retry vô hạn khi có 412

**412** nghĩa base đã cũ so với server, không phải lỗi kết nối. WorkManager trả Retry cho 412 mà không đổi quyết định nghiệp vụ sẽ gửi cùng lệnh r7 mãi. Cần chuyển outbox sang **CONFLICT**, tải remote snapshot, bảo toàn payload cũ và chờ giải quyết.

**429/5xx/network** là nhóm lỗi có thể retry sau backoff; **401/403** cần xử lý authentication/authorization; một số lỗi **4xx schema/validation** phải dừng và báo lỗi rõ.

### Khi operation receipt không còn

Nếu server chỉ giữ idempotency receipts trong một thời gian giới hạn, một thiết bị offline lâu có thể không còn khả năng hỏi lại operation cũ. Contract phải định nghĩa cách reconcile: tra cứu bằng operation ID nếu còn, fetch phiên bản hiện tại, so sánh intent/version và quyết định an toàn. Không mù quáng gửi lại dưới operation ID mới rồi áp dụng unconditional write.

## 11. Worker gửi outbox và phân loại kết quả

**WorkManager** thích hợp khi cần gửi thao tác sau khi mất mạng hoặc khi UI không còn hoạt động. Tuy nhiên, WorkManager chỉ lo lịch chạy; **outbox và backend phải bảo đảm concurrency, idempotency và khôi phục**.

Khi gửi operation, transport cần giữ nguyên **operationId, baseRevision và payload** đã lưu. Một model kết quả:

~~~kotlin
sealed interface UploadOutcome {
    data class Applied(
        val serverRevision: Long,
        val deleted: Boolean
    ) : UploadOutcome

    data class Conflict(
        val remoteRevision: Long,
        val remoteDeleted: Boolean,
        val remoteTitle: String?,
        val remoteBody: String?
    ) : UploadOutcome

    data class Retryable(
        val cause: Throwable
    ) : UploadOutcome

    data class AuthRequired(
        val code: Int
    ) : UploadOutcome

    data class Invalid(
        val message: String
    ) : UploadOutcome
}

data class OutgoingOperation(
    val operationId: String,
    val accountId: String,
    val noteId: String,
    val kind: PendingKind,
    val baseRevision: Long,
    val title: String?,
    val body: String?
)

interface RemoteWriteSource {
    suspend fun send(
        request: OutgoingOperation
    ): UploadOutcome
}
~~~

**Nếu ETag của backend là opaque**, repository phải lưu đúng ETag khi đọc server state và dùng nguyên giá trị ấy cho If-Match. Không ghép ETag từ revision bằng suy đoán trừ khi API đã định nghĩa quy tắc đó.

### Commit ACK phải tránh mất draft mới

Khi server trả **UPDATE op-1 rev8**, trong lúc HTTP đang bay người dùng đã có thể sửa thêm nội dung thành bản nháp thứ hai.

Transaction nhận ACK cần kiểm tra:

1. Operation ID còn tồn tại trong outbox và thuộc đúng account/note.
2. Response thuộc thao tác đã gửi, chưa bị ghi nhận trùng theo cách sai.
3. Cập nhật **serverRevision=8** và đánh dấu op-1 đã được ACK.
4. Nếu còn một intent sửa tiếp, **giữ dirty=true** và bảo toàn nội dung local mới; có thể rebase lệnh tiếp theo từ rev8 theo quy tắc.
5. Chỉ đặt dirty=false khi **không còn** thao tác local chưa được xử lý/hoặc conflict cho note đó.
6. Với DELETE đã ack, giữ tombstone revision mới, không xóa vật lý ngay.

**Không dùng một câu UPDATE notes SET dirty=0 với mọi ACK**, vì nó có thể đánh dấu các thay đổi mới chưa gửi là đã đồng bộ.

### IN_FLIGHT không được bị kẹt mãi

Nếu worker chuyển outbox sang IN_FLIGHT rồi process chết, bản ghi có thể ở trạng thái ấy vô hạn. Cần một **lease/recovery** có cơ chế nhận biết attempt hết hạn. Khi retry phải **giữ operationId và payload gốc**, không phát một lệnh khác chỉ vì work bắt đầu lại.

Có thể serialize thao tác theo note trong outbox, nhưng cho phép các note độc lập chạy song song trong giới hạn phù hợp. Một **Mutex chỉ trong process** không đủ nếu có nhiều worker/process hoặc process death; cần claim operation trong transaction/lease bền vững.

### Khung CoroutineWorker

~~~kotlin
enum class DrainResult {
    COMPLETE,
    NEEDS_CONTINUATION,
    TRANSIENT_FAILURE,
    AUTH_REQUIRED
}

class SyncOutboxWorker(
    appContext: Context,
    params: WorkerParameters,
    private val coordinator: OutboxCoordinator
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result = try {
        when (coordinator.drainReadyBatch()) {
            DrainResult.COMPLETE -> Result.success()
            DrainResult.NEEDS_CONTINUATION -> Result.retry()
            DrainResult.TRANSIENT_FAILURE -> Result.retry()
            DrainResult.AUTH_REQUIRED -> Result.failure()
        }
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (network: IOException) {
        Result.retry()
    }
}
~~~

**OutboxCoordinator là lớp do ứng dụng tự định nghĩa** và phải xử lý claim, version, HTTP response, conflict, recovery. **WorkerFactory/Hilt-assisted injection** cần được cấu hình để WorkManager tạo Worker có constructor nhận coordinator. Với AUTH_REQUIRED, trước khi failure phải lưu trạng thái để UI hiển thị yêu cầu đăng nhập. Với NEEDS_CONTINUATION, production có thể chọn lịch nối tiếp chủ động thay vì dùng retry backoff như ví dụ.

~~~kotlin
val request =
    OneTimeWorkRequestBuilder<SyncOutboxWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .build()

workManager.enqueueUniqueWork(
    "outbox-for-active-account",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

Tên unique work cần gắn scope account trong sản phẩm thật. **KEEP có thể bỏ một enqueue mới khi work cũ còn chạy**; nếu operation xuất hiện trong lúc Worker đang drain, cần trigger sau batch hoặc continuation bảo đảm không để item mới nằm chờ. 429 Retry-After còn cần được scheduler tôn trọng; WorkManager default backoff không tự xử lý toàn bộ policy server.

## 12. Khi server trả 412: giữ bản nháp và ghi conflict

Nếu A gửi UPDATE(base r7) trong khi B đã DELETE thành tombstone r8, A nhận **412**. Đây là **xung đột phiên bản**, không phải lỗi mạng tạm thời.

~~~mermaid
flowchart TD
    OUT["Outbox UPDATE base r7"] --> SEND["Gửi If-Match r7 + operation ID"]
    SEND --> RESULT{"HTTP result"}
    RESULT -->|2xx| ACK["Commit ACK + revision"]
    RESULT -->|Timeout/5xx/429| RETRY["Retry cùng ID/payload"]
    RESULT -->|412| FETCH["Lấy state hiện tại/tombstone"]
    FETCH --> TX["Room transaction"]
    TX --> DRAFT["Giữ draft cục bộ"]
    DRAFT --> SNAP["Lưu remoteDeleted=true, revision=8"]
    SNAP --> HOLD["Đánh dấu outbox CONFLICT"]
    HOLD --> UI["UI yêu cầu quyết định"]
~~~

Nếu API trả remote state ngay trong response 412, client có thể dùng payload ấy sau khi validate. Nếu phải fetch riêng, cần endpoint **có thể phản hồi deleted state kèm revision**. Một GET trả 404 mơ hồ không đủ cho mọi quy tắc xung đột vì 404 còn có thể là sai ID/scope hoặc cố ý ẩn tài nguyên.

Đừng xử lý 412 bằng cách thay If-Match r7 thành r8 rồi tự gửi lại UPDATE. Thao tác đó **biến một chỉnh sửa stale thành một hành vi restore không được người dùng xác nhận**.

Một conflict record cần giữ ít nhất:

- Operation ID và payload draft local cần bảo toàn.
- Base revision mà operation đã dựa vào.
- Remote revision mới và deleted flag.
- Remote payload hoặc API fetch được representation cần so sánh sau này.
- Account/scope và lý do conflict.
- Local edit generation, nếu user vẫn có thể sửa draft trong lúc conflict.

**Chỉ chuyển outbox sang CONFLICT sau khi snapshot đáng tin cậy đã được lưu**, hoặc có đường retry lấy snapshot. Không xóa payload local để giảm dung lượng trước khi có quyết định.

## 13. Giao diện giải quyết UPDATE-vs-DELETE và DELETE-vs-UPDATE

Một conflict cần chuyển thành các lựa chọn rõ ràng cho người dùng hoặc chính sách được mô tả minh bạch.

### UPDATE local, DELETE remote

- **Giữ trạng thái đã xóa:** bỏ pending UPDATE, nhưng có thể cho xuất/sao chép draft sang note mới nếu user muốn.
- **Khôi phục có chủ đích:** dùng một API RESTORE có precondition trên tombstone hiện hành hoặc tạo note ID mới; không replay UPDATE r7.
- **Hoãn giải quyết:** bảo toàn draft và conflict metadata, tiếp tục hiển thị “Chưa đồng bộ”.
- **Xem bản trước khi xóa:** nếu backend có lịch sử và quyền cho phép, trình bày để người dùng so sánh.

### DELETE local, UPDATE remote

- Thông báo: “Ghi chú đã thay đổi ở thiết bị khác sau lần bạn xem cuối”.
- **Giữ ghi chú:** hủy pending delete và chấp nhận state server nếu không có draft khác.
- **Vẫn xóa:** sau khi user xác nhận, tạo **DELETE mới dựa trên remote revision vừa nhận**, không retry DELETE r7 như thể nó đã hợp lệ.
- **Xem thay đổi:** nếu nội dung mới có ý nghĩa, cho user xem trước quyết định.

Chính sách **delete-wins tự động** có thể hợp lý với một số dữ liệu, nhưng cần quy định cách bảo toàn bản nháp, quyền, remote revision và audit. Không để một nút “Thử lại” ngầm thực hiện delete-wins khi không có xác nhận.

### State UI qua ViewModel

~~~kotlin
sealed interface NoteSyncUiState {
    data object Synced : NoteSyncUiState
    data object PendingUpload : NoteSyncUiState

    data class NeedsResolution(
        val noteId: String,
        val localTitle: String,
        val remoteDeleted: Boolean
    ) : NoteSyncUiState
}
~~~

ViewModel kết hợp Flow từ note/outbox/conflict để phát một UiState. Compose thu thập bằng **collectAsStateWithLifecycle()** và gọi các use case suspend qua **viewModelScope** khi user chọn. Không gọi HTTP trực tiếp trong Composable.

**Quyết định có thể trở nên stale:** trong lúc dialog mở, server có thể đổi từ r8 sang r9. Lệnh RESTORE/DELETE mới phải có If-Match dựa trên revision đã xác minh; nếu fail, lấy state hiện hành và báo conflict mới thay vì ghi đè.

## 14. Các thao tác liên tiếp trên cùng một note: coalesce và rebase

Ngay cả một thiết bị cũng có thể tạo chuỗi thao tác phức tạp:

~~~text
T0: User sửa body A → queue UPDATE op-1 base r7
T1: Worker gửi op-1
T2: User sửa tiếp body B → queue intent thứ hai
T3: Server ACK op-1 r8
T4: Gửi B theo r8 nếu không có remote conflict mới
~~~

| Hoàn cảnh | Phương án | Không nên làm |
|---|---|---|
| Nhiều thay đổi chưa dispatch | Coalesce thành payload mới theo rule rõ ràng | Thay payload của ID đã từng gửi |
| Operation đang IN_FLIGHT | Giữ payload/ID bất biến, lưu intent tiếp | Ghi đè operation đang bay |
| Operation trước ack revision mới | Rebase intent sau theo version đã ack nếu hợp lệ | Gửi intent sau dựa trên revision cũ |
| Operation trước gặp conflict | Tạm dừng intent phụ thuộc, lưu conflict | Gửi tiếp các intent mù quáng |
| DELETE sau UPDATE chưa gửi | Có thể gộp thành DELETE theo policy nếu chưa dispatch | Bỏ qua khả năng UPDATE cũ đã tới server |
| UPDATE sau local DELETE | Cần Undo/Restore rõ ràng | Âm thầm đổi deleted=false trên server |

**Thứ tự tạo lệnh trên máy (local queue order)** chỉ phục vụ xếp hàng nội bộ; không chứng minh server state nào mới hơn. **Server revision + ACK** là căn cứ rebase, còn xung đột cần giải quyết theo rule nghiệp vụ.

## 15. Tải delta: apply tombstone và cursor trong cùng transaction

Upload outbox chỉ là một chiều. Client còn cần tải thay đổi do thiết bị khác gây ra, gồm cả **DELETE tombstone**.

~~~http
GET /v1/notes/changes?cursor=<opaque-cursor>&limit=100
Authorization: Bearer <access-token>
~~~

Một response minh họa:

~~~json
{
  "changes": [
    {
      "changeId": "event-103",
      "sequence": 103,
      "noteId": "note-42",
      "revision": 8,
      "operation": "DELETE",
      "note": null
    }
  ],
  "nextCursor": "opaque-position-after-event-103",
  "hasMore": false
}
~~~

Server cấp **nextCursor** opaque, không phải client lấy **noteRevision** làm global cursor. Log server cần có thứ tự theo commit visibility và chính sách retention; nếu event commit muộn ở sequence thấp hơn checkpoint đã vượt, client có thể bỏ sót, bất kể logic Room chính xác.

### Checkpoint Room theo account/scope

~~~kotlin
@Entity(tableName = "sync_checkpoints")
data class SyncCheckpointEntity(
    @PrimaryKey val accountId: String,
    val cursor: String
)

@Dao
interface CheckpointDao {
    @Query(
        "SELECT * FROM sync_checkpoints " +
            "WHERE accountId = :account LIMIT 1"
    )
    suspend fun find(
        account: String
    ): SyncCheckpointEntity?

    @Upsert
    suspend fun upsert(
        value: SyncCheckpointEntity
    )
}
~~~

Nếu một user có nhiều workspace/filter stream, **accountId** một mình không đủ làm khóa checkpoint; dùng key gồm account/workspace/stream theo contract. Trong ví dụ một-account một-stream, accountId đủ để giải thích ý tưởng.

### Quy tắc apply page

1. Đọc cursor đã lưu cho đúng scope.
2. Gọi HTTP **ngoài** transaction Room.
3. Validate toàn bộ event, version, thứ tự, scope, hasMore và nextCursor.
4. Mở **RoomDatabase.withTransaction**.
5. Kiểm tra checkpoint chưa bị một worker khác tiến ngoài ý muốn.
6. Với event có version cũ, bỏ qua an toàn theo revision/tombstone.
7. Với note clean, apply UPSERT/DELETE vào Room.
8. Với note dirty, **lưu remote state/conflict** bền vững, không overwrite draft.
9. Lưu **nextCursor** trong cùng transaction.
10. Chỉ sau commit thành công mới chuyển sang trang tiếp.

~~~mermaid
flowchart TD
    START["Room cursor C100"] --> FETCH["HTTP changes(cursor=C100)"]
    FETCH --> VALID{"Validate page"}
    VALID -->|Không| STOP["Không đổi cursor"]
    VALID -->|Có| TX["Room transaction"]
    TX --> APPLY["Apply UPSERT/DELETE hoặc conflict"]
    APPLY --> SAVE["Lưu nextCursor C103"]
    SAVE --> COMMIT{"Commit"}
    COMMIT -->|Thành công| NEXT["Tiếp tục từ C103"]
    COMMIT -->|Lỗi/crash| ROLLBACK["Rollback → retry C100"]
~~~

**Không lưu cursor riêng vào DataStore rồi cập nhật Room sau** nếu cursor xác nhận các thay đổi Room đã apply. Hai thao tác trên hai store không atomic theo mặc định; crash có thể khiến client bỏ sót event.

### Hàm áp một remote event cho note clean

~~~kotlin
enum class RemoteOperation {
    UPSERT,
    DELETE
}

data class RemotePayload(
    val title: String,
    val body: String
)

data class RemoteNoteEvent(
    val noteId: String,
    val revision: Long,
    val operation: RemoteOperation,
    val note: RemotePayload?
)

suspend fun applyCleanEventInTransaction(
    dao: NotesDao,
    account: String,
    remote: RemoteNoteEvent
) {
    val old = dao.find(account, remote.noteId)

    if (
        old != null &&
        remote.revision <= old.serverRevision
    ) return

    check(old?.dirty != true) {
        "Không overwrite bản nháp"
    }

    when (remote.operation) {
        RemoteOperation.UPSERT -> {
            val payload = requireNotNull(remote.note)
            dao.upsert(
                NoteEntity(
                    accountId = account,
                    noteId = remote.noteId,
                    title = payload.title,
                    body = payload.body,
                    serverRevision = remote.revision,
                    deleted = false,
                    dirty = false
                )
            )
        }

        RemoteOperation.DELETE -> {
            dao.upsert(
                NoteEntity(
                    accountId = account,
                    noteId = remote.noteId,
                    title = "",
                    body = "",
                    serverRevision = remote.revision,
                    deleted = true,
                    dirty = false
                )
            )
        }
    }
}
~~~

**Hàm được gọi trong một transaction do coordinator sở hữu**, không tự mở transaction mỗi event. Với note dirty, dùng một nhánh lưu conflict/remote snapshot; **không bỏ qua event rồi vẫn tiến cursor** nếu chưa bảo toàn đủ thông tin để reconcile.

### Event cùng operation ID do chính client gây ra

Response HTTP của một thao tác có thể thất lạc, nhưng event delta của chính thao tác đó đến được trước. Nếu server đưa **originOperationId** trong change feed, client có thể nhận ra event tương ứng outbox và reconcile thay vì đánh dấu conflict với chính mình. Nếu không, phải có endpoint tra receipt hoặc logic kiểm chứng remote state chặt chẽ. Đừng đánh dấu mọi event remote mới là xung đột một cách máy móc.

## 16. Retention, hard delete và khả năng đồng bộ sau offline dài

Không phải hệ thống nào cũng giữ toàn bộ tombstones/change log mãi mãi. Nhưng dọn quá sớm có thể khiến một thiết bị offline không biết note đã bị xóa.

Server cần các bảo đảm:

- **Cursor còn hợp lệ** chỉ khi log còn đủ để replay những thay đổi phía sau nó.
- Nếu tombstone bị compact, phải giữ cơ chế graveyard/version hoặc policy ID không tái sử dụng để stale UPDATE/CREATE không vô tình hồi sinh note.
- Nếu cursor hết hạn, trả lỗi có thể phân biệt, chẳng hạn **410 Gone với code SYNC_CURSOR_EXPIRED** theo hợp đồng; không giả vờ trả changes rỗng.
- Snapshot bootstrap phải có **snapshot cut** nhất quán với deltaStartCursor, không bỏ sót thay đổi khi tải theo trang.
- Khi phục hồi client, **giữ outbox local dirty và drafts** cho đến khi reconciliation hoàn thành.
- Không tự dùng UPDATE(base r7) sau bootstrap như thể tombstone r8 chưa xảy ra.
- Idempotency receipt retention phải phù hợp chiến lược retry; nếu receipt không còn, client phải có nhánh kiểm tra trạng thái trước khi thử lại.

**Lưu ý:** HTTP 410 không tự mang nghĩa “cursor expired” trong mọi API; contract của sản phẩm phải định nghĩa code lỗi riêng để phân biệt 410 của tài nguyên note bị gone và 410 của stream cursor.

### Các bước rebase khi sync quá hạn

~~~text
1. Phát hiện cursor expired.
2. Dừng pull cursor cũ.
3. Giữ draft, outbox, conflict của account hiện tại.
4. Kiểm tra lại authentication/authorization.
5. Tải snapshot nhất quán vào staging.
6. Reconcile snapshot với local dirty và tombstones.
7. Commit baseline mới + deltaStartCursor.
8. Tiếp tục pull những event sau snapshot cut.
9. Giải quyết/rebase thao tác outbox cũ một cách có điều kiện.
~~~

Không dùng **DELETE FROM notes** và xóa cả local pending chỉ để “reset dữ liệu”. **Vắng mặt trong trang delta** không chứng minh DELETE; vắng mặt trong một **snapshot đầy đủ đã được xác minh** có thể có nghĩa khác và cần chính sách reconciliation riêng.

### Undo xóa

Undo trong vài giây có thể thực hiện bằng việc **hoãn dispatch DELETE** cho đến hết thời gian Undo nếu được phép. Khi DELETE đã commit server, Undo phải là **RESTORE có điều kiện** hoặc **CREATE mới**, không phải phát lại một UPDATE r7 trên ID tombstone r8.

Nếu restore cùng ID, server phải phát hành **revision mới hơn r8** và một event mới. Nếu hệ thống cấm tái sử dụng ID, tạo note ID mới để tránh ghi đè lịch sử tombstone. Cả hai cần được nêu rõ trong hợp đồng.

## 17. Phân loại lỗi không làm mất queue

| Lỗi hoặc kết quả | Ý nghĩa | Xử lý |
|---|---|---|
| **2xx + receipt hợp lệ** | Server chấp nhận thao tác | Commit ack/version local |
| **412 If-Match fail** | Phiên bản remote khác base | Ghi CONFLICT, không retry mù |
| **409** | Conflict nghiệp vụ theo contract | Tùy mã máy đọc được, reconcile |
| **401** | Session hết hạn | Refresh auth hoặc yêu cầu đăng nhập |
| **403** | Không có quyền | Dừng scope, che dữ liệu theo policy |
| **404** | Không tìm thấy đối tượng | Fetch/reconcile; không tự coi delete thành công |
| **410** | Gone/expired tùy endpoint | Phân biệt loại lỗi và recovery |
| **408/timeout/IOException** | Không biết server đã nhận chưa | Retry cùng op ID/payload |
| **429** | Rate limiting | Tôn trọng Retry-After/backoff |
| **5xx** | Lỗi backend có thể tạm | Retry idempotent theo backoff |
| **400/422** | Payload/format/validation sai | Dừng và báo lỗi cần sửa |
| **Room transaction lỗi** | Không commit local | Không báo sync thành công, có recovery |
| **Worker bị cancel** | Chưa biết HTTP đã đến server | Reconcile/lease recovery, retry đúng op |
| **Đổi tài khoản khi response về** | Nguy cơ ghi dữ liệu sai scope | Kiểm tra ownership trước commit |

Cần phân biệt **HTTP retry được** với **xung đột cần quyết định nghiệp vụ**. WorkManager có retry không thay thế việc lưu conflict record và trình bày UI.

### Mất response không đồng nghĩa server chưa làm

~~~text
Worker gửi DELETE op-7 base r7.
Server commit tombstone r8.
Kết nối đứt trước response.
Client vẫn có pending op-7.
Worker retry op-7 cùng payload/key.
Server trả receipt rev8.
Client ghi nhận xóa đã đồng bộ.
~~~

Nếu backend không giữ idempotency receipts, cần GET trạng thái và xác minh kỹ; không tạo DELETE mới với ID khác và coi đó là retry cùng lệnh logic.

## 18. ViewModel, Compose và trạng thái đồng bộ

Giao diện cần tách:

- **Đã lưu cục bộ**: Room đã commit draft/outbox.
- **Đang/chờ upload**: server chưa xác nhận.
- **Cần giải quyết conflict**: baseRevision cũ, payload local được giữ lại.
- **Đã đồng bộ**: server ack operation và không còn draft mới cần gửi.
- **Đã xóa trên server**: tombstone có revision được ack hoặc đã nhận trong delta.

Model UI:

~~~kotlin
data class NoteDetailUiState(
    val noteId: String,
    val title: String,
    val body: String,
    val deletedLocally: Boolean,
    val syncState: NoteSyncUiState
)

interface NoteDetailRepository {
    fun observeDetailAndSyncState():
        Flow<NoteDetailUiState?>

    suspend fun keepDeleted(noteId: String)
    suspend fun restoreDraft(noteId: String)
}

class NoteDetailViewModel(
    private val repository: NoteDetailRepository
) : ViewModel() {

    val uiState: StateFlow<NoteDetailUiState?> =
        repository.observeDetailAndSyncState()
            .stateIn(
                scope = viewModelScope,
                started =
                    SharingStarted.WhileSubscribed(5_000),
                initialValue = null
            )

    fun onKeepDeleted(noteId: String) {
        viewModelScope.launch {
            repository.keepDeleted(noteId)
        }
    }

    fun onRestoreDraft(noteId: String) {
        viewModelScope.launch {
            repository.restoreDraft(noteId)
        }
    }
}
~~~

**NoteDetailRepository là giao diện ứng dụng tự định nghĩa**. Với nhiều account, nó phải được scope theo user/session hoặc nhận account an toàn; không truyền noteId trần rồi đọc từ database đa tài khoản mà không lọc. Các hàm resolve cần xử lý lỗi/cancellation và xác nhận lại remote revision trước khi gửi lệnh mới.

Compose có thể dùng **collectAsStateWithLifecycle()** để render từng trạng thái. Không gọi Retrofit hay ghi Room trực tiếp trong thân Composable. Một nút Save trả về local commit không được gắn lời nhắn “Đã đồng bộ trên mọi thiết bị” khi server chưa ack.

### Observability và quyền riêng tư

Những số đo hữu ích: số pending ops, thời gian chờ upload, số 412 theo account/phiên bản app, tỷ lệ retry, số tombstone, thời gian kể từ sync cuối, số conflict chờ giải quyết. Tránh log bearer token, nội dung note/draft, raw cursor hoặc thông tin nhạy cảm để chẩn đoán.

## 19. Kiểm thử cạnh tranh, retry và crash

Các lỗi sync không phải lúc nào cũng tái hiện bằng cách chạm nhanh trên điện thoại. Nên kiểm thử **contract phía server**, **transaction Room**, **coordinator/WorkManager** và **UI giải quyết conflict** riêng rẽ, rồi thêm end-to-end hai thiết bị.

### 19.1. Ma trận 28 ca độc lập

| Mã | Điều kiện ban đầu hoặc sự kiện | Kết quả kỳ vọng |
|---|---|---|
| C01 | A UPDATE r7 commit trước B DELETE r7 | A thành công r8, B nhận 412 |
| C02 | B DELETE r7 commit trước A UPDATE r7 | Tombstone r8, A nhận 412 |
| C03 | B muốn vẫn xóa sau C01, đã xem r8 | DELETE mới If-Match r8 thành tombstone r9 |
| C04 | A muốn restore sau C02, đã xem tombstone r8 | RESTORE mới theo contract; revision mới cao hơn |
| C05 | A UPDATE r7 nhưng server r7 vẫn active | Thành công, server cấp r8 |
| C06 | A DELETE r7 nhưng server r7 vẫn active | Tombstone r8 |
| C07 | A đã nhận tombstone r8, server gửi lại UPSERT r7 | Client không hồi sinh note |
| C08 | A đã nhận UPSERT r8, server gửi lại DELETE r7 | Client không xóa bằng event cũ |
| C09 | Lệnh UPDATE r7 bị 412 do tombstone r8 | Outbox CONFLICT, draft local còn nguyên |
| C10 | Lệnh DELETE r7 bị 412 do UPDATE r8 | UI cho xem bản mới trước khi xác nhận xóa |
| C11 | Response UPDATE thành công bị mất | Retry cùng operationId, server không commit lần 2 |
| C12 | Retry cùng operationId nhưng payload khác | Server từ chối; không xem đây là retry hợp lệ |
| C13 | Worker chết sau claim IN_FLIGHT | Lease recovery cho phép retry cùng operation |
| C14 | Worker chết sau HTTP commit, trước Room ACK | Reconcile bằng receipt/idempotency, không tạo op mới |
| C15 | Save draft và insert outbox, transaction lỗi | Rollback cả hai |
| C16 | Local DELETE và outbox insert, transaction lỗi | Không có local delete chỉ thực hiện một nửa |
| C17 | Remote DELETE đã trả nhưng crash trước transaction Room | Cursor cũ, trang được replay |
| C18 | Crash giữa áp event và cursor trước commit | Transaction rollback, không bỏ event |
| C19 | Commit tombstone và cursor xong, crash | Sau restart có tombstone và cursor mới |
| C20 | Local dirty UPDATE gặp remote DELETE | Giữ draft + remote conflict snapshot |
| C21 | Local dirty DELETE gặp remote UPDATE | Không âm thầm ghi đè draft/confirm delete |
| C22 | Hai worker chọn cùng outbox operation | Claim/CAS/lease ngăn gửi không kiểm soát |
| C23 | Hai chỉnh sửa liên tiếp A rồi B cùng note | B không gửi stale base r7 sau ACK r8 |
| C24 | Tài khoản B dùng noteId trùng A | Không nhận tombstone/queue của A |
| C25 | Server stream cursor expired | Snapshot/reconcile giữ outbox local |
| C26 | Tombstone hết retention, client offline cũ gửi UPDATE | Backend vẫn ngăn upsert stale theo ID/version policy |
| C27 | 429 có Retry-After và mạng chập chờn | Backoff, không retry bão hòa server |
| C28 | User đăng xuất khi response của A đang bay | Không commit response A vào projection user mới |

**Mỗi hàng độc lập**, với server state và dữ liệu Room khởi tạo riêng. Không lấy kết quả C01 làm dữ kiện của C02 rồi tự cộng revision. C03 là một tình huống kế tiếp C01 **trong cùng ca diễn giải riêng**, đã nêu rõ r8 là điểm bắt đầu mới.

### 19.2. Test server: chỉ một người thắng precondition

Test backend với một note active r7, hai request xuất phát gần đồng thời:

~~~text
GIVEN note-42 active revision 7
WHEN UPDATE If-Match r7 và DELETE If-Match r7 chạy cạnh tranh
THEN:
  - đúng một request commit dựa trên r7,
  - request còn lại nhận conflict/precondition failure,
  - revision có thẩm quyền tăng đúng theo thao tác commit,
  - change log có event tương ứng,
  - không có active record xuất hiện từ stale UPDATE sau DELETE.
~~~

Một test nên chặn/điều phối hai transaction để tạo **thứ tự commit khác nhau**, không chỉ chạy hai HTTP request ngẫu nhiên rồi hy vọng xảy ra race.

Nếu SQL kiểm revision và ghi change log không atomic, còn có thể xảy ra **state đã đổi nhưng client khác không nhận event**. Vì vậy test cả DB row và change feed.

### 19.3. Test Room transaction: draft và outbox cùng tồn tại

Ví dụ kiểm thử dựa trên một Room in-memory database thực:

~~~text
Given:
  Room note-42 = active r7 dirty=false
  Outbox rỗng

Inject:
  outboxDao.insert ném lỗi trong thao tác saveDraft

When:
  repository.saveDraft(title="Android", body="Draft A")

Then:
  note-42 vẫn là bản cũ
  dirty vẫn false
  không có outbox row op mới
~~~

Dùng **RoomDatabase.withTransaction** thật và fault injection được kiểm soát. Mock chỉ xác nhận đã gọi hai DAO không chứng minh SQLite rollback khi một DAO fail.

### 19.4. Unit test chặn stale event bằng revision

Trích một quy tắc thuần Kotlin để dễ kiểm:

~~~kotlin
data class VersionedState(
    val revision: Long,
    val deleted: Boolean
)

fun shouldApplyRemote(
    local: VersionedState?,
    remote: VersionedState
): Boolean =
    local == null ||
        remote.revision > local.revision
~~~

Unit tests:

~~~kotlin
class TombstoneVersionTest {

    @Test
    fun oldUpdateCannotResurrectDeletedNote() {
        val local = VersionedState(
            revision = 8,
            deleted = true
        )
        val staleUpdate = VersionedState(
            revision = 7,
            deleted = false
        )

        assertFalse(
            shouldApplyRemote(local, staleUpdate)
        )
    }

    @Test
    fun newerRestoreRequiresServerVersion() {
        val tombstone = VersionedState(
            revision = 8,
            deleted = true
        )
        val restored = VersionedState(
            revision = 9,
            deleted = false
        )

        assertTrue(
            shouldApplyRemote(tombstone, restored)
        )
    }
}
~~~

**Giới hạn rất quan trọng:** Hàm trên chỉ so revision; nó **không cấp phép restore**. Server phải xác minh RESTORE r9 là một event được commit có thẩm quyền. Một UPDATE local tự gán revision=9 **không hợp lệ** chỉ vì số lớn hơn.

### 19.5. Test coroutine/Worker

Dùng fake RemoteWriteSource trả lần lượt:

1. Timeout sau khi giả định server commit thành công, rồi trả lại receipt cũ khi retry cùng ID.
2. 412 kèm remote tombstone r8.
3. 429 rồi thành công sau backoff.
4. 401 yêu cầu đăng nhập.
5. Cancellation ngay trước Room ACK transaction.
6. Hai operation cùng note đang READY, cần serialize.
7. Logout hoặc session đổi trong khi request đang await.

Kiểm tra **outbox row, note serverRevision, dirty flag, conflict snapshot, worker result**. Không chỉ kiểm số lần fake API được gọi. Dùng **runTest/TestDispatcher** để kiểm soát coroutine timing, **không Thread.sleep trên Main**.

### 19.6. End-to-end trên hai thiết bị

1. A và B đồng bộ note-42 active revision 7.
2. A chuyển offline, sửa nội dung.
3. B xóa online và server tạo tombstone 8.
4. A online, Worker nhận 412.
5. A giữ draft và hiển thị conflict.
6. User chọn “Giữ xóa” hoặc “Khôi phục bản nháp”.
7. Quan sát server state, change log, Room và UI của cả hai thiết bị.
8. Lặp lại với thứ tự ngược: A upload UPDATE trước, B DELETE stale gặp 412.
9. Thử giết process ở các ranh giới trước/sau transaction local.
10. Thử offline dài đủ để server phải dùng snapshot thay vì delta.

## 20. Bài thực hành: phân xử UPDATE và DELETE từ revision 7

### Đề bài

Server có ghi chú:

| Thuộc tính | Giá trị ban đầu |
|---|---|
| account | user-A |
| noteId | note-42 |
| revision | 7 |
| deleted | false |
| title | Kế hoạch học Android |
| body | Học Room rồi WorkManager |

Cả hai thiết bị đang có revision 7:

- **Thiết bị A** offline, sửa body thành **“Học Room, Flow và WorkManager”**. Ứng dụng lưu **outbox UPDATE op-A**, baseRevision=7.
- **Thiết bị B** đang online, nhấn xóa. Ứng dụng gửi **DELETE op-B**, baseRevision=7.
- Server hỗ trợ **If-Match/expected revision** nguyên tử, mỗi commit hợp lệ tăng revision một lần, DELETE tạo tombstone.
- Server có idempotency receipts cho operation IDs.
- Client có Room notes/outbox/conflict và WorkManager.
- Giả định mọi thao tác đều thuộc cùng account; không có người dùng thứ ba.

**Làm hai kịch bản độc lập:**

**Kịch bản X — B DELETE tới trước**

1. Server state sau DELETE của B là gì?
2. A gửi UPDATE op-A baseRevision 7: server trả gì?
3. A nên sửa Room/outbox/conflict như thế nào mà không làm mất draft?
4. Nếu A muốn giữ trạng thái xóa, thao tác nào cần dừng?
5. Nếu A muốn khôi phục nội dung, nên dùng UPDATE cũ hay một RESTORE/CREATE mới?

**Kịch bản Y — A UPDATE tới trước**

6. Server state sau UPDATE của A là gì?
7. B gửi DELETE op-B baseRevision 7: server trả gì?
8. Nếu B vẫn muốn xóa sau khi xem revision mới, request tiếp theo phải có precondition nào?
9. Server state sau DELETE mới được xác nhận là gì?

**Bài toán retry và delta**

10. Nếu server commit DELETE op-B nhưng response mất mạng, Worker phải gửi lại với ID nào?
11. Nếu server phát lại UPSERT revision 7 sau khi Room đã có tombstone revision 8, client phải làm gì?
12. Khi pull trang chứa tombstone r8, bước lưu change event và nextCursor có cần atomic không?
13. Nếu user sửa draft A lần nữa khi op-A đang IN_FLIGHT, có được sửa payload của op-A không?
14. Nếu cursor đã quá hạn lưu change log, nên giữ hay xóa outbox local?
15. Khi chuyển account user-A sang user-B có noteId note-42, quy tắc cô lập nào cần có?

### Tự đối chiếu kịch bản X — DELETE trước

| Bước | Server state | Kết quả |
|---|---|---|
| Ban đầu | Active r7 | A/B đều dựa r7 |
| B DELETE op-B If-Match r7 | **Deleted r8** | B thành công, tombstone |
| A UPDATE op-A If-Match r7 | Deleted r8 | **412**, không hồi sinh |
| A ghi conflict | Server vẫn Deleted r8 | Draft A còn local, op-A CONFLICT |
| A chọn giữ xóa | Deleted r8 | Hủy/đóng op-A theo policy, bảo toàn draft nếu cần |
| A chọn khôi phục | Tùy RESTORE/CREATE contract | **Một operation mới**, version mới hoặc ID mới |

Không tự gửi lại UPDATE r7 với một baseRevision được sửa thành r8 mà không có hành động khôi phục được phép.

### Tự đối chiếu kịch bản Y — UPDATE trước

| Bước | Server state | Kết quả |
|---|---|---|
| Ban đầu | Active r7 | A/B đều dựa r7 |
| A UPDATE op-A If-Match r7 | **Active r8** | A thành công |
| B DELETE op-B If-Match r7 | Active r8 | **412**, không xóa |
| B xem r8 và xác nhận vẫn xóa | Active r8 | DELETE mới If-Match r8 |
| Server commit DELETE mới | **Deleted r9** | Tombstone revision 9 |

**Kịch bản X và Y không được cộng dồn**. Revision r9 trong Y chỉ xuất hiện khi user thực sự xác nhận lệnh DELETE mới sau khi đã thấy r8; không phải DELETE cũ r7 được retry tự động.

### Đáp án ngắn cho câu hỏi retry và delta

- **Mất response:** retry cùng **op-B** và đúng payload/precondition, nhận receipt cũ, không tạo op-B2 ngẫu nhiên.
- **UPSERT r7 sau tombstone r8:** bỏ qua do revision cũ; không hồi sinh.
- **Pull delta:** lưu note/tombstone/conflict và nextCursor **trong một Room transaction**.
- **Sửa khi IN_FLIGHT:** giữ op-A bất biến, ghi intent mới, rebase sau ACK/conflict.
- **Cursor expired:** giữ local pending, bootstrap snapshot nhất quán, reconcile trước upload.
- **Chuyển account:** Room composite key/scope, outbox/remote key theo account, hủy/che scope cũ và backend auth.

### Câu hỏi tự kiểm thêm

1. Vì sao timestamp client không thể thay If-Match?
2. Tombstone khác gì một row bị xóa vật lý?
3. Vì sao một operation ID phải giữ nguyên payload khi retry?
4. Xóa local pending có nghĩa server đã xóa không?
5. Nếu server trả 409/412, WorkManager có nên retry mãi không?
6. Vì sao không đặt download cursor trong DataStore riêng nếu data được áp vào Room?
7. Vì sao commit ACK cũ có thể gây mất dirty flag của bản nháp mới?
8. Kết quả DELETE nên được ghi nhận thế nào khi user muốn Undo sau khi server đã commit?
9. Làm thế nào để bảo vệ noteId trùng giữa hai tài khoản?
10. Một lệnh khôi phục có phải bản UPDATE r7 được gửi lại không?

**Gợi ý:** Server revision có thẩm quyền; tombstone giữ version/scope; operation ID chứng minh retry cùng intent; local dirty khác remote ack; conflict cần quyết định; cursor/data atomic; ack phải xét pending mới; Undo đã commit là RESTORE mới; cần phân vùng account; stale UPDATE không phải restore.

## 21. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| DELETE hard-delete ngay và cho PUT upsert không điều kiện | UPDATE cũ hồi sinh note | Tombstone + CAS/create-only policy |
| Dùng updatedAt từ điện thoại phân xử | Clock skew và late upload gây mất dữ liệu | Server revision/If-Match |
| Kiểm revision ở một query rồi ghi ở transaction khác | Hai request cùng qua kiểm tra | Atomic conditional write/locking |
| Chỉ tăng revision cho UPDATE, không tăng cho DELETE | Không phân biệt phiên bản đã xóa | DELETE phải tạo tombstone version mới |
| Xóa tombstone trước khi thiết bị cũ có cách phục hồi | Stale update hoặc restore sai | Retention + cursor expiry/snapshot |
| Dùng sequence của log làm revision của note | Trộn hai thước đo khác nhau | Version per-note và cursor stream riêng |
| 412 được xem như network timeout | Retry lặp vô hạn | CONFLICT + reconcile |
| 404 được xem là DELETE đã thành công | Bỏ sót quyền/sai ID/contract | Phân loại lỗi cụ thể |
| Đổi payload nhưng giữ operation ID | Idempotency key không còn hợp lệ | Payload bất biến, operation mới |
| Retry tạo operation ID mới mỗi lần | Trùng side effect hoặc false conflict | Giữ ID bền vững trong outbox |
| ACK op cũ đặt dirty=false bất chấp draft mới | Mất trạng thái pending | Transaction xét hàng đợi còn lại |
| Local delete được coi là server tombstone | UI báo đã sync dù chưa ack | Tách dirty/outbox khỏi server revision |
| Remote DELETE overwrite local dirty UPDATE | Mất bản nháp người dùng | Conflict snapshot + giữ draft |
| Remote UPSERT stale ghi đè tombstone mới | Ghi chú bị hồi sinh | So revision trước khi áp |
| Lưu cursor trước khi áp trang Room | Crash bỏ sót event | Một Room transaction |
| Dùng DataStore cursor và Room notes không recovery | Lệch checkpoint và data | Cursor trong Room transaction |
| Gửi hai operation cùng note song song | Version/causality sai | Serialize per-note, coalesce/rebase |
| IN_FLIGHT tồn tại sau crash không recovery | Outbox mắc kẹt | Lease và retry cùng operation |
| Worker chỉ xử lý batch cũ rồi quên lệnh mới | Pending không được gửi | Continuation/trigger định kỳ/sự kiện |
| Logout nhưng response cũ commit cho account mới | Lẫn/rò rỉ dữ liệu | Account scoped repository/DB/check session |
| Restore chỉ bằng đổi deleted=false trong UI | Server chưa chấp nhận restore | RESTORE/CREATE mới có điều kiện |
| Test chỉ một thứ tự commit | Bỏ sót race đối xứng | Test UPDATE-first và DELETE-first |

## 22. Checklist nghiệm thu

- [ ] Revision được server cấp cho từng note khi UPDATE/DELETE/RESTORE commit.
- [ ] BaseRevision/ETag là tiền điều kiện cho mọi thao tác ghi liên quan.
- [ ] Server kiểm phiên bản **atomically** với ghi state và change event.
- [ ] DELETE tạo tombstone có ID, scope, revision và không chỉ xóa vật lý ngay.
- [ ] UPDATE dựa trên phiên bản trước tombstone không thể tạo lại note.
- [ ] Có chính sách riêng cho RESTORE hoặc tạo bản ghi mới sau xóa.
- [ ] Operation ID được giữ trong Room outbox cùng payload bất biến.
- [ ] Server có semantics idempotency/receipt và thời hạn lưu rõ.
- [ ] Room commit bản nháp và outbox cùng transaction.
- [ ] Outbox có trạng thái READY/IN_FLIGHT/CONFLICT/ACKED và recovery sau crash.
- [ ] ACK operation cũ không đặt dirty=false khi còn draft/operation mới.
- [ ] Thao tác phụ thuộc trên cùng note được serialize/coalesce/rebase an toàn.
- [ ] 412/409 được chuyển sang nhánh conflict, không retry mù.
- [ ] Remote DELETE trong khi local dirty được ghi conflict mà không mất draft.
- [ ] Remote UPSERT cũ không ghi đè tombstone version mới.
- [ ] Delta server phát DELETE/tombstone có thể replay trong thời hạn cam kết.
- [ ] Apply delta và nextCursor được lưu trong cùng transaction Room.
- [ ] Khi cursor expired, có snapshot/reconciliation giữ local pending.
- [ ] WorkManager dùng constraints/retry/backoff và trigger tiếp sau batch.
- [ ] UI phân biệt đã lưu local, pending, synced, deleted và conflict.
- [ ] Logout/account switch không thể áp event hoặc outbox vào sai scope.
- [ ] Có test hai thứ tự commit, idempotency retry, crash trước/sau transaction.
- [ ] Có test tombstone retention, 410 expired, response duplicate và revoke quyền.
- [ ] Không ghi token hoặc nội dung note nhạy cảm vào log.
- [ ] Khi người dùng xóa/restore, hành vi và khả năng mất dữ liệu được giải thích rõ.

## 23. Tổng kết

**Cập nhật và xóa cạnh tranh** không thể giải quyết chỉ bằng một cờ deleted hoặc một thời điểm updatedAt. Cần **revision do server cấp**, **tiền điều kiện ghi** như If-Match, **tombstone có phiên bản** và một **chính sách giải quyết conflict được định nghĩa rõ**. Hai thứ tự cạnh tranh phải được xử lý: DELETE r7 trước khiến UPDATE r7 bị từ chối; UPDATE r7 trước khiến DELETE r7 bị từ chối. Một hành động mới được người dùng xác nhận mới có thể tạo revision tiếp theo.

Ở Android, **Room** giữ bản nháp, outbox operation ID bất biến và conflict snapshot; **WorkManager** gửi/retry khi có mạng mà không làm mất tiến độ sau crash. **ViewModel/StateFlow + Compose** phản ánh trạng thái local, đang sync và cần giải quyết. Khi kéo thay đổi server, phải áp **event UPSERT/DELETE/tombstone và cursor trong cùng transaction Room** để tránh bỏ sót hoặc hồi sinh dữ liệu do replay.

Một thiết kế được coi là đáng tin khi thử được **hai thứ tự commit, response bị mất, retry trùng, dirty local gặp tombstone, worker bị hủy, cursor hết hạn và account switching**. Điều quan trọng nhất là **không biến một thao tác stale thành restore trái ý người dùng, không tự xóa bản nháp chưa đồng bộ và không nhận dữ liệu khác quyền chỉ vì còn một cursor cũ**.

### Tài liệu tham khảo

- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — Room DAO and transactions](https://developer.android.com/training/data-storage/room/accessing-data)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Android Developers — Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines)
- [Android Developers — Kotlin Flow](https://developer.android.com/kotlin/flow)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Now in Android example](https://github.com/android/nowinandroid)
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
- [HTTP Conditional Requests — RFC 9110 (If-Match, ETag)](https://www.rfc-editor.org/rfc/rfc9110#section-13)







