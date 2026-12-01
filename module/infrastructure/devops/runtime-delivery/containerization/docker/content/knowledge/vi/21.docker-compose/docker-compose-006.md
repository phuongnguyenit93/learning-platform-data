# Mô tả cổng, lệnh chạy, biến môi trường và vùng lưu dữ liệu

## 1. Vì sao Docker Compose cần mô tả bốn nhóm cấu hình này?

Một Docker image mô tả **những gì được đóng gói**: ứng dụng, runtime, filesystem layers, metadata `CMD`/`ENTRYPOINT`, `ENV` và `EXPOSE` nếu có. Nhưng khi chạy cùng một image trong môi trường phát triển, kiểm thử và production, các yếu tố sau có thể thay đổi:

- **Cổng:** máy nào cần truy cập ứng dụng, thông qua cổng host nào và giao thức TCP/UDP nào?
- **Lệnh chạy:** container bắt đầu bằng process gì, có cần truyền tham số, đổi working directory hay dùng init không?
- **Biến môi trường:** thông số nào được đưa vào process runtime, lấy từ đâu và thay đổi theo deployment ra sao?
- **Vùng lưu dữ liệu:** file cấu hình đến từ host, dữ liệu nghiệp vụ cần tồn tại sau khi tạo lại container, hay chỉ là dữ liệu tạm?

Docker Compose cho phép mô tả các cấu hình đó bằng YAML và đưa một nhóm service lên cùng hệ thống một cách nhất quán. Thay vì phải nhớ một lệnh `docker run` dài với hàng chục tham số, bạn lưu cấu hình trong `compose.yaml`, kiểm tra bằng `docker compose config` rồi tạo/chạy service bằng `docker compose up`.

Ví dụ tối giản:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    command: ["nginx", "-g", "daemon off;"]
    environment:
      APP_ENV: "development"
    volumes:
      - "./site:/usr/share/nginx/html:ro"
```

Cấu hình này cho thấy **bốn nhóm trường** trong cùng một service. Tuy nhiên, `APP_ENV` ở đây chỉ được đưa vào môi trường process; **Nginx không tự thay đổi hành vi** chỉ vì có biến đó. Cũng cần tạo thư mục `./site` có file HTML thích hợp trước khi chạy. Bài sẽ xây dựng ví dụ đầy đủ, thực sự sử dụng biến môi trường và dữ liệu bền vững ở các mục sau.

Bài thuộc chương **Docker Compose** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, gắn với Docker Engine, image/container, network, volume, Dockerfile/BuildKit và vận hành có kiểm soát. Nội dung giúp bạn hiểu cấu hình runtime dưới góc độ **ngữ nghĩa thực**, tránh nhầm “có YAML” với “ứng dụng đã lắng nghe đúng, nhận biến đúng và lưu dữ liệu bền vững”.

Sau bài học, bạn có thể:

1. Đọc/viết `services.<ten>.ports` và phân biệt host port, container port, host IP và `expose`.
2. Dùng `command`/`entrypoint`, hiểu mối quan hệ với `CMD`/`ENTRYPOINT` trong image.
3. Khai báo `environment`, `env_file` và nội suy từ `.env`; xác định nguồn giá trị và thứ tự ưu tiên phổ biến.
4. Dùng `volumes` với **bind mount, named volume**, chế độ chỉ đọc và `tmpfs` cho dữ liệu tạm.
5. Tạo một lab Compose dùng Python HTTP server để quan sát **cổng, lệnh khởi chạy, biến môi trường và dữ liệu giữ lại sau khi recreate**.
6. Kiểm tra cấu hình bằng `docker compose config`, `ps`, `logs`, `exec` và `docker inspect`.
7. Nhận diện lỗi port xung đột, file nguồn sai, biến môi trường thiếu, command không tồn tại hoặc dữ liệu bị mất.
8. Áp dụng giới hạn quyền, secret management và nguyên tắc publish tối thiểu.

> **Phạm vi:** Ví dụ dùng Docker Compose v2 qua lệnh `docker compose` và Docker Engine Linux containers, với shell POSIX khi thao tác terminal. Docker Desktop/Windows, Compose version, cgroup driver và network platform có thể làm thay đổi một số chi tiết. Các bài lab chỉ nên chạy trên Docker Engine được phép sử dụng, không chạy `down -v` hay các lệnh xóa dữ liệu thật chỉ để thử bài học.

## 2. Cấu trúc Compose và những gì thuộc image, service, project

Một file Compose mô tả **services**, **networks**, **volumes** và tùy nhu cầu có **configs/secrets**. Mỗi service là một cấu hình để tạo container; Compose project gom các service cùng network và tài nguyên được quản trị dưới một tên project.

```mermaid
flowchart LR
    YAML["compose.yaml\nservices + volumes + networks"] --> CLI["docker compose config/up"]
    CLI --> Engine["Docker Engine"]
    Engine --> Web["Container web\nports + command + env"]
    Engine --> Data["Named volume\napp-data"]
    Engine --> Net["Project network\nservice discovery"]
    Data --> Web
    Net --> Web
```

Ví dụ cấu trúc khai báo:

```yaml
name: compose-training

services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    environment:
      APP_MODE: "training"
    ports:
      - "127.0.0.1:18090:8000"
    volumes:
      - "./server.py:/app/server.py:ro"
      - "app-data:/data"

volumes:
  app-data:
```

File trên minh họa các trường; `server.py` phải tồn tại và được phép đọc, còn chương trình trong đó phải lắng nghe port 8000. Đặt `name:` là tùy chọn để project name ổn định; cần tránh trùng tên với project khác trên cùng Docker Engine.

### 2.1. Đâu là tham số cấu hình, đâu là thực thi?

| Trường | Điều Compose yêu cầu Docker thực hiện | Điều không tự xảy ra |
| --- | --- | --- |
| `image` | Dùng/pull image tương ứng theo policy | Không chứng minh app chạy tốt |
| `build` | Build image từ source/Dockerfile | Không tự publish mọi port |
| `ports` | Thiết lập host-to-container port binding | Không làm app tự mở listener |
| `command` | Ghi đè lệnh mặc định của image | Không thay đổi bytes của image |
| `environment` | Đặt biến trong môi trường process container | Không buộc app tự đọc biến |
| `env_file` | Đọc file giá trị môi trường cho container | Không tự biến file đó thành secret store |
| `volumes` | Gắn nơi lưu dữ liệu vào container | Không tự sao lưu hoặc đồng bộ dữ liệu |
| `networks` | Gắn container vào những Docker networks chỉ định | Không tạo authentication giữa services |
| `healthcheck` | Thiết lập cách kiểm tra health | Không đo đầy đủ SLO hoặc thay readiness routing |

Không nên khẳng định Compose thay thế Dockerfile. **Dockerfile xây dựng image**; **Compose mô tả cách image được chạy và kết nối với tài nguyên khác**. Nếu `command`, port, biến hay volumes khác nhau, cùng một image có thể có hành vi vận hành rất khác.

### 2.2. Lệnh cơ bản trước khi thực thi

```bash
docker compose version
docker compose config
docker compose config -q
docker compose ps
```

- `docker compose config` ghép/công cụ xử lý các cấu hình Compose rồi in cấu hình đã chuẩn hóa và nội suy biến; dùng để tìm lỗi YAML/path/biến **trước khi tạo container**.
- `docker compose config -q` kiểm tra config và giữ yên output khi hỗ trợ; mã thoát cho biết kiểm tra thành công/thất bại.
- `docker compose ps` cho biết container thuộc **project Compose hiện tại**, không phải mọi container trên host.
- Các lệnh phụ thuộc thư mục làm việc, file `compose.yaml` và `-f`/`--project-name`. Kiểm tra **project đang chọn** để tránh thao tác nhầm workload khác.

**Cảnh báo:** `docker compose config` có thể in giá trị biến sau nội suy, bao gồm **mật khẩu nếu bạn dùng mật khẩu trong environment**. Không paste output nguyên vẹn lên hệ thống ticket/log công khai.

## 3. `ports`: công bố cổng container ra Docker host

`services.web.ports` tạo mapping từ **cổng ở host** tới **cổng lắng nghe trong container**. Khi ứng dụng phục vụ trên container port 8000 và người phát triển muốn mở `http://127.0.0.1:18090` trên Docker host:

```yaml
services:
  app:
    image: example/my-api:1.0
    ports:
      - "127.0.0.1:18090:8000"
```

`example/my-api:1.0` là image **giả định**. Khi ứng dụng thật có listener ở `0.0.0.0:8000` trong container, ý định mapping:

```mermaid
flowchart LR
    Browser["Client trên Docker host\n127.0.0.1:18090"] --> Host["Docker host\nloopback:18090"]
    Host --> Docker["Port publishing\nNAT/forwarding"]
    Docker --> Container["Container app\n:8000/TCP"]
```

### 3.1. Short syntax và Long syntax

| Cú pháp Compose | Mục đích |
| --- | --- |
| `"18090:8000"` | Host port 18090 → container port 8000, host IP mặc định theo daemon/network |
| `"127.0.0.1:18090:8000"` | Ràng buộc host IPv4 loopback, thường phù hợp dev local |
| `"8000"` | Publish container port 8000 tới host port được Docker chọn động |
| `"127.0.0.1:1053:53/udp"` | Publish UDP theo mapping chỉ định |
| `"[::1]:18090:8000"` | Yêu cầu IPv6 loopback; phụ thuộc khả năng host/driver |

Ví dụ long syntax khi muốn phân biệt rõ các thành phần:

