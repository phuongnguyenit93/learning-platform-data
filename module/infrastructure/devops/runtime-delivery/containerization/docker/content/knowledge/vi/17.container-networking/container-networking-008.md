# Dải địa chỉ, subnet, gateway và xung đột với mạng máy chủ

Một container có thể chạy khỏe mạnh và phân giải được tên dịch vụ nhưng không kết nối được VPN, mạng nội bộ công ty hoặc database trong VPC. Nguyên nhân đôi khi không nằm ở ứng dụng, Dockerfile hay DNS: **dải IP do Docker cấp cho mạng container trùng hoặc chồng lấn với dải IP mà máy chủ cần truy cập**. Hệ điều hành chọn đường đi dựa trên bảng định tuyến; nếu tuyến tới subnet Docker cạnh tranh với tuyến LAN/VPN, gói tin có thể đi sai nơi.

Bài thuộc chương **Mạng container** của mô-đun Docker. Bạn sẽ học cách đọc địa chỉ IPv4/CIDR, phân biệt **subnet**, **dải cấp phát IP**, **gateway**, **route** và **cổng publish**; xem Docker IPAM phân phối địa chỉ trên bridge network; nhận diện xung đột với máy chủ, mạng VPN và Docker network khác; cấu hình dải IP phù hợp trong Docker CLI/Compose; và điều tra lỗi mà không làm gián đoạn những mạng đang hoạt động.

Các ví dụ sử dụng Docker Engine với **Linux container** và user-defined bridge network. Docker Desktop trên Windows/macOS có thêm lớp VM/mạng ảo, còn Windows container, Swarm overlay, macvlan và các network driver khác có những quy tắc bổ sung. Những dải IP trong bài **chỉ để minh họa**: trước khi tạo mạng thật, bắt buộc đối chiếu mạng Docker hiện có, LAN, VPN, cloud và chính sách địa chỉ của tổ chức.

## 1. Mô hình tư duy: địa chỉ IP nằm trong subnet, gateway dẫn ra ngoài

Một container gắn vào mạng bridge thường nhận một địa chỉ IP thuộc subnet của mạng đó, chẳng hạn `10.250.236.130/24`. Bridge của Docker có một địa chỉ gateway, ví dụ `10.250.236.1`; container dùng gateway này làm next hop cho các đích ngoài những mạng có route trực tiếp, tùy bảng định tuyến và các mạng container được gắn.

```mermaid
flowchart LR
    subgraph NET["Docker bridge: 10.250.236.0/24"]
        APP["Container app<br/>10.250.236.130"]
        DB["Container db<br/>10.250.236.131"]
        GW["Bridge gateway<br/>10.250.236.1"]
        APP <-->|"Trong cùng subnet"| DB
        APP --> GW
    end
    GW --> ROUTE["Host routing / forwarding / NAT"]
    ROUTE --> EXT["LAN, VPN, Internet (nếu được phép)"]
```

Có ba ý quan trọng:

1. **IP container** là địa chỉ của endpoint trên network cụ thể. Một container tham gia nhiều mạng có thể có **nhiều địa chỉ IP**.
2. **Gateway** của user-defined bridge thường là địa chỉ bridge phía daemon host. Nó không đồng nghĩa router LAN, IP máy tính đang dùng trình duyệt hay cổng publish của ứng dụng.
3. **Route** quyết định gói tin đi đến đích nào. Dải IP khác nhau chỉ hữu ích khi chúng không **chồng lấn theo quy tắc chọn tuyến** với những mạng mà host/VM cần tiếp cận.

### Năm khái niệm dễ bị nhầm

| Khái niệm | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| **IP address** | `10.250.236.130` | Endpoint nào đang dùng địa chỉ này? |
| **Subnet/CIDR** | `10.250.236.0/24` | Những địa chỉ nào thuộc cùng mạng IP? |
| **IP allocation range** | `10.250.236.128/25` | IPAM có thể tự cấp động từ vùng nào? |
| **Gateway** | `10.250.236.1` | Với route mặc định/route cần next hop, container gửi gói qua đâu? |
| **Published port** | `127.0.0.1:18080:8000` | Dịch vụ được công bố tại cổng nào trên host? |

**Không nhầm `-p 18080:8000` với việc gán IP tĩnh.** Publish port cấu hình đường vào dịch vụ từ host/phía ngoài theo chính sách, còn subnet và gateway quản lý mạng container.

## 2. Đọc ký hiệu CIDR và xác định phạm vi địa chỉ

IPv4 có 32 bit. Trong địa chỉ `10.250.236.130/24`, phần `/24` cho biết **24 bit dành cho network prefix**; 8 bit còn lại dành cho các địa chỉ thuộc subnet.

| CIDR ví dụ | Subnet mask | Số địa chỉ tổng cộng | Diễn giải |
| --- | --- | ---: | --- |
| `10.250.0.0/16` | `255.255.0.0` | 65.536 | Các địa chỉ có hai octet đầu cố định |
| `10.250.236.0/24` | `255.255.255.0` | 256 | Dải từ `10.250.236.0` tới `10.250.236.255` |
| `10.250.236.128/25` | `255.255.255.128` | 128 | Nửa trên của dải `10.250.236.0/24` |
| `10.250.236.0/28` | `255.255.255.240` | 16 | Dải nhỏ, cần tính cả gateway và địa chỉ dành riêng |

Trong ví dụ mạng `10.250.236.0/24`:

- **Network address:** `10.250.236.0`.
- **Broadcast theo quy tắc subnet IPv4 thông thường:** `10.250.236.255`.
- **Một gateway có thể chọn:** `10.250.236.1`.
- **Địa chỉ container ví dụ:** `10.250.236.10`, `10.250.236.130`.
- **Vùng cấp phát động tùy chọn:** `10.250.236.128/25`, là một tập con của subnet `/24`.

Đừng lấy 256 trừ 2 rồi mặc định Docker luôn cấp được đúng 254 container. Địa chỉ network/broadcast, gateway, địa chỉ do Docker/network driver giữ lại, `aux-address`, endpoint đã dùng và chính sách cấp phát đều ảnh hưởng sức chứa thực tế.

### Subnet khác IP range

Giả sử bạn cấu hình:

```text
subnet   = 10.250.236.0/24
gateway  = 10.250.236.1
ip_range = 10.250.236.128/25
```

`subnet` xác định toàn bộ mạng; `gateway` phải phù hợp mạng đó; `ip_range` giới hạn **vùng mà IPAM sử dụng khi tự cấp địa chỉ**. Bạn có thể chủ động dành những địa chỉ hợp lệ bên ngoài vùng tự cấp cho các endpoint cần IP tĩnh, nhưng phải tránh trùng gateway, endpoint khác và những địa chỉ bị giữ lại.

Một địa chỉ như `10.250.237.10` **không thuộc** subnet `10.250.236.0/24`. Ngược lại, hai CIDR `10.250.236.0/24` và `10.250.236.128/25` **chồng lấn** vì dải `/25` nằm bên trong dải `/24`. Chỉ khác cách viết prefix **không** làm chúng thành hai mạng độc lập.

