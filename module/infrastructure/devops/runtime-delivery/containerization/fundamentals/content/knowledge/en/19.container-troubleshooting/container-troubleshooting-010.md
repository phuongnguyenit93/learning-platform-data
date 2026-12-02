# Xung đột cổng host và lỗi cấp phát địa chỉ mạng

Trong chương **Chẩn đoán các lỗi container thường gặp**, bài học này hướng dẫn nhận diện và xử lý hai nhóm lỗi mạng thường gặp khi chạy container: host port đã được sử dụng và Docker không thể cấp phát địa chỉ IP cho endpoint/container. Hai nhóm lỗi có thể xuất hiện cùng lúc nhưng xảy ra ở các lớp khác nhau: port publishing ánh xạ cổng host đến cổng container, còn IPAM quản lý subnet, gateway và địa chỉ của endpoint trên Docker network.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Chẩn đoán chính xác port và IPAM giúp khôi phục dịch vụ mà không vô tình dừng workload khác hoặc phá vỡ định tuyến của host.

## 1. Phân biệt hai lớp địa chỉ trong Docker networking

Khi chạy container ở bridge network, có ít nhất hai lớp cần xem xét:

- **Địa chỉ và cổng trong container/network:** container có địa chỉ IP trên Docker network và ứng dụng lắng nghe một cổng bên trong network namespace.
- **Địa chỉ và cổng trên host:** Docker có thể publish một host port và chuyển tiếp kết nối đến địa chỉ/cổng của container.

Ví dụ:

```bash
docker run -d --name orders-api -p 8080:8080 example/orders-api:1.0
```

Ứng dụng lắng nghe cổng `8080` trong container. Docker publish cổng host `8080` và chuyển tiếp traffic đến cổng `8080` của container. Nếu host port `8080` đã được một process hoặc container khác sử dụng, việc tạo port mapping có thể thất bại dù địa chỉ IP nội bộ của container vẫn còn khả dụng.

Ngược lại, Docker có thể không cấp được IP cho container vì subnet hết địa chỉ hoặc bị xung đột với network khác, dù host port dự định publish vẫn đang trống.

| Hiện tượng | Lớp gặp lỗi | Ví dụ nguyên nhân |
|---|---|---|
| `port is already allocated` | Host port publishing | Container khác đã publish cùng host IP/port/protocol |
| `bind: address already in use` | Host socket/listener | Process host đang lắng nghe cổng đó |
| `cannot assign requested address` | Host bind address | IP chỉ định không tồn tại trên host |
| `Pool overlaps with other one` | Docker IPAM/subnet | Subnet mới chồng lấn subnet của Docker network hiện có |
| `no available IPv4 addresses` | Docker IPAM allocation | Pool của network đã hết địa chỉ khả dụng |
| Static IP không hợp lệ | Endpoint/IPAM configuration | IP nằm ngoài subnet, trùng địa chỉ hoặc network chưa khai báo IPAM tương ứng |

```mermaid
flowchart TD
    START[Container không khởi động hoặc không kết nối được]
    PORT{Lỗi port publishing?}
    IPAM{Lỗi cấp phát network/IP?}
    HOST[Kiểm tra host listeners và Docker port mappings]
    SUBNET[Kiểm tra Docker networks, subnet, gateway và IPAM pool]
    FIXPORT[Chọn host port/bind address phù hợp]
    FIXIP[Chọn subnet không chồng lấn hoặc giải phóng IP]
    VERIFY[Xác minh container, route và kết nối]
    START --> PORT
    PORT -->|Có| HOST --> FIXPORT --> VERIFY
    PORT -->|Không| IPAM
    IPAM -->|Có| SUBNET --> FIXIP --> VERIFY
    IPAM -->|Không| VERIFY
```

## 2. Host port được xác định bởi địa chỉ, cổng và giao thức

Một listener trên host thường được xác định bởi tổ hợp:

- Địa chỉ IP local mà process bind.
- Port number.
- Transport protocol, thường là TCP hoặc UDP.
- Hành vi socket IPv4/IPv6 của hệ điều hành.

Hai service thường xung đột khi chúng cần bind cùng địa chỉ local, cùng port và cùng protocol. Một listener bind `0.0.0.0:8080` thường chiếm cổng TCP 8080 trên mọi interface IPv4, nên service khác khó có thể bind cùng cổng vào một địa chỉ IPv4 cụ thể. Listener TCP và UDP trên cùng số port có thể cùng tồn tại vì chúng là protocol khác nhau. Hành vi giữa IPv4 và IPv6 còn phụ thuộc cấu hình socket và hệ điều hành.

