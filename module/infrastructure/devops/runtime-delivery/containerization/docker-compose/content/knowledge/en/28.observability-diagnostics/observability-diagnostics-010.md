# Phân biệt lỗi Compose, lỗi Docker Engine, lỗi image và lỗi ứng dụng

Một stack Docker Compose có thể không khởi động được vì rất nhiều nguyên nhân. File `compose.yaml` sai cấu trúc, Docker Engine chưa chạy, registry không có image, container thiếu executable, PostgreSQL chưa healthy hoặc API bị exception đều có thể khiến người dùng mô tả chung là **“Docker Compose bị lỗi”**. Nhưng mỗi tình huống xảy ra ở **một tầng khác nhau**, cần lệnh chẩn đoán và cách sửa khác nhau.

Ví dụ, `docker compose config --quiet` báo khóa YAML không hợp lệ là lỗi **mô hình Compose**; `docker info` báo không kết nối được daemon là lỗi **Docker Engine/kết nối daemon**; `docker compose pull` báo `manifest unknown` là lỗi **tham chiếu hoặc phân phối image**; còn container chạy, `/health` trả 200 nhưng `/orders` trả 503 là vấn đề ở **ứng dụng hoặc dependency nghiệp vụ**. Nếu không phân lớp, bạn rất dễ đổi nhầm cổng, xóa volume, restart liên tục hoặc dùng quyền đặc biệt để “sửa” một lỗi vốn không liên quan.

Bài học thuộc chương **Quan sát và chẩn đoán** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là xây dựng tư duy chẩn đoán **từ ngoài vào trong**: Compose model → Docker CLI/Engine → registry/image/build → container/process → ứng dụng và các service phụ thuộc. Bài thực hành có API Python, healthcheck, named volume, một smoke-test service Alpine và các file override có chủ đích tạo lỗi. Qua đó bạn có thể **xác định tầng lỗi bằng bằng chứng**, sửa đúng nguyên nhân và khôi phục stack mà không phá dữ liệu.

> **Giới hạn bài học:** đây là tài liệu thực hành chẩn đoán, không phải hướng dẫn cố ý dừng Docker daemon trên máy dùng chung. Các lỗi demo chỉ được tạo trong project local riêng, không dùng secrets hay dữ liệu thật. Trạng thái thông báo, định dạng tên container và lời văn lỗi có thể khác theo phiên bản Docker/Compose và hệ điều hành.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt bốn nhóm lỗi chính: **Compose**, **Docker Engine**, **image/build/runtime image**, **ứng dụng**.
2. Sắp xếp các lệnh kiểm tra để tránh điều tra sai tầng: `version`, `info`, `config`, `pull/build`, `ps`, `logs`, `inspect`, `exec` và HTTP smoke test.
3. Hiểu rằng một lệnh `docker compose up` có thể đi qua nhiều tầng và phát sinh lỗi ở bất kỳ tầng nào.
4. Phân biệt trạng thái container `created/running/exited/restarting` với health `starting/healthy/unhealthy`.
5. Biết rằng **container running không đồng nghĩa ứng dụng ready**, **healthy không bảo đảm mọi nghiệp vụ đúng**, và **unhealthy không tự kích hoạt restart thông thường**.
6. Nhận diện lỗi image pull: không tồn tại tag, không có quyền registry, lỗi TLS/DNS, thiếu nền tảng CPU/OS và lỗi entrypoint.
7. Chẩn đoán lỗi network, `localhost`, hostname service, published port, dependency healthcheck và mount/volume.
8. Thu thập log và Docker metadata **mà không tiết lộ mật khẩu, token hoặc dữ liệu riêng tư**.
9. Tái hiện có kiểm soát lỗi ở Compose model, image, process, business endpoint và healthcheck.
10. Xây runbook để khôi phục một service, giữ named volume và báo cáo sự cố với đủ bằng chứng.

**Chuẩn bị thực hành:** Docker Engine/Docker Desktop và Docker Compose plugin v2; image `docker.io/library/python:3.12-alpine` và `docker.io/library/alpine:3.20` có thể được tải. Không cần Dockerfile hay thư viện ngoài Python standard library. Một số ví dụ dùng cURL trên host; PowerShell có thể cần `curl.exe`. Lab dùng host port `127.0.0.1:18080`, không phải cổng dịch vụ production.

## 2. Sơ đồ bốn tầng lỗi và vị trí thường xuất hiện

Một câu hỏi giúp chẩn đoán nhanh: **“Tới bước nào thì hệ thống còn hoạt động đúng?”**

```mermaid
flowchart TD
    A["docker compose ..."] --> B{"Compose có đọc/ghép model hợp lệ?"}
    B -->|Không| C["Lỗi Compose YAML, interpolation, profiles"]
    B -->|Có| D{"Kết nối Docker Engine được?"}
    D -->|Không| E["Lỗi daemon, context, quyền, tài nguyên host"]
    D -->|Có| F{"Lấy/build/chạy image được?"}
    F -->|Không| G["Registry, digest, build, platform, entrypoint"]
    F -->|Có| H{"Container/process và ứng dụng hoạt động đúng?"}
    H -->|Không| I["Exit code, logs, health, network, DB, API"]
    H -->|Có| J["Kiểm thử hành vi nghiệp vụ, quan sát liên tục"]
```

Sơ đồ là **cách suy luận**, không phải khẳng định các bước luôn diễn ra đúng một thứ tự cố định trong mọi lệnh. Chẳng hạn `docker compose config` thường không cần khởi chạy container; `docker compose pull` cần giao tiếp registry; `docker compose up` có thể phải build hoặc pull image, tạo network/volume, rồi tạo và start container.

### 2.1. Bảng phân lớp lỗi

| Tầng | Thành phần chịu trách nhiệm chính | Ví dụ triệu chứng | Lệnh ưu tiên |
| --- | --- | --- | --- |
| **Compose model/CLI** | Parser YAML, Compose Specification, merge/interpolation, profiles | `services.api Additional property ... is not allowed`, thiếu biến `:?`, sai service name | `docker compose config --quiet` |
| **Docker Engine/host** | Docker daemon, socket/context, network/storage driver, host resources | `Cannot connect to the Docker daemon`, permission denied socket, không tạo được network | `docker version`, `docker info`, `docker context show` |
| **Image/build/distribution** | Registry, manifest/digest, builder, CPU/OS platform, filesystem image | `manifest unknown`, `pull access denied`, build step fail, `exec format error` | `docker compose pull`, `docker compose build`, `docker image inspect` |
| **Container/process/application** | Entrypoint, app runtime, healthcheck, service DNS, DB/cache/queue | `Exited (1)`, `unhealthy`, HTTP 500/503, timeout, 502 từ proxy | `docker compose ps -a`, `logs`, `inspect`, `exec`, HTTP test |

**Không coi bảng là một hệ thống phân loại độc quyền.** Ví dụ thông báo `failed to create task for container` có thể do runtime Engine, mount không hợp lệ hoặc executable trong image. Cần kết hợp **thời điểm phát sinh** và **lệnh nào xác nhận được lỗi** để khoanh vùng.

### 2.2. Chọn câu hỏi để tránh chẩn đoán vòng quanh

- **Compose chưa parse được:** chưa có lý do kiểm tra API log, vì container có thể chưa được tạo.
- **Daemon không truy cập được:** chưa có lý do pull image hoặc xóa volume; CLI không điều khiển được host.
- **Pull image lỗi:** app chưa chạy, nên không thể dựa vào `docker compose logs` của app để tìm root cause của registry.
- **Container đã tạo nhưng exited:** xem process, exit code và stdout/stderr của entrypoint.
- **Container running nhưng unhealthy:** xem healthcheck lẫn ứng dụng, không vội kết luận daemon hỏng.
- **HTTP có phản hồi 5xx:** mạng tới endpoint có thể đã hoạt động, nhưng logic phía sau/proxy/dependency bị lỗi.
- **Test nghiệp vụ fail trong khi healthcheck pass:** healthcheck chưa bao phủ chính tình huống nghiệp vụ đó.

## 3. Quy trình kiểm tra nhanh từ ngoài vào trong

Khi nhận báo cáo “Compose lỗi”, thu thập theo **một trình tự nhất quán**.

### 3.1. Kiểm tra CLI và Engine

```bash
docker compose version
docker version
docker info
docker context show
```

Ở đây:

- `docker compose version` chứng minh Compose plugin có thể được gọi.
- `docker version` cho biết phần client/server nếu kết nối được.
- `docker info` xác nhận daemon đáp ứng và cung cấp thông tin Engine/driver.
- `docker context show` cho biết CLI đang nhắm tới context nào; một context sai có thể làm bạn nhìn nhầm host và project.

Nếu daemon không đáp ứng, **dừng ở tầng Engine** để xử lý kết nối/quyền/context. Không dùng `sudo` hoặc đổi quyền socket toàn cục một cách tùy tiện: quyền điều khiển Docker daemon có mức đặc quyền cao và phải tuân theo quy định máy/CI runner.

### 3.2. Kiểm tra Compose model trước khi tạo tài nguyên

```bash
docker compose config --quiet
docker compose config --services
```

`config --quiet` kiểm tra cấu hình đã được Compose xử lý mà **không in toàn bộ model**. Lệnh có thể phát hiện YAML sai, field không hợp lệ, thiếu biến bắt buộc, target volume/network sai hoặc dependency/profile bất hợp lệ.

Nhưng **PASS ở đây không chứng minh**:

- Docker Engine đang hoạt động.
- Image thực sự tồn tại trong registry hoặc có sẵn ở local image store.
- Host port đang trống.
- API sẽ start được và đáp ứng request.
- Secret có quyền/giá trị đúng với database.
- Healthcheck sẽ pass.

### 3.3. Kiểm tra lifecycle và log

```bash
docker compose ps -a
docker compose logs --tail=100
```

Lệnh `ps -a` cần được đọc theo **tên project, service, trạng thái process, health và published port**. Log chỉ có ý nghĩa với container đã được tạo và có output.