### Các vùng private IPv4 thường gặp

Theo RFC 1918, các dải IP private là:

| Dải private | Prefix |
| --- | --- |
| `10.0.0.0` – `10.255.255.255` | `10.0.0.0/8` |
| `172.16.0.0` – `172.31.255.255` | `172.16.0.0/12` |
| `192.168.0.0` – `192.168.255.255` | `192.168.0.0/16` |

**Private không có nghĩa “chưa ai dùng”.** Mạng gia đình, VPN công ty, cloud VPC, Kubernetes pod/service network và các Docker network đều có thể sử dụng những dải này. Một subnet không được định tuyến công khai trên Internet vẫn có thể xung đột nghiêm trọng với đường đi trong nội bộ doanh nghiệp.

## 3. Docker IPAM: ai cấp IP, subnet và gateway?

**IPAM (IP Address Management)** là thành phần quản lý phân bổ địa chỉ của Docker network. Khi tạo một user-defined bridge mà không khai báo subnet, Docker Engine thường tự chọn một subnet từ **default address pools**. Khi khai báo `--subnet`, bạn yêu cầu IPAM dùng dải cụ thể.

```bash
# Docker Engine chọn một subnet phù hợp từ pool đang cấu hình:
docker network create --driver bridge ps008-auto

# Xem subnet/gateway thực tế do Engine cấp:
docker network inspect ps008-auto \
  --format '{{json .IPAM.Config}}'
```

**Không giả định Docker luôn dùng `172.17.0.0/16`.** Đây là địa chỉ thường gặp trên mạng `bridge` mặc định ở một số cài đặt Linux, trong khi user-defined networks có thể được cấp từ nhiều pool khác nhau theo cấu hình daemon và những mạng đã tồn tại.

### Mạng `bridge` mặc định và user-defined bridge

| Thuộc tính | Mạng tên `bridge` có sẵn | User-defined bridge |
| --- | --- | --- |
| Cách hình thành | Docker Engine tạo/duy trì | Người dùng/Compose tạo |
| Địa chỉ | Thường được cấu hình riêng bằng `bip`/`fixed-cidr` nếu cần | Docker chọn từ pool hoặc từ `--subnet`/Compose `ipam` |
| Phân giải tên container | Không có DNS service discovery tự động theo tên như user-defined bridge, trừ cơ chế legacy | **Có DNS tích hợp** cho tên/alias trong mạng |
| Tách biệt dịch vụ | Tất cả container không chỉ định mạng thường ở chung default bridge | Tách theo network/project/service |
| Trường hợp dùng | Tương thích mặc định/đơn giản | Thường tốt hơn cho ứng dụng nhiều container |

Một user-defined bridge có một phạm vi broadcast/routing riêng và Docker duy trì các endpoint kết nối. Hai container trên cùng network có thể nói chuyện bằng **service/container name** nếu DNS tích hợp hoạt động; chúng không cần biết IP tĩnh của nhau.

### `network inspect` khác `container inspect`

```bash
# Xem thông tin thiết kế/địa chỉ của network:
docker network inspect ps008-auto

# Xem những network/IP một container thật sự đang sử dụng:
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER
```

Trong network inspect, phần `IPAM.Config` thường chứa `Subnet` và `Gateway`. Trong container inspect, `NetworkSettings.Networks` chứa thông tin endpoint theo network, chẳng hạn `IPAddress`, `Gateway` và `MacAddress` nếu thích hợp.

Đừng kết luận container dùng địa chỉ `10.x.y.z` chỉ từ cấu hình subnet của network. Phải đọc **IP được cấp cho endpoint**, vì không phải mọi IP trong subnet đều đang được sử dụng.

## 4. Gateway và bảng định tuyến: đường đi của gói tin

Trên một bridge network Linux, gateway thường là **địa chỉ bridge interface phía daemon**, ví dụ `10.250.236.1`. Nếu container muốn gửi đến một host không nằm trên các mạng kết nối trực tiếp, route có thể chỉ định `via 10.250.236.1`.

Một bảng route minh họa bên trong container chỉ gắn một bridge:

```text
default via 10.250.236.1 dev eth0
10.250.236.0/24 dev eth0 proto kernel scope link src 10.250.236.130
```

Nhìn vào hai dòng:

- Đích trong `10.250.236.0/24` được gửi **trực tiếp qua interface eth0**.
- Đích không khớp tuyến cụ thể hơn có thể dùng **default route qua gateway**.

Đây là ví dụ; route thật phụ thuộc network driver, có bao nhiêu mạng gắn vào container, chế độ `internal`, cấu hình route và phiên bản Docker.

### Longest-prefix match

Khi một host/router có nhiều tuyến tới cùng đích, route có **network prefix cụ thể hơn** thường được ưu tiên, trước khi xét các tiêu chí tiếp theo như metric.

Ví dụ bảng route trên Linux host:

```text
10.8.0.0/16       dev br-docker
10.8.20.0/24      dev tun0
0.0.0.0/0         via 192.168.1.1 dev wlan0
```

Gói đến `10.8.20.15` khớp cả `/16` và `/24`, nên tuyến `/24` thường thắng vì cụ thể hơn. Gói đến `10.8.30.15` không khớp `/24` và có thể bị gửi vào bridge Docker `/16`, dù người dùng kỳ vọng VPN xử lý toàn dải `10.8.0.0/16`.

**Không tạo thật mạng `10.8.0.0/16` để thử xung đột với VPN công ty.** Ví dụ này chỉ minh họa việc một mạng Docker trùng vùng địa chỉ có thể làm một phần traffic bị định tuyến sai.

### Gateway Docker không phải cổng publish

Nếu một ứng dụng chạy cổng `8000` ở IP container `10.250.236.130`, lựa chọn:

```bash
docker run -p 127.0.0.1:18080:8000 IMAGE
```

cho phép host kết nối tới `127.0.0.1:18080` trong những điều kiện hỗ trợ, nhưng **không yêu cầu gateway của container là `127.0.0.1`**. `127.0.0.1` bên trong container là loopback **của container đó**, không phải loopback của host.

## 5. Nhận diện xung đột IP với LAN, VPN, VPC và Docker networks

Xung đột xuất hiện khi hai hệ thống dùng **các prefix chồng lấn** và các tuyến/địa chỉ liên quan không có quy tắc phân biệt phù hợp. Các nguồn thường gặp:

| Nguồn | Ví dụ minh họa | Hậu quả có thể thấy |
| --- | --- | --- |
| LAN văn phòng | `192.168.10.0/24` | Container không kết nối được NAS/database trên LAN |
| VPN công ty | `10.8.0.0/16` hoặc dải private khác | Một số API/VPC qua VPN bị timeout sau khi Docker tạo network |
| Cloud VPC | `10.20.0.0/16` | Truy cập dịch vụ ở VPC sai tuyến khi chạy runner/container |
| Docker network khác | `172.28.0.0/16` | Docker có thể từ chối tạo network mới vì pool đã dùng |
| Kubernetes Pod/Service CIDR | Tùy cluster | Xung đột route ở node chạy đồng thời Docker/kubelet |
| Docker Desktop VM/internal network | Tùy phiên bản/cấu hình | Conflict giữa lớp mạng VM, VPN và host, khó thấy trực tiếp từ OS host |

