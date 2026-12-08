# Đối chiếu truy cập bằng tên với truy cập tới IP và giữ đúng ngữ cảnh giao thức

## Mục tiêu và tình huống cần giải quyết

Trong quy trình khoanh vùng lỗi mạng, một phép thử quen thuộc là: “Truy cập bằng tên miền không được, nhưng dùng địa chỉ IP lại được; vậy chắc chắn DNS lỗi?”. **Kết luận này thường quá sớm.** Khi chuyển từ tên miền sang IP trên thanh địa chỉ, người kiểm tra có thể đã thay đổi đồng thời tên máy trong URL, tên máy trong TLS, thông tin định tuyến HTTP, điều kiện xác thực chứng chỉ, cookie và hành vi ứng dụng. Hai phép thử vì thế có thể đang gửi yêu cầu tới **hai dịch vụ logic khác nhau**, dù chúng cùng dùng một địa chỉ IP.

Bài học thuộc chương **Quy trình khoanh vùng** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là dùng phép đo có kiểm soát để phân biệt lỗi DNS, đường IP, routing, TCP, TLS và HTTP, tránh đổi cấu hình theo phỏng đoán.

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa **tên miền trong URL**, **địa chỉ IP dùng để kết nối**, **TLS SNI**, **xác minh tên trong chứng chỉ** và **HTTP Host / HTTP/2 `:authority`**.
- Dùng `curl --resolve` hoặc `curl --connect-to` để thử một IP cụ thể **trong khi vẫn giữ ngữ cảnh của hostname**.
- Đối chiếu kết quả từ các máy, mạng, IPv4/IPv6 và địa chỉ đích khác nhau bằng phép thử lặp lại được.
- Biết khi nào kết quả gợi ý DNS, khi nào liên quan TCP/TLS/HTTP hoặc reverse proxy/CDN, và bằng chứng nào còn thiếu trước khi khẳng định nguyên nhân.

> **Quy tắc cốt lõi:** Để kiểm tra “cùng một ứng dụng nhưng nối tới IP khác”, hãy giữ nguyên URL và hostname logic, chỉ thay đổi **IP kết nối**. Đừng coi `https://ten-mien` và `https://dia-chi-ip` là hai phép thử tương đương của HTTPS.

## 1. Khi gõ URL, máy khách thực sự làm gì?

Giả sử ứng dụng được truy cập bằng URL `https://app.example.com/login` và DNS tại thời điểm đo trả `203.0.113.10`. Đây là IP thuộc dải dành cho tài liệu minh họa, **không phải máy chủ thật**. Một phiên HTTPS thông thường sẽ trải qua những bước sau:

1. **Chuẩn hóa URL:** Máy khách xác định scheme `https`, hostname `app.example.com`, cổng mặc định `443`, đường dẫn `/login` và các tham số truy vấn.
2. **Xác định IP cần kết nối:** Tên miền được tra cứu theo cơ chế của máy khách và môi trường: DNS hệ điều hành, cache, tệp hosts, DNS qua HTTPS (DoH) của trình duyệt, proxy, hoặc cơ chế ứng dụng khác. Kết quả có thể là nhiều địa chỉ A/AAAA.
3. **Thiết lập đường kết nối:** Máy khách chọn một IP, định tuyến qua interface/gateway, thiết lập TCP tới cổng 443; với HTTP/3, đường vận chuyển có thể dùng QUIC trên UDP 443.
4. **Bắt tay TLS:** Trong trường hợp HTTPS qua TCP thông thường, máy khách gửi **SNI** gắn với hostname `app.example.com` (trừ những ngoại lệ như proxy hoặc cơ chế TLS đặc biệt). Máy chủ chọn cấu hình/chứng chỉ phù hợp; máy khách xác minh chứng chỉ có hiệu lực và được cấp cho tên cần truy cập.
5. **Gửi HTTP:** Yêu cầu HTTP/1.1 có `Host: app.example.com`; HTTP/2 dùng pseudo-header `:authority: app.example.com`. Reverse proxy có thể định tuyến theo tên này, đường dẫn, method, header và cookie.
6. **Xử lý ứng dụng:** Backend có thể chuyển hướng tới tên miền đăng nhập, kiểm tra cookie có thuộc đúng domain, thực thi phân quyền, trả HTML hoặc gọi thêm các API phụ.

