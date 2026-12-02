# Mạng container, DNS và công bố dịch vụ

## Địa chỉ IP, route và NAT trong mạng bridge cơ bản

Mạng bridge là kiểu mạng phổ biến để kết nối các container trên cùng một Docker host. Mỗi container tham gia bridge network thường có interface mạng và địa chỉ IP riêng trong một subnet. Default gateway của container trỏ tới bridge trên host; host thực hiện định tuyến giữa các mạng và thường dùng NAT để cho phép container truy cập mạng bên ngoài. Khi cần nhận kết nối từ bên ngoài vào dịch vụ trong container, Docker có thể tạo quy tắc chuyển tiếp cổng (port publishing), thường dựa trên DNAT.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu địa chỉ IP, route và NAT giúp xác định đường đi của gói tin, xử lý lỗi kết nối giữa container với nhau hoặc với bên ngoài, và công bố dịch vụ đúng phạm vi cần thiết.

### 1. Bridge network tạo kết nối như thế nào?

Trên Linux, Docker bridge driver tạo một mạng lớp 2 ảo trên host. Mỗi container kết nối vào bridge thông qua một cặp virtual Ethernet (veth): một đầu nằm trong network namespace của container, đầu còn lại nằm trên host và được nối vào bridge. Trong container, interface thường có tên `eth0`; trên host, đầu veth có tên do kernel/runtime tạo.

Sơ đồ khái quát:

```mermaid
flowchart TB
    subgraph C1[Network namespace container A]
      A[eth0: 172.20.0.2]
    end
    subgraph C2[Network namespace container B]
      B[eth0: 172.20.0.3]
    end
    VA[veth peer A] --- BR[Linux bridge br-app\nGateway 172.20.0.1]
    VB[veth peer B] --- BR
    A --- VA
    B --- VB
    BR --> RT[Host routing table]
    RT --> NAT[Firewall / NAT rules]
    NAT --> EXT[External network]
```

Bridge kết nối các veth peer trong cùng mạng ảo. Container có thể giao tiếp với container khác trên cùng bridge bằng IP nội bộ; traffic ra ngoài đi qua gateway và bảng định tuyến của host. Việc một container có thể truy cập dịch vụ của container khác còn phụ thuộc firewall, cấu hình network, port lắng nghe và chính sách của ứng dụng.

Docker thường tạo default bridge có tên `bridge` và interface host thường là `docker0`. Khi tạo user-defined bridge, Docker tạo bridge riêng, thường có tên dạng `br-...`. Tên interface thực tế có thể thay đổi theo cấu hình và phiên bản; hãy kiểm tra bằng `docker network inspect` và `ip link` thay vì giả định tên.

### 2. Địa chỉ IP và subnet của container

Khi một container tham gia bridge network, Docker IPAM (IP Address Management) cấp cho nó một địa chỉ IP trong subnet của network. Subnet định nghĩa phạm vi địa chỉ; netmask/prefix cho biết phần network và phần host. Ví dụ:

```text
Network subnet: 172.20.0.0/24
Gateway:        172.20.0.1
Container A:    172.20.0.2
Container B:    172.20.0.3
Broadcast:      172.20.0.255
```

Đây là ví dụ minh họa. Docker không bảo đảm mọi bridge network đều dùng `172.20.0.0/24`; subnet thực tế được cấp theo cấu hình daemon, network hoặc IPAM. Default bridge thường có dải mặc định riêng, nhưng có thể được thay đổi.

Kiểm tra địa chỉ của container:

```bash
docker inspect \
  --format '{{json .NetworkSettings.Networks}}' \
  app-a

docker exec app-a ip addr show
docker exec app-a ip route
```

`docker inspect` hiển thị thông tin IPAM, gateway và địa chỉ gắn với container. `ip addr` cho biết interface và địa chỉ trong network namespace của container; `ip route` cho biết các route mà kernel dùng để chuyển gói tin.

Một container có thể kết nối nhiều network và vì thế có nhiều interface, địa chỉ IP và route. Khi đó, cần kiểm tra route cụ thể và thứ tự ưu tiên thay vì giả định chỉ có một `eth0` hoặc một gateway.

### 3. Default bridge và user-defined bridge

Docker có default bridge được tạo sẵn, nhưng với ứng dụng nhiều container nên ưu tiên user-defined bridge.

