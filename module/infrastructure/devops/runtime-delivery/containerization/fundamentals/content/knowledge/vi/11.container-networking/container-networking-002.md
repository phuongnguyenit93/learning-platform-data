# Veth pair, Linux bridge và vai trò kết nối container trên cùng host

Trong chương **Mạng container, DNS và công bố dịch vụ**, bài học này giải thích cách các container trên cùng một host có thể trao đổi dữ liệu qua cặp giao diện ảo veth và Linux bridge. Đây là nền tảng của kiểu mạng bridge phổ biến trong Docker trên Linux: mỗi container có network namespace riêng, một đầu veth nằm trong namespace đó, đầu còn lại nối vào bridge trong network namespace của host.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu veth pair và bridge giúp giải thích luồng gói tin thực tế, cách container cùng subnet giao tiếp và vai trò của host khi định tuyến ra mạng bên ngoài.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của network namespace, veth pair và Linux bridge.
- Mô tả cách một đầu veth được đặt trong container network namespace và đầu còn lại được nối vào bridge trên host.
- Giải thích cách bridge học địa chỉ MAC và chuyển tiếp frame giữa các cổng.
- Mô tả luồng ARP, unicast và broadcast khi hai container cùng subnet trao đổi dữ liệu.
- Phân biệt chuyển mạch Layer 2 trong cùng bridge với định tuyến Layer 3 qua gateway.
- Hiểu vai trò của địa chỉ gateway, IP forwarding, firewall và NAT khi container truy cập mạng ngoài.
- Tạo một mạng bridge bằng Docker và quan sát thiết bị bằng lệnh Linux.
- Nhận diện các lỗi thường gặp như sai subnet, interface chưa up, thiếu route hoặc firewall chặn lưu lượng.

## 1. Các thành phần trong mạng bridge của container

Một container có network namespace riêng. Namespace này cung cấp góc nhìn mạng độc lập gồm interface, địa chỉ IP, bảng route, neighbor table và một số cấu hình mạng khác. Container thường nhìn thấy một interface Ethernet như **eth0**, nhưng interface đó không phải card mạng vật lý riêng.

Trên Linux, một mạng bridge điển hình gồm ba thành phần:

- **Network namespace:** cô lập cấu hình mạng của từng container.
- **Veth pair:** cặp giao diện Ethernet ảo nối hai network namespace hoặc nối một namespace với host.
- **Linux bridge:** thiết bị chuyển mạch Layer 2 trong kernel, kết nối nhiều cổng Ethernet ảo vào cùng một miền mạng.

Sơ đồ khái niệm:

~~~mermaid
flowchart TB
    subgraph HOST["Host network namespace"]
      direction TB
      BR["Linux bridge br-app"]
      VAH["veth-a-host"] --- BR
      VBH["veth-b-host"] --- BR
      GW["Địa chỉ gateway trên bridge"]
      GW --- BR
    end
    subgraph NSA["Container A network namespace"]
      AETH["eth0"]
      AAPP["Ứng dụng A"]
      AAPP --- AETH
    end
    subgraph NSB["Container B network namespace"]
      BETH["eth0"]
      BAPP["Ứng dụng B"]
      BAPP --- BETH
    end
    AETH --- VAH
    BETH --- VBH
~~~

Sơ đồ mô tả quan hệ kết nối. Mỗi đường nối giữa eth0 của container và cổng bridge trên host là một veth pair: hai đầu của cùng một cặp, không phải một dây mạng vật lý.

Bridge hoạt động như switch Layer 2. Nó chuyển tiếp Ethernet frame dựa trên địa chỉ MAC đích và bảng forwarding database (FDB). Địa chỉ IP và subnet được cấu hình trên interface của container; bridge không cần một địa chỉ IP để thực hiện việc chuyển mạch. Địa chỉ IP trên bridge thường được dùng làm gateway cho subnet và điểm truy cập từ host.

## 2. Network namespace tạo ranh giới mạng cho container

Linux network namespace cô lập các tài nguyên mạng của một nhóm tiến trình. Hai container ở hai network namespace khác nhau có thể cùng dùng tên interface eth0 nhưng mỗi interface thuộc một namespace khác nhau.

Những thành phần thường được cô lập:

- Network interfaces và trạng thái link.
- Địa chỉ IPv4/IPv6 được gán cho interface.
- Bảng định tuyến.
- Neighbor table dùng cho ARP hoặc IPv6 Neighbor Discovery.
- Socket và port namespace.
- Một số tham số mạng như cấu hình forwarding trong phạm vi namespace.

Khi container được tạo và gắn vào một network, runtime hoặc network plugin thiết lập namespace, tạo interface, gán địa chỉ và cấu hình route theo network driver. Tiến trình trong container nhìn thấy cấu hình của namespace mà nó đang thuộc về.

Network namespace không tạo ra một kernel riêng. Các namespace vẫn dùng chung Linux kernel của host; chúng cô lập góc nhìn và tài nguyên mạng theo cơ chế kernel.

Có thể quan sát network namespace của tiến trình container trên Linux host. Với Docker, lấy PID của tiến trình chính:

~~~bash
docker inspect --format '{{.State.Pid}}' web-a
~~~

Sau đó dùng nsenter để chạy lệnh trong network namespace của tiến trình đó:

~~~bash
PID=$(docker inspect --format '{{.State.Pid}}' web-a)
sudo nsenter -t "$PID" -n ip addr
sudo nsenter -t "$PID" -n ip route
~~~

PID phải là PID hợp lệ của container đang chạy. Khi container dừng, tiến trình chính có thể không còn để dùng làm điểm tham chiếu namespace.

Không phải mọi network namespace đều xuất hiện dưới một tên dễ thấy trong danh sách **ip netns**. Runtime có thể giữ namespace bằng file descriptor hoặc đường dẫn riêng. Vì vậy, không thấy namespace trong **ip netns list** không có nghĩa container không có network namespace.

## 3. Veth pair là gì?

Veth (virtual Ethernet) là một cặp thiết bị mạng ảo luôn được tạo thành hai đầu liên kết. Khi một frame được gửi vào một đầu, kernel chuyển frame sang đầu còn lại như thể hai đầu được nối bằng một cáp Ethernet ảo.

Một cặp có thể được hình dung như sau:

~~~text
Container A namespace             Host network namespace

eth0  <====== veth pair ======>  veth-a-host
                                   |
                                   +---- Linux bridge br-app
~~~

Các đặc điểm quan trọng:

- Hai đầu veth là hai network interface độc lập nhưng được ghép thành một cặp.
- Mỗi đầu có thể được đặt trong một network namespace khác nhau.
- Một đầu có thể đổi tên thành eth0 trong container; đầu kia thường có tên do runtime tạo.
- Trạng thái link của hai đầu có liên quan: nếu một đầu bị xóa, đầu peer cũng mất.
- Veth chuyển Ethernet frame giữa hai đầu; việc định tuyến, lọc và chuyển mạch tiếp tục do các thành phần mạng khác đảm nhiệm.

Khi runtime tạo container trên bridge network, nó thường tạo veth pair, chuyển một đầu vào network namespace của container, đổi tên đầu đó thành eth0 và nối đầu còn lại vào bridge. Sau đó runtime gán IP, bật interface và cấu hình route.

Veth không tự cấp IP và cũng không tự quyết định container nào được phép giao tiếp. IPAM hoặc network manager cấp địa chỉ; bridge, routing, firewall và network policy quyết định cách lưu lượng được chuyển tiếp hoặc lọc.

## 4. Linux bridge là switch Layer 2 trong kernel

Linux bridge là một thiết bị mạng ảo hoạt động như Ethernet switch. Nó có thể có nhiều cổng, mỗi cổng thường là một network interface như veth, tap hoặc interface vật lý. Khi frame đi vào một cổng, bridge quyết định chuyển tiếp frame đến cổng phù hợp dựa trên MAC address và trạng thái forwarding.

Ví dụ:

~~~text
                  br-app
              /      |      \
         veth-a    veth-b   veth-c
            |         |        |
        Container A Container B Container C
~~~

Các container gắn vào cùng bridge có thể nằm trong cùng broadcast domain. Nếu IP của chúng thuộc cùng subnet và policy cho phép, chúng có thể giao tiếp trực tiếp qua Layer 2 mà không cần host định tuyến gói tin giữa các subnet.

### Bridge có cần địa chỉ IP không?

