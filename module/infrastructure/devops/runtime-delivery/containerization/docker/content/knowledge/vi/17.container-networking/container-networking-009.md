# Kết nối IPv4, IPv6 và điều kiện cấu hình tương ứng

Một container có thể chạy ứng dụng web bình thường qua IPv4 nhưng không thể truy cập qua IPv6. Ngược lại, lệnh `docker network inspect` có thể cho thấy container đã được cấp địa chỉ IPv6, nhưng kết nối từ trình duyệt bên ngoài vẫn thất bại. Nguyên nhân là **“có địa chỉ IP”**, **“ứng dụng lắng nghe trên địa chỉ đó”**, **“DNS phân giải được”** và **“mạng thực sự định tuyến/cho phép gói tin đi qua”** là **bốn điều kiện khác nhau**.

Trong chương **Mạng container** của module Docker về Docker Engine, image, container, Dockerfile, BuildKit, Compose và vận hành, bài này giải thích cách Docker kết nối bằng **IPv4**, **IPv6** hoặc **dual-stack (cả hai)**; điều kiện cấu hình ở Docker Engine và từng network; cách Docker DNS, port publishing, firewall và hệ điều hành tác động đến kết quả; cùng một lab tự chứa để xác minh kết nối ở đúng địa chỉ IP mong muốn.

**Sau bài này**, bạn cần có khả năng xác định một vấn đề nằm ở **Docker network/IPAM**, **socket lắng nghe của ứng dụng**, **DNS**, **host routing/firewall** hay **nơi triển khai**, thay vì chỉ thêm `--ipv6` hoặc mở cổng một cách tùy tiện.

## 1. Những khái niệm cần thống nhất

### 1.1. IPv4 và IPv6 khác nhau ở đâu?

| Tiêu chí | IPv4 | IPv6 |
|---|---|---|
| Độ dài địa chỉ | 32 bit | 128 bit |
| Ví dụ địa chỉ | `172.30.90.12` | `fd42:abcd:1234:1::12` |
| Loopback | `127.0.0.1` | `::1` |
| Địa chỉ lắng nghe mọi interface | `0.0.0.0` | `::`, nhưng khả năng nhận IPv4-mapped phụ thuộc socket/hệ điều hành |
| DNS record phổ biến | `A` | `AAAA` |
| Dải nội bộ thường dùng | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | ULA thuộc `fc00::/7`, trong thực tế thường dùng `fd00::/8` |
| Link-local | `169.254.0.0/16` | `fe80::/10` |
| Cách viết trong URL có cổng | `http://172.30.90.12:8080/` | `http://[fd42:abcd:1234:1::12]:8080/` |

Địa chỉ `2001:db8::/32` dành cho **ví dụ tài liệu**, không phải prefix để triển khai kết nối Internet thật. Các địa chỉ ULA dùng cho lab trong bài cũng **không phải địa chỉ IPv6 public**. Với môi trường production, phải thiết kế prefix riêng, không lấy nguyên các subnet minh họa nếu có nguy cơ xung đột mạng.

IPv6 không chỉ là “IPv4 viết dài hơn”: cấu trúc header, Neighbor Discovery, địa chỉ link-local, DNS AAAA, quy tắc route/firewall và nhiều đặc tính mạng khác có khác biệt. Tuy nhiên, ở góc nhìn ứng dụng Docker, điều cốt lõi vẫn là **chọn đúng address family và có đường kết nối hợp lệ**.

### 1.2. Network namespace của container

Trên Docker Engine chạy Linux containers, container thường có **network namespace** riêng: interface, địa chỉ IP, bảng định tuyến và socket được nhìn từ namespace đó. Docker network driver kết nối các namespace vào môi trường mạng thích hợp.

~~~mermaid
flowchart LR
    C1["Container web<br/>eth0: IPv4 + IPv6"] <-->|"veth / bridge"| BR["Docker bridge<br/>subnet IPv4 + subnet IPv6"]
    C2["Container client<br/>eth0: IPv4 + IPv6"] <-->|"veth / bridge"| BR
    BR --> FW["Host routing / firewall<br/>NAT hoặc định tuyến phù hợp"]
    FW --> OUT["Mạng ngoài host"]
    DNS["Docker embedded DNS<br/>tên container / service"] -.-> C1
    DNS -.-> C2
~~~

Với **user-defined bridge network**, Docker thường cấp một IPv4 cho mỗi endpoint và có thể cấp IPv6 nếu network được bật IPv6. Những địa chỉ này là **địa chỉ trong network của Docker**, không tự đồng nghĩa với địa chỉ mà người dùng bên ngoài host kết nối trực tiếp được.

### 1.3. Bốn phạm vi kết nối không nên gộp làm một

1. **Container → container cùng network:** yêu cầu hai đầu có địa chỉ phù hợp, DNS/đích đúng và ứng dụng thực sự lắng nghe.
2. **Host → container:** thường dùng `-p`/`--publish` hoặc đường mạng/routing do môi trường thiết kế; hành vi khác theo Docker Engine/Desktop và cấu hình.
3. **Container → mạng ngoài:** cần route, DNS, chính sách NAT/firewall/gateway và kết nối upstream tương ứng.
4. **Máy ngoài → container:** cần địa chỉ/route public hoặc port publishing và firewall đúng; một IPv6 nội bộ ULA không tự biến thành địa chỉ truy cập từ Internet.

Kết nối nội bộ thành công không chứng minh host publishing hoạt động. Ngược lại, host có Internet IPv6 không chứng minh network Docker đã bật IPv6 cho container.

## 2. Điều kiện tối thiểu để một kết nối TCP hoạt động

Một cách phân tích đáng tin cậy là đi từ trái sang phải:

~~~mermaid
flowchart TD
    REQ["Muốn kết nối TCP IPv6"] --> N{"Network cấp IPv6<br/>cho endpoint?"}
    N -->|"Không"| NC["Kiểm tra IPv6 của Docker network<br/>và cấu hình Engine"]
    N -->|"Có"| D{"Tên đích có AAAA<br/>hoặc IP đích đúng?"}
    D -->|"Không"| DC["Kiểm tra DNS và service name<br/>hoặc thử literal IPv6"]
    D -->|"Có"| L{"Ứng dụng bind trên<br/>socket IPv6 + đúng port?"}
    L -->|"Không"| LC["Kiểm tra listener AF_INET6<br/>và 0.0.0.0 so với ::"]
    L -->|"Có"| R{"Route, gateway, firewall<br/>cho phép gói qua?"}
    R -->|"Không"| RC["Kiểm tra network scope<br/>NAT/routing, published port"]
    R -->|"Có"| OK["Kết nối TCP có thể thành công<br/>kiểm tra tiếp tầng ứng dụng"]
~~~

Bảng đối chiếu:

| Điều kiện | IPv4 | IPv6 |
|---|---|---|
| Docker network có cấu hình family tương ứng | Thường được cấp mặc định trên bridge user-defined | Cần **bật IPv6** cho network và có dải địa chỉ/cơ chế IPAM thích hợp |
| Container nhận địa chỉ IP | Xem `IPAddress`/`IPv4Address` | Xem `GlobalIPv6Address`/`IPv6Address` trong inspect |
| Ứng dụng mở socket đúng family | `AF_INET`; thường bind `0.0.0.0` | `AF_INET6`; thường bind `::` hoặc IPv6 cụ thể |
| Phân giải tên trong network | Record `A` | Record `AAAA` |
| Đường đi và lọc mạng | IPv4 route, NAT/port mapping, firewall IPv4 | IPv6 route/gateway, port mapping hoặc định tuyến trực tiếp, firewall IPv6 |
| Môi trường ngoài Docker | Host/network phải kết nối IPv4 đến đích | Host/network cần đường IPv6 phù hợp; ULA không tự routable trên Internet |