| Đặc điểm | Default bridge (`bridge`) | User-defined bridge |
|---|---|---|
| Tạo network | Docker tạo sẵn | Người vận hành tạo bằng `docker network create` |
| DNS theo tên container | Không có DNS tự động theo tên container như user-defined bridge; có thể cần `--link` cũ hoặc IP | Có DNS nội bộ cho container tham gia network, dùng tên/alias |
| Cấu hình | Phạm vi cấu hình ít linh hoạt hơn | Có thể chọn subnet, gateway, IP range, driver options và attach/detach |
| Cô lập ứng dụng | Nhiều container không liên quan có thể cùng nằm trên default bridge | Có thể tách network theo ứng dụng hoặc vùng tin cậy |
| Kết nối container | Các container trên cùng bridge có thể giao tiếp theo cấu hình firewall | Các container trên cùng user-defined bridge có thể giao tiếp và phân giải DNS nội bộ |

Tạo user-defined bridge:

```bash
docker network create \
  --driver bridge \
  --subnet 172.20.0.0/24 \
  --gateway 172.20.0.1 \
  app-net
```

Chạy hai container trong network:

```bash
docker run -d --name app-a --network app-net nginx:alpine
docker run -d --name app-b --network app-net alpine sleep 3600

docker network inspect app-net
docker exec app-b ping -c 2 app-a
```

Trong user-defined bridge, Docker cung cấp DNS nội bộ để `app-b` phân giải tên `app-a` thành địa chỉ IP trên network đó. `ping` chỉ kiểm tra khả năng ICMP; ứng dụng thực tế còn cần kiểm tra đúng TCP/UDP port và protocol.

### 4. Đặt IP tĩnh và quản lý IPAM

Thông thường nên để Docker tự cấp IP từ IPAM. Nếu có nhu cầu cụ thể như tích hợp hệ thống cũ hoặc cấu hình firewall theo địa chỉ cố định, có thể gán IP tĩnh trong user-defined network:

```bash
docker run -d \
  --name app-a \
  --network app-net \
  --ip 172.20.0.10 \
  nginx:alpine
```

Địa chỉ chỉ hợp lệ nếu thuộc subnet của network, chưa được cấp cho container khác và nằm trong phạm vi IPAM cho phép. Nếu dùng `--ip-range` để giới hạn pool cấp phát động, cần chọn IP tĩnh phù hợp với cách quản lý pool và tránh xung đột.

Ví dụ tạo network có dải IP động riêng:

```bash
docker network create \
  --driver bridge \
  --subnet 172.21.0.0/24 \
  --ip-range 172.21.0.128/25 \
  --gateway 172.21.0.1 \
  app-net-2
```

Địa chỉ trong `172.21.0.128/25` dành cho việc cấp phát động theo cấu hình IPAM; phần còn lại có thể được dùng cho các mục đích quản trị đã hoạch định. Cần đọc lại `docker network inspect app-net-2` để xác nhận cấu hình thực tế.

IP tĩnh bên trong bridge network không phải địa chỉ công khai và thường không nên được ghi cố định trong cấu hình ứng dụng. Dùng DNS/service name trong user-defined network giúp container vẫn kết nối được khi IP được cấp lại sau khi recreate. Nếu hệ thống cần định danh ổn định, ưu tiên service discovery thay vì phụ thuộc địa chỉ IP nội bộ.

### 5. Route trong network namespace của container

Routing quyết định gói tin được gửi trực tiếp tới mạng nào hoặc chuyển qua gateway nào. Một container đơn giản trên bridge thường có:

- Route tới subnet local, ví dụ `172.20.0.0/24 dev eth0`.
- Default route qua gateway bridge, ví dụ `default via 172.20.0.1 dev eth0`.

Kiểm tra:

```bash
docker exec app-a ip route
```

Ví dụ đầu ra minh họa:

```text
default via 172.20.0.1 dev eth0
172.20.0.0/24 dev eth0 proto kernel scope link src 172.20.0.10
```

Khi container gửi gói tới địa chỉ trong subnet local, kernel gửi trực tiếp qua `eth0` và bridge chuyển frame tới veth peer tương ứng. Khi gửi tới địa chỉ ngoài subnet, kernel dùng default route để chuyển gói tới gateway `172.20.0.1`.

Route table của container khác với route table của host. Container có network namespace riêng nên lệnh `ip route` bên trong container hiển thị bảng route của namespace đó. Host có bảng route riêng để chuyển tiếp gói giữa bridge và interface vật lý hoặc các network khác.

### 6. Đường đi của gói tin từ container ra Internet

