# Kiểm tra xung đột phiên bản và lựa chọn giữ nội dung

Một người học sửa ghi chú trên điện thoại khi mất mạng. Cùng lúc, họ mở chính ghi chú đó trên web và sửa một đoạn khác. Khi Android có mạng trở lại, **hai bản đều có thay đổi hợp lệ từ cùng một bản gốc**. Nếu ứng dụng âm thầm chọn bản đến sau, nó có thể làm mất nội dung người học đã viết. Nếu ứng dụng hiển thị hộp thoại “Có xung đột” nhưng không kiểm tra phiên bản lần nữa sau khi người học chọn, tác vụ nền vẫn có thể ghi đè quyết định đó.

Bài **“Kiểm tra xung đột phiên bản và lựa chọn giữ nội dung”**, thuộc chương **Kiểm thử dữ liệu** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**, hướng dẫn thiết kế và kiểm thử các lựa chọn **giữ bản trên máy**, **giữ bản trên máy chủ**, **giữ cả hai bản** và khi nào mới nên **gộp thay đổi**. Các ví dụ dùng **Kotlin, Room, ViewModel/StateFlow, Jetpack Compose, WorkManager**, kiểm thử repository/HTTP và phục hồi khi offline, đổi tài khoản hoặc process death.

**Nguyên tắc quan trọng:** xung đột là **trạng thái dữ liệu cần người dùng hoặc chính sách được chứng minh giải quyết**; không phải một lỗi mạng nên retry liên tục. Mọi lựa chọn giữ nội dung phải có điều kiện phiên bản, được ghi bền vững và không được làm mất bản người dùng chưa xác nhận bỏ.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **revision trên server**, **generation chỉnh sửa local**, **bản gốc đã đồng bộ (base)** và bản nháp hiện tại.
2. Nhận biết **xung đột thực sự** khi cả local và remote thay đổi từ cùng một base, khác với mất mạng, retry hoặc bản sao cũ.
3. Giải thích optimistic concurrency, `If-Match`/`ETag`, số phiên bản và phản hồi HTTP `409 Conflict` hoặc `412 Precondition Failed`.
4. Tách trạng thái `DIRTY`, `SENDING`, `CONFLICT`, `WAITING_AUTH`, `ACKNOWLEDGED` và `DELETED`.
5. Lưu đủ **base/local/remote snapshots** để xem khác biệt và chọn phương án mà không xóa sớm dữ liệu.
6. Mô tả chính xác ba lựa chọn giữ local, giữ server, giữ cả hai cùng hậu quả của mỗi lựa chọn.
7. Dùng transaction Room và idempotency key để tránh mất ghi chú hoặc tạo nhiều bản sao khi retry.
8. Kiểm tra quyết định giải quyết vẫn hợp lệ nếu server có revision mới trong lúc người dùng xem dialog.
9. Ngăn một ACK của lệnh cũ xóa nhầm trạng thái pending của bản nháp mới hơn.
10. Tách xung đột nội dung khỏi quyền truy cập tài khoản, lỗi mạng, bản ghi bị xóa và version migration.
11. Kiểm thử ViewModel/Compose có các trạng thái **Đang đồng bộ**, **Cần giải quyết**, **Đang giải quyết**, **Lỗi có thể thử lại**, **Đã đồng bộ**.
12. Viết unit tests cho hàm phân loại và các lựa chọn; integration tests với Room, fake HTTP/MockWebServer và WorkManager.
13. Kiểm thử mất mạng, process death, đăng xuất, chuyển A↔B và hai lần bấm liên tiếp.
14. Xây ma trận test, bài thực hành độc lập và checklist trước khi phát hành.

## 2. Tình huống cố định: cùng ghi chú A/N42, hai thiết bị

**Ứng dụng giả định:** StudyNotes lưu các note theo khóa `(accountId,noteId)`, Room là nguồn dữ liệu hiển thị trên Android; mỗi lệnh sửa offline được ghi vào outbox; WorkManager gửi khi đủ điều kiện. Backend hỗ trợ **kiểm tra version khi cập nhật** và trả về phiên bản mới khi thành công. Giả định này là **hợp đồng của ví dụ**, không phải Android hoặc mọi server tự cung cấp.

| Thành phần | Giá trị |
|---|---|
| Tài khoản đang sửa | **A** |
| Ghi chú | **A/N42** |
| Bản đồng bộ gần nhất trên Android (base) | Server revision **7** |
| Nội dung base B7 | `Kotlin cơ bản` |
| Android offline sửa từ B7 | `Kotlin cơ bản\n- Flow trên điện thoại` |
| Local edit generation | **101** (bộ đếm tại máy, **không** phải server revision) |
| Web, cùng account A, sửa từ B7 | `Kotlin cơ bản\n- Room trên web` |
| Nội dung server hiện tại | Server revision **8** |
| Một ghi chú độc lập trên account B | **B/N42 = “WorkManager”** |
| Lệnh Android định gửi | `UPDATE A/N42 if base=7` |

Ký hiệu sử dụng:

- **B**: base snapshot, bản được cả hai nhánh biết ở lần sync trước.
- **L**: local snapshot, thay đổi trên Android chưa được server xác nhận.
- **R**: remote snapshot, bản server hiện tại đã xác minh theo account.
- **v7/v8/v9**: **server revision** trong contract giả định, tăng khi server commit; mã thực tế có thể là opaque ETag, không được client tự cộng một.
- **g101/g102**: **local edit generation**, tăng khi user sửa trên máy; không so sánh số học với server revision.
- **C101**: command/outbox ID ổn định, có thể dùng làm idempotency key nếu backend hỗ trợ.

### 2.1. Hai nhánh độc lập từ cùng base

~~~mermaid
flowchart TD
    Base["Base A/N42, server rev 7\nKotlin cơ bản"] --> Local["Android offline, gen 101\n+ Flow trên điện thoại"]
    Base --> Remote["Web commit, server rev 8\n+ Room trên web"]
    Local --> Send["Worker gửi If-Match rev 7"]
    Remote --> Server["Server hiện ở rev 8"]
    Send --> Conflict{"Precondition hợp lệ?"}
    Server --> Conflict
    Conflict -->|Không| Snapshot["Lưu conflict: base + local + remote"]
    Snapshot --> Choice["User chọn giữ máy / server / cả hai"]
    Choice --> Guard["Kiểm quyền + revision lần nữa"]
    Guard --> Commit["Commit bền vững, không làm mất bản"]
~~~

**Đây là xung đột nội dung thật**: Android có sửa so với B7 và server cũng đã thay đổi. Nó không phải lỗi `IOException` và không thể được giải quyết an toàn bằng cách cứ gửi lại `If-Match: 7` cho đến khi server chấp nhận.

### 2.2. Phân biệt tài khoản với thiết bị

Android và web trong ví dụ đều đang sửa **A/N42**. B/N42 chỉ dùng kiểm thử **cô lập tài khoản**: B/N42 có cùng noteId nhưng không liên quan tới xung đột của A. Không được tải, merge, ghi đè hoặc hiển thị B/N42 như “bản remote” của A/N42.

### 2.3. Các nhánh test không cộng dồn

Ca “chọn giữ máy”, “giữ server”, “giữ cả hai”, “remote đã xóa”, “đổi account” là **những fixture riêng**, trừ khi test mô tả rõ một chuỗi sự kiện. Mỗi case phải reset Room/outbox/mock server về dữ kiện tương ứng, tránh thay đổi ở case trước làm sai case sau.

## 3. Những khái niệm phải tách bạch

| Khái niệm | Ví dụ | Nguồn quyết định |
|---|---|---|
| Server version / ETag | `rev=7`, sau đó `rev=8` | Server |
| Local generation | `g101` sau khi sửa offline | Thiết bị/Room transaction |
| Base snapshot | Body của revision 7 | Bản được đồng bộ thành công gần nhất |
| Local draft | Body “Flow trên điện thoại” | Người học trên Android |
| Remote current | Body “Room trên web” tại rev 8 | Server, theo quyền account A |
| Conflict record | Base + local + remote + observed rev | Room |
| Resolution intent | KEEP_LOCAL / KEEP_REMOTE / KEEP_BOTH | Người học hoặc chính sách được công bố |
| Command ID | `C101` | Outbox/client, dùng idempotency theo contract |
| ACK | Server xác nhận **command cụ thể** | Backend |
| Sync worker state | ENQUEUED/RUNNING/SUCCEEDED | WorkManager, không thay ACK nghiệp vụ |

### 3.1. Revision của server không phải local version

Nếu local generation 101 lớn hơn server revision 8, **không** suy Android “mới hơn server”. Hai số thuộc hệ quy chiếu khác. Có thể dùng timestamps để hiển thị ngữ cảnh, nhưng đồng hồ thiết bị lệch, sửa offline và độ trễ mạng khiến **last-write-wins theo timestamp** rất dễ mất dữ liệu.

### 3.2. ETag có thể là chuỗi opaque

Khi API dùng `ETag`, client phải giữ nguyên validator do server trả và gửi `If-Match` đúng contract. Không tự parse `"v8"` rồi tăng thành `"v9"`, không dựa vào hash body do client tự tạo trừ khi server quy định rõ. Strong/weak ETags và cách compare do HTTP semantics xác định; conditional writes cần validator phù hợp (thường strong ETag).

### 3.3. Một ghi chú có nhiều trạng thái độc lập

Một note có thể vừa có **local draft chưa ACK** vừa có **remote conflict** đang chờ người dùng. `isLoading=false` không nói nó đã đồng bộ. Đừng rút gọn tất cả thành Boolean `synced`.

## 4. Nhận diện xung đột theo dữ liệu: base, local, remote

Điểm cốt lõi là so sánh **hai nhánh thay đổi dựa trên cùng base**:

| Local so với B | Remote so với B | Kết luận sơ bộ |
|---|---|---|
| Không đổi | Không đổi | Không có thay đổi |
| Có đổi | Không đổi | Chỉ local sửa; gửi có điều kiện nếu base còn hợp lệ |
| Không đổi | Có đổi | Có thể nhận remote; kiểm các trạng thái khác trước |
| Có đổi | Có đổi, nội dung giống nhau | Có thể là thay đổi tương đương; cần contract xác nhận |
| Có đổi | Có đổi, nội dung khác nhau | Có **xung đột cần giải quyết** hoặc merge có chứng minh |
| Local sửa, remote xóa | Tombstone/delete conflict | Không tự resurrect hoặc xóa local |
| Local xóa, remote sửa | Delete-vs-update conflict | Chính sách riêng, không tự bỏ edit |

**Chú ý:** bảng là **phân loại nghiệp vụ** khi đã có đủ snapshots và quyền. API precondition thất bại vẫn phải được xử lý theo revision server, kể cả nội dung hiển thị tình cờ giống nhau (ví dụ metadata khác hoặc server validator thay đổi).

### 4.1. Cùng nội dung không có nghĩa cùng trạng thái server

Nếu người học và web đều gõ cùng một body nhưng title/tag/attachment khác nhau, compare body không đủ. Nếu server revision đã đổi, app cần kiểm đầy đủ field nằm trong conflict domain trước khi tự đánh dấu ACK.

### 4.2. Không lấy “nội dung mới nhất” chỉ bằng updatedAt

`updatedAt` có thể do server định nghĩa, do client gửi hoặc chịu lệch đồng hồ. Trong optimistic concurrency, **precondition** do server kiểm là cơ chế tránh lost update. Timestamps có thể giúp người dùng nhận ra bản nào được sửa gần đây, nhưng **không phải quyền tự overwrite**.

### 4.3. Nếu ứng dụng không giữ base snapshot?

Có thể vẫn phát hiện precondition `412` nhờ server version, nhưng khó hiển thị **thay đổi nào đến từ từng nhánh** để merge chính xác. Nên lưu tối thiểu base/đặc tả nội dung cần đối chiếu theo chính sách, hoặc tải revision base nếu backend có history. Không tự suy B7 từ L101 khi L đã sửa.

## 5. Optimistic concurrency và phản hồi từ backend

Một API giả định:

~~~http
GET /accounts/A/notes/N42
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
ETag: "rev-7"
Content-Type: application/json

{"noteId":"N42","body":"Kotlin cơ bản"}
~~~

Sau khi web đã commit `"rev-8"`, Android thử cập nhật với validator cũ:

~~~http
PUT /accounts/A/notes/N42
Authorization: Bearer <redacted>
If-Match: "rev-7"
Idempotency-Key: C101
Content-Type: application/json

{"body":"Kotlin cơ bản\n- Flow trên điện thoại"}
~~~

Server có thể trả:

~~~http
HTTP/1.1 412 Precondition Failed
ETag: "rev-8"
Content-Type: application/json

{"code":"VERSION_CONFLICT"}
~~~

**Đây là API contract minh họa**: endpoint, `Idempotency-Key` và error JSON là do backend giả định hỗ trợ. Theo HTTP, `412 Precondition Failed` gắn với điều kiện `If-Match` không thỏa. Một API dùng `version` trong body hoặc quy tắc nghiệp vụ khác có thể trả `409 Conflict`. Không cố bắt mọi backend phải dùng cùng status; repository **map theo contract thực tế**.

### 5.1. Vì sao GET lại sau 412?

