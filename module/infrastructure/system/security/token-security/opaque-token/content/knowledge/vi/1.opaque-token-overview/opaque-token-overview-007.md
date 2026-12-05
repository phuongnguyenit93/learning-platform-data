# Client sử dụng bearer token

Trong OAuth 2.0, **client** là ứng dụng gọi API thay mặt người dùng hoặc nhân danh chính ứng dụng. Sau khi được Authorization Server cấp **access token**, client thường gửi token đó trong mỗi yêu cầu đến **Resource Server**. Nếu `token_type` là `Bearer`, chỉ cần *nắm giữ* token là bên gửi có thể trình token để yêu cầu truy cập; vì vậy token phải được bảo vệ như một bí mật trong suốt vòng đời của nó.

Đối với **opaque access token**, client vẫn dùng cơ chế bearer giống như khi dùng JWT. Khác biệt nằm ở cách Resource Server xác minh: opaque token là chuỗi không có cấu trúc công khai để client hoặc API tự giải mã và tin cậy các claim. Resource Server thường hỏi Authorization Server qua **token introspection** hoặc dùng cơ chế xác minh tương đương do hệ thống triển khai.

## 1. Vai trò của client trong luồng OAuth 2.0

Ba thành phần cần phân biệt:

| Thành phần | Trách nhiệm chính |
| --- | --- |
| **Client** (web app, mobile app, backend service) | Xin quyền theo luồng OAuth phù hợp, nhận và giữ token, gắn access token khi gọi API, xử lý hết hạn và lỗi truy cập. |
| **Authorization Server** | Xác thực/ủy quyền theo luồng tương ứng, phát hành token, quản lý thời hạn, scope, audience và trạng thái thu hồi; có thể cung cấp introspection và revocation. |
| **Resource Server** (API) | Nhận bearer token, xác minh hiệu lực và điều kiện sử dụng, kiểm tra scope/audience/quyền trên tài nguyên, rồi cho phép hoặc từ chối yêu cầu. |

Một luồng phổ biến là **Authorization Code + PKCE** cho ứng dụng có người dùng đăng nhập. Client nhận được một access token *opaque* và dùng token để gọi API:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Yêu cầu xem đơn hàng
    C->>AS: Luồng OAuth 2.0 (Authorization Code + PKCE)
    AS-->>C: access_token, token_type=Bearer, expires_in
    C->>RS: GET /v1/orders/42 + Authorization: Bearer token
    opt Chưa có kết quả xác minh còn hiệu lực trong cache
        RS->>AS: Token introspection (RS tự xác thực)
        AS-->>RS: active, scope, aud, exp... (nếu có)
    end
    RS->>RS: Kiểm tra hiệu lực, audience, scope, quyền truy cập
    RS-->>C: 200 dữ liệu hoặc lỗi 401/403
