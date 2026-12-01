# Vai trò của daemon.json và kiểm tra trước khi thay cấu hình

## 1. Vì sao một file JSON nhỏ có thể ảnh hưởng nhiều container?

Hãy hình dung một máy chủ đang chạy API, worker, database và các dịch vụ phụ trợ bằng Docker Engine. Người vận hành nhận thấy log container dùng quá nhiều dung lượng, nên muốn thay đổi chính sách logging. Một thao tác tưởng như đơn giản là sửa `/etc/docker/daemon.json` rồi khởi động lại Docker daemon.

Nhưng thay đổi này không tương đương sửa một biến môi trường của riêng API:

- Docker daemon (`dockerd`) chịu trách nhiệm quản lý image, container, mạng, volume và nhiều hành vi mặc định của **cả Engine**.
- Một file `daemon.json` có thể ảnh hưởng đến cách Engine tạo **các container mới**, cách pull image hoặc vị trí lưu dữ liệu.
- Thay đổi một số tùy chọn cần khởi động lại daemon, có thể gián đoạn quản lý container hoặc ảnh hưởng workload trên host.
- File JSON hợp cú pháp vẫn có thể chứa tùy chọn không được daemon phiên bản hiện tại hỗ trợ, mâu thuẫn với cờ dòng lệnh hoặc gây xung đột mạng.
- Một thay đổi sai như chuyển `data-root` mà không có kế hoạch di chuyển dữ liệu có thể khiến Engine nhìn thấy một kho dữ liệu trống, dù dữ liệu cũ chưa bị xóa.

Vì vậy, **kiểm tra trước khi thay cấu hình** là một phần của vận hành an toàn, không phải bước trang trí sau khi sửa file.

```mermaid
flowchart TB
    A["Operator / automation"] --> C["Docker CLI / Docker API"]
    J["daemon.json"] --> D["Docker daemon (dockerd)"]
    F["Flags và service manager"] --> D
    C --> D
    D --> I["Images / storage"]
    D --> N["Networks / ports"]
    D --> V["Volumes"]
    D --> R["Container runtime / logging"]
    P["Compose project"] --> C
    X["Container-specific config"] --> P
```

**Mục tiêu bài học:** hiểu `daemon.json` cấu hình điều gì và không cấu hình điều gì; tìm đúng file theo Linux/rootless/Docker Desktop/Windows; đọc những tùy chọn quan trọng; phân biệt validate JSON với validate daemon settings; xây quy trình preflight–backup–validate–apply–verify–rollback; thực hành kiểm tra một thay đổi logging mà không tự ý làm gián đoạn Docker host.

## 2. `daemon.json` thuộc lớp nào trong kiến trúc Docker?

Docker thường có ba lớp cấu hình dễ bị nhầm:

| Lớp | Đối tượng được điều chỉnh | Ví dụ | Phạm vi ảnh hưởng |
|---|---|---|---|
| **Docker daemon** | Hành vi mặc định/cơ sở hạ tầng của Engine | `/etc/docker/daemon.json`, cờ `dockerd` | Có thể ảnh hưởng nhiều container, image, network trên một Engine |
| **Docker client** | Cách CLI kết nối, xác thực và hiển thị | `~/.docker/config.json`, Docker context | Người dùng/CLI gọi Engine; không trực tiếp định nghĩa mọi daemon setting |
| **Container/application** | User, ports, memory, env, mounts, healthcheck của workload | Dockerfile, `docker run`, `compose.yaml` | Container/service được tạo với cấu hình tương ứng |

### 2.1. Cấu hình daemon khác cấu hình client

`daemon.json` được **Docker Engine daemon** đọc; `~/.docker/config.json` được **Docker CLI** sử dụng, thường chứa thiết lập client, cấu hình credential helper hoặc tham chiếu thông tin xác thực registry.

Không sửa `~/.docker/config.json` để cấu hình `data-root` hoặc network pools của dockerd. Ngược lại, không nhét registry password vào `daemon.json` như cách thay thế an toàn cho quản lý credential client.

Docker context quyết định CLI đang kết nối Engine nào. Nếu terminal đang dùng một **remote context**, sửa `/etc/docker/daemon.json` của laptop có thể không ảnh hưởng gì đến Engine thực đang điều khiển.

### 2.2. Cấu hình daemon khác `compose.yaml`

Docker Compose mô tả các service. Chẳng hạn:

```yaml
services:
  api:
    image: example/api:1.2
    user: "10001:10001"
    ports:
      - "127.0.0.1:8088:8080"
    mem_limit: 512m
    restart: unless-stopped
```

Đây là **ví dụ cấu trúc**, không phải image có thể chạy ngay. `user`, `ports`, giới hạn memory và restart policy của service **không phải những khóa cần đưa vào `daemon.json`**. Daemon có thể cung cấp một số mặc định chung, nhưng Compose/container có cấu hình vòng đời riêng và có thể có các override được hỗ trợ.

### 2.3. Docker daemon và Compose có những tác động độc lập

Ví dụ, sau khi thay mặc định logging của daemon:

- Các container **mới được tạo** có thể dùng driver/options logging mới.
- Các container **đang tồn tại** thường giữ cấu hình logging đã lưu lúc tạo; cần xem `HostConfig.LogConfig` của từng container.
- `docker compose restart` chỉ khởi động lại process trong container hiện có, **không đảm bảo tái tạo container** để nhận logging defaults mới.
- `docker compose up -d` chỉ recreate khi Compose xác định cần thiết hoặc khi được yêu cầu bằng tùy chọn phù hợp; không được giả định mọi container sẽ tự động đổi logging vì daemon đã restart.

Đây là ví dụ điển hình cho việc **“daemon đã áp dụng cấu hình” khác “tất cả workload đã sử dụng cấu hình mới”**.

## 3. Tìm đúng `daemon.json` theo môi trường

### 3.1. Docker Engine rootful trên Linux

Đường dẫn mặc định thường dùng:

```text
/etc/docker/daemon.json
```

File có thể chưa tồn tại khi Docker chạy hoàn toàn theo giá trị mặc định hoặc các cờ khởi động. Không có file không nhất thiết là lỗi.

Docker daemon cũng hỗ trợ tham số `--config-file` để chỉ định một đường dẫn khác. Vì vậy cần kiểm tra **cách daemon thực tế được khởi động**, không chỉ giả định file mặc định đang có hiệu lực.

### 3.2. Docker Engine chạy rootless trên Linux

Với rootless mode, đường dẫn cấu hình thường nằm trong profile người dùng sở hữu daemon, ví dụ:

```text
~/.config/docker/daemon.json
```

Nếu có `XDG_CONFIG_HOME`, vị trí tương ứng có thể là `$XDG_CONFIG_HOME/docker/daemon.json`. Đây là file của **daemon rootless do user đó chạy**, không phải của rootful service dưới `/etc/docker`.

Rootless daemon thường được quản lý bằng systemd **user service** hoặc cơ chế khởi động riêng. Không dùng `sudo systemctl restart docker` theo thói quen nếu Engine đang vận hành là rootless daemon của user.

### 3.3. Docker Desktop trên macOS/Windows

Với Docker Desktop chạy Linux containers, Docker Engine thường chạy trong môi trường Linux do Desktop quản lý. Phần cấu hình daemon được điều khiển qua **Docker Desktop → Settings → Docker Engine** (tên menu có thể thay đổi theo phiên bản), có giao diện chỉnh JSON và quy trình áp dụng/restart riêng.

Không mặc định việc sửa `/etc/docker/daemon.json` trên **hệ điều hành host macOS** hoặc một đường dẫn Windows bất kỳ sẽ cấu hình Engine trong VM Desktop. Docker Desktop còn có settings/policy do tổ chức quản lý; một số tùy chọn có thể bị khóa.

Nếu Windows chạy **Windows containers** với Docker Engine theo thiết lập phù hợp, đường dẫn cấu hình daemon thường được tài liệu hóa ở:

```text
C:\ProgramData\docker\config\daemon.json
```

Không trộn semantics Linux container, Windows container và Windows host. Hãy xác minh `OSType` của Engine trước khi áp dụng các tùy chọn storage, networking hoặc logging.

