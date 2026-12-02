# CONNECT và TRACE: mục đích giao thức và phạm vi nhận diện

Trong nhóm phương thức HTTP, **CONNECT** và **TRACE** có mục đích khác hẳn các thao tác đọc hoặc thay đổi tài nguyên nghiệp vụ. **CONNECT** yêu cầu một proxy thiết lập **đường hầm truyền dữ liệu (tunnel)** tới host và cổng đích. **TRACE** yêu cầu điểm nhận cuối **phản hồi lại thông điệp request đã nhận** để hỗ trợ chẩn đoán đường đi của thông điệp HTTP. Cả hai đều là phương thức chuẩn, nhưng không phải lựa chọn mặc định để xây dựng các endpoint CRUD.

Ví dụ, khi một HTTP client dùng forward proxy để truy cập `https://docs.example.org/guide`, client có thể gửi `CONNECT docs.example.org:443` đến proxy trước. Sau khi proxy xác nhận tunnel, client thực hiện bắt tay TLS **xuyên qua tunnel** và gửi GET trong kết nối được bảo vệ tới origin. Ngược lại, `TRACE /diagnostics` có thể giúp một công cụ được phép kiểm tra xem server hoặc một intermediary nhận request line và các header nào.

Hai phương thức này dễ bị hiểu sai: **CONNECT không tự tải trang web và không tự cung cấp TLS**, còn **TRACE không phải traceroute ở tầng mạng**. Một proxy mở tunnel cũng không có nghĩa client đã có quyền truy cập mọi đích, và một response TRACE có nội dung echo cũng không chứng minh đã khám phá được toàn bộ tuyến mạng.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Với mục tiêu hiểu hành trình request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, ta sẽ đọc các thông điệp thực tế, phân biệt kết quả HTTP với lỗi vận chuyển, khảo sát giới hạn cache và redirect, rồi thực hành nhận diện CONNECT và TRACE bằng công cụ phù hợp.

Sau bài học, bạn có thể:

- Giải thích vai trò **CONNECT trong forward proxy**, dạng request target `host:port` và ý nghĩa response thành công `2xx`.
- Phân biệt **bắt tay CONNECT**, **tunnel bytes**, **bắt tay TLS** và **HTTP request bên trong tunnel**.
- Hiểu vì sao một response `200 Connection Established` **không có body HTTP thông thường**, và cách CONNECT khác nhau giữa HTTP/1.1 với HTTP/2–HTTP/3.
- Giải thích TRACE như cơ chế **application-level message loop-back**, vai trò `Max-Forwards` và giới hạn của nội dung phản hồi.
- Phân biệt `407 Proxy Authentication Required` với `401 Unauthorized`, nhận diện `405`, `501` và lỗi kết nối trước/sau tunnel.
- Áp dụng các nguyên tắc bảo mật: giới hạn đích CONNECT, tránh dữ liệu nhạy cảm trong TRACE, không nhầm TRACE với browser CORS preflight hoặc distributed tracing.
- Thực hành có kiểm soát với `curl` và Java `HttpClient`.

## 1. Đặt CONNECT và TRACE trong bức tranh các HTTP method

| Method | Ý định chủ yếu | Ví dụ | Kết quả mong đợi |
|---|---|---|---|
| `GET` | Lấy representation của tài nguyên | `GET /documents/42` | Status, headers và có thể có body |
| `HEAD` | Lấy metadata phản hồi tương ứng GET | `HEAD /documents/42` | Status và headers, không có response content |
| `POST` | Yêu cầu tài nguyên đích xử lý request content | `POST /orders` | Kết quả xử lý hoặc tài nguyên mới |
| `PUT` | Tạo/thay thế trạng thái tại URI đích | `PUT /profiles/u42` | Tài nguyên được đặt vào trạng thái mong muốn |
| `PATCH` | Áp dụng tập thay đổi theo định dạng patch | `PATCH /profiles/u42` | Tài nguyên được thay đổi theo chỉ dẫn |
| `DELETE` | Yêu cầu gỡ liên kết tài nguyên đích với chức năng hiện tại | `DELETE /documents/42` | Quan hệ hiện tại bị loại bỏ theo hợp đồng |
| **`CONNECT`** | Yêu cầu proxy tạo tunnel đến host:port | `CONNECT docs.example.org:443` | Luồng dữ liệu hai chiều qua tunnel |
| **`TRACE`** | Yêu cầu điểm nhận cuối phản chiếu thông điệp HTTP đã nhận | `TRACE /diagnostics` | Response chẩn đoán, nếu server cho phép |
| `OPTIONS` | Hỏi về lựa chọn giao tiếp | `OPTIONS /profiles/u42` | Thông tin method/khả năng được công bố |

Tài nguyên đích vẫn là khái niệm nền tảng, nhưng **đích của CONNECT được thể hiện bằng authority `host:port`**, không phải path kiểu `/orders/123`. TRACE dùng URI/request target bình thường để định tuyến một request chẩn đoán tới điểm cần kiểm tra; response của nó không nhằm đọc tài nguyên như GET.

### Thuộc tính phương thức

| Thuộc tính HTTP | CONNECT | TRACE | Ý nghĩa |
|---|---|---|---|
| **Safe** | **Không** | **Có** | TRACE chỉ yêu cầu phản chiếu thông điệp; CONNECT yêu cầu thiết lập tunnel |
| **Idempotent** | **Không được bảo đảm** | **Có** | Gửi lặp CONNECT có thể tạo nhiều tunnel; TRACE không yêu cầu thay đổi trạng thái nghiệp vụ |
| **Response cacheable** | **Không** | **Không** | Response của hai method không được cache theo HTTP Semantics |

**Safe không có nghĩa vô hại về bảo mật.** TRACE là safe theo ý định HTTP nhưng có thể làm lộ header nếu cấu hình sai; CONNECT có thể bị lợi dụng để nối tới mạng nội bộ nếu proxy không kiểm soát đích. **Idempotent cũng không đồng nghĩa kết quả giống nhau qua mọi lần gọi**, vì hệ thống có thể thay đổi, log vẫn được ghi và kết nối có thể thất bại.

## 2. CONNECT: yêu cầu thiết lập tunnel qua proxy

Theo RFC 9110, `CONNECT` yêu cầu recipient thiết lập một tunnel tới **server đích được chỉ ra trong request target** và sau đó chuyển tiếp dữ liệu hai chiều qua tunnel cho tới khi nó được đóng. CONNECT thường dùng khi một HTTP client cần liên lạc với origin HTTPS **thông qua một forward proxy**.

Một tunnel không có nghĩa proxy phải hiểu nội dung ứng dụng. Sau khi tunnel hoạt động, proxy chuyển tiếp bytes giữa client và endpoint đích; các bytes đó có thể là dữ liệu TLS, nhưng CONNECT **không tự mã hóa dữ liệu**.

### 2.1. Các vai trò trong một kết nối proxy

```text
Client ───── HTTP proxy ───── Origin server
            (forward proxy)    docs.example.org:443

1. Client nói với proxy: CONNECT docs.example.org:443
2. Proxy thử mở kết nối tới origin:443
3. Proxy báo 2xx: tunnel đã được thiết lập
4. Client và origin trao đổi bytes xuyên qua proxy
5. Nếu origin dùng HTTPS: client bắt tay TLS với origin qua tunnel
6. Client gửi GET/POST/... bên trong TLS đã thiết lập
```