Khi stack nhiều service, ưu tiên lọc theo dịch vụ:

```bash
docker compose logs --tail=100 api
docker compose logs --tail=100 db
```

Đừng đổ hàng nghìn dòng log của tất cả service vào báo cáo đầu tiên. Với hệ thống thật, log có thể chứa dữ liệu người dùng, connection string, token hoặc payload; chỉ chia sẻ phần được làm sạch.

### 3.4. Kiểm thử từ hai góc nhìn

**Từ máy host:** gọi host published port, chẳng hạn `http://127.0.0.1:18080/health`.

**Từ container khác trong Compose:** dùng **service name và container port**, chẳng hạn `http://api:8000/health`.

Nếu host không truy cập được nhưng container nội bộ vẫn truy cập được, lỗi có thể ở **port publishing, firewall, host binding hoặc proxy phía host**. Nếu nội bộ cũng thất bại, cần xem process, service DNS, network và ứng dụng.

### 3.5. Chuẩn mẫu báo cáo ngắn

```text
Bước lỗi: [config / engine / pull / create / start / healthy / request]
Project: [tên project không nhạy cảm]
Service: [api / db / web ...]
Lệnh đã chạy: [lệnh không chứa credential]
Thời điểm: [timestamp + múi giờ]
Triệu chứng: [exit code / HTTP status / log đã lọc]
config --quiet: [PASS/FAIL]
docker info: [PASS/FAIL hoặc NOT_RUN]
ps -a: [running/exited/health]
Giả thuyết đang kiểm tra: [một nguyên nhân cụ thể]
Đã thử: [bước và kết quả]
```

Đây là **báo cáo chẩn đoán**, không phải nơi gửi password, API key, `.env` thật hoặc bản dump `docker inspect` chưa rà soát.

## 4. Tầng Compose: YAML, schema, nội suy và nhiều file

Compose là nơi tạo **mô hình ứng dụng** từ `compose.yaml` và các file bổ sung. Một lỗi ở đây thường xảy ra **trước khi container mới được tạo**.

### 4.1. Sai YAML hoặc sai Compose Specification

Ví dụ cố ý sai:

```yaml
services:
  api:
    image: python:3.12-alpine
    imaginary_option: true
```

`imaginary_option` không phải thuộc tính hợp lệ của Compose service. Lệnh:

```bash
docker compose -f compose.invalid.yaml config --quiet
```

sẽ thường báo schema validation error. **Không cần chỉnh Docker Engine** để sửa lỗi này: phải sửa Compose model theo Compose Specification.

Cũng cần nhận biết lỗi indent:

```yaml
# Ví dụ sai: image bị đặt ngoài service.
services:
  api:
  image: python:3.12-alpine
```

Một file YAML có thể **parse được về mặt YAML nhưng sai mô hình Compose**. Vì thế đọc mỗi dấu cách chưa đủ; phải kiểm tra loại mapping/sequence được yêu cầu.

### 4.2. Nội suy biến môi trường

```yaml
services:
  api:
    image: "${API_IMAGE:?API_IMAGE is required}"
```

Nếu không có `API_IMAGE` theo các nguồn interpolation mà Compose sử dụng, `docker compose config --quiet` có thể báo thiếu biến bắt buộc. Đó là lỗi **Compose interpolation**, không phải lỗi `docker pull` hoặc exception trong app.

Phân biệt:

- Shell env/`.env`/`--env-file` phục vụ **interpolation lúc Compose đọc file**.
- `services.api.environment` cấp biến vào **container khi nó được tạo**.
- Compose `secrets` hoặc secret manager thường thích hợp hơn cho mật khẩu/token.
- `docker compose config` hiển thị model đã xử lý, có thể chứa giá trị nhạy cảm; **không in full config trên CI log công khai**.

### 4.3. Ghép nhiều file Compose

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
```

Khi ghép file, **mapping** có thể ghép theo key; scalar thường bị ghi đè; một số sequence append, nhưng `command`, `entrypoint` và `healthcheck.test` có quy tắc thay thế đặc biệt. Một file override sai có thể đổi command hoặc published ports, làm service không lên dù file base hoàn toàn hợp lệ.

**Lệnh config thứ hai** chỉ nên dùng khi không chứa secret thật. Trong tài liệu/CI có thông tin nhạy cảm, hạn chế output và kiểm tra qua kênh được kiểm soát.

### 4.4. Profiles và dependency bị lọc

Ví dụ:

```yaml
services:
  debugger:
    image: alpine:3.20
    profiles: [debug]

  integration:
    image: alpine:3.20
    profiles: [test]
    depends_on:
      - debugger
```

Khi chỉ bật `test`, service integration có thể được chọn nhưng debugger bị lọc bởi profile. Đây là vấn đề **mô hình dependency/profile**, không phải Docker DNS lỗi vì `debugger` không bao giờ được tạo theo tập service đã chọn.

Kiểm tra từng tổ hợp thực sự sử dụng:

```bash
docker compose config --quiet
docker compose --profile debug config --quiet
docker compose --profile test config --quiet
docker compose --profile debug --profile test config --quiet
```

**Đừng “sửa” bằng `--no-deps` khi dependency thật sự cần thiết.** Điều đó có thể chỉ đẩy lỗi từ bước config/start sang HTTP/SQL runtime.

## 5. Tầng Docker Engine: daemon, quyền, context và host resources

Docker CLI và Compose plugin chỉ là client; Engine/daemon mới tạo network, volume, container và điều phối runtime. Nếu Engine không truy cập được, file Compose hợp lệ cũng không giúp bạn khởi động stack.

### 5.1. Docker daemon chưa chạy hoặc context sai

Triệu chứng ví dụ:

```text
Cannot connect to the Docker daemon
error during connect ...
```

Kiểm tra:

```bash
docker version
docker info
docker context ls
docker context show
```

Nguyên nhân có thể là Docker Desktop chưa chạy, daemon chưa được khởi động, socket/pipe không truy cập được, `DOCKER_HOST` trỏ sai endpoint hoặc CLI đang ở context không mong muốn.

**Không dừng Docker daemon trên host dùng chung chỉ để tái hiện bài học.** Việc đó có thể ảnh hưởng project khác, runner CI hoặc dữ liệu người dùng. Hãy xem lỗi thực có sẵn và xử lý theo quy trình vận hành máy/runner.

### 5.2. Lỗi quyền Docker socket

Trên Linux có thể thấy:

```text
permission denied while trying to connect to the Docker daemon socket
```

Lệnh `docker info` có thể giúp xác nhận đây là vấn đề quyền/kết nối thay vì lỗi ứng dụng.

Không áp dụng vội các mẹo như `chmod 666 /var/run/docker.sock`. Quyền truy cập Docker daemon thường tương đương quyền mạnh trên host. Cần sử dụng cấu hình quyền của hệ thống, rootless Docker hoặc cơ chế cấp quyền được tổ chức phê duyệt.

### 5.3. Engine hoạt động nhưng không tạo được container

Các lỗi trong `docker compose up` có thể liên quan đến:

- Host port đã bị process/container khác chiếm.
- Network driver/iptables/firewall hoặc DNS của host gặp sự cố.
- Storage driver, overlay filesystem hoặc mount source bị lỗi/quyền.
- Docker host hết dung lượng, inode, memory hoặc giới hạn tài nguyên.
- Docker daemon bị mất kết nối trong quá trình thao tác.
- OCI runtime không start được process bên trong container.

**Ví dụ port conflict:**

```text
bind: address already in use
port is already allocated
```

Nếu `ports` khai `"127.0.0.1:18080:8000"`, service khác đã bind đúng host IP/port/protocol thì một container mới không thể cùng chiếm cổng đó. Đây là lỗi **tạo endpoint trên Docker host**, không phải lỗi Python code tự động.

### 5.4. Đừng nhầm hai Engine khác nhau

Trên máy có Docker Desktop, Docker context từ xa, CI runner hoặc Docker-in-Docker, hai lệnh dùng context/host khác nhau có thể nhìn thấy **hai tập container và volume khác nhau**. Nếu `docker compose ps` không thấy service vừa tạo, xác nhận:

1. Đang kết nối **đúng Docker daemon/context**?
2. Đang đứng ở **đúng thư mục Compose/file danh sách `-f`**?
3. Đang dùng **đúng project name `-p`/`COMPOSE_PROJECT_NAME`**?

Đổi context/project name có thể khiến database trông như “mất dữ liệu” vì bạn đang nhìn một Engine hoặc named volume khác, không phải volume cũ bị Compose tự xóa.

## 6. Tầng image: lỗi pull, build, architecture và entrypoint

Khi Engine đã hoạt động và Compose model hợp lệ, có thể vẫn **không có image dùng được**.

### 6.1. Registry hoặc tag không tồn tại

Thông báo có thể là:

```text
manifest unknown
not found
repository does not exist
```

Các nguyên nhân thường gặp:

- Sai tên registry/namespace/repository.
- Tag không tồn tại hoặc đã được xóa.
- Digest pin sai.
- Registry private yêu cầu quyền nhưng thông báo được che như `not found`.

Kiểm tra reference trong Compose trước:

```bash
docker compose config --images
docker compose pull api
```

Nếu `pull` thất bại, **đừng tìm stack trace app** ở service chưa được tạo. Xác minh image từ tài liệu publisher, quyền registry, tag/digest và đường truy cập mạng.

### 6.2. Registry authentication hoặc mạng/TLS

Ví dụ:

```text
pull access denied
unauthorized: authentication required
x509: certificate signed by unknown authority
i/o timeout
no such host
```

Không nên gộp các thông báo này thành “image sai”:

| Thông báo | Hướng kiểm tra chính |
| --- | --- |
| `unauthorized` / `denied` | Quyền registry, token hết hạn, repo access policy |
| `manifest unknown` | Tên tag/digest/repository và nền tảng có sẵn |
| `x509 ... unknown authority` | Trust store/CA, proxy TLS, endpoint chính xác |
| `timeout` | DNS, mạng, registry availability, firewall/proxy |
| `no such host` | DNS endpoint/hostname registry |
| `toomanyrequests` / rate limit | Registry quota, xác thực pull, cache/pinning |

**Không gửi Docker login credentials, registry token hoặc URL chứa password vào log hỗ trợ.** Với TLS certificate error, không “sửa” bằng cách vô hiệu hóa xác minh TLS trên registry/daemon production.

### 6.3. Image không có platform phù hợp

Một image có thể chỉ hỗ trợ `linux/amd64` nhưng runner là `linux/arm64`, hoặc ngược lại. Lỗi có thể xuất hiện khi pull/khởi tạo container:

```text
no matching manifest for linux/arm64
exec format error
```

Kiểm tra manifest/platform, nếu công cụ khả dụng:

```bash
docker buildx imagetools inspect docker.io/library/python:3.12-alpine
```

Không tự áp `platform: linux/amd64` để “qua lỗi” mà chưa xem Engine có hỗ trợ emulation và hiệu năng/phạm vi chạy hay không. **Một binary sai kiến trúc** trong image cũng có thể gây `exec format error` ngay cả khi manifest được phân phối.

### 6.4. Lỗi build image của ứng dụng

Với service có `build:`:

```yaml
services:
  api:
    build:
      context: ./backend
      dockerfile: Dockerfile
