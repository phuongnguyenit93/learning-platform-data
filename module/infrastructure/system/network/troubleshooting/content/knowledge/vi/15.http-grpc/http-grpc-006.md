# Phân tích vòng lặp redirect và sai đích sau chuyển hướng

## 1. Vấn đề thực tế và mục tiêu học tập

Người dùng mở `https://app.example.com/dashboard`, trình duyệt hiển thị “Too many redirects”. Một người khác vào cùng ứng dụng nhưng bị chuyển sang `http://backend.internal:8080/login` và không thể truy cập. Trong khi đó, `ping` tới máy chủ tốt, DNS phân giải đúng và `curl` không theo redirect còn nhận phản hồi `302 Found` rất nhanh.

Các hiện tượng này không nhất thiết là lỗi DNS, TCP hoặc TLS. Máy chủ đã có thể trả về **phản hồi HTTP hợp lệ** yêu cầu client gửi **một request mới đến URL khác**. Lỗi thường nằm ở cách nhiều thành phần — trình duyệt, reverse proxy, load balancer, ứng dụng, hệ thống xác thực hoặc API gateway — **tạo và thực hiện chuỗi chuyển hướng**.

Bài thuộc chương **HTTP và gRPC** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình chẩn đoán có bằng chứng từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP; dùng header, log, packet/trace và phép thử đối chứng để khoanh vùng, **không đổi cấu hình theo phỏng đoán**.

Học xong, bạn có thể:

- Đọc đúng mã trạng thái HTTP `301`, `302`, `303`, `307`, `308` và header `Location`; hiểu khác biệt giữa đổi URL, đổi phương thức và gửi lại body.
- Biểu diễn chuỗi redirect thành các bước có **URL trước, status, Location, URL kế tiếp, thời gian và thành phần trả lời**.
- Phân biệt **vòng lặp A → B → A**, vòng lặp tự quay lại A, chuỗi redirect rất dài và **chuyển sang sai hostname/scheme/port/path**.
- Kiểm tra có kiểm soát bằng `curl`, DevTools, log reverse proxy/ingress, ứng dụng và hệ thống đăng nhập mà không làm lộ token, cookie hay vượt qua chính sách TLS.
- Nhận diện lỗi điển hình do HTTPS termination, `Forwarded`/`X-Forwarded-Proto`, canonical URL, cookie, OAuth/OIDC, cân bằng tải và redirect được cache.
- Biết vì sao gRPC native, gRPC-Web và HTTP/3 không nhất thiết xử lý chuyển hướng giống trình duyệt HTTP thông thường.
- Viết kết luận nêu được **bước chuyển hướng đầu tiên sai**, cơ chế tạo ra nó, điều đã xác minh và bước kiểm tra tiếp theo.

> **Quy tắc nền:** Một `302` riêng lẻ không phải lỗi. Cần xác định **ai yêu cầu chuyển hướng**, **chuyển tới đâu**, **client đã thực hiện bước đó chưa** và **kết quả ở URL kế tiếp**. “Too many redirects” mô tả hậu quả, không phải nguyên nhân gốc.

Các tên `app.example.com`, `auth.example.com`, `api.example.com`, `backend.internal` và IP `192.0.2.20`, `198.51.100.20`, `203.0.113.20` trong bài chỉ là ví dụ minh họa. Không giả định chúng là endpoint đang hoạt động. Chỉ kiểm thử trên hệ thống/URL được phép và các thao tác không gây tác dụng phụ.

## 2. Redirect hoạt động như thế nào?

Trong HTTP, server có thể trả một phản hồi mang mã 3xx và header `Location` để chỉ dẫn client truy cập tài nguyên khác. Client **có thể** thực hiện request mới theo chính sách của nó, nhưng mỗi lần chuyển hướng là một bước riêng với những hậu quả như thay hostname, đường đi mạng, cookie và authorization scope.

~~~text
Client                           app.example.com                  auth.example.com
   |                                   |                                  |
   | GET /dashboard                    |                                  |
   |---------------------------------->|                                  |
   | 302 Location: /login              |                                  |
   |<----------------------------------|                                  |
   | GET /login                         |                                  |
   |---------------------------------->|                                  |
   | 302 Location: https://auth.example.com/start                     |
   |<----------------------------------|                                  |
   | GET /start ------------------------------------------------------->|
   |                                                                     |
   | 200 OK: trang đăng nhập <------------------------------------------|
~~~

Chuỗi này có **hai redirect rồi đến phản hồi cuối 200**, chưa phải vòng lặp. Lỗi chỉ xuất hiện nếu:

- URL tiếp theo không truy cập được, trỏ sai môi trường hoặc bị chính sách chặn.
- Các thành phần chuyển qua lại không hội tụ, ví dụ `/dashboard → /login → /dashboard → /login`.
- Client không thể hoàn tất điều kiện mà server mong đợi (cookie phiên, xác thực, CSRF state, HTTPS, quyền truy cập), nên cứ bị chuyển lại.
- Trình duyệt hoặc thư viện không theo redirect như ứng dụng thiết kế, hoặc làm thay đổi method/body không mong đợi.

### Các khái niệm phải ghi riêng

| Khái niệm | Định nghĩa chẩn đoán | Ví dụ |
| --- | --- | --- |
| **URL gốc** | URL client thực sự yêu cầu | `https://app.example.com/dashboard` |
| **Status** | Mã HTTP của một phản hồi cụ thể | `302 Found` |
| **Location** | Giá trị đích mà server quảng bá | `/login` hoặc `https://auth.example.com/start` |
| **URL resolved** | URL tuyệt đối mà client suy ra từ Location tương đối | `https://app.example.com/login` |
| **Final URL** | URL cuối cùng client đã đi tới (nếu có) | `https://auth.example.com/start` |
| **Redirect hop** | Một lần nhận redirect và tạo request mới | Bước 1, bước 2, ... |
| **Origin** | Tổ hợp scheme + host + port | `https://app.example.com:443` |
| **Hop tạo lỗi** | Bước đầu tiên có đích/chính sách bất thường | `Location: http://backend.internal:8080/login` |

**Đừng chỉ giữ final URL.** Final URL có thể là trang lỗi hoặc trang đăng nhập hợp lệ. Muốn tìm nguyên nhân phải lưu **toàn bộ các bước**, nhất là Location đầu tiên đi sai.

## 3. Những mã HTTP 3xx cần đọc đúng

| Mã | Ý nghĩa thường dùng | Ảnh hưởng đến method/body khi client tự theo |
| --- | --- | --- |
| `301 Moved Permanently` | Tài nguyên đã chuyển vĩnh viễn sang URI khác | Với POST, một số user agent có thể đổi thành GET theo hành vi tương thích lịch sử; không giả định body luôn được giữ |
| `302 Found` | Chuyển tạm thời sang URI khác | Nhiều client/browser có thể đổi POST thành GET khi tự theo redirect |
| `303 See Other` | Xem tài nguyên khác, thường dùng sau POST để chuyển sang trang kết quả | Với request không phải HEAD, client thường theo bằng GET; tránh gửi lại POST body đến đích |
| `307 Temporary Redirect` | Chuyển tạm thời, **giữ phương thức và body** khi tự theo | POST vẫn là POST; cần cân nhắc lặp tác vụ không idempotent |
| `308 Permanent Redirect` | Chuyển vĩnh viễn, **giữ phương thức và body** khi tự theo | Tác động tương tự 307 về method/body, nhưng có ngữ nghĩa vĩnh viễn |
| `300 Multiple Choices` | Có nhiều biểu diễn/đích có thể lựa chọn | Không giả định client sẽ tự chọn một hướng như 302 |
| `304 Not Modified` | Phản hồi điều kiện cache | **Không** phải lệnh điều hướng sang URL mới |

Ngoài 3xx, header `Location` có thể xuất hiện với `201 Created` để chỉ tài nguyên vừa được tạo, **không có nghĩa đây là redirect**. Một `200 OK` chứa JavaScript `window.location=...` hoặc thẻ `meta refresh` có thể làm trình duyệt điều hướng, nhưng đó là **client-side navigation**, không phải HTTP 3xx.

