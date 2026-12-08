# Dùng dig, nslookup hoặc Resolve-DnsName để kiểm tra DNS

## 1. DNS là một điểm kiểm tra trong quy trình khoanh vùng sự cố

Khi người dùng báo “không vào được website”, nguyên nhân có thể là tên miền không phân giải được, DNS trả về địa chỉ không phù hợp, thiết bị không đi được tới IP đích, cổng TCP bị chặn, TLS thất bại hoặc ứng dụng trả lỗi HTTP. Vì vậy, **kiểm tra DNS là một phép thử để thu hẹp giả thuyết**, không phải kết luận rằng “cứ mở được tên miền thì toàn bộ dịch vụ khỏe”.

Trong module **NETWORK_TROUBLESHOOTING**, ta dùng ba công cụ thông dụng:

- **dig** (*Domain Information Groper*): quan sát rõ nội dung phản hồi DNS, mã trạng thái, TTL, máy chủ trả lời và thời gian truy vấn; thuận tiện trên Linux/macOS hoặc môi trường đã cài bộ công cụ DNS.
- **nslookup**: phổ biến trên Windows và nhiều hệ điều hành khác, tiện cho kiểm tra nhanh bản ghi hoặc hỏi một DNS server cụ thể.
- **Resolve-DnsName**: lệnh PowerShell trên Windows, cho kết quả dạng đối tượng, thuận tiện so sánh bản ghi và kết hợp với các lệnh mạng khác.

**Mục tiêu học tập:** sau bài này, bạn có thể chọn lệnh phù hợp, hỏi đúng loại bản ghi và DNS server, đọc phản hồi NOERROR/NXDOMAIN/SERVFAIL/REFUSED/timeout, phân biệt lỗi resolver với lỗi ở tầng IP/TCP/TLS/HTTP, và ghi lại số đo đủ để người khác tái hiện.

> Mọi hostname như `app.example.com`, `api.corp.example.com` và IP thuộc các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` trong ví dụ là **dữ liệu minh họa**. Hãy thay chúng bằng tên và máy chủ có quyền kiểm thử. Không kỳ vọng các IP ví dụ phải trả lời khi chạy lệnh nguyên văn.

## 2. Hiểu đúng luồng phân giải DNS trước khi dùng công cụ

Một ứng dụng gọi `https://app.example.com/` thường cần địa chỉ mạng của đích. Đường tra cứu có thể gồm:

~~~mermaid
flowchart LR
    A["Ứng dụng / trình duyệt"] --> B["Bộ phân giải trên máy<br/>cache, hosts, chính sách"]
    B --> C["DNS resolver được cấu hình<br/>hoặc DoH/DoT"]
    C --> D["Cache của recursive resolver"]
    D -->|Chưa có câu trả lời phù hợp| E["Hệ thống DNS authoritative"]
    E --> D
    D --> C
    C --> B
    B --> F["Kết nối tới IP: TCP, TLS, HTTP"]
~~~

Đây là sơ đồ khái quát, **không phải mọi yêu cầu đều đi qua tất cả bước**. Trình duyệt có thể có cache hoặc sử dụng DNS over HTTPS (DoH); hệ điều hành có thể kiểm tra tệp hosts hoặc quy tắc DNS riêng cho VPN; resolver có thể trả kết quả từ cache mà không hỏi máy chủ authoritative.

Cần phân biệt ba vai trò:

| Thành phần | Vai trò | Câu hỏi khi điều tra |
| --- | --- | --- |
| **Stub resolver trên máy khách** | Cung cấp dịch vụ phân giải cho ứng dụng; có thể dùng cache, hosts và chính sách hệ điều hành | Ứng dụng có dùng đúng DNS server/đường phân giải dự kiến? |
| **Recursive/caching resolver** | Trả lời thay máy khách, có thể truy vấn các máy chủ khác và lưu cache | Resolver nào đang trả lời? Trả kết quả gì, ở thời điểm nào? |
| **Authoritative DNS server** | Công bố bản ghi thuộc vùng DNS mà nó có thẩm quyền | Bản ghi gốc trong vùng đã đúng chưa? Có khác với dữ liệu cache không? |

Một phản hồi hiển thị **“Non-authoritative answer”** từ resolver là bình thường: nó cho biết máy chủ trả lời không phải nguồn authoritative của dữ liệu đó. Cụm từ này không đồng nghĩa với “DNS sai”.

Ngoài ra, **tra DNS thành công chỉ chứng minh đã nhận một kết quả DNS trong phạm vi phép thử**. Sau đó còn cần kiểm tra tuyến IP, cổng TCP, TLS và HTTP nếu triệu chứng liên quan đến ứng dụng.

## 3. Chọn đúng bản ghi và câu hỏi

| Loại bản ghi | Dùng để làm gì | Khi nào kiểm tra |
| --- | --- | --- |
| **A** | Tên → địa chỉ IPv4 | Ứng dụng không kết nối được tới IP phiên bản 4 hoặc nhận IP sai |
| **AAAA** | Tên → địa chỉ IPv6 | Máy ưu tiên IPv6, website chỉ lỗi trên một số mạng |
| **CNAME** | Tên bí danh → tên khác | Cần theo chuỗi bí danh đến đích thực tế; nghi CNAME trỏ sai |
| **NS** | Máy chủ tên có thẩm quyền với một vùng hoặc ủy quyền | Nghi cấu hình ủy quyền/zone hoặc cần tìm máy chủ authoritative |
| **SOA** | Thông tin quản trị vùng, gồm serial và thông số liên quan | Đối chiếu thay đổi zone, điều tra cache âm hoặc authoritative |
| **MX** | Máy chủ nhận thư cho miền | Lỗi định tuyến thư đến |
| **TXT** | Chuỗi văn bản, thường chứa SPF hay mã xác minh | Kiểm tra xác minh miền, cấu hình email; TXT không tự xác nhận toàn bộ email |
| **SRV** | Chỉ định service, target, port và ưu tiên | Dịch vụ phụ thuộc discovery qua SRV |
| **PTR** | Ánh xạ ngược địa chỉ IP → tên | Điều tra reverse DNS, nhật ký hoặc yêu cầu hệ thống mail |

