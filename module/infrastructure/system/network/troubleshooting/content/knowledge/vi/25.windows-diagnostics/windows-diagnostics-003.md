# Kiểm tra phân giải tên bằng Resolve-DnsName và hosts file

Một máy Windows truy cập `https://api.internal.example` bị timeout, trong khi máy đồng nghiệp vẫn kết nối bình thường. Kỹ thuật viên dùng `nslookup api.internal.example`, thấy DNS server trả `10.20.30.50`, rồi kết luận DNS đã đúng. Nhưng máy lỗi có dòng trong **hosts file** trỏ tên ấy tới IP cũ `10.20.30.10`. Ứng dụng có thể dùng kết quả local này và gửi TCP SYN tới server đã ngừng phục vụ. Trả lời DNS server đúng **không chứng minh ứng dụng đã chọn đúng IP**.

Ngược lại, `Resolve-DnsName` có thể trả IP đúng nhưng trình duyệt dùng DNS-over-HTTPS (DoH), DNS cache riêng, HTTP forward proxy hay VPN split DNS nên kết quả PowerShell không phản ánh đường đi của request. Phải phân biệt **DNS server response**, **Windows resolver result**, **hosts mapping**, **cache** và **remote IP thật**.

Bài thuộc chương **Chẩn đoán Windows** của module `NETWORK_TROUBLESHOOTING`. Theo định hướng module, chúng ta khoanh vùng lỗi bằng giả thuyết và bằng chứng từ DNS, IP, routing, TCP, TLS, HTTP, packet capture và log thay vì chỉnh cấu hình theo phỏng đoán. Trọng tâm bài là **kiểm tra phân giải tên bằng Resolve-DnsName và hosts file**, kèm các đối chứng cần thiết.

## 1. Mục tiêu học tập

Sau bài này bạn có thể:

1. Đọc các bản ghi A, AAAA, CNAME và những trường quan trọng của `Resolve-DnsName`.
2. Phân biệt các chế độ `-NoHostsFile`, `-DnsOnly`, `-Server`, `-CacheOnly` và `-TcpOnly`.
3. Đọc file hosts chuẩn tại `C:\Windows\System32\drivers\etc\hosts` mà không sửa.
4. Nhận diện mapping cũ, comment, alias, tên file nhầm đuôi và IPv6 mapping.
5. Đọc DNS cache, DNS servers theo adapter, search suffix, NRPT và VPN split DNS.
6. Hiểu vì sao browser/DoH/proxy/app cache có thể cho kết quả khác PowerShell.
7. Phân biệt NXDOMAIN, NODATA, SERVFAIL, REFUSED, timeout với TCP/TLS/HTTP failure.
8. Xác minh IP đích ứng dụng thực chọn và khoanh vùng lỗi sau DNS.
9. Dùng lệnh đọc-only, không flush DNS hay thay hosts để thử mò.
10. Báo cáo có đối chứng, giới hạn suy luận và owner khắc phục.

> **An toàn:** Các địa chỉ thuộc dải tài liệu `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, địa chỉ private và hostname `*.example` trong bài đều minh họa. Truy vấn DNS/TCP có thể phát lưu lượng; chỉ thử trên hệ thống được phép. Không tự sửa hosts file, xóa DNS cache, thay DNS server, tắt VPN/DoH/proxy hay bỏ TLS verification trên production. Kết quả có thể chứa tên miền nội bộ: bảo vệ dữ liệu và chỉ chia sẻ output cần thiết.

---

## 2. Một hostname có nhiều nguồn phân giải

```text
URL: https://api.internal.example/v1/health
      |
      v
Application selects name, proxy mode, cache or reused connection
      |
      +--- Browser cache or DoH?
      +--- Forward proxy resolves origin?
      |
      v
Windows name resolution path (if application uses it)
      |
      +--- Hosts file / DNS Client cache
      +--- DNS suffix, interface DNS servers, NRPT/VPN
      +--- A/AAAA/CNAME DNS queries
      +--- Some LLMNR/NetBIOS fallback cases
      |
      v
IP address chosen by application
      |
      v
Routing -> TCP or QUIC -> TLS -> HTTP/gRPC
```

Đây là các nguồn/bước **có thể xảy ra**, không phải một thứ tự bất biến trên mọi Windows version, API và ứng dụng.

- `nslookup` hữu ích để hỏi DNS server, nhưng không mô phỏng đầy đủ hosts/cache của ứng dụng.
- `Resolve-DnsName` trả kết quả theo ngữ cảnh cmdlet và các tham số.
- Browser có thể giữ cache riêng hoặc dùng DoH; service có thể tái sử dụng TCP connection.
- Nếu dùng forward proxy, client có thể chỉ phân giải **tên proxy**; proxy phân giải origin.
- VPN có thể đặt DNS servers, NRPT và suffix riêng.
- Hostname nhiều A/AAAA: app có thể chọn IP khác record đầu tiên trong output.

**Đặt câu hỏi chính xác:** ứng dụng nào, tên nào, lúc nào, adapter/VPN nào, resolver nào, IP nào và lỗi ở bước nào?

## 3. Chuẩn hóa triệu chứng trước khi đo

| Thuộc tính | Ví dụ giả định | Mục đích |
|---|---|---|
| Host Windows | `client-win-17` | Chọn máy bị ảnh hưởng |
| Ứng dụng | Browser/agent/Windows service | Resolver và cache khác nhau |
| URL | `https://api.internal.example:443/v1/health` | Ghi đúng hostname, port/path |
| Thời điểm | `2026-12-08T10:20:00+07:00` | So TTL, VPN, DNS log |
| Network | Wi-Fi công ty + VPN | Split DNS và adapter khác |
| DNS kỳ vọng | `10.20.30.50` do owner xác nhận | Không tự đoán IP |
| Lỗi thực | Resolve error/TCP timeout/TLS error/HTTP 403 | Chọn tầng điều tra |
| Phạm vi | Một laptop, subnet hay toàn tổ chức | Khoanh vùng |

HTTP 403 có request ID cho thấy request đã tới một HTTP endpoint, dù có thể sai backend; nó khác hoàn toàn lỗi không phân giải được tên.

## 4. Resolve-DnsName: lệnh và kết quả

Cmdlet thường có sẵn trên Windows hiện đại qua module DnsClient, nhưng khả năng module/flags có thể khác theo hệ điều hành/PowerShell.

```powershell
# Hỏi tên theo ngữ cảnh mặc định của cmdlet
Resolve-DnsName -Name "api.internal.example"

# Phân biệt IPv4 và IPv6
Resolve-DnsName -Name "api.internal.example" -Type A
Resolve-DnsName -Name "api.internal.example" -Type AAAA

# Hỏi bản ghi alias
Resolve-DnsName -Name "api.internal.example" -Type CNAME
```

Output giả định:

```text
Name                    Type TTL Section IPAddress
----                    ---- --- ------- ---------
api.internal.example    A    120 Answer  10.20.30.50
```

Ý nghĩa trường:

- `Name`: tên trong response, có thể khác query khi có CNAME.
- `Type`: kiểu A, AAAA, CNAME, TXT, MX, SRV, PTR…
- `TTL`: TTL theo ngữ cảnh record/response, không bảo đảm app cache đúng khoảng đó.
- `Section`: Answer/Authority/Additional theo dữ liệu trả.
- `IPAddress`: địa chỉ A/AAAA; `NameHost` có thể là tên trỏ tới của CNAME/PTR.

**Lệnh thành công không chứng minh** TCP/443, TLS, HTTP hoạt động hay app thực dùng IP đó.

### 4.1. Các record khác nhau

| Type | Ý nghĩa | Tránh hiểu sai |
|---|---|---|
| A | IPv4 | App chắc chắn chọn IPv4 |
| AAAA | IPv6 | IPv4 không tồn tại |
| CNAME | Alias tới tên khác | CNAME là IP |
| PTR | Reverse name | PTR đúng là điều kiện bắt buộc cho HTTPS |
| MX | Mail exchanger | HTTP client mặc định dùng MX |
| SRV | Service discovery metadata | Mọi ứng dụng đều truy vấn SRV |
| TXT | Metadata tự định nghĩa | TXT quyết định route TCP |

Một hostname có nhiều A/AAAA; IP app chọn có thể khác thứ tự hiển thị do resolver/cache/Happy Eyeballs. Phải xác minh remote IP thực khi kết luận.

### 4.2. Lưu thông tin khi báo cáo

```powershell
(Get-Date).ToString("o")

Resolve-DnsName -Name "api.internal.example" -Type A |
    Format-Table Name, Type, TTL, Section, IPAddress -AutoSize
```

Thêm hostname, DNS server/VPN context, time và record type. Hai lượt cách nhau vài phút không phải cùng một snapshot.

## 5. Hosts file Windows: đường dẫn và cú pháp

Vị trí:

```text
C:\Windows\System32\drivers\etc\hosts
```

