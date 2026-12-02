# Kiểm tra kết nối tới host và hỗ trợ chế độ mạng theo nền tảng

Một ứng dụng chạy trong Docker Compose có thể kết nối được tới service `db` bằng hostname `db`, nhưng lại thất bại khi dùng `localhost` để truy cập một API đang chạy trên máy phát triển. Trên Docker Desktop, tên `host.docker.internal` có thể giải quyết được vấn đề; trên Docker Engine Linux thuần, tên này có thể không tồn tại nếu bạn chưa khai báo mapping. Trường hợp khác, người dùng đặt `network_mode: host` và mong ứng dụng trên macOS hoặc Windows nhận đúng network namespace của máy vật lý giống Linux, nhưng hành vi không tương đương giữa các nền tảng và chế độ chạy container.

Các lỗi này đặc biệt dễ gây nhầm khi chuyển một stack phát triển/kiểm thử tích hợp qua **Linux Docker Engine, Docker Desktop macOS, Docker Desktop Windows với WSL2, Docker Engine cài trực tiếp trong WSL2** hoặc một **Docker daemon từ xa**. File `compose.yaml` có thể hợp lệ ở mọi máy nhưng mạng, DNS, host port, firewall và cách đi tới host lại khác nhau.

Bài thuộc chương **Khác biệt nền tảng** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là xác định chính xác **host nào**, **network namespace nào** và **phương thức nào được nền tảng hỗ trợ**, rồi kiểm tra từng lớp: Docker context, container DNS, cổng lắng nghe, đường đi, port publishing và firewall. Bạn sẽ thực hành một Compose lab có HTTP service, một container `probe` và HTTP server chạy ở host, sau đó so sánh kết nối qua tên service, `host.docker.internal`, `extra_hosts: host-gateway` và tùy chọn `network_mode: host`.

> **Phạm vi và an toàn:** Ví dụ giả định chạy Linux containers qua Docker Compose V2. Host networking trên Docker Desktop phụ thuộc phiên bản và tùy chọn được bật, **không mặc định tương đương host networking native Linux**. Bài chỉ mô tả lệnh để người học thực hiện trên máy/VM test được phép; STEP 4 không chạy Docker runtime. Không dùng daemon production, không tắt firewall toàn máy và không mở HTTP server chứa dữ liệu nhạy cảm chỉ để thử kết nối.

## 1. Bốn hướng kết nối khác nhau, bốn địa chỉ khác nhau

Một lỗi rất phổ biến là lấy `localhost`, `host.docker.internal`, hostname service Compose và IP của máy chủ làm bốn cách viết khác nhau cho cùng một đích. **Chúng không tương đương.**

```text
       Máy phát triển / máy đang chạy Docker CLI
       ┌─────────────────────────────────────────┐
       │ HTTP host app :18083                    │
       │                                         │
       │  Docker Engine / Docker Desktop VM      │
       │  ┌─────────────────────────────────────┐│
       │  │ Compose project                    ││
       │  │                                     ││
       │  │ [probe] ─── http://web:80 ──► [web] ││
       │  │    │                               ││
       │  │    ├─ 127.0.0.1 → chính probe       ││
       │  │    │                               ││
       │  │    └─ host.docker.internal ─────────┼┼─► host app :18083
       │  └─────────────────────────────────────┘│
       │                                         │
       │  localhost:18084 ── published port ──► web:80
       └─────────────────────────────────────────┘
```

| Bạn đang ở đâu? | Bạn muốn tới đâu? | Địa chỉ nên thử | Điều kiện |
| --- | --- | --- | --- |
| Container `api` | Container `db` cùng Compose network | `db:5432` | Cả hai trên network chung; server DB lắng nghe trên interface phù hợp |
| Container `probe` | Container `web` cùng project/network | `http://web:80` | DNS service name của network Compose hoạt động |
| Container `probe` | Tiến trình ở **Docker host** | `http://host.docker.internal:18083` | Desktop hỗ trợ tên này; Linux Engine cần mapping phù hợp |
| Máy host | Container `web` có published port | `http://127.0.0.1:18084` | `ports` bind host loopback, daemon gần/được forward đúng |
| Container dùng native Linux `network_mode: host` | Tiến trình trên Linux host | `http://127.0.0.1:18083` | Container chia sẻ host network namespace trên Engine Linux |
| Máy chạy CLI | Docker daemon đặt trên máy khác | Tùy mạng/VPN/SSH tunnel và địa chỉ **remote host** | `localhost` của laptop không tự chuyển thành localhost remote |

**Một câu nhớ nhanh:** `localhost` nghĩa là **network namespace của chính process đang gọi**. Trong container bridge bình thường, `127.0.0.1` là loopback của container, **không phải host** và không phải container hàng xóm. Trên một Linux container dùng host network mode thực sự, namespace đó là host nên ý nghĩa `localhost` thay đổi.

### Docker CLI host không phải lúc nào cũng là Docker daemon host

Khi chạy `docker --context qa-ssh compose ...`, Docker CLI có thể ở laptop nhưng daemon vận hành container ở máy QA. Trong trường hợp này, “host” của container là **máy chứa Docker daemon/VM của endpoint QA**, **không mặc nhiên là laptop đang gõ lệnh**. `host.docker.internal` hoặc `host-gateway` (nếu có) chỉ tới phía host của **daemon đang vận hành container**, không phải một cơ chế tìm laptop qua Internet.

## 2. Bảng hỗ trợ theo nền tảng: đọc trước khi sửa Compose

| Nền tảng chạy Docker Engine | Container bridge gọi hostname service | Container gọi host qua `host.docker.internal` | `network_mode: host` | Ghi chú thực tế |
| --- | --- | --- | --- | --- |
| **Docker Engine Linux native**, rootful | Có trên user-defined Compose network | Thường cần `extra_hosts: ["host.docker.internal:host-gateway"]` hoặc định tuyến host phù hợp | **Có**, chia sẻ host network namespace | Linux firewall, bridge gateway, rootless và cấu hình daemon có thể đổi đường đi |
| **Docker Desktop macOS**, Linux containers | Có | Có tên đặc biệt do Desktop cung cấp | Phụ thuộc bản Desktop và tính năng host networking được bật; có giới hạn | Containers chạy trong Linux VM; không có nghĩa dùng trực tiếp network namespace Darwin |
| **Docker Desktop Windows + WSL2 backend**, Linux containers | Có | Có tên đặc biệt do Desktop cung cấp | Phụ thuộc bản/tính năng Desktop; không đồng nhất mọi network mode của Windows | Host Windows, WSL2 distro và Linux VM là các lớp khác nhau |
| **Docker Engine cài native bên trong WSL2 distro** | Có theo Engine Linux | **Không** tự coi là Docker Desktop; cần mapping/route như Linux | Là host namespace của **WSL2 Linux instance**, không tự là Windows namespace | Phụ thuộc WSL2 NAT/mirrored networking và firewall của Windows |
| **Remote Linux Engine qua SSH/TCP** | Có trên network của daemon remote | Nếu có mapping, đích là phía **remote Engine host** | Có theo khả năng Linux Engine remote | Docker context quyết định host đích; port publishing cũng ở host remote |
| **Windows containers/Windows Engine mode** | Theo driver và hỗ trợ riêng của Windows networking | Không suy từ hướng dẫn dành cho Linux containers | Không giả định `network_mode: host` giống Linux | Cần xem tài liệu Windows containers và network driver của môi trường cụ thể |

