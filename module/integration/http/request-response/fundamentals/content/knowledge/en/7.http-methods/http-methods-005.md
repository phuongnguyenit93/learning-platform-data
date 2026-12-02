# PATCH: áp dụng thay đổi từng phần theo định dạng được thỏa thuận

**PATCH** là phương thức HTTP dùng để yêu cầu server **áp dụng một tập thay đổi được mô tả trong nội dung request lên tài nguyên đích**. Nội dung request của PATCH thường là **patch document**: tài liệu có định dạng và quy tắc thực thi được client và server thống nhất. Nó mô tả *phải thay đổi những gì* thay vì nhất thiết gửi lại toàn bộ trạng thái mong muốn của tài nguyên.

Ví dụ, người dùng chỉ muốn đổi tên hiển thị trong hồ sơ có nhiều trường. Client có thể gửi `PATCH /profiles/u42` với một chỉ dẫn thay trường `displayName`, thay vì truyền một representation hồ sơ đầy đủ như cách thường dùng với PUT. Tuy nhiên, **PATCH không có nghĩa mặc định rằng mọi JSON gửi lên sẽ được trộn vào object hiện tại**. Cách hiểu nội dung phụ thuộc vào **media type của patch document** và hợp đồng API: JSON Patch, JSON Merge Patch hay một định dạng khác đều có quy tắc riêng.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Để sử dụng PATCH chính xác, cần hiểu trọn hành trình HTTP request-response qua URL, method, status code, request/response header, body, phiên bản giao thức và kết nối; đồng thời phân tích cache, redirect, content negotiation, cập nhật cạnh tranh và lỗi truyền tải.

Sau bài học, bạn có thể:

- Giải thích ngữ nghĩa PATCH và phân biệt PATCH với PUT, POST và GET.
- Đọc và xây dựng hai định dạng phổ biến: **JSON Patch** (`application/json-patch+json`) và **JSON Merge Patch** (`application/merge-patch+json`).
- Áp dụng quy tắc **atomicity**: toàn bộ tập thay đổi thành công hoặc không thay đổi gì, kể cả khi một thao tác ở giữa bị lỗi.
- Sử dụng `ETag`, `If-Match`, `412 Precondition Failed` để giảm nguy cơ ghi đè khi có nhiều client cập nhật cùng tài nguyên.
- Phân tích tính idempotent của từng loại thao tác, retry khi mất response, caching, redirect và lỗi HTTP/transport.
- Thực hành PATCH với `curl` và Java `HttpClient`.

## 1. PATCH thực sự yêu cầu server làm gì?

Theo RFC 5789, PATCH yêu cầu server **áp dụng tập thay đổi mô tả bởi request content** lên tài nguyên được xác định bằng Request-URI. Đây là sự khác biệt chính với PUT: PUT dùng nội dung request để **tạo hoặc thay thế trạng thái tại tài nguyên đích**, còn PATCH dùng nội dung request làm **tài liệu thay đổi** trên trạng thái hiện có.

Giả sử GET trả trạng thái hồ sơ:

```http
GET /profiles/u42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh","emailNotifications":true}
```

Client muốn đổi tên thành `Linh`, giữ nguyên múi giờ và tùy chọn thông báo. Nếu API hỗ trợ JSON Patch, client có thể gửi:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json
If-Match: "profile-v7"
Content-Length: 55

[{"op":"replace","path":"/displayName","value":"Linh"}]
```

Server kiểm tra quyền, phiên bản hiện tại, cú pháp và điều kiện của patch document rồi áp dụng thay đổi. Nếu thành công, có thể trả:

```http
HTTP/1.1 204 No Content
ETag: "profile-v8"
Cache-Control: no-store

```

GET tiếp theo có thể cho thấy:

```json
{
  "displayName": "Linh",
  "timezone": "Asia/Ho_Chi_Minh",
  "emailNotifications": true
}
```

Điểm cần hiểu:

1. **`/profiles/u42` là tài nguyên đích**, không phải một method tên “update-profile”. Quyền sửa và cấu trúc dữ liệu do API quy định.
2. **`PATCH`** biểu đạt ý định *áp dụng thay đổi*. PATCH có thể làm thay đổi trạng thái nên không thuộc nhóm method safe.
3. **`Content-Type: application/json-patch+json`** nói rằng body sử dụng **JSON Patch**, có các thao tác như `replace`, `add`, `remove`.
4. **`If-Match`** bảo vệ request khỏi áp dụng trên một phiên bản không còn đúng như client biết.
5. **`204 No Content`** báo thành công nhưng **không có response body**; không nên cố parse JSON rỗng.
6. **`ETag`** ở response, nếu được cung cấp, giúp client biết validator của representation mới.
7. **Request body chỉ có chỉ dẫn đổi một trường**; nó không phải biểu diễn hồ sơ đầy đủ.

Hành trình khái quát:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as API Server
    participant D as Database
    C->>S: GET /profiles/u42
    S-->>C: 200 OK + ETag "profile-v7" + JSON
    C->>S: PATCH /profiles/u42 + If-Match "profile-v7" + patch document
    Note over S: Kiểm tra quyền, Content-Type, ETag và chỉ dẫn patch
    S->>D: Áp dụng toàn bộ thay đổi trong một giao dịch
    D-->>S: Commit thành công
    S-->>C: 204 No Content + ETag "profile-v8"
```

## 2. Phân biệt patch document với representation và request body

Ba khái niệm dễ nhầm:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Tài nguyên** | `/profiles/u42` | Đối tượng mà URI xác định |
| **Representation hiện tại** | `{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}` | Dữ liệu mô tả trạng thái tài nguyên, thường nhận từ GET |
| **Patch document** | `[{"op":"replace","path":"/displayName","value":"Linh"}]` | Chỉ dẫn thay đổi trạng thái, được gửi trong PATCH |

Trong HTTP/1.1, một request PATCH vẫn có cấu trúc tương tự các method khác:

```text
PATCH /profiles/u42 HTTP/1.1   ← method + request target + version
Host: api.example.com         ← xác định authority
Content-Type: ...             ← định dạng patch document
If-Match: "profile-v7"        ← điều kiện phiên bản
Content-Length: ...           ← độ dài request content, nếu dùng framing này

...patch document...          ← request body
```

**Request `Content-Type` mô tả ngữ nghĩa định dạng patch document**, còn request `Accept` (nếu có) cho biết client muốn **response** có media type nào. `Accept: application/json` không có nghĩa server hỗ trợ JSON Patch; để công bố định dạng PATCH được phép, server có thể dùng header **`Accept-Patch`** (phần 10).

Body của PATCH có thể là JSON Patch, Merge Patch, một loại patch cho XML hoặc định dạng riêng được thỏa thuận. Không có một cách diễn giải body dùng chung cho tất cả PATCH. Vì vậy:

- `Content-Type: application/json` chỉ nói body là JSON thông thường; nó **chưa định nghĩa** semantics của tập thay đổi.
- `Content-Type: application/json-patch+json` và `application/merge-patch+json` dùng cho **hai tiêu chuẩn khác nhau**.
- Server phải kiểm tra media type, quyền và nội dung patch; không áp dụng chỉ dẫn mà chưa xác minh phạm vi trường được phép sửa.

## 3. JSON Patch (RFC 6902): danh sách thao tác có thứ tự

**JSON Patch** biểu diễn tập thay đổi bằng **mảng các đối tượng thao tác**. Mỗi thao tác có trường `op` và thường có `path`; tùy loại thao tác, có thêm `value` hoặc `from`.

Ví dụ:

```json
[
  { "op": "test", "path": "/emailNotifications", "value": true },
  { "op": "replace", "path": "/displayName", "value": "Linh" },
  { "op": "replace", "path": "/emailNotifications", "value": false }
]
```

Server phải áp dụng **theo thứ tự xuất hiện**: kiểm tra thông báo hiện bật, đổi tên, sau đó tắt thông báo. Nếu `test` không đạt, toàn bộ patch thất bại; không được để lại riêng thay đổi tên. Trước khi áp dụng, server cũng cần kiểm tra việc caller có quyền sửa những đường dẫn được chỉ ra hay không.

### 3.1. Sáu thao tác chuẩn

| `op` | Trường bắt buộc chủ yếu | Ý nghĩa | Ví dụ |
|---|---|---|---|
| `add` | `path`, `value` | Thêm một giá trị vào vị trí quy định; với object có key đã tồn tại thì thay giá trị của key đó | `{"op":"add","path":"/nickname","value":"Li"}` |
| `remove` | `path` | Loại bỏ giá trị ở đường dẫn xác định; đích phải tồn tại | `{"op":"remove","path":"/nickname"}` |
| `replace` | `path`, `value` | Thay giá trị ở đường dẫn hiện hữu | `{"op":"replace","path":"/displayName","value":"Linh"}` |
| `move` | `from`, `path` | Chuyển giá trị từ vị trí nguồn sang vị trí đích | `{"op":"move","from":"/oldName","path":"/name"}` |
| `copy` | `from`, `path` | Sao chép giá trị từ vị trí nguồn sang vị trí đích | `{"op":"copy","from":"/name","path":"/alias"}` |
| `test` | `path`, `value` | Kiểm tra giá trị hiện tại có bằng giá trị được yêu cầu không | `{"op":"test","path":"/version","value":3}` |

**`replace` khác `add`.** `replace` yêu cầu phần tử ở `path` đã tồn tại; `add` có thể tạo thuộc tính mới hoặc thêm phần tử vào mảng, và có thể thay giá trị thuộc tính của object khi key đã tồn tại. `remove` cũng yêu cầu đích tồn tại. Nếu không thỏa điều kiện của một thao tác, patch phải thất bại theo quy tắc áp dụng nguyên tử.

### 3.2. JSON Pointer: định vị trường và phần tử

Trường `path` trong JSON Patch dùng **JSON Pointer** (RFC 6901) với các segment phân tách bằng dấu `/`.

Giả sử tài nguyên:

```json
{
  "profile": {
    "name": "Lan",
    "skills": ["Java", "HTTP"],
    "a/b": 1,
    "x~y": 2
  }
}
```

Một số đường dẫn:

| Pointer | Trỏ đến |
|---|---|
| `/profile/name` | `"Lan"` |
| `/profile/skills/0` | Phần tử đầu: `"Java"` |
| `/profile/skills/1` | Phần tử thứ hai: `"HTTP"` |
| `/profile/a~1b` | Thuộc tính có tên `a/b` |
| `/profile/x~0y` | Thuộc tính có tên `x~y` |
| Chuỗi rỗng `""` | Toàn bộ tài liệu JSON |

Trong JSON Pointer, chuỗi `~1` biểu diễn dấu `/` và `~0` biểu diễn dấu `~` **ở bên trong tên thuộc tính**. Đừng nhầm `path` với đường dẫn URL hoặc filesystem.

Với mảng, `add` hỗ trợ chỉ số tại vị trí được phép chèn. Đặc biệt `-` biểu diễn vị trí ngay sau phần tử cuối khi dùng trong thao tác `add`:

```json
[
  { "op": "add", "path": "/profile/skills/-", "value": "REST" }
]
```

Nếu server áp dụng lại patch này sau khi đã thành công, `"REST"` có thể được thêm **lần thứ hai**. Đây là ví dụ vì sao không thể nói JSON Patch luôn idempotent.

### 3.3. Test, thứ tự và atomicity

Xét trạng thái:

```json
{"stock":10,"status":"ACTIVE"}
```

Patch:

```json
[
  { "op": "test", "path": "/status", "value": "ACTIVE" },
  { "op": "replace", "path": "/stock", "value": 9 },
  { "op": "remove", "path": "/doesNotExist" }
]
```

Hai thao tác đầu có thể thành công khi thử áp dụng, nhưng `remove` cuối **không hợp lệ** vì trường không tồn tại. Server phải coi **toàn bộ PATCH là thất bại**, không để `stock` thành 9.

RFC 5789 yêu cầu server **áp dụng toàn bộ tập thay đổi một cách nguyên tử**: nếu không thể áp dụng tất cả, **không áp dụng thay đổi nào**. Không được cho GET đồng thời nhìn thấy trạng thái nửa chừng. Điều này vẫn cần được thiết kế cẩn thận khi patch tác động nhiều thành phần dữ liệu hoặc nhiều tài nguyên phụ thuộc nhau.

Một lệnh `test` trong JSON Patch giúp kiểm tra giá trị cụ thể, nhưng **không thay thế hoàn toàn `If-Match`**: ETag bảo vệ phiên bản representation trên toàn tài nguyên ở tầng HTTP; `test` chỉ kiểm tra những vị trí mà patch document nhắc đến. Có thể dùng cả hai khi hợp đồng cần.

## 4. JSON Merge Patch (RFC 7396): mô tả thay đổi theo cấu trúc object

**JSON Merge Patch** dùng một tài liệu JSON làm chỉ dẫn cập nhật theo các quy tắc đặc biệt:

- Với object, **thuộc tính không xuất hiện** trong patch được giữ nguyên trong trạng thái hiện có.
- Thuộc tính có giá trị **khác `null`** được thêm hoặc cập nhật đệ quy theo quy tắc merge patch.
- Thuộc tính có giá trị **`null`** yêu cầu **xóa thuộc tính tương ứng** khỏi object đích nếu nó tồn tại.
- **Mảng được thay thế như một giá trị**, không phải sửa từng phần tử theo chỉ số.
- Patch không phải object (ví dụ chuỗi, số hoặc một mảng) sẽ **thay thế toàn bộ target** theo quy tắc MergePatch.

Ví dụ trạng thái gốc:

```json
{
  "displayName": "Lan",
  "timezone": "UTC",
  "emailNotifications": true,
  "contacts": {
    "phone": "0123",
    "telegram": "@lan"
  },
  "roles": ["USER", "EDITOR"]
}
```

