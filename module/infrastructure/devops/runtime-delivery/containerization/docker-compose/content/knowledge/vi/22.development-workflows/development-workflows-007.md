# Gắn cổng gỡ lỗi và giới hạn phạm vi truy cập

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

- Giải thích đường đi của một kết nối debugger từ IDE trên máy phát triển tới tiến trình trong container và phân biệt **địa chỉ debugger lắng nghe trong container** với **địa chỉ Docker publish trên host**.
- Khai báo `ports` ở dạng ngắn `127.0.0.1:HOST_PORT:CONTAINER_PORT` và dạng dài với `host_ip`, `published`, `target`, `protocol`.
- Hiểu vì sao `9229:9229` hoặc `0.0.0.0:9229:9229` là cấu hình rủi ro, và vì sao `expose` hay Dockerfile `EXPOSE` không phải cơ chế kiểm soát truy cập.
- Tách cổng debug khỏi Compose base bằng file override chỉ dùng trong development, xác minh việc merge `ports` và gỡ cổng khi ngừng debug.
- Thực hành Node.js inspector qua Docker Compose: chạy HTTP server bình thường, bật inspector trong container, kết nối qua `127.0.0.1:9229`, sau đó quay về cấu hình không có debugger.
- Nhận diện sự khác nhau giữa debug port của Node.js, Python `debugpy` và Java JDWP; tránh bật debugger trong CI/prod ngoài kế hoạch.
- Xử lý các tình huống Docker Desktop/WSL 2/remote Docker daemon, xung đột port, sai bind address, `network_mode: host`, IDE attach và giới hạn bảo mật trên mạng container.
- Tạo checklist kiểm chứng tối thiểu trước khi chia sẻ stack Compose cho đồng nghiệp hoặc đưa vào pipeline.

Bài thuộc chương **Quy trình phát triển** của module **DEVOPS_DOCKER_COMPOSE**. Module này hướng dẫn sử dụng Docker Compose để khai báo, vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; quản lý phụ thuộc, secrets, dữ liệu bền vững và sự cố runtime. Cổng debugger có ích khi cần breakpoint hoặc xem call stack, nhưng là một **bề mặt truy cập có mức quyền rất cao**, khác với cổng HTTP thông thường.

## 1. Bắt đầu bằng sơ đồ mạng: IDE kết nối đến đâu?

Giả sử một Node.js API chạy trong service `api`, còn IDE chạy trên cùng máy phát triển.

```text
              MÁY HOST CHẠY DOCKER LOCAL
┌───────────────────────────────────────────────────────┐
│ IDE / Chrome DevTools                                 │
│   │                                                   │
│   │ kết nối TCP 127.0.0.1:9229                        │
│   ▼                                                   │
│ Docker published port: 127.0.0.1:9229                 │
└───┬───────────────────────────────────────────────────┘
    │ Docker chuyển tiếp qua network container
    ▼
┌───────────────────────────────────────────────────────┐
│ Container api                                         │
│  Node inspector: 0.0.0.0:9229                         │
│  HTTP server:    0.0.0.0:3000                         │
│          ▲                                            │
│          └── các container cùng network cũng có thể   │
│              kết nối tới api:9229 nếu không bị chặn   │
└───────────────────────────────────────────────────────┘
```

**Hai địa chỉ `0.0.0.0` ở hai lớp mang ý nghĩa khác nhau:**

1. `--inspect=0.0.0.0:9229` là **địa chỉ tiến trình Node lắng nghe bên trong container**. Trên bridge network thông thường, Docker cần tiến trình nghe ở một địa chỉ có thể tới được qua interface container; chỉ nghe `127.0.0.1` **trong container** thường không đủ cho cổng publish.
2. `127.0.0.1:9229:9229` trong Compose là **địa chỉ host mà Docker publish cổng**. Chỉ bind host loopback giúp tránh mở trực tiếp cổng này trên tất cả interface LAN/public của host trong cấu hình thông thường.

**Không hoán đổi hai lớp.** Đặt `127.0.0.1` trong lệnh Node và `0.0.0.0` ở Compose không phải cách cấu hình tương đương.

### 1.1. Bốn câu hỏi cần trả lời

Trước khi bật debug, xác định:

- **Tiến trình nào** cung cấp giao thức debugger? Node inspector, debugpy, JDWP, Delve hay công cụ khác?
- Nó lắng nghe **port nào và trên interface nào trong container**?
- Docker sẽ publish ra **IP:port nào trên host**?
- Ai có thể tới được port đó: IDE trên host, process khác trên host, container cùng network, máy trên LAN, VPN hoặc internet?

Một cấu hình chỉ được coi là đúng khi trả lời đầy đủ cả bốn câu hỏi, không chỉ khi IDE hiện nút **Attach**.

## 2. Docker Compose `ports`: host IP, host port và container port

### 2.1. Dạng ngắn

```yaml
services:
  api:
    image: node:22-alpine
    ports:
      - "127.0.0.1:9229:9229"
```

Trong `HOST_IP:HOST_PORT:CONTAINER_PORT`:

| Thành phần | Ví dụ | Diễn giải |
| --- | --- | --- |
| `HOST_IP` | `127.0.0.1` | IP trên **host** mà Docker publish. |
| `HOST_PORT` | `9229` | Cổng IDE dùng khi kết nối tới Docker host. |
| `CONTAINER_PORT` | `9229` | Cổng tiến trình debugger nghe **trong container**. |
| `/PROTOCOL` | `/tcp` | Giao thức, mặc định TCP. |

Ghi cả chuỗi mapping trong dấu nháy kép. YAML có thể phân tích số hoặc ký hiệu dấu hai chấm theo cách không mong muốn nếu thiếu quote, nhất là các trường hợp phức tạp.

**So sánh:**

```yaml
ports:
  # Đề xuất cho debugger local trên Docker Engine/Desktop thông thường:
  - "127.0.0.1:9229:9229"

  # KHÔNG nên dùng cho debugger nếu không có lớp bảo vệ riêng:
  # - "9229:9229"
  # - "0.0.0.0:9229:9229"
```

