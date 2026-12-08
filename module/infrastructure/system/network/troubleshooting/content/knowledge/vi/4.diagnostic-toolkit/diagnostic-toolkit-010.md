# Kiểm tra phiên bản, quyền, không gian mạng và giới hạn của từng công cụ

Khi xử lý sự cố mạng, hai kỹ sư có thể cùng chạy `curl` hoặc `ping` mà nhận kết quả khác nhau dù đều cho rằng mình đang kiểm tra «cùng một hệ thống». Nguyên nhân không nhất thiết nằm ở dịch vụ: họ có thể dùng phiên bản công cụ khác nhau, thiếu quyền quan sát, đứng ở hai không gian mạng (network namespace) khác nhau, hoặc đang đo hai giao thức khác nhau. **Kết quả của một phép thử chỉ có giá trị khi biết rõ công cụ đã chạy ở đâu, với quyền gì, phiên bản nào và thực sự đo điều gì.**

Bài thuộc chương **Bộ công cụ** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là xây dựng thói quen kiểm tra điều kiện thực thi trước khi dùng `dig`, `ip`, `ping`, `traceroute`, `nc`, `ss`, `curl`, `openssl`, `tcpdump` hay công cụ tương đương để điều tra DNS, IP, routing, TCP, TLS và HTTP. Tư duy xuyên suốt là đo đạc, đối chiếu gói tin và log để khoanh vùng nguyên nhân; không thay đổi cấu hình theo phỏng đoán.

## 1. Bốn câu hỏi trước khi tin một phép đo

| Câu hỏi | Ví dụ cần ghi nhận | Vì sao ảnh hưởng kết luận? |
| --- | --- | --- |
| **Phiên bản và cách đóng gói** | `curl -V`, SSL backend, tính năng HTTP/2, HTTP/3; `nc` thuộc bản OpenBSD hay BusyBox | Các tùy chọn, mặc định và giao thức hỗ trợ có thể khác nhau |
| **Quyền thực thi** | User thường hay administrator/root; Linux capabilities; quyền đọc log, xem process, bắt gói | Không có quyền có thể làm thiếu dữ liệu hoặc khiến lệnh thất bại trước khi kiểm tra mạng |
| **Không gian mạng/vị trí quan sát** | Host, container, pod, VM, WSL, VPN; DNS resolver, route, proxy, interface | Cùng hostname nhưng nguồn gọi khác nhau có thể đi qua tuyến và DNS khác nhau |
| **Giới hạn phép đo** | `ping` thử ICMP, `nc` thử TCP, `curl` thử giao dịch HTTP; timeout mấy giây | Phép thử thành công ở tầng này không bảo đảm tầng khác thành công |

Ví dụ: `ping api.example.test` không nhận phản hồi, nhưng `curl https://api.example.test/health` trả HTTP 200. Kết luận đúng là **ICMP không phản hồi trong phép thử đó**, không phải «mất kết nối mạng». Ngược lại, TCP 443 kết nối thành công cũng chưa chứng minh chứng chỉ TLS hợp lệ hoặc ứng dụng đang xử lý yêu cầu đúng.

Trong các ví dụ bên dưới, `api.example.test` là hostname minh họa và `192.0.2.10` thuộc dải địa chỉ dành cho tài liệu, **không phải hệ thống đang hoạt động**. Thay bằng đích có quyền kiểm tra trước khi thực hành.

## 2. Kiểm tra phiên bản và tính năng trước khi chạy lệnh

### 2.1. Trên Linux

~~~bash
# Tìm chương trình sẽ được shell gọi; "type -a" còn cho thấy alias/hàm nếu có.
command -v curl
type -a curl
command -v dig
command -v ip
command -v nc
command -v tcpdump

# Xem phiên bản / tùy chọn khả dụng ở các bản phổ biến.
curl -V
openssl version -a
dig -v
ip -V
ss -V
tcpdump --version

# Xem hướng dẫn thực tế của chương trình đang cài:
nc -h
traceroute --help
~~~