Đây là file văn bản **không có phần mở rộng .txt**. Nội dung minh họa:

```text
# Static mappings for an approved lab
127.0.0.1       localhost
::1             localhost
10.20.30.10     api.internal.example api-old.internal.example
2001:db8:20::7  ipv6-lab.internal.example
```

- Dòng có `#` mở đầu là comment.
- Các field thường phân cách bằng space/tab; sau địa chỉ có thể có nhiều aliases.
- Hosts không có port/path, TTL DNS, CNAME, wildcard zone hay DNSSEC.
- Mapping IPv4 và IPv6 độc lập; server tại một IP vẫn phải có TLS certificate/Host phù hợp.
- File hosts là nguồn mapping tĩnh, không phải chứng minh toàn bộ DNS server.

### 5.1. Lệnh chỉ đọc hosts chuẩn

```powershell
$hostsPath = Join-Path $env:SystemRoot "System32\drivers\etc\hosts"

Get-Content -LiteralPath $hostsPath

Select-String -LiteralPath $hostsPath -Pattern "api.internal.example"
```

`Select-String` có thể khớp comment hoặc substring của tên dài hơn. Cần đọc nguyên dòng và xác minh cú pháp, không kết luận mapping đang active chỉ vì chuỗi xuất hiện.

### 5.2. Bẫy thường gặp

- Mapping cũ còn sau migration.
- Dòng đã comment nhưng người vận hành tưởng có hiệu lực.
- Alias nằm sau tên chính bị bỏ qua.
- File mới tên `hosts.txt` được tạo cạnh file `hosts` thật.
- Windows Explorer ẩn extension làm sửa nhầm file.
- Có nhiều entry trùng hostname hoặc khác IP family.
- EDR/endpoint management tự khôi phục file theo policy.
- Malware hay thay đổi trái phép có thể hijack tên.

**Không xóa mapping lạ theo phỏng đoán**. Ghi owner, change history và kết quả hiện hành trước khi đề xuất sửa.

## 6. Đối chứng với -NoHostsFile

`-NoHostsFile` yêu cầu phép phân giải không dùng hosts file. Nó giúp cô lập một nguồn mapping.

```powershell
# A: theo hành vi mặc định của Resolve-DnsName
Resolve-DnsName -Name "api.internal.example" -Type A

# B: loại hosts file khỏi phép phân giải
Resolve-DnsName -Name "api.internal.example" -Type A -NoHostsFile
```

Kết quả giả định:

```text
Resolve-DnsName default:           10.20.30.10
Resolve-DnsName -NoHostsFile:      10.20.30.50
hosts file entry:                 10.20.30.10 api.internal.example
```

Ba bằng chứng nhất quán **ủng hộ** hosts override trong ngữ cảnh cmdlet. Nhưng vẫn cần xác minh IP mà ứng dụng đã dùng tại timestamp lỗi. Một browser dùng DoH hoặc proxy upstream resolver có thể có kết quả khác.

**Đặc biệt:** `-NoHostsFile` chỉ loại hosts file trong phép tra, không bảo đảm bỏ mọi DNS cache, NRPT, resolver policy hay luôn hỏi authoritative server. Muốn biết DNS server cụ thể trả gì thì phải thử riêng `-Server`.

### 6.1. Nếu hai lệnh trả cùng IP?

Điều đó không chứng minh hosts file trống. Có thể mapping bị comment, sai tên, chỉ có AAAA, hoặc entry hosts trùng với DNS hiện tại. Nếu hosts có nhiều dòng/alias trùng, hãy đọc file và đối chứng theo từng tên/family. Đừng khẳng định hosts không ảnh hưởng toàn bộ app chỉ từ hai kết quả A giống nhau.

### 6.2. Kiểm chứng chính xác tên

So `api.internal.example` với `api.internal.example.` (có dấu chấm cuối) và với tên rút gọn `api` nếu ứng dụng dùng tên đó. Các câu hỏi có thể đi qua suffix search khác nhau. Tên gần giống, ký tự Unicode/IDN hoặc hostname có dấu chấm thừa cũng cần được ghi nguyên văn; không sửa tên trong quá trình chụp bằng chứng.

## 7. Các tùy chọn của Resolve-DnsName không tương đương nhau

| Option | Câu hỏi mà phép thử hướng tới | Không được suy |
|---|---|---|
| `-DnsOnly` | Hạn chế các cơ chế fallback như LLMNR/NetBIOS, ưu tiên đường DNS theo ý nghĩa tham số | Tự động bỏ hosts/cache |
| `-NoHostsFile` | Không xét hosts file | Hỏi trực tiếp authoritative DNS |
| `-Server "10.20.0.53"` | Hỏi một DNS server chỉ định | Windows service/browser thật luôn dùng server đó |
| `-Type A` | Tra record IPv4 | Ứng dụng không dùng IPv6 |
| `-Type AAAA` | Tra record IPv6 | IPv4 không tồn tại |
| `-CacheOnly` | Quan sát dữ liệu cache theo cmdlet | DNS network answer hiện tại |
| `-TcpOnly` | Dùng TCP cho DNS query | UDP/53 cũng thành công |
| `-QuickTimeout` | Dùng thời gian chờ ngắn hơn | Mọi client thật có timeout tương tự |

Các lệnh kiểm tra từng giả định:

```powershell
Resolve-DnsName -Name "api.internal.example" -Type A -DnsOnly
Resolve-DnsName -Name "api.internal.example" -Type A -NoHostsFile
Resolve-DnsName -Name "api.internal.example" -Type A -Server "10.20.0.53"
Resolve-DnsName -Name "api.internal.example" -Type A -CacheOnly
```

Mỗi phép thử là một **đề bài khác nhau**. Khi ghép kết quả, cần ghi flags, IP family, timestamp, network profile và DNS server được hỏi. Một số flags/biến thể DNS được hỗ trợ khác nhau theo Windows/ip stack; kiểm tra help của phiên bản được phép truy cập nếu cmdlet trả lỗi parameter.

### 7.1. Hỏi trực tiếp DNS server với FQDN

```powershell
Resolve-DnsName -Name "api.internal.example." -Type A -Server "10.20.0.53" -DnsOnly -NoHostsFile
```

Dấu chấm cuối thể hiện FQDN tuyệt đối trong DNS và giúp giảm nhầm search suffix. Đây vẫn chỉ là **câu trả lời của server được chỉ định**, không phải bằng chứng về máy chủ DNS mà ứng dụng dùng theo NRPT/DoH/proxy.

### 7.2. Hai DNS servers khác nhau có thể đúng thiết kế

Giả sử DNS nội bộ trả A `10.20.30.50` nhưng DNS public trả NXDOMAIN. Với split-horizon zone, đây có thể là thiết kế. Một resolver qua VPN có thể có view khác resolver tại Wi-Fi. Không kết luận “server nào trả IP tôi thích là server đúng”; đối chiếu zone/record owner, client subnet, VPN và conditional forwarding.

## 8. DNS Client cache: trạng thái tại thời điểm thu

Windows DNS Client có thể cache positive responses và các trường hợp negative response. Ngoài ra trình duyệt/runtime còn có thể cache riêng hoặc tái sử dụng connection đã mở.

```powershell
# Xem cache DNS Client nếu cmdlet được hỗ trợ
Get-DnsClientCache

# Tương đương cơ bản qua tiện ích Windows
ipconfig /displaydns

# Thử xem tên có dữ liệu trong cache theo cmdlet
Resolve-DnsName -Name "api.internal.example" -Type A -CacheOnly
```

**Bẫy:**

- Cache entry không nhất thiết là response DNS mới qua mạng.
- TTL còn lại là snapshot, có thể hết hạn trước khi app tiếp tục.
- Browser cache không bắt buộc hiển thị trong Windows DNS Client cache.
- Không thấy entry không chứng minh ứng dụng chưa từng phân giải tên.
- Hosts file có thể ảnh hưởng local resolution/cache representation; cần đối chứng với file thực.
- Negative cache sau NXDOMAIN có thể giữ lỗi trong một khoảng dù zone owner đã tạo record mới.

### 8.1. Cache cũ hay hosts mapping cũ?

Ví dụ:

```text
DNS server current A:    10.20.30.50
Client default A:        10.20.30.10
Client cache:            10.20.30.10
Hosts file:              10.20.30.10 api.internal.example
App remote endpoint:     10.20.30.10
```

Có nhiều nguồn khả dĩ, không được chỉ vì cache chứa IP cũ mà kết luận “chỉ cache gây lỗi” khi hosts file cũng trỏ IP cũ. Phép `-NoHostsFile` và việc đọc hosts file giúp phân biệt nguồn; app remote address giúp xác nhận kết quả nào được sử dụng.

### 8.2. Không xóa cache làm bước đầu

