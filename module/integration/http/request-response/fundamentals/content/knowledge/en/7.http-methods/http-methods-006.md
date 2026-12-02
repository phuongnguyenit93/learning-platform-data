# DELETE: yêu cầu loại bỏ quan hệ với tài nguyên đích và giới hạn ý nghĩa

Trong HTTP, **`DELETE` yêu cầu máy chủ gốc loại bỏ mối liên kết giữa tài nguyên được xác định bởi URI đích và chức năng hiện tại của tài nguyên đó**. Diễn đạt này quan trọng hơn cách hiểu thường gặp là “xóa một dòng trong database”. DELETE mô tả **điều client muốn xảy ra tại URI đích**; HTTP không quy định dữ liệu vật lý, bản sao dự phòng, lịch sử phiên bản hay mọi tài nguyên liên quan phải biến mất bằng cách nào.

Ví dụ, client gửi `DELETE /documents/guide-v2` để yêu cầu tài liệu không còn được phục vụ như tài nguyên hiện tại tại URI ấy. Server có thể bỏ liên kết định tuyến, chuyển tài liệu sang lưu trữ, đánh dấu đã xóa, xóa bản ghi, giải phóng file hoặc thực hiện chính sách khác. HTTP chỉ tiêu chuẩn hóa ngữ nghĩa request và response; **cơ chế lưu trữ và chính sách lưu giữ** là trách nhiệm của origin server và hợp đồng ứng dụng.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Ta sẽ đặt DELETE vào toàn bộ vòng đời HTTP request-response: URL chỉ ra tài nguyên, method biểu đạt ý định, request header chứa điều kiện và khả năng của client, server kiểm tra quyền/trạng thái rồi trả status code, response headers và có thể có response body. Cache, redirect, content negotiation, các phiên bản HTTP và lỗi kết nối đều ảnh hưởng cách client quan sát việc xóa.

Sau bài này, bạn có thể:

- Giải thích **đúng và có giới hạn** ngữ nghĩa DELETE theo RFC 9110.
- Phân biệt loại bỏ quan hệ ở URI với xóa vật lý, soft delete, lưu vết và tác động lên tài nguyên liên quan.
- Phân tích `200 OK`, `202 Accepted`, `204 No Content`, `404 Not Found`, `409 Conflict`, `410 Gone` và lỗi khác.
- Giải thích vì sao DELETE **không safe nhưng idempotent**, trong khi response và tác dụng phụ vẫn có thể khác nhau.
- Sử dụng `ETag`/`If-Match` để hạn chế xóa nhầm phiên bản và hiểu kết quả chưa rõ sau timeout.
- Thực hành với `curl`, Java `HttpClient` và quy trình chẩn đoán cache, redirect, xác thực và lỗi truyền tải.

## 1. DELETE yêu cầu loại bỏ điều gì?

Định nghĩa trong RFC 9110, mục 9.3.5, là yêu cầu origin server **remove the association between the target resource and its current functionality**. Có thể hiểu một URI như tên hoặc điểm truy cập hiện tại của một tài nguyên. DELETE yêu cầu server gỡ bỏ quan hệ ấy.

Ví dụ:

```text
https://api.example.com/documents/guide-v2
```

Bảng đọc request:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Scheme | `https` | Sử dụng HTTPS khi truy cập |
| Host | `api.example.com` | Xác định origin/authority |
| Path | `/documents/guide-v2` | Xác định tài nguyên đích |
| Method | `DELETE` | Yêu cầu loại bỏ quan hệ của tài nguyên đích với chức năng hiện tại |
| `If-Match` nếu có | `"document-v7"` | Yêu cầu thực hiện trên phiên bản đã biết |
| `Authorization` nếu có | `Bearer ...` | Mang credentials theo cơ chế API |
| Response status | `204 No Content` | Một cách thông báo việc xóa đã được thực hiện và không cần gửi thông tin thêm |

### 1.1. Phân biệt “gỡ liên kết” và “xóa hết dữ liệu”

Giả sử server lưu tài liệu trong object storage, thông tin phiên bản trong database và các bản sao lưu riêng. Sau khi nhận DELETE, hệ thống có thể:

- Không còn phục vụ tài liệu như tài nguyên hoạt động tại `/documents/guide-v2`.
- Giữ bản sao lưu hoặc lịch sử phiên bản trong thời hạn do chính sách quy định.
- Chuyển sang trạng thái “đã xóa” (soft delete) để có thể khôi phục.
- Duy trì bản ghi audit nhằm theo dõi thao tác.
- Xóa dữ liệu vật lý ngay, nếu hệ thống được thiết kế và cho phép làm vậy.
- Giữ các tài nguyên khác từng liên kết đến tài liệu, hoặc xử lý chúng theo quy tắc nghiệp vụ.

**Không có hành vi nào trong các cách lưu trữ trên được HTTP tự động bảo đảm.** HTTP không quyết định liệu xóa URI có phải là “quên vĩnh viễn dữ liệu” theo pháp lý hay không; API và chính sách dữ liệu phải nói rõ phạm vi, thời gian và tác động của thao tác.

Một tài nguyên cũng có thể có nhiều URI. Xóa quan hệ tại một URI không mặc định xóa tất cả cách truy cập khác hoặc tài nguyên liên quan. Tương tự, không giả định `DELETE /folders/9` sẽ xóa toàn bộ file con; hành vi cascade cần hợp đồng và quyền rõ ràng.

### 1.2. Tại sao không đồng nhất DELETE với SQL DELETE?

```text
HTTP DELETE /documents/guide-v2
    → Yêu cầu ở tầng giao thức tới resource target
    → Server xác thực, kiểm tra ràng buộc, chọn cơ chế triển khai
    → Có thể sửa DB, gỡ mapping, lưu tombstone, đặt job hoặc xóa file
    → Trả HTTP response phù hợp
```

SQL `DELETE FROM documents ...` là một lựa chọn triển khai ở tầng lưu trữ. Client HTTP **không có quyền suy ra** một câu lệnh SQL cụ thể hoặc kiểu xóa vật lý chỉ từ method DELETE.

## 2. Đọc một thông điệp DELETE HTTP/1.1

Giả sử client đã GET tài liệu và biết validator mạnh `ETag: "document-v7"`. Client gửi request:

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com
Accept: application/json
If-Match: "document-v7"

