# Luồng gói tin từ ứng dụng qua network namespace đến mạng ngoài

Trong chương **Mạng container, DNS và công bố dịch vụ**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Để chẩn đoán kết nối container, cần hiểu gói tin đi từ socket của ứng dụng qua network namespace, interface ảo, bridge và routing của host như thế nào trước khi tới mạng ngoài.

Trên Linux, container dùng bridge network thường có một network namespace riêng. Namespace này có interface `lo` và `eth0`, địa chỉ IP, bảng định tuyến, neighbor table và các socket riêng. Một đầu của cặp veth nằm trong namespace container; đầu còn lại nối vào bridge trên host. Host thực hiện chuyển tiếp gói tin và có thể áp dụng NAT, firewall, connection tracking hoặc các chính sách mạng khác.

Luồng đi ra ngoài và luồng đi vào cổng đã publish có đường đi khác nhau. Nắm được từng chặng giúp xác định lỗi nằm ở ứng dụng, namespace, veth/bridge, routing, NAT, firewall, DNS hay mạng bên ngoài.

## 1. Các thành phần trong đường đi của gói tin

Một kết nối từ ứng dụng trong container tới máy chủ Internet có thể đi qua các thành phần sau:

1. **Socket của ứng dụng:** ứng dụng gọi `connect()`, `send()` hoặc API mạng tương ứng. Kernel gắn socket với địa chỉ nguồn, cổng nguồn, địa chỉ đích và cổng đích.
2. **Network namespace của container:** cung cấp interface, địa chỉ IP, route và network stack mà tiến trình trong container nhìn thấy.
3. **Interface `eth0` của container:** thường là một đầu của cặp virtual Ethernet (veth).
4. **Đầu veth trên host:** nối namespace container với thiết bị mạng phía host.
5. **Linux bridge:** chuyển frame giữa các cổng bridge và cung cấp gateway cho subnet container trong mô hình bridge thông thường.
6. **Routing và firewall trên host:** kernel tra bảng định tuyến, áp dụng các rule lọc và quyết định interface đi ra.
7. **NAT hoặc định tuyến trực tiếp:** host có thể thay địa chỉ nguồn bằng địa chỉ host (SNAT/MASQUERADE), hoặc định tuyến subnet container trực tiếp nếu mạng được cấu hình như vậy.
8. **Interface mạng ngoài:** frame được gửi qua NIC của host tới router hoặc gateway bên ngoài.

```mermaid
flowchart LR
    A[Ứng dụng trong container] --> B[Socket / TCP-IP stack]
    B --> C[Network namespace: eth0]
    C --> D[Veth peer trên host]
    D --> E[Linux bridge]
    E --> F[Routing / firewall host]
    F --> G[NAT hoặc route trực tiếp]
    G --> H[Host NIC]
    H --> I[Router / mạng ngoài]
```

Sơ đồ là mô hình khái quát của bridge networking trên Linux. Các chi tiết như vị trí rule NAT, backend firewall, userland proxy và cách xử lý IPv6 phụ thuộc phiên bản engine, cấu hình mạng và nền tảng.

## 2. Network namespace cô lập điều gì?

Network namespace cung cấp một góc nhìn mạng riêng cho nhóm tiến trình. Những thành phần thường được cô lập gồm:

- Network interfaces và trạng thái interface.
- Địa chỉ IPv4/IPv6 và bảng định tuyến.
- Neighbor table (ARP hoặc IPv6 neighbor discovery).
- Socket và port đang lắng nghe.
- Một số cấu hình network stack, multicast và firewall liên quan đến namespace.

Do đó, hai container trong hai network namespace riêng có thể cùng lắng nghe cổng `8080` mà không xung đột. Mỗi container có `127.0.0.1` riêng; địa chỉ loopback trong container không phải loopback của host hoặc container khác.

Ví dụ, ứng dụng bind vào `127.0.0.1:8080` bên trong container chỉ nhận kết nối qua loopback của chính namespace đó. Việc publish `-p 8080:8080` không tự làm ứng dụng bind vào mọi interface. Để nhận kết nối được chuyển tiếp tới interface container, ứng dụng thường cần lắng nghe trên `0.0.0.0:8080` hoặc địa chỉ interface container phù hợp.

### Quan sát network namespace

Trong container có công cụ `ip`:

```bash
ip address
ip route
ip link
ss -lntup
```

