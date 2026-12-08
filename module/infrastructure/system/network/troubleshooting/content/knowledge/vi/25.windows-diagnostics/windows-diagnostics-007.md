# Đối chiếu proxy người dùng, proxy hệ thống và cấu hình ứng dụng

Một máy Windows mở được `https://api.example.test` trong Microsoft Edge, nhưng Windows Service chạy cùng máy lại báo `407 Proxy Authentication Required`. Trong PowerShell, `Test-NetConnection api.example.test -Port 443` thất bại, trong khi `curl.exe` thông qua proxy trả HTTP 200. Người vận hành dễ kết luận “máy mất mạng”, “DNS sai” hoặc “firewall chặn 443”. Nhưng thực tế các phép thử có thể đi **những đường khác nhau**: trình duyệt dùng proxy của tài khoản tương tác; dịch vụ dùng **WinHTTP**, proxy riêng hoặc credentials khác; `Test-NetConnection` thử TCP **trực tiếp** đến hostname đích, không thực hiện HTTP CONNECT tới proxy; `curl.exe` có thể dùng biến môi trường hoặc tham số riêng.

Bài thuộc chương **Chẩn đoán Windows** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu là so sánh **proxy người dùng, WinHTTP/system proxy và proxy của từng ứng dụng**, sau đó thu bằng chứng ở DNS → IP/routing → TCP → HTTP CONNECT → TLS → HTTP. Đừng reset WinHTTP, tắt proxy hay bỏ qua TLS certificate validation khi chưa xác định nguyên nhân thực.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt cấu hình proxy theo **user Windows**, **WinHTTP** và **application/process**, không mặc định tất cả ứng dụng dùng cùng proxy.
- Giải thích **manual proxy, PAC, WPAD/auto-detect, bypass, user policy, service identity** và sự thay đổi lựa chọn theo hostname, URL và trạng thái VPN.
- Phân biệt **DIRECT** với **HTTPS qua HTTP proxy/CONNECT**, TCP tới proxy với TCP tới origin, và DNS được thực hiện tại client hay proxy.
- Dùng các lệnh chỉ đọc `Get-ItemProperty`, `netsh winhttp show proxy`, `Get-CimInstance`, `Get-NetTCPConnection`, `Resolve-DnsName`, `Test-NetConnection`, `curl.exe` và `Get-NetRoute` để xác minh từng lớp.
- Xác định tại sao Edge/Chrome, Firefox, Windows Service, Scheduled Task, Windows PowerShell 5.1, PowerShell 7, Java, Python, Node.js và các HTTP libraries có thể khác cấu hình.
- Đọc đúng **407 proxy auth, 403 policy, 502/504 upstream, CONNECT 200, TLS interception/trust và HTTP origin status**.
- Lập ma trận chẩn đoán có **cùng URL, account, method, thời điểm, IP, proxy route**, giữ chứng cứ và nghiệm thu an toàn sau xử lý.

## 2. Cùng URL, nhiều đường đi

~~~mermaid
flowchart LR
    U["Windows user session<br/>browser/desktop"] --> US["User proxy<br/>Manual / PAC / WPAD"]
    S["Windows Service<br/>account riêng"] --> WH["WinHTTP default<br/>hoặc app override"]
    C["CLI / ứng dụng khác"] --> APP["Env vars / config / SDK"]
    US --> P["HTTP proxy / secure web gateway"]
    WH --> P
    APP --> P
    US -. "DIRECT nếu chọn bypass" .-> O["Origin API/VIP"]
    WH -. "DIRECT nếu app chọn" .-> O
    APP -. "DIRECT nếu app chọn" .-> O
    P --> O
~~~

Sơ đồ minh họa **các nguồn lựa chọn proxy**, không phải ba proxy xếp nối tiếp bắt buộc. Một ứng dụng WinHTTP có thể chỉ định proxy **cho từng request**; một Java app có thể đọc JVM properties thay vì WinHTTP; `curl.exe` có thể đọc environment. **Không có quy tắc ưu tiên chung áp dụng cho tất cả phần mềm.**

### 2.1. Đường DIRECT và đường HTTP proxy khác nhau ở DNS

~~~text
DIRECT tới https://api.example.test/v1/health:
  Windows client → DNS của api.example.test → origin IP:443
  → TCP connect → TLS certificate verification → HTTP response

HTTP proxy cho HTTPS:
  Windows client → DNS của proxy.corp.example (nếu cần)
  → proxy IP:8080 → TCP connect
  → CONNECT api.example.test:443
  → proxy quyết định DNS/route tới origin
  → tunnel TCP, rồi TLS với hostname origin
  → HTTPS request và response
~~~

Trong trường hợp thứ hai, client **không nhất thiết tự phân giải** IP origin; proxy có thể dùng resolver khác và chọn IP khác. Do đó `Resolve-DnsName` ở client, `Test-NetConnection origin:443` và một HTTPS call **qua proxy** không phải ba phép thử của cùng một nhánh kết nối.

## 3. Ba nguồn cấu hình và một lớp policy

| Nguồn | Thông thường nằm ở đâu? | Ngữ cảnh | Không bảo đảm |
| --- | --- | --- | --- |
| **Proxy người dùng (WinINet/Windows Settings)** | Settings → Network & Internet → Proxy; Internet Options/LAN Settings; user registry | Nhiều browser/desktop app tham chiếu thiết lập system proxy theo tài khoản | Không tự áp cho Windows Service chạy account khác |
| **WinHTTP** | `netsh winhttp show proxy`, WinHTTP APIs, session/request options | App/service thực sự dùng WinHTTP, tùy phiên bản và cấu hình | Không phải proxy chung của mọi app, kể cả app dùng WinHTTP override |
| **Proxy ứng dụng** | Config file, HTTP client/SDK, environment, JVM properties, CLI args | Một application/process, có thể theo URL | Không chắc giống user UI/WinHTTP |
| **Policy quản trị** | Group Policy, MDM, browser enterprise policy, security agent | User, device hoặc app tùy policy | Giá trị user tự sửa có thể bị policy ghi đè |
| **Proxy/thiết bị trên đường mạng** | Transparent interception, VPN, cloud/secure web gateway | Có thể tác động cả khi app nghĩ DIRECT | Không nhất thiết xuất hiện trong registry proxy |

**WinINet và WinHTTP là các API/mô hình riêng**, không thể tóm tắt hoàn toàn thành “interactive app vs service”. Một số bản WinHTTP mới có cấu hình nâng cao/theo user; một số service không dùng WinHTTP, còn app desktop có thể dùng WinHTTP. Phải kiểm tra **API và tài khoản thực**.

## 4. Proxy của tài khoản người dùng hiện tại

Trên Windows hiện đại, Settings → Network & Internet → Proxy thường có:

- **Automatically detect settings**: cho phép tự phát hiện proxy, có thể liên hệ WPAD tùy OS/policy.
- **Use setup script**: URL dẫn tới **PAC file** quyết định proxy theo từng request.
- **Manual proxy**: proxy hostname/IP và port, có thể theo scheme.
- **Bypass/exceptions**: host/direct theo pattern; ý nghĩa cụ thể tùy API/app.

Internet Properties → Connections → LAN settings cũng thường phản ánh thiết lập proxy kế thừa liên quan WinINet. Giao diện của **user A** không phải cấu hình của service chạy dưới **LocalSystem** hoặc domain account B.

### 4.1. Đọc registry user bằng PowerShell (chỉ đọc)

~~~powershell
$path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
Get-ItemProperty -Path $path |
    Select-Object ProxyEnable,ProxyServer,ProxyOverride,AutoConfigURL,AutoDetect

# Ghi identity của chính PowerShell hiện tại
whoami
whoami /user
~~~

Ví dụ giả lập:

~~~text
ProxyEnable  : 1
ProxyServer  : proxy.corp.example:8080
ProxyOverride: <local>;*.internal.example
AutoConfigURL:
AutoDetect   : 0
~~~

