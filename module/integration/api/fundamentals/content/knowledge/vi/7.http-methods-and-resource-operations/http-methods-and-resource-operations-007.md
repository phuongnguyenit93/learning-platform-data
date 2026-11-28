# OPTIONS và việc mô tả khả năng giao tiếp của endpoint

> **Chương:** Ngữ nghĩa phương thức HTTP và thao tác tài nguyên  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Khi tích hợp với một API, bên gọi cần biết **endpoint có hỗ trợ những kiểu tương tác nào**: có thể đọc tài nguyên, cập nhật một phần, xóa hay chỉ tra cứu? Khi một ứng dụng web gọi API ở tên miền khác, trình duyệt còn có thể phải hỏi trước liệu yêu cầu thực tế với phương thức và header nhất định có được chấp nhận theo **chính sách CORS** hay không. Cả hai tình huống đều có thể liên quan phương thức HTTP `OPTIONS`, nhưng **không phải cùng một hợp đồng**.

Trong học phần `INTEGRATION_API_FUNDAMENTALS`, API là **hợp đồng giao tiếp giữa các hệ thống**. Việc hiểu `OPTIONS` cần gắn với ngữ nghĩa HTTP, tài nguyên, request–response, schema dữ liệu, lỗi, quyền truy cập, độ tin cậy, hiệu năng và khả năng tương thích. Chỉ biết endpoint trả danh sách method chưa đủ để kết luận thao tác nào thực sự được phép hoặc sẽ thành công.

Sau bài này, bạn có thể:

1. Giải thích `OPTIONS` theo ngữ nghĩa HTTP: hỏi về các **tùy chọn giao tiếp** đối với một target resource hoặc server, không tự thực hiện thao tác nghiệp vụ.
2. Phân biệt `OPTIONS`, header `Allow`, phản hồi `405 Method Not Allowed` và thông tin hợp đồng chi tiết như OpenAPI.
3. Nhận diện **CORS preflight** do trình duyệt gửi, đọc các header `Origin`, `Access-Control-Request-*` và `Access-Control-Allow-*`.
4. Phân biệt **phương thức được endpoint hỗ trợ**, **origin/method/header được trình duyệt cho phép gọi**, và **quyền nghiệp vụ của người dùng**.
5. Thiết kế phản hồi OPTIONS hợp lý ở API gateway và service, kể cả lỗi, cache preflight, bảo mật và khả năng tương thích.
6. Viết phép thử và tiêu chí chấp nhận cho các trường hợp OPTIONS thông thường, CORS và thao tác thực tế.

## 1. OPTIONS trả lời loại câu hỏi nào?

Theo ngữ nghĩa HTTP, `OPTIONS` là phương thức **yêu cầu thông tin về các tùy chọn giao tiếp** có sẵn đối với tài nguyên đích, tại máy chủ nguồn hoặc một thành phần trung gian khi phù hợp. Nói đơn giản, bên gọi hỏi:

> “Tôi có thể giao tiếp với đích này theo những cách nào, và có thông tin hỗ trợ nào cần biết trước khi thực hiện?”

Ví dụ với tài nguyên một đơn hàng:

```http
OPTIONS /v1/orders/ord_8245 HTTP/1.1
Host: api.example.test
```