Client gửi:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
Content-Length: 58

{"timezone":"Asia/Ho_Chi_Minh","emailNotifications":false}
```

Nếu được chấp nhận, representation sau thay đổi vẫn giữ `displayName`, `contacts` và `roles`, nhưng sửa hai trường đã nêu. Khác với JSON Patch, request này **không có `op` hay `path`**.

Ví dụ patch phức tạp hơn:

```json
{
  "contacts": {
    "phone": null,
    "telegram": "@linh"
  },
  "roles": ["USER"]
}
```

Kết quả: xóa `contacts.phone`, đổi `contacts.telegram` và **thay thế toàn bộ mảng `roles`** bằng `["USER"]`. Trường `contacts` khác được giữ nếu có.

### Merge Patch và ý nghĩa của null

Với Merge Patch, `{"middleName":null}` nghĩa là **xóa key `middleName`**, chứ không phải gán giá trị JSON `null` cho key này. Nếu mô hình dữ liệu cần phân biệt rõ “thuộc tính có giá trị null” với “không có thuộc tính”, Merge Patch có giới hạn đáng kể; nên cân nhắc JSON Patch hoặc một cơ chế cập nhật được định nghĩa rõ hơn.

Không nhầm `null` trong JSON Merge Patch với giá trị `null` trong JSON Patch:

```json
[
  { "op": "replace", "path": "/middleName", "value": null }
]
```

Trong JSON Patch, thao tác trên có thể **đặt giá trị của trường thành JSON null** (nếu đường dẫn tồn tại), chứ không tự mang nghĩa xóa trường. Muốn xóa cần `op: "remove"`.

### JSON Patch và Merge Patch nên chọn loại nào?

| Tiêu chí | JSON Patch | JSON Merge Patch |
|---|---|---|
| Media type | `application/json-patch+json` | `application/merge-patch+json` |
| Cấu trúc | Mảng thao tác có thứ tự | Tài liệu JSON áp dụng quy tắc merge |
| Xóa thuộc tính | `remove` | Đặt trường thành `null` |
| Gán giá trị JSON null | `replace`/`add` với `value: null` | Không diễn đạt tự nhiên cho thuộc tính của object |
| Thêm phần tử vào mảng | `add` tại chỉ số/`-` | Phải thay cả mảng |
| Đổi một giá trị | `replace` theo JSON Pointer | Khai báo key với giá trị mới |
| Kiểm tra giá trị cụ thể trong patch | `test` | Không có thao tác tương đương |
| Độ phức tạp | Linh hoạt, cần quản lý path và thứ tự | Ngắn gọn với cập nhật object đơn giản |

**Không thay `Content-Type` để “thử xem có chạy không”.** Dùng đúng media type đã thỏa thuận và xây body theo định dạng đó; JSON Patch và Merge Patch tuy đều dựa trên JSON nhưng không thể diễn giải thay thế cho nhau.

## 5. So sánh PATCH với GET, PUT, POST và DELETE

| Method | Client yêu cầu điều gì? | Safe? | Idempotent mặc định? |
|---|---|---|---|
| **GET** | Lấy representation hiện tại | Có | Có |
| **HEAD** | Lấy thông tin phản hồi tương ứng GET, không có body | Có | Có |
| **POST** | Yêu cầu tài nguyên đích xử lý request content theo ngữ nghĩa của nó | Không | Không |
| **PUT** | Tạo hoặc thay thế trạng thái tài nguyên đích theo representation gửi đến | Không | Có |
| **PATCH** | Áp dụng các thay đổi mô tả trong patch document | Không | **Không** |
| **DELETE** | Yêu cầu xóa liên kết của tài nguyên đích với chức năng hiện tại | Không | Có |

**PATCH không safe:** client có thể thay đổi trạng thái tài nguyên qua request. Không đưa thao tác ghi vào link GET hay mô tả PATCH như một hoạt động thuần đọc.

**PATCH không mặc định idempotent:** nội dung patch có thể chứa thao tác cộng dồn, chèn vào danh sách hoặc biến đổi tùy trạng thái hiện tại. Tuy nhiên **có thể thiết kế một PATCH idempotent** ở tầng nghiệp vụ hoặc nhờ chỉ dẫn patch phù hợp; đặc tính của method chỉ nói rằng HTTP **không bảo đảm** điều đó cho mọi PATCH.

Ví dụ:

```text
PATCH thay displayName thành "Linh"
→ Nếu lặp lại trên cùng cấu trúc, trạng thái tên vẫn "Linh"

PATCH thêm "REST" vào /skills/-
→ Lặp lại có thể xuất hiện thêm nhiều phần tử "REST"

PATCH theo ngữ nghĩa "increment counter"
→ Lặp lại thường tăng thêm một lần nữa (nếu API định nghĩa kiểu patch này)
```

Không suy từ số lượng field trong body để quyết định method. Nếu một API yêu cầu client gửi toàn bộ representation để thay trạng thái, PUT thường thích hợp ngay cả khi representation chỉ có một trường. Nếu cần chỉ dẫn sửa từng phần, PATCH thích hợp. Nếu yêu cầu chạy một tác vụ riêng của tài nguyên đích, POST có thể phù hợp hơn.

## 6. PATCH có thể tạo tài nguyên mới không?

PATCH thường được dùng để sửa tài nguyên hiện có, nhưng RFC 5789 cho phép server **tạo tài nguyên mới** nếu tất cả điều kiện sau phù hợp: URI đích chưa có representation hiện tại, loại patch document có thể áp dụng hợp lý đối với một tài nguyên chưa tồn tại và server cho phép thực hiện.

Điều này **không mặc định đúng**. Chẳng hạn JSON Patch muốn `replace /displayName` cần key hiện hữu, nên không tự áp dụng được trên một object chưa có cấu trúc. Các định dạng khác có thể mô tả cách thiết lập dữ liệu ban đầu.

Nếu PATCH dẫn đến việc tạo mới tài nguyên, `201 Created` là status phù hợp. Nếu API yêu cầu tài nguyên phải tồn tại thì thường trả `404 Not Found` hoặc một status khác phù hợp với hợp đồng. Không gửi PATCH create-only mà không đọc tài liệu API.

Với cập nhật thông thường, server có thể trả `200 OK` kèm representation/kết quả, hoặc `204 No Content` nếu thành công mà không gửi body. Client không nên kỳ vọng status nào cũng có response JSON.

## 7. Atomicity: một PATCH phải hoàn thành trọn bộ hoặc thất bại trọn bộ

Trong JSON Patch, thứ tự các thao tác có thể quan trọng. Về phương thức PATCH nói chung, **server không được để lại trạng thái cập nhật một nửa**.

```mermaid
flowchart TD
    A[Nhận PATCH document] --> B[Kiểm tra xác thực, quyền và định dạng]
    B --> C{Có thỏa precondition và validation?}
    C -->|Không| F[Trả lỗi, không đổi trạng thái]
    C -->|Có| D[Áp dụng toàn bộ thay đổi nguyên tử]
    D --> E{Tất cả thao tác thành công?}
    E -->|Không| F
    E -->|Có| G[Commit trạng thái mới]
    G --> H[Trả 200 hoặc 204]
