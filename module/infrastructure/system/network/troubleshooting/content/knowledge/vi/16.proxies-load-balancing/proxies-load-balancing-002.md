# Kiểm tra explicit proxy, biến môi trường proxy và cấu hình bỏ qua proxy

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **explicit forward proxy**, kết nối **direct**, transparent/intercepting proxy và reverse proxy; xác định chặng TCP/TLS nào thực sự được ứng dụng mở.
- Kiểm tra biến môi trường `http_proxy`, `https_proxy`, `all_proxy`, `no_proxy` và biến viết hoa tương ứng, nhận ra khác biệt thứ tự ưu tiên giữa công cụ và runtime.
- Giải thích vì sao **URL dùng HTTPS vẫn có thể kết nối tới proxy bằng HTTP**, qua yêu cầu `CONNECT`; tách TLS tới proxy (nếu có) và TLS tới server đích.
- Kiểm tra cấu hình **bỏ qua proxy (bypass/no_proxy)** theo hostname, domain, IP, CIDR hoặc port khi client hỗ trợ, tránh suy diễn một quy tắc là tương thích với mọi ứng dụng.
- Dùng `curl`, PowerShell, kiểm tra cấu hình Windows, route/socket, proxy access log và phép thử đối chứng để xác định **proxy có được dùng thực hay không**.
- Phân biệt lỗi DNS, TCP, TLS, proxy authentication (`407`), proxy policy (`403`), upstream (`502/503/504`) và vấn đề cấu hình bypass.
- Thu biên bản có bằng chứng, cân nhắc tác động bảo mật của việc bypass và chỉ thay cấu hình đã được duyệt, thay vì chỉnh proxy theo phỏng đoán.

Bài thuộc chương **Proxy và cân bằng tải** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun tập trung xác định triệu chứng, phạm vi ảnh hưởng rồi kiểm tra DNS, IP, routing, TCP, TLS và HTTP bằng phép đo, packet capture và log. Trong môi trường có proxy, rất nhiều kết luận “DNS đích hỏng” hoặc “server cổng 443 đóng” thực chất do người kiểm tra **đã thử một đường khác đường ứng dụng**.

## 1. Hiểu đúng explicit proxy trước khi đo

### 1.1. Bốn con đường dễ bị đánh đồng

```text
A. Kết nối trực tiếp (direct)
Client ---------------- TCP/TLS ----------------> api.example.test:443

B. Explicit forward proxy
Client ---- TCP tới proxy:3128 ----> Forward Proxy
                                        |
                                        +---- TCP/TLS ---> api.example.test:443

C. Proxy tự động theo PAC/WPAD hoặc cấu hình trình duyệt
Browser ---- chọn PROXY hoặc DIRECT theo URL/quy tắc ----> Đường tương ứng

D. Reverse proxy / load balancer của dịch vụ
Client ---- TCP/TLS ----> api.example.test (VIP/CDN/Ingress) ---> Backend
```

**Explicit proxy** là proxy mà client hoặc thư viện **biết địa chỉ và chủ động cấu hình sử dụng**, ví dụ `http://proxy.corp.example.test:3128`. Trong dạng phổ biến, client TCP kết nối **proxy**, proxy là thành phần kết nối tới origin. Phía client **không trực tiếp mở TCP tới origin** trong flow đó.

**Transparent/intercepting proxy** có thể can thiệp/chuyển hướng lưu lượng mạng mà client không cấu hình explicit proxy; phương pháp kiểm chứng khác và có thể cần firewall/router logs. Không suy rằng “không có biến proxy” tức không có thiết bị trung gian.

**Reverse proxy** đứng phía dịch vụ và nhận lưu lượng đến một VIP/hostname mà client tưởng là endpoint; nó không tự động là *forward proxy* do client cấu hình. Một request có thể đi **cả forward proxy lẫn reverse proxy**.

**PAC (Proxy Auto-Configuration)** trả quyết định `PROXY`, `DIRECT` hoặc các phương án khác dựa trên URL/host và môi trường. PAC/WPAD có thể là nguồn proxy của browser, nhưng một ứng dụng CLI **không nhất thiết** đọc hoặc thực thi PAC. Đừng đồng nhất “system proxy” với “mọi ứng dụng dùng proxy đó”.

### 1.2. Explicit HTTP proxy xử lý HTTP và HTTPS khác nhau

Khi client yêu cầu HTTP URL qua HTTP proxy, proxy có thể nhận yêu cầu dạng **absolute-form**:

```http
GET http://service.example.test/status HTTP/1.1
Host: service.example.test
```

Với HTTPS URL qua **HTTP forward proxy**, client thường mở TCP tới proxy và gửi HTTP `CONNECT` để lập tunnel:

```text
Client                         HTTP Proxy                  HTTPS Origin
  |---- TCP tới proxy:3128 ----->|                              |
  |---- CONNECT api.example.test:443 HTTP/1.1 ---------------->|
  |<--- HTTP/1.1 200 Connection Established -----------------|
  |         (tunnel đã sẵn sàng) |                              |
  |------ TLS ClientHello bên trong tunnel -------------------->|
  |<----- TLS handshake origin --------------------------------|
  |------ HTTPS HTTP request --------------------------------->|
  |<----- HTTP response ---------------------------------------|
```

Sơ đồ được rút gọn: `CONNECT` thực sự trao đổi với proxy, còn TLS bên trong tunnel được chuyển tiếp đến origin (hoặc đến thiết bị chủ động chấm dứt TLS nếu doanh nghiệp triển khai inspection). Phản hồi `HTTP/1.1 200 Connection Established` của proxy **không phải** `HTTP 200` từ ứng dụng origin.

Có thể có **HTTPS proxy** (`https://proxy...:port`) nghĩa là client **TLS đến chính proxy**, rồi có thể dùng `CONNECT` để tunnel đến origin và thực hiện **một TLS phiên khác** bên trong. Khả năng HTTPS proxy tùy công cụ/backend TLS. Vì vậy:

> Biến `https_proxy=http://proxy.example.test:3128` có nghĩa “dùng **HTTP proxy** cho **URL đích HTTPS**”, không có nghĩa client đã mã hóa kết nối **đến proxy**.

Phải phân biệt ba tên: **scheme của URL đích**, **scheme của URL proxy**, và **giao thức giữa proxy với origin**. Chúng không phải một trường duy nhất.

## 2. Biến môi trường proxy: tên, phạm vi và giới hạn

Các tên thường gặp:

| Biến | Mục đích thông dụng | Ví dụ giá trị trong lab |
| --- | --- | --- |
| `http_proxy` | Proxy cho URL đích `http://...` ở những công cụ hỗ trợ. | `http://192.0.2.10:3128` |
| `https_proxy` | Proxy cho URL đích `https://...`; **proxy URL** có thể bắt đầu bằng `http://`. | `http://192.0.2.10:3128` |
| `all_proxy` | Proxy dự phòng cho các scheme không có cấu hình riêng, nếu client hỗ trợ. | `socks5h://192.0.2.11:1080` |
| `no_proxy` | Danh sách đích được miễn dùng proxy theo quy tắc client. | `localhost,127.0.0.1,.internal.example.test` |
| `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY` | Biến viết hoa, được một số runtime/công cụ chấp nhận. | Cần kiểm tra hành vi **từng runtime**. |

`192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` là các dải **minh họa**. `.test` là tên dành cho thử nghiệm. Các endpoint/địa chỉ trong bài không có nghĩa là một proxy công khai thực sự tồn tại.

### 2.1. Tên biến không có ý nghĩa giống nhau ở mọi công cụ