Một server **có thể** phản hồi:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json
```

Trong phương án minh họa:

- `Allow` liệt kê các phương thức HTTP hiện được công bố là được hỗ trợ đối với target resource.
- `Accept-Patch` cho biết một hoặc nhiều media type tài liệu PATCH mà tài nguyên chấp nhận, **nếu** API triển khai và công bố header này.
- `204 No Content` cho biết không có body của response; không phải mọi OPTIONS đều phải dùng `204`.

Quan trọng: response này **không** xác nhận đơn hàng tồn tại trong phạm vi quyền của một người dùng cụ thể, cũng không cam kết một lần `PATCH` sẽ thành công. Cập nhật có thể bị từ chối do thiếu quyền, dữ liệu không hợp lệ, xung đột phiên bản hoặc trạng thái đơn không cho phép sửa.

### 1.1. OPTIONS là phương thức an toàn và idempotent

Trong ngữ nghĩa HTTP, `OPTIONS` là phương thức **safe**: ý định mà client yêu cầu là tìm thông tin giao tiếp, không thay đổi trạng thái nghiệp vụ của tài nguyên. Nó cũng **idempotent** theo ngữ nghĩa phương thức. Server vẫn có thể ghi log, metric hoặc áp chính sách bảo vệ; những tác động phụ này không biến OPTIONS thành lệnh cập nhật nghiệp vụ.

Không nên để `OPTIONS /v1/orders/ord_8245` tự đổi trạng thái đơn, tạo tài nguyên hay thu tiền. Nếu một endpoint dùng OPTIONS để làm thao tác nghiệp vụ, thiết kế đang đi ngược ý nghĩa HTTP và có thể tạo lỗi khi proxy, browser hoặc công cụ kiểm thử gửi OPTIONS.

### 1.2. OPTIONS không phải “API lấy toàn bộ schema”

`OPTIONS` không bắt buộc trả:
- Mọi trường JSON của request/response.
- Quy tắc validation của từng thuộc tính.
- Các mã lỗi nghiệp vụ và cách retry.
- Phạm vi OAuth/token và quyền theo vai trò.
- SLA, độ trễ, phiên bản sự kiện hoặc giới hạn idempotency.

Server có thể cung cấp metadata hoặc liên kết tới tài liệu bổ sung, nhưng **không có một định dạng body OPTIONS chung bắt buộc mọi API**. Đặc tả OpenAPI, tài liệu contract và kiểm thử consumer–provider vẫn quan trọng.

## 2. Đặt OPTIONS cạnh các HTTP method khác

Bảng sau cho thấy `OPTIONS` nằm ở đâu trong một API theo tài nguyên:

| Method | Ý định điển hình | Safe theo HTTP? | Idempotent theo HTTP? | Ví dụ |
| --- | --- | --- | --- | --- |
| `GET` | Lấy representation của tài nguyên. | Có | Có | `GET /v1/orders/ord_8245` |
| `HEAD` | Lấy metadata tương ứng với GET, không trả nội dung body của representation. | Có | Có | `HEAD /v1/orders/ord_8245` |
| `POST` | Yêu cầu xử lý representation theo ngữ nghĩa endpoint, thường tạo/thực thi hành động. | Không | Không mặc định | `POST /v1/orders` |
| `PUT` | Tạo/thay thế trạng thái của tài nguyên đích theo representation gửi lên. | Không | Có | `PUT /v1/preferences/usr_1` |
| `PATCH` | Yêu cầu áp dụng một tập thay đổi vào tài nguyên. | Không | Không mặc định; có thể thiết kế idempotent | `PATCH /v1/orders/ord_8245` |
| `DELETE` | Yêu cầu loại bỏ liên kết hiện tại tới tài nguyên theo ngữ nghĩa endpoint. | Không | Có | `DELETE /v1/sessions/ses_9` |
| **`OPTIONS`** | Hỏi về tùy chọn giao tiếp. | **Có** | **Có** | `OPTIONS /v1/orders/ord_8245` |

Tính **idempotent** nói về tác dụng dự kiến của nhiều yêu cầu giống nhau lên trạng thái server, **không** có nghĩa mọi response đều giống nhau, không có log, hay client được phép retry không giới hạn. Ví dụ `DELETE` có thể trả status khác ở lần gọi tiếp theo nhưng vẫn idempotent theo ngữ nghĩa HTTP. `PATCH` có thể được thiết kế an toàn khi retry bằng điều kiện phiên bản hoặc nội dung idempotent, nhưng đó là một cam kết cụ thể, không tự có từ tên phương thức.

OPTIONS giúp khám phá một phần **giao diện HTTP**; nó không thay việc hiểu hợp đồng thực sự của `GET`, `POST` hay `PATCH`.

## 3. Header Allow nói về khả năng của tài nguyên

`Allow` chứa tập phương thức HTTP hiện được target resource hỗ trợ trong ngữ cảnh phản hồi. Hai trường hợp cần hiểu:

1. Server **có thể** trả `Allow` trong response OPTIONS để mô tả phương thức hỗ trợ.
2. Khi trả **`405 Method Not Allowed`**, server **phải** gửi header `Allow` liệt kê các phương thức hiện được target resource hỗ trợ.

Ví dụ client gọi method không được hỗ trợ:

```http
DELETE /v1/orders/ord_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, OPTIONS
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/method-not-allowed",
  "title": "HTTP method is not supported for this resource",
  "status": 405,
  "code": "METHOD_NOT_SUPPORTED"
}
```

`405` có nghĩa **phương thức đã được nhận biết nhưng không được target resource hỗ trợ**. Nó khác:

| Tình huống | Cách hiểu | Mã HTTP thường phù hợp |
| --- | --- | --- |
| Method được hỗ trợ nhưng client chưa có danh tính hợp lệ. | Lỗi xác thực. | `401 Unauthorized` theo cơ chế xác thực áp dụng. |
| Method có hỗ trợ nhưng danh tính này không có quyền dùng. | Lỗi phân quyền. | `403 Forbidden`; đôi khi `404` để ẩn tài nguyên. |
| Tài nguyên không tìm thấy hoặc cần được ẩn. | Không tìm được tài nguyên theo chính sách. | `404 Not Found`. |
| Method được server nhận biết nhưng không được phép trên tài nguyên đó. | Không hỗ trợ method cho target. | **`405 Method Not Allowed` kèm `Allow`**. |
| Server không nhận biết hoặc không hỗ trợ chức năng cần thiết cho phương thức. | Không triển khai phương thức. | Có thể là `501 Not Implemented`. |
| Method có hỗ trợ và được phép nhưng điều kiện nghiệp vụ chưa thỏa. | Lỗi quy tắc/trạng thái. | `409 Conflict`, `422 Unprocessable Content` hoặc lựa chọn phù hợp hợp đồng. |

**Không dùng `405` thay cho `403`** chỉ vì người gọi chưa đủ quyền. `Allow` nói về tập phương thức hiện được hỗ trợ, chứ không phải giấy phép cho người gọi thực hiện tất cả chúng.

### 3.1. Tập phương thức có thể phụ thuộc tài nguyên

`OPTIONS /v1/orders` có thể mô tả một tập method khác `OPTIONS /v1/orders/ord_8245`. Ví dụ collection cho phép `GET` và `POST`; một item cho phép `GET`, `HEAD` và `PATCH`.

Một resource ở trạng thái `FINALIZED` có thể không còn sửa được. API có hai cách thiết kế khác nhau:

- Tiếp tục coi `PATCH` là phương thức hỗ trợ cho kiểu tài nguyên này, nhưng trả lỗi nghiệp vụ `409` khi trạng thái cụ thể không cho phép.
- Chủ động thay đổi tập phương thức hiện hỗ trợ đối với tài nguyên theo trạng thái rồi trả `Allow` tương ứng, nếu hợp đồng của API quy định như vậy.

Cả hai đòi tài liệu hóa rõ và tránh phản hồi bất nhất. **Sự hiện diện của PATCH trong Allow không bảo đảm mọi PATCH sẽ thành công.**

### 3.2. Khi GET được hỗ trợ, HEAD cần được xem xét

HTTP định nghĩa `HEAD` có cùng ngữ nghĩa với `GET` ngoại trừ việc server không gửi nội dung response. Một server hỗ trợ GET nên hỗ trợ HEAD theo ngữ nghĩa tiêu chuẩn khi phù hợp. Nếu router/framework tự cung cấp HEAD cho GET, cần kiểm tra `Allow` và cấu hình method khớp với hành vi thực tế. Không công bố HEAD chỉ để cho đẹp nếu request HEAD lại trả lỗi không nhất quán.

## 4. OPTIONS thông thường và CORS preflight là hai cơ chế khác nhau

Đây là điểm dễ nhầm nhất. **CORS (Cross-Origin Resource Sharing)** là cơ chế do trình duyệt thực thi để kiểm soát việc JavaScript của một origin có thể đọc/gửi những yêu cầu cross-origin theo chính sách mà server công bố. **Preflight** là một lời gọi OPTIONS đặc biệt mà browser có thể tự gửi trước một số request cross-origin.

Tuy cả hai đều là HTTP OPTIONS, chúng có câu hỏi khác nhau:

| Trường hợp | Câu hỏi | Tín hiệu quan trọng | Bên sử dụng kết quả |
| --- | --- | --- | --- |
| **OPTIONS thông thường** | Endpoint có những lựa chọn giao tiếp nào? | `Allow`, có thể kèm metadata khác. | Client HTTP, công cụ tích hợp hoặc người thiết kế. |
| **CORS preflight** | Origin này có được browser cho gửi request thực tế với method/header dự kiến không? | `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`; response `Access-Control-Allow-*`. | **Trình duyệt** trước khi gửi actual request. |

**Không đồng nhất `Allow` và `Access-Control-Allow-Methods`.** Chúng là hai header khác nhau về mục đích và ngữ nghĩa.

### 4.1. “Origin” gồm những gì?

Một origin web được xác định bằng **scheme, host và port**. Ví dụ:

- `https://admin.example.test` và `https://api.example.test` là **khác origin** vì host khác.
- `https://app.example.test` và `http://app.example.test` là **khác origin** vì scheme khác.
- `https://app.example.test` và `https://app.example.test:8443` là **khác origin** vì port khác.

Một client backend gọi HTTP API từ server này sang server khác **không bị cơ chế CORS của trình duyệt chi phối**. Backend vẫn phải tuân thủ xác thực, phân quyền, giới hạn tải và hợp đồng API.

### 4.2. Không phải mọi cross-origin request đều có preflight

Trình duyệt chỉ gửi preflight cho những trường hợp cần kiểm tra theo quy tắc CORS. Các yếu tố thường làm phát sinh preflight gồm:

- Dùng method như `PUT`, `PATCH` hoặc `DELETE`.
- Gửi request header không nằm trong nhóm CORS-safelisted, ví dụ `Authorization` hoặc header tùy chỉnh.
- Gửi `POST` với `Content-Type: application/json`, vốn không thuộc nhóm Content-Type safelisted cho request CORS thông thường.

