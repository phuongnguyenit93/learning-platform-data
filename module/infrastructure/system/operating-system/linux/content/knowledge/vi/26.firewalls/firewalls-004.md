# Cho phép dịch vụ theo cổng, giao thức, nguồn và interface

Một yêu cầu “mở cổng cho dịch vụ” chỉ là điểm bắt đầu. Nếu không xác định giao thức, nguồn được phép, địa chỉ đích và interface nhận gói, rule có thể cho nhiều máy truy cập hơn dự định hoặc không khớp đường kết nối cần dùng.

Bài học dùng Ubuntu làm môi trường thực hành, lấy UFW để diễn đạt các rule quản trị host và dùng một lab nftables trong network namespace riêng để kiểm chứng điều kiện khớp. Hai cách này là những lựa chọn cho các phạm vi được quản lý khác nhau; không đồng thời nạp hai bộ rule lên cùng host chỉ để làm theo ví dụ.

Sau bài học, người học có thể:

- Chuyển yêu cầu dịch vụ thành điều kiện mạng có thể kiểm tra.
- Phân biệt destination port, source port, TCP/UDP, địa chỉ nguồn và interface.
- Chọn cú pháp UFW từ rule cổng đơn giản tới rule giới hạn theo nguồn và interface.
- Kiểm tra listener, địa chỉ bind, IPv4/IPv6 và đường đi sau NAT.
- Đọc preview, phát hiện rule rộng cũ và kiểm thử cả nguồn được phép lẫn nguồn bị từ chối.
- Phân biệt host incoming với forwarded traffic, cùng giới hạn của kiểm tra TCP/UDP.
- Thực hành các điều kiện trên trong một vùng lab riêng, không thay firewall host đang dùng.

Địa chỉ trong `192.0.2.0/24`, `198.51.100.0/24`, `2001:db8::/32` và tên interface trong bài là dữ liệu minh họa. Dùng đúng giá trị lab được cấp; chúng không đại diện hạ tầng thật cần kết nối.

## 1. Từ “cho phép dịch vụ” đến một chính sách cụ thể

### Mô tả bằng lời trước khi chọn lệnh

Ví dụ rõ hơn “mở SSH”:

> Cho máy quản trị có địa chỉ nguồn được server nhìn thấy là 192.0.2.10 kết nối TCP tới 192.0.2.20 port 2222, qua interface quản trị enp1s0. Những kết nối mới khác tới dịch vụ đó không được cho phép theo chính sách host.

Ví dụ này xác định chiều incoming, giao thức, source IP, destination IP, destination port và ingress interface. Nó vẫn cần được đặt trong policy tổng thể: default incoming là gì, có rule rộng khác hay không và những hệ thống nào quản lý firewall.

Không cần nhét mọi trường vào mọi rule. Web công cộng có thể có nguồn rộng theo chủ đích; dịch vụ quản trị nội bộ thường cần phạm vi hẹp hơn. Điều quan trọng là mỗi trường được bỏ trống phải có lý do.

### Bảng chính sách

| Dịch vụ | Giao thức/cổng đích | Nguồn được phép | Đích trên host | Interface vào | Phạm vi |
|---|---|---|---|---|---|
| SSH quản trị | TCP 2222 | Một IP quản trị | IP quản trị host | Interface quản trị | Host incoming |
| HTTPS công cộng | TCP 443 | Nguồn công cộng theo yêu cầu | IP phục vụ web | Interface public | Host incoming |
| DNS nội bộ | UDP và TCP 53 | Subnet client được cấp | IP DNS nội bộ | Interface LAN | Host incoming |
| Ứng dụng lab | TCP 8080 | Một nguồn lab | IP lab server | Interface lab | Host incoming |

Bảng không tự cấp quyền mở những dịch vụ này. Nó là cách ghi yêu cầu trước khi áp trong môi trường được phép. DNS được nêu cả TCP và UDP theo nhu cầu DNS thông thường, nhưng port thực tế vẫn phải đối chiếu cấu hình dịch vụ.

### “Allow” chỉ là một phần của kết luận

Thêm một allow hẹp không tự làm mọi nguồn khác bị cấm. Nếu policy đang cho incoming mặc định hoặc còn allow rộng trước đó, kết quả tổng thể có thể vẫn mở.

Ngược lại, một rule allow ở đúng công cụ chưa bảo đảm kết nối thành công nếu chain khác, firewall mạng hoặc ứng dụng từ chối.

Mục tiêu cần được diễn đạt thành hai nhóm phép thử: cái gì phải thành công và cái gì phải thất bại. Một rule có cú pháp đẹp nhưng không có tiêu chí kiểm thử vẫn khó đánh giá.

### Cổng không phải danh tính ứng dụng

Destination port 443 thường gắn với HTTPS, nhưng bất kỳ chương trình được phép nào cũng có thể listen trên cổng đó. Rule theo port không xác minh certificate, HTTP path hay user của ứng dụng.