```yaml
services:
  app:
    image: example/my-api:1.0
    ports:
      - target: 8000
        published: "18090"
        host_ip: 127.0.0.1
        protocol: tcp
```

- `target` là **container port**.
- `published` là **host port**.
- `host_ip` là địa chỉ Docker host dùng để bind.
- `protocol` xác định TCP hoặc UDP. Docker không tự chuyển TCP thành UDP hay HTTP thành HTTPS.

**Nên quote** chuỗi port mapping trong YAML và kiểm tra `docker compose config`; tránh parser diễn giải khác mong muốn.

### 3.2. Khi không chỉ định host IP: nguy cơ publish rộng

```yaml
ports:
  - "18090:8000"
```

Cú pháp này có thể ràng buộc port trên **nhiều host interfaces** theo cấu hình Docker Engine/network, không có nghĩa “chỉ máy local được truy cập”. Nếu chỉ cần mở browser trên Docker host, ưu tiên:

```yaml
ports:
  - "127.0.0.1:18090:8000"
```

Loopback binding vẫn cần được kiểm tra theo Docker Engine version, Docker Desktop/remote context, routing và firewall policy. Nó giảm phạm vi tiếp cận trong cấu hình thông thường nhưng không tự cung cấp TLS, access control hay bảo vệ tuyệt đối trong mọi biến thể mạng.

### 3.3. `expose` khác `ports`

```yaml
services:
  api:
    image: example/my-api:1.0
    expose:
      - "8000"
```

`expose` mô tả **container port** mà service dự kiến phục vụ; nó **không tạo host port binding**. Các service **cùng user-defined Docker network** thường vẫn có thể gọi `http://api:8000`, kể cả khi không khai báo `expose`, miễn app thật sự lắng nghe ở port đó.

Trong khi đó, `ports` dành cho client cần đi qua endpoint **Docker host** hoặc routing được thiết kế riêng. Database, queue hay API chỉ dùng nội bộ **không cần publish port ra host** chỉ để các container khác liên lạc.

### 3.4. Host port không đồng nghĩa container port

Giả sử bạn khai báo `"127.0.0.1:18090:8000"`:

| Client | Địa chỉ cần gọi | Vì sao? |
| --- | --- | --- |
| Trên chính Docker host | `http://127.0.0.1:18090` | Đi qua host published port |
| Container `worker` cùng Compose network | `http://app:8000` | Dùng DNS service name và **container port** |
| Container `worker` gọi `http://localhost:18090` | Thường **sai** | `localhost` là chính worker |
| Laptop dùng remote Docker context | `http://127.0.0.1:18090` trên laptop thường **không tới server remote** | Loopback thuộc máy đang gọi, không phải remote host |

Tương tự, khai báo `ports` không bắt ứng dụng tự mở cổng. Nếu app chỉ nghe `127.0.0.1:8000` **trong container**, network forwarding tới container IP có thể lỗi. Ứng dụng cần listen interface cho phép nhận request từ network, thường `0.0.0.0:8000` với IPv4.

### 3.5. Kiểm tra mapping thực tế

```bash
docker compose up -d
docker compose ps
docker compose port app 8000

# Dùng ID thật từ service app:
docker compose ps -q app
```

Đối chiếu:

```bash
docker inspect --format '{{json .NetworkSettings.Ports}}' TEN_CONTAINER_ID
```

`TEN_CONTAINER_ID` là placeholder, cần thay bằng ID được `docker compose ps -q app` trả về. Cột `PORTS` trong `docker compose ps`, output `docker compose port` hoặc `docker port` là chứng cứ tốt hơn việc chỉ nhìn YAML. Không kết luận hệ thống đã healthy chỉ vì port có mapping.

### 3.6. Những lưu ý ít hiển nhiên

- `ports` có thể tạo nhiều bindings và protocols. Host port cố định có thể **xung đột** giữa services/project khác nhau trên cùng host.
- `docker compose run` tạo one-off container và thường **không publish các service ports mặc định**, trừ khi dùng `--service-ports` hoặc `-p` trong lệnh run. Khác với `docker compose up`.
- Nếu container dùng `network_mode: host` trên hệ thống hỗ trợ, port publishing theo bridge thường không phù hợp và Compose có thể báo lỗi cấu hình kết hợp `ports` với host network mode.
- Trong môi trường nhiều replicas, publish cùng một host port cố định cho mỗi replica có thể gây xung đột; cần chiến lược proxy/ingress hoặc host port động.
- Docker Desktop và rootless Docker có cơ chế forwarding khác Linux Engine host trực tiếp; hãy thử từ **đúng vị trí client dự kiến**.

## 4. `command` và `entrypoint`: container sẽ thực thi gì?

Image Docker có thể khai báo `ENTRYPOINT` và `CMD`. Compose cho phép ghi đè thông qua `entrypoint` và `command` **trên từng service** mà không cần sửa bản image đã build.

### 4.1. Mối quan hệ giữa Dockerfile và Compose

Ví dụ Dockerfile:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY server.py ./server.py
ENTRYPOINT ["python", "-u"]
CMD ["/app/server.py"]
```

Nếu Compose không override, Docker ghép ý định thành process dạng `python -u /app/server.py`. Khi Compose khai báo:

```yaml
services:
  app:
    image: example/my-api:1.0
    command: ["/app/other.py"]
```

thì về nguyên tắc `command` thay `CMD` (các đối số mặc định) trong image, **không thay `ENTRYPOINT`**. Do vậy, ý định thực thi trở thành `python -u /app/other.py` nếu entrypoint trong image đúng như ví dụ. Image `example/my-api:1.0` vẫn chỉ là tên giả định; để chạy phải build/pull image phù hợp.

### 4.2. Exec/list syntax và string syntax

Nên ưu tiên dạng list cho tính tường minh:

```yaml
services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
```

Dạng string cũng có thể dùng:

```yaml
command: python -u /app/server.py
```

**Quan trọng:** Không mặc định rằng một string `command` trong Compose được chạy qua `/bin/sh -c`. Theo Compose Specification, shell-form không tự động chạy trong shell như người học có thể suy từ Dockerfile `CMD`. Khi cần shell features như `|`, `>`, `&&`, biến shell hoặc nhiều câu lệnh, hãy gọi shell **tường minh**:

```yaml
services:
  oneoff:
    image: alpine:3.21
    command:
      - /bin/sh
      - -c
      - 'echo "start"; sleep 3; echo "done"'
```

Không dùng shell để giấu một script dài khó kiểm thử. Nếu process app có sẵn executable/entrypoint rõ ràng, dạng list thường dễ quản lý signals và arguments hơn.

### 4.3. Bảng nghĩa của null, chuỗi rỗng và list rỗng

| Giá trị Compose | Ý nghĩa thường được áp dụng |
| --- | --- |
| Không khai báo `command` hoặc `command: null` | Dùng `CMD` mặc định của image |
| `command: ["arg1", "arg2"]` | Ghi đè `CMD` bằng list chỉ định |
| `command: "..."` | Ghi đè command qua giá trị string |
| `command: []` hoặc `command: ""` | Ghi đè command thành **rỗng**, không giống dùng mặc định |

Một image chỉ có `CMD` để bắt đầu server có thể không chạy như mong đợi khi cấu hình `command: []`. Vì vậy, đừng xóa command “cho sạch YAML” mà không hiểu image startup contract.

Tương tự, `entrypoint: null` nghĩa là dùng entrypoint của image, còn `entrypoint: []` hoặc chuỗi rỗng có thể tắt entrypoint mặc định. Khi đặt một entrypoint không null, Compose có semantics liên quan đến việc loại bỏ command mặc định từ image; hãy kiểm tra output thực tế bằng `docker inspect` khi phối hợp hai trường.

### 4.4. `entrypoint` chỉ dùng khi có lý do rõ ràng

```yaml
services:
  task:
    image: python:3.12-alpine
    entrypoint: ["python", "-u"]
    command: ["/app/task.py", "--once"]
```

Ví dụ này cần file `/app/task.py` trong image/mount, nếu không sẽ lỗi file-not-found. Không dùng `entrypoint` để vượt qua cơ chế khởi tạo/quyền của image bên thứ ba mà không đọc hợp đồng của image: nhiều official images dùng entrypoint để chuẩn bị môi trường, đặt quyền hoặc render config. Override không đúng có thể khiến app chạy hỏng dù command trông hợp lý.

### 4.5. Command không thay đổi image và không đảm bảo process đã chạy

Thay `command` chỉ tác động tới **container được tạo từ config ấy**. Nó không cài thêm executable, không sửa nội dung filesystem image, không đảm bảo process giữ container alive và không làm code trong application tự đọc `ENV`.

Nếu command là job ngắn hạn, container **thoát sau khi job hoàn tất**, đây không nhất thiết là lỗi. Với service HTTP dài hạn, phải có process foreground lắng nghe và giữ PID 1 đang chạy.

Theo dõi:

```bash
docker compose ps
docker compose logs --tail 100 app
docker compose exec app ps
```

Lệnh `ps` chỉ chạy nếu image có công cụ phù hợp và container `app` đang running. Một image tối giản có thể không cài `ps`; khi đó dùng logs, `docker inspect` hoặc công cụ quan sát khác.

### 4.6. Signals, graceful shutdown và `init`

Docker gửi signal tới PID 1 khi stop theo cơ chế runtime, sau đó có thể dùng SIGKILL nếu process không thoát trong thời gian cho phép. Nếu command dùng `sh -c "python ... & ..."` và shell không forward signals đúng cách, ứng dụng có thể không graceful shutdown.

Ưu tiên command exec-form trực tiếp cho service chính. Một số workload có child processes có thể cần:

```yaml
services:
  app:
    image: python:3.12-alpine
    init: true
    command: ["python", "-u", "/app/server.py"]
    stop_grace_period: 15s
