# Quan sát kết nối bằng network inspect và công cụ chẩn đoán mạng

Trong chương **Mạng container, DNS và công bố dịch vụ**, bài học này hướng dẫn cách quan sát cấu hình mạng của Docker network và container, sau đó kết hợp các công cụ Linux để tìm vị trí gây lỗi kết nối. Một lệnh ping thất bại hoặc request HTTP timeout chỉ cho biết giao tiếp chưa thành công; để tìm nguyên nhân, cần xác định container đang tham gia network nào, được cấp IP và route ra sao, DNS phân giải thế nào, cổng dịch vụ có lắng nghe không và packet bị dừng ở đâu.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khả năng đọc thông tin network và dùng công cụ chẩn đoán giúp vận hành container có bằng chứng, phân biệt lỗi cấu hình Docker với lỗi DNS, routing, firewall hoặc ứng dụng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Liệt kê và kiểm tra network bằng docker network ls và docker network inspect.
- Đọc driver, scope, subnet, gateway, IPAM, options và endpoint trong kết quả inspect.
- Kiểm tra network attachment, IP, MAC, route, DNS và port mapping của container.
- Phân biệt network mode bridge, host, none và container.
- Kiểm tra DNS, khả năng kết nối TCP/UDP và trạng thái socket của ứng dụng.
- Dùng ip, bridge, ss, curl, nc và tcpdump để thu thập bằng chứng trên Linux.
- Chẩn đoán theo từng lớp từ cấu hình network đến ứng dụng.
- Nhận diện khác biệt khi Docker daemon chạy từ xa, Docker Desktop hoặc Podman rootless.

## 1. Nguyên tắc chẩn đoán: đi từ cấu hình đến đường đi của packet

Khi một container không truy cập được dịch vụ, không nên bắt đầu bằng cách thay đổi firewall hoặc khởi động lại toàn bộ Docker. Trước hết cần mô tả chính xác kết nối mong muốn:

- Container nguồn là container nào, đang ở network nào?
- Container đích là container khác, host service hay địa chỉ bên ngoài?
- Kết nối dùng tên DNS hay IP trực tiếp?
- Giao thức là TCP, UDP hay ICMP?
- Cổng đích là cổng nội bộ của container hay cổng đã publish trên host?
- Lỗi là DNS không phân giải, connection refused, timeout hay ứng dụng trả HTTP error?

Một luồng kiểm tra thực tế:

1. Xác định container và network bằng Docker inspect.
2. Đọc subnet, gateway, endpoint và network mode.
3. Kiểm tra IP, route, neighbor và DNS bên trong container.
4. Xác nhận tiến trình đích đang lắng nghe đúng địa chỉ và port.
5. Kiểm tra đường đi qua bridge, route, firewall và NAT nếu có.
6. Dùng packet capture khi các lớp trên chưa giải thích được lỗi.
7. Thay đổi một cấu hình cụ thể rồi kiểm tra lại cùng phép thử.

~~~mermaid
flowchart TD
    A["Xác định nguồn, đích, giao thức và port"] --> B["docker network ls / inspect"]
    B --> C["docker inspect container"]
    C --> D["Kiểm tra IP, route, DNS"]
    D --> E["Kiểm tra socket và ứng dụng đích"]
    E --> F["Kiểm tra bridge, route, firewall, NAT"]
    F --> G{"Đã xác định điểm lỗi?"}
    G -->|Chưa| H["tcpdump và đối chiếu hai đầu"]
    H --> G
    G -->|Rồi| I["Sửa một nguyên nhân cụ thể"]
    I --> J["Lặp lại phép thử và ghi nhận"]
~~~

Mục tiêu là tìm được lớp đầu tiên mà dữ liệu không đi qua như dự kiến. Nếu DNS trả về sai địa chỉ, chưa cần phân tích NAT. Nếu TCP handshake đã thành công nhưng HTTP trả 500, đường mạng cơ bản có thể đang hoạt động và cần xem log ứng dụng.

## 2. Liệt kê network với docker network ls

Bắt đầu bằng cách xem các network mà Docker daemon đang quản lý:

~~~bash
docker network ls
~~~

Ví dụ kết quả:

~~~text
NETWORK ID     NAME       DRIVER    SCOPE
a1b2c3d4e5f6   bridge     bridge    local
b2c3d4e5f6a1   host       host      local
c3d4e5f6a1b2   none       null      local
d4e5f6a1b2c3   app-net    bridge    local
~~~

Các cột quan trọng:

- **NETWORK ID:** định danh network trong daemon.
- **NAME:** tên dùng trong lệnh run, connect, disconnect và inspect.
- **DRIVER:** loại network driver, ví dụ bridge, host, overlay hoặc macvlan.
- **SCOPE:** phạm vi quản lý, thường là local hoặc swarm.

Có thể lọc theo driver:

~~~bash
docker network ls --filter driver=bridge
~~~

Hoặc lọc theo tên:

~~~bash
docker network ls --filter name=app-net
~~~

Network mặc định thường gồm bridge, host và none. User-defined network được tạo theo nhu cầu ứng dụng. Không nên suy ra toàn bộ cấu hình chỉ từ tên hoặc driver; dùng inspect để xem chi tiết.

## 3. Đọc docker network inspect

Lệnh trọng tâm:

~~~bash
docker network inspect app-net
~~~

Lệnh trả về cấu hình network dưới dạng JSON. Một số trường thường gặp:

| Trường | Ý nghĩa |
|---|---|
| Name | Tên network |
| Id | ID network |
| Created | Thời điểm tạo |
| Scope | Phạm vi quản lý |
| Driver | Network driver |
| EnableIPv6 | IPv6 có được bật hay không |
| IPAM | Cấu hình quản lý địa chỉ IP |
| IPAM.Config | Subnet, gateway và IP range |
| Options | Tùy chọn riêng của driver |
| Internal | Network có được đánh dấu internal hay không |
| Attachable | Có cho phép workload attach theo policy/driver hay không |
| Containers | Endpoint/container đang gắn vào network |

Ví dụ rút gọn của một user-defined bridge:

~~~json
[
  {
    "Name": "app-net",
    "Driver": "bridge",
    "Scope": "local",
    "EnableIPv6": false,
    "IPAM": {
      "Config": [
        {
          "Subnet": "172.25.0.0/24",
          "Gateway": "172.25.0.1"
        }
      ]
    },
    "Containers": {
      "container-id": {
        "Name": "app-a",
        "IPv4Address": "172.25.0.2/24",
        "MacAddress": "02:42:ac:19:00:02"
      }
    }
  }
]
~~~

Đây là ví dụ minh họa cấu trúc, không phải output cố định của mọi phiên bản. Network có thể có nhiều subnet, IPv6, endpoint rỗng hoặc trường khác tùy driver và cấu hình.

### Kiểm tra một vài trường bằng format

Không phải lúc nào cũng cần đọc toàn bộ JSON. Có thể dùng Go template:

~~~bash
docker network inspect --format '{{.Name}} {{.Driver}} {{.Scope}}' app-net
docker network inspect --format '{{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Options}}' app-net
~~~

Liệt kê container endpoint trong network:

~~~bash
docker network inspect --format '{{range $id, $c := .Containers}}{{$c.Name}} {{$c.IPv4Address}} {{$c.MacAddress}}{{println}}{{end}}' app-net
~~~

Nếu có jq, có thể xử lý JSON thuận tiện hơn:

~~~bash
docker network inspect app-net | jq '.[0] | {Name, Driver, Scope, IPAM, Containers}'
~~~

Cần phân biệt network tồn tại với endpoint đang hoạt động. Một network có thể còn tồn tại dù không có container nào đang kết nối vào nó.

## 4. Kiểm tra cấu hình mạng của container bằng docker inspect

Network inspect cho biết cấu hình ở cấp network. Docker inspect trên container cho biết network mà container thực sự tham gia.

~~~bash
docker inspect app-a
~~~

Để tập trung vào network attachment:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' app-a
~~~

Thông tin thường bao gồm:

- Network name và network ID.
- Endpoint ID.
- Địa chỉ MAC.
- IPv4Address và IPv6Address.
- Gateway của endpoint.
- IPAMConfig nếu endpoint có cấu hình riêng.