Các trường hợp thường gặp:

- Một web server trên host đang dùng TCP 8080.
- Một container khác đã publish `0.0.0.0:8080`.
- Một container publish `127.0.0.1:8080`, trong khi container khác cũng muốn bind cùng loopback/port/protocol.
- Một process đã bind wildcard address, khiến bind vào IP cụ thể cùng port bị từ chối.
- Docker Desktop đang giữ hoặc chuyển tiếp host port qua môi trường Linux VM.

Không nên kết luận rằng hai container luôn xung đột chỉ vì chúng dùng cùng container port. Nhiều container có thể cùng lắng nghe cổng `8080` bên trong network namespace riêng; xung đột chỉ xuất hiện nếu chúng tranh cùng host binding hoặc dùng network mode chia sẻ namespace/host.

## 3. Nhận diện lỗi port publishing

Một số thông báo thường gặp:

```text
Bind for 0.0.0.0:8080 failed: port is already allocated
```

Hoặc:

```text
listen tcp4 0.0.0.0:8080: bind: address already in use
```

Các thông báo này cho biết Docker không thể dành host binding theo yêu cầu. Cần tìm process hoặc container đang giữ binding đó trước khi đổi cấu hình.

### 3.1. Kiểm tra container đang publish port

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

Lệnh hiển thị các container đang chạy và port mapping của chúng. Có thể lọc container cụ thể:

```bash
docker port orders-api
docker inspect orders-api --format '{{json .HostConfig.PortBindings}}'
```

`docker port` cho biết host binding đang được công bố; `HostConfig.PortBindings` cho biết cấu hình mapping mà Docker nhận được. Cần phân biệt container port với host port: `8080->80/tcp` nghĩa là host port 8080 được chuyển tiếp đến container port 80.

### 3.2. Kiểm tra listener trên Linux

```bash
sudo ss -ltnp
sudo ss -lunp
```

- `-l`: chỉ hiển thị socket đang listen.
- `-t`: TCP.
- `-u`: UDP.
- `-n`: hiển thị số port/IP thay vì tên dịch vụ.
- `-p`: hiển thị process nếu có đủ quyền.

Kiểm tra riêng TCP 8080:

```bash
sudo ss -ltnp 'sport = :8080'
```

Có thể dùng `lsof` nếu được cài:

```bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
sudo lsof -nP -iUDP:8080
```

Không phải mọi listener đều hiển thị tên process nếu người dùng không có quyền phù hợp. Nếu output không có kết quả, vẫn cần kiểm tra Docker mapping, IPv6 và network mode.

### 3.3. Kiểm tra listener trên Windows

Trong PowerShell:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080
Get-NetUDPEndpoint -LocalPort 8080
```

Lấy PID và tên process:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
  Select-Object LocalAddress,LocalPort,OwningProcess
Get-Process -Id <PID>
```

Hoặc dùng:

```powershell
netstat -ano | findstr :8080
tasklist /FI "PID eq <PID>"
```

Trên Docker Desktop với WSL2/Hyper-V, cổng có thể được chuyển tiếp qua thành phần Docker Desktop hoặc Linux VM. Nếu listener không rõ ràng từ Windows, kiểm tra thêm container mapping và trạng thái Docker Desktop/WSL2.

### 3.4. Kiểm tra trên macOS

```bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
sudo lsof -nP -iUDP:8080
```

Docker Desktop chạy container trong Linux VM, nhưng port publish được chuyển tiếp ra host macOS. Kiểm tra cả Docker mapping và process macOS đang dùng cổng.

## 4. Cách xử lý xung đột host port

Sau khi xác định chủ sở hữu cổng, chọn thay đổi nhỏ nhất phù hợp với yêu cầu triển khai.

### 4.1. Dùng host port khác

Nếu service chỉ cần một cổng host khác, thay phần host port:

```bash
docker run -d \
  --name orders-api \
  -p 8081:8080 \
  example/orders-api:1.0
```

Client kết nối host port `8081`; ứng dụng bên trong container vẫn nghe `8080`. Đây thường là cách nhanh nhất để chạy nhiều service cùng loại trên một host.

Trong Compose:

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8081:8080"
```

### 4.2. Bind vào loopback nếu chỉ truy cập local

Nếu service chỉ phục vụ công cụ chạy trên host:

```yaml
services:
  admin:
    image: example/admin-ui:1.0
    ports:
      - "127.0.0.1:8081:8080"
