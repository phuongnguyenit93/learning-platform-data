# Thiết kế request, response và mô hình lỗi có thể xử lý

> **Chương:** Hợp đồng API  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình với ViewModel/Flow, lưu dữ liệu Room, đồng bộ offline qua WorkManager, kiểm thử thiết bị và phát hành Google Play.

Ứng dụng ghi chú đã chạy tốt với dữ liệu giả và Room. Khi kết nối máy chủ, lập trình viên nhận một API có dạng “`POST /notes`, gửi JSON và nhận JSON”. Nghe có vẻ đủ, nhưng người dùng sẽ gặp tình huống khó hơn: tiêu đề rỗng, chưa đăng nhập, ghi chú được sửa ở thiết bị khác, server quá tải, mất mạng sau khi server đã tạo ghi chú, hoặc response thành công nhưng thiếu trường ID. Nếu hợp đồng API chỉ định nghĩa **đường dẫn và ví dụ thành công**, ViewModel không biết nên đánh dấu trường nào, yêu cầu đăng nhập, mời giải quyết xung đột hay thử lại.

Một **API contract (hợp đồng API)** rõ ràng phải mô tả ít nhất: *request hợp lệ*, *response thành công*, *các trạng thái thất bại và cấu trúc lỗi*, *quy tắc retry/idempotency*, *ý nghĩa của từng trường và cách tương thích phiên bản*. Bài học thiết kế hợp đồng cho ứng dụng ghi chú Android, rồi biến nó thành Kotlin DTO, Retrofit service, repository và trạng thái UI mà Jetpack Compose có thể xử lý.

> **Giới hạn ví dụ:** Endpoint `/v1/notes`, ID `note_123`, timestamp, mã lỗi, các ràng buộc và quy tắc idempotency bên dưới là **hợp đồng giả định của bài học**, không phải API thật đang hoạt động. Khi dùng với backend thực tế, client và server phải cùng thống nhất những lựa chọn này. Các khối mã được đánh dấu rõ là hoàn chỉnh trong phạm vi hoặc là đoạn tích hợp cần thêm dependency, cấu hình và lớp của dự án.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phần **path, query, header, body** trong request và định nghĩa trường bắt buộc, giới hạn dữ liệu, kiểu, `null` so với trường bị bỏ qua.
2. Chọn HTTP status và response body cho các thao tác tạo, đọc, sửa, xóa và phân trang ghi chú.
3. Xây mô hình lỗi **máy có thể phân tích** gồm mã lỗi ổn định, lỗi theo trường và request ID, thay vì buộc ứng dụng đoán từ thông điệp văn bản.
4. Phân biệt lỗi **HTTP**, lỗi **kết nối/timeout**, lỗi **giải mã response**, lỗi **hủy coroutine** và lỗi nghiệp vụ.
5. Định nghĩa DTO Kotlin, Retrofit interface, ánh xạ response/error tại repository rồi chuyển thành `UiState` cho Compose.
6. Giải thích khi nào retry an toàn; vì sao POST cần idempotency nếu có nguy cơ server đã xử lý request trước khi kết nối mất.
7. Liên hệ API contract với Room, WorkManager, chiến lược offline-first, bảo mật và kiểm thử tự động.

## 1. Hợp đồng nằm giữa các tầng nào?

Trong ứng dụng Android, không nên để mọi Composable trực tiếp biết mã HTTP hoặc cấu trúc JSON của máy chủ:

```mermaid
flowchart LR
    A["Compose: màn hình ghi chú"] --> B["ViewModel: UiState"]
    B --> C["NotesRepository"]
    C --> D["Remote data source / Retrofit"]
    D <-->|"HTTP request / response"| E["Backend API"]
    C <--> F["Room: nguồn dữ liệu cục bộ"]
    G["WorkManager SyncWorker"] --> C
```

- **Server** chịu trách nhiệm công bố và thực thi quy tắc hợp đồng API, xác thực/phân quyền, kiểm tra dữ liệu, tính nhất quán và trạng thái lỗi.
- **Remote data source** mã hóa request, giải mã response, ánh xạ HTTP/transport về kiểu dữ liệu có thể sử dụng.
- **Repository** phối hợp remote với Room, quyết định chiến lược đọc/ghi, phân loại kết quả nghiệp vụ và không để DTO HTTP rò rỉ lên UI.
- **ViewModel** chuyển kết quả thành trạng thái có ý nghĩa với người dùng như `Saving`, `SavedLocally`, `ValidationError`, `NeedsSignIn`, `SyncPending`.
- **Compose** vẽ lỗi tại ô nhập, hiển thị snackbar hoặc trạng thái đồng bộ và phát các callback, không tự so sánh `statusCode == 422` trong từng thẻ.

**Hợp đồng không phải chỉ là sơ đồ JSON.** Một trường `revision` không có ý nghĩa rõ ràng nếu server/client không thống nhất cập nhật dựa trên phiên bản nào, khi nào nhận `409`, và giao diện phải xử lý ra sao. Tương tự, header `Idempotency-Key` không tự tạo cơ chế chống ghi trùng nếu backend không có quy tắc lưu/so khớp key.

### Bộ API giả định

| Hành động | Endpoint | Kết quả thành công | Tình huống lỗi quan trọng |
| --- | --- | --- | --- |
| Tạo ghi chú | `POST /v1/notes` | `201 Created` với ghi chú vừa tạo. | `422` validation, `401`, `429`, `5xx`, lỗi mạng. |
| Lấy danh sách | `GET /v1/notes?limit=20&cursor=...` | `200 OK` với `items` và `nextCursor`. | `401`, tham số sai, lỗi server/mạng. |
| Xem một ghi chú | `GET /v1/notes/{noteId}` | `200 OK` với ghi chú hoặc `404` nếu không tồn tại/không truy cập được theo chính sách. | `401`, `403`, `404`. |
| Sửa tiêu đề | `PATCH /v1/notes/{noteId}` | `200 OK` với bản ghi và revision mới. | `409` xung đột revision, `422`. |
| Xóa ghi chú | `DELETE /v1/notes/{noteId}` | `204 No Content` khi xóa thành công theo hợp đồng. | `401`, `403`, `404` hoặc lỗi tạm thời. |

Các status ở bảng là **lựa chọn cho API minh họa**. Backend khác có thể chọn `400` thay `422`, `412 Precondition Failed` cho `If-Match`, hoặc `202 Accepted` khi công việc được xếp hàng. Client không được tự áp quy ước của bài học lên mọi API trên mạng.

## 2. Thiết kế request: định nghĩa cả ràng buộc, không chỉ tên trường

### 2.1. POST tạo ghi chú

Request HTTP minh họa:

```http
POST /v1/notes HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 2ad9b7d7-8c61-4bfb-b976-f709a4f5c821

{
  "title": "Kế hoạch học Compose",
  "content": "Hoàn thành màn hình và kết nối Room.",
  "isPinned": false
}
```

`api.example.invalid` là hostname **dành cho ví dụ**, không phải dịch vụ phải gửi request thật. Token là placeholder, không phải thông tin xác thực.

| Thành phần request | Quy tắc hợp đồng giả định | Lý do cần quy định |
| --- | --- | --- |
| Phương thức/path | `POST /v1/notes` | Tạo tài nguyên mới trong tập ghi chú. |
| `Authorization` | Bearer access token hợp lệ | Server xác định người dùng/quyền, không tin client tự đưa userId trong body. |
| `Content-Type` | `application/json` | Server biết định dạng body. |
| `Accept` | `application/json` | Client chấp nhận định dạng phản hồi. |
| `Idempotency-Key` | Một khóa duy nhất cho **một thao tác tạo logic**, tái dùng nguyên khóa cho retry của thao tác đó. | Chống tạo trùng khi không chắc request trước đã được xử lý. |
| `title` | String **bắt buộc**; sau `trim` có 1–120 ký tự theo cách đếm đã thống nhất. | Client/server có thể kiểm tra đúng; không chấp nhận chỉ khoảng trắng. |
| `content` | String, cho phép rỗng, tối đa 10.000 ký tự theo cách đếm đã thống nhất. | Tránh dữ liệu không giới hạn. |
| `isPinned` | Boolean, tùy chọn; nếu không gửi thì mặc định `false`. | Khác `null` hay giá trị không phải Boolean. |

**Thống nhất cách đếm chiều dài:** “120 ký tự” có thể là UTF-16 code units, Unicode code points hoặc grapheme clusters. Với tiếng Việt và emoji, các cách đếm không luôn giống nhau. Client cần tuân hợp đồng server; không dùng `String.length` rồi mặc định nó tương đương “số ký tự người dùng nhìn thấy”.

**Không gửi trực tiếp dữ liệu nhạy cảm hoặc trường không thuộc quyền client** như `ownerId`, `createdAt` (khi server quản lý), `revision` mới sinh. Không tin các validation phía client để bảo vệ server: backend vẫn phải xác thực và kiểm tra toàn bộ input.

### 2.2. Path, query, header và body khác nhiệm vụ

```text
GET /v1/notes/note_123?includeArchived=false
    └─ path: note_123        └─ query: includeArchived

Authorization: Bearer ...    ← header
Accept: application/json     ← header

POST/PATCH có JSON body      ← dữ liệu của thao tác
```

- **Path variable** xác định tài nguyên, ví dụ `noteId`. Khi xây URL, dùng thư viện encode path/query an toàn, không ghép chuỗi thô từ dữ liệu chưa kiểm soát.
- **Query parameter** điều khiển tìm kiếm, lọc, phân trang; cần giới hạn `limit`, giá trị mặc định, cách xử lý query không hợp lệ.
- **Header** thường mang metadata như quyền truy cập, content type, yêu cầu điều kiện, correlation/idempotency.
- **Body** mô tả dữ liệu nội dung của yêu cầu ghi; phải phân biệt trường nào có thể cập nhật và trường nào chỉ server trả về.

