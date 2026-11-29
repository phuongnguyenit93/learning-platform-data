# 100 Continue, 101 Switching Protocols và 103 Early Hints: nhận diện mục đích

Trong hành trình **HTTP request–response**, client không phải lúc nào cũng gửi hết dữ liệu rồi nhận ngay một response cuối cùng. Server đôi khi cần gửi **response thông tin (nhóm `1xx`)** trước khi quá trình trao đổi kết thúc. Ba mã `100 Continue`, `101 Switching Protocols` và `103 Early Hints` có mục đích khác nhau: điều phối **việc gửi request body**, **chuyển sang giao thức khác** hoặc **gợi ý tải tài nguyên sớm**.

Đây là phần chuyên sâu của chủ đề **Mã trạng thái** thuộc kiến thức nền tảng về giao tiếp HTTP client–server. Khi đọc các ví dụ, hãy luôn xác định **method, URL, request headers, response headers, body, phiên bản HTTP và trạng thái kết nối**: những yếu tố này quyết định ý nghĩa thực tế của cùng một thông điệp.

## 1. Response `1xx` là gì?

Mã trạng thái HTTP gồm ba chữ số; chữ số đầu tiên `1` đặt response vào nhóm **Informational**. Thông thường, một response `1xx` là **thông báo trung gian**: nó không tự khẳng định request đã thành công và không thay thế response cuối như `200 OK`, `201 Created`, `401 Unauthorized` hoặc `503 Service Unavailable`.

Ví dụ HTTP/1.1 có thể có dạng:

```http
HTTP/1.1 103 Early Hints
Link: </assets/site.css>; rel=preload; as=style

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html><html><head></head><body>Trang chủ</body></html>
```

Đây là **hai response header blocks liên tiếp** cho một request: `103` đến trước, `200` mang kết quả cuối cùng. Với `1xx`, phần sau dòng trống **không phải response body**; một số loại response cuối cũng không có body, nhưng với lý do khác. Trong HTTP/2 và HTTP/3, mã trạng thái được truyền bằng pseudo-header `:status` thay vì dòng chữ `HTTP/1.1 103 Early Hints`.

**Ngoại lệ quan trọng:** `101 Switching Protocols` cũng thuộc `1xx`, nhưng sau khi bắt tay nâng cấp thành công, kết nối **chuyển sang giao thức mới**; client không đợi một response HTTP `200` cho chính yêu cầu nâng cấp đó.

| Mã | Câu hỏi mà mã giải quyết | Ai làm gì tiếp? | Tình huống phổ biến |
|---|---|---|---|
| **`100 Continue`** | “Server có sẵn sàng để tôi gửi request body lớn không?” | Client có thể gửi tiếp body và sau đó chờ response cuối. | Upload với `Expect: 100-continue`. |
| **`101 Switching Protocols`** | “Server có chấp nhận đổi giao thức trên kết nối HTTP/1.1 này không?” | Hai bên bắt đầu nói bằng giao thức mới theo thỏa thuận. | HTTP/1.1 nâng cấp sang WebSocket. |
| **`103 Early Hints`** | “Có tài nguyên nào client có thể chuẩn bị tải ngay trước khi trang chính sẵn sàng không?” | Client có thể bắt đầu preload/preconnect, đồng thời chờ response cuối. | Tối ưu tải CSS, JavaScript, font hoặc kết nối. |

Không nên gộp ba mã thành “server đang xử lý”. `100` điều phối **chiều client → server**; `103` hỗ trợ **chiều server → client và các request tài nguyên tiếp theo**; `101` thay đổi **giao thức của kết nối**.

## 2. `100 Continue`: điều phối việc gửi request body

### Bài toán cần giải quyết

Giả sử client muốn gửi tệp 200 MiB. Nếu ngay từ request headers, server đã nhận thấy token không hợp lệ hoặc kích thước vượt giới hạn, việc truyền toàn bộ body có thể gây lãng phí băng thông và thời gian. HTTP cho phép client gửi headers trước với:

```http
Expect: 100-continue
```

Client thông báo rằng nó muốn biết liệu server có sẵn sàng nhận body hay không. Server có thể phản hồi `100 Continue` để client **tiếp tục gửi body**, hoặc phản hồi ngay bằng **một mã cuối** như `401`, `413` hay `417` khi phù hợp. `100` **không bảo đảm upload hay lưu tài nguyên sẽ thành công**: lỗi có thể xảy ra sau khi body được gửi.

