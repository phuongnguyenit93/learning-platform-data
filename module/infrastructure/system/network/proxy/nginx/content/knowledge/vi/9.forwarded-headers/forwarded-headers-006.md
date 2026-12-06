# Nguy cơ giả mạo header do client tự gửi trong Nginx

Một ứng dụng chạy sau Nginx có thể dựa vào các header như `X-Forwarded-For`, `X-Real-IP`, `X-Forwarded-Proto` hoặc `X-Forwarded-Host` để biết IP người dùng, giao thức HTTPS và hostname công khai. Vấn đề là **HTTP header là dữ liệu mà bên gửi request có thể tự đặt**. Nếu hệ thống tin các trường này chỉ vì tên của chúng bắt đầu bằng `X-Forwarded-`, kẻ gọi API có thể tự khai mình đến từ IP quản trị, đã dùng HTTPS, hoặc đang truy cập một hostname do kẻ đó chọn.

Ví dụ, client có thể gửi:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
X-Forwarded-For: 127.0.0.1
X-Real-IP: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
```

Nếu request này tới thẳng Nginx từ Internet, **không có bằng chứng** rằng các giá trị header mô tả được nguồn thực tế. Đây không phải lỗi của bản thân giao thức HTTP: header chỉ có ý nghĩa nguồn gốc đáng tin sau khi một proxy **được xác thực bằng ranh giới mạng/đường vào** ghi đè hoặc tạo ra chúng theo chính sách rõ ràng.

Bài thuộc chương **Header và IP gốc** của module `NETWORK_PROXY_NGINX`. Module hướng tới thực hành Nginx làm web server và reverse proxy qua virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS, mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Ở bài này, mục tiêu là hiểu **làm thế nào header giả mạo đi qua chuỗi proxy** và thiết kế cách sử dụng các giá trị client/IP/host/scheme an toàn.

Sau khi học, bạn có thể:

- Phân biệt **IP của kết nối TCP trực tiếp** với **IP được khai trong header HTTP**.
- Giải thích cách một chuỗi `X-Forwarded-For` có thể chứa cả IP giả và IP do proxy quan sát được.
- Cấu hình Nginx chỉ tin proxy cụ thể bằng `set_real_ip_from`, `real_ip_header`, `real_ip_recursive` và kiểm tra nguồn header.
- Ghi đè các header quan trọng ở edge thay vì chuyển nguyên giá trị do client tự gửi.
- Nhận diện các lỗi bảo mật: **vượt giới hạn lưu lượng**, **bỏ qua ACL**, **open redirect**, **Host header poisoning**, **nhầm HTTPS**, và **nhầm danh tính**.
- Dùng request thử và log để so sánh IP peer, IP hiệu lực, chuỗi forwarded và thông tin backend nhận.

## 1. Trust boundary: header chỉ đáng tin khi biết ai đã tạo nó

Xét ba chặng:

```mermaid
flowchart LR
    C["Client không tin cậy<br/>203.0.113.24"] -->|"HTTPS + header có thể tự đặt"| E["Edge proxy đáng tin<br/>10.0.0.10"]
    E -->|"HTTP nội bộ<br/>header đã chuẩn hóa"| N["Nginx origin<br/>10.0.0.20"]
    N -->|"HTTP upstream"| B["Backend ứng dụng"]
```

Một header có tên `X-Forwarded-For` **không tự chứng minh** nó được tạo bởi edge. Điều quan trọng là:

1. **Ai có thể kết nối vào listener hiện tại?** Chỉ edge, hay mọi client Internet?
2. **Proxy phía trước có xóa/ghi đè hoặc bổ sung đúng dữ liệu không?** Hay chỉ chuyển nguyên header client gửi?
3. **Ứng dụng lấy IP/host/scheme từ đâu?** Từ socket, từ header cụ thể hay từ một framework đã bật cấu hình `trust proxy`?
4. **Có nhiều proxy trung gian không?** Header có thể đi qua CDN, load balancer, Nginx và service mesh trước khi đến app.
5. **Một header nào đó có quyền quyết định bảo mật không?** Ví dụ truy cập admin, cấp lại mật khẩu, ghi log, tạo redirect hoặc rate limit.

Định nghĩa thực dụng:

- **Nguồn trực tiếp (peer):** IP mà hệ điều hành thấy ở kết nối đang đi vào một Nginx instance; ban đầu thường được thể hiện bởi `$remote_addr`.
- **Thông tin khai báo (claimed):** các chuỗi nằm trong `X-Forwarded-*`, `Forwarded` hay header tương đương.
- **Proxy được tin cậy (trusted proxy):** một hop được nhận diện bằng đường kết nối và chính sách mạng, có hành vi tạo/chuẩn hóa header rõ ràng.
- **IP client hiệu lực (effective client IP):** địa chỉ hệ thống cuối cùng quyết định dùng để log, limit, hoặc kiểm soát; phải được truy xuất theo **quy trình trust** chứ không chỉ lấy chuỗi đầu tiên.

Chỉ cần tin sai **một hop** là dữ liệu giả mạo có thể được mang qua các hop còn lại như thể nó là thông tin hệ thống.

## 2. Những header và biến cần hiểu đúng

| Trường / biến | Ý nghĩa điển hình | Ai có thể kiểm soát giá trị? | Rủi ro nếu tin sai |
| --- | --- | --- | --- |
| `$remote_addr` | IP peer kết nối Nginx, hoặc IP đã thay thế qua realip nếu cấu hình | Ban đầu đến từ kết nối; có thể bị đổi bởi realip | Sai IP nếu cấu hình trusted proxy quá rộng |
| `$realip_remote_addr` | IP peer gốc trước khi module realip thay thế, khi module có dữ liệu để ghi nhận | Do Nginx realip lưu từ kết nối | Hữu ích để đối chiếu IP sau khi đổi |
| `$http_x_forwarded_for` | Chuỗi header `X-Forwarded-For` nhận từ request | Có thể bắt đầu từ client và được các proxy thêm vào | Sai IP, giả mạo whitelist, rate limit |
| `$http_x_real_ip` | Giá trị header `X-Real-IP` nhận được | Có thể hoàn toàn do client đặt | Bỏ qua ACL, log sai |
| `$scheme` | Giao thức chặng trực tiếp đến Nginx: `http` hoặc `https` | Do kết nối đến Nginx xác định | Không phản ánh HTTPS public nếu TLS kết thúc trước |
| `$http_x_forwarded_proto` | Header khai báo giao thức từ chặng trước | Client có thể tự đặt nếu ingress không ghi đè | Redirect/scheme/cookie sai |
| `$http_x_forwarded_host` | Header khai báo hostname công khai | Client có thể tự đặt | Host poisoning, open redirect |
| `$http_x_forwarded_port` | Header khai báo cổng public | Client có thể tự đặt | Redirect sai cổng, lộ nội bộ |
| `$http_host` | Header `Host` gốc như Nginx nhận, có thể gồm port | Client có thể đặt | Redirect/cache/password reset poisoning |
| `$host` | Host Nginx xác định từ request line, Host và fallback server name | Chịu ảnh hưởng request client; có chuẩn hóa/fallback | Không tự trở thành hostname đã được xác thực |
| `$ssl_server_name` | SNI trong TLS handshake trực tiếp đến Nginx | Client chọn tên SNI; TLS server xử lý tại chặng này | Không chứng minh một HTTP Host được phép |
| `$proxy_add_x_forwarded_for` | Chuỗi XFF đầu vào cộng thêm `$remote_addr`, hoặc chỉ `$remote_addr` nếu đầu vào trống | Kế thừa phần client gửi nếu chưa được chuẩn hóa | Lan truyền IP giả vào chuỗi |
| `$request_id` | ID request do Nginx tạo, khi được hỗ trợ | Nginx tạo trong ngữ cảnh request | Dùng để đối chiếu log; phân biệt với header ID client tự đặt |

Một request trực tiếp có thể mang `X-Forwarded-Proto: https` ngay cả khi TCP/TLS thực tế là HTTP thuần. Nó không làm `$scheme` tự chuyển sang `https`. Tương tự, `X-Real-IP: 127.0.0.1` không làm socket từ Internet biến thành socket loopback.

**Cảnh báo:** Sau khi cấu hình module realip, `$remote_addr` có thể đã trở thành IP được suy ra từ proxy header. Vì vậy khi điều tra phải biết **module realip có bật không** và đọc thêm `$realip_remote_addr` nếu có.

## 3. Client có thể tự tạo header như thế nào?

Một client HTTP không bị hạn chế ở những header mà trình duyệt bình thường tự gửi. Công cụ như `curl` có thể tự khai báo các trường forwarding:

```bash
curl -i 'http://127.0.0.1:8080/api/whoami' \
  -H 'Host: api.example.test' \
  -H 'X-Forwarded-For: 192.0.2.77' \
  -H 'X-Real-IP: 127.0.0.1' \
  -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 443'