Các lệnh trên cho biết interface, địa chỉ, route và socket trong namespace mà lệnh đang chạy. Image tối giản có thể không cài `iproute2` hoặc `ip`; khi đó có thể dùng container chẩn đoán hoặc công cụ trên host.

Trên host Linux, xem PID của container rồi chạy lệnh trong network namespace đó:

```bash
docker inspect -f '{{.State.Pid}}' web
sudo nsenter -t <container-pid> -n ip address
sudo nsenter -t <container-pid> -n ip route
```

`nsenter -n` chạy lệnh trong network namespace của tiến trình được chỉ định. Cần quyền phù hợp trên host. PID lấy từ Docker phải còn tồn tại; nếu container đã dừng, namespace có thể không còn được giữ theo cách mong đợi.

## 3. Veth pair kết nối namespace với host

Virtual Ethernet (veth) thường được tạo thành một cặp interface nối trực tiếp với nhau. Frame gửi vào một đầu sẽ xuất hiện ở đầu còn lại. Một đầu được chuyển vào network namespace container và thường mang tên `eth0`; đầu kia ở host và được gắn vào bridge.

```text
Network namespace container             Network namespace host
-----------------------------           -----------------------
eth0 10.10.0.2/24  <==================>  vethXXXX
                                             |
                                             v
                                        br-app 10.10.0.1/24
```

Veth không tự thực hiện NAT hoặc định tuyến Internet. Nó chỉ tạo liên kết Ethernet ảo giữa hai namespace. Việc frame tiếp tục được bridge chuyển tiếp hay kernel định tuyến phụ thuộc cấu trúc interface, địa chỉ, route và rule trên host.

Kiểm tra interface và bridge trên host:

```bash
ip -br link
ip -br address
bridge link
bridge fdb show
```

`bridge link` cho biết các cổng đang thuộc bridge nào. `bridge fdb show` hiển thị forwarding database, giúp quan sát địa chỉ MAC được học trên các cổng bridge.

## 4. Bridge network và gateway của container

Khi tạo bridge network, Docker Engine trên Linux thường tạo một Linux bridge ở host và cấp địa chỉ gateway cho bridge. Container kết nối vào bridge qua veth và nhận địa chỉ IP thuộc subnet của network.

Ví dụ minh họa:

```text
Host Linux
  br-app: 172.20.0.1/16
      |
      +---- vethA ===== eth0 (container A: 172.20.0.2/16)
      |
      +---- vethB ===== eth0 (container B: 172.20.0.3/16)
```

Container thường có default route trỏ tới địa chỉ bridge:

```bash
ip route
```

Kết quả có thể có dạng:

```text
default via 172.20.0.1 dev eth0
172.20.0.0/16 dev eth0 proto kernel scope link src 172.20.0.2
```

Khi đích nằm ngoài subnet trực tiếp, container gửi frame tới MAC của gateway. Host bridge nhận frame và kernel xử lý gói IP theo bảng định tuyến. Bridge chủ yếu xử lý lớp 2; routing giữa subnet container và mạng ngoài là chức năng lớp 3 của kernel host.

Tên bridge và subnet phụ thuộc network được tạo. Docker bridge mặc định thường có tên `docker0`; user-defined bridge có thể tạo bridge riêng với tên như `br-...`. Không nên hard-code tên hoặc subnet vào script chẩn đoán mà không kiểm tra cấu hình thực tế.

## 5. Luồng gói tin đi từ container ra mạng ngoài

Giả sử ứng dụng trong container `172.20.0.2` kết nối tới máy chủ `203.0.113.20:443`. Địa chỉ `203.0.113.20` chỉ là địa chỉ minh họa thuộc dải tài liệu, không phải máy chủ Internet thực.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant N as Network namespace
    participant V as Veth / bridge host
    participant K as Host routing + NAT
    participant R as Router / mạng ngoài
    A->>N: connect(203.0.113.20:443)
    N->>N: Chọn route qua default gateway
    N->>V: Frame qua eth0 và veth
    V->>K: Bridge chuyển frame tới host stack
    K->>K: Route, firewall, conntrack
    K->>K: MASQUERADE/SNAT nếu cấu hình
    K->>R: Gửi qua host NIC
    R-->>K: Gói phản hồi
    K->>K: Conntrack đảo NAT
    K->>V: Route về bridge/veth
    V->>N: Gói tới eth0 container
    N->>A: TCP/IP stack chuyển dữ liệu vào socket