```

Binding vào loopback giới hạn truy cập qua địa chỉ IPv4 local của host. Nếu cần IPv6 loopback, cấu hình riêng và xác minh bằng công cụ socket của hệ điều hành.

### 4.3. Dùng host port ngẫu nhiên

Khi không cần một host port cố định, có thể yêu cầu Docker chọn port khả dụng:

```bash
docker run -d --name api -p 8080 example/orders-api:1.0
docker port api 8080
```

Docker chọn host port và ánh xạ đến container port 8080. Dùng `docker port` để tìm port đã cấp. Cách này hữu ích cho test song song và CI, nhưng ứng dụng bên ngoài phải lấy port động thay vì giả định một số cố định.

Trong Compose, cú pháp chỉ ghi container port cũng có thể yêu cầu host port ngẫu nhiên:

```yaml
services:
  test-api:
    image: example/orders-api:1.0
    ports:
      - "8080"
```

### 4.4. Không publish port nếu chỉ container khác cần truy cập

Các service cùng user-defined network có thể kết nối qua service name và container port. Ví dụ API gọi `db:5432`; database không cần `ports: - "5432:5432"` nếu không có client ngoài Docker host cần truy cập.

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks: [backend]

  db:
    image: postgres:16
    networks: [backend]

networks:
  backend:
```

Không publish port giúp giảm host port conflicts và giảm bề mặt truy cập. `expose` không bắt buộc để các container cùng network giao tiếp; nó chủ yếu mô tả cổng nội bộ trong Compose model/image metadata.

### 4.5. Dừng service đang giữ cổng khi có chủ đích

Nếu listener là service cũ và đã xác nhận không còn cần thiết, dừng nó theo quy trình quản trị tương ứng. Với container:

```bash
docker stop old-api
```

Với service hệ điều hành, dùng service manager phù hợp sau khi xác nhận process và tác động. Không kill PID chỉ dựa vào số port; process có thể là dịch vụ dùng chung hoặc workload quan trọng.

Container đã dừng thông thường không còn giữ port mapping, nhưng cần xác nhận Docker đã giải phóng binding và không có process khác tiếp tục lắng nghe.

## 5. Một số nguyên nhân port conflict ít rõ ràng

### 5.1. Wildcard bind và địa chỉ cụ thể

Process bind `0.0.0.0:8080` có thể chiếm TCP 8080 trên tất cả IPv4 interface. Container khác muốn bind `192.168.1.10:8080` vẫn có thể thất bại vì wildcard listener đã chiếm địa chỉ đó.

Ngược lại, nếu service cũ chỉ bind `127.0.0.1:8080`, một service khác có thể bind vào một địa chỉ interface riêng trong một số hệ điều hành/cấu hình. Không dựa vào giả định này; kiểm tra socket thực tế và thử cấu hình có kiểm soát.

### 5.2. TCP và UDP

Port number không phải định danh duy nhất nếu khác transport protocol. Một DNS service có thể dùng UDP 53 và TCP 53 cùng lúc. Tuy nhiên, hai container tranh cùng host IP/port/protocol vẫn có thể xung đột.

### 5.3. IPv4 và IPv6

Một socket IPv6 bind vào `::` có thể nhận cả IPv6 và IPv4-mapped traffic nếu hệ điều hành cho phép dual-stack (`IPV6_V6ONLY` tắt). Vì vậy, một listener IPv6 wildcard có thể làm bind IPv4 cùng port thất bại. Hành vi mặc định khác nhau theo OS và cấu hình.

### 5.4. Host network mode

Container dùng `network_mode: host` chia sẻ network namespace của host trên nền tảng Linux phù hợp. Ứng dụng trong container bind trực tiếp cổng host; hai container cùng host network không thể cùng lắng nghe một socket tuple giống nhau. Trong mode này, port publishing bằng `-p` không hoạt động theo cách bridge thông thường.

### 5.5. Docker Desktop và cổng chuyển tiếp

Docker Desktop chạy Linux container trong VM/WSL2 nhưng publish port ra host Windows/macOS. Một port có thể bị chiếm ở host hoặc gặp lỗi trong lớp forwarding của Desktop. Kiểm tra cả:

- Process listener trên host.
- Container đang publish port.
- Compose project khác đang chạy.
- Docker Desktop/WSL2 VM và port forwarding state.
- VPN hoặc phần mềm bảo mật có thể ảnh hưởng đến route/forwarding.

## 6. Docker IPAM quản lý địa chỉ container như thế nào?

IPAM (IP Address Management) là thành phần quản lý subnet và phân bổ địa chỉ IP cho endpoint tham gia Docker network. Khi tạo bridge network, Docker chọn subnet từ các pool cấu hình; khi container kết nối network, IPAM cấp một địa chỉ chưa được dùng trong pool.

