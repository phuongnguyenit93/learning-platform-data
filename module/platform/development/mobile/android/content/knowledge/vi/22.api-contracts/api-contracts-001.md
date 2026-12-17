# Thiết kế tài nguyên ghi chú và thao tác đọc ghi với máy chủ

> **Học phần:** Hợp đồng API  
> **Bối cảnh:** Module `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, quản lý màn hình qua ViewModel và luồng dữ liệu, lưu ghi chú vào Room, hỗ trợ mất mạng và đồng bộ bằng WorkManager. Bài này tập trung vào **hợp đồng giao tiếp giữa ứng dụng Android và máy chủ**: định nghĩa tài nguyên ghi chú, phương thức HTTP, JSON, mã trạng thái, tính nhất quán và các quy tắc giúp client hoạt động ổn định.

## 1. Tình huống: cùng một ghi chú trên điện thoại và máy chủ

Người dùng tạo ghi chú “Chuẩn bị bài Kotlin” khi có mạng; một lúc sau họ đổi tiêu đề và nội dung ở chế độ offline. Ứng dụng vẫn phải hiển thị bản vừa sửa. Khi mạng trở lại, tác vụ nền sẽ gửi thay đổi lên server. Nếu người dùng cũng sửa ghi chú đó trên thiết bị khác, API phải cung cấp cách nhận biết **hai phiên bản xung đột**, thay vì âm thầm ghi đè.

Hệ thống có hai phía:

- **Android client:** Compose phát thao tác, ViewModel điều phối, Room lưu dữ liệu cục bộ và WorkManager lập lịch đồng bộ.
- **Server:** xác thực người dùng, lưu tài nguyên ghi chú, trả JSON, kiểm tra phiên bản và cung cấp quy tắc nhất quán khi client gọi lặp.

Một hợp đồng API tốt cho phép cả hai bên trả lời chính xác:

1. Tài nguyên `note` được nhận diện bằng gì?
2. Đọc một ghi chú hay danh sách ghi chú qua endpoint nào?
3. Tạo, sửa, xóa ghi chú khác nhau như thế nào?
4. Server trả gì khi thành công, không tìm thấy, sai dữ liệu, mất quyền hoặc xung đột?
5. Khi mạng chập chờn, client có được gửi lại yêu cầu mà không tạo dữ liệu trùng không?
6. Khi hai thiết bị sửa cùng tài nguyên, client nhận biết và xử lý ra sao?

> Các endpoint, ID, giá trị JSON và quy tắc bên dưới là **một bản thiết kế minh họa nhất quán cho ứng dụng ghi chú**, không phải mô tả một máy chủ đã được triển khai. Client và server phải thống nhất hợp đồng cụ thể trước khi viết mã sản xuất.

## 2. Phân biệt tài nguyên, biểu diễn và thao tác

**Tài nguyên (resource)** là thực thể nghiệp vụ được nhận diện độc lập: một ghi chú. **Biểu diễn (representation)** là dữ liệu JSON server trả tại một thời điểm. **Thao tác** là hành động HTTP trên tài nguyên đó.

Ví dụ một ghi chú có ID máy chủ `note_845`:

```text
Tập hợp tài nguyên:     /v1/notes
Tài nguyên cụ thể:      /v1/notes/note_845
Biểu diễn:             JSON chứa id, title, body, timestamps, version...
Thao tác:              GET / POST / PATCH / DELETE
```

Đường dẫn tập hợp dùng danh từ số nhiều `notes` thay vì những tên như `/createNote` hay `/deleteNote`. **HTTP method** cho biết ý định thao tác:

```mermaid
flowchart LR
    C["Android: ViewModel / Repository"] --> H["HTTPS API /v1/notes"]
    H --> L["Kiểm tra auth, quyền, validation"]
    L --> D["Dữ liệu ghi chú phía server"]
    D --> H
    H --> C
    R["Room: dữ liệu local"] <--> C
    W["WorkManager: đồng bộ"] --> C
```

Không phải mọi API đều buộc theo một phong cách REST thuần túy. Tuy nhiên, một thiết kế tài nguyên nhất quán giúp client dễ dự đoán đường dẫn, status code và quy tắc retry.

## 3. Định nghĩa biểu diễn JSON của ghi chú

Trong ví dụ này, server là nơi phát hành `id` ổn định như `note_845`. Android cũng tạo `clientId` kiểu UUID khi ghi chú được tạo offline; nó hỗ trợ ánh xạ và chống tạo trùng khi đồng bộ.

```json
{
  "id": "note_845",
  "clientId": "5aa4e1b1-878f-4fb9-8a5a-51ae9c1140b3",
  "title": "Chuẩn bị bài Kotlin",
  "body": "Ôn coroutine và Flow.",
  "archived": false,
  "version": 7,
  "createdAt": "2026-12-15T08:30:00Z",
  "updatedAt": "2026-12-15T09:15:00Z"
}
```

| Trường | Kiểu | Do ai quyết định? | Ý nghĩa |
|---|---|---|---|
| `id` | `string` | Server | Định danh tài nguyên phía máy chủ, không suy từ vị trí danh sách. |
| `clientId` | `string` UUID | Client lúc tạo | Định danh ổn định của thao tác tạo, được server lưu/tra cứu để liên kết bản local. |
| `title` | `string` | Người dùng, server kiểm tra | Tiêu đề; cần giới hạn độ dài/quy tắc hợp lệ. |
| `body` | `string` | Người dùng, server kiểm tra | Nội dung ghi chú, có thể rỗng theo quy tắc sản phẩm. |
| `archived` | `boolean` | Hành động nghiệp vụ | Ghi chú đã được đưa vào lưu trữ hay chưa. |
| `version` | `integer` | Server | Phiên bản tài nguyên, tăng theo quy tắc server khi có thay đổi. |
| `createdAt` | chuỗi thời gian RFC 3339 | Server | Thời điểm tạo, có múi giờ rõ ràng. |
| `updatedAt` | chuỗi thời gian RFC 3339 | Server | Thời điểm chỉnh sửa đã được server chấp nhận. |

**Các quyết định thiết kế quan trọng:**

- `id` và `clientId` có mục đích **khác nhau**. Một ghi chú tạo offline chưa có `serverId` nhưng vẫn có `clientId` trong Room.
- `createdAt`/`updatedAt` là thông tin hiển thị và sắp xếp, **không nên chỉ dựa vào đồng hồ thiết bị** để giải quyết tranh chấp.
- `version` không phải số lần client bấm Lưu. Server định nghĩa cách tăng version và phát thông tin kiểm soát đồng thời.
- Mã ký tự UTF-8; JSON nên giữ ký tự tiếng Việt nguyên vẹn. Giới hạn kích thước body, ký tự điều khiển và nội dung hợp lệ phải ghi rõ trong contract.
- Ghi chú thuộc về tài khoản/người dùng; quyền truy cập **không được suy từ việc đoán đúng ID**.

### Quy tắc validation minh họa

Để hai phía kiểm thử cùng kỳ vọng, bản hợp đồng giả định:

- `title`: sau khi loại bỏ khoảng trắng đầu/cuối thì không rỗng; tối đa **200 Unicode code points** theo quy tắc được server công bố.
- `body`: có thể rỗng; tối đa **50.000 UTF-8 bytes** trong ví dụ.
- `clientId`: phải là UUID hợp lệ và ổn định cho một lần tạo logical note.
- `archived`: chỉ chấp nhận Boolean.
- Client không được gửi giá trị tùy ý cho `version`, `createdAt` hoặc `updatedAt` để ép server chấp nhận.

Đây là **giả định sản phẩm dùng trong bài**, không phải ngưỡng chung của REST. Cần định nghĩa phép chuẩn hóa Unicode và cách đếm độ dài cụ thể để Android/server không đánh giá khác nhau; validation ở client nhằm trải nghiệm, **server vẫn là nơi kiểm tra cuối cùng**.

## 4. Danh sách endpoint và hành vi mong đợi

Đề xuất contract `/v1`:

| Method | Endpoint | Mục đích | Kết quả thành công phổ biến |
|---|---|---|---|
| `GET` | `/v1/notes` | Lấy một trang danh sách; lọc/sắp xếp qua query. | `200 OK` + JSON trang dữ liệu |
| `GET` | `/v1/notes/{id}` | Đọc một ghi chú đang được phép truy cập. | `200 OK` + JSON ghi chú |
| `POST` | `/v1/notes` | Tạo ghi chú; server cấp ID. | `201 Created`, `Location`, JSON |
| `PATCH` | `/v1/notes/{id}` | Thay đổi các trường được gửi của ghi chú. | `200 OK` + JSON mới |
| `DELETE` | `/v1/notes/{id}` | Xóa ghi chú theo chính sách server. | `204 No Content` |
| `GET` | `/v1/notes/changes` (tùy chọn nâng cao) | Đọc thay đổi/tombstone phục vụ đồng bộ nhiều thiết bị. | `200 OK` + danh sách thay đổi/cursor |

Đường dẫn `{id}` luôn là **server ID**; trong ví dụ không được gửi `localId` nội bộ Room vào đó. Người dùng có thể chưa được xác thực, thiếu quyền, gửi dữ liệu sai hoặc làm việc với một version đã cũ; endpoint phải trả status code rõ thay vì luôn `200`.

**Quy tắc tên tài nguyên:**

- Giữ một biểu diễn nhất quán giữa các endpoint.
- Không rò rỉ dữ liệu tài khoản khác dù ID có thể đoán.
- Không đưa access token vào query string.
- Tách API version khỏi version của từng bản ghi: `/v1` là thế hệ contract, `version: 7` là phiên bản của **một note**.

## 5. GET /v1/notes — danh sách, lọc và phân trang

Lấy một trang danh sách:

```http
GET /v1/notes?limit=20&archived=false HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "note_845",
      "clientId": "5aa4e1b1-878f-4fb9-8a5a-51ae9c1140b3",
      "title": "Chuẩn bị bài Kotlin",
      "body": "Ôn coroutine và Flow.",
      "archived": false,
      "version": 7,
      "createdAt": "2026-12-15T08:30:00Z",
      "updatedAt": "2026-12-15T09:15:00Z"
    }
  ],
  "nextCursor": "eyJwb3MiOiJuZXh0In0"
}
```

Đây là JSON đặt trong phần thân phản hồi HTTP để minh họa; các trường khác có thể tồn tại tùy contract. Token ví dụ `nextCursor` là **opaque**: client không giải mã hay tự sửa nó.

### Quy ước phân trang nên viết rõ

1. `limit` mặc định 20, tối đa 100 (giả định ví dụ).
2. `cursor` nhận đúng chuỗi server trả ở `nextCursor`; `null` nghĩa là hết trang.
3. Bộ lọc như `archived` và thứ tự sort phải giữ **nhất quán** giữa các lần lấy trang. Nếu bộ lọc đổi, bắt đầu lại từ trang đầu, không dùng cursor của bộ lọc cũ.
4. Server có thể dùng thứ tự `updatedAt DESC, id DESC` để phân xử các bản ghi cùng timestamp. Cursor phải thể hiện vị trí/snapshot theo semantics server công bố.
5. Dữ liệu có thể đổi giữa các lần phân trang; client phải **deduplicate theo id** và chuẩn bị cho thay đổi. Cursor không tự bảo đảm một ảnh chụp bất biến nếu server không cam kết snapshot isolation.

**Không nên trả mọi ghi chú trong một response** khi người dùng có hàng chục nghìn bản ghi. Phân trang giúp giảm bộ nhớ, độ trễ và tải mạng.

Trong ứng dụng Android, danh sách từ server thường được đồng bộ vào Room. UI thu thập Room Flow hoặc qua Paging + RemoteMediator nếu sản phẩm cần dữ liệu phân trang hai nguồn. **Không** yêu cầu Compose gọi GET mỗi lần recomposition.

## 6. GET /v1/notes/{id} — chi tiết và ETag

Request:

```http
GET /v1/notes/note_845 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "note-845-v7"

