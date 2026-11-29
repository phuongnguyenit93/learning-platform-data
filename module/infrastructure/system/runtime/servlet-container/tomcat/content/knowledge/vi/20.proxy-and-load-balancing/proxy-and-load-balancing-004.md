# Forwarded, X-Forwarded-* và nguy cơ giả mạo header

Khi Apache Tomcat nằm sau Nginx, Apache HTTP Server, ingress controller, WAF hoặc load balancer, kết nối TCP mà Tomcat nhận được thường đến từ **reverse proxy**, không đến trực tiếp từ trình duyệt. Nếu ứng dụng chỉ đọc địa chỉ IP, giao thức và hostname của kết nối backend, nó có thể hiểu nhầm rằng người dùng ở IP của proxy, truy cập qua HTTP và dùng hostname nội bộ. Để chuyển ngữ cảnh từ request gốc đến backend, các proxy thường dùng header như `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` và `X-Forwarded-Host`.

Các header này giúp ứng dụng ghi log đúng IP, tạo redirect HTTPS và đánh giá URL public. Nhưng **giá trị header không tự có tính xác thực**: client HTTP có thể gửi một giá trị `X-Forwarded-For` bất kỳ nếu proxy không xóa hoặc kiểm soát nó. Tin nhầm header có thể dẫn đến vượt IP allowlist, né rate limit, giả mạo địa chỉ audit, poisoning URL khôi phục mật khẩu, redirect sai host và chính sách cookie/TLS không nhất quán.

Bài học này trình bày cấu trúc và ý nghĩa của các header proxy, cách xác định **chuỗi proxy đáng tin cậy**, cấu hình `RemoteIpValve` của Tomcat, nguyên tắc sanitize ở biên mạng, các kịch bản tấn công và quy trình kiểm thử an toàn trước production.

## 1. Vì sao cần header chuyển tiếp?

Trong triển khai trực tiếp:

```mermaid
flowchart LR
    CLIENT["Browser<br/>198.51.100.24"]
    TOMCAT["Tomcat HTTPS :8443"]
    CLIENT -->|"TLS và HTTP trực tiếp"| TOMCAT
```

Tomcat thấy kết nối từ IP của client và có thể biết request đang đi qua TLS trực tiếp. Trong triển khai có reverse proxy:

```mermaid
flowchart LR
    CLIENT["Browser<br/>198.51.100.24"]
    EDGE["Reverse proxy<br/>203.0.113.10"]
    TOMCAT["Tomcat HTTP<br/>127.0.0.1:8080"]
    CLIENT -->|"HTTPS :443"| EDGE
    EDGE -->|"HTTP :8080"| TOMCAT
```

Tomcat nhìn kết nối mạng đến từ proxy, còn HTTPS đã kết thúc ở proxy. Nếu không có cơ chế tái tạo ngữ cảnh request gốc, ứng dụng có thể nhận:

| Thông tin | Client thực tế | Tomcat nhìn thấy trên backend khi chưa cấu hình |
|---|---|---|
| IP nguồn | `198.51.100.24` | `127.0.0.1` hoặc IP proxy |
| Giao thức public | HTTPS | HTTP |
| Cổng public | 443 | 8080 |
| Hostname public | `app.example.test` | Có thể là host nội bộ hoặc tên mà proxy chuyển |
| URL cho redirect | `https://app.example.test/...` | Có thể tạo `http://backend:8080/...` |

Để truyền thông tin đúng, proxy có thể đưa thêm metadata. Nhưng việc **header hiện diện** và việc **header đáng tin cậy** là hai vấn đề riêng: phải chứng minh header do proxy được kiểm soát tạo ra chứ không phải client tự khai.

## 2. Hai họ header: Forwarded chuẩn và X-Forwarded-* phổ biến

Có hai cách biểu diễn thường gặp:

- **`Forwarded`:** header được chuẩn hóa bởi RFC 7239, cho phép khai báo nhiều tham số trong từng phần tử.
- **`X-Forwarded-*`:** tập header truyền thống, phổ biến trong proxy, gateway và các hệ thống ứng dụng; cú pháp/semantics của từng biến thể không hoàn toàn đồng nhất giữa các sản phẩm.

Ví dụ tương ứng:

```http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test
```

```http
X-Forwarded-For: 198.51.100.24
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.test
X-Forwarded-Port: 443
```

Cả hai mô tả thông tin request gốc theo cách proxy cung cấp. **Không nên tự động tin cả hai rồi ghép các trường tùy ý**: hai bộ có thể mâu thuẫn do cấu hình, do nhiều hop hoặc do client gửi giá trị giả. Hệ thống cần một nguồn sự thật, một chính sách xử lý và cách bỏ/ghi đè giá trị không đáng tin cậy ở edge.

## 3. RFC 7239 Forwarded: cú pháp và ý nghĩa tham số

Một phần tử `Forwarded` có thể chứa các cặp key=value phân tách bằng dấu chấm phẩy:

| Tham số | Mục đích |
|---|---|
| `for` | Định danh nút đã gửi request đến proxy, thường là IP của client/hop trước |
| `by` | Định danh giao diện/nút proxy tiếp nhận request |
| `host` | Giá trị host mà proxy nhận từ request |
| `proto` | Giao thức client dùng khi đến proxy, ví dụ `https` |

Ví dụ:

```http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test
```

Khi request qua nhiều proxy, các phần tử có thể được nối bằng dấu phẩy:

```http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test,
           for=203.0.113.10;by=192.0.2.20;proto=http
```

Đây là ví dụ dòng header được xuống dòng cho dễ đọc; trong HTTP thực, nhiều hop thường được biểu diễn trên cùng một field value hoặc nhiều field line được xử lý theo quy tắc HTTP, **không** dựa vào việc tự chèn line folding lỗi thời.

Các điểm dễ sai:

- Không phải phần tử nào cũng có đủ bốn tham số.
- Giá trị tên/địa chỉ có thể được đặt trong dấu ngoặc kép theo cú pháp chuẩn.
- IPv6 và giá trị có port cần dạng quoted phù hợp, ví dụ `for="[2001:db8::1]"` hoặc `for="[2001:db8::1]:4711"`.
- RFC cho phép các định danh như `unknown` và obfuscated identifier; không phải mọi `for` đều là IP có thể dùng cho allowlist.
- Tên header không phân biệt chữ hoa/thường theo HTTP, nhưng tên/giá trị có ngữ nghĩa và cú pháp riêng.