Một Docker network có thể có:

- **Subnet:** dải địa chỉ IP của network, ví dụ `172.30.0.0/24`.
- **Gateway:** địa chỉ gateway của network, thường là địa chỉ bridge gateway trên host.
- **IP range:** phần subnet dành cho cấp phát động nếu được cấu hình.
- **Auxiliary addresses:** các địa chỉ được dành riêng để không cấp cho endpoint thông thường.
- **Endpoint addresses:** IP được cấp cho container hoặc endpoint kết nối network.

Ví dụ network:

```text
Network:   app-backend
Subnet:    172.30.0.0/24
Gateway:   172.30.0.1
IP range:  172.30.0.128/25
Container: 172.30.0.129, 172.30.0.130, ...
```

IP range là pool con dành cho allocation động. Subnet xác định phạm vi địa chỉ của network. Gateway và địa chỉ dành riêng không được cấp như IP endpoint thông thường.

## 7. Lỗi subnet overlap và xung đột route

Docker thường báo lỗi tương tự:

```text
Pool overlaps with other one on this address space
```

Lỗi này thường xuất hiện khi tạo Docker network có subnet chồng lấn với subnet của Docker network khác trong cùng address space do IPAM quản lý.

Một vấn đề khác có thể xảy ra khi subnet Docker chồng lấn với mạng LAN, VPN hoặc route của host. Việc tạo network có thể thành công tùy môi trường, nhưng route đến cùng một dải có thể trở nên mơ hồ: host không biết nên gửi packet qua Docker bridge hay VPN/LAN. Kết quả là container không truy cập được dịch vụ ở mạng ngoài, hoặc traffic đi nhầm interface.

Ví dụ:

- LAN văn phòng sử dụng `10.20.0.0/16`.
- VPN công ty cũng route `10.20.0.0/16`.
- Docker network được tạo với `10.20.5.0/24`.

Subnet Docker chồng lấn với route LAN/VPN. Container có thể gửi traffic đến địa chỉ `10.20.5.10` theo route Docker local thay vì qua VPN, hoặc ngược lại tùy route priority và host implementation.

Trước khi chọn subnet, kiểm tra:

- Các Docker network đang tồn tại.
- Route của host.
- Dải địa chỉ LAN, VPN, cloud VPC/VNet và network peering.
- Các dải RFC1918 đã được tổ chức phân bổ.
- Các Docker host khác nếu có kết nối overlay hoặc routing liên host.

Không chọn subnet chỉ vì nó trông ít được dùng trên một máy; cần tránh chồng lấn trong toàn bộ phạm vi mạng có thể kết nối.

## 8. Kiểm tra subnet và route đang tồn tại

### 8.1. Liệt kê Docker networks

```bash
docker network ls
```

Xem cấu hình một network:

```bash
docker network inspect bridge
docker network inspect app-backend
```

Trong output, xem `IPAM.Config` để tìm subnet, gateway và auxiliary addresses. Xem `Containers` để biết endpoint nào đang dùng network và IP nào đã được cấp.

Có thể rút gọn output bằng format:

```bash
docker network inspect app-backend --format '{{json .IPAM.Config}}'
```

### 8.2. Kiểm tra route trên Linux

```bash
ip addr
ip route
ip route get 10.20.5.10
```

`ip route get` cho biết kernel dự kiến chọn route/interface nào cho một đích cụ thể. Thay địa chỉ ví dụ bằng IP đang gặp sự cố.

Kiểm tra route IPv6 khi cần:

```bash
ip -6 addr
ip -6 route
```

### 8.3. Kiểm tra trên Windows

```powershell
Get-NetRoute -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv4
route print -4
```

Với Docker Desktop/WSL2, route bên trong Linux VM có thể khác route Windows host. Khi nghi ngờ xung đột VPN, kiểm tra route trên cả host và môi trường Linux mà Docker Engine đang chạy.

### 8.4. Kiểm tra trên macOS

```bash
ifconfig
netstat -rn -f inet
netstat -rn -f inet6
```

VPN client có thể cài route động sau khi kết nối. So sánh route trước và sau khi VPN bật để xác định dải nào bị chồng lấn.

## 9. Cấp phát IP hết pool hoặc không hợp lệ

### 9.1. Hết địa chỉ khả dụng

Nếu subnet nhỏ hoặc có nhiều endpoint, Docker có thể không còn địa chỉ khả dụng. Ví dụ một `/29` chỉ có 8 địa chỉ IPv4 tổng cộng; sau khi dành địa chỉ network, broadcast, gateway và các địa chỉ đặc biệt, số endpoint có thể dùng ít hơn nhiều.