`ipconfig /flushdns` và `Clear-DnsClientCache` **thay đổi trạng thái**, có thể xóa mất bằng chứng hoặc ảnh hưởng nhiều ứng dụng trên host. Không chạy theo thói quen “DNS lỗi thì flush”. Chỉ làm khi owner cho phép, đã ghi trạng thái trước sửa, biết tác động và có phương án xác minh sau.

Nếu thật sự cần chứng minh cache là nguyên nhân, có thể dùng so output/TTL/time, hỏi server chỉ định và xác định remote IP thực trước khi thực hiện remediation có kiểm soát.

## 9. DNS servers được cấu hình trên nhiều adapters

Một laptop có thể có Ethernet, Wi-Fi, VPN, vEthernet/Hyper-V và IPv6 interface khác nhau. Mỗi adapter có thể có DNS servers riêng.

```powershell
# Liệt kê DNS servers của tất cả adapters
Get-DnsClientServerAddress

# Theo IP family
Get-DnsClientServerAddress -AddressFamily IPv4
Get-DnsClientServerAddress -AddressFamily IPv6

# Xem interface, địa chỉ IP, gateway
Get-NetIPConfiguration

# DNS client settings theo interface
Get-DnsClient
```

Output giả định:

```text
InterfaceAlias  AddressFamily  ServerAddresses
--------------  -------------  ---------------
Wi-Fi           IPv4           {192.0.2.53}
VPN Corp        IPv4           {10.20.0.53, 10.20.0.54}
Ethernet        IPv6           {2001:db8:20::53}
```

Đừng kết luận Windows luôn gửi mọi DNS query tới DNS server đầu của adapter có default route. Name Resolution Policy Table (NRPT), connection-specific suffix, interface state và VPN split DNS có thể ảnh hưởng việc chọn resolver theo **tên**.

### 9.1. Lệnh chỉ đọc bổ sung

```powershell
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

Route cho IP của **DNS resolver** phải tồn tại, nhưng route hợp lệ không chứng minh UDP/TCP 53 không bị chặn. Nếu packet capture không thấy query, còn có thể do cache, browser DoH, proxy hoặc đặt sai interface.

### 9.2. Vì sao test trên máy admin khác máy lỗi không đủ?

Máy admin có DNS/GPO/NRPT/VPN state khác, DNS cache khác và client subnet khác. Split DNS còn có thể dựa trên source. Cần chạy phép thử trên **client đang gặp lỗi** hoặc trong môi trường có đúng profile, sau đó so máy không lỗi như đối chứng, chứ không áp kết luận ngược.

## 10. Suffix search, NRPT và VPN split DNS

Windows có các thiết lập tên miền như primary DNS suffix, connection-specific suffix và search suffix list. Tên rút gọn có thể được mở rộng theo cấu hình.

```powershell
# Cài đặt DNS client toàn máy, gồm suffix list khi có
Get-DnsClientGlobalSetting

# Per-interface settings/suffix
Get-DnsClient

# Chính sách NRPT nếu được OS hỗ trợ
Get-DnsClientNrptPolicy
```

Ví dụ:

```text
Input in app:       api
Possible expansion: api.corp.internal.example
VPN DNS server:     10.20.0.53
Outside-VPN DNS:    192.0.2.53
```

Nếu ứng dụng gửi `api` còn operator tra `api.internal.example`, hai người đang kiểm tra **hai tên khác nhau**. Cần ghi tên nguyên văn từ app configuration/log.

### 10.1. Câu hỏi cần trả lời về NRPT

- Namespace nào được áp policy, ví dụ `.internal.example`?
- DNS server nào áp cho namespace đó?
- NRPT có đang hiệu lực theo VPN/device policy?
- Tên được hỏi là absolute FQDN hay đã qua suffix expansion?
- Browser/ứng dụng có thực đi theo Windows resolver policy không?
- Có DNS cache từ trước VPN hay không?

**Không tự xóa NRPT hoặc vô hiệu VPN** chỉ để so kết quả; có thể chính sách đang bảo vệ hệ thống.

### 10.2. So tên rút gọn và FQDN có dấu chấm cuối

```powershell
Resolve-DnsName -Name "api" -Type A
Resolve-DnsName -Name "api.internal.example" -Type A
Resolve-DnsName -Name "api.internal.example." -Type A
```

Dấu chấm cuối biểu thị DNS absolute name. Nếu kết quả khác, điều tra suffix/policy/caching, không kết luận DNS server “random”. Các ứng dụng có thể không chấp nhận tên absolute với dấu chấm cuối trong TLS/HTTP theo cách giống nhau; đây là phép thử DNS, không phải hướng dẫn đổi production URL.

## 11. DNS-over-HTTPS, trình duyệt và resolver riêng

Windows, trình duyệt hoặc app có thể dùng DoH qua HTTPS/443. Khi đó:

- Packet capture chỉ lọc UDP/53 có thể **không thấy query** mặc dù app vẫn resolve được.
- PowerShell `Resolve-DnsName` và browser có thể khác resolver/cache.
- Client có thể giữ connection IP cũ ngay cả khi DNS server đổi record.
- Một browser dùng DNS protection policy riêng, tắt DoH để “test” có thể vi phạm security baseline.
- Một DNS answer tốt từ Windows Client không chứng minh browser đã dùng nó.

Nên thu: app/version, DoH setting nếu được phép quan sát, Windows resolver output, browser/app logs theo request, proxy status và actual remote IP. Đừng dùng “không thấy DNS UDP 53” làm bằng chứng ứng dụng không phân giải tên.

## 12. So với nslookup

`nslookup` thường là công cụ gửi truy vấn DNS tới resolver, không đại diện đầy đủ cho hosts file và các lớp cache/policy của mọi ứng dụng.

```powershell
# DNS query theo server mặc định của nslookup
nslookup api.internal.example

# Hỏi server xác định
nslookup api.internal.example 10.20.0.53

# So với Windows cmdlet path
Resolve-DnsName -Name "api.internal.example" -Type A
```

Ví dụ `nslookup` trả `10.20.30.50` còn `Resolve-DnsName` trả `10.20.30.10`:

1. Đọc hosts file đúng path, kiểm tra comments/aliases.
2. So `-NoHostsFile`.
3. Xem DNS Client cache và timestamps.
4. Kiểm tra adapter DNS servers/NRPT/VPN.
5. Xác minh IP ứng dụng thực dùng.

**Không có một lệnh nào mô phỏng hoàn hảo** browser, service, proxy và toàn bộ đường mạng.

## 13. Các kiểu kết quả lỗi DNS

| Kết quả | Diễn giải gợi ý | Phép thử phân biệt |
|---|---|---|
| NXDOMAIN | Server/view báo tên không tồn tại | Tên/suffix, zone, negative cache |
| NOERROR nhưng không có A | Tên có thể tồn tại nhưng thiếu A (NODATA) | AAAA/CNAME, record type |
| SERVFAIL | Server không hoàn thành xử lý query | Upstream DNS, DNSSEC validation, server logs |
| REFUSED | Server từ chối theo policy | DNS server ACL/view/source client |
| Timeout | Không nhận câu trả lời đúng hạn | Reachability, UDP/TCP 53, VPN/ACL |
| A sai kỳ vọng | Hosts/cache/split DNS/rollout | Default vs -NoHostsFile vs -Server |
| Chỉ AAAA | IPv6 có thể được ưu tiên | ip family, v6 route/service |
| Nhiều A/AAAA | DNS balancing/multihoming | IP thật app chọn, backend health |
| Trả CNAME không có đích | Alias chain chưa có record phù hợp | DNS owner/zone |
| DNS OK, TCP fail | Lỗi sau phân giải | Route, proxy, firewall, listener |
| DNS OK, TLS fail | SNI/CA/cert/endpoint | TLS logs/certificate SAN |
| DNS OK, HTTP 403 | Authorization/allowlist | App/gateway request ID |

### 13.1. NXDOMAIN khác NOERROR/NODATA

- NXDOMAIN nghĩa là tên được báo **không tồn tại** trong ngữ cảnh DNS server/zone/view đã hỏi.
- NOERROR/NODATA nghĩa là tên có thể tồn tại nhưng không có record của **type đang hỏi**. Ví dụ không có A nhưng có AAAA.

Đừng nói DNS hoàn toàn down vì `-Type A` không trả Answer. Luôn ghi record type, server, response code và thời gian.

### 13.2. Lỗi ở PowerShell không phải lúc nào in thành một bảng

`Resolve-DnsName` có thể ghi error record với category/message; wording phụ thuộc Windows version, network policy và response. Khi lập biên bản, ghi câu lệnh đầy đủ, thời gian, server và error class/message đã làm sạch, tránh chỉ sao chép dòng ngắn kiểu “DNS name does not exist”.

## 14. DNS chạy qua UDP, TCP hoặc transport khác

DNS truyền thống thường dùng UDP/53, có thể dùng TCP/53 khi cần. Một số hệ thống sử dụng DoT/TCP853, DoH/HTTPS443, DoQ/UDP853. Vì vậy:

- `ping DNS_SERVER` chỉ thử ICMP, không kiểm chứng DNS service.
- `Test-NetConnection -Port 53` kiểm tra TCP/53, không kiểm tra UDP/53.
- `Resolve-DnsName -Server` hỏi nội dung DNS server ở protocol mà cmdlet dùng.
- `-TcpOnly` giúp đối chứng DNS TCP, **không** kiểm tra DNS UDP.
- Nếu server response lớn/EDNS0/truncation, giao thức và đường reply có thể ảnh hưởng.

```powershell
Resolve-DnsName -Name "api.internal.example" -Type A -Server "10.20.0.53"