Không cần địa chỉ IP để thực hiện chức năng switch Layer 2. Bridge vẫn có thể chuyển frame giữa các port dù không gán IP.

Trong mạng container, host thường gán địa chỉ cho bridge, ví dụ 172.20.0.1/16. Địa chỉ đó đóng vai trò gateway cho container và cho phép host giao tiếp với các địa chỉ trong subnet. Vì vậy, cần phân biệt:

- Bridge device thực hiện chuyển mạch Ethernet.
- Địa chỉ IP gán trên bridge đại diện cho host ở subnet và thường là default gateway.
- Routing và NAT là chức năng khác, được thực hiện bởi IP stack, firewall và các rule tương ứng trên host.

## 5. Bridge học MAC và chuyển tiếp frame như thế nào?

Linux bridge duy trì forwarding database (FDB), ánh xạ địa chỉ MAC với cổng bridge mà địa chỉ đó được nhìn thấy. Khi nhận frame, bridge học địa chỉ MAC nguồn trên cổng nhận. Sau đó, nó dùng MAC đích để quyết định cổng chuyển tiếp.

Quy trình khái quát:

1. Frame đi vào bridge từ một port.
2. Bridge ghi nhận MAC nguồn và port nhận vào FDB.
3. Bridge tra MAC đích trong FDB.
4. Nếu đã biết port đích, bridge chuyển frame đến port đó, trừ trường hợp port đích chính là port nhận.
5. Nếu chưa biết MAC đích, bridge flood frame đến các port phù hợp trong cùng VLAN/broadcast domain, ngoại trừ port nhận.
6. Broadcast và một số multicast được chuyển tiếp theo quy tắc tương ứng.

Ví dụ FDB:

| MAC address | Port bridge |
|---|---|
| 02:42:ac:14:00:02 | veth-a-host |
| 02:42:ac:14:00:03 | veth-b-host |
| 02:42:ac:14:00:04 | veth-c-host |

Có thể xem FDB trên host:

~~~bash
bridge fdb show br br-app
~~~

Xem các port đang được gắn vào bridge:

~~~bash
bridge link
~~~

Bridge có thể học lại vị trí MAC khi thiết bị di chuyển hoặc trạng thái mạng thay đổi. FDB có cơ chế aging; entry động không nhất thiết tồn tại mãi. Vì vậy, khi chẩn đoán, cần kiểm tra trạng thái hiện tại thay vì giả định bảng MAC luôn cố định.

## 6. Luồng gói tin giữa hai container cùng bridge

Giả sử:

- Container A có IP 172.20.0.2/16.
- Container B có IP 172.20.0.3/16.
- Cả hai kết nối vào bridge br-app.
- Bridge có địa chỉ 172.20.0.1/16 trên host.

Vì A và B cùng subnet, A xác định B là đích trực tiếp. A cần biết MAC của B để tạo Ethernet frame. Nếu chưa có thông tin neighbor, A gửi ARP request broadcast để hỏi ai sở hữu IP 172.20.0.3.

Luồng trao đổi:

1. A phát ARP request trên eth0 trong network namespace của A.
2. Frame đi qua đầu veth của A trong namespace, sang peer veth trên host.
3. Bridge nhận frame broadcast và flood đến các port phù hợp, bao gồm port nối với B.
4. B nhận ARP request và gửi ARP reply chứa MAC của B.
5. Reply đi qua veth của B, vào bridge và được chuyển tiếp về port của A.
6. A lưu ánh xạ IP-to-MAC vào neighbor table.
7. A gửi Ethernet frame unicast đến MAC của B.
8. Bridge học MAC nguồn và chuyển frame đến port của B theo FDB.

~~~mermaid
sequenceDiagram
    participant A as Container A
    participant VA as Veth A
    participant BR as Linux bridge
    participant VB as Veth B
    participant B as Container B
    A->>VA: ARP request broadcast cho IP B
    VA->>BR: Frame qua peer trên host
    BR->>VB: Flood broadcast đến port B
    VB->>B: Chuyển frame vào namespace B
    B->>VB: ARP reply chứa MAC B
    VB->>BR: Reply qua peer trên host
    BR->>VA: Forward reply đến port A
    VA->>A: A lưu neighbor entry
    A->>VA: Unicast frame đến MAC B
    VA->>BR: Frame vào bridge
    BR->>VB: FDB chọn port B
    VB->>B: B nhận frame