```

### Bước 1: Ứng dụng tạo socket

Ứng dụng yêu cầu kết nối TCP tới `203.0.113.20:443`. Kernel trong network namespace chọn địa chỉ nguồn và cổng nguồn tạm thời, ví dụ `172.20.0.2:43120`.

### Bước 2: Tra bảng định tuyến trong container

Kernel kiểm tra route để xác định đường đi. Vì đích không thuộc subnet `172.20.0.0/16`, gói được gửi tới default gateway `172.20.0.1` qua `eth0`.

### Bước 3: Gửi frame qua veth và bridge

Container đóng gói gói IP trong frame Ethernet, dùng MAC của gateway làm MAC đích. Frame đi qua `eth0`, xuất hiện ở veth peer trên host và được bridge xử lý.

### Bước 4: Host định tuyến và áp dụng firewall

Gói IP được kernel host xử lý. Host kiểm tra route tới địa chỉ đích và các rule firewall/forwarding. Nếu `net.ipv4.ip_forward` bị tắt hoặc rule FORWARD chặn gói, kết nối có thể không đi tiếp.

Kiểm tra trạng thái IPv4 forwarding trên Linux host:

```bash
sysctl net.ipv4.ip_forward
```

Giá trị `1` cho biết IPv4 forwarding đang bật. Với IPv6, cần kiểm tra cấu hình forwarding tương ứng. Container engine thường tự cấu hình các thiết lập cần thiết cho network mà nó quản lý; không nên bật/tắt thủ công mà không hiểu ảnh hưởng tới toàn host.

### Bước 5: NAT địa chỉ nguồn nếu dùng masquerading

Trong bridge network phổ biến, host có thể dùng SNAT/MASQUERADE để đổi địa chỉ nguồn từ IP riêng của container thành địa chỉ IP của host trên interface đi ra. Ví dụ:

```text
Trước NAT: 172.20.0.2:43120 -> 203.0.113.20:443
Sau NAT:   198.51.100.10:53001 -> 203.0.113.20:443
```

`198.51.100.10` cũng là địa chỉ minh họa. Router bên ngoài chỉ nhìn thấy địa chỉ nguồn đã được NAT. Conntrack lưu trạng thái ánh xạ để gói phản hồi có thể được dịch ngược về địa chỉ container ban đầu.

Không phải mọi mạng container đều bắt buộc NAT. Nếu subnet container được định tuyến trực tiếp qua hạ tầng mạng và router biết route về subnet đó, có thể sử dụng routing không NAT. IPv6 cũng có thể được triển khai theo mô hình định tuyến trực tiếp thay vì masquerading.

### Bước 6: Gửi qua NIC của host

Sau khi route và NAT được áp dụng, kernel gửi frame qua interface vật lý hoặc interface uplink phù hợp. Router của host chuyển tiếp gói tới mạng đích. Từ thời điểm này, các router trung gian xử lý gói như lưu lượng IP thông thường.

## 6. Luồng gói phản hồi quay về container

Khi máy chủ ngoài trả lời, gói phản hồi đến địa chỉ host đã được NAT. Conntrack nhận diện gói thuộc kết nối đã thiết lập và thực hiện reverse NAT để khôi phục đích là IP/cổng ban đầu của container.

Ví dụ:

```text
Gói phản hồi trước reverse NAT:
203.0.113.20:443 -> 198.51.100.10:53001