```

Nếu server đã thực hiện yêu cầu và không cần gửi mô tả thêm, response có thể là:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Điều cần đọc:

1. **`DELETE`** là phương thức; **`/documents/guide-v2`** là tài nguyên đích. Path không phải tên câu lệnh SQL.
2. **`Host`** xác định authority trong HTTP/1.1. URI đích và request header quyết định request nào được gửi đến origin.
3. **`If-Match`** là điều kiện tùy chọn để tránh xóa tài nguyên đã thay đổi từ phiên bản client biết.
4. **`Accept`** biểu thị media type client muốn nhận nếu server trả response có nội dung; không quy định request body.
5. **`204 No Content`** xác nhận thao tác đã được thực hiện và không cần gửi thêm response content; client **không parse JSON** từ body rỗng.
6. **`Cache-Control: no-store`** minh họa một chính sách không lưu response theo quy tắc cache. DELETE response vốn không cacheable theo HTTP Semantics.

Request minh họa không có body. **DELETE không cần request body để chỉ ra đối tượng xóa** trong một API thiết kế theo URI tài nguyên; đối tượng đích đã được xác định bằng URL.

### 2.1. DELETE có request body không?

Theo RFC 9110, **nội dung trong request DELETE không có ngữ nghĩa được HTTP định nghĩa chung**; không được mặc định dùng body để đổi ý nghĩa hoặc đích request. Nội dung DELETE còn có thể làm một số hệ thống từ chối request do cách xử lý giữa client, server và proxy không nhất quán hoặc do rủi ro request smuggling. Client **không nên tạo body cho DELETE** trừ khi đã có thỏa thuận trực tiếp với origin server về mục đích và khả năng hỗ trợ.

Nếu một API định nghĩa `DELETE /items/batch` với JSON liệt kê ID, đó là **hợp đồng riêng**; các thành phần trung gian có thể không hỗ trợ tốt và endpoint cần được xem xét kỹ. Với thao tác xử lý một tập lệnh như “xóa hàng loạt”, một phương án khác là **POST đến tài nguyên tác vụ** có schema rõ ràng, ví dụ `POST /bulk-deletions`, khi thiết kế API phù hợp.

**Không gửi một JSON body bất kỳ rồi mặc định nó có nghĩa đối với mọi DELETE.** Sự hiện diện của `Content-Type: application/json` chỉ mô tả kiểu dữ liệu, không định nghĩa ngữ nghĩa DELETE.

## 3. DELETE, GET, PUT, PATCH và POST khác nhau ra sao?

| Method | Ý định cốt lõi | Safe? | Idempotent theo ngữ nghĩa HTTP? |
|---|---|---|---|
| **GET** | Lấy biểu diễn hiện tại của tài nguyên | Có | Có |
| **HEAD** | Lấy metadata phản hồi tương ứng GET, không nhận nội dung | Có | Có |
| **POST** | Yêu cầu tài nguyên đích xử lý nội dung theo ngữ nghĩa riêng | Không | Không mặc định |
| **PUT** | Tạo hoặc thay thế trạng thái tại URI đích theo biểu diễn được gửi | Không | Có |
| **PATCH** | Áp dụng tập thay đổi mô tả trong patch document | Không | Không mặc định |
| **DELETE** | Yêu cầu loại bỏ quan hệ giữa tài nguyên đích và chức năng hiện tại | **Không** | **Có** |

Các ví dụ dễ đối chiếu:

```http
GET /documents/guide-v2 HTTP/1.1
Host: api.example.com
```

Nghĩa: đọc representation tài liệu.

```http
PUT /documents/guide-v2 HTTP/1.1
Host: api.example.com
Content-Type: text/plain

New guide content
```

Nghĩa: yêu cầu đặt trạng thái tài liệu tại URI thành nội dung mới, nếu được cho phép.

```http
PATCH /documents/guide-v2 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"replace","path":"/title","value":"New guide"}]
```

Nghĩa: yêu cầu áp dụng thay đổi theo patch document, nếu representation và format hỗ trợ.

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com

```

Nghĩa: yêu cầu gỡ liên kết giữa tài nguyên tại URI và chức năng hiện tại.

Một tình huống dễ nhầm là **hủy đơn hàng**. Nếu tài nguyên `/orders/123` vẫn cần tồn tại để truy vấn lịch sử và chỉ chuyển trạng thái từ `PENDING` sang `CANCELLED`, API có thể sử dụng `POST /orders/123/cancellation` hoặc `PATCH /orders/123` theo hợp đồng. **Không mặc định DELETE luôn có nghĩa “hủy”** trong mọi lĩnh vực nghiệp vụ.

## 4. Safe và idempotent: tại sao DELETE có thuộc tính này?

### 4.1. DELETE không safe

Method **safe** được hiểu là client không yêu cầu thay đổi trạng thái nghiệp vụ. DELETE ngược lại: nó yêu cầu server gỡ quan hệ của tài nguyên, nên **không safe**.

Do đó không thiết kế API theo kiểu:

```http
GET /documents/guide-v2/delete HTTP/1.1
Host: api.example.com
```

để thực hiện xóa. Trình duyệt, bot tìm kiếm, công cụ preview link hoặc hệ thống prefetch có thể tự gửi GET. Nếu GET thực hiện xóa, một thao tác tưởng như đọc thông tin có thể phá hủy trạng thái nghiệp vụ.

Việc xóa cần method và quyền phù hợp, và với tương tác người dùng thường cần hành động UI rõ ràng. “Safe” ở đây là **thuộc tính ngữ nghĩa HTTP**, không phải lời hứa rằng một API không có lỗ hổng bảo mật.

### 4.2. DELETE idempotent

Một method **idempotent** khi tác động được yêu cầu của nhiều request giống nhau lên server tương đương tác động của một request. DELETE được định nghĩa là idempotent theo ngữ nghĩa method: sau khi đã gỡ quan hệ với tài nguyên ở URI đó, yêu cầu gỡ lại **không tích lũy việc gỡ thêm lần nữa**.

Ví dụ:

```text
Lần 1: DELETE /documents/guide-v2
→ 204 No Content (quan hệ đã được gỡ)

Lần 2: DELETE /documents/guide-v2
→ 404 Not Found (tài nguyên hiện không còn tại URI)

Lần 3: DELETE /documents/guide-v2
→ 404 Not Found
```

Đây là **một cách triển khai có thể hợp lệ**, không phải status bắt buộc. Một API có thể trả `204` cả khi tài nguyên đã vắng mặt hoặc dùng `410 Gone` khi muốn công bố rằng tài nguyên từng tồn tại và hiện đã không còn. **Idempotent không bắt buộc tất cả response giống nhau**.