### 3.4. Bảng tra cứu nhanh

| Môi trường | Vị trí/cách quản lý thường gặp | Cách xác minh quan trọng |
|---|---|---|
| Linux rootful Engine | `/etc/docker/daemon.json`, systemd hoặc service manager | `docker context show`, `dockerd` flags, `systemctl cat docker` nếu dùng systemd |
| Linux rootless Engine | `~/.config/docker/daemon.json` hoặc đường dẫn theo `XDG_CONFIG_HOME` | Xem user sở hữu daemon, user service, context/socket |
| Docker Desktop Linux containers | Màn hình Settings → Docker Engine và chính sách Desktop | Đọc Engine settings trong Desktop, `docker info` |
| Windows containers / Windows Engine | `C:\ProgramData\docker\config\daemon.json` trong mô hình được hỗ trợ | Kiểm tra Docker service và Windows Engine config |
| Remote Docker Engine | File cấu hình **trên host daemon từ xa** | `docker context show`, `docker info`, quyền vận hành remote host |

**Không phải file nào có tên `daemon.json` cũng đang được Engine hiện tại sử dụng.** Phải xác minh đúng host, đúng user, đúng config path và đúng service manager.

## 4. Cú pháp JSON và cách daemon nhận cấu hình

Ví dụ file tối giản cấu hình rotation cho logging driver `json-file`:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Ở ví dụ này:

- `log-driver` chọn logging driver mặc định cho **container mới** nếu không có override khác.
- `log-opts` đặt các option cho driver; với Docker, **giá trị log options trong JSON cần viết dạng chuỗi**, kể cả những giá trị giống số hoặc boolean.
- `"10m"` và `"3"` là **chuỗi JSON**.

### 4.1. Những lỗi JSON cơ bản

JSON yêu cầu:

1. Key và string nằm trong **dấu nháy kép**.
2. Các phần tử và thuộc tính được phân tách bằng dấu phẩy đúng chỗ.
3. **Không có dấu phẩy cuối** trong object/array.
4. **Không có comment** kiểu `//` hoặc `#` trong file JSON chuẩn.
5. Không khai báo trùng cùng một key rồi giả định parser sẽ báo lỗi hoặc ưu tiên bản mình muốn.

Ví dụ **sai cú pháp**, chỉ để đọc:

```text
{
  "log-driver": "json-file",
  "log-opts": {
    "max-file": "3",
  }
}
```

Dấu phẩy sau `"3"` là trailing comma nên JSON không hợp lệ. Một dạng lỗi khác là viết `"max-file": 3`: JSON **vẫn hợp cú pháp**, nhưng đối với `log-opts` của Docker, giá trị số này không đúng kiểu chuỗi được yêu cầu. Vì vậy cần kiểm tra cả **cú pháp JSON** lẫn **schema/ngữ nghĩa Docker daemon**.

### 4.2. `daemon.json` và các cờ khởi động `dockerd` có thể mâu thuẫn

Docker daemon nhận cấu hình từ cả file và command-line flags. Nếu cùng một directive được đặt ở **cả hai nơi**, daemon có thể từ chối khởi động vì cấu hình bị trùng, thay vì tự ưu tiên một bên.

Ví dụ có khả năng gây xung đột:

- Linux systemd unit khởi động `dockerd -H fd://`.
- Người vận hành thêm trường `"hosts"` vào `daemon.json` để thay socket listener.
- Docker phát hiện `hosts` được chỉ định ở cả CLI flag `-H` và file JSON.

**Không tự khắc phục bằng cách bật một TCP socket không mã hóa.** Docker API thường có quyền quản trị rất mạnh trên host; mở `tcp://0.0.0.0:2375` mà không có xác thực/TLS phù hợp là rủi ro nghiêm trọng.

Trước khi thêm khóa như `hosts`, cần xem cách Docker được start. Nếu dùng systemd, có thể quan sát:

```bash
# CHỈ ĐỌC trên Linux host có systemd.
sudo systemctl cat docker
sudo systemctl show docker -p ExecStart
```

Tương tự, các tùy chọn khác có thể được đặt bằng flags, service overrides hoặc chính sách nền tảng. **Một file JSON hợp lệ không bảo đảm daemon khởi động được khi ghép với cấu hình service manager**.

## 5. Những nhóm cấu hình thường gặp và mức độ rủi ro

| Nhóm/khóa ví dụ | Mục đích | Điều cần kiểm tra trước khi thay |
|---|---|---|
| `log-driver`, `log-opts` | Logging mặc định cho container mới | Driver hỗ trợ option nào, log rotation, nhu cầu đọc `docker logs` |
| `data-root` | Đường dẫn lưu trạng thái của Docker Engine | Dung lượng, filesystem, quyền, di chuyển dữ liệu, downtime, backup |
| `storage-driver` | Driver quản lý image/container layers | Tương thích kernel/filesystem, dữ liệu hiện có, phương án migration |
| `default-address-pools` | Dải cấp subnet mặc định cho một số network mới | Trùng subnet LAN/VPN/Kubernetes/CI, còn bao nhiêu địa chỉ |
| `bip` và các thiết lập bridge | Điều chỉnh mạng bridge mặc định | Routing/firewall/port publishing và container connectivity |
| `registry-mirrors` | Chọn registry mirror khi pull image được hỗ trợ | Trust, TLS, availability, cache policy, content identity |
| `insecure-registries` | Cho phép registry có chính sách kết nối kém an toàn hơn | Nguy cơ MITM/giả mạo, ngoại lệ bảo mật có kiểm soát |
| `hosts`, TLS options | Định nghĩa nơi Docker API lắng nghe | Xung đột cờ `-H`, xác thực, quyền truy cập mạng |
| `live-restore` | Giảm gián đoạn container trong một số tình huống daemon không khả dụng | Điều kiện nền tảng, tính năng được hỗ trợ, không bảo đảm zero downtime |
| `debug` hoặc cấu hình metrics | Hỗ trợ quan sát Engine | Dung lượng log, metadata nhạy cảm, endpoint metrics bị lộ |
| `userns-remap` | Ánh xạ UID/GID container theo user namespace | Quyền bind mount/volume, compatibility, ảnh hưởng container cũ |
| `iptables` và firewall-related options | Cách Engine quản lý một phần quy tắc mạng | Port publishing, NAT, định tuyến và chính sách tường lửa |

Danh sách trên không phải đầy đủ mọi khóa/giá trị hợp lệ. **Khả năng hỗ trợ thay đổi theo phiên bản Docker Engine, nền tảng và mode vận hành**; cần tham chiếu tài liệu tương ứng và kiểm tra với binary `dockerd` đang dùng.

### 5.1. `data-root` là lựa chọn có tác động lớn

Ví dụ:

```json
{
  "data-root": "/srv/docker-data"
}
```

Đây là minh họa cú pháp, **không phải yêu cầu đổi data-root để thực hành**. Thay `data-root` làm Docker Engine tra cứu dữ liệu quản lý tại đường dẫn khác. Nếu thư mục mới trống, Engine có thể hiển thị không có image/container/volume trước đó dù dữ liệu cũ vẫn nằm ở nơi cũ.

Không dùng một lệnh copy dữ liệu khi daemon vẫn ghi, không đổi storage driver đồng thời và không tự xóa `/var/lib/docker`. Quy trình chuyển dữ liệu phải xét daemon stop, tính nhất quán, quyền/SELinux, filesystem capabilities, ổ đĩa, rollback và cách xử lý volume.

### 5.2. `storage-driver` không phải một tối ưu vô hại

Thay đổi storage driver có thể khiến image/container layers cũ **không còn nhìn thấy dưới driver mới**, hoặc có ràng buộc filesystem/kernel riêng. Nếu workload stateful dựa vào writable layer thay vì volume đã quản lý, rủi ro càng lớn.

Đối với production, coi thay driver như **migration hạ tầng**: backup, mô hình thử nghiệm, đánh giá ảnh hưởng với container đang chạy, chuẩn bị rollback và cách khôi phục trạng thái. Không gộp thay driver với update logging trong cùng một change nhỏ.

### 5.3. `default-address-pools` tác động lên mạng mới, không tự sửa mạng cũ

Ví dụ:

```json
{
  "default-address-pools": [
    { "base": "172.30.0.0/16", "size": 24 }
  ]
}
```

Đây là **dải ví dụ**, không phải dải subnet nên dùng trên mọi công ty. Một pool `/16` chia thành các mạng `/24` có thể được Engine cấp cho các user-defined networks mới theo cấu hình thích hợp.

Trước khi dùng, phải kiểm tra dải này **không chồng lên LAN, VPN, routing trong cloud, Kubernetes, WSL hoặc network hiện có**. Thay pool không tự đổi địa chỉ của mạng Docker đã tồn tại. Khi cần migrate mạng cũ, phải lập kế hoạch recreate và kiểm tra lại kết nối.

### 5.4. Registry mirrors và “insecure registry” không cùng ý nghĩa

`registry-mirrors` có thể giảm phụ thuộc vào một đường pull hoặc tăng hiệu năng cache cho những trường hợp được hỗ trợ. Mirror vẫn cần quyền, TLS, availability và cơ chế đảm bảo content phù hợp.

`insecure-registries` lại là một ngoại lệ về cách Docker kết nối registry, có thể làm giảm đảm bảo xác thực/transport security. **Không dùng insecure registry để “chữa” chứng chỉ TLS sai trong production** nếu có thể cấu hình CA/certificate hợp lệ.

Kể cả khi pull thành công từ mirror, tag vẫn có thể thay đổi; muốn triển khai đúng artifact đã phê duyệt cần pin digest và kiểm chứng provenance/chữ ký bằng pipeline riêng.

## 6. Kiểm tra trước khi sửa: xác định đúng Engine và trạng thái ban đầu

Không nên bắt đầu bằng `sudo nano /etc/docker/daemon.json` ngay. Trước tiên phải trả lời **“mình đang sửa daemon nào, có workload gì và trạng thái ban đầu ra sao?”**.

### 6.1. Kiểm tra Docker context, client và server

```bash
# Các lệnh chỉ đọc, không thay cấu hình Engine.
docker context show
docker context ls
docker version
docker info
```

Trong `docker version`, phân biệt Client với Server. Nếu không có phần Server hoặc `docker info` báo không kết nối được, phải xử lý kết nối/context hoặc daemon hiện đang hỏng **trước khi thay config**.

Thông tin dạng gọn:

```bash
docker info --format \
  'Engine={{.Name}} OS={{.OSType}} Driver={{.Driver}} Root={{.DockerRootDir}} Log={{.LoggingDriver}}'
```

Kết quả giúp xác định:

- Tên Engine/host mà CLI đang truy cập.
- Linux hay Windows container Engine.
- Storage driver hiện tại.
- Docker Root Dir hiện đang được daemon sử dụng.
- Logging driver mặc định đang được báo cáo.

**Không dùng `DockerRootDir` để tự ý sửa file bên trong thư mục Docker data.** Nó chỉ cho biết nơi daemon quản lý dữ liệu; sửa trực tiếp metadata Docker là rủi ro gây hỏng image/container state.

### 6.2. Lập inventory tác động trước khi khởi động lại

```bash
docker ps -a
docker network ls
docker volume ls
docker system df
```

Tùy môi trường, còn cần ghi nhận:

| Nhóm | Câu hỏi preflight | Tác động cần tính |
|---|---|---|
| Production containers | Container nào đang chạy và service nào không có replica? | Downtime có thể ảnh hưởng người dùng |
| Stateful workloads | Database, volume, upload và dữ liệu đang ghi nằm ở đâu? | Tính nhất quán, backup và phục hồi |
| Networking | Có bridge, overlay, VPN hoặc subnet tùy chỉnh nào? | Trùng dải mạng, mất routing và port publishing |
| Logging | Log driver/options hiện tại là gì? | Thay đổi cách lưu log, đọc log, dung lượng |
| CI/builders | Có builds, pulls, deployment jobs đang chạy? | Job có thể bị ngắt nếu daemon restart |
| Registry | Có mirror/credentials/certificate riêng không? | Pull/build có thể thất bại |
| Remote clients | Có công cụ quản lý Docker API từ xa? | Mất kết nối khi daemon restart |

Một phần inventory nằm **ngoài Docker** như load balancer, alert rules, cron/CI, backup agents. Phải hỏi người quản trị hệ thống đó trước khi thay các tùy chọn có tác động toàn Engine.

### 6.3. Xác định cấu hình hiện hành đến từ đâu

Trên Linux dùng systemd:

```bash
# CHỈ ĐỌC trên host đang thực sự chạy daemon cần thay.
sudo systemctl cat docker
sudo systemctl show docker -p ExecStart

# Đọc file cấu hình chỉ khi nó tồn tại và đúng path.
sudo cat /etc/docker/daemon.json
```

`systemctl cat docker` có thể cho thấy unit chính và drop-ins; `ExecStart` cho biết dòng chạy `dockerd`. Kiểm tra xem daemon có dùng `--config-file` riêng, `-H`, `--data-root` hay flags khác trùng với khóa định thêm vào JSON không.

Không tự sửa unit file/drop-in của Docker chỉ để xử lý một lỗi JSON nếu chưa hiểu cơ chế kích hoạt service. Trên rootless Engine, cần xem **user service** tương ứng; Docker Desktop có cách cấu hình khác.

## 7. Ba mức xác minh: JSON, daemon schema và cấu hình đã có hiệu lực

Một quy trình chất lượng phân biệt ba mức kiểm tra:

```mermaid
flowchart LR
    J["Tệp JSON dự kiến"] --> S{"JSON syntax hợp lệ?"}
    S -->|"Không"| E["Sửa dấu ngoặc / dấu phẩy / kiểu dữ liệu"]
    S -->|"Có"| V{"dockerd --validate đạt?"}
    V -->|"Không"| F["Sửa option, kiểu dữ liệu hoặc version"]
    V -->|"Có"| P["Đánh giá flags, compatibility, impacts"]
    P --> A["Apply trong change window"]
    A --> R{"Docker server và workload đúng?"}
    R -->|"Không"| B["Rollback / recovery"]
    R -->|"Có"| O["Ghi evidence và theo dõi"]
```

### 7.1. Mức 1 — JSON hợp cú pháp

Nếu có `jq`, có thể dùng:

```bash
# Đây là bước parse JSON, không kiểm tra semantics của Docker.
jq -e . daemon.lab.json >/dev/null
```

Lệnh cần có `jq` trong môi trường chạy. Parser JSON thường phát hiện thiếu dấu ngoặc/dấu phẩy hoặc comment không hợp lệ, **không tự biết tên khóa Docker nào được hỗ trợ**.

Nếu không có `jq`, có thể dùng một JSON parser đáng tin cậy khác, nhưng không được thay kiểm tra Docker daemon schema bằng việc chỉ nhìn file bằng mắt.

### 7.2. Mức 2 — Validate bằng chính `dockerd`

Trên Linux Docker Engine có binary hỗ trợ tùy chọn này:

```bash
# Ví dụ validate file lab riêng, không tác động daemon đang chạy.
dockerd --validate --config-file ./daemon.lab.json
```

Với file trên host Engine và quyền đọc phù hợp:

```bash
sudo dockerd --validate --config-file=/etc/docker/daemon.json
```

Khi Docker daemon phiên bản hiện tại hỗ trợ `--validate`, chế độ này dùng để **kiểm tra file cấu hình mà không khởi động một daemon mới**. Dùng `dockerd --help`/tài liệu của đúng phiên bản để xác nhận tham số được hỗ trợ. Trên Docker Desktop laptop có thể **không có `dockerd` binary trực tiếp** trong terminal host; dùng cơ chế validate trong Engine settings/host phù hợp, không cố cài một daemon thứ hai chỉ để kiểm tra.

Quan trọng: `dockerd --validate` kiểm tra tính hợp lệ của file trong phạm vi công cụ, nhưng **không mô phỏng toàn bộ trạng thái runtime, flags systemd, kết nối registry, collision với mạng thật hoặc availability của storage**. Một file vượt qua validation vẫn có thể gây lỗi khi daemon khởi động với môi trường thực.

### 7.3. Mức 3 — Quan sát Engine sau khi áp dụng