**Lưu ý:** một hostname có thể có nhiều bản ghi A/AAAA và có thể thay đổi theo vị trí, thời gian, cân bằng tải hoặc CDN. Không kết luận “bất thường” chỉ vì hai người dùng ở hai mạng nhận IP khác nhau; cần biết kiến trúc dịch vụ và đường phân giải dự kiến.

Một câu trả lời A hợp lệ không đảm bảo có bản ghi AAAA; DNS có thể trả **NOERROR nhưng không có bản ghi cùng loại được yêu cầu**. Điều này khác **NXDOMAIN**, tức tên được hỏi không tồn tại theo góc nhìn của resolver.

## 4. Công cụ nào phù hợp với môi trường nào?

| Nhu cầu | dig | nslookup | Resolve-DnsName |
| --- | --- | --- | --- |
| Truy vấn A/AAAA/MX/TXT/NS/PTR | Có | Có | Có |
| Chỉ định DNS server cụ thể | `@SERVER` | Tham số server cuối lệnh hoặc chế độ tương tác | `-Server SERVER` |
| Xem mã trạng thái, TTL, cờ phản hồi | Rất chi tiết | Có thể xem một phần, phụ thuộc nền tảng | Dữ liệu có cấu trúc và lỗi qua PowerShell |
| Buộc dùng TCP cổng 53 | `+tcp` | Thường có tùy chọn `-vc` trên bản hỗ trợ | `-TcpOnly` |
| Theo vết ủy quyền DNS công cộng | `+trace` | Không có chế độ tương đương trực tiếp | Không có chế độ tương đương trực tiếp |
| Xử lý kết quả bằng script PowerShell | Cần parse văn bản | Cần parse văn bản | Thuận tiện vì trả đối tượng |
| Mức phổ biến | Cài với công cụ BIND; không chắc có sẵn | Thường có sẵn | Có trên Windows với mô-đun DNS Client phù hợp |

**Nguyên tắc:** chọn công cụ có sẵn và có thể lặp lại. Nếu hai công cụ trả kết quả khác nhau, trước tiên so **tên truy vấn, loại bản ghi, DNS server, giao thức, thời điểm và cache**; đừng vội kết luận công cụ nào “đúng”.

## 5. Dùng dig: đọc đầy đủ một giao dịch DNS

### 5.1. Truy vấn tên qua resolver mặc định

Trên hệ thống có `dig`:

~~~bash
dig app.example.com. A
dig app.example.com. AAAA
dig app.example.com. MX
~~~

Dấu chấm cuối `app.example.com.` biểu thị **tên DNS tuyệt đối** (FQDN), giảm khả năng bị nối thêm search suffix trong một số tình huống. Khi mô phỏng đúng hành vi người dùng gõ tên không đầy đủ, hãy ghi rõ tên đã gõ và search suffix; không tự thêm dấu chấm để vô tình bỏ qua nguyên nhân.

Ví dụ phản hồi **giả định**:

~~~text
; <<>> DiG <<>> app.example.com. A
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 12345
;; flags: qr rd ra; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1

;; QUESTION SECTION:
;app.example.com.       IN A

;; ANSWER SECTION:
app.example.com.    120 IN A 203.0.113.20

;; Query time: 18 msec
;; SERVER: 192.0.2.53#53(192.0.2.53) (UDP)
~~~

Đọc từng phần:

1. **`status: NOERROR`**: máy chủ xử lý truy vấn mà không trả mã lỗi DNS. Cần nhìn tiếp Answer Section vì `NOERROR` **không đảm bảo có bản ghi loại yêu cầu**.
2. **`flags: qr rd ra`**: `qr` là phản hồi, `rd` là truy vấn có yêu cầu recursion, `ra` là bên trả lời báo hỗ trợ recursion. Khi nhận trực tiếp từ authoritative, có thể thấy `aa` (*authoritative answer*). Cờ `aa` không phải dấu xác nhận mọi đoạn mạng đều tốt.
3. **`120 IN A 203.0.113.20`**: tên, TTL còn lại 120 giây theo phản hồi, class IN, loại A, địa chỉ trả về. TTL quan sát tại caching resolver có thể đang giảm dần.
4. **`Query time: 18 msec`**: thời gian của **giao dịch dig này**, không phải thời gian tải trang hay toàn bộ thời gian DNS mà ứng dụng nhận được (vì ứng dụng có thể dùng cache/DoH).
5. **`SERVER: ... (UDP)`**: DNS server và giao thức của giao dịch đã đo. Kiểm tra đúng resolver dự kiến trước khi diễn giải kết quả.

### 5.2. Truy vấn trực tiếp một DNS server để làm đối chứng

~~~bash
# Hỏi resolver nội bộ giả định (phải thay IP thật)
dig @192.0.2.53 app.example.com. A

# So với resolver thứ hai do tổ chức quản lý
dig @192.0.2.54 app.example.com. A

# Giới hạn thời gian chờ khi điều tra sự cố; xem cả status và timeout
dig @192.0.2.53 app.example.com. A +time=2 +tries=1
~~~

Dùng cùng **FQDN, record type, thời điểm** để so sánh. Nếu một resolver trả IP nội bộ và resolver khác trả NXDOMAIN, hãy xác định xem tên thuộc **split-horizon DNS** hay chính sách định tuyến DNS qua VPN; đây có thể là hành vi thiết kế, không nhất thiết là lỗi.

