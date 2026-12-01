# Kết nối từ container tới dịch vụ trên máy chủ và khác biệt nền tảng

Bạn chạy PostgreSQL hoặc một HTTP API trực tiếp trên laptop, còn ứng dụng khách nằm trong Docker container. Trên máy chủ, `curl http://localhost:8765` hoạt động, nhưng bên trong container lại báo `Connection refused` khi gọi cùng địa chỉ. Bạn thử đổi sang `172.17.0.1` và kết nối được trên một máy Linux; sang Docker Desktop trên Windows thì địa chỉ này không còn đúng. Một đồng nghiệp dùng `host.docker.internal`, nhưng trên Docker Engine Linux tên đó lại không phân giải nếu chưa cấu hình.

Những tình huống này đều xoay quanh một câu hỏi: **“host” là máy nào và container nhìn thấy địa chỉ mạng nào của máy đó?** Docker tách network namespace của container khỏi máy chạy Docker Engine, còn Docker Desktop thường đặt Engine trong một Linux VM. Vì thế, cách container truy cập dịch vụ trên host khác với cách host truy cập cổng đã publish của container, và khác nhau giữa Linux, macOS, Windows, WSL2 và daemon từ xa.

Bài thuộc chương **Cổng và kết nối** trong module Docker. Trọng tâm là xây dựng đường đi **container → dịch vụ trên máy chủ** có thể dự đoán, kiểm tra được và an toàn, đồng thời phân biệt Docker CLI, Docker daemon, cổng lắng nghe của server, hostname đặc biệt, gateway và chính sách firewall.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `localhost` hoặc `127.0.0.1` bên trong container **không phải** loopback của host trong chế độ bridge thông thường.
2. Sử dụng `host.docker.internal` trên Docker Desktop khi môi trường hỗ trợ, và `--add-host host.docker.internal=host-gateway` trên Docker Engine Linux phù hợp.
3. Phân biệt địa chỉ host, địa chỉ gateway của bridge, IP của container, địa chỉ DNS và sự khác nhau giữa đường đi container → host với host → container.
4. Biết vì sao server chỉ lắng nghe `127.0.0.1` trên Linux host thường không nhận request từ container qua bridge gateway, và cách giới hạn bề mặt phơi lộ khi điều chỉnh listener.
5. Viết cấu hình Docker Compose với `extra_hosts`, lựa chọn địa chỉ endpoint phù hợp và không lạm dụng `ports`.
6. Hiểu tính đặc thù của Docker Desktop, WSL2, Docker Engine native Linux, `--network host`, remote Docker daemon và rootless networking.
7. Điều tra lỗi DNS, TCP, TLS, proxy và firewall bằng phép thử chạy **từ chính container nguồn**.
8. Thiết kế kết nối phát triển cục bộ và triển khai production sao cho có ranh giới mạng, quyền truy cập và bằng chứng kiểm chứng rõ ràng.

## 1. Trước hết cần xác định “host” nào

Trong tài liệu Docker, từ **host** đôi khi chỉ máy đang chạy Docker Engine/daemon, đôi khi là hệ điều hành người dùng của Docker Desktop, còn người dùng có thể nghĩ đến máy đang gõ lệnh Docker CLI. Ba nơi này **không luôn trùng nhau**.

| Thành phần | Vai trò | Có nhất thiết cùng máy? |
| --- | --- | --- |
| **Docker CLI** | Gửi lệnh `docker run`, `docker ps` hoặc `docker compose` | Không; CLI có thể kết nối daemon từ xa |
| **Docker Engine/daemon** | Tạo container, network, endpoint và quản lý image | Có thể chạy trên Linux host, Linux VM hoặc server từ xa |
| **Container** | Chạy process và có network namespace riêng | Thường chạy trong môi trường của daemon |
| **Dịch vụ trên host** | API/database/server mà container cần gọi | Có thể nằm trên Linux host, macOS/Windows host, trong WSL hoặc máy hoàn toàn khác |

Ví dụ: laptop Windows chạy Docker Desktop với WSL2 backend. Bạn mở PowerShell gọi Docker CLI; Linux container thực tế chạy qua Engine của Docker Desktop, không phải một tiến trình có cùng network namespace với PowerShell. Khi container gọi `localhost`, request quay về chính container, **không quay về PowerShell**.

```mermaid
flowchart LR
    C["Docker CLI trên máy phát triển"] --> E["Docker Engine / Docker Desktop backend"]
    E --> A["Container app<br/>network namespace riêng"]
    A -->|"TCP/HTTP tới host address"| H["Dịch vụ host:8765"]
    A -->|"127.0.0.1:8765"| L["Loopback của container"]
```

Trước khi chẩn đoán, kiểm tra nơi Docker đang trỏ tới:

```bash
docker context show
docker context ls
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}}'
```

Nếu shell có biến `DOCKER_HOST` hoặc ứng dụng đang dùng context đặc biệt, hãy kiểm tra cấu hình tương ứng. Không giả định context tên `default` luôn là Docker Engine local trên laptop.

### Trường hợp quan trọng: Docker daemon từ xa

Nếu CLI điều khiển Docker Engine trên một server Linux khác, `host-gateway` là khái niệm của **daemon/server đó**, không phải đường quay về laptop đang chạy CLI. Dịch vụ chạy trên laptop phải được công bố qua địa chỉ mà server thực sự truy cập được, hoặc thông qua VPN/SSH tunnel/reverse proxy được quản lý. Không mong đợi `host.docker.internal` tự tạo kênh mạng từ server về máy CLI.

## 2. Vì sao `localhost` trong container không gọi được host?

Trong chế độ bridge thông thường, container có network namespace riêng với interface loopback `lo`, interface nối Docker network và các route tương ứng.

```text
Host Linux                             Container (bridge)
------------------------------         ------------------------------
lo: 127.0.0.1                         lo: 127.0.0.1
bridge gateway: 172.x.y.1             eth0: 172.x.y.z
host service: :8765                   application: TCP client
```

Dải IP minh họa không phải địa chỉ cố định của Docker. Khi container gọi:

```text
http://127.0.0.1:8765
http://localhost:8765
```

request được gửi đến **loopback trong namespace của container**. Nếu không có process trong container ấy lắng nghe cổng 8765, lỗi thường là `Connection refused`. Server trên host có thể vẫn hoạt động bình thường.

Ngược lại, khi host chạy:

```bash
curl http://127.0.0.1:8765/
```