**Không coi bảng là hợp đồng phiên bản tuyệt đối.** Docker Desktop thay đổi khả năng networking theo bản phát hành và settings; rootless Engine, VPN, firewall, enterprise policy và WSL2 network mode ảnh hưởng kết quả. Khi một tính năng không chạy, kiểm tra **phiên bản Engine/Compose, container OS mode và tính năng đã bật** trước khi đổi toàn bộ kiến trúc.

### Xác định platform/runtime trước khi chạy test

```bash
docker context show
docker compose version
docker version
docker info --format 'os={{.OSType}} platform={{.OperatingSystem}} engine={{.ServerVersion}}'
```

`docker info` mô tả **Engine đang kết nối**, không nhất thiết mô tả hệ điều hành của laptop. Docker Desktop có thể báo Linux Engine dù host vật lý là Windows/macOS. Khi dùng remote context, cần ghi thêm endpoint:

```bash
# Thay qa-ssh bằng context đã có và được phép kiểm tra.
docker context inspect qa-ssh \
  --format '{{.Endpoints.docker.Host}}'

docker --context qa-ssh info \
  --format 'name={{.Name}} os={{.OSType}} engine={{.ServerVersion}}'
```

Không đổi Docker context hoặc gửi `up`/`down` chỉ vì lệnh `info` trả một tên giống “dev”. Với môi trường thực, phải đối chiếu endpoint/daemon identity được phê duyệt.

## 3. `host.docker.internal` và `gateway.docker.internal` trên Docker Desktop

Docker Desktop cung cấp các tên DNS đặc biệt để giải quyết sự khác biệt giữa container trong Linux VM và máy host:

- `host.docker.internal`: tên thường dùng khi **container cần gọi một dịch vụ đang chạy trên host**.
- `gateway.docker.internal`: tên dùng để nhận diện **gateway phía Docker Desktop VM/network** theo cơ chế Desktop. Nó **không phải** tên thay thế tùy ý cho mọi HTTP service đang chạy trên laptop.

Ví dụ, một API đang chạy trực tiếp trên máy phát triển lắng nghe TCP port `18083`; container có thể thử:

```bash
curl --noproxy '*' -v \
  http://host.docker.internal:18083/probe.txt
```

Đây là cú pháp chạy **từ môi trường container có curl**; nếu chạy y nguyên trên shell của máy host thì kết quả DNS có thể khác và không chứng minh đường đi từ container. Trong lab, chúng ta sẽ gọi từ service `probe` bằng `docker compose run`.

### Tên đặc biệt không phải cơ chế chung của mọi Docker Engine

Trên Docker Engine Linux thuần, `host.docker.internal` thường không được tự khai báo như Docker Desktop. Bạn có thể gặp:

```text
curl: (6) Could not resolve host: host.docker.internal
```

Đây là **lỗi DNS mapping**, chưa phải lỗi TCP, server host hay firewall. Cần bổ sung tên bằng `extra_hosts` hoặc thiết kế kết nối mạng khác, **không** sửa hostname của Compose service `db`.

### Khi DNS resolve nhưng vẫn “Connection refused”

Giả sử `host.docker.internal` resolve thành một IP có thể định tuyến, nhưng ứng dụng host chỉ bind `127.0.0.1:18083`. Trên Linux Engine bridge, container gọi tới **gateway IP của host**, không phải loopback, nên socket chỉ lắng nghe loopback **không nhận kết nối tại IP gateway**.

Kiểm tra từ chính host:

```bash
# Linux host: xem TCP listener; có thể cần quyền để xem tên process.
ss -lnt
```

Trên macOS:

```bash
lsof -nP -iTCP:18083 -sTCP:LISTEN
```

Trên Windows PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 18083 -State Listen
```

Nếu host process chỉ lắng nghe `127.0.0.1`, hãy quyết định **có được phép cho nó lắng nghe một interface container-reachable hay không**. Trong lab dùng `0.0.0.0` để thử, nhưng `0.0.0.0` cũng có thể làm service lắng nghe trên LAN: cần firewall, chỉ dùng dữ liệu giả và tắt sau khi hoàn thành. Với production, nên bind một interface cụ thể, áp ACL hoặc thiết kế service endpoint rõ ràng thay vì mở toàn host.

## 4. Docker Engine Linux: dùng `extra_hosts` và giá trị đặc biệt `host-gateway`

Trên những Docker Engine Linux hỗ trợ `host-gateway` (Docker Engine 20.10+), bạn có thể đặt tên `host.docker.internal` trong `/etc/hosts` của container bằng Compose:

```yaml
services:
  probe:
    image: curlimages/curl:8.11.1
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

`host-gateway` là **giá trị đặc biệt được Docker Engine diễn giải** thành địa chỉ gateway host theo cấu hình daemon. Nó **không** phải một địa chỉ IP tĩnh và **không** nói ứng dụng host chắc chắn lắng nghe ở IP ấy. Tên này được đưa vào cấu hình host của container; nó không làm tự động mở port, tắt firewall hoặc biến host loopback thành container loopback.

### Đừng hard-code `172.17.0.1` như chân lý

Nhiều hướng dẫn cũ dùng:

```yaml
# PHẢN VÍ DỤ KHÓ TÁI TẠO: IP giả định theo một host.
extra_hosts:
  - "host.docker.internal:172.17.0.1"
```

`172.17.0.1` thường là bridge `docker0` trên một số Docker Engine Linux rootful, nhưng có thể khác khi daemon cấu hình subnet riêng, chạy rootless, Docker Desktop, WSL2 hoặc dùng remote Engine. Ngay cả khi network của project có gateway khác, `host-gateway` không nhất thiết bằng gateway hiện tại của mọi Compose network; nó dựa trên cấu hình daemon.