### 3.1. Ví dụ method đổi gây sự cố

~~~text
POST https://app.example.com/login
→ 302 Location: /dashboard
→ Browser thường GET https://app.example.com/dashboard

POST https://api.example.com/upload
→ 307 Location: https://storage.example.com/upload
→ Client tương thích gửi lại POST body tới storage.example.com
~~~

Trường hợp thứ hai cần đánh giá **an toàn chuyển body/Authorization sang origin mới** và nguy cơ lặp side effect. Không dùng `curl -L` với một POST tạo giao dịch thanh toán, cập nhật dữ liệu hoặc tải tệp lớn chỉ để xem chuỗi redirect khi chưa xác nhận hành vi an toàn. Ưu tiên endpoint GET/HEAD được thiết kế cho chẩn đoán.

### 3.2. Browser và API client không phải lúc nào giống nhau

Browser thường xử lý redirect theo quy tắc URL, cache, cookie, mixed content và bảo mật trình duyệt. Một API client, mobile SDK hoặc thư viện HTTP có thể:

- Không theo redirect mặc định hoặc có giới hạn tối đa.
- Đổi POST sang GET theo cách khác nhau, đặc biệt với 301/302.
- Từ chối chuyển Authorization sang host khác.
- Chặn redirect từ HTTPS sang HTTP hoặc sang origin không được cho phép.
- Yêu cầu xử lý `Location` bằng code ứng dụng; gRPC native là trường hợp riêng.

Hãy ghi **user agent/library/version** của client gặp lỗi. Chỉ vì trình duyệt theo được `302` không có nghĩa một gRPC client hoặc job backend cũng làm vậy.

## 4. Phân loại lỗi trước khi chạy công cụ

### 4.1. Vòng lặp tự quay về cùng URL

~~~text
GET https://app.example.com/dashboard
  302 Location: https://app.example.com/dashboard
GET https://app.example.com/dashboard
  302 Location: https://app.example.com/dashboard
...
~~~

Đây là một chu trình độ dài 1 ở cấp URL. Có thể do rule redirect quá rộng, ứng dụng luôn cho rằng request chưa qua HTTPS hoặc middleware auth redirect không có điều kiện dừng.

### 4.2. Vòng lặp hai hoặc nhiều URL

~~~text
https://app.example.com/
  → 301 https://www.app.example.com/
  → 302 https://app.example.com/
  → 301 https://www.app.example.com/
  → ...
~~~

Vòng lặp cũng có thể qua **trang login**:

~~~text
/dashboard → /login → /sso/start → /callback → /dashboard → /login
~~~

Trường hợp auth cần xét trạng thái cookie/session, state/nonce, redirect URI và chính sách identity provider, không chỉ host/scheme.

### 4.3. Sai đích sau chuyển hướng

~~~text
GET https://app.example.com/dashboard
→ 302 Location: http://backend.internal:8080/login
~~~

URL đích có thể sai theo nhiều chiều:

| Thành phần đích sai | Dấu hiệu | Nguồn cấu hình đáng kiểm tra |
| --- | --- | --- |
| **Scheme** `http` thay vì `https` | Browser chặn mixed content, HSTS can thiệp, login không đặt Secure cookie | TLS termination, `X-Forwarded-Proto`, URL generation |
| **Host** nội bộ hoặc host của tenant khác | DNS ở client không tìm được, sai chứng chỉ, chuyển nhầm tenant | Canonical base URL, `Host`/`X-Forwarded-Host`, virtual host |
| **Port** `:8080`/`:8443` | Client vào cổng không mở ngoài mạng | Reverse proxy, internal/external port mapping |
| **Path** sai prefix | Redirect tới `/login` thay vì `/portal/login`, nhận 404 | Ingress rewrite, application context path, `X-Forwarded-Prefix` |
| **Query string** mất `state`/`returnUrl` | Đăng nhập quay lại trang sai, lỗi CSRF state | URL encoding, callback handler, proxy rewrite |
| **Origin ngoài allowlist** | Chuyển sang website không mong đợi, nguy cơ open redirect | Validation của `next`/`return_url`, Host header trust |
| **IP/edge** bất thường | Một IP LB trả Location khác, lỗi gián đoạn | Triển khai chưa đồng bộ, proxy config theo node |

**Sai đích không đồng nghĩa redirect loop.** Nếu chỉ có một 302 đến một địa chỉ nội bộ rồi DNS timeout, phân loại là **redirect sai đích**, không phải “too many redirects”. Việc dùng đúng thuật ngữ giúp chọn đội xử lý.

## 5. Chuẩn hóa URL và xác định một vòng lặp thực

Server có thể trả `Location` dạng **URI tuyệt đối**, đường dẫn tuyệt đối hoặc tham chiếu tương đối:

~~~text
URL hiện tại: https://app.example.com/products/item?id=7

Location: /login
→ https://app.example.com/login

Location: ../login
→ https://app.example.com/login

Location: ?lang=vi
→ https://app.example.com/products/item?lang=vi

Location: //auth.example.com/start
→ https://auth.example.com/start

Location: https://auth.example.com/start
→ https://auth.example.com/start
~~~

Đường bắt đầu bằng `//` là **network-path reference**: nó lấy scheme từ URL hiện tại. Nếu bước trước là HTTP thì bước sau cũng có thể là HTTP. Đừng thấy `//auth.example.com` mà mặc định HTTPS.

### 5.1. Đừng so URL chỉ bằng chuỗi thô

Khi xác định URL có lặp hay không, cần chú ý:

- Scheme và hostname thường không phân biệt hoa/thường; path và query có thể phân biệt.
- Port mặc định `:443` của HTTPS và `:80` của HTTP có thể không làm đổi origin sau khi chuẩn hóa.
- Đường `/a/../login` hoặc `/login?next=%2Fdashboard` có thể được URL parser chuẩn hóa, nhưng việc decode/rewrite ở proxy và app có thể khác.
- Fragment `#section` không được gửi như một phần của HTTP request target thông thường; trình duyệt có thể giữ fragment khi điều hướng, nhưng server không dựa vào fragment để tạo response.
- Cookie/session là trạng thái ẩn: **cùng URL quay lại** đôi khi hợp lệ trong luồng login nếu trạng thái đã thay đổi. Chỉ gọi là vòng lặp lỗi khi các bước lặp lại **không đạt mục tiêu** và điều kiện dừng không xảy ra.

Biểu diễn một lần đo dưới dạng bảng:

| Hop | Request URL | HTTP status | Location nguyên bản | URL kế tiếp đã resolve |
| ---: | --- | ---: | --- | --- |
| 0 | `https://app.example.com/dashboard` | 302 | `/login` | `https://app.example.com/login` |
| 1 | `https://app.example.com/login` | 302 | `/dashboard` | `https://app.example.com/dashboard` |
| 2 | `https://app.example.com/dashboard` | 302 | `/login` | `https://app.example.com/login` |

**Kết luận có căn cứ:** Dữ liệu cho thấy đường URL A ↔ B lặp lại trong điều kiện request hiện tại. **Chưa thể khẳng định** vì cookie mất, middleware sai hay auth backend lỗi khi chưa đọc log và trạng thái phiên ở từng hop.

## 6. Preflight: tìm đúng client, đúng dịch vụ và đúng điểm chặn

Trước khi khảo sát, ghi:

| Câu hỏi | Ví dụ |
| --- | --- |
| Người dùng gọi URL nào, bằng phương thức nào? | `GET https://app.example.com/dashboard` |
| HTTP phiên bản gì và đi qua transport nào? | HTTP/1.1 hoặc HTTP/2 trên TCP/TLS; HTTP/3 qua QUIC |
| Có proxy, VPN, CDN, Ingress hay service mesh? | Client → CDN → Ingress → app |
| DNS trả IP nào và client chọn IP nào? | `192.0.2.20:443` |
| TLS kết thúc ở đâu? | CDN, load balancer hoặc backend |
| Đã đăng nhập hay phiên chưa xác thực? | Cookie/session hợp lệ hay hết hạn |
| Chỉ một trình duyệt hay tất cả? | Browser A, mobile SDK, curl, gRPC client |
| Bắt đầu sau thay đổi nào? | Rewrite rule, TLS offload, deploy, IdP callback, cookie policy |
| Có request ID/trace ID? | Dùng để ghép log giữa nhiều hop |