```

Các lỗi có thể xảy ra ở từng bước Dockerfile: sai build context, thiếu file COPY, dependency registry không truy cập được, `RUN` trả exit code khác 0, Dockerfile syntax sai hoặc thiếu quyền builder.

Dùng:

```bash
docker compose build api
```

và xem **output build** đúng bước bị lỗi. `docker compose logs api` có thể **không có gì** nếu image chưa build thành công và container chưa từng được tạo.

### 6.5. Image có sẵn nhưng process không start

Ví dụ:

```text
exec: "python": executable file not found in $PATH
permission denied
exec format error
```

Khả năng là `command`/`entrypoint` sai, thiếu binary trong image, script không có execute bit hoặc CRLF/shebang sai, quyền user không đọc được tệp, hoặc image/platform không tương thích.

**Phân loại cẩn thận:** lỗi “binary không tồn tại” có thể do Compose **ghi đè sai command**, do **nội dung image**, hoặc do **entrypoint script**. Chúng thường xuất hiện ở ranh giới **container startup**, chưa chắc có log của ứng dụng vì PID 1 chưa chạy.

## 7. Tầng container/process: phân biệt state, health và restart

Mọi phân tích runtime phải tách **process state** khỏi **application health**.

### 7.1. Container có trạng thái nào?

| State/quan sát | Ý nghĩa khái quát | Câu hỏi tiếp theo |
| --- | --- | --- |
| `created` | Container đã được tạo nhưng chưa start thành công | Engine/runtime/start command có lỗi gì? |
| `running` | Process chính đang hoạt động | Ứng dụng có thật sự phục vụ đúng chức năng không? |
| `exited` | Process chính đã kết thúc | Exit code gì? Log gì trước khi thoát? |
| `restarting` | Chính sách restart đang cố đưa process lên lại | Nguyên nhân process chết là gì? |
| `paused` | Container bị tạm dừng | Ai/điều gì pause? |
| Health `starting` | Probe chưa đạt kết luận healthy/unhealthy | Có đang trong start period hoặc chưa đủ lần probe? |
| Health `healthy` | Healthcheck gần đây đã thành công theo cấu hình | Endpoint nghiệp vụ/DB thật có pass không? |
| Health `unhealthy` | Probe thất bại đủ số lần theo cấu hình | Probe sai hay app/dependency thật sự lỗi? |

`docker compose ps -a` hiển thị lifecycle/health nhưng không thay thế việc kiểm tra endpoint nghiệp vụ. **Container `running` nhưng API trả 503** hoàn toàn có thể xảy ra.

### 7.2. Exit code là tín hiệu, không phải chẩn đoán cuối

Các mã thường gặp:

| Exit code / tín hiệu | Gợi ý có thể có | Việc phải xác minh |
| --- | --- | --- |
| `0` | Process/job hoàn thành bình thường | Đây là job một lần hay server nền lẽ ra phải còn chạy? |
| `1` | Lỗi chung do ứng dụng/command trả về | Stack trace, log trước khi exit |
| `126` | Command không thực thi được trong ngữ cảnh shell/runtime | Permission, executable, shebang |
| `127` | Command không tìm thấy theo ngữ cảnh shell | Path, image packages, entrypoint |
| `137` | Process bị SIGKILL; **có thể** do OOM | Kiểm tra `OOMKilled`, host memory, ai đã kill |
| `139` | Thường tương ứng SIGSEGV của process | Native runtime/binary/dependency |

Các mã `126/127/137/139` là **gợi ý quen thuộc**, không phải quy tắc chẩn đoán duy nhất cho mọi image/entrypoint. Đặc biệt, **137 không tự chứng minh OOM**: có thể là kill cưỡng bức hoặc nguyên nhân khác.

### 7.3. Inspect process và health

Lấy container ID bằng Compose:

```bash
docker compose ps -q api
```

Rồi sử dụng ID thực tế:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}'
```

Để xem health state:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{json .State.Health}}'
```

**Cảnh báo:** `.State.Health.Log` có thể chứa **stdout/stderr của healthcheck**, có nguy cơ lộ credential nếu probe được viết sai. Khi chia sẻ báo cáo, chỉ đưa thông tin cần thiết và loại bỏ nội dung nhạy cảm.

### 7.4. Unhealthy không đồng nghĩa PID 1 đã chết

Một healthcheck có thể cố ý trả exit 1 trong khi HTTP server vẫn phục vụ 200. Khi đó:

- Process vẫn `running`.
- Docker health chuyển thành `unhealthy` sau số lần probe thất bại.
- Một số lệnh điều phối có thể coi service chưa ready.
- Chính sách `restart: on-failure` thông thường **không tự restart container chỉ vì health chuyển unhealthy**, nếu PID 1 chưa kết thúc.

Muốn tự phục hồi dựa trên health phải có cơ chế giám sát/điều phối phù hợp; không kỳ vọng Docker Engine tự làm điều đó chỉ vì có `healthcheck:`.

### 7.5. Khác nhau giữa restart và recreate

- `docker compose restart api`: restart **container đã tạo**, không áp dụng chắc chắn môi trường/ports/image/healthcheck mới từ file Compose.
- `docker compose up -d api`: đối chiếu với Compose model, có thể recreate nếu image/config thay đổi.
- `docker compose up -d --force-recreate api`: cố ý tạo lại container ngay cả khi cấu hình không đổi; hữu ích cho lab, có thể gián đoạn service.

Không chạy `down -v` để “sửa healthcheck”: cờ `-v` có thể xóa named volume chứa dữ liệu database.

## 8. Tầng ứng dụng: HTTP, DNS, network, volume và dependency

Một khi image chạy được và process còn sống, lỗi có thể nằm ở hành vi ứng dụng hoặc kết nối các service.

### 8.1. HTTP status nói gì và không nói gì?

| HTTP status / triệu chứng | Diễn giải ban đầu | Cần kiểm tra |
| --- | --- | --- |
| `200` trên `/health` | Probe endpoint pass | Có thể chỉ đo process, chưa đo nghiệp vụ |
| `400` | Request không hợp lệ | Input schema, header, body, client |
| `401/403` | Authentication/authorization | Credential hoặc quyền, không in token |
| `404` | Route không tồn tại | Path, reverse proxy rewrite, URL |
| `500` | App gặp lỗi nội bộ | Stack trace an toàn, dependency, code |
| `502` tại Nginx proxy | Proxy không nhận response hợp lệ từ upstream | API process, service DNS/network, upstream port |
| `503` | Service tạm không đáp ứng theo logic app/proxy | DB/cache/queue health, overload, business gate |
| `504` tại proxy | Upstream không phản hồi trong thời gian chờ | Timeout, latency, network, DB query |
| `connection refused` | Đến host nhưng không có listener phù hợp | Process nghe sai interface/port hoặc app chết |
| `timeout` | Không nhận phản hồi trong thời gian chờ | Firewall, routing, server treo, dependency chậm |
| `no such host` | Không phân giải được hostname | Docker DNS, network membership, tên service |

**502 không có nghĩa chắc chắn Nginx bị lỗi**: Nginx có thể vận hành đúng nhưng upstream API chết. **503 không chắc là Docker Engine lỗi**: có thể API cố ý trả 503 khi DB chưa ready.

### 8.2. localhost trong container là chính container đó

Trong container `api`:

```text
127.0.0.1:8000  -> tiến trình nghe cổng 8000 bên trong api
db:5432         -> PostgreSQL service trên cùng Docker network
cache:6379      -> Redis service trên cùng Docker network
```

Trong container `frontend`, `localhost:8000` **không tự trỏ đến container api**. Muốn gọi API từ container khác, dùng hostname `api` và container port đúng, chẳng hạn `http://api:8000/health`.

Từ **máy host**, nếu Compose publish `127.0.0.1:18080:8000`, người dùng gọi `http://127.0.0.1:18080/health`. Host port 18080 không phải port mà container khác dùng để gọi `api`.

### 8.3. Có network chung chưa?

Nếu service `frontend` và `api` không cùng một Docker network hoặc không có route phù hợp, service DNS/kết nối có thể lỗi dù cả hai container đều healthy riêng lẻ.

Quan sát model:

```bash
docker compose config --quiet
docker compose ps
```

Nếu cần xem network membership bằng inspect, chỉ xem trường network cần thiết từ đúng container thay vì dump toàn bộ environment/secrets:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{json .NetworkSettings.Networks}}'
```

**Không hard-code IP container**, vì IP có thể đổi khi recreate. Dùng tên service hoặc alias được khai đúng và đảm bảo network topology.

### 8.4. Dependency và healthcheck không thay reconnect

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
```