# Đối chứng dùng TCP DNS (trong scope được phép)
Resolve-DnsName -Name "api.internal.example" -Type A -Server "10.20.0.53" -TcpOnly
```

Nếu UDP và TCP DNS khác nhau, điều tra firewall/transport server/EDNS0/fragmentation/policy; **không mở UDP/TCP 53 rộng** chỉ vì một test fail khi có ACL theo nguồn.

## 15. Từ DNS tới TCP: Test-NetConnection

DNS trả IP chưa chứng minh IP đó phục vụ port mà ứng dụng cần. Khi có quyền kiểm thử, dùng:

```powershell
Resolve-DnsName -Name "api.internal.example" -Type A

Test-NetConnection -ComputerName "api.internal.example" -Port 443 -InformationLevel Detailed
```

Output giả định:

```text
ComputerName       : api.internal.example
RemoteAddress      : 10.20.30.10
RemotePort         : 443
InterfaceAlias     : VPN Corp
SourceAddress      : 10.20.4.18
TcpTestSucceeded   : False
```

Các trường có thể thay đổi theo hệ điều hành/đường đi. Nếu `Resolve-DnsName` cho `10.20.30.50` nhưng `Test-NetConnection` sử dụng `10.20.30.10`, trước hết phải xem hosts/cache/NRPT/app resolution và timestamp của hai lệnh.

### 15.1. Test trực tiếp IP để tách phần phân giải tên

```powershell
# TCP tới đúng IP được DNS owner cho phép kiểm thử
Test-NetConnection -ComputerName "10.20.30.50" -Port 443
```

Nếu test IP trực tiếp PASS còn test hostname FAIL, cần kiểm tra name resolution và cách chọn địa chỉ. Tuy nhiên `Test-NetConnection` chỉ thử TCP; **không kiểm chứng TLS SNI/certificate hoặc HTTP Host**. Một IP có listener không đồng nghĩa HTTPS với hostname thành công.

### 15.2. TCP fail sau khi IP đã đúng

Khả năng:

- Route/default gateway/VPN không đúng.
- Firewall/egress policy hoặc DNS-based allowlist.
- IP backend không listen TCP/443.
- Server không có đường trả lời tới source.
- NAT/source public khác allowlist.
- Proxy là đường bắt buộc, direct TCP tới origin bị cấm theo thiết kế.
- IPv6 route/ICMPv6 PMTU hoặc firewall khác IPv4.

Không thay hosts file để chữa một lỗi nằm **sau khi DNS đã trả đúng IP**.

## 16. Xác nhận socket/IP thực của ứng dụng

Đối với một TCP connection đang sống, PowerShell có thể quan sát:

```powershell
# Xem các kết nối TCP tới port đích được điều tra
Get-NetTCPConnection -RemotePort 443 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Xem thông tin process theo PID có sẵn từ kết quả trên khi được phép
Get-Process -Id 12345
```

Thay PID ví dụ bằng PID thật khi đã được cấp quyền. Không đăng nguyên command line/token/process environment lên ticket.

**Giới hạn quan sát:**

- Connection có thể mở/đóng nhanh hơn lúc chạy lệnh.
- Browser/HTTP2 dùng connection pool; request mới có thể không tạo socket mới.
- Ứng dụng qua proxy có remote address là **proxy IP**, không phải origin.
- IPv4/IPv6, QUIC UDP/443 và TLS/HTTP3 không được đại diện bởi bảng TCP/443.
- App có thể dùng process riêng để kết nối; phải ghép PID với request ID hoặc log.
- IP trong socket có thể chưa phải public source sau SNAT.

Vì vậy socket evidence cần được ghép với timestamp, app/proxy logs và network route.

## 17. TLS và HTTP: tách lỗi danh tính khỏi lỗi phân giải tên

Khi hostname đã cho IP và TCP kết nối, TLS dùng hostname/SNI để xác định virtual host và xác minh certificate SAN/chain. Hosts trỏ đúng một server có thể vẫn làm TLS **hostname mismatch** nếu server/vhost đó không được cấu hình cho tên ban đầu.

Trên Windows PowerShell 5.1, `curl` có thể là alias cho `Invoke-WebRequest`. Dùng `curl.exe` khi cần cờ theo executable curl:

```powershell
# HTTP HEAD precheck trên endpoint được phép, giữ kiểm tra TLS mặc định
curl.exe --verbose --connect-timeout 5 --max-time 15 --head "https://api.internal.example/health"
```

Quan sát:

- IP remote hoặc proxy được sử dụng theo verbose output và build curl.
- TLS handshake/SNI, certificate trust và ALPN khi được hiển thị.
- HTTP status từ gateway/origin.
- Exit code, timeout, proxy CONNECT hoặc redirect.
- Nếu bị redirect sang hostname khác, cần phân giải tên của hostname mới.

**Không dùng `curl.exe -k`/`--insecure` để tạo kết quả PASS.** TLS certificate lỗi có thể do chọn sai IP/backend, SNI/virtual host, CA hoặc mTLS; bước tiếp là log và kiểm chứng bảo mật, không bỏ kiểm tra.

### 17.1. Kiểm tra IP cụ thể mà vẫn giữ hostname TLS

Trong **đường direct được phép**, có thể kiểm tra một backend/edge cụ thể:

```powershell
curl.exe --resolve "api.internal.example:443:10.20.30.50" --head --connect-timeout 5 --max-time 15 "https://api.internal.example/health"
```

Ý nghĩa:

- URL vẫn dùng hostname cho Host/SNI và validation.
- Curl tạo mapping tạm **bên trong công cụ**, không ghi hosts file.
- Nếu proxy được sử dụng, proxy có thể tự resolve origin; `--resolve` ở client không bảo đảm proxy chọn backend đó.
- Lệnh HEAD không kiểm chứng tải body lớn hoặc nghiệp vụ.
- Nếu IP chỉ định thành công mà mặc định fail, vẫn phải xem hosts/cache/DNS policy, load balancing và proxy trước khi chốt.

Không ép đường direct trái chính sách bảo mật, không dùng tham số ghi đè IP để bypass CDN/allowlist khi không có quyền.

### 17.2. HTTP status không đồng nghĩa DNS failure

| Kết quả HTTP/TLS | Tầng cần điều tra trước |
|---|---|
| TLS hostname mismatch | SNI/cert SAN/đích được chọn |
| TLS unknown CA | Trust chain/proxy inspection |
| HTTP 301/302 | Redirect target DNS và URL |
| HTTP 401 | Authn của app |
| HTTP 403 | Authz/remote IP allowlist/WAF |
| HTTP 407 | Proxy authentication |
| HTTP 502/504 | Proxy upstream routing/TLS/timeouts |
| HTTP 200 nhưng body thiếu | Transfer/content integrity/app |
| Không TCP connect | Route/firewall/backend/đường về |
| Could not resolve host | Resolution của client/app hoặc proxy tùy output |

DNS sai có thể **gián tiếp** dẫn tới TLS/HTTP error (đến nhầm backend), nhưng mỗi tầng cần bằng chứng của nó.

## 18. Đường proxy và phép tra cứu tên origin

Sơ đồ:

```text
Windows client
  |
  | TCP/TLS to proxy.internal.example:8080
  v
Forward proxy
  |
  | proxy-side DNS for api.internal.example
  | TCP/TLS to origin 10.20.30.50:443
  v
Origin service
```

Nếu app được cấu hình dùng proxy, `Resolve-DnsName api.internal.example` trên **client** không nhất thiết là phép tra DNS mà **proxy** sử dụng. Cần ghi:

1. App có cấu hình proxy không? Proxy áp theo system, WinHTTP, browser hoặc environment?
2. Client có phân giải tên **proxy** thành công không?
3. Proxy có nhận CONNECT/HTTP request không?
4. Proxy upstream DNS trả origin IP nào?
5. Proxy có dùng cache, zone hoặc NAT khác không?
6. HTTP 403/407/502 do proxy trả hay origin trả?

Một số lệnh đọc-only phục vụ định hướng:

```powershell
# Windows WinHTTP proxy settings; không thay đổi
netsh winhttp show proxy

# DNS của proxy hostname nếu biết
Resolve-DnsName -Name "proxy.internal.example" -Type A

