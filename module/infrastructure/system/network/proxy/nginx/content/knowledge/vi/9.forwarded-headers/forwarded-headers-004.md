# Phân biệt X-Forwarded-For, X-Real-IP, X-Forwarded-Proto và Forwarded

## 1. Vấn đề: backend không còn nhìn thấy client trực tiếp

Khi ứng dụng nằm sau Nginx, kết nối TCP đến backend thường được tạo bởi **Nginx**, không phải trình duyệt. Vì vậy nếu backend chỉ đọc địa chỉ peer của socket, nó nhìn thấy IP của Nginx. Tương tự, Nginx có thể nhận HTTP từ một load balancer đã kết thúc HTTPS, dù trình duyệt ban đầu sử dụng HTTPS.

Các **forwarded headers** giúp truyền thông tin về các chặng trước đó qua HTTP request:

- `X-Forwarded-For`: các địa chỉ liên quan tới client và các proxy đã đi qua.
- `X-Real-IP`: một địa chỉ IP đại diện cho client theo quy ước của hệ thống.
- `X-Forwarded-Proto`: scheme mà client đã dùng tại một chặng trước, thường `http` hoặc `https`.
- `Forwarded`: header chuẩn hóa bởi **RFC 7239**, có các tham số `for`, `by`, `proto` và `host`.

**Không header nào tự chứng minh danh tính client.** Chúng là dữ liệu HTTP có thể bị giả mạo nếu nhận từ nguồn không đáng tin cậy. Muốn dùng chúng cho rate limiting, access control, redirect HTTPS, log hoặc quyết định bảo mật, phải thiết lập rõ **proxy nào được tin cậy**, **proxy nào có quyền ghi đè** và **ứng dụng sẽ đọc trường nào**.

Bài học thuộc chương **Header và IP gốc** của module **NETWORK_PROXY_NGINX**, trong bối cảnh Nginx làm web server/reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu

Sau bài này, người học có thể:

1. Đọc đúng ý nghĩa và cú pháp của bốn header.
2. Vẽ chuỗi client → proxy → Nginx → backend và xác định IP peer ở từng chặng.
3. Phân biệt `$remote_addr`, `$realip_remote_addr`, `$http_x_forwarded_for` và `$proxy_add_x_forwarded_for`.
4. Thiết kế cấu hình `set_real_ip_from`, `real_ip_header`, `real_ip_recursive` an toàn.
5. Xử lý trường hợp TLS kết thúc ở load balancer nhưng Nginx nhận HTTP.
6. Kiểm tra thông tin tới backend và phát hiện spoofing/nhầm IP trong log, rate limit hoặc redirect.

## 2. Đường đi của request và nguồn của địa chỉ IP

Ví dụ một hệ thống có hai proxy trước ứng dụng:

```mermaid
flowchart LR
    C["Client<br/>198.51.100.24"]
    CDN["CDN / edge proxy<br/>203.0.113.9"]
    LB["Load balancer<br/>10.0.0.10"]
    N["Nginx reverse proxy<br/>10.0.0.20"]
    A["Application backend<br/>10.0.0.30"]
    C -->|"HTTPS"| CDN
    CDN -->|"HTTP hoặc HTTPS"| LB
    LB -->|"HTTP"| N
    N -->|"HTTP"| A
```

Các IP trên là địa chỉ ví dụ; `198.51.100.0/24` và `203.0.113.0/24` được dành cho tài liệu, `10.0.0.0/8` minh họa mạng riêng.

Mỗi thành phần nhìn thấy **địa chỉ IP của peer trực tiếp** ở kết nối TCP:

| Nơi quan sát | Peer của socket có thể là | Có trực tiếp biết IP client không? |
| --- | --- | --- |
| CDN | `198.51.100.24` | Có, nếu CDN nhận kết nối trực tiếp |
| Load balancer | `203.0.113.9` | Không; muốn biết client cần metadata từ CDN |
| Nginx | `10.0.0.10` | Không; chỉ thấy load balancer |
| Backend | `10.0.0.20` | Không; chỉ thấy Nginx |

Metadata được truyền qua header có thể bổ sung thông tin, nhưng **địa chỉ peer thật của socket** và **địa chỉ được khai báo trong HTTP header** là hai loại bằng chứng khác nhau.

Ví dụ nếu load balancer là peer trực tiếp của Nginx, trước khi áp dụng Real IP, `$remote_addr` của Nginx thường là `10.0.0.10`. Một `X-Forwarded-For: 198.51.100.24` không tự làm `$remote_addr` đổi thành `198.51.100.24`; cần cấu hình module Real IP và kiểm tra nguồn gửi header.

## 3. Bảng so sánh bốn header

| Header | Nội dung tiêu biểu | Mục đích | Điểm cần cảnh giác |
| --- | --- | --- | --- |
| `X-Forwarded-For` | `198.51.100.24, 203.0.113.9` | Biểu diễn chuỗi IP theo các proxy đã đi qua | Không có chữ ký xác thực; phần đầu chuỗi có thể do client tự chèn |
| `X-Real-IP` | `198.51.100.24` | Truyền một IP client đại diện | Không ghi lịch sử proxy; ý nghĩa phụ thuộc quy ước triển khai |
| `X-Forwarded-Proto` | `https` | Thông báo scheme gốc để backend tạo URL/redirect đúng | Dễ sai khi nhiều lớp TLS termination; client có thể tự gửi giả |
| `Forwarded` | `for=198.51.100.24;proto=https;host=app.example.test` | Cú pháp chuẩn RFC 7239 cho metadata của proxy | Có cú pháp riêng, đặc biệt với IPv6; vẫn phải xác lập trust |

Ba header bắt đầu bằng `X-` phổ biến trong thực tế nhưng không tạo thành một chuẩn xác thực danh tính. `Forwarded` chuẩn hóa cách **biểu diễn** metadata qua nhiều proxy; chuẩn hóa **không đồng nghĩa đáng tin cậy**.

### Không đồng nhất “IP gốc” với “người dùng”

Một IP có thể đại diện cho NAT của công ty, nhà mạng hoặc một nhóm thiết bị. Địa chỉ IPv6 có thể thay đổi. CDN có thể che địa chỉ TCP của client trước các thành phần phía sau. Vì vậy IP có ích cho log và một số chính sách giới hạn lưu lượng, nhưng không thay thế authentication, session và authorization.

## 4. `X-Forwarded-For`: danh sách địa chỉ qua nhiều hop