Đây là điều kiện **khởi động**, không phải cam kết rằng DB luôn hoạt động sau khi API start. API phải có timeout, reconnect/retry có giới hạn và xử lý lỗi khi DB chết giữa request.

Tương tự, `db` báo healthy không có nghĩa schema đúng, password app đúng hoặc migration đã hoàn thành. Xác minh theo **hợp đồng nghiệp vụ**: DB login, SQL cần thiết và response của API.

### 8.5. Volume và quyền ghi

Một service có thể chạy/healthy nhưng ghi dữ liệu thất bại vì:

- Named volume được gắn sai target.
- Bind mount source path không tồn tại hoặc sai loại file/thư mục.
- UID/GID hoặc permission không cho phép ghi.
- Filesystem hết dung lượng/inode hoặc bị chuyển read-only.
- Dùng project name khác, khiến container gắn vào **named volume khác**.
- Đổi mount source nhưng chỉ chạy `restart` thay vì recreate.

Phân biệt lỗi **runtime mount** với lỗi **logic ứng dụng**:

- Mount thất bại lúc tạo container → Engine/runtime có thể báo lỗi trước khi process chạy.
- Mount thành công nhưng ứng dụng không có quyền ghi → process có thể báo `PermissionError` và vẫn chạy.
- Mount đúng nhưng dữ liệu “biến mất” sau đổi project name → có thể đang nhìn volume khác.

**Đừng dùng `down -v` để điều tra.** Nó xóa named volume thuộc phạm vi project khi không external; có thể khiến bằng chứng/dữ liệu mất thật.

## 9. Bản đồ công cụ quan sát: dùng cái nào cho câu hỏi nào?

| Công cụ/lệnh | Câu hỏi nó giúp trả lời | Giới hạn chính |
| --- | --- | --- |
| `docker compose version` | Có Compose plugin? | Không xác nhận daemon/image |
| `docker version` | Client có nói chuyện được với Engine? | Không xác nhận Compose model |
| `docker info` | Daemon/context/driver và host có đáp ứng? | Không chứng minh app ready |
| `docker context show` | Đang điều khiển Engine nào? | Không hiển thị mọi biến CI tác động |
| `docker compose config --quiet` | Model có hợp lệ? | Không kéo image, không chạy app |
| `docker compose config --services` | Model có service nào? | Không xác nhận container chạy |
| `docker compose pull api` | Image lấy từ registry có thành công? | Không build/start app |
| `docker compose build api` | Dockerfile/build context/dependency có build được? | Không chứng minh app healthy |
| `docker image inspect IMAGE` | Image local có metadata/platform gì? | Không chứng minh container dùng image đó |
| `docker compose ps -a` | Container/process/health hiện thế nào? | Không cho nguyên nhân sâu |
| `docker compose logs --tail=100 api` | PID 1/app đã in gì? | Không chứa mọi lỗi pull/build/daemon |
| `docker inspect CID` | Exit code, OOMKilled, mounts, health? | Dễ lộ environment/secret metadata nếu dump toàn bộ |
| `docker compose exec api CMD` | Bên trong container đang chạy có gì? | Không dùng được nếu container đã exited |
| `docker compose run --rm probe` | Một bài test end-to-end trong network có pass? | One-off container khác container app chính |
| `docker compose events` | Có event lifecycle/health mới phát sinh? | Không tự dựng lại sự kiện trước khi bắt đầu theo dõi |
| `docker stats --no-stream` | CPU/RAM/IO hiện tại của container? | Ảnh chụp tức thời, không phải lịch sử |
| HTTP cURL/wget | Endpoint có đáp ứng từ góc nhìn cụ thể? | Không tự chỉ ra tầng gốc nếu fail |

### 9.1. Event stream giúp thấy thứ tự sự kiện

Trong terminal quan sát:

```bash
docker compose events
```

Sau đó ở terminal khác thực hiện thao tác trong lab. Events có thể cho biết container `create/start/die` hoặc cập nhật health theo phiên bản/cấu hình Engine/Compose. **Event stream là luồng mới, không phải hệ thống log lịch sử đầy đủ**. Dừng theo dõi bằng cách ngắt lệnh trong terminal.

Docker daemon cũng có `docker events`, nhưng phạm vi có thể là **toàn Engine**. Trên host dùng chung, hãy dùng filter theo label/project khi cần và tránh xuất metadata nhạy cảm của project khác.

### 9.2. Log Compose và log healthcheck khác nguồn

`docker compose logs api` thường thu stdout/stderr của process trong container. Output của healthcheck được Docker lưu trong **health history** và có thể **không hiện cùng chỗ** với stdout app.

Nếu healthcheck fail, ngoài app logs, xem có kiểm soát:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{json .State.Health}}'
```

Không thiết kế healthcheck như:

```yaml
# Ví dụ KHÔNG NÊN DÙNG:
healthcheck:
  test: ["CMD-SHELL", "echo $DB_PASSWORD; exit 0"]
```

Nó vừa không kiểm tra sức khỏe thực, vừa có thể lộ mật khẩu qua cấu hình, output hoặc health history.

## 10. Lab: phân biệt năm loại lỗi bằng một Compose project

Lab có hai service:

- `api`: HTTP server Python, có healthcheck, named volume và bind mount mã nguồn read-only.
- `probe`: Alpine one-off service ở profile `test`, gọi API qua service DNS trên network Compose.

Ta sẽ tạo **một baseline hoạt động đúng**, rồi dùng các file override để lần lượt quan sát:

1. **Lỗi Compose** — field không hợp lệ, bị `config --quiet` từ chối.
2. **Lỗi image** — tham chiếu image giả, `pull` thất bại trước startup.
3. **Lỗi process ứng dụng** — Python thoát ngay với exception, container `exited`.
4. **Lỗi chức năng ứng dụng** — process/healthcheck healthy nhưng endpoint nghiệp vụ trả 503.
5. **Lỗi healthcheck** — API thật vẫn trả HTTP 200 nhưng probe được cấu hình sai, container chuyển `unhealthy`.

**Không tắt Docker daemon để tạo lỗi Engine.** Ta sẽ dùng bộ lệnh nhận diện lỗi Engine ở phần 5 và 13 nếu sự cố thực tế xảy ra.

### 10.1. Cây thư mục

Tạo thư mục `compose-diagnostics-lab`:

```text
compose-diagnostics-lab/
├── app.py
├── compose.yaml
├── compose.invalid.yaml
├── compose.bad-image.yaml
├── compose.crash.yaml
├── compose.business-503.yaml
└── compose.bad-health.yaml
```

Các file override chỉ được áp dụng khi bạn **truyền `-f` tường minh**. Không đặt tên chúng thành `compose.override.yaml`, vì đó là tên có thể được Compose tự tìm trong một số cách khởi chạy.

Chạy mọi lệnh ở **thư mục chứa `compose.yaml`**. Nếu làm trên CI/Docker host dùng chung, đổi project name sang một ID riêng qua `-p` và nhớ dùng cùng ID cho tất cả lệnh để không chạm môi trường người khác.

### 10.2. File app.py — một HTTP server có health và endpoint nghiệp vụ riêng

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA = Path("/data")
FAIL_BUSINESS = os.environ.get("FAIL_BUSINESS", "0") == "1"


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, message):
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        # Log mã trạng thái, không log Authorization hay request body.
        print(f"http-status={status}", flush=True)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, "healthy\n")
            return

        if self.path == "/":
            if FAIL_BUSINESS:
                self.respond(503, "business-unavailable\n")
            else:
                self.respond(200, "hello-compose\n")
            return

        if self.path == "/data":
            try:
                DATA.mkdir(parents=True, exist_ok=True)
                proof = DATA / "proof.txt"
                if not proof.exists():
                    proof.write_text("persisted\n", encoding="utf-8")
                self.respond(200, proof.read_text(encoding="utf-8"))
            except OSError as error:
                print("data-error=" + type(error).__name__, flush=True)
                self.respond(500, "data-write-failed\n")
            return

        self.respond(404, "not-found\n")

    def log_message(self, fmt, *args):
        # Không in đường dẫn chứa query token hoặc HTTP headers.
        pass


print("api-started", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Những chi tiết có chủ đích:**

- `/health` luôn trả HTTP 200 nếu server còn hoạt động. Đây là một **liveness/smoke check giản lược**, không chứng minh nghiệp vụ `/` thành công.
- `/` trả 503 khi `FAIL_BUSINESS=1`, giúp tái hiện **ứng dụng không phục vụ nghiệp vụ nhưng healthcheck vẫn healthy**.
- `/data` ghi/đọc file chứng minh named volume được giữ qua recreate. Đây chỉ là dữ liệu demo, không có transaction hay concurrency requirements.
- API nghe `0.0.0.0:8000` trong container. Không hard-code host port vào Python app.
- Log không in request headers, body hoặc token; trong hệ thống thật cần thêm request ID, structured logs và cơ chế scrub phù hợp.
- Python HTTP server dùng standard library **chỉ cho lab**, không phải server production đã harden.

### 10.3. File compose.yaml — baseline hợp lệ

```yaml
name: compose-diagnostics-lab

services:
  api:
    image: docker.io/library/python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    environment:
      FAIL_BUSINESS: "0"
    volumes:
      - type: bind
        source: ./app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: lab-data
        target: /data
    ports:
      - "127.0.0.1:${HOST_PORT:-18080}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 5
      start_period: 4s
    restart: "no"

  probe:
    image: docker.io/library/alpine:3.20
    profiles: ["test"]
    depends_on:
      api:
        condition: service_healthy
    command:
      - sh
      - -ec
      - "wget -q -O - http://api:8000/ | grep -Fx 'hello-compose'"

volumes:
  lab-data:
```

Tại sao có những trường này?

| Trường | Ý nghĩa chẩn đoán |
| --- | --- |
| `image: python:3.12-alpine` | Có thể kiểm tra image pull, version và runtime Python |
| `command` | Có thể bị override để tạo exception process |
| `FAIL_BUSINESS` | Có thể gây HTTP 503 mà vẫn giữ process sống |
| Bind `./app.py` read-only | Phân biệt lỗi file source/mount và lỗi Python code |
| `lab-data:/data` | Chứng minh dữ liệu không biến mất khi recreate container |
| Host port `127.0.0.1:18080` | Phân biệt host published port với container port 8000 |
| `healthcheck.test` | Đánh giá readiness/liveness theo probe thực |
| `restart: "no"` | Container crash không bị loop restart, dễ quan sát `Exited (1)` |
| `probe` profile test | Smoke test nội bộ bằng service DNS `api:8000` |

Image `alpine:3.20` chứa BusyBox `wget` và `grep` cho phép chạy smoke test mà không cài tool ngoài. Trong môi trường thật, chọn image đã được xác minh nguồn và được cập nhật bảo mật; một tag ví dụ trong bài không phải tuyên bố nó không có CVE.

### 10.4. Khởi động baseline và tạo dấu vết dữ liệu

```bash
docker compose version
docker version
docker compose config --quiet
docker compose up -d --wait api
docker compose ps -a
```

Kỳ vọng container `api` đang `running (healthy)` sau khi healthcheck pass.

Kiểm tra từ host:

```bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/
curl -fsS http://127.0.0.1:18080/data
```

Kết quả tương ứng:

```text
healthy
hello-compose
persisted
```

Ở Windows PowerShell, dùng `curl.exe` nếu `curl` là alias. Nếu host port `18080` bị chiếm, có thể sửa `HOST_PORT` trong shell hoặc file `.env` local, ví dụ `HOST_PORT=18081`, rồi dùng URL host tương ứng; container vẫn nghe cổng 8000.

Kiểm tra từ **container smoke** qua service DNS:

```bash
docker compose run --rm probe
```

Kỳ vọng:

```text
hello-compose
```

Lệnh `run --rm probe` nhắm đích một service thuộc profile `test` mà không cần bật mọi service tùy chọn. `depends_on` chờ API healthy; smoke vẫn có thể thất bại nếu nghiệp vụ trả sai response.

### 10.5. Xem log và trạng thái baseline

```bash
docker compose logs --tail=50 api
docker compose ps -a
docker compose ps -q api
```

Log thường chứa `api-started` và các dòng `http-status=200`. **Log không hiện toàn bộ nội dung health history**; nếu cần, xem `docker inspect .State.Health` có kiểm soát.

Sau khi đã có dữ liệu demo `/data/proof.txt`, bạn có thể **recreate api** và kiểm tra file còn:

```bash
docker compose up -d --force-recreate --wait api
curl -fsS http://127.0.0.1:18080/data
```

Kỳ vọng vẫn là `persisted`. Dữ liệu nằm trong named volume `lab-data`, không phụ thuộc filesystem layer của container API.

## 11. Lỗi thực hành A — Compose model không hợp lệ

Tạo `compose.invalid.yaml`:

```yaml
services:
  api:
    unsupported_diagnostic_flag: true
```

File này **cố ý sai**. Ghép với base:

```bash
docker compose -f compose.yaml -f compose.invalid.yaml config --quiet
```

**Kết quả mong đợi:** lệnh trả non-zero, thông báo tương đương thuộc tính `unsupported_diagnostic_flag` không được phép ở service. Lời văn cụ thể tùy phiên bản Compose.

**Kết luận tầng:** lỗi **Compose schema/model**, vì Compose từ chối cấu hình **trước khi tạo container mới**. Không cần kiểm tra image pull, database hoặc Python stack trace để sửa lỗi này.

**Đừng chạy `up` với overlay này**. Sau phép thử âm tính, quay lại file gốc:

```bash
docker compose config --quiet
docker compose ps -a
```

Model baseline vẫn hợp lệ. Những container đã chạy trước đó **không tự bị xóa** chỉ vì bạn đã gọi `config` với một file override sai.

### 11.1. Liên hệ với các loại lỗi Compose khác

Cùng tầng còn có:

- YAML indent sai, sequence/mapping sai kiểu.
- Dùng tên service không tồn tại trong `depends_on`.
- Profile lọc mất một dependency bắt buộc.
- Nội suy `${VAR:?message}` thiếu biến.
- Lệnh `-f` ghép sai thứ tự, override `command` hoặc `ports` ngoài dự kiến.
- File bind/secret/config có đường dẫn hoặc khai báo không hợp lệ.

**Ranh giới quan trọng:** một số sai đường dẫn/nguồn mount có thể chỉ lộ ra khi **Engine tạo container**, dù `config --quiet` đã PASS. Không suy “config pass = mọi file runtime chắc chắn dùng được”.

## 12. Lỗi thực hành B — image không tồn tại trong registry

Tạo `compose.bad-image.yaml`:

```yaml
services:
  api:
    image: docker.io/library/definitely-not-a-real-diagnostic-image-9f41e:0.0.0
```

Tên image này **cố ý không có thật** để minh họa lỗi. Không dùng overlay này trong deploy.

Kiểm tra model:

```bash
docker compose -f compose.yaml -f compose.bad-image.yaml config --quiet
```

Đây vẫn có thể là **Compose model hợp lệ**. Sau đó thử pull service:

```bash
docker compose -f compose.yaml -f compose.bad-image.yaml pull api
```

**Kỳ vọng nếu registry truy cập được:** pull báo image/repository/tag không tồn tại hoặc manifest unknown, trả non-zero. Nếu mạng hoặc registry auth đang lỗi, thông báo có thể là DNS/TLS/timeout thay vì “not found”. Trong mọi trường hợp, **trước tiên phải phân loại lỗi pull** bằng thông báo thực tế, không giả định chỉ một nguyên nhân.

**Kết luận tầng:** Compose đã đọc được file, Engine/CLI đang cố tải image, nhưng reference không thể được lấy đúng. Đây là **tầng phân phối image/registry**, không phải lỗi logic Python đang chạy.

Vì chỉ gọi `pull` với model khác, thao tác này **không tự recreate API baseline đang chạy**. Quay về reference đúng trong file gốc:

```bash
docker compose config --quiet
docker compose ps -a
```

**Đừng dùng `docker compose up` với file bad-image** để “xem thử sẽ ra sao” trên stack đang có dữ liệu; điều đó có thể khiến Compose cố thay service hiện tại bằng cấu hình không dùng được.

## 13. Lỗi thực hành C — image chạy được nhưng ứng dụng crash

Tạo `compose.crash.yaml`:

```yaml
services:
  api:
    command:
      - python
      - -c
      - "raise RuntimeError('intentional-app-crash')"
```

Ta giữ cùng **image Python hợp lệ**, chỉ đổi command thành một chương trình **cố ý ném exception rồi thoát mã khác 0**.

### 13.1. Áp dụng overlay crash trong lab

```bash
docker compose -f compose.yaml -f compose.crash.yaml config --quiet
docker compose -f compose.yaml -f compose.crash.yaml up -d --force-recreate api
docker compose -f compose.yaml -f compose.crash.yaml ps -a
docker compose -f compose.yaml -f compose.crash.yaml logs --tail=80 api
```

Vì app thoát nhanh, ngay sau `up -d` có thể có một khoảng rất ngắn khi trạng thái chưa kịp cập nhật; xem `ps -a`/logs sau khi process kết thúc.

**Kết quả mong đợi:**

- Compose model vẫn hợp lệ.
- Engine tạo/start được container từ image Python.
- Container chuyển sang **exited với mã 1**.
- Log có traceback Python và `RuntimeError: intentional-app-crash`.

**Kết luận tầng:** lỗi **process/ứng dụng**, không phải registry không có image hoặc Docker Engine không truy cập được.

### 13.2. Phân biệt crash với executable thiếu trong image

Trong ví dụ crash, Python **đã được thực thi** và chính ứng dụng ném exception. Nếu command là `nonexistent-binary`, container có thể không start được hoặc trả lỗi runtime/exit 127 tương ứng, **không có Python traceback**. Hai lỗi khác nhau dù người dùng đều nói “container không chạy”.

### 13.3. Khôi phục về baseline mà không xóa volume

```bash
docker compose config --quiet
docker compose up -d --force-recreate --wait api
docker compose ps -a
curl -fsS http://127.0.0.1:18080/data
```

Sau khi quay lại file gốc, API được recreate với command đúng, healthy và file `/data/proof.txt` vẫn còn. **Không cần `down -v`**.

## 14. Lỗi thực hành D — healthcheck healthy nhưng endpoint nghiệp vụ trả 503

Tạo `compose.business-503.yaml`:

```yaml
services:
  api:
    environment:
      FAIL_BUSINESS: "1"