Một số request `GET`/`HEAD`/`POST` với header và Content-Type thuộc nhóm được phép có thể được gửi **không cần preflight**. Nhưng response vẫn cần chính sách CORS phù hợp để JavaScript cross-origin đọc được. Không suy ra “không thấy OPTIONS nghĩa là CORS không áp dụng”.

**Lưu ý bảo mật:** Với một request không preflight, server có thể đã thực hiện tác dụng phụ trước khi trình duyệt chặn JavaScript đọc response vì thiếu header CORS. CORS không thể thay thế phòng vệ CSRF, xác thực hoặc phân quyền.

## 5. Một cuộc trao đổi CORS preflight từ đầu đến cuối

Giả sử giao diện quản trị chạy tại `https://admin.example.test`, còn API tại `https://api.example.test`. UI muốn cập nhật một phần đơn hàng bằng `PATCH`, mang access token và header điều kiện `If-Match`.

Trình duyệt có thể tự gửi preflight:

```http
OPTIONS /v1/orders/ord_8245 HTTP/1.1
Host: api.example.test
Origin: https://admin.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, if-match
```

Một phản hồi thành công theo cấu hình minh họa:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://admin.example.test
Access-Control-Allow-Methods: GET, HEAD, PATCH
Access-Control-Allow-Headers: authorization, content-type, if-match
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Giải thích:

- `Origin` xác định origin mà browser muốn thực hiện cross-origin request.
- `Access-Control-Request-Method: PATCH` là **method của actual request sắp được gửi**, không phải method của preflight (preflight vẫn là OPTIONS).
- `Access-Control-Request-Headers` nêu tên các header không safelisted mà actual request dự định gửi.
- `Access-Control-Allow-Origin` quyết định origin cụ thể nào được cho phép theo chính sách CORS.
- `Access-Control-Allow-Methods` phải cho phép method thực tế `PATCH` để browser tiếp tục.
- `Access-Control-Allow-Headers` phải cho phép các header actual request cần sử dụng.
- `Access-Control-Max-Age` cho phép trình duyệt lưu kết quả preflight theo giới hạn riêng của trình duyệt; không phải cache representation của resource.
- `Vary` là metadata hữu ích nếu phản hồi khác theo origin, method và header được hỏi; cần cân nhắc cùng chính sách của lớp trung gian.

**Ví dụ chỉ chọn origin và method được phép; không phải cấu hình mở cho mọi website.** Nếu actual request sử dụng cookie hoặc thông tin đăng nhập theo chế độ credentials cần được browser cho phép, response liên quan cũng phải đáp ứng quy tắc CORS credentials, như `Access-Control-Allow-Credentials: true` khi thích hợp, và **không dùng `Access-Control-Allow-Origin: *`** cho trường hợp yêu cầu cho phép credentials.

### 5.1. Khi preflight được chấp nhận, actual request mới được gửi

Sau preflight được browser chấp nhận, actual request vẫn phải vượt qua bảo mật và quy tắc nghiệp vụ:

```http
PATCH /v1/orders/ord_8245 HTTP/1.1
Host: api.example.test
Origin: https://admin.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-repr-v12"

{
  "deliveryNote": "Giao tại quầy lễ tân"
}
```

Trong ví dụ này, nếu actual request gửi `Content-Type: application/merge-patch+json` thì chính sách preflight phải cho phép header `content-type`; giá trị media type được API xử lý theo hợp đồng PATCH, **không** được CORS kiểm tra ngữ nghĩa JSON.

Ví dụ actual response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://admin.example.test
Access-Control-Expose-Headers: ETag, X-Request-Id
ETag: "order-repr-v13"
X-Request-Id: req-8245-02

{
  "orderId": "ord_8245",
  "deliveryNote": "Giao tại quầy lễ tân",
  "status": "PACKED"
}
```

`Access-Control-Expose-Headers` có thể cho phép mã JavaScript đọc những response header không thuộc nhóm được browser tự expose, ví dụ `ETag` hoặc `X-Request-Id`. Đây **không** phải header cho phép client gửi request headers; đó là vai trò của `Access-Control-Allow-Headers` ở preflight.

### 5.2. Trình tự thực tế qua các hệ thống

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant UI as Browser tại admin.example.test
    participant GW as API Gateway
    participant API as Order API
    User->>UI: Sửa ghi chú giao hàng
    UI->>GW: OPTIONS + Origin + request method PATCH + headers
    GW->>GW: Kiểm tra chính sách CORS cho origin/route/method/header
    alt Preflight được cho phép
        GW-->>UI: 204 + Access-Control-Allow-*
        UI->>GW: PATCH + Bearer token + JSON + If-Match
        GW->>API: Chuyển actual request
        API->>API: Xác thực, phân quyền, kiểm tra phiên bản, xử lý
        API-->>GW: 200 hoặc lỗi nghiệp vụ
        GW-->>UI: Actual response + header CORS phù hợp
        UI-->>User: Hiển thị kết quả
    else Preflight không được browser chấp nhận
        GW-->>UI: Response không đáp ứng chính sách CORS
        UI-->>User: Trình duyệt chặn actual request
    end
```

Preflight **không gửi body cập nhật đơn hàng** và không thực hiện thao tác PATCH. Nếu preflight hợp lệ nhưng access token trong actual request hết hạn, API vẫn có thể trả `401`; nếu đơn hàng đã được chốt, API vẫn có thể trả `409`. Chính sách CORS không thay các bước đó.

## 6. Đọc đúng từng header: Allow khác Access-Control-Allow-Methods

| Header | Thường xuất hiện ở đâu? | Nói về điều gì? | Không có nghĩa là |
| --- | --- | --- | --- |
| **`Allow`** | OPTIONS hoặc response `405` | Tập method HTTP hiện được target resource hỗ trợ. | Người gọi hiện tại có quyền sử dụng mọi method đó. |
| **`Access-Control-Allow-Methods`** | Response CORS preflight | Tập method mà browser có thể dùng cho actual cross-origin request theo chính sách CORS. | API không hỗ trợ method nào ngoài danh sách đó cho tất cả client. |
| **`Access-Control-Allow-Origin`** | Response CORS preflight và actual CORS response | Origin nào được browser cho phép đọc response/có giao tiếp theo chính sách. | Origin là danh tính đáng tin để phân quyền tài nguyên. |
| **`Access-Control-Allow-Headers`** | Response CORS preflight | Các request header mà browser được phép gửi trong actual request. | HTTP method hoặc business capability nào được phép. |
| **`Access-Control-Allow-Credentials`** | CORS response khi có nhu cầu credentials | Có thể cho phép trình duyệt dùng response trong tình huống credentialed CORS theo quy tắc. | Token/cookie đúng hoặc được phân quyền. |
| **`Access-Control-Expose-Headers`** | Actual CORS response | Những response header bổ sung mà JavaScript có thể đọc. | Những request header được gửi. |
| **`Access-Control-Max-Age`** | Response CORS preflight | Thời gian browser có thể cache kết quả preflight, trong giới hạn triển khai. | Dữ liệu của API còn mới hoặc HTTP OPTIONS có cache representation. |