```

`init: true` yêu cầu Compose tạo một init process nhỏ để xử lý signals/reaping theo môi trường hỗ trợ. Nó **không tự sửa mọi vấn đề shutdown**; ứng dụng vẫn phải xử lý signal, đóng kết nối và flush dữ liệu đúng cách.

## 5. `environment`, `env_file` và `.env`: ba lớp cần phân biệt

Docker cung cấp **biến môi trường** (`KEY=VALUE`) cho process bên trong container. Compose có nhiều nguồn giá trị, nhưng cần tách **nội suy file Compose** với **biến được truyền vào container**.

### 5.1. Khai báo trực tiếp bằng `environment`

Dạng mapping:

```yaml
services:
  app:
    image: python:3.12-alpine
    environment:
      APP_MODE: "development"
      LOG_LEVEL: "info"
      FEATURE_ENABLED: "false"
      REQUEST_TIMEOUT_SECONDS: "5"
```

Các giá trị môi trường là **chuỗi** đối với process. Vì vậy, quote `"false"` hay `"5"` để tránh YAML parser xử lý boolean/number không mong muốn. Ứng dụng phải tự parse các giá trị này nếu muốn boolean hay số.

Dạng list tương đương:

```yaml
environment:
  - APP_MODE=development
  - LOG_LEVEL=info
```

Chỉ khai báo `APP_MODE` không có nghĩa Python/Nginx/JVM tự đổi chế độ: **chương trình phải đọc và áp dụng biến**.

### 5.2. `.env` để nội suy Compose YAML

Ví dụ `.env` trong thư mục project:

```dotenv
APP_PORT=18090
APP_MESSAGE="Xin chao tu Compose"
```

Sử dụng trong `compose.yaml`:

```yaml
services:
  app:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:${APP_PORT:-18090}:8000"
    environment:
      APP_MESSAGE: "${APP_MESSAGE:-Xin chao}"
```

`${APP_PORT:-18090}` lấy giá trị nội suy cho **host port**, trong khi `${APP_MESSAGE:-Xin chao}` nội suy rồi gán vào biến môi trường process.

**Điểm thường nhầm:** Chỉ ghi `APP_MESSAGE=...` trong `.env` **không tự truyền** biến ấy vào container. Nó chỉ xuất hiện khi Compose YAML dùng giá trị qua `environment`, `env_file` hoặc một cơ chế tương ứng. Ngược lại, giá trị môi trường shell có thể ảnh hưởng kết quả nội suy theo thứ tự ưu tiên Compose; đừng coi `.env` là nguồn duy nhất.

```bash
docker compose config
```

Lệnh trên giúp xác nhận kết quả nội suy, nhưng **có thể in các giá trị nhạy cảm** nếu bạn đặt mật khẩu/token trong Compose environment. Không đăng output nguyên văn lên ticket hay log công khai.

### 5.3. Default, biến bắt buộc và escape `$`

| Cú pháp | Tác dụng khi Compose nội suy |
| --- | --- |
| `${NAME}` | Thay bằng `NAME`; nếu thiếu có thể phát sinh cảnh báo và chuỗi rỗng |
| `${NAME:-fallback}` | Dùng fallback nếu biến chưa có **hoặc đang rỗng** |
| `${NAME-fallback}` | Dùng fallback khi biến **chưa được đặt** |
| `${NAME:?NAME required}` | Báo lỗi khi biến chưa có hoặc rỗng |
| `${NAME?NAME required}` | Báo lỗi khi biến chưa được đặt |
| `$$` | Giữ một ký tự `$` cho bước thực thi sau, không cho Compose nội suy ngay |

Nếu shell **trong container** phải đọc biến, cần nêu shell tường minh và escape dấu `$` phù hợp:

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      APP_MODE: "development"
    command: ["sh", "-c", "echo $$APP_MODE"]
```

Ở đây Compose giữ dấu `$` cho shell trong container. Đặt sai `$APP_MODE` trong YAML có thể khiến Compose nội suy bằng môi trường client thay vì process chạy bên trong.

### 5.4. `env_file` để đưa giá trị vào môi trường container

Một tệp `app.env` có nội dung:

```dotenv
APP_MODE=staging
LOG_LEVEL=debug
APP_MESSAGE="Message from env_file"
```

Compose:

```yaml
services:
  app:
    image: python:3.12-alpine
    env_file:
      - ./app.env
    environment:
      LOG_LEVEL: "warn"
```

`env_file` đọc các key/value rồi đưa vào môi trường service. Ở ví dụ này, `LOG_LEVEL=warn` của `environment` **ghi đè** giá trị `LOG_LEVEL=debug` của `env_file`.

`.env` phục vụ **nội suy Compose**, còn `env_file` phục vụ **môi trường container**. Hai chức năng khác nhau ngay cả khi một file vô tình được dùng cho cả hai. Đường dẫn tương đối và cú pháp nâng cao như `required`/`format` phụ thuộc phiên bản Compose; luôn kiểm tra `docker compose version` và `config` khi dùng tính năng mới.

### 5.5. Thứ tự ưu tiên môi trường: kiểm tra giá trị cuối cùng

Tư duy thực hành phổ biến:

| Nguồn | Vai trò |
| --- | --- |
| `ENV` của Dockerfile/image | Giá trị mặc định từ image |
| `env_file` trong Compose | Thường override cùng biến của image |
| `environment` trong Compose | Thường override `env_file` |
| `docker compose run -e KEY=VALUE` | Override trong **one-off container** được tạo bởi lệnh run |
| Shell/`.env`/`--env-file` | Nguồn nội suy cho Compose YAML; không tự tương đương truyền biến vào container |

Bảng này **giản lược**: thứ tự đầy đủ có phân biệt giá trị literal, giá trị nội suy, unset/empty, nhiều env files và nhiều Compose files. Xem kết quả xử lý bằng `docker compose config`, rồi xác nhận một biến **không nhạy cảm** từ container:

```bash
docker compose exec app \
  python -c 'import os; print(os.environ.get("APP_MESSAGE"))'
```

Không in toàn bộ `env` khi container có credentials. Nếu cấu hình cần biến bắt buộc, yêu cầu rõ:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: "${DB_HOST:?DB_HOST is required}"
```

Image là placeholder, không chạy nguyên văn. Dấu `:?` giúp phát hiện thiếu cấu hình trước khi tạo container.

### 5.6. Đừng xem `environment` là secret store

Biến môi trường có thể xuất hiện trong `docker inspect`, log, crash report hoặc output công cụ debug. Không commit file chứa mật khẩu, API key vào Git; tách file cấu hình môi trường khỏi secrets và áp dụng cơ chế cung cấp bí mật bằng file/secret store phù hợp. Compose `secrets` là một lựa chọn được trình bày riêng ở phần bảo mật.

## 6. `volumes`: dữ liệu của container tồn tại ở đâu?

Writable layer thuộc về **container instance**. Khi container bị xóa và tạo lại, những thay đổi chỉ nằm trong writable layer ấy có thể mất. Vì vậy, Compose dùng `volumes` hoặc storage quản lý ngoài container để lưu trạng thái bền vững.

### 6.1. So sánh bind mount, named volume, anonymous volume và tmpfs

| Cơ chế | Ví dụ | Ý định |
| --- | --- | --- |
| **Bind mount** | `"./config:/etc/app:ro"` | Dùng file/directory cụ thể trên Docker host |
| **Named volume** | `"app-data:/data"` | Docker quản lý dữ liệu có tên, thường tồn tại sau recreate |
| **Anonymous volume** | `"/data"` | Volume được cấp không có tên logic dễ kiểm kê |
| **Tmpfs** | `tmpfs: ["/tmp"]` | File tạm; không có cam kết persistence qua container lifecycle |

### 6.2. Bind mount: cấu hình/static files do host quản lý

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - "./site:/usr/share/nginx/html:ro"
```

- `./site` là đường dẫn trên **Docker host** theo quy tắc resolve đường dẫn của Compose.
- `/usr/share/nginx/html` là target **trong container**.
- `:ro` cho phép đọc nhưng chặn ghi **qua điểm mount**, không ngăn host hoặc container khác sửa nguồn.
- Mount che khuất nội dung image có sẵn ở target; Docker không tự trộn file image và file host.

Đối với một file:

```yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - "./server.py:/server.py:ro"
    command: ["python", "-u", "/server.py"]
```

File `./server.py` phải có thật trên Docker daemon host trước khi chạy. Short syntax có thể tạo **directory** cho source bind chưa tồn tại, khiến file mount bị lỗi kiểu đối tượng. Để phát hiện typo trước, dùng long syntax nếu phiên bản Compose hỗ trợ:

```yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./server.py
        target: /server.py
        read_only: true
        bind:
          create_host_path: false
```

Khi CLI điều khiển Docker Engine từ xa, source bind nằm trên **daemon host**, không mặc định ở laptop đang gõ lệnh. Docker Desktop có cơ chế chia sẻ thư mục với Linux VM riêng.

### 6.3. Named volume: dữ liệu bền vững qua recreate

```yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - "app-data:/data"

volumes:
  app-data:
```

`app-data` dưới service là **tên logic**, còn khai báo top-level giúp Compose tạo/quản lý volume. Tên thật thường có project prefix (ví dụ `compose-training_app-data`), trừ khi cấu hình external hoặc tên tường minh.

Những điều phải nhớ:

- `docker compose up` có thể tạo volume và gắn vào container.
- `docker compose up --force-recreate` thường thay container nhưng **giữ named volume**.
- `docker compose down` thông thường xóa container/network của project mà **giữ named volume**.
- `docker compose down -v` có thể **xóa named volumes** do project khai báo và anonymous volumes gắn vào container. Không dùng với dữ liệu quan trọng nếu chưa có phê duyệt/backup.
- Đổi project name/volume name có thể làm Compose gắn một **volume mới**, khiến người vận hành lầm tưởng dữ liệu đã biến mất.
- Một external volume do bên khác quản lý có vòng đời riêng và thường **phải tồn tại trước**, không mặc định được tạo khi Compose chạy.

Khi mount một **volume mới** vào directory image vốn có file, Docker có thể **copy các file ban đầu** từ image vào volume (volume copy-up). Hành vi này khác bind mount che khuất file target. Không dựa vào copy-up để thay database migration hay cơ chế backup.

### 6.4. Dạng dài và giới hạn quyền ghi

```yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: false
      - type: bind
        source: ./config
        target: /etc/app
        read_only: true
        bind:
          create_host_path: false

volumes:
  app-data:
```

Ở đây `./config` phải tồn tại. `volumes[].read_only: true` chỉ áp dụng cho mount tương ứng; nó **khác** `services.app.read_only: true`, vốn yêu cầu root filesystem container chỉ đọc. Container có rootfs read-only vẫn có thể ghi vào **volume** được gắn ở chế độ writeable khi quyền cho phép.

### 6.5. Tmpfs dùng cho dữ liệu có thể mất

```yaml
services:
  app:
    image: alpine:3.21
    read_only: true
    tmpfs:
      - /tmp
    command: ["sh", "-c", "echo temporary > /tmp/value.txt; cat /tmp/value.txt"]
```

Tmpfs thích hợp cho file tạm hoặc cache có thể tái tạo, **không phải** nơi lưu database, file upload cần phục hồi. Tmpfs vẫn tiêu thụ tài nguyên RAM và có thể cần limits/mode/ownership. Các đặc điểm cụ thể phụ thuộc host OS/runtime.

### 6.6. Quyền ghi và user không phải root

Named volume có quyền sở hữu phụ thuộc image/host và cách khởi tạo. Nếu service đặt `user: "10001:10001"` nhưng directory `/data` là root-owned, ứng dụng có thể báo `Permission denied`.

Trong production cần chuẩn bị directory ownership/ACL, dùng UID/GID ít quyền và có quy trình khởi tạo volume phù hợp. Không sửa nhanh bằng `chmod 777` hoặc `--privileged`. Bind mount chỉ đọc không tự ngăn người trên host sửa file; named volume cũng cần backup/retention và kiểm soát thao tác xóa.

## 7. Lab tổng hợp: cổng + lệnh chạy + biến môi trường + dữ liệu

Lab dùng một Python HTTP server **chỉ từ thư viện chuẩn**, với named volume chứa lịch sử sự kiện. Người học sẽ thấy biến môi trường ảnh hưởng response, host port đưa request tới container và dữ liệu còn tồn tại sau khi container được tạo lại.

**Điều kiện:** Docker Compose v2, Docker Engine Linux containers được phép dùng, image `python:3.12-alpine`, host port 18090 còn trống. Không dùng project/volume production; bài không có TLS/authentication và chỉ publish trên IPv4 loopback host.

### 7.1. Tạo cấu trúc thư mục

```text
compose-fields-lab/
├── compose.yaml
├── .env
└── server.py
```

Trong POSIX shell, nếu thư mục chưa tồn tại:

```bash
mkdir compose-fields-lab
cd compose-fields-lab
```

Chỉ thực hiện trong thư mục bài học riêng. Nếu thư mục trùng tên có dữ liệu, chọn tên khác để tránh ghi đè. Các khối tiếp theo là **nội dung file**, không phải lệnh đã được thực thi.

### 7.2. File `server.py`: HTTP service đọc environment và ghi volume

```python
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

MESSAGE = os.environ.get("APP_MESSAGE", "Hello")
DATA_DIR = Path(os.environ.get("APP_DATA_DIR", "/data"))
EVENT_FILE = DATA_DIR / "events.log"
DATA_DIR.mkdir(parents=True, exist_ok=True)

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body):
        content = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path == "/health":
            self.reply(200, {"status": "ok"})
        elif self.path == "/":
            n = 0
            if EVENT_FILE.exists():
                n = len(EVENT_FILE.read_text(encoding="utf-8").splitlines())
            self.reply(200, {"message": MESSAGE, "events": n})
        else:
            self.reply(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/events":
            self.reply(404, {"error": "not found"})
            return
        with EVENT_FILE.open("a", encoding="utf-8") as file:
            file.write("event\n")
        self.reply(201, {"saved": True})

if __name__ == "__main__":
    print("Listening on 0.0.0.0:8000, data =", EVENT_FILE, flush=True)
    HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Có ba endpoint:

- `GET /health`: trả trạng thái cơ bản phục vụ healthcheck.
- `GET /`: trả JSON gồm `APP_MESSAGE` và số sự kiện đã lưu.
- `POST /events`: ghi một dòng `event` vào `/data/events.log` và trả 201.

Script không chứa chức năng upload, thực thi lệnh tùy ý hoặc ghi vào host path nhạy cảm. **Không dùng cho Internet/production:** server mẫu thiếu auth, TLS, rate limit và đồng bộ ghi khi nhiều workers; chỉ chạy trong lab local.

### 7.3. File `.env` để nội suy host port và thông điệp

```dotenv
APP_PORT=18090
APP_MESSAGE="Xin chao tu Compose lab"
```

### 7.4. File `compose.yaml` với cả bốn nhóm trường

```yaml
name: compose-fields-lab

services:
  app:
    image: python:3.12-alpine

    # 1. Host port -> container port.
    ports:
      - "127.0.0.1:${APP_PORT:-18090}:8000"

    # 2. Chạy Python với script đã mount.
    command: ["python", "-u", "/server.py"]
    init: true

    # 3. Truyền biến vào process container.
    environment:
      APP_MESSAGE: "${APP_MESSAGE:-Xin chao}"
      APP_DATA_DIR: "/data"

    # 4. Script chỉ đọc + data volume bền vững.
    volumes:
      - type: bind
        source: ./server.py
        target: /server.py
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: app-data
        target: /data

    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

volumes:
  app-data:
```

Ý nghĩa từng trường: `ports` chỉ bind localhost host, process vẫn listen `8000` bên trong container; `command` ghi đè lệnh mặc định thành `python -u /server.py`; `environment` đưa message và đường dẫn data vào runtime; bind mount đưa source code ở chế độ `ro`; named volume lưu events ngoài writable layer của container. `healthcheck` gọi process **trong container** ở port 8000, không dùng host port 18090.

**Quyền:** Image lab chạy bằng user mặc định của image để tránh phức tạp hóa bước seed/ownership named volume. Với production, nên tạo image riêng chạy non-root, cấp ownership/ACL đúng cho `/data` và giới hạn quyền cần thiết. Không coi config lab là mẫu bảo mật triển khai nguyên xi.

## 8. Chạy lab và chứng minh volume không mất sau recreate

### 8.1. Kiểm tra cấu hình trước khi start

Từ thư mục chứa ba file:

```bash
docker compose version
docker compose config
docker compose config -q
```

Xác nhận host port 18090/TCP → container port 8000, `APP_MESSAGE` có giá trị từ `.env`, command đúng `/server.py`, mount file là `read_only` và `app-data` là named volume.

Nếu `create_host_path` bị Compose version từ chối, kiểm tra tính năng của bản đang dùng; nếu source không có, tạo **file** `server.py` chứ không để Compose tự tạo một directory sai kiểu. Nếu lệnh config in dữ liệu nhạy cảm trong project khác, không chia sẻ output.

### 8.2. Start service và xem port mapping

```bash
docker compose up -d
docker compose ps
docker compose logs --tail 50 app
docker compose port app 8000
```

Nếu host port 18090 đã có ứng dụng khác dùng, chọn một port lab trống ở `.env` và đọc lại `config`; không dừng container không thuộc bài học.

### 8.3. Gọi endpoint và kiểm tra environment

Trên chính Docker host hoặc Desktop host được hỗ trợ forwarding:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18090/

curl --fail --silent --show-error \
  http://127.0.0.1:18090/health
```

`GET /` lần đầu trên volume trống thường trả:

```json
{"message": "Xin chao tu Compose lab", "events": 0}
```

Nếu project từng chạy và volume còn dữ liệu, `events` có thể lớn hơn 0. Nếu Docker daemon ở **remote server**, `127.0.0.1` trên laptop không tự chuyển tới loopback remote; dùng cách test trên host hoặc đường truy cập được phép, không mở rộng host binding chỉ để thuận tiện.

### 8.4. Ghi dữ liệu có chủ đích

```bash
curl --fail --silent --show-error \
  -X POST http://127.0.0.1:18090/events

curl --fail --silent --show-error \
  -X POST http://127.0.0.1:18090/events

curl --fail --silent --show-error \
  http://127.0.0.1:18090/
```

Sau hai POST, trường `events` tăng thêm 2. Xem file thật trong volume:

```bash
docker compose exec app \
  python -c 'from pathlib import Path; print(Path("/data/events.log").read_text())'
```

File `/data/events.log` nằm trong named volume chứ không nằm ở writable container layer. Không kết luận “dữ liệu được lưu trên host tại ./data” vì YAML không dùng bind mount `./data`.

### 8.5. Đối chiếu cổng, command, biến và mount bằng Docker inspect