```

Mô hình override chỉ đổi một environment variable, không thay healthcheck. Vì `/health` trong demo chỉ kiểm tra HTTP process, nó vẫn trả 200; `/` lại trả 503.

### 14.1. Áp dụng và kiểm tra hai endpoint

```bash
docker compose -f compose.yaml -f compose.business-503.yaml config --quiet
docker compose -f compose.yaml -f compose.business-503.yaml up -d --force-recreate --wait api
docker compose -f compose.yaml -f compose.business-503.yaml ps
```

Kiểm tra từ host:

```bash
curl -i http://127.0.0.1:18080/health
curl -i http://127.0.0.1:18080/
```

Kỳ vọng:

```text
GET /health -> HTTP 200, healthy
GET /       -> HTTP 503, business-unavailable
```

Lệnh `docker compose ... ps` có thể vẫn hiển thị API **running (healthy)** vì healthcheck không kiểm tra nghiệp vụ `/`.

Chạy smoke test:

```bash
docker compose -f compose.yaml -f compose.business-503.yaml run --rm probe
```

**Kỳ vọng:** smoke test trả **exit code khác 0**, vì `wget` không nhận trang `hello-compose` từ API trả 503.

**Kết luận tầng:** ứng dụng có **lỗi nghiệp vụ/dịch vụ** dù process và healthcheck vẫn pass. Việc thay Docker Engine hoặc pull Python image không tự sửa cấu hình `FAIL_BUSINESS`.

### 14.2. Liên hệ production

Một API production có thể trả 200 ở `/health` nhưng:

- Endpoint thanh toán trả 503 do payment provider chậm.
- Endpoint đọc dữ liệu trả 500 do migration DB chưa đúng.
- Endpoint ghi dữ liệu trả 403 do token/permission sai.
- API thường chạy ổn nhưng một route trả 404 vì Nginx rewrite sai.

Từ đây thấy lý do cần **nhiều tín hiệu**: liveness, readiness, request success/error rate, latency và integration test nghiệp vụ. Không dùng một probe quá nhẹ để tuyên bố cả hệ thống đúng.

### 14.3. Khôi phục

```bash
docker compose up -d --force-recreate --wait api
docker compose run --rm probe
```

Smoke pass lại với model baseline và không đụng named volume.

## 15. Lỗi thực hành E — healthcheck bị cấu hình sai, app vẫn chạy

Tạo `compose.bad-health.yaml`:

```yaml
services:
  api:
    healthcheck:
      test: ["CMD", "python", "-c", "import sys; sys.exit(1)"]
      interval: 2s
      timeout: 2s
      retries: 2
      start_period: 0s
```

Overlay này **cố ý bắt healthcheck luôn trả exit 1**, nhưng không thay command chạy API. Điều quan trọng là `healthcheck.test` là một thuộc tính **thay thế đặc biệt**, không nối danh sách test cũ và test mới khi ghép Compose.

### 15.1. Áp dụng trong lab

```bash
docker compose -f compose.yaml -f compose.bad-health.yaml config --quiet
docker compose -f compose.yaml -f compose.bad-health.yaml up -d --force-recreate api
docker compose -f compose.yaml -f compose.bad-health.yaml ps -a
docker compose -f compose.yaml -f compose.bad-health.yaml logs --tail=50 api
```

Đợi Docker chạy đủ các lần health probe theo `interval`/`retries`, rồi xem lại `ps -a`. **Kỳ vọng:** process `api` vẫn running, nhưng health chuyển thành `unhealthy`.

Từ host, thử:

```bash
curl -fsS http://127.0.0.1:18080/
curl -fsS http://127.0.0.1:18080/health
```

Hai endpoint **vẫn có thể trả 200**. Đây là một ví dụ **false-negative healthcheck**: phép kiểm tra không đo đúng trạng thái ứng dụng.

### 15.2. Kiểm tra output của healthcheck

Lấy ID thật:

```bash
docker compose -f compose.yaml -f compose.bad-health.yaml ps -q api
```

Rồi:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{json .State.Health}}'
```

Dữ liệu health thường ghi exit code của lần probe và output (nếu có). Lab dùng `sys.exit(1)` nên không in secret. Trên project thật, đừng chia sẻ output health chưa được rà soát.

### 15.3. Vì sao container không tự restart?

Vì trong lab, **PID 1 vẫn chạy**. `restart: "no"` không restart; nhưng ngay cả khi đổi sang nhiều restart policies khác, **chuyển `unhealthy` không tự làm PID 1 thoát** và không tự bảo đảm Engine restart container chỉ vì probe fail.

Nếu cần chính sách tự phục hồi theo health, phải có hệ thống quan sát/điều phối riêng, không dùng restart policy như một phép thay cho health action.

### 15.4. Khôi phục healthcheck thật

```bash
docker compose up -d --force-recreate --wait api
docker compose ps -a
docker compose run --rm probe
```

Kết quả mong đợi: API healthy, smoke PASS. Khi sửa healthcheck trong Compose, **chỉ `restart` không phải cách chắc chắn áp cấu hình mới**; dùng `up` để Compose recreate nếu cần.

## 16. Bảng quyết định tổng hợp cho năm lỗi trong lab

| Tình huống | `config --quiet` | Engine | Image | Container/process | HTTP / smoke | Tầng cần sửa |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | PASS | Kết nối được | Pull/start được | Running, healthy | 200, PASS | Không lỗi |
| Overlay `invalid` | **FAIL** | Không liên quan phép thử | Không cần pull | Container cũ không tự thay | Baseline có thể còn chạy | Compose model |
| Overlay `bad-image`, chỉ `pull` | PASS | Có thể kết nối | **Pull FAIL** | Baseline không tự recreate | Baseline có thể còn chạy | Registry/image reference |
| Overlay `crash` | PASS | Tạo container được | Python image hợp lệ | **Exited (1)** | Không phục vụ HTTP mới | Process/app |
| Overlay `business-503` | PASS | Hoạt động | Image hợp lệ | Running, healthy | **/health=200, /=503, smoke FAIL** | Logic nghiệp vụ/app |
| Overlay `bad-health` | PASS | Hoạt động | Image hợp lệ | Running, **unhealthy** | **/=200**; probe Compose bị lỗi | Healthcheck configuration |

**Quan trọng:** bảng mô tả kết quả mong đợi trên lab khi các bước đã được thực hiện theo hướng dẫn. Nếu Docker host có sự cố độc lập (daemon mất kết nối, cổng bị chiếm, registry không truy cập được), có thể xuất hiện lỗi ở **tầng khác** trước khi tới được kết quả dự kiến. Khi đó, quay về **quy trình phân tầng** thay vì ép kết quả phải giống bảng.

### 16.1. Nhận diện lỗi Engine bằng tín hiệu nào?

Lab không tắt daemon, nên lỗi Engine được **nhận diện từ các lỗi thật**:

- `docker info` và `docker version` không nói chuyện được với server.
- Docker context hoặc `DOCKER_HOST` trỏ sai.
- Socket/pipe permission denied.
- `up` thất bại lúc tạo network/mount/bind host port.
- Engine báo không đủ tài nguyên hoặc OCI runtime không tạo được task.

Một lệnh `config --quiet` có thể vẫn PASS khi daemon đang lỗi, vì nó không cần chạy ứng dụng. Đó là **dấu hiệu giúp tách tầng**, không phải mâu thuẫn.

## 17. Recovery và cleanup an toàn khi đã gây lỗi có chủ đích

Sau tất cả các bài thử, dùng **file gốc duy nhất** và xác minh môi trường:

```bash
docker compose config --quiet
docker compose up -d --force-recreate --wait api
docker compose ps -a
docker compose run --rm probe
curl -fsS http://127.0.0.1:18080/data
```

Kỳ vọng:

```text
hello-compose
persisted
```

Lệnh `probe` in `hello-compose`; `/data` trả `persisted`. Container API có thể được tạo lại nhiều lần, nhưng named volume `lab-data` vẫn giữ file.

### 17.1. Phân biệt dừng, gỡ và xóa dữ liệu

| Lệnh | Tác động chính | Có xóa named volume không? |
| --- | --- | --- |
| `docker compose stop` | Dừng container, giữ để `start` lại | Không |
| `docker compose start` | Start container hiện có | Không |
| `docker compose restart api` | Restart container hiện có, giữ cấu hình tạo container | Không |
| `docker compose up -d api` | Đối chiếu model, recreate nếu cần | Không mặc định |
| `docker compose down` | Xóa container/network thuộc project | **Không** xóa named volume theo mặc định |
| `docker compose down -v` | Xóa container/network và volume thuộc phạm vi của lệnh | **Có thể xóa** named/anonymous volume, nguy hiểm cho dữ liệu |

Dọn container/network khi đã xong:

```bash
docker compose down
```

Named volume `lab-data` vẫn có thể tồn tại. **Không dùng `down -v` như lệnh sửa sự cố**. Chỉ khi có quyền sở hữu dữ liệu lab và thật sự muốn reset:

```bash
# Chỉ dùng cho lab hoàn toàn disposable; kiểm tra project trước.
docker compose down -v
```

Với stack PostgreSQL/Redis/RabbitMQ thật, việc xóa volume có thể làm mất dữ liệu bền vững và bằng chứng điều tra. Trước khi thao tác phá dữ liệu, xác nhận project name, các volume thực tế, backup và phạm vi ảnh hưởng.

### 17.2. Nếu bạn đã đổi project name

Khi lab đang dùng project `compose-diagnostics-lab` nhưng bạn chuyển sang `-p other-test`, Compose có thể tạo **stack và named volume mới**. Khi gọi `down` không kèm `-p`, bạn có thể dọn **khác project** với project đang chứa container lỗi.

Đối với CI, nên thống nhất:

```bash
docker compose -p ci-run-123 config --quiet
docker compose -p ci-run-123 up -d --wait api
docker compose -p ci-run-123 run --rm probe
docker compose -p ci-run-123 down
```

Project ID phải **duy nhất cho từng CI job chạy song song** nhưng **ổn định trong mọi bước cùng job**. Project name không giải quyết xung đột host port cố định; CI thường nên tránh publish port khi test runner chỉ gọi service DNS nội bộ.

## 18. Runbook chẩn đoán stack nhiều service

Trong một ứng dụng thực tế, bạn thường có `frontend`, `api`, `db`, `cache`, `queue` và `worker`. Áp dụng cùng nguyên tắc, nhưng phải kiểm tra **đường đi request**.

```mermaid
flowchart LR
    H["Host/browser"] -->|"published port"| F["frontend"]
    F -->|"api:8000"| A["api"]
    A -->|"db:5432"| D[("PostgreSQL")]
    A -->|"cache:6379"| C[("Redis")]
    A -->|"queue:5672"| Q[["RabbitMQ"]]
    Q --> W["worker"]
    W --> D
```

### 18.1. Ví dụ: frontend 502 nhưng API container running

Tầng nào?

- **Không đủ bằng chứng** để kết luận lỗi frontend hay API.
- Kiểm tra `frontend` có proxy đến đúng `api:8000` không.
- API có listen trên `0.0.0.0:8000` hay chỉ `127.0.0.1` bên trong container?
- Frontend và API có cùng Docker network không?
- API vừa recreate và reverse proxy giữ upstream IP cũ không?
- API có đang `unhealthy` hoặc vừa crash liên tục không?

