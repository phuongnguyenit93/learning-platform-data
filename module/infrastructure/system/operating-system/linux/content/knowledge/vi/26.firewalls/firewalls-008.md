# Cấu hình chuyển tiếp IP và NAT trong phòng lab

## 1. Tách routing, lọc chuyển tiếp và đổi địa chỉ

Một máy Linux có hai card mạng chưa tự trở thành gateway đúng chức năng. Để một client đi qua gateway tới server khác, cần ít nhất bốn điều kiện:

1. Client có route đưa packet tới gateway.
2. Kernel gateway cho phép chuyển tiếp IP và có route tới đích.
3. Firewall gateway cho phép đúng luồng đi xuyên máy.
4. Đường trả lời về client hoạt động, bằng routing hai chiều hoặc một thiết kế NAT phù hợp.

NAT không tự tạo route, không bật forwarding và không tự cho phép firewall. Một rule allow trên gateway cũng không làm dịch vụ đích chạy.

### 1.1. Ba loại lưu lượng tại gateway

| Loại | Ví dụ tại gateway R | Nhánh cần xét |
| --- | --- | --- |
| Gửi tới chính R | Client SSH vào địa chỉ R | INPUT, rule host incoming |
| Do R khởi tạo | R curl tới server E | OUTPUT, rule host outgoing |
| Đi xuyên R | Client C curl tới E qua R | FORWARD, rule routed |

Vì vậy `ufw allow 8080/tcp` trên R không phải cách cấp cho C đi qua R tới E:8080. Nó có thể mở port của chính R, trong khi luồng lab cần `ufw route allow`.

### 1.2. NAT nguồn trong ca chính

Không NAT:

~~~text
C 192.0.2.10 -> R -> E 198.51.100.10:8080
                         E thấy source 192.0.2.10
                         E cần route trả về C
~~~

Có SNAT ở R:

~~~text
C 192.0.2.10 -> R -> E 198.51.100.10:8080
                 R đổi source thành 198.51.100.2
                         E trả về địa chỉ R cùng mạng
                 R dùng state NAT để trả tiếp về C
~~~

NAT thay cách peer nhìn địa chỉ mạng. Nó không mã hóa payload, không xác thực người dùng và không tự là một security boundary đầy đủ. TLS, quyền ứng dụng và firewall vẫn cần thiết.