Ở đây có **hai đích khác nhau**:

- **Địa chỉ kết nối trực tiếp của client** là proxy, ví dụ `proxy.example:3128`.
- **Đích trong CONNECT request target** là `docs.example.org:443`, tức endpoint mà client muốn tunnel tới.

Đừng nhầm `Host: docs.example.org:443` của request CONNECT với URL trang `https://docs.example.org/guide`: path `/guide` chưa xuất hiện trong request CONNECT thông thường. Path của trang sẽ được gửi trong HTTP request **sau khi tunnel và, nếu cần, TLS đã thiết lập**.

### 2.2. Dạng request target đặc biệt: authority-form

HTTP/1.1 sử dụng **authority-form** đối với CONNECT:

```http
CONNECT docs.example.org:443 HTTP/1.1
Host: docs.example.org:443

```

Trong dòng đầu:

- `CONNECT` là method.
- `docs.example.org:443` là **authority**, gồm host và cổng kết nối.
- `HTTP/1.1` là phiên bản thông điệp.
- `Host` có giá trị authority tương ứng.

**Không dùng** `CONNECT /guide HTTP/1.1` để yêu cầu tunnel: `/guide` là origin-form path, không mô tả host và port cần kết nối. Cũng không gửi `CONNECT https://docs.example.org/guide HTTP/1.1` theo cách thông thường: CONNECT không dùng absolute URL chứa scheme và path làm request target trong HTTP/1.1.

So sánh với request qua proxy trong các trường hợp khác:

| Tình huống | Request line HTTP/1.1 minh họa | Ý định |
|---|---|---|
| GET trực tiếp tới origin | `GET /guide HTTP/1.1` | Lấy trang từ origin |
| GET qua forward proxy cho HTTP thông thường | `GET http://docs.example.org/guide HTTP/1.1` | Proxy xử lý/chuyển tiếp HTTP request |
| CONNECT đến server HTTPS qua proxy | `CONNECT docs.example.org:443 HTTP/1.1` | Tạo tunnel đến `docs.example.org:443` |

Với HTTP proxy truyền thống, request CONNECT được gửi **đến proxy**, không phải trực tiếp đến web server chỉ để “dùng method CONNECT”. Origin server thông thường không cung cấp endpoint CONNECT cho ứng dụng.

## 3. Đọc response CONNECT thành công: khi nào HTTP kết thúc và tunnel bắt đầu?

Giả sử proxy kết nối được tới `docs.example.org:443`:

```http
HTTP/1.1 200 Connection Established
Proxy-Agent: Example-Proxy

```

Sau **dòng trống kết thúc response headers**, tunnel đã được thiết lập. Từ lúc đó, các bytes mà client gửi qua cùng kết nối được chuyển qua tunnel; chúng **không còn được diễn giải như body của response `200`**.

### 3.1. Vì sao không có Content-Length trong 2xx CONNECT?

Theo HTTP Semantics, server **không được gửi `Content-Length` hoặc `Transfer-Encoding` trong response `2xx` thành công của CONNECT**. Nếu một proxy vi phạm và gửi các trường này, client phải bỏ qua chúng cho mục đích framing tunnel.

Ví dụ **không nên phát**:

```http
HTTP/1.1 200 Connection Established
Content-Length: 0

```

Dù nhìn có vẻ “body rỗng”, header `Content-Length: 0` không hợp lệ trong successful CONNECT response theo RFC 9110. Response headers kết thúc, rồi tunnel bắt đầu; **không có một HTTP response body hữu hạn cần đo độ dài trước khi sử dụng tunnel**.

Khi nhận `200 Connection Established`, client chỉ biết proxy báo đã mở đường hầm. Nó **chưa chứng minh**:

- server đích có chứng chỉ TLS hợp lệ;
- bắt tay TLS với đích đã thành công;
- request GET tiếp theo sẽ trả `200 OK`;
- nội dung được tải sẽ hợp lệ hoặc người dùng có đủ quyền truy cập;
- kết nối sẽ tồn tại ổn định cho đến khi tải xong.

### 3.2. Sau CONNECT 200, nếu TLS thất bại thì sao?

Một tình huống điển hình:

```text
Client → Proxy: CONNECT docs.example.org:443
Proxy  → Client: HTTP/1.1 200 Connection Established
Client ↔ Origin qua tunnel: TLS ClientHello / handshake
TLS thất bại vì chứng chỉ không hợp lệ hoặc bị cắt kết nối
```

**Lỗi TLS sau response CONNECT 200 không tự biến response đó thành `502` hay `500`.** CONNECT đã nhận status HTTP thành công ở tầng proxy, nhưng hoạt động bên trong tunnel thất bại ở tầng khác. Khi debug cần tách:

1. **Giai đoạn kết nối đến proxy**.
2. **Giai đoạn CONNECT proxy → đích**.
3. **Giai đoạn giao thức bên trong tunnel**, ví dụ TLS.
4. **Giai đoạn HTTP tới origin sau khi TLS thành công**.

Nếu TLS thành công, client mới có thể gửi request HTTPS bên trong tunnel. Với TLS end-to-end thông thường, HTTP proxy nhìn thấy target authority của CONNECT nhưng **không thấy path/body HTTPS bên trong TLS** nếu không có cơ chế chặn/giải mã TLS được cấu hình riêng.

## 4. Toàn bộ hành trình HTTPS qua HTTP proxy

Giả sử client muốn truy cập trang `https://docs.example.org/guide` qua proxy `proxy.example:3128`:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Forward Proxy
    participant O as Origin docs.example.org:443
    C->>P: TCP kết nối tới proxy:3128
    C->>P: CONNECT docs.example.org:443 HTTP/1.1
    P->>O: Mở kết nối đến docs.example.org:443
    O-->>P: Kết nối TCP sẵn sàng
    P-->>C: HTTP/1.1 200 Connection Established
    Note over C,O: Tunnel đã mở; trao đổi bytes hai chiều
    C->>O: TLS ClientHello qua proxy
    O-->>C: TLS handshake qua proxy
    C->>O: GET /guide trong TLS
    O-->>C: HTTP 200 + nội dung trang trong TLS