Lệnh tham khảo:

```bash
docker compose ps -a
docker compose logs --tail=100 frontend api
docker compose config --quiet
```

Nếu proxy trả 502 vì upstream API chết, sửa API/root cause rồi mới đánh giá có cần reload proxy. Không xóa volume DB để sửa 502.

### 18.2. Ví dụ: API 503 sau khi PostgreSQL restart

Đây có thể là **application/dependency issue**:

- PostgreSQL có `running/healthy` không?
- API có dùng `db:5432` hay nhầm `localhost:5432`?
- DB credentials và role có đúng không?
- Connection pool của API có reconnect sau khi DB khởi động lại không?
- Migration/schema có tương thích không?

`depends_on: service_healthy` chỉ hỗ trợ **lúc điều phối startup**. Nếu DB chết sau đó, Compose không tự chữa connection pool trong app. Retry/backoff có giới hạn và handling lỗi phải nằm ở ứng dụng.

### 18.3. Ví dụ: worker `Exited (0)`

Không phải cứ `exited` là lỗi. Nếu worker là **job ngắn** như migration hoặc test runner, `Exited (0)` có thể có nghĩa **hoàn thành thành công**. Nếu worker là consumer nền chạy vô hạn, exit 0 ngoài ý muốn cũng có thể khiến queue backlog tăng; cần kiểm tra thiết kế tiến trình và restart policy phù hợp.

### 18.4. Ví dụ: dữ liệu “mất” sau `up`

Trước khi tuyên bố database bị xóa:

1. Có đổi Compose project name không?
2. Đang dùng đúng Docker context/daemon không?
3. Mount trong container có cùng `Source`/`Destination` không?
4. `down -v` hoặc external cleanup từng được chạy không?
5. PostgreSQL init script có đang chạy trên một **volume mới trống** không?

Một named volume khác có thể khiến database trông như vừa khởi tạo, trong khi volume cũ vẫn còn ở Engine trước đó. Điều tra ownership và backup trước khi xóa bất kỳ volume nào.

## 19. Tổng hợp lỗi thường gặp theo “tín hiệu đầu tiên”

| Tín hiệu đầu tiên | Tầng nghi ngờ ban đầu | Không nên làm vội | Bước kiểm tra tiếp |
| --- | --- | --- | --- |
| `compose: command not found` | CLI/plugin chưa có hoặc PATH | Sửa DB volume | `docker compose version`, cài plugin theo quy trình |
| `additional property not allowed` | Compose schema | Restart daemon | `config --quiet`, sửa field/indent |
| `variable is required` | Compose interpolation | Pull tất cả image | Xác nhận shell/.env/--env-file |
| `service depends on undefined service` | Compose model/profile | Dùng `--no-deps` vô điều kiện | Kiểm tra service name/profile |
| `Cannot connect to Docker daemon` | Engine/context | Xóa containers/volumes | `docker info`, context, daemon |
| `permission denied ... docker.sock` | Engine access | `chmod 666` Docker socket | Quyền theo chính sách máy |
| `manifest unknown` | Image reference/registry | Debug Python app | Kiểm tra repository, tag, digest |
| `unauthorized: authentication required` | Registry auth | In token ra logs | Kiểm tra quyền registry an toàn |
| `x509 certificate error` | Registry TLS trust | Tắt TLS verification | Xác minh CA/proxy và endpoint |
| `no matching manifest` | Image platform | Sửa code HTTP | Inspect multi-platform manifest |
| Dockerfile `COPY failed` | Build context/path | Dùng `down -v` | Dockerfile, `build.context`, file tồn tại |
| `exec: ... not found` | Image/entrypoint/start command | Dùng `privileged` | PATH/binary/entrypoint |
| Container `Exited (1)` | App command/runtime | Xóa named volume | `logs`, inspect exit code |
| Container `Exited (137)` | SIGKILL, có thể OOM | Kết luận ngay là OOM | Inspect `OOMKilled`, memory/host events |
| Container `running (unhealthy)` | Healthcheck/app/dependency | Cho rằng Engine đã chết | Inspect health history, chạy probe |
| `bind: address already in use` | Host port binding | Đổi database password | Xem `ports`, process/container đang chiếm |
| Internal `no such host` | Network/service DNS | Đổi image tag | Shared networks, đúng service name |
| Host cURL fail, internal probe PASS | Published port/host route | Restart DB | Host bind/firewall/port/proxy |
| HTTP 404 | App route/proxy rewrite | Thay Docker Engine | Kiểm tra URL/router |
| HTTP 502 | Proxy/upstream | Xóa volume | Proxy logs, upstream DNS/port |
| HTTP 503 | App/dependency/overload | Pull image mù quáng | App logs, DB/cache/queue readiness |
| Data permission denied | Mount/UID/GID hoặc app | Chạy privileged | Inspect mount/quyền, user process |
| DB trống sau đổi `-p` | Project/volume identity | `down -v` | Project name và volume sources |
| Smoke test fail, health healthy | Health không bao phủ nghiệp vụ | Tắt smoke test | Kiểm tra endpoint/test assertion |

**Phải kiểm chứng giả thuyết.** Một thông báo có thể xuất hiện ở nhiều tầng; bảng chỉ chỉ ra nơi **nên điều tra đầu tiên**.

## 20. Quan sát có cấu trúc và an toàn thông tin

Một hệ thống chẩn đoán tốt không phụ thuộc vào việc mở một terminal và đọc vô hạn logs.

### 20.1. Tối thiểu nên có trong application logs

- Timestamp kèm múi giờ.
- Service/instance identity không nhạy cảm.
- Mã sự kiện hoặc request ID không dự đoán từ credential.
- HTTP status/latency hoặc loại lỗi.
- Dependency liên quan ở mức tên service, không kèm password.
- Exit reason hoặc correlation ID cho job bất đồng bộ.

Nếu có structured logs (JSON), các trường này giúp lọc theo request/service/time. Nhưng structured log vẫn có thể chứa dữ liệu nhạy cảm nếu ứng dụng ghi payload/headers nguyên văn.

### 20.2. Phân biệt logs, metrics và traces

| Tín hiệu | Ví dụ | Công dụng |
| --- | --- | --- |
| **Logs** | `http-status=503`, exception class | Điều tra một lần lỗi cụ thể |
| **Metrics** | Error rate, request latency, container RSS, queue depth | Phát hiện xu hướng, saturation |
| **Traces** | Browser → proxy → API → DB | Xác định bước nào chậm/lỗi trong request xuyên service |
| **Healthcheck** | `healthy/unhealthy` | Tín hiệu readiness/liveness đã thiết kế |
| **Events** | Container create/start/die/health transition | Liên hệ sự kiện lifecycle với thời điểm lỗi |

Không dùng `docker compose logs` thay cho dashboard metrics nếu muốn phát hiện CPU tăng dần hoặc P95 latency. Không dùng một metric error rate để khẳng định mọi request đều thành công.

### 20.3. Healthcheck nên nhẹ, không tiết lộ bí mật

Đối với healthcheck trong Compose:

- Dùng **container port nội bộ** và công cụ thực sự có trong image.
- Đặt `interval`, `timeout`, `retries`, `start_period` phù hợp với thời gian khởi động.
- Không làm migration, xoá dữ liệu hoặc gửi giao dịch nghiệp vụ trong mỗi probe.
- Không in secret hay full connection string ra health output.
- Phân biệt probe để quyết định readiness với smoke/integration test sâu hơn.
- Ghi nhận giới hạn: một healthcheck pass không thay SLA cho API hoặc DB.

### 20.4. Khi hỗ trợ người khác, chỉ gửi thông tin cần thiết

**Có thể chia sẻ sau khi rà soát:** lệnh không chứa credential, status, exit code, tên service, phiên bản công cụ, loại lỗi, các dòng log được scrub.

**Không gửi nguyên văn:** `.env`, `docker compose config` đầy đủ có nội suy secret, `docker inspect` đầy đủ chứa environment, HTTP Authorization header, database connection URL có password, private keys, data dump của người dùng.

Nếu credential thực tế đã bị đưa vào kênh không kiểm soát, cần **đánh giá lộ lọt và thu hồi/rotation ở hệ thống authority**, không chỉ xóa dòng log hiển thị.

## 21. Bài tập tự kiểm tra và đáp án

**Câu 1.** `docker compose config --quiet` báo không có thuộc tính `mystery_flag`. Đây là lỗi tầng nào?

**Đáp án:** Compose model/schema. Sửa YAML theo Compose Specification; chưa có bằng chứng Engine hay ứng dụng lỗi.

**Câu 2.** `docker compose config --quiet` PASS nhưng `docker info` báo không kết nối daemon. Có mâu thuẫn không?

**Đáp án:** Không. Compose có thể kiểm tra model mà không cần tạo container; Engine không truy cập được là lỗi tầng riêng.

**Câu 3.** `docker compose pull api` báo `manifest unknown`. Vì sao không nên xem `docker compose logs api` là cách đầu tiên để tìm nguyên nhân?

**Đáp án:** Pull thất bại trước khi image mới được tạo/chạy; có thể chưa có container mới để sinh application log. Cần kiểm tra registry/repository/tag/digest và quyền.

**Câu 4.** Vì sao `pull access denied` không nhất thiết là tag không tồn tại?

**Đáp án:** Nó có thể là quyền registry, private repo hoặc authentication. Cần đọc lỗi cụ thể và xác nhận nguồn/quyền an toàn.

**Câu 5.** Container API có trạng thái `running` nhưng HTTP 503. Docker Engine có bắt buộc bị lỗi không?

**Đáp án:** Không. PID 1 vẫn hoạt động; ứng dụng hoặc dependency nghiệp vụ có thể trả 503.

**Câu 6.** Container `unhealthy` có chắc process đã thoát không?

**Đáp án:** Không. Process có thể vẫn running trong khi healthcheck liên tục trả non-zero.