lệnh này kiểm tra loopback **của host nơi curl chạy**, không chứng minh container đi tới địa chỉ host từ bridge được.

### “Localhost của ứng dụng” còn có nhiều nghĩa

- **Ứng dụng trong cùng một container:** gọi `localhost` có thể đúng nếu server và client thực sự cùng network namespace.
- **Hai container khác nhau trên user-defined bridge:** gọi nhau bằng tên service/container và **container port**, không dùng `localhost` của container gọi.
- **Container gọi server trên host:** phải dùng địa chỉ/hostname có khả năng tiếp cận host từ container.
- **Container dùng host networking:** có hành vi loopback khác, cần xem phần `--network host` phía dưới.

**Quy tắc nền tảng:** luôn xác định process đích thực sự chạy ở namespace/máy nào trước khi chọn hostname.

## 3. Phân biệt container → host và host → container

Đây là hai hướng kết nối thường bị đánh đồng:

```mermaid
flowchart TB
    HOST["Host OS: server :8765"] <-->|"Hai hướng cần địa chỉ và listener phù hợp"| CON["Container: client"]
    OUT["Container gọi host"] --> HS["host.docker.internal:8765 hoặc gateway IP:8765"]
    IN["Host gọi container"] --> PUB["-p 127.0.0.1:8080:80 nếu publish"]
```

| Luồng | Ví dụ | Có cần `docker run -p` cho chiều đó? |
| --- | --- | --- |
| **Container → dịch vụ host** | Container gọi một API host ở cổng 8765 | **Không**; cần host address, listener và firewall phù hợp |
| **Host → ứng dụng container** | Trình duyệt host truy cập `127.0.0.1:8080` được map đến cổng 80 container | Thường **có `-p`** khi dùng bridge và muốn truy cập qua host |
| **Container A → container B** cùng Docker network | `http://api:8080` | **Không**; dùng container port và DNS nội bộ |
| **Container → Internet** | `https://example.org` | **Không**; phụ thuộc outbound routing/DNS/firewall |
| **Container → máy khác trên LAN** | `http://192.0.2.50:8765` | Không; cần route, ACL và listener của máy kia |

Trong Dockerfile, `EXPOSE 8765` là metadata mô tả cổng dự kiến của image, **không mở cổng host** và không giúp container kết nối tới host.

Nếu bạn chỉ cần ứng dụng trong container gọi PostgreSQL đang chạy trực tiếp trên host, lệnh `-p 5432:5432` trên container **không phải giải pháp**. Publish một cổng vốn là thao tác đặt đường **host → container**.

## 4. Docker Desktop: `host.docker.internal`

Trên Docker Desktop, Docker cung cấp hostname đặc biệt:

```text
host.docker.internal
```

Hostname này được Desktop phân giải thành địa chỉ nội bộ để container truy cập các dịch vụ trên **host OS mà Docker Desktop phục vụ**, không cần hardcode một địa chỉ Docker bridge như `172.17.0.1`.

Ví dụ khi host có HTTP server trên cổng 8765:

```bash
docker run --rm alpine:3.21 \
  wget -qO- http://host.docker.internal:8765/
```

Nếu server đang lắng nghe đúng cổng, host firewall cho phép và môi trường Desktop hỗ trợ, lệnh có thể in phản hồi HTTP của server.

Docker Desktop cũng có tên:

```text
gateway.docker.internal
```

Theo Docker Desktop, `gateway.docker.internal` trỏ đến **gateway của Docker VM**, còn `host.docker.internal` trỏ tới đường địa chỉ host dành cho kết nối container → host. Chúng **không phải hai tên luôn có cùng ý nghĩa**; ưu tiên `host.docker.internal` khi đích là dịch vụ chạy trên host.

### Vì sao cách này quan trọng trên macOS và Windows?

Docker Desktop trên macOS/Windows thường sử dụng Linux VM và một lớp kết nối mạng giữa VM, container và host OS. Địa chỉ bridge thấy trong container có thể chỉ thuộc VM. Vì vậy:

- `172.17.0.1` có thể là gateway trong **Linux VM**, không phải địa chỉ trực tiếp của macOS/Windows host.
- Cách tìm “default gateway” bên trong container **không phải lúc nào cũng tìm ra IP host OS**.
- `host.docker.internal` là lựa chọn được Docker Desktop tài liệu hóa cho mục đích gọi dịch vụ host.

**Điều kiện vẫn phải kiểm tra:** process host có chạy và lắng nghe đúng cổng không, firewall/VPN/proxy có ngăn request không, và bạn có đang thực sự dùng Docker Desktop thay vì một daemon Linux riêng hoặc từ xa không?

## 5. Docker Engine Linux: `host-gateway` và `--add-host`

Trên Docker Engine Linux native, `host.docker.internal` **không nhất thiết được cấu hình tự động** như trên Docker Desktop. Từ các phiên bản Engine hỗ trợ cơ chế này, Docker cho phép dùng token đặc biệt `host-gateway` để tạo ánh xạ hostname sang địa chỉ gateway phía host do daemon xác định.

Ví dụ:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 sh -c \
  'cat /etc/hosts; wget -qO- http://host.docker.internal:8765/'
```

Với cấu hình Linux Engine thông thường, `host-gateway` ánh xạ đến địa chỉ phía host của **default bridge network** hoặc giá trị được daemon cấu hình cho host gateway. Nó **không có nghĩa** “tự dò địa chỉ LAN bất kỳ của máy chạy CLI” và cũng không bảo đảm trùng gateway của mọi user-defined bridge.

### Hai cách dùng đúng

```bash
# Tạo hostname/địa chỉ host qua một ánh xạ do daemon xác định.
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 getent hosts host.docker.internal
```

Hoặc nếu image thiếu `getent`, xem `/etc/hosts`:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 cat /etc/hosts
```

Nếu kết quả có một địa chỉ như `172.17.0.1 host.docker.internal`, đây chỉ là **ví dụ**. Địa chỉ thực tế phụ thuộc daemon, subnet, cấu hình mạng và cách triển khai.

Có thể sử dụng tên mà không bắt buộc phải dùng chính `host.docker.internal`:

```bash
docker run --rm \
  --add-host=my-linux-host:host-gateway \
  alpine:3.21 cat /etc/hosts
```

Tên ở vế trái là alias do người dùng đặt; token ở vế phải mới có ý nghĩa đặc biệt được Engine xử lý.

### `--add-host` không mở kết nối bị chặn

`--add-host` thêm ánh xạ tên → IP cho container; nó **không**:

- Khởi động server trên host.
- Mở cổng TCP trong firewall.
- Sửa cấu hình process host chỉ lắng nghe `127.0.0.1`.
- Tạo route từ Docker daemon từ xa về máy đang chạy CLI.
- Cấp quyền truy cập một database chưa cho phép client từ mạng container.
- Đổi cấu hình TLS, token hoặc quyền truy cập ứng dụng.

Nếu tên đã phân giải nhưng TCP không kết nối được, đừng tiếp tục đổi DNS. Hãy kiểm tra listener, firewall, network namespace và IP đích.

### Không hardcode `172.17.0.1` trong ứng dụng

Địa chỉ `172.17.0.1` thường là ví dụ gateway của default bridge Linux, nhưng có thể khác khi subnet đổi, builder/daemon khác, rootless mode hoặc Desktop. Hardcode địa chỉ này làm ứng dụng khó triển khai và có thể gọi sai đích.

Ưu tiên **hostname ổn định ở cấp cấu hình**, ví dụ `host.docker.internal` khi môi trường hỗ trợ hoặc được ánh xạ tường minh; trên production hãy dùng endpoint dịch vụ do hạ tầng cấp phát.

## 6. Host server lắng nghe ở địa chỉ nào?

Đây là nguyên nhân rất phổ biến khi tên đã phân giải đúng nhưng container vẫn không kết nối được.

Một TCP server bind một **địa chỉ local** và một cổng. Nếu server trên Linux host chỉ bind:

```text
127.0.0.1:8765
```

thì nó nhận kết nối từ loopback **của Linux host**. Request đi từ container bridge tới địa chỉ gateway như `172.x.y.1:8765` thường **không được process này nhận** chỉ vì cùng cổng 8765.

Nếu server bind:

```text
0.0.0.0:8765
```

thì trên IPv4 nó nghe trên các địa chỉ IPv4 phù hợp của host, bao gồm địa chỉ bridge/gateway nếu tồn tại. Tuy nhiên, cấu hình như vậy **có thể khiến dịch vụ lộ ra các interface khác**, tùy firewall và network của máy. Không tự đổi từ loopback sang `0.0.0.0` trên máy dùng chung/production khi chưa đánh giá truy cập.

### Ba ví dụ listener

| Listener trên Linux host | Host gọi `127.0.0.1:8765` | Container gọi gateway IP `:8765` |
| --- | --- | --- |
| `127.0.0.1:8765` | Thường được | **Thường không** qua bridge |
| `0.0.0.0:8765` | Thường được | Có thể được nếu route/firewall cho phép |
| `<bridge-gateway-ip>:8765` | Không nhất thiết qua loopback | Có thể được nếu gateway đúng và host firewall cho phép |

Đây là mô hình Linux IPv4 thông thường. Docker Desktop sử dụng thêm các cơ chế liên lạc host/VM, nên một dịch vụ chỉ bind loopback host **có thể** được truy cập qua `host.docker.internal`, tùy môi trường và cấu hình. Hãy kiểm tra thực tế thay vì lấy quy tắc bridge Linux áp nguyên xi lên Desktop.

### Quan sát port đang lắng nghe trên Linux host

```bash
ss -lntp
ss -lntp | grep ':8765'
```

Các địa chỉ đầu ra có thể là `127.0.0.1:8765`, `0.0.0.0:8765`, `[::]:8765` hoặc địa chỉ interface cụ thể. Quyền xem process name/PID có thể bị giới hạn nếu không phải user sở hữu process.

Trên Windows host, dùng PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen
```

Trên macOS, dùng công cụ hệ thống phù hợp như `lsof -nP -iTCP:8765 -sTCP:LISTEN`. Không giả định mọi container Linux có `ss` hoặc `netstat`.

### IPv4 và IPv6 cũng phải khớp

Nếu service chỉ bind `::1` (IPv6 loopback), kết nối IPv4 từ container tới địa chỉ gateway có thể thất bại. Nếu DNS trả cả IPv4 và IPv6, client có thể thử theo thứ tự khác nhau. Hãy ghi lại IP thực tế được phân giải và địa chỉ server đang nghe, nhất là khi lỗi chỉ xảy ra ở một hệ điều hành.

## 7. Lab: gọi HTTP server trên host từ container

Bài thực hành dùng server Python chuẩn trên **host** và BusyBox `wget` trong `alpine:3.21` để kiểm tra HTTP. Bạn không cần cài Python trong image ứng dụng. Hãy chạy trong **thư mục lab trống, không chứa file nhạy cảm**, vì `python3 -m http.server` phục vụ nội dung thư mục hiện tại.

**Điều kiện:** Docker Engine/Desktop hoạt động, Python 3 trên hệ điều hành chạy HTTP server, cổng 8765 chưa bị chiếm và bạn có quyền chạy dịch vụ thử nghiệm. Nếu Docker daemon từ xa, bài lab phải được điều chỉnh để HTTP server chạy trên host mà daemon thực sự có thể kết nối; không mặc định laptop và daemon cùng nơi.

### 7.1. Trên Docker Desktop macOS/Windows: server trên host OS

Trên macOS, mở terminal ở thư mục lab:

```bash
python3 -m http.server 8765 --bind 127.0.0.1
```

Trên Windows PowerShell, trong thư mục lab tương ứng:

```powershell
py -m http.server 8765 --bind 127.0.0.1
```

Giữ cửa sổ server mở. Bằng terminal khác của **cùng host**, thử:

```bash
curl http://127.0.0.1:8765/
```

Sau đó kiểm tra từ Linux container trên Docker Desktop:

```bash
docker run --rm alpine:3.21 \
  wget -qO- http://host.docker.internal:8765/
```

Mục tiêu là nhận một phản hồi HTTP của Python server. Nếu không thành công, kiểm tra kết nối Desktop-host, firewall, VPN và listener trước khi thử thay đổi bind address. Không đổi sang `0.0.0.0` trên Windows/macOS chỉ để phục vụ bài lab nếu chưa hiểu đường truy cập mạng rộng hơn.

**Đặc biệt trên Windows:** chạy Python server trong PowerShell của Windows host khác với chạy nó **bên trong một WSL distribution**. Hãy ghi rõ server đang ở môi trường nào; nếu server nằm trong WSL thì đường đi còn phụ thuộc WSL networking và tích hợp Docker Desktop.

### 7.2. Trên Docker Engine Linux native: bind vào bridge gateway

Để tránh mở dịch vụ thử nghiệm trên mọi interface bằng `0.0.0.0`, với một Linux Engine thông thường có default `bridge`, xác định địa chỉ gateway:

```bash
docker network inspect bridge \
  --format '{{(index .IPAM.Config 0).Gateway}}'
