# Đánh giá thiết bị, GPU và tính năng phụ thuộc hệ điều hành

Trong chương **Khác biệt nền tảng** của module **DEVOPS_DOCKER_COMPOSE**, chúng ta đã có thể khai báo và vận hành một stack nhiều container với service, network, volume, biến môi trường và healthcheck. Nhưng một Compose file chạy tốt trên Linux x86-64 chưa chắc chạy tương tự trên laptop Apple Silicon, Docker Desktop dùng WSL2, một Docker Engine rootless hay CI runner chạy từ xa. Điều này đặc biệt quan trọng khi ứng dụng cần **GPU, thiết bị USB/serial, camera, bộ tăng tốc AI, device node trong `/dev` hoặc tính năng riêng của Linux kernel**.

Có ba câu hỏi cần tách biệt:

1. **Ứng dụng và image có chạy được trên kiến trúc/hệ điều hành của Docker Engine không?** Một image Linux `amd64` không đương nhiên chạy native trên Engine `arm64` hoặc Windows containers mode.
2. **Host/VM có nhận thiết bị và driver không?** Máy có GPU vật lý chưa đủ nếu driver, container runtime hoặc lớp ảo hóa không cấp GPU cho Linux container.
3. **Compose có mô tả và áp dụng đúng quyền truy cập thiết bị không?** `devices`, `gpus` và `deploy.resources.reservations.devices` có ý nghĩa khác nhau và mức hỗ trợ phụ thuộc phiên bản CLI, Engine, runtime/driver.

Bài này xây dựng một **quy trình đánh giá khả năng tương thích thay vì dự đoán**: xác định Docker context, OS/architecture của daemon, thiết bị thực sự có sẵn, driver và container runtime; kiểm tra model Compose; chạy một phép thử có điều kiện; rồi xác minh kết quả trên container. Lab có **Python web + Redis AOF** chạy bằng CPU và hai công cụ tùy chọn qua profile: **GPU probe NVIDIA** và **serial device probe Linux**. Người không có phần cứng vẫn thực hiện đầy đủ đường baseline CPU mà không buộc phải bật `privileged` hoặc sửa host.

> **Phạm vi:** Các lệnh GPU/serial trong bài là **bước kiểm thử tùy chọn trên host đã được phép sử dụng thiết bị**. Không chạy một tác vụ stress GPU, ghi dữ liệu vào thiết bị serial hoặc thay đổi driver hệ thống chỉ để hoàn thành lab. Nếu môi trường thiếu thiết bị, ghi rõ `SKIPPED_UNSUPPORTED`, không sửa phép thử để nó báo PASS giả.

## 1. Bốn lớp phải phân biệt khi nói “nền tảng”

```mermaid
flowchart TB
    U["Máy người dùng: macOS / Windows / Linux"] --> C["Docker CLI + Compose CLI"]
    C --> CTX["Docker context: daemon nào đang nhận lệnh?"]
    CTX --> E["Docker Engine / runtime"]
    HOST["Host thật hoặc Linux VM/WSL2"] --> E
    HW["GPU / USB / serial / thiết bị khác"] --> D["Host driver + device visibility"]
    D --> E
    E --> I["Container image: OS / CPU architecture"]
    E --> R["Runtime device mapping / GPU requests / cgroup"]
    I --> APP["Ứng dụng trong container"]
    R --> APP
    APP --> V["Test thực tế + log + inspect + đo hiệu năng"]
```

Trong Docker Desktop trên macOS/Windows, **máy chạy giao diện Docker Desktop** và **Linux VM/WSL2 nơi Linux containers được chạy** không hoàn toàn là một hệ điều hành. Khi dùng remote Docker context, máy chứa Docker Engine thậm chí có thể nằm ở một quốc gia hoặc máy chủ khác. Vì vậy:

- `uname -a` **bên trong Linux container** thường cho thông tin kernel của Linux runtime/VM/Engine, **không trực tiếp xác nhận host desktop là Linux native**.
- Một file path hoặc thiết bị của **máy chạy CLI** không tự xuất hiện tại daemon host từ xa.
- `docker compose config` chỉ cho biết cấu hình hợp lệ theo Compose model, **không tạo ra driver hoặc GPU chưa được runtime nhận diện**.
- `docker stats` chủ yếu quan sát CPU, memory, network, block I/O và PIDs; **không phải phép đo GPU utilization/VRAM đầy đủ**.
- Một image có manifest multi-platform giúp chạy trên nhiều kiến trúc CPU, **không thay việc phần cứng cụ thể phải được cấp cho container**.

### Một checklist nhận diện nền tảng

Trên terminal đã kết nối đúng Docker Engine:

```bash
docker context show
docker compose version
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
```

Diễn giải:

- `docker context show`: context nào đang được sử dụng. Context khác có thể trỏ tới daemon khác và **thiết bị trên một host khác**.
- `docker compose version`: phiên bản Compose CLI để kiểm tra hỗ trợ các trường như `gpus`, `devices` hoặc cú pháp Deploy Specification.
- `docker version`: phiên bản client/server Docker và thông tin tương thích API; client và server có thể khác phiên bản.
- `docker info --format '{{.OSType}}/{{.Architecture}}'`: kiểu OS và kiến trúc do **daemon** báo cáo. Với Linux containers trên Docker Desktop, thông tin này thường nói về **Linux VM**, không phải toàn bộ tính năng phần cứng của macOS/Windows.

**Không gửi nguyên output `docker info` hoặc inspect config lên kênh công khai** nếu nó chứa tên host, registry, địa chỉ nội bộ hoặc metadata hạ tầng nhạy cảm.

## 2. Ma trận khả năng theo các môi trường thường gặp

| Môi trường | Container Linux/`/dev` | GPU và device passthrough | Lưu ý kiểm chứng |
|---|---|---|---|
| **Docker Engine Linux native** | Linux container dùng kernel host và device nodes theo quyền runtime. | Thường thuận lợi nhất để map device; GPU còn cần host driver/toolkit và cấu hình hỗ trợ. | Kiểm tra `/dev` host, driver, cgroup, permissions, user namespaces và runtime. |
| **Docker Engine Linux rootless** | Có thể chạy Linux container nhưng quyền quản lý một số cgroup/device hạn chế. | Device access hoặc GPU request có thể không hoạt động giống rootful Engine. | Kiểm tra rootless mode, user namespace, cgroup controller và phương án được hỗ trợ. |
| **Docker Desktop macOS Intel** | Linux containers chạy qua Linux VM. | **Không mặc định** chuyển GPU đồ họa macOS hoặc thiết bị `/dev` của host vào Linux container. | CPU image architecture, file sharing, VM resources, device-specific support. |
| **Docker Desktop macOS Apple Silicon** | Linux VM phổ biến có `arm64`; một số image `amd64` dùng emulation. | GPU Apple/Metal **không tự trở thành NVIDIA CUDA device** trong container Linux. | Kiểm tra image arm64 và accelerator framework hỗ trợ; không ép `linux/amd64` để “bật GPU”. |
| **Windows + Docker Desktop WSL2 (Linux containers)** | Linux container chạy trên backend WSL2/VM. | Một số GPU NVIDIA có thể dùng acceleration nếu **Windows driver, WSL2, Docker Desktop và runtime** tương thích. USB/serial cần đường passthrough phù hợp, không tự ánh xạ COM port. | Kiểm tra từ đúng môi trường WSL2/daemon và trong container, không chỉ Device Manager. |
| **Windows containers mode** | Dùng Windows images với Windows kernel semantics. | `/dev/ttyUSB0`, Linux `/dev/dri` và các ví dụ Linux-only **không tương đương**. GPU support phụ thuộc Windows container/runtime và loại thiết bị. | Kiểm tra image OS, Engine mode và tài liệu nền tảng cụ thể. |
| **Remote Linux Engine** | Device path tồn tại trên remote host, không phải laptop. | GPU/serial chỉ dùng được nếu **remote Engine host** có phần cứng và cấp quyền. | `docker context show`, driver và device node trên remote host. |
| **CI runner/cloud VM** | Phụ thuộc runner/VM image, daemon quyền, cgroup và architecture. | Runner CPU thông thường **không có GPU**; hardware job cần runner được provision/tag phù hợp. | Phân loại CI baseline vs hardware-gated test, không đếm SKIP là GPU PASS. |

Đây là **ma trận định hướng**, không phải danh sách chứng nhận hỗ trợ của mọi bản Docker Desktop, Engine, kernel, hypervisor hoặc driver. Một nhà cung cấp có thể bổ sung GPU virtualization/USB forwarding trong phiên bản mới; hãy đánh giá phiên bản và host cụ thể.

### Hệ điều hành host khác loại image

Một lệnh pull image:

```bash
docker pull python:3.12-alpine
```

sẽ chọn biến thể phù hợp với OS/architecture mà daemon hỗ trợ khi image có manifest tương ứng. Một image `linux/amd64` và `linux/arm64` cùng tên có thể chứa binary khác nhau. Ngược lại, image chỉ build cho một kiến trúc có thể không pull/run trên kiến trúc khác, hoặc bị emulation ảnh hưởng hiệu năng.

**`platform: linux/amd64` không tạo ra CPU x86 vật lý** trên máy arm64 và cũng không sinh ra CUDA GPU. Nó yêu cầu biến thể image/architecture phù hợp với cơ chế chạy mà Engine cung cấp; dưới emulation, tốc độ, tính năng instruction set hoặc native dependency có thể khác đáng kể.

## 3. Device access là một vấn đề quyền truy cập host, không chỉ cú pháp

Linux thường hiện hardware qua device nodes như:

```text
/dev/ttyUSB0
/dev/ttyACM0
/dev/video0
/dev/dri/renderD128
/dev/nvidia0
/dev/nvidiactl
```

**Không phải máy nào cũng có các path này.** Tên device node có thể đổi sau reboot, rút/cắm USB, thay driver hoặc chuyển cách nhận diện GPU. Trong Docker Desktop, những path đó nếu tồn tại có thể là **device node của VM**, không trực tiếp là thiết bị trên host macOS/Windows.

Một mapping cơ bản ở service:

```yaml
services:
  serial_worker:
    image: alpine:3.20
    devices:
      - "/dev/ttyUSB0:/dev/labserial:rwm"
```

Đây là ví dụ **Linux host có `/dev/ttyUSB0`**, không phải file Compose chạy được ở mọi nơi:

- Vế trái là device path trên **Docker daemon host**.
- Vế phải là đường dẫn device được trình bày **bên trong container**.
- `rwm` là quyền device cgroup để read/write/mknod tương ứng khi backend hỗ trợ.
- Mapping device không tự cấp UNIX file permission hoặc membership trong group phù hợp.
- Mapping không cài driver, không tự bật USB/IP passthrough, không bảo đảm ứng dụng hiểu giao thức của thiết bị.
- Nếu host device path không tồn tại, tạo mapping phải **báo lỗi hoặc bị runtime từ chối**; đừng tạo một regular file giả có tên tương tự.

### Phân biệt devices và volumes

| Nhu cầu | Cơ chế cân nhắc | Vì sao |
|---|---|---|
| Gắn file cấu hình/code từ host | `volumes` bind mount read-only | Đó là file/directory, không phải device request. |
| Gắn thiết bị character/block cụ thể từ Linux host | `devices` | Runtime cần xử lý device node/cgroup permissions. |
| Yêu cầu GPU theo cơ chế NVIDIA/container toolkit | `deploy.resources.reservations.devices` hoặc `gpus` khi hỗ trợ | Runtime xử lý GPU device request và driver. |
| Điều khiển giới hạn CPU/RAM | `cpus`, `mem_limit` hoặc resource limits được backend hỗ trợ | Không thay GPU memory allocation, không cấp device. |
| Quyền đọc socket/network | Network, user/group, auth, policy | Không được mặc định giải quyết bằng `privileged`. |

Một bind mount `/dev` toàn bộ hoặc `privileged: true` có thể mở quá nhiều quyền. **Không dùng “thử privileged xem có chạy không” rồi để nguyên trong template**: đó là cách biến lỗi thiếu quyền cụ thể thành khả năng truy cập host rộng.

## 4. GPU trên Compose: hai kiểu khai báo cần phân biệt

### 4.1. Dùng deploy.resources.reservations.devices

Một cách phổ biến để yêu cầu một GPU NVIDIA:

```yaml
services:
  gpu_worker:
    image: nvidia/cuda:12.4.1-base-ubuntu22.04
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

Ý nghĩa:

- `driver: nvidia` yêu cầu driver/runtime NVIDIA tương ứng, **không dùng cho GPU AMD/Intel một cách máy móc**.
- `count: 1` yêu cầu một GPU phù hợp từ backend hỗ trợ.
- `capabilities: [gpu]` xác định loại capability cần thiết; đối với yêu cầu device qua Deploy Specification, trường này quan trọng và phải có theo cú pháp hỗ trợ.
- `device_ids` có thể được dùng khi cần chọn thiết bị cụ thể, dựa vào ID do driver/runtime nhận diện.
- **Không đặt `count` và `device_ids` cùng một device request**; hai cách chọn số lượng và chọn ID cụ thể không được dùng đồng thời.

**Không nhầm khái niệm reservation với bảo đảm phân bổ độc quyền GPU memory hoặc hiệu năng.** Một số runtime có thể cho các container dùng chung cùng GPU; VRAM, compute scheduling, MIG và khả năng isolation tùy phần cứng/driver/nền tảng. Docker Compose trên một Engine **không trở thành cluster GPU scheduler** chỉ vì có trường `deploy`.

### 4.2. Chọn một device ID thay vì count

Ví dụ ý tưởng:

```yaml
services:
  gpu_worker:
    image: nvidia/cuda:12.4.1-base-ubuntu22.04
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              device_ids: ["GPU-REPLACE-WITH-REAL-ID"]
              capabilities: [gpu]
```

Chuỗi `GPU-REPLACE-WITH-REAL-ID` là **placeholder**, không phải GPU ID hợp lệ. Một host có nhiều GPU có thể có UUID/ID cụ thể; hãy xác định bằng công cụ vendor, chính sách host và runtime. Không tự đoán ID từ ví dụ hoặc dựa hoàn toàn vào index `0` nếu topology có thể đổi.

### 4.3. Trường gpus trên Compose CLI hỗ trợ

Một số phiên bản Docker Compose V2 hiện đại hỗ trợ cú pháp ngắn:

```yaml
services:
  gpu_worker:
    image: nvidia/cuda:12.4.1-base-ubuntu22.04
    gpus: all
```

Trường `gpus` là một cách yêu cầu GPU devices khi CLI/backend hỗ trợ, **không phải dòng thay thế có hiệu lực trên mọi Docker Engine**. Kiểm tra `docker compose version` và `docker compose config --quiet`, sau đó chạy thử để xác nhận device request thật. **Không ghép `gpus: all` và `deploy.resources.reservations.devices` để yêu cầu mâu thuẫn hoặc dư thừa trên cùng service**; chọn một cách thể hiện rõ mục tiêu.

Nếu môi trường chỉ hỗ trợ Deploy device reservations, dùng cấu hình `deploy.resources.reservations.devices` đã được kiểm tra thay vì ép CLI nâng cấp hoặc xóa capability validation một cách mù quáng.

### 4.4. Container runtime phải có GPU thật

Không có Compose syntax nào thay được các điều kiện:

1. GPU vật lý/ảo hóa đã được host nhận diện.
2. Host driver phiên bản tương thích với phần cứng và CUDA/application.
3. Runtime/container toolkit nhận được driver/device, ví dụ NVIDIA Container Toolkit trên Linux phù hợp.
4. Docker Engine/Compose CLI đủ khả năng gửi device request đến runtime.
5. Container image có binary/library và architecture phù hợp.
6. Permission và security policy cho phép process sử dụng device.
7. Thao tác thực tế như `nvidia-smi`/framework CUDA thành công **bên trong container**.

**`nvidia-smi` thành công trên host chưa chứng minh thành công trong container.** Nó chỉ xác nhận một lớp của đường đi. Tương tự, `docker compose config` pass không chứng minh kernel đã gắn GPU cho container.

## 5. NVIDIA, AMD, Intel và các kiểu tăng tốc không hoán đổi cho nhau

Các lớp công nghệ thường gặp:

| Nền tảng GPU | Cơ chế thường gặp | Lưu ý |
|---|---|---|
| NVIDIA trên Linux | Host driver + NVIDIA Container Toolkit/runtime + GPU request | `nvidia-smi` và CUDA test hữu ích, nhưng kiểm tra cả CUDA/driver compatibility. |
| NVIDIA trên Windows WSL2 | Driver Windows hỗ trợ GPU trong WSL2, backend WSL2 và đường container runtime tương thích | Không suy từ Windows Device Manager ra rằng Linux container đã thấy GPU. |
| AMD trên Linux | ROCm hoặc stack driver/vendor tương ứng, thường liên quan `/dev/kfd` và `/dev/dri` | Không dùng `driver: nvidia`, kiểm tra device permissions, ROCm version và hardware support. |
| Intel iGPU/dGPU trên Linux | DRM render node, driver compute/media tương ứng, ví dụ `/dev/dri/renderD*` | Cấp đúng node và group/permission; kiểm tra runtime/framework muốn dùng. |
| Apple GPU trên macOS | Metal và cơ chế của host/macOS | Không mặc định Metal GPU được map như CUDA device vào Docker Desktop Linux container. |
| Cloud GPU/accelerator | VM instance type + vendor driver/runtime + policy nhà cung cấp | GPU có thể được gắn theo loại VM/partition; phải kiểm tra thực tế. |

Không có “một YAML cho mọi GPU”. Một stack có thể có **service CPU mặc định**, còn service GPU được đặt sau profile/override riêng từng vendor và **không start nếu host không phù hợp**. Nếu ứng dụng cần thực sự fallback CPU, code/job scheduler phải hỗ trợ đường CPU; profile không tự thay đổi thuật toán thành CPU.

### Caution với `/dev/dri`

Ví dụ thiết bị render node Linux:

```yaml
services:
  media_worker:
    image: some-reviewed-linux-image
    devices:
      - "/dev/dri/renderD128:/dev/dri/renderD128:rwm"