Không phải máy nào cũng cài đủ các công cụ. Hệ thống tối giản có thể dùng BusyBox (`busybox nc`, `busybox nslookup`) với tập tùy chọn nhỏ hơn bản GNU/OpenBSD/BIND; container ứng dụng thậm chí không có shell. Khi `command -v` không tìm thấy lệnh, đó là **thiếu công cụ**, không chứng minh DNS, TCP hay máy chủ đích bị lỗi.

Đặc biệt với `curl -V`, đọc các trường như **version, SSL backend, protocols, features**. Một bản `curl` dùng Schannel (Windows) có thể dựa trên kho chứng chỉ của hệ điều hành, trong khi bản dùng OpenSSL có thể dùng một kho CA/cấu hình khác. `--http2` và `--http3` chỉ có ý nghĩa khi bản build và thư viện hỗ trợ tính năng tương ứng; nên kiểm tra cả thông báo lỗi nếu giao thức yêu cầu chưa được hỗ trợ. Một bản `curl` mới hơn không tự động chứng minh có đủ mọi tính năng.

### 2.2. Trên Windows và PowerShell

~~~powershell
# Xem PowerShell và cách phân giải tên lệnh:
$PSVersionTable.PSVersion
Get-Command curl, curl.exe, Resolve-DnsName, Test-NetConnection -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source, Version

# Gọi rõ ứng dụng curl.exe nếu có:
curl.exe --version
where.exe curl
~~~