```

Sơ đồ tập trung vào việc **sử dụng** access token; các bước điều hướng trình duyệt và đổi authorization code đã được lược giản. Các client chạy không có người dùng, chẳng hạn backend gọi backend, có thể sử dụng **Client Credentials** khi phù hợp; cách gắn bearer token vào yêu cầu API vẫn giống nhau.

### Bearer và opaque trả lời hai câu hỏi khác nhau

- **Bearer** là *phương thức sử dụng token*: trình token trong yêu cầu là đủ để chứng minh bên gọi đang nắm token, không cần ký riêng từng yêu cầu bằng khóa của người giữ token.
- **Opaque** là *đặc tính biểu diễn token*: chuỗi token không tự mô tả quyền và thông tin xác minh theo một định dạng công khai. Client không nên `decode`, phân tách theo dấu chấm, hoặc suy ra quyền từ nội dung chuỗi.
- Một access token có thể **vừa opaque vừa là bearer token**. Ngược lại, một JWT cũng có thể được sử dụng như bearer token. *Định dạng* và *phương thức trình token* là hai khía cạnh độc lập.

Ví dụ phản hồi từ token endpoint (giá trị token chỉ là minh họa):

```json
{
  "access_token": "opq_example_random_value_7Kp4n9",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

`expires_in` là thời gian hiệu lực tính bằng giây được công bố khi cấp token; client dùng để lên lịch thay token, **không** thay thế bước xác minh tại Resource Server. Tiền tố `opq_` trong ví dụ chỉ để dễ đọc; OAuth không quy định opaque token phải có tiền tố hay cấu trúc cụ thể. Một token có thể hết hiệu lực **trước** `expires_in` do bị thu hồi hoặc chính sách phía máy chủ thay đổi.

## 2. Gắn bearer token vào yêu cầu HTTP

Theo cách chuẩn của OAuth 2.0 Bearer Token Usage (RFC 6750), client đặt token trong HTTP `Authorization` header và luôn truyền qua HTTPS:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_example_random_value_7Kp4n9
Accept: application/json
```

Resource Server đọc giá trị sau `Bearer`, xác minh token và chỉ trả dữ liệu nếu yêu cầu thỏa tất cả điều kiện. `Bearer` là tên scheme của header; token theo sau được gửi **nguyên vẹn**, không thêm dấu nháy, không chuyển thành JWT, không encode lại tùy tiện.

**Không đặt access token vào URL** như `?access_token=...`: URL dễ đi vào lịch sử trình duyệt, log của proxy, công cụ phân tích và header `Referer`. RFC 6750 có mô tả một số cách truyền khác vì tương thích lịch sử, nhưng `Authorization: Bearer` là lựa chọn nên dùng cho API hiện đại. Tránh tự đặt token trong cookie hoặc request body theo một quy ước riêng khi API đã hỗ trợ header này.

Ví dụ TypeScript dùng `fetch` gọi API có bearer token:

```ts
const API_ORIGIN = "https://api.example.test";

export async function getOrder(orderId: string, accessToken: string) {
  const url = `${API_ORIGIN}/v1/orders/${encodeURIComponent(orderId)}`;

  const response = await fetch(url, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      Accept: "application/json",
    },
    redirect: "error",
    cache: "no-store",
  });

  if (response.status === 401) {
    throw new Error("Yêu cầu chưa được xác thực; cần kiểm tra/đổi access token.");
  }
  if (response.status === 403) {
    throw new Error("Token hoặc chủ thể chưa có quyền với tài nguyên này.");
  }
  if (!response.ok) {
    throw new Error(`Gọi API thất bại (HTTP ${response.status}).`);
  }

  return response.json();
}
```

Hàm trên giả định `accessToken` đã được nhận từ luồng OAuth hợp lệ và được thành phần quản lý token truyền vào. `redirect: "error"` giúp tránh tự động đi theo một URL chuyển hướng không mong muốn; `cache: "no-store"` yêu cầu Fetch không sử dụng HTTP cache cho lời gọi. Đây là ví dụ về **cách gửi token**, chưa bao gồm toàn bộ luồng đăng nhập, làm mới token hoặc xử lý UI. Không ghi `accessToken`, toàn bộ header `Authorization` hay response nhạy cảm vào console/log.

Khi gọi API khác, client phải xác định **đúng máy chủ nhận token**. Không tái sử dụng một token dành cho `orders-api` để gọi `billing-api` hoặc dịch vụ bên thứ ba chỉ vì cả hai đều chấp nhận bearer scheme.

## 3. Client quản lý vòng đời access token như thế nào?

### Nhận token theo grant phù hợp

- **Ứng dụng có người dùng**: ưu tiên Authorization Code kết hợp PKCE. Public client như ứng dụng SPA/native không thể giữ `client_secret` như một bí mật đáng tin cậy.
- **Backend service được phép hoạt động nhân danh chính nó**: có thể dùng Client Credentials, với cách xác thực client phù hợp trước Authorization Server.
- **Refresh token** (nếu được cấp) chỉ được gửi tới token endpoint theo cơ chế làm mới token. **Không bao giờ** dùng refresh token thay cho access token khi gọi Resource Server.

Client nên giữ metadata đi kèm như `expires_in`, `scope` và thời điểm nhận token. Token có thể không mang thông tin này ở dạng có thể đọc được; trong hệ thống opaque token, **client không tự suy luận `exp`, `aud`, `sub` từ chuỗi token**.

### Gửi, đổi và dừng sử dụng token

Một chính sách đơn giản để quản lý access token:

1. Trước khi gọi API, lấy access token đang được quản lý cho **đúng resource/audience**.
2. Nếu sắp đến hạn theo `expires_in`, đổi token bằng cơ chế được cấp phép (ví dụ refresh token) trước khi gửi yêu cầu; có thể chừa một khoảng đệm nhỏ để bù sai lệch đồng hồ và độ trễ mạng.
3. Gửi token bằng `Authorization: Bearer ...` qua HTTPS. Không kiểm tra quyền bằng cách đọc chuỗi opaque token.
4. Nếu API phản hồi token không hợp lệ hoặc đã hết hiệu lực, chỉ thử đổi token và gọi lại **tối đa một lần cho lần xử lý đó** nếu client có quyền làm mới. Nếu vẫn thất bại, yêu cầu đăng nhập/ủy quyền lại hoặc trả lỗi rõ ràng.
5. Khi người dùng đăng xuất hoặc ứng dụng không còn cần token, xóa bản sao đang giữ; gọi **token revocation endpoint** khi Authorization Server hỗ trợ và client được phép. Xóa cục bộ chỉ ngăn client tiếp tục dùng token, còn thu hồi phía máy chủ mới có thể vô hiệu hóa token đã bị sao chép.

Không nên coi `expires_in` là bảo đảm token còn hoạt động cho tới giây cuối cùng: token có thể bị thu hồi, phiên đăng nhập có thể bị kết thúc, quyền có thể bị thay đổi và Resource Server có thể áp dụng chính sách mới.

Nếu nhiều yêu cầu cùng gặp token hết hạn, nên **gom các lần refresh đồng thời thành một thao tác**. Điều này đặc biệt hữu ích khi Authorization Server xoay vòng refresh token: nhiều lần dùng song song cùng refresh token cũ có thể bị từ chối hoặc kích hoạt phát hiện tái sử dụng.

## 4. Hiểu đúng phản hồi 401, 403 và những lỗi khác

Resource Server có thể trả `WWW-Authenticate` để giải thích lý do từ chối. Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Hoặc trường hợp token còn hợp lệ nhưng không đủ scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
```

