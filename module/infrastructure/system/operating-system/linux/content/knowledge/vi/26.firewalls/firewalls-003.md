# Thiết lập UFW với chính sách mặc định cho lưu lượng vào và ra

## 1. Chính sách mặc định là điểm kết thúc, không phải toàn bộ firewall

UFW cung cấp giao diện quản lý firewall trên Linux, phù hợp với nhiều ca bảo vệ máy trạm và máy chủ Ubuntu. Khi một luồng không được quyết định bởi các rule liên quan trước đó, chính sách mặc định cho hướng của nó mới có vai trò quyết định. Vì vậy cần đọc policy cùng rule, trạng thái kết nối và cấu trúc xử lý thực tế.

Một baseline thường dùng cho host là:

~~~bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
~~~

Ý định: không nhận các kết nối vào mới ngoài những trường hợp được cấp, trong khi host có thể khởi tạo kết nối ra phục vụ DNS, cập nhật, ứng dụng và quản trị. Đây là điểm xuất phát cần điều chỉnh theo vai trò máy, không phải một cấu hình đầy đủ cho mọi server.

UFW có thể có rule cho loopback, kết nối đã được theo dõi và một số giao thức hạ tầng trước khi tới các rule do người dùng thêm. Do đó `deny incoming` không có nghĩa tuyệt đối mọi packet đi vào đều bị drop. Ubuntu Wiki minh họa baseline incoming deny/outgoing allow và nhắc đọc toàn ruleset khi cần hiểu các ngoại lệ: [UFW](https://wiki.ubuntu.com/UFW).

### 1.1. Ba hướng phải phân biệt

| Hướng UFW | Xét với host đang cấu hình | Ví dụ |
| --- | --- | --- |
| `incoming` | Packet được giao cho chính host | Client kết nối SSH vào server |
| `outgoing` | Packet do process trên host gửi ra | Server gọi API, truy vấn DNS upstream |
| `routed` | Packet đi xuyên host để tới máy khác | Host làm router/VPN gateway, traffic qua bridge/container tùy mô hình |

Lưu lượng mà host chuyển tiếp không tự trở thành `outgoing` chỉ vì nó rời một card mạng. Bài tập trung vào host endpoint, không cấu hình router, NAT hay container networking.

Nếu một container được publish port hoặc host đang làm gateway, trước tiên xác định đường packet. Không dùng kết quả của hai policy incoming/outgoing để tuyên bố đã kiểm soát mọi traffic qua máy.

### 1.2. Ví dụ đọc hướng và cổng

Server `S` nghe SSH tại TCP 22. Client `C` dùng cổng tạm thời 49152:

~~~text
C:49152  --->  S:22        Kết nối mới vào S
C:49152  <---  S:22        Phản hồi của kết nối đó

S:53000  --->  DNS:53      Truy vấn được S khởi tạo
S:53000  <---  DNS:53      Phản hồi tương ứng về S
~~~

Trường `to ... port` của một rule egress thường là cổng đích của dịch vụ, không phải source port tạm thời của process local. Khi cho DNS ra, thông thường cần xét đích port 53, không phải khóa source port local thành 53.

UFW tiêu chuẩn là stateful: các packet thuộc kết nối đã được chấp nhận có thể được xử lý bằng state/conntrack rules. Khi host nhận SSH được phép, bạn không mặc định cần thêm `allow out 22/tcp` chỉ để trả lời SSH đó. Lệnh allow out 22 lại có thể cho process trên host khởi tạo SSH tới máy khác.

### 1.3. Allow, deny và reject

| Hành động | Ý nghĩa thực hành | Điều không suy ra được |
| --- | --- | --- |
| `allow` | Cho qua theo rule/policy và các lớp liên quan | Dịch vụ chắc chắn đang nghe hoặc user đã xác thực |
| `deny` | Chặn theo kiểu drop trong cách dùng UFW thông thường | Client luôn nhận ngay một thông báo từ chối |
| `reject` | Từ chối chủ động theo giao thức/cơ chế hỗ trợ | An toàn hơn trong mọi topology |

Một timeout không chỉ có một nguyên nhân; route, cloud firewall hoặc dịch vụ mất phản hồi cũng có thể gây timeout. Một lỗi “connection refused” có thể từ một listener không tồn tại hoặc thiết bị reject. Luôn ghép kết quả client với listener, rule và log.

## 2. Dữ kiện lab và hai nhánh độc lập

### 2.1. Ca chính: incoming deny, outgoing allow

| Thành phần | Dữ kiện mẫu |
| --- | --- |
| Server Ubuntu S | `192.0.2.20`, static IPv4 |
| Client quản trị C | Server thật sự nhìn thấy source `192.0.2.10` |
| SSH | TCP 22, user `labadmin` đã đăng nhập và sudo được |
| Dịch vụ HTTP demo trên S | TCP 8080, bind vào `192.0.2.20`, trả marker `S-LAB` |
| Endpoint egress A | `198.51.100.80:8080`, trả marker `A-LAB` |
| Endpoint egress B | `198.51.100.81:8080`, trả marker `B-LAB` |
| DNS của nhánh egress | Upstream `192.0.2.53`, hỗ trợ UDP và TCP 53 |
| NTP của nhánh egress | `192.0.2.123`, UDP 123 |
| Đường phục hồi | Console VM đã thử đăng nhập và có sudo |

Các IP là dữ kiện minh họa cho mạng lab, không phải dịch vụ công cộng để gửi thử. Các marker là kết quả dự kiến do lab chuẩn bị, không phải output đã chạy trên máy của bạn.

Ca chính giả định một VM mới dùng cho bài:

- UFW đã được cài nhưng đang inactive; chưa có rule người dùng và chưa chỉnh framework.
- Không có Docker/Kubernetes, VPN gateway, firewall manager khác hoặc script cùng quản lý rule.
- Network, SSH, route, key/MFA và cloud firewall đã tốt từ baseline.
- Có dịch vụ demo được chuẩn bị trước; không cần cài/chạy Python hay mở dịch vụ thật ra Internet để luyện.
- Không đổi cổng SSH, authentication, địa chỉ IP hoặc default route trong bài.
- Nếu dùng IPv6 thực tế, có dữ kiện IPv6 riêng và kiểm tra tương ứng; không tự coi nhánh IPv4 đã đại diện IPv6.

Nếu máy không đúng giả định, không dùng `ufw reset` để ép nó thành “máy mới”. Lưu hiện trạng và chuyển sang VM riêng hoặc thiết kế migration theo policy đang có.

### 2.2. Nhánh tùy chọn: incoming deny, outgoing deny

Nhánh này bắt đầu sau khi baseline ca chính đã được kiểm chứng. Trong cửa sổ lab ngắn, host chỉ cần:

- SSH vào từ C.
- DNS upstream nêu trên nếu muốn dùng tên.
- NTP tới server đã chuẩn bị nếu tiến trình đồng bộ thời gian cần hoạt động.
- TCP tới endpoint A:8080.

Endpoint B dùng làm đích đối chứng bị chặn. Cả A và B phải truy cập được trước khi đổi egress policy. Nếu B đã hỏng sẵn, một timeout sau thay đổi không chứng minh firewall chặn đúng.

Nhánh egress là môi trường thử có phụ thuộc hữu hạn, không phải whitelist production. APT, Snap, telemetry, registry, SMTP, backup, LDAP, proxy và cloud agent có thể cần thêm đích/giao thức. Không chuyển máy vận hành sang deny outgoing mà chưa kiểm kê các phụ thuộc đó.

### 2.3. Chuẩn bị công cụ trước khi hạn chế egress

Trên S:

~~~bash
cat /etc/os-release
ufw version
command -v ssh
command -v curl
command -v ss
~~~

Nếu thiếu UFW/curl, cài bằng APT theo quy trình của môi trường trước khi đổi firewall:

~~~bash
sudo apt update
sudo apt install ufw curl
~~~

Cài gói không đồng nghĩa firewall đã được bật. Không cần thêm PPA hay package ngoài để làm bài.

## 3. Ghi hiện trạng và giữ đường quản trị

### 3.1. Kiểm tra UFW và listener

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
sudo ss -ltnp
ip -brief address
ip route
printf 'SSH_CONNECTION=%s\n' "$SSH_CONNECTION"
~~~

`status verbose` cần được đọc để biết UFW active/inactive và policy khi active. `show added` giúp đọc rule đã cấu hình; nó không thay cho kiểm tra trạng thái runtime. Khi inactive, rules cấu hình vẫn có thể tồn tại để dùng ở lần enable sau.

`SSH_CONNECTION` trong phiên SSH có source/destination theo server nhìn thấy. Qua NAT/bastion, source có thể không phải IP Wi-Fi của laptop. Rule chỉ cho `192.0.2.10` sẽ sai nếu server thực sự thấy một địa chỉ khác.

SSH listener có thể do service hoặc systemd socket giữ. Dùng `ss` và unit thực để xác nhận port; không mặc định profile mang tên OpenSSH luôn theo port đã đổi.

### 3.2. Thử baseline trước khi dùng làm đối chiếu

Trên C, tạo transport mới:

~~~bash
ssh -o ControlMaster=no \
    -o ControlPath=none \
    -o ConnectTimeout=10 \
    -p 22 labadmin@192.0.2.20
~~~

Giữ host key checking, key/bastion/MFA thật của môi trường. Sau đăng nhập, xác nhận user, host và quyền sudo phù hợp. Giữ phiên quản trị cũ trong toàn bộ thao tác.

Trên S:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.80:8080/

curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.81:8080/
~~~

Trên C, khi dịch vụ demo S đang nghe:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://192.0.2.20:8080/
~~~

Ghi marker/status thật. `--noproxy '*'` tránh biến proxy làm curl đi đường khác. Không dùng dữ liệu thật hoặc token trong các HTTP demo.

### 3.3. Sao lưu nguồn và ghi rollback

Với VM đúng ca mới, tạo một thư mục riêng chưa tồn tại:

~~~bash
sudo test ! -e /root/ufw-policy-lab
sudo install -d -m 0700 /root/ufw-policy-lab
sudo cp -a -- /etc/ufw /root/ufw-policy-lab/etc-ufw.before
sudo cp -a -- /etc/default/ufw /root/ufw-policy-lab/default-ufw.before
sudo ufw status verbose
sudo ufw show added
~~~

Chạy từng bước, dừng khi có lỗi. Ghi kết quả lệnh vào phiếu hoặc log quản trị được bảo vệ. Backup phải phục hồi được, không chỉ có một thư mục mang tên backup.

Kế hoạch quay về của ca chính là trạng thái UFW inactive ban đầu cùng nguồn đã sao lưu; console dùng để thao tác nếu SSH mất. Việc disable chỉ được chọn trong ca cô lập này vì baseline đúng là inactive. Trên máy đang có firewall bảo vệ dịch vụ thật, tắt toàn UFW không phải một rollback phù hợp.

Nếu nguồn do công cụ quản lý cấu hình sở hữu, backup file local chưa đủ; cần thay source chuẩn và rollback bằng workflow của owner. Không restore chéo một snapshot iptables/nftables lên máy do UFW quản lý mà chưa hiểu tương tác.

### 3.4. Thời điểm dễ mất SSH

Enable UFW hoặc đổi default policy có thể tái nạp rule và ảnh hưởng connection. Một phiên cũ vẫn hoạt động cũng không chứng minh kết nối mới được chấp nhận. Chuẩn bị rule SSH trước enable, có console độc lập và thử transport mới sau từng bước có tác động.

Hành vi remote management và việc chuẩn bị rule trước enable được mô tả tại [ufw(8), Remote Management](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html#REMOTE_MANAGEMENT). Bài không dùng `--force enable` để bỏ qua prompt khi người học chưa đọc được ảnh hưởng.


## 4. Thiết lập baseline incoming deny, outgoing allow

### 4.1. Viết rule quản trị trước khi bật

Trên S của lab, xem trước rule SSH:

~~~bash
sudo ufw --dry-run allow in proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 22 \
    comment 'lab-admin-ssh'
~~~

Đọc source, destination, protocol và port. Khi khớp dữ kiện thật, thêm rule:

~~~bash
sudo ufw allow in proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 22 \
    comment 'lab-admin-ssh'
~~~

Rule có nghĩa cho client đó khởi tạo TCP tới port 22 ở địa chỉ S. Nó không cấp quyền đăng nhập SSH cho một user, không thay key/MFA và không cho mọi traffic từ client vào mọi cổng.

Nếu địa chỉ local là DHCP, có nhiều interface hoặc endpoint qua NAT, không chép máy móc địa chỉ đích này. Chọn phạm vi đúng với thiết kế và kiểm tra địa chỉ mà host thực nhận. Nếu cần VPN/bastion, source phải theo điểm cuối mà S nhìn thấy.

Bài không dùng `ufw allow from 192.0.2.10` vì dạng đó rộng hơn việc chỉ mở SSH. Cũng không dùng một profile OpenSSH chưa được đọc. Có thể xem profile bằng `ufw app info OpenSSH` nếu tồn tại; profile là mô tả cổng, không tự phát hiện mọi cấu hình daemon tùy chỉnh.

### 4.2. Đặt rõ hai default policy

~~~bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
~~~

Chạy từng lệnh và đọc kết quả. Viết rõ cả hai để baseline có chủ đích, thay vì dựa vào giá trị được cho là mặc định của image.

Chuyển default policy không tự chuyển đổi hay xóa các rule có sẵn. Ví dụ một `allow in` rộng vẫn có thể cho qua traffic dù default incoming là deny. Vì vậy bài bắt đầu từ VM không có rule người dùng; trên hệ thống có sẵn phải phân loại từng rule và thứ tự trước khi migration.

Nếu host đang active thay vì đúng giả định inactive, các lệnh này là thay đổi runtime có thể tác động ngay. Dừng để lập kế hoạch và giữ đường phục hồi; không tiếp tục với tư duy “chỉ đang soạn config”.

### 4.3. Kiểm tra IPv6 và phạm vi host

Xem `/etc/default/ufw` để xác nhận giá trị `IPV6` trong môi trường. Với host có IPv6 cần được quản lý, giữ hỗ trợ IPv6 của UFW theo thiết kế, thường là `IPV6=yes`. Một rule dùng địa chỉ IPv4 cụ thể ở trên chỉ cấp IPv4; muốn quản trị qua IPv6 phải có rule phù hợp với địa chỉ IPv6 thật.

Không đặt `IPV6=no` rồi tuyên bố đã tắt IPv6 toàn hệ điều hành. Đó là tùy chọn của UFW, có hành vi riêng theo framework; nó không thay chính sách địa chỉ/route/kernel của máy.

Ở nhánh IPv4 của lab, không có đường IPv6 quản trị cần mở. Nếu bạn có cả A/AAAA, cần hoàn tất ma trận IPv6 trước enable, không chỉ thêm rule IPv4 rồi hy vọng client dùng IPv4.

### 4.4. Bật logging vừa đủ và enable

~~~bash
sudo ufw logging low
sudo ufw --dry-run enable
sudo ufw show added
sudo ufw enable
~~~

`--dry-run` cho biết thay đổi dự kiến; nó không tạo sandbox mạng, không gửi thử SSH và không hẹn rollback. Khi enable cảnh báo có thể làm gián đoạn SSH, chỉ tiếp tục nếu rule quản trị đúng và console đã sẵn.

UFW enable cũng cấu hình để firewall được nạp ở boot theo tích hợp của hệ thống. Đừng chỉ đọc `systemctl status ufw` rồi kết luận rule đang chặn đúng; một service nạp firewall có thể hiện `active (exited)` sau khi hoàn thành công việc.

Cú pháp bật/tắt, rule theo nguồn và dry-run được Ubuntu hướng dẫn trong [Firewall](https://ubuntu.com/server/docs/how-to/security/firewalls/). Trên bản cài cụ thể, dùng `man ufw` để đối chiếu tùy chọn được hỗ trợ.

### 4.5. Đọc lại policy và runtime

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
sudo ss -ltnp 'sport = :22'
~~~

Kết quả cần đối chiếu:

- UFW active.
- Incoming mặc định deny, outgoing mặc định allow.
- Rule SSH có source, đích và TCP port đúng.
- SSH listener còn ở endpoint dự kiến.
- Không có allow rộng ngoài kế hoạch hoặc deny cũ xung đột.

Trường routed có thể hiển thị theo trạng thái/version; không coi nó là egress của process local. Bài không bật IP forwarding hay cấp route allow.

Nếu chỉ thấy `Status: inactive`, rule đã thêm chưa tạo policy bảo vệ runtime như mục tiêu. Nếu rule đúng nhưng dịch vụ không nghe, firewall không tự khởi động dịch vụ đó.

## 5. Kiểm chứng baseline bằng kết nối mới

### 5.1. SSH từ nguồn được phép

Trên C, terminal mới:

~~~bash
ssh -o ControlMaster=no \
    -o ControlPath=none \
    -o ConnectTimeout=10 \
    -p 22 labadmin@192.0.2.20
~~~

Ghi thời điểm, source trong `SSH_CONNECTION`, user và quyền quản trị cần thiết. Chỉ khi transport mới thành công mới coi đường SSH đã qua bước kiểm tra này. Một phiên cũ vẫn gõ được có thể chỉ là state cũ.

Nếu có source lab thứ hai không được cấp, có thể thử xác nhận không tạo được SSH mới từ đó. Không dùng đường đó làm đường phục hồi duy nhất. Một ca từ chối phải được đối chiếu với baseline/listener để phân biệt firewall với lỗi mạng khác.

### 5.2. Dịch vụ 8080 đang nghe nhưng chưa được mở

Trên S:

~~~bash
sudo ss -ltnp 'sport = :8080'
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://192.0.2.20:8080/
~~~

Từ C:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://192.0.2.20:8080/
~~~

Theo giả định lab và không có ngoại lệ khác, request mới từ C vào 8080 chưa được cho phép bởi user rule nên cần bị chặn. Lần curl local trên S giúp kiểm tra ứng dụng, nhưng không thay phép thử qua interface từ C. Loopback/local path có thể qua các rule khác với đường từ ngoài.

Nếu request từ C vẫn thành công, kiểm tra existing connection, user rule rộng, before rules, container/NAT, họ địa chỉ và việc curl dùng proxy. Không kết luận ngay “UFW không hoạt động” chỉ từ một kết quả chưa biết đường packet.

### 5.3. Ngoại lệ cụ thể thắng fallback mặc định

Để thấy sự khác nhau giữa default policy và rule cấp riêng, mở 8080 chỉ cho C:

~~~bash
sudo ufw allow in proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 8080 \
    comment 'lab-http-temporary'
~~~

Lặp request từ C, kỳ vọng `S-LAB`. Default incoming vẫn deny; ngoại lệ này cho đúng luồng của bài được chấp nhận trước khi fallback.

Sau thử, bỏ đúng rule tạm:

~~~bash
sudo ufw delete allow in proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 8080 \
    comment 'lab-http-temporary'
~~~

Đọc lại `ufw status numbered` và tạo request mới để kiểm tra trở lại. Mỗi lần chạy curl riêng thường tạo connection mới; tránh tái sử dụng client connection tồn tại nếu muốn chứng minh policy cho NEW. Không cần xóa conntrack của cả máy để làm phép thử; việc đó có thể ngắt dịch vụ khác.

### 5.4. Egress vẫn hoạt động

Trên S:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.80:8080/

curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.81:8080/
~~~

Với outgoing allow và không có deny riêng, cả hai cần tiếp tục đạt baseline đã ghi. Phản hồi đi vào S không bị xem như một kết nối vào mới hoàn toàn không liên quan; standard state rules xử lý lưu lượng trả lời.

Điều này không cho client A/B quyền tự khởi tạo một dịch vụ bất kỳ vào S. Kết nối mà S chủ động mở và kết nối mà phía ngoài tự khởi tạo là hai ý định khác nhau.

## 6. Nhánh egress: đổi sang outgoing deny có kiểm kê

### 6.1. Khi nào nên chọn outgoing deny?

Chặn mặc định egress giúp buộc host chỉ mở những đường ra được cấp. Nó có ích khi vai trò máy và phụ thuộc đủ rõ để quản lý. Chi phí là phải duy trì danh sách đích, giao thức và quy trình thay đổi khi ứng dụng hoặc hạ tầng đổi.

Một deny outgoing không tự là chống rò rỉ dữ liệu toàn diện. Nếu cho mọi process tới mọi IP TCP 443, nhiều loại ứng dụng vẫn có thể gửi dữ liệu trên cổng đó. UFW rule theo port/IP cũng không xác minh rằng payload là HTTPS hợp lệ, tên miền được duyệt hay process gửi là APT.

Mặt khác, nếu cho quá ít, bạn có thể làm hỏng DNS, đồng bộ thời gian, cập nhật, agent hoặc đăng nhập cần dịch vụ directory bên ngoài. Thời gian sai còn có thể khiến TLS/MFA/certificate lỗi theo cách dễ bị nhầm là firewall chỉ chặn một cổng.

### 6.2. Lập bảng phụ thuộc trước khi deny

| Chức năng | Đích mẫu của lab | Protocol/port | Cách xác minh |
| --- | --- | --- | --- |
| DNS upstream | `192.0.2.53` | UDP 53 và TCP 53 | Query mới, có kiểm tra cả đường TCP nếu cần |
| NTP | `192.0.2.123` | UDP 123 | Trạng thái nguồn/time client và packet tương ứng |
| HTTP API A | `198.51.100.80` | TCP 8080 | Curl trả `A-LAB` |
| Endpoint B đối chứng | `198.51.100.81` | TCP 8080 | Đạt trước thay đổi, bị chặn sau deny |
| SSH inbound | C tới S:22 | TCP 22 | Transport mới và quyền quản trị |
| Phụ thuộc khác | Không nằm trong nhánh cô lập | Phải bổ sung nếu xuất hiện | Kiểm kê trước áp dụng |

Đây là tập dữ kiện của VM lab tĩnh, không phải danh sách tối thiểu chung cho mọi Ubuntu. DHCP, SLAAC, ICMP/ICMPv6, mDNS và các rule framework còn phải được hiểu theo topology. Không xóa before rules chỉ để câu “deny outgoing” có vẻ tuyệt đối hơn.

Nếu thời gian thực hành không đủ để phân tích những dependency xuất hiện, giữ outgoing allow và dừng nhánh tùy chọn. Một policy chặn theo phỏng đoán không phải kết quả cần đạt.

### 6.3. Đọc resolver thật, tránh chỉ nhìn stub loopback

Trên S:

~~~bash
resolvectl status
cat /etc/resolv.conf
~~~

Có thể thấy một stub như `127.0.0.53`. Process ứng dụng gọi stub local chưa đồng nghĩa DNS upstream cũng local; systemd-resolved còn cần kết nối tới DNS server thực của link. Dùng thông tin resolver thực và route để chọn đích egress.

Trong lab, upstream đã được chuẩn bị là `192.0.2.53`. Cho cả UDP/TCP 53 vì DNS có thể dùng TCP theo điều kiện truy vấn/phản hồi. Cho UDP 53 một mình không bảo đảm mọi giao dịch DNS cần thiết đều hoạt động.

Một tên có cache còn trả lời sau thay đổi không chứng minh lookup upstream mới được phép. Kiểm tra với truy vấn kiểm soát chưa có cache hoặc công cụ phù hợp và quan sát resolver thực. Không xóa cache của hệ thống dùng chung chỉ để tạo một phép thử nếu chưa có kế hoạch.

### 6.4. Thêm exception egress trước khi đổi default

Khi outgoing vẫn allow, thêm các rule đã được cấp của nhánh:

~~~bash
sudo ufw allow out proto udp to 192.0.2.53 port 53 \
    comment 'lab-dns-udp'

sudo ufw allow out proto tcp to 192.0.2.53 port 53 \
    comment 'lab-dns-tcp'

sudo ufw allow out proto udp to 192.0.2.123 port 123 \
    comment 'lab-ntp'

sudo ufw allow out proto tcp to 198.51.100.80 port 8080 \
    comment 'lab-api-a'
~~~

Không thêm một allow out tới `Anywhere` chỉ để quá trình chuyển đổi chạy. Rule host/cổng giữ mục tiêu của ca rõ ràng. Các rule được thêm khi outgoing allow có thể chưa tạo khác biệt truy cập, nhưng chuẩn bị exception để đổi fallback sau.

Xem trước và kiểm tra danh sách:

~~~bash
sudo ufw --dry-run default deny outgoing
sudo ufw status numbered
sudo ufw show added
~~~

Xác nhận không có rule `allow out` rộng cho B hoặc mọi đích khiến đối chứng mất ý nghĩa. Không đổi policy trong lúc người/công cụ khác đang thêm rule egress.

### 6.5. Áp dụng khi console và cách quay về đã sẵn

Ca này có console; phương án quay về fallback trước là:

~~~bash
sudo ufw default allow outgoing
~~~

Nếu hệ thống cần cơ chế tự phục hồi có hẹn giờ, chuẩn bị/test job được quản lý với đúng hành động trước khi đổi, cùng deadline và kiểm tra race. UFW không cung cấp một cửa sổ tự xác nhận tương đương “thử rồi tự revert” chỉ bằng lệnh default này.

Khi đã sẵn:

~~~bash
sudo ufw default deny outgoing
sudo ufw status verbose
~~~

Default incoming vẫn deny. Rule SSH vẫn giữ. Đổi outgoing default có thể tác động runtime; giữ phiên cũ, mở transport SSH mới và đối chiếu quyền quản trị. Với framework chuẩn và inbound SSH được cho phép, traffic trả lời SSH không cần một allow out 22 riêng. Nếu framework bị tùy chỉnh, kiểm tra source thực thay vì áp dụng giả định đó.

### 6.6. Kiểm tra đích cho phép và đích đối chứng

Trên S, chạy request mới:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.80:8080/

curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://198.51.100.81:8080/
~~~

Kỳ vọng A đạt còn B không tạo được kết nối mới theo policy. Đọc mã thoát, thời điểm và log/counter tương ứng. Một timeout của B phải được đặt cạnh baseline tốt, route còn đúng và nguồn dịch vụ B vẫn hoạt động; nếu không, chưa có đủ bằng chứng để quy nguyên nhân cho default deny.

Kiểm tra DNS và NTP bằng công cụ của lab. Một lần curl tới IP không kiểm chứng DNS. Một dòng `synchronized: yes` từ trước cũng có thể là trạng thái đã đạt, chưa chứng minh một request NTP mới đã đi được sau policy.

Nếu A cũng lỗi, không thêm allow ngẫu nhiên cho mọi cổng. Phân biệt lỗi route/service, sai IP/protocol, một deny trước đó hoặc rule khác. Khi chưa hiểu trong thời gian đã định, quay về outgoing allow, xác minh phục hồi rồi phân tích.

### 6.7. Kết thúc nhánh egress

Để trở lại baseline ca chính:

~~~bash
sudo ufw default allow outgoing
sudo ufw status verbose
~~~

Thử lại A và B bằng connection mới. Sau khi đã xác nhận fallback cũ, có thể xóa các rule egress riêng của lab theo đúng đặc tả đã thêm. Chúng vốn không cần để mọi traffic ra được allow theo baseline, nhưng để nguyên sẽ gây nhiễu khi đánh giá một lần chuyển đổi egress sau này.

Nếu giữ outgoing deny, ghi rõ các exception và phần chưa kiểm chứng. Không tuyên bố production đã sẵn chỉ nhờ A, DNS và NTP của VM lab hoạt động.


## 7. Đọc policy cùng thứ tự và nguồn rule

### 7.1. Ba báo cáo trả lời ba câu hỏi

| Lệnh | Câu hỏi phù hợp | Giới hạn |
| --- | --- | --- |
| `ufw status verbose` | UFW active không, default policy gì, user rule nào được hiển thị? | Không mô tả mọi rule ở framework hoặc công cụ khác |
| `ufw status numbered` | Rule đang hiển thị có số nào để thao tác? | Số có thể thay sau thêm/xóa; không phải định danh ổn định |
| `ufw show added` | Rule đã được thêm qua CLI theo biểu đạt UFW là gì? | Không phải phép kiểm tra runtime kết nối |
| `ufw show raw` | Xem chi tiết rule/counter qua backend mà báo cáo UFW sử dụng | Cần hiểu chain; không thay kiểm kê mọi nguồn quản lý firewall khác |

Trong framework UFW, before rules được xét trước user rules, rồi đến after rules theo thiết kế của framework. Các file IPv4 và IPv6 tương ứng có thể có hành vi khác nếu ai đó chỉnh riêng. `status` không liệt kê hết nội dung các file này. Sơ đồ nguồn và thứ tự được mô tả trong [ufw-framework(8)](https://manpages.ubuntu.com/manpages/noble/man8/ufw-framework.8.html).

Vì vậy một bảng user rule nhìn có vẻ trống chưa có nghĩa host không có ngoại lệ nào. Tương tự, một default deny hiện ra không chứng minh mọi packet ngoài bảng user đều drop.

### 7.2. Rule cũ không biến mất khi đổi default

Ví dụ phân tích, không thêm vào ca chính:

~~~text
Default: deny incoming
User rule: allow in TCP 8080 từ mọi nguồn
~~~

Một kết nối mới vào 8080 vẫn có thể được phép nhờ rule cụ thể. Người vận hành muốn đóng 8080 cần xử lý rule cho phép đó theo đúng change set; đổi default deny lần nữa không xóa nó.

Ví dụ egress:

~~~text
Default: deny outgoing
User rule: allow out TCP 443 tới mọi đích
~~~

Process trên host vẫn có thể khởi tạo TCP tới nhiều IP trên 443. Đó không phải lỗi default policy: exception đã cho đường đi. Đừng viết báo cáo “chỉ có API A” nếu rule thực tế cho mọi IP của một cổng phổ biến.

Thứ tự cũng cần đọc khi có rule allow/deny chồng lấn. Không dựa vào cảm giác rằng “deny luôn thắng allow” hoặc “rule mới nhất luôn thắng”. Dùng luồng xét thực tế và các chain/framework liên quan.

### 7.3. Sửa rule qua CLI và sửa framework có cách áp dụng khác

Khi UFW active, các lệnh CLI thêm/xóa rule được áp dụng theo thao tác của UFW; không cần thêm reload bắt buộc sau mọi lần add. Đổi default policy là một thao tác có phạm vi riêng, cần giữ đường dự phòng.

Nếu sửa trực tiếp before/after files hoặc cấu hình framework, việc lưu tệp chưa tự làm runtime thay đổi; cần quy trình reload và kiểm tra phù hợp. Bài không yêu cầu sửa trực tiếp framework để dựng hai policy mặc định.

Không điều khiển song song bằng các lệnh iptables/nft thủ công rồi quên rằng UFW hoặc công cụ quản lý có thể nạp lại nguồn và thay trạng thái. Phân biệt source lâu dài với runtime là phần bắt buộc của migration.

### 7.4. Profile ứng dụng không phải default packet policy

Nếu output có `New profiles: skip` hoặc bạn thấy `ufw app default`, đó là ngữ cảnh xử lý profile ứng dụng, không phải incoming/outgoing fallback trong bài.

Profile mô tả port/protocol. Nó không tự tạo user, bật daemon, cấp TLS certificate hay luôn bám theo port bạn đã tùy chỉnh trong daemon. Đọc profile trước khi dùng và kiểm tra listener thật sau đó.

## 8. Logging và chẩn đoán

### 8.1. Logging low cho bằng chứng vừa đủ

Bài đã đặt `ufw logging low`. Có thể xem kernel journal theo thời gian phép thử:

~~~bash
sudo journalctl -k -b --since "10 minutes ago" --no-pager
~~~

Tùy cấu hình syslog, dữ liệu UFW cũng có thể xuất hiện ở file như `/var/log/ufw.log`. Không mặc định file đó luôn có hoặc luôn chứa mọi packet.

Các trường cần đối chiếu gồm source/destination, interface, protocol, source port, destination port và thời điểm. Với request egress B, cần tìm đúng `DST=198.51.100.81`, protocol TCP và destination port 8080 nếu log có bản ghi đó. Không bịa một dòng log cố định cho mọi phiên bản/kernel.

Log có rate limit và mức thu thập; không có dòng block không chứng minh traffic đã được allow. Trước khi tăng log level, xét tải và dung lượng đĩa. Không bật full logging lâu dài trên máy bận chỉ để chứng minh một phép thử nhỏ.

### 8.2. Tách lỗi DNS, TCP và ứng dụng

| Quan sát | Chưa đủ để kết luận | Kiểm tra tiếp |
| --- | --- | --- |
| Curl báo không resolve tên | Chưa biết TCP đích có được cấp không | Resolver thực, cache và rule DNS upstream |
| Curl tới IP bị timeout | Chưa biết UFW là lớp drop | Baseline endpoint, route, log/counter, cloud firewall |
| TCP connect thành công, HTTP 401 | Không phải lỗi chặn TCP mặc định | User/token và policy ứng dụng |
| HTTP trả lời nhưng sai marker | Có thể đi sai đích, proxy hoặc virtual host | URL, proxy, listener và endpoint thật |
| SSH cũ sống, SSH mới timeout | State cũ có thể còn, NEW bị chặn | Source thật, port, rule và lớp ngoài |
| Ping hoạt động dưới deny incoming | Chưa chứng minh SSH/web cũng mở | ICMP framework và phép thử đúng TCP port |
| UFW active nhưng port không truy cập được | Allow không tạo listener | `ss`, bind address, service và route |
| Cùng hostname lúc được lúc không | Có thể thay A/AAAA hoặc IP CDN | Thử từng họ địa chỉ/đích theo phạm vi kiểm soát |

DNS stub và upstream là hai phần của resolver. Tài liệu [systemd-resolved.service](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html) mô tả stub loopback, cache và các nguồn DNS server. Điều đó giúp giải thích vì sao chỉ thấy `127.0.0.53` trong resolv.conf chưa đủ để thiết kế egress.

### 8.3. UFW không sửa được lớp ngoài máy

Một security group deny vẫn chặn trước khi packet tới S. Một route sai có thể khiến packet không bao giờ qua interface dự kiến. NAT có thể đổi địa chỉ/cổng mà host thấy. TLS có thể thất bại dù TCP qua firewall tốt.

Khi có nhiều lớp, ghi “packet đã đến đâu” bằng bằng chứng thay vì thêm allow rộng trên mọi lớp. Bài lab không yêu cầu mở cloud firewall cho toàn Internet; rule ngoài máy cần khớp source/endpoint của môi trường.

## 9. IPv6, routed traffic và container

### 9.1. Kiểm tra từng họ địa chỉ đang dùng

Với `IPV6=yes`, rule tổng quát như `allow 22/tcp` có thể tạo cả IPv4/IPv6. Rule có source IPv4 cụ thể không cấp một source IPv6. Hai điều này dễ gây kết luận sai:

- Thấy một rule IPv4 đẹp rồi bỏ quên đường IPv6 vẫn có rule rộng.
- Thấy một rule generic có dòng v6 rồi cho rằng một địa chỉ IPv6 cụ thể đã được giới hạn theo ý định.

Nếu có IPv6 vận hành, ghi địa chỉ client/server thật, thêm exception quản trị tương ứng trước enable và thử bằng `ssh -6` từ đường đó. `ssh -4` chỉ kiểm chứng IPv4.

Đừng chặn tùy tiện toàn bộ ICMPv6 để làm bài “deny nghiêm hơn”; IPv6 cần các chức năng điều khiển như neighbor discovery và path MTU theo thiết kế mạng. Nếu không có hạ tầng IPv6 để thử, ghi giới hạn đó; không khẳng định kết quả dual stack.

Khi xóa rule generic bằng số, có thể chỉ xóa một dòng IPv4 hoặc IPv6. Đọc lại danh sách ngay trước thao tác và xác minh cả hai; dùng đặc tả rule phù hợp khi cần xóa toàn exception đã thêm.

### 9.2. Incoming/outgoing không quản hết đường container

Với container bridge được publish port, packet có thể đi qua NAT/forward path. Policy cho process local và port listener trên host không đại diện mọi đường container.

Docker mô tả trường hợp published container traffic được chuyển hướng trước các chain INPUT/OUTPUT mà UFW dùng trong [Docker and ufw](https://docs.docker.com/engine/network/packet-filtering-firewalls/#docker-and-ufw). Vì thế lab loại Docker để giữ mô hình host endpoint rõ ràng.

Nếu máy có Docker/Kubernetes/VPN, dùng thiết kế và công cụ quản lý đúng của môi trường. Không tắt chức năng firewall của Docker hoặc flush ruleset để buộc mô hình lab áp vào máy thật; có thể làm hỏng network hoặc mở rộng phạm vi truy cập.

### 9.3. Egress allowlist phải theo vòng đời dịch vụ

Một IP được duyệt hôm nay có thể không chứa mọi endpoint cần cho một dịch vụ dùng CDN, redirect hoặc nhiều họ địa chỉ. Một tên HTTP hợp lệ không biến rule TCP/IP thành domain firewall.

Với APT/Snap, ứng dụng cloud hoặc registry, cần phương án có thể quản lý được: mirror/proxy nội bộ, danh sách đích được duy trì, hoặc một lớp policy phù hợp. Phân tích theo hạ tầng của bạn thay vì cấp `allow out 443/tcp` rồi gọi đó là chỉ cho phép một nhà cung cấp.

Ngoài địa chỉ đích còn có giao thức, availability và đường fallback. Egress filtering quá chặt mà không theo dõi có thể khiến cập nhật bảo mật hoặc sao lưu dừng im lặng.

## 10. Hoàn tác và trạng thái sau boot

### 10.1. Chỉ lỗi nhánh outgoing deny

Nếu egress bị chặn ngoài dự kiến, từ console hoặc phiên còn quyền:

~~~bash
sudo ufw default allow outgoing
sudo ufw status verbose
~~~

Thử lại A, B và phụ thuộc bị ảnh hưởng. Việc trả default về allow không xóa một explicit deny out còn tồn tại. Nếu vẫn lỗi, đọc rule/log/route, không chạy lại cùng lệnh liên tục để hy vọng source khác.

Sau khi trở lại baseline, xóa đúng các exception egress của lab nếu mục tiêu là nguồn gọn như trước nhánh:

~~~bash
sudo ufw delete allow out proto udp to 192.0.2.53 port 53 \
    comment 'lab-dns-udp'

sudo ufw delete allow out proto tcp to 192.0.2.53 port 53 \
    comment 'lab-dns-tcp'

sudo ufw delete allow out proto udp to 192.0.2.123 port 123 \
    comment 'lab-ntp'

sudo ufw delete allow out proto tcp to 198.51.100.80 port 8080 \
    comment 'lab-api-a'
~~~

Chỉ xóa nếu đây là rule do lượt lab của bạn thêm, không phải rule dùng chung được giao cho người khác. Đọc lại trạng thái để biết nguồn cuối.

### 10.2. Trả VM mới về trạng thái inactive ban đầu

Chỉ trong ca ban đầu UFW inactive, VM cô lập và không có dịch vụ thật cần firewall này bảo vệ:

~~~bash
sudo ufw disable
sudo ufw status verbose
~~~

Đây là rollback về baseline của lab, không phải lời khuyên tắt firewall trên production. Disable không tự làm mọi file rule biến mất. Nếu muốn phục hồi nguồn đúng trước bài, dùng backup và manifest đã ghi, từ console, sau khi UFW được dừng theo kế hoạch.

Ví dụ khi đã xác nhận không có file mới ngoài manifest và backup đúng đối tượng:

~~~bash
sudo cp -a -- /root/ufw-policy-lab/etc-ufw.before/. /etc/ufw/
sudo cp -a -- /root/ufw-policy-lab/default-ufw.before /etc/default/ufw
sudo ufw status verbose
sudo ufw show added
~~~

Chép backup đè không tự loại bỏ một file mới được tạo sau backup. Nếu có file mới, cần xử lý đúng file đó theo manifest; không xóa cả `/etc/ufw` hoặc mọi file có đuôi rules. Không tiếp tục sửa nguồn trong lúc công cụ quản lý khác đang ghi.

Trên máy UFW đã active từ trước, rollback phải phục hồi policy/rule trước thay đổi và áp dụng bằng workflow đã kiểm thử. Đừng dùng `disable` làm cách quay về một baseline vốn active.

### 10.3. Không dùng reset thay rollback

`ufw reset` vừa tắt firewall vừa đưa cấu hình về mặc định cài đặt; nó có thể xóa các rule mà người khác vẫn cần. Nó không biết change set của bạn gồm những gì.

Tương tự, `iptables -F` hoặc `nft flush ruleset` không phải công cụ hoàn tác riêng một default policy UFW. Chúng có thể tác động rule ngoài phạm vi và để runtime khác source. Giữ rollback tối thiểu theo owner và manifest.

### 10.4. Xác minh boot theo cửa sổ riêng

Policy đã nạp hiện tại và policy sau boot là hai câu hỏi. Enable tích hợp vào boot, nhưng bạn vẫn cần xác minh source không bị công cụ khác ghi lại.

Một reboot không bắt buộc cho ca lab này. Nếu bài thực hành yêu cầu thử persistence, chỉ reboot sau khi:

- Source/rule đã được đọc lại và transport mới đạt.
- Console còn dùng được, dữ liệu lab có thể gián đoạn.
- Không còn job/timer phục hồi transient đang bị hiểu nhầm là sẽ tồn tại qua reboot.
- Có tiêu chí kiểm tra UFW, listener và kết nối mới sau khởi động.

Sau boot, kiểm tra runtime thực tế; không chỉ đọc file có chữ enabled rồi tuyên bố đường SSH chắc chắn tồn tại.

## 11. Bài tập độc lập

### 11.1. Đề bài

Các tình huống sau độc lập, không cộng dồn thành cấu hình thật.

**Bài 1 — Default deny nhưng web vẫn vào được**

S có default incoming deny và một rule allow TCP 8080 từ mọi nguồn. Một client mới vẫn truy cập web 8080 được. Vì sao default không chặn? Muốn chỉ C được vào cần xử lý nguồn nào trước khi kết luận?

**Bài 2 — Egress không phải gói trả lời tùy ý**

S cho C vào SSH:22. Sau đó S dùng outgoing deny trong framework chuẩn. Một người đề nghị `allow out 22/tcp` để SSH trả lời. Lệnh đó thực sự có thể mở thêm loại kết nối nào? Tại sao cần xét state thay vì chỉ nhìn packet rời card?

**Bài 3 — Sai source port của DNS**

Một process dùng cổng local tạm thời 53000 hỏi DNS `192.0.2.53:53`. Rule egress viết với `from any port 53`, không giới hạn destination port. Vì sao rule không biểu đạt đúng nhu cầu? Hãy mô tả destination/protocol cần cấp trong lab.

**Bài 4 — DNS được cache**

Sau deny outgoing, tên A vẫn resolve vì đã cache. Một tên mới khác thất bại. Có thể kết luận mọi DNS egress tốt từ lần đầu không? Cần biết upstream và phương pháp thử nào?

**Bài 5 — Hai điểm đối chứng**

A và B đều truy cập được trước thay đổi. Sau deny outgoing, có exception chỉ cho A:8080; A trả marker đúng, B timeout, log cho thấy request B bị block. Các bằng chứng này mạnh hơn trường hợp chưa từng thử B trước thay đổi ở điểm nào? Còn phải ghi giới hạn gì?

**Bài 6 — Allow không tạo listener**

UFW có rule cho C vào S:8080 nhưng process trên S chỉ bind `127.0.0.1:8080`. C gọi `192.0.2.20:8080` không được. Thêm default allow incoming có phải cách đúng không? Cần sửa/kiểm tra đối tượng nào?

**Bài 7 — IPv6 bị bỏ quên**

Client dùng hostname có A và AAAA. Chỉ có rule quản trị với source IPv4. Hãy nêu vì sao thử `ssh -4` thành công chưa chứng minh đường IPv6, và làm sao hoàn tất ma trận mà không tắt IPv6 ngẫu nhiên.

**Bài 8 — Policy outgoing của host và container**

Một container bridge publish port vẫn truy cập được từ ngoài dù UFW default incoming deny. Có được kết luận default UFW bị bỏ qua trong mọi trường hợp không? Cần xem đường packet, owner và tài liệu nào?

**Bài 9 — Chuyển default không xóa rule**

Outgoing chuyển sang deny nhưng còn một allow out TCP 443 tới mọi đích. Người quản trị báo “chỉ DNS và API A được đi”. Hãy chỉ ra kết luận sai, ý nghĩa của allow 443 và giới hạn của firewall port/IP với tên miền/process.

**Bài 10 — Rollback về sai trạng thái**

Máy production trước đó UFW active. Sau thử nhánh egress, người thực hiện định `ufw disable` hoặc `ufw reset` để “về ban đầu”. Vì sao không đúng? Cần backup/manifest và kiểm tra gì?

### 11.2. Tự đối chiếu

**Bài 1:** Rule cấp riêng có thể chấp nhận trước fallback deny. Cần thay/thu hẹp allow rộng theo kế hoạch, chuẩn bị đường phục hồi và thử từ nguồn được phép/không được phép. Không đổi default lần nữa để mong rule cũ biến mất.

**Bài 2:** Allow out tới port đích 22 có thể cho process S khởi tạo SSH mới tới các server khác, tùy phạm vi rule. Traffic trả lời của SSH inbound được cấp thuộc state/conntrack của kết nối; không mặc định là một connection mới cần egress exception 22. Kiểm tra framework thực nếu đã tùy chỉnh.

**Bài 3:** Port local thường là tạm thời, không phải 53. Nhu cầu của nhánh là cho tới `192.0.2.53` destination port 53 với UDP và TCP, giữ source port theo cơ chế client. Không cần mở inbound DNS server trên S chỉ vì S là DNS client.

**Bài 4:** Không. Cache có thể trả lời không dùng mạng; stub loopback còn cần upstream để lookup mới. Xác định DNS server thực và thử query kiểm soát mới, cùng quan sát phù hợp. Một lần đọc resolv.conf chỉ thấy 127.0.0.53 chưa đủ.

**Bài 5:** Baseline tốt loại bớt khả năng B đã tắt/sai route trước đó; marker A và log B nối kết quả với policy cụ thể. Vẫn ghi thời gian, source, IPv4/IPv6, phạm vi protocol và endpoint; không suy ra mọi đích/giao thức khác đều đã thử.

**Bài 6:** Không. Allow không bind service lên IP mạng. Kiểm tra `ss` và cấu hình ứng dụng; nếu mục đích thật là cho C truy cập, ứng dụng phải nghe đúng địa chỉ trong phạm vi được phép. Default allow rộng không chữa một listener sai và có thể mở thêm dịch vụ.

**Bài 7:** Chỉ thử IPv4 chưa đi qua địa chỉ/route/rule IPv6. Ghi địa chỉ thật, cấp exception IPv6 cần thiết trước enable và thử transport mới bằng `ssh -6` qua đường có thể phục hồi. Nếu hạ tầng không có IPv6 để thử, ghi chưa kiểm chứng.

**Bài 8:** Không khái quát mọi traffic. Published container có thể qua NAT/forward path khác host INPUT/OUTPUT. Đọc cấu hình/runtime network và tài liệu Docker tương ứng backend, xác định owner trước khi sửa; không flush ruleset hoặc tắt firewall engine để ép ca host áp dụng.

**Bài 9:** Exception 443 vẫn cho một phạm vi đích rộng. Port TCP không chứng minh payload HTTPS, tên miền hay process gửi. Muốn chỉ API A, phải có policy và cơ chế quản lý đích phù hợp, kể cả thay đổi IP/redirect/phụ thuộc; sửa đúng rule rộng còn tồn tại.

**Bài 10:** Baseline active không thể được phục hồi bằng trạng thái inactive hoặc reset mất rule. Cần quay về default policy/rule/source trước thử bằng backup/manifest và workflow owner, kiểm tra runtime rồi transport mới. Chỉ dùng disable trong ca cô lập có baseline inactive đã nêu rõ.

## 12. Phiếu kết quả và tiêu chí hoàn thành

### 12.1. Mẫu ghi thực hành

~~~text
Ubuntu/UFW và owner firewall:
Vai trò host: endpoint / router / container host / khác
IPv4/IPv6 thực tế:
Console/đường phục hồi đã thử:
Source quản trị theo server, endpoint SSH:

Trạng thái UFW trước:
Default incoming/outgoing/routed trước:
Rule/framework đang có:
Backup, manifest và cách quay về:

Default policy mục tiêu:
Exception inbound:
Exception outbound:
Phụ thuộc DNS/NTP/update/proxy/agent:
Lớp cloud firewall/NAT liên quan:

Thao tác enable/đổi policy và mã thoát:
Status/rules/runtime sau áp dụng:
Transport SSH mới: source, thời gian, authentication, quyền:
Dịch vụ S:8080 trước/sau ngoại lệ:
A/B egress trước/sau:
DNS/NTP và các ca IPv6 đã thử:
Log/counter đối chiếu:

Quyết định giữ/hoàn tác:
Policy/rule cuối cùng:
Rule tạm đã dọn:
Trạng thái boot chưa thử hay đã thử:
Giới hạn còn lại:
~~~

Không điền sẵn PASS cho lệnh chưa chạy, không đưa private key/mật khẩu/token vào phiếu. Các code block trong bài là hướng dẫn thực hành, không phải bằng chứng môi trường của bạn đã đạt.

### 12.2. Tiêu chí hoàn thành

Ca chính đạt khi:

- Giải thích được incoming, outgoing và routed theo host.
- Có console/backup, source quản trị và SSH endpoint đúng trước enable.
- UFW active với incoming deny và outgoing allow theo chủ đích.
- Rule SSH đủ hẹp cho lab và transport mới vẫn quản trị được.
- Dịch vụ demo bị chặn khi chưa cấp, đạt khi có exception cụ thể và trở lại policy dự kiến sau dọn.
- Egress A/B hoạt động ở baseline allow và kết quả được ghi bằng request ứng dụng thật.
- Đọc được giới hạn của status, rule order, state và các lớp ngoài máy.

Nếu thực hiện nhánh outgoing deny, cần thêm bằng chứng A được phép, B đối chứng bị chặn, DNS/NTP được đánh giá theo phụ thuộc thực và có quyết định giữ/hoàn tác rõ. Những phần không thử như IPv6, reboot hoặc container phải được ghi là chưa kiểm chứng.

### 12.3. Tra cứu đúng bản cài

~~~bash
man ufw
man ufw-framework
man systemd-resolved
~~~

Có thể đối chiếu [Ubuntu Firewall](https://ubuntu.com/server/docs/how-to/security/firewalls/), [ufw(8)](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html) và [ufw-framework(8) cho Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/ufw-framework.8.html). Manual của máy cho biết tùy chọn đang hỗ trợ; tài liệu latest hoặc một image khác không thay cho kiểm tra runtime của host đang quản trị.