Để kiểm tra mapping thật từ container, dùng DNS/host lookup hoặc `curl -v` và kiểm tra `/etc/hosts`:

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://host.docker.internal:18083/probe.txt
```

Lệnh trên là của lab sẽ tạo ở phần 7. `curl -v` in địa chỉ đã resolve và kết quả TCP/HTTP; nếu mạng của daemon rootless/custom không đi tới host theo đường dự kiến, phải xem gateway, firewall và cấu hình Engine thực, không chỉ đổi alias thêm lần nữa.

### Khi nào cần `extra_hosts`, khi nào không?

| Trường hợp | Khuyến nghị |
| --- | --- |
| Docker Desktop với Linux containers | Thử `host.docker.internal` built-in trước; không tự ghi đè mapping đặc biệt bằng IP đoán |
| Docker Engine Linux native hỗ trợ `host-gateway` | Dùng `extra_hosts` trong file override riêng cho Linux |
| Engine quá cũ không hiểu `host-gateway` | Nâng cấp nếu được phép, hoặc dùng endpoint/gateway được cấp rõ theo môi trường; không dựa vào IP hard-code chung |
| Hai service cùng Compose network | Gọi **service name**, ví dụ `http://web:80`; không đi vòng qua host |
| Kết nối tới database host thật | Cấu hình URL, TLS, firewall, quyền tối thiểu và endpoint rõ; `host.docker.internal` chỉ là một phần bài toán |

Trong một repository dùng cả Linux và Docker Desktop, nên giữ Compose **base file độc lập nền tảng** và đưa Linux mapping vào một override. Như vậy Desktop không bị ép dùng một route vốn chỉ phù hợp với Linux Engine.

## 5. `ports` là host → container, không phải container → host

Ví dụ:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18084:80"
```

Mapping này có ý nghĩa **host TCP port 18084 → container port 80**, trong giới hạn platform và network policy. Nó không giúp một container tự kết nối tới **dịch vụ chạy trên host port 18083**; đó là chiều ngược lại và cần tuyến/mapping host như các phần trước.

Ba cách gọi không nên tráo đổi:

```text
Container probe → container web:
    http://web:80

Docker host → container web đã publish port:
    http://127.0.0.1:18084

Container probe → tiến trình chạy trên Docker host:
    http://host.docker.internal:18083
    (phải có DNS/mapping, host listener và firewall phù hợp)
```

Một Compose service có thể nghe cổng nội bộ mà **không** khai báo `ports`. Các container chung user-defined bridge network vẫn liên lạc qua tên service khi process lắng nghe đúng interface. `expose` cũng không phải cách tạo firewall rule bắt buộc cho kết nối nội bộ.

### Host port cố định và nhiều replica

Nếu `web` có hai replica cùng đòi bind `127.0.0.1:18084` trên **cùng host**, port collision có thể xảy ra. Muốn nhiều replica backend, dùng cổng nội bộ và gateway/load balancer phù hợp. Điều này độc lập với `host.docker.internal`, vốn giải quyết hướng container → host.

### Trên remote Docker context, host port thuộc remote host

`docker --context qa-ssh compose up -d` với mapping `127.0.0.1:18084:80` khiến port được publish ở phía **máy chạy Docker daemon QA**, không bảo đảm `curl http://127.0.0.1:18084` trên laptop tới được. Để truy cập, cần cơ chế mạng hợp lệ như VPN, ingress hoặc SSH tunnel được phê duyệt; không nên đổi bind address thành `0.0.0.0` chỉ để vượt qua nhầm lẫn về máy đích.

## 6. `network_mode: host`: ý nghĩa, lợi ích và giới hạn

Trên Docker Engine Linux native, `network_mode: host` cho container dùng **network namespace của Linux host**, thay vì tạo interface bridge/NAT riêng cho container:

```yaml
services:
  netprobe:
    image: alpine:3.20
    network_mode: host
    command:
      - sh
      - -ec
      - "wget -qO- http://127.0.0.1:18083/probe.txt"
```

Trên Linux host networking thực, `127.0.0.1:18083` của container trỏ tới listener trên **Linux host**. Điều này khác hẳn bridge mode, nơi `127.0.0.1` luôn thuộc riêng container. Nhưng **host network là lựa chọn kiến trúc mạng**, không phải cách sửa DNS `host.docker.internal` trong mọi trường hợp.

### Những giới hạn quan trọng

- **Không kết hợp với `ports` trên cùng service.** Host mode không có NAT/publish port theo cách bridge mode; tùy Compose/Engine, việc dùng `ports` cùng `network_mode: host` bị từ chối hoặc không có ý nghĩa như mong muốn.
- **Không kết hợp với `networks` trên chính service host-mode** như một service bridge thông thường. Host-mode không tham gia Compose user-defined network theo cùng ngữ nghĩa.
- **Không mặc định dùng service-name DNS của Compose bridge.** Gọi `http://db:5432` qua Compose DNS nội bộ không được bảo đảm với một container đã chuyển sang host mode; cần endpoint mà host namespace thật sự định tuyến được.
- **Port có thể xung đột trực tiếp với process của host.** Hai container host-network cùng cố listen TCP port `8080` trên một host sẽ tranh nhau giống hai process host.
- **Giảm cô lập network.** Container host-mode có thể nhìn/tham gia nhiều bề mặt mạng của host hơn bridge mode. Không cấp thêm quyền, secrets hoặc Docker socket một cách tùy tiện.
- **Không tạo đa host networking.** Host mode trên remote daemon Linux chia sẻ namespace của **remote host**, không của máy chạy CLI.

### Docker Desktop có hỗ trợ host mode không?

Những phiên bản Docker Desktop mới có hỗ trợ **host networking theo tính năng và setting cụ thể** cho Linux containers, nhưng không mặc định mọi bản đều đã bật. Hành vi được triển khai qua kiến trúc Docker Desktop và có các giới hạn so với host namespace Linux native, bao gồm các vấn đề về interface/địa chỉ và chế độ bảo mật.

Vì vậy:

1. Xem phiên bản Docker Desktop, Linux/Windows container mode và settings host networking **ngay trên máy thử nghiệm**.
2. Thử một kết nối **TCP/UDP** có kiểm soát trước khi cho rằng tất cả ứng dụng network-layer sẽ hoạt động giống Linux.
3. Không suy rằng host-mode container trên Desktop có thể bind mọi IP interface vật lý của macOS/Windows hoặc dùng raw socket như Linux native.
4. Nếu môi trường không hỗ trợ host mode hoặc tính năng bị chặn bởi chính sách, chọn bridge network + `ports` / `host.docker.internal` hoặc endpoint chuyên dụng.