Các nguyên nhân thường gặp:

- Subnet được chọn quá nhỏ so với số container/endpoint.
- Nhiều container kết nối nhiều network và mỗi network cần một địa chỉ riêng.
- Endpoint cũ hoặc workload khác vẫn đang kết nối network.
- IP range cấp phát động quá nhỏ.
- Các địa chỉ bị dành riêng bởi gateway hoặc `aux_addresses`.

Thông báo có thể nói không còn IPv4 address khả dụng hoặc không thể cấp endpoint. Kiểm tra `docker network inspect` để xem container và IP đang dùng trước khi thay subnet.

### 9.2. Static IP nằm ngoài subnet

Compose có thể khai báo `ipv4_address`:

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks:
      backend:
        ipv4_address: 172.30.0.10

networks:
  backend:
    ipam:
      config:
        - subnet: 172.30.0.0/24
          gateway: 172.30.0.1
```

Địa chỉ tĩnh phải thuộc subnet đã cấu hình, không được là địa chỉ network/broadcast/gateway hoặc địa chỉ đang được endpoint khác sử dụng. Nếu network không khai báo subnet phù hợp, Docker không thể xác nhận và cấp địa chỉ tĩnh như yêu cầu.

### 9.3. Hai endpoint được gán cùng một IP

Nếu nhiều service khai báo cùng static IP trên cùng network, endpoint thứ hai không thể nhận địa chỉ đó. Một IP chỉ được cấp cho một endpoint trong cùng network tại một thời điểm.

Không nên gán static IP cho mọi service chỉ để tránh DNS. Docker user-defined network hỗ trợ DNS theo service name; IP có thể thay đổi khi container được recreate, nhưng tên service/alias vẫn là cách tham chiếu ổn định hơn.

### 9.4. Gateway không thuộc subnet

Gateway phải thuộc subnet được khai báo và không xung đột với địa chỉ khác. Nếu gateway nằm ngoài subnet hoặc bị trùng với IP endpoint/reserved address, IPAM có thể từ chối cấu hình hoặc network hoạt động sai.

### 9.5. IP range và auxiliary address

Nếu đặt `ip_range`, cần bảo đảm range nằm trong subnet. `aux_addresses` dùng để dành trước các IP cho mục đích riêng; nếu khai báo quá nhiều hoặc chồng lấn với gateway/range, pool động có thể thiếu địa chỉ.

Ví dụ:

```yaml
networks:
  backend:
    driver: bridge
    ipam:
      config:
        - subnet: 172.30.0.0/24
          ip_range: 172.30.0.128/25
          gateway: 172.30.0.1
          aux_addresses:
            reserved-monitor: 172.30.0.10
```

Địa chỉ `172.30.0.10` được dành riêng, không cấp cho endpoint thông thường. Cần quản lý danh sách reserved address để tránh trùng lặp và tránh làm pool quá nhỏ.

## 10. Chọn subnet và cấu hình IPAM rõ ràng

Khi hệ thống có nhiều project, VPN hoặc nhiều Docker host, nên lập kế hoạch dải mạng thay vì để mọi project tự chọn subnet tùy ý.

### 10.1. Chọn dải không chồng lấn

Chọn một dải RFC1918 chưa được dùng trong phạm vi mạng liên quan, ví dụ `172.30.0.0/16` hoặc một phần phù hợp của `10.0.0.0/8`. Đây chỉ là ví dụ; phải đối chiếu với LAN, VPN, VPC/VNet và các Docker network hiện có.

Chia dải lớn thành subnet theo project hoặc mục đích:

```text
172.30.10.0/24  -> project orders
172.30.11.0/24  -> project billing
172.30.12.0/24  -> project observability
```

Không cần dùng đúng các dải ví dụ. Điều quan trọng là có quy ước phân bổ và ghi nhận để tránh hai project tạo network chồng lấn.

### 10.2. Tạo network với subnet và gateway

```bash
docker network create \
  --driver bridge \
  --subnet 172.30.10.0/24 \
  --ip-range 172.30.10.128/25 \
  --gateway 172.30.10.1 \
  orders-backend