```

Đây chỉ là **sơ đồ thiết bị**, không phải bài lab chạy với image thật. Device node có thể không tồn tại, thay chỉ số sau reboot hoặc bị cgroup/user permission chặn. Dùng công cụ driver/vendor để tìm đúng node và quyền group cần thiết; không gắn cả `/dev` hoặc cấp `privileged` khi chỉ cần một render node.

## 6. Lab: CPU baseline và hai kiểm tra hardware có điều kiện

Ta tạo một project gồm:

- **`cache`**: Redis có AOF, named volume và healthcheck.
- **`web`**: Python HTTP API sử dụng Redis, có `/health`, `/runtime`, `/counter`.
- **`smoke`**: test HTTP/Redis một lần qua profile `test`.
- **`gpu_probe`**: tool NVIDIA CUDA chỉ chạy khi bật profile `gpu` **và** ghép override yêu cầu GPU.
- **`serial_probe`**: Alpine chỉ kiểm tra device node tồn tại; chạy khi bật profile `serial` **và** ghép override Linux device mapping.

Mặc định, chỉ `web` và `cache` start. **Không có yêu cầu GPU, USB hoặc quyền đặc biệt trong đường baseline**.

### 6.1. Cây thư mục

```text
platform-device-lab/
├── compose.yaml
├── env/
│   └── local.env
├── app/
│   └── server.py
└── overlays/
    ├── gpu.yaml
    └── linux-serial.yaml
```

Tất cả lệnh trong lab giả định terminal ở **thư mục gốc `platform-device-lab`**. Các file trong `overlays` là tùy chọn, không thêm vào lệnh baseline.

### 6.2. env/local.env

```dotenv
WEB_PORT=8093
APP_REV=cpu-baseline
PLATFORM_NOTE=development
```

File này chỉ có giá trị không nhạy cảm cho **Compose CLI nội suy**. `--env-file ./env/local.env` là một đối số CLI, khác `env_file` nằm dưới service. Không thêm driver token, registry password hoặc secret vào file demo.

Nếu cổng 8093 bị chiếm, đổi `WEB_PORT` trên host lab trước khi start và dùng cổng tương ứng khi `curl`. Đảm bảo shell không còn biến cùng tên `WEB_PORT` được export từ bài khác, vì shell có thể ưu tiên hơn file đầu vào.

### 6.3. app/server.py

```python
import json
import os
import platform
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
APP_REV = os.environ.get("APP_REV", "cpu-baseline")


def redis_command(*args):
    data = f"*{len(args)}\r\n".encode("ascii")
    for item in args:
        raw = str(item).encode("utf-8")
        data += f"${len(raw)}\r\n".encode("ascii") + raw + b"\r\n"

    with socket.create_connection(
        (REDIS_HOST, REDIS_PORT), timeout=2
    ) as conn:
        conn.settimeout(2)
        conn.sendall(data)
        with conn.makefile("rb") as stream:
            line = stream.readline().strip()

    if line.startswith(b"+"):
        return line[1:].decode("utf-8")
    if line.startswith(b":"):
        return int(line[1:])
    raise RuntimeError("Redis did not return a supported response")


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/health":
            try:
                ok = redis_command("PING") == "PONG"
            except (OSError, RuntimeError):
                ok = False
            self.reply(200 if ok else 503, {"ready": ok})
            return

        if path == "/runtime":
            self.reply(
                200,
                {
                    "app_rev": APP_REV,
                    "container_os": platform.system(),
                    "container_arch": platform.machine(),
                    "python_version": platform.python_version(),
                    "has_dev_dri": os.path.exists("/dev/dri"),
                    "has_nvidia0": os.path.exists("/dev/nvidia0"),
                },
            )
            return

        if path == "/counter":
            try:
                value = redis_command("INCR", "lab:counter")
                self.reply(200, {"counter": value})
            except (OSError, RuntimeError):
                self.reply(503, {"error": "redis_unavailable"})
            return

        self.reply(404, {"error": "not_found"})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[web] signal={signum}, stopping", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print("[web] CPU baseline is listening", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

Giải thích:

- `/health` xác nhận Redis PING qua Docker DNS `cache`. Không publish Redis ra host.
- `/runtime` **chỉ phản ánh OS/architecture nhìn từ container**, không có nghĩa máy chủ desktop chạy OS đó, cũng **không chứng minh GPU hoạt động**. Hai boolean `has_dev_dri`/`has_nvidia0` chỉ là phép kiểm tra sự tồn tại của path.
- `/counter` ghi giá trị vào Redis; đây là dữ liệu runtime trong named volume, không liên quan tới kết quả GPU/serial.
- API là ví dụ tối giản không có TLS/auth; host port chỉ bind `127.0.0.1`. Không phát hành endpoint `/runtime` công khai trên hệ thống thật vì nó có thể làm lộ metadata runtime.

### 6.4. compose.yaml — baseline không cần hardware

```yaml
name: platform-device-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend_net

  web:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "server.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
      APP_REV: ${APP_REV:-cpu-baseline}
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${WEB_PORT:-8093}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - web_net
      - backend_net

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        with urllib.request.urlopen(
            "http://web:8000/health", timeout=3
        ) as response:
            assert response.status == 200
            assert json.load(response)["ready"] is True
        with urllib.request.urlopen(
            "http://web:8000/runtime", timeout=3
        ) as response:
            data = json.load(response)
            assert "container_arch" in data
        print("CPU_SMOKE_PASS", data["container_os"], data["container_arch"])
    depends_on:
      web:
        condition: service_healthy
    networks:
      - web_net

  gpu_probe:
    image: nvidia/cuda:12.4.1-base-ubuntu22.04
    profiles: ["gpu"]
    environment:
      NVIDIA_DRIVER_CAPABILITIES: "compute,utility"
    command: ["sh", "-ec", "command -v nvidia-smi >/dev/null && nvidia-smi -L"]
    network_mode: "none"

  serial_probe:
    image: alpine:3.20
    profiles: ["serial"]
    command:
      - sh
      - -ec
      - "test -c /dev/labserial && ls -l /dev/labserial && echo SERIAL_NODE_VISIBLE"
    network_mode: "none"

volumes:
  redis_data:

networks:
  web_net:
  backend_net:
    internal: true
```

**Không có `devices`, `gpus` hoặc `privileged` trong service mặc định.** GPU và serial chỉ là hai **service tùy chọn**. Chúng có `network_mode: "none"` vì phép chẩn đoán này không cần truy cập network trong lúc chạy; Docker vẫn cần pull image từ registry **trước khi** container chạy. Không cần mount Docker socket vào hai probe.

`gpu_probe` **chưa có GPU request ở file base**. Để kiểm thử thật, phải ghép `overlays/gpu.yaml`; bật profile một mình không tự làm xuất hiện GPU.

### 6.5. overlays/gpu.yaml — yêu cầu GPU có điều kiện

```yaml
services:
  gpu_probe:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

Đây là override chỉ dành cho **Docker Engine có GPU NVIDIA và runtime được hỗ trợ**. Không thêm vào `docker compose up -d` mặc định của laptop không có GPU. Vì `gpu_probe` thuộc profile `gpu`, việc ghép override nhưng chưa bật profile vẫn giữ probe ngoài luồng start mặc định.

Ví dụ yêu cầu **một** GPU; nó không tự chứng minh rằng một GPU được dành riêng chỉ cho job này hoặc còn đủ VRAM. Trên máy nhiều GPU cần isolation chắc chắn, nghiên cứu cụ thể khả năng MIG, driver, hardware scheduling và chính sách runtime.

### 6.6. overlays/linux-serial.yaml — device node tùy chọn

```yaml
services:
  serial_probe:
    devices:
      - "${SERIAL_DEVICE_PATH:?SERIAL_DEVICE_PATH_is_required}:/dev/labserial:rwm"