```

**Diễn giải đúng các lớp:**

| Giai đoạn | Bên phát/nhận | Loại dữ liệu | Điểm cần hiểu |
|---|---|---|---|
| Kết nối đến proxy | Client ↔ Proxy | TCP/TLS tới proxy, tùy cấu hình proxy | Có thể lỗi DNS hoặc kết nối trước cả CONNECT |
| CONNECT | Client → Proxy | Thông điệp HTTP yêu cầu tunnel | Target là `host:port`, không phải path trang |
| Proxy thiết lập kết nối | Proxy → Origin | Kết nối mạng | Có thể bị từ chối do DNS, firewall, port hoặc policy |
| CONNECT thành công | Proxy → Client | Response HTTP `2xx` | Sau headers bắt đầu tunnel |
| TLS tới origin | Client ↔ Origin qua proxy | TLS handshake | Client kiểm tra chứng chỉ origin theo chính sách |
| HTTP tới origin | Client ↔ Origin qua TLS | GET/POST/... và response HTTP | Trình duyệt/ứng dụng mới nhận nội dung mong muốn |

CONNECT thường là bước nền của HTTPS khi phải đi qua một HTTP forward proxy. **Nếu client kết nối trực tiếp tới origin HTTPS**, nó không nhất thiết gửi CONNECT ở bất kỳ bước nào. Vì thế không nên nói “HTTPS luôn bắt đầu bằng CONNECT”.

Đồng thời, **TLS giữa client và origin** khác **TLS giữa client và proxy**. Nếu sử dụng HTTPS proxy, có thể có lớp TLS bảo vệ kênh client→proxy trước khi gửi CONNECT; tunnel còn có thể mang TLS end-to-end tới origin. Cấu hình này thay đổi bề mặt quan sát và bảo vệ dữ liệu, nhưng không làm đổi ngữ nghĩa CONNECT.

## 5. CONNECT không phải GET/POST và cũng không phải WebSocket Upgrade

CONNECT chỉ thiết lập đường truyền hai chiều. Nó **không gửi biểu diễn tài nguyên** như GET và **không yêu cầu xử lý request content theo tài nguyên ứng dụng** như POST.

Ví dụ sau CONNECT thành công, client có thể gửi một request GET bên trong tunnel để lấy trang. Hai bước là hai ngữ nghĩa khác nhau:

```text
CONNECT docs.example.org:443  → tạo tunnel qua proxy
GET /guide                    → yêu cầu tài nguyên từ origin bên trong tunnel
```

Không nhầm với hai cơ chế liên quan:

- **HTTP/1.1 WebSocket Upgrade** thường bắt đầu bằng một request **GET** có `Upgrade: websocket` và một handshake chuyển giao thức theo quy tắc WebSocket. Đó không phải CONNECT thông thường.
- **Extended CONNECT trên HTTP/2/HTTP/3** có các quy tắc bổ sung, ví dụ để thiết lập WebSocket theo những RFC chuyên biệt. Nó không có nghĩa mọi CONNECT là WebSocket, và không nên gửi thêm pseudo-header ngoài quy tắc cơ bản khi chưa có thỏa thuận hỗ trợ.

Đối với bài này, phạm vi nhận diện quan trọng nhất là: **CONNECT thông thường nhằm yêu cầu tunnel**, còn những giao thức mở rộng trên tunnel cần được học và triển khai theo quy chuẩn riêng.

## 6. Kết quả CONNECT thất bại: 407, 403, 502 và các lỗi khác

Nếu proxy không thể hoặc không cho phép thiết lập tunnel, nó gửi response HTTP lỗi theo cách thông thường **trước khi tunnel bắt đầu**.

| Status từ proxy | Diễn giải thường gặp | Hướng xử lý |
|---|---|---|
| `200 Connection Established` (hoặc `2xx` thành công khác) | Proxy báo tunnel đã được tạo | Bắt đầu giao thức trong tunnel, ví dụ TLS |
| `400 Bad Request` | Request target/headers không hợp lệ | Kiểm tra `host:port` và cú pháp request |
| `401 Unauthorized` | Một server yêu cầu xác thực theo cơ chế HTTP thông thường | Xác định bên trả response; không nhầm với proxy auth |
| `403 Forbidden` | Proxy từ chối CONNECT vì chính sách/quyền | Kiểm tra port, host, mạng đích và quyền |
| `405 Method Not Allowed` | Tài nguyên/endpoint nhận request không hỗ trợ CONNECT | Xem `Allow`; kiểm tra đã gửi đến proxy đúng chưa |
| `407 Proxy Authentication Required` | Proxy cần credentials hợp lệ | Xem `Proxy-Authenticate`, cấu hình proxy auth |
| `429 Too Many Requests` | Hệ thống giới hạn số lần gọi | Giảm nhịp, xem `Retry-After` nếu có |
| `500 Internal Server Error` | Lỗi xử lý nội bộ | Xem log proxy |
| `501 Not Implemented` | Server/gateway không hỗ trợ chức năng cần cho method | Kiểm tra có đúng proxy và phiên bản không |
| `502 Bad Gateway` | Proxy/gateway gặp lỗi khi làm việc với upstream | Kiểm tra reachability/upstream/policy |
| `503 Service Unavailable` | Proxy không thể phục vụ tạm thời | Kiểm tra tải hệ thống và retry policy |
| `504 Gateway Timeout` | Gateway/proxy đợi upstream quá thời hạn | Kiểm tra timeout và kết nối mạng |

Các response lỗi, như `407`, vẫn được truyền theo quy tắc HTTP thông thường và **có thể có response body** mô tả lỗi. **Không được bắt đầu gửi TLS tới origin nếu CONNECT chưa nhận response `2xx` hợp lệ**.

### 6.1. Proxy Authentication khác Origin Authentication

Ví dụ proxy yêu cầu xác thực:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Type: text/plain

Proxy authentication required
```

- **`407`**: proxy yêu cầu xác thực; response có thể chứa `Proxy-Authenticate`.
- **`Proxy-Authorization`**: header client sử dụng khi cung cấp credentials cho proxy theo cơ chế proxy authentication.
- **`401 Unauthorized`**: thường liên quan tài nguyên/origin cần xác thực, có thể kèm `WWW-Authenticate`.
- **`Authorization`**: header dùng cho cơ chế xác thực đối với tài nguyên origin.

Đừng gửi credential dành cho **origin** như thể nó là **proxy credential**, hoặc ngược lại. Thư viện HTTP nên được cấu hình đúng proxy auth; tránh hardcode password/token trong source hoặc lệnh shell dễ bị ghi vào lịch sử và log.

Nếu proxy cho phép CONNECT nhưng origin HTTPS sau đó trả `401` bên trong tunnel, đó là **hai response thuộc hai giai đoạn khác nhau**. Kết quả `401` từ origin không chứng minh CONNECT đã thất bại.

## 7. Hạn chế bảo mật của CONNECT: tunnel không phải lối ra tự do

Một proxy CONNECT kém kiểm soát có thể bị lợi dụng để kết nối tới địa chỉ nội bộ, cổng dịch vụ nhạy cảm, hệ thống metadata hoặc máy chủ không được phép. Vì vậy bảo mật CONNECT là một phần của cấu hình **forward proxy** và chính sách mạng, không chỉ chuyện parse HTTP method.

Nguyên tắc triển khai:

1. **Giới hạn target host và port:** chỉ cho phép các đích/cổng cần thiết theo chính sách, không mở một proxy công khai có thể CONNECT tới mọi nơi.
2. **Kiểm tra IP đích sau phân giải DNS:** tránh chỉ dựa trên tên host để bỏ qua private/loopback/link-local networks hoặc thay đổi DNS ngoài dự kiến.
3. **Xác thực/ủy quyền trước khi mở tunnel:** phân biệt người dùng, nhóm, máy khách hoặc loại dịch vụ được phép.
4. **Giới hạn số tunnel đồng thời, thời lượng và lưu lượng:** tránh proxy bị dùng để quét mạng hoặc chiếm tài nguyên.
5. **Bảo vệ credentials và metadata:** host/port đích xuất hiện trong CONNECT request; dùng kết nối bảo vệ tới proxy khi cần và hạn chế log nhạy cảm.
6. **Kiểm soát TLS:** CONNECT chỉ thiết lập tunnel; client vẫn cần kiểm tra chứng chỉ origin và không tự động bỏ xác thực TLS chỉ để “cho chạy được”.
7. **Quan sát và audit có giới hạn:** ghi mục tiêu, status, thời lượng khi cần để chẩn đoán, nhưng không ghi trái chính sách về dữ liệu riêng tư.

