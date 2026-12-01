# Network namespace với interface, địa chỉ và bảng định tuyến riêng

Một container có thể sử dụng địa chỉ IP, cổng và bảng định tuyến riêng dù vẫn chạy trên cùng kernel với máy chủ. Cơ chế tạo ra ranh giới mạng này là **network namespace** của Linux. Mỗi network namespace có network stack riêng, bao gồm thiết bị mạng, địa chỉ, bảng định tuyến, neighbor table và các quy tắc lọc gói tin. Nhờ vậy, nhiều ứng dụng có thể dùng cùng một dải địa chỉ hoặc cùng số cổng mà không trực tiếp xung đột với nhau.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào network namespace: cách tạo không gian mạng, đưa interface vào namespace, gán địa chỉ IP, cấu hình route và kiểm tra đường đi của gói tin. Đây là nền tảng để hiểu cách container runtime kết nối container với bridge, mạng host và các mạng bên ngoài.

## 1. Network namespace cô lập những gì?

Linux namespace tạo ra các góc nhìn tài nguyên riêng cho nhóm tiến trình. Network namespace cô lập các thành phần của network stack, tiêu biểu gồm:

- **Network device:** danh sách interface mà tiến trình trong namespace nhìn thấy, ví dụ loopback, veth hoặc thiết bị Ethernet được đưa vào namespace.
- **Địa chỉ IP và trạng thái interface:** địa chỉ IPv4/IPv6, trạng thái UP/DOWN, MTU và một số thuộc tính của thiết bị.
- **Bảng định tuyến:** các route cục bộ, route đến mạng cụ thể và default route.
- **Neighbor table:** ánh xạ địa chỉ IP sang địa chỉ lớp liên kết như MAC, thường được quản lý qua ARP với IPv4 và Neighbor Discovery với IPv6.
- **Cổng và socket mạng:** không gian cổng TCP/UDP và các socket thuộc network stack của namespace.
- **Firewall và một số tham số mạng:** các quy tắc lọc gói tin cùng những tham số kernel gắn với network namespace.
- **Thông tin mạng hiển thị qua hệ thống:** chẳng hạn nội dung liên quan trong /proc/net và danh sách interface trong /sys/class/net.

Vì mỗi namespace có network stack riêng, hai namespace có thể cùng sử dụng địa chỉ 10.0.0.2 hoặc cùng lắng nghe TCP port 8080 mà không xung đột trực tiếp. Các gói tin và socket của namespace này không tự động xuất hiện trong namespace kia.

Network namespace không tạo ra một kernel mới. Các namespace vẫn dùng chung kernel của máy host; cơ chế namespace chỉ thay đổi góc nhìn và tài nguyên mạng mà tiến trình được phép sử dụng. Những namespace khác như PID, mount, user và UTS có mục đích riêng, có thể kết hợp với network namespace để cô lập container ở nhiều khía cạnh.

## 2. Interface và loopback trong namespace

Một interface là điểm kết nối mà network stack dùng để gửi hoặc nhận gói tin. Interface có thể là thiết bị vật lý, thiết bị ảo hoặc interface logic như bridge. Một network namespace mới thường có interface **lo** (loopback), nhưng interface này ban đầu ở trạng thái DOWN.

Loopback dùng để các tiến trình trong cùng network namespace giao tiếp với chính network stack đó, thường qua địa chỉ 127.0.0.1 trong IPv4 và ::1 trong IPv6. Mỗi namespace có loopback riêng. Vì vậy, địa chỉ 127.0.0.1 bên trong container trỏ về chính container đó, không trỏ trực tiếp về máy host.

Tạo một namespace tên **app-net** và bật loopback:

~~~bash
sudo ip netns add app-net
sudo ip -n app-net link set lo up
~~~

Kiểm tra interface:

~~~bash
sudo ip -n app-net link show
sudo ip -n app-net addr show
~~~