```

Lệnh này yêu cầu **device path có thật trên Linux Docker Engine host**. `SERIAL_DEVICE_PATH` phải được truyền từ environment của Compose CLI; nó không lấy từ `environment` của container.

Chẳng hạn trên **Linux host có `/dev/ttyUSB0`**:

```bash
SERIAL_DEVICE_PATH=/dev/ttyUSB0 docker compose \
  --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/linux-serial.yaml \
  --profile serial config --quiet
```

Lệnh `config --quiet` chỉ kiểm tra model và interpolation; **không kiểm tra device node đang tồn tại**. Chỉ khi kiểm tra đúng host và được phép sử dụng thiết bị, mới chạy probe ở phần sau. Trên PowerShell cú pháp đặt biến môi trường khác Bash.

**Lưu ý bảo mật:** `rwm` cấp quyền rộng ở device cgroup, không phải một bảo đảm thiết bị chỉ được đọc. Lab chỉ chạy `test -c` và `ls -l`, không đọc/ghi nội dung thiết bị; production nên xác định quyền tối thiểu và ranh giới thiết bị theo yêu cầu ứng dụng.

## 7. Thực hành A — CPU baseline (không cần GPU/USB)

Tại root `platform-device-lab`, trên Docker Engine đang chạy Linux containers:

```bash
docker compose version
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'

docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  config --quiet
```

Nếu daemon báo Windows containers mode, **dừng phần lab Linux** và chuyển về backend Linux containers được hỗ trợ hoặc dùng một host Linux phù hợp. Không tự thay Linux image bằng Windows image rồi kỳ vọng các command Python/Redis ở trên giữ nguyên.

Khởi chạy core:

```bash
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  up -d

docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  ps --all
```

Kết quả dự kiến: chỉ `cache` và `web` đang chạy; `smoke`, `gpu_probe` và `serial_probe` không được start mặc định. Redis có thể cần vài giây để healthy.

Kiểm tra từ Docker host:

```bash
curl -i http://127.0.0.1:8093/health
curl -i http://127.0.0.1:8093/runtime
curl -i http://127.0.0.1:8093/counter
```

Ví dụ `/runtime` trên Linux container có thể trông như sau:

```json
{
  "app_rev": "cpu-baseline",
  "container_os": "Linux",
  "container_arch": "x86_64",
  "python_version": "3.12.x",
  "has_dev_dri": false,
  "has_nvidia0": false
}
```

Đây là **output minh họa**, không phải giá trị cam kết: trên Apple Silicon Linux VM, `container_arch` có thể là `aarch64`; trên image khác, path/driver và version có thể đổi. Với web **không yêu cầu GPU**, hai cờ `has_dev_dri=false` và `has_nvidia0=false` không phải lỗi.

### 7.1. Test từ container thay vì host port

```bash
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  --profile test run --rm smoke
```

Kết quả mong đợi chứa `CPU_SMOKE_PASS Linux ...` khi healthcheck và API hoạt động. `smoke` kết nối theo tên `web:8000` trong `web_net`; không cần biết host port 8093.

Đây là **đường kiểm thử bắt buộc** cho mọi runner hỗ trợ Linux containers. Nó không tự đánh giá GPU. Nếu một CI runner không có GPU, CPU baseline vẫn phải chạy; GPU test nên có trạng thái **skip có lý do** thay vì cố bật một service không có thiết bị.

### 7.2. Dữ liệu Redis tách khỏi khả năng GPU

Gọi `/counter` vài lần, rồi kiểm tra key từ Redis:

```bash
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  exec cache redis-cli GET lab:counter
```

Named volume `redis_data` giữ dữ liệu qua recreate/down thông thường. Thay việc bật một profile GPU/serial không phải lý do dùng `docker compose down --volumes`. Hardware compatibility và data recovery là **hai nhóm rủi ro độc lập**.

## 8. Thực hành B — GPU probe có điều kiện

**Chỉ làm trên Docker Engine thực sự có GPU NVIDIA khả dụng**. Không cần thực hiện phần này trên Mac, CPU-only runner hoặc máy không được cấp quyền hardware.

### 8.1. Preflight GPU trên đúng host

Kiểm tra thực tế, theo thứ tự:

1. Xác nhận `docker context show` trỏ đúng Docker Engine có GPU.
2. Kiểm tra host/VM nhận GPU và driver bằng công cụ vendor như `nvidia-smi` **trên môi trường thực sự chứa GPU**.
3. Kiểm tra NVIDIA Container Toolkit/runtime phù hợp đã được cấu hình với Docker Engine.
4. Kiểm tra kiến trúc image tag `nvidia/cuda:12.4.1-base-ubuntu22.04` phù hợp và registry có image. Tag này là **ví dụ phiên bản**, không bảo đảm luôn có hoặc tương thích mọi driver vào thời điểm bạn thực hành.
5. Kiểm tra `docker compose version` và `docker compose config --quiet` với override GPU.
6. Chạy GPU probe và đọc **kết quả trong container**, không chỉ từ host.

Nếu driver cần cài đặt hoặc host cần reboot, đó là **thao tác quản trị hạ tầng riêng** có phê duyệt/rollback, không phải một bước cần làm tự phát trong lab. Hướng dẫn này không yêu cầu sửa driver/daemon settings hoặc vô hiệu hóa bảo mật trên máy chia sẻ.

### 8.2. Kiểm tra YAML và chạy một lần

```bash
docker compose --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/gpu.yaml \
  --profile gpu config --quiet

docker compose --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/gpu.yaml \
  --profile gpu run --rm gpu_probe
```

Với host/runtime NVIDIA được hỗ trợ, container sẽ gọi `nvidia-smi -L` và liệt kê GPU hoặc MIG devices tùy hệ thống. Đây là **phép smoke test hardware đơn giản**, không kiểm tra tính đúng đắn của mô hình ML, thông lượng CUDA hay khả năng cấp phát VRAM lớn.

Nếu lệnh lỗi:

- `could not select device driver ... with capabilities: [[gpu]]`: daemon/runtime không có driver xử lý GPU request; không phải thiếu `ports`.
- `nvidia-smi: not found`: binary/driver utility chưa được inject hoặc image/runtime không có tiện ích; kiểm tra `NVIDIA_DRIVER_CAPABILITIES`, image và toolkit.
- `Failed to initialize NVML`: driver/runtime/permission hoặc GPU visibility không phù hợp.
- `no matching manifest`: image tag/architecture không có biến thể phù hợp.
- `CUDA driver version is insufficient` hay lỗi framework: cần đánh giá tương thích driver với CUDA/container image.

**Không chữa các lỗi đó bằng `privileged: true` hoặc mount toàn bộ `/dev`**. Điều tra từng lớp: host driver → toolkit/runtime → Compose device request → image architecture → user permission → framework.

### 8.3. Kiểm chứng GPU request của container thực sự chạy

Với **service GPU tồn tại đủ lâu** (khác `run --rm` đã thoát), có thể lấy container ID bằng Compose và kiểm tra `HostConfig.DeviceRequests`:

```bash
# Ví dụ chỉ dành cho một service GPU đang RUNNING,
# không dùng sau khi gpu_probe chạy --rm đã bị xóa.
CID="$(docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml -f overlays/gpu.yaml \
  --profile gpu ps -q gpu_probe)"

if [ -n "$CID" ]; then
  docker inspect --format '{{json .HostConfig.DeviceRequests}}' "$CID"