Android phải biết server hiện có gì (R8), nhưng việc nhận ETag mới **không tự cho phép ghi đè**. Repository có thể GET phiên bản hiện tại kèm validator, kiểm quyền và lưu snapshot conflict cho UI. Nếu response 412 đã chứa đầy đủ remote snapshot theo contract, có thể dùng trực tiếp, nhưng không suy mọi server đều trả body đó.

### 5.2. If-Match giúp tránh lost update

~~~text
Client biết revision 7.
Server đang là revision 8.
Client PUT If-Match rev7.
Server từ chối thay đổi trên bản đã cũ.
=> Nội dung revision 8 không bị overwrite âm thầm.
~~~

Nếu người dùng quyết định **giữ local** sau khi nhìn remote rev8, lần write mới phải kiểm `If-Match: rev8` (hoặc precondition tương đương) và chịu khả năng server đã sang rev9, buộc đánh giá lại.

### 5.3. Không thay bằng “force=true” không có kiểm soát

Một endpoint “force overwrite” bỏ qua version check dễ phá nội dung web vừa cập nhật sau khi dialog hiển thị. Nếu sản phẩm cần cơ chế override, backend phải có authorization, audit, chính sách bảo vệ dữ liệu và contract chính xác. Trong bài này ưu tiên **conditional write với version hiện được người học xem**.

### 5.4. 409, 412, 401, 403, 404 và lỗi mạng không giống nhau

| Kết quả | Ý nghĩa cần kiểm tra | Hành động sơ bộ |
|---|---|---|
| 2xx + server revision/ACK | Command được chấp nhận theo contract | Xác nhận đúng command và version |
| 409 | Có thể là domain conflict theo API contract | Phân loại, lấy snapshot nếu cần |
| 412 | Precondition `If-Match` không thỏa | Không overwrite; mở conflict resolution |
| 401 | Phiên/credential có vấn đề | Refresh/reauth theo contract; không coi là conflict nội dung |
| 403 | Không có quyền thao tác note | Chặn write; có thể yêu cầu owner/admin |
| 404 | Không tìm thấy hoặc bị ẩn theo security policy | Phân biệt deleted/not found khi có căn cứ |
| Timeout/IOException | Không rõ server đã nhận command chưa | Retry **cùng idempotency key**, đối chiếu ACK trước khi kết luận |
| 5xx | Server lỗi tạm hoặc kết quả chưa chắc chắn | Backoff/idempotency; không tự loại local draft |

### 5.5. ACK bị mất không phải chắc chắn request chưa commit

Server có thể đã ghi revision 8/9 nhưng kết nối đứt trước khi Android nhận response. Nếu client retry với command ID mới, có thể tạo thay đổi lặp hoặc duplicate note. Dùng **idempotency key bền vững** và endpoint cho phép truy vấn trạng thái command nếu có; contract server phải quy định dedupe và phạm vi hiệu lực của key.

## 6. Các phương án “giữ nội dung” có nghĩa chính xác gì?

Khi B7, L101 và R8 khác nhau, UI có thể đưa ra ba lựa chọn:

| Lựa chọn | Nội dung muốn giữ | Hệ quả cần cho người học biết |
|---|---|---|
| **Giữ bản trên máy** | L101 trở thành nội dung chính, sau write có điều kiện | Có thể **thay thế** thay đổi “Room trên web”; nên cho xem trước/giữ lịch sử |
| **Giữ bản máy chủ** | R8 trở thành nội dung chính | Chỉnh sửa “Flow trên điện thoại” sẽ bị bỏ khỏi bản chính; cần xác nhận hoặc lưu bản dự phòng |
| **Giữ cả hai bản** | R8 giữ ở A/N42; L101 trở thành một ghi chú mới | Không mất hai nhánh, nhưng sẽ có hai ghi chú; cần ID mới và dedupe |
| **Gộp có kiểm soát** (nếu được hỗ trợ) | Kết hợp phần không đụng nhau | Cần 3-way merge, validation, xác nhận; không bảo đảm tự động đúng ngữ nghĩa |

### 6.1. Giữ bản trên máy không đồng nghĩa bỏ precondition

Sau khi người học xem R8, họ chọn giữ L101: app phải tải/giữ validator R8 phù hợp và tạo một **resolution command mới** gửi có điều kiện từ revision 8. Nếu server đã đổi thành R9 trong lúc dialog mở, kết quả lại conflict. **Không lặp ghi vô hạn bằng cách tăng version hoặc auto-force.**

### 6.2. Giữ bản máy chủ phải xử lý bản local bị bỏ

Trước khi thay L101 bằng R8 trong Room, UI nên nói rõ thay đổi trên máy sẽ bị loại khỏi ghi chú chính. Có thể lưu bản dự phòng/undo theo chính sách. Transaction phải **vô hiệu hóa outbox command C101** để Worker không gửi lại L101 sau khi user chọn server.

### 6.3. Giữ cả hai không thể chỉ nhân đôi UI row

Một bản mới cần **noteId ổn định**. Nếu backend cho client tạo UUID và chấp nhận ID này, có thể cấp UUID ở máy rồi sync `CREATE` qua outbox. Nếu backend là nguồn duy nhất cấp noteId, app cần local temporary ID và ánh xạ idempotent khi server ACK, không cứ retry là tạo note mới.

### 6.4. Chọn một phương án là một quyết định theo snapshot

Nếu người học đã xem R8 và đang cân nhắc, lựa chọn của họ áp dụng **với xung đột B7–L101–R8**. Nếu local tiếp tục sửa thành g102 hoặc remote đổi thành R9, không được âm thầm áp quyết định cũ lên dữ liệu mới. Cần đối chiếu snapshot/generation/remote validator tại lúc commit.

## 7. UX phải hiển thị sự khác nhau mà không đánh lừa

Giao diện giải quyết xung đột nên có:

- Tên ghi chú và **đúng account**.
- Thời điểm chỉnh sửa (nếu đáng tin, có nhãn timezone), cùng revision/nguồn khi hữu ích.
- Vùng xem **bản trên máy** và **bản trên server** (title, body, attachments có liên quan).
- Bản gốc khi cần giải thích thay đổi (base B7).
- Các nút **Giữ trên máy**, **Giữ trên máy chủ**, **Giữ cả hai**, **Để sau**.
- Mô tả hậu quả, ví dụ “Giữ trên máy sẽ thay nội dung hiện tại trên máy chủ”.
- Nút hủy; khi offline vẫn xem được snapshots đã lưu, nhưng **không hứa server đã cập nhật**.
- Trạng thái rõ: **đang kiểm tra phiên bản**, **đang áp dụng**, **cần xem lại phiên bản mới**, **đã giải quyết**.

### 7.1. Không dùng một nút “Đồng bộ lại” mơ hồ

Một vòng retry đơn thuần với `If-Match: rev7` sẽ tiếp tục 412. Người học cần hiểu tại sao có hai bản và chọn cách xử lý; không khiến họ nghĩ retry là một cách “sửa mạng” cho conflict nội dung.

### 7.2. Giữ cả hai thường an toàn hơn, nhưng không luôn tối ưu

Nhân đôi hàng nghìn ghi chú sẽ tạo rác và khó tìm kiếm. Có thể đề xuất **Giữ cả hai** khi mức rủi ro mất dữ liệu cao, nhưng vẫn cần cho người học hiểu có bản sao mới và có cách quản lý sau đó.

### 7.3. Không in toàn bộ nội dung private vào notification/log

Dialog trong app sau khi xác thực phù hợp là nơi hiển thị nội dung. Notification có thể báo chung “Có thay đổi cần giải quyết”, không đưa thân ghi chú A/N42 vào lock screen. Crash logs/analytics chỉ giữ error category, conflict count; không gửi raw snapshots nếu không cần.

## 8. Mô hình domain tách SyncResult khỏi ResolutionChoice

Một mô hình Kotlin giúp không nhầm lỗi mạng với xung đột:

~~~kotlin
sealed interface UploadOutcome {
    data class Accepted(
        val commandId: String,
        val newServerVersion: String
    ) : UploadOutcome

    data class VersionConflict(
        val currentServerVersion: String
    ) : UploadOutcome

    data object RequiresAuthentication : UploadOutcome
    data object AccessDenied : UploadOutcome
    data object RemoteMissing : UploadOutcome
    data class TemporaryFailure(val reason: String) : UploadOutcome
}

enum class ResolutionChoice {
    KEEP_LOCAL,
    KEEP_REMOTE,
    KEEP_BOTH
}

data class NoteKey(
    val accountId: String,
    val noteId: String
)

data class NoteSnapshot(
    val title: String,
    val body: String
)
~~~

`UploadOutcome.Accepted` **không** nói mọi local changes đã ACK: nó nói server xác nhận một `commandId` và version cụ thể. Nếu người dùng sửa thêm local sau khi command được gửi, generation mới vẫn pending.

### 8.1. Lỗi HTTP phải map ở repository

ViewModel không cần kiểm `if(status==412)` trong Composable. HTTP adapter chuyển response thành `VersionConflict`, repository lấy snapshot có quyền và lưu conflict, ViewModel hiển thị một `ConflictUiState` nhất quán.

### 8.2. Tách lựa chọn khỏi hành động ghi dữ liệu

Người học nhấn `KEEP_REMOTE` là một **request**. Sau đó repository phải thực hiện transaction/kiểm phiên bản/đặt lại outbox; chỉ khi commit thành công UI mới tuyên bố đã áp dụng.

### 8.3. Không dùng String “409” làm trạng thái UI

Dùng sealed classes/enums có ngữ nghĩa, có mapping lỗi để hiển thị thông điệp phù hợp, hỗ trợ localization, accessibility và các test transitions ổn định.

## 9. Mô hình dữ liệu Room: giữ những gì để phục hồi?

Một cách tối giản nhưng đủ phân tách:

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
    val serverVersion: String?,
    val localGeneration: Long,
    val pendingSync: Boolean,
    val deletedLocally: Boolean = false
)

@Entity(
    tableName = "note_conflicts",
    primaryKeys = ["accountId", "noteId"]
)
data class ConflictEntity(
    val accountId: String,
    val noteId: String,
    val conflictId: String,
    val baseVersion: String,
    val remoteVersion: String,
    val localGeneration: Long,
    val baseTitle: String,
    val baseBody: String,
    val localTitle: String,
    val localBody: String,
    val remoteTitle: String,
    val remoteBody: String
)

@Entity(tableName = "outbox")
data class OutboxCommandEntity(
    @PrimaryKey val commandId: String,
    val accountId: String,
    val noteId: String,
    val operation: String,
    val baseServerVersion: String?,
    val localGeneration: Long,
    val payloadTitle: String,
    val payloadBody: String,
    val status: String
)
~~~

Đây là **schema học tập rút gọn**, không phải schema production hoàn chỉnh. Ứng dụng thực cần migration, index, kích thước snapshot, encryption/privacy phù hợp, tombstone, attachment references, owner scoping và trạng thái command rõ ràng. `NoteEntity.serverVersion` mang **version đã được server ACK/biết theo contract**, không được tự cập nhật lên `remoteVersion` chỉ vì client tải R8 nếu local đang có conflict.

### 9.1. Tại sao lưu conflict trong Room thay vì chỉ trong ViewModel?

Process có thể bị hệ thống kết thúc khi dialog đang mở. Nếu conflict chỉ nằm trong RAM, Android mất base/L/R và có thể retry lệnh cũ, dẫn đến mất dữ liệu. Room transaction đảm bảo conflict record và trạng thái outbox được commit nhất quán theo chính sách.

### 9.2. Vì sao cần base snapshot?

Có thể hiển thị 3-way diff: điều gì chỉ do local sửa, điều gì chỉ do web sửa, điều gì cả hai cùng sửa. Với văn bản dạng rich text/markdown và attachments, merge phức tạp hơn so sánh string; giữ base giúp tránh tự nhận “không xung đột” khi cả hai nhánh cùng thay đoạn.

### 9.3. Dùng composite key account/note

A/N42 và B/N42 là hai tài nguyên khác nhau. Dao/query/update/delete conflict/outbox **phải lọc cả hai khóa**. Một câu `WHERE noteId=:noteId` là nguồn lỗi cross-account đặc biệt nguy hiểm khi test dùng note IDs giống nhau.

### 9.4. Giữ local snapshot ngay cả khi editor sửa tiếp

Nếu conflict được phát hiện ở g101 nhưng người học vẫn viết g102, cần xác định lựa chọn áp vào g101 hay g102. Không để dialog của g101 vô tình ghi đè g102. Có thể khóa editor trong lúc resolve hoặc lưu generation và phát hiện mismatch để yêu cầu refresh dialog.

## 10. Trạng thái command và conflict khác nhau

Một workflow minh họa:

~~~text
LOCAL_DIRTY
  → QUEUED
  → SENDING
  → ACKNOWLEDGED (khi server xác nhận command cụ thể)
  ↘ CONFLICT (precondition không thỏa)
  ↘ WAITING_AUTH (không có credential hợp lệ)
  ↘ RETRY_PENDING (lỗi mạng tạm thời)
  ↘ CANCELLED/SUPERSEDED (được thay bằng lệnh giải quyết mới)
~~~

### 10.1. Không retry mãi trạng thái CONFLICT