{
  "id": "note_845",
  "clientId": "5aa4e1b1-878f-4fb9-8a5a-51ae9c1140b3",
  "title": "Chuẩn bị bài Kotlin",
  "body": "Ôn coroutine và Flow.",
  "archived": false,
  "version": 7,
  "createdAt": "2026-12-15T08:30:00Z",
  "updatedAt": "2026-12-15T09:15:00Z"
}
```

`ETag` là **validator** của một biểu diễn tài nguyên. Trong ví dụ dùng **strong ETag** `"note-845-v7"` để kiểm tra phiên bản trước khi sửa/xóa. ETag không bắt buộc bằng chuỗi `version`; format ETag do server phát, client cần lưu và trả lại **nguyên văn**, không tự ghép chuỗi.

### Đọc có điều kiện

Nếu client có một biểu diễn lưu gần đây, có thể gửi:

```http
GET /v1/notes/note_845 HTTP/1.1
If-None-Match: "note-845-v7"
```

Nếu biểu diễn chưa đổi, server có thể trả `304 Not Modified` **không có body mới**. Cơ chế này phù hợp khi hệ thống có quy tắc cache rõ ràng; client vẫn phải bảo vệ nội dung cá nhân và xử lý cache miss. `304` không có nghĩa ghi chú đã mất.

Trong bài, header `Cache-Control: private, no-store` minh họa chính sách thận trọng cho dữ liệu riêng tư; nếu server bật cache có kiểm soát, phải thống nhất điều kiện và cách lưu trên thiết bị. Dù có HTTP cache hay không, **Room** vẫn là nguồn dữ liệu bền vững của màn hình offline-first.

## 7. POST /v1/notes — tạo tài nguyên và chống tạo trùng

Tạo ghi chú không chỉ là “gửi JSON”. Phải thiết kế cho tình huống **server đã ghi thành công nhưng phản hồi bị mất do mạng ngắt**.

Request tạo mới:

```http
POST /v1/notes HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 5aa4e1b1-878f-4fb9-8a5a-51ae9c1140b3

{
  "clientId": "5aa4e1b1-878f-4fb9-8a5a-51ae9c1140b3",
  "title": "Chuẩn bị bài Kotlin",
  "body": "Ôn coroutine và Flow."
}
```

Server trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/notes/note_845
ETag: "note-845-v1"

{
  "id": "note_845",
  "clientId": "5aa4e1b1-878f-4fb9-8a5a-51ae9c1140b3",
  "title": "Chuẩn bị bài Kotlin",
  "body": "Ôn coroutine và Flow.",
  "archived": false,
  "version": 1,
  "createdAt": "2026-12-15T08:30:00Z",
  "updatedAt": "2026-12-15T08:30:00Z"
}
```

### Tại sao cần hai ID?

- `clientId` được tạo **ngay lúc người dùng tạo note offline** và lưu trong Room.
- `id` chỉ được biết sau khi server tạo thành công; nó dùng cho URL của tài nguyên từ đó về sau.
- Client gắn `serverId = "note_845"` vào bản ghi local có cùng `clientId`, **không** tạo một note mới thứ hai trong Room.

### Ý nghĩa của Idempotency-Key

`POST` theo HTTP **không tự có tính idempotent**. Nếu phản hồi `201` bị mất, client không biết request có được xử lý hay chưa. Gửi POST lại tùy tiện có thể tạo bản sao.

Trong **hợp đồng minh họa này**, server hỗ trợ header `Idempotency-Key` và bảo đảm:

1. Cùng user, cùng key và cùng nội dung canonical của yêu cầu tạo → không tạo tài nguyên thứ hai; trả lại kết quả đã được ghi nhận theo chính sách hợp đồng.
2. Cùng key nhưng **payload khác** → trả lỗi xung đột (ví dụ `409`), không âm thầm tạo lại.
3. Server lưu kết quả/dấu vết dedup trong một khoảng thời gian được công bố; client và server cần thống nhất **retention**, đặc biệt với thiết bị có thể offline lâu ngày.
4. Ràng buộc duy nhất theo `(user, clientId)` có thể là lớp bảo vệ bổ sung khi idempotency record hết hạn.

**Lưu ý:** `Idempotency-Key` chỉ hữu ích khi server **thật sự thực hiện** quy tắc này; thêm header ở Android không khiến mọi server tự chống trùng.

**Bất biến quan trọng khi retry:** không dùng cùng key để gửi một payload đã chỉnh khác trước. Sau khi tạo lần đầu, cố định payload của thao tác create cần retry; các thay đổi mới của người dùng phải được ghi thành thao tác update **tiếp theo** hoặc xử lý bằng cơ chế version/sync có chủ đích.