Kiểm tra network mode:

~~~bash
docker inspect --format '{{.HostConfig.NetworkMode}}' app-a
~~~

Kiểm tra port mapping mà Docker ghi nhận:

~~~bash
docker inspect --format '{{json .NetworkSettings.Ports}}' app-a
docker port app-a
~~~

Không nhầm trường ExposedPorts trong image/container config với port đã publish. Chỉ khai báo EXPOSE trong Dockerfile không tự mở cổng trên host. Muốn publish, cần cấu hình -p hoặc --publish khi tạo container.

### So sánh network của hai container

Có thể inspect từng container:

~~~bash
docker inspect --format '{{.Name}} {{json .NetworkSettings.Networks}}' app-a
docker inspect --format '{{.Name}} {{json .NetworkSettings.Networks}}' app-b
~~~

Nếu hai container cần giao tiếp trực tiếp bằng tên trên user-defined bridge, hãy xác nhận chúng cùng được gắn vào network phù hợp. Một container có thể tham gia nhiều network và có nhiều địa chỉ IP.

Kết quả inspect phản ánh trạng thái mà Docker daemon quản lý. Nếu cấu hình vừa thay đổi, cần kiểm tra lại sau khi thao tác hoàn tất; container đang chạy có thể không nhận mọi thay đổi theo cách người vận hành kỳ vọng nếu cần recreate.

## 5. Hiểu network mode trước khi tìm veth và bridge

Không phải mọi container đều dùng veth pair và Linux bridge. Kiểm tra NetworkMode trước khi đi sâu vào host interface.

| Network mode | Hành vi | Hướng kiểm tra |
|---|---|---|
| bridge | Container có network namespace riêng và kết nối vào bridge network | Network inspect, IP, veth, bridge, route |
| host | Container dùng network namespace của host trên Linux | Socket và interface trên host; không giả định có veth riêng |
| none | Không gắn network bên ngoài, thường chỉ có loopback | Kiểm tra cấu hình cô lập có chủ ý |
| container:<id/name> | Chia sẻ network namespace với container được chỉ định | Kiểm tra container sở hữu namespace và tiến trình liên quan |

Host mode có khác biệt theo nền tảng. Trên Docker Engine Linux, container dùng network stack host và không có IP riêng theo cách bridge. Docker Desktop có cách triển khai host networking phụ thuộc phiên bản và cấu hình.

Với none, ứng dụng có thể chạy nhưng không có đường mạng đến dịch vụ khác. Đó có thể là chủ ý bảo mật, không phải lỗi.

## 6. Kiểm tra địa chỉ IP, interface và route trong container

Nếu image có các công cụ iproute2, có thể chạy:

~~~bash
docker exec app-a ip -br addr
docker exec app-a ip route
docker exec app-a ip neigh
~~~

Các lệnh trả lời ba câu hỏi:

- **ip addr:** container có interface nào và địa chỉ nào?
- **ip route:** packet đến subnet hoặc địa chỉ đích sẽ đi qua interface/gateway nào?
- **ip neigh:** container đã phân giải MAC cho các địa chỉ IPv4/IPv6 lân cận chưa?

Nếu image tối giản không có lệnh ip, có thể dùng một container chẩn đoán tạm thời gắn vào cùng network, hoặc dùng nsenter từ Linux host. Công cụ chẩn đoán tạm phải có quyền và network attachment phù hợp; không cần cài thêm package vào image production chỉ để kiểm tra một lần.

Trên Linux host, lấy PID container:

~~~bash
PID=$(docker inspect --format '{{.State.Pid}}' app-a)
sudo nsenter -t "$PID" -n ip -br addr
sudo nsenter -t "$PID" -n ip route
sudo nsenter -t "$PID" -n ip neigh
~~~

Các lệnh nsenter cần quyền thích hợp và chỉ nên dùng khi PID thuộc container đang chạy. Chúng chạy lệnh trong network namespace của tiến trình được chỉ định.

## 7. Kiểm tra DNS và phân giải tên container

Trên user-defined bridge network của Docker, embedded DNS thường cho phép container tra cứu tên container hoặc network alias trên cùng network. Bên trong container, cấu hình DNS thường trỏ đến địa chỉ resolver nội bộ của Docker, ví dụ 127.0.0.11.

