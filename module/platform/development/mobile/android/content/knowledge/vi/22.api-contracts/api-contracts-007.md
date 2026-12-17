# Mô tả xóa ghi chú để thiết bị khác nhận được thay đổi

**Chương:** Hợp đồng API  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, sử dụng ViewModel, Room, đồng bộ offline và WorkManager.  
**Trọng tâm:** Thiết kế **hợp đồng xóa ghi chú xuyên thiết bị**: thiết bị thực hiện xóa có thể offline, server lưu một dấu vết xóa có phiên bản, thiết bị khác nhận được thay đổi khi đồng bộ và không làm ghi chú “sống lại”.

Khi một ghi chú được xóa trên điện thoại A, chỉ xóa một hàng khỏi database Room trên A là **chưa đủ**. Máy tính bảng B vẫn giữ bản ghi cũ; lần đồng bộ tiếp theo có thể tải lại ghi chú từ B hoặc vô tình đưa dữ liệu cũ lên server. Bài này mô tả **API contract và luồng dữ liệu hai chiều** để một thao tác xóa được diễn giải nhất quán bởi Android app, backend và mọi thiết bị của cùng người dùng.

Đây là **hợp đồng minh họa được đề xuất cho ứng dụng học Android**, không phải endpoint sẵn có của Android hoặc một dịch vụ ngoài. Các giá trị ID, version, cursor và thời gian trong bài là dữ kiện cố định phục vụ thực hành. Mọi phía cần thống nhất hợp đồng trước khi triển khai.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **xóa khỏi UI**, **xóa cục bộ**, **xóa logic trên server**, **tombstone** và **xóa dữ liệu vật lý**.
2. Giải thích vì sao đồng bộ danh sách các bản ghi còn tồn tại thôi không đủ để chuyển thông tin xóa.
3. Thiết kế `DELETE /v1/notes/{noteId}` có xác thực, điều kiện phiên bản và xử lý retry an toàn.
4. Định nghĩa feed `GET /v1/notes/changes?cursor=...` để thiết bị khác nhận `deleted` cùng ID, version và thứ tự thay đổi.
5. Xây **outbox** trong Room: cập nhật ghi chú đã xóa và ghi hàng đợi trong **cùng transaction**.
6. Dùng WorkManager gửi các operation còn chờ khi có mạng và xử lý ACK bị mất, HTTP 412, 401, 429, 5xx.
7. Áp dụng trang thay đổi vào Room và lưu sync cursor **nguyên tử**, tránh nhận sai hoặc mất sự kiện sau crash.
8. Nêu chính sách khi một máy sửa ghi chú cũ trong lúc máy khác đã xóa nó; không tùy tiện cho “last write wins” tạo lại bản ghi.
9. Thiết kế UX Compose hiển thị rõ **đã ẩn cục bộ**, **đang chờ đồng bộ**, **đã đồng bộ** và **cần xử lý xung đột**.
10. Lập test contract, unit test và kịch bản nhiều thiết bị, kể cả khi một thiết bị offline lâu hơn hạn lưu change log.

**Cần biết trước:** Kotlin, HTTP/REST căn bản, Room DAO, coroutine, Flow, ViewModel và WorkManager. Người học nên biết một `Instant` từ server khác với giờ địa phương và không nên lấy đồng hồ thiết bị làm nguồn xác định thứ tự server.

## 2. Bài toán: một ghi chú, hai thiết bị, nhiều trạng thái

Giả sử một người dùng đăng nhập cùng tài khoản trên điện thoại A và máy tính bảng B:

```text
Trước khi xóa:
                   SERVER
                 note n-007
                 version "v12"
                /          \
               /            \
          Điện thoại A    Máy tính bảng B
            n-007           n-007

A mất mạng, người dùng bấm Xóa:
          Điện thoại A    Máy tính bảng B
          [đã ẩn]          n-007 vẫn hiện
          outbox DELETE     chưa nhận thay đổi
               |
            có mạng
               v
           DELETE /notes/n-007
               |
               v
        Server ghi DELETE change
             seq=2048
               |
               v
       B GET /notes/changes
        nhận "deleted": n-007
               |
               v
       B loại n-007 khỏi UI
```

**Câu hỏi quan trọng:** Nếu server chỉ trả về danh sách ghi chú đang còn tồn tại, B biết ghi chú n-007 **đã bị xóa** hay chỉ **không nằm trong trang kết quả hiện tại**? Nếu app dùng phân trang, cache, tìm kiếm hoặc đồng bộ tăng dần, việc “không thấy trong response” chưa phải tín hiệu xóa đáng tin cậy.

Vì thế cần **một sự kiện xóa tường minh**, gọi là **tombstone** (dấu xóa), trong giao thức đồng bộ.

### 2.1. Các khái niệm không đồng nghĩa

| Khái niệm | Diễn giải | Có đủ giúp B biết xóa? |
| --- | --- | --- |
| Xóa khỏi danh sách Compose | UI không còn render note | **Không** |
| Xóa hàng ở Room trên A | Cache cục bộ không còn bản ghi | **Không**; còn có thể mất dấu xóa trước khi upload |
| Soft delete trên A | Đánh dấu `isDeleted = true` | **Chưa**; cần một operation bền vững để gửi đi |
| `DELETE` trên server | Server xử lý yêu cầu xóa | **Chưa đủ** nếu B chỉ đồng bộ danh sách bản ghi còn sống |
| Tombstone/change event | Server công bố `noteId` đã bị xóa, có thứ tự/version | **Có**, nếu B đọc và áp dụng feed đúng |
| Physical purge | Nội dung bị xóa khỏi storage theo chính sách | **Không nên làm mất mọi metadata đồng bộ ngay lập tức** |
| Xóa vĩnh viễn dữ liệu người dùng | Một quy trình bảo mật/lưu giữ riêng | Cần chính sách về retention, backup, audit và quyền riêng tư |

### 2.2. Invariant nghiệp vụ

Một thiết kế kiểm thử được nên có những **bất biến**:

- **I1 — Local-first:** Sau khi bấm Xóa, UI A ẩn ghi chú ngay, kể cả offline.
- **I2 — Durable intent:** Trước khi xác nhận local operation hoàn tất, Room đã lưu đủ dấu để gửi xóa sau crash/restart.
- **I3 — Server commit:** Nếu server chấp nhận xóa, ghi chú được chuyển trạng thái và **change event được ghi trong cùng giao dịch**.
- **I4 — Cross-device:** Mọi client còn đủ điều kiện đồng bộ sẽ quan sát được sự kiện xóa theo thứ tự server.
- **I5 — No resurrection:** Bản cập nhật từ thiết bị dùng phiên bản cũ không âm thầm tạo lại note đã xóa.
- **I6 — Retry-safe:** Gửi lại cùng một yêu cầu logic không biến nó thành một sự kiện xóa mới không kiểm soát.
- **I7 — Cursor-safe:** Client chỉ lưu cursor mới khi mọi thay đổi thuộc trang đó đã được áp dụng thành công.
- **I8 — Auth-isolated:** Người dùng A không thể xóa hoặc đọc tombstone thuộc tài khoản người khác.

Các bất biến này quan trọng hơn tên của một endpoint cụ thể.

## 3. Lựa chọn semantics xóa: logical deletion và tombstone

### 3.1. Vì sao chỉ DELETE vật lý là chưa đủ?

Giả sử server xóa ngay hàng note n-007 khỏi bảng `notes` và không để lại lịch sử. B vẫn đang cache phiên bản v12; khi B gọi `GET /notes/changes?cursor=...`, server không còn đối tượng nào để chỉ ra rằng `n-007` đã bị xóa. Nếu B còn một operation `PUT`/`PATCH` offline, nó có thể gửi bản v12 và backend tạo lại ghi chú theo logic upsert thiếu kiểm tra.

Giải pháp thường dùng: **lưu dấu xóa đủ lâu và truyền event xóa** cho các client.

```json
{
  "kind": "deleted",
  "noteId": "n-007",
  "revision": "v13",
  "sequence": 2048,
  "deletedAt": "2026-12-15T08:05:00Z"
}
```

Trong ví dụ:
- `noteId`: định danh **bất biến**, không tái sử dụng cho note mới.
- `kind = "deleted"`: hành động tường minh.
- `revision = "v13"`: phiên bản note sau xóa, lớn hơn v12 theo quy tắc backend.
- `sequence = 2048`: thứ tự thay đổi do server cấp **trong phạm vi feed**.
- `deletedAt`: thời điểm server ghi nhận (để hiển thị/log); **không** thay thế thứ tự sequence.

Đây là **lược đồ hợp đồng đề xuất**, không phải cấu trúc bắt buộc của mọi backend.

### 3.2. Hai cách lưu tombstone

| Thiết kế | Cách làm | Lưu ý |
| --- | --- | --- |
| Soft delete trên bảng notes | `deletedAt != null`, không trả note trong danh sách bình thường | Vẫn cần change feed hoặc một cách đồng bộ dấu xóa đáng tin |
| Bảng change log riêng | Ghi `NoteDeleted(noteId, revision, sequence)` trong giao dịch xóa | Hữu ích khi muốn gửi delta/cursor và sau đó purge nội dung note |
| Kết hợp cả hai | Note có trạng thái deleted + change log append-only | Dễ giải quyết current state và đồng bộ nhiều thiết bị, nhưng có chính sách retention cần quản lý |