Sau khi cấu hình được áp dụng bằng quy trình có kiểm soát:

```bash
docker version
docker info --format \
  'Driver={{.Driver}} Root={{.DockerRootDir}} Log={{.LoggingDriver}}'
docker ps -a
docker network ls
docker volume ls
```

Phải kiểm tra thêm **hành vi cụ thể của thay đổi**, ví dụ tạo container mới và xem logging config, hoặc tạo network thử trong dải dự kiến. `docker info` thành công không chứng minh mọi setting mới hợp lệ về mặt nghiệp vụ.

## 8. Lab không gián đoạn: chuẩn bị file mẫu và validate trước

Lab này **không sửa `/etc/docker/daemon.json`**, không restart Docker daemon và không tạo/xóa container. Nó giúp người học tập trung vào JSON syntax, option types và quy trình kiểm tra ban đầu.

Điều kiện: có trình chỉnh sửa text và một bản `dockerd` hỗ trợ `--validate` nếu muốn chạy bước Docker validation. Khi chỉ có Docker Desktop CLI mà không có binary dockerd, có thể kiểm tra JSON syntax trên máy và chuyển bước validation sang môi trường quản trị Engine được phép.

### 8.1. Tạo thư mục lab riêng

```text
daemon-config-lab/
└── daemon.lab.json
```

Nội dung `daemon.lab.json`:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

`max-size` là ngưỡng dung lượng một file log theo tùy chọn driver; `max-file` là số file log được giữ khi rotation diễn ra theo semantics của `json-file` driver.

**Chọn `json-file` trong lab** vì dễ quan sát cơ chế mặc định trên nhiều Engine. Với hệ thống thực, Docker còn hỗ trợ `local` logging driver với cơ chế lưu/rotation khác. Không đổi driver chỉ vì nhìn thấy ví dụ này.

### 8.2. Validate file lab

Tại thư mục `daemon-config-lab`:

```bash
# Optional nếu jq đã cài.
jq -e . daemon.lab.json >/dev/null

# Trên Linux host có dockerd tương thích:
dockerd --validate --config-file ./daemon.lab.json
```

Lệnh thứ hai không restart daemon đang chạy. Nếu binary không tồn tại, **đừng kết luận JSON không hợp lệ**; đó là vấn đề môi trường kiểm tra. Nếu trả lỗi, đọc đúng nguyên nhân, phiên bản và output trước khi sửa nội dung.

### 8.3. Thử một lỗi cú pháp

Sao chép thành một file **lab riêng** `daemon.invalid.json` với dấu phẩy cuối để học cách báo lỗi:

```text
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
  }
}
```

Vì đây là **JSON sai cú pháp**, trình parser hoặc `dockerd --validate` cần báo lỗi thay vì coi đó là cấu hình có thể áp dụng. Không sao chép ví dụ lỗi này vào file daemon thực.

### 8.4. Thử một lỗi kiểu dữ liệu

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-file": 3
  }
}
```

Đây là JSON hợp cú pháp nhưng **`max-file` được viết dạng number**, không phải string. Với Docker daemon `log-opts` cần kiểu string, nên có thể bị từ chối trong bước validation. Sửa đúng thành `"max-file": "3"`; không lách kiểm tra bằng cách bỏ hẳn log rotation mà không đánh giá tác động.

### 8.5. Ý nghĩa của lab

| Kết quả | Được phép kết luận | Chưa được phép kết luận |
|---|---|---|
| JSON parser báo thành công | Cấu trúc JSON có thể parse | Daemon chấp nhận mọi option |
| `dockerd --validate` thành công | File được binary hiện tại chấp nhận trong phạm vi validation | Restart thực sẽ không gây downtime |
| Service manager không có flags trùng | Giảm rủi ro conflict | Network/storage và dependencies chắc chắn tương thích |
| Sau rollout `docker info` đúng | Engine hiện tại đang báo cấu hình mới | Container cũ tự áp dụng mọi default mới |

**Chỉ khi đủ bốn lớp kiểm tra phù hợp và có kế hoạch rollback**, mới nên triển khai thay đổi lên Engine đang phục vụ workload thật.

## 9. Đánh giá riêng thay đổi logging defaults trước khi áp dụng

### 9.1. Kiểm tra log driver hiện tại

```bash
docker info --format 'DefaultLoggingDriver={{.LoggingDriver}}'
```

Ở một Engine không tùy chỉnh, default logging driver thường là `json-file`. Nhưng không nên mặc định tất cả Engine đều như vậy: Docker Desktop, hạ tầng do tổ chức quản lý và từng container có thể có cấu hình khác.

Để xem một container đang chạy thực dùng driver/options gì:

```bash
# Thay CONTAINER_THUC bằng tên/ID container đã tồn tại.
docker inspect CONTAINER_THUC \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}'
```

Vì `LogConfig` được lưu trong container config, việc thay default của daemon **không đảm bảo** chỉnh lại những container cũ đã tồn tại.

### 9.2. Rotation giải quyết một phần bài toán disk pressure

Với `json-file`, nếu không cấu hình rotation, log có thể tiếp tục tăng tới giới hạn tài nguyên lưu trữ. Thêm `max-size` và `max-file` giúp giới hạn số lượng/kích thước file do driver quản lý theo policy, nhưng:

- Log lịch sử có thể đã rất lớn, cần kế hoạch retention và kiểm tra thực tế.
- Một container cũ có thể vẫn giữ logging settings cũ.
- Các driver như `journald`, `fluentd`, `awslogs`, `local` có option/behavior khác nhau.
- Không phải mọi driver đều hỗ trợ `docker logs` và rotation theo cùng cách.
- Không nên xóa thủ công các file trong thư mục lưu trữ nội bộ Docker để giải quyết disk pressure.

### 9.3. “Có log” không đồng nghĩa “đã lưu log an toàn”

Nếu log có secret, access token hoặc dữ liệu cá nhân, rotation chỉ giới hạn dung lượng, **không giải quyết yêu cầu bảo mật và tuân thủ**. Cần chính sách phân loại log, redaction, access control, retention, đồng bộ về collector và backup nếu có yêu cầu.

Trong production, nên có metric về disk usage, log throughput, drop/error và độ trễ khi đẩy log sang hệ thống quan sát. Một thay đổi từ `json-file` sang driver khác có thể tác động tới đường thu thập log hiện tại.

## 10. Quy trình thay `daemon.json` trên Linux Engine có systemd

Đây là **runbook có kiểm soát dành cho người quản trị**, không phải một script nên sao chép rồi chạy ngay trên production. Các lệnh ảnh hưởng tới service được phân biệt rõ; trước khi sử dụng phải xác minh chính sách vận hành, quyền được cấp và thời gian bảo trì.

```mermaid
flowchart TD
    A["Preflight: đúng host/context và impact"] --> B["Lưu config gốc / tạo backup"]
    B --> C["Chuẩn bị file candidate"]
    C --> D{"Validate JSON và dockerd config?"}
    D -->|"Không"| E["Sửa candidate, không restart"]
    E --> C
    D -->|"Có"| F["Kiểm tra flags + compatibility"]
    F --> G["Change approval / maintenance window"]
    G --> H["Áp dụng file candidate"]
    H --> I["Restart daemon theo runbook"]
    I --> J{"Engine và workload ổn?"}
    J -->|"Không"| K["Rollback config và phục hồi"]
    J -->|"Có"| L["Ghi evidence, theo dõi và kết thúc"]
```

### 10.1. Bước 1 — Thu thập trạng thái và xác nhận quyền tác động

```bash
# Đọc; KHÔNG restart.
docker context show
docker version
docker info --format \
  'Engine={{.Name}} OS={{.OSType}} Root={{.DockerRootDir}} Log={{.LoggingDriver}}'
docker ps -a
docker network ls
docker volume ls
```

Chỉ tiếp tục nếu Docker context/host đúng, đã hiểu các workload chịu tác động, có backup cần thiết, phương án rollback và quyền restart daemon. Trong production, cần xét khả năng chuyển traffic sang node khác, dừng CI/build jobs và thông báo service owner.

### 10.2. Bước 2 — Backup file cấu hình hiện hành

Trên **Linux rootful Engine dùng đúng file `/etc/docker/daemon.json`**:

```bash
# POSIX shell; sao lưu nếu file hiện có.
STAMP=$(date +%Y%m%d-%H%M%S)
if [ -f /etc/docker/daemon.json ]; then
  sudo cp -a /etc/docker/daemon.json \
    "/etc/docker/daemon.json.bak.$STAMP"