```

Atomicity cần được bảo đảm cả khi patch chạm nhiều bản ghi hoặc tài nguyên liên quan. Nếu server dùng database transaction, có thể rollback khi lỗi; nếu có external side effect, thiết kế phải tránh phát tác dụng phụ trước khi biết toàn bộ patch hợp lệ hoặc có cơ chế phục hồi thích hợp.

Các yêu cầu khác không được thấy trạng thái tạm thời “đã sửa 2/3 thao tác”. Một GET đồng thời phải đọc trạng thái trước hoặc sau patch thành công, không phải trạng thái trung gian do áp dụng dở. Đó là yêu cầu của RFC 5789 đối với server xử lý PATCH.

**Atomicity khác idempotency:** atomicity nói “tất cả hoặc không gì cả” *trong một request*; idempotency nói về tác động khi *lặp lại nhiều request giống nhau*. Một PATCH có thể atomic nhưng không idempotent.

## 8. Tránh lost update bằng ETag và If-Match

Hai client cùng GET rồi PATCH là tình huống điển hình gây **lost update**: client A cập nhật, client B gửi patch được xây dựng dựa trên dữ liệu cũ, kết quả của B có thể ghi đè hoặc xung đột với A.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /profiles/u42
    S-->>A: 200 + ETag "v7"
    B->>S: GET /profiles/u42
    S-->>B: 200 + ETag "v7"
    A->>S: PATCH + If-Match "v7"
    S-->>A: 204 + ETag "v8"
    B->>S: PATCH + If-Match "v7"
    S-->>B: 412 Precondition Failed
    Note over B: GET lại để xét thay đổi mới trước khi gửi tiếp
```

Quy trình phù hợp:

1. Client **GET** tài nguyên và lưu representation cùng **ETag mạnh** nhận được, ví dụ `"profile-v7"`.
2. Client tạo patch document dựa trên representation đã đọc.
3. Client gửi PATCH kèm **`If-Match: "profile-v7"`**.
4. Server kiểm tra ETag hiện tại bằng **strong comparison**. Nếu không khớp, trả **`412 Precondition Failed`** mà không áp dụng patch.
5. Client GET lại, phân tích khác biệt, rồi tạo patch mới nếu người dùng/ứng dụng vẫn muốn cập nhật.

`If-Match` đặc biệt quan trọng với patch dựa vào **điểm gốc đã biết**: thay chỉ số mảng, di chuyển phần tử hoặc áp dụng cấu trúc dựa trên phiên bản cũ có thể gây sai dữ liệu nếu trạng thái đã đổi. ETag yếu như `W/"profile-v7"` không thỏa strong comparison của `If-Match`.

Một số API trả **`428 Precondition Required`** để buộc client dùng precondition khi sửa tài nguyên. Đó là cách hữu ích chống cập nhật vô điều kiện. `409 Conflict` có thể được dùng cho xung đột trạng thái/tác vụ khác; **`412`** nói cụ thể rằng điều kiện request không đạt.

### JSON Patch test có thay thế If-Match không?

Không hoàn toàn. `test` chỉ kiểm tra dữ liệu ở những path đã nêu. Nếu server đã thêm một trường khác làm thay đổi representation tổng thể, `test` ở một path có thể vẫn đạt. `If-Match` dùng validator của representation để kiểm tra điều kiện cấp tài nguyên.

Có thể kết hợp:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json
If-Match: "profile-v7"

[
  {"op":"test","path":"/emailNotifications","value":true},
  {"op":"replace","path":"/emailNotifications","value":false}
]
```

Trong ví dụ, server cần bảo đảm **kiểm tra điều kiện và áp dụng patch trên cùng trạng thái nhất quán**; nếu không, có thể xảy ra race condition giữa bước kiểm tra và bước ghi.

## 9. Idempotency và retry: mạng lỗi không cho biết PATCH đã commit hay chưa

Giả sử client gửi:

```http
PATCH /carts/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"add","path":"/items/-","value":"KB-01"}]
```

Server đã thêm phần tử, nhưng kết nối bị đứt trước khi client nhận response:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Storage
    C->>S: PATCH /carts/42 - thêm 1 sản phẩm
    S->>D: Áp dụng patch và commit
    D-->>S: Commit OK
    Note over S,C: Response bị mất do lỗi kết nối
    C--xS: Client chỉ thấy timeout
    Note over C: Không biết patch đã được áp dụng hay chưa
```

Nếu client gửi lại **cùng PATCH thêm phần tử**, giỏ hàng có thể chứa hai sản phẩm `KB-01`. **Timeout không có nghĩa server chưa thực hiện request.** Ngay cả `502`/`504` từ gateway cũng không nhất thiết chứng minh backend chưa commit.

Cách xử lý:

- **Không retry PATCH có tác dụng cộng dồn một cách mù quáng.** Trước hết tìm cách GET/đối soát trạng thái mới.
- Dùng **`If-Match`** khi muốn bảo đảm patch chỉ áp dụng trên phiên bản đã biết. Nếu request đầu thành công nhưng response mất, lần retry giữ `If-Match` cũ có thể nhận `412`; cần GET xác minh, **không kết luận lần đầu thất bại**.
- Nếu API hỗ trợ **idempotency key** theo hợp đồng, có thể gửi cùng key cho cùng ý định nghiệp vụ để server phát hiện request lặp. Phạm vi, TTL, kết quả lặp và xử lý cạnh tranh phải do API định nghĩa; header tùy ý không tự có tác dụng.
- Với thao tác có thể được thiết kế idempotent (ví dụ `replace` một giá trị cố định), retry có thể dễ quản lý hơn, nhưng vẫn cần quan tâm thay đổi của client khác và tác dụng phụ nghiệp vụ.
- Đặt timeout, backoff, giới hạn số lần retry và tôn trọng `Retry-After` khi status phù hợp; tránh làm quá tải server.

**Server phải áp dụng atomicity cho mỗi request**, còn vấn đề hai request trùng nhau là bài toán riêng cần kiểm soát phiên bản hoặc chống gửi trùng.

## 10. Status code của PATCH và cách xử lý