~~~text
URL: https://app.example.com/login
  ├─ hostname logic: app.example.com
  ├─ DNS / cache / proxy  ──► IP kết nối: 203.0.113.10
  ├─ transport: TCP 443 (HTTPS/1.1 hoặc HTTPS/2)
  ├─ TLS SNI: app.example.com
  ├─ kiểm tra chứng chỉ cho: app.example.com
  ├─ HTTP Host / :authority: app.example.com
  └─ path + method + headers + cookie: /login + ...
~~~

Một địa chỉ IP có thể phục vụ **nhiều hostname** qua cùng load balancer, ingress, reverse proxy hoặc CDN. Vì vậy, IP chỉ là nơi kết nối ở tầng mạng; nó không đủ để định danh ứng dụng mà người dùng mong muốn.

### Phân biệt rõ từng tên và địa chỉ

| Thành phần | Ví dụ khi truy cập bằng tên | Tác dụng khi khoanh vùng |
| --- | --- | --- |
| Hostname trong URL | `app.example.com` | Xác định đích logic, chính sách trình duyệt, cookie và tên phải kiểm tra trong chứng chỉ |
| IP kết nối | `203.0.113.10` | Xác định địa chỉ đến của TCP/UDP và đường định tuyến |
| TLS SNI | `app.example.com` | Giúp endpoint TLS chọn virtual host/chứng chỉ; có thể ảnh hưởng chính sách truy cập |
| Tên cần xác minh trong TLS | `app.example.com` | Được đối chiếu với SAN và chuỗi tin cậy của chứng chỉ |
| HTTP/1.1 `Host` | `app.example.com` | Chọn virtual host và tuyến HTTP sau khi TLS thành công |
| HTTP/2 `:authority` | `app.example.com` | Mang thông tin authority của request HTTP/2 |
| Path, method, query | `GET /login` | Có thể chọn backend/chức năng khác dù dùng chung tên và IP |

**Cẩn thận với từ “Host”:** `Host` là header HTTP; **SNI** là thông tin của TLS trước khi HTTP được gửi. Thay header HTTP không tự động đổi SNI hay tên được xác minh trong chứng chỉ.

## 2. Vì sao mở IP trực tiếp có thể cho kết quả sai lệch?

Xét bốn cách gọi URL cùng ứng dụng trên HTTPS:

| Phép thử | IP thực tế dùng để nối | TLS SNI và chứng chỉ được kiểm tra theo | HTTP authority | Có giữ cùng ngữ cảnh hostname không? |
| --- | --- | --- | --- | --- |
| `https://app.example.com/login` | Kết quả DNS/thiết lập proxy hiện hành | `app.example.com` | `app.example.com` | Có |
| `https://203.0.113.10/login` | `203.0.113.10` | Tên truy cập theo URL là **IP**; SNI hostname có thể không được gửi | `203.0.113.10` | **Không** |
| URL bằng IP kèm `Host: app.example.com` | `203.0.113.10` | Vẫn dựa trên **IP trong URL** ở phía máy khách; thêm Host không tự sửa SNI/xác minh cert | Có thể là `app.example.com` | **Không đủ** |
| URL bằng tên kèm `--resolve app.example.com:443:203.0.113.10` | Ép thử `203.0.113.10` cho đúng hostname/cổng | `app.example.com` | `app.example.com` | **Có**, khi kết nối trực tiếp và cấu hình khác giữ nguyên |

Ví dụ nếu chạy:

~~~bash
curl https://203.0.113.10/login
~~~

máy chủ có thể trả chứng chỉ dành cho `app.example.com` mà không có IP trong SAN; khi đó curl báo **lỗi không khớp tên chứng chỉ**. Đây là hành vi an toàn hợp lệ, không phải chứng cứ chứng minh HTTPS bằng tên miền bị hỏng. Nếu server sử dụng SNI để chọn ứng dụng, IP trực tiếp có thể trả website mặc định, 404, 421 (Misdirected Request), 403 hoặc nội dung của tenant khác.