**Cách đọc:**

- `ProxyEnable=1` thường biểu thị manual proxy theo dữ liệu user này, không phải tổng kết mọi policy/app.
- `ProxyServer` có thể là `http=proxy1:8080;https=proxy2:8443`, phân biệt scheme của **URL** với cách kết nối TLS tới proxy.
- `ProxyOverride` có thể chứa `<local>` cho tên không có dấu chấm theo semantics WinINet; nó **không mặc nhiên bao gồm toàn bộ subnet RFC1918**.
- `AutoConfigURL` là PAC URL nếu có; `AutoDetect` có thể không tồn tại trong khóa này tùy phiên bản/chính sách.
- `HKCU` ở đây là profile của **process hiện tại**, không phải profile của một Windows Service khác.

Nếu `ProxyEnable=0`, **chưa được kết luận DIRECT**, vì PAC/auto-detect hoặc app-specific proxy có thể vẫn hoạt động. Nếu registry chứa một proxy, cũng chưa chứng minh request đã dùng proxy đó; cần xem policy và socket/log thực.

### 4.2. Chú ý bảo mật khi thu cấu hình

Proxy URL, PAC URL, username và policy có thể lộ sơ đồ mạng hoặc thông tin xác thực. Không dump toàn bộ registry, user profile hay history vào ticket công khai. Che thông tin nội bộ khi báo cáo. Không chạy các câu lệnh ghi vào HKCU/HKLM trong giai đoạn điều tra.

## 5. WinHTTP default proxy: netsh chỉ phản ánh một phạm vi

~~~powershell
# WinHTTP classic default proxy (chỉ đọc).
netsh winhttp show proxy

# Đọc OS build để biết khả năng phiên bản.
Get-ComputerInfo | Select-Object WindowsProductName,WindowsVersion,OsBuildNumber
~~~

Ví dụ:

~~~text
Current WinHTTP proxy settings:
    Proxy Server(s) : proxy-winhttp.corp.example:8080
    Bypass List     : *.internal.example;<local>
~~~

Hoặc:

~~~text
Current WinHTTP proxy settings:
    Direct access (no proxy server).
~~~

**Giới hạn:** “Direct access” chỉ mô tả proxy default mà lệnh này hiển thị trong ngữ cảnh đó. Nó không chứng minh mọi WinHTTP request, browser, PowerShell, Java hay Python đang đi direct: ứng dụng có thể dùng API/session proxy riêng, PAC/WPAD, WinHTTP advanced/user settings (tùy OS) hoặc biến môi trường.

### 5.1. Chọn chỗ quan sát trước

| Triệu chứng | Nguồn nên xem đầu tiên | Vì sao |
| --- | --- | --- |
| Edge/Chrome chạy dưới user A lỗi | User settings + browser policy + socket | Thường tích hợp proxy hệ điều hành nhưng có policy/flags |
| WinINet desktop app lỗi | User context WinINet/PAC | Thường tách theo user |
| Service viết bằng WinHTTP lỗi | WinHTTP session/default + app config | Default không bắt buộc là effective request proxy |
| PowerShell/cURL CLI lỗi | Edition/runtime, environment, CLI args | PowerShell 5.1 có alias `curl`; cURL là binary riêng |
| Java/Python service lỗi | Process env + SDK/runtime config + service account | Có thể không đọc WinHTTP |

**Những lệnh không được thực thi trong bước quan sát:**

~~~text
netsh winhttp set proxy ...
netsh winhttp import proxy source=ie
netsh winhttp reset proxy
~~~

Đây là **lệnh thay đổi trạng thái**. `import proxy source=ie` không đảm bảo copy được mọi PAC/WPAD decision, credentials, auth policies hay app override. Reset proxy có thể làm nhiều Windows Services mất egress.

## 6. PAC và WPAD: chọn proxy theo chính URL

PAC là Proxy Auto-Configuration script, thường cung cấp hàm `FindProxyForURL(url, host)`:

~~~javascript
// Đoạn PAC minh họa học thuật, không phải cấu hình để triển khai.
function FindProxyForURL(url, host) {
    if (dnsDomainIs(host, ".internal.example")) {
        return "DIRECT";
    }
    if (shExpMatch(url, "https://api.example.test/*")) {
        return "PROXY proxy-a.corp.example:8080";
    }
    return "PROXY proxy-b.corp.example:8080; DIRECT";
}
~~~

PAC có thể chọn DIRECT cho API nội bộ, proxy A cho một URL, proxy B cho một URL khác. Hành vi **fallback DIRECT** khi proxy không truy cập được còn tùy engine, client/policy; không tự suy mọi application xử lý chuỗi trả về giống nhau.

WPAD (Web Proxy Auto-Discovery) là cơ chế tìm cấu hình tự động qua các kỹ thuật được hệ thống hỗ trợ như DHCP/DNS. Khi có sự cố, cần ghi:

1. **Nguồn PAC URL** từ user setting, GPO/MDM hay auto-detect?
2. **Phiên bản PAC** thực được app dùng và trạng thái tải/parse/cache?
3. **Quyết định cho URL chính xác**: scheme, hostname, path, DNS, IPv4/IPv6?
4. Có hàm `myIpAddress`, `dnsResolve`, `isInNet`, `shExpMatch` phụ thuộc mạng/VPN?
5. App/service có **hỗ trợ PAC/WPAD** hay chỉ nhận manual proxy?
6. Proxy fallback có được policy cho phép không?

Không tải/chạy PAC từ nguồn chưa được xác minh trên production. Rogue WPAD/PAC có thể chuyển lưu lượng sang proxy do kẻ khác kiểm soát; nếu nghi ngờ, xác thực nguồn qua đội quản trị mạng/an ninh theo quy trình.

## 7. Bypass và NO_PROXY không có semantics toàn cục

| Nguồn bypass | Ví dụ | Bẫy |
| --- | --- | --- |
| WinINet `ProxyOverride` | `*.internal.example;<local>` | `<local>` thường nói hostname không dấu chấm, không phải mọi IP private |
| WinHTTP bypass | `*.internal.example` | Default/mapping có thể khác user và app override |
| PAC | `DIRECT` theo hostname/URL/interface | Script quyết định theo ngữ cảnh, không chỉ string suffix |
| `NO_PROXY`/`no_proxy` | `localhost,127.0.0.1,.internal.example` | Matching hostname, port, wildcard, CIDR, IPv6 khác theo library |
| Browser enterprise policy | Policy bypass list | Có thể ưu tiên so với GUI |
| Ứng dụng | `http.nonProxyHosts`, custom patterns | Phụ thuộc chính HTTP client/library |

Không mặc định mọi client hiểu `NO_PROXY=10.0.0.0/8` hay IPv6 literal theo cùng cách. Một app có thể bypass `api.internal.example` trong khi app khác kết nối qua proxy; khi proxy không có route tới mạng nội bộ thì chỉ app thứ hai lỗi.

### 7.1. Minh họa bypass mismatch

~~~text
Browser:
    PAC cho *.internal.example → DIRECT
    api.internal.example → 10.60.2.30:443 → TCP/TLS/HTTP PASS

Service:
    App proxy → proxy.corp.example:8080
    Bypass không match *.internal.example
    Proxy CONNECT api.internal.example:443
    Proxy không route tới 10.60.2.0/24 → 502 hoặc 504
~~~

Kết luận tốt nhất lúc này là **hai app chọn đường khác nhau**. Phép thử direct thành công không chứng minh proxy hoạt động, cũng không có cơ sở mở port bừa trên server.

## 8. Biến môi trường của process: HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, NO_PROXY

~~~text
HTTP_PROXY / http_proxy
HTTPS_PROXY / https_proxy
ALL_PROXY / all_proxy
NO_PROXY / no_proxy
~~~