fi
printf 'Backup stamp: %s\n' "$STAMP"
```

Ghi lại **đường dẫn backup thật** vào change record; không dựa vào biến `STAMP` từ một phiên terminal sẽ đóng. Nếu file ban đầu không tồn tại, cần ghi nhận **trạng thái “không có file”** để rollback đúng, không tạo nhầm một cấu hình khác.

Chỉ sao lưu file chưa đủ khi thay `data-root`, storage driver hoặc network topology. Các thay đổi đó cần kế hoạch riêng cho **dữ liệu, trạng thái và dependencies**.

Không copy backup vào nơi có thể bị người dùng không đáng tin sửa, đặc biệt nếu cấu hình có endpoint hoặc thông tin nhạy cảm. Chỉ cấp quyền đọc cấu hình cho những đối tượng cần thiết.

### 10.3. Bước 3 — Soạn candidate riêng, không sửa live file ngay

Ví dụ candidate chỉ điều chỉnh logging:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Nếu daemon đang có **các thiết lập khác**, phải **merge một cách có kiểm soát** vào JSON hiện hành; **không thay nguyên file thành ví dụ trên** vì sẽ làm mất cấu hình registry, network, storage hoặc security đang dùng.

Đề xuất tạo file candidate như `/tmp/daemon.json.next` trong vùng làm việc tin cậy rồi kiểm tra diff với file gốc. Khi staging trên máy chia sẻ, phải quản lý quyền file và quy tắc bảo mật. Nếu dùng configuration management/IaC, thay đổi nên được review tại nguồn và triển khai theo hệ thống đó thay vì sửa tay rồi bị automation ghi đè.

### 10.4. Bước 4 — Validate candidate trước khi apply

```bash
# Nếu jq có sẵn:
jq -e . /tmp/daemon.json.next >/dev/null

# Trên Linux host có dockerd hỗ trợ validation:
sudo dockerd --validate --config-file=/tmp/daemon.json.next
```

Kế tiếp, kiểm tra flags thực của service manager:

```bash
sudo systemctl cat docker
sudo systemctl show docker -p ExecStart
```

Tìm các directive trùng ở file và cờ như `hosts`/`-H`. Xem cả tình trạng địa chỉ IP/VPN và storage nếu thay nhóm khóa liên quan. **Validate PASS không thay thế tác động thực tế của restart**.

### 10.5. Bước 5 — Áp dụng và restart trong change window

Chỉ sau khi được phép thay cấu hình daemon trên đúng Linux host, có thể dùng quy trình triển khai file của tổ chức. Một **minh họa** staging rồi thay file cùng filesystem:

```bash
# THAO TÁC THAY ĐỔI ENGINE, KHÔNG CHẠY TRONG LAB ĐỌC HIỂU.
# Đường dẫn candidate đã được validate và kiểm soát quyền.
sudo install -m 0600 /tmp/daemon.json.next \
  /etc/docker/daemon.json.next
sudo dockerd --validate \
  --config-file=/etc/docker/daemon.json.next
sudo mv /etc/docker/daemon.json.next /etc/docker/daemon.json

# CÓ THỂ GIÁN ĐOẠN WORKLOAD; chỉ thực hiện trong change window.
sudo systemctl restart docker
```

Thao tác `mv` giữa hai tên trong cùng filesystem thường giúp thay file theo cách ít để lộ trạng thái ghi dở hơn so với sửa trực tiếp file live. Tuy nhiên **nó không tự bảo đảm transaction/rollback, không xử lý race với configuration management** và không thay approval.

Một số tùy chọn daemon có thể được **reload** theo cơ chế `SIGHUP`/service manager mà không cần restart toàn bộ, nhưng **không phải mọi khóa của `daemon.json` đều hỗ trợ reload**. Hãy tra cứu đúng danh sách hot-reload của phiên bản Engine; khi chưa xác minh, **không giả định `systemctl reload docker` áp dụng đầy đủ mọi thay đổi**.

Không chạy `sudo systemctl restart docker` trong Docker Desktop host hoặc rootless user service khi đó không phải cách quản lý Engine đang dùng. Các môi trường này có quy trình riêng.

### 10.6. Bước 6 — Xác minh sau khi daemon trở lại

```bash
# Trên Linux Engine có systemd:
sudo systemctl is-active docker
sudo systemctl status docker --no-pager

# Qua cùng Docker context đã ghi nhận:
docker version
docker info --format \
  'Engine={{.Name}} Root={{.DockerRootDir}} Log={{.LoggingDriver}}'
docker ps -a
```

Kiểm tra tiếp ứng dụng:

- Container có trạng thái đúng với kế hoạch change không?
- Các service cần tự khởi động lại đã quay trở lại chưa?
- Giao tiếp mạng, DNS, port publishing và truy cập volume có còn hoạt động?
- Docker pulls/builds có kết nối đúng registry không?
- Log collector/alert pipeline có thấy sự kiện mới không?
- Có thay đổi bất thường về CPU/memory/disk hoặc restart count không?

**Một daemon báo `active` nhưng nhiều API không phục vụ được vẫn là rollout thất bại.** Cần kiểm tra smoke test hoặc chỉ số nghiệp vụ phù hợp.

### 10.7. Bước 7 — Ghi chép và theo dõi

Change record nên chứa: thời gian, Engine/version/context, diff của `daemon.json` đã **ẩn thông tin nhạy cảm**, người phê duyệt, đường backup, lệnh validation và kết quả, trạng thái service trước/sau, lỗi phát sinh, kết quả smoke test và quyết định rollback hay giữ cấu hình.

Khi thay logging rotation, theo dõi dung lượng và log collector cả **sau** lúc tạo container mới. Khi thay network pools, thử tạo network mới trong môi trường kiểm soát và xác minh route thực tế; mạng cũ không mặc nhiên được migrate.

## 11. Lab sau rollout: chứng minh container mới nhận logging default

Bước này dành cho **một Engine lab đã được người vận hành áp dụng cấu hình logging thành công**. Nếu bạn chỉ hoàn thành `daemon.lab.json` ở phần 8 và chưa thay daemon thực, log driver hiện tại **không tự đổi**; kết quả sẽ phản ánh cấu hình đang thực sự chạy.

### 11.1. So sánh daemon default với container đã có

```bash
docker info --format 'DefaultLoggingDriver={{.LoggingDriver}}'
docker ps -a

# Nếu có container thuộc quyền quản lý của bạn, thay ID thực:
docker inspect CONTAINER_CU \
  --format 'Existing={{.HostConfig.LogConfig.Type}} {{json .HostConfig.LogConfig.Config}}'
```

Không recreate database hoặc worker production chỉ để xem logging defaults. Bạn có thể cần lên kế hoạch áp dụng thay đổi từng service theo vòng đời rollout riêng.

### 11.2. Tạo container kiểm thử hoàn toàn mới

Trên Engine lab, kiểm tra tên `daemon-log-verify-lab` chưa được dùng:

```bash
docker ps -a --filter name=daemon-log-verify-lab

# Chỉ khi tên không trùng container của người khác.
docker create --name daemon-log-verify-lab \
  alpine:3.20 sh -c 'echo logging-check; sleep 90'

docker inspect daemon-log-verify-lab \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}'