~~~

Sau khi ARP đã được giải quyết, những gói tiếp theo thường không cần broadcast ARP cho mỗi packet. Neighbor entry được tái sử dụng cho đến khi hết hạn hoặc bị thay đổi.

Đối với IPv6, cơ chế tìm neighbor dùng Neighbor Discovery Protocol (NDP), không dùng ARP. Các nguyên tắc veth và bridge chuyển tiếp Ethernet frame vẫn tương tự, nhưng loại địa chỉ multicast và thông điệp khám phá neighbor khác nhau.

## 7. Cùng bridge, cùng subnet và khác subnet

Bridge thực hiện chuyển mạch Layer 2; subnet IP quyết định host/container có gửi trực tiếp đến MAC đích hay gửi qua gateway.

### Hai container cùng subnet

Ví dụ A là 172.20.0.2/16 và B là 172.20.0.3/16. A xác định B cùng subnet nên ARP địa chỉ B rồi gửi frame trực tiếp qua bridge. Không cần IP forwarding của host cho luồng east-west này.

### Hai container khác subnet

Nếu A là 172.20.0.2/16 và B là 10.30.0.3/24, A xác định B không thuộc subnet local. A gửi packet đến default gateway theo bảng route. Khi đó cần một router có route đến subnet B và policy cho phép chuyển tiếp.

Có thể kết nối container vào nhiều network để mỗi container tham gia nhiều subnet, hoặc cấu hình routing giữa các mạng theo kiến trúc. Không nên giả định hai bridge độc lập sẽ tự động chuyển tiếp lưu lượng cho nhau.

### Bridge không thay thế router

Bridge nối các port trong một miền Layer 2. Router chuyển tiếp packet giữa các mạng IP khác nhau. Host Linux có thể thực hiện cả hai vai trò: bridge làm switch, còn IP stack của host làm router khi IP forwarding và routing được cấu hình.

## 8. Gateway, IP forwarding và NAT khi container đi ra ngoài

Container thường có default route trỏ đến địa chỉ bridge trên host. Ví dụ:

~~~text
default via 172.20.0.1 dev eth0
172.20.0.0/16 dev eth0 scope link
~~~

Khi container truy cập một IP ngoài subnet:

1. Container xác định đích không thuộc mạng local.
2. Container tạo Ethernet frame có MAC đích là MAC của gateway.
3. Frame đi qua veth pair đến bridge và đến host network stack.
4. Host nhận packet và có thể định tuyến tiếp nếu IP forwarding được bật.
5. Firewall kiểm tra rule cho phép hoặc từ chối forwarding.
6. NAT/masquerade có thể thay source IP private của container bằng địa chỉ host để mạng bên ngoài trả lời được.
7. Packet phản hồi được conntrack và NAT xử lý ngược rồi chuyển về container.

Cần tách ba chức năng:

- **Gateway:** địa chỉ next-hop mà container gửi packet ra khỏi subnet.
- **IP forwarding:** cho phép kernel chuyển tiếp packet giữa các interface.
- **NAT/masquerade:** thay đổi địa chỉ nguồn/đích khi cần, thường để container dùng địa chỉ host khi đi ra mạng ngoài.

Bridge network có thể kết nối các container cùng host ngay cả khi không bật forwarding để ra ngoài. Việc truy cập Internet hoặc subnet khác còn phụ thuộc route, forwarding, firewall, NAT và mạng upstream.

Docker thường tự cấu hình một phần bridge, IP forwarding và rule firewall khi dùng bridge network. Nếu quản trị viên thay đổi các rule này hoặc tắt forwarding, container có thể vẫn giao tiếp nội bộ nhưng mất kết nối ra ngoài.

## 9. Cổng publish không phải là veth hay bridge

Khi chạy:

~~~bash
docker run -d --name web \
  --network app-net \
  -p 8080:80 \
  nginx:alpine
~~~

Tùy chọn publish ánh xạ cổng 8080 trên host đến cổng 80 của container. Trên Linux, Docker thường dùng rule firewall/NAT, chẳng hạn DNAT, để chuyển lưu lượng đến địa chỉ IP và port của container; một số cấu hình hoặc nền tảng có thể dùng proxy process.

