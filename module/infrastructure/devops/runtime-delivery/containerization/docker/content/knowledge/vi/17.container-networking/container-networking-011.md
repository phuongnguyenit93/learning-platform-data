# Khác biệt mạng khi chạy trực tiếp trên Linux và qua Docker Desktop

## 1. Tại sao cùng lệnh Docker nhưng mạng lại hành xử khác nhau?

Một ứng dụng chạy trong Docker có thể hoạt động bình thường trên Linux server nhưng khó truy cập khi developer chuyển sang Docker Desktop trên macOS hoặc Windows. Những hiện tượng thường gặp gồm:

- Container có IP dạng `172.18.x.x` nhưng máy developer không mở được địa chỉ đó.
- `curl http://localhost:8080` chạy được trên host, còn lệnh tương tự **bên trong container khác** báo `connection refused`.
- Trên Linux có interface `docker0`, nhưng macOS hoặc Windows host không thấy interface tương ứng.
- Container cần gọi dịch vụ chạy trên laptop; dùng `127.0.0.1` bên trong container lại kết nối sai đích.
- Bật VPN hay proxy khiến kết nối của Docker Desktop khác so với tiến trình chạy trực tiếp trên host.
- Chạy `--network host` trên Linux khác về giới hạn và khả năng hỗ trợ so với Docker Desktop.

Nguyên nhân cốt lõi: **Docker Engine chạy trực tiếp trên Linux** và **Docker Desktop chạy Linux containers trong một môi trường Linux được ảo hóa** có các ranh giới mạng khác nhau.

Trên Linux native, Docker Engine thường tạo bridge và network namespace trực tiếp trong kernel Linux của host. Trên Docker Desktop cho macOS/Windows, Linux containers hoạt động trong Linux VM hoặc môi trường Linux do Desktop quản lý; việc kết nối với host vật lý đi qua cơ chế chuyển tiếp mạng của Docker Desktop.

```mermaid
flowchart TB
    subgraph L["Linux host: Docker Engine native"]
      LH["Host network stack"]
      LB["Bridge docker0 / br-*"]
      LC["Container network namespace"]
      LH <--> LB
      LB <--> LC
    end
    subgraph D["Mac/Windows: Docker Desktop với Linux containers"]
      DH["Network stack của OS host"]
      DF["Docker Desktop port forwarding / networking backend"]
      subgraph VM["Linux VM / môi trường Linux của Desktop"]
        DB["Bridge network trong Linux"]
        DC["Container network namespace"]
        DB <--> DC
      end
      DH <--> DF
      DF <--> DB
    end
```

**Phạm vi:** Bài so sánh Docker Engine native trên Linux với Docker Desktop **ở chế độ chạy Linux containers** trên macOS/Windows. Docker Desktop cũng có mặt trên Linux và dùng cơ chế VM riêng trong một số cấu hình; Windows containers là chế độ khác, không được suy ra có cùng network stack với Linux containers.

## 2. Mô hình mạng: network namespace, bridge và port publishing

### 2.1. Docker Engine native trên Linux

Linux container thường có **network namespace** riêng, chứa interface mạng, IP, bảng route và không gian cổng riêng. Với mạng bridge, Docker thiết lập các kết nối ảo (thường qua veth pair) giữa container và bridge ở host.

```text
Linux host
├── Host network namespace
│   ├── eth0 / các interface vật lý hoặc VM
│   ├── docker0: default bridge (khi có cấu hình tương ứng)
│   └── br-...: user-defined bridge networks
└── Container A network namespace
    ├── lo: 127.0.0.1
    └── eth0: địa chỉ riêng trên Docker bridge
```

Các network namespace tách biệt với nhau. **`127.0.0.1` trong container là loopback của container**, không phải loopback host. Docker tạo route/NAT hoặc các quy tắc kết nối phù hợp để container đi ra mạng, để host kết nối với container qua port publishing và để container trên cùng user-defined network giao tiếp với nhau.

Trên Linux, host thường có thể nhìn thấy bridge và địa chỉ IP container, và trong nhiều cấu hình có route trực tiếp tới container IP. Tuy nhiên **khả năng truy cập trực tiếp còn phụ thuộc mạng, rootless Docker, firewall, cấu hình bridge, routing và chính sách bảo mật**; không được mặc định mọi Linux host đều cho phép truy cập container IP từ bất kỳ client nào.

### 2.2. Docker Desktop trên macOS/Windows

Docker Desktop cung cấp Docker Engine cho Linux containers bên trong một môi trường Linux riêng. Bridge, network namespace và IP container tồn tại **ở phía môi trường Linux này**, không nhất thiết hiển thị như interface/IP có thể truy cập trực tiếp trên hệ điều hành host.

Docker Desktop cung cấp cơ chế kết nối giữa mạng VM và host:

- Chuyển tiếp **cổng đã publish** từ host về container.
- Hỗ trợ container kết nối ra mạng theo cấu hình Docker Desktop, DNS/proxy và môi trường host.
- Cung cấp các tên DNS đặc biệt như `host.docker.internal` để container liên hệ tới host trong các trường hợp hỗ trợ.

Vì vậy, trên macOS/Windows, việc `docker network inspect` hiển thị `172.18.0.2` **không có nghĩa** browser của macOS/Windows có thể mở `http://172.18.0.2:8080`. Đường truy cập được hỗ trợ cho dịch vụ web thường là **publish cổng**, chẳng hạn `-p 127.0.0.1:8088:8080`, rồi mở `http://127.0.0.1:8088` trên host.

### 2.3. Bảng so sánh tổng quan

