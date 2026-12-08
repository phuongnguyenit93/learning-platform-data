# Dùng curl để kiểm tra giao thức, header và thời gian từng giai đoạn

Trong mô-đun **NETWORK_TROUBLESHOOTING**, việc chẩn đoán cần đi từ triệu chứng và phạm vi ảnh hưởng đến bằng chứng ở các tầng DNS, IP, routing, TCP, TLS và HTTP. `curl` là công cụ dòng lệnh hữu ích vì có thể gửi một yêu cầu HTTP(S) có kiểm soát, cho biết quá trình kết nối đang dùng giao thức nào, hiển thị header và đo các mốc thời gian. Những kết quả này giúp khoanh vùng bước gặp lỗi trước khi phải phân tích gói tin hoặc thay đổi cấu hình.

Bài học thuộc chương **Bộ công cụ**, tập trung vào ba câu hỏi thực tế:

1. **Giao thức nào thực sự được sử dụng?** HTTPS có xác minh chứng chỉ thành công không? Kết nối sử dụng HTTP/1.1, HTTP/2 hay HTTP/3?
2. **Client gửi gì, server hoặc proxy phản hồi gì?** Method, URL, `Host`, redirect, mã trạng thái và những header liên quan đến sự cố là gì?
3. **Thời gian tiêu tốn ở đâu?** DNS, thiết lập kết nối, TLS, chờ byte phản hồi đầu tiên hay tải dữ liệu?

Các ví dụ sử dụng `https://api.demo.example/health` và IP `198.51.100.20`, chỉ là dữ liệu minh họa. Tên miền `.example` và dải `198.51.100.0/24` được dành cho tài liệu; **không phải dịch vụ chạy thật**. Khi thực hành hãy thay bằng endpoint mà bạn được phép kiểm tra. Chỉ dùng phép thử an toàn với hệ thống đang hoạt động, không chạy vòng lặp gây tải.

## 1. Chuẩn bị và hiểu giới hạn của curl

Kiểm tra chương trình và các tính năng được biên dịch sẵn:

```bash
curl --version
curl --help all
```

Trên **Windows PowerShell**, nên gọi `curl.exe` vì một số bản Windows PowerShell cũ dùng tên `curl` làm bí danh cho `Invoke-WebRequest`:

```powershell
curl.exe --version
```

Trong đầu ra `--version`, hãy xem phiên bản curl, thư viện TLS và mục `Features` hoặc `Protocols`. HTTP/2 và HTTP/3 phụ thuộc vào bản build và thư viện liên quan; không mặc định tất cả máy đều hỗ trợ. Tham số `-w` có nhiều biến mở rộng theo phiên bản. Nếu một biến không được hỗ trợ, cập nhật phiên bản hoặc bỏ biến đó và ghi rõ giới hạn trong báo cáo.

**curl đo quan sát tại client.** Nó cho biết yêu cầu mà phiên curl thực hiện thành công hay thất bại ở mức nào. Nó không tự hiển thị toàn bộ đường định tuyến, rule firewall nào xử lý gói tin hoặc backend nào đứng sau load balancer. Đối với kết luận ở mức gateway/server, cần đối chiếu log, số đo từ nhiều điểm và đôi khi pcap.

### Bắt đầu với yêu cầu mặc định

```bash
# Linux/macOS
curl 'https://api.demo.example/health'

# Hiển thị tiến trình kết nối và header ở dạng verbose
curl -v 'https://api.demo.example/health'
```

```powershell
# Windows PowerShell
curl.exe -v 'https://api.demo.example/health'
```

`-v` (hay `--verbose`) đưa thông tin diễn tiến ra stderr: phân giải tên, kết nối, thương lượng TLS, giao thức HTTP và header. Cách hiển thị chi tiết tùy phiên bản curl và backend TLS. Trên một số phiên bản, dấu `>` biểu thị dữ liệu request gửi đi và `<` biểu thị dữ liệu response nhận về. Dòng bắt đầu bằng `*` thường là trạng thái/ghi chú của curl, **không phải header HTTP thực tế**.

> **Bảo vệ dữ liệu:** verbose log có thể chứa `Authorization`, `Cookie`, URL token, hostname nội bộ, proxy credentials hoặc chi tiết chứng chỉ. Chỉ chụp log trong phạm vi được phép và xóa bí mật trước khi chuyển vào ticket. Tránh các tùy chọn ghi toàn bộ payload như `--trace` trên dữ liệu nhạy cảm nếu không có nhu cầu cụ thể.

## 2. Kiểm tra giao thức: HTTP, HTTPS, TLS và phiên bản

Một URL dạng `https://...` chỉ cho biết client yêu cầu sử dụng TLS. Nó chưa chứng minh bắt tay TLS hay xác minh chứng chỉ đã thành công. Cần phân biệt:

| Thành phần | Điều cần xác nhận | Bằng chứng từ curl |
| --- | --- | --- |
| URL scheme và đích logic | `http` hay `https`, hostname, cổng, path | Lệnh được chạy và URL; lưu ý redirect có thể đổi đích |
| DNS | Hostname được phân giải ra những địa chỉ nào | Verbose `Trying ...`, `remote_ip` của kết nối thực tế |
| TCP hoặc QUIC | Đã kết nối với điểm nào, qua proxy hay trực tiếp | Verbose, IP/cổng peer, thời gian `time_connect`; HTTP/3 có QUIC |
| TLS | Bắt tay, chứng chỉ và hostname có hợp lệ không | Trạng thái verbose hoặc mã lỗi curl; thông tin TLS tùy backend |
| HTTP | Phiên bản cuối cùng, mã trạng thái, response header | `%{http_version}`, `%{http_code}` và `-D`/`-v` |