docker start daemon-log-verify-lab
docker logs --tail=5 daemon-log-verify-lab
```

Image `alpine:3.20` có thể cần được pull nếu chưa có trong local store. Kết quả inspect **container mới** mới là bằng chứng liên quan đến default logging đã được áp dụng lúc tạo container.

Nếu daemon sử dụng driver hỗ trợ `docker logs`, bạn có thể thấy `logging-check`. Một số logging drivers/đường log collection khác không hỗ trợ đọc qua `docker logs` theo cùng cách; xem đặc điểm driver thay vì kết luận container không hoạt động.

### 11.3. Dọn riêng container lab

```bash
# Chỉ áp dụng với đúng tên container do bài lab vừa tạo.
docker rm -f daemon-log-verify-lab
```

Không dùng `docker system prune`, không xóa image base hoặc container không thuộc lab. Nếu thấy `max-size`/`max-file` không giống giá trị mong muốn, kiểm tra daemon config thật, flags và thời điểm container được tạo; đừng lập tức sửa lại file khi chưa có bằng chứng.

### 11.4. Bằng chứng nào là đủ?

| Bằng chứng | Đánh giá |
|---|---|
| `dockerd --validate` đã pass | Candidate hợp lệ ở mức kiểm tra của daemon |
| `docker info` báo log driver mong muốn | Daemon hiện tại báo logging default tương ứng |
| Container **mới** có `HostConfig.LogConfig` đúng | Default mới thực sự được áp dụng lúc tạo container |
| Container **cũ** vẫn giữ driver trước đó | Có thể là hành vi đúng, không phải bug |
| Log collector tiếp tục thu được log | Xác nhận hệ thống quan sát vẫn hoạt động |

Chỉ tập hợp đủ bằng chứng phù hợp mới nên tuyên bố thay đổi logging đã được áp dụng thành công trên các workload mục tiêu.

## 12. Nếu Docker daemon không khởi động: rollback có kiểm soát

Nếu `systemctl restart docker` thất bại, **đừng xóa dữ liệu Docker**, đừng chạy `docker system prune` và đừng tự reset network/volume. Trước tiên xác định lỗi startup.

### 12.1. Xem lỗi từ service manager

```bash
# CHỈ ĐỌC trên đúng Linux host dùng systemd.
sudo systemctl status docker --no-pager
sudo journalctl -u docker -b -n 100 --no-pager
```

Các lỗi thường gặp:

- JSON syntax hoặc tên khóa/giá trị không hợp lệ.
- Chỉ định cùng directive ở file và cờ `dockerd`.
- Không có quyền truy cập đường dẫn `data-root` mới.
- Storage driver không tương thích filesystem.
- Network pool trùng địa chỉ hoặc không đủ dải subnet.
- Không mở được socket/listener vì trùng cổng hoặc thiết lập TLS sai.

Đọc lỗi trước khi thực hiện bất kỳ thao tác xóa/di chuyển dữ liệu nào. Log có thể chứa đường dẫn, hostnames và metadata nhạy cảm; không chia sẻ nguyên log công khai nếu chưa rà soát.

### 12.2. Khôi phục đúng file gốc

Nếu đã sao lưu file trước thay đổi, dùng **đúng đường dẫn backup từ change record**. Ví dụ **template**, không chạy nguyên văn khi chưa thay placeholder:

```bash
# Chỉ làm trong quy trình rollback được phép trên đúng host.
BACKUP=/etc/docker/daemon.json.bak.YYYYMMDD-HHMMSS
sudo cp -a "$BACKUP" /etc/docker/daemon.json
sudo dockerd --validate --config-file=/etc/docker/daemon.json
sudo systemctl restart docker
```

**Không lấy bừa một file `.bak` bất kỳ** nếu có nhiều backup/chạy tự động song song. Nếu trước change **không có `daemon.json`**, việc rollback có thể cần khôi phục trạng thái không có file theo runbook, sau khi xác nhận không có tiến trình/hệ thống quản lý cấu hình khác đang sở hữu file.

### 12.3. Rollback file không luôn rollback được dữ liệu

Nếu thay `data-root` hoặc storage driver rồi khởi động daemon và phát sinh writes, việc chỉ trả lại JSON cũ **không tự hợp nhất hai kho dữ liệu**. Nếu thay network addressing, các network mới được tạo dưới cấu hình mới có thể cần xử lý riêng.

Do đó phải phân biệt:

- **Rollback cấu hình**: khôi phục file/options trước đây.
- **Rollback dịch vụ**: khôi phục daemon, containers, traffic và kết nối.
- **Rollback dữ liệu**: khôi phục trạng thái lưu trữ bằng kế hoạch nhất quán, có backup/snapshot khi cần.

Thay các khóa storage/network quan trọng có thể không có rollback nhanh; cần rehearsal trong staging và kế hoạch phục hồi đầy đủ trước change.

### 12.4. Khi nào nên dừng triển khai thay vì “cứ thử restart lần nữa”?

Nên dừng/escalate khi:

- Validation không đạt hoặc chưa rõ nguồn config thật.
- Không có backup được xác minh cho thay đổi stateful.
- Container production không có replica hoặc window bảo trì không phù hợp.
- Có xung đột mạng với VPN/cloud routing mà chưa tính hết.
- Sau rollback daemon vẫn không khởi động hoặc Docker Root Dir thay đổi bất thường.
- Có dấu hiệu filesystem corruption, disk full hoặc mất quyền truy cập volume.

Lặp lại restart khi chưa hiểu lỗi có thể kéo dài outage và làm log điều tra khó theo dõi. Ưu tiên trạng thái an toàn và runbook ứng cứu được phê duyệt.

## 13. Khác biệt khi thay daemon config trên rootless, Desktop và remote hosts

Không áp dụng máy móc runbook `sudo systemctl restart docker` trên mọi môi trường.

### 13.1. Rootless Engine trên Linux

Trong rootless mode, daemon có thể chạy dưới quyền một người dùng thông thường, với file và service riêng.

```bash
# Quan sát nếu user service được quản lý bởi systemd.
systemctl --user status docker --no-pager
systemctl --user cat docker