**Không nhầm thiếu trường với null và chuỗi rỗng.** Đặc biệt ở PATCH: không gửi `content` có thể nghĩa là *giữ nguyên*; gửi `"content": null` có thể nghĩa là *xóa giá trị* hoặc *không hợp lệ*, tùy schema; gửi `"content": ""` thường là đặt nội dung rỗng. Mọi bên phải thống nhất để tránh xóa dữ liệu do serializer gửi `null` ngoài ý muốn.

### 2.3. PATCH cập nhật an toàn

Giả sử chỉ sửa tiêu đề và client đã thấy revision 4:

```http
PATCH /v1/notes/note_123 HTTP/1.1
Content-Type: application/json

{
  "title": "Kế hoạch học Compose nâng cao",
  "expectedRevision": 4
}
```

Hợp đồng này định nghĩa `expectedRevision` như một **điều kiện ghi**. Nếu server cũng đang ở revision 4, cập nhật thành revision 5 và trả bản ghi mới; nếu server đã lên revision 6 từ thiết bị khác, trả **xung đột**, không âm thầm ghi đè. Một API khác có thể chọn HTTP `If-Match` với ETag và `412` thay vì trường JSON; **không trộn hai quy tắc** nếu backend chưa quy định rõ.

Không dùng `PUT`, `PATCH` thay thế tùy ý: `PUT` thường mang ý nghĩa tạo/thay thế trạng thái tài nguyên theo hợp đồng; `PATCH` áp một phần thay đổi. Với `PATCH`, định nghĩa cách xử lý field vắng mặt/null, cho phép cập nhật những field nào và kiểm tra revision.

## 3. Thiết kế response thành công và các mã HTTP

### 3.1. POST trả 201 Created

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/notes/note_123
X-Request-Id: req_8f2c

{
  "id": "note_123",
  "title": "Kế hoạch học Compose",
  "content": "Hoàn thành màn hình và kết nối Room.",
  "isPinned": false,
  "revision": 1,
  "updatedAt": "2026-12-15T09:20:00Z"
}
```

**Các quy tắc quan trọng:**

- `id` là **server ID dạng String** trong ví dụ, khác ID `Long` có thể được Room tự sinh trên thiết bị. Repository cần ánh xạ `serverId` và `localId`, không đổi kiểu tùy tiện.
- `revision` là số phiên bản logic tăng khi cập nhật theo hợp đồng; **không tự coi nó là timestamp**.
- `updatedAt` là chuỗi thời gian ISO 8601 với múi giờ rõ (ở đây là UTC với `Z`); client chỉ định dạng cho màn hình ở thời điểm hiển thị. Trên Android, dùng API thời gian phù hợp với `minSdk`/core library desugaring nếu cần.
- `Location` có thể trỏ tới tài nguyên vừa tạo; client không nên phải đoán ID bằng cách phân tích tiêu đề.
- `X-Request-Id` hỗ trợ truy vết; đó không phải là bí mật xác thực hay ID ghi chú.

Trong thiết kế ví dụ, **`201` phải kèm một JSON body hợp lệ** với các trường bắt buộc. Nếu nhận `201` nhưng body không giải mã được hoặc thiếu `id`, client coi là **lỗi hợp đồng/response**, không báo thành công một cách vô điều kiện.

### 3.2. GET danh sách với phân trang

```http
GET /v1/notes?limit=2 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
```

```json
{
  "items": [
    {
      "id": "note_123",
      "title": "Kế hoạch học Compose",
      "content": "Hoàn thành màn hình và kết nối Room.",
      "isPinned": false,
      "revision": 1,
      "updatedAt": "2026-12-15T09:20:00Z"
    },
    {
      "id": "note_124",
      "title": "Lịch ôn Kotlin",
      "content": "Coroutines và StateFlow",
      "isPinned": true,
      "revision": 2,
      "updatedAt": "2026-12-14T14:00:00Z"
    }
  ],
  "nextCursor": "cursor_page_2"
}
```

Request tiếp theo dùng `?limit=2&cursor=cursor_page_2`; `nextCursor = null` là hết trang **theo hợp đồng minh họa**. Client xem cursor là chuỗi opaque do server cấp, **không tự giải mã/sửa**. Server cần quy định thứ tự ổn định, giới hạn `limit` (ví dụ 1–100) và hành vi khi dữ liệu thay đổi giữa hai trang. Client cần tránh thêm trùng theo ID nếu trang bị chồng lặp và xử lý việc reload đúng chính sách dữ liệu.

### 3.3. Đừng coi mọi 2xx là cùng kết quả

| Status | Ý nghĩa thường dùng | Cách client của ví dụ xử lý |
| --- | --- | --- |
| `200 OK` | Có kết quả thành công, thường có body. | GET/list/PATCH đọc JSON đúng schema. |
| `201 Created` | Tạo tài nguyên mới. | POST kiểm tra body/ID/revision, có thể đọc Location. |
| `202 Accepted` | Server **đã nhận yêu cầu để xử lý sau**. | Chỉ báo “Đã tiếp nhận/đang xử lý”, không báo “Đã hoàn tất”. |
| `204 No Content` | Hoàn tất thành công, **không có body**. | DELETE không cố parse JSON; cập nhật trạng thái/Room theo hợp đồng. |
| `304 Not Modified` | Được dùng trong cơ chế HTTP conditional caching. | Không xử lý như một JSON response chứa ghi chú mới; tuân cơ chế cache. |

Khi dùng Retrofit `Response<T>`, `isSuccessful` cho biết HTTP thuộc 2xx. Nó **không** tự kiểm tra schema bên trong body. `Response<Unit>`/`Response<Void>` cho thao tác 204 khác với `Response<NoteDto>` cho 201; không truy cập `body()!!` rồi mặc định mọi response đều có nội dung.

## 4. Mô hình lỗi có thể xử lý: status + code + chi tiết theo trường

### 4.1. Error body thống nhất

Hợp đồng ví dụ chọn một định dạng JSON **riêng của ứng dụng** cho lỗi (khác chuẩn `application/problem+json`, xem mục 4.4):

```json
{
  "error": {
    "code": "NOTE_TITLE_REQUIRED",
    "message": "Title must not be blank",
    "fieldErrors": {
      "title": "required"
    },
    "requestId": "req_8f2d"
  }
}
```

Giả sử server trả cùng body trên với HTTP `422 Unprocessable Content`. Mỗi thành phần có vai trò khác nhau:

| Thuộc tính | Mục đích | Cách sử dụng an toàn |
| --- | --- | --- |
| HTTP status `422` | Nhóm lỗi tổng quát, theo ngữ nghĩa HTTP. | Gợi ý validation; không đủ để biết trường nào. |
| `error.code` | Mã ổn định phục vụ logic máy, ví dụ `NOTE_TITLE_REQUIRED`. | Mapping sang lỗi domain và resource bản địa hóa. |
| `error.message` | Diễn giải cho người hoặc mục đích hỗ trợ. | Không phụ thuộc nội dung tiếng Anh để quyết định nghiệp vụ; hạn chế hiển thị nguyên văn khi không đáng tin. |
| `error.fieldErrors` | Map tên field → mã lỗi validation ngắn. | Đặt lỗi **tại đúng trường** trong form. |
| `error.requestId` | Mã theo dõi request để đối chiếu log/server. | Có thể hiện trong trang trợ giúp; không tiết lộ token hoặc dữ liệu riêng tư. |

**Mã lỗi ổn định mới là phần xử lý được**, không phải câu message. Backend có thể đổi câu “Title must not be blank” thành “A title is required” mà app vẫn xử lý đúng `NOTE_TITLE_REQUIRED`. Mã lỗi và tên field cần được quản lý như một phần của hợp đồng, có tài liệu và kiểm thử tương thích.

Trong màn Compose, khi `fieldErrors.title == "required"`, ViewModel/mapper chọn resource `R.string.title_required` (ví dụ “Vui lòng nhập tiêu đề”), đặt `OutlinedTextField(isError=true, supportingText=...)`. Không tạo Snackbar chung “Lỗi 422” rồi bỏ mặc người dùng đoán ô nào sai.

### 4.2. Bảng tình huống và hành động

| HTTP / tình huống | Ví dụ mã lỗi | Hành động phù hợp cho Android |
| --- | --- | --- |
| `400 Bad Request` | `MALFORMED_REQUEST` | Báo request không hợp lệ; nếu lỗi do code client tạo JSON sai thì ghi nhận lỗi kỹ thuật, không retry vô hạn. |
| `401 Unauthorized` | `AUTH_REQUIRED` | Kích hoạt luồng đăng nhập/refresh token theo thiết kế; không retry bằng token cũ vô hạn. |
| `403 Forbidden` | `NOTE_ACCESS_DENIED` | Thông báo không có quyền, không giả vờ xóa/sửa thành công. |
| `404 Not Found` | `NOTE_NOT_FOUND` | Hiển thị trạng thái ghi chú không còn tồn tại; không tự động thay ID khác. |
| `409 Conflict` | `NOTE_REVISION_CONFLICT` | Tải bản mới, hướng người dùng hợp nhất/chọn lại; không ghi đè âm thầm. |
| `412 Precondition Failed` | `ETAG_MISMATCH` | Xử lý xung đột khi API dùng `If-Match`/ETag. |
| `422 Unprocessable Content` | `NOTE_TITLE_REQUIRED` | Hiển thị lỗi inline của `title`. |
| `429 Too Many Requests` | `RATE_LIMITED` | Dừng gửi liên tục, theo `Retry-After`/backoff khi phù hợp. |
| `500/502/503/504` | `SERVICE_UNAVAILABLE` | Coi là lỗi server tạm thời **nếu có chính sách retry**; không hứa thao tác chưa xảy ra. |
| Timeout, mất Wi-Fi, DNS | Không có HTTP status | Trạng thái lỗi kết nối; kiểm tra nguy cơ request đã tới server trước khi retry. |
| HTTP 201 nhưng JSON thiếu `id` hoặc sai kiểu | `INVALID_RESPONSE` phía client | Lỗi vi phạm hợp đồng; không coi response hỏng là thành công. |
| Coroutine bị hủy | `CancellationException`, không phải HTTP | **Truyền tiếp hủy**, không hiện “Lỗi máy chủ” và không retry sai vòng đời. |

Mã `401` có thể được giải quyết bằng refresh token nếu API/kiến trúc xác thực hỗ trợ; phải có giới hạn số lần thử, xử lý refresh thất bại và tránh vòng lặp request. `403` không nhất thiết “đăng nhập lại là xong”; nó là vấn đề quyền theo hợp đồng.

### 4.3. Lỗi validation và lỗi xung đột không giống nhau

Hai lỗi đều có thể xuất phát từ request ghi, nhưng cần xử lý khác:

- **Validation:** tiêu đề rỗng, quá dài, field không hợp lệ. Người dùng **sửa input** rồi gửi lại. Không nên retry tự động cùng một payload không đổi.
- **Conflict:** bản ghi đã được sửa từ nơi khác. Người dùng có thể cần xem phiên bản mới, đối chiếu và quyết định. Tự retry payload cũ mà không kiểm tra revision có thể **ghi đè dữ liệu hợp lệ**.

Ví dụ 409:

```json
{
  "error": {
    "code": "NOTE_REVISION_CONFLICT",
    "message": "Note was changed by another client",
    "fieldErrors": {},
    "requestId": "req_conflict_17"
  }
}
```

Server có thể cung cấp thêm `currentRevision` hoặc ETag để hỗ trợ merge, nhưng chỉ nên dựa vào trường đó nếu hợp đồng đã định nghĩa. Trong sản phẩm thật, xung đột cần cân nhắc địa chỉ dữ liệu, ai sửa, dữ liệu nào được phép giữ và cách thông báo cho người dùng.

### 4.4. Dùng RFC 9457 thay vì tự định nghĩa format?

Nếu API chưa có format lỗi, một lựa chọn tiêu chuẩn là **Problem Details for HTTP APIs (RFC 9457)** với media type `application/problem+json`:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.invalid/problems/invalid-note",
  "title": "Invalid note",
  "status": 422,
  "detail": "Title must not be blank",
  "instance": "/requests/req_8f2d"
}
```