### 2.1. Xem giao thức HTTP thực tế

```bash
curl -sS -o /dev/null \
  -w 'http_version=%{http_version} http_status=%{http_code}\n' \
  'https://api.demo.example/health'
```

Trên Windows:

```powershell
curl.exe -sS -o NUL -w 'http_version=%{http_version} http_status=%{http_code}\n' 'https://api.demo.example/health'
```

`-sS` tắt progress bar nhưng vẫn hiển thị lỗi do curl phát sinh. `-o /dev/null` (Windows: `-o NUL`) bỏ phần body để dễ đọc kết quả; nó **không ngăn request xảy ra**. `-w` (hay `--write-out`) in metadata sau khi request kết thúc. Giá trị `http_version=2` có nghĩa HTTP/2, `1.1` là HTTP/1.1, `3` là HTTP/3, nếu bản curl hỗ trợ báo cáo tương ứng.

Nếu cần so sánh hành vi HTTP/1.1 và HTTP/2:

```bash
# Chỉ định thử HTTP/1.1
curl --http1.1 -v -o /dev/null 'https://api.demo.example/health'

# Yêu cầu thương lượng HTTP/2 qua HTTPS nếu curl hỗ trợ
curl --http2 -v -o /dev/null 'https://api.demo.example/health'
```

Với HTTPS, `--http2` yêu cầu curl cố gắng thương lượng HTTP/2 bằng ALPN; **hãy xác nhận phiên bản thực tế** qua verbose hoặc `%{http_version}` vì server/đường kết nối có thể không đồng ý và curl có thể dùng HTTP/1.1. Việc một phiên bản lỗi, phiên bản khác chạy được là dấu hiệu cần so sánh gateway, ALPN, proxy hoặc cách backend xử lý, chưa tự xác nhận nguyên nhân.

Đối với HTTP/3, chỉ thử khi `curl --version` cho thấy có hỗ trợ:

```bash
# --http3 có thể quay về HTTP/2 hoặc HTTP/1.1 khi kết nối QUIC không thành công
curl --http3 -v -o /dev/null 'https://api.demo.example/health'

# --http3-only: yêu cầu HTTP/3, thất bại nếu không thiết lập được
curl --http3-only -v -o /dev/null 'https://api.demo.example/health'
```

HTTP/3 sử dụng QUIC trên **UDP/443** (với cấu hình HTTPS tiêu chuẩn). Một phép thử thành công qua TCP/443 không chứng minh UDP/443 hoạt động. Ngược lại, `--http3` thành công chưa chắc đã dùng QUIC nếu phiên làm việc fallback; luôn ghi `http_version`. Một số bản curl không có `--http3-only` hoặc thiếu HTTP/3, khi đó ghi giới hạn công cụ thay vì kết luận server không hỗ trợ.

### 2.2. Kiểm tra TLS và lỗi chứng chỉ

```bash
curl -v --connect-timeout 5 --max-time 15 \
  'https://api.demo.example/health'
```

Quan sát phần xác minh CA/chứng chỉ, hostname, tên giao thức/TLS version nếu bản build xuất ra. Một số dấu hiệu:

- `SSL certificate problem` hoặc mã thoát `60`: curl không xác minh được chứng chỉ theo trust store và thông tin được cung cấp. Cần xem chứng chỉ, chuỗi CA, hostname và thời gian máy.
- `SSL connect error` hoặc mã thoát `35`: lỗi thiết lập kết nối TLS, có thể do không tương thích phiên bản/cipher, thiết bị trung gian hoặc lỗi phía server. Cần verbose và log TLS để biết cụ thể.
- TCP/443 thành công nhưng TLS thất bại: thu hẹp trọng tâm sang TLS/middlebox/server. Đừng sửa route ngay nếu bằng chứng cho thấy kết nối TCP đã hình thành.

Trong môi trường lab có quyền kiểm tra khả năng tương thích TLS, có thể giới hạn **tối thiểu và tối đa** để thử TLS 1.2:

```bash
curl --tlsv1.2 --tls-max 1.2 -v \
  'https://api.demo.example/health'
```

`--tlsv1.2` tự nó có nghĩa **tối thiểu** TLS 1.2, không ép chính xác TLS 1.2; cặp tùy chọn trên mới đặt giới hạn tối đa 1.2. Không diễn giải thất bại của một phiên bản cũ là lỗi nếu chính sách bảo mật chủ động không cho phép phiên bản đó.

**Không dùng `-k`/`--insecure` như cách “sửa” lỗi TLS**: tham số này bỏ qua xác minh chứng chỉ, có thể che mất nguyên nhân về trust/hostname và làm giảm an toàn. Nếu cần thử trust store riêng trong môi trường được cho phép, dùng CA phù hợp qua `--cacert` và ghi nhận chứng chỉ nào được sử dụng.

## 3. Kiểm tra request/response header và mã HTTP

Thông thường nên dùng **GET thực tế** của endpoint để kiểm tra đường ứng dụng, rồi tách header ra khỏi body:

```bash
# Giữ nguyên GET; in response header ra stdout, bỏ response body
curl -sS -D - -o /dev/null \
  'https://api.demo.example/health'
```