# Đường dẫn thường gặp; chỉ đọc khi tồn tại:
cat "$HOME/.config/docker/daemon.json"
```

Khi đã xác minh đúng rootless daemon, việc restart trong change window có thể được thực hiện theo quy trình của user service, chẳng hạn `systemctl --user restart docker`. Đây là **thao tác gián đoạn**, không phải bước cần thực hiện trong lab kiểm tra JSON.

Không dùng `sudo` để vô tình sửa rootful `/etc/docker/daemon.json` trong khi CLI đang kết nối rootless Engine. Rootless mode cũng có các ràng buộc riêng về host networking, storage, cgroups và filesystem; không phải mọi tùy chọn rootful đều tương đương.

### 13.2. Docker Desktop

Với Docker Desktop quản lý Linux Engine:

1. Xác định đúng container mode và Docker context.
2. Mở khu vực cấu hình Docker Engine trong Desktop theo giao diện phiên bản hiện tại.
3. Sao lưu nội dung JSON hiện hành bằng cách phù hợp với chính sách của tổ chức.
4. Sửa cấu hình, dùng chức năng kiểm tra/áp dụng của Desktop.
5. Chỉ chọn áp dụng/restart khi đã đánh giá workload đang chạy.
6. Sau khi Desktop hoàn tất, kiểm tra `docker version`, `docker info` và container/network.

Không tự tạo một file `/etc/docker/daemon.json` trên macOS host rồi giả định nó cấu hình Linux Engine trong Desktop VM. Trên máy được doanh nghiệp quản lý, policy có thể ngăn sửa một số tùy chọn hoặc tự ghi đè chúng.

### 13.3. Remote Engine và Docker context

```bash
docker context show
docker context ls
docker info --format 'RemoteEngine={{.Name}} Root={{.DockerRootDir}}'
```

Nếu context trỏ tới remote daemon, file daemon config nằm ở **máy chạy daemon**. Lệnh `docker info` chỉ báo cấu hình của server remote, không chứng minh file `/etc/docker/daemon.json` trên laptop có liên quan.

Không gửi lệnh restart remote host khi chưa có maintenance approval và đường quản trị độc lập để khôi phục nếu Docker API mất kết nối. **Cần có out-of-band access** phù hợp với mức độ quan trọng của host.

### 13.4. Windows Engine

Docker chạy Windows containers có semantics storage, networking, service management và file path khác Linux containers. Đường dẫn config thường được dùng là `C:\ProgramData\docker\config\daemon.json` trong mô hình Windows Engine được hỗ trợ, nhưng cần xác định đúng dịch vụ Windows và phiên bản hiện hành.

Các lệnh systemd, `SIGTERM` hay `overlay2` dành cho Linux không thể sao chép nguyên xi. Nếu thay cấu hình Windows Engine, sử dụng công cụ quản lý service và validation theo tài liệu tương ứng; luôn sao lưu và có quyền quản trị/rollback trước khi restart.

## 14. Troubleshooting: lỗi trước và sau khi sửa `daemon.json`

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và cách xử lý |
|---|---|---|
| `dockerd` không start sau khi thêm JSON | Dấu phẩy, dấu ngoặc hoặc comment không hợp lệ | Parse JSON, đọc lỗi daemon, khôi phục candidate đã pass |
| JSON parse được nhưng `dockerd --validate` fail | Khóa không hỗ trợ, sai kiểu dữ liệu hoặc option không hợp lệ | Xem binary/version và schema; sửa khóa/giá trị |
| `log-opts.max-file` không được chấp nhận | Viết number `3` thay vì string `"3"` | Đổi sang JSON string và validate |
| Daemon báo cùng directive ở flags và config | Ví dụ `-H` trong systemd và `hosts` trong JSON | Xem `systemctl cat docker`/`ExecStart`, tránh duplicate |
| Sửa `/etc/docker/daemon.json` nhưng `docker info` không đổi | CLI đang vào remote/rootless/Desktop Engine hoặc file không phải config path thật | `docker context show` và kiểm tra daemon service/config file |
| Restart daemon khiến nhiều container gián đoạn | Change window/traffic drain không phù hợp | Đánh giá workloads, replicas, live-restore limitations và runbook |
| Thay `log-driver` rồi container cũ vẫn dùng driver cũ | Default mới thường áp dụng khi tạo container mới | `docker inspect .HostConfig.LogConfig`, rollout recreation đúng service |
| `docker logs` không đọc được sau đổi driver | Driver/collector không hỗ trợ cùng API log read | Kiểm tra driver capabilities và log pipeline |
| Log vẫn làm đầy disk sau đổi rotation | Container cũ giữ options, log driver khác hoặc nguồn disk pressure khác | Kiểm tra từng container, `docker system df`, metrics và file retention |
| Đổi `data-root` rồi `docker ps -a` không thấy workload | Engine đang xem data directory mới | Kiểm tra `DockerRootDir`, không xóa dữ liệu cũ, lập kế hoạch rollback |
| Đổi storage driver rồi image/container “biến mất” | Image layers cũ không được driver mới đọc theo cách cũ | Khôi phục config theo runbook, migration có backup |
| Network mới tạo có subnet xung đột VPN | Address pool được chọn trùng routing ngoài Docker | Kiểm tra network inspect/routing, chọn pool đã quy hoạch |
| Các network cũ không nhận pool mới | Pool không tự rewrite network đã tạo | Migrate/recreate network có kiểm soát nếu thực sự cần |
| Port publishing ngừng sau thay firewall/iptables option | Engine không còn quản lý NAT/rules theo kỳ vọng | Kiểm tra Engine logs, firewall và chuyển đổi network |
| Pull image qua mirror lỗi | Mirror/TLS/auth/availability không phù hợp | Kiểm tra registry access, chứng chỉ và cơ chế fallback đúng policy |
| Thêm insecure registry khiến hệ thống yếu hơn | Giảm kiểm soát TLS/trust thay vì sửa CA | Dùng HTTPS và CA/certificate hợp lệ khi có thể |
| Docker API bất ngờ mở port mạng | `hosts`/TLS options bị thay sai | Ngừng mở endpoint không được bảo vệ; điều tra firewall, quyền và config |
| `dockerd --validate` không tồn tại trong terminal | Đang dùng Docker Desktop host/CLI-only hoặc version khác | Kiểm tra `dockerd --help` trên host daemon thực, dùng workflow phù hợp |
| `docker info` vẫn lỗi sau rollback | Có thể lỗi storage, flags, filesystem hoặc daemon state khác | `journalctl`/service manager, escalation, không tự xóa root dir |
| Rootless config sửa đúng nhưng daemon không nhận | Sai user/XDG path hoặc user service không reload/restart đúng | Xác minh user, config path, context, user service |
| Cấu hình vừa sửa lại bị ghi đè | IaC/config management hoặc Desktop organization settings quản lý | Sửa ở nguồn được phê duyệt, tránh drift do sửa tay |
| Một file dùng lại ở Linux và Windows fail | Khóa/semantics không tương thích platform | Tách cấu hình theo OS/Engine version và validate riêng |
| CI báo daemon hoạt động nhưng ứng dụng vẫn lỗi | Smoke test, network, logging hoặc dependent services chưa được xác minh | Kiểm tra readiness, logs, pulls, port, storage và business checks |

### 14.1. Phân loại lỗi theo thời điểm

**Lỗi trước khi restart:** JSON/parser/schema/flags chưa qua preflight. **Hành động:** dừng thay đổi, không làm gián đoạn daemon.

**Lỗi khi khởi động lại daemon:** systemd/Engine log cho thấy khởi động thất bại hoặc không kết nối socket. **Hành động:** dùng đường quản trị host độc lập, đọc log, rollback config đúng bản backup và chỉ can thiệp storage/network khi có bằng chứng.

**Daemon lên nhưng workload lỗi:** storage root, network rules, registry, log forwarding hoặc container lifecycle có thể khác dự kiến. **Hành động:** kiểm tra từng tầng, quyết định rollback theo impact, không nhầm `systemctl active` với ứng dụng healthy.

### 14.2. Sơ đồ chẩn đoán

```mermaid
flowchart TD
    A["Sau sửa daemon.json có lỗi"] --> B{"Docker Server trả lời?"}
    B -->|"Không"| C["Service status + journalctl"]
    C --> D{"JSON/flag/config path lỗi?"}
    D -->|"Có"| E["Khôi phục backup, validate, restart đúng daemon"]
    D -->|"Chưa rõ"| F["Escalate: storage/network/system dependencies"]
    B -->|"Có"| G{"docker info có config mong muốn?"}
    G -->|"Không"| H["Kiểm tra context, rootless/Desktop, flags và reload"]
    G -->|"Có"| I{"Container mới dùng setting đúng?"}
    I -->|"Không"| J["Inspect container config và override riêng"]
    I -->|"Có"| K{"Workload và observability ổn?"}
    K -->|"Không"| L["Smoke tests, logs, network/storage, rollback"]
    K -->|"Có"| M["Ghi evidence, theo dõi tiếp"]
```

## 15. Khi nào thay cấu hình daemon, khi nào thay Compose?

Những thay đổi nhìn giống nhau có thể thuộc trách nhiệm khác nhau:

| Nhu cầu | Điểm cấu hình ưu tiên | Vì sao |
|---|---|---|
| Đặt default logging cho **mọi container mới** của Engine | `daemon.json` `log-driver`/`log-opts` | Hành vi mặc định cấp Engine |
| Đặt log rotation chỉ cho service API | Compose `logging` | Tác động hẹp, tránh ảnh hưởng service khác |
| Giới hạn memory/CPU của một worker | Compose service resource settings/`docker run` | Thuộc tài nguyên của một workload |
| Thay port host của web | Compose `ports` | Không cần sửa daemon listener |
| Đổi user/capabilities của app | Dockerfile `USER`, Compose `user`/`cap_drop` | Least privilege của container |
| Sửa app environment/secret | Compose/app config và secret manager | Không đưa app secrets vào daemon.json |
| Thay default subnet cấp phát cho network mới | `daemon.json` `default-address-pools` | Quy hoạch mạng cấp Engine |
| Đặt subnet riêng cho network cụ thể | Compose network `ipam` hoặc lệnh tạo network | Thay đổi cục bộ theo project |
| Chuyển Docker data directory | `daemon.json` `data-root` với kế hoạch migration | Tác động storage toàn Engine |
| Gắn volume riêng của DB | Compose `volumes` hoặc external storage provisioning | Thuộc vòng đời dữ liệu ứng dụng |
| Chỉnh DNS cho container riêng | Compose `dns`/run options theo yêu cầu | Tránh thay DNS mọi workload nếu không cần |
| Tùy chọn kết nối Docker API từ xa | Cấu hình daemon/service manager + TLS/identity | Thuộc mặt phẳng quản trị, rủi ro cao |

**Quy tắc:** Nếu bài toán chỉ liên quan một service, ưu tiên kiểm tra khả năng giải quyết ở **cấp service** thay vì áp dụng mặc định lên toàn Engine. Chỉ thay daemon-wide config khi có lý do vận hành chung rõ ràng.

### 15.1. Ví dụ Compose logging riêng cho một service

```yaml
services:
  api:
    image: example/api:1
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