Kiểm tra cấu hình resolver:

~~~bash
docker exec app-a cat /etc/resolv.conf
~~~

Kiểm tra phân giải tên:

~~~bash
docker exec app-a getent hosts app-b
~~~

Nếu có nslookup hoặc dig:

~~~bash
docker exec app-a nslookup app-b
docker exec app-a dig app-b
~~~

Các tiện ích trên có thể không có sẵn trong image. Hãy chọn công cụ phù hợp hoặc dùng container chẩn đoán cùng network.

Khi DNS không phân giải được, kiểm tra lần lượt:

1. Hai container có cùng network hoặc có alias được chia sẻ không?
2. Tên được truy vấn có đúng container name hoặc network alias không?
3. Container có file resolv.conf và resolver phù hợp không?
4. Network có cấu hình DNS đặc biệt hoặc tùy chọn tắt embedded DNS không?
5. Có firewall hoặc policy chặn truy vấn DNS không?
6. Ứng dụng có cache DNS cũ hoặc dùng resolver riêng không?

Default bridge có hành vi phân giải tên khác với user-defined bridge. Không nên mặc định rằng tên container luôn được DNS phân giải trên mọi loại network.

Nếu dùng Podman, khả năng phân giải tên phụ thuộc network backend và cấu hình DNS plugin/Netavark. Cần kiểm tra network inspect và cấu hình runtime thay vì áp dụng máy móc hành vi Docker.

## 8. Phân biệt lỗi DNS, TCP, HTTP và ứng dụng

Một phép thử nên tách các tầng:

| Kết quả | Điều thường được gợi ý | Kiểm tra tiếp |
|---|---|---|
| Không phân giải được tên | DNS hoặc network alias | resolv.conf, getent, nslookup, network attachment |
| Ping IP thất bại | ICMP bị chặn hoặc lỗi đường mạng | route, neighbor, firewall, tcpdump |
| TCP connection refused | Đã tới host/đích nhưng không có listener phù hợp hoặc có thiết bị chủ động từ chối | socket listen, bind address, port |
| TCP timeout | Packet bị drop, sai route, firewall hoặc đích không phản hồi | route, firewall, tcpdump hai đầu |
| TCP kết nối được nhưng HTTP 404/500 | Đường TCP hoạt động; vấn đề ở HTTP route hoặc ứng dụng | URL/path, reverse proxy, application logs |
| Chỉ lỗi khi dùng hostname | DNS, alias hoặc cache DNS | so sánh request bằng IP và hostname |
| Chỉ lỗi từ bên ngoài host | Publish port, firewall host hoặc đường vào host | docker port, host listener, DNAT/firewall |

Ping không phải phép thử đầy đủ cho TCP hoặc HTTP. Một firewall có thể chặn ICMP nhưng vẫn cho TCP; ngược lại ping thành công không chứng minh ứng dụng đang lắng nghe đúng port.

## 9. Kiểm tra ứng dụng có lắng nghe đúng địa chỉ và port không

Trên container đích, xem socket:

~~~bash
docker exec app-b ss -lntup
~~~

Nếu image không có ss, có thể kiểm tra từ host namespace hoặc dùng công cụ chẩn đoán. Xác định:

- Tiến trình có đang lắng nghe không?
- Port có đúng với port mà client gọi không?
- Ứng dụng bind vào 0.0.0.0, địa chỉ interface hay chỉ 127.0.0.1?
- Ứng dụng đang dùng TCP hay UDP?
- Tiến trình có khởi động thành công hay đã thoát?

Nếu ứng dụng chỉ bind 127.0.0.1 trong container, container khác không thể truy cập listener đó qua địa chỉ IP của container. Dịch vụ cần nhận kết nối từ network thường phải bind vào địa chỉ phù hợp, chẳng hạn 0.0.0.0 hoặc IP interface.

Kiểm tra log:

~~~bash
docker logs --tail 100 app-b
docker logs --since 5m app-b
~~~

Log có thể cho biết ứng dụng bind port nào, có lỗi khởi tạo hoặc từ chối request hay không.

