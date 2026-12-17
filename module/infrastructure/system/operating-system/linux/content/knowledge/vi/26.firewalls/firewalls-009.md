# Kiểm tra truy cập từ máy khác và xử lý quy tắc gây khóa SSH

## 1. Kết quả truy cập phải được đo từ đúng phía

Một dịch vụ trả lời trên `localhost` chưa chắc truy cập được từ máy khác. Một rule UFW ghi `ALLOW` chưa chứng minh packet đi tới đúng listener. Một phiên SSH cũ còn gõ được chưa chứng minh bạn sẽ đăng nhập lại được.

Khi kiểm tra truy cập, cần nối ba loại bằng chứng:

1. **Ý định:** nguồn nào được gọi dịch vụ nào, qua địa chỉ/cổng và họ giao thức nào.
2. **Runtime:** listener, route, firewall host và các lớp mạng ngoài máy đang có trạng thái gì.
3. **Kết quả mới:** một transport từ client thật đã đi qua đường dự kiến và hoàn thành việc gì.

“SSH bị khóa” là mô tả triệu chứng, chưa phải chẩn đoán. Timeout có thể do firewall hoặc route. Permission denied thường thuộc giai đoạn xác thực. Host key mismatch là vấn đề danh tính cần xác minh. Mỗi trường hợp có hướng xử lý khác nhau.

### 1.1. Các mức thành công không tương đương

| Quan sát | Có thể xác nhận | Chưa xác nhận |
| --- | --- | --- |
| Ping trả lời | Một đường ICMP echo đang hoạt động | TCP 22 hoặc dịch vụ web được phép |
| TCP connect tới 22 thành công | Có bên chấp nhận TCP ở endpoint đó | Đúng SSH server, host key, tài khoản hay sudo |
| Thấy SSH banner/key exchange | Đã tới một dịch vụ SSH hoặc thiết bị trung gian tương ứng | Danh tính đúng và xác thực user thành công |
| User mở được shell mới | Xác thực và tạo session đã đạt với ngữ cảnh đó | Quyền quản trị cần thiết hoặc mọi nguồn khác |
| `curl` trả đúng marker | Request ứng dụng của ca đó hoàn tất | Mọi port, IPv6, người dùng khác hay sau reboot |
| UFW active và có allow | Source rule được nạp theo báo cáo | Toàn bộ đường end-to-end đã tốt |

Cần định trước mức kiểm tra phù hợp. Với đường phục hồi quản trị, tiêu chí thường là transport mới, host key đúng, user đúng và thao tác sudo được cấp; chỉ kiểm tra port mở là thiếu.

### 1.2. Sơ đồ đường kết nối

~~~text
Client và cấu hình SSH
        |
DNS / route / VPN / bastion / NAT
        |
Cloud firewall hoặc ACL mạng nếu có
        |
Interface server -> firewall host
        |
Listener SSH -> host key -> user/key/MFA/PAM
        |
Session / shell / command -> quyền sudo cần thiết
~~~

Một allow UFW local không thể sửa một security group đang chặn trước server. Một rule firewall không tạo listener. Việc đổi key không chữa một SYN chưa tới máy. Chẩn đoán theo điểm packet đã đến giúp tránh mở quyền rộng ở nơi không liên quan.

## 2. Lab và giới hạn thao tác

### 2.1. Dữ kiện đã chuẩn bị

| Thành phần | Giá trị minh họa |
| --- | --- |
| Server S | Ubuntu, `192.0.2.20/24` trên interface `ens18` |
| Client quản trị C | Ubuntu, server nhìn thấy source `192.0.2.10` |
| Client đối chứng P | `192.0.2.30`, có route/link tốt tới S |
| SSH | TCP 22, user `labadmin`; đăng nhập mới và sudo đã hoạt động |
| HTTP demo | TCP 8080 trên `192.0.2.20`, trả marker `ACCESS-LAB` |
| UFW | Active, incoming deny, outgoing allow; framework chuẩn |
| Quyền hiện có | SSH và HTTP demo được cấp từ C; P không được cấp hai dịch vụ |
| Đường phục hồi | Console VM độc lập đã mở và đăng nhập được bằng user có sudo |

Các địa chỉ thuộc dải tài liệu. Thay bằng địa chỉ thực của mạng VM cô lập; không gửi phép thử tới một máy Internet ngẫu nhiên. `ens18` cũng phải thay theo interface thật.

Dịch vụ HTTP là demo được chuẩn bị trước, không có dữ liệu thật. Nó giúp tách khả năng kết nối ứng dụng khỏi quyền SSH. Bài không yêu cầu cài web server mới, đổi port SSH, tắt xác thực, xóa host key hoặc mở firewall ra Internet.

Các đặc tả baseline do người chuẩn bị lab cung cấp là:

~~~bash
sudo ufw allow in on ens18 proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 22 \
    comment 'lab-admin-ssh'

sudo ufw allow in on ens18 proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 8080 \
    comment 'lab-admin-http'
~~~

Đây là mô tả rule đang có, không phải lệnh phải thêm vào mọi máy. Đọc lại baseline trước khi dùng làm đối chiếu. Không dùng `ufw reset` để ép một máy có sẵn thành lab này.

### 2.2. Ca tạo lỗi là một nhánh có điều kiện

Bài có một ca chủ động chèn deny trước allow SSH để quan sát kết nối mới bị khóa. Chỉ làm ca đó khi:

- Là VM cô lập dành cho thực hành.
- Console đã thử tới mức có thể chạy sudo và sửa UFW.
- Biết chính xác source, destination, interface và rule khôi phục.
- Không có người khác/automation sửa cùng policy.
- Không có dịch vụ production hoặc đường quản trị duy nhất phụ thuộc phép thử.

Nếu thiếu một điều kiện, bỏ qua bước tạo lỗi và giải bằng bảng tình huống hoặc quan sát một lỗi đã tồn tại. Không cần cố làm mất SSH trên máy thật để học cách phục hồi.

### 2.3. Những giả định giữ nguyên

Ca chính là IPv4, kết nối trực tiếp C–S, UFW sở hữu các rule liên quan. Không có Docker/Kubernetes, DNAT, VPN gateway, Fail2ban đang thay đổi rule hoặc firewall manager khác chen vào lab. Nếu môi trường có các lớp đó, phần chẩn đoán vẫn hữu ích nhưng phải xác định owner và đường packet thật trước khi sửa.