### Docker có tự phát hiện mọi xung đột không?

Docker Engine thường tránh chọn những subnet tự động mà nó thấy đã được sử dụng và kiểm tra **xung đột giữa các Docker address pools/networks mà nó quản lý**. Tuy nhiên, không thể giả định nó hiểu **toàn bộ** các route hiện tại và tương lai của VPN doanh nghiệp, mạng ở máy khác, mạng overlay, VPC và cấu hình split tunnel.

Tình huống:

1. Laptop tạo Docker network lúc **chưa kết nối VPN**.
2. Network sử dụng dải trùng với prefix của VPN.
3. Sau đó người dùng kết nối VPN; client VPN thêm route vào host.
4. Một số đích mạng công ty mất kết nối hoặc chỉ lỗi từ container.

Do đó, **thành công của lệnh `docker network create` không phải xác nhận rằng subnet không xung đột với toàn bộ hạ tầng**. Cần kiểm tra trước và có chính sách địa chỉ cho máy phát triển/CI.

### Xung đột trực tiếp, chồng lấn và route ưu tiên

| Tình huống | Có chồng lấn không? | Nhận xét |
| --- | --- | --- |
| Docker `10.250.236.0/24` và LAN `192.168.1.0/24` | Không | Chưa có xung đột về prefix giữa hai subnet này |
| Docker `10.8.0.0/16` và VPN `10.8.20.0/24` | **Có** | VPN `/24` có thể được chọn cho đích trong `/24`, phần khác có thể đi Docker |
| Docker `172.28.0.0/16` và Docker `172.28.128.0/17` | **Có** | Docker có thể báo pool overlap khi tạo |
| Docker `10.30.1.0/24` và VPN `10.30.2.0/24` | Không | Cần kiểm tra cả các route tổng quát bao trùm, không chỉ hai `/24` |
| Hai service **cùng IP** trong cùng một bridge network | Trùng endpoint | Không phải lỗi CIDR; Docker IPAM cần cấp IP duy nhất cho endpoint |

Lưu ý “không overlap” mới chỉ giải quyết xung đột địa chỉ. Gói tin vẫn có thể lỗi vì firewall, NAT, DNS, TLS, routing policy hoặc server không lắng nghe cổng.

## 6. Kiểm tra trước khi chọn subnet: chỉ đọc, không thay đổi hệ thống

Đây là bước nên thực hiện **trước** khi thử `docker network create --subnet`, cấu hình Compose IPAM hoặc thay `daemon.json`.

### 6.1. Liệt kê mạng Docker

```bash
docker context show
docker network ls
docker network inspect bridge
```

Với một network cụ thể:

```bash
docker network inspect NETWORK_NAME \
  --format '{{json .IPAM.Config}}'
```

Khi tổ chức có nhiều Docker networks, cần kiểm kê cả subnet do Compose/stack khác tạo, không chỉ mạng tên `bridge`. Nếu daemon nằm trên server khác, thông tin từ `docker network ls`/`inspect` thuộc **daemon đó**, không phải tất cả Docker Engine trong tổ chức.

### 6.2. Kiểm tra địa chỉ và route của host

Trên **Linux host**:

```bash
ip -4 address show
ip -4 route show
ip -4 rule show
```

Trên **Windows PowerShell**:

```powershell
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
```

Trên **macOS**:

```bash
ifconfig
netstat -rn -f inet
```

Các câu lệnh này **chỉ đọc thông tin**, không thêm route hoặc đổi IP. Nếu dùng Docker Desktop, route của Windows/macOS **không hoàn toàn giống** route bên trong Linux VM của Docker Desktop. Khi VPN đi qua Desktop backend, cần kiểm tra thêm cài đặt mạng Docker Desktop và log/network diagnostics phù hợp.

### 6.3. Hỏi người quản trị về các mạng có thể xuất hiện sau này

Không chỉ nhìn route hiện có. Một mạng VPN **đang ngắt kết nối**, VPC chỉ được truy cập khi deploy hoặc dải mạng của chi nhánh khác vẫn có thể xung đột về sau. Với môi trường doanh nghiệp, hãy có danh sách mạng dành riêng cho Docker ở developer host, build runner và runtime node thay vì mỗi người chọn một dải private ngẫu nhiên.

### 6.4. Đọc cấu hình mà không thay đổi daemon

```bash
docker info
docker network inspect bridge --format '{{json .IPAM.Config}}'
```

Nếu có quyền xem cấu hình daemon phù hợp, tìm `default-address-pools` hoặc cấu hình bridge riêng. **Không mặc định sửa trực tiếp `/etc/docker/daemon.json` trên Docker Desktop hoặc server chia sẻ** chỉ để thử nghiệm: restart daemon có thể làm gián đoạn workloads và mạng.

## 7. Lab 1 — Tạo bridge tự cấp subnet, quan sát gateway và DNS

Đây là bài thực hành **an toàn hơn việc ấn định dải IP ngay từ đầu** vì Docker Engine được yêu cầu tự chọn từ pool hiện có. Tuy vậy, nếu mạng công ty có route đặc biệt, người vận hành vẫn phải kiểm tra kết quả `network inspect` trước khi dùng cho dữ liệu nhạy cảm.

### Bước 1. Tạo mạng riêng

```bash
# Kiểm tra tên ps008-auto chưa thuộc network có giá trị của người khác.
docker network ls
docker network create --driver bridge ps008-auto

docker network inspect ps008-auto \
  --format '{{json .IPAM.Config}}'
```

Kết quả có thể có cấu trúc:

```json
[
  {
    "Subnet": "<subnet-do-Docker-cap>",
    "Gateway": "<gateway-do-Docker-chon>"
  }
]
```

Các chuỗi trong dấu `<...>` là ký hiệu mô tả, **không phải IP thật để sao chép**. Giá trị thực tế phụ thuộc daemon và pool đang dùng.

### Bước 2. Chạy web server trong mạng

```bash
docker run -d \
  --name ps008-web \
  --network ps008-auto \
  python:3.13-alpine sh -c \
  'mkdir -p /site && printf "hello-from-docker-network\n" > /site/index.html && exec python -m http.server 8000 --bind 0.0.0.0 --directory /site'
```

Web server chỉ lắng nghe **trong container** ở cổng 8000. Lab này **chưa publish port ra host**; container khác trong cùng user-defined bridge vẫn có thể truy cập qua tên `ps008-web`.