```

Giả sử kết quả là `172.17.0.1`. Trên Linux **host chạy Docker daemon**, mở terminal ở thư mục lab trống:

```bash
HOST_GW=$(docker network inspect bridge \
  --format '{{(index .IPAM.Config 0).Gateway}}')

python3 -m http.server 8765 --bind "$HOST_GW"
```

Ở terminal khác trên cùng Linux host, lấy lại giá trị gateway vì biến shell không tự chia sẻ giữa các cửa sổ, rồi thử:

```bash
HOST_GW=$(docker network inspect bridge \
  --format '{{(index .IPAM.Config 0).Gateway}}')
curl "http://$HOST_GW:8765/"
```

Sau đó từ container:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 wget -qO- \
  http://host.docker.internal:8765/
```

Mục tiêu là container gọi được HTTP server mà không cần `docker run -p`.

**Điều kiện của nhánh Linux:** default bridge phải có gateway IPv4, địa chỉ đó phải được gán trên Linux host, daemon dùng ánh xạ `host-gateway` tương ứng và firewall cho phép container kết nối. Với daemon tùy biến, rootless mode, container dùng network khác hoặc host-gateway được override, cần kiểm tra IP thực tế. Nếu bridge gateway vắng mặt hoặc khác với ánh xạ host-gateway, hãy điều chỉnh thí nghiệm dựa trên network được phép, không gõ đại `172.17.0.1`.

### 7.3. Chứng minh `localhost` trong container không phải host

Trong khi Python server trên host đang chạy, thực hiện:

```bash
docker run --rm alpine:3.21 sh -c \
  'if wget -q -T 2 -O /dev/null http://127.0.0.1:8765/; then
     echo UNEXPECTED_LOCAL_SERVICE
   else
     echo EXPECTED_CONTAINER_LOOPBACK
   fi'
```

Nếu không có server cùng cổng **bên trong container**, phép thử này thường thất bại và in `EXPECTED_CONTAINER_LOOPBACK`. Điều đó không mâu thuẫn với việc request tới `host.docker.internal:8765` ở bước trước thành công.

### 7.4. Phân biệt DNS, TCP và HTTP khi gặp lỗi

Trên Linux với ánh xạ đã thêm:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 sh -c \
  'grep host.docker.internal /etc/hosts; wget -S -O /dev/null -T 3 http://host.docker.internal:8765/'
```

Trên Desktop, bỏ `--add-host` khi không cần và dùng cùng hostname. Quan sát xem tên có được phân giải, TCP có kết nối, và server trả status HTTP nào. Một mã HTTP `404` vẫn chứng minh TCP/HTTP tới đúng server đã hoạt động; nó không chứng minh nội dung endpoint đúng.

### 7.5. Kết thúc bài lab

Dừng Python server bằng `Ctrl+C` trong cửa sổ bạn đã khởi động. Không chạy công cụ HTTP server mẫu trong thư mục tài liệu bí mật hoặc trên interface công cộng; không để dịch vụ lab tồn tại vô thời hạn.

**Kết luận lab:** host address, listener và firewall đều phải phù hợp. Chỉ thêm hostname không đủ nếu server không lắng nghe tại địa chỉ mà container thực sự gọi.

## 8. Docker Compose: kết nối đến host với `extra_hosts`

Đối với Docker Compose, có thể khai báo mapping hostname một cách tường minh để thống nhất cấu hình Linux Engine. Ví dụ:

```yaml
services:
  client:
    image: alpine:3.21
    command:
      - sh
      - -c
      - wget -qO- http://host.docker.internal:8765/
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Chạy trong thư mục chứa `compose.yaml`:

```bash
docker compose config
docker compose run --rm client
```

`extra_hosts` đưa ánh xạ tên vào hosts file của container; `host-gateway` được Docker Engine giải quyết ở phía daemon khi tạo container. Trên Docker Desktop hiện đại, hostname `host.docker.internal` thường đã có sẵn và ánh xạ này **có thể không cần thiết**. Trên Linux Engine, khai báo như trên giúp tránh phụ thuộc vào việc tên đã được cấu hình trước.

Để sử dụng cho ứng dụng có cấu hình endpoint:

```yaml
services:
  app:
    image: my-app:dev
    environment:
      HOST_API_URL: "http://host.docker.internal:8765"
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Ví dụ giả định image `my-app:dev` tồn tại và ứng dụng đọc biến `HOST_API_URL`. Compose chỉ cung cấp biến, **không tự thay đổi mã ứng dụng để gọi URL ấy**.

### Không dùng `ports` để giải quyết chiều container → host

Nếu chỉ có client trong container gọi server trên host, bạn **không cần**:

```yaml
ports:
  - "8765:8765"
```

`ports` là thiết lập công bố port **của container ra host**, không phải cho phép container gọi service đã chạy trên host. Gắn cấu hình này không đúng mục đích còn có thể tạo xung đột cổng hoặc vô tình làm lộ một listener trong container.

### Cấu hình theo môi trường mà không hardcode IP

Có thể để ứng dụng lấy URL từ biến môi trường:

```yaml
services:
  app:
    image: my-app:dev
    environment:
      HOST_API_URL: "${HOST_API_URL:-http://host.docker.internal:8765}"
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Biểu thức `${HOST_API_URL:-...}` là cú pháp nội suy của Compose. Trong CI hoặc môi trường production, giá trị có thể được đặt thành DNS chính thức của dịch vụ, chẳng hạn `https://api.internal.example.org`. URL cần được quản trị, xác thực và bảo vệ phù hợp; không mặc định một dịch vụ trên host là an toàn chỉ vì nó đang ở cùng máy.

## 9. `--network host`: ngoại lệ quan trọng của mô hình bridge

Trên **Docker Engine Linux native**, chế độ:

```bash
docker run --rm --network host alpine:3.21 sh -c \
  'wget -qO- http://127.0.0.1:8765/'
```

khi được hỗ trợ, cho container dùng network namespace của Linux host. Vì vậy `127.0.0.1` trong container là loopback của host ở khía cạnh network, khác với `bridge`.

Tuy nhiên, **đây không phải giải pháp mặc định được khuyến nghị** cho mọi lỗi kết nối:

- Container mất mức cách ly network namespace của mô hình bridge thông thường.
- Ứng dụng container có thể lắng nghe trực tiếp trên các port của host và gây xung đột với process khác.
- `-p`/`--publish` không còn ý nghĩa trong host networking và thường bị Docker bỏ qua kèm cảnh báo.
- Không dùng cách này chỉ để tránh cấu hình DNS hoặc listener đúng.
- Cần đánh giá quyền, firewall, network policy và khả năng tương thích của ứng dụng.

### Docker Desktop cũng có host networking, nhưng có điều kiện

Docker Desktop hỗ trợ host networking ở các phiên bản phù hợp (từ dòng **4.34**), dưới dạng tính năng **opt-in** cần bật trong Settings. Nó hoạt động ở mức **TCP/UDP (layer 4)**, không hoàn toàn giống chia sẻ network stack trên Linux native ở mọi lớp giao thức. Tính năng chỉ áp dụng trong các chế độ/container được hỗ trợ; Windows containers và một số chế độ tăng cường cách ly có giới hạn.

Vì vậy không nên khẳng định “`--network host` luôn không thể dùng trên Docker Desktop” hoặc “mọi hành vi Linux native sẽ giống Desktop”. Trên môi trường thực tế, kiểm tra tài liệu/phiên bản Desktop và cài đặt host networking trước khi chọn mô hình này.

### Host network có luôn “an toàn hơn” vì không cần NAT?

Không. Giảm bước network translation có thể có lợi trong một số workload đặc thù, nhưng **mở rộng bề mặt kết nối** đến host. Trong môi trường học và ứng dụng thông thường, nên dùng bridge với hostname host được cấu hình rõ ràng và chỉ chuyển sang host networking khi có yêu cầu kỹ thuật thực sự.

## 10. Khác biệt giữa Linux, macOS, Windows, WSL2 và remote daemon

| Môi trường | Cách container thường truy cập dịch vụ host | Vấn đề phải nhớ |
| --- | --- | --- |
| **Docker Engine trên Linux native** | `--add-host host.docker.internal:host-gateway` hoặc địa chỉ host/gateway được xác minh | Host server thường phải lắng nghe trên địa chỉ reachable; `127.0.0.1` host không tự reachable từ bridge |
| **Docker Desktop trên macOS** | `host.docker.internal` | Docker daemon và Linux containers vận hành qua VM/backend; đừng hardcode bridge IP |
| **Docker Desktop trên Windows (Linux containers)** | `host.docker.internal` | Host Windows, WSL2, Docker backend và container có thể là những môi trường khác nhau |
| **Docker Engine cài native trong WSL2 distribution** | Cách của Linux daemon trong WSL và cấu hình mạng WSL thực tế | Không tự áp dụng hành vi của Docker Desktop nếu không dùng Desktop daemon |
| **Docker Desktop trên Linux** | Thường có hostname đặc biệt của Desktop; kiểm tra backend và context | Desktop hoạt động qua VM nên khác Docker Engine Linux native ở một số điểm |
| **Docker daemon từ xa** | Địa chỉ reachable của **host chạy daemon** hoặc endpoint dịch vụ chính thức | `host-gateway` không tự chỉ về laptop CLI |
| **Windows containers** | Theo Windows container networking/HNS và khả năng hỗ trợ riêng | Không bê nguyên lệnh Linux bridge, `--network host` hoặc file Linux sang Windows containers |

### WSL2: cần xác định server chạy ở đâu

Trên Windows có ít nhất ba trường hợp:

1. Python/SQL Server chạy **trực tiếp trên Windows host**, container Linux chạy qua Docker Desktop.
2. Server chạy **bên trong một WSL2 distribution**, container chạy qua Docker Desktop.
3. Docker Engine và server đều chạy **trong WSL2** theo cấu hình Linux native/riêng.

Dù mọi thứ nằm trên “cùng laptop”, đây có thể là các network namespace/VM khác nhau. Với trường hợp 1, `host.docker.internal` là lựa chọn bắt đầu hợp lý. Với trường hợp 2 hoặc 3, cần xác định môi trường chạy server và đường kết nối cụ thể, không suy luận rằng hostname Desktop luôn giải quyết được mọi dịch vụ bên trong WSL.

### VPN, proxy và firewall

Docker Desktop có thể chuyển lưu lượng qua backend và tích hợp proxy/VPN; Docker Engine Linux native chịu tác động trực tiếp của routing/firewall trên host. Một host firewall hoặc VPN policy có thể chặn request từ Docker network dù host tự gọi `localhost` thành công.

Nếu lệnh trong container dùng `HTTP_PROXY`/`HTTPS_PROXY`, request đến `host.docker.internal` có thể vô tình đi qua proxy thay vì kết nối nội bộ. Kiểm tra `NO_PROXY` được cấu hình phù hợp nếu chính sách tổ chức cho phép bỏ qua proxy cho endpoint nội bộ.

## 11. Vì sao default gateway không luôn là “host OS”?

Trong Linux Docker Engine thông thường, Docker bridge có một gateway IP phía host. Nhưng có nhiều mạng:

- Default `bridge`.
- Một hoặc nhiều user-defined bridges do Docker/Compose tạo.
- Network `internal`, overlay, macvlan/ipvlan hoặc driver đặc thù.
- Network của VM khi dùng Docker Desktop.

Một container có thể thấy default route qua một gateway, nhưng gateway đó **không nhất thiết là địa chỉ để truy cập ứng dụng chạy trên macOS/Windows host**. Đặc biệt trên Desktop, bridge tồn tại bên trong lớp Linux VM.

Kiểm tra trên Linux container **có công cụ `ip`**:

```bash
ip route
ip address
```

Từ host Docker Engine Linux:

```bash
docker network inspect bridge \
  --format '{{json .IPAM.Config}}'
```

**Không dùng kết quả route của một container để suy ra mọi container trên mọi network có cùng host IP.** Với một user-defined bridge, gateway có thể khác default bridge. Giá trị `host-gateway` do daemon cung cấp cũng có thể được cấu hình riêng.

### Network internal và egress

Một Docker network với `internal: true` hoặc cấu hình driver hạn chế egress có thể không có đường truy cập host/Internet như một bridge thông thường. Nếu hostname đã được ánh xạ vào `/etc/hosts` mà request vẫn timeout, hãy kiểm tra cả các route, loại network và chính sách kết nối.

## 12. Phân biệt lỗi DNS, TCP, HTTP và TLS

Một phép kiểm tra hữu ích phải xác định **thất bại ở lớp nào**.