Không coi một phép thử IPv4 là bằng chứng IPv6. Nếu có IPv6 vận hành, cần hàng kiểm tra riêng với địa chỉ/source/route tương ứng. Bài nêu cách mở rộng, nhưng không tự tạo dữ kiện IPv6 khi hạ tầng chưa có.

Các kết quả được mô tả là tiêu chí dự kiến của lab, không phải báo cáo đã chạy thành công trên máy của bạn.

## 3. Ghi hiện trạng trước khi kiểm tra từ xa

### 3.1. Trên server S

Từ console hoặc phiên quản trị còn tốt:

~~~bash
date -Is
hostname
ip -brief address
ip route
sudo ss -ltnp 'sport = :22'
sudo ss -ltnp 'sport = :8080'
systemctl status ssh.service ssh.socket --no-pager
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
~~~

Đọc địa chỉ bind của listener. `127.0.0.1:22` chỉ là loopback, khác một listener trên địa chỉ mạng. Socket do systemd giữ và tiến trình sshd quản lý session có thể được thể hiện khác nhau; đừng đòi mọi máy phải có đúng một PID mẫu.

`ss` giúp xem listener/socket nhưng không tự thử đường mạng từ C. Các tùy chọn listener, số cổng và process được mô tả tại [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html).

Trong phiên SSH hiện tại, ghi source/endpoint theo server:

~~~bash
printf 'SSH_CONNECTION=%s\n' "$SSH_CONNECTION"
~~~

Biến thường có IP/cổng client và IP/cổng server. Nếu chạy ở console, nó có thể rỗng. Qua bastion hoặc NAT, source server thấy có thể khác IP laptop ban đầu. Không dùng `eval` với chuỗi này.

### 3.2. Trên client C

~~~bash
date -Is
ip -brief address
ip route get 192.0.2.20
ssh -V
command -v nc
command -v curl
~~~

Kết quả route cần đi đúng interface/gateway/source. Nếu dùng hostname trong vận hành, ghi cả A/AAAA và alias client. Trong bước đầu, IP literal của lab giúp tách lỗi DNS khỏi đường TCP.

Nếu dùng alias SSH, đọc cấu hình tính ra:

~~~bash
ssh -G lab-server
~~~

Chỉ dùng khi alias đã tồn tại và do bạn quản lý. Đọc `hostname`, `port`, `user`, `proxyjump`/`proxycommand`, key và multiplexing liên quan. `ssh -G` không mở một kết nối để chứng minh mạng hoặc authentication.

Nếu thiếu công cụ, chuẩn bị các gói phù hợp của Ubuntu trước lượt thử, chẳng hạn `openssh-client`, `netcat-openbsd`, `curl` và `tcpdump`. Không tải script “sửa SSH” không rõ nguồn.

### 3.3. Sao lưu và ghi cách quay về

Trên S, tạo thư mục riêng chưa tồn tại:

~~~bash
sudo test ! -e /root/access-firewall-lab
sudo install -d -m 0700 /root/access-firewall-lab
sudo cp -a -- /etc/ufw /root/access-firewall-lab/etc-ufw.before
sudo cp -a -- /etc/default/ufw /root/access-firewall-lab/default-ufw.before
~~~

Chạy từng bước, dừng khi lỗi. Ghi policy/rule và thời điểm vào phiếu quản trị được bảo vệ. Backup nguồn không thay lệnh phục hồi cụ thể: ca chính chỉ thêm một deny, nên cách quay về tối thiểu là xóa chính deny đó, giữ rule allow hợp lệ.

Nếu source được Ansible/cloud-init hoặc công cụ khác quản lý, sửa source chuẩn và dùng workflow owner. Một thay đổi thủ công có thể bị ghi đè ngay sau khi bạn vừa thử thành công.

Không đưa password, private key hoặc token MFA vào backup cấu hình/ticket. Backup bí mật nếu cần phải theo cơ chế bảo vệ riêng.

## 4. Kiểm tra từ máy khác theo từng mức

### 4.1. TCP probe giới hạn một endpoint

Trên C, dùng netcat bản OpenBSD của Ubuntu:

~~~bash
nc -4 -n -v -z -w 3 192.0.2.20 22
~~~

`-n` tránh lookup tên, `-z` chỉ probe kết nối và `-w` giới hạn chờ theo chức năng bản cài. Đọc mã thoát và output thật. Không biến phép thử một cổng được cấp thành một lượt quét toàn subnet.