Trong mô hình thường gặp, proxy thêm IP của peer mà nó vừa nhận request vào phía **bên phải** danh sách `X-Forwarded-For`:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.9
```

Cách đọc theo một chuỗi **được quản lý đúng**:

- Phần tử đầu tiên có thể là IP client ban đầu.
- Các phần tử tiếp theo thể hiện các chặng proxy đã được thêm.
- IP cuối là địa chỉ mới được một proxy ở sau thêm vào; proxy cuối cùng đang gửi request không nhất thiết có mặt trong danh sách, vì backend có thể biết IP đó từ socket.

**Đây là một quy ước chuỗi dữ liệu, không phải thuật toán xác thực.** Không thể mặc định địa chỉ ngoài cùng bên trái luôn là client thật. Ví dụ client tự gửi header trước khi vào proxy:

```http
X-Forwarded-For: 192.0.2.99
```

Nếu proxy chỉ nối thêm IP client thực `198.51.100.24`, header phía sau có thể thành:

```http
X-Forwarded-For: 192.0.2.99, 198.51.100.24
```

`192.0.2.99` do client tự khai báo, còn `198.51.100.24` là peer mà proxy quan sát. Một backend “lấy IP đầu tiên của `X-Forwarded-For`” sẽ **nhận nhầm IP giả mạo**.

### Quy tắc tin cậy thực tế

Muốn xác định một địa chỉ client để phục vụ log/rate limit:

1. Biết **peer trực tiếp** của mình có phải proxy tin cậy không.
2. Biết proxy đó **ghi đè hay nối tiếp** các header nhận từ Internet.
3. Nếu có nhiều proxy tin cậy, kiểm tra chuỗi theo danh sách hop được phép tin cậy.
4. Không chấp nhận một giá trị do client tự khai làm danh tính chỉ vì nó nằm ở đầu danh sách.

Khi có thể, tại **biên Internet đầu tiên**, hãy **xóa hoặc ghi đè** các header forwarding mà client đưa đến rồi tạo metadata mới từ kết nối thực sự. Đây thường là cách rõ ràng nhất để tránh giữ lại phần chuỗi không có nguồn gốc đáng tin cậy.

## 5. `X-Real-IP`: một địa chỉ thay vì cả chuỗi

`X-Real-IP` thường chứa đúng **một IP**:

```http
X-Real-IP: 198.51.100.24
```

Một reverse proxy có thể gán:

```nginx
proxy_set_header X-Real-IP $remote_addr;
```

Ý định là nói với backend: “địa chỉ client mà Nginx đang công nhận là `$remote_addr`”. Khác `X-Forwarded-For`, header này **không thể hiện đầy đủ hành trình nhiều hop**.

Tuy nhiên:

- `X-Real-IP` không có một thuật toán chọn client thống nhất áp dụng cho mọi sản phẩm.
- Nginx không mặc định coi `X-Real-IP` do client gửi là đáng tin; module Real IP phải được cấu hình để thay đổi `$remote_addr`.
- Nếu `$remote_addr` vẫn là IP load balancer, gán `X-Real-IP $remote_addr` sẽ gửi IP **load balancer** đến backend.
- Nếu đã thiết lập Real IP đúng và `$remote_addr` được thay thành IP client đã xác minh, cùng dòng cấu hình đó có thể gửi IP client hiệu lực.

Vì thế `X-Real-IP` có ích như một **giao ước đơn giản giữa Nginx và backend**, nhưng không tự giải quyết bài toán trust.

## 6. `X-Forwarded-Proto`: scheme phía ngoài và TLS termination

`X-Forwarded-Proto` thường mang một giá trị:

```http
X-Forwarded-Proto: https
```

Nó cho backend biết một chặng proxy đã quan sát scheme `https` ở phía client. Backend có thể dựa vào đó để xây dựng absolute URL, redirect, callback OAuth hoặc quyết định logic liên quan đến HTTPS **nếu nguồn header được tin cậy**.

### Trường hợp A — Nginx trực tiếp kết thúc HTTPS

```mermaid
flowchart LR
    C["Browser"] -->|"HTTPS"| N["Nginx TLS endpoint"]
    N -->|"HTTP"| B["Backend"]
```

Ở Nginx:

```nginx
proxy_set_header X-Forwarded-Proto $scheme;
```

Nếu client thực sự kết nối Nginx bằng HTTPS, `$scheme` là `https`. Nginx tự quan sát chặng này, nên có thể tạo thông tin scheme cho backend.

### Trường hợp B — Load balancer kết thúc HTTPS trước Nginx

```mermaid
flowchart LR
    C["Browser"] -->|"HTTPS"| LB["Trusted load balancer<br/>TLS termination"]
    LB -->|"HTTP"| N["Nginx"]
    N -->|"HTTP"| B["Backend"]
```

Trong trường hợp này, ở Nginx, `$scheme` thường là **`http`** vì kết nối trực tiếp từ load balancer đến Nginx là HTTP. Nếu Nginx gửi:

```nginx
proxy_set_header X-Forwarded-Proto $scheme;
```

backend sẽ thấy `http`, **không phải HTTPS ban đầu**. Hệ quả có thể là redirect lặp HTTP ↔ HTTPS, URL tuyệt đối bị tạo sai, callback OAuth sai scheme hoặc cookie có cấu hình không như dự kiến.

Nếu load balancer được tin cậy **ghi đè header theo kết nối client đã quan sát**, Nginx có thể chuyển tiếp giá trị đó:

```nginx
# Chỉ dùng khi ingress bị giới hạn vào proxy tin cậy
# và proxy đã ghi đè + xác thực giá trị header.
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
```

**Không áp dụng dòng trên cho một Nginx public mà client bất kỳ có thể truy cập trực tiếp.** Client cũng có thể tự gửi `X-Forwarded-Proto: https` trên kết nối HTTP. Phải kiểm soát tầng ingress và chỉ chấp nhận các giá trị hợp lệ (thường `http`/`https`) từ proxy mà bạn tin.

### `X-Forwarded-Proto` khác `X-Forwarded-Port`

Một số hệ thống còn dùng `X-Forwarded-Port` hoặc `X-Forwarded-Host` để tái dựng URL gốc. Đó là các header riêng, không được tự suy ra từ `X-Forwarded-Proto`. Ví dụ HTTPS không nhất thiết dùng cổng 443 ở bên ngoài. Khi backend tạo URL tuyệt đối, cấu hình hostname, port và scheme phải thống nhất.

## 7. `Forwarded` theo RFC 7239: gom nhiều metadata có cú pháp chuẩn

`Forwarded` là header được mô tả trong **RFC 7239**, nhằm cung cấp một biểu diễn nhất quán hơn cho thông tin đi qua proxy.

Ví dụ một phần tử:

```http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test
```

Bốn tham số được định nghĩa:

| Tham số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `for` | Node đã kết nối đến proxy ghi phần tử này | `for=198.51.100.24` |
| `by` | Giao diện phía nhận request của proxy | `by=203.0.113.9` |
| `proto` | Scheme giao thức được quan sát | `proto=https` |
| `host` | Host request mà proxy nhận được | `host=app.example.test` |

Không bắt buộc mọi phần tử phải có đủ bốn tham số. Các cặp tham số của **một phần tử** ngăn bằng dấu `;`. Nhiều phần tử do nhiều proxy đóng góp ngăn bằng dấu **phẩy**.

```http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test,
           for=203.0.113.9;proto=http
