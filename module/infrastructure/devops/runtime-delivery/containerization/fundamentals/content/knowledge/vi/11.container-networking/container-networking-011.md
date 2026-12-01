# Dùng mạng host hoặc none và đánh giá phạm vi cô lập

Docker cung cấp nhiều network driver để quyết định container giao tiếp với host và các mạng khác như thế nào. Hai chế độ đặc biệt là **host** và **none**. Với host networking trên Linux, container dùng chung network namespace của host nên không có network stack riêng và không cần NAT hoặc publish port qua bridge. Với none networking, container có network namespace riêng nhưng chỉ có loopback, không được nối vào mạng bên ngoài. Hai lựa chọn này tạo ra hai mức kết nối rất khác nhau và cần được chọn dựa trên yêu cầu vận hành cùng phạm vi cô lập mong muốn.

Network mode chỉ quyết định lớp mạng. Nó không tự thay đổi mọi ranh giới bảo mật khác của container như user namespace, mount namespace, PID namespace, capabilities, seccomp hay quyền truy cập filesystem. Vì vậy, cần đánh giá host và none trong toàn bộ cấu hình container, không coi một network mode là biện pháp bảo mật đầy đủ.

Trong chương **Mạng container, DNS và công bố dịch vụ**, người học tìm hiểu cách container kết nối với nhau, phân giải tên và công bố dịch vụ. Nội dung này thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói, chạy và bảo mật container, đồng thời quản lý mạng, lưu trữ, tài nguyên và vòng đời triển khai.

## 1. Network namespace và phạm vi cô lập

Trên Linux, network namespace cung cấp một network stack riêng cho nhóm tiến trình. Các đối tượng mạng có thể được cô lập theo namespace, bao gồm:

- Network interface và địa chỉ IP.
- Bảng định tuyến.
- Socket và port đang lắng nghe.
- Firewall rules trong namespace, tùy cấu hình kernel và công cụ.
- Một số tham số mạng như hostname liên quan đến network namespace.

Với network mode bridge thông thường, Docker tạo network namespace riêng cho container và kết nối namespace đó với mạng Docker thông qua virtual Ethernet pair, bridge và các quy tắc định tuyến/NAT phù hợp.

Hai chế độ host và none thay đổi cách thiết lập này:

~~~mermaid
flowchart TD
    subgraph HostMode["network host"]
        H[Host network namespace]
        HP[Host processes]
        CP[Container processes]
        HP --- H
        CP --- H
    end
    subgraph NoneMode["network none"]
        N[Container network namespace riêng]
        LO[Loopback interface]
        NP[Container processes]
        NP --- N
        N --- LO
    end
~~~

Trong host mode, tiến trình host và container dùng chung network namespace. Trong none mode, container vẫn có network namespace riêng nhưng không có interface kết nối ra ngoài ngoài loopback.

### 1.1. Network isolation khác process isolation

Container chạy với nhiều namespace khác nhau. Chọn network host chỉ làm thay đổi network namespace; nó không tự động đưa tiến trình container vào PID namespace, mount namespace hoặc user namespace của host. Các ranh giới khác vẫn phụ thuộc runtime và các tùy chọn như --pid, --ipc, --userns, --privileged và capability.

Tương tự, network none không có nghĩa container không thể truy cập bất kỳ tài nguyên nào của host. Nếu container được mount một Unix domain socket, chia sẻ IPC namespace, nhận device hoặc có quyền filesystem rộng, nó vẫn có thể tương tác với tài nguyên đó theo cách tương ứng. None chỉ giới hạn kết nối mạng IP mà network namespace cung cấp.

## 2. Dùng host network

Host network driver cho container dùng network stack của host. Trên Linux, container không được cấp network namespace riêng. Nó nhìn thấy các interface và địa chỉ mạng của host, dùng chung bảng định tuyến và bind socket trực tiếp trên các interface đó.

Chạy container với host network:

~~~bash
docker run --rm --network host --name host-metrics example/metrics-agent:1.0
~~~