`WorkManager.Result.retry()` phù hợp lỗi tạm thời; một conflict không tự biến mất bằng cách gửi lại cùng version cũ. Worker nên **ghi CONFLICT vào Room** và hoàn tất lượt xử lý phù hợp; đợi người học quyết định hoặc chính sách merge có kiểm chứng.

### 10.2. WAITING_AUTH không phải CONFLICT

Nếu token A hết hạn hoặc account đã logout, app chưa được phép quyết định giữ bản server/local bằng quyền của B. Chờ đăng nhập A; không dùng token B gửi command của A.

### 10.3. ACK phải đối chiếu commandId và generation

Nếu C101 gửi body g101, user tiếp tục sửa thành g102 trong lúc mạng chậm, ACK của C101 chỉ xác nhận g101. UI không được đặt `pendingSync=false` cho g102. Đó là lỗi mất bản nháp rất thường gặp nếu code chỉ gọi `UPDATE notes SET pendingSync=0 WHERE noteId=N42`.

### 10.4. Lệnh bị thay thế không được sống lại

Khi user chọn KEEP_REMOTE, C101 phải chuyển sang trạng thái `SUPERSEDED`/`CANCELLED` trong transaction trước khi worker tiếp tục gửi. Nếu C101 đã ở trạng thái đang gửi, cần token/generation check khi ACK về và cơ chế reconcile server để không ghi đè quyết định mới.

## 11. State machine xung đột theo góc nhìn người học

~~~kotlin
sealed interface ConflictUiState {
    data object Loading : ConflictUiState

    data class ReadyToChoose(
        val conflictId: String,
        val key: NoteKey,
        val base: NoteSnapshot,
        val local: NoteSnapshot,
        val remote: NoteSnapshot,
        val remoteVersion: String
    ) : ConflictUiState

    data class Applying(
        val conflictId: String,
        val choice: ResolutionChoice
    ) : ConflictUiState

    data class NeedsReviewAgain(
        val conflictId: String,
        val reason: String
    ) : ConflictUiState

    data class Resolved(
        val key: NoteKey,
        val choice: ResolutionChoice
    ) : ConflictUiState

    data class CannotResolve(
        val message: String
    ) : ConflictUiState
}
~~~

| Chuyển trạng thái | Hợp đồng |
|---|---|
| Loading → ReadyToChoose | Đã tải conflict được lưu đúng account và hiện tại đủ quyền xem |
| ReadyToChoose → Applying | Người học nhấn một lựa chọn, chặn duplicate taps |
| Applying → Resolved | Transaction/response phù hợp đã thành công theo định nghĩa |
| Applying → NeedsReviewAgain | Local generation hoặc server version đã thay đổi |
| Applying → CannotResolve | Không đủ quyền, dữ liệu không tồn tại hoặc lỗi cần xử lý |
| NeedsReviewAgain → ReadyToChoose | Refresh snapshots và hiển thị bản mới để người học chọn lại |

**Không** cho UI hiển thị Resolved ngay khi user nhấn nút: với KEEP_LOCAL có thể còn phải gửi conditional write lên server. Nếu offline và chỉ lưu một **quyết định chờ sync**, trạng thái phù hợp là `ResolutionQueued` hoặc `PendingSync`, **không phải “Đã lưu trên máy chủ”**.

## 12. Quy trình đồng bộ hai pha: phát hiện rồi giải quyết

Một lời gọi HTTP và một transaction Room **không** nằm trong cùng một database transaction. Giữ transaction mở trong lúc chờ mạng làm tăng thời gian khóa và dễ phát sinh lỗi. Vì vậy, tách các bước:

~~~mermaid
flowchart TD
    Outbox["Room: C101 QUEUED, base rev7, local g101"] --> Send["Worker gửi PUT If-Match rev7"]
    Send --> Response{"HTTP outcome"}
    Response -->|2xx| Ack["Room transaction: ACK đúng C101 + g101"]
    Response -->|401 / 403| Auth["WAITING_AUTH / FORBIDDEN theo contract"]
    Response -->|IOException| Retry["RETRY_PENDING, cùng command ID"]
    Response -->|409 / 412| Fetch["Lấy server snapshot R8 đúng account A"]
    Fetch --> Verify{"g101 và command C101 còn hiện hành?"}
    Verify -->|Có| Persist["Room transaction: lưu base/L101/R8; C101=CONFLICT"]
    Verify -->|Không| Reconcile["Không ghi đè g102; tái đánh giá command"]
    Persist --> Dialog["ViewModel Flow -> Compose: user chọn"]
    Dialog --> Choice{"KEEP_LOCAL / KEEP_REMOTE / KEEP_BOTH"}
    Choice --> Guard["Check phiên + generation + remote snapshot"]
    Guard --> Commit["Commit local/conditional HTTP + idempotency"]
~~~

### 12.1. Trước khi gửi

Worker đọc outbox theo `accountId` và `commandId`, kiểm trạng thái command, xác định credential của **đúng account A**. Không lấy session B đang active rồi gửi C101 của A bằng token B. Dữ liệu gửi có **baseServerVersion** đã ghi khi tạo command; không thay thế phiên bản này bằng version mới vô điều kiện trước request.

### 12.2. Khi server trả 412

Worker không tiếp tục retry `PUT If-Match rev7`. Repository cần lấy R8 bằng credential có quyền, lưu conflict snapshot và chuyển command sang trạng thái chờ giải quyết. Nếu trong lúc GET R8, user trên máy đã sửa tiếp thành g102, không tạo dialog tự động áp quyết định lên g102; conflict record phải gắn generation chính xác hoặc đánh dấu cần kiểm tra lại.

### 12.3. Khi response lỗi không chắc server đã commit

Nếu timeout sau PUT, không biết server đã áp command hay chưa. Retry **cùng commandId và nội dung command được cố định**, theo hợp đồng idempotency backend; hoặc truy vấn trạng thái command nếu API hỗ trợ. Không tự phát sinh `C102` thay cho C101 rồi gửi payload mới như thể command cũ chưa xảy ra.

### 12.4. Khi server trả ACK

Trong Room transaction, so khớp `commandId` và `localGeneration`. Có thể cập nhật `lastAckedServerVersion`; chỉ được xóa `pendingSync` của note nếu **không có generation mới hơn** hoặc command pending khác. ACK không phải tín hiệu “xóa toàn bộ outbox của note”.

## 13. Room transaction: lưu xung đột và khóa phiên bản

Một DAO minh họa một số điểm kiểm tra:

~~~kotlin
@Dao
interface ConflictDao {
    @Query(
        "SELECT * FROM note_conflicts " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): ConflictEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(entity: ConflictEntity)

    @Query(
        "DELETE FROM note_conflicts " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId AND conflictId = :conflictId"
    )
    suspend fun deleteIfSame(
        accountId: String,
        noteId: String,
        conflictId: String
    ): Int
}

@Dao
interface OutboxDao {
    @Query(
        "SELECT * FROM outbox " +
        "WHERE commandId = :commandId LIMIT 1"
    )
    suspend fun find(commandId: String): OutboxCommandEntity?

    @Query(
        "UPDATE outbox SET status = :newStatus " +
        "WHERE commandId = :commandId " +
        "AND accountId = :accountId " +
        "AND status = :expectedStatus"
    )
    suspend fun changeStatus(
        commandId: String,
        accountId: String,
        expectedStatus: String,
        newStatus: String
    ): Int
}
~~~

`changeStatus` trả về số rows thay đổi. Nếu trả **0**, trạng thái đã đổi hoặc command không còn ở vị trí dự kiến. Không tiếp tục commit một lựa chọn dựa trên snapshot cũ mà không kiểm. Khi cần đối chiếu `localGeneration` hoặc `noteId` trong câu UPDATE, thêm điều kiện vào SQL; ví dụ trên cố ý tối giản, **không phải một giao thức đồng bộ đầy đủ**.

### 13.1. Pseudocode transaction lúc phát hiện conflict

~~~kotlin
suspend fun persistVersionConflict(
    db: AppDatabase,
    commandId: String,
    observed: RemoteVersionedNote
): ConflictPersistResult = db.withTransaction {
    val cmd = db.outboxDao().find(commandId)
        ?: return@withTransaction ConflictPersistResult.Stale

    val note = db.notesDao().find(
        cmd.accountId,
        cmd.noteId
    ) ?: return@withTransaction ConflictPersistResult.Stale

    if (cmd.status != "SENDING" ||
        note.localGeneration != cmd.localGeneration
    ) {
        // Người học đã sửa tiếp hoặc command được xử lý.
        return@withTransaction ConflictPersistResult.Stale
    }

    val base = db.baseSnapshotsDao()
        .findForCommand(commandId)
        ?: return@withTransaction ConflictPersistResult.Stale

    db.conflictDao().upsert(
        ConflictEntity(
            accountId = cmd.accountId,
            noteId = cmd.noteId,
            conflictId = "conflict:$commandId",
            baseVersion = cmd.baseServerVersion!!,
            remoteVersion = observed.version,
            localGeneration = cmd.localGeneration,
            baseTitle = base.title,
            baseBody = base.body,
            localTitle = note.title,
            localBody = note.body,
            remoteTitle = observed.title,
            remoteBody = observed.body
        )
    )

    db.outboxDao().changeStatus(
        commandId,
        cmd.accountId,
        expectedStatus = "SENDING",
        newStatus = "CONFLICT"
    )
    ConflictPersistResult.Persisted
}
~~~

**Đây là pseudocode Kotlin kiến trúc:** `AppDatabase`, `RemoteVersionedNote`, `ConflictPersistResult` và `baseSnapshotsDao` là các kiểu cần triển khai; `!!` chỉ minh họa contract của lệnh UPDATE bắt buộc có baseVersion, production phải validate null trước. Trong production, kiểm row count của `changeStatus`, owner/epoch, tránh `ConflictEntity` ghi đè conflict mới hơn và xử lý snapshot kích thước lớn. Transaction giữ được tính nhất quán của các bảng local, **không biến GET HTTP trước đó thành một giao dịch nguyên tử với server**.

### 13.2. Check-and-set không chỉ ở ViewModel

Một người có thể bấm **Giữ trên máy** hai lần nhanh, hoặc Worker và UI cùng thao tác. Disable button là UX; khóa logic phải ở repository/DB bằng transaction, expected conflictId, generation và trạng thái command. UI không phải ranh giới duy nhất chống double-submit.

### 13.3. Conflict snapshot phải đủ để khôi phục

Nếu app bị kill trước khi người học chọn, mở lại bằng Room `Flow` có thể render đúng B7/L101/R8. Nếu một snapshot không đọc được do lỗi schema/migration, phải giữ local note và command ở trạng thái an toàn; không xóa conflict để “dọn lỗi”.

## 14. Giữ bản trên máy: một write mới có điều kiện

Hợp đồng khi user chọn **KEEP_LOCAL** cho B7/L101/R8:

1. User đã xem local L101 và remote R8.
2. Repository xác minh cùng account A, conflictId và local generation g101 còn hiện hành.
3. Tạo **resolution command mới** (ví dụ `RESOLVE-C101-LOCAL`), payload L101, precondition **remote version 8**.
4. Nếu offline, có thể lưu trạng thái **ResolutionQueued** trong Room, không tuyên bố server đã ghi.
5. Khi online, gửi conditional write `If-Match: "rev-8"` theo contract.
6. Nếu 2xx/ACK và không có sửa local mới, cập nhật version được server cấp (ví dụ server rev9), đánh dấu command đúng đã ACK.
7. Nếu server đã sang rev9 trước PUT, nhận 412 **mới**; lấy R9, giữ L101 và yêu cầu xem lại. Không tự force.

### 14.1. Không giả sử server luôn lên rev9

Version `rev9` là ví dụ nếu server tiến từ 8 lên 9. Backend thực có thể phát token opaque, UUID hoặc ETag. Chỉ ghi `newServerVersion` do server phản hồi, không tính `8+1` ở Android.

### 14.2. Nội dung web có thể bị thay thế

Nếu chọn KEEP_LOCAL, remote body R8 “Room trên web” không còn là body chính sau khi conditional write thành công. UX phải nêu hậu quả này, có thể cho xem diff hoặc lưu recovery snapshot theo chính sách. “Giữ bản máy” không phải một **merge**.

### 14.3. Test server đổi tiếp ngay khi người dùng chọn

~~~text
Given:
  Conflict UI đang hiện remote version 8, local g101.
When:
  Một thiết bị khác commit server rev9.
  User bấm Giữ trên máy, app PUT If-Match rev8.
Then:
  Server trả 412.
  Local g101 vẫn còn.
  App không hiện "Đã đồng bộ".
  Conflict được refresh với R9; user chọn lại.
~~~

### 14.4. Test click lặp hai lần

Hai thao tác KEEP_LOCAL không được tạo hai resolution commands khác nhau cho cùng conflictId nếu một command đã được chấp nhận. Có thể dùng unique key `(conflictId, resolutionType)` hoặc một resolutionAttemptId được ghi bền vững trong Room; bảo đảm idempotency của phía server.

## 15. Giữ bản máy chủ: bỏ local thay đổi có kiểm soát

KEEP_REMOTE là lựa chọn **rõ ràng loại thay đổi local khỏi bản chính**. Với fixture, kết quả ở A/N42 sẽ là nội dung R8 “Room trên web”.

