# Phân biệt mất kết nối mạng, lỗi DNS và lỗi ứng dụng

## Mục tiêu và phạm vi

Trong chương **Chẩn đoán sự cố**, câu hỏi “máy Ubuntu có mạng không?” cần được đổi thành câu hỏi kiểm chứng được: **từ máy nào, qua đường nào, tới tên/IP nào, cổng nào, bằng giao thức nào đang thất bại?**

Sau bài này, bạn có thể:

- Tách lỗi giao diện/địa chỉ/định tuyến, lỗi phân giải tên, lỗi kết nối tới cổng dịch vụ và lỗi HTTP/ứng dụng.
- Chọn phép thử không phụ thuộc vào thành phần đang nghi ngờ.
- Đọc bằng chứng mà không suy rộng “một phép thử thành công” thành “toàn hệ thống bình thường”.
- Đề xuất sửa đúng nơi, rồi kiểm tra lại từ góc nhìn người dùng.

Môi trường minh họa là Ubuntu 24.04 LTS có systemd, dùng các công cụ `ip`, `resolvectl`, `getent` và `curl`. `dig` là công cụ bổ sung khi có sẵn. Ubuntu tối giản, container hoặc bản phân phối khác có thể dùng bộ quản lý mạng/resolver khác. Thiếu một lệnh không phải bằng chứng mất mạng.

Chỉ kiểm tra máy và dịch vụ bạn được phép quản trị. Các lệnh HTTP bên dưới gửi một số ít yêu cầu GET tới endpoint kiểm tra đã được xác nhận là không thay đổi dữ liệu. Không quét dải mạng, thử đăng nhập hàng loạt hay tắt cơ chế bảo vệ để “thử cho nhanh”.

## 1. Mô hình cần giữ trong đầu

Với một yêu cầu HTTPS trực tiếp thông thường:

~~~text
Tên dịch vụ ── phân giải tên ──> IP đích
                                  │
                giao diện + địa chỉ + đường đi
                                  │
                            kết nối TCP
                                  │
                         TLS và chứng chỉ
                                  │
                       HTTP + logic ứng dụng
                                  │
                         dữ liệu/phụ thuộc
~~~

Đây là mô hình chẩn đoán, không phải mọi giao thức đều dùng TCP. Chẳng hạn HTTP/3 dùng QUIC trên UDP. Bài này kiểm tra đường HTTPS qua TCP bằng curl thông thường.

Ba nhóm lỗi chính và một ranh giới quan trọng:

| Nhóm | Câu hỏi cần trả lời | Bằng chứng có ích |
|---|---|---|
| Kết nối mạng | Máy có địa chỉ và đường đi phù hợp tới IP/cổng đích không? | Trạng thái link, IP, route và kết quả kết nối thực tế |
| Phân giải tên/DNS | Tên được đổi thành địa chỉ nào, qua resolver nào? | Kết quả NSS, resolver hệ thống, truy vấn DNS tới máy chủ cụ thể |
| TLS | Đã tới dịch vụ nhưng xác minh danh tính hoặc bắt tay mã hóa có lỗi không? | Lỗi chứng chỉ, tên miền, đồng hồ hoặc giao thức TLS |
| HTTP/ứng dụng | Đã giao tiếp được nhưng yêu cầu nghiệp vụ có được xử lý đúng không? | Status, nội dung, log, request ID, trạng thái phụ thuộc |

DNS cũng cần mạng để liên lạc với máy chủ DNS. Vì vậy **truy vấn DNS timeout có thể do đường mạng tới resolver**, không nhất thiết do phần mềm DNS. Tương tự, ứng dụng trả 502 có thể vì chính máy ứng dụng không phân giải được tên backend. Cần tách **điểm quan sát thất bại** khỏi **nguyên nhân gốc**.

## 2. Thu hẹp phạm vi trước khi đổi cấu hình

Ghi lại:

1. Thời điểm và múi giờ; lỗi liên tục hay chập chờn.
2. Máy người dùng, mạng/VPN đang dùng, hostname, cổng, URL và thao tác bị lỗi.
3. Thông báo nguyên văn, mã thoát hoặc HTTP status.
4. Chỉ một dịch vụ lỗi hay nhiều dịch vụ độc lập cùng lỗi.
5. Máy khác trên cùng mạng có lỗi không; cùng máy qua đường được phép khác có lỗi không.
6. Thay đổi gần nhất: DHCP, VPN, DNS, chứng chỉ, triển khai ứng dụng hoặc firewall.

