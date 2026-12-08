# Nhận diện dịch vụ chỉ bind vào loopback hoặc sai địa chỉ

## 1. Khi ứng dụng chạy trên máy chủ nhưng máy khác không truy cập được

Giả sử một API báo “started successfully”, trên chính máy chủ mở `http://localhost:8080/health` trả `200 OK`. Tuy nhiên, máy cùng LAN truy cập `http://192.0.2.10:8080/health` bị từ chối kết nối. Có thể API đang **chỉ lắng nghe trên địa chỉ loopback** `127.0.0.1` hoặc `::1`; cũng có thể API bind đúng địa chỉ nhưng firewall, NAT, container networking hay tuyến đường ngăn lưu lượng. “Process đang chạy” và “đã mở cổng cho đúng địa chỉ nguồn/đích” là hai khẳng định khác nhau.

Trong module **NETWORK_TROUBLESHOOTING**, mục tiêu là khoanh vùng theo bằng chứng, đi từ triệu chứng và phạm vi ảnh hưởng qua IP/routing, DNS, TCP, TLS đến HTTP. Chủ đề **Cấu hình IP** này tập trung vào cách xác định **socket của dịch vụ lắng nghe trên địa chỉ cục bộ nào**, từ đó phân biệt lỗi bind với lỗi firewall, route hoặc ứng dụng.

Sau bài học, bạn có thể:

1. Phân biệt `127.0.0.1`, `::1`, địa chỉ NIC cụ thể, `0.0.0.0` và `::` khi dùng làm địa chỉ bind.
2. Dùng `ss`/`lsof` trên Linux hoặc `Get-NetTCPConnection`/`netstat` trên Windows để xác minh process, giao thức, local address và local port.
3. Thiết kế phép thử từ chính máy chủ, từ máy khác và từ đúng không gian mạng container/VM, thay vì chỉ tin `curl localhost`.
4. Nhận biết các tình huống IPv4/IPv6, DNS, reverse proxy, container, nhiều NIC và IP thay đổi khiến lỗi bind dễ bị bỏ sót.
5. Viết kết luận có mức chắc chắn, gắn số liệu cùng thời điểm và đề xuất cách sửa có kiểm soát.

> **Lưu ý về ví dụ:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là các dải địa chỉ dành cho tài liệu. Trong môi trường thật phải thay bằng địa chỉ hợp lệ của chính máy/dịch vụ được phép kiểm thử. Tên miền `app.example.test` cũng chỉ là tên minh họa.

## 2. Socket listen không đồng nghĩa với địa chỉ client dùng để kết nối

Khi dịch vụ TCP được khởi chạy, chương trình thường:

1. Tạo socket đúng họ địa chỉ **IPv4 hoặc IPv6**.
2. Gắn socket với một **local address** và **port** bằng thao tác tương đương `bind()`.
3. Đưa socket TCP vào trạng thái **LISTEN** rồi nhận kết nối đến bằng `accept()`.

Ở phía client, mỗi kết nối cũng có một **địa chỉ đích và cổng đích**. Kết nối có thể đi vào dịch vụ khi địa chỉ đích của gói đến phù hợp với socket listen, cùng các điều kiện về không gian mạng, route, firewall và chính sách khác.

~~~mermaid
flowchart LR
    C["Máy khách<br/>192.0.2.20"] -->|"TCP đến 192.0.2.10:8080"| N["NIC máy chủ<br/>192.0.2.10"]
    N --> L{"Socket dịch vụ đang listen ở đâu?"}
    L -->|"127.0.0.1:8080"| X["Chỉ nhận kết nối đến loopback<br/>trong cùng network namespace"]
    L -->|"192.0.2.10:8080"| Y["Phù hợp địa chỉ đích này"]
    L -->|"0.0.0.0:8080"| Z["Phù hợp địa chỉ IPv4 cục bộ"]
    Y --> F["Còn phải qua chính sách mạng,<br/>TCP và xử lý ứng dụng"]
    Z --> F
~~~

Trạng thái **LISTEN** là trạng thái của socket TCP; **UDP không có bắt tay kết nối và không có trạng thái LISTEN theo cùng nghĩa**. Công cụ kiểm tra UDP phải xem socket đang bound vào địa chỉ/cổng nào và kiểm thử bằng bản tin UDP thực tế.

### 2.1. Bảng ý nghĩa địa chỉ bind

| Địa chỉ dùng để bind | Ý nghĩa thông thường | Ai có thể tới được, xét riêng phạm vi địa chỉ? |
| --- | --- | --- |
| `127.0.0.1:8080` | Loopback IPv4 trong network namespace của process | Client ở **cùng namespace** kết nối tới loopback đó; máy khác không thể dùng IP NIC để vào socket chỉ bind loopback |
| `::1:8080` | Loopback IPv6 | Client trong cùng namespace dùng IPv6 loopback; không mặc định phục vụ IPv4 |
| `192.0.2.10:8080` | Một địa chỉ IPv4 cụ thể của host trong ví dụ | Kết nối có đích `192.0.2.10:8080` nếu IP thực sự thuộc host, route/firewall cho phép và service còn chạy |
| `0.0.0.0:8080` | Wildcard IPv4: lắng nghe trên các địa chỉ IPv4 cục bộ phù hợp | Có thể nhận qua loopback IPv4 và các IPv4 NIC; **không đồng nghĩa cổng tự mở trên Internet** |
| `[::]:8080` | Wildcard IPv6 | Lắng nghe các IPv6 cục bộ; có nhận IPv4 qua IPv4-mapped address hay không tùy cấu hình socket/nền tảng |
| `[2001:db8::10]:8080` | Một địa chỉ IPv6 cụ thể | Chỉ đích IPv6 tương ứng; kiểm tra phạm vi địa chỉ và route thực tế |

**Hai điều dễ nhầm:**

- `0.0.0.0` dùng làm **địa chỉ bind wildcard**, không phải địa chỉ đích mà người dùng ở máy khác nên gõ. Với client, hãy dùng **IP thật của server hoặc hostname** được phân giải phù hợp.
- “Bind vào tất cả địa chỉ” chỉ nói về **các địa chỉ cục bộ mà socket có thể nhận**, không vượt qua firewall, NAT, ACL, policy cloud, cấu hình reverse proxy hay phân quyền ứng dụng.

`127.0.0.0/8` là dải loopback IPv4; `127.0.0.1` là địa chỉ dùng phổ biến. `::1` là loopback IPv6. Trong mạng có namespace/container, “localhost” luôn chỉ **namespace đang chạy client**, không tự động chỉ host vật lý hay container khác.

### 2.2. Bind cụ thể không có nghĩa là chỉ chấp nhận một client