RFC 9457 định nghĩa các trường như `type`, `title`, `status`, `detail`, `instance` và cho phép **extension members** phù hợp (ví dụ danh sách lỗi trường theo schema được hai bên thống nhất). `type` định danh **loại vấn đề**; `instance` định danh một lần xảy ra. Không dùng `detail` thay cho error code có cấu trúc.

**Chọn một định dạng nhất quán cho hợp đồng.** Phần ví dụ Kotlin ở các mục sau tiếp tục dùng dạng `{"error": {...}}` của mục 4.1; nếu server chọn RFC 9457, phải đổi DTO/parser tương ứng, **không parse hai format bằng cách đoán ngẫu nhiên**.

## 5. HTTP error khác lỗi transport, giải mã và hủy coroutine

Một request trong Retrofit/Kotlin có nhiều đường kết thúc:

```mermaid
flowchart TD
    A["Retrofit gọi HTTP"] --> B{"Có HTTP response?"}
    B -->|Không| C{"Coroutine bị hủy?"}
    C -->|Có| D["Truyền CancellationException"]
    C -->|Không| E["IOException/timeout: lỗi kết nối"]
    B -->|Có| F{"HTTP 2xx?"}
    F -->|Không| G["Đọc errorBody và map code/status"]
    F -->|Có| H{"Body đúng schema?"}
    H -->|Không| I["Lỗi giải mã / vi phạm hợp đồng"]
    H -->|Có| J["Kết quả nghiệp vụ thành công"]
```

Phân biệt các trường hợp:

1. **HTTP response 4xx/5xx:** server hoặc gateway đã gửi status. Với Retrofit service trả `Response<T>`, kết quả **thường không ném `HttpException` chỉ vì status lỗi**; bạn cần kiểm tra `response.isSuccessful` và `response.code()`. Nếu service trả trực tiếp body `T`, Retrofit có thể ném `HttpException` cho non-2xx.
2. **Không có HTTP response:** kết nối bị ngắt, timeout, DNS hoặc lỗi I/O. Có thể ném `IOException`, **không có status 0 hoặc JSON error chuẩn** để parse.
3. **Lỗi chuyển JSON:** body có status thành công nhưng sai schema/type, thiếu trường bắt buộc; converter có thể ném `SerializationException` hoặc ngoại lệ riêng theo thư viện. Cần ghi nhận như lỗi tích hợp, không cho UI truy cập `!!` rồi crash.
4. **Cancellation:** `CancellationException` là tín hiệu coroutine không còn phải tiếp tục tác vụ trong scope. **Không nuốt nó** bằng `catch (Exception)` hoặc `runCatching { suspendCall() }` mà không xử lý đúng.

**Mạng lỗi không luôn nghĩa server chưa nhận request.** Client gửi POST, server tạo ghi chú rồi connection đứt trước khi response tới máy là kịch bản hoàn toàn có thể xảy ra. Vì vậy “retry khi timeout” phải đi kèm **idempotency** với thao tác có tác dụng phụ, không đơn thuần gọi lại POST bằng một ID mới.

## 6. Quy tắc retry: phân loại trước, giới hạn sau

| Lỗi/kết quả | Retry tự động? | Điều kiện |
| --- | --- | --- |
| GET bị timeout | Có thể | Giới hạn số lần, backoff, hủy khi không cần; bảo toàn semantics đọc. |
| POST tạo ghi chú timeout | **Chỉ khi có bảo vệ chống trùng** | Giữ nguyên idempotency key/payload theo hợp đồng backend, không tạo thao tác logic mới. |
| 400/422 validation | Không | Người dùng phải sửa input. |
| 401 với token hết hạn | Có thể sau refresh hợp lệ | Giới hạn một luồng refresh, không lặp vô hạn. |
| 403, 404 | Thường không | Cần thay quyền/dữ liệu thay vì retry giống cũ. |
| 409/412 conflict | Không tự gửi lại bản cũ | Làm mới revision, giải quyết xung đột theo nghiệp vụ. |
| 429 | Có thể sau thời điểm cho phép | Tôn trọng `Retry-After` và giới hạn server. |
| 502/503/504 | Có thể | Backoff có giới hạn, tác vụ ghi phải idempotent. |
| JSON response sai schema | Không retry vô hạn | Ghi nhận lỗi contract; cần điều tra phía client/server. |

Một thuật toán retry cần xác định **số lần tối đa**, delay tăng dần, giới hạn tổng thời gian, jitter khi nhiều client cùng retry, hủy khi user không còn cần yêu cầu, và quan trọng nhất là **chức năng có an toàn khi chạy lại hay không**. `Retry-After` có thể là số giây hoặc HTTP-date; `toLongOrNull()` chỉ xử lý dạng số giây, không phải một parser tổng quát.

Nếu dùng WorkManager, `Result.retry()` cho phép framework thử lại dựa trên chính sách backoff đã cấu hình, nhưng WorkManager **không tự khiến request trở thành idempotent**. Chính repository/backend phải bảo đảm việc gửi lại không tạo bản ghi trùng.

## 7. Biểu diễn contract bằng DTO Kotlin và Retrofit

Tạo các lớp **DTO (Data Transfer Object)** theo JSON của server. DTO dành riêng cho tầng mạng, không phải `NoteEntity` của Room hay một composable.

Các khối dưới đây giả sử dự án đã cấu hình:

- Kotlin serialization plugin và `kotlinx.serialization` cho các class có `@Serializable`.
- Retrofit và một **converter tương thích Kotlin serialization** để Retrofit mã hóa/giải mã body thành các DTO, được cấu hình theo phiên bản thư viện đang dùng.
- OkHttp làm transport HTTP; endpoint phải có HTTPS thực khi triển khai sản phẩm.
- Android manifest có quyền `INTERNET` khi dùng mạng, DI cho `NotesApi`/`Repository`.

**Không ghim phiên bản thư viện trong bài**: sử dụng version catalog, Compose/Android Gradle Plugin và cấu hình tương thích của dự án. `@Serializable` **không tự động** làm Retrofit hiểu Kotlin serialization nếu không thêm đúng converter.

### 7.1. Request và response DTO

```kotlin
// data/remote/NoteDtos.kt
import kotlinx.serialization.Serializable

@Serializable
data class CreateNoteRequestDto(
    val title: String,
    val content: String,
    val isPinned: Boolean = false
)

@Serializable
data class UpdateNoteTitleRequestDto(
    val title: String,
    val expectedRevision: Long
)

@Serializable
data class NoteDto(
    val id: String,
    val title: String,
    val content: String,
    val isPinned: Boolean,
    val revision: Long,
    val updatedAt: String
)

@Serializable
data class NotesPageDto(
    val items: List<NoteDto>,
    val nextCursor: String? = null
)

@Serializable
data class ApiErrorDto(
    val code: String,
    val message: String? = null,
    val fieldErrors: Map<String, String> = emptyMap(),
    val requestId: String? = null
)

@Serializable
data class ApiErrorEnvelopeDto(
    val error: ApiErrorDto
)
```