Lệnh **ip netns add** tạo namespace có tên, thường được tham chiếu qua điểm gắn trong /var/run/netns hoặc /run/netns. Lệnh **ip -n app-net** thực hiện thao tác iproute2 trong namespace có tên đó. Nếu chỉ tạo namespace mà chưa đưa interface mạng khác vào, namespace vẫn có loopback nhưng chưa có đường kết nối đến mạng bên ngoài.

Một interface vật lý có thể được chuyển vào network namespace, nhưng khi chuyển, interface đó sẽ biến mất khỏi danh sách interface của namespace cũ và chỉ được quản lý từ namespace mới. Với máy chủ đang vận hành, không nên di chuyển interface đang mang kết nối quản trị hoặc kết nối production nếu chưa có kế hoạch mạng thay thế.

## 3. Veth pair: đường nối giữa hai network namespace

**Veth pair** là một cặp interface Ethernet ảo được nối trực tiếp với nhau như hai đầu của một sợi cáp. Gói tin gửi vào một đầu sẽ xuất hiện ở đầu còn lại. Một đầu có thể nằm trong namespace của container, đầu kia nằm trong namespace của host hoặc được gắn vào một Linux bridge.

Tạo cặp veth:

~~~bash
sudo ip link add veth-app type veth peer name veth-host
~~~

Ngay sau khi tạo, cả hai đầu nằm trong network namespace hiện tại. Đưa một đầu vào namespace:

~~~bash
sudo ip link set veth-app netns app-net
~~~

Từ đây, **veth-app** được nhìn thấy bên trong **app-net**, còn **veth-host** vẫn ở namespace hiện tại. Có thể xác nhận bằng:

~~~bash
sudo ip -n app-net link show
ip link show
~~~

Đưa veth vào namespace không tự gán địa chỉ IP, bật interface hay tạo route. Người vận hành phải cấu hình từng phần. Trạng thái của hai đầu veth có liên quan: nếu một đầu bị xóa, đầu còn lại cũng mất vì chúng là một cặp.

## 4. Gán địa chỉ IP và bật interface

Địa chỉ IP được gán cho interface thuộc network namespace tương ứng. Ví dụ, gán địa chỉ IPv4 cho đầu veth trong namespace:

~~~bash
sudo ip -n app-net addr add 10.10.0.2/24 dev veth-app
sudo ip -n app-net link set veth-app up
sudo ip -n app-net addr show dev veth-app
~~~

Địa chỉ **10.10.0.2/24** cho biết interface sử dụng prefix 24 bit, tương ứng mạng 10.10.0.0/24. Địa chỉ và prefix xác định mạng kết nối trực tiếp mà kernel có thể tạo route tương ứng khi địa chỉ được thêm vào interface.

Có thể gán nhiều địa chỉ cho một interface nếu thiết kế mạng cần. IPv6 cũng được cấu hình riêng:

~~~bash
sudo ip -n app-net -6 addr add 2001:db8:10::2/64 dev veth-app
sudo ip -n app-net -6 addr show dev veth-app
~~~

Dải 2001:db8::/32 dành cho tài liệu và ví dụ, không dùng làm địa chỉ Internet công cộng thực tế.

Các trạng thái cần phân biệt:

- **DOWN:** interface chưa được bật.
- **UP:** interface đã được bật ở cấp quản trị; điều này chưa bảo đảm đường truyền hoặc route hoạt động.
- **LOWER_UP:** lớp liên kết báo có tín hiệu hoặc đầu kết nối tương ứng đã sẵn sàng, tùy loại interface.
- **NO-CARRIER:** thiết bị chưa có tín hiệu liên kết phù hợp.

Một interface ở trạng thái UP nhưng chưa có địa chỉ IP vẫn chưa thể sử dụng địa chỉ đó để giao tiếp ở lớp IP. Ngược lại, gán địa chỉ thành công cũng chưa chứng minh có route đến đích.

## 5. Bảng định tuyến riêng và default route