Ví dụ hai kết quả khác nhau nhưng đều có thể đúng:

- API công bố `Allow: GET, HEAD, PATCH, OPTIONS` cho tài nguyên đơn hàng.
- Chính sách CORS chỉ cho phép `GET, HEAD` từ một origin báo cáo, nhưng cho phép `PATCH` từ origin quản trị.

Đối với một ứng dụng backend có xác thực hợp lệ, CORS browser có thể không liên quan; nó vẫn có thể gọi `PATCH` theo hợp đồng API. Ngược lại, một origin được cho phép PATCH **không có nghĩa mọi người truy cập trang web đó đều được sửa mọi đơn hàng**.

### 6.1. Phân biệt CORS với xác thực, phân quyền và CSRF

CORS là **chính sách trình duyệt** dựa trên origin, không phải cơ chế chứng minh danh tính hoặc quyền với tài nguyên. Một chương trình ngoài browser có thể tự đặt header `Origin`; server không được xem Origin là credential.

Một ứng dụng dùng cookie cho thao tác thay đổi trạng thái phải đánh giá riêng nguy cơ **CSRF** và cơ chế phòng vệ phù hợp (SameSite, CSRF token, Origin/Referer validation theo thiết kế, v.v.). Preflight có thể hạn chế một số kịch bản nhưng **không thay thế** các lớp bảo vệ này.

## 7. OPTIONS có thể trả 200, 204 hoặc thông tin bổ sung

Không có quy tắc rằng mọi OPTIONS phải trả `204` hoặc luôn phải có `Allow`. Phương thức này yêu cầu thông tin tùy chọn giao tiếp; cách trình bày tùy server và hợp đồng.

### 7.1. Trả 204 No Content

Phù hợp khi server chỉ cần truyền metadata qua header:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS
```

Response `204` **không có body**. Consumer không nên gọi parser JSON rồi cho rằng dữ liệu bị lỗi vì body rỗng.

### 7.2. Trả 200 OK với biểu diễn được công bố

Một API có thể chủ động cung cấp metadata dạng JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Allow: GET, HEAD, PATCH, OPTIONS

{
  "resourceType": "order",
  "supportedMethods": ["GET", "HEAD", "PATCH", "OPTIONS"],
  "documentation": "/docs/orders"
}
```

Đây chỉ là **định dạng ứng dụng tự thiết kế**, không phải schema OPTIONS chuẩn được mọi HTTP client hiểu. Nếu muốn consumer tự động sử dụng, provider phải version và tài liệu hóa schema metadata.

### 7.3. Mô tả khả năng chi tiết bằng tài liệu khác

Khi muốn nêu đầy đủ request schema, response schema, lỗi và security, thường nên dùng:

- **OpenAPI** cho các operation HTTP, path, parameter, request body, response và security schemes.
- Ví dụ request–response có tình huống thành công và thất bại.
- Quy định pagination, idempotency, rate limit, ETag/conditional request, deadline và versioning.
- Mô tả vòng đời nghiệp vụ: trạng thái nào cho phép PATCH, tình huống nào trả 409, quyền của từng vai trò.

Có thể bổ sung header `Link` hoặc đường tài liệu khám phá nếu API hỗ trợ, nhưng **OPTIONS không tự chuẩn hóa toàn bộ hợp đồng nghiệp vụ**.

## 8. OPTIONS * và tùy chọn ở cấp server

Trong HTTP/1.1, request-target dạng dấu sao có thể dùng với OPTIONS:

```http
OPTIONS * HTTP/1.1
Host: api.example.test
```

Mục tiêu là hỏi về **khả năng của server nói chung**, không phải khả năng chính xác của `/v1/orders/ord_8245`. Bởi vậy:

- `OPTIONS *` **không** tương đương `OPTIONS /`.
- `OPTIONS *` **không** chứng minh một URI cụ thể hỗ trợ `PATCH`.
- CORS preflight thường nhắm tới **đường dẫn actual request**, không phải dấu sao.
- Trong các phiên bản HTTP khác, cách biểu diễn target ở mức giao thức khác HTTP/1.1 dạng văn bản; không tự dựng `OPTIONS * HTTP/1.1` bên trong frame HTTP/2.

HTTP còn định nghĩa khả năng dùng `Max-Forwards` với OPTIONS để điều tra đường đi qua các thành phần trung gian trong những tình huống phù hợp. Đây là nhu cầu vận hành nâng cao, **không** phải cách khám phá schema API hay cách bỏ qua bảo mật.

### 8.1. Proxy hoặc gateway có thể tự phản hồi OPTIONS

Một gateway có thể được cấu hình xử lý CORS preflight ở edge mà không chuyển vào service nghiệp vụ. Điều này phù hợp nếu gateway biết đúng origin, route, method, header được cho phép và chính sách thay đổi.

Ngược lại, OPTIONS dùng để xem method của tài nguyên có thể cần thông tin do service quản lý. Nếu gateway trả danh sách cố định không phản ánh router thật, client có thể nhận `Allow` sai. Nhóm sở hữu API phải thống nhất **nguồn thông tin về method hỗ trợ** và trách nhiệm khi cấu hình thay đổi.

## 9. Thiết kế CORS/OPTIONS ở gateway và dịch vụ

Một cấu hình khả thi cần xét cả **câu trả lời preflight** lẫn **actual response**:

1. Xác định **origin được phép** dựa trên allowlist tin cậy (scheme, host, port), theo môi trường và mục đích.
2. Xác định **route + method** được hỗ trợ theo hợp đồng API.
3. Xác định **request headers** thực sự cần cho consumer, ví dụ `authorization`, `content-type`, `if-match`.
4. Cho phép browser gửi preflight **không có bearer token nghiệp vụ** trong điều kiện phù hợp, vì preflight do browser gửi trước actual request và thông thường không mang credential của actual request.
5. Trả header CORS phù hợp khi policy chấp thuận; sau đó **xác thực và phân quyền actual request độc lập**.
6. Xử lý CORS header phù hợp cả trên actual response **thành công lẫn lỗi**, để frontend có thể đọc status/body lỗi và xử lý.
7. Có kiểm thử khi gateway, service, CDN, WAF hoặc môi trường triển khai thay đổi chính sách.

### 9.1. Tránh chặn preflight bằng middleware bắt token

Một lỗi thường gặp:

```text
Browser → OPTIONS /v1/orders/ord_8245
Gateway → 401 Unauthorized (thiếu Authorization)
Browser → Không gửi PATCH
```

Với một cấu hình CORS dùng bearer token trong actual request, việc đòi token trên preflight thường khiến browser không thể tiến hành. Gateway có thể xử lý preflight theo **chính sách origin/method/header** trước khi middleware xác thực actual request. Điều này không có nghĩa mọi OPTIONS phải mở toàn bộ thông tin, hay mọi actual request không cần bảo mật.

### 9.2. Không cấu hình “cho phép tất cả” chỉ để hết lỗi trình duyệt