### Luồng request–response

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST /uploads + headers (Expect: 100-continue)
    Note over C: Tạm chờ trước khi gửi body lớn
    S-->>C: 100 Continue
    C->>S: Request body (dữ liệu tệp)
    S-->>C: 201 Created (response cuối)
```

Một phiên trao đổi HTTP/1.1 có thể diễn ra như sau. **Bước 1 – gửi headers, chưa gửi body:**

```http
POST /uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 5242880
Expect: 100-continue

```

**Bước 2 – server chấp nhận việc gửi tiếp:**

```http
HTTP/1.1 100 Continue

```

**Bước 3 – client gửi tiếp 5 MiB request body**, đúng số byte đã khai báo; đây là phần nội dung của request còn đang chờ gửi, **không phải một request HTTP mới**.

**Bước 4 – server xử lý và trả kết quả cuối:**

```http
HTTP/1.1 201 Created
Location: /uploads/abc123
Content-Length: 0

```

`201 Created` cho biết tài nguyên đã được tạo. Hai response `100` và `201` có vai trò khác nhau; không được đánh dấu tác vụ thành công ngay khi chỉ mới thấy `100`.

### Nhánh server từ chối sớm

Sau khi xem headers, nếu kích thước được khai báo vượt giới hạn, server có thể trả thẳng:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Connection: close

{"title":"Upload vượt giới hạn","status":413}
```

Vì chưa nhận được `100`, client đang chờ có thể tránh gửi body lớn. Tuy nhiên đây **không phải cam kết tuyệt đối rằng client chưa gửi byte nào**: để tránh bị chờ vô hạn, client và thư viện HTTP có thể đặt thời gian chờ rồi tự bắt đầu truyền body. Server cũng có thể đã nhận một phần body khi phát hiện lỗi. Triển khai phải xử lý an toàn các trường hợp lệch thời điểm này.

Những điều cần nhớ về `100`:

- Phổ biến với request **có body**, đặc biệt `POST` hoặc `PUT` có dữ liệu lớn; `Expect: 100-continue` nằm trong **request headers**, không phải response headers.
- `100` chỉ nói “hãy tiếp tục gửi”, **không nói** request hợp lệ về mặt nghiệp vụ, người dùng có quyền ghi hay hệ thống đã lưu tệp.
- Nếu server gửi một **response cuối** thay vì `100`, client cần xử lý response đó; mã `417 Expectation Failed` có thể xuất hiện khi server không đáp ứng được kỳ vọng trong `Expect`.
- Không cần dùng `Expect` cho mọi request nhỏ: cơ chế chờ có thể làm tăng độ trễ. Nhiều HTTP client tự quyết định khi nào dùng cơ chế này.
- Không phải mọi công cụ đều hiển thị response trung gian; cần xem log ở mức HTTP hoặc chế độ verbose khi muốn kiểm chứng.

## 3. `101 Switching Protocols`: xác nhận nâng cấp kết nối

### Bài toán cần giải quyết

HTTP/1.1 cho phép client đề nghị server **nâng cấp giao thức trên kết nối đang sử dụng** bằng các header như `Upgrade` và `Connection`. Nếu server chấp thuận, nó trả `101 Switching Protocols`; sau phần headers của response này, hai bên chuyển sang trao đổi theo **quy tắc của giao thức được chọn**.

Ví dụ kinh điển là **WebSocket**: browser khởi đầu một HTTP/1.1 handshake, rồi hai phía trao đổi các frame WebSocket liên tục trên cùng kết nối. Điều này phù hợp cho chat, cập nhật trạng thái thời gian thực hoặc ứng dụng tương tác hai chiều.

### Ví dụ bắt tay WebSocket qua HTTP/1.1

Client gửi:

```http
GET /chat HTTP/1.1
Host: chat.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

```

Server chấp thuận bằng response:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