### 15.1. Trước khi áp dụng

- Kiểm đúng account/session.
- Kiểm conflictId + local generation: nếu editor đã sửa từ g101 sang g102, không được bỏ g102 dựa trên dialog cũ.
- Xác minh R8 vẫn là snapshot mà người dùng muốn nhận; nếu backend đã sang R9, nên refresh UI/cho xem lại theo hợp đồng.
- Lưu bản L101 vào bản dự phòng/undo nếu sản phẩm cam kết; retention và bảo mật phải rõ.
- Vô hiệu hóa command C101 trước khi Worker có cơ hội gửi lại; không chỉ set một Boolean `pendingSync=false`.

### 15.2. Local transaction phải được thiết kế nguyên tử

~~~text
BEGIN Room transaction
  verify conflictId matches
  verify note.accountId/noteId and localGeneration == 101
  verify command C101 is CONFLICT (or defined safe state)
  record recovery copy of L101 if policy requires
  mark C101 SUPERSEDED
  replace NoteEntity body/title with chosen R8
  set known serverVersion to R8 as received
  clear conflict record only when consistent
  set pendingSync based on all remaining commands
COMMIT
~~~

**Không đặt “đã cập nhật lên server” ở bước này:** với KEEP_REMOTE, app đang **nhận** server snapshot R8. Nếu server kịp sang R9, dữ liệu R8 có thể không còn mới nhất; lần đọc/sync tiếp theo phải phát hiện và cập nhật theo contract, không âm thầm ghi ngược R8 lên server.

### 15.3. Worker cũ đang gửi thì sao?

Đây là race cần test. Nếu C101 đã gửi và server có thể commit, ứng dụng **không thể thu hồi một request HTTP chỉ bằng đổi trạng thái Room**. Có thể yêu cầu backend hỗ trợ cancel/idempotency/status lookup, hoặc reconcile kết quả C101 rồi mới áp dụng chọn remote bằng cơ chế an toàn. Trong fixture chính, C101 đã bị server từ chối 412 và chuyển CONFLICT nên không còn write thành công đang bay; test khác phải mô phỏng race riêng.

### 15.4. Test không resurrect local

~~~text
Given: C101=CONFLICT, user chọn KEEP_REMOTE.
When: App restart; Worker scan outbox lần nữa.
Then: C101 không được gửi lại.
      A/N42 hiển thị R8.
      L101 chỉ còn trong recovery/undo nếu đã cam kết.
~~~

## 16. Giữ cả hai: bản sao phải có identity và idempotency

**KEEP_BOTH** thường an toàn hơn trước nguy cơ mất nội dung, nhưng việc tạo bản sao vẫn có thể thất bại/đúp nếu app offline hoặc server không ACK.

Trong fixture:

- A/N42 là nhánh remote R8 (“Room trên web”).
- Một ghi chú mới thuộc **account A**, ví dụ `A/N99` (ID giả định), chứa local L101 (“Flow trên điện thoại”).
- Cả hai phải được hiển thị, phân biệt tên gợi ý như “Bản trên máy (sao chép)”.
- Không lấy `B/N42` làm ghi chú mới và không cho bản sao của A lọt vào danh sách B.

### 16.1. Nếu backend chấp nhận client-assigned noteId

Android có thể tạo UUID **một lần khi user chọn KEEP_BOTH**, ghi clone và `CREATE` outbox trong cùng Room transaction. Retry dùng **cùng ID** và **cùng commandId/idempotency key**; không gọi `UUID.randomUUID()` lại mỗi khi Worker thức dậy.

### 16.2. Nếu server chỉ cấp ID

Tạo local temporary ID ổn định, outbox command có idempotency key, rồi sau ACK map temp ID sang server ID **bằng transaction**, cập nhật references/navigation tương ứng. Nếu response ACK bị mất, truy vấn trạng thái idempotency thay vì tạo thêm bản sao mỗi lần retry.

### 16.3. Transaction giữ cả hai phía

~~~text
BEGIN Room transaction
  verify A/N42 + conflictId + localGeneration
  preserve original A/N42 as current remote snapshot/policy
  create A/<newId> with local L101; pendingSync=true
  enqueue CREATE(A/<newId>) with stable commandId
  mark original C101 SUPERSEDED
  remove conflict record with matching conflictId
COMMIT
~~~

Nếu remote R8 hiện là snapshot cũ và server đã lên R9, đừng đưa nội dung R8 vào trạng thái “đã được server đồng bộ mới nhất” mà không kiểm. Có thể hiển thị local cached remote với cảnh báo cần refresh; bản local clone vẫn được giữ.

### 16.4. Bài test quan trọng: retry không tăng số bản sao

~~~text
Given:
  User đã chọn KEEP_BOTH, Room tạo clone A/temp-123.
  CREATE command id=RESOLVE-42-BOTH.
When:
  Lần upload đầu timeout sau server commit.
  WorkManager retry cùng commandId.
Then:
  Backend dedupe/tìm ACK của command.
  Room chỉ có một clone liên quan conflict.
  Không sinh temp-124/temp-125 mỗi retry.
~~~

Nếu backend không hỗ trợ idempotency, không thể hứa mạnh rằng một lần tạo sẽ không tạo bản sao khi response thất lạc. Phải thiết kế dedupe phía server hoặc reconciliation bằng khóa nghiệp vụ trước khi khẳng định exactly-once.

## 17. Gộp thay đổi: 3-way merge chỉ an toàn khi có chứng minh

Ngoài ba lựa chọn giữ bản, một ứng dụng chỉnh sửa ghi chú có thể hỗ trợ **gộp**:

~~~text
Base B7:
  title = "Kotlin"
  body  = "Tổng quan"

Local L101:
  title = "Kotlin Flow"
  body  = "Tổng quan"

Remote R8:
  title = "Kotlin"
  body  = "Tổng quan\nRoom"
~~~

Vì local chỉ sửa title và remote chỉ sửa body, một chiến lược **field-level merge** được xác nhận có thể tạo:

~~~text
Merged:
  title = "Kotlin Flow"
  body  = "Tổng quan\nRoom"
~~~

Nhưng khi cả hai sửa **cùng body**, tự ghép từng dòng có thể đổi nghĩa hoặc mất định dạng markdown/rich text. Nếu attachment được xóa ở một nhánh và thêm ở nhánh kia, merge phải xử lý metadata/ownership riêng. Không tự merge chỉ vì hai string đều khác base.

### 17.1. Quy tắc 3-way sơ bộ theo field

~~~kotlin
sealed interface MergeFieldResult<out T> {
    data class Merged<T>(val value: T) : MergeFieldResult<T>
    data object Conflict : MergeFieldResult<Nothing>
}

fun <T> mergeField(
    base: T,
    local: T,
    remote: T
): MergeFieldResult<T> = when {
    local == remote ->
        MergeFieldResult.Merged(local)
    local == base ->
        MergeFieldResult.Merged(remote)
    remote == base ->
        MergeFieldResult.Merged(local)
    else ->
        MergeFieldResult.Conflict
}
~~~

Đây là quy tắc minh họa cho một **field nguyên tử**. Nó không giải quyết thứ tự các dòng văn bản, merge lists, deleted attachments hay CRDT/OT. Nếu cả local và remote đổi cùng field thành hai giá trị khác nhau, trả Conflict để user xem.

### 17.2. Test merge cần cả trường hợp không gộp được

| Base | Local | Remote | Kết quả |
|---|---|---|---|
| `A` | `A` | `B` | Merged(B) |
| `A` | `B` | `A` | Merged(B) |
| `A` | `B` | `B` | Merged(B) |
| `A` | `B` | `C` | Conflict |
| `A` | `A` | `A` | Merged(A) |

Không tự biến `Conflict` thành `Merged(local)` chỉ vì local có timestamp mới hơn. Nếu server có version mới trong lúc user xem bản merge, kết quả merge cũng phải được gửi với precondition remote version đã xem.

## 18. WorkManager: conflict là nghiệp vụ chờ giải quyết

Worker đồng bộ nên xử lý một vòng công việc đủ điều kiện, **không mở UI giải quyết xung đột từ background**.

~~~kotlin
class SyncNotesWorker(
    appContext: Context,
    params: WorkerParameters,
    private val syncCoordinator: SyncCoordinator
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountKey =
            inputData.getString("account_key")
                ?: return Result.failure()

        return when (
            syncCoordinator.processEligibleCommands(
                accountKey
            )
        ) {
            SyncRunOutcome.Completed ->
                Result.success()

            SyncRunOutcome.TransientNetworkError ->
                Result.retry()

            SyncRunOutcome.RequiresUserAction ->
                Result.success()
        }
    }
}
~~~

Đây là **khung triển khai có dependency injection**: `SyncCoordinator` và `SyncRunOutcome` do ứng dụng định nghĩa, WorkerFactory phải tạo worker với dependency phù hợp. `Result.success()` cho `RequiresUserAction` chỉ có nghĩa **vòng xử lý đã ghi trạng thái chờ người dùng bền vững vào Room**, không nói mọi note đã đồng bộ. Phải có cơ chế lên lịch lại khi user giải quyết/đăng nhập.

### 18.1. Worker không mang “phiên hiện tại” làm owner

Nếu work được enqueue cho account A, lúc chạy có thể session UI là B. Coordinator phải đọc command theo owner A và credential hợp lệ của A; nếu A không còn quyền thì chuyển `WAITING_AUTH` và ngừng. Không lấy token B từ một singleton rồi gửi lệnh A.

### 18.2. Không retry vô hạn với 412

Một 412 đã được ghi thành CONFLICT không được trả Retry mãi. Nếu Worker liên tục chạy lại, vừa hao pin vừa không giải quyết nội dung. User hoặc policy auto-merge có chứng minh mới tạo resolution command.

### 18.3. Ủy quyền và xóa ghi chú

Nếu server trả 403 hoặc note đã bị xóa, không mặc định tạo bản copy rồi upload bằng account khác. Phân biệt `Forbidden`, `NotFound/Deleted` và `Conflict`. Một lựa chọn “Giữ cả hai” sau khi quyền bị thu hồi cũng phải tuân theo **quyền tạo ghi chú** của account.

### 18.4. WorkInfo.Success không thay thế trạng thái outbox

UI nên quan sát Room `ConflictEntity`/`CommandStatus` để hiển thị “Cần giải quyết”, “Đang chờ gửi” hoặc “Đã đồng bộ”, không chỉ dựa vào `WorkInfo.State.SUCCEEDED`.

## 19. ViewModel: trình tự UI state cho giải quyết xung đột

Một ViewModel có thể kết hợp Room Flow và session:

~~~kotlin
class ConflictViewModel(
    private val savedState: SavedStateHandle,
    private val repository: ConflictRepository
) : ViewModel() {

    private val accountId: String =
        checkNotNull(savedState["accountId"])
    private val noteId: String =
        checkNotNull(savedState["noteId"])

    val uiState: StateFlow<ConflictUiState> =
        repository.observeConflict(
            NoteKey(accountId, noteId)
        ).map { conflict ->
            if (conflict == null) {
                ConflictUiState.Loading
            } else {
                ConflictUiState.ReadyToChoose(
                    conflictId = conflict.conflictId,
                    key = NoteKey(
                        conflict.accountId,
                        conflict.noteId
                    ),
                    base = NoteSnapshot(
                        conflict.baseTitle,
                        conflict.baseBody
                    ),
                    local = NoteSnapshot(
                        conflict.localTitle,
                        conflict.localBody
                    ),
                    remote = NoteSnapshot(
                        conflict.remoteTitle,
                        conflict.remoteBody
                    ),
                    remoteVersion = conflict.remoteVersion
                )
            }
        }.stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000L),
            ConflictUiState.Loading
        )
}
~~~

Đây là **mẫu trình bày read-only**; `ConflictRepository.observeConflict` và các action chọn phương án chưa được triển khai. Production phải có state riêng cho “không còn conflict”, session/authorization gate và trạng thái Applying/NeedsReviewAgain. Không dùng `Loading` mãi khi conflict đã được giải quyết chỉ vì `observeConflict()` trả null.

### 19.1. Khi người học nhấn lựa chọn

ViewModel gọi repository method nhận `conflictId`, `localGeneration` và `remoteVersion` từ snapshot người học đang xem. Repository **đọc lại** state trong Room và kiểm account/epoch; không tin các giá trị do UI truyền như quyền ghi.

### 19.2. Chuyển màn khi account đổi

Nếu dialog A/N42 đang mở, người học logout A rồi login B, root/navigation phải đóng protected graph A, không hiển thị nội dung conflict A cho B. ViewModel test quan sát state, Compose/integration test đảm bảo không có nội dung A chớp trong phiên B.

### 19.3. StateFlow không phải lịch sử mọi trạng thái

Từ ReadyToChoose → Applying → Resolved có thể diễn ra nhanh; `StateFlow` conflates các cập nhật và collector chậm có thể chỉ nhận trạng thái cuối. Muốn test trạng thái Applying có thể quan sát, fake repository nên **giữ thao tác đang chờ**; không mong mọi gán state đều phát ra tuần tự trong mọi lịch.

### 19.4. Đổi phiên bản trong lúc đang áp dụng