Veth pair và bridge cung cấp đường kết nối mạng nội bộ của container với host. Port publishing là cơ chế bổ sung để đưa dịch vụ trong container ra một địa chỉ/cổng trên host. Hai khái niệm có liên quan nhưng không đồng nhất.

Nếu container A và B cùng bridge, A có thể truy cập dịch vụ của B bằng IP/container DNS và port nội bộ nếu ứng dụng lắng nghe đúng địa chỉ và firewall cho phép. Không cần publish port chỉ để container cùng network gọi nhau.

## 10. Tạo user-defined bridge bằng Docker

Docker tạo default bridge thường có tên docker0. Người dùng cũng có thể tạo user-defined bridge để nhóm các container theo ứng dụng hoặc môi trường.

Tạo network:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.25.0.0/24 \
  --gateway 172.25.0.1 \
  app-net
~~~

Chạy hai container:

~~~bash
docker run -d --name app-a \
  --network app-net \
  alpine:3.20 sleep 3600

docker run -d --name app-b \
  --network app-net \
  alpine:3.20 sleep 3600
~~~

Kiểm tra địa chỉ:

~~~bash
docker inspect app-a
docker inspect app-b
docker network inspect app-net
~~~

Có thể kiểm tra kết nối giữa hai container bằng cách chạy lệnh trong container A:

~~~bash
docker exec app-a ping -c 3 app-b
~~~

Image alpine có thể không cài sẵn mọi tiện ích mạng trong mọi biến thể. Nếu ping không có, dùng image có công cụ phù hợp hoặc kiểm tra TCP/HTTP bằng ứng dụng thử nghiệm. Tên app-b thường được user-defined bridge hỗ trợ phân giải qua DNS nội bộ của Docker.

User-defined bridge thường thuận tiện hơn default bridge vì cung cấp DNS theo tên container/service trên network và cho phép nhóm container theo network cụ thể. Với default bridge, việc phân giải tên container không có cùng hành vi DNS tự động như user-defined bridge trong các phiên bản Docker hiện đại.

## 11. Quan sát bridge và veth trên Linux host

Sau khi tạo network và container trên Linux, có thể quan sát thiết bị:

~~~bash
ip -br link
ip -br addr
ip route
bridge link
bridge fdb show
~~~

Tên bridge do Docker tạo cho user-defined network thường có dạng br- theo network ID; default bridge thường là docker0. Tên interface veth được runtime tạo có thể thay đổi khi container được tạo lại.

Xem network cụ thể:

~~~bash
docker network inspect app-net
~~~

Kết quả có thể cung cấp subnet, gateway, driver, options và danh sách endpoint/container. Kết hợp với ip link và bridge link để ánh xạ endpoint sang thiết bị trên host.

Có thể lọc thông tin thiết bị bridge:

~~~bash
ip -d link show type bridge
bridge link show
bridge fdb show br br-app
~~~

Nếu bridge có tên khác, thay br-app bằng tên thực tế. Đừng giả định mọi hệ thống đều dùng cùng prefix hoặc cùng cách đặt tên interface; driver và phiên bản runtime có thể khác nhau.

## 12. Thực hành tạo mạng Linux bridge và veth pair thủ công

Bài lab sau minh họa cơ chế kernel ở mức thấp. Cần Linux host có iproute2 và quyền root hoặc sudo. Các lệnh tạo namespace, interface và thay đổi route tác động lên mạng của host, vì vậy hãy chạy trong máy lab có thể khôi phục và dùng tên interface riêng.

### Bước 1: tạo bridge

~~~bash
sudo ip link add br-lab type bridge
sudo ip addr add 10.50.0.1/24 dev br-lab
sudo ip link set br-lab up
~~~

Bridge có địa chỉ 10.50.0.1/24 để làm gateway cho hai namespace trong lab.

### Bước 2: tạo namespace cho hai container giả lập

~~~bash
sudo ip netns add ns-a
sudo ip netns add ns-b
~~~

Mỗi namespace có network stack riêng. Ban đầu, namespace chỉ có loopback ở trạng thái chưa hoạt động.

### Bước 3: tạo veth pair cho namespace A