**Không dùng CONNECT như API để bỏ qua kiểm soát truy cập** hoặc coi một tunnel thành công là bằng chứng ứng dụng bên trong đã xác thực, mã hóa và vận hành an toàn. Proxy có trách nhiệm bảo vệ tầng mạng; origin server vẫn phải bảo vệ tài nguyên của chính nó.

## 8. CONNECT qua HTTP/2 và HTTP/3: tunnel là stream, không phải toàn bộ socket

Ở HTTP/1.1, sau khi nhận `2xx CONNECT`, bytes tiếp theo trên cùng kết nối được hiểu là dữ liệu tunnel. Nhưng HTTP/2 và HTTP/3 là giao thức **stream/frame**, nên cách truyền không thể sao chép nguyên xi hành vi TCP ở HTTP/1.1.

### 8.1. CONNECT thông thường trong HTTP/2

Các pseudo-header nhận diện CONNECT thông thường:

```text
:method = CONNECT
:authority = docs.example.org:443
```

Theo quy tắc HTTP/2, **CONNECT thông thường phải có `:authority` và không được có `:scheme` hay `:path`**. Cần phân biệt với GET/POST thông thường:

```text
:method = GET
:scheme = https
:authority = docs.example.org
:path = /guide
```

Khi proxy chấp nhận CONNECT, nó gửi response HEADERS chứa `:status = 200` và sử dụng **DATA frames của stream CONNECT** để mang dữ liệu tunnel hai chiều. Các stream HTTP/2 khác trên cùng kết nối có thể tiếp tục hoạt động; **không phải toàn bộ kết nối TCP bị chuyển thành tunnel độc quyền** như mô hình HTTP/1.1.

### 8.2. CONNECT thông thường trong HTTP/3

HTTP/3 giữ nguyên ý nghĩa method/authority và truyền tunnel trên HTTP stream qua QUIC, với quy tắc framing và flow-control tương ứng. Không dùng `Transfer-Encoding: chunked` của HTTP/1.1 để mô tả dữ liệu tunnel HTTP/2/HTTP/3.

Có những mở rộng như **Extended CONNECT** và các cơ chế tunneling UDP theo RFC riêng, nhưng **không phải nội dung bắt buộc để nhận diện CONNECT thông thường**. Nếu API/proxy muốn dùng mở rộng, phải có hỗ trợ và negotiation đúng quy chuẩn liên quan.

### 8.3. Ba sai lầm hay gặp khi đọc capture

- Nhìn `:method = CONNECT` trên HTTP/2 rồi tưởng dữ liệu tunnel sẽ xuất hiện ngay sau một dòng trống như HTTP/1.1.
- Đọc `:authority = docs.example.org:443` thành URL của trang `/guide`. CONNECT vẫn chỉ rõ **host:port**.
- Nhầm response `:status = 200` của CONNECT với response `200 OK` của GET **sau khi** kết nối TLS đến origin. Đây là hai trao đổi có mục tiêu khác nhau.

## 9. TRACE: cơ chế phản hồi lại thông điệp HTTP đã nhận

Theo RFC 9110, **TRACE yêu cầu một dạng loop-back ở tầng ứng dụng**: recipient cuối phản hồi lại thông điệp request mà nó nhận, để client có thể quan sát điều gì đã đi qua đường HTTP tới điểm nhận đó.

TRACE **không lấy một tài nguyên như GET**, **không ghi dữ liệu như PUT** và **không mở tunnel như CONNECT**. Nó là công cụ chẩn đoán thông điệp, vốn có thể bị tắt ở server/proxy vì lý do bảo mật.

### 9.1. TRACE request không mang request body

Một request TRACE minh họa:

```http
TRACE /diagnostics HTTP/1.1
Host: api.example.com
Max-Forwards: 0

```

**Client không được sinh request content cho TRACE.** Theo RFC 9110, client cũng **không được cố ý sinh các request header chứa dữ liệu nhạy cảm** mà có thể bị lộ khi phản hồi. Không gửi cookie, bearer token, mật khẩu, thông tin xác thực hoặc thông tin định danh nhạy cảm khi thử TRACE.

`Max-Forwards: 0` là một header chẩn đoán nhằm giới hạn chuyển tiếp, được giải thích kỹ ở phần sau. Không nhầm với TTL của IP hoặc số lần redirect.

### 9.2. Response TRACE: message/http và phản chiếu request

Nếu server hỗ trợ TRACE và được phép phản hồi, một response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: message/http
Cache-Control: no-store
Connection: close

TRACE /diagnostics HTTP/1.1
Host: api.example.com
Max-Forwards: 0
```

**Đây là ví dụ minh họa phản chiếu một thông điệp HTTP/1.1 không có thông tin nhạy cảm.** Server thường gửi lại request mà nó **thực sự nhận**, nhưng có thể bỏ những header có nguy cơ lộ dữ liệu. Response content có media type `message/http`; nếu response dùng HTTP/1.1 với `Connection: close` và không có `Content-Length`/`Transfer-Encoding`, kết thúc kết nối có thể định ranh giới body theo quy tắc framing. Một server thực tế có thể dùng framing khác.

Không đọc response TRACE như một JSON API thông thường. Nội dung là **một thông điệp HTTP được phản chiếu dưới dạng dữ liệu**, chứa request line và header tại điểm nhận. Nó có ích để phát hiện một số thay đổi do intermediary, nhưng **không bảo đảm phản chiếu nguyên từng byte trên đường truyền** và không cho thấy mọi sự kiện ở DNS, TCP hoặc TLS.

### 9.3. TRACE khác GET và HEAD

| Điểm so sánh | GET | HEAD | TRACE |
|---|---|---|---|
| Mục đích | Đọc representation của tài nguyên | Đọc metadata tương ứng với GET | Quan sát thông điệp request đã đến điểm nhận |
| Request body có ngữ nghĩa chung? | Không | Không | **Client MUST NOT tạo request content** |
| Response body | Thường có khi thành công | Không có | Có thể chứa thông điệp HTTP được phản chiếu nếu được hỗ trợ |
| Media type response thường gặp | JSON, HTML, ảnh... | Header mô tả representation GET | `message/http` |
| Nguy cơ đặc thù | Lộ dữ liệu nếu phân quyền/cache sai | Lộ metadata | Lộ request headers nếu TRACE echo thiếu lọc |
| Cacheable? | Có thể, tùy quy tắc | Có thể, tùy quy tắc | **Không** |

## 10. Max-Forwards: xác định nơi dừng chuyển tiếp TRACE hoặc OPTIONS

**`Max-Forwards`** là request header chuẩn dùng với **TRACE và OPTIONS** để giới hạn số lần proxy được tiếp tục chuyển tiếp request. Nó là một số nguyên không âm.

Ví dụ client gửi:

```http
TRACE /diagnostics HTTP/1.1
Host: api.example.com
Max-Forwards: 2