```

Đây là ví dụ trình bày hai phần tử; trong HTTP thực tế, header có thể được biểu diễn trên cùng một dòng hoặc nhiều field theo quy tắc HTTP tương ứng.

### IPv6 phải xử lý khác IPv4

Theo cú pháp RFC 7239, ký tự `:` và `[`/`]` không hợp lệ trong một `token` đơn giản. Địa chỉ IPv6 cần **quoted-string**, ví dụ:

```http
Forwarded: for="[2001:db8:cafe::17]";proto=https
Forwarded: for="[2001:db8:cafe::17]:4711";proto=https
```

Giá trị `for` cũng có thể biểu diễn nút ẩn danh/bị che tên, ví dụ `for=_hidden` hoặc `for=unknown` tùy quy ước của RFC. Không nên tự viết parser bằng cách `split(":")` hoặc `split(",")` đơn giản, vì sẽ sai với IPv6, quoted-string, escape và chuỗi nhiều hop.

**Giới hạn quan trọng của Nginx:** module `ngx_http_realip_module` nhận tên header chứa giá trị địa chỉ IP theo định dạng module hỗ trợ (thường `X-Forwarded-For` hoặc `X-Real-IP`), hoặc dùng `proxy_protocol`. Nó **không tự giải mã các tham số `for=...;proto=...` của RFC 7239** để thay `$remote_addr`. Đừng đặt `real_ip_header Forwarded;` và kỳ vọng module tự phân tích toàn bộ header chuẩn.

Nginx cũng **không mặc nhiên tự phát sinh một header `Forwarded` chuẩn đầy đủ** cho mỗi `proxy_pass`. Nếu ứng dụng cần RFC 7239, phải thiết kế rõ tầng nào tạo header, cách trích xuất và chuẩn hóa giá trị, cách quote IPv6/escaping và trust giữa các proxy. Có thể dùng một gateway/module chuyên biệt đáp ứng đúng RFC khi hạ tầng đa dạng.

## 8. Các biến Nginx dễ bị nhầm

Nginx có các biến giúp quan sát kết nối trực tiếp, header đến và thông tin sau khi áp dụng Real IP.

| Biến | Ý nghĩa | Nguồn dữ liệu |
| --- | --- | --- |
| `$remote_addr` | Địa chỉ client mà Nginx đang dùng ở request hiện tại | Mặc định là TCP peer; có thể được module Real IP thay đổi |
| `$realip_remote_addr` | Địa chỉ peer ban đầu **trước khi Real IP thay thế** | Có ý nghĩa khi module Real IP thực hiện thay đổi |
| `$http_x_forwarded_for` | Nội dung header `X-Forwarded-For` nhận được | Header thô; có thể do client/proxy gửi |
| `$http_x_real_ip` | Nội dung header `X-Real-IP` nhận được | Header thô; không phải mặc định đáng tin |
| `$http_x_forwarded_proto` | Nội dung header `X-Forwarded-Proto` nhận được | Header thô; có thể bị giả |
| `$http_forwarded` | Nội dung header `Forwarded` nhận được | Header thô dạng RFC 7239, chưa xác thực |
| `$proxy_add_x_forwarded_for` | `X-Forwarded-For` nhận được, cộng `$remote_addr` vào cuối; nếu thiếu header thì chỉ `$remote_addr` | Biến do proxy module tạo từ header hiện tại và địa chỉ Nginx dùng |
| `$scheme` | Scheme của kết nối client → **Nginx** | Thường `http` hoặc `https` tại Nginx |
| `$host` | Tên host Nginx đã xác định cho request | Từ request/Host hoặc server name theo quy tắc Nginx |

### Điều gì xảy ra với `$proxy_add_x_forwarded_for`?

Nếu request vào Nginx có:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.9
```

và `$remote_addr = 10.0.0.10`, biến `$proxy_add_x_forwarded_for` có giá trị:

```text
198.51.100.24, 203.0.113.9, 10.0.0.10
```

Đây là hành vi **nối chuỗi**, không phải “phân tích và xác thực IP gốc”.

Nếu Real IP đã thay `$remote_addr` thành `198.51.100.24`, biến có thể thành:

```text
198.51.100.24, 203.0.113.9, 198.51.100.24
```

Địa chỉ client bị lặp lại, vì biến nối **`$remote_addr` hiện tại** chứ không nhất thiết nối IP TCP peer ban đầu. Đó là lý do phải hiểu cách cấu hình Real IP trước khi dùng `$proxy_add_x_forwarded_for` làm chuỗi kiểm toán.

**Nhớ hai khác biệt:** `$http_x_forwarded_for` là dữ liệu HTTP nhận vào, còn `$remote_addr` là địa chỉ **Nginx đang công nhận**. Cả hai có thể khác IP peer gốc khi hệ thống được triển khai qua nhiều proxy.

## 9. Module Real IP: biến header thành client IP hiệu lực có điều kiện

Module `ngx_http_realip_module` cho phép Nginx thay địa chỉ client bằng giá trị từ một header **chỉ khi peer trực tiếp thuộc nguồn tin cậy**.

Các directive cốt lõi:

| Directive | Ý nghĩa |
| --- | --- |
| `set_real_ip_from` | Liệt kê IP/CIDR của proxy mà Nginx tin có quyền cung cấp client address |
| `real_ip_header` | Chọn header chứa địa chỉ cần trích, ví dụ `X-Forwarded-For` |
| `real_ip_recursive` | Điều khiển cách duyệt danh sách địa chỉ khi có nhiều hop tin cậy |

Ví dụ Nginx nhận traffic **chỉ từ một load balancer tại `10.0.0.10`**, và load balancer luôn **ghi đè** `X-Forwarded-For` bằng IP client mà nó trực tiếp xác minh:

```nginx
# Đặt trong http, server hoặc location theo tài liệu.
set_real_ip_from 10.0.0.10;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

Giả sử request thực đi từ IP `198.51.100.24` qua LB:

- Nginx nhận TCP từ `10.0.0.10`.
- Nginx thấy `X-Forwarded-For: 198.51.100.24` do LB tạo.
- Vì IP peer thuộc `set_real_ip_from`, Real IP có thể đổi `$remote_addr` thành `198.51.100.24`.
- `$realip_remote_addr` giúp phân biệt địa chỉ peer ban đầu, ở đây là `10.0.0.10`.
- Backend nhận `X-Real-IP` và `X-Forwarded-For` đã được Nginx tạo theo địa chỉ hiệu lực.

**Điều kiện bắt buộc** của ví dụ: cổng Nginx không được mở cho bất kỳ nguồn mạng nào ngoài LB được cho phép, và LB phải xóa/ghi đè giá trị client tự đưa vào. Nếu người ngoài có thể đi thẳng đến Nginx từ một địa chỉ nằm trong dải được tin cậy, hoặc LB chấp nhận header giả mà không kiểm soát, thiết kế không còn bảo đảm ý định.

Module Real IP có thể cần được bật trong bản Nginx đang chạy. Có thể kiểm tra thông tin bản build bằng:

```bash
nginx -V
```

và đối chiếu khả năng hỗ trợ `ngx_http_realip_module`, chẳng hạn cấu hình build `--with-http_realip_module` khi áp dụng cho bản build tương ứng.

### Vì sao không dùng `set_real_ip_from 0.0.0.0/0`?

Cấu hình sau là **rủi ro cao** nếu Nginx có thể nhận request từ Internet:

```nginx
# Không dùng làm cấu hình production public!
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
```

Nó làm Nginx tin rằng **mọi IP** đều là proxy có thể cung cấp client address. Client trực tiếp có thể gửi `X-Forwarded-For` giả rồi thay đổi `$remote_addr`, ảnh hưởng log, rate limiting, IP allowlist và cơ chế phân quyền phụ thuộc IP.

Chỉ khai báo **đúng IP/CIDR của proxy do bạn vận hành hoặc đã có quan hệ tin cậy rõ ràng**, và kiểm soát mạng để đường vào Nginx không bị bypass.

## 10. `real_ip_recursive on` và `off` trong chuỗi nhiều proxy

Giả sử:

```text
Client: 198.51.100.24
   -> CDN tin cậy: 203.0.113.9
   -> LB tin cậy: 10.0.0.10
   -> Nginx
```

Nginx nhận từ peer `10.0.0.10` và header:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.9
```

Khai báo tin cậy hai proxy:

```nginx
set_real_ip_from 10.0.0.10;
set_real_ip_from 203.0.113.9;

real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

Khi `real_ip_recursive on`, nếu peer ban đầu thuộc nhóm tin cậy, Nginx đi từ phía cuối của chuỗi về trước, bỏ qua các địa chỉ **được liệt kê là proxy tin cậy**, rồi sử dụng địa chỉ **không tin cậy gần nhất** làm client hiệu lực. Trong ví dụ, kết quả là `198.51.100.24`.

Nếu dùng `real_ip_recursive off` (mặc định của directive), Nginx thay địa chỉ peer đã tin cậy bằng **địa chỉ cuối cùng** trong header, nên ở ví dụ này `$remote_addr` trở thành `203.0.113.9` (IP CDN), không phải IP client.

| Tình huống | `real_ip_recursive off` | `real_ip_recursive on` |
| --- | --- | --- |
| Một LB tin cậy, header chỉ có IP client | Thường thu được IP client | Thường thu được IP client |
| CDN + LB tin cậy, header gồm IP client và CDN | Có thể chọn IP CDN cuối danh sách | Có thể chọn IP client không tin cậy gần nhất |
| Peer trực tiếp **không** thuộc `set_real_ip_from` | Không dùng header để thay địa chỉ | Không dùng header để thay địa chỉ |
| Header do proxy tin cậy tạo sai/không vệ sinh | Có nguy cơ sai | Vẫn có nguy cơ sai; đệ quy không thay thế vệ sinh ingress |

**Không thể suy ra mọi IP public là “không đáng tin” và mọi IP private là “đáng tin” một cách tự động.** Trust ở đây là danh sách do người vận hành kiểm soát, không phải đặc tính bảo mật của địa chỉ IP.

## 11. Tạo header an toàn tại Nginx: ghi đè hay nối thêm?

Có hai mẫu phổ biến; **phải chọn theo ranh giới tin cậy**.

### Mẫu A — Nginx là biên public trực tiếp, tạo lại metadata

Nếu trình duyệt kết nối trực tiếp tới Nginx và Nginx quyết định IP qua TCP peer, có thể **ghi đè** các header ở chặng upstream:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Không cho backend nhận Forwarded thô do client tự chèn.
        proxy_set_header Forwarded "";
    }
}
```

Với cấu hình này, nếu client tự gửi:

```http
X-Forwarded-For: 192.0.2.99
X-Forwarded-Proto: https
Forwarded: for=192.0.2.99;proto=https
```

Nginx vẫn tạo `X-Forwarded-For` từ `$remote_addr` và `X-Forwarded-Proto` từ `$scheme`. Header `Forwarded` nhận từ client bị bỏ khỏi request tới backend nhờ giá trị rỗng của `proxy_set_header`. Nếu cần xóa cả các header `X-Forwarded-Host`/`X-Forwarded-Port` thô, hãy khai báo ghi đè hoặc bỏ chúng theo giao ước với backend.

**Lưu ý:** đây là mẫu cho **client → Nginx trực tiếp**. Nếu Nginx nằm sau LB mà chưa bật Real IP, `$remote_addr` chính là IP LB; muốn giữ IP client đã xác thực phải đưa trust của LB vào thiết kế như phần 9.

### Mẫu B — Nối chuỗi để giữ lịch sử hop

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;

    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Cấu hình `$proxy_add_x_forwarded_for` rất phổ biến khi Nginx là **một proxy trong chuỗi nhiều proxy**. Nó lưu danh sách IP mà request đã mang đến và thêm địa chỉ Nginx đang công nhận. Nhưng nó **không loại bỏ giá trị không đáng tin cậy đã có sẵn**, và có thể lặp địa chỉ sau Real IP.