**Windows containers** không được gộp chung với Linux containers trong bảng này. Các Windows networking drivers và host/process isolation có semantics riêng; không đưa `network_mode: host` của Linux vào Compose file Windows rồi coi nó chắc chắn được hỗ trợ.

## 7. Lab có thể tái tạo: kiểm tra ba hướng kết nối

Lab này dùng:

1. `web` — Nginx trong Compose, nghe container port `80` và publish `127.0.0.1:18084` trên host.
2. `probe` — client dùng image `curlimages/curl`, chạy một lần theo profile `tools` để quan sát DNS/TCP/HTTP.
3. **Host HTTP server** — Python chạy **ngoài Docker container**, nghe `18083` và phục vụ một file marker không nhạy cảm.

Không dùng database thật, Docker socket, cloud token hoặc volume cần giữ. Lab cần một máy phát triển local Docker Engine/Desktop; với remote context, phải chuyển cách dựng HTTP server sang **host của remote daemon** nếu muốn kiểm tra đúng hướng container → daemon host.

### 7.1. Cấu trúc file lab

```text
host-connect-lab/
├── compose.yaml
├── compose.linux.yaml
├── compose.host-linux.yaml
└── public/
    └── probe.txt
```

**Lưu ý:** Những file trên là **đầu ra người học tự tạo khi làm lab**, không phải file mà Worker của hệ thống bài học được phép tạo trong STEP 4.

### 7.2. Tạo HTTP server thử nghiệm trên host

Trong thư mục `host-connect-lab`, chuẩn bị marker:

```bash
mkdir -p public
printf 'HOST_HTTP_OK\n' > public/probe.txt
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path .\public | Out-Null
Set-Content -Path .\public\probe.txt -Value 'HOST_HTTP_OK'
```

Mở **một terminal riêng ở đúng thư mục lab** và chạy Python HTTP server từ host (Bash/Zsh/WSL2):

```bash
python3 -m http.server 18083 \
  --bind 0.0.0.0 \
  --directory public
```

Trên Windows PowerShell nếu có Python Launcher:

```powershell
py -3 -m http.server 18083 --bind 0.0.0.0 --directory public
```

Để terminal đó tiếp tục chạy trong lúc làm bài. `--bind 0.0.0.0` phục vụ mục đích test từ container qua IP host, nhưng **cũng có thể cho thiết bị khác trên LAN truy cập nếu firewall cho phép**. Chỉ phục vụ file marker công khai trong thư mục `public`, không đặt secrets ở đó, dùng mạng test/trusted và dừng bằng `Ctrl+C` ngay khi hoàn tất. Nếu chính sách mạng không cho phép listener trên `0.0.0.0`, hãy dùng interface test riêng có kiểm soát hoặc bỏ bài host-server thay vì tắt firewall.

Trên terminal host khác:

```bash
curl --noproxy '*' -fsS \
  http://127.0.0.1:18083/probe.txt
```

Kỳ vọng:

```text
HOST_HTTP_OK
```

Điều này chỉ chứng minh HTTP server có thể được gọi từ **máy host**, chưa chứng minh container kết nối được. Nếu host-side curl đã thất bại, xử lý Python/process/port trước; đừng sửa Compose networking vội.

### 7.3. File `compose.yaml` dùng chung cho Docker Desktop và Linux Engine

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18084:80"
    networks:
      - lab_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  probe:
    image: curlimages/curl:8.11.1
    profiles: ["tools"]
    entrypoint: ["curl"]
    command: ["--version"]
    networks:
      - lab_net

networks:
  lab_net: {}
```

Trong `compose.yaml`:

- `web` và `probe` ở **cùng network `lab_net`**, nên `probe` dùng tên service `web` mà không cần host DNS hay publish port.
- `web` publish `127.0.0.1:18084:80` để **host** gọi HTTP vào container. Mapping chỉ dành cho loopback host theo cơ chế Engine/Desktop.
- `probe` không chạy khi chỉ `up -d web`; nó thuộc profile `tools` nhưng có thể được **target trực tiếp** bằng `docker compose run --rm probe ...`.
- Network lab **không đặt `internal: true`**, vì bài đang cần kiểm tra kết nối container → host. Với network internal, một số đường egress có thể bị chặn, làm kết quả test không đại diện cho đường đi bình thường.
- Healthcheck `web` gọi Nginx từ **chính web container**, không nhầm host port `18084` với container port `80`.

### 7.4. Linux override: `compose.linux.yaml`

Chỉ dùng khi Docker Engine Linux native không tự cung cấp `host.docker.internal` và hỗ trợ `host-gateway`:

```yaml
services:
  probe:
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

File này chỉ **bổ sung host mapping cho service `probe`**. Không dùng làm file Compose duy nhất vì thiếu định nghĩa đầy đủ `web`/network. Chạy theo thứ tự `-f compose.yaml -f compose.linux.yaml` để Compose merge cấu hình.

### 7.5. Kiểm tra model trên đúng Docker daemon

Trước khi tạo container:

```bash
docker context show
docker info --format 'os={{.OSType}} platform={{.OperatingSystem}}'
docker compose version
docker compose -p host-connect-lab -f compose.yaml config --quiet
```

Với Linux native dùng thêm:

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  config --quiet
```

`config --quiet` bắt lỗi Compose model nhưng **không xác nhận** DNS `host.docker.internal` được map đúng, host firewall cho phép hay Python HTTP server đang chạy.

Nếu `docker context show` đang chỉ tới remote daemon/shared production, **dừng trước `up`**. Project name `host-connect-lab` cũng chỉ là ví dụ; khi dùng shared QA daemon phải bảo đảm nó chưa thuộc một job khác.

## 8. Chạy lab trên Docker Desktop

Các lệnh phần này dùng **Docker Desktop với Linux containers** và tên `host.docker.internal` built-in. Không thêm Linux override trước khi kiểm tra cách Desktop cung cấp tên.

### Bước 1 — Dựng Nginx container

```bash
docker compose -p host-connect-lab -f compose.yaml up -d web
docker compose -p host-connect-lab -f compose.yaml ps -a
```

Đợi `web` healthy. Kiểm tra **host → container**:

```bash
curl --noproxy '*' -i http://127.0.0.1:18084/
```

Kỳ vọng HTTP `200` và trang mặc định Nginx. Nếu port `18084` đang bị chiếm, Compose có thể báo bind failure; đổi host port của lab, đừng tắt process khác một cách tùy tiện.

### Bước 2 — Container → container bằng service-name DNS

```bash
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -fsS http://web:80/
```

Kỳ vọng có nội dung trang Nginx. Nó đi qua **Compose network và tên service `web`**, không phụ thuộc `host.docker.internal`. Nếu test này fail, kiểm tra `web` state/network trước khi debug đường đi từ container ra host.

### Bước 3 — Container → host HTTP server

Host Python server từ phần 7 phải đang chạy:

```bash
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://host.docker.internal:18083/probe.txt
```

Kỳ vọng body có `HOST_HTTP_OK`, và ở chế độ verbose, curl báo tên `host.docker.internal` resolve thành IP nội bộ rồi mở TCP connection. **IP cụ thể không nên hard-code** vì phụ thuộc Docker Desktop version/network.

Nếu `curl` trả `Could not resolve host` trên Desktop, xác minh Linux containers mode, phiên bản Desktop, DNS của container và settings. Nếu resolve nhưng timeout, kiểm tra host listener, firewall/VPN và policy; nếu trả HTTP `404`, server có thể đang phục vụ sai thư mục/đường dẫn, không nhất thiết do Docker network.

## 9. Chạy cùng lab trên Docker Engine Linux native

Trên Linux Engine không có mapping Desktop, dùng base file **và** override để tạo `host.docker.internal` qua `host-gateway`.

### Bước 1 — Dựng `web`, kiểm tra hướng host → container

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  up -d web

curl --noproxy '*' -i http://127.0.0.1:18084/
```