Nếu ứng dụng trong container lắng nghe cổng TCP 9100 trên 0.0.0.0, socket đó được mở trên network stack của host. Client có thể kết nối đến địa chỉ host và cổng 9100 nếu firewall, routing và chính sách mạng cho phép.

### 2.1. Không cần publish port

Trong bridge mode, người vận hành thường dùng -p hoặc --publish để ánh xạ cổng host sang cổng container:

~~~bash
docker run -d --name web-bridge -p 8080:80 nginx:alpine
~~~

Với host mode, container đã dùng trực tiếp port trên host nên không cần ánh xạ:

~~~bash
docker run -d --name web-host --network host nginx:alpine
~~~

Nếu chỉ định -p cùng host mode, Docker bỏ qua port mapping và thường phát cảnh báo rằng publish bị vô hiệu hóa. Không dùng -p để cố tạo một cổng riêng cho container trong chế độ này.

### 2.2. Port conflict xảy ra trên host

Vì container bind trực tiếp lên host network stack, cổng của nó phải còn trống trên host. Nếu một tiến trình khác đã lắng nghe TCP 8080, ứng dụng trong container không thể bind cùng địa chỉ và cổng đó theo cách thông thường.

Ví dụ:

~~~bash
ss -lntup
~~~

Lệnh trên hiển thị socket TCP/UDP đang lắng nghe trên host Linux. Trước khi chạy container, kiểm tra cổng ứng dụng cần dùng. Nếu nhiều container host mode cùng bind một port, chỉ tiến trình bind hợp lệ đầu tiên có thể chiếm cổng đó; tiến trình còn lại thường báo address already in use.

Host mode cũng làm cho các tiến trình container cạnh tranh cùng không gian port với dịch vụ chạy trực tiếp trên host. Thiết kế port cần được quản lý tập trung như với các service host-native.

### 2.3. Bind address quyết định phạm vi tiếp cận

Ứng dụng bind vào:

- 127.0.0.1: chỉ nhận kết nối qua loopback của host.
- Một địa chỉ IP cụ thể của host: nhận kết nối qua interface có địa chỉ đó.
- 0.0.0.0: lắng nghe trên mọi IPv4 interface phù hợp.
- Địa chỉ wildcard IPv6 kép dấu hai chấm: lắng nghe trên IPv6; việc nhận IPv4 qua socket này phụ thuộc cấu hình hệ thống.

Khi dùng host mode, bind 0.0.0.0 có thể làm dịch vụ tiếp cận được từ các mạng mà host kết nối vào, tùy firewall và routing. Không giả định ứng dụng chỉ lộ ra trong Docker network. Hãy cấu hình bind address tối thiểu cần thiết và kiểm tra firewall host.

### 2.4. Loopback dùng chung với host

Trong host mode trên Linux, 127.0.0.1 của container chính là loopback của host vì hai bên dùng chung network namespace. Một ứng dụng trong container có thể kết nối đến dịch vụ đang bind trên loopback của host; ngược lại, dịch vụ host có thể thấy socket mà container mở trên loopback.

Điều này hữu ích với agent giám sát hoặc dịch vụ cần truy cập endpoint local của host, nhưng cũng làm giảm ranh giới mạng giữa container và host. Không đặt dịch vụ quản trị nhạy cảm trên loopback rồi giả định container host mode không thể truy cập.

## 3. Lợi ích và rủi ro của host mode

Host mode có thể hữu ích trong những trường hợp cần:

- Giảm overhead của bridge, NAT hoặc port forwarding.
- Đo đạc và quan sát network interface của host.
- Sử dụng các cổng hoặc multicast/broadcast theo cách phụ thuộc network stack host.
- Chạy agent cần truy cập endpoint loopback của host.
- Xử lý lượng kết nối lớn hoặc yêu cầu latency mà kiến trúc bridge hiện tại không đáp ứng.

Đổi lại, host mode có những hệ quả:

| Khía cạnh | Hệ quả |
|---|---|
| Địa chỉ IP | Container không có IP riêng trên bridge network; dùng địa chỉ host |
| Port | Cổng bind trực tiếp trên host và có thể xung đột với service khác |
| Publish | -p/--publish không có tác dụng |
| Loopback | Container và host dùng chung loopback trên Linux host mode |
| Firewall | Phải đánh giá chính sách firewall của host và interface host |
| DNS | Phụ thuộc cấu hình resolver và môi trường host/runtime; cần kiểm tra trong container |
| Network isolation | Container không có ranh giới network namespace riêng với host |
| Portability | Hành vi khác nhau giữa Linux Engine, Docker Desktop và các runtime/platform |

Host mode không tự cấp quyền root trên host. Tuy nhiên, việc dùng chung network namespace cho phép tiến trình container quan sát và sử dụng network stack của host trong phạm vi quyền mà tiến trình có. Kết hợp host mode với --privileged, host PID namespace hoặc mount nhạy cảm sẽ làm bề mặt rủi ro tăng thêm đáng kể.

### 3.1. Firewall và chính sách truy cập

Trong bridge mode, Docker thường quản lý bridge, NAT và các quy tắc firewall để hỗ trợ port publishing. Với host mode, không có ánh xạ port Docker tương ứng; ứng dụng mở socket trực tiếp trên host. Quản trị viên phải bảo đảm firewall host cho phép đúng nguồn và cổng cần thiết, đồng thời không mở rộng dịch vụ ngoài ý muốn.

Không chỉ dựa vào firewall trong container. Vì network namespace được chia sẻ, các quy tắc và công cụ mạng cần được xem xét theo góc nhìn host. Việc sửa iptables hoặc nftables từ container cũng phụ thuộc capability, quyền và cấu hình kernel; không cấp CAP_NET_ADMIN chỉ để làm cho một lệnh cấu hình mạng chạy được nếu không thật sự cần.

### 3.2. DNS trong host mode

Host mode không tạo network interface riêng, nhưng ứng dụng vẫn cần cấu hình phân giải tên. Resolver file, DNS search domain và chính sách DNS có thể được cung cấp theo cách phụ thuộc Docker Engine, host OS và runtime. Hãy kiểm tra /etc/resolv.conf và thử phân giải hostname từ bên trong container.

Không giả định tên service trong Docker bridge network tự động được phân giải khi chuyển container sang host mode. Tên service do embedded DNS của Docker network cung cấp có thể không còn nằm trong cùng phạm vi phân giải. Nếu ứng dụng cần gọi dịch vụ khác, dùng DNS/IP có thể truy cập theo network host và kiểm tra firewall tương ứng.

## 4. Dùng none network

None network tạo một network namespace riêng nhưng không kết nối namespace đó với mạng bên ngoài. Docker thường tạo interface loopback trong namespace; container có thể dùng localhost cho các tiến trình cùng network namespace, nhưng không có kết nối IP tới host hoặc mạng bên ngoài qua interface Docker.

Chạy container với none:

~~~bash
docker run --rm --network none --name offline-job example/batch-worker:1.0
~~~

Trong chế độ này:

- Không có IP container trên bridge network.
- Không có default route để đi ra mạng bên ngoài.
- Không thể truy cập dịch vụ host qua địa chỉ IP host chỉ nhờ network mode.
- Không thể nhận kết nối từ container khác qua Docker network.
- Loopback vẫn tồn tại để các tiến trình bên trong container giao tiếp qua 127.0.0.1 hoặc ::1 khi được cấu hình.

### 4.1. Loopback vẫn hoạt động

None không loại bỏ mọi interface. Loopback là giao diện nội bộ của network namespace. Hai tiến trình trong cùng container có thể mở server trên 127.0.0.1:9000 và kết nối tới endpoint đó. Một container khác có network namespace riêng không thể truy cập loopback của container này.

Ví dụ:

~~~bash
docker run --rm --network none alpine:3.21 sh -c 'cat /proc/net/dev; cat /proc/net/route'
~~~

Kết quả có thể cho thấy loopback trong danh sách interface và không có route mặc định. Nội dung cụ thể phụ thuộc kernel, image và công cụ có sẵn.

### 4.2. DNS không tạo ra kết nối mạng