Chỉ dùng chuỗi này làm nguồn quyết định bảo mật nếu **toàn bộ thuật toán phân tích theo trust boundary** đã được xác định và backend xử lý đúng. Khi ứng dụng chỉ cần **một IP client đáng tin**, ưu tiên gửi một trường đã được Nginx chuẩn hóa qua giao ước riêng, chẳng hạn `X-Real-IP` hoặc `X-Forwarded-For` ghi đè bằng `$remote_addr`, và cấu hình backend chỉ tin các trường đó từ Nginx.

### Mẫu nào phù hợp?

| Yêu cầu | Hướng chọn |
| --- | --- |
| Chỉ muốn truyền IP client đã xác minh tới ứng dụng | Ghi đè bằng `$remote_addr` sau khi xác lập trust |
| Muốn lưu đầy đủ danh sách hop để điều tra | Lưu chuỗi từ proxy tin cậy, có chính sách bảo toàn và đánh dấu dữ liệu chưa được xác minh |
| Nginx là public edge, client tự gửi XFF | Không giữ header giả trong dữ liệu được backend tin |
| Nginx nằm sau CDN/LB đã ghi đè XFF | Đặt Real IP đúng, rồi chọn đầu ra theo hợp đồng với backend |
| Ứng dụng phụ thuộc đồng thời `Forwarded` và `X-Forwarded-*` | Chuẩn hóa tại một tầng, tránh hai tập metadata mâu thuẫn nhau |

## 12. Tình huống HTTPS kết thúc tại LB: thiết kế nhất quán IP và scheme

Giả sử:

```text
Client -- HTTPS --> Trusted LB (10.0.0.10)
                       |
                       | HTTP
                       | X-Forwarded-For: 198.51.100.24
                       | X-Forwarded-Proto: https
                       v
                     Nginx -- HTTP --> Application
```

LB có trách nhiệm:

1. Chỉ nhận các kết nối hợp lệ từ client hoặc tầng trước đó được tin cậy.
2. **Ghi đè** `X-Forwarded-For` theo nguồn IP đã xác thực.
3. **Ghi đè** `X-Forwarded-Proto` theo scheme mà nó đã quan sát, dùng giá trị hợp lệ như `http`/`https`.
4. Không chuyển header `Forwarded` hoặc `X-Real-IP` do client tự khai thành nguồn tin cậy.
5. Bảo đảm Nginx chỉ có thể nhận request từ LB qua chính sách mạng phù hợp.

Tại Nginx:

```nginx
# Nằm trong context http, chỉ cho LB được tin cậy.
set_real_ip_from 10.0.0.10;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;

        # Sau realip: đây là IP client hiệu lực.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Giá trị này do LB tin cậy ghi đè, không do client gửi.
        proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;

        # Không gửi hai nguồn metadata có thể mâu thuẫn.
        proxy_set_header Forwarded "";
    }
}
```

Tại backend, `req.socket.remoteAddress` (hoặc tương đương) vẫn là IP Nginx, nhưng `X-Real-IP`/`X-Forwarded-For` mang IP client hiệu lực theo cấu hình trust. Backend nhìn thấy `X-Forwarded-Proto: https` ngay cả khi kết nối TCP Nginx → backend là HTTP.

**Điều quan trọng nhất của mẫu này là điều kiện hạ tầng, không phải chỉ một dòng `proxy_set_header`.** Nếu có đường truy cập trực tiếp tới cổng Nginx từ Internet, client có thể tự gửi `X-Forwarded-Proto: https` và backend sẽ nhận giá trị giả. Nên kiểm soát network ACL/security group/firewall, tách listener ingress, hoặc dùng cơ chế phân loại peer được tin cậy nếu buộc phục vụ cả kết nối trực tiếp và qua LB.

Với ứng dụng tạo cookie Secure, redirect canonical HTTPS hoặc OAuth callback, cần thêm kiểm thử scheme và host ở backend. Không chỉ nhìn Nginx trả HTTP `200` rồi kết luận cấu hình forwarding đã đúng.

## 13. `Forwarded` và `X-Forwarded-*`: có nên gửi cả hai?

Một hệ thống có thể cần cả hai vì các backend/framework khác nhau hỗ trợ định dạng khác nhau. Nhưng việc Nginx chuyển tiếp **nguyên trạng cả hai bộ header thô** từ client có thể gây ra sai lệch:

```http
X-Forwarded-For: 198.51.100.24
X-Forwarded-Proto: https
Forwarded: for=192.0.2.99;proto=http
```

Framework A ưu tiên `Forwarded` thì thấy IP `192.0.2.99` và scheme `http`; framework B ưu tiên `X-Forwarded-*` lại thấy IP `198.51.100.24` và scheme `https`. Cùng request có thể sinh redirect khác, chặn IP khác hoặc ghi log trái ngược.

**Nguyên tắc thiết kế:** xác định **một nguồn chân lý tại ingress**. Nếu cần hai dạng header, hãy tạo chúng từ cùng một tập metadata đã xác minh, bằng thành phần hiểu và tạo đúng cú pháp của cả hai dạng.

Trong **lab chỉ dùng IPv4**, ví dụ cú pháp `Forwarded` đơn giản có thể là:

```nginx
# Minh họa cách tạo RFC 7239 khi $remote_addr là IPv4 đã tin cậy:
proxy_set_header Forwarded "for=$remote_addr;proto=$scheme";
```

**Không sao chép đoạn này làm bộ tạo `Forwarded` đa giao thức hoàn chỉnh**: với địa chỉ IPv6, RFC cần quoted-string và dấu ngoặc vuông; với nhiều proxy phải xử lý danh sách phần tử, escaping, host, scheme thực từ TLS offload và giới hạn kích thước header. Một chuỗi nối biến đơn giản không tự bảo đảm cú pháp và provenance trong mọi trường hợp.

Nếu không có nhu cầu rõ ràng từ backend, có thể thống nhất dùng một định dạng nội bộ và bỏ header còn lại. Ưu tiên đơn giản hóa giúp giảm khả năng mâu thuẫn nguồn IP/scheme.

## 14. Thực hành lab: xem backend nhận header nào

Giả định máy lab có Nginx ở `127.0.0.1:8080` và Node.js; backend echo ở `127.0.0.1:3000`. Chỉ chạy echo trong môi trường kiểm thử vì endpoint phản hồi thông tin địa chỉ/header, **không để công khai trong production**.

### Bước 1 — Tạo backend echo

Người học tạo file `echo-headers.js` trong thư mục lab riêng của mình:

```javascript
const http = require("node:http");

http.createServer((req, res) => {
  const result = {
    directPeer: req.socket.remoteAddress,
    url: req.url,
    host: req.headers.host ?? null,
    forwardedFor: req.headers["x-forwarded-for"] ?? null,
    realIp: req.headers["x-real-ip"] ?? null,
    forwardedProto: req.headers["x-forwarded-proto"] ?? null,
    forwarded: req.headers.forwarded ?? null
  };

  res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(result, null, 2));
}).listen(3000, "127.0.0.1", () => {
  console.log("Echo backend listening on 127.0.0.1:3000");
});
```

```bash
node echo-headers.js
```

Backend trả về peer TCP cùng các header mà **Nginx thực sự chuyển tiếp**. Không nên dựa vào biến `req.socket.remoteAddress` để xác định IP client gốc khi còn reverse proxy ở trước.

### Bước 2 — Cấu hình Nginx tạo header đã chuẩn hóa

Ở một file `server` đã được include trong ngữ cảnh `http`:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    location /inspect {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Forwarded "";
    }
}
```

`location /inspect` và đường dẫn backend chỉ phục vụ bài lab. Khi triển khai thật, chỉ mở endpoint kiểm tra cho quản trị viên và tránh trả metadata nhạy cảm cho client.

Kiểm tra cấu hình:

```bash
sudo nginx -t
sudo nginx -T
```

Nếu hợp lệ, reload theo môi trường (ví dụ Linux dùng systemd):

```bash
sudo systemctl reload nginx
```

### Bước 3 — Thử spoof header từ client

```bash
curl -sS -H 'Host: app.example.test' \
  -H 'X-Forwarded-For: 192.0.2.99' \
  -H 'X-Real-IP: 192.0.2.99' \
  -H 'X-Forwarded-Proto: https' \
  -H 'Forwarded: for=192.0.2.99;proto=https' \
  http://127.0.0.1:8080/inspect
```

Vì request tới Nginx bằng **HTTP từ loopback**, và cấu hình lab không tin bất kỳ header client nào, backend thường nhận nội dung tương đương:

```json
{
  "directPeer": "127.0.0.1",
  "url": "/inspect",
  "host": "app.example.test",
  "forwardedFor": "127.0.0.1",
  "realIp": "127.0.0.1",
  "forwardedProto": "http",
  "forwarded": null
}
```

Điểm cần quan sát: `192.0.2.99` và `https` do client giả mạo **không được Nginx coi là nguồn chân lý ở đầu ra**.

### Bước 4 — So sánh hành vi nối chuỗi

Thay tạm trong location:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

Kiểm tra và reload, rồi gửi lại request spoof trên. Backend có thể nhận:

```text
X-Forwarded-For: 192.0.2.99, 127.0.0.1
```

Điều này **không có nghĩa Nginx tin địa chỉ giả**; nó chỉ **giữ lại chuỗi inbound và thêm địa chỉ Nginx công nhận**. Nhưng nếu backend chọn phần tử đầu tiên làm IP client, nó có thể bị lừa. Hãy hoàn nguyên về cách ghi đè ở bước 2 sau thí nghiệm.

## 15. Logging: vừa thấy IP hiệu lực vừa thấy hop ban đầu

Để chẩn đoán vấn đề Real IP, nên đặt log minh bạch về **địa chỉ hiệu lực**, **peer ban đầu** và **header inbound**.

```nginx
# Đặt trong context http:
log_format client_trace
    'effective_ip=$remote_addr peer_ip=$realip_remote_addr '
    'xff="$http_x_forwarded_for" xreal="$http_x_real_ip" '
    'xfp="$http_x_forwarded_proto" forwarded="$http_forwarded" '
    'scheme=$scheme host=$host '
    '"$request" status=$status upstream=$upstream_addr';
```

Trong server:

```nginx
access_log /var/log/nginx/client-trace.log client_trace;
```

Ví dụ log khi Real IP đang hoạt động:

```text
effective_ip=198.51.100.24 peer_ip=10.0.0.10 xff="198.51.100.24" xreal="-" xfp="https" forwarded="-" scheme=http host=app.example.test "GET /api/users HTTP/1.1" status=200 upstream=127.0.0.1:3000
```

Cách diễn giải:

- `effective_ip`: IP mà Nginx đang coi là client, có thể dùng cho `limit_req_zone $binary_remote_addr`.
- `peer_ip`: IP gốc của kết nối đến Nginx trước thay thế Real IP, ví dụ LB.
- `xff`: chuỗi từ header đi vào, **không tự được xác thực**.
- `xfp=https` nhưng `scheme=http`: tín hiệu thường gặp khi HTTPS kết thúc ở LB phía trước.
- `upstream`: địa chỉ backend đã nhận request, không phải client.

**Cẩn trọng dữ liệu nhạy cảm và độ lớn log:** các header thô có thể chứa đầu vào ác ý, giá trị quá dài hoặc thông tin mạng nội bộ. Log phục vụ debug nên giới hạn thời gian lưu, quyền truy cập, chính sách masking và không mặc nhiên dùng cho toàn bộ lưu lượng production.

Khi module Real IP chưa thay thế địa chỉ, `$realip_remote_addr` có thể rỗng hoặc không mang ý nghĩa peer đã thay thế như ví dụ; không coi giá trị thiếu là lỗi chỉ từ một dòng log.

## 16. Ứng dụng backend nên tin header từ ai?

Ngay cả khi Nginx đã tạo header đúng, backend vẫn cần xác định **đường nào có quyền kết nối trực tiếp**.

Nếu backend nhận cả request từ Nginx lẫn Internet, một client có thể gọi backend trực tiếp và tự gửi:

```http
X-Real-IP: 127.0.0.1
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
```

Nếu middleware backend luôn tin các header đó, bất kỳ ai cũng có thể giả thông tin IP/scheme. Vì vậy:

- Chặn truy cập trực tiếp từ Internet vào cổng backend bằng firewall, security group, network policy hoặc network namespace.
- Cấu hình **trusted proxies/trust proxy** của framework theo **đúng IP/subnet Nginx** hoặc chuỗi proxy được kiểm soát; không bật “trust all” tùy tiện.
- Định nghĩa ưu tiên header rõ ràng, tránh framework khác nhau đọc các giá trị khác nhau.
- Với access control nhạy cảm, ưu tiên authentication/authorization thực sự thay vì IP header làm bằng chứng duy nhất.
- Với OAuth redirect, password reset link, cookie Secure và URL canonical, kiểm tra cách framework dựng scheme/host từ các header đáng tin.

Một nguyên tắc dễ nhớ: **header có thể truyền ngữ cảnh, nhưng chỉ topology và trust boundary mới cho ngữ cảnh đó ý nghĩa bảo mật**.

## 17. Các lỗi cấu hình và triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Log Nginx chỉ có IP load balancer | Chưa cấu hình Real IP, peer chưa nằm trong `set_real_ip_from` | `$remote_addr`, `$realip_remote_addr`, dải IP LB |
| Backend nhận IP Nginx ở `X-Real-IP` | Nginx tạo header trước khi có client IP hiệu lực hoặc không bật Real IP đúng | Header từ LB, `set_real_ip_from`, vị trí cấu hình |
| Backend tin IP giả ngoài cùng bên trái XFF | Client tự gửi header, proxy chỉ append, framework lấy phần tử đầu | Kiểm thử spoof có kiểm soát, cấu hình trust proxy |
| Sau bật Real IP, XFF có IP client lặp lại | `$proxy_add_x_forwarded_for` nối `$remote_addr` đã được Real IP thay | So sánh `$http_x_forwarded_for`, `$remote_addr` và peer gốc |
| `real_ip_recursive off` trả IP CDN | Địa chỉ cuối XFF là CDN, không phải IP client | Bật recursive đúng, khai báo tất cả proxy tin cậy |
| IP client thay đổi theo header giả | `set_real_ip_from` quá rộng hoặc ingress bị bypass | Rà soát dải tin cậy, firewall, đường đi thực |
| Backend tạo URL `http://...` dù client dùng HTTPS | TLS offload ở LB nhưng Nginx gửi `$scheme=http` | Kiểm tra `X-Forwarded-Proto` đáng tin và middleware |
| Redirect HTTP ↔ HTTPS lặp | CDN/LB/backend không thống nhất scheme | `curl -I` từng hop, header trusted, rule redirect |
| `Forwarded` và XFF mâu thuẫn | Nhiều proxy tạo/gửi dữ liệu không đồng nhất | Chọn nguồn chân lý, chuẩn hóa tại ingress |
| IPv6 trong `Forwarded` bị parser đọc sai | Parser tách theo dấu `:` hoặc không xử lý quoted-string | Theo RFC 7239, kiểm thử quoted IPv6 |
| Rate limit gom mọi người vào một IP | `$binary_remote_addr` vẫn là IP LB | Kiểm tra Real IP trước khi tính limit key |
| Người dùng giả IP để tránh rate limit | Tin XFF trực tiếp từ Internet hoặc quá rộng trusted proxies | Đóng đường bypass, ghi đè header tại edge |