Nếu trên host local cùng daemon, kỳ vọng HTTP `200`. Lệnh `curl` ở host chưa chứng minh container có route đến host.

### Bước 2 — Kiểm tra service DNS

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  run --rm -T probe -fsS http://web:80/
```

Đây là test container → container; nếu chạy, user-defined bridge network và Docker DNS đang đáp ứng đường đi cơ bản.

### Bước 3 — Kiểm tra host mapping và TCP

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://host.docker.internal:18083/probe.txt
```

Kỳ vọng `HOST_HTTP_OK` nếu `host-gateway` được Engine nhận, Python server nghe trên interface container-reachable và firewall cho phép. Với daemon đã đặt `host-gateway-ip` tùy chỉnh, rootless networking hoặc chính sách nftables/iptables, đường đi có thể khác mặc định.

Nếu lệnh bị từ chối vì không hiểu `host-gateway`, kiểm tra Docker Engine version/daemon; không “sửa” bằng cách mượn ngẫu nhiên `172.17.0.1` từ một blog rồi áp lên mọi máy.

### Bước 4 — Quan sát network và mapping thực

```bash
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  ps -a

docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  port web 80

docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  ps -q web
```

Lấy `CONTAINER_ID` từ lệnh cuối rồi xem network của `web`:

```bash
docker inspect CONTAINER_ID \
  --format '{{json .NetworkSettings.Networks}}'
```

`CONTAINER_ID` chỉ là placeholder, không chạy nguyên văn. `docker compose port` trả mapping published port; `docker inspect` cho network metadata và IP container. **IP container không phải địa chỉ bền vững** để ứng dụng hard-code; service-name DNS là cách dùng bình thường trong Compose network.

## 10. Lab tùy chọn: chứng minh `network_mode: host` trên Linux

Phần này **chỉ thực hiện** trên **Docker Engine Linux native được phép dùng**. Docker Desktop mới có thể hỗ trợ một phần host networking khi bật setting, nhưng không lấy kết quả Desktop để kết luận tương đương Linux host namespace. Không chạy trên Windows containers hoặc remote daemon không được phê duyệt.

### 10.1. Tạo `compose.host-linux.yaml`

```yaml
services:
  hostprobe:
    image: alpine:3.20
    profiles: ["host-mode"]
    network_mode: host
    command:
      - sh
      - -ec
      - |
        echo "Testing host localhost from Linux host networking"
        wget -qO- http://127.0.0.1:18083/probe.txt
```

Không có `ports`, `networks` hay `extra_hosts` ở service này; việc thiếu chúng **có chủ đích** vì container đã dùng host network namespace.

### 10.2. Chạy riêng một one-off host-mode container

Trong khi Python HTTP server **trên cùng Linux host với Docker Engine** vẫn đang chạy:

```bash
docker compose -p host-network-demo \
  -f compose.host-linux.yaml config --quiet

docker compose -p host-network-demo \
  -f compose.host-linux.yaml \
  run --rm -T hostprobe
```

Kỳ vọng:

```text
Testing host localhost from Linux host networking
HOST_HTTP_OK
```

Điều này chứng minh một process chạy trong container host-network gọi được listener ở `127.0.0.1:18083` của **Linux Docker host**. Nó **không** chứng minh host networking đa node, không kiểm tra Docker Desktop Windows/macOS theo cách tương đương, và không chứng minh container có khả năng tự bảo vệ quyền truy cập.

### 10.3. So với bridge mode

Trong bridge mode, một container bình thường gọi `127.0.0.1:18083` sẽ cố kết nối **bên trong chính container**. Nếu không có server lắng nghe ở đó, bạn sẽ thấy `Connection refused`, ngay cả khi host đang có Python server.

Trong host mode Linux, container không có bridge network namespace riêng như bình thường; vì vậy `localhost` trỏ host. Đổi sang host mode để “làm cho localhost hoạt động” cũng đồng thời đổi cách chia sẻ port, cô lập và service discovery. **Đây là trade-off**, không phải giải pháp mặc định cho tất cả service trong Compose.

### 10.4. Dọn lab

Sau khi hoàn tất các phép thử và lưu log cần thiết:

```bash
docker compose -p host-connect-lab -f compose.yaml down

# Chỉ cần nếu bạn có tạo project từ file Linux override:
docker compose -p host-connect-lab \
  -f compose.yaml -f compose.linux.yaml \
  ps -a
```

Lab không khai báo named volume. Không dùng `docker system prune` hoặc `docker network prune` trên daemon chia sẻ chỉ vì muốn dọn demo. Dừng Python HTTP server ở terminal riêng bằng `Ctrl+C` để đóng host listener `18083`.

## 11. Những khác biệt quan trọng của Windows, WSL2 và macOS

### Docker Desktop Windows chạy Linux containers qua WSL2

Trên Windows với Docker Desktop WSL2 backend, bạn thường có ít nhất ba khái niệm “host”:

```text
Windows host (PowerShell, Windows services)
        │
        ├── WSL2 Linux distro (Ubuntu/Debian ...)
        │       └── shell và ứng dụng Linux có thể chạy tại đây
        │
        └── Docker Desktop backend / Linux Engine
                └── Compose containers
```

Một service Windows chạy ở `127.0.0.1:18083` không tự có cùng network namespace với Linux container. Docker Desktop cung cấp `host.docker.internal` để container đi tới host theo đường hỗ trợ của Desktop, nhưng kết quả còn phụ thuộc chế độ WSL2 networking, bind address và Windows Defender Firewall/VPN. Nếu bạn chạy một HTTP server **bên trong WSL2 distro**, đường kết nối từ Docker Desktop container đến service đó có thể **khác với** đường đến một Windows process; kiểm tra riêng thay vì mặc định chúng là một host duy nhất.