Ví dụ server bind vào `192.0.2.10:8080` nghĩa là nó phục vụ các gói **đến địa chỉ đích 192.0.2.10:8080** trên host đó, từ nhiều địa chỉ nguồn khác nhau nếu chính sách cho phép. Đây **không phải** giới hạn rằng client phải có IP `192.0.2.10`.

Trên máy nhiều NIC, dịch vụ bind vào `192.0.2.10` có thể không lắng nghe trên `198.51.100.10` dù cả hai là IP của cùng một máy. Nếu DNS hoặc load balancer dẫn client tới địa chỉ thứ hai, lỗi bind rất dễ bị hiểu thành “mạng lúc được lúc không”.

### 2.3. Phân biệt listen address với địa chỉ source/outbound

Địa chỉ **bind listener** quyết định các địa chỉ đích mà socket nhận kết nối vào. Địa chỉ **source của kết nối đi ra** có thể được chọn theo route, policy routing, NAT hoặc quy định của ứng dụng. Vì vậy `ss -ltnp` trả lời “dịch vụ đang listen ở đâu?”, còn lệnh xem route/flow mới giúp trả lời “phản hồi đi đường nào?”. Không suy từ một listener rằng chiều về đã đúng.

## 3. Năm quan sát giúp xác định đúng miền lỗi

Với một API TCP/8080 bị lỗi từ máy khác, thu năm bằng chứng sau **cùng khoảng thời gian**:

| Quan sát | Câu hỏi thực sự được trả lời |
| --- | --- |
| Danh sách IP trên host | IP mà client đang gọi có thuộc **host/namespace dịch vụ** hay không? |
| Bảng TCP listener và PID/process | Socket `LISTEN` đang gắn với địa chỉ/cổng/giao thức nào, thuộc tiến trình nào? |
| Gọi từ server tới `127.0.0.1`, `::1`, IP NIC | Dịch vụ có hoạt động trên từng **địa chỉ đích cục bộ** không? |
| Gọi từ **máy khác** tới IP NIC và đúng cổng | Có đạt được kết nối qua LAN/VPN/WAN theo đường đi thực tế không? |
| Log, packet capture hoặc firewall flow | SYN tới host chưa; bị từ chối, timeout hay đã bắt tay TCP và lỗi ở tầng tiếp theo? |

Không chạy các phép đo vào **lúc bình thường** rồi kết luận về lỗi chập chờn lúc cao điểm. Với dịch vụ có nhiều replica, cần kiểm tra **từng instance** hoặc bổ sung dữ liệu load balancer để biết client đã đến instance nào.

### 3.1. Dấu hiệu điển hình của loopback-only

Ví dụ một dịch vụ có kết quả giả định:

~~~text
ss -ltnp trên server:
LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("api",pid=2140,fd=8))

curl http://127.0.0.1:8080/health         -> HTTP 200
curl http://192.0.2.10:8080/health        -> Connection refused
curl từ PC khác tới 192.0.2.10:8080       -> Connection refused
~~~

Nhìn bảng socket, ta đã có bằng chứng mạnh: **không thấy listener TCP/8080 ở `192.0.2.10` hoặc wildcard IPv4 trong namespace được đo**. Kết quả truy cập loopback thành công củng cố giả thuyết dịch vụ chỉ bind loopback.

Tuy nhiên, việc chỉ thấy một dòng trên server có thể chưa đủ nếu còn container/namespace khác, một reverse proxy ở cổng khác hoặc firewall/NAT chuyển lưu lượng. Báo cáo cần xác định process và đường truy cập **được thiết kế**; có hệ thống **cố ý** để backend listen loopback và chỉ mở reverse proxy ra ngoài.

### 3.2. Dấu hiệu có thể không phải lỗi bind

Nếu bảng socket có `0.0.0.0:8080`, cả `curl 127.0.0.1:8080` và `curl 192.0.2.10:8080` **trên server** đều thành công, nhưng máy khách từ xa vẫn timeout, hãy ưu tiên điều tra: firewall trên server, ACL/VLAN, route, VPN/NAT, cloud security group, port mapping hoặc đường phản hồi. Listener wildcard đã được quan sát, nên giả thuyết “chỉ bind loopback” ít phù hợp hơn trong phạm vi phép đo.

## 4. Linux: xác định IP, listener, process và log

### 4.1. Xác nhận địa chỉ IP của interface

~~~bash
# Các địa chỉ IPv4 và IPv6 trên các interface
ip -br -4 addr
ip -br -6 addr

# Interface và trạng thái link
ip -br link

# Kiểm tra route cho một địa chỉ client mẫu
ip route get 192.0.2.20
~~~

Lệnh `ip route get` giúp xem lựa chọn route đi tới **client** trong ngữ cảnh hiện tại; nếu có policy routing, VRF, container hoặc nhiều bảng route, cần xem thêm quy tắc tương ứng. Một địa chỉ xuất hiện trên host vật lý chưa chắc có trong network namespace của process đang chạy trong container.

Không dùng kết quả `ip route get` để suy khẳng định service đang listen ở IP đó; đó là hai thành phần khác nhau.

### 4.2. Kiểm tra socket TCP đang LISTEN

~~~bash
# Liệt kê TCP listener, địa chỉ/port dạng số, tiến trình nếu đủ quyền
sudo ss -ltnp

# Lọc thủ công cổng ví dụ, giữ cột local address
sudo ss -ltnp | grep ':8080'

# Một công cụ khác cho TCP listener
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Giải thích tham số `ss`:

- `-l`: chỉ socket đang listen (với TCP).
- `-t`: TCP; dùng `-u` cho UDP.
- `-n`: không phân giải tên hay dịch vụ, tránh nhầm số cổng.
- `-p`: process/PID khi có quyền xem thông tin.

Ví dụ kết quả giả định:

~~~text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      511    127.0.0.1:8080       0.0.0.0:*      users:(("api",pid=2140,fd=8))
LISTEN 0      128    0.0.0.0:9090         0.0.0.0:*      users:(("metrics",pid=2250,fd=3))
LISTEN 0      128    [::1]:7070          [::]:*         users:(("worker",pid=2300,fd=7))
~~~

Ở đây **API:8080** lắng nghe loopback IPv4; **metrics:9090** có wildcard IPv4; **worker:7070** lắng nghe loopback IPv6. Hãy đối chiếu **đúng PID và đúng cổng mà client dùng**. Lưu ý cột `Peer Address:Port` với listener thường là wildcard, không phải tập khách hàng được cho phép.

`ss` có thể hiển thị `*:8080`, `0.0.0.0:8080` hoặc `[::]:8080` tùy phiên bản và họ socket. Nếu process không hiện dù socket có thật, có thể do quyền hoặc namespace; không kết luận “không có chủ sở hữu”.