| Chủ đề | Docker Engine trực tiếp trên Linux | Docker Desktop với Linux containers |
|---|---|---|
| Nơi Docker Engine chạy | Linux host | Linux VM/môi trường Linux do Desktop quản lý |
| Nơi bridge network tồn tại | Trong kernel network stack của Linux host | Bên trong Linux VM/môi trường Linux của Desktop |
| Interface `docker0` trên OS host | Thường quan sát được với mạng bridge mặc định | Thường **không có** trên macOS/Windows host |
| IP private của container | Host Linux có thể route trực tiếp trong nhiều cấu hình | Thường **không route trực tiếp từ macOS/Windows host** |
| Host truy cập container web | Publish port hoặc kết nối trực tiếp khi network cho phép | **Publish port** là cách dùng điển hình |
| Container gọi dịch vụ ở host | Qua gateway/host networking hoặc địa chỉ host phù hợp | Thường dùng `host.docker.internal` |
| Port publishing | Quy tắc/chuyển tiếp được Engine tạo tại Linux host | Có thêm lớp chuyển tiếp giữa host OS và môi trường Linux |
| `--network host` | Dùng network namespace của Linux host | Phụ thuộc tính năng/phiên bản Desktop; không mặc nhiên giống host vật lý |
| VPN, firewall, proxy | Phụ thuộc cấu hình Linux host và daemon | Có thể ảnh hưởng cả host OS, Desktop backend và Linux VM |
| Chẩn đoán bridge/routing | Quan sát trực tiếp interface/rules Linux host | Cần phân biệt phía host OS và phía Linux VM |

Đây là mô hình khái quát. **Phiên bản Docker Engine/Desktop, backend ảo hóa, image store, rootless mode, host networking và cấu hình doanh nghiệp** có thể thay đổi hành vi chi tiết. Khi gặp lỗi, hãy kiểm tra hệ thống thực thay vì dựa vào quy tắc “Linux luôn X, Desktop luôn Y”.

## 3. Hiểu đúng bốn địa chỉ thường bị nhầm

Giả sử ứng dụng trong container lắng nghe cổng `8080`. Cần phân biệt bốn dạng địa chỉ:

| Địa chỉ / tên | Khi truy cập từ đâu? | Đang trỏ tới đâu? |
|---|---|---|
| `127.0.0.1:8080` trong container | Process trong **chính container đó** | Loopback của network namespace container |
| `127.0.0.1:8088` trên host, khi publish `127.0.0.1:8088:8080` | Trình duyệt/CLI trên host | Đầu vào port forwarding của Docker |
| `web:8080` trên user-defined Docker network | Container khác trên **cùng mạng có DNS service discovery** | Container/service mang alias `web` |
| `host.docker.internal:PORT` từ container | Container cần liên hệ dịch vụ host | Địa chỉ host mà cơ chế Docker/Desktop cung cấp |

Những chuỗi này **không thể thay thế tùy ý**. Trong đặc biệt:

- `localhost` bên trong container **không tự trỏ tới laptop**.
- `localhost` trong container A **không tự trỏ tới container B**, dù hai container nằm trên cùng một bridge network.
- `localhost` trên host có thể dùng để truy cập **host port đã publish**, không phải bất kỳ cổng nội bộ nào của container.
- `host.docker.internal` giúp gọi từ container về host; nó không phải tên DNS chung để container tìm container khác. Để container gọi container, hãy dùng **tên container/service trên mạng chung**.

### 3.1. Ứng dụng phải lắng nghe đúng interface

Ví dụ chạy HTTP server:

```bash
# Server trong container chỉ nghe loopback của container.
python -m http.server 8080 --bind 127.0.0.1

# Server trong container nghe trên tất cả interface IPv4 của container.
python -m http.server 8080 --bind 0.0.0.0
```

Nếu chỉ nghe `127.0.0.1` **bên trong container**, port publishing từ host tới địa chỉ mạng container có thể không kết nối được. Với ứng dụng web cần nhận kết nối từ bên ngoài container, thường cấu hình bind `0.0.0.0` hoặc đúng interface container cần thiết, **sau đó giới hạn phạm vi truy cập ở host port publish, network policy, firewall và ứng dụng**.

`0.0.0.0` ở đây chỉ là địa chỉ **bind listener**, không phải đích URL để người dùng truy cập. Và bind `0.0.0.0` **không tự publish cổng Docker**.

## 4. Port publishing: cách truy cập container từ host

Docker sử dụng tham số:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/tcp|udp]
--publish [HOST_IP:]HOST_PORT:CONTAINER_PORT[/tcp|udp]
```

Ví dụ:

```bash
# Chỉ publish cổng 8088 tới loopback IPv4 của host.
docker run --rm -p 127.0.0.1:8088:8080 IMAGE

