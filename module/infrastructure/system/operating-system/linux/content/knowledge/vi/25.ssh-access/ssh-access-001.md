# Cài đặt OpenSSH Server và kiểm tra cổng dịch vụ

Cài được gói OpenSSH Server chưa có nghĩa máy khác đã đăng nhập được. Dịch vụ có thể chưa khởi động, chỉ nghe trên loopback, bị firewall chặn hoặc đã đến bước xác thực nhưng tài khoản chưa được phép sử dụng. Đọc đúng lớp đang thất bại giúp bạn sửa đúng nguyên nhân.

Bài này thuộc chương **Truy cập SSH** của module **OPERATING_SYSTEM_LINUX**, lấy Ubuntu làm môi trường quản trị máy trạm và máy chủ. Mục tiêu là cài gói server từ APT, nhận diện cách dịch vụ được khởi động, kiểm tra địa chỉ/cổng TCP đang lắng nghe, thử từ client và phân biệt lỗi kết nối với lỗi xác thực.

## 1. Client, server và một lần kết nối SSH

### 1.1. Máy nào cần gói nào?

| Vai trò | Thành phần | Công việc |
| --- | --- | --- |
| Máy quản trị, gọi là client | Chương trình ssh, thường thuộc openssh-client trên Ubuntu | Chủ động kết nối đến máy đích |
| Máy được quản trị, gọi là server | Daemon sshd, thuộc openssh-server trên Ubuntu | Tiếp nhận và xử lý kết nối SSH |
| Cùng một máy làm cả hai | Có thể có cả client lẫn server | Dùng theo từng hướng kết nối |

Máy có lệnh ssh không chứng minh nó đã có server nhận kết nối. Ngược lại, một server có thể đồng thời dùng ssh để kết nối sang máy khác.

Tên gói, tên chương trình và tên unit không giống hệt nhau. Trong Ubuntu thông dụng, gói là openssh-server, daemon là sshd, còn service được kiểm tra là ssh.service. Không mặc định lấy tên unit từ một hướng dẫn dành cho bản phân phối khác.

### 1.2. Các mốc cần đi qua

~~~mermaid
flowchart LR
    A[Client có địa chỉ đích] --> B[Đường mạng và TCP tới cổng server]
    B --> C[Trao đổi giao thức SSH]
    C --> D[Xác minh danh tính server]
    D --> E[Xác thực tài khoản người dùng]
    E --> F[Mở phiên và chạy tác vụ được phép]
~~~

Mỗi mốc cung cấp một loại bằng chứng:

- Cổng TCP mở cho biết có một endpoint chấp nhận kết nối ở thời điểm thử.
- SSH trao đổi được cho biết client đã nói chuyện với một dịch vụ tương thích.
- Host key giúp kiểm tra đó có đúng máy chủ dự kiến không.
- Xác thực thành công cho biết tài khoản được chấp nhận theo chính sách.
- Mở được phiên mới và chạy lệnh cần thiết xác nhận mục tiêu quản trị thực tế.

Một phép thử cổng không xác nhận toàn bộ các mốc sau nó. Banner ghi OpenSSH cũng không tự xác minh danh tính máy.

### 1.3. Cổng server và cổng client

SSH thường dùng TCP port 22 ở phía server. Client kết nối đến cổng đó từ một cổng nguồn do hệ điều hành chọn, thường là cổng tạm thời. Đừng mở cổng nguồn của client trên server vì nhìn nhầm một dòng kết nối established.

Cổng 22 là mặc định, không phải điều kiện bắt buộc của giao thức. Một hệ thống đã được cấu hình có thể dùng cổng khác; kiểm tra dữ kiện thật trước khi kết luận “không có SSH” chỉ vì không thấy 22.

Bài thực hành chính giữ cổng 22. Đổi cổng, giới hạn địa chỉ nghe và thay chính sách xác thực là những thay đổi cần được lập riêng sau khi biết cách kiểm chứng dịch vụ ban đầu.

## 2. Chuẩn bị lab và đường phục hồi

### 2.1. Dữ kiện minh họa

| Mục | Giá trị hoặc điều kiện |
| --- | --- |
| Server | Ubuntu VM có sudo, APT và systemd |
| Giao diện quản trị | enp1s0, thay theo máy thật |
| IPv4 server | 192.0.2.20 |
| IPv4 client được phép | 192.0.2.30 |
| Cổng SSH | TCP 22 |
| Tài khoản thử | labadmin đã tồn tại và được cấp quyền đăng nhập |
| Phương thức xác thực | Mật khẩu hoặc public key theo chính sách lab đã chuẩn bị |
| Kênh cứu hộ | Console VM đã đăng nhập được |
| Mạng | Lab quản trị được phép; đường đi và đường trả về đã chuẩn bị |

192.0.2.0/24 là vùng địa chỉ tài liệu. Bạn phải thay bằng địa chỉ được cấp trong một lab có thật; ví dụ không cung cấp một server SSH đang mở sẵn. Bài không có đầu ra đã được chạy thành công trên Ubuntu.

Chỉ thử đúng địa chỉ/cổng của máy được giao. Không quét một dải mạng để tự tìm mục tiêu khi đã có dữ kiện quản trị.

### 2.2. Cài server có thể làm dịch vụ bắt đầu nhận kết nối

Trong nhiều môi trường, quá trình cài gói sẽ đồng thời tạo hoặc khởi động unit tương ứng. Vì vậy, trước khi cài cần biết máy nối mạng nào và chính sách truy cập hiện hành.

Nếu đang làm trên server đã có SSH, ghi hiện trạng và giữ phiên quản trị cũ cùng console. Không gỡ rồi cài lại gói chỉ để “bắt đầu sạch”. Một máy đang phục vụ có thể có cổng, host key và chính sách đăng nhập riêng cần được giữ.