# TCP tới proxy nếu được phép
Test-NetConnection -ComputerName "proxy.internal.example" -Port 8080
```

**WinHTTP proxy settings không nhất thiết bằng browser proxy/PAC/WPAD.** Một ứng dụng có thể dùng WinINET, WinHTTP, env vars hoặc proxy riêng. Không kết luận “không có proxy” chỉ vì `netsh winhttp show proxy` báo Direct.

## 19. IPv4 và IPv6: một hostname, hai đường mạng

Windows có thể phân giải cả A/AAAA:

```powershell
Resolve-DnsName -Name "api.internal.example" -Type A
Resolve-DnsName -Name "api.internal.example" -Type AAAA

Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

Trường hợp giả định:

```text
A record     : 10.20.30.50
AAAA record  : 2001:db8:20::50
IPv4 TCP/443 : PASS
IPv6 TCP/443 : FAIL (missing route or policy)
```

Một browser có thể thử IPv6 trước hoặc song song rồi fallback theo logic riêng. Nếu DNS A đúng mà user vẫn timeout, không bỏ qua AAAA và IPv6 path.

**Không xóa AAAA hoặc tắt IPv6 toàn hệ thống theo phỏng đoán.** Xác minh IP app dùng, policy/route IPv6, server listener và ICMPv6 Packet Too Big nếu có MTU symptom. Có thể dùng `curl.exe -4` hoặc `curl.exe -6` làm đối chứng khi qua đúng đường được phép; nếu đi forward proxy, các cờ family có thể chỉ áp cho chặng client→proxy.

## 20. Khi nào DNS search suffix gây nhầm?

Một ứng dụng gọi `https://api/`, trong khi operator tra `api.internal.example`. Tùy DNS suffix list và connection-specific suffix, Windows có thể mở rộng tên ngắn, ví dụ:

```text
Input:          api
Search suffix:  corp.internal.example
Expanded name:  api.corp.internal.example
```

Một suffix khác do VPN áp có thể khiến cùng tên `api` trỏ sang service khác. Cách điều tra:

- Xác nhận tên thực trong app configuration (không tự viết lại).
- Xem `Get-DnsClientGlobalSetting` và `Get-DnsClient`.
- So câu hỏi `api`, FQDN có dấu chấm và FQDN có dấu chấm cuối.
- Kiểm tra NRPT/adapter DNS server của namespace đó.
- Xác minh IP thực mà app chọn.

Không đổi production URL sang FQDN khác khi chứng thư TLS chỉ có SAN cho hostname ban đầu, trừ khi owner đánh giá đầy đủ.

## 21. Cửa sổ thời gian và TTL: dữ liệu sau lỗi có thể khác lúc lỗi

DNS record có thể chuyển từ IP cũ sang IP mới lúc 10:15; sự cố xảy ra 10:12. Lúc 10:20 operator hỏi server và thấy IP mới, rồi bảo “DNS đã đúng từ đầu”. Câu đó **không có cơ sở**.

Cần ghép:

- Lúc request lỗi và IP socket dùng lúc đó.
- Thời điểm owner đổi DNS record/zone.
- TTL trước/sau thay đổi, negative caching.
- TTL còn lại trong Windows DNS Client cache khi chụp.
- Browser cache và HTTP connection reuse.
- Cấu hình DNS server/NRPT/VPN ở thời điểm lỗi, không chỉ lúc test.

Một lần query sau sửa chỉ chứng minh trạng thái hiện tại. Nếu thiếu logs trước đó, ghi rõ **không đủ evidence lịch sử**.

## 22. An toàn và quyền truy cập hosts/DNS logs

Hosts file có thể lộ hostnames nội bộ; DNS cache cũng có thể chứa tenant IDs, service names hoặc các domain nhạy cảm. Log browser/proxy có URL, headers và identity.

Quy tắc thực hành:

1. Chỉ đọc các file/cấu hình cần thiết; không copy toàn bộ hosts/cache lên kênh công khai.
2. Khi cần chia sẻ, chọn dòng liên quan, giữ timestamp và context; làm sạch secrets.
3. Không chỉnh hosts dưới quyền admin nếu chưa có change ticket/rollback.
4. Không dùng entry hosts để bypass WAF/proxy/VPN bắt buộc.
5. Không xóa cache như bước đầu, vì làm mất một phần bằng chứng.
6. Không vô hiệu TLS certificate verification để chứng minh DNS “hết lỗi”.
7. Không thử một IP production backend chưa được owner cấp quyền.
8. Khi phát hiện hosts mapping đáng ngờ, phối hợp endpoint/security team; đừng tự gán là malware khi chưa xác minh change history.

## 23. Quy trình chẩn đoán 12 bước

### Bước 1 — Đặt câu hỏi đủ cụ thể

Ghi chính xác hostname, URL/port, lỗi, client, ứng dụng, VPN, thời điểm và một request ID. Phân vùng chỉ một máy hay cả subnet/region.

### Bước 2 — Xác định đường phân giải ứng dụng dùng

Windows resolver, browser DoH, app cache hay forward proxy? Nếu qua proxy, local hostname cần resolve có thể là proxy.

### Bước 3 — Tra A/AAAA và xem aliases

Dùng `Resolve-DnsName`, ghi record type, TTL, IP, CNAME chain và timestamp. Đừng nhầm nhiều A/AAAA là một IP cố định.

### Bước 4 — Đọc hosts file thật

Dùng `$env:SystemRoot` với path chuẩn, đọc mapping đúng tên/family, bao gồm aliases và comments. Không sửa.

### Bước 5 — So kết quả có và không dùng hosts

Dùng `-NoHostsFile` để phân biệt vai trò mapping. Nếu khác, chưa dừng; đối chiếu cache/server/app IP.

### Bước 6 — Chụp DNS cache

`Get-DnsClientCache` và khi cần `ipconfig /displaydns`. Ghi TTL/negative cache, không flush.

### Bước 7 — Xem DNS client per-adapter và policy

`Get-DnsClientServerAddress`, `Get-DnsClientGlobalSetting`, `Get-DnsClientNrptPolicy`, VPN state. Ghi server nào hợp lệ cho zone.

### Bước 8 — Hỏi DNS server cụ thể nếu có quyền

`Resolve-DnsName -Server ... -DnsOnly -NoHostsFile` để so server view, không nhầm đây là default app path.

### Bước 9 — Xác minh endpoint IP thật

Dùng `Get-NetTCPConnection`, `Test-NetConnection` và logs; với HTTP3/QUIC hoặc app cache/proxy, dùng bằng chứng tương ứng.

### Bước 10 — Tách DNS khỏi TCP/TLS/HTTP

Nếu IP sai, điều tra hosts/cache/zone/NRPT. Nếu IP đúng mà TCP timeout, xem route/firewall. Nếu TLS/HTTP lỗi, xem SNI/CA/auth/proxy.

### Bước 11 — Ghi giả thuyết và phép thử phản chứng

Ví dụ: “Nếu hosts override, default cmdlet và -NoHostsFile khác nhau; hosts file có mapping.” Không chốt nguyên nhân chỉ bằng một kết quả trùng kỳ vọng.

### Bước 12 — Báo cáo, quyết định thay đổi và hậu kiểm

Ghi bằng chứng, owner, hạn chế chưa kiểm tra. Nếu change được phê duyệt, đo lại DNS **và** endpoint TCP/TLS/HTTP; xác minh nhiều client/adapter/VPN khi phạm vi liên quan.

## 24. Ma trận đối chứng theo tầng

| Giả thuyết | Dự đoán | Lệnh đọc-only / dữ liệu |
|---|---|---|
| Hosts override DNS server | Mặc định khác -NoHostsFile, hosts có mapping | Resolve-DnsName hai cách, Get-Content hosts |
| Cache cũ | Cache khác current DNS server, app dùng IP cũ | Get-DnsClientCache, -Server, socket log |
| DNS server nội bộ sai | Các client cùng view được trả record sai | -Server, zone owner/replication |
| VPN split DNS | VPN on/off có NRPT/servers khác | Get-DnsClientNrptPolicy, servers, VPN status |
| Search suffix khác | Tên ngắn và FQDN ra khác | Get-DnsClientGlobalSetting, 3 cách resolve |
| Browser DoH riêng | Browser IP khác Windows cmdlet | Browser policy/log, remote IP |
| Proxy-side DNS | Client socket tới proxy, upstream IP do proxy chọn | WinHTTP/browser proxy config, proxy logs |
| AAAA route fail | A TCP PASS, AAAA TCP FAIL | Resolve A/AAAA, v4/v6 route/trace |
| Wrong backend TLS | IP kết nối được nhưng cert SAN mismatch | Curl TLS diagnostics và origin logs |
| Remote policy deny | DNS/TCP/TLS OK nhưng HTTP 403 | App/gateway logs, source public IP |
| DNS UDP issue | TCP-only DNS PASS, normal DNS FAIL ở cùng server | -TcpOnly, DNS packet/counters |
| DNS name not found | NXDOMAIN từ đúng view/server | -Server, suffix, DNS zone owner |