**Không nhầm `ESTAB`, `TIME-WAIT` hoặc socket kết nối ra với `LISTEN`.** Một dòng `192.0.2.10:53412 -> 198.51.100.20:443 ESTAB` là kết nối **đi ra**, không phải API nghe cổng 53412.

### 4.3. UDP: kiểm tra socket bound, không tìm LISTEN

~~~bash
# UDP socket, ví dụ DNS/service discovery
sudo ss -lunp

# Tìm socket UDP có local port 5353
sudo ss -lunp | grep ':5353'
~~~

UDP không bắt tay 3 chiều nên có thể thấy socket `UNCONN` thay vì `LISTEN`. Gói UDP gửi đi không nhận phản hồi không đủ nói socket server bind sai: có thể ứng dụng không trả lời, firewall chặn hoặc định tuyến/hướng về sai. Cần xem capture hoặc log ứng dụng.

### 4.4. Tìm cấu hình và log khởi động của đúng dịch vụ

Sau khi biết process/PID, đối chiếu cấu hình service mà bạn có quyền xem. Một số dịch vụ nhận `--host`, `--bind`, `--listen`, biến môi trường hoặc dòng cấu hình tương tự. Ví dụ cú pháp **minh họa**, không phải cấu hình chung:

~~~text
listen_address = "127.0.0.1"
listen_port    = 8080
~~~

Hoặc nhật ký:

~~~text
INFO API server listening on http://127.0.0.1:8080
ERROR bind 192.0.2.99:8080: cannot assign requested address
ERROR bind 0.0.0.0:8080: address already in use
~~~

`Cannot assign requested address` thường cho thấy tiến trình cố bind vào địa chỉ **không sẵn có trong namespace tại thời điểm khởi động**, ví dụ IP VPN chưa được gán, địa chỉ cấu hình cũ hoặc interface bị chuyển. `Address already in use` cho thấy cổng/địa chỉ tương ứng đã bị socket khác chiếm theo quy tắc của hệ điều hành; không phải bằng chứng firewall chặn. Cần kiểm tra listener và process thực tế, không chỉ đọc log “service started”.

Với systemd (nếu hệ thống dùng), một lệnh quan sát log:

~~~bash
# Thay tên bằng unit dịch vụ được phép điều tra
journalctl -u api.service --since "30 minutes ago" --no-pager
~~~

Một số dịch vụ dùng **socket activation**: systemd hoặc process khác sở hữu listener trước rồi chuyển file descriptor cho ứng dụng. Khi đó tên process hiển thị trong `ss` và cấu hình bind của ứng dụng có thể không trùng trực tiếp; cần kiểm tra unit socket/service và đường kích hoạt.

## 5. Windows: phân biệt loopback, IP NIC và wildcard

### 5.1. Xem IP và TCP listener bằng PowerShell

~~~powershell
# Các IPv4/IPv6 trên host, gồm cả adapter ảo nếu có
Get-NetIPAddress |
    Select-Object InterfaceAlias, AddressFamily, IPAddress, PrefixLength

# Cấu hình IP/gateway/DNS trên từng interface
Get-NetIPConfiguration

# TCP listener ở cổng 8080
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
~~~

Ví dụ kết quả giả định:

~~~text
LocalAddress LocalPort State  OwningProcess
------------ --------- ----- -------------
127.0.0.1         8080 Listen         4120
~~~

Đây là bằng chứng server chỉ tạo listener IPv4 **ở loopback** trên cổng ví dụ (nếu không còn listener ở namespace/container khác hoặc giao thức khác). Muốn xác định tiến trình:

~~~powershell
$connections = Get-NetTCPConnection -LocalPort 8080 -State Listen
$connections | ForEach-Object {
    Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
}
~~~

Trên các máy nhiều process, mapping PID theo từng thời điểm có thể thay đổi khi ứng dụng restart. Thu listener, PID và log trong cùng cửa sổ; nếu không đủ quyền đọc thông tin process, ghi rõ giới hạn đó.

### 5.2. Phương án netstat và UDP

~~~powershell
# Quan sát địa chỉ/port/PID, tìm dòng LISTENING thật
netstat -ano -p tcp | findstr :8080

# UDP endpoint không có trạng thái TCP LISTENING
Get-NetUDPEndpoint -LocalPort 5353 |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

`findstr :8080` cũng có thể khớp **remote port** trong một dòng kết nối; cần đọc đúng cột `Local Address` và `State`. `netstat` không trả lời process đang phục vụ HTTP đúng nghiệp vụ hay không, chỉ giúp xem socket.

### 5.3. Thử đúng địa chỉ và cổng

~~~powershell
# Trên chính Windows server: thử loopback IPv4
curl.exe --noproxy "*" -v http://127.0.0.1:8080/health

# Trên server: thử IP NIC thật (địa chỉ minh họa)
curl.exe --noproxy "*" -v http://192.0.2.10:8080/health

# Trên client khác, thử TCP cổng dịch vụ
Test-NetConnection -ComputerName 192.0.2.10 -Port 8080
~~~

`Test-NetConnection` kiểm tra khả năng lập kết nối TCP đến địa chỉ/cổng đã chỉ định; nếu thành công **chưa chứng minh HTTP/TLS/app đúng**. `curl.exe` thường hiển thị lỗi cụ thể hơn và thực hiện yêu cầu HTTP thật. Tùy ứng dụng, endpoint `/health` có thể chỉ kiểm tra phần rất nhỏ; cần thử thêm thao tác lỗi với điều kiện phù hợp.

Tham số `--noproxy "*"` tránh việc phép thử curl vô tình đi qua HTTP proxy cấu hình trong môi trường; khi **hệ thống được thiết kế phải dùng proxy**, hãy ghi rõ sự khác biệt và thực hiện thêm phép thử theo đường proxy thật. Tránh đánh đồng phép đo bỏ proxy với trải nghiệm của client qua proxy.

Không vội sửa Windows Firewall vì từ xa kết nối thất bại. Trước hết chứng minh process lắng nghe ở **đúng địa chỉ đích** và xác nhận firewall log/flow nếu cần.

## 6. Ma trận kiểm thử: từ localhost đến máy khách thật

Giả sử **server A** sở hữu IP `192.0.2.10`, cổng ứng dụng TCP/8080; **client B** có IP `192.0.2.20`. Hãy đo theo thứ tự:

1. **Trên A**, kiểm tra listener và process cho cổng 8080.
2. **Trên A**, thử `127.0.0.1:8080`.
3. **Trên A**, thử `192.0.2.10:8080`.
4. **Trên B**, thử `192.0.2.10:8080`.
5. Nếu TCP kết nối được, kiểm tra HTTP/TLS/ứng dụng đúng endpoint và đối chiếu log.