### Bước 3. Đọc IP và gateway của endpoint

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' ps008-web
docker network inspect ps008-auto --format '{{json .Containers}}'
docker exec ps008-web sh -c 'ip -4 addr show; ip -4 route'
```

Trên các image Alpine, công cụ `ip` tối giản có thể có tính năng hạn chế. Nếu image thực tế không có `ip`, dùng `docker inspect` hoặc một diagnostic container được phép cài `iproute2`; **không cần sửa host network** để quan sát.

Tìm IP mà Docker tự cấp, gateway và route trực tiếp đến subnet. Đừng coi IP đó là một hằng số dùng cho các lần triển khai khác.

### Bước 4. Truy cập qua tên dịch vụ

```bash
docker run --rm \
  --network ps008-auto \
  alpine:3.23 \
  wget -qO- http://ps008-web:8000/
```

Kết quả kỳ vọng:

```text
hello-from-docker-network
```

User-defined bridge có cơ chế phân giải tên/alias giữa các container trong mạng. Không cần hardcode `IPAddress` của `ps008-web`. Trong một hệ thống nhiều service, **tên dịch vụ** bền hơn IP container vì IP có thể thay đổi sau recreate.

### Bước 5. Dọn đúng network của lab

```bash
docker rm -f ps008-web
docker network rm ps008-auto
```

Chỉ chạy khi các đối tượng đó do bạn tạo và không chứa workload cần giữ. Không dùng `docker network prune` hoặc thay daemon config như một bước dọn lab.

## 8. Lab 2 — Tạo subnet/gateway cụ thể và vùng cấp phát IP động

Lab này dùng **dải ví dụ `10.250.236.0/24`**, không phải dải mặc định đảm bảo được cấp phát trên mọi môi trường. **Không chạy nguyên lệnh nếu subnet này đang được Docker, LAN, VPN, cloud hoặc route nội bộ sử dụng.** Thay toàn bộ địa chỉ trong lệnh, giải thích và bước kiểm tra bằng subnet được tổ chức cấp riêng cho lab.

### Bước 1. Kiểm tra điều kiện tiên quyết

Trước khi tạo mạng:

```bash
docker network ls
ip -4 route show
```

Lệnh `ip -4 route` chỉ dành cho Linux host; dùng lệnh tương đương ở mục 6 nếu đang ở Windows/macOS. Xác minh **không có route hay prefix được quản lý** chồng lấn `10.250.236.0/24`, kể cả VPN có thể kết nối sau đó.

### Bước 2. Tạo user-defined bridge

```bash
docker network create \
  --driver bridge \
  --subnet 10.250.236.0/24 \
  --gateway 10.250.236.1 \
  --ip-range 10.250.236.128/25 \
  ps008-static

docker network inspect ps008-static \
  --format '{{json .IPAM.Config}}'
```

Trong cấu hình:

- `--subnet` thiết lập mạng `10.250.236.0/24`.
- `--gateway` chỉ rõ gateway `10.250.236.1` thuộc subnet.
- `--ip-range` yêu cầu IPAM tự cấp động từ vùng con `10.250.236.128/25`, thay vì dùng toàn bộ dải khi có endpoint mới.

Nếu Docker báo `Pool overlaps with other one on this address space`, **dừng lab tại đây** và chọn subnet được xác minh chưa trùng; không xóa network khác hoặc vô hiệu hóa firewall/daemon security để ép tạo.

### Bước 3. Dùng IP tĩnh có chủ đích

```bash
docker run -d \
  --name ps008-static-node \
  --network ps008-static \
  --ip 10.250.236.10 \
  alpine:3.23 sleep 3600

docker inspect --format '{{json .NetworkSettings.Networks}}' ps008-static-node
docker exec ps008-static-node sh -c 'ip -4 addr show eth0; ip -4 route'
```

`10.250.236.10` thuộc subnet `/24` nhưng nằm **ngoài vùng cấp phát động `.128/25`**; đây là lựa chọn minh họa để tránh tranh chấp với những IP được IPAM cấp tự động. Vẫn phải bảo đảm IP tĩnh không phải gateway, không thuộc địa chỉ dành riêng và chưa được endpoint khác sử dụng.

### Bước 4. Tạo endpoint IP động

```bash
docker run --rm \
  --network ps008-static \
  alpine:3.23 \
  sh -c 'ip -4 addr show eth0; ip -4 route'
```

IP động được kỳ vọng nằm trong dải đã cấu hình, tùy những địa chỉ mà driver giữ lại và pool còn trống. Không nên dựa vào thứ tự cấp phát như `.128`, `.129` hay “IP đầu tiên luôn là `.2`” để thiết kế ứng dụng.

### Bước 5. Dọn lab

```bash
docker rm -f ps008-static-node
docker network rm ps008-static
```

**Không xóa network khi vẫn có container khác kết nối.** Docker có thể từ chối xóa network đang có endpoint; khi đó xem `docker network inspect ...` để xác định đúng endpoint, không dọn bừa.

## 9. Lab 3 — Docker Compose IPAM, gateway và IP tĩnh

Compose tự tạo một network riêng cho project theo mặc định. Khi cần biết trước subnet/gateway hoặc phục vụ tích hợp mạng doanh nghiệp, có thể khai báo `networks.*.ipam.config`. Tuy nhiên, **định nghĩa IP tĩnh không cần thiết cho phần lớn giao tiếp giữa các service Compose** vì có DNS theo tên service.

### Bước 1. Tạo `compose.yaml`

Ví dụ dùng **dải riêng `10.251.91.0/24`**, khác Lab 2 để tránh tranh chấp giữa hai bài. Dải này cũng **chỉ là minh họa**; phải kiểm tra route và IPAM trước khi chạy.

```yaml
name: ps008-compose

services:
  web:
    image: python:3.13-alpine
    command:
      - sh
      - -ec
      - |
        mkdir -p /site
        printf 'hello-from-compose\n' > /site/index.html
        exec python -m http.server 8000 --bind 0.0.0.0 --directory /site
    networks:
      appnet:
        ipv4_address: 10.251.91.10

  client:
    image: alpine:3.23
    command: ["sleep", "3600"]
    networks:
      - appnet

networks:
  appnet:
    driver: bridge
    ipam:
      config:
        - subnet: 10.251.91.0/24
          gateway: 10.251.91.1
```

Các ý quan trọng:

- `web` yêu cầu IP `10.251.91.10` hợp lệ bên trong subnet `10.251.91.0/24`.
- `client` để IPAM tự cấp địa chỉ.
- `gateway` cho biết địa chỉ bridge trong mạng này.
- `name: ps008-compose` đặt tên Compose project cho lab; network thực tế có thể có tên dạng `ps008-compose_appnet`.
- Không publish cổng ra host: client vẫn giao tiếp được với web qua mạng Compose.

### Bước 2. Chạy và quan sát

```bash
docker compose config
docker compose up -d
docker compose ps

docker compose exec client wget -qO- http://web:8000/
```

Kỳ vọng trả `hello-from-compose`. Nếu gọi quá sớm khi `web` chưa sẵn sàng, hãy kiểm tra `docker compose logs web` rồi thử lại. DNS theo tên service **không cần IP tĩnh**, và `depends_on` không phải phép kiểm readiness.

### Bước 3. Đọc IP thực tế

```bash
docker network ls
docker network inspect ps008-compose_appnet \
  --format '{{json .IPAM.Config}}'