### 2.3. Kiểm tra hệ điều hành, địa chỉ và gói hiện có

Trên server Ubuntu:

~~~bash
cat /etc/os-release
ip -br address
ip route show
dpkg-query -W openssh-server
~~~

Nếu dpkg-query báo không có gói, đó là dữ kiện cho bước cài. Nếu có bản ghi, đọc cả trạng thái cài đặt khi cần; chỉ một tên xuất hiện trong cơ sở dữ liệu không luôn có nghĩa cấu hình gói đã hoàn tất.

Một phép kiểm tra chi tiết hơn:

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' openssh-server
apt-cache policy openssh-server
~~~

Ghi phiên bản đang cài và candidate từ nguồn APT hiện có. Không so một số phiên bản upstream trên Internet rồi tự kết luận gói Ubuntu chưa có bản sửa: bản phân phối có thể cung cấp bản vá qua phiên bản gói của mình.

Nếu môi trường không dùng systemd, phần unit bên dưới cần cách quản lý tương ứng. Container và WSL cũng có thêm lớp mạng/runtime; không giả định mọi Ubuntu guest nhận kết nối LAN giống một VM thông thường.

## 3. Cài OpenSSH Server bằng APT

### 3.1. Làm mới thông tin gói và cài đúng thành phần

Trên server:

~~~bash
sudo apt update
sudo apt install openssh-server
~~~

Chạy từng lệnh và đọc thông báo. Update làm mới thông tin từ các nguồn gói được cấu hình; install yêu cầu cài gói cùng dependency cần thiết. Đọc danh sách thay đổi trước khi chấp nhận ở lời nhắc. Tham khảo [APT trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/apt.8.html).