Cũng không nên đọc thuộc tính idempotent thành “server tuyệt đối không làm việc gì khi gọi lại”: server vẫn có thể ghi access log, thống kê, audit hoặc các tác dụng phụ nằm ngoài tác động mà client yêu cầu. Nếu ứng dụng thực hiện một giao dịch mới mỗi lần gọi DELETE, như tính phí, gửi hàng hoặc khởi tạo lệnh ghi tích lũy không liên quan đến việc gỡ URI, thiết kế đó cần được xem xét lại theo ngữ nghĩa method.

### 4.3. Idempotent không đồng nghĩa an toàn khi retry vô hạn

Nếu client A xóa `/documents/guide-v2`, sau đó client B tạo một tài nguyên mới **cùng URI**, việc A tự động gửi lại DELETE vô điều kiện có thể xóa **tài nguyên mới của B**. Về ngữ nghĩa, DELETE vẫn idempotent, nhưng thao tác trong môi trường cạnh tranh có thể rất nguy hiểm.

Vì vậy cần xác định giới hạn retry, kiểm tra trạng thái và dùng **`If-Match`** nếu client định xóa đúng phiên bản đã đọc.

## 5. Kết quả DELETE: 200, 202, 204 và các trạng thái lỗi

RFC 9110 mô tả ba phản hồi thành công phổ biến theo ý định xử lý:

| Status | Tình huống DELETE điển hình | Client cần làm |
|---|---|---|
| **`200 OK`** | Thao tác xóa đã được thực hiện, response chứa biểu diễn mô tả kết quả | Đọc response body theo `Content-Type` |
| **`202 Accepted`** | Yêu cầu được chấp nhận và có thể sẽ được xử lý, nhưng **chưa được thực hiện xong** | Theo dõi trạng thái tác vụ theo hợp đồng |
| **`204 No Content`** | Thao tác đã được thực hiện và không cần gửi thông tin thêm | Coi là thành công, **không đọc body** |

### 5.1. DELETE thành công với 204 No Content

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content

```

`204` là phản hồi gọn khi không có nội dung kết quả cần trả. **Không có nghĩa dữ liệu đã được xóa vật lý khỏi mọi nơi**; chỉ phản ánh việc server báo thực hiện thành công hành động xóa theo tài nguyên/hợp đồng.

### 5.2. DELETE thành công với 200 OK

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"documentId":"guide-v2","result":"removed"}
```

Server có thể gửi một status representation mô tả kết quả thao tác. `200` không bắt buộc phải mang biểu diễn tài nguyên cũ và không bảo đảm bản sao lưu đã biến mất.

### 5.3. DELETE bất đồng bộ với 202 Accepted

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker
    C->>A: DELETE /exports/old-archive
    A-->>C: 202 Accepted + Location: /jobs/delete-71
    A->>W: Đưa công việc xóa vào hàng đợi
    C->>A: GET /jobs/delete-71
    A-->>C: 200 + status: running
    W-->>A: Hoàn tất hoặc lỗi
    C->>A: GET /jobs/delete-71
    A-->>C: 200 + status: completed/failed
```

`202` nghĩa là request được **chấp nhận để xử lý**; sau đó tác vụ có thể hoàn tất, thất bại hoặc bị hủy. Nó **không chứng nhận đã xóa thành công**. Một API nên công bố cách kiểm tra tác vụ; `Location: /jobs/delete-71` là một thiết kế hữu ích trong ví dụ, không phải header bắt buộc cho mọi `202`.

### 5.4. Đọc mã lỗi thường gặp

| Status | Diễn giải trong DELETE | Hướng xử lý |
|---|---|---|
| `400 Bad Request` | URL, header, điều kiện hoặc dữ liệu yêu cầu không hợp lệ | Kiểm tra request và hợp đồng API |
| `401 Unauthorized` | Thiếu/sai thông tin xác thực | Kiểm tra credentials và `WWW-Authenticate` |
| `403 Forbidden` | Không được phép thực hiện xóa | Kiểm tra quyền caller với đúng tài nguyên |
| `404 Not Found` | Server không tìm thấy hoặc không muốn tiết lộ tài nguyên | Kiểm tra URI/quyền, không suy ra đã xóa vật lý |
| `405 Method Not Allowed` | Đích không hỗ trợ DELETE | Xem `Allow` và tài liệu endpoint |
| `409 Conflict` | Việc xóa xung đột với trạng thái/ràng buộc hiện tại | Đọc lỗi nghiệp vụ, xử lý phụ thuộc liên quan |
| `410 Gone` | Tài nguyên được biết là không còn tại URI và tình trạng có khả năng lâu dài | Ngừng dùng URI cũ theo chính sách |
| `412 Precondition Failed` | Điều kiện `If-Match` hoặc điều kiện HTTP khác không đạt | GET lại/đối chiếu phiên bản |
| `428 Precondition Required` | Server yêu cầu có điều kiện trước khi xóa | Lấy ETag rồi dùng `If-Match` khi thích hợp |
| `429 Too Many Requests` | Vượt giới hạn tần suất | Giảm nhịp; xem `Retry-After` nếu có |
| `500` / `502` / `503` / `504` | Lỗi xử lý hoặc gateway/upstream | Điều tra trạng thái thực và retry có giới hạn |

**`404` không chứng minh một DELETE trước đó thành công**: URI có thể đã sai ngay từ đầu, caller có thể không được tiết lộ sự tồn tại, hoặc tài nguyên đã bị xóa bởi một tác nhân khác. **`410`** cho biết server biết tình trạng không còn có khả năng lâu dài; nó cũng không phải bằng chứng tiêu hủy vật lý dữ liệu.

`409` đặc biệt hữu ích nếu tài nguyên có ràng buộc cần xử lý trước khi gỡ liên kết, ví dụ tài nguyên đang được tham chiếu hoặc có trạng thái không cho phép xóa. Hợp đồng API quyết định có cascade, từ chối hay chuyển sang quy trình xóa bất đồng bộ; **không mặc định DELETE sẽ tự động xóa mọi phụ thuộc**.

## 6. Conditional DELETE: xóa đúng phiên bản với ETag và If-Match

Giả sử client đọc tài liệu lúc 10:00, rồi người khác sửa tài liệu lúc 10:01. Nếu client xóa lúc 10:02 mà không kiểm tra phiên bản, nó có thể xóa một trạng thái chưa từng được người dùng của mình xem.

Dùng **ETag mạnh** và `If-Match` để hạn chế nguy cơ:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /documents/guide-v2
    S-->>A: 200 + ETag "document-v7"
    B->>S: PUT /documents/guide-v2 (cập nhật)
    S-->>B: 204
    Note over S: Tài nguyên hiện ở phiên bản v8
    A->>S: DELETE /documents/guide-v2 + If-Match "document-v7"
    S-->>A: 412 Precondition Failed
    Note over A: GET lại, xác nhận nội dung mới trước khi quyết định xóa
```