Trên hệ Unix-like, tên biến phân biệt chữ hoa và thường: `http_proxy` khác `HTTP_PROXY`. Các công cụ có thể dùng quy tắc khác:

- **curl:** hỗ trợ các tên proxy thông dụng; với HTTP target, `http_proxy` chữ thường được dùng, còn `HTTP_PROXY` viết hoa **không được chấp nhận** vì lý do an toàn trong ngữ cảnh CGI/HTTP header injection. Các proxy environment variables khác có thể chấp nhận biến viết hoa tùy scheme và phiên bản; khi cùng tên khác hoa/thường, cần đọc quy tắc của phiên bản đang dùng. **Không** áp ngoại lệ này cho mọi HTTP client.
- **Go** (`net/http`) có hỗ trợ `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` qua `ProxyFromEnvironment` hoặc transport cấu hình tương đương, có xử lý đặc biệt cho môi trường CGI và một số địa chỉ local. Ứng dụng dùng `Transport.Proxy` riêng có thể khác.
- **Python Requests** thường xem biến proxy của môi trường khi `trust_env` đang bật và chưa bị thay bởi cấu hình ứng dụng; phiên bản, session settings và `NO_PROXY` cần được xác minh.
- **Java** thường có cấu hình riêng như `-Dhttp.proxyHost`, `-Dhttp.proxyPort`, `-Dhttps.proxyHost`, `-Dhttps.proxyPort`, `-Dhttp.nonProxyHosts` hoặc `ProxySelector`; **không được mặc định** JVM tự dùng biến `https_proxy`.
- **Browser/OS** có thể đọc proxy hệ thống, policy doanh nghiệp hoặc PAC, không giống `curl`/SDK.
- **Docker daemon, container và systemd service** chỉ nhìn thấy các biến được truyền vào **tiến trình tương ứng**; export biến ở terminal người trực không tự đổi môi trường của dịch vụ đã chạy.

Trên Windows, tên biến môi trường thông thường **không phân biệt hoa/thường** trong cơ chế biến của hệ thống, nhưng chính **ứng dụng** vẫn có thể áp quy tắc riêng theo key/config. Dùng environment, WinHTTP, WinINet, PAC và browser policy là các con đường khác nhau; phải xác định con đường mà tiến trình thực sự sử dụng.

### 2.2. Thứ tự ưu tiên không thể suy bằng một công thức cho mọi ứng dụng

Một process có thể có nhiều tầng cấu hình:

```text
Cấu hình proxy trong chính ứng dụng / SDK
        |
        +-- Tùy chọn command line (--proxy, --noproxy, ...)
        |
        +-- Config file / secret / service settings
        |
        +-- Environment variables
        |
        +-- System settings / PAC / proxy auto-detect
        |
        +-- Không dùng proxy (DIRECT)
```

Đây **không phải thứ tự ưu tiên tuyệt đối**; sơ đồ chỉ liệt kê các nguồn cần kiểm tra. Từng ứng dụng quyết định dùng nguồn nào, thứ tự nào và có hỗ trợ PAC hay không.

Đặc biệt, với **curl**, một giá trị `no_proxy`/ `NO_PROXY` có thể làm một URL đi **DIRECT ngay cả khi đã có proxy được cấu hình**. Khi ép một phép thử sử dụng proxy bằng `--proxy`, cần xử lý rõ cả `--noproxy` để tránh tưởng “ép proxy” nhưng thực ra client vẫn bypass.

### 2.3. Scope của environment: shell, process, service, container

Biến proxy thường được **kế thừa khi tạo process**. Một chương trình khởi động từ terminal mới có thể nhìn thấy `https_proxy`; một daemon chạy trước đó, service account khác hoặc pod đã được tạo trước thay đổi có thể **không** nhìn thấy giá trị mới.

Ví dụ:

```text
Shell người vận hành: https_proxy=...    [Có]
             |
             +-- curl mở từ shell này       [Có thể dùng]
             |
systemd service chạy dưới user khác       [Chưa biết]
             |
container image/app process               [Chưa biết]
             |
Browser theo enterprise policy            [Có thể dùng PAC riêng]
```

Cần đọc cấu hình **tại đúng điểm chạy ứng dụng**: biến môi trường của service manager/container/task, argument của process, client library, proxy policy. Không `export` ở một shell rồi kết luận service đã đổi đường mạng.

**Bảo mật:** proxy URL đôi khi chứa `user:password@` hoặc token; chỉ kiểm tra tên biến/việc có cấu hình bằng lệnh read-only trước. Không copy toàn bộ `env`, `printenv`, process arguments, log verbose hay cấu hình sang ticket khi có credentials.

## 3. Bỏ qua proxy: hiểu đúng `NO_PROXY` và các rủi ro

Cấu hình bypass trả lời câu hỏi: “Đối với **URL đích này**, client có sử dụng explicit proxy không?” Nó không có nghĩa là tắt mạng, bỏ DNS hoặc bỏ tất cả reverse proxy ở phía dịch vụ.

### 3.1. Các mẫu thường gặp

```text
no_proxy=localhost,127.0.0.1,::1,.internal.example.test
```

Ví dụ trên gợi ý muốn bỏ proxy cho loopback và một số tên nội bộ. Nhưng **cú pháp và semantics phải được xác minh với client thực**:

| Kiểu giá trị | Điều cần lưu ý |
| --- | --- |
| Hostname chính xác `api.internal.example.test` | Một số client còn match subdomain theo quy tắc domain suffix; không tự coi là exact-only. |
| Domain `.internal.example.test` | Dấu chấm đầu và việc bao gồm apex domain có thể khác theo thư viện; phải thử `internal.example.test` và `a.internal.example.test` riêng. |
| IP literal `10.20.8.17` | Việc match IP literal **khác** việc resolve hostname rồi kiểm tra IP kết quả. |
| CIDR `10.0.0.0/8` | Không có hỗ trợ đồng nhất giữa các client; curl hỗ trợ CIDR trong `--noproxy` từ phiên bản nhất định (7.86.0 trở lên). |
| IPv6 loopback `::1` | Cú pháp IPv6 literal và dấu ngoặc tùy công cụ; so trực tiếp với URL thực. |
| Tên kèm port | Một số công cụ có hỗ trợ hoặc quy tắc riêng; không áp ví dụ của curl cho Java/Go/browser. |
| `*` | Trong **curl**, là wildcard bỏ qua proxy cho mọi host; có thể làm phép thử đi DIRECT toàn bộ. Không dùng khi chưa được phép. |
| Danh sách cách nhau dấu phẩy | Thường gặp trong curl/no_proxy, nhưng parsing whitespace/suffix cần xem runtime. |

**Cảnh báo:** Cấu hình `no_proxy` rộng như `*` hoặc các CIDR lớn có thể khiến traffic **bỏ qua gateway bảo mật/ghi log bắt buộc**, làm lộ IP nguồn hoặc thất bại do firewall direct egress. Đây không phải một “mẹo tăng tốc” được phép tự áp dụng trên production.

### 3.2. FQDN không phải lúc nào cũng match theo IP đã resolve

Giả sử:

```text
URL: https://api.internal.example.test/health
DNS (khi truy vấn trực tiếp): 10.40.1.25
NO_PROXY: 10.0.0.0/8
```

Không được mặc định mọi runtime sẽ resolve `api.internal.example.test` rồi match CIDR `10.0.0.0/8`. Nhiều client quyết định dùng proxy **theo hostname URL trước**; hỗ trợ match mạng CIDR, kết quả resolve và cách giải quyết bypass tùy công cụ. Khi kết quả không khớp kỳ vọng, so đúng hostname/IP literal trong request và ngữ nghĩa bypass của runtime.