Các ví dụ kết quả cần hiểu:

| Listener thấy trên A | A → loopback | A → IP NIC | B → IP NIC | Hướng điều tra |
| --- | --- | --- | --- | --- |
| `127.0.0.1:8080` | Thành công | Không kết nối | Không kết nối | **Loopback-only** là giả thuyết mạnh. Kiểm tra thiết kế có reverse proxy/forwarder hay không |
| `192.0.2.10:8080` | Có thể thất bại | Thành công | Thành công | Bind theo NIC phù hợp; kiểm tra các tầng ứng dụng nếu vẫn lỗi |
| `192.0.2.10:8080` | Có thể thất bại | Thành công | Timeout | Listener phù hợp; điều tra firewall/ACL/route/NAT/hướng về |
| `0.0.0.0:8080` | Thành công | Thành công | Không kết nối | Kiểm tra lọc/route/các miền mạng, và xác minh không có tiến trình khác/đường chuyển tiếp gây nhiễu |
| Không có TCP LISTEN cổng 8080 | Thất bại | Thất bại | Thất bại | Dịch vụ chưa khởi chạy listener, sai cổng/giao thức, crash hoặc chạy trong namespace khác |
| `[::1]:8080` | IPv4 có thể thất bại | IPv4 thất bại | IPv4 thất bại | Kiểm tra IPv6 loopback và cấu hình bind IPv4/IPv6 |

Các kết quả là **mẫu minh họa khi không có proxy/NAT đặc biệt**. Không suy ra phương trình tuyệt đối từ bảng: firewall cục bộ cũng có thể chặn thử nghiệm ngay trên server, dịch vụ có thể trả lỗi HTTP dù TCP kết nối được, hoặc môi trường có redirect/reverse proxy.

### 6.1. Đọc thông báo lỗi đúng tầng

- **Connection refused**: có một thành phần từ chối kết nối (thường TCP RST), ví dụ không có listener cho địa chỉ/cổng hoặc chính sách chủ động reject. Không thể khẳng định luôn do bind.
- **Connection timed out**: client không hoàn tất giao dịch trong thời gian chờ; có thể gói bị drop, không có route hoặc phản hồi không tới. Không đủ bằng chứng để chỉ định firewall nào.
- **No route to host / network unreachable**: kiểm tra route, interface, chính sách và phản hồi lỗi mạng; thông điệp có thể phụ thuộc OS và ICMP.
- **TLS certificate/handshake error**: TCP có thể đã thành công; kiểm tra hostname, SNI, chứng chỉ và điểm kết thúc TLS.
- **HTTP 403/404/502/503**: đã có bên trả phản hồi HTTP; cần tìm đúng tầng ứng dụng/proxy và request ID, không quay lại kết luận “không có TCP listener” từ đầu.

**Phân biệt lỗi ở cổng socket với lỗi ứng dụng.** API trả `HTTP 500` chứng tỏ đã có trao đổi HTTP đến thành phần trả lời, nhưng request có thể đã đi qua reverse proxy và fail ở backend khác.

## 7. IPv4, IPv6 và tên localhost: sai một họ địa chỉ cũng đủ gây lỗi

### 7.1. `localhost` không luôn chỉ IPv4

Tên `localhost` có thể phân giải thành **`127.0.0.1` và `::1`**; ứng dụng hoặc client quyết định họ địa chỉ thử trước và có thể fallback. Vì vậy:

~~~bash
# Trên Linux/macOS có curl
curl --noproxy '*' -v http://127.0.0.1:8080/health
curl --noproxy '*' -v 'http://[::1]:8080/health'

# Thử localhost với từng họ IP để nhìn rõ hành vi
curl --noproxy '*' -4 -v http://localhost:8080/health
curl --noproxy '*' -6 -v http://localhost:8080/health
~~~

Trên Windows dùng `curl.exe` với các tham số tương tự. Nếu `curl -4` được nhưng `curl -6` không được, xem `ss`/`Get-NetTCPConnection` cho `127.0.0.1`, `::1` và wildcard. Một chương trình chỉ listen IPv4 có thể hoạt động khi client chọn IPv4 nhưng lỗi khi client cố dùng IPv6.

### 7.2. Wildcard IPv6 không đảm bảo phục vụ IPv4

Dòng `[::]:8080` có thể chỉ IPv6, hoặc trên một số OS/cấu hình socket có thể cho phép kết nối IPv4-mapped vào listener IPv6. Hành vi phụ thuộc tùy chọn socket như **IPV6_V6ONLY**, chính sách hệ điều hành và framework; không thể chỉ nhìn một dòng `ss` rồi kết luận hỗ trợ dual-stack.

Một phép thử rõ ràng cần kiểm tra cả:

~~~bash
curl --noproxy '*' -4 -v http://127.0.0.1:8080/health
curl --noproxy '*' -6 -v 'http://[::1]:8080/health'
~~~

Với client từ xa, thử **đúng IPv4 và IPv6 thật của server**, gồm cả route/firewall theo từng họ. Khi thử URL IPv6 literal, phải có dấu ngoặc vuông: `http://[2001:db8::10]:8080/`. Số đo ở `::1` chỉ nói về loopback IPv6 của máy chạy phép thử.

### 7.3. DNS trả nhiều địa chỉ có thể khiến triệu chứng lúc được lúc không

Ví dụ `api.example.test` có cả A và AAAA, nhưng dịch vụ chỉ bind vào IPv4:

~~~text
DNS A     -> 192.0.2.10
DNS AAAA  -> 2001:db8::10
TCP LISTEN -> 0.0.0.0:8080 (IPv4)
~~~

Một client chọn IPv4 sẽ kết nối được nếu đường mạng phù hợp; client chọn IPv6 có thể thất bại. Một số client sử dụng cơ chế thử song song/fallback nên triệu chứng không nhất quán theo thiết bị, hệ điều hành hoặc mạng.

Kiểm tra cả **DNS A/AAAA**, IP thực sự được client chọn và listener theo từng họ:

~~~bash
dig api.example.test. A
dig api.example.test. AAAA
sudo ss -ltnp
~~~

Dùng cùng hostname và cổng khi đo HTTP/TLS; đừng đơn giản đổi sang IP literal cho HTTPS rồi kết luận sai chứng chỉ là lỗi bind, vì hostname/SNI có thể đã thay đổi.

## 8. Reverse proxy, container và NAT: “localhost” của ai?

### 8.1. Backend chỉ bind loopback có thể là thiết kế đúng

Một cấu hình rất phổ biến:

~~~mermaid
flowchart LR
    C["Client ngoài máy<br/>HTTPS 443"] --> P["Reverse proxy<br/>192.0.2.10:443"]
    P --> B["Backend API<br/>127.0.0.1:8080"]
~~~