**Không gửi tên miền nội bộ chứa thông tin nhạy cảm tới resolver công cộng** chỉ để so sánh. Khi cần đối chứng, chọn resolver được tổ chức cho phép.

### 5.3. Truy vấn đầu ra gọn nhưng biết giới hạn

~~~bash
dig app.example.com. A +short
dig app.example.com. A +noall +answer
~~~

`+short` tiện lấy IP cho kịch bản nhanh, nhưng có thể che **mã trạng thái, cờ và thông tin DNS server**. Với sự cố trả lời rỗng, cần chạy lại lệnh đầy đủ: đầu ra trống có thể là NXDOMAIN, NOERROR không có bản ghi A, hoặc không nhận phản hồi, và các tình huống ấy cần cách xử lý khác nhau.

### 5.4. Kiểm tra UDP so với TCP trên cổng 53

~~~bash
dig @192.0.2.53 app.example.com. A
dig +tcp @192.0.2.53 app.example.com. A
~~~

DNS truyền thống thường hỏi bằng UDP/53, có thể dùng TCP/53 (ví dụ khi phản hồi lớn hoặc UDP bị đánh dấu truncated). Nếu UDP timeout nhưng TCP thành công, cần điều tra đường truyền/chính sách UDP, thiết bị trung gian, MTU hoặc hành vi dịch vụ; **không tự động kết luận “firewall chặn UDP”** chỉ từ một cặp mẫu.

Nếu phản hồi có cờ **`tc`** (truncated), ứng dụng/resolver có thể thử lại bằng TCP. Việc DNS TCP/53 bị chặn có thể tạo lỗi chỉ với một số loại truy vấn có câu trả lời lớn. Trong môi trường DoH/DoT, luồng DNS có thể dùng HTTPS/TLS ở cổng khác; công cụ hỏi DNS/53 không tái hiện hoàn toàn đường phân giải của ứng dụng.

### 5.5. Kiểm tra ủy quyền với authoritative DNS

~~~bash
# Xem bản ghi NS của miền
dig example.com. NS

# Theo vết hệ thống phân cấp DNS công cộng
dig +trace example.com. A

# Ví dụ cú pháp hỏi trực tiếp một authoritative server đã xác minh
dig @198.51.100.53 example.com. A +norecurse
~~~

`+trace` truy vấn tuần tự từ root đến các máy chủ được ủy quyền để quan sát đường phân cấp **DNS công cộng**. Nó không tương đương với truy vấn qua resolver của ứng dụng; có thể không hoạt động vì chính sách mạng và **không phù hợp để kiểm tra tên DNS riêng qua split-DNS/VPN**. Không dùng `+trace` cho tên nội bộ nếu có nguy cơ để lộ thông tin ra ngoài.

Địa chỉ `198.51.100.53` ở lệnh thứ ba chỉ là minh họa. Muốn kiểm tra authoritative thực tế, phải xác định đúng máy chủ authoritative cho zone và có đường truy cập được phép. Nếu hỏi đúng authoritative mà phản hồi có `aa`, ta có thêm bằng chứng về dữ liệu tại nguồn; vẫn phải so với caching resolver mà client thực tế sử dụng.

## 6. Dùng nslookup: kiểm tra nhanh trên Windows và nhiều hệ điều hành

### 6.1. Các lệnh cơ bản

Trên Windows Command Prompt hoặc PowerShell (khi có `nslookup`):

~~~powershell
# Tra địa chỉ với DNS mặc định
nslookup app.example.com

# Chỉ hỏi A/AAAA
nslookup -type=A app.example.com
nslookup -type=AAAA app.example.com

# Hỏi trực tiếp máy chủ DNS được chỉ định
nslookup -type=A app.example.com 192.0.2.53

# Hỏi bản ghi MX hoặc TXT
nslookup -type=MX example.com
nslookup -type=TXT example.com
~~~

Ví dụ phản hồi **giả định**:

~~~text
Server:  dns01.corp.example.com
Address:  192.0.2.53

Non-authoritative answer:
Name:    app.example.com
Address: 203.0.113.20
~~~

Dòng `Server` biểu thị DNS server mà công cụ nhận diện; `Address` ngay bên dưới là địa chỉ DNS server, còn `Address` của phần trả lời là địa chỉ của hostname được hỏi. Nếu thấy `Server: UnKnown`, một nguyên nhân phổ biến là không có tên PTR cho địa chỉ DNS server; **chỉ riêng chữ “UnKnown” không chứng minh phân giải DNS bị hỏng**. Hãy kiểm tra truy vấn thật có trả lời hay không.

Với `nslookup`, định dạng và thông báo lỗi có thể khác giữa bản Windows và Unix. Tập trung ghi lại **máy chủ trả lời, tên, loại bản ghi, kết quả, thời điểm**, và dùng `dig` khi cần quan sát chi tiết mã trạng thái/cờ/TTL.

### 6.2. Chế độ tương tác

~~~text
nslookup
> server 192.0.2.53
> set type=AAAA
> app.example.com
> set type=A
> app.example.com
> exit
~~~

Cách này hữu ích khi so sánh A và AAAA trên **cùng DNS server**. Lưu ý các lệnh `server` và `set type` ở trên chỉ được nhập **bên trong** phiên `nslookup`, không phải lệnh PowerShell độc lập.

### 6.3. Điều nslookup không chứng minh

- `nslookup` thường thực hiện truy vấn DNS trực tiếp tới server nó chọn; hành vi có thể khác ứng dụng sử dụng **hosts, DNS cache hệ điều hành, search suffix, NRPT, VPN policy hoặc DoH**.
- Kết quả IP khác máy khác chưa đủ kết luận sai, nhất là qua CDN, geo-DNS hoặc split-horizon.
- DNS trả IP không chứng minh host đó đang lắng nghe TCP/443 hoặc website có chứng chỉ hợp lệ.