Cấu hình mở một cách thiếu cân nhắc:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE
Access-Control-Allow-Headers: *
```

Không nên sao chép cấu hình như một “bản sửa lỗi” mặc định. Nó có thể trái với yêu cầu dữ liệu, quyền, policy của browser và cấu hình credentials. Nếu cần cookie/credentialed CORS, wildcard origin `*` **không đáp ứng** quy tắc đọc response cho tình huống đó. Hãy chỉ cho phép các origin và khả năng đúng nhu cầu.

### 9.3. Trả lỗi rõ ràng nhưng không tiết lộ vượt mức

CORS preflight không yêu cầu trả danh sách tất cả tài nguyên, ID hoặc thông tin nhạy cảm. Một endpoint có thể từ chối origin không được phép bằng response không có header cho phép CORS; browser sẽ chặn actual request. Cấu hình lỗi và log nên đủ để đội kỹ thuật tìm vấn đề nhưng không biến OPTIONS thành công cụ liệt kê chi tiết nội bộ không cần thiết.

### 9.4. CORS policy và HTTP Allow phải nhất quán theo trách nhiệm

Nếu endpoint bỏ hỗ trợ PATCH trong phiên bản mới:

- Tài liệu OpenAPI và router phải được cập nhật.
- `Allow` tại target resource phải phản ánh thay đổi.
- CORS allowlist method tương ứng không nên tiếp tục quảng bá PATCH nếu API đã ngừng hỗ trợ nó.
- Các consumer web và backend phải được hướng dẫn migration, không chỉ sửa một header.

**Không bảo đảm client cũ tương thích bằng cách thêm `OPTIONS`.** Bỏ method, đổi body hoặc thay ngữ nghĩa trạng thái vẫn là thay đổi hợp đồng cần quản trị.

## 10. CORS preflight cache khác với cache HTTP thông thường

Theo ngữ nghĩa HTTP, **response OPTIONS không phải response cacheable theo cách thông thường của HTTP**. Nhưng **trình duyệt có thể lưu kết quả CORS preflight** dựa trên `Access-Control-Max-Age` và các giới hạn do trình duyệt áp dụng.

Hai lớp đó khác nhau:

| Cơ chế | Nó lưu điều gì? | Điều gì không được suy ra? |
| --- | --- | --- |
| **CORS preflight cache** của browser | Quyền preflight theo origin, URL, method/header và các điều kiện do trình duyệt quản lý. | Không lưu kết quả nghiệp vụ PATCH; không bảo đảm response API mới. |
| **HTTP cache** của GET | Representation của tài nguyên theo cache policy, validator và các quy tắc HTTP. | Không thay thế phân quyền và quy tắc CORS khi dùng cross-origin. |
| **Cache hoặc proxy nội bộ của API** | Dữ liệu/metadata theo thiết kế ứng dụng/hạ tầng. | Không tự biến OPTIONS thành schema đầy đủ hay giữ đúng policy nếu cấu hình cũ. |

Ví dụ `Access-Control-Max-Age: 600` là **yêu cầu về thời gian nhớ kết quả preflight** trong đơn vị giây; thời gian cache thực tế có thể thấp hơn vì giới hạn của browser. Nó **không** có nghĩa API được quyền trả dữ liệu cũ trong 600 giây hay token người dùng được cấp thêm 600 giây.

Nếu origin, method hoặc header được phép phụ thuộc request, hãy quản lý cache và các header như `Vary` phù hợp với toàn bộ đường đi. Khi thu hồi một quyền quan trọng, cần hiểu rằng **browser có thể còn giữ kết quả preflight trước đó trong thời hạn cache**, nhưng actual request vẫn phải qua xác thực và phân quyền mới nhất.

## 11. CORS không phải yếu tố duy nhất quyết định truy cập

Một frontend có thể gặp bốn lớp kết quả khác nhau:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Hỗ trợ HTTP method** | Resource có hỗ trợ PATCH? | `Allow`, `405`, tài liệu API. |
| **Chính sách browser CORS** | Origin web này được gửi/read PATCH response? | `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`. |
| **Xác thực/phân quyền** | Người gọi hiện tại có quyền sửa đơn này? | Bearer token, scope, tenant, resource authorization. |
| **Quy tắc nghiệp vụ và đồng thời** | Đơn còn cho sửa? Phiên bản hợp lệ? | `409 Conflict`, `412 Precondition Failed` nếu điều kiện If-Match không thỏa. |

Đối với `If-Match`, client có thể gửi một validator từ lần đọc trước. Khi điều kiện không còn đúng, server có thể trả `412 Precondition Failed` theo HTTP conditional request. Đây là lỗi **điều kiện cập nhật**, không phải lỗi CORS hay thiếu hỗ trợ PATCH.

Ví dụ browser nhận preflight 204 rồi actual PATCH 412: preflight đã thành công; request đã tới server; server từ chối **vì phiên bản representation không còn khớp**. UI nên tải lại hoặc cho người dùng xử lý xung đột, không “sửa” bằng cách cho phép mọi origin.

### 11.1. Khi preflight thất bại, JS biết được gì?

Khi browser chặn request vì CORS, JavaScript thường không nhận được response HTTP theo cách đọc bình thường của ứng dụng, mà thấy lỗi giao tiếp hoặc lỗi CORS trong công cụ phát triển. Backend vẫn cần log nguồn có quyền truy cập, và frontend nên phân biệt **lỗi mạng/CORS** với **response HTTP có status** khi điều tra. Không nên giả định một lỗi do CORS luôn có thể được giải bằng retry.

## 12. Thiết kế endpoint OPTIONS phản ánh hợp đồng tài nguyên

Xét một API đơn hàng với hai resource:

| Resource | Hành vi dự kiến | Allow minh họa | Ghi chú |
| --- | --- | --- | --- |
| `/v1/orders` | Liệt kê và tạo đơn | `GET, HEAD, POST, OPTIONS` | Quy tắc tạo đơn và quyền không thể suy ra chỉ từ Allow. |
| `/v1/orders/{orderId}` | Xem và cập nhật một số trường | `GET, HEAD, PATCH, OPTIONS` | PATCH có thể bị từ chối vì trạng thái đơn, version hoặc quyền. |
| `/v1/orders/{orderId}/events` | Tra lịch sử sự kiện theo quyền | `GET, HEAD, OPTIONS` | Không công bố POST nếu API không cho consumer tạo sự kiện tại đây. |
| `/v1/shipment-requests/{id}` | Tra cứu tiến trình xử lý bất đồng bộ | `GET, HEAD, OPTIONS` | GET trạng thái không tự tạo lại vận đơn. |

Một gateway không nên trả cùng danh sách `GET, POST, PUT, DELETE, PATCH` cho tất cả URI chỉ vì những method đó được HTTP hỗ trợ. Mỗi target resource có hợp đồng riêng.

### 12.1. Khai báo hợp đồng trong OpenAPI

Ví dụ OpenAPI rút gọn cho một tài nguyên:

```yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Lấy thông tin đơn hàng
      responses:
        "200":
          description: Thông tin đơn theo phạm vi quyền
        "404":
          description: Không tìm thấy trong phạm vi được phép
    patch:
      summary: Cập nhật ghi chú giao hàng
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                deliveryNote:
                  type: string
      responses:
        "200":
          description: Cập nhật thành công
        "409":
          description: Trạng thái đơn không cho cập nhật
        "412":
          description: If-Match không còn thỏa
        "403":
          description: Không được phép sửa đơn