Ví dụ: một container có `fd42:...::12` nhưng ứng dụng chỉ bind `127.0.0.1` thì **container khác không thể kết nối tới địa chỉ IPv6 ấy**. Nếu ứng dụng bind `0.0.0.0`, nó vẫn chỉ chứng minh đang nghe IPv4. Nếu ứng dụng bind `::`, việc socket IPv6 có nhận thêm IPv4-mapped connections hay không phụ thuộc cờ `IPV6_V6ONLY` và nền tảng; **đừng lấy đó làm thiết kế dual-stack mặc định**.

## 3. Docker network mặc định, user-defined bridge và driver khác

### 3.1. Default `bridge`

Docker Engine Linux thường có network mặc định tên `bridge`. Nó có những đặc tính và phạm vi cấu hình riêng so với **user-defined bridge**.

Kiểm tra mà không thay đổi cấu hình:

~~~bash
docker network ls
docker network inspect bridge
~~~

Trong nhiều môi trường, `bridge` mặc định cấp IPv4. Để bật IPv6 cho **default bridge**, Docker Engine có thể yêu cầu cấu hình ở cấp **daemon** như `ipv6` và `fixed-cidr-v6`, sau đó khởi động lại daemon theo quy trình quản trị.

Đừng tự sửa daemon của máy dùng chung chỉ để thử bài học. Một thay đổi daemon/network có thể làm gián đoạn container đang chạy và tác động tới chính sách firewall của host.

### 3.2. User-defined bridge: nơi nên thực hành dual-stack

User-defined bridge giúp cô lập phạm vi nhóm container và có **DNS nội bộ theo tên container/service**. Bạn có thể khai báo rõ IPv4 subnet và IPv6 subnet khi tạo network:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.90.0/24 \
  --ipv6 \
  --subnet fd42:abcd:1234:1::/64 \
  netlab-dual
~~~

Đây là lệnh cho **Docker Engine Linux đủ khả năng hỗ trợ IPv6 user-defined bridge**. Một số phiên bản/backend cần cấu hình daemon, kernel hoặc policy bổ sung; nếu tạo network lỗi, kiểm tra hỗ trợ trước khi thử sửa host.

Các thành phần:

- `--driver bridge`: driver mạng bridge trên một Docker Engine.
- `--subnet 172.30.90.0/24`: dải IPv4 riêng cho network.
- `--ipv6`: yêu cầu network có IPv6.
- `--subnet fd42:abcd:1234:1::/64`: dải IPv6 ULA dùng để cấp địa chỉ cho endpoint.
- `netlab-dual`: tên network do bài lab tạo.

**Các subnet chỉ phục vụ minh họa.** Trên máy có VPN, VPC hoặc network Docker khác, dải `172.30.90.0/24` hay `fd42:abcd:1234:1::/64` có thể trùng route. Nếu Docker báo pool overlap, hãy dùng subnet không xung đột theo thiết kế mạng tại nơi học; với ULA dùng lâu dài, tạo prefix ngẫu nhiên phù hợp RFC 4193 thay vì copy một prefix mẫu.

### 3.3. IPv4-only, dual-stack và IPv6-only

| Chế độ | Đặc điểm | Cách tiếp cận |
|---|---|---|
| **IPv4-only** | Endpoint chỉ dùng IPv4 trên network | User-defined bridge không yêu cầu `--ipv6`, trong cấu hình daemon/network thích hợp |
| **Dual-stack** | Endpoint có cả IPv4 và IPv6 | Bật IPv6 cho network, IPAM có dải của cả hai family |
| **IPv6-only** | Không cấp IPv4 cho endpoint trên network ấy | Chỉ dùng nếu Docker Engine/driver hỗ trợ tùy chọn tắt IPv4 và ứng dụng/phụ thuộc tương thích |

Một số phiên bản Docker Engine hiện đại hỗ trợ lựa chọn kiểu:

~~~bash
# MINH HỌA CÓ ĐIỀU KIỆN: chỉ chạy nếu "docker network create --help"
# và driver/Engine của bạn hỗ trợ --ipv4=false.
docker network create \
  --driver bridge \
  --ipv4=false \
  --ipv6 \
  --subnet fd42:abcd:1234:2::/64 \
  netlab-v6only
~~~

**Không coi `--ipv4=false` là cú pháp hỗ trợ ở mọi bản Docker.** Kiểm tra `docker network create --help` và giới hạn của backend. Một ứng dụng chỉ biết IPv4, dependency dùng literal IPv4 hoặc công cụ chỉ mở socket `AF_INET` có thể không hoạt động đúng trên IPv6-only network.

### 3.4. Driver khác có cùng quy tắc không?

- **`host` network:** trên môi trường hỗ trợ, container chia sẻ network namespace với host thay vì có interface/địa chỉ bridge riêng; `-p` thường không có ý nghĩa như bridge. Không áp dụng trực tiếp hướng dẫn IPAM bridge vào host networking.
- **`none` network:** container không nhận kết nối mạng thông thường ngoài loopback; việc host có IPv6 không giúp container kết nối ngoài.
- **`overlay`, `macvlan`, `ipvlan`:** có yêu cầu network, L2/L3, backend hoặc nhiều node riêng. Khả năng IPv6 phụ thuộc cấu hình/driver và môi trường; không thay thế bằng cách copy nguyên lệnh `bridge`.

Bài thực hành tập trung vào **user-defined bridge trên một Docker Engine Linux**, vì đây là phạm vi dễ quan sát và ít phụ thuộc hạ tầng bên ngoài.

## 4. Cấp địa chỉ và kiểm tra IPAM

Sau khi tạo network, kiểm tra:

~~~bash
docker network inspect netlab-dual
docker network inspect netlab-dual --format '{{.EnableIPv6}}'
docker network inspect netlab-dual --format '{{json .IPAM.Config}}'
~~~

Kết quả `.IPAM.Config` có thể chứa cấu hình `Subnet`/`Gateway` cho từng family. `EnableIPv6` là một chỉ báo quan trọng nhưng **không đủ một mình** để chứng minh kết nối IPv6 đến Internet.

### 4.1. Địa chỉ endpoint do ai cấp?

Docker Engine/IPAM quản lý phân bổ IP cho container gắn vào network. Bạn có thể để Docker tự cấp; trên user-defined bridge đã có IPv6, container thường nhận cả địa chỉ IPv4 và IPv6 từ các subnet đã khai báo.

Ví dụ:

~~~bash
docker run -d --name netlab-inspect \
  --network netlab-dual \
  alpine:3.21 sleep 600

docker inspect netlab-inspect \
  --format '{{json .NetworkSettings.Networks}}'
~~~

Trong output, tìm network `netlab-dual` và các trường như `IPAddress`, `GlobalIPv6Address`, `Gateway`, `IPv6Gateway`. Tên trường có thể hơi khác theo công cụ/phiên bản; hãy xác minh cấu trúc thực tế thay vì suy từ một cột rút gọn.

Có thể xem trực tiếp từ bên trong container:

~~~bash
docker exec netlab-inspect ip -4 addr show dev eth0
docker exec netlab-inspect ip -6 addr show dev eth0
docker exec netlab-inspect ip -4 route
docker exec netlab-inspect ip -6 route
~~~