Không đổi DNS, restart mạng rồi restart ứng dụng liên tiếp trước khi ghi nhận bằng chứng. Nếu lỗi biến mất sau nhiều thay đổi, bạn khó biết điều gì thực sự có tác dụng.

Trong các ví dụ dưới đây, dùng dữ kiện lab:

~~~bash
HOST='app.lab.test'
SERVER_IP='10.20.0.80'
PORT='443'
IFACE='enp0s3'
GATEWAY='10.10.0.1'
DNS_IP='10.10.0.53'
~~~

Đây là tên và IP **của mạng lab giả định**, không phải dịch vụ công cộng. Khi thực hành, thay bằng dữ liệu của hệ thống được phép kiểm tra. Không lấy IP bất kỳ của một website khác làm đối chứng cho dịch vụ đang lỗi. Địa chỉ đích dùng để bỏ qua DNS phải đến từ cấu hình hoặc nguồn quản trị đáng tin cậy.

## 3. Nhánh mạng: có đường đi chưa, và đường đó có hoạt động không?

### 3.1. Quan sát link và địa chỉ

~~~bash
date -Is
ip -br link
ip -br address
ip -s link show dev "$IFACE"
~~~

Cách đọc:

- Với Ethernet, `NO-CARRIER` là dấu hiệu cần kiểm tra cáp, switch hoặc kết nối card mạng ảo.
- Có cờ `UP` không đồng nghĩa đi được tới máy chủ. Nó không chứng minh DHCP, route, firewall hay dịch vụ đã đúng.
- Chỉ có địa chỉ loopback `127.0.0.1` không đủ để tới máy khác.
- Chỉ thấy IPv6 link-local `fe80::` không chứng minh có kết nối IPv6 tới mạng ngoài.
- Địa chỉ nguồn, prefix và giao diện phải khớp thiết kế mạng; “có một địa chỉ IP” vẫn có thể là cấu hình sai.

Các lệnh `ip link show` và bộ đếm link giúp quan sát thiết bị; hãy xem sự gia tăng lỗi qua hai lần đo thay vì coi một bộ đếm tích lũy khác 0 là lỗi hiện tại. Tham khảo [ip-link của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/ip-link.8.html).

### 3.2. Xem đường đi tới đúng đích

~~~bash
ip -4 route show
ip -4 route get "$SERVER_IP"
~~~

Ví dụ đầu ra rút gọn:

~~~text
10.20.0.80 via 10.10.0.1 dev enp0s3 src 10.10.0.10
~~~