~~~bash
sudo ip link add veth-a type veth peer name veth-a-br
sudo ip link set veth-a netns ns-a
sudo ip link set veth-a-br master br-lab
sudo ip link set veth-a-br up
~~~

Đầu veth-a được chuyển vào ns-a. Đầu veth-a-br vẫn ở host và được gắn làm port của bridge.

### Bước 4: tạo veth pair cho namespace B

~~~bash
sudo ip link add veth-b type veth peer name veth-b-br
sudo ip link set veth-b netns ns-b
sudo ip link set veth-b-br master br-lab
sudo ip link set veth-b-br up
~~~

Bây giờ bridge có hai port nối đến hai namespace.

### Bước 5: bật loopback, gán IP và bật interface

~~~bash
sudo ip -n ns-a link set lo up
sudo ip -n ns-a addr add 10.50.0.2/24 dev veth-a
sudo ip -n ns-a link set veth-a up
sudo ip -n ns-a route add default via 10.50.0.1

sudo ip -n ns-b link set lo up
sudo ip -n ns-b addr add 10.50.0.3/24 dev veth-b
sudo ip -n ns-b link set veth-b up
sudo ip -n ns-b route add default via 10.50.0.1
~~~

Hai namespace cùng subnet 10.50.0.0/24. Địa chỉ 10.50.0.1 trên bridge là gateway.

### Bước 6: kiểm tra kết nối

~~~bash
sudo ip netns exec ns-a ip addr
sudo ip netns exec ns-a ip route
sudo ip netns exec ns-a ping -c 3 10.50.0.3
~~~

Ping từ ns-a đến ns-b kiểm tra đường đi qua veth pair và bridge. Sau đó kiểm tra neighbor table và FDB:

~~~bash
sudo ip netns exec ns-a ip neigh
sudo bridge link
sudo bridge fdb show br br-lab
~~~

Khi ping thành công, bridge đã chuyển frame giữa hai port và neighbor discovery đã giải quyết địa chỉ MAC cần thiết.

### Bước 7: dọn lab

~~~bash
sudo ip netns del ns-a
sudo ip netns del ns-b
sudo ip link set br-lab down
sudo ip link del br-lab
~~~

Xóa namespace sẽ xóa các interface nằm trong namespace; xóa bridge sẽ xóa thiết bị bridge và các port liên quan. Chỉ chạy lệnh cleanup cho đúng tài nguyên của lab, không thay tên bằng interface mạng đang dùng của host.

## 13. Gắn một interface vật lý vào bridge có gì khác?

Linux bridge không chỉ nối veth. Nó cũng có thể nối interface vật lý hoặc tap device. Khi một interface vật lý được enslave vào bridge, bridge có thể kết nối mạng container với mạng Layer 2 bên ngoài theo kiến trúc phù hợp.

Tuy nhiên, việc đưa NIC vật lý vào bridge có thể thay đổi cách host sử dụng địa chỉ IP và đường mặc định. Trong cấu hình bridge truyền thống, địa chỉ IP của host thường được chuyển từ NIC vật lý sang bridge device; NIC vật lý trở thành port của bridge. Làm sai cấu hình có thể khiến host mất kết nối mạng.

Với Docker bridge mặc định, bridge thường là mạng nội bộ trên host và không tự động biến thành một bridge nối trực tiếp vào LAN vật lý. Lưu lượng ra ngoài thường đi qua routing và NAT. Các driver hoặc nền tảng khác có thể cung cấp macvlan, ipvlan hoặc cấu hình bridge khác, với đặc tính riêng.

## 14. Docker bridge và Podman bridge

Docker và Podman đều có thể sử dụng Linux networking để kết nối container, nhưng chi tiết triển khai và công cụ quản lý phụ thuộc phiên bản, chế độ rootful/rootless và network backend.

- Docker trên Linux thường dùng bridge driver cho các Docker bridge network, kết hợp veth, Linux bridge, IPAM và rule firewall.
- Podman rootful có thể dùng backend Netavark để quản lý bridge network, interface, IPAM và firewall.
- Podman rootless thường dùng cơ chế mạng user-space như pasta hoặc slirp4netns tùy cấu hình; không nên giả định container rootless luôn có veth pair nối trực tiếp vào bridge của host.
- Cấu hình mạng và tên interface không nhất thiết giống nhau giữa hai runtime.