Đây là DTO khớp **contract giả định** ở mục 2–4. `NoteDto.id` là `String` vì server trả `note_123`, không phải `Long`. Trường `revision` và `updatedAt` là dữ liệu server trả, không cho user nhập vào create request.

`NotesPageDto.nextCursor` có `null` khi hết trang, phù hợp schema ví dụ. Nếu backend dùng định dạng khác (ví dụ tên trường `next_cursor`), cần có `@SerialName(...)` hoặc converter mapping chính xác; **không đổi ngẫu nhiên tên bên client rồi chờ server hiểu**.

### 7.2. Retrofit service

```kotlin
// data/remote/NotesApi.kt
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
    @POST("v1/notes")
    suspend fun createNote(
        @Header("Idempotency-Key") idempotencyKey: String,
        @Body request: CreateNoteRequestDto
    ): Response<NoteDto>

    @GET("v1/notes")
    suspend fun listNotes(
        @Query("limit") limit: Int = 20,
        @Query("cursor") cursor: String? = null
    ): Response<NotesPageDto>

    @GET("v1/notes/{noteId}")
    suspend fun getNote(
        @Path("noteId") noteId: String
    ): Response<NoteDto>

    @PATCH("v1/notes/{noteId}")
    suspend fun updateTitle(
        @Path("noteId") noteId: String,
        @Body request: UpdateNoteTitleRequestDto
    ): Response<NoteDto>

    @DELETE("v1/notes/{noteId}")
    suspend fun deleteNote(
        @Path("noteId") noteId: String
    ): Response<Unit>
}
```

**Ý nghĩa `Response<T>`:** nó giữ HTTP code, headers, success body và error body để repository có thể tự phân loại kết quả. Khác với phương thức trả thẳng `NoteDto`, một response `422` thường được trả về như `Response<NoteDto>` có `isSuccessful == false`, chứ không nhất thiết ném exception HTTP.

- `@Path` và `@Query` cho phép Retrofit encode các thành phần URL đúng quy tắc của thư viện; không tự nối query bằng input chưa kiểm tra.
- `@Header("Idempotency-Key")` được dùng cho POST trong **hợp đồng có hỗ trợ**. Nếu server không biết header này, nó **không tự trở nên idempotent**.
- `@DELETE` trả `Response<Unit>` vì contract ở mục 3 dùng `204 No Content`. Đừng cố đọc `NoteDto` ở response này.
- Các phương thức `GET`/`PATCH` cũng phải kiểm tra status và body; code ở mục 8 chỉ triển khai chi tiết **POST** để tập trung vào luồng lỗi.

### 7.3. Không để DTO tràn lên UI

Giữ model ứng dụng ở ranh giới repository:

```kotlin
// data/model/CreatedNote.kt
data class CreatedNote(
    val serverId: String,
    val title: String,
    val revision: Long,
    val updatedAtIso: String
)

fun NoteDto.toCreatedNote() = CreatedNote(
    serverId = id,
    title = title,
    revision = revision,
    updatedAtIso = updatedAt
)
```

Trong ứng dụng Room, có thể có `localId: Long` tự tăng và `serverId: String?` chỉ xuất hiện sau sync. **Không ghép `serverId` vào ô ID Room bằng cách parse phần số của `note_123`**. ID server là chuỗi opaque, không có quy tắc nội bộ mà client được quyền suy luận.

## 8. Ánh xạ response/lỗi tại repository thành kết quả có kiểu

Thay vì để ViewModel phải bắt `IOException`, kiểm tra `response.code()`, đọc `errorBody()` và đoán code server mỗi nơi, tạo một **mô hình kết quả nghiệp vụ** ở data layer.

### 8.1. Định nghĩa kết quả

```kotlin
// data/NoteCreateOutcome.kt
sealed interface CreateNoteOutcome {
    data class Created(val note: CreatedNote) : CreateNoteOutcome
    data class Rejected(val reason: NoteApiFailure) : CreateNoteOutcome
}

sealed interface NoteApiFailure {
    data class InvalidInput(
        val fieldCodes: Map<String, String>
    ) : NoteApiFailure

    data object NeedsSignIn : NoteApiFailure
    data object NoPermission : NoteApiFailure
    data object MissingNote : NoteApiFailure

    data class Conflict(
        val serverCode: String?
    ) : NoteApiFailure

    data class RateLimited(
        val retryAfterSeconds: Long?
    ) : NoteApiFailure

    data class TemporaryServer(
        val status: Int
    ) : NoteApiFailure

    data object ConnectionProblem : NoteApiFailure
    data object InvalidResponse : NoteApiFailure

    data class UnexpectedStatus(
        val status: Int
    ) : NoteApiFailure
}
```

UI nhìn thấy `InvalidInput(fieldCodes)`, `NeedsSignIn` hoặc `RateLimited`, không cần nhập `retrofit2.Response` và cũng không cần biết JSON server đặt trường lỗi ở đâu. **Hợp đồng kết quả phải có ngữ nghĩa rõ:** `ConnectionProblem` có thể xảy ra sau khi server đã xử lý request; không tự tuyên bố thao tác chắc chắn thất bại.

Trong một ứng dụng lớn, nên chia lỗi theo nghiệp vụ như `NoteWriteFailure` và trạng thái sync thay vì dùng một enum khổng lồ cho tất cả feature. Mô hình bên trên đủ cho bài thực hành POST ghi chú.

### 8.2. Repository xử lý thành công, HTTP error, network error và JSON error

```kotlin
// data/RemoteNotesRepository.kt
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.decodeFromString
import retrofit2.Response

data class CreateNoteCommand(
    val title: String,
    val content: String,
    val idempotencyKey: String
)

class RemoteNotesRepository(
    private val api: NotesApi,
    private val json: Json = Json {
        ignoreUnknownKeys = true
    }
) {
    suspend fun createNote(
        command: CreateNoteCommand
    ): CreateNoteOutcome {
        return try {
            val response = api.createNote(
                idempotencyKey = command.idempotencyKey,
                request = CreateNoteRequestDto(
                    title = command.title,
                    content = command.content
                )
            )

            if (response.code() == 201) {
                val body = response.body()
                if (body == null ||
                    body.id.isBlank() ||
                    body.revision < 1L
                ) {
                    CreateNoteOutcome.Rejected(
                        NoteApiFailure.InvalidResponse
                    )
                } else {
                    CreateNoteOutcome.Created(
                        body.toCreatedNote()
                    )
                }
            } else if (response.isSuccessful) {
                // Contract này chỉ chấp nhận 201 cho POST tạo mới.
                CreateNoteOutcome.Rejected(
                    NoteApiFailure.UnexpectedStatus(
                        response.code()
                    )
                )
            } else {
                val error = parseError(response)
                CreateNoteOutcome.Rejected(
                    classifyError(response, error)
                )
            }
        } catch (cancelled: CancellationException) {
            // Không chuyển việc hủy coroutine thành lỗi HTTP/UI.
            throw cancelled
        } catch (io: IOException) {
            CreateNoteOutcome.Rejected(
                NoteApiFailure.ConnectionProblem
            )
        } catch (serialization: SerializationException) {
            CreateNoteOutcome.Rejected(
                NoteApiFailure.InvalidResponse
            )
        }
    }

    private fun parseError(
        response: Response<*>
    ): ApiErrorDto? {
        val body = response.errorBody() ?: return null
        val raw = try {
            body.use { it.string() }
        } catch (io: IOException) {
            return null
        }

        return try {
            json.decodeFromString<ApiErrorEnvelopeDto>(
                raw
            ).error
        } catch (serialization: SerializationException) {
            null
        }
    }

    private fun classifyError(
        response: Response<*>,
        error: ApiErrorDto?
    ): NoteApiFailure {
        return when (val status = response.code()) {
            400, 422 -> NoteApiFailure.InvalidInput(
                fieldCodes = error?.fieldErrors.orEmpty()
            )
            401 -> NoteApiFailure.NeedsSignIn
            403 -> NoteApiFailure.NoPermission
            404 -> NoteApiFailure.MissingNote
            409, 412 -> NoteApiFailure.Conflict(
                serverCode = error?.code
            )
            429 -> NoteApiFailure.RateLimited(
                retryAfterSeconds = response.headers()["Retry-After"]
                    ?.toLongOrNull()
            )
            in 500..599 -> NoteApiFailure.TemporaryServer(
                status
            )
            else -> NoteApiFailure.UnexpectedStatus(
                status
            )
        }
    }
}
```

Các đoạn DTO/interface `NotesApi` và model ở mục 7 **là dependency** của code này, không định nghĩa lại trong tệp repository. Cấu hình Retrofit converter để đọc body thành `NoteDto` cũng phải tồn tại. Mẫu này dùng `Response<T>` có status rõ và mapper dựa trên **contract cụ thể: POST chỉ thành công bằng 201**.

**Những điểm cần hiểu trước khi sao chép:**