Nhiều công cụ sử dụng các biến này, nhưng **không có thứ tự ưu tiên chung cho mọi runtime**. `HTTPS_PROXY` trong nhiều HTTP clients là địa chỉ proxy cần dùng cho **HTTPS URLs**, không nhất thiết là proxy được kết nối bằng TLS; `http://proxy:8080` cũng có thể xử lý HTTPS bằng CONNECT.

~~~powershell
# Không in giá trị raw, vì proxy env có thể chứa user:password/token.
$names = 'HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NO_PROXY',
         'http_proxy','https_proxy','all_proxy','no_proxy'
$names | ForEach-Object {
    $v = [Environment]::GetEnvironmentVariable($_, 'Process')
    $length = 0
    if ($null -ne $v) { $length = $v.Length }
    [pscustomobject]@{
        Name=$_; Defined=($null -ne $v);
        Length=$length
    }
}

# User/Machine variables có thể tạo môi trường cho process mới.
foreach ($scope in 'User','Machine') {
    foreach ($name in 'HTTP_PROXY','HTTPS_PROXY','NO_PROXY') {
        $v = [Environment]::GetEnvironmentVariable($name, $scope)
        [pscustomobject]@{ Scope=$scope; Name=$name; Defined=($null -ne $v) }
    }
}
~~~

Một Windows Service đã chạy **không tự cập nhật environment** theo các thay đổi của console user. Env ở Process scope còn có thể được truyền bởi launcher, scheduled task, container hoặc service wrapper.

### 8.1. Phân biệt theo runtime

- **Python requests:** mặc định thường tin env (`trust_env`), nhưng session/per-request proxy hoặc app code có thể override.
- **Java:** có properties như `http.proxyHost`, `https.proxyHost`, `http.nonProxyHosts`, `java.net.useSystemProxies`; các thư viện HTTP bên trong có thể có chính sách khác.
- **Node.js:** việc tự đọc HTTP_PROXY/HTTPS_PROXY thay đổi theo phiên bản, HTTP client/agent/dispatcher và config; không nói mọi `fetch` tự hỗ trợ.
- **PowerShell/.NET:** `Invoke-WebRequest`, `HttpClient`, `WebRequest` có xử lý proxy phụ thuộc edition/runtime/defaults/app override.
- **Git, npm, pip, Docker, agent quản trị:** có thể có config proxy riêng, không suy từ WinHTTP default.

Không xuất toàn bộ `Env:` hoặc process command line ra ticket mở: dễ chứa password, access token, cloud credentials và proxy private hosts.

## 9. Windows Service: account và process thực

Một service chạy dưới `LocalSystem`, `NetworkService`, `LocalService`, virtual service account hoặc domain account có thể khác user tương tác về **HKCU/WinINet profile, quyền proxy auth, environment lúc khởi động và certificate trust**.

~~~powershell
# Ví dụ: chỉ đọc service đã biết tên, thay bằng service thật.
Get-CimInstance Win32_Service -Filter "Name='ExampleSvc'" |
    Select-Object Name,State,StartName,ProcessId,PathName

# PID thực của service; có thể còn helper/worker processes khác.
$svc = Get-CimInstance Win32_Service -Filter "Name='ExampleSvc'"
if ($svc.ProcessId -gt 0) {
    Get-Process -Id $svc.ProcessId |
        Select-Object Id,ProcessName,StartTime,Path
}
~~~

`PathName` hoặc process command line có thể mang tham số nhạy cảm: che thông tin khi báo cáo. Một service có nhiều worker/subprocesses; PID trong Service Control Manager **không nhất thiết là PID mở TCP socket của HTTP client**.

### 9.1. Tại sao chạy PowerShell dưới user A không tái hiện service B?

- `HKCU` của user A **khác** service B.
- Browser A có thể dùng Kerberos/NTLM integrated credentials; service B không có quyền proxy tương tự.
- Proxy trust CA nằm trong `CurrentUser\Root` A, service B dùng user store khác hoặc app truststore.
- Env của user console khác env của service đang chạy.
- App có thể đặt proxy cho từng request và không dựa vào WinHTTP default.

Quy trình: ghi **identity, PID, runtime, effective application config**, lấy proxy access log của account B rồi xác nhận peer TCP thực. Nếu cần chạy test dưới đúng account, phải dùng cơ chế quản trị/ủy quyền được phép; không tự giả mạo LocalSystem hoặc đọc profile user khác.

## 10. Get-NetTCPConnection: endpoint TCP thực mà process đang mở

~~~powershell
# Chỉ đọc các TCP connections được thiết lập.
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess

# Nếu đã biết PID của ứng dụng:
$targetPid = 1234   # Ví dụ, thay đúng PID thực.
Get-NetTCPConnection -OwningProcess $targetPid |
    Select-Object State,LocalAddress,LocalPort,RemoteAddress,RemotePort

# Phương án cổ điển nếu thiếu cmdlet:
netstat -ano -p tcp
~~~

Nếu app mở socket tới `10.20.1.10:8080`, bằng chứng phù hợp **đang kết nối proxy**; nếu tới `10.60.2.30:443` thì phù hợp **direct origin** hoặc một đích trung gian khác. Ghép đúng **PID, thời điểm request, hostname/IP, NAT/VPN và log**:

- TCP established tới proxy **chưa chứng minh CONNECT 200/auth thành công**.
- HTTP/2 connection pooling/keepalive có thể không tạo SYN mới trên mỗi request.
- Một process có thể vừa mở direct vừa proxy connections cho URL khác nhau.
- `netstat -p tcp` không cho biết QUIC/UDP; nếu liên quan HTTP/3 hãy thu UDP/app logs riêng.
- Proxy có thể nhận request từ helper process, không phải PID GUI hoặc service chính.

## 11. So DNS origin, proxy và hai phép thử TCP

Tên/IP ví dụ:

~~~text
URL:          https://api.example.test/v1/health
Proxy:        proxy.corp.example:8080
Origin:       10.60.2.30:443
Client:       Windows lab thuộc quyền quản lý
~~~

~~~powershell
# DNS ở client; proxy có thể dùng resolver khác.
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
Resolve-DnsName -Name proxy.corp.example -Type A
Resolve-DnsName -Name proxy.corp.example -Type AAAA

# Tóm tắt IP/interface/route cục bộ.
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 |
    Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric

# TCP trực tiếp tới origin (không phát HTTP CONNECT).
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed

# TCP tới proxy listener (chưa kiểm auth/policy/origin).
Test-NetConnection -ComputerName proxy.corp.example -Port 8080 -InformationLevel Detailed
~~~

| Direct origin TCP | Proxy TCP | Hướng suy luận hợp lệ |
| --- | --- | --- |
| FAIL | PASS | Direct route/firewall có thể bị chặn; proxy reachable nhưng chưa có CONNECT/auth |
| PASS | FAIL | Direct reachable; proxy host/port gặp lỗi hoặc không đúng đường |
| PASS | PASS | Cả hai TCP targets reachable, không chứng minh TLS/HTTP hoạt động |
| FAIL | FAIL | Kiểm DNS/route/VPN/IP family/firewall, endpoint chính xác và time window |

**DNS origin không resolve trên client** chưa loại trừ HTTPS qua HTTP proxy: client có thể chỉ cần resolve **proxy hostname**, và proxy resolve origin. Ngược lại proxy DNS sai có thể gây 502 dù client resolve origin được.

## 12. curl.exe vs PowerShell alias: đối chứng đúng tầng

Trong **Windows PowerShell 5.1**, `curl` có thể là alias của `Invoke-WebRequest`. Dùng `curl.exe` để gọi chương trình cURL thật:

~~~powershell
Get-Command curl -All
Get-Command curl.exe
curl.exe -V
~~~

Các lệnh sau chỉ dùng với **endpoint được phép** và **không dùng credentials trên CLI**:

~~~powershell
# Hành vi proxy mặc định của riêng curl.exe: env/CLI/config tùy build.
curl.exe -v --connect-timeout 5 --max-time 20 -o NUL https://api.example.test/v1/health

# Đối chứng direct theo cơ chế curl, không vô hiệu transparent proxy/VPN.
curl.exe --noproxy "*" -v --connect-timeout 5 --max-time 20 -o NUL https://api.example.test/v1/health

# Ép HTTP proxy test được cấp quyền; không đặt username/password trong command.
curl.exe --proxy "http://proxy.corp.example:8080" --noproxy "no-bypass.invalid" -v --connect-timeout 5 --max-time 20 -o NUL https://api.example.test/v1/health
~~~

Hãy tìm trong verbose output: proxy env nào được dùng, `Trying`/`Connected to` địa chỉ nào, có `CONNECT` không, status là gì và TLS verify kết quả nào. `--proxy` có thể chịu bypass `NO_PROXY`/các option khác tùy cURL; **log thực** quyết định. Ở phép explicit proxy phía trên, `--noproxy "no-bypass.invalid"` cố ý đặt một hostname giả **không trùng** với `api.example.test`, nhằm ngăn bypass kế thừa từ `NO_PROXY` khi thử proxy. Không dùng mẫu bypass giả này trong cấu hình production. `--noproxy "*"` là phép bypass riêng của cURL, chỉ thử direct nếu egress security policy cho phép, không phải cách chữa dịch vụ.

### 12.1. Đo mốc và IP remote

~~~powershell
curl.exe -sS -o NUL --connect-timeout 5 --max-time 20 -w "remote=%{remote_ip} local=%{local_ip} tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s http=%{http_code} connect=%{http_connect}" https://api.example.test/v1/health
~~~

`remote_ip` có thể là IP của **proxy**, không phải origin. `http_connect` là status CONNECT khi được dùng/hỗ trợ; giá trị 0 có thể đơn giản là không có CONNECT. Các `time_*` là mốc **tích lũy** từ lúc bắt đầu transfer, không phải những thời lượng độc lập để cộng. Proxy, DNS cache, connection reuse, redirect hoặc HTTP/2 có thể thay đổi ý nghĩa cách chia pha.

**Không chạy** `curl.exe -k`, `--insecure` hoặc tùy chọn bỏ qua xác minh chứng thư proxy chỉ để cho kết quả PASS: điều đó che lỗi TLS và giảm bảo mật. Dùng GET đối chứng đúng nghiệp vụ; `curl -I` phát HEAD có thể gặp response khác GET.

## 13. HTTP CONNECT và các mã lỗi cần định vị nguồn

~~~text
Client → proxy.corp.example:8080:
  CONNECT api.example.test:443 HTTP/1.1
  Host: api.example.test:443

Proxy → client:
  HTTP/1.1 200 Connection Established

Tiếp theo trong tunnel:
  TLS handshake với hostname/SNI origin
  HTTPS request → HTTP response
~~~

Đây là một mô hình **HTTP proxy dùng CONNECT**. Một số môi trường dùng HTTP/2 CONNECT, HTTPS proxy hay TLS inspection; cần ghi protocol thật, không áp ví dụ cho mọi proxy.

| Tín hiệu | Điều nên kiểm tra | Không tự kết luận |
| --- | --- | --- |
| TCP timeout tới proxy:8080 | DNS/IP proxy, route, VPN, firewall, listener | Origin API TCP/443 down |
| **407 Proxy Authentication Required** | Proxy auth challenge, service identity, Kerberos/NTLM/Negotiate | Origin trả HTTP 401 |
| **403** | Proxy policy/URL category hoặc origin policy — tìm nơi tạo status | Chắc chắn firewall client drop |
| **502/504** | Proxy/upstream DNS, TCP route, TLS, backend timeout | Client→proxy path hỏng |
| **CONNECT 200**, rồi TLS verification FAIL | Certificate issuer/SAN/chain, TLS inspection, trust store, clock | Proxy TCP không reachable |
| **CONNECT 200**, TLS PASS, origin HTTP 401/503 | Origin auth/backend hoặc reverse proxy/application | Proxy authentication 407 |
| HTTP 200 với body không đúng | Cache/CDN/proxy/backend/business logic | Mọi tầng mạng đều tốt |

**CONNECT 200 khác HTTP 200 của API.** Cùng một status `403`/`502` có thể được sinh bởi corporate proxy, CDN, reverse proxy hoặc origin; muốn xác định phải có response headers, proxy transaction ID, request/trace ID và upstream logs.

## 14. Proxy authentication: khi browser PASS nhưng service nhận 407

Một proxy doanh nghiệp có thể sử dụng **Kerberos, NTLM, Negotiate, Basic** hoặc cơ chế khác. Browser chạy theo domain user A có thể dùng integrated credentials theo chính sách nội bộ; service chạy `LocalSystem`, virtual account hoặc domain service account B có identity khác, thiếu quyền hoặc thiếu cơ chế giao tiếp challenge–response.

~~~mermaid
sequenceDiagram
    participant U as Browser user A
    participant S as Windows Service account B
    participant P as Corporate proxy
    participant O as Origin HTTPS
    U->>P: CONNECT + auth hợp lệ
    P-->>U: 200 Connection Established
    U->>O: TLS và HTTPS qua tunnel
    O-->>U: HTTP 200
    S->>P: CONNECT thiếu proxy auth hợp lệ
    P-->>S: 407 Proxy Authentication Required
    Note over S,P: Origin có thể chưa được thử
~~~

### 14.1. Checklist cho 407

1. Xác nhận **407 do proxy nào trả**, cho request nào, tại thời điểm nào; không gộp với HTTP 401 của origin.
2. Đọc **service StartName**, PID, user/identity thực, network zone và cơ chế authentication được proxy yêu cầu.
3. Xem **proxy access logs**: challenge scheme, HTTP CONNECT status cuối, policy rule, username hoặc service identity (ẩn dữ liệu riêng tư khi báo cáo).
4. Xem HTTP client của app hỗ trợ **default credentials**, explicit proxy credentials hay scheme cụ thể không; không mặc định WinHTTP luôn gửi credentials của user.
5. Nếu dùng **Kerberos**, kiểm tra SPN, realm/domain access, clock skew và policy theo quy trình được cấp quyền; đừng chỉnh SPN/ủy quyền chỉ dựa trên một 407.
6. Một 407 ban đầu có thể là **challenge được xử lý trong luồng auth thành công**. Hãy phân biệt một **challenge trung gian** với **407 cuối cùng khiến request thất bại**.
7. Chỉ sau khi xác định identity/policy sai, đề xuất thay đổi **least privilege**, không tắt xác thực proxy.

**Không chèn password** vào `--proxy-user user:password` hoặc URL `http://user:pass@proxy` trên command line, log hay tài liệu công khai. Command line có thể bị ghi vào process list/history/telemetry. Dùng cơ chế quản lý credentials/secrets và integrated authentication được tổ chức hỗ trợ.

## 15. TLS inspection: đường proxy đổi chuỗi certificate như thế nào?

Trong kết nối HTTPS DIRECT, client xác minh certificate gắn với **hostname origin**, chain, thời hạn và trust roots. Khi doanh nghiệp triển khai **TLS inspection**, proxy có thể terminate TLS và phát một chứng thư cho hostname đó được ký bởi **corporate CA** mà client cần tin cậy theo chính sách.

### 15.1. Browser PASS nhưng service TLS FAIL

| Thành phần | Browser/user A | Service/account B |
| --- | --- | --- |
| Proxy được chọn | proxy-a có TLS inspection | proxy-a hoặc proxy-b khác policy |
| Root certificates | Có thể có corporate CA trong `CurrentUser\Root` hoặc machine store | CurrentUser store của B có thể khác |
| HTTP library trust | Windows/browser trust theo policy | Windows machine, custom .NET/Java/Python truststore |
| SNI/hostname | Browser phát hostname chuẩn | App có thể dùng IP literal/SNI khác |
| TLS settings | ALPN, TLS version, policies của browser | Runtime/SDK phiên bản khác, mTLS hay client cert |
| Authentication | User A integrated proxy auth | Service account B khác |