Khi bỏ `HOST_IP`, Docker thường publish trên **mọi giao diện host**, không chỉ loopback. Cổng có thể được truy cập từ LAN/VPN hoặc bên ngoài tùy đường đi mạng và firewall.

### 2.2. Dạng dài với `host_ip`

```yaml
services:
  api:
    image: node:22-alpine
    ports:
      - name: node-inspector
        target: 9229
        published: "9229"
        host_ip: 127.0.0.1
        protocol: tcp
```

Đây là cách viết tương đương về ý nghĩa cổng cơ bản. Các trường:

- `target`: container port.
- `published`: host port, viết string.
- `host_ip`: host bind address, ví dụ `127.0.0.1`.
- `protocol`: `tcp` cho Node inspector, debugpy và JDWP.
- `name`: nhãn mô tả mapping, không phải hostname/DNS hoặc ACL.

Dạng dài phù hợp khi bạn muốn review rõ từng trường trong code review hoặc dùng cấu hình động theo môi trường.

### 2.3. Không được nhầm `expose` với `ports`

```yaml
services:
  api:
    image: node:22-alpine
    expose:
      - "9229"
```

`expose` **không tạo host port mapping**. Nó mô tả cổng dành cho giao tiếp bên trong network. Ngược lại, một service khác **trên cùng network Compose** có thể kết nối `api:9229` khi tiến trình đang lắng nghe, kể cả bạn không khai báo `expose`.

Tương tự, lệnh `EXPOSE 9229` trong Dockerfile chỉ là metadata/ý định sử dụng cổng; nó không tự publish cổng ra host.

**Quan trọng về bảo mật:** xóa `ports` hoặc `expose` chưa chắc chặn container khác cùng network truy cập debugger. Phải xem **listener, topology network và quyền thực tế**.

### 2.4. Không kết hợp `ports` với `network_mode: host`

```yaml
# Không dùng mẫu này với network_mode: host
services:
  api:
    image: node:22-alpine
    network_mode: host
    ports:
      - "127.0.0.1:9229:9229"
```

`network_mode: host` làm container chia sẻ network namespace của host trong phạm vi nền tảng hỗ trợ; `ports` không áp dụng như bridge networking và Compose có thể báo lỗi. Đặc biệt, nếu ứng dụng dùng `--inspect=0.0.0.0:9229` trong host network, debugger có thể lắng nghe trực tiếp trên **mọi interface host**.

Với bài học này, **dùng bridge network mặc định và publish loopback**, không dùng host network để “sửa nhanh” lỗi kết nối IDE.