1. `try/catch` bắt `CancellationException` trước và **ném lại**, giữ đúng tính hợp tác của coroutine.
2. `IOException` đại diện nhóm lỗi transport/I/O; nó **không chứng minh server chưa tạo ghi chú**.
3. Khi HTTP lỗi, gọi `response.errorBody()?.string()` thông qua `use` **một lần** rồi đóng body. Error body là stream, không nên đọc lặp từ nhiều tầng.
4. `parseError()` có thể trả `null` nếu body trống, sai JSON hoặc proxy trả HTML. Client vẫn phân loại theo **HTTP status** thay vì crash khi parser lỗi.
5. Code nhận `Retry-After` khi header chứa **số giây**. Để hỗ trợ HTTP-date, cần bổ sung parser theo ngữ nghĩa header; không coi mọi chuỗi không parse được là “thử lại ngay”.
6. Code chỉ kiểm tra `id` không rỗng và `revision >= 1` như mức tối thiểu; một contract thật có thể cần validate thêm timestamp, uniqueness, dữ liệu required và định dạng. Một vài converter có thể ném loại ngoại lệ giải mã khác `SerializationException`; xử lý theo thư viện được cấu hình.
7. Ví dụ gọi `body.string()` để ngắn gọn. Trong sản phẩm thật, cần **giới hạn kích thước error body**, kiểm tra `Content-Type`/charset, không log nguyên dữ liệu riêng tư và có kiểm soát memory. Đừng để một error payload khổng lồ trở thành nguồn gây tràn bộ nhớ.
8. `Json(ignoreUnknownKeys=true)` chỉ là bộ parser **error body** trong repository. Hãy cấu hình converter Retrofit nhất quán với schema/version tương ứng; không mặc định converter success cũng dùng chính instance này nếu DI chưa lắp đúng.

Một vấn đề khó hơn là **status và code mâu thuẫn**. Ví dụ server trả `401` nhưng `error.code = "NOTE_TITLE_REQUIRED"`. Client không nên bỏ HTTP status rồi hiển thị lỗi tiêu đề. Hợp đồng backend cần kiểm thử tính nhất quán; client ưu tiên phân loại an toàn (401 yêu cầu đăng nhập), ghi requestId để điều tra.

### 8.3. Giữ chính sách retry ở bên có đủ ngữ cảnh

Repository ở trên **không tự động retry mọi request**. Đó là lựa chọn có chủ đích: repository chỉ trả `ConnectionProblem` hoặc `TemporaryServer` cho bên có đủ bối cảnh quyết định, trong khi idempotency key được truyền vào từ một “thao tác logic” đã tạo trước đó.

Khi bổ sung chính sách retry, không sinh **idempotency key mới** mỗi lần coroutine gọi lại cùng tác vụ. Với offline-first, lưu key cùng thao tác vào Room/outbox để Worker có thể sử dụng lại sau process death; ViewModel chỉ giữ key trong RAM không đủ cho một request cần tiếp tục nhiều giờ sau.

## 9. ViewModel và Compose phản hồi theo loại lỗi

Giả sử màn “Thêm ghi chú” có trường tiêu đề và nút Lưu. Một `UiState` gọn có thể là:

```kotlin
data class SaveUiState(
    val isSaving: Boolean = false,
    val titleError: String? = null,
    val message: String? = null,
    val needsSignIn: Boolean = false
)
```

`titleError` và `message` ở đây là **câu hiển thị do ứng dụng tạo theo ngôn ngữ người dùng**; repository chỉ trả kiểu lỗi/field code. Ví dụ mapper trong ViewModel:

```kotlin
private fun NoteApiFailure.toUiState(): SaveUiState =
    when (this) {
        is NoteApiFailure.InvalidInput ->
            SaveUiState(
                titleError = if (fieldCodes.containsKey("title")) {
                    "Vui lòng kiểm tra tiêu đề"
                } else {
                    null
                },
                message = if (fieldCodes.isEmpty()) {
                    "Dữ liệu chưa hợp lệ"
                } else {
                    null
                }
            )
        NoteApiFailure.NeedsSignIn ->
            SaveUiState(needsSignIn = true)
        NoteApiFailure.NoPermission ->
            SaveUiState(message = "Bạn không có quyền thực hiện")
        NoteApiFailure.MissingNote ->
            SaveUiState(message = "Ghi chú không còn tồn tại")
        is NoteApiFailure.Conflict ->
            SaveUiState(message = "Có phiên bản mới; hãy tải lại")
        is NoteApiFailure.RateLimited ->
            SaveUiState(message = "Thao tác quá nhanh; thử lại sau")
        is NoteApiFailure.TemporaryServer ->
            SaveUiState(message = "Máy chủ đang bận")
        NoteApiFailure.ConnectionProblem ->
            SaveUiState(message = "Mất kết nối; kiểm tra trạng thái lưu")
        NoteApiFailure.InvalidResponse ->
            SaveUiState(message = "Không đọc được phản hồi máy chủ")
        is NoteApiFailure.UnexpectedStatus ->
            SaveUiState(message = "Yêu cầu chưa thể hoàn tất")
    }
```

Đây là **hàm chuyển đổi đặt trong tầng ViewModel/presentation**, cần import các kiểu của mục 8. Các chuỗi cứng giúp người học thấy quy tắc; sản phẩm thật nên dùng `strings.xml`/resource localization, tránh hiển thị trực tiếp `error.message` từ backend nếu thông điệp không ổn định hoặc có thể chứa thông tin kỹ thuật. Trạng thái UI cũng nên biểu diễn loading/saved/sync pending rõ ràng hơn khi có Room và WorkManager.

### 9.1. Dùng callback, không gọi HTTP trực tiếp trong composable

```kotlin
@Composable
fun CreateNoteForm(
    state: SaveUiState,
    title: String,
    onTitleChange: (String) -> Unit,
    onSaveClick: () -> Unit
) {
    Column {
        OutlinedTextField(
            value = title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            isError = state.titleError != null,
            supportingText = {
                state.titleError?.let { Text(it) }
            }
        )
        Button(
            enabled = !state.isSaving,
            onClick = onSaveClick
        ) {
            Text(if (state.isSaving) "Đang lưu..." else "Lưu")
        }
        state.message?.let { Text(it) }
    }
}
```

Đoạn này thuộc Compose Material 3, cần import `Composable`, `Column`, `OutlinedTextField`, `Button`, `Text`. Dùng `collectAsStateWithLifecycle()` ở một route để lấy `SaveUiState` từ ViewModel và truyền vào `CreateNoteForm`. Đây là composable **thuần trình bày**: không chứa Retrofit, không đọc error JSON, không tự sinh/sửa idempotency key.

Hành động `onSaveClick` phải kích hoạt một phương thức ViewModel có guard `isSaving` để tránh double-submit trước khi Compose cập nhật nút `enabled`. Với thao tác idempotency, thiết kế một ID thao tác logic duy nhất cho lần lưu; khi retry do timeout, **tái dùng ID và payload cũ**, thay vì sinh lại UUID trong mỗi lần nhấn “Thử lại”.

### 9.2. Một trạng thái “thất bại” có thể thực chất chưa rõ kết quả

Khi POST timeout, UI **không nên nói dứt khoát “Ghi chú chưa được tạo”**. Server có thể đã tạo ghi chú. Với API hỗ trợ idempotency, ứng dụng có thể retry cùng key, hoặc truy vấn trạng thái thao tác bằng một endpoint/ID do hợp đồng server cung cấp. Với offline-first, UI nên giữ `SavedLocally`/`PendingSync` và cho người dùng tiếp tục làm việc trên bản local.

Ngược lại, khi nhận `422 NOTE_TITLE_REQUIRED`, ứng dụng có thể chắc chắn request **không hợp lệ theo hợp đồng**, hiển thị lỗi cạnh tiêu đề và không cần retry tự động cùng payload.

## 10. Offline-first: từ hợp đồng HTTP đến Room và WorkManager

Với ứng dụng ghi chú có yêu cầu hoạt động khi mất mạng, mô hình dữ liệu cần phân biệt **“lưu trên thiết bị”** với **“đồng bộ lên server”**:

```mermaid
flowchart TD
    A["Người dùng nhấn Lưu"] --> B["Repository + Room transaction"]
    B --> C["Lưu NoteEntity và pending operation"]
    C --> D["Room Flow cập nhật Compose"]
    C --> E["WorkManager: đồng bộ khi có mạng"]
    E --> F["POST/PATCH với key + revision phù hợp"]
    F --> G{"Kết quả"}
    G -->|201/200 hợp lệ| H["Ghi serverId/revision, xóa pending"]
    G -->|Lỗi tạm thời| I["Giữ pending, retry có giới hạn"]
    G -->|409/422| J["Giữ trạng thái cần xử lý, báo UI"]
    H --> D
    I --> C
    J --> D
```

### 10.1. Outbox: giữ thao tác để không mất khi app đóng

Để tránh trường hợp “đã ghi Note vào Room nhưng chưa kịp xếp work trước khi app chết”, một chiến lược là ghi **note local và outbox operation trong cùng Room transaction**. Worker đọc pending operation rồi đồng bộ. Khi thành công, cập nhật trạng thái và xóa outbox theo logic transaction.

Một entity ý tưởng:

```kotlin
@Entity(tableName = "pending_note_ops")
data class PendingNoteOperationEntity(
    @PrimaryKey
    val operationId: String,
    val localNoteId: Long,
    val kind: String,
    val expectedRevision: Long?,
    val createdAtMillis: Long
)
```

Đây là **mô hình minh họa**, cần import Room `Entity`/`PrimaryKey`, thiết kế DAO/transaction và dữ liệu payload thích hợp. Nếu muốn tái hiện chính xác request sau restart, outbox phải có đủ thông tin hoặc trỏ tới snapshot local xác định, không chỉ có tên thao tác. `operationId` có thể đóng vai trò idempotency key nếu backend đã chấp nhận cách dùng đó và phạm vi key được thống nhất.

Việc WorkManager quản lý retry không có nghĩa nó lưu toàn bộ thao tác nghiệp vụ theo schema mà app cần. **Room outbox** giữ trạng thái công việc ở mức dữ liệu; **WorkManager** quyết định thời điểm thực thi theo constraints/backoff.

### 10.2. Cùng key cho mọi lần thử của một thao tác

Giả sử người dùng tạo “Lịch học Compose”:

```text
operationId = op_7c91 (cùng một thao tác logic)
payload     = {title:"Lịch học Compose", content:"...", isPinned:false}

Lần 1:
  POST + Idempotency-Key: op_7c91
  Server tạo note_123, nhưng response bị mất khi mạng đứt.

Lần 2 (retry):
  POST + Idempotency-Key: op_7c91, payload y hệt
  Server nhận ra đã xử lý và trả kết quả theo hợp đồng.
  Không tạo note_124 trùng chỉ vì retry.
```

**Backend phải thực thi** chính sách idempotency: định nghĩa phạm vi key (người dùng/tenant/endpoint), thời hạn lưu, cách phát hiện cùng key nhưng **payload khác**, kết quả replay và bảo vệ đồng thời. Nếu backend không thực thi, việc client tự đặt header `Idempotency-Key` không đủ để chống tạo trùng. Một lựa chọn khác là client tạo **client-side operation ID** và server lưu unique constraint tương ứng.

Đừng tái sử dụng một key cho **hai ghi chú người dùng thật sự muốn tạo riêng biệt**. Một lần lưu mới sau khi thao tác cũ đã được xác nhận hoàn tất là **logical operation mới**.

### 10.3. Phản hồi UI cho đồng bộ nền

| Trạng thái | UI nên hiển thị | Có nên xóa dữ liệu local? |
| --- | --- | --- |
| Room transaction thành công, chưa gửi server | “Đã lưu trên thiết bị · Chờ đồng bộ”. | Không. |
| Worker đang upload | “Đang đồng bộ”, nếu cần. | Không. |
| HTTP 201/200 hợp lệ và local cập nhật thành công | “Đã đồng bộ”. | Có thể xóa **outbox của thao tác đã xác nhận**, không xóa note. |
| Timeout/503 tạm thời | “Chưa đồng bộ · Sẽ thử lại”. | Không; giữ pending. |
| 409 revision conflict | “Có thay đổi ở thiết bị khác · Cần xem lại”. | Không tự ghi đè, giữ đủ dữ liệu để giải quyết. |
| 422 validation không thể tự sửa | “Cần chỉnh sửa ghi chú trước khi đồng bộ”. | Không âm thầm bỏ thay đổi local. |
| 401 token không hợp lệ | “Cần đăng nhập lại để đồng bộ”. | Không retry liên tục cùng token lỗi. |

Trong thiết kế offline-first, **Room thường là nguồn sự thật cho UI**. ViewModel thu thập `Flow` từ repository, dùng `stateIn` và Compose `collectAsStateWithLifecycle()`; Worker cập nhật Room khi sync. Snackbar có thể hữu ích khi đang ở màn hình, nhưng **không thể thay thế một trạng thái pending/error bền vững** mà người dùng cần xem sau khi quay lại ứng dụng.

## 11. Bảo mật, xác thực và quan sát lỗi đúng cách

Một contract có nhiều thông tin phải được thiết kế để **không làm rò rỉ nội dung ghi chú** khi app lỗi.

### 11.1. Authentication và authorization

- **HTTPS** cần được sử dụng khi trao đổi access token và dữ liệu ghi chú. Không gửi nội dung riêng tư qua HTTP plaintext trong môi trường sản phẩm.
- Header `Authorization` nên được gắn bởi cơ chế network/auth layer có chủ đích, không hard-code token trong Composable, DTO hay repository source code.
- Token hết hạn dẫn tới `401` có thể kích hoạt refresh theo hợp đồng đăng nhập; nếu refresh không thành công, chuyển UI sang trạng thái cần đăng nhập. Tránh mở nhiều refresh đồng thời không kiểm soát hoặc loop 401 vô hạn.
- `403` thường nghĩa là có xác thực nhưng không được phép thao tác; không đánh đồng với 401.
- Backend phải kiểm tra **quyền sở hữu từng ghi chú** ngay cả khi client gửi một `noteId` có dạng hợp lệ. UI ẩn nút Xóa không phải kiểm tra quyền trên server.
- Không cho phép response lỗi chứa stack trace, SQL, token, bí mật hệ thống hoặc thông tin ghi chú thuộc người khác.

### 11.2. Logging và correlation ID

Một request có `requestId`/`X-Request-Id` giúp nhóm backend tìm lại sự cố. Log hợp lý:

```text
NotesApi CREATE_FAILED
httpStatus=422
errorCode=NOTE_TITLE_REQUIRED
requestId=req_8f2d
```

Tránh log như sau trong bản phát hành:

```text
Authorization: Bearer eyJ...  ← KHÔNG ghi token
body.content="Nhật ký cá nhân..." ← KHÔNG ghi nội dung riêng tư
email, địa chỉ, số điện thoại      ← KHÔNG ghi nếu không cần thiết
```

Nếu dùng OkHttp `HttpLoggingInterceptor` trong lúc phát triển, cần cấu hình mức ghi log và biện pháp redaction phù hợp; không bật BODY logging cho request/response chứa nội dung nhạy cảm trong release. Request ID có thể đưa vào kênh hỗ trợ mà không phải sao chép toàn bộ payload.

**Không coi mọi server message là văn bản an toàn để hiển thị nguyên xi.** UI nên dùng mã lỗi để chọn câu đã được bản địa hóa. Nếu hiển thị thông điệp do server cấp, cần xem xét nguồn, nội dung có thể chứa dữ liệu riêng tư và định dạng hiển thị. Trong Compose, chuỗi qua `Text()` là văn bản, nhưng điều đó không giải quyết vấn đề thông điệp sai ngữ cảnh hoặc rò rỉ dữ liệu.

### 11.3. Kiểm soát kích thước và thời gian

- Giới hạn chiều dài input, `limit` phân trang, kích thước ảnh/file đính kèm và tổng kích thước request.
- Cấu hình connect/read/write timeout phù hợp; không tự chọn timeout vài phút để che lỗi thiết kế.
- Lỗi 429 phải có chính sách rate limit; tránh retry song song hàng trăm request khiến server càng quá tải.
- Giới hạn số byte error body được đọc/ghi log để tránh backend/gateway trả HTML hoặc dữ liệu quá lớn gây lỗi memory.
- Tránh nhét thông tin nhạy cảm vào path/query vì URL dễ xuất hiện trong log, history hoặc công cụ phân tích.

## 12. Phiên bản và khả năng tương thích của API

**Mã ứng dụng Android không cập nhật đồng loạt như backend.** Một bản phát hành trên Google Play có thể còn được cài nhiều tháng; server thay đổi hôm nay vẫn phải tính đến các client cũ.

### 12.1. Những thay đổi thường tương thích

| Thay đổi phía server | Tương thích? | Điều kiện |
| --- | --- | --- |
| Bổ sung field không bắt buộc trong response JSON | Thường có thể | Client cũ bỏ qua field lạ hoặc converter được cấu hình cho phép. |
| Bổ sung một giá trị enum mới | **Có rủi ro** | Client có nhánh “unknown” hợp lệ, không crash vì `valueOf` cứng. |
| Thay đổi thứ tự các field JSON | Thường có thể | Client parse theo tên field, không dựa vào vị trí. |
| Thay `id` từ String sang số | **Breaking** | DTO/client đang kỳ vọng String. |
| Xóa hoặc đổi tên field bắt buộc | **Breaking** | Client cũ có thể giải mã lỗi. |
| Đổi ý nghĩa `201` thành `202` | **Thay đổi ngữ nghĩa** | Client phải phân biệt đã hoàn tất và đã tiếp nhận. |
| Đổi mã `NOTE_TITLE_REQUIRED` thành một code mới | Có thể breaking | Logic UI phụ thuộc mã máy ổn định; cần chuyển đổi/duy trì tương thích. |
| Thêm field request mới bắt buộc | **Breaking** với client cũ | Cần default, version mới hoặc kế hoạch rollout. |
| Chuyển từ `{"error":...}` sang `application/problem+json` | **Breaking** nếu không hỗ trợ giai đoạn chuyển đổi | Parser và media type phải được cập nhật có kế hoạch. |
| Thay quy tắc idempotency/giới hạn key | Có thể breaking | Client retry có nguy cơ tạo trùng hoặc nhận lỗi mới. |

Hợp đồng nên định nghĩa **schema, required/optional/nullability, giới hạn, default, status map, error code, concurrency, idempotency, phân trang**. Không nên chỉ có một ảnh chụp Swagger của response thành công.

### 12.2. Đặc tả máy đọc được và contract test

OpenAPI có thể mô tả:

- Request schema và response schema cho từng endpoint;
- Các HTTP status thành công/lỗi, media type, parameter ở path/query/header;
- Security scheme như bearer auth;
- Ví dụ request, response và các mã lỗi;
- Ghi chú ngữ nghĩa bổ sung như retry/idempotency mà JSON schema đơn thuần không mô tả hết.

Ví dụ đoạn OpenAPI **rút gọn** cho POST:

```yaml
paths:
  /v1/notes:
    post:
      summary: Create a note
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateNoteRequest'
      responses:
        '201':
          description: Note created
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Note'
        '422':
          description: Validation error
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ApiErrorEnvelope'
        '409':
          description: Revision or operation conflict
```

Đây là **một mảnh tài liệu OpenAPI**, chưa chứa `openapi`, `info` và các `components/schemas` cần thiết để trở thành file đặc tả hoàn chỉnh. Chỉ dùng nó để thấy **status và error response cũng phải được khai báo**, không phải chỉ 201. Phần versioning và codegen phải do backend/mobile cùng kiểm thử; sinh client từ schema không thay thế kiểm tra ý nghĩa nghiệp vụ.

### 12.3. Khả năng thay đổi và fallback an toàn