| Status | Ý nghĩa trong luồng PATCH | Cách client nên xử lý |
|---|---|---|
| `200 OK` | Xử lý thành công, response có thể chứa representation/kết quả | Đọc body theo response `Content-Type` |
| `201 Created` | PATCH đã tạo tài nguyên mới trong trường hợp được phép | Đọc URI tài nguyên/`Location` nếu có |
| `204 No Content` | Áp dụng thành công, response không có body | Không parse JSON rỗng |
| `303 See Other` | Hướng tới URI khác để truy xuất kết quả | Theo `Location` bằng GET theo quy tắc redirect |
| `307 Temporary Redirect` / `308 Permanent Redirect` | Đổi URI đích nhưng giữ method khi follow | Kiểm tra host và khả năng gửi lại patch document |
| `400 Bad Request` | Cú pháp/request hoặc patch document không hợp lệ | Sửa JSON, path, headers |
| `401 Unauthorized` | Thiếu hoặc sai thông tin xác thực | Kiểm tra `WWW-Authenticate` và credentials |
| `403 Forbidden` | Server từ chối quyền thay đổi tài nguyên | Kiểm tra quyền ghi và field-level authorization |
| `404 Not Found` | Tài nguyên đích không tồn tại/không được công bố | Kiểm tra URI và hỗ trợ tạo mới bằng PATCH |
| `405 Method Not Allowed` | Tài nguyên không hỗ trợ PATCH | Kiểm tra `Allow` và hợp đồng method |
| `406 Not Acceptable` | Không chọn được representation response theo `Accept` | Kiểm tra kiểu response được hỗ trợ |
| `409 Conflict` | Patch xung đột với trạng thái hiện tại hoặc thao tác không thể áp dụng trong ngữ cảnh | GET lại và giải quyết xung đột |
| `412 Precondition Failed` | `If-Match` hoặc điều kiện HTTP khác không đạt | GET lại, đối chiếu ETag và tạo patch mới |
| `413 Content Too Large` | Patch document vượt giới hạn | Giảm kích thước, chia tác vụ theo hợp đồng |
| `415 Unsupported Media Type` | Server không hỗ trợ định dạng patch được gửi | Kiểm tra `Content-Type`, `Accept-Patch` |
| `422 Unprocessable Content` | Patch hợp lệ ở mức định dạng/cú pháp nhưng chỉ dẫn không thể xử lý | Kiểm tra path, dữ liệu và ràng buộc nghiệp vụ |
| `428 Precondition Required` | Server yêu cầu cập nhật có điều kiện | Gửi `If-Match` thích hợp |
| `429 Too Many Requests` | Bị giới hạn tần suất | Giảm nhịp, xem `Retry-After` |
| `500` / `502` / `503` / `504` | Lỗi server/gateway/upstream | Đối soát trạng thái trước retry |

Không tồn tại một bảng ánh xạ **cố định cho mọi lỗi JSON Patch**. Ví dụ `test` thất bại, `path` không tồn tại hoặc không cho sửa trường nhạy cảm có thể được API mã hóa thành các status khác nhau phù hợp tình huống (thường liên quan `409`, `422` hoặc `403`). Cần tham chiếu hợp đồng API và lỗi chi tiết, đồng thời bảo đảm **thất bại không để lại áp dụng dở**.

**`422` không đồng nghĩa mọi lỗi validation.** JSON bị hỏng cú pháp có thể trả `400`; media type không hỗ trợ thường là `415`; patch syntactically valid nhưng không áp dụng được có thể là `422`. `412` chỉ thích hợp khi **precondition HTTP** không đạt.

## 11. OPTIONS, Allow và Accept-Patch: hỏi server hỗ trợ định dạng nào

Khi chưa biết endpoint hỗ trợ PATCH hay không, có thể kiểm tra hợp đồng API hoặc gửi `OPTIONS` nếu server công bố thông tin capability.

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json

```

Ý nghĩa:

- **`Allow`** cho biết các method được tài nguyên cho phép, trong đó có PATCH nếu được hỗ trợ.
- **`Accept-Patch`** (RFC 5789) cho biết **media type của patch document** mà server chấp nhận.
- Nếu server không trả `Accept-Patch`, **không thể suy ra chắc chắn PATCH không được hỗ trợ**: tài nguyên có thể cho phép PATCH nhưng không công bố danh sách media type.
- Việc xuất hiện `Accept-Patch` là dấu hiệu tài nguyên hỗ trợ PATCH; client vẫn phải đáp ứng quyền truy cập và các quy tắc nghiệp vụ.

**`Accept-Patch` khác `Accept`:**

| Header | Ai gửi? | Nó mô tả gì? |
|---|---|---|
| Request `Content-Type` | Client | Định dạng patch document thực sự gửi lên |
| Response `Accept-Patch` | Server | Những định dạng patch document server chấp nhận |
| Request `Accept` | Client | Những kiểu representation response client muốn nhận |
| Response `Content-Type` | Server | Kiểu response body thực tế (nếu có) |

Không nhầm **OPTIONS thường** với **CORS preflight**. Trình duyệt có thể tự gửi OPTIONS khi JavaScript dùng PATCH tới một origin khác. Request preflight có các header như `Origin` và `Access-Control-Request-Method`; response CORS phải đáp ứng các header tương ứng. `Allow`/`Accept-Patch` không thay thế `Access-Control-Allow-Methods` hoặc chính sách CORS.

## 12. PATCH, cache và Content-Location

PATCH là phương thức **unsafe** nên một response PATCH thành công có thể làm bản GET/HEAD đã cache cho cùng URI trở nên cũ.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant S as Origin
    C->>K: GET /profiles/u42
    K->>S: GET /profiles/u42
    S-->>K: 200 + ETag "v7" + body cũ
    K-->>C: 200 + body cũ
    C->>K: PATCH /profiles/u42
    K->>S: PATCH /profiles/u42
    S-->>K: 204 No Content
    Note over K: Invalidate cached GET/HEAD cho URI đích
    K-->>C: 204 No Content
    C->>K: GET /profiles/u42
    K->>S: GET /profiles/u42 vì bản cũ không còn dùng được
    S-->>K: 200 + ETag "v8" + body mới
    K-->>C: 200 + body mới
```

Theo RFC 9111, khi cache quan sát một **non-error response** đối với method unsafe như PATCH, cache phải vô hiệu hóa các response đang lưu cho URI đích theo quy tắc áp dụng; những URI liên quan trong `Location`/`Content-Location` có thể cũng bị invalidated nếu đáp ứng điều kiện.

**Response PATCH không mặc định cacheable**, nhưng RFC 5789 cho phép cache trong điều kiện cụ thể: response có **thông tin freshness rõ ràng** và **`Content-Location` bằng URI đích của PATCH**, cho biết response là representation của tài nguyên đích; còn phải thỏa các điều kiện caching khác. Khi response PATCH được lưu hợp lệ, cache có thể sử dụng representation đó cho **GET hoặc HEAD** sau này, **không** dùng nó làm phản hồi cho một PATCH khác.

Ví dụ minh họa một API thực sự trả representation mới của chính tài nguyên đích:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /profiles/u42
Cache-Control: private, max-age=30
ETag: "profile-v8"

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

Trong ví dụ, cache riêng *có thể* sử dụng lại representation này theo quy tắc của RFC 5789/9111, nếu URI request PATCH ban đầu là `/profiles/u42` và không có hạn chế khác. Không suy rằng mọi browser, proxy hoặc CDN đều hỗ trợ chức năng này. Dữ liệu cá nhân cần chính sách cache phù hợp; `private` ngăn shared cache lưu representation, còn `no-store` dùng khi cần yêu cầu không lưu.

