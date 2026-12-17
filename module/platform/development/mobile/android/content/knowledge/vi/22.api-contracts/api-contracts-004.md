# Quy định phiên bản dữ liệu để phát hiện cập nhật đồng thời

## Mục tiêu học tập

Trong chương **Hợp đồng API** của lộ trình xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, bài này hướng dẫn quy định **phiên bản dữ liệu (data version)** trong giao tiếp giữa ứng dụng và máy chủ, để phát hiện trường hợp **hai thiết bị hoặc hai phiên chỉnh sửa cùng thay đổi một bản ghi**. Đây là yêu cầu đặc biệt quan trọng với ứng dụng học ngoại tuyến: Room cho phép người học lưu ghi chú khi mất mạng, WorkManager sẽ gửi thay đổi sau đó, nhưng dữ liệu trên server có thể đã được người khác hoặc thiết bị khác sửa trong lúc chờ.

Sau bài học, bạn có thể:

1. Giải thích lỗi **lost update** (ghi đè làm mất thay đổi) khi hai client cùng đọc rồi sửa một phiên bản cũ.
2. Phân biệt **phiên bản server**, **số lần sửa local**, **timestamp** và **ETag**; chọn trường/điều kiện so sánh có ý nghĩa.
3. Thiết kế hợp đồng cập nhật có điều kiện bằng **strong ETag + `If-Match`** hoặc một **`expectedVersion`** được kiểm tra nguyên tử.
4. Phân biệt ý nghĩa của HTTP **`200`/`204`, `409`, `412`, `428`**, và lỗi tạm thời cần retry.
5. Thiết kế quy tắc **compare-and-swap** trên server để không có hai bản cập nhật cùng phiên bản cũ đều âm thầm thành công.
6. Lưu snapshot, phiên bản gốc và local revision trong Room; gửi pending mutation qua WorkManager mà không xóa nhầm thay đổi mới hơn.
7. Xử lý xung đột bằng cách **giữ cả bản local và bản server**, hiển thị so sánh cho người dùng, chỉ gửi lại khi đã có quyết định hợp lệ.
8. Viết ví dụ Kotlin/Retrofit, unit test, test hợp đồng API và bài thực hành có đáp án.

**Bối cảnh:** ứng dụng **Sổ tay học tập** dùng Jetpack Compose, ViewModel, Room và WorkManager. Người học có ghi chú `42` với tiêu đề và nội dung học Android. Thiết bị A và B có thể cùng mở ghi chú này; thiết bị A có mạng, B ngoại tuyến một lúc. Khi B trở lại mạng, app phải **phát hiện** server đã có bản mới thay vì lấy bản B âm thầm ghi đè.

---

## 1. Vì sao cần phiên bản: lỗi “lost update”

### 1.1. Tình huống hai thiết bị cùng sửa

Giả sử server lưu ghi chú:

~~~json
{
  "id": 42,
  "title": "Ôn Kotlin",
  "body": "ViewModel, Room",
  "revision": 12
}
~~~

Cả thiết bị A và B tải đúng **phiên bản 12**.

| Thời điểm | Thiết bị A | Thiết bị B | Server |
|---|---|---|---|
| T0 | Đọc bản 12 | Đọc bản 12 | Bản 12: “ViewModel, Room” |
| T1 | Thêm đoạn “Compose state” | Mất mạng, sửa tiêu đề | Vẫn bản 12 |
| T2 | Gửi thay đổi từ bản 12 | Chưa gửi | Chấp nhận A, thành bản **13** |
| T3 | — | Có mạng và gửi bản sửa dựa trên **12** | Đang ở bản **13** |
| T4 nếu API không kiểm tra phiên bản | — | Nghĩ rằng lưu thành công | Ghi đè nội dung A: **lost update** |
| T4 nếu API kiểm tra phiên bản | — | Nhận kết quả xung đột | Giữ nguyên bản 13, yêu cầu hòa giải |

Hai thay đổi đều có ý nghĩa, nhưng nếu server chỉ làm `UPDATE notes SET title=?, body=? WHERE id=42` thì **request đến sau có thể ghi đè request đến trước**. Việc thiết bị B đến sau **không chứng minh** thay đổi của B là quyết định đúng hơn.

### 1.2. Đường đi đúng với optimistic concurrency

~~~mermaid
sequenceDiagram
    participant A as Thiết bị A
    participant B as Thiết bị B
    participant S as API/Database

    A->>S: GET note 42
    S-->>A: revision 12 + ETag r12
    B->>S: GET note 42
    S-->>B: revision 12 + ETag r12
    A->>S: PUT, If-Match r12, nội dung A
    S->>S: Kiểm tra r12, cập nhật nguyên tử
    S-->>A: 200, revision 13 + ETag r13
    B->>S: PUT, If-Match r12, nội dung B
    S->>S: ETag hiện tại r13 ≠ r12
    S-->>B: 412 Precondition Failed
    B->>S: GET note 42 mới nhất
    S-->>B: revision 13 + ETag r13
    Note over B: Giữ bản B và bản 13; quyết định hợp nhất
~~~

Đây là **optimistic concurrency control**: client được phép chỉnh sửa mà không giữ khóa dài; khi lưu, server so sánh phiên bản gốc của client với phiên bản hiện hành. Nếu có thay đổi ở giữa, server từ chối ghi đè và yêu cầu giải quyết.

### 1.3. Định nghĩa “phát hiện” không đồng nghĩa “giải quyết”

- **Phát hiện xung đột:** biết bản ghi server đã đổi kể từ khi client đọc.
- **Ngăn mất dữ liệu:** từ chối ghi đè khi điều kiện phiên bản không còn đúng.
- **Giải quyết xung đột:** quyết định lấy bản nào hoặc kết hợp hai bản ra sao.
- **Đồng bộ thành công:** server đã chấp nhận phiên bản cần gửi và client cập nhật trạng thái local tương ứng.

Chỉ có trường `revision` trong JSON **chưa đủ**. Server phải **thực sự kiểm tra điều kiện nguyên tử trước khi ghi**; client phải hiểu kết quả xung đột và không retry mù bằng phiên bản mới.

---

## 2. Các loại phiên bản thường thấy

| Cách biểu diễn | Ví dụ | Điểm mạnh | Hạn chế cần nhớ |
|---|---|---|---|
| Số nguyên tăng dần do server cấp | `revision: 12`, rồi `13` | Dễ hiểu, dễ kiểm tra DB bằng compare-and-swap | Phải cập nhật nguyên tử; client không tự tăng version server |
| **ETag** của HTTP | `ETag: "note-42-r12"` | Có chuẩn HTTP `If-Match`, `412`; token opaque | Không được tự đoán/parse; cần **strong validator** |
| UUID/opaque version token | `version: "a5f..."` | Không lộ thứ tự cập nhật, phù hợp nhiều storage | Cần server kiểm tra và đổi token đúng |
| `updatedAt` timestamp | `2026-12-15T10:15:00Z` | Dễ hiển thị/audit | Timestamp không đủ tin cậy để làm khóa concurrency nếu độ phân giải, đồng hồ hoặc cập nhật trùng nhau |
| Local revision riêng trên thiết bị | `localRevision: 7` | Phát hiện ghi local mới trong lúc Worker đang gửi | **Không phải** phiên bản server, không dùng trực tiếp như `If-Match` |
| Vector clock / CRDT | Metadata phức tạp hơn | Dành cho đồng bộ phân tán/nhiều tác giả có yêu cầu đặc biệt | Chi phí và quy tắc merge lớn; không cần cho ví dụ sổ tay cơ bản |

**Quy ước bài học:**

- Server có số `revision` để dễ theo dõi lịch sử (12 → 13 → 14).
- API cũng trả **strong ETag** đại diện cho representation hiện hành.
- Android lưu nguyên vẹn ETag server trả, ví dụ chuỗi bao gồm dấu ngoặc kép `"note-42-r12"`, và gửi lại trong `If-Match`.
- Android có `localRevision` riêng để nhận diện snapshot local được gửi. **Không so sánh localRevision với server revision** như thể chúng cùng bộ đếm.

### 2.1. ETag là opaque token

Ví dụ server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "note-42-r12"
~~~

Client phải giữ **giá trị header** như một opaque token. Chuỗi `"note-42-r12"` là định dạng minh họa do server chọn, **không phải** quy ước HTTP bắt ETag chứa ID hay revision.

Không nên:

~~~kotlin
// Sai: đoán phiên bản bằng cách cắt chuỗi ETag.
val version = etag.substringAfterLast("-r")
    .removeSuffix("\"").toLong()
~~~

Nên:

~~~kotlin
// Giữ nguyên dấu ngoặc kép và giá trị do server cung cấp.
val expectedEtag: String = etagFromLastSuccessfulGet
~~~

Nếu API đổi ETag thành một hash hoặc token khác, client vẫn hoạt động vì nó không dựa vào cấu trúc nội bộ.

### 2.2. Strong và weak ETag

Một strong ETag:

~~~http
ETag: "note-42-r12"
~~~

Một weak ETag:

~~~http
ETag: W/"note-42-r12"
~~~