Ngược lại, nếu URL là `https://10.40.1.25/`, client cần xác thực TLS hostname/IP theo danh tính trong certificate; dùng URL IP để “thử bypass” có thể tạo **lỗi SAN/SNI khác**, không tương đương cùng URL bằng FQDN.

### 3.3. Proxy bypass và split-horizon DNS

Khi **qua forward proxy bằng `CONNECT api.example.test:443`**, proxy thường là bên phân giải tên origin, còn client cần phân giải **tên proxy** (nếu proxy URL dùng hostname). Khi đi **DIRECT**, client thường phải phân giải `api.example.test` bằng resolver của chính nó.

```text
Qua proxy:
Client -> resolve proxy.corp.example.test
Client -> TCP proxy:3128
Proxy  -> resolve api.example.test theo DNS/view của proxy
Proxy  -> connect origin:443

Bypass:
Client -> resolve api.example.test bằng DNS/view của client
Client -> TCP origin:443 trực tiếp
```

Vì vậy hai con đường có thể tới **IP origin khác nhau** do DNS split horizon, CDN geolocation, DNS search domain hoặc policy của proxy. Khi một đường thành công và đường kia thất bại, không vội kết luận lỗi ứng dụng: trước tiên xác định bên nào resolve tên, remote IP nào, source IP nào và có được phép direct egress không.

Với **SOCKS**, `socks5://` và `socks5h://` trong curl có thể khác nhau ở **nơi phân giải hostname** (`socks5h` chuyển hostname để proxy resolve). Không tự áp logic SOCKS cho HTTP CONNECT, và không thay proxy type để thử khi chưa được phép.

## 4. Quy trình tiền kiểm: xác định một flow có thể so sánh

Ghi một câu hỏi cụ thể:

> “Từ process `catalog-client` trong container `app-07`, tại `2026-12-08T10:20:00+07:00`, gọi `GET https://api.partner.example.test/health` nhận `502`. Process có `https_proxy` và `no_proxy`. Cần xác minh request có qua proxy `192.0.2.10:3128` hay bypass; nếu qua proxy, 502 do proxy hay origin?”

Một biên bản tối thiểu:

| Nhóm | Trường phải lấy |
| --- | --- |
| Nguồn | Host/container/pod, process/user, IP nguồn, namespace/VRF, VPN/SSID/route. |
| URL | Scheme HTTP/HTTPS, FQDN, port, path, method, SNI và Host/authority. |
| Proxy | Proxy URL/scheme/port đã che credentials, nguồn cấu hình, PAC/policy nếu có. |
| Bypass | Giá trị và nguồn `no_proxy` đã redact, mẫu dự kiến match, phiên bản client. |
| DNS | IP proxy do client resolve, IP origin do proxy/direct resolve ở thời điểm lỗi. |
| Response | HTTP status của proxy CONNECT (nếu có), HTTP status cuối của origin/gateway, lỗi TCP/TLS. |
| Thời gian | ISO 8601 có UTC offset, timeout connect/total, đồng bộ clock ở các điểm log. |
| Correlation | Request ID/trace ID, 5-tuple trước/sau NAT, proxy access-log ID, upstream host. |
| Phạm vi | Lỗi ở một runtime, một subnet, một route, một user hay mọi nguồn? |
| Lịch thay đổi | Env/config rollout, PAC, egress rule, DNS, proxy cert, LB health. |

**Nguyên tắc đối chứng:** Giữ nguyên hostname, phương thức, đường dẫn, thời điểm gần nhau và source network context; chỉ đổi **một biến điều khiển** (ví dụ dùng proxy bắt buộc so với direct được phép). Nếu đổi đồng thời URL từ FQDN sang IP, bật `-k`, thay VPN và chuyển từ proxy sang direct, kết quả khó giải thích.

## 5. Linux/macOS: xác nhận môi trường mà không lộ bí mật

### Bước 1 — Xem phiên bản công cụ và sự hiện diện biến

Trong Bash, một cách chỉ in **tên** biến có tồn tại hay không, không in URL/credential:

```bash
date --iso-8601=seconds
curl -V

for name in http_proxy HTTP_PROXY https_proxy HTTPS_PROXY all_proxy ALL_PROXY no_proxy NO_PROXY; do
  if printenv "$name" >/dev/null; then
    printf '%s: present (value hidden)\n' "$name"
  else
    printf '%s: absent\n' "$name"
  fi
done
```

Biến có tồn tại nhưng **rỗng** vẫn được báo `present`; cần phân biệt điều này khi diễn giải. Nếu phải xem nội dung `no_proxy` hoặc proxy URL, xem **trong môi trường bảo mật và che user/password/token, query strings, host nội bộ** trước khi đưa vào ticket. Không chạy `env | grep -i proxy` rồi chuyển nguyên output lên kênh công khai.

Không tự gán `http_proxy`/ `https_proxy` trong hồ sơ shell của người dùng, service hoặc Docker config chỉ để thử; thay đổi kéo dài có thể ảnh hưởng nhiều ứng dụng.

### Bước 2 — Đo baseline theo cấu hình mặc định của curl

Trong lab hoặc với endpoint **đọc an toàn** được phép:

```bash
date --iso-8601=seconds
curl --connect-timeout 5 --max-time 20 -sS -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} connect_s=%{time_connect} tls_s=%{time_appconnect} ttfb_s=%{time_starttransfer} http=%{http_code} total_s=%{time_total}\n' \
  https://api.partner.example.test/health
echo "curl_exit=$?"
```

`remote_ip` là **IP peer của kết nối mà curl thấy**; khi đi qua explicit HTTP proxy, nó thường là IP proxy, không phải IP origin. `http_code` là mã HTTP cuối được curl ghi nhận, **không đồng nghĩa** mã trả cho yêu cầu `CONNECT`. Nếu tunnel không thiết lập được, output có thể phản ánh lỗi của proxy; cần xem log và status chi tiết.

Các trường `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là **mốc tích lũy tính từ đầu phép thử**; không được cộng chúng với nhau. Với HTTP proxy, `time_connect` đo kết nối tới proxy, còn hoàn tất kết nối tới origin/TLS nằm trong các bước tiếp theo; cần xem trace để phân ranh từng chặng.

`http=000` thường có nghĩa chưa có HTTP response cuối phù hợp, **không phải mã HTTP 000 do server phát**. Đọc `curl_exit` và thông báo lỗi, đừng chỉ ghi `http=000`.

### Bước 3 — Xem quyết định dùng proxy qua output verbose đã lọc

Khi an toàn để thu log kỹ thuật:

```bash
curl --verbose --connect-timeout 5 --max-time 20 \
  --output /dev/null \
  https://api.partner.example.test/health
```

Output mẫu có thể chứa manh mối:

```text
* Uses proxy env variable https_proxy == 'http://proxy...:3128'
* Trying 192.0.2.10:3128...
* Connected to proxy.corp.example.test (192.0.2.10) port 3128
> CONNECT api.partner.example.test:443 HTTP/1.1
< HTTP/1.1 200 Connection Established
* SSL connection using TLSv1.3 ...
< HTTP/2 200
```

Đây là **ví dụ**, định dạng khác theo curl version/HTTP version/proxy. Các dòng `Trying`, `CONNECT`, `Connected to`, lỗi TLS và HTTP status cho biết phép thử cụ thể đi đâu. Dòng `Uses proxy env variable` là manh mối về cấu hình được phát hiện, còn **CONNECT/access log/remote peer** mới giúp kiểm chứng đường thật.

**Cảnh báo nghiêm trọng về log:** `--verbose` có thể hiển thị `Proxy-Authorization`, `Authorization`, cookie, hostname nhạy cảm hoặc URL proxy có credential. Không lưu/chia sẻ output nguyên vẹn; lọc bí mật tại nơi có quyền, tuân thủ quy trình quản lý secrets. Nếu proxy yêu cầu xác thực, ưu tiên công cụ và log chẩn đoán được tổ chức phê duyệt.

### Bước 4 — So ba đường thử, nhưng chỉ khi được phép bypass

Sử dụng cùng hostname/GET endpoint và timeout. Đây là phép đo **tách biệt**, không thực hiện lặp quá mức:

**A — Theo cấu hình hiện hữu (mặc định):**

```bash
curl -sS --connect-timeout 5 --max-time 20 -o /dev/null \
  -w 'default: peer=%{remote_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.partner.example.test/health