Mỗi network namespace có bảng định tuyến riêng. Kernel tra bảng này để quyết định gói tin đi qua interface nào và sử dụng next hop nào. Những route thường gặp gồm:

- **Route connected:** route đến mạng được kết nối trực tiếp thông qua interface có địa chỉ thuộc mạng đó.
- **Host route:** route đến một địa chỉ cụ thể, thường có prefix /32 với IPv4 hoặc /128 với IPv6.
- **Default route:** đường đi được chọn khi không có route cụ thể phù hợp hơn.

Xem bảng định tuyến IPv4:

~~~bash
sudo ip -n app-net route show
~~~

Thêm default route qua gateway 10.10.0.1:

~~~bash
sudo ip -n app-net route add default via 10.10.0.1 dev veth-app
~~~

Kiểm tra quyết định định tuyến cho một địa chỉ đích:

~~~bash
sudo ip -n app-net route get 1.1.1.1
~~~

Lệnh **ip route get** cho biết kernel dự kiến dùng route và interface nào cho đích được hỏi. Nó không gửi gói tin và không chứng minh gateway có thể chuyển tiếp gói tin đến đích. Muốn kiểm tra thực tế, cần dùng ping, traceroute, curl hoặc một công cụ phù hợp với giao thức cần xác nhận.

Đối với IPv6, dùng **ip -6 route** để xem route và **ip -6 route add default via ...** để thêm default route IPv6. Gateway IPv6 thường phải có khả năng được phân giải trên liên kết tương ứng và có thể cần chỉ rõ interface tùy cấu hình.

Một namespace có thể có nhiều route và nhiều gateway. Quyết định cuối cùng phụ thuộc prefix, metric, policy routing và các rule nếu hệ thống sử dụng nhiều bảng định tuyến. Không nên kết luận chỉ từ dòng default route mà bỏ qua route cụ thể hơn.

## 6. Kết nối namespace với host bằng Linux bridge

Linux bridge hoạt động như một switch lớp 2 trong kernel. Nó có thể nối nhiều interface Ethernet ảo vào cùng một miền broadcast. Một mô hình container phổ biến là:

1. Tạo bridge trong network namespace của host.
2. Tạo một cặp veth cho mỗi container.
3. Đưa một đầu veth vào network namespace của container.
4. Gắn đầu còn lại vào bridge của host.
5. Gán địa chỉ IP và route bên trong namespace container.

Sơ đồ khái quát:

~~~text
Network namespace của host

        Địa chỉ gateway 10.200.0.1/24
                    |
              +-----------+
              | br-lab    |  Linux bridge
              +-----------+
                    |
               veth-host
                    ||
                 veth pair
                    ||
               veth-app
                    |
Network namespace app-net
        Địa chỉ 10.200.0.2/24
        Default route via 10.200.0.1
~~~

Bridge chuyển frame giữa các cổng dựa trên địa chỉ MAC. Khi gán địa chỉ IP gateway cho bridge, host có thể giao tiếp ở lớp IP với các namespace được nối vào bridge. Để namespace truy cập mạng khác hoặc Internet, host còn phải bật chuyển tiếp IP và cấu hình firewall/NAT hoặc route phù hợp.

## 7. Thực hành tạo một namespace có IP và route riêng

Phần thực hành sau tạo bridge trên host, kết nối một namespace qua veth pair, rồi kiểm tra địa chỉ và route. Các lệnh dùng **iproute2** trên Linux và cần quyền quản trị. Chọn dải IP riêng không trùng với mạng đang dùng trên máy.

### Bước 1: Tạo bridge trên host

~~~bash
sudo ip link add br-lab type bridge
sudo ip addr add 10.200.0.1/24 dev br-lab
sudo ip link set br-lab up
~~~

Bridge **br-lab** nằm trong network namespace hiện tại, thường là namespace của host. Địa chỉ 10.200.0.1/24 sẽ đóng vai trò gateway cho mạng lab.