IANA cũng phân biệt việc đăng ký số cổng với mức tin cậy của lưu lượng. Không coi traffic “đúng cổng chuẩn” là tự động an toàn hoặc đúng dịch vụ. [Sổ đăng ký service name và transport port của IANA](https://www.iana.org/assignments/service-names-port-numbers).

## 2. Đọc một kết nối từ góc nhìn server

### Destination port và source port

Một kết nối TCP ví dụ:

```text
Client 192.0.2.10:53124  ──>  Server 192.0.2.20:2222
         source port                 destination port
```

Server SSH listen TCP 2222. Client thường chọn một source port động như 53124. Rule cho client vào dịch vụ thường giới hạn destination port 2222, không buộc source port cũng là 2222.

Nếu đặt source port sai, client hợp pháp sẽ không khớp. Nếu dùng source port như bằng chứng “đây là ứng dụng đáng tin”, client có thể chủ động chọn port đó trong nhiều trường hợp; nó không phải cơ chế xác thực.

Packet trả lời đảo chiều địa chỉ và port:

```text
Server 192.0.2.20:2222  ──>  Client 192.0.2.10:53124
```

Một firewall stateful thường cho phép phần trả lời theo connection tracking phù hợp, không đòi hỏi bạn mở toàn bộ port động incoming từ mọi nguồn để “SSH chạy được”.

### TCP và UDP là hai tập khác nhau

Cùng số cổng 53/TCP và 53/UDP là hai điều kiện transport khác nhau. Allow một giao thức không mặc định cho phép giao thức còn lại nếu rule đã chỉ rõ protocol.

TCP có quá trình thiết lập kết nối và trạng thái giúp phép thử `connect` dễ quan sát hơn. UDP không có bắt tay tương tự; việc gửi được datagram không chứng minh server nhận, xử lý hoặc trả lời.

Một ứng dụng có thể sử dụng nhiều giao thức/cổng. HTTP/3 thường liên quan QUIC trên UDP, còn HTTPS trên TCP là đường khác. Không mở thêm UDP chỉ vì tên ứng dụng quen thuộc; xác minh ứng dụng và yêu cầu triển khai thật.

### IP source tại điểm firewall

Client có thể ở sau NAT, VPN, proxy hoặc bastion. Rule host so source IP mà packet thật sự có khi tới hook, không so “IP ban đầu trong đầu người quản trị”.

Nếu ứng dụng thấy header `X-Forwarded-For`, đó là thông tin ở lớp ứng dụng do proxy chuyển tiếp. Rule IP thông thường không dùng header đó làm source address.

Nếu một load balancer kết nối tới backend bằng IP riêng của nó, policy backend thường cần xét nguồn proxy/load balancer và thiết kế chống giả mạo thông tin client ở lớp ứng dụng. Không chép subnet client cuối vào rule backend nếu backend không thấy subnet đó trên packet.

### Interface là nơi gói đi vào stack đang xét

`in on enp1s0` nói packet đi vào qua interface có tên đó. Nó không đồng nghĩa “Internet” hoặc “đáng tin”; ý nghĩa phụ thuộc topology.

Với VPN, packet đã giải mã có thể xuất hiện qua interface tunnel như `wg0`. Với bridge, VLAN, bonding hoặc container, tên interface phù hợp có thể khác card vật lý người dùng nhìn thấy.

Không lấy tên `eth0` từ một ví dụ rồi dùng nguyên. Kiểm tra hệ thống và đường thật trước.

## 3. Kiểm tra dịch vụ và mạng trước khi sửa firewall

### Inventory tối thiểu

Trên Ubuntu được phép quan sát:

```bash
hostname
ip -br link
ip -br address
ip route
ip -6 route
sudo ss -lntup
```

Các cờ `ss` cho phép xem listener TCP, socket UDP, port dạng số và tiến trình khi có quyền. Chỉ thu output cần thiết, vì tên process và địa chỉ có thể là thông tin nội bộ. [Tài liệu ss](https://man7.org/linux/man-pages/man8/ss.8.html).

Nếu cần tìm TCP 2222:

```bash
sudo ss -lntp 'sport = :2222'
```

Ở bộ lọc socket local này, `sport` là local/source port của socket được hiển thị. Đừng nhầm cú pháp lọc `ss` với điều kiện source port của packet incoming trong firewall.

### Đọc địa chỉ bind

| Listener quan sát được | Ý nghĩa cần kiểm tra |
|---|---|
| `127.0.0.1:8080` | Chỉ loopback IPv4; remote không vào trực tiếp được |
| `192.0.2.20:8080` | Bind một địa chỉ IPv4 cụ thể |
| `0.0.0.0:8080` | Wildcard IPv4 trên các địa chỉ local phù hợp |
| `[::1]:8080` | Loopback IPv6 |
| `[::]:8080` | Wildcard IPv6; hành vi nhận IPv4 còn tùy socket/config hệ thống |

Không suy IPv4 được hỗ trợ chỉ từ một dòng IPv6 wildcard. Kiểm tra cả hai họ IP theo triển khai thật.

Nếu không có listener, allow firewall không khởi động dịch vụ. Nếu listener chỉ ở loopback, cần review thiết kế bind hoặc proxy, không mở mọi source để chữa lỗi.

### Cấu hình ứng dụng mới là nguồn port thực tế

Một SSH daemon có thể dùng 2222 thay vì 22. Profile UFW “OpenSSH” nếu tồn tại có thể vẫn mô tả port mặc định. Đổi port ứng dụng không tự sửa mọi rule/profile.

Tương tự, một ứng dụng có control port và data port hoặc callback riêng. Đọc cấu hình/tài liệu triển khai được cấp; đừng mở một dải lớn theo phỏng đoán.

Dùng port dạng số và protocol rõ trong báo cáo để tránh việc tên service trong `/etc/services` khiến người review hiểu nhầm. Tên dễ đọc không thay kiểm chứng listener.

### Kiểm kê firewall hiện có

Nếu UFW được cài:

```bash
sudo ufw status verbose
sudo ufw status numbered
```

Có thể cần xem ruleset thấp hơn theo backend/owner để hiểu các rule khác. `ufw inactive` không chứng minh mọi firewall của host hoặc mạng đều tắt.

Không cài/start UFW trên máy đã có manager khác chỉ để làm theo bài. Chọn công cụ đang chịu trách nhiệm policy ở môi trường đó; các ví dụ UFW dưới đây có thể chỉ dùng dry-run hoặc phân tích nếu host không dùng UFW.

### Bảo vệ đường quản trị

Bài này không yêu cầu enable/reset firewall trên host hiện tại. Nếu làm lab UFW thực sự, dùng VM được phép, có console và policy baseline đã biết.

Trước thay đổi đường SSH thật, xác định port đang dùng, IP nguồn được server thấy và interface vào. Giữ phiên đang mở, có cách rollback và thử phiên mới trước khi đóng phiên cũ.

Một session SSH cũ vẫn sống có thể nhờ rule established; nó không chứng minh kết nối mới được allow. Không dùng việc terminal chưa rớt làm phép kiểm duy nhất.

## 4. UFW: từ cổng đơn giản đến điều kiện đầy đủ

### Các lệnh trong phần này có phạm vi nào?

Các lệnh có `--dry-run` chỉ in dự kiến thay đổi, không áp rule. Chúng vẫn không mô phỏng việc client thật đi qua mạng.

Các ví dụ bỏ `--dry-run` trong phần thực hành UFW chỉ dành cho VM lab có UFW làm owner, đã được chuẩn bị đường quản trị. Không chạy các lệnh ghi trên host chưa inventory.

Ubuntu giới thiệu UFW như frontend quản lý firewall host với cú pháp đơn giản. Nó không phải toàn bộ mọi cơ chế lọc gói trên máy. [Hướng dẫn firewall của Ubuntu Server](https://ubuntu.com/server/docs/how-to/security/firewalls/).

### Chỉ định cổng và protocol

Preview:

```bash
sudo ufw --dry-run allow 443/tcp
sudo ufw --dry-run allow 51820/udp
```

Các số là ví dụ chính sách, không khẳng định dịch vụ đã cài hoặc cần mở ở máy bạn. Rule đơn giản này thường là incoming và có phạm vi nguồn rộng hơn một rule theo IP.

Một lệnh như `allow 53` không chỉ rõ protocol có thể cho phép cả TCP và UDP theo cách UFW diễn giải. Khi yêu cầu đã biết, ghi rõ `/tcp` hoặc `/udp` để dễ review.

`allow ssh` dùng tên service theo dữ liệu hệ thống, khác với `allow OpenSSH` là tên profile ứng dụng nếu profile đó có. Không dùng hai dạng như thể luôn tương đương.

### Dạng đầy đủ

Khung cú pháp phục vụ đọc:

```text
ufw allow in [on INTERFACE] proto PROTOCOL
    from SOURCE [port SOURCE_PORT]
    to DESTINATION port DESTINATION_PORT
```

Đây là khung có placeholder, không phải câu lệnh dán nguyên. Trong rule cho client vào một dịch vụ, thường không cần `port SOURCE_PORT`.

Preview một IP quản trị vào SSH:

```bash
sudo ufw --dry-run allow in proto tcp \
  from 192.0.2.10 \
  to 192.0.2.20 port 2222 \
  comment 'SSH quan tri lab'
```

Tất cả điều kiện trong một rule cần cùng khớp. Đây không phải danh sách các khả năng chọn một: đúng source nhưng sai destination/protocol/port không khớp rule này.

### to any và đích cụ thể

`to any port 2222` cho phép rule khớp các địa chỉ local phù hợp trong phạm vi còn lại. `to 192.0.2.20 port 2222` thu hẹp vào địa chỉ đó.

Với server nhiều IP, đích cụ thể giúp tránh vô tình cho cùng port trên một IP phục vụ vùng khác. Nhưng địa chỉ thay đổi theo DHCP/HA có thể làm rule không còn khớp, nên chọn theo thiết kế quản lý địa chỉ.

Không viết địa chỉ public vào rule host chỉ vì đó là địa chỉ client dùng, nếu cloud NAT đã đổi đích thành IP riêng trước khi tới host. Dùng địa chỉ tại điểm lọc.

### Rule nhiều cổng hoặc dải

Preview một tập TCP:

```bash
sudo ufw --dry-run allow in proto tcp \
  from 192.0.2.0/24 to 192.0.2.20 port 80,443 \
  comment 'Web lab tu subnet thu nghiem'
```

Preview một dải đã được ứng dụng lab yêu cầu:

```bash
sudo ufw --dry-run allow in proto tcp \
  from 192.0.2.0/24 to 192.0.2.20 port 8000:8010
```

Cú pháp danh sách/dải của UFW có quy tắc và giới hạn riêng; danh sách port không chứa khoảng trắng và cần protocol phù hợp. Một dải 8000:8010 gồm cả hai đầu.

Không mở một dải lớn chỉ vì chưa biết port cần dùng. Một nhóm cổng trong một rule thường được quản lý như một đơn vị khi xóa/thay, nên tách theo trách nhiệm nếu vòng đời khác nhau. [Cú pháp rule UFW](https://manpages.debian.org/bookworm/ufw/ufw.8.en.html).


## 5. Giới hạn theo nguồn: host, subnet và nguồn sau NAT

### Một máy

Preview cho một địa chỉ cụ thể:

```bash
sudo ufw --dry-run allow in proto tcp \
  from 192.0.2.10 to any port 2222
```

Địa chỉ host IPv4 này tương đương giới hạn một IP, không phải cả subnet. Khi cần mô tả tường minh có thể dùng `/32`; IPv6 host có thể dùng `/128`.

Đây là giới hạn theo địa chỉ mạng, không phải danh tính một con người. Máy nhiều user, proxy dùng chung hoặc IP được cấp lại có thể phục vụ nhiều chủ thể khác nhau. Giữ xác thực SSH/TLS và quyền ứng dụng phù hợp.

### Một subnet

```bash
sudo ufw --dry-run allow in proto tcp \
  from 192.0.2.0/24 to any port 2222
```

`/24` cho phép tập địa chỉ của subnet đó khớp, rộng hơn một host. Chọn đúng prefix; sai `/16` thay `/24` có thể mở rộng đáng kể tập nguồn.

Địa chỉ RFC1918 hay nguồn VPN không tự là đáng tin. Xác định ai có thể xuất hiện trong subnet, có route từ vùng khác không và mạng có kiểm soát giả mạo địa chỉ ở đâu.

Firewall host không kiểm tra quyền sở hữu một IP theo ý nghĩa tài khoản. Một source allowlist nên kết hợp các kiểm soát mạng và authentication của dịch vụ.

### Nhiều subnet có trách nhiệm khác nhau

Có thể dùng các rule riêng theo từng nguồn thay vì một CIDR quá rộng. Ví dụ mạng quản trị và mạng giám sát có vòng đời/port khác nhau; không gộp thành `10.0.0.0/8` chỉ để câu lệnh ngắn.

Ghi comment mục đích đủ rõ để người khác biết tại sao rule tồn tại. Comment không thay quyền phê duyệt hoặc kiểm thử; nó là thông tin hỗ trợ quản trị.

Khi nguồn động thay đổi thường xuyên, cân nhắc thiết kế VPN, proxy hoặc cơ chế quản lý allowlist phù hợp. Không bỏ giới hạn nguồn thành `any` như một giải pháp vĩnh viễn cho sự thay đổi địa chỉ.

### NAT và nguồn thực thấy

Giả sử laptop dùng IP riêng `10.20.30.40` nhưng truy cập Internet qua NAT có IP public khác. Host đích có thể thấy IP NAT, không thấy `10.20.30.40`.

Cho `from 10.20.30.40` trên host đích không giải quyết được đường đó. Trước khi thay rule, xác minh source tại server bằng log/capture có phạm vi hoặc thông tin kết nối đang được phép.

Ngược lại, nếu nhiều client qua cùng một NAT, allow IP NAT có thể cho cả nhóm có đường tới dịch vụ thử kết nối. Giới hạn một source address không nhất thiết là giới hạn một thiết bị cuối.

### Không dùng hostname như một allowlist sống

Một số công cụ nhận hostname và phân giải tại thời điểm thêm rule. Điều đó không tự cung cấp theo dõi DNS liên tục, xử lý mọi bản ghi mới hoặc chứng minh danh tính nguồn.

Bài dùng IP/CIDR rõ để review. Nếu tổ chức có cơ chế cập nhật từ DNS, phải mô tả tần suất, lỗi phân giải, IPv4/IPv6 và nơi chịu trách nhiệm; không suy từ một token hostname trong command.

## 6. Giới hạn theo interface và địa chỉ đích

### Interface cùng nguồn

Preview:

```bash
sudo ufw --dry-run allow in on enp1s0 proto tcp \
  from 192.0.2.10 \
  to 192.0.2.20 port 2222 \
  comment 'SSH lab qua mang quan tri'
```

Rule cần cả interface vào đúng và source/destination/port/protocol đúng. Một packet cùng source nhưng đi qua interface khác không khớp rule này.

Giới hạn interface hữu ích khi host có nhiều vùng mạng hoặc khi cùng dải địa chỉ có thể xuất hiện qua những đường khác nhau. Nó vẫn không thay authentication và chính sách tổng thể.

### Interface không tự ràng buộc tất cả IP mong muốn

`on enp1s0 to any` vẫn có phạm vi đích khác với `to 192.0.2.20`. Một host nhiều địa chỉ hoặc có routing đặc thù có thể nhận packet tới một IP local qua interface khác với suy đoán của người dùng.

Không giả định mô hình “mỗi IP chỉ có thể vào đúng card sở hữu nó” là đủ để bỏ kiểm tra đích. Viết điều kiện theo yêu cầu và kiểm chứng đường thật.

Tương tự, chỉ giới hạn source không chứng minh packet đã đi qua VPN được mong muốn. Nếu mục tiêu yêu cầu VPN, interface tunnel có thể là một điều kiện cần ghi rõ.

### Ví dụ truy cập qua VPN

```bash
sudo ufw --dry-run allow in on wg0 proto tcp \
  from 10.44.0.0/24 \
  to 10.44.0.1 port 2222 \
  comment 'SSH lab qua VPN'
```

Các địa chỉ `10.44...` là ví dụ cấu trúc mạng riêng. Dùng subnet VPN thật được cấp và xác định route/AllowedIPs theo thiết kế.

Gói vận chuyển WireGuard bên ngoài và gói SSH sau giải mã là hai lớp khác nhau. Rule cho UDP của VPN trên interface public không tự là rule SSH bên trong tunnel; rule SSH trên wg0 cũng không tự cho phép thiết lập VPN.

Với công nghệ tunnel khác, tên và lớp packet khác nhau. Đừng đổi mỗi tên interface từ ví dụ rồi bỏ phân tích.

### Tên interface có thể thay đổi

Tên có thể thay sau đổi card, clone VM hoặc cấu hình hệ thống. Một rule còn ghi tên cũ có thể không khớp dù IP và dịch vụ còn đúng.

Theo dõi sự thay đổi qua quản trị cấu hình; kiểm tra `ip -br link` và đường vào sau nâng cấp hoặc thay phần cứng. Không thêm một allow không interface chỉ để giấu lỗi tên trong thời gian dài.

### Incoming, outgoing và routed

`allow in on enp1s0` nói về lưu lượng vào host trong mô hình rule host. `allow out on enp1s0` nói về lưu lượng do host phát ra qua đường ra phù hợp. `ufw route allow` dành cho traffic được chuyển tiếp theo cú pháp route.

Ví dụ phân tích một đường forward:

```text
ufw route allow in on lan0 out on wan0
    proto tcp from 192.0.2.0/24 to 198.51.100.20 port 443
```

Đây là khung cho máy router giả định, không phải lệnh cần chạy. Nó không tự bật IP forwarding, tạo route, SNAT hoặc bảo đảm đường trả lời.

Nếu dịch vụ nằm trong container/VM sau host, xác định có DNAT/forward hoặc proxy local trước khi chọn host in hay route. Policy input không đại diện mọi cổng được publish bởi runtime.

## 7. IPv4 và IPv6 phải được quyết định riêng

### Một rule không có địa chỉ cụ thể có thể bao gồm hai họ

Khi UFW được cấu hình hỗ trợ IPv6, một rule chung như `allow 443/tcp` có thể tạo phần IPv4 lẫn IPv6. Đọc status và cấu hình thực tế trước khi báo phạm vi.

Một rule có source IPv4 cụ thể không tự thêm một source IPv6 tương đương. “Cho laptop quản trị vào” cần biết nó dùng địa chỉ nào trên cả hai họ và đường DNS chọn gì.

Không xử lý bằng cách tắt IPv6 tùy tiện. Xác định IPv6 có thuộc yêu cầu hệ thống không và quản lý policy tương ứng.

### Preview IPv6 hẹp

```bash
sudo ufw --dry-run allow in on enp1s0 proto tcp \
  from 2001:db8:10::10 \
  to 2001:db8:20::20 port 2222 \
  comment 'SSH IPv6 lab'
```

Địa chỉ documentation này chỉ minh họa cú pháp, không có khả năng truy cập hạ tầng thật. Source là một host; nếu cần subnet thì dùng prefix đã được cấp, không tự mở cả `2001:db8::/32` trong môi trường thật.

Xem output IPv6 trong `ufw status` và kiểm tra connection từ một nguồn IPv6 được phép. Nếu nguồn IPv6 không có trong lab, ghi chưa kiểm chứng, không suy kết quả từ IPv4.

### ICMPv6 và phụ thuộc mạng

IPv6 cần các thông điệp điều khiển như neighbor discovery và xử lý Path MTU phù hợp. Chỉ cho port ứng dụng rồi drop mọi ICMPv6 có thể làm một số đường hoạt động thất thường hoặc thất bại.

Không biến bài “giới hạn port dịch vụ” thành một ruleset host hoàn chỉnh bằng cách bỏ toàn bộ nền ICMP/DHCP có sẵn của manager. Đánh giá baseline và các khuyến nghị lọc thích hợp. [RFC 4890 về lọc ICMPv6](https://www.rfc-editor.org/info/rfc4890/).

### DNS có thể làm ca test đổi họ IP

Cùng hostname có thể có A và AAAA. Một client dùng IPv6 trong lần test này nhưng IPv4 trong lần khác sẽ làm kết quả trông không ổn định nếu policy hai họ khác.

Ghi địa chỉ thực đã dùng. Khi khoanh vùng, dùng công cụ hỗ trợ chọn `-4`/`-6` hoặc chỉ rõ IP lab; sau đó kiểm tra lại bằng hostname theo đường ứng dụng bình thường.

Không xóa bản ghi DNS hoặc tắt một họ IP chỉ để test tình cờ thành công. Chẩn đoán cần giữ rõ điều kiện.

## 8. Profile ứng dụng và các yêu cầu nhiều cổng

### Xem profile trước khi allow

Nếu UFW đã cài profile:

```bash
sudo ufw app list
sudo ufw app info OpenSSH
```

Tên profile có thể không tồn tại trên máy; chọn đúng tên xuất hiện trong danh sách. Với profile có khoảng trắng, đặt nháy tên.

Output cho biết port/protocol mà profile mô tả. Nó không truy vấn daemon để tự phát hiện mọi thay đổi port. Profile có thể rộng hơn tính năng bạn thực sự dùng.

Preview một profile bị giới hạn nguồn:

```bash
sudo ufw --dry-run allow in on enp1s0 \
  from 192.0.2.10 to any app OpenSSH \
  comment 'Profile SSH lab'
```

Không thêm `proto tcp` hoặc `port` vào cùng khung một cách tùy ý; cú pháp app dùng thông tin protocol/port trong profile. Chọn rule số cổng cụ thể nếu profile không khớp deployment.

### Profile không khởi động dịch vụ

`ufw allow OpenSSH` không cài sshd, không tạo host key và không thay cấu hình authentication. Tương tự, một profile web không bật HTTPS certificate.

Đối chiếu cả profile và listener. Nếu daemon chuyển từ 22 sang 2222 mà profile còn 22, quyết định cập nhật profile theo workflow được quản lý hoặc dùng rule port đúng; đừng mở cả hai port chỉ để tránh tìm hiểu.

### Không cấp nhiều cổng hơn tính năng đang dùng

Một bộ phần mềm có thể cung cấp chia sẻ tệp, discovery, quản trị và API. Profile “full” có thể bao gồm tất cả. Nếu bài toán chỉ cần một giao diện, chọn tập cổng và nguồn phù hợp.

Đối với giao thức có kết nối phụ/dải data, dùng tài liệu cấu hình thực tế và các giới hạn server đã đặt. Không mở toàn bộ dải động cho mọi nguồn theo một bài hướng dẫn không cùng deployment.

### Theo dõi thay đổi profile

Cập nhật package hoặc profile có thể đổi tập port được mô tả. Rule theo tên giúp quản trị thuận tiện nhưng cần review tác động khi profile được cập nhật.

Không bật chính sách tự cho phép mọi profile mới như một cách làm setup nhanh. Các rule tồn tại cần owner, mục đích và kiểm thử tương ứng.

## 9. Rule hẹp mới không thay thế rule rộng cũ

### Tập cho phép có thể vẫn rộng

Giả sử đang có allow TCP 2222 từ Anywhere. Thêm allow TCP 2222 chỉ từ `192.0.2.10` không thu hẹp rule đã có.

Đây là lỗi phổ biến khi “chuyển SSH sang quản trị theo IP”: người vận hành thêm rule mới nhưng không xử lý rule rộng cũ. Kết quả test từ nguồn đúng thành công nhưng nguồn khác cũng vẫn thành công.

Đọc toàn bộ tập liên quan, gồm IPv6, rule theo app, port range và interface. Không chỉ tìm một dòng trùng nguyên văn với lệnh cũ.

### Thứ tự cũng quan trọng

Trong luồng xử lý UFW, những rule trước có thể ra verdict trước rule sau. Một allow rộng trước một deny hẹp có thể làm deny đó không được xét theo cách mong muốn.

Không học thành công thức “deny luôn thắng allow” hoặc “specific luôn thắng general”. Cần xem thứ tự hiệu lực và các chain nền/manager khác.

Các rule trước/sau ở framework hoặc một backend khác có thể làm phân tích phức tạp hơn output numbered. Khi cần, xem view chi tiết đúng owner và đường packet.

### Thu hẹp theo quy trình

Trên VM lab UFW đã chuẩn bị:

1. Xác minh đường quản trị mới và nguồn thực.
2. Preview/add rule hẹp đúng yêu cầu.
3. Kiểm tra rule đã tồn tại theo cú pháp/policy.
4. Xóa chính rule rộng cũ bằng đặc tả hoặc số hiện tại đã đối chiếu.
5. Tạo kết nối mới từ nguồn hợp lệ.
6. Thử từ một nguồn lab ngoài phạm vi.
7. Kiểm tra IPv4/IPv6 và các đường khác theo yêu cầu.

Một test dương trước khi xóa rule rộng chưa chứng minh rule hẹp đủ, vì allow rộng có thể đang che lỗi của nó. Phép kiểm sau khi thu hẹp mới quan trọng.

Giữ console/rollback vì thao tác xóa rule đường quản trị có thể làm mất kết nối mới nếu điều kiện hẹp sai. Không đóng session cũ trước khi có bằng chứng.

### Xóa đúng rule

Ví dụ để đọc, chỉ áp nếu rule đó thật sự tồn tại và thuộc phạm vi được phép:

```bash
sudo ufw --dry-run delete allow 2222/tcp
```

Với rule đầy đủ, dùng đặc tả tương ứng hoặc số thứ tự từ `status numbered`. Số thay đổi sau mỗi lần xóa; không chép nhiều số từ snapshot cũ rồi xóa liên tiếp mà không đọc lại.

Không dùng `ufw reset` để gỡ một rule rộng. Nó làm mất nhiều cấu hình hơn mục tiêu, và không giải quyết các rule do owner khác quản lý.

### Default policy và state

Nếu default incoming cho phép, một allow hẹp không tạo cơ chế từ chối nguồn còn lại. Nếu default deny cùng baseline phù hợp, các nguồn không có allow có thể bị chặn, nhưng vẫn cần kiểm tra ngoại lệ khác.

Thay default policy là thay đổi rộng và không thuộc thao tác “thêm một rule dịch vụ” đơn giản. Bài yêu cầu hiểu baseline, không yêu cầu đổi mặc định trên host hiện tại.

Các kết nối established có thể còn hoạt động sau khi xóa một allow cho kết nối mới. Nếu yêu cầu là chấm dứt phiên đang có, đó là tác vụ riêng cần xác định đúng phạm vi, không mặc định flush conntrack toàn máy.


## 10. Kế hoạch kiểm thử cho một rule dịch vụ

### Kiểm cả dương lẫn âm

Với rule “TCP 8080, từ `192.0.2.10`, tới `192.0.2.20`, qua `s-admin`”, bảng cần có:

| Ca | Điều kiện | Kỳ vọng |
|---|---|---|
| Đúng toàn bộ | Source, destination, TCP port và interface đều đúng | Kết nối mới thành công nếu dịch vụ hoạt động |
| Sai source | Đổi sang IP không được cấp, giữ đường lab | Không dùng được dịch vụ |
| Sai port | TCP 8081 thay 8080 | Không được allow bởi rule này |
| Sai protocol | UDP 8080 thay TCP 8080 | Không được allow bởi rule này |
| Đường khác | Vào interface khác theo topology lab | Không được allow bởi rule interface đã nêu |
| IPv6 | Điều kiện IPv6 thực tế | Theo policy IPv6 riêng |

Một ca âm chỉ có giá trị nếu trước đó dịch vụ/đường có khả năng hoạt động và biết lỗi không đến từ một điều kiện ngoài mục tiêu. “Không có gì listen nên connect fail” không chứng minh firewall đã chặn.

Một rule hẹp không hứa mọi ca âm sẽ thất bại nếu còn allow khác. Bảng đánh giá chính sách tổng thể sau khi inventory, không chỉ đánh giá một dòng rule cô lập.

### TCP connect khác bài kiểm ứng dụng

`nc -zv` phù hợp để xem có thiết lập TCP được không. Nó chưa xác minh SSH login, HTTP response hoặc quyền trong database.

Sau khi TCP pass, dùng client ứng dụng phù hợp và dữ liệu lab để kiểm authentication/TLS/chức năng. Không gửi credential thật qua listener thử.

Nếu TCP fail, khoanh vùng trước khi thử đăng nhập lặp lại. Lỗi mạng và lỗi mật khẩu là hai lớp cần tách.

### UDP cần bằng chứng ở phía nhận

UDP không có handshake xác nhận port mở tương tự TCP. Một công cụ báo gửi được hoặc kết thúc status 0 có thể chỉ nói nó đã gửi datagram.

Dùng một dịch vụ lab có phản hồi xác định, quan sát payload ở listener, hoặc counter/capture đúng điểm để kết luận. Timeout UDP có thể là drop hoặc đơn giản server không trả lời.

Không quét một dải port UDP thật để học điểm này. Một listener lab trên một port đã biết đủ cho phép so sánh.

### Ghi tuple và đường thực

Mỗi phép thử nên ghi source IP, destination IP, protocol, source/destination port khi cần, interface và thời điểm. Ghi đó là kết nối mới hay một socket đang được tái sử dụng.

Nếu test qua bastion/proxy, ghi phần kết nối mà firewall đang xét. Một yêu cầu từ laptop có thể trở thành kết nối mới từ proxy tới backend.

## 11. Lab cô lập cho nguồn, port, protocol và đường interface

### Vì sao dùng nft trong namespace?

UFW quản lý cả trạng thái rule và file cấu hình dùng chung của hệ thống. Chỉ thêm `ip netns exec` trước UFW không tự tách mọi file cấu hình, lock và vòng đời quản lý của nó.

Lab này dùng nft trực tiếp trong namespace mới để học điều kiện packet. Nó không ghi vào cấu hình UFW hoặc bật nftables.service trên host. Nếu muốn thực hành UFW có áp rule thật, dùng VM riêng với baseline và console đã chuẩn bị.

Network namespace tách network stack, route, socket và firewall rule, nhưng vẫn dùng kernel chung. Cần máy lab có quyền phù hợp; nếu môi trường không cho tạo namespace, không vượt giới hạn và không thay bằng thao tác trên host. [Phạm vi network namespace](https://man7.org/linux/man-pages/man7/network_namespaces.7.html).

### Sơ đồ hai đường

```text
svc-client                                svc-server

c-admin 192.0.2.10/24  ─── veth ─── s-admin 192.0.2.20/24
        192.0.2.11/24
        (IP phụ cho ca sai nguồn)

c-other 198.51.100.10/24 ── veth ── s-other 198.51.100.20/24
```

Cả hai namespace không có default route và không nối mạng thật. Server có listener TCP 8080, TCP 8081 và UDP 8080. Policy lab chỉ cho TCP 8080 với source .10 qua s-admin tới .20.

Ca “đường khác” thay đồng thời source/destination/interface theo topology. Nó chứng minh đường khác không được cấp bởi policy kết hợp, chưa phải phép chứng minh riêng một trường interface trong khi giữ mọi trường khác giống hệt. Không diễn giải rộng hơn dữ kiện.

### Chuẩn bị công cụ và tên

Cần `iproute2`, `nftables` và `netcat-openbsd` trên Ubuntu thực hành. Xem phiên bản và trợ giúp cục bộ; các biến thể netcat khác có cú pháp khác.

Kiểm tra:

```bash
ip netns list
ip link show
nft --version
nc -h
```

Nếu tên `svc-client`, `svc-server` hoặc các interface host sắp tạo đã tồn tại, không dùng lại/xóa chúng. Chọn một bộ tên mới nhất quán hoặc dùng VM lab mới. Bài giả định chưa có tài nguyên mang các tên đó.

### Tạo network stack

Chạy từng bước, dừng nếu có lỗi:

```bash
sudo ip netns add svc-client
sudo ip netns add svc-server

sudo ip link add svc-ca type veth peer name svc-sa
sudo ip link set svc-ca netns svc-client
sudo ip link set svc-sa netns svc-server

sudo ip link add svc-co type veth peer name svc-so
sudo ip link set svc-co netns svc-client
sudo ip link set svc-so netns svc-server

sudo ip -n svc-client link set svc-ca name c-admin
sudo ip -n svc-server link set svc-sa name s-admin
sudo ip -n svc-client link set svc-co name c-other
sudo ip -n svc-server link set svc-so name s-other

sudo ip -n svc-client address add 192.0.2.10/24 dev c-admin
sudo ip -n svc-client address add 192.0.2.11/24 dev c-admin
sudo ip -n svc-server address add 192.0.2.20/24 dev s-admin

sudo ip -n svc-client address add 198.51.100.10/24 dev c-other
sudo ip -n svc-server address add 198.51.100.20/24 dev s-other

sudo ip -n svc-client link set lo up
sudo ip -n svc-server link set lo up
sudo ip -n svc-client link set c-admin up
sudo ip -n svc-client link set c-other up
sudo ip -n svc-server link set s-admin up
sudo ip -n svc-server link set s-other up
```

Không di chuyển interface vật lý, không thêm veth vào bridge host và không bật forwarding của host. Nếu tạo một phần rồi lỗi, kiểm kê những gì thuộc lượt lab này trước khi tiếp tục; không chạy lại bỏ qua lỗi tồn tại.

Kiểm tra:

```bash
sudo ip -n svc-client -br address
sudo ip -n svc-server -br address
sudo ip -n svc-client route
sudo ip -n svc-server route
sudo ip netns exec svc-server nft list ruleset
```

Ruleset namespace server mới dự kiến rỗng. Nếu thấy rule không biết nguồn gốc, dừng thay vì flush.

### Mở listener

Terminal A:

```bash
sudo ip netns exec svc-server nc -4 -lk 8080
```

Terminal B:

```bash
sudo ip netns exec svc-server nc -4 -lk 8081
```

Terminal C:

```bash
sudo ip netns exec svc-server nc -4 -u -lk 8080
```

Giữ ba terminal. Đây là listener nhận dữ liệu lab, không phải SSH/web server. Chúng không có authentication; đừng mở trên interface thật của host.

Terminal D điều khiển:

```bash
sudo ip netns exec svc-server ss -lntup
sudo ip netns exec svc-client nc -4 -zv -w 2 192.0.2.20 8080
sudo ip netns exec svc-client nc -4 -zv -w 2 192.0.2.20 8081
sudo ip netns exec svc-client nc -4 -zv -w 2 198.51.100.20 8080
sudo ip netns exec svc-client nc -4 -s 192.0.2.11 \
  -zv -w 2 192.0.2.20 8080
```

Các ca TCP cần pass trước firewall. Kiểm tra UDP bằng payload không nhạy cảm:

```bash
printf 'udp-baseline-lab\n' |
  sudo ip netns exec svc-client nc -4 -u -w 1 192.0.2.20 8080
```

Terminal C cần nhìn thấy payload. Client UDP tự thoát không đủ chứng minh, nên quan sát ở phía nhận là phần bắt buộc của baseline.

Nếu baseline không đạt, sửa listener/link/route trong lab trước khi nạp policy. Không dùng kết quả baseline hỏng làm ca firewall thành công.

## 12. Nạp policy và kiểm chứng từng điều kiện

### Diễn đạt rule tương ứng

Rule nft lab:

```nft
iifname "s-admin" ip saddr 192.0.2.10 ip daddr 192.0.2.20 tcp dport 8080 counter accept
```

Cùng yêu cầu theo UFW có hình thức:

```bash
sudo ufw --dry-run allow in on s-admin proto tcp \
  from 192.0.2.10 to 192.0.2.20 port 8080
```

Lệnh UFW trên chỉ là preview cách diễn đạt. Không bỏ dry-run để áp lên host, vì `s-admin` thuộc namespace lab và UFW host không phải owner của nó.

### Table lab hoàn chỉnh

Bản lab giữ loopback và established/related, thêm một allow hẹp, rồi các counter chẩn đoán trước drop:

```bash
sudo ip netns exec svc-server nft -c -f - <<'NFT'
table inet service_scope_lab {
    chain service_input {
        type filter hook input priority 0; policy drop;

        iifname "lo" counter accept
        ct state established,related counter accept

        iifname "s-admin" ip saddr 192.0.2.10 ip daddr 192.0.2.20 tcp dport 8080 counter accept

        ip saddr 192.0.2.11 tcp dport 8080 counter drop
        tcp dport 8081 counter drop
        udp dport 8080 counter drop
        iifname "s-other" counter drop
        counter drop
    }
}
NFT
```

`-c` kiểm tra mà chưa áp. Dấu nháy heredoc giữ nội dung khỏi Bash mở rộng. Nếu check lỗi, dừng để đọc nguyên nhân; không bỏ check và thử nạp ngẫu nhiên.

Các rule drop chẩn đoán giúp nhìn lý do các ca lab đi tới vị trí nào. Chúng không phải mọi thành phần cần có cho policy production; lab này chưa mở ICMPv6/DHCP/DNS/SSH và không nối mạng thật.

Khi check thành công, nạp đúng nội dung đó bằng cùng lệnh `nft -f -`, bỏ duy nhất `-c`. Chỉ thực hiện một lần trên table mới của lab, rồi xem:

```bash
sudo ip netns exec svc-server nft -a list table inet service_scope_lab
```

Bản nạp có thể dùng cách copy lại nguyên heredoc vừa kiểm tra và thay phần lệnh. Không dùng `flush ruleset` để tránh lỗi table đã tồn tại; nếu cần làm lại, xác định tài nguyên lab trước.

### Ca dương

```bash
sudo ip netns exec svc-client nc -4 -s 192.0.2.10 \
  -zv -w 2 192.0.2.20 8080
```

Kết nối mới dự kiến pass. Source được chỉ rõ để không phụ thuộc việc kernel chọn IP nào trong hai địa chỉ c-admin.

Đọc lại chain và đối chiếu counter allow. Nhiều packet cho một lần connect là bình thường; established rule có thể đếm phần sau của luồng.

### Ca sai source

```bash
sudo ip netns exec svc-client nc -4 -s 192.0.2.11 \
  -zv -w 2 192.0.2.20 8080
```

Dự kiến timeout và counter cho source .11 tăng. Listener vẫn tồn tại và baseline .11 đã pass, nên có dữ kiện tốt hơn một lỗi connect đơn lẻ.

Không kết luận rule nguồn tương đương authentication. Hai IP trong cùng namespace chỉ là cách tạo ca lab có thể kiểm soát.

### Ca sai port

```bash
sudo ip netns exec svc-client nc -4 -s 192.0.2.10 \
  -zv -w 2 192.0.2.20 8081
```

Dự kiến timeout, counter TCP 8081 tăng. Terminal B vẫn listen nên đây không phải ca “port đóng vì thiếu process”.

Ca này giữ source, destination và đường admin, thay port. Nó kiểm chứng một chiều điều kiện rõ hơn test nhiều trường cùng thay.

### Ca sai protocol

```bash
printf 'udp-after-policy-lab\n' |
  sudo ip netns exec svc-client nc -4 -u -w 1 192.0.2.20 8080

sudo ip netns exec svc-server nft list chain inet service_scope_lab service_input
```

Terminal C dự kiến không nhận payload mới, counter UDP 8080 tăng. Không dùng exit status client UDP một mình để nói PASS/FAIL.

Việc TCP 8080 được allow không cho phép UDP 8080 trong policy này. Đây là lý do cần protocol rõ, kể cả khi cùng số port.

### Ca đường interface khác

```bash
sudo ip netns exec svc-client nc -4 -s 198.51.100.10 \
  -zv -w 2 198.51.100.20 8080
```

Dự kiến timeout, counter `s-other` tăng cho packet phù hợp. Policy kết hợp không cấp đường đó.

Ở ca này, source, destination và interface cùng khác ca dương. Kết quả không cho biết riêng trường nào đủ gây fail nếu các trường còn lại được thay lại. Báo cáo cần giữ giới hạn đó.

Nếu cần chứng minh riêng interface trong nghiên cứu sâu hơn, xây topology/policy-route và kiểm soát reverse-path filtering/đường trả lời trước. Không đổi route hay sysctl của host để tạo một phép thử nhanh.

### Listener và loopback

Sau các ca âm:

```bash
sudo ip netns exec svc-server ss -lntup
```

Ba listener vẫn có thể tồn tại. Firewall điều khiển đường truy cập, không tự tắt process.

Một kết nối từ server tới localhost có thể được allow bởi rule loopback, không đại diện đường client. Cũng không dùng kết quả localhost để suy firewall đã mở đúng interface cho client.

### Những gì chưa kiểm chứng

Lab chưa thử IPv6, port công bố container, UFW persistence hoặc firewall mạng ngoài host. Các điều kiện source/interface chỉ được kiểm trong topology đã vẽ.

Không cần thêm những tính năng đó để gọi phần lab cơ bản hoàn thành. Ghi phần chưa thử và thiết kế bài kiểm riêng nếu công việc thật cần.


## 13. Kiểm thử UFW trên VM riêng

Phần này là lựa chọn khi mục tiêu thực hành gồm cả quản lý UFW, thay vì chỉ hiểu điều kiện packet. Dùng một Ubuntu VM riêng, có console, UFW là owner đã xác định và không chứa workload/container cần giữ.

Không lấy namespace lab ở phần trước làm VM UFW. File cấu hình UFW và boot service cần một môi trường quản lý riêng để kết quả rõ ràng.

### Điều kiện đầu vào phải được cung cấp

Trước thao tác ghi, điền bảng:

```text
VM server:
IP đích server thật:
Interface nhận thật:
Client hợp lệ và IP server thấy:
Client không thuộc phạm vi:
Port/protocol của listener:
Default incoming và các rule nền:
Đường console/rollback:
```

Không có client ngoài phạm vi thì chỉ kiểm dương, chưa chứng minh được hạn chế nguồn. Không có console/khôi phục thì không đổi policy đường quản trị trong bài.

UFW đang inactive có thể lưu rule nhưng chưa enforce theo trạng thái đó. Bài không cung cấp một chuỗi enable tổng quát, vì baseline và đường quản trị cần do môi trường lab chuẩn bị.

### Preview và thêm một rule có mục đích

Ví dụ dữ liệu đã điền là `192.0.2.10 → 192.0.2.20 TCP 8080` qua `enp1s0`. Preview trước:

```bash
sudo ufw --dry-run allow in on enp1s0 proto tcp \
  from 192.0.2.10 to 192.0.2.20 port 8080 \
  comment 'APP lab co gioi han'
```

Đọc output đúng protocol, source, destination và interface. Preview không thử ứng dụng và không xác định rule cũ đang che rule mới.

Khi VM lab được phép áp, dùng cùng câu lệnh bỏ dry-run:

```bash
sudo ufw allow in on enp1s0 proto tcp \
  from 192.0.2.10 to 192.0.2.20 port 8080 \
  comment 'APP lab co gioi han'

sudo ufw status numbered
sudo ufw status verbose
```

Các địa chỉ/interface phải đã thay thành giá trị thật, không dùng nguyên ví dụ nếu VM khác topology.

### Kiểm tra toàn bộ điều kiện

Dùng listener được chuẩn bị trên VM, thử kết nối mới từ client hợp lệ và một client ngoài scope. Ghi cả source server thấy và IP đích thực.

Nếu client sai vẫn pass, kiểm tra default policy, allow rộng, profile ứng dụng, IPv6 và đường proxy/NAT. Đừng chèn deny ở vị trí ngẫu nhiên để ép một lần test fail.

Nếu client đúng fail, xác minh listener/route/đường trả lời và counter/log. Đừng mở thành Anywhere như bước đầu tiên; làm vậy có thể che lỗi điều kiện mà không giải thích nó.

### Kết thúc rule lab

Khi bài lab kết thúc và rule đó không được giữ theo yêu cầu, preview gỡ đúng đặc tả:

```bash
sudo ufw --dry-run delete allow in on enp1s0 proto tcp \
  from 192.0.2.10 to 192.0.2.20 port 8080
```

Sau khi đối chiếu đúng rule lab, thực hiện cùng thao tác không dry-run và xem lại status. Nếu dùng số thứ tự, lấy số mới từ trạng thái hiện tại; số cũ có thể đã đổi.

Không reset VM firewall để gỡ một rule dịch vụ. Nếu policy baseline cần được trả về theo snapshot lab, dùng quy trình khôi phục của lab đó và xác minh.

## 14. Những tình huống làm rule đúng cú pháp nhưng sai mục tiêu

### Source IP không phải nguồn kỳ vọng

NAT hoặc proxy có thể làm source tới server khác laptop. Một VPN có split tunneling có thể khiến lần truy cập này đi đường public thay vì tunnel.

Xác định đường thật trước khi mở thêm subnet. Với nguồn đã bị NAT chung, allow một IP có phạm vi người dùng lớn hơn một thiết bị; ghi rõ trong đánh giá.

### Đích trên host khác IP public

Một VM sau cloud NAT có thể nhận packet tới IP private, dù client dùng IP public. Rule `to PUBLIC_IP` ở host có thể không khớp.

Ngược lại, một host có nhiều IP public có thể cần giới hạn đúng IP dịch vụ. Không chọn `to any` chỉ vì chưa biết địa chỉ nào xuất hiện tại hook.

### Runtime container đổi đường packet

Port được runtime công bố có thể qua DNAT rồi forward tới container. Rule host incoming không bảo đảm áp lên đường đó.

Docker có tài liệu riêng về tương tác firewall/UFW và backend. Kiểm tra runtime, network mode và điểm tích hợp được hỗ trợ; không sửa các chain do runtime tạo hoặc tắt tính năng quản lý rule mà chưa có thiết kế thay thế. [Packet filtering và firewall trong Docker](https://docs.docker.com/engine/network/packet-filtering-firewalls/).

Không tổng quát thành “UFW không bao giờ bảo vệ được container”. Cần chọn đúng chính sách, điểm thực thi và cách tích hợp cho kiến trúc thật.

### Có accept nhưng chain khác drop

nftables có thể có nhiều base chain cùng hook. Accept tại một base chain không mặc định bỏ qua chain khác; packet vẫn có thể bị drop tiếp.

Không tạo một table mới accept rộng để “ghi đè” mọi owner. Đọc toàn đường, priority và source cấu hình. Một rule trong manager A không đại diện tổng hợp mọi manager.

### Rule out khác rule in

Nếu host là client gửi HTTPS ra ngoài, destination port 443 nằm trên kết nối outgoing. Mở 443 incoming trên host không giải quyết đúng chiều.

Tương tự, phản hồi của một kết nối incoming có port đảo chiều và thường dựa vào stateful baseline. Không mở dải source/client port động cho mọi nguồn như cách sửa trả lời.

### Policy ứng dụng vẫn có thể từ chối

TCP pass nhưng HTTP 403, SSH publickey denied hoặc database auth failure là những kết quả đã vượt lớp thiết lập TCP ở mức khác nhau. Firewall allow không cấp tài khoản.

Không tắt authentication/TLS để biến một ca mạng thành công. Chọn tiêu chí riêng: TCP pass, protocol handshake pass và quyền nghiệp vụ pass.

## 15. Chẩn đoán bằng chứng theo thứ tự

### Bước 1 — Xác nhận máy, namespace và địa chỉ

Ghi hostname, network namespace/container và IP thực. Một `ss` trên host có thể không thấy listener container; một `nft` trên namespace khác có thể không thấy rule đang thử.

Trong lab, giữ nguyên prefix `ip netns exec svc-server` cho quan sát rule và socket server. Không bỏ prefix rồi suy rằng chúng đã biến mất.

### Bước 2 — Kiểm tra listener và baseline

Listener có đúng protocol và bind không? Một listener TCP không phải listener UDP. Một process chỉ listen localhost không nhận remote chỉ nhờ firewall allow.

Nếu test localhost được nhưng remote fail, điều đó chỉ giúp khoanh vùng. Xem bind/interface, route, policy host và firewall bên ngoài.

### Bước 3 — Xác định packet tới điểm lọc chưa

Counter tại rule hoặc một capture hẹp đúng interface có thể giúp. Capture thấy packet tới không có nghĩa packet đã qua mọi rule hoặc tới ứng dụng; nó có thể bị drop sau vị trí capture.

Nếu packet chưa tới, xem DNS, route, security group, VPN và lớp mạng trước host. Thêm allow host không chữa đường bị chặn ở phía trước.

### Bước 4 — So từng điều kiện, đừng so mỗi port

Đối chiếu source, destination, protocol, port, direction, interface và family. Kiểm tra source port chỉ khi chính sách thật có yêu cầu đó.

Một typo prefix hoặc tên interface có thể làm một rule không khớp hoàn toàn. Không bỏ từng điều kiện trên hệ thật rồi giữ phiên bản rộng nhất chỉ vì nó làm test pass.

Trong lab có thể tạo các ca thay một trường để học. Trong production cần kế hoạch thay đổi, scope và rollback phù hợp.

### Bước 5 — Đọc thứ tự và các rule rộng

Rule allow rộng, profile, port range hoặc ngoại lệ IPv6 có thể làm nguồn ngoài phạm vi vẫn pass. Rule deny trước có thể làm nguồn đúng fail.

Xem view chi tiết của owner và backend khi output status không đủ. Không kết luận một dòng “ALLOW” là toàn bộ policy.

### Bước 6 — Tạo kết nối mới

Dừng/restart riêng client test hoặc dùng một phiên mới phù hợp. Session ứng dụng, ControlMaster hoặc connection pool có thể tái dùng đường established.

Không flush mọi state hoặc restart toàn host chỉ để tạo một lần connect mới. Lab netcat theo từng lệnh đã tạo các kết nối riêng có scope nhỏ.

### Bước 7 — Kiểm tra hai chiều và lớp ứng dụng

Nếu SYN tới và được allow nhưng client vẫn không hoàn tất, xem SYN-ACK/đường trả lời, route bất đối xứng và output policy. Nếu TCP đã pass, chuyển sang kiểm tra protocol/authentication đúng lớp.

Không gọi mọi timeout là firewall drop. Nó cũng có thể do server không phản hồi, mất route trả lời, packet loss hoặc một lớp ngoài host.

### Bảng triệu chứng

| Quan sát | Điều cần phân biệt |
|---|---|
| `Connection refused` | Không listener, reject/reset, thành phần trung gian từ chối |
| Timeout | Drop, route/đường trả lời, peer không phản hồi |
| UDP client không báo lỗi | Có thể chỉ đã gửi; cần bằng chứng nhận/phản hồi |
| IP hợp lệ vẫn fail | Điều kiện khác sai, deny trước, bind, lớp ngoài host |
| IP ngoài scope vẫn pass | Allow rộng, default allow, IPv6, proxy/NAT, luồng cũ |
| Rule interface counter 0 | Sai đường/interface/namespace, bị chặn trước, không có packet mới |
| IPv4 pass, hostname fail | Có thể DNS chọn IPv6 hoặc địa chỉ khác |
| Profile allow nhưng port mới fail | Profile không theo cấu hình daemon |
| Rule biến mất sau reload | Thay runtime sai owner hoặc không lưu đúng nguồn |

Bảng chỉ định hướng điều tra. Một thông báo đơn lẻ hiếm khi đủ chứng minh rule nào chịu trách nhiệm.

## 16. Ghi nhận và quản lý vòng đời rule

### Nội dung cần lưu cùng thay đổi

Một rule nên có yêu cầu bằng lời, owner, phạm vi, lý do chọn port/protocol/source/interface và thời hạn nếu là ngoại lệ tạm.

Ghi cả thứ chưa cho phép. Ví dụ: “TCP 8080 từ IP quản trị qua mạng admin; UDP 8080 và mạng khác không thuộc phạm vi”. Điều này giúp ca âm có tiêu chí rõ.

Không dùng comment như nơi lưu secret, ticket nhạy cảm đầy đủ hoặc private topology không cần thiết. Comment hỗ trợ đọc, còn hệ quản trị thay đổi giữ bằng chứng phù hợp.

### Kiểm chứng sau reload hoặc reboot theo phạm vi

Rule runtime đúng chưa chắc bền vững nếu áp sai nguồn của manager. Với UFW, kiểm tra trạng thái do nó quản lý và workflow lưu/enable của môi trường. Với nft trực tiếp, xác định file/unit nạp riêng.

Không tự enable một dịch vụ nftables song song để lưu bản lab. Lab namespace không cần persistence.

Nếu có yêu cầu kiểm thử reboot, làm trên VM lab hoặc môi trường có cửa sổ bảo trì, ghi rõ nguồn cấu hình và so lại ca dương/âm. Không suy kết quả chỉ từ việc command trước reboot đã thành công.

### Tránh tích lũy ngoại lệ

Rule tạm quên gỡ có thể làm policy rộng dần. Khi dịch vụ đổi port, chuyển IP hoặc ngừng sử dụng, review cả rule cũ lẫn profile/IPv6 liên quan.

Không thêm một rule mới cho mỗi lần lỗi mà không biết rule nào còn cần. Inventory và cleanup có owner giúp giảm mâu thuẫn thứ tự và phạm vi.

Việc thu hẹp nên kèm phép thử mới từ nguồn hợp lệ và ngoài scope, giữ khả năng rollback. Không đánh giá chỉ bằng số dòng ruleset đã ít đi.

## 17. Kết thúc namespace lab

### Dừng tác vụ trước

Quay lại ba terminal listener, dùng Ctrl+C để dừng đúng netcat. Dừng client/capture/monitor còn mở của bài.

Kiểm tra PID trong hai namespace:

```bash
sudo ip netns pids svc-client
sudo ip netns pids svc-server
```

Nếu còn PID, xem nó thuộc tác vụ nào trước khi dừng. Không dùng killall hoặc xóa namespace người khác để “giải phóng tên”.

Namespace đang được process tham chiếu có thể còn sống sau khi xóa tên. Vì vậy dừng tác vụ lab là phần của quy trình kết thúc, không chỉ dọn một dòng trong danh sách.

### Dọn đúng tài nguyên

Chỉ khi đã xác minh hai tên thuộc lần lab này và không còn tác vụ cần giữ:

```bash
sudo ip netns delete svc-client
sudo ip netns delete svc-server
ip netns list
```

Veth và rule trong stack lab được giải phóng theo vòng đời tài nguyên khi không còn tham chiếu. Không cần `nft flush ruleset` trên host hoặc `ufw reset`.

Nếu một bước setup từng thất bại và còn veth ở host, xác định đúng tên/owner của phần lab đó trước khi xóa riêng. Không xóa mọi veth vì container/hypervisor khác cũng dùng loại thiết bị này.

### Mẫu báo cáo thực hành

```text
Máy / kernel / công cụ:
Owner firewall của môi trường:
Dịch vụ và listener thực:
Nguồn, đích, protocol, port:
Interface và chiều:
IPv4/IPv6 được kiểm:
Rule hoặc preview đã dùng:
Default policy và các ngoại lệ liên quan:
Baseline trước rule:
Ca dương:
Ca sai source:
Ca sai port:
Ca sai protocol:
Ca đường khác:
Bằng chứng counter/log/ứng dụng:
Giới hạn kết luận:
Tài nguyên đã dừng/dọn:
```

Không ghi PASS cho ca chưa chạy. Nếu chỉ phân tích dry-run UFW và thực hành nft namespace, ghi rõ hai phạm vi đó; không báo “đã cấu hình UFW host” vì bài chưa làm việc ấy.


## 18. Câu hỏi và tình huống tự kiểm tra

Tự mô tả rule bằng lời, nêu dữ kiện thiếu và chọn phép kiểm trước khi đọc phần đối chiếu.

### Đề bài

**1. Chỉ biết tên dịch vụ.** Yêu cầu ghi “mở database cho ứng dụng”. Chưa có protocol, port, nguồn, interface và vị trí database. Có nên chọn port phổ biến rồi allow từ Anywhere không? Cần hoàn thiện thông tin nào?

**2. Nhầm source port.** Client dùng `192.0.2.10:54000` kết nối server `192.0.2.20:2222`. Rule chỉ cho `from 192.0.2.10 port 2222`. Vì sao client không khớp như người viết dự định?

**3. TCP và UDP cùng số.** Rule chỉ cho TCP 8080. Listener UDP 8080 không nhận dữ liệu. Có đủ căn cứ nói firewall hỏng hoặc phải mở cả hai protocol cho mọi dịch vụ không?

**4. Profile sau đổi port.** sshd đã chuyển sang TCP 2222. Profile OpenSSH trên máy vẫn mô tả TCP 22. Việc allow profile chứng minh được điều gì về port 2222?

**5. IP quản trị sau NAT.** Laptop có IP private `10.1.2.3` nhưng server ngoài mạng thấy IP NAT public. Rule from `10.1.2.3` không có counter. Trước khi sửa, cần xác minh gì?

**6. Rule hẹp mới, rule rộng cũ.** Đã có allow TCP 2222 từ Anywhere. Thêm rule allow chỉ IP quản trị rồi test từ IP đó thành công. Có thể kết luận chỉ IP quản trị truy cập được chưa?

**7. Interface sai.** Rule dùng `in on eth0` nhưng packet sau VPN đi vào `wg0`. Vì sao đúng source/port vẫn không đủ khớp?

**8. Đích public và đích host.** Client gọi IP public cloud, nhưng packet tới VM đã DNAT sang IP private. Rule host to IP public không khớp. Phải dùng địa chỉ nào để diễn đạt điều kiện tại điểm lọc?

**9. Default incoming allow.** Thêm một allow TCP 8080 từ một host. Người quản trị cho rằng các host khác mặc nhiên bị chặn. Điều kiện nền nào chưa được xét?

**10. IPv6 ngoài dự kiến.** IPv4 quản trị chỉ cho một IP, nhưng còn allow TCP 2222 IPv6 từ Anywhere. Có thể nói dịch vụ đã giới hạn theo một máy quản trị không?

**11. Localhost thành công.** Curl localhost trả kết quả, nhưng client LAN không connect được. Phép thử localhost đã chứng minh đến đâu?

**12. UDP không báo lỗi.** Netcat UDP kết thúc status 0 nhưng không có payload tại server. Có thể gọi ca test thành công không? Cần bằng chứng gì?

**13. Container public port.** UFW deny host incoming port X, nhưng container publish port X vẫn truy cập được. Cần kiểm tra đường nào trước khi thêm nhiều deny nữa?

**14. Session SSH cũ.** Sau khi thu hẹp rule, terminal SSH cũ còn hoạt động. Có thể đóng console và coi thay đổi hoàn tất không?

**15. Rule out bị bỏ quên.** Host không gửi HTTPS tới server đối tác. Một người mở incoming 443. Vì sao cần xem direction trước khi áp?

**16. Source cùng subnet.** Chỉ một host `192.0.2.10` được cấp quyền, nhưng rule dùng `192.0.2.0/24`. Chính sách đã rộng hơn ở điểm nào? Source IP có thay authentication người dùng được không?

**17. Số thứ tự đổi.** Bạn đọc status numbered rồi xóa rule 3. Tiếp tục xóa rule 4 theo ảnh chụp cũ. Rủi ro là gì và bước nào cần làm lại?

**18. Một rule đầy đủ.** Viết preview UFW cho TCP 8443 từ `192.0.2.10` tới `192.0.2.20` qua `enp1s0`, incoming. Có cần giới hạn source port không nếu yêu cầu không nêu?

**19. Ca interface thay nhiều trường.** Lab test từ c-other làm thay source, destination và interface cùng lúc, kết quả fail. Có thể khẳng định chỉ riêng interface đã gây fail không?

**20. Kế hoạch kiểm dương không có kiểm âm.** Một đề xuất chỉ ghi “kết nối từ IP quản trị phải pass”. Còn thiếu phép kiểm gì để đánh giá mục tiêu giới hạn truy cập?

### Đối chiếu

**1.** Không chọn port theo phỏng đoán. Xác định listener thực, protocol/cổng, ai kết nối, source server thấy, địa chỉ đích, vị trí host/container và interface/chiều. Hoàn thiện policy rồi preview và test.

**2.** Port 2222 trong source clause là port của client, trong khi client đang dùng 54000. Yêu cầu thông thường cần destination port 2222; không buộc source port cố định nếu không có lý do kỹ thuật rõ.

**3.** Chưa đủ. Hai protocol khác nhau; mở TCP không mở UDP. Chỉ mở UDP khi ứng dụng thật cần và theo cùng nguyên tắc source/destination/interface phù hợp.

**4.** Không chứng minh port 2222 đã được allow. Profile mô tả dữ liệu của nó, không tự theo listener. Review profile hoặc dùng rule số cổng đúng theo workflow quản lý.

**5.** Xác minh source IP thực tại hook/server và đường NAT/VPN. Nếu allow IP NAT dùng chung, ghi rõ phạm vi nhiều client có thể cùng xuất hiện dưới IP đó.

**6.** Chưa. Rule rộng cũ vẫn có thể cho mọi nguồn vào và che lỗi của rule hẹp. Cần thu hẹp toàn chính sách và test từ nguồn ngoài scope, cả IPv4/IPv6 liên quan.

**7.** Các điều kiện là đồng thời; sai interface không khớp dù source/port đúng. Dùng interface thực của lớp packet đang xét, không đoán theo card vật lý.

**8.** Dùng địa chỉ đích packet có tại điểm rule được áp. Việc client dùng IP public và host thấy IP private là hai quan sát ở hai điểm khác nhau.

**9.** Allow hẹp không tạo deny cho phần còn lại khi baseline cho phép hoặc còn ngoại lệ khác. Cần review default policy và rule tổng thể, không tự đổi mặc định trên host đang dùng mà chưa có kế hoạch.

**10.** Chưa. Có thể còn một đường IPv6 rộng. Ghi policy dual-stack, nguồn IPv6 hợp lệ và thử đúng địa chỉ/họ IP.

**11.** Ứng dụng có thể hoạt động trên đường loopback; chưa chứng minh bind/route/firewall cho client LAN. Đường loopback có policy riêng.

**12.** Không. Cần nhận payload/phản hồi phù hợp hoặc bằng chứng counter/capture ở đúng điểm. UDP không có handshake giống TCP để suy port mở chỉ từ việc gửi.

**13.** Xem DNAT, forward, network mode và policy của runtime. Một port publish không nhất thiết đi qua local input như listener host.

**14.** Không. State established có thể giữ session cũ. Thử một kết nối SSH mới từ nguồn hợp lệ trước khi đóng các kênh phục hồi.

**15.** Host đang là client tạo outgoing tới remote destination port 443; incoming allow trên host không sửa đúng chiều. Còn cần xét phản hồi stateful và đường mạng.

**16.** `/24` cho cả tập địa chỉ subnet khớp, rộng hơn một IP. Source IP là điều kiện mạng; vẫn cần authentication và quyền ứng dụng phù hợp.

**17.** Các rule sau có thể được đánh số lại, dẫn tới xóa nhầm. Đọc lại status numbered sau mỗi thay đổi, hoặc gỡ bằng đặc tả đầy đủ đã đối chiếu.

**18.** Preview:

```bash
sudo ufw --dry-run allow in on enp1s0 proto tcp \
  from 192.0.2.10 to 192.0.2.20 port 8443
```

Không thêm source port khi yêu cầu không cần. Trước khi áp thật vẫn cần baseline, owner, các allow rộng và khả năng phục hồi.

**19.** Không. Ca đó chỉ chứng minh tổ hợp đường khác không được cho phép. Muốn cô lập riêng interface cần thiết kế điều kiện test và đường trả lời tương ứng, không suy vượt dữ kiện.

**20.** Cần nguồn không được phép, protocol/port ngoài scope, đường interface khác khi có, IPv6 và việc không có rule rộng che giới hạn. Ca âm phải có baseline thích hợp để thất bại có ý nghĩa.

## 19. Cách áp dụng vào công việc hằng ngày

Mỗi lần cho phép một dịch vụ, bắt đầu từ listener và một câu chính sách có đủ chiều, protocol/cổng, nguồn, đích và đường interface cần thiết. Dùng preview để review cú pháp, rồi kiểm thử chính sách tổng thể bằng kết nối mới.

Giữ phạm vi đủ cho yêu cầu, theo dõi cả IPv4/IPv6 và các biến đổi NAT/proxy/container. Một allow hẹp cần đi cùng việc review rule rộng cũ; một ca test pass cần đi cùng ca ngoài phạm vi và bằng chứng đúng lớp.

Kết quả đáng tin là có thể giải thích chính xác ai được kết nối tới đâu qua đường nào, vì sao những đường còn lại không được cấp và cấu hình nào sẽ duy trì quyết định đó sau thay đổi hệ thống.