Nếu bạn cài **Docker Engine native trong WSL2 distro** thay vì dùng Docker Desktop integration, hãy xử lý nó như **Linux Engine trong namespace VM WSL2**. Khi đó `host-gateway` có thể trỏ tới host phía WSL2 Engine, **không** mặc định là địa chỉ Windows host. Các chế độ NAT/mirrored networking của WSL2 thay đổi đường đi từ distro tới Windows; cần kiểm tra theo bản Windows/WSL2 thực tế.

### macOS với Docker Desktop

Containers Linux thường vận hành trong VM của Docker Desktop, không trực tiếp trong network namespace macOS. Docker Desktop điều phối port publishing và cung cấp `host.docker.internal` cho đường container → macOS host. Lệnh `ip addr` hoặc một IP bridge trong Linux VM không phải địa chỉ vật lý của Mac; thay đổi network interface của macOS/VPN có thể ảnh hưởng routing và firewall.

Host networking, nếu bản Desktop hỗ trợ và setting được bật, vẫn có các hạn chế khác native Linux; đừng dùng nó để đòi container bind một địa chỉ interface macOS không có trong Linux VM.

### Windows containers không phải Linux containers

Trên Windows container mode, image Alpine/Nginx Linux trong lab **không chạy như trên Linux Engine**. Windows container networking có network drivers, isolation modes và behavior DNS/ports riêng. Nếu tổ chức cần Compose với Windows containers, chọn image tương thích, kiểm tra khả năng Compose/network mode cụ thể, và viết bộ test Windows riêng; **không giả định** Docker Desktop `host.docker.internal` hoặc Linux `network_mode: host` sẽ có cùng semantics.

### Vì sao không khuyến nghị dùng IP “tìm được hôm nay”?

WSL2, Docker Desktop và VPN có thể thay địa chỉ private khi restart VM, đổi mạng hoặc nâng bản. Không viết `DB_HOST=172.x.x.x` trong một Compose file được chia sẻ nếu IP đó chỉ là kết quả ngẫu nhiên của một máy. Ưu tiên **service DNS**, tên đặc biệt do nền tảng hỗ trợ hoặc endpoint test có quản trị; với remote service cần DNS/TLS/credential phù hợp.

## 12. Hướng debug theo lớp: DNS → TCP → HTTP → ứng dụng

Khi `curl http://host.docker.internal:18083` thất bại, đừng sửa mọi thứ cùng lúc. Thu bằng chứng theo tầng:

```text
Đúng Docker daemon và nền tảng?
  │
  ├─ Không → sửa context/endpoint, container OS mode
  │
  ▼
Container có resolve host.docker.internal?
  │
  ├─ Không → Desktop DNS / Linux extra_hosts:host-gateway
  │
  ▼
Có TCP route và listener tại IP:port đó?
  │
  ├─ Không → host bind address, firewall, VPN, rootless,
  │          routing, port, remote daemon
  │
  ▼
Có nhận được HTTP status/body?
  │
  ├─ Không → TLS/SNI, proxy, HTTP path/virtual host
  │
  ▼
Ứng dụng trả đúng dữ liệu/nghiệp vụ?
  │
  ├─ Không → dependency, database, secret, logic
  │
  ▼
PASS trong phạm vi phép thử đã thực hiện
```

### Bước A — Xác minh lệnh đang tới đúng daemon

```bash
docker context show
docker info --format 'name={{.Name}} os={{.OSType}} platform={{.OperatingSystem}}'
docker compose -p host-connect-lab -f compose.yaml ps -a
```

Docker Desktop Linux VM, native Linux Engine và remote daemon có kết quả/đường đi khác nhau. Nếu đang kết nối tới remote daemon, host Python server trên laptop không phải đích đương nhiên của container.

### Bước B — Xem Compose model hiệu lực và Docker network

```bash
docker compose -p host-connect-lab -f compose.yaml config --quiet
docker compose -p host-connect-lab -f compose.yaml ps -a
docker compose -p host-connect-lab -f compose.yaml port web 80
```

Trên Linux override, luôn dùng **cùng tập `-f` theo cùng thứ tự** khi kiểm tra. Nếu có `network_mode: host`, không dựa vào Compose service-name DNS hoặc port publishing của bridge như trước.

### Bước C — Dùng curl verbose từ đúng network namespace

```bash
# Từ one-off container cùng Compose network:
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://web:80/

# Docker Desktop: container → host
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -v --noproxy '*' \
  --connect-timeout 3 --max-time 8 \
  http://host.docker.internal:18083/probe.txt
```

`--noproxy '*'` buộc curl bỏ qua HTTP proxy do môi trường có thể cấp khi test URL nội bộ; nếu production thật **cần** proxy hợp lệ, hãy kiểm tra đường đi được thiết kế thay vì tắt proxy vĩnh viễn. Một proxy sai có thể làm request đi qua host khác và gây kết luận nhầm DNS/network.

Phân biệt log curl:

| Thông báo | Phạm vi lỗi nên kiểm tra |
| --- | --- |
| `Could not resolve host` | DNS, `/etc/hosts`, extra_hosts, tên service, Docker DNS |
| `Connection refused` | Host/IP:port có route nhưng không có TCP listener nhận kết nối hoặc bị reject |
| `Connection timed out` | Firewall drop, route/VPN, host không đáp ứng hoặc TCP không tới đích |
| `HTTP 404` | TCP/HTTP đã đi tới một web server, nhưng path/route sai |
| `HTTP 401/403` | Network có thể đã thông, nhưng auth/ACL ứng dụng từ chối |
| `HTTP 502/503` | Proxy/upstream hoặc dependency/backend chưa sẵn sàng |
| `TLS certificate verify failed` | TLS hostname, CA, certificate hoặc proxy; không tắt verify để che lỗi |
| `Could not connect to server` | Mở rộng xem DNS, IP, port, listener, firewall và context |

**Không kết luận tất cả lỗi `Connection refused` là Docker bridge bị hỏng.** Chúng thường do service host bind sai interface, app chưa start hoặc gọi nhầm port.

### Bước D — Kiểm tra phía host

Đầu tiên thử `curl http://127.0.0.1:18083/probe.txt` trên **host thật đang chạy Python server**, sau đó kiểm tra lệnh `ss`/`lsof`/`Get-NetTCPConnection` tương ứng nền tảng để biết listener bind ở interface nào.