Sau reverse NAT:
203.0.113.20:443 -> 172.20.0.2:43120
```

Sau khi địa chỉ đích được khôi phục, host tra route về subnet bridge, gửi frame tới bridge, qua veth và tới `eth0` trong network namespace. TCP/IP stack của container chuyển dữ liệu tới socket đã mở.

Nếu conntrack mất trạng thái, rule NAT không khớp hoặc firewall chặn gói phản hồi, kết nối có thể bị timeout dù gói đi ra đã tới được máy chủ đích. Vì vậy, khi điều tra cần xem cả hai chiều, không chỉ kiểm tra SYN hoặc gói request ban đầu.

## 7. NAT, conntrack và firewall trên host

Các thành phần này có vai trò khác nhau:

- **Routing:** quyết định gói IP cần đi qua interface/gateway nào.
- **SNAT/MASQUERADE:** thay địa chỉ nguồn để mạng ngoài có thể gửi phản hồi về host.
- **DNAT:** thay địa chỉ đích, thường dùng để chuyển cổng host đã publish tới IP/cổng container.
- **Connection tracking (conntrack):** theo dõi trạng thái luồng và lưu thông tin cần thiết để xử lý gói thuộc cùng kết nối, bao gồm reverse NAT.
- **Firewall:** cho phép hoặc chặn gói theo địa chỉ, cổng, interface, trạng thái kết nối và chính sách khác.

Docker Engine trên Linux có thể thiết lập rule thông qua iptables hoặc backend nftables tùy phiên bản/cấu hình. Một số hệ thống dùng iptables frontend nhưng rule thực tế được triển khai qua nftables compatibility layer. Không nên giả định mọi host đều có cùng tên chain hoặc cùng thứ tự rule.

Kiểm tra rule trên host:

```bash
sudo iptables -t nat -S
sudo iptables -S FORWARD
sudo nft list ruleset
```

Các lệnh có thể yêu cầu quyền root và công cụ tương ứng phải được cài đặt. Không chỉnh sửa trực tiếp hoặc xóa rule do Docker quản lý khi chưa hiểu phụ thuộc; thao tác đó có thể làm mất kết nối của nhiều container.

## 8. Luồng gói tin đi vào container qua port publishing

Khi chạy:

```bash
docker run -d \
  --name web \
  -p 8080:80 \
  nginx:alpine
```

Docker công bố cổng host `8080` tới cổng `80` của container. Với bridge network trên Linux, việc này thường được thực hiện bằng DNAT rule, có thể kết hợp userland proxy tùy cấu hình.

```mermaid
flowchart LR
    A[Client bên ngoài] --> B[Host NIC:8080]
    B --> C[Firewall / DNAT]
    C --> D[Routing host]
    D --> E[Bridge]
    E --> F[Veth peer]
    F --> G[Container eth0:80]
    G --> H[Socket của Nginx]
