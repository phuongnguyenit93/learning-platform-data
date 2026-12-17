# Quản lý dịch vụ DNS hoặc DHCP trong môi trường lab

## 1. Mục tiêu và phạm vi

Trong chương **Dịch vụ máy chủ**, bài này chọn **DNS** làm dịch vụ thực hành chính: vận hành BIND 9 trên Ubuntu Server 24.04 LTS trong một mạng máy ảo riêng. Đây là bài quản trị Linux: cài gói bằng APT, quản lý tiến trình bằng systemd, sửa cấu hình, xem nhật ký, kiểm chứng và hoàn tác.

Sau bài học, bạn cần làm được:

- Phân biệt lỗi cấp địa chỉ, lỗi kết nối và lỗi phân giải tên.
- Tạo DNS primary có thẩm quyền cho một zone thử nghiệm.
- Giới hạn địa chỉ lắng nghe và máy được phép hỏi.
- Kiểm tra bản ghi thuận, nghịch và DNS qua cả UDP lẫn TCP.
- Sửa một zone theo quy trình kiểm tra trước, nạp lại sau.
- Chẩn đoán theo bằng chứng thay vì tắt firewall hoặc sửa DNS của cả mạng.

Không triển khai DHCP trong phần thực hành. Không thay DNS trên router, mạng công ty hoặc máy của người khác. Mọi thao tác dưới đây chỉ dành cho máy ảo và mạng lab bạn sở hữu hoặc được phép quản trị.

## 2. DNS và DHCP giải quyết hai việc khác nhau

| Dịch vụ | Câu hỏi nó giải quyết | Ví dụ trong lab |
| --- | --- | --- |
| DNS | Tên này tương ứng với dữ liệu nào, chẳng hạn địa chỉ IP? | `node1.lab.test.` có bản ghi A là `192.168.77.20` |
| DHCP | Máy được cấp địa chỉ và các tùy chọn mạng nào trong thời hạn thuê? | Cấp IP, subnet mask, DNS server cho client |

DHCP có thể phát địa chỉ DNS server cho client, nhưng không vì vậy mà tự tạo bản ghi trong DNS. Việc cập nhật DNS động là một cấu hình riêng. Trong bài này, địa chỉ được đặt tĩnh để không trộn lỗi thuê địa chỉ với lỗi DNS.