## 10. Kiểm tra kết nối TCP và HTTP từ container nguồn

Khi DNS đã phân giải và biết port đích, thử TCP:

~~~bash
docker exec app-a nc -vz -w 3 app-b 8080
~~~

Tùy phiên bản netcat, cú pháp và thông báo có thể khác. Nếu không có nc, dùng curl cho HTTP:

~~~bash
docker exec app-a curl -v --connect-timeout 3 http://app-b:8080/health
~~~

Khi kiểm tra HTTPS, quan sát cả quá trình TLS và chứng chỉ:

~~~bash
docker exec app-a curl -v --connect-timeout 5 https://api.internal.example/health
~~~

Nếu ứng dụng dùng UDP, cần công cụ phù hợp như netcat ở chế độ UDP hoặc client giao thức thực tế. Một kết quả TCP thành công không chứng minh UDP hoạt động.

Khi kiểm tra bằng IP trực tiếp, có thể tạm phân biệt DNS với đường mạng:

~~~bash
docker exec app-a curl -v --connect-timeout 3 http://172.25.0.3:8080/health
~~~

Nếu truy cập bằng IP thành công nhưng bằng tên thất bại, tập trung vào DNS/alias. Nếu cả hai đều thất bại, tiếp tục kiểm tra socket, route và packet path.

## 11. Kiểm tra port publishing từ host

Với container có publish port:

~~~bash
docker run -d --name web \
  -p 8080:80 \
  nginx:alpine
~~~

Xem mapping:

~~~bash
docker port web
docker inspect --format '{{json .NetworkSettings.Ports}}' web
~~~

Có thể kiểm tra từ chính host:

~~~bash
curl -v http://127.0.0.1:8080/
~~~

Nếu client bên ngoài cần truy cập, thử từ một máy khác bằng địa chỉ IP hoặc hostname của host. Phải xem port được bind vào loopback hay mọi interface. Ví dụ:

- -p 8080:80 thường publish trên các địa chỉ host phù hợp theo mặc định của Docker.
- -p 127.0.0.1:8080:80 chỉ bind vào loopback IPv4 của host.
- -p 192.0.2.10:8080:80 bind vào địa chỉ host cụ thể nếu địa chỉ đó tồn tại và được hỗ trợ.

Port publish không giống lệnh EXPOSE. EXPOSE là metadata mô tả port ứng dụng dự kiến dùng; nó không tạo mapping host.

Nếu container cùng user-defined bridge, container khác thường gọi trực tiếp container bằng DNS name và port nội bộ. Không cần vòng qua port publish trên host trừ khi kiến trúc yêu cầu.

## 12. Quan sát Linux bridge, veth và FDB trên host

Trên Linux host, các lệnh sau giúp quan sát thiết bị:

~~~bash
ip -br link
ip -br addr
ip route
bridge link
bridge fdb show
~~~

Ý nghĩa:

- ip -br link: trạng thái link và tên interface ở dạng ngắn.
- ip -br addr: địa chỉ gắn trên interface.
- ip route: route của host.
- bridge link: các port được gắn vào bridge.
- bridge fdb show: bảng MAC forwarding database.

Tên bridge do Docker tạo cho user-defined bridge thường có prefix br- theo ID network; default bridge thường là docker0. Tên veth có thể thay đổi khi endpoint được tạo lại. Hãy dùng network inspect để lấy ID và ánh xạ với interface thực tế.

Có thể xem chi tiết bridge:

~~~bash
ip -d link show type bridge
ip -d link show docker0
bridge vlan show
~~~

Không phải mọi bridge đều bật VLAN filtering hoặc có cấu hình VLAN. Chỉ dùng bridge vlan show khi cần điều tra VLAN.

## 13. Kiểm tra firewall, forwarding và NAT

Nếu container cùng bridge giao tiếp được nhưng không ra được subnet khác hoặc Internet, kiểm tra host routing và firewall.

Trạng thái IPv4 forwarding:

~~~bash
sysctl net.ipv4.ip_forward
~~~

Xem rule nftables:

~~~bash
sudo nft list ruleset
~~~

Trên hệ thống dùng iptables:

~~~bash
sudo iptables -S
sudo iptables -t nat -S
sudo iptables -L -n -v
~~~

Docker có thể tạo rule firewall để thực hiện forwarding, isolation và NAT. Rule cụ thể phụ thuộc Docker version, firewall backend và cấu hình daemon. Podman/Netavark cũng có thể quản lý rule theo cách riêng.

Khi thấy packet đến interface host nhưng không đi ra interface tiếp theo, cần xem:

- IP forwarding có bật không?
- Host có route đến mạng đích không?
- Firewall chain hoặc nftables rule có drop packet không?
- NAT/masquerade có áp dụng đúng subnet và interface không?
- Chính sách firewall có thay đổi sau khi runtime tạo network không?

Không xóa toàn bộ rule firewall hoặc flush ruleset như bước thử đầu tiên. Việc đó có thể làm lộ dịch vụ hoặc phá vỡ kết nối của host và workload khác. Hãy xác định rule cụ thể và thay đổi có kiểm soát.

## 14. Dùng ss để xem socket trên host

Lệnh ss giúp kiểm tra socket đang lắng nghe hoặc kết nối:

~~~bash
sudo ss -lntup
sudo ss -tnp
sudo ss -uap
~~~

Các tùy chọn thường gặp:

- -l: chỉ socket listening.
- -n: hiển thị port và địa chỉ dạng số.
- -t: TCP.
- -u: UDP.
- -p: hiển thị tiến trình khi có đủ quyền.

Nếu port được publish nhưng không thấy tiến trình docker-proxy lắng nghe, điều đó không tự chứng minh publish bị lỗi. Docker có thể triển khai port forwarding chủ yếu bằng firewall/NAT mà không cần userland proxy cho mọi cấu hình. Hãy kết hợp docker port, inspect và firewall rules.

## 15. Dùng tcpdump để xác định packet dừng ở đâu

Khi inspect, route và socket chưa giải thích được lỗi, packet capture giúp quan sát lưu lượng thực tế. Trên Linux host, tcpdump có thể bắt trên interface cụ thể hoặc toàn bộ interface:

~~~bash
sudo tcpdump -ni any host 172.25.0.3 and port 8080
~~~

Một số ví dụ:

~~~bash
# Xem ARP trên bridge
sudo tcpdump -ni br-app arp

# Xem TCP đến port ứng dụng
sudo tcpdump -ni any 'tcp port 8080'

# Xem DNS UDP/TCP
sudo tcpdump -ni any 'port 53'

# Xem lưu lượng trên một veth cụ thể
sudo tcpdump -ni veth-a-host
~~~

Nếu interface có tên khác, thay bằng tên thực tế. Có thể cần quyền root hoặc capability phù hợp.

Đọc kết quả theo đường đi:

- Không thấy packet rời container nguồn: kiểm tra ứng dụng, route và namespace nguồn.
- Thấy packet trên veth phía host nhưng không đến bridge/đích: kiểm tra bridge port, FDB, VLAN và firewall.
- Thấy SYN đến container đích nhưng không có SYN-ACK hoặc RST: kiểm tra listener, firewall và namespace đích.
- Thấy SYN và RST: thường có thiết bị/stack ở đích chủ động từ chối hoặc không có listener.
- Thấy bắt tay TCP thành công nhưng HTTP lỗi: kiểm tra TLS, reverse proxy và ứng dụng.
- Thấy request đi ra nhưng response không quay lại: kiểm tra route ngược, NAT, firewall và mạng upstream.

Một packet capture trên any có thể hiển thị cùng một packet nhiều lần khi nó đi qua nhiều interface. Không đếm số dòng như số request độc lập; đối chiếu interface, tuple nguồn/đích và timestamp.

## 16. Kiểm tra network attachment động

Container có thể được kết nối hoặc ngắt khỏi user-defined network khi đang chạy:

~~~bash
docker network connect app-net app-a
docker network disconnect app-net app-a
~~~

Sau mỗi thay đổi, kiểm tra lại:

~~~bash
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' app-a
~~~

Nếu container có nhiều network, kiểm tra route và gateway thực tế. Một container đa mạng có thể có nhiều interface; default route và lựa chọn source address ảnh hưởng đường đi của packet.