fi
```

Khi probe dùng `run --rm` kết thúc, không còn container để inspect — đây là kết quả bình thường. **DeviceRequests có trong inspect là một bằng chứng cấu hình runtime**, nhưng phép thử thực tế trong container vẫn quan trọng để xác nhận GPU hoạt động.

Không coi `docker stats` CPU/memory là phép đo GPU usage hoặc VRAM. Với workload thật, dùng công cụ vendor/driver monitoring và metric exporter được tổ chức chấp thuận.

### 8.4. Khi GPU không hỗ trợ

Đường baseline vẫn chạy mà không bật `gpu`. Một bản báo cáo phù hợp:

```text
CPU_SMOKE=PASS
GPU_PROBE=SKIPPED_UNSUPPORTED
REASON=No supported NVIDIA GPU/runtime on this Docker Engine
```

**Không ghi GPU_PASS** chỉ vì `config --quiet` trả thành công. Trong một sản phẩm **bắt buộc GPU**, thiếu hardware phải là **FAILED/BLOCKED** trước release, không phải silently fallback CPU khiến latency/SLA bị phá vỡ. Quy tắc PASS/SKIP/FAIL phải được thống nhất theo yêu cầu ứng dụng.

## 9. Thực hành C — serial device Linux có điều kiện

Device serial có thể là cổng cảm biến, thiết bị công nghiệp, USB-to-UART hoặc adapter test. Vì chúng có thể điều khiển phần cứng vật lý, **lab chỉ kiểm tra device node tồn tại**, không đọc/ghi hay phát lệnh trên thiết bị.

### 9.1. Kiểm tra phía host

Trên Linux Docker Engine host được ủy quyền:

```bash
ls -l /dev/ttyUSB0
```

Nếu không có device này, không tạo file rỗng để giả lập và không cố chạy `serial_probe`. Bạn có thể chọn device khác **đã được người quản trị xác nhận** và truyền qua `SERIAL_DEVICE_PATH`.

Tìm hiểu thêm:

- Device có được driver host tạo ra không?
- Đường dẫn có ổn định qua lần cắm lại/reboot không? Có symlink `/dev/serial/by-id` phù hợp không?
- User/container process cần group như `dialout` hoặc permission khác không?
- Driver/udev/USB passthrough của host/VM đã được cấu hình chưa?
- Có ứng dụng khác đang sử dụng device hay gửi lệnh tới phần cứng không?

**Đừng chmod 666 mọi device hoặc cấp privileged trên host chia sẻ** chỉ để giải quyết lỗi permission. Nếu service cần đọc/ghi thật, thiết kế group membership/ACL/udev và giới hạn device cụ thể.

### 9.2. Chạy probe không đọc/ghi dữ liệu thiết bị

Trên **Bash Linux host** có `/dev/ttyUSB0`:

```bash
SERIAL_DEVICE_PATH=/dev/ttyUSB0 docker compose \
  --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/linux-serial.yaml \
  --profile serial config --quiet

SERIAL_DEVICE_PATH=/dev/ttyUSB0 docker compose \
  --env-file ./env/local.env \
  -p device-lab \
  -f compose.yaml -f overlays/linux-serial.yaml \
  --profile serial run --rm serial_probe
```

Nếu mapping hợp lệ và device node hiện diện, probe in `SERIAL_NODE_VISIBLE`. Đây chỉ chứng minh container nhìn thấy một **character device node**, **không chứng minh device thực tế hoạt động hoặc process có thể giao tiếp đúng protocol**.

Device path `/dev/ttyUSB0` có thể thay đổi hoặc không tồn tại trên Docker Desktop WSL2/macOS. Đừng dùng đường dẫn Windows `COM3` như thể nó là `/dev/ttyUSB0`; Windows serial ports và Linux character devices thuộc các hệ điều hành khác nhau. Trên Windows/WSL2, nếu có một cơ chế passthrough được hỗ trợ, phải kiểm tra device bên trong backend Linux **sau khi cấu hình host**, không chỉ trong Device Manager.

### 9.3. Lỗi serial thường gặp

| Triệu chứng | Ý nghĩa có thể | Hướng xử lý |
|---|---|---|
| `SERIAL_DEVICE_PATH_is_required` | Thiếu biến nội suy của CLI. | Truyền đúng path đã được phép; không đặt trong service `environment` rồi kỳ vọng CLI đọc lại. |
| `no such file or directory` cho `/dev/ttyUSB0` | Device node không tồn tại trên daemon host. | Xác định Docker context, driver và passthrough. |
| `permission denied` | Cgroup, UNIX ownership/group, rootless/user namespace hoặc security policy. | Kiểm tra quyền cụ thể; không bật privileged mù quáng. |
| `SERIAL_NODE_VISIBLE` nhưng app không giao tiếp được | Probe chỉ kiểm tra node, không kiểm tra baud/protocol/driver/hardware state. | Dùng test ứng dụng không phá thiết bị và theo runbook vendor. |
| Mapping trên laptop remote không hoạt động | Device nằm trên laptop, Engine ở host khác. | Chuyển workload tới host có thiết bị hoặc triển khai remote gateway phù hợp. |
| Device thay ID sau cắm lại | Enumeration của kernel/udev thay đổi. | Dùng tên/ID ổn định được host hỗ trợ và kiểm tra trước mỗi lần deploy. |

## 10. Thiết kế portability bằng profile và override, không bằng quyền rộng

Một Compose file lớn có thể chứa mọi thứ, nhưng **không nên mặc định bật mọi khả năng hardware**. Cách chia:

```text
compose.yaml                   # Web + cache + healthcheck + volume; CPU baseline
overlays/gpu.yaml              # Chỉ GPU request của gpu_probe
overlays/linux-serial.yaml     # Chỉ Linux device mapping của serial_probe
env/local.env                  # Giá trị không bí mật cho CLI
```

Dùng profile để chọn **service nào cần chạy** và override để mô tả **cấu hình hardware cần bổ sung**. Profile **không phải firewall**, không kiểm tra GPU và không tạo driver. File override **không tự được áp dụng** nếu quên cờ `-f`.

| Mục tiêu | Cách dùng | Điều không được suy ra |
|---|---|---|
| Chạy ứng dụng cơ bản | `-f compose.yaml up -d` | Host có GPU. |
| Chạy CPU smoke | `--profile test run --rm smoke` | Đã kiểm thử mọi backend GPU. |
| Chạy GPU probe NVIDIA | `-f compose.yaml -f overlays/gpu.yaml --profile gpu run --rm gpu_probe` | GPU được dành riêng/đã kiểm thử framework sản xuất. |
| Chạy Linux serial probe | `SERIAL_DEVICE_PATH=... -f ...linux-serial.yaml --profile serial run --rm serial_probe` | Device protocol có thể điều khiển an toàn. |
| Chạy trên CI CPU-only | Chỉ baseline/test không có GPU/serial | GPU job đã PASS. |
| Chạy trên hardware runner | Dùng override đúng vendor/host, xác minh runtime | Mọi OS/hypervisor khác đều hỗ trợ tương tự. |

**Không làm core service phụ thuộc vào service chỉ xuất hiện khi profile tùy chọn bật**. Trong lab, `web` không phụ thuộc `gpu_probe` hay `serial_probe`. Nếu một sản phẩm cần GPU bắt buộc, hãy thiết kế bước hardware admission/health check riêng, báo lỗi rõ khi thiếu thay vì khiến core app ở trạng thái khó hiểu.

## 11. Những tính năng khác cũng có tính phụ thuộc nền tảng

GPU/USB là trường hợp dễ thấy, nhưng còn nhiều điểm khác:

| Compose/runtime feature | Điều cần chú ý |
|---|---|
| `devices`, `device_cgroup_rules` | Phụ thuộc device nodes, cgroups và permission của Linux runtime; không áp một đường dẫn `/dev` cho Windows containers. |
| `cap_add`, `cap_drop`, `privileged` | Chủ yếu gắn với Linux capabilities/security model; cách hỗ trợ tùy Engine/OS. Không dùng privileged để chữa lỗi chung. |
| `user`, `group_add`, `userns_mode` | UID/GID, rootless, file sharing, remap và group device khác nhau giữa host/VM. |
| `sysctls` và cgroup parameters | Chỉ một số sysctl được namespaced/cho phép; rootless/VM/security policy có thể chặn. |
| `shm_size`, `ulimits`, `pids_limit` | Có thể khác hiệu lực theo kernel, VM memory, cgroup và OS/container mode. |
| `network_mode: host` | Semantics và mức hỗ trợ khác nhau trên Linux native so với Docker Desktop/Windows; ảnh hưởng cách publish port và cô lập. |
| Bind mount source code | Case sensitivity, permissions, symlink/file watching và hiệu năng khác nhau giữa Linux native, macOS shared filesystem và WSL2. |
| Named volumes | Docker Engine quản lý vòng đời; vị trí lưu thực tế khác giữa host Linux và VM Docker Desktop. |
| File-backed `configs`/`secrets` | Trên local Compose có đặc tính mount/permission khác Swarm/Kubernetes; source file vẫn cần bảo vệ trên host. |
| `platform: linux/amd64` | Chọn image architecture; emulation có thể chậm, không tạo driver/hardware mới. |
| `deploy.resources` | Một số fields được Compose local hỗ trợ, một số semantics cần scheduler/backend khác. Không khẳng định “tất cả bị bỏ qua” hoặc “tất cả hoạt động”. |
| `init`/signals, PID 1 | Tín hiệu, init process và grace shutdown phụ thuộc process/runtime; quan sát thật thay vì chỉ nhìn YAML. |

### Bind mount và file watching

Một ứng dụng hot reload trên Linux native có thể thấy event khác với khi source nằm trên filesystem Windows được share vào WSL2 hoặc thư mục macOS qua Docker Desktop. Đừng kết luận container image bị lỗi chỉ vì code watcher không thấy event; kiểm tra **vị trí source, backend file sharing, permissions, case sensitivity và watcher mode**.

Đối với CI và release, đóng gói code vào image và dùng named volumes khi phù hợp có thể giảm khác biệt đường dẫn từ laptop. Nhưng nếu cần mount hardware device, **image bất biến vẫn không giải quyết thiếu driver**.

## 12. Bảo mật và kiểm soát phạm vi thiết bị

Quyền truy cập `/dev/nvidia*`, `/dev/dri`, `/dev/video*`, `/dev/kvm`, `/dev/ttyUSB*` hoặc thiết bị khác không phải chỉ là “cho ứng dụng chạy nhanh hơn”. Một số device có thể truy cập dữ liệu từ cảm biến/camera/microphone, tương tác hạ tầng hoặc điều khiển phần cứng.

**Nguyên tắc least privilege:**

1. Chỉ map **device cụ thể** mà ứng dụng có quyền sử dụng.
2. Tránh `privileged: true`, `pid: host`, `network_mode: host` và mount Docker socket nếu không được đánh giá/phê duyệt.
3. Không mount cả thư mục `/dev` chỉ vì không tìm thấy một node.
4. Dùng `user`/group ACL phù hợp và cân nhắc security profile SELinux/AppArmor/seccomp theo host.
5. Tách worker xử lý dữ liệu nhạy cảm khỏi toolbox/diagnostics không cần thiết.
6. Không dùng rootless/VM limitation như lý do tự vô hiệu hóa audit hoặc firewall.
7. Không cấp secrets production cho GPU diagnostic container chỉ để chạy `nvidia-smi`.
8. Ghi lại ai có quyền dùng thiết bị, hardware host nào, mục đích nào và khoảng thời gian nào.
9. Với thiết bị công nghiệp, chỉ thực hiện test **không thay trạng thái thiết bị** khi chưa có quy trình an toàn vật lý.
10. Kiểm tra host device policy sau khi nâng driver, Docker Engine hoặc đổi runtime.

**Đặc biệt với Docker socket:** mount `/var/run/docker.sock:ro` cũng **không tự làm Docker API chỉ đọc**. Socket access có thể cho phép tạo container và truy cập host tài nguyên rộng; GPU/serial probe của lab không cần socket.

### Network không thay device permissions

Một service có `network_mode: "none"` vẫn có thể có quyền tương tác device đã được map. Ngược lại, một service bị cấm device vẫn có thể gọi API GPU của service khác qua network nếu hệ thống cung cấp endpoint như vậy. **Quyền phần cứng và quyền mạng là hai ranh giới độc lập.**

## 13. Quan sát runtime đúng lớp để chẩn đoán

```mermaid
flowchart TD
    A["Service hardware không chạy hoặc chạy sai"] --> B{"Đúng Docker context/daemon?"}
    B -->|"Không"| C["Chọn lại context/host phù hợp"]
    B -->|"Có"| D{"Engine OS/arch và image phù hợp?"}
    D -->|"Không"| E["Kiểm tra image manifest/platform"]
    D -->|"Có"| F{"Host/VM nhận GPU/device + driver?"}
    F -->|"Không"| G["Khắc phục hạ tầng theo runbook; không bật privileged"]
    F -->|"Có"| H{"Compose model có GPU request/devices?"}
    H -->|"Không"| I["Kiểm tra -f, --profile, biến path, CLI version"]
    H -->|"Có"| J{"Runtime cấp node/driver/permission?"}
    J -->|"Không"| K["Toolkits, cgroup, user/group, rootless/VM"]
    J -->|"Có"| L["Chạy smoke test vendor/app thật"]
    L --> M["Ghi PASS/FAIL/SKIP đúng khả năng"]