```

**B — Ép một HTTP proxy cụ thể, đồng thời vô hiệu danh sách bypass của curl trong *một lệnh*:**

```bash
curl --proxy http://192.0.2.10:3128 --noproxy '' \
  -sS --connect-timeout 5 --max-time 20 -o /dev/null \
  -w 'forced-proxy: peer=%{remote_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.partner.example.test/health
```

`--noproxy ''` đặt danh sách bỏ qua proxy thành rỗng trong phép thử curl, tránh giá trị `no_proxy` môi trường khiến `--proxy` bị bypass. Phép thử B chỉ xác nhận **proxy được chỉ định**, không tự tái hiện proxy credentials, PAC hoặc chính sách đặc biệt của ứng dụng thật.

**C — Chỉ khi chính sách cho phép direct egress, bỏ proxy trong *một lệnh*:**

```bash
curl --noproxy '*' -sS --connect-timeout 5 --max-time 20 -o /dev/null \
  -w 'direct: peer=%{remote_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.partner.example.test/health
```

`--noproxy '*'` yêu cầu curl đi trực tiếp tới host thay vì explicit proxy. **Không chạy phép thử C nếu tổ chức yêu cầu mọi traffic đi qua proxy**; khi đó có thể so proxy log, policy và một nguồn lab đã được phê duyệt thay thế. Không biến lệnh này thành cấu hình vĩnh viễn.

Phân tích:

| Kết quả | Điều gợi ý | Chưa được kết luận |
| --- | --- | --- |
| A có peer là proxy, B giống A, C trực tiếp thành công | Proxy path có thể gây lỗi khi A/B fail, nhưng cần xem proxy log. | Proxy chắc chắn hỏng; có thể policy/chứng thư/upstream khác. |
| A đi direct, B qua proxy và thành công | `no_proxy`/cấu hình có thể khiến A bypass; direct path có thể bị chặn. | Chỉ riêng `no_proxy` là lỗi; cần xác minh app runtime khác curl. |
| A/B qua proxy trả `407` | Proxy authentication/permission là nhánh cần kiểm tra. | Origin từ chối client; tunnel có thể chưa tạo. |
| B báo `CONNECT 200` nhưng TLS thất bại | Proxy tunnel được thiết lập, lỗi có thể ở origin TLS hoặc inspection. | Toàn bộ end-to-end HTTPS thành công. |
| B thành công còn C không kết nối được | Proxy path cung cấp đường đến origin; direct egress có thể không được phép hoặc không có route/DNS phù hợp. | Cổng HTTPS origin đóng cho tất cả nguồn. |
| A thành công, B thất bại, C thành công | A có thể không đi proxy B hoặc dùng proxy khác; cần xác minh. | Bị lỗi một component duy nhất mà không tra cấu hình thật. |

Đừng coi status HTTP khác nhau là so sánh hoàn hảo nếu mỗi đường đi tới origin IP, backend, vùng DNS, TLS inspection hoặc proxy caching khác nhau. Ghi `remote_ip`, source, proxy access log, backend IP và HTTP response headers tương ứng.

### Bước 5 — Kiểm tra source, route và socket ở đúng chặng

Nếu client kết nối explicit proxy `192.0.2.10:3128`, câu hỏi routing ở **client** là đến **proxy**, không phải đến `api.partner.example.test`:

```bash
ip -4 route get 192.0.2.10
ss -ntp
```

Route lookup chỉ cho **tuyến dự kiến**, còn `ss` là ảnh chụp socket đang tồn tại; kết nối ngắn có thể mất trước lúc đo. Nếu cần capture có filter nhỏ:

```bash
sudo tcpdump -i enp2s0 -nn -tttt -c 40 \
  'host 192.0.2.10 and tcp port 3128'
```

Chỉ làm trên interface thực được phép; với HTTPS proxy, nội dung trao đổi đến proxy có thể được mã hóa nên không đọc được HTTP CONNECT trong PCAP thô. Với HTTP proxy qua TCP plaintext, CONNECT có thể hiện rõ nhưng **không bắt payload chứa token/credentials** ngoài phạm vi cho phép.

Ở **proxy**, câu hỏi định tuyến là từ **proxy đến origin/backend**; cần thu route, DNS view, firewall/NAT, TCP/TLS và log proxy theo cùng request. `ip route get <origin-IP>` chạy trên client không thể đại diện cho đường proxy → origin.

## 6. Windows: tách Environment, WinHTTP, WinINet, PAC và ứng dụng

Windows thường có nhiều nguồn cấu hình cùng tồn tại:

- **Environment của process**: `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`... được các CLI/SDK hỗ trợ theo cách riêng.
- **WinHTTP proxy settings**: thường liên quan ứng dụng/dịch vụ dùng WinHTTP; xem bằng `netsh winhttp show proxy`.
- **Windows Internet Settings/WinINet**: có thể chứa manual proxy và PAC auto-config của user, đồng thời chịu policy doanh nghiệp.
- **Browser enterprise policy**: có thể đặt proxy/bypass/PAC riêng cho browser.
- **VPN/client security/agent**: có thể quyết định route hoặc dùng local proxy theo cơ chế riêng.

**Không thể suy từ một lệnh `netsh winhttp show proxy` rằng Chrome, Edge, PowerShell, Java và curl.exe cùng dùng một proxy.**

### 6.1. Kiểm tra proxy environment trong process PowerShell

Ví dụ chỉ hiển thị tên và trạng thái, **không in credential**:

```powershell
Get-Date -Format o

'HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NO_PROXY' | ForEach-Object {
  $v = [Environment]::GetEnvironmentVariable($_, 'Process')
  [pscustomobject]@{
    Name = $_
    Present = ($null -ne $v)
    NonEmpty = (-not [string]::IsNullOrEmpty($v))
  }
}
```

Câu lệnh này đọc **môi trường process PowerShell hiện tại**, không tự tiết lộ môi trường của service đang chạy tài khoản khác. Nếu ứng dụng được launch bởi service manager, task scheduler hoặc container, phải kiểm tra nguồn cấu hình tương ứng theo quyền được cấp.

### 6.2. Kiểm tra WinHTTP và cấu hình Internet Settings

```powershell
netsh winhttp show proxy

Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' |
  Select-Object ProxyEnable,ProxyServer,ProxyOverride,AutoConfigURL