Vì vậy dùng `nslookup` để kiểm chứng **phản hồi DNS**, rồi đối chiếu với cách ứng dụng thật sự truy cập.

## 7. Dùng Resolve-DnsName: PowerShell trên Windows

### 7.1. Truy vấn và chọn DNS server

~~~powershell
# Hỏi tên bằng cấu hình DNS của Windows
Resolve-DnsName -Name app.example.com -Type A
Resolve-DnsName -Name app.example.com -Type AAAA

# Buộc truy vấn DNS, tránh cơ chế phân giải tên thay thế trong phép thử
Resolve-DnsName -Name app.example.com -Type A -DnsOnly

# Hỏi DNS server cụ thể để so sánh
Resolve-DnsName -Name app.example.com -Type A -Server 192.0.2.53

# Buộc TCP để phân biệt hành vi transport
Resolve-DnsName -Name app.example.com -Type A -Server 192.0.2.53 -TcpOnly
~~~

**Lưu ý:** `Resolve-DnsName` là cmdlet của môi trường Windows có hỗ trợ mô-đun DNS Client; không mặc định tồn tại trên mọi bản PowerShell chạy trên Linux/macOS. Tùy chọn `-DnsOnly` hữu ích khi muốn phép thử giới hạn vào DNS, nhưng đó cũng là lý do kết quả có thể khác việc ứng dụng dùng cơ chế phân giải tên tổng hợp.

Để hiển thị dữ liệu gọn mà vẫn giữ TTL:

~~~powershell
Resolve-DnsName -Name app.example.com -Type A |
    Select-Object Name, Type, TTL, IPAddress
~~~

Khi truy vấn trả nhiều A/AAAA, hãy ghi **toàn bộ tập địa chỉ và TTL**; không chỉ lấy địa chỉ đầu tiên rồi kết luận đường đi của mọi người dùng giống nhau.

### 7.2. Kiểm tra cấu hình DNS Client

~~~powershell
# DNS server được cấu hình theo từng interface
Get-DnsClientServerAddress

# Cấu hình mạng liên quan (adapter, địa chỉ, gateway, DNS)
Get-NetIPConfiguration

# Quan sát cache DNS client
Get-DnsClientCache

# Hiển thị chính sách phân giải tên riêng, nếu máy có cấu hình NRPT
Get-DnsClientNrptPolicy
~~~

`Get-DnsClientNrptPolicy` có thể không trả quy tắc nào trong môi trường không sử dụng NRPT. Trong mạng doanh nghiệp, chính sách VPN/NRPT có thể quyết định tên `*.corp.example.com` phải đi tới resolver nào. Trường hợp này, chỉ đọc server mặc định của một card mạng rồi kết luận “máy đang dùng DNS X” là chưa đủ.

Tránh xóa cache DNS ngay đầu buổi chẩn đoán: hành động đó thay đổi điều kiện kiểm thử và có thể làm biến mất triệu chứng hoặc bằng chứng TTL. Hãy **chụp/ghi lại cấu hình và kết quả trước**, rồi mới cân nhắc phép thử cache theo quy trình được cho phép.

### 7.3. Script so sánh resolver có kiểm soát

Ví dụ sau chủ động hỏi hai resolver tổ chức quản lý, ghi cả lỗi khi một server không phản hồi:

~~~powershell
$dnsServers = @('192.0.2.53', '192.0.2.54')
$name = 'app.example.com'

foreach ($dnsServer in $dnsServers) {
    try {
        $answers = Resolve-DnsName -Name $name -Type A -Server $dnsServer -DnsOnly -ErrorAction Stop
        $answers |
            Where-Object { $_.Type -eq 'A' } |
            Select-Object @{Name='Resolver';Expression={$dnsServer}},
                          Name, Type, TTL, IPAddress
    }
    catch {
        [pscustomobject]@{
            Resolver = $dnsServer
            Name     = $name
            Type     = 'A'
            TTL      = $null
            IPAddress= $null
            Error    = $_.Exception.Message
        }
    }
}
~~~

Bài đo này giúp so **hai phản hồi DNS trong cùng môi trường**. Kết quả không tự mô tả cache/hosts của trình duyệt, tuyến tới dịch vụ hoặc các DNS server mà ứng dụng dùng qua DoH. Thay IP máy chủ và hostname trước khi chạy; các IP minh họa trong tài liệu không phải resolver thật.

## 8. Diễn giải kết quả: phân biệt phản hồi DNS với timeout

Có ba chiều độc lập cần ghi: **mã phản hồi** (nếu nhận được), **phần Answer** và **khả năng liên lạc với DNS server**.

| Kết quả quan sát | Ý nghĩa chính | Bước kiểm chứng |
| --- | --- | --- |
| `NOERROR` + A/AAAA trong Answer | Có câu trả lời cho loại được hỏi (hoặc có chuỗi tên dẫn tới câu trả lời) | So IP/TTL với thiết kế và DNS resolver khác được phép; kiểm tra TCP/TLS/HTTP tới đích |
| `NOERROR` nhưng không có bản ghi loại yêu cầu | Tên có thể tồn tại nhưng loại bản ghi hỏi không có (**NODATA**); cần xem Answer/Authority | Thử loại A/AAAA phù hợp, xem CNAME/SOA, so authoritative khi cần |
| `NXDOMAIN` | Tên được hỏi không tồn tại theo góc nhìn server trả lời | Kiểm tra chính tả, FQDN, search suffix, zone, split-DNS, negative cache |
| `SERVFAIL` | Server không hoàn tất được xử lý truy vấn | So resolver khác được phép, xem log resolver/upstream, DNSSEC validation và khả năng tới authoritative |
| `REFUSED` | DNS server từ chối trả lời truy vấn theo chính sách hoặc cấu hình | Kiểm tra ACL, quyền recursion, nguồn yêu cầu, đúng server/vùng DNS |
| `timeout` / không có phản hồi | Phép thử chưa nhận câu trả lời trong thời hạn | Kiểm tra DNS server/đường UDP hoặc TCP, firewall, VPN, routing, tải và điều kiện thử |
| Trả IP khác kỳ vọng | Có thể do cache cũ, split-horizon, geo-DNS, thay đổi triển khai, bản ghi sai | Kiểm tra nguồn DNS, TTL, authoritative, chính sách VPN và thiết kế hệ thống |
| `NOERROR` và DNS đúng nhưng HTTP vẫn lỗi | DNS có thể không phải đoạn gây lỗi | Đo kết nối TCP, bắt tay TLS, mã HTTP, TTFB và log ứng dụng |