Nếu host curl thành công nhưng container curl thất bại, mới phân tích `host.docker.internal`, `extra_hosts`, host route, firewall và container platform. Không mở port public hoặc cấp quyền Docker privileged chỉ vì một diagnostic chưa chạy.

## 13. Host networking không thay thế hệ thống mạng production

Khi Compose vận hành nhiều service, cách mặc định thường phù hợp hơn là user-defined bridge networks:

```yaml
services:
  api:
    image: example/api:1.0
    networks: [app_net, data_net]
  db:
    image: example/db:1.0
    networks: [data_net]

networks:
  app_net: {}
  data_net:
    internal: true
```

Đây chỉ là **đoạn minh họa topology**, không phải lab đầy đủ: image `example/*` chỉ là placeholder. API kết nối database qua `db:5432` trên `data_net`; không cần host networking để truy cập service `db`. Tách network dữ liệu giúp giảm một số đường kết nối, nhưng **không thay thế TLS, SQL GRANT, firewall, backup hay secrets**.

### Khi nào nên tránh host mode?

- Service cần cùng một stack trên Linux và Docker Desktop với hành vi mạng nhất quán.
- Nhiều replica cần lắng nghe cùng container port nhưng **không** cùng host port.
- Bạn cần service-name discovery và phân đoạn network của Compose.
- Chỉ cần gọi một HTTP service ở host; `host.docker.internal` / host-gateway hoặc endpoint cụ thể thường ít phá mô hình mạng hơn.
- CI có nhiều job trên một daemon: host-mode ports và process có thể tranh nhau trực tiếp.
- Yêu cầu bảo mật cần network isolation rõ giữa frontend, backend, DB và host.

### Khi nào host mode có thể được cân nhắc?

Một ứng dụng cần semantics host network Linux rõ ràng như quan sát giao thức, một số discovery/broadcast hoặc xử lý network đặc thù; và bạn hiểu giới hạn isolation, port conflict, privileges và topology của Engine. Trong trường hợp đó, phải **test trên đúng platform đã triển khai**, dùng quyền tối thiểu và không mặc định lặp lại cùng Compose file trên Desktop/Windows.

Với production có nhiều host, `network_mode: host` **không** làm network của các host trở thành một mạng chung. Để các container trên host A và host B giao tiếp, cần routing, ingress/overlay hoặc hạ tầng mạng được thiết kế riêng.

## 14. Kiểm thử CI và quản lý cấu hình đa nền tảng

Một repository triển khai cho nhiều hệ điều hành nên tách những phần **portable** khỏi phần cần override:

```text
compose.yaml                 → service/network/volume/healthcheck chung
compose.linux.yaml           → host-gateway mapping cho Engine Linux
compose.host-linux.yaml     → bài test host mode chỉ dành Linux phù hợp
CI variables                → Docker context/Engine/platform/permission
```

### Kiểm thử theo ma trận nền tảng

| Kiểm thử | Docker Desktop Linux containers | Linux Engine native | Windows containers |
| --- | --- | --- | --- |
| `probe → web:80` qua Compose DNS | Dùng base file | Dùng base file hoặc base + override | Cần image và Compose test riêng |
| Host → published `127.0.0.1:18084` | Kiểm tra Desktop port forwarding | Kiểm tra Linux published port | Kiểm tra Windows networking/driver |
| `probe → host.docker.internal:18083` | Kiểm tra DNS built-in + host listener | Dùng `extra_hosts: host-gateway`, kiểm tra route/firewall | Không giả định có mapping như Linux containers |
| `network_mode: host` | Chỉ khi Desktop version/setting hỗ trợ, có giới hạn | Test native Linux host namespace | Không suy semantics từ Linux host mode |
| Remote daemon | Host là Engine remote/VM tương ứng | Host là Engine remote | Địa chỉ và cơ chế Windows remote phải kiểm chứng riêng |

Trong CI, không cần chạy một test mà nền tảng **không hỗ trợ**, nhưng việc skip phải có lý do và ghi rõ coverage còn thiếu. Không báo “Compose network portable” chỉ vì `docker compose config --quiet` PASS: lệnh đó kiểm tra model, không thực hiện DNS/TCP/HTTP qua các platform.

### Khung lệnh CI tối thiểu

```bash
set -eu

docker context show
docker compose version
docker compose -p host-connect-lab -f compose.yaml config --quiet
docker compose -p host-connect-lab -f compose.yaml up -d web

# Kiểm tra service discovery trong network Compose.
docker compose -p host-connect-lab -f compose.yaml \
  run --rm -T probe -fsS http://web:80/ >/dev/null

docker compose -p host-connect-lab -f compose.yaml ps -a
```

Đây chỉ là **smoke test nội bộ**; để kiểm thử container → host, runner còn cần host HTTP server được provision trước, đúng firewall, Docker context và override. Không chạy `down --volumes` hay `docker system prune` trên shared runner. Nếu có volume DB, phải bảo vệ dữ liệu bền vững và không để test chạm production credentials/endpoints.

### Khi debug network, đừng vô tình làm lộ secrets

`docker inspect` và `docker compose config` có thể in environment, mounts, port mapping và đường dẫn secrets. Chỉ xuất các field cần thiết; không log token/password hoặc URL có credential. Tạm chạy HTTP server để test thì chỉ phục vụ marker công khai, đóng ngay sau khi thử. Trong môi trường thật, kết nối host service cần authentication/TLS và hạn chế egress; một route thành công về mặt TCP **không** có nghĩa truy cập đó được phép.