Theo HTTP Semantics (RFC 9110), `If-Match` sử dụng **strong comparison**. Weak ETag **không thích hợp** làm điều kiện khóa ghi với `If-Match` vì bản chất so sánh của nó không xác nhận representation chưa thay đổi theo mức đủ chặt.

Nếu backend muốn bảo vệ cập nhật đồng thời bằng ETag, hãy quy định rõ server cung cấp **strong ETag** cho representation cần cập nhật. Đừng chỉ xóa tiền tố `W/` ở client để biến một weak validator thành strong validator.

### 2.3. Timestamp có hữu ích không?

`updatedAt` hữu ích để hiển thị “Đã sửa 14:30” hoặc audit, nhưng hai thiết bị có thể có đồng hồ lệch, và hai lần sửa có thể có cùng mốc thời gian nếu độ phân giải không đủ.

Vì vậy trong bài này:

- `updatedAt` là **metadata hiển thị/lịch sử**.
- `revision`/`ETag` là **điều kiện chống ghi đè**.
- `localRevision` là **dấu mốc thay đổi nội bộ Android**.

Không dùng câu “timestamp mới hơn thì chắc chắn đúng” để giải quyết xung đột ghi chú khi người dùng có thể đã sửa độc lập ở hai nơi.

---

## 3. Chọn một hợp đồng cập nhật có điều kiện

Có hai biến thể hợp lệ thường gặp. Dự án nên chọn **một quy tắc nhất quán** cho mỗi endpoint thay vì pha trộn ngầm.

### 3.1. Biến thể A — HTTP ETag + If-Match (chính trong bài)

**GET** ghi chú:

~~~http
GET /v1/notes/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "note-42-r12"
Cache-Control: private, no-store

{
  "id": 42,
  "title": "Ôn Kotlin",
  "body": "ViewModel, Room",
  "revision": 12
}
~~~

**PUT** có điều kiện:

~~~http
PUT /v1/notes/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
If-Match: "note-42-r12"
Content-Type: application/json

{
  "title": "Ôn Kotlin và Compose",
  "body": "ViewModel, Room, Compose state"
}
~~~

Nếu server vẫn ở revision 12, server cập nhật thành revision 13 và trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "note-42-r13"
Cache-Control: private, no-store

{
  "id": 42,
  "title": "Ôn Kotlin và Compose",
  "body": "ViewModel, Room, Compose state",
  "revision": 13
}
~~~

**Hợp đồng thành công:** chỉ khi server chấp nhận thay đổi và trả representation mới với token tương ứng, app mới cập nhật server ETag lưu local. `200` với body mới chỉ là **ví dụ lựa chọn endpoint**; một API khác có thể dùng `204 No Content` kèm ETag hợp lệ, khi đó client phải tuân thủ hợp đồng riêng, không cố parse body rỗng.

Nếu client B vẫn gửi `If-Match: "note-42-r12"` sau khi A ghi thành revision 13:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json
Cache-Control: no-store

{
  "code": "VERSION_MISMATCH",
  "message": "Ghi chú đã có bản mới trên máy chủ.",
  "noteId": 42
}
~~~

Server **không áp dụng** thay đổi của B. Response lỗi có thể kèm metadata tùy chính sách nhưng không phải mọi API đều trả body như ví dụ; client có thể gọi GET để lấy bản server mới nhất sau khi xác thực.

### 3.2. Biến thể B — expectedVersion trong request body

Nếu không dùng HTTP conditional header, một API riêng có thể nhận:

~~~http
PUT /v1/notes/42 HTTP/1.1
Content-Type: application/json

{
  "expectedVersion": 12,
  "title": "Ôn Kotlin và Compose",
  "body": "ViewModel, Room, Compose state"
}
~~~

Server dùng `expectedVersion` để so sánh nguyên tử với `revision` hiện hành.

Nếu hiện hành là 13, API có thể định nghĩa:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "VERSION_CONFLICT",
  "expectedVersion": 12,
  "currentVersion": 13
}
~~~

`409` phù hợp cho xung đột cấp ứng dụng/domain. **Không hiểu `409` và `412` là hai mã mặc nhiên thay thế nhau**: `412` gắn với việc một HTTP precondition (như `If-Match`) thất bại, còn `409` có thể được API chọn cho xung đột nghiệp vụ, gồm version field trong body. Hợp đồng phải công bố rõ phiên bản nào và mã nào được dùng.

### 3.3. Không dùng kết hợp mà thiếu quy tắc

Nếu request vừa mang `If-Match` vừa có `expectedVersion`, backend phải quy định:

- Cả hai có cần khớp hay không?
- Một cái sai nhưng cái còn lại đúng thì trả lỗi gì?
- Trường nào là nguồn sự thật?
- ETag dùng cho representation nào, revision dùng cho thực thể nào?

Để giảm lỗi, bài này chọn **If-Match + strong ETag** cho luồng HTTP chính, còn `revision` trong JSON để con người hiểu và kiểm thử. Server kiểm tra đúng representation hiện hành; client gửi ETag nhận từ response trước.

---

## 4. Bảng hợp đồng HTTP cần công bố

| Tình huống | HTTP response thường dùng | Ý nghĩa client phải hiểu |
|---|---|---|
| GET một ghi chú hợp lệ | `200 OK` + body + ETag | Có snapshot và điều kiện phiên bản để sửa |
| PUT với `If-Match` còn đúng | `200 OK` + body/ETag, hoặc `204` theo hợp đồng | Server đã chấp nhận cập nhật |
| PUT với `If-Match` cũ | **`412 Precondition Failed`** | Không ghi đè; bảo toàn local và hòa giải |
| Server yêu cầu conditional request nhưng PUT thiếu `If-Match` | **`428 Precondition Required`** (nếu backend chọn hỗ trợ) | Lấy ETag hợp lệ rồi gửi request có điều kiện |
| Xung đột nghiệp vụ khác hoặc `expectedVersion` không khớp theo API thiết kế | `409 Conflict` | Theo error code, xác định nguyên nhân và cách khắc phục |
| Payload thiếu/không hợp lệ | `400`/`422` tùy hợp đồng | Sửa input; không retry mù |
| Chưa đăng nhập hoặc không có quyền | `401`/`403` | Xác thực/cấp quyền; không xem version là authorization |
| ID không tồn tại hoặc không được phép lộ sự tồn tại | `404` theo chính sách | Không coi là version conflict |
| Quá nhiều request | `429` | Tôn trọng hướng dẫn retry/backoff |
| Lỗi server hoặc dịch vụ không sẵn sàng | `5xx` | Retry có giới hạn với idempotency phù hợp |
| Timeout/mất mạng | Không có HTTP response | Kết quả có thể **chưa biết**; không tự nhận thất bại chắc chắn |

**Ba điều cần nhớ:**

1. `428` là status **tùy chọn** của RFC 6585; không phải mọi server đều bắt buộc trả nó. Trong API được thiết kế cho bài này, ta **chọn** trả `428` nếu thiếu `If-Match`.
2. `412` là kết quả tiêu biểu khi `If-Match` không đạt; RFC 9110 có một ngoại lệ giới hạn khi server xác định chắc thay đổi yêu cầu **đã được áp dụng** từ trước. API cần quy định rõ hành vi này nếu hỗ trợ retry/idempotency.
3. Không được cho phép request thiếu condition âm thầm ghi đè chỉ vì client bỏ header; backend cần thực thi quy tắc chống lost update **trên mọi điểm ghi** liên quan.

### 4.1. Không nhầm If-None-Match và If-Match

- `If-Match: "etag"`: chỉ tiếp tục nếu representation hiện hành **khớp** strong ETag.
- `If-Match: *`: yêu cầu tài nguyên **đang tồn tại**, **không** bảo vệ khỏi ghi đè một phiên bản khác khi nó vẫn tồn tại.
- `If-None-Match: *`: thường dùng để tạo tài nguyên **chỉ khi chưa tồn tại** (ngăn tạo trùng) theo precondition HTTP.
- `If-None-Match` trong GET có thể dùng để kiểm tra cache và nhận `304 Not Modified`; **`304` không phải mã báo xung đột khi PUT**.
- `If-Unmodified-Since` cũng là một precondition nhưng yếu hơn ETag trong nhiều tình huống độ phân giải thời gian, không phải lựa chọn chính trong bài.

### 4.2. Xóa ghi chú cũng có thể cần version

Nếu user xóa note từ bản 12 nhưng server đã có revision 13 do người khác sửa, yêu cầu xóa không có điều kiện có thể làm mất cập nhật mới. Với dữ liệu quan trọng, endpoint `DELETE /v1/notes/42` cũng nên hỗ trợ `If-Match` phù hợp.

Đối với thao tác **tạo mới**, cần phân biệt ID do server cấp và ID tạm local của Room. Tạo mới **không có ETag cũ**, nên không áp dụng y nguyên PUT update từ bản 12. Có thể dùng POST với idempotency key, hoặc PUT trên URI do client chọn kèm `If-None-Match: *` theo hợp đồng API.

---

## 5. Server phải kiểm tra phiên bản **nguyên tử**

### 5.1. Sai lầm: đọc trước rồi ghi sau không có điều kiện

Ví dụ sai ở backend:

~~~text
request A: SELECT revision = 12
request B: SELECT revision = 12
request A: UPDATE notes SET body = "A", revision = 13
request B: UPDATE notes SET body = "B", revision = 13
→ Cả A và B tưởng thành công; thay đổi A bị mất.
~~~