```bash
docker compose ps -q app
```

Thay `TEN_CONTAINER_ID` bằng ID được trả về:

```bash
docker inspect --format '{{json .Config.Cmd}}' TEN_CONTAINER_ID
docker inspect --format '{{json .NetworkSettings.Ports}}' TEN_CONTAINER_ID
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER_ID
```

Trong `.Mounts`, bind `/server.py` thường có `RW=false`, volume `/data` có `RW=true`. Có thể xác minh biến **không nhạy cảm**:

```bash
docker compose exec app \
  python -c 'import os; print(os.environ.get("APP_MESSAGE")); print(os.environ.get("APP_DATA_DIR"))'
```

Không in mọi biến trên production vì có thể lộ credentials.

### 8.6. Buộc recreate nhưng giữ dữ liệu

Chỉ chạy ở project lab:

```bash
docker compose up -d --force-recreate
docker compose ps

curl --fail --silent --show-error \
  http://127.0.0.1:18090/
```

Container mới vẫn mount cùng named volume `app-data` của project; do đó `events` **không quay về 0** nếu đã ghi dữ liệu. Nếu mất giá trị mong đợi, xem project name, tên volume, mount target và `APP_DATA_DIR` trước khi thử xóa/tạo volume khác.

Một cách thử vòng đời sâu hơn:

```bash
docker compose down
docker compose up -d

curl --fail --silent --show-error \
  http://127.0.0.1:18090/
```

`down` thông thường vẫn giữ named volume. **Không thêm `-v`**: `docker compose down -v` có thể xóa `app-data` và dữ liệu sự kiện.

### 8.7. Thay `.env` và áp dụng cấu hình mới

Sửa file `.env` thành:

```dotenv
APP_PORT=18090
APP_MESSAGE="Xin chao sau khi thay doi"
```

Sau đó:

```bash
docker compose config
docker compose up -d
curl --fail --silent --show-error \
  http://127.0.0.1:18090/
```

Thông điệp trả về cần đổi, trong khi `events` không thay đổi vì volume được giữ. Nếu chỉ `docker compose restart`, bạn **không nên giả định** container cũ được tạo lại với biến môi trường mới. Tương tự, thay `ports` hay `volumes` trong YAML phải được áp dụng bằng một workflow cập nhật/tạo lại container phù hợp.

### 8.8. Dọn đúng phạm vi lab

```bash
docker compose down
```

Lệnh này dừng/xóa container và network của **project hiện tại**, không tự xóa các file học tập và thường giữ named volume. Kiểm tra `docker volume ls`/`docker volume inspect` nếu muốn quản trị volume về sau; việc xóa volume cần một quyết định riêng sau khi chắc chắn không chứa dữ liệu cần giữ.

## 9. Đọc đúng vòng đời Compose khi thay cấu hình

Viết YAML đúng chỉ là bước đầu. Docker Engine có container, network và volume **đang tồn tại**; việc thay đổi file không tự làm các đối tượng runtime đổi theo nếu chưa áp dụng cấu hình mới.

### 9.1. So sánh các lệnh vòng đời

| Lệnh | Tác động chính | Điểm cần nhớ |
| --- | --- | --- |
| `docker compose config` | Parse, nội suy, chuẩn hóa cấu hình | Có thể hiện biến nhạy cảm sau nội suy |
| `docker compose up -d` | Tạo/start/cập nhật services theo config | Có thể recreate khi config/image thay đổi |
| `docker compose up -d --force-recreate` | Buộc tạo container mới | Named volumes thường giữ nếu không có hành động xóa volume |
| `docker compose restart app` | Restart container hiện tại | Không nên kỳ vọng áp dụng env/command/port/mount mới |
| `docker compose stop` | Dừng containers | Không xóa containers/volumes |
| `docker compose start` | Start containers đã tồn tại | Không làm tương đương `up` sau thay đổi YAML |
| `docker compose exec app ...` | Chạy lệnh trong một service container đang chạy | Không tạo container mới; không đổi startup command |
| `docker compose run --rm app ...` | Container one-off với lệnh tạm thời | Thường không publish `ports` của service trừ khi yêu cầu |
| `docker compose logs --tail 100 app` | Xem logs service | Log không thay backup/health/SLO |
| `docker compose down` | Dừng/xóa project containers/networks | Named volumes thường vẫn giữ |
| `docker compose down -v` | Xóa thêm named/anonymous volumes theo phạm vi | **Nguy cơ mất dữ liệu**, phải xem xét/phê duyệt trước |

### 9.2. Project name và tên volume thật

`app-data` trong YAML là **logical volume name**. Compose thường thêm tiền tố project vào tên volume thật. Nếu bạn đổi `name:`, dùng `docker compose -p ten-khac`, chạy trong project directory khác hoặc chọn file khác, Docker có thể dùng **một volume khác** dù YAML vẫn có `app-data`.

```bash
docker compose ls
docker compose ps
docker volume ls
```

Nếu ứng dụng “mất dữ liệu” sau khi chuyển project, đừng vội chạy `down -v` hay ghi vào volume mới. Trước tiên đối chiếu project identity, source/target volume mounts và `docker volume inspect`. External volume cần có owner, policy và được tạo trước theo cơ chế quản trị riêng.

### 9.3. Mỗi nhóm trường thay đổi cần được áp dụng đúng cách

- **Ports:** Host port bindings thuộc cấu hình khi **tạo container**. Sửa YAML rồi chỉ `restart` không đảm bảo có host binding mới.
- **Command/entrypoint:** Chỉ thay process khởi đầu khi tạo container mới; không thay process đang chạy bên trong.
- **Environment:** Biến là snapshot của môi trường tại lúc process/container được tạo; sửa `.env` rồi `restart` container cũ không buộc mang lại giá trị mới.
- **Volumes:** Đổi mount target/source/read-only cần recreate để cấu hình mới được áp dụng; named volume có thể giữ data qua recreate.
- **Bind-mounted file content:** Sửa file host có thể được container nhìn thấy mà không recreate tùy cơ chế filesystem; nhưng ứng dụng có thể chỉ đọc lúc start hoặc giữ file inode cũ sau atomic rename.

Thực hành đúng: `docker compose config` → `docker compose up -d` theo workflow phát hành → `docker compose ps`, `logs`, `port` hoặc `inspect` → phép thử ứng dụng. Đừng coi file Compose là bằng chứng container đã được tạo đúng.

### 9.4. `docker compose run` không giống `up`

Giả sử service `app` có `ports: ["127.0.0.1:18090:8000"]`. Khi dùng:

```bash
docker compose run --rm app \
  python -c 'print("one-off task")'
```

Compose tạo một container **one-off** để chạy lệnh mới, thường không publish service ports mặc định nhằm tránh đụng với service `app` đang chạy. Nếu thật sự cần mapping, có cơ chế `--service-ports` hoặc `-p` trên lệnh run theo phiên bản.

Tác vụ one-off thường vẫn dùng service environment, mounts và networks. Vì vậy, một lệnh migration có thể **chạm named volume/database thật**. Không dùng `run` tùy tiện trên production chỉ vì nghĩ nó “chạy thử không ghi gì”.

## 10. Nhiều service: cổng nội bộ và volumes không cần publish tràn lan

Với ứng dụng ba tầng, một Compose project có thể gồm reverse proxy, API và database. Mục tiêu là đặt đúng **đường truy cập** và **state ownership**, không tạo host port cho tất cả service.

```mermaid
flowchart LR
    Host["Docker host / browser"] -->|host port 18091| Web["web\nport 80"]
    Web -->|Docker DNS api:8080| API["api\nport 8080"]
    API -->|Docker DNS db:5432| DB["db\nport 5432"]
    DB --> PV["Named volume\npostgres-data"]
```

### 10.1. Ví dụ sơ đồ Compose có network segmentation

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18091:80"
    volumes:
      - "./site:/usr/share/nginx/html:ro"
    networks:
      - frontend

  api:
    image: registry.example.com/team/api:1.0
    command: ["./app", "serve", "--port", "8080"]
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
    networks:
      - frontend
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - "postgres-data:/var/lib/postgresql/data"
    networks:
      - backend

volumes:
  postgres-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt

networks:
  frontend:
  backend:
```

**Đây là mẫu kiến trúc, không phải stack triển khai được nguyên văn.** Image `registry.example.com/team/api:1.0` chỉ là placeholder; phải có image và executable thực. `./site` và `./secrets/db_password.txt` phải tồn tại, có quyền truy cập đúng, còn Nginx cần cấu hình reverse proxy để thực sự chuyển request sang API — chỉ nằm cùng network không tự làm Nginx proxy. Database cần chính sách backup, migration, credentials, volume permissions và healthcheck.

Ý chính:

1. **web** publish host port để người học gọi trên Docker host; dùng bind mount tài nguyên static ở chế độ chỉ đọc.
2. **api** tham gia `frontend` và `backend`; client nội bộ gọi `api:8080` trong mạng có API.
3. **db** chỉ ở `backend`, không có `ports` host; API gọi `db:5432` mà không cần publish PostgreSQL ra host.
4. Database state nằm trong named volume `postgres-data`, không nằm ở writable layer của container.
5. Password được cung cấp qua secret file path; **không đặt plaintext password vào YAML environment**.
6. Các service có thể tìm nhau theo **service name trên shared Docker network**, nhưng vẫn cần listener, authentication và quyền thực tế.

### 10.2. `depends_on` không có nghĩa dependency đã ready

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db
  db:
    image: postgres:17-alpine
```