Gói server được tài liệu Ubuntu hướng dẫn cài bằng apt install openssh-server; client là thành phần riêng. Xem [OpenSSH Server của Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

Nếu APT không truy cập được kho, hãy phân biệt DNS, route, proxy, mirror và lỗi chữ ký. Không bỏ kiểm tra chữ ký hoặc tải một binary sshd từ nơi không xác định để vượt qua lỗi cài gói.

Nếu trình cài đặt hỏi về một tệp cấu hình đã bị chỉnh, đọc khác biệt và chính sách của máy trước khi chọn. Không tự ghi đè cấu hình của một server đã có người quản lý.

### 3.2. Kiểm tra gói sau khi lệnh hoàn tất

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' openssh-server
command -v sshd
sudo /usr/sbin/sshd -t
~~~

Mục tiêu là xác nhận gói ở trạng thái installed, daemon có trên đĩa và bước kiểm tra cấu hình không báo lỗi. Dùng đường dẫn đầy đủ giúp tránh nhầm vấn đề PATH của shell với việc thiếu gói.

`sshd -t` kiểm tra cấu hình và tính hợp lệ liên quan tới host key theo chế độ kiểm tra của daemon. Lệnh thành công thường không cần in một đoạn “OK”; cần đọc mã trả về và stderr. Nó không mở một listener thử và không xác nhận client ở xa truy cập được. Tham khảo [sshd trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/sshd.8.html).

Nếu báo lỗi thư mục runtime hoặc host key, đọc chính lỗi và trạng thái package/unit. Không chmod toàn bộ /etc/ssh hay tự tạo hàng loạt tệp để lệnh hết báo. Gói và unit có trách nhiệm tạo các thành phần theo mô hình hệ thống; một lỗi khởi tạo cần được xử lý đúng nguyên nhân.

Không xóa host key của một máy đã được client tin cậy để “sửa SSH”. Tạo lại host key đổi danh tính server và ảnh hưởng các lần kết nối sau.

## 4. Nhận diện mô hình khởi động trước khi bật unit

### 4.1. Service trực tiếp và socket activation

| Mô hình | Ai giữ socket lắng nghe ban đầu? | Trạng thái cần đọc |
| --- | --- | --- |
| Daemon chạy trực tiếp | sshd do ssh.service quản lý | ssh.service và listener |
| Socket activation | systemd quản lý ssh.socket, kích hoạt service khi cần | ssh.socket, service liên quan và listener |

Với socket activation, ssh.service có thể chưa chạy trước kết nối đầu tiên mà cổng vẫn được systemd lắng nghe. Sau khi kết nối, service có thể đã được kích hoạt. Vì vậy, một dòng inactive của service chưa đủ để kết luận SSH không dùng được.

Ubuntu đã chuyển sang socket activation mặc định trong một số dòng phát hành từ 22.10; máy nâng cấp hoặc image có chính sách khác có thể khác. Ubuntu 24.04 có cơ chế generator liên quan địa chỉ/cổng. Đọc cấu hình cài trên máy thay vì chỉ suy từ số bản phát hành. Tham khảo [thông báo socket activation của Ubuntu](https://discourse.ubuntu.com/t/sshd-now-uses-socket-based-activation-ubuntu-22-10-and-later/30189/1).

### 4.2. Nhóm lệnh quan sát unit

~~~bash
systemctl status ssh.service ssh.socket --no-pager
systemctl is-enabled ssh.service
systemctl is-enabled ssh.socket
systemctl list-sockets --all
systemctl cat ssh.service
systemctl cat ssh.socket
~~~

Một unit không tồn tại, disabled, static hoặc masked phải được đọc theo mô hình thực tế. Status/is-enabled có thể trả mã khác 0 trong các trạng thái ấy; đừng đưa nhóm lệnh vào script rồi bỏ qua ý nghĩa output.

`active` mô tả runtime, còn `enabled` liên quan việc unit được kéo vào quá trình kích hoạt theo cấu hình. Enabled chưa chứng minh runtime đang hoạt động; active cũng chưa chứng minh lần boot tới sẽ khởi động đúng như yêu cầu. Xem [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Systemctl cat giúp thấy unit và drop-in được đọc; không sửa trực tiếp tệp unit do gói cung cấp để chữa một lần kiểm tra. Lab chính không chuyển đổi mô hình activation.

### 4.3. Khởi động đúng nhánh khi cần

Nếu gói đã khởi tạo listener đúng thì tiếp tục kiểm chứng, không chạy thêm lệnh bật cả hai mô hình.

Nếu đã xác định máy dùng socket activation, ssh.socket tồn tại, không bị mask và chính sách yêu cầu bật theo boot:

~~~bash
sudo systemctl enable --now ssh.socket
~~~

Nếu đã xác định máy dùng daemon chạy trực tiếp, ssh.service là unit đúng của môi trường:

~~~bash
sudo systemctl enable --now ssh.service
~~~

Chọn một nhánh theo mô hình hiện hữu. Không chạy cả hai một cách máy móc và không unmask một unit khi chưa biết lý do nó bị mask. Nếu package không tự start vì chính sách image, phải hiểu chính sách ấy trước khi đổi.

Socket unit mô tả endpoint do systemd quản lý và unit service liên quan; cơ chế này được giải thích trong [systemd.socket](https://www.freedesktop.org/software/systemd/man/latest/systemd.socket.html).

## 5. Kiểm tra cổng đang lắng nghe trên server

### 5.1. Đọc listener bằng ss

~~~bash
sudo ss -ltnp 'sport = :22'
sudo ss -4 -ltnp 'sport = :22'
sudo ss -6 -ltnp 'sport = :22'
~~~

| Tùy chọn | Ý nghĩa |
| --- | --- |
| -l | Chỉ socket lắng nghe |
| -t | TCP |
| -n | Hiện số cổng/địa chỉ thay vì phân giải tên |
| -p | Thông tin tiến trình khi có quyền quan sát |
| -4 hoặc -6 | Chọn họ giao thức |

Dùng cổng thực tế nếu hệ thống không dùng 22. Nếu không có kết quả, mở rộng xem các listener TCP rồi tìm endpoint dự kiến:

~~~bash
sudo ss -ltnp
~~~

Không coi một dòng established là listener. Không có quyền xem tên tiến trình cũng không có nghĩa socket không tồn tại. Tham khảo [ss](https://man7.org/linux/man-pages/man8/ss.8.html).

### 5.2. Diễn giải địa chỉ bind

| Địa chỉ cục bộ dạng mẫu | Phạm vi có thể nhận |
| --- | --- |
| 127.0.0.1:22 | IPv4 loopback trên chính server |
| 192.0.2.20:22 | Địa chỉ IPv4 cụ thể đó |
| 0.0.0.0:22 | Các địa chỉ IPv4 theo wildcard bind |
| [::1]:22 | IPv6 loopback |
| [::]:22 hoặc *:22 tùy output | Cần xác định họ giao thức và chế độ socket |

Wildcard không bảo đảm firewall cho phép mọi nguồn. Bind đúng địa chỉ cũng không tạo địa chỉ ấy trên card hoặc route đến nó.

Một listener IPv6 wildcard có thể có hành vi IPv4 khác nhau theo cấu hình socket/kernel. Không kết luận “chỉ có IPv6” hoặc “chắc chắn dùng cả hai” chỉ từ một dòng dạng tcp6. Kiểm tra riêng IPv4/IPv6 từ client nếu yêu cầu có cả hai.

Nếu tên tiến trình là systemd, hãy đối chiếu ssh.socket trước khi cho rằng cổng bị một chương trình lạ chiếm. Nếu là tiến trình khác không thuộc mô hình SSH đã chọn, xác định nó rồi xử lý xung đột có chủ đích; không kill theo số cổng một cách mù quáng.

### 5.3. Cấu hình khai báo không thay thế socket thực tế

Để đọc một số giá trị hiệu lực của daemon:

~~~bash
sudo /usr/sbin/sshd -T | grep -E '^(port|addressfamily|listenaddress) '
~~~

Đây là góc nhìn cấu hình của sshd, không phải danh sách socket đang tồn tại. Nếu unit có tham số dòng lệnh, tệp cấu hình khác hoặc socket activation, cần đối chiếu cả những nguồn ấy với ss và systemctl cat.

Các khóa như Port, ListenAddress và AddressFamily có liên quan nhưng không giống nhau. Một số directive cho phép nhiều giá trị; các directive khác dùng giá trị nhận được đầu tiên. Không tự tạo một tệp 99-...conf rồi mặc định nó ghi đè mọi giá trị trước.

Ubuntu thường Include các snippet ở đầu sshd_config; cấu hình thực tế còn có thể có Match theo ngữ cảnh kết nối. Khi cần kiểm tra chính sách cho một user/source cụ thể, dùng chế độ kiểm tra có ngữ cảnh phù hợp với phiên bản, không chỉ grep một dòng tệp. Xem [sshd_config trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man5/sshd_config.5.html).

Bài này không yêu cầu sửa cổng hoặc ListenAddress. Nếu máy đang có cấu hình khác, ghi rõ điểm khác đó và dùng đúng cổng đã được cấp. Không bỏ một hạn chế chủ đích chỉ để giống ví dụ mặc định.

## 6. Kiểm tra từ gần đến xa

### 6.1. Kiểm tra TCP tại chính server

Nếu có netcat phiên bản hỗ trợ các tùy chọn dưới đây:

~~~bash
nc -vz -w 3 127.0.0.1 22
nc -vz -w 3 192.0.2.20 22
~~~

Lệnh đầu dùng loopback. Lệnh sau dùng địa chỉ thật của server thay cho mẫu. Chỉ chạy nếu địa chỉ ấy đang thuộc máy và được phép thử.

Thành công ở loopback cho biết endpoint tại loopback chấp nhận TCP, không chứng minh bind trên LAN hoặc đường client đến server. Thử địa chỉ LAN từ chính server vẫn chưa đi qua toàn bộ đường mạng từ client bên ngoài.

Nếu nc không có, không cần trì hoãn việc kiểm tra listener; có thể dùng OpenSSH client ở bước tiếp theo hoặc cài công cụ kiểm tra được môi trường cho phép. Không tải một script quét cổng để thay cho một phép thử TCP đơn giản.

Các tùy chọn nc khác nhau giữa các triển khai; mẫu dùng biến thể netcat-openbsd phổ biến trên Ubuntu. Tham khảo [nc trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/nc_openbsd.1.html).

### 6.2. Xác định địa chỉ đích ở client

Từ Ubuntu client:

~~~bash
ip -br address
ip route get 192.0.2.20
~~~

Nếu kết nối bằng tên:

~~~bash
getent ahosts lab-server.example.test
~~~

Thay tên bằng tên thật được lab chuẩn bị. Nếu tên trả nhiều địa chỉ, xác định client đang thử địa chỉ nào. Một bản ghi AAAA không dùng được có thể làm kết quả khác lần thử IPv4.

Để tách DNS khỏi TCP, phép thử đầu nên dùng địa chỉ IP đã biết đúng. Sau khi đạt, kiểm tra lại tên mà người dùng thực sự sẽ dùng. Cổng đúng trên sai địa chỉ vẫn có thể dẫn đến nhầm máy.

### 6.3. Thử TCP từ client Ubuntu hoặc Windows

Từ Ubuntu client có nc:

~~~bash
nc -vz -w 3 192.0.2.20 22
~~~

Từ Windows PowerShell:

~~~powershell
Test-NetConnection -ComputerName 192.0.2.20 -Port 22
~~~

Đọc TcpTestSucceeded và địa chỉ mà công cụ thực sự thử. Nếu PingSucceeded false nhưng TcpTestSucceeded true, TCP vẫn có thể dùng được; không bắt buộc Echo ICMP phải được cho phép. Test-NetConnection được mô tả trong [tài liệu Microsoft](https://learn.microsoft.com/en-us/powershell/module/nettcpip/test-netconnection).

Một phép TCP thành công chưa xác nhận đúng SSH, đúng host key hoặc tài khoản đăng nhập được. Ngược lại, timeout TCP hướng điều tra đến đường mạng, listener hoặc chính sách lọc trước khi bạn chỉnh mật khẩu.

Kiểm tra đúng cổng và đúng họ giao thức. Nếu yêu cầu quản trị bằng IPv6, dùng một địa chỉ IPv6 được cấp cùng route thật; không suy từ một lần IPv4 thành công rằng IPv6 cũng đạt.

## 7. Firewall và các lớp mạng bên ngoài

### 7.1. Kiểm tra chính sách host trước khi thêm rule

Nếu UFW là công cụ đang được dùng trên server:

~~~bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw app list
sudo ufw app info OpenSSH
~~~

Profile OpenSSH nếu có là một mô tả cổng/protocol của ứng dụng. Đọc nội dung profile trước khi dùng, nhất là máy có cổng tùy chỉnh. Profile không tự biết mọi thay đổi cổng bạn vừa thực hiện ở nơi khác.

UFW inactive không chứng minh mọi lớp lọc trên máy hoặc hạ tầng đều không tồn tại. Máy có thể dùng nftables, công cụ quản lý khác, security group hoặc ACL bên ngoài. Không bật thêm UFW lên một hệ thống đã có chính sách khác chỉ để khớp bài thực hành.

### 7.2. Rule minh họa cho một client đã được cấp

Trong lab độc lập mà UFW **đã hoạt động**, chính sách hiện hữu do bạn quản lý và cần cho phép client 192.0.2.30 đến server TCP 22, có thể xem ứng viên:

~~~bash
sudo ufw --dry-run allow proto tcp from 192.0.2.30 to any port 22
~~~

Đọc phạm vi trước khi thêm thật:

~~~bash
sudo ufw allow proto tcp from 192.0.2.30 to any port 22
sudo ufw status numbered
~~~

Thay địa chỉ nguồn bằng IP thực tế server nhìn thấy. NAT hoặc bastion có thể làm nó khác IP laptop. Nếu cần nhiều client hoặc IPv6, lập rule theo đúng mạng được phép, không mở rộng ra mọi nơi chỉ để phép thử qua.

Đây là ngoại lệ cho phép nguồn cụ thể, không tự tạo chính sách “chỉ nguồn này được phép”. Nếu đã có một rule rộng hơn cho mọi nguồn đến cổng 22, việc thêm rule hẹp không xóa quyền rộng ấy. Đọc toàn bộ chính sách có liên quan.

Không chạy ufw enable, reset hoặc disable qua đường SSH duy nhất như bước chữa chung. Bài chỉ minh họa thêm một rule vào lab đã xác định; thiết kế firewall mới là một thay đổi riêng. Cú pháp rule theo nguồn và dry-run có trong [hướng dẫn firewall Ubuntu](https://ubuntu.com/server/docs/how-to/security/firewalls/).

### 7.3. Security group, NAT và mạng máy ảo

| Môi trường | Lớp cần kiểm tra thêm |
| --- | --- |
| VM dùng bridged hoặc mạng lab định tuyến | Địa chỉ guest, đường giữa client/guest, ACL |
| VM dùng NAT | Cách host tiếp cận guest hoặc port forwarding đã được cấu hình |
| Cloud | Security group, network ACL, route và chính sách IP quản trị |
| VPN/bastion | Cổng ở chặng cuối, nguồn thực tế và đường trả về |
| Container/WSL | Namespace, địa chỉ guest và cơ chế xuất cổng của runtime/nền tảng |

Ví dụ một NAT có thể ánh xạ TCP 2222 ở host sang TCP 22 ở guest. Khi đó client dùng cổng 2222 của host, còn ss trong guest vẫn thấy 22. Hai giá trị không mâu thuẫn. Cần ghi cả endpoint client dùng và endpoint cuối mà sshd nhận.

Cài openssh-server trong guest không tự tạo một rule port forwarding trên hypervisor/router. Không cấu hình NAT trên máy ngẫu nhiên nếu topology chưa yêu cầu.

### 7.4. Đọc đường trả về

Trên server, kiểm tra route về client thực tế:

~~~bash
ip route get 192.0.2.30
ip rule show
~~~

Nếu có policy routing, xem các bảng liên quan. TCP cần các gói đi và về; một listener đúng không sửa được đường trả về sai gateway hoặc địa chỉ nguồn.

Không đổi default route để thử SSH khi chưa có bằng chứng route là vấn đề. Giữ console và nguồn cấu hình mạng đúng nếu phải thay lớp mạng trong một bước riêng.

## 8. Thử giao thức SSH và đăng nhập

### 8.1. Xác minh host key qua kênh tin cậy

Trước lần kết nối đầu, từ console server, đọc fingerprint của public host key đã có. Ví dụ nếu server có khóa Ed25519:

~~~bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256
~~~

Chỉ đọc tệp .pub, không in hoặc sao chép private host key. Nếu server dùng loại khác, lấy fingerprint của đúng public key tương ứng theo chính sách lab.

Ở client, khi OpenSSH hỏi xác nhận danh tính lần đầu, so fingerprint và loại khóa với dữ kiện lấy qua console/kênh quản trị tin cậy. Chỉ chấp nhận sau khi khớp. Nếu client đã biết máy, cảnh báo khóa thay đổi cần được điều tra chứ không tự xóa entry.

Không dùng StrictHostKeyChecking=no để bỏ qua bước này. Ssh-keyscan có thể thu thập khóa từ mạng nhưng bản thân việc thu thập không xác thực rằng khóa thuộc máy đúng. Đọc fingerprint là một chức năng của [ssh-keygen](https://man.openbsd.org/ssh-keygen).

Banner phiên bản OpenSSH không thay cho host key. Nhiều máy có thể dùng cùng gói và banner giống nhau.

### 8.2. Kết nối bằng tài khoản lab đã chuẩn bị

Từ client có OpenSSH:

~~~bash
ssh -o ConnectTimeout=5 -p 22 labadmin@192.0.2.20
~~~

Thay username, địa chỉ và cổng theo dữ kiện được cấp. ConnectTimeout giới hạn một phần giai đoạn thiết lập; không coi 5 giây là thời hạn tổng thể cho mọi thao tác xác thực hoặc phiên làm việc.

Nếu lab dùng khóa, dùng key theo quy trình đã chuẩn bị của tài khoản. Nếu dùng mật khẩu, nhập tại lời nhắc tương tác; không đưa mật khẩu vào dòng lệnh hoặc tệp nhật ký.

Bài không yêu cầu bật đăng nhập root hoặc bật PasswordAuthentication để “chắc chắn vào được”. Cloud image thường có chính sách tài khoản/xác thực riêng; nếu đến bước Permission denied, cần đọc chính sách ấy thay vì nới mọi cơ chế đăng nhập.

Khi vào được shell, kiểm tra đơn giản:

~~~bash
whoami
hostname
~~~

Đối chiếu username và tên máy với server dự kiến. Nếu nhiệm vụ cần sudo, kiểm tra quyền được cấp bằng thao tác phù hợp của lab; đăng nhập SSH thành công không tự cấp quyền root.

Kết thúc phiên thử:

~~~bash
exit
~~~

Cú pháp kết nối và các tùy chọn client có trong [ssh(1)](https://man.openbsd.org/ssh).

### 8.3. Bắt buộc kiểm tra một kết nối mới

Nếu đang giữ một phiên SSH để quản trị, đừng chỉ tiếp tục gõ lệnh trong phiên ấy sau thay đổi. Tạo phiên mới đến endpoint dự kiến trước khi đóng phiên cũ.

Với client có cấu hình multiplex, một terminal mới có thể tái dùng transport đã mở. Để phép thử thực sự thiết lập kết nối mới trong lab:

~~~bash
ssh -o ControlMaster=no -o ControlPath=none -o ConnectTimeout=5 -p 22 labadmin@192.0.2.20
~~~

Giữ các thiết lập xác thực, bastion và host key đúng chính sách. Không bỏ một chặng ProxyJump cần thiết chỉ để giống câu lệnh mẫu.

Thành công của một kết nối mới cung cấp bằng chứng về listener và chính sách hiện hành. Nó vẫn chỉ đúng với nguồn, địa chỉ, họ giao thức, cổng và tài khoản đã thử; ghi phạm vi ấy trong báo cáo.

### 8.4. Dùng verbose để biết đang dừng ở đâu

Khi cần:

~~~bash
ssh -vv -o ConnectTimeout=5 -p 22 labadmin@192.0.2.20
~~~

Đọc các mốc: địa chỉ/cổng đang thử, TCP có thiết lập không, trao đổi phiên bản/khóa, host key và phương thức xác thực. Chọn mức debug phù hợp, không lặp đăng nhập sai liên tục để tránh kích hoạt chính sách giới hạn.

Verbose có thể chứa username, tên host, đường key và thông tin nội bộ. Khi chia sẻ, chỉ trích đoạn liên quan và che dữ liệu không cần thiết. Không gửi private key hoặc mật khẩu.

## 9. Log phía server và cách phân loại lỗi

### 9.1. Đọc log đúng thời điểm

Trên server:

~~~bash
sudo journalctl -b -u ssh.service -u ssh.socket --no-pager -n 100
~~~

Đối chiếu thời điểm client thử. Trên máy có cơ chế syslog ghi auth.log, tệp đó có thể cung cấp thêm dữ kiện:

~~~bash
sudo tail -n 80 /var/log/auth.log
~~~

Không phải mọi image đều có tệp auth.log; thiếu tệp không chứng minh không có log. Đọc journal và cấu hình logging thực tế. Tên client nhìn thấy trong log có thể là IP NAT/bastion.

Nếu log không có sự kiện tương ứng, có thể query chưa tới lớp SSH, sai endpoint hoặc nguồn logging khác. Không suy ngay “firewall chặn” chỉ từ việc không thấy một dòng trong một tệp.

### 9.2. Ma trận lỗi

| Triệu chứng | Lớp ưu tiên kiểm tra |
| --- | --- |
| Could not resolve hostname | Tên đích và DNS/NSS ở client |
| No route to host / network unreachable | Route, trạng thái mạng và phản hồi lỗi từ đường đi |
| Connection timed out | Địa chỉ/cổng, route, filter, NAT, listener và đường trả về |
| Connection refused | Có thể không có listener đúng endpoint hoặc có thiết bị chủ động reject |
| TCP thành công nhưng không có SSH | Dịch vụ khác, activation lỗi, trung gian hoặc giao thức |
| Host key khác/changed | Danh tính máy, dựng lại máy, IP trỏ sai hoặc rủi ro trung gian |
| Permission denied | Đã đến lớp xác thực; tài khoản, key, phương thức/chính sách |
| Vào được nhưng thiếu quyền sudo | Quyền tài khoản, khác với việc cổng SSH có hoạt động |
| Service inactive nhưng socket nghe | Có thể là socket activation đúng thiết kế |

Timeout không đồng nghĩa mật khẩu sai. Permission denied không thường được sửa bằng mở thêm cổng: kết nối đã tiến tới lớp xác thực. Refused cũng không chứng minh duy nhất service stopped, vì cơ chế reject có thể tạo biểu hiện tương tự.

Đối với lỗi xác thực, kiểm tra tài khoản có tồn tại, phương thức đã chuẩn bị và policy hiệu lực; không bật root login hoặc bỏ các giới hạn chỉ để vượt lỗi bài tập. Các chủ đề quản lý key/chính sách truy cập có quy trình riêng.

## 10. Cấu hình cổng: biết nơi đọc, chưa cần đổi trong bài này

Bài thực hành giữ TCP 22 để tập kiểm chứng từ đầu đến cuối. Nếu cổng thực tế khác, phải biết chính xác nguồn khai báo và endpoint đang chạy, không ghi thêm một Port mới chỉ để có giá trị theo mong muốn.

Một thay đổi cổng trong môi trường socket activation có thể liên quan cả cấu hình sshd, generator và socket unit tùy gói/phiên bản. Chỉ restart service không luôn cập nhật socket đang do systemd giữ. Ngược lại, thay tệp unit của gói có thể bị cập nhật gói thay lại hoặc bỏ qua cơ chế sinh cấu hình.

Trước một thay đổi như vậy cần:

1. Console hoặc kênh cứu hộ độc lập.
2. Backup đúng nguồn và ghi cả trạng thái unit/socket.
3. Kiểm tra cú pháp bằng sshd -t.
4. Đọc nguồn daemon và socket đã hợp nhất.
5. Chuẩn bị firewall/NAT/security group cho endpoint mới theo phạm vi được phép.
6. Áp dụng theo quy trình đúng của phiên bản.
7. Kiểm tra listener mới và một kết nối SSH mới.
8. Chỉ gỡ đường cũ khi đường mới đạt đầy đủ tiêu chí.

Không coi đổi cổng là thay cho xác thực và kiểm soát nguồn truy cập. Mục tiêu của bài này là biết phát hiện cổng thật, không tạo một thay đổi ngoài yêu cầu.

## 11. Kiểm tra vòng đời và trả lại trạng thái lab

### 11.1. Nếu muốn giữ OpenSSH Server

Sau khi đăng nhập mới thành công, ghi:

- Gói và phiên bản đã cài.
- Mô hình ssh.service hoặc ssh.socket đang được sử dụng.
- Unit được kích hoạt theo boot và runtime hiện tại.
- Địa chỉ, họ giao thức và cổng thực sự đang nghe.
- Rule firewall/hạ tầng cần thiết và nguồn client được phép.
- Host key đã xác minh qua kênh nào.
- Tài khoản và phương thức đã thử thành công.

Nếu yêu cầu dịch vụ có sau reboot, kiểm tra việc khởi động trong một cửa sổ đã có console và không gây mất phiên làm việc quan trọng. Sau boot, lặp kiểm tra unit, listener và kết nối mới từ client. Với socket activation, tiếp tục đọc socket trước khi gọi service inactive là lỗi.

Không reboot chỉ để tránh đọc một thông báo failed. Nếu cấu hình đang có lỗi, phải sửa nguồn trước; khởi động lại máy không làm một tệp cấu hình sai trở thành đúng.

### 11.2. Gỡ đúng rule mới của lab

Nếu bạn đã thêm rule minh họa và nó **chưa tồn tại trước lab**, khi kết thúc có thể xóa đúng rule ấy:

~~~bash
sudo ufw delete allow proto tcp from 192.0.2.30 to any port 22
sudo ufw status numbered
~~~

Dùng địa chỉ/cổng thật và chỉ thao tác khi không còn phụ thuộc vào đường ấy hoặc đang ở console. Nếu rule đã tồn tại từ trước, không xóa chỉ vì bạn vừa đọc nó trong bài. Không dùng ufw reset để hoàn tác một rule.

Nếu thay security group hoặc port forwarding trong lab, hoàn tác đúng đối tượng đã tạo theo quy trình hạ tầng. Xóa rule host không tự xóa quyền truy cập ở lớp bên ngoài và ngược lại.

### 11.3. Dừng dịch vụ trong lab độc lập

Nếu ca học yêu cầu dọn lại và server ban đầu không phục vụ SSH, thực hiện từ console. Với mô hình socket activation, chỉ dừng ssh.service có thể chưa ngăn kết nối mới vì ssh.socket vẫn giữ listener.

Sau khi xác định hai unit tồn tại và thuộc ca lab đang dọn, có thể dừng listener/socket trước rồi service:

~~~bash
sudo systemctl stop ssh.socket
sudo systemctl stop ssh.service
sudo ss -ltnp 'sport = :22'
~~~

Với mô hình không có ssh.socket, chỉ dùng unit service phù hợp. Nếu cổng khác 22, kiểm tra đúng cổng. Không chạy các lệnh này từ đường SSH duy nhất rồi kỳ vọng phiên sẽ luôn sống; unit và chính sách session có thể khác theo môi trường.

Dừng runtime khác với bỏ cấu hình khởi động. Chỉ disable unit mà bạn đã enable mới trong lab và không cần giữ, theo đúng trạng thái ban đầu đã ghi. Không disable một đường truy cập có trước.

Gói có thể được giữ lại nhưng không chạy, hoặc được gỡ theo mục tiêu lab. Nếu cần gỡ, đọc transaction APT và phụ thuộc trước; không purge toàn bộ /etc/ssh hoặc xóa host key/client key như cách dọn nhanh. Trạng thái server và dữ liệu client là hai phạm vi khác nhau.

### 11.4. Máy đã có SSH từ trước

Đối với server đang được quản trị, điểm quay lại là trạng thái đã ghi trước đợt thực hành, không phải “không còn SSH”. Không dừng unit, gỡ gói hoặc xóa firewall rule hợp lệ chỉ để kết thúc bài.

Nếu có thay đổi ngoài cài gói, phục hồi đúng nguồn đã sửa, kiểm tra cấu hình rồi áp dụng bằng mô hình quản lý hiện hữu. Luôn kiểm tra kết nối mới trước khi đóng đường quản trị còn dùng được.

## 12. Quy trình kiểm tra ngắn có thể lặp lại

| Bước | Phép kiểm tra | Câu hỏi |
| --- | --- | --- |
| 1 | dpkg-query và nguồn APT | Gói server đã cài hoàn chỉnh chưa? |
| 2 | sshd -t | Cấu hình/host key có vượt bước kiểm tra của daemon không? |
| 3 | systemctl service/socket | Ai chịu trách nhiệm lắng nghe và kích hoạt? |
| 4 | ss trên server | Địa chỉ/cổng/họ giao thức nào thực sự nghe? |
| 5 | TCP test từ client | Đường client đến endpoint có nhận TCP không? |
| 6 | SSH cùng fingerprint tin cậy | Có đúng server dự kiến không? |
| 7 | Đăng nhập tài khoản đã chuẩn bị | Xác thực và mở phiên có đạt không? |
| 8 | Kiểm tra sau sự kiện nếu yêu cầu | Dịch vụ có tồn tại đúng vòng đời không? |

Nếu một bước thất bại, khoanh vùng ở bước ấy trước. Không cài lại gói ngay khi bước xác thực thất bại, không mở rộng firewall khi chỉ thiếu DNS client và không bỏ host key khi tên trỏ sang sai máy.

## 13. Bài thực hành và câu hỏi tự giải

### Bài thực hành — Cài và xác minh từ client

Chuẩn bị VM server và một client có đường mạng thật theo dữ kiện được cấp. Server có console, tài khoản hợp lệ và phương thức xác thực đã chuẩn bị; trước khi cài biết phạm vi truy cập được cho phép.

Yêu cầu thực hiện:

1. Ghi hệ điều hành, gói có sẵn, địa chỉ/cổng và trạng thái firewall.
2. Cài openssh-server nếu chưa có, đọc kết quả và kiểm tra cấu hình.
3. Xác định service trực tiếp hay socket activation.
4. Ghi listener bằng ss, giải thích phạm vi bind.
5. Kiểm tra TCP từ đúng client, không chỉ từ loopback.
6. Lấy fingerprint public host key qua console, đối chiếu ở client.
7. Tạo một phiên SSH mới, kiểm tra username/tên máy rồi thoát.
8. Đọc log phía server tại thời điểm thử.
9. Nếu mục tiêu giữ qua reboot, kiểm chứng trong cửa sổ có console.
10. Kết thúc theo nhánh giữ hoặc dọn đúng trạng thái ban đầu.

Nếu không có client hoặc mạng chưa dựng, ghi rõ phần nào chỉ được kiểm tra trên server. Không dựng đầu ra “SSH đã vào được từ máy khác” chỉ từ một listener cục bộ.

### Tình huống A — Có client nhưng không có server

Một máy Ubuntu chạy được ssh -V và kết nối đi đến máy khác. Người học kết luận máy đó đã nhận SSH từ xa. Kết luận còn thiếu gì? Cần tìm gói và listener nào?

### Tình huống B — Service inactive

Trước kết nối đầu tiên, ssh.service inactive. Ssh.socket active, ss cho thấy systemd giữ cổng dự kiến. Có đủ để nói cài server thất bại không? Phép thử tiếp theo là gì?

### Tình huống C — Chỉ nghe loopback

Ss cho thấy 127.0.0.1:22, kiểm tra nc trên loopback thành công. Client ở máy khác không kết nối được đến IP LAN. Mở firewall cho TCP 22 có tự làm listener xuất hiện trên LAN không?

### Tình huống D — TCP thành công, xác thực thất bại

Test-NetConnection từ Windows trả TcpTestSucceeded true. SSH trao đổi host key đã xác minh nhưng cuối cùng báo Permission denied. Có nên đổi cổng hoặc tắt firewall trước không? Cần kiểm tra lớp nào?

### Tình huống E — NAT hai cổng khác nhau

Lab có quy tắc host TCP 2222 chuyển đến guest TCP 22. Ss trong guest cho thấy 22. Client kết nối đến IP host phải chọn cổng nào? Có mâu thuẫn giữa cấu hình NAT và cổng guest không?

### Tình huống F — Rule hẹp bên cạnh rule rộng

Firewall đã có rule cho phép mọi nguồn đến TCP 22. Sau đó thêm rule chỉ cho 192.0.2.30 đến TCP 22. Có thể kết luận chỉ client đó được truy cập không? Vì sao cần đọc chính sách đầy đủ?

### Tình huống G — Dừng service để dọn lab

Ở một VM dùng socket activation, người học dừng ssh.service nhưng vẫn tạo được kết nối mới. Giải thích khả năng này. Nếu mục tiêu là dừng tiếp nhận SSH trong lab độc lập, phải xác định thành phần nào còn lắng nghe?

## 14. Gợi ý tự đối chiếu

### Đáp án A

Ssh -V chỉ xác nhận client có sẵn và phiên bản của client. Cần xem openssh-server đã cài chưa, unit quản lý tương ứng và listener TCP của server. Kết nối đi thành công không chứng minh kết nối vào đã được cung cấp hoặc cho phép.

### Đáp án B

Chưa đủ để nói thất bại. Socket activation có thể giữ cổng trước khi daemon được kích hoạt. Tiếp theo kiểm tra TCP và giao thức SSH từ client, quan sát service/log sau kết nối rồi thử xác thực bằng tài khoản hợp lệ.

Không bật cả service và socket chỉ để mọi dòng status đều có chữ active.

### Đáp án C

Không. Firewall cho phép hay chặn gói, không tự đổi địa chỉ bind của listener. Cần xác định ListenAddress/socket configuration và mục tiêu được phép nhận trên LAN, sau đó lập thay đổi riêng có console và kiểm chứng. Cũng phải kiểm tra route và chính sách ngoài host.

Loopback thành công chỉ là bằng chứng trong phạm vi loopback.

### Đáp án D

Chưa có lý do sửa cổng/firewall vì phiên đã đến lớp xác thực. Kiểm tra username, phương thức/key/mật khẩu được chuẩn bị, trạng thái tài khoản, chính sách hiệu lực và log phía server.

Không bật root login hoặc bỏ host key để vượt lỗi. Host key xác thực server và thông tin đăng nhập người dùng là hai việc riêng.

### Đáp án E

Client dùng IP host với cổng 2222 theo mapping, ví dụ tùy chọn -p 2222 của ssh. Guest nhận ở TCP 22. Hai cổng khác nhau ở hai endpoint là điều được NAT thiết kế, không phải mâu thuẫn.

Cần ghi rõ đang kiểm tra cổng host hay cổng guest để không mở/sửa nhầm lớp.

### Đáp án F

Không. Rule rộng vẫn có thể cho các nguồn khác truy cập; thêm rule hẹp không tự biến chính sách thành allowlist. Cần xem các rule có liên quan, thứ tự, default policy và lớp hạ tầng trước khi kết luận phạm vi.

Không xóa rule rộng nếu chưa biết dịch vụ/quản trị nào đang dựa vào nó. Thu hẹp truy cập là một thay đổi riêng cần điểm quay lại.

### Đáp án G

Ssh.socket còn có thể giữ listener và kích hoạt service lại khi có kết nối. Cần đọc cả socket/service và ss để xác định endpoint hiện hành. Nếu được phép dọn VM độc lập, dừng đúng socket và service từ console, rồi kiểm tra không còn listener mục tiêu.

Dừng runtime chưa đồng nghĩa đã khôi phục cấu hình enable/disable của lần boot tới.

## 15. Tiêu chí hoàn thành

| Mục | Bằng chứng cần có |
| --- | --- |
| Cài gói | Openssh-server ở trạng thái cài hoàn chỉnh và phiên bản được ghi |
| Cấu hình | Sshd -t thành công, lỗi/cảnh báo được giải thích |
| Khởi động | Hiểu service hay socket, runtime và chính sách boot |
| Endpoint | Đúng địa chỉ, họ giao thức và TCP port bằng ss |
| Đường mạng | Client thật đến được endpoint theo phạm vi được phép |
| Danh tính | Fingerprint server đã được đối chiếu qua kênh tin cậy |
| Truy cập | Phiên mới bằng tài khoản hợp lệ, đúng máy và quyền cần thiết |
| Log | Sự kiện tương ứng được quan sát hoặc giới hạn logging được ghi rõ |
| Kết thúc | Giữ/dọn theo trạng thái ban đầu, không mất đường quản trị |

Báo cáo tách rõ **gói đã cài**, **cổng đã lắng nghe**, **TCP từ client đã đến** và **SSH đã đăng nhập thành công**. Chỉ những lớp đã có bằng chứng mới được đánh dấu đạt. Cách ghi này giúp người khác tái kiểm tra và xử lý đúng phần còn thiếu trên một máy Ubuntu khác.