# Không nêu HOST_IP: Docker dùng địa chỉ publish mặc định,
# thường khiến cổng có thể nghe trên nhiều interface host.
docker run --rm -p 8088:8080 IMAGE
```

`HOST_PORT` là cổng host; `CONTAINER_PORT` là cổng tiến trình container dùng. Nếu Docker Desktop đang chạy trên macOS/Windows, backend Desktop còn đóng vai trò chuyển tiếp từ host OS vào Linux VM. **Cách gọi `-p` vẫn tương tự**, nhưng đường đi mạng bên dưới khác nhau.

### 4.1. Vì sao `-p 8088:8080` không giống `EXPOSE 8080`?

`EXPOSE 8080` trong Dockerfile là **metadata** mô tả cổng ứng dụng dự kiến sử dụng. Nó không tự mở cổng trên host.

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

Muốn client trên host truy cập, phải publish bằng `-p` hoặc cơ chế mạng tương ứng. `-P` có thể publish các cổng được EXPOSE đến các host port do Docker chọn; khi đó cần kiểm tra `docker port` hoặc `docker inspect` để biết cổng thực tế. Tránh dùng `-P` nếu yêu cầu port mapping chính xác hoặc cần giới hạn phạm vi publish.

### 4.2. Kiểm tra cổng đã publish

```bash
docker ps
docker port TEN_CONTAINER
docker inspect TEN_CONTAINER --format '{{json .NetworkSettings.Ports}}'
```

Các lệnh đọc được cấu hình container còn tồn tại; thay `TEN_CONTAINER` bằng tên/ID thực. `docker port` cho biết ánh xạ host→container, nhưng không bảo đảm ứng dụng đang lắng nghe đúng hoặc firewall cho phép request tới nơi mong muốn.

### 4.3. Giới hạn bảo mật

`-p 8088:8080` có thể làm dịch vụ truy cập được từ nhiều interface host, tùy cấu hình Engine, IPv4/IPv6 và chính sách mạng. Để phát triển cục bộ, nên chủ động dùng `-p 127.0.0.1:8088:8080` nếu chỉ cần laptop truy cập.

Tuy nhiên loopback publishing không thay thế authentication và các lớp firewall. Môi trường remote daemon, Docker Desktop/WSL networking, reverse proxy hoặc phiên bản Engine có hành vi khác cần được kiểm tra khi đánh giá khả năng truy cập thực sự. **Không mặc định cổng publish sẽ an toàn chỉ vì chạy trong container.**

## 5. Thực hành tự chứa: một HTTP server, hai cách kết nối

Thực hành dùng image `python:3.13-alpine` làm HTTP server và `alpine:3.20` làm client. Không cần xây image hay cài thêm gói ứng dụng. Cần Docker Engine/CLI hoạt động và khả năng pull hai image nếu chúng chưa có ở local.

Mục tiêu:

1. Tạo **user-defined bridge network**.
2. Chạy HTTP server nghe `0.0.0.0:8080`.
3. Từ **host**, truy cập qua cổng publish `127.0.0.1:8088`.
4. Từ **container khác cùng network**, truy cập bằng tên `net-web:8080`.
5. Xem IP container và hiểu vì sao không nên dùng IP đó làm endpoint cố định.

Các lệnh nhiều dòng dưới đây dùng cú pháp tiếp dòng `\` của POSIX shell (Linux/macOS). Trong PowerShell, viết các lệnh `docker run` trên một dòng hoặc chuyển sang cách nối dòng PowerShell. Trên Windows, `curl` trong một số shell là alias; có thể dùng `curl.exe`.

### 5.1. Bước 1 — Tạo bridge network riêng

```bash
docker network create net-lab
docker network ls
docker network inspect net-lab
```

`net-lab` là **user-defined bridge network** của Docker Engine hiện tại. Network này có cơ chế DNS nội bộ để các container cùng mạng có thể tìm nhau bằng tên/alias. Đừng dùng lại tên đang phục vụ ứng dụng thật; nếu `net-lab` đã tồn tại và có container khác, chọn tên mới thay vì xóa nó.

Trên Linux native, Engine có thể tạo Linux bridge tương ứng, thường có tên kiểu `br-...`. Trên Docker Desktop với Linux containers, bridge tương ứng nằm **trong môi trường Linux của Docker Desktop**.

### 5.2. Bước 2 — Chạy web server và publish ra host loopback

```bash
docker run -d --name net-web \
  --network net-lab \
  -p 127.0.0.1:8088:8080 \
  python:3.13-alpine \
  sh -c 'printf "hello-from-container\n" > /tmp/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /tmp'
```

Trong ví dụ:

- HTTP server được chạy trên image Python và tiếp tục chạy foreground trong container; `-d` đưa container về chế độ detached.
- `exec python ...` cho shell chuyển thành tiến trình server chính, tránh giữ một lớp shell trung gian không cần thiết.
- Server nghe **container port 8080 trên tất cả interface IPv4 của container**.
- Host **port 8088** được publish tại `127.0.0.1` nhằm phục vụ thử nghiệm cục bộ.
- File HTML được tạo trong lớp ghi container, không phải dữ liệu bền vững. Xóa container sẽ xóa dữ liệu đó.

Kiểm tra:

```bash
docker ps --filter name=net-web
docker logs --tail 20 net-web
docker port net-web
```

Nếu `net-web` đã tồn tại hoặc host port 8088 bị dùng, Docker có thể báo lỗi. Kiểm tra tên/cổng trước khi thay đổi; không xóa container của ứng dụng khác.

### 5.3. Bước 3 — Từ host, truy cập qua port publishing

Thực hiện **trên host có Docker Desktop hoặc Linux host chạy Engine được kết nối**:

```bash
curl http://127.0.0.1:8088/
```

Kết quả kỳ vọng:

```text
hello-from-container
```

Trên Docker Engine native, Engine chuyển tiếp kết nối từ host port qua network Linux tới container. Trên Docker Desktop macOS/Windows, Docker Desktop chuyển tiếp kết nối từ host OS tới dịch vụ trong Linux VM/container.

**Nếu Docker CLI đang trỏ tới daemon từ xa**, `127.0.0.1:8088` của laptop **không tự chuyển tới máy remote**. Khi đó host port được publish ở phía daemon remote; cần dùng địa chỉ/đường truy cập thích hợp, hoặc SSH tunnel/reverse proxy được phép. Không mở dịch vụ công khai chỉ để làm thí nghiệm.

### 5.4. Bước 4 — Từ container khác, gọi tên dịch vụ

```bash
docker run --rm --network net-lab alpine:3.20 \
  wget -qO- http://net-web:8080/