`depends_on` trong dạng ngắn giúp điều phối startup/shutdown order theo Compose semantics; **không đảm bảo database đã nhận kết nối hoặc hoàn tất initialization**. Muốn chờ service khỏe theo điều kiện, có thể dùng `healthcheck` và `condition: service_healthy` trong các Compose phiên bản hỗ trợ, đồng thời ứng dụng vẫn cần retry/backoff/timeouts.

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10
```

Hai image/đoạn chỉ minh họa cách đặt health condition; để chạy PostgreSQL thực tế vẫn cần các biến khởi tạo, volume và secret. `$$POSTGRES_USER` giữ dấu `$` để shell bên trong container đọc biến thay vì Compose nội suy trước.

Healthcheck đơn giản `pg_isready` cho tín hiệu database sẵn sàng kết nối, nhưng **không chứng minh** schema đã migrate, password đúng hay API query thành công. Khi DB trở nên unavailable sau startup, `depends_on` không tự xử lý retry nghiệp vụ.

### 10.3. Config khởi tạo database và migration

`command` chỉ thay đổi process argv; nó không tự tạo database schema. `environment` có thể được image startup script đọc để khởi tạo cấu hình **trong lần khởi tạo data directory mới**, nhưng không phải mọi lần restart đều chạy lại mọi logic khởi tạo.

Đặc biệt với image database:

- Không thay `POSTGRES_USER`/`POSTGRES_DB` trên volume đã có data rồi mặc định thông tin trong database tự đổi.
- Không dùng `docker compose down -v` để “reset cho cấu hình mới có tác dụng” nếu volume đang chứa dữ liệu quan trọng.
- Migration cần được versioned, chạy đúng một lần hoặc idempotent và có rollback/backup.
- Sử dụng `docker compose exec`/`run` cho migration phải kiểm soát quyền và phạm vi tác động.

## 11. An toàn cấu hình: secrets, quyền và khả năng truy vết

### 11.1. Thông tin nào nên nằm ở đâu?

| Thông tin | Kênh thích hợp | Cảnh báo |
| --- | --- | --- |
| Port host local cho dev | `.env` + `ports` | Không dùng cổng đang phục vụ service khác |
| Lệnh khởi chạy | `command`/`entrypoint` | Không cho dữ liệu người dùng vào shell tự do |
| Log level/feature flag không nhạy cảm | `environment` hoặc `env_file` | Chương trình phải tự đọc biến |
| API token/database password | `secrets` hoặc secret manager được phê duyệt | Đừng commit plaintext trong image/YAML/`.env` |
| Static config/template | Bind mount `:ro` hoặc Compose configs | Không mount cả home directory khi chỉ cần một file |
| Database/uploads | Named volume, external storage | Cần backup, ownership, retention và migration |
| Scratch/cache có thể bỏ | Tmpfs hoặc directory tạm có giới hạn | Không nhầm với data bền vững |

### 11.2. Compose secrets là gì và giới hạn ra sao?

Trong một Compose service:

```yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - app_token
    environment:
      APP_TOKEN_FILE: "/run/secrets/app_token"

secrets:
  app_token:
    file: ./secrets/app_token.txt
```

Nội dung `./secrets/app_token.txt` phải được cấp theo quy trình quản trị bí mật, không đưa mật khẩu thật vào repo Git. Compose thường cung cấp secret qua một tệp trong container như `/run/secrets/app_token`. **Ứng dụng phải hỗ trợ đọc giá trị từ file** (ví dụ thông qua biến `APP_TOKEN_FILE` do chính ứng dụng thiết kế); đặt `APP_TOKEN_FILE` không tự làm mọi image hiểu cách đọc token.

Trên Docker Compose standalone, secret từ file có thể được triển khai dựa trên cơ chế bind mount/file runtime và **không mặc nhiên tương đương mọi thuộc tính mã hóa/quản trị của Swarm secrets hoặc cloud secret store**. Bảo vệ file nguồn, quyền đọc, vòng đời rotation, logs và bản backup theo chính sách.

### 11.3. Quyền tối thiểu cho ports, command và volumes

- **Ports:** Chỉ publish dịch vụ cần client ngoài Docker network truy cập; ưu tiên binding `127.0.0.1` cho dev lab, không mở DB/cache ra LAN vô cớ.
- **Command:** Tránh `sh -c` với dữ liệu không tin cậy được ghép vào lệnh, đặc biệt khi có shell metacharacters. Dùng list syntax và executable/args rõ ràng.
- **Environment:** Không ghi secret vào biến công khai/Compose file/logs, không để application print toàn bộ environment khi startup.
- **Volumes:** Bind mount đúng file/directory cần thiết; dùng `read_only` cho code/config; không mount Docker socket hoặc host root chỉ để “dễ debug”.
- **Named volumes:** Chọn owner, filesystem quota, backup và retention phù hợp. `down -v` phải có kiểm soát vì có thể phá dữ liệu bền vững.
- **Process identity:** Trên production dùng non-root, `read_only` rootfs khi phù hợp, capabilities tối thiểu, health/readiness và graceful shutdown.
- **Supply chain:** Pin image version/digest theo release, scan và xác minh provenance; Compose `image:latest` không bảo đảm reproducibility.

### 11.4. Kiểm chứng không lộ dữ liệu nhạy cảm

`docker compose config`, `docker inspect` và logs đều có thể hiện một số thông tin runtime. Khi cần debug, chỉ đọc những key không chứa secrets, dùng output redaction hoặc permission theo nhóm. Tránh copy toàn bộ YAML đã nội suy vào ticket public.

Không dùng `docker compose exec app env` để in toàn bộ biến nếu app có credentials; có thể chỉ đọc một biến minh họa:

```bash
docker compose exec app \
  python -c 'import os; print(os.environ.get("APP_MESSAGE"))'
```

Trên production, lưu trữ audit trail thay đổi cấu hình, image digests và output kiểm thử (đã che secrets), thay vì dựa vào trí nhớ người vận hành.

## 12. Xử lý lỗi theo từng nhóm cấu hình

Khi `docker compose up` thành công nhưng ứng dụng không hoạt động, đừng chỉ sửa port hoặc restart vô hạn. Trước hết xác minh **container được tạo với những gì** rồi đối chiếu từng tầng: Compose interpolation → Engine config → process runtime → network/storage → kết quả nghiệp vụ.

### 12.1. Bảng triệu chứng và cách điều tra

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra/cách sửa |
| --- | --- | --- |
| `port is already allocated` / `address already in use` | Host IP/port/protocol đã bị service khác chiếm | `docker compose ps`, `docker ps`; chọn host port trống hoặc xử lý đúng owner |
| Compose có `ports` nhưng browser không truy cập được | App không listen, chỉ bind loopback trong container, sai port/host IP, remote daemon | `docker compose port`, logs, listener app, Docker context |
| Container nội bộ dùng `localhost:18090` để gọi service `app` | `localhost` là chính client container | Dùng `app:8000` trên Docker network chung |
| `expose: ["8000"]` có nhưng host không vào được | `expose` không tạo host binding | Dùng `ports` nếu thật sự cần host access |
| Port trong Compose thay rồi nhưng thực tế vẫn cũ | Container chưa được recreate, chỉ `restart` | `docker compose config`, `up -d`, `port`/`inspect` |
| `exec: "python": executable file not found` | Command dùng binary không tồn tại trong image hoặc PATH | Xem image, `command`/`entrypoint`, build/pull đúng |
| App chạy rồi thoát ngay | Command là one-off hoặc process lỗi | `docker compose ps -a` (nếu hỗ trợ), `logs`, exit code |
| Lệnh có `&&`/`|` nhưng không hoạt động như shell | Compose command không tự chạy qua shell | Dùng `["sh", "-c", "..."]` khi thật sự cần |
| Dockerfile `ENTRYPOINT` bị bypass khi override | Compose `entrypoint` thay đổi startup contract | Kiểm tra `docker inspect .Config.Entrypoint`/`Cmd` |
| Ứng dụng không nhận giá trị từ `.env` | `.env` chỉ nội suy YAML; chưa đưa biến vào `environment`/`env_file` | `docker compose config`, đọc đúng key không nhạy cảm trong container |
| Giá trị `LOG_LEVEL` không như mong đợi | `environment` override `env_file`, hoặc shell nội suy override `.env` | Kiểm tra giá trị cuối cùng và thứ tự nguồn |
| Biến YAML chứa `$VAR` bị thay mất | Compose nội suy ở máy client trước runtime | Dùng `$$` khi cần chuyển `$` vào shell/process của container |
| `variable is required` khi config | `${VAR:?message}` báo thiếu/rỗng | Cấp biến đúng nguồn và xem `config` |
| Source file bind bị biến thành thư mục | Path typo với short syntax, source chưa tồn tại | Kiểm tra file trên daemon host; dùng long syntax `create_host_path: false` |
| `not a directory` khi mount | File ↔ directory source/target không khớp | Xác minh loại file và target |
| `Permission denied` khi app ghi `/data` | Named volume/bind source root-owned, app chạy non-root | Kiểm tra UID/GID/ACL/SELinux; cấp quyền tối thiểu |
| App không thấy file mặc định đã có trong image | Bind mount hoặc volume che dữ liệu ở target | Xem mount target, nội dung image và cơ chế copy-up |
| Sau recreate dữ liệu vừa ghi biến mất | Dữ liệu chỉ nằm trên writable container layer, sai volume target | `docker inspect .Mounts`, chọn named volume đúng nơi app ghi |
| Sau khi chuyển thư mục Compose, dữ liệu “mất” | Project name đổi làm volume name khác | `docker compose ls`, `docker volume ls` và kiểm tra volume cũ |
| Dữ liệu bị xóa sau cleanup | Có thể đã chạy `down -v` hoặc xóa named volume | Kiểm tra logs/audit/backup; không tiếp tục ghi vào storage nghi sai |
| DB không đổi user/password theo `.env` mới | Initialization variables thường chỉ áp dụng khi data directory còn mới | Kiểm tra image docs, migration/credential rotation, không reset volume |
| `docker compose run app` không có host binding | One-off `run` không publish service ports mặc định | Dùng `up` hoặc `run --service-ports` nếu có chủ đích |
| `depends_on` có nhưng API vẫn kết nối DB thất bại | Startup order ≠ readiness | Healthcheck condition (nếu hỗ trợ) + application retry |
| `docker compose config` pass nhưng container lỗi | YAML hợp lệ nhưng app/port/file/permissions sai | Logs, inspect thực tế và smoke test, không coi config validation là runtime QA |

Không tự suy chỉ một triệu chứng có đúng một nguyên nhân. Ví dụ `connection refused` có thể xảy ra vì app chưa ready, sai container port hoặc listener chỉ bind `127.0.0.1` trong container.

### 12.2. Quy trình kiểm tra trước khi sửa

**Bước 1 — Xác nhận đúng Docker context/project.**

```bash
docker context ls
docker compose ls
docker compose version
docker compose config
docker compose ps
```

Nếu `config` thất bại, sửa YAML/nội suy trước; không cố chạy nhiều lần cho tới khi tình cờ tạo được container.

**Bước 2 — Kiểm tra logs và trạng thái.**

```bash
docker compose logs --tail 100 app
docker compose ps
```

Một số trường hợp service chưa start thì `docker compose exec` không hoạt động. Xem lỗi startup từ logs/`ps` trước khi sửa mount hay command.

**Bước 3 — Xem cấu hình process, port, mounts.**

```bash
docker compose ps -q app
```

Dùng ID trả về thay `TEN_CONTAINER_ID`:

```bash
docker inspect --format \
  'cmd={{json .Config.Cmd}} entrypoint={{json .Config.Entrypoint}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'ports={{json .NetworkSettings.Ports}} mounts={{json .Mounts}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}}' \
  TEN_CONTAINER_ID