```

Lệnh tạo bridge network `orders-backend` với subnet `/24`, gateway `.1` và dynamic allocation range `/25` ở nửa cuối subnet. Chỉ dùng sau khi xác minh subnet không chồng lấn với các route hoặc Docker network hiện có.

### 10.3. Cấu hình default address pools

Docker daemon có thể cấu hình các pool mặc định dùng để cấp subnet cho network mới. Trên Linux, cấu hình trong `/etc/docker/daemon.json` có thể có dạng:

```json
{
  "default-address-pools": [
    {"base": "172.30.0.0/16", "size": 24},
    {"base": "172.31.0.0/16", "size": 24}
  ]
}
```

`base` là dải lớn và `size` là prefix length của subnet được cấp từ pool đó. Ví dụ `/16` được chia thành các subnet `/24`. Cấu hình này áp dụng cho network mới do daemon tạo; không tự động thay subnet của các network đã tồn tại.

Trước khi chỉnh daemon config:

- Hợp nhất với các thuộc tính JSON hiện có, không ghi đè tùy tiện.
- Kiểm tra các dải base không chồng lấn với LAN/VPN/cloud network.
- Lập kế hoạch recreate network nếu cần chuyển các project hiện có.
- Khởi động lại Docker daemon theo quy trình của host và kiểm tra workload bị ảnh hưởng.

Trên Docker Desktop, cấu hình daemon có thể được quản lý trong giao diện/settings của Desktop thay vì file Linux host như cài đặt Docker Engine native. Cần áp dụng đúng hướng dẫn cho nền tảng.

## 11. Compose IPAM và static address

Ví dụ Compose khai báo subnet rõ ràng:

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks:
      backend:
        ipv4_address: 172.30.10.10

  db:
    image: postgres:16
    networks:
      backend:
        ipv4_address: 172.30.10.20

networks:
  backend:
    driver: bridge
    ipam:
      config:
        - subnet: 172.30.10.0/24
          gateway: 172.30.10.1
```

Hai static IP nằm trong subnet và không trùng nhau. Trong đa số ứng dụng Compose, không cần khai báo static IP; service discovery theo tên service ổn định hơn và giảm rủi ro xung đột địa chỉ.

Nếu dùng static IP vì yêu cầu tích hợp bên ngoài, ghi nhận địa chỉ đã dành riêng trong sơ đồ IPAM và tránh cấp cùng địa chỉ cho workload khác. Cân nhắc `ip_range` để tách pool động khỏi vùng địa chỉ dành cho static assignment, sau đó xác minh behavior với Docker Engine/Compose version thực tế.

## 12. DNS và service discovery sau khi đổi IP

Container có thể nhận IP mới sau khi recreate hoặc reconnect network. Ứng dụng không nên lưu cứng container IP nếu có thể dùng DNS service name trên user-defined network.

Ví dụ API kết nối database bằng hostname `db`:

```text
DB_HOST=db
DB_PORT=5432
```

Khi container database được thay thế, Docker DNS trên user-defined network có thể phân giải service/container name đến endpoint hiện tại. Ứng dụng vẫn cần xử lý DNS refresh, reconnect và connection pool khi endpoint thay đổi.

Nếu một service không phân giải được tên:

1. Kiểm tra hai container có network chung không.
2. Kiểm tra alias/service name và network inspect.
3. Kiểm tra DNS resolver bên trong container.
4. Kiểm tra ứng dụng có cache IP quá lâu không.
5. Kiểm tra network vừa bị recreate hoặc endpoint chưa attach.

DNS lỗi không đồng nghĩa IPAM hết địa chỉ; đó là lớp service discovery cần chẩn đoán riêng.

## 13. Quy trình chẩn đoán host port conflict

Thực hiện theo thứ tự để không dừng nhầm workload:

1. Ghi lại host IP, host port, container port và protocol trong cấu hình `ports`.
2. Đọc nguyên văn lỗi khi `docker compose up` hoặc `docker run`.
3. Kiểm tra container đang chạy và port mappings bằng `docker ps`/`docker port`.
4. Kiểm tra process listener trên host bằng `ss`, `lsof` hoặc PowerShell networking cmdlets.
5. Xác định process/service sở hữu cổng và mục đích của nó.
6. Chọn host port khác, bind address hẹp hơn hoặc bỏ port publishing nếu chỉ cần container-to-container traffic.
7. Nếu service cũ cần dừng, thực hiện theo quy trình quản trị đã xác nhận.
8. Khởi động lại đúng service và xác minh mapping bằng `docker port`.
9. Kiểm tra kết nối từ đúng nguồn: localhost, LAN hoặc container network.

Không chỉ kiểm tra `docker ps` vì process host ngoài Docker cũng có thể chiếm port. Cũng không kill PID trước khi xác định service và tác động.

## 14. Quy trình chẩn đoán lỗi IPAM/address allocation