```powershell
curl.exe -sS -D - -o NUL 'https://api.demo.example/health'
```

`-D -` (hay `--dump-header -`) in response header; `-o ...` bỏ body. Lệnh hữu ích khi cần kiểm tra status, `Location`, `Content-Type`, `Cache-Control`, `Retry-After`, `Server`, `Via` hoặc header request ID. Không suy ra trạng thái backend duy nhất từ `Server` vì gateway/CDN có thể sửa header này.

### 3.1. Phân biệt HEAD và GET

```bash
# HEAD: chỉ yêu cầu metadata, có thể được server xử lý khác GET
curl -I 'https://api.demo.example/health'

# GET: bỏ body nhưng vẫn gửi yêu cầu GET
curl -sS -D - -o /dev/null 'https://api.demo.example/health'
```

`-I` tương đương `--head` và gửi **HEAD** đối với HTTP. HEAD không phải GET “không tải body”: route ứng dụng, cache, auth hoặc CDN có thể phản hồi HEAD khác GET, thậm chí trả `405 Method Not Allowed` trong khi GET vẫn thành công. Khi mô phỏng lỗi người dùng trên GET, hãy dùng GET và `-o /dev/null`. Tránh thay bằng `-X HEAD` vì tùy chọn đó không thiết lập đầy đủ cơ chế HEAD mà curl dùng.

### 3.2. Xem request header được gửi và response header nhận về

```bash
curl -v -o /dev/null \
  -H 'Accept: application/json' \
  -H 'X-Diagnostic-Request-ID: diag-lab-001' \
  'https://api.demo.example/health'
```

Thêm `-H` để gửi header **mà ứng dụng thực sự cần**; không tự thêm header tùy tiện rồi coi đó là cùng yêu cầu lỗi của người dùng. Header `X-Diagnostic-Request-ID` chỉ có ích khi các thành phần có cấu hình ghi hoặc chuyển tiếp nó. Nếu gateway trả request ID của hệ thống, hãy ưu tiên giá trị này khi liên kết log.

Khi chẩn đoán hệ thống có xác thực, phải giữ method, token scope, Host, cookie và request body **tương đương với luồng lỗi**; tránh đưa bí mật trực tiếp vào lệnh có thể lưu shell history. Một log `-v` chụp toàn bộ request có thể chứa bí mật ngay cả khi response body bị bỏ.

### 3.3. Đọc mã HTTP đúng tầng

| Hiện tượng | Điều có thể nói | Điều cần thử tiếp |
| --- | --- | --- |
| `200` với endpoint health | Endpoint xử lý thành công phép thử cụ thể | Kiểm tra nghiệp vụ bị lỗi nếu đường thực tế khác health |
| `301`/`302`/`307`/`308` | Có chuyển hướng | Xem `Location`, đích mới, scheme, Host và số lần redirect |
| `400` | Yêu cầu không được chấp nhận ở một tầng HTTP | So URL, method, header, content type, gateway log |
| `401` | Cần hoặc lỗi thông tin xác thực | So loại token, thời hạn, audience và header Authorization |
| `403` | Có HTTP response từ thành phần từ chối | So quyền, ACL/WAF, IP allowlist, user/tenant và request ID |
| `404` | Đường dẫn hoặc tài nguyên không tìm thấy ở tầng trả lời | So Host, path, route, deploy/version, backend được chọn |
| `429` | Thành phần áp dụng giới hạn request | Xem `Retry-After` và chính sách rate limit, giảm tần suất thử |
| `502` | Gateway nhận phản hồi upstream không hợp lệ hoặc gặp vấn đề liên quan upstream | Đối chiếu gateway log, chọn backend, kết nối và lỗi upstream |
| `503` | Dịch vụ hoặc gateway không sẵn sàng theo trạng thái hiện tại | Kiểm tra health backend, tải, maintenance và log |
| `504` | Gateway hết thời gian chờ upstream | Xem timeout, thời gian xử lý upstream, route gateway → backend |

Mã trạng thái là **bằng chứng về lớp HTTP**, không tự chứng minh nguyên nhân gốc. Một `502` có thể xuất phát từ reset kết nối, backend hỏng hoặc cấu hình proxy sai. Dùng timestamp và request ID để kiểm tra.

### 3.4. Xử lý chuyển hướng có kiểm soát

Mặc định curl không tự theo mọi redirect. Để xem header đầu tiên, **không dùng `-L`**:

```bash
curl -sS -D - -o /dev/null \
  -w 'status=%{http_code} redirects=%{num_redirects}\n' \
  'https://api.demo.example/health'
```

Nếu mục tiêu là đường đi người dùng cuối thực sự **có theo redirect**, chạy phép đo thứ hai:

```bash
curl -sS -L --max-redirs 5 -D - -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'final_status=%{http_code} redirects=%{num_redirects} redirect_time=%{time_redirect}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

`-L`/`--location` đổi yêu cầu theo redirect; có thể đổi hostname, địa chỉ, port, TLS peer và path. `-D -` khi theo redirect có thể in **nhiều khối header**, mỗi khối ứng với một lần trao đổi, và có thể thêm header từ proxy. `time_redirect` là tổng thời gian của các bước redirect trước yêu cầu cuối cùng, không phải toàn bộ thời gian phản hồi cuối. Ghi lại từng `Location` và `http_code` cuối để khỏi lẫn hai endpoint.

Không đưa thông tin xác thực vào URL để tránh vô tình lộ qua redirect. Với redirect qua hostname mới, xác minh chính sách truyền header nhạy cảm của ứng dụng và phiên curl sử dụng.

## 4. Đo các mốc thời gian bằng curl --write-out

Chẩn đoán hiệu năng cần biết **thời gian đang được đo** và **trạng thái phiên khi đo**. Dùng mẫu đọc kết quả rõ ràng:

```bash
# Linux/macOS; GET một lần, nhận HTTP/TLS như ứng dụng mặc định
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'remote=%{remote_ip}:%{remote_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s pretransfer=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\nsize=%{size_download}B speed=%{speed_download}B/s\n' \
  'https://api.demo.example/health'