docker compose ps -q web
docker compose ps -q client
```

Lấy ID thực tế rồi kiểm tra:

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER_ID
```

Kỳ vọng web có IP `10.251.91.10`, client có IP khác trong subnet. Nếu project name bị override bằng `-p` hoặc biến môi trường, tên network thực tế có thể khác; hãy lấy **tên từ `docker network ls` hoặc `docker compose config`** thay vì dựa vào tiền tố mặc định.

### Bước 4. Dọn

```bash
docker compose down
```

Bài lab không tạo volume bền vững. Với dự án khác có database, **đừng tự thêm `-v` vào `down`** chỉ để xóa network, vì `down -v` còn có thể xóa dữ liệu volume.

### IP tĩnh có luôn là lựa chọn tốt?

Không. Khi recreate service, scale nhiều replica hoặc thay đổi mạng, địa chỉ tĩnh có thể gây trùng IP, khó tái sử dụng cấu hình và chặn việc scale. Hầu hết ứng dụng nên dùng **DNS service name** như `web`, `db` hoặc alias trong mạng, thay vì lưu IP container vào mã nguồn. IP tĩnh chỉ nên dùng khi có tích hợp/phân vùng địa chỉ thực sự cần và được quản lý bởi quy trình IPAM rõ ràng.

## 10. Default address pools và cấu hình Docker daemon

Nếu Docker Engine thường chọn dải đụng với VPN/LAN, giải pháp có hệ thống là **quy hoạch và cấu hình default address pools** cho những network mới. Việc sửa network riêng lẻ trong Compose có thể phù hợp cho một project, nhưng trên nhiều máy phát triển/CI nên có chính sách chung.

### `default-address-pools` là gì?

Đây là cấu hình cho Docker daemon, dùng khi Docker cần **tự động chọn subnet** cho những network được tạo mà không có subnet cụ thể. Ví dụ minh họa `daemon.json`:

```json
{
  "default-address-pools": [
    {
      "base": "10.252.0.0/16",
      "size": 24
    }
  ]
}
```

Ý nghĩa:

- `base: 10.252.0.0/16` là **vùng tổng** dành cho network tự cấp.
- `size: 24` là **độ dài prefix subnet được cấp ra**, không phải “số lượng IP” hoặc “số network”.
- Về mặt chia CIDR, dải `/16` có thể tạo **256 subnet `/24`** (trước khi trừ những dải được dùng/không khả dụng).

**Đây không phải dải được bảo đảm trống.** `10.252.0.0/16` có thể đã thuộc VPC hoặc VPN của một tổ chức. Chỉ sử dụng dải thật sự được quy hoạch; mọi địa chỉ ví dụ phải được thay trước khi áp dụng.

### Cấu hình này ảnh hưởng gì?

| Cấu hình | Phạm vi tác động |
| --- | --- |
| `default-address-pools` | Pool tự động để cấp subnet cho **network mới** không chỉ định dải riêng |
| `--subnet` khi `docker network create` | Subnet của **network cụ thể**, không cần chọn từ pool mặc định |
| `networks.*.ipam.config[].subnet` trong Compose | Subnet của **network Compose cụ thể** |
| `bip`/`fixed-cidr` | Cấu hình địa chỉ/ranh giới cấp phát của **default bridge** (đối với Docker Engine Linux) |
| DNS hoặc `-p HOST:CONTAINER` | Không thay thế việc cấp subnet cho Docker network |

**Quan trọng:** thay `default-address-pools` **không tự đánh số lại tất cả network đang tồn tại**. Network cũ có thể tiếp tục giữ subnet đã được cấp. Với default `bridge`, còn có cấu hình riêng như `bip`; không dùng `default-address-pools` thay cho mọi cấu hình mạng của daemon.

### Cảnh báo khi sửa `daemon.json`

Trên Linux Engine, cấu hình daemon thường ở `/etc/docker/daemon.json`; trên Docker Desktop, cấu hình daemon nằm trong môi trường Desktop/VM và có giao diện quản trị riêng. **Không tự ghi đè file cấu hình production hoặc restart Docker daemon từ ví dụ trong bài.**

Nếu người quản trị quyết định thay pool, quy trình nên là:

1. Kiểm kê Docker networks, route LAN/VPN/VPC, network của CI/node và danh sách các prefix cần tránh.
2. Chọn một pool không chồng lấn được phê duyệt; tính `base` và `size` phù hợp sức chứa.
3. Sao lưu và **hợp nhất** cấu hình với các key `daemon.json` đang có, không thay toàn bộ file.
4. Kiểm tra JSON/cấu hình và kế hoạch khôi phục, xem ảnh hưởng tới các container/network đang hoạt động.
5. Thực hiện thay đổi/restart bằng quy trình bảo trì được phép.
6. Tạo **network thử nghiệm mới**, kiểm tra `IPAM.Config` và kết nối thực, không suy đoán từ file config.
7. Xử lý các **network cũ bị overlap** theo kế hoạch recreate có kiểm soát, vì thay pool không di chuyển chúng tự động.

Không dùng `docker network prune` để “giải quyết nhanh” trên daemon chia sẻ: lệnh có thể xóa network không dùng tại thời điểm đó nhưng thuộc project cần tái khởi động sau này.

## 11. Docker Desktop: mạng trong VM khác mạng của Windows/macOS

Docker Desktop cho Linux containers chạy trong backend ảo hóa, có các thành phần mạng, DNS và NAT riêng. Vì vậy:

- `docker network inspect` phản ánh **network do daemon Linux/VM quản lý**.
- `ip route` của Linux host vật lý và `Get-NetRoute` của Windows/macOS chỉ phản ánh **một lớp** mạng; không phải luôn trùng với routing bên trong Docker Desktop.
- Container thường truy cập dịch vụ bên ngoài qua NAT/forwarding do Desktop cung cấp; không phải lúc nào bạn cũng truy cập được trực tiếp IP container từ host như trên Linux Engine native.
- Docker Desktop có thể có **subnet riêng cho dịch vụ nội bộ** (ví dụ mạng backend/host communication) bên cạnh subnet của user-defined Docker bridge.
- VPN client, split tunneling và chính sách doanh nghiệp có thể can thiệp vào route/DNS của backend.

### Đừng “sửa subnet” khi thật ra lỗi nằm ở DNS

Nếu `curl http://api.internal` lỗi, cần biết:

1. Tên `api.internal` phân giải thành IP gì **trên host và trong container**?
2. IP đích có nằm trong Docker subnet hoặc route VPN không?
3. Nếu thay tên bằng IP thật, kết nối còn lỗi không (không tắt kiểm tra TLS bừa bãi)?
4. DNS có bị split-horizon qua VPN không?