1. Đọc lỗi để phân loại subnet overlap, pool exhaustion, invalid static IP hay gateway issue.
2. Liệt kê Docker networks bằng `docker network ls`.
3. Inspect các network liên quan, ghi lại subnet, gateway, IP range và endpoint IP.
4. Kiểm tra route và interface của host, bao gồm VPN/LAN/cloud routes.
5. Đối chiếu static IP, gateway, auxiliary addresses và IP range trong Compose.
6. Xác định network có endpoint cũ hoặc workload nào còn sử dụng.
7. Nếu subnet chồng lấn, chọn subnet mới không chồng lấn với tất cả route liên quan.
8. Nếu pool hết, đánh giá lại subnet size, IP range và số endpoint; chỉ giải phóng network sau khi xác nhận không còn workload phụ thuộc.
9. Recreate đúng network/project khi cần, sau đó xác minh IP và DNS service name.

Không chạy `docker network prune` như phản xạ đầu tiên. Lệnh này xóa tất cả network không được container sử dụng tại thời điểm chạy; network external hoặc chuẩn bị dùng có thể bị xóa nếu đang không có endpoint. Inspect và xác nhận ownership trước khi xóa.

## 15. Ví dụ lỗi và cách xử lý

### 15.1. Hai Compose project cùng publish host port

Project A:

```yaml
services:
  api:
    image: example/api-a:1.0
    ports:
      - "8080:8080"
```

Project B:

```yaml
services:
  api:
    image: example/api-b:1.0
    ports:
      - "8080:8080"
```

Nếu cả hai cùng bind trên một host IP/protocol, project khởi động sau có thể báo port đã được cấp phát. Sửa project B thành:

```yaml
ports:
  - "8081:8080"
```

Container port vẫn là 8080, host port đổi thành 8081.

### 15.2. Hai Docker network có subnet chồng lấn

Network cũ:

```bash
docker network create --subnet 172.30.0.0/24 legacy-net
```

Network mới thử tạo:

```bash
docker network create --subnet 172.30.0.128/25 new-net
```

Subnet `172.30.0.128/25` nằm bên trong `172.30.0.0/24`, nên IPAM có thể từ chối vì overlap. Chọn dải khác, ví dụ `172.30.1.0/24`, sau khi kiểm tra route host và các Docker network khác.

### 15.3. Static IP không thuộc subnet

Nếu network có subnet `172.30.10.0/24` nhưng service khai báo `172.31.10.10`, IP nằm ngoài subnet và endpoint không thể được tạo theo cấu hình đó. Chọn IP trong subnet đã cấu hình, hoặc sửa IPAM subnet theo kế hoạch mạng.

### 15.4. Pool nhỏ bị cạn

Một network lab `/29` có ít địa chỉ khả dụng. Khi nhiều container hoặc endpoint kết nối vào, Docker có thể không còn IP. Tăng subnet size sau khi xác minh không overlap, hoặc giảm endpoint không cần thiết. Không xóa container đang chạy chỉ để giải phóng IP nếu chưa biết service nào phụ thuộc.

## 16. Lỗi thường gặp và cách xử lý

| Thông báo/hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `port is already allocated` | Container khác đã publish cùng host binding | Kiểm tra `docker ps`, `docker port`; đổi host port hoặc dừng service cũ có chủ đích |
| `bind: address already in use` | Process host hoặc listener khác đang giữ socket | Dùng `ss`/`lsof`/PowerShell để xác định PID và owner |
| `cannot assign requested address` | Host IP được yêu cầu không tồn tại trên host | Kiểm tra `ip addr`/`Get-NetIPAddress`; chọn IP interface hợp lệ hoặc loopback |
| Port publish thành công nhưng client ngoài host không vào được | Bind loopback, firewall hoặc route chặn | Kiểm tra host binding, firewall và đường mạng từ client |
| `Pool overlaps with other one on this address space` | Subnet mới chồng lấn Docker network hiện có | Inspect network, chọn subnet khác không overlap |
| Không tìm được pool IPv4 không overlap | Default address pools đã bị dùng hoặc chồng lấn với network hiện có | Rà soát pool, cấu hình `default-address-pools` cho network mới theo kế hoạch |
| Không còn IPv4 address khả dụng | Subnet/IP range quá nhỏ hoặc endpoint đã dùng hết pool | Inspect endpoint, tăng subnet/pool hoặc giải phóng endpoint không còn dùng |
| Static IP không hợp lệ | IP ngoài subnet, trùng IP, hoặc network chưa cấu hình IPAM | Đối chiếu `ipv4_address` với subnet, gateway và địa chỉ đã cấp |
| Container không truy cập được LAN/VPN | Docker subnet overlap route LAN/VPN hoặc route priority không phù hợp | So sánh `ip route`/route table host với Docker IPAM; chọn subnet khác |
| Container có IP nhưng không phân giải service name | Không có network chung, alias sai hoặc DNS cache | Inspect network, kiểm tra alias và resolver |
| Lỗi chỉ xuất hiện trên Docker Desktop | Port forwarding/VM/WSL2 hoặc VPN route khác host native | Kiểm tra listener host, Docker Desktop, WSL2 và route trong Linux VM |

