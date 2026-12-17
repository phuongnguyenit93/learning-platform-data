# Quản lý quy tắc cho IPv6 và kiểm tra tính nhất quán

## 1. Tính nhất quán là cùng ý định truy cập

Một dịch vụ có thể được bảo vệ đúng trên IPv4 nhưng mở rộng ngoài ý định trên IPv6. Người dùng truy cập bằng hostname thường không biết kết nối cuối dùng họ địa chỉ nào; việc “trang web vẫn chạy” không chứng minh cả hai đường đều an toàn và hoạt động đúng.

Quản lý nhất quán nghĩa là mỗi đường đang được triển khai có kết quả khớp policy đã định. Không phải số dòng IPv4 phải bằng số dòng IPv6.

Ví dụ ý định của một host Ubuntu:

| Dịch vụ | IPv4 | IPv6 |
| --- | --- | --- |
| SSH quản trị | Chỉ từ nguồn quản trị được cấp | Chỉ từ nguồn quản trị được cấp |
| Web nội bộ | Chỉ từ client C | Chỉ từ client C |
| Dịch vụ không công bố | Không nhận kết nối mới từ ngoài | Không nhận kết nối mới từ ngoài |
| Điều khiển mạng | Theo nhu cầu IPv4 của host | Giữ chức năng ICMPv6 cần thiết theo vai trò host |

Hai cột cùng ý định có thể dùng địa chỉ nguồn, prefix và rule điều khiển khác nhau. Một địa chỉ IPv4 `192.0.2.10` không tự có địa chỉ IPv6 tương đương để firewall suy ra.

### 1.1. Ba lớp phải khớp

~~~text
Ý định: ai được gọi dịch vụ nào?
                 |
                 v
Nguồn policy: UFW, framework và cấu hình được quản lý
                 |
                 v
Runtime: rule đã nạp, địa chỉ, route và listener
                 |
                 v
Kết quả: transport mới từ đúng nguồn IPv4/IPv6
~~~

Chỉ đọc một dòng `ALLOW (v6)` là chưa đủ. Có thể dịch vụ không nghe IPv6, source client khác whitelist, route không có hoặc firewall ngoài máy chặn. Ngược lại, chỉ thử IPv4 có thể bỏ sót một IPv6 listener đang được mở cho mọi nguồn.

### 1.2. Phạm vi của bài

Bài dùng UFW trên Ubuntu để quản lý firewall cho chính host. Không cấu hình router, NAT64, VPN gateway hay container networking. Các ví dụ là lệnh thực hành để người học chạy trong VM của mình; không phải báo cáo máy của bạn đã thực thi.