**Forwarded là định dạng metadata, không phải chữ ký số.** Một chuỗi đúng RFC vẫn có thể là dữ liệu do attacker tự tạo.

## 4. X-Forwarded-For: danh sách các hop

`X-Forwarded-For` (XFF) thường chứa các giá trị IP phân tách bằng dấu phẩy:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.10
```

Một cách hiểu phổ biến: bên trái là địa chỉ client đầu chuỗi, các mục sau là những hop proxy đã thêm. Nhưng ý nghĩa đó **chỉ đáng tin nếu biết từng hop xử lý header thế nào**.

Giả sử request đi qua hai proxy:

```mermaid
flowchart LR
    C["Client<br/>198.51.100.24"]
    E["Edge proxy<br/>203.0.113.10"]
    I["Internal proxy<br/>192.0.2.20"]
    T["Tomcat backend"]
    C --> E --> I --> T
```

Nếu edge tạo thông tin từ kết nối thật và internal proxy thêm đúng địa chỉ hop, Tomcat có thể nhận:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.10
```

Nhưng client hoàn toàn có thể gửi:

```http
X-Forwarded-For: 10.1.2.3
```

Nếu edge chỉ **nối thêm** IP thật thay vì xóa header client cung cấp, chuỗi backend có thể thành:

```http
X-Forwarded-For: 10.1.2.3, 198.51.100.24
```

Ở đây `10.1.2.3` là **giá trị giả** được client khai báo, không phải IP đã được edge xác minh. Một ứng dụng chỉ lấy phần tử đầu sẽ bị đánh lừa.

## 5. Vì sao không được lấy phần tử đầu tiên của XFF?

Nhiều ví dụ code thiếu an toàn sử dụng phương pháp:

```java
String xff = request.getHeader("X-Forwarded-For");
String ip = xff == null ? request.getRemoteAddr()
                        : xff.split(",")[0].trim();
```

Đoạn này **không nên sử dụng cho quyết định bảo mật**. Nó mặc định trường đầu là IP client chân thực, nhưng attacker có thể điều khiển trường đó nếu một proxy upstream giữ nguyên header mà client gửi.

Các hệ quả:

- Bypass IP allowlist nếu attacker tự ghi IP nội bộ/được phép.
- Tránh rate limit nếu hệ thống đếm theo IP giả mạo.
- Tạo audit log với nguồn truy cập không chính xác.
- Phát sinh quyết định geo/anti-abuse sai.
- Gắn các hành vi đáng ngờ vào IP của người vô tội.

Phân tích đúng phụ thuộc vào **danh sách trusted proxy, topology và cách từng proxy sửa XFF**. Không có một biểu thức `split(",")[0]` nào luôn đúng cho mọi hệ thống.

## 6. Quy tắc trust chain: bắt đầu từ kết nối thật

Quy tắc căn bản là xác định địa chỉ nguồn TCP thực tế trước, rồi mới xử lý metadata do proxy cung cấp.

Một thuật toán mang tính khái niệm:

1. Lấy IP peer trực tiếp của kết nối đến Tomcat (trước khi áp dụng forwarded header).
2. Nếu peer **không thuộc tập proxy đáng tin**, không dùng XFF của request để ghi đè IP client.
3. Nếu peer đáng tin, đọc chuỗi hop XFF đã được xử lý theo policy của proxy.
4. Xét từ phải sang trái, bỏ qua các địa chỉ proxy thuộc tập tin cậy theo thiết kế.
5. Dừng tại hop **không tin cậy gần nhất**; đó là địa chỉ có thể được xem là nguồn client tại ranh giới tin cậy.
6. Nếu dữ liệu sai định dạng, thiếu hoặc mâu thuẫn, xử lý theo chính sách phòng thủ đã định, không tự đoán IP.
7. Giữ IP socket peer gốc cho quan sát/audit của lớp hạ tầng nếu cần.

```mermaid
flowchart TD
    PEER["Socket peer của Tomcat"]
    TRUST{"Peer có nằm trong trusted proxies?"}
    RAW["Không dùng forwarded header cho quyết định bảo mật"]
    CHAIN["Phân tích XFF theo policy"]
    RIGHT["Duyệt từ phải sang trái"]
    HOP{"Hop hiện tại có đáng tin?"}
    SKIP["Bỏ qua proxy đáng tin"]
    CLIENT["Chọn hop không tin cậy gần nhất"]
    BAD["Thiếu dữ liệu hợp lệ: fallback/deny theo policy"]
    PEER --> TRUST
    TRUST -->|"Không"| RAW
    TRUST -->|"Có"| CHAIN --> RIGHT --> HOP
    HOP -->|"Có"| SKIP --> HOP
    HOP -->|"Không"| CLIENT
    RIGHT -->|"Không còn hop hợp lệ"| BAD
```

Đây là mô hình giải thích, **không phải bộ parser RFC Forwarded/XFF hoàn chỉnh**. Một hệ thống production cần dùng implementation đã được kiểm chứng, xử lý IPv6, nhiều header field line, số hop tối đa, định dạng và các trường hợp không rõ nguồn gốc.

## 7. internalProxies và trustedProxies của Tomcat

Tomcat cung cấp `org.apache.catalina.valves.RemoteIpValve` để diễn giải các header đại diện ngữ cảnh request khi backend ở sau proxy.

Hai nhóm cần phân biệt:

- **`internalProxies`:** các proxy nội bộ được nhận diện theo regex; trong quá trình xử lý chuỗi địa chỉ, các hop nội bộ thường được bỏ khỏi danh sách proxy đã đi qua.
- **`trustedProxies`:** các proxy được chấp nhận là đáng tin nhưng có thể được giữ lại trong thông tin proxy header để audit theo semantics của Valve.

Tomcat xử lý chuỗi địa chỉ theo mô hình tin cậy, không đơn thuần chọn IP đầu tiên. Các tên thuộc tính, mặc định và hành vi chính xác phải được kiểm tra theo nhánh Tomcat đang chạy.

**Cẩn trọng với mặc định:** các bản Tomcat có thể cấu hình mặc định `internalProxies` bao gồm những dải địa chỉ private/loopback khá rộng. Một địa chỉ private không tự chứng minh một máy là reverse proxy được quản trị. Trên mạng nhiều tenant, container bridge, VPN hoặc Kubernetes, cần xem xét **thu hẹp danh sách thành các peer proxy thực sự đáng tin**.