**Bẫy thường gặp:** trong Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`, không phải `curl.exe`; tham số `-v`, `-k` và kiểu hiển thị lỗi vì thế khác nhau. PowerShell 7 và các môi trường khác có thể thay đổi cách ánh xạ tên lệnh. Hãy dựa vào `Get-Command` ở **chính phiên shell đang chạy**.

`Resolve-DnsName` và `Test-NetConnection` là cmdlet sẵn có trên các môi trường Windows phù hợp; đừng mặc nhiên giả định chúng tồn tại trong PowerShell trên Linux hoặc trong mọi image Windows tối giản. Khi ghi nhận lỗi «command not found», xác minh hệ điều hành, shell, module và PATH trước khi quy trách nhiệm cho mạng.

### 2.3. Nhận diện khác biệt cú pháp có ảnh hưởng đến kết quả

| Lệnh/nhóm | Điều cần xác minh | Ví dụ sai lầm dễ gặp |
| --- | --- | --- |
| `nc` / `netcat` | Phiên bản OpenBSD, GNU, Nmap Ncat hay BusyBox; tùy chọn `-z`, `-w`, `-v` có được hỗ trợ không | Copy một lệnh từ máy khác rồi nhầm lỗi «invalid option» với kết nối thất bại |
| `ping` | Linux iputils, BusyBox hay Windows; ý nghĩa `-c`, `-n`, `-W` khác nhau | Dùng `ping -c 4` trên Windows theo cú pháp Linux |
| `traceroute` / `tracert` | Kiểu gói probe (UDP, ICMP hoặc TCP), quyền và timeout | Thấy dấu `*` rồi kết luận router làm rơi lưu lượng HTTPS |
| `openssl` | Phiên bản, provider/CA mặc định, hỗ trợ tham số | So sánh log TLS của OpenSSL và Schannel như thể cùng chính sách xác minh |
| `curl` | SSL backend, proxy từ môi trường, HTTP version, redirect và CA bundle | Kết luận lỗi origin trong khi lệnh thực tế đi qua proxy |
| `tcpdump` | Phiên bản/libpcap, interface, filter và quyền capture | Bắt `eth0` trên host nhưng luồng thật ở pod/veth khác |

**Nguyên tắc:** một công thức lệnh chép từ tài liệu chỉ là điểm bắt đầu. Chạy `--help` hoặc xem man page của **đúng binary hiện diện** để xác nhận ý nghĩa tùy chọn trước khi dùng kết quả làm bằng chứng.

## 3. Quyền: lệnh thất bại hay hệ thống mạng thất bại?

Các lệnh đọc cấu hình thường dùng được bằng tài khoản thường; lệnh bắt gói, truy cập process khác hoặc xem trạng thái firewall có thể bị giới hạn. Trên Linux, **root và Linux capabilities không hoàn toàn đồng nghĩa**: process mang UID 0 trong container vẫn có thể thiếu `CAP_NET_RAW` hoặc `CAP_NET_ADMIN`.

~~~bash
# Kiểm tra danh tính và namespace hiện tại (đều là thao tác đọc):
id
whoami
readlink /proc/self/ns/net

# Các phép đo thường không cần quyền quản trị:
ip -br address
ip route
ip route get 192.0.2.10
ss -ltn

# Quan sát process gắn với socket có thể không đầy đủ nếu thiếu quyền:
ss -ltnp

# Kiểm tra khả năng quan sát gói tin; giới hạn số lượng gói:
sudo tcpdump -ni any -c 20 'host 192.0.2.10 and tcp port 443'
~~~

`sudo` trong ví dụ cuối chỉ phù hợp khi người thực hiện có quyền quản trị/thu thập lưu lượng tại máy đó. Lệnh `tcpdump` cần quyền mở raw packet socket và có thể bị chặn bởi capability hoặc policy của container. Việc cấp thêm capabilities hay thay đổi chính sách bảo mật là **một quyết định vận hành riêng**, không phải bước mặc định để «sửa» phép đo.

| Công cụ/hành động | Quyền hay gặp | Cách hiểu kết quả |
| --- | --- | --- |
| `dig`, `curl`, `openssl s_client` | Thường không yêu cầu root, nhưng bị chi phối bởi policy egress/proxy | Không giải quyết được tên hay kết nối thì vẫn phải xác nhận công cụ đã chạy được |
| `ip addr`, `ip route`, `ss -ltn` | Thường đọc được với user thường | Phản ánh namespace hiện tại; có thể không thấy mọi thông tin process |
| `ss -ltnp` | Quyền xem thông tin process/socket khác có thể bị hạn chế | Thiếu tên process/PID **không chứng minh** không có process listen |
| `ping` | Phụ thuộc cấu hình ICMP socket, quyền và Linux capabilities | Lỗi «Operation not permitted» khác với việc không nhận ICMP reply |
| `tcpdump` / Wireshark capture | Quyền capture/interface, thường qua root hoặc cơ chế cấp quyền riêng | «Permission denied» cho biết thiếu quyền bắt gói, chưa nói gì về gói của dịch vụ |
| Đọc log hệ thống, firewall, journal | Có thể yêu cầu quyền theo nhóm/role | Không thấy log có thể vì thiếu quyền, filter sai hoặc quan sát sai máy |

Không dùng `chmod 777`, tắt SELinux, vô hiệu hóa firewall hay tắt cơ chế bảo vệ chỉ để chạy lệnh chẩn đoán. Trước tiên xác định quyền thiếu, hỏi đúng người quản trị cấp quyền **tối thiểu theo chính sách** hoặc dùng log/telemetry có sẵn. Với packet capture, lọc theo host/cổng và giới hạn số gói/thời gian để giảm dữ liệu nhạy cảm.

Trong Kubernetes, quyền `kubectl get` hoặc `kubectl exec` là quyền **RBAC của người gọi**, khác với quyền Linux của process chạy trong pod. Có quyền vào pod không đảm bảo có quyền dùng `tcpdump` trong pod; container vẫn phải có binary và capability thích hợp.

## 4. Không gian mạng: đứng ở đâu để đo?

**Network namespace** của Linux tách biệt bảng interface, địa chỉ IP, bảng định tuyến, socket và một phần cấu hình mạng. Một container/pod có thể dùng namespace mạng khác host. Trong Kubernetes, các container thông thường trong cùng một pod chia sẻ network namespace, nhưng không nhất thiết cùng filesystem hoặc cùng các biến môi trường.

~~~mermaid
flowchart TB
    U["Laptop đang dùng VPN"] -->|DNS, route, proxy riêng| G["Gateway / API"]
    H["Host Linux"] -->|namespace host| G
    P["Pod / container"] -->|namespace của workload| G
    style U fill:#f5f5f5
    style H fill:#f5f5f5
    style P fill:#f5f5f5
~~~

Ba nguồn gọi trên có thể nhìn thấy **các IP DNS khác nhau, tuyến ra khác nhau, IP nguồn NAT khác nhau** và nhận chính sách truy cập khác nhau. Đo từ host không đủ để khẳng định luồng từ container thành công; đo từ laptop qua VPN không mô phỏng được egress của pod.

### 4.1. Bộ lệnh xác định điểm quan sát trên Linux

~~~bash
# Xác định namespace mạng của process shell hiện tại:
readlink /proc/self/ns/net

# Địa chỉ/interface, bảng route, tuyến dự kiến đến đích:
ip -br addr
ip route
ip route get 192.0.2.10

# Cấu hình resolver được mount vào môi trường thực thi:
cat /etc/resolv.conf

# Chỉ in TÊN biến môi trường proxy, tránh làm lộ URL có credential:
env | cut -d= -f1 | grep -Ei '^(http|https|all|no)_proxy$'
~~~

`readlink /proc/self/ns/net` thường cho chuỗi dạng `net:[402653xxxx]`; so sánh identifier giữa các process trên cùng host có thể giúp biết chúng có cùng namespace mạng không. Identifier này không phải IP và không có ý nghĩa so sánh xuyên host.

`ip route get` cho đường đi **kernel dự kiến chọn đối với truy vấn cụ thể**, không bảo đảm packet sẽ đến đích; policy routing theo nguồn/mark, NAT, VPN và service mesh có thể khiến luồng ứng dụng thật khác phép thử đơn giản. Tương tự, `/etc/resolv.conf` là dữ liệu cấu hình được gắn vào filesystem của process; nó **không hoàn toàn do network namespace quyết định**. Chỉ vào namespace bằng `nsenter -n` không tự động chuyển mount namespace, file resolver, environment hay cài đặt proxy của ứng dụng.

### 4.2. Đo trong container hoặc pod đang gặp lỗi

Nếu công cụ đã được cài trong workload và bạn có quyền đọc phù hợp:

~~~bash
# Docker: chạy kiểm tra từ bên trong đúng container:
docker exec <container> sh -c 'ip route; cat /etc/resolv.conf'

# Kubernetes: chỉ rõ namespace Kubernetes, pod, container:
kubectl exec -n <namespace> <pod> -c <container> -- sh -c 'ip route; cat /etc/resolv.conf'

# Linux host: xem các named network namespace được iproute2 quản lý:
ip netns list
~~~

`<container>`, `<namespace>` và `<pod>` là placeholder, **không dán nguyên xi vào shell**. Lệnh `ip netns list` chỉ liệt kê các **named namespace** được công cụ quản lý, không bảo đảm liệt kê mọi network namespace của container/pod. Nếu image tối giản không có `ip` hoặc `sh`, hãy dùng khả năng quan sát sẵn có của nền tảng hoặc một debug container được phép sử dụng; đừng thay đổi image production chỉ để thỏa ví dụ.

Trên Windows, dùng `Get-NetIPConfiguration`, `Get-NetRoute` và `Get-DnsClientServerAddress` trong đúng host/session được khảo sát. Với Windows + WSL2, Docker Desktop hoặc VPN, host và máy Linux ảo/container có thể có đường mạng khác nhau. Ghi tên môi trường khi so sánh, chẳng hạn «PowerShell trên host Windows» và «bash trong WSL2».

### 4.3. Bốn nguồn sai khác ngay cả khi cùng hostname

1. **DNS:** laptop dùng DNS của VPN, pod dùng CoreDNS, ứng dụng dùng DNS-over-HTTPS; `dig` và cơ chế phân giải của ứng dụng có thể không giống nhau.
2. **IP family:** `A` trả IPv4, `AAAA` trả IPv6; một máy ưu tiên IPv6 bị lỗi trong khi phép thử ép IPv4 thành công. Đối chiếu `curl -4` và `curl -6` khi bản build hỗ trợ.
3. **Proxy:** `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY`, `NO_PROXY` và chính sách trình duyệt có thể đưa lưu lượng qua tuyến khác. `curl -v` có thể cho biết có proxy đang được sử dụng; chú ý ẩn URL hoặc credential nhạy cảm trước khi chia sẻ.
4. **Service mesh/CDN/gateway:** HTTP response có thể do trung gian sinh ra; một `502` tại gateway không khẳng định DNS/TLS tới backend thành công.

## 5. Giới hạn: mỗi công cụ chỉ trả lời một nhóm câu hỏi

| Công cụ | Câu hỏi có thể kiểm tra | Không chứng minh được |
| --- | --- | --- |
| `dig` / `nslookup` / `Resolve-DnsName` | DNS resolver trả lời gì cho tên/bản ghi được hỏi | Ứng dụng dùng cùng cơ chế phân giải; IP/cổng tới được; HTTP hoạt động |
| `getent ahosts` (Linux) | Kết quả qua cơ chế phân giải tên NSS của hệ thống | Trình duyệt/ứng dụng chắc chắn dùng cùng cache hoặc DoH |
| `ip addr`, `ip route`, `ip route get` | Cấu hình interface/route và tuyến dự kiến | Firewall cho phép hay packet được đích nhận |
| `ping` | Có ICMP echo reply trong điều kiện thử | TCP 443, HTTPS hay ứng dụng thành công |
| `traceroute` / `tracert` / `mtr` | Phản hồi của các hop theo kiểu probe được chọn | Mọi hop có dấu `*` đều lỗi; đường ứng dụng thật luôn trùng đường probe |
| `nc` / `Test-NetConnection -Port` | Khả năng thiết lập kết nối TCP đến IP:port | TLS có tin cậy; API đúng nghiệp vụ; UDP hoạt động |
| `ss` / `netstat` | Socket và một số trạng thái cục bộ trong phạm vi đang xem | Client ở mạng khác truy cập được listener; LB route đúng |
| `openssl s_client` | TLS handshake và thông tin chứng chỉ tại endpoint/SNI được chọn | HTTP route, token/quyền hoặc backend đúng; xác minh CA thành công nếu chưa xem verify result |
| `curl` | Giao dịch được yêu cầu qua giao thức/bản build/cấu hình hiện có; mã HTTP, timing | Mọi IP và client khác đều hoạt động; gateway trả 200 thì nghiệp vụ chắc chắn đúng |
| `tcpdump` / Wireshark | Gói nhìn thấy tại interface và thời điểm capture | Không thấy gói nghĩa là toàn hệ thống không có traffic; nội dung HTTP luôn đọc được trong TLS |
| `journalctl` / log ứng dụng | Sự kiện mà thành phần đã ghi lại với mức log và quyền hiện có | Không có log nghĩa là không xảy ra sự kiện; timestamp các máy luôn đồng bộ |

### 5.1. DNS: công cụ có thể hỏi khác resolver của ứng dụng

~~~bash
# Phản hồi DNS trực tiếp theo cấu hình của dig:
dig api.example.test A
dig api.example.test AAAA

# So sánh cùng tên qua cơ chế phân giải NSS trên Linux:
getent ahosts api.example.test

# Chỉ thử TCP của giao thức DNS thay vì UDP khi có giả thuyết liên quan:
dig +tcp api.example.test A
~~~

`dig +short` tiện để lấy giá trị, nhưng che mất nhiều chi tiết như `rcode` và DNS flags; khi điều tra `NXDOMAIN`, `SERVFAIL` hoặc timeout, ưu tiên đầu ra đầy đủ. `dig +tcp` kiểm tra DNS-over-TCP cổng 53, **không phải** DNS-over-HTTPS. Nếu DNS query trả kết quả tốt, đó chỉ là bằng chứng cho **resolver và record của truy vấn đó**. Chưa chắc `/etc/hosts`, search suffix, trình duyệt DoH hoặc cache ứng dụng cho cùng kết quả.

### 5.2. Ping và traceroute: ICMP/traceroute là probe, không phải HTTPS

~~~bash
# Linux với iputils: gửi số gói giới hạn:
ping -c 4 api.example.test

# Traceroute trên Linux; tùy bản triển khai có thể dùng UDP theo mặc định:
traceroute api.example.test

# TCP connect mới trực tiếp kiểm tra cổng 443 (với nc hỗ trợ các flag này):
nc -vz -w 3 api.example.test 443
~~~

Trên Windows:

~~~powershell
ping -n 4 api.example.test
tracert api.example.test
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

ICMP có thể bị chặn hoặc giới hạn tốc độ. Các hop trong traceroute có thể không trả lời probe dù vẫn chuyển tiếp gói; lỗi tại hop trung gian chỉ có cơ sở nếu có thêm bằng chứng ảnh hưởng tới lưu lượng đích. Nếu `nc` dùng UDP hoặc probe khác TCP, phải ghi rõ chế độ đã chọn.

### 5.3. TCP, TLS và HTTP: kiểm tra theo thứ tự

~~~bash
# Kiểm tra TLS và SNI: đọc kết quả verify, không chỉ xem có certificate.
openssl s_client -connect api.example.test:443 \
  -servername api.example.test -verify_return_error

# Thử giao dịch HTTPS, giữ lại log kết nối và mã trạng thái:
curl -v --connect-timeout 5 --max-time 15 \
  -o /dev/null \
  -w 'ip=%{remote_ip} status=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s\n' \
  https://api.example.test/health
~~~

`openssl s_client` và `curl` có thể dùng CA trust store hoặc TLS backend khác nhau. Khi `s_client` in được chuỗi chứng chỉ nhưng báo **verify error**, không được coi xác minh TLS là thành công. Không dùng `curl -k` hay bỏ xác minh TLS như một cách sửa lỗi vận hành. Khi mã HTTP là `000`, thường chưa nhận được HTTP response: xem lỗi nguyên bản của `curl` trước khi suy luận.

Các mốc `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` là **thời điểm tính từ khi giao dịch bắt đầu**, không phải thời lượng riêng rẽ từng giai đoạn; kết quả cũng bị ảnh hưởng bởi reuse kết nối, proxy hoặc giao thức đang dùng. Chẳng hạn `time_starttransfer` lớn dù TLS sớm thành công hướng sang chờ server/upstream, nhưng chưa đủ xác định chính xác backend nào chậm.

`curl -I` gửi **HEAD**, không tương đương GET; `curl -L` theo redirect và có thể thử hostname/TLS mới. `curl --resolve api.example.test:443:192.0.2.10 https://api.example.test/health` dùng mapping tên → IP tạm thời cho kết nối được chỉ định, vẫn giữ hostname cho SNI và HTTP Host; nếu request đi qua HTTP proxy, proxy có thể tự thực hiện bước phân giải tên nên cách diễn giải thử nghiệm thay đổi. Chỉ định IP đúng, đã xác minh và ghi nhận rõ khi dùng kiểu phép thử này.