```

```powershell
# Windows PowerShell: dùng curl.exe và NUL
curl.exe -sS -o NUL --connect-timeout 3 --max-time 15 -w 'remote=%{remote_ip}:%{remote_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s pretransfer=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\nsize=%{size_download}B speed=%{speed_download}B/s\n' 'https://api.demo.example/health'
```

### 4.1. Tên biến và ý nghĩa

| Biến `-w` | Ý nghĩa đo từ khi curl bắt đầu request | Ghi chú khi phân tích |
| --- | --- | --- |
| `time_namelookup` | Thời điểm hoàn thành phân giải tên | Cache/hosts/resolver/proxy có thể làm số đo rất nhỏ hoặc khác kỳ vọng |
| `time_connect` | Thời điểm hoàn thành kết nối tới peer (thường TCP tới server hoặc proxy) | Mốc tích lũy gồm thời gian trước đó; không phải độ trễ TCP thuần túy |
| `time_appconnect` | Thời điểm hoàn thành handshake của TLS hoặc giao thức kết nối ứng dụng tương ứng | Với kết nối không TLS có thể bằng `0`; proxy nhiều lớp làm diễn giải phức tạp |
| `time_pretransfer` | Thời điểm curl sẵn sàng bắt đầu truyền dữ liệu yêu cầu | Bao gồm thiết lập cần thiết trước request; không nhất thiết bằng mốc TLS |
| `time_starttransfer` | Thời điểm nhận byte đầu tiên của phản hồi | Thường dùng làm **TTFB**; bao gồm mạng đi/về và thời gian xử lý của phía nhận |
| `time_total` | Tổng thời gian cho lần transfer | Có thể tính cả redirect, upload và download nếu được bật |
| `time_redirect` | Tổng thời gian dành cho redirect trước transfer cuối, khi theo `-L` | So với `num_redirects`; không đo riêng một redirect |
| `size_download` | Số byte payload được tải theo định nghĩa thống kê của curl | Không phải tổng byte trên dây gồm TCP/TLS/HTTP headers |
| `speed_download` | Tốc độ tải trung bình mà curl báo | Phụ thuộc lượng dữ liệu, tổng thời gian và cơ chế nén |
| `remote_ip` / `remote_port` | IP/cổng peer của kết nối curl dùng | Có proxy/NAT/LB thì đây có thể là proxy/edge, không phải backend |
| `http_version` / `http_code` | Phiên bản HTTP và mã phản hồi ghi nhận được | `http_code=000` không phải mã HTTP thực từ server |

**Quy tắc quan trọng:** các biến `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer` và `time_total` đều là **các mốc thời gian tích lũy từ lúc bắt đầu** (đơn vị giây). Chúng **không** phải sáu đoạn thời gian độc lập để cộng lại.

Đối với HTTPS trực tiếp dùng TCP và một kết nối mới, có thể ước lượng:

| Giai đoạn ước lượng | Phép tính | Điều có thể bao gồm |
| --- | --- | --- |
| Phân giải tên | `time_namelookup` | Tra tên/cơ chế phân giải được curl dùng |
| Thiết lập TCP sau DNS | `time_connect - time_namelookup` | Kết nối tới peer, RTT, chờ kết nối |
| TLS sau TCP | `time_appconnect - time_connect` | TLS handshake và những bước liên quan |
| Chuẩn bị truyền request | `time_pretransfer - time_appconnect` | Các bước cần trước khi truyền request |
| Chờ byte phản hồi đầu | `time_starttransfer - time_pretransfer` | Gửi request, xử lý ở proxy/backend và truyền byte đầu về |
| Nhận phần còn lại | `time_total - time_starttransfer` | Tải body/trailer hoặc thao tác kết thúc transfer |

Các phép trừ trên là **ước lượng để diễn giải**, chỉ phù hợp khi thứ tự mốc và cách kết nối khớp với mô hình. Khi dùng proxy HTTP CONNECT, TLS tới proxy, kết nối tái sử dụng, HTTP/2 multiplexing, HTTP/3, DNS cache, redirect hoặc server push, nhiều pha không tương ứng với “mỗi lớp một thời gian” như sơ đồ đơn giản. Luôn ghi rõ điều kiện trước khi kết luận.

### 4.2. Ví dụ phân tích con số

Giả sử một phép đo HTTPS trực tiếp mới (không proxy, không redirect) in:

```text
remote=198.51.100.20:443 http=200 version=2
dns=0.012s tcp=0.035s tls=0.090s pretransfer=0.091s ttfb=0.280s total=0.294s
size=280B speed=952B/s
```

Khi đó:

- DNS: khoảng **12 ms**.
- Từ DNS xong đến TCP kết nối: `35 - 12 = 23 ms`.
- Từ TCP xong đến TLS xong: `90 - 35 = 55 ms`.
- Chuẩn bị request sau TLS: `91 - 90 = 1 ms`.
- Từ sẵn sàng gửi đến nhận byte phản hồi đầu: `280 - 91 = 189 ms`.
- Từ byte đầu đến hoàn tất: `294 - 280 = 14 ms`.

Trong phép đo này, **phần lớn thời gian nằm ở khoảng chờ byte đầu**, nhưng không thể lập tức nói “backend xử lý mất 189 ms”. Khoảng đó có thể gồm gửi request, gateway, hàng đợi, xử lý backend và đường truyền về. Muốn xác định phần server, cần request ID và log/thống kê tại gateway/backend, rồi so timestamp và `upstream_response_time` hoặc chỉ số tương đương.

### 4.3. Sơ đồ quan sát

```mermaid
flowchart LR
    A[Start] --> B[DNS resolved]
    B --> C[TCP connected]
    C --> D[TLS completed]
    D --> E[Pretransfer ready]
    E --> F[First response byte]
    F --> G[Transfer complete]