Container none có thể vẫn có file /etc/resolv.conf hoặc cấu hình resolver, nhưng điều đó không có nghĩa nó có đường mạng đến DNS server. Nếu nameserver nằm ngoài loopback, truy vấn DNS thường không thể đi tới đích do không có interface hoặc route phù hợp.

Vì vậy, cấu hình --dns không biến none network thành mạng có kết nối. Nếu workload cần truy cập DNS hoặc endpoint ngoài, hãy chọn network mode phù hợp hoặc đưa tác vụ truy cập mạng sang một thành phần khác.

### 4.3. None không chặn mọi hình thức giao tiếp

None giới hạn network stack IP của container, nhưng tiến trình vẫn có thể giao tiếp qua những kênh được cấp riêng:

- Unix domain socket được đặt trong filesystem của container.
- Unix socket được chia sẻ qua bind mount hoặc volume.
- IPC namespace được chia sẻ nếu cấu hình runtime cho phép.
- File hoặc hàng đợi được trao đổi qua volume.
- Device hoặc giao diện đặc biệt được cấp cho container.

Ví dụ, nếu container mount /var/run/service.sock từ host, ứng dụng có thể giao tiếp với dịch vụ sở hữu socket đó dù container dùng --network none. Do đó, đánh giá cô lập phải kiểm tra mount và IPC, không chỉ lệnh docker inspect về network.

## 5. Trường hợp phù hợp với none mode

None mode phù hợp khi workload không cần mạng trong lúc chạy hoặc cần giảm tối đa đường kết nối IP:

- Xử lý batch trên dữ liệu đã được mount vào container.
- Chạy bước chuyển đổi hoặc kiểm tra file độc lập.
- Thực thi công cụ xử lý dữ liệu không cần gọi API bên ngoài.
- Chạy tác vụ tính toán trên input cục bộ.
- Thực hiện một số bước kiểm tra trong môi trường cần hạn chế egress.
- Chạy ứng dụng mà mọi giao tiếp cần thiết chỉ diễn ra qua loopback bên trong container.

Ví dụ, một container phân tích file đầu vào từ volume:

~~~bash
docker run --rm --network none --read-only --mount type=bind,src=/srv/input,dst=/input,readonly --mount type=bind,src=/srv/output,dst=/output example/file-analyzer:1.0
~~~

Container không cần mạng IP để đọc dữ liệu đầu vào và ghi kết quả. --read-only làm root filesystem chỉ đọc; mount output được cấp quyền ghi riêng. Cần bảo đảm quyền UID/GID của tiến trình phù hợp với thư mục host được mount.

None mode không thay thế sandbox hoàn chỉnh. Nếu chạy mã không tin cậy, cần thêm user không đặc quyền, giới hạn capabilities, seccomp, AppArmor/SELinux, resource limits và kiểm soát mount. Một container không có mạng vẫn có thể đọc hoặc ghi dữ liệu host nếu được mount và cấp quyền.

## 6. So sánh host, none và bridge

| Tiêu chí | bridge | host | none |
|---|---|---|---|
| Network namespace riêng | Có | Không trên Linux host mode | Có |
| Interface mạng ngoài loopback | Có, qua veth/bridge | Dùng interface host | Không được nối ra ngoài |
| IP riêng của container | Thường có | Không | Không |
| Port publishing | Hỗ trợ | Bỏ qua/không cần | Không có đường mạng để publish |
| Truy cập loopback host | Không trực tiếp qua localhost | Có chung loopback trên Linux | Không |
| Truy cập mạng ngoài | Có theo route/NAT/firewall | Theo mạng host | Không qua IP network |
| DNS service discovery của Docker network | Có trên user-defined network | Không tự có như bridge | Không |
| Phạm vi network isolation | Riêng namespace, có kết nối bridge | Thấp hơn vì dùng chung host stack | Cao hơn về kết nối IP |
| Trường hợp điển hình | Web/API và các service container | Agent hoặc workload cần host stack | Batch/offline workload |