### Bước 2: Tạo namespace và cặp veth

~~~bash
sudo ip netns add app-net
sudo ip link add veth-app type veth peer name veth-host
sudo ip link set veth-app netns app-net
sudo ip link set veth-host master br-lab
sudo ip link set veth-host up
~~~

Đầu **veth-app** được chuyển vào namespace **app-net**. Đầu **veth-host** được gắn vào bridge. Tên interface chỉ cần duy nhất trong namespace chứa nó; cùng một tên có thể được sử dụng ở namespace khác.

### Bước 3: Cấu hình interface, địa chỉ và route trong namespace

~~~bash
sudo ip -n app-net link set lo up
sudo ip -n app-net addr add 10.200.0.2/24 dev veth-app
sudo ip -n app-net link set veth-app up
sudo ip -n app-net route add default via 10.200.0.1
~~~

Namespace **app-net** lúc này có loopback và interface veth với địa chỉ 10.200.0.2/24. Default route chỉ định gateway 10.200.0.1 trên bridge của host.

### Bước 4: Kiểm tra cấu hình và kết nối

Xem interface và địa chỉ trong namespace:

~~~bash
sudo ip -n app-net -br link
sudo ip -n app-net -br addr
sudo ip -n app-net route show
~~~

Kiểm tra đường đi đến gateway:

~~~bash
sudo ip -n app-net route get 10.200.0.1
sudo ip netns exec app-net ping -c 3 10.200.0.1
~~~

Nếu ping thành công, namespace có thể trao đổi gói tin với địa chỉ gateway của host qua veth và bridge. Có thể kiểm tra chiều ngược lại từ host:

~~~bash
ping -c 3 10.200.0.2
~~~

Nếu lệnh ping không có sẵn, cài công cụ phù hợp trong môi trường lab hoặc dùng một công cụ kiểm tra ICMP khác. Firewall có thể chặn ICMP dù địa chỉ và route đã được cấu hình đúng; khi đó cần kiểm tra bộ đếm và chính sách firewall trước khi kết luận veth bị lỗi.

### Bước 5: Dọn dẹp tài nguyên lab

Sau khi hoàn tất, xóa namespace và bridge:

~~~bash
sudo ip netns del app-net
sudo ip link del br-lab
~~~

Khi namespace bị xóa, các interface nằm bên trong namespace sẽ bị loại bỏ; đầu veth còn lại cũng được giải phóng. Xóa bridge sau khi các cổng lab đã được tháo ra. Chỉ chạy lệnh dọn dẹp đối với đúng tài nguyên do bài thực hành tạo.

## 8. Khi nào cần bật IP forwarding và NAT?

Trong lab trên, namespace có thể ping gateway 10.200.0.1 vì gateway là địa chỉ của bridge trên host. Điều đó chưa có nghĩa namespace có thể truy cập Internet. Để chuyển tiếp gói tin từ namespace sang một mạng khác, cần có:

1. **IP forwarding** được bật trên host cho họ giao thức tương ứng.
2. **Route và gateway** phù hợp ở cả chiều đi lẫn chiều về.
3. **Firewall policy** cho phép chuyển tiếp các gói tin cần thiết.
4. **NAT hoặc route ngược** nếu mạng bên ngoài không có route đến dải IP riêng của namespace.
5. **DNS resolver** phù hợp nếu ứng dụng cần truy cập bằng tên miền.

Kiểm tra trạng thái IPv4 forwarding:

~~~bash
sysctl net.ipv4.ip_forward
~~~

Giá trị 1 cho biết IPv4 forwarding đang bật; giá trị 0 cho biết kernel không chuyển tiếp gói IPv4 theo cấu hình hiện tại. Việc bật forwarding và thay đổi firewall là thay đổi ở cấp host, cần được thực hiện theo chính sách mạng của môi trường. Không nên thêm quy tắc NAT tùy tiện trên máy đang vận hành vì có thể ảnh hưởng lưu lượng của workload khác.