### 5.4. Bắt gói: «không thấy» không đồng nghĩa «không có»

~~~bash
# Kiểm tra các interface capture được công cụ nhìn thấy:
sudo tcpdump -D

# Thu tối đa 30 gói, chỉ những gói liên quan đích TCP 443:
sudo tcpdump -ni any -c 30 'host 192.0.2.10 and tcp port 443'
~~~

Nếu không có gói, hãy kiểm tra **đúng namespace, interface, IP sau NAT, port, thời gian capture, filter, quyền và traffic có thực sự được tạo ra**. Ví dụ filter `tcp port 443` không thấy QUIC dùng UDP 443. Trong mạng có TLS, phần lớn HTTP payload được mã hóa; packet capture thường giúp xem DNS, SYN/SYN-ACK/RST, TCP retransmission, TLS handshake và thời gian tương đối mà không đọc được nội dung HTTP.

Một công cụ quan sát khác như log của proxy/gateway có thể chỉ ra request ID hoặc mã `502/504`; log từ hai máy cần so thời điểm có ý thức về clock skew và timezone. Không lưu tràn lan packet capture chứa thông tin nhạy cảm.

## 6. Quy trình kiểm tra điều kiện đo trước khi chẩn đoán

~~~mermaid
flowchart TD
    A["Ghi nguồn gọi, đích, thời điểm, triệu chứng"] --> B{"Đúng môi trường/namespace?"}
    B -- "Chưa" --> B1["Đo lại tại nguồn phát sinh lỗi"]
    B -- "Rồi" --> C{"Binary/phiên bản/tính năng phù hợp?"}
    C -- "Chưa" --> C1["Xem PATH, alias, help và build features"]
    C -- "Rồi" --> D{"Đủ quyền để đo?"}
    D -- "Không" --> D1["Xác nhận giới hạn quyền; dùng telemetry được phép"]
    D -- "Có" --> E["Chọn phép đo đúng tầng, ghi timeout và tham số"]
    E --> F["Đối chiếu DNS → route/TCP → TLS → HTTP → log/packet"]
    F --> G["Nêu điều đã chứng minh và giả thuyết tiếp theo"]