**Không nhất thiết giữ toàn bộ nội dung ghi chú trong tombstone.** Để đồng bộ, thường chỉ cần ID, version, thời điểm và scope owner tối thiểu. Việc xóa dữ liệu nhạy cảm, backup hoặc quyền được xóa dữ liệu cá nhân là yêu cầu sản phẩm/pháp lý riêng; tránh xem tombstone là lý do giữ nguyên nội dung đã xóa vô thời hạn.

### 3.3. Xóa là trạng thái nghiệp vụ, không phải HTTP status

`204 No Content` cho biết request DELETE đã được áp dụng theo contract cụ thể. **Không** có nghĩa client B đã nhận sự kiện; B chỉ cập nhật sau khi tự đồng bộ, nhận push rồi kéo delta, hoặc khởi động quy trình nạp lại có căn cứ.

```text
A: request được chấp nhận        Server: version v13, event seq 2048
              |                               |
              v                               v
      A có thể báo "Đã đồng bộ"      B vẫn có cache v12
                                              |
                                      B đồng bộ cursor
                                              |
                                              v
                                      B mới ẩn ghi chú
```

Nếu sản phẩm cần biết **B đã nhận**, phải thiết kế ACK riêng per device. Hầu hết ứng dụng ghi chú chỉ cần **eventual consistency**, tức các thiết bị hội tụ khi đồng bộ thành công.

## 4. Hợp đồng ghi xóa: DELETE có điều kiện và chống gửi lại

Trong bài, backend cung cấp:

```http
DELETE /v1/notes/n-007 HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "v12"
Idempotency-Key: op-del-n-007-01
```

Đây là request **không có body**. Các header có nhiệm vụ khác nhau:

| Trường | Trách nhiệm |
| --- | --- |
| `Authorization` | Xác định người dùng, kiểm tra quyền sở hữu note |
| `noteId` trong path | Xác định note muốn xóa |
| `If-Match: "v12"` | Chỉ xóa nếu representation hiện tại có ETag phù hợp (optimistic concurrency) |
| `Idempotency-Key` | ID ổn định của **cùng một hành động logic** để server nhận biết retry; đây là phần mở rộng **do hợp đồng ứng dụng định nghĩa** |
| Không có body | Phù hợp semantics DELETE HTTP thông thường |

**Đừng nhầm** `"v12"` với số thứ tự server feed `2047`: version của **note** và sequence của **change stream** phục vụ hai bài toán khác nhau.

### 4.1. Phản hồi đề xuất

```http
HTTP/1.1 204 No Content
```

Trong giao thức mẫu, server đã (1) xác nhận quyền, (2) kiểm tra điều kiện phiên bản, (3) chuyển note sang trạng thái deleted, (4) ghi change event cùng transaction, và (5) commit trước khi gửi 204. Một lần retry trùng operation được xử lý theo idempotency record thay vì tạo event mới.

Bảng tình huống:

| Kết quả | Ý nghĩa trong **contract mẫu** | Hành vi client |
| --- | --- | --- |
| `204 No Content` | Đã commit xóa, hoặc trả lại kết quả idempotent của operation đã commit | Xóa operation khỏi outbox; trạng thái “đã đồng bộ” |
| `200 OK` | Chỉ dùng nếu API chủ đích trả body mô tả kết quả | Parse body theo schema |
| `202 Accepted` | Server nhận yêu cầu **chưa hoàn tất** xóa | Không coi như đã commit; theo dõi job/status theo contract |
| `400 Bad Request` | Header/path sai định dạng | Không retry vô hạn; sửa client/request |
| `401 Unauthorized` | Token thiếu/hết hạn | Làm mới phiên đăng nhập nếu được, không xóa nhầm outbox |
| `403 Forbidden` | Không có quyền | Dừng tự động retry, thông báo lỗi phù hợp |
| `404 Not Found` | Note không có hoặc không được phép tiết lộ sự tồn tại | **Không tự xem là thành công** trừ khi contract định nghĩa rõ |
| `409 Conflict` | Xung đột nghiệp vụ ngoài điều kiện ETag | Dừng, đồng bộ lại và xử lý chính sách xung đột |
| `412 Precondition Failed` | `If-Match` không khớp ETag hiện tại | **Không** tự nâng version rồi DELETE lại; trình bày xung đột |
| `429 Too Many Requests` | Bị giới hạn tần suất | Retry theo `Retry-After`/backoff thích hợp |
| `500–599` | Lỗi server tạm thời | Retry có backoff; giữ operation |
| Mất mạng hoặc timeout | Không biết server đã commit chưa | Retry **cùng Idempotency-Key**, không tạo operation mới |

Theo **RFC 9110**, DELETE là phương thức **idempotent về hiệu quả dự kiến lên tài nguyên**. Điều này **không bảo đảm các response lặp phải giống nhau**, và không tự cấm server ghi thêm log/audit cho nhiều request. `Idempotency-Key` trong ví dụ giúp gắn retry với **một operation của ứng dụng**, đặc biệt khi ACK bị mất.

### 4.2. Quy tắc Idempotency-Key

Backend nên lưu một bản ghi idempotency theo phạm vi như:

```text
(accountId, idempotencyKey)
    -> request fingerprint (DELETE + noteId + If-Match)
    -> committed result (204, revision, changeSequence)
    -> expiry/retention của kết quả retry
```

- **Cùng key, cùng fingerprint:** trả lại kết quả đã xử lý, không tạo tombstone thứ hai.
- **Cùng key, khác fingerprint:** trả lỗi contract, ví dụ `409`, không nhập nhằng ý nghĩa.
- **Key khác:** được coi là operation khác, vẫn kiểm tra trạng thái/version.
- **Không tạo key mới mỗi lần Worker retry**.
- Thời hạn lưu key phải khớp chính sách retry và cách xử lý trường hợp đã hết hạn; đừng mặc định vĩnh viễn.

Vì request mẫu có `If-Match`, server cần **đối chiếu idempotency record của operation đã commit trước khi kiểm tra ETag cho retry trùng** (theo chính sách xác thực/quyền đã được kiểm soát). Nếu luôn kiểm tra ETag đầu tiên, lần retry cùng `"v12"` sau khi note đã lên v13 có thể bị báo 412, dù chính operation đó đã xóa thành công.

### 4.3. Khi nào dùng ETag và If-Match?

Giả sử A và B cùng tải note v12:
- B sửa nội dung, server tạo v13.
- A offline vẫn nghĩ note ở v12, bấm Xóa.
- Khi A online, `DELETE If-Match: "v12"` gặp ETag v13 → **412**.

Hợp đồng phải chọn rõ **chính sách xung đột**, chẳng hạn:
- **Conservative:** hiển thị “Ghi chú đã được thay đổi trên thiết bị khác; xác nhận xóa phiên bản mới?”.
- **Delete wins:** cho phép xóa ngay cả sau cập nhật, nhưng phải là lựa chọn nghiệp vụ được công bố; không nên âm thầm bỏ precondition vì code gặp 412.
- **User resolution:** giữ bản nháp/lịch sử, cung cấp thao tác khôi phục hoặc sao chép.

Trong ví dụ xuyên suốt, ta chọn **Conservative**. 412 không được tự động chuyển thành 204 bằng cách đổi ETag trong Worker.

## 5. Hợp đồng đọc thay đổi để thiết bị B thấy ghi chú bị xóa

Backend cần một feed thay đổi riêng:
 
```http
GET /v1/notes/changes?cursor=c-2047 HTTP/1.1
Authorization: Bearer <access-token>
```

Phản hồi ví dụ:

```json
{
  "changes": [
    {
      "kind": "deleted",
      "noteId": "n-007",
      "revision": "v13",
      "sequence": 2048,
      "deletedAt": "2026-12-15T08:05:00Z"
    }
  ],
  "nextCursor": "c-2048",
  "hasMore": false
}
```

`c-2047` và `c-2048` là ký hiệu **minh họa dễ đọc**, không phải quy tắc tự ghép cursor trong Android. Trong hệ thống thật, cursor nên là **token opaque do server cấp** (có thể encode vị trí, phạm vi truy vấn và phiên snapshot); client chỉ lưu và gửi lại nguyên token.

### 5.1. Hợp đồng feed cần cam kết

| Thuộc tính | Quy tắc |
| --- | --- |
| **Scope** | Chỉ trả thay đổi trong dữ liệu người dùng đã được phép truy cập; không dùng cursor tài khoản khác |
| **Ordering** | Thay đổi có thứ tự server ổn định (`sequence` hoặc thứ tự được mã trong cursor), không dùng giờ thiết bị |
| **Coverage** | Trả cả `upsert` và `deleted`, không chỉ bản ghi còn sống |
| **Pagination** | `hasMore` và `nextCursor` cho biết cần kéo tiếp hay chưa |
| **No gaps** | Cursor mới phải đại diện chính xác **mọi thay đổi đã được trả** và không bỏ sót các commit đồng thời |
| **Replay tolerance** | Gửi lại cursor cũ có thể nhận thay đổi trùng; client xử lý idempotent |
| **Cursor expiry** | Nếu đã purge log và cursor không còn hợp lệ, trả lỗi rõ + đường full resync |
| **Auth** | Xác thực/ủy quyền tại mỗi request; ngăn leak ID/metadata của user khác |

**Ranh giới atomic:** Khi server commit xóa, bản ghi current state và change log phải được cập nhật nguyên tử. Nếu thay `isDeleted` thành true rồi crash **trước khi** ghi event, B sẽ không biết để xóa.