```

Các nút trong sơ đồ biểu diễn **mốc tích lũy**. Đối với HTTP thuần không có TLS, hoặc khi tái sử dụng kết nối, chuỗi mốc có thể thiếu giá trị hoặc không tăng theo cách trực giác. Ví dụ `time_appconnect=0` không tự chứng minh TLS bị lỗi; trước tiên kiểm tra scheme, kết nối có được tái sử dụng không và phiên curl đang dùng.

## 5. Đo được kết quả đáng tin cậy cần thiết lập phép thử nhất quán

Một so sánh “máy A mất 3 giây, máy B mất 100 ms” chỉ hữu ích nếu các điều kiện tương đương:

- **Cùng yêu cầu:** URL đầy đủ, method, path, query, body, header, credential scope và redirect policy.
- **Cùng phiên bản/giao thức khi mục đích là so hiệu năng cùng đường:** HTTP/1.1 so với HTTP/2 có thể khác cách tái sử dụng phiên; HTTPS qua HTTP/3 thay đổi cả giao thức vận chuyển.
- **Cùng IP đích thực tế hoặc ghi rõ khác biệt:** DNS trả nhiều A/AAAA, CDN đưa mỗi client tới edge khác, proxy định tuyến khác.
- **Cùng timeout:** `--connect-timeout` giới hạn giai đoạn kết nối (gồm các bước như phân giải tên và bắt tay phù hợp); `--max-time` giới hạn toàn bộ hoạt động transfer. Hai hạn này không tương đương.
- **Cùng thời gian và ngữ cảnh:** tải server, health backend, cache, rate limit, VPN/egress và đường truy cập có thể thay đổi theo thời điểm.
- **Không tự động che lỗi:** khi đang điều tra gián đoạn, tránh bật `--retry` trước khi đã ghi từng thất bại; tránh `--insecure` và `--fail` nếu cần quan sát lỗi HTTPS/HTTP đầy đủ.

### 5.1. Một phép thử ít nhiễu

```bash
# Chạy một lần rồi ghi cả mã thoát. Không retry, không follow redirect.
curl -sS -D - -o /dev/null \
  --connect-timeout 3 --max-time 10 \
  -w '\nremote=%{remote_ip} http=%{http_code} http_ver=%{http_version} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'

echo "curl_exit_code=$?"
```

Trên PowerShell:

```powershell
curl.exe -sS -D - -o NUL --connect-timeout 3 --max-time 10 -w '\nremote=%{remote_ip} http=%{http_code} http_ver=%{http_version} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' 'https://api.demo.example/health'
$LASTEXITCODE
```

Các lệnh trên là một phiên `curl` riêng được gọi một lần; vì vậy giảm khả năng connection reuse **giữa các phép gọi**. Tuy nhiên curl vẫn có thể mở hoặc dùng lại các kết nối trong **cùng một lệnh** nếu có redirect hoặc nhiều URL; proxy, session reuse hoặc cache phía mạng có thể ảnh hưởng.

### 5.2. Ý nghĩa của mã thoát khác mã HTTP

`curl` thường trả **mã thoát 0** nếu transfer hoàn tất ở mức vận chuyển, kể cả khi server trả HTTP `404` hoặc `500`. Mã HTTP là phản hồi của tầng ứng dụng; mã thoát của curl diễn giải quá trình thực thi.

| Kết quả thường gặp | Gợi ý tầng lỗi | Kiểm tra tiếp |
| --- | --- | --- |
| Exit `6`: không phân giải được host | DNS/resolver hoặc cấu hình host/proxy | Resolver, VPN, split DNS, A/AAAA |
| Exit `7`: kết nối thất bại | Kết nối tới IP/port chưa hình thành | IP đích, listener, route, firewall, proxy |
| Exit `28`: quá thời gian | Pha nào đó vượt timeout cấu hình | So verbose, mốc thời gian và thử từ điểm khác |
| Exit `35`: lỗi kết nối TLS | Bắt tay TLS hoặc thành phần trung gian | TLS version, SNI, backend TLS, log |
| Exit `52`: kết nối kết thúc mà không có phản hồi HTTP | Server/middlebox đóng/không gửi phản hồi như kỳ vọng | Log gateway và backend, pcap nếu cần |
| Exit `60`: xác minh peer không thành công | Certificate trust/hostname hoặc chain | Xem cert, CA trust store, thời gian máy |
| Exit `0`, HTTP `404`/`500` | HTTP response hợp lệ ở lớp vận chuyển | Kiểm tra route, chính sách, ứng dụng và log |

Có thể bật `--fail` để curl trả mã lỗi khi gặp HTTP 4xx/5xx, thường là exit `22`; nhưng tùy chọn này có thể che phần body hữu ích và có các ngoại lệ theo cơ chế HTTP/proxy/auth. Dùng `--fail-with-body` (nếu phiên bản hỗ trợ) khi cần exit lỗi **và** giữ body; trong điều tra ban đầu, ghi `http_code` và mã thoát riêng thường dễ kiểm chứng hơn.

**Không coi `http=000` là HTTP status của server.** Nó biểu thị curl chưa ghi nhận một mã response HTTP trong lần transfer tương ứng. Phải xem mã thoát/verbose để phân biệt DNS, TCP, TLS, timeout hay reset.

## 6. Kỹ thuật tách DNS, IP và chính sách proxy

Khi cần xác định DNS chọn sai IP hay một IP cụ thể gặp lỗi, `--resolve` cho phép gắn tạm hostname:port với IP thử mà **vẫn giữ hostname cho URL, HTTP Host và TLS SNI**:

```bash
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.demo.example:443:198.51.100.20 \
  'https://api.demo.example/health'