Nếu CONNECT thành công nhưng TLS báo untrusted issuer/SAN mismatch, **không nên sửa firewall hoặc đổi MTU** trước. Cần lấy **issuer, subject/SAN, thumbprint, chain, hostname, thời gian và đúng trust store**. Mức trust và chain cũng có thể khác vì enterprise CA chưa được cài trong service account hoặc library dùng bundle riêng.

### 15.2. Chỉ đọc trust store và thời gian

~~~powershell
Get-ChildItem Cert:\CurrentUser\Root |
    Select-Object Subject,Issuer,Thumbprint,NotAfter

Get-ChildItem Cert:\LocalMachine\Root |
    Select-Object Subject,Issuer,Thumbprint,NotAfter

# Không sửa clock; chỉ ghi mốc và trạng thái đồng bộ.
(Get-Date).ToUniversalTime().ToString('o')
w32tm /query /status
~~~

**Chú ý:** `Cert:\CurrentUser\Root` là store của **tài khoản hiện chạy PowerShell**, không tự đại diện service B. Java và một số SDK có **custom truststore/bundle**, nên không thể kết luận chỉ bằng hai certificate stores Windows. Một chứng chỉ do “CA nội bộ” ký chỉ đáng tin khi CA/sha256 thumbprint được đội bảo mật xác minh, không import tùy ý certificate để chữa lỗi.

## 16. PowerShell 5.1, PowerShell 7 và .NET có thể xử lý proxy khác nhau

| Ứng dụng/runtime | Điều cần biết | Giới hạn khi so sánh |
| --- | --- | --- |
| **Windows PowerShell 5.1** | Trên .NET Framework, web cmdlets phiên bản cũ | `curl` có thể là alias của `Invoke-WebRequest` |
| **PowerShell 7+** | Trên .NET hiện đại, web cmdlets/HttpClient khác | Environment/system proxy defaults có thể khác PS 5.1 |
| **Invoke-WebRequest** | Có `-Proxy` và các tùy chọn auth tùy phiên bản | Cấu hình explicit proxy trong một lệnh không chứng minh app khác dùng vậy |
| **HttpClient/.NET** | Handler, `Proxy`, `UseProxy`, `DefaultProxy`, environment | Ứng dụng có thể override trên mỗi handler/request |
| **curl.exe** | Binary cURL thật, build và TLS backend tùy máy | Không mặc định đọc WinHTTP/WinINet giống Edge |

~~~powershell
$PSVersionTable | Select-Object PSVersion,PSEdition,OS
Get-Command Invoke-WebRequest
Get-Command curl -All
curl.exe -V

# Phép đối chứng explicit proxy, có quyền truy cập endpoint thử.
Invoke-WebRequest -Uri 'https://api.example.test/v1/health' -Proxy 'http://proxy.corp.example:8080' -TimeoutSec 20
~~~

Nếu proxy yêu cầu authentication, lệnh `Invoke-WebRequest` có thể trả 407 cho đến khi credentials được xử lý đúng cách. Cùng URL, PowerShell và cURL có thể khác HTTP version, default headers, redirect, auth, TLS backend hoặc certificate store. **Không dùng `-SkipCertificateCheck`** hoặc các tùy chọn insecure để biến lỗi TLS thành PASS giả.

### 16.1. So cùng URL không đồng nghĩa cùng request

Một ứng dụng có thể dùng POST cùng body và bearer token, còn `curl.exe` gửi GET không có auth. HTTP 200 từ `/health` không chứng minh nghiệp vụ `POST /v1/payments` hoạt động. Khi đối chứng phải ghi **URL, method, headers được phép chia sẻ, auth scope, body size, cache behavior, TLS SNI và request ID**, tránh đưa token/password vào PCAP/ticket.

## 17. Edge, Chrome, Firefox, WebView2 và desktop applications

- **Microsoft Edge và Google Chrome** thường tích hợp system proxy của user trên Windows nhưng có **enterprise policies, command-line flags, extensions và client network behavior**. Có thể xem policy effective tại `edge://policy` hoặc `chrome://policy`; đây là trang policy browser, không phải thay cấu hình.
- **Firefox** có lựa chọn riêng: no proxy, manual proxy, auto-detect, PAC URL, use system proxy; profile/policy có thể khác Edge.
- **WebView2** kế thừa nhiều thành phần Chromium nhưng được nhúng trong **host application**, có context/policy/command-line riêng.
- **Electron**, Java, Python, WinHTTP/WinINet desktop clients có thư viện và proxy options khác; không thể khẳng định chúng đều lấy Settings hiện thời.

### 17.1. Ma trận đối chiếu đúng hai process

| Thuộc tính | Browser thành công | App thất bại |
| --- | --- | --- |
| User/process | Interactive A, PID cụ thể | Service B, PID/helper |
| Proxy config | User PAC + Edge policy | WinHTTP/app config/env |
| Proxy được chọn | proxy-a hoặc DIRECT | proxy-b hoặc DIRECT |
| DNS origin | Local resolver hay proxy resolver | Có thể khác |
| TCP peer | Proxy:port hoặc origin:443 | Proxy:port hoặc origin:443 |
| Proxy auth | Domain user A | Service credentials B |
| TLS trust | User + machine/browser stores | User B/machine/custom truststore |
| App outcome | CONNECT 200, TLS PASS, HTTP 200 | 407 hoặc 502 hoặc TLS error |

**Một screenshot Settings “Proxy bật” không đủ** để chứng minh app đang dùng proxy đó. Lấy bằng chứng từ application logs, proxy transaction ID, PID socket và request thật.

## 18. DNS, IPv4/IPv6, VPN và Windows Firewall vẫn quan trọng

Một triệu chứng được gọi “proxy lỗi” có thể là:

- Client không phân giải được **proxy hostname**; PAC đúng nhưng proxy TCP chưa được thử.
- IPv4 proxy address hoạt động, IPv6 proxy address thất bại; browser fallback nhưng service chỉ chọn IPv6.
- VPN split tunnel làm route tới proxy khác nhau; user service có interface/route/context không như bạn nghĩ.
- Client TCP tới proxy port (8080/3128/443) bị firewall chặn; origin TCP/443 vẫn reachable nhưng không được phép direct theo policy.
- Proxy TCP/auth hoạt động nhưng proxy DNS/route tới **origin** hỏng.
- Proxy hoặc corporate security agent có **TLS inspection**, gây lỗi trust/hostname.
- Windows Firewall outbound rule theo process/service SID hoặc phần mềm bảo mật khác chặn một ứng dụng.
- Proxy PAC có `DIRECT` cho hostname nội bộ nhưng client không có VPN route tới subnet đó.

### 18.1. Lệnh chỉ đọc cho routing và firewall

~~~powershell
# Local interfaces, DNS servers và route tables; không thay đổi.
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-DnsClientServerAddress
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

# Thông tin firewall profile và sample rules.
Get-NetFirewallProfile
Get-NetFirewallRule -PolicyStore ActiveStore |
    Select-Object -First 30 DisplayName,Direction,Action,Enabled,Profile
~~~

`Get-NetFirewallRule` cho metadata của rule; muốn xác minh **port, application path, service SID và remote IP**, phải xem filter gắn với rule. Một outbound allow ở Windows Firewall **không đảm bảo** cloud security group, VPN gateway hoặc proxy policy cũng allow.

### 18.2. Test-NetConnection không nói gì về HTTP CONNECT

Một phép `Test-NetConnection proxy:8080` PASS xác minh TCP reachability tới **proxy listener** trong điều kiện thử; nó không kiểm proxy auth, policy hay upstream connection. `Test-NetConnection origin:443` FAIL trong hệ thống bắt buộc egress qua proxy có thể là **hành vi bình thường theo thiết kế**, không phải nguyên nhân của request qua proxy lỗi.