### Không gộp ba lỗi khác nhau

1. **Sai IP log**: Nginx chưa trích IP client đúng.
2. **Sai IP backend**: Nginx trích được IP nhưng phát header chưa đúng, hoặc backend đọc sai header.
3. **Sai scheme/redirect**: Nginx đã hiểu IP nhưng không biết scheme HTTPS ban đầu vì TLS termination xảy ra ở proxy khác.

Mỗi nhóm cần kiểm tra một ranh giới khác nhau, không phải cứ sửa `real_ip_header` là giải quyết mọi lỗi.

## 18. Các trường hợp nâng cao

### CDN nhiều lớp hoặc IP động

CDN có thể thay dải IP phục vụ theo thời gian. Chỉ đưa vào `set_real_ip_from` những dải do nhà cung cấp công bố và cập nhật bằng quy trình có kiểm soát. Không mở rộng thành toàn Internet chỉ để tránh quản lý danh sách.

Nếu chain có CDN → WAF → LB → Nginx, phải biết mỗi hop **append hay overwrite** metadata và hop nào được xác thực. Khi một chặng không đảm bảo tính toàn vẹn, không được suy diễn có thể tin mọi phần tử trước đó.

### PROXY protocol không phải `X-Forwarded-For`

Một số load balancer chuyển địa chỉ client qua **PROXY protocol** ở đầu kết nối TCP, không phải qua header HTTP. Nếu sử dụng, listener Nginx phải khai báo phù hợp với `listen ... proxy_protocol`, đồng thời Real IP có thể nhận `real_ip_header proxy_protocol` theo module.

```nginx
# Ví dụ chỉ dùng khi LB thực sự gửi PROXY protocol:
server {
    listen 8080 proxy_protocol;
    # ...
}
```

Nếu một client HTTP thường kết nối trực tiếp vào listener đòi PROXY protocol, việc đọc kết nối sẽ thất bại. Cần cách ly listener này khỏi nguồn không tin cậy; không trộn khái niệm PROXY protocol với header `Forwarded` của RFC 7239.

### WebSocket, gRPC, cache và giới hạn IP

WebSocket handshake và gRPC request vẫn đi qua các lớp proxy, nên việc xác định IP và scheme vẫn quan trọng cho authentication, log và chính sách giới hạn. Nhưng các header forwarding **không thay thế** cấu hình `Upgrade`/`Connection` cho WebSocket truyền thống hoặc `grpc_pass` cho gRPC.

Khi dùng `limit_req_zone $binary_remote_addr` hoặc `limit_conn_zone $binary_remote_addr`, địa chỉ hiệu lực đã được module Real IP thay đổi có thể ảnh hưởng key rate limit. Nếu cấu hình Real IP sai, giới hạn có thể gom mọi client sau LB vào cùng một nhóm hoặc bị bypass qua spoofed IP.

Khi bật `proxy_cache`, không dùng IP forwarding làm cơ chế thay thế authentication. Nếu response chứa dữ liệu riêng tư, cần cache key và quy tắc cache/bypass phù hợp, không cho nội dung người dùng A được phục vụ cho người dùng B.

## 19. Bài tập tự kiểm tra

**Bài 1 — Phân biệt khái niệm.** `X-Forwarded-For` và `X-Real-IP` khác nhau thế nào?

*Đáp án gợi ý:* XFF thường là chuỗi nhiều địa chỉ qua proxy; X-Real-IP thường chứa một địa chỉ do proxy lựa chọn. Cả hai đều là dữ liệu HTTP và chỉ được tin khi nguồn gửi được kiểm soát.

**Bài 2 — HTTPS trước Nginx.** Client truy cập LB bằng HTTPS, LB gọi Nginx bằng HTTP. Nginx ghi `proxy_set_header X-Forwarded-Proto $scheme;`. Backend nhận giá trị nào?

*Đáp án gợi ý:* Thường là `http`, tức chặng đến Nginx, không phải HTTPS ban đầu. Nếu muốn giữ scheme gốc, LB tin cậy cần tạo header được xác minh và Nginx chỉ dùng nó qua ingress tin cậy.

**Bài 3 — Spoof XFF.** Client thực `198.51.100.24` tự gửi `X-Forwarded-For: 192.0.2.99`. Proxy append IP thực vào chuỗi. Backend lấy IP đầu tiên. Có an toàn không?