Nếu namespace có default route nhưng không truy cập được Internet, hãy kiểm tra lần lượt gateway, forwarding, firewall, NAT hoặc route ngược, rồi DNS. Một default route chỉ mô tả next hop mà kernel sẽ thử sử dụng; nó không tự tạo khả năng kết nối.

## 9. Kiểm tra và chẩn đoán network namespace

Các lệnh iproute2 giúp quan sát từng phần của network stack:

| Lệnh | Phạm vi kiểm tra |
|---|---|
| **ip netns list** | Liệt kê các namespace có tên được đăng ký |
| **ip -n app-net link show** | Interface và trạng thái link trong namespace |
| **ip -n app-net addr show** | Địa chỉ IPv4/IPv6 trên các interface |
| **ip -n app-net route show** | Bảng định tuyến của namespace |
| **ip -n app-net neigh show** | Neighbor table, ví dụ ánh xạ IP sang MAC |
| **ip netns exec app-net ss -lntup** | Socket đang lắng nghe trong namespace |
| **ip netns exec app-net ping -c 3 10.200.0.1** | Kiểm tra khả năng gửi/nhận ICMP đến gateway |
| **ip netns exec app-net curl -v https://example.com** | Kiểm tra kết nối ứng dụng qua DNS, TCP và TLS |

Một số tình huống chẩn đoán thường gặp:

- **Không thấy interface:** kiểm tra interface có được chuyển vào đúng namespace chưa; kiểm tra tên namespace và lệnh đang chạy trong namespace nào.
- **Interface ở trạng thái DOWN:** bật interface bằng **ip link set ... up** trong namespace sở hữu nó.
- **Có địa chỉ nhưng không tới được gateway:** kiểm tra prefix, trạng thái hai đầu veth, bridge membership, VLAN nếu có, neighbor table và firewall.
- **Tới được gateway nhưng không tới mạng ngoài:** kiểm tra default route, IP forwarding, firewall, NAT hoặc route ngược.
- **Ping bằng IP được nhưng tên miền không phân giải:** kiểm tra cấu hình resolver như /etc/resolv.conf bên trong môi trường tiến trình và khả năng truy cập DNS.
- **Có route nhưng kết nối TCP thất bại:** kiểm tra listener, firewall, MTU, đường đi bất đối xứng và dịch vụ đích.

Không nên dựa vào một lệnh ping để kết luận toàn bộ mạng hoạt động. Ping kiểm tra ICMP; ứng dụng có thể dùng TCP hoặc UDP và chịu ảnh hưởng của DNS, TLS, proxy, policy hay cổng dịch vụ. Chọn công cụ kiểm tra phù hợp với giao thức thực tế.

## 10. Quan sát network namespace của tiến trình và container

Namespace có thể được tạo và quản lý bằng tên qua **ip netns**, hoặc được tạo trực tiếp cho một tiến trình. Công cụ **unshare** có thể khởi chạy một tiến trình trong network namespace mới:

~~~bash
sudo unshare --net sh
~~~

Trong shell mới, có thể kiểm tra:

~~~bash
ip link show
ip addr show
ip route show
~~~

Network namespace mới có loopback riêng, thường đang DOWN, và không tự có kết nối mạng bên ngoài. Khi thoát shell, namespace không còn tiến trình giữ tham chiếu và có thể được giải phóng.

Để chạy một lệnh trong network namespace của tiến trình có PID xác định:

~~~bash
sudo nsenter -t <PID> -n ip addr show
sudo nsenter -t <PID> -n ip route show
~~~

Tùy runtime, namespace của container có thể không xuất hiện dưới tên dễ đọc trong **ip netns list**. Có thể lấy PID của tiến trình container từ công cụ quản lý container, rồi dùng **nsenter -t <PID> -n** để quan sát network stack tương ứng. Cần chọn PID còn tồn tại và có quyền phù hợp.