~~~

Quy trình áp dụng thực tế:

1. **Mô tả giao dịch:** nguồn gọi nào, hostname nào, TCP hay UDP, port, URL/path, lúc nào, có proxy/CDN/VPN không.
2. **Chụp bối cảnh:** hệ điều hành, shell, container/pod/namespace, route, resolver, IP family, loại proxy; tránh chép giá trị credential vào báo cáo.
3. **Xác nhận công cụ:** đường dẫn binary, phiên bản/feature và cú pháp; phân biệt lỗi lệnh với lỗi kết nối.
4. **Xác nhận quyền:** nếu thiếu quyền bắt gói hoặc đọc socket, ghi rõ hạn chế; dùng log hoặc số liệu từ nơi có quyền thay thế.
5. **Đo tầng phù hợp:** DNS trước khi thử TCP theo hostname; TCP/UDP phù hợp trước khi kết luận về TLS; HTTP status và log mới cho biết phản hồi ứng dụng.
6. **Lập đối chứng:** cùng đích, cùng method/cổng, từ một nguồn hoạt động và một nguồn lỗi; nếu khác source, ghi rõ chính khác biệt đó là giả thuyết đang kiểm tra.

## 7. Tình huống thực hành

### Tình huống A — «Máy A lỗi mạng vì curl báo không có tham số»