### 8.1. NXDOMAIN khác NODATA

Hãy xét ví dụ giả định `api.example.com.` có bản ghi A nhưng **không có AAAA**:

- Hỏi `AAAA` có thể trả `status: NOERROR`, `ANSWER: 0`: tên tồn tại, nhưng không có AAAA.
- Hỏi một hostname gõ sai như `ap1.example.com.` có thể trả `status: NXDOMAIN`: tên đó không tồn tại theo DNS server trả lời.

Đây là hai hướng xử lý khác nhau. Việc IPv6 không được công bố ở AAAA không tự động là lỗi nếu ứng dụng hoạt động qua IPv4.

### 8.2. Timeout không giống câu trả lời phủ định

Nếu `dig` báo `communications error ... timed out` và không nhận được DNS response, **không có mã RCODE từ DNS server để kết luận**. Không diễn giải timeout thành NXDOMAIN hay “không tìm thấy tên miền”.

Để khoanh vùng, đặt hai câu hỏi độc lập:

1. Máy khách có tới được DNS server trên **đúng giao thức/cổng** không?
2. DNS server có thể trả lời **đúng tên và loại bản ghi** không?

Thử một tên công cộng được phép hỏi cùng server có thể giúp phân biệt sự cố riêng zone với sự cố toàn resolver, nhưng hãy lưu ý chính sách DNS: resolver nội bộ có thể cố ý không cho recursion ra Internet.

### 8.3. TTL và cache làm kết quả khác nhau theo thời điểm

TTL (Time To Live) là thời hạn liên quan đến việc bản ghi được cache. Khi bản ghi mới được cập nhật tại authoritative server, resolver còn lưu câu trả lời cũ có thể tiếp tục trả lời cho đến lúc hết TTL hoặc cache được làm mới theo chính sách. Không nên gọi mọi tình huống như vậy là “DNS chưa propagation” mà bỏ qua **cache cụ thể nào đang trả dữ liệu cũ**.

Để chẩn đoán:

- Hỏi caching resolver mà người dùng thật sự dùng và ghi TTL hiện tại.
- Hỏi authoritative server phù hợp (nếu có quyền) để xem dữ liệu tại nguồn.
- Kiểm tra cache/phần mềm phân giải của máy khách hoặc trình duyệt nếu câu trả lời của `dig` khác thực tế ứng dụng.
- Ghi thời điểm đổi bản ghi, TTL trước thay đổi và thời điểm lỗi; xem cả **negative caching** cho NXDOMAIN/NODATA.

TTL của phản hồi qua caching resolver thường là **thời gian còn lại**, không nhất thiết là TTL gốc ở authoritative. Một resolver cũng có thể có chính sách giới hạn TTL/caching riêng.

### 8.4. Trường hợp nghi DNSSEC

Một resolver xác thực DNSSEC có thể trả `SERVFAIL` khi dữ liệu xác thực không hợp lệ. Nhưng `SERVFAIL` cũng có thể do timeout upstream, cấu hình zone, lỗi server hoặc nguyên nhân khác; **không quy ngay cho DNSSEC**.

Nếu đã có quyền và kiến thức phù hợp, đối chiếu log DNS resolver, phản hồi từ authoritative và trạng thái chuỗi DNSSEC. Cờ `ad` trong phản hồi thường biểu thị dữ liệu đã được resolver xác thực theo chính sách tin cậy của nó; thiếu `ad` không tự chứng minh DNSSEC sai. Tránh tắt xác thực DNSSEC trên resolver sản xuất để “thử cho xong”.

## 9. Một quy trình chẩn đoán DNS có thể lặp lại

~~~mermaid
flowchart TD
    A["Ghi đúng hostname, lỗi, thời điểm, thiết bị, mạng/VPN"] --> B["Xác định DNS server và cơ chế phân giải thực tế"]
    B --> C["Hỏi A/AAAA đầy đủ: RCODE, Answer, TTL, SERVER, Query time"]
    C --> D{"Nhận được phản hồi?"}
    D -->|Không| E["So UDP/TCP, route, firewall, timeout, máy đối chứng"]
    D -->|Có| F{"Trả kết quả đúng theo thiết kế?"}
    F -->|Không| G["So resolver, cache, search suffix, split-DNS, authoritative"]
    F -->|Có| H["Kiểm tra TCP/TLS/HTTP tới đích thật"]
    E --> I["Đối chiếu log/flow/capture, phát biểu giả thuyết"]
    G --> I
    H --> I
    I --> J["Ghi bước kiểm chứng tiếp theo và kết quả"]
~~~

### Bước 1 — Chốt triệu chứng và phạm vi

Ghi từ máy nào, trên mạng nào, đang bật VPN hay không, URL hay hostname chính xác, giao thức và thời điểm. Phân biệt “không phân giải được tên” với “đã nhận IP nhưng không kết nối được”. Thử đối chứng từ máy đang hoạt động đúng nếu có, ưu tiên cùng thời gian.

### Bước 2 — Xác định đường phân giải

Trên Windows, có thể đọc:

~~~powershell
ipconfig /all
Get-DnsClientServerAddress
Get-DnsClientNrptPolicy
~~~

