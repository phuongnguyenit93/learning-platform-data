# Quản lý IPv6, SLAAC, DHCPv6 và link-local theo nhu cầu

Một giao diện Ubuntu có thể đồng thời mang địa chỉ IPv4, IPv6 link-local, địa chỉ IPv6 tĩnh, địa chỉ SLAAC và địa chỉ do DHCPv6 cấp. Vì thế, chỉ nhìn một khóa `dhcp6` hoặc một dòng địa chỉ chưa đủ để biết máy đang dùng chính sách nào.

Bài này thuộc phần **Cấu hình Netplan** của module **OPERATING_SYSTEM_LINUX**, lấy Ubuntu làm môi trường quản trị máy trạm và máy chủ. Mục tiêu là chọn đúng cơ chế IPv6 theo nhu cầu, viết cấu hình Netplan phù hợp, kiểm tra nguồn của địa chỉ, route và DNS, rồi áp dụng có phương án khôi phục. Phạm vi là máy **host**; cấu hình router, phát RA và DHCPv6 Prefix Delegation cần một thiết kế riêng.

## 1. Xác định nhu cầu trước khi bật hoặc tắt

Đừng bắt đầu bằng câu “tắt IPv6 cho đỡ lỗi”. Hãy chuyển yêu cầu thành các câu hỏi cụ thể:

- Máy cần truy cập mạng IPv6 ngoài liên kết hay chỉ giao tiếp cùng link?
- Địa chỉ cần ổn định để cung cấp dịch vụ hay có thể tự sinh theo prefix?
- Router có phát RA không, nội dung RA là gì?
- Có DHCPv6 server không, nó cấp địa chỉ hay chỉ cấp thông tin bổ sung?
- DNS đến từ RA, DHCPv6, cấu hình tĩnh hay kết nối khác?
- Có ứng dụng, cluster, VPN hoặc đường quản trị nào phụ thuộc IPv6 không?
- Chính sách cần hạn chế IPv6 trên một giao diện hay vô hiệu hóa cả ngăn xếp của hệ điều hành?

Ví dụ, yêu cầu “không lấy IPv6 tự động trên card lưu trữ” có thể được thực hiện bằng cách không nhận RA/DHCPv6 ở card đó, trong khi giữ link-local nếu hệ thống cần. Nó khác với yêu cầu “chỉ cho phép IPv4 trên card này”, và khác nữa với vô hiệu hóa IPv6 toàn máy.

Mỗi lựa chọn phải có tiêu chí kiểm chứng. “Không có địa chỉ ngoài link-local”, “không có default route IPv6”, “không hỏi DNS được quảng bá trên link này” là ba tiêu chí khác nhau, cần ba loại bằng chứng.

## 2. Các thành phần thường bị nhầm lẫn

### 2.1. Phạm vi địa chỉ

| Dạng | Ví dụ minh họa | Cách hiểu |
| --- | --- | --- |
| Loopback | `::1` | Liên lạc với chính máy; thuộc giao diện loopback |
| Link-local | `fe80::1234` | Có ý nghĩa trên một liên kết, cần biết giao diện |
| Unicast ngoài link | `2001:db8:23::20/64` trong tài liệu | Cần prefix được cấp và định tuyến phù hợp |
| Unique Local Address | Địa chỉ thuộc vùng ULA được tổ chức quy hoạch | Dùng trong phạm vi định tuyến nội bộ; không tự có đường ra Internet |