```

`Upgrade: websocket` xác định giao thức đích. `Connection: Upgrade` đánh dấu việc nâng cấp trên **kết nối HTTP/1.1 hiện tại**; đây là header theo từng hop, không phải chỉ dẫn được truyền nguyên trạng qua mọi proxy. Cặp `Sec-WebSocket-Key` và `Sec-WebSocket-Accept` là một phần kiểm tra handshake WebSocket, giúp xác nhận server đang thực hiện đúng quy trình bắt tay; ví dụ trên dùng cặp giá trị minh họa chuẩn của WebSocket.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HTTP/1.1 GET /chat + Upgrade: websocket
    S-->>C: 101 Switching Protocols
    Note over C,S: Kết thúc pha bắt tay HTTP/1.1
    C->>S: WebSocket frame
    S-->>C: WebSocket frame
    C-->>S: Các frame tiếp theo
```

Sau dòng trống của response `101`, dữ liệu tiếp theo là **frame của WebSocket**, không phải body HTTP JSON và cũng không phải `HTTP/1.1 200 OK` chờ đến sau. Mã `101` chứng minh **việc nâng cấp giao thức** đã thành công; nó **không** có nghĩa mọi thông điệp chat tiếp theo đều gửi hoặc xử lý thành công.

### `101` khác `100`, `103`, redirect và TLS ở đâu?

- `100` và `103` thường đi trước **một response HTTP cuối**. Sau `101` nâng cấp thành công, **cách giao tiếp đã thay đổi**, nên không còn một response HTTP cuối bổ sung cho chính handshake đó.
- Redirect `301`/`302`/`307`/`308` hướng client đến một URL khác; `101` là **đổi giao thức trên kết nối**, không phải chỉ dẫn đổi URL.
- `426 Upgrade Required` là phản hồi server muốn client sử dụng giao thức khác, **không có nghĩa** giao thức đã được đổi. `101` mới xác nhận việc nâng cấp theo cơ chế HTTP/1.1.
- Việc thương lượng **HTTP/2 bằng TLS ALPN** diễn ra trong quá trình thiết lập TLS, không dùng `101` của HTTP/1.1. WebSocket qua HTTP/2 hoặc HTTP/3 có cơ chế **extended CONNECT** tương ứng, không dùng kiểu `Connection: Upgrade` / `101` như ví dụ HTTP/1.1.
- `101` không phải trạng thái thường dùng cho **Server-Sent Events (SSE)**: SSE thường giữ giao tiếp HTTP và trả response cuối `200 OK` với `Content-Type: text/event-stream`.

Một server không hỗ trợ nâng cấp có thể tiếp tục phản hồi HTTP thông thường hoặc từ chối theo ngữ nghĩa request. Vì vậy, ứng dụng không nên tùy tiện diễn giải việc **thiếu `101`** là một lỗi mạng.

## 4. `103 Early Hints`: gợi ý tài nguyên trước response cuối

### Bài toán cần giải quyết

Khi server cần thời gian tạo HTML động, client có thể chưa biết trang sẽ dùng CSS, JavaScript hoặc tài nguyên quan trọng nào. Nếu chỉ đợi HTML hoàn tất rồi mới phát hiện các tài nguyên ấy, quá trình tải trang có thể chậm hơn. `103 Early Hints` cho phép server gửi **gợi ý sớm**, thường là các header `Link`, trong khi vẫn tiếp tục chuẩn bị response cuối.

Client (chẳng hạn browser) **có thể** dựa trên gợi ý để bắt đầu preload tài nguyên hoặc preconnect đến một origin. `103` không chứa HTML của trang, không xác nhận nội dung cuối sẽ là `200`, và không bắt buộc browser phải thực hiện mọi gợi ý.

### Ví dụ gửi gợi ý trước khi có HTML

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server trang chính
    participant A as Server tài nguyên
    B->>S: GET /dashboard
    S-->>B: 103 Early Hints (Link: preload CSS/JS)
    par Có thể tải tài nguyên sớm
        B->>A: GET /assets/site.css
        A-->>B: 200 OK (CSS)
    and Server vẫn tạo trang
        Note over S: Render HTML
    end
    S-->>B: 200 OK (HTML cuối)
```

Ví dụ các thông điệp trên kết nối tới server trang chính:

```http
GET /dashboard HTTP/1.1
Host: www.example.test
Accept: text/html

```

```http
HTTP/1.1 103 Early Hints
Link: </assets/site.css>; rel=preload; as=style
Link: </assets/app.js>; rel=preload; as=script