```mermaid
flowchart TD
    A["Container cần gọi host:8765"] --> B["Kiểm tra host.docker.internal hoặc IP đích"]
    B --> C{"Phân giải tên được?"}
    C -->|"Không"| D["Docker Desktop DNS / Linux --add-host / Compose extra_hosts"]
    C -->|"Có"| E["Kiểm tra listener host và route/firewall"]
    E --> F{"TCP connect được?"}
    F -->|"Không"| G["Bind address, port, firewall, gateway, namespace"]
    F -->|"Có"| H["Kiểm tra HTTP status hoặc TLS handshake"]
    H --> I{"Giao thức/ứng dụng đúng?"}
    I -->|"Không"| J["URL, path, auth, certificate, proxy"]
    I -->|"Có"| K["Kết nối đạt; ghi nhận bằng chứng"]
```

| Triệu chứng | Gợi ý nguyên nhân | Kiểm tra bước tiếp theo |
| --- | --- | --- |
| `bad address 'host.docker.internal'` / `Could not resolve host` | Hostname chưa được cấu hình trên Linux, DNS/proxy sai | `/etc/hosts`, Docker Desktop backend, `--add-host` hoặc `extra_hosts` |
| `Connection refused` ngay lập tức | Có đường tới IP nhưng không có listener phù hợp, hoặc firewall từ chối | `ss -lntp` trên host, cổng và bind address |
| `Connection timed out` | Route, firewall, VPN, network internal hoặc endpoint không trả lời | Kiểm tra network attachments, host firewall, proxy, gateway |
| `HTTP 404` | TCP và HTTP đã đến server nhưng path không có | Xác nhận URL, path, virtual host |
| `HTTP 401/403` | Xác thực/phân quyền ứng dụng từ chối | Credentials, role, origin policy, logs |
| TLS certificate verify failed | Hostname không khớp certificate, CA không tin cậy hoặc proxy TLS | Trust store, SAN, CA, TLS config |
| Host gọi `localhost` được, container gọi gateway lỗi | Host service chỉ bind loopback, firewall hoặc Desktop/VM routing | Kiểm tra listener + địa chỉ đích cụ thể |
| Chạy được trên Desktop nhưng fail trên Linux CI | Linux daemon chưa map hostname hoặc server ở host khác | `--add-host`, context, server bind/route |
| Container A gọi được nhưng B không | Khác network, route, firewall policy hoặc proxy env | `docker inspect` hai container, test từ từng nguồn |
| Server trên Windows được, server trong WSL không được | Môi trường WSL/backend khác và listener không ở nơi dự đoán | Xác định server process, IP/namespace, WSL mode |
| API gọi được bằng IP nhưng không bằng tên | DNS alias/hosts entry sai | So IP và hostname, `/etc/hosts`, resolver |
| `-p` không giải quyết được | Đang nhầm chiều kết nối | Xác định container → host hay host → container |
| Host server chạy, container `localhost` lỗi | Loopback container riêng | Dùng host address thay vì `localhost` |

### Lệnh thu thập bằng chứng

Trước hết lấy bối cảnh:

```bash
docker context show
docker network ls
docker inspect CONTAINER --format '{{json .NetworkSettings.Networks}}'
docker inspect CONTAINER --format '{{json .HostConfig.ExtraHosts}}'
```

Khi container có các công cụ phù hợp:

```bash
docker exec CONTAINER sh -c 'cat /etc/hosts'
docker exec CONTAINER sh -c 'cat /etc/resolv.conf'
docker exec CONTAINER sh -c 'wget -S -O /dev/null -T 3 http://host.docker.internal:8765/'
```

Trên Linux host:

```bash
ss -lntp | grep ':8765'
docker network inspect bridge
```

Các lệnh `docker exec` yêu cầu container đang chạy và có shell/`wget`. Một image distroless hoặc scratch có thể không có công cụ này; hãy dùng debug container trên cùng network (trong môi trường được phép) thay vì tự cài tool vào production image.

## 13. Kiểm tra bằng container debug: đúng network quan trọng hơn tiện ích

Khi ứng dụng thật không có shell hoặc `curl`, có thể tạo một container Alpine tạm để thử kết nối theo topology tương đương:

```bash
docker run --rm \
  --network NETWORK_NAME \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 wget -S -O /dev/null -T 3 \
  http://host.docker.internal:8765/
```

Thay `NETWORK_NAME` bằng network thật. Cách này hữu ích với Docker Engine Linux, nhưng **không bảo đảm kết quả hoàn toàn giống application container** nếu container ứng dụng có proxy env, network khác, cấu hình DNS khác, policies hay quyền khác. Khi cần, kiểm tra từ đúng namespace/endpoint của container ứng dụng hoặc tái tạo đầy đủ các điều kiện.

Trên Docker Desktop, bạn có thể bỏ `--add-host` vì hostname thường được cung cấp sẵn.

### Thử TCP và kiểm tra ứng dụng là hai việc khác

Một lệnh HTTP tới `/` thành công không xác nhận dịch vụ database trên một cổng TCP khác sẽ thành công. Với PostgreSQL, MySQL, Redis hoặc TLS service, cần dùng công cụ client/protocol phù hợp để kiểm tra handshake, authentication và authorization.

Ví dụ `curl http://host.docker.internal:5432` không phải bài test PostgreSQL chuẩn. Nó có thể thất bại vì đang nói HTTP với một server không dùng HTTP, dù TCP đến host hoàn toàn reachable.

### Khi kết nối thất bại sau khi DNS đã đúng

Tách tối thiểu ba bước:

1. **Name → address:** hostname có ánh xạ đúng và đúng giao thức IPv4/IPv6?
2. **Address:port → listener:** host server có đang lắng nghe tại interface reachable không, firewall có cho phép không?
3. **Application protocol:** client có dùng đúng HTTP/TLS/database protocol, path, SNI, credential và quyền không?

Mỗi lỗi cần thay đổi **đúng tầng**, không sửa tất cả Docker networking khi nguyên nhân là chứng chỉ TLS.

## 14. Bảo mật: kết nối đến host là một ranh giới tin cậy

Một container có thể gọi dịch vụ host không có nghĩa nên mở mọi dịch vụ host cho container. Host thường chạy database, cache, agent giám sát, daemon quản trị và các endpoint nhạy cảm.

Các nguyên tắc:

- **Không cho dịch vụ quản trị lắng nghe `0.0.0.0` chỉ để “Docker truy cập được”.** Ưu tiên bind vào địa chỉ interface bridge cụ thể trên Linux hoặc cơ chế truy cập được giới hạn.
- **Không expose Docker API/daemon TCP không xác thực** cho container. Quyền điều khiển Docker daemon có thể tương đương quyền rất cao trên host.
- **Không mount `/var/run/docker.sock`** vào ứng dụng để “truy cập host”; Docker socket là API quản trị, không phải đường TCP đến dịch vụ HTTP thông thường.
- **Dùng xác thực và TLS** cho database/API có dữ liệu nhạy cảm; DNS special-name không cung cấp xác thực.
- **Kiểm soát firewall và nguồn được phép:** mở cổng cho subnet/container cần thiết, không mặc định toàn mạng LAN hoặc Internet được truy cập.
- **Xem xét egress:** service bị xâm nhập có thể gọi các host endpoints mà quyền mạng của nó cho phép. Network separation, DNS policy và application authorization bổ sung cho nhau.
- **Không đưa credential vào image hoặc Dockerfile `ENV`**; dùng secret manager/runtime secret phù hợp, bảo vệ log và biến môi trường.
- **Cảnh giác SSRF:** nếu container ứng dụng cung cấp HTTP proxy hoặc chức năng fetch URL tùy ý, attacker có thể yêu cầu nó gọi `host.docker.internal` hoặc IP gateway để truy cập dịch vụ host.
- **Kiểm soát cấu hình khác biệt dev/prod:** tên tiện lợi cho Docker Desktop không nhất thiết là endpoint production. Không phát hành mặc định URL trỏ đến host developer.
- **Giới hạn debug:** kết quả `docker inspect`, proxy env hoặc trace request có thể chứa đường dẫn, URL nội bộ, header và credential; không dán nguyên log nhạy cảm vào issue công khai.

### Khi nào nên chuyển dịch vụ host vào cùng Compose project?

Nếu API và PostgreSQL đều là thành phần của môi trường dev, có thể chạy chúng thành **hai services trên user-defined Compose network**, gọi bằng tên `db:5432` thay vì đi vòng qua Docker host. Cách này thường giúp môi trường nhất quán và dễ tái tạo hơn.

Tuy nhiên, không phải mọi host service đều nên container hóa: một dịch vụ dùng shared database của doanh nghiệp, phần cứng đặc biệt, host metrics hoặc một agent được quản trị ngoài Compose có thể vẫn cần luồng container → host. Hãy lựa chọn dựa trên mô hình triển khai, quyền và rủi ro, không chỉ vì tên DNS nào tiện hơn.

## 15. So sánh các phương án kết nối

| Phương án | Khi phù hợp | Điều kiện và hạn chế |
| --- | --- | --- |
| **`host.docker.internal` trên Desktop** | Container Linux dev cần gọi API/database trên macOS/Windows host | Docker Desktop cung cấp DNS special-name; phải kiểm tra listener, firewall, WSL/backend |
| **`--add-host ...:host-gateway` trên Linux** | Container bridge cần gọi Linux daemon host | Engine hỗ trợ token, host service reachable tại IP được map, firewall cho phép |
| **Địa chỉ interface/gateway cụ thể** | Môi trường cố định, subnet được quản trị | Không portable; phải quản lý địa chỉ, binding, route |
| **`--network host`** | Nhu cầu đặc biệt cần dùng network host/giảm NAT | Linux native hoặc Desktop opt-in phù hợp; làm giảm cách ly network, `-p` không áp dụng |
| **Tên service/container cùng Docker network** | Hai dịch vụ đều chạy bằng container trên cùng Engine/network | Cần user-defined network, app listen đúng container port; không gọi host OS |
| **Endpoint DNS chính thức của dịch vụ** | Production, CI, remote daemon hoặc môi trường đa host | Cần routing, TLS, xác thực, service discovery và network policy phù hợp |
| **SSH tunnel/VPN/proxy được quản trị** | Dịch vụ chỉ reachable qua mạng an toàn khác | Cần xác thực, định tuyến và vận hành endpoint/tunnel rõ ràng |

**Khuyến nghị về thiết kế:** dùng hostname/URL cấu hình được, không hardcode gateway IP; đặt mỗi phương án trong môi trường mà nó có thể được kiểm tra và bảo vệ đúng cách.

## 16. Những hiểu nhầm phổ biến

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “`localhost` trong bridge container luôn là máy host.” | **Sai** | Loopback thuộc network namespace container |
| “Đặt `-p 8765:8765` giúp container gọi server host.” | **Sai** | Publish là chiều host → container |
| “`EXPOSE 8765` tự mở port trên host.” | **Sai** | Chỉ metadata của image |
| “`host.docker.internal` luôn tự hoạt động trên Linux Docker Engine.” | **Sai** | Có thể phải thêm ánh xạ `host-gateway` |
| “`host-gateway` luôn bằng `172.17.0.1`.” | **Sai** | Phụ thuộc daemon/config/network |
| “Gateway của bridge trong Docker Desktop chắc chắn là IP của macOS/Windows host.” | **Sai** | Gateway có thể thuộc Linux VM |
| “Server chỉ bind `127.0.0.1` trên Linux host sẽ luôn nhận request tới bridge IP.” | **Sai** | Listener thường không bind địa chỉ đó |
| “`0.0.0.0` an toàn vì chỉ máy local nhìn thấy.” | **Sai** | Có thể lắng nghe trên nhiều interface, cần firewall |
| “Container ở host network vẫn phải publish bằng `-p`.” | **Sai** | `-p` không có tác dụng trong host networking |
| “Host networking không bao giờ có trên Docker Desktop.” | **Sai** | Các phiên bản Desktop phù hợp có tính năng opt-in, với giới hạn |
| “Docker CLI trên laptop dùng remote daemon thì `host-gateway` chỉ về laptop.” | **Sai** | Mapping thuộc daemon/server |
| “Tên phân giải được nghĩa API sẽ trả HTTP thành công.” | **Sai** | Còn TCP listener, TLS và auth |
| “Container đọc được tên `db` nghĩa DB đã được bảo vệ.” | **Sai** | DNS không phải cơ chế phân quyền |
| “Dùng `host.docker.internal` đủ để mọi service host an toàn.” | **Sai** | Cần kiểm soát quyền truy cập, firewall và giao thức |

## 17. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Loopback.** Host Linux chạy HTTP server tại `127.0.0.1:8765`. Container bridge gọi `http://localhost:8765` báo `Connection refused`. Giải thích. Việc thêm `--add-host host.docker.internal:host-gateway` đã đủ chưa?