Đổi subnet có thể giải quyết **route conflict**, nhưng không tự sửa DNS server, proxy, CA trust hoặc chính sách VPN. Cũng không nên bật `--network host`/`--privileged` như giải pháp mặc định chỉ vì không truy cập được mạng nội bộ.

## 12. Cấu hình mạng khi một container có nhiều network

Một container có thể tham gia nhiều bridge networks, ví dụ frontend và backend. Khi đó nó có **một endpoint/IP trên từng network**; hệ thống phải quyết định route nào dùng để ra ngoài.

```mermaid
flowchart LR
    FRONT["frontend: 10.251.10.0/24"] --> APP["app container<br/>2 interfaces"]
    APP --> BACK["backend: 10.251.20.0/24"]
    APP --> DEF["Default route qua gateway được chọn"]
    BACK --> DB["db trong backend"]
```

Với thiết lập đa mạng:

- Không giả định container chỉ có `eth0` hoặc chỉ một `Gateway`.
- Đọc `docker inspect .NetworkSettings.Networks` để xem endpoint của từng network.
- Xem `ip route` **bên trong container** để biết default gateway hiện hành.
- Nếu cần kiểm soát ưu tiên gateway, dùng tùy chọn được Docker Engine/Compose version hỗ trợ (ví dụ gateway priority) thay vì dựa vào thứ tự attach mơ hồ.
- Khi hai network có subnet chồng lấn, việc định tuyến càng khó đoán; nên giải quyết thiết kế IPAM trước.

Đặc biệt, một service có quyền truy cập cả frontend và backend cần tuân thủ nguyên tắc phân tách mạng, firewall và authentication. **Nằm trên cùng subnet không đồng nghĩa được phép truy cập mọi cổng hoặc dữ liệu**.

## 13. Vì sao `localhost` và tên service thường là lựa chọn tốt hơn IP container?

Trong Docker Compose user-defined bridge:

```text
web  --->  http://api:3000
api  --->  postgres://db:5432
```

`api` và `db` là tên service/alias được DNS của mạng Docker phân giải theo endpoint hiện tại. Nếu recreate container, IP có thể đổi nhưng tên service vẫn có thể được dùng.

**Ngược lại, `localhost` trong một container là chính container đó.** Nếu container `web` gọi `http://localhost:3000`, nó **không** tự gọi container `api` đang chạy trên cùng host. Nó gọi cổng 3000 trong network namespace của `web`.

| Tình huống | Nên dùng |
| --- | --- |
| Container web → container api trên cùng Compose network | `http://api:3000` |
| Máy phát triển → cổng đã publish lên loopback | `http://127.0.0.1:18080` |
| Container → dịch vụ chạy trên Docker host Desktop | `host.docker.internal` khi nền tảng hỗ trợ và đã cấu hình đúng |
| Service có endpoint ổn định do tổ chức quản lý | DNS nội bộ được cấu hình, không hardcode IP container |
| Routing IP tĩnh bắt buộc theo hệ thống tích hợp | CIDR/IPAM, quyền và cơ chế quản lý IP rõ ràng |

`host.docker.internal` không phải một tên DNS phổ quát có sẵn trên mọi Docker Engine Linux. Khi cần từ container truy cập host, hãy dùng cơ chế chính thức tương ứng với nền tảng, thay vì giả định một IP gateway cụ thể luôn là host.

## 14. Những lỗi mạng phổ biến và hướng khắc phục

| Triệu chứng | Nguyên nhân cần kiểm tra | Bước tiếp theo |
| --- | --- | --- |
| `Pool overlaps with other one on this address space` khi tạo network | Subnet mới chồng lấn một Docker pool/network hiện có | Xem `docker network inspect`, chọn dải khác được phê duyệt |
| `invalid subnet` hoặc `invalid gateway` | CIDR sai, gateway không thuộc subnet hoặc giá trị không hợp lệ | Tính lại network/prefix/gateway |
| `address already in use` khi gán `--ip` | IP tĩnh đã có endpoint khác hoặc không sẵn dùng | Xác minh allocation và chọn IP riêng |
| `no available IPv4 addresses on this network` | Pool quá nhỏ/đã hết địa chỉ phù hợp | Kiểm kê endpoint, mở rộng/quy hoạch lại network |
| Docker vừa tạo network thì VPN nội bộ mất kết nối | Dải Docker overlap VPN/LAN hoặc route tranh chấp | So sánh host routes, VPN prefixes, IPAM Docker; chuyển Docker subnet theo kế hoạch |
| Chỉ một số IP trong VPC không truy cập được | Route có prefix cụ thể hơn hoặc tổng quát overlap | Dùng route lookup cho IP đích, đối chiếu các subnet |
| Container có IP nhưng không gọi được service bằng tên | DNS/network khác nhau, alias hoặc service chưa sẵn sàng | `docker inspect`, `docker compose ps`, kiểm tra DNS/port |
| Truy cập bằng IP được nhưng hostname thất bại | DNS resolver/split DNS sai | Kiểm tra `/etc/resolv.conf`, resolver và VPN DNS |
| Gọi `localhost` từ container không tới host/API khác | Loopback thuộc network namespace hiện tại | Dùng service name, published port hoặc host access phù hợp |
| Host không truy cập trực tiếp IP container trên Docker Desktop | Mạng bridge nằm trong Linux VM/backend | Dùng `-p`/Compose `ports` thay vì route trực tiếp theo IP container |
| Container đi Internet không được dù subnet không overlap | NAT, firewall, IP forwarding, proxy, DNS hoặc chính sách outbound | Kiểm tra từng tầng, không chỉ gateway |
| Compose recreate xong IP container đổi | IPAM cấp lại địa chỉ, network bị recreate | Dùng service DNS thay vì hardcode IP |
| Đổi `default-address-pools` nhưng network cũ không đổi | Cấu hình chỉ ảnh hưởng các lần cấp subnet mới | Recreate network theo kế hoạch, giữ dữ liệu và dịch vụ |
| Container trên nhiều network chọn gateway không mong đợi | Nhiều default routes, ưu tiên gateway/config | Đọc route trong container, điều chỉnh gateway priority nếu được hỗ trợ |
| Container có thể kết nối host nhưng bên ngoài không kết nối vào | Chưa publish port, bind address/firewall không phù hợp | Kiểm tra `ports`, service listen address, firewall và exposure |

### Phân biệt timeout, từ chối kết nối và lỗi DNS

- **DNS resolution failed:** chưa lấy được IP từ hostname; kiểm tra resolver trước.
- **Connection refused:** IP thường đã đến nơi có thể phản hồi nhưng cổng không có listener hoặc có quy tắc chủ động từ chối.
- **Connection timeout:** có thể do route sai, firewall drop, VPN, đích không phản hồi hoặc service không đến được.
- **TLS/certificate error:** kết nối TCP có thể đã thành công; vấn đề nằm ở xác thực/đường truyền TLS, không nhất thiết subnet.

Một triệu chứng có nhiều nguyên nhân. **Không xóa network hoặc đổi gateway khi chưa đối chiếu route thực tế và log.**