| Tín hiệu | Diễn giải thường gặp | Client nên làm |
| --- | --- | --- |
| `401` và `invalid_token` | Token hết hạn, bị thu hồi, không được chấp nhận hoặc có vấn đề xác thực khác. | Đổi token nếu có luồng refresh hợp lệ; chỉ thử lại một lần, rồi yêu cầu xác thực lại. |
| `401` và `WWW-Authenticate: Bearer` không có mã lỗi | Thiếu thông tin xác thực hoặc API đang yêu cầu bearer token. | Kiểm tra client có gửi access token và có đang gọi đúng API không. |
| `403` và `insufficient_scope` | Token không có scope cần thiết. | Không lặp lại token cũ; nếu nghiệp vụ cho phép, bắt đầu luồng xin thêm quyền. |
| `403` không có `insufficient_scope` | Có thể còn thiếu quyền theo người dùng, tổ chức, tài nguyên hoặc chính sách khác. | Hiển thị không đủ quyền; không mặc định refresh sẽ giải quyết. |
| `400`, `429`, `5xx` hoặc lỗi mạng | Request sai, bị giới hạn tốc độ, lỗi dịch vụ hoặc kết nối. | Xử lý theo loại lỗi; chỉ retry khi phù hợp, dùng backoff/`Retry-After` nếu có; không tự coi là token hết hạn. |

Mã HTTP và các tham số lỗi nêu trên là những trường hợp **thường dùng**, không bảo đảm mọi API trả thông tin chi tiết giống nhau. Với ứng dụng browser, để đọc được `WWW-Authenticate` bằng JavaScript trên yêu cầu cross-origin, API còn cần công bố header này qua cấu hình CORS phù hợp. Không suy diễn rằng mọi `401` đều do token hết hạn hoặc mọi `403` đều do thiếu scope.

## 5. Scope và audience: client phải gửi đúng token cho đúng API

Hai khái niệm dễ bị nhầm:

- **Scope** mô tả phạm vi quyền được cấp, ví dụ `orders.read` hoặc `orders.write`. API phải kiểm tra quyền cần cho thao tác cụ thể; client có thể dùng scope được trả về để quyết định tính năng nào nên hiện, nhưng giao diện không phải lớp kiểm soát quyền.
- **Audience** (`aud`, hoặc thông tin resource được gắn với token) xác định dịch vụ mà token được dự định sử dụng. Chỉ vì token hợp lệ đối với API A không có nghĩa API B được phép chấp nhận nó.