Khi client có server field mới không quan trọng, cấu hình parser bỏ qua field lạ có thể hữu ích. Nhưng điều này **không** có nghĩa nên nuốt mọi lỗi schema. Thiếu `id` hoặc `revision` bắt buộc sau 201 có thể làm app lưu bản ghi sai, nên phải báo lỗi tích hợp.

Đối với lỗi không nhận diện được: giữ HTTP status và requestId (nếu có), hiển thị thông báo tổng quát không gây hiểu nhầm, gửi thông tin chẩn đoán đã redaction. Đừng phân loại một `unknown error code` thành “thành công” chỉ vì app chưa biết mã đó.

## 13. Kiểm thử hợp đồng: cả success lẫn failure

Kiểm thử API contract phải bao phủ **đường lỗi** trước khi phát hành Android, không chỉ tạo ghi chú thành công trên Wi-Fi ổn định.

### 13.1. Ma trận tối thiểu

| Ca kiểm thử | Phản hồi/môi trường giả | Kỳ vọng tại Repository/UI |
| --- | --- | --- |
| Tạo thành công | `201` + body có `id`, `revision` | `CreateNoteOutcome.Created`, UI báo đúng trạng thái thành công. |
| Thành công HTTP nhưng không có body | `201` + body rỗng | `InvalidResponse`, không tự sinh ID giả. |
| Tiêu đề rỗng | `422` + `fieldErrors.title="required"` | `InvalidInput`, đánh dấu ô tiêu đề và hướng người dùng sửa. |
| Lỗi 422 với body HTML | `422` + text/HTML từ proxy | Parser không crash; vẫn giữ nhóm lỗi HTTP phù hợp. |
| Token không hợp lệ | `401` | `NeedsSignIn`; không retry cùng token vô hạn. |
| Không có quyền | `403` | `NoPermission`; không hiển thị “Cần đăng nhập” nếu đã có xác thực hợp lệ nhưng thiếu quyền. |
| Ghi chú đã bị xóa | `404` cho GET/PATCH/DELETE | `MissingNote`, UI cung cấp đường trở về. |
| Revision xung đột | `409`/`412` | `Conflict`, không tự ghi đè. |
| Giới hạn tốc độ | `429` + `Retry-After: 30` | `RateLimited(30)`, không retry ngay. |
| Server tạm lỗi | `503` | `TemporaryServer(503)`, có thể retry theo backoff nếu an toàn. |
| Lỗi mạng trước response | `IOException`/timeout | `ConnectionProblem`, không khẳng định thao tác đã thất bại ở server. |
| JSON trả sai kiểu | `201` + `id` là số hoặc thiếu field | Lỗi giải mã/`InvalidResponse`, app không crash. |
| Hủy coroutine | Cancel trong lúc request treo | Hủy được truyền tiếp; không bị biến thành `ConnectionProblem`. |
| Retry POST cùng key | Lần đầu mất response, lần hai cùng key/payload | Chỉ **một** tài nguyên được tạo nếu backend hỗ trợ idempotency đúng. |
| Retry POST key cũ nhưng payload khác | Server nhận cùng key, payload khác | Trả conflict theo chính sách; không tự tạo nội dung khác bằng cùng key. |
| Pagination | `nextCursor` hiện rồi null; có record cập nhật giữa trang | Không bỏ sót/nhân đôi theo chính sách server, phân biệt hết dữ liệu và lỗi trang. |

### 13.2. Unit test hàm ánh xạ lỗi

Có thể tách `classifyError` thành một hàm thuần nhận status, error DTO và headers cần thiết để kiểm tra không cần network. Ví dụ định hướng test:

```kotlin
@Test
fun validationErrorMapsToFieldError() {
    val result = classifyFailureForTest(
        status = 422,
        error = ApiErrorDto(
            code = "NOTE_TITLE_REQUIRED",
            fieldErrors = mapOf("title" to "required")
        ),
        retryAfterSeconds = null
    )

    assertEquals(
        NoteApiFailure.InvalidInput(
            mapOf("title" to "required")
        ),
        result
    )
}
```

Đây là **pseudocode của một unit test**: `classifyFailureForTest` là hàm thuần **cần tách/viết thêm từ `classifyError` của mục 8**, không phải API có sẵn. Cần import `@Test` và `assertEquals` từ JUnit. Chủ đích của ví dụ là kiểm tra mapping không phụ thuộc vào mạng thật.

Nếu muốn giữ implementation nguyên như mục 8, có thể dùng **fake `NotesApi`** hoặc công cụ mock Retrofit service để kiểm tra `RemoteNotesRepository.createNote()`; không cần expose phương thức private chỉ vì test.

### 13.3. Kiểm thử Retrofit bằng HTTP server giả

Một công cụ thường dùng là **OkHttp MockWebServer** để trả về status/header/body theo kịch bản và kiểm tra request thực sự gửi. Cấu hình Retrofit test trỏ `baseUrl` vào `mockWebServer.url("/")` cùng converter tương thích. Ví dụ bộ dữ liệu phản hồi:

```json
{
  "error": {
    "code": "NOTE_TITLE_REQUIRED",
    "message": "Title is required",
    "fieldErrors": {
      "title": "required"
    },
    "requestId": "req_test_422"
  }
}
```

Thiết kế test tích hợp:

1. Enqueue `422` với body trên và `Content-Type: application/json`.
2. Gọi `repository.createNote(CreateNoteCommand(...))` trong `runTest`/môi trường coroutine phù hợp.
3. Khẳng định outcome là `Rejected(InvalidInput(...))` và field code chứa `title = required`.
4. Kiểm tra request đã gửi `POST /v1/notes`, JSON body và `Idempotency-Key` đúng; không log token.
5. Lặp với `201`, `401`, `409`, `429`, `503`, body lỗi trống, JSON sai, timeout và hủy.

Một thử nghiệm **end-to-end** cần backend staging theo đúng hợp đồng: test phân quyền, dedup khi retry thực, conflict revision từ hai thiết bị và mất mạng giữa request/response. Fake HTTP client không đủ để chứng minh server thực sự xử lý key/idempotency.

### 13.4. Kiểm thử Compose và WorkManager

Với ViewModel được inject repository giả, Compose UI test nên kiểm tra:

- Lỗi field `title` xuất hiện ngay ở `OutlinedTextField`, không chỉ trong snackbar chung;
- Nút lưu vô hiệu hóa khi `isSaving`, hai lần nhấn nhanh không tạo hai thao tác;
- `401` dẫn tới luồng đăng nhập phù hợp;
- `409` giữ bản nháp để người dùng giải quyết thay đổi;
- Timeout không tự xóa nội dung đang nhập và không tuyên bố server chưa xử lý;
- Trạng thái Room `PendingSync` còn sau khi rời màn hình/tiến trình được dựng lại;
- Worker retry cùng `operationId`/idempotency key mà không tạo ghi chú trùng trên backend kiểm thử.

Sử dụng WorkManager test utilities/thiết bị để xác minh constraints, backoff và việc cập nhật outbox. Đừng suy ra một Worker đã đồng bộ thành công chỉ vì `enqueue(...)` trả về thành công hoặc WorkInfo đang `ENQUEUED`.

## 14. Những sai lầm thiết kế request/response/error thường gặp

| Dấu hiệu | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Client phân nhánh theo `error.message.contains("title")` | Message có thể đổi ngôn ngữ/diễn đạt. | Dùng mã lỗi ổn định và `fieldErrors` có schema. |
| Server trả 200 cho cả lỗi nghiệp vụ, chỉ đặt `success=false` trong JSON | Proxy, cache và client HTTP khó dùng đúng semantics. | Dùng status đúng, kèm error body có cấu trúc theo contract. |
| Mọi lỗi thành “Có lỗi xảy ra” | UI không biết cần sửa input, đăng nhập hay retry. | Phân biệt validation/auth/conflict/rate limit/network/server. |
| JSON 201 thiếu ID mà UI báo lưu thành công | Không kiểm tra payload bắt buộc. | Kiểm tra schema/model; phát `InvalidResponse` nếu sai. |
| DELETE 204 bị parse như JSON | 204 không có body. | Dùng return type phù hợp, không gọi `body()!!`. |
| Một lệnh POST được retry với UUID mới | Server có thể tạo bản sao nếu lần đầu đã xử lý. | Giữ cùng idempotency key cho cùng logical operation, cần server hỗ trợ. |
| WorkManager retry 401/422 mãi | Lỗi không tự biến mất khi gửi cùng payload/token. | Phân loại lỗi vĩnh viễn và lỗi tạm thời. |
| Gặp 409 thì tự gửi phiên bản local lên lại không điều kiện | Ghi đè bản mới từ thiết bị khác. | Dùng revision/ETag và luồng giải quyết xung đột. |
| `Retry-After` bị bỏ qua | Đánh lại 429 ngay, càng bị giới hạn. | Tuân thời điểm cho phép, backoff có giới hạn. |
| API trả String ID nhưng Room lưu bằng parse số | Phụ thuộc định dạng ID không được bảo đảm. | Giữ server ID opaque, ánh xạ local ID riêng. |
| Dùng `null` để ám chỉ không cập nhật trong PATCH mà backend coi là xóa | Hai bên hiểu khác nhau. | Định nghĩa rõ omitted/null/empty và schema. |
| Client sửa JSON field thành dạng khác vì thấy code generator mới | Hợp đồng chưa cập nhật đồng bộ. | Áp versioning/contract test và quy trình phát hành. |
| UI trực tiếp biết `Response<NoteDto>` và `IOException` | Phụ thuộc mạng bị rò rỉ vào trình bày. | Map tại repository sang domain/result types. |
| `catch (Exception)` cho mọi network call | Nuốt `CancellationException` và lỗi lập trình. | Ném lại cancellation; bắt lỗi dự kiến theo thư viện. |
| Error body được đọc nhiều lần ở nhiều tầng | Body stream đã tiêu thụ, parser khác thấy trống. | Parse một lần tại data layer, đóng body đúng cách. |
| Log đầy đủ token, note content ở release | Rò rỉ dữ liệu nhạy cảm. | Redact/log code, status, requestId; bảo vệ dữ liệu. |
| Sau lưu local UI báo “Đã đồng bộ” | Trộn kết quả Room với server. | Tách `SavedLocally`, `PendingSync`, `Synced`. |
| Chỉ có một ví dụ 201 trong tài liệu API | Không rõ 422, 409, 429, timeout và error semantics. | Viết bảng trạng thái và ca kiểm thử cho toàn bộ lỗi. |