Quy trình:

1. Gửi **GET** tới URI và lấy representation cùng `ETag` hiện tại, ví dụ `"document-v7"`.
2. Khi người dùng yêu cầu xóa phiên bản đã xem, gửi DELETE cùng **`If-Match: "document-v7"`**.
3. Server kiểm tra validator hiện tại bằng **so sánh mạnh**. Nếu không khớp, kết quả thường là **`412 Precondition Failed`** và không thực hiện xóa.
4. Client GET lại, đọc trạng thái/phiên bản mới và xác nhận lại ý định nghiệp vụ trước khi gửi yêu cầu tiếp.

`If-Match` sử dụng **strong comparison**. ETag yếu như `W/"document-v7"` không đáp ứng điều kiện so sánh mạnh này. `If-Match: *` chỉ kiểm tra có representation hiện tại ở tài nguyên đích (theo quy tắc precondition); nó **không xác nhận đúng phiên bản**, vì thế không đủ để chống xóa nhầm một bản vừa được cập nhật.

Một số API yêu cầu `If-Match` cho mọi DELETE và trả `428 Precondition Required` nếu thiếu. Đây là chính sách ứng dụng hợp lý cho tài nguyên quan trọng, không phải nghĩa vụ của mọi server HTTP.

### 6.1. Nếu DELETE thành công nhưng response mất, retry nhận 412 thì sao?

Ví dụ lần DELETE đầu với `If-Match: "document-v7"` đã được thực hiện, nhưng client bị timeout. Lần retry tiếp tục gửi điều kiện cũ, trong khi tài nguyên hiện đã vắng mặt hoặc thay đổi, nên server có thể trả `412` hoặc một status như `404` theo hoàn cảnh.

**Không kết luận lần DELETE đầu thất bại chỉ từ `412`/`404` của lần retry.** Hãy đối soát trạng thái và định danh tài nguyên bằng cơ chế API cung cấp. Tuyệt đối không bỏ `If-Match` rồi gửi DELETE vô điều kiện để “cho chắc”, vì URI có thể đã được tái sử dụng cho tài nguyên mới.

### 6.2. Nếu cần yêu cầu xóa chỉ khi tài nguyên chưa thay đổi?

`If-Unmodified-Since` có thể được dùng khi server hỗ trợ thời gian sửa đổi, nhưng ETag thường chính xác hơn về phiên bản representation. Mốc thời gian có độ phân giải và hành vi cập nhật khác nhau; dùng ETag mạnh khi có thể, nhất là với cập nhật cạnh tranh.

## 7. DELETE và retry khi mất response hoặc kết nối

Một tình huống điển hình:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Storage
    C->>S: DELETE /documents/guide-v2
    S->>D: Gỡ liên kết ở URI đích
    D-->>S: Commit thành công
    Note over S,C: Response bị mất trên đường về
    C--xS: Timeout, không thấy HTTP status
    Note over C: Trạng thái xóa chưa rõ
```

**Timeout không chứng minh server chưa xóa.** Ngay cả khi gateway trả `502`/`504`, origin có thể đã áp dụng thay đổi rồi nhưng response bị mất hoặc xử lý lỗi ở công đoạn sau.

Do DELETE idempotent, client **có thể** cân nhắc gửi lại trong các tình huống lỗi truyền tải, nhưng phải xét:

- **Tài nguyên có thể được tạo lại cùng URI** giữa hai lượt, đặc biệt trong hệ thống có ID/slug tái sử dụng. Gửi DELETE vô điều kiện có thể gỡ tài nguyên mới.
- **Có `If-Match` hay không?** Giữ nguyên điều kiện đã sử dụng; nếu nhận `412`, hãy GET/đối soát thay vì bỏ điều kiện.
- **Tác động phụ của ứng dụng có gì?** DELETE có thể kích hoạt job, audit hoặc thông báo; cần đảm bảo cơ chế chống lặp nghiệp vụ khi có tác động quan trọng.
- **Response hiện tại thuộc lượt nào?** `404`/`410` sau retry có thể phản ánh trạng thái đã thay đổi, không xác nhận chính xác chuyện xảy ra ở request đầu.
- **Giới hạn retry thế nào?** Dùng timeout, backoff, số lượt tối đa; tôn trọng `429`/`503` và `Retry-After` khi có.

Với quy trình xóa tài nguyên quan trọng, nên dùng operation ID, job ID hoặc cơ chế đối soát nghiệp vụ do API cung cấp nếu cần chứng cứ hoàn tất. **Idempotency của method không thay thế một hợp đồng xử lý trùng rõ ràng trong hệ thống phân tán.**

## 8. DELETE, cache và dữ liệu GET cũ

**Response DELETE không cacheable.** Theo RFC 9111, khi cache nhận được một **non-error response** cho phương thức unsafe như DELETE, nó phải vô hiệu hóa các response được lưu cho **URI đích** theo quy tắc áp dụng.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant S as Origin
    C->>K: GET /documents/guide-v2
    K->>S: GET /documents/guide-v2
    S-->>K: 200 + ETag "v7" + body cũ
    K-->>C: 200 + body cũ
    C->>K: DELETE /documents/guide-v2
    K->>S: DELETE /documents/guide-v2
    S-->>K: 204 No Content
    Note over K: Invalidate bản GET đã lưu cho URI đích
    K-->>C: 204 No Content
    C->>K: GET /documents/guide-v2
    K->>S: GET do bản cache cũ đã bị invalidated
    S-->>K: 404 Not Found (minh họa)
    K-->>C: 404 Not Found
```

**Điều kiện quan trọng:** một cache chỉ có thể áp dụng trực tiếp cơ chế invalidation cho request/response mà nó quan sát được. Nếu DELETE đi thẳng vào origin, nhưng một CDN độc lập vẫn giữ bản GET cũ, hệ thống có thể cần cơ chế purge hoặc đồng bộ invalidation phù hợp.

Ngoài URI đích, quy tắc cache cũng có thể yêu cầu vô hiệu hóa một số URI xuất hiện trong `Location` hoặc `Content-Location` của non-error response nếu đáp ứng điều kiện, đặc biệt ràng buộc cùng origin. Không giả định mọi URI liên quan trên toàn hệ thống tự mất cache.

`Cache-Control: no-store` có thể được dùng để yêu cầu không lưu một response, nhưng **không phải điều kiện bắt buộc để DELETE làm vô hiệu hóa cache GET**. Xóa tài nguyên không đòi server gửi một `ETag` mới trong response DELETE; nếu tài nguyên không còn representation hiện tại thì không có bản mới để cache.