**Không tự kiểm tra bằng cách đổi tên/đổi HTTP sang HTTPS hoặc ép IP ngay lập tức.** Việc đó làm thay đổi quá nhiều điều kiện. Trước hết chụp **request gốc** và chuỗi response thực của client đang lỗi.

## 7. Curl: xem đúng bước redirect đầu tiên trước

### 7.1. Không tự động theo redirect

`curl` mặc định thường **không tự động theo HTTP redirect** nếu không có `-L`/`--location`. Dùng điều này để ghi phản hồi 3xx đầu tiên:

~~~bash
# GET an toàn tới endpoint được phép; không tự theo Location.
# -D - in response headers ra stdout; -o /dev/null bỏ body.
curl -sS -D - -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  https://app.example.com/dashboard
~~~

Ví dụ kết quả giả định:

~~~http
HTTP/2 302
date: Tue, 08 Dec 2026 03:00:00 GMT
location: /login
cache-control: no-store
set-cookie: session=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

**Không đưa giá trị `Set-Cookie` thật vào báo cáo.** Khi ghi lại, chỉ cần tên cookie và các thuộc tính liên quan (Path, Domain, Secure, SameSite, Max-Age), đã che hoàn toàn giá trị.

Một URL cụ thể có thể phản hồi 301/302/307/308 hoặc thậm chí 200 tùy trạng thái xác thực. Vì vậy phải so với response mà **trình duyệt/ứng dụng đang lỗi** thực sự nhận, không chỉ tình huống shell không cookie.

### 7.2. Theo redirect có giới hạn khi đã xác minh an toàn

~~~bash
# CHỈ cho endpoint GET/HEAD an toàn và các đích hợp lệ đã biết.
# -L theo redirect, --max-redirs giới hạn số lần.
curl -sS -L --max-redirs 5 \
  --connect-timeout 4 --max-time 20 \
  -o /dev/null \
  -w 'final_status=%{http_code} hops=%{num_redirects} final_url=%{url_effective}\n' \
  https://app.example.com/dashboard
~~~

Lệnh này có thể trả lỗi khi vượt giới hạn redirect; cần ghi **exit code và stderr**, không chỉ `final_status`. `num_redirects` là số redirect curl đã theo trong phép thử; `url_effective` là URL cuối theo góc nhìn curl, không tự xác nhận URL đó là **đích đúng theo nghiệp vụ**.

Không dùng `-L` không giới hạn với URL chứa token trong query hoặc redirect sang host chưa kiểm chứng. Không sử dụng `--location-trusted` để chuyển credentials sang các host redirect; việc gửi header Authorization hoặc cookie qua cross-origin có hậu quả bảo mật. Với 307/308, tránh gửi lại POST/PUT có side effect trong môi trường sản xuất.

### 7.3. Ghi từng hop, không chỉ final URL

~~~bash
# -v hiển thị request/response headers và quá trình chuyển hướng;
# có thể chứa cookie, Authorization, URL nội bộ nên chỉ thu khi có quyền.
curl -v -L --max-redirs 4 \
  --connect-timeout 4 --max-time 20 \
  -o /dev/null \
  https://app.example.com/dashboard
~~~

Đọc theo thứ tự:

1. `> GET /dashboard` và `> Host: app.example.com`: **request đang phát ra đâu**.
2. `< HTTP/... 302`: **status từ thành phần nào**.
3. `< location: ...`: **server yêu cầu đi đâu**.
4. Dòng “Issue another request to this URL”/request tiếp theo: **curl đã resolve Location thế nào**.
5. `remote IP`/TLS SNI/proxy: bước mới có đi tới edge khác không?
6. Khi quay lại một URL đã thấy, kiểm tra xem cookie/method/host đã thay đổi hay vẫn lặp điều kiện cũ.

Khi chia sẻ log phải xóa các header chứa `Authorization`, `Cookie`, `Set-Cookie`, token ở URL và dữ liệu cá nhân. `curl -v` có thể ghi cả URL query và metadata nhạy cảm. Tránh `--trace-ascii` hoặc trace raw nếu chưa xác định phạm vi dữ liệu vì chúng có thể ghi nhiều thông tin hơn cần thiết.

### 7.4. HEAD không luôn tương đương GET

~~~bash
# HEAD: chỉ dùng khi biết ứng dụng phục vụ HEAD đúng chính sách.
curl -I --connect-timeout 4 --max-time 12 \
  https://app.example.com/dashboard
~~~

`-I` gửi HEAD thay vì GET. Một số middleware, endpoint, WAF hoặc authentication flow xử lý HEAD khác GET; HEAD có thể trả 200 trong khi GET bị redirect. Vì vậy **không lấy HEAD làm bằng chứng thay GET** nếu triệu chứng người dùng xảy ra với GET. Tương tự, gửi OPTIONS để kiểm tra CORS preflight là một trường hợp riêng, không phải GET redirect thông thường.

### 7.5. Cố định IP nhưng giữ hostname, SNI và HTTP Host

Khi nghi một edge sau load balancer trả Location khác:

~~~bash
# Cố định IP kết nối trong phép thử curl trực tiếp,
# giữ URL hostname cho SNI, kiểm tra chứng chỉ và Host.
curl -sS -D - -o /dev/null \
  --resolve 'app.example.com:443:192.0.2.20' \
  --connect-timeout 4 --max-time 12 \
  https://app.example.com/dashboard
~~~

Không thay URL bằng `https://192.0.2.20/dashboard` rồi coi phép thử tương đương: SNI, SAN certificate và HTTP Host có thể đổi, làm server trả redirect của virtual host mặc định. Nếu curl đi qua proxy, proxy có thể là nơi mở kết nối đích; `--resolve` tại client không nhất thiết ép được IP mà proxy sử dụng. Ghi rõ đường proxy và peer IP thật.

## 8. Trình duyệt: redirect trên mạng khác redirect do client

Trình duyệt có nhiều cơ chế điều hướng: HTTP 3xx, HSTS upgrade, JavaScript, HTML meta refresh, service worker và các quy tắc bảo mật. Chúng cần được phân biệt.

### Quy trình DevTools

1. Mở tab **Network**, bật **Preserve log** trước khi tái hiện để không mất các request khi đổi trang.
2. Ghi thời điểm, thao tác và **document navigation** ban đầu; nếu là SPA, quan sát cả request fetch/XHR liên quan.
3. Xem **Status**, **Request URL**, **Response Headers → Location**, **Request Headers → Host/Origin/Referer** và **Initiator** cho từng request.
4. Nếu lỗi chỉ xuất hiện khi đã đăng nhập, so **cookie attributes và kết quả lưu/gửi cookie** bằng công cụ quản trị bảo mật của browser, nhưng không xuất giá trị cookie/token.
5. Đối chiếu response **từ server** với một bước nội bộ của browser (ví dụ HSTS) hoặc JavaScript navigation; đừng quy tất cả là 302 của backend.
6. Lưu bảng hop **đã làm sạch dữ liệu nhạy cảm**, rồi truy request ID vào ingress/app logs.

### 8.1. HSTS và “307 Internal Redirect”

Browser có thể tự nâng `http://app.example.com` thành `https://app.example.com` theo **HTTP Strict Transport Security (HSTS)** hoặc HSTS preload. DevTools có thể hiển thị “307 Internal Redirect”, nhưng đó có thể là **quyết định nội bộ của trình duyệt**, không phải response 307 do server gửi qua mạng.

Điều này quan trọng khi kỹ sư:

- Thấy 307 trong browser nhưng `curl` không thấy response tương ứng.
- Thử một browser mới/thiết bị khác thấy hành vi khác vì HSTS/cache/state khác.
- Nhầm vòng lặp do HTTP↔HTTPS proxy với bước nâng cấp HSTS vốn được thiết kế để bảo mật.