Hai lệnh SELECT và UPDATE riêng lẻ không tạo điều kiện cạnh tranh an toàn. Việc kiểm tra phiên bản trong Android cũng **không có giá trị bảo vệ** nếu backend vẫn chấp nhận mọi PUT.

### 5.2. Compare-and-swap trong database

Một cách minh họa với revision nội bộ:

~~~sql
UPDATE notes
SET
    title = :newTitle,
    body = :newBody,
    revision = revision + 1
WHERE
    id = :noteId
    AND revision = :expectedRevision;
~~~

Sau khi chạy, server kiểm tra **số hàng bị ảnh hưởng**:

- **1 hàng:** phiên bản còn đúng, cập nhật thành công. Tạo ETag mới tương ứng với representation đã lưu rồi trả response thành công.
- **0 hàng:** phiên bản không khớp **hoặc** bản ghi không tồn tại/không được phép sửa. Sau khi xử lý authorization và tồn tại theo chính sách, trả lỗi thích hợp; **không tự ghi đè**.
- Không được dựa vào phép gán revision ở client để khẳng định đã cập nhật.

Nếu dùng ETag dạng hash/opaque không map trực tiếp sang số revision, backend phải kiểm tra validator của representation hiện hành **cùng phạm vi giao dịch/khóa hoặc cơ chế CAS tương đương**, không ép client parse ETag.

### 5.3. Authorization đi trước và trong thao tác ghi

`If-Match` không phải token quyền. Có ETag của note `42` **không đồng nghĩa** người gửi có quyền sửa note `42`. Backend phải xác thực user và kiểm tra owner/tenant/quyền ghi.

Ví dụ SQL phía trên được **rút gọn để học CAS**; ở hệ thống đa tài khoản, câu UPDATE thường cần ràng buộc quyền/owner trong transaction hoặc điều kiện WHERE phù hợp. Không tiết lộ body/ETag riêng tư trong response xung đột cho người không được phép truy cập.

### 5.4. Nhiều bảng cần transaction

Nếu một lần cập nhật note đồng thời phải ghi lịch sử phiên bản, cập nhật search index hoặc outbox:

- Những phần dữ liệu **cần nhất quán trong database** phải được ghi trong transaction.
- Outbox gửi sự kiện tới hệ thống khác nên có quy tắc **at-least-once + idempotency**; không thể dùng một transaction SQL tự động đảm bảo mọi request mạng bên ngoài cũng commit.
- Nên kiểm thử hai request thật chạy đồng thời trên backend, không chỉ unit test tuần tự.

### 5.5. Những thay đổi không nên cộng chung revision?

Hợp đồng phải định nghĩa rõ **ranh giới của phiên bản**:

- Nếu ETag bảo vệ **toàn bộ nội dung note**, thay đổi title hoặc body đều tạo token mới.
- Nếu một metadata chỉ để hiển thị (ví dụ server cập nhật số lượt xem) cũng làm ETag đổi, client có thể gặp nhiều conflict không cần thiết. Backend cần chọn representation/đơn vị đồng bộ phù hợp, không tùy tiện lược bớt thay đổi quan trọng.
- Nếu title và body ở hai tài nguyên khác nhau, cần hợp đồng concurrency cho từng tài nguyên, không mặc định một ETag chung bao phủ mọi thứ.

Đừng để ETag “mạnh” giữ nguyên khi representation thực sự đã đổi theo tiêu chí strong validator, vì khi đó `If-Match` không còn bảo vệ đúng dữ liệu được cập nhật.

---

## 6. Phân biệt phiên bản server với phiên bản local trong Room

Đây là phần đặc biệt quan trọng khi app ngoại tuyến.

### 6.1. Vì sao một trường version duy nhất không đủ?

Giả sử client đã tải note `42` từ server với ETag `"note-42-r12"` và lưu local:

- Người học sửa lần 1 → local revision 5.
- Worker lấy snapshot của lần 1 và bắt đầu PUT.
- Người học sửa lần 2 khi Worker còn đang gửi → local revision 6.
- Server chấp nhận lần 1 và trả ETag `"note-42-r13"`.

Nếu Worker xử lý response bằng câu “đặt `pendingSync = false` cho note 42” mà không kiểm tra, lần sửa local thứ **hai** bị đánh dấu nhầm là đã lên server, dù server mới nhận bản lần 1.

Cần tối thiểu hai chiều version:

1. **Server version/ETag:** client dựa vào đây để phát hiện thay đổi từ **thiết bị khác** trên server.
2. **Local revision:** client dựa vào đây để phân biệt **snapshot nào của chính thiết bị** đã được gửi.

### 6.2. Mô hình dữ liệu gợi ý

~~~kotlin
data class NoteContent(
    val title: String,
    val body: String
)

data class LocalNoteRecord(
    val id: Long,
    val content: NoteContent,

    // ETag của representation server gần nhất đã xác nhận.
    val baseServerEtag: String?,

    // Nội dung server nền (base) dùng cho 3-way merge.
    val baseContent: NoteContent?,

    // Mỗi lần ghi local thành công tăng một lần.
    val localRevision: Long,

    // Có thay đổi local chưa được server xác nhận.
    val pendingSync: Boolean,

    // Có bản remote xung đột cần xử lý hay không.
    val hasConflict: Boolean
)
~~~

`LocalNoteRecord` ở đây là **model giảng giải**; entity Room thực tế có thể dùng các cột `baseTitle`, `baseBody`, `serverEtag`, `localRevision`, `pendingSync` và metadata hòa giải. Với note tạo mới chưa lên server, `baseServerEtag = null` và phải đi theo **luồng create** riêng.

**Không lấy `localRevision` làm `expectedVersion` của server.** Bộ đếm local có thể là 6 trong khi server đang revision 13; hai số không có quan hệ toàn cục.

### 6.3. Snapshot được Worker gửi

~~~kotlin
data class PendingNoteSnapshot(
    val noteId: Long,
    val content: NoteContent,
    val expectedServerEtag: String,
    val localRevision: Long
)
~~~

Worker phải đọc **cùng một snapshot nhất quán** từ Room (giá trị nội dung, base ETag và local revision cùng một thời điểm logic). Không đọc title ở một query, revision ở một query khác nếu người dùng có thể sửa giữa hai lần đọc, trừ khi repository thực hiện đồng bộ/transaction phù hợp.

### 6.4. Luồng dữ liệu ngoại tuyến

~~~mermaid
flowchart TD
    Editor[Compose editor] --> VM[ViewModel]
    VM --> Repo[Repository / Room transaction]
    Repo --> Local[Note local: revision++, pending=true]
    Local --> WM[WorkManager được lên lịch]
    WM --> Snapshot[Đọc snapshot note + base ETag + localRev]
    Snapshot --> PUT[PUT If-Match: base ETag]
    PUT -->|200 + ETag mới| ACK[Reconcile ACK trong Room]
    PUT -->|412| Conflict[Giữ local + tải remote để xử lý conflict]
    PUT -->|Mạng/5xx tạm thời| Retry[Retry/backoff, không xóa pending]
    ACK --> Ready[Đồng bộ hoặc vẫn pending nếu có sửa mới]
~~~

WorkManager là **bộ thực thi lại công việc bền vững** phù hợp với kết nối không ổn định. Nó **không thay** việc đặt phiên bản trên API và **không tự biết** một response 412 phải được hòa giải thế nào.

---

## 7. Khi server xác nhận bản cũ nhưng local đã được sửa tiếp

### 7.1. Dòng thời gian chính xác

Cho note `42`:

| Mốc | `baseServerEtag` | `localRevision` | Local content | `pendingSync` |
|---|---|---:|---|---|
| Trước chỉnh sửa | `"note-42-r12"` | 4 | “Bản gốc” | `false` |
| Sửa lần 1 | `"note-42-r12"` | 5 | “Bản A” | `true` |
| Worker chụp snapshot | Gửi ETag r12 | **5** | “Bản A” | — |
| Người dùng sửa tiếp | `"note-42-r12"` | **6** | “Bản B” | `true` |
| Server ACK cho A | Response ETag r13 | Snapshot gửi vẫn **5** | Server có “Bản A” | — |
| Client reconcile đúng | Cập nhật base thành **r13/Bản A** | **6** | Vẫn giữ **“Bản B”** | **true** |
| Worker lần sau | Gửi `If-Match: r13` | **6** | “Bản B” | Chỉ clear sau ACK B |

**Điểm khó:** sau ACK của A, nếu local đã sang B, client nên cập nhật **base server** theo ACK A khi còn đúng lineage của snapshot, nhưng **không được** ghi đè `content = "Bản B"` bằng A và **không được** đánh dấu clean.

### 7.2. Hợp đồng repository cho ACK

~~~kotlin
interface PendingNotesRepository {
    suspend fun readPendingSnapshot(
        noteId: Long
    ): PendingNoteSnapshot?

    /**
     * Transaction:
     * - Xác nhận ACK thuộc lineage hiện còn hợp lệ.
     * - Cập nhật base ETag/base content từ response server.
     * - Chỉ đánh dấu clean nếu localRevision == sent.localRevision.
     * - Nếu có sửa mới: giữ local content, pending=true.
     */
    suspend fun reconcileSuccess(
        sent: PendingNoteSnapshot,
        remote: RemoteNoteSnapshot
    )