```

Luồng cơ bản:

1. Client gửi gói tới địa chỉ host và cổng `8080`.
2. Host nhận gói trên interface mạng.
3. Rule publish port hoặc proxy chuyển tiếp lưu lượng tới IP container và cổng `80`.
4. Kernel định tuyến gói tới bridge, veth và interface `eth0` của container.
5. Socket của Nginx nhận kết nối nếu tiến trình đang lắng nghe trên địa chỉ phù hợp.
6. Gói phản hồi đi ngược qua host; conntrack thực hiện reverse translation khi cần.

Nếu chỉ publish trên loopback:

```bash
docker run -d -p 127.0.0.1:8080:80 nginx:alpine
```

thì cổng chỉ được bind trên loopback host theo cấu hình Docker tương ứng. Cách này phù hợp cho lab cục bộ và hạn chế khả năng truy cập từ các máy khác. Nếu dùng `-p 8080:80`, cổng thường được publish trên các địa chỉ host rộng hơn; cần xem xét firewall và phạm vi truy cập.

### `EXPOSE` không thay thế port publishing

Chỉ thị `EXPOSE 80` trong Dockerfile là metadata mô tả cổng ứng dụng dự kiến dùng. Nó không tự tạo DNAT rule và không mở cổng host. Muốn truy cập từ host, cần `-p`/`--publish` hoặc `ports` trong Compose. Các container cùng network có thể kết nối trực tiếp tới cổng container qua IP hoặc DNS service mà không cần publish ra host.

## 9. DNS trong đường đi kết nối

Trước khi ứng dụng kết nối tới hostname như `api.example.com`, nó cần phân giải tên thành địa chỉ IP. DNS là một bước hỗ trợ trước khi gói ứng dụng tới đích; nó có luồng socket và packet riêng.

Trên user-defined bridge network do Docker quản lý, container thường sử dụng DNS resolver tích hợp của Docker tại địa chỉ `127.0.0.11`. Resolver này có thể phân giải tên container/service trong cùng network và chuyển tiếp truy vấn bên ngoài tới DNS server đã cấu hình.

Kiểm tra resolver trong container:

```bash
cat /etc/resolv.conf
getent hosts api.example.com
```

Nếu `getent` hoặc `nslookup` không có trong image, dùng container chẩn đoán cùng network. Lưu ý `127.0.0.11` là địa chỉ resolver nội bộ Docker trong một số chế độ network; không phải gateway bridge và cũng không phải địa chỉ DNS server trên Internet.

Một kết nối có thể thất bại ở bước DNS dù routing IP hoạt động. Để phân biệt, thử kết nối tới IP đích đã biết trong môi trường kiểm soát và so sánh với kết nối bằng hostname. Không nên cố định IP của dịch vụ động thay cho DNS service discovery.

## 10. Khác biệt giữa bridge, host và các mô hình network khác

Đường đi gói tin phụ thuộc network driver:

| Network mode/driver | Đặc điểm đường đi | Lưu ý |
| --- | --- | --- |
| Bridge | Namespace container → veth → bridge host → routing/NAT | Mô hình phổ biến trên Linux cho container độc lập |
| Host | Container dùng network namespace của host | Không có veth/bridge riêng cho container; port dùng chung với host |
| None | Không cấu hình network interface ngoài loopback | Ứng dụng không có đường mạng ngoài nếu không tự cấu hình thêm |
| Overlay | Kết nối container qua mạng ảo giữa nhiều host | Có encapsulation và control plane tùy triển khai |
| Rootless bridge/user-mode | Có thể dùng user-space networking như slirp4netns hoặc pasta | Đường đi và NAT khác bridge rootful truyền thống |

Với `--network host` trên Linux, container chia sẻ network namespace của host nên không có đường đi qua veth và bridge riêng. Cổng ứng dụng bind trực tiếp trên host và có thể xung đột với tiến trình khác. Trên Docker Desktop, host networking có giới hạn và hành vi phụ thuộc phiên bản; không nên suy rộng hành vi Linux native sang mọi nền tảng.

Trên macOS và Windows, Docker Desktop thường chạy Docker Engine bên trong Linux VM. Gói tin có thể đi thêm qua lớp ảo hóa và NAT giữa VM với host. Vì vậy, sơ đồ Linux native mô tả đường đi bên trong VM, còn đường ra mạng vật lý của máy phát triển có thêm tầng của nền tảng Desktop.

## 11. Quan sát từng chặng của packet path

Chẩn đoán hiệu quả cần quan sát từ trong container ra ngoài, sau đó kiểm tra chiều phản hồi.

### Xác định network và địa chỉ container

```bash
docker network ls
docker network inspect app-net
docker inspect web --format '{{json .NetworkSettings.Networks}}'
```

Các lệnh cho biết container thuộc network nào, IP được cấp và gateway. Với nhiều network, container có thể có nhiều interface và route; cần xác định đúng interface được dùng cho đích cần kiểm tra.

### Kiểm tra route và socket trong container

```bash
docker exec web ip address
docker exec web ip route
docker exec web ss -lntup
```

Nếu image không có công cụ, dùng `nsenter` từ host hoặc container chẩn đoán được gắn vào network tương ứng.

### Kiểm tra bridge và route trên host

```bash
ip -br address
bridge link
ip route
ip route get 203.0.113.20
```

`ip route get` cho biết kernel host sẽ chọn route/interface nào tới đích minh họa. Nếu kết quả đi qua interface không mong đợi, xem lại routing policy, VPN, route cụ thể và metric.

### Bắt gói bằng tcpdump

Trên host, có thể bắt gói tại bridge, veth hoặc uplink:

```bash
sudo tcpdump -ni br-app host 203.0.113.20
sudo tcpdump -ni <veth-interface> host 203.0.113.20
sudo tcpdump -ni <uplink-interface> host 203.0.113.20
```

Thay tên interface bằng giá trị thực lấy từ `ip link` và `bridge link`. Quan sát cùng một kết nối ở các điểm khác nhau giúp xác định gói dừng ở đâu. Trên uplink sau SNAT, địa chỉ nguồn có thể là IP host; trên bridge/veth, địa chỉ nguồn thường vẫn là IP container.

Trong container hoặc network namespace, nếu có quyền và công cụ:

```bash
sudo nsenter -t <container-pid> -n tcpdump -ni eth0 host 203.0.113.20
```

Capture có thể chứa địa chỉ IP, hostname và dữ liệu nhạy cảm. Chỉ bắt gói trong phạm vi được phép, giới hạn thời gian và bảo vệ file capture.

### Kiểm tra conntrack

Trên host Linux có công cụ `conntrack`:

```bash
sudo conntrack -L
sudo conntrack -L -p tcp
```

Có thể lọc theo địa chỉ hoặc cổng tùy phiên bản công cụ. Bảng conntrack giúp xác định kết nối đã được kernel theo dõi và các tuple trước/sau NAT. Không xóa toàn bộ conntrack table để thử sửa một kết nối đơn lẻ trên host đang chạy workload.

## 12. Quy trình chẩn đoán theo từng điểm kiểm tra

Khi ứng dụng trong container không truy cập được mạng ngoài, kiểm tra theo thứ tự:

1. **Ứng dụng:** xác nhận tiến trình đang chạy, hostname/port đích đúng và socket không bị lỗi cấu hình.
2. **DNS:** phân giải hostname thành IP; so sánh truy vấn DNS với kết nối tới IP đã biết.
3. **Namespace:** kiểm tra `ip address`, `ip route`, trạng thái `eth0` và default gateway.
4. **Veth/bridge:** xác nhận cặp veth còn tồn tại, veth host thuộc đúng bridge và bridge có trạng thái hoạt động.
5. **Host forwarding:** kiểm tra route, `ip_forward` và firewall FORWARD.
6. **NAT/conntrack:** xác nhận rule masquerade/SNAT hoặc route trực tiếp; kiểm tra trạng thái kết nối.
7. **Uplink/router:** kiểm tra host có route và gateway ngoài hoạt động, firewall upstream không chặn.
8. **Chiều phản hồi:** dùng tcpdump ở uplink và bridge để xác định phản hồi có về host và được chuyển tới container hay không.

| Dấu hiệu | Điểm có thể gặp lỗi | Kiểm tra tiếp |
| --- | --- | --- |
| Không phân giải được hostname nhưng IP truy cập được | DNS resolver hoặc DNS upstream | `/etc/resolv.conf`, truy vấn DNS, network DNS policy |
| Container không có default route | Cấu hình network namespace | `ip route`, network inspect |
| Gói xuất hiện ở eth0 nhưng không thấy trên bridge | Veth, link state hoặc kết nối bridge | `ip link`, `bridge link`, tcpdump hai đầu |
| Gói thấy trên bridge nhưng không ra uplink | Host route, forwarding hoặc firewall | `ip route get`, `ip_forward`, FORWARD rules |
| Gói ra uplink với IP nguồn container nhưng không có route ngược | NAT thiếu hoặc mạng ngoài chưa có route về subnet | NAT rules, router route, chính sách mạng |
| Request ra ngoài nhưng response không về | Upstream firewall, route bất đối xứng hoặc đích không phản hồi | Capture uplink, kiểm tra gateway và remote endpoint |
| Response về uplink nhưng không về container | Conntrack/reverse NAT, firewall hoặc route về bridge | Conntrack table, NAT rules, capture trên bridge |
| Publish port không truy cập được | Bind address, DNAT/proxy, firewall hoặc app chỉ bind loopback | `docker port`, socket trong container, host firewall |

## 13. Ví dụ thực hành: quan sát outbound và inbound

Tạo một network bridge riêng:

```bash
docker network create app-net
```

Chạy container web có cổng 80 được publish trên loopback host:

```bash
docker run -d \
  --name web \
  --network app-net \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