```

Các địa chỉ `192.0.2.77`, `198.51.100.0/24` và `203.0.113.0/24` dùng trong bài là dải dành cho tài liệu, **không phải thông tin về IP của một người dùng có thật**.

`-H` chỉ đặt header; nó không thay đổi IP của kết nối TCP. Nếu client kết nối qua loopback trong lab, Nginx ban đầu nhìn thấy peer `127.0.0.1`, dù header XFF ghi `192.0.2.77`.

Điểm bảo mật là: **không nên thử chống giả mạo bằng cách tin rằng “người dùng bình thường sẽ không biết header này”.** Bất kỳ bên nào gọi API cũng có thể dùng client tùy biến.

### 3.1. Không phải mọi header bắt đầu bằng X- đều do proxy gửi

Ví dụ `X-Authenticated-User`, `X-User-Id`, `X-Role`, `X-Original-URL` hoặc `X-Rewrite-URL` có thể được một gateway hay framework nào đó sử dụng, nhưng **tên gọi không mang cơ chế xác thực**. Nếu backend coi `X-Role: admin` là bằng chứng phân quyền mà ingress không lọc, đó là lỗ hổng nhận dạng có thể nghiêm trọng hơn IP spoofing.

Nguyên tắc: mọi header mà ứng dụng dùng như **chứng thư danh tính** phải được tạo bởi thành phần đã xác thực người dùng, không thể do request ngoài gửi thẳng tới ứng dụng. Nhiều hệ thống nên truyền danh tính bằng token được ký và xác minh, hoặc metadata trên kênh nội bộ được xác thực, thay vì một header tên tùy ý không có bảo vệ.

## 4. X-Forwarded-For: chuỗi có thể chứa cả dữ liệu giả và thật

`X-Forwarded-For` thường là chuỗi địa chỉ phân tách bằng dấu phẩy:

```http
X-Forwarded-For: 192.0.2.77, 203.0.113.24
```

Không có quy tắc bảo đảm rằng **phần tử bên trái** luôn là IP client thật. Để hiểu, hãy phân tích quá trình hình thành.

### 4.1. Ví dụ kẻ gọi khai XFF giả

Giả sử:

- Client thật kết nối edge bằng IP `203.0.113.24`.
- Client tự gửi `X-Forwarded-For: 192.0.2.77`.
- Edge Nginx sử dụng `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`.

Vì `$proxy_add_x_forwarded_for` nối giá trị XFF nhận được với địa chỉ `$remote_addr` ở edge, request tiếp theo tới origin có thể chứa:

```http
X-Forwarded-For: 192.0.2.77, 203.0.113.24
```

| Phần trong XFF | Nguồn ở ví dụ | Mức tin cậy |
| --- | --- | --- |
| `192.0.2.77` | Client tự khai | **Không tin** |
| `203.0.113.24` | Edge thực sự thấy ở kết nối client, sau đó nối vào | Có thể tin là IP peer edge quan sát, nếu edge đáng tin và không có proxy khác trước nó |

Nếu backend đọc **phần tử đầu tiên** mà không kiểm tra chuỗi trust, backend sẽ coi `192.0.2.77` là IP gốc — bị giả mạo. Đặc biệt nguy hiểm nếu app dùng giá trị đó để quyết định rate limit, giới hạn theo vùng hoặc cho phép vào admin.

### 4.2. Cách đơn giản tại edge đầu tiên: thay toàn bộ XFF bằng IP đã quan sát

Khi edge **thật sự là proxy HTTP đầu tiên được quản lý**, kết nối trực tiếp từ client, có thể loại bỏ chuỗi đầu vào và tạo header sạch:

```nginx
# Bên trong location proxy của edge đầu tiên.
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Real-IP $remote_addr;
```

Nếu client giả mạo XFF, backend vẫn chỉ thấy IP mà edge xác định từ kết nối.

**Giới hạn:** nếu edge thực tế nhận request từ CDN khác, `$remote_addr` ở edge có thể là IP CDN, không phải người dùng cuối. Cần thiết kế **chuỗi tin cậy của CDN/edge**, tránh áp dụng cách xóa toàn bộ chain mà không xét các hop hiện có.

### 4.3. Khi giữ chuỗi XFF: phải phân tích từ phía proxy tin cậy

Một chuỗi nhiều hop có thể như sau:

```text
Client thật: 203.0.113.24
Client tự gửi: XFF: 192.0.2.77
Edge tin cậy (10.0.0.10) thêm IP client thật:
    XFF: 192.0.2.77, 203.0.113.24

Nginx origin nhận TCP từ edge:
    peer: 10.0.0.10
```

Nếu origin chỉ tin `10.0.0.10` và dùng thuật toán realip phù hợp, nó có thể chọn **IP không thuộc chuỗi proxy tin cậy nằm gần edge nhất** (`203.0.113.24`). Phần tử `192.0.2.77` do client đặt không được chọn chỉ vì nó đứng đầu.

Dù vậy, **chuỗi XFF không tự mã hóa mức độ tin cậy**. Nếu edge chuyển nguyên XFF mà **không thêm IP peer thật**, hoặc origin nhận kết nối từ nguồn không đáng tin, thuật toán có thể nhận IP giả. Muốn tin XFF phải biết **hợp đồng hành vi của từng hop**.

## 5. Nginx realip: chỉ tin proxy đã xác định

Module `ngx_http_realip_module` cho phép Nginx thay địa chỉ client hiệu lực bằng thông tin được một proxy đáng tin truyền qua header hoặc PROXY protocol.

Các directive cơ bản:

```nginx
# Trong http {} (cũng có thể cấu hình ở context phù hợp khác).
# Ví dụ edge có IP 10.0.0.10; chỉ tin đúng edge này.
set_real_ip_from 10.0.0.10/32;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