## 8. PATCH /v1/notes/{id} — sửa có điều kiện để tránh ghi đè

Giả sử Android đã đọc bản `version = 7` và nhận ETag `"note-845-v7"`. Người dùng sửa tiêu đề. Một thiết bị khác có thể đã cập nhật ghi chú trước đó; cần kiểm soát ghi đồng thời.

Request:

```http
PATCH /v1/notes/note_845 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
If-Match: "note-845-v7"

{
  "title": "Chuẩn bị bài Kotlin nâng cao"
}
```

**Quy ước PATCH của API ví dụ** (phải được công bố cụ thể, vì `application/json` một mình không chuẩn hóa patch semantics):

- Chỉ các trường xuất hiện trong request được cập nhật; trường **vắng mặt** giữ nguyên.
- `title` nếu xuất hiện phải là chuỗi không rỗng hợp lệ.
- `body` nếu xuất hiện là chuỗi, có thể rỗng theo validation.
- `archived` nếu xuất hiện phải là Boolean.
- `null` cho những trường này là **không hợp lệ**, không được hiểu mặc nhiên là xóa.
- Không cho sửa `id`, `clientId`, `createdAt`, `version` từ request.

Khi `If-Match` khớp validator hiện tại, server áp dụng thay đổi **nguyên tử trên một tài nguyên**, tăng version và trả biểu diễn mới:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "note-845-v8"

{
  "id": "note_845",
  "clientId": "5aa4e1b1-878f-4fb9-8a5a-51ae9c1140b3",
  "title": "Chuẩn bị bài Kotlin nâng cao",
  "body": "Ôn coroutine và Flow.",
  "archived": false,
  "version": 8,
  "createdAt": "2026-12-15T08:30:00Z",
  "updatedAt": "2026-12-15T09:20:00Z"
}
```

### Nếu server đã đổi phiên bản

Nếu server hiện ở version 9, header `If-Match: "note-845-v7"` không còn phù hợp. Khi API yêu cầu điều kiện cập nhật, server trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-version",
  "title": "Phiên bản ghi chú đã thay đổi",
  "status": 412,
  "detail": "Hãy tải phiên bản mới trước khi tiếp tục."
}
```

Client **không được đổi ETag sang giá trị mới rồi tự gửi lại cùng nội dung** mà chưa xem thay đổi của server; cách đó có thể vô tình ghi đè chỉnh sửa từ thiết bị khác.

Chính sách xử lý hợp lệ: giữ bản sửa local trong Room, tải dữ liệu server mới, so sánh và cho người dùng giải quyết xung đột hoặc áp dụng thuật toán merge đã được thiết kế. Sau đó tạo yêu cầu mới dựa trên **phiên bản mới nhất**.

### Vì sao không dùng timestamp làm khóa so sánh duy nhất?

Đồng hồ thiết bị có thể lệch, timestamp có thể không đủ độ phân giải và hai bản sửa có thể đến gần nhau. Strong ETag/phiên bản do server quản lý cho điều kiện `If-Match` thường rõ ràng hơn quy tắc “đứa nào có `updatedAt` lớn hơn thì thắng”.

## 9. PUT, PATCH và DELETE có khác nhau không?

| Method | Ý nghĩa HTTP thông dụng | Tính idempotent theo HTTP? | Cần chú ý với API notes |
|---|---|---|---|
| `GET` | Đọc tài nguyên, không yêu cầu thay đổi state server. | Có; `safe`. | Cache, phân trang, quyền truy cập. |
| `POST` | Tạo/xử lý dữ liệu tại tập hợp. | Không mặc định. | `Idempotency-Key` theo contract để chống tạo trùng. |
| `PUT` | Thay thế trạng thái tài nguyên tại URI theo biểu diễn được định nghĩa. | Có về **hiệu quả dự kiến**. | Nếu hỗ trợ, phải định nghĩa đầy đủ trường được thay và điều kiện version. |
| `PATCH` | Áp dụng tập thay đổi lên tài nguyên. | Không bảo đảm idempotent. | Semantics patch rõ ràng; dùng `If-Match` để tránh ghi đè. |
| `DELETE` | Yêu cầu xóa tài nguyên tại URI. | Có về hiệu quả dự kiến. | Xóa lặp có thể trả `404` sau lần đầu; cần tombstone khi sync. |

Bản hợp đồng bài học **chọn PATCH**, chưa cung cấp endpoint PUT. Không nhất thiết phải hỗ trợ cả hai chỉ vì có nhiều HTTP method.

Xóa ghi chú đã đọc ở version 8:

```http
DELETE /v1/notes/note_845 HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "note-845-v8"
```

Khi thành công:

```http
HTTP/1.1 204 No Content
```

`204` **không được có response body**. Nếu người dùng xóa offline, ứng dụng có thể ẩn bản ghi ngay trong UI nhưng vẫn lưu một **tombstone** trong Room cho đến khi server xác nhận xóa. Nếu xóa hard-delete local ngay, hệ thống sẽ không còn biết ID nào cần gửi lên máy chủ khi mạng trở lại.

**Góc cạnh quan trọng:** một lần DELETE đã thành công nhưng phản hồi bị mất có thể khiến retry gặp `404`. Client chỉ nên coi trạng thái “đã vắng mặt” là thành công của thao tác xóa lặp nếu contract, quyền truy cập và dữ liệu liên quan cho phép. Đừng biến mọi `404` của mọi endpoint thành success.

## 10. Chọn HTTP status code nhất quán

| Status | Diễn giải đối với API ghi chú | Cách client xử lý |
|---|---|---|
| `200 OK` | GET hoặc PATCH thành công, có JSON. | Parse và cập nhật cache/Room hợp lệ. |
| `201 Created` | POST tạo tài nguyên. | Đọc `Location`, `id`, ETag; ánh xạ với `clientId`. |
| `204 No Content` | DELETE thành công, không body. | Đánh dấu xóa hoàn tất trong local queue. |
| `304 Not Modified` | GET có điều kiện, biểu diễn chưa đổi. | Dùng cache đã có; không parse body mới. |
| `400 Bad Request` | Cú pháp/parameter không đúng contract. | Sửa request; không retry mù quáng. |
| `401 Unauthorized` | Thiếu/sai/hết hạn xác thực. | Đi qua cơ chế refresh token/đăng nhập an toàn. |
| `403 Forbidden` | Có xác thực nhưng không có quyền. | Không retry vô hạn; thông báo phù hợp. |
| `404 Not Found` | Tài nguyên không tồn tại hoặc server cố ý không tiết lộ. | Hiện NotFound có chủ đích; kiểm tra ngữ cảnh quyền. |
| `409 Conflict` | Xung đột nghiệp vụ khác điều kiện version, ví dụ clientId trùng với payload khác. | Giải quyết xung đột; không tự tạo bản sao. |
| `412 Precondition Failed` | `If-Match` không khớp phiên bản hiện tại. | Tải mới/merge hoặc hỏi người dùng. |
| `422 Unprocessable Content` | JSON đúng cú pháp nhưng dữ liệu vi phạm validation. | Hiển thị lỗi trường; không retry cùng payload. |
| `428 Precondition Required` | Server yêu cầu `If-Match` mà client chưa gửi. | Lấy validator rồi gửi request có điều kiện. |
| `429 Too Many Requests` | Bị giới hạn tốc độ. | Tôn trọng `Retry-After`; backoff có giới hạn. |
| `500 Internal Server Error` | Lỗi phía server. | Giữ thao tác pending và retry phù hợp nếu an toàn. |
| `503 Service Unavailable` | Server tạm không sẵn sàng. | Retry có backoff và xét `Retry-After`. |

**Không dùng `200 OK` cho mọi tình huống rồi đặt `success: false` trong JSON.** Làm vậy khiến HTTP cache, logging, client retry và công cụ kiểm thử không phân biệt tốt phản hồi hợp lệ với thất bại.

Thời điểm gọi HTTP thành công **không đồng nghĩa** nội dung đã được lưu local. Repository chỉ nên công bố trạng thái phù hợp sau khi cập nhật Room đúng quy tắc giao dịch và tránh ghi đè bản sửa mới hơn.