### 8.1. Có chắc GET sau DELETE luôn trả 404?

Không. Sau DELETE, server có thể:

- Trả **`404 Not Found`** vì URI không còn tài nguyên được phục vụ.
- Trả **`410 Gone`** nếu biết URI từng tồn tại và tình trạng không còn có khả năng lâu dài.
- Cung cấp một representation khác tại cùng URI theo hợp đồng (ví dụ trang thông báo hoặc tài nguyên mới), nếu hệ thống cho phép.
- Trả kết quả tạm thời chưa đồng bộ do mô hình nhất quán cuối cùng hoặc do cache nhiều tầng, dù đây cần được chẩn đoán.

Vì vậy, đừng đánh giá thành công của DELETE chỉ bằng “GET phải 404 ngay lập tức” nếu hợp đồng và mô hình consistency chưa cam kết điều đó. Status DELETE và trạng thái tài nguyên sau xử lý cần được đọc cùng nhau.

## 9. Redirect với DELETE: bảo toàn method và kiểm soát đích mới

Redirect có thể khiến client gửi request mới đến URI trong `Location`. Với DELETE, việc gửi tiếp có thể làm thay đổi tài nguyên **ở một địa chỉ khác**, nên cần kiểm soát kỹ hơn thao tác đọc GET.

Ví dụ:

```http
DELETE /documents/old-guide HTTP/1.1
Host: api.example.com

HTTP/1.1 307 Temporary Redirect
Location: /documents/guide-v2

```

Nếu client theo `307 Temporary Redirect` hoặc `308 Permanent Redirect`, **method của request tiếp theo vẫn là DELETE**. Khi đó ứng dụng phải xác nhận đích mới là nơi người dùng thực sự muốn gỡ quan hệ, và điều kiện quyền/validator vẫn phù hợp.

Các mã redirect đáng phân biệt:

| Status | Ý nghĩa liên quan đến DELETE |
|---|---|
| `301 Moved Permanently` | URI đã chuyển lâu dài; cần kiểm tra cách client xử lý method và redirect |
| `302 Found` | Redirect tạm thời; không tự giả định request DELETE sẽ thành GET |
| `303 See Other` | Hướng client dùng GET để truy xuất URI chỉ kết quả của thao tác |
| `307 Temporary Redirect` | Giữ nguyên method khi theo redirect |
| `308 Permanent Redirect` | Giữ nguyên method khi theo redirect |

`301`/`302` có ngoại lệ chuyển POST thành GET trong một số trường hợp lịch sử; **không dùng ngoại lệ đó để dự đoán hành vi DELETE**. `303` phù hợp khi server muốn client xem trang hoặc tài nguyên kết quả bằng GET.

Để tránh rủi ro, trong ứng dụng sửa/xóa thường nên tắt auto-redirect khi cần kiểm tra `Location`, giới hạn số redirect, kiểm soát origin đích và không tự động chuyển credentials sang host lạ. Không cho phép redirect vòng lặp hoặc thay đổi tenant một cách âm thầm.

## 10. Content negotiation, headers và lỗi xác thực

DELETE thường không mang request body, nhưng client vẫn có thể dùng request header để chỉ rõ loại response mong muốn hoặc điều kiện thực hiện.

| Header | Ví dụ | Ý nghĩa |
|---|---|---|
| `Accept` | `application/json` | Muốn nhận JSON nếu response chứa thông tin kết quả/lỗi |
| `Accept-Language` | `vi, en;q=0.8` | Ưu tiên ngôn ngữ của response nếu server hỗ trợ |
| `Authorization` | `Bearer ...` | Cung cấp chứng thực theo hợp đồng |
| `If-Match` | `"document-v7"` | Chỉ xóa khi representation hiện tại khớp ETag |
| Response `Content-Type` | `application/problem+json` | Media type của nội dung response lỗi, nếu có |
| Response `Location` | `/jobs/delete-71` | Có thể chỉ URI theo dõi hoặc redirect tùy status |
| Response `Retry-After` | `30` | Gợi ý thời gian chờ trong những status phù hợp |
| Response `Allow` | `GET, HEAD, OPTIONS` | Các method được phép khi server trả `405` |
| Response `Cache-Control` | `no-store` | Chính sách lưu response, không thay thế cơ chế invalidation |

`Accept: application/json` **không buộc server phải trả JSON trong `204`**. `204 No Content` theo định nghĩa không có response content. Nếu server trả `200` hoặc `4xx` với JSON, kiểm tra response `Content-Type` trước khi parse.

`401 Unauthorized` thường yêu cầu xác thực hợp lệ và có thể kèm `WWW-Authenticate`; `403 Forbidden` là server từ chối hành động dù hiểu request. Một API có thể dùng `404` để không tiết lộ sự tồn tại tài nguyên khi người gọi không được phép. **Không suy “xóa thành công” chỉ vì nhận `404` từ một request không đủ quyền**.

### 10.1. DELETE request có Content-Type không?

Nếu không có request body, thường không cần `Content-Type` để mô tả body. Header `Content-Type: application/json` không tự tạo ra JSON content và không mang chỉ dẫn xóa.

Nếu một API riêng hỗ trợ DELETE có body, `Content-Type` phải mô tả body đó, nhưng việc sử dụng vẫn cần thỏa thuận rõ ràng với server và cân nhắc tương thích thành phần trung gian như đã nói ở phần 2.

## 11. HTTP/1.1, HTTP/2, HTTP/3: ý nghĩa DELETE không thay đổi

| Phiên bản | Dạng truyền thông điệp | Điểm cần lưu ý |
|---|---|---|
| HTTP/1.1 | Request line văn bản, headers; các thông điệp được xác định ranh giới theo framing | `DELETE /... HTTP/1.1` là phương thức và URI đích, không phải lệnh tại tầng TCP |
| HTTP/2 | Pseudo-header như `:method`, `:path` và frame/stream trên kết nối TCP | Nhiều request chia sẻ kết nối nhưng giữ ngữ nghĩa riêng |
| HTTP/3 | HTTP trên QUIC với stream/frame | Khác tầng truyền tải; nghĩa của DELETE, ETag và status vẫn như HTTP Semantics |

Trong HTTP/2 hoặc HTTP/3, một request có thể được diễn tả bằng pseudo-header:

```text
:method = DELETE
:scheme = https
:authority = api.example.com
:path = /documents/guide-v2
```