*Đáp án gợi ý:* Không. IP đầu tiên có thể do client tự khai. Cần overwrite tại edge hoặc phân tích chuỗi theo danh sách trusted proxies.

**Bài 4 — Real IP nhiều hop.** Nginx nhận từ LB `10.0.0.10`, XFF là `198.51.100.24, 203.0.113.9`. Cả LB và CDN `203.0.113.9` được tin cậy. `real_ip_recursive on` có thể chọn IP nào?

*Đáp án gợi ý:* `198.51.100.24`, địa chỉ không tin cậy gần nhất khi duyệt từ phải sang trái.

**Bài 5 — Real IP off.** Với cùng dữ liệu, nếu `real_ip_recursive off` thì thường nhận IP nào?

*Đáp án gợi ý:* `203.0.113.9`, địa chỉ cuối cùng trong XFF, tức CDN.

**Bài 6 — Biến Nginx.** Sau Real IP, `$remote_addr` là `198.51.100.24`, còn XFF nhận vào là `198.51.100.24, 203.0.113.9`. `$proxy_add_x_forwarded_for` có thể là gì?

*Đáp án gợi ý:* `198.51.100.24, 203.0.113.9, 198.51.100.24`. Biến nối giá trị `$remote_addr` hiện tại, không tự chuẩn hóa chuỗi tin cậy.

**Bài 7 — RFC 7239.** Viết `Forwarded` mang địa chỉ IPv6 `2001:db8:cafe::17` và scheme HTTPS đúng cú pháp.

*Đáp án gợi ý:* `Forwarded: for="[2001:db8:cafe::17]";proto=https`.

**Bài 8 — Module Real IP.** Cấu hình `real_ip_header Forwarded;` có tự hiểu `Forwarded: for=198.51.100.24;proto=https` không?

*Đáp án gợi ý:* Không nên giả định như vậy. Module Real IP không tự phân tích cú pháp tham số RFC 7239; hãy dùng nguồn header mà module hỗ trợ hoặc thành phần xử lý RFC có kiểm soát.

**Bài 9 — Rate limit.** Tất cả request từ Internet đi qua một LB và Nginx dùng `limit_req_zone $binary_remote_addr`. Log `$remote_addr` luôn là IP LB. Vấn đề?

*Đáp án gợi ý:* Mọi client có thể bị gộp vào cùng key rate limiting. Cần cấu hình Real IP an toàn hoặc thiết kế key khác có nguồn tin cậy.

**Bài 10 — Đường bypass.** Backend chỉ tin header forwarded từ Nginx, nhưng cổng backend vẫn mở public. Có rủi ro không?

*Đáp án gợi ý:* Có. Client có thể gọi backend trực tiếp và tự gửi header giả. Cần chặn đường truy cập không qua proxy và cấu hình trusted proxy ở framework.

## 20. Checklist trước khi đưa vào production

1. **Vẽ sơ đồ hop thực tế:** client, CDN, WAF, LB, Nginx, backend; ghi IP/CIDR peer tại mỗi chặng.
2. **Xác định nơi TLS kết thúc:** biết chính xác `$scheme` của Nginx có phản ánh HTTPS từ client hay không.
3. **Chọn nguồn chân lý:** IP client từ TCP peer/metadata của proxy tin cậy; scheme từ TLS endpoint hoặc nguồn được xác minh.
4. **Xóa/ghi đè header từ nguồn công khai:** không để XFF, X-Real-IP, XFP hoặc Forwarded do client tự khai đi vào logic bảo mật.
5. **Giới hạn `set_real_ip_from`:** chỉ IP/CIDR proxy tin cậy, không trust toàn Internet.
6. **Chọn `real_ip_recursive` đúng chuỗi:** nếu nhiều hop tin cậy, xác định kết quả muốn lấy.
7. **Chuẩn hóa header gửi backend:** gán rõ `X-Real-IP`/`X-Forwarded-For`; chỉ tạo `Forwarded` khi có bộ tạo/parsing đúng RFC.
8. **Chặn truy cập backend trực tiếp:** ứng dụng chỉ tin forwarded headers từ proxy đã được xác định.
9. **Test spoof có kiểm soát:** gửi header giả vào ingress và kiểm tra IP/scheme backend nhận.
10. **Kiểm tra rate limiting, access control, redirect và cookie:** các cơ chế này thường chịu ảnh hưởng trực tiếp của IP/scheme hiệu lực.
11. **Đọc log hai phía:** so sánh peer IP, IP hiệu lực, raw headers và kết quả ứng dụng.
12. **Định kỳ rà soát dải IP tin cậy:** khi thay CDN/LB hoặc chuyển topology, cập nhật cấu hình và thử lại.

## 21. Kết luận

`X-Forwarded-For` lưu chuỗi địa chỉ, `X-Real-IP` thường lưu một địa chỉ đại diện, `X-Forwarded-Proto` lưu scheme đã được proxy quan sát, còn `Forwarded` cung cấp biểu diễn chuẩn RFC 7239 cho nhiều thuộc tính và nhiều hop.

Điểm khó nhất không nằm ở tên header mà ở **quyền tin cậy**. Một header chỉ đáng dùng cho quyết định quan trọng khi nguồn tạo nó đã được xác thực hoặc kiểm soát bởi topology, mạng và cấu hình. Với Nginx, hãy phân biệt `$remote_addr` với raw header, hiểu hành vi `$proxy_add_x_forwarded_for` và thiết lập Real IP đúng peer. Đối với HTTPS kết thúc trước Nginx, chỉ dùng scheme đã được proxy tin cậy xác minh. Khi cần `Forwarded`, xử lý chuẩn cú pháp IPv6, nhiều phần tử và escaping.

Kiểm chứng tốt nhất là so sánh **địa chỉ TCP peer**, **header Nginx nhận**, **địa chỉ hiệu lực tại Nginx** và **header backend nhận**. Bằng cách đó, lỗi IP gốc, redirect HTTP/HTTPS, rate limiting và spoofing có thể được phát hiện trước khi triển khai diện rộng.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): `set_real_ip_from`, `real_ip_header`, `real_ip_recursive` và `$realip_remote_addr`.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_set_header` và `$proxy_add_x_forwarded_for`.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format` và `access_log`.
- [IETF RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): cú pháp `Forwarded`, `for`, `by`, `host`, `proto`, chuỗi proxy và bảo mật.
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): giới hạn tốc độ theo key, liên quan đến `$binary_remote_addr`.