    /**
     * Không xóa local content sau 412.
     * Lưu dấu conflict và remote snapshot để UI có thể hòa giải.
     * Kiểm tra lineage/localRevision trong transaction để không
     * đánh dấu nhầm xung đột cho một bản local đã thay đổi tiếp.
     */
    suspend fun markConflict(
        sent: PendingNoteSnapshot,
        remote: RemoteNoteSnapshot
    )
}
~~~

Trong đó:

~~~kotlin
data class RemoteNoteSnapshot(
    val id: Long,
    val content: NoteContent,
    val etag: String,
    val revision: Long
)
~~~

### 7.3. Pseudocode transaction xử lý ACK

~~~text
transaction {
    current = SELECT note WHERE id = sent.noteId

    if current không còn cùng lineage / base ETag
       với snapshot đã gửi:
        không overwrite state; reconcile theo chính sách

    else:
        UPDATE baseServerEtag = remote.etag
               baseContent = remote.content

        if current.localRevision == sent.localRevision:
            cập nhật local snapshot theo ACK khi phù hợp
            pendingSync = false
        else:
            giữ nguyên current.content
            giữ nguyên current.localRevision
            pendingSync = true
}
~~~

Ở đây **lineage** là chuỗi phiên bản gốc/ACK chưa bị thay bởi một lần hòa giải xung đột độc lập hoặc một request khác. App nên có cơ chế **serialize một mutation đang gửi cho mỗi note**, hoặc kiểm tra token gửi/operation ID trong transaction, để ACK muộn không ghi lùi base ETag.

Một lệnh SQL chỉ kiểm tra `WHERE id=:noteId` là **chưa đủ**. Cần kiểm tra `localRevision`, base version và/hoặc operation ID tùy lược đồ thật.

### 7.4. Đọc ACK không có nghĩa server sẽ mãi ở phiên bản đó

Sau khi server ACK A tại r13, thiết bị C có thể sửa thành r14 ngay trước khi thiết bị B gửi bản của nó. B vẫn có thể nhận **412** với r13; đó chính là điều kiện optimistic concurrency đang làm việc đúng.

---

## 8. Ví dụ Kotlin Retrofit: gửi ETag trong If-Match

Ví dụ dùng một endpoint thay thế toàn bộ title/body của note. Backend của ứng dụng giả định dùng contract ở phần 3. Đây là các đoạn ghép nối giảng dạy; cần Retrofit converter, DI, endpoint URL, authentication và dependency phù hợp để chạy trong ứng dụng thật.

### 8.1. DTO và API interface

~~~kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.PUT
import retrofit2.http.Path

data class NoteRemoteDto(
    val id: Long,
    val title: String,
    val body: String,
    val revision: Long
)

data class UpdateNoteRequest(
    val title: String,
    val body: String
)

interface NotesHttpApi {
    @GET("v1/notes/{noteId}")
    suspend fun getNote(
        @Path("noteId") noteId: Long
    ): Response<NoteRemoteDto>

    @PUT("v1/notes/{noteId}")
    suspend fun updateNote(
        @Path("noteId") noteId: Long,
        @Header("If-Match") expectedEtag: String,
        @Body request: UpdateNoteRequest
    ): Response<NoteRemoteDto>
}
~~~

**Điều quan trọng ở API:** `expectedEtag` phải là chính header ETag **đã lưu từ response server**, bao gồm dấu ngoặc kép. Không tự đặt `If-Match: 12` nếu contract yêu cầu opaque strong ETag.

Với Retrofit, body DTO có thể được chuyển đổi bằng converter JSON đã cấu hình (Gson, Moshi hoặc Kotlin Serialization theo dự án). `data class` không tự biến JSON thành object nếu ứng dụng chưa cài converter.

### 8.2. Đọc response và ETag

~~~kotlin
sealed interface FetchNoteResult {
    data class Found(
        val snapshot: RemoteNoteSnapshot
    ) : FetchNoteResult

    data object NotFound : FetchNoteResult
    data object Forbidden : FetchNoteResult
    data object TemporaryFailure : FetchNoteResult
    data object InvalidServerResponse : FetchNoteResult
}