Trên Windows PowerShell 5.1, kỹ sư gõ `curl -k https://api.example.test` và nhận thông báo tham số không hợp lệ. `Get-Command curl` xác nhận `curl` là alias của `Invoke-WebRequest`. Chạy `curl.exe --version` để xác định binary thật, rồi dùng cú pháp đúng với công cụ cần đo.

**Phân loại:** đây là lỗi môi trường/cách gọi lệnh, **chưa phải bằng chứng lỗi TLS hay DNS**. Nếu mục tiêu là đánh giá chứng chỉ, vẫn phải sử dụng xác minh TLS; không lấy `-k` làm cấu hình khắc phục.

### Tình huống B — «Host truy cập được, pod không»

Host Linux chạy `curl` trả HTTP 200; ứng dụng trong pod báo DNS timeout. `readlink /proc/self/ns/net` và `/etc/resolv.conf` cho thấy pod dùng network namespace và resolver khác host. Kiểm tra lại từ **chính pod** (hoặc telemetry trong cùng môi trường) xác nhận truy vấn đến resolver của pod không có phản hồi.

**Phân loại:** bằng chứng hướng về phân giải tên/đường đi tới resolver của pod. TCP 443 thành công ở host **không chứng minh** egress của pod bình thường. Kiểm tra CoreDNS, DNS policy, NetworkPolicy và log của thành phần liên quan theo quyền được cấp; chưa đổi cấu hình vội.