Hãy phân biệt **response header thực trên dây** và **navigation do user agent tạo**. Không tắt HSTS hoặc xóa policy bảo mật hàng loạt chỉ để làm thử nghiệm thành công. Nếu cần đối chứng sạch, dùng môi trường thử nghiệm và ghi rõ trạng thái HSTS/cache.

### 8.2. Cache 301/308 có thể che cấu hình server đã sửa

301 và 308 biểu thị chuyển hướng vĩnh viễn; browser và các cache trung gian có thể lưu theo HTTP caching rules. Sau khi operator sửa rule, một số client vẫn dùng redirect đã được cache. Khi đó:

- Kiểm tra cache của browser, CDN/reverse proxy và cache-control liên quan.
- So client đang gặp lỗi với phép thử không có cache/không có cookie **trong môi trường được phép**.
- Lưu bằng chứng cache hit, tuổi phản hồi và hop trước/sau; “không thấy request tới server” có thể là vì client đã áp redirect cached.
- Không đổi status 301→302 toàn hệ thống hoặc xóa CDN cache diện rộng khi chưa xác định phạm vi, TTL và tác động.

Một browser chưa từng truy cập URL có thể cho chuỗi khác browser đã lưu redirect cũ. Điều đó là **đầu mối quan trọng**, không phải tự động chứng minh CDN lỗi.

## 9. HTTPS termination và vòng lặp HTTP ↔ HTTPS

Một trong những lỗi phổ biến nhất là ứng dụng nằm sau reverse proxy đang **nhận HTTP nội bộ**, trong khi client bên ngoài đã dùng HTTPS.

~~~text
Client
  GET https://app.example.com/dashboard
        |
        v
Ingress / Load Balancer (TLS termination)
  nhận HTTPS từ client
  chuyển HTTP tới backend:8080
        |
        v
Ứng dụng backend thấy scheme HTTP nếu không biết proxy
  301 Location: https://app.example.com/dashboard
        |
        v
Client truy cập lại HTTPS
  → Ingress lại chuyển HTTP vào backend
  → Backend lại phát 301 HTTPS
  → vòng lặp cùng URL
~~~

**Dấu hiệu mạnh:** Ở mỗi hop client vẫn gọi `https://app.example.com/dashboard`, nhưng backend log đánh dấu request scheme `http` và gửi redirect ép HTTPS. Điều quan trọng là tìm xem ứng dụng lấy scheme từ đâu và có **tin đúng thông tin của reverse proxy được phép** hay không.

### 9.1. Các header phổ biến trong chuỗi proxy

| Header/thông tin | Mục đích có thể có | Lỗi nếu hiểu sai |
| --- | --- | --- |
| `Host` | Host mà HTTP request hướng tới | Backend chọn virtual host sai, sinh absolute URL sai |
| `Forwarded` | Cung cấp thông tin chuẩn hóa về client/proxy, ví dụ `proto`, `host` | Parser/trust chain khác nhau, nguồn client tự giả mạo |
| `X-Forwarded-Proto` | Scheme gốc `http`/`https` do proxy báo | Backend luôn nghĩ request là HTTP hoặc tin header giả mạo |
| `X-Forwarded-Host` | Host phía client nếu proxy truyền | Redirect tới host nội bộ hoặc host không thuộc allowlist |
| `X-Forwarded-Port` | Port ngoài mà client truy cập | Sinh `Location` chứa cổng nội bộ 8080 |
| `X-Forwarded-Prefix` | Prefix ngoài đã được proxy map/rewrite | Redirect thiếu `/portal` hoặc thêm prefix hai lần |

**Cảnh báo bảo mật:** Những header này **có thể bị client đưa vào** nếu edge không lọc/ghi đè đúng và ứng dụng tin mù quáng. Chỉ tin `Forwarded`/`X-Forwarded-*` từ các proxy nằm trong **chuỗi tin cậy được cấu hình rõ**. Đừng “sửa nhanh” bằng cách tin mọi proxy header từ Internet; có thể dẫn đến open redirect, Host header poisoning, sai URL reset mật khẩu hoặc bypass bảo mật.

### 9.2. Cách xác minh trước khi sửa

1. Từ client, đọc `Location` đầu tiên, ghi scheme/host/path.
2. Tìm request ID trong ingress và backend logs cùng thời điểm.
3. Ở ingress, ghi **external scheme/host**, backend upstream target và những forwarding headers do proxy **thực sự tạo sau khi chuẩn hóa**.
4. Ở backend, ghi **scheme/host được framework tin tưởng** để dựng URL, không ghi nội dung token/cookie.
5. Xem cấu hình trusted proxies, TLS termination, redirect policy và app base URL.
6. Thử trong môi trường được phép với request **không thay đổi bảo mật**; sau cấu hình đúng, đo lại từ cùng client.

Nếu có nhiều tầng CDN→LB→Ingress→app, cần theo dõi header có bị ghi đè ở tầng nào. Không gán “backend sinh redirect sai” nếu CDN đã tạo response 301 trước khi request tới backend.

## 10. Canonical host, cổng và path rewrite

### 10.1. Hai chính sách chuẩn hóa hostname đánh nhau

~~~text
CDN rule:      app.example.com → www.app.example.com
Ứng dụng rule: www.app.example.com → app.example.com
~~~

Mỗi rule riêng có thể hợp lệ trong góc nhìn một đội, nhưng kết hợp tạo **vòng lặp hai hostname**. Dùng bảng hop và log `Location` để tìm hai thành phần tạo hai mũi tên. Một thiết kế đúng cần **một canonical hostname nhất quán** xuyên suốt CDN, proxy, app, auth và SEO rules.

### 10.2. Slash cuối, path prefix và URL encoding

~~~text
Proxy:  /portal  → /portal/
App:    /portal/ → /portal

Proxy ngoài:  https://app.example.com/portal/login
Backend:      http://app:8080/login
Location sai: /login                 (thiếu /portal)

Location khác: /portal/portal/login  (prefix bị thêm hai lần)
~~~

Đừng sửa từng rewrite regex khi chưa biết **request URI tới backend**, `Location` mà backend thật trả và `Location` sau khi proxy có thể rewrite. Ký tự slash, percent-encoding, query string và việc chuẩn hóa đường dẫn có thể khiến rule áp sai hoặc ảnh hưởng bảo mật.

### 10.3. Redirect sang cổng nội bộ

Backend chạy `http://10.x.x.x:8080` nhưng người dùng phải truy cập `https://app.example.com`. Nếu app dùng socket local để dựng URL tuyệt đối, nó có thể trả:

~~~http
HTTP/1.1 302 Found
Location: http://backend.internal:8080/login
~~~

Client bên ngoài không giải được tên backend hoặc không có route tới cổng đó. Kiểm tra canonical external base URL, proxy forwarded host/port và cấu hình framework. **Không mở port nội bộ ra Internet** chỉ để client theo được một redirect sai.

## 11. Đăng nhập, session và vòng lặp auth

Một vòng lặp đăng nhập có thể là:

~~~text
GET /dashboard
  → 302 /login
GET /login
  → 302 https://auth.example.com/authorize?...&state=...
IdP xác thực thành công
  → 302 https://app.example.com/callback?code=...&state=...
GET /callback
  → 302 /dashboard
GET /dashboard
  → 302 /login      (vẫn không nhận diện phiên)
~~~

Đây không chỉ là lỗi route. Trạng thái đăng nhập bị **mất hoặc không được chấp nhận** ở một bước: cookie không lưu/gửi, session store không đồng bộ, callback sai, CSRF state/nonce không hợp lệ, hoặc code/token exchange thất bại.

### 11.1. Những dữ kiện cần đối chiếu