### 5.2. Delta là gì, và tại sao không chỉ trả danh sách notes?

**Delta sync** gửi các thay đổi kể từ cursor cuối. Khi người dùng có hàng nghìn ghi chú, lần đồng bộ chỉ cần những mục mới/sửa/xóa chưa nhận. Nếu chỉ trả `GET /notes?updatedSince=...` với các note đang còn sống, một note bị xóa sẽ không có representation để trả. Do đó:
- API delta phải trả **tombstone**;
- hoặc API snapshot phải cung cấp danh sách **hoàn chỉnh và có căn cứ** để xác định note không còn trên server;
- không được coi sự vắng mặt trong **một trang** hoặc **một kết quả tìm kiếm** là tín hiệu xóa.

### 5.3. Nhiều trang và thay đổi đến đồng thời

Ví dụ B có cursor `c-2047`. Khi B đang tải trang 1, server tiếp tục nhận thay đổi mới `seq=2050`:
- Trang 1 chỉ trả các thay đổi đã nằm trong phạm vi phân trang tương ứng;
- `nextCursor` phải bảo đảm B đi tiếp không bỏ sót `2049` hoặc `2050` khi gọi trang sau;
- sau khi ứng dụng apply trang 1 thành công, nó mới lưu `nextCursor`;
- nếu crash trước khi commit page, lần khởi động sau tải lại trang đó và apply idempotent.

Việc thiết kế cursor có thể dùng high-water mark/snapshot hoặc cursor theo commit sequence, miễn bảo đảm tính **nhất quán không mất sự kiện**. Không lấy timestamp client làm bộ phân trang duy nhất vì có thể trùng hoặc bị sai đồng hồ.

### 5.4. Thiết bị offline quá thời hạn giữ tombstone

Giả sử backend giữ change log **30 ngày** theo chính sách ví dụ. Thiết bị C offline **45 ngày** rồi gửi cursor cũ. Không nên trả danh sách rỗng và giả vờ đã đồng bộ; server trả:

```http
HTTP/1.1 410 Gone
Content-Type: application/json
```

```json
{
  "code": "SYNC_CURSOR_EXPIRED",
  "message": "Change cursor no longer available; rebootstrap required"
}
```

Client cần **full resync** từ server snapshot có định nghĩa rõ, hòa giải với local pending operations trước khi thay thế cache, rồi nhận cursor mới. Snapshot phải có phương thức xác định **tập dữ liệu đầy đủ**, không chỉ một trang; không xóa hàng loạt bản nháp local chưa gửi lên.

**Retention 30 ngày và cách dùng 410 là lựa chọn hợp đồng bài thực hành**, không phải giá trị do HTTP hoặc Android bắt buộc. Bài toán “thiết bị offline lâu” chỉ giải được khi server có chính sách khôi phục ngoài log đã bị purge.

## 6. OpenAPI: mô tả API để Android và backend cùng kiểm thử

Một trích đoạn **OpenAPI 3.1** cho hợp đồng mẫu (dùng làm đề xuất, không phải toàn bộ ứng dụng):

```yaml
openapi: 3.1.0
info:
  title: Learning Notes Sync API
  version: 1.0.0
servers:
  - url: https://api.example.com
paths:
  /v1/notes/{noteId}:
    delete:
      operationId: deleteNote
      description: >
        Commit logical deletion and append a change event atomically.
        The same Idempotency-Key + request fingerprint returns the original result.
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: noteId
          required: true
          schema: { type: string }
        - in: header
          name: If-Match
          required: true
          description: Strong ETag observed when the note was fetched.
          schema: { type: string }
        - in: header
          name: Idempotency-Key
          required: true
          description: Stable operation ID, reused for retries.
          schema: { type: string }
      responses:
        "204":
          description: Deletion committed; response has no body.
        "400":
          description: Invalid parameters or headers.
        "401":
          description: Authentication missing or expired.
        "403":
          description: Caller not authorized.
        "404":
          description: Note not found (or existence not disclosed).
        "409":
          description: Business conflict or idempotency-key mismatch.
        "412":
          description: If-Match precondition failed.
        "429":
          description: Rate limit; retry later.
        "500":
          description: Internal server error.
  /v1/notes/changes:
    get:
      operationId: listNoteChanges
      security:
        - bearerAuth: []
      parameters:
        - in: query
          name: cursor
          required: false
          description: Opaque cursor from a previous successful page.
          schema: { type: string }
      responses:
        "200":
          description: Ordered change page; includes deletions.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ChangePage"
        "401":
          description: Authentication missing or expired.
        "410":
          description: Cursor expired; perform full resync.
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    ChangePage:
      type: object
      required: [changes, nextCursor, hasMore]
      properties:
        changes:
          type: array
          items:
            $ref: "#/components/schemas/NoteChange"
        nextCursor:
          type: string
        hasMore:
          type: boolean
    NoteChange:
      type: object
      required: [kind, noteId, revision, sequence]
      properties:
        kind:
          type: string
          enum: [upsert, deleted]
        noteId:
          type: string
        revision:
          type: string
        sequence:
          type: integer
          format: int64
        deletedAt:
          type: string
          format: date-time
          description: Present when kind is deleted.
```

**Giới hạn có chủ đích của trích đoạn:** Schema phía trên định nghĩa đủ đường đi của **DELETE và delta có tombstone**, còn `upsert` thực tế cần thêm payload hoặc endpoint truy xuất note theo ID. Nó chưa mô tả endpoint tạo ghi chú, full-snapshot rebootstrap hay schema lỗi chi tiết; những phần đó cần được hợp đồng production mở rộng. Khi triển khai, bổ sung response schema và ví dụ cho 412/410, xác định thứ tự events và retention chính xác.

Không chép JSON/YAML trên thành cấu hình Android rồi kỳ vọng tự tạo backend. OpenAPI là **tài liệu giao diện giữa client và server**, cần service thực thi đúng quy tắc mô tả.

## 7. Backend: xóa và ghi event phải là một giao dịch

Server có thể dùng hai bảng (tên minh họa):

```text
notes
-----
account_id
note_id
content
revision
deleted_at
...

note_change_log
---------------
account_id
sequence
note_id
kind               (upsert/deleted)
revision
committed_at
...

idempotency_records
-------------------
account_id
operation_key
request_fingerprint
status
result_metadata
...
```

Server cấp một số `sequence` mới khi commit thay đổi. **Không dựa vào đồng hồ thiết bị** để xếp thứ tự hai thao tác đến từ A và B.

### 7.1. Thuật toán server (pseudocode)

```text
handle DELETE(noteId, If-Match, Idempotency-Key):
  authenticate caller
  resolve account and authorize access to noteId

  BEGIN DATABASE TRANSACTION
    lock operation key / note row as appropriate

    if idempotency record for (account, key) exists:
      if fingerprint differs: return 409
      return original committed outcome without new change event

    load current note with authorization filters
    if absent: return 404 (according to contract)
    if current ETag != If-Match: return 412

    allocate next committed change sequence
    update notes:
      deletedAt = serverNow
      revision = next note revision
    append change_log:
      kind=deleted, noteId, revision, sequence, deletedAt
    save idempotency record:
      key, fingerprint, committed outcome=204
  COMMIT

  return 204 No Content
```

Trong triển khai thật, việc khóa/allocate sequence phải bảo đảm **thứ tự commit nhất quán**. Nếu lấy sequence sớm rồi transaction sau commit trước transaction trước, feed có thể bỏ sót event khi cursor vượt một sequence còn chưa commit. Có thể dùng sequence được sắp theo thứ tự commit, event store hoặc cơ chế cursor theo snapshot bền vững. **Không chỉ dùng database auto-increment và giả định nó luôn là thứ tự commit trong mọi transaction đồng thời.**

Nếu một nghiệp vụ cần xuất sự kiện sang message broker, nên dùng **transactional outbox trên server** để bảo đảm cả trạng thái note và sự kiện cần công bố được ghi bền vững trước khi publisher xử lý. Client polling vẫn cần một nguồn change log đáng tin.

### 7.2. Xóa và cập nhật đồng thời

Ví dụ B đang offline với nội dung cũ v12. A xóa note thành v13. B online và gửi:

```http
PATCH /v1/notes/n-007
If-Match: "v12"
Content-Type: application/json

{"content": "Bản chỉnh sửa cũ"}
```

**Không được upsert note như thể chưa từng bị xóa.** Nếu backend bảo vệ phiên bản, `If-Match` cũ sẽ thất bại; server trả 412 hoặc mã conflict theo contract. Từ đó client cho người dùng chọn khôi phục **thành một note mới** (ID mới hoặc explicit restore endpoint) nếu chính sách sản phẩm cho phép.

Nếu sản phẩm hỗ trợ **Undo**, cần phân biệt:
- **Undo khi operation chưa được gửi:** có thể hủy operation local atomically theo chính sách.
- **Restore sau khi server đã commit:** là một thay đổi mới, cần endpoint/action riêng và event tương ứng, không chỉ sửa cờ local rồi hy vọng tất cả máy tự hiểu.

## 8. Android: Room là nguồn dữ liệu cho UI, outbox giữ ý định xóa

Đối với ứng dụng offline-first, Room thường là **nguồn đọc duy nhất của tầng UI**. Khi nhấn Xóa, thay đổi Room ngay để Compose cập nhật danh sách, đồng thời lưu một operation trong **outbox** để WorkManager gửi khi có mạng.

Luồng:

```text
Người dùng bấm Xóa trên Compose
           |
           v
ViewModel.onDeleteClicked(noteId)
           |
           v
Repository.deleteLocally(noteId)
           |
   Room database transaction
    +-----------------------------+
    | notes.isDeleted = true      |
    | notes.syncState = PENDING   |
    | insert deletion_outbox      |
    +-----------------------------+
           |
    Room Flow phát danh sách
     không có note vừa xóa
           |
      Compose recompose
           |
 WorkManager gửi pending DELETE
           |
      server 204 / 412 / retry
```

**Vì sao phải chung transaction?** Nếu app cập nhật `isDeleted = true` rồi crash **trước khi** tạo outbox, nó không còn biết note nào cần thông báo lên server. Nếu tạo outbox trước nhưng chưa ẩn note, người dùng có thể thấy kết quả bất nhất. Một Room transaction bao trùm cả hai thay đổi.

### 8.1. Mô hình Room đơn giản

Các đoạn Kotlin sau nằm trong package ví dụ `com.example.learning.notes`; gộp import tương ứng. Đây là **mẫu thiết kế có thể triển khai** cho note đã từng được đồng bộ, không phải một dự án Gradle hoàn chỉnh.

```kotlin
package com.example.learning.notes

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val content: String,
    val serverEtag: String?,    // Ví dụ: "\"v12\"" đã lấy từ server.
    val isDeleted: Boolean = false,
    val syncState: String = "SYNCED"  // SYNCED / DELETE_PENDING / CONFLICT
)

@Entity(
    tableName = "deletion_outbox",
    indices = [Index(value = ["noteId"])]
)
data class DeleteOutboxEntity(
    @PrimaryKey val operationId: String,
    val noteId: String,
    val baseEtag: String,
    val state: String = "PENDING"  // PENDING / CONFLICT
)
```

Ở đây `serverEtag` giữ nguyên giá trị ETag có dấu ngoặc kép theo cú pháp HTTP, ví dụ `"v12"`; không tự ý bỏ dấu quote khi gửi `If-Match`. `syncState` dùng String để ví dụ ngắn; production nên dùng enum/converter có validation và migration rõ.

Trường `content` trong NoteEntity mô tả bản nội dung local. Nếu yêu cầu quyền riêng tư buộc xóa nội dung khỏi thiết bị ngay, có thể xóa/scrub nó tại transaction, nhưng vẫn phải giữ **thông tin tối thiểu** để phát operation. Đừng tự giữ nội dung ghi chú ở deletion_outbox chỉ để phục vụ DELETE.

### 8.2. DAO với thao tác xóa nguyên tử

```kotlin
package com.example.learning.notes

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import androidx.room.Transaction
import kotlinx.coroutines.flow.Flow

@Dao
abstract class NoteDao {
    @Query(
        "SELECT * FROM notes WHERE isDeleted = 0 ORDER BY title"
    )
    abstract fun observeVisibleNotes(): Flow<List<NoteEntity>>

    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    abstract suspend fun getById(id: String): NoteEntity?

    @Query(
        "UPDATE notes SET isDeleted = 1, syncState = 'DELETE_PENDING' " +
        "WHERE id = :id AND isDeleted = 0"
    )
    abstract suspend fun markDeletePending(id: String): Int

    @Insert
    abstract suspend fun insertOutbox(op: DeleteOutboxEntity)

    @Transaction
    open suspend fun requestDelete(
        noteId: String,
        operationId: String
    ): Boolean {
        val note = getById(noteId) ?: return false
        if (note.isDeleted) return false

        // Ví dụ này chỉ xử lý note đã có bản trên server.
        val etag = note.serverEtag ?: return false

        if (markDeletePending(noteId) != 1) return false
        insertOutbox(
            DeleteOutboxEntity(
                operationId = operationId,
                noteId = noteId,
                baseEtag = etag
            )
        )
        return true
    }
}
```

**Đặc tính quan trọng:** `@Transaction` bao trùm cả `UPDATE` và `INSERT`. Nếu chèn outbox thất bại (ví dụ `operationId` trùng khóa), transaction phải rollback, không để note bị ẩn nhưng không còn operation.

`operationId` là mã **sinh một lần khi người dùng bắt đầu xóa** (có thể dùng UUID) rồi được lưu trong Room. Mỗi lần Worker retry **đọc lại mã cũ**, không gọi UUID.randomUUID() lần nữa.

**Giới hạn có chủ ý:** `serverEtag == null` là trường hợp note tạo offline **chưa được server biết**; ví dụ trả false thay vì tự gửi DELETE vô nghĩa. Ứng dụng thực tế phải xử lý cặp **CREATE pending → DELETE** theo thứ tự hàng đợi, hoặc atomically hủy CREATE khi chắc chắn chưa được gửi; nếu CREATE có thể đang bay trên mạng, phải giữ identity/operation cho đến khi rõ server đã nhận gì. Không loại bỏ CREATE outbox chỉ bằng giả định “chưa có ACK nghĩa là chưa tạo trên server”.

### 8.3. Không xóa hẳn note trước khi operation hoàn tất

Khi UI lọc `isDeleted = false`, người dùng không thấy note nhưng dữ liệu local vẫn có thể giữ metadata để:
- gửi đúng `noteId` và `baseEtag`;
- phân biệt `DELETE_PENDING` với `SYNCED`;
- khôi phục UI nếu server trả 412 và người dùng quyết định hủy lệnh xóa;
- xử lý conflict và không đưa note cũ trở lại do vòng đồng bộ nhầm.

Khi server xác nhận 204, app có thể chuyển sang trạng thái `SYNCED_DELETED`, xóa operation và chỉ purge dữ liệu cục bộ theo chính sách. Nếu server gửi lại tombstone cho chính thiết bị A ở feed, thao tác apply phải **idempotent**.

## 9. Retrofit: khai báo API rõ method, headers và response

Ví dụ Retrofit interface phù hợp contract mẫu:

```kotlin
package com.example.learning.notes

import retrofit2.Response
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Path
import retrofit2.http.Query

interface NotesApi {
    @DELETE("v1/notes/{noteId}")
    suspend fun deleteNote(
        @Path("noteId") noteId: String,
        @Header("If-Match") etag: String,
        @Header("Idempotency-Key") operationId: String
    ): Response<Unit>

    @GET("v1/notes/changes")
    suspend fun changes(
        @Query("cursor") cursor: String?
    ): ChangePageDto
}

data class NoteChangeDto(
    val kind: String,      // "upsert" hoặc "deleted"
    val noteId: String,
    val revision: String,
    val sequence: Long,
    val deletedAt: String? = null
)

data class ChangePageDto(
    val changes: List<NoteChangeDto>,
    val nextCursor: String,
    val hasMore: Boolean
)
```

**Lưu ý triển khai:** Để Retrofit map JSON đến các DTO, cần cấu hình converter phù hợp (ví dụ kotlinx.serialization hoặc Moshi/Gson) và base URL đúng. `Response<Unit>` biểu diễn phản hồi không có body; kiểm tra `response.code()` thay vì cố parse body của 204. Authentication token phải được thêm bởi cơ chế xác thực của ứng dụng, **không hardcode** trong interface hoặc bài học.

Với `changes`, nếu server trả HTTP 410, Retrofit có thể ném `HttpException` khi dùng kiểu trả trực tiếp `ChangePageDto`; code gọi phải phân nhánh 410 thay vì coi như lỗi mạng tạm thời. Trong ứng dụng thật, xây adapter API trả về kiểu kết quả rõ ràng (`Success`/`CursorExpired`/`Unauthorized`/`Retryable`) cho repository dễ xử lý.

### 9.1. Thuật toán upload outbox

```text
syncPendingDeletes():
  get next PENDING op in stable order
  if none: return DONE

  send DELETE(
    noteId=op.noteId,
    If-Match=op.baseEtag,
    Idempotency-Key=op.operationId
  )

  if 204:
    transaction:
      mark note deletion synced if op still corresponds to note
      remove outbox op by operationId
    continue next op

  if 412 or 409:
    transaction: mark op CONFLICT, record error category
    stop auto-retry; trigger user-facing resolution

  if 401:
    refresh authentication or require login, keep op
    do not spin retry loop

  if 429, 5xx, timeout, no network:
    keep outbox op unchanged
    schedule retry with backoff using SAME operationId

  if 400, 403, 404:
    follow documented non-retry policy; do not silently drop op
```

Những nhánh này là **logic giả mã có chủ đích**; production cần định nghĩa rõ trạng thái thất bại, logging không chứa nội dung nhạy cảm, serial hóa operations cùng note và chính sách giới hạn retry.

**Không coi “WorkManager đã chạy” là “xóa đã được đồng bộ”.** Chỉ khi có ACK phù hợp với contract và transaction xác nhận ở Room thì operation mới được loại khỏi outbox.

## 10. WorkManager: đẩy operation khi có mạng, không mất dấu khi thoát app

Đối với dữ liệu cần đồng bộ bền vững, không nên chỉ viết:

```kotlin
viewModelScope.launch {
    notesApi.deleteNote(noteId, etag, operationId)
}
```

Cách này có thể đủ cho một request ngắn khi màn hình còn hoạt động, nhưng **không bảo đảm xử lý tiếp nếu ViewModel bị clear hoặc tiến trình bị kết thúc**. Nếu xóa được phép thực hiện offline, **Room outbox** là dữ liệu bền vững, còn WorkManager là bộ lập lịch/tác nhân thực thi.