```

### Bộ lệnh đọc trạng thái thường hữu ích

```bash
docker context show
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  config --quiet
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  ps --all
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  logs --tail=80 web cache
```

Với service GPU, thay cặp file thành `-f compose.yaml -f overlays/gpu.yaml` và profile `gpu` khi kiểm tra model. Với serial, truyền đúng `SERIAL_DEVICE_PATH` của host và ghép override serial.

Các công cụ vendor bổ sung tùy platform có thể gồm `nvidia-smi`, utility ROCm/Intel, `ls -l /dev/...`, driver status và các chỉ số GPU memory/compute. **Không thay runtime test bằng việc nhìn một icon GPU trong Docker Desktop UI**.

### config PASS không chứng minh runtime PASS

Ví dụ `docker compose config --quiet` cho GPU có thể pass dù daemon hiện tại là **CPU-only**. Ngược lại, một container image chạy bằng CPU vẫn thành công dù chưa có GPU request. Chỉ khi GPU workload/probe thực sự chạy trong container mới có thể báo GPU smoke PASS; phải test tác vụ ứng dụng đúng framework để đánh giá sâu hơn.

### HostConfig và mức độ bằng chứng

| Bằng chứng | Chứng minh điều gì | Chưa chứng minh |
|---|---|---|
| `docker compose config` có `devices` hoặc GPU request | Compose đã parse và merge cấu hình mong muốn. | Kernel/driver/hardware hoạt động. |
| `HostConfig.Devices` hoặc `HostConfig.DeviceRequests` của container | Daemon nhận yêu cầu device mapping/request khi tạo container. | Mã ứng dụng sử dụng được và permission/framework đúng. |
| `ls -l /dev/labserial` trong container | Device node tồn tại và có metadata. | Giao tiếp vật lý/protocol thành công. |
| `nvidia-smi -L` trong container | Driver utility nhìn thấy GPU được expose. | ML inference/training đạt SLA, VRAM hoặc isolation đầy đủ. |
| CUDA/ROCm/Intel framework self-test | Framework có thể thực hiện phép toán cụ thể. | Mọi workload dưới tải và mọi card đều hoạt động. |
| `docker stats` | Tài nguyên CPU/memory/I/O của container tại thời điểm đo. | GPU utilization/VRAM hoặc tính đúng của hardware. |

## 14. CI/CD: test CPU rộng, test hardware có điều kiện và rõ kết quả

Một pipeline có thể chia thành:

- **Baseline job** trên Linux Engine CPU thông thường: parse Compose, start web+Redis, chạy smoke, kiểm tra network/volume, cleanup.
- **GPU hardware job** trên runner có driver/toolkit và GPU được quản lý: parse GPU override, chạy GPU probe rồi test framework/workload có GPU, lấy exit code thực.
- **Serial/hardware-in-the-loop job** chỉ trên runner được phép kết nối thiết bị vật lý: mapping đúng device, test không phá, audit.
- **Platform matrix** cho `linux/amd64`, `linux/arm64` và môi trường Desktop/Windows thích hợp: kiểm tra image/paths/permissions ở từng mục tiêu, **không giả vờ một CI runner đại diện tất cả**.

### Mẫu báo cáo gate

```text
linux_amd64_cpu_smoke=PASS
linux_arm64_cpu_smoke=PASS
nvidia_gpu_probe=SKIPPED_UNSUPPORTED
serial_linux_probe=SKIPPED_NO_DEVICE
release_policy=GPU_NOT_REQUIRED_FOR_THIS_VARIANT
```

Đây là **bản ghi minh họa**, không phải kết quả đã chạy. Nếu artifact bắt buộc dùng GPU, `GPU_NOT_REQUIRED...` phải đổi thành policy đúng và GPU test không được skip. **SKIP không phải PASS**.

### Ví dụ script CI baseline có cleanup

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID_is_required}"
PROJECT="device-ci-${CI_JOB_ID}"

compose() {
  docker compose \
    --env-file ./env/local.env \
    -p "$PROJECT" \
    -f compose.yaml \
    "$@"
}

cleanup() {
  result=$?
  compose --profile test ps --all || true
  compose --profile test logs --tail=100 --no-color web cache || true
  compose --profile test down || true
  exit "$result"
}
trap cleanup EXIT

compose config --quiet
compose up -d
compose --profile test run --rm smoke
echo "CPU_BASELINE_PASS"
```

Cần chuẩn hóa `CI_JOB_ID` thành chuỗi hợp lệ cho Compose project name, không ghép nguyên dữ liệu không tin cậy vào tên project. Script là **khung minh họa**: CI provider cần quy trình teardown nếu runner bị kill; log phải được lọc thông tin nhạy cảm.

**Cổng web `8093` trong base có thể xung đột khi nhiều job chạy cùng Engine**, dù project names khác nhau. Với pipeline thực tế, nên có **override CI bỏ host port ngay từ thiết kế base** hoặc cấp một port duy nhất cho mỗi job, hoặc chạy tests hoàn toàn trong Docker network. Trong lab, port baseline cố định nhằm thuận tiện cho developer; **không dùng đồng thời nhiều project với cùng host port**.

### Đường GPU riêng không chạy trên CPU-only runner