| Quan sát | Câu hỏi phân biệt | Nơi xem |
| --- | --- | --- |
| Login thành công ở IdP, app vẫn redirect /login | App đã tạo phiên đăng nhập sau callback chưa? | Auth callback logs, session store, trace ID |
| Có `Set-Cookie` nhưng request sau thiếu cookie | Cookie Domain/Path/Secure/SameSite và browser policy có phù hợp? | DevTools cookie diagnostics, response/request metadata đã che giá trị |
| Chỉ browser A lỗi | Cache, cookie jar, tracking protection, HSTS, extension? | Browser logs và phiên đối chứng sạch |
| Chỉ sau chuyển hostname `app` ↔ `www` lỗi | Session cookie scope có hợp host mới không? | Set-Cookie Domain/Path, canonical host policy |
| Chỉ một pod sau load balancer lỗi | Session store, signing/encryption keys, clock skew, stickiness? | Pod/config hash, session backend, LB logs |
| Callback lại chuyển sang `http://...` | External base URL và proxy scheme/trust đúng chưa? | Auth client configuration, trusted proxies |
| Callback `state` không hợp lệ | State/nonce/correlation cookie có được giữ và khớp? | IdP/app sanitized logs, browser cookie metadata |

`SameSite` và `Secure` đặc biệt quan trọng ở luồng SSO nhiều origin. Cookie `SameSite=Strict` có thể không được gửi trong một số điều hướng cross-site; `SameSite=None` yêu cầu `Secure` trong các trình duyệt hiện đại. Tuy vậy **không tự đổi toàn bộ cookie thành None**: cần xác định thiết kế SSO, các mốc chuyển site và mức an toàn phù hợp. Các browser và policy có thể khác nhau.

### 11.2. OAuth/OIDC redirect URI không phải URL được chọn tùy ý

Identity provider thường kiểm tra `redirect_uri` theo danh sách đã đăng ký. Nếu reverse proxy/app sinh `http://backend.internal/callback` thay vì `https://app.example.com/callback`, IdP có thể từ chối, hoặc trả về endpoint không truy cập được. Đây là lỗi **URL generation/configuration**, không nên sửa bằng cách cho phép wildcard callback không kiểm soát.

Giữ nguyên `state`, `nonce`, PKCE verifier và callback correlation theo cơ chế chuẩn; **không đính kèm code, state hoặc token thật vào ticket**. Chỉ cần hash/ID đã được phép và kết quả hợp lệ/không hợp lệ theo từng bước.

### 11.3. Kiểm tra một lần đăng nhập bằng chuỗi sự kiện

~~~text
09:11:00  /dashboard 302 → /login
09:11:01  /login 302 → IdP /authorize
09:11:08  IdP 302 → /callback
09:11:09  /callback 302 → /dashboard; có Set-Cookie session
09:11:10  /dashboard 302 → /login; request không có cookie session hợp lệ
~~~

**Giả thuyết tốt hơn “auth lỗi”:** phiên không được duy trì ở **bước từ callback sang dashboard**. Phép thử tiếp là kiểm tra vì sao cookie không được gửi/chấp nhận (Domain/Path/SameSite/Secure/session signing), không sửa DNS hoặc mở firewall khi các hop HTTP đã tới backend.

## 12. Redirect cache, CDN và cân bằng tải

Sự cố có thể gián đoạn theo IP/edge hoặc theo cache:

- **CDN tạo 301** trước khi request tới origin, còn app origin có rule khác.
- Một proxy instance vẫn dùng cấu hình canonical cũ sau rolling deploy.
- Một vùng địa lý hoặc CDN POP cache 301/308 khác vùng còn lại.
- Browser giữ permanent redirect cũ dù origin đã sửa.
- A/B deployment hoặc service mesh routing đưa cùng host đến backend với base URL khác.
- Session không được chia sẻ giữa các replica, khiến request sau redirect rơi vào node không nhận diện login.

### 12.1. So edge bằng cách giữ SNI và hostname

Nếu hệ thống có nhiều IP được phép kiểm tra, dùng `curl --resolve` trên từng IP với **cùng hostname, path, method và điều kiện cookie**. Ghi:

| IP/edge | Status đầu | Location | Kết quả hop kế | Deploy/config version |
| --- | ---: | --- | --- | --- |
| `192.0.2.20` | 302 | `/login` | Hợp lệ | Revision A |
| `192.0.2.21` | 301 | `http://backend.internal/login` | Sai đích | Revision B |

Kết quả giả định này **gợi ý lệch cấu hình theo edge**, không chứng minh revision B là nguyên nhân duy nhất nếu chưa đọc log và đối chiếu response được tạo ở CDN hay backend.

### 12.2. Cache headers và tuổi của redirect

Nên ghi `Cache-Control`, `Age`, `Via`, `Server` và header liên quan cache/CDN **nếu được cung cấp và hiểu đúng semantics**. Việc không thấy `Age` không chứng minh cache không tham gia. Một 301/308 có thể được lưu bởi browser hoặc intermediaries theo quy tắc cache; thời điểm deploy so với thời gian cache là bằng chứng hữu ích.

Chỉ purge cache theo phạm vi cần thiết và phê duyệt, không xóa toàn bộ CDN cache để che một vòng lặp chưa tìm nguồn.

## 13. Redirect và ranh giới bảo mật

Redirect có thể thay origin, vì vậy **không chỉ là vấn đề trải nghiệm người dùng**.

### 13.1. Open redirect

Một endpoint kiểu:

~~~text
GET /redirect?next=https://somewhere.example/
→ 302 Location: https://somewhere.example/
~~~

có thể trở thành **open redirect** nếu ứng dụng chấp nhận một URL tùy ý do người dùng cung cấp mà không kiểm soát. Điều này tạo nguy cơ dẫn người dùng sang site giả mạo, đánh cắp thông tin bằng phishing hoặc làm hỏng luồng đăng nhập.

Cách kiểm chứng an toàn:

- Xác định nguồn tạo `next`/`returnUrl` và cách ứng dụng kiểm tra URL đích theo **allowlist/same-origin policy**.
- Không gửi người dùng thực tới domain không xác minh, không gắn token/cookie thật vào URL thử.
- Xem trạng thái ứng dụng khi nhận giá trị không hợp lệ: nên từ chối hoặc đưa về đích an toàn theo thiết kế.
- Không bỏ qua validation chỉ để redirect “theo ý muốn” trong debug.

### 13.2. Header spoofing và Host poisoning

Nếu app tin `X-Forwarded-Host` hoặc `Host` do client bất kỳ gửi vào để dựng absolute URL, attacker có thể khiến server sinh `Location` tới domain giả. Kiểm tra:

1. Edge có **chuẩn hóa/ghi đè** forwarded headers trước khi truyền cho backend không?
2. Backend chỉ tin **known proxies** không?
3. Có canonical external hostname được cấu hình/allowlist không?
4. Log redirect host có bất thường theo nguồn client hoặc theo request headers không?

Không thử giả mạo host/redirect vào domain không thuộc phạm vi được phép. Không dùng thử nghiệm phá chính sách trên môi trường sản xuất.

### 13.3. Credentials và HTTP → HTTPS → HTTP

Redirect sang HTTP từ HTTPS có thể làm rò nội dung URL/query, cookie thiếu thuộc tính bảo vệ hoặc giảm bảo mật của kết nối. Browser hiện đại và API client có thể từ chối downgrade. Không bật option cho phép chuyển Authorization qua mọi host. Không sử dụng `curl -k`, tắt HSTS hoặc vô hiệu hóa kiểm tra TLS để coi việc đi theo đích sai là thành công.

## 14. HTTP redirect khác lỗi gRPC native như thế nào?

**gRPC native** thường sử dụng HTTP/2 với định dạng gRPC riêng. Một RPC không chỉ là “trình duyệt GET rồi đọc 302”. gRPC có đường xử lý gắn với HTTP/2 `:method`, `:path`, `content-type` và **gRPC status trong trailers**. Một gateway trả HTTP 301/302/307/308 không đồng nghĩa gRPC client sẽ **tự động theo Location** như browser.

### 14.1. Phân biệt ba bối cảnh

| Bối cảnh | Điều thường xảy ra | Lỗi cần quan sát |
| --- | --- | --- |
| **REST/browser HTTP** | User agent có thể tự theo 3xx và Location | Redirect loop, wrong host, đổi method, cache/cookie |
| **gRPC native trên HTTP/2** | Client xử lý RPC status, HTTP/2/gRPC semantics; không mặc định follow 3xx như browser | HTTP response không phải gRPC, thiếu `grpc-status`, status mapping hoặc lỗi protocol |
| **gRPC-Web qua browser/proxy** | Traffic qua cơ chế gRPC-Web và fetch/CORS của browser, thường có gateway chuyển đổi | Redirect cross-origin, CORS preflight, cookie, proxy routing, sai content-type/status |