Nếu chọn thực hành DHCP ở một lab khác, cần quyết định rõ interface phục vụ, subnet, pool, địa chỉ dành riêng và máy chủ DHCP đang có. Ubuntu có hướng dẫn chính thức cho Kea; bài hiện tại không yêu cầu cài hay khởi chạy dịch vụ đó. Không bật thêm DHCP trên cùng phân đoạn mạng thật chỉ để thử. Xem [Ubuntu: cài đặt và cấu hình ISC Kea](https://ubuntu.com/server/docs/how-to/networking/install-isc-kea/).

### DNS server có thẩm quyền khác resolver đệ quy

- **Authoritative server** trả lời từ dữ liệu zone mà nó quản lý.
- **Recursive resolver** tìm câu trả lời qua các máy chủ khác và thường lưu cache.
- **Primary** đọc dữ liệu zone do quản trị viên quản lý; **secondary** nhận bản sao zone từ máy chủ khác.

Bài này dùng **primary, authoritative-only**. Nó phục vụ `lab.test.`, không tìm tên Internet thay client. Vì vậy, thành công của lab không được đo bằng việc máy chủ này phân giải mọi website.

## 3. Thiết kế lab trước khi cài dịch vụ

### 3.1. Sơ đồ và bảng địa chỉ

```text
       Virtual switch nội bộ LAB-DNS
       Không bridge ra LAN, không port-forward
                   |
          +--------+--------+
          |                 |
       Ubuntu DNS        Ubuntu client
       ns1               node1
       192.168.77.10/24   192.168.77.20/24
```

| Thành phần | Giá trị dùng trong bài |
| --- | --- |
| Mạng lab | `192.168.77.0/24` |
| Máy chủ DNS | `192.168.77.10` |
| Máy client | `192.168.77.20` |
| Zone thuận | `lab.test` |
| Zone nghịch | `77.168.192.in-addr.arpa` |
| Tên máy chủ DNS | `ns1.lab.test.` |
| Tên máy client | `node1.lab.test.` |
| Bí danh để thử CNAME | `web.lab.test.` → `node1.lab.test.` |

Hậu tố `.test` dành cho thử nghiệm, không phải tên miền công khai cần đăng ký. Những mạng thử nghiệm khác nhau có thể dùng tên giống nhau nhưng cho kết quả khác nhau. Xem [RFC 6761, mục 6.2](https://www.rfc-editor.org/rfc/rfc6761.html#section-6.2).

Địa chỉ riêng không tự tạo ra cách ly. Cách ly đến từ cấu hình switch ảo, chế độ adapter và việc không nối phân đoạn này vào mạng thật. Nếu dải trên trùng LAN hoặc VPN hiện có, chọn một dải riêng không trùng và thay **đồng bộ** địa chỉ, ACL, reverse zone cùng các lệnh kiểm tra.

### 3.2. Điều kiện bắt buộc

1. Hai máy ảo Ubuntu mới, có quyền `sudo` và truy cập console của hypervisor.
2. Mỗi máy có một adapter nối cùng switch nội bộ. Không dùng chế độ bridged.
3. Tắt DHCP tích hợp của switch lab nếu có; hai IP trong bảng không được máy nào khác sử dụng.
4. Không cấu hình gateway trên interface lab. Không bật forwarding hoặc DHCP relay.
5. Có thể dùng thêm adapter NAT để tải gói, nhưng không cấu hình chuyển tiếp cổng. Ngắt adapter NAT sau khi cài gói, trước khi vận hành DNS.
6. Chụp snapshot trước khi thực hành. Không dùng máy đang phục vụ DNS cho người khác.

Trên mỗi máy, nhận diện interface theo adapter thực tế:

```bash
ip -br link
ip -br addr
ip route
```

Nếu đã đặt IP tĩnh bằng Netplan, giữ cấu hình đó. Không tạo YAML thứ hai khai báo trùng interface. Nếu chưa có IP, có thể dùng cách **tạm thời** dưới đây trên đúng adapter nội bộ đang chưa được cấu hình. Thay `enp0s8` bằng tên bạn vừa xác minh; không chạy trên adapter NAT hoặc adapter dùng để SSH.

Trên máy chủ:

```bash
LAB_IF=enp0s8
sudo ip link set dev "$LAB_IF" up
sudo ip address add 192.168.77.10/24 dev "$LAB_IF"
ip -br addr show dev "$LAB_IF"
```

Trên client:

```bash
LAB_IF=enp0s8
sudo ip link set dev "$LAB_IF" up
sudo ip address add 192.168.77.20/24 dev "$LAB_IF"
ip -br addr show dev "$LAB_IF"
ip route get 192.168.77.10
```

Không chạy lại lệnh `ip address add` nếu địa chỉ đã tồn tại. Cách tạm thời này không tồn tại qua khởi động lại và có thể bị trình quản lý mạng thay thế. Muốn lab tồn tại sau reboot, cấu hình IP tĩnh bằng Netplan trước, rồi xác minh lại. Bài DNS không yêu cầu sửa tuyến mặc định hay cấu hình DNS của hệ điều hành client.

## 4. Cài gói, nhận diện unit và sao lưu

Trên máy chủ, khi adapter NAT phục vụ tải gói còn hoạt động:

```bash
sudo apt update
sudo apt install bind9 bind9-utils dnsutils
systemctl list-unit-files 'named*' 'bind9*'
systemctl cat named.service
sudo systemctl stop named.service
named -v
```

Trên client:

```bash
sudo apt update
sudo apt install dnsutils
```

Bài dùng `named.service` của gói BIND trên Ubuntu. Một số hướng dẫn gọi qua tên tương thích `bind9.service`; hãy đọc unit thực tế, không coi tên gói và tên unit luôn giống nhau. Nếu `named.service` không tồn tại, dừng ở bước nhận diện gói/unit thay vì tự tạo service khác.

Gói có thể tự khởi động dịch vụ lúc cài, nên thực hiện bước dừng ngay trong lab cách ly. Sau khi cài xong ở cả hai máy, ngắt adapter NAT. Ghi lại trạng thái tự khởi động bằng `systemctl is-enabled named.service` để còn khôi phục.

Trên Ubuntu, cấu hình BIND nằm trong `/etc/bind`: `named.conf.options` chứa tùy chọn chung, `named.conf.local` chứa khai báo zone. Xem [Ubuntu: thiết lập DNS](https://ubuntu.com/server/docs/how-to/networking/install-dns/).

Sao lưu **một lần trước lần sửa đầu tiên**:

```bash
sudo install -d -m 700 /root/dns-lab-before
sudo cp -a /etc/bind/named.conf.options /root/dns-lab-before/
sudo cp -a /etc/bind/named.conf.local /root/dns-lab-before/
```

Nếu thư mục sao lưu đã chứa bản trước đó, không ghi đè nó. Hai zone tự tạo dưới đây phải chưa tồn tại; nếu đã có, kiểm tra chủ sở hữu và dữ liệu trước khi tiếp tục.

## 5. Giới hạn phạm vi phục vụ

Mở file bằng:

```bash
sudoedit /etc/bind/named.conf.options
```

Trên máy ảo mới dành riêng cho bài này, thay nội dung bằng:

```conf
acl lab_clients {
    127.0.0.1;
    192.168.77.0/24;
};

options {
    directory "/var/cache/bind";

    listen-on port 53 {
        127.0.0.1;
        192.168.77.10;
    };
    listen-on-v6 { none; };

    allow-query { lab_clients; };

    recursion no;
    allow-recursion { none; };
    allow-query-cache { none; };
    allow-transfer { none; };

    dnssec-validation auto;
};
```

Đây là lựa chọn giới hạn cho lab:

- Chỉ nghe DNS IPv4 tại loopback và IP lab, không nghe tại mọi địa chỉ.
- Chỉ nhận truy vấn từ subnet lab và loopback.
- Không cung cấp đệ quy hay quyền đọc cache cho client.
- Không cho phép tải toàn bộ zone vì lab chưa có secondary.
- Không có `forwarders`; không dùng DNS công cộng để trả lời zone riêng.

`listen-on-v6 { none; };` chỉ tắt listener DNS IPv6 của BIND, không tắt IPv6 trên hệ điều hành. `dnssec-validation auto;` không tự ký zone `lab.test`; ký DNSSEC là công việc khác.

Các tùy chọn lắng nghe, truy vấn, đệ quy và chuyển zone là những lớp kiểm soát khác nhau, không thay thế lẫn nhau. Xem [BIND 9: tham chiếu cấu hình và kiểm soát truy cập](https://bind9.readthedocs.io/en/v9.18.33/reference.html#access-control).

## 6. Khai báo và tạo dữ liệu zone

### 6.1. Khai báo hai zone

Mở `/etc/bind/named.conf.local`, giữ các dòng chú thích có sẵn và thêm:

```conf
zone "lab.test" {
    type primary;
    file "/etc/bind/db.lab.test";
    allow-update { none; };
    notify no;
};

zone "77.168.192.in-addr.arpa" {
    type primary;
    file "/etc/bind/db.192.168.77";
    allow-update { none; };
    notify no;
};
```

Hai zone là hai tập dữ liệu độc lập. Tạo bản ghi A không tự sinh PTR. Đây là zone tĩnh, không nhận cập nhật động và chưa có secondary để thông báo.

### 6.2. Zone thuận

Tạo `/etc/bind/db.lab.test` bằng `sudoedit`:

```dns
$ORIGIN lab.test.
$TTL 300

@ IN SOA ns1.lab.test. hostmaster.lab.test. (
    1       ; Serial
    3600    ; Refresh
    600     ; Retry
    86400   ; Expire
    300     ; Negative caching value
)

@       IN NS    ns1.lab.test.
ns1     IN A     192.168.77.10
node1   IN A     192.168.77.20
web     IN CNAME node1.lab.test.
```

Đọc ví dụ theo các điểm cần vận hành:

| Thành phần | Ý nghĩa trong ví dụ |
| --- | --- |
| `$ORIGIN` | Gốc dùng để hoàn thiện các tên tương đối |
| `@` | Chính gốc zone, tức `lab.test.` |
| `$TTL 300` | TTL mặc định là 300 giây cho bản ghi không đặt TTL riêng |
| SOA | Thông tin quản lý zone, gồm serial và các mốc thời gian |
| `hostmaster.lab.test.` trong SOA | Cách biểu diễn địa chỉ liên hệ `hostmaster@lab.test`, không phải khai báo mail server |
| NS | Tên DNS server có thẩm quyền của zone |
| A | Ánh xạ tên sang IPv4 |
| CNAME | Bí danh trỏ tới một tên khác, không trỏ trực tiếp tới IP |

Tên đích đầy đủ kết thúc bằng dấu chấm. Nếu viết `node1.lab.test` không có chấm cuối trong trường tên đích, nó có thể bị ghép thêm origin thành tên ngoài ý muốn. Không đặt A và CNAME tại cùng một tên `web`.

Serial là số phiên bản zone, không phải TTL. Mỗi lần công bố thay đổi, tăng serial của zone được sửa. Với lab nhỏ, dùng `1`, `2`, `3` dễ theo dõi hơn việc đưa ngày hiện tại vào ví dụ.

Refresh, Retry và Expire chủ yếu có ý nghĩa khi secondary đồng bộ. Giá trị cuối SOA liên quan tới cache câu trả lời âm; nó không phải TTL mặc định của mọi bản ghi. Xem [BIND 9: cấu trúc và ví dụ zone file](https://bind9.readthedocs.io/en/v9.18.33/chapter3.html).

### 6.3. Zone nghịch

Tạo `/etc/bind/db.192.168.77`:

```dns
$ORIGIN 77.168.192.in-addr.arpa.
$TTL 300

@ IN SOA ns1.lab.test. hostmaster.lab.test. (
    1
    3600
    600
    86400
    300
)

@  IN NS  ns1.lab.test.
10 IN PTR ns1.lab.test.
20 IN PTR node1.lab.test.
```

Với mạng `192.168.77.0/24`, ba octet đầu đảo thành `77.168.192`. Chủ sở hữu `20` bên trong zone hoàn thiện thành `20.77.168.192.in-addr.arpa.`, dùng để hỏi về IP `192.168.77.20`.

Ví dụ này chỉ áp dụng cho thiết kế /24 đã nêu, không phải công thức nguyên xi cho mọi subnet.

Đặt quyền cho **hai file zone vừa tạo**:

```bash
sudo chown root:bind /etc/bind/db.lab.test /etc/bind/db.192.168.77
sudo chmod 640 /etc/bind/db.lab.test /etc/bind/db.192.168.77
sudo -u bind test -r /etc/bind/db.lab.test && echo "forward readable"
sudo -u bind test -r /etc/bind/db.192.168.77 && echo "reverse readable"
```

Không dùng `chmod 777`. Không đổi quyền đệ quy cả `/etc/bind` vì thư mục còn chứa cấu hình và khóa của gói.

## 7. Kiểm tra trước khi khởi động

Trên máy chủ:

```bash
sudo named-checkconf /etc/bind/named.conf
sudo named-checkzone lab.test /etc/bind/db.lab.test
sudo named-checkzone 77.168.192.in-addr.arpa /etc/bind/db.192.168.77
sudo named-checkconf -z /etc/bind/named.conf
```

- `named-checkconf` kiểm tra cú pháp cấu hình cùng các file include.
- `named-checkzone` kiểm tra một zone theo đúng tên zone được truyền vào.
- `named-checkconf -z` thử nạp các primary zone trong cấu hình.

Thông thường, kiểm tra cấu hình hợp lệ không in thông báo; kiểm tra zone in serial và `OK`. Mọi lệnh phải thành công. Không chạy bước khởi động nếu còn lỗi.

Các công cụ này không chứng minh firewall thông, dữ liệu đúng ý nghiệp vụ hoặc daemon đọc được mọi tài nguyên lúc chạy. Xem [BIND 9: named-checkconf và named-checkzone](https://bind9.readthedocs.io/en/v9.18.33/manpages.html#named-checkconf-named-configuration-file-syntax-checking-tool).

### Firewall của máy chủ

Trước hết xem trạng thái hiện tại:

```bash
sudo ufw status verbose
```

Nếu UFW đang hoạt động, thêm hai luật hẹp trên **đúng interface lab**:

```bash
LAB_IF=enp0s8
sudo ufw allow in on "$LAB_IF" proto udp from 192.168.77.0/24 to 192.168.77.10 port 53
sudo ufw allow in on "$LAB_IF" proto tcp from 192.168.77.0/24 to 192.168.77.10 port 53
sudo ufw status numbered
```

Giữ cả TCP và UDP; không giả định TCP chỉ dành cho chuyển zone. Đừng dùng `ufw allow 53` rộng cho mọi nguồn khi chỉ cần lab. Nếu UFW đang tắt, bài này không yêu cầu bật nó một cách vội vàng giữa phiên SSH; sự cách ly switch và giới hạn BIND vẫn là điều kiện bắt buộc. Luật UFW thêm vào chưa có hiệu lực khi UFW chưa bật.

Cú pháp giới hạn nguồn, giao thức và kiểm tra luật được mô tả trong [Ubuntu: firewall](https://ubuntu.com/server/docs/how-to/security/firewalls/).

### Khởi động và xem bằng chứng

```bash
sudo systemctl start named.service
systemctl status named.service --no-pager
sudo journalctl -u named.service -b -n 60 --no-pager
sudo ss -lntup 'sport = :53'
```

Cần thấy service hoạt động, hai zone được nạp và `named` nghe UDP/TCP tại `192.168.77.10:53`. Không được có listener BIND trên IP NAT hay wildcard `0.0.0.0:53`.

Nếu thấy `systemd-resolved` tại `127.0.0.53:53`, đó là dịch vụ resolver cục bộ khác, không tự động là xung đột. Cần so sánh **địa chỉ, cổng và tiến trình**, không chỉ số cổng. BIND ở ví dụ chỉ chiếm `127.0.0.1` và IP lab. Xem [systemd-resolved: các giao diện phân giải tên](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

## 8. Kiểm chứng từ máy client

Tất cả truy vấn ở phần này gửi tới máy chủ lab được chỉ rõ bằng `@192.168.77.10`. Không cần sửa `/etc/resolv.conf`.

### 8.1. Thuận, bí danh và nghịch

```bash
dig @192.168.77.10 node1.lab.test. A +norecurse
dig @192.168.77.10 web.lab.test. CNAME +norecurse
dig @192.168.77.10 -x 192.168.77.20 +norecurse
dig @192.168.77.10 lab.test. SOA +norecurse
```

Kết quả cần đối chiếu:

| Truy vấn | Dữ liệu kỳ vọng |
| --- | --- |
| A của `node1.lab.test.` | `192.168.77.20` |
| CNAME của `web.lab.test.` | `node1.lab.test.` |
| PTR của `192.168.77.20` | `node1.lab.test.` |
| SOA của `lab.test.` | Serial ban đầu là `1` |

Kiểm tra cả header: `status: NOERROR`, cờ `aa` cho câu trả lời có thẩm quyền, và dòng `SERVER` đúng `192.168.77.10#53`. Chỉ có một IP trong phần ANSWER chưa đủ chứng minh đang hỏi đúng server.

`+norecurse` bỏ yêu cầu đệ quy; `-x` tạo truy vấn PTR. `+short` tiện đọc dữ liệu nhanh nhưng ẩn bớt bằng chứng chẩn đoán. Xem [Ubuntu manpage: dig](https://manpages.ubuntu.com/manpages/noble/man1/dig.1.html).

### 8.2. Kiểm tra TCP và câu trả lời âm

```bash
dig @192.168.77.10 node1.lab.test. A +tcp +norecurse
dig @192.168.77.10 missing.lab.test. A +norecurse
dig @192.168.77.10 node1.lab.test. AAAA +norecurse
```

- Truy vấn TCP phải trả cùng A như truy vấn mặc định.
- `missing.lab.test.` chưa tồn tại: kỳ vọng `NXDOMAIN`.
- `node1.lab.test.` tồn tại nhưng chưa có AAAA: kỳ vọng `NOERROR` với phần trả lời AAAA rỗng, thường gọi là NODATA.

Hai trường hợp cuối không phải cùng một lỗi. Không được thêm IPv6 giả chỉ để làm cho mọi truy vấn đều có ANSWER.

Có thể kiểm tra chính sách không cho chuyển zone trên **chính máy chủ lab**:

```bash
dig @192.168.77.10 lab.test. AXFR
```

Kỳ vọng chuyển zone thất bại vì `allow-transfer { none; };`. Đây là kiểm tra cấu hình của máy do bạn quản lý, không phải yêu cầu thử trên máy chủ bên ngoài.

### 8.3. DNS đúng không có nghĩa ứng dụng đã chạy

Bản ghi `web.lab.test.` chỉ là bí danh phục vụ học tập. Nó không cài web server, mở cổng HTTP hay tạo chứng chỉ TLS trên `node1`.

Tương tự, `dig @192.168.77.10 ...` thành công chỉ chứng minh đường truy vấn trực tiếp hoạt động. Lệnh ứng dụng có thể vẫn dùng resolver khác:

```bash
resolvectl status
getent ahostsv4 node1.lab.test
```

`getent` đi qua cơ chế phân giải tên hệ thống, có thể chịu ảnh hưởng của `/etc/hosts` và NSS. Bài không yêu cầu nó phải thành công khi chưa tích hợp DNS lab vào client. Không ghi đè `/etc/resolv.conf` do hệ thống quản lý chỉ để che sự khác biệt này.

## 9. Quản lý một thay đổi nhỏ

Tình huống: thêm tên `monitor.lab.test.` trỏ tới máy chủ lab, không thay IP interface.

1. Sao lưu file zone thuận hiện đang chạy tốt sang một bản riêng.
2. Thêm dòng sau vào `/etc/bind/db.lab.test`:

   ```dns
   monitor IN A 192.168.77.10
   ```

3. Tăng serial của **zone thuận** từ `1` thành `2`.
4. Chạy lại kiểm tra cấu hình và zone thuận.
5. Chỉ khi kiểm tra thành công mới nạp lại:

   ```bash
   sudo rndc reload lab.test
   sudo journalctl -u named.service -b -n 30 --no-pager
   ```

6. Trên client, kiểm chứng dữ liệu và serial:

   ```bash
   dig @192.168.77.10 monitor.lab.test. A +norecurse
   dig @192.168.77.10 lab.test. SOA +norecurse
   ```

`rndc reload lab.test` giới hạn việc nạp lại ở zone này. Với thay đổi tùy chọn chung, cần kiểm tra lại toàn cấu hình và dùng thao tác nạp lại phù hợp; không mặc định khởi động lại cả daemon sau mọi lần sửa bản ghi. Xem [Ubuntu manpage: rndc](https://manpages.ubuntu.com/manpages/noble/man8/rndc.8.html).

Không cần thêm PTR thứ hai cho `192.168.77.10`: tên chuẩn `ns1.lab.test.` vẫn giữ nguyên. Nếu đổi IP thật của một máy, cần xem xét cả A, PTR và cấu hình mạng, không chỉ một dòng zone.

TTL không phải thời gian chờ để BIND đọc file mới. Server phải nạp zone mới trước; các resolver trung gian có thể vẫn giữ bản cũ đến khi cache hết hạn. Truy vấn trực tiếp authoritative server giúp tách lỗi nạp zone khỏi lỗi cache.

Nếu thay đổi sai, phục hồi nội dung cũ, đặt serial mới cao hơn phiên bản vừa công bố, kiểm tra rồi reload lại. Đừng giảm serial như một cách hoàn tác, nhất là khi sau này có secondary.

## 10. Chẩn đoán theo lớp

```text
Client có IP và route đúng?
          |
          v
named có chạy và nghe đúng IP?
          |
          v
Firewall cho phép cả UDP và TCP?
          |
          v
Zone đã nạp, tên/type đúng, dữ liệu đúng?
          |
          v
Nếu ứng dụng vẫn lỗi: resolver hệ thống và cache?
```

| Triệu chứng | Bằng chứng cần xem | Hướng xử lý trong lab |
| --- | --- | --- |
| Timeout | `ip route get`, `ss`, UFW và trạng thái adapter | Kiểm tra cùng switch, IP nguồn/đích và hai giao thức |
| Connection refused | Unit, listener, luật reject | Xác nhận daemon thực sự nghe trên IP được hỏi |
| `REFUSED` | ACL và loại truy vấn | Không mở `any` để chữa vội; đối chiếu subnet nguồn và quyền phục vụ |
| `SERVFAIL` khi hỏi zone lab | Journal, `named-checkzone`, đường dẫn file | Tìm zone chưa nạp hoặc lỗi quyền, không mặc định lỗi mạng |
| `NXDOMAIN` | Tên đầy đủ, zone đang hỏi | Kiểm tra lỗi gõ, origin và dấu chấm cuối |
| `NOERROR` nhưng ANSWER rỗng | Loại bản ghi được hỏi | Có thể tên tồn tại nhưng không có type đó |
| Thuận đúng, nghịch sai | File reverse, PTR và tên reverse zone | Sửa zone nghịch riêng, tăng serial của zone nghịch |
| UDP được, TCP lỗi | Luật firewall TCP và listener TCP | Không kết luận DNS hoàn tất sau một truy vấn UDP |
| `dig @server` đúng, ứng dụng sai | `resolvectl status`, NSS, cache ứng dụng | Tách cấu hình client khỏi dữ liệu authoritative |
| Check bằng root được, daemon không nạp | Quyền user `bind`, journal, AppArmor | Sửa đúng file/quyền hoặc dùng vị trí được cho phép; không tắt bảo vệ toàn cục |

Nhật ký nên đọc quanh thời điểm vừa sửa hoặc khởi động:

```bash
sudo journalctl -u named.service -b --since "10 minutes ago" --no-pager
sudo journalctl -k -b --since "10 minutes ago" --no-pager
```

Nhật ký kernel có thể giúp tìm thông báo AppArmor từ chối truy cập. Việc lệnh kiểm tra chạy dưới root thành công không chứng minh tiến trình dịch vụ được phép đọc file đó.

Tránh bật query logging kéo dài khi không cần: tên được hỏi cũng có thể là dữ liệu riêng tư. Đối với lab này, trạng thái unit, lỗi nạp zone và đầu ra `dig` thường đã đủ để khoanh vùng.

## 11. Dừng và hoàn tác an toàn

Với lab dùng IP tạm thời, không giữ service tự khởi động sau reboot khi IP có thể không còn tồn tại:

```bash
sudo systemctl disable --now named.service
```

Nếu muốn giữ lab lâu dài, trước hết phải có IP tĩnh bền vững, rồi mới quyết định tự khởi động và kiểm tra lại sau reboot. `enable` không tự chứng minh dịch vụ phục vụ đúng.

Để trả cấu hình về trước bài thực hành:

1. Dừng `named.service`.
2. Khôi phục `named.conf.options` và `named.conf.local` từ bản sao đầu bài.
3. Sau khi bỏ khai báo zone, có thể giữ hai file zone riêng để học tiếp hoặc xóa **đúng hai file do bài này tạo**. Không xóa cả `/etc/bind`.
4. Xóa đúng các luật UFW đã thêm, không `ufw reset`:

   ```bash
   LAB_IF=enp0s8
   sudo ufw delete allow in on "$LAB_IF" proto udp from 192.168.77.0/24 to 192.168.77.10 port 53
   sudo ufw delete allow in on "$LAB_IF" proto tcp from 192.168.77.0/24 to 192.168.77.10 port 53
   ```

5. Nếu đã thêm IP bằng `ip address add`, chỉ xóa đúng địa chỉ đã thêm trên từng máy, hoặc khôi phục snapshot. Không dùng `ip address flush` lên interface đang dùng.
6. Đọc lại listener và trạng thái unit. Trước khi nối lại NAT/LAN, bảo đảm dịch vụ thử nghiệm đã dừng hoặc vẫn được ràng buộc đúng phạm vi.

Bản sao cấu hình không bao gồm trạng thái enable/disable. Nếu cần phục hồi máy theo trạng thái ban đầu, đối chiếu ghi chép ở bước cài gói thay vì tự bật lại dịch vụ.

## 12. Bài tập tự thực hành và tiêu chí hoàn thành

### Đề bài

Không mở rộng ra ngoài mạng lab:

1. Hoàn thành hai zone ban đầu và ghi lại bằng chứng A, CNAME, PTR, SOA.
2. Chứng minh truy vấn A hoạt động qua TCP.
3. Giải thích vì sao truy vấn AAAA của `node1` khác truy vấn tên `missing`.
4. Thêm bản ghi `monitor`, công bố serial mới và kiểm chứng từ client.
5. Ghi lại một lỗi gõ tên do bạn tự tạo khi truy vấn, rồi giải thích vì sao không cần sửa firewall.
6. Dừng dịch vụ và xác minh listener của `named` đã biến mất.

### Tự đối chiếu

- A của `node1` là `192.168.77.20`; PTR của IP đó là `node1.lab.test.`.
- `web` là bí danh, không phải địa chỉ IP và không chứng minh có HTTP.
- Zone thuận sau thay đổi có serial `2`; zone nghịch không thay đổi vẫn có serial `1`.
- Tên không tồn tại trả `NXDOMAIN`; thiếu một loại bản ghi tại tên đang tồn tại có thể trả `NOERROR` với ANSWER rỗng.
- Service chạy, zone nạp, listener đúng và client nhận dữ liệu đúng là các bằng chứng khác nhau.
- Lab chỉ đạt yêu cầu khi kết quả đúng **và** dịch vụ không bị mở ra ngoài phạm vi được phép.

**Quy trình cần nhớ:** xác định phạm vi → sao lưu → sửa → kiểm tra → nạp lại → hỏi từ client → đọc bằng chứng → hoàn tác có kiểm soát.