Khái niệm veth pair và bridge vẫn là kiến thức nền tảng của Linux networking, nhưng khi điều tra container thực tế cần xác định runtime, network backend và chế độ quyền đang sử dụng.

## 15. Giới hạn cô lập và bảo mật của bridge network

Bridge tạo miền Layer 2 chung cho các port được kết nối. Nếu hai container cùng network và policy cho phép, chúng có thể trao đổi frame trực tiếp. Vì vậy, không nên coi việc mỗi container có network namespace riêng là đủ để ngăn mọi giao tiếp giữa container.

Một số nguyên tắc:

- Tách workload theo user-defined network khi cần phân đoạn.
- Chỉ kết nối container vào network mà nó thực sự cần.
- Không publish port ra mọi địa chỉ host nếu chỉ cần truy cập nội bộ.
- Dùng firewall và policy phù hợp để kiểm soát traffic vào/ra và giữa các mạng.
- Hạn chế quyền quản trị host vì quyền truy cập network namespace hoặc network device có thể làm suy yếu cô lập.
- Theo dõi cấu hình IP forwarding, bridge netfilter và firewall rules.
- Không gán quyền privileged cho container chỉ để giải quyết một vấn đề mạng chưa được chẩn đoán.

Linux bridge có thể phối hợp với netfilter/iptables/nftables và các cơ chế lọc Layer 2. Hành vi cụ thể phụ thuộc cấu hình kernel, bridge netfilter, firewall backend và runtime. Khi debug, cần kiểm tra cả đường đi của packet và rule đang áp dụng.

## 16. Các lỗi thường gặp khi container cùng host không giao tiếp được

### Hai container nằm trên hai network khác nhau

Container có thể chạy trên cùng host nhưng được nối vào hai bridge độc lập. Không có routing hoặc network attachment bổ sung thì chúng không tự động giao tiếp trực tiếp.

Kiểm tra:

~~~bash
docker inspect app-a
docker inspect app-b
docker network ls
docker network inspect app-net
~~~

Đảm bảo cả hai endpoint được kết nối vào network dự kiến.

### Interface hoặc bridge chưa ở trạng thái UP

Veth pair có thể được tạo nhưng một đầu chưa bật, hoặc bridge chưa up. Kiểm tra:

~~~bash
ip -br link
bridge link
~~~

Bật interface đúng nếu đó là thiết bị thuộc lab hoặc cấu hình do bạn quản lý.

### IP hoặc subnet không tương thích

Hai container cần địa chỉ và subnet phù hợp để giao tiếp trực tiếp. Nếu subnet overlap hoặc IP trùng, routing và neighbor resolution có thể sai.

Kiểm tra:

~~~bash
docker network inspect app-net
docker exec app-a ip addr
docker exec app-a ip route
docker exec app-b ip addr
~~~

### Neighbor/ARP không phân giải được

Nếu ARP request không đến được peer hoặc reply không quay về, container có thể không tạo được neighbor entry. Kiểm tra ip neigh trong namespace và bridge FDB trên host.

~~~bash
docker exec app-a ip neigh
bridge fdb show
~~~

### Ứng dụng chỉ lắng nghe trên loopback

Container có thể ping được nhau nhưng không gọi được service. Nếu ứng dụng chỉ bind vào 127.0.0.1 bên trong container, nó chỉ nhận kết nối loopback của chính namespace đó. Với service cần nhận kết nối từ container khác, ứng dụng thường phải lắng nghe trên địa chỉ phù hợp như 0.0.0.0 hoặc địa chỉ interface container.

### Firewall hoặc policy chặn lưu lượng

Kiểm tra firewall trên host, rule forwarding, policy của runtime và các rule trong namespace. Không nên tắt toàn bộ firewall như một cách sửa mặc định; xác định rule cụ thể đang chặn packet.

### Container không có route đến mạng đích

Đối với lưu lượng ngoài subnet, kiểm tra default route và gateway. Nếu cần host định tuyến tiếp, xác minh IP forwarding, route, NAT và firewall.

### Nhầm localhost giữa các container