Thêm header `-H 'Host: app.example.com'` vào URL IP vẫn chưa làm phép thử tương đương vì TLS diễn ra **trước** HTTP. Tùy phiên bản HTTP, curl có thể chuyển Host tùy chỉnh thành `:authority`, nhưng tên trong URL dùng để xác thực TLS vẫn là IP. Cũng không dùng `-k` hoặc `--insecure` để bỏ qua kiểm tra chứng chỉ rồi kết luận dịch vụ “ổn”: phép thử đó đã loại bỏ một điều kiện quan trọng của truy cập thực.

**Đối với HTTP không mã hóa** (`http://`), không có TLS/SNI, nhưng HTTP Host, port, redirect, cookie và virtual host vẫn có thể khác nhau. **Đối với HTTPS**, cần giữ nhất quán cả TLS lẫn HTTP.

## 3. Thử đúng cách: giữ hostname trong URL, chỉ thay IP kết nối

### 3.1. Xây dựng mốc so sánh bằng tên

Đầu tiên, thống nhất một endpoint **được phép kiểm tra**, chẳng hạn `https://app.example.com/health` nếu hệ thống thực sự có đường dẫn này. Các IP `203.0.113.10` và `203.0.113.11` dưới đây chỉ để minh họa; thay bằng IP hợp lệ của môi trường cần chẩn đoán. Không tự gửi yêu cầu nghiệp vụ có tác dụng phụ khi chưa được phép.

Linux/macOS:

~~~bash
# Quan sát A, AAAA và chuỗi CNAME từ resolver mà dig đang dùng.
dig +noall +answer app.example.com A
dig +noall +answer app.example.com AAAA

# Baseline: URL và hostname theo cách truy cập thông thường của curl.
curl -sS -o /dev/null \
  -w 'code=%{http_code} ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 \
  https://app.example.com/health
~~~

Windows PowerShell:

~~~powershell
# Resolver, A/AAAA và cấu hình DNS trên máy.
Get-DnsClientServerAddress
Resolve-DnsName app.example.com -Type A
Resolve-DnsName app.example.com -Type AAAA

# Gọi rõ curl.exe để không nhầm với alias trong Windows PowerShell cũ.
curl.exe -sS -o NUL -w 'code=%{http_code} ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' --connect-timeout 4 --max-time 15 https://app.example.com/health
~~~

Đọc đồng thời **mã thoát của curl**, thông điệp trên stderr và các chỉ số in ra. `code=000` chỉ cho biết chưa nhận được mã trạng thái HTTP hợp lệ; nó **không** tự chỉ ra DNS, TCP hay TLS là nguyên nhân. Các thời gian `time_namelookup`, `time_connect`, `time_appconnect`, `time_total` là **mốc thời gian tích lũy** tính từ đầu tác vụ; không đọc chúng như độ trễ độc lập của từng lớp.

Lưu ý `dig` và `Resolve-DnsName` không phải lúc nào dùng đúng cơ chế phân giải như trình duyệt: trình duyệt có thể dùng DoH, cache riêng, tệp hosts, proxy hoặc chính sách mạng. Nếu kết quả khác trình duyệt, kiểm tra cơ chế phân giải thực tế của **ứng dụng bị lỗi**.

### 3.2. Ép IP bằng `curl --resolve`

~~~bash
# Cùng URL, cùng hostname trong TLS và HTTP; chỉ thử IP .10.
curl -sS -o /dev/null \
  -w 'code=%{http_code} ip=%{remote_ip} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 \
  --resolve 'app.example.com:443:203.0.113.10' \
  https://app.example.com/health

# So sánh với IP .11 cũng phục vụ cùng hostname.
curl -sS -o /dev/null \
  -w 'code=%{http_code} ip=%{remote_ip} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 \
  --resolve 'app.example.com:443:203.0.113.11' \
  https://app.example.com/health
~~~

PowerShell dùng cú pháp tương đương, thay lệnh `curl` bằng `curl.exe`; có thể giữ chuỗi `--resolve 'app.example.com:443:203.0.113.10'`. Tham số `--resolve` yêu cầu curl dùng bản ghi ánh xạ **hostname:cổng → IP** cho kết nối trong phiên thử, nhưng **URL vẫn là** `https://app.example.com/health`. Curl do đó tiếp tục gửi tên logic phù hợp tới TLS và HTTP, đồng thời vẫn xác minh chứng chỉ đúng hostname.