### 10.1. Lập lịch với ràng buộc có mạng

Mẫu dùng WorkManager:

```kotlin
package com.example.learning.notes

import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class NotesSyncScheduler(
    private val workManager: WorkManager
) {
    fun requestSync() {
        val request = OneTimeWorkRequestBuilder<NotesSyncWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                30,
                TimeUnit.SECONDS
            )
            .build()

        // Khi có các operation mới, thêm một lần chạy sau chuỗi hiện có.
        // Worker luôn đọc outbox từ Room, không mang noteId ở input Data.
        workManager.enqueueUniqueWork(
            "notes-sync",
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            request
        )
    }
}
```

`APPEND_OR_REPLACE` có ích khi một worker đang xử lý, rồi lại phát sinh thao tác xóa: request mới được xếp để chạy sau và không bị bỏ qua chỉ vì đã có công việc trước đó. Nếu dùng `KEEP` để gộp nhiều trigger, cần một cơ chế đáng tin để lên lịch lần nữa nếu operation được chèn **ngay sau lúc worker đã kiểm tra outbox rỗng**; nếu không, có thể để sót operation.

Đây là **một chính sách lập lịch minh họa**, không bắt buộc mọi sản phẩm dùng APPEND_OR_REPLACE. Việc enqueue quá nhiều job có thể tạo chuỗi dài; nếu tải lớn, dùng coalescing/debouncing và cơ chế đảm bảo drain queue phù hợp.

### 10.2. Worker dùng dependency từ tầng data

Một worker có Hilt injection có thể trông như sau:

```kotlin
package com.example.learning.notes

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject

enum class SyncOutcome {
    COMPLETE,
    RETRY_LATER,
    BLOCKED_BY_AUTH_OR_CONFLICT
}

// Coordinator là lớp tầng data do bạn triển khai theo thuật toán mục 9,
// sử dụng Room outbox và NotesApi.
interface NotesSyncCoordinator {
    suspend fun uploadAndDownload(): SyncOutcome
}

@HiltWorker
class NotesSyncWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted params: WorkerParameters,
    private val coordinator: NotesSyncCoordinator
) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result =
        when (coordinator.uploadAndDownload()) {
            SyncOutcome.COMPLETE -> Result.success()
            SyncOutcome.RETRY_LATER -> Result.retry()
            // Không retry liên tục lỗi cần thao tác người dùng.
            SyncOutcome.BLOCKED_BY_AUTH_OR_CONFLICT ->
                Result.success()
        }
}
```

Đoạn này **chỉ là khung worker**: interface `NotesSyncCoordinator` cần được bind bằng Hilt ở `SingletonComponent`; ứng dụng cần `HiltWorkerFactory`, dependency `androidx.hilt:hilt-work` và processor Hilt theo hướng dẫn. `BLOCKED_BY_AUTH_OR_CONFLICT` trả `Result.success()` để kết thúc **lần chạy WorkManager**, không có nghĩa thao tác xóa đã đồng bộ: outbox vẫn lưu trạng thái conflict/chờ đăng nhập và phải được lên lịch lại sau khi điều kiện được giải quyết.

Các hệ quả cần nhớ:

- `NetworkType.CONNECTED` chỉ yêu cầu hệ thống thấy một mạng có kết nối; **không** bảo đảm server đang truy cập được.
- WorkManager có thể chạy trễ, bị dừng và được thử lại; không bảo đảm **exactly once** cho HTTP side effect.
- Chỉ đọc operation còn chờ từ Room và xử lý idempotent ở backend.
- Không truyền nội dung ghi chú hoặc access token vào `WorkManager Data` nếu không có nhu cầu; giữ dữ liệu trong nguồn bảo mật phù hợp.
- Khi app hoặc worker crash sau khi server commit, operation vẫn còn trong outbox; retry dùng cùng key và server trả kết quả đã lưu.

### 10.3. Tránh tự bắt nhầm cancellation

Trong tầng đồng bộ, không dùng `catch (e: Exception) { return RETRY_LATER }` một cách mù quáng vì nó có thể nuốt `CancellationException`, làm Worker tiếp tục khi hệ thống yêu cầu dừng.

Mẫu minh họa:

```kotlin
suspend fun uploadWithRetryClassification(
    api: NotesApi,
    op: DeleteOutboxEntity
): SyncOutcome {
    return try {
        val response = api.deleteNote(
            noteId = op.noteId,
            etag = op.baseEtag,
            operationId = op.operationId
        )
        when (response.code()) {
            204 -> SyncOutcome.COMPLETE
            401, 403, 409, 412 -> SyncOutcome.BLOCKED_BY_AUTH_OR_CONFLICT
            429 -> SyncOutcome.RETRY_LATER
            in 500..599 -> SyncOutcome.RETRY_LATER
            else -> SyncOutcome.BLOCKED_BY_AUTH_OR_CONFLICT
        }
    } catch (cancelled: kotlinx.coroutines.CancellationException) {
        throw cancelled
    } catch (io: java.io.IOException) {
        SyncOutcome.RETRY_LATER
    }
}
```

**Cảnh báo:** Đây là ví dụ **phân loại một HTTP response**, chưa xử lý outbox transaction và các operation tiếp theo. `COMPLETE` trong hàm này chỉ áp dụng khi code `204`; coordinator thực tế còn phải **xóa operation khỏi outbox một cách nguyên tử sau ACK**. Trong production, dùng kiểu kết quả phân biệt rõ `DELETION_ACKED` và `ALL_SYNC_COMPLETED` để tránh hiểu nhầm.

Trường hợp `404` hoặc `400` thuộc nhánh không retry vô hạn trong ví dụ. Chỉ khi backend **quy định 404 có thể là “đã xóa thành công, requester có quyền và cùng resource”**, client mới có thể coi nó là kết quả cuối; không mặc định làm vậy vì 404 còn được dùng để che sự tồn tại dữ liệu không được phép.

## 11. Thiết bị B: áp dụng tombstone vào Room và lưu cursor cùng transaction

B nhận feed và cần xử lý cả `upsert` lẫn `deleted`. Không chỉ “gọi API xong rồi đổi cursor”, vì mạng và tiến trình có thể ngắt giữa lúc thay dữ liệu và lúc ghi checkpoint.

### 11.1. Thuật toán download

```text
syncChanges(account):
  cursor = Room.syncCursor(account)
  loop:
    page = GET /notes/changes?cursor=cursor

    if 410 CURSOR_EXPIRED:
      perform full rebootstrap using authoritative server snapshot
      reconcile local pending operations first
      return

    Room.withTransaction {
      for change in page.changes in server order:
        if change.kind == "deleted":
          if local note has pending write:
            preserve local pending intent and record conflict
          else:
            mark local note deleted (or remove from visible cache)
            store last server revision/sequence as needed

        if change.kind == "upsert":
          fetch/apply current payload under version rules
          do not overwrite local pending edit/delete without policy

      write syncCursor(account, page.nextCursor)
    }

    cursor = page.nextCursor
    if !page.hasMore: break
```

**Vì sao cursor cùng transaction?**
- Nếu crash **trước commit**: cả tombstone lẫn cursor chưa cập nhật; tải lại page vẫn đúng.
- Nếu commit thành công: cả note đã xóa và cursor mới đều bền vững.
- Nếu ghi cursor **trước** khi áp dụng tombstone rồi crash: lần chạy sau bỏ qua thay đổi xóa → B còn note cũ mãi.

### 11.2. Minh họa Room transaction khi apply một page

Ví dụ định nghĩa helper trong repository:

```kotlin
package com.example.learning.notes

import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.withTransaction

// Các DAO/entity sau là abstraction cần được khai báo trong database
// production cùng NoteEntity/DeleteOutboxEntity ở mục 8.
interface CursorStore {
    suspend fun read(accountId: String): String?
    suspend fun write(accountId: String, cursor: String)
}

interface LocalSyncMutations {
    // Hàm chỉ ghi tombstone khi note không có operation local pending.
    suspend fun applyRemoteDeletion(change: NoteChangeDto)
    suspend fun applyRemoteUpsert(change: NoteChangeDto)
}

class ChangePageApplier(
    private val database: RoomDatabase,
    private val cursorStore: CursorStore,
    private val local: LocalSyncMutations
) {
    suspend fun apply(
        accountId: String,
        requestedCursor: String?,
        page: ChangePageDto
    ) {
        database.withTransaction {
            // Bảo vệ trường hợp có hai sync worker cùng chạy.
            require(cursorStore.read(accountId) == requestedCursor) {
                "Cursor changed; restart sync with latest cursor"
            }
            for (change in page.changes) {
                when (change.kind) {
                    "deleted" -> local.applyRemoteDeletion(change)
                    "upsert" -> local.applyRemoteUpsert(change)
                    else -> error("Unknown change kind")
                }
            }
            cursorStore.write(accountId, page.nextCursor)
        }
    }
}
```

**Điều kiện để mã này dùng được:** Implementation của `CursorStore` và `LocalSyncMutations` phải dùng **cùng RoomDatabase/transaction**, không gọi sang dịch vụ mạng hay database khác ở bên trong `withTransaction`. Nếu `upsert` cần tải payload, lấy dữ liệu mạng **trước** khi vào transaction, rồi áp dụng những record đã đầy đủ.