DELETE thường không có request body, nhưng response vẫn có header và status. `204` không có response content trong mọi phiên bản. **Không nhầm “không có body” với “không có response”**: server vẫn phải giao tiếp bằng thông điệp HTTP nếu xử lý thành công và kết nối hoạt động.

### 11.1. Khi nào có lỗi truyền tải mà không có status HTTP?

- **DNS** không phân giải được host.
- **TCP/QUIC** không thiết lập hoặc bị cắt trước khi nhận response.
- **TLS** thất bại khi bắt tay bảo mật hoặc xác thực chứng chỉ.
- **Proxy/gateway** mất kết nối khiến client không nhận được response hợp lệ.
- **Timeout** khi request đang được gửi, đang xử lý hoặc response trên đường về.

Khi chưa nhận HTTP response, **không có status code** để đọc; gọi đó là “HTTP 500” là không chính xác. Nếu gateway đã gửi response `502`/`504` thì đó là status thực, nhưng vẫn không chứng minh origin đã hay chưa áp dụng DELETE.

## 12. Quyền truy cập, CSRF và an toàn dữ liệu

DELETE có thể thay đổi trạng thái nghiệp vụ nên cần những kiểm soát tương ứng:

1. **HTTPS:** bảo vệ URL path/query, request headers và response khi trao đổi qua mạng. DELETE không tự mã hóa hoặc chứng thực.
2. **Authentication:** xác định caller; không dựa vào việc biết URI như bằng chứng có quyền xóa.
3. **Authorization:** kiểm tra quyền đối với **đúng resource, tenant, owner và trạng thái** trước khi gỡ liên kết.
4. **Xác nhận trên UI:** những hành động xóa quan trọng cần mô tả hậu quả để người dùng hiểu; tùy sản phẩm có thể cần xác nhận bổ sung.
5. **CSRF:** với web app dùng cookie tự động gửi, cần chống giả mạo request từ site khác. Dùng token CSRF, kiểm tra origin, chính sách cookie thích hợp; DELETE không tự giải quyết CSRF.
6. **CORS:** JavaScript gửi DELETE cross-origin thường phải qua preflight OPTIONS. CORS không thay thế kiểm tra quyền hoặc chống CSRF.
7. **Validation và giới hạn:** kiểm tra ID, quyền, trạng thái tài nguyên, ràng buộc phụ thuộc và rate limit; tránh để client chọn tenant bất kỳ hoặc xóa tài nguyên người khác.
8. **Audit và bảo vệ log:** lưu metadata cần thiết như actor, request ID, tài nguyên, thời điểm, status; không log token hoặc thông tin nhạy cảm không cần thiết.
9. **Retention và quyền riêng tư:** nếu sản phẩm hứa xóa dữ liệu vĩnh viễn hoặc theo thời hạn, triển khai quy trình và bằng chứng phù hợp bên ngoài ngữ nghĩa HTTP DELETE.

**HTTP DELETE không đồng nghĩa tự đáp ứng yêu cầu xóa dữ liệu theo luật hoặc chính sách nội bộ.** Nó là một phương thức giao thức; độ sâu của việc xóa phải do hệ thống định nghĩa, thực hiện và kiểm chứng.

### Trình duyệt HTML form có gửi DELETE trực tiếp không?

Form HTML thông thường hỗ trợ chủ yếu **GET** và **POST**, không gửi DELETE trực tiếp chỉ bằng thuộc tính `method="DELETE"`. Ứng dụng web có thể dùng JavaScript `fetch(..., { method: "DELETE" })` hoặc thiết kế POST tới một thao tác riêng theo kiến trúc server. Việc framework hỗ trợ method override không thay đổi ngữ nghĩa HTTP trên đường truyền nếu request thực tế vẫn dùng POST; cần hiểu rõ cách middleware diễn giải.

## 13. Thực hành với curl

Các domain `example.com` dưới đây là địa chỉ minh họa, không được giả định có endpoint hoạt động thật.

### 13.1. Xem hiện trạng trước khi DELETE

```bash
# Đọc tài nguyên và ETag trước khi quyết định xóa
curl -i 'https://api.example.com/documents/guide-v2'
```

Quan sát `200 OK`, `ETag`, `Content-Type` và nội dung nếu có. Nếu server trả `ETag: "document-v7"`, có thể dùng làm điều kiện mạnh cho DELETE.

### 13.2. DELETE có điều kiện

```bash
curl -i -X DELETE \
  'https://api.example.com/documents/guide-v2' \
  -H 'If-Match: "document-v7"' \
  -H 'Accept: application/json'
```

`-X DELETE` chỉ định method; `-i` hiển thị response headers và body nếu có. `If-Match` trong ví dụ là **giá trị minh họa**, phải lấy từ representation thực trước khi sử dụng.

Khi thấy:

- `204`: server đã xử lý thành công và response không có body.
- `200`: kiểm tra `Content-Type` rồi đọc status representation nếu server gửi.
- `202`: yêu cầu đã được nhận, cần theo dõi tiến độ.
- `412`: phiên bản không còn phù hợp; GET lại và quyết định.
- `404`/`410`: URI không còn tài nguyên theo cách server báo; không suy ra mọi bản sao dữ liệu đã bị xóa.

### 13.3. Kiểm tra method được phép

```bash
curl -i -X OPTIONS \
  'https://api.example.com/documents/guide-v2'
```

Nếu server cung cấp `Allow`, có thể biết tài nguyên có công bố hỗ trợ DELETE hay không. Tuy nhiên không phải mọi endpoint trả thông tin capability đầy đủ trong OPTIONS; tài liệu API là nguồn mô tả hợp đồng chính thức.

### 13.4. Quan sát redirect và timeout

```bash
curl -v -i --max-time 10 -X DELETE \
  'https://api.example.com/documents/guide-v2'
```

Lệnh `-v` giúp đọc headers và các bước kết nối; không tự dùng `-L` để theo redirect DELETE sang một URI chưa kiểm tra. Nếu command timeout, **trạng thái xóa có thể chưa rõ**; đối soát bằng GET/job status và log của hệ thống.