Với IPv6, cú pháp ánh xạ dùng dấu ngoặc vuông để bao địa chỉ:

~~~bash
curl --resolve 'app.example.com:443:[2001:db8::10]' https://app.example.com/health
~~~

`2001:db8::/32` cũng là dải IP minh họa. Nếu bài toán nghi ngờ đường IPv6, đo riêng `curl -4` và `curl -6` với URL hostname trước, rồi dùng `--resolve` với địa chỉ thuộc đúng họ IP tương ứng. Việc hai lệnh cho kết quả khác nhau có thể đến từ DNS, route hoặc dịch vụ chỉ cấu hình một họ IP.

**Giới hạn quan trọng:** Khi curl đang dùng **proxy HTTP/HTTPS**, việc phân giải và kết nối máy đích có thể do proxy đảm nhiệm. Vì vậy, `--resolve` trên máy trạm **không bảo đảm** proxy sẽ kết nối IP đã ép. Kiểm tra cấu hình proxy, cách thiết lập CONNECT và log proxy; nếu chính sách cho phép, thử đường trực tiếp bằng `--noproxy '*'` và ghi rõ đó là **một điều kiện đo khác**. Không lén bỏ qua proxy hoặc thay đổi route/chính sách chỉ để tạo kết quả đẹp.

### 3.3. Khi nào dùng `--connect-to`?

Lệnh dưới đây cho curl giữ URL logic `app.example.com` nhưng nối tới **địa chỉ đích và cổng được chỉ định**:

~~~bash
curl -sS -o /dev/null \
  -w 'code=%{http_code} ip=%{remote_ip} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 \
  --connect-to 'app.example.com:443:203.0.113.10:443' \
  https://app.example.com/health
~~~

`--connect-to` thay **đích kết nối**, còn hostname của URL vẫn dùng cho SNI, xác minh chứng chỉ và HTTP authority. Khác với `--resolve`, nó có thể chuyển sang **hostname đích khác hoặc cổng khác** (khi làm vậy, phải nêu rõ điều kiện đã đổi); nếu đích là hostname khác thì curl có thể cần phân giải tên đích đó. Khi mục đích chỉ là so sánh các IP của cùng hostname/cổng, `--resolve` thường dễ đọc và dễ đánh giá hơn.

### 3.4. Kiểm tra TLS riêng biệt khi cần

Trên môi trường đã cài OpenSSL:

~~~bash
# Kiểm tra đường TCP/TLS tới IP cụ thể, chủ động gửi SNI
# và xác minh chứng chỉ theo hostname logic.
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -brief </dev/null
~~~

Nếu bắt tay TLS thành công, bạn đã có bằng chứng cho **TCP/TLS và chứng chỉ với SNI đã chỉ định** từ vị trí đo đó; phép thử vẫn **chưa gửi một request HTTP ứng dụng**, nên không chứng minh `/login` hay `/health` hoạt động. Có thể dùng Wireshark hoặc tcpdump trên vị trí được phép quan sát để phân biệt lỗi kết nối, TLS alert và kết nối bị reset; việc mã hóa TLS ngăn quan sát nội dung HTTP nếu không có cơ chế giải mã phù hợp và được cấp phép.

## 4. Giữ nhất quán toàn bộ ngữ cảnh phép thử

Khi so sánh “bằng tên” với “ép IP”, hãy chốt bảng kiểm sau:

| Điều kiện | Cách giữ nhất quán | Sai lệch thường gặp |
| --- | --- | --- |
| Scheme và cổng | `https://...:443` ở cả hai bên | So `http://IP` với `https://ten` |
| Hostname logic và SNI | Dùng URL hostname và `--resolve` | Nhập IP trên thanh địa chỉ, rồi chỉ sửa header Host |
| TLS trust và chứng chỉ | Không tắt xác minh; quan sát SAN, CA, thời gian và SNI | Dùng `-k` làm “đối chứng thành công” |
| HTTP version/ALPN | Giữ chế độ mặc định ở cả hai phép thử; nếu cần ép `--http1.1` thì ép cả hai | So một lần HTTP/1.1 với một lần HTTP/2 hoặc HTTP/3 |
| URL và hành động | Cùng path, query, method, body và kỳ vọng | So trang chủ 200 với API đăng nhập 401 |
| Danh tính và phiên | Cùng tài khoản, chính sách, cookie/token thích hợp; dữ liệu thử nghiệm an toàn | Một lần đã đăng nhập, lần kia chưa |
| Thiết bị/mạng | Cùng máy, VPN, proxy, route, IPv4/IPv6 và thời điểm gần nhau | Chuyển mạng đồng thời với đổi đích |
| Redirect | Ghi nhận mã 301/302/307/308 và đích chuyển hướng | Mặc định theo redirect sang hostname khác rồi cho rằng IP đầu tiên đáp ứng |
| IP/CDN/LB | Ghi IP và cổng kết nối thực, edge/region nếu có | Ép một IP cũ sau khi CDN đã đổi bản ghi DNS |
| Kết quả | Ghi mã thoát, stderr, HTTP status, timing và hành động nghiệp vụ | Chỉ nhìn chữ “Connected” hoặc HTTP 200 |