Bridge là lựa chọn mặc định phù hợp với phần lớn ứng dụng cần giao tiếp mạng. Host nên được dùng khi có yêu cầu rõ ràng và chấp nhận giảm network isolation. None phù hợp khi workload không cần kết nối IP bên ngoài.

## 7. Cấu hình bằng Docker Compose

Compose hỗ trợ chỉ định network mode ở cấp service bằng thuộc tính network_mode.

### 7.1. Host mode

~~~yaml
services:
  node-exporter:
    image: example/node-exporter:1.0
    network_mode: host
    restart: unless-stopped
~~~

Với host mode, không khai báo ports để ánh xạ cổng. Ứng dụng bind trực tiếp lên host network stack. Cần bảo đảm port không xung đột và firewall host chỉ cho phép nguồn truy cập được dự kiến.

### 7.2. None mode

~~~yaml
services:
  offline-worker:
    image: example/offline-worker:1.0
    network_mode: none
    read_only: true
    volumes:
      - ./input:/input:ro
      - ./output:/output
~~~

Service dùng none mode và chỉ truy cập dữ liệu qua các mount được khai báo. Không thể đồng thời gắn service này vào một network bridge thông thường bằng thuộc tính networks theo cách cấu hình Compose thông dụng; network_mode chọn chế độ mạng trực tiếp cho service. Hãy xác minh schema Compose và runtime đang dùng nếu cấu hình phức tạp.

## 8. Kiểm tra network mode thực tế

Không chỉ dựa vào file Compose hoặc lệnh đã chạy; hãy kiểm tra cấu hình container được tạo ra.

### 8.1. Xem network mode

~~~bash
docker inspect -f '{{.HostConfig.NetworkMode}}' ten-container
~~~

Kết quả thường là host, none, bridge hoặc tên network cụ thể. Với container dùng host mode, phần network settings có thể không hiển thị IP riêng như container bridge.

### 8.2. Xem interface và route từ trong container

Nếu image có iproute2:

~~~bash
docker exec ten-container ip addr
docker exec ten-container ip route
~~~

Với host mode trên Linux, danh sách interface và route phản ánh network namespace của host. Với none mode, thường chỉ thấy loopback và không có default route.

Nếu image không có lệnh ip, có thể xem thông tin kernel:

~~~bash
docker exec ten-container cat /proc/net/dev
docker exec ten-container cat /proc/net/route
~~~

### 8.3. Kiểm tra socket lắng nghe

Trên host Linux:

~~~bash
ss -lntup
~~~

Trong host mode, socket do ứng dụng container mở xuất hiện trong cùng network namespace và được nhìn thấy từ host. Trong none mode, socket chỉ có thể được truy cập qua loopback bên trong namespace đó hoặc qua IPC/socket được chia sẻ riêng.

### 8.4. Kiểm tra DNS và kết nối

Trong container, kiểm tra resolver:

~~~bash
cat /etc/resolv.conf
~~~

Nếu image có công cụ phù hợp, thử phân giải tên và kết nối đến endpoint cần thiết. Với none mode, truy vấn đến DNS server bên ngoài sẽ không thành công nếu không có đường mạng. Với host mode, kết quả phụ thuộc DNS và routing của host cùng cấu hình resolver container.

Đừng chỉ kiểm tra ping. ICMP có thể bị chặn dù TCP hoạt động, hoặc ngược lại. Kiểm tra đúng giao thức và cổng mà ứng dụng cần.

## 9. Khác biệt giữa Linux Engine và Docker Desktop

Mô hình host networking được định nghĩa rõ nhất trên Linux, nơi container có thể dùng trực tiếp network namespace của host. Trên Docker Desktop, container Linux chạy trong môi trường Linux VM; host network support và cách tích hợp với hệ điều hành desktop phụ thuộc phiên bản và tùy chọn cấu hình.

Vì vậy:

- Không giả định --network host trên Docker Desktop có mọi đặc tính giống Linux Engine chạy trực tiếp trên host.
- Kiểm tra phiên bản Docker Desktop và trạng thái bật host networking.
- Xác minh khả năng bind, truy cập loopback và cổng thực tế bằng thử nghiệm.
- Với môi trường Windows hoặc macOS, xem tài liệu nền tảng đang dùng trước khi thiết kế dựa vào host mode.
- None mode vẫn cần được kiểm tra trong môi trường runtime thật vì công cụ và network stack có thể khác.