Thông tin này cho biết kernel chọn gateway, giao diện và IP nguồn nào. Nó **không gửi một yêu cầu tới dịch vụ để xác nhận đường truyền**. Nếu đích cùng subnet, route có thể đi trực tiếp, không có `via`; thiếu default route không ngăn mọi kết nối nội bộ. Với VPN hoặc nhiều bảng định tuyến, cần kiểm tra thêm `ip rule show`, không chỉ nhìn default route. Cơ chế của `ip route get` được mô tả trong [tài liệu ip-route](https://manpages.ubuntu.com/manpages/jammy/man8/ip-route.8.html).

Nếu phép tra route báo không tới được, kiểm tra cấu hình mạng trước khi sửa ứng dụng. Nếu có route, tiếp tục thử lưu lượng thực tế.

### 3.3. Dùng ping đúng giới hạn

~~~bash
ping -n -c 3 -W 2 "$GATEWAY"
ping -n -c 3 -W 2 "$SERVER_IP"
~~~

Dùng IP nhằm không lẫn phép thử phân giải tên. Ping sử dụng ICMP Echo, không kiểm tra cổng HTTPS. [Manpage ping của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/ping.8.html) mô tả giao thức này.

- Ping thành công: có bằng chứng ICMP hai chiều với **đích đó tại thời điểm đó**.
- Ping thất bại: có thể đích hoặc thiết bị trung gian không trả ICMP.
- Ping gateway thành công: chưa chứng minh tới được server ở subnet khác.
- Ping server thành công: chưa chứng minh TCP 443, TLS hoặc HTTP hoạt động.

Vì vậy, không kết luận “mất Internet” chỉ từ một lần ping thất bại. Phép thử tiếp theo cần hướng tới chính cổng và giao thức người dùng cần.

## 4. Nhánh phân giải tên: kiểm tra đúng đường mà ứng dụng sử dụng

### 4.1. So sánh NSS và resolver hệ thống

~~~bash
getent ahosts "$HOST"
resolvectl status
resolvectl query "$HOST"
~~~

`getent ahosts` đi qua cơ chế Name Service Switch (NSS) của hệ thống, có thể bao gồm `/etc/hosts` chứ không chỉ DNS. Điều này gần với cách nhiều ứng dụng dùng `getaddrinfo()`, nhưng không đại diện cho mọi trình duyệt hoặc chương trình có resolver riêng. Xem [getent của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/getent.1.html).

`resolvectl status` cho thấy thiết lập DNS toàn cục và theo từng link; `resolvectl query` gửi yêu cầu qua systemd-resolved. Hãy chú ý máy chủ DNS, giao diện và miền được định tuyến tới VPN. “Có DNS server trong danh sách” không chứng minh server đó đang trả lời đúng. Xem [resolvectl của systemd](https://www.freedesktop.org/software/systemd/man/255/resolvectl.html).

Nếu máy không chạy systemd-resolved, đọc cấu hình của resolver đang thực sự được dùng. Không bật một dịch vụ resolver khác chỉ để chạy được lệnh trong bài.

### 4.2. Không hiểu nhầm địa chỉ 127.0.0.53

~~~bash
readlink -f /etc/resolv.conf
cat /etc/resolv.conf
~~~

Trên Ubuntu dùng systemd-resolved, `nameserver 127.0.0.53` thường là stub resolver cục bộ, không phải DNS server ở ngoài mạng. Dùng `resolvectl status` để xem upstream DNS.

Không ghi đè `/etc/resolv.conf` như một cách sửa mặc định: nó có thể là symlink hoặc được quản lý tự động. Cấu hình bền vững phải sửa ở nguồn có trách nhiệm như Netplan, NetworkManager, DHCP hoặc VPN. Tài liệu [cấu hình mạng Ubuntu](https://ubuntu.com/server/docs/explanation/networking/configuring-networks/) giải thích Netplan, DNS client và tương tác với resolver.

### 4.3. Hỏi trực tiếp một máy chủ DNS, nếu cần

Nếu đã có `dig`:

~~~bash
dig @"$DNS_IP" "$HOST" A +time=2 +tries=1 +noall +comments +answer
dig @"$DNS_IP" "$HOST" AAAA +time=2 +tries=1 +noall +comments +answer
~~~

Đây là truy vấn tới DNS server được chỉ định, không phải toàn bộ đường NSS của ứng dụng. Các dạng kết quả cần phân biệt:

| Kết quả | Điều đã quan sát | Chưa đủ để kết luận |
|---|---|---|
| `NOERROR`, có bản ghi đúng | Resolver trả lời cho loại bản ghi đó | Mọi resolver và ứng dụng đều nhận cùng câu trả lời |
| `NOERROR`, không có bản ghi cần hỏi | Không có dữ liệu loại đó trong câu trả lời | Tên hoàn toàn không tồn tại |
| `NXDOMAIN` | Resolver trả lời rằng tên không tồn tại | Toàn mạng bị mất kết nối |
| `SERVFAIL` | Resolver không hoàn tất được truy vấn | Chắc chắn lỗi máy người dùng |
| Timeout | Không nhận phản hồi trong giới hạn | Chắc chắn bản ghi bị thiếu |

Các tùy chọn truy vấn và cách chọn server được mô tả trong [tài liệu dig của ISC BIND](https://bind9.readthedocs.io/en/v9.18.24/manpages.html#dig-dns-lookup-utility).

Tên nội bộ có thể chỉ tồn tại trong DNS doanh nghiệp hoặc qua VPN. Không tự thay bằng DNS công cộng: điều đó có thể làm hỏng split DNS và gửi tên nội bộ ra ngoài. Nếu DNS trả IP nhưng IP sai hoặc cũ, vẫn có thể là lỗi DNS dù không có thông báo “could not resolve”.

## 5. Tách DNS khỏi kết nối và HTTP bằng phép thử có kiểm soát

### 5.1. Đo yêu cầu thông thường

Chọn endpoint GET an toàn đã biết. Ví dụ lab có `/healthz`:

~~~bash
curl --connect-timeout 3 --max-time 10   --silent --show-error --output /dev/null   --write-out 'remote=%{remote_ip} http=%{http_code} total=%{time_total}s\n'   "https://$HOST/healthz"
rc=$?
printf 'curl_exit=%s\n' "$rc"
~~~

`--connect-timeout` giới hạn giai đoạn thiết lập kết nối; `--max-time` giới hạn cả thao tác. Lưu mã thoát ngay sau curl, trước khi chạy lệnh khác. Không dùng pipeline trong phép thử này để tránh vô tình lấy mã thoát của lệnh phía sau. Các tùy chọn được định nghĩa trong [curl manual](https://curl.se/docs/manpage.html).

Trong cấu hình proxy, yêu cầu có thể đi tới proxy thay vì kết nối trực tiếp với server. Kiểm tra thiết lập proxy của shell và ứng dụng, nhưng không chia sẻ giá trị có chứa tài khoản hoặc mật khẩu.

### 5.2. Giữ hostname, chỉ thay kết quả phân giải cho một lần thử

Trong lab cho phép truy cập trực tiếp, so sánh hai lệnh trên cùng máy và cùng endpoint:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10   --silent --show-error --output /dev/null   --write-out 'remote=%{remote_ip} http=%{http_code}\n'   "https://$HOST/healthz"
rc=$?
printf 'normal_exit=%s\n' "$rc"

curl --noproxy '*' --resolve "$HOST:$PORT:$SERVER_IP"   --connect-timeout 3 --max-time 10   --silent --show-error --output /dev/null   --write-out 'remote=%{remote_ip} http=%{http_code}\n'   "https://$HOST/healthz"
rc=$?
printf 'pinned_exit=%s\n' "$rc"
~~~

`--resolve` chỉ thay ánh xạ hostname/cổng trong lần chạy curl đó. Tên trong URL vẫn được dùng cho SNI và xác minh chứng chỉ. Không cần sửa `/etc/hosts`, cũng không cần bỏ kiểm tra TLS. Cơ chế này được giải thích trong [Name resolve tricks của dự án curl](https://everything.curl.dev/usingcurl/connections/name.html).

Chỉ dùng `--noproxy '*'` khi đường trực tiếp được phép. Nếu hệ thống bắt buộc proxy, phải chẩn đoán đường proxy, không coi thử trực tiếp thất bại là mất mạng chung. Ý nghĩa tùy chọn này nằm trong [curl manual, noproxy](https://curl.se/docs/manpage.html#--noproxy).

Cách suy luận:

- Lệnh bình thường không phân giải được tên, lệnh ghim IP nhận đúng phản hồi: **khoanh vùng đường phân giải tên hoặc địa chỉ nó trả về**.
- Cả hai không kết nối được: DNS có thể không phải vấn đề duy nhất; kiểm tra IP đúng chưa, route, cổng và firewall.
- Lệnh ghim IP lỗi chứng chỉ: đã đi xa hơn bước DNS, nhưng phép thử chưa xác nhận HTTPS thành công.
- Lệnh ghim IP chỉ xác nhận một địa chỉ/backend. Với CDN hoặc cân bằng tải, không suy rộng sang mọi node.

Không thay URL thành `https://10.20.0.80/` rồi kết luận ứng dụng lỗi: virtual host, SNI và chứng chỉ có thể cần hostname. Không dùng `-k` để biến lỗi chứng chỉ thành “thành công”.

### 5.3. Đọc mã thoát và HTTP status riêng biệt

| Dấu hiệu curl | Nhánh cần điều tra trước |
|---|---|
| Mã 5 | Không phân giải được tên proxy |
| Mã 6 | Không phân giải được tên host đích |
| Mã 7 | Không thiết lập được kết nối tới host/cổng |
| Mã 28 | Hết thời gian; cần xem thất bại ở giai đoạn nào |
| Mã 35 | Lỗi khi bắt tay TLS |
| Mã 60 | Xác minh chứng chỉ thất bại |

Mã 7 không tự xác định “server tắt” hay “firewall chặn”. Timeout cũng có thể xảy ra sau khi kết nối đã thành công. Xem thông báo cụ thể và, nếu cần, chạy một lần `curl -v` để tìm giai đoạn dừng. Đầu ra verbose có thể lộ header, cookie hoặc token; phải che trước khi chia sẻ. Đối chiếu mã trong [danh sách exit code chính thức của curl](https://everything.curl.dev/cmdline/exitcode.html).

HTTP status và mã thoát là hai thứ khác nhau. Với các lệnh không có `--fail` ở trên, nhận HTTP 500 hoàn chỉnh vẫn có thể cho `curl_exit=0`. Ngược lại, `http=000` không phải status do server trả, mà là chưa ghi nhận được HTTP response code.

Một số phản hồi:

| HTTP | Hướng kiểm tra |
|---|---|
| 2xx nhưng dữ liệu sai | Nội dung và logic nghiệp vụ; không chỉ nhìn status |
| 3xx | Đích chuyển hướng, có thể là tên hoặc dịch vụ khác |
| 401/403 | Xác thực/quyền truy cập/chính sách, không tự coi là mất mạng |
| 404 | URL, virtual host hoặc tài nguyên |
| 500 | Lỗi xử lý phía server |
| 502/504 | Gateway/proxy và liên lạc tới upstream |
| 503 | Khả năng phục vụ hiện tại, quá tải hoặc bảo trì |

Ý nghĩa HTTP status được chuẩn hóa trong [RFC 9110, mục 15](https://www.rfc-editor.org/rfc/rfc9110.html#section-15). Việc suy ra “đã tới một HTTP responder nhưng chưa chắc backend khỏe” là kết luận chẩn đoán từ bằng chứng, không phải bảo đảm rằng toàn bộ mạng đều tốt.

## 6. Khi nào cần chuyển sang máy chủ ứng dụng?

Nếu phân giải đúng và tới frontend được, hãy kiểm tra phía server mà bạn quản trị. Ví dụ mô hình reverse proxy nghe 443, backend `myapp.service` nghe loopback 8080:

~~~bash
# Chạy trên máy chủ; thay unit và cổng bằng cấu hình thực tế.
sudo ss -lntp
systemctl status myapp.service --no-pager
sudo journalctl -u myapp.service --since '10 minutes ago'   --no-pager -n 100

curl --connect-timeout 3 --max-time 10   http://127.0.0.1:8080/healthz
~~~

`ss -lntp` liệt kê socket TCP đang lắng nghe và thông tin tiến trình khi có quyền; nó không hiển thị socket trên máy từ xa. Xem [ss của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/ss.8.html).

`systemctl status` cho biết trạng thái unit, không chứng minh yêu cầu nghiệp vụ hoạt động. `journalctl -u` lọc log theo unit; giới hạn thời gian giúp đối chiếu với lần lỗi. Tham khảo [systemctl](https://www.freedesktop.org/software/systemd/man/255/systemctl.html) và [journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

Đọc kết quả theo thiết kế:

- Backend chỉ nghe `127.0.0.1:8080` là hợp lý khi proxy cùng máy truy cập nó. Không mở ra `0.0.0.0` chỉ để máy người dùng kết nối được.
- Backend local hoạt động nhưng frontend 502: kiểm tra upstream của proxy, quyền truy cập, địa chỉ/cổng và log tương ứng.
- Backend local cũng lỗi: kiểm tra ứng dụng và phụ thuộc, như cơ sở dữ liệu, tài nguyên hoặc DNS từ chính máy chủ.
- Local thành công, client timeout: kiểm tra đường client–server, listener và chính sách lọc. Kết quả local không xác nhận đường từ xa.
- `active (running)` nhưng health check thất bại: tiến trình còn sống không đồng nghĩa dịch vụ sẵn sàng.

Không restart hàng loạt để thay cho chẩn đoán. Nếu cần restart có kiểm soát, lưu bằng chứng trước và xác định tác động tới người dùng.

## 7. Ví dụ xuyên suốt: bị báo “mất mạng”, thực tế dùng sai DNS

### 7.1. Dữ kiện

Đây là **ca mô phỏng có đầu ra rút gọn**, không phải kết quả đã chạy trên một hệ thống thật:

- Ubuntu client: `10.10.0.10/24`, giao diện `enp0s3`.
- Gateway: `10.10.0.1`; có route tới mạng server.
- Theo cấu hình lab được xác nhận, DNS cần dùng: `10.10.0.53`.
- Ứng dụng: `https://app.lab.test/healthz`, địa chỉ frontend `10.20.0.80`.
- Chứng chỉ có tên đúng và CA lab đã được tin cậy trên client.
- Lab không dùng proxy; endpoint trả HTTP 200 khi khỏe.
- Hiện tượng: truy cập bằng hostname thất bại sau khi client nhận cấu hình mạng mới.

### 7.2. Thu bằng chứng trước khi sửa

**Bước A: kiểm tra đường đi.**

~~~bash
ip -br address show dev enp0s3
ip -4 route get 10.20.0.80
~~~

Đầu ra minh họa:

~~~text
enp0s3  UP  10.10.0.10/24
10.20.0.80 via 10.10.0.1 dev enp0s3 src 10.10.0.10
~~~

Chưa thấy bằng chứng thiếu địa chỉ hoặc route. Chưa đủ khẳng định kết nối đầu cuối hoạt động.

**Bước B: tái hiện và hỏi resolver.**

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10   https://app.lab.test/healthz
resolvectl status enp0s3
resolvectl query app.lab.test
~~~

Bằng chứng minh họa:

~~~text
curl: (6) Could not resolve host: app.lab.test
DNS Servers: 10.10.0.54
Truy vấn qua resolver hệ thống: tên không tồn tại.
~~~

Lệnh đang dùng DNS `10.10.0.54`, khác DNS đã xác nhận cho lab.

**Bước C: đối chiếu hai DNS server bằng truy vấn trực tiếp.**

~~~bash
dig @10.10.0.54 app.lab.test A +time=2 +tries=1 +noall +comments +answer
dig @10.10.0.53 app.lab.test A +time=2 +tries=1 +noall +comments +answer
~~~

Đầu ra quan trọng được mô phỏng:

~~~text
# Từ 10.10.0.54:
status: NXDOMAIN

# Từ 10.10.0.53:
status: NOERROR
app.lab.test.  60  IN  A  10.20.0.80
~~~

Đã nhận được phản hồi DNS từ cả hai địa chỉ; không thể gọi đây là “mất mọi kết nối mạng”. Câu trả lời khác nhau phù hợp giả thuyết client chọn sai DNS view/server.

**Bước D: bỏ qua phân giải tên cho đúng một yêu cầu.**

~~~bash
curl --noproxy '*' --resolve app.lab.test:443:10.20.0.80   --connect-timeout 3 --max-time 10   --silent --show-error --output /dev/null   --write-out 'http=%{http_code} remote=%{remote_ip}\n'   https://app.lab.test/healthz
rc=$?
printf 'curl_exit=%s\n' "$rc"
~~~

Kết quả minh họa:

~~~text
http=200 remote=10.20.0.80
curl_exit=0
~~~

**Kết luận có giới hạn:** từ client này, đường trực tiếp tới frontend 443, TLS cho hostname và endpoint kiểm tra đều hoạt động khi dùng IP đúng. Kết hợp bằng chứng B và C, lỗi được khoanh vùng ở việc client dùng sai resolver cho tên lab. Không có lý do từ ca này để cài lại trình duyệt, nâng cấp kernel hoặc restart backend.

### 7.3. Sửa đúng nguồn và xác minh

Trong máy ảo lab một giao diện, có thể thử tạm thời:

~~~bash
sudo resolvectl dns enp0s3 10.10.0.53
~~~

Lệnh này thay DNS runtime cho link. Nó không sửa DHCP hay bảo đảm tồn tại qua lần kết nối/khởi động sau. Chỉ dùng khi biết cấu hình ban đầu và có đường truy cập dự phòng. Nếu thử nghiệm gây vấn đề, đặt lại giá trị đã ghi nhận của ca lab:

~~~bash
sudo resolvectl dns enp0s3 10.10.0.54
~~~

Đây là rollback riêng của ca này, **không phải** giá trị nên áp dụng trên hệ thống khác.

Sau khi xác định nguồn cấp `10.10.0.54`, sửa cấu hình bền vững ở đúng nơi: DHCP, profile NetworkManager/VPN hoặc Netplan. DNS nhận từ DHCP có thể vẫn tham gia dù đã thêm nameserver tĩnh; cần xem renderer và cấu hình hợp nhất, không dán một YAML mẫu lên máy đang chạy. Thay mạng qua SSH cần console dự phòng và kế hoạch rollback.

Sau khi sửa nguồn cấu hình:

~~~bash
resolvectl status enp0s3
resolvectl query app.lab.test
getent ahosts app.lab.test
curl --noproxy '*' --connect-timeout 3 --max-time 10   https://app.lab.test/healthz
~~~

Tiêu chí hoàn tất:

1. DNS hiệu lực đúng theo thiết kế.
2. Hostname trả về địa chỉ dự kiến.
3. Yêu cầu **không có `--resolve`** hoạt động.
4. Thao tác ban đầu của người dùng hoạt động, không chỉ health check.
5. Cấu hình vẫn đúng sau lần áp dụng lại/kết nối lại có kiểm soát nếu sự cố liên quan độ bền cấu hình.

Nếu nghi cache âm còn giữ kết quả cũ sau khi đã sửa, có thể cân nhắc `sudo resolvectl flush-caches` rồi thử lại. Xóa cache không sửa một DNS server đang trả lời sai.

## 8. Những kết luận dễ sai

- **“Một website vào được nên mạng tốt hết.”** Mỗi dịch vụ có IP, route, proxy, cổng và phụ thuộc riêng.
- **“Ping tên thất bại nên DNS lỗi.”** Có thể tên đã phân giải xong nhưng ICMP bị chặn; đọc phần thông báo để tách hai bước.
- **“DNS có câu trả lời nên DNS đúng.”** Phải đối chiếu địa chỉ với thiết kế, nhất là sau đổi IP hoặc cân bằng tải.
- **“curl chạy được nên trình duyệt chắc chắn chạy được.”** Trình duyệt có thể dùng proxy, DNS riêng, cache, extension hoặc chịu CORS.
- **“HTTP 502 chứng minh DNS client bị lỗi.”** Client có thể đã tới proxy bình thường; lỗi xảy ra trên chặng proxy–backend.
- **“IPv4 thành công nên IPv6 cũng tốt.”** Nếu tên có cả A/AAAA, so sánh `curl -4` và `curl -6` trên cùng URL. Kết quả khác nhau chỉ khoanh vùng theo họ địa chỉ; không tự tắt IPv6 toàn hệ thống.
- **“Health check 200 nghĩa là nghiệp vụ khỏe.”** Endpoint có thể chỉ kiểm tra tiến trình, không kiểm tra cơ sở dữ liệu hoặc đường xử lý đang lỗi.

## 9. Checklist kết thúc điều tra

Trước khi báo “đã xác định lỗi”, kiểm tra:

- [ ] Đã ghi đúng nguồn, đích, cổng, giao thức và thời điểm.
- [ ] Đã phân biệt không có route với có route nhưng lưu lượng thất bại.
- [ ] Đã tách phân giải tên khỏi thử kết nối tới IP đúng.
- [ ] Đã giữ đúng hostname/TLS khi ghim IP cho HTTPS.
- [ ] Đã xét proxy/VPN và môi trường thực sự chạy ứng dụng.
- [ ] Đã đọc cả mã thoát curl, HTTP status và nội dung cần thiết.
- [ ] Chỉ sửa một nguyên nhân đã có bằng chứng, tại nguồn cấu hình chịu trách nhiệm.
- [ ] Đã thử lại không dùng workaround và xác nhận thao tác ban đầu.

Mẫu kết luận ngắn cho ca trên:

> Client có địa chỉ và route phù hợp. Truy vấn qua DNS hiệu lực 10.10.0.54 không tìm thấy tên lab; DNS được chỉ định trong thiết kế 10.10.0.53 trả đúng IP. HTTPS tới IP đó với hostname giữ nguyên nhận 200. Nguyên nhân được khoanh vùng là client dùng sai DNS cho miền lab. Cần sửa nguồn cấp DNS và kiểm tra lại bằng hostname, không ghim IP.

**Nguyên tắc cốt lõi:** mỗi phép thử chỉ chứng minh một đoạn của đường đi. Chọn phép thử tiếp theo để loại bớt giả thuyết, thay vì dùng một lệnh duy nhất để tuyên bố “mạng lỗi” hoặc “ứng dụng lỗi”.