```

Các intermediary có trách nhiệm kiểm tra và giảm giá trị trước khi forward:

```mermaid
flowchart LR
    C["Client: Max-Forwards = 2"] --> P1["Proxy A nhận 2, forward 1"]
    P1 --> P2["Proxy B nhận 1, forward 0"]
    P2 --> P3["Proxy C nhận 0: trả response, không forward"]
```

Quy tắc chính:

1. Nếu intermediary nhận `Max-Forwards: 0`, nó **không được forward request** và phải trả lời như recipient cuối cho request này.
2. Nếu giá trị **lớn hơn 0**, intermediary khi forward phải **giảm đi 1**.
3. Nếu request không có `Max-Forwards`, cơ chế giới hạn theo header này không hoạt động.
4. Header này dùng cho TRACE **và OPTIONS**; không phải cơ chế định tuyến tunnel CONNECT.

Một client được phép có thể thử các giá trị khác nhau để quan sát response của các điểm trung gian. Tuy nhiên, không phải proxy nào cũng cho phép TRACE, và những thay đổi qua NAT, gateway hoặc load balancer có thể khiến kết quả khó diễn giải. **Max-Forwards không phải bộ đếm hop IP và TRACE không tương đương traceroute**.

### Vai trò của Via

Một số proxy thêm header `Via` khi chuyển tiếp HTTP message, giúp cho biết các intermediary đã xử lý request. Khi TRACE phản chiếu request, `Via` có thể xuất hiện trong nội dung trả về:

```http
TRACE /diagnostics HTTP/1.1
Host: api.example.com
Max-Forwards: 0
Via: 1.1 edge-proxy
```

Nhưng nội dung TRACE chỉ phản ánh **điểm nhận cuối mà client khảo sát**, trong phạm vi các trường không bị loại bỏ vì bảo mật. Không dùng số lượng/giá trị `Via` để kết luận chắc chắn sơ đồ vật lý đầy đủ của mạng.

## 11. Rủi ro bảo mật và lý do TRACE thường bị vô hiệu hóa

TRACE có lịch sử bị hạn chế do nguy cơ **phản chiếu thông tin nhạy cảm**. Nếu recipient trả lại header như `Authorization` hoặc `Cookie` trong body, request chẩn đoán có thể biến dữ liệu vốn chỉ gửi cho server thành nội dung đọc được ở nơi khác nếu cấu hình hay các kiểm soát trình duyệt/ứng dụng bị lỗi.

Do đó:

- **Client không được gửi credentials hoặc dữ liệu nhạy cảm qua TRACE**.
- **Server hỗ trợ TRACE nên loại bỏ các header có thể chứa dữ liệu nhạy cảm** khỏi nội dung phản chiếu.
- Với nhiều dịch vụ web/API công khai, **tắt TRACE tại web server, reverse proxy hoặc gateway** là lựa chọn bảo mật phổ biến.
- Nếu cần TRACE trong môi trường nội bộ, nên **giới hạn caller, đường truy cập, thời gian sử dụng, ghi log an toàn** và kiểm thử không phản chiếu dữ liệu nhạy cảm.
- Không coi chỉ có CORS hoặc browser chặn method là đủ bảo vệ; native HTTP client vẫn có thể gửi TRACE trực tiếp nếu server mở.

**Cross-Site Tracing (XST)** là tên gọi lịch sử cho các rủi ro liên quan việc TRACE trả lại header mà script có thể tìm cách khai thác trong một số bối cảnh. Khả năng tấn công thực tế phụ thuộc browser và cấu hình; không suy rằng một response TRACE bất kỳ chứng minh ngay có lỗ hổng khai thác được.

### TRACE có gửi được bằng fetch hay HTML form không?

Trong Fetch API của trình duyệt hiện đại, **CONNECT và TRACE nằm trong nhóm forbidden methods** (cùng TRACK): JavaScript không được tự do dùng `fetch(..., {method:"TRACE"})` hoặc `fetch(..., {method:"CONNECT"})` để phát yêu cầu như GET/POST.

Điều này **không làm hai method biến mất khỏi HTTP**. Forward proxy và native clients vẫn có thể dùng CONNECT; các công cụ như cURL có thể gửi TRACE nếu hệ thống đích cho phép. Browser có thể tự dùng CONNECT **ở tầng kết nối proxy**, trong khi JavaScript của trang web không được trực tiếp yêu cầu một CONNECT tùy ý.

Đừng nhầm **TRACE** với **CORS preflight OPTIONS**, vốn là một request do browser gửi để hỏi chính sách cross-origin trước khi gửi request thực tế.

## 12. TRACE khác traceroute và distributed tracing

Ba tên gọi gần nhau nhưng ở các tầng khác:

| Công cụ/cơ chế | Tầng chủ yếu | Quan sát | Không thể kết luận |
|---|---|---|---|
| **HTTP TRACE** | HTTP/application | Request line và header mà recipient HTTP nhận | Toàn bộ route IP, certificate/TLS, mọi log nội bộ |
| **traceroute/tracert** | IP/network | Các hop mạng có thể phản hồi khi thử TTL/hop limit | Nội dung request HTTP từng proxy đã nhận |
| **Distributed tracing** (trace ID, spans) | Observability ứng dụng | Các span do dịch vụ được instrument tạo ra | Bất kỳ gói tin nào cũng phải được HTTP TRACE phản chiếu |

Một trace ID trong `traceparent` (theo hệ thống observability) **không phải HTTP method TRACE**. Distributed tracing cần sự hợp tác của nhiều dịch vụ và instrumentation; HTTP TRACE chỉ phản hồi một thông điệp HTTP đến điểm nhận cuối tương ứng.

**Định nghĩa phạm vi chính xác giúp debug đúng lớp lỗi:** nếu mục tiêu là kiểm tra proxy thêm header nào, TRACE có thể hữu ích khi được phép; nếu mục tiêu là kiểm tra DNS hoặc nghẽn mạng, dùng công cụ khác; nếu muốn biết một request qua năm microservice tốn thời gian ra sao, dùng distributed tracing.

## 13. TRACE gặp status nào, và làm sao đọc kết quả?

| Status | Cách hiểu khi gọi TRACE | Hướng xử lý |
|---|---|---|
| `200 OK` | Recipient phản hồi thông điệp theo TRACE nếu được hỗ trợ | Kiểm tra `Content-Type: message/http` và nội dung đã lọc |
| `400 Bad Request` | Request không hợp lệ | Kiểm tra request-target, Max-Forwards và header |
| `401 Unauthorized` | Server yêu cầu xác thực theo policy | Không gửi thử credential thật bằng TRACE; xem chính sách |
| `403 Forbidden` | TRACE bị chặn do policy/quyền | Không cố vượt kiểm soát; dùng công cụ chẩn đoán được cho phép |
| `404 Not Found` | URI không được nhận diện hoặc server không công bố tài nguyên | Kiểm tra routing; không mặc định TRACE sẽ hoạt động |
| `405 Method Not Allowed` | Recipient nhận biết TRACE nhưng tài nguyên không cho dùng | Xem `Allow` nếu có |
| `407 Proxy Authentication Required` | Proxy cần xác thực trước khi chuyển tiếp | Phân biệt lỗi proxy với hỗ trợ TRACE của origin |
| `429 Too Many Requests` | Giới hạn tần suất | Dừng thăm dò hoặc giảm nhịp theo policy |
| `501 Not Implemented` | Server không hỗ trợ chức năng cần cho method | Không coi là bằng chứng mạng hỏng |
| `500` / `502` / `503` / `504` | Lỗi server/gateway/upstream | Kiểm tra log và từng tầng giao tiếp |

`405` theo HTTP Semantics cần có header `Allow` công bố method hiện được tài nguyên hỗ trợ. Việc TRACE bị trả `403` hoặc `405` trên môi trường production **thường là chính sách hợp lý**, không nhất thiết là lỗi cần “sửa” bằng cách bật TRACE.

**Không nhận được status nào** do timeout, DNS, TCP/QUIC hoặc TLS thất bại là lỗi truyền tải, không phải `500` giả định. Nếu proxy phản hồi TRACE với `Max-Forwards: 0`, đó có thể là phản hồi của proxy, **không phải origin**, nên không suy rộng kết quả về ứng dụng phía sau.

## 14. Cache, redirect và content negotiation với hai method

### 14.1. Cả CONNECT và TRACE đều không có response cacheable

Theo RFC 9110, **response của CONNECT và TRACE không cacheable**. Với CONNECT, kết quả là thiết lập tunnel gắn với kết nối/stream hiện tại, không thể tái sử dụng như một response GET. Với TRACE, nội dung phản chiếu request tại thời điểm nhận có ý nghĩa chẩn đoán và có thể chứa metadata; không nên được tái sử dụng cho request khác.

`Cache-Control: no-store` có thể xuất hiện để nhấn mạnh chính sách không lưu nội dung chẩn đoán, nhưng **không phải điều kiện quyết định** hai method không cacheable theo HTTP Semantics.

### 14.2. Redirect của CONNECT cần được hiểu khác redirect GET

Nếu một client nhận `3xx` trong giai đoạn thiết lập tunnel, **tunnel chưa được xác lập** chỉ vì server trả `Location`. Không tự động gửi CONNECT hoặc credentials đến một đích mới chưa được tin cậy, đặc biệt khi redirect có thể đổi proxy hoặc host/cổng target.

Nếu `2xx CONNECT` đã thành công, bytes tiếp theo thuộc tunnel; lúc này không có một response HTTP redirect “bên trong” giai đoạn CONNECT để client tiếp tục xử lý như response thường. Một redirect `301/302/307/308` có thể xuất hiện **sau đó trong HTTP trao đổi với origin**, nhưng đó là request khác đi qua tunnel.

### 14.3. TRACE phản chiếu request; Accept không biến nó thành API JSON

TRACE thành công theo chuẩn sử dụng response content kiểu `message/http` để phản chiếu thông điệp đã nhận. Request `Accept: application/json` **không bảo đảm server sẽ tạo JSON** cho TRACE. Nếu một server trả nội dung tùy biến khác, cần kiểm tra hợp đồng riêng và `Content-Type` thực tế.

Cũng không tự thêm body vào TRACE để “thử content negotiation”; client **MUST NOT gửi request content** với TRACE theo quy tắc chuẩn.

## 15. Thực hành nhận diện CONNECT bằng cURL

**Chỉ dùng hệ thống proxy và origin mà bạn được phép kiểm tra.** Các domain `example` dưới đây chỉ mô tả cú pháp, không khẳng định endpoint thật tồn tại.

### 15.1. Truy cập HTTPS qua HTTP forward proxy

```bash
curl -v \
  --proxy 'http://proxy.example:3128' \
  'https://docs.example.org/guide'