```

Ý nghĩa đúng: thử đường đến IP đã chọn trong ngữ cảnh hostname `api.demo.example`, tránh phải thay `/etc/hosts` hoặc file hosts toàn máy. Chỉ thử với IP chính thức của hệ thống được phép. Nếu một endpoint nằm sau CDN/LB, phép thử “ghim IP” có thể bỏ qua chính sách geo-DNS và có kết quả khác đường đi người dùng bình thường; ghi nhận đây là phép thử **có can thiệp vào chọn IP**.

Đừng thay URL bằng `https://198.51.100.20/` rồi thêm `-H 'Host: api.demo.example'` và coi là tương đương: TLS SNI và xác minh chứng chỉ được dẫn bởi URL hostname/thiết lập TLS, nên kết quả có thể khác.

### 6.1. Phân biệt IPv4 và IPv6

```bash
# Ép họ địa chỉ trong lần đo này
curl -4 -sS -o /dev/null -w 'v4_peer=%{remote_ip} status=%{http_code} total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 10 'https://api.demo.example/health'

curl -6 -sS -o /dev/null -w 'v6_peer=%{remote_ip} status=%{http_code} total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 10 'https://api.demo.example/health'
```

Nếu `-4` thành công nhưng `-6` thất bại, kiểm tra tên có bản ghi AAAA hợp lệ hay không, tuyến IPv6, listener và firewall v6. Nếu dịch vụ không hỗ trợ IPv6, thất bại ở `-6` có thể là bình thường; cần đối chiếu yêu cầu hỗ trợ đã công bố.

### 6.2. Kiểm tra đường proxy

Nếu `HTTPS_PROXY`/`HTTP_PROXY`, `ALL_PROXY`, `NO_PROXY` hoặc cấu hình `--proxy` được sử dụng, `remote_ip` và `time_connect` có thể là điểm kết nối tới proxy. Một proxy còn có thể trả `HTTP/1.1 200 Connection established` cho tunnel CONNECT trước response của dịch vụ đích.

Hãy ghi **proxy có bật không, peer TCP là ai và request có thực sự đi qua proxy không**. Trong lab hoặc khi được quản trị cho phép, có thể dùng phép thử trực tiếp để phân biệt:

```bash
# Bỏ proxy cho hostname đã nêu trong duy nhất phép thử này
curl --noproxy api.demo.example -v \
  'https://api.demo.example/health'
```

Phép thử chỉ có ý nghĩa nếu máy có đường kết nối trực tiếp được phép; lỗi direct path khi môi trường bắt buộc proxy không chứng minh proxy lỗi. Không dùng `--noproxy '*'` để vượt chính sách của môi trường mà không được phép.

## 7. Phân tích tình huống: “API chậm” nhưng chậm ở lớp nào?

**Giả định:** người dùng báo `GET /health` chậm từ laptop qua VPN. Người điều tra chạy cùng lệnh `curl -w` từ laptop VPN (A) và từ máy đối chứng trong mạng dịch vụ (B); cả hai dùng cùng URL, phương thức GET, xác minh TLS và cùng IP peer để so sánh.

| Mốc đo (giây) | A: qua VPN | B: trong mạng dịch vụ |
| --- | ---: | ---: |
| `time_namelookup` | 0,020 | 0,008 |
| `time_connect` | 0,450 | 0,019 |
| `time_appconnect` | 0,730 | 0,041 |
| `time_pretransfer` | 0,731 | 0,042 |
| `time_starttransfer` | 0,900 | 0,205 |
| `time_total` | 0,910 | 0,216 |
| HTTP | `200` | `200` |

Đây là dữ liệu giả định. Đọc đúng các **hiệu mốc**:

- A: từ DNS xong đến TCP kết nối `450 - 20 = 430 ms`; B chỉ `19 - 8 = 11 ms`. **Chênh lệch lớn nhất ở giai đoạn thiết lập kết nối tới peer**.
- TLS sau TCP ở A: `730 - 450 = 280 ms`; ở B: `41 - 19 = 22 ms`. Chênh lệch có thể phản ánh RTT/đường đi hoặc chi tiết bắt tay TLS, chưa đủ đổ lỗi cho chứng chỉ.
- Chờ byte đầu sau pretransfer: A `900 - 731 = 169 ms`, B `205 - 42 = 163 ms`; khá tương đồng trong ví dụ này.