Nếu server trả 412 lần nữa khi KEEP_LOCAL, ViewModel phải hiển thị `NeedsReviewAgain` rồi nội dung R9 đã fetch; không tự tiếp tục ghi cho tới khi người học xem phiên bản mới.

## 20. Jetpack Compose: trình bày lựa chọn và hậu quả

Một Composable thuần hiển thị state nhận từ ViewModel:

~~~kotlin
@Composable
fun ConflictResolutionScreen(
    state: ConflictUiState,
    onChoose: (ResolutionChoice, String) -> Unit,
    onLater: () -> Unit
) {
    when (state) {
        ConflictUiState.Loading ->
            CircularProgressIndicator()

        is ConflictUiState.ReadyToChoose -> {
            Column {
                Text("Có hai phiên bản ghi chú")
                Text("Bản trên máy: " + state.local.body)
                Text("Bản trên máy chủ: " + state.remote.body)

                Text(
                    "Giữ bản trên máy có thể thay thế " +
                    "thay đổi trên máy chủ."
                )

                Button(
                    onClick = {
                        onChoose(
                            ResolutionChoice.KEEP_LOCAL,
                            state.conflictId
                        )
                    }
                ) {
                    Text("Giữ bản trên máy")
                }

                Button(
                    onClick = {
                        onChoose(
                            ResolutionChoice.KEEP_REMOTE,
                            state.conflictId
                        )
                    }
                ) {
                    Text("Giữ bản máy chủ")
                }

                Button(
                    onClick = {
                        onChoose(
                            ResolutionChoice.KEEP_BOTH,
                            state.conflictId
                        )
                    }
                ) {
                    Text("Giữ cả hai bản")
                }

                TextButton(onClick = onLater) {
                    Text("Để sau")
                }
            }
        }

        is ConflictUiState.Applying ->
            CircularProgressIndicator()

        is ConflictUiState.NeedsReviewAgain ->
            Text("Ghi chú đã đổi; cần xem lại phiên bản")

        is ConflictUiState.Resolved ->
            Text("Đã áp dụng lựa chọn")

        is ConflictUiState.CannotResolve ->
            Text(state.message)
    }
}
~~~

Ví dụ **lược giản**: ứng dụng thực cần đặt `Modifier.verticalScroll`/layout cho nội dung dài, so sánh diff có ngữ cảnh, công bố quyền riêng tư, accessibility semantics, nút xác nhận khi bỏ local và **không cho nút bấm lặp khi Applying**. Nên hiển thị đúng tên account/note và bản được sửa gần đây theo thông tin đáng tin, không chỉ hai đoạn body lớn.

### 20.1. Callback phải mang conflictId của bản user đã xem

Khi `onChoose(KEEP_LOCAL, conflictId)`, repository kiểm conflictId còn khớp với record hiện hành. Nếu đã thay bởi R9, trả NeedsReviewAgain. Nếu chỉ gọi `resolve(noteId)`, một dialog cũ có thể áp lên conflict mới.

### 20.2. Thông báo “Đã áp dụng” cần nghĩa rõ

Với KEEP_REMOTE, Room có thể cập nhật local ngay. Với KEEP_LOCAL, nếu đang offline, chỉ có resolution command chờ gửi. UI nên ghi “Đã lưu lựa chọn trên thiết bị; sẽ đồng bộ khi có mạng” thay vì “Đã cập nhật máy chủ” trước ACK.

### 20.3. Accessibility và quyết định mất dữ liệu

Các nút có nhãn rõ; màu sắc không phải tín hiệu duy nhất. Với KEEP_REMOTE, có thể yêu cầu xác nhận “Bạn sẽ bỏ thay đổi chưa đồng bộ trên máy. Giữ bản sao dự phòng?”; tránh destructive action được kích hoạt bởi tap nhầm.

## 21. Kế hoạch test theo các tầng

| Tầng | Điều cần chứng minh | Công cụ phù hợp |
|---|---|---|
| **Pure unit** | Phân loại base/local/remote, merge field, lựa chọn hợp lệ | JUnit/Kotlin |
| **Repository unit** | 412 → fetch R8 → CONFLICT; error mapping/guard | Fake API, fake DAO, runTest |
| **Room integration** | Transaction không mất local, account isolation, outbox dedupe | Room in-memory, AndroidX Test |
| **HTTP contract/integration** | If-Match, 409/412, ETag, lost ACK/idempotency | MockWebServer hoặc server test fixture |
| **Worker tests** | Không retry conflict vô hạn; WAITING_AUTH; pending commands | AndroidX WorkManager Testing |
| **ViewModel Flow** | ReadyToChoose → Applying → Queued/Resolved/NeedsReviewAgain | Turbine, TestDispatcher |
| **Compose UI** | Hiển thị rõ snapshots, xác nhận chọn, chặn click lặp | Compose UI Test |
| **Device/E2E** | Offline, process death, đổi account, hai client chỉnh cùng note | Emulator + thiết bị thật + backend test |

### 21.1. Test không đồng nghĩa ép backend theo một contract chưa có

Nếu API thực hỗ trợ revision token trong JSON thay `If-Match`, test nên khẳng định **precondition được áp đúng ở server**, không buộc HTTP header này khi contract khác. Nhưng test phải chứng minh **hai writers cùng base không thể âm thầm ghi đè nhau**.

### 21.2. Test ViewModel không thay test Room transaction

Một fake repository có thể trả `ConflictUiState.Resolved` ngay mà không thực hiện atomic outbox update. Unit test UI sẽ pass trong khi Worker vẫn có C101 và ghi đè lựa chọn sau restart. Vì vậy phải có integration test Room/outbox.

### 21.3. Test từng nhánh độc lập

KEEP_LOCAL, KEEP_REMOTE, KEEP_BOTH đều bắt đầu với B7/L101/R8 và trạng thái C101=CONFLICT. Sau mỗi case, tạo lại fixture bằng ID/versions đúng, không tái dùng một database đã giải quyết conflict.

## 22. Unit test thuần: phân loại ba snapshot

Một hàm thuần giúp tách quy tắc phân loại khỏi Room/HTTP:

~~~kotlin
enum class Divergence {
    UNCHANGED,
    LOCAL_ONLY,
    REMOTE_ONLY,
    SAME_CHANGE,
    CONFLICT
}

fun classifyDivergence(
    base: NoteSnapshot,
    local: NoteSnapshot,
    remote: NoteSnapshot
): Divergence {
    val localChanged = local != base
    val remoteChanged = remote != base

    return when {
        !localChanged && !remoteChanged ->
            Divergence.UNCHANGED
        localChanged && !remoteChanged ->
            Divergence.LOCAL_ONLY
        !localChanged && remoteChanged ->
            Divergence.REMOTE_ONLY
        local == remote ->
            Divergence.SAME_CHANGE
        else ->
            Divergence.CONFLICT
    }
}
~~~

Đoạn này chỉ so sánh title/body. Trong sản phẩm thực, một note còn có tags, attachments, deleted flag, rich-text structure; domain comparison phải bao gồm **các trường được server coi là một phần của nội dung/version**. Hàm phân loại **không thay server precondition**, và `SAME_CHANGE` không phải ACK.

### 22.1. Test bảng phân loại

~~~kotlin
class DivergenceTest {
    private val base =
        NoteSnapshot("Kotlin", "Kotlin cơ bản")

    @Test
    fun localAndRemoteChangedDifferentlyIsConflict() {
        val local = base.copy(
            body = "Kotlin cơ bản\nFlow trên điện thoại"
        )
        val remote = base.copy(
            body = "Kotlin cơ bản\nRoom trên web"
        )

        assertEquals(
            Divergence.CONFLICT,
            classifyDivergence(base, local, remote)
        )
    }

    @Test
    fun onlyLocalChangeIsLocalOnly() {
        val local = base.copy(title = "Kotlin Flow")

        assertEquals(
            Divergence.LOCAL_ONLY,
            classifyDivergence(base, local, base)
        )
    }

    @Test
    fun onlyRemoteChangeIsRemoteOnly() {
        val remote = base.copy(body = "Room mới")

        assertEquals(
            Divergence.REMOTE_ONLY,
            classifyDivergence(base, base, remote)
        )
    }

    @Test
    fun equivalentChangesAreNotTreatedAsDifferentBodies() {
        val same = base.copy(title = "Kotlin Flow")
        assertEquals(
            Divergence.SAME_CHANGE,
            classifyDivergence(base, same, same)
        )
    }
}
~~~

### 22.2. Kiểm thử nội dung tiếng Việt, Unicode và xuống dòng

Không tự `trim()` hoặc chuẩn hóa tất cả whitespace trong so sánh nếu người học có thể dùng định dạng Markdown, code fence, dấu cách đầu dòng hoặc nội dung khác biệt có ý nghĩa. Test chuỗi Unicode, emoji, CRLF/LF theo contract, dấu tiếng Việt, đoạn dài và attachment metadata. Chọn chính sách normalize rõ, tránh merge làm mất định dạng.

### 22.3. Property-based tests nếu cần

Có thể tạo nhiều `NoteSnapshot` bất kỳ để kiểm invariants:

- `classify(B,B,B)==UNCHANGED`.
- Nếu `L!=B` và `R==B` thì `LOCAL_ONLY`.
- Nếu `L==R!=B` thì `SAME_CHANGE`.
- Nếu `L!=B, R!=B, L!=R` thì `CONFLICT`.

Không bắt random test thay thế các fixture dễ hiểu B7/L101/R8; nên dùng cả hai.

## 23. HTTP contract test: request phải mang phiên bản gốc

Với backend giả định dùng HTTP `If-Match`, các bài test cần xác minh **request thực gửi gì**, không chỉ fake repo trả một enum.

Ví dụ khung test bằng `MockWebServer`:

~~~kotlin
@Test
fun staleIfMatchBecomesVersionConflict() = runTest {
    val server = MockWebServer()
    server.start()

    try {
        // Response cho PUT của Android: server đang ở rev8.
        server.enqueue(
            MockResponse()
                .setResponseCode(412)
                .addHeader("ETag", "\"rev-8\"")
                .setBody("""{"code":"VERSION_CONFLICT"}""")
        )
        // Response cho GET snapshot hiện tại.
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .addHeader("ETag", "\"rev-8\"")
                .setBody(
                    """{"noteId":"N42","body":"Room trên web"}"""
                )
        )

        val repository = buildRepositoryForTest(
            baseUrl = server.url("/"),
            accountId = "A"
        )
        repository.syncCommand("C101")

        val update = server.takeRequest()
        assertEquals("PUT", update.method)
        assertEquals("\"rev-7\"", update.getHeader("If-Match"))
        assertEquals("C101", update.getHeader("Idempotency-Key"))

        val fetch = server.takeRequest()
        assertEquals("GET", fetch.method)
    } finally {
        server.shutdown()
    }
}
~~~

**Khung test minh họa:** `buildRepositoryForTest()`, lưu `C101` vào Room và API adapter cần do dự án triển khai. `takeRequest()` là lệnh đợi request; production-quality test phải dùng timeout để tránh treo nếu repository không gọi HTTP. Nếu code HTTP chạy ở Dispatcher.IO thật, không mặc định `runTest` kiểm hết concurrency; dùng dispatcher injection hoặc integration runner phù hợp.

### 23.1. Test status theo contract thay vì giả định mã duy nhất

Nếu backend trả `409` với body `VERSION_MISMATCH`, test mapping đúng 409; nếu dùng `412` cho `If-Match`, test 412. Cần có test xác nhận `401/403/404` **không** bị map thành conflict nội dung, và timeout **không** bị map thành “server đã xóa note”.

### 23.2. Test server giữ R8 khi nhận If-Match rev7

MockWebServer xác minh client gửi header, nhưng **không tự chứng minh server thật kiểm precondition nguyên tử**. Integration/contract test phía backend cần mô phỏng hai writers cùng base rev7:

~~~text
Writer web:   UPDATE if rev7 -> thành công rev8.
Writer phone: UPDATE if rev7 -> conflict.
Server body cuối là rev8, không bị phone ghi đè.
~~~

### 23.3. Test mất ACK

Server nhận C101 và commit thành công nhưng response bị mất; client retry cùng `Idempotency-Key: C101` và payload. Test phải xác minh server dedupe hoặc báo trạng thái command theo contract, thay vì tạo revision mới hai lần. Không suy idempotency tự động chỉ vì client thêm header; **backend phải triển khai hỗ trợ**.

### 23.4. Test bảo mật: account B không update A/N42

Dùng token B khi gọi đường A/N42 phải bị server từ chối theo authorization. App cũng cần không chọn token B cho C101 của A. Đây là test backend/repository riêng, không chỉ kiểm response 412.

## 24. Room integration: kiểm atomicity của lựa chọn

Dùng Room in-memory ở test Android/instrumentation hoặc Robolectric phù hợp. Kiểm nhiều bảng sau cùng một transaction:

| Lựa chọn | Note A/N42 | Conflict | C101 cũ | Lệnh mới |
|---|---|---|---|---|
| KEEP_LOCAL, đang offline | L101, pending | Có thể giữ tới khi ACK theo policy | SUPERSEDED hoặc gắn resolution | PUT có điều kiện rev8 |
| KEEP_LOCAL, đã ACK | L101, serverVersion mới | Đã resolve | Không gửi lại | ACK đúng resolution ID |
| KEEP_REMOTE | R8 | Được xóa sau transaction | SUPERSEDED | Không tự tạo PUT ghi R8 |
| KEEP_BOTH | R8 hoặc snapshot remote theo policy | Được resolve có kiểm soát | SUPERSEDED | CREATE clone A/newId chứa L101 |
| User chọn trên stale g101 khi note đã g102 | Giữ g102 | NeedsReviewAgain | Không gửi/overwrite sai | Chưa tạo destructive action |