## 25. Ca thực hành A — nslookup đúng nhưng hosts file cũ

**Bối cảnh:** Máy Windows lỗi HTTPS, còn DNS server trả A `10.20.30.50`. Một đồng nghiệp nghĩ DNS đã được loại trừ.

```text
nslookup api.internal.example 10.20.0.53
  Address: 10.20.30.50

Resolve-DnsName -Name api.internal.example -Type A
  Address: 10.20.30.10

hosts:
  10.20.30.10 api.internal.example
```

**Giả thuyết:** Hosts mapping cũ ảnh hưởng Windows resolver.

**Phép thử quyết định:** Đọc file hosts chuẩn, so `Resolve-DnsName -NoHostsFile`, kiểm tra IP socket của app và thời gian. Nếu app thật kết nối `10.20.30.10` và mapping hợp lệ, giả thuyết rất mạnh. Cần owner xét sửa mapping có change control và xác minh TCP/TLS/HTTP sau đó.

**Bẫy:** Không gọi `nslookup` là bằng chứng “mọi ứng dụng đều chọn 10.20.30.50”.

## 26. Ca thực hành B — tên xuất hiện trong comment, không phải mapping

**Dữ liệu:**

```text
# Decommissioned: 10.20.30.10 api.internal.example
10.20.30.50 api-new.internal.example
```

`Select-String -Pattern "api.internal.example"` tìm được comment, nhưng `Resolve-DnsName` mặc định và `-NoHostsFile` cùng trả `10.20.30.50` qua DNS.

**Kết luận:** Không có bằng chứng hosts mapping cho tên đó đang active chỉ vì chuỗi được tìm thấy. Phải phân tích comment và cú pháp, không xóa dòng comment như “sửa lỗi” nếu root cause nằm nơi khác.

## 27. Ca thực hành C — nhân viên sửa hosts.txt, hosts thật không đổi

Người dùng nói đã “sửa hosts”, nhưng path được lưu là `C:\Windows\System32\drivers\etc\hosts.txt`; file `hosts` không đuôi vẫn giữ entry cũ. Windows Explorer đang ẩn phần mở rộng.

**Phép thử:** Đọc đúng file qua `$env:SystemRoot` và `Get-Content -LiteralPath`, không đọc filename người dùng gửi một cách vô điều kiện. So với kết quả cmdlet. Nếu cần remediation, owner phải chỉnh đúng file theo quy trình; bài không yêu cầu tạo/thay file.

**Bài học:** Tên file nhìn giống không có nghĩa OS đang đọc file đó.

## 28. Ca thực hành D — negative cache giữ NXDOMAIN sau khi tạo record

**Bối cảnh:** 10:00 hostname chưa tồn tại; Windows client nhận NXDOMAIN. 10:02 DNS owner tạo A record; server được hỏi trực tiếp đã trả `10.20.30.50`, nhưng ứng dụng Windows vẫn báo name not found.

**Giả thuyết:** Negative DNS cache hoặc application cache vẫn còn hiệu lực.

**Phép thử:** Ghi thời điểm và cache entry, hỏi DNS server cụ thể, kiểm tra hosts/suffix, so DNS logs và IP app. Đừng flush cache trước khi ghi bằng chứng. Nếu request sau thời hạn TTL/policy đã dùng tên đúng thì bằng chứng ủng hộ cache; có thể còn browser resolver riêng.

**Kết luận:** Server DNS hiện đúng **không bảo đảm** mọi client hết lỗi ngay lập tức.

## 29. Ca thực hành E — chỉ khi bật VPN mới resolve được tên nội bộ

```text
Outside VPN, Wi-Fi DNS: NXDOMAIN
VPN connected, corp DNS: A 10.20.30.50
NRPT namespace: .internal.example -> corp resolver
```

**Phân tích:** Split DNS theo VPN có thể là thiết kế. Nếu app vẫn không resolve khi VPN on, kiểm tra VPN DNS servers, NRPT rule, suffix/route tới resolver và cache. Một phép thử hỏi DNS public rồi báo NXDOMAIN **không kết luận** DNS nội bộ sai.

**An toàn:** Không sửa Windows DNS sang một public resolver hoặc tắt VPN để “đơn giản hóa” trong môi trường yêu cầu VPN.

## 30. Ca thực hành F — Windows cmdlet đúng, browser DoH khác

PowerShell `Resolve-DnsName` trả private A `10.20.30.50`, nhưng browser dùng resolver DoH riêng và nhận một IP public hoặc NXDOMAIN. Browser có thể vào backend khác hoặc fail, còn một ứng dụng dùng Windows resolver vẫn hoạt động.

**Phép thử:** Ghi chính sách DoH/browser, bản ghi thực của browser và remote address, Windows NRPT/VPN profile. Chỉ khi biết browser dùng resolver nào mới so câu trả lời tương ứng.

**Kết luận:** Không sửa hosts file để che việc browser không tuân resolver policy theo thiết kế. Chủ endpoint/browser/network cần xác định cấu hình hợp lệ.

## 31. Ca thực hành G — A đúng, AAAA trỏ tới đường IPv6 lỗi

```text
Resolve-DnsName -Type A:    10.20.30.50
Resolve-DnsName -Type AAAA: 2001:db8:20::50
IPv4 TCP 443: PASS
IPv6 TCP 443: FAIL
```

**Phân tích:** Nếu app thử IPv6, đường route/ACL/PMTU/IPv6 listener có thể gây delay hoặc timeout. Không nói “DNS bình thường nên chắc chắn firewall IPv4 lỗi” từ A record. Xem IP app chọn, IPv6 route/source, TCP thử riêng và server listener.

**Không nên:** xóa AAAA hoặc tắt IPv6 đại trà chỉ để cho một test PASS.

## 32. Ca thực hành H — tên rút gọn không tương đương FQDN

Ứng dụng gọi `https://api/`, máy lỗi có suffix `lab.internal.example` còn máy khỏe dùng `corp.internal.example`.

```text
api.lab.internal.example  -> 10.10.10.20
api.corp.internal.example -> 10.20.30.50
```

**Phân tích:** Operator chạy `Resolve-DnsName api.corp.internal.example` rồi kết luận ứng dụng chọn đúng IP, nhưng app thực hỏi tên `api`. So `Resolve-DnsName api`, global/interface suffix, NRPT và IP socket.

**Bài học:** Không thay tên thực trong câu hỏi điều tra bằng tên bạn nghĩ ứng dụng đang hỏi.

## 33. Ca thực hành I — forward proxy dùng DNS riêng

**Bối cảnh:** Browser hoặc service dùng forward proxy bắt buộc. Windows client hỏi DNS origin được A `10.20.30.50`, nhưng proxy upstream resolver chọn backend `10.20.30.51` và trả HTTP 502.

**Phân tích:** Local app kết nối **proxy**, không trực tiếp tới origin. Local `Resolve-DnsName api.internal.example` có thể không tham gia request origin. Cần proxy access/upstream logs và DNS server của proxy, phân biệt chặng client→proxy và proxy→origin.

**Bẫy:** Đổi hosts trên Windows client chưa chắc ảnh hưởng proxy-side DNS; bypass proxy có thể trái policy.

## 34. Ca thực hành J — nslookup và Resolve-DnsName khác do cache

```text
Current DNS server answer: 10.20.30.50
Windows DNS Client cache:  10.20.30.10
Resolve-DnsName default:   10.20.30.10
hosts file:                no active entry for this name
```

**Phép thử:** Đối chiếu cache TTL và thời điểm DNS rollout; hỏi server chỉ định, quan sát app remote IP. Một dấu hiệu cache cũ không có nghĩa mọi browser/ứng dụng dùng cùng cache. Không chạy `Clear-DnsClientCache` khi chưa ghi chứng cứ và được cho phép.

## 35. Ca thực hành K — DNS UDP timeout, DNS TCP trả lời

Query bình thường tới DNS resolver có thể timeout nhưng `Resolve-DnsName -TcpOnly -Server 10.20.0.53` trả record A, trong khi ICMP ping resolver thành công.

**Giả thuyết cạnh tranh:** UDP/53 bị policy drop, EDNS0/response truncation, DNS daemon không xử lý UDP đúng, route/NAT ở chiều reply hoặc packet loss.

**Phép thử:** Ghi server/source, timeout và DNS query ID; dùng packet capture có phạm vi, log resolver và firewall counters, không suy từ TCP PASS rằng UDP DNS cũng tốt. Trường hợp có DNS-over-HTTPS/DoT phải kiểm tra transport khác.

## 36. Ca thực hành L — CNAME trỏ sang backend cũ

Tên `api.internal.example` có CNAME tới `api-v1.internal.example` thay vì target v2 được owner mong đợi. Lệnh hỏi A có thể trả IP của target v1; kỹ thuật viên chỉ thấy IP và bỏ qua chain.