Container runtime thường tạo network namespace riêng cho container, thiết lập loopback, gắn một đầu veth vào namespace đó và kết nối đầu còn lại với bridge hoặc cơ chế mạng khác. Runtime sau đó gán địa chỉ, route, DNS và áp dụng quy tắc firewall hoặc NAT theo cấu hình mạng. Cách triển khai cụ thể phụ thuộc engine và network driver.

Một số chế độ mạng thay đổi cách dùng namespace:

- **Bridge:** container có network namespace riêng và được nối với bridge qua interface ảo.
- **Host:** container chia sẻ network namespace của host, vì vậy dùng chung interface, địa chỉ và không gian cổng của host.
- **None:** container có network namespace riêng nhưng không được nối vào mạng bên ngoài; loopback vẫn có thể được bật để giao tiếp nội bộ.
- **Overlay:** các endpoint container có thể kết nối qua mạng phủ nhiều host; bên dưới vẫn cần các cơ chế namespace, interface ảo, định tuyến và đóng gói gói tin.

## 11. Lưu ý về quyền và bảo mật

Tạo network namespace, chuyển interface, gán địa chỉ và cấu hình route thường cần quyền quản trị hoặc capability như **CAP_NET_ADMIN** trong network namespace liên quan. Cấp quyền này cho container có thể cho phép tiến trình thay đổi cấu hình mạng trong phạm vi namespace đó; không nên cấp rộng hơn nhu cầu.

Network namespace tạo ranh giới mạng hữu ích nhưng không thay thế toàn bộ biện pháp bảo mật. Cần kết hợp:

- firewall và network policy để giới hạn luồng vào/ra;
- quyền tối thiểu và capability phù hợp;
- lọc kết nối quản trị và tránh chia sẻ network namespace ngoài chủ đích;
- giám sát socket, route, interface và lưu lượng;
- quản lý DNS, proxy và chứng chỉ tin cậy;
- cập nhật kernel và container runtime.

Khi container chia sẻ network namespace với container khác, các tiến trình trong nhóm có thể nhìn thấy cùng interface, địa chỉ và không gian cổng. Điều này hữu ích cho các sidecar cần chia sẻ localhost, nhưng cũng làm thay đổi ranh giới tin cậy và cần được cân nhắc khi thiết kế.

## 12. Checklist khi thiết kế mạng cho container

Trước khi đưa container vào môi trường triển khai, hãy xác nhận:

- Namespace mạng được tạo đúng và tiến trình container sử dụng namespace dự kiến.
- Loopback được bật nếu ứng dụng cần giao tiếp qua localhost.
- Interface cần thiết tồn tại, ở trạng thái UP và có MTU phù hợp.
- Địa chỉ IP, prefix và địa chỉ IPv6 được gán đúng.
- Bảng định tuyến có route đến mạng đích và default route nếu cần.
- Veth peer hoặc interface kết nối được gắn đúng bridge hoặc thiết bị mạng.
- Host có forwarding, firewall và NAT hoặc route ngược khi workload cần đi qua host.
- DNS resolver và đường truy cập dịch vụ tên miền hoạt động.
- Network policy chỉ cho phép luồng cần thiết.
- Có lệnh quan sát và quy trình dọn dẹp tài nguyên lab hoặc tài nguyên tạm.

## Kết luận

Network namespace cung cấp một network stack riêng cho nhóm tiến trình, gồm interface, địa chỉ, route, neighbor table, socket và quy tắc mạng. Veth pair tạo liên kết giữa hai namespace; Linux bridge nối nhiều interface ở lớp 2; địa chỉ IP và bảng định tuyến xác định cách gói tin đi đến đích. Để một container truy cập được mạng bên ngoài, còn cần gateway, IP forwarding, firewall, NAT hoặc route ngược và DNS phù hợp. Hiểu các thành phần này giúp người vận hành kiểm tra đường đi của gói tin, thiết kế mạng container và xác định lỗi ở đúng lớp.