### 24.1. Fixture Room cần ba bản snapshot

Đừng chỉ insert một NoteEntity. Setup phải lưu B7 ở base store, L101 ở NoteEntity hiện tại, R8 trong ConflictEntity và C101 status CONFLICT. Sau lựa chọn, đọc **cả bốn nguồn** để assert.

### 24.2. Khung test keep remote

~~~kotlin
@Test
fun keepRemoteSupersedesOldLocalCommand() = runTest {
    val db = createInMemoryStudyNotesDb()
    try {
        seedConflict(
            db = db,
            accountId = "A",
            noteId = "N42",
            baseVersion = "rev-7",
            remoteVersion = "rev-8",
            localGeneration = 101L,
            commandId = "C101"
        )

        val repository = buildConflictRepository(db)
        repository.resolve(
            key = NoteKey("A", "N42"),
            conflictId = "conflict:C101",
            choice = ResolutionChoice.KEEP_REMOTE
        )

        val note = requireNotNull(
            db.notesDao().find("A", "N42")
        )
        assertEquals(
            "Kotlin cơ bản\n- Room trên web",
            note.body
        )

        val command = requireNotNull(
            db.outboxDao().find("C101")
        )
        assertEquals("SUPERSEDED", command.status)

        assertNull(
            db.conflictDao().find("A", "N42")
        )
    } finally {
        db.close()
    }
}
~~~

Các hàm `createInMemoryStudyNotesDb`, `seedConflict` và `buildConflictRepository` là **test fixture của dự án**, không phải AndroidX API sẵn có. Test này còn phải kiểm local recovery copy nếu sản phẩm cam kết, và API GET/remote freshness ở tầng khác.

### 24.3. Test crash trước và sau transaction

- **Trước commit:** Room phải giữ conflict + C101 nguyên vẹn; mở app lại còn lựa chọn.
- **Sau commit KEEP_REMOTE:** Note là R8, C101 không được gửi lại, conflict không còn theo policy.
- **Sau commit KEEP_BOTH:** original và clone tồn tại; CREATE command có stable ID.
- **Sau commit KEEP_LOCAL queued:** resolution command còn trong outbox và local chưa bị đánh dấu ACK.

Room `withTransaction` bảo vệ các thao tác trên **một database**. Đừng khẳng định nó rollback được một HTTP PUT đã commit trước đó; phải thiết kế hai pha và reconciliation.

### 24.4. Test stale generation

~~~text
Given:
  Conflict record g101, local note đã sửa tiếp thành g102.
When:
  User chọn KEEP_REMOTE từ dialog g101.
Then:
  Repository từ chối áp thay thế.
  Note g102 vẫn giữ nguyên.
  Conflict/decision được đánh dấu cần xem lại.
  Không có Worker mới gửi lệnh xóa g102.
~~~

### 24.5. Test hai lần nhấn Keep Both

Chạy hai lời gọi resolve gần đồng thời (dùng test scheduler/deferred), assert chỉ **một clone** và **một CREATE command** xuất hiện. Nếu test chỉ gọi lần lượt hai hàm mà không kiểm concurrency, có thể bỏ lọt race read-check-write. Dùng transaction constraint/unique key và test xen kẽ có chủ đích.

## 25. ACK và outbox: kiểm không xóa bản sửa mới

Một bài kiểm thử thường xuyên phát hiện lỗi:

~~~text
T0: A/N42 localGeneration=101, pendingSync=true.
T1: Worker gửi C101 (payload g101).
T2: User sửa tiếp; Room ghi localGeneration=102, pendingSync=true.
T3: Server ACK C101, trả version rev9.
Expected:
  C101 được đánh dấu ACK theo command.
  Note vẫn là nội dung g102.
  pendingSync của note vẫn true.
  Có lệnh/chiến lược gửi g102 khi đủ điều kiện.
  UI không hiển thị “Đã đồng bộ tất cả”.
~~~

### 25.1. Conditioned update trong DAO

Một chiến lược cập nhật có điều kiện:

~~~kotlin
@Dao
interface NotesAckDao {
    @Query(
        "UPDATE notes SET " +
        "serverVersion = :newVersion, " +
        "pendingSync = 0 " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId " +
        "AND localGeneration = :ackedGeneration"
    )
    suspend fun clearPendingIfCurrent(
        accountId: String,
        noteId: String,
        ackedGeneration: Long,
        newVersion: String
    ): Int
}
~~~

Nếu note đã ở g102, query trên ảnh hưởng **0 row**, không xóa pending của g102. Nhưng vẫn cần **lưu ACK C101 riêng** và cập nhật known server version/base theo quy tắc đồng bộ, bởi server đã commit g101 và lệnh g102 cần base phù hợp cho lần gửi tiếp theo. Không dùng số rows 0 để giả định server chưa nhận lệnh; transaction phải quản lý cả command log và note metadata.

### 25.2. Không ghi known serverVersion sai nghĩa

Khi ACK C101 trả rev9 trong lúc g102 đang dirty, repository cần biết **base remote mới** cho g102, nhưng không được tự coi g102 đã tồn tại trên server. Tùy schema, tách `lastAckedServerVersion`, `latestObservedRemoteVersion` và `currentLocalGeneration` để tránh trộn. Test phải mô tả version nào đi cùng command mới và nguồn cập nhật.

### 25.3. Test ACK đảo thứ tự

Nếu hai commands của cùng note được gửi song song và ACK về đảo thứ tự, app có thể ghi base version lùi hoặc báo xong sai. Một chính sách đơn giản là **serialize commands của cùng note** theo owner+noteId; nếu chạy song song, cần sequence/CAS và server precondition rõ. Test case bắt buộc có cả thứ tự bình thường và đảo thứ tự nếu kiến trúc cho concurrency.

### 25.4. WorkManager Success không là tổng ACK

Nếu một vòng Worker xử lý được C101 nhưng còn C102 hoặc `WAITING_AUTH`, `Result.success()` chỉ nói lượt work đã kết thúc theo contract. UI đọc Room/outbox summary, không chỉ `WorkInfo.State.SUCCEEDED`.

## 26. ViewModel test: Ready → Applying → Queued/Resolved/ReviewAgain

Để quan sát một `StateFlow`, hãy dùng fake repository **có thể giữ một lời gọi resolve đang pending**:

~~~kotlin
interface ConflictResolver {
    suspend fun resolve(
        key: NoteKey,
        conflictId: String,
        choice: ResolutionChoice
    ): ResolutionOutcome
}

sealed interface ResolutionOutcome {
    data object Applied : ResolutionOutcome
    data object QueuedOffline : ResolutionOutcome
    data object StaleVersion : ResolutionOutcome
    data object AccessDenied : ResolutionOutcome
}

class FakeConflictResolver : ConflictResolver {
    val result = CompletableDeferred<ResolutionOutcome>()

    override suspend fun resolve(
        key: NoteKey,
        conflictId: String,
        choice: ResolutionChoice
    ): ResolutionOutcome = result.await()
}
~~~

### 26.1. Test giả lập một lượt chọn giữ local khi online

~~~kotlin
@Test
fun keepLocalShowsApplyingUntilRepositoryFinishes() = runTest {
    val fake = FakeConflictResolver()
    val viewModel = createConflictVmForTest(
        resolver = fake,
        initialConflict = fixtureB7L101R8()
    )

    viewModel.uiState.test {
        val initial = awaitItem()
        assertTrue(initial is ConflictUiState.ReadyToChoose)

        viewModel.choose(ResolutionChoice.KEEP_LOCAL)
        runCurrent()
        assertTrue(awaitItem() is ConflictUiState.Applying)

        // Repository chưa trả; UI chưa được báo Resolved.
        expectNoEvents()

        fake.result.complete(ResolutionOutcome.Applied)
        runCurrent()
        assertTrue(awaitItem() is ConflictUiState.Resolved)

        cancelAndIgnoreRemainingEvents()
    }
}
~~~

Đây là **test scaffold**, `createConflictVmForTest`, `fixtureB7L101R8` và `choose` do bạn triển khai dựa trên ViewModel thật. Trong test cần `MainDispatcherRule`, `runTest` và Turbine; chú ý `StateFlow` conflation: fake giữ request pending để Applying có thể được quan sát, không ép mọi gán state phải emit khi diễn ra trong cùng lượt scheduler.

### 26.2. Test lựa chọn offline không báo server đã ghi

Nếu fake trả `ResolutionOutcome.QueuedOffline`, ViewModel cần state như `ResolutionQueued`/`PendingSync` (bổ sung vào sealed UI state theo hợp đồng), không `Resolved(đã đồng bộ server)`. Test thông điệp UI cụ thể: “Đã lưu lựa chọn trên thiết bị; sẽ đồng bộ khi có mạng”.

### 26.3. Test stale version chuyển NeedsReviewAgain

~~~text
Given:
  ReadyToChoose(conflictId=C101,remoteVersion=rev8).
When:
  User chọn KEEP_LOCAL.
  Server trả lại conflict vì current=rev9.
Then:
  Applying → NeedsReviewAgain.
  Không Resolved.
  Repository giữ local L101 và tải R9.
~~~

### 26.4. Test nút bị bấm lặp

Trong khi Applying, `choose()` lần hai phải bị bỏ qua hoặc nối vào cùng resolution attempt theo policy. Test fake đếm số lần gọi repository: với một conflictId và một lượt quyết định, **không được tạo hai resolution commands**.

## 27. WorkManager test và xử lý lỗi mạng có kiểm soát

### 27.1. Test conflict không tạo vòng retry vô hạn

~~~text
Given:
  C101 gửi If-Match rev7.
  Backend trả 412 và cung cấp R8.
When:
  Worker xử lý một lượt.
Then:
  C101/ConflictEntity được ghi trạng thái CONFLICT.
  Worker không tiếp tục retry cùng command chỉ do 412.
  UI đọc Room và hiển thị "Cần giải quyết".
~~~

### 27.2. Test lỗi mạng tạm thời

~~~text
Given:
  C101 đang SENDING, mất kết nối trước ACK.
When:
  Worker kết thúc lượt với TransientNetworkError.
Then:
  Command còn bền trong outbox.
  Retry dùng cùng commandId/payload/precondition.
  Không báo conflict chỉ vì IOException.
  Không tạo ghi chú clone mới tự động.
~~~

### 27.3. Test mất quyền của account A

~~~text
Given:
  Work A có command cho A/N42.
  UI session hiện là B.
When:
  Token A không hợp lệ.
Then:
  Không dùng credential B gửi A/N42.
  Command A chuyển WAITING_AUTH theo contract.
  Worker không mở dialog đăng nhập từ background.
  UI B không hiển thị snapshot conflict A.
~~~

### 27.4. Test trạng thái sau process death

Với test database file và WorkManager Testing theo khả năng môi trường:

1. Ghi B7/L101/R8 + C101=CONFLICT vào Room.
2. Kết thúc/recreate process trong môi trường test thích hợp.
3. Mở app lại bằng phiên A đã xác minh.
4. Conflict vẫn có thể được hiển thị và lựa chọn chưa mất.
5. Không tự submit C101 như một retry network khi chưa có quyết định.

`Room.inMemoryDatabaseBuilder` không chứng minh persistence qua process death; cần test với database file và cleanup. `ActivityScenario.recreate()` không tương đương process death. Tách test lifecycle và test persistence cho chính xác.

## 28. Những xung đột khó: xóa, attachment, quyền và phiên cũ

Không phải xung đột nào cũng là hai chuỗi body khác nhau.

### 28.1. Server đã xóa ghi chú, Android offline vẫn sửa

~~~text
Base rev7: A/N42 tồn tại.
Android: sửa body g101 khi offline.
Web: xóa A/N42, server tạo tombstone rev8.
Android gửi PUT If-Match rev7.
Server: conflict / deleted theo contract.
~~~

**Không được** tự tạo lại A/N42 vì local “mới hơn” hoặc vì user chọn KEEP_LOCAL mà không có quyền/contract khôi phục. UX có thể cho **Giữ nội dung trên máy thành một ghi chú mới** nếu account A còn quyền tạo note, và giữ bản sao dự phòng phù hợp. Nếu backend hỗ trợ restore tombstone có kiểm soát, đó là một action khác với bình thường KEEP_LOCAL, cần kiểm permission và revision.

### 28.2. Android xóa note, web sửa cùng lúc

~~~text
Base rev7: A/N42 tồn tại.
Android offline: đánh dấu xóa tại g101.
Web: sửa body rồi commit rev8.
Sync: DELETE If-Match rev7 thất bại.
~~~

Không âm thầm xóa revision 8 hoặc bỏ local delete intent. Phải hiển thị rõ “Bạn đã xóa trên máy, nhưng ghi chú được chỉnh sửa trên máy chủ”, cho chọn **Giữ bản mới**, **Xóa sau khi xem**, hoặc phương án theo sản phẩm. Với xóa có tính phá hủy, xem xét xác nhận riêng.