**Giả thuyết hợp lý tiếp theo:** đường VPN/egress tới peer có độ trễ lớn hoặc có vấn đề bắt tay, còn thời gian chờ phản hồi ứng dụng không tăng tương ứng. Cần kiểm tra IP/route, proxy, RTT, mất gói và pcap tại hai điểm nếu vấn đề lặp lại. Chưa được khẳng định “VPN làm chậm 694 ms” vì đường tới server thực sự, NAT, chính sách tải và lịch sử kết nối vẫn có thể khác.

### Khi bảng thời gian cho kết luận khác

Nếu A và B có DNS, TCP, TLS gần như bằng nhau nhưng A có `time_starttransfer - time_pretransfer` lớn bất thường, hướng điều tra chuyển sang gateway, xếp hàng, upstream được chọn, tải backend hoặc đường request/response. Đối chiếu access log và timing server để phân biệt xử lý phía ứng dụng với trễ mạng.

Nếu `time_total - time_starttransfer` tăng mạnh khi tải file lớn, kiểm tra throughput, packet loss, flow control, bộ nhớ nhận, nén, CDN và tốc độ truyền. Độ chậm tải body không đồng nghĩa DNS chậm.

## 8. Tình huống chẩn đoán lỗi header và giao thức

### Tình huống A: Nhận HTTP 301 trên URL health

```bash
curl -sS -D - -o /dev/null 'http://api.demo.example/health'
```

Giả sử server trả `301` và `Location: https://api.demo.example/health`. Như vậy URL HTTP được yêu cầu đã điều hướng sang HTTPS; không được kết luận URL HTTP trả nội dung nghiệp vụ thành công. Kiểm tra URL HTTPS riêng và giữ bản ghi hai request nếu cần đo tổng thời gian trải nghiệm người dùng.

### Tình huống B: HTTPS hoạt động nhưng ứng dụng vẫn trả 403

```bash
curl -sS -D - -o /dev/null \
  -w 'http=%{http_code} tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.demo.example/private'
```

Giả sử có HTTP `403`, mã thoát curl là 0. Client đã nhận response HTTP từ một thành phần; điều tra quyền truy cập, token scope, WAF, IP allowlist, path/Host hoặc chính sách gateway. Thử ping thêm không giải thích được tại sao chính sách từ chối.

### Tình huống C: Dùng `--http2` nhưng vẫn nhận HTTP/1.1

Kiểm tra đầu ra `curl --version`, `-v` và `%{http_version}`. Có thể server/proxy không thương lượng ALPN `h2`, hoặc kết nối đi qua thành phần không hỗ trợ. So từ hai điểm có cùng hostname/IP và proxy policy; nếu HTTP/2 bắt buộc, đối chiếu cấu hình ingress và log. Không suy ra lỗi đường mạng chỉ vì request kết thúc bằng HTTP/1.1.

### Tình huống D: DNS giải được nhưng curl báo exit 28

Thử `curl -v --connect-timeout 3 --max-time 10`, ghi điểm dừng và thời gian. Nếu có `Trying 198.51.100.20:443...` nhưng không có kết nối thành công, cần so tuyến, proxy, ACL và tcpdump SYN/SYN-ACK. Nếu đã thấy TLS và request header được gửi, chuyển sang gateway/backend. Một mã timeout có thể phát sinh **ở nhiều pha**, không thể quy ngay cho DNS.

## 9. Kết hợp curl với log và phân tích gói tin khi cần

`curl` trả lời tốt “client đã thử gì và nhận gì”; khi lỗi nằm ở đường đi nhiều hop, phối hợp với bằng chứng tại các điểm khác.

```mermaid
flowchart TD
    A[Chốt URL, method, thời điểm và client] --> B[Chạy curl -v, -D và -w]
    B --> C{Đã có HTTP response?}
    C -->|Chưa| D[Xác định DNS, TCP, TLS hoặc timeout]
    C -->|Có| E[Kiểm tra status, header, request ID]
    D --> F[Đối chiếu DNS, route, proxy, pcap client/server]
    E --> G[Đối chiếu log gateway và backend]
    F --> H[Tìm bằng chứng tại ranh giới nghi vấn]
    G --> H
    H --> I[Kiểm chứng giả thuyết và đo lại]
```

Khi chỉ có `http=000` và các dòng SYN timeout tại client, pcap và log firewall mới giúp xác định gói có tới phía đích hay không. Khi đã có `HTTP 504` với request ID, gateway log và thời gian upstream thường là điểm kiểm tra kế tiếp. Với TLS, kiểm tra chain/hostname, log chấm dứt TLS và pcap handshake; payload HTTPS thường mã hóa nên pcap không thay thế log ứng dụng.

Trong Wireshark, bộ lọc gợi ý `tcp.flags.syn == 1`, `tcp.analysis.retransmission`, `tls.handshake`, `http` hoặc `quic` tùy giao thức/bản giải mã. Tránh kết luận từ một retransmission đơn lẻ: điểm bắt có thể mất gói hoặc offload làm hình ảnh gói khác trên dây.

## 10. Mẫu ghi nhận kết quả và checklist tự thực hành

Mẫu dưới đây có thể đưa vào ticket chẩn đoán mà không cần đính kèm bí mật:

```text
Incident ID:
Timestamp (ISO 8601 + timezone):
Client / network / VPN / proxy:
Endpoint: scheme://host:port/path?query
Method / HTTP version yêu cầu / redirect policy:
DNS resolver và A/AAAA; IP peer thực tế:
Lệnh curl (đã ẩn Authorization/cookie/secret):
curl --version (nếu tính năng/phương thức liên quan):
Exit code; lỗi stderr nguyên văn (đã ẩn dữ liệu nhạy cảm):
HTTP status; HTTP version thực tế:
Request headers liên quan (đã loại bí mật):
Response headers (Location, Retry-After, request ID, ...):
time_namelookup:
time_connect:
time_appconnect:
time_pretransfer:
time_starttransfer:
time_total:
Các hiệu mốc đã tính, điều kiện áp dụng:
Điểm đo đối chứng và điều kiện giống/khác:
Giả thuyết có bằng chứng:
Điều chưa xác nhận / log hoặc pcap cần bổ sung:
Kết quả đo lại sau thay đổi được phép:
```

### Bài thực hành 1 — Xem đúng header của GET

Chọn endpoint lab có quyền truy cập và so hai lệnh `curl -I` với `curl -D - -o /dev/null`. Ghi method tương ứng, status, `Content-Type`, `Location` (nếu có) và giải thích vì sao hai phép thử có thể không cùng kết quả.

### Bài thực hành 2 — Tách giai đoạn chậm

Chạy một `curl -w` như phần 4 và ghi bảng mốc thời gian. Tính các hiệu `connect - namelookup`, `appconnect - connect`, `starttransfer - pretransfer`, `total - starttransfer`; nêu một giả thuyết cho **pha lớn nhất** và một phép thử bổ sung có thể kiểm chứng giả thuyết.

### Bài thực hành 3 — Thử HTTP version

Nếu endpoint và bản curl hỗ trợ, đo `--http1.1` và `--http2`. Ghi phiên bản HTTP **thực tế** bằng `%{http_version}`, mã HTTP và thời gian. Giải thích tại sao không kết luận “HTTP/2 nhanh hơn” từ một phép đo đơn: kết quả chịu ảnh hưởng RTT, cache, tải, TLS và việc tái sử dụng kết nối.

### Bài thực hành 4 — So lỗi tầng transport và tầng HTTP

Trong lab có tình huống kiểm soát được, quan sát một request trả HTTP `404` và một request tới endpoint không kết nối được. Ghi `http_code`, curl exit code và dòng lỗi. Phân biệt tình huống nào đã nhận phản hồi của thành phần HTTP và tình huống nào dừng trước đó.

### Bài thực hành 5 — So DNS và cùng IP được chọn

Với hai IP **hợp lệ và được phép** của cùng dịch vụ lab, dùng `--resolve` để thử từng đích. Giữ nguyên URL hostname để bảo toàn SNI/Host. Ghi kết quả và nói rõ vì sao thử IP trực tiếp khác với đường phân giải DNS/CDN bình thường.

### Câu hỏi tự đánh giá và đáp án

1. **`time_starttransfer = 0.8` và `time_total = 1.0` có nghĩa “backend xử lý 0.8 giây” không?** Không. TTFB tính từ lúc bắt đầu và có thể bao gồm DNS, TCP, TLS, gửi request, proxy và xử lý upstream. Cần trừ mốc trước đó rồi đối chiếu log phía server.
2. **`curl` nhận HTTP `500` nhưng exit code 0 có mâu thuẫn không?** Không. Transfer có thể thành công ở lớp vận chuyển dù ứng dụng báo lỗi 500; muốn exit nonzero theo 4xx/5xx phải dùng tùy chọn thích hợp như `--fail`.
3. **Vì sao không dùng `-I` để kiểm tra một API chỉ chấp nhận GET?** `-I` gửi HEAD; server có thể xử lý HEAD khác GET.
4. **`--http2` đã đảm bảo phiên HTTP/2 chưa?** Chưa. Với HTTPS cần kiểm tra ALPN/`%{http_version}` vì server hoặc proxy có thể không thương lượng HTTP/2.
5. **`-k` giúp chứng minh chứng chỉ hợp lệ không?** Không. Nó bỏ xác minh peer và che đúng vấn đề trust hoặc hostname.
6. **Thấy `http_code=000` thì tìm HTTP log hay bắt đầu ở tầng thấp hơn?** Xem exit code và verbose để biết DNS, TCP, TLS hoặc timeout; log/pcap ở chặng liên quan nếu cần. Không gán 000 là mã HTTP do server gửi.
7. **Khi dùng proxy, `remote_ip` có nhất thiết là IP backend không?** Không. Có thể là IP của proxy hoặc edge kết nối trực tiếp; cần log proxy/LB để xác định upstream.

## 11. Kết luận thực hành

Một phiên chẩn đoán bằng curl có giá trị khi báo cáo được **yêu cầu cụ thể**, **giao thức HTTP/TLS và peer thực tế**, **header/mã phản hồi**, **mã thoát**, **các mốc thời gian tích lũy** cùng giới hạn diễn giải. Hãy sử dụng cùng điều kiện ở các điểm đo đối chứng, đổi một biến mỗi lần và chỉ chuyển từ quan sát sang kết luận khi có log hoặc pcap phù hợp. Nhờ đó curl trở thành công cụ khoanh vùng lỗi DNS, TCP, TLS và HTTP có thể tái hiện, thay vì một phép thử “URL có chạy không” thiếu bằng chứng.