127.0.0.1 bên trong container là loopback của chính container. Container A không thể dùng localhost để truy cập dịch vụ trong container B. Hãy dùng DNS name/container name trên user-defined network hoặc địa chỉ IP phù hợp.

## 17. Bộ lệnh quan sát nhanh

| Mục tiêu | Lệnh |
|---|---|
| Xem interface và địa chỉ host | ip -br addr |
| Xem route của host | ip route |
| Xem bridge device | ip -d link show type bridge |
| Xem port thuộc bridge | bridge link |
| Xem MAC forwarding database | bridge fdb show |
| Xem network Docker | docker network ls |
| Xem cấu hình network | docker network inspect app-net |
| Xem network container | docker inspect app-a |
| Xem địa chỉ trong container | docker exec app-a ip addr |
| Xem route trong container | docker exec app-a ip route |
| Xem neighbor trong container | docker exec app-a ip neigh |
| Xem namespace theo PID | sudo nsenter -t PID -n ip addr |

Một quy trình chẩn đoán nên đi từ ngoài vào trong: xác nhận hai container cùng network, kiểm tra IP/subnet, kiểm tra interface và bridge port, xem neighbor/FDB, rồi kiểm tra route, firewall và ứng dụng. Cách này giúp phân biệt lỗi Layer 2, Layer 3 và lỗi ở tầng ứng dụng.

## Những nhầm lẫn thường gặp

### Veth pair chính là Linux bridge

Veth pair là liên kết Ethernet ảo gồm hai đầu. Linux bridge là switch Layer 2 có thể nối nhiều port, trong đó mỗi port có thể là một đầu veth.

### Bridge phải có IP mới chuyển được frame

Bridge có thể chuyển frame Layer 2 mà không cần địa chỉ IP. IP trên bridge thường được dùng làm địa chỉ host/gateway cho subnet.

### Hai container cùng host chắc chắn giao tiếp được

Chúng có thể nằm ở network khác nhau, subnet không tương thích, interface chưa up hoặc bị firewall chặn. Cần kiểm tra network attachment và đường đi thực tế.

### Giao tiếp cùng bridge luôn cần NAT

Hai container cùng subnet trên một bridge trao đổi frame trực tiếp qua Layer 2. NAT thường liên quan đến lưu lượng ra mạng khác hoặc port publishing, tùy cấu hình.

### Veth tự cấp địa chỉ IP

Veth chỉ cung cấp hai đầu Ethernet ảo. IP được gán bởi network manager/IPAM hoặc người quản trị.

### Container có thể dùng localhost của container khác

Mỗi network namespace có loopback riêng. Muốn truy cập container khác, dùng địa chỉ hoặc DNS name của container trên network chung.

### Podman rootless luôn dùng Linux bridge và veth

Rootless networking có thể dùng user-space networking như pasta hoặc slirp4netns. Cần xác định backend trước khi suy luận đường đi packet.

## Tự kiểm tra

1. Network namespace cô lập những thành phần mạng nào của container?
2. Veth pair gồm những đầu nào và frame được chuyển từ đầu này sang đầu kia ra sao?
3. Vì sao một đầu veth thường nằm trong container namespace còn đầu peer được gắn vào Linux bridge trên host?
4. Linux bridge học MAC address như thế nào và FDB được dùng để làm gì?
5. Mô tả luồng ARP và unicast frame khi container A gửi packet đến container B cùng subnet.
6. Vì sao hai container cùng bridge có thể giao tiếp mà không cần host IP forwarding?
7. Gateway, IP forwarding và NAT có vai trò khác nhau như thế nào khi container truy cập mạng ngoài?
8. Port publishing khác kết nối veth/bridge ở điểm nào?
9. Vì sao local image store hoặc cùng host không bảo đảm hai container có thể dùng localhost để gọi nhau?
10. Những lệnh nào giúp kiểm tra bridge port, FDB, IP address, route và neighbor table?
11. Vì sao cần xác định network backend trước khi phân tích container Podman rootless?
12. Hãy dựng hai network namespace, nối bằng hai veth pair vào một bridge và giải thích đường đi của gói ping.

Khi hiểu cách network namespace, veth pair và Linux bridge phối hợp, người học có thể giải thích luồng giao tiếp giữa các container trên cùng host và xác định đúng vị trí cần kiểm tra khi kết nối mạng gặp sự cố.