```

Bản đặc tả này chỉ minh họa cách mô tả GET/PATCH. Nó **không tự kích hoạt CORS** và chưa phải tài liệu production đầy đủ (security scheme, schema response chi tiết, lỗi, giới hạn, kiểm thử…). Danh sách method thực tế trả qua OPTIONS/Allow nên phản ánh những operation được triển khai.

### 12.2. OPTIONS có thay tài liệu API không?

Không. OPTIONS có thể nói “PATCH được hỗ trợ”, nhưng không trả lời đủ:
- Dùng `application/json-patch+json` hay `application/merge-patch+json`?
- Trường `deliveryNote` có giới hạn ký tự, cấm sửa ở trạng thái nào?
- Cần bearer scope nào và quyền tài nguyên nào?
- Request cần `If-Match` hay dùng version trong body?
- Khi timeout, có thể retry an toàn không?
- API trả `200`, `204` hay `202` trong từng trường hợp?

Tất cả là thành phần **hợp đồng API** cần được định nghĩa riêng.

## 13. Cách kiểm thử OPTIONS và CORS trên thực tế

Có thể dùng `curl` để kiểm tra HTTP, nhưng **curl không thực thi chính sách CORS như trình duyệt**. Nó cho biết server trả header nào; muốn xác nhận browser có thật sự chấp nhận và gửi actual request hay không, cần kiểm thử trong browser hoặc công cụ tự động hóa browser.

### 13.1. Kiểm tra OPTIONS thông thường

```bash
curl -i -X OPTIONS "https://api.example.test/v1/orders/ord_8245"
```

Kỳ vọng theo ví dụ bài học: một response hợp lệ với method hỗ trợ nếu service công bố `Allow`. Nếu response là `204` thì không mong đợi JSON body. Đừng mặc định mọi endpoint phải trả `Allow` khi OPTIONS nếu hợp đồng không hứa điều đó.

### 13.2. Giả lập CORS preflight

```bash
curl -i -X OPTIONS "https://api.example.test/v1/orders/ord_8245" \
  -H "Origin: https://admin.example.test" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: authorization,content-type,if-match"
```

Kiểm tra response có cho phép đúng origin, method, header cần thiết. Sau đó dùng trình duyệt thật thử request PATCH với token hợp lệ và kiểm tra response CORS của actual request.

### 13.3. Thử method không hỗ trợ

```bash
curl -i -X DELETE "https://api.example.test/v1/orders/ord_8245" \
  -H "Authorization: Bearer <access-token>"
```

Nếu tài nguyên không hỗ trợ DELETE và có đủ điều kiện để server trả lỗi method, kỳ vọng `405 Method Not Allowed` kèm `Allow`. Nếu gateway trả `401` trước khi method được đánh giá, điều đó phản ánh thứ tự chính sách xử lý; cần kiểm thử với credential thích hợp và xem log để hiểu nguyên nhân.

### 13.4. Thử origin không được phép

```bash
curl -i -X OPTIONS "https://api.example.test/v1/orders/ord_8245" \
  -H "Origin: https://untrusted.example.test" \
  -H "Access-Control-Request-Method: PATCH"