Thuộc tính `internalProxies` và `trustedProxies` dùng **biểu thức chính quy (regex)**, không phải cú pháp CIDR trừ khi version/tính năng cụ thể có hỗ trợ khác. Đừng đặt `10.0.0.0/8` rồi mặc định đó là khai báo subnet hợp lệ của hai thuộc tính này.

## 8. Cấu hình RemoteIpValve minh họa cho một proxy loopback

Giả sử Nginx chạy **cùng máy** với Tomcat, proxy tiếp nhận request HTTPS từ Internet, còn Tomcat chỉ nghe `127.0.0.1:8080`.

Ví dụ trong `server.xml`, đặt Valve dưới Engine:

```xml
<Engine name="Catalina" defaultHost="localhost">

    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           protocolHeaderHttpsValue="https"
           internalProxies="127\.0\.0\.1|::1|0:0:0:0:0:0:0:1" />

    <Host name="localhost" appBase="webapps"
          unpackWARs="true" autoDeploy="false" />

</Engine>
```

Ví dụ chỉ đúng khi **peer TCP kết nối đến Tomcat là loopback**; không sử dụng nguyên `internalProxies` này khi proxy nằm trên máy khác hoặc trong container có IP khác.

Tomcat có thể sử dụng kết quả Valve để ứng dụng thấy request IP/scheme phù hợp hơn. Tuy nhiên:

- Giá trị header phải được Nginx kiểm soát và sanitize.
- Socket Tomcat phải bị giới hạn cho proxy; không public trực tiếp backend.
- Phải kiểm tra tương thích giữa Valve, Connector và cơ chế access log.
- Những thuộc tính như `hostHeader` hoặc `portHeader` chỉ nên thêm nếu cần và upstream đã kiểm tra hostname/port.
- Không triển khai thêm một `RemoteIpFilter` khác với logic trùng lặp mà không hiểu thứ tự áp dụng.

Khi Connector 8080 phục vụ nhiều loại nguồn (proxy nội bộ và client trực tiếp), trust boundary phức tạp hơn; nên tách Listener/Connector hoặc giới hạn network trước khi bật header-based rewriting.

## 9. RemoteIpValve thay đổi gì trong HttpServletRequest?

Nếu proxy và Valve được cấu hình phù hợp, một Servlet có thể đọc ngữ cảnh đã được Tomcat chuẩn hóa qua Servlet API:

| API | Mục tiêu sau khi proxy handling đúng |
|---|---|
| `request.getRemoteAddr()` | IP client tại ranh giới tin cậy |
| `request.getRemoteHost()` | Tên host/địa chỉ theo logic của container |
| `request.getScheme()` | `https` nếu request public dùng HTTPS |
| `request.isSecure()` | `true` khi ngữ cảnh public là HTTPS đã được proxy xác thực |
| `request.getServerName()` | Hostname theo Host/forwarded host được xử lý đúng |
| `request.getServerPort()` | Port bên ngoài theo cấu hình proxy/Connector |

Không giả định tất cả các API đều được cập nhật chỉ vì có `RemoteIpValve`. Chẳng hạn việc đặt đúng server name/port có thể đòi hỏi cấu hình Connector hoặc các header đã được tin cậy như `X-Forwarded-Host`/`X-Forwarded-Port`. Cần test giá trị thực tế trên môi trường đang dùng.

Servlet nên ưu tiên **API đã được container chuẩn hóa** hơn là tự đọc `X-Forwarded-For` rồi định nghĩa IP client cho từng endpoint. Nếu ứng dụng có nhiều lớp proxy, việc tự diễn giải header ở nhiều nơi dễ tạo chính sách không thống nhất.

## 10. Forwarded (RFC 7239) có được RemoteIpValve phân tích tự động không?

Đây là điểm phân biệt quan trọng:

- Header chuẩn `Forwarded` có cú pháp tham số `for=...;proto=...;host=...` với dấu chấm phẩy và nhiều phần tử.
- `RemoteIpValve` của Tomcat thường được cấu hình để xử lý `X-Forwarded-For` và `X-Forwarded-Proto` với các thuộc tính tương ứng.
- Không được giả định rằng chỉ đổi `remoteIpHeader="forwarded"` sẽ khiến Tomcat hiểu toàn bộ cú pháp RFC 7239.

Ví dụ:

```http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test
```

Không tương đương với một chuỗi IP đơn giản. Nếu hệ thống chọn `Forwarded` làm nguồn metadata chuẩn, cần gateway/framework/processor **thực sự hỗ trợ parser RFC 7239** và chính sách trust tương ứng. Một lựa chọn thực tế khác là để proxy tin cậy chuyển thông tin đã được xác minh sang bộ X-Forwarded-* có định dạng đúng cho Tomcat.

Không diễn giải đồng thời hai họ header bằng hai component độc lập mà không xác định precedence; nếu chúng mâu thuẫn, có thể xuất hiện bypass hoặc redirect sai.

## 11. X-Forwarded-Proto: tránh hiểu nhầm HTTP và HTTPS

Khi TLS được kết thúc ở reverse proxy, Tomcat có thể chỉ thấy kết nối backend HTTP. Proxy có thể thêm:

```http
X-Forwarded-Proto: https
```

Nếu header này được **proxy tin cậy xác nhận**, ứng dụng có thể hiểu request gốc sử dụng HTTPS. Điều này ảnh hưởng:

- URL tuyệt đối sinh ra trong redirect/Location.
- Các liên kết trong email hoặc callback URL nếu ứng dụng lấy request làm cơ sở.
- Logic kiểm tra `request.isSecure()`.
- Một số hành vi cấu hình cookie Secure, framework và security filter.
- Hệ thống tích hợp OAuth/OIDC nhận biết external base URL.

Nếu attacker có thể tự đặt `X-Forwarded-Proto: https` qua đường truy cập không tin cậy, ứng dụng có thể nhầm rằng request đang được bảo vệ bằng TLS trong khi chặng public thực tế không phải như vậy.

**Không sử dụng `X-Forwarded-Proto` trực tiếp như bằng chứng mật mã.** Bằng chứng TLS đến từ endpoint kiểm soát handshake; header chỉ là lời khai có thể đáng tin khi được tạo qua đường proxy đã xác thực.

## 12. X-Forwarded-Host: rủi ro host header poisoning

`X-Forwarded-Host` thường mô tả hostname public ban đầu:

```http
Host: backend.internal:8080
X-Forwarded-Host: app.example.test
```

Nếu proxy luôn gắn hostname public đã được validate, backend có thể sử dụng để tạo URL. Nhưng nếu client có thể gửi:

```http
X-Forwarded-Host: attacker.example.test
```

và ứng dụng lấy nó làm nguồn để tạo URL khôi phục mật khẩu, phản hồi có thể chứa:

```text
https://attacker.example.test/reset?token=...
```

Đây là một dạng **host header poisoning** có thể dẫn đến lộ reset token hoặc redirect sai domain trong những ứng dụng có lỗi tương ứng.

Biện pháp phòng thủ:

1. Proxy chỉ chấp nhận hostname trong allowlist đã phê duyệt.
2. Proxy xóa hoặc ghi đè `X-Forwarded-Host` do client cung cấp.
3. Với ứng dụng một hostname, ưu tiên cấu hình **public base URL tĩnh, tin cậy** để tạo liên kết nhạy cảm.
4. Với ứng dụng nhiều tenant, mapping hostname → tenant phải đến từ registry đáng tin, không chỉ từ raw header.
5. Dùng URI builder có validation; không ghép trực tiếp header vào Location hoặc email.
6. Kiểm tra cả `Host`, `Forwarded host=` và `X-Forwarded-Host` khi đánh giá nguồn dữ liệu.

Một reverse proxy có thể chuyển `Host` từ client tới backend để phục vụ virtual host; điều đó **không có nghĩa mọi Host header đều hợp lệ**. Cần kiểm soát hostname tại edge.

## 13. X-Forwarded-Port, X-Forwarded-Prefix và những biến thể khác

Một số hệ thống còn gửi:

| Header | Ý nghĩa thường gặp | Cảnh báo |
|---|---|---|
| `X-Forwarded-Port` | Cổng mà client truy cập ở edge | Không chuẩn hóa thống nhất; phải validate numeric/port policy |
| `X-Forwarded-Prefix` | Prefix public khi proxy rewrite path | Không phải header RFC 7239; framework có thể diễn giải khác nhau |
| `X-Real-IP` | Một địa chỉ IP client theo proxy sản phẩm cụ thể | Cũng giả mạo được nếu không sanitize |
| `X-Forwarded-Server` | Thông tin proxy/server trung gian | Không dùng làm danh tính xác thực |
| `CF-Connecting-IP` hoặc tên vendor | Client IP theo CDN/provider | Chỉ tin nếu nguồn đến được xác minh thực sự thuộc provider |
| `Forwarded` | Chuẩn RFC kết hợp for/by/host/proto | Không trộn parser không tương thích |

Ví dụ proxy nhận `https://app.example.test/platform/orders` nhưng chuyển tiếp backend dưới `/orders`. `X-Forwarded-Prefix: /platform` có thể giúp một số framework tạo URL public, nhưng nếu attacker điều khiển prefix, nó có thể làm sai redirect hoặc tạo open redirect trong cách triển khai yếu.

Không có một bộ quy tắc chung bắt mọi Tomcat Servlet hiểu `X-Forwarded-Prefix`. Nếu framework cần dùng, phải cấu hình bộ xử lý header của framework **và** bảo đảm proxy cung cấp giá trị được chuẩn hóa.

## 14. Cấu hình Nginx edge: xóa dữ liệu giả, tạo dữ liệu đã xác minh

Giả sử **Nginx là proxy đầu tiên đáng tin cậy tiếp xúc trực tiếp với client**; Nginx kết thúc TLS cho `app.example.test`, Tomcat chỉ nghe loopback `127.0.0.1:8080`.

Ví dụ cấu hình Nginx minh họa:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location / {
        proxy_pass http://127.0.0.1:8080;

        # Chỉ cho backend nhận host đã được chọn/kiểm soát.
        proxy_set_header Host app.example.test;

        # Nginx trực tiếp nhìn socket client: tạo lại giá trị từ peer thật.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Port 443;

        # Không chuyển tiếp họ/header khác do client tự cung cấp.
        proxy_set_header Forwarded "";
        proxy_set_header X-Real-IP "";
        proxy_set_header X-Forwarded-Prefix "";
    }
}

server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/tls/default-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default-server.key;
    return 421;
}
```

**Giả định và giới hạn của ví dụ:**

- Nginx thật sự là **edge đầu tiên**; `$remote_addr` là địa chỉ socket client gốc mà Nginx quan sát được. Nếu Nginx nằm sau CDN/load balancer, `$remote_addr` có thể chỉ là IP CDN; phải thiết kế trust chain riêng trước khi thay thế.
- Hai certificate và key path chỉ minh họa; phải quản lý secret, SAN và TLS policy đúng môi trường.
- `return 421` là lựa chọn từ chối hostname không được phục vụ; cần kiểm tra routing/SNI/certificate hành vi thực tế của reverse proxy.
- `proxy_set_header Header ""` trong Nginx loại header đó khỏi request backend; cấu hình cũng phải kiểm soát mọi biến thể/trường header mà hạ tầng sử dụng.
- Ví dụ cho **một hostname**. Với nhiều host, dùng từng server block hoặc registry hostname allowlist và route cố định, không lấy header tùy ý.

Không nên dùng `$proxy_add_x_forwarded_for` một cách máy móc tại edge. Biến đó có thể nối thêm IP client vào giá trị XFF **đã có trong request**, bao gồm giá trị do attacker gửi. Nó phù hợp khi được dùng có chủ đích trong chuỗi proxy đã có trust boundary và cơ chế sanitize ở hop trước; không mặc định an toàn ở mọi vị trí.

## 15. Khi proxy nằm sau CDN hoặc một load balancer khác

Hệ thống thực tế có thể gồm:

```mermaid
flowchart LR
    C["Client"]
    CDN["CDN / WAF"]
    LB["Load balancer / Ingress"]
    NG["Nginx nội bộ"]
    T["Tomcat"]
    C --> CDN --> LB --> NG --> T