Image Alpine thường cung cấp công cụ `ip` qua BusyBox; với image tối giản hơn có thể cần một container chẩn đoán riêng trên cùng network, thay vì cài công cụ vào image production.

### 4.2. Địa chỉ IPv6 link-local không đồng nghĩa dual-stack định tuyến được

Giao diện mạng Linux có thể mang **IPv6 link-local** `fe80::/10` ngay cả khi bạn chưa cấu hình một prefix IPv6 phù hợp để các container giao tiếp theo kế hoạch. Một dòng `fe80::...` trong `ip -6 addr` **không chứng minh** rằng network có IPv6 ULA/global từ IPAM hoặc có route tới Internet.

Khi kiểm tra, hãy phân biệt:

- `fe80::/10`: link-local, thường cần interface scope khi dùng qua API/socket.
- `fd...`: ULA nội bộ, phải có route/NAT thích hợp nếu muốn đi xa hơn mạng nội bộ.
- Global unicast: prefix do mạng upstream quản lý; cần định tuyến và policy bảo mật thực tế.

### 4.3. Static IP có phải yêu cầu để kết nối IPv6 không?

Không. Với Docker user-defined network, **DNS theo tên service/container** thường phù hợp hơn hard-code IP. IP có thể đổi khi tái tạo container.

Nếu ứng dụng đặc biệt cần IPv6 cố định, phải có subnet IPAM phù hợp và địa chỉ không xung đột. Docker CLI có tùy chọn `--ip6` trên network hỗ trợ IPv6:

~~~bash
# Chỉ là ví dụ tùy chọn: địa chỉ phải nằm trong subnet đã cấu hình
# và không được endpoint khác sử dụng.
docker run --rm --network netlab-dual \
  --ip6 fd42:abcd:1234:1::50 \
  alpine:3.21 ip -6 addr show dev eth0
~~~

Không nên dùng static IP làm cơ chế service discovery chính trong Compose nếu tên service giải quyết được nhu cầu. Static address cần được quản lý đồng bộ với IPAM, scale và quy trình deploy.

## 5. IPv6 ở daemon: trường hợp default bridge và giới hạn hệ thống

Không phải mọi cấu hình chỉ cần thêm `--ipv6` là đủ. Khi muốn bật IPv6 cho **default bridge** trên Docker Engine Linux, cấu hình daemon có thể có dạng:

~~~json
{
  "ipv6": true,
  "fixed-cidr-v6": "fd42:abcd:1234:100::/64",
  "ip6tables": true
}
~~~

Đây là **ví dụ đoạn cấu hình**, không phải yêu cầu ghi đè nội dung `daemon.json` hiện có. File thật có thể đã chứa các trường khác như logging, registry mirror, storage driver, proxy hoặc network settings. Không thay toàn bộ file cấu hình chỉ bằng ba trường ví dụ.

Ý nghĩa:

- `ipv6: true`: bật hỗ trợ IPv6 cho phần default bridge theo cơ chế daemon.
- `fixed-cidr-v6`: prefix dành cho địa chỉ IPv6 của default bridge; chọn theo thiết kế mạng, tránh overlap.
- `ip6tables: true`: cho phép Docker quản lý các quy tắc IPv6 firewall/NAT tương ứng trong môi trường Linux hỗ trợ. Chính sách host có thể còn yêu cầu nftables, sysctl, module kernel và cơ chế quản trị firewall phù hợp.

**Không tự sửa daemon hoặc reboot Docker Engine trên máy dùng chung trong lab.** Thay đổi cấu hình daemon có thể cần restart service/VM và gây gián đoạn workload. Bước đó thuộc quy trình của người vận hành có quyền, có kế hoạch backup, kiểm tra cấu hình và rollback.

Cần phân biệt:

1. **Bật IPv6 cho default bridge**: thường gắn với cấu hình daemon.
2. **Tạo user-defined bridge hỗ trợ IPv6**: dùng cấu hình `--ipv6`/IPAM của network theo khả năng Engine.
3. **Cho phép lưu lượng IPv6 đi ra/đến host hoặc Internet**: cần kiểm tra route, gateway, NAT/firewall và upstream; chỉ có `ipv6: true` chưa đủ.

### 5.1. IPv6 ULA có truy cập Internet được không?

Không thể kết luận từ việc nhìn địa chỉ `fd...`. Địa chỉ ULA **không được định tuyến trên Internet công cộng** như global unicast. Với Docker bridge, lưu lượng có thể đi qua NAT66/masquerade hoặc chính sách gateway/routing tùy phiên bản, driver và host; nếu thiếu đường ra phù hợp, kết nối tới địa chỉ IPv6 Internet sẽ thất bại.

Để thiết kế IPv6 end-to-end không NAT, mạng upstream phải có route tới prefix được cấp cho container, firewall cần chính sách phù hợp và host phải forward gói tin. Đừng giả định Docker sẽ tự cung cấp global IPv6 cho container chỉ vì host có một địa chỉ IPv6 public.

### 5.2. Dấu hiệu vấn đề phía host

Kiểm tra theo chính sách quản trị của host:

- IPv6 có bị vô hiệu hóa trong Linux kernel/network interface không?
- Docker Engine và driver có hỗ trợ tùy chọn IPv6 của network đang dùng không?
- Subnet mới có overlap với prefix đã cấp trên host/VPN/Engine khác không?
- Host có route tới đích và upstream có route ngược không?
- Firewall IPv6 có cho phép lưu lượng liên quan không?
- Docker Desktop có giới hạn IPv6 hoặc chế độ network do quản trị viên áp dụng không?

Không vô hiệu firewall, SELinux hay kiểm tra TLS chỉ để khiến một phép ping thành công. Điều tra từ network scope nhỏ nhất trước.

## 6. Lab A — Kết nối IPv4 và IPv6 giữa hai container

Lab này được thiết kế để **không cần mở cổng ra host hoặc Internet**. Ta tạo dual-stack network và chạy hai Python HTTP server: một server **chỉ bind IPv4** và một server **chỉ bind IPv6**. Client dùng Python `socket.AF_INET` hoặc `socket.AF_INET6` để ép thử đúng address family.

**Chuẩn bị:** Docker Engine chạy Linux containers và hỗ trợ IPv6 trên user-defined bridge, Docker CLI, khả năng pull `python:3.12-alpine` nếu image chưa có. Tên network/container có tiền tố `netlab-`; nếu đã tồn tại trong dự án khác, chọn tên mới trước khi chạy.

### 6.1. Tạo network dual-stack

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.90.0/24 \
  --ipv6 \
  --subnet fd42:abcd:1234:1::/64 \
  netlab-dual

docker network inspect netlab-dual --format '{{.EnableIPv6}}'
docker network inspect netlab-dual --format '{{json .IPAM.Config}}'
~~~

Kết quả mong đợi: `EnableIPv6` là `true` và IPAM có cả subnet IPv4 lẫn IPv6. Nếu lệnh đầu thất bại, dừng ở bước này, đối chiếu phần cấu hình/driver tại mục 3–5; **không mặc định hệ thống cho phép IPv6**.

### 6.2. Khởi chạy server chỉ nghe IPv4

~~~bash
docker run -d \
  --name netlab-v4 \
  --network netlab-dual \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0
~~~

`--bind 0.0.0.0` chỉ định socket IPv4. Server lắng nghe cổng 8080 **bên trong container**, chưa publish cổng ra host.