| Directive | Vai trò | Điều cần cảnh giác |
| --- | --- | --- |
| `set_real_ip_from 10.0.0.10/32;` | Chỉ định peer/proxy có địa chỉ được tin để cung cấp dữ liệu địa chỉ gốc | Đừng khai mạng rộng hơn phạm vi proxy thực |
| `real_ip_header X-Forwarded-For;` | Chọn header mà realip sẽ diễn giải để lấy IP hiệu lực | Header này phải do ingress được tin tạo/nối đúng |
| `real_ip_recursive off;` | Khi peer được tin, dùng địa chỉ cuối theo trường realip đã chọn (đối với XFF) | Có thể chưa diễn giải đúng chuỗi nhiều proxy |
| `real_ip_recursive on;` | Khi peer được tin, tìm địa chỉ **không tin cậy cuối cùng** trong chuỗi, đi từ phải sang trái | Chỉ đúng nếu danh sách proxy đáng tin và cách tạo chain đúng |
| `$realip_remote_addr` | Địa chỉ peer ban đầu trước khi realip thay đổi | Có ích khi audit nguồn trực tiếp |

Với ví dụ ở mục trước, nếu origin kết nối từ `10.0.0.10`, dùng `real_ip_recursive on` và chỉ tin `10.0.0.10`, nó có thể chọn `203.0.113.24` trong `X-Forwarded-For: 192.0.2.77, 203.0.113.24`.

### 5.1. Lỗi nghiêm trọng: tin cả Internet là proxy

```nginx
# KHÔNG LÀM trên listener nhận request Internet:
# set_real_ip_from 0.0.0.0/0;
# real_ip_header X-Forwarded-For;
```

Nếu mọi peer đều được tin, một client có thể tự đưa XFF để làm Nginx thay `$remote_addr` thành địa chỉ giả. Khi nhiều chính sách dựa trên `$remote_addr`, lỗi này có thể lan tới:

- `allow`/`deny` theo IP;
- `limit_req_zone $binary_remote_addr` hoặc `limit_conn_zone`;
- access log và hệ thống phát hiện bất thường;
- backend nhận `X-Real-IP $remote_addr` và coi là địa chỉ thật;
- các tính năng ứng dụng dựa trên IP, như kiểm tra mạng nội bộ hoặc bảo vệ endpoint quản trị.

Đừng sửa lỗi “mọi request đều hiện IP edge” bằng cách tin `0.0.0.0/0`. Cách đúng là xác nhận IP/CIDR của những proxy được phép **kết nối trực tiếp tới instance** và áp cấu hình trust vừa đủ.

### 5.2. Realip không thay thế việc chặn kết nối bypass edge

Một origin nằm trên mạng riêng nhưng có cổng public cũng có thể nhận client trực tiếp. Realip **chỉ nên tin peer đúng danh sách**; song chính sách bảo mật ứng dụng còn phải xử lý trường hợp request bypass edge hoàn toàn.

Ví dụ, nếu rate limiting, xác thực hoặc lọc header chỉ được thực hiện ở edge, một client kết nối origin trực tiếp sẽ **bỏ qua các bước đó**, dù realip tại origin không thay địa chỉ. Vì vậy cần kết hợp firewall/ACL mạng, listener nội bộ, security group, authentication giữa proxy và origin, hoặc cơ chế ingress tương đương.

Khi kết hợp `realip` với `allow`/`deny`, nhớ rằng `$remote_addr` đã thay đổi và module access có thể đang kiểm tra **client hiệu lực**, không còn IP của edge. Nếu mục tiêu là chỉ cho phép edge kết nối tới origin, nên bảo vệ theo **đường mạng/peer thực** thay vì dựa duy nhất vào `allow`/`deny` sau realip.

### 5.3. Mức tin cậy không được suy từ tên mạng private một cách mù quáng

`10.0.0.0/8` hay `172.16.0.0/12` là mạng private, nhưng không phải mọi IP trong đó đều do proxy được quản lý nắm giữ. Một ứng dụng, pod hoặc máy nội bộ khác có thể kết nối tới origin và tự gửi header giả. Khai `set_real_ip_from 10.0.0.0/8` trên môi trường nhiều tenant/pod có thể mở vùng trust quá rộng.

Ưu tiên CIDR cụ thể của load balancer/edge đã được xác thực và phối hợp với network policy phù hợp; đừng để một subnet rộng trở thành “người chứng nhận” IP nguồn cho mọi request.

## 6. X-Forwarded-Proto: HTTPS public có thể bị giả mạo

Khi TLS kết thúc tại edge, request đi từ edge đến Nginx origin có thể là HTTP thuần. Khi đó `$scheme` ở origin là `http` nhưng URL người dùng thấy là `https://api.example.test`. Header `X-Forwarded-Proto` thường được dùng để truyền thông tin công khai.

Nếu origin hoặc backend tin `X-Forwarded-Proto: https` từ một client truy cập trực tiếp, kẻ đó có thể khiến ứng dụng:

- nghĩ rằng request đang được bảo vệ bởi HTTPS dù kết nối trực tiếp chỉ là HTTP;
- xây URL redirect hoặc link tuyệt đối với scheme sai;
- kiểm soát không đúng một số quy tắc gắn với secure transport, cookie hoặc chính sách middleware;
- tạo vòng lặp HTTP↔HTTPS khi hai tầng proxy áp quy tắc trái nhau.

Đừng coi một header được client điền là bằng chứng request đã đi qua TLS. Chỉ **edge thực sự xử lý TLS** hoặc một proxy phía trước được tin cậy mới có thể cung cấp thông tin này theo hợp đồng triển khai.

Ở edge Nginx tiếp nhận HTTPS public:

```nginx
# Trong location proxy của edge chỉ tiếp nhận HTTPS public.
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Port 443;
```

Nếu edge đồng thời phục vụ HTTP và HTTPS, cần đặt giá trị theo **listener/virtual host thực tế**, tránh gán cứng HTTPS cho mọi request. Nếu một proxy trung gian phía sau edge ghi:

```nginx
# Có thể sai nếu Nginx trung gian chỉ nhìn thấy HTTP nội bộ:
proxy_set_header X-Forwarded-Proto $scheme;
```

thì backend lại thấy `http`, làm mất thông tin HTTPS public do edge tạo. Trong trường hợp đó chỉ chuyển tiếp dữ liệu từ header **đã được xác minh thuộc chuỗi proxy đáng tin**, hoặc dùng cấu hình public origin cố định khi toàn bộ traffic công khai chỉ là HTTPS.

## 7. Host và X-Forwarded-Host: open redirect và URL poisoning

### 7.1. $host không đồng nghĩa tên miền được phép

Giả sử một server dựng URL chuyển hướng từ Host:

```nginx
# Ví dụ RỦI RO nếu Host không được xác minh.
location = /old {
    return 302 https://$host/login;
}
```

Một request tới listener mặc định với `Host: attacker.example` có thể khiến Nginx trả redirect sang `https://attacker.example/login`. Đây có thể là **open redirect** hoặc một mắt xích trong Host header poisoning.

Tương tự, một backend tạo link đặt lại mật khẩu dựa vào Host/`X-Forwarded-Host` do người gửi cung cấp có thể phát email chứa URL đến domain tấn công, gây rò rỉ token hoặc đánh lừa người dùng.