```

Kiểm tra command/entrypoint có đúng executable, port bindings được cấp và source/target mount là kiểu đúng. Không in `.Config.Env` toàn bộ trên service chứa credentials.

**Bước 4 — Test từ đúng phía client.**

```bash
# Trên Docker host có host binding lab phù hợp:
curl --fail --silent --show-error http://127.0.0.1:18090/health
```

Nếu client là một container **cùng Docker network**, dùng service name và container port, ví dụ `http://app:8000/health`. Nếu Docker daemon remote, `localhost` trên laptop không phải loopback của remote server. Không mở host binding ra tất cả interfaces để né sai vị trí thử nghiệm.

**Bước 5 — Kiểm tra nơi ứng dụng thật sự ghi.** Nếu file mong muốn nằm ở `/data/events.log`, xác minh mount `Destination=/data`, `RW=true`, UID/GID và tên volume. Nếu không thấy data, đừng xóa volume hoặc overwrite state trước khi điều tra.

**Bước 6 — Chỉ thay một nhóm cấu hình và kiểm thử lại.** Đổi `command`, `environment`, `ports` hoặc `volumes` có thể yêu cầu recreate; sau khi áp dụng, xác minh lại cả bốn nhóm và smoke test.

### 12.3. Không dùng các “giải pháp” che nguyên nhân

- Không thêm `privileged: true` hoặc chạy root chỉ để vượt lỗi quyền volume.
- Không đặt `0.0.0.0` làm host binding khi chỉ cần dev local.
- Không đặt mật khẩu thật trong `compose.yaml` rồi commit lên Git.
- Không dùng `docker compose down -v` để “reset nhanh” khi không chắc volume chứa gì.
- Không dùng `container_name` cố định cho mọi service chỉ để dễ gọi; Compose service DNS thường đủ và `container_name` có thể hạn chế scale.
- Không trộn command shell string có dữ liệu người dùng mà không xử lý injection.
- Không tự sửa `ENTRYPOINT` của image bên thứ ba nếu chưa hiểu entrypoint làm nhiệm vụ gì.
- Không coi container `healthy` là bằng chứng app đã đạt latency/error SLO dưới tải thật.

## 13. Các tình huống thực tế để vận dụng

### 13.1. Tình huống A — Web chạy nhưng không truy cập từ máy phát triển

Compose:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
```

Người học mở `http://127.0.0.1:18080` trên laptop nhưng Docker context đang trỏ đến Linux server từ xa.

**Phân tích:** `127.0.0.1` là loopback ở **Docker host được cấu hình binding**, không tự ánh xạ tới localhost laptop. Cần test trên host server, dùng SSH port forwarding được phép hoặc endpoint qua proxy/firewall đã được quản trị. Không mặc định bỏ host IP vì việc đó có thể công bố service lên LAN.

### 13.2. Tình huống B — File `.env` thay đổi, app vẫn dùng giá trị cũ

`.env` có `APP_MODE=production` nhưng YAML không khai báo `environment.APP_MODE`, cũng không có `env_file`. Người vận hành chạy `docker compose restart app` rồi mong app nhận `APP_MODE` mới.

**Phân tích:** `.env` dùng để **nội suy Compose**; nếu YAML không sử dụng biến, container không tự nhận. Kể cả khi YAML được sửa để truyền biến, `restart` container cũ không tự đổi snapshot environment. Cần `docker compose config`, áp dụng bằng workflow `up`/recreate, rồi kiểm tra giá trị **không nhạy cảm** trong process.

### 13.3. Tình huống C — App cần pipeline shell nhưng `command` không chạy như mong muốn

Compose:

```yaml
services:
  job:
    image: alpine:3.21
    command: "echo hello && echo world"
```

**Phân tích:** String command trong Compose **không đảm bảo chạy qua shell mặc định**. Nếu cần toán tử `&&`, dùng dạng tường minh:

```yaml
command: ["/bin/sh", "-c", "echo hello && echo world"]
```

Đối với production, ưu tiên executable/list args và script đã được kiểm thử; không ghép shell string từ dữ liệu người dùng.

### 13.4. Tình huống D — Database “mất dữ liệu” sau đổi project name

Project `inventory-dev` dùng logical volume `db-data`; người học copy `compose.yaml` sang folder khác, đổi project thành `inventory-test`, rồi database tạo schema trống.

**Phân tích:** Compose có thể tạo một **volume mới theo project prefix**. Không tự kết luận volume cũ đã bị xóa. Xác minh `docker volume ls`/`inspect`, mapping container cũ và project identity. Cần quy trình migrate/copy dữ liệu riêng nếu muốn chuyển state giữa hai project, không trỏ đồng thời hai database writers vào một volume bừa bãi.

### 13.5. Tình huống E — Bind mount file cấu hình biến thành directory

Compose dùng short syntax `"./config.yml:/etc/myapp/config.yml:ro"` nhưng `config.yml` trên host chưa tồn tại.

**Phân tích:** Với một số Compose/Engine paths, short syntax có thể tạo một **directory** tên `config.yml`; file mount sau đó báo lỗi kiểu object. Chỉ mount khi source file thật tồn tại, ưu tiên long syntax `type: bind`/`create_host_path: false` và đọc lại target trước khi deploy.

### 13.6. Tình huống F — Postgres khởi động, API vẫn timeout

API và DB cùng Compose project, `depends_on` đã khai báo, nhưng API kết nối DB ngay khi service đang init data directory.

**Phân tích:** Startup order không tự đảm bảo DB đã ready. Dùng healthcheck và `condition: service_healthy` ở phiên bản phù hợp, cộng retry/backoff trong app và kiểm tra migration/credentials. DB nội bộ không cần `ports: ["5432:5432"]` chỉ để API dùng `db:5432`.

### 13.7. Tình huống G — Volume có dữ liệu nhưng non-root process không ghi được

Image được harden với `user: "10001:10001"`. Named volume tại `/data` vẫn root-owned, app trả `Permission denied`.

**Phân tích:** Docker volume writable ở mức mount không tự cấp quyền filesystem cho mọi UID. Dùng quy trình cấp ownership/ACL tối thiểu, kiểm tra rootless/user namespace mapping và policies; không sửa bằng `chmod 777` hay `privileged: true`.

### 13.8. Tình huống H — Làm sao biết cấu hình đã thật sự được áp dụng?

Dev thay `ports`, `command`, `APP_MESSAGE` và `volumes`, chạy `docker compose config` thành công rồi tuyên bố release hoàn tất.

**Phân tích:** `config` chỉ chứng minh Compose có thể parse/nội suy; cần tạo lại container khi cần, inspect `.NetworkSettings.Ports`/`.Config.Cmd`/`.Mounts`, đọc một biến không nhạy cảm trong process, gọi endpoint và kiểm tra persistence qua restart/recreate. Deployment thành công là một **chuỗi bằng chứng**, không chỉ cú pháp YAML hợp lệ.

## 14. Bài tập củng cố và câu hỏi tự kiểm tra

### 14.1. Bài tập 1 — Vẽ sơ đồ đường đi của request

Cho Compose service `app` có:

```yaml
services:
  app:
    image: example/app:1.0
    ports:
      - "127.0.0.1:18090:8000"
```

Hãy giải thích ba đường truy cập:

1. Trình duyệt **trên chính Docker host** gọi `127.0.0.1:18090`.
2. Một service `worker` **cùng Compose network** gọi `app:8000`.
3. Một service `worker` gọi `localhost:18090` **từ bên trong worker container**.