```

Khi đó “IP thật của client” không còn là thuộc tính đơn giản có thể đọc ở một hop duy nhất. Ví dụ Nginx nội bộ nhìn IP load balancer chứ không nhìn IP browser.

Thiết kế đúng gồm:

1. Liệt kê chính xác những proxy/CDN hợp lệ trong topology.
2. Xác thực rằng kết nối đến từng hop xuất phát từ proxy được tin cậy bằng firewall, route private, mTLS hoặc cơ chế network control tương ứng.
3. Chỉ nhận header mang IP client từ **peer thực sự thuộc tập proxy**; không dựa vào việc request có header.
4. Tại edge đầu tiên, tạo chain mới hoặc sanitize header theo hợp đồng của provider.
5. Tại các hop nội bộ, append/forward chain theo quy tắc nhất quán.
6. Tại Tomcat, cấu hình `internalProxies`/`trustedProxies` theo chính những hop có thể làm peer thật.
7. Kiểm thử cả request trực tiếp, request đi qua tất cả proxy và các đường bypass bất thường.

Với CDN có header riêng cho IP client, chỉ tin header đó khi nguồn kết nối được xác minh là CDN và hệ thống bảo vệ khỏi kẻ tấn công gửi request trực tiếp tới origin.

Không chấp nhận “IP thuộc 10.0.0.0/8” làm bằng chứng đủ cho trust trong toàn mạng doanh nghiệp; nhiều nguồn private vẫn có thể không đáng tin đối với ứng dụng.

## 16. Tomcat Connector: binding và cấu hình proxy tĩnh

Ngoài `RemoteIpValve`, Tomcat Connector còn có một số thuộc tính giúp mô tả endpoint public khi topology cố định, chẳng hạn `proxyName`, `proxyPort`, `scheme` và `secure`.

Ví dụ Connector backend chỉ nghe loopback:

```xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    proxyName="app.example.test"
    proxyPort="443"
    scheme="https"
    secure="true" />
```

Cấu hình này minh họa trường hợp Tomcat luôn ở sau một endpoint HTTPS public cố định, nhưng **không tự giải quyết client IP thật** và không thay thế việc kiểm tra forwarding header. Nó cũng có thể không phù hợp nếu cùng Connector phục vụ nhiều hostname/protocol hoặc client có đường truy cập HTTP nội bộ riêng.

Nếu kết hợp Connector proxy settings với `RemoteIpValve`, cần hiểu thứ tự và giá trị cuối của request API. Không bật mọi tùy chọn “cho chắc” rồi giả định chúng không xung đột.

## 17. RemoteIpFilter và các framework proxy handling

Tomcat có cả `RemoteIpValve` và `RemoteIpFilter`:

- **RemoteIpValve:** xử lý ở pipeline của Tomcat container, thường phù hợp khi muốn một chính sách cho Host/Engine và có ảnh hưởng đến log/container request.
- **RemoteIpFilter:** cơ chế Filter phục vụ ứng dụng, phạm vi áp dụng phụ thuộc filter mapping, dispatcher type và thời điểm chạy trong pipeline.

Một số framework như Spring có các chiến lược riêng để xử lý forwarded headers. Nếu cùng lúc bật:

1. Nginx chuyển X-Forwarded-*,
2. Tomcat RemoteIpValve diễn giải,
3. Framework lại tự diễn giải `Forwarded` hoặc X-Forwarded-*,

thì có nguy cơ **diễn giải hai lần** hoặc hai nguồn sự thật mâu thuẫn. Kết quả có thể là sai scheme/host/port, redirect lặp hoặc chính sách bảo mật không nhất quán.

Chọn **một lớp chịu trách nhiệm tái tạo request context** theo kiến trúc, document việc đó và kiểm thử các Servlet API cùng framework URL builder. Nếu cần nhiều lớp, phải xác định rõ lớp nào chỉ đọc kết quả đã chuẩn hóa thay vì parse raw header lại.

## 18. Ứng dụng nên lấy IP client ở đâu?

Ví dụ endpoint chẩn đoán **chỉ cho staging hoặc nội bộ đã bảo vệ**:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/internal/request-context")
public class RequestContextServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        response.setContentType("text/plain; charset=UTF-8");

        response.getWriter().println(
                "remoteAddr=" + request.getRemoteAddr());
        response.getWriter().println(
                "scheme=" + request.getScheme());
        response.getWriter().println(
                "secure=" + request.isSecure());
        response.getWriter().println(
                "serverName=" + request.getServerName());
        response.getWriter().println(
                "serverPort=" + request.getServerPort());
    }
}
```

Tomcat 10+ dùng `jakarta.servlet`; Tomcat 9 dùng `javax.servlet`. Không expose endpoint chẩn đoán này công khai vì các giá trị có thể tiết lộ topology nội bộ, policy proxy và hành vi request.

Trong code nghiệp vụ, nên ưu tiên giá trị đã được container hoặc security gateway chuẩn hóa, và không gọi `request.getHeader("X-Forwarded-For")` ở mỗi Servlet chỉ để lấy IP riêng.

Nếu IP được dùng cho quyết định rủi ro, hãy xác định rõ **mức độ đáng tin** và phương án fallback khi missing/malformed, thay vì xem IP là danh tính người dùng.

## 19. Những lỗi cấu hình tạo đường bypass trực tiếp đến backend

Ngay cả khi reverse proxy xử lý header đúng, bảo mật vẫn có thể thất bại nếu Tomcat backend lắng nghe trên interface công khai và client có thể đi vòng qua proxy.

Ví dụ:

```text
Client ── HTTPS ──> Proxy ── HTTP ──> Tomcat
   └──────────────── HTTP :8080 ────> Tomcat  (đường bypass)
```

Nếu Tomcat trust header dựa trên nguồn proxy quá rộng hoặc ứng dụng trực tiếp đọc XFF, request bypass có thể giả mạo IP hoặc HTTPS context.

Biện pháp:

- Bind Connector vào loopback khi proxy chạy trên cùng máy.
- Nếu proxy trên máy khác, giới hạn ingress backend bằng firewall/security group/NetworkPolicy tới đúng proxy.
- Cấu hình `internalProxies` và `trustedProxies` cho peer thực, không cho mọi host nội bộ.
- Không xuất cổng quản trị/HTTP backend ra public Internet.
- Khi cần proxy → Tomcat HTTPS, dùng xác minh certificate và có thể mTLS theo threat model.
- Thử kết nối trực tiếp tới backend từ một host **không thuộc tập proxy**, xác minh kết nối bị chặn hoặc header không được tin.

Network isolation và header sanitation phải đi cùng nhau; chỉ một trong hai là chưa đủ.

## 20. Dùng header proxy cho authentication/authorization có an toàn không?

Không nên coi `X-Forwarded-For`, `Forwarded for=` hoặc `X-Real-IP` là thông tin định danh đã xác thực.