Khi disconnect, hãy xác nhận container còn network khác để duy trì kết nối quản trị nếu cần. Tránh ngắt network đang dùng bởi workload production khi chưa có phương án truy cập thay thế.

## 17. Chẩn đoán theo tình huống

### Tình huống A: hai container không phân giải được tên nhau

Kiểm tra:

~~~bash
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' app-a
docker inspect --format '{{json .NetworkSettings.Networks}}' app-b
docker exec app-a cat /etc/resolv.conf
docker exec app-a getent hosts app-b
~~~

Xác nhận hai container cùng network và tên/alias đúng. Nếu dùng default bridge, cân nhắc chuyển sang user-defined bridge nếu cần DNS theo tên container.

### Tình huống B: phân giải được tên nhưng TCP timeout

Kiểm tra IP và route:

~~~bash
docker exec app-a ip addr
docker exec app-a ip route
docker exec app-a ip neigh
~~~

Trên container đích:

~~~bash
docker exec app-b ss -lntup
docker logs --tail 100 app-b
~~~

Nếu listener đúng, bắt packet bằng tcpdump ở veth/bridge và kiểm tra firewall.

### Tình huống C: TCP connection refused

Xác nhận ứng dụng có lắng nghe đúng port và bind address. Nếu tiến trình chỉ bind 127.0.0.1, thay cấu hình bind để nhận kết nối từ interface container. Kiểm tra log startup và port mà ứng dụng thực sự mở.

### Tình huống D: container truy cập nhau được nhưng không ra Internet

Kiểm tra default route trong container, gateway bridge, IP forwarding, host route, NAT/masquerade, firewall và DNS. Thử kết nối đến một IP ngoài trước để tách DNS khỏi routing; sau đó kiểm tra phân giải tên.

### Tình huống E: truy cập được từ host nhưng không từ máy ngoài

Kiểm tra địa chỉ bind của port publish, firewall host, security group/network ACL ở hạ tầng, route vào host và dịch vụ có lắng nghe đúng port. Dùng docker port và inspect để xác nhận mapping.

### Tình huống F: request đến được ứng dụng nhưng phản hồi sai

Đường mạng đã chuyển request đến ứng dụng. Xem application logs, HTTP path, Host header, TLS, reverse proxy, authentication và dependency phía sau.

## 18. Khác biệt khi dùng Docker Desktop, remote daemon và Podman

### Docker daemon từ xa

Docker CLI có thể điều khiển daemon qua context:

~~~bash
docker context ls
docker context show
docker context inspect
~~~

Khi daemon chạy trên máy khác, các lệnh inspect phản ánh network trên máy daemon. localhost, filesystem bind mount và interface host được hiểu theo môi trường daemon, không phải nhất thiết là máy đang gõ lệnh.

Ví dụ, publish -p 8080:80 mở port trên host chạy daemon. Nếu CLI đang ở laptop nhưng daemon ở server từ xa, truy cập localhost:8080 trên laptop không tự động đi đến server.

### Docker Desktop

Trên Windows và macOS, Docker Engine thường chạy trong môi trường Linux VM hoặc lớp backend do Docker Desktop quản lý. Interface bridge và veth bên trong VM có thể không xuất hiện trực tiếp trong danh sách interface của hệ điều hành desktop. Ưu tiên dùng docker network inspect, docker inspect, logs và công cụ chẩn đoán bên trong môi trường Linux mà daemon quản lý.

### Podman

Các lệnh tương ứng thường gồm:

~~~bash
podman network ls
podman network inspect app-net
podman inspect app-a
podman port app-a
~~~

Podman rootful có thể sử dụng bridge do Netavark quản lý. Rootless có thể dùng pasta hoặc slirp4netns; đường đi packet không nhất thiết có veth pair nối trực tiếp vào bridge host. Xác định network backend và chế độ rootful/rootless trước khi dùng công cụ Linux để suy luận.

## 19. Checklist chẩn đoán kết nối