Một GPU job phải được scheduler CI gắn vào **runner có hardware** và được cấp quyền. Có thể dùng cùng cấu hình `-f compose.yaml -f overlays/gpu.yaml --profile gpu run --rm gpu_probe`, nhưng cần chạy **GPU framework integration test thật** nếu sản phẩm phụ thuộc GPU. Nếu host không có GPU, báo **BLOCKED/FAILED** theo policy thay vì “thử thêm privileged”.

Không đưa registry token, model private weights hoặc dataset nhạy cảm vào container GPU diagnostic chỉ để kiểm tra device. Secrets của workload phải được cấp theo scope riêng và không xuất hiện trong output `docker compose config` công khai.

## 15. Các vấn đề khi đổi hệ điều hành hoặc kiến trúc

### 15.1. Từ Linux x86-64 sang Apple Silicon

Những điểm phải kiểm tra:

1. Image có `linux/arm64` không? Nếu không, emulation có đủ tương thích/hiệu năng không?
2. Python native extensions, `pip` wheels, binary CLI bên trong image có hỗ trợ arm64 không?
3. Bind mount source đi qua Docker Desktop file sharing như thế nào? Có symlink/case/watch issues?
4. GPU workload có phải CUDA/NVIDIA-specific không? Apple GPU/Metal không đồng nghĩa CUDA GPU trong Linux VM.
5. Host USB/serial có passthrough đến Docker Engine VM không? Không tự assume.
6. Tài nguyên VM (RAM/CPU/disk) có đủ cho container và image conversion không?

**Không dùng `platform: linux/amd64` để giải quyết thiếu NVIDIA runtime trên Mac**. Nó chỉ ảnh hưởng kiến trúc image/container, không biến Mac GPU thành card NVIDIA.

### 15.2. Từ Windows Desktop sang CI Linux

Các khác biệt phổ biến:

- Windows paths/drive letters, WSL2 file share và Linux host paths.
- Permissions/UID/GID của bind mount và secret file.
- Line endings CRLF/LF trong script `#!/bin/sh` hoặc `#!/usr/bin/env bash`.
- Case sensitivity của file names.
- Linux `/dev` nodes chỉ có khi backend Linux thấy device.
- Phiên bản Compose CLI và Docker Engine có thể khác, làm `gpus` hoặc `deploy` được hỗ trợ khác.
- Docker Desktop VM resources khác bare-metal Linux runner.

Để giảm lỗi, CI nên build/test image có kiến trúc mục tiêu, tránh phụ thuộc host filesystem cho code runtime, kiểm tra thực tế trên Linux runner và chuẩn hóa biến môi trường.

### 15.3. Remote context và device nằm ở sai máy

Khi developer chạy `docker context use remote-host`, thiết bị `/dev/ttyUSB0` trên **laptop** không tự trở thành `/dev/ttyUSB0` của **remote host**. Tương tự, một CUDA GPU trên laptop không giúp job chạy trên remote CPU-only Engine.

Giải pháp là chọn đúng host có device, dùng cơ chế remote device gateway/agent được thiết kế có auth/audit, hoặc chuyển workload về môi trường được hỗ trợ. **Không tự mở device qua Internet dưới dạng TCP không bảo vệ**.

## 16. Bảng lỗi tổng hợp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Bước xử lý phù hợp |
|---|---|---|
| `docker compose config` pass nhưng GPU probe lỗi | Cấu hình hợp lệ nhưng runtime không có NVIDIA driver/toolkit hoặc GPU. | Kiểm tra context, host driver, toolkit và container test. |
| `could not select device driver ... [[gpu]]` | Docker Engine không chọn được GPU driver cho request. | Provision toolkit/runtime đúng host; không bật privileged. |
| `nvidia-smi` host chạy được nhưng container không thấy | GPU chưa được expose vào runtime, driver injection, permissions hoặc image không phù hợp. | Inspect device requests, runtime, image và toolkit. |
| `no matching manifest` hoặc `exec format error` | Image architecture/OS không khớp hoặc binary sai kiến trúc. | Kiểm tra daemon OS/arch và image manifest; tránh emulation không cần thiết. |
| `gpus: all` bị báo unknown/unsupported | Compose CLI/backend chưa hỗ trợ trường đó. | Kiểm tra version; dùng kiểu GPU reservation được backend hỗ trợ và đã test. |
| Có GPU nhưng VRAM không đủ | GPU được expose nhưng không đủ tài nguyên hoặc đang chia sẻ. | Đo VRAM, concurrency, quota/partitioning; tối ưu workload. |
| `SERIAL_DEVICE_PATH_is_required` | Thiếu biến ở Compose CLI. | Truyền environment đúng path khi chạy `config` và `run`. |
| `/dev/ttyUSB0` không tồn tại | Host/VM/remote Engine không có node hoặc driver/USB passthrough. | Kiểm tra device trên daemon host và chính sách passthrough. |
| `permission denied` với serial/GPU device | UNIX groups, cgroup, rootless, userns hoặc LSM policy. | Xác định quyền cụ thể, không chmod/cấp privileged rộng. |
| `SERIAL_NODE_VISIBLE` nhưng đọc sensor lỗi | Probe mới xác nhận node, protocol/baud/driver/app còn sai. | Test ứng dụng/vendor an toàn trong môi trường được phép. |
| `/runtime` ghi Linux trên macOS | Container nằm trong Linux VM. | Phân biệt OS của Engine/container và host desktop. |
| Docker Desktop WSL2 không thấy cổng COM Windows | COM port không tự là Linux device node. | Kiểm tra giải pháp passthrough được backend hỗ trợ. |
| GPU service chạy trên laptop nhưng CI không | CI runner CPU-only hoặc driver/runtime khác. | Tách GPU job trên hardware runner; ghi SKIP/FAIL đúng. |
| `platform: linux/amd64` làm ứng dụng chậm | Chạy emulation trên arm64 hoặc phụ thuộc native khác. | Ưu tiên multi-arch image và benchmark trên kiến trúc thật. |
| `docker stats` không thấy GPU usage | Stats không phải GPU telemetry đầy đủ. | Dùng vendor tools/exporters và workload metric. |
| Redis data “mất” khi đổi project | Named volume được scope theo project, hoặc volume bị xóa. | Kiểm tra project/volume, backup dữ liệu; không dùng `down --volumes` mù quáng. |
| Docker socket mount khiến tool có quyền host rộng | Daemon API cho phép thao tác mạnh ngoài phạm vi device. | Loại socket/privileged, dùng công cụ least privilege. |
| CI song song xung đột port 8093 | Project name không namespace host port. | Chạy test qua network hoặc cấp port host khác. |

### Trình tự phân tích sự cố gợi ý

1. **Context:** Docker CLI đang nói với Engine nào, local hay remote?
2. **Backend:** Engine là Linux/Windows containers, architecture gì, rootless hay VM?
3. **Hardware:** Device thật có trên daemon host và có driver chưa?
4. **Image:** Có biến thể OS/architecture và framework phù hợp không?
5. **Compose model:** Đúng thứ tự `-f`, profile, environment và capability device request chưa?
6. **Runtime:** Container có được cấp device node/request và quyền đọc/ghi đúng chưa?
7. **Smoke:** Probe vendor/app có thực sự truy cập hardware thành công không?
8. **Metrics:** Tài nguyên thực, lỗi driver, peak VRAM, latency có đạt ngưỡng không?
9. **Security:** Có vô tình thêm privileged, Docker socket, full /dev hoặc secret không cần thiết không?
10. **Outcome:** Ghi PASS, FAIL, BLOCKED hoặc SKIPPED rõ lý do và điều kiện được hỗ trợ.

## 17. Checklist trước khi phát hành một Compose stack có hardware

| Hạng mục | Câu hỏi | Điều kiện đạt |
|---|---|---|
| Host/Engine | Đúng Docker context và Engine OS/arch? | Có kết quả từ daemon đích, không chỉ laptop. |
| Device inventory | GPU/serial/render node có thật? | Vendor tool và device path được kiểm tra trên host/VM. |
| Driver/runtime | Host driver/toolkit và Engine có hỗ trợ device request? | Smoke test container pass trên máy đích. |
| Image | Multiarch/OS, CUDA/ROCm/Intel version tương thích? | Image/digest đã test cho platform đích. |
| Compose syntax | `devices`/`gpus`/`deploy.resources.reservations.devices` đúng hỗ trợ? | `config --quiet` pass và runtime nhận request. |
| Lựa chọn GPU | Count, device_ids, capabilities hợp lệ? | Không đặt count và IDs xung đột; đúng device mục tiêu. |
| File/path | Linux `/dev` path, bind mount và permissions đúng? | Không dùng path của máy CLI nếu Engine remote. |
| Quyền | Có cấp privileged/full /dev/Docker socket không? | Mặc định không; chỉ device và quyền cần thiết. |
| Profiles | Service hardware có tự start trên CPU-only host? | Không; chỉ chọn trên môi trường hỗ trợ. |
| CPU fallback | Ứng dụng có xử lý khi thiếu GPU không? | Có fallback thực sự hoặc fail-fast đúng policy. |
| Health/readiness | App có kiểm tra device quan trọng trước khi nhận job? | Hardware gate không bị nhầm với container running. |
| CI matrix | CPU và hardware job có tách biệt? | SKIP/FAIL được ghi đúng; hardware-required không bị bỏ qua. |
| Data | Volume/backup có độc lập với việc bật profile GPU? | Không xóa dữ liệu để sửa hardware mapping. |
| Security/observability | Secrets, audit, metrics GPU, port exposure đã đánh giá? | Có quyền và bằng chứng đo được. |