```

Sau khi hoàn tất dựng trang, server mới trả response cuối:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: private, no-store

<!doctype html>
<html lang="vi">
  <head>
    <link rel="stylesheet" href="/assets/site.css">
    <script src="/assets/app.js" defer></script>
  </head>
  <body>Trang điều khiển</body>
</html>
```

Trong ví dụ này, **hai header `Link` ở response `103`** giúp browser biết trước tài nguyên quan trọng; response `200` vẫn quyết định tài liệu HTML cuối cùng. Có thể có **nhiều** response thông tin trước response cuối. Đường dẫn `/assets/...` ở đây là URL của tài nguyên phụ, không phải URL redirect của trang `/dashboard`.

### `103` có giới hạn gì?

1. **Chỉ là gợi ý:** browser, proxy hoặc CDN có thể không hỗ trợ hoặc không chuyển tiếp `103`, hoặc browser có thể không khởi tạo preload. Khi đó request vẫn phải hoạt động đúng dựa trên response cuối.
2. **Không cam kết trạng thái cuối:** server có thể phát `103`, rồi sau đó trả `200`, `302`, `404` hoặc một mã cuối khác. Gợi ý sớm đôi khi dẫn đến tải tài nguyên không còn cần thiết.
3. **Không phải server push:** `103` gửi metadata cho client quyết định có tạo các request tiếp theo; server **không chủ động gửi luôn CSS/JS như body của response `103`**.
4. **Cần gợi ý đúng biến thể:** nếu HTML thay đổi theo `Accept-Language`, đăng nhập hoặc các header chọn biểu diễn (*content negotiation*), server nên tránh phát gợi ý nhầm tài nguyên hoặc làm lộ thông tin cá nhân trước khi kiểm tra quyền.
5. **Không thay thế cache:** `Cache-Control`, `ETag`, `Vary` và trạng thái cuối như `200` hoặc `304` vẫn chi phối cách lưu và tái sử dụng biểu diễn; đừng dùng `103` để xác nhận bản cache còn hợp lệ.

`Link` ở `103` có thể kết hợp các quan hệ như `preload` hoặc `preconnect`; hiệu quả phụ thuộc cách browser hỗ trợ, loại tài nguyên, quyền truy cập và chính sách bảo mật. Chỉ nên gợi ý những tài nguyên thực sự quan trọng để tránh tiêu hao băng thông không cần thiết.

## 5. Đối chiếu ba mã theo vị trí trong luồng HTTP

| Tiêu chí | `100 Continue` | `101 Switching Protocols` | `103 Early Hints` |
|---|---|---|---|
| **Mục tiêu chính** | Cho phép tiếp tục gửi request body | Chấp thuận chuyển giao thức | Cung cấp thông tin tối ưu tải sớm |
| **Tác nhân thường khởi phát** | Client gửi `Expect: 100-continue` | Client đề nghị bằng `Upgrade` | Server chủ động gửi hint khi chuẩn bị kết quả |
| **Thời điểm** | Sau request headers, trước/đang khi gửi body | Sau đề nghị nâng cấp, trước khi dùng giao thức mới | Sau request, trước response cuối |
| **Header tiêu biểu** | Request: `Expect` | Request/response: `Upgrade`, `Connection`; WebSocket có `Sec-WebSocket-*` | Response: `Link` |
| **Có response body không?** | Không | Không có body HTTP cho `101` | Không |
| **Bước client thường làm tiếp** | Gửi phần body còn lại | Gửi/nhận dữ liệu theo giao thức mới | Có thể preload, tiếp tục chờ response cuối |
| **Có tiếp một response cuối dạng HTTP không?** | Thông thường có | **Không**, sau khi nâng cấp thành công | Có |
| **Có phải báo thành công nghiệp vụ?** | Không | Không | Không |

### Nhận biết nhanh trên trace

```text
Trường hợp A — gửi tệp lớn
Client: POST headers + Expect: 100-continue
Server: 100 Continue
Client: request body
Server: 201 Created

Trường hợp B — chat WebSocket trên HTTP/1.1
Client: GET + Connection: Upgrade + Upgrade: websocket
Server: 101 Switching Protocols
Hai phía: trao đổi WebSocket frames

Trường hợp C — tải trang có tối ưu preload
Client: GET /dashboard
Server: 103 Early Hints + Link: preload
Client: có thể gửi request lấy CSS/JS ngay
Server: 200 OK + HTML
```