Với cấu hình bridge thông thường, container dùng địa chỉ IP private trong subnet bridge. Địa chỉ này thường không được router bên ngoài định tuyến trực tiếp. Để container truy cập Internet, Docker host cần bật IP forwarding và áp dụng NAT masquerading cho traffic đi ra ngoài.

Đường đi khái quát:

1. Ứng dụng trong container tạo gói IP có source là IP container, ví dụ `172.20.0.10`.
2. Kernel container thấy đích không thuộc subnet local nên gửi gói tới default gateway `172.20.0.1`.
3. Gói đi qua veth peer và bridge trên host.
4. Host routing quyết định interface đi ra dựa trên route table.
5. Quy tắc firewall/NAT thường thực hiện SNAT hoặc MASQUERADE, đổi source IP thành địa chỉ phù hợp của host/interface đi ra.
6. Router bên ngoài nhận gói có source routable và chuyển tiếp tới Internet.
7. Gói phản hồi quay về host; conntrack dùng trạng thái NAT để ánh xạ đích trở lại IP/port ban đầu của container.

```mermaid
flowchart LR
    C[Container\n172.20.0.10] --> V[veth]
    V --> B[Bridge\n172.20.0.1]
    B --> R[Host routing]
    R --> N[SNAT / MASQUERADE]
    N --> H[Host egress IP]
    H --> I[Router / Internet]
    I --> H
    H --> CT[Conntrack reverse NAT]
    CT --> C
```

NAT không phải là routing. Routing chọn đường đi; NAT thay đổi địa chỉ hoặc port trong header gói tin theo quy tắc. Hai chức năng thường phối hợp để container có thể giao tiếp với mạng ngoài.

### 7. IP forwarding trên Docker host

Để host chuyển tiếp gói từ bridge ra interface khác, IPv4 forwarding phải được bật. Docker thường cấu hình forwarding khi cần, nhưng hành vi cụ thể phụ thuộc daemon, firewall backend và tùy chọn khởi chạy.

Kiểm tra trên Linux host:

```bash
sysctl net.ipv4.ip_forward
```

Giá trị `1` nghĩa là forwarding IPv4 được bật; `0` nghĩa là tắt. Có thể bật tạm thời để thử nghiệm:

```bash
sudo sysctl -w net.ipv4.ip_forward=1
```

Để cấu hình bền vững, quản lý giá trị qua file sysctl của hệ điều hành và quy trình cấu hình máy chủ. Không nên tự ý thay đổi forwarding trên host production khi chưa đánh giá tác động tới các network khác.

IPv6 forwarding là cấu hình riêng. Nếu triển khai IPv6 cho bridge network, cần cấu hình địa chỉ, route, forwarding và firewall IPv6 tương ứng; không thể suy ra IPv6 đã hoạt động chỉ vì IPv4 NAT hoạt động.

### 8. NAT masquerading cho kết nối đi ra

MASQUERADE là dạng SNAT thường dùng khi địa chỉ IP egress có thể thay đổi. Với container bridge, Docker có thể tạo quy tắc NAT để đổi source IP private của container thành IP của host khi gói rời host qua interface bên ngoài.

Ví dụ minh họa về ý tưởng rule iptables:

```bash
iptables -t nat -S POSTROUTING
```

Có thể thấy các rule liên quan tới subnet bridge và target `MASQUERADE`, nhưng tên chain, rule và thứ tự thực tế phụ thuộc Docker version, firewall backend và cấu hình host. Không nên sao chép một rule mẫu rồi áp dụng trực tiếp vào production nếu chưa hiểu toàn bộ chính sách firewall.

MASQUERADE thường cần thiết khi container dùng subnet private và host đóng vai trò gateway ra ngoài. Nếu mạng hạ tầng đã có route tĩnh tới subnet container và muốn giữ nguyên source IP, kiến trúc có thể dùng routing thay cho masquerading, nhưng cần cấu hình router, host forwarding và firewall phù hợp.

### 9. Port publishing và DNAT cho kết nối đi vào

Container trên bridge có IP private. Máy bên ngoài thường không truy cập trực tiếp được IP đó. `-p` hoặc `--publish` tạo ánh xạ cổng host tới cổng container; Docker cấu hình chuyển tiếp gói tới container tương ứng.

Ví dụ:

```bash
docker run -d \
  --name web \
  --network app-net \
  -p 8080:80 \
  nginx:alpine
```

Ý nghĩa:

- Host nhận kết nối tại cổng `8080`.
- Docker chuyển tiếp kết nối tới cổng `80` của container `web`.
- Ứng dụng bên trong container phải thực sự lắng nghe trên port `80` và trên địa chỉ phù hợp (thường là `0.0.0.0` trong container).

Luồng vào khái quát:

```mermaid
flowchart LR
    X[External client\nHost-IP:8080] --> F[Host firewall / DNAT]
    F --> B[Bridge network]
    B --> C[Container-IP:80]
```

DNAT thay đổi destination IP/port từ địa chỉ host sang IP/port container. Khi phản hồi quay về, conntrack áp dụng chuyển đổi ngược để kết nối nhìn từ client như đang giao tiếp với endpoint host đã gọi.

Port publishing khác với `EXPOSE` trong Dockerfile. `EXPOSE` là metadata mô tả cổng mà ứng dụng dự kiến sử dụng; nó không tự mở cổng trên host. Muốn công bố cổng ra host, cần cấu hình `-p`, Compose `ports` hoặc cơ chế publish tương ứng.

### 10. Bind địa chỉ host cụ thể khi publish port

Nếu chỉ muốn dịch vụ có thể truy cập từ host local, bind vào loopback:

```bash
docker run -d \
  --name admin-ui \
  -p 127.0.0.1:8081:80 \
  nginx:alpine
```

Khi đó host publish cổng `8081` trên `127.0.0.1`; máy khác trong mạng không thể kết nối trực tiếp tới địa chỉ LAN của host qua mapping này. Nếu dùng:

```bash
docker run -d -p 8080:80 nginx:alpine
```

Docker thường publish trên mọi địa chỉ host phù hợp, tùy cấu hình và phiên bản. Điều này có thể làm dịch vụ truy cập được từ các interface mạng khác nếu firewall cho phép. Vì vậy, cần chọn rõ địa chỉ bind và firewall policy.

Kiểm tra mapping:

```bash
docker port web
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

### 11. Giao tiếp giữa container cùng bridge và khác bridge

Các container cùng một user-defined bridge có thể giao tiếp trực tiếp qua IP nội bộ hoặc tên/alias DNS của Docker. Kết nối này thường không cần publish port ra host.

Ví dụ:

```bash
docker network create app-net
docker run -d --name api --network app-net my-api:1.0
docker run -d --name db --network app-net postgres:16
```

Ứng dụng trong `api` có thể kết nối tới `db:5432` nếu database lắng nghe trên cổng đó và credentials/configuration hợp lệ. Không cần `-p 5432:5432` nếu chỉ container cùng network cần truy cập database.

Hai container ở hai bridge network khác nhau thường bị cô lập ở lớp network theo rule của Docker. Nếu cần giao tiếp, có thể kết nối một container vào cả hai network hoặc thiết kế gateway/service trung gian:

```bash
docker network create frontend-net
docker network create backend-net

docker network connect frontend-net api
docker network connect backend-net api
```

Container `api` có hai interface/địa chỉ, một trên mỗi network. Cần kiểm tra route, DNS và chính sách firewall khi container kết nối nhiều mạng; việc attach vào nhiều network cũng mở rộng phạm vi truy cập của container.

### 12. Subnet overlap và xung đột route

Subnet bridge cần tránh trùng với mạng LAN, VPN, cloud VPC hoặc subnet của network Docker khác. Nếu hai mạng có CIDR chồng lấn, host hoặc container có thể chọn route không mong muốn, khiến kết nối tới một địa chỉ bị chuyển vào bridge thay vì VPN/LAN.

Trước khi tạo subnet tĩnh, kiểm tra route hiện có trên host:

```bash
ip route
ip route get 10.20.30.40
docker network ls
docker network inspect bridge
```

Chọn dải IP private theo kế hoạch địa chỉ của tổ chức. Không mặc định dùng một subnet phổ biến mà không kiểm tra VPN hoặc mạng cloud. Với môi trường nhiều Docker host, cần quản lý CIDR tập trung để tránh overlap khi kết nối site-to-site hoặc overlay network.

Nếu cần thay đổi subnet của một network, thường phải tạo network mới và kết nối lại container; thay đổi IPAM không nên thực hiện bằng cách sửa trực tiếp cấu hình nội bộ của Docker daemon.

### 13. Kiểm tra đường đi gói tin khi gặp lỗi

Một quy trình kiểm tra theo lớp giúp xác định điểm lỗi:

1. **Trong container:** kiểm tra interface, IP, route và DNS.
2. **Trên bridge:** kiểm tra bridge có tồn tại, veth có trạng thái UP và container được attach đúng network.
3. **Trên host:** kiểm tra route, IP forwarding và firewall policy.
4. **NAT:** kiểm tra rule SNAT/MASQUERADE cho outbound hoặc DNAT cho published port.
5. **Ứng dụng:** xác nhận process lắng nghe đúng port và bind đúng địa chỉ.
6. **Đường về:** kiểm tra route/conntrack và firewall có cho phép gói phản hồi.

Lệnh kiểm tra:

```bash
# Docker network và IPAM
docker network inspect app-net