Nếu yêu cầu triển khai phụ thuộc chặt vào network namespace Linux, nên kiểm thử trên Linux Engine tương đương production.

## 10. Đánh giá bảo mật và phạm vi cô lập

Chọn network mode cần trả lời các câu hỏi:

1. Container có cần nhận kết nối từ mạng ngoài không?
2. Nó có cần gọi API, DNS hoặc database bên ngoài không?
3. Nó có cần truy cập loopback hoặc interface của host không?
4. Có thể dùng bridge network với port publishing và firewall rõ ràng không?
5. Có cần hạn chế egress bằng network policy hoặc firewall không?
6. Nếu dùng none, dữ liệu đầu vào/đầu ra có thể đi qua volume hoặc Unix socket không?
7. Container có được mount socket quản trị, device hoặc thư mục nhạy cảm không?

### 10.1. Khi dùng host

- Chỉ dùng khi có lý do kỹ thuật cụ thể.
- Chọn port và bind address có kiểm soát.
- Kiểm tra port conflict trước khi rollout.
- Áp dụng firewall host và giới hạn nguồn truy cập.
- Không cấp --privileged hoặc CAP_NET_ADMIN nếu không cần.
- Giữ container chạy bằng user không đặc quyền khi có thể.
- Đánh giá đồng thời PID, mount, IPC và user namespace.
- Theo dõi socket do container tạo như các socket host-native.

### 10.2. Khi dùng none

- Giữ root filesystem read-only nếu ứng dụng cho phép.
- Mount đúng input/output và giới hạn quyền ghi.
- Dùng UID/GID không đặc quyền.
- Không mount Docker socket hoặc host path nhạy cảm nếu không cần.
- Giới hạn CPU, memory, PID và capabilities.
- Kiểm tra Unix socket hoặc IPC được chia sẻ vì chúng vẫn có thể là kênh giao tiếp.
- Xác minh ứng dụng không âm thầm phụ thuộc DNS, telemetry hoặc license server bên ngoài.

### 10.3. Network mode không thay thế firewall hoặc network policy

Host mode dùng chung network stack nên cần chính sách host firewall. Bridge mode có thể kết hợp firewall, port publishing và network segmentation. None mode loại bỏ đường IP bên ngoài nhưng không kiểm soát quyền truy cập file, device, IPC hay kernel interface được cấp cho container.

Nếu cần chính sách egress chi tiết theo workload, một network driver hỗ trợ segmentation hoặc nền tảng điều phối có network policy thường phù hợp hơn việc chọn none cho mọi service. Nếu workload cần một số kết nối được phép, none có thể quá hạn chế; hãy chọn thiết kế mạng cho phép chính xác những endpoint cần thiết.

## 11. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| -p không mở cổng khi dùng host | Host mode bỏ qua port publishing | Bỏ -p, kiểm tra ứng dụng bind trực tiếp trên host |
| address already in use | Cổng đã được host hoặc container khác sử dụng | Dùng ss -lntup, chọn port khác hoặc dừng service xung đột |
| Container host không phân giải được tên service Compose | Không dùng DNS service discovery của bridge network | Dùng DNS/IP có thể truy cập từ host và kiểm tra resolver |
| Container none không truy cập được API | Không có interface/route ra ngoài | Đây là hành vi dự kiến; chuyển tác vụ cần mạng sang network mode phù hợp |
| Container none không phân giải DNS | DNS server không thể truy cập qua network namespace | Xác nhận nhu cầu; none không hỗ trợ DNS bên ngoài nếu không có đường mạng |
| Container host mở dịch vụ ra interface ngoài dự kiến | Ứng dụng bind wildcard hoặc host có nhiều interface | Cấu hình bind address và firewall host |
| Kết quả host mode khác trên Docker Desktop | Nền tảng desktop triển khai host networking khác Linux Engine | Kiểm tra phiên bản, setting và thử trên runtime production tương ứng |
| Ứng dụng none vẫn giao tiếp với host | Có Unix socket, bind mount hoặc IPC được chia sẻ | Kiểm tra mounts, IPC namespace và file socket |