## 15. Quy trình điều tra xung đột subnet theo hướng ít rủi ro

Giả sử ứng dụng trong container không gọi được dịch vụ công ty tại `10.8.30.15` sau khi kết nối VPN:

### Bước 1. Ghi nhận hiện trạng

```bash
docker context show
docker network ls
docker ps -a
```

Xác định daemon, image/service, thời điểm kết nối VPN và container/network nào vừa tạo. Đừng vội restart Docker daemon hoặc VPN trên máy dùng chung.

### Bước 2. Kiểm kê IPAM của network container

```bash
docker network inspect NETWORK_NAME \
  --format '{{json .IPAM.Config}}'
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER
```

Nếu network Docker sử dụng `10.8.0.0/16`, đích `10.8.30.15` nằm trong subnet đó. Đây là **dấu hiệu mạnh cần điều tra routing overlap**, nhưng vẫn phải xem tuyến thật trước khi kết luận.

### Bước 3. So sánh route của host và container

Trên Linux host:

```bash
ip -4 route show
ip -4 route get 10.8.30.15
```

Trong container có công cụ `iproute2`:

```bash
ip -4 route show
ip -4 route get 10.8.30.15
```

Lệnh ở trong container được chạy **tại terminal của container hoặc qua `docker exec`**, không mặc định chạy trên host. Trên Windows/macOS, dùng công cụ route tương ứng và xét thêm mạng VM của Docker Desktop. `route get`/`ip route get` là cách đọc tuyến dự kiến, không tự gửi packet ICMP hoặc thay route.

### Bước 4. Kiểm tra lớp DNS và dịch vụ

Nếu đích là hostname, xác định hostname phân giải thành IP gì ở host/container rồi đối chiếu với prefix. Với Docker user-defined bridge, `/etc/resolv.conf` có thể trỏ tới DNS tích hợp của Docker; truy vấn bên ngoài còn phụ thuộc forwarders/VPN DNS.

Kiểm tra server **đang lắng nghe đúng IP và port**, firewall có cho phép, và VPN có policy chặn traffic container/VM không. Chỉ ping thành công hoặc thất bại không đủ để kết luận HTTP/TCP hoạt động.

### Bước 5. Lập kế hoạch sửa

Nếu xác định CIDR Docker overlap với mạng cần truy cập:

1. Chọn dải Docker mới **không chồng lấn toàn bộ mạng liên quan** với nhóm mạng/VPN.
2. Kiểm tra service có dùng IP tĩnh hay cấu hình route phụ thuộc subnet cũ không.
3. Lên kế hoạch recreate network/container theo Docker CLI/Compose, backup dữ liệu nếu liên quan.
4. Kiểm thử giao tiếp service-to-service, Internet và các đích VPN/VPC từ chính container.
5. Nếu lỗi lặp lại trên nhiều host, cân nhắc `default-address-pools` và IPAM policy thống nhất.

**Không sửa route của host hoặc tháo VPN để “che” xung đột như giải pháp lâu dài**, trừ khi nhóm mạng đã đánh giá kỹ tác động. Cũng không dùng `--network host` hoặc `--privileged` như cách bỏ qua thiết kế network.

## 16. Bảo mật và vận hành: subnet không phải ranh giới tin cậy duy nhất

Địa chỉ mạng quyết định hướng định tuyến, nhưng không tự cung cấp authentication/authorization:

- **Tách mạng theo nhu cầu giao tiếp:** web không cần gắn vào mọi network của database. User-defined bridge và Compose networks hỗ trợ tách các nhóm service.
- **Giới hạn cổng publish:** trong lab ưu tiên `-p 127.0.0.1:18080:8000` thay vì mở mọi interface với `-p 18080:8000` nếu không cần public access. Kiểm tra phiên bản Docker/host firewall và khả năng truy cập thực tế.
- **Dùng tên dịch vụ, không dựa IP động:** giảm lỗi sau recreate/scale và tránh cấu hình nhạy với pool.
- **Quản lý network changes:** thay subnet/gateway có thể gián đoạn kết nối; cần review, kế hoạch rollback và quan sát liên tục.
- **Không tùy tiện dùng macvlan/ipvlan:** các driver này đưa endpoint gần mạng vật lý hơn và có yêu cầu IPAM, parent interface, switch/VLAN/router; không giải quyết xung đột chỉ bằng đổi driver.
- **Kiểm tra host firewall/NAT:** Docker có thể thiết lập luật forwarding/NAT trên Linux; đừng sửa tay bridge hoặc iptables/nftables do Docker quản lý nếu không có quy trình phối hợp.
- **Không dùng subnet private làm lớp bảo vệ duy nhất:** secret, TLS, phân quyền service và firewall policy vẫn cần thiết.

### Khi nào cần xem IPv6?

Docker có thể vận hành IPv6 khi daemon/network được cấu hình thích hợp; prefix như `fd00::/8` thuộc nhóm ULA cho địa chỉ nội bộ. Một mạng IPv6 thường được thiết kế với `/64` theo các quy tắc IPv6 phù hợp, nhưng yêu cầu cụ thể tùy kiến trúc và driver.

Không tự gán một dải IPv6 ngẫu nhiên rồi giả định hết xung đột: vẫn cần quản lý prefix, route, DNS AAAA và chính sách firewall/forwarding. Các bài lab IPv4 ở trên **không chứng minh** hệ thống IPv6 đã hoạt động.

## 17. Checklist thiết kế địa chỉ cho Docker Engine và Compose

- **Có inventory mạng hiện tại không?** Bao gồm Docker network, host route, VPN, VPC, Kubernetes và subnet có thể xuất hiện sau này.
- **Dải mới có thuộc RFC 1918 và thật sự được cấp riêng không?** Private chỉ nói về định tuyến công khai, không nói về tính duy nhất nội bộ.
- **Subnet mask có hợp lý?** Một `/24` có 256 địa chỉ tổng, nhưng sức chứa endpoint thực tế ít hơn.
- **Gateway thuộc subnet chưa?** Tránh trùng với IP tĩnh hoặc địa chỉ dành riêng.
- **Có cần `ip_range` không?** Dùng để tách vùng cấp phát động khỏi vùng cấp tĩnh khi có lý do rõ ràng.
- **Có thực sự cần IP tĩnh không?** Ưu tiên DNS service names trong Compose.
- **Mạng mới có bị Docker pool khác chồng lấn không?** `docker network inspect` và network create validation.
- **Host có route cụ thể hơn tới LAN/VPN không?** Xem longest-prefix match; xét cả VPN đang ngắt.
- **Có dùng Docker Desktop/remote daemon không?** Kiểm tra đúng nơi giữ mạng/route.
- **Có nhiều network trên một container không?** Kiểm tra default gateway và route ưu tiên.
- **Traffic ra ngoài cần NAT/proxy/firewall gì?** Đừng chỉ kiểm tra “container đã có IP”.
- **Có publish port đúng interface không?** Phân biệt `127.0.0.1` với `0.0.0.0` ở host/container.
- **Có policy phát hành network và rollback không?** Không sửa daemon pool trên server đang chạy nếu chưa có kế hoạch.
- **Có kế hoạch test thật sau thay đổi không?** DNS, service-to-service, VPN/VPC, external HTTPS và healthcheck.