Đâu là đường hợp lệ theo cấu hình thông thường, đường nào không đúng và vì sao? `example/app:1.0` là image placeholder; kết luận còn phụ thuộc app thật sự listen `0.0.0.0:8000`.

### 14.2. Bài tập 2 — Giải thích override command

Một image định nghĩa:

```dockerfile
ENTRYPOINT ["python", "-u"]
CMD ["/app/main.py"]
```

Compose khai báo:

```yaml
services:
  worker:
    image: example/worker:1.0
    command: ["/app/worker.py", "--once"]
```

Hãy xác định lệnh thực thi cuối cùng theo quan hệ ENTRYPOINT/CMD nếu image đúng như trên. Nếu bạn thay bằng `entrypoint: ["sh", "-c"]` mà quên xem `command`, điều gì có thể xảy ra? Vì sao `command: []` không có nghĩa “dùng CMD mặc định”?

### 14.3. Bài tập 3 — Phân biệt `.env` và `env_file`

Có file `.env`:

```dotenv
HOST_HTTP_PORT=18090
LOG_LEVEL=debug
```

Và service:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:${HOST_HTTP_PORT:-18090}:8000"
    environment:
      LOG_LEVEL: "warn"
```

Hãy trả lời: Host port được chọn là gì khi không có override từ shell? Process container nhận `LOG_LEVEL` nào? Nếu bỏ `environment.LOG_LEVEL` khỏi YAML, có chắc process tự nhận `debug` chỉ vì `.env` tồn tại không? Cần khai báo gì nếu muốn truyền biến từ file vào container?

### 14.4. Bài tập 4 — Kiểm chứng persistence

Dùng lab mục 7–8, gửi ba yêu cầu `POST /events` và ghi giá trị `events`. Sau đó:

1. `docker compose up -d --force-recreate`.
2. Kiểm tra lại `GET /`.
3. `docker compose down` rồi `up -d`.
4. Kiểm tra lại số sự kiện, tên volume thật và mount target.

Nêu lý do dữ liệu còn tồn tại khi dùng named volume. **Không chạy `down -v`** để thử mất dữ liệu nếu không có môi trường cách ly và đã xác nhận có thể hủy volume lab.

### 14.5. Bài tập 5 — Chuyển cấu hình từ tiện lợi sang an toàn

Một Compose file dev có:

```yaml
services:
  db:
    image: postgres:17-alpine
    ports:
      - "5432:5432"
    environment:
      POSTGRES_PASSWORD: "plaintext-password-in-repo"
    volumes:
      - "./db-data:/var/lib/postgresql/data"
```

Hãy chỉ ra các rủi ro: host port công bố rộng, mật khẩu plaintext trong repo, host directory ownership/backup không rõ, và image tag không pin digest. Đề xuất database dùng network `backend` nội bộ, secret file/store, managed volume/storage và lifecycle/migration policy. Đây là ví dụ **cấu hình không an toàn**, không triển khai nguyên văn.

### 14.6. Câu hỏi ôn tập

1. Dockerfile và Compose lần lượt mô tả những trách nhiệm gì?
2. `services.web.ports` khác `services.web.expose` về host publishing?
3. `"127.0.0.1:18090:8000"` chứa host IP, host port và container port ở vị trí nào?
4. Từ container cùng Compose network, thường dùng service name với **container port** hay host-published port?
5. Vì sao app chỉ listen `127.0.0.1` trong container có thể không nhận được request đi qua Docker port binding?
6. Khi nào cần chỉ định `protocol: udp` trong Compose long syntax?
7. `command` ghi đè `CMD` hay `ENTRYPOINT` mặc định của image?
8. Vì sao string `command` không nên mặc định xem là shell script?
9. Khi nào phải dùng `["sh", "-c", "..."]`, và có nguy cơ injection gì?
10. `command: null` khác `command: []` ra sao?
11. `init: true` giải quyết vấn đề gì và không giải quyết vấn đề gì?
12. `.env` được dùng để nội suy YAML hay luôn tự truyền mọi biến vào process?
13. `env_file` và `environment` khác nhau thế nào? Nguồn nào thường override khi trùng key?
14. `${NAME:-fallback}` khác `${NAME-fallback}` khi biến có giá trị rỗng?
15. Khi nào cần `$$` trong Compose?
16. Vì sao nên tránh secrets trong YAML environment và output `docker compose config`?
17. Bind mount khác named volume về vị trí quản lý dữ liệu và khả năng tái lập?
18. `:ro` có chặn host tự sửa source file không?
19. Vì sao writable container layer không đáng tin để lưu dữ liệu cần giữ sau recreate?
20. `docker compose down` và `docker compose down -v` khác nhau về volume?
21. Đổi project name ảnh hưởng đến physical volume name như thế nào?
22. `services.app.read_only` khác `volumes[].read_only` về phạm vi?
23. Khi nào nên dùng tmpfs thay vì named volume?
24. Vì sao container chạy non-root có thể không ghi được vào named volume?
25. `docker compose restart` có tự nhận port/env/command mới không?
26. `docker compose run` có tự publish service ports theo mặc định không?
27. Vì sao `depends_on` không thể thay retry/readiness logic của ứng dụng?
28. `docker compose config` pass có chứng minh ứng dụng healthy không?
29. Những trường `docker inspect` nào hữu ích để xác minh command, port và mounts?
30. Khi nào nên kiểm tra DNS service name, network attachments thay vì thêm host ports?

## 15. Checklist hoàn chỉnh trước khi dùng Compose để triển khai

### 15.1. Kiểm tra tính đúng đắn của cấu hình

- [ ] Đúng Compose project, thư mục làm việc, file `-f` và Docker context.
- [ ] Image/build source đã được phê duyệt và phiên bản/digest được quản trị.
- [ ] `docker compose config` parse/nội suy thành công, không có biến bắt buộc bị thiếu.
- [ ] `ports` thể hiện chính xác host IP, host port, container port và protocol.
- [ ] Chỉ publish những service cần client ngoài network truy cập; các service nội bộ dùng DNS service name.
- [ ] `command`, `entrypoint` và `working_dir` tương thích với executable và startup contract của image.
- [ ] Mọi shell operator đều chạy qua shell tường minh khi thật sự cần; không lắp ghép shell string từ dữ liệu không tin cậy.
- [ ] `environment` và `env_file` có nguồn rõ, không có giá trị stale/empty ngoài dự kiến.
- [ ] Tệp `.env` phục vụ nội suy không bị nhầm thành secret store hoặc tự động truyền tất cả biến vào process.
- [ ] Bind source thực sự tồn tại trên Docker daemon host, đúng kiểu file/directory và có quyền phù hợp.
- [ ] Named volume có tên, mount target và owner rõ; file nghiệp vụ được ghi vào đúng đường dẫn bền vững.
- [ ] File config/code được gắn `read_only` khi không cần ghi; rootfs/tmpfs được thiết kế theo nhu cầu.
- [ ] Có healthcheck/ready signal và chính sách retry/timeout phù hợp ứng dụng.

### 15.2. Kiểm tra sau khi khởi chạy

- [ ] `docker compose ps` thể hiện đúng số containers, trạng thái start/health.
- [ ] `docker compose logs` không có lỗi command, permission, thiếu config hay kết nối dependency.
- [ ] `docker compose port` hoặc `docker inspect .NetworkSettings.Ports` xác nhận host binding.
- [ ] `docker inspect .Config.Cmd`/`.Config.Entrypoint` khớp với process mong đợi.
- [ ] Kiểm chứng giá trị biến **không nhạy cảm** từ process; không dump toàn bộ credentials.
- [ ] `docker inspect .Mounts` xác nhận source/target/RW của bind và named volume.
- [ ] HTTP/client smoke test chạy từ **đúng vị trí**: host hoặc container cùng network.
- [ ] Thay đổi config đã được áp dụng bằng workflow create/recreate phù hợp, không chỉ `restart`.
- [ ] Dữ liệu quan trọng giữ lại qua recreate/down theo chính sách, và backup được thử phục hồi.
- [ ] Docker host port, secret permissions, filesystem ownership và network exposure đã được review.
- [ ] Có logs, monitoring, resource limits, rollback và kế hoạch cập nhật image.

### 15.3. Bốn câu hỏi tự rà soát cuối cùng

| Nhóm | Câu hỏi quyết định |
| --- | --- |
| **Cổng** | Client nào cần gọi? Host IP/port hay service name/container port? |
| **Lệnh chạy** | Container thực sự thực thi argv nào, ai là PID 1 và process có shutdown đúng không? |
| **Biến môi trường** | Giá trị nào đến từ Compose interpolation, env_file, environment và image ENV? Ứng dụng có đọc nó không? |
| **Vùng dữ liệu** | File nằm ở bind mount, named volume, tmpfs hay writable container layer? Khi recreate/down, nó còn không? |

**Ghi nhớ:** Trong Docker Compose, `ports` mô tả **đường truy cập**, `command`/`entrypoint` mô tả **process runtime**, `environment`/`env_file` mô tả **cấu hình đưa vào process**, còn `volumes`/`tmpfs` mô tả **dữ liệu và vòng đời lưu trữ**. Bốn nhóm trường tác động độc lập nhưng kết hợp quyết định ứng dụng có hoạt động đúng hay không. Hãy dùng `docker compose config` để kiểm tra khai báo, `docker compose up -d` để áp dụng, rồi xác nhận bằng `ps`, `logs`, `port`, `inspect` và phép thử ứng dụng. **Không dùng `docker compose down -v` khi chưa chủ động chấp nhận mất dữ liệu trong volumes.**