Trong thiết kế **cùng host/cùng network namespace**, reverse proxy có thể tiếp nhận kết nối từ bên ngoài và chuyển tới API chỉ bind `127.0.0.1:8080`. Đây có thể là **chủ đích bảo mật**. Nếu client cố gọi trực tiếp `192.0.2.10:8080`, việc không kết nối được có thể hoàn toàn đúng thiết kế.

Hãy xác định **điểm truy cập công bố cho client**. Nếu HTTPS/443 trả `502 Bad Gateway`, kiểm tra proxy log và **địa chỉ upstream**. Ví dụ proxy trỏ `127.0.0.1:8080` nhưng proxy nằm trong container khác network namespace thì `127.0.0.1` của proxy **không phải** loopback backend. Cách sửa là chỉnh địa chỉ upstream/service discovery phù hợp theo thiết kế, không mặc định phải mở mọi backend ra Internet.

### 8.2. Docker: hai lớp bind khác nhau

Với container thông thường (không dùng `--network host`), ứng dụng bind `127.0.0.1:8080` **bên trong container** chỉ có thể nhận kết nối loopback trong namespace đó. Việc cấu hình công bố cổng trên host không tự làm socket ấy trở thành listener trên IP mạng của container.

Phân biệt:

1. **Địa chỉ app bind bên trong container:** `127.0.0.1`, `0.0.0.0`, IP container, v.v.
2. **Địa chỉ/cổng host được publish:** ví dụ host loopback `127.0.0.1:8080` hoặc wildcard `0.0.0.0:8080`.
3. **Đường đến container:** bridge/network, port mapping, firewall và service name giữa các container.

Các lệnh đọc trạng thái tham khảo:

~~~bash
# Xem port mapping đang công bố ở phía host Docker
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port <ten-container>

# Kiểm tra listener trong container, nếu image có sẵn ss
docker exec <ten-container> ss -ltn
~~~

Ví dụ phép thử:

| Ứng dụng trong container | Publish host | Kết quả mong đợi về phạm vi |
| --- | --- | --- |
| `127.0.0.1:8080` | `0.0.0.0:8080 -> 8080` | App có thể trả lời `localhost` **bên trong container** nhưng không nhận gói được chuyển đến IP mạng container |
| `0.0.0.0:8080` | `127.0.0.1:8080 -> 8080` | App phục vụ qua IP container; host chỉ công bố port cho loopback host theo cấu hình publish |
| `0.0.0.0:8080` | `0.0.0.0:8080 -> 8080` | Bind và publish phù hợp để nhận qua các IPv4 host được cho phép, còn tùy firewall/route/NAT |

**Đừng suy từ `docker ps` rằng app đã listen:** nó thường cho biết port mapping/config, không chứng minh process đã mở socket. Cũng đừng suy rằng app bên trong container bind `0.0.0.0` là mọi client bên ngoài đều truy cập được: host publish, network policy, firewall vẫn quyết định.

### 8.3. Kubernetes Pod và Service

Trong Kubernetes, các container **cùng một Pod chia sẻ network namespace**, nên chúng có thể liên lạc với nhau qua loopback của Pod khi được cấu hình đúng. Container ở **Pod khác** không dùng được `127.0.0.1` để gọi Pod này; phải dùng Pod IP hoặc Service DNS/IP theo chính sách mạng.

Ví dụ API chỉ listen `127.0.0.1:8080` trong Pod:

- `curl localhost:8080` từ container cùng Pod có thể thành công.
- Kết nối tới **Pod IP:8080** từ Pod khác hoặc qua Kubernetes Service tới Pod IP có thể thất bại.
- `containerPort: 8080` trong manifest chủ yếu là metadata/khai báo; **không tạo socket listener** trong process.

Kiểm chứng bằng bảng listener trong đúng Pod, địa chỉ của Pod, `Service targetPort`, endpoint được chọn, readiness/liveness probe và NetworkPolicy khi có. Một HTTP probe đến Pod IP khác với một `exec` probe gọi `localhost` trong container, nên chúng có thể cho kết quả khác nhau dù kiểm tra cùng URL.

### 8.4. VM, VPN và nhiều network namespace

Host vật lý, VM, container và network namespace có **địa chỉ loopback và interface riêng**. Nếu process listen trong một namespace nhưng người điều tra chạy `ss` ở host namespace, có thể không thấy listener dù process đang hoạt động. Trong VM, NAT/port forwarding lại tạo thêm ranh giới riêng.

Với dịch vụ chỉ bind IP VPN, khi tunnel down hoặc IP đổi, ứng dụng có thể không bind lại đúng địa chỉ; hãy xem IP sở hữu tại thời điểm khởi động, log bind và trạng thái phiên kết nối. Trường hợp này phải điều tra vòng đời interface và cơ chế restart/khởi tạo listener, không đơn giản coi là “firewall chặn port”.

## 9. Dùng packet capture để phân biệt sai bind với lọc hoặc định tuyến

Khi kết quả từ client là timeout/refused nhưng listener và cấu hình chưa đủ rõ, một đoạn capture **ở đúng điểm đo** giúp trả lời liệu gói đã tới host.

Ví dụ Linux, trên server có interface `ens160`:

~~~bash
# Xem TCP/8080; dừng sau khoảng kiểm thử cần thiết
sudo tcpdump -ni ens160 'tcp port 8080'

# Đo loopback riêng nếu cần, tại namespace của server
sudo tcpdump -ni lo 'tcp port 8080'
~~~

Chỉ bắt gói trên máy/đường mạng bạn có quyền quản trị, giới hạn thời lượng và phạm vi filter. Packet capture có thể chứa dữ liệu vận hành nhạy cảm. Trên Windows có thể dùng công cụ capture được tổ chức cho phép, ví dụ Wireshark hoặc cơ chế trace của Windows; phải xác nhận đang ghi đúng interface và hướng.

### 9.1. Đọc chuỗi TCP

~~~text
Client                         Server
  | ------ SYN  -------------> |
  | <----- SYN,ACK ------------ |  (server có listener và cho bắt tay)
  | ------ ACK  -------------> |
  | ------ HTTP request ------> |
  | <----- HTTP response ------ |
~~~

Các mẫu thường gặp:

| Bằng chứng capture ở server | Khả năng cần điều tra | Giới hạn |
| --- | --- | --- |
| Không thấy SYN đến đúng NIC khi client thử | Gói chưa tới điểm capture, đi interface khác, route/NAT/ACL/drop trước đó, capture filter sai | Không thể chỉ định ngay router nào drop |
| Thấy SYN tới IP NIC, server gửi **RST** | Có thể không có socket nhận trên IP/port đó hoặc chính sách reject | Firewall/thiết bị trung gian cũng có thể tạo RST; đối chiếu listener/log |
| Thấy SYN, không có SYN-ACK/RST quan sát được | Có thể lọc/drop ở host, chính sách hoặc quá tải | Cần xem firewall counters, kernel/driver log và giới hạn capture |
| Thấy SYN/SYN-ACK, nhưng client không hoàn tất handshake | Hướng về, NAT, ACL hoặc điều kiện mạng có thể lỗi | Kiểm tra capture ở cả hai đầu và route bất đối xứng |
| Handshake hoàn thành, HTTP trả 4xx/5xx | Có thành phần nhận và xử lý HTTP | Cần log proxy/app, không kết luận sai bind từ một HTTP error |
| TCP thành công, TLS thất bại | Giao thức/chứng chỉ/SNI/TLS endpoint | Không sửa bind khi chưa chứng minh nó liên quan |

**RST không phải bằng chứng tuyệt đối của “dịch vụ không listen”**. Một firewall có chế độ REJECT hoặc thiết bị trung gian có thể phát RST. Cần kết hợp **bảng listener + địa chỉ đích + log + packet flow**.

### 9.2. Khi capture ở host vẫn chưa thấy đủ

Trong container hoặc trên máy có offload, virtual switch, overlay hay NAT, packet capture tại từng interface có thể chỉ thấy một phần hành trình hoặc thông tin gói đã được biến đổi. Nếu cần xác minh đích nào là endpoint cuối cùng, so capture **client, host ingress, namespace container và ứng dụng** với thời gian đồng bộ. Không kết luận chỉ từ một vị trí không thấy traffic.

## 10. Các tình huống chẩn đoán minh họa

### Tình huống A — API chỉ bind localhost sau khi triển khai

**Triệu chứng:** dịch vụ mới chuyển sang máy `192.0.2.10`. Trên máy chạy `curl http://localhost:8080/health` trả HTTP 200; nhân viên từ PC khác tới IP máy chủ nhận `Connection refused`.

**Bằng chứng giả định:**

~~~text
ip -br -4 addr       -> ens160: 192.0.2.10/24
ss -ltnp             -> 127.0.0.1:8080 LISTEN, pid=2140
curl 127.0.0.1:8080  -> HTTP 200
curl 192.0.2.10:8080 -> Connection refused
~~~

**Suy luận:** backend đang lắng nghe loopback, không có listener phù hợp IP NIC cho cổng đó trong namespace được kiểm tra. Trước khi sửa, xác nhận kiến trúc có định cho client gọi trực tiếp cổng 8080 hay chỉ đi qua reverse proxy.

**Sửa có kiểm soát:** nếu thiết kế yêu cầu truy cập trực tiếp từ LAN, cấu hình bind tới **IP LAN được chỉ định** hoặc wildcard phù hợp và kiểm soát truy cập bằng firewall/authentication. Sau khi restart theo kế hoạch, kiểm tra lại `ss`, truy cập từ PC và HTTP endpoint thực, không chỉ log “started”.

### Tình huống B — Dịch vụ bind đúng IP LAN nhưng DNS trỏ sang IP VPN cũ

**Triệu chứng:** máy chủ có IP `192.0.2.10` và `198.51.100.10`, API bind `192.0.2.10:8443`. Một nhóm client dùng hostname `api.example.test` nhận `198.51.100.10`, nhóm khác nhận `192.0.2.10`.

**Bằng chứng:** `ss` chỉ có `192.0.2.10:8443` listen; truy cập đúng IP thứ nhất thành công trong LAN, IP thứ hai thất bại; đối chiếu resolver cho thấy A record khác nhau theo mạng.

**Suy luận:** có **sự không phù hợp giữa IP client chọn và địa chỉ bind**. Cần xác nhận chính sách split DNS/cân bằng tải: hai IP có được thiết kế phục vụ cùng dịch vụ không?

**Phép thử tiếp:** ghi hostname→IP mà từng client thực sự kết nối, kiểm tra cấu hình DNS/route và xem service cần listen thêm IP hay sửa DNS theo thiết kế. Không đổi wildcard chỉ để che một lỗi DNS chưa hiểu rõ.

### Tình huống C — Container trả localhost nhưng không qua port published

**Triệu chứng:** bên trong container chạy `curl 127.0.0.1:5000` thành công. Host công bố TCP/5000 nhưng client ngoài host timeout.

**Bằng chứng:** trong container listener là `127.0.0.1:5000`; `docker port` cho thấy mapping tới cổng 5000 ở host. Không có listener ở IP mạng container.

**Suy luận:** app chỉ nhận loopback **bên trong container**, trong khi luồng được chuyển đến IP của container. Đây là một giả thuyết giải thích rất trực tiếp; vẫn cần kiểm tra publish/firewall và chứng minh bằng thử ở namespace đúng.

**Cách xử lý sau xác minh:** với môi trường kiểm định, cấu hình app bind `0.0.0.0` **bên trong container** nếu app phải nhận qua IP mạng container; hạn chế cổng host bằng publish IP, firewall và cơ chế xác thực theo yêu cầu bảo mật. Đo lại qua container IP, host port rồi từ client.

### Tình huống D — Wildcard listen nhưng mạng khác vẫn timeout

**Triệu chứng:** API bind `0.0.0.0:8080`, trên server gọi IP LAN trả 200, máy cùng VLAN truy cập được, máy qua VPN timeout.

**Bằng chứng:** listener wildcard; SYN từ client VPN không xuất hiện trên interface server khi thử, hoặc firewall ở ranh giới VPN có counters drop tăng cùng thời điểm.

**Suy luận:** **loopback-only không phù hợp**; đường kết nối VPN, ACL hoặc NAT là hướng kiểm tra có giá trị cao hơn. Chưa kết luận cụ thể firewall nào chặn nếu chưa xác minh log/flow.

**Bước tiếp:** kiểm tra route và ACL đúng source/destination/port, so capture hai đầu, kiểm thử TCP từ một máy khác trên VPN với chính sách tương đương; không sửa ứng dụng đang listen đúng.

### Tình huống E — IPv6 và IPv4 cho kết quả trái ngược

**Triệu chứng:** một số máy chạy `curl api.example.test:8080` thành công, một số máy lỗi. Host công bố cả A và AAAA.

**Bằng chứng:** trên server chỉ có `0.0.0.0:8080`, không có listener IPv6; từ client `curl -4` tới hostname thành công, `curl -6` thất bại.

**Suy luận:** khả năng service chưa nhận IPv6 trên địa chỉ mà DNS đã công bố. Cần kiểm tra IPv6 route/firewall và address selection để không quy toàn bộ triệu chứng cho DNS hoặc TCP.