### Tình huống C — «TCP port mở, HTTPS vẫn bị chặn»

`Test-NetConnection -Port 443` thành công, nhưng `curl.exe -v` cho lỗi `certificate verify failed`. Xem build SSL backend, kho CA của client, tên trong SAN, ngày hiệu lực, SNI và đồng hồ máy.

**Phân loại:** TCP đã kết nối ở phép thử đó; lỗi quan sát nằm ở **TLS/xác minh danh tính**. Không kết luận «mạng vẫn lỗi» chung chung và không tắt kiểm tra chứng chỉ làm giải pháp.

### Tình huống D — «Không thấy packet trên host, vậy ứng dụng không gửi»

Kỹ sư bắt gói `tcpdump -i eth0 tcp port 443` ở host nhưng không thấy dữ liệu. Ứng dụng chạy trong pod và sử dụng HTTP/3 qua UDP 443. Interface, namespace **và transport filter** đều cần kiểm tra lại trước khi kết luận.

**Phân loại:** capture thiếu bằng chứng, chưa thể khẳng định ứng dụng không gửi. Đo tại đúng namespace/interface, lọc cả UDP khi phù hợp, kiểm tra thời điểm phát request và quyền capture.

## 8. Bài tập tự đánh giá

Cho từng nhận định, hãy xác định kết luận nào có thể đưa ra và cần kiểm tra tiếp điều gì.