```

Kết quả kỳ vọng cũng là:

```text
hello-from-container
```

Ở đây:

- Client và server cùng gắn vào `net-lab`.
- Docker DNS nội bộ giải quyết tên `net-web`.
- Client gọi **container port 8080**, không cần đi vòng qua host port 8088.
- Cách gọi này hoạt động theo cùng nguyên tắc trên Linux native và Docker Desktop.

Nếu client và server **không nằm trên cùng network** hoặc alias chưa được cấu hình, tên `net-web` có thể không được phân giải. Với Compose, nên gọi bằng tên **service** trên network chung, không hardcode IP container.

### 5.5. Bước 5 — Đọc IP container, không phụ thuộc vào IP đó

```bash
docker inspect net-web --format '{{json .NetworkSettings.Networks}}'
docker network inspect net-lab
```

Bạn có thể thấy một IP riêng của container như `172.18.0.2`, **chỉ để minh họa**. IP thật có thể khác giữa lần chạy, giữa máy, khi network được tạo lại hoặc container được kết nối lại.

Điểm quan trọng:

- Trên Linux native, host có thể route trực tiếp tới IP này trong nhiều cấu hình, nhưng đó không phải hợp đồng dịch vụ ổn định.
- Trên macOS/Windows Docker Desktop, host thường không thể route trực tiếp tới IP này. Sử dụng host port publish.
- Container khác trên cùng user-defined network nên dùng tên `net-web` thay vì IP.
- Client từ máy khác muốn truy cập service phải đi qua host/ingress được phép, không mặc định dùng IP bridge của container.

### 5.6. Bước 6 — Dọn tài nguyên lab

```bash
docker stop net-web
docker rm net-web
docker network rm net-lab
```

Chỉ chạy với container/network **do bạn vừa tạo cho lab**. Nếu `docker network rm` báo network vẫn đang được sử dụng, dùng `docker network inspect net-lab` để tìm container tham chiếu và xử lý theo đúng quyền; không ép xóa các tài nguyên khác.

## 6. Container cần gọi dịch vụ chạy trên host

Tình huống phổ biến: API trong container cần kết nối database, mock server hoặc debugger chạy trên laptop. Người mới thường đặt:

```text
DATABASE_URL=http://localhost:8765
```

Từ trong container, `localhost` trỏ tới **chính container**, không phải host. Giải pháp phụ thuộc môi trường:

### 6.1. Trên Docker Desktop: `host.docker.internal`

Docker Desktop cung cấp tên:

```text
host.docker.internal
```

để container tìm địa chỉ host phù hợp với cơ chế mạng Desktop. Ví dụ, nếu **host có một HTTP service thật sự đang chạy ở port 8765 và cho phép kết nối từ mạng Docker Desktop**, trong container có thể gọi:

```bash
docker run --rm alpine:3.20 \
  wget -qO- http://host.docker.internal:8765/
```

Lệnh chỉ thành công khi host service tồn tại, có listener trên địa chỉ phù hợp, không bị firewall chặn và Docker Desktop giải quyết được tên. Tên này **không tạo** HTTP server ở host.

`gateway.docker.internal` cũng có thể được Docker Desktop cung cấp để nhận diện gateway nội bộ. Hai tên không nên được coi là đồng nghĩa tuyệt đối trong mọi mạng và phiên bản; với bài toán container→host service, ưu tiên tên được Docker Desktop tài liệu hóa là `host.docker.internal`.

**Thận trọng:** một service chỉ bind `127.0.0.1` trên host có thể có hành vi truy cập khác với service bind trên interface mà Docker Desktop sử dụng, tùy backend và policy. Nếu không kết nối được, kiểm tra bind listener, Docker Desktop/VPN/firewall; không tự động thay bằng `0.0.0.0` trong môi trường có mạng không tin cậy khi chưa hạn chế truy cập.

### 6.2. Trên Docker Engine native Linux: `host-gateway`

Trên Docker Engine Linux hỗ trợ tính năng này, bạn có thể khai báo một ánh xạ tên host bằng `--add-host`:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.20 \
  cat /etc/hosts
```

Docker điền một địa chỉ gateway do daemon xác định cho chuỗi `host-gateway`. Ví dụ này chỉ đọc mapping, không cần host chạy HTTP server. Khi muốn gọi một service trên host, dùng:

```bash
# Chỉ chạy nếu host thật sự có service nghe ở port 8765.
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.20 \
  wget -qO- http://host.docker.internal:8765/
```

**Không mặc định** gateway IP luôn là `172.17.0.1`; nó có thể khác theo daemon, bridge/network và cấu hình `host-gateway`. Đặc biệt, nếu service host **chỉ lắng nghe 127.0.0.1**, kết nối tới địa chỉ gateway thường không tới được listener đó. Cần cấu hình host service và quyền mạng phù hợp, hoặc dùng một giải pháp tunnel/reverse proxy/host networking được quản trị.

### 6.3. Docker context từ xa

Khi Docker CLI điều khiển một Linux Engine trên server B, `host.docker.internal` (nếu được ánh xạ bằng host-gateway) nhắm tới **host của Docker daemon B**, không phải laptop A nơi bạn đang gõ lệnh.

Do đó câu hỏi đúng là: **“Dịch vụ cần gọi đang chạy trên máy nào?”**. Nếu là laptop A và container ở B, cần địa chỉ mạng/tunnel được phép, chứ không giải quyết chỉ bằng cách thêm tên `host.docker.internal`.

## 7. Mạng giữa các container: giống nhau nhiều hơn khác nhau

Nguyên tắc khuyến nghị trên cả hai môi trường là dùng **user-defined network** và tên service/container:

```bash
docker network create app-net

docker run -d --name service-a --network app-net alpine:3.20 sleep 600
docker run --rm --network app-net alpine:3.20 \
  sh -c 'cat /etc/resolv.conf'
```

Trong user-defined bridge network, Docker cung cấp cơ chế DNS nội bộ, thường thấy resolver của Docker ở `127.0.0.11` trong cấu hình container. Giá trị và đường đi DNS thực tế phụ thuộc mạng/phiên bản Engine; đừng hardcode `127.0.0.11` thành hostname ứng dụng hoặc tưởng đây là DNS công cộng.

Lưu ý:

- Những container cùng network có thể tìm nhau qua tên/alias khi Docker DNS hỗ trợ.
- Default `bridge` network và user-defined bridge có hành vi service discovery khác nhau; tạo mạng riêng là cách phổ biến để dùng container-name DNS.
- Port publishing **không bắt buộc** cho kết nối container→container trên cùng network. Publish chỉ cần khi người dùng/dịch vụ **ngoài network đó** cần truy cập theo đường đi phù hợp.
- Network alias không phải cơ chế authentication; một container khác được phép tham gia network có thể truy cập service nếu listener cho phép.
- Nếu nhiều container cùng dùng một alias, ứng dụng cần xử lý cách phân giải và cân bằng tải, không giả định IP luôn cố định.

**Dọn ví dụ riêng này:** container `service-a` phải được dừng/xóa trước khi xóa network `app-net`. Không áp dụng các lệnh xóa đó nếu bạn đã dùng tên cho workload thật.

## 8. Docker Compose: hành vi mạng nhất quán giữa Linux và Desktop

Compose thường tạo một **network mặc định cho project**, cho phép các service tìm nhau bằng tên service.

Ví dụ `compose.yaml`:

```yaml
services:
  web:
    image: python:3.13-alpine
    command:
      - sh
      - -c
      - "printf 'compose-ok\\n' > /tmp/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /tmp"
    ports:
      - "127.0.0.1:8088:8080"

  client:
    image: alpine:3.20
    command: ["sleep", "3600"]
    depends_on:
      - web
```

Chạy trong thư mục chứa file:

```bash
docker compose up -d
docker compose ps
docker compose exec client wget -qO- http://web:8080/
curl http://127.0.0.1:8088/
```

Hai cách gọi trả về `compose-ok` khi ứng dụng đã sẵn sàng:

1. `client` → `web:8080` sử dụng **DNS service name** trong project network.
2. Host → `127.0.0.1:8088` sử dụng **published port**.

Điểm giống nhau trên Linux và Desktop là **cách cấu hình Compose** và tên service dùng giữa container. Điểm khác là **bridge thực sự nằm ở đâu, host port được chuyển tiếp bằng cơ chế nào và liệu host OS route được container IP hay không**.

`depends_on` ở dạng đơn giản giúp sắp xếp việc start service, **không tự bảo đảm HTTP server đã sẵn sàng nhận request**. Nếu `wget` thất bại do race startup, kiểm tra log/readiness rồi thử lại; với ứng dụng thật cần healthcheck và điều kiện phụ thuộc phù hợp.

Khi xong lab:

```bash
docker compose down
```

Chỉ chạy trong đúng project Compose vừa tạo cho bài học. Không dùng `docker compose down` trên một project đang chạy workload khác.

## 9. Chế độ network của container: bridge, host, none

### 9.1. Bridge

`bridge` là lựa chọn thường gặp cho dịch vụ độc lập network namespace. Dùng user-defined bridge để có DNS nội bộ, kiểm soát network membership và kết nối container→container.

```bash
docker network ls
docker network inspect bridge
docker network inspect net-lab
```

`net-lab` chỉ tồn tại sau khi bạn tạo và trước khi dọn lab. Trên Linux, `docker network inspect` cho biết cấu hình Docker network, còn công cụ host như `ip addr` và `ip route` có thể giúp kiểm tra Linux bridge/veth. Trên Desktop, các interface của bridge nằm trong môi trường Linux VM, nên macOS/Windows host không có cùng góc nhìn.

### 9.2. Host networking

Trên **Docker Engine Linux native**, `--network host` khiến container dùng network namespace của **Linux host**:

```bash
# Ví dụ cú pháp: container dùng mạng host Linux, không cần -p.
docker run --rm --network host alpine:3.20 \
  sh -c 'cat /etc/resolv.conf'
```

Vì không còn mạng bridge tách riêng cho container theo cách này, các cổng mà tiến trình mở có thể chiếm trực tiếp cổng trên host. `-p`/`--publish` không có ý nghĩa như khi dùng bridge và thường bị bỏ qua/cảnh báo nếu kết hợp với `--network host`.

**Giới hạn và rủi ro:** cổng dễ xung đột với process host, giảm cô lập network và có thể làm mở bề mặt tiếp xúc với dịch vụ nội bộ. Không chọn host mode chỉ để sửa lỗi một dòng `curl`. Network mode không thay thế quyền ứng dụng hoặc firewall.

Trên **Docker Desktop**, hỗ trợ host networking phụ thuộc phiên bản và cấu hình. Một số phiên bản Docker Desktop mới cung cấp tính năng host networking **cần bật rõ** và hoạt động chủ yếu ở lớp TCP/UDP; không được coi nó hoàn toàn tương đương việc container chia sẻ mọi interface/địa chỉ mạng vật lý của macOS/Windows host. Hãy xem tùy chọn và giới hạn trên phiên bản Docker Desktop đang dùng trước khi dựa vào host networking.

### 9.3. None

`--network none` chủ động không gắn container vào mạng Docker thông thường:

```bash
docker run --rm --network none alpine:3.20 \
  sh -c 'cat /etc/resolv.conf; cat /proc/net/route'
```

Phù hợp cho một số tác vụ không cần network hoặc kiểm thử phụ thuộc ngầm. Nó không tự tạo một sandbox bảo mật hoàn chỉnh: container vẫn cần kiểm soát quyền, mounts, capabilities và dữ liệu đầu vào.

## 10. Linux native: cần quan sát routing và firewall ở host

Với Docker Engine trực tiếp trên Linux, có thể quan sát:

```bash
# Chỉ thực hiện trên Linux host có các công cụ tương ứng.
ip addr
ip route
docker network ls
docker network inspect bridge
```

Một hệ thống phổ biến có:

- Bridge mặc định `docker0`, thường gắn với default bridge network.
- Các bridge riêng cho user-defined networks, thường có tên `br-...`.
- Veth interfaces, routing và những quy tắc chuyển tiếp/masquerade do Docker Engine thiết lập.
- Cơ chế firewall/NAT hiện có: `iptables`, `nftables` hoặc backend khác tùy phiên bản/cấu hình.

**Không nên đưa một quy tắc firewall mẫu vào production mà không hiểu các chain Docker quản lý.** Docker có thể điều chỉnh firewall, và công cụ firewall của host cũng có thể ảnh hưởng hoặc xung đột. Trên một số cấu hình, việc publish port có thể làm traffic đi qua đường xử lý khác với rule firewall input thông thường.

Nếu cần policy truy cập nghiêm ngặt, làm việc với cơ chế firewall được hỗ trợ của Docker và hệ điều hành, kiểm tra từ **máy bên ngoài**, không chỉ từ `localhost`. `docker port` chứng minh cấu hình mapping, không chứng minh firewall đã chặn hoặc cho phép đúng như thiết kế.

## 11. Docker Desktop: lớp mạng VM, DNS, proxy và VPN

### 11.1. Không thấy `docker0` trên macOS/Windows không phải lỗi

Trên macOS/Windows, Linux bridge và network namespace không nằm trực tiếp trong kernel của host OS. Vì vậy việc không tìm thấy interface `docker0` ở macOS/Windows là bình thường.

Nếu `docker network inspect` có subnet nội bộ, nó phản ánh mạng Docker bên trong Engine; không có nghĩa OS host đã có route trực tiếp tới subnet này. **Đừng tự thêm static route tới container IP chỉ vì một hướng dẫn Linux native làm như vậy**. Docker Desktop có cơ chế chuyển tiếp được hỗ trợ và các subnet có thể thay đổi.

### 11.2. DNS và việc truy cập mạng ngoài

Container có thể dùng DNS do Docker cung cấp/chuyển tiếp; Docker Desktop phải phối hợp với DNS và mạng của OS host hoặc môi trường Linux. Khi DNS không hoạt động, cần phân biệt:

- Tên **service Docker** không phân giải: có thể do hai container khác network hoặc alias sai.
- Tên **host.docker.internal** không phân giải: có thể do phiên bản/backend/Engine khác hoặc cấu hình DNS.
- Tên **Internet/corporate domain** không phân giải: có thể do DNS host, VPN, proxy hoặc chính sách doanh nghiệp.
- DNS phân giải thành công nhưng kết nối TCP thất bại: nguyên nhân có thể là firewall, proxy, server không nghe hoặc route.

Đọc cấu hình từ bên trong container:

```bash
docker run --rm alpine:3.20 cat /etc/resolv.conf
docker run --rm alpine:3.20 cat /etc/hosts
```

Không nên mặc định địa chỉ nameserver nhìn thấy từ container là DNS server vật lý cuối cùng. Một resolver nội bộ có thể forward query qua backend và nhận kết quả phụ thuộc VPN/split DNS.

### 11.3. Proxy và VPN

Docker Desktop có những cơ chế tích hợp với proxy/VPN của host. Một số mạng công ty giới hạn traffic từ VM hoặc yêu cầu cấu hình proxy riêng cho build, pull image và runtime request. Ba luồng này có thể có đường đi khác nhau:

1. **Docker CLI/registry:** `docker pull`/`push` tương tác qua daemon/registry.
2. **BuildKit:** bước `RUN` trong build có thể tải dependency theo cấu hình builder/proxy của môi trường build.
3. **Container runtime:** ứng dụng trong container đi ra mạng theo network mode và biến cấu hình runtime.

Do đó, `docker pull` thành công **không chứng minh** `curl` từ ứng dụng trong container sẽ tới mọi domain. Ngược lại, container có Internet nhưng build fail có thể do builder/proxy khác.

Trên Windows dùng WSL2 backend, có thể tồn tại thêm sự tương tác giữa Windows host, WSL distro và môi trường Docker Desktop. Hãy phân biệt nơi lệnh chạy, địa chỉ localhost của môi trường đó và Docker context đang chọn. Không coi mọi WSL distro là một Docker Engine độc lập khi chúng đang dùng Docker Desktop integration.

## 12. Quan sát và xử lý lỗi theo từng chặng kết nối

Hãy xác định request đi theo đường nào trước khi debug:

```mermaid
flowchart TD
    A{"Client ở đâu?"}
    A -->|"Host OS"| B["Host -> published port"]
    A -->|"Container cùng network"| C["Tên service -> container port"]
    A -->|"Container gọi host"| D["host.docker.internal / host gateway"]
    A -->|"Container gọi Internet"| E["Container DNS / route / proxy"]
    B --> F{"Listener có bind đúng không?"}
    C --> G{"Chung Docker network + DNS?"}
    D --> H{"Dịch vụ host đang nghe ở interface nào?"}
    E --> I{"DNS, VPN, NAT, firewall?"}
```

### 12.1. Bảng lỗi và nguyên nhân thường gặp