## 17. Thực hành: xử lý port conflict và IPAM overlap

Thực hiện trong môi trường lab, dùng dải địa chỉ dành riêng cho thử nghiệm và không thay đổi network production.

### 17.1. Tạo container chiếm host port

```bash
docker run -d --name port-owner -p 127.0.0.1:18080:80 nginx:alpine
docker port port-owner
```

Ghi lại host IP/port/protocol mà Docker publish.

### 17.2. Thử publish cùng port

```bash
docker run -d --name port-conflict -p 127.0.0.1:18080:80 nginx:alpine
```

Lệnh thứ hai dự kiến thất bại do host binding đã được container đầu sử dụng. Đọc lỗi và xác nhận bằng:

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

### 17.3. Khắc phục bằng host port khác

```bash
docker run -d --name port-alternative -p 127.0.0.1:18081:80 nginx:alpine
docker port port-alternative
```

Hai container dùng cùng container port 80 nhưng host port khác nhau.

### 17.4. Tạo network IPAM

```bash
docker network create \
  --driver bridge \
  --subnet 172.30.250.0/24 \
  --gateway 172.30.250.1 \
  ipam-lab
```

Chỉ dùng dải ví dụ nếu đã xác nhận nó không chồng lấn với LAN, VPN hoặc Docker network hiện có. Kiểm tra:

```bash
docker network inspect ipam-lab
```

### 17.5. Thử subnet overlap

```bash
docker network create --driver bridge --subnet 172.30.250.128/25 ipam-overlap-lab
```

Lệnh này dự kiến bị IPAM từ chối vì subnet nằm trong `172.30.250.0/24`. Ghi lại thông báo lỗi và xác nhận network đầu tiên vẫn tồn tại.

### 17.6. Dọn dẹp đúng tài nguyên lab

```bash
docker rm -f port-owner port-alternative
docker network rm ipam-lab
```

Container `port-conflict` có thể chưa được tạo vì lệnh thất bại. Nếu cần xác nhận, kiểm tra tên container trước khi xóa. Chỉ xóa network lab sau khi không còn endpoint kết nối.

## 18. Checklist trước khi triển khai

- Ghi rõ host IP, host port, container port và protocol cho từng port mapping.
- Không publish port nếu chỉ container khác cần truy cập.
- Dùng host port khác hoặc port động cho nhiều instance trên cùng host.
- Bind loopback khi service chỉ dành cho truy cập local.
- Kiểm tra listener host và container mapping trước khi dừng bất kỳ process nào.
- Kiểm tra subnet, gateway, IP range và auxiliary addresses trước khi tạo network.
- Đối chiếu Docker subnet với LAN, VPN, cloud VPC/VNet và route liên quan.
- Hạn chế static IP; ưu tiên service DNS name trên user-defined network.
- Nếu cần static IP, ghi nhận và dành riêng địa chỉ để tránh trùng lặp.
- Chọn subnet đủ lớn cho số endpoint dự kiến và tăng trưởng.
- Inspect network trước khi remove/prune; không xóa network đang được sử dụng.
- Xác minh port mapping, IP, route và DNS sau khi khởi động.
- Với Docker Desktop, kiểm tra thêm host forwarding, Linux VM/WSL2 và VPN.

## 19. Kết luận

Host port conflict xảy ra khi Docker không thể dành tổ hợp host IP, port và protocol theo yêu cầu. Hãy xác định listener hoặc container đang giữ binding, sau đó chọn host port khác, bind vào địa chỉ hẹp hơn hoặc bỏ publish nếu chỉ cần giao tiếp nội bộ.

Lỗi IPAM xuất hiện khi subnet chồng lấn, pool hết, gateway/static IP không hợp lệ hoặc địa chỉ đã được cấp cho endpoint khác. Cần inspect Docker network, kiểm tra route host và đối chiếu với LAN/VPN trước khi thay subnet hoặc xóa network. Phân biệt hai lớp port publishing và IP allocation, kết hợp service DNS name cùng quy hoạch IP rõ ràng, giúp xử lý sự cố có kiểm soát và tránh làm gián đoạn workload không liên quan.