Một số hệ thống vẫn trả GET cũ sau PATCH do cache nhiều tầng, proxy không quan sát được request ghi, replication trễ hoặc cache key thiếu biến thể `Vary`. Khi debug, cần kiểm tra đường đi request và tính nhất quán dữ liệu, không chỉ status `204`.

## 13. Redirect sau PATCH: giữ hay đổi method?

Redirect có thể thay đổi URI đích và phát sinh request bổ sung. Với PATCH, việc gửi lại body đến một URI khác cần đặc biệt cẩn trọng.

```http
PATCH /users/u42/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"theme":"dark"}

HTTP/1.1 307 Temporary Redirect
Location: /profiles/u42/preferences

```

Nếu client follow **`307 Temporary Redirect`** hoặc **`308 Permanent Redirect`**, method của request tiếp theo phải giữ là **PATCH**. Patch document có thể cần được gửi lại ở URI mới; nếu body là stream không phát lại được hoặc đích mới không đáng tin cậy, client nên báo lỗi/quyết định theo chính sách ứng dụng thay vì tự gửi dữ liệu nhạy cảm.

**`303 See Other`** hướng client truy xuất một URI khác, thường bằng GET, để xem kết quả sau khi thay đổi. `301`/`302` có quy tắc lịch sử liên quan POST, không nên phỏng đoán rằng mọi redirect PATCH sẽ được đổi thành GET. Kiểm tra hành vi thực tế của HTTP client thay vì suy từ status cuối cùng.

Các rủi ro cần cân nhắc: vòng lặp redirect, redirect sang origin khác, lộ credentials/body, khác biệt quyền truy cập và thay đổi trạng thái trước khi client nhận được `3xx`.

## 14. PATCH qua HTTP/1.1, HTTP/2 và HTTP/3

**Ngữ nghĩa PATCH được giữ nguyên ở mọi phiên bản HTTP**, nhưng chi tiết framing và kết nối thay đổi.

| Phiên bản | Cách mang thông điệp | Điều client/server cần nhớ |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; framing bằng `Content-Length` hoặc cơ chế hợp lệ khác như `Transfer-Encoding: chunked` | Không tự giả định một lần đọc socket là toàn bộ patch document |
| **HTTP/2** | Pseudo-header và DATA/HEADERS frames trên nhiều stream của một kết nối TCP | `:method = PATCH` mang cùng ý định như ở HTTP/1.1 |
| **HTTP/3** | HTTP streams/frames qua QUIC | Chuyển tải khác TCP, semantics của PATCH và status vẫn giống |

Ví dụ metadata theo hình thức pseudo-header:

```text
:method = PATCH
:scheme = https
:authority = api.example.com
:path = /profiles/u42
content-type = application/json-patch+json
```

Trong HTTP/1.1, `Content-Length` là số **octet** của request body nếu dùng header này; với Unicode UTF-8, số byte có thể khác số ký tự. HTTP/2 và HTTP/3 không sử dụng `Transfer-Encoding: chunked` như HTTP/1.1. Hãy để HTTP library quyết định framing và content encoding.

Với PATCH lớn hoặc nhiều thao tác, server cần giới hạn dung lượng, độ sâu JSON/JSON Pointer, thời gian xử lý, tài nguyên bộ nhớ và độ lớn giao dịch atomicity. Không nên gửi một patch cực lớn rồi chờ client giữ kết nối không thời hạn; ứng dụng có thể cần tách thành các thao tác nghiệp vụ rõ ràng nếu có khả năng thực hiện độc lập theo hợp đồng.

### Lỗi kết nối không phải HTTP status

Các trường hợp khác nhau:

1. **Nhận được HTTP response**, ví dụ `412` hoặc `422`: có status thật và có thể có error body.
2. **Lỗi DNS/TCP/QUIC/TLS/timeout trước khi nhận response**: client không có status code HTTP; không gọi đó là `500`.
3. **Mất response sau khi server đã commit**: trạng thái tài nguyên chưa rõ đối với client; cần đối soát bằng GET hoặc cơ chế ứng dụng trước retry.

Với PATCH không idempotent, trường hợp thứ ba đặc biệt dễ gây cập nhật trùng khi client tự động thử lại.

## 15. Bảo mật và kiểm soát patch document

PATCH có thể thay đổi dữ liệu nhạy cảm và các đường dẫn con của JSON, vì vậy cần:

- **HTTPS:** bảo vệ body và headers trên đường truyền; PATCH không tự mã hóa nội dung.
- **Authentication và authorization:** xác thực người gọi, kiểm tra quyền sửa tài nguyên và quyền sửa **từng đường dẫn** trong patch; tránh `/role`, `/isAdmin`, `/tenantId` bị sửa trái phép.
- **Validation trước commit:** kiểm tra media type, cấu trúc patch, số thao tác, JSON Pointer, kiểu giá trị, giới hạn số byte và ràng buộc nghiệp vụ.
- **Atomicity:** toàn bộ thay đổi hợp lệ thì commit; nếu bất kỳ thao tác nào thất bại thì không để lại trạng thái nửa chừng.
- **Chống race/lost update:** sử dụng `If-Match`, strong ETag và transaction khi có cạnh tranh.
- **CSRF và CORS:** API dùng cookie trong trình duyệt cần biện pháp chống giả mạo yêu cầu; PATCH cross-origin thường dẫn tới preflight. CORS không thay thế kiểm tra quyền.
- **Giới hạn tài nguyên xử lý:** patch lồng sâu hoặc thao tác trên mảng lớn có thể tốn CPU/bộ nhớ. Không tin body client gửi.
- **Log an toàn:** ghi request ID, status, loại lỗi, latency; tránh log toàn bộ patch document nếu chứa token, thông tin cá nhân hoặc dữ liệu mật.

**JSON Pointer không phải đường dẫn filesystem**, nhưng server cũng không được cho phép một pointer tùy ý đi xuyên các trường nội bộ. Nếu ánh xạ patch document trực tiếp thành cập nhật database hay object domain, phải giới hạn trường được sửa và kiểm tra quyền ở tầng nghiệp vụ.

## 16. Thực hành gửi PATCH với curl

Các domain `example.com` chỉ minh họa cú pháp; không khẳng định endpoint thực sự tồn tại.

### 16.1. JSON Patch: thay một giá trị

```bash
curl -i -X PATCH 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json-patch+json' \
  -H 'Accept: application/json' \
  -H 'If-Match: "profile-v7"' \
  --data-binary '[{"op":"replace","path":"/displayName","value":"Linh"}]'
```

`-X PATCH` đặt method; `--data-binary` gửi đúng nội dung body; `Content-Type` xác định JSON Patch. `If-Match` ở đây chỉ là ví dụ: trong thực tế phải lấy validator từ GET trước khi cập nhật, không hardcode ETag.