### 28.3. Attachment metadata khác blob

Một note có thể có title/body được merge nhưng ảnh/PDF đính kèm đã bị thay hoặc xóa. Blob có thể lưu app-private dưới URI/path, còn server có attachment IDs/hashes. Đừng chỉ so body rồi coi conflict đã giải quyết. Test việc giữ cả hai phải bảo toàn file còn được phép truy cập, upload không trùng và không tạo đường dẫn nội bộ bị lộ qua server.

### 28.4. Quyền bị thu hồi trong khi dialog mở

Người học A đã xem R8. Trước khi nhấn KEEP_LOCAL, server thu hồi quyền sửa note. App phải hiển thị AccessDenied/RequiresAuth theo contract; không biến 403 thành 412, không dùng bản cached để bypass quyền. Có thể cung cấp tính năng xuất/lưu bản nháp local nếu chính sách bảo mật và quyền còn cho phép; không tự gửi sang account B.

### 28.5. Người dùng đã sửa tiếp trên Android

Conflict record g101 không được áp lên note g102 khi người học tiếp tục gõ. Có hai thiết kế hợp lệ:

- **Khóa editor** khi đang giải quyết; yêu cầu UI rõ và có backup.
- **Cho editor tiếp tục** nhưng khi chọn, repository phát hiện generation đổi và yêu cầu xem lại conflict với local g102.

Không tự cắt nội dung g102 theo lựa chọn dựa trên snapshot cũ.

### 28.6. Server đổi trong lúc user đang xem diff

Nếu UI đang xem R8 và web gửi R9, lúc KEEP_LOCAL app dùng precondition rev8 sẽ thất bại. Repo phải giữ L, tải R9 và yêu cầu xem lại. Nếu KEEP_REMOTE, app nên revalidate remote snapshot mà user định nhận; khi R9 tồn tại, nêu rõ lựa chọn của user đang áp dụng cho bản R8, không hứa “bản mới nhất” khi chưa xác minh.

### 28.7. Mất mạng ngay sau chọn

KEEP_LOCAL có thể được lưu `ResolutionQueued` trong Room, UI báo chờ sync; không hiển thị “Đã cập nhật server”. Nếu user đóng app, WorkManager sau đó thực hiện conditional write. Nếu lại nhận 412, quay về conflict với remote version mới; không auto-force.

### 28.8. Concurrent taps và worker restart

Người học bấm KEEP_BOTH hai lần, process chết rồi WorkManager retry; một resolution attempt đã được ghi bền phải được tái sử dụng. Test cần xác nhận clone ID/command ID không thay đổi, và server dedupe được theo contract.

### 28.9. Conflict do schema/version của app

Một JSON parse error, migration lỗi hoặc API schema không tương thích **không phải cùng loại** với nội dung bị cả hai nơi sửa. Không đánh dấu `CONFLICT` chỉ để cho user chọn ghi đè. Đây là lỗi compatibility/data migration cần trạng thái và kiểm thử khác, có thể yêu cầu update app.

## 29. Ma trận kiểm thử xung đột và lựa chọn giữ nội dung

Mỗi dòng dưới đây là **ca độc lập** hoặc một thứ tự sự kiện được nêu rõ. Bắt đầu với B7/L101/R8 và C101=CONFLICT trừ khi có fixture khác.

| # | Fixture / thao tác | Kết quả cần xác minh |
|---:|---|---|
| 1 | B=L=R | Không conflict |
| 2 | Chỉ local khác base | LOCAL_ONLY, conditional sync phù hợp |
| 3 | Chỉ remote khác base | REMOTE_ONLY, không mất local edit |
| 4 | L=R nhưng khác B | SAME_CHANGE; không nhầm thành ACK |
| 5 | L và R cùng thay body khác nhau | CONFLICT, giữ cả hai snapshots |
| 6 | Local sửa title, remote sửa body | 3-way field merge có thể gộp nếu contract cho phép |
| 7 | Hai bên sửa cùng title khác nhau | MergeFieldResult.Conflict |
| 8 | Hai bên sửa cùng đoạn Markdown | Không tự merge làm mất định dạng |
| 9 | Server rev7, If-Match rev7 | Có thể commit nếu đủ quyền |
| 10 | Server rev8, If-Match rev7 | 412 hoặc conflict theo API contract |
| 11 | GET sau 412 trả R8 | Lưu đúng remote snapshot/validator |
| 12 | 412 body không có snapshot | GET R8 hoặc state chờ fetch |
| 13 | API trả 409 domain version conflict | Map đúng conflict theo contract |
| 14 | Server trả 401 | Không coi là conflict nội dung |
| 15 | Server trả 403 | Không cho overwrite nếu thiếu quyền |
| 16 | Server trả 404/tombstone | Không tự resurrect note |
| 17 | Mất mạng trước PUT | Giữ outbox và payload C101 |
| 18 | Mất ACK sau server commit | Retry cùng idempotency key C101 |
| 19 | Server không hỗ trợ idempotency | Không tuyên bố exactly-once, cần reconciliation |
| 20 | GET R8 xảy ra sau local edit g102 | Không ghi đè g102 bằng conflict g101 |
| 21 | KEEP_LOCAL, remote vẫn R8 | PUT If-Match rev8, ACK version mới |
| 22 | KEEP_LOCAL, remote đổi R9 | NeedsReviewAgain, không force |
| 23 | KEEP_LOCAL khi offline | ResolutionQueued, không báo server ACK |
| 24 | KEEP_LOCAL nhấn hai lần | Một resolution attempt theo policy |
| 25 | KEEP_LOCAL ACK và g101 vẫn hiện hành | pendingSync có thể clear khi không còn lệnh mới |
| 26 | KEEP_LOCAL ACK g101 nhưng g102 tồn tại | g102 vẫn pending, không mất body |
| 27 | KEEP_REMOTE, g101 còn hiện hành | Note nhận R8 theo transaction |
| 28 | KEEP_REMOTE sau khi editor đã thành g102 | Từ chối stale decision, giữ g102 |
| 29 | KEEP_REMOTE và C101 vẫn còn | C101 SUPERSEDED, không gửi lại |
| 30 | KEEP_REMOTE có recovery policy | L101 còn trong lịch sử/undo phù hợp |
| 31 | KEEP_REMOTE, server đổi R9 | Refresh snapshot hoặc cảnh báo stale theo contract |
| 32 | KEEP_BOTH | Original R8 và clone L101 cùng tồn tại |
| 33 | KEEP_BOTH chưa online | Clone local bền + CREATE outbox pending |
| 34 | KEEP_BOTH upload timeout sau commit | Retry không tạo thêm clone |
| 35 | KEEP_BOTH bấm hai lần | Chỉ một local clone cho conflictId |
| 36 | Server cấp ID khi tạo clone | Temp ID mapping bền qua ACK |
| 37 | Account B có noteId N42 | Không đọc/ghi B/N42 vào conflict A |
| 38 | User logout A khi dialog đang mở | Không render snapshots A cho B |
| 39 | Worker A chạy khi session B active | Không dùng token B gửi C101 |
| 40 | Token A hết hạn, refresh hợp lệ | Theo policy auth A rồi xử lý |
| 41 | A bị thu hồi quyền sửa | AccessDenied, không auto-save |
| 42 | Local delete, remote update | Delete-vs-update conflict |
| 43 | Remote delete, local update | Không tự resurrect hoặc bỏ local |
| 44 | Attachments khác nhau | Không mất file/blob metadata |
| 45 | Unicode/emoji/CRLF trong body | So sánh/merge không mất nội dung |
| 46 | Duplicate version/ETag events | Không tạo conflict giả khi cùng state |
| 47 | ETag opaque có ký tự lạ | Không parse và tự tăng revision |
| 48 | Room transaction crash trước commit | Dữ liệu/cmd cũ còn nguyên |
| 49 | Crash sau KEEP_REMOTE commit | Không replay C101 |
| 50 | Crash sau KEEP_BOTH commit | Clone và CREATE command còn bền |
| 51 | Crash sau KEEP_LOCAL queued | Resolution command không mất |
| 52 | WorkInfo.Success nhưng còn CONFLICT | UI vẫn “Cần giải quyết” |
| 53 | WorkInfo.Success nhưng còn g102 pending | UI vẫn “Chưa đồng bộ hết” |
| 54 | ACK commands về đảo thứ tự | Không lùi version/clear nháp mới |
| 55 | Hai writers commit cùng base | Server chỉ chấp nhận đúng precondition |
| 56 | Remote version thay trong lúc dialog mở | Không áp stale resolution |
| 57 | Conflict dialog thiếu local body | Không render lựa chọn phá dữ liệu mù |
| 58 | Người học bấm “Để sau” | Conflict vẫn bền, không tự overwrite |
| 59 | App restart và session A hợp lệ | Render lại conflict từ Room |
| 60 | App restart nhưng session B | Không lộ nội dung conflict A |
| 61 | Permission notification bị tắt | Conflict vẫn xem được trong app |
| 62 | Text quá dài/attachments lớn | UI diff có cuộn, không ANR |
| 63 | Không có network khi chọn giữ server | Chỉ adopt snapshot đã kiểm theo policy; không hứa mới nhất |
| 64 | Worker retry 412 | Không retry vô hạn như lỗi mạng |
| 65 | ConflictEntity bị migration lỗi | Không xóa local và coi như resolved |
| 66 | User đổi account trong khi Applying | Guard owner/epoch trước commit |
| 67 | Retry CREATE clone với commandId khác | Test phải phát hiện nguy cơ duplicate |
| 68 | Server quyền tạo note bị thu hồi | KEEP_BOTH không âm thầm tạo trái quyền |
| 69 | Hai lệnh update cùng note đang gửi | Serialization/CAS chống ACK lùi |
| 70 | Analytics bật cho conflict UI | Không log body/token/remote snapshot |

### 29.1. Có tầng kiểm thử khác nhau

Các ca 1–8 phù hợp unit test thuần; 9–19 HTTP contract; 20–36 Room/repository; 37–43 auth/deletion; 44–54 persistence/worker; 55–70 backend/E2E/UX. **Không cần** dùng một bài instrumented test khổng lồ chứa 70 cases. Chia nhỏ theo boundary để lỗi dễ tái hiện.

### 29.2. Không suy tất cả 70 ca từ một test thành công

Một test KEEP_BOTH offline pass không chứng minh retry create sẽ không duplicate ở backend; một test ViewModel hiển thị Applying không chứng minh transaction đã chặn double click. Mỗi kết luận phải dựa vào tầng test có thể chứng minh được.

## 30. Bài thực hành: ba lựa chọn cho cùng một conflict

**Bối cảnh giả định:** StudyNotes Android dùng Kotlin, Room, ViewModel/StateFlow, Compose, WorkManager; tài khoản A và B; backend hỗ trợ conditional update với validator string và idempotency key bền.

### Dữ kiện ban đầu dùng cho từng ca độc lập

| Trường | Giá trị cố định |
|---|---|
| Account | A |
| Ghi chú conflict | A/N42 |
| Base version | `"rev-7"` |
| Base body | `Kotlin cơ bản` |
| Local generation | `101` |
| Local body | `Kotlin cơ bản\n- Flow trên điện thoại` |
| Remote version | `"rev-8"` |
| Remote body | `Kotlin cơ bản\n- Room trên web` |
| Command gốc | `C101`, UPDATE If-Match rev7, trạng thái CONFLICT |
| Ghi chú account B | B/N42 = `WorkManager` |
| Storage | Room giữ note, outbox, conflict snapshots |
| Worker | Sync khi mạng cho phép; không tự mở dialog |
| Quy tắc update | Server từ chối precondition cũ |
| Quy tắc clone | Giả định backend hỗ trợ client-created UUID + idempotency |

**Quan trọng:** A/N42 và B/N42 không dùng chung dữ liệu. Mỗi ca reset fixture về B7/L101/R8; **không** cộng dồn kết quả KEEP_LOCAL, KEEP_REMOTE và KEEP_BOTH.

### Ca A — Phát hiện xung đột

~~~text
T0 Android offline sửa từ rev7 thành local g101.
T1 Web commit cùng note A/N42 lên rev8.
T2 Android có mạng, Worker gửi C101 If-Match rev7.
T3 Server trả 412.
T4 Repository lấy R8 và lưu conflict.
Expected:
  Room vẫn giữ local L101.
  Conflict chứa base B7, local L101, remote R8.
  C101 không bị retry như IOException.
  UI hiển thị các lựa chọn rõ ràng.
~~~

### Ca B — Người học chọn Giữ bản trên máy

~~~text
T0 Conflict B7/L101/R8 đang được xem.
T1 User nhấn KEEP_LOCAL.
T2 Repository tạo resolution command với precondition rev8.
T3 Server vẫn rev8, nhận conditional PUT và trả version mới.
Expected:
  Server lưu L101 khi write thành công.
  Client lưu đúng version server trả.
  Local không bị thay bằng R8.
  C101 không gửi lại.
  UI chỉ báo server synced sau ACK.
~~~

**Biến thể riêng:** Server đã lên rev9 trước bước T3. Kết quả phải là **NeedsReviewAgain**, không tự overwrite rev9.