- [ ] Xác định chính xác source, destination, protocol và destination port.
- [ ] Xác nhận daemon/context đang điều khiển đúng host.
- [ ] Liệt kê network và kiểm tra driver, scope, subnet, gateway.
- [ ] Kiểm tra container có được gắn vào network dự kiến.
- [ ] Kiểm tra network mode: bridge, host, none hay container.
- [ ] Xác minh IP, MAC, interface và route bên trong container.
- [ ] Kiểm tra DNS resolver, hostname và network alias.
- [ ] Xác nhận tiến trình đích đang listen đúng protocol, port và bind address.
- [ ] Thử kết nối bằng IP để tách DNS khỏi đường mạng.
- [ ] Kiểm tra port publish nếu client truy cập qua host.
- [ ] Kiểm tra bridge, veth, FDB, forwarding và firewall trên Linux host.
- [ ] Dùng tcpdump khi cần xác định packet xuất hiện hoặc biến mất ở đâu.
- [ ] Đọc log ứng dụng và kiểm tra response ở tầng giao thức.
- [ ] Thay đổi một nguyên nhân cụ thể rồi lặp lại cùng phép thử.
- [ ] Ghi lại cấu hình trước/sau và kết quả để có thể tái hiện sự cố.

## Những nhầm lẫn thường gặp

### docker network inspect cho biết toàn bộ trạng thái ứng dụng

Inspect cung cấp cấu hình network và endpoint do daemon quản lý. Nó không chứng minh tiến trình đang listen, DNS request thành công hay firewall cho phép packet.

### Container có IP là chắc chắn kết nối được

Có IP chỉ là một điều kiện. Route, neighbor resolution, bridge, firewall, listener và ứng dụng vẫn có thể gây lỗi.

### Ping thất bại nghĩa là TCP cũng thất bại

ICMP có thể bị chặn trong khi TCP vẫn hoạt động. Dùng phép thử đúng giao thức và port của ứng dụng.

### EXPOSE đồng nghĩa port đã mở trên host

EXPOSE là metadata của image. Muốn publish port ra host, cần cấu hình publish khi tạo container và kiểm tra mapping thực tế.

### Connection refused và timeout là cùng một lỗi

Refused thường cho thấy kết nối bị từ chối chủ động hoặc không có listener phù hợp. Timeout thường gợi ý packet bị drop, route sai hoặc đích không phản hồi.

### localhost trong container là host hoặc container khác

127.0.0.1 luôn là loopback của network namespace hiện tại. Để gọi container khác, dùng DNS name/IP trên network chung; để gọi host, dùng cơ chế địa chỉ host phù hợp với nền tảng.

### Mọi container đều có veth pair trên host

Host mode, none, container network mode, rootless networking và các backend khác có thể có cấu trúc khác. Kiểm tra network mode và runtime trước khi tìm veth.

### Có thể flush firewall để thử nhanh

Flush rule có thể làm hở dịch vụ hoặc phá kết nối của host. Thu thập rule và packet trước, sau đó sửa đúng policy liên quan.

## Tự kiểm tra

1. docker network ls và docker network inspect cung cấp hai mức thông tin nào?
2. Trường IPAM.Config và Containers trong kết quả inspect giúp trả lời những câu hỏi gì?
3. Làm thế nào để xem network attachment và IP của một container bằng docker inspect?
4. Vì sao cần kiểm tra NetworkMode trước khi tìm veth pair?
5. Làm thế nào để phân biệt lỗi DNS với lỗi TCP bằng cách thử hostname và IP?
6. Connection refused khác timeout ở điểm nào?
7. EXPOSE khác publish port bằng -p như thế nào?
8. Những lệnh Linux nào giúp quan sát bridge port, FDB, route và socket listener?
9. tcpdump có thể giúp xác định packet bị dừng ở lớp nào ra sao?
10. Vì sao localhost có ý nghĩa khác khi Docker daemon chạy từ xa?
11. Podman rootless có thể khác Docker bridge rootful ở điểm nào khi chẩn đoán?
12. Hãy xây dựng quy trình điều tra khi container A phân giải được container B nhưng không kết nối được TCP port 8080.

Khi kết hợp network inspect với kiểm tra IP, route, DNS, socket, firewall và packet capture, người học có thể xác định nguyên nhân kết nối theo từng lớp và sửa đúng thành phần đang gây lỗi.