# Interface và route trong container
docker exec app-a ip addr
docker exec app-a ip route

# Interface và route trên host
ip link
ip addr
ip route

# Trạng thái forwarding
sysctl net.ipv4.ip_forward

# Rule NAT (nếu host dùng iptables compatibility)
iptables -t nat -S

# Mapping cổng
docker port web
```

Nếu image không có `ip`, `ping`, `curl` hoặc `ss`, có thể dùng một container công cụ chẩn đoán được kết nối vào cùng network hoặc dùng công cụ trên host. Không cần cài tiện ích debug vào image production chỉ để xử lý một lần.

### 14. Firewall và quản lý rule NAT

Docker có thể tự quản lý rule firewall để cô lập bridge network, cho phép forwarding và thiết lập NAT/port publishing. Tùy hệ điều hành và cấu hình, Docker có thể tương tác với iptables hoặc nftables backend. Các rule được tạo có thứ tự và chain riêng; rule thủ công đặt sai vị trí có thể bị bỏ qua hoặc làm gián đoạn kết nối.

Nguyên tắc vận hành:

- Không xóa toàn bộ rule firewall khi Docker đang quản lý network.
- Không chỉnh sửa trực tiếp chain nội bộ của Docker nếu chưa hiểu tác động và cơ chế persist.
- Dùng cấu hình daemon/firewall được hỗ trợ để kiểm soát bridge, forwarding và masquerading.
- Đặt rule lọc traffic theo chính sách host ở đúng hook/chain và kiểm thử cả chiều vào lẫn chiều ra.
- Theo dõi khác biệt giữa iptables command tương thích và nftables backend thực tế.
- Không tắt firewall chỉ để làm cho container kết nối được.

Docker có các tùy chọn như `--iptables` hoặc `--ip-masq` trong một số cấu hình daemon/bridge; thay đổi chúng có thể khiến port publishing hoặc outbound NAT không hoạt động như mặc định. Hãy tham khảo tài liệu đúng phiên bản engine và kiểm tra firewall backend trước khi thay đổi.

### 15. IPv6 trong bridge network

IPv6 có thể được bật cho Docker network nếu daemon và host được cấu hình phù hợp. Một bridge có IPv6 cần prefix IPv6, gateway, forwarding và firewall IPv6 tương ứng. Cách NAT cũng khác: môi trường IPv6 thường ưu tiên định tuyến end-to-end, trong khi NAT66 không phải lúc nào cũng được khuyến nghị.

Ví dụ tạo bridge có IPv6 (yêu cầu daemon/host hỗ trợ IPv6):

```bash
docker network create \
  --driver bridge \
  --ipv6 \
  --subnet fd00:20::/64 \
  app-ipv6
```

Prefix `fd00:20::/64` là ví dụ ULA dùng trong mạng nội bộ, không phải địa chỉ IPv6 Internet-routable. Để container truy cập Internet qua IPv6, host cần có IPv6 routing, prefix phù hợp và firewall cho phép. Không giả định NAT IPv4 sẽ tự động cung cấp kết nối IPv6.

### 16. Ví dụ thực hành: bridge, route và port publishing

Thí nghiệm sau tạo một user-defined bridge, chạy web container và một container client để kiểm tra giao tiếp:

```bash
# Tạo bridge network riêng
docker network create \
  --driver bridge \
  --subnet 172.22.0.0/24 \
  --gateway 172.22.0.1 \
  lab-net

# Chạy web, publish cổng host 8088 tới cổng container 80
docker run -d \
  --name lab-web \
  --network lab-net \
  -p 127.0.0.1:8088:80 \
  nginx:alpine

# Chạy client trong cùng bridge network
docker run --rm \
  --network lab-net \
  curlimages/curl:latest \
  -I http://lab-web:80

# Kiểm tra mapping từ host
curl -I http://127.0.0.1:8088