## 19. Packet capture, proxy log và lịch sử giao dịch

Ưu tiên thu **log và connection state chỉ đọc** trước. Khi cần PCAP/ETW/`pktmon`/`netsh trace`, phải có phạm vi, thời gian và quyền phù hợp: bật tracing có thể tăng I/O, tạo file chứa metadata, payload, cookie hoặc thông tin nội bộ; việc bật capture là **thao tác có ảnh hưởng vận hành**.

### 19.1. Năm nguồn bằng chứng bổ sung

1. **Application log:** URL/host, proxy lựa chọn, connect exception, TLS exception, final status, request ID.
2. **Proxy access log:** client/source, account, CONNECT authority, auth scheme, rule/policy, upstream IP/status, latency.
3. **Process/socket:** PID và peer TCP đang established; có kết nối tới proxy:port hay origin:443.
4. **Windows event/ETW/WinHTTP diagnostics:** chỉ thu theo quy trình khi log hiện tại không đủ và đúng phiên bản hệ điều hành.
5. **Capture hai điểm:** client→proxy và proxy→origin nếu cần xác định drop/delay, có thời gian UTC/offset và packet filter rõ.

### 19.2. Ma trận bằng chứng theo từng ranh giới

| Client→proxy TCP | CONNECT/status | Proxy→origin | Hướng chẩn đoán |
| --- | --- | --- | --- |
| Không có SYN/timeout | Chưa có | Chưa có | Client DNS proxy/route/firewall/VPN |
| TCP PASS | Final 407 | Có thể chưa thử | Identity, proxy auth scheme/challenge |
| TCP PASS | Proxy-generated 403 | Có thể chưa thử | ACL/category/url policy trên proxy |
| TCP PASS | 502/504 | Proxy không tới origin hoặc upstream fail | DNS/route/firewall/TLS phía proxy |
| TCP PASS | CONNECT 200, TLS FAIL | Có TCP tunnel | Trust, TLS interception, SNI, clock |
| TCP PASS | CONNECT 200, TLS PASS, origin 503 | Đường tới API tương đối tốt | Backend/application/reverse proxy |
| App chọn DIRECT | Không có CONNECT | Client→origin:443 | Bypass/PAC/app config và direct route |

Một proxy có thể dùng **connection pooling**, retry, cache hoặc nhiều upstreams, nên không ghép gói theo thời gian đơn thuần. Lưu **transaction/request ID, exact URL, source/remote IP và UTC**, điều chỉnh clock offset giữa Windows app và proxy. Một status 407 từ log khác phiên/tài khoản không phải bằng chứng cho request đang điều tra.

### 19.3. Đọc đồng hồ thay vì đoán chênh lệch

~~~powershell
(Get-Date).ToUniversalTime().ToString('o')
w32tm /query /status
~~~

RTT đo trên **cùng client** không cần so clock hai máy; nhưng one-way delay hoặc ghép proxy/app logs ở hai host phải biết time source, offset, timezone và ingestion delay. Không khẳng định gateway chặn sau khi client nhận response chỉ vì log server lệch giờ.

## 20. Sơ đồ quyết định xử lý sự cố proxy Windows

~~~mermaid
flowchart TD
    A["Windows app không gọi được HTTPS"] --> B["Chốt URL/method, PID, service account, timestamp UTC"]
    B --> C["Đọc user WinINet/PAC, WinHTTP, app/env và policy"]
    C --> D{"App thực dùng DIRECT hay PROXY?"}
    D -->|"DIRECT"| E["DNS origin, route, TCP origin:443"]
    D -->|"PROXY"| F["PAC/bypass decision, DNS và TCP proxy:port"]
    D -->|"Chưa rõ"| G["PID socket + application/proxy access logs"]
    G --> D
    F --> H{"CONNECT/proxy status?"}
    H -->|"407"| I["Proxy auth/identity/challenge"]
    H -->|"403"| J["Proxy policy hoặc nơi sinh status"]
    H -->|"502/504"| K["Proxy DNS/route/TCP/TLS upstream"]
    H -->|"200"| L["TLS trust/SNI/inspection rồi HTTP app"]
    E --> M["Ghép logs, packet, backend và nguyên nhân cạnh tranh"]
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N["Thay đổi scope hẹp có phê duyệt + rollback"]
    N --> O["Test app thật, user/service và negative security tests"]
~~~

### 20.1. Checklist 12 bước

1. **Chốt triệu chứng:** user/browser/CLI/service nào lỗi, URL, method, HTTP status/exception, UTC window và request ID.
2. **Chốt identity:** account, PID/process helper, OS build, PowerShell/runtime/app library version, interface/VPN hiện tại.
3. **Đọc nguồn proxy:** user Settings/registry (manual/PAC/WPAD/bypass), WinHTTP default, Process/User/Machine env, app config, GPO/MDM/enterprise policy.
4. **Xác định proxy effective cho URL:** DIRECT/proxy host nào, fallback/bypass ra sao, proxy policy thực và source log.
5. **Tách DNS:** DNS của proxy và origin, bên nào resolve origin, A/AAAA và IP remote thực.
6. **Thử TCP hai đường riêng:** proxy:port và origin:443; đừng biến direct TCP fail thành chứng cứ proxy fail.
7. **So cURL có điều kiện:** behavior mặc định, direct (nếu được phép), explicit proxy, ghi verbose/exit/final status.
8. **Đọc HTTP layers:** 407 proxy auth, 403 policy, 502/504 proxy upstream, CONNECT 200, origin HTTP status.
9. **Xác minh TLS:** SNI, issuer, SAN, chain, CurrentUser/LocalMachine/custom truststore, TLS inspection, clock.
10. **Ghép log và packet:** PID, user account, proxy transaction ID, request ID, source/remote IP, time window, route.
11. **Chỉ thay đúng điểm có bằng chứng:** app proxy, PAC, bypass, auth, truststore hoặc route theo change management/rollback.
12. **Nghiệm thu:** browser và app/service thật, URL thật, TLS verify bật, HTTP nghiệp vụ PASS và **negative tests** đảm bảo không mở egress ngoài policy.

## 21. Sáu tình huống chẩn đoán thực tế

### A. Edge hoạt động, service WinHTTP mặc định DIRECT thất bại

**Triệu chứng:** Browser theo user PAC gọi public API thành công, service app WinHTTP connect trực tiếp và timeout.

**Bằng chứng:** PAC của browser chọn `proxy-a:8080`; WinHTTP classic default DIRECT; service log/peer socket xác nhận nó **thực sự chọn DIRECT**, egress firewall drop TCP origin:443. Không có evidence ứng dụng WinHTTP dùng PAC/explicit proxy riêng.

**Kết luận tạm:** **Khác proxy path** giữa browser và service. **Biện pháp phù hợp:** cấu hình service đúng proxy/auth qua cơ chế app/WinHTTP được phê duyệt, xác nhận các service khác; không chạy `import proxy source=ie` mù quáng.

### B. Cùng proxy nhưng service nhận final 407

**Triệu chứng:** Browser user A đi qua proxy-a nhận HTTP 200, service account B nhận 407.

**Bằng chứng:** Proxy access log gắn account B với CONNECT bị từ chối vì auth scheme/permission; browser A dùng integrated auth thành công. TCP proxy:8080 vẫn PASS.

**Kết luận:** **Proxy authentication/authorization**, không phải route TCP origin. **Biện pháp:** phối hợp IAM/proxy team kiểm tra service identity, challenge mechanism và permission scope; không lưu proxy password trong lệnh.

### C. API nội bộ dùng direct trong browser nhưng qua proxy trong Python service

**Triệu chứng:** Browser gọi `api.internal.example` thành công, Python app nhận proxy 504.