Nếu server trả `204`, PATCH đã thành công nhưng **response không chứa JSON**. Nếu `412`, validator không còn khớp; cần GET lại và giải quyết cập nhật cạnh tranh.

### 16.2. JSON Merge Patch: đổi các thuộc tính

```bash
curl -i -X PATCH 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/merge-patch+json' \
  --data-binary '{"timezone":"Asia/Ho_Chi_Minh","emailNotifications":false}'
```

Ở đây body là object Merge Patch, không phải mảng JSON Patch. Nếu muốn xóa `middleName`, Merge Patch sẽ dùng `{"middleName":null}` theo RFC 7396. Nếu muốn **giữ thuộc tính với giá trị JSON null**, cần chọn định dạng khác phù hợp như JSON Patch.

### 16.3. Khám phá phương thức và định dạng được hỗ trợ

```bash
curl -i -X OPTIONS 'https://api.example.com/profiles/u42'
```

Nếu server công bố `Allow` và `Accept-Patch`, kiểm tra xem có `PATCH` và media type mong muốn không. Không phải API nào cũng triển khai OPTIONS cho mục đích này; tài liệu API vẫn là nguồn xác định hợp đồng.

### 16.4. Debug header, redirect và lỗi

```bash
curl -v -i --max-time 10 -X PATCH \
  'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json-patch+json' \
  --data-binary '[{"op":"replace","path":"/displayName","value":"Linh"}]'
```

- `-i` in response header và body (nếu có).
- `-v` cho thấy các trao đổi kết nối và headers, hữu ích để debug request bị đổi method hoặc redirect.
- `--max-time` giới hạn thời gian; timeout không chứng minh server chưa xử lý.
- Không tự bật `-L` để theo redirect PATCH sang host khác trước khi kiểm tra chính sách và rủi ro phát lại body.

Trong Windows PowerShell 5.1, có thể dùng `curl.exe` để gọi cURL thật thay vì alias `curl`. Các ví dụ dùng `\` để nối dòng theo shell Unix; với PowerShell có thể viết trên một dòng hoặc dùng cú pháp phù hợp.

## 17. PATCH bằng Java HttpClient (Java 11+)

Java `java.net.http.HttpClient` không có builder method `.PATCH()` riêng; cần chọn method bằng `method("PATCH", BodyPublisher)`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PatchExample {
    public static void main(String[] args) throws Exception {
        String patch = "[{\"op\":\"replace\","
                + "\"path\":\"/displayName\",\"value\":\"Linh\"}]";

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/profiles/u42"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json-patch+json")
                .header("Accept", "application/json")
                .header("If-Match", "\"profile-v7\"")
                .method("PATCH", HttpRequest.BodyPublishers.ofString(
                        patch, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int status = response.statusCode();
        System.out.println("HTTP status: " + status);

        if (status == 200) {
            System.out.println("Đã cập nhật: " + response.body());
        } else if (status == 204) {
            System.out.println("Đã cập nhật, không có response body.");
        } else if (status == 412) {
            System.out.println("ETag cũ: GET lại rồi giải quyết xung đột.");
        } else if (status == 415) {
            System.out.println("Định dạng patch không được hỗ trợ.");
        } else if (status == 409 || status == 422) {
            System.out.println("Patch không áp dụng được: " + response.body());
        } else {
            System.out.println("Cần xử lý status " + status);
        }

        response.headers().firstValue("ETag")
                .ifPresent(value -> System.out.println("ETag mới: " + value));
    }
}
```

Những điểm cần nhớ:

1. `method("PATCH", ...)` giúp đặt method HTTP và gửi patch document dưới dạng UTF-8.
2. `Content-Type: application/json-patch+json` cho server biết phải áp dụng **JSON Patch**, không phải Merge Patch.
3. `If-Match` dùng ETag đã đọc trước đó; giá trị `"profile-v7"` chỉ để minh họa.
4. `Redirect.NEVER` giúp không tự phát lại PATCH khi server trả `307`/`308`; ứng dụng có thể xử lý `Location` một cách có chủ đích.
5. `204` không có response body. Với `200`, nên kiểm tra `Content-Type` trước khi deserialize.
6. Nếu `send(...)` ném `IOException` do DNS/TLS/kết nối/timeout hoặc `InterruptedException` khi bị ngắt, client có thể **chưa có HTTP response**; không retry PATCH không idempotent một cách tự động.

Với hệ thống thật, nên tạo patch bằng thư viện JSON, kiểm tra validator và schema lỗi, xử lý quyền truy cập, backoff, logging và giới hạn dung lượng. Endpoint `api.example.com` trong ví dụ chỉ mang tính minh họa.

## 18. Quy trình chẩn đoán PATCH trong ứng dụng thực tế

Khi PATCH không có kết quả như mong muốn:

1. **Kiểm tra URI và method:** client có gửi đúng PATCH tới đúng tài nguyên đích, đúng host/path/query không? Proxy có đổi method hoặc redirect không?
2. **Kiểm tra định dạng:** `Content-Type` là `application/json-patch+json`, `application/merge-patch+json` hay định dạng riêng? Body có khớp media type?
3. **Kiểm tra cú pháp và logic patch:** JSON hợp lệ không? JSON Pointer tồn tại không? `replace/remove` có nhắm đến phần tử hiện có? Các `test` có thành công?
4. **Kiểm tra quyền:** người gọi có quyền sửa tài nguyên và **từng trường** bị patch nhắm đến không?
5. **Kiểm tra phiên bản:** có `If-Match` không, ETag mạnh có còn hợp lệ không? `412` thường cần GET lại trước khi gửi thay đổi mới.
6. **Kiểm tra status:** `200`/`204` thành công, `201` tạo mới trong tình huống hỗ trợ; `409`, `415`, `422` gợi ý các kiểu lỗi khác nhau.
7. **Kiểm tra nguyên tử:** patch nhiều thao tác có áp dụng nửa chừng không? Nếu có, đó là lỗi thiết kế/triển khai cần khắc phục.
8. **Kiểm tra cache:** GET sau PATCH có còn nhận representation cũ từ cache/CDN hoặc replica trễ không?
9. **Kiểm tra mạng và retry:** request có tới server không, response có mất sau commit không? Có phát PATCH trùng khiến mảng thêm phần tử hai lần không?
10. **Kiểm tra bảo mật:** CORS/preflight, cookie/CSRF, header Authorization và chính sách redirect có phù hợp không?

Một số vấn đề điển hình:

| Triệu chứng | Nguyên nhân hay gặp | Cách khắc phục |
|---|---|---|
| `415 Unsupported Media Type` | Gửi JSON Patch nhưng khai `application/json`, hoặc server chỉ hỗ trợ Merge Patch | Dùng đúng media type theo `Accept-Patch`/tài liệu API |
| `422` khi dùng `replace /nickname` | `nickname` chưa tồn tại | Chọn `add` nếu cần tạo key, theo hợp đồng |
| JSON Merge Patch xóa mất trường mong muốn là `null` | Trong Merge Patch, `null` mang nghĩa xóa | Dùng JSON Patch để đặt JSON null |
| Thêm phần tử mảng hai lần sau timeout | Gửi lại `add ... /-` không kiểm soát | Đối soát trạng thái, `If-Match`/idempotency khi phù hợp |
| Một phần thay đổi còn lại sau khi thao tác cuối lỗi | Không bảo đảm atomicity | Áp dụng trọn gói trong transaction/rollback |
| Client B ghi đè thay đổi của Client A | PATCH dựa trên bản cũ nhưng không có precondition | Dùng strong ETag và `If-Match` |
| `412` khi retry sau mất response | Lần gửi đầu có thể đã thành công nên ETag đã thay đổi | GET kiểm tra kết quả, không bỏ `If-Match` |
| `204` nhưng parser JSON báo lỗi | Client cho rằng mọi thành công đều có body | Không parse body của `204` |
| PATCH thành công nhưng GET còn dữ liệu cũ | Cache/replica/đường đọc khác nhau | Kiểm tra invalidation và consistency |
| Browser báo lỗi CORS sau PATCH | Preflight hoặc response CORS chưa đúng | Kiểm tra `OPTIONS`/CORS ở gateway, xác nhận trạng thái nghiệp vụ trước retry |
| Chỉ thấy timeout, không có status | Lỗi tầng truyền tải hoặc response chưa đến | Kiểm tra log/request ID và trạng thái tài nguyên, không tự gán `500` |

## 19. Tình huống tự kiểm tra

**Tình huống 1.** Server nhận `PATCH /profiles/u42` với `Content-Type: application/json` và body `{"displayName":"Linh"}`. Có thể tự kết luận các trường còn lại được giữ nguyên theo JSON Merge Patch không?

*Trả lời:* Không. `application/json` chỉ nói về JSON, chưa quy định ngữ nghĩa patch. Server và client cần thỏa thuận định dạng, ví dụ `application/merge-patch+json`.

**Tình huống 2.** Client muốn thay `displayName` nhưng không muốn gửi toàn bộ hồ sơ. Với JSON Patch, body nào phù hợp?

*Trả lời:* Có thể dùng `[{"op":"replace","path":"/displayName","value":"Linh"}]` với `Content-Type: application/json-patch+json`, nếu `displayName` đã tồn tại và API cho phép sửa.

**Tình huống 3.** Merge Patch `{"contacts":{"phone":null}}` có đặt `contacts.phone` thành JSON null không?

*Trả lời:* Không. Trong JSON Merge Patch, giá trị `null` ở thuộc tính object yêu cầu **xóa thuộc tính** `phone`.

**Tình huống 4.** Một JSON Patch có ba thao tác, hai thao tác đầu thành công, thao tác thứ ba thất bại. Server có thể giữ lại hai thay đổi đầu không?

*Trả lời:* Không. RFC 5789 yêu cầu PATCH nguyên tử; nếu tập thay đổi không thể áp dụng toàn bộ thì không được để lại thay đổi từng phần.

**Tình huống 5.** Client A và B cùng đọc ETag `"v7"`, A PATCH thành công, B PATCH với `If-Match: "v7"` nhận `412`. B nên làm gì?

*Trả lời:* GET lại tài nguyên và ETag mới, giải quyết xung đột rồi xây patch mới. Không bỏ điều kiện để ghi đè mù.

**Tình huống 6.** PATCH thêm phần tử vào `/items/-` đã thành công ở server nhưng response bị mất. Client gửi lại cùng patch và có thêm hai phần tử giống nhau. Vì sao?

*Trả lời:* PATCH không mặc định idempotent; `add` vào cuối mảng có thể tạo tác động lặp. Cần kiểm soát retry, đối soát trạng thái hoặc dùng điều kiện/khóa chống trùng theo hợp đồng.

**Tình huống 7.** Server trả `Allow: GET, PATCH` nhưng không có `Accept-Patch`. Có thể kết luận endpoint không có định dạng PATCH hợp lệ nào không?

*Trả lời:* Không. `Allow` chỉ báo method hỗ trợ; không có `Accept-Patch` nghĩa là chưa biết media type chấp nhận, nên kiểm tra tài liệu API hoặc cơ chế discovery được server cung cấp.

**Tình huống 8.** PATCH thành công với `204 No Content`. Client phải tìm JSON result ở đâu trong response?

*Trả lời:* Không có response body với `204`. Nếu cần trạng thái hiện tại, gửi GET hoặc dùng metadata/endpoint theo hợp đồng.

**Tình huống 9.** Client gửi PATCH không có precondition; server trả `409 Conflict`. Đây có phải luôn là lỗi `If-Match` không?

*Trả lời:* Không. `409` là conflict với trạng thái/ràng buộc; `412` mới là status chỉ rõ precondition HTTP không thỏa. Cần đọc error body và hợp đồng API.

**Tình huống 10.** POST, PUT và PATCH đều có thể mang JSON body. Chỉ nhìn thấy JSON có đoán được ý định method không?

*Trả lời:* Không. Ý định nằm ở **method + URI đích + ngữ nghĩa của representation hoặc patch document**. POST yêu cầu xử lý theo resource, PUT tạo/thay trạng thái tại URI, PATCH áp dụng thay đổi theo định dạng patch.

## 20. Ghi nhớ để áp dụng

**PATCH = áp dụng tập thay đổi trên tài nguyên đích theo định dạng patch document được thỏa thuận.** Nó khác PUT ở chỗ **mô tả các thay đổi** thay vì mặc định gửi toàn bộ trạng thái thay thế; khác POST ở chỗ có ngữ nghĩa chuyên biệt về áp dụng patch. Hai định dạng hay gặp là **JSON Patch** (mảng `op/path/value`, có thứ tự) và **JSON Merge Patch** (các key cập nhật, `null` nghĩa xóa key, mảng thay cả mảng).

PATCH **không safe**, **không mặc định idempotent**, nhưng **phải được áp dụng nguyên tử**. Khi có nhiều client hoặc khả năng retry do mạng lỗi, hãy dùng validator mạnh và `If-Match`, theo dõi `412`, xử lý `409`/`422` đúng ngữ cảnh và đối soát kết quả thay vì gửi lại mù. Đọc cả request/response: URI, Content-Type, Accept-Patch, status, ETag, Location, cache headers, redirect và lỗi kết nối để bảo đảm client-server đồng bộ trạng thái đúng.

### Tài liệu chuẩn để tra cứu

- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html): ngữ nghĩa PATCH, atomicity, `Accept-Patch`, điều kiện và caching.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html): sáu thao tác `add`, `remove`, `replace`, `move`, `copy`, `test`.
- [RFC 6901 — JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901.html): cú pháp định vị giá trị JSON.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): quy tắc merge, `null` và thay thế mảng.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): method properties, conditional requests, status code và header.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache invalidation cho unsafe methods, freshness và `Vary`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): truyền thông điệp HTTP qua các phiên bản giao thức.