Đặc biệt, `curl -I` thường gửi **HEAD**; hệ thống có thể không hỗ trợ hoặc xử lý HEAD khác GET. Đừng dùng kết quả HEAD để đại diện cho thao tác GET/POST của người dùng. Khi cần tái hiện POST, chỉ sử dụng endpoint và payload thử nghiệm được phép; đừng lặp lệnh có thể tạo đơn hàng, chuyển tiền hoặc thay đổi dữ liệu.

Với HTTPS sau proxy hoặc qua CDN, có thể còn các lớp lựa chọn tuyến như **SNI, ALPN, Host, đường dẫn, policy WAF, vùng và IP nguồn**. Chỉ cần một lớp thay đổi, phép đối chứng cũng có thể thay đổi ý nghĩa.

## 5. Diễn giải kết quả theo cặp, không theo một lệnh riêng lẻ

Giả sử ba phép thử là:

- **N:** URL hostname bình thường, theo DNS/cấu hình kết nối thực tế của curl.
- **P1:** Cùng URL hostname, ép IP `203.0.113.10` bằng `--resolve`.
- **P2:** Cùng URL hostname, ép IP `203.0.113.11` bằng `--resolve`.

| Kết quả | Nhận định có cơ sở | Cần kiểm chứng tiếp |
| --- | --- | --- |
| N báo lỗi phân giải tên; P1/P2 đạt HTTP mong đợi | Nghi ngờ đường phân giải tên hoặc cache/chính sách DNS của client | Resolver thực tế, A/AAAA/CNAME, hosts, DoH, proxy, timeout, log DNS |
| N lỗi; P1 tốt; P2 lỗi | Có thể một IP/edge/backend bị lỗi, DNS trả hoặc chọn nhầm đường không lành mạnh | IP N thực sự kết nối, health từng edge, TLS/HTTP, route, địa lý |
| N và P1/P2 đều không thiết lập được TCP | Không thể quy riêng cho DNS; có thể route, ACL, firewall, proxy hoặc đích không nghe cổng | TCP timeout/refused, gateway, packet capture, kiểm tra từ mạng khác |
| N và P1/P2 đều TCP được nhưng TLS fail | Tập trung SNI, certificate chain/name, phiên bản TLS, proxy kiểm tra TLS, thời gian máy | Mã lỗi chứng chỉ/TLS alert, cấu hình endpoint, kết quả từ điểm tốt |
| N tốt; P1 lỗi | IP P1 có thể không còn phục vụ hostname, không tới được từ mạng này hoặc bị policy chặn | DNS hiện tại có trả P1 không, IP còn thuộc service không, source IP/region |
| N và P1/P2 đều HTTP 200, nhưng thao tác nghiệp vụ lỗi | Đường mạng cho endpoint thử có thể vẫn tốt; lỗi nằm ở API, xác thực, dữ liệu hoặc frontend | Cùng endpoint/method, log request ID, console ứng dụng và các request phụ |
| URL bằng IP trả 200, URL bằng tên lỗi | Chưa phân loại được: hai URL có thể đi vào hai virtual host khác nhau | Lặp bằng `--resolve`; so SNI, cert, Host/:authority, URL và redirect |