Trên Linux dùng systemd-resolved (nếu có):

~~~bash
resolvectl status
~~~

Trên các Linux khác, cần xem cấu hình resolver thực tế và ứng dụng/VPN đang dùng; `/etc/resolv.conf` có thể chỉ trỏ tới stub resolver nội bộ, **không nhất thiết** là recursive DNS server cuối cùng. Với trình duyệt hoặc ứng dụng dùng DoH, cần xem cấu hình của chính ứng dụng thay vì suy từ lệnh DNS/53.

### Bước 3 — Hỏi đúng loại bản ghi và server

Chọn lệnh đầy đủ để không mất thông tin RCODE:

~~~bash
dig @192.0.2.53 app.example.com. A +time=2 +tries=1
dig @192.0.2.53 app.example.com. AAAA +time=2 +tries=1
~~~

Hoặc trên Windows:

~~~powershell
Resolve-DnsName -Name app.example.com -Type A -Server 192.0.2.53
Resolve-DnsName -Name app.example.com -Type AAAA -Server 192.0.2.53
~~~

Nếu chỉ một tên lỗi, so với một hostname khác thuộc **cùng zone** và một hostname dịch vụ khác mà resolver được thiết kế phục vụ; điều này có thể phân biệt zone-specific issue với resolver outage.

### Bước 4 — So đối chứng hợp lệ

Có thể so máy bị lỗi với máy tốt, resolver 1 với resolver 2, VPN bật/tắt theo cách được phép, hoặc authoritative với recursive. **Mỗi lượt chỉ thay một yếu tố** và ghi lại kết quả.

Ví dụ, hai resolver trả kết quả khác nhau có thể là lỗi đồng bộ zone, cache chưa hết TTL hoặc split DNS cố ý. Kiểm tra chính sách trước khi sửa bản ghi.

### Bước 5 — Chứng minh DNS có hoặc không liên quan đến ứng dụng

Khi đã nhận được IP, thử tầng kết nối và ứng dụng (trên hệ có công cụ tương ứng):

~~~powershell
# Windows: thử kết nối TCP đến cổng dịch vụ
Test-NetConnection -ComputerName app.example.com -Port 443
~~~

~~~bash
# Linux/macOS: thử HTTPS, quan sát mã HTTP và thời gian các giai đoạn
curl --connect-timeout 5 --max-time 15 -sS -o /dev/null \
  -w 'http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

DNS trả A/AAAA đúng **không chứng minh** TCP/443, TLS hay endpoint HTTP hoạt động; ngược lại HTTP 502/503 có thể xảy ra dù DNS hoàn toàn đúng. Các trường thời gian của curl là mốc **tích lũy** từ lúc bắt đầu yêu cầu, không phải các khoảng để cộng thẳng với nhau.

Khi cần phân biệt **DNS trả IP sai** với **IP đích hoạt động**, curl có tùy chọn `--resolve` để ánh xạ một hostname:port tới một IP đã xác minh trong phạm vi một phép thử, giữ URL hostname cho Host/SNI. Chỉ thực hiện trên endpoint được phép kiểm thử và ghi rõ đã bỏ qua phân giải DNS thường lệ; với CDN hoặc cân bằng tải, IP cụ thể có thể không phục vụ mọi hostname hay phiên.

## 10. Tình huống thực tế: áp dụng bộ công cụ để khoanh vùng

### Tình huống A — VPN bật thì tên nội bộ không phân giải

**Triệu chứng:** nhân viên truy cập `api.corp.example.com` qua VPN bị “DNS name not resolved”; dùng Wi-Fi văn phòng thì hoạt động.

**Bằng chứng giả định:**

| Phép đo | Kết quả |
| --- | --- |
| DNS server mặc định của máy lúc bật VPN | Resolver ngoài nhóm DNS nội bộ |
| `Resolve-DnsName -Name api.corp.example.com -Type A` | NXDOMAIN |
| `Resolve-DnsName -Name api.corp.example.com -Type A -Server 192.0.2.53` | A = 10.20.30.40 |
| Máy đối chứng có chính sách VPN đúng | Hỏi resolver nội bộ và nhận A = 10.20.30.40 |

**Diễn giải:** có bằng chứng rằng **đường chọn resolver khi dùng VPN** khác kỳ vọng. Chưa khẳng định đã tìm ra nguyên nhân gốc; cần kiểm tra chính sách DNS của VPN/NRPT, routing tới DNS server và log kết nối.

**Phép thử phân biệt kế tiếp:** so chính sách phân giải tên trên hai máy, cùng bản cập nhật VPN, trạng thái tunnel và log DNS client. Tránh tự đặt DNS công cộng hoặc sửa hosts để che triệu chứng.

### Tình huống B — DNS trả IP cũ sau khi đổi hệ thống

**Triệu chứng:** một nhóm người dùng mở website ra máy chủ cũ, nhóm khác đã tới máy mới.

**Bằng chứng giả định:**

~~~text
Resolver A: app.example.com.  35 IN A 203.0.113.10
Resolver B: app.example.com. 210 IN A 203.0.113.20
Authoritative:                A = 203.0.113.20
~~~

**Diễn giải:** resolver A có thể đang giữ câu trả lời cũ và TTL đang đếm ngược; resolver B đang trả IP mới. Cần biết thời điểm thay bản ghi và chính sách cache; đồng thời xem có nhiều authoritative server công bố dữ liệu khác nhau không.

**Phép thử tiếp:** hỏi từng authoritative server của zone khi có quyền, ghi SOA serial và dữ liệu A; đo lặp lại từ resolver A sau TTL quan sát. Nếu dữ liệu tại authoritative không đồng nhất, điều tra zone publication/replication trước khi đổ lỗi cho cache.

### Tình huống C — Một DNS server hay timeout, server còn lại bình thường