Nguồn: [Docker Docs — Compose ports](https://docs.docker.com/reference/compose-file/services/#ports), [Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/) và [Compose networking](https://docs.docker.com/compose/how-tos/networking/).

## 3. Vì sao cổng gỡ lỗi nguy hiểm hơn cổng HTTP bình thường?

Debugger được tạo để **điều khiển tiến trình**: đặt breakpoint, xem biến, chạy biểu thức, kiểm tra stack và đôi khi sửa state. Nhiều giao thức gỡ lỗi **không có bước xác thực mạnh tích hợp sẵn**.

Node.js cảnh báo việc mở inspector trên địa chỉ công khai hoặc `0.0.0.0` mà người không tin cậy truy cập được có thể cho phép **thực thi mã tùy ý** trong tiến trình bị debug. Python `debugpy` đưa ra cảnh báo tương tự. Java JDWP cũng phải được coi là cổng đặc quyền cao.

Một attacker có thể không cần đi qua luồng xác thực HTTP của ứng dụng. Nếu debugger cho quyền thực thi mã, họ có thể đọc dữ liệu ứng dụng có quyền truy cập, bao gồm file cấu hình hoặc secret được mount cho chính service đó.

### 3.1. Mức độ mở cổng

| Cấu hình/đường truy cập | Ai có thể thử kết nối? | Đánh giá cho debug |
| --- | --- | --- |
| Không bật debugger | Không có listener debug ở container. | **An toàn hơn**; mặc định nên dùng ở CI/prod. |
| Listener có, không publish host port | Các tiến trình/container có tuyến mạng tới listener có thể thử truy cập. | Vẫn cần cô lập network; không đồng nghĩa “không ai truy cập được”. |
| `127.0.0.1:9229:9229` | Process trên Docker host và IDE local; các đường truy cập đặc biệt phụ thuộc runtime. | Lựa chọn bắt đầu cho **local dev tin cậy**. |
| `[::1]:9229:9229` | Host IPv6 loopback nếu backend hỗ trợ. | Có thể dùng để giới hạn IPv6; không suy từ IPv4 rằng IPv6 đã được publish. |
| `192.168.x.y:9229:9229` | Thiết bị có thể tới địa chỉ LAN đó, tùy routing/firewall. | Không nên nếu không có yêu cầu chia sẻ và kiểm soát. |
| `9229:9229` hoặc `0.0.0.0:9229:9229` | Các interface host và mạng có thể tới chúng. | **Tránh** đối với debugger nhạy cảm. |
| `network_mode: host` và debugger nghe `0.0.0.0` | Listener xuất hiện trong network namespace host. | Rủi ro cao; không dùng theo mẫu lab. |

**Không coi `127.0.0.1` là ranh giới bảo mật tuyệt đối.** Process khác trên cùng host vẫn có thể kết nối, và container cùng Docker network có thể kết nối trực tiếp tới cổng container nếu không có chặn mạng riêng.

**Caveat theo phiên bản Docker Engine:** tài liệu Docker ghi nhận ở các bản **trước 28.0.0**, host trên cùng phân đoạn mạng L2 trong một số tình huống có thể truy cập cổng dù được publish với địa chỉ localhost. Điều này là lý do phải cập nhật Engine và không sử dụng loopback host bind như biện pháp bảo vệ duy nhất cho debugger có quyền thực thi mã.

Các cấu hình mạng đặc biệt như direct routing, host networking, proxy hoặc firewall tùy biến cũng có thể làm khác kỳ vọng. Nếu thực sự cần gỡ lỗi remote, dùng VPN/SSH tunnel có xác thực và kiểm tra chính sách mạng thay vì mở debugger ra LAN.

### 3.2. Quy tắc bảo vệ tối thiểu

1. **Không bật debugger trong base/production image nếu không cần.** Chỉ khởi chạy debug listener khi chủ động yêu cầu.
2. Publish trên **host loopback** cho local dev; không dùng mapping mọi interface làm mặc định.
3. Không đặt debugger trên service chứa credential production, dữ liệu khách hàng hoặc Docker socket nếu có lựa chọn dùng môi trường dev giả lập.
4. Cấp **ít secret và quyền nhất**, tránh `privileged: true`, `network_mode: host`, bind mount host nhạy cảm.
5. Hạn chế các container không tin cậy chia sẻ network với service có debugger.
6. Nếu cần truy cập remote, mở đường **SSH tunnel/VPN có kiểm soát** thay vì publish thẳng port.
7. Khi kết thúc phiên, **tắt debugger listener và xóa host port mapping**, không chỉ đóng cửa sổ IDE.
8. Không chia sẻ URL WebSocket inspector, crash dump hoặc ảnh chụp biến có token trên chat/ticket.

Nguồn: [Node.js — Debugging: Security implications](https://nodejs.org/learn/getting-started/debugging), [Node CLI — `--inspect`](https://nodejs.org/api/cli.html#--inspecthostport), [debugpy README](https://github.com/microsoft/debugpy).

## 4. Thiết kế quy trình dev bằng file Compose riêng

### 4.1. Giữ file base không có debug port

`compose.yaml` nên mô tả chế độ chạy bình thường, không xuất bản cổng gỡ lỗi:

```yaml
name: debug-port-lab

services:
  api:
    image: node:22-alpine
    working_dir: /app
    command: ["node", "app.js"]
    ports:
      - "127.0.0.1:8088:3000"
```

Ví dụ trên chưa đủ để chạy vì chưa cung cấp `app.js`; phần lab ở mục 5 sẽ bổ sung file và bind mount.

Khi khởi động với:

```bash
docker compose -f compose.yaml up -d
```

service có thể mở HTTP cổng 8088 trên host loopback, nhưng **không có listener hoặc host port debugger**.

### 4.2. Chỉ thêm debug bằng `compose.debug.yaml`

`compose.debug.yaml`:

```yaml
services:
  api:
    command: ["node", "--inspect=0.0.0.0:9229", "app.js"]
    ports:
      - "127.0.0.1:9229:9229"
```

Sử dụng **hai file tường minh**:

```bash
docker compose -f compose.yaml -f compose.debug.yaml config --quiet
docker compose -f compose.yaml -f compose.debug.yaml up -d
```

Compose merge theo thứ tự:

- `command` ở debug file **thay thế** command base.
- `ports` có thể được **ghép thêm** theo quy tắc uniqueness. Cổng HTTP `127.0.0.1:8088:3000` ở base vẫn còn, và cổng debug `127.0.0.1:9229:9229` được bổ sung.
- Những phần không thay đổi như image, volume, network vẫn được giữ.

**Cảnh báo quan trọng:** nếu base đã có một mapping không an toàn như `"9229:9229"`, thêm `"127.0.0.1:9229:9229"` ở debug file **không chắc loại bỏ** mapping cũ. Hai mục có host IP khác nhau có thể cùng tồn tại hoặc gây xung đột khi bind. **Sửa/xóa mapping không an toàn ở nguồn**; luôn kiểm tra `docker compose ... config` trước `up`.

### 4.3. Vì sao không đặt luôn `compose.override.yaml`?

Docker Compose có quy ước **tự đọc `compose.override.yaml`** cùng `compose.yaml` khi dùng lệnh mặc định, tùy cách gọi. Nếu đặt debug port ở file override mặc định, developer có thể bật debugger **ngoài ý định** chỉ với `docker compose up`.

Đặt tên tường minh `compose.debug.yaml` và yêu cầu `-f compose.yaml -f compose.debug.yaml` giúp người chạy ý thức được đang kích hoạt chế độ có quyền nhạy cảm. Cũng nên **không chép debug file vào bộ tệp triển khai CI/prod**.

### 4.4. Đừng gắn `profiles: [debug]` tùy tiện lên service chính

Compose profiles bật/tắt **service**, không phải bật/tắt riêng một field `ports` trong service. Nếu thêm:

```yaml
services:
  api:
    profiles: [debug]
```

vào service `api`, service có thể **không chạy ở chế độ thường**. Điều này thường không phải ý định khi chỉ muốn port 9229 xuất hiện trong một phiên debug.

Profiles phù hợp hơn với **service phụ trợ riêng**, ví dụ một dashboard/debug-tool có `profiles: [debug]`, còn API chính vẫn hoạt động bình thường. Muốn đổi `command` và port của **cùng service**, tệp override explicit `-f` thường dễ kiểm soát hơn.

Nguồn: [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/), [Merge Specification](https://docs.docker.com/reference/compose-file/merge/), [Compose profiles](https://docs.docker.com/compose/how-tos/profiles/).

## 5. Bài thực hành: HTTP API bình thường và Node.js inspector chỉ ở localhost

Bài lab tự chứa này dùng Node.js có sẵn inspector trong runtime và một HTTP server chỉ sử dụng thư viện chuẩn. Không cần npm install, database, secrets hay volume dữ liệu quan trọng.

### 5.1. Điều kiện và cấu trúc

Yêu cầu:

- Docker Compose plugin và Docker Engine hoặc Docker Desktop chạy Linux containers.
- Có thể pull `node:22-alpine` nếu image chưa có.
- Host port 8088 và 9229 chưa bị chiếm.
- Làm trên máy phát triển tin cậy, không dùng máy public/shared runner; không sử dụng credential thật trong demo.

Tạo thư mục riêng:

```text
debug-port-lab/
├── app.js
├── compose.yaml
└── compose.debug.yaml
```

Chỉ **viết hai file YAML và JavaScript trong thư mục bài lab của bạn** khi thực hành riêng; bài Markdown này cung cấp nội dung để sao chép, không tự tạo những file thực hành trên máy hiện tại.

### 5.2. Tệp `app.js`

```javascript
const http = require("node:http");

let requestCount = 0;

const server = http.createServer((req, res) => {
  requestCount += 1;

  res.writeHead(200, {
    "content-type": "text/plain; charset=utf-8",
  });
  res.end("app-ok requests=" + requestCount + "\n");
});

server.listen(3000, "0.0.0.0", () => {
  console.log("HTTP_READY port=3000");
});

process.on("SIGTERM", () => {
  console.log("SIGTERM_RECEIVED");
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 5000).unref();
});
```

Giải thích:

- HTTP server lắng nghe `0.0.0.0:3000` **trong container**, để Docker có thể chuyển tiếp host port 8088 tới nó.
- `requestCount` là một biến đơn giản để IDE có thể đặt breakpoint hoặc quan sát; không chứa dữ liệu nhạy cảm.
- `SIGTERM` handler minh họa cách dừng HTTP listener có kiểm soát khi Compose dừng container.
- Không có code tự mở debugger. Inspector chỉ xuất hiện khi **command** có `--inspect`.

### 5.3. Tệp `compose.yaml`: chế độ thường

```yaml
name: debug-port-lab

services:
  api:
    image: node:22-alpine
    working_dir: /app
    init: true
    command: ["node", "app.js"]
    volumes:
      - type: bind
        source: ./app.js
        target: /app/app.js
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:8088:3000"
```

Ở đây:

- File nguồn `app.js` phải **tồn tại** trên host; `create_host_path: false` tránh Docker âm thầm tạo thư mục sai kiểu.
- `read_only: true` cho phép container đọc source mà không sửa file trên host.
- `init: true` giúp xử lý một số nhiệm vụ PID 1; không phải cơ chế hạn chế debug port.
- Port HTTP được publish trên host loopback; không có port 9229.
- Chế độ này đủ cho nhiều lần phát triển bình thường nếu không cần breakpoint.

### 5.4. Tệp `compose.debug.yaml`: chỉ bật khi cần

```yaml
services:
  api:
    command: ["node", "--inspect=0.0.0.0:9229", "app.js"]
    ports:
      - "127.0.0.1:9229:9229"
```

Đừng chuyển phần `--inspect=0.0.0.0:9229` và debug mapping vào `compose.yaml` dùng chung. Override cần được **chọn có chủ ý**.

Lưu ý khi inspector nghe `0.0.0.0` trong container: một container khác trên cùng network Compose có thể truy cập cổng 9229 của `api`. Lab chỉ có một service, nhưng khi ghép vào stack nhiều service, cần xem lại network isolation và quyền của các container đồng mạng.

### 5.5. Bước 1 — Chạy chế độ bình thường

Từ thư mục `debug-port-lab`:

```bash
docker compose version
docker context show
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
```

Trên Linux/macOS/WSL, kiểm tra HTTP:

```bash
curl --fail --silent --show-error http://127.0.0.1:8088/
```

Trên PowerShell, dùng `curl.exe` nếu muốn tránh khác biệt alias:

```powershell
curl.exe --fail --silent --show-error http://127.0.0.1:8088/
```

Kỳ vọng phản hồi:

```text
app-ok requests=1
```

Nếu request khác đã chạy trước thì bộ đếm có thể lớn hơn 1.

Ở chế độ thường, lệnh:

```bash
curl --connect-timeout 2 http://127.0.0.1:9229/json/version
```

**dự kiến không kết nối được** vì service chưa mở inspector và chưa publish port 9229. Kết quả thất bại là hành vi mong muốn. Trên PowerShell có thể dùng `curl.exe` với các tùy chọn tương ứng.

### 5.6. Bước 2 — Kiểm tra cấu hình debug trước khi mở port

Chạy:

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  config
```

Từ output `config`, kiểm tra:

| Trường | Kỳ vọng |
| --- | --- |
| `api.command` | Có `--inspect=0.0.0.0:9229`. |
| HTTP mapping | `127.0.0.1:8088` → container `3000`. |
| Debug mapping | `127.0.0.1:9229` → container `9229`. |
| Có mapping không an toàn tới cổng 9229? | **Không** có `0.0.0.0:9229` hoặc mapping không ghi host IP. |
| `api.volumes` | File bind `app.js` read-only như ở base. |

Kết quả normalized của Compose có thể hiển thị `ports` ở cú pháp dài và thứ tự khác YAML nguồn. Đừng kiểm tra bằng cách so từng byte; xem đúng `host_ip`, `published` và `target`.

Nếu model thực tế có thêm một mapping debug trên mọi interface, **không chạy `up`** cho tới khi đã loại bỏ nguồn cấu hình tạo mapping đó.

### 5.7. Bước 3 — Bật debugger bằng bộ file tường minh

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  ps

docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  port api 9229
```

Do `command` và `ports` thay đổi, Compose thường **recreate** container `api` để áp dụng cấu hình mới. `docker compose restart` **không phải** cách áp dụng một mapping mới vì restart container cũ không tái tạo cấu hình port binding.

Kết quả `port api 9229` dự kiến mô tả host mapping tương đương:

```text
127.0.0.1:9229
```

Output có thể khác chi tiết theo Docker Engine/Compose/backend; quan trọng là port 9229 được gắn **chỉ vào host loopback**.

### 5.8. Bước 4 — Kiểm tra Node inspector mà không attach IDE

Từ **máy host chạy Docker local**, thử endpoint discovery của Node inspector:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:9229/json/version
```

Kỳ vọng JSON có metadata về inspector/browser protocol. Không phải API nghiệp vụ của app. Không cần đăng nội dung JSON lên nơi công khai vì endpoint có thể chứa metadata liên quan phiên debugger.

Kiểm tra lại HTTP server:

```bash
curl --fail --silent --show-error http://127.0.0.1:8088/
```

Cổng 8088 vẫn phản hồi dù `command` đã bật inspector, trừ khi app đang bị IDE tạm dừng ở breakpoint.

**Không dùng `--inspect-brk` trong lab cơ bản** nếu bạn cần HTTP server lên ngay: tùy chọn này tạm dừng tiến trình từ lúc startup và có thể khiến healthcheck hoặc lệnh HTTP chờ mãi cho tới khi debugger attach.

### 5.9. Bước 5 — Gắn IDE và map source code

Ví dụ cấu hình **VS Code Node Debugger** có thể được người học nhập vào IDE:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "type": "node",
      "request": "attach",
      "name": "Attach Node in Compose (local)",
      "address": "127.0.0.1",
      "port": 9229,
      "localRoot": "${workspaceFolder}",
      "remoteRoot": "/app"
    }
  ]
}
```

Trong lab:

- `address` trỏ tới host loopback, **không** phải service DNS `api`.
- `port` là **host port** đã publish, không phải cổng 3000 của HTTP server.
- `localRoot` là thư mục VS Code mở chứa `app.js`; `remoteRoot` là thư mục code trong container.
- Nếu IDE mở một thư mục cha khác, cần sửa mapping nguồn để breakpoint khớp file.
- Đặt breakpoint trong callback `createServer`, sau đó gửi request HTTP vào `127.0.0.1:8088`.

Khi breakpoint dừng chương trình, việc API chậm/không phản hồi trong giây lát là **hiệu ứng gỡ lỗi**, không nhất thiết là lỗi Docker networking.

Bạn cũng có thể dùng Chrome DevTools theo hướng dẫn Node.js nếu môi trường hỗ trợ. Không chia sẻ WebSocket inspector URL hoặc để trình duyệt/extension không tin cậy gắn vào inspector.

### 5.10. Bước 6 — Kiểm tra giới hạn truy cập đúng mức

Trên host phát triển:

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  port api 9229
```

Kết quả cần có host IP `127.0.0.1`. Trên Linux host có thể kiểm tra listener/forwarding bằng công cụ như `ss -lntp`; trên Windows PowerShell có thể dùng `Get-NetTCPConnection -LocalPort 9229` nếu phù hợp. Docker Desktop có thể dùng proxy/VM nên hình thức process/forwarding không giống Linux native.

Nếu có **một máy thử nghiệm LAN được phép** và chính sách nội bộ cho phép, có thể kiểm tra rằng cổng debugger **không được truy cập qua IP LAN của Docker host**. Tuy nhiên **không công bố port lên internet** hoặc tự mở firewall chỉ để kiểm chứng bài lab.

**Giới hạn của phép thử:** ngay cả khi máy LAN không tới được `host:9229`, container khác cùng Docker network vẫn có thể nối tới `api:9229`. Host loopback binding **không phải ACL ở tầng network container**.

### 5.11. Bước 7 — Tắt debugger hoàn toàn sau buổi học

Để dọn stack dev debug:

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  down
```

Sau đó, nếu muốn chạy lại API bình thường:

```bash
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
docker compose -f compose.yaml config --quiet
```

Không còn debug override trong command/port mapping của API vừa được tạo từ base. Kiểm tra `ps` và phép thử kết nối cổng 9229: nó **phải không còn được publish** bởi project lab.

Chỉ đóng IDE hoặc dừng debugger client **không đủ**: nếu service vẫn chạy bằng `--inspect` và có `ports`, endpoint debug vẫn được mở.

Bài lab không có named volume chứa dữ liệu, nên `down` an toàn cho tài nguyên Compose của chính lab. Với stack có PostgreSQL/Redis production, không dùng `down -v` chỉ vì muốn tắt port debug.

## 6. Python debugpy và Java JDWP: cùng nguyên tắc, khác giao thức

### 6.1. Python với `debugpy`

Ví dụ **chỉ dùng khi image đã cài `debugpy`** và module `myapp` có thật:

```yaml
services:
  api:
    image: example/python-api:dev
    command:
      - python
      - -m
      - debugpy
      - --listen
      - 0.0.0.0:5678
      - -m
      - myapp
    ports:
      - "127.0.0.1:5678:5678"
```

Giải thích:

- `--listen 0.0.0.0:5678` đặt **debugpy listener trong container**.
- `127.0.0.1:5678:5678` publish lên host loopback.
- IDE dùng địa chỉ host `127.0.0.1` và port 5678.
- `--wait-for-client` là tùy chọn có thể khiến ứng dụng **chưa bắt đầu chạy** cho tới khi debugger attach; tránh dùng trong CI/healthcheck nếu không chủ đích.
- Các máy/container cùng mạng có thể truy cập listener debugpy nếu network không chặn. Theo debugpy, ai kết nối được có thể thực thi mã trong tiến trình được debug.

Đừng thay lệnh run/entrypoint trong image production bằng debugpy mà chưa xác định runtime module và cách khởi động thực tế. Với Flask/FastAPI/Django có auto-reload, debugger có thể gắn nhầm vào process giám sát thay vì worker; phải kiểm tra process model.

Nguồn: [debugpy README](https://github.com/microsoft/debugpy).

### 6.2. Java JDWP

Ví dụ JVM **Java 9+ có hỗ trợ JDWP**, và `/app/app.jar` thực sự tồn tại:

```yaml
services:
  api:
    image: example/java-api:dev
    command:
      - java
      - "-agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=*:5005"
      - -jar
      - /app/app.jar
    ports:
      - "127.0.0.1:5005:5005"
```

- `address=*:5005` khiến JDWP nghe trên các interface trong container theo cú pháp JVM thích hợp.
- `suspend=n` để ứng dụng khởi động không phải chờ debugger; `suspend=y` sẽ chờ attach.
- `127.0.0.1:5005:5005` chỉ publish host loopback cho IDE local.
- JDWP có thể cấp quyền mạnh đối với runtime Java; không mở trực tiếp cổng 5005 ra mạng không tin cậy.

**Cú pháp listener thay đổi theo phiên bản JVM.** Đối với Java cũ và các runtime khác nhau, phải kiểm tra tài liệu của JVM đang chạy; ví dụ này không phải công thức chung cho mọi image.

### 6.3. Bảng lựa chọn nhanh

| Công nghệ | Container debug port thường gặp | Listener trong container | Host publish khuyến nghị |
| --- | --- | --- | --- |
| Node.js inspector | `9229/tcp` | `--inspect=0.0.0.0:9229` | `127.0.0.1:9229:9229` |
| Python debugpy | `5678/tcp` | `--listen 0.0.0.0:5678` | `127.0.0.1:5678:5678` |
| Java JDWP | `5005/tcp` | `address=*:5005` cho JVM hỗ trợ | `127.0.0.1:5005:5005` |

Các port trên là **quy ước phổ biến**, không bắt buộc. Nếu host port xung đột, có thể đổi host port, ví dụ `127.0.0.1:19229:9229`, rồi IDE phải nối port **19229**, còn tiến trình Node vẫn dùng port **9229** trong container.

## 7. Khi Docker daemon không chạy ngay trên máy mở IDE

### 7.1. Docker Desktop và WSL 2

Với Docker Desktop trên macOS/Windows, Linux containers chạy trong môi trường VM/backend được Desktop quản lý. Published port trên host loopback thường được Desktop chuyển tiếp để bạn dùng `127.0.0.1:9229` từ IDE trên máy host.

Tuy nhiên cần xác minh:

- Docker Desktop thực sự đang chạy Linux containers và Docker context đang trỏ tới daemon mong muốn.
- Host port không bị ứng dụng khác dùng hoặc bị security software chặn.
- VS Code/IDE chạy trên Windows host hay trong một WSL 2 distro; đường đi loopback giữa các namespace tùy backend và cấu hình WSL.
- Debug listener bên trong container nghe `0.0.0.0` hoặc interface container thích hợp, không chỉ `127.0.0.1` của riêng container.

Không hardcode một IP bridge/VM như `172.17.0.1` để thay published port; nó không giải quyết việc xác định đúng debugger host và có thể thay khi restart Desktop hoặc network.

### 7.2. Docker context từ xa

Giả sử bạn mở IDE trên laptop A nhưng `docker context show` trỏ tới Docker Engine trên server B.

Cấu hình:

```yaml
ports:
  - "127.0.0.1:9229:9229"
```

thường bind port ở **host chạy Docker daemon B**, không phải laptop A. Khi đó IDE trên laptop không tự kết nối được `127.0.0.1:9229` vì loopback của laptop A khác loopback của server B.

**Không sửa bằng cách đổi thành `0.0.0.0:9229:9229`** nếu server đang ở LAN/internet. Thay vào đó, dùng một tunnel đã xác thực từ laptop tới host B, ví dụ khi SSH được phê duyệt:

```bash
ssh -N \
  -L 127.0.0.1:9229:127.0.0.1:9229 \
  developer@remote-docker-host
```

Giải thích:

- Phần `127.0.0.1:9229` trước dấu hai chấm trong `-L` là listener **trên laptop**.
- Phần `127.0.0.1:9229` ở đích là nơi SSH server **trên máy B** sẽ kết nối.
- Chỉ hoạt động khi SSH server trên máy B có thể tới đúng host-published port của Docker daemon.
- IDE trên laptop kết nối `127.0.0.1:9229` qua tunnel.
- SSH là cơ chế bảo vệ đường truyền và truy cập, nhưng vẫn phải dùng khóa/tài khoản được phê duyệt và tắt tunnel khi xong.

Trên remote CI runner, không nên mở debug port ra mạng công cộng để “attach khi build fail”; ưu tiên log, trace, test artifacts đã được làm sạch hoặc môi trường debug cô lập có thời gian sống ngắn.

### 7.3. Một số giới hạn của `127.0.0.1`

- Host loopback ngăn một số đường truy cập trực tiếp từ bên ngoài, nhưng **không ngăn process khác trên chính host**.
- Debugger vẫn có thể được gọi qua IP/container port bởi một container khác trong **cùng Docker network**.
- Docker Engine cũ hơn `28.0.0` có caveat bảo mật với port publish vào localhost từ cùng L2 network.
- Docker Desktop, rootless, firewall, direct routing và IPv6 có khác biệt; phải kiểm thử **trên đúng nền tảng** thay vì chỉ đọc YAML.

Vì thế, giới hạn host IP là **một lớp giảm bề mặt tấn công**, không thay thế network isolation, quản lý quyền và không đưa credential thật vào container debug.

## 8. Chẩn đoán lỗi attach debugger có phương pháp

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và sửa |
| --- | --- | --- |
| `Connection refused` tại `127.0.0.1:9229` | Inspector chưa được bật, service chưa recreate hoặc không publish host port. | Xem `command` trong `config`, `ps` và `docker compose port api 9229`. |
| `ports` đúng nhưng inspector vẫn không kết nối | Debugger chỉ nghe `127.0.0.1` **bên trong container**, không nghe interface container. | Xem lệnh khởi động và cấu hình listener; dùng interface container phù hợp trong môi trường tin cậy. |
| IDE nối được TCP nhưng không attach được | Sai giao thức: Node inspector ≠ debugpy ≠ JDWP; sai phiên bản IDE extension. | Chọn adapter debug và protocol đúng với ứng dụng. |
| HTTP chạy tốt ở port 8088 nhưng debug fail | HTTP và debugger là **hai listener khác nhau**. | Kiểm tra port 9229 riêng, không suy từ HTTP healthy. |
| Port 9229 đã được dùng | IDE/server cũ, container khác hoặc một tiến trình host đang chiếm cổng. | Đổi host port sang `19229`; giữ container port 9229, sửa IDE. |
| `--inspect-brk` làm API không lên | Node tạm dừng từ startup chờ debugger. | Dùng `--inspect` khi muốn API chạy ngay; chỉ dùng `--inspect-brk` có chủ đích. |
| Debugger có thể truy cập từ LAN | Mapping `9229:9229` hoặc `0.0.0.0`, hoặc cấu hình mạng/daemon đặc biệt. | Loại bỏ host mapping rộng, bind loopback, cập nhật Engine và xem firewall. |
| Sau thêm override vẫn có host mapping không an toàn | `ports` được merge; mục cũ không tự bị xóa. | Xem merged `config`, xóa dòng không an toàn ở base/template. |
| Container khác cùng network vào được `api:9229` | Host loopback binding chỉ kiểm soát publish qua host, không là ACL nội bộ. | Xem network membership và giới hạn peer access; không cấp secret/privileged quá rộng. |
| `docker compose restart` không bật port mới | Port mapping được xác lập khi tạo container. | Dùng `up -d` với đúng bộ `-f` để Compose recreate nếu cấu hình đổi. |
| `docker compose run api` không publish debug port | `run` không tạo service ports mặc định. | Nếu thực sự cần, dùng `run --service-ports` hoặc `--publish` có host IP phù hợp; tránh port collision. |
| IDE trên laptop không tới `127.0.0.1` khi dùng remote context | Published port nằm trên **remote daemon host**. | Dùng SSH tunnel/VPN được phê duyệt, không publish all interfaces. |
| Breakpoint không khớp source | Local path và container path khác; file bind chưa đúng, transpilation/source maps. | Đặt `localRoot`/`remoteRoot` hoặc source map theo runtime. |
| Gỡ debug override nhưng port vẫn tồn tại | Container cũ chưa được recreate/down, hoặc file tự động override còn được đọc. | Kiểm tra `config`/`ps` với đúng bộ file, dùng `down` rồi `up` base. |
| `expose: ["9229"]` mà không có host port | `expose` không publish host port. | Phân biệt giao tiếp nội bộ và host publish; đừng dùng expose làm biện pháp bảo mật. |
| `ports` báo lỗi với `network_mode: host` | Host network bỏ qua/cấm port publishing. | Dùng bridge networking cho lab, không đổi network mode để mở debugger. |
| Log chứa WebSocket inspector URL hoặc dữ liệu nhạy cảm | Runtime/IDE in thông tin debug hoặc code log object chứa secret. | Giới hạn log, không công bố endpoint, rotate credential nếu đã lộ. |

### 8.1. Quy trình kiểm tra theo từng lớp

1. **Xem nguồn cấu hình:** file base có debug flag không? file override nào được chọn? `COMPOSE_FILE`/`-f` có đúng không?
2. **Xem model:** `docker compose -f compose.yaml -f compose.debug.yaml config` có đúng `command`, `host_ip`, `published`, `target`?
3. **Xem container runtime:** `docker compose ... ps` có đang chạy và port mapping có được publish?
4. **Xem tiến trình:** debugger có thật sự bật trong app không? Node `--inspect`, debugpy `--listen` hoặc JDWP agent có hoạt động?
5. **Kiểm tra host endpoint:** từ đúng Docker host, thử kết nối đến `127.0.0.1:HOST_PORT`; với Node dùng endpoint `/json/version`.
6. **Kiểm tra IDE:** adapter đúng, host port đúng, source mapping đúng, không bị breakpoint chặn khởi động.
7. **Kiểm tra bảo mật:** không còn mapping trên mọi interface, không có peer container không tin cậy, không có secret production.
8. **Dọn và thử lại:** đóng IDE, tắt debugger bằng `down` hoặc recreate về base, xác minh cổng không còn mở.

**Lưu ý:** `docker compose config --quiet` chỉ kiểm tra cấu hình tĩnh, không chứng minh tiến trình đã listen hay cổng được firewall cho phép.

## 9. Kết hợp với quy trình DevOps nhiều service

Trong dự án có API, PostgreSQL, Redis và worker, không cần publish cổng DB/Redis/debugger chỉ để các container nói chuyện với nhau. Container cùng network dùng tên service và cổng **bên trong container**, ví dụ `db:5432` và `cache:6379`.

Ví dụ mô hình dev (chưa đủ để chạy vì image API giả định):

```yaml
services:
  api:
    image: example/api:dev
    environment:
      DB_HOST: db
      CACHE_HOST: cache
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8080"

  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      retries: 10

  cache:
    image: redis:7-alpine

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Từ cấu hình trên:

- `db` và `cache` không cần `ports` cho các kết nối nội bộ.
- `db_data` là nơi lưu dữ liệu PostgreSQL, **không phải** phần của quy trình debug port.
- `db_password` được cấp qua secret file; không in nó trong debugger screenshot hoặc logs.
- `depends_on: service_healthy` giúp startup, nhưng API vẫn phải tự retry/reconnect khi DB down sau đó.
- Nếu muốn debug API, chỉ bổ sung command/listener và host port trong **override dev** tường minh.
- Debugger có quyền xem runtime nên dùng dữ liệu giả, không có credential production.

### 9.1. CI và staging

Trong CI thông thường:

- Không nạp `compose.debug.yaml`.
- Không bật `--inspect-brk` hoặc `--wait-for-client` làm job treo.
- Không publish cổng debug lên shared runner.
- Nếu cần điều tra lỗi, thu thập logs/trace/test outputs đã loại thông tin nhạy cảm.
- Chỉ khi có môi trường debug cô lập, thời gian sống ngắn, người phụ trách và đường truy cập xác thực mới xem xét bật remote debugger.

Trong staging hoặc production, cần quy trình phê duyệt và biện pháp quản trị mạnh hơn một dòng `ports`. Đừng biến cấu hình local thuận tiện thành cổng quản trị lâu dài.

### 9.2. Các câu hỏi review bắt buộc

Trước khi phê duyệt một thay đổi Compose có debug port:

1. Listener debug có bật **chỉ** trong chế độ dev?
2. Host mapping có ghi rõ `127.0.0.1` hoặc một chính sách truy cập tương đương đã được phê duyệt?
3. Có cổng debug nào thừa hưởng từ base/extends/override khác không?
4. Cùng network có container không tin cậy nào có thể nối trực tiếp cổng debug không?
5. Có secret, Docker socket, dữ liệu thật hoặc quyền đặc biệt nào trong container debug không?
6. Có hướng dẫn tắt debugger và xác minh port đóng sau buổi làm việc không?
7. Docker daemon nằm ở đâu, và ai có thể kết nối port thực tế?
8. Có ghi log, ảnh chụp IDE hay artifact nào làm lộ giá trị từ bộ nhớ của ứng dụng không?

## 10. Bài tập tự đánh giá

### Tình huống 1 — Hai địa chỉ `0.0.0.0` khác nhau

Bạn thấy:

```yaml
command: ["node", "--inspect=0.0.0.0:9229", "app.js"]
ports:
  - "127.0.0.1:9229:9229"
```

**Hỏi:** Tại sao Node nghe `0.0.0.0` mà host vẫn chỉ publish `127.0.0.1`?

**Đáp án:** Vì đó là **hai network namespace/lớp khác nhau**. `0.0.0.0` trong command khiến Node nghe trên interface container; `127.0.0.1` trong `ports` giới hạn host publishing về loopback. Tuy nhiên debugger vẫn có thể tới được từ container khác cùng network, nên đây chưa phải bảo vệ tuyệt đối.

### Tình huống 2 — Nhầm host và container port

Compose dùng `"127.0.0.1:19229:9229"`. IDE phải kết nối cổng nào?

**Đáp án:** IDE trên host local dùng `127.0.0.1:19229`. Node vẫn nghe `9229` bên trong container. Đổi host port giúp tránh xung đột mà không cần đổi debugger port trong ứng dụng.

### Tình huống 3 — `ports` mở cổng ngoài ý muốn

`compose.yaml` chứa `"9229:9229"` và `compose.debug.yaml` thêm `"127.0.0.1:9229:9229"`.

**Hỏi:** Override có chắc làm mapping đầu tiên biến mất không?

**Đáp án:** Không. `ports` là một danh sách được merge theo quy tắc Compose và những mục khác host IP có thể cùng tồn tại hoặc gây xung đột. Phải loại bỏ mapping rộng từ cấu hình base/template và kiểm tra model cuối bằng `docker compose config`.

### Tình huống 4 — Sai bind address trong container

Node chạy `--inspect=127.0.0.1:9229` **trong container**, Compose đã publish host loopback tới container port 9229 nhưng IDE không attach.

**Đáp án:** Với bridge network thông thường, Docker forwarding cần listener reachable trên interface container, còn Node chỉ nghe loopback của riêng container. Chọn listener phù hợp như `0.0.0.0:9229` trong container **chỉ khi** host publishing/network đã được hạn chế và môi trường debug tin cậy.

### Tình huống 5 — Dùng profile để bật một port

Nhóm thêm `profiles: [debug]` lên service `api` nhằm chỉ bật port 9229 lúc dev, nhưng khi chạy bình thường API không xuất hiện.

**Đáp án:** `profiles` điều khiển **toàn bộ service**, không phải riêng field `ports`. Với cùng service, sử dụng override riêng; profile nên áp dụng cho debug tooling/service độc lập khi thích hợp.

### Tình huống 6 — Remote Docker daemon

Docker CLI trên laptop dùng remote context tới máy CI. Compose publish `127.0.0.1:9229:9229`; IDE trên laptop không tới được `127.0.0.1:9229`.

**Đáp án:** Port được publish ở host của **remote Docker daemon**, không phải loopback laptop. Dùng đường hầm SSH/VPN được cấp quyền hoặc môi trường debug cô lập; không đổi thành `0.0.0.0` để mở từ xa một cách tùy tiện.

### Tình huống 7 — Dùng `docker compose run`

Service có `ports` đúng, nhưng `docker compose run api` khởi tạo container một lần và IDE không thấy cổng.

**Đáp án:** `docker compose run` **không publish service ports mặc định**. Có thể dùng `run --service-ports` nếu thực sự muốn và host port đang rảnh, nhưng để chạy server dài hạn thường dùng `up` với đúng file debug đơn giản hơn.

### Tình huống 8 — Tắt IDE đã đủ chưa?

Developer đóng cửa sổ VS Code nhưng API vẫn chạy Node `--inspect` và Compose vẫn publish `127.0.0.1:9229`.

**Đáp án:** Chưa đủ. Debug listener và host mapping vẫn có thể tồn tại. Phải tắt stack debug hoặc recreate lại service bằng cấu hình base, rồi kiểm tra cổng 9229 không còn được publish.

### Checklist hoàn thành

- Tôi phân biệt được **debug listener trong container** và **host-published port**.
- Tôi biết dùng `ports: ["127.0.0.1:9229:9229"]` hoặc `host_ip: 127.0.0.1`, không mặc định dùng `9229:9229`.
- Tôi hiểu debugger có thể cho phép thực thi mã và không nên mở ra mạng không tin cậy.
- Tôi biết `expose`/`EXPOSE` không publish cổng và không phải ACL cho container cùng network.
- Tôi sử dụng `compose.debug.yaml` explicit cùng `-f` thay vì để cổng debug trong base.
- Tôi kiểm tra merge `ports` để tránh giữ lại một mapping rộng từ file khác.
- Tôi dùng `docker compose port`, `ps`, `config` và một endpoint phù hợp để xác minh.
- Tôi biết dùng host port tương ứng trong IDE và map `localRoot`/`remoteRoot` nếu cần.
- Tôi hiểu remote daemon/WSL 2/Docker Desktop có thể thay đổi cách truy cập host localhost.
- Tôi biết khi nào dùng SSH tunnel, khi nào phải tắt debugger, và không đưa secret production vào phiên debug.

## Tài liệu tham khảo

- [Docker Docs — Publishing ports](https://docs.docker.com/engine/network/port-publishing/) — host bind IP, khác biệt public/localhost và cảnh báo phiên bản Docker Engine trước 28.0.0.
- [Docker Docs — Compose `ports`](https://docs.docker.com/reference/compose-file/services/#ports) — short/long syntax, `host_ip`, `published` và giới hạn với `network_mode: host`.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — file override và quy tắc merge `ports`.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/) — profiles điều khiển services, không phải từng field.
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/) — kiểm tra published port runtime.
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/) — không publish service ports mặc định, tùy chọn `--service-ports`.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — DNS giữa container, network isolation và host port mapping.
- [Node.js — Debugging](https://nodejs.org/learn/getting-started/debugging) và [`--inspect`](https://nodejs.org/api/cli.html#--inspecthostport) — inspector security, listener và DevTools protocol.
- [Microsoft debugpy](https://github.com/microsoft/debugpy) — debugpy `--listen`, `--wait-for-client` và cảnh báo thực thi mã khi port có thể truy cập.
- [VS Code — Node.js Debugging](https://code.visualstudio.com/docs/nodejs/nodejs-debugging) — attach vào tiến trình và map `localRoot`/`remoteRoot`.