## 11. Thống nhất cấu trúc lỗi với application/problem+json

Một hợp đồng API tốt phải định nghĩa lỗi ở mức máy có thể đọc, thay vì chỉ trả đoạn văn tùy hứng.

Ví dụ validation:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu ghi chú không hợp lệ",
  "status": 422,
  "detail": "Yêu cầu có trường không hợp lệ.",
  "instance": "/v1/notes",
  "errors": [
    {
      "field": "title",
      "code": "blank",
      "message": "Tiêu đề không được rỗng."
    }
  ],
  "requestId": "req_7c89"
}
```

Các trường `type`, `title`, `status`, `detail`, `instance` theo dạng **Problem Details**; `errors` và `requestId` là **phần mở rộng do API tự định nghĩa**. Android nên dựa vào `type`/`code` ổn định để chọn cách xử lý; văn bản `message` phục vụ hiển thị hoặc hỗ trợ, có thể thay đổi/ngôn ngữ hóa.

### Nguyên tắc hiển thị lỗi trên Android

- `422` với `field = title`: gắn lỗi vào ô tiêu đề, giữ nội dung đang nhập.
- `412`: lưu bản sửa local; thông báo cần xử lý xung đột.
- `401`: đi qua luồng xác thực, không đưa access token vào thông báo.
- `5xx` hoặc lỗi kết nối: giữ dữ liệu local, thông báo “Chưa thể đồng bộ, sẽ thử lại”.
- `404` khi đọc ghi chú: phân biệt bản ghi không tồn tại với sự cố mạng.

Không hiển thị trực tiếp nội dung lỗi server có thể chứa thông tin nội bộ hoặc PII; log lỗi theo chính sách bảo mật, phân tách thông điệp dành cho người dùng và chẩn đoán kỹ thuật.

## 12. Authentication, authorization và giới hạn dữ liệu

API ghi chú thường chứa dữ liệu cá nhân. Hợp đồng phải mô tả quyền truy cập, không chỉ schema:

1. **HTTPS** là yêu cầu cơ bản cho kết nối mạng; không gửi ghi chú/token qua HTTP không bảo vệ.
2. Client gửi access token ở header `Authorization: Bearer ...` (hoặc cơ chế được hệ thống xác thực quy định).
3. Server xác minh danh tính **và quyền trên từng note**; việc đoán ID `note_846` không cho phép đọc nội dung của người khác.
4. Server gắn tài nguyên với chủ sở hữu theo dữ liệu xác thực; không tin trường `userId` mà client tự gửi để xác định quyền sở hữu.
5. Access token không nằm trong URL/log, và thông báo lỗi không làm rò rỉ ghi chú.
6. Khi bị `401`, cơ chế refresh token phải có kiểm soát vòng lặp và giới hạn retry; `403` không thể được “chữa” bằng việc gửi lặp request.
7. Cần giới hạn kích thước body, tần suất request và xử lý input trên server. Client-side validation không thay thế server-side validation.

Nếu sản phẩm có chia sẻ ghi chú giữa nhiều tài khoản, phải định nghĩa riêng **owner, editor, viewer** và tình huống `403`/`404`; không tự ngầm cho phép sửa chỉ vì API GET trả một bản ghi.

### Cache và log

Ghi chú cá nhân có thể chứa bí mật của người dùng. Trong ví dụ, server dùng `Cache-Control: private, no-store` để tránh lưu response trong HTTP cache; tùy sản phẩm có thể chọn cache có kiểm soát. **Room lưu dữ liệu riêng trên thiết bị là quyết định ứng dụng**, khác với cache proxy HTTP. Cần quản lý đăng xuất, mã hóa/lưu trữ dữ liệu nhạy cảm theo chính sách sản phẩm và quyền truy cập của phiên đăng nhập.

Tránh in nguyên JSON note, token, body hoặc header xác thực ra Logcat ở bản phát hành. Dùng request ID, route template, status, latency và mã lỗi không chứa PII cho chẩn đoán.

## 13. Tách API DTO, dữ liệu Room và UI state

Một lỗi kiến trúc dễ gặp là để composable phụ thuộc trực tiếp vào `Response<NoteDto>` của Retrofit hoặc lưu mọi header HTTP vào `NoteEntity`.

Trong ứng dụng Android, ba mô hình có thể khác nhau:

| Mô hình | Thuộc tầng | Nội dung |
|---|---|---|
| `NoteDto` | Network/API | Cấu trúc JSON đúng contract server. |
| `NoteEntity` | Database/Room | Khóa local, serverId, dữ liệu offline, pending operation, ETag, revision. |
| `NoteUiState` / domain model | ViewModel/UI | Dữ liệu hiển thị, Loading/Ready/Error/Conflict/Syncing. |

Ví dụ ghi chú tạo offline chưa có ID server:

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val localId: String, // UUID local, không đổi.
    val serverId: String?,            // null trước khi POST thành công.
    val title: String,
    val body: String,
    val archived: Boolean,
    val serverEtag: String?,          // ETag server phát.
    val serverVersion: Long?,
    val localRevision: Long,          // Tăng mỗi lần sửa local.
    val pendingOperation: String      // CREATE/UPDATE/DELETE/NONE.
)
```

**`localRevision` khác `serverVersion`:**

- `localRevision` giúp phát hiện ghi chú đã được người dùng sửa tiếp trong lúc một HTTP request đang chạy.
- `serverVersion` mô tả bản đã được server xác nhận.
- `serverEtag` dùng cho `If-Match`, phải được lưu đúng format từ response header.

Không nên chỉ dùng một số version cho cả hai mục đích. Ví dụ một request sửa phiên bản local 3 đang bay, người dùng sửa thêm thành local 4; khi response của request local 3 trở về, repository **không được** đánh dấu local 4 là đã đồng bộ.

### Luồng dữ liệu một chiều

```mermaid
flowchart TD
    A["Compose: hành động tạo/sửa/xóa"] --> B["ViewModel"]
    B --> C["NotesRepository"]
    C --> D["Room: local SSOT + pendingOperation"]
    D --> E["Flow / StateFlow"]
    E --> F["Compose render UiState"]
    C --> G["WorkManager: yêu cầu sync"]
    G --> H["HTTPS /v1/notes"]
    H --> I["Server: auth, validation, version"]
    I --> H
    H --> G
    G --> D
```

**Room là nguồn sự thật cho trải nghiệm offline**, còn server là nguồn xác nhận dữ liệu đã đồng bộ. Contract API kết nối hai thế giới; không biến Room thành bản sao trực tiếp mọi response mà bỏ qua thay đổi local chưa gửi.

## 14. Retrofit: mô tả endpoint bằng Kotlin

Ví dụ Retrofit dùng **mô hình DTO có thể serialize**, không pin phiên bản thư viện để tránh phụ thuộc cấu hình project. Giả sử đã cài Retrofit, converter JSON tương ứng và kotlinx.serialization.

```kotlin
import kotlinx.serialization.Serializable

@Serializable
data class NoteDto(
    val id: String,
    val clientId: String,
    val title: String,
    val body: String,
    val archived: Boolean,
    val version: Long,
    val createdAt: String,
    val updatedAt: String
)

@Serializable
data class NotePageDto(
    val items: List<NoteDto>,
    val nextCursor: String? = null
)

@Serializable
data class CreateNoteRequest(
    val clientId: String,
    val title: String,
    val body: String
)
```

Interface HTTP:

```kotlin
import kotlinx.serialization.json.JsonObject
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

interface NotesApi {
    @GET("v1/notes")
    suspend fun listNotes(
        @Query("limit") limit: Int = 20,
        @Query("archived") archived: Boolean? = null,
        @Query("cursor") cursor: String? = null
    ): NotePageDto

    @GET("v1/notes/{id}")
    suspend fun getNote(
        @Path("id") id: String,
        @Header("If-None-Match") etag: String? = null
    ): Response<NoteDto>

    @POST("v1/notes")
    suspend fun createNote(
        @Header("Idempotency-Key") key: String,
        @Body request: CreateNoteRequest
    ): Response<NoteDto>

    @PATCH("v1/notes/{id}")
    suspend fun patchNote(
        @Path("id") id: String,
        @Header("If-Match") etag: String,
        @Body patch: JsonObject
    ): Response<NoteDto>

    @DELETE("v1/notes/{id}")
    suspend fun deleteNote(
        @Path("id") id: String,
        @Header("If-Match") etag: String
    ): Response<Unit>
}
```