| Triệu chứng | Nguồn lỗi có thể | Cách xác minh |
|---|---|---|
| Host gọi `127.0.0.1:8088` báo refused | Container không chạy, publish sai, ứng dụng chưa nghe hoặc bind loopback trong container | `docker ps`, `docker port`, logs, kiểm tra listener |
| Host Desktop không gọi được `172.18.x.x` | IP bridge nằm trong Linux VM | Dùng host port publish, không lấy IP bridge làm public endpoint |
| Container A gọi `localhost:8080` không đến B | Loopback của A, không phải B | Dùng `http://B:8080` trên network chung |
| Container không phân giải được tên `web` | Hai container khác network hoặc service/alias sai | `docker network inspect`, `docker compose ps` |
| Container gọi `host.docker.internal` lỗi trên Linux native | Chưa có mapping phù hợp | Dùng `--add-host=host.docker.internal:host-gateway` khi Engine hỗ trợ |
| Mapping host-gateway có IP nhưng host service refused | Service chỉ bind `127.0.0.1` hoặc firewall cấm gateway traffic | Kiểm tra host listener/interface/firewall |
| Docker Desktop host publish hoạt động, máy khác không truy cập | Host port chỉ bind loopback hoặc firewall/VPN chặn | Xem `docker port`, OS firewall và kiểm thử từ client được phép |
| `EXPOSE 8080` nhưng không thấy host port | EXPOSE là metadata, chưa publish | Dùng `-p` hoặc Compose `ports` |
| Publish cổng báo `port is already allocated` | Host port đang có process/container chiếm | `docker ps`, công cụ xem listener của OS host; đổi port lab |
| `--network host` không giống Linux native trên Desktop | Desktop host networking không bật hoặc có giới hạn lớp mạng | Xem phiên bản/tùy chọn Desktop; dùng bridge + publish nếu đủ |
| Container ra Internet không được dù host có mạng | DNS/proxy/VPN/route hoặc policy khác ở VM/container | Kiểm tra DNS, cấu hình Docker Desktop, mạng runtime |
| `docker pull` được nhưng `RUN apk add` lỗi | Builder network/proxy khác đường của pull | Kiểm tra BuildKit build log, resolver/proxy và registry đích |
| Linux host không thấy bridge `docker0` | Docker rootless/backend khác, network chưa tạo hoặc chạy Desktop VM | Kiểm tra Docker context, driver và Engine thật |
| Cùng image chạy trên Linux và Desktop nhưng IP khác | Subnet của Docker network khác nhau | Dùng DNS service name/port mapping, không hardcode container IP |
| Container service chỉ nghe `127.0.0.1` | Listener không nhận traffic từ network interface container | Bind đúng interface container và giới hạn truy cập ở tầng publish/firewall |
| Remote context build/run thành công nhưng laptop localhost lỗi | Published port nằm ở host Docker daemon từ xa | Dùng địa chỉ remote/tunnel được cho phép |

### 12.2. Bộ lệnh chẩn đoán read-only

```bash
# Xác định đang điều khiển daemon nào.
docker context show
docker info --format 'Name={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'

# Xem network và container của Engine.
docker network ls
docker network inspect bridge
docker ps -a

# Khi đã biết tên container còn tồn tại:
docker port TEN_CONTAINER
docker inspect TEN_CONTAINER --format '{{json .NetworkSettings}}'
docker logs TEN_CONTAINER

# Kiểm tra DNS/hosts bên trong một container thử nghiệm.
docker run --rm alpine:3.20 cat /etc/resolv.conf
docker run --rm alpine:3.20 cat /etc/hosts
```

`TEN_CONTAINER` là placeholder. Phân biệt network config (Docker) với trạng thái listener (ứng dụng) và kết quả request từ **đúng vị trí của client**. Đọc cấu hình mà không chạy probe có thể chưa đủ để chứng minh kết nối end-to-end.

### 12.3. Checklist debug theo thứ tự

1. Xác định request chạy **trong container, trên host OS hay trên máy khác**.
2. Xác định Docker context và daemon/host thật sự.
3. Kiểm tra process của ứng dụng, cổng và địa chỉ bind.
4. Nếu client ở host: kiểm tra `-p`/Compose `ports`, host IP và firewall.
5. Nếu client là container khác: kiểm tra network membership và DNS service name.
6. Nếu client trong container gọi host: kiểm tra `host.docker.internal`/host-gateway và listener phía host.
7. Nếu lỗi Internet/domain: tách DNS, proxy, VPN và routing.
8. Đối chiếu Linux native với Desktop theo lớp mạng, không so sánh IP bridge một cách tuyệt đối.

## 13. Bảo mật mạng khi chuyển từ Linux sang Docker Desktop

### 13.1. Publish cổng ít nhất cần thiết

Để ứng dụng chỉ phục vụ trên máy developer:

```bash
docker run --rm -p 127.0.0.1:8088:8080 IMAGE
```

Lệnh giả định image có server nghe `8080`. Khi cần truy cập từ bên ngoài, hãy thiết kế host binding, TLS, authentication, reverse proxy và firewall rõ ràng, thay vì bỏ `127.0.0.1` một cách tùy tiện.

Trong môi trường nhiều user hoặc có malware trên host, loopback không phải ranh giới bảo mật duy nhất. Container hoặc tiến trình được cấp quyền thích hợp có thể truy cập các dịch vụ trên loopback host; cần chính sách bảo vệ ở tầng ứng dụng.

### 13.2. Không coi bridge network là ranh giới tin cậy tuyệt đối

User-defined network giúp giới hạn kết nối và tạo service discovery, nhưng không thay authentication. Container trên cùng mạng có thể giao tiếp với dịch vụ mà không cần đi qua port publish. Việc không publish một database port trên host **giảm bề mặt truy cập từ bên ngoài Docker network**, nhưng ứng dụng khác trên cùng network vẫn có thể kết nối.

Đối với production, tách network theo nhu cầu, chạy ứng dụng ít đặc quyền, giữ secrets ngoài image, cập nhật bản vá và triển khai chính sách network của hạ tầng. Với Docker Desktop, chú ý thêm quyền truy cập Docker socket, filesystem sharing và ứng dụng được cấp quyền sử dụng Docker Engine.

### 13.3. Không dùng host networking làm “bản vá” mặc định

Host network có thể giúp một số workload đặc biệt, nhưng có rủi ro xung đột port và giảm cô lập network. Nó cũng có giới hạn trên Docker Desktop. Ưu tiên **user-defined bridge + service DNS + published port chính xác** khi chỉ cần web/API hoặc giao tiếp container thông thường.

### 13.4. Đánh giá từ vị trí của client thật