```

Cần xác minh policy **không cấp quyền CORS cho origin không nằm trong allowlist**. Hình thức từ chối có thể là status lỗi hoặc response không chứa header cho phép; kết luận thực tế ở browser là actual request bị chặn theo chính sách. Backend không được dựa vào CORS làm lớp chặn duy nhất đối với người gọi không phải browser.

## 14. Những tình huống lỗi quan trọng

| Tình huống | Dấu hiệu bên gọi nhìn thấy | Hướng điều tra |
| --- | --- | --- |
| OPTIONS trả 404 dù GET endpoint tồn tại | Gateway/router chưa xử lý OPTIONS ở route đó. | Kiểm tra route matching và middleware. |
| OPTIONS bị chặn 401 | CORS preflight thiếu token bị chặn bởi middleware xác thực. | Tách chính sách preflight khỏi xác thực actual request. |
| Preflight thành công nhưng PATCH vẫn bị CORS chặn | Actual response thiếu `Access-Control-Allow-Origin` hoặc cấu hình credentials không hợp lệ. | Kiểm tra CORS header trên cả response thành công và lỗi. |
| Allow có PATCH nhưng actual PATCH trả 403 | Hỗ trợ method nhưng caller không đủ quyền. | Kiểm tra scope, tenant, quyền tài nguyên. |
| Allow có PATCH nhưng actual PATCH trả 409 hoặc 412 | Quy tắc trạng thái hoặc điều kiện phiên bản bị vi phạm. | Không coi là lỗi OPTIONS; xử lý nghiệp vụ/xung đột. |
| Preflight báo cho phép quá nhiều method | Cấu hình gateway quá rộng so với service. | Đồng bộ policy CORS, router và tài liệu. |
| Chỉ origin A hoạt động, origin B báo CORS | Allowlist khác scheme/host/port hoặc policy môi trường khác. | Kiểm tra origin đầy đủ, không chỉ tên miền gần giống. |
| Browser lúc đầu gọi được, sau khi thay policy vẫn gọi tiếp một thời gian | Có thể còn preflight cache trong thời hạn cho phép. | Kiểm tra `Access-Control-Max-Age` và chính sách thực thi trên actual request. |
| Preflight bị redirect và client gặp lỗi tương thích | Có thể do chuyển URL, HTTP sang HTTPS hoặc auth gateway. | Dùng endpoint canonical HTTPS, tránh redirect không cần thiết ở preflight, kiểm thử browser mục tiêu. |
| Một proxy trả response OPTIONS khác nhau cho các origin nhưng không tôn trọng cache key | Policy hoặc header có thể bị trộn. | Kiểm tra cấu hình cache, `Vary` và origin allowlist. |
| Cấu hình `Access-Control-Allow-Origin: *` cùng credentials | Browser không chấp nhận credentialed CORS response đó. | Trả origin cụ thể được phép và header credentials đúng khi cần. |

### 14.1. Không sửa lỗi CORS bằng cách tắt bảo mật

Nếu browser báo lỗi CORS, bước đúng là xác định **request nào đang bị chặn** (preflight hay actual response), origin/method/header nào chưa hợp lệ, và quyền nào được yêu cầu. Không nên tắt authentication, dùng token quản trị cho mọi người, mở wildcard cho tất cả origin hoặc bỏ kiểm tra TLS.

## 15. Hiệu năng, độ tin cậy và vận hành OPTIONS

Dù OPTIONS thường nhẹ, một ứng dụng web có thể phát sinh nhiều preflight nếu liên tục gọi các endpoint cross-origin với method/header khác nhau. Khi thiết kế, cần cân nhắc:

- **Độ trễ**: preflight tăng một vòng trao đổi mạng trước actual request khi không có kết quả cache phù hợp.
- **Tải**: lượng OPTIONS tại gateway, tỷ lệ preflight/actual request, giới hạn tài nguyên server.
- **Cache preflight**: đặt `Access-Control-Max-Age` có cân bằng giữa giảm lượt gọi và khả năng thay đổi policy; browser có thể áp giới hạn riêng.
- **Tính nhất quán cấu hình**: gateway, CDN, service và môi trường triển khai phải có cùng định nghĩa origin/method/header phù hợp.
- **Khả năng quan sát**: log path dạng mẫu, method OPTIONS, origin được phép theo chính sách, method/header được hỏi và quyết định; không ghi token hoặc dữ liệu nhạy cảm.
- **Bảo vệ hệ thống**: có thể áp rate limiting hoặc cơ chế chống lạm dụng phù hợp cho OPTIONS, nhưng không làm preflight hợp lệ bị chặn ngẫu nhiên.
- **Khôi phục lỗi**: lỗi OPTIONS không phải lời hứa rằng actual command đã được thực hiện; preflight không tạo tác dụng phụ nghiệp vụ.

Một chỉ số hữu ích là tỷ lệ preflight thất bại theo origin/route/method. Nhưng đừng xem mọi preflight thất bại là lỗi hệ thống: origin không tin cậy bị chặn **có thể chính là policy hoạt động đúng**. Cần phân biệt từ chối hợp lệ với sự cố cấu hình ảnh hưởng client được hỗ trợ.

## 16. Tiêu chí chấp nhận của hợp đồng OPTIONS

Các ví dụ Given–When–Then dưới đây kiểm thử hành vi tại ranh giới API/browser thay vì buộc một kiến trúc gateway cụ thể.

### AC-01 — OPTIONS mô tả method của tài nguyên

```gherkin
Given API công bố GET, HEAD, PATCH và OPTIONS cho /v1/orders/{orderId}
When client gửi OPTIONS /v1/orders/ord_8245 theo hợp đồng
Then response không thay đổi dữ liệu đơn hàng
And nếu API công bố Allow qua OPTIONS thì Allow phản ánh đúng các method được hỗ trợ
And response không khẳng định người gọi có quyền thực hiện mọi method đó
```

### AC-02 — Method không hỗ trợ trả Allow

```gherkin
Given tài nguyên /v1/orders/ord_8245 không hỗ trợ DELETE
And client vượt qua các chính sách cần thiết để tới bước kiểm tra method
When client gửi DELETE tới tài nguyên đó
Then API trả 405 Method Not Allowed
And response có header Allow với các method hiện được tài nguyên hỗ trợ
And tài nguyên không bị xóa
```

### AC-03 — Browser được phép preflight PATCH

```gherkin
Given origin https://admin.example.test được phép gửi PATCH với các header đã chốt
When browser gửi OPTIONS preflight kèm Origin và Access-Control-Request-Method PATCH
Then preflight response cho phép đúng origin, method và các request header cần thiết
And browser có thể tiếp tục gửi actual PATCH theo chính sách CORS
And actual PATCH vẫn phải được xác thực và phân quyền độc lập
```

### AC-04 — Origin không tin cậy không được cấp quyền

```gherkin
Given origin https://untrusted.example.test không nằm trong allowlist
When browser gửi OPTIONS preflight với Origin đó và yêu cầu PATCH
Then policy CORS không cấp quyền để browser gửi actual PATCH
And không cần cung cấp bearer token nghiệp vụ trong preflight
And dữ liệu đơn hàng không bị thay đổi do preflight
```

### AC-05 — Preflight thành công nhưng actual PATCH thiếu quyền

```gherkin
Given origin quản trị được CORS cho phép dùng PATCH
And token người gọi không có quyền sửa đơn ord_8245
When browser gửi preflight thành công và sau đó gửi PATCH
Then API từ chối actual PATCH theo chính sách phân quyền
And đơn hàng không đổi
And actual error response có CORS header phù hợp để frontend đọc được lỗi khi policy cho phép
```

### AC-06 — Xử lý xung đột phiên bản

```gherkin
Given API hỗ trợ PATCH và client giữ ETag phiên bản cũ
When browser vượt preflight và gửi PATCH với If-Match không còn thỏa
Then API trả 412 Precondition Failed theo hợp đồng conditional request
And không ghi đè dữ liệu mới hơn
And client không nhầm lỗi điều kiện với lỗi CORS hoặc không hỗ trợ OPTIONS
```

### AC-07 — OPTIONS không tạo tác dụng phụ

```gherkin
Given đơn ord_8245 có trạng thái PACKED
When client gửi OPTIONS nhiều lần tới URI của đơn
Then trạng thái nghiệp vụ đơn hàng vẫn là PACKED
And không tạo vận đơn, thu tiền hay phát sự kiện thay đổi đơn do các lời gọi OPTIONS
```

## 17. Bài thực hành: API đặt lịch giao hàng qua web và backend

**Bối cảnh:** Một công ty vận hành API đặt lịch giao hàng tại `https://api.delivery.example.test`. Ứng dụng quản trị web chạy tại `https://ops.delivery.example.test`, website khách hàng tại `https://shop.example.test` và dịch vụ nội bộ gọi API từ backend. Hợp đồng tài nguyên:

- `GET /v1/delivery-slots/{id}`: xem chi tiết một khung giờ.
- `PATCH /v1/delivery-slots/{id}`: nhân viên được phép sửa phần mô tả/khả dụng theo quy tắc.
- `POST /v1/delivery-reservations`: yêu cầu giữ một khung giao hàng, có idempotency key.
- Không hỗ trợ `DELETE` trực tiếp trên khung giờ; hủy lượt đặt cần một thao tác nghiệp vụ riêng.
- Website khách được phép đọc một phần dữ liệu; chỉ UI quản trị được phép thực hiện yêu cầu PATCH ở tầng CORS. **Quyền PATCH thực tế vẫn do token và quyền tài nguyên kiểm soát**.

**Nhiệm vụ:**

1. Đề xuất `Allow` cho mỗi URI, và giải thích vì sao `POST /v1/delivery-reservations` không có nghĩa `POST /v1/delivery-slots/{id}` cũng được hỗ trợ.
2. Viết request OPTIONS thông thường để kiểm tra các phương thức của một khung giờ.
3. Viết CORS preflight khi UI quản trị gửi PATCH với `Authorization`, `Content-Type` và `If-Match`.
4. Thiết kế preflight response chỉ chấp nhận origin quản trị; giải thích origin khách hàng nhận kết quả gì khi cố PATCH.
5. Giải thích vì sao backend vẫn có thể gọi PATCH với quyền phù hợp dù nó không thuộc allowlist CORS browser.
6. Nêu hai tình huống preflight thành công nhưng actual request vẫn bị từ chối: thiếu quyền và xung đột phiên bản.
7. Viết tối thiểu ba tiêu chí Given–When–Then kiểm thử `405 + Allow`, origin không được phép và phân quyền sau preflight.
8. Đề xuất chỉ số vận hành phân biệt preflight lỗi do cấu hình với preflight bị từ chối đúng policy.