# Xem IPAM, gateway và container endpoints
docker network inspect lab-net

# Dọn tài nguyên thí nghiệm
docker rm -f lab-web
docker network rm lab-net
```

Kết quả mong đợi:

- `lab-web` nhận IP trong subnet `172.22.0.0/24` và default route qua gateway `172.22.0.1`.
- Container curl phân giải tên `lab-web` qua DNS nội bộ của user-defined bridge và kết nối tới port 80.
- Host truy cập web qua loopback port `8088`; mapping này không bind trực tiếp lên mọi interface host.
- Container client không cần publish port để kết nối tới web container cùng network.

Để quan sát route trong container, dùng image chẩn đoán có `iproute2` hoặc cài công cụ trong một container tạm. Các lệnh cleanup chỉ nên chạy sau khi xác nhận network và container là tài nguyên của thí nghiệm.

### 17. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể có | Hướng kiểm tra |
|---|---|---|
| Container không truy cập Internet | Default route sai, forwarding tắt, thiếu MASQUERADE hoặc firewall chặn | Kiểm tra `ip route`, `ip_forward`, NAT rule và egress firewall |
| Hai container cùng bridge không kết nối được | Khác network, ứng dụng không lắng nghe, firewall hoặc port sai | Kiểm tra `docker network inspect`, DNS, socket và port ứng dụng |
| Container không phân giải tên container khác | Dùng default bridge hoặc container không cùng user-defined network | Tạo user-defined bridge và attach cả hai container |
| Host truy cập được nhưng máy khác không truy cập được | Port chỉ bind loopback hoặc firewall host chặn | Kiểm tra `docker port`, địa chỉ bind và firewall |
| Publish port nhưng kết nối bị refused | Ứng dụng không listen hoặc listen trên `127.0.0.1` bên trong container | Kiểm tra process bind `0.0.0.0`/interface phù hợp và port đích |
| Route tới VPN/LAN đi sai | Subnet Docker overlap với route bên ngoài | Kiểm tra `ip route get`, đổi CIDR và tạo lại network phù hợp |
| IP container thay đổi sau recreate | IP được cấp động bởi IPAM | Dùng DNS/service name hoặc cấu hình IPAM có chủ đích |
| NAT không hoạt động sau khi sửa firewall | Rule Docker bị xóa, đặt sai thứ tự hoặc backend khác | Kiểm tra firewall backend và khôi phục cấu hình được hỗ trợ |
| IPv4 chạy nhưng IPv6 không chạy | IPv6 daemon/network/forwarding/firewall chưa cấu hình | Kiểm tra prefix, route và policy IPv6 riêng |

### 18. Nguyên tắc thiết kế bridge network

- Dùng user-defined bridge cho nhóm container thuộc cùng ứng dụng để có DNS nội bộ và ranh giới mạng rõ ràng.
- Chọn subnet không chồng lấn với LAN, VPN, VPC và các network Docker khác.
- Để IPAM cấp IP động nếu ứng dụng có thể dùng DNS/service name; chỉ đặt IP tĩnh khi có yêu cầu rõ ràng.
- Hiểu default route của container trỏ tới gateway bridge và host route quyết định đường ra.
- Phân biệt routing với NAT: routing chọn đường, SNAT/MASQUERADE đổi source, DNAT đổi destination.
- Chỉ publish các cổng cần truy cập từ host hoặc mạng ngoài; bind loopback nếu dịch vụ chỉ dành cho host local.
- Không dùng `EXPOSE` thay cho port publishing.
- Kiểm tra IP forwarding, firewall và NAT cùng với trạng thái ứng dụng.
- Quản lý IPv6 như một cấu hình riêng, không giả định IPv4 NAT bao phủ IPv6.
- Tránh sửa trực tiếp rule nội bộ Docker hoặc tắt firewall để xử lý lỗi mạng.

Trong bridge network, mỗi container có địa chỉ IP và route riêng trong network namespace; bridge nối các container trên cùng subnet, còn host đóng vai trò gateway để định tuyến traffic ra ngoài. NAT masquerading thường giúp container dùng địa chỉ private truy cập mạng bên ngoài, trong khi DNAT/port publishing chuyển kết nối từ cổng host tới dịch vụ container. Khi nắm rõ từng chặng từ interface, veth, bridge, route, firewall tới NAT, người vận hành có thể xác định chính xác điểm lỗi và công bố dịch vụ với phạm vi truy cập phù hợp.