Chỉ nhìn chữ **Continue**, **Switching** hay **Hints** đã giúp nhận diện sơ bộ; để kết luận đúng hãy kiểm tra thêm các header và response cuối (nếu có).

## 6. Quan sát trong công cụ và code client

### Dùng `curl` để quan sát response thông tin

`curl -v` hiển thị chi tiết gửi/nhận header. Các lệnh dưới đây dùng **địa chỉ minh họa**: cần thay bằng server thực sự hỗ trợ hành vi muốn kiểm tra.

```bash
# Upload với đề nghị chờ 100 Continue; tạo sẵn payload.bin trước khi chạy.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @payload.bin \
  https://files.example.test/uploads

# Xem một trang có thể gửi 103 trước response cuối nếu server hỗ trợ.
curl --http1.1 -v https://www.example.test/dashboard
```

Nếu server gửi `100`, đầu ra verbose thường cho thấy một chuỗi kiểu `HTTP/1.1 100 Continue`, tiếp theo là việc upload body rồi đến `HTTP/1.1 201 Created` hoặc kết quả cuối khác. Nếu server có hỗ trợ `103`, bạn có thể thấy `HTTP/1.1 103 Early Hints` cùng `Link` trước status cuối. **Không nên mong mọi endpoint đều trả `100` hoặc `103`**; việc không thấy mã trung gian có thể hoàn toàn bình thường.

Với **WebSocket**, nên dùng API WebSocket của trình duyệt hoặc một WebSocket client chuyên dụng để thực hiện và quan sát handshake chuẩn. Trong DevTools, xem tab **Network → WS** (hoặc bộ lọc WebSocket) để kiểm tra `101` và các frame sau đó. `curl` thông thường có thể xem các header HTTP/1.1 nhưng không thay thế một client hiểu frame WebSocket.

### HTTP/2 và HTTP/3: đừng đi tìm status line HTTP/1.1

Trong HTTP/2 và HTTP/3, các response thông tin có thể được biểu diễn bằng các header block với pseudo-header `:status` (ví dụ `:status: 103`), và response cuối có header block riêng. Không có reason phrase `Early Hints` hoặc chuỗi status line dạng văn bản được truyền trực tiếp trong các giao thức này.

Riêng `101` gắn với cơ chế **HTTP/1.1 Upgrade**. Khi dùng WebSocket qua HTTP/2 hoặc HTTP/3, cần đọc cơ chế **extended CONNECT** thay vì mong server trả `101`; giao thức hiện hành và cách thiết lập kết nối là một phần của bài toán, không chỉ có mã trạng thái.

### Vì sao API ứng dụng có thể chỉ nhìn thấy trạng thái cuối?

Nhiều thư viện HTTP xử lý `100`/`103` **ở tầng giao thức** rồi trả về cho code ứng dụng response cuối cùng. Chẳng hạn, code kiểu:

```js
const response = await fetch('/dashboard');
console.log(response.status); // Thường là status cuối (ví dụ 200), không phải 103.
```

Không thể dựa vào `response.status` của `fetch` để chứng minh server chưa từng gửi `103`. Tương tự, quá trình `100-continue` thường do HTTP client xử lý trước khi hàm gọi trả kết quả. Với WebSocket, `new WebSocket('wss://...')` dùng quy trình bắt tay riêng; ứng dụng làm việc qua các sự kiện `open`, `message`, `error`, `close` thay vì đọc response JSON từ `101`.

Nếu gặp **lỗi DNS, TCP, TLS, timeout hoặc kết nối bị reset trước khi nhận HTTP response**, có thể **không có status code HTTP nào**. Không quy các lỗi truyền tải đó thành `100`, `101`, `103` hoặc `500` khi chưa có response thực tế.