```

Khi proxy hỗ trợ CONNECT, verbose output có thể cho thấy các mốc kiểu:

```text
* Connected to proxy.example (...):3128
> CONNECT docs.example.org:443 HTTP/1.1
> Host: docs.example.org:443
< HTTP/1.1 200 Connection Established
* CONNECT tunnel established
* TLS handshake with docs.example.org (through tunnel)
> GET /guide HTTP/...
< HTTP/... 200 ...
```

Đây là **mô phỏng hình thức log**; chi tiết dòng, phiên bản HTTP và độ dài thông điệp tùy phiên bản cURL, proxy và negotiation. Sau khi CONNECT thành công, cURL thực hiện TLS tới origin và sau đó gửi HTTP request của URL, thay vì người dùng phải dùng `curl -X CONNECT` để tự quản lý tunnel.

Nếu proxy yêu cầu `407`, kiểm tra cấu hình proxy auth theo hướng dẫn của tổ chức. Tránh đưa password/token thật vào ví dụ, lịch sử shell hoặc tùy chọn verbose có thể làm lộ thông tin.

### 15.2. Phân biệt lỗi ở mỗi giai đoạn

```text
Không kết nối được proxy
  → lỗi DNS/TCP/TLS tới proxy, chưa có CONNECT response

Nhận 407 Proxy Authentication Required
  → proxy yêu cầu xác thực, chưa thiết lập tunnel

Nhận 403 Forbidden cho CONNECT
  → proxy chặn host/port hoặc policy, chưa có tunnel

Nhận 200 Connection Established rồi TLS certificate error
  → tunnel đã mở nhưng TLS tới origin thất bại

Nhận 200 Connection Established rồi origin trả HTTP 404
  → CONNECT và TLS có thể đã thành công; lỗi ở request URL tới origin
```

Khi xem log, phải tách **status CONNECT** khỏi **status HTTP của origin**. Đó là hai kết quả thuộc hai lượt trao đổi có vai trò khác nhau.

## 16. Thực hành TRACE và Max-Forwards bằng cURL

**Không thử TRACE trên dịch vụ production hoặc endpoint không thuộc quyền kiểm soát của bạn.** Dùng server thí nghiệm nội bộ được phép hỗ trợ TRACE, ví dụ `http://127.0.0.1:8080/diagnostics` nếu đã cấu hình trước.

### 16.1. Gửi TRACE không có body, không có credentials

```bash
curl -i -X TRACE \
  -H 'Max-Forwards: 0' \
  'http://127.0.0.1:8080/diagnostics'
```

Khi server có hỗ trợ, client có thể thấy `200 OK`, `Content-Type: message/http` và phần body phản chiếu request. Nếu nhận `403`/`405`/`501`, hãy coi đó là thông tin về policy/capability, **không cố tìm cách vượt chặn**.

Không thêm `--data`, `--data-raw`, cookie, bearer token hoặc header chứa thông tin cá nhân. TRACE chuẩn **không có request content** và không nên phản chiếu dữ liệu nhạy cảm.

### 16.2. Max-Forwards cần có proxy trung gian mới quan sát được nhiều nấc

```bash
# Hai ví dụ chỉ có ý nghĩa khi đường đi có intermediary hỗ trợ TRACE
curl -i -X TRACE -H 'Max-Forwards: 0' \
  'http://127.0.0.1:8080/diagnostics'

curl -i -X TRACE -H 'Max-Forwards: 1' \
  'http://127.0.0.1:8080/diagnostics'
```

Nếu request đi thẳng từ client tới origin mà không qua proxy, kết quả có thể giống nhau: **Max-Forwards không tạo ra proxy giả và không tự liệt kê mạng**.

### 16.3. Một số lưu ý cURL