UFW có giao diện rule và một framework với nguồn IPv4/IPv6 riêng. Khi cần hiểu toàn bộ luồng, đọc cả framework thay vì coi bảng user rule là mọi thứ. Nguồn và thứ tự các file được mô tả trong [ufw-framework(8)](https://manpages.debian.org/bookworm/ufw/ufw-framework.8.en.html).

## 2. Địa chỉ và phạm vi IPv6 ảnh hưởng trực tiếp tới rule

### 2.1. Những dạng cần nhận ra

| Dạng | Ý nghĩa khi quản lý host |
| --- | --- |
| `::1` | Loopback IPv6 của chính host |
| `::` trong bind | Địa chỉ không xác định/wildcard của IPv6; xem ngữ cảnh socket |
| `::/0` trong nguồn rule | Toàn bộ không gian nguồn IPv6 |
| `fe80::/10` | Link-local, cần ngữ cảnh link/interface |
| `fc00::/7` | Không gian unique local; không có nghĩa mọi máy trong đó đều được tin |
| `2001:db8::/32` | Prefix dành cho tài liệu, dùng minh họa trong bài |
| `/128` | Một địa chỉ IPv6 cụ thể |
| `/64` | Cả một prefix mạng, rộng hơn nhiều so với một địa chỉ |

Không dùng “IPv6 riêng” như một bằng chứng an toàn. Một nguồn ULA hoặc link-local vẫn phải được đánh giá theo topology và quyền. Cũng không suy rằng không có NAT thì mọi cổng đều được mở: route và firewall mới quyết định khả năng tiếp cận.

### 2.2. Một host có thể có nhiều địa chỉ

Host/client có thể có địa chỉ link-local, địa chỉ ổn định, địa chỉ tạm thời, nhiều prefix hoặc nhiều interface. Một rule cho một `/128` sẽ không tự đi theo một địa chỉ tạm thời mới.

Với quản trị, chọn nguồn được quản lý ổn định như VPN/bastion hoặc địa chỉ/prefix có chủ đích. Nếu cấp cả prefix, ghi rõ tập người/máy trong đó được quyền tới dịch vụ. Không đổi một `/128` thành `/64` chỉ để làm lỗi đăng nhập biến mất mà chưa xét phạm vi tăng lên.

Khi provider renumber prefix hoặc client đổi mạng, update rule theo quy trình. Một rule vẫn tồn tại nhưng chỉ trỏ prefix cũ có thể vừa làm mất đường tốt, vừa để lại nguồn không còn thuộc đơn vị quản lý.

### 2.3. Link-local không thay đường quản trị toàn mạng

Địa chỉ link-local chỉ có ý nghĩa trên link tương ứng. Khi công cụ cần chọn interface, dạng như `fe80::1234%ens18` mang thêm zone/interface của host đang chạy lệnh. Interface name ở client có thể khác server.

Không dùng một địa chỉ link-local không kèm ngữ cảnh làm bằng chứng có route IPv6 tới mạng khác. Lab chính dùng địa chỉ tĩnh trên một prefix được route/đấu nối rõ ràng, để phép thử không lẫn lỗi scope.

### 2.4. Listener IPv6 có thể liên quan IPv4

Một socket IPv6 có thể nhận IPv4-mapped connection tùy lựa chọn ứng dụng và `IPV6_V6ONLY`. Vì vậy nhìn thấy `[::]:8080` không đủ kết luận ứng dụng chỉ nhận IPv6 hoặc chắc chắn nhận cả hai.

Xác minh bằng `ss -4`/`ss -6` và request thật qua từng họ địa chỉ. Cơ chế API, loopback, scope ID và IPv4-mapped được Linux mô tả tại [ipv6(7)](https://man7.org/linux/man-pages/man7/ipv6.7.html). Phép thử mạng vẫn cần thiết dù bạn đã biết giá trị sysctl mặc định của máy.

## 3. Ca lab: phát hiện một rule IPv6 rộng hơn mục tiêu

### 3.1. Hạ tầng đã chuẩn bị

| Thành phần | IPv4 | IPv6 |
| --- | --- | --- |
| Server S, Ubuntu | `192.0.2.20` | `2001:db8:100::20` |
| Client được cấp C | `192.0.2.10` | `2001:db8:100::10` |
| Client đối chứng U | `192.0.2.30` | `2001:db8:100::30` |

Các IP là dữ kiện tài liệu. Chỉ dùng sau khi thay thành mạng VM lab thật; không gửi thử tới prefix tài liệu trên Internet.

Các giả định bắt buộc:

- C, U và S có kết nối IPv4/IPv6 đã cấu hình đúng, source dùng trong lab là địa chỉ tĩnh nêu trên.
- Có console độc lập đã thử; user `labadmin` SSH và sudo được.
- SSH TCP 22 đã được cấp đúng nguồn quản trị cho cả hai họ và không nằm trong change set.
- HTTP demo trên S, TCP 8080, thật sự nhận cả IPv4 và IPv6, trả marker `DUAL-LAB`.
- UFW active, `IPV6=yes`, incoming default deny và outgoing default allow; framework chuẩn chưa tùy chỉnh.
- Không có Docker/Kubernetes, NAT, VPN gateway hoặc firewall manager khác chen vào luồng.
- Firewall/router ngoài máy cho phép các đường thử của lab, không có yếu tố ngoài S gây từ chối đối chứng.

Policy web hiện có, được người quản trị lab cung cấp:

~~~text
IPv4: cho C4 -> S4 TCP 8080
IPv6: cho mọi nguồn IPv6 -> mọi địa chỉ local TCP 8080
~~~

Rule rộng IPv6 được tạo trước đó theo đặc tả:

~~~bash
sudo ufw allow in proto tcp \
    from ::/0 to any port 8080 \
    comment 'lab-legacy-v6-web'
~~~

Đây là mô tả baseline đang có, không phải lệnh cần thêm để bắt đầu. Đừng tạo một cổng mở rộng trên máy thật chỉ để mô phỏng lỗi. Nếu không có baseline này, có thể phân tích tình huống hoặc dùng VM được chuẩn bị riêng.

### 3.2. Mục tiêu và kết quả mong đợi

| Request mới | Trước sửa | Sau sửa |
| --- | --- | --- |
| C4 -> S4:8080 | Được cấp | Được cấp |
| C6 -> S6:8080 | Được cấp nhờ rule rộng | Được cấp bằng rule hẹp |
| U4 -> S4:8080 | Bị chặn | Bị chặn |
| U6 -> S6:8080 | Được cấp ngoài ý định | Bị chặn |

Kết quả mong đợi là dự đoán từ dữ kiện, không phải kết quả đã thực hiện. Mỗi lần phải ghi source, destination, họ địa chỉ, thời gian, mã thoát và marker/log thực nhận.

SSH và điều khiển mạng cần giữ hoạt động trong cả lượt. Bài chỉ sửa web IPv6; không đổi địa chỉ, route, DNS, port SSH hoặc kernel IPv6 setting cùng lúc.

## 4. Kiểm kê trước khi viết rule

### 4.1. Địa chỉ, route và source được chọn

Trên S và các client liên quan:

~~~bash
ip -6 address show
ip -6 route show
ip -6 rule show
~~~

Trên C, kiểm tra tuyến tới S:

~~~bash
ip -6 route get 2001:db8:100::20
~~~

Trên S, kiểm tra đường trả lời tới C/U:

~~~bash
ip -6 route get 2001:db8:100::10
ip -6 route get 2001:db8:100::30
~~~

Đọc source, interface và gateway mà kernel lựa chọn. Một địa chỉ xuất hiện trên interface chưa chứng minh có route trả lời. Cũng kiểm tra trạng thái địa chỉ: `tentative` hoặc `dadfailed` chưa phải một địa chỉ bình thường đã sẵn để dùng.

Không “sửa firewall” trước khi xác nhận request dùng source nào. Trong máy nhiều địa chỉ, mặc định source selection có thể khác `/128` bạn đã whitelist.

### 4.2. UFW và nguồn cấu hình

Trên S:

~~~bash
ufw version
sudo ufw status verbose
sudo ufw status numbered
sudo ufw show added
sudo ufw show raw
sudo cat /etc/default/ufw
~~~

Đọc `IPV6=yes` cùng trạng thái active. Có rule source IPv4 không tự sinh một rule source IPv6 tương đương. Rule không giới hạn họ địa chỉ như `allow 8080/tcp` có thể được UFW triển khai cho cả hai khi IPv6 được quản lý, còn `from ::/0` là nhánh IPv6.

Báo cáo `status` tập trung vào rule do giao diện UFW quản lý; không thay thế việc đọc before6/after6 hoặc các nguồn ngoài framework khi máy có tùy chỉnh. `show added` cũng không phải lời cam kết rằng request thật đã đi qua.

### 4.3. Không nhầm IPV6 của UFW với bật/tắt kernel

`IPV6=yes` là lựa chọn để UFW quản lý rule IPv6 theo framework. Nó không tự cấp địa chỉ, route hoặc cấu hình ứng dụng nghe IPv6.

`IPV6=no` cũng không phải cách tắt IPv6 toàn hệ điều hành. Theo framework UFW, lựa chọn này có hành vi chặn IPv6 ngoài loopback khi áp dụng, nên có thể làm mất truy cập, và không được dùng như một biện pháp “đồng bộ rule” tùy tiện.

Nếu môi trường đang `IPV6=no` nhưng cần cung cấp dịch vụ IPv6, đó là một migration riêng: chuẩn bị console, backup, rule quản trị/dịch vụ, đọc framework đúng bản cài, sửa nguồn rồi reload và kiểm chứng. Không đổi ngay trong ca lab đang giả định `yes`. Đặc tính của tùy chọn được nêu trong phần IPv6 của [ufw(8)](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html#NOTES).

### 4.4. Kiểm tra listener riêng từng họ

Trên S:

~~~bash
sudo ss -4 -ltnp 'sport = :8080'
sudo ss -6 -ltnp 'sport = :8080'
sudo ss -4 -ltnp 'sport = :22'
sudo ss -6 -ltnp 'sport = :22'
~~~

`ss` cho biết socket/listener, không cho biết toàn bộ đường firewall. Tùy cách ứng dụng tạo dual-stack socket, cách biểu diễn có thể khác; kết hợp request thật trước khi kết luận. Các bộ lọc họ địa chỉ và listener được mô tả tại [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html).

Nếu ứng dụng chỉ bind `::1` thì mở UFW không biến nó thành public listener trên S6. Nếu không có socket phù hợp, sửa đúng ứng dụng theo phạm vi được phép; không dùng allow rộng để chữa một listener không tồn tại.

### 4.5. Sao lưu và ownership của lượt thay đổi

Trên VM lab, tạo thư mục riêng chưa tồn tại:

~~~bash
sudo test ! -e /root/ufw-ipv6-lab
sudo install -d -m 0700 /root/ufw-ipv6-lab
sudo cp -a -- /etc/ufw /root/ufw-ipv6-lab/etc-ufw.before
sudo cp -a -- /etc/default/ufw /root/ufw-ipv6-lab/default-ufw.before
~~~

Ghi rule web cũ/hẹp, thứ tự, trạng thái trước và cách phục hồi. Không để người/công cụ khác sửa cùng policy giữa lần kiểm tra cuối và áp dụng. Nếu source được automation quản lý, sửa source chuẩn và dùng workflow rollback của owner.

Bản copy chỉ hữu ích khi đúng nguồn và phục hồi được; không có nghĩa có thể chép mù toàn bộ thư mục lên runtime đang được manager khác điều khiển.


## 5. Thu hẹp rule web IPv6 theo thứ tự có đường lui

### 5.1. Ghi baseline từ cả C và U

Trên C, mỗi lệnh là một lần gọi riêng:

~~~bash
curl -4 --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://192.0.2.20:8080/

curl -6 -g --noproxy '*' --connect-timeout 3 --max-time 10 \
    'http://[2001:db8:100::20]:8080/'
~~~

Trên U, chạy cùng hai lệnh với source của U. Theo dữ kiện lab, U4 bị chặn còn U6 đạt marker. Đọc kết quả thực trước khi thay đổi; nếu không khớp, tìm nguyên nhân thay vì tiếp tục theo một baseline không tồn tại.

Dấu ngoặc vuông bao địa chỉ IPv6 trong URL để phân biệt dấu hai chấm của địa chỉ với dấu phân cách port. Trong đối số `from`/`to` của UFW ở bài này, dùng địa chỉ IPv6 thuần, không chép nguyên phần URL.

Curl đang bỏ proxy để request đi trực tiếp tới S. Với ứng dụng thật cần proxy, đó là một đường khác phải được xét riêng. Các lựa chọn họ địa chỉ và URL được mô tả tại [curl manual](https://curl.se/docs/manpage.html).

### 5.2. Thêm quyền hẹp trước khi bỏ quyền rộng

Trên S, xem trước:

~~~bash
sudo ufw --dry-run allow in proto tcp \
    from 2001:db8:100::10/128 to 2001:db8:100::20 port 8080 \
    comment 'lab-web-admin-v6'
~~~

Đối chiếu đúng client, server, protocol và destination port. Khi khớp:

~~~bash
sudo ufw allow in proto tcp \
    from 2001:db8:100::10/128 to 2001:db8:100::20 port 8080 \
    comment 'lab-web-admin-v6'

sudo ufw status numbered
sudo ufw show added
~~~

Rule chỉ cấp một nguồn tới một địa chỉ local và một TCP port. Nó không xác thực user ứng dụng; HTTP/API/database vẫn cần cơ chế quyền phù hợp.

Nếu host có nhiều địa chỉ IPv6 dùng để công bố cùng dịch vụ, quyết định có cấp từng địa chỉ hay một phạm vi đích khác. Không thêm `to any` theo thói quen khi ý định chỉ một endpoint.

Thử lại C6. Khi rule rộng còn tồn tại, C6 thành công chỉ chứng minh đường vẫn dùng được; chưa chứng minh rule hẹp hoạt động độc lập. Điều này cần bước tiếp theo.

### 5.3. Bỏ đúng exception rộng của baseline

Khi console, phiên quản trị và cách phục hồi đã sẵn, bỏ chính rule được cung cấp ở lab:

~~~bash
sudo ufw delete allow in proto tcp \
    from ::/0 to any port 8080 \
    comment 'lab-legacy-v6-web'
~~~

Không xóa theo một số đã chép từ nhiều thao tác trước. Nếu dùng số, đọc `status numbered` ngay trước mỗi lần xóa vì các số dịch chuyển; kiểm tra họ địa chỉ và nguồn của đúng dòng đó.

CLI thay đổi rule trên UFW active có tác động theo cơ chế của UFW; không cần thêm reload như một bước bắt buộc sau mọi lần add/delete. Nếu sửa trực tiếp framework file, cách áp dụng khác và cần reload có kế hoạch. Ca này chỉ dùng CLI.

### 5.4. Lặp ma trận sau thay đổi

Thử lại bốn request ở mục 3.2 bằng kết nối mới:

- C4 vẫn đạt: sửa IPv6 không được làm hỏng đường IPv4 hợp lệ.
- C6 đạt bằng phạm vi đã cấp.
- U4 tiếp tục bị chặn.
- U6 không còn được tạo kết nối web mới.

Đọc lại `ufw status verbose`, `status numbered`, listener và log theo thời điểm. Không chỉ đánh dấu đạt vì một dòng rộng đã biến mất; có thể còn một allow khác ở before6, một rule chung hoặc policy rộng.

Một HTTP client giữ connection từ trước có thể tiếp tục gửi request trên transport cũ. Dùng các lần gọi curl riêng và không có master/proxy dùng chung để thử kết nối mới. Không flush conntrack toàn máy chỉ để làm phép thử; thao tác đó có thể cắt các công việc khác.

### 5.5. Kiểm tra SSH dự phòng bằng từng họ

Từ C:

~~~bash
ssh -4 -o ControlMaster=no -o ControlPath=none \
    -o ConnectTimeout=10 -p 22 labadmin@192.0.2.20

ssh -6 -o ControlMaster=no -o ControlPath=none \
    -o ConnectTimeout=10 -p 22 -l labadmin 2001:db8:100::20
~~~

Giữ key, bastion/MFA và host key checking của môi trường. Kết nối tới IP có thể dùng entry known_hosts khác kết nối bằng alias; xác minh danh tính đúng, không xóa entry hoặc dùng `StrictHostKeyChecking=no` để làm bài thử qua.

Sau đăng nhập, xem `SSH_CONNECTION` để biết peer/server thực dùng. `-6` trên một lệnh đi qua ProxyJump cần được diễn giải cùng từng hop; ca lab chính là kết nối trực tiếp để tránh nhầm family của hop đầu với hop cuối.

Không đóng phiên cũ/console cho đến khi kết quả mới, source và quyền sudo cần thiết đều được xác nhận.

## 6. Rule chung và thao tác xóa có thể gây lệch giữa hai họ

### 6.1. Rule không chỉ định địa chỉ có thể áp dụng dual stack

Ví dụ phân tích độc lập:

~~~bash
sudo ufw allow 8443/tcp comment 'example-public-tls'
~~~

Khi IPv6 được quản lý, rule này có thể cho cả IPv4 và IPv6 từ mọi nguồn tới TCP 8443. Nó phù hợp nếu mục tiêu thật là public cho cả hai, nhưng không đại diện một whitelist quản trị.

Đừng chạy vào lab chính chỉ để làm bảng rule cân nhau. Tính nhất quán dựa trên ý định và endpoint thật. Một dịch vụ chủ đích IPv4-only phải được ghi rõ cùng lý do và kiểm chứng không có đường IPv6 ngoài ý định, thay vì tạo một rule IPv6 không cần.

### 6.2. Xóa số một dòng không đồng nghĩa xóa cả cặp

Ví dụ generic rule trên tạo hai dòng logic tương ứng. Nếu xóa theo số của một dòng, có thể chỉ xóa IPv4 hoặc chỉ IPv6. Sau đó dịch vụ có thể đóng trên một họ và vẫn mở trên họ còn lại.

Khi cần xóa exception generic đã thêm, đối chiếu đúng đặc tả gốc và dùng dạng tương ứng:

~~~bash
sudo ufw delete allow 8443/tcp comment 'example-public-tls'
~~~

Đây là ví dụ độc lập, không phải lệnh dọn rule của lab 8080. Sau mỗi thay đổi vẫn đọc lại cả hai họ; rule comment giúp người quản trị hiểu ownership nhưng không tự thay sự đối chiếu nội dung.

### 6.3. Không dùng “IPv6 protocol 41” để chỉ mọi IPv6 native

Trong một số cú pháp firewall, IP protocol 41 biểu diễn IPv6 encapsulated trong IPv4. Đó không phải tên thay cho TCP/UDP/ICMPv6 trên IPv6 native.

Để cấp web native IPv6 trong bài, dùng IPv6 source/destination và `proto tcp`. Để cấp DNS client, xét UDP/TCP tới resolver IPv6 thật. Không thêm một allow protocol 41 rồi cho rằng đã mở dịch vụ IPv6 cần thiết.

### 6.4. Egress cũng cần được rà soát

Nếu host dùng default outgoing deny, phải đánh giá đường ra IPv6 như một phần riêng:

| Chức năng | Câu hỏi cần trả lời |
| --- | --- |
| DNS | Resolver upstream là IPv4, IPv6 hay cả hai? Stub loopback không nói hết đường ra |
| API/registry/mirror | Tên có A/AAAA nào, redirect đi đâu, địa chỉ thay đổi thế nào? |
| Đồng bộ thời gian | Client đang gọi nguồn nào và qua họ địa chỉ nào? |
| Agent/backup | Có endpoint IPv6 hoặc fallback khác chưa được ghi? |
| Reply/ICMPv6 | Framework và state rules đang giữ chức năng nào? |

Không suy rằng deny outgoing IPv4 đồng nghĩa mọi đường IPv6 đã bị kiểm soát. Ngược lại, rule allow egress quá rộng ở IPv6 có thể tạo đường ngoài ý định dù IPv4 whitelist rất hẹp.

Ca lab giữ outgoing allow để chỉ kiểm chứng việc thu hẹp web inbound. Nhánh egress phải có change set, dependency và đối chứng riêng trước khi áp dụng.

## 7. Giữ ICMPv6 cần thiết, không mở mọi thứ để “sửa IPv6”

### 7.1. ICMPv6 có vai trò điều khiển mạng

ICMPv6 không chỉ là ping. Một số chức năng liên quan:

| Chức năng | Khi bị chặn sai |
| --- | --- |
| Neighbor Solicitation/Advertisement | Không tìm/duy trì neighbor ở link, DAD có thể bị ảnh hưởng |
| Router Solicitation/Advertisement khi host dùng | Mất hoặc không cập nhật router/prefix theo thiết kế |
| Packet Too Big | Kết nối nhỏ có thể được nhưng truyền dữ liệu lớn bị kẹt |
| Destination Unreachable/Time Exceeded/Parameter Problem | Mất phản hồi lỗi cần cho vận hành/chẩn đoán |
| Echo | Kiểm tra reachability, chịu policy riêng của môi trường |

Neighbor Discovery được chuẩn hóa trong [RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html). Cách lọc phải phù hợp vai trò host/router, link và điều kiện gói; không phải chỉ cho mọi ICMPv6 từ mọi nguồn là đủ an toàn.

Một host static vẫn cần neighbor discovery trên link Ethernet; có địa chỉ tĩnh không loại mọi phụ thuộc ICMPv6. Nếu host dùng RA/SLAAC hoặc DHCPv6, ghi rõ cơ chế và yêu cầu của link thay vì suy từ địa chỉ đang có rằng chúng sẽ tồn tại sau mọi lần đổi rule/boot.

### 7.2. Packet Too Big và ca “ping được nhưng ứng dụng treo”

IPv6 Path MTU Discovery dùng thông báo Packet Too Big khi một link trên đường không chuyển được packet kích thước đang dùng. Nếu thông báo cần thiết bị drop, handshake hoặc request nhỏ vẫn có thể thành công trong khi tải lớn không hoàn tất.

Điều đó được giải thích trong [RFC 8201](https://www.rfc-editor.org/rfc/rfc8201.html). Một phép thử ping nhỏ và một HTTP marker vài byte không kiểm chứng mọi tình huống MTU.

Nếu lab có đường MTU hạn chế được dựng riêng, thử tải dữ liệu có kích thước phù hợp và quan sát packet/log. Không đổi MTU hoặc chặn ICMPv6 trên đường quản trị thật để tạo lỗi cho vui. Nếu không có đường như vậy, ghi PMTU chưa được kiểm thử thực tế.

### 7.3. Rà framework trước khi thêm rule thủ công

UFW chuẩn đã có một số xử lý hạ tầng ở before6 rules. Default incoming deny vẫn có thể cho traffic điều khiển cần thiết đi qua. Nếu ping còn trả lời, đó không tự là lỗi default deny.

Khi nghi framework bị thay, so sánh nguồn với baseline/gói đúng phiên bản và policy mạng; không xóa mọi dòng ICMPv6 hoặc thêm allow toàn bộ để đạt một kết quả đơn lẻ. `status` không thể hiện đầy đủ các rule đó.

[RFC 4890](https://www.rfc-editor.org/rfc/rfc4890.html) phân tích lọc ICMPv6 theo vai trò và loại message. Dùng nó làm cơ sở thiết kế cùng bản cài thực, không chép nguyên một script cũ lên mọi Ubuntu mới.

## 8. Chứng minh tính nhất quán ngoài bảng rule

### 8.1. Hostname có thể che một họ địa chỉ bị lỗi

Một tên dịch vụ có cả A và AAAA. Client có thể thử nhiều địa chỉ/họ và dùng đường hoàn thành sớm. Vì thế một browser mở trang bình thường có thể đang dùng IPv4 khi IPv6 lỗi.

Cơ chế thử nhiều đường như Happy Eyeballs được mô tả trong [RFC 8305](https://www.rfc-editor.org/rfc/rfc8305.html). Khi audit firewall, thử riêng từng họ để không nhầm sự phục hồi trải nghiệm người dùng với sức khỏe của từng đường.

Sau khi phép thử IP literal đạt, nếu DNS lab có tên `web.lab.example.test`, thử:

~~~bash
curl -4 --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://web.lab.example.test:8080/

curl -6 --noproxy '*' --connect-timeout 3 --max-time 10 \
    http://web.lab.example.test:8080/
~~~

Chỉ dùng khi A/AAAA đã được chuẩn bị đúng. Một tên không có AAAA mà `curl -6` lỗi resolve chưa chứng minh IPv6 firewall chặn.

### 8.2. TLS cần tên dịch vụ đúng

Lab dùng HTTP marker, không có dữ liệu thật. Với HTTPS production, URL IP literal có thể không khớp chứng thư. Giữ tên TLS đúng và dùng công cụ ánh xạ địa chỉ có kiểm soát, chẳng hạn `curl --resolve` nếu cần ép endpoint khi kiểm thử.

Không thêm `-k` hoặc bỏ xác minh TLS chỉ để chuyển một ca từ FAIL sang PASS. Firewall cho TCP qua không thay danh tính/chứng thư hay quyền ứng dụng.

### 8.3. Log và đối chứng phải có ngữ cảnh

Trên S, theo thời điểm phép thử:

~~~bash
sudo journalctl -k -b --since "10 minutes ago" --no-pager
sudo ufw show raw
~~~

Tìm đúng source U6, destination S6, protocol và port 8080. Log rate limit hoặc cấu hình thu thập có thể làm không có dòng tương ứng; vắng log block chưa phải bằng chứng allow.

Một ca bị chặn đáng tin cần:

1. Endpoint/listener đã được chứng minh hoạt động.
2. Client U có địa chỉ/route tốt và từng truy cập được IPv6 ở baseline.
3. Request mới thật sự tới đúng họ/đích, không qua proxy.
4. Ruleset và bằng chứng runtime khớp thời điểm thử.
5. Client C cùng dịch vụ vẫn đạt, loại bớt khả năng ứng dụng bị tắt hoàn toàn.

Nếu còn nghi ngờ, dùng packet capture có phạm vi hẹp trong lab theo quyền quản trị. Không thu toàn bộ payload chứa dữ liệu thật hoặc chia sẻ log/key/token không cần thiết.

### 8.4. Một bảng audit đủ để bàn giao

| Hàng kiểm tra | Nguồn | Đích | Kết quả dự kiến | Bằng chứng thật |
| --- | --- | --- | --- | --- |
| Web được cấp v4 | C4 | S4:8080/TCP | Đạt | Thời gian, marker, exit code |
| Web được cấp v6 | C6 | S6:8080/TCP | Đạt | Thời gian, marker, source/route |
| Web bị cấm v4 | U4 | S4:8080/TCP | Chặn | Baseline, request mới, log/counter |
| Web bị cấm v6 | U6 | S6:8080/TCP | Chặn | Baseline, request mới, log/counter |
| SSH quản trị v4 | C4 | S4:22/TCP | Đạt | Transport mới và quyền |
| SSH quản trị v6 | C6 | S6:22/TCP | Đạt | Transport mới và quyền |
| Điều khiển mạng | Theo topology | Link/path liên quan | Đúng thiết kế | Neighbor/route, ca đã thử |
| DNS tên dịch vụ | Resolver thật | A/AAAA dự kiến | Đúng endpoint | Kết quả riêng từng họ |

Không điền sẵn “đạt” vào cột bằng chứng. Hàng chưa có hạ tầng thử phải ghi chưa kiểm chứng, không suy từ một dòng rule.


## 9. Chẩn đoán khi hai họ địa chỉ cho kết quả khác nhau

### 9.1. Đi từ địa chỉ tới ứng dụng

Một thứ tự hữu ích:

~~~text
Địa chỉ hợp lệ và scope đúng?
            |
            v
Route/source/neighbor đúng?
            |
            v
Listener nhận đúng họ địa chỉ?
            |
            v
Firewall host và lớp ngoài khớp ý định?
            |
            v
Transport mới đến được?
            |
            v
TLS/user/token và nội dung ứng dụng đúng?
~~~

Không sửa nhiều lớp cùng lúc. Nếu vừa thêm allow, đổi DNS, restart ứng dụng và đổi source client, sẽ khó biết điều gì làm kết quả thay đổi.

### 9.2. Bảng phân biệt triệu chứng

| Triệu chứng | Điều cần phân biệt | Kiểm tra ưu tiên |
| --- | --- | --- |
| IPv4 web đạt, IPv6 refused | Không có IPv6 listener hoặc có reject | `ss -6`, bind app và log |
| IPv6 timeout, không có route | Lỗi hạ tầng trước firewall ứng dụng | `ip -6 route get`, gateway và đường trả lời |
| C6 bị chặn dù whitelist /128 | Source thực có thể là địa chỉ khác | Source selection, `SSH_CONNECTION`/log và địa chỉ tạm thời |
| U6 vẫn vào sau xóa rule rộng | Rule chung/khác còn, connection cũ hoặc proxy | Request mới, `show added/raw`, before6 và đường request |
| Ping6 đạt nhưng web lỗi | ICMP và TCP có policy/listener khác nhau | Test đúng TCP 8080, không suy từ echo |
| HTTP nhỏ đạt, tải lớn treo | Có thể liên quan PMTU hoặc tầng ứng dụng | Packet Too Big, path MTU, log app và ca đối chứng |
| Hostname bình thường nhưng `-6` lỗi | Fallback IPv4 có thể che lỗi hoặc AAAA thiếu/sai | DNS A/AAAA và IP literal riêng |
| SSH6 mới lỗi, phiên SSH4 còn | Hai họ có rule/route khác, phiên cũ không phải chứng cứ mới | Console, source v6 và transport mới |
| Rule v6 hiện trong status nhưng inactive | Source cấu hình chưa phải firewall active | `ufw status verbose` và runtime |
| Xóa một số nhưng port vẫn mở v6 | Có thể chỉ xóa dòng v4 | Đọc cả hai họ, đặc tả gốc và request mới |
| `IPV6=yes` nhưng không có địa chỉ global/ULA dùng được | UFW không cấu hình địa chỉ | Netplan/network manager, RA/DHCPv6/static theo thiết kế |
| Link-local chỉ lỗi trên một interface | Scope/zone khác, neighbor hoặc policy link | Interface đúng và ngữ cảnh source/đích |
| Client6 thấy HTTP 401/403 | TCP đã tới ứng dụng nhưng quyền ứng dụng từ chối | Authentication/authorization của dịch vụ |
| Host U không có IPv6 route mà ca từ chối báo PASS | Phép thử âm chưa đi tới firewall | Chuẩn bị client đối chứng thật hoặc ghi chưa kiểm chứng |

Một kết quả thất bại không tự là bằng chứng bảo mật đúng. Đường thử phải có khả năng hoạt động trước khi dùng nó làm đối chứng.

### 9.3. Source IPv6 động và quyền quản trị

Nếu C dùng địa chỉ tạm thời, request sau có thể ra từ một source mới. Có ba lựa chọn cần đánh giá theo môi trường:

- Chọn một đường quản trị ổn định được quản lý như VPN/bastion.
- Cấp một địa chỉ ổn định và quản lý vòng đời của nó.
- Cấp một prefix phù hợp với tập chủ thể thật sự được quyền.

Không giải quyết bằng cách mở `::/0` rồi bỏ quên. Việc đổi prefix có thể yêu cầu cập nhật rule, cloud ACL, SSH key option `from=` hoặc policy ứng dụng cùng lúc; lập manifest trước khi thực hiện.

Trong lab, source cố định được giả định để kiểm chứng `/128`. Nếu source thực khác, không tiếp tục gán lỗi cho UFW chỉ vì bạn thấy một địa chỉ đúng trong danh sách interface.

### 9.4. Firewall ngoài máy và mô hình forwarding

Cloud firewall có thể dùng rule IPv4/IPv6 tách biệt. Router, VPN, load balancer hoặc ACL cũng có thể chỉ chuyển một họ. Một allow local không sửa được một drop trước host.

Nếu dịch vụ nằm trong container hoặc traffic được route, cần xét forward path và owner tương ứng. Không đánh đồng một rule `allow in` cho host với policy cho mọi container phía sau. Ca lab loại các mô hình này để kết quả thuộc phạm vi đã biết.

## 10. Hoàn tác và chốt trạng thái nguồn/runtime

### 10.1. Giữ SSH, sửa đúng web rule

Change set của lab không đổi rule SSH. Nếu web C6 lỗi sau khi bỏ rule rộng, dùng console hoặc phiên quản trị còn hoạt động để xem source thật, listener và rule hẹp trước.

Nếu sửa một lỗi đánh máy trong source/destination là đủ và nằm trong phạm vi được cấp, thêm rule đúng có kiểm soát, thử C6 rồi bỏ rule sai. Ghi rõ kết quả cuối; đừng giữ nhiều rule thử chồng nhau.

Nếu cần trở về baseline của VM để dừng lượt lab, có thể phục hồi đúng rule IPv6 cũ đã ghi:

~~~bash
sudo ufw allow in proto tcp \
    from ::/0 to any port 8080 \
    comment 'lab-legacy-v6-web'
~~~

Lệnh này trả lại cả phạm vi rộng vốn là vấn đề của bài. Chỉ dùng như phương án quay về baseline cô lập đã được chấp nhận của VM, không coi đó là cấu hình hoàn thành trên hệ thống thật. Nếu yêu cầu vận hành là đóng lỗ hổng ngay, lựa chọn giữ dịch vụ đóng hoặc sửa forward theo quyền đã cấp có thể phù hợp hơn việc tái mở rộng; quyết định cần khớp mục tiêu của chủ hệ thống.

Sau khi baseline/đường hoạt động đã được xác minh, nếu muốn hoàn tác trọn change set của lab, bỏ rule hẹp mới đúng đặc tả:

~~~bash
sudo ufw delete allow in proto tcp \
    from 2001:db8:100::10/128 to 2001:db8:100::20 port 8080 \
    comment 'lab-web-admin-v6'
~~~

Không cần xóa rule hẹp trước khi phục hồi đường mà kế hoạch quay về dựa vào. Đọc lại trạng thái sau mỗi thay đổi, rồi thử cả IPv4/IPv6 mới.

### 10.2. Không lấy disable/reset làm rollback chung

Ca bắt đầu UFW active với policy cần giữ. `ufw disable` làm firewall inactive và `ufw reset` có thể xóa policy/rule ngoài change set. Chúng không có thông tin “chỉ quay về web IPv6 trước lượt này”.

Tương tự, xóa mọi before6 rules hoặc flush ruleset có thể làm mất cả điều khiển mạng và rule do công cụ khác sở hữu. Phục hồi theo manifest và workflow của owner, không theo một lệnh rộng dễ nhớ.

Nếu dùng bản backup nguồn, lưu ý chép đè không tự loại file mới được tạo sau backup. Phải biết chính xác file nào sửa, thêm hoặc bỏ; sau phục hồi source, áp dụng theo framework và kiểm chứng runtime. Không chép mù toàn bộ thư mục trong lúc automation vẫn đang quản lý.

### 10.3. Chốt policy hẹp thành công

Khi bốn hàng web và hai hàng SSH đạt tiêu chí:

1. Đọc lại rule hẹp IPv6 và rule IPv4 tương ứng theo ý định.
2. Xác nhận rule rộng đã được bỏ, không có exception khác cùng hiệu lực.
3. Ghi địa chỉ/prefix, source thật và kết quả kiểm chứng.
4. Cập nhật source quản lý cấu hình nếu có, tránh lần deploy sau ghi trở lại.
5. Dọn rule tạm/log nhạy cảm theo chính sách, giữ backup cần cho điều tra.
6. Ghi các phạm vi chưa thử như PMTU khác đường, boot hoặc failover.

Nếu dùng timer phục hồi trong quy trình vận hành, chỉ hủy sau khi xác minh, rồi kiểm tra service phục hồi chưa chạy đua với thao tác chốt. Timer inactive một mình không nói nguồn chưa từng bị thay.

### 10.4. Sau reload, boot hoặc renumber

Một lần sửa CLI thành công chưa chứng minh mọi tình huống vòng đời. Trong cửa sổ bảo trì riêng có console, có thể kiểm tra sau reload hoặc boot khi yêu cầu của hệ thống đặt ra.

Trước reboot, bảo đảm source hợp lệ, SSH mới cả hai họ đã thử và kế hoạch phục hồi không chỉ dựa trên transient job. Sau boot, xem địa chỉ, route, listener, UFW runtime và lặp ma trận cần thiết.

Khi prefix thay đổi, cần kiểm tra lại cả source và destination rule. Một hostname được cập nhật AAAA không tự sửa rule IP cũ. Khi client chuyển sang mạng khác, chủ thể quản trị có thể vẫn là người cũ nhưng source network không còn thuộc phạm vi đã cấp.

## 11. Bài tập độc lập

### 11.1. Đề bài

Các tình huống sau độc lập. Giải bằng phân tích hoặc VM có console, không tạo rule rộng trên máy thật để chứng minh đáp án.

**Bài 1 — Một IPv4 source không tạo cặp tự động**

S có `allow in proto tcp from 192.0.2.10 to 192.0.2.20 port 22` và `IPV6=yes`. Client C có IPv6 riêng. Có thể kết luận C dùng IPv6 cũng được quản trị không? Cần dữ kiện và phép thử gì?

**Bài 2 — Hai dòng generic bị xóa một**

Một rule generic TCP 8443 được tạo khi IPv6 được quản lý. Người thực hiện xóa theo số của dòng IPv4, rồi thấy IPv4 đã đóng. IPv6 có thể còn thế nào? Hãy mô tả cách dọn đúng exception và xác minh.

**Bài 3 — C6 thành công khi rule rộng còn**

Trong lab, rule hẹp cho C6 đã thêm, rule `::/0` vẫn còn. C6 truy cập đạt. Kết quả đó chứng minh điều gì và chưa chứng minh điều gì? Bước nào cho phép kết luận sau cùng?

**Bài 4 — Whitelist /128 và privacy address**

C có một địa chỉ ổn định được whitelist và một địa chỉ tạm thời. Request mới dùng địa chỉ tạm thời nên bị chặn. Có nên đổi rule thành `::/0` không? Nêu cách tìm source và hai hướng thiết kế quyền phù hợp hơn.

**Bài 5 — Số dòng bằng nhau nhưng ý định khác**

IPv4 có một rule cho một host vào 8080; IPv6 có một rule cho cả `/64` vào 8080. Bảng có cùng số dòng. Đây có phải bằng chứng nhất quán? Cần so sánh thuộc tính nào?

**Bài 6 — Ping được, tải lớn lỗi**

Echo IPv6 và HTTP marker nhỏ thành công nhưng tải lớn qua một đường MTU thấp bị kẹt. Một thay đổi trước đó đã chặn nhiều ICMPv6. Hãy nêu một giả thuyết cần kiểm tra, loại message liên quan và giới hạn của việc chỉ thử ping nhỏ.

**Bài 7 — Tắt quản lý IPv6 trong UFW**

Một người thấy rule lệch v4/v6 rồi đặt `IPV6=no`, báo “kernel đã tắt IPv6 và firewall nhất quán”. Có những nhầm lẫn nào? Nếu môi trường cần IPv6, nên làm gì trước khi đổi lựa chọn này?

**Bài 8 — Browser vẫn mở trang**

DNS có A và AAAA. Browser vào trang được, nhưng `curl -6` tới AAAA bị timeout trong khi `curl -4` thành công. Hãy giải thích vì sao browser success chưa chứng minh IPv6 khỏe, và cần phân biệt những lớp lỗi nào.

**Bài 9 — Wildcard socket**

`ss` cho thấy một listener `[::]:8080`. Người quản trị kết luận chắc chắn IPv4 không liên quan nên chỉ cần audit UFW IPv6. Vì sao chưa đủ? Cần kiểm tra lựa chọn socket và phép thử nào?

**Bài 10 — Đối chứng không có đường IPv6**

U chưa có IPv6 route tới S. Curl U6 thất bại ngay trước khi sửa firewall, sau đó vẫn thất bại; báo cáo ghi “đã chứng minh U6 bị policy chặn”. Thiếu điều kiện nào và phải ghi kết quả ra sao?

### 11.2. Tự đối chiếu

**Bài 1:** Không. `IPV6=yes` không suy ra địa chỉ nguồn IPv6 tương ứng hay cấp quyền tương đương. Cần địa chỉ/prefix source thật, destination/listener/route IPv6 và rule theo ý định, rồi thử transport IPv6 mới với host key/user/quyền quản trị đúng.

**Bài 2:** Dòng IPv6 có thể vẫn cho 8443 từ phạm vi cũ. Đọc danh sách sau xóa, dùng đặc tả generic gốc để bỏ cả exception khi đó là ý định, hoặc xử lý đúng dòng còn lại theo manifest. Sau đó thử mới cả hai họ; không chỉ nhìn số dòng giảm.

**Bài 3:** Chứng minh đường C6 còn hoạt động ở thời điểm đó, chưa chứng minh rule hẹp đủ độc lập vì rule rộng vẫn cấp. Sau khi có đường lui, bỏ đúng rule rộng và lặp ma trận C/U hai họ, đối chiếu source/runtime/log.

**Bài 4:** Không mở mọi nguồn để che lỗi source selection. Dùng route/log để xác định source thực; chọn địa chỉ hoặc đường quản trị ổn định, hoặc cấp prefix có tập chủ thể được quyền rõ ràng. Mở rộng prefix phải là quyết định về quyền, không chỉ một cách làm lệnh qua.

**Bài 5:** Không. So sánh source/prefix, destination, port/protocol, direction, interface, action, thứ tự, framework và kết quả từ nguồn được phép/bị cấm. Một `/64` cấp cả phạm vi rộng hơn một `/128` dù vẫn chỉ chiếm một dòng.

**Bài 6:** Kiểm tra Packet Too Big và PMTU cùng các nguyên nhân ứng dụng/transport khác. Ping nhỏ không buộc đường dùng packet lớn như tải thật. Giữ ICMPv6 cần thiết theo topology và dùng ca MTU được kiểm soát, không chỉ bật allow toàn bộ theo phỏng đoán.

**Bài 7:** Lựa chọn của UFW không phải công tắc kernel toàn hệ điều hành; nó có thể chặn đường IPv6 ngoài loopback khi áp dụng, chứ không chứng minh ý định dịch vụ được triển khai đúng. Nếu cần IPv6, lập migration với console, backup, framework/rule quản trị, route/listener và phép thử trước khi áp dụng.

**Bài 8:** Client có thể dùng IPv4/fallback hoặc một địa chỉ khác. Kiểm tra AAAA, route/source, listener, firewall host/cloud, PMTU và ứng dụng theo thứ tự. Sau cùng ghi kết quả cưỡng bức từng họ, không suy từ trải nghiệm browser.

**Bài 9:** Một IPv6 socket có thể nhận IPv4-mapped tùy ứng dụng/`IPV6_V6ONLY`. Xem cấu hình app/socket và thử IPv4 lẫn IPv6 riêng; audit cả hai nếu cả hai đường hoạt động hoặc có thể được công bố.

**Bài 10:** Ca âm chưa có baseline reachability, nên không xác định được firewall S là nguyên nhân. Chuẩn bị U có đường tốt và đối chứng trước thay đổi, hoặc ghi U6 chưa kiểm chứng. Không chuyển lỗi route sẵn có thành một PASS bảo mật.

## 12. Phiếu kiểm tra nhất quán và tiêu chí hoàn thành

### 12.1. Mẫu ghi nhận

~~~text
Ubuntu/UFW, owner firewall và framework có tùy chỉnh:
Vai trò host và phạm vi không áp dụng:
Console/đường phục hồi đã thử:

S4/S6 và interface:
C4/C6 thực sự dùng:
U4/U6, route và baseline của đối chứng:
Địa chỉ tạm thời/prefix có vòng đời cần theo dõi:
Default incoming/outgoing/routed:
IPV6 của UFW và trạng thái active:

Dịch vụ/port/protocol:
Listener v4/v6:
Ý định source/destination/interface của từng họ:
Rule trước và rule ứng viên:
Backup/manifest:
Thao tác add/delete và thời điểm:

C4 -> S4:
C6 -> S6:
U4 -> S4:
U6 -> S6:
SSH mới v4/v6 và quyền:
DNS A/AAAA và đường cưỡng bức:
ICMPv6/neighbor/PMTU đã kiểm tra tới đâu:
Log/counter/exit code/marker đối chiếu:

Quyết định giữ/hoàn tác:
Rule rộng còn hay đã bỏ:
Source lâu dài và runtime cuối:
Reload/boot/renumber chưa thử hay đã thử:
Giới hạn và người theo dõi:
~~~

Điền bằng kết quả thật. Không lưu private key, mật khẩu, token hoặc payload người dùng vào phiếu. Các dòng dự kiến trong bài không thay bằng chứng runtime.

### 12.2. Tiêu chí hoàn thành

Ca thực hành đạt khi:

- Giải thích được policy nhất quán theo ý định, không theo số dòng.
- Có kiểm kê địa chỉ/scope/source/route và listener cho từng họ đang dùng.
- UFW thực sự quản lý IPv6 theo thiết kế, với framework được hiểu đúng.
- Rule hẹp IPv6 khớp quyền của C và rule rộng đã được xử lý có kiểm soát.
- Cả C4/C6 đạt, U4/U6 bị chặn theo các transport mới và đối chứng đủ điều kiện.
- SSH mới vẫn quản trị được, không bỏ host key checking để đạt bài.
- Các chức năng ICMPv6 cần thiết không bị xóa tùy tiện; phạm vi PMTU chưa thử được ghi rõ.
- Backup, rollback, source chuẩn và trạng thái runtime cuối được xác minh.
- Những nhánh không có hạ tầng như IPv6 thực, boot hoặc đường khác được ghi chưa kiểm chứng.

Nếu không có mạng IPv6 để làm phép thử, vẫn có thể hoàn thành phần phân tích rule và lập kế hoạch; phần runtime dual stack phải được ghi là chưa thực hiện. Không suy từ IPv4 PASS thành toàn bài dual stack PASS.

### 12.3. Tra cứu trên đúng phiên bản

~~~bash
man ufw
man ufw-framework
man ipv6
man ss
man ip-address
man ip-route
man curl
~~~

Ưu tiên manual cài trên máy cho cú pháp và hành vi gói đang dùng. Các tài liệu đã dẫn cung cấp cơ sở để giải thích, nhưng không thay kiểm kê nguồn và phép thử thực tế của host Ubuntu đang quản trị.