Đây là **mẫu kiến trúc**, không phải tất cả Room entity/DAO của ứng dụng. Đối với Android, `database.withTransaction` là API của Room KTX; dependency Room và import phải tương thích phiên bản dự án. `require(...)` trong transaction minh họa việc phát hiện sync song song; ở production nên bắt lỗi race này, đọc lại cursor và chạy một phiên đồng bộ mới thay vì crash UI.

### 11.3. Ngăn “xóa rồi sống lại” do trang cũ

Client nên lưu phiên bản/sequence server cuối đã áp dụng hoặc dựa vào trình tự giao dịch đảm bảo:
- Apply lại `deleted(n-007, v13)` lần thứ hai là **no-op**.
- Một `upsert` **cũ hơn** tombstone v13 không được đặt `isDeleted=false`.
- Một sự kiện **restore**/re-create hợp lệ phải mang ID/version và chính sách server rõ ràng; không suy đoán từ một update cũ.

Lưu ý `"v13"` là **ETag string opaque** theo HTTP; không so sánh lexicographic `"v9" > "v10"`. Nếu cần so sánh số thứ tự, backend phải cung cấp một trường revision numeric có hợp đồng cụ thể hoặc dùng **sequence đã cam kết của feed**, không parse ETag bằng cách xóa ký tự `v` rồi ép số.

### 11.4. Tải thay đổi lúc nào?

Các trigger phổ biến:
- khởi động app và người dùng đăng nhập;
- trở lại foreground;
- người dùng yêu cầu “Đồng bộ”;
- sau khi upload thành công operation local;
- WorkManager theo ràng buộc mạng;
- nhận push FCM, **dùng làm tín hiệu kiểm tra lại** feed, không mặc định push chứa toàn bộ sự kiện hay được giao đúng một lần.

Sử dụng cùng cursor và quy tắc transaction ở mọi trigger. Đừng cho mỗi màn hình Compose tự tạo một đường kéo feed độc lập: dễ gây race và apply sự kiện sai thứ tự.

## 12. Giải quyết xung đột và phân tách quyền sở hữu

### 12.1. B sửa v12 trong khi A xóa v12

```text
T0  Server n-007 revision v12
    A có v12, B có v12

T1  A offline, xóa -> local tombstone + DELETE op(v12)
T2  B online, sửa -> PATCH If-Match v12 -> server v13

T3  A online, DELETE If-Match v12
    -> server trả 412, không xóa ghi chú

T4  A giữ op trạng thái CONFLICT
    -> hiển thị giải thích: "Ghi chú đã đổi ở thiết bị khác"
    -> người dùng chọn giữ bản mới hoặc xác nhận xóa phiên bản mới
```

Không tự động đổi `If-Match` của operation cũ thành v13 rồi gửi lại. Làm vậy biến ý định xóa **bản v12 đã thấy** thành xóa cả những thay đổi B vừa tạo — một quyết định sản phẩm cần được người dùng chấp thuận hoặc được công bố theo chính sách.

### 12.2. A xóa trước, B sửa bản cũ sau

```text
T0  Server n-007 v12
T1  A DELETE v12 -> server tombstone v13
T2  B PATCH v12   -> server 412 / conflict
```

B nên giữ bản chỉnh sửa chưa gửi trong outbox hoặc bản nháp để người dùng giải quyết. **Không dùng upsert để tạo lại n-007 từ cache cũ**, trừ khi API có semantics “restore” được cấp quyền và ghi một event mới.

### 12.3. Cùng note có CREATE/UPDATE/DELETE đang chờ

Một hàng đợi chỉ lưu “DELETE” có thể không đủ nếu note chưa từng đồng bộ. Ví dụ:
- A offline tạo note với ID local `n-temp-1`, outbox còn `CREATE`.
- A xóa nó trước khi có ACK.
- Nếu biết chắc CREATE **chưa bao giờ được gửi**, repository có thể xóa CREATE pending và note local trong **một transaction**.
- Nếu CREATE có thể đã được gửi và server đã commit nhưng ACK bị mất, không được bỏ qua nó. Cần khôi phục kết quả tạo bằng operation ID, sau đó phát DELETE/đảm bảo server nhận hành động cuối.

Với các operation đã có trên server, dùng ID server ổn định, hàng đợi có **thứ tự theo note**, và một chính sách serialize mutation. Đừng gửi `PATCH v12` sau khi đã commit xóa `v13`.

### 12.4. Soft delete, restore và purge

Nếu sản phẩm hỗ trợ thùng rác:
- `DELETE` có thể đưa note vào trash, vẫn giữ metadata tối thiểu;
- `POST /notes/{id}/restore` hoặc một endpoint theo hợp đồng có thể tạo revision/change event mới;
- quy tắc hiển thị “Đã xóa” và “Đã khôi phục” phải nhất quán giữa thiết bị;
- sau retention, có thể purge phần content theo chính sách, nhưng sync cursor cũ cần được phục hồi qua full snapshot.

Nếu sản phẩm yêu cầu **xóa vĩnh viễn**, phải quy định riêng quy trình purge, backup, audit và retention để không để lại dữ liệu cá nhân ngoài yêu cầu. Tombstone cho đồng bộ không đồng nghĩa được phép giữ vô hạn toàn bộ nội dung.

## 13. UX bằng ViewModel và Compose: ẩn ngay nhưng báo đúng trạng thái

Thiết bị A nên phản hồi ngay khi người dùng xóa, kể cả mất mạng. Tuy nhiên, không nên hiện “Đã xóa trên mọi thiết bị” khi operation vẫn ở Room outbox.

### 13.1. Trạng thái rõ ràng

```kotlin
sealed interface DeleteUiState {
    data object Idle : DeleteUiState
    data object QueuedOffline : DeleteUiState
    data object Syncing : DeleteUiState
    data object Synced : DeleteUiState
    data class Conflict(val explanation: String) : DeleteUiState
}
```

Ứng dụng thật có thể có nhiều thao tác đồng thời, nên trạng thái nên được gắn với `noteId`/`operationId`. Enum trên chỉ mô tả giao diện cho **một operation**.

### 13.2. Composable chỉ phát event, không tự gọi DELETE lúc render

```kotlin
package com.example.learning.notes

import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun DeleteNoteAction(
    state: DeleteUiState,
    onDeleteRequested: () -> Unit
) {
    Button(
        onClick = onDeleteRequested,
        enabled = state == DeleteUiState.Idle
    ) {
        Text("Xóa ghi chú")
    }

    when (state) {
        DeleteUiState.Idle -> Unit
        DeleteUiState.QueuedOffline ->
            Text("Đã ẩn trên máy này; sẽ đồng bộ khi có mạng.")
        DeleteUiState.Syncing ->
            Text("Đang gửi yêu cầu xóa...")
        DeleteUiState.Synced ->
            Text("Đã đồng bộ yêu cầu xóa lên server.")
        is DeleteUiState.Conflict ->
            Text(state.explanation)
    }
}
```

Trong `NoteViewModel`, event `onDeleteRequested(noteId)` gọi repository để thực hiện **Room transaction**, rồi nhờ scheduler đánh thức worker:
 
```kotlin
fun onDeleteRequested(noteId: String) {
    viewModelScope.launch {
        val operationId = java.util.UUID.randomUUID().toString()
        val queued = noteDao.requestDelete(noteId, operationId)
        if (queued) {
            scheduler.requestSync()
        }
    }
}
```

Đây là **phần thân hàm minh họa trong ViewModel** có các dependency `noteDao` và `scheduler` đã được inject; không phải một class hoàn chỉnh. `UUID` sinh **một lần cho event này**, sau đó outbox giữ mã. Không sinh UUID mới bên trong retry worker.

Một bản production còn cần xử lý kết quả `queued == false`, disable thao tác hai lần trên cùng note, lưu thông báo vào UI state, xử lý đăng nhập/đổi tài khoản và trạng thái server trả 412.

### 13.3. Những câu UX cần phân biệt

| Trạng thái thật | Câu hiển thị hợp lý | Câu không nên dùng |
| --- | --- | --- |
| Room đã ẩn, chưa có mạng | “Đã ẩn trên thiết bị; chờ đồng bộ” | “Đã xóa trên mọi thiết bị” |
| Worker đang thử | “Đang đồng bộ xóa…” | “Chắc chắn đã hoàn tất” |
| Server trả 204 | “Đã xóa trên server” | “Mọi thiết bị đã nhận” |
| Device B đã kéo tombstone | B không hiện note, UI phản ánh DB mới | “Xóa local của A cũng đủ” |
| Server trả 412 | “Ghi chú đã đổi ở nơi khác, cần xác nhận” | “Đã xóa thành công” |
| Token hết hạn | “Đăng nhập lại để hoàn tất đồng bộ” | “Mất ghi chú; hãy xóa lại” |

**Tránh xóa nhầm do recomposition:** Compose chỉ đọc Room/StateFlow rồi render. Không đặt `api.deleteNote(...)` hoặc `repository.deleteLocally(...)` trong thân composable hay một `LaunchedEffect` chạy khi màn hình xuất hiện.

## 14. Bảo mật và đa tài khoản

Xóa ghi chú là thao tác thay đổi dữ liệu có tác động lớn. Hợp đồng cần bảo vệ ở **cả client lẫn server**:

1. **Server kiểm tra quyền trên mọi request:** `noteId` không đủ chứng minh quyền sở hữu. Truy vấn note phải giới hạn theo user/tenant từ token xác thực.
2. **Không suy đoán quyền theo ID:** biết hoặc đoán ID ghi chú của người khác không được phép xóa nó, đọc tombstone hoặc khám phá metadata.
3. **Cursor theo tài khoản:** token cursor của A không được dùng để kéo thay đổi của B; server kiểm tra scope trên mỗi page.
4. **Outbox có owner:** mỗi operation nên mang `accountId` (hoặc nằm trong database độc lập theo tài khoản), không được gửi với token của tài khoản khác sau logout/login.
5. **Logout và chuyển tài khoản:** quyết định rõ giữ outbox mã hóa tách người dùng, xóa local theo chính sách, hoặc buộc đồng bộ trước logout. Không trộn dữ liệu hai tài khoản.
6. **HTTPS:** dùng TLS, không hardcode bearer token, không log nội dung ghi chú hoặc access token.
7. **Tombstone tối giản:** không đưa `content` cũ vào feed deleted nếu B chỉ cần ID để ẩn note.
8. **Idempotency scope:** key phải bị ràng buộc với user/tenant và request fingerprint, tránh cho phép key của tài khoản này thao túng tài khoản khác.
9. **Retention:** mô tả thời gian giữ tombstone/change log và cách recovery khi thiết bị lâu ngày không đồng bộ.

Nếu có nhiều thành viên cùng sửa một ghi chú **được chia sẻ**, phân quyền phải xét **vai trò** (owner/editor/viewer), việc thu hồi chia sẻ và phạm vi feed theo workspace. Xóa tài nguyên cá nhân khác với “gỡ ghi chú khỏi danh sách của tôi” — contract phải phân biệt hai nghiệp vụ.

## 15. Kiểm thử contract và tích hợp đa thiết bị

### 15.1. Bộ test phía server

| Test | Gửi request | Kết quả mong đợi |
| --- | --- | --- |
| Xóa hợp lệ | DELETE n-007 ETag v12, op1 | 204, note thành deleted, **một** event mới |
| Retry cùng op | Gửi lại cùng op1 và fingerprint | Trả kết quả idempotent, **không** ghi event thứ hai |
| Key trùng nhưng payload khác | op1, noteId/If-Match khác | 409 hoặc lỗi contract tương đương |
| ETag cũ | Current v13, If-Match v12, op mới | 412, không xóa |
| Thiếu token | DELETE không Authorization | 401 |
| Không đủ quyền | User B xóa note của A | 403/404 theo chính sách, không lộ dữ liệu |
| Note không tồn tại | DELETE ID chưa từng được cấp | 404 theo contract mẫu |
| Xóa đồng thời | Hai requests cùng base revision | Một commit hợp lệ, kết quả request còn lại theo idempotency/ETag |
| Ghi note và log | Giả lập lỗi ghi log trong transaction | **Rollback cả xóa**, không để note mất mà B không được báo |
| Cursor cũ quá retention | GET changes với token đã hết hạn | 410, client rebootstrap |
| Phân trang có commit đồng thời | Xóa khi client đang lấy page | Không bỏ sót event trên những page sau |

**Điều quan trọng:** Test phải xác nhận **số event** và trạng thái thật trong database backend, không chỉ HTTP status code.

### 15.2. Unit test Kotlin: local delete và outbox phải nhất quán

Có thể dùng **Room in-memory database trong test** để xác minh:
- Ghi chú ban đầu `isDeleted = false`, UI Flow có nó.
- Gọi `requestDelete("n-007", "op-1")` → note `isDeleted=true`, có đúng một DeleteOutboxEntity.
- Gọi xóa note đó lần hai → trả false, outbox **không tăng**.
- Ép lỗi insert operation (ví dụ trùng primary key) → transaction rollback, trạng thái note không bị chuyển sang deleted một cách nửa vời.
- Sau khi Worker gặp lỗi mạng, record outbox vẫn ở trạng thái PENDING.

Test cần kết hợp `runTest` với Room test infrastructure phù hợp, tránh dùng `Thread.sleep` để “chờ” Flow. Đối với những phép thử cần truy cập database trên thiết bị, dùng `androidTest` và `Room.inMemoryDatabaseBuilder`.

### 15.3. Unit test thuật toán apply tombstone

Một hàm thuần có thể xác nhận quy tắc không để bản ghi cũ ghi đè tombstone đã apply:

```kotlin
data class NoteSyncVersion(
    val lastAppliedSequence: Long,
    val isDeleted: Boolean
)

fun applyDeleteVersion(
    current: NoteSyncVersion,
    incomingSequence: Long
): NoteSyncVersion =
    if (incomingSequence <= current.lastAppliedSequence) {
        current
    } else {
        current.copy(
            lastAppliedSequence = incomingSequence,
            isDeleted = true
        )
    }
```