**Quan sát DNS đúng nghĩa:** Nếu N thất bại ở bước phân giải và P1 thành công qua cùng đường mạng, bạn có một giả thuyết DNS mạnh, nhưng vẫn phải xác nhận **cơ chế phân giải mà ứng dụng thật đang dùng** và phạm vi ảnh hưởng. Nếu N phân giải thành công nhưng kết nối vào IP khác P1, sự khác biệt có thể nằm ở A/AAAA, CDN hoặc backend của một địa chỉ, không phải bản thân truy vấn DNS thất bại.

**Chú ý load balancing:** Trình phân giải có thể trả nhiều IP theo thời gian; một kết quả N thành công không bảo đảm các truy cập sau chọn cùng IP. Ghi `remote_ip` và lặp đủ số lần trong cửa sổ lỗi. Nếu có nhiều nguồn đo, so cùng thời điểm; DNS, CDN và proxy có thể thay đổi giữa các lần gọi.

## 6. Ví dụ thực hành: một địa chỉ CDN lỗi TLS

**Bối cảnh giả định:** Người dùng tại chi nhánh A báo `https://app.example.com/login` thỉnh thoảng hiện lỗi chứng chỉ. Cùng giờ, máy khác vào được. Kỹ sư ghi được:

| Phép thử | Quan sát |
| --- | --- |
| DNS tại chi nhánh A | Trả hai A record `203.0.113.10` và `203.0.113.11` (IP minh họa) |
| N, truy cập bằng tên | Có lúc kết nối tới `.10` thành công, có lúc tới `.11` báo lỗi xác minh tên chứng chỉ |
| P1, `--resolve ...:203.0.113.10` | TLS và HTTP theo đúng hostname thành công |
| P2, `--resolve ...:203.0.113.11` | TCP thành công; TLS trả chứng chỉ không khớp `app.example.com` |
| `https://203.0.113.11/login` với `-k` | Trả HTTP 200 của site mặc định, không phải bằng chứng ứng dụng đúng |

**Diễn giải:** Vấn đề có thể ở cấu hình **TLS/SNI/chứng chỉ hoặc định tuyến edge `.11`**, tạo ra lỗi cho một phần các kết nối dùng tên miền. Đây không phải bằng chứng DNS resolver bị hỏng: resolver có thể đã trả một địa chỉ nằm trong bộ IP được công bố nhưng endpoint đó cấu hình sai. Cần kiểm tra `.11` có thực sự là endpoint đang được công bố cho dịch vụ, chính sách SNI của CDN/ingress, cấu hình chứng chỉ tại edge, thời điểm deploy và log xác minh kết nối.

**Kế hoạch xác minh:** Giữ nguyên `https://app.example.com/login`, đo P1/P2 từ ít nhất hai mạng và ghi lỗi TLS cụ thể. Đối chiếu với metric của CDN/ingress theo edge hoặc certificate deployment. Khi cần giảm ảnh hưởng, đội chịu trách nhiệm dịch vụ có thể rút edge không lành mạnh khỏi cân bằng tải theo quy trình; **không** tự sửa hosts, tắt kiểm tra TLS hoặc ép IP trên diện rộng như giải pháp lâu dài.

Một phát biểu dùng được trong ticket:

> Lúc 10:20 UTC+7, truy cập hostname `app.example.com` thất bại không liên tục tại chi nhánh A. Khi giữ nguyên URL/SNI/Host và ép đích, IP `.10` hoàn tất TLS, IP `.11` thất bại vì tên chứng chỉ không khớp. Nghi vấn ưu tiên: cấu hình TLS tại một edge trong tập IP phục vụ dịch vụ. Chưa xác nhận phạm vi người dùng/vùng khác hoặc nguyên nhân thay đổi cấu hình; đang đối chiếu CDN/ingress và chứng chỉ của edge đó.

### Biến thể: DNS nội bộ mới là vấn đề

Nếu `Resolve-DnsName app.example.com` tại chi nhánh lỗi timeout/SERVFAIL, các điểm khác phân giải được; trong cùng mạng chi nhánh, `curl --resolve` tới IP đang phục vụ hợp lệ lại truy cập thành công, kết quả gợi ý mạnh tới **khâu phân giải tên**. Khi đó kiểm tra DNS server mà máy sử dụng, forwarder, route tới resolver, DNS split-horizon, ACL và thời điểm lỗi. Không tự đổi DNS sang máy chủ công cộng vì có thể làm mất phân giải tên nội bộ hoặc sai chính sách truy cập.