```

Các trường `ProxyEnable`, `ProxyServer`, `ProxyOverride`, `AutoConfigURL` có thể cung cấp manh mối về manual proxy và PAC ở **user hiện tại**. Không mặc định chính sách quản trị hoặc runtime khác đều dựa trực tiếp vào key đó. Kết quả có thể tiết lộ hostname nội bộ, URL PAC hoặc bypass list; **lọc trước khi chia sẻ**.

Các lệnh trên là đọc; không dùng các lệnh `set proxy`, `reset proxy`, import registry hoặc thay PAC trước khi có bằng chứng và phê duyệt.

### 6.3. Thử curl.exe và quan sát đúng phiên bản

```powershell
curl.exe -V
curl.exe --connect-timeout 5 --max-time 20 -v https://api.partner.example.test/health
```

Dùng `curl.exe` để tránh nhầm alias `curl` của PowerShell cũ với `Invoke-WebRequest`. `curl.exe` thường đọc các biến môi trường proxy được hỗ trợ, không nhất thiết tự dùng PAC/WinINet giống browser. Đối chiếu `Trying`, `CONNECT`, `Proxy-Authenticate`, `remote peer` và kết quả TLS; **loại bí mật khỏi verbose log**.

Nếu browser hoạt động trong khi PowerShell/curl.exe thất bại, so **proxy policy/PAC của browser, CA trust, client DNS, auth context và đường egress** trước khi kết luận có lỗi mạng. Nếu browser nhận proxy bằng PAC mà curl.exe đi DIRECT, hai phép thử không đo cùng flow.

## 7. Gỡ nhầm các lỗi proxy với DNS, TCP, TLS và HTTP

### 7.1. Lỗi “Could not resolve proxy” khác “Could not resolve host”

```text
Proxy mode:
Client -- DNS tìm proxy.corp.example.test --> TCP proxy:3128 --> CONNECT origin:443
                           |
                      Lỗi ở bước này:
                      không resolve được proxy

Direct mode:
Client -- DNS tìm api.partner.example.test --> TCP origin:443
                           |
                      Lỗi ở bước này:
                      không resolve được origin
```

Nếu client dùng proxy bằng hostname, **client cần resolve proxy**. Origin có thể được proxy resolve theo DNS view khác. Một lỗi `Could not resolve proxy` không chứng minh DNS origin sai. Ngược lại, đi DIRECT có thể lộ một lỗi split DNS vốn bị che khi đi qua proxy.

Để chứng minh bên nào resolve tên, cần log/capture DNS ở đúng điểm và công cụ/kiểu proxy phù hợp. HTTP proxy nhận CONNECT bằng hostname thường tự resolve origin, nhưng một proxy có thể chuyển tiếp qua upstream khác, cache DNS hoặc nhận IP literal; không suy mọi triển khai giống nhau.

### 7.2. HTTP 407: Proxy Authentication Required

Khi proxy đòi xác thực hoặc credentials không được chấp nhận, nó có thể trả:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="Corporate Proxy"
```

Mã `407` và `Proxy-Authenticate` nói về **xác thực với proxy**. Không nhầm `Proxy-Authorization` với `Authorization` dành cho origin, và không đưa credential vào URL/lệnh/lịch sử shell chỉ để thử. Dùng cơ chế xác thực/secret manager đã được đội security phê duyệt, đồng thời kiểm tra danh tính người dùng/service account và policy của proxy.

Một browser có thể tự dùng integrated authentication, trong khi một CLI chạy dưới service account không có quyền tương ứng. Sự khác biệt là **auth context**, chưa chứng minh cổng 3128 bị block.

### 7.3. HTTP 403, 502, 503 và 504

| Kết quả | Giả thuyết ưu tiên | Phép kiểm chứng |
| --- | --- | --- |
| `403` từ proxy hoặc WAF | Policy từ chối đích, domain, source/user, method hoặc category. | Proxy decision log, rule ID, request ID; xác định ai phát 403. |
| `502` từ proxy | Proxy kết nối upstream lỗi, TLS handshake lỗi, reset hoặc nhận response không hợp lệ. | `upstream_connect`, TLS errors, DNS của proxy, route/ACL proxy → origin. |
| `503` từ proxy | Proxy/cluster quá tải, maintenance, no healthy upstream, circuit breaker. | Proxy health, backend pool, queue/resource, response details. |
| `504` từ proxy | Proxy hết thời gian chờ upstream. | Connect vs read vs total deadline, backend log và timing từng chặng. |
| `407` từ proxy | Chưa xác thực với proxy hoặc không đáp ứng auth policy. | `Proxy-Authenticate`, proxy access/auth log; không đổi root CA để xử lý. |
| `CONNECT 200` nhưng HTTPS lỗi sau đó | Tunnel đã được thiết lập, nhưng TLS/HTTP origin có thể lỗi. | Phân biệt proxy CONNECT status với final HTTP status và TLS log. |

**Mã 502/503/504 trên client không tự chứng minh proxy đã tạo mã**, vì reverse proxy/origin khác cũng có thể tạo rồi forward. Cần request ID, `upstream_status`, `response_code_details`, proxy access log và trace ở từng chặng. Header `Server` hoặc `Via` chỉ là dấu hiệu, không đủ kết luận nguồn sinh mã.

### 7.4. TLS: trust đến origin và trust đến proxy là hai câu hỏi

Một HTTPS request qua **HTTP proxy tunnel** thường có TLS từ client tới origin bên trong tunnel. Một **HTTPS proxy** còn có TLS tới proxy, có thể đòi **CA trust riêng** cho proxy server.

Khi tổ chức dùng TLS inspection, client có thể thấy chứng thư origin **được ký lại bởi enterprise CA**. Nếu CA doanh nghiệp không được runtime tin cậy, lỗi certificate verification xuất hiện mặc dù TCP/CONNECT thành công.

Thu:

- Hostname/SNI, certificate issuer/SAN/fingerprint do **client thực** nhận.
- CA bundle/trust store của ứng dụng, Java/container/browser khác nhau thế nào.
- Lỗi thuộc **TLS tới proxy** hay **TLS bên trong tunnel tới origin/inspection**.
- Có thay proxy CA, intermediate hoặc policy gần thời điểm bắt đầu lỗi không.

**Không** dùng `curl -k`, `--proxy-insecure` hoặc custom trust-all làm giải pháp lâu dài. Nếu cần thí nghiệm riêng trong lab, phải ghi rõ việc vô hiệu xác thực làm giảm độ tin cậy của kết quả và cần phê duyệt.

### 7.5. WebSocket, gRPC và HTTP/3/QUIC

- **WebSocket** có thể cần HTTP Upgrade (HTTP/1.1) hoặc cơ chế khác qua proxy; phiên bản/chính sách proxy ảnh hưởng khả năng tunnel/forward.
- **gRPC** thường dùng HTTP/2, yêu cầu ALPN/h2 và xử lý headers/trailers; một proxy chỉ hỗ trợ HTTP/1.1 cho upstream có thể gây lỗi khác HTTP GET thông thường.
- **HTTP/3/QUIC** chủ yếu chạy trên UDP/443. Một HTTP/1.1 forward proxy với `CONNECT` TCP truyền thống **không tự hỗ trợ** UDP QUIC. Một số triển khai có các cơ chế mới như CONNECT-UDP/MASQUE, nhưng phải xác minh client/proxy hỗ trợ thực.
- Proxy có thể giới hạn CONNECT theo destination port, hostname hoặc chính sách auth; thành công trên TCP/443 không tự suy ra HTTP/3 hay gRPC qua một đường khác cũng hoạt động.

Nếu mục tiêu là kiểm tra ứng dụng cụ thể, dùng request của **đúng protocol**, không dùng HTTP/1.1 `GET /health` làm chứng cứ kết luận cho một RPC gRPC/mTLS hoặc QUIC handshake.

## 8. Đối chiếu proxy access log, routing và packet capture

### 8.1. Một request có ít nhất hai kết nối mạng