Test JUnit:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NoteDeletionRuleTest {
    @Test
    fun newerDeleteHidesNote() {
        val current = NoteSyncVersion(2047, isDeleted = false)
        assertEquals(
            NoteSyncVersion(2048, isDeleted = true),
            applyDeleteVersion(current, 2048)
        )
    }

    @Test
    fun repeatedTombstoneIsIdempotent() {
        val deleted = NoteSyncVersion(2048, isDeleted = true)
        assertEquals(deleted, applyDeleteVersion(deleted, 2048))
        assertEquals(deleted, applyDeleteVersion(deleted, 2047))
    }
}
```

Đây là **hàm quy tắc cục bộ** để test thứ tự sự kiện, không phải thay thế toàn bộ chính sách conflict, phân trang hoặc Room transaction. `sequence` chỉ được so sánh trong **cùng feed scope** và sau khi contract đã bảo đảm tính thứ tự; không mang sequence của tài khoản A so với B như các con số toàn cục tùy ý.

### 15.4. Kiểm thử hai thiết bị không cần hai điện thoại thật

Dùng một backend thử nghiệm với **hai client stores độc lập** (ví dụ hai Room in-memory DB hoặc hai emulator đăng nhập cùng tài khoản):
1. Đồng bộ cho A và B để cả hai có note n-007 v12.
2. Tắt mạng ở A; bấm Xóa. A không thấy note, B vẫn có note.
3. Bật lại mạng A; worker gửi DELETE v12 op1.
4. Backend trả 204 và ghi đúng một event deleted v13 seq2048.
5. B kéo feed từ cursor trước đó; n-007 biến mất.
6. Gửi lại operation op1 (giả lập ACK mất); backend vẫn giữ **một tombstone**.
7. B áp dụng lại cùng page; note vẫn bị ẩn và cursor không nhảy sai.
8. Cho B giữ bản chỉnh sửa v12 rồi gửi lên server **sau** khi A xóa; server không cho bản cũ tạo lại note.
9. Giả lập B offline quá thời gian retention, server trả 410 và B khởi động full resync.
10. Kiểm tra đăng xuất A, đăng nhập tài khoản khác và xác nhận outbox/cursor không bị trộn dữ liệu.

### 15.5. Test với mock web server và WorkManager

Đối với Android:
- Dùng `MockWebServer` hoặc backend test để điều khiển 204, 412, 429, 500 và mất kết nối sau khi server đã commit.
- Dùng `WorkManagerTestInitHelper`/WorkManager testing APIs để kiểm tra lập lịch, constraint, retry mà không phụ thuộc vào mạng thật.
- Dùng Compose UI test xác nhận màn hình không hiển thị note sau khi Room đánh dấu deleted, và không tự gọi DELETE khi recomposition.
- Dùng test transaction và database độc lập để kiểm tra checkpoint cursor.

Đừng khẳng định chỉ vì unit test UI pass thì server đã có bảo đảm idempotency; cần **contract/integration test phía backend** cho các bất biến transaction và change log.

## 16. Bài tập thực hành: xóa ghi chú n-007 trên A và nhận trên B

**Bối cảnh:** Ứng dụng học Android lưu ghi chú về Kotlin và Jetpack Compose. Một người dùng có điện thoại A, máy tính bảng B và thiết bị C lâu ngày không online.

**Dữ kiện cố định của bài:**

| Trường | Giá trị |
| --- | --- |
| Tài khoản | `user-42` |
| Note | `n-007`, nội dung “Ôn tập Coroutine” |
| Server trước khi xóa | ETag `"v12"`, change sequence hiện tại `2047` |
| A và B ban đầu | Cùng có note n-007 v12 |
| Cursor của B | `c-2047` |
| A bấm Xóa trong lúc offline | `2026-12-15T08:00:00Z` |
| Operation ID được lưu vào Room A | `op-del-n-007-01` |
| A kết nối lại, server commit | `2026-12-15T08:05:00Z` |
| Server sau xóa | ETag `"v13"`; change sequence `2048` |
| Retention change log giả định | **30 ngày** |
| Thiết bị C offline | **45 ngày** |

Tất cả thời gian trong bảng dùng **UTC**, không phải giờ hiển thị theo locale Việt Nam.

### 16.1. Đề bài

1. Vẽ sơ đồ **A → Room outbox → WorkManager → API DELETE → backend change log → API changes → B**.
2. Khai báo request HTTP DELETE có `If-Match` và `Idempotency-Key`, không kèm body; mô tả điều kiện server gửi 204.
3. Viết response JSON của `GET /v1/notes/changes?cursor=c-2047` có một event xóa n-007, version v13, sequence 2048.
4. Thêm một bảng `deletion_outbox` trong Room và transaction sao cho việc ẩn note trên A và ghi operation diễn ra **cùng lúc**.
5. Viết repository/scheduler để gửi operation khi có mạng. Khi request timeout sau server commit, retry **cùng op-del-n-007-01**.
6. Triển khai thuật toán B apply tombstone, lưu cursor mới cùng một Room transaction; kiểm tra B không còn hiển thị note trong danh sách.
7. Kiểm tra khi B nhận cùng page hai lần: kết quả không thay đổi.
8. Viết test backend xác nhận retry operation chỉ có **một event deleted**, và test server ngăn `PATCH v12` từ thiết bị cũ sau xóa.
9. Giả lập thiết bị C offline 45 ngày. Giải thích vì sao cursor của C có thể bị 410 và cần full snapshot/rebootstrap theo contract.
10. Thiết kế ít nhất hai trạng thái UI Compose khác nhau: **đã ẩn trên A nhưng chờ đồng bộ** và **server đã xác nhận xóa**.
11. Trình bày cách xử lý trường hợp B sửa note thành v13 **trước** khi A gửi DELETE với `If-Match "v12"`: server phải trả gì, A có được tự động xóa v13 không?
12. Giải thích cách phân tách dữ liệu sync của `user-42` nếu người dùng đăng xuất và đăng nhập tài khoản khác trên cùng máy.

### 16.2. Tiêu chí tự đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Hợp đồng xóa | DELETE có ID note, auth, version và operation ID |
| Offline-first | Room ẩn note + ghi outbox trong **một transaction** |
| Idempotency | Cùng operation retry không tạo event thứ hai |
| Sync feed | Có event `kind=deleted` và cursor mới, không chỉ thiếu note trong danh sách |
| Cross-device | B áp dụng tombstone vào database cục bộ và cập nhật UI |
| Checkpoint | Cursor chỉ cập nhật sau khi toàn trang áp dụng thành công |
| Conflict | PATCH/DELETE dựa trên version cũ không âm thầm ghi đè thay đổi mới |
| Retry | Phân biệt 204/412/401/429/5xx/timeout |
| Retention | Cursor hết hạn cần full resync, không bỏ qua tombstone |
| Security | Quyền sở hữu note và dữ liệu outbox/cursor theo tài khoản |
| UX | Không báo “mọi thiết bị đã xóa” chỉ vì A ẩn local |
| Test | Có backend contract test và multi-client replay/restart test |

### 16.3. Gợi ý đối chiếu sau khi tự thực hiện

Response tối thiểu có thể là:

```json
{
  "changes": [
    {
      "kind": "deleted",
      "noteId": "n-007",
      "revision": "v13",
      "sequence": 2048,
      "deletedAt": "2026-12-15T08:05:00Z"
    }
  ],
  "nextCursor": "c-2048",
  "hasMore": false
}
```

Ở A, outbox có **một** hàng với `operationId=op-del-n-007-01`, `noteId=n-007` và `baseEtag="v12"` trước khi upload. Sau 204 và Room ack, hàng đó được xóa/chuyển sang trạng thái đã xử lý. Ở B, sau khi apply delta và commit cursor, note n-007 **không** xuất hiện trong query visible notes.

**Trường hợp B sửa trước A xóa:** nếu backend v13 là **bản sửa sống**, request A dùng ETag v12 phải nhận **412**; đây **không** phải tình huống server đã xóa thành v13. Đừng cộng dồn hai tình huống độc lập thành một sequence test. Với bài tự kiểm tra, giải từng nhánh riêng để không nhầm revision.

### 16.4. Mở rộng

- Tạo một operation `RESTORE` có version mới và event riêng, nêu khi nào người dùng được phép khôi phục.
- Mô phỏng ACK mạng bị mất **sau** khi server commit, rồi restart app để chắc outbox vẫn chứa đúng operation ID.
- Thiết kế logic xử lý note **chưa từng upload**, có pending CREATE và DELETE; tránh để một bản ghi sống lại nếu CREATE ACK đến trễ.
- Thêm push notification như tín hiệu gọi `GET /changes`; không dùng push làm nguồn event duy nhất.

## 17. Câu hỏi tự kiểm tra

**1. Vì sao chỉ xóa hàng Room trên A chưa đủ?**  
Vì B vẫn giữ cache cũ và server không nhận ý định xóa. Cần operation gửi lên server và một feed để B nhận tombstone.

**2. Tombstone có phải giữ toàn bộ nội dung cũ không?**  
Không. Thường chỉ cần ID, revision, thứ tự và metadata tối thiểu. Chính sách purge nội dung và retention phải được thiết kế riêng.

**3. DELETE idempotent có nghĩa mọi lần gọi đều trả 204 giống nhau không?**  
Không. Idempotency theo HTTP nói về **hiệu quả dự kiến trên server**, không buộc status code của các lần lặp giống nhau.

**4. Tại sao ví dụ dùng Idempotency-Key khi DELETE vốn là idempotent?**  
Để backend nhận ra cùng một **operation logic**, không ghi trùng event/audit ngoài ý muốn và trả ACK đáng tin khi response cũ bị mất.

**5. Nếu If-Match không khớp ETag, mã HTTP phù hợp là gì?**  
`412 Precondition Failed`; không tự động lấy ETag mới rồi xóa nội dung vừa được sửa nếu chưa có chính sách/đồng ý.

**6. Vì sao server phải ghi trạng thái xóa và change event trong cùng transaction?**  
Nếu chỉ xóa note mà không ghi event do crash, các thiết bị khác có thể không bao giờ biết việc xóa.

**7. Tại sao client không thể suy ra note bị xóa chỉ vì không nằm trong một trang GET?**  
Vì nó có thể thuộc trang khác, kết quả lọc, phân quyền hoặc bộ cache không đầy đủ. Cần tombstone hoặc snapshot có tính đầy đủ được xác nhận.

**8. Cursor có nên tự tạo từ giờ thiết bị không?**  
Không. Cursor phải theo thứ tự/phiên dữ liệu mà backend bảo đảm; đồng hồ thiết bị có thể sai và có các thay đổi cùng timestamp.

**9. Nếu B crash sau khi ghi cursor nhưng trước khi apply tombstone thì sao?**  
B sẽ bỏ qua event xóa ở lần sync tiếp. Vì vậy apply event và lưu cursor phải **cùng transaction**.

**10. WorkManager có bảo đảm DELETE chỉ được gửi đúng một lần không?**  
Không. Worker có thể được retry; cần outbox bền vững, request idempotent và backend kiểm soát thực thi.

**11. Nếu B gửi PATCH v12 sau khi server đã xóa note thành v13, có nên cho tạo lại note không?**  
Không theo hợp đồng mẫu. Server từ chối điều kiện phiên bản cũ; khôi phục cần thao tác và chính sách riêng.

**12. Nếu một thiết bị offline 45 ngày trong khi change log giữ 30 ngày?**  
Server có thể trả 410 cho cursor cũ; client phải thực hiện full resync có hòa giải pending local operations.

**13. Nếu người dùng đổi tài khoản trên cùng điện thoại, có thể dùng outbox/cursor cũ không?**  
Không. Chúng gắn với account; không được phát operation của một tài khoản dưới token của tài khoản khác.

**14. Khi A nhận 204, có thể kết luận B đã nhận tombstone chưa?**  
Chưa. 204 xác nhận server đã commit theo contract; B chỉ nhận sau khi đồng bộ hoặc một quy trình có ACK từ B riêng.

**15. Trong Compose, tại sao không gửi DELETE khi note biến mất khỏi danh sách render?**  
Vì render/recomposition có thể lặp, và việc dữ liệu không có trong UI không phải event xóa mới. Yêu cầu xóa phải xuất phát từ hành động người dùng hoặc một luồng nghiệp vụ được quản lý.

## 18. Tài liệu tham khảo chính thức

- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn dữ liệu cục bộ, lazy writes, outbox/queues, WorkManager và đồng bộ khi mạng thay đổi.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): repository, source of truth và ranh giới UI/data.
- [Android Developers — Room @Transaction API](https://developer.android.com/reference/kotlin/androidx/room/Transaction): bảo đảm nhiều thao tác DAO cùng thành công hoặc rollback.
- [Android Developers — RoomDatabase.withTransaction](https://developer.android.com/reference/kotlin/androidx/room/RoomDatabase): thực hiện transaction với coroutine/Room.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): công việc bền vững, ràng buộc mạng và retry.
- [Android Developers — Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work và các chính sách `KEEP`, `APPEND`, `APPEND_OR_REPLACE`.
- [Android Developers — Observe UI state with Lifecycle](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state và xử lý sự kiện người dùng.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): `DELETE`, idempotency, 200/202/204, `If-Match` và 412.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0): mô tả path, parameter, authentication, response và schema.
- [Android Developers — Test your workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): công cụ kiểm thử WorkManager.
- [Android Developers — App security best practices](https://developer.android.com/privacy-and-security/security-best-practices): bảo vệ dữ liệu và thông tin xác thực của ứng dụng.

**Điều cần ghi nhớ:** **Muốn thiết bị khác biết một ghi chú đã bị xóa, hợp đồng API phải truyền được chính sự kiện xóa.** Android ghi ý định xóa vào **Room + outbox trong một transaction**; WorkManager gửi DELETE có version và operation ID; server ghi **tombstone + change event atomically**; thiết bị khác kéo **delta theo cursor**, áp dụng tombstone vào Room và cập nhật cursor sau khi commit. Thiết kế này chỉ đúng khi đồng thời xét retry, conflict, retention, bảo mật đa tài khoản và UX phân biệt xóa cục bộ với đồng bộ hoàn tất.