## 12. Ví dụ chọn network mode theo workload

### 12.1. Agent giám sát host

Một agent cần đọc số liệu host và mở endpoint metrics trên cổng 9100. Nếu agent cần dùng host network để quan sát interface hoặc nhận kết nối trên địa chỉ host, host mode có thể phù hợp:

~~~bash
docker run -d --name metrics-agent --network host --read-only --cap-drop ALL --user 65532:65532 example/metrics-agent:1.0
~~~

Đây chỉ là ví dụ cấu hình nguyên tắc. Agent có thể cần quyền đọc một số thông tin host, mount /proc hoặc capability cụ thể; chỉ cấp những quyền thực sự cần và đánh giá rủi ro của từng mount. Host mode không tự cấp quyền truy cập mọi dữ liệu host.

### 12.2. Worker xử lý file offline

Một worker chỉ đọc file từ input mount, xử lý và ghi kết quả ra output:

~~~bash
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --mount type=bind,src=/srv/input,dst=/input,readonly --mount type=bind,src=/srv/output,dst=/output example/offline-worker:1.0
~~~

Worker không cần DNS hoặc kết nối mạng. Mount output là đường ghi được cấp có chủ đích. Hãy kiểm tra quyền thư mục để UID/GID của ứng dụng có thể ghi đúng vị trí mà không cần chạy root.

### 12.3. Web service thông thường

Một web service cần được truy cập từ reverse proxy hoặc service khác trong Docker network thường nên dùng user-defined bridge network:

~~~bash
docker network create app-net
docker run -d --name web --network app-net -p 8080:8080 example/web:1.0
~~~

Bridge network tạo ranh giới mạng riêng, hỗ trợ DNS theo tên container/service trong network và cho phép publish cổng có kiểm soát. Host mode thường không cần thiết cho trường hợp này; none sẽ chặn kết nối mà service cần.

## 13. Checklist trước khi triển khai

- Đã xác định ứng dụng cần network access nào và vì sao.
- Host mode chỉ được chọn khi cần dùng host network stack.
- Với host mode, đã kiểm tra port conflict, bind address, firewall và DNS.
- Không dùng -p để kỳ vọng ánh xạ cổng trong host mode.
- Đã kiểm tra khác biệt runtime giữa Linux Engine và Docker Desktop.
- Với none mode, đã xác nhận ứng dụng không cần DNS hoặc endpoint bên ngoài.
- Đã kiểm tra loopback, Unix socket, volume và IPC có thể tạo kênh giao tiếp nào.
- Đã giới hạn user, capabilities, mount và resource theo nhu cầu.
- Đã thử nghiệm network mode trong môi trường tương đương production.
- Đã ghi nhận lý do chọn mode và các cổng/đường giao tiếp được phép.

## 14. Nguyên tắc kết luận

Host mode cho phép container dùng chung network stack của host, giảm một lớp network isolation và khiến port, loopback, route cùng firewall gắn trực tiếp với host. Nó phù hợp với workload có nhu cầu rõ ràng về host networking, nhưng cần quản lý port conflict, bind address và chính sách firewall như với tiến trình chạy trên host.

None mode giữ network namespace riêng và chỉ cung cấp loopback, phù hợp với tác vụ không cần kết nối IP bên ngoài. Nó vẫn cho phép các tiến trình trong container giao tiếp qua loopback và không ngăn các kênh Unix socket, volume hoặc IPC đã được cấp.

Hãy chọn network mode theo luồng giao tiếp thực tế, kiểm tra cấu hình trên runtime đích và đánh giá cả namespace, mount, user, capability cùng firewall. Bridge vẫn là lựa chọn thông thường cho service cần giao tiếp container-to-container; host và none là các chế độ chuyên biệt khi yêu cầu mạng và phạm vi cô lập đã được xác định rõ.