```text
Client 10.20.8.17:54231
       |
       | TCP: 10.20.8.17:54231 -> 192.0.2.10:3128
       v
Forward proxy 192.0.2.10
       |
       | TCP: 198.51.100.8:60321 -> 203.0.113.20:443
       v
Origin api.partner.example.test
```

Địa chỉ/cổng trong sơ đồ là ví dụ và có thể bị NAT đổi tiếp. **5-tuple của client → proxy và proxy → origin là hai flow độc lập**. Nếu tìm log origin theo IP `10.20.8.17` nhưng proxy dùng SNAT `198.51.100.8`, có thể không thấy kết quả dù request đã tới origin.

Với HTTP proxy, client có thể thấy `remote_ip=192.0.2.10`. Điều này **không có nghĩa origin IP là `192.0.2.10`**. Ở proxy, cần log kết nối upstream: hostname/đích, upstream IP/port, connect latency, HTTP status và ACL/auth decision.

### 8.2. Những trường cần xin từ proxy

| Trường log | Câu hỏi giải đáp |
| --- | --- |
| `timestamp`, timezone, proxy node/cluster | Khi nào và trên node nào request xuất hiện? |
| Client IP/user/service identity đã ẩn danh | Có đúng nguồn/nhóm chính sách đang lỗi không? |
| Target hostname/port, method `CONNECT` hoặc HTTP URL | Proxy đã nhận đúng đích hay client chỉ gọi proxy nhưng không gửi request hợp lệ? |
| Proxy auth result, policy/rule ID | Có `407`, `403`, policy bypass/chặn không? |
| Proxy response status và nguồn phát | Proxy tự sinh lỗi hay forward response origin? |
| Upstream address, DNS resolve result, egress interface | Proxy thực kết nối IP nào và đi đường nào? |
| Upstream connect/TLS timing, total duration | Timeout ở connect, TLS hay read/HTTP? |
| Request/trace ID và retry attempts | Có thể ghép với log origin/backend không? |
| TLS inspection/certificate policy (nếu có) | Client đang thấy chứng thư nào, trust path nào? |

Không phải mọi proxy có tất cả trường; log có thể sampling, log pipeline delay hoặc không ghi TLS nội dung. Việc không tìm thấy request ID **không tự chứng minh request không tới proxy**. Trước khi kết luận, xác minh khung thời gian, log node, ID mapping, cache và sampling.

### 8.3. Sử dụng capture có giới hạn và đúng điểm

Trên client (nếu được phép):

```bash
sudo tcpdump -i enp2s0 -nn -tttt -c 40 \
  'host 192.0.2.10 and tcp port 3128'
```

Trên proxy (chỉ do owner thực hiện):

```bash
# Ví dụ lọc các gói TCP tới một origin IP tại egress
sudo tcpdump -i eth1 -nn -tttt -c 40 \
  'host 203.0.113.20 and tcp port 443'
```

Chú ý proxy có thể đi route khác, chọn upstream proxy khác hoặc dùng nhiều origin IP. Capturing một interface sai hoặc một IP origin từ DNS **ở client** không đủ. Hãy xác định IP thực mà **proxy** kết nối theo log.

Bảo mật: capture TCP với HTTP proxy plaintext có thể chứa CONNECT URL, headers hoặc credentials. Đừng thu payload ngoài phạm vi, không xuất PCAP sang ticket rộng, áp retention/phân quyền. Với HTTPS proxy, capture không có khóa giải mã được phép sẽ không đọc thấy nội dung CONNECT trong tunnel TLS phía ngoài.

## 9. Tình huống A — `no_proxy` khiến ứng dụng đi DIRECT bất ngờ

**Bối cảnh giả định:** Một service trong container gọi `https://api.partner.example.test/health`, bị TCP connect timeout. Chính sách mạng yêu cầu toàn bộ kết nối tới partner đi qua forward proxy `192.0.2.10:3128`. Một người trực thử `curl --proxy` từ laptop thì chạy tốt.

**Bằng chứng trong container:**

```text
https_proxy=http://192.0.2.10:3128
no_proxy=.partner.example.test,localhost
URL=https://api.partner.example.test/health
route DIRECT tới origin: không có egress được phép
proxy log: không ghi được request tương ứng trong cửa sổ lỗi
```

Các giá trị chỉ minh họa; không nên xem log thiếu ở proxy là bằng chứng duy nhất.

**Trình tự khoanh vùng:**

1. Xác nhận chính process trong container đọc `https_proxy` và `no_proxy` nào; không lấy môi trường của laptop làm đại diện.
2. So **quy tắc match `.partner.example.test` của runtime**: URL có bị chọn DIRECT không? Dùng log/trace client và socket thực.
3. Nếu được phép, thử ép proxy **trong một lệnh** bằng `--proxy ... --noproxy ''`, cùng URL và source container, ghi peer và request ID.
4. Xem firewall egress logs cho flow trực tiếp tới IP origin; đối chiếu log tại proxy khi ép proxy.
5. Nếu đúng là bypass ngoài ý muốn, chủ config ứng dụng/egress phê duyệt **thu hẹp danh sách bypass**, theo dõi tác động các domain nội bộ; không xóa `no_proxy` toàn hệ thống.

**Kết luận hợp lệ:** Nếu log client/flow xác nhận direct path và proxy-forced test thành công, `no_proxy` là một nguyên nhân ứng viên mạnh. Vẫn cần kiểm tra cấu hình/allowlist và DNS view cho IP thực trước khi triển khai thay đổi.

## 10. Tình huống B — Browser hoạt động, Java service bị `407`

**Bối cảnh:** Browser theo PAC của tổ chức đi qua proxy, dùng cơ chế đăng nhập doanh nghiệp; trang HTTPS hoạt động. Java service chạy account khác, gửi `CONNECT` đến cùng proxy nhưng nhận `HTTP 407`.

**Bằng chứng:**

```text
Browser:
  PAC -> PROXY proxy.corp.example.test:3128
  Proxy auth: thành công theo policy
  HTTPS origin: OK

Java service:
  Proxy TCP connect: thành công
  CONNECT origin:443: có gửi
  Proxy response: 407 Proxy Authentication Required
```

**Diễn giải:** DNS, route và TCP tới proxy có thể **đã hoạt động**. Vấn đề ở cơ chế **xác thực/ủy quyền proxy** của service account hoặc cấu hình proxy auth trong Java. Browser thành công không chứng minh Java dùng cùng identity, PAC implementation hoặc credential store.

**Bước kế tiếp:** đội app/security kiểm tra Java proxy selector/authenticator, auth method proxy chấp nhận, service identity, log `407` và policy domain. Không gắn mật khẩu vào URL hoặc mở `proxy_auth=any` theo phỏng đoán.

## 11. Tình huống C — Chạy qua proxy được, bypass lỗi TLS certificate

**Bối cảnh:** Một service truy cập partner HTTPS qua proxy, sau đó có thay đổi bypass cho một domain. Request đi DIRECT tới origin và báo certificate verify failed.

Các khả năng cần phân biệt:

- Proxy path có TLS inspection và client tin enterprise CA, trong khi đường DIRECT thấy certificate chain khác.
- Origin phục vụ các chứng thư khác theo **IP/backend/SNI**; bypass làm DNS client chọn IP khác.
- Client application có CA bundle riêng; không phải lỗi ở proxy.
- Chỉ endpoint direct bị sai SAN/intermediate hoặc không được phép kết nối theo policy.
- Một proxy trước đó đã xử lý TLS tới origin bằng trust store **của proxy**, client thực chưa trực tiếp xác thực origin theo cùng cách.