### 6.3. Khởi chạy server chỉ nghe IPv6

~~~bash
docker run -d \
  --name netlab-v6 \
  --network netlab-dual \
  python:3.12-alpine \
  python -m http.server 8080 --bind ::
~~~

Python `http.server` với `--bind ::` chọn socket IPv6. Trên một số Linux, socket IPv6 còn có thể cho phép IPv4-mapped traffic nếu `IPV6_V6ONLY` tắt; lab **không dựa vào hành vi đó**. Client sẽ chọn rõ `AF_INET6` khi kết nối server này.

### 6.4. Xác minh mạng và trạng thái server

~~~bash
docker ps --filter name=netlab-
docker logs --tail 10 netlab-v4
docker logs --tail 10 netlab-v6
docker inspect netlab-v4 --format '{{json .NetworkSettings.Networks}}'
docker inspect netlab-v6 --format '{{json .NetworkSettings.Networks}}'
~~~

Hai container đều phải đang chạy. Trong phần network settings, kiểm tra chúng có địa chỉ IPv4 và IPv6 được cấp từ cùng network. IP chính xác có thể khác ví dụ do IPAM tự phân bổ.

Nếu một server thoát ngay, xem `docker logs` trước khi chạy client; không giải thích một lỗi tiến trình chết thành lỗi “IPv6 không định tuyến”.

### 6.5. Client kiểm tra kết nối **IPv4** một cách tường minh

~~~bash
docker run --rm --network netlab-dual \
  python:3.12-alpine \
  python -c 'import socket; s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); s.settimeout(5); s.connect(("netlab-v4", 8080)); print("IPv4 OK", s.getpeername()); s.close()'
~~~

Điểm cần quan sát:

- `socket.AF_INET` **ép dùng IPv4**.
- Tên `netlab-v4` được Docker DNS nội bộ giải quyết trong user-defined network.
- Kết nối TCP tới port 8080 chỉ thành công khi server đang lắng nghe và network cho phép.
- Không cần `-p` vì cả hai container ở cùng một Docker network.

### 6.6. Client kiểm tra kết nối **IPv6** một cách tường minh

~~~bash
docker run --rm --network netlab-dual \
  python:3.12-alpine \
  python -c 'import socket; s=socket.socket(socket.AF_INET6, socket.SOCK_STREAM); s.settimeout(5); s.connect(("netlab-v6", 8080)); print("IPv6 OK", s.getpeername()); s.close()'
~~~

Kết quả dự kiến có `IPv6 OK` và một địa chỉ IPv6 của server. Với `AF_INET6`, Python chỉ chọn địa chỉ AAAA/IPv6 phù hợp, không vô tình rơi về IPv4.

**Nếu kết nối thất bại:** kiểm tra lần lượt IPv6 của network, IPv6Address của container, DNS AAAA, log server, socket binding và chính sách của Docker Engine/host. Không kết luận từ việc IPv4 chạy được rằng IPv6 cũng phải chạy.

### 6.7. Kiểm tra DNS record A và AAAA riêng

~~~bash
docker run --rm --network netlab-dual \
  python:3.12-alpine \
  python -c 'import socket; print("A:", socket.getaddrinfo("netlab-v4", 8080, socket.AF_INET, socket.SOCK_STREAM)); print("AAAA:", socket.getaddrinfo("netlab-v6", 8080, socket.AF_INET6, socket.SOCK_STREAM))'
~~~

`socket.getaddrinfo` giúp kiểm tra phân giải theo từng address family. Trên user-defined network, Docker tích hợp DNS nội bộ cho tên container. Địa chỉ thực được trả về phụ thuộc IPAM.

Không suy rằng DNS trả về A và AAAA nghĩa là cùng một server process đang lắng nghe trên cả hai family: **DNS record và socket listener là hai vấn đề độc lập**.

### 6.8. Kiểm thử lỗi có chủ đích

Để hiểu sự khác biệt giữa **địa chỉ đã cấp** và **socket lắng nghe**, thử yêu cầu IPv6 tới server chỉ bind IPv4:

~~~bash
docker run --rm --network netlab-dual \
  python:3.12-alpine \
  python -c 'import socket; s=socket.socket(socket.AF_INET6); s.settimeout(5); s.connect(("netlab-v4", 8080)); print("unexpected success")'
~~~

Lệnh này **được kỳ vọng thất bại** (thường là connection refused) dù container `netlab-v4` có thể được cấp IPv6. Đây không phải lỗi network: ứng dụng đang nghe **`AF_INET`** chứ không phải **`AF_INET6`**.

Tương tự, không nên mặc định phép thử IPv4 tới `netlab-v6` luôn thất bại, vì socket bind `::` trên một số hệ thống có thể nhận IPv4-mapped traffic. Muốn ép IPv6-only listening ở mức socket, ứng dụng phải cấu hình `IPV6_V6ONLY` khi cần; bản thân `--bind ::` không bảo đảm điều đó ở mọi OS.

### 6.9. Dọn lab an toàn

~~~bash
docker rm -f netlab-v4 netlab-v6
~~~

Chỉ chạy sau khi chắc chắn những tên này là đối tượng **do chính lab tạo**. Nếu bạn đã tạo `netlab-inspect` ở mục 4, hãy xóa thêm container đó **trước khi xóa network**:

~~~bash
docker rm -f netlab-inspect
~~~

Khi đã gỡ mọi container của lab khỏi network, mới thực hiện:

~~~bash
docker network rm netlab-dual
~~~

Docker có thể từ chối xóa network khi còn endpoint. Không dùng `docker network prune` để dọn toàn bộ network khác. Lab này không tạo named volume hay database cần giữ.

## 7. Lab B — IPv4-only network và IPv6-only network

Bài lab chính minh họa **dual-stack**. Để so sánh, có thể tạo mạng IPv4-only:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.91.0/24 \
  netlab-v4only

docker run --rm --network netlab-v4only \
  alpine:3.21 ip -6 addr show dev eth0
~~~

Nếu thấy địa chỉ IPv6 `fe80::...`, đừng vội kết luận network đã cấp IPv6 ULA/global. Hãy đối chiếu:

~~~bash
docker network inspect netlab-v4only --format '{{.EnableIPv6}}'
docker network inspect netlab-v4only --format '{{json .IPAM.Config}}'
~~~

Trên cấu hình thường gặp, network không bật `--ipv6` nên không cấp dải IPv6 được quản lý như lab dual-stack. Nhưng kết quả còn phụ thuộc daemon/backend.

Tùy phiên bản Docker Engine hỗ trợ **`--ipv4=false`**, có thể khảo sát IPv6-only network bằng mẫu ở mục 3.3; không cần chạy nếu `docker network create --help` không có tùy chọn hoặc hạ tầng không hỗ trợ.

**Bài tập dự đoán:** một container chỉ có IPv6 trên network không thể kết nối TCP `AF_INET` tới một container không có IPv4 endpoint qua chính network ấy. Tuy nhiên container có thể gắn **nhiều network** đồng thời, nên phải xem đủ `docker inspect ... .NetworkSettings.Networks` trước khi khẳng định container “không có IPv4 ở bất cứ đâu”.

Dọn IPv4-only network:

~~~bash
docker network rm netlab-v4only
~~~

## 8. Host publishing: có IPv6 trong container chưa đủ

### 8.1. `EXPOSE` khác `-p`

Dockerfile có thể khai báo:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
~~~