**Phép thử:** Hỏi `-Type CNAME`, `-Type A`, target A/AAAA ở server có thẩm quyền/view phù hợp, đối chiếu zone/rollout logs. Không ghi CNAME trong hosts file vì hosts chỉ ánh xạ trực tiếp tên tới IP; phải sửa alias ở DNS zone qua owner.

## 37. Ca thực hành M — nhiều A, chỉ một backend lỗi

```text
api.internal.example:
  A 10.20.30.50
  A 10.20.30.51
Client to 10.20.30.50: PASS
Client to 10.20.30.51: TCP 443 timeout
```

**Phân tích:** DNS có thể hoạt động đúng, nhưng một backend/network path không khỏe. Khi lỗi ngẫu nhiên, cần IP thực mỗi request, log LB/CDN/health checks, TCP path và certificate/SNI. Một lần `Resolve-DnsName` trả cả hai IP **không xác định** địa chỉ nào được app chọn.

**An toàn:** Nếu test IP cụ thể bằng `curl.exe --resolve`, giữ hostname/SNI/TLS verification, chỉ trên đường được phép.

## 38. Ca thực hành N — TLS certificate mismatch sau hosts override

Hosts trỏ `api.internal.example` đến IP của một dev server. TCP/443 PASS nhưng TLS certificate chỉ có SAN `dev.internal.example`, nên HTTPS fail.

**Kết luận đúng:** Name mapping có thể làm client đến sai endpoint; TLS đang chặn danh tính không khớp theo cơ chế bảo vệ. Không dùng `curl -k` để gọi đó là đã sửa xong. Cần owner xác nhận mapping/virtual host/certificate và thay đổi theo quy trình.

## 39. Ca thực hành O — WinHTTP báo direct nhưng browser dùng PAC

Lệnh `netsh winhttp show proxy` báo Direct, nhưng browser lấy proxy settings từ PAC/WPAD của hệ thống hoặc managed browser profile; mọi HTTPS request tới origin thực sự qua proxy.

**Phân tích:** WinHTTP không đại diện mọi HTTP stacks. Phải kiểm tra proxy configuration của **ứng dụng đang lỗi**, quan sát remote IP socket và proxy access log. Không kết luận “không proxy” chỉ từ WinHTTP output.

## 40. Ca thực hành P — hosts chứa 127.0.0.1 cho hostname không mong đợi

Một phần mềm hoặc thay đổi không rõ owner đã thêm:

```text
127.0.0.1 api.internal.example
```

Windows resolver trong một số ngữ cảnh trả loopback, khiến ứng dụng kết nối vào localhost thay vì server.

**Phép thử:** Đọc hosts file chuẩn, đối chứng `-NoHostsFile`, xác minh local socket IP, kiểm tra change history/endpoint security alerts. Đây có thể là policy chặn có chủ ý hoặc can thiệp trái phép; cần owner/security quyết định xử lý, không tự cho rằng DNS server sai.

## 41. Từ các ca thực hành rút ra ba quy tắc

1. **Đừng đồng nhất kết quả công cụ với kết quả app:** `nslookup`, `Resolve-DnsName`, browser DoH và proxy hỏi các câu khác nhau.
2. **Đừng đồng nhất DNS với TCP/TLS/HTTP:** IP đúng vẫn có thể fail network, authn, mTLS, certificate hoặc backend.
3. **Đừng sửa cấu hình trước bằng chứng:** hosts edit, cache flush, proxy bypass, đổi DNS servers hoặc tắt IPv6 có thể làm mất triệu chứng mà che nguyên nhân, đồng thời tạo rủi ro security/availability.

## 42. Bài tập tự kiểm tra có đáp án

### Bài 1 — Resolve-DnsName và nslookup có cùng ý nghĩa không?

**Đề:** `nslookup` hỏi DNS server được A `10.20.30.50`; `Resolve-DnsName` mặc định trả `10.20.30.10`. Có thể kết luận một công cụ chắc bị lỗi?

**Đáp án:** Không. Hai công cụ có thể sử dụng đường phân giải khác nhau. Đọc hosts, cache, server DNS, NRPT và remote IP thật; đặc biệt đối chứng `-NoHostsFile`.

### Bài 2 — Tên chính xác của Windows hosts file là gì?

**Đáp án:** Thường là `C:\Windows\System32\drivers\etc\hosts`, **không có extension**. `hosts.txt` là một file khác và không phải hosts chuẩn mà Windows resolver đọc.

### Bài 3 — Một dòng bắt đầu bằng # có tạo mapping không?

**Đáp án:** Không. Đó là comment. `Select-String` vẫn tìm thấy chuỗi trong comment, nên phải đọc cú pháp toàn dòng trước khi khẳng định mapping active.

### Bài 4 — Hosts file hỗ trợ mapping hostname đến port 8443 không?

**Đáp án:** Không. Hosts ánh xạ tên sang IP; port là thuộc tính của URL/socket. Không dùng hosts entry để thay cấu hình proxy hoặc dịch vụ TCP.

### Bài 5 — -NoHostsFile kiểm tra điều gì?

**Đáp án:** Nó loại hosts file khỏi phép tra cứu trong cmdlet. Kết quả khác mặc định có thể ủng hộ hosts override, nhưng chưa chứng minh mọi app dùng cùng path và chưa mặc nhiên bỏ cache/NRPT.

### Bài 6 — -DnsOnly có tự bỏ hosts file không?

**Đáp án:** Không nên xem hai cờ tương đương. `-DnsOnly` nhắm tới việc chỉ dùng cơ chế DNS và tránh fallback LLMNR/NetBIOS; khi cần loại hosts file, dùng riêng `-NoHostsFile` và ghi tham số thực.

### Bài 7 — -Server khác resolver mà ứng dụng thật dùng như thế nào?

**Đáp án:** `-Server` chọn một DNS server cho phép thử. App thực có thể tuân NRPT/VPN policy, browser DoH hoặc proxy-side resolution; phải xác minh app logs/socket, không suy từ query tới server chỉ định.

### Bài 8 — Vì sao cần hỏi cả A và AAAA?

**Đáp án:** A là IPv4, AAAA là IPv6. Một app có thể dùng IPv6 trong khi operator chỉ kiểm tra IPv4; lỗi ở IPv6 route/server listener có thể tạo timeout dù A đúng.

### Bài 9 — CNAME là địa chỉ IP hay alias?

**Đáp án:** CNAME là alias tới **một hostname khác**, không phải record IP. Cần theo target tới A/AAAA và xác minh target/rollout được owner mong đợi.

### Bài 10 — Resolve-DnsName có A nhưng TCP/443 timeout

**Đáp án:** Có IP không chứng minh port reachable. Kiểm tra `Test-NetConnection`, route, VPN, firewall, listener, NAT/return path và proxy policy. Không chỉnh DNS nếu IP đã đúng mà lỗi nằm ở transport.

### Bài 11 — HTTP 403 có phải DNS không phân giải được không?

**Đáp án:** Không. Một HTTP 403 thường là response từ proxy/origin hoặc WAF/authz; DNS có thể vẫn trỏ sai backend, nhưng phải dùng request ID, remote IP và logs để phân biệt.

### Bài 12 — TLS certificate name mismatch sau hosts override

**Đáp án:** Hosts có thể đưa client tới server không có certificate SAN đúng. Phải xác minh hostname/SNI, certificate và mapping theo owner; không dùng `curl.exe -k` để bypass verification rồi gọi PASS.

### Bài 13 — CacheOnly query có chứng minh DNS server hiện đang trả IP đó?

**Đáp án:** Không. Nó chỉ xem nguồn cache trong ngữ cảnh lệnh. Muốn đo server hiện tại, hỏi server cụ thể trong phép khác, rồi ghi timestamp/view.

### Bài 14 — Cache không chứa hostname nghĩa là app chưa từng tra DNS?

**Đáp án:** Không. Entry có thể hết TTL, app/browser cache riêng, proxy tự resolve, hoặc request dùng connection pool đã mở. Cần chứng cứ từ app.

### Bài 15 — Negative cache có thể gây lỗi sau khi record được tạo không?

**Đáp án:** Có. NXDOMAIN được cache theo chính sách/TTL; khi DNS zone mới trả record, client có thể còn báo name not found một thời gian. Ghi thời điểm/TTL/server và không flush trước khi thu bằng chứng.

### Bài 16 — Vì sao thử DNS TCP/53 không chứng minh UDP/53?

**Đáp án:** TCP và UDP là các transport khác với policy/packet handling khác. `Test-NetConnection -Port 53` thử TCP, trong khi query DNS thông thường có thể dùng UDP; dùng `Resolve-DnsName` và packet/log để phân biệt.

### Bài 17 — DNS server public trả NXDOMAIN cho tên nội bộ