### Ca C — Người học chọn Giữ bản máy chủ

~~~text
T0 Conflict B7/L101/R8; local generation vẫn 101.
T1 User xác nhận có thể bỏ thay đổi L101 ở bản chính.
T2 Room transaction đánh dấu C101 SUPERSEDED,
   thay A/N42 thành R8, xử lý recovery nếu policy.
T3 App restart và Worker đọc outbox.
Expected:
  A/N42 là R8.
  C101 không được gửi lại.
  Không mất bản recovery nếu đã cam kết.
  Không tạo PUT mới ghi đè server.
~~~

**Biến thể riêng:** local vừa thành g102 trước T2. Phải giữ g102 và yêu cầu xem lại; không tự áp quyết định cũ.

### Ca D — Người học chọn Giữ cả hai

~~~text
T0 Conflict B7/L101/R8.
T1 User nhấn KEEP_BOTH.
T2 Room transaction:
     giữ A/N42 chứa remote snapshot theo policy,
     tạo A/newUuid chứa L101,
     enqueue CREATE(newUuid) với commandId ổn định,
     supersede C101.
T3 Upload CREATE bị timeout sau khi server commit.
T4 Worker retry cùng commandId.
Expected:
  Không tạo thêm một clone ở local/server.
  Hai nội dung đều còn.
  Có trạng thái pending nếu chưa nhận ACK.
~~~

### Ca E — Sửa tiếp khi resolution đang chờ

~~~text
T0 Worker gửi command cho local g101.
T1 Người học viết thêm: g102.
T2 ACK g101 về.
Expected:
  ACK g101 được lưu theo command.
  Ghi chú giữ g102.
  pendingSync của g102 vẫn true.
  UI không báo "Đã đồng bộ toàn bộ".
~~~

### Phần A — Lý thuyết và phân loại

1. Vì sao `localGeneration=101` không lớn hơn server `rev8` theo nghĩa “mới hơn”?
2. Viết quy tắc `classifyDivergence(base,local,remote)`.
3. Giải thích 412 và khác biệt với 401/403/IOException.
4. Nêu rủi ro của last-write-wins theo `updatedAt`.
5. Giải thích vì sao phải giữ B7 khi muốn làm 3-way merge.

### Phần B — Room và repository

1. Thiết kế NoteEntity, ConflictEntity và OutboxCommandEntity có accountId/noteId.
2. Viết transaction lưu conflict khi C101 nhận 412; kiểm g101 chưa thành g102.
3. Viết transaction KEEP_REMOTE: supersede C101 rồi adopt R8; ghi lại recovery nếu chính sách yêu cầu.
4. Viết transaction KEEP_BOTH: clone ID ổn định + CREATE outbox, không tạo đúp.
5. Viết guarded ACK chỉ clear pending nếu generation ACK vẫn là generation hiện hành.
6. Giải thích vì sao không giữ Room transaction mở trong lúc HTTP request chạy.

### Phần C — ViewModel, Compose và Worker

1. Tạo `ConflictUiState.ReadyToChoose` chứa cả ba snapshot.
2. Render các nút giữ bản và cảnh báo hậu quả.
3. Khi user nhấn, phát Applying; không báo Resolved trước ACK.
4. Khi offline, thêm `ResolutionQueued` hoặc trạng thái PendingSync phù hợp.
5. Khi server version đổi, phát NeedsReviewAgain và hiển thị R9.
6. Worker ngừng retry 412 vô hạn, chờ lựa chọn.
7. Chuyển account B không được hiển thị conflict A/N42.

### Phần D — Viết test

1. Unit test classify 4 nhánh và merge field có conflict.
2. Contract test HTTP If-Match rev7 trả 412 khi server rev8.
3. Room integration test KEEP_REMOTE không replay C101.
4. Room test KEEP_BOTH hai lần nhấn vẫn chỉ một clone.
5. Backend/idempotency test CREATE timeout rồi retry không duplicate.
6. Test ACK g101 khi g102 còn dirty.
7. Test A→B, hai note N42 khác nội dung; không trộn account.
8. Test remote delete vs local update.
9. Test process restart sau khi đã lưu conflict nhưng chưa chọn.
10. Compose test dialog có thể cuộn/đọc nội dung và người học có thể chọn “Để sau”.

### Hướng tự đối chiếu

| Ca | Đáp án đúng theo contract |
|---|---|
| A | C101=CONFLICT; B7/L101/R8 vẫn đọc được; không mất L |
| B | Conditional PUT theo rev8; nếu rev9 xuất hiện thì NeedsReviewAgain |
| C | Original nhận R8, C101 SUPERSEDED; không resurrect L khi worker chạy |
| D | Original và clone tồn tại; CREATE có stable IDs và retry idempotent |
| E | ACK g101 không clear pending/không overwrite g102 |

**Tiêu chí đạt:** ứng dụng **không mất nội dung chưa được người học xác nhận bỏ**, có kiểm tra version khi ghi, giữ outbox/Room nhất quán qua restart, không lẫn account A/B và thông báo trung thực trạng thái pending so với server ACK.

## 31. Sai lầm thường gặp

### 31.1. Gặp 412 thì tự PUT lại với version mới

**Sai.** Làm vậy tự biến xung đột thành overwrite không có lựa chọn. Chỉ gửi write mới sau khi đã quyết định nội dung giữ và kiểm precondition phù hợp.

### 31.2. Chọn bản có updatedAt lớn hơn

**Sai khi dùng như quy tắc tổng quát.** Clock skew, offline edits và server/client timestamp không cùng nguồn. Dùng server revision và lựa chọn nội dung rõ ràng.

### 31.3. Xóa local trước khi fetch remote

**Sai.** Nếu fetch lỗi, app mất bản người học đã viết. Lưu bản local bền và conflict record trước khi quyết định destructively.

### 31.4. Gọi Worker.retry cho mọi HTTP error

**Sai.** 412/409 conflict cần người dùng xử lý; 401/403 cần chính sách auth; lỗi tạm thời mới nên retry theo backoff.

### 31.5. Coi 2xx ACK command cũ là note hiện đã synced

**Sai.** g102 có thể tồn tại sau C101. Cần guarded ACK và trạng thái outbox đúng.

### 31.6. Dùng noteId không kèm accountId

**Sai.** A/N42 và B/N42 có thể tồn tại đồng thời. DAO, session, conflict, outbox và Worker phải scope theo cả hai.

### 31.7. Dùng UI disable button làm chống duplicate duy nhất

**Sai.** Double taps, process restart và hai workers vẫn có thể tạo nhiều lệnh. Phải có Room transaction, unique keys và idempotency ở backend.

### 31.8. Giữ cả hai bằng cách tạo UUID mới mỗi retry

**Sai.** Dễ nhân bản vô hạn. Tạo ID một lần và ghi bền cùng outbox command.

### 31.9. Xóa conflict sau khi user bấm nút, trước khi transaction/ACK

**Sai.** Nếu app chết giữa chừng, không còn base/local/remote để khôi phục. Sử dụng state machine và transaction rõ ràng.

### 31.10. Tin một bản remote cached mãi là mới nhất

**Sai.** R8 có thể trở thành R9. Mọi lựa chọn phụ thuộc snapshot phải có kiểm version hoặc UI cho xem lại khi thay đổi.

### 31.11. Tự merge hai thay đổi cùng field vì khác dòng

**Có thể sai.** Văn bản/Markdown có quan hệ ngữ nghĩa; 3-way merge không luôn an toàn. Nếu không chứng minh tính đúng, cho người học xem diff và quyết định.

### 31.12. Dùng WorkInfo.Success làm nhãn “Đã đồng bộ”

**Sai.** Một work thành công có thể để lại CONFLICT hoặc WAITING_AUTH. UI phải quan sát trạng thái nghiệp vụ Room/outbox.

### 31.13. Chỉ unit test fake repository

**Chưa đủ.** Fake có thể bỏ qua SQL composite key, HTTP If-Match và transaction. Cần test Room/HTTP/Worker theo boundary.

### 31.14. Coi test in-memory Room là kiểm process death

**Sai.** In-memory DB bị xóa khi process/test kết thúc. Test persistence bằng database file có cleanup.

### 31.15. Đưa body xung đột vào notification hoặc logs

**Rủi ro riêng tư.** Chỉ hiển thị bản full trong màn có session/permission phù hợp. Tránh log raw note, token, attachment names nếu không cần.

## 32. Checklist trước khi chấp nhận tính năng

- [ ] Có contract server version/ETag/precondition rõ.
- [ ] Không tự tăng opaque ETag hay so sánh localGeneration với serverRevision.
- [ ] Đã kiểm 409/412/401/403/404/timeout thành các nhánh khác nhau.
- [ ] Base B, local L, remote R được giữ đủ để đánh giá khác biệt.
- [ ] Không xóa local trước khi người dùng có quyết định hợp lệ.
- [ ] Có lựa chọn giữ máy, giữ server, giữ cả hai và hậu quả được giải thích.
- [ ] Có đường “Để sau” và khôi phục conflict sau restart.
- [ ] KEEP_LOCAL dùng conditional write với version đã xem.
- [ ] Nếu remote version đổi, hiển thị NeedsReviewAgain thay vì force.
- [ ] KEEP_REMOTE kiểm local generation trước khi thay.
- [ ] KEEP_REMOTE vô hiệu hóa command cũ bền vững.
- [ ] KEEP_BOTH cấp stable noteId/idempotency key một lần.
- [ ] Retry CREATE không tạo nhiều clones sau mất ACK.
- [ ] Room commit conflict/outbox/note bằng transaction khi cần.
- [ ] Không giữ transaction mở qua HTTP request.
- [ ] Guarded ACK không xóa pending của generation mới hơn.
- [ ] Worker không retry 412 vô hạn.
- [ ] Worker không mở dialog để hỏi người dùng từ background.
- [ ] WorkInfo.Success không đồng nghĩa hết conflict/outbox.
- [ ] Tài khoản A/B được phân biệt bằng composite key và session epoch.
- [ ] Backend kiểm authorization độc lập với accountId do client gửi.
- [ ] Logout không lộ conflict snapshots của account khác.
- [ ] Local delete/remote update và remote delete/local update có policy riêng.
- [ ] Attachments/tags/rich text được tính vào conflict domain phù hợp.
- [ ] Có unit test classifier/merge và các lựa chọn.
- [ ] Có HTTP contract test If-Match/idempotency.
- [ ] Có Room integration test atomicity, dedupe và stale generation.
- [ ] Có WorkManager test lỗi mạng, conflict, WAITING_AUTH.
- [ ] Có ViewModel/Turbine test Applying → Queued/Resolved/ReviewAgain.
- [ ] Có Compose UI test trạng thái, nút xác nhận, accessibility.
- [ ] Có test process restart với database file.
- [ ] Có test backend đồng thời hai writers và ACK thất lạc.
- [ ] Có log/telemetry mã lỗi tổng hợp, không lộ nội dung private.
- [ ] Không tuyên bố hoàn tất QA học thuật chỉ vì WRITE/readback đã thành công.

## 33. Tài liệu tham khảo

- [Android Developers — Room](https://developer.android.com/training/data-storage/room): Room DAO, entities và transaction.
- [Android Developers — Room transactions](https://developer.android.com/reference/androidx/room/Transaction): annotation và hành vi transaction.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): dữ liệu local là nguồn sự thật, đồng bộ và xung đột.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): repository, data sources và responsibilities.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững.
- [Android Developers — Define work](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): constraints, retries và periodic work.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent-testing): WorkManager testing.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): UI state observable.
- [Android Developers — UI state production](https://developer.android.com/topic/architecture/ui-layer/state-production): ViewModel và quản lý state.
- [Android Developers — Test coroutines](https://developer.android.com/kotlin/coroutines/test): runTest/TestDispatcher.
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing): hành vi UI và accessibility.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): tách UI/domain/data boundaries.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices): dữ liệu nhạy cảm và quyền truy cập.
- [HTTP Semantics RFC 9110 — Conditional requests](https://www.rfc-editor.org/rfc/rfc9110.html#name-conditional-requests): If-Match/ETag và precondition.
- [HTTP Semantics RFC 9110 — 412 Precondition Failed](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.13): response khi điều kiện không thỏa.
- [HTTP Semantics RFC 9110 — 409 Conflict](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10): ý nghĩa status conflict.
- [Kotlin — Coroutines guide](https://kotlinlang.org/docs/coroutines-guide.html): cancellation và structured concurrency.
- [Cash App — Turbine](https://github.com/cashapp/turbine): test Flow emissions bằng fake có điểm treo.

**Ghi nhớ:** khi hai thiết bị cùng sửa ghi chú A/N42 từ bản gốc B7, Android cần giữ **base B7, local L101, remote R8** và kiểm server version trước khi quyết định ghi. **Giữ bản trên máy** là một conditional overwrite có hậu quả; **giữ bản máy chủ** phải vô hiệu hóa command cũ và bảo vệ local generation mới; **giữ cả hai** cần clone identity/idempotency bền vững. Với Room, WorkManager và ViewModel, hãy test không chỉ “màn báo đã giải quyết” mà còn **dữ liệu không mất qua restart, ACK cũ không xóa nháp mới, retry không tạo bản sao, và account B không bao giờ nhận dữ liệu của A**.