**Đo kiểm:** với cùng hostname/SNI, lấy fingerprint/SAN/issuer và chain thực ở mỗi đường, remote IP, CA trust của client, điểm TLS termination; so client log và proxy/edge log. **Không bật `-k`** để che lệch trust. Đường đi thay đổi là một biến cần ghi trong báo cáo chứ không tự quy thành “proxy làm hỏng TLS”.

## 12. Tình huống D — Proxy báo `502` nhưng direct trả `200`

**Bối cảnh giả định:** Một API request qua proxy trả `502` trong khi phép thử DIRECT có phê duyệt trả `200`.

Log proxy cho một request:

```text
time=2026-12-08T10:25:30+07:00
client=10.20.8.17 request_id=req-proxy-42
method=CONNECT target=api.partner.example.test:443
proxy_connect_accepted=yes
upstream_ip=203.0.113.20
upstream_connect_status=failed
proxy_status=502
detail=upstream_connect_error
```

Dữ liệu là ví dụ; trường log phụ thuộc sản phẩm proxy.

**Diễn giải:** Proxy đã nhận request nhưng **đường proxy → origin** có lỗi. DIRECT thành công từ client không chứng minh proxy có cùng source IP, DNS view, routing, firewall, egress region hoặc ACL đến origin.

**Bước tiếp:** từ chính proxy hoặc log proxy egress, xác minh upstream DNS/IP, route, source NAT, TCP SYN/SYN-ACK, firewall/allowlist partner và listener; nếu proxy dùng thêm parent proxy, kiểm tra chặng tiếp theo. Không lập tức tăng timeout hoặc xóa proxy khỏi cấu hình ứng dụng.

## 13. Bảng quyết định theo dấu hiệu

| Dấu hiệu quan sát | Nhánh ưu tiên | Điều phải kiểm chứng thêm |
| --- | --- | --- |
| `curl` kết nối trực tiếp origin dù có `https_proxy`. | Bypass match, CLI options, config precedence hoặc runtime không đọc biến. | `NO_PROXY`, command-line flags, `remote_ip`, socket và proxy log. |
| Browser dùng PAC chạy tốt, CLI timeout. | Hai đường proxy khác nhau hoặc CLI không dùng PAC. | Browser policy/PAC decision, CLI env, proxy address, direct egress. |
| Proxy URL không phân giải được. | DNS **proxy hostname** hoặc client DNS/view. | Resolver của client, hosts/NSS, VPN, route tới DNS; không tra origin thay thế. |
| TCP tới proxy thành công, CONNECT trả 407. | Xác thực proxy. | `Proxy-Authenticate`, service identity, auth method, proxy logs. |
| CONNECT trả 403. | Policy proxy/WAF/allowlist từ chối tunnel. | Rule ID, target host/port và người dùng, trước khi đổi ACL. |
| CONNECT trả 200, TLS origin lỗi. | TLS chain/SNI/trust/inspection hoặc origin. | Server cert mà client thấy, trust store, source path, HTTPS proxy layer. |
| Proxy trả 502, direct thành công. | Proxy → origin hoặc policy khác đường. | Proxy egress DNS/route/NAT, upstream TCP/TLS, response_code_details. |
| Proxy trả 504 sau 15 s, origin xử lý 20 s. | Deadline proxy vượt thời gian upstream. | Proxy connect/read timeout, backend timings, client cancellation. |
| `no_proxy` có IP CIDR nhưng URL hostname vẫn qua proxy. | Không hỗ trợ CIDR/match theo hostname hoặc runtime semantics. | Phiên bản công cụ, quy tắc match và bằng chứng socket. |
| Một pod dùng proxy, pod khác direct dù cùng image. | Environment/ConfigMap/secret/runtime args khác nhau. | Deployment revision, pod env scope, sidecar, service account. |
| HTTP/2/gRPC lỗi qua proxy, HTTP/1.1 GET tốt. | ALPN, protocol support, CONNECT/tunnel và route riêng. | gRPC trailers, proxy HTTP/2/h2c policy, upstream logs. |
| HTTP/3 không chạy qua proxy TCP CONNECT. | Proxy không hỗ trợ đường UDP/QUIC cần thiết. | Client/proxy hỗ trợ MASQUE/CONNECT-UDP hay không, fallback HTTP/2. |

## 14. Mẫu biên bản kiểm tra proxy và bypass

Mẫu YAML sau là dữ liệu **giả định**, phục vụ cách ghi bằng chứng. Không sao chép hostname/IP vào lệnh production khi chưa có quyền:

```yaml
incident_id: NET-PROXY-20261208-002
title: "Request HTTPS bị timeout do nghi bypass explicit proxy"
status: "investigating"
impact: "Một workload trong VPN A; chưa xác minh nguồn khác"
observation_window:
  start: "2026-12-08T10:20:00+07:00"
  end: "2026-12-08T10:25:00+07:00"
  clock_sync: "đang kiểm tra"
client:
  workload: "catalog-client"
  host: "container app-07"
  runtime: "Java service"
  source_ip: "10.20.8.17"
  network_context: "VPN A, network namespace của container"
request:
  method: "GET"
  url: "https://api.partner.example.test/health"
  hostname: "api.partner.example.test"
  scheme: "https"
  destination_port: 443
  request_id: "req-proxy-42"
proxy_configuration:
  explicit_proxy_url: "http://192.0.2.10:3128"
  config_source: "app/runtime environment; chờ xác minh chính process"
  proxy_auth: "đã che; chưa xác minh"
  no_proxy_redacted: ".partner.example.test,localhost"
  expected_policy: "partner traffic phải qua explicit proxy"
observations:
  baseline:
    client_result: "TCP connect timeout (chưa biết đã chọn IP nào)"
    actual_remote_peer: "chưa xác minh"
    proxy_access_log: "chưa thấy request tương ứng trong log đang có"
  forced_proxy_test:
    permitted: true
    request: "cùng FQDN/path; --proxy và --noproxy rỗng"
    local_peer: "192.0.2.10"
    status: "HTTP 200 trong thử nghiệm"
  direct_test:
    permitted: false
    result: "không thực hiện vì egress direct không được phép"
hypotheses:
  - "Runtime match no_proxy khiến traffic bypass trái chính sách"
  - "Process không đọc https_proxy hoặc dùng cấu hình riêng"
not_proven:
  - "Chưa chứng minh chính process ứng dụng match no_proxy"
  - "Chưa xác định TCP SYN đi DIRECT tới origin IP nào"
next_actions:
  - "Thu proxy decision từ runtime và socket peer của process"
  - "Đối chiếu firewall egress logs và proxy logs cùng timestamp"
  - "Nếu xác nhận bypass sai, đề xuất sửa phạm vi no_proxy có phê duyệt"
changes_made: "Không sửa proxy, PAC, CA trust hay firewall"
owner: "đội runtime/app phối hợp egress/security"
```

Khi bàn giao: giữ **lỗi nguyên văn, lệnh, output đã redact, IP/port, status của CONNECT và origin riêng, trace/request ID, timestamp, nguồn cấu hình và chính sách được phép**. Đặt giả thuyết và điều **chưa chứng minh** ở các mục riêng; không gán nguyên nhân chỉ từ một dòng `curl`.

## 15. Bài tập và đáp án định hướng

### Bài A — Biến `https_proxy` dùng URL `http://`

**Đề bài:** Trong container có `https_proxy=http://proxy.internal.example.test:3128`. Một người nói “Sai vì đang truy cập HTTPS thì proxy URL phải bắt đầu bằng `https://`.”

**Đáp án định hướng:** Không nhất thiết sai. Biến `https_proxy` chọn proxy cho URL đích HTTPS; `http://` mô tả giao thức **từ client tới proxy**, thường dùng CONNECT để tunnel TLS tới origin. HTTPS proxy `https://proxy...` là một phương án khác đòi client/proxy hỗ trợ TLS-to-proxy. Cần quan sát CONNECT, auth, TLS và policy thực.