TCP connect thành công chưa xác minh host key hoặc user SSH. Probe cũng có thể tạo log pre-auth/connection-close ở server; một vài event đúng thời điểm không nhất thiết là sự cố. Cú pháp và giới hạn công cụ có thể tra tại [nc(1)](https://man.openbsd.org/nc) và `man nc` của bản cài.

### 4.2. Tạo transport SSH mới

Giữ phiên quản trị cũ. Trong terminal khác của C:

~~~bash
ssh -4 \
    -o ControlMaster=no \
    -o ControlPath=none \
    -o ConnectionAttempts=1 \
    -o ConnectTimeout=5 \
    -p 22 labadmin@192.0.2.20
~~~

ControlPath none tránh dùng lại master cũ; một shell mới trên connection đã xác thực không kiểm tra TCP/authentication mới. ConnectTimeout/ConnectionAttempts giúp lượt chẩn đoán có giới hạn, nhưng không phải timeout tuyệt đối cho mọi bước nhập MFA hoặc thao tác trong session.

Giữ key, bastion, MFA và host key checking thật. Không thêm `StrictHostKeyChecking=no`, không xóa `known_hosts` để làm phép thử qua. Nếu host key thay, xác minh danh tính qua nguồn tin cậy trước; mở firewall không giải quyết cảnh báo danh tính.

Trong session mới:

~~~bash
whoami
hostname
printf 'SSH_CONNECTION=%s\n' "$SSH_CONNECTION"
sudo -v
~~~

Dùng thao tác sudo đúng quyền của lab; cần biết user có đủ quyền phục hồi chứ không chỉ vào được shell. Khi đạt, có thể thoát riêng session thử, tiếp tục giữ phiên quản trị cũ và console cho lượt thay đổi.

Cấu hình chia sẻ kết nối và timeout được mô tả trong [ssh_config(5)](https://man.openbsd.org/ssh_config). Phải đối chiếu bản client đang cài.

### 4.3. Thử giao thức ứng dụng đúng cách

Trên C:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://192.0.2.20:8080/
~~~

Kỳ vọng marker `ACCESS-LAB`. Bỏ proxy trong phép thử này để không vô tình gọi S từ một máy proxy khác. Với dịch vụ thật bắt buộc qua proxy, giữ đường đó và ghi rõ source mà server thấy.

Trên S, curl local chỉ là kiểm tra bổ sung của ứng dụng:

~~~bash
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://192.0.2.20:8080/
~~~

Nó không thay request từ C. Đường local/loopback có thể đi qua rule khác với packet từ interface ngoài.

### 4.4. Có cả ca được phép và ca không được phép

| Ca mới | Kết quả dự kiến | Điều kiện để diễn giải |
| --- | --- | --- |
| C -> S:22 | Đạt tới authentication/session | Host key, user và quyền được xác minh |
| C -> S:8080 | Marker đúng | Service có listener và baseline tốt |
| P -> S:22 | Không tạo được kết nối SSH mới | P có route/link tốt, không dùng làm đường phục hồi |
| P -> S:8080 | Bị chặn theo policy | Endpoint hoạt động và không có proxy/đường tắt |

Một ca thất bại từ P không tự chứng minh firewall S chặn nếu P chưa có route hoặc đang đi sai địa chỉ. Ghi điều kiện, packet/log khi cần và giới hạn chưa kiểm chứng.

Không thực hiện nhiều lần authentication sai liên tiếp chỉ để thử policy mạng. Có thể kích hoạt rate limiting hoặc lockout của tầng khác và gây nhiễu chẩn đoán.


## 5. Đọc lỗi bằng bằng chứng ở client và server

### 5.1. Chẩn đoán client theo giai đoạn

Khi một transport mới lỗi, lặp có kiểm soát một lần với verbose:

~~~bash
ssh -4 -vv \
    -o ControlMaster=no \
    -o ControlPath=none \
    -o ConnectionAttempts=1 \
    -o ConnectTimeout=5 \
    -p 22 labadmin@192.0.2.20
~~~

Ghi thời điểm và giai đoạn cuối đạt được. Chỉ chia sẻ phần log cần thiết; verbose có thể lộ hostname nội bộ, username, fingerprint và đường dẫn key.

| Quan sát client | Hướng kiểm tra đầu tiên | Tránh kết luận vội |
| --- | --- | --- |
| Không phân giải tên | DNS/alias/endpoint | Chưa chứng minh firewall chặn |
| No route/unreachable | Route, interface, gateway, phản hồi mạng | Không tự sửa key |
| Timeout trước key exchange | Packet tới đâu, listener, drop/return path | Không khẳng định chắc chỉ UFW |
| Connection refused | Listener/endpoint hoặc active reject | Không luôn là password sai |
| Host key changed | Danh tính/đích thật và inventory | Không xóa known_hosts cho tiện |
| Permission denied | User/key/MFA/PAM/Allow/Deny policy | Mở thêm cổng không tự cấp authentication |
| Authenticated nhưng shell/command lỗi | Shell, ForceCommand, subsystem, quyền filesystem | Chưa chắc firewall đã cắt TCP |
| Chậm sau auth | DNS/PAM/directory/session dependencies hoặc mạng | Không tăng mọi timeout trước khi tìm nguyên nhân |

Một reset hoặc đóng sớm có thể do giới hạn pre-auth, thiết bị trung gian hoặc service; cần log/capture đúng thời điểm để phân biệt. Không dùng một dòng lỗi làm bản đồ đầy đủ của hệ thống.

### 5.2. Listener và trạng thái service

Trên S từ console:

~~~bash
sudo ss -ltnp 'sport = :22'
systemctl status ssh.service ssh.socket --no-pager
sudo journalctl -b -u ssh.service -u ssh.socket \
    --since "10 minutes ago" --no-pager
~~~

Nếu không có listener ở port đang thử, đọc unit/source và cấu hình sshd trước. Không mở `22/tcp` khắp nơi khi daemon thực sự nghe port khác; cũng không đổi daemon port giữa một ca đang chẩn đoán firewall.

Với socket activation, service inactive nhưng socket nghe có thể là trạng thái bình thường chờ activation. Ngược lại, socket đang nghe chưa chứng minh daemon được kích hoạt và xác thực user thành công. Kiểm tra theo mô hình cài trên máy.

Nếu cần kiểm tra cú pháp daemon:

~~~bash
sudo /usr/sbin/sshd -t
~~~

Lệnh này không xác minh firewall hoặc quyền login thực tế. Nếu daemon dùng file/tham số riêng, phải kiểm tra đúng nguồn. Không restart SSH chỉ vì một client timeout; việc đó có thể cắt đường còn tốt mà không chữa rule chặn.

Ubuntu nhấn mạnh kiểm tra cấu hình và giữ đường truy cập khi thao tác OpenSSH trong [OpenSSH server](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

### 5.3. Packet đã tới interface server chưa?

Trên console S, chọn interface đúng của ca trực tiếp:

~~~bash
sudo tcpdump -ni ens18 -nn -c 12 \
    'host 192.0.2.10 and host 192.0.2.20 and tcp port 22'
~~~

Sau khi capture đã bắt đầu, tạo đúng một transport mới từ C và ghi thời điểm. Nếu chưa đủ 12 packet, Ctrl+C sau lượt thử để dừng. Không để capture chạy vô hạn, không dùng `-A`/`-X` để in payload khi chỉ cần metadata.

Phân biệt 4-tuple của transport mới bằng source port tạm thời và thời gian. Packet của phiên SSH cũ có thể cùng xuất hiện; việc thấy traffic cũ hai chiều không chứng minh SYN mới được chấp nhận.

| Quan sát gần thời điểm thử | Diễn giải thận trọng |
| --- | --- |
| Không thấy packet mới tới S | Kiểm tra client/route/cloud ACL/NAT, interface/namespace và filter capture |
| SYN vào lặp lại, chưa thấy SYN-ACK ra | Có thể drop local, listener/stack hoặc đường xử lý khác; đối chiếu UFW và log |
| SYN vào, SYN-ACK ra nhưng client vẫn chờ | Kiểm tra đường về, firewall client/mạng và ACK có quay lại không |
| Bắt tay TCP đủ, sau đó SSH trao đổi | Đã qua lớp TCP ban đầu; xem SSH/authentication/session |
| RST hoặc ICMP trả về | Xem nguồn phát và điều kiện, không gán ngay cho daemon |

Capture trên interface có thể thấy packet trước khi nó bị lọc ở một bước local. Thấy SYN không chứng minh sshd đã nhận nó. Không thấy packet cũng cần kiểm tra công cụ: chọn sai interface/namespace, filter sai hoặc capture drop có thể làm bạn đọc sai tình trạng.

`tcpdump` hỗ trợ giới hạn số packet và filter, được mô tả trong [tcpdump(8)](https://manpages.debian.org/bookworm/tcpdump/tcpdump.8.en.html). Bảo vệ capture và metadata mạng như dữ liệu quản trị.

### 5.4. Đọc UFW theo luồng, không chỉ nhìn có chữ allow

Trên S:

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
sudo ufw show raw
~~~

So từng thuộc tính:

- Hướng incoming cho SSH vào chính S, không nhầm routed hay outgoing.
- Interface thực nhận packet.
- Source mà S thấy sau NAT/bastion.
- Destination/local endpoint và TCP port thật.
- Họ IPv4/IPv6.
- Action, thứ tự và các rule rộng chồng lấn.

Một deny tổng quát ở trước có thể chặn trước khi tới allow hẹp. Thêm một allow cuối danh sách không tự vượt qua deny trước đó. Default deny cũng không xóa exception đã có. UFW mô tả thứ tự và thao tác insert/delete trong [ufw(8)](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html).

Bảng status chỉ hiện một phần chính sách. Framework có before rules, user rules rồi after rules; nguồn tùy chỉnh hoặc manager khác có thể tác động trước/sau các dòng bạn đang đọc. Xem [ufw-framework(8)](https://manpages.debian.org/bookworm/ufw/ufw-framework.8.en.html) khi máy không đúng baseline đơn giản.

### 5.5. Log block nối với đúng request

Đọc mức logging hiện tại bằng status. Nếu được cấp thay đổi logging, ghi mức trước và dùng mức vừa đủ, chẳng hạn `low`, rồi trả lại sau ca nếu đó là thay đổi tạm.

~~~bash
sudo journalctl -k -b --since "10 minutes ago" --no-pager
~~~

Tùy hệ thống syslog, có thể có `/var/log/ufw.log`; không mặc định file này luôn tồn tại. Đối chiếu `SRC`, `DST`, interface, protocol và destination port với transport vừa tạo. Client source port thường là cổng tạm thời, không phải 22.

Vắng một dòng block không chứng minh UFW đã allow: log có mức/rate limit và đường thu thập riêng. Một dòng block của P hoặc port khác cũng không giải thích lỗi của C chỉ vì xảy ra cùng phút.

## 6. Ca có kiểm soát: deny đứng trước allow làm khóa SSH mới

### 6.1. Xác nhận đường phục hồi trước khi tạo lỗi

Tại console S, kiểm tra:

- Có thể dùng sudo để xem/sửa UFW ngay trong console.
- Rule `lab-admin-ssh` đã đúng và transport mới C–S đạt.
- HTTP C–S:8080 đạt, P không được cấp.
- Có backup và lệnh xóa exact deny ở mục 6.4 đã được ghi sẵn.
- Không có deny của lab từ lượt trước hoặc công việc khác cùng comment/specification.

Giữ phiên SSH cũ nếu có, nhưng không phụ thuộc vào nó. Conntrack/state của kết nối đã xác thực có thể giữ traffic cũ, trong khi thay đổi rule vẫn chặn NEW. Phiên cũ cũng có thể mất vì lý do khác; console là điều kiện của nhánh này.

### 6.2. Chỉ từ console VM, chèn deny dành riêng ca thử

Xem trước:

~~~bash
sudo ufw --dry-run insert 1 deny in on ens18 proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 22 \
    comment 'lab-fault-ssh'
~~~

Dry-run không kiểm tra toàn đường truy cập hay tự rollback. Khi đã đủ điều kiện của VM cô lập, thực hiện từ console:

~~~bash
sudo ufw insert 1 deny in on ens18 proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 22 \
    comment 'lab-fault-ssh'
~~~

Đọc lại `ufw status numbered`. Trong baseline lab, deny này ở trước user allow SSH tương ứng. Số 1 là cách đặt trong lượt tạo lỗi, không phải định danh ổn định để dùng suốt mọi thao tác về sau.

Không thay default policy, không chặn toàn subnet và không sửa rule HTTP. Giữ phạm vi lỗi đúng một nguồn, một địa chỉ đích và một TCP port.

### 6.3. Quan sát transport mới lỗi, các lớp khác còn tốt

Từ C, thử một lần lệnh SSH mới của mục 4.2. Dự đoán NEW bị deny; phiên cũ có thể vẫn dùng được, không lấy trạng thái cũ làm tiêu chí.

Đồng thời đối chiếu từ console:

~~~bash
sudo ss -ltnp 'sport = :22'
sudo ufw status numbered
~~~

Dịch vụ SSH cần vẫn có listener. Thử HTTP C–S:8080 cần còn đạt vì deny chỉ chạm 22. Capture/log theo mục 5 có thể giúp nối SYN của lượt mới với rule. Đừng mở thêm allow hoặc restart sshd trong lúc đang thu bằng chứng của một lỗi đã biết.

Một lệnh `ufw allow ...` giống rule baseline có thể bị báo đã có và không đổi thứ tự; nếu được thêm ở sau deny, cũng chưa chữa nguyên nhân. Đây là lý do cần đọc rule gây từ chối thay vì lặp lại lệnh allow quen thuộc.

### 6.4. Xóa exact rule gây lỗi từ console

Vì ca chỉ thêm một deny đã biết, phục hồi tối thiểu là xóa deny đó:

~~~bash
sudo ufw delete deny in on ens18 proto tcp \
    from 192.0.2.10 to 192.0.2.20 port 22 \
    comment 'lab-fault-ssh'
~~~

Đọc kết quả và rule thật sau thao tác. Nếu lệnh báo không tìm thấy, không lặp xóa số ngẫu nhiên; kiểm tra specification, family/interface và nguồn của rule hiện có.

Không xóa rule allow baseline, không chuyển default incoming thành allow. CLI UFW active áp dụng add/delete theo thao tác của nó; không cần restart SSH hoặc reload UFW như một bước chữa bắt buộc sau mỗi lần xóa rule CLI.

### 6.5. Đọc lại và thử mới sau phục hồi

Trên S:

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
sudo ss -ltnp 'sport = :22'
~~~

Từ C tạo transport mới hoàn toàn, xác minh host key, user, source và quyền sudo. Kiểm tra HTTP còn tốt và P vẫn không được cấp SSH mới. Khi đạt, baseline đã trở lại: UFW vẫn active, incoming deny, chỉ C được cấp SSH theo rule đã biết.

Phục hồi chỉ được coi hoàn thành khi kết nối mới đạt, không phải vì terminal console báo “Rule deleted”. Nếu vẫn lỗi, ghi trạng thái thật và tiếp tục chẩn đoán những lớp còn lại; không xóa thêm nhiều rule để đoán.

### 6.6. Điều rút ra từ ca này

Ca lỗi có chủ đích cho thấy cú pháp rule có thể hoàn toàn hợp lệ nhưng ý định sai hoặc thứ tự sai. Nó cũng cho thấy firewall là nơi sửa khi deny chính là nguyên nhân, trong khi listener/authentication không cần thay.

Khi gặp sự cố thật, bạn không được giả định deny có cùng tên/comment như lab. Phải xác định exact rule và owner bằng bằng chứng trước khi thực hiện hành động tương tự.

## 7. Các dạng khóa SSH khác và cách phục hồi đúng phạm vi

### 7.1. Allow nhầm nguồn do NAT hoặc bastion

Triệu chứng: rule cho IP laptop, nhưng server thấy IP VPN gateway/NAT/bastion. Chép nguồn từ inventory mạng và log/`SSH_CONNECTION` của đường thật, không từ giao diện Wi-Fi của người dùng.

Nếu không có deny trước và baseline default incoming deny, thêm allow hẹp cho source thực đã được cấp, kiểm tra transport mới, rồi mới gỡ rule nguồn cũ nếu nó không còn cần. Không thêm `allow 22/tcp` từ mọi nơi để né việc xác định source.

Nếu thêm allow đúng mà vẫn bị deny ở trước, giải quyết rule chồng lấn theo owner/ý định. Một trường source đúng không tự giải quyết thứ tự.

### 7.2. Cổng client, listener và firewall lệch nhau

Port 22 trong profile/service name không có nghĩa daemon đang nghe 22. Kiểm tra endpoint public, NAT mapping và listener local. Nếu thực sự cần cho một port tùy chỉnh, cấp đúng TCP port/source của dịch vụ đã được xác minh.

Không đổi daemon sang port khác trong cùng lượt chữa firewall khi chưa có kế hoạch. Chuyển endpoint cần giữ cũ, thêm mới, kiểm tra mới và xử lý socket/unit/cloud rule theo bản cài. Bài không cung cấp một restart chung cho mọi mô hình socket activation.

### 7.3. Rule đúng nhưng interface sai

Một rule `in on ens18` không cấp packet tới qua `ens19`. VPN có thể đưa packet vào interface tunnel. NAT hoặc policy routing cũng có thể đổi đường mà người dùng không thấy từ hostname.

Đối chiếu route, capture và local destination trước khi đổi rule. Chọn interface có ý nghĩa theo thiết kế; không xóa mọi điều kiện interface chỉ để hết lỗi nếu host có nhiều vùng tin cậy.

### 7.4. Generic rule chỉ bị sửa ở một họ địa chỉ

Một rule tổng quát có thể sinh IPv4/IPv6 khi UFW quản lý cả hai. Xóa một số dòng có thể chỉ tác động một họ. Kết quả hostname lại thay theo A/AAAA hoặc fallback của client.

Mở rộng ma trận bằng transport mới `ssh -4` và `ssh -6`, dùng source/destination đúng của từng họ. Chỉ có route IPv6 hoặc một dòng `(v6)` chưa đủ; listener, cloud ACL và quyền phải khớp. Không đặt `IPV6=no` như một cách sửa nhanh hoặc tuyên bố nó tắt kernel IPv6.

### 7.5. Rate limit, ban và rule do công cụ khác sở hữu

Nếu Fail2ban, agent bảo mật, nftables manager hoặc cloud automation chặn source, lệnh UFW đơn lẻ có thể không sửa đúng owner hoặc bị ghi đè. Đọc chain/log và trạng thái công cụ liên quan trong phạm vi được cấp, tìm nguyên nhân ban trước khi mở lại.

Không dừng mọi bảo vệ, xóa toàn blocklist hoặc flush ruleset để cứu một client. Phục hồi đúng nguồn với thời hạn/phạm vi được phê duyệt, rồi khắc phục nguồn gây lặp authentication thất bại hoặc cấu hình sai.

Trong lab chính không có các công cụ này để tránh nhiễu. Nếu gặp trong môi trường thực, báo rõ lớp owner ngoài UFW thay vì gọi tất cả là “rule UFW bị lỗi”.


## 8. Khi không còn đăng nhập SSH được

### 8.1. Còn một phiên cũ: giữ nó, đừng dùng làm kết luận cuối

Nếu phiên cũ còn thao tác được:

1. Xác nhận nó là đúng host và còn quyền sudo cần thiết.
2. Ghi trạng thái/rule/log trước khi sửa.
3. Chuẩn bị console và lệnh phục hồi có phạm vi.
4. Sửa đúng nguyên nhân đã xác định.
5. Mở một transport mới từ nguồn thật và kiểm tra quyền.
6. Chỉ đóng phiên cũ khi source/runtime cuối và đường mới đã được xác nhận.

Không logout, kill sshd hoặc reboot để “thử sạch” trong lúc đây là đường còn lại. Tmux/screen có thể giữ process trên host khi mạng đứt, nhưng không tự tạo một đường mạng mới để truy cập process đó.

### 8.2. Dùng console hoặc out-of-band đã chuẩn bị

Console hypervisor, serial console hoặc management plane của nhà cung cấp phải được thử trước. Một nút console chưa mở hoặc tài khoản chưa có quyền sudo chưa phải đường phục hồi đã được xác minh.

Tại console:

~~~bash
hostname
ip -brief address
sudo ufw status verbose
sudo ufw status numbered
sudo ss -ltnp
~~~

Xác nhận đúng VM trước khi sửa. Một ticket có nhiều máy/IP dễ gây xóa rule trên host không liên quan.

Nếu nguyên nhân đúng là deny UFW của change set, xóa exact deny hoặc phục hồi nguồn bằng workflow owner. Nếu nguyên nhân là listener inactive, dùng source/unit đúng để validate rồi phục hồi service; không lấy một lệnh mở firewall làm cách chữa mọi trường hợp.

### 8.3. Rule tạm cứu truy cập phải có phạm vi và cách dọn

Trong một sự cố thật, khi chưa thể loại ngay một deny rộng có chủ đích khác, người quản trị có thể cần exception hẹp tạm thời theo quyền đã cấp. Cần ghi:

- User/source network nào được cấp, source mà server thật sự thấy.
- Endpoint/protocol/interface cụ thể.
- Vị trí rule có thể tác động và owner chấp nhận.
- Người chịu trách nhiệm, thời hạn và cách gỡ.
- Tiêu chí thử từ client mới sau khi thêm và sau khi dọn.

Một prepend allow hẹp chỉ có thể ưu tiên trong phần rule tương ứng của UFW; nó không bảo đảm vượt drop ở before rules, owner khác hoặc firewall ngoài máy. Không dùng nó như lệnh cứu hộ mù quáng.

Sau khi sửa nguyên nhân, xóa exception tạm rồi tạo transport mới để chứng minh đường chuẩn đủ hoạt động. Nếu chỉ giữ phiên đã tạo lúc exception còn tồn tại, bạn có thể lại bị khóa ở lần đăng nhập sau.

Trong ca chính, không cần exception mới: deny được tạo có exact specification và allow baseline đã hợp lệ, nên xóa deny là đủ.

### 8.4. Không dùng disable/reset/flush làm phản xạ

`ufw disable` làm firewall inactive; `ufw reset` có thể làm mất các rule đã được cấu hình; flush iptables/nftables có thể ảnh hưởng owner khác. Những thao tác này mở rộng change set vượt một nguồn SSH và có thể đưa dịch vụ khác ra ngoài policy.

Chỉ cân nhắc hành động rộng trong một kế hoạch khôi phục được chủ hệ thống chấp nhận, với đánh giá tác động cụ thể và đường cô lập phù hợp. Với bài lab này, chúng không cần thiết.

Tương tự, không xóa host key, đặt lại password hoặc tắt MFA để chữa một deny TCP đã được xác định. Các thay đổi đó làm phát sinh rủi ro và nguồn lỗi mới mà không giải quyết packet bị chặn.

### 8.5. Khi không có cả SSH lẫn console

Cần dùng đường quản lý bên ngoài host: quyền hypervisor/cloud, rescue environment hoặc người vận hành có quyền truy cập management plane. Một command SSH giả định không thể sửa máy không còn đường điều khiển.

Nếu phải dùng rescue/offline recovery, theo quy trình của nền tảng: xác nhận disk/VM, bảo vệ dữ liệu, giữ bằng chứng và sửa đúng nguồn. Không áp một bản filesystem backup không rõ thời điểm hoặc revert snapshot toàn VM để thay cho một rule mà chưa xét dữ liệu dịch vụ.

Bài không cung cấp một lệnh rescue chung cho mọi provider vì quyền và mô hình đĩa khác nhau. Điều có thể chuẩn bị trước là thông tin người sở hữu, cách tới management plane, nguồn config và manifest change set.

### 8.6. Không reboot trước khi nguồn an toàn

Runtime tốt còn sót hoặc phiên cũ có thể mất sau reboot. Nếu source firewall/SSH trên đĩa đang sai, boot tiếp có thể tái áp lỗi. Transient job phục hồi cũng có thể không tồn tại qua reboot.

Phục hồi/validate nguồn, kiểm tra đúng owner và đường mới trước. Nếu cần thử sau reboot, làm trong cửa sổ riêng có console và tiêu chí rõ. Một lần login sau sửa không tự chứng minh persistence sau boot.

## 9. Kiểm tra hoàn tất và phòng lỗi lặp lại

### 9.1. Sau sửa, xác nhận policy mong muốn vẫn giữ

Không chỉ hỏi “đã vào SSH được chưa”. Cần kiểm tra:

| Thành phần | Trạng thái cuối của lab |
| --- | --- |
| UFW | Active, incoming deny, outgoing allow |
| SSH listener | Đúng địa chỉ/cổng đã biết |
| Rule SSH | C được cấp, không có deny thử `lab-fault-ssh` |
| Rule HTTP | C được cấp như baseline, không mở rộng ngoài ý định |
| C | Transport SSH mới đạt, host key/user/source/quyền đúng |
| P | Không tạo được kết nối mới tới dịch vụ không được cấp |
| Console/phiên cũ | Giữ đến khi toàn bộ bước cần thiết đạt |
| Source quản lý | Khớp runtime và quyết định cuối |
| Rule tạm/timer/logging | Đã dọn hoặc có owner/thời hạn rõ |

Một lời sửa “đã allow 22 từ mọi nơi và đăng nhập được” chưa đáp ứng policy lab chỉ cho C. Phục hồi khả dụng và giữ giới hạn truy cập là hai phần cần cùng đạt.

### 9.2. Thử đường vận hành thật

Một thử nghiệm từ C cùng subnet chỉ kiểm chứng đường C–S của subnet đó. Nó chưa đi qua VPN, bastion, NAT hay cloud ingress mà người vận hành production sử dụng.

Nếu phạm vi có những đường này, lập thêm hàng kiểm tra cụ thể. Ví dụ:

| Đường | Dữ kiện bắt buộc | Kết quả cần chứng minh |
| --- | --- | --- |
| Trực tiếp IPv4 | C4, S4, port thực | TCP mới và SSH session |
| VPN | Source sau VPN và interface/route thật | Policy theo đúng nguồn |
| Bastion | Hop S thấy, cổng cuối, quyền forwarding | Cả từng hop và login cuối |
| IPv6 | C6, S6, AAAA/route/listener | Không dựa vào fallback IPv4 |
| Port sau NAT | Public endpoint và local port | Mapping cùng ACL đúng |

Một bước tắt VPN hoặc đi đường tắt để đăng nhập thành công không chứng minh đường được yêu cầu đã phục hồi. Ghi rõ đường nào đạt và đường nào chưa thử.

### 9.3. Kiểm tra quy tắc bằng thay đổi nhỏ

Trước một lượt thay đổi thật:

1. Đọc baseline và chốt source quản trị thật.
2. Giữ console/đường độc lập, backup và manifest.
3. Đặt tiêu chí thành công, ngưỡng dừng và hành động phục hồi.
4. Xem dry-run khi công cụ hỗ trợ; nhớ đó không phải phép thử truy cập.
5. Sửa một phần có phạm vi rõ, không đổi cùng lúc firewall, SSH, route và key.
6. Thử một transport mới từ nguồn thật.
7. Ghi kết quả, dọn exception tạm và cập nhật source chuẩn.

Nếu quy trình dùng rollback có hẹn giờ, phải rehearsal dưới đúng context, xác nhận deadline và kiểm tra việc hủy có chạy đua với service phục hồi không. Không có timer vẫn tốt chỉ vì tên unit đã được tạo; script/backup/quyền và hành động phục hồi đều cần kiểm chứng.

Bài không yêu cầu lập timer vì ca tạo lỗi thực hiện tại console, phạm vi một deny dễ phục hồi. Không dùng một background `sleep` không được theo dõi làm lý do bỏ qua console.

### 9.4. Những hành động thường làm chẩn đoán khó hơn

| Hành động | Vì sao gây nhiễu |
| --- | --- |
| Thêm nhiều allow rộng liên tục | Không biết rule nào chữa lỗi, có thể mở quá quyền |
| Restart SSH sau mọi timeout | Có thể cắt phiên cũ và không tác động deny |
| Xóa known_hosts khi có cảnh báo | Bỏ mất bằng chứng danh tính thay đổi |
| Thử sai password nhiều lần | Có thể kích hoạt ban/rate limit tầng khác |
| Chỉ thử localhost | Không đi qua đường client/cloud/interface thật |
| Chỉ thử browser/hostname một lần | Có thể có proxy, cache hoặc fallback họ địa chỉ |
| Xóa nhiều rule theo số cũ | Số dịch chuyển, có thể xóa rule hợp lệ khác |
| Tắt cả UFW để xác minh | Mở rộng phạm vi và khó phân biệt nguyên nhân cụ thể |
| Flush conntrack để có kết nối mới | Có thể ngắt công việc khác; client transport mới thường đủ |
| Đóng phiên cũ sau TCP probe thành công | Chưa biết authentication và quyền quản trị mới |
| Reboot khi source còn sai | Có thể tái áp lỗi và mất đường/runtime còn tốt |

## 10. Bài tập độc lập

### 10.1. Đề bài

Các tình huống sau độc lập, không cộng dồn thành một cấu hình thật. Có thể giải bằng phân tích; chỉ tạo lỗi trên VM có console theo điều kiện của bài.

**Bài 1 — Localhost tốt nhưng client lỗi**

S curl tới dịch vụ local:8080 đạt marker, C curl S:8080 timeout. Người vận hành kết luận ứng dụng tốt nên chắc chắn là UFW. Hãy nêu những lớp vẫn cần phân biệt và phép thử nào giúp biết packet đã tới S chưa.

**Bài 2 — Allow cuối danh sách không cứu được SSH**

Có một deny incoming TCP từ C tới S:22 đứng trước allow cùng luồng. Thêm lại allow ở cuối không thay kết quả. Tại sao? Trong ca biết exact deny do lượt thay đổi thêm, cách phục hồi tối thiểu là gì?

**Bài 3 — nc thành công nhưng Permission denied**

C probe TCP 22 bằng nc thành công; SSH mới tới giai đoạn authentication rồi báo Permission denied. Có nên mở thêm mọi nguồn vào port 22 không? Cần kiểm tra nhóm dữ kiện nào?

**Bài 4 — Phiên cũ sống, phiên mới timeout**

Sau đổi rule, shell quản trị cũ còn chạy lệnh nhưng transport mới không mở được. Hãy giải thích state/multiplexing có thể tạo hiểu nhầm thế nào và cách thử mới có bằng chứng rõ.

**Bài 5 — Server thấy source bastion**

Laptop có IP `192.0.2.10`, nhưng đường SSH qua bastion làm S thấy `198.51.100.40`. UFW chỉ cho laptop IP. Trường source cần theo dữ kiện nào? Vì sao tắt bastion rồi thử trực tiếp không đại diện cùng đường?

**Bài 6 — SYN vào, SYN-ACK ra**

Capture trên đúng interface S thấy SYN của transport mới vào và SYN-ACK từ S đi ra. Client vẫn không hoàn thành bắt tay, ACK không về. Có đủ cơ sở để xóa một rule incoming UFW bất kỳ không? Cần kiểm tra hướng nào?

**Bài 7 — Không có dòng block**

SSH timeout nhưng kernel journal không có dòng UFW block cho lượt thử. Một người báo “chắc không phải firewall”. Kết luận thiếu gì? Cần ghép những bằng chứng nào?

**Bài 8 — Xóa số rule sau nhiều lần sửa**

Người quản trị ghi “deny là số 4”, sau đó thêm/xóa hai rule khác rồi chạy delete 4. Rủi ro là gì? Nêu cách dùng specification và cách kiểm tra khi buộc dùng số.

**Bài 9 — TCP mở nhưng host key changed**

Sau sửa firewall, TCP 22 tới được nhưng SSH cảnh báo host key đã thay. Một người đề nghị xóa known_hosts để hoàn tất bài. Tại sao chưa được coi là phục hồi quản trị? Cần xác minh gì?

**Bài 10 — IPv4 đạt, hostname vẫn chập chờn**

`ssh -4` đạt; hostname có cả A/AAAA nhưng `ssh -6` timeout. Một dòng generic rule trước đó chỉ bị xóa theo số của IPv4. Hãy nêu ma trận còn thiếu và vì sao không thể chỉ báo “SSH đã tốt”.

**Bài 11 — Exception cứu hộ chưa dọn**

Một allow tạm hẹp được thêm trước deny, transport mới mở được. Sau đó nguyên nhân đã sửa nhưng rule tạm bị bỏ quên. Để chứng minh đường chuẩn đã phục hồi, cần thực hiện thứ tự nào mà vẫn giữ đường lui?

**Bài 12 — Mất cả SSH và console chưa chuẩn bị**

Rule sai đã cắt SSH, tài khoản không có quyền vào console management plane. Có một command UFW từ xa nào bảo đảm sửa được không? Điều gì phải được chuẩn bị hoặc chuyển người có quyền để tiếp tục?

### 10.2. Tự đối chiếu

**Bài 1:** Local request chưa đi qua đường client. Cần xem endpoint/bind, route, proxy, firewall client/cloud/host và đường về. Capture hẹp đúng interface/thời điểm trên S cùng route/log/client giúp xác định packet đã tới đâu; không gán nguyên nhân chỉ từ local success.

**Bài 2:** Packet có thể bị deny trước khi tới allow phía sau. Nếu exact deny thuộc change set đã biết, xóa đúng deny, giữ allow hợp lệ rồi thử transport mới và quyền. Không cần chuyển default incoming thành allow hay restart sshd.

**Bài 3:** Không. Đã có bằng chứng tới tầng SSH authentication, nên kiểm tra user, key được dùng, phương thức được cấp, MFA/PAM, account/Allow/Deny policy và log server. Mở rộng source không tự cấp user hay sửa key.

**Bài 4:** Kết nối established có thể còn state được chấp nhận; một shell khác cũng có thể chỉ là channel trên ControlMaster cũ. Dùng `ControlMaster=no`/`ControlPath=none`, ghi source port/thời điểm và kết quả auth/session của transport mới, giữ console/phiên cũ trong lúc sửa.

**Bài 5:** Theo source của kết nối tại S và thiết kế đường bastion đã được cấp, không theo IP giao diện laptop. Đường trực tiếp có route/source/ACL khác; nó có thể tốt trong khi đường yêu cầu vẫn lỗi. Kiểm tra từng hop và source cuối.

**Bài 6:** Chưa đủ để xóa rule đoán. SYN đã đến, SYN-ACK đã rời; cần xem đường về, firewall client/mạng, NAT, route và packet ACK có bị mất ở đâu. Vẫn đối chiếu rule/runtime đúng ca, không suy cả hệ thống chỉ từ một điểm capture.

**Bài 7:** Log có mức, rate limit và nguồn thu thập; có thể không ghi mọi drop hoặc packet chưa tới hook/host đó. Ghép route/source, listener, TCP capture, ruleset và log đúng thời gian. Vắng log không tự là allow.

**Bài 8:** Số có thể đã đổi nên xóa nhầm rule hợp lệ. Dùng đặc tả gốc khi xác định được exact rule; nếu dùng số, đọc lại ngay trước mỗi thao tác và kiểm tra source/destination/family/interface. Sau xóa phải đọc lại và thử mới.

**Bài 9:** TCP mở chưa chứng minh đang tới đúng danh tính SSH. Xác minh host key qua console/inventory/nguồn tin cậy và endpoint/DNS/NAT thật. Chỉ cập nhật known_hosts khi thay đổi danh tính được xác nhận đúng quy trình; không bỏ checking để đạt ca.

**Bài 10:** Cần thử IPv4/IPv6 với source/endpoint thật, listener/route/rule và cloud ACL của từng họ, cùng kết nối được cấp và đối chứng khi phù hợp. Hostname có thể fallback hoặc đổi đường; một họ đạt không đại diện cả hai.

**Bài 11:** Giữ console/phiên quản trị, sửa nguyên nhân ở source chuẩn, xác minh candidate/runtime, rồi bỏ exact exception tạm. Sau đó tạo transport mới để chứng minh đường chuẩn đủ hoạt động. Nếu chỉ dùng session đã mở khi exception còn, chưa chứng minh login kế tiếp.

**Bài 12:** Không có command SSH bảo đảm thực thi khi không còn đường điều khiển. Cần quyền management plane/rescue hoặc người vận hành có quyền, cùng change log/source/backup. Chuẩn bị và thử console trước thay đổi là điều kiện giảm rủi ro, không thể bù bằng lệnh giả định sau khi mất truy cập.

## 11. Phiếu kiểm tra và tiêu chí bàn giao

### 11.1. Mẫu ghi nhận một lượt thử

~~~text
Host/Ubuntu/UFW và owner firewall:
Người giữ lượt thay đổi:
Thời điểm và múi giờ:
Endpoint public/local, port, IPv4/IPv6:
Client và source theo server:
VPN/bastion/NAT/cloud ACL liên quan:

Console đã thử tới bước nào:
Phiên cũ giữ ở đâu:
Backup/manifest:
Rule SSH/HTTP baseline:
Listener và trạng thái service/socket:

Ca thử từ client:
Command/config đã loại bí mật:
TCP probe, mã thoát và thời gian:
Giai đoạn SSH cuối đạt:
Host key được xác minh bằng nguồn nào:
User/source và quyền sudo:
HTTP marker/status nếu có:

Capture/log/counter tương ứng:
Packet đã được xác định tới đâu:
Exact rule/owner gây lỗi:
Hành động sửa và diff/specification:
Source lâu dài đã cập nhật:

Transport mới sau sửa:
Client đối chứng còn đúng policy:
Rule tạm/deny thử/timer/logging đã dọn:
UFW và listener cuối:
Persistence/IPv6/đường khác chưa thử:
Quyết định và người theo dõi:
~~~

Không điền sẵn PASS cho lệnh chưa chạy. Chỉ lưu phần log/capture cần thiết, không đưa private key, mật khẩu hoặc token vào phiếu.

### 11.2. Tiêu chí hoàn thành lab

- Có baseline hoạt động từ C, listener thật và đường phục hồi console đã thử.
- Phân biệt được probe TCP, xác thực SSH và quyền quản trị.
- Phép thử dùng transport mới, source/endpoint/family đúng, giữ host key checking.
- Nếu làm nhánh tạo lỗi, deny được thêm từ console đúng phạm vi và được ghi lại.
- Có bằng chứng kết nối mới bị chặn trong khi listener không bị đổi.
- Xóa exact rule gây lỗi, không mở default policy rộng hoặc tắt toàn firewall.
- Transport SSH mới sau phục hồi đạt user/quyền, HTTP giữ baseline và P không được cấp ngoài ý định.
- Rule thử/exception tạm được dọn, source quản lý và runtime cuối khớp quyết định.
- Những phần chưa có hạ tầng thử như IPv6, cloud path hoặc boot được ghi rõ.

Nếu không có console/VM phù hợp, có thể hoàn thành phần phân tích và kiểm tra read-only, còn nhánh tạo lỗi phải ghi chưa thực hiện. Không suy một kết quả local hoặc IPv4 thành kiểm chứng đầy đủ toàn đường quản trị.

### 11.3. Tra cứu trên bản cài

~~~bash
man ufw
man ufw-framework
man ssh
man ssh_config
man ss
man nc
man tcpdump
~~~

Có thể đối chiếu [Ubuntu Firewall](https://ubuntu.com/server/docs/how-to/security/firewalls/) cho cách quản lý UFW và các manual đã dẫn cho cú pháp/giới hạn công cụ. Ưu tiên manual cài trên máy; tài liệu latest hoặc môi trường khác không thay bằng chứng truy cập thực tế của host đang quản trị.