**Lưu ý về converter và kiểu trả về:**

- Một phương thức trả `Response<T>` cho phép đọc **status code và headers** ngay cả với `304`, `412`, `422`; gọi `body()` khi `isSuccessful` và response được kỳ vọng có body.
- Dạng trả trực tiếp `NotePageDto` tiện khi chỉ quan tâm response thành công; lỗi HTTP thường được thư viện chuyển thành ngoại lệ, phải phân loại.
- `JsonObject` trong PATCH giúp xây payload **chỉ gồm các field thật sự được sửa**, tránh hiểu nhầm giữa property không có và `null`.
- ETag nằm ở **header**, không nhất thiết có trong `NoteDto`. Nếu API yêu cầu cập nhật có điều kiện, repository phải lưu ETag cùng bản server.
- Auth token nên được gắn bởi cơ chế xác thực/HTTP client phù hợp, không hardcode ở từng composable hay trong nguồn code.
- `@Path` được converter URL encode theo quy tắc thư viện; ID vẫn cần được kiểm tra theo contract và không ghép URL thủ công từ dữ liệu chưa tin cậy.

Ví dụ PATCH chỉ đổi tiêu đề:

```kotlin
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

val patch = buildJsonObject {
    put("title", "Chuẩn bị bài Kotlin nâng cao")
}

// Trong coroutine của repository:
val response = notesApi.patchNote(
    id = "note_845",
    etag = "\"note-845-v7\"",
    patch = patch
)
```

Đây là **mã minh họa**, không tự gửi request khi chưa có repository/credentials thật. Response phải được kiểm tra `code()`, body, ETag và quy tắc ghi lại Room trước khi công bố trạng thái đồng bộ.

## 15. Xử lý kết quả mạng: đừng gộp mọi lỗi thành một Exception

Các trường hợp có thể xuất hiện với `suspend` Retrofit:

- HTTP `2xx`: xử lý response hợp lệ; response body có thể rỗng với `204`.
- HTTP `4xx/5xx`: có phản hồi server, phải phân loại status.
- Lỗi DNS/mất mạng/timeout/TLS: **không có phản hồi HTTP đáng tin cậy**; client không biết server có xử lý write trước khi kết nối đứt hay chưa.
- Lỗi parse JSON/schema: có thể contract client-server không tương thích hoặc dữ liệu lỗi; không mặc định retry vô hạn.
- `CancellationException`: coroutine bị hủy do vòng đời/công việc; không coi là lỗi mạng rồi gửi lại không kiểm soát.

Một kiểu kết quả ở repository:

```kotlin
sealed interface RemoteWriteResult {
    data class Success(
        val note: NoteDto,
        val etag: String
    ) : RemoteWriteResult

    data object Conflict : RemoteWriteResult
    data object Unauthorized : RemoteWriteResult
    data class InvalidInput(val message: String) : RemoteWriteResult
    data class Retryable(val reason: String) : RemoteWriteResult
    data class Fatal(val reason: String) : RemoteWriteResult
}
```

Ví dụ xử lý một yêu cầu PATCH đã được gửi:

```kotlin
import kotlinx.coroutines.CancellationException
import java.io.IOException

suspend fun updateTitleRemotely(
    api: NotesApi,
    serverId: String,
    etag: String,
    newTitle: String
): RemoteWriteResult {
    val patch = buildJsonObject {
        put("title", newTitle)
    }

    return try {
        val response = api.patchNote(serverId, etag, patch)

        when (response.code()) {
            200 -> {
                val note = response.body()
                val newEtag = response.headers()["ETag"]
                if (note == null || newEtag.isNullOrBlank()) {
                    RemoteWriteResult.Fatal("Thiếu body hoặc ETag")
                } else {
                    RemoteWriteResult.Success(note, newEtag)
                }
            }
            401 -> RemoteWriteResult.Unauthorized
            409, 412 -> RemoteWriteResult.Conflict
            400, 422 -> RemoteWriteResult.InvalidInput(
                "Dữ liệu gửi lên không hợp lệ"
            )
            429, 500, 502, 503, 504 ->
                RemoteWriteResult.Retryable(
                    "Máy chủ tạm thời chưa thể xử lý"
                )
            else -> RemoteWriteResult.Fatal(
                "HTTP " + response.code()
            )
        }
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (network: IOException) {
        RemoteWriteResult.Retryable("Không có kết nối ổn định")
    }
}
```

**Giới hạn của ví dụ:** đây là minh họa phân loại phản hồi, chưa có chính sách auth refresh, `Retry-After`, retry budget, log, xác thực schema chi tiết hay transaction Room. Một hệ thống thực tế cần thống nhất cách xử lý `403`, `404` và `428` theo business flow, không gom mọi lỗi ấy thành cùng trạng thái UI. Nếu JSON converter ném lỗi parse khác `IOException`, lớp repository cần phát hiện riêng thay vì cho worker retry vô hạn.

## 16. Room và hàng đợi thao tác khi mất mạng

Ví dụ người dùng tạo ghi chú mới khi offline:

1. Ứng dụng tạo `localId`/`clientId` UUID.
2. Ghi `NoteEntity(serverId = null, pendingOperation = "CREATE")` vào Room.
3. UI nhận Flow từ Room và hiển thị ngay ghi chú, nhãn “Chờ đồng bộ”.
4. Repository yêu cầu WorkManager đồng bộ khi có mạng.
5. Worker đọc pending operation và gửi POST đã thiết kế.
6. Nếu thành công, Room lưu `serverId`, ETag, server version, cập nhật trạng thái pending **đúng theo revision local**.
7. Nếu trước khi request kết thúc người dùng lại sửa ghi chú, **không được xóa** pending revision mới hơn.

Một DAO minh họa:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE localId = :localId")
    fun observeLocalNote(localId: String): Flow<NoteEntity?>

    @Query(
        "SELECT * FROM notes WHERE pendingOperation != 'NONE' " +
        "ORDER BY localId LIMIT :limit"
    )
    suspend fun pendingNotes(limit: Int): List<NoteEntity>

    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

`@Upsert` chỉ minh họa thao tác lưu entity. Trong ứng dụng thực tế, **cập nhật bản ghi sau HTTP cần transaction và điều kiện phiên bản local**, ví dụ một truy vấn cập nhật `WHERE localId = :id AND localRevision = :sentRevision` để không xóa cờ pending của lần sửa mới hơn.

Không gọi API mạng bên trong Room transaction dài: network latency không nên giữ khóa database. Thay vào đó, đọc snapshot cần đồng bộ, gửi mạng, rồi thực hiện transaction ngắn để đối chiếu và ghi kết quả.

### Trạng thái cần hiển thị

| Dữ liệu local | Trạng thái server | UI gợi ý |
|---|---|---|
| Có ghi chú, chưa có serverId | Pending CREATE | “Đã lưu trên thiết bị · Chờ đồng bộ” |
| Có ghi chú và serverId | Pending UPDATE | “Đã sửa trên thiết bị · Chờ đồng bộ” |
| Ghi chú xóa tại UI nhưng còn tombstone | Pending DELETE | Ẩn khỏi danh sách thông thường; lưu queue để đồng bộ xóa |
| Server chấp nhận và Room đã xác nhận revision | NONE | “Đã đồng bộ” |
| Server báo 412 | Conflict | Thông báo xung đột, giữ bản local và cần xử lý |
| Lỗi mạng tạm thời | Vẫn pending | Giữ dữ liệu, thử lại khi phù hợp |

**Không xóa bản local chỉ vì HTTP trả lỗi mạng.** Với thiết kế offline-first, thao tác của người dùng được ghi bền vững trước khi thử sync.

## 17. Đồng bộ bằng WorkManager: chính sách retry phải theo contract

`WorkManager` thích hợp cho công việc cần được lập lịch và có thể thực hiện khi app không hiển thị. Nó không thay thế Room, không làm HTTP tự idempotent và không giải quyết xung đột version.