### Bài B — Ép proxy nhưng `curl` vẫn đi DIRECT

**Đề bài:** Người trực dùng `curl --proxy http://192.0.2.10:3128 ...`, nhưng request không xuất hiện ở proxy. Môi trường có `no_proxy=.partner.example.test`.

**Đáp án định hướng:** Kiểm tra xem hostname đã được bypass qua `no_proxy` không; `--proxy` không bảo đảm vô hiệu danh sách bypass. Khi được phép thử, dùng `--noproxy ''` **trong đúng một lệnh** và xem remote peer/CONNECT. Đồng thời xác nhận không có proxy khác hoặc config đặc thù của công cụ.

### Bài C — Browser hoạt động, curl trên cùng host thất bại

**Đề bài:** Browser nhận proxy qua PAC doanh nghiệp và truy cập được trang; `curl.exe` nhận TCP timeout khi đi DIRECT. `netsh winhttp show proxy` in “Direct access”.

**Đáp án định hướng:** Không đủ để nói browser sai. Browser có thể dùng WinINet/PAC/enterprise policy, `curl.exe` dùng environment riêng, và WinHTTP là một config source khác. Xác định proxy **thật của từng process**, không sửa WinHTTP chỉ vì `curl` timeout.

### Bài D — `no_proxy=10.0.0.0/8` không bỏ proxy cho FQDN

**Đề bài:** URL `https://api.internal.example.test` resolve ra `10.40.1.25`. Go service vẫn đi proxy dù `NO_PROXY=10.0.0.0/8`; người trực nói thư viện chắc chắn có bug.

**Đáp án định hướng:** Chưa thể kết luận. Cần xác minh runtime/version, proxy selection và semantics khi URL chứa hostname thay vì IP literal; không phải mọi client resolve host rồi match IP CIDR. Thu socket peer, bypass rule và config ở chính process; thử hostname rule cụ thể theo chính sách được phê duyệt thay vì mở rộng bypass tùy tiện.

### Bài E — Proxy CONNECT 200 nhưng request thất bại TLS

**Đề bài:** Log có `HTTP/1.1 200 Connection Established` rồi `certificate verify failed`. Một người cho rằng HTTP 200 chứng minh request API thành công.

**Đáp án định hướng:** Sai. Đây là 200 của **CONNECT** báo tunnel được tạo; TLS đến origin hoặc TLS inspection vẫn có thể thất bại. Phải kiểm tra SNI, SAN, chain, CA trust của client và proxy TLS layer nếu có; chưa có HTTP 200 từ ứng dụng origin.

### Bài F — Proxy 407 chỉ với service account

**Đề bài:** Browser cùng máy qua proxy thành công, service account chạy Java bị `407 Proxy Authentication Required`.

**Đáp án định hướng:** Ưu tiên kiểm tra cơ chế xác thực proxy và identity của service account, proxy policy và client library. Không đưa user/password vào `https_proxy` plaintext hoặc tắt proxy authentication. Browser có thể tự đăng nhập qua cơ chế khác.

### Bài G — Direct thành công, proxy 504

**Đề bài:** Một phép thử direct được phê duyệt trả HTTP 200 sau 2 giây; qua proxy nhận 504 sau 15 giây. Người trực định thay proxy timeout lên 60 giây.

**Đáp án định hướng:** Cần xác định proxy có thực kết nối tới **cùng origin IP**, source egress, region, DNS view, TLS, route và backend không. Xem upstream connect/read timeout và request timeline. Tăng timeout có thể che latency/route lỗi và giữ tài nguyên lâu hơn; chưa đủ bằng chứng để đổi.

### Bài H — Bỏ proxy làm lộ lỗi DNS

**Đề bài:** Qua proxy truy cập `service.internal.example.test` thành công; khi bypass, client báo `Could not resolve host`. Có thể kết luận service origin đã chết?

**Đáp án định hướng:** Không. Qua proxy, proxy có thể resolve origin bằng **private DNS view**; direct client dùng DNS khác nên không resolve được. So resolver theo đúng điểm, split DNS/VPN, proxy DNS và policy. Đừng thêm host mapping tùy ý hoặc tắt DNS security để thử.

## 16. Checklist kiểm tra tại hiện trường

1. **Flow nào lỗi?** Đúng ứng dụng/process, URL scheme/FQDN/port, method, IP nguồn và thời gian chưa?
2. **Đường nào được thiết kế?** Bắt buộc explicit proxy, PAC, direct hay reverse proxy? Có quy tắc bảo mật cấm bypass không?
3. **Ứng dụng nhận cấu hình từ đâu?** CLI, env, config file, service account, container, Windows WinHTTP/WinINet, browser policy hay PAC?
4. **Env đã được kiểm tra trong đúng process chưa?** Đã phân biệt `http_proxy`, `https_proxy`, `all_proxy`, `no_proxy` và biến hoa, không lộ credential chưa?
5. **Bỏ proxy match ra sao?** Hostname/domain/IP/CIDR/port có được runtime và version hỗ trợ đúng kỳ vọng không?
6. **Đích TCP thật là ai?** Client kết nối IP proxy hay origin? `remote_ip`, socket, capture và proxy log có khớp không?
7. **DNS xảy ra ở đâu?** Client resolve proxy hay origin; proxy dùng resolver/view nào?
8. **Có CONNECT không?** Đã phân biệt status `CONNECT` với status HTTP origin, lỗi `407/403`, TLS và upstream chưa?
9. **Trust đúng chặng chưa?** TLS-to-proxy, TLS bên trong tunnel và inspection có certificate/trust store nào?
10. **Proxy → origin đã đo chưa?** Upstream DNS/IP, route, NAT/source, firewall, TCP/TLS và timeout trên chính proxy?
11. **Giao thức đặc thù?** gRPC/HTTP2/WebSocket/QUIC có được client/proxy/LB hỗ trợ và test đúng protocol chưa?
12. **Đối chứng an toàn?** Có A–B/A–B–A với cùng URL, source, timeout; không cố tình vượt chính sách proxy?
13. **Bằng chứng đủ chưa?** Timestamps, request ID, cả log client/proxy/origin khi có, những phần chưa xác minh và giả thuyết rõ ràng?
14. **Thay đổi được duyệt chưa?** Owner, phê duyệt, giới hạn phạm vi `no_proxy`/PAC/env, rollback và giám sát tác động?
15. **Ứng dụng thật đã khôi phục chưa?** Test lại process bị ảnh hưởng sau thay đổi, không chỉ dựa trên một lệnh curl ở laptop.

## Ghi nhớ

**Explicit proxy thay đổi chặng kết nối và thường cả nơi phân giải DNS.** Với URL HTTPS, `https_proxy=http://proxy:port` có thể hoàn toàn đúng vì client dùng HTTP `CONNECT` rồi thiết lập TLS bên trong tunnel. `no_proxy` chỉ định **đích được bypass** theo quy tắc của **chính client**, không có semantics thống nhất giữa curl, Go, Java, Python, Windows và browser. Muốn khoanh vùng, hãy tìm cấu hình mà **process thật** sử dụng, kiểm tra nó chọn PROXY hay DIRECT, thu remote peer/CONNECT/status và đối chiếu log ở client, proxy, origin. Đừng bypass proxy bắt buộc, tắt TLS verification hoặc đổi quota/firewall chỉ để “thử”; hãy đưa ra quyết định bằng bằng chứng và thay đổi có kiểm soát.