suspend fun fetchNoteWithEtag(
    api: NotesHttpApi,
    noteId: Long
): FetchNoteResult {
    val response = try {
        api.getNote(noteId)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (io: IOException) {
        return FetchNoteResult.TemporaryFailure
    }

    return when {
        response.isSuccessful -> {
            val body = response.body()
            val etag = response.headers()["ETag"]

            if (
                body == null ||
                body.id != noteId ||
                etag.isNullOrBlank() ||
                etag.startsWith("W/")
            ) {
                FetchNoteResult.InvalidServerResponse
            } else {
                FetchNoteResult.Found(
                    RemoteNoteSnapshot(
                        id = body.id,
                        content = NoteContent(
                            title = body.title,
                            body = body.body
                        ),
                        etag = etag,
                        revision = body.revision
                    )
                )
            }
        }

        response.code() == 404 -> FetchNoteResult.NotFound
        response.code() == 401 ||
            response.code() == 403 -> FetchNoteResult.Forbidden

        response.code() == 429 ||
            response.code() in 500..599 ->
                FetchNoteResult.TemporaryFailure

        else -> FetchNoteResult.InvalidServerResponse
    }
}
~~~

Để biên dịch cần các import:

~~~kotlin
import java.io.IOException
import kotlinx.coroutines.CancellationException
~~~

Mẫu đơn giản hóa: với app thật nên có error model phân biệt network exception, bad JSON, lỗi xác thực, v.v. Tuyệt đối **không** xử lý mọi HTTP status ngoài 200 như “không có ghi chú”; bản ghi có thể còn tồn tại nhưng server đang lỗi.

### 8.3. Kết quả cập nhật phải phân biệt xung đột và retry

~~~kotlin
sealed interface RemoteUpdateResult {
    data class Accepted(
        val snapshot: RemoteNoteSnapshot
    ) : RemoteUpdateResult

    data object VersionConflict : RemoteUpdateResult
    data object ConditionRequired : RemoteUpdateResult
    data object AuthRequired : RemoteUpdateResult
    data object Gone : RemoteUpdateResult
    data object InvalidRequest : RemoteUpdateResult

    // Status có thể null nếu mất mạng trước khi nhận HTTP response.
    data class Retryable(
        val statusCode: Int?
    ) : RemoteUpdateResult

    data class ProtocolError(
        val statusCode: Int
    ) : RemoteUpdateResult
}
~~~

Implement client:

~~~kotlin
suspend fun updateRemoteNote(
    api: NotesHttpApi,
    sent: PendingNoteSnapshot
): RemoteUpdateResult {
    val response = try {
        api.updateNote(
            noteId = sent.noteId,
            expectedEtag = sent.expectedServerEtag,
            request = UpdateNoteRequest(
                title = sent.content.title,
                body = sent.content.body
            )
        )
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (io: IOException) {
        return RemoteUpdateResult.Retryable(null)
    }

    if (response.isSuccessful) {
        val body = response.body()
        val etag = response.headers()["ETag"]

        if (
            body == null ||
            body.id != sent.noteId ||
            etag.isNullOrBlank() ||
            etag.startsWith("W/")
        ) {
            return RemoteUpdateResult.ProtocolError(
                response.code()
            )
        }

        return RemoteUpdateResult.Accepted(
            RemoteNoteSnapshot(
                id = body.id,
                content = NoteContent(
                    title = body.title,
                    body = body.body
                ),
                etag = etag,
                revision = body.revision
            )
        )
    }

    return when (response.code()) {
        412, 409 -> RemoteUpdateResult.VersionConflict
        428 -> RemoteUpdateResult.ConditionRequired
        401, 403 -> RemoteUpdateResult.AuthRequired
        404, 410 -> RemoteUpdateResult.Gone
        400, 422 -> RemoteUpdateResult.InvalidRequest
        408, 429 -> RemoteUpdateResult.Retryable(response.code())
        in 500..599 ->
            RemoteUpdateResult.Retryable(response.code())
        else -> RemoteUpdateResult.ProtocolError(response.code())
    }
}
~~~

**Giới hạn cố ý trong ví dụ:**

- Backend giả định **`200` + body + strong ETag** khi update thành công. Nếu API thiết kế `204`, sửa nhánh success đúng contract thay vì báo lỗi do thiếu body.
- `409` được gom với `412` **chỉ khi backend đã cam kết `409` biểu thị version conflict**. Nếu `409` còn biểu thị quy tắc nghiệp vụ khác, phải parse `error.code` trước khi phân loại.
- Một response **`428`** cho request vừa có `If-Match` là dấu hiệu client/server không cùng contract hoặc ETag không được server chấp nhận; cần kiểm tra thay vì tự bỏ điều kiện.
- Khi lỗi `IOException` sau khi request có thể đã tới server, **không chắc thao tác chưa được áp dụng**. Retry dùng cùng điều kiện/op ID và xử lý response theo idempotency policy; không tự gán server version mới.
- Trường hợp server trả response HTTP thành công nhưng body/ETag sai, client không được chuyển local sang “đã đồng bộ” khi chưa có snapshot đáng tin.

---

## 9. WorkManager thực thi pending mutation thế nào?

### 9.1. Quy trình một lần đồng bộ

~~~kotlin
suspend fun pushPendingNote(
    noteId: Long,
    pendingRepository: PendingNotesRepository,
    api: NotesHttpApi
): PushOutcome {
    val sent = pendingRepository.readPendingSnapshot(noteId)
        ?: return PushOutcome.NothingToDo

    return when (val result = updateRemoteNote(api, sent)) {
        is RemoteUpdateResult.Accepted -> {
            pendingRepository.reconcileSuccess(
                sent = sent,
                remote = result.snapshot
            )
            PushOutcome.CompletedOrStillPending
        }

        RemoteUpdateResult.VersionConflict -> {
            when (val current = fetchNoteWithEtag(api, noteId)) {
                is FetchNoteResult.Found -> {
                    pendingRepository.markConflict(
                        sent = sent,
                        remote = current.snapshot
                    )
                    PushOutcome.NeedsResolution
                }
                FetchNoteResult.TemporaryFailure ->
                    PushOutcome.RetryLater

                else -> PushOutcome.NeedsAttention
            }
        }

        is RemoteUpdateResult.Retryable ->
            PushOutcome.RetryLater

        else -> PushOutcome.NeedsAttention
    }
}

enum class PushOutcome {
    NothingToDo,
    CompletedOrStillPending,
    NeedsResolution,
    RetryLater,
    NeedsAttention
}
~~~

**Đọc đúng tên `CompletedOrStillPending`:** một PUT thành công **không chứng minh** ghi chú local hiện tại đã sạch nếu người học sửa tiếp trong lúc request đang bay. Repository kiểm tra `localRevision` trong transaction. Caller có thể kiểm tra pending còn lại và lên lịch tiếp theo chính sách, không tự kết luận từ một response HTTP đơn lẻ.

Tương tự, khi `markConflict(sent, remote)` chạy sau một GET chậm, người dùng có thể đã sửa ghi chú thêm một lần nữa. Repository phải so sánh thông tin snapshot `sent` với trạng thái hiện hành, **giữ nguyên local content mới nhất** và ghi metadata xung đột theo một transaction có kiểm tra phiên bản; không lấy response cũ làm lý do overwrite bản nháp đang soạn.

### 9.2. Map kết quả sang WorkManager

Một Worker thực sự sẽ dùng `CoroutineWorker`, injection/repository có sẵn và các kết quả:

| `PushOutcome` | Hướng xử lý khả dĩ |
|---|---|
| `NothingToDo` | Có thể `Result.success()` nếu không còn work cần xử lý |
| `CompletedOrStillPending` | Kiểm tra pending còn lại, tiếp tục/đảm bảo có lần chạy tiếp; không clear mù |
| `NeedsResolution` | Đánh dấu conflict trong Room, **dừng retry mù** cùng bản stale |
| `RetryLater` | `Result.retry()` với backoff/constraints |
| `NeedsAttention` | Lỗi xác thực/validation/protocol hoặc bản ghi không còn; báo trạng thái phù hợp, không retry vô hạn |

Nếu một batch có nhiều note, một note conflict không nên làm các note độc lập khác bị xóa/hỏng. Có thể xử lý từng bản, ghi trạng thái rõ và quyết định outcome cuối của Worker theo policy.

### 9.3. Hai kiểu retry rất khác nhau

**Retry kỹ thuật** (mạng mất, HTTP 503, 429):

~~~text
Gửi lại cùng mutation / cùng expected ETag / cùng operation ID
→ Có thể được chấp nhận nếu lần đầu chưa áp dụng
→ Nếu đã áp dụng, server cần idempotency hoặc client reconcile
~~~

**Conflict nghiệp vụ** (`412`):

~~~text
Không tăng expected version một cách đoán mò
Không tự thay If-Match bằng ETag mới rồi ghi đè
→ Tải bản server mới
→ Giữ bản local
→ Chọn merge/resolve có ý nghĩa
→ Gửi mutation đã hòa giải với ETag của bản server mới
~~~

Nếu WorkManager tự retry `412` mãi bằng ETag cũ thì chỉ lãng phí tài nguyên và chặn hòa giải. Đây không phải lỗi mất mạng.

### 9.4. Rủi ro timeout sau khi server đã ghi

Giả sử server áp dụng mutation A và tăng revision 12 → 13, nhưng response bị rơi giữa đường. Worker thấy `IOException` và chưa biết liệu A đã ghi hay chưa.

Khi retry với `If-Match: r12`:

- Nếu lần đầu **chưa ghi**, server còn r12 → retry có thể thành công.
- Nếu lần đầu **đã ghi**, server đã r13 → retry có thể bị `412`, dù A từng thành công.
- Nếu một thiết bị khác vừa ghi r14, client càng không thể suy ra dựa vào thời gian.

Vì vậy, với nghiệp vụ quan trọng, nên có **idempotency key/operation ID ổn định** cho cùng mutation và backend lưu kết quả đã xử lý. Nếu chưa có cơ chế này, client cần GET bản mới nhất và so sánh có chủ đích trước khi quyết định hòa giải; không coi mọi `412` sau retry là chắc chắn có một bản chỉnh sửa khác từ người dùng khác.

---

## 10. Idempotency: một mutation không nên được áp dụng hai lần

### 10.1. Idempotency key là gì?

Một mutation được tạo khi người dùng lưu có thể có `mutationId` duy nhất, ví dụ UUID. Giữ **cùng ID** cho mọi lần retry của **cùng một thay đổi**, và tạo ID mới cho thay đổi nghiệp vụ mới.

~~~http
PUT /v1/notes/42 HTTP/1.1
If-Match: "note-42-r12"
Idempotency-Key: 6f65c8b1-df74-4eae-9b29-0f09380b6c1f
Content-Type: application/json

{
  "title": "Ôn Compose",
  "body": "State, effect, Flow"
}
~~~

`Idempotency-Key` ở đây là **giao thức ứng dụng có chủ đích**, cần được server hỗ trợ và công bố cách lưu/dedupe, phạm vi key, TTL, cách xử lý cùng key nhưng payload khác. Không mặc định mọi REST API hay Retrofit đều thực thi idempotency chỉ vì client thêm header.

### 10.2. Quy tắc backend cho cùng key

Đối với cùng user/tenant, note và operation ID:

1. Nếu mutation chưa được xử lý: kiểm tra quyền, điều kiện version, lưu mutation/ACK theo transaction hoặc cơ chế nhất quán phù hợp.
2. Nếu mutation đã xử lý cùng payload: trả lại kết quả đã ghi nhận hoặc representation hiện hành theo hợp đồng.
3. Nếu cùng key nhưng payload khác: từ chối vì client đã dùng sai idempotency key.
4. Đặt giới hạn lưu khóa và chính sách bảo vệ replay; không tin key của user khác.
5. Một **mutation mới** không được tái dùng idempotency key của mutation cũ.

Idempotency hỗ trợ retry an toàn nhưng **không thay** phiên bản/ETag: nó chống **áp dụng lặp cùng thao tác**, còn optimistic concurrency chống **một thao tác khác ghi đè phiên bản đã thay đổi**.

### 10.3. PUT “idempotent” theo HTTP chưa đủ

HTTP định nghĩa PUT là phương thức idempotent ở cấp **hiệu quả của việc lặp một request giống nhau**; nhưng nếu backend tự tăng revision, tạo audit event và xử lý điều kiện version, client vẫn cần xác định **kết quả của mutation cụ thể** sau timeout. Idempotency theo nghiệp vụ/operation ID giúp giải quyết sự mơ hồ ấy một cách rõ ràng.

Đừng nhầm `PUT` và “cứ retry vô hạn không cần kiểm tra kết quả”.

---

## 11. Phát hiện xung đột rồi giải quyết như thế nào?

### 11.1. Giữ ba bản để ra quyết định

Khi B gặp `412`, lưu (nếu quyền cho phép):

- **Base:** snapshot server ở lần B bắt đầu sửa, ví dụ revision 12.
- **Local:** nội dung B đã sửa khi offline, còn trong Room.
- **Remote:** snapshot mới lấy bằng GET sau 412, ví dụ revision 13.

~~~text
Base r12:
  title = "Ôn Kotlin"
  body  = "ViewModel, Room"

Local (thiết bị B):
  title = "Ôn Kotlin nâng cao"
  body  = "ViewModel, Room"

Remote r13 (thiết bị A):
  title = "Ôn Kotlin"
  body  = "ViewModel, Room, Compose state"
~~~

Trong ví dụ này, Local chỉ đổi **title**, Remote chỉ đổi **body**. Một phép **three-way merge** theo field có thể tạo:

~~~text
Merged:
  title = "Ôn Kotlin nâng cao"
  body  = "ViewModel, Room, Compose state"
~~~

Nếu người dùng chấp nhận hoặc app có quy tắc tự merge field độc lập an toàn, gửi lại Merged với `If-Match` của **remote mới nhất r13**, không với r12.

### 11.2. Trường hợp xung đột cùng field

~~~text
Base r12:    title = "Ôn Kotlin"
Local B:     title = "Kotlin chuyên sâu"
Remote r13:  title = "Kotlin cho người mới"
~~~

Cả Local và Remote đều đổi **cùng field theo hai hướng khác nhau**. Không thể khẳng định giá trị nào là đúng chỉ từ revision hay timestamp. Với nội dung do người dùng viết, thường cần giao diện:

- **Giữ bản trên máy này** (hiển thị rõ sẽ thay thế gì).
- **Lấy bản trên máy chủ** (cảnh báo sẽ bỏ chỉnh sửa local nào).
- **Tự hợp nhất** (mở editor/diff hiển thị hai phiên bản).

Nếu app tự giải quyết bằng chiến lược last-write-wins, phải công bố rõ **nguồn timestamp đáng tin** và hậu quả, đặc biệt khi dữ liệu quý giá; không giấu lựa chọn “bản đến sau thắng” dưới nhãn “đồng bộ thành công”.

### 11.3. Pseudocode hòa giải theo field

~~~kotlin
data class MergeDecision(
    val merged: NoteContent?,
    val hasConflict: Boolean
)

fun mergeNotes(
    base: NoteContent,
    local: NoteContent,
    remote: NoteContent
): MergeDecision {
    fun mergeField(
        old: String,
        mine: String,
        theirs: String
    ): String? {
        val mineChanged = mine != old
        val theirsChanged = theirs != old

        return when {
            !mineChanged -> theirs
            !theirsChanged -> mine
            mine == theirs -> mine
            else -> null
        }
    }

    val title = mergeField(base.title, local.title, remote.title)
    val body = mergeField(base.body, local.body, remote.body)

    return if (title != null && body != null) {
        MergeDecision(
            merged = NoteContent(title, body),
            hasConflict = false
        )
    } else {
        MergeDecision(merged = null, hasConflict = true)
    }
}
~~~

**Giới hạn:** đây là merge **theo nguyên field**, không hiểu cấu trúc đoạn văn, định dạng rich text, danh sách checklist hoặc attachment. Nếu cả hai thiết bị thêm các câu khác nhau vào body, hàm coi là conflict; điều đó an toàn hơn tự ghép chuỗi không có quy tắc. Với tài liệu cộng tác thời gian thực, có thể cần OT/CRDT hoặc merge thuật toán sâu hơn.

### 11.4. Sau merge vẫn có thể conflict lần nữa

Giữa thời điểm B GET remote r13 và PUT merged `If-Match: r13`, thiết bị C có thể ghi r14. Khi đó B lại nhận 412. Không nên đặt vòng lặp vô hạn tự lấy ETag mới rồi ghi đè; cần retry hòa giải có giới hạn, hiển thị bản mới và giữ mọi thay đổi chưa được chấp nhận.

---

## 12. UI Compose: xung đột là một trạng thái nghiệp vụ riêng

Một màn hình biên tập không nên hiển thị “Không có mạng” khi server trả 412; đây là **conflict**, không phải sự cố transport.

### 12.1. UI state và hành động

~~~kotlin
sealed interface NoteSyncUiState {
    data object Clean : NoteSyncUiState
    data object SavingLocally : NoteSyncUiState
    data object PendingUpload : NoteSyncUiState
    data object Uploading : NoteSyncUiState

    data class Conflict(
        val base: NoteContent,
        val local: NoteContent,
        val remote: NoteContent,
        val remoteEtag: String
    ) : NoteSyncUiState

    data class RetryableError(
        val message: String
    ) : NoteSyncUiState
}
~~~

`Conflict` chứa snapshot để giải quyết; trong sản phẩm cần xác định rõ cách lưu nó trong Room hoặc nguồn bền vững nếu người dùng rời màn hình. **Đừng lưu toàn bộ body dài trong SavedStateHandle/navigation route** chỉ để giữ dialog xung đột.

### 12.2. Giao diện mẫu

~~~kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteConflictPanel(
    conflict: NoteSyncUiState.Conflict,
    onReviewMerge: () -> Unit,
    onUseRemote: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            "Ghi chú đã được sửa ở nơi khác",
            style = MaterialTheme.typography.titleMedium
        )
        Text(
            "Bản trên máy này đã được giữ lại. " +
                "Hãy xem sự khác nhau trước khi đồng bộ tiếp."
        )
        Text(
            "Tiêu đề trên máy này: ${conflict.local.title}"
        )
        Text(
            "Tiêu đề trên máy chủ: ${conflict.remote.title}"
        )

        Button(onClick = onReviewMerge) {
            Text("Xem và hợp nhất")
        }

        OutlinedButton(onClick = onUseRemote) {
            Text("Xem lựa chọn dùng bản máy chủ")
        }
    }
}
~~~