Linux theo dõi connection để áp dụng ánh xạ tương ứng cho chiều trả lời; không cần tự viết một DNAT ngược cho reply của ca SNAT này. Cơ chế masquerading/conntrack và các lớp forwarding được Ubuntu giải thích trong [Firewall](https://ubuntu.com/server/docs/how-to/security/firewalls/).

### 1.3. SNAT khác MASQUERADE

| Kiểu | Chọn địa chỉ nguồn mới | Phù hợp trong bài |
| --- | --- | --- |
| `SNAT --to-source` | Địa chỉ được chỉ rõ | Ca chính có IP ngoài tĩnh |
| `MASQUERADE` | Dựa vào địa chỉ của interface egress | Biến thể khi egress có IP động |
| `DNAT` | Đổi địa chỉ/cổng đích | Port forwarding, không phải mục tiêu ca chính |

Không cần đặt cả SNAT và MASQUERADE cho cùng một luồng. Chúng là những lựa chọn thiết kế khác nhau. Manual mô tả MASQUERADE gắn với địa chỉ interface động và SNAT cho ánh xạ nguồn chỉ rõ trong [iptables-extensions(8)](https://manpages.debian.org/bookworm/iptables/iptables-extensions.8.en.html).

## 2. Topology lab cô lập

### 2.1. Ba VM, hai mạng không nối mạng thật

~~~text
Mạng LAN-LAB 192.0.2.0/24          Mạng WAN-LAB 198.51.100.0/24

C ---------------- R ---------------- E
192.0.2.10/24      ens18            198.51.100.10/24
                  192.0.2.1/24     HTTP demo TCP 8080, marker E-LAB
                  ens19
                  198.51.100.2/24
~~~

Tên interface là dữ kiện mẫu của R; phải thay bằng interface thật sau khi đọc `ip -brief address`. LAN-LAB và WAN-LAB là virtual network nội bộ/host-only tương ứng của hypervisor, không bridge vào Wi-Fi/LAN công ty và không gắn Internet để làm phép thử.

`192.0.2.0/24` và `198.51.100.0/24` là prefix dùng cho tài liệu. Trong VM lab bạn cần cấu hình một topology hợp lệ, tránh trùng mạng quản trị. Các kết quả trong bài là dự đoán theo dữ kiện, không phải output đã chạy trên máy của bạn.

### 2.2. Vai trò và trạng thái ban đầu

| Máy | Điều kiện trước bài |
| --- | --- |
| C | Chỉ nối LAN-LAB; địa chỉ tĩnh; chưa có route tới E |
| R | Hai interface như sơ đồ; connected routes tốt; UFW active; kernel IPv4 forwarding hiện là 0 |
| E | Chỉ nối WAN-LAB; không có route/default route tới LAN-LAB; HTTP demo nghe đúng IP:8080 |
| Quản trị | Dùng console VM đã thử, hoặc interface quản trị riêng có policy giữ nguyên |

Tại R, UFW baseline là incoming deny, outgoing allow và routed deny. Rule quản trị đã được kiểm chứng, không sửa trong bài. Framework chưa bị tùy chỉnh; chưa có NAT table block trong `/etc/ufw/before.rules` cho ca này và chưa có runtime NAT rule cần giữ.

E có firewall cho phép HTTP từ cả `192.0.2.10` và `198.51.100.2` trong lab, để bước chưa NAT không bị nhầm với một source ACL ở E. E vẫn không có route trả về C. Dịch vụ demo là dịch vụ thử đã chuẩn bị, không chứa dữ liệu thật.

Bài chỉ làm IPv4 routing và SNAT. Không bật IPv6 forwarding, không NAT66, không DHCP server, không DNS proxy, không đổi default route của host làm việc.

### 2.3. Dừng khi không khớp giả định

Không dùng máy production, máy đang chạy Docker/Kubernetes, VPN gateway hoặc firewall manager khác để áp nguyên các bước này. Không flush/reset để biến một máy có sẵn thành topology lab.

Dừng nếu:

- Không phân biệt được NIC LAN/WAN hoặc đang sửa chính đường quản trị duy nhất.
- UFW chưa phải owner của firewall liên quan.
- NAT ruleset đã có nguồn khác mà bạn chưa hiểu.
- R có sysctl đặc biệt/forwarding cho công việc khác.
- E đã có route về C làm mất đối chứng “thiếu return route”.
- C có một NIC/default gateway khác khiến request đi tắt qua R.
- Console, backup hoặc quyền sudo chưa được kiểm tra.

Thông tin thiếu phải được giải quyết trước. Việc NAT “có vẻ chạy” qua một đường mạng khác không phải kết quả đạt.

## 3. Preflight và baseline

### 3.1. Công cụ và package

Trên từng VM liên quan:

~~~bash
cat /etc/os-release
ip -brief address
ip route
command -v curl
command -v tcpdump
~~~

Trên R thêm:

~~~bash
ufw version
iptables --version
sysctl net.ipv4.ip_forward
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
sudo iptables -t nat -S
~~~

Nếu cần package, cài `ufw`, `curl`, `tcpdump` và bộ công cụ iproute2/iptables theo image bằng APT trước khi cô lập hoặc đổi policy. Không cần tải script gateway từ Internet.

`iptables --version` có thể cho biết đang dùng backend nft hay legacy. Dùng nhất quán công cụ mà UFW của bản cài sử dụng; không tự đổi alternatives hoặc thêm một ruleset nft độc lập trong cùng lượt.

Lệnh read-only iptables ở đây dùng để quan sát backend của UFW. Bài không thêm một NAT runtime riêng rồi quên source lâu dài của nó.

### 3.2. Xác minh hai mạng connected

Trên C:

~~~bash
ping -c 3 192.0.2.1
ip route get 198.51.100.10
~~~

Trên R:

~~~bash
ip route get 192.0.2.10
ip route get 198.51.100.10
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.10:8080/
~~~

Trên E:

~~~bash
sudo ss -ltnp 'sport = :8080'
ip route get 192.0.2.10
~~~

R curl đạt marker `E-LAB` chứng minh đường R–E và dịch vụ E cơ bản tốt. Nó chưa kiểm chứng forwarding C–R–E, vì request đó do R khởi tạo và đi OUTPUT.

Ping có thể bị firewall theo policy. Nếu ping bị chặn, dùng bằng chứng route/neighbor và phép thử đã cấp khác; không tự mở mọi ICMP để làm baseline xanh. Trong lab chuẩn bị trước, các kiểm tra link cần thiết được phép.

### 3.3. Manifest thay đổi và backup

Lượt lab sẽ chạm các đối tượng sau trên Ubuntu:

| Đối tượng | Thay đổi của lab | Cách quay về |
| --- | --- | --- |
| Route runtime trên C | Thêm host route tới E qua R | Xóa đúng host route đã thêm |
| `/etc/ufw/sysctl.conf` trên R | Đặt forwarding IPv4 = 1 | Phục hồi tệp và runtime baseline |
| User routed rule trên R | Cho C tới E:8080 qua hai NIC | Xóa đúng đặc tả rule |
| `/etc/ufw/before.rules` trên R | Thêm một NAT block có SNAT hẹp | Phục hồi source và xóa đúng runtime SNAT nếu còn |
| Runtime conntrack | Tạo state cho các phép thử | Dùng kết nối mới/đợi state, không flush toàn bộ máy |
| E | Giữ dịch vụ, route và firewall baseline | Không đổi trong ca chính |

Trên R, tạo thư mục chưa tồn tại:

~~~bash
sudo test ! -e /root/forward-nat-lab
sudo install -d -m 0700 /root/forward-nat-lab
sudo cp -a -- /etc/ufw/before.rules \
    /root/forward-nat-lab/before.rules.before
sudo cp -a -- /etc/ufw/sysctl.conf \
    /root/forward-nat-lab/sysctl.conf.before
sudo cp -a -- /etc/default/ufw \
    /root/forward-nat-lab/default-ufw.before
~~~

Ghi giá trị sysctl hiện tại, policy/rule và NAT runtime vào phiếu. Chạy từng lệnh, dừng nếu lỗi. Bản copy đúng file chưa tự chứng minh toàn bộ rollback sẽ thành công; phải biết cả source và runtime.

Nếu nguồn do automation quản lý, dùng workflow owner. Không để hai người cùng thêm/xóa rule trong lượt kiểm tra.

## 4. Thêm route phía client, chưa bật forwarding

### 4.1. Chỉ thêm route tới endpoint cần thử

Trên C, sau khi xác nhận chưa có route cùng đích cần giữ:

~~~bash
sudo ip route add 198.51.100.10/32 via 192.0.2.1
ip route get 198.51.100.10
~~~

Host route `/32` chỉ đưa endpoint E qua R, không thay default gateway và không đưa toàn bộ Internet qua VM. Nếu báo route đã tồn tại, dừng để đọc nó; không dùng `replace` ghi đè mù một route đang thuộc công việc khác.

Route get cần cho thấy gateway `192.0.2.1` và source C đúng. Lệnh `ip route` thay runtime; sau reboot route này không tự tồn tại nếu chưa có nguồn mạng lâu dài. Ca lab ngắn chủ đích chỉ dùng runtime trên C.

### 4.2. Dự đoán khi R vẫn forwarding = 0

Trên C:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.10:8080/
~~~

Theo baseline, kết nối chưa thể hoàn tất qua R khi kernel chưa cho chuyển tiếp. Kết quả lỗi cụ thể phụ thuộc cách hệ thống/firewall phản hồi; không viết trước một chuỗi thông báo rồi dùng nó làm tiêu chí duy nhất.

Không thêm NAT để chữa bước này. NAT chưa thay chức năng bật routing trong kernel. Trước tiên cần kiểm soát forwarding và lọc FORWARD.


## 5. Bật forwarding IPv4 và cấp đúng luồng routed

### 5.1. Ghi nguồn lâu dài ở một nơi đã chọn

Trên R:

~~~bash
sudoedit /etc/ufw/sysctl.conf
~~~

Trong nguồn này, đặt một giá trị có hiệu lực, không để các dòng trùng mâu thuẫn:

~~~text
net/ipv4/ip_forward=1
~~~

Lab chọn UFW sysctl file làm nguồn của thay đổi. Không đồng thời thêm cùng setting vào nhiều file `/etc/sysctl.d` rồi bỏ qua thứ tự nạp. Kiểm kê các nguồn hiện có; nếu nguồn khác ghi lại giá trị, cần giải quyết ownership trước.

Áp dụng runtime có chủ đích:

~~~bash
sudo sysctl -w net.ipv4.ip_forward=1
sysctl net.ipv4.ip_forward
~~~

`sysctl -w` chỉ đổi giá trị runtime; lưu nguồn giúp UFW áp dụng lại theo cơ chế framework. Cần kiểm tra sau reload/boot nếu đó là yêu cầu của bài thực hành, không suy từ việc đã sửa tệp.

Kernel ghi rõ `ip_forward` cho phép chuyển packet giữa interface, và thay đổi nó có thể reset các tham số IPv4 khác về mặc định theo vai trò host/router. Vì vậy chỉ dùng trên VM phù hợp của lab; không đổi trên gateway có tuning đặc biệt mà chưa kiểm kê. Xem [Linux IP Sysctl](https://docs.kernel.org/networking/ip-sysctl.html).

### 5.2. Giữ default routed deny, thêm một ngoại lệ

Xem policy:

~~~bash
sudo ufw status verbose
~~~

Lab yêu cầu default routed deny. Nếu khác giả định, dừng để phân tích trước khi thay. Không chuyển `DEFAULT_FORWARD_POLICY` sang ACCEPT chỉ để curl hoạt động.

Xem trước ngoại lệ:

~~~bash
sudo ufw --dry-run route allow \
    in on ens18 out on ens19 \
    proto tcp from 192.0.2.10 to 198.51.100.10 port 8080 \
    comment 'lab-c-to-e-http'
~~~

Khi khớp interface và phạm vi, thêm:

~~~bash
sudo ufw route allow \
    in on ens18 out on ens19 \
    proto tcp from 192.0.2.10 to 198.51.100.10 port 8080 \
    comment 'lab-c-to-e-http'
~~~

Rule này cấp kết nối mới C–E TCP 8080 theo hướng LAN tới WAN-LAB. Nó không cấp cả subnet tới mọi đích, không mở một port 8080 trên chính R và không bật port forwarding từ E vào C.

Trong framework chuẩn, lưu lượng trả lời thuộc established/related được xử lý bằng state rules tương ứng. Không thêm một rule reverse cho mọi kết nối mới từ WAN-LAB vào LAN-LAB chỉ để trả lời HTTP. Nếu framework đã tùy chỉnh, đọc luồng thật trước khi dựa vào giả định đó.

`ufw route` dùng cho packet đi xuyên firewall và còn cần kernel forwarding độc lập, như [ufw(8), Rule Syntax](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html#RULE_SYNTAX) mô tả.

### 5.3. Kiểm tra khi chưa có NAT và thiếu return route

Dùng terminal console riêng trên R:

~~~bash
sudo tcpdump -ni ens19 -nn -c 8 \
    'host 198.51.100.10 and tcp port 8080'
~~~

Từ C tạo một request mới:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.10:8080/
~~~

Dự đoán theo lab: packet request có thể qua R tới E với source vẫn `192.0.2.10`, nhưng E không có route trả về source đó nên TCP chưa hoàn tất. Đọc capture và route E để chứng minh, không chỉ nhìn curl timeout.

`tcpdump -c 8` chờ tối đa số packet đã định; nếu không đủ, Ctrl+C sau phép thử để dừng đúng process. Không để capture chạy vô hạn. Lệnh không in payload bằng `-A`/`-X`; vẫn cần bảo vệ metadata mạng khi lưu/chia sẻ.

Trên E, nếu cần quan sát độc lập:

~~~bash
sudo tcpdump -ni any -nn -c 8 \
    'host 192.0.2.10 and tcp port 8080'
ip route get 192.0.2.10
~~~

Nếu không thấy packet trên ens19 của R, kiểm tra route, forwarding, rule FORWARD và interface trước khi thêm NAT. Nếu E đã trả lời được dù không NAT, baseline có một đường về khác cần ghi nhận; không gán công lao cho một NAT chưa tồn tại.

## 6. Thêm SNAT hẹp vào framework UFW

### 6.1. Nguồn UFW và table NAT

Ca này dùng UFW làm owner. NAT được viết vào `/etc/ufw/before.rules` bằng cú pháp iptables-restore của framework, không thêm một bản runtime riêng ngoài nguồn.

Trên R:

~~~bash
sudoedit /etc/ufw/before.rules
~~~

Theo giả định file chưa có `*nat`, thêm block sau phần header comment và trước block `*filter` đang có, giữ nguyên toàn bộ filter rules:

~~~text
# BEGIN LAB C-TO-E SNAT
*nat
:POSTROUTING ACCEPT [0:0]
-A POSTROUTING -s 192.0.2.10/32 -d 198.51.100.10/32 -o ens19 -p tcp --dport 8080 -j SNAT --to-source 198.51.100.2
COMMIT
# END LAB C-TO-E SNAT
~~~

Dòng `-A` trong file là một dòng hoàn chỉnh. Đây là đoạn thêm, không phải toàn bộ nội dung thay thế file. Đừng xóa `*filter`, các chain UFW hoặc `COMMIT` của table khác.

Ý nghĩa:

| Thành phần | Phạm vi |
| --- | --- |
| `*nat` | Table cho ánh xạ địa chỉ |
| `POSTROUTING` | Điểm sau quyết định route, trước khi packet ra egress |
| `-s 192.0.2.10/32` | Chỉ source client C |
| `-d 198.51.100.10/32` | Chỉ endpoint E |
| `-o ens19` | Chỉ ra đúng interface WAN-LAB |
| `-p tcp --dport 8080` | Chỉ TCP tới dịch vụ demo |
| `--to-source 198.51.100.2` | Source mới là IP tĩnh trên interface ngoài của R |
| `COMMIT` | Kết thúc/commit table trong định dạng restore |

Nếu file đã có NAT block, không chép thêm một khối độc lập cùng table theo phỏng đoán. Cần tích hợp với nguồn hiện có và owner; điều đó nằm ngoài baseline đơn giản của bài.

Khai báo policy ACCEPT của chain trong `*nat` không cấp quyền FORWARD của `*filter`. Nó không thay default routed deny hay rule route allow đã viết.

### 6.2. Đọc diff và kiểm tra candidate

~~~bash
sudo diff -u -- \
    /root/forward-nat-lab/before.rules.before \
    /etc/ufw/before.rules

sudo diff -u -- \
    /root/forward-nat-lab/sysctl.conf.before \
    /etc/ufw/sysctl.conf

sudo iptables-restore --test /etc/ufw/before.rules
~~~

Diff có mã 1 khi có thay đổi là bình thường; phải đọc nội dung. `--test` chỉ parse/construct rồi không commit ruleset theo chức năng công cụ. Nó không gửi packet, không chứng minh E hoạt động và không tạo timed rollback. Xem [iptables-restore(8)](https://manpages.debian.org/bookworm/iptables/iptables-restore.8.en.html).

Dùng đúng binary/backend mà framework của máy dùng. Kiểm tra quyền, table/target được bản cài hỗ trợ và mọi lỗi trước áp dụng. Không chạy lại lệnh restore bỏ `--test` để thay cho UFW reload; có thể flush/thay rule ngoài phạm vi.

Không có người/công cụ khác sửa source giữa lần kiểm tra cuối và áp dụng. Backup của lượt phải khớp baseline hiện tại, không đè thay đổi hợp lệ của người khác.

### 6.3. Áp dụng theo framework, đọc lại runtime

Khi console còn sẵn, candidate kiểm tra đạt:

~~~bash
sudo ufw reload
sudo ufw status verbose
sysctl net.ipv4.ip_forward
sudo iptables -t nat -S POSTROUTING
sudo iptables -t nat -L POSTROUTING -n -v
sudo ufw show raw
~~~

Framework UFW hỗ trợ table bổ sung, mỗi table có `COMMIT`, và cần nạp lại sau sửa rule files; xem [ufw-framework(8)](https://manpages.debian.org/bookworm/ufw/ufw-framework.8.en.html#RULES_FILES).

Đối chiếu:

- UFW vẫn active, incoming/outgoing baseline giữ nguyên và routed vẫn deny.
- Rule routed hẹp của lab còn.
- `net.ipv4.ip_forward` thật sự bằng 1.
- Có đúng một SNAT rule với source/destination/interface/port đã định.
- Không có allow/NAT rộng được thêm ngoài kế hoạch.
- Rule quản trị vẫn cho transport mới nếu có SSH quản lý.

`ufw status` không liệt kê đầy đủ NAT trong before.rules. Không thấy dòng NAT ở bảng đó chưa chứng minh NAT không được nạp; cần quan sát table/runtime phù hợp.

Không tắt rồi bật UFW như một bước đại trà khi có thể dùng reload đúng framework và kiểm tra. Mọi thao tác reload vẫn có thể tác động traffic, nên console và cách phục hồi là điều kiện thực hành.

## 7. Kiểm chứng NAT bằng dữ liệu ở cả hai phía

### 7.1. Request từ C phải hoàn tất

Trên C:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.10:8080/
~~~

Kỳ vọng marker `E-LAB`. Dùng một lần gọi mới sau khi thêm NAT; connection cũ có thể giữ state được tạo trước đó và không được tính lại như bạn mong muốn.

Một dòng curl thành công là bằng chứng ứng dụng của luồng đó, nhưng để chứng minh SNAT cần thêm source quan sát được bên WAN-LAB.

### 7.2. So source trên hai interface của R

Terminal 1 trên R:

~~~bash
sudo tcpdump -ni ens18 -nn -c 8 \
    'host 192.0.2.10 and host 198.51.100.10 and tcp port 8080'
~~~

Terminal 2 trên R:

~~~bash
sudo tcpdump -ni ens19 -nn -c 8 \
    'host 198.51.100.10 and tcp port 8080'
~~~

Tạo request mới từ C. Dự đoán:

| Vị trí | Request tới E | Reply tương ứng |
| --- | --- | --- |
| LAN ens18 | Source C `192.0.2.10` | Destination C `192.0.2.10` |
| WAN ens19 | Source R `198.51.100.2` | Destination R `198.51.100.2` |

Port nguồn có thể được giữ hoặc thay theo ánh xạ NAT; không lấy một source port cố định làm tiêu chí bắt buộc. Ghép thời điểm, tuple và request đang thử để tránh nhầm traffic khác.

Log HTTP hoặc capture trên E cần thấy source của R thay source C. E không có route LAN vẫn trả lời được vì peer mà nó thấy là địa chỉ cùng WAN-LAB. R nhận reply, dùng state để phục hồi destination C và chuyển qua LAN.

### 7.3. Counter NAT không là bộ đếm mọi packet

NAT thường thiết lập mapping theo packet đầu của flow; các packet tiếp theo dùng state. Vì vậy counter ở rule NAT có thể tăng theo số flow/packet khởi tạo khớp thay vì toàn bộ byte ứng dụng.

Counter không đổi khi bạn tái sử dụng một connection chưa chắc là NAT hỏng. Dùng transport mới, capture đúng interface và request ứng dụng; không flush conntrack toàn bộ máy chỉ để ép counter tăng.

Nếu có công cụ conntrack đã cài và được cấp quyền, có thể dùng bộ lọc hẹp để đọc mapping của luồng lab. Không cần xóa state hoặc cài công cụ giữa lúc firewall đang hạn chế chỉ để hoàn thành bài.

### 7.4. Ma trận đối chứng

| Ca | Mục đích | Kết quả dự kiến |
| --- | --- | --- |
| R -> E:8080 | Kiểm tra đường local R–E/app | Đạt, nhưng không chứng minh FORWARD |
| C -> E:8080 | Luồng được cấp | Đạt sau routing/filter/SNAT |
| C -> cổng khác trên E | Chứng minh không cấp mọi TCP port | Chỉ đánh giá nếu cổng đó có listener/baseline thật |
| Client LAN khác -> E:8080 | Chứng minh không cấp cả subnet | Bị chặn nếu client đối chứng có route tốt |
| E khởi tạo vào dịch vụ C | Chứng minh không mở kết nối mới ngược tự động | Không được cấp bởi rule lab |
| Reply E -> C của HTTP đã cấp | Giữ hai chiều của connection | Đạt qua state, không cần reverse allow rộng |

Không coi “port khác không có listener” là bằng chứng firewall đã chặn. Một ca âm đáng tin cần endpoint hoạt động và client có đường tốt trước đó hoặc bằng chứng packet/rule đủ rõ.

Ca chính chỉ yêu cầu luồng C–E:8080 và source NAT được xác minh. Các hàng khác cần hạ tầng bổ sung phải ghi chưa thực hiện nếu không có, không tự bịa PASS.

## 8. Routing không NAT và những biến thể cần tách riêng

### 8.1. Có return route thì có thể không cần NAT

Nếu mạng E biết route tới C/LAN qua `198.51.100.2`, bạn có thể thiết kế routed network giữ nguyên source C. Firewall và forwarding vẫn cần, nhưng SNAT không bắt buộc chỉ vì hai subnet khác nhau.

Trong lab độc lập trên E, một route hẹp có thể là:

~~~bash
sudo ip route add 192.0.2.10/32 via 198.51.100.2
~~~

Đây là nhánh thay thế, không thêm vào ca chính đang dùng nó làm đối chứng thiếu return route. Muốn so sánh, lập lượt riêng: bỏ SNAT đúng cách, giữ route/filter, thêm return route rồi tạo connection mới. Khi đó E cần thấy source C và trả lời được.

Không giữ cả hai phương án rồi suy rằng không NAT vẫn hoạt động. Nếu SNAT còn runtime hoặc state cũ còn, source quan sát có thể vẫn là R.

Routing không NAT giữ rõ source cho logging/ACL nhưng yêu cầu quyền và thiết kế route hai chiều. NAT có thể giảm nhu cầu route về subnet phía trong, nhưng làm peer thấy gateway thay client. Chọn theo mục tiêu, không theo thói quen.

### 8.2. MASQUERADE khi egress động

Với egress có địa chỉ động, có thể dùng MASQUERADE thay SNAT tĩnh trong source của một change set riêng:

~~~text
-A POSTROUTING -s 192.0.2.10/32 -d 198.51.100.10/32 -o ens19 -p tcp --dport 8080 -j MASQUERADE
~~~

Không thêm dòng này bên cạnh rule SNAT hiện tại cho cùng luồng. Nó dùng địa chỉ egress và có hành vi state gắn với interface; vẫn không cấp FORWARD hay route.

Ca chính dùng IP tĩnh, nên giữ SNAT để người học đối chiếu chính xác địa chỉ được chọn. Nếu đổi IP của R, cả source rule, địa chỉ interface và kiểm chứng/rollback phải được cập nhật theo kế hoạch.

### 8.3. DNAT/port forwarding là mục tiêu khác

DNAT đổi destination, ví dụ công bố một port ngoài trỏ tới server phía trong. Nó cần xét prerouting, filter theo đích sau dịch, route/reply, host-local request và có thể hairpin theo topology.

Không thêm một DNAT “cho chiều về” của SNAT trong bài. State connection đã xử lý ánh xạ reverse cho reply của luồng được tạo. Một port forward từ ngoài vào lại cấp một hướng kết nối mới, cần policy riêng.

### 8.4. IPv6 và Internet không tự đi cùng bài IPv4

Bật `net.ipv4.ip_forward` không bật IPv6 forwarding. SNAT IPv4 của bài không tạo NAT64/NAT66, không xử lý DNS và không cung cấp một gateway Internet hoàn chỉnh.

Nếu muốn nối lab ra Internet, đó là scope mới: quyền dùng uplink, route, DNS, egress policy, isolation, logging và tác động mạng phải được thiết kế trước. Không đổi virtual switch sang bridge mạng thật rồi dùng rule lab hẹp hoặc rule rộng sao chép vội.


## 9. Chẩn đoán bằng điểm quan sát, không thêm rule rộng

### 9.1. Sơ đồ tìm vị trí lỗi

~~~text
C có route qua R?
       |
       v
R thấy request trên LAN?
       |
       v
Kernel forwarding = 1, route R đúng?
       |
       v
FORWARD filter cấp request?
       |
       v
R thấy request trên WAN, source đã đổi?
       |
       v
E nghe dịch vụ và trả về R?
       |
       v
R phục hồi mapping, reply ra LAN?
       |
       v
C nhận TCP/HTTP đúng?
~~~

Mỗi câu cần bằng chứng. Nếu packet chưa vào R, chưa nên sửa SNAT. Nếu WAN đã có source R đúng nhưng E không trả lời, kiểm tra E/app/ACL trước. Nếu E trả về R nhưng LAN không có reply, xem state/filter/route trên R.

### 9.2. Bảng triệu chứng

| Triệu chứng | Nguyên nhân cần phân biệt | Kiểm tra ưu tiên |
| --- | --- | --- |
| C không tới được gateway LAN | NIC/mask/virtual switch hoặc host filter | `ip address`, neighbor, topology |
| C route E qua NIC khác | Default route/route cụ thể hoặc policy routing khác | `ip route get E`, `ip rule` |
| R curl E đạt, C curl E lỗi | Luồng OUTPUT khác FORWARD | Forwarding, route rule, NAT và return path |
| Request vào LAN R nhưng không ra WAN | Kernel forward off, route/filter hoặc source validation | Sysctl, route get, UFW raw/counter, topology |
| Rule route allow có nhưng source không khớp | Client thật khác hoặc rule subnet/IP sai | Capture LAN và source selection |
| Packet ra WAN vẫn source C | SNAT chưa nạp, sai match hoặc state cũ | NAT table, interface/đích/port, connection mới |
| WAN source R đúng, E không trả | Dịch vụ/ACL E hoặc route tới R lỗi | Listener E, capture E, connected subnet |
| E trả về R, C chưa nhận | State/filter/route chiều về | Capture hai NIC R, runtime và route LAN |
| HTTP 401/403 thay vì marker | TCP đã tới app, quyền ứng dụng khác | User/token/virtual host; không thêm allow rộng |
| Ping E lỗi nhưng HTTP đạt | Chỉ cấp TCP 8080, không cấp mọi ICMP routed | Đọc phạm vi; không coi ping là test duy nhất |
| NAT counter tăng ít hơn packet capture | Mapping được chọn theo flow đầu | Tạo request mới, đọc state thay vì yêu cầu đếm mọi packet |
| Xóa dòng NAT rồi reload mà rule còn | Table NAT có thể không được xử lý khi source không còn block | Kiểm kê kernel, xóa đúng runtime rule theo manifest |
| Sau boot forwarding quay về 0 | Source chưa được nạp hoặc bị nguồn khác ghi lại | Sysctl sources/UFW integration và giá trị thực |
| Thử NAT thành công ngoài topology | NIC Internet/proxy/đường đi tắt đang tồn tại | Route, proxy, virtual switch và capture source |

Nếu có asymmetric routing hoặc policy phức tạp, reverse-path filtering/source validation có thể tham gia. Không đặt `rp_filter=0` toàn máy như một cách sửa mặc định. Topology ca chính đối xứng; khi phát hiện khác, đọc thiết kế route/sysctl và owner trước.

### 9.3. DNS, proxy và TLS là các biến riêng

Ca dùng IP literal HTTP để tránh trộn DNS/TLS với bài routing. Nếu thay bằng hostname:

- Xác định resolver của C và đường tới resolver.
- Một stub local không có nghĩa query upstream cũng local.
- Kiểm tra redirect và proxy có đưa request ra đường khác không.
- Giữ tên TLS/chứng thư đúng nếu dùng HTTPS.
- Đừng bỏ certificate verification để giải thích một lỗi mạng chưa được tách lớp.

NAT không tự cấp DNS hoặc cấu hình default gateway cho C. Nếu curl IP đạt còn tên lỗi, chưa cần thay NAT rule.

### 9.4. Giữ log/capture có phạm vi

Dùng filter theo C/E và TCP 8080, có giới hạn số packet và thời gian quan sát. Ghi interface, hướng, source/destination, timestamp, mã thoát curl và marker. Không cần chụp payload đầy đủ hay lưu private key/token.

Nếu log UFW không có một dòng mong đợi, xem mức log/rate limit và counter; vắng log chưa chứng minh packet không bị chặn. Nếu không thấy packet trên interface, cũng kiểm tra mình đã chọn đúng interface/namespace.

## 10. Hoàn tác đúng source và runtime

### 10.1. Dừng lượt thử và giữ đường quản trị

Dừng các curl/capture thuộc lượt lab, giữ console. Ghi trạng thái cuối trước khi dọn để biết điều gì đã được chứng minh. Không reboot để thay cho rollback: reboot có thể áp source sai hoặc che mất runtime cần quan sát.

Ca này không dùng R làm gateway cho công việc khác. Nếu phát hiện có client khác đang phụ thuộc, không tắt forwarding hay xóa rule dùng chung; xác định lại ownership/phạm vi trước.

### 10.2. Bỏ host route chỉ do lab thêm trên C

Trên C:

~~~bash
sudo ip route del 198.51.100.10/32 via 192.0.2.1
ip route get 198.51.100.10
~~~

Chỉ xóa nếu route đó đúng là route do lượt lab thêm. Không dùng flush route hoặc xóa default gateway để dọn một host route.

Nếu đã thử nhánh routing không NAT riêng và thêm return route trên E, bỏ đúng route của nhánh khi quay về:

~~~bash
sudo ip route del 192.0.2.10/32 via 198.51.100.2
~~~

Không chạy lệnh E này trong ca chính chưa từng thêm nó. Ghi rõ nhánh nào đã thực hiện.

### 10.3. Bỏ exception FORWARD của lab trên R

~~~bash
sudo ufw route delete allow \
    in on ens18 out on ens19 \
    proto tcp from 192.0.2.10 to 198.51.100.10 port 8080 \
    comment 'lab-c-to-e-http'
~~~

Đọc lại `ufw status numbered` và `show added`. Default routed deny vẫn giữ; không cần disable toàn UFW để bỏ một exception.

Kết nối đã tồn tại có thể còn state riêng; việc xóa rule cho NEW không phải một mục tiêu thu hồi mọi session. Trong VM cô lập, dừng các client thử và kiểm tra bằng transport mới. Không flush conntrack toàn hệ thống.

### 10.4. Phục hồi nguồn NAT và xử lý rule kernel còn lại

Trên R, khi backup đúng và không có thay đổi người khác cần giữ:

~~~bash
sudo cp -a -- /root/forward-nat-lab/before.rules.before \
    /etc/ufw/before.rules

sudo cmp -- /root/forward-nat-lab/before.rules.before \
    /etc/ufw/before.rules

sudo iptables-restore --test /etc/ufw/before.rules
~~~

Đây là source baseline không có NAT block của lab. Tuy nhiên, một lần nạp lại file không nhắc table NAT không phải bằng chứng các rule NAT cũ trong kernel đã bị xóa. Phải quan sát runtime.

Kiểm tra đúng rule đã thêm:

~~~bash
sudo iptables -t nat -S POSTROUTING

sudo iptables -t nat -C POSTROUTING \
    -s 192.0.2.10/32 -d 198.51.100.10/32 -o ens19 \
    -p tcp --dport 8080 -j SNAT --to-source 198.51.100.2
~~~

Nếu rule còn tồn tại đúng như manifest, xóa đúng một rule đó:

~~~bash
sudo iptables -t nat -D POSTROUTING \
    -s 192.0.2.10/32 -d 198.51.100.10/32 -o ens19 \
    -p tcp --dport 8080 -j SNAT --to-source 198.51.100.2
~~~

Đây là bước thu hồi runtime thuộc chính change set trong môi trường UFW/backend đã xác định, sau khi source đã được phục hồi để không tái thêm nó. Không thêm/xóa rule của owner khác hoặc lặp `-D` mù quáng. Nếu rule không còn, ghi trạng thái; nếu có bản trùng ngoài kế hoạch, điều tra lý do và ownership trước khi dọn.

Không dùng `iptables -t nat -F` hoặc `nft flush ruleset` để thay cho một lần xóa exact rule. Trên máy có NAT cho dịch vụ khác, flush rộng có thể cắt toàn bộ đường kết nối của họ.

### 10.5. Phục hồi nguồn sysctl và runtime ban đầu

Trên R:

~~~bash
sudo cp -a -- /root/forward-nat-lab/sysctl.conf.before \
    /etc/ufw/sysctl.conf

sudo cmp -- /root/forward-nat-lab/sysctl.conf.before \
    /etc/ufw/sysctl.conf

sudo ufw reload
~~~

Đọc output và trạng thái sau reload. Vì baseline lab đã ghi forwarding = 0, đặt lại runtime theo giá trị đó:

~~~bash
sudo sysctl -w net.ipv4.ip_forward=0
sysctl net.ipv4.ip_forward
sudo ufw status verbose
sudo iptables -t nat -S POSTROUTING
sudo ufw show added
~~~

Không dùng giá trị 0 nếu baseline thực của một gateway khác là 1. Thay đổi `ip_forward` có thể ảnh hưởng tham số mạng khác như đã nêu, nên hoàn tác theo baseline và kiểm tra phạm vi lab.

Nếu file `/etc/default/ufw` không bị sửa thì không chép backup đè chỉ vì đã có bản sao. Nguyên tắc là phục hồi những nguồn đã đổi, giữ rõ diff. Nếu có thay đổi ngoài kế hoạch, ghi và xử lý theo owner thay vì âm thầm che đi.

### 10.6. Tiêu chí rollback đạt

- Route host trên C của lab không còn.
- Rule routed của lab không còn, UFW vẫn active với policy baseline.
- Before.rules và sysctl source trở lại đúng trạng thái trước.
- Exact SNAT rule runtime không còn.
- Forwarding runtime trở lại giá trị đã ghi.
- Đường quản trị vẫn hoạt động.
- Kết nối lab mới không còn được cấp qua R.
- Backup/log/capture được giữ hoặc dọn theo chính sách đã định.

Xóa NAT rule không hứa thu hồi ngay mọi mapping của flow đã tồn tại. Mục tiêu rollback ở đây là source/runtime của cấu hình và kết quả với connection mới. Nếu yêu cầu thu hồi state hiện hành, đó là thao tác riêng cần filter/ownership và đánh giá tác động, không được thay bằng flush toàn bộ.

## 11. Persistence và giới hạn triển khai

### 11.1. Ba nguồn lâu dài khác nhau

| Thành phần | Nguồn cần quản lý nếu giữ lab sau boot |
| --- | --- |
| Địa chỉ/interface/route | Network manager/Netplan hoặc nguồn của image |
| Kernel forwarding | Source sysctl đã chọn, không bị nguồn khác ghi đè |
| Filter/NAT | UFW user rules và framework files được quản lý |

Lệnh `ip route add` trên C và `sysctl -w` trên R là runtime. Source UFW được lưu không tự tạo route của C hay địa chỉ của E.

Bài không thay Netplan để tránh mở rộng phạm vi. Nếu muốn làm gateway bền vững, cần một lượt riêng có source network phù hợp, backup, console và kiểm tra sau boot. Đừng sao chép một file Netplan tổng quát đè lên image không biết renderer/interface đang dùng.

### 11.2. Kiểm tra sau boot là một ca riêng

Trước reboot, source phải hợp lệ, VM có thể gián đoạn, console dùng được và không có job phục hồi transient bị hiểu nhầm là tồn tại bền vững.

Sau boot, kiểm tra địa chỉ/route, forwarding thực, UFW active, route rule và NAT table. Sau đó tạo connection mới từ C theo topology đã được phục hồi. Không chỉ nhìn một file có dòng `=1` rồi gọi là PASS.

### 11.3. Những điều bài chưa chứng minh

Một luồng TCP 8080 qua NAT không chứng minh:

- Toàn bộ Internet, DNS, UDP hoặc mọi cổng đã hoạt động.
- Khả năng xử lý tải lớn, PMTU, failover hoặc asymmetric routing.
- Security của một gateway production có nhiều tenant.
- IPv6 routing/NAT64/NAT66.
- Published container ports hoặc các rule do Docker/Kubernetes tạo.
- Việc khởi động lại giữ toàn bộ cấu hình nếu chưa thử persistence.

Ghi đúng giới hạn giúp người học không đưa một lab nhỏ thành cấu hình mạng thật thiếu điều kiện.

## 12. Bài tập độc lập

### 12.1. Đề bài

Các tình huống sau độc lập. Giải bằng phân tích hoặc VM cô lập có console; không tạo gateway trên mạng thật để thử.

**Bài 1 — Một lệnh NAT chưa đủ**

R có rule SNAT chính xác, nhưng `net.ipv4.ip_forward=0`. C có route tới E qua R. Vì sao request chưa đi qua? Cần phân biệt những lớp nào trước khi đổi rule?

**Bài 2 — Rule cho host thay cho rule route**

Người thực hiện thêm `ufw allow 8080/tcp` trên R, rồi thấy C vẫn không tới E:8080. Rule đó tác động loại traffic nào? Hãy nêu cách biểu đạt luồng routed hẹp của lab.

**Bài 3 — R curl đạt, C curl lỗi**

R gọi E:8080 đạt marker. Người thực hiện kết luận route và firewall gateway chắc chắn đã hoàn chỉnh. Lệnh đó chưa kiểm chứng điều gì? Cần quan sát ở hai interface và phía E ra sao?

**Bài 4 — Không NAT, không đường về**

Forwarding = 1, route filter đã cấp, packet từ C ra ens19 giữ source C, E nhận được nhưng không có route về LAN. Có hai hướng thiết kế nào có thể giải quyết reply path? Mỗi hướng khiến E thấy source nào?

**Bài 5 — Source trên hai NIC**

LAN capture thấy `192.0.2.10:51000 -> 198.51.100.10:8080`. WAN capture thấy `198.51.100.2:51000 -> 198.51.100.10:8080`. Reply đi về `198.51.100.2:51000`. R dùng cơ chế gì để trả nó về C? Có phải thêm DNAT mới cho chiều reply không?

**Bài 6 — Dọn source rồi rule kernel còn**

Sau khi chép lại before.rules không có `*nat`, một lần reload vẫn để exact SNAT rule cũ tồn tại. Vì sao “file đã sạch” chưa đủ? Hoàn tác nên làm gì và vì sao không flush NAT table?

**Bài 7 — MASQUERADE và SNAT cùng luồng**

Egress R có IP tĩnh. Một người thêm cả SNAT và MASQUERADE cùng source/đích/port để “dự phòng”. Điều đó có cần không? Hãy chọn kiểu phù hợp cho static và mô tả khi nào cân nhắc kiểu còn lại.

**Bài 8 — Counter ít hơn packet**

NAT rule tăng một số nhỏ trong khi capture có nhiều packet của HTTP flow. Có thể kết luận rule chỉ NAT vài packet rồi bỏ qua các packet khác không? Cần hiểu mapping/state và cách tạo đối chứng nào?

**Bài 9 — Đối chứng port không nghe**

C không kết nối được E:9090, nhưng E không hề có listener 9090. Có đủ bằng chứng rule routed đã chặn cổng này chưa? Cần thêm điều kiện/bằng chứng gì?

**Bài 10 — Sau reboot mất đường**

NAT source còn trên R, nhưng route `/32` chỉ thêm bằng lệnh ip trên C và không được lưu. Sau reboot C không tới E. Vì sao không nên sửa SNAT trước? Có những nguồn persistence nào cần kiểm tra?

### 12.2. Tự đối chiếu

**Bài 1:** NAT không bật chuyển tiếp kernel. Kiểm tra route C/R, forwarding, FORWARD filter, NAT và return path theo từng lớp. Không thêm allow rộng hoặc NAT trùng để sửa một sysctl chưa bật.

**Bài 2:** Rule thông thường mở cho traffic tới chính R:8080, không cấp C đi xuyên R. Dùng `ufw route allow in on ens18 out on ens19 proto tcp from 192.0.2.10 to 198.51.100.10 port 8080` theo interface/source/đích thật, giữ routed deny.

**Bài 3:** Request do R khởi tạo đi OUTPUT, không thử forwarding từ C, NAT source C hay đường reply qua hai NIC. Quan sát C request vào LAN, qua WAN, source ở E và reply trở lại; ghép với connection mới và marker.

**Bài 4:** Có thể thêm return route phù hợp trên E/upstream và giữ source C, hoặc dùng SNAT trên R khiến E thấy source R cùng mạng và trả về R. Cả hai vẫn cần route/filter hoạt động; chọn theo thiết kế và thử riêng, không giữ lẫn rồi đoán.

**Bài 5:** Conntrack/NAT state giữ mapping và áp reverse translation cho reply, đưa destination trở lại C. Không cần một DNAT mới cho response của flow đó. DNAT công bố port là một hướng kết nối mới khác.

**Bài 6:** Source không nhắc table NAT chưa chứng minh kernel đã xóa rule đã nạp trước. Xác minh đúng backend, xóa exact runtime rule thuộc change set, kiểm tra lại và giữ source baseline không tái thêm nó. Flush table có thể xóa NAT của các dịch vụ khác.

**Bài 7:** Không cần cặp rule chồng cùng ý định. Static dùng SNAT với source chỉ rõ như ca chính; MASQUERADE được cân nhắc khi địa chỉ egress động và có hành vi phù hợp interface. Chọn một source quản lý và kiểm chứng runtime.

**Bài 8:** Không. Rule NAT thường chọn mapping cho đầu flow; packet tiếp theo dùng state. Dùng một connection mới, capture hai phía và source ở E; không yêu cầu counter NAT phải bằng số packet ứng dụng, không flush state toàn máy.

**Bài 9:** Chưa. Port không nghe cũng gây lỗi kết nối dù firewall cho qua. Cần endpoint có listener/ACL/route tốt cùng baseline, hoặc bằng chứng packet/rule đủ rõ để gán nguyên nhân chặn.

**Bài 10:** Route runtime trên C có thể mất, nên packet chưa tới R. Kiểm tra network source/route C, sysctl runtime và nguồn R, UFW/filter/NAT sau boot, listener/route E. Không sửa lớp NAT trước khi xác nhận packet đi tới đúng điểm.

## 13. Phiếu thực hành và tiêu chí hoàn thành

### 13.1. Mẫu ghi kết quả

~~~text
Ubuntu/UFW/backend và người giữ lượt thay đổi:
Virtual networks đã cô lập:
Console/đường quản trị đã thử:

C: IP, NIC, route trước/sau
R: LAN NIC/IP, WAN NIC/IP, connected routes
E: IP/NIC, listener, ACL và return route baseline
Proxy/DNS/IPv6 có nằm ngoài ca không:

Forwarding baseline và source sysctl:
UFW incoming/outgoing/routed baseline:
NAT source/runtime trước:
Backup và manifest:

Route C đã thêm:
Rule FORWARD chính xác:
SNAT source/destination/interface/protocol/port:
Diff và kết quả candidate test:
Reload và runtime đọc lại:

R -> E baseline:
C -> E trước forwarding:
C -> E khi forward/filter có nhưng chưa NAT:
Source trên LAN/WAN:
Source E thấy sau NAT:
HTTP marker, exit code và thời gian:
Đối chứng bổ sung nào thực sự đã thử:

Quyết định giữ/hoàn tác:
Route/rule/source/runtime sau hoàn tác:
Exact NAT rule còn hay đã bỏ:
Forwarding cuối và đường quản trị:
Persistence/boot chưa thử hay đã thử:
Giới hạn và công việc tiếp:
~~~

Không điền sẵn PASS cho lệnh chưa chạy. Không lưu bí mật/payload người dùng vào capture hoặc phiếu.

### 13.2. Điều kiện hoàn thành ca chính

- Topology C–R–E đúng, không có đường tắt hoặc bridge vào mạng thật.
- Người học phân biệt route, kernel forwarding, FORWARD filter và NAT.
- Chỉ host route cần thiết trên C được thêm, default route giữ theo baseline.
- R forwarding được bật từ nguồn/runtime đã biết, routed deny vẫn giữ.
- Rule route chỉ cấp C tới E:8080 qua đúng hai NIC.
- Candidate NAT được validate, nạp qua owner UFW và đọc runtime.
- Request mới C–E đạt marker, capture/source E chứng minh SNAT từ C sang R.
- Chiều reply được giải thích bằng state và quan sát thực, không mở reverse allow rộng.
- Rollback dọn cả source lẫn exact runtime rule/route của lab, có kiểm chứng cuối.
- Những nhánh chưa thử như boot, IPv6 hoặc Internet được ghi giới hạn.

### 13.3. Tra cứu theo bản cài

~~~bash
man ufw
man ufw-framework
man ip-route
man sysctl
man iptables-restore
man iptables-extensions
man tcpdump
~~~

Manual của Ubuntu đang dùng quyết định cú pháp/khả năng thật. Các tài liệu đã dẫn giải thích cơ chế; chúng không thay kiểm kê topology, owner và phép thử trên VM của bạn.