Ví dụ ứng dụng quản trị có hai chức năng:

| Lời gọi | Resource dự kiến | Quyền tối thiểu điển hình |
| --- | --- | --- |
| `GET /v1/orders/42` | `orders-api` | `orders.read` |
| `POST /v1/invoices` | `billing-api` | `invoices.write` |

Client cần xin và dùng token phù hợp với từng resource theo cách Authorization Server hỗ trợ. Nếu hệ thống sử dụng OAuth 2.0 Resource Indicators (RFC 8707), client có thể chỉ định tham số `resource` trong yêu cầu ủy quyền hoặc yêu cầu token, tùy cấu hình. Không mặc định mọi Authorization Server đều hỗ trợ tính năng này.

**Resource Server mới là nơi kiểm tra thực sự**: kiểm tra token đang `active`, audience khớp chính nó, có scope cần thiết và đáp ứng các quy tắc truy cập nghiệp vụ (chẳng hạn người dùng có sở hữu đơn hàng `42` hay không). Scope `orders.read` không tự động cho phép đọc mọi đơn hàng của mọi người dùng.

## 6. Vì sao client không tự introspect opaque token?

OAuth 2.0 Token Introspection (RFC 7662) là cơ chế để **Resource Server** hoặc thành phần được cấp quyền hỏi Authorization Server về trạng thái token. Introspection endpoint thường yêu cầu bên gọi tự xác thực hoặc được ủy quyền; không phải API công khai để bất kỳ browser client nào cũng có thể truy vấn.