## 7. Các nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Thấy `100` nghĩa là upload thành công.” | `100` chỉ cho phép tiếp tục gửi body; chờ trạng thái cuối để biết kết quả. |
| “Đã đặt `Expect` thì server luôn trả `100`.” | Server có thể trả mã lỗi cuối hoặc client có thể gửi body sau thời gian chờ. |
| “`101` là redirect sang URL WebSocket mới.” | `101` xác nhận **chuyển giao thức trên kết nối** sau handshake HTTP/1.1. |
| “Đã nhận `101` thì đọc response body HTTP chứa tin nhắn.” | Sau `101` thành công, dữ liệu tiếp theo tuân theo **giao thức mới**, ví dụ frame WebSocket. |
| “WebSocket qua HTTP/2 cũng trả `101`.” | WebSocket qua HTTP/2/3 dùng cơ chế extended CONNECT, không dùng `101` của HTTP/1.1. |
| “`103` là trạng thái cuối của request.” | `103` là gợi ý sớm; phải tiếp tục xử lý response cuối như `200` hoặc `404`. |
| “`103` luôn làm trang nhanh hơn.” | Client có thể bỏ qua gợi ý hoặc tải dư tài nguyên; cần đo lường bằng dữ liệu thực tế. |
| “`103` tự gửi CSS/JS cho browser.” | `103` chỉ gửi **hints**; client mới là bên quyết định có khởi tạo request tài nguyên. |

## 8. Tình huống tự kiểm tra

**Tình huống 1:** Một API upload nhận `Expect: 100-continue`, trả `100 Continue`, rồi khi đọc dữ liệu phát hiện nội dung sai định dạng và trả `422 Unprocessable Content`. Upload đã thành công chưa?

**Giải thích:** Chưa. `100` là tín hiệu điều phối, còn `422` mới là trạng thái cuối cho biết server không xử lý được nội dung đã nhận.

**Tình huống 2:** Client dùng WebSocket qua HTTP/1.1, nhận `101 Switching Protocols`, sau đó thấy các byte không thể parse thành JSON response HTTP. Có phải server lỗi định dạng HTTP?

**Giải thích:** Không nhất thiết. Sau handshake thành công, byte trên kết nối là **frame WebSocket**, cần giải mã theo giao thức WebSocket.

**Tình huống 3:** Browser nhận `103 Early Hints` chứa `Link` preload CSS, nhưng response cuối là `302 Found`. Browser nhất định phải dùng CSS đã tải chưa?

**Giải thích:** Không. `103` không ràng buộc kết quả cuối; việc preload có thể không được dùng nếu trang chuyển hướng hoặc client quyết định bỏ qua gợi ý.

**Tình huống 4:** Log backend chỉ hiện `200 OK` nhưng trace ở reverse proxy có thêm `103 Early Hints`. Có mâu thuẫn không?

**Giải thích:** Không. `103` có thể được phát ở tầng proxy/giao thức để tối ưu thời gian, trong khi code backend hoặc thư viện HTTP chỉ log response cuối.

## 9. Tóm tắt cách chọn đúng ý nghĩa

Khi đọc một HTTP trace có `1xx`, hãy hỏi theo thứ tự:

1. **Trước đó client gửi gì?** `Expect: 100-continue` gợi đến **`100`**; `Upgrade: websocket` gợi đến **`101`**; request tải trang trong khi server còn dựng HTML có thể đi kèm **`103`**.
2. **Header của response chứa gì?** `101` gắn với `Upgrade` và handshake giao thức; `103` thường có `Link`; `100` không cần body hay chỉ dẫn chuyển trang.
3. **Điều gì diễn ra ngay sau đó?** `100` → gửi tiếp body; `101` → trao đổi dữ liệu bằng giao thức mới; `103` → có thể preload và vẫn chờ response cuối.
4. **Đâu là kết quả cuối?** `100`/`103` chưa quyết định nghiệp vụ thành công hay thất bại. `101` chốt pha nâng cấp HTTP/1.1, còn kết quả trao đổi tiếp theo thuộc giao thức đã nâng cấp.

Hiểu đúng ba mã này giúp tránh nhầm lẫn giữa **chấp thuận gửi dữ liệu**, **thay đổi giao thức** và **tối ưu chuẩn bị tài nguyên** — ba hành vi có tác động khác nhau đến method, header, body, phiên bản HTTP, kết nối và cách lập trình client–server.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: Informational 1xx](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.2) và [Expect](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.1.1): ý nghĩa `100`, `101`, `103` và cơ chế `100-continue`.
- [RFC 8297 — An HTTP Status Code for Indicating Hints](https://www.rfc-editor.org/rfc/rfc8297.html): mã `103 Early Hints`, header `Link` và hạn chế sử dụng.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): bắt tay WebSocket qua HTTP/1.1 và khung thông điệp WebSocket.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html) và [RFC 9220 — Bootstrapping WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): WebSocket qua extended CONNECT.