`EXPOSE 8080` là metadata về cổng dự kiến; nó **không tự publish** port ra host. Muốn host truy cập container theo cấu hình bridge thông dụng, dùng `-p`/`--publish`.

Đối với IPv4 loopback host:

~~~bash
docker run -d \
  --name netlab-publish-v4 \
  --network netlab-dual \
  -p 127.0.0.1:18080:8080 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0
~~~

Nếu lab dual-stack ở mục 6 đã dọn network, hãy **tạo lại network** trước khi thử. Lệnh này publish cổng 18080 của **IPv4 loopback host** tới cổng 8080 của container.

Trên host có curl:

~~~bash
curl -4 http://127.0.0.1:18080/
~~~

Với PowerShell, dùng `curl.exe -4 http://127.0.0.1:18080/` nếu cần. Lệnh chỉ thành công khi container hoạt động, port mapping hợp lệ và firewall/Engine cho phép.

### 8.2. Muốn host nhận kết nối IPv6 thì sao?

Tùy cấu hình Docker Engine và host, bạn có thể chỉ định IPv6 host binding bằng cú pháp có dấu ngoặc vuông:

~~~bash
# TÙY CHỌN: chỉ chạy trên host có IPv6 loopback và Docker hỗ trợ.
docker run -d \
  --name netlab-publish-v6 \
  --network netlab-dual \
  -p '[::1]:18081:8080' \
  python:3.12-alpine \
  python -m http.server 8080 --bind ::
~~~

Thử:

~~~bash
curl -6 'http://[::1]:18081/'
~~~

Ở đây:

- `[::1]` là **IPv6 loopback của host**, không phải địa chỉ IPv6 của container.
- `18081` là cổng **host**; `8080` là cổng **trong container**.
- Ứng dụng được yêu cầu bind IPv6 `::`.
- Host/network và Docker phải hỗ trợ publish IPv6 như mong muốn. Docker Desktop/VM có thể có giới hạn hoặc cơ chế chuyển tiếp riêng.

Nếu host IPv6 loopback test không chạy được, chưa thể kết luận **kết nối IPv6 nội bộ container** thất bại. Đó là hai phạm vi khác nhau.

### 8.3. Cảnh báo khi bind mọi interface

Dùng:

~~~bash
docker run -d -p 8080:8080 IMAGE
~~~

có thể publish port trên **nhiều địa chỉ host** theo cấu hình daemon, bao gồm IPv4 và/hoặc IPv6. Phạm vi phơi bày còn chịu ảnh hưởng của Docker firewall/proxy/gateway mode và môi trường host.

Đừng mặc định `-p 8080:8080` chỉ mở trên `localhost`. Với lab, ưu tiên `127.0.0.1:PORT:PORT` hoặc `[::1]:PORT:PORT` đúng family. Với production, thiết kế allowlist firewall, ingress/reverse proxy, TLS, xác thực và phạm vi network rõ ràng.

### 8.4. Port mapping và IPv4-to-IPv6 proxy có thể gây ngộ nhận

Một số cấu hình Docker bridge/userland proxy có thể **chuyển tiếp kết nối từ IPv4 host tới IPv6 endpoint của container**, ngay cả trong tình huống không giống mạng IPv4 end-to-end trong container. Do đó, một lệnh `curl -4` thành công vào host published port **không chứng minh container đích có IPv4**, cũng không chứng minh quá trình ứng dụng trong container lắng nghe đúng như bạn nghĩ.

Để biết chính xác:

1. Xem `docker inspect ... .NetworkSettings.Networks` để xác định địa chỉ endpoint.
2. Xem `docker port CONTAINER` hoặc `docker inspect ... .NetworkSettings.Ports` để xác định host published port.
3. Kiểm tra family của socket ứng dụng từ bên trong container.
4. Thử trực tiếp giữa hai container cùng network bằng `AF_INET`/`AF_INET6`.

Dọn ví dụ port publishing nếu đã chạy:

~~~bash
docker rm -f netlab-publish-v4 netlab-publish-v6
~~~

Nếu chỉ tạo một trong hai, lệnh xóa container còn lại có thể báo không tồn tại; đừng chạy trên container cùng tên thuộc dự án khác.

## 9. DNS A/AAAA và ứng dụng thực sự bind như thế nào

Trên user-defined bridge, Docker cung cấp cơ chế phân giải tên container/service trong network. Khi endpoint có cả hai family, DNS có thể trả về cả A và AAAA theo cấu hình thực tế.

### 9.1. Vì sao DNS đúng nhưng TCP thất bại?

Giả sử:

~~~text
web.internal -> A    172.30.90.10
web.internal -> AAAA fd42:abcd:1234:1::10
~~~

Đây là dữ liệu giả định để phân tích. Nếu ứng dụng chỉ mở socket `0.0.0.0:8080`, kết nối đến A có thể thành công nhưng đến AAAA sẽ thất bại dù AAAA đúng.

Ngược lại, ứng dụng chỉ bind `::1` (IPv6 loopback **bên trong container**) không tự nhận kết nối từ container khác tới IPv6 của `eth0`. Tương tự, `127.0.0.1` của container không phải loopback của host hay container khác.

### 9.2. Các chế độ listener cần phân biệt

| Listener | Family | Kết nối container khác đến địa chỉ `eth0` |
|---|---|---|
| `127.0.0.1:8080` | IPv4 loopback trong cùng container | Thường **không** thể vào qua IPv4 eth0 |
| `0.0.0.0:8080` | IPv4 mọi interface | Có thể vào qua IPv4 khi network/firewall cho phép |
| `[::1]:8080` | IPv6 loopback trong cùng container | Thường **không** thể vào qua IPv6 eth0 |
| `[::]:8080` | IPv6 mọi interface | Có thể vào qua IPv6; IPv4-mapped phụ thuộc socket policy |
| Bind IPv4 và IPv6 bằng hai socket | Cả hai | Đáp ứng rõ ràng từng family khi ứng dụng hỗ trợ |

Một server web production có thể yêu cầu cấu hình listen theo nhiều địa chỉ hoặc bật chế độ dual-stack cụ thể. Cách cấu hình khác nhau giữa Java, Node.js, Nginx, Apache, Go, Python hoặc framework ứng dụng. Không tự suy rằng một flag như `--host=0.0.0.0` sẽ bật IPv6.

### 9.3. Trường hợp localhost

Trong một container:

- `localhost` có thể phân giải thành `127.0.0.1` và/hoặc `::1`.
- Nó luôn chỉ **chính network namespace của container**, không phải container dịch vụ khác.
- Container web gọi `http://localhost:5432` không tự tới PostgreSQL ở container khác.
- Trên user-defined network, hãy dùng tên service/container tương ứng và đúng port nội bộ, ví dụ `http://api:8080`.

Nếu một ứng dụng có client dual-stack, thứ tự thử A/AAAA và cơ chế fallback (ví dụ Happy Eyeballs) có thể làm lỗi IPv6 bị che bởi kết nối IPv4 vẫn thành công. Khi chẩn đoán, **ép address family** bằng `curl -4/-6` hoặc `socket.AF_INET/AF_INET6` thay vì chỉ gọi URL rồi đoán.

## 10. Docker Compose cho dual-stack network

Ví dụ Compose dùng hai server từ Lab A và một client kiểm tra family:

~~~yaml
services:
  ipv4-web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      - dual_net

  ipv6-web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "::"]
    networks:
      - dual_net

  tester:
    image: python:3.12-alpine
    profiles: ["lab"]
    command:
      - python
      - -c
      - >-
        import socket;
        s=socket.socket(socket.AF_INET6, socket.SOCK_STREAM);
        s.settimeout(5);
        s.connect(("ipv6-web",8080));
        print("compose-ipv6-ok",s.getpeername());
        s.close()
    networks:
      - dual_net

networks:
  dual_net:
    driver: bridge
    enable_ipv6: true
    ipam:
      config:
        - subnet: 172.30.92.0/24
        - subnet: fd42:abcd:1234:3::/64
~~~

Giải thích:

- `enable_ipv6: true`: yêu cầu Docker Compose tạo network có IPv6.
- `ipam.config`: mô tả rõ hai subnet IPAM, một cho IPv4 và một cho IPv6.
- `ipv4-web` và `ipv6-web`: mỗi service được gắn vào dual-stack network, nhưng **ứng dụng lắng nghe trên family khác nhau**.
- `tester`: chạy một lần bằng Compose profile `lab`, dùng Python `AF_INET6` để bảo đảm phép thử thực sự là IPv6.
- **Không có `ports`:** kết nối chỉ diễn ra giữa các container trong network nội bộ Docker; không mở cổng tới host.

Chạy trong thư mục chứa `compose.yaml` riêng của lab:

~~~bash
docker compose config
docker compose up -d ipv4-web ipv6-web
docker compose ps
docker compose logs --tail 10 ipv6-web
docker compose run --rm tester
~~~

Kết quả dự kiến từ tester: `compose-ipv6-ok`. Nếu server chưa sẵn sàng ngay khi tester bắt đầu, có thể nhận `Connection refused`; xem log và thử lại sau khi xác nhận server đã lắng nghe. `depends_on` theo mặc định không có nghĩa ứng dụng đã sẵn sàng xử lý request.

Dọn:

~~~bash
docker compose down
~~~

**Không dùng `docker compose down --volumes` tùy tiện** trong dự án thật. Ví dụ không khai báo dữ liệu bền vững, nhưng nguyên tắc dọn Compose vẫn cần đúng phạm vi.

### 10.1. Có thể đặt IP cố định trong Compose không?

Compose hỗ trợ ý tưởng `ipv4_address`/`ipv6_address` khi network IPAM có subnet bao phủ địa chỉ yêu cầu, tùy backend hỗ trợ:

~~~yaml
services:
  sample:
    image: alpine:3.21
    command: ["sleep", "600"]
    networks:
      labnet:
        ipv4_address: 172.30.93.20
        ipv6_address: fd42:abcd:1234:4::20

networks:
  labnet:
    driver: bridge
    enable_ipv6: true
    ipam:
      config:
        - subnet: 172.30.93.0/24
        - subnet: fd42:abcd:1234:4::/64
~~~

Đây là **ví dụ riêng** với subnet khác, không chèn nguyên vào Compose phía trên. Static IP đòi hỏi quản lý xung đột và hạ tầng mạng, đặc biệt khi scale service. Trong đa số service-to-service, tên Compose service qua DNS là lựa chọn đơn giản và bền hơn.

### 10.2. Cấu hình network đổi có cần tạo lại không?

Bật `enable_ipv6` hoặc thay subnet IPAM là **thay đổi cấu trúc network**, không phải chỉ đổi command của một container. Thông thường cần tạo network mới/tái tạo network theo quy trình thích hợp và nối/tạo lại container sử dụng nó. Docker không tự biến network đã có thành dual-stack chỉ vì bạn sửa Dockerfile.

Trong production, cần kiểm tra:

- Container nào đang dùng network.
- IP/subnet mới có xung đột route/VPN không.
- Hậu quả với DNS, firewall, service discovery và kết nối đang mở.
- Quy trình rollout và rollback khi thay network.

## 11. IPv6 đi ra Internet và IPv6 từ Internet đi vào container

Lab A chỉ kiểm tra **container ↔ container**. Để vận hành từ Internet, cần phân tích cả hạ tầng ngoài Docker.

### 11.1. Outbound IPv4

Trên bridge IPv4 thông dụng, Docker có thể cấp private IPv4 cho container, cấu hình gateway và NAT/masquerading qua host để container kết nối ra ngoài. Điều này phụ thuộc host forwarding, mạng upstream, DNS, firewall và network driver/gateway mode.

Không sử dụng khả năng ping một IP public làm bằng chứng mọi giao thức/cổng đều được phép.

### 11.2. Outbound IPv6

Để container tới một endpoint IPv6 trên Internet, cần:

1. Container có địa chỉ/source hợp lệ và **route IPv6** tới gateway thích hợp.
2. Host có kết nối IPv6 thực sự tới upstream hoặc cấu hình NAT/routing phù hợp.
3. Tường lửa Docker/host cho phép lưu lượng theo chính sách.
4. DNS trả về AAAA của đích, hoặc client được cung cấp địa chỉ IPv6 đích.
5. Endpoint bên ngoài đang nghe cổng tương ứng và chấp nhận kết nối.

Nếu container chỉ có ULA `fd...`, host có thể phải thực hiện NAT66 hoặc dùng cơ chế dịch/định tuyến phù hợp; ULA không được định tuyến trực tiếp trên Internet công cộng. Nếu upstream cho phép một prefix global được định tuyến tới Docker host, có thể thiết kế theo hướng route trực tiếp và firewall, nhưng cấu hình này khác lab bridge ULA.

### 11.3. Inbound IPv6 từ Internet

Một container có IPv6 nội bộ **không mặc nhiên là một máy chủ có địa chỉ public**. Để client ngoài mạng truy cập, thường cần một trong hai mô hình:

- **Port publishing / reverse proxy / ingress** tại host có IPv6; host chuyển tiếp đến container theo cấu hình Docker.
- **Định tuyến trực tiếp một prefix IPv6** tới network/container, cùng chính sách firewall/route trên host và mạng upstream.

Mô hình thứ hai cần kiểm soát kỹ: khi các container có địa chỉ có thể định tuyến trực tiếp, việc “không dùng NAT” không đồng nghĩa có lớp bảo vệ tự động. Firewall IPv6 và bảo mật ứng dụng phải được thiết kế như IPv4.

### 11.4. Docker Desktop và mạng doanh nghiệp

Docker Desktop thường đặt Linux Engine trong VM/WSL 2, nên mạng nội bộ của container, địa chỉ máy host và đường tới LAN/Internet không hoàn toàn giống Linux Engine trực tiếp. Một phép thử IPv6 trên host không nhất thiết phản ánh cấu hình IPv6 trong Linux VM; cấu hình Desktop do admin quản lý có thể giới hạn dual-stack hoặc DNS.

Khi phát hiện khác biệt giữa dev và CI/production, so sánh **backend Docker Engine, network driver, Docker context, chính sách host và cách publish port**, thay vì chỉ nhìn Dockerfile của ứng dụng.

## 12. Kiểm tra đúng bằng công cụ chẩn đoán

### 12.1. Các lệnh quan sát từ Docker Engine

~~~bash
docker context show
docker network ls
docker network inspect netlab-dual
docker inspect netlab-v4 --format '{{json .NetworkSettings.Networks}}'
docker port netlab-v4
docker logs --tail 20 netlab-v4
~~~

Dòng `docker port netlab-v4` có thể không in kết quả trong Lab A vì server **không publish cổng ra host**. Đây là điều bình thường, không phải dấu hiệu `localhost:8080` trong network nội bộ không hoạt động.

Để kiểm tra network Docker Compose, dùng:

~~~bash
docker compose config
docker compose ps
docker compose logs --tail 20 ipv6-web
docker network ls
~~~

Compose thường đặt tên network có tiền tố project; tìm đúng tên thật trước khi `docker network inspect`.

### 12.2. Chọn công cụ theo tầng

| Tầng | Công cụ/kiểm tra | Câu hỏi cần trả lời |
|---|---|---|
| Docker context | `docker context show`, `docker info` | Đang kiểm tra đúng Docker Engine chưa? |
| Docker network/IPAM | `docker network inspect` | Network bật IPv6 chưa? Subnet/gateway đúng không? |
| Container endpoint | `docker inspect .NetworkSettings.Networks` | Container nhận IPv4, IPv6 trên network nào? |
| Interface/route | `ip -4/-6 addr`, `ip -4/-6 route` | Có địa chỉ và route đúng family không? |
| DNS | `getaddrinfo(AF_INET/AF_INET6)`, `getent ahosts` khi có | Tên được phân giải thành A/AAAA nào? |
| Socket | `ss -lnt` nếu có, log ứng dụng, socket test | App đang listen IPv4 hay IPv6 trên port nào? |
| Container-to-container | Python socket với AF_INET/AF_INET6 | Kết nối nội bộ từng family có hoạt động? |
| Host published port | `docker port`, `docker inspect .NetworkSettings.Ports` | Host bind địa chỉ/cổng nào? |
| External route/firewall | Công cụ host, logs firewall/gateway theo quyền vận hành | Gói tin có đường đi và được phép qua không? |

**Ping không đủ**: ICMPv4/ICMPv6 có thể bị lọc riêng; ứng dụng TCP vẫn có thể hoạt động hoặc thất bại khác. Khi cần kiểm tra dịch vụ, thử **đúng TCP port và đúng address family**.

### 12.3. Giữ IP literal hay dùng tên service?

Trong lab, dùng literal IPv6 có thể hữu ích để tách lỗi DNS khỏi lỗi network. Nhưng trong deployment thật, IP container có thể đổi sau recreate. Với user-defined network/Compose, ưu tiên **tên service** và xác minh A/AAAA tương ứng khi cần.

Địa chỉ literal IPv6 trong URL luôn cần ngoặc vuông:

~~~text
http://[fd42:abcd:1234:1::12]:8080/
~~~

Không viết `http://fd42:abcd:1234:1::12:8080/` vì dấu hai chấm không thể hiện ranh giới giữa host và port rõ ràng.

## 13. Lỗi thường gặp, nguyên nhân và hướng khắc phục

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra/khắc phục |
|---|---|---|
| Container có IPv4 nhưng không có IPv6 ULA/global | Network chưa bật `--ipv6` hoặc daemon/backend không hỗ trợ | `docker network inspect`, IPAM, kiểm tra driver/phiên bản; tạo network dual-stack phù hợp |
| `docker network create --ipv6` thất bại | Engine/driver/kernel chưa hỗ trợ, subnet trùng hoặc cấu hình IPv6 host không phù hợp | Đọc lỗi cụ thể, xem `docker network create --help`, IPAM/routes; không đổi daemon tùy tiện |
| Chỉ thấy `fe80::` trong container | IPv6 link-local, không phải IPAM IPv6 đã yêu cầu | Kiểm tra `GlobalIPv6Address`, `EnableIPv6` và subnet của network |
| IPv4 TCP kết nối được nhưng IPv6 bị `Connection refused` | Ứng dụng chỉ listen `0.0.0.0`/`AF_INET` | Xác minh listener; cấu hình socket IPv6 hoặc hai listener riêng |
| DNS A có nhưng AAAA không có | Endpoint/network không có IPv6 hoặc DNS policy không cung cấp AAAA | Kiểm tra network, IPAM, tên container/service và DNS nội bộ |
| DNS AAAA có nhưng kết nối timeout | Không có route phù hợp, firewall chặn, endpoint sai hoặc app chưa ready | Test AF_INET6 từ cùng network; kiểm tra route/firewall và log |
| `curl -6 localhost` thất bại | Host không có listener `::1` hoặc localhost family không đúng | Kiểm tra host published port IPv6, thử `http://[::1]:PORT/` |
| Container khác không vào được `127.0.0.1:8080` | Đó là loopback của chính container đích, không phải interface eth0 | Bind `0.0.0.0` hoặc `::` phù hợp rồi kết nối qua service name |
| Host có IPv6 public nhưng container không ra IPv6 Internet | Chỉ có IPv6 host, thiếu route/NAT/firewall hoặc DNS trong Docker network | Tách kiểm tra địa chỉ, route, upstream và ULA/global |
| Dùng ULA mà mong bên ngoài Internet truy cập trực tiếp | ULA không được route công cộng | Thiết kế reverse proxy/port mapping hoặc prefix IPv6 global được route |
| Port `-p 8080:8080` bất ngờ lộ trên interface ngoài | Host publish không giới hạn về loopback theo policy | Dùng host IP loopback cụ thể, kiểm tra firewall/ingress |
| Port host IPv4 vào được, tưởng container có IPv4 | Docker proxy/gateway có thể chuyển tiếp family | Inspect endpoint và thử TCP trực tiếp bằng AF_INET/AF_INET6 |
| `no route to host` / `network unreachable` | Thiếu route IPv6, network `internal` hoặc host policy | `ip -6 route`, network inspect, gateway/firewall |
| Docker Desktop khác Linux server | VM/WSL/backend, routing, DNS, publish policy khác nhau | So sánh Docker context, Engine, network driver và host setup |
| Compose `enable_ipv6` không áp dụng | Network đã tồn tại với cấu hình cũ hoặc backend không hỗ trợ | `docker compose config`, inspect network thật; recreate network có kiểm soát |
| IPv6-only container không gọi được literal IPv4 | Không có IPv4 endpoint/route, dependency IPv4-only | Bật dual-stack nếu cần hoặc thiết kế cơ chế dịch mạng hợp lệ |
| Static IPv6 bị xung đột hoặc không nằm subnet | IPAM/prefix không khớp, trùng endpoint | Xác minh subnet, phân bổ và DNS; ưu tiên tên service |
| Có AAAA nhưng HTTP lỗi còn TCP thành công | Lỗi ở tầng ứng dụng/TLS/virtual host, không phải cấp địa chỉ | Kiểm tra HTTP Host/SNI, chứng chỉ, app logs |

### 13.1. Quy trình điều tra có thứ tự

1. **Mục tiêu là kết nối nào?** Container-to-container, host-to-container, outbound hay inbound Internet? Ghi rõ IPv4/IPv6 và port.
2. **Đúng Docker Engine/context chưa?** Network trên máy phát triển có thể khác network CI/production.
3. **Đúng network và IPAM chưa?** Kiểm tra `EnableIPv6`, IPv4/IPv6 subnet và endpoint đã gắn.
4. **Có địa chỉ và route không?** Phân biệt IPv6 link-local, ULA và global; kiểm tra route IPv6.
5. **DNS có trả đúng family không?** Thử `getaddrinfo` theo AF_INET hoặc AF_INET6; đối chiếu tên service.
6. **Ứng dụng đang nghe trên gì?** Kiểm tra AF_INET/AF_INET6, `0.0.0.0`, `::`, loopback và port.
7. **Có thể thử TCP trực tiếp trong cùng network không?** Nếu được, lỗi phía host publishing/routing; nếu không, điều tra ở container/network.
8. **Host và Internet có đường đi không?** Kiểm tra port publish, gateway/NAT, firewall IPv4/IPv6, upstream DNS/route.
9. **Có phải container/network cũ?** Đổi Compose network không tự thay endpoint của container cũ; áp dụng cấu hình qua recreate có kiểm soát.
10. **Xác minh bằng log/healthcheck** và ghi lại cấu hình thực tế, không chỉ dựa vào thông báo “Connected”.