- `-X TRACE` chọn method nhưng không tự thêm body; điều quan trọng là **không dùng các tùy chọn gửi body**.
- `-i` hiện cả status/response headers; `-v` giúp quan sát đường kết nối và proxy nhưng có thể tiết lộ metadata trong log.
- Trong Windows PowerShell 5.1, gọi `curl.exe` nếu cần cURL thật thay cho alias `curl`; cú pháp `\` nối dòng trong ví dụ dùng shell Unix.
- Đừng bật chế độ lưu toàn bộ phản hồi TRACE có chứa dữ liệu nhạy cảm, kể cả khi hệ thống thí nghiệm cho phép.

## 17. Java HttpClient: cấu hình HTTPS đi qua proxy

Với Java 11+, `java.net.http.HttpClient` hỗ trợ cấu hình proxy cho request tới origin. HTTP client sẽ quản lý giao thức proxy/tunnel theo cách triển khai thích hợp; ứng dụng thường **không cần tự xây request CONNECT**.

Ví dụ:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpsViaProxyExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(
                        new InetSocketAddress("proxy.example", 3128)))
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://docs.example.org/guide"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Origin HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " + response.headers()
                .firstValue("Content-Type").orElse("(absent)"));
        System.out.println("Body length: " + response.body().length());
    }
}
```

**Điểm cần phân biệt:**

1. `ProxySelector` cấu hình nơi client kết nối ban đầu.
2. URL request vẫn là `https://docs.example.org/guide`; client muốn lấy trang, nên ứng dụng chọn `GET`.
3. Nếu phải thiết lập tunnel qua HTTP forward proxy, HTTP client xử lý CONNECT ở tầng vận chuyển tương ứng. Ứng dụng không gửi `GET` trực tiếp đến proxy rồi giả vờ đó là CONNECT.
4. `response.statusCode()` là status của **HTTP response đối với GET ở origin** khi `send(...)` thành công. Vấn đề trong giai đoạn CONNECT/TLS có thể biểu hiện thành ngoại lệ hoặc kết quả đặc thù của client, nên không được mặc định đây là status CONNECT.
5. `connectTimeout` và request timeout giúp giới hạn việc chờ; lỗi DNS/TLS/network có thể được biểu diễn bằng `IOException`, không phải một HTTP status.
6. Proxy authentication cần cấu hình đúng theo môi trường, tránh hardcode password trong source.

Đoạn code dùng host giả định để minh họa và không có bảo đảm kết nối thật. Với môi trường sản xuất, hãy xác định loại proxy (HTTP hay HTTPS), chính sách xác thực, certificate trust và timeout trước khi triển khai.

### Java có nên tự gọi TRACE để chẩn đoán không?

HTTP client native có thể có khả năng phát những method không phổ biến, nhưng nhiều server/proxy chủ động chặn TRACE. Trong bài này, **cURL trên lab được cho phép** là cách quan sát TRACE rõ ràng hơn. Không thêm `TRACE` vào business flow chỉ để theo dõi request; hãy ưu tiên log, request ID và distributed tracing được thiết kế phù hợp.

## 18. Chẩn đoán CONNECT và TRACE theo từng lớp

Khi có lỗi, xác định đang gặp vấn đề **CONNECT, TRACE hay giao thức khác bên trong tunnel** trước khi xem status.

### 18.1. Bảng tình huống thường gặp

| Hiện tượng | Cách đọc có thể đúng | Hướng kiểm tra |
|---|---|---|
| Không kết nối được `proxy.example:3128` | Chưa tới giai đoạn CONNECT | DNS, TCP, proxy URL, firewall |
| CONNECT trả `407` | Proxy đòi xác thực | `Proxy-Authenticate`, cấu hình credentials |
| CONNECT trả `403` | Proxy chặn đích/port | Chính sách proxy, host và port hợp lệ |
| CONNECT trả `405` | Recipient không hỗ trợ CONNECT tại đích | Đã cấu hình đúng forward proxy chưa? Xem `Allow` |
| CONNECT trả `502`/`504` | Proxy không thiết lập/kết nối upstream đúng cách | DNS và reachability từ proxy tới origin, timeout |
| CONNECT trả `200` rồi HTTPS lỗi certificate | Tunnel hoạt động, TLS tới origin thất bại | Chain chứng chỉ, SNI, hostname, trust store |
| CONNECT `200` rồi GET nhận `404` | Origin không tìm thấy URL | Kiểm tra path/route; không quy lỗi cho CONNECT |
| HTTP/2 CONNECT có `:path` trong request thông thường | Sai pseudo-header cho regular CONNECT | Dùng `:method CONNECT` + `:authority` đúng quy tắc |
| TRACE trả `403`/`405` | TRACE có thể bị vô hiệu hóa đúng policy | Dùng log/observability hoặc lab riêng |
| TRACE nhận `200` nhưng không thấy toàn bộ headers | Server có thể lọc trường nhạy cảm | Xem policy, không cố đưa credentials vào |
| TRACE có `Max-Forwards: 0` và response từ proxy | Intermediary dừng forward theo chuẩn | Xác định vị trí final recipient của lượt kiểm tra |
| TRACE bị nhầm với traceroute | Hai công cụ ở hai tầng khác nhau | Dùng công cụ mạng hoặc distributed tracing phù hợp |
| Client báo timeout không có status | Lỗi transport/trước response | Kiểm tra từng giai đoạn, không tự gán `500` |

### 18.2. Quy trình theo thứ tự

1. **Đọc method thật:** đó là CONNECT/TRACE, hay GET/OPTIONS bị lẫn trong log?
2. **Đọc target:** CONNECT phải có authority `host:port`; TRACE dùng request target thích hợp như `/diagnostics`.
3. **Xác định bên nhận:** forward proxy, gateway, intermediary hay origin? Cùng status nhưng ý nghĩa vận hành khác nhau.
4. **Tìm response HTTP thật:** có `200`, `407`, `403`, `405` hay `502` không, hay chỉ timeout?
5. **Nếu CONNECT thành công:** xác định ranh giới chuyển từ response headers sang dữ liệu tunnel; sau đó kiểm tra TLS và HTTP origin tách riêng.
6. **Nếu TRACE thành công:** kiểm tra `Content-Type`, nội dung được echo và `Max-Forwards`, không coi các trường bị loại bỏ là bằng chứng proxy không nhìn thấy chúng.
7. **Kiểm tra cache/redirect:** CONNECT/TRACE response không cacheable; `3xx` hoặc cache trung gian không phải kết quả nội dung nghiệp vụ.
8. **Kiểm tra quyền và bảo mật:** proxy target policy, proxy authentication, TRACE disabled policy, thông tin nhạy cảm trong header và log.
9. **Không thử lại vô hạn:** với CONNECT, retry có thể mở tunnel mới; với TRACE, retry không giúp khi method bị cấm và có thể gây tải chẩn đoán không cần thiết.
10. **Ghi kết luận theo tầng:** lỗi proxy setup, tunnel established nhưng TLS fail, origin HTTP fail, hay TRACE policy denied.

## 19. Bài tập tự kiểm tra

**Câu 1.** Client gửi `CONNECT docs.example.org:443` và nhận `200 Connection Established`. Có thể kết luận request `GET /guide` của origin cũng trả `200` chưa?

*Đáp án:* Chưa. CONNECT chỉ xác nhận tunnel được proxy thiết lập. Client còn phải hoàn tất giao thức bên trong tunnel, thường là TLS rồi HTTP tới origin.