`onUseRemote` được đặt tên là **xem lựa chọn** trong ví dụ vì một nút thực sự bỏ thay đổi local cần bước xác nhận có thông tin hậu quả. Không tự xóa bản local trong handler click mà không có cơ chế undo/backup phù hợp.

### 12.3. Truyền đạt trạng thái qua nhiều dấu hiệu

- Có **chữ**: “Đã lưu trên máy nhưng có bản mới trên máy chủ”.
- Có **biểu tượng** và style cảnh báo, nhưng **không chỉ dùng màu đỏ**.
- Nút rõ nghĩa: “Xem và hợp nhất”, “Dùng bản trên máy này”, “Dùng bản máy chủ”.
- TalkBack đọc được trạng thái và tên các nút.
- Không hiển thị popup lặp mỗi khi WorkManager retry; conflict tồn tại tới khi được xử lý.
- Không gọi `navController.navigate(...)` hoặc enqueue WorkManager trong thân Composable; ViewModel nhận hành động và cập nhật repository.

**Quan trọng:** Một bản ghi đã lưu Room nhưng chưa được server chấp nhận vẫn phải đọc/sửa được khi offline. Không biến response 412 thành lệnh xóa local draft.

---

## 13. Bảo mật và độ tin cậy của hợp đồng phiên bản

### 13.1. Version không phải giấy phép truy cập

ETag, revision, note ID đều có thể bị client bất kỳ gửi lên. Server phải:

- Kiểm tra authentication và authorization.
- Ràng buộc note với đúng owner/tenant/workspace.
- Không trả ETag/body của ghi chú riêng tư khi người dùng không có quyền.
- Không để `409`/`412` tiết lộ thông tin nhạy cảm từ tài khoản khác.
- Không tin `serverRevision` trong body do client tự gán là dữ liệu authoritative.

### 13.2. Không tin vào đồng hồ thiết bị

Với ngoại tuyến, thiết bị A và B có thể dùng múi giờ hoặc đồng hồ hệ thống lệch. Timestamp client vẫn hữu ích cho lịch sử của người dùng nhưng không tự đảm bảo thứ tự server. Nếu dùng last-write-wins, cần chỉ rõ **cách xác định thời điểm/thứ tự** và chấp nhận rủi ro mất dữ liệu của các cập nhật không thắng.

### 13.3. Cache và identity của representation

Nếu endpoint trả ETag, API phải đảm bảo client so sánh token cho **đúng tài nguyên và representation** được cập nhật. Ví dụ:

- ID 42 không được dùng token của ID 43.
- User/tenant khác không được dùng token trong cùng phạm vi ghi dù chúng tình cờ có chuỗi giống nhau.
- Nếu content negotiation tạo representation khác nhau, validator phải tuân thủ nghĩa HTTP cho representation đã chọn.
- Với dữ liệu ghi chú riêng tư, policy caching phải phù hợp (ví dụ response `Cache-Control: private, no-store` trong hợp đồng minh họa), không phó mặc ETag cho bảo mật.

### 13.4. Retry có giới hạn và backoff

Mất mạng, `503` hoặc `429` có thể retry. Nhưng:

- Tôn trọng backoff và `Retry-After` nếu API cung cấp hợp lệ.
- Không retry vô hạn lỗi `400`/`401`/`403` hoặc `412` như lỗi mạng.
- Giữ mutation ID không đổi khi retry cùng thao tác.
- Không tự biến request thất bại thành “đã đồng bộ” trước xác nhận.

### 13.5. Đồng bộ nhiều người dùng/tài khoản

Nếu người dùng đăng xuất tài khoản A rồi đăng nhập B trên cùng thiết bị, work pending của A không được tự đẩy bằng credential của B. Repository/worker cần tách phạm vi dữ liệu, account identity, token và xử lý account switch rõ ràng.

---

## 14. Kiểm thử hợp đồng API và race condition

### 14.1. Unit test bộ compare-and-swap mô phỏng

Để học logic phiên bản trước khi dựng server thật, ta có thể dùng một fake store:

~~~kotlin
data class VersionedNote(
    val id: Long,
    val content: NoteContent,
    val revision: Long
)

sealed interface SaveVersionedResult {
    data class Accepted(
        val note: VersionedNote
    ) : SaveVersionedResult

    data class Conflict(
        val current: VersionedNote
    ) : SaveVersionedResult
}

class FakeVersionedStore(
    initial: VersionedNote
) {
    private var current = initial

    @Synchronized
    fun update(
        expectedRevision: Long,
        newContent: NoteContent
    ): SaveVersionedResult {
        val before = current

        if (before.revision != expectedRevision) {
            return SaveVersionedResult.Conflict(before)
        }

        val next = before.copy(
            content = newContent,
            revision = before.revision + 1
        )
        current = next
        return SaveVersionedResult.Accepted(next)
    }

    @Synchronized
    fun read(): VersionedNote = current
}
~~~