Không “sửa” lỗi IPv6 bằng cách tắt toàn bộ firewall, mở `--privileged` hoặc gắn `--network host` mà chưa hiểu nguyên nhân. Các lựa chọn đó mở rộng phạm vi truy cập và có thể tạo rủi ro bảo mật mới.

## 14. An toàn mạng và bảo mật chuỗi cung ứng khi dùng IPv6

IPv4 và IPv6 đều cần **chính sách bảo vệ tương đương**, kể cả khi một môi trường mới chuyển sang dual-stack:

- **Định nghĩa cổng thật sự cần mở.** Đừng cho rằng IPv6 ít bị quét hơn nên không cần firewall.
- **Ràng buộc interface publish** theo mục tiêu: loopback cho lab, ingress/reverse proxy được kiểm soát cho production.
- **Áp dụng policy với cả hai family.** Chỉ chặn IPv4 mà bỏ qua IPv6 có thể để lộ service trên đường IPv6.
- **Kiểm tra route vào container.** Địa chỉ IPv6 có thể được cấp từ prefix global trong một số kiến trúc; NAT không phải lớp bảo vệ và không thay thế firewall.
- **Giữ xác thực/TLS ở tầng ứng dụng.** Kết nối IPv6 thành công không có nghĩa dữ liệu truyền an toàn hoặc truy cập được ủy quyền.
- **Không nhúng IP động của container vào image**. Dùng environment/Compose/DNS thay vì hard-code trong Dockerfile; khi cần pin đích, quản lý cấu hình phát hành tách biệt.
- **Giám sát logs IPv6 đầy đủ.** Parser/allowlist/metrics phải hiểu định dạng dấu hai chấm và IPv6 URL bracket, không giả định mọi IP là dotted decimal.
- **Kiểm tra egress** nếu container chứa credential/secrets. Việc bật IPv6 có thể tạo một đường outbound khác cần chính sách hạn chế tương đương IPv4.
- **Bảo vệ Docker Engine API.** Quyền tạo network/publish port có tác động bảo mật rộng; không mount Docker socket hay chạy privileged container chỉ để điều chỉnh mạng lab.

Nếu một image từ BuildKit được push lên registry và triển khai bằng Compose, IPv6 support **không phải chỉ là thuộc tính của image**. Image có thể dùng lại ở nhiều nơi; network, host, firewall và tiến trình listener được cấu hình khi build/deploy/runtime theo đúng phạm vi. Cần lưu cấu hình mạng cùng quy trình vận hành và kiểm tra sau mỗi thay đổi.

## 15. Bài tập tổng hợp và câu hỏi tự đánh giá

**Tình huống:** một team chạy Java API và Redis trong Docker Compose. IPv4 service-to-service hoạt động, nhưng một client IPv6 bên ngoài không gọi được API. Team bật `enable_ipv6: true`, thấy container có `fd...`, rồi kết luận đã hoàn tất. Kiểm tra lại, API chỉ bind `127.0.0.1` và host chưa có quy tắc publish IPv6 phù hợp. Hãy thiết kế lại phép kiểm tra và phương án triển khai.

### 15.1. Nhiệm vụ thực hành

| Bước | Minh chứng cần có | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Phân biệt `A` và `AAAA` trong DNS | Tên có cả hai record có bảo đảm server nghe cả hai family không? |
| 2 | Tạo `netlab-dual` và inspect IPAM | `--ipv6` và hai `--subnet` tác động gì? |
| 3 | Chạy `netlab-v4` và `netlab-v6` | Tại sao `0.0.0.0` khác `::`? |
| 4 | Dùng Python `AF_INET` và `AF_INET6` từ client | Vì sao phải ép family khi chẩn đoán? |
| 5 | Thử IPv6 tới server bind IPv4 | Vì sao container có IPv6 nhưng port vẫn `Connection refused`? |
| 6 | Kiểm tra `fe80::` và `fd...` | Link-local khác ULA/global như thế nào? |
| 7 | Kiểm tra host published port riêng | Vì sao server hoạt động trong bridge không bảo đảm host IPv6 vào được? |
| 8 | Viết Compose dual-stack và chạy tester | `enable_ipv6`/IPAM và tên service liên hệ thế nào? |
| 9 | Đề xuất cách truy cập Internet IPv6 | Cần route, gateway, NAT hoặc prefix global và firewall ra sao? |
| 10 | Viết checklist phát hành image/service | Vì sao image, network, DNS, socket listener và host policy phải kiểm tra riêng? |

### 15.2. Câu hỏi tự kiểm tra

- **Network có `EnableIPv6=true` có chứng minh ứng dụng lắng nghe IPv6 không?** Không. Network cấp khả năng địa chỉ; socket của ứng dụng phải hỗ trợ `AF_INET6`.
- **Bind `0.0.0.0` có nhận kết nối IPv6 không?** Không theo ý nghĩa socket IPv4; muốn IPv6 cần listener IPv6 thích hợp.
- **Bind `::` có chắc nhận IPv4 không?** Không. Phụ thuộc `IPV6_V6ONLY` và nền tảng; muốn rõ ràng hãy cấu hình hai family.
- **Tại sao hai container có thể liên lạc mà không dùng `-p`?** Cùng user-defined Docker network có kết nối nội bộ; `-p` phục vụ publish port tới host.
- **Nếu DNS trả AAAA nhưng IPv6 TCP không kết nối được, bước tiếp là gì?** Kiểm tra listener, IPv6Address/route, firewall và port của đích.
- **`fe80::` có nghĩa container đã có IPv6 Internet không?** Không. Link-local không chứng minh có prefix/routing đến Internet.
- **Dải ULA `fd...` có được định tuyến trực tiếp trên Internet không?** Không. Cần cơ chế định tuyến/translation phù hợp nếu đi ra hoặc nhận lưu lượng ngoài phạm vi nội bộ.
- **Chỉ sửa Dockerfile có bật IPv6 cho container không?** Không. Network/daemon/host được cấu hình ở pha triển khai, không phải chỉ từ Dockerfile.
- **Vì sao Docker Compose có `enable_ipv6` nhưng container cũ vẫn chạy theo network cũ?** Cấu trúc network cần được áp dụng bằng quy trình tạo/tái tạo network/endpoint thích hợp.
- **Nếu host có IPv6 public, có nên công khai mọi port container không?** Không. Chỉ publish dịch vụ cần thiết, áp dụng TLS, auth và firewall cho cả IPv4 lẫn IPv6.

**Kết luận:** Kết nối IPv4 hoặc IPv6 trong Docker chỉ hoạt động ổn định khi **network cấp địa chỉ đúng family, DNS hoặc địa chỉ đích đúng, ứng dụng lắng nghe đúng socket/port và đường route/firewall cho phép lưu lượng**. User-defined bridge và Compose có thể tạo dual-stack network; Docker Engine/host quyết định khả năng routing và publish. Phân tách rõ các lớp đó giúp bạn kiểm tra nhanh, triển khai có kiểm soát và tránh vô tình mở thêm bề mặt tấn công khi mở rộng hệ thống từ IPv4 sang IPv6.