Đây là snippet minh họa. Muốn áp dụng phải có image/service thật và recreate container theo quy trình Compose phù hợp; `docker compose config` giúp kiểm tra YAML, nhưng không tự thực hiện rollout hay xác minh log driver hỗ trợ.

Một thay đổi cục bộ này có thể **giảm blast radius** khi chỉ cần policy riêng của API. Tuy nhiên nếu tất cả services cần cùng rotation mặc định, daemon config vẫn có thể hữu ích.

## 16. Checklist trước khi merge thay đổi `daemon.json`

1. Đã xác định đúng **Docker context, Engine host, OS và daemon mode** chưa?
2. Đã xác định path `daemon.json` thực và có dùng `--config-file` khác mặc định không?
3. Đã xem flags `dockerd`/systemd drop-ins để tránh cấu hình trùng directive chưa?
4. Đã đọc giá trị hiện tại bằng `docker info` và lập inventory container/network/volume chưa?
5. Thay đổi này có thể thực hiện **ở cấp Compose/container** thay vì toàn Engine không?
6. File candidate là **JSON chuẩn**, không comment/trailing comma/duplicate keys?
7. Các kiểu dữ liệu, nhất là `log-opts` strings, có đúng tài liệu Engine version không?
8. Đã chạy JSON parser và `dockerd --validate` trong môi trường hỗ trợ?
9. Đã kiểm tra network subnet, registry/TLS, disk, filesystem và driver theo nhóm khóa bị thay?
10. Nếu đổi `data-root`/storage driver, đã có backup, migration và rehearsal riêng?
11. Đã kiểm tra Docker API không bị mở ra endpoint không xác thực?
12. Đã ghi đường dẫn backup và cách khôi phục trạng thái **không có file** nếu ban đầu không có?
13. Có approval, change window, kế hoạch drain/đánh giá downtime và out-of-band host access?
14. Có nhận thức rằng `live-restore` hoặc restart policy **không đảm bảo zero downtime**?
15. Đã quyết định reload hay restart theo **đúng key và version** hỗ trợ?
16. Sau thay đổi có kiểm tra service manager, `docker info` và trạng thái container thực?
17. Với thay đổi defaults, đã tạo **container mới** để xác minh options thật, thay vì chỉ nhìn container cũ?
18. Có smoke test service, network, volume, registry và log collector sau rollout?
19. Có theo dõi metrics/logs và tiêu chí rollback rõ ràng nếu lỗi xuất hiện muộn?
20. Có cập nhật source of truth/IaC/runbook và lưu evidence của lần thay đổi?

## 17. Câu hỏi tự kiểm tra

1. Vai trò chính của `daemon.json` trong Docker Engine là gì?
2. Vì sao sửa `daemon.json` có thể ảnh hưởng nhiều container dù bạn chỉ định sửa logging?
3. `daemon.json`, `~/.docker/config.json` và `compose.yaml` khác nhau ở lớp trách nhiệm nào?
4. Đường dẫn daemon config mặc định trên Linux rootful thường là gì?
5. Docker rootless và Docker Desktop có thể quản lý daemon config ở đâu?
6. Khi Docker CLI kết nối remote context, cần sửa file cấu hình ở laptop hay host daemon?
7. Nếu `daemon.json` chưa có, Docker Engine có nhất thiết hỏng không?
8. Tại sao `"log-opts": {"max-file": 3}` vẫn parse được JSON nhưng không phải cấu hình Docker đúng kiểu?
9. Vì sao JSON không cho comment hoặc trailing comma?
10. Tại sao cùng directive trong `daemon.json` và flags `dockerd` có thể làm daemon không khởi động?
11. Trên Linux systemd, lệnh nào giúp đọc `ExecStart` và drop-ins của Docker service?
12. `jq` hoặc JSON parser khác giúp kiểm tra điều gì? Còn thiếu bước nào?
13. `dockerd --validate --config-file` chứng minh điều gì và không chứng minh điều gì?
14. Vì sao cần lưu `docker info`, container list và network list trước khi restart?
15. Nếu thay `log-driver` mặc định, tại sao container cũ có thể vẫn dùng driver cũ?
16. Muốn xác minh logging default mới, vì sao nên inspect một container **vừa tạo**?
17. Thay `default-address-pools` có tự đổi subnet các network đã tồn tại không?
18. Nếu đổi `data-root` sang thư mục trống và `docker ps -a` không thấy container cũ, có chắc dữ liệu cũ bị xóa không?
19. Vì sao thay storage driver cần quy trình migration thay vì coi là chỉnh hiệu năng đơn giản?
20. Tại sao không nên bật insecure registry hay mở Docker TCP API không bảo vệ để chữa lỗi kết nối?
21. `systemctl reload docker` có chắc áp dụng mọi khóa daemon config không?
22. Nếu daemon không lên sau restart, nên đọc lỗi ở đâu trước khi xóa/move Docker data?
23. Rollback file cấu hình có đồng nghĩa rollback dữ liệu đã phát sinh trong `data-root` mới không?
24. Vì sao một Engine báo `active` vẫn có thể chưa đạt tiêu chí rollout thành công?
25. Khi nào chọn Compose `logging` thay vì sửa `daemon.json`?
26. Vì sao Docker Desktop Linux Engine không nên được cấu hình bằng cách đoán đường dẫn file trên host macOS/Windows?
27. Nếu JSON do configuration management quản lý, vì sao sửa tay trên host có thể bị ghi đè?
28. Một thay đổi logging defaults thành công cần có những loại bằng chứng nào?

### Gợi ý đối chiếu

- **Câu 1–3:** `daemon.json` cấu hình daemon/Engine; client config điều chỉnh CLI, Compose cấu hình service/container.
- **Câu 4–7:** Linux rootful thường dùng `/etc/docker/daemon.json`, rootless có cấu hình user, Desktop dùng giao diện Engine; remote context trỏ tới daemon từ xa. Không có file vẫn có thể chạy bằng defaults/flags.
- **Câu 8–13:** JSON syntax khác Docker schema. `log-opts` cần chuỗi, flags trùng có thể conflict. `jq` kiểm tra cú pháp, `dockerd --validate` kiểm tra file trong phạm vi binary, không mô phỏng rollout.
- **Câu 14–17:** Preflight tạo baseline; logging defaults thường áp dụng container mới; network pools không rewrite mạng cũ.
- **Câu 18–20:** Đổi data-root có thể làm Engine nhìn thấy kho dữ liệu khác; storage driver cần migration. Docker API/TLS và registry trust là bề mặt bảo mật cần kiểm soát.
- **Câu 21–24:** Không phải mọi khóa đều hot-reload. Khi restart lỗi, đọc service logs, rollback đúng backup và phân biệt config với data. Engine hoạt động chưa bảo đảm workload healthy.
- **Câu 25–28:** Ưu tiên sửa ở phạm vi service khi có thể, đúng giao diện/nền tảng, giữ một source of truth và kiểm chứng cả daemon lẫn container mới.

**Kết luận:** `daemon.json` là điểm cấu hình quan trọng của **Docker Engine**, không phải file để chỉnh tùy ý những tham số riêng của ứng dụng. Một thay đổi an toàn phải bắt đầu bằng việc xác định đúng Engine/config path, đọc baseline và flags khởi động, đánh giá blast radius, sao lưu, kiểm tra **JSON syntax + `dockerd --validate`**, áp dụng trong change window và kiểm chứng cả daemon lẫn workload. Những thay đổi về logging, network pools, registry, storage hay Docker API có mức độ ảnh hưởng rất khác nhau; khi có rollback được chuẩn bị và bằng chứng sau rollout, việc vận hành Docker sẽ trở nên có thể kiểm soát, truy vết và phục hồi hơn thay vì phụ thuộc vào thử–sai trên production.