Trên native gRPC, một redirect HTTP từ proxy có thể dẫn tới lỗi RPC hoặc HTTP status được **map thành gRPC status** tùy implementation, chứ không tạo chuỗi redirect hiển thị như trình duyệt. Vì vậy nếu người dùng báo “gRPC service bị redirect sang login”:

- Xác định client dùng gRPC native hay gRPC-Web.
- Ghi **HTTP status thực**, response headers, gRPC status/trailers (nếu có).
- Xem proxy/ingress đang áp rule HTTP auth/login dành cho browser lên endpoint gRPC hay không.
- Kiểm tra ALPN `h2`/HTTP/2 transport, TLS/SNI và listener/cổng gRPC.
- Không mặc định gRPC client có thể hoàn tất một luồng login qua 302.

### 14.2. Ví dụ: SSO middleware trả 302 cho gRPC

~~~text
gRPC client
  POST /orders.OrderService/GetOrder (HTTP/2)
       |
       v
Ingress áp middleware yêu cầu session browser
  HTTP/2 302
  Location: /login
       |
       v
gRPC client không nhận response gRPC hợp lệ
  → RPC thất bại, dù TLS/TCP/HTTP2 ban đầu hoạt động
~~~

**Kết luận đúng:** Gateway/middleware trả HTTP redirect theo ngữ cảnh không phù hợp với giao thức RPC. Cần xác nhận policy xác thực đúng kiểu gRPC (metadata, token hoặc mTLS theo thiết kế), không cấu hình client “follow mọi 302” như giải pháp chung.

### 14.3. Công cụ gRPC cần kiểm tra đúng giao thức

`grpcurl` là công cụ hữu ích khi tổ chức cho phép và server hỗ trợ service reflection, hoặc có proto descriptor tương ứng:

~~~bash
# Ví dụ endpoint gRPC có TLS; "list" cần server reflection được bật.
grpcurl -vv api.example.com:443 list

# Phép thử RPC chỉ nên thực hiện với method không có side effect,
# dữ liệu và quyền truy cập được phê duyệt; cú pháp theo proto thật.
# grpcurl -vv -d '{}' api.example.com:443 package.Service/Health
~~~

Nếu `grpcurl list` báo reflection unavailable, **không chứng minh gRPC server hỏng**: nhiều production server tắt reflection có chủ đích. Cần proto/descriptor được cấp hoặc một health RPC thực sự được hỗ trợ. `grpcurl -plaintext` chỉ dùng khi endpoint **được thiết kế cho h2c/insecure trong môi trường thử nghiệm**, không dùng để bỏ TLS của production.

Với lỗi redirect, so:

| Nguồn | Cần ghi |
| --- | --- |
| gRPC client log | RPC method, target authority, deadline, status và metadata đã che secret |
| Ingress/proxy access log | HTTP/2 status, request `:path`, `:authority`, upstream, response Location |
| Backend gRPC log | RPC có đến backend không, status/trailers nào được tạo |
| TLS/ALPN | Client và proxy thương lượng HTTP/2, đúng SNI/certificate không |
| Auth middleware | Có đang áp flow login browser lên API/RPC không |

### 14.4. gRPC-Web và CORS preflight

gRPC-Web có thể dùng browser fetch/XHR; trình duyệt áp **CORS** và có thể gửi `OPTIONS` preflight. Một redirect cross-origin trên preflight hoặc một endpoint trả 302 sang trang login có thể bị trình duyệt chặn/biến thành lỗi CORS, thay vì hiển thị trang đăng nhập.

Vì vậy, khi DevTools cho thấy “CORS error”:

1. Xem **OPTIONS preflight** có xảy ra và phản hồi status/Location gì.
2. Kiểm tra origin, `Access-Control-Allow-Origin`/methods/headers theo chính sách, không mở `*` tùy ý với credentials.
3. Kiểm tra proxy gRPC-Web có chuyển đúng request đến backend không.
4. Tách lỗi CORS/redirect của browser khỏi lỗi `grpc-status` do backend tạo.

Không tắt CORS hoặc bỏ cơ chế xác thực để xem request chạy được rồi coi đó là sửa lỗi.

## 15. HTTP/2, HTTP/3 và redirect

Các mã HTTP 3xx và ngữ nghĩa `Location` vẫn là khái niệm HTTP xuyên các phiên bản, nhưng **đường truyền và công cụ quan sát khác nhau**:

- HTTP/1.1 thường đi trên TCP; response header dễ xem qua curl/ingress logs.
- HTTP/2 thường đi trên TLS/TCP (h2) và dùng các pseudo-header `:scheme`, `:authority`, `:path`; listener/gateway có thể áp policy theo HTTP version.
- HTTP/3 chạy trên QUIC/UDP, và lỗi ở đường UDP/QUIC có thể khiến client fallback sang HTTP/2 trước khi thấy redirect.

Nếu HTTP/2 trả Location đúng nhưng HTTP/3 trả Location sai, ưu tiên kiểm tra **TLS/QUIC terminator, rule/revision của edge, forwarding metadata và path HTTP/3**. Không lấy kết quả `nc -vz host 443` (TCP 443) làm bằng chứng cho HTTP/3.

Nếu `curl` hỗ trợ:

~~~bash
# HTTP/2 qua TLS/TCP, tùy build curl.
curl -v --http2 --connect-timeout 4 --max-time 12 \
  https://app.example.com/dashboard

# HTTP/3 qua QUIC/UDP, chỉ khi build curl hỗ trợ HTTP/3 và endpoint cho phép.
curl -v --http3-only --connect-timeout 4 --max-time 12 \
  https://app.example.com/dashboard
~~~

Lỗi “option unsupported” chỉ cho thấy tool thiếu tính năng, chưa phải server không hỗ trợ. `--http3` khác `--http3-only` ở hành vi fallback theo build; luôn ghi **protocol thực được sử dụng** khi đối chiếu.

## 16. Log và tracing: tìm “hop đầu tiên sai” tại đúng thành phần

Một access log đầy đủ có thể rất dài, nhưng chẩn đoán redirect cần ít nhất:

| Trường | Tại sao quan trọng |
| --- | --- |
| Timestamp có timezone, request/trace ID | Ghép cùng request xuyên CDN, ingress, app, IdP |
| Source/client type, network path | Lỗi theo site, browser, container hay VPN |
| External scheme/host/port | URL người dùng thực sự gọi |
| Incoming `Host`, `:authority`, `X-Forwarded-*` đã được chuẩn hóa | Backend đang hiểu request origin như thế nào |
| Request method/path và query đã che dữ liệu nhạy cảm | Rule nào áp dụng và method có đổi sau 302 hay không |
| Response status + Location | Ai phát redirect và chỉ đích nào |
| Upstream address + upstream status | Redirect được tạo tại CDN/ingress hay backend |
| Auth state/session result dạng đã làm sạch | Có mất xác thực qua callback/login không |
| Config/revision/edge/node ID | Có lệch rule giữa replica không |

Ví dụ log **mô phỏng**:

~~~text
09:42:01Z edge      req=R1 scheme=https host=app.example.com
                  GET /dashboard → upstream=http://app:8080 → 301
                  Location=https://app.example.com/dashboard

09:42:02Z backend   req=R1 received_scheme=http trusted_proxy=false
                  enforce_https=true → 301 same external URL

09:42:02Z edge      req=R2 scheme=https host=app.example.com
                  GET /dashboard → upstream=http://app:8080 → 301
                  Location=https://app.example.com/dashboard
~~~

**Đủ căn cứ để ưu tiên nghi ngờ:** backend tạo HTTPS redirect dựa trên scheme nội bộ và chưa được cấu hình tin đúng TLS termination proxy. **Chưa đủ căn cứ để tự ý bật trust mọi forwarded header.** Cần xác minh được proxy nào trusted và cấu hình framework đang dùng.