**Triệu chứng:** tên miền đôi lúc phân giải được, đôi lúc timeout; HTTP cũng gián đoạn.

**Bằng chứng giả định:** trong cùng cửa sổ lỗi, từ một máy khách:

- `dig @192.0.2.53 app.example.com. A`: 7/10 truy vấn có phản hồi.
- `dig @192.0.2.54 app.example.com. A`: 10/10 truy vấn có phản hồi.
- Tới `192.0.2.53`, UDP/53 timeout ở một số lượt; truy vấn TCP/53 thành công ở phép thử riêng.

**Diễn giải:** có dấu hiệu suy giảm tương tác với resolver thứ nhất, đặc biệt ở đường UDP/53 trong điều kiện thử. Chưa xác định do chính server, lọc mạng, tải, NAT, mất gói hay quy tắc firewall.

**Phép thử tiếp:** ghi log resolver, tải CPU, số truy vấn, counters giao diện, firewall flows và phép đo từ điểm nguồn thứ hai. Hỏi cùng hostname/record type/cửa sổ thời gian; không đổi hàng loạt cấu hình DNS client trước khi xác minh.

### Tình huống D — DNS bình thường nhưng ứng dụng vẫn không mở

**Triệu chứng:** trình duyệt báo lỗi TLS với một ứng dụng nội bộ.

**Bằng chứng giả định:** dig, nslookup và Resolve-DnsName đều trả A đúng; TCP/443 thành công; curl hoặc trình duyệt báo chứng chỉ không khớp hostname.

**Diễn giải:** phép đo DNS không chỉ ra lỗi; cần tập trung vào cấu hình TLS/SNI, chứng chỉ và điểm kết thúc TLS hoặc reverse proxy. Việc đổi DNS để sửa lỗi chứng chỉ có nguy cơ làm sai lệch nguyên nhân nếu chưa có bằng chứng IP sai.

### Tình huống E — IPv4 hoạt động, IPv6 lỗi

**Triệu chứng:** một số máy có kết nối IPv6 không mở được trang; máy chỉ dùng IPv4 hoạt động.

**Bằng chứng giả định:** truy vấn A trả địa chỉ IPv4 đúng, AAAA cũng tồn tại; kết nối tới địa chỉ IPv4 thành công nhưng kết nối IPv6 tới địa chỉ AAAA timeout.

**Diễn giải:** DNS có thể công bố AAAA hợp lệ về mặt cú pháp nhưng đường IPv6 hoặc dịch vụ tại địa chỉ đó không hoạt động. Cần kiểm tra định tuyến IPv6, firewall, listener và sức khỏe backend theo từng giao thức IP; **không quy về “DNS lỗi” chỉ vì người dùng thấy cùng một thông báo trình duyệt**.

## 11. Các sai lầm dễ làm lệch kết quả

| Sai lầm | Vì sao không đúng | Hướng xử lý tốt hơn |
| --- | --- | --- |
| Chỉ dùng `dig +short` rồi thấy rỗng, kết luận tên không tồn tại | Đã mất RCODE và thông tin timeout | Chạy phản hồi đầy đủ, xem status/Answer/Authority |
| Hỏi resolver công cộng cho tên nội bộ và thấy NXDOMAIN | Split DNS có thể cố ý không công bố tên nội bộ | Dùng DNS server được chỉ định bởi VPN/tổ chức |
| Thấy `Non-authoritative answer` và cho rằng DNS bị giả mạo | Resolver đệ quy thường không phải authoritative của zone | So kết quả, nguồn resolver và authoritative khi cần |
| Thấy `Server: UnKnown` trong nslookup và kết luận DNS server ngừng hoạt động | Có thể đơn thuần không có PTR cho DNS server | Kiểm tra bản ghi thực sự có được trả lời không |
| Đo A rồi kết luận tất cả kết nối đều dùng IPv4 | Ứng dụng có thể hỏi AAAA, chọn IPv6 hoặc dùng proxy/DoH | Đo A, AAAA, cấu hình ứng dụng và kết nối thật |
| So kết quả của các công cụ ở thời điểm và DNS server khác nhau | Cache/TTL, CDN và split DNS có thể thay đổi câu trả lời | Giữ cùng FQDN, type, server, thời gian; ghi mọi khác biệt |
| Gặp SERVFAIL liền tắt DNSSEC hoặc sửa zone | SERVFAIL có nhiều cơ chế gây ra | Đối chiếu logs, resolver, authoritative, DNSSEC validation |
| Đổi DNS client ngay khi thấy website chậm | DNS có thể đã xong; lỗi ở TCP/TLS/HTTP | Đo giai đoạn DNS so với kết nối và HTTP |
| Xóa cache ngay trước khi đo | Làm mất trạng thái để chứng minh stale/negative cache | Ghi lại cache, TTL, thời gian và đối chứng trước khi thay đổi |
| Coi “DNS được 20 ms” là thời gian website phải tải trong 20 ms | Chỉ là thời gian một giao dịch DNS | Đo TCP/TLS/HTTP, TTFB và xử lý ứng dụng |
| Tin phản hồi của công cụ luôn khớp trình duyệt | Browser có thể dùng cache/DoH, hosts hoặc proxy | Kiểm tra cơ chế phân giải của ứng dụng bị ảnh hưởng |

## 12. Bài thực hành: chọn công cụ và đọc bằng chứng

### Bài tập 1 — So sánh DNS resolver

**Giả định:** máy A qua VPN mở `app.corp.example.com` không được. Bạn có hai resolver nội bộ được phép kiểm thử: `192.0.2.53` và `192.0.2.54`.

1. Viết lệnh `dig` hỏi bản ghi A và AAAA từ từng resolver, đồng thời giới hạn thời gian chờ.
2. Viết lệnh tương đương bằng `nslookup` hoặc `Resolve-DnsName`.
3. Chỉ ra tối thiểu ba trường dữ liệu cần ghi khi so sánh và một nguyên nhân có thể khiến kết quả khác nhau mà chưa chắc là lỗi.