## 18. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Bốn lớp môi trường.** Phân biệt OS của máy chạy Docker CLI, OS/architecture của Docker Engine, image OS/architecture và device/driver nhìn từ container. Vì sao `uname -a` trong Linux container không chứng minh host desktop là Linux native?

**Bài 2 — Docker context.** Bạn có GPU trên laptop nhưng `docker context show` trỏ đến remote CPU-only Engine. GPU probe có tự dùng được GPU laptop không? Cần xác nhận ở máy nào?

**Bài 3 — Kiểm tra CPU baseline.** Dựng web + Redis mà không bật profile GPU/serial, chạy `--profile test run --rm smoke`. Kết quả PASS chứng minh những gì và chưa chứng minh những gì?

**Bài 4 — GPU capability.** Viết GPU reservation YAML có `driver: nvidia`, `count: 1` và `capabilities: [gpu]`. Tại sao không dùng đồng thời `count` với `device_ids`?

**Bài 5 — gpus và deploy.** So sánh `gpus: all` và `deploy.resources.reservations.devices`. Vì sao cần kiểm tra Compose CLI và runtime thay vì cho rằng mọi YAML hợp lệ đều thực thi?

**Bài 6 — GPU thiếu runtime.** `nvidia-smi` trên host chạy được nhưng container báo không tìm được GPU driver. Hãy lập thứ tự kiểm tra toolkit, daemon, device request, image và permission; tại sao `privileged` không phải giải pháp mặc định?

**Bài 7 — GPU sharing.** Một service yêu cầu `count: 1`. Có thể kết luận GPU được dành riêng và VRAM không bao giờ tranh chấp không? Cần thêm thông tin gì về driver, MIG/scheduling và workload?

**Bài 8 — Apple Silicon.** Image chỉ có `linux/amd64` chạy chậm trên Apple Silicon. `platform: linux/amd64` giải quyết được vấn đề GPU CUDA không? Vì sao?

**Bài 9 — WSL2 device.** Một cảm biến xuất hiện là COM3 trên Windows. Có thể viết ngay `devices: ["COM3:/dev/ttyUSB0"]` cho Linux container không? Cần bước xác minh passthrough nào?

**Bài 10 — Serial permissions.** `serial_probe` thấy `/dev/labserial` nhưng ứng dụng không đọc được. Vì sao chỉ có node chưa đủ? Cgroup, UNIX group, rootless và protocol cần được xem xét thế nào?

**Bài 11 — Device path ổn định.** `/dev/ttyUSB0` hôm qua trở thành `/dev/ttyUSB1` sau reboot. Hãy đề xuất cách xác định device đúng theo host policy và vì sao không hard-code tên trong nhiều file không được review.

**Bài 12 — AMD/Intel.** Vì sao `driver: nvidia` không phải cách chung cho GPU AMD/Intel? Khi nào cần `/dev/kfd` hoặc `/dev/dri/renderD*` và driver/framework riêng?

**Bài 13 — Rootless.** CPU web chạy tốt trên Docker rootless, nhưng `devices` bị từ chối. Tại sao hai kết quả không mâu thuẫn? Bạn kiểm tra những capability/security layers nào?

**Bài 14 — Platform matrix.** Lập bảng CI cho Linux x86-64, arm64, Windows WSL2 và GPU runner. Bài test nào là bắt buộc, bài nào có thể SKIP? Khi sản phẩm yêu cầu GPU, SKIP có được coi PASS không?

**Bài 15 — Port và device.** Vì sao serial/GPU probe không cần publish host port? `network_mode: none` có tự hạn chế quyền với device đã được map không?

**Bài 16 — Dữ liệu bền vững.** Tăng `/counter` của Redis trong CPU baseline rồi chạy GPU probe. Dữ liệu có cần bị reset không? Vì sao không dùng `down --volumes` để sửa GPU lỗi?

**Bài 17 — Security.** Một operator đề xuất mount `/dev:/dev`, Docker socket và bật `privileged: true` để “hỗ trợ mọi thiết bị”. Hãy đánh giá rủi ro và viết thay thế theo least privilege.

**Bài 18 — Observability.** So sánh `docker stats`, `HostConfig.DeviceRequests`, `nvidia-smi -L` và benchmark CUDA. Mỗi phép đo chứng minh lớp nào của khả năng GPU?

**Bài 19 — Quyền thiết bị vật lý.** Vì sao lab serial chỉ dùng `test -c` và `ls -l` thay vì gửi lệnh đến cảm biến/thiết bị công nghiệp? Cần quy trình nào trước khi thử chức năng thật?

**Bài 20 — Khả năng chạy trên Desktop.** Với macOS, Windows Docker Desktop và Linux native, hãy chỉ ra những yếu tố cần kiểm tra riêng về file sharing, driver, VM, permissions và image architecture.

**Bài 21 — Kiến trúc fallback.** Một worker ML có đường CPU và GPU. Làm thế nào để chọn profile/override theo host mà vẫn bảo đảm thuật toán thực sự fallback hoặc fail-fast? Vì sao profile không đủ?

**Bài 22 — Release checklist.** Viết một runbook từ `docker context show`, `docker info`, kiểm tra device, `config --quiet`, GPU/serial smoke, app integration tests, ghi PASS/SKIP/FAIL và cleanup đúng project.

### Dọn lab có kiểm soát

Từ root `platform-device-lab`, dùng cùng project name và file đầu vào đã chạy baseline:

```bash
docker compose --env-file ./env/local.env \
  -p device-lab -f compose.yaml \
  --profile test down
```

Các GPU/serial probe chạy qua `run --rm` đã bị xóa sau khi kết thúc. Nếu bạn đã dùng `up` với profile hardware và override, hãy dừng/xóa service đó theo đúng bộ `-f` và project trước khi teardown. `down` mặc định dừng/xóa container/network của project nhưng **giữ named volume `redis_data`**.

Không dùng `down --volumes` chỉ để “dọn lỗi GPU”. Nếu cần xóa dữ liệu test, xác định đúng project/volume và quyền retention trước khi thao tác. Device node và driver nằm trên host/VM **không bị Docker Compose down cài/gỡ** — chúng thuộc vòng đời hạ tầng riêng.

## 19. Ghi nhớ

- **Phân biệt máy chạy CLI, Docker Engine/VM, image OS/architecture và device runtime**. Path hoặc GPU trên laptop không tự có trên remote Docker Engine.
- **`devices` dành cho device node cụ thể; GPU requests qua `deploy.resources.reservations.devices` hoặc `gpus` theo backend hỗ trợ**. Không dùng cú pháp NVIDIA mặc định cho AMD/Intel/Apple GPU.
- **Compose config hợp lệ chưa chứng minh thiết bị hoạt động**. Phải kiểm tra host driver/toolkit, runtime, quyền và smoke test trong container.
- **Profile và override cho phép tách hardware tùy chọn khỏi CPU baseline**, nhưng không tự tạo GPU, không cài driver và không thay ứng dụng thành CPU fallback.
- **Windows WSL2, Docker Desktop macOS, Linux rootless và remote Engine có khả năng khác nhau** về `/dev`, GPU, file sharing, OS/architecture và cgroup. Đánh giá đúng máy đích.
- **Không dùng privileged, full `/dev` hoặc Docker socket làm lối tắt** để vượt qua lỗi device. Cấp quyền tối thiểu, giữ audit và tránh chạm thiết bị vật lý khi chưa được phép.
- **Đừng coi SKIPPED_UNSUPPORTED là hardware PASS**. Tách CPU job và GPU/serial job, dùng hardware runner cho tính năng bắt buộc.
- **Dữ liệu Redis/DB và thiết bị là hai vòng đời độc lập**. Named volume không phải driver và không cần xóa để thay hardware mapping; backup và restore dữ liệu vẫn cần quy trình riêng.