**Câu 7.** `restart: on-failure` có tự restart một container đang chạy nhưng healthcheck unhealthy không?

**Đáp án:** Không theo chính sách restart thông thường: nó phản ứng với việc process thoát theo điều kiện, không tự coi healthcheck fail là process exit.

**Câu 8.** Vì sao exit code 137 không đủ để kết luận OOM?

**Đáp án:** Nó thường gợi ý SIGKILL, có thể do OOM hoặc kill cưỡng bức lý do khác. Cần xem `OOMKilled`, log và sự kiện host.

**Câu 9.** Từ container frontend gọi `http://localhost:8000/health` để truy cập service api có đúng không?

**Đáp án:** Không mặc định. `localhost` trong frontend là chính frontend; cần dùng `http://api:8000/health` nếu hai service chia sẻ Docker network phù hợp.

**Câu 10.** Host port `18080` đã được publish tới container port `8000`. Container khác gọi API bằng cổng nào?

**Đáp án:** Dùng `api:8000` trên Docker network, không cần qua host port 18080.

**Câu 11.** `docker compose logs api` không có lỗi nhưng Docker healthcheck fail. Nên xem thêm đâu?

**Đáp án:** Health history trong `docker inspect .State.Health`, kiểm tra command/test và chạy probe phù hợp; stdout của healthcheck không nhất thiết nằm trong app logs.

**Câu 12.** Sau `docker compose restart api`, environment mới trong YAML có chắc được áp dụng không?

**Đáp án:** Không. Restart container hiện tại không bảo đảm thay định nghĩa container. Dùng `docker compose up -d api` để đối chiếu/recreate nếu cần.

**Câu 13.** `docker compose config --quiet` PASS và image pull PASS; có chứng minh mount file `./app.py` chắc chắn thành công không?

**Đáp án:** Không. File source/permission/mount type có thể chỉ phát hiện lúc Engine tạo container; phải quan sát `up` và trạng thái/runtime.

**Câu 14.** Khi Nginx trả 502 cho `/api`, có thể chỉ sửa Nginx rồi kết luận không cần xem API không?

**Đáp án:** Không. 502 có thể do upstream API đang chết, sai service DNS, network, port hoặc Nginx proxy config. Cần theo request path.

**Câu 15.** Một migration job kết thúc `Exited (0)`, có nhất thiết là sự cố không?

**Đáp án:** Không. Job một lần thường kết thúc thành công với exit code 0. Phải đối chiếu mục đích của service.

**Câu 16.** API đã được recreate nhưng bảng dữ liệu trống; trước khi chạy `down -v` nên kiểm tra gì?

**Đáp án:** Project name, Docker context/Engine, volume source/mount và database initialization; có thể đang dùng một named volume mới, không phải dữ liệu cũ đã mất.

**Câu 17.** Vì sao bài lab `business-503` có thể hiện healthy nhưng smoke test fail?

**Đáp án:** Healthcheck chỉ gọi `/health` luôn 200, còn endpoint nghiệp vụ `/` cố ý trả 503. Smoke test kiểm tra đúng response nghiệp vụ.

**Câu 18.** Vì sao bài lab `bad-health` có thể unhealthy nhưng cURL đến `/` vẫn 200?

**Đáp án:** Healthcheck được override thành lệnh luôn exit 1; process HTTP vẫn chạy và phục vụ bình thường. Đây là false-negative healthcheck.

**Câu 19.** Lệnh `docker compose events` có cho bạn đầy đủ lịch sử sự cố từ hôm trước không?

**Đáp án:** Không. Nó theo dõi event stream từ thời điểm bạn bắt đầu quan sát (theo cơ chế công cụ), không thay một hệ thống lưu trữ logs/events lâu dài.

**Câu 20.** Vì sao không nên gửi toàn bộ `docker inspect` để nhờ hỗ trợ?

**Đáp án:** Nó có thể chứa environment variables, mount paths, metadata và health output nhạy cảm. Chỉ trích xuất các trường cần thiết sau khi scrub.

**Câu 21.** Vì sao thay Docker image có thể không xử lý được một API 403?

**Đáp án:** 403 thường liên quan authorization/chính sách ứng dụng hoặc proxy; phải xác nhận credentials/permissions trước. Không suy rằng mọi HTTP lỗi đều do image cũ.

**Câu 22.** Khi cần khôi phục lab sau lỗi crash hoặc healthcheck, dùng lệnh nào thay vì `down -v`?

**Đáp án:** Quay về cấu hình base rồi chạy `docker compose up -d --force-recreate --wait api` và `docker compose run --rm probe`; named volume được giữ.

## 22. Checklist trước khi kết luận nguyên nhân gốc

### Kiểm tra lớp cấu hình và runtime

- [ ] Xác nhận đúng thư mục Compose, danh sách `-f`, project name và profile đang dùng.
- [ ] `docker compose version` và `docker version` thành công theo phạm vi cần thiết.
- [ ] `docker info` xác nhận daemon hoặc đã chỉ rõ lý do không kết nối.
- [ ] `docker context show` phù hợp với Engine/runner mong đợi.
- [ ] `docker compose config --quiet` đã được chạy với **đúng model thực tế**.
- [ ] Nếu có overlay, tôi đã kiểm tra giá trị cuối của `command`, `environment`, `ports`, `volumes` và `healthcheck` bằng cách an toàn.
- [ ] Tôi phân biệt lỗi Compose model với lỗi mount/path chỉ xuất hiện lúc Engine create.

### Kiểm tra image và container

- [ ] Đã xác minh registry/namespace/tag/digest từ nguồn đáng tin cậy.
- [ ] Nếu `pull/build` fail, đã đọc đúng log của bước đó, không chỉ `docker compose logs`.
- [ ] Nếu báo lỗi architecture, đã kiểm tra manifest/platform thay vì đoán.
- [ ] Nếu container exited, đã kiểm tra exit code và logs gần thời điểm thoát.
- [ ] Nếu exit 137, đã kiểm tra `OOMKilled` và tín hiệu kill khác.
- [ ] Nếu unhealthy, đã xem health history/command và xác nhận tool probe tồn tại trong image.
- [ ] Tôi không nhầm `restart` với việc áp image/config mới; dùng `up` khi cần recreate.

### Kiểm tra ứng dụng, dữ liệu và bảo mật

- [ ] Endpoint kiểm thử từ host dùng đúng published port; nội bộ dùng đúng service DNS/container port.
- [ ] Những service cần giao tiếp có network chung.
- [ ] Đã phân biệt HTTP 502 proxy với 503/500 từ app/dependency.
- [ ] Healthcheck pass không được xem là thay thế integration test.
- [ ] Lỗi dependency sau startup được kiểm tra bằng log/timeout/retry, không dựa riêng vào `depends_on`.
- [ ] Tôi đã xác minh project name và named volume trước khi nghi dữ liệu biến mất.
- [ ] Không dùng `down -v`, `docker system prune` hay `volume prune` chỉ để “thử sửa lỗi”.
- [ ] Không paste secrets, full environment, Docker inspect hoặc request payload nhạy cảm vào ticket.
- [ ] Đã ghi lại giả thuyết, bằng chứng phản biện và một hành động sửa đúng tầng.
- [ ] Sau sửa, đã chạy lại `config`, startup, health và smoke/integration test.

## 23. Tổng kết

- **Lỗi Compose** nằm ở mô hình: YAML, schema, biến nội suy, ghép file, service/profile/dependency. Bắt đầu với `docker compose config --quiet`.
- **Lỗi Docker Engine** liên quan daemon, context, socket/quyền, network/storage driver và tài nguyên host. Bắt đầu với `docker version`, `docker info`, `docker context show`.
- **Lỗi image** liên quan registry, tag/digest, auth/TLS, build context, CPU/OS platform và executable/entrypoint. Bắt đầu với `pull/build` cùng output lỗi thực tế.
- **Lỗi ứng dụng/process** liên quan command, exit code, healthcheck, DNS/network, DB/cache/queue và HTTP logic. Bắt đầu với `ps -a`, `logs`, inspect có chọn lọc và test endpoint.
- **Running ≠ healthy ≠ nghiệp vụ đúng**; ngược lại, unhealthy có thể là lỗi probe chứ không phải HTTP server đã chết.
- **Exit code chỉ là tín hiệu:** 137 có thể do OOM nhưng phải kiểm tra `OOMKilled`; 0 của job một lần có thể là thành công.
- **Host port khác container port**, và `localhost` trong container khác không phải địa chỉ API. Dùng đúng service name/network.
- **Healthcheck khác integration test** và không tự kích hoạt restart khi container vẫn running. `depends_on: service_healthy` chỉ điều phối startup, không thay retry/reconnect.
- **Logs, metrics, traces, health và events** bổ sung nhau. Chỉ chia sẻ dữ liệu chẩn đoán đã được rà soát để tránh lộ secrets.
- **Khôi phục đúng tầng, giữ dữ liệu:** dùng Compose `up`/recreate đúng service khi cần; không dùng `down -v` để chữa nhầm lỗi image, Engine hoặc ứng dụng.

### Tài liệu chính thức để đọc thêm

- [Docker Docs — Docker Compose CLI](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker compose events](https://docs.docker.com/reference/cli/docker/compose/events/)
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/)
- [Docker Docs — Compose services and healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Persisting data with volumes](https://docs.docker.com/engine/storage/volumes/)

Kỹ năng chẩn đoán quan trọng nhất với Docker Compose là **không sửa tất cả cùng lúc**. Hãy xác định **bước đầu tiên bị lỗi**, thu bằng chứng ở đúng tầng, thử một giả thuyết có thể kiểm chứng rồi chạy lại các phép thử từ config đến nghiệp vụ. Cách làm này giúp xử lý nhanh hơn các sự cố multi-container, giữ nguyên dữ liệu cần bảo vệ và tạo ra một runbook có thể tái sử dụng cho cả máy phát triển lẫn CI.