Một IP client được xác minh qua proxy vẫn có những giới hạn:

- Nhiều người có thể chung một IP NAT/VPN/proxy.
- IP có thể thay đổi giữa các request hoặc giữa IPv4 và IPv6.
- Mobile clients có thể chuyển mạng.
- Một user có thể dùng nhiều IP khác nhau.
- Không phải mọi bot/attacker đều bị phân biệt qua IP.

Cho phép thao tác quản trị **chỉ dựa trên IP allowlist** thường chưa đủ. Cần xác thực tài khoản, role, MFA hoặc kênh điều khiển chuyên biệt theo threat model.

Đối với các header chứa identity do gateway cung cấp, như `X-User` hoặc `X-Role`, yêu cầu bảo mật còn nghiêm ngặt hơn: gateway phải xóa header giả mạo của client, xác thực người dùng thật, bảo vệ kênh đến Tomcat và có hợp đồng mapping chính thức. `RemoteIpValve` **không** biến các header identity tùy ý thành Principal đáng tin cậy.

## 21. Ảnh hưởng đến redirect, cookie, OAuth và callback

Khi ứng dụng chạy sau proxy, sai scheme/host/port có thể ảnh hưởng nhiều chức năng:

| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| Redirect từ HTTPS về HTTP | `getScheme()` vẫn là http hoặc app tự xây URL từ backend |
| Redirect về tên host nội bộ | Proxy không chuyển Host đúng hoặc ứng dụng đọc raw hostname |
| Redirect thêm `:8080` | Server port không được chuẩn hóa về port public |
| Cookie Secure không phù hợp | Ứng dụng/framework hiểu sai request security context |
| OAuth/OIDC callback mismatch | External base URL do framework suy ra khác URL đăng ký với IdP |
| Password reset link dẫn tới domain lạ | Host/Forwarded header được tin không đúng |
| Multi-tenant mapping sai | Tenant được chọn từ X-Forwarded-Host không được validate |
| Vòng lặp redirect HTTP ↔ HTTPS | Proxy và backend bất đồng protocol/scheme |

Trong những luồng nhạy cảm như email reset password hoặc OAuth redirect URI, ưu tiên **public URL/redirect URI được cấu hình và allowlist** thay vì suy luận từ bất kỳ raw header nào.

Một header `X-Forwarded-Proto: https` không tự đảm bảo response cookie có thuộc tính Secure hoặc SameSite đúng; phải kiểm thử cookie thực tế và framework behavior. Với reverse proxy TLS termination, còn phải xác nhận đường proxy → Tomcat được bảo vệ ở mức mạng thích hợp.

## 22. Access log: ghi IP nào và làm sao không làm sai điều tra?

Tomcat `AccessLogValve` có thể ghi thông tin địa chỉ IP request và các trường khác theo pattern, ví dụ:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       pattern="%h %l %u %t &quot;%r&quot; %s %b" />
```

Khi có `RemoteIpValve`, điều quan trọng là xác định AccessLogValve lấy giá trị đã được sửa từ request hay request attributes và thứ tự các Valve, thay vì giả định chỉ cần bật Valve là log chính xác.

Một chiến lược audit tốt nên phân biệt:

- **Socket peer IP:** proxy nào trực tiếp kết nối đến backend.
- **Validated client IP:** IP đã được tính qua trust chain.
- **Raw forwarded values:** chỉ giữ khi có nhu cầu điều tra, hạn chế truy cập và tránh log flooding/injection.
- **Request ID/correlation ID:** dùng để nối log từ edge → proxy nội bộ → Tomcat.
- **Proxy hop metadata:** nếu được chuẩn hóa và có giới hạn độ dài.

Không ghi toàn bộ header Cookie/Authorization hoặc token trong access log. Header không đáng tin có thể chứa ký tự bất thường hoặc giá trị rất dài; hệ thống log và parser phải phòng ngừa log injection và resource exhaustion.

## 23. Kiểm thử giả mạo IP bằng curl trong staging

Mục tiêu bài test là chứng minh rằng client không thể tự quyết định IP được Tomcat tin cậy. Chỉ thực hiện trên môi trường được phép.

### Test A: đi qua proxy với header giả

```bash
curl -i \
  -H 'X-Forwarded-For: 10.99.88.77' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example.test' \
  https://app.example.test/internal/request-context
```

**Kỳ vọng:** nếu proxy đã sanitize, Servlet nhìn `getRemoteAddr()` từ IP kết nối client thực tế, `getScheme()` là `https`, host là `app.example.test`. Các giá trị giả không được tin.

Đừng triển khai endpoint debug công khai chỉ để chạy test; trong môi trường kiểm thử có thể bảo vệ bằng authentication/allowlist hoặc thay bằng trace nội bộ.

### Test B: request không có header

```bash
curl -i https://app.example.test/internal/request-context
```

Giá trị chuẩn hóa nên tương ứng với Test A ngoài những trường vốn phụ thuộc client/network, bởi proxy là nguồn tạo header tin cậy.

### Test C: truy cập trực tiếp backend từ nguồn không được phép

Nếu backend chỉ bind loopback, request từ host ngoài sẽ không kết nối được. Nếu backend nằm trên IP riêng và chỉ cho proxy truy cập, firewall/NetworkPolicy phải từ chối máy khách không thuộc tập proxy.

**Không dùng việc tự ý tắt firewall hoặc mở backend ra Internet để thử.** Đưa test vào staging có topology tương ứng và giấy phép truy cập rõ ràng.

## 24. Kiểm thử sai hostname và protocol

Ngoài IP, kiểm thử header host/proto quan trọng với OAuth, redirect và multi-tenant apps.

Ví dụ qua edge:

```bash
curl -i \
  -H 'X-Forwarded-Host: attacker.example.test' \
  -H 'X-Forwarded-Proto: https' \
  https://app.example.test/

curl -i \
  -H 'Forwarded: for=10.99.88.77;proto=http;host=attacker.example.test' \
  https://app.example.test/