Một URL mở được trên laptop chưa chứng minh người dùng từ mạng LAN, VPN hoặc Internet truy cập được; điều ngược lại cũng đúng. Khi đánh giá bảo mật, kiểm tra từ **nguồn kết nối dự kiến** và ghi nhận interface host, firewall, reverse proxy và network policy đang áp dụng.

## 14. Khi nào phải thay đổi cách triển khai?

| Nhu cầu | Trên Linux native | Trên Docker Desktop | Khuyến nghị |
|---|---|---|---|
| Developer mở web app | Publish `127.0.0.1:8088:8080` | Cùng cú pháp, qua Desktop port forward | Dùng published port, không phụ thuộc container IP |
| Service A gọi service B | User-defined bridge + DNS | User-defined bridge + DNS trong VM | Dùng tên service và container port |
| Container gọi mock API ở host | Gateway/host address hoặc host network tùy thiết kế | `host.docker.internal` khi hỗ trợ | Kiểm tra host listener và policy |
| Debug container IP trực tiếp từ host | Có thể được khi route/firewall cho phép | Thường không truy cập trực tiếp | Ưu tiên published port hoặc debug từ container cùng mạng |
| Gọi Internet qua VPN | Kernel/Linux host DNS/routing/policy | Host VPN + Desktop backend/VM | Xác minh DNS/proxy riêng theo môi trường |
| Cần host network cho workload đặc biệt | Host network namespace của Linux host | Phải kiểm tra tính năng/giới hạn Desktop | Không giả định hành vi giống hệt |
| Triển khai lên server remote | Host port là của server | Không liên quan localhost của laptop | Dùng endpoint remote/tunnel hợp lệ |
| Kết nối từ laptop tới service DB trong container | Publish host port có kiểm soát | Publish host port có kiểm soát | Không publish DB ra mọi interface nếu không cần |

Trong hệ thống có Dockerfile, BuildKit, Compose và registry, nguyên tắc mạng vẫn phải đi cùng lựa chọn **Docker context** và kiến trúc hạ tầng đích. Một image có thể giống nhau giữa developer và production, nhưng kết nối phụ thuộc network namespace, host/VM, firewall và cách publish port.

## 15. Câu hỏi tự kiểm tra

1. Trên Linux native, `docker0` thường nằm ở đâu? Vì sao không thấy interface này trên macOS/Windows host khi dùng Docker Desktop?
2. IP container `172.18.0.2` từ `docker inspect` có phải endpoint ổn định, có thể truy cập trực tiếp trên mọi host không?
3. Vì sao `curl http://localhost:8080` từ container A không kết nối tới container B, dù B cùng mạng?
4. Sự khác biệt giữa server bind `127.0.0.1` và `0.0.0.0` **bên trong container** khi cần nhận traffic từ host port publish là gì?
5. `EXPOSE 8080` có tự mở host port không? `-p 127.0.0.1:8088:8080` làm gì?
6. Vì sao hai container trên cùng user-defined bridge nên gọi nhau bằng tên service thay vì IP nội bộ?
7. Trên Docker Desktop, `host.docker.internal` dùng để kết nối tới đâu? Nó có thay cho DNS service Docker không?
8. Trên Docker Engine Linux, `--add-host=host.docker.internal:host-gateway` giải quyết việc gì? Vì sao vẫn có thể không gọi được service host chỉ bind loopback?
9. Khi Docker CLI dùng remote context, `127.0.0.1` trên laptop có tự trỏ tới published port của remote daemon không?
10. Tại sao `--network host` trên Docker Desktop không nên được coi hoàn toàn giống host networking trực tiếp trên Linux?
11. Vì sao `docker pull` thành công không chứng minh bước `RUN` của BuildKit hoặc app trong container có Internet?
12. Nếu host mở `127.0.0.1:8088` được nhưng máy ngoài LAN không mở được, hãy nêu ít nhất ba yếu tố cần kiểm tra.
13. Vì sao không nên publish database ra `0.0.0.0` chỉ để tiện debug?
14. Trong Compose, `client` nên gọi `web:8080` hay `localhost:8088`? Trường hợp nào dùng địa chỉ thứ hai?
15. Khi chuyển từ Docker Desktop lên Linux production, những dữ liệu cấu hình mạng nào cần kiểm tra lại thay vì hardcode?

### Gợi ý đối chiếu

- **Câu 1–2:** Bridge/network namespace ở Linux kernel chạy Engine; Docker Desktop có Linux VM. Container IP không phải public endpoint cố định.
- **Câu 3–5:** Localhost theo namespace; ứng dụng nên nghe interface container cần thiết. EXPOSE là metadata, còn `-p` tạo đường truy cập host port.
- **Câu 6–8:** Service DNS giải quyết container→container; `host.docker.internal` hoặc host-gateway phục vụ container→host và còn phụ thuộc listener/firewall.
- **Câu 9–11:** Remote context và Docker Desktop có lớp mạng riêng; host networking có điều kiện và build/runtime/pull là các luồng mạng khác nhau.
- **Câu 12–15:** Phải kiểm tra host binding, firewall, VPN và client location; chỉ mở cổng cần thiết. Container Compose gọi service bằng service name và container port.

**Kết luận:** Sự khác biệt lớn nhất không nằm ở cú pháp Docker CLI mà nằm ở **ranh giới của Linux network namespace và vị trí Docker Engine**. Trên Linux native, bridge/routing thuộc host Linux; trên Docker Desktop, chúng chủ yếu nằm trong môi trường Linux được ảo hóa và host truy cập container qua cơ chế chuyển tiếp. Khi dùng đúng tên service, port publishing, `host.docker.internal` hoặc gateway phù hợp, đồng thời kiểm tra listener, DNS, firewall và Docker context, nhóm phát triển có thể chuyển ứng dụng giữa laptop và server Linux mà không phụ thuộc những giả định sai về `localhost` hay IP nội bộ của container.