## 15. Ma trận lỗi thường gặp và hướng khắc phục

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/sửa |
| --- | --- | --- |
| Container gọi `localhost:5432` mà DB là service khác | Loopback thuộc container đang gọi | Dùng `db:5432` qua Compose network chung |
| `host.docker.internal` không resolve trên Linux native | Chưa map hostname, Engine cũ | `extra_hosts: host-gateway` trên Engine hỗ trợ, hoặc endpoint host rõ ràng |
| Desktop có DNS nhưng host service không tới được | Host server chỉ bind loopback, firewall/VPN hoặc port sai | Kiểm tra listener ở host, route và policy Desktop |
| Linux map `host-gateway` thành công nhưng TCP refused | Server host không lắng nghe trên IP reachable | Bind interface phù hợp theo chính sách; không chỉ sửa DNS |
| Container báo `Could not resolve host: web` | Không chung user-defined network hoặc sai tên service | `docker compose config`, `ps`, inspect networks |
| Host `curl :18084` fail nhưng `probe → web:80` thành công | Port publishing/bind host/firewall/Desktop forwarding | `docker compose port web 80` và listener tại daemon host |
| Docker context từ xa, laptop curl localhost không đến container | Published port thuộc remote host | VPN/ingress/tunnel được phê duyệt, không mặc định localhost laptop |
| `network_mode: host` chạy Linux nhưng `ports` bị lỗi | Host mode không dùng NAT/published ports như bridge | Bỏ `ports` trên service host-mode; kiểm tra port conflict trực tiếp |
| `network_mode: host` không hoạt động trên Desktop | Bản Desktop/setting/container mode không hỗ trợ hoặc hạn chế | Kiểm tra release/settings, dùng bridge + DNS/ports khi phù hợp |
| Host-mode container không resolve `db` | Không tham gia Docker bridge DNS của Compose | Dùng endpoint host-reachable hoặc giữ app ở Compose network |
| Hai replica host-mode không start cùng cổng | Cùng host network namespace, tranh TCP port | Tách cổng/đổi topology hoặc dùng bridge + gateway |
| WSL2 báo một IP host khác sau reboot | WSL2 NAT/mirrored mode/VPN đổi network | Dùng cơ chế DNS/route hợp lệ, không hard-code IP của lần trước |
| Windows container image không chạy Alpine | Engine đang chạy Windows containers | Chọn image/container OS mode đúng, dùng test riêng |
| `curl` nhận HTTP 404 nhưng TCP thông | URL path/host routing sai | Sửa đường dẫn, xác minh root directory của HTTP server |
| `curl` báo TLS certificate error | CA/server name/proxy/TLS sai | Sửa trust/config đúng; không tắt certificate verification |
| `docker compose ps` healthy nhưng nghiệp vụ lỗi | Healthcheck chưa bao gồm DB/API end-to-end | Chạy request, đối chiếu dữ liệu và logs |
| `internal: true` chặn container tới host | Network được thiết kế hạn chế egress | Dùng network thích hợp cho test; không gỡ policy production tùy tiện |

### Checklist trước khi đổi network mode

1. Đúng Docker context, daemon host, Linux/Windows container mode và phiên bản?
2. Đường đi đang kiểm tra là **container → service**, **container → host**, **host → container** hay **client → remote host**?
3. Đích `localhost` thuộc namespace của process nào?
4. DNS có resolve đúng, và TCP listener có đang bind **IP/port đó**?
5. Có firewall, VPN, proxy, rootless Engine hoặc policy mạng hạn chế đường đi không?
6. Host port có bị chiếm hay đang publish ở **máy daemon khác laptop**?
7. Cấu hình `extra_hosts` có chỉ phục vụ Linux native và tránh override Desktop special DNS không?
8. `network_mode: host` có thật được platform hỗ trợ và cần thiết không, hay bridge + service DNS đã đủ?
9. Có đang phá phân đoạn network, tăng quyền hoặc lộ service host ra LAN để chữa một lỗi phát hiện DNS không?
10. Sau khi sửa, đã kiểm chứng từ **đúng container và đúng đường client** cùng một phép thử HTTP/SQL có ý nghĩa chưa?

## 16. Câu hỏi tự kiểm tra

**Câu 1:** Container `api` cần kết nối PostgreSQL `db` cùng Compose network. Nên dùng `localhost:5432` hay `db:5432`? **Dùng `db:5432`.** `localhost` của `api` chỉ tới chính `api`, không tới container database.

**Câu 2:** Vì sao `host.docker.internal` hoạt động trên Docker Desktop nhưng báo không resolve trên Linux Engine thuần? **Vì Desktop cung cấp tên DNS đặc biệt**, trong khi Linux Engine thường cần mapping tường minh như `extra_hosts: "host.docker.internal:host-gateway"` nếu Engine hỗ trợ.

**Câu 3:** `host.docker.internal` đã resolve nhưng `curl` bị refused. Có chắc DNS vẫn sai không? **Không.** DNS đã có kết quả; kiểm tra host listener đang bind interface/port nào và firewall/routing.

**Câu 4:** Container trên Docker Engine Linux native dùng `network_mode: host` gọi `127.0.0.1:18083`. Đó là loopback của ai? **Linux host cùng network namespace.** Với container bridge mode, `127.0.0.1` lại thuộc container.

**Câu 5:** Có thể khai báo `ports: ["18084:80"]` và `network_mode: host` trong cùng service để publish thêm cổng không? **Không theo ý nghĩa bridge mode.** Host network không dùng NAT port publishing như bridge; cấu hình kết hợp là sai hoặc vô nghĩa theo implementation.

**Câu 6:** Docker Desktop macOS có host networking mode nên mặc định container dùng mọi interface macOS giống process native Linux không? **Không.** Desktop chạy Linux VM và có giới hạn/tính năng phụ thuộc phiên bản, phải kiểm chứng cụ thể.

**Câu 7:** Bạn kết nối remote context `qa-ssh` nhưng chạy host Python server trên laptop. Vì sao remote container không gọi được laptop qua `host.docker.internal`? **Vì tên này hướng về phía host của remote Docker daemon/VM**, không tự tìm máy chạy CLI.

**Câu 8:** Từ máy host, `curl http://127.0.0.1:18084/` trả Nginx thành công. Có chứng minh container có thể gọi host HTTP server `18083` không? **Không.** Đó là chiều host → container; cần test container → host riêng.

**Câu 9:** Docker Engine native nằm trong WSL2 có đồng nghĩa `host-gateway` trỏ tới Windows host không? **Không.** Nó thuộc gateway theo cấu hình Engine trong WSL2; đường đi tới Windows còn phụ thuộc WSL2 networking mode và firewall.

**Câu 10:** Vì sao không nên dùng `network_mode: host` chỉ để một app Compose nói chuyện với database Compose khác? **Vì sẽ đổi mô hình cô lập, DNS service discovery và port sharing**, trong khi dùng tên service trên user-defined network thường đơn giản và an toàn hơn.

**Kết luận:** Kiểm tra kết nối tới host trong Docker Compose cần bắt đầu từ **Docker context, network namespace và chiều lưu lượng**. Trên Docker Desktop, `host.docker.internal` thường là đường tới host; trên Docker Engine Linux, có thể cần `extra_hosts: host-gateway`; với `network_mode: host` trên Linux, container chia sẻ host network namespace nhưng đánh đổi cô lập và không còn semantics port publishing/service DNS của bridge. Windows, WSL2, macOS, Desktop Linux VM và remote daemon có những khác biệt phải **kiểm chứng ngay trên nền tảng triển khai**. Hãy đo DNS → TCP → HTTP → nghiệp vụ theo đúng chiều kết nối, giữ port/firewall/secrets trong phạm vi cho phép và ưu tiên Compose service networking cho các service cùng stack thay vì dùng host mode để che một sai sót cấu hình.