**Đáp án:** Có thể đúng thiết kế split-horizon DNS/VPN. Phải hỏi resolver nội bộ hợp lệ và kiểm tra NRPT/profile; không thay máy về public DNS để “sửa”.

### Bài 18 — Tên api và api.internal.example có thể cho IP khác?

**Đáp án:** Có. Search suffix/connection-specific suffix có thể mở rộng tên ngắn theo cấu hình. Ghi chính xác tên app nhập và kiểm tra suffix list, không suy từ một FQDN tự chọn.

### Bài 19 — Browser DoH và PowerShell Resolve-DnsName trả khác

**Đáp án:** Chưa chắc một công cụ sai. Hai đường resolver/cache có thể khác. Xác nhận policy DoH/browser, DNS server và IP remote của app, rồi đánh giá cấu hình nào phù hợp bảo mật.

### Bài 20 — WinHTTP báo Direct có chứng minh browser không dùng proxy?

**Đáp án:** Không. Browser có thể dùng PAC/WPAD hoặc proxy profile khác. `netsh winhttp show proxy` chỉ nói về WinHTTP configuration trong ngữ cảnh đó.

### Bài 21 — Dùng curl.exe --resolve có sửa hosts file không?

**Đáp án:** Không. Nó chỉ áp mapping tạm trong phiên/công cụ curl phù hợp, giữ hostname trong URL cho HTTP Host và SNI. Với forward proxy, nó không bảo đảm origin IP mà proxy chọn.

### Bài 22 — hosts chỉ có IPv4 mapping, app vẫn đi IPv6 được không?

**Đáp án:** Có thể, nếu ứng dụng/resolver cung cấp AAAA từ nguồn khác và chọn IPv6. Cần xem cả hai families và remote IP thực. Không mặc định IPv4 hosts entry chặn mọi đường IPv6.

### Bài 23 — Có nên chạy ipconfig /flushdns ngay khi DNS lỗi?

**Đáp án:** Không theo mặc định. Đây là thay đổi trạng thái, có thể che root cause và xóa evidence. Chụp hosts/cache/server/app IP trước, có owner phê duyệt và kiểm chứng sau nếu cần.

### Bài 24 — Một hostname có hai A, một backend timeout

**Đáp án:** DNS có thể trả đúng tập A nhưng một backend/path không khỏe. Ghi IP thực mỗi request, test theo backend/route được phép, LB logs và TCP/TLS status. Một lần Resolve-DnsName thành công không phủ định lỗi backend.

### Bài 25 — Khi nào đủ cơ sở nói root cause là hosts mapping?

**Đáp án:** Khi có chuỗi bằng chứng: mapping active trong file thật → kết quả cmdlet bị ảnh hưởng so với `-NoHostsFile` hoặc server được phép → request app dùng IP sai tương ứng → owner xác nhận IP đó không đúng thiết kế → sau thay đổi được phê duyệt, app dùng IP đúng và TCP/TLS/HTTP hoạt động. Nếu thiếu một mắt xích, nêu rõ mức chưa chắc chắn.

## 43. Mẫu biên bản điều tra DNS Windows

```text
Incident: Client cannot reach internal API
Window: 2026-12-08T10:10:00+07:00 -> 10:25:00+07:00
Host: client-win-17
Application: Windows desktop agent (app/version recorded)
URL: https://api.internal.example/v1/health
Network: corporate Wi-Fi, VPN connected
Proxy path: direct, confirmed from application settings
Expected result: A = 10.20.30.50 (confirmed by DNS owner)
Symptoms: TCP timeout from agent; other clients succeed

Resolve-DnsName (default, Type A):
  10.20.30.10
Resolve-DnsName (Type A, -NoHostsFile):
  10.20.30.50
Resolve-DnsName (-Server 10.20.0.53, Type A):
  10.20.30.50
Hosts file:
  10.20.30.10 api.internal.example (active entry)
DNS Client cache:
  observed, TTL/time recorded separately
Adapter DNS server:
  VPN Corp: 10.20.0.53
Actual agent remote IP:
  10.20.30.10 at request time, confirmed by agent/socket evidence
TCP test:
  10.20.30.10:443 failed
  10.20.30.50:443 passed in authorized diagnostic test
TLS/HTTP:
  not yet verified for agent after remediation

Working hypothesis:
  stale hosts mapping forces affected client toward retired backend
Evidence:
  assigned hosts path, resolution comparison, app remote IP,
  DNS owner expected A record, request timestamp
Limitations:
  browser behavior not evaluated; TLS/HTTP post-change pending
Action owner:
  endpoint/DNS team to review original purpose of mapping;
  decide approved change and rollback
Verification plan:
  confirm hosts state, default resolver and actual app remote IP;
  test TCP/TLS certificate/HTTP response on original URL;
  confirm no regression in dependent services
Security:
  no unapproved hosts edits, DNS cache flush or TLS bypass
```

**Mẫu chỉ minh họa.** Nếu không có app remote IP/capture, ghi `unknown` thay vì tự điền theo kết quả `Resolve-DnsName`. Nếu có hàng trăm endpoints, cần kiểm tra tính đại diện của nhiều máy/VPN profiles trước khi kết luận lỗi fleet.

### 43.1. Cách trình bày kết luận ngắn gọn có giới hạn

Ví dụ:

> “Tại 10:20, máy client-win-17 phân giải tên bằng Resolve-DnsName mặc định thành 10.20.30.10; phép thử không dùng hosts và truy vấn DNS server nội bộ trả 10.20.30.50. Hosts file có mapping active về 10.20.30.10; log ứng dụng xác nhận TCP đã thử IP đó. Bằng chứng ủng hộ mapping cũ là nguyên nhân chọn sai đích. Chưa đánh giá HTTPS/TLS sau khi owner xử lý mapping; không kết luận sự cố đã đóng.”

Cách diễn đạt này chỉ khẳng định điều đã thấy, nêu rõ phần còn thiếu và chủ thể xác minh tiếp.

## 44. Checklist cuối bài

- [ ] Đã ghi đúng hostname/URL, request time, Windows host, app/process và triệu chứng.
- [ ] Phân biệt DNS error, TCP timeout, TLS validation error và HTTP status.
- [ ] Biết ứng dụng dùng Windows resolver, browser DoH, cache riêng hay forward proxy.
- [ ] Đã chạy `Resolve-DnsName` cho A/AAAA và CNAME nếu có alias.
- [ ] Có câu trả lời của DNS server cụ thể khi cần, và không nhầm `-Server` với app resolver.
- [ ] Đã đọc hosts file đúng path **không extension**, xem comments/aliases/IPv4/IPv6.
- [ ] Đã so mặc định và `-NoHostsFile` khi nghi hosts override.
- [ ] Không coi `-DnsOnly`, `-CacheOnly`, `-NoHostsFile`, `-Server` là cùng một phép thử.
- [ ] Có snapshot Windows DNS Client cache, TTL/negative cache và app cache nếu liên quan.
- [ ] Đã xem DNS servers theo adapters, IPv4/IPv6 và VPN interface.
- [ ] Đã kiểm tra suffix search và NRPT khi tên nội bộ/single-label khác nhau.
- [ ] Nếu DoH, đã xét transport/setting của browser hoặc app.
- [ ] Nếu proxy, đã tách client→proxy DNS với proxy→origin DNS.
- [ ] Đã ghi IP thực ứng dụng dùng, không giả định là dòng đầu Resolve-DnsName trả.
- [ ] Với multi-A/AAAA, đã xét backend/edge và cả hai IP families.
- [ ] DNS UDP/TCP tests được phân biệt, không lấy ping DNS server thay DNS query.
- [ ] Nếu TCP fail, đã kiểm tra route/VPN/firewall/NAT/return path thay vì sửa hosts.
- [ ] Nếu TLS/HTTP fail, đã kiểm tra SNI, certificate SAN/CA, app/proxy status và request ID.
- [ ] Không tắt TLS verification, flush cache, sửa hosts hoặc bypass proxy thiếu phê duyệt.
- [ ] Kết luận ghi rõ bằng chứng, giả thuyết, uncertainty, owner và điều kiện hậu kiểm.

**Kết luận:** Kiểm tra phân giải tên trên Windows đòi hỏi tách **kết quả DNS server** khỏi **kết quả resolver/cached hosts file** và **IP mà ứng dụng thực sự dùng**. Dùng `Resolve-DnsName` với A/AAAA/CNAME và các đối chứng `-NoHostsFile`, `-Server`, `-CacheOnly` để xác định điểm khác; đọc đúng file `hosts` và cấu hình DNS Client/NRPT/VPN, không bỏ qua browser DoH và proxy-side DNS. Sau khi có IP đích, tiếp tục xác minh TCP, TLS, HTTP bằng bằng chứng độc lập. Không sửa hosts hoặc xóa cache theo phỏng đoán. Đó là cách chẩn đoán có phạm vi, có thể kiểm chứng và an toàn trong module `NETWORK_TROUBLESHOOTING`.