Một URL đến domain giả không trở nên an toàn chỉ vì ứng dụng có HTTPS; **đích phải nằm trong danh sách hostname hợp lệ**.

### 7.2. Rủi ro của X-Forwarded-Host

```nginx
# Không dùng với header chưa được tin cậy:
# return 302 https://$http_x_forwarded_host/login;
```

Client có thể tự gửi:

```http
X-Forwarded-Host: attacker.example
```

Nếu edge không ghi đè header, một backend tin trường này có thể tạo redirect, callback OAuth/OIDC hoặc đường dẫn password-reset tới domain ngoài.

Chiến lược:

- Với một hostname public: dùng `https://api.example.test/...` cố định.
- Với nhiều hostname hợp lệ: kiểm tra `Host`/authority và ánh xạ qua **allowlist** trước khi tạo URL.
- Ở edge: ghi đè `Host`, `X-Forwarded-Host` và các header tương tự mà backend sử dụng.
- Ở backend: bật trusted hosts/public base URL/trusted proxies đúng theo framework, không coi mọi forwarded host đều đáng tin.
- Với virtual host mặc định: từ chối hostname không được phép bằng chính sách phù hợp, không ngầm phục vụ nội dung nhạy cảm.

Ví dụ từ chối Host lạ trong một lab chỉ có một hostname:

```nginx
server {
    listen 8080 default_server;
    server_name _;
    return 421;
}

server {
    listen 8080;
    server_name api.example.test;
    return 200 "host hợp lệ\n";
}
```

`server_name _;` không phải wildcard đặc biệt. `listen ... default_server` mới quyết định nơi xử lý hostname không khớp trong nhóm listen này. Với HTTPS, cần xem thêm SNI/certificate trước khi HTTP Host được xử lý.

### 7.3. HTTP/2 :authority và URL tuyệt đối

Với HTTP/2, hostname đích thường được biểu diễn qua pseudo-header `:authority`. Một client vẫn có thể cố tình gửi giá trị authority không được phép nếu được phép kết nối vào listener. Nginx phải xác định virtual host và ứng dụng vẫn phải kiểm tra trusted hosts theo chính sách. Việc tên khác nhau xuất hiện trong TLS SNI và HTTP authority có thể dẫn tới xử lý đặc thù hoặc từ chối request; không nên dựa vào sự trùng nhau một cách ngầm định.

## 8. Danh tính ứng dụng và các header “đặc quyền”

Ngoài IP và host, một số gateway dùng header tùy biến để truyền thông tin sau khi xác thực:

```http
X-Authenticated-User: alice
X-Authenticated-Email: alice@example.test
X-User-Role: admin
X-Original-URL: /admin/panel
```

Nếu ứng dụng tin trực tiếp các header này, kẻ gọi có thể **tự nhận là người dùng khác** hoặc tác động routing, ngay cả khi nguồn IP không bị giả mạo.

Với các header nhận dạng:

1. Chỉ thành phần đã xác thực user mới được phép **tạo/ghi** chúng.
2. Tại ingress, **xóa** mọi bản sao do client gửi trước khi thêm phiên bản tin cậy.
3. Backend cần được bảo vệ khỏi kết nối trực tiếp không đi qua thành phần xác thực.
4. Ưu tiên phương thức xác thực có chữ ký, hết hạn và phạm vi rõ ràng cho dữ liệu nhạy cảm.
5. Kiểm tra framework có hỗ trợ các header như `X-Original-URL`, `X-Rewrite-URL` hoặc `X-Forwarded-Prefix` theo cách khác với Nginx không; không nên để client tự đổi đường dẫn kiểm soát truy cập bằng một header mà app/adapter hiểu.

Một số header không có nghĩa thống nhất giữa các hệ thống. Quy tắc an toàn là xem chúng như **input chưa được tin**, cho tới khi chứng minh được proxy đáng tin đã thay thế.

## 9. Thiết kế edge Nginx: tạo header tin cậy thay vì chuyển tiếp nguyên trạng

Giả định trong ví dụ này:

- Edge Nginx là điểm nhận **HTTPS public trực tiếp từ client**.
- Edge có IP nội bộ `10.0.0.10` và chuyển tới origin `10.0.0.20:8080`.
- Chỉ một hostname public `api.example.test` được phép.
- Không có CDN hoặc proxy khác trước edge; nếu có, phải điều chỉnh logic xác định IP.