**Cách xử lý:** nếu dịch vụ được thiết kế phục vụ IPv6, cung cấp listener IPv6 và chính sách tương ứng; nếu không, xem lại việc công bố AAAA. Kiểm tra riêng từng họ IP sau thay đổi.

### Tình huống F — Proxy trên host hoạt động, backend trong Pod lỗi

**Triệu chứng:** URL công khai HTTPS trả 502, trong backend container gọi `127.0.0.1:9000` trả 200.

**Bằng chứng:** reverse proxy/ingress kết nối tới **Pod IP:9000**, ứng dụng trong Pod chỉ listen `127.0.0.1:9000`; readiness probe dạng `exec` gọi localhost thành công.

**Suy luận:** khác biệt network namespace và loại probe có thể làm backend “healthy” theo phép thử nội bộ nhưng không nhận kết nối tới Pod IP. Cần xác minh Service targetPort/endpoints, network policy và đúng Pod/namespace.

**Bước tiếp:** thử từ Pod khác tới Pod IP:9000 theo quyền được phép, xem listener trong Pod và log ingress; cấu hình lại địa chỉ bind theo kiến trúc rồi xác minh readiness phản ánh **đường phục vụ thực**.

## 11. Bẫy diễn giải thường gặp

| Kết luận vội | Vì sao không đúng hoặc chưa đủ | Cách kiểm chứng |
| --- | --- | --- |
| “Process đang chạy nên cổng chắc chắn đã mở.” | App có thể chưa `listen()`, bind thất bại, port khác hoặc socket thuộc namespace khác | Xem TCP LISTEN và đúng PID, địa chỉ, cổng |
| “`curl localhost` trả 200 nên LAN truy cập được.” | Localhost đi qua loopback, bỏ qua IP NIC và đường LAN | Thử từ server tới IP NIC và từ máy khác |
| “`0.0.0.0` là IP client nên dùng để gọi server.” | Wildcard bind không phải địa chỉ đích hợp lệ cho truy cập từ xa | Dùng IP server thật hoặc hostname phù hợp |
| “Listen ở `::` chắc chắn đã hỗ trợ IPv4.” | Phụ thuộc `IPV6_V6ONLY` và runtime/OS | Thử IPv4 và IPv6 riêng |
| “Cổng được publish trên Docker nghĩa là app đã listen.” | Docker publish và app bind là hai lớp riêng | Xem `docker port` **và** `ss` trong container |
| “`127.0.0.1` của proxy cũng là backend ở container khác.” | Mỗi namespace/Pod có loopback riêng | Xác định namespace và upstream IP/service |
| “`Connection refused` luôn do sai bind.” | Firewall REJECT hoặc tầng trung gian có thể trả RST | Đối chiếu bảng listener và SYN/RST capture |
| “Timeout từ xa chắc chắn do firewall.” | Route, NAT, ACL, server overload, path chiều về đều có thể gây timeout | So local IP test, route, logs và capture hai đầu |
| “Có HTTP 502 nghĩa là server không listen.” | Frontend có thể listen bình thường nhưng upstream không khỏe | Xem log proxy và kết nối đến upstream |
| “Đã bind 0.0.0.0 thì cho mọi mạng truy cập được.” | Bị giới hạn bởi firewall, policy, ACL, VLAN, NAT và auth | Kiểm tra đúng đường đi, source IP và port |
| “Đổi sang 0.0.0.0 luôn là sửa đúng.” | Có thể mở rộng bề mặt truy cập ngoài mong muốn | Xác định kiến trúc, dùng IP cụ thể/proxy/firewall phù hợp |
| “Không thấy LISTEN ở host nên container không chạy.” | Socket ở namespace khác không nhất thiết hiện ở host | Quan sát trong đúng container/Pod và network namespace |

## 12. Bài thực hành trên môi trường thử nghiệm

### Bài 1 — Tái hiện dịch vụ chỉ bind loopback

**Điều kiện:** máy lab hoặc VM được phép; chọn một thư mục thử nghiệm **không có tệp nhạy cảm** vì Python HTTP server có thể phục vụ file trong thư mục hiện hành. Không chạy trên host sản xuất hoặc trên cổng công khai. Chọn cổng 8080 chưa có ứng dụng sử dụng.

Trong terminal A:

~~~bash
# Bật một HTTP server thử nghiệm chỉ lắng nghe IPv4 loopback
python3 -m http.server 8080 --bind 127.0.0.1
~~~

Trong terminal B **trên chính máy lab**:

~~~bash
ss -ltnp | grep ':8080'
curl --noproxy '*' -v http://127.0.0.1:8080/
~~~

Tiếp theo thử địa chỉ IPv4 thật của NIC từ máy lab và từ một máy khác cùng mạng thử nghiệm. **Kỳ vọng:** localhost thành công, truy cập tới IP NIC không vào được socket chỉ bind `127.0.0.1`. Ghi chính xác kết quả (refused/timeout) vì firewall có thể làm thông báo khác nhau.

Dừng server ở terminal A bằng **Ctrl+C**. Trong môi trường lab cách ly và khi được phép mở cổng cho máy thử nghiệm, chạy lại:

~~~bash
# Chỉ dùng trong mạng lab cách ly, không có dữ liệu cần bảo vệ
python3 -m http.server 8080 --bind 0.0.0.0
~~~

Đo lại từ loopback, IP NIC và máy thứ hai; so kết quả. **Không suy việc nhận HTTP từ máy thứ hai là an toàn để triển khai wildcard trên sản xuất**; server thử nghiệm này không dành cho triển khai phục vụ nội dung công khai.

Nếu dùng Windows, có thể gọi `python -m http.server` (nếu Python được cài), kiểm tra bằng `Get-NetTCPConnection` và `curl.exe` như phần trước. Các kết quả phụ thuộc cấu hình firewall của máy lab và đúng IP đang được thử.

### Bài 2 — Phân loại theo bảng listener

Cho ba máy giả định:

~~~text
A: TCP LISTEN 127.0.0.1:9000
B: TCP LISTEN 192.0.2.11:9000
C: TCP LISTEN [::1]:9000
~~~

Hãy dự đoán kết nối nào **có thể** thành công xét riêng phạm vi bind:

| Phép thử | A | B | C |
| --- | --- | --- | --- |
| Từ chính máy đến `127.0.0.1:9000` | Có thể | Không theo listener đã cho | Không theo listener đã cho |
| Từ chính máy đến IP NIC `192.0.2.11:9000` | Không theo listener đã cho | Có thể | Không theo listener đã cho |
| Từ chính máy đến `[::1]:9000` | Không theo listener đã cho | Không theo listener đã cho | Có thể |
| Từ máy khác đến IP NIC `192.0.2.11:9000` | Không theo listener đã cho | Có thể, nếu route/firewall cho phép | Không theo listener đã cho |