```

Kết quả mong muốn:

1. Edge không đưa giá trị host giả vào backend như nguồn sự thật.
2. Redirect không phát sinh URL đến `attacker.example.test`.
3. Cookies, scheme và `Location` phản ánh policy thực tế.
4. Ứng dụng không hiểu sai tenant hoặc external base URL.
5. Các header raw bị bỏ hoặc bị chuẩn hóa theo policy, không tồn tại hai nguồn forwarded metadata mâu thuẫn.

Có thể thêm test URL với Host header trực tiếp đến edge để xác nhận edge từ chối hostname không thuộc allowlist. Với HTTPS, SNI và Host header là hai dữ kiện khác nhau; test cần kiểm soát cả hai để không kết luận sai rằng hostname đã được bảo vệ chỉ vì certificate được chọn đúng.

## 25. Những proxy header không nên tự dùng cho rate limiting

Một lỗi phổ biến là đặt rate limiter ở Servlet theo key:

```java
String rateLimitKey =
        request.getHeader("X-Forwarded-For");
```

Đây là cấu hình nguy hiểm nếu header không được chuẩn hóa trước.

Thay vào đó:

- Ưu tiên limiter ở **edge** có quyền nhìn IP kết nối và chính sách nguồn tin cậy.
- Nếu limiter nằm trong backend, dùng `request.getRemoteAddr()` sau khi một lớp tin cậy duy nhất xử lý forwarding.
- Chống header rỗng, malformed, IPv6/IPv4-mapped variation và tình huống nhiều người chung NAT.
- Không dùng IP làm yếu tố duy nhất cho các hành động có rủi ro cao.
- Phối hợp với user/session/API key và quotas theo service, tenant nếu phù hợp.
- Đảm bảo mọi node backend có policy thống nhất; limiter trong bộ nhớ của một node không mặc nhiên đồng bộ nhiều node.

Bên cạnh spoofing, chuỗi XFF dài bất thường còn gây tăng chi phí parsing/logging. Reverse proxy nên giới hạn kích thước header và số hop theo policy.

## 26. Tình huống Kubernetes, ingress và service mesh

Trong Kubernetes, lưu lượng có thể đi qua cloud load balancer → ingress controller → Service → Pod Tomcat. IP nguồn mà Tomcat thấy có thể là IP pod/node/ingress, tùy CNI và cách chuyển tiếp.

Điểm cần kiểm tra:

- Cloud LB có thêm XFF hay dùng Proxy Protocol không?
- Ingress có tin header từ client không, có cấu hình trusted CIDR/proxies không?
- Có service mesh sidecar nối thêm hop và làm thay đổi XFF không?
- Tomcat có nhận kết nối trực tiếp từ pod khác không?
- NetworkPolicy có giới hạn truy cập backend chỉ cho ingress không?
- Header X-Forwarded-Proto do nơi kết thúc TLS tạo hay do hop HTTP nội bộ ghi đè?
- Client IP có bị SNAT ở LB hoặc ingress không?
- Access log ở ingress và Tomcat có cùng request ID để đối chiếu không?

**Proxy Protocol** là cơ chế riêng ở lớp transport, không phải header HTTP `Forwarded`. Chỉ bật nếu cả bên gửi và bên nhận giao thức tương thích và kết nối thuộc nguồn tin cậy; không gửi Proxy Protocol vào Connector HTTP thông thường rồi mong nó tự parse được.

Không copy cấu hình `internalProxies="127\.0\.0\.1"` của mô hình cùng máy sang Kubernetes nếu peer Tomcat thực tế là IP ingress/sidecar khác. Ngược lại, không tin toàn bộ Pod CIDR nếu pod khác trong cluster không được xem là proxy đáng tin.

## 27. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Tất cả request có cùng IP client | Tomcat chỉ thấy proxy hoặc RemoteIpValve chưa nhận đúng source/header | `getRemoteAddr()`, peer TCP, XFF và Valve |
| Client tự đổi IP bằng XFF | Edge không sanitize, app lấy phần tử XFF đầu, trust range quá rộng | Thử header giả, kiểm tra Nginx/ingress và code |
| `request.isSecure()` false sau TLS edge | Thiếu/sai X-Forwarded-Proto hoặc Tomcat không xử lý | Proxy headers, protocolHeader, Connector |
| Redirect về `http://` hoặc port 8080 | App thấy backend scheme/port | Kiểm tra scheme/port và external base URL |
| Redirect sang hostname lạ | Forwarded Host/Host bị tin không đúng | Host allowlist, header sanitation, URL builder |
| Cookie Secure hoặc SameSite không đúng | Framework hiểu sai scheme hoặc cấu hình cookie | Set-Cookie thực, security framework và proxy |
| OAuth callback mismatch | External URL không nhất quán giữa proxy và app | Redirect URI, Host/Proto/Port/Prefix |
| URL prefix bị lặp hoặc mất | X-Forwarded-Prefix/path rewrite xử lý hai lần | Ingress routing và framework config |
| XFF có nhiều IP private không mong đợi | Nhiều proxy/sidecar, NAT hoặc logic append | Trace từng hop, correlation ID |
| IP trong access log khác Servlet | AccessLogValve order/attributes hoặc logging layer khác | Valve config và log pattern |
| Tomcat nhận trực tiếp header giả từ client | Backend bị expose hoặc proxy bypass | Bind address, firewall, Security Group |
| Header `Forwarded` có mà Tomcat vẫn thấy proxy IP | Chưa có parser RFC 7239; chỉ xử lý XFF | Tài liệu RemoteIpValve và nguồn header |
| Chạy trên Kubernetes mới sai IP | Đổi topology/CNI/ingress peer, internalProxies không khớp | Peer thật, pod IP, NetworkPolicy |
| 403 từ allowlist mặc dù đúng client | App đang xét proxy IP hoặc tính nhầm trust chain | Layer tạo 403, remoteAddr và allowlist |
| Rate limit không hiệu quả | Dùng raw XFF hoặc limiter phân tán không đồng bộ | Key nguồn, thiết kế limiter và gateway |

Khi chẩn đoán, lưu lại **đường đi request qua từng hop**, tên/port TLS endpoint, proxy peer và giá trị đã được chuẩn hóa. Không sửa bừa `internalProxies` thành biểu thức bắt mọi IP để giải quyết một lỗi 403.

## 28. Quy trình cấu hình an toàn theo từng lớp

Một cách triển khai có kiểm soát:

1. **Vẽ topology:** browser → CDN/WAF → LB → ingress → Tomcat, chỉ rõ TLS termination.
2. **Xác định nguồn client IP đáng tin:** hop đầu tiên có thể quan sát socket client thật hoặc hệ thống upstream đã xác thực.
3. **Chọn một chuẩn nội bộ:** `Forwarded` hoặc một bộ `X-Forwarded-*` với parser tương thích.
4. **Sanitize tại ingress:** bỏ các header do client cung cấp không đáng tin, tạo/append metadata theo hợp đồng.
5. **Giới hạn backend network:** không cho client bypass proxy, không public cổng Tomcat.
6. **Định nghĩa trusted proxies:** liệt kê peer thực tế; tránh tin mọi IP private mặc định.
7. **Cấu hình Tomcat:** RemoteIpValve hoặc bộ xử lý tương ứng theo đúng parser và version.
8. **Tránh double parsing:** tắt hoặc điều chỉnh forwarded-header handling trùng trong framework.
9. **Kiểm tra request API:** remoteAddr, scheme, secure, serverName, serverPort.
10. **Kiểm tra ứng dụng:** redirects, cookies, OAuth callback, link email, tenant routing.
11. **Kiểm tra abuse cases:** XFF giả, Forwarded mâu thuẫn, Host lạ, đường bypass.
12. **Quan sát và rollback:** access logs nhiều hop, request ID, cấu hình cũ và health check.

Trong mô hình hạ tầng quản lý bằng GitOps/IaC, nên lưu rule header sanitation và trusted proxy lists như cấu hình được review, không chỉnh trực tiếp trên một node rồi để các node khác trôi cấu hình.

## 29. Bài thực hành: xác minh trust boundary trên Tomcat staging

**Mục tiêu:** chứng minh IP client và external URL không thể bị client tự khai qua header; Tomcat chỉ nhận dữ liệu đã được proxy tin cậy chuẩn hóa.

### Chuẩn bị

- Một Tomcat staging có endpoint chẩn đoán nội bộ hoặc log tương ứng.
- Một Nginx staging lắng nghe HTTPS, chuyển tiếp tới Tomcat chỉ qua loopback/backend network.
- Một certificate hợp lệ cho hostname staging.
- Quyền đọc proxy/Tomcat logs, không dùng credentials production.
- Test client được phép gửi request thử nghiệm tới staging.

### Các bước

1. Ghi lại IP socket client quan sát tại Nginx và peer IP mà Tomcat nhìn trước Valve.
2. Gửi request bình thường qua HTTPS và xác nhận remoteAddr, scheme, secure, host, port.
3. Gửi XFF giả bằng `curl -H` và kiểm tra giá trị giả không trở thành remoteAddr đáng tin.
4. Gửi `Forwarded` mâu thuẫn với X-Forwarded-* và xác nhận policy precedence.
5. Thử X-Forwarded-Host giả; không có redirect/link về hostname attacker.
6. Thử hostname không được cấp phép và xác nhận edge từ chối theo policy.
7. Nếu có nhiều proxy, lần lượt đối chiếu XFF và request ID trên mỗi hop.
8. Thử đường trực tiếp từ một host không được phép; phải bị firewall chặn hoặc không có forwarded trust.
9. Xác minh access log, rate limiter và IP policy sử dụng cùng nguồn thông tin.
10. Chạy kiểm thử hồi quy sau restart/rollout proxy và Tomcat.

**Dữ liệu cần ghi vào báo cáo:** topology, ingress policies, trusted peers, header source, bộ xử lý Tomcat/framework, kết quả Servlet API và tình huống malformed. Không log Cookie/Authorization, token hoặc bí mật request.

## 30. Checklist production cho Forwarded và X-Forwarded-*

- [ ] Có sơ đồ đầy đủ các hop proxy, CDN, WAF, ingress và Tomcat.
- [ ] Xác định đâu là TLS termination point và nơi nào quan sát client IP thực.
- [ ] Chỉ tin forwarded metadata khi socket peer là proxy đã được xác minh.
- [ ] Edge xóa hoặc ghi đè giá trị Forwarded/X-Forwarded-* do client tự gửi không đáng tin.
- [ ] Có policy rõ cho XFF append, số hop và thứ tự duyệt từ phải sang trái.
- [ ] Không dùng `split(",")[0]` của XFF cho IP allowlist hoặc authorization.
- [ ] Không xem IP là danh tính xác thực duy nhất của người dùng.
- [ ] RemoteIpValve chỉ trust `internalProxies`/`trustedProxies` thực tế, không quá rộng.
- [ ] Không coi `remoteIpHeader="forwarded"` là parser RFC 7239 tự động.
- [ ] Chọn một nguồn dữ liệu Forwarded hoặc X-Forwarded-*; xử lý mâu thuẫn nhất quán.
- [ ] Tránh double parsing giữa Tomcat Valve/Filter và framework.
- [ ] Backend Connector chỉ cho trusted proxy truy cập; không có đường bypass công khai.
- [ ] Host header và forwarded host được validate/allowlist ở edge.
- [ ] Public base URL cho redirect nhạy cảm/OAuth/reset password được quản lý đáng tin.
- [ ] Scheme/port được chuẩn hóa đúng cho HTTPS, cookie và absolute redirect.
- [ ] X-Forwarded-Prefix chỉ được xử lý nếu framework hỗ trợ và có policy rõ ràng.
- [ ] Mọi request management/Admin API vẫn yêu cầu authentication/authorization riêng.
- [ ] Rate limit dựa trên client identity đã được xác minh ở lớp phù hợp.
- [ ] Access log phân biệt peer proxy và validated client IP khi cần.
- [ ] Có request ID xuyên các proxy để điều tra mà không phải log header nhạy cảm.
- [ ] Test spoofing, malformed headers, hostname lạ và proxy bypass trên staging.
- [ ] Kiểm tra lại cấu hình khi đổi CDN, LB, ingress, Service Mesh hoặc CNI.
- [ ] Có quy trình rollback và quan sát sau mỗi thay đổi network/Tomcat.

**Forwarded và X-Forwarded-* chỉ là lời khai về ngữ cảnh request đã đi qua proxy.** Chúng hữu ích khi một reverse proxy thực sự đáng tin tạo hoặc chuẩn hóa thông tin cho Tomcat, nhưng có thể trở thành công cụ giả mạo nếu backend hoặc ứng dụng tin dữ liệu do client tự gửi. Biện pháp bảo vệ cốt lõi là **xác định trust boundary theo kết nối thật, sanitize header tại edge, giới hạn đường vào Tomcat và dùng một bộ xử lý forwarding duy nhất được kiểm chứng**. Khi áp dụng nhất quán, ứng dụng Java trên Tomcat sẽ có IP client, URL public và log chính xác hơn mà không biến header proxy thành lỗ hổng phân quyền.