```

Chạy container client trong cùng network:

```bash
docker run --rm -it \
  --network app-net \
  alpine:3.20 sh
```

Trong container client, kiểm tra interface và route:

```sh
ip address
ip route
```

Nếu image Alpine chưa có công cụ `curl`, có thể cài trong container lab hoặc dùng `wget`:

```sh
wget -qO- http://web:80
```

Tên `web` được phân giải qua DNS nội bộ của user-defined bridge. Kết nối này đi trực tiếp qua network nội bộ giữa các container; không cần publish cổng host để container client truy cập service web.

Từ host, kiểm tra port publishing:

```bash
curl -i http://127.0.0.1:8080/
docker port web
docker inspect web --format '{{json .NetworkSettings.Ports}}'
```

Quan sát network trên host:

```bash
docker network inspect app-net
ip -br link
bridge link
```

Nếu muốn quan sát outbound, chạy lệnh kết nối tới một endpoint thử nghiệm được phép từ container client, đồng thời bắt gói trên bridge và uplink. So sánh địa chỉ nguồn trước/sau NAT. Không gửi traffic kiểm thử tới hệ thống không thuộc phạm vi lab.

Dọn môi trường:

```bash
docker rm -f web
docker network rm app-net
```

## 14. Những yếu tố có thể làm thay đổi packet path

Sơ đồ bridge cơ bản hữu ích để học, nhưng môi trường thực tế có thể thêm hoặc thay đổi nhiều tầng:

- **Firewall host:** nftables, iptables, firewalld hoặc chính sách bảo mật có thể thêm rule lọc, NAT và forward.
- **VPN:** route hoặc policy routing có thể đưa lưu lượng container qua interface VPN thay vì uplink mặc định.
- **Proxy:** ứng dụng có thể kết nối tới HTTP/SOCKS proxy thay vì mở kết nối trực tiếp tới máy chủ đích.
- **Rootless networking:** user-space network stack hoặc helper như slirp4netns/pasta có thể thay đổi vị trí NAT và cách publish port.
- **Docker Desktop:** gói tin đi qua Linux VM và lớp mạng của nền tảng desktop.
- **Overlay network:** gói có thể được encapsulate qua VXLAN hoặc cơ chế tương đương giữa các host.
- **IPv6:** có thể dùng định tuyến IPv6, NAT66 hoặc chính sách riêng; không mặc định áp dụng nguyên xi các rule IPv4.
- **Service mesh/eBPF:** proxy sidecar, policy engine hoặc datapath eBPF có thể can thiệp vào luồng trước khi gói tới interface vật lý.

Khi sơ đồ thực tế khác mô hình cơ bản, hãy xác định network driver, runtime, backend firewall và các lớp mạng bổ sung trước khi kết luận.

## 15. Những ngộ nhận thường gặp

**“Container có IP riêng nên tự truy cập được Internet.”** IP riêng chỉ là một phần cấu hình. Cần route, host forwarding, firewall và NAT hoặc route ngược phù hợp.

**“Veth thực hiện NAT cho container.”** Veth chỉ nối hai interface Ethernet ảo. NAT do rule của kernel/host hoặc thành phần mạng khác thực hiện.

**“Bridge tự định tuyến mọi gói ra Internet.”** Bridge chuyển frame lớp 2 giữa các cổng. Kernel host cần thực hiện routing lớp 3 để gói đi tới mạng ngoài.

**“`localhost` trong container là localhost của host.”** Mỗi network namespace có loopback riêng. Container chỉ truy cập `127.0.0.1` của chính namespace mình, trừ các trường hợp dùng chung network namespace.

**“`EXPOSE` mở cổng ra host.”** `EXPOSE` là metadata của image. Cần publish port bằng `-p` hoặc Compose `ports` để chuyển tiếp từ host.

**“Publish port nghĩa là ứng dụng chắc chắn nhận được kết nối.”** Ứng dụng phải lắng nghe đúng cổng và địa chỉ trong container; firewall, DNAT/proxy và route cũng phải cho phép lưu lượng.

**“Outbound có gói đi ra thì kết nối chắc chắn thành công.”** Gói phản hồi có thể bị chặn hoặc không tìm được đường về. Cần kiểm tra cả hai chiều và trạng thái conntrack.

## Kết luận

Trong bridge networking trên Linux, gói tin từ ứng dụng đi qua socket và network namespace của container, ra interface `eth0`, qua veth peer và bridge trên host, rồi được kernel định tuyến tới mạng ngoài. Host có thể áp dụng firewall và SNAT/MASQUERADE; conntrack giữ trạng thái để dịch ngược gói phản hồi về IP/cổng của container. Với cổng publish, luồng đi vào thường được DNAT hoặc proxy chuyển từ cổng host tới IP/cổng container.

Để chẩn đoán, hãy lần theo từng chặng: socket và DNS, địa chỉ/route trong namespace, veth và bridge, forwarding và firewall trên host, NAT/conntrack, uplink và chiều phản hồi. Luôn xác định network driver và nền tảng thực thi vì host mode, rootless, overlay, Docker Desktop hoặc IPv6 có thể tạo packet path khác. Khi hiểu rõ các điểm chuyển tiếp này, người vận hành có thể khoanh vùng lỗi mạng container bằng bằng chứng từ route, interface, rule và packet capture thay vì chỉ dựa vào thông báo timeout của ứng dụng.