Trong Windows PowerShell 5.1, dùng `curl.exe` để tránh alias `curl`; ký tự `\` nối dòng trong ví dụ phù hợp shell Unix, còn PowerShell có cú pháp riêng hoặc có thể viết lệnh thành một dòng.

**Không thực hành DELETE trên tài nguyên thật khi chưa xác định môi trường thử nghiệm và quyền thao tác.** Nên dùng resource test có thể tạo lại được và endpoint do nhóm học tập kiểm soát.

## 14. DELETE bằng Java HttpClient (Java 11+)

Java `java.net.http.HttpClient` có phương thức tiện ích `.DELETE()` để tạo request DELETE không có request body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class DeleteExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/documents/guide-v2"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .header("If-Match", "\"document-v7\"")
                .DELETE()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int status = response.statusCode();
        System.out.println("Status: " + status);

        if (status == 204) {
            System.out.println("Đã xóa theo ngữ nghĩa API; không có body.");
        } else if (status == 200) {
            System.out.println("Đã xử lý: " + response.body());
        } else if (status == 202) {
            System.out.println("Đã tiếp nhận; cần theo dõi tác vụ.");
        } else if (status == 404 || status == 410) {
            System.out.println("Tài nguyên không còn được phục vụ tại URI.");
        } else if (status == 412) {
            System.out.println("ETag không khớp: GET lại và đối chiếu.");
        } else if (status == 409) {
            System.out.println("Xóa xung đột với trạng thái/ràng buộc hiện tại.");
        } else {
            System.out.println("Cần xử lý HTTP status " + status);
        }

        response.headers().firstValue("Location")
                .ifPresent(value -> System.out.println("Location: " + value));
    }
}
```

Các điểm cần giải thích:

- **`.DELETE()`** chọn method DELETE và không tạo request body. Java không bắt buộc có JSON để xác định đối tượng; URI đích đã chỉ ra nó.
- **`.header("If-Match", ...)`** giúp thực hiện cập nhật có điều kiện. Trong ứng dụng thật phải lấy ETag từ GET và kiểm tra đó là validator phù hợp.
- **`Redirect.NEVER`** giúp quan sát phản hồi `3xx` thay vì âm thầm gửi thêm DELETE tới URI khác. Chọn cách xử lý redirect theo hợp đồng.
- **`.statusCode()`** chỉ xuất hiện khi đã nhận được HTTP response.
- **`204`** không có body; **`202`** không khẳng định tác vụ đã hoàn tất; **`404`** không chứng minh client vừa xóa thành công.
- Khi `send(...)` ném `IOException` do DNS, TLS, kết nối hoặc timeout, client có thể chưa nhận response và cần **đối soát** trước khi quyết định retry. `InterruptedException` cần được xử lý nhất quán với quản lý luồng ứng dụng.

Ví dụ dùng domain minh họa nên không có bảo đảm chạy được; code có thể biên dịch khi dùng Java 11+, nhưng kết nối và status thực phụ thuộc server triển khai.

### 14.1. Trình duyệt gửi DELETE bằng fetch

```javascript
async function removeDocument(id, etag) {
  const url = "/api/documents/" + encodeURIComponent(id);
  const response = await fetch(url, {
    method: "DELETE",
    headers: {
      "If-Match": etag,
      "Accept": "application/json"
    },
    credentials: "same-origin",
    redirect: "manual"
  });

  if (response.status === 204) return { removed: true };
  if (response.status === 202) return { pending: true };
  if (response.status === 412) return { stale: true };

  return { ok: response.ok, status: response.status };
}
```

Đây là ví dụ đơn giản về method, URI và status. Trong ứng dụng thật, cần có thêm xử lý lỗi mạng, quyền, CSRF, CORS, redirect, xác thực phiên bản và contract của API; `redirect: "manual"` trên trình duyệt có giới hạn thông tin chuyển hướng nhất định theo Fetch, nên không mặc định JS đọc được mọi `Location` cross-origin.

## 15. Quy trình chẩn đoán khi DELETE “không xóa được”

Kiểm tra từ ngoài vào trong:

1. **URI và method:** đúng scheme, host, path, query chưa? Client có gửi DELETE thật hay framework đã chuyển thành GET/POST? URI chỉ đúng tài nguyên cần gỡ?
2. **Kết nối:** DNS, TCP/QUIC, proxy và TLS có thành công không? Có nhận được HTTP response hợp lệ chưa?
3. **Xác thực/phân quyền:** `401` là thiếu/sai credentials; `403` là bị từ chối. Server có che giấu tài nguyên bằng `404` không?
4. **Điều kiện phiên bản:** có `If-Match` không, validator có đúng trạng thái hiện tại không? `412` có báo tài nguyên đã thay đổi hoặc request đầu trước đó đã thành công?
5. **Trạng thái tài nguyên:** đang có phụ thuộc hoặc quy tắc không cho xóa khiến `409` không? Có cơ chế soft delete/asynchronous delete không?
6. **Status response:** `204` và `200` thể hiện thao tác đã được thực hiện; `202` chỉ là chấp nhận xử lý. Body lỗi có định dạng đúng với `Content-Type` không?
7. **Redirect:** có `307`/`308` khiến method DELETE được gửi tới URI khác không? Client có tự theo `Location` mà không kiểm tra không?
8. **Cache và tính nhất quán:** GET sau DELETE có đọc từ CDN/replica cũ không? Cache có quan sát request unsafe và invalidated đúng chưa?
9. **Retry:** response có thể đã mất sau khi server commit? URI có thể đã được tái sử dụng? Có cần đối soát trước khi gửi lại?
10. **Chính sách dữ liệu:** API nói “xóa” là gỡ truy cập, soft delete, lưu lại để khôi phục hay xóa vật lý? Có quy trình và bằng chứng riêng nếu cần bảo đảm lưu giữ/xóa vĩnh viễn không?

Các lỗi thường gặp:

| Triệu chứng | Nhận định cần kiểm chứng | Cách xử lý |
|---|---|---|
| DELETE trả `204` nhưng vẫn thấy dữ liệu qua GET | Cache cũ, replica trễ, URI khác hoặc hợp đồng có trạng thái lưu trữ | Kiểm tra origin, cache và tài nguyên thực |
| DELETE trả `202` nhưng client báo “đã xóa hoàn tất” | Nhầm accepted với completed | Theo dõi job hoặc endpoint trạng thái |
| Lần đầu `204`, lần sau `404` | Có thể đã gỡ liên kết sau lượt đầu | Không coi status khác là mất idempotency |
| DELETE trả `412` | `If-Match` không khớp | GET lại và xin quyết định sau thay đổi |
| DELETE trả `409` | Có ràng buộc hiện tại như tài nguyên phụ thuộc | Xử lý nghiệp vụ theo hợp đồng; tránh xóa cascade tùy tiện |
| DELETE trả `405` | Endpoint không hỗ trợ method | Kiểm tra `Allow` và API docs |
| DELETE trả `404` mà không biết đã xóa chưa | URI sai, quyền không đủ hoặc tài nguyên đã không còn | Đối soát định danh, audit, operation ID |
| Client gửi DELETE body nhưng gateway từ chối | Body DELETE không có ngữ nghĩa HTTP chung | Dùng hợp đồng được hỗ trợ, cân nhắc POST tác vụ |
| DELETE đi qua `307` tới host lạ | Client tự follow giữ nguyên method | Tắt auto-redirect, kiểm tra đích và quyền |
| Client timeout nhưng không có status | Lỗi transport hoặc response mất | Kiểm tra log và trạng thái trước retry |
| Gửi lại DELETE xóa nhầm tài nguyên mới tại cùng URI | URI được tái sử dụng giữa các lượt | Dùng validator/định danh bất biến và retry có kiểm soát |