## 7. Các trường hợp dễ gây nhầm lẫn

### Reverse proxy và nhiều virtual host

Một ingress có thể phục vụ `api.example.com`, `app.example.com` và `admin.example.com` trên cùng IP. Thay tên trong URL có thể làm thay cả SNI lẫn Host, khiến ingress chọn service khác. Ngay cả khi cả hai cùng trả HTTP 200, đó có thể là **hai ứng dụng khác nhau**. Khi so kết quả, kiểm tra hostname, endpoint, request ID và upstream thực sự.

### Redirect, OAuth/SSO và cookie

Ứng dụng có thể trả 302 tới `login.example.com`, sau đó callback về `app.example.com`. Cookie đặt theo domain, thuộc tính Secure/SameSite và redirect URI của OAuth/SSO phụ thuộc hostname; truy cập IP trực tiếp có thể phá luồng này dù TLS/TCP hoạt động. `--resolve` chỉ áp dụng cho **hostname và cổng được khai báo**; nếu tự động theo redirect sang hostname khác, cần kiểm tra riêng đường đi của hostname mới. Đừng coi trang đăng nhập tải được là bằng chứng đăng nhập đã thành công.

### Proxy, VPN, DNS qua HTTPS và cache

Ứng dụng có thể không tra DNS tại máy mà nhờ proxy phân giải; trình duyệt có thể dùng DoH, trong khi `dig` dùng DNS doanh nghiệp; VPN có thể đẩy DNS resolver và route riêng. Do đó, nếu CLI và trình duyệt khác nhau, phải ghi rõ **client nào, qua proxy/VPN nào, resolver nào và địa chỉ thực sự được kết nối**. Kiểm tra log tại proxy hoặc telemetry phía đích khi trên máy trạm không thấy IP cuối cùng.

### IPv4/IPv6 và cơ chế chọn đường

Một hostname có cả A và AAAA. Máy khách có thể chọn IPv6 trước hoặc dùng cơ chế đua kết nối hai họ IP. Nếu IPv6 không định tuyến đúng, một nhóm máy sẽ lỗi còn nhóm khác dùng IPv4 bình thường. So `curl -4` và `curl -6`, route/interface tương ứng và IP kết nối; tránh xóa AAAA hoặc tắt IPv6 theo phỏng đoán.

### HTTP/3 và TLS trên QUIC

HTTPS trên HTTP/3 dùng **QUIC/UDP 443**, vì vậy phép thử `Test-NetConnection -Port 443` kiểm tra TCP chỉ phản ánh khả năng kết nối **TCP**, không xác nhận HTTP/3 hoạt động. Nếu trình duyệt dùng HTTP/3 nhưng curl đo HTTP/2 qua TCP, đó là hai đường vận chuyển khác nhau. Hãy xác định giao thức thực tế, đối chiếu theo cùng transport hoặc ghi rõ điều kiện thử đã khác.

### CDN, WAF và chính sách dựa trên IP nguồn

Khi đổi mạng hoặc VPN, hệ thống có thể chọn CDN edge mới hoặc WAF có chính sách khác theo IP nguồn, ASN, địa lý. Một IP đích được DNS công bố cũng có thể chỉ phục vụ đúng lưu lượng và chính sách của một vùng. Ép nó từ mạng khác có thể không tái hiện cùng đường sản xuất. Ghi lại điểm xuất phát, vùng/edge và chính sách liên quan trước khi kết luận.

## 8. Quy trình ghi bằng chứng và bàn giao

Thực hiện theo thứ tự:

1. **Đóng khung triệu chứng** bằng một URL, scheme, port, path, method, hành động nghiệp vụ và thời điểm cụ thể.
2. **Thu baseline N:** quan sát DNS thực tế của client, IPv4/IPv6, proxy/VPN, IP kết nối, lỗi curl/trình duyệt, HTTP status và TLS nếu có.
3. **Chọn IP đối chứng hợp lệ:** chỉ dùng IP đã xác nhận thuộc dịch vụ, được cung cấp từ DNS/telemetry hoặc đội vận hành; ghi nguồn và thời điểm lấy IP.
4. **Giữ hostname và ép từng IP:** dùng `--resolve` trên URL gốc; kiểm tra mã thoát, chứng chỉ, SNI, HTTP status và hành động mong đợi.
5. **Kiểm tra từ điểm tốt độc lập:** cùng hostname, cùng IP đích, cùng thời gian gần nhất có thể; tách khác biệt do client/mạng/edge.
6. **Đối chiếu log và gói tin:** DNS query/response, TCP SYN–SYN/ACK/reset hoặc timeout, TLS alert, HTTP status, request ID, trace ID, upstream/edge. Chỉ thu dữ liệu trong phạm vi được phép.
7. **Ghi kết luận có điều kiện:** lớp lỗi hiện tại, phạm vi, kết quả đối chứng, các yếu tố chưa kiểm tra và bước đo tiếp theo; cập nhật khi có bằng chứng mới.

Mẫu ghi vào ticket:

~~~text
Thời gian/múi giờ: ...
Ứng dụng/URL/method/hành động: ...
Client, thiết bị, mạng, VPN/proxy: ...
Resolver và A/AAAA tại thời điểm đo: ...
N (hostname thông thường): IP thực kết nối / exit code / DNS / TCP / TLS / HTTP
P1 (--resolve tới IP 1): IP / exit code / TLS / HTTP / hành động
P2 (--resolve tới IP 2): IP / exit code / TLS / HTTP / hành động
Điểm tốt đối chứng: ...
Mã lỗi/log/trace ID (đã ẩn dữ liệu nhạy cảm): ...
Phạm vi tạm xác nhận và độ tin cậy: ...
Giả thuyết chính; điều chưa xác minh: ...
Chủ sở hữu và phép kiểm tra tiếp theo: ...
~~~

Không đính kèm cookie, Authorization header, access token, mật khẩu, mã MFA hoặc payload nhạy cảm. Nếu phải bật chế độ verbose của curl, lọc các header/URL có chứa thông tin xác thực trước khi chia sẻ log.

## 9. Tự kiểm tra

**Câu 1.** `curl https://app.example.com/` thành công, nhưng `curl https://203.0.113.10/` báo `SSL: certificate subject name does not match`. Có đủ bằng chứng kết luận IP bị lỗi không?

**Đáp án:** Chưa. URL IP khiến TLS xác minh chứng chỉ theo IP thay vì hostname; cần thử `curl --resolve 'app.example.com:443:203.0.113.10' https://app.example.com/` và giữ điều kiện mạng/proxy đồng nhất.

**Câu 2.** `--resolve` tới IP A thành công, tới IP B trả HTTP 503; DNS trả cả A và B. Bước kế tiếp nên làm gì?

**Đáp án:** Ghi IP N thực sự chọn, lặp lại thử B từ điểm đo khác và đối chiếu log/health của backend, load balancer hoặc CDN. Bằng chứng nghiêng về một nhánh đích lỗi; chưa đủ để gán nguyên nhân cho resolver.

**Câu 3.** Lệnh `curl --resolve` ở máy trạm không thay đổi IP mà proxy kết nối. Vì sao?

**Đáp án:** Proxy có thể tự phân giải hostname và thực hiện kết nối đích. Phải xác định cơ chế proxy/CONNECT, kiểm tra log proxy và so một đường trực tiếp chỉ khi chính sách cho phép.

**Câu 4.** `Test-NetConnection app.example.com -Port 443` thành công nhưng trình duyệt lỗi khi dùng HTTP/3. Điều này mâu thuẫn không?

**Đáp án:** Không. Lệnh kiểm tra TCP 443; HTTP/3 chạy QUIC/UDP 443. Cần đo đúng transport và xác nhận giao thức trình duyệt đang dùng.

**Bài thực hành kết thúc:** Với hai IP của một hostname thử nghiệm hợp lệ, hãy lập bảng ghi baseline, `--resolve` tới từng IP, HTTP status, kết quả xác minh TLS, IP thực kết nối và lớp lỗi nếu thất bại. Viết kết luận tối đa ba câu, trong đó nêu rõ **điều đã quan sát**, **điều suy luận** và **điều chưa kiểm chứng**. Một phép so sánh tốt luôn giữ ngữ cảnh giao thức đủ chặt để kết quả phản ánh đúng biến bạn muốn cô lập.