### Ghép log request ID qua redirect

Một redirect sinh request **mới**, nên request ID có thể thay đổi qua từng hop. Có thể phải tương quan bằng timestamp, client session đã ẩn danh, URL, trace context nếu được truyền phù hợp và log của từng dịch vụ. Không giả định mọi hop có cùng ID; không tạo log chứa cookie/token để ghép thủ công.

## 17. Quy trình chẩn đoán thực hành

~~~text
Người dùng báo redirect loop / sai đích
                  |
                  v
        Lấy URL, client, thời gian, proxy
                  |
                  v
      Chụp hop HTTP đầu tiên KHÔNG tự theo
                  |
                  v
    Status có phải 3xx kèm Location không?
       | Không → HSTS/JS/meta refresh/service worker,
       |          DNS/TCP/TLS/HTTP status khác
       | Có
       v
    Resolve Location thành URL tuyệt đối
       |
       +-- Host/scheme/port/path sai ngay?
       |       → URL generation, canonical base URL,
       |         forwarded headers, proxy rewrite
       |
       +-- Đích hợp lý nhưng quay lại URL cũ?
       |       → vòng lặp canonical host, HTTPS enforcement,
       |         auth/cookie/session, rule giữa các proxy
       |
       +-- Đích hợp lý nhưng request tiếp theo lỗi?
       |       → DNS/route/TLS, client redirect policy,
       |         method/body, CORS, endpoint đích
       |
       +-- gRPC native/Web?
               → HTTP/2 status, grpc-status, CORS/preflight,
                 gateway/middleware, tránh giả định auto-follow
~~~

### Tám bước thao tác theo bằng chứng

1. **Chốt triệu chứng:** URL đầy đủ (che token/query nhạy cảm), method, client, error nguyên văn, thời điểm, tần suất và phạm vi.
2. **Kiểm tra tầng thấp đủ dùng:** DNS trả IP nào, route/proxy/TLS và HTTP response đầu tiên. Nếu request chưa tới HTTP thì đừng gọi 3xx là nguyên nhân.
3. **Tách redirect server/client:** DevTools Preserve log, `curl` không `-L` và log server; xác định HSTS/JavaScript so với HTTP `Location`.
4. **Vẽ chuỗi hop:** status, Location nguyên bản, URL resolved, method sau redirect, host/scheme/port, cookie state đã làm sạch.
5. **Đánh dấu hop sai đầu tiên:** A→A, A→B→A, hoặc redirect sang host/port/path không hợp lệ.
6. **Xác định nguồn phát response:** CDN, Ingress, proxy, ứng dụng, auth provider, gRPC-Web gateway; dùng request ID, config revision và log hai phía.
7. **Chọn phép thử phân biệt một biến:** cùng hostname/SNI trên hai IP edge, cùng URL với/không cache, cùng app với session khác, so forwarded scheme hoặc gRPC native/Web theo đúng protocol. Không thay chính sách bảo mật để tạo “pass”.
8. **Báo cáo và xác minh sau thay đổi được duyệt:** đo lại chuỗi từ đúng client; xác nhận nó kết thúc ở URL/HTTP/gRPC response đúng nghiệp vụ, không chỉ “hết too many redirects”.

## 18. Sáu tình huống có lời giải

### Tình huống A — HTTPS termination tạo self-redirect loop

**Bối cảnh giả định:** `https://app.example.com/dashboard` trả `301 Location: https://app.example.com/dashboard` liên tục.

| Dữ liệu | Quan sát |
| --- | --- |
| Browser và curl | HTTP 301 lặp về đúng URL HTTPS |
| Edge/TLS terminator | Client dùng HTTPS, edge chuyển HTTP tới backend |
| Backend app log | Thấy scheme nội bộ HTTP, bật middleware enforce HTTPS |
| Forwarded headers | Backend chưa tin đúng proxy hoặc proxy không truyền scheme đúng |
| DNS/TCP/TLS ngoài | Hoạt động cho mỗi hop |

**Nhận định:** Vòng lặp phù hợp việc backend áp redirect ép HTTPS mà không nhận biết external scheme đã là HTTPS. Cần kiểm tra trust chain/proxy headers và chính sách chỉ ép HTTPS tại một tầng hợp lý; không tắt TLS hoặc tin mọi header từ Internet.

### Tình huống B — Canonical hostname giữa CDN và ứng dụng xung đột

**Bối cảnh giả định:** CDN trả `301 app.example.com → www.app.example.com`; app trả `308 www.app.example.com → app.example.com`.

**Nhận định:** Hai rule chuẩn hóa đối nghịch tạo chu kỳ hai hostname. Cần thống nhất **một canonical host**, đặt rule ở tầng được kiểm soát, xác minh cookie/SEO/HSTS và purge cache chỉ theo phạm vi nếu cần. Không sửa DNS ngẫu nhiên khi phản hồi HTTP đã chỉ rõ hai mũi tên.

### Tình huống C — Redirect tới URL nội bộ sau nâng cấp Ingress

**Bối cảnh giả định:** Sau triển khai ingress mới, người dùng nhận `Location: http://app-svc.cluster.local:8080/login`.

**Bằng chứng:** App tự dựng URL tuyệt đối từ upstream host/scheme/port nội bộ; metadata external base URL/trusted proxy chưa đúng. Client ngoài cụm không phân giải `app-svc.cluster.local`.

**Nhận định:** Sai đích do **URL generation/context proxy**, không phải lý do để công bố DNS nội bộ ra Internet hoặc mở backend port. Đối chiếu `Host`, `Forwarded/X-Forwarded-*`, canonical base URL và cấu hình Ingress rồi đo lại Location.

### Tình huống D — OIDC đăng nhập thành công nhưng quay vòng

**Bối cảnh giả định:** Browser đi `/dashboard → /login → IdP → /callback → /dashboard → /login`.

**Bằng chứng:** Callback trả 302 kèm `Set-Cookie`, nhưng lần GET dashboard sau đó không có cookie session hợp lệ. Cookie Domain chỉ áp cho hostname khác sau chuyển canonical, hoặc SameSite/Secure không phù hợp luồng login.

**Nhận định:** Vòng lặp auth do **phiên không được giữ/không được xác nhận** ở chặng callback→dashboard. Cần kiểm tra cookie attributes và session acceptance, không bỏ CSRF state validation, không nới wildcard redirect_uri của IdP.

### Tình huống E — gRPC native nhận HTTP 302 tới trang login

**Bối cảnh giả định:** gRPC client qua HTTP/2 gọi `/orders.OrderService/GetOrder`, proxy trả `302 Location: /login`. REST/browser dùng cùng domain vẫn đăng nhập bình thường.

**Bằng chứng:** Proxy access log có HTTP 302; gRPC backend không nhận RPC; client báo không nhận phản hồi gRPC hợp lệ, không tự theo redirect.

**Nhận định:** Auth middleware cho browser bị áp nhầm vào **route gRPC**. Cần điều tra policy dự kiến cho gRPC metadata/token/mTLS, HTTP/2 upstream routing và handler; không viết cơ chế follow 302 tới trang login cho RPC như giải pháp mặc định.

### Tình huống F — Một CDN edge còn giữ 301 cũ

**Bối cảnh giả định:** Một nhóm người dùng luôn bị chuyển từ `https://app.example.com` tới `https://old.example.com`, trong khi nhóm khác tới website mới. Origin đã sửa rule.

**Bằng chứng:** Một edge/IP hoặc browser cache vẫn trả 301 cũ; một edge khác trả 200 hoặc chuyển đúng đích. Dùng cùng hostname/SNI/URL và so trạng thái cache, revision tại cùng thời gian.

**Nhận định:** Nghi vấn lệch **cache/edge redirect rule**. Đối chiếu rule/TTL/Age, log CDN và trạng thái browser trước khi purge; không kết luận DNS sai chỉ vì hai người thấy hai URL cuối khác nhau.

## 19. Mẫu ghi sự cố và cách bàn giao