```mermaid
sequenceDiagram
    participant UI as Compose
    participant VM as ViewModel
    participant DB as Room
    participant WM as WorkManager
    participant API as HTTPS API
    UI->>VM: CreateNote(title, body)
    VM->>DB: Ghi local + pending CREATE
    DB-->>UI: Flow phát note mới
    VM->>WM: Enqueue sync
    Note over UI,API: Mạng có thể đang offline
    WM->>DB: Đọc snapshot pending
    WM->>API: POST /v1/notes + Idempotency-Key
    API-->>WM: 201, serverId, ETag
    WM->>DB: Đối chiếu localRevision, ghi kết quả
    DB-->>UI: Flow phát trạng thái mới
```

Một ví dụ `CoroutineWorker` rút gọn, giả định dependency injection cung cấp repository và WorkManager được cấu hình với `WorkerFactory` phù hợp:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

enum class SyncOutcome {
    COMPLETE,
    TEMPORARY_FAILURE,
    PERMANENT_FAILURE
}

interface NotesSyncRepository {
    suspend fun syncPendingNotes(): SyncOutcome
}

class SyncNotesWorker(
    appContext: Context,
    params: WorkerParameters,
    private val repository: NotesSyncRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return when (repository.syncPendingNotes()) {
            SyncOutcome.COMPLETE -> Result.success()
            SyncOutcome.TEMPORARY_FAILURE -> Result.retry()
            SyncOutcome.PERMANENT_FAILURE -> Result.failure()
        }
    }
}
```

**Đây là ví dụ cấu trúc**, không phải một Worker có thể được WorkManager tự tạo với constructor ba tham số nếu chưa cấu hình DI/`WorkerFactory`. Không pin cụ thể thư viện DI trong bài học.

### Quy tắc retry

- `IOException`/lỗi mạng/`503`: thường có thể retry bằng backoff phù hợp, tránh dồn request.
- `429`: xét `Retry-After` nếu server cung cấp; giá trị có thể là số giây hoặc HTTP-date.
- `401`: không retry vô hạn cùng token hết hạn; đi qua cơ chế xác thực.
- `403`/`422`: thường không hữu ích nếu retry **y nguyên**.
- `412`: cần giải quyết phiên bản, không đơn giản thử lại cùng If-Match cũ.
- POST có thể được retry an toàn **chỉ nếu** quy tắc idempotency và retention của server đủ bảo vệ.
- Các thay đổi cần đồng bộ phải được lưu **trong Room**, không chỉ nằm trong tham số runtime của Worker.

**Khoảng trống giữa ghi Room và enqueue:** hai hệ thống không tự chia sẻ transaction nguyên tử. Nếu app chết sau khi ghi pending nhưng trước khi enqueue, cần cơ chế **đối soát** và lên lịch lại khi app/worker thích hợp bắt đầu, không coi chỉ gọi enqueue một lần là đủ.

## 18. Khi hai thiết bị sửa cùng note: giải quyết xung đột

Tình huống:

1. Thiết bị A GET note version 7, ETag `"note-845-v7"`.
2. Thiết bị B sửa body, server cập nhật version 8.
3. Thiết bị A offline sửa title, giữ pending UPDATE và base ETag v7.
4. A kết nối lại, gửi PATCH với `If-Match: "note-845-v7"`.
5. Server trả `412`. Bản local của A **không được mất**, còn server B **không bị ghi đè**.

Một số chiến lược:

| Chiến lược | Ưu điểm | Đánh đổi |
|---|---|---|
| Hiển thị bản local và server để người dùng chọn | Tránh mất nội dung không mong muốn. | Cần UI giải quyết xung đột. |
| Merge theo trường khi hai phía sửa các trường độc lập | Có thể giảm số lần hỏi người dùng. | Cần snapshot gốc và quy tắc merge đáng tin. |
| Lưu phiên bản xung đột thành bản sao | Bảo toàn thông tin để xử lý sau. | Có thể tạo nhiều bản ghi cần dọn. |
| Last write wins | Đơn giản trong một số trường hợp ít quan trọng. | Có nguy cơ mất chỉnh sửa; không nên mặc định cho ghi chú quan trọng. |

**Ví dụ merge an toàn theo trường:** snapshot gốc v7 có title “A”, body “X”. Thiết bị A chỉ đổi title thành “B”; server v8 chỉ đổi body thành “Y”. Client có thể tạo bản merge title “B”, body “Y” **nếu xác định chắc chắn các trường độc lập** và gửi update điều kiện dựa trên ETag v8. Nếu cả hai sửa body, không đủ dữ kiện để tự quyết định mà không có chính sách giải quyết nội dung.

Bản contract cần xác định có hỗ trợ lấy lại phiên bản và revision lịch sử hay không. Nếu không có snapshot gốc, “auto merge không mất dữ liệu” có thể là lời hứa sai.

## 19. Xóa và đồng bộ thay đổi từ server xuống client

GET danh sách và GET chi tiết phù hợp cho đọc ban đầu. Nhưng hệ thống **đa thiết bị/offline lâu ngày** cần biết khi một note đã bị xóa trên server trong lúc máy đang offline.

Nếu chỉ đọc trang danh sách đầu tiên, Android không thể kết luận rằng mọi note cũ đã bị xóa. Một lựa chọn mở rộng là endpoint đổi từ snapshot sang **change feed**:

```http
GET /v1/notes/changes?cursor=<opaque-cursor> HTTP/1.1
Authorization: Bearer <access-token>
```

Phản hồi minh họa:

```json
{
  "changes": [
    {
      "kind": "upsert",
      "note": {
        "id": "note_845",
        "clientId": "5aa4e1b1-878f-4fb9-8a5a-51ae9c1140b3",
        "title": "Chuẩn bị bài Kotlin nâng cao",
        "body": "Ôn coroutine và Flow.",
        "archived": false,
        "version": 9,
        "createdAt": "2026-12-15T08:30:00Z",
        "updatedAt": "2026-12-15T09:30:00Z"
      }
    },
    {
      "kind": "delete",
      "id": "note_844",
      "version": 5
    }
  ],
  "nextCursor": "changes-page-2",
  "hasMore": false
}
```

Đây là endpoint **nâng cao, chỉ thêm nếu sản phẩm cần**. Contract phải nói rõ cursor có thời hạn bao lâu, cách khôi phục khi cursor hết hạn, thứ tự thay đổi, snapshot ban đầu và cách client xử lý lại một change đã nhận. `delete` là một **tombstone** giúp client biết note biến mất; nó không phải dữ liệu ghi chú đầy đủ.

Khi áp dụng change vào Room:

- Dùng transaction ngắn để ghi thay đổi và cursor mới **cùng nhau** nếu hệ thống yêu cầu exactly-once effect ở local.
- Xử lý duplicate theo ID/version và kiểm tra xung đột với pending local edit.
- Không xóa âm thầm một local draft chưa đồng bộ khi server gửi tombstone.
- Nếu thiếu dữ liệu thay đổi vì cursor hết hạn, server cần chính sách full resync rõ ràng.

Không dùng đồng hồ Android `updatedAt > now - 5 phút` làm giao thức đồng bộ chính; lệch đồng hồ, độ trễ và thay đổi đồng thời có thể gây mất dữ liệu.

## 20. Phiên bản API và khả năng tương thích

`/v1/notes` là hợp đồng ổn định cho một thế hệ client. Trong môi trường Android, người dùng có thể chạy phiên bản app cũ nhiều tuần/tháng, nên server không được giả định mọi thiết bị nâng cấp ngay lập tức.

**Thay đổi thường tương thích khi đã có quy tắc:**

- Thêm trường JSON **tùy chọn** mà client cũ có thể bỏ qua.
- Thêm endpoint mới, chưa làm thay đổi endpoint cũ.
- Thêm giá trị metadata không ảnh hưởng ý nghĩa những field đã công bố.
- Cho phép response list trả ít item hơn `limit` khi phân trang theo contract.

**Có nguy cơ breaking:**

- Đổi `id` từ string sang số hoặc thay đổi đường dẫn.
- Đổi ý nghĩa `PATCH` từ partial update sang replace tất cả các trường.
- Biến trường từng luôn có thành bắt buộc null hoặc đổi đơn vị timestamp.
- Bỏ field client cũ đang cần.
- Đổi code `412` thành `200` cho xung đột nhưng không nêu rõ cách xử lý.
- Trả một kiểu JSON khác mà schema client không parse được.

Không thể coi **mọi trường thêm mới đều an toàn** nếu client dùng strict decoder từ chối unknown fields. Phải thống nhất cấu hình parsing hoặc chiến lược version. Nếu dùng Kotlin Serialization, converter cần được cấu hình phù hợp với chính sách nhận trường mới.

### Contract nên được ghi thành tài liệu kiểm thử được

Một đặc tả OpenAPI có thể mô tả:

- Schema `Note`, `CreateNoteRequest`, `PatchNoteRequest`, `NotesPage`.
- Các endpoint và method.
- Header `Authorization`, `Idempotency-Key`, `If-Match`, `ETag`.
- Status `200`, `201`, `204`, `400`, `401`, `403`, `404`, `409`, `412`, `422`, `429`, `5xx`.
- Quy tắc validation, pagination, retry và backward compatibility.

OpenAPI mô tả phần **hình thức** rất tốt, nhưng các bất biến khó hơn như idempotency retention, conflict merge và offline queue vẫn cần được giải thích bằng văn bản và contract test.

## 21. Kiểm thử hợp đồng API từ Android

Một chiến lược hợp lý là chia kiểm thử theo tầng:

| Lớp test | Mục tiêu | Ví dụ |
|---|---|---|
| DTO/serialization unit test | JSON và Kotlin ánh xạ đúng kiểu/trường. | Unicode tiếng Việt, timestamp, `nextCursor=null`. |
| HTTP client test với mock server | Retrofit tạo đúng method/path/header/body; parse status và ETag. | POST mang `Idempotency-Key`, PATCH mang `If-Match`. |
| API contract test giữa client/server | Schema và semantics trùng tài liệu. | 201+Location, 412 khi ETag cũ, 204 không body. |
| Repository test | HTTP response → Room state đúng. | POST ánh xạ `clientId` sang `serverId`, không nhân đôi local. |
| WorkManager/integration test | Lịch đồng bộ, retry và pending queue. | Mất mạng rồi có mạng, 429/503, process death. |
| UI test Compose | Hiển thị phản hồi đúng state. | “Đang chờ đồng bộ”, “Xung đột”, “Không tìm thấy”. |

### Test mẫu về định dạng request

Ví dụ ý tưởng với MockWebServer (phụ thuộc test cần được khai báo riêng):

```kotlin
// Pseudocode test, chỉ minh họa assertions quan trọng.
// Khởi chạy fake HTTP server và cấu hình Retrofit trỏ vào nó.