**Câu 2.** Trong HTTP/1.1, request nào là dạng CONNECT thông thường đúng: `CONNECT /guide`, `CONNECT https://docs.example.org/guide` hay `CONNECT docs.example.org:443`?

*Đáp án:* `CONNECT docs.example.org:443`, theo authority-form request target gồm host và port.

**Câu 3.** Proxy phát `HTTP/1.1 200 Connection Established` cùng `Content-Length: 0`. Đây có phải cách viết response chuẩn để chỉ body rỗng?

*Đáp án:* Không. RFC 9110 cấm `Content-Length` và `Transfer-Encoding` trong `2xx` successful CONNECT response. Sau response headers là tunnel.

**Câu 4.** CONNECT nhận `407 Proxy Authentication Required`. Client nên kiểm tra loại thông tin xác thực nào?

*Đáp án:* Kiểm tra cơ chế **proxy authentication** qua `Proxy-Authenticate` và cấu hình `Proxy-Authorization`, không nhầm với `401`/`Authorization` của origin.

**Câu 5.** CONNECT trả `200` nhưng TLS handshake sau đó không thành công. Có thể nói status CONNECT là `500` không?

*Đáp án:* Không. Response CONNECT đã là `200`. Lỗi xảy ra ở giao thức bên trong tunnel, cần chẩn đoán TLS/kết nối riêng.

**Câu 6.** Một HTTP/2 CONNECT thông thường có `:method CONNECT`, `:authority docs.example.org:443`, đồng thời `:path /guide`. Có phù hợp không?

*Đáp án:* Không phù hợp với **regular CONNECT**. Request CONNECT thông thường dùng `:method` và `:authority`, phải bỏ `:scheme` và `:path`; các mở rộng chuyên biệt có quy tắc khác.

**Câu 7.** Có thể dùng HTTP TRACE để xem tất cả hop IP và thay thế traceroute không?

*Đáp án:* Không. TRACE phản chiếu thông điệp HTTP ở recipient cuối theo cơ chế application-level. Traceroute quan sát các hop mạng ở tầng IP.

**Câu 8.** Client gửi TRACE cùng bearer token và cookie để “xem server nhận đúng chưa”. Có phù hợp chuẩn và an toàn không?

*Đáp án:* Không. RFC 9110 yêu cầu client không tạo request content và không tạo header chứa dữ liệu nhạy cảm có thể bị echo trong TRACE. Dùng log/bộ công cụ chẩn đoán an toàn khác.

**Câu 9.** Client gửi TRACE với `Max-Forwards: 0` qua một proxy. Proxy có được forward request tới origin không?

*Đáp án:* Không. Intermediary nhận giá trị 0 phải xử lý như recipient cuối thay vì forward.

**Câu 10.** TRACE nhận `405 Method Not Allowed`. Có bắt buộc admin phải bật TRACE để API đạt chuẩn không?

*Đáp án:* Không. Server có thể từ chối TRACE theo policy. Response `405` phải có `Allow` theo quy tắc HTTP, nhưng không có yêu cầu mọi tài nguyên phải hỗ trợ TRACE.

**Câu 11.** TRACE là safe và idempotent. Có vì thế mà response TRACE cacheable không?

*Đáp án:* Không. RFC 9110 xác định response TRACE không cacheable. Tính safe/idempotent và caching là các thuộc tính khác nhau.

**Câu 12.** Trình duyệt không cho script gọi `fetch` với method CONNECT; có nghĩa browser không thể dùng proxy CONNECT khi vào website HTTPS?

*Đáp án:* Không. Browser có thể dùng CONNECT nội bộ tại tầng proxy/kết nối, nhưng JavaScript trang web không được tùy ý phát một request CONNECT.

**Câu 13.** Một tunnel CONNECT được tạo qua forward proxy. Proxy có tự động nhìn thấy nội dung JSON của POST được gửi bên trong kết nối HTTPS không?

*Đáp án:* Trong mô hình TLS end-to-end thông thường, proxy có thể thấy target authority của CONNECT nhưng không thể đọc path/body HTTPS được mã hóa nếu không có cơ chế TLS interception riêng. Tunnel không thay thế việc xác thực TLS ở client.

**Câu 14.** Một server có TRACE `200` nhưng bỏ `Authorization` và `Cookie` khỏi body echo. Có nên kết luận server phản hồi “sai” do không trả đủ header?

*Đáp án:* Không. Server hỗ trợ TRACE nên tránh phản chiếu trường nhạy cảm; client cũng không được gửi những dữ liệu ấy trong request TRACE từ đầu.

**Câu 15.** Khi GET qua proxy báo `404`, tại sao không nên kết luận CONNECT đã thất bại?

*Đáp án:* `404` có thể là response của origin cho request GET **sau khi** tunnel và TLS đã thành công. Cần đọc riêng CONNECT status, kết quả TLS và GET status.

## 20. Ghi nhớ để áp dụng

**CONNECT** dùng để **thiết lập đường hầm đến host:port qua proxy**. Trong HTTP/1.1, request target ở dạng authority-form; một response `2xx` thành công kết thúc phần HTTP response và bắt đầu dữ liệu tunnel, **không có `Content-Length` hoặc `Transfer-Encoding`**. Với HTTP/2–HTTP/3, CONNECT được mang trên stream phù hợp. CONNECT không tự cấp quyền mạng, không tự cung cấp TLS và không phải request GET nội dung bên trong tunnel.

**TRACE** dùng để **phản chiếu thông điệp request đã nhận ở một điểm HTTP**, thường trả `200 OK` với `Content-Type: message/http` nếu được cho phép. `Max-Forwards` giới hạn số lần intermediary chuyển tiếp TRACE/OPTIONS, nhưng không thay cho traceroute. Client **không được gửi body hoặc header nhạy cảm** trong TRACE; server thường vô hiệu hóa TRACE hoặc hạn chế nghiêm ngặt.

Khi chẩn đoán, hãy xác định **đúng phương thức, request target, bên trả response, status code, header và ranh giới giao thức**. Phân biệt lỗi proxy authentication (`407`), lỗi thiết lập tunnel, lỗi TLS sau CONNECT, lỗi origin HTTP và lỗi transport chưa có status. Hai phương thức đều **không cacheable**, và chúng không thay thế authentication, authorization, TLS hay hệ thống quan sát ứng dụng.

### Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics, mục 9.3.6 CONNECT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.6): mục đích CONNECT, authority target, tunnel, status thành công, framing và bảo mật.
- [RFC 9110 — HTTP Semantics, mục 9.3.8 TRACE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.8): loop-back, `message/http`, giới hạn request content và trường nhạy cảm.
- [RFC 9110 — mục 7.6.2 Max-Forwards](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.2): giới hạn chuyển tiếp TRACE và OPTIONS.
- [RFC 9110 — mục 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `403`, `405`, `407`, `501`, `502`, `504`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request-target forms và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): regular CONNECT, pseudo-headers và tunnel qua HTTP/2 stream.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): thông điệp HTTP và CONNECT trên QUIC streams.
- [Fetch Standard — forbidden methods](https://fetch.spec.whatwg.org/): giới hạn method CONNECT/TRACE/TRACK khi ứng dụng web gọi Fetch.