**Đáp án giải thích:** “có thể” không đảm bảo HTTP thành công; nó chỉ nói địa chỉ đích phù hợp listener được mô tả. Máy A không có IPv4 NIC listener; B chỉ có listener IP cụ thể; C chỉ có loopback IPv6. Giả định không có proxy/NAT và chỉ có các listener được nêu.

### Bài 3 — Phân biệt bind sai với firewall

Một server có:

~~~text
ss: LISTEN 0.0.0.0:8080
Trên server, curl 192.0.2.10:8080/health: HTTP 200
Client VLAN 10 đến 192.0.2.10:8080: HTTP 200
Client VLAN 20 đến 192.0.2.10:8080: TCP timeout
Firewall log: deny src=VLAN20 dst=192.0.2.10 dport=8080
~~~

**Câu hỏi:** thay bind của API sang `127.0.0.1` có giúp không? Miền lỗi đang có bằng chứng mạnh nhất là gì?

**Gợi ý:** không. Listener đang phù hợp IPv4 NIC, có client khác truy cập được. Log deny đúng flow gắn với VLAN 20 cho thấy chính sách firewall là hướng điều tra trực tiếp. Đề xuất kiểm tra rule theo yêu cầu nghiệp vụ và so sau thay đổi được phép, không thu hẹp listener thành loopback.

### Bài 4 — IPv6 và DNS

DNS của `app.example.test` có A `192.0.2.10` và AAAA `2001:db8::10`; TCP listener trên server chỉ có `0.0.0.0:8443`. Một client ưu tiên IPv6 báo lỗi TCP, client IPv4 thành công.

**Yêu cầu:** đưa ra hai phép đo xác nhận và hai hướng khắc phục tùy kiến trúc.

**Gợi ý:** kiểm tra A/AAAA và địa chỉ client thực dùng; thử riêng `curl -4`/`curl -6` đến cùng hostname/cổng; kiểm tra `ss` và route/firewall IPv6. Nếu được thiết kế phục vụ IPv6, bổ sung listener và policy IPv6; nếu dịch vụ chỉ hỗ trợ IPv4, sửa công bố AAAA sau khi đánh giá các phụ thuộc. Không tắt IPv6 trên toàn hệ thống chỉ từ một triệu chứng.

### Bài 5 — Phân biệt reverse proxy và container backend

Một reverse proxy trên host A công bố HTTPS/443. Backend B nằm trong container, chỉ listen `127.0.0.1:5000`. Proxy trỏ tới IP container B:5000, trả HTTP 502.

**Yêu cầu:** giải thích vì sao `curl localhost:5000` trong B thành công nhưng proxy không tới được B; nêu ba điểm quan sát.

**Gợi ý:** loopback B chỉ nằm trong namespace B, trong khi proxy kết nối tới IP container B. Xem listener trong container B, upstream địa chỉ/cổng tại proxy, log proxy và packet flow. Phương án đúng phụ thuộc thiết kế: cấu hình backend nhận kết nối trên IP container phù hợp hoặc dùng cơ chế proxy chung namespace; sau đó xác minh từ điểm đặt proxy và qua URL công khai.

## 13. Mẫu phiếu ghi nhận sự cố socket bind

~~~text
Mã sự cố:
Triệu chứng/URL và tác động người dùng:
Nguồn thử (máy, mạng/VLAN/VPN) và thời điểm (múi giờ):
Đích được thiết kế (hostname, IP, port, TCP/UDP, IPv4/IPv6):
Địa chỉ IP thực tế trên server/container/Pod:
Network namespace, VM/container, proxy/NAT/lớp chuyển tiếp liên quan:
DNS A/AAAA và IP client thực sự chọn:
Listener: local address, local port, family, protocol, state, PID/process:
Log startup/bind của service và thời điểm:
Server -> 127.0.0.1 / ::1 (kết quả, thời gian):
Server -> IP NIC (kết quả, thời gian):
Client khác -> IP NIC:port (kết quả, thời gian):
TCP SYN/SYN-ACK/RST, firewall flow và capture point (nếu có):
HTTP/TLS: status, request ID, thời gian các giai đoạn (nếu TCP hoạt động):
Đối chứng (host/replica/địa chỉ/proxy khác):
Quan sát xác thực được:
Giả thuyết ưu tiên và bằng chứng:
Điều chưa chứng minh, nguyên nhân khác có thể:
Phép thử phân biệt tiếp theo:
Thay đổi được phê duyệt và biện pháp giới hạn truy cập:
Readback/kiểm tra lại sau thay đổi và phạm vi đo:
~~~

Để người khác tái hiện được, đừng chỉ ghi “mở cổng 8080 rồi vẫn lỗi”. Hãy ghi **ai** kết nối, **đến IP nào**, **socket nào** đang listen và **luồng mạng đi qua những namespace/proxy nào**. Nếu lưu lượng dùng HTTPS, nêu hostname/SNI, vì thử IP literal có thể làm thay đổi chứng chỉ và cách proxy chọn backend.

## 14. Ghi nhớ

- **Loopback (`127.0.0.1`, `::1`)** chỉ phục vụ trong network namespace tương ứng; **wildcard IPv4 (`0.0.0.0`)** nhận trên các IPv4 cục bộ phù hợp; **wildcard IPv6 (`::`)** cần xác nhận hỗ trợ IPv4 riêng.
- Một process đang chạy hoặc `localhost` trả HTTP 200 **không chứng minh** máy khác vào được dịch vụ. Hãy kiểm tra **LISTEN address + port + PID** và đối chiếu cả ba đường: loopback, IP NIC, máy khách từ xa.
- Khi listener phù hợp nhưng client vẫn timeout/refused, chuyển sang firewall, route, NAT, VPN, container, policy và packet capture; khi TCP thành công nhưng HTTP/TLS lỗi, điều tra tiếp các tầng tương ứng.
- **Backend chỉ bind loopback có thể là thiết kế đúng** nếu reverse proxy cùng namespace truy cập nó; cần sửa đúng điểm công bố dịch vụ thay vì tự ý mở wildcard ra mọi interface.
- Mọi kết luận phải gắn với **địa chỉ đích, họ IP, network namespace, thời điểm và bằng chứng đo**. Chỉ thay bind hoặc chính sách kết nối khi đã có nguyên nhân cụ thể và phạm vi truy cập mong muốn.

Chẩn đoán hiệu quả là chứng minh **địa chỉ mà client thực sự kết nối có khớp địa chỉ dịch vụ đang listen hay không**, rồi dùng log/packet flow loại trừ các thành phần tiếp theo. Cách này giúp tìm đúng nguyên nhân thay vì thay đổi DNS, firewall hoặc cấu hình ứng dụng theo phỏng đoán.