| Quan sát | Kết luận có căn cứ | Việc nên làm tiếp |
| --- | --- | --- |
| `curl` không có trên image tối giản | Thiếu binary ở môi trường đo | Dùng telemetry/debug tool được phép; chưa kết luận mạng hỏng |
| `ss -ltnp` không hiển thị PID khi chạy user thường | Thông tin process có thể bị giới hạn quyền | Kiểm tra socket bằng `ss -ltn` và xin log/quyền đọc thích hợp |
| `dig` trả A record, ứng dụng báo `Could not resolve host` | Resolver của `dig` đáp ứng; đường phân giải của ứng dụng chưa được chứng minh | Kiểm tra NSS, `/etc/hosts`, DoH, proxy, namespace và nguồn gọi |
| Ping timeout nhưng HTTPS trả HTTP 200 | ICMP không phản hồi; giao dịch HTTPS đã nhận HTTP response | Nếu ứng dụng vẫn lỗi, kiểm tra status/body và nghiệp vụ |
| TCP 443 thành công, `s_client` báo hostname mismatch | TCP được, TLS xác minh tên thất bại | Kiểm tra SNI, SAN, virtual host và chứng chỉ được cấp |
| `tcpdump` trên host không thấy SYN của pod | Capture chưa thấy SYN ở interface/filter đó | Xác nhận namespace, veth, NAT, thời gian, filter và quyền |

Một **phiếu ghi nhận tối thiểu** cho mỗi phép thử nên có:

~~~text
Thời gian / timezone:
Nguồn gọi: host | VM | container | pod | WSL | VPN
OS / shell:
Công cụ + binary path + phiên bản / tính năng liên quan:
User / quyền capture hoặc đọc log:
Network namespace / interface / route / resolver / proxy (nếu liên quan):
Đích: hostname, IP thực tế, port, giao thức, URL/method:
Lệnh + tham số + timeout (ẩn token/credential):
Kết quả nguyên văn + HTTP status / request ID / log / packet nếu có:
Điều đã xác nhận:
Điều còn chưa biết và phép thử tiếp theo:
~~~

## 9. Ghi nhớ

Sự cố mạng có thể **biểu hiện giống nhau nhưng cơ chế khác nhau**; công cụ cũng có thể gây hiểu nhầm nếu chạy sai môi trường. Trước khi nói «DNS tốt», «cổng mở» hay «không có gói tin», hãy trả lời đầy đủ: **tốt đối với resolver nào; mở từ nguồn nào đến IP:port nào; không thấy gói ở interface/namespace/filter nào; công cụ có đủ phiên bản, tính năng và quyền để quan sát không?** Khi nêu rõ giới hạn chứng cứ và kiểm tra từ đúng vị trí phát sinh lỗi, việc chẩn đoán DNS, IP/routing, TCP, TLS và HTTP sẽ chính xác và có thể lặp lại hơn.