Đoạn sau thuộc context `http` tại **edge** (certificate chỉ là đường dẫn minh họa):

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;

    location / {
        proxy_pass http://10.0.0.20:8080;
        proxy_http_version 1.1;

        # Host/origin do edge xác nhận, không chuyển Host lạ.
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Edge là proxy đầu tiên nên không giữ chuỗi IP do client tự khai.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Loại bỏ các header khác có thể bị backend nhầm là nguồn tin cậy.
        proxy_set_header Forwarded "";
        proxy_set_header X-Original-URL "";
        proxy_set_header X-Rewrite-URL "";
        proxy_set_header X-Authenticated-User "";
    }
}
```

Khi `proxy_set_header` được đặt với giá trị rỗng, header tương ứng không được gửi sang upstream qua `proxy_pass`. Các header bị xóa ở đây chỉ là **ví dụ minh họa những tên mà backend giả định có thể sử dụng**; cần kiểm kê đúng header mà hệ thống thật tiêu thụ.

Cấu hình này bảo vệ một trust boundary với điều kiện **edge là điểm vào bắt buộc**. Nếu client có thể kết nối thẳng `10.0.0.20:8080` hoặc backend, người gọi có thể bỏ qua mọi bước xóa/ghi đè ở edge. Cần firewall/security group/network policy hoặc xác thực giữa các dịch vụ để bảo vệ origin.

### 9.1. Vì sao không mặc định dùng $proxy_add_x_forwarded_for ở edge đầu tiên?

Cấu hình phổ biến:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

**Không tự xóa đầu vào giả**: nó giữ chuỗi client gửi rồi nối thêm `$remote_addr`. Cấu hình này có thể phù hợp nếu toàn bộ chuỗi downstream đã được thiết kế diễn giải theo trusted proxy chain; nhưng sẽ rủi ro với ứng dụng chỉ lấy XFF đầu tiên.

Khi edge là proxy đầu tiên, việc `proxy_set_header X-Forwarded-For $remote_addr;` thường đơn giản hơn và tránh cho backend phải chọn giữa nhiều phần tử không được kiểm chứng. Trong topology nhiều proxy, cần một chiến lược nhất quán từ ingress đầu tiên cho tới backend.

### 9.2. Header proxy_set_header có quy tắc kế thừa theo nhóm

Xét:

```nginx
http {
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header Host api.example.test;

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Vì `location /api/` đã có **một** `proxy_set_header` riêng, nó không kế thừa nguyên tập `proxy_set_header` ở `http` theo quy tắc truyền thống. Backend có thể nhận Host và X-Forwarded-Proto khác dự kiến, hoặc thấy giá trị client ban đầu nếu không bị ghi đè.

**Đặt đầy đủ bộ header cần thiết tại location**, hoặc include snippet tương ứng ngay tại đó. Không chỉ kiểm tra header mới thêm; cần đo cả những header quan trọng đã có trước.

## 10. Nginx origin: dùng realip với edge cụ thể rồi chuyển tiếp IP sạch

Tiếp theo là **Nginx origin**, không phải edge. Giả sử origin chỉ có thể nhận kết nối từ edge `10.0.0.10` qua mạng đã được bảo vệ.

```nginx
# Đoạn đặt trong http {} của Nginx origin.
set_real_ip_from 10.0.0.10/32;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

log_format trusted_ip_trace
    'effective=$remote_addr peer=$realip_remote_addr '
    'xff="$http_x_forwarded_for" '
    'xfp="$http_x_forwarded_proto" '
    'host="$host" status=$status upstream="$upstream_addr"';

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/trusted-ip-trace.log trusted_ip_trace;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Host api.example.test;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Chỉ gán cứng https nếu edge đã chuẩn hóa
        # và origin này chỉ phục vụ HTTPS công khai.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header X-Forwarded-Port 443;

        proxy_set_header Forwarded "";
    }
}
```

Với edge đặt XFF bằng IP client đã quan sát, origin chỉ tin IP edge, rồi realip đặt `$remote_addr` thành client hiệu lực. Khi origin chuyển tiếp vào backend, nó lại **tạo header từ IP hiệu lực đã xác định**, thay vì mù quáng đưa XFF nguyên bản.

Giới hạn và giả định:

- `10.0.0.10` phải là **địa chỉ peer edge thực** tại socket origin, không chỉ là một tên được ghi trong header.
- Chỉ tin edge chưa đủ nếu một máy khác có thể giả mạo nguồn mạng hoặc kết nối origin trực tiếp.
- Nếu origin có nhiều nguồn ingress hợp lệ, cần định nghĩa rõ danh sách và chính sách của từng nguồn; không gán cứng HTTPS cho traffic public HTTP.
- `$realip_remote_addr` có ý nghĩa khi realip thay thế địa chỉ; nếu không có sự thay thế, giá trị có thể rỗng hoặc không biểu diễn thứ bạn đang mong đợi.
- Backend dùng `X-Forwarded-For` như nguồn IP phải được cấu hình **chỉ tin Nginx origin**, không phải mọi client.
- Nếu định dùng `limit_req` ở origin theo IP client, `$binary_remote_addr` sẽ gắn với **IP hiệu lực sau realip** khi cấu hình đúng; phải kiểm tra traffic thực và chuỗi trust.

Việc cấu hình một trusted peer trong realip **không tự xác thực HTTP request**. Quyền truy cập endpoint và danh tính user vẫn phải được kiểm tra ở ứng dụng.

## 11. Trường hợp nhiều hop: CDN → edge → origin

Một topology phức tạp hơn:

```mermaid
flowchart LR
    C["Client"] --> CDN["CDN đã được xác thực"]
    CDN --> E["Edge Nginx"]
    E --> O["Origin Nginx"]
    O --> B["Backend"]
```

Bây giờ `$remote_addr` tại edge ban đầu có thể là **IP CDN**, không phải client. Nếu edge xóa XFF và gán bằng `$remote_addr` mà không xét trường hợp này, app cuối sẽ thấy IP CDN.

Quy trình đúng về mặt thiết kế:

1. Xác minh request đến edge thực sự có **peer thuộc mạng CDN được tin cậy**. Nên có bảo vệ mạng/đường riêng hoặc cơ chế xác thực giữa CDN và edge.
2. CDN phải tạo/ghi đè đúng header IP client theo giao ước của provider; tuyệt đối không tin giá trị client gửi một cách nguyên vẹn.
3. Edge cấu hình realip **chỉ tin địa chỉ CDN hợp lệ**, dùng header được provider xác nhận và xác minh `$remote_addr` hiệu lực.
4. Edge chuyển tiếp một IP đã được xác nhận tới origin, hoặc một chain có quy tắc rõ ràng.
5. Origin chỉ tin edge trực tiếp và có cấu hình realip phù hợp.
6. Backend chỉ tin origin; mọi hop còn lại không được tự nhận là proxy được tin cậy.

Đừng tự suy rằng header `CF-Connecting-IP`, `True-Client-IP` hoặc `X-Client-IP` là đúng chỉ vì có tên đặc biệt. Một header do CDN cung cấp cũng có thể **bị client gửi giả** nếu hệ thống cho phép bypass CDN hoặc edge không kiểm tra peer.

### 11.1. real_ip_recursive trong chuỗi nhiều proxy

Giả sử một origin nhận:

```text
Peer trực tiếp: 10.0.0.10 (edge)
X-Forwarded-For: 192.0.2.77, 203.0.113.24, 10.0.0.30
                                   │            └─ proxy trung gian tin cậy
                                   └────────────── client không tin cậy
```

Nếu danh sách `set_real_ip_from` bao gồm **đúng** những proxy mà chuỗi này đi qua và `real_ip_recursive on`, Nginx tìm **địa chỉ không tin cậy cuối cùng** khi đi từ phải sang trái. Tuy nhiên, kết quả vẫn phụ thuộc việc từng hop có thực sự thêm đúng IP peer được quan sát hay chỉ chuyển lại giá trị cũ.

Không có phép tính “cứ lấy phần tử thứ nhất, thứ hai hoặc thứ ba” đúng cho mọi mạng. Số hop và danh sách trusted peers có thể thay đổi khi thêm CDN, proxy hoặc service mesh. Cần sở hữu và kiểm thử cấu hình trust chain như một phần thiết kế hệ thống.

## 12. Forwarded chuẩn RFC, PROXY protocol và các header của provider

### 12.1. Forwarded không phải nhãn tin cậy

Header `Forwarded` theo RFC 7239 có dạng đại khái:

```http
Forwarded: for=203.0.113.24;proto=https;host=api.example.test
```

Nó có thể chứa nhiều phần tử, tham số `by`, địa chỉ IPv6, dấu ngoặc kép và quy tắc escape khác nhau. Đây vẫn là **HTTP header do phía gửi có thể đặt**. Không nên cố dùng một regex đơn giản để rút IP/hostname rồi coi kết quả là đã xác thực.

Nếu ứng dụng hỗ trợ `Forwarded`, cần quy định **ưu tiên giữa Forwarded và X-Forwarded-\***, lọc dữ liệu client gửi ở ingress, và kiểm tra framework có đọc cả hai theo quy tắc gây xung đột hay không.

### 12.2. PROXY protocol khác hoàn toàn với XFF

Một số load balancer có thể truyền thông tin peer qua **PROXY protocol** tại đầu kết nối TCP, thay vì qua HTTP header. Trên Nginx hỗ trợ, mô hình có thể dùng:

```nginx
# Minh họa cho một listener CHỈ nhận kết nối
# từ load balancer có cấu hình gửi PROXY protocol.
server {
    listen 8080 proxy_protocol;

    # Trong context phù hợp khi dùng ngx_http_realip_module:
    # real_ip_header proxy_protocol;
    # set_real_ip_from 10.0.0.10/32;
}
```

PROXY protocol không phải bằng chứng danh tính tự động. Nếu listener nhận bất kỳ client Internet nào và tin dữ liệu PROXY protocol mà client tự gửi, thông tin nguồn vẫn có thể bị giả. Chỉ dùng trên kênh/chặng đã được bảo vệ và đảm bảo cả sender/receiver thống nhất dùng PROXY protocol, nếu không sẽ lỗi kết nối/giao thức.

### 12.3. WebSocket và gRPC cần phân biệt module

Với WebSocket HTTP/1.1, Nginx thường cần cấu hình `Upgrade`/`Connection` khi reverse proxy; các trường này có vai trò **hop-by-hop**, khác header định danh IP. Không nên xóa/ghi đè tùy tiện mọi header ở một location mới mà làm hỏng WebSocket.

Với `grpc_pass`, Nginx dùng cơ chế như `grpc_set_header` cho các request header gRPC; đừng sao chép máy móc một snippet `proxy_set_header` rồi cho rằng nó áp dụng cho gRPC. Dù protocol khác, nguyên tắc nguồn tin cậy của metadata danh tính, scheme và IP vẫn tương tự.

## 13. Ảnh hưởng trực tiếp đến bảo mật và hiệu năng

### 13.1. Bypass rate limit và làm sai báo cáo IP

Giả sử cấu hình limiter dựa trên client IP hiệu lực:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=client_rate:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=client_rate burst=10 nodelay;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Nếu realip **không bật** ở origin sau edge, nhiều client có thể bị xem như **một IP edge**, dẫn tới rate limit chung, gây khóa nhầm người dùng. Nếu realip **tin toàn bộ Internet** hoặc backend tự lấy phần đầu XFF do client đặt, kẻ tấn công có thể thay giá trị header giữa các request để làm lệch các quota dựa trên IP.

Limiter theo IP cũng không phải công cụ chống tấn công hoàn chỉnh: người dùng có thể đi qua NAT chung, mạng di động thay IP, hoặc bot có nhiều IP. Kết hợp với xác thực, user/API key, quota, phân tích traffic và bảo vệ edge phù hợp.

### 13.2. Bypass ACL hoặc tạo quyết định quyền sai

```nginx
# Ví dụ kiểm soát access ở một location.
location /internal-reports/ {
    allow 192.0.2.0/24;
    deny all;
    proxy_pass http://127.0.0.1:9000;
}
```

Quy tắc `allow`/`deny` hoạt động với IP client Nginx hiểu ở giai đoạn kiểm tra. Nếu `$remote_addr` đã bị thay bằng XFF giả qua cấu hình realip sai, một người ngoài có thể bị đánh giá là thuộc dải được phép.

Đừng dùng dải `192.0.2.0/24` làm whitelist thật — đây là ví dụ phục vụ tài liệu. Trong hệ thống thực, chỉ whitelist những dải cần thiết và không coi IP whitelist là đủ thay thế authentication/authorization, đặc biệt với dữ liệu nhạy cảm.

### 13.3. Cache poisoning, redirect và cookie

Một backend có thể đưa Host/Proto chưa xác minh vào `Location`, `Set-Cookie`, link tuyệt đối hoặc cache key. Khi có cache chia sẻ, response được tạo từ hostname giả có thể bị cache sai phạm vi; quy tắc cache phải xét Host, authorization, cookie và sự khác nhau giữa tenant.

`proxy_redirect` có thể sửa **một số Location/Refresh từ upstream** nhưng không làm header client trở nên đáng tin, không sửa mọi URL trong HTML/JSON và không sửa logic tạo password reset email của ứng dụng. Giải pháp chính là **chuẩn hóa hostname/public origin ở ingress** và giới hạn những host app được phép chấp nhận.

### 13.4. Logging cũng có thể bị đánh lừa

Nếu log in `$http_x_forwarded_for` và xem đó là “IP thật”, một attacker có thể làm báo cáo cho thấy dải IP sai. Log nên phân biệt:

- **peer trực tiếp** mà Nginx kết nối tới;
- **effective IP** sau realip;
- **raw forwarded chain** để điều tra (có đánh dấu là dữ liệu chưa tin);
- request ID do hệ thống tạo và ID từ upstream/backend.

Tránh ghi trực tiếp nhiều header tùy ý chứa thông tin nhạy cảm. Quy trình log cần lưu trữ, phân quyền và bảo vệ khỏi nhập nhằng format; nên dùng cấu trúc log rõ trường và escape phù hợp.

## 14. Lab tự chứa: chứng minh edge ghi đè header giả

Lab này dùng **hai server Nginx trên cùng máy**: server đầu tiên giả lập edge HTTP `:8080`, server thứ hai giả lập backend echo `127.0.0.1:9000`. Vì là lab HTTP nội bộ, header `X-Forwarded-Proto` do edge tạo mang giá trị `http`. Không có TLS và không cần chạy backend ứng dụng khác.

**Điều kiện:** hai cổng trống, đoạn cấu hình được đặt trong context `http` của Nginx thử nghiệm và chưa có virtual host khác tranh chấp cổng. Tránh áp dụng lab trực tiếp vào cấu hình production.

### 14.1. Backend echo để quan sát request header thực nhận

```nginx
server {
    listen 127.0.0.1:9000;
    server_name echo.internal;

    location = /debug {
        default_type text/plain;

        return 200 "backend_peer=$remote_addr\nhost=$host\nxff=$http_x_forwarded_for\nxri=$http_x_real_ip\nxfp=$http_x_forwarded_proto\nxfh=$http_x_forwarded_host\nxfport=$http_x_forwarded_port\nforwarded=$http_forwarded\n";
    }
}
```

Đây là một endpoint **chỉ dùng trong lab**. Không mở endpoint echo header ra Internet production: nó có thể bộc lộ thông tin mạng và giá trị request nhạy cảm. Các biến `$http_*` phản ánh header backend nhận; `backend_peer` là kết nối trực tiếp từ Nginx edge vào backend, không phải IP client.

### 14.2. Edge giả lập: chỉ chấp nhận một Host, làm sạch header

```nginx
server {
    listen 8080 default_server;
    server_name _;
    return 421;
}

server {
    listen 8080;
    server_name api.example.test;

    location = /debug {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Host api.example.test;

        # Lab edge nhận HTTP tại :8080.
        proxy_set_header X-Forwarded-Proto http;
        proxy_set_header X-Forwarded-Host api.example.test;
        proxy_set_header X-Forwarded-Port 8080;

        # Bỏ XFF/XRI do client gửi; dùng IP kết nối.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Không mang Forwarded hoặc các route override vào backend.
        proxy_set_header Forwarded "";
        proxy_set_header X-Original-URL "";
        proxy_set_header X-Rewrite-URL "";
    }
}
```

Hai `server` có cùng `listen 8080` nhưng khác `server_name`. Default server trả 421 cho hostname không khớp, còn server `api.example.test` cho phép lab echo. Nếu bạn dùng cổng khác hoặc IP khác, điều chỉnh lệnh curl tương ứng.

### 14.3. Thử giả mạo header

Kiểm tra cấu hình rồi reload bằng quy trình phù hợp instance lab:

```bash
sudo nginx -t
sudo nginx -s reload
```

Gửi request chứa nhiều header cố tình sai:

```bash
curl -i 'http://127.0.0.1:8080/debug' \
  -H 'Host: api.example.test' \
  -H 'X-Forwarded-For: 192.0.2.77' \
  -H 'X-Real-IP: 192.0.2.88' \
  -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 443' \
  -H 'Forwarded: for=192.0.2.77;proto=https;host=attacker.example'
```

Khi gọi từ chính máy Nginx qua loopback, body backend thường có dạng:

```text
backend_peer=127.0.0.1
host=api.example.test
xff=127.0.0.1
xri=127.0.0.1
xfp=http
xfh=api.example.test
xfport=8080
forwarded=
```

Nếu kết nối từ máy khác, `xff`/`xri` là IP mà edge thực sự thấy ở kết nối đó, không nhất thiết là `127.0.0.1`. Điều cần xác nhận là **giá trị giả `192.0.2.77`, `attacker.example` và `https` do client gửi không bị chuyển nguyên tới backend**.

Thử thêm một hostname không hợp lệ:

```bash
curl -i 'http://127.0.0.1:8080/debug' \
  -H 'Host: attacker.example'
```

Với cấu hình lab đã nạp chính xác, request này đi vào default server, dự kiến trả `421`, không gọi backend.

### 14.4. Thử biến thể dễ sai

| Thử nghiệm | Khi edge cấu hình đúng | Khi có lỗi |
| --- | --- | --- |
| Gửi XFF giả `192.0.2.77` | Backend thấy IP peer edge quan sát | Backend thấy XFF giả hoặc chuỗi chưa chuẩn hóa |
| Gửi X-Real-IP `127.0.0.1` | Backend nhận IP do edge đặt | Backend tin client tự nhận localhost |
| Gửi XFP `https` vào lab HTTP | Backend thấy `http` | Backend thấy `https` do client giả |
| Gửi XFH `attacker.example` | Backend thấy `api.example.test` | Redirect/link có thể mang domain attacker |
| Gửi `Forwarded: host=attacker.example` | Backend không nhận trường này | Framework đọc Forwarded gây xung đột với XFH |
| Gửi Host `attacker.example` | Default server từ chối | Request đi nhầm vào backend hoặc sinh redirect sai |
| Gọi backend trực tiếp ở `:9000` | Backend chỉ bind loopback, không mở Internet | Backend public nhận header giả, bypass edge |
| Chuyển edge từ XFF `$remote_addr` sang `$proxy_add_x_forwarded_for` | Phải phân tích chain đúng trước khi tin | App dùng phần tử đầu tiên và bị spoof |

Nếu một kết quả khác bảng, hãy xác nhận request có thực sự đi vào lab này, file cấu hình đã được include, chưa có proxy trung gian khác và lệnh curl không đi qua proxy HTTP của môi trường.

## 15. Quan sát thực tế: phân biệt dữ liệu gốc và dữ liệu đã diễn giải

Trong context `http` có thể tạo log chuyên để điều tra:

```nginx
log_format forwarded_trace
    'effective_ip=$remote_addr original_peer=$realip_remote_addr '
    'xff="$http_x_forwarded_for" xri="$http_x_real_ip" '
    'xfp="$http_x_forwarded_proto" xfh="$http_x_forwarded_host" '
    'host="$host" raw_host="$http_host" '
    'status=$status upstream="$upstream_addr" request_id="$request_id"';

access_log /var/log/nginx/forwarded-trace.log forwarded_trace;
```

Khi dùng realip, đối chiếu `effective_ip` với `original_peer`. Khi không bật hoặc không có sự thay thế realip, đừng suy rằng trường `original_peer` luôn có giá trị hữu ích.

Quy trình điều tra:

1. **Xác nhận lớp nhận traffic:** client đến edge hay origin? IP peer thực của kết nối là gì?
2. **Đọc cấu hình trust:** `set_real_ip_from` trỏ tới CIDR nào? Có tin một subnet quá rộng không? `real_ip_recursive` bật/tắt?
3. **Đối chiếu XFF:** mỗi phần tử do proxy nào thêm, có thể có giá trị client tự khai ở bên trái không?
4. **Kiểm tra edge ghi đè:** Host, XFH, XFP, X-Real-IP, XFF và các header nhận dạng có do edge tạo không?
5. **Xem backend:** backend đã dùng header nào để xác định IP/scheme/host, và framework có cấu hình trust proxy vượt mức không?
6. **Thử thay từng header từ client:** nếu app vẫn thay IP/user/hostname khi chỉ sửa header chưa tin, đó là tín hiệu cấu hình cần xem lại.
7. **Kiểm tra đường bypass:** origin/backend có thể truy cập trực tiếp hoặc từ pod/service khác không?

`nginx -T` cho biết cấu hình Nginx thực sự đã nạp; `nginx -t` kiểm tra cú pháp và một số điều kiện nạp cấu hình. Cả hai **không thay thế phép kiểm tra bảo mật đầu cuối**.

## 16. Sự cố thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng xác minh / xử lý |
| --- | --- | --- |
| Backend log toàn bộ user thành IP edge | Origin không khôi phục client IP hoặc edge không truyền IP | Kiểm tra XFF từ edge, realip và trusted hop |
| Backend nhận IP `127.0.0.1` khi client ngoài gửi XRI giả | Backend tin `X-Real-IP` do client gửi, edge không ghi đè | Xóa/ghi đè XRI tại edge, hạn chế bypass |
| Rate limiting bị vượt bằng cách thay XFF | App hoặc realip tin dữ liệu XFF giả | Kiểm tra thuật toán đọc IP, trust proxy và limiter key |
| `allow`/`deny` theo IP cho phép người không hợp lệ | `$remote_addr` bị đổi qua realip tin quá rộng | Thu hẹp `set_real_ip_from`, bảo vệ mạng và xác thực |
| Nginx origin luôn thấy IP proxy nhưng realip bật | Sai `real_ip_header`, peer không nằm trong trusted list, header không được truyền | Xem peer thực và dữ liệu XFF thực nhận |
| Backend cho rằng HTTP request là HTTPS | Client giả XFP hoặc upstream tin sai header | Chuẩn hóa XFP tại edge, bảo vệ origin |
| Backend luôn tạo HTTP redirect dù public HTTPS | Proxy trung gian ghi đè XFP thành `$scheme=http` | Giữ scheme public đáng tin xuyên các hop |
| Link reset mật khẩu trỏ tới domain ngoài | Host/XFH từ client được đưa vào URL | Canonical origin, trusted hosts, edge ghi đè |
| App tin `X-Authenticated-User: admin` | Header nhận dạng đi từ client qua mà không xác thực | Chặn/xóa tại ingress, sinh identity header bởi gateway xác thực |
| Backend nhìn thấy Forwarded và XFH mâu thuẫn | Không quy định một nguồn sự thật hoặc chưa lọc header | Định nghĩa ưu tiên và chuẩn hóa tại edge |
| WAF/rate limit tại edge có tác dụng nhưng gọi origin vẫn vào được | Origin có public/bypass path | Network policy/firewall/mTLS và xác thực tại origin |
| Đổi `proxy_set_header` trong location làm mất Host/XFP | Không kế thừa nhóm header từ context cha | Đặt đủ header trong location hoặc include snippet |
| IP thật đứng cuối XFF nhưng app lấy phần tử đầu | App không hiểu trusted proxy chain | Gửi IP sạch hoặc cấu hình trust proxy theo topology |
| Sau thêm CDN, app log IP CDN thay vì client | Edge dùng `$remote_addr` là IP CDN, chưa tin CDN đúng cách | Xác minh CDN nguồn, điều chỉnh realip và chuỗi forwarding |
| API WebSocket/gRPC lỗi sau “dọn header” | Xóa cả header giao thức/đặt sai module directive | Tách header danh tính khỏi Upgrade/metadata, kiểm tra cấu hình protocol |
| Log chứa IP nhưng không phân biệt có bị spoof không | Chỉ ghi raw XFF | Log thêm peer và effective IP, review trust cấu hình |

## 17. Bài tập vận dụng và đáp án

**Câu 1.** Client thật có IP `203.0.113.24` và gửi `X-Forwarded-For: 192.0.2.77`. Edge trực tiếp nhận client và đặt `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`. Header gửi origin là gì?

**Đáp án:** Thường là `X-Forwarded-For: 192.0.2.77, 203.0.113.24`. Phần đầu có thể bị client tự khai; không lấy mặc định nó làm IP thật.

**Câu 2.** Nếu edge là proxy đầu tiên và thay bằng `proxy_set_header X-Forwarded-For $remote_addr;`, client giả XFF như trên còn tới origin không?

**Đáp án:** Không, nếu request thực sự đi qua edge và edge đã ghi đè đúng. Origin nhận IP edge quan sát từ kết nối; cần bảo vệ origin khỏi bypass.

**Câu 3.** Vì sao `set_real_ip_from 0.0.0.0/0;` nguy hiểm trên listener public?

**Đáp án:** Nó cho phép mọi peer được xem là proxy tin cậy. Header XFF do client tự gửi có thể ảnh hưởng `$remote_addr` và các quyết định IP-based.

**Câu 4.** Một origin nhận HTTP từ edge TLS và đọc `$scheme=http`. Vậy có thể dựa vào `X-Forwarded-Proto: https` do bất kỳ client gửi trực tiếp để biết HTTPS public không?

**Đáp án:** Không. Chỉ tin XFP khi được một edge đã xác thực tạo/ghi đè và origin không bị bypass; hoặc dùng HTTPS public cố định nếu hợp đồng hệ thống chỉ có HTTPS.

**Câu 5.** Backend tạo `https://$http_x_forwarded_host/reset?token=...`. Nếu client có thể đặt XFH, rủi ro?

**Đáp án:** Có thể tạo link đặt lại mật khẩu đến domain do attacker kiểm soát. Cần canonical origin/hostname allowlist và xác thực nguồn forwarded host.

**Câu 6.** Sau khi Nginx dùng realip, `$remote_addr` có luôn là IP peer của socket không?

**Đáp án:** Không. Nó có thể là IP client **hiệu lực sau thay thế**. Dùng `$realip_remote_addr` và cấu hình trust để biết peer ban đầu khi realip có thay đổi.

**Câu 7.** Tại sao cấu hình `proxy_set_header Host api.example.test;` ở `http` có thể mất hiệu lực sau khi thêm `proxy_set_header X-Request-ID $request_id;` tại `location`?

**Đáp án:** Nhóm `proxy_set_header` có quy tắc kế thừa đặc thù: location có khai báo nhóm riêng không tự kế thừa nguyên tập ở cấp cha. Cần khai báo/include đủ trường cần thiết trong location.

**Câu 8.** Có CDN đứng trước edge. Edge đặt XFF bằng `$remote_addr` mà không có cấu hình realip cho CDN. Backend thấy IP ai?

**Đáp án:** Thường thấy IP CDN, không phải client. Cần xác minh CDN nguồn và khôi phục client IP từ chuỗi proxy đáng tin trước khi truyền tiếp.

**Câu 9.** `Forwarded: for=127.0.0.1;proto=https` có an toàn hơn `X-Forwarded-For: 127.0.0.1` nếu client tự gửi không?

**Đáp án:** Không. Khác chuẩn biểu diễn nhưng vẫn là header do client kiểm soát nếu ingress không chuẩn hóa.

**Câu 10.** Một ứng dụng chỉ cho admin truy cập nếu `X-User-Role: admin`. Edge không loại bỏ header do client gửi. Hậu quả?

**Đáp án:** Client có thể tự khai quyền admin. Phải thiết kế authentication/authorization thật, chỉ truyền identity assertion từ gateway đã xác thực và chặn bypass.

**Câu 11.** Nginx origin dùng `limit_req_zone $binary_remote_addr` và không bật realip sau edge. Nhiều user có thể ảnh hưởng lẫn nhau thế nào?

**Đáp án:** Tất cả có thể bị giới hạn chung theo IP edge. Muốn rate limit theo IP client, phải phục hồi IP một cách đáng tin; hạn chế quá tin XFF.

**Câu 12.** Vì sao việc chỉ đọc header ở `curl -i` từ client chưa đủ chứng minh backend nhận XFF sạch?

**Đáp án:** Forwarded headers là **request header ở chặng proxy → backend**, không nhất thiết xuất hiện trong response. Cần backend echo/log request nhận được hoặc trace tại upstream.

## 18. Checklist bảo vệ thông tin IP/Host/Scheme khi triển khai

1. **Vẽ sơ đồ các hop** từ client đến CDN, edge, Nginx origin và backend; ghi rõ TLS kết thúc ở đâu.
2. **Xác định nguồn sự thật** cho IP client, scheme và hostname public; đừng cho nhiều header mâu thuẫn cùng quyết định.
3. **Giới hạn đường truy cập origin** để client không vượt qua proxy đã chuẩn hóa header.
4. **Liệt kê proxy được tin** bằng đúng IP/CIDR cần thiết; tránh `0.0.0.0/0` và mạng private quá rộng.
5. **Chuẩn hóa ở ingress**: xóa hoặc ghi đè XFF, X-Real-IP, XFP, XFH, Forwarded và header nhận dạng mà backend có sử dụng.
6. **Chọn quy tắc XFF phù hợp topology**: IP đơn đã xác minh ở edge đầu tiên hoặc chain có thuật toán trust rõ ràng; không mặc định phần tử đầu tiên đúng.
7. **Đồng bộ cấu hình application framework**: trusted proxy/host, canonical URL, IP parser, authentication và redirect/cookie logic.
8. **Kiểm tra kế thừa `proxy_set_header`** ở mỗi `location` để không làm mất các trường quan trọng.
9. **Giữ nguyên yêu cầu của protocol**: xử lý WebSocket Upgrade, gRPC metadata và các header hop-by-hop theo đúng module, không lọc mù quáng.
10. **Test bằng giá trị giả** ở header XFF/XRI/XFP/XFH/Host/Forwarded; kiểm tra backend thực nhận, không chỉ status HTTP.
11. **Theo dõi log đa lớp** gồm peer thực, IP hiệu lực, XFF thô, scheme, Host, upstream và request ID; bảo vệ dữ liệu log.
12. **Thử đường bypass** và nhiều proxy hop, sau đó kiểm tra lại rate limiting, IP ACL, login/reset URL, cache và redirect.

**Kết luận:** `X-Forwarded-For`, `X-Real-IP`, `X-Forwarded-Proto` và `X-Forwarded-Host` là **phương tiện truyền thông tin giữa các proxy**, không phải chữ ký xác thực. An toàn chỉ xuất hiện khi bạn kiểm soát **ai được phép gửi**, **proxy có ghi đè đúng dữ liệu hay không** và **backend diễn giải theo danh sách trust nào**. Giữ được ranh giới này sẽ giúp Nginx reverse proxy hoạt động đúng qua TLS edge, upstream, load balancing và các lớp bảo vệ mà không biến header do client tự khai thành bằng chứng định danh.

## Tài liệu tham khảo

- [Nginx — ngx_http_realip_module: set_real_ip_from, real_ip_header, real_ip_recursive](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Nginx — ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