**Bằng chứng:** Browser PAC trả DIRECT, Python HTTP client nhận `HTTPS_PROXY` và `NO_PROXY` không match; proxy không định tuyến được `10.60.2.0/24`.

**Kết luận:** Bypass **không nhất quán** giữa PAC và app env. **Biện pháp:** nếu policy cho phép, sửa bypass hoặc thiết kế proxy cho internal traffic theo phạm vi chính xác; không cho phép direct tới public URLs ngoài scope.

### D. CONNECT 200 nhưng service TLS verification thất bại

**Triệu chứng:** Proxy TCP và CONNECT PASS, ứng dụng báo untrusted certificate chain.

**Bằng chứng:** Enterprise inspection cấp certificate cho origin bằng corporate CA; user browser có CA/trust nhưng service account hoặc custom Java truststore thiếu chain hợp lệ.

**Kết luận:** **TLS trust/inspection context**, không phải firewall TCP. **Biện pháp:** xác minh issuer/thumbprint và chính sách security, cập nhật truststore đúng account sau phê duyệt; không dùng insecure flags.

### E. Bật VPN thì PAC/WPAD đổi proxy

**Triệu chứng:** Laptop với cùng user/URL chạy tốt trên LAN công ty, lỗi ở home-office VPN.

**Bằng chứng:** PAC URL/version/`myIpAddress`/DNS và VPN source/interface thay đổi, dẫn đến proxy B hoặc DIRECT thay vì proxy A; service dùng auto config engine khác browser.

**Kết luận tạm:** **Proxy auto-selection theo network context**. **Biện pháp:** so source IP, DNS, PAC decision, route, proxy policy và logs trong hai điều kiện trước khi sửa VPN/gateway.

### F. PowerShell explicit proxy PASS, Java service vẫn direct FAIL

**Triệu chứng:** `Invoke-WebRequest -Proxy ...` thành công, Java service gọi direct và bị egress firewall chặn.

**Bằng chứng:** Java client/library không dùng proxy của PowerShell, startup JVM properties/SDK config thiếu hoặc bị override; socket của Java đi origin:443.

**Kết luận:** Phép thử và ứng dụng dùng **proxy configuration path khác nhau**. **Biện pháp:** chỉnh đúng HTTP client Java theo policy, test trong service account và dùng proxy log/remote IP chứng minh; không thay WinHTTP nếu Java không dùng WinHTTP.

## 22. Lab mô phỏng: đối chiếu các nguồn cấu hình

~~~text
Windows user:       CORP\alice
Service account:    CORP\svc-api
URL:                https://api.example.test/v1/health

User settings:
  ProxyEnable=0
  AutoConfigURL=https://pac.corp.example/proxy.pac
  PAC chọn: PROXY proxy-a.corp.example:8080

WinHTTP default:
  Direct access (no proxy server)

Service ExampleSvc:
  App config: http://proxy-b.corp.example:8080
  Proxy authentication: chưa cấu hình phù hợp

PowerShell console user:
  HTTPS_PROXY=http://proxy-a.corp.example:8080
  NO_PROXY=.internal.example

Network:
  TCP tới proxy-a:8080 = PASS
  TCP tới proxy-b:8080 = PASS
  TCP direct tới origin:443 = BLOCK theo egress policy

Results:
  Edge:        CONNECT proxy-a -> 200, TLS verified, HTTP 200
  curl.exe:    CONNECT proxy-a -> 200, TLS verified, HTTP 200
  ExampleSvc:  CONNECT proxy-b -> final 407
  Test-NetConnection origin:443 = FAIL
  Test-NetConnection proxy-b:8080 = PASS
~~~

### Câu hỏi tự kiểm tra kèm đáp án

**Câu 1.** `ProxyEnable=0` chứng minh Edge không dùng proxy?

*Đáp án:* Không. Manual proxy có thể tắt nhưng PAC vẫn quyết định proxy A.

**Câu 2.** WinHTTP hiển thị DIRECT nhưng service dùng proxy-b, có mâu thuẫn không?

*Đáp án:* Không. Service có **app-specific proxy override**; default chỉ là một đầu vào.

**Câu 3.** `Test-NetConnection origin:443` FAIL chứng minh origin down?

*Đáp án:* Không. Network policy chỉ cho egress qua proxy; direct TCP bị chặn theo thiết kế.

**Câu 4.** `Test-NetConnection proxy-b:8080` PASS chứng minh HTTP service chạy?

*Đáp án:* Không. Đường TCP tới proxy tốt, nhưng CONNECT bị **407 auth**.

**Câu 5.** 407 khác 401 thế nào?

*Đáp án:* 407 yêu cầu xác thực **proxy**; 401 thường là HTTP origin/application authentication. Xem nơi phát status.

**Câu 6.** Có nên dùng `netsh winhttp import proxy source=ie` để chữa?

*Đáp án:* Không mặc định. Lệnh đổi cấu hình, không bảo đảm PAC/credentials/app override; service vẫn có proxy-b riêng.

**Câu 7.** `curl.exe --noproxy "*"` fail nhưng curl mặc định PASS gợi ý gì?

*Đáp án:* Direct egress bị giới hạn, đường proxy hoạt động. Không tự sửa Windows route/firewall nếu đây là policy chủ đích.

**Câu 8.** Nếu proxy-b trả 502 thay 407, điều tra gì?

*Đáp án:* Proxy DNS origin, upstream route/firewall, TCP/TLS connect, origin availability và log từ nơi phát 502.

**Câu 9.** Vì sao HTTPS_PROXY trong PowerShell user A không chắc áp cho ExampleSvc?

*Đáp án:* Khác process/account/env lúc khởi động và service có cấu hình proxy riêng.

**Câu 10.** Nếu browser PASS nhưng service TLS FAIL sau CONNECT 200, cần xem gì?

*Đáp án:* Trust stores của đúng account, issuer/SAN/chain, enterprise inspection/CA, clock và custom truststore. Không dùng `-k`.

**Câu 11.** `NO_PROXY=.internal.example` có bypass `api.example.test`?

*Đáp án:* Không theo ý nghĩa domain thông thường: hai suffix khác nhau; semantics cụ thể vẫn do app quyết định.

**Câu 12.** Browser dùng connection pooling, không có TCP SYN mới khi Refresh; phải chăng không có request?

*Đáp án:* Không. Persistent HTTP/2/TCP connection có thể tái sử dụng; cần HTTP/proxy logs và request ID.

**Câu 13.** Ghi remote IP làm gì khi API và proxy có IPv4/IPv6?

*Đáp án:* Để biết đang kết nối **proxy hay origin**, family nào, route nào. Proxy có thể dùng origin IP khác client resolver.

**Câu 14.** Có nên đặt proxy password vào `curl --proxy-user` trong lệnh?

*Đáp án:* Không. Có nguy cơ lộ process list/history/log; dùng secrets/integrated auth do tổ chức quản trị.

**Câu 15.** Sau khi sửa bypass cho app PASS, negative test nào quan trọng?

*Đáp án:* Public URLs vẫn phải đi qua proxy theo policy, service không có quyền vẫn bị chặn, TLS verification vẫn bật; không mở egress ngoài scope.

**Câu 16.** Khi PAC báo DIRECT và ứng dụng báo 407, câu hỏi ưu tiên?

*Đáp án:* **Ứng dụng có thực sử dụng PAC đó không?** Có thể nó đọc env/app override, PAC khác hoặc dùng proxy riêng.

## 23. Ma trận triệu chứng: không bỏ qua giả thuyết cạnh tranh