**Gợi ý đáp án:**

~~~bash
dig @192.0.2.53 app.corp.example.com. A +time=2 +tries=1
dig @192.0.2.53 app.corp.example.com. AAAA +time=2 +tries=1
dig @192.0.2.54 app.corp.example.com. A +time=2 +tries=1
dig @192.0.2.54 app.corp.example.com. AAAA +time=2 +tries=1
~~~

~~~powershell
nslookup -type=A app.corp.example.com 192.0.2.53
Resolve-DnsName -Name app.corp.example.com -Type AAAA -Server 192.0.2.54
~~~

Cần ghi **server**, **FQDN/type**, **RCODE hoặc lỗi**, **câu trả lời**, **TTL**, **thời điểm** và môi trường VPN. Khác nhau có thể do split-DNS, cache, triển khai zone hoặc chính sách DNS.

### Bài tập 2 — Phân biệt NXDOMAIN, NODATA và timeout

Cho ba phản hồi `dig` **giả định**:

~~~text
(1) status: NXDOMAIN; ANSWER: 0
(2) status: NOERROR;  ANSWER: 0;  AUTHORITY chứa SOA
(3) communications error ... timed out; no servers could be reached
~~~

**Hỏi:** tương ứng với tình trạng nào? Nên làm phép thử gì tiếp?

**Gợi ý đáp án:** (1) tên không tồn tại theo góc nhìn resolver: kiểm tra tên, search suffix, zone hoặc negative cache; (2) câu hỏi đã được xử lý nhưng không tìm được bản ghi loại được hỏi: thử A/AAAA/CNAME phù hợp và đối chiếu thiết kế; (3) chưa nhận phản hồi DNS: kiểm tra đường tới DNS server, UDP/TCP 53, chính sách mạng và điểm đo khác. Không diễn giải (3) là “tên không tồn tại”.

### Bài tập 3 — Chọn hướng điều tra sau khi DNS thành công

**Giả định:** cả ba công cụ DNS đều nhận `app.example.com A = 203.0.113.20`. Trình duyệt vẫn báo không kết nối; `Test-NetConnection -Port 443` tới hostname thất bại.

**Hỏi:** có thể khẳng định DNS khỏe và firewall chặn cổng 443 chưa? Cần gì để phân biệt?

**Gợi ý đáp án:** có thể nói bản ghi A đã được trả lời trong điều kiện đo, nhưng không thể tuyên bố toàn bộ cơ chế DNS của trình duyệt giống các công cụ đó. TCP thất bại có thể do IP/route, ACL/firewall, server không lắng nghe, gateway hoặc đường trả về. Cần kiểm tra **IP đích thực mà client chọn (A/AAAA)**, route, truy cập TCP từ đối chứng, firewall flow, listener và packet capture/log theo quyền được phép.

### Bài tập 4 — Phiếu đo DNS có thể chuyển giao

Hãy ghi dữ liệu theo mẫu:

~~~text
Mã sự cố / triệu chứng:
Thời điểm (múi giờ), thiết bị, mạng, VPN:
Ứng dụng / URL / hostname chính xác:
Mục tiêu kiểm thử: A / AAAA / CNAME / MX / TXT / khác:
Cơ chế phân giải thực tế (OS DNS, VPN, DoH, proxy):
Resolver mặc định:
Resolver được hỏi trực tiếp:
Lệnh + tham số:
RCODE / thông báo lỗi:
Answer (toàn bộ records), TTL, CNAME chain:
Giao thức UDP/TCP, thời gian truy vấn, số lần đo:
So sánh với máy/đường mạng/resolver đối chứng:
Đối chiếu authoritative (nếu phù hợp):
Kết quả kiểm tra TCP/TLS/HTTP (nếu đã làm):
Quan sát đã xác minh:
Các giả thuyết và phần chưa đủ bằng chứng:
Phép thử phân biệt tiếp theo, người phụ trách:
~~~

**Tiêu chí đạt:** người khác có thể đọc phiếu, chạy lại một phép thử tương đương và phân biệt rõ **lỗi phân giải tên** với **lỗi kết nối tới IP** hoặc **lỗi của ứng dụng**. Kết luận phải gắn với thời điểm, nguồn, DNS server, loại bản ghi và giao thức đã dùng.

## 13. Ghi nhớ

Khi kiểm tra DNS, hãy hỏi đủ năm câu:

1. **Đã hỏi đúng tên, đúng record type chưa?** Phân biệt A, AAAA và các loại khác; chú ý FQDN và search suffix.
2. **Ai đang trả lời?** Resolver hệ điều hành, resolver của VPN, caching resolver nội bộ, authoritative DNS hay DoH của ứng dụng?
3. **Đã nhận phản hồi gì?** Phân biệt NOERROR có bản ghi, NOERROR không có bản ghi, NXDOMAIN, SERVFAIL, REFUSED và timeout.
4. **Kết quả có nhất quán trong cùng điều kiện không?** So TTL, cache, DNS server, thời điểm, IPv4/IPv6 và máy đối chứng.
5. **Sau DNS, kết nối TCP/TLS/HTTP có hoạt động không?** DNS là một điểm khoanh vùng trong chuỗi phụ thuộc, không phải bài kiểm tra sức khỏe toàn hệ thống.

**Quy trình đáng tin cậy là đo và đối chiếu theo giả thuyết, rồi mới thay đổi cấu hình khi đã có bằng chứng.** `dig`, `nslookup` và `Resolve-DnsName` giúp trả lời câu hỏi “DNS server đã nói gì?”; để giải quyết hoàn chỉnh sự cố mạng, cần nối kết quả này với IP/routing, TCP, TLS, HTTP, log và trải nghiệm thực tế của người dùng.