Vùng link-local được nhận diện bằng `fe80::/10`; đừng suy rằng mọi địa chỉ bắt đầu bằng `fe` đều là cùng một loại. Router không chuyển tiếp gói có nguồn hoặc đích link-local sang link khác. `::1` cũng không đại diện cho địa chỉ của card Ethernet. Tham khảo [kiến trúc địa chỉ IPv6, RFC 4291](https://www.rfc-editor.org/rfc/rfc4291.html).

Các địa chỉ `2001:db8::/32` trong bài là địa chỉ dành cho tài liệu, không phải địa chỉ Internet được cấp để triển khai. Bạn phải dùng prefix thật đã được cấp trong lab hoặc mạng được phép quản trị. Xem [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849.html).

Có địa chỉ mà lệnh hiển thị với `scope global` chưa chứng minh nó được định tuyến toàn cầu. Trạng thái scope trên host, kế hoạch địa chỉ của tổ chức và khả năng kết nối thực tế là các thông tin cần đối chiếu.

### 2.2. Link-local không cần DHCPv6 hay router Internet

Một card có thể có địa chỉ `fe80::...` dù không có DHCPv6 server và chưa nhận prefix để tạo địa chỉ ngoài link. Link-local hỗ trợ các hoạt động trên liên kết, gồm nhiều trao đổi Neighbor Discovery.

Cùng một địa chỉ link-local có thể xuất hiện ở các link khác nhau. Khi hỏi một đích link-local, cần chỉ rõ giao diện hoặc zone, ví dụ:

~~~bash
ping -6 -c 3 -I enp1s0 fe80::1
~~~

Lệnh chỉ có ý nghĩa nếu `fe80::1` thực sự là peer được phép thử trên link `enp1s0`. Không có một thiết bị mặc định luôn dùng địa chỉ đó. Một cách biểu diễn thường gặp khác là `fe80::1%enp1s0`, nhưng cú pháp zone được hỗ trợ tùy công cụ. Tham khảo [ping với đích IPv6 link-local](https://man7.org/linux/man-pages/man8/ping.8.html).

Link-local dùng được không chứng minh máy có đường IPv6 đến mạng khác. Ngược lại, thấy default route có next hop `fe80::...` là tình huống bình thường: router ở cùng link có thể dùng địa chỉ link-local làm next hop cho lưu lượng đi xa.

### 2.3. RA và SLAAC làm những việc gì?

Router Advertisement, viết tắt RA, là một loại thông điệp của Neighbor Discovery. Nó có thể mang thông tin router, prefix và thời hạn; host dùng dữ liệu phù hợp để hình thành cấu hình. Router Solicitation là cách host yêu cầu router quảng bá sớm hơn, thay vì chỉ chờ quảng bá định kỳ.

SLAAC là cơ chế host tự tạo địa chỉ từ prefix được quảng bá cùng thông tin cục bộ. Trong mạng Ethernet SLAAC thông thường, prefix `/64` là trường hợp thực hành phổ biến. Không thay `/64` bằng một prefix khác chỉ để giống IPv4 subnetting mà chưa xét cơ chế cấp địa chỉ.

Các thông tin trong RA cần đọc riêng:

| Thông tin | Câu hỏi |
| --- | --- |
| A của Prefix Information | Prefix này có được dùng để tự tạo địa chỉ SLAAC không? |
| L của Prefix Information | Prefix này có được coi là on-link theo quảng bá không? |
| M | Router thông báo có cấu hình địa chỉ được quản lý qua DHCPv6 không? |
| O | Router thông báo có thông tin cấu hình bổ sung qua DHCPv6 không? |
| Router Lifetime | Router có được dùng làm default router trong khoảng thời gian tương ứng không? |

A và L gắn với prefix; M và O không phải một công tắc duy nhất thay thế chúng. Một RA có thể cho phép SLAAC đồng thời báo có DHCPv6. Router Lifetime bằng 0 cũng không đồng nghĩa mọi tùy chọn khác trong RA đều vô nghĩa. Xem [Neighbor Discovery, RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html).

### 2.4. Stateful và stateless DHCPv6

| Cơ chế | Có cấp địa chỉ cho host trong tình huống này? | Vai trò ví dụ |
| --- | --- | --- |
| SLAAC | Host tự tạo từ prefix RA | Địa chỉ cho máy trạm |
| Stateless DHCPv6 | Không cấp địa chỉ | Bổ sung DNS hoặc thông tin khác |
| Stateful DHCPv6 | Có thể cấp địa chỉ | Quản lý địa chỉ qua server |
| Cấu hình tĩnh | Người quản trị khai báo | Địa chỉ dịch vụ đã được cấp |

DHCPv6 có thể tồn tại cùng SLAAC. Trong mô hình host thông thường của bài, đừng chờ DHCPv6 cấp default gateway giống DHCPv4: default router thường được học qua RA hoặc được khai báo bằng route tĩnh. Có lease địa chỉ DHCPv6 chưa chứng minh có route mặc định.

DHCPv6 dùng định danh như DUID và IAID trong quá trình quản lý cấp phát; đừng mặc định mọi reservation đều chỉ dựa trên MAC giống một cấu hình DHCPv4 quen thuộc. Khi nhân bản máy ảo, cần tuân thủ quy trình định danh của image và DHCP server. Bài này không hướng dẫn thay định danh hoặc xóa lease để thử nghiệm. Tham khảo [DHCPv6, RFC 9915](https://www.rfc-editor.org/rfc/rfc9915.html).

### 2.5. DNS là một nguồn thông tin riêng

RA có thể quảng bá Recursive DNS Server qua RDNSS và danh sách tìm kiếm tên qua DNSSL. Vì vậy, không dùng DHCPv6 vẫn có thể nhận DNS tự động. Xem [tùy chọn DNS trong RA, RFC 8106](https://www.rfc-editor.org/rfc/rfc8106.html).

Cần tách:

- Cách máy lấy **địa chỉ của chính nó**.
- Cách máy lấy **địa chỉ DNS server**.
- Cách máy tìm **đường đến DNS server**.
- Loại bản ghi DNS mà ứng dụng cần.

DNS server liên lạc qua IPv4 vẫn có thể trả bản ghi AAAA. DNS server liên lạc qua IPv6 vẫn có thể trả bản ghi A. Nhận một bản ghi AAAA không chứng minh máy đã kết nối thành công đến địa chỉ IPv6 ấy.

## 3. Điều kiện lab và quan sát trước thay đổi

### 3.1. Dữ kiện dùng trong các ví dụ

Các hồ sơ cấu hình ở phần sau là **các ca độc lập**, không áp dụng nối tiếp và không ghép tất cả vào một tệp.

| Thuộc tính | Giả định |
| --- | --- |
| Máy | Ubuntu host, có sudo và Netplan |
| Giao diện | `enp1s0`, phải đổi theo máy thật |
| Backend ví dụ | systemd-networkd, khai báo renderer networkd |
| DNS ví dụ | systemd-resolved đang hoạt động |
| Prefix tài liệu | `2001:db8:23::/64` |
| Địa chỉ tĩnh minh họa | `2001:db8:23::20/64` |
| Gateway tĩnh minh họa | `2001:db8:23::1` trên cùng link |
| DNS minh họa | `2001:db8:23::53` |
| Tên lab | `api.lab.example.test`, phải có bản ghi thật trong lab |
| Cứu hộ | Console máy ảo hoặc kênh độc lập đã thử đăng nhập |

Nếu lab dùng RA, người dựng phải chuẩn bị router quảng bá đúng prefix, cờ và lifetime của ca. Nếu dùng DHCPv6, phải có server/relay thích hợp và pool đúng. Bài không tự tạo router hoặc DNS server cho bạn, cũng không cung cấp đầu ra đã chạy thành công.

Không thay cấu hình mạng làm việc bằng địa chỉ tài liệu. Trên máy desktop dùng NetworkManager, giữ backend đang quản lý và đối chiếu hỗ trợ của phiên bản cài đặt. Không chạy cả hai backend tranh quản lý cùng một giao diện.

### 3.2. Ghi nhận địa chỉ, route, DNS và backend

~~~bash
ip -br link
ip -br address
ip -6 address show dev enp1s0
ip -6 route show
ip -6 rule show
ip -6 neigh show dev enp1s0
sudo netplan get
sudo netplan get ethernets.enp1s0
systemctl is-active systemd-networkd
systemctl is-active NetworkManager
systemctl is-active systemd-resolved
resolvectl status enp1s0
~~~

Đọc kết quả theo câu hỏi, không chỉ chụp một màn hình. Địa chỉ nào là link-local, địa chỉ nào có lifetime, có default route không, DNS từ link nào, giao diện có carrier hay không?

`netplan get` hiển thị YAML hợp nhất, không phải bản sao đầy đủ của runtime. Khi có nhiều nguồn, cần xác định tệp nào sở hữu chính sách của giao diện; đừng tạo thêm tệp mới để đoán rằng nó sẽ xóa cấu hình cũ. Tham khảo [netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Nếu máy đang SSH bằng IPv6, việc thay chính sách này có thể cắt đường điều khiển. Ghi địa chỉ peer, route trả về và chuẩn bị console trước. Kết nối IPv4 còn dùng được chỉ là một đường quan sát khác, không chứng minh thay đổi IPv6 đã đúng.

## 4. Chọn các khóa theo từng nguồn cấu hình

| Khóa Netplan | Vai trò ngắn gọn |
| --- | --- |
| `dhcp6` | Chính sách DHCPv6 của định nghĩa mạng |
| `accept-ra` | Chính sách nhận Router Advertisement |
| `link-local` | Các họ địa chỉ link-local được cấu hình |
| `addresses` | Địa chỉ tĩnh, gồm cả IPv4 hoặc IPv6 |
| `routes` | Route khai báo tĩnh |
| `nameservers` | DNS và domain khai báo tĩnh |

Không có một khóa nào trong bảng tự thay thế mọi khóa còn lại. Đặc biệt, bỏ DHCPv6 không tự bỏ SLAAC, RA, link-local hay địa chỉ tĩnh. `link-local: []` loại cả IPv4 link-local lẫn IPv6 link-local khỏi chính sách đó. Tham khảo [các thuộc tính Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

Nếu để `accept-ra` không khai báo, hành vi còn phụ thuộc mặc định của host/backend. Với một yêu cầu học tập cần kết quả rõ, hãy khai báo chính sách RA có chủ đích và kiểm tra runtime.

Backend có thể dùng client RA trong user space. Với networkd, RA còn có thể kích hoạt client DHCPv6 theo cờ quảng bá; do đó không dùng riêng một dòng `dhcp6: false` làm bằng chứng rằng máy không thể gửi DHCPv6 trong mọi tổ hợp backend/phiên bản. Khi yêu cầu là cấm hoàn toàn một loại trao đổi, phải kiểm tra cấu hình backend sinh ra và lưu lượng tương ứng. Xem [IPv6AcceptRA và DHCPv6Client của systemd-networkd](https://www.freedesktop.org/software/systemd/man/latest/systemd.network.html).

### 4.1. Hồ sơ A — Nhận IPv6 tự động theo RA của mạng

Đây là cấu hình ứng viên cho một lab IPv6 tự động, không dùng IPv4:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      dhcp6: true
      accept-ra: true
      link-local:
        - ipv6
~~~

Việc bật DHCPv6 trong hồ sơ tự động cho phép Netplan/backend vận hành theo cơ chế tự cấu hình của mạng; không có nghĩa host luôn nhận một địa chỉ DHCPv6 thay cho SLAAC. Trong một môi trường IPv6-only, cần bảo đảm định nghĩa mạng thực sự đưa giao diện lên, thay vì chỉ thêm accept-ra rồi giả định mọi việc đã hoàn tất.

Cùng ứng viên này được thử trong **ba lab độc lập** có router/server chuẩn bị khác nhau:

| Lab | Dữ liệu hạ tầng | Kết quả cần tìm |
| --- | --- | --- |
| A1 | RA có prefix cho SLAAC, A=1, M=0, O=0; có RDNSS nếu muốn DNS từ RA | Link-local, địa chỉ SLAAC, router mặc định nếu lifetime phù hợp; không đòi lease địa chỉ DHCPv6 |
| A2 | RA cho SLAAC, A=1, M=0, O=1; có DHCPv6 cấp thông tin | Địa chỉ từ SLAAC; thông tin bổ sung từ DHCPv6 theo hỗ trợ backend |
| A3 | RA có M=1; DHCPv6 server cấp địa chỉ; A=0 trên prefix nếu lab muốn không tạo địa chỉ SLAAC | Địa chỉ DHCPv6; default router vẫn cần nguồn RA/route thích hợp |

A1 không cần server DHCPv6 chỉ để tạo địa chỉ SLAAC. A2 có thể dùng DHCPv6 mà không có lease địa chỉ. A3 muốn hạn chế địa chỉ SLAAC phải xét A của prefix, không chỉ M. Nếu router quảng bá nhiều prefix, cần xem từng prefix riêng.

Các dòng YAML không tự cấu hình router hoặc thay cờ RA. Nếu lab A3 vẫn quảng bá A=1, việc host có cả địa chỉ SLAAC và DHCPv6 có thể phù hợp dữ kiện. Đừng xóa một địa chỉ chỉ vì bạn chờ máy “chỉ có một IPv6”.

Với DNS qua RDNSS, kiểm tra khả năng chuyển thông tin từ RA đến resolver của đúng phiên bản Ubuntu/backend. Không tự cài thêm một daemon DNS/RA để sửa một kết quả chưa được chẩn đoán. Địa chỉ SLAAC xuất hiện chưa chứng minh DNS đã được sử dụng.

### 4.2. Hồ sơ B — IPv6 tĩnh, không lấy thêm cấu hình từ RA/DHCPv6

Giả sử địa chỉ, prefix, gateway và DNS đã được cấp cho lab; gateway thuộc cùng link:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local:
        - ipv6
      addresses:
        - "2001:db8:23::20/64"
      routes:
        - to: default
          via: "2001:db8:23::1"
      nameservers:
        addresses:
          - "2001:db8:23::53"
        search:
          - lab.example.test
~~~

Dấu ngoặc kép giúp đọc rõ chuỗi IPv6 trong YAML. Route mặc định khai báo tường minh vì hồ sơ này không dựa vào RA để học router. Giữ link-local là bình thường với IPv6 tĩnh; địa chỉ tĩnh không làm nhu cầu Neighbor Discovery tự biến mất. Các mẫu địa chỉ và route có thể đối chiếu với [ví dụ Netplan](https://netplan.readthedocs.io/en/stable/examples/).

Nếu hạ tầng cấp gateway link-local thay cho gateway ngoài link-local, route vẫn phải gắn với đúng giao diện. Trong khối routes của giao diện, next hop như `fe80::1` được hiểu với ngữ cảnh giao diện đó; ở lệnh kiểm tra runtime phải chỉ rõ dev/zone khi cần. Chỉ dùng gateway thật được cấp, không mặc định router luôn mang `fe80::1`.

Khai báo địa chỉ tĩnh không tự loại các địa chỉ đã khai báo ở nguồn khác. Đọc kết quả hợp nhất trước áp dụng để bảo đảm không còn địa chỉ, route hoặc DNS ngoài kế hoạch. Địa chỉ tĩnh cũng phải được quản lý tránh trùng; DAD không thay thế việc cấp phát địa chỉ.

### 4.3. Hồ sơ C — IPv4 theo DHCP, IPv6 chỉ dùng link-local

Lab này có DHCPv4 hoạt động và yêu cầu giữ IPv6 cùng link nhưng không nhận cấu hình IPv6 ngoài link:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp6: false
      accept-ra: false
      link-local:
        - ipv6
~~~

Trong giả định không có địa chỉ/route IPv6 tĩnh, không có nguồn khác tác động, bạn cần thấy IPv4 theo kế hoạch và địa chỉ IPv6 link-local trên enp1s0. Không mong có địa chỉ SLAAC, địa chỉ DHCPv6 hay default route IPv6 học từ RA.

Nếu vẫn thấy địa chỉ ngoài link-local, trước tiên kiểm tra nguồn tĩnh, nguồn hợp nhất và trạng thái cũ của backend. Đừng kết luận link-local “đã biến thành global”. Nếu một công cụ khác đang thêm địa chỉ, phải giải quyết quyền sở hữu cấu hình.

Đây không phải chính sách tắt IPv6 toàn máy. Loopback hoặc các giao diện khác vẫn có thể dùng IPv6; link-local trên chính card này là mục tiêu được giữ.

### 4.4. Hồ sơ D — Hạn chế cấu hình IPv6 trên giao diện được chọn

Lab IPv4 qua DHCP, không cần IPv6 trên enp1s0:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
      dhcp6: false
      accept-ra: false
      link-local: []
~~~

Để đạt mục tiêu, còn phải bảo đảm nguồn hợp nhất không có địa chỉ, route hoặc DNS IPv6 tĩnh dành cho card này. Kiểm tra sau áp dụng rằng không còn địa chỉ IPv6 ngoài dự kiến trên enp1s0 và không có route IPv6 qua nó.

Hồ sơ này kiểm soát cấu hình của một giao diện trong phạm vi Netplan/backend. Nó không tuyên bố module IPv6 bị gỡ khỏi kernel, mọi socket IPv6 bị vô hiệu hóa hay các giao diện khác đã được thay đổi. Nếu yêu cầu chính thức là vô hiệu hóa ngăn xếp toàn hệ thống, đó là thay đổi phạm vi rộng hơn, cần xem cả loopback, container, VPN, công cụ quản lý và ứng dụng.

Không dùng `link-local: [ipv4]` chỉ vì bạn muốn IPv4 qua DHCP. IPv4 link-local và DHCPv4 là hai cơ chế khác nhau. Nếu chỉ cần tắt IPv6 link-local mà vẫn muốn IPv4 link-local, phải nêu yêu cầu đó riêng.

### 4.5. Không sao chép hồ sơ networkd sang mọi desktop

NetworkManager có mô hình IPv6 riêng gồm các phương thức như automatic, manual, link-local hoặc disabled. Các phương thức này không thể suy chỉ từ tên một khóa trong YAML. Netplan dịch cấu hình sang backend và sự hỗ trợ tùy phiên bản.

Khi dùng NetworkManager, giữ renderer hiện hành, đọc profile được sinh và trạng thái đang hoạt động bằng công cụ của NetworkManager; kiểm tra đúng giao diện và kết nối. Đừng bật thêm networkd để “bổ sung SLAAC”. Tham khảo [thuộc tính IPv6 của NetworkManager](https://www.networkmanager.dev/docs/api/latest/settings-ipv6.html).

Một bài kiểm tra tốt so sánh ý định, cấu hình sinh ra và runtime. Nếu phiên bản không hỗ trợ một tổ hợp, ghi rõ giới hạn và chọn cách được môi trường hỗ trợ, thay vì tiếp tục áp dụng bằng một backend khác chưa được chuẩn bị.

## 5. Địa chỉ ổn định, địa chỉ tạm và thời hạn

### 5.1. Một giao diện có nhiều địa chỉ có thể là bình thường

Máy trạm có thể cần một địa chỉ ổn định theo prefix và thêm địa chỉ tạm cho kết nối đi ra. Một máy chủ có thể cần địa chỉ dịch vụ được cấp ổn định. Hãy chọn theo cách sử dụng và yêu cầu quản lý, thay vì coi số lượng địa chỉ lớn hơn một là lỗi.

SLAAC gồm cả kiểm tra địa chỉ trùng và quản lý lifetime. Một địa chỉ có thể còn hợp lệ nhưng không còn preferred để khởi tạo kết nối mới. Xem [SLAAC và vòng đời địa chỉ, RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html).

Địa chỉ có lifetime giảm dần không nhất thiết là lease DHCPv6. SLAAC cũng có lifetime từ RA. Cờ dynamic trong đầu ra ip cũng không đủ để chứng minh nguồn là DHCPv6. Cần kết hợp log/backend và dữ liệu của hạ tầng.

### 5.2. Stable privacy khác địa chỉ tạm luân phiên

Hai mục tiêu khác nhau:

- **Sinh định danh ổn định theo ngữ cảnh:** tránh suy trực tiếp định danh từ MAC, nhưng vẫn có tính ổn định phù hợp.
- **Địa chỉ tạm:** thay đổi theo thời gian để giảm khả năng liên kết các hoạt động từ một địa chỉ kéo dài.

Netplan có các khóa `ipv6-address-generation` và `ipv6-privacy` cho các khía cạnh liên quan; không coi hai khóa là đồng nghĩa hoặc áp dụng tùy ý lên mọi backend. Trong generator networkd hiện hành, các lựa chọn được chuyển thành các thiết lập về token và privacy khác nhau. Xem [mã nguồn generator networkd của Netplan](https://github.com/canonical/netplan/blob/main/src/networkd.c).

Về mục đích giao thức, địa chỉ tạm của SLAAC được mô tả trong [RFC 8981](https://www.rfc-editor.org/rfc/rfc8981.html). Nó không phải VPN, không che toàn bộ danh tính người dùng và không thay thế firewall. Cũng không nên lấy một địa chỉ tạm làm bản ghi cố định cho dịch vụ khi nó có thể đổi theo vòng đời.

Bài thực hành cơ bản giữ chính sách sinh địa chỉ của môi trường. Nếu bài toán yêu cầu thay privacy, hãy bổ sung tiêu chí chọn địa chỉ nguồn cho kết nối đi ra và tính ổn định của địa chỉ cung cấp dịch vụ; kiểm tra bằng route lookup và ứng dụng thực tế.

### 5.3. Không bỏ DAD để che lỗi cấp phát

Các trạng thái quan trọng trong `ip -6 address`:

| Trạng thái hoặc trường | Cách tiếp cận |
| --- | --- |
| `tentative` | Địa chỉ đang trong giai đoạn kiểm tra; quan sát tiếp và xem log nếu kéo dài |
| `dadfailed` | Kiểm tra trùng đã thất bại; điều tra địa chỉ và môi trường |
| `deprecated` | Địa chỉ không còn preferred; xem lifetime và nguồn cập nhật |
| `temporary` | Địa chỉ tạm; đối chiếu với chính sách privacy |
| `valid_lft`, `preferred_lft` | Theo dõi thời gian hợp lệ và được ưu tiên |

Nếu dadfailed, kiểm tra cấp phát tĩnh, máy ảo được clone, cấu hình trùng và tính đúng của mô hình mạng. Không tắt Duplicate Address Detection để ép dùng một địa chỉ trùng. Chi tiết các cờ và lifetime có trong [ip address](https://man7.org/linux/man-pages/man8/ip-address.8.html).

## 6. Kiểm chứng IPv6 theo từng lớp

### 6.1. Địa chỉ và nguồn hình thành

~~~bash
ip -6 address show dev enp1s0
ip -6 address show dev enp1s0 scope link
ip -6 address show dev enp1s0 scope global
~~~

Ghi lại địa chỉ/prefix, scope, cờ và lifetime. Với lab nhận tự động, đối chiếu prefix từ router và dữ liệu lease của backend. Với cấu hình tĩnh, đối chiếu địa chỉ được cấp. Không suy nguồn chỉ từ hình dạng cuối địa chỉ.

Nếu cần quan sát thay đổi theo thời gian, chạy lệnh hiển thị lại sau một khoảng phù hợp và đọc log cùng thời điểm. Không flush địa chỉ để ép tái cấu hình trên đường SSH duy nhất. Một lần flush có thể làm bạn mất liên lạc và còn làm mất bằng chứng ban đầu.

### 6.2. Route, địa chỉ nguồn và neighbor

~~~bash
ip -6 route show
ip -6 rule show
ip -6 route get 2001:db8:99::10
ip -6 neigh show dev enp1s0
~~~

Đích `2001:db8:99::10` chỉ dùng minh họa việc tra cứu route ngoài prefix. `ip route get` không gửi gói đến đích; nhìn thấy kết quả chưa chứng minh đích tồn tại. Với phép thử liên lạc thật, thay bằng đích IPv6 hợp lệ do lab cung cấp. Chi tiết tra cứu có trong [ip route](https://man7.org/linux/man-pages/man8/ip-route.8.html).

Đọc ít nhất ba trường: route dùng link nào, next hop nào và địa chỉ nguồn nào. Nếu máy có nhiều địa chỉ, địa chỉ ứng dụng dùng đi ra có thể khác địa chỉ bạn vừa xem đầu tiên trong ip address.

Bảng neighbor phục vụ liên lạc với peer hoặc router trên link, không phải danh sách mọi máy IPv6 trên Internet. Một mục FAILED sau phép thử cần dẫn đến kiểm tra link, VLAN, Neighbor Discovery và lọc gói. Không khẳng định router chết chỉ vì chưa có mục neighbor trước khi có lưu lượng phù hợp.

### 6.3. Kiểm tra link-local trước, rồi đích ngoài link

Nếu router lab có địa chỉ link-local đã biết:

~~~bash
ping -6 -c 3 -I enp1s0 fe80::1
~~~

Sau đó dùng một địa chỉ ngoài link thật của lab để kiểm tra riêng đường IPv6. Ping thành công cho biết ICMP Echo đi và về trong điều kiện đó; nó chưa chứng minh cổng dịch vụ hay DNS hoạt động. Ping thất bại cũng có thể do chính sách không trả Echo.

Với IPv6, đừng chặn toàn bộ ICMPv6 để xử lý một sự cố. Neighbor Discovery, xử lý lỗi và Path MTU Discovery cần các thông điệp phù hợp; chính sách lọc phải xét chức năng, loại và phạm vi. Tham khảo [khuyến nghị lọc ICMPv6, RFC 4890](https://www.rfc-editor.org/rfc/rfc4890.html).

Nếu gói nhỏ dùng được nhưng một kết nối ứng dụng bị treo khi truyền dữ liệu, ngoài route và firewall cổng còn cần xem MTU/Packet Too Big. Không tùy ý hạ MTU mọi card hoặc tắt cơ chế giao thức trước khi tìm bằng chứng.

### 6.4. DNS hiện hành và hành vi ứng dụng

Trong lab dùng systemd-resolved:

~~~bash
resolvectl status enp1s0
resolvectl query api.lab.example.test
resolvectl query api
getent ahosts api.lab.example.test
~~~

Trạng thái cho biết DNS và domain hiện hành theo link, query kiểm tra đường phân giải qua resolver đó. Nếu chỉ hỏi tên ngắn, kết quả còn phụ thuộc search domain và đường phân giải. Tham khảo [resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

`getent` đi qua NSS của hệ thống; kết quả có thể đến từ hosts hoặc nguồn khác. Nếu cần chứng minh DNS trên mạng trả lời, dùng phép hỏi phù hợp đến DNS lab hoặc quan sát đường resolver, không lấy riêng kết quả getent làm bằng chứng. Xem [getent](https://man7.org/linux/man-pages/man1/getent.1.html).

Máy dual stack cần phép kiểm tra theo họ giao thức. Ứng dụng truy cập được bằng tên có thể đã dùng IPv4 sau khi IPv6 lỗi; điều đó không chứng minh IPv6 tốt. Ghi rõ địa chỉ đích thực sự và họ giao thức mà công cụ sử dụng. Ngược lại, nhận bản ghi AAAA không bảo đảm có route đến nó.

Đừng sửa trực tiếp resolv.conf hoặc đặt immutable để “chặn DNS IPv6”. Hãy xác định nguồn quản lý và điều chỉnh ở nguồn ấy. Khi yêu cầu là không dùng DNS từ RA nhưng vẫn nhận router/prefix RA, cần lựa chọn override được phiên bản/backend hỗ trợ thay vì tắt cả RA rồi làm mất default route.

### 6.5. Bằng chứng về RA và DHCPv6

Với networkd, có thể đọc:

~~~bash
networkctl status enp1s0
journalctl -b -u systemd-networkd --no-pager -n 100
~~~

Đọc log theo thời điểm thay đổi và tên giao diện. Tùy phiên bản, mức chi tiết có thể chưa đủ để kết luận nguồn địa chỉ. Khi đó đối chiếu cấu hình backend sinh ra, dữ liệu phía router/DHCPv6 và, trong lab được phép, quan sát gói trên đúng giao diện.

Không chỉ nhìn “đã nhận RA”. Cần biết RA có prefix, cờ và lifetime gì; không chỉ nhìn “DHCPv6 server hoạt động” mà phải biết host có nhận đúng thông tin không. Mỗi phần có thể hoạt động trong khi phần khác còn thiếu.

Đừng chạy thêm dhclient hay một client DHCP khác song song chỉ để tạo lease thử khi networkd/NetworkManager đang sở hữu giao diện. Bạn có thể tạo một nguồn cấu hình cạnh tranh và làm khó việc giải thích kết quả.

## 7. Quan hệ với kernel: quan sát trước, tránh hai nơi tranh cấu hình

Một số giá trị hữu ích để đọc trên máy Linux:

~~~bash
sysctl net.ipv6.conf.enp1s0.disable_ipv6
sysctl net.ipv6.conf.enp1s0.accept_ra
sysctl net.ipv6.conf.enp1s0.autoconf
sysctl net.ipv6.conf.enp1s0.forwarding
sysctl net.ipv6.conf.all.forwarding
~~~

Đây là các lệnh đọc, không thay đổi cấu hình. Nếu giao diện có tên khác, dùng đúng tên. Giá trị kernel có ý nghĩa trong cơ chế kernel, nhưng backend có thể xử lý một phần ở user space; vì vậy không dùng một sysctl làm kết luận duy nhất về hoạt động của cả hệ thống.

Với kernel, accept_ra liên quan đến trạng thái forwarding; các giá trị 0, 1 và 2 có ý nghĩa khác nhau. Thay đổi disable_ipv6 trên một giao diện có thể loại địa chỉ và route IPv6 của giao diện đó. Đặc biệt, đọc conf.all.disable_ipv6 không phải cách tổng kết đáng tin cậy rằng tất cả giao diện đang vô hiệu hóa IPv6. Xem [tài liệu IP sysctl của kernel Linux](https://docs.kernel.org/networking/ip-sysctl.html).

Networkd sử dụng client RA ở user space, nên giá trị kernel về nhận RA có thể không giống cách người mới đọc từ YAML. Đừng thấy kernel accept_ra bằng 0 rồi lập tức ghi một giá trị khác để “sửa” khi backend đã xử lý RA. Hãy đọc cấu hình quản lý và runtime cùng nhau.

Bài không ghi các sysctl tắt IPv6 toàn máy. Khi có nhu cầu chính thức ở mức đó, cần một thay đổi riêng có kiểm kê phụ thuộc và phương án phục hồi. Thêm cùng lúc YAML, sysctl, tùy chọn boot và chỉnh profile bằng tay sẽ làm khó xác định nguồn nào thực sự quyết định kết quả.

## 8. Áp dụng một hồ sơ có thể khôi phục

### 8.1. Chọn nguồn và điểm quay lại

Xác định tệp đang sở hữu cấu hình và công cụ quản lý nó. Nếu image do cloud-init hoặc công cụ cấu hình sinh nguồn, tuân thủ vòng đời của nguồn quản lý; chỉnh tệp sinh ra có thể không tồn tại qua lần tạo lại. Tham khảo [cấu hình mạng cloud-init](https://docs.cloud-init.io/en/latest/reference/network-config.html).

Các lệnh sau dành cho Bash trên Ubuntu, giả sử `/etc/netplan/50-lab.yaml` đã tồn tại và là tệp duy nhất trong phạm vi sửa:

~~~bash
NETPLAN_FILE=/etc/netplan/50-lab.yaml

sudo test -f "$NETPLAN_FILE"
sudo install -d -m 0700 /root/netplan-ipv6-backups
BACKUP_DIR=$(sudo mktemp -d /root/netplan-ipv6-backups/change.XXXXXXXX)
BACKUP_FILE="$BACKUP_DIR/50-lab.yaml.before"

sudo cp -a -- "$NETPLAN_FILE" "$BACKUP_FILE"
sudo cmp -- "$NETPLAN_FILE" "$BACKUP_FILE"
printf 'Backup file: %s\n' "$BACKUP_FILE"
~~~

Thực hiện từng bước và dừng nếu lỗi. Ghi đường backup thật vào kế hoạch để console khác có thể dùng; biến shell không tự có sau đăng nhập mới. Lưu cả hiện trạng địa chỉ, route, DNS và dữ kiện quản trị trước thay đổi.

Nếu phải sửa nhiều nguồn, sao lưu và lập hành động đảo ngược cho từng tệp. Backup không được nằm trong các thư mục nguồn với tên khiến Netplan đọc thêm nó như một cấu hình. Quyền nguồn và bản sao cần hạn chế vì có thể chứa thông tin nhạy cảm.

### 8.2. Sửa, xem hợp nhất và sinh cấu hình

~~~bash
sudoedit "$NETPLAN_FILE"
sudo chown root:root "$NETPLAN_FILE"
sudo chmod 0600 "$NETPLAN_FILE"
sudo diff -u -- "$BACKUP_FILE" "$NETPLAN_FILE"
sudo netplan get ethernets.enp1s0
sudo netplan generate
~~~

Chỉ áp dụng **một hồ sơ đã chọn**, giữ phần cấu hình khác cần cho máy. Đọc diff: có vô tình đổi IPv4, renderer hoặc đường quản trị không? Diff có khác biệt là bình thường sau sửa; phải hiểu khác biệt đó. Quyền root và 0600 theo [khuyến nghị bảo vệ YAML Netplan](https://netplan.readthedocs.io/en/stable/security/).

Netplan có cơ chế hợp nhất nguồn; scalar và sequence không được xử lý giống nhau. Sinh thành công chỉ xác nhận bước chuyển cấu hình phù hợp với công cụ, không kiểm tra router/server có thật. Tham khảo [generate và xử lý nhiều tệp](https://netplan.readthedocs.io/en/stable/netplan-generate/).

### 8.3. Thử và xác nhận bằng kết quả thực tế

Từ console hoặc terminal có đường phục hồi độc lập:

~~~bash
sudo netplan try --timeout 240
~~~

Ở phiên khác, kiểm tra địa chỉ, route, DNS và kết nối mới theo tiêu chí của hồ sơ. Nếu yêu cầu giữ IPv4, kiểm tra cả IPv4. Nếu đang thay đường quản trị IPv6, phải thử kết nối mới theo địa chỉ/họ giao thức dự kiến.

Chỉ xác nhận giữ theo prompt khi tiêu chí đạt. Nếu không xác nhận, try có cơ chế hoàn nguyên, nhưng sau timeout/hủy phải kiểm tra kết quả thực tế và nguồn trên đĩa. Không coi cơ chế ấy là bảo đảm tuyệt đối cho mọi thiết bị. Xem [netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/).

### 8.4. Phục hồi khi không đạt

Sau khi lần thử đã kết thúc hoặc được bỏ theo cách hỗ trợ, từ console, gán lại biến bằng đường thật nếu cần rồi:

~~~bash
sudo cp -a -- "$BACKUP_FILE" "$NETPLAN_FILE"
sudo netplan get ethernets.enp1s0
sudo netplan generate
~~~

Đọc kết quả hợp nhất, dừng nếu lỗi. Khi đã đúng điểm quay lại và console vẫn kiểm soát được máy:

~~~bash
sudo netplan apply
~~~

Kiểm chứng lại địa chỉ, route, DNS và kết nối quản trị mới. Nếu tạo thêm tệp trong đợt thay đổi, cần đưa đúng tệp mới ấy ra ngoài nguồn theo kế hoạch; chép lại tệp cũ chưa chắc đủ.

Không reboot khi chưa biết nguồn trên đĩa đang chứa gì. Không dùng ip addr flush hoặc xóa default route để minh họa hoàn tác. Hoàn tác chỉ đạt khi nguồn, runtime và các kiểm tra cần thiết cùng trở về trạng thái tốt.

## 9. Chẩn đoán theo triệu chứng

| Quan sát | Cần kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Chỉ có fe80, chưa có địa chỉ ngoài link | RA có đến không, prefix/A/lifetime, DHCPv6 theo thiết kế, trạng thái link | Xác định nguồn địa chỉ thiếu; không mặc định DHCPv6 hỏng |
| Có địa chỉ DHCPv6 nhưng không ra mạng khác | Default route, RA, Router Lifetime, route tĩnh và đường trả về | Kiểm tra router riêng với lease |
| Có SLAAC lẫn địa chỉ DHCPv6 | A của từng prefix, M và client DHCPv6 | Có thể đúng cấu hình; so với yêu cầu trước khi loại địa chỉ |
| dhcp6 false nhưng vẫn có fe80 | Chính sách link-local | Đây có thể là kết quả bình thường |
| dhcp6 false nhưng vẫn có địa chỉ ngoài link | RA/SLAAC, addresses tĩnh, nguồn khác, runtime cũ | Tìm nguồn thật; đừng coi khóa DHCPv6 là công tắc toàn IPv6 |
| Tắt RA rồi mất default route | Máy trước đó học router qua RA không | Khôi phục RA hoặc lập route tĩnh đúng thiết kế |
| Địa chỉ đúng nhưng neighbor FAILED | Link, VLAN, ND, lọc ICMPv6, gateway thật | Kiểm tra lớp liên kết trước DNS |
| Ping link-local được, ngoài link không được | Route, nguồn, router chuyển tiếp, đường trả về | Kết nối cùng link chưa chứng minh định tuyến xa |
| Đi địa chỉ số được nhưng tên không được | DNS hiện hành, RDNSS/DHCPv6/tĩnh, route đến DNS | Tách lỗi phân giải khỏi lỗi truyền IPv6 |
| DNS tự động xuất hiện dù không dùng DHCPv6 | RDNSS, DHCPv4, VPN hoặc nguồn khác | Đối chiếu per-link và nguồn cấu hình |
| Thấy dadfailed | Địa chỉ trùng, clone, cấp phát và log | Sửa nguyên nhân trùng; không bỏ DAD |
| Có địa chỉ deprecated | Preferred lifetime, quảng bá cập nhật, thay prefix | Kiểm tra vòng đời; đừng lập tức xóa mọi địa chỉ |
| Dùng tên được nhưng IPv6 trực tiếp lỗi | Ứng dụng có dùng IPv4 dự phòng không | Thử riêng họ giao thức và xem đích thực tế |
| Hạn chế một card nhưng lo vẫn có ::1 | Phạm vi mục tiêu là card hay toàn máy | Loopback là đối tượng khác; không mở rộng thay đổi tùy tiện |

Với nhu cầu nhận RA nhưng bỏ DNS từ RA, một số phiên bản Netplan hỗ trợ `ra-overrides` trên networkd; tài liệu đánh dấu tính năng từ 1.1. DNS nhận từ DHCPv6 có override riêng. Không dùng override của một nguồn rồi cho rằng mọi nguồn DNS đều bị chặn; khi đồng thời bật DHCPv4 và DHCPv6 với networkd còn phải xét yêu cầu tương thích giữa các override. Đối chiếu phiên bản thực tế trước khi thêm khóa.

Nếu các khóa mới không được hỗ trợ, xử lý thiết kế theo khả năng môi trường hoặc lập thay đổi nâng cấp riêng. Không thêm tệp backend thủ công chồng lên Netplan mà chưa xác định quyền sở hữu và vòng đời.

Khi log chưa đủ kết luận, ghi “chưa xác định nguồn” và thu thập thêm dữ kiện. Một điều tra đúng phải có thể giải thích được cả những phần vẫn hoạt động, ví dụ link-local còn dùng được trong khi thiếu default route.

## 10. Bài thực hành và câu hỏi

### Bài thực hành — Một chính sách, một tập bằng chứng

Chọn **một** trong các ca sau, trong lab có console và hạ tầng tương ứng:

| Ca | Mục tiêu |
| --- | --- |
| Tự động | Nhận SLAAC; DNS và router theo dữ kiện RA/DHCPv6 của lab |
| Tĩnh | Dùng địa chỉ, gateway và DNS đã được cấp, không nhận thêm qua RA/DHCPv6 |
| Link-local | Giữ IPv4 theo kế hoạch và IPv6 chỉ trên link |
| Hạn chế theo card | Giữ IPv4; không cấu hình địa chỉ IPv6 trên card đích |

Trước khi thực hiện:

1. Viết yêu cầu về địa chỉ, router và DNS thành ba dòng riêng.
2. Ghi nguồn cấu hình, backend, phiên bản và topology.
3. Với ca tự động, ghi A/L của prefix, M/O, Router Lifetime và nguồn DNS.
4. Ghi điểm quay lại, backup và đường vào console.

Sau áp dụng thử, thu thập:

1. Cấu hình hợp nhất và kết quả generate.
2. Địa chỉ/prefix, cờ và lifetime trên đúng giao diện.
3. Route lookup đến DNS và một đích ngoài link nếu ca cần.
4. DNS hiện hành, kết quả tên đầy đủ và phép thử ứng dụng phù hợp.
5. Kết nối quản trị mới và quyết định giữ hoặc bỏ.
6. Trạng thái nguồn/runtime sau quyết định.

Không yêu cầu Internet nếu mục tiêu lab không có Internet. Nếu không có router, DHCPv6 hay DNS thực sự, chỉ báo những lớp đã kiểm tra được; không viết đầu ra thành công giả để hoàn thành báo cáo.

### Tình huống A — Không lấy địa chỉ tự động, vẫn giữ cùng link

Máy cần IPv4 qua DHCP và IPv6 link-local để liên lạc cùng link. Không cần SLAAC, DHCPv6 hoặc router IPv6. Không có địa chỉ/route IPv6 tĩnh và không có nguồn khác mâu thuẫn.

Hãy chọn các giá trị cho dhcp4, dhcp6, accept-ra và link-local. Nêu hai loại quan sát cần có sau áp dụng.

### Tình huống B — Stateless DHCPv6

Router quảng bá một prefix /64 có A=1, L=1; M=0, O=1. Router Lifetime dương. Lab có DHCPv6 cấp DNS nhưng không cấp địa chỉ. Host/backend hỗ trợ mô hình này.

Địa chỉ ngoài link của host dự kiến đến từ đâu? Default router đến từ đâu? Không có lease địa chỉ DHCPv6 có đủ để kết luận lab lỗi không?

### Tình huống C — M không thay A

Một RA có M=1 và một prefix A=1. DHCPv6 server cấp một địa chỉ. Host có hai địa chỉ ngoài link, một từ SLAAC và một từ DHCPv6.

Kết quả có mâu thuẫn với dữ kiện không? Nếu yêu cầu chỉ dùng địa chỉ do DHCPv6 quản lý, phải kiểm tra phần cấu hình nào ngoài dhcp6?

### Tình huống D — Có địa chỉ nhưng thiếu router

Một host đã nhận địa chỉ qua DHCPv6. RA hiện không cung cấp default router sử dụng được, và host không có route mặc định tĩnh. Host liên lạc với một số peer trực tiếp được nhưng không đến subnet khác.

Vì sao không nên sửa bằng cách đổi DNS trước? Bằng chứng nào phân biệt vấn đề router với vấn đề tên?

### Tình huống E — Tĩnh chưa có nghĩa duy nhất

Người quản trị thêm một địa chỉ IPv6 vào addresses, đặt dhcp6 false nhưng không xác định chính sách RA. Sau áp dụng, còn một địa chỉ ngoài link khác. Hãy nêu các nguồn có thể tạo ra kết quả ấy và thứ tự kiểm tra hợp lý.

### Tình huống F — Tuyên bố tắt IPv6 toàn máy

Sau khi áp dụng chính sách trên enp1s0, lệnh hiển thị địa chỉ IPv6 ngoài link trên card này không còn kết quả. Người vận hành kết luận toàn máy đã tắt IPv6.

Kết luận thiếu gì? Nếu yêu cầu chỉ là hạn chế card đích, nên báo cáo kết quả thế nào?

## 11. Gợi ý tự đối chiếu

### Đáp án A

Chọn dhcp4 true, dhcp6 false, accept-ra false và link-local chứa ipv6. Kiểm tra IPv4 đúng kế hoạch, IPv6 trên card chỉ còn link-local, không có địa chỉ ngoài link hoặc default route IPv6 qua card ngoài dự kiến. Kiểm tra được peer link-local cần chỉ rõ giao diện.

Không dùng link-local rỗng vì như vậy sẽ loại chính địa chỉ mà yêu cầu muốn giữ. Cũng không dựa riêng dhcp6 false vì còn nguồn RA và tĩnh.

### Đáp án B

Địa chỉ được tự tạo bằng SLAAC từ prefix phù hợp; DHCPv6 bổ sung thông tin như DNS. Router mặc định được học theo RA có điều kiện phù hợp. Không có lease địa chỉ DHCPv6 là điều có thể đúng vì server của ca này không cấp địa chỉ.

Cần kiểm tra DNS thực sự xuất hiện ở resolver, không chỉ xem DHCPv6 trao đổi xong. Default router và DNS có nguồn khác nhau nên phải xác minh riêng.

### Đáp án C

Không mâu thuẫn. M thông báo cơ chế quản lý qua DHCPv6 nhưng không xóa quyền tự tạo địa chỉ từ prefix có A=1. Nếu chỉ muốn địa chỉ DHCPv6, phải xem chính sách RA/SLAAC ở router và host/backend, cùng tất cả prefix được quảng bá; đồng thời vẫn giữ nguồn default router cần thiết.

Không giải quyết bằng tắt toàn bộ RA rồi mặc định DHCPv6 sẽ cung cấp mọi route. Cần một thiết kế đầy đủ về địa chỉ và router.

### Đáp án D

DNS không tạo route đến subnet khác. Dùng route lookup đến một địa chỉ IPv6 số đã biết của đích cần truy cập để xem có đường, next hop và nguồn phù hợp không. Nếu thiếu route/default router, giải quyết lớp đó trước.

Một phép tra cứu tên thành công có thể trả địa chỉ mà host chưa đến được. Peer cùng link dùng được cũng không chứng minh đã có router. Nếu cần đi xa, kiểm tra cả router chuyển tiếp và đường trả về ngoài host.

### Đáp án E

Có thể là địa chỉ SLAAC do RA, địa chỉ tĩnh còn ở nguồn khác, địa chỉ do công cụ khác quản lý hoặc trạng thái cũ chưa được thay thế như dự kiến. Kiểm tra get và các nguồn hợp nhất, backend đang sở hữu, RA và log/runtime.

Không suy từ lifetime hay cờ dynamic rằng địa chỉ chắc chắn là DHCPv6. Khi mục tiêu là tĩnh hoàn toàn, cần khai báo và kiểm chứng chính sách với RA, DHCPv6, link-local và các nguồn tĩnh khác.

### Đáp án F

Chưa biết link-local trên card, loopback, các card khác, VPN/container và trạng thái ngăn xếp. Việc không có địa chỉ ngoài link trên một card không chứng minh toàn máy vô hiệu hóa IPv6.

Nếu phạm vi chỉ là card đích, báo đúng phạm vi: cấu hình nguồn nào đã đổi, card có những địa chỉ/route gì sau áp dụng, các kiểm tra bắt buộc đạt hay chưa. Không mở rộng kết luận thành “IPv6 toàn máy đã tắt”.

## 12. Tiêu chí hoàn thành

Một kết quả thực hành đạt cần giải thích được **nguồn** của từng thành phần, không chỉ có ảnh chụp trạng thái:

| Thành phần | Nội dung cần giải thích |
| --- | --- |
| Địa chỉ | Tĩnh, SLAAC, DHCPv6 hay link-local; prefix và lifetime có hợp lý |
| Router | RA hay route tĩnh; next hop, giao diện và đường trả về |
| DNS | RA, DHCPv6, DHCPv4, tĩnh hoặc nguồn khác; resolver thực sự dùng gì |
| Chính sách | Những cơ chế nào được giữ, những cơ chế nào bị hạn chế, trên giao diện nào |
| An toàn thay đổi | Backup, console, kết quả try, kết quả giữ hoặc phục hồi |
| Giới hạn | Dịch vụ hoặc phép thử nào chưa có điều kiện xác minh |

Lưu cùng báo cáo phiên bản Ubuntu/Netplan và backend để người khác có thể tái hiện đúng môi trường. Nếu cấu hình được công cụ khác sở hữu, ghi cả cách duy trì thay đổi tại nguồn quản lý ấy.

Khi quản trị một máy Ubuntu mới, bắt đầu bằng ba câu hỏi: địa chỉ đến từ đâu, router đến từ đâu và DNS đến từ đâu. Trả lời riêng từng câu giúp chọn đúng chính sách IPv6 và tránh dùng một thao tác tắt rộng để che một sự cố ở một lớp.