val request = mockWebServer.takeRequest()

assertEquals("POST", request.method)
assertEquals("/v1/notes", request.path)
assertEquals(
    "5aa4e1b1-878f-4fb9-8a5a-51ae9c1140b3",
    request.getHeader("Idempotency-Key")
)

val payload = request.body.readUtf8()
assertTrue(payload.contains("\"clientId\""))
assertTrue(payload.contains("\"Chuẩn bị bài Kotlin\""))
```

Không để test này tự khẳng định đầy đủ contract server: nó kiểm tra request từ client, chưa kiểm tra idempotency của server. Muốn chắc server không tạo hai note khi retry, cần contract/integration test trên implementation server hoặc môi trường thử nghiệm hỗ trợ thao tác đó.

### Ma trận tình huống bắt buộc

1. **Create khi offline:** Room có pending CREATE và UI vẫn hiện note.
2. **201 response bị mất:** gửi lại cùng request/key, server chỉ có một note; Room không nhân đôi.
3. **Nhấn Lưu nhiều lần:** không tạo request logic mới ngoài chủ ý; có bảo vệ phía client và server.
4. **PATCH với ETag mới:** 200, ETag cập nhật; pending chuyển NONE nếu local revision không đổi.
5. **PATCH với ETag cũ:** 412, giữ bản local, UI có đường giải quyết.
6. **DELETE phản hồi mất:** retry theo semantics delete thống nhất, không mất tombstone quá sớm.
7. **422 title rỗng:** hiện lỗi trường, không retry vô hạn.
8. **401/403:** không rò token; auth flow khác retry network.
9. **429/503:** backoff, xử lý Retry-After, giới hạn số lần/nhịp độ gửi.
10. **Phân trang:** cursor thay đổi và có thêm note mới trong lúc load; không nhân đôi ID.
11. **Change feed có tombstone:** note bị xóa từ máy khác biến mất đúng khi không có pending conflict local.
12. **Process death:** Worker và Room tiếp tục theo chính sách bền vững; ViewModel mới dựng lại UI từ repository.
13. **Server trả JSON sai schema:** lỗi parse được nhận diện; không biến thành “Không có ghi chú”.
14. **Đăng xuất/đổi tài khoản:** dữ liệu trong Room/cache/token phải được phân tách và xóa/không lộ theo chính sách sản phẩm.

## 22. Quan sát lỗi và đo hiệu năng trước khi phát hành

Đo chất lượng API không chỉ qua số lần request thành công. Những metric hữu ích:

- Tỷ lệ lỗi theo **route template và status code**, không ghi nội dung note.
- Latency của GET list/detail, POST, PATCH, DELETE; phân biệt chậm mạng và chậm truy vấn local.
- Số thao tác pending, tuổi của thao tác pending lâu nhất, số lần retry.
- Tỷ lệ `409/412`, thời gian xử lý xung đột.
- Số request POST retry nhưng server tạo bản ghi trùng (**phải bằng 0 theo contract**).
- Số lần UI hiển thị “Chưa đồng bộ”, “Lỗi xác thực”, “Xung đột”.
- Số lỗi parse JSON sau khi server cập nhật hợp đồng.

Khi đo trong Android Studio, có thể dùng Network Inspector (nếu công cụ tương thích với client), Profiler và log an toàn để tìm các lần gọi lặp không mong muốn. Đừng log token, body ghi chú hoặc dữ liệu cá nhân trong bản production.

**API latency không đồng nghĩa thời gian render UI:** khi offline-first, Room có thể hiển thị note local tức thì trong lúc POST/PATCH chạy nền. Phân biệt `localSavedAt`, `serverSyncedAt` và thời điểm người dùng thấy dữ liệu, nếu sản phẩm cần đánh giá trải nghiệm.

## 23. Những lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Retry tạo hai ghi chú giống nhau | POST không có idempotency contract; mỗi lần tạo serverId mới. | `clientId` ổn định và server xử lý `Idempotency-Key`/unique constraint. |
| Offline xong mất ghi chú | Chỉ giữ dữ liệu trong ViewModel, chưa commit Room. | Lưu local trước, Flow trình bày, Worker sync sau. |
| Sửa từ máy A xóa thay đổi máy B | PATCH không kiểm tra version/ETag. | `If-Match`, xử lý 412 và merge/conflict. |
| 404 bị hiểu là mạng lỗi | Không phân loại HTTP response. | Phân biệt resource gone, auth, transport, server error. |
| DELETE local xong server không bao giờ biết | Xóa hard-delete và mất pending operation. | Lưu tombstone/outbox tới khi server xác nhận. |
| Sửa note offline nhưng không có serverId | Chỉ thiết kế PATCH cho tài nguyên đã có trên server. | CREATE pending với clientId; ánh xạ serverId sau POST; gửi cập nhật tiếp theo. |
| Server đổi field làm app cũ crash | Không có chiến lược JSON compatibility/version. | Contract version, parser phù hợp, thử client cũ. |
| Lưu cả DTO vào composable làm nguồn sự thật | UI phụ thuộc response tạm và kết quả callback. | Repository/Room → StateFlow → Compose. |
| 429 làm app spam request | Retry ngay không backoff. | Respect Retry-After, WorkManager/backoff có hạn. |
| PATCH gửi mọi trường null | Không phân biệt trường bỏ qua với muốn xóa. | Schema patch rõ, chỉ gửi field cần thay, xử lý null tường minh. |
| Thay `If-Match` bằng ETag mới rồi retry mù | Client bỏ qua conflict. | Tải state mới, merge/giải quyết xung đột trước khi ghi. |
| Danh sách phân trang bị trùng | Ghép item theo index, tin cursor luôn là snapshot. | Dedup theo ID, contract cursor rõ, reset khi bộ lọc đổi. |
| Không sync được sau app kill | Pending chỉ trong RAM hoặc thiếu cơ chế enqueue lại. | Room pending/outbox và WorkManager cùng đối soát. |
| Lộ token/body trong log | Bật HTTP body logging không kiểm soát. | Redact và giới hạn log trong production. |

## 24. Bài tập thực hành

### Bài 1 — Thiết kế endpoint

Cho tài nguyên `note` có `id` máy chủ. Hãy chọn method/URI cho bốn thao tác: lấy danh sách, lấy chi tiết, tạo mới, đổi tiêu đề và xóa note. Với mỗi thao tác, nêu status thành công phù hợp.

### Bài 2 — Nhận diện trường JSON

Client tạo note khi offline, có `clientId` UUID nhưng chưa biết `serverId`. Sau khi POST trả `201`, Room cần cập nhật những thông tin nào? Vì sao không đổi `localId` của bản ghi đang hiển thị sang ID mới mà không có quy tắc migration?

### Bài 3 — Phân loại kết quả HTTP

Server trả lần lượt: `201`, `204`, `401`, `412`, `422`, `429` và không có phản hồi do timeout. Hãy phân loại tình huống nào cần parse JSON, hiển thị validation, refresh auth, xử lý conflict hoặc retry. Tình huống nào client có thể không biết server đã xử lý write hay chưa?

### Bài 4 — Tính idempotent của tạo mới

Android gửi POST note X với `Idempotency-Key = K`. Server đã tạo note nhưng phản hồi mất. Android retry bằng cùng key. Mô tả hợp đồng server phải thực hiện để không có note trùng. Nếu người dùng sửa body từ X thành Y trong khi retry create đang chờ, Android có được gửi Y cùng key K không? Vì sao?

### Bài 5 — Cập nhật đồng thời

Thiết bị A và B cùng có ETag v7. B cập nhật thành v8, sau đó A gửi PATCH dựa trên v7. Server nên trả mã nào? Hãy đề xuất quy trình xử lý không làm mất bản sửa của A/B.

### Bài 6 — Xóa khi offline

Người dùng xóa note có `serverId = note_845` khi mất mạng. Nếu client chỉ xóa dòng trong Room, hậu quả gì khi đồng bộ? Hãy đề xuất một tombstone và hành vi retry DELETE khi phản hồi đã bị mất.

### Bài 7 — Kiểm thử contract

Lập bảng tối thiểu sáu test, bao gồm POST retry, PATCH If-Match, validation, phân trang, mất mạng và khôi phục sau process death. Mỗi test cần ghi input, phản hồi giả lập và điều kiện pass.

### Bài 8 — Tìm lỗi trong request PATCH

Một client muốn chỉ sửa `title` nhưng gửi:

```json
{
  "title": "Bài học mới",
  "body": null
}
```

Hãy giải thích rủi ro nếu server áp dụng JSON Merge Patch semantics, còn client lại nghĩ `null` nghĩa là “không đổi”. Viết lại request phù hợp với **quy tắc PATCH của bài**.

### Gợi ý tự đối chiếu

**Bài 1.** `GET /v1/notes` → 200; `GET /v1/notes/{id}` → 200; `POST /v1/notes` → 201 + Location; `PATCH /v1/notes/{id}` → 200 + ETag mới; `DELETE /v1/notes/{id}` → 204. Các status phụ thuộc kết quả thật, không phải mọi request đều thành công.

**Bài 2.** Dùng `clientId` để tìm bản local, cập nhật `serverId`, `serverEtag`, `serverVersion`, trạng thái pending và dữ liệu do server xác nhận sau khi đối chiếu `localRevision`. `localId` là khóa tham chiếu của UI và hàng đợi offline; đổi nó thiếu migration có thể làm mất selection/foreign key.

**Bài 3.** 201 cần đọc JSON/Location của create; 204 không có body; 401 qua xác thực; 412 conflict; 422 validation; 429 retry có backoff; timeout là lỗi transport nên không biết chắc write đã được server áp dụng. Với POST cần idempotency để retry an toàn.

**Bài 4.** Cùng key/payload phải được deduplicate theo định nghĩa server; server trả thông tin kết quả đã xử lý, không tạo note thứ hai. Không dùng cùng key K cho payload Y: tạo một thao tác UPDATE tiếp theo hoặc chiến lược queue có payload create cố định.

**Bài 5.** `412 Precondition Failed` do `If-Match` không khớp. Giữ bản sửa local A, GET server v8, so sánh với snapshot gốc, merge các trường độc lập nếu an toàn hoặc cho người dùng chọn; sau đó gửi If-Match của bản mới.

**Bài 6.** Hard-delete local làm mất thông tin cần DELETE server, nên bản ghi có thể xuất hiện lại sau sync. Giữ tombstone với serverId, ETag, pending DELETE; enqueue Worker. Nếu response DELETE mất, xử lý retry theo semantics API, chỉ coi 404 là hoàn tất khi hợp đồng bảo đảm phù hợp.

**Bài 7.** Ví dụ: (1) POST cùng key hai lần → một note; (2) PATCH v7 khi server v8 → 412, local pending giữ; (3) title rỗng → 422; (4) hai trang cursor → không duplicate ID; (5) offline → Room có pending; (6) process death → ViewModel mới đọc Room, Worker tiếp tục theo cơ chế đã lên lịch. Có thể thêm auth và tombstone.

**Bài 8.** Với JSON Merge Patch, `null` có thể được diễn giải là xóa trường, không phải “không đổi”. Trong contract PATCH minh họa của bài, `null` không hợp lệ. Gửi chỉ:

```json
{
  "title": "Bài học mới"
}
```

Không dựa vào “server sẽ hiểu đúng ý client” nếu chưa có hợp đồng chỉ rõ semantics.

## 25. Checklist trước khi triển khai thật

- [ ] Resource `note` có ID ổn định và phân biệt `clientId`/`serverId`.
- [ ] Các method/URI GET, POST, PATCH, DELETE được ghi rõ.
- [ ] Schema request/response có kiểu, trường bắt buộc, giới hạn và quy tắc null.
- [ ] `201` có `Location`; `204` không chứa body.
- [ ] POST retry có idempotency semantics được **server bảo đảm**, không chỉ thêm header.
- [ ] PATCH/DELETE bảo vệ version qua strong ETag và `If-Match` nếu contract yêu cầu.
- [ ] Có xử lý `412`/`409` mà không tự ghi đè dữ liệu.
- [ ] Client biết phân biệt HTTP lỗi, lỗi kết nối, lỗi parse và coroutine cancellation.
- [ ] Danh sách có pagination/cursor và không dựa vào chỉ số vị trí làm ID.
- [ ] Có quy tắc xóa, tombstone và change feed nếu cần đồng bộ nhiều thiết bị.
- [ ] Room là nguồn sự thật UI offline; pending operations lưu bền vững.
- [ ] WorkManager được cấu hình retry/backoff theo loại lỗi và không phụ thuộc màn hình mở.
- [ ] Có cơ chế đối soát nếu app chết giữa ghi Room và enqueue WorkManager.
- [ ] Auth/authorization thực thi trên server cho **từng tài nguyên**.
- [ ] Không log token hoặc nội dung note; lỗi có mã ổn định, request ID an toàn.
- [ ] Có test contract tạo trùng, ghi đồng thời, validation, auth, sync và process death.
- [ ] Server giữ tương thích với các phiên bản Android client cũ hoặc có kế hoạch nâng version rõ ràng.

## 26. Tổng kết

Thiết kế tài nguyên ghi chú không dừng ở việc đặt `GET /notes` hoặc gửi JSON đúng cú pháp. **Hợp đồng API** phải quy định nhất quán **định danh**, **schema**, **ý nghĩa HTTP method**, **status code**, **điều kiện cập nhật**, **retry/idempotency**, **xử lý xung đột** và **bảo mật dữ liệu**.

Với ứng dụng Android Kotlin/Jetpack Compose, hãy để **Room** lưu ghi chú và pending operations, **ViewModel/StateFlow** tạo trạng thái màn hình, **Repository** dịch hợp đồng HTTP sang dữ liệu local và **WorkManager** thực hiện đồng bộ có kiểm soát khi mạng phù hợp. Khi client và server thống nhất các quy tắc trên, người dùng có thể tạo, đọc, sửa và xóa ghi chú kể cả khi mạng chập chờn mà không bị nhân đôi dữ liệu, mất bản sửa hay thấy giao diện sai trạng thái.