`@Synchronized` giúp fake JVM này thực hiện check và update cùng một khóa trong **một process**. Nó **không phải** implementation backend phân tán hay một thay thế cho transaction/CAS của database. Server thực cần kiểm thử concurrency ở tầng lưu trữ thật.

### 14.2. Unit test: A thành công, B bị chặn

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class VersionedNoteTest {
    @Test
    fun secondWriteUsingStaleVersion_isRejected() {
        val store = FakeVersionedStore(
            VersionedNote(
                id = 42L,
                content = NoteContent(
                    title = "Ôn Kotlin",
                    body = "ViewModel, Room"
                ),
                revision = 12L
            )
        )

        val a = store.update(
            expectedRevision = 12L,
            newContent = NoteContent(
                title = "Ôn Kotlin",
                body = "ViewModel, Room, Compose"
            )
        )
        assertTrue(a is SaveVersionedResult.Accepted)
        assertEquals(13L, store.read().revision)

        val b = store.update(
            expectedRevision = 12L,
            newContent = NoteContent(
                title = "Ôn Kotlin nâng cao",
                body = "ViewModel, Room"
            )
        )
        assertTrue(b is SaveVersionedResult.Conflict)
        assertEquals(
            "ViewModel, Room, Compose",
            store.read().content.body
        )
    }
}
~~~

Test bảo vệ quy tắc không mất thay đổi A do một PUT stale. Nó chỉ test **trình tự xác định**, không thay cho test hai request HTTP đồng thời với database thật.

### 14.3. Test hợp đồng HTTP

| Mã | Đầu vào | Kỳ vọng |
|---|---|---|
| API-01 | GET note 42 hiện revision 12 | `200`, body đúng ID, **strong ETag** hợp lệ |
| API-02 | PUT `If-Match` r12 khi server còn r12 | Thành công một lần, ETag mới r13 |
| API-03 | PUT `If-Match` r12 khi server đã r13 | `412`, không ghi đè dữ liệu r13 |
| API-04 | PUT thiếu `If-Match` với endpoint bắt buộc condition | `428`, không ghi |
| API-05 | PUT `If-Match: *` nếu contract yêu cầu version chính xác | Bị từ chối theo chính sách, không cho bypass chống lost update |
| API-06 | PUT dùng weak ETag `W/"..."` | Không được chấp nhận như strong match |
| API-07 | Hai PUT đồng thời đều mang ETag r12 | **Chỉ một** có thể áp dụng cập nhật; request còn lại conflict |
| API-08 | Cùng mutationId được retry sau timeout | Không áp dụng hai lần, kết quả nhất quán |
| API-09 | Cùng mutationId nhưng payload khác | Trả lỗi theo idempotency contract |
| API-10 | Note ID 42 nhưng user không có quyền | `401`/`403` hoặc 404 theo chính sách, không lộ nội dung |
| API-11 | GET trên note đã bị xóa | `404`/`410` theo contract, không trả giả ETag |
| API-12 | PUT đã thành công nhưng response bị mất | Retry/reconcile không tạo thay đổi trùng hoặc đánh dấu sai |
| API-13 | Server đổi representation rồi ETag không đổi | Test thất bại: validator không bảo vệ đúng nội dung |
| API-14 | GET nhận ETag nhưng client tự bỏ dấu ngoặc kép | Test thất bại: client không gửi đúng giá trị token |
| API-15 | GET được 304 từ If-None-Match | Không nhầm là xung đột của PUT |

Ở `API-05`, `If-Match: *` theo **HTTP chuẩn** có nghĩa “tài nguyên hiện tồn tại”, không phải “phiên bản còn nguyên”. Một backend muốn bắt buộc client chứng minh version cụ thể phải **từ chối cách dùng `*` cho cập nhật bảo vệ lost update** theo hợp đồng của mình.

### 14.4. Kiểm thử tích hợp Room và WorkManager

| Mã | Tình huống | Kỳ vọng local/server |
|---|---|---|
| SYNC-01 | Sửa offline rồi online, server chưa đổi | PUT với ETag cũ thành công; local clean sau ACK phù hợp |
| SYNC-02 | Hai thiết bị sửa offline cùng base | Một bên thành công; bên kia 412, giữ local để resolve |
| SYNC-03 | Local revision 5 gửi; người dùng sửa thành 6 trước ACK | ACK 5 không xóa pending của 6 |
| SYNC-04 | Server ACK 5 tạo r13, local đã revision 6 | Base có thể tiến tới r13, content local revision 6 vẫn còn |
| SYNC-05 | 412 nhưng GET remote lại bị mất mạng | Giữ pending/conflict chưa giải quyết; retry fetch có giới hạn |
| SYNC-06 | WorkManager bị retry do 503 | Không đổi expected ETag bằng cách đoán; không enqueue job trùng |
| SYNC-07 | Process death trong lúc có pending | Room còn mutation/snapshot; work có cơ chế chạy lại |
| SYNC-08 | Người dùng chọn giữ bản server | Có xác nhận trước khi bỏ bản local; state sau giải quyết rõ |
| SYNC-09 | Người dùng chọn merge | PUT với ETag **remote mới nhất**, 412 lần nữa vẫn không ghi đè |
| SYNC-10 | Đổi tài khoản trong lúc có pending | Không gửi dữ liệu account cũ bằng token account mới |
| SYNC-11 | PUT thành công nhưng response lỗi không có ETag theo contract | Không đánh dấu clean; ghi nhận protocol error |
| SYNC-12 | Server nhận bản A, sau đó có bản C trước B | B phát hiện revision đổi và có luồng resolve |
| SYNC-13 | Client bấm retry nhiều lần | Không phát nhiều mutation khác nhau cho cùng một hành động |

**Lưu ý khi test Android:** không chỉ assert trạng thái UI. Cần so sánh dữ liệu Room trước/sau, revision server, số lần xử lý mutation và ETag được gửi. Compose UI Test kiểm tra thông báo conflict/callback; test backend hoặc MockWebServer kiểm tra request headers, codes và trình tự mạng; integration test Room/Worker kiểm tra giao dịch thật.

---

## 15. Bài thực hành: hai máy cùng sửa ghi chú 42

### 15.1. Dữ kiện ban đầu

Server lưu ghi chú:

~~~json
{
  "id": 42,
  "title": "Kiến trúc Android",
  "body": "ViewModel và Room",
  "revision": 8
}
~~~

Header:

~~~http
ETag: "note-42-r8"
~~~

Cả thiết bị A và B đã đọc **bản 8**.

- Thiết bị **A** đổi body thành `"ViewModel, Room và WorkManager"` và gửi PUT với `If-Match: "note-42-r8"`.
- Server xác nhận A, tăng revision thành **9** và trả ETag `"note-42-r9"`.
- Thiết bị **B** đang offline nên sửa title thành `"Kiến trúc Android nâng cao"`, giữ body cũ. B lưu thay đổi vào Room và đánh dấu pending.
- Khi có mạng, B gửi PUT với ETag **gốc r8**.
- Giả sử server kiểm tra ETag đúng hợp đồng và không có thiết bị thứ ba sửa thêm.

### 15.2. Câu hỏi

1. Nếu server bỏ qua `If-Match`, thay đổi nào có nguy cơ bị mất?
2. Trong trường hợp server làm đúng hợp đồng, request của B nên nhận status gì? Có ghi đè được revision 9 không?
3. Khi nhận conflict, B có được tự tăng ETag r8 thành r9 và gửi lại nguyên payload không?
4. Gọi GET sau conflict, B nhận body và title nào, kèm ETag gì?
5. Dựa trên **base r8**, **local B** và **remote r9**, có thể merge an toàn theo từng field không? Nếu có, hãy viết kết quả merged.
6. Sau khi merge và xác nhận, B phải gửi `If-Match` nào? Nếu thành công, revision server mới là bao nhiêu?
7. Giả sử Worker của B đang gửi local revision 5, người dùng sửa tiếp local revision 6 trước ACK. Worker có được đặt `pendingSync=false` khi ACK 5 tới không?
8. Nếu PUT bị timeout sau khi server có thể đã ghi, cần thêm điều gì để retry an toàn?
9. Thiết kế một câu thông báo UI cho B khi conflict xảy ra và một hành động khắc phục phù hợp.
10. Nêu ít nhất bốn ca test cho API/Room/WorkManager.