## 15. Bài thực hành: hoàn thiện hợp đồng API ghi chú

**Bối cảnh:** Một nhóm phát triển ứng dụng ghi chú bằng Kotlin/Jetpack Compose. Ứng dụng lưu dữ liệu vào Room trước và dùng WorkManager đồng bộ lên backend khi có mạng. Bộ API được thống nhất **trong phạm vi bài thực hành**:

| Thao tác | Endpoint | Thành công | Các trường chính |
| --- | --- | --- | --- |
| Tạo ghi chú | `POST /v1/notes` | `201` | `title` 1–120 ký tự, `content` tối đa 10.000 ký tự, `isPinned` mặc định false. |
| Sửa tiêu đề | `PATCH /v1/notes/{id}` | `200` | `title` và `expectedRevision`. |
| Lấy danh sách | `GET /v1/notes?limit=...&cursor=...` | `200` | `items` và `nextCursor`. |
| Xóa ghi chú | `DELETE /v1/notes/{id}` | `204` | Không có response body. |

Server định nghĩa ID dạng `"note_123"`, thời gian dạng ISO UTC, lỗi JSON theo `{"error":{"code":...}}` và hỗ trợ `Idempotency-Key` cho POST. Trong bài, server bảo đảm **cùng người dùng + cùng key + cùng payload** được xử lý như một thao tác logic trong thời hạn key còn hiệu lực. Nếu key trùng mà payload khác, server trả `409`. Các tình huống bên dưới **độc lập**, không cộng dồn việc tạo/xóa từ câu trước.

### Đề bài

1. Viết JSON request tạo ghi chú tiêu đề “Lịch học Kotlin”, nội dung “Coroutines và Flow”, không ghim. Phân loại `Idempotency-Key`, `Authorization`, `title` và `content` là header hay body.
2. Viết JSON response 201 tối thiểu có `id = "note_123"`, `revision = 1`, `updatedAt = "2026-12-15T09:20:00Z"`, các trường tên/nội dung/ghim tương ứng.
3. Backend trả HTTP `422` với body chứa `error.code = "NOTE_TITLE_REQUIRED"` và `fieldErrors.title = "required"`. ViewModel/Compose nên làm gì? Có nên tự retry cùng request không?
4. Backend trả HTTP `401` và `403` trong hai ca riêng. Mô tả sự khác nhau của hành động UI và vì sao không nên coi hai mã là một lỗi.
5. Người dùng ở phiên bản ghi chú 4 nhưng máy chủ đã ở phiên bản 5. Client PATCH với `expectedRevision = 4` và nhận `409`. Vì sao không tự ghi đè lại? UI cần giữ dữ liệu gì?
6. Lần POST đầu tiên dùng key `op_7c91`, server đã tạo ghi chú nhưng timeout trước khi client đọc response. Khi WorkManager thử lại, key/payload nên thế nào? Điều gì xảy ra nếu client sinh key mới?
7. Lệnh DELETE trả `204 No Content`. Viết quy tắc xử lý response ở Android; có nên gọi `body()!!` hay parse `NoteDto` không?
8. Mất Wi-Fi dẫn đến `IOException` không có HTTP response; server trả `503` là một tình huống khác. Giải thích cách phân loại và retry khi có idempotency.
9. Client nhận JSON `201` nhưng không có field `id`; có được hiển thị “Đã đồng bộ thành công” không? Vì sao?
10. Với mạng đã có lại, Worker đồng bộ một ghi chú đã lưu Room. Chỉ ra các trạng thái **SavedLocally → PendingSync → Synced** và thời điểm người dùng được thấy từng thông điệp.
11. Đề xuất ít nhất **sáu ca kiểm thử** bao gồm một ca body lỗi sai JSON, một ca `429 Retry-After` và một ca cancellation.
12. Nếu API phải đổi từ JSON error custom sang RFC 9457, cần cập nhật những phần nào và làm sao tránh làm hỏng client Android cũ?

### Tự đối chiếu

**1. Request:**

```json
{
  "title": "Lịch học Kotlin",
  "content": "Coroutines và Flow",
  "isPinned": false
}
```

`Idempotency-Key` và `Authorization` là **headers**; `title`, `content` và `isPinned` thuộc JSON **body**. API contract quy định riêng key được giữ nguyên khi retry cùng thao tác.

**2. Response 201:**

```json
{
  "id": "note_123",
  "title": "Lịch học Kotlin",
  "content": "Coroutines và Flow",
  "isPinned": false,
  "revision": 1,
  "updatedAt": "2026-12-15T09:20:00Z"
}
```

Trong thực tế server cần đồng bộ tất cả các trường theo phiên bản/timestamp đã cam kết; client dùng `id`/`revision` server trả, không tự đoán.

**3. Validation 422:** map thành `InvalidInput` có field `title = required`, đặt `isError` và `supportingText` ở ô tiêu đề; **không retry tự động** với payload chưa sửa.

**4. 401 và 403:** `401` yêu cầu xác thực lại/refresh theo chính sách; `403` nói rằng thao tác không được phép, không chắc đăng nhập lại có thể giải quyết. Không hiển thị cùng thông điệp tùy tiện.

**5. Conflict:** `409` cho biết client đang sửa một phiên bản cũ. Giữ bản nháp của người dùng, tải revision mới, hiển thị lựa chọn giải quyết conflict hoặc áp logic merge được đồng thuận, không ghi đè bản server mù quáng.

**6. Retry POST:** dùng lại **`op_7c91` và payload giống hệt** cho cùng logical operation. Server hỗ trợ idempotency thì không tạo bản sao. Nếu sinh key mới, backend có thể xem đó là thao tác tạo khác và tạo thêm ghi chú trùng.

**7. DELETE 204:** xử lý thành công theo status, **không có body** để parse; không dùng `body()!!`/`NoteDto`. Với lỗi 404 cần áp quy tắc hợp đồng riêng, không tự xem là thành công nếu chưa được thống nhất.

**8. Network so với server:** `IOException` nghĩa client chưa có HTTP response (và có thể server đã làm việc); `503` là status lỗi server/gateway đã trả. Cả hai có thể được retry theo backoff **khi an toàn/idempotent**, nhưng không retry 503 vô hạn và không đưa ra kết luận sai về thành công của lần trước.

**9. JSON hỏng:** `201` không có ID bắt buộc là vi phạm contract; coi là `InvalidResponse`. Với ứng dụng offline-first, có thể giữ thao tác ở trạng thái cần đối chiếu/sync thay vì tuyên bố chắc chắn thất bại ở server.

**10. Offline:** `SavedLocally` khi Room transaction ghi thành công; `PendingSync` khi còn pending operation; `Synced` chỉ sau HTTP response hợp lệ và repository cập nhật thành công trạng thái local. WorkManager được lên lịch không đồng nghĩa đã đồng bộ.

**11. Ca kiểm thử:** 201 đủ body, 201 thiếu ID, 422 có fieldErrors, 422 body HTML/sai JSON, 401, 409 revision, 429 với Retry-After, 503, timeout/IOException, cancellation và retry cùng idempotency key. Test network với HTTP server giả, test backend thật cho dedup.

**12. Thay error format:** phải thay OpenAPI/schema, Content-Type, error DTO/parser, mapper và contract tests. Cần versioning hoặc giai đoạn server hỗ trợ cả hai format theo chiến lược thống nhất; không thay âm thầm trong cùng endpoint khi client cũ vẫn cần contract trước.

## Ghi nhớ

Một API contract hữu ích cho Android phải quy định **request đầy đủ, response thành công, lỗi có thể phân loại và chính sách retry**. Dùng HTTP status đúng ngữ nghĩa, error code ổn định và fieldErrors để ViewModel/Compose hướng người dùng sửa vấn đề cụ thể. Repository che `Response<T>`, DTO và ngoại lệ transport; cancellation phải được truyền tiếp. Khi có offline-first, Room giữ dữ liệu local và outbox, WorkManager thực hiện retry có kiểm soát, còn **idempotency do backend và client phối hợp** để tránh tạo trùng. Đừng nói “Đã đồng bộ” khi mới lưu Room, vừa enqueue Worker hoặc chỉ nhận 202 Accepted.

### Tài liệu tham khảo chính thức

- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): repository, phân loại lỗi, main-safe và ranh giới data/UI.
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): Room source of truth, queue, WorkManager, retry/backoff và giải quyết xung đột.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ bền vững, constraint và retry.
- [Retrofit — Square official project](https://square.github.io/retrofit/): giao diện HTTP trong Kotlin/Java, response và converter.
- [OkHttp — Square official project](https://square.github.io/okhttp/): HTTP client, transport, testing và interceptor.
- [Kotlin — Serialization](https://kotlinlang.org/docs/serialization.html): DTO `@Serializable` và giải mã JSON.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ý nghĩa phương thức và status HTTP.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): format `application/problem+json` cho thông tin lỗi máy có thể hiểu.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): mô tả request, response, error schema và security contract.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): hủy coroutine và retry đúng.