**Bài 2 – Khác biệt Desktop/Linux.** Một ứng dụng dev gọi `http://host.docker.internal:8765` thành công trên Docker Desktop Windows nhưng không phân giải được tên trên CI Docker Engine Linux. Viết tùy chọn `docker run` hoặc cấu hình Compose phù hợp và nêu điều kiện còn lại.

**Bài 3 – Host và container đảo chiều.** Bạn cần gọi server chạy trên host từ một client trong container. Vì sao `docker run -p 8765:8765 CLIENT_IMAGE` thường sai mục đích? `-p` dùng cho luồng nào?

**Bài 4 – Listener.** Trên Linux host, `ss -lntp` chỉ ra `127.0.0.1:5432`. Container dùng `host-gateway` phân giải thành `172.x.y.1` nhưng không kết nối DB. Nêu ba cách đánh giá/khắc phục có kiểm soát mà không đơn giản mở DB trên mọi interface.

**Bài 5 – Desktop VM.** Vì sao `172.17.0.1` có thể không trỏ đến Windows/macOS host khi container chạy trên Docker Desktop? Hostname nào được tài liệu Docker Desktop khuyến nghị cho host service?

**Bài 6 – WSL2.** Một service đang chạy bên trong WSL2 distribution, còn container sử dụng Docker Desktop. Vì sao cần biết service nằm ở WSL hay Windows host trước khi chọn endpoint?

**Bài 7 – Host networking.** So sánh `docker run --network host` trên Linux native với mô hình bridge về loopback, port mapping và mức cách ly. Nêu giới hạn khi dùng host networking của Docker Desktop.

**Bài 8 – HTTP vs TCP.** Container kết nối TCP tới một database nhưng `curl http://host.docker.internal:5432` báo lỗi HTTP. Điều đó có đủ để nói không có đường mạng không? Phép kiểm tra tiếp theo nên thuộc lớp nào?

**Bài 9 – Proxy.** Container có `HTTPS_PROXY` trỏ proxy doanh nghiệp và `NO_PROXY` thiếu `host.docker.internal`. Vì sao request nội bộ có thể đi sai đường? Cần cấu hình/kiểm tra gì?

**Bài 10 – Bảo mật.** Một API cho phép người dùng yêu cầu fetch URL tùy ý. Nếu API có thể gọi `host.docker.internal`, rủi ro đối với dịch vụ quản trị host là gì? Nêu ít nhất ba biện pháp giảm rủi ro.

### Đáp án định hướng

1. `localhost` của container không phải host. Ánh xạ tên chỉ cho địa chỉ; server chỉ bind host loopback có thể vẫn không nhận request qua bridge gateway trên Linux native.
2. Dùng `--add-host=host.docker.internal:host-gateway` hoặc Compose `extra_hosts`. Sau đó kiểm tra bind address, firewall, gateway mapping, Docker context và route.
3. `-p` publish container port cho host truy cập; container → host cần host endpoint reachable mà không nhất thiết publish cổng container.
4. Có thể bind DB vào bridge interface cụ thể kèm firewall/ACL; dùng mạng/tunnel được quản trị; hoặc đưa DB vào Compose network có xác thực. Không mặc nhiên đổi sang `0.0.0.0` công khai.
5. Đó có thể là bridge gateway bên trong Linux VM. Dùng `host.docker.internal`.
6. WSL có môi trường/network riêng; phải xác nhận server process, listener và cách Docker Desktop tích hợp WSL, không đoán theo tên máy vật lý.
7. Linux host mode dùng chung network namespace với host, không cần/không hỗ trợ publish `-p` theo kiểu bridge và làm giảm cách ly. Desktop có tính năng opt-in ở phiên bản phù hợp, chủ yếu hỗ trợ TCP/UDP layer 4 và có giới hạn.
8. Không. HTTP request là sai protocol với database. Dùng client TCP/database thích hợp, xác minh handshake, auth và TLS riêng.
9. Client có thể đẩy request tới proxy dù đích là dịch vụ host; cần kiểm tra chính sách proxy, `NO_PROXY` cho tên/địa chỉ nội bộ và logs có kiểm soát.
10. SSRF có thể truy cập host-only services theo quyền mạng của container. Hạn chế URL/destination, xác thực và firewall, không mở Docker API, kiểm soát egress và secrets.

## Tài liệu tham khảo

- [Docker Docs – Networking how-tos trên Docker Desktop](https://docs.docker.com/desktop/features/networking/networking-how-tos/): `host.docker.internal`, `gateway.docker.internal` và ví dụ kết nối dịch vụ host.
- [Docker Docs – Host network driver](https://docs.docker.com/engine/network/drivers/host/): hành vi host networking, port publishing và hỗ trợ có điều kiện trên Docker Desktop.
- [Docker Docs – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): hostname dịch vụ, DNS và `extra_hosts: host-gateway`.
- [Docker Docs – Docker Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): dùng `--add-host` với `host-gateway` trong môi trường build (khác với `docker run` runtime).
- [Docker Docs – Networking on Docker Desktop](https://docs.docker.com/desktop/features/networking/): mô hình backend VM, host firewall, proxy và khác biệt kết nối mạng.

## Kết luận

**Muốn container gọi được dịch vụ trên host, phải chọn đúng host endpoint từ góc nhìn của container.** Trong mô hình bridge, `localhost` là container, không phải host. Trên Docker Desktop, `host.docker.internal` là lựa chọn thông dụng; trên Docker Engine Linux, có thể cần `--add-host host.docker.internal:host-gateway` hoặc endpoint được quản trị. Cả hai vẫn phụ thuộc host service có listener reachable, route, firewall và giao thức đúng.

Khi chẩn đoán, hãy hỏi theo thứ tự: *Docker daemon chạy ở đâu? Server thật sự chạy ở đâu? Hostname giải ra địa chỉ nào? Địa chỉ/cổng đó có listener không? TCP, TLS và ứng dụng có hoạt động không?* Phân biệt luồng container → host với port publishing host → container và không dùng host networking như “phím tắt” bỏ qua kiểm soát mạng.

Một kết nối dev thuận tiện không nên trở thành lỗ hổng production. Dùng URL cấu hình theo môi trường, giới hạn quyền truy cập, không phơi bày dịch vụ quản trị host và kiểm chứng từ đúng network namespace. Cách làm này giúp triển khai Docker trên Linux, Docker Desktop và CI/remote daemon nhất quán hơn, dễ điều tra sự cố và có ranh giới bảo mật rõ ràng.