### 15.3. Lời giải và tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | Nếu B PUT toàn bộ bản cũ mà server không kiểm tra phiên bản, body mới của A có thể bị ghi đè lại thành `"ViewModel và Room"`. |
| 2 | **`412 Precondition Failed`** khi dùng `If-Match` cũ; server giữ revision 9, không ghi đè. |
| 3 | **Không.** B chưa hòa giải thay đổi của A, tự thay ETag sẽ vô hiệu hóa cơ chế bảo vệ. |
| 4 | GET trả title `"Kiến trúc Android"`, body `"ViewModel, Room và WorkManager"`, ETag `"note-42-r9"`. |
| 5 | Có. A chỉ đổi body; B chỉ đổi title. Merge thành title `"Kiến trúc Android nâng cao"` và body `"ViewModel, Room và WorkManager"`. |
| 6 | Gửi `If-Match: "note-42-r9"`; nếu server vẫn ở 9 và request thành công, revision thành **10**. |
| 7 | **Không.** Local revision 6 vẫn pending vì server mới ACK snapshot local revision 5. |
| 8 | Idempotency/mutation ID ổn định giữa retry và logic reconcile khi response mất; không tự khẳng định failed/success. |
| 9 | “Bản ghi chú này đã được sửa ở thiết bị khác. Bản trên máy này vẫn được giữ. Xem và hợp nhất thay đổi.” |
| 10 | Test PUT stale → 412; PUT thiếu If-Match → 428 theo contract; hai PUT đồng thời chỉ một thành công; ACK revision 5 không clear revision 6; retry sau timeout; phân quyền ID. |

Lưu ý ở câu 6, nếu server có thiết bị C ghi revision 10 trong lúc B chuẩn bị gửi, B **có thể lại nhận 412**. Không được giả định vì đã merge một lần thì việc lưu sẽ chắc chắn thành công.

### 15.4. Bài tập nâng cao: hai thiết bị sửa cùng trường

Giữ base revision 8:

~~~text
Base:      title = "Kiến trúc Android"
Local B:   title = "Android chuyên sâu"
Remote A:  title = "Android cơ bản"
~~~

**Yêu cầu:** có thể tự merge title bằng hàm `mergeField` ở phần 11 không? Vì sao?

**Đáp án:** không. Hai bên đều đổi cùng trường theo giá trị khác nhau. `mergeField` trả `null` và màn hình phải đưa người dùng tới lựa chọn giữ bản A, giữ bản B hoặc tự soạn một tiêu đề mới. Quyết định ghi cuối cùng vẫn phải gửi với phiên bản server **mới nhất** được kiểm tra nguyên tử.

### 15.5. Bài tập thiết kế API khi không dùng ETag

Nếu backend chọn `expectedVersion` trong JSON, hãy viết:

- Request khi B vẫn dựa trên version 8.
- Response conflict với currentVersion 9.
- Phép UPDATE SQL nguyên tử.
- Lý do `409` theo contract không đồng nghĩa “mất mạng”.

**Đáp án gợi ý:**

~~~json
{
  "expectedVersion": 8,
  "title": "Kiến trúc Android nâng cao",
  "body": "ViewModel và Room"
}
~~~

Response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "VERSION_CONFLICT",
  "expectedVersion": 8,
  "currentVersion": 9
}
~~~

Server cần một phép CAS kiểu:

~~~sql
UPDATE notes
SET title = :title,
    body = :body,
    revision = revision + 1
WHERE id = :id AND revision = :expectedVersion;
~~~

Số hàng cập nhật bằng 0 nghĩa là chưa có cập nhật nào được chấp nhận; sau khi xét quyền/tồn tại, backend xác định mismatch. Đây là xung đột nghiệp vụ, **không phải lỗi kết nối**, nên không retry vô hạn cùng payload/version.

---

## 16. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Client tự tăng `revision` của server | Không biết server đã ghi gì | Server là nơi cấp/kiểm tra version |
| Có trường version nhưng backend UPDATE không WHERE version | Lost update vẫn xảy ra | CAS/transaction nguyên tử |
| `If-Match: *` được coi như đã khóa đúng phiên bản | Chỉ kiểm tra tồn tại | Bắt token phiên bản cụ thể theo contract |
| Lấy localRevision gửi vào If-Match | Hai bộ đếm khác nguồn | Giữ riêng server ETag và localRevision |
| Parse ETag như Long | Bị lỗi khi server thay token | Giữ ETag opaque |
| Dùng weak ETag cho If-Match | Không đảm bảo strong precondition | Dùng strong validator |
| Dùng `updatedAt` local làm khóa cập nhật | Đồng hồ lệch/cùng timestamp | Dùng revision/ETag do server cấp |
| Bỏ header If-Match khi gặp 412 để “chạy lại” | Ghi đè bản server mới | Lấy remote và hòa giải |
| Retry 412 như lỗi 503 | Không có tiến triển, tốn tài nguyên | Conflict state và resolution |
| Timeout được hiểu là “server chắc chắn chưa ghi” | Gửi mutation lặp | Idempotency + reconcile |
| ACK của snapshot local 5 xóa pending local 6 | Mất thay đổi chưa sync | Transaction kiểm tra local revision |
| Worker nhận 200 rồi overwrite local content đang sửa | Xóa bản mới trên thiết bị | Cập nhật base và giữ local mới |
| Xóa bản local khi nhận 412 | Mất dữ liệu offline | Giữ local, remote, base |
| Báo “Đã đồng bộ” chỉ sau enqueue WorkManager | Thông báo sai | Chờ server ACK đúng mutation |
| Giải quyết conflict dựa trên màu/biểu tượng đơn lẻ | Khó tiếp cận, người dùng hiểu sai | Text rõ, nút quyết định và semantics |
| Trả `409` cho mọi lỗi mà không có error code | Client không biết nguyên nhân | Quy định error code/mapping cụ thể |
| Không kiểm tra quyền khi GET conflict | Lộ dữ liệu riêng tư | AuthN/AuthZ trước khi trả body/ETag |
| Test chỉ chạy tuần tự | Không phát hiện race giữa hai request | Test đồng thời trên backend thật |
| Sử dụng một idempotency key cho nhiều lần sửa | Mutation bị dedupe sai | ID mới cho mutation mới |
| Dùng `409` và `412` lẫn lộn không mô tả contract | App map sai lỗi | Công bố rõ HTTP precondition vs domain conflict |

---

## 17. Checklist nghiệm thu hợp đồng phiên bản dữ liệu

- [ ] Mỗi bản ghi cập nhật có **server version hoặc strong ETag**.
- [ ] Client GET được snapshot và token phiên bản cần gửi lại.
- [ ] Endpoint PUT/PATCH/DELETE yêu cầu **điều kiện cập nhật** phù hợp với dữ liệu quan trọng.
- [ ] Server kiểm tra điều kiện nguyên tử ngay trước ghi, không chỉ ở client.
- [ ] Nếu version không khớp, server không ghi đè và trả lỗi contract rõ ràng.
- [ ] Nếu dùng `If-Match`, hiểu `412`, `428` và ý nghĩa `If-Match: *`.
- [ ] Nếu dùng `expectedVersion`, xác định rõ khi nào trả `409` và error code.
- [ ] Response thành công trả đủ thông tin để client lưu server version mới.
- [ ] ETag được xem là opaque, không tự parse/đoán từ timestamp.
- [ ] Server version và local revision được lưu **riêng** trong Room.
- [ ] Snapshot gửi qua WorkManager có nội dung, base ETag, local revision nhất quán.
- [ ] ACK cũ không đánh dấu clean hoặc overwrite một bản local đã sửa mới.
- [ ] Timeout/retry xử lý tính mơ hồ của kết quả và hỗ trợ idempotency khi cần.
- [ ] `412` không bị retry tự động như mạng lỗi.
- [ ] Khi conflict, app giữ base/local/remote và có quy tắc resolution.
- [ ] Sau resolution, client gửi với **ETag mới nhất đã được xác nhận**; vẫn xử lý conflict tiếp nếu version thay đổi lần nữa.
- [ ] UI phân biệt “Đã lưu trên máy”, “Chờ đồng bộ”, “Đang đồng bộ” và “Cần xử lý xung đột”.
- [ ] Đã test hai PUT đồng thời, missing/stale precondition, local edit during upload, retry sau timeout, quyền truy cập và process death.
- [ ] Luồng create mới (chưa có server ETag) có hợp đồng riêng với khóa trùng/idempotency.
- [ ] WorkManager, Room và repository giữ dữ liệu bền vững, không phụ thuộc một màn hình Compose luôn mở.

**Kết luận:** phiên bản dữ liệu là một phần **hợp đồng API**, không phải chỉ một field để hiển thị. Với ứng dụng Android offline-first, bộ ba **server ETag/revision + local revision + quy tắc compare-and-swap nguyên tử** cho phép phát hiện cả thay đổi từ thiết bị khác và thay đổi local mới trong lúc Worker đang gửi. Khi có xung đột, bảo toàn dữ liệu, hiển thị thông tin có nghĩa và yêu cầu hòa giải; không dùng một lần retry cưỡng bức để che mất thay đổi của người học.

---

## Tài liệu tham khảo chính thức

- [IETF RFC 9110 — HTTP Semantics, If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1)
- [IETF RFC 9110 — Entity Tags](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.3)
- [IETF RFC 9110 — Precondition evaluation](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.2)
- [IETF RFC 9110 — 412 Precondition Failed](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.13)
- [IETF RFC 9110 — 409 Conflict](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10)
- [IETF RFC 6585 — 428 Precondition Required](https://www.rfc-editor.org/rfc/rfc6585.html#section-3)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer)
- [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — WorkManager persistent work and constraints](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Jetpack Compose state](https://developer.android.com/develop/ui/compose/state)
- [Retrofit — API reference and configuration](https://square.github.io/retrofit/)