## 18. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** `10.250.236.130/24` thuộc subnet nào? `/24` có bao nhiêu địa chỉ IPv4 về mặt toán học?

**Câu 2.** Phân biệt `--subnet`, `--ip-range` và `--gateway` trong `docker network create`.

**Câu 3.** Docker tự cấp IP `10.250.236.130`, gateway `10.250.236.1`. Ứng dụng container gọi địa chỉ `10.250.236.140` cùng subnet thì có nhất thiết đi qua default gateway không?

**Câu 4.** Docker network `10.8.0.0/16` có chồng lấn VPN `10.8.20.0/24` không? Vì sao một số IP vẫn truy cập được trong khi IP khác bị lỗi?

**Câu 5.** Lệnh `docker network create` thành công có đảm bảo subnet không trùng tất cả mạng VPN/VPC của tổ chức không?

**Câu 6.** Vì sao cấu hình `default-address-pools` với `base=10.252.0.0/16` và `size=24` không có nghĩa Docker cấp 24 địa chỉ?

**Câu 7.** Thay `default-address-pools` có làm các Docker network cũ tự nhận subnet mới không?

**Câu 8.** Trong Compose, tại sao `web` có thể gọi `http://api:3000` dù không biết địa chỉ IP hiện tại của container `api`?

**Câu 9.** Một container gọi `localhost:5432` nhưng database chạy trong container khác. Sai lầm ở đâu?

**Câu 10.** Vì sao máy Windows chạy Docker Desktop có thể gọi container qua published port nhưng không truy cập trực tiếp địa chỉ bridge IP của container?

**Câu 11.** Hãy mô tả ít nhất năm phép kiểm tra trước khi gắn một subnet tĩnh vào Compose project trên laptop có VPN công ty.

**Câu 12.** Nếu một container có hai endpoint ở hai bridge networks, vì sao không nên suy ra default gateway chỉ từ `.NetworkSettings.Networks` của network đầu tiên?

**Câu 13.** Vì sao mạng container có IP và DNS đúng vẫn có thể không truy cập Internet?

**Câu 14.** Lệnh `docker run -p 127.0.0.1:18080:8000` khác gì với IP gateway hoặc IP tĩnh container?

**Câu 15.** Một user đề nghị dùng `--network host` hoặc `--privileged` để chữa lỗi VPN overlap. Bạn sẽ đề xuất quy trình an toàn nào?

**Câu 16.** Khi nào dùng `ip_range` để tách IP động khỏi IP tĩnh và cần kiểm tra những điều kiện nào?

### Gợi ý đáp án

1. Thuộc `10.250.236.0/24`, có **256 địa chỉ tổng**; IP dùng được thực tế còn phụ thuộc gateway/địa chỉ dành riêng.
2. `subnet` định nghĩa toàn bộ mạng, `ip_range` giới hạn cấp phát động, `gateway` là next hop/địa chỉ bridge tương ứng.
3. Không. Giao tiếp tới IP cùng subnet thường dùng **route trực tiếp**, không đi qua default gateway.
4. Có; `/24` nằm trong `/16`. Route dài prefix hơn thường được ưu tiên cho `/24`, các IP còn lại có thể đi sai bridge.
5. Không. Docker chỉ có thông tin về những mạng/route mà daemon nhận biết, không chắc biết các VPN tương lai hoặc hạ tầng ở nơi khác.
6. `size=24` là **prefix length** của subnet mới; `/16` chia thành **256 subnet /24** về mặt lý thuyết.
7. Không. Cấu hình pool tác động khi cấp subnet cho network mới; network cũ cần xử lý riêng theo kế hoạch.
8. User-defined bridge/Compose cung cấp **DNS theo tên service**, không cần hardcode IP endpoint.
9. `localhost` trong container trỏ về chính network namespace của container, không trỏ đến database container khác. Dùng DNS service name.
10. Bridge của Linux containers nằm trong VM/backend Docker Desktop; cần NAT/port publishing phù hợp để truy cập từ Windows host.
11. Kiểm kê IPAM Docker, host/VPN routes, VPC prefixes, kiểm tra overlap, quy hoạch gateway/size, đọc Compose config và kiểm thử endpoint sau tạo.
12. Mỗi network có gateway/IP riêng; route mặc định thực tế phụ thuộc ưu tiên/driver/cấu hình và phải xem bảng route trong container.
13. NAT, forwarding, firewall, proxy, route upstream hoặc policy có thể chặn traffic; IP/DNS chỉ giải quyết một phần.
14. `-p` publish cổng lên loopback host; gateway là next hop trong Docker bridge; IP container là địa chỉ endpoint trong subnet.
15. Đọc `docker network inspect`, host/container route, xác định CIDR overlap, chọn subnet không trùng được phê duyệt và recreate có kiểm soát.
16. Khi có yêu cầu cấp IP tĩnh và động khác vùng hoặc quy hoạch IPAM; mọi IP phải thuộc subnet, tránh gateway, reserved addresses và địa chỉ đã dùng.

## Tài liệu tham khảo chính thức

- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): network drivers, tự cấp subnet và cấu hình `default-address-pools`.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge, gateway, DNS và cấu hình default `bridge`.
- [Docker Docs — docker network create](https://docs.docker.com/reference/cli/docker/network/create/): `--subnet`, `--gateway`, `--ip-range` và quản lý overlap.
- [Docker Docs — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/): đọc IPAM, endpoints và network metadata.
- [Docker Docs — Compose network reference](https://docs.docker.com/reference/compose-file/networks/): `ipam.config`, `subnet`, `ip_range`, `gateway`.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service discovery, mạng mặc định của Compose và network aliases.
- [Docker Docs — Compose container networking](https://docs.docker.com/reference/compose-file/container-spec/): `ipv4_address`/`ipv6_address` trên service.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/): VM networking, NAT, host access và các hạn chế địa chỉ IP container.
- [Docker Docs — Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): Docker subnet và cấu hình mạng trong Desktop.
- [Docker Docs — dockerd reference](https://docs.docker.com/reference/cli/dockerd/): cấu hình daemon, options mạng và yêu cầu quản trị.
- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): ba dải địa chỉ IPv4 private.

**Điểm cần nhớ:** `subnet` xác định tập địa chỉ thuộc Docker network, `ip_range` kiểm soát vùng IPAM tự cấp và `gateway` là next hop của container khi routing yêu cầu. Chọn một dải private **không bảo đảm** tránh xung đột: phải đối chiếu route của Docker, host, Docker Desktop, LAN, VPN, VPC và các mạng dự kiến. Dùng DNS service name thay vì hardcode IP khi có thể, và thay đổi IPAM/daemon network **theo kế hoạch có kiểm thử**, không sửa network sản xuất bằng phỏng đoán.