### Tình huống: DELETE đã commit nhưng API trả 500

Server có thể gỡ liên kết tài nguyên rồi gặp lỗi khi tạo response hoặc ghi thêm bước vận hành, dẫn đến `500`. Vì thế client không nên kết luận “chưa có gì thay đổi” chỉ từ `500`. Nếu thao tác ảnh hưởng tài nguyên quan trọng, cần dựa vào trạng thái hiện tại, audit và transaction/job ID để phân biệt giữa lỗi chưa áp dụng và lỗi sau commit.

## 16. Bài tập tự kiểm tra

**Câu 1.** `DELETE /documents/guide-v2` trả `204 No Content`. Có thể kết luận file bị xóa vật lý khỏi tất cả backup và hệ thống lưu trữ không?

*Đáp án:* Không. HTTP DELETE chỉ yêu cầu gỡ quan hệ giữa URI tài nguyên và chức năng hiện tại. Cơ chế xóa vật lý và lưu giữ do hệ thống/hợp đồng quyết định.

**Câu 2.** Lần một DELETE trả `204`, lần hai trả `404`. DELETE có mất tính idempotent không?

*Đáp án:* Không. Idempotency nói về tác động được yêu cầu, không đòi response status luôn như nhau. Sau khi quan hệ đã bị gỡ, request tiếp theo có thể trả `404`.

**Câu 3.** Một DELETE trả `202 Accepted` kèm job ID. Có thể thông báo đã xóa xong ngay không?

*Đáp án:* Không. `202` chỉ cho biết yêu cầu được chấp nhận để xử lý. Cần kiểm tra trạng thái tác vụ hoặc cơ chế xác nhận hoàn tất.

**Câu 4.** Client GET tài liệu nhận `ETag: "v7"`; một client khác sửa thành v8. DELETE có `If-Match: "v7"` nên nhận gì?

*Đáp án:* Thông thường `412 Precondition Failed` khi điều kiện không khớp. Client phải GET lại, xem trạng thái mới rồi quyết định có muốn xóa nữa không.

**Câu 5.** Vì DELETE là idempotent, có được retry vô điều kiện bao nhiêu lần tùy ý không?

*Đáp án:* Không. Retry có thể xóa một tài nguyên mới được tạo tại cùng URI sau lần đầu. Cần giới hạn retry, điều kiện phiên bản và đối soát kết quả.

**Câu 6.** Một API `DELETE /folders/9` nhận request. Có phải mọi tài liệu bên trong folder đều bị xóa theo RFC 9110 không?

*Đáp án:* Không. DELETE không tiêu chuẩn hóa cascade hoặc cách xử lý quan hệ phụ thuộc. Hợp đồng ứng dụng phải nói rõ.

**Câu 7.** Server nhận `DELETE` với body `{"ids":[1,2,3]}`. Mọi proxy và server HTTP có bắt buộc hiểu danh sách ID đó không?

*Đáp án:* Không. DELETE request content không có ngữ nghĩa chung trong HTTP; phải có hợp đồng và xác nhận tương thích rõ ràng. Có thể chọn một tài nguyên tác vụ POST cho thao tác batch.

**Câu 8.** Client nhận `307` sau DELETE và tự đi theo `Location`. Method ở request tiếp theo là gì?

*Đáp án:* Vẫn là DELETE. Phải kiểm tra URI đích, quyền, origin và nguy cơ xóa nhầm trước khi follow.

**Câu 9.** DELETE thành công, nhưng CDN trả phiên bản GET cũ. Do method DELETE không cacheable nên hiện tượng này chắc chắn không thể xảy ra?

*Đáp án:* Không. Cache chỉ tự invalidated theo request/response unsafe mà nó quan sát và quy tắc áp dụng. Nếu luồng xóa không qua CDN hoặc dữ liệu từ replica trễ, cache/cấu hình có thể vẫn cho dữ liệu cũ.

**Câu 10.** Trình duyệt gọi DELETE bị timeout. Có status HTTP nào để phân loại lỗi nếu chưa nhận response?

*Đáp án:* Không. Đây có thể là lỗi DNS, TLS, kết nối hoặc timeout trước HTTP response. Cần phân biệt lỗi transport với status do server trả và đối soát xem thao tác đã được thực hiện hay chưa.

## 17. Ghi nhớ để ứng dụng

**DELETE = yêu cầu server gỡ quan hệ giữa tài nguyên tại URI đích và chức năng hiện tại của nó.** HTTP không bảo đảm xóa vật lý, xóa bản backup, xóa liên đới hay chính sách khôi phục. DELETE **không safe** vì yêu cầu thay đổi trạng thái, nhưng **idempotent** theo tác động được yêu cầu; response của các lượt DELETE có thể khác nhau.

Khi tích hợp, hãy đọc toàn bộ hành trình: URI xác định tài nguyên, DELETE diễn đạt ý định, `Authorization` và `If-Match` bảo vệ quyền/phiên bản, status phân biệt hoàn tất và chấp nhận xử lý (`200`/`204` so với `202`), response headers giúp diễn giải redirect, content negotiation và lỗi. Kiểm tra cache invalidation, khả năng URI được tái sử dụng, retry có giới hạn và trạng thái không chắc chắn sau lỗi mạng trước khi kết luận thao tác đã hoàn tất đúng nghiệp vụ.

### Tài liệu chuẩn để tra cứu thêm

- [RFC 9110 — HTTP Semantics, mục 9.3.5 DELETE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.5): ngữ nghĩa DELETE, tác động và giới hạn của phương thức, status thành công và caching.
- [RFC 9110 — mục 9.2 Method Properties](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2): safe và idempotent.
- [RFC 9110 — mục 13 Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13): `If-Match`, ETag và các preconditions.
- [RFC 9110 — mục 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `202`, `204`, `404`, `409`, `410`, `412`, `428` và các lỗi khác.
- [RFC 9111 — HTTP Caching, mục 4.4 Invalidation](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.4): vô hiệu hóa bản cache sau unsafe method.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): biểu diễn thông điệp HTTP trên các phiên bản giao thức.