### 17.1. Gợi ý lời giải

| URI | Allow tham khảo | Lưu ý |
| --- | --- | --- |
| `/v1/delivery-slots/{id}` | `GET, HEAD, PATCH, OPTIONS` | PATCH vẫn chịu kiểm tra quyền và trạng thái. |
| `/v1/delivery-reservations` | `GET, HEAD, POST, OPTIONS` | Hỗ trợ liệt kê/truy vấn và tạo reservation theo giả định của bài; có thể bỏ GET nếu API thực tế không hỗ trợ. |
| `/v1/delivery-reservations/{id}` | `GET, HEAD, OPTIONS` | Chỉ tra cứu, không tự hủy bằng DELETE nếu không có hợp đồng. |

Một preflight của UI quản trị:

```http
OPTIONS /v1/delivery-slots/slot_17 HTTP/1.1
Host: api.delivery.example.test
Origin: https://ops.delivery.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, if-match
```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://ops.delivery.example.test
Access-Control-Allow-Methods: GET, HEAD, PATCH
Access-Control-Allow-Headers: authorization, content-type, if-match
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Bài giải phải giải thích **phạm vi chính sách browser** khác **phân quyền nghiệp vụ**. Nếu API đòi token hợp lệ và vai trò điều phối, một browser ở origin quản trị cũng không được sửa slot nếu token không đủ quyền. Nếu API không hề hỗ trợ PATCH, preflight không được quảng bá method đó chỉ vì nó tồn tại trong danh sách phương thức HTTP tiêu chuẩn.

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nghĩ `OPTIONS` luôn để trả schema OpenAPI | Consumer kỳ vọng body không được chuẩn hóa. | Dùng đặc tả/tài liệu API riêng; chỉ đọc metadata OPTIONS đã công bố. |
| Nghĩ `Allow` bằng `Access-Control-Allow-Methods` | Nhầm method hỗ trợ với CORS browser policy. | Thiết kế và kiểm thử hai loại header độc lập nhưng nhất quán. |
| Nghĩ CORS cho phép PATCH tức là user được sửa | Vượt quyền cấp đối tượng nếu backend thiếu authorization. | Kiểm tra token, scope, tenant và tài nguyên trong actual request. |
| Cho rằng mọi request cross-origin đều gửi OPTIONS | Chẩn đoán sai các request không cần preflight. | Phân biệt safelisted request và request cần preflight. |
| Chặn toàn bộ OPTIONS bằng yêu cầu bearer token | Browser không thể preflight trước actual request. | Xử lý preflight theo policy phù hợp, bảo vệ actual request riêng. |
| Thêm wildcard origin và credentials để “sửa lỗi” | Browser từ chối credentialed CORS và có thể mở rộng bề mặt truy cập. | Allowlist origin cụ thể, cấu hình credentials đúng nhu cầu. |
| Trả cùng `Allow` cho mọi endpoint | Client nhận thông tin method sai. | Dựa trên router và hợp đồng từng tài nguyên. |
| Trả `405` nhưng thiếu `Allow` | Sai yêu cầu của HTTP đối với 405. | Bảo đảm header phản ánh method hiện hỗ trợ. |
| OPTIONS tạo/cập nhật nghiệp vụ | Phá ngữ nghĩa safe; request thăm dò gây tác dụng phụ. | Giữ OPTIONS chỉ nhằm cung cấp thông tin giao tiếp. |
| Chỉ gắn CORS header vào response 2xx | Frontend không đọc được error body của actual request. | Áp CORS policy phù hợp cho response lỗi. |
| Đồng nhất `Access-Control-Max-Age` với TTL dữ liệu | Hiểu sai độ mới, cache và policy. | Phân biệt preflight cache với cache GET. |
| Dùng curl thành công để kết luận CORS hoạt động | curl không thực thi kiểm soát CORS của browser. | Kiểm thử browser thật và quan sát Network panel. |
| Dùng OPTIONS thay xác thực hoặc kiểm soát CSRF | Lỗ hổng bảo mật khi request thật đến server. | Giữ các cơ chế bảo mật độc lập. |
| Không quản lý policy CORS khi thay endpoint/version | Client web bị chặn hoặc được quảng bá method không còn hỗ trợ. | Đồng bộ router, gateway, docs và kiểm thử tương thích. |

## 19. Checklist trước khi công bố OPTIONS/CORS

- [ ] Đã xác định tài nguyên nào hỗ trợ GET, HEAD, POST, PUT, PATCH, DELETE và OPTIONS theo ngữ nghĩa thực tế.
- [ ] OPTIONS không tạo tác dụng phụ nghiệp vụ; response status và body đúng hợp đồng.
- [ ] Nếu OPTIONS công bố `Allow`, danh sách phản ánh các phương thức hiện hỗ trợ cho target resource.
- [ ] Mọi response `405 Method Not Allowed` có `Allow` phù hợp.
- [ ] Đã phân biệt `Allow`, `Access-Control-Allow-Methods` và quyền thao tác của người dùng.
- [ ] Biết origin nào gọi từ browser, origin nào được phép và những method/header nào cần.
- [ ] CORS preflight được xử lý ở gateway/service phù hợp, không yêu cầu token của actual request khi không cần.
- [ ] Actual request vẫn được xác thực, phân quyền và validation nghiệp vụ.
- [ ] Các response lỗi của actual request có header CORS phù hợp để frontend xử lý khi policy cho phép.
- [ ] Không dùng wildcard origin với credentialed CORS response; credentials và CSRF được xem xét riêng.
- [ ] Có chính sách `Access-Control-Max-Age`, hiểu preflight cache khác HTTP cache và ảnh hưởng khi đổi policy.
- [ ] Nếu CORS thay đổi theo origin, method hoặc header, đã xử lý metadata/caching như `Vary` phù hợp.
- [ ] Gateway, router, OpenAPI và chính sách CORS không quảng bá những method trái ngược nhau.
- [ ] Đã kiểm thử OPTIONS thông thường, 405, preflight hợp lệ/không hợp lệ và actual request qua browser.
- [ ] Có giám sát lỗi CORS/preflight theo origin, route, method và có cách phân biệt từ chối hợp lệ với sự cố.
- [ ] Không dùng OPTIONS thay thế tài liệu schema, mã lỗi, idempotency, bảo mật hoặc vòng đời nghiệp vụ.

**Ghi nhớ:** `OPTIONS` là phương thức HTTP an toàn để hỏi về **tùy chọn giao tiếp** của tài nguyên hoặc server. Header `Allow` nói về **method được hỗ trợ**; các header `Access-Control-Allow-*` giúp **trình duyệt thực thi chính sách CORS**; còn xác thực, phân quyền và quy tắc nghiệp vụ quyết định **một request thực tế có được thực hiện hay không**. Phân biệt ba tầng này là điều kiện để thiết kế hợp đồng API rõ ràng, có thể kiểm thử và duy trì được bảo mật, độ tin cậy, hiệu năng và khả năng tương thích của hệ thống tích hợp.