Ví dụ dữ liệu introspection mà *Resource Server* có thể nhận (các trường ngoài `active` phụ thuộc Authorization Server):

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "web-portal",
  "token_type": "Bearer",
  "exp": 1796500000,
  "aud": "orders-api"
}
```

Client chỉ cần gửi access token đúng cách. Việc API quyết định token có còn hiệu lực hay không có thể bao gồm introspection, cache kết quả và kiểm tra chính sách. Nếu introspection trả `active: false`, Resource Server phải từ chối token; client không thể khắc phục bằng cách tự tin vào `expires_in` hoặc giải mã token.

Để giảm độ trễ, Resource Server có thể **cache kết quả introspection trong thời gian ngắn**, nhưng việc cache làm tăng độ trễ nhận biết token bị thu hồi. Thời gian cache và hành vi khi Authorization Server không thể truy cập là quyết định bảo mật của Resource Server, dựa trên mức rủi ro; client không được tự quyết định rằng token vẫn hợp lệ vì lần gọi trước đã thành công.

## 7. Bảo vệ bearer token theo loại client

Bearer token có nguy cơ bị **replay**: kẻ lấy được token có thể trình lại token khi nó còn hiệu lực, miễn đáp ứng các điều kiện mà Resource Server áp dụng. Vì vậy bảo vệ đường truyền, nơi lưu trữ và phạm vi token là bắt buộc.

| Môi trường | Cách quản lý phù hợp | Rủi ro cần lưu ý |
| --- | --- | --- |
| **Backend/daemon** | Giữ token trong bộ nhớ hoặc kho bí mật có kiểm soát truy cập, giới hạn quyền tiến trình và thời gian lưu; TLS khi gọi API. | Log, trace, exception, cấu hình hoặc bản sao lưu làm lộ token. |
| **Ứng dụng mobile/native** | Sử dụng cơ chế lưu trữ an toàn của nền tảng khi cần lưu qua phiên, như Keychain hoặc Android Keystore cùng thiết kế lưu trữ phù hợp. | Thiết bị bị xâm nhập, debug log, bản sao lưu, deep link không an toàn. |
| **Browser SPA gọi API trực tiếp** | Ưu tiên token ngắn hạn, giữ trong bộ nhớ khi phù hợp, hạn chế XSS bằng CSP, kiểm soát script của bên thứ ba và xác định rõ origin API. | JavaScript độc hại có thể đọc token trong runtime; `localStorage` không tự bảo vệ trước XSS. |
| **Browser dùng Backend-for-Frontend (BFF)** | BFF giữ OAuth token phía server; trình duyệt chỉ giữ phiên bằng cookie `HttpOnly`, `Secure`, `SameSite` theo thiết kế. | Cookie phiên vẫn cần kiểm soát CSRF, bảo vệ XSS và cấu hình cookie/ủy quyền đúng. |

Các nguyên tắc chung:

1. **HTTPS mọi chặng** từ client đến API; không cho phép token đi qua HTTP thuần. Kiểm soát redirect và chỉ gắn bearer token vào origin đã được cho phép.
2. **Không đưa token vào** URL, log, analytics, crash report, thông báo lỗi, mã nguồn, file cấu hình được commit hoặc telemetry. Khi cần chẩn đoán, dùng request ID hay correlation ID không chứa token.
3. **Giảm thời gian và phạm vi phơi lộ**: quyền tối thiểu, audience cụ thể, thời hạn vừa đủ, thu hồi khi phù hợp, xóa token không còn sử dụng.
4. **Phân biệt xác thực client và quyền của người dùng**: `client_id` không phải bằng chứng user đã đăng nhập, còn access token không tự động cho phép mọi thao tác của user.
5. **Không nhầm bearer với proof-of-possession**: DPoP hay mutual TLS sender-constrained token có yêu cầu chứng minh bên gửi khác với bearer thông thường. Nếu hệ thống triển khai những cơ chế đó, client phải tuân theo phương thức ràng buộc cụ thể.

Với browser gọi API ở origin khác, cấu hình CORS của Resource Server phải cho phép origin và header `Authorization` cần thiết. CORS chỉ là chính sách truy cập của trình duyệt, **không thay cho xác thực bearer token, introspection hay phân quyền** tại API.

## 8. Ví dụ xuyên suốt: xem đơn hàng với opaque bearer token

Giả sử ứng dụng `web-portal` muốn hiển thị đơn hàng `42`:

1. Người dùng đăng nhập/ủy quyền qua Authorization Server. Client nhận `access_token = opq_example_...`, `token_type = Bearer`, `expires_in = 900`, `scope = orders.read` cho `orders-api`.
2. Client gửi `GET https://api.example.test/v1/orders/42`, kèm `Authorization: Bearer opq_example_...`; token không xuất hiện trong URL hay log.
3. `orders-api` dùng introspection nếu cần; Authorization Server xác nhận token đang `active` và cung cấp metadata theo chính sách. API kiểm tra audience `orders-api`, scope `orders.read` và quyền đọc đơn hàng `42` của chủ thể.
4. Nếu đủ điều kiện, API trả `200 OK` và dữ liệu đơn hàng. Nếu token bị thu hồi, có thể trả `401 invalid_token`; nếu thiếu scope hoặc quyền thao tác, có thể trả `403`.
5. Client chỉ làm mới token khi có cơ chế phù hợp và phản hồi cho thấy việc đó có ích. Nếu không thể khôi phục quyền truy cập, ứng dụng yêu cầu đăng nhập lại hoặc thông báo không đủ quyền.

Điểm quan trọng: **opaque token không làm thay đổi cú pháp gọi API của client**. Khác biệt chính là logic xác minh ở phía Resource Server và Authorization Server; phía client tập trung vào dùng token đúng đích, giữ bí mật và xử lý vòng đời một cách an toàn.

## 9. Tự kiểm tra trước khi tích hợp

- Client đã nhận `token_type=Bearer` từ Authorization Server và gắn access token vào `Authorization` header qua HTTPS chưa?
- Token có đúng resource/audience, scope cần thiết và thời gian sử dụng phù hợp không? API có thực sự kiểm tra các điều kiện đó không?
- Client có tránh giải mã opaque token hoặc đưa token vào URL, storage dễ bị truy cập, log và hệ thống giám sát không?
- Luồng hết hạn/thu hồi có xử lý `401`, `403` khác nhau, refresh có giới hạn và tránh refresh đồng thời không?
- Resource Server có xác minh token bằng introspection/cơ chế đáng tin cậy và có chính sách rõ ràng cho cache, sự cố Authorization Server và thay đổi quyền không?

**Tài liệu chuẩn tham khảo:** OAuth 2.0 Bearer Token Usage — RFC 6750; OAuth 2.0 Token Introspection — RFC 7662; OAuth 2.0 Token Revocation — RFC 7009; OAuth 2.0 Resource Indicators — RFC 8707; OAuth 2.0 Security Best Current Practice — RFC 9700.