| Browser | Service/CLI | Bằng chứng bổ sung | Hướng ưu tiên |
| --- | --- | --- | --- |
| PASS | Fail TCP tới proxy | Proxy hostname/IP/port, VPN, route, egress ACL | Proxy reachability, app chọn nhầm proxy |
| PASS | Final 407 | Cùng proxy nhưng khác identity/auth | Proxy auth/service account |
| PASS | 403 | Proxy policy khác user/URL/group | Proxy ACL/category, nơi sinh status |
| PASS | 502/504 | Proxy-to-origin connect/resolve fail | Proxy upstream DNS/route/firewall/TLS |
| PASS | TLS verification FAIL | CA/trust khác user/machine/custom bundle | Trust/inspection/SNI/clock |
| PASS | Direct TCP timeout | Browser qua proxy; service DIRECT | Config WinINet/WinHTTP/app mismatch |
| FAIL | PASS | Browser PAC Firefox/manual/policy khác | Browser context/enterprise policy |
| Cả hai FAIL | Proxy port timeout | Cùng proxy/IP/time window | Proxy/network incident, kiểm source |
| Cả hai FAIL | HTTP 503 sau CONNECT 200 | Origin/backend timeout hoặc service issue | Proxy/upstream/backend application |
| Chỉ VPN FAIL | PAC chọn proxy khác, DNS/route đổi | WPAD/PAC/VPN split route, IPv4/v6 |

“Browser PASS” chỉ có ý nghĩa khi **cùng URL, method, hostname/SNI, tài khoản và thời gian**. Một browser trả cached HTTP 200 không chứng minh service POST tới origin tốt.

## 24. Thay đổi an toàn: đúng nơi, đúng scope, có rollback

| Bằng chứng đã xác minh | Thay đổi có thể cân nhắc sau phê duyệt | Nghiệm thu bắt buộc |
| --- | --- | --- |
| Service cần egress qua proxy nhưng chọn DIRECT | App/WinHTTP proxy config đúng theo thiết kế | Process socket tới đúng proxy; HTTP success |
| PAC chọn proxy sai khi VPN | Cập nhật PAC/policy/DNS/WPAD nguồn tin cậy | Cùng URL đúng proxy ở LAN và VPN, không tạo bypass bất hợp lệ |
| 407 do service thiếu quyền | Proxy account/auth configuration least privilege | Final CONNECT 200, account ngoài scope vẫn deny |
| Bypass thiếu hostname nội bộ | Pattern đúng semantics ứng dụng | Internal URLs đúng policy, public không bypass trái phép |
| Enterprise CA thiếu ở truststore đúng app | CA chain/trust theo bảo mật phê duyệt | TLS verified không dùng insecure, hostname hợp lệ |
| Proxy resolve origin sai | Chỉnh DNS/route **tại proxy** | CONNECT/TLS/HTTP PASS, client DNS không bị sửa vô ích |
| WinHTTP default sai và app thực sự dùng default | Điều chỉnh WinHTTP có scope/rollback | Các Windows Services phụ thuộc proxy không bị phá |

**Không** reset WinHTTP toàn máy, đổi registry hàng loạt, tắt proxy, tắt firewall/VPN hoặc bỏ TLS verification để chữa “Internet lỗi” khi chưa chứng minh. Những thay đổi ấy có thể mở đường egress không mong muốn, rò rỉ credentials và làm gián đoạn ứng dụng khác.

### 24.1. Positive và negative tests

- **Positive:** đúng ứng dụng, account, URL, method, SNI đi qua đường hợp lệ, CONNECT/auth/TLS/HTTP thành công; logs và trace ID khớp; latency đủ SLO.
- **Negative:** domain/port không được phép vẫn bị từ chối; service account không có quyền không nhận proxy auth; direct egress không bị mở ngoài phạm vi; TLS verification không bị vô hiệu.
- **Regression:** browser của user, Windows Service và các scheduled tasks liên quan còn hoạt động; LAN/VPN, IPv4/IPv6, PAC fallback được kiểm nếu thiết kế yêu cầu.
- **Operational:** so HTTP 407/403/502/504, error rate, TCP connect, TLS time và app response với baseline; theo dõi sau change.

## 25. Biên bản điều tra có thể tái sử dụng

~~~text
Incident ID / người phụ trách / UTC window / clock offset:
Máy/Windows OS build/PowerShell runtime/VPN/IPv4-v6:
Ứng dụng/PID/helper process/version, Windows Service StartName:
URL/method/SNI và DNS A/AAAA/actual remote IP:
Triệu chứng: DNS, TCP, CONNECT 407, TLS, HTTP status:
User proxy: ProxyEnable/ProxyServer/ProxyOverride/AutoConfigURL/AutoDetect:
Settings và GPO/MDM/browser policy effective:
WinHTTP show proxy và context/OS version:
App proxy config/env Process-User-Machine (secrets redacted):
PAC/WPAD URL/version/decision cho exact URL nếu xác minh:
Bypass/NO_PROXY patterns và semantics runtime:
Proxy hostname/IP/port, auth scheme và policy rule ID:
Direct TCP origin:443 và proxy TCP:port results:
Process connection PID -> proxy/origin; NAT/VPN route:
CONNECT status (challenge và final), proxy upstream IP/status:
TLS issuer/SAN/chain/truststore user-vs-service/clock:
HTTP origin status, request ID, cache, response size/upstream logs:
Proxy logs và client logs cùng timezone/time offset:
Packet/capture points nếu có, capture loss/filter limitations:
Giả thuyết ủng hộ/bác bỏ, nguồn bằng chứng và độ chắc chắn:
Đề xuất change scope/security impact/approval/rollback:
Positive và negative tests, regressions, owner và follow-up:
~~~

### 25.1. Ví dụ kết luận có giới hạn bằng chứng

> **Triệu chứng:** Edge theo user A gọi API trả HTTP 200. Windows Service `ExampleSvc` chạy domain account B báo final 407. `Test-NetConnection` tới origin:443 thất bại nhưng tới proxy-b:8080 thành công.
>
> **Bằng chứng:** User PAC chọn proxy-a, app config service chỉ định proxy-b; proxy-b access log gắn đúng account B, URI CONNECT và timestamp, từ chối vì proxy auth policy. `netsh winhttp show proxy` hiện DIRECT nhưng service có override, do vậy không thể dùng giá trị này để kết luận service đang direct. Proxy không có upstream transaction tới origin cho request bị 407.
>
> **Kết luận:** Sự cố mạnh nhất nằm ở **proxy authentication/configuration của service**. Direct TCP failure phù hợp chính sách bắt buộc egress qua proxy; chưa có bằng chứng origin hay firewall TCP/443 tự hỏng.
>
> **Biện pháp:** Phối hợp nhóm ứng dụng/IAM/proxy xác minh auth scheme/service permission và sửa có phạm vi; không reset WinHTTP hay bỏ TLS verification. Kiểm lại final CONNECT 200, TLS verified, HTTP nghiệp vụ PASS và negative test cho account không được phép.

## 26. Ghi nhớ

**Không có một “proxy Windows” duy nhất mà mọi chương trình bắt buộc dùng.** WinINet/user settings, WinHTTP default và app/process settings (environment, PAC, policy, code, service identity) là **những nguồn cấu hình độc lập có thể chồng lấn**. Một request có thể đi DIRECT, qua HTTP proxy bằng CONNECT, được TLS inspection, hoặc chịu proxy mạng mà ứng dụng không thấy. Thành công của Edge, `Test-NetConnection` hay `curl.exe` chỉ chứng minh **đường mà chính phép thử đó sử dụng**.

Trình tự cần nhớ: **chốt URL/process/account/UTC → đọc user settings + WinHTTP + app/env/policy → xác định PAC/bypass và proxy thực được chọn → phân biệt DNS/TCP origin với DNS/TCP proxy → đọc CONNECT/auth 407, policy 403, upstream 502/504 → xác minh TLS/HTTP và request ID → đối chiếu log/socket theo đúng process → thay đổi có bằng chứng, scope hẹp, rollback và negative tests**. Đó là cách chẩn đoán Windows proxy mà không vô tình mở egress, phá cấu hình ứng dụng khác hoặc che đi một sự cố bảo mật.