~~~text
Triệu chứng nghiệp vụ và client/runtime: ...
Thời điểm (timezone), phạm vi người dùng/site: ...
URL gốc (che token), method, HTTP version, proxy/VPN: ...
DNS/IP thực, SNI, điểm terminate TLS: ...
Browser HSTS/cache/service-worker state nếu liên quan: ...
Hop 0: request URL, status, Location nguyên bản, resolved URL: ...
Hop 1: request URL, status, Location nguyên bản, resolved URL: ...
Hop 2: ... đến khi kết thúc hoặc lặp
Method/body có đổi? Có redirect cross-origin không?: ...
Cookie/session: chỉ ghi thuộc tính, không ghi giá trị: ...
Ai sinh status/Location: CDN/Ingress/proxy/app/IdP: ...
Forwarded/Host/scheme/port được trusted như thế nào?: ...
Gặp gRPC native/gRPC-Web? HTTP status/grpc-status/CORS?: ...
Đối chứng: cùng URL khác client/edge/cache/session, biến đã đổi: ...
Log/request ID/config revision cho hop sai đầu tiên: ...
Nhận định có chứng cứ, điều còn chưa xác minh: ...
Phép thử phân biệt và đội phụ trách tiếp theo: ...
Kết quả sau sửa: URL/HTTP hoặc RPC nghiệp vụ đúng: ...
~~~

**Bảo vệ dữ liệu:** Header `Location` có thể chứa OAuth `code`/`state`, signed URL hoặc token trong query. Log `Set-Cookie`, `Cookie`, `Authorization`, URL `redirect_uri` và trace từ DevTools có thể chứa credential. Trước khi ghi ticket, che toàn bộ giá trị nhạy cảm; không chia sẻ “Copy as cURL” nguyên bản hoặc cookie jar thực. Chỉ thử trên scope đã được cho phép và tránh replay POST/307/308 có side effect.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Client nhận `302 Location: /login` từ `https://app.example.com/dashboard`. Đây có phải lỗi?

**Đáp án:** Chưa. Đó có thể là điều hướng hợp lệ khi chưa đăng nhập. Cần xem request `/login` và các hop tiếp theo, trạng thái session và đích cuối.

**Câu 2.** Browser báo “Too many redirects”, `curl` không `-L` trả một 301 duy nhất. Hai kết quả có mâu thuẫn?

**Đáp án:** Không. Curl mặc định không theo redirect, nên chỉ đo hop đầu. Browser tự theo nhiều hop và có HSTS/cache/cookie riêng. Ghi từng Location hoặc dùng `-L --max-redirs` có kiểm soát.

**Câu 3.** `307` khác `302` thế nào khi request gốc là POST?

**Đáp án:** `307` yêu cầu giữ method/body khi client theo; `302` có hành vi lịch sử cho phép nhiều client đổi POST thành GET. Khi chẩn đoán, không replay tác vụ ghi dữ liệu bằng `-L` tùy ý.

**Câu 4.** Browser DevTools hiển thị “307 Internal Redirect” nhưng server log không có 307. Điều này có thể do đâu?

**Đáp án:** Trình duyệt có thể nâng HTTP lên HTTPS bởi HSTS. Phải phân biệt navigation nội bộ với response 307 trên mạng.

**Câu 5.** App bên sau LB HTTPS liên tục trả `Location: https://app.example.com/dashboard` cho chính URL đó. Nghi vấn nào ưu tiên?

**Đáp án:** App có thể nhìn thấy HTTP từ LB rồi ép HTTPS, do không nhận đúng external scheme/trusted proxy. Kiểm tra ingress→backend scheme và `Forwarded/X-Forwarded-Proto` đã chuẩn hóa, không tin header client tùy ý.

**Câu 6.** Hai rule: CDN ép `www`, ứng dụng bỏ `www`. Chẩn đoán?

**Đáp án:** Chu kỳ hai hostname do canonical policies đối nghịch. Xác định thành phần trả mỗi Location và thống nhất canonical host.

**Câu 7.** Redirect trả `http://backend.internal:8080/login` cho người dùng ngoài mạng. Có nên mở cổng 8080 ra Internet?

**Đáp án:** Không. Đây là dấu hiệu URL đích được sinh theo upstream nội bộ. Kiểm tra external base URL, Host/scheme/port forwarding và path rewrite.

**Câu 8.** OIDC callback trả 302 về dashboard nhưng dashboard lại 302 về login. Cần kiểm tra bước nào?

**Đáp án:** Session/cookie từ callback tới request dashboard, bao gồm Domain/Path/Secure/SameSite, cookie có được gửi/chấp nhận, session store và state/nonce.

**Câu 9.** Vì sao `curl -I` không phải phép thử tương đương tuyệt đối với người dùng GET?

**Đáp án:** `-I` dùng HEAD; ứng dụng, middleware, proxy hoặc WAF có thể xử lý HEAD khác GET. Cần ghi method và kiểm tra cùng đường request thật.

**Câu 10.** Nếu cần so hai IP edge nhưng không muốn đổi SNI/certificate hostname, dùng phương pháp gì?

**Đáp án:** Trong đường curl trực tiếp, `--resolve 'app.example.com:443:IP'` giữ hostname trong URL trong khi ép IP kết nối. Ghi IP thực và lưu ý proxy có thể tự chọn IP.

**Câu 11.** gRPC native nhận HTTP 302 sang `/login`. Có mặc định tự theo được như trình duyệt?

**Đáp án:** Không. gRPC native dùng semantics RPC trên HTTP/2 và gRPC status/trailers; một response 302 không phải response gRPC thành công. Kiểm tra proxy/auth routing và chính sách gRPC riêng.

**Câu 12.** gRPC-Web từ browser báo lỗi CORS sau một redirect. Điều nào cần xem?

**Đáp án:** Request OPTIONS preflight, response status/Location, origin và CORS allowlist, gateway gRPC-Web và route đến backend. Không tắt CORS để làm triệu chứng biến mất.

**Câu 13.** Sau khi sửa redirect ở server, chỉ một số browser vẫn chuyển tới URL cũ. Nghi vấn?

**Đáp án:** Cached 301/308, HSTS hoặc cache của CDN/browser theo thời gian và chính sách. So edge/cache headers, điều kiện browser và log origin, không mặc định config chưa deploy.

**Câu 14.** Một request HTTP trả 201 với header `Location`. Có phải trình duyệt phải tự theo như 302?

**Đáp án:** Không. `201 Created` có thể cung cấp URI của tài nguyên vừa tạo nhưng không có cùng ngữ nghĩa tự chuyển hướng như các phản hồi 3xx thích hợp.

**Câu 15.** Browser HTTPS hoàn tất TLS nhưng sau redirect nhận HTTP 503. Có thể kết luận TLS thất bại?

**Đáp án:** Không. Đã nhận được phản hồi HTTP ở bước đó. Cần xác định URL cuối, upstream, route, HTTP status và backend log, đồng thời lưu sự khác nhau giữa các hop.

**Bài thực hành kết thúc:** Trong lab hoặc ứng dụng thử nghiệm được phép, chuẩn bị ba luồng: (A) redirect hợp lệ một bước tới trang login, (B) vòng lặp `/a → /b → /a`, (C) redirect tới hostname/port sai do proxy rewrite. Với mỗi luồng, ghi **URL gốc, method, status, Location nguyên bản, URL resolved, request kế tiếp, điểm phát phản hồi và mốc thời gian**. Dùng `curl` không `-L` để thấy bước đầu, sau đó `-L --max-redirs` chỉ cho endpoint GET an toàn. Vẽ chuỗi hop, đánh dấu **bước sai đầu tiên**, nêu **hai giả thuyết cạnh tranh** và chọn một phép thử phân biệt không làm lộ cookie/token hoặc giảm chính sách bảo mật. Nếu môi trường có gRPC/gRPC-Web, giải thích vì sao phép thử redirect của browser không đại diện RPC thật. Bài đạt yêu cầu khi kết luận tách được **chuyển hướng hợp lệ**, **vòng lặp**, **đích sai** và **lỗi ở tầng sau redirect**, kèm giới hạn chứng cứ và bước xử lý tiếp theo.
