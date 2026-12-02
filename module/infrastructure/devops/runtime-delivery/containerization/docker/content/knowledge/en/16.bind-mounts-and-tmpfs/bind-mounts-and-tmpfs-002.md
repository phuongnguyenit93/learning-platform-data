# Đường dẫn nguồn được hiểu trên máy chạy daemon

Một lập trình viên chạy `docker run -v /home/me/project:/app ...` từ laptop, thấy thư mục `/app` trống khi container chạy trên máy chủ từ xa và kết luận Docker đã “không gửi source code”. Thực tế, **bind mount không tải thư mục từ máy chạy Docker CLI sang máy chạy container**. Đường dẫn nguồn (`source`/`src`) của bind mount được diễn giải trên **máy chạy Docker daemon (Docker Engine)** hoặc trên filesystem mà daemon có thể truy cập theo cơ chế của nền tảng. Nếu Docker CLI nói chuyện với daemon ở máy khác, một đường dẫn có thật trên laptop không nhất thiết tồn tại ở máy chủ đó.

Đây là nguyên lý trung tâm của bài học thuộc chương **Bind mount và tmpfs** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nắm đúng ranh giới giữa CLI, Docker Engine, container và filesystem host giúp cấu hình bind mount cho ứng dụng, Docker Compose và môi trường CI/CD chính xác hơn; đồng thời tránh mount nhầm dữ liệu, giảm rủi ro bảo mật, xử lý lỗi triển khai và phân biệt lưu trữ bền vững với tmpfs. Ví dụ chủ yếu áp dụng cho Linux containers; Docker Desktop có cơ chế chia sẻ file cần xem xét riêng.

## 1. Ba vị trí có thể là ba máy hoặc ba filesystem khác nhau

Trong lệnh:

```bash
docker run --rm \
  --mount type=bind,src=/srv/app/config,dst=/etc/app/config,readonly \
  alpine:3.21 ls /etc/app/config
```

cần phân biệt ba thực thể:

1. **Docker CLI:** chương trình `docker` mà người dùng gõ trong terminal. Nó đọc tham số lệnh và gửi yêu cầu tới Docker Engine.
2. **Docker daemon/Engine:** dịch vụ nhận yêu cầu, tạo container và thực hiện mount. Nó hoạt động trong một môi trường filesystem cụ thể.
3. **Container:** tiến trình và môi trường filesystem riêng; thấy đường dẫn **đích** `/etc/app/config` sau khi mount.

```mermaid
flowchart LR
    C["Máy A: Docker CLI"] -->|"Yêu cầu tạo container: src=/srv/app/config"| D["Máy B: Docker daemon"]
    D -->|"Đọc source trên filesystem máy B"| S["/srv/app/config trên máy B"]
    S -->|"Bind mount"| T["Container: /etc/app/config"]
    L["/srv/app/config trên máy A"] -. "Không tự đồng bộ qua CLI" .-> S
```

Nếu CLI và daemon đều ở cùng một máy Linux, nguồn `/srv/app/config` thuộc chính máy đó, nên sự khác biệt khó nhận thấy. Nếu daemon ở máy khác, nguồn **không được tự động lấy từ máy đang gõ lệnh**.

### Phân biệt `source` với `target`

| Vị trí | Ý nghĩa | Bên nào quyết định? |
| --- | --- | --- |
| `src=/srv/app/config` | Đường dẫn dữ liệu **nguồn của bind mount** | Daemon truy cập trên host của Engine hoặc qua lớp chia sẻ file được hỗ trợ |
| `dst=/etc/app/config` | Đường dẫn **đích trong container** | Engine gắn nguồn vào mount namespace của container |
| Dockerfile `WORKDIR /app` | Thư mục làm việc của bước build/runtime | Không phải nguồn bind mount của host |
| `docker build .` | `.` là đường dẫn **build context** | Docker CLI/builder dùng cơ chế gửi hoặc cấp dữ liệu build; khác bind mount |
| `docker cp ./a CONTAINER:/a` | Sao chép file qua Docker API | Là thao tác copy, không tạo mount liên tục |

**Quy tắc quan trọng:** cùng một chuỗi `/srv/app/config` trên hai máy không có nghĩa đó là cùng dữ liệu. Muốn kiểm tra, phải biết daemon thực sự đang ở đâu và đường dẫn nguồn thuộc filesystem nào.

## 2. Bind mount không phải file upload qua Docker CLI

Lệnh bind mount truyền một **khai báo nguồn và đích** tới Engine. Nó không đóng gói toàn bộ source như build context; nó cũng không biến file trên laptop thành dữ liệu mới trên remote host.

Ví dụ:

```bash
# Máy A có thư mục /home/alice/project
docker --context remote-dev run --rm \
  --mount type=bind,src=/home/alice/project,dst=/workspace \
  alpine:3.21 ls /workspace
```

Lệnh chỉ thành công đúng ý nếu **Engine được chọn bởi context `remote-dev`** có thể truy cập đúng `/home/alice/project` trong môi trường filesystem của nó. Một thư mục chỉ tồn tại trên máy A không đáp ứng điều kiện đó.

Nếu máy B không có nguồn, `--mount type=bind` thường báo lỗi kiểu:

```text
invalid mount config for type "bind":
bind source path does not exist
```

Nếu máy B có một thư mục cùng đường dẫn nhưng nội dung khác, mount **có thể thành công nhưng đưa nhầm dữ liệu của máy B** vào container. Đây là trường hợp nguy hiểm hơn lỗi “không thấy file”, vì ứng dụng có thể đọc hoặc ghi nhầm thông tin.

### Phân biệt với `docker build`

Khi chạy:

```bash
docker build -t demo:dev .
```

dấu `.` chỉ **build context**: builder có thể nhận dữ liệu source được CLI cung cấp theo cơ chế BuildKit. Nhưng sau khi image đã tạo, chạy:

```bash
docker run --mount type=bind,src=/home/alice/project,dst=/workspace demo:dev
```

**không** tái sử dụng cơ chế truyền build context. Image đã được đóng gói và bind mount là một cấu hình filesystem lúc tạo container, với nguồn do daemon truy cập.

Lưu ý đặc biệt: những chỉ thị `RUN --mount=type=bind` trong Dockerfile (BuildKit) liên quan tới **nguồn build context, stage hoặc named context** theo cú pháp build; đây **không phải** cùng cơ chế với bind mount host path của `docker run`. Luôn xác định câu lệnh đang ở **build time** hay **runtime**.

## 3. Kiểm tra Docker CLI đang nói chuyện với daemon nào

Một máy có thể có nhiều **Docker contexts**, mỗi context trỏ tới một Engine khác nhau. Ngoài ra môi trường dòng lệnh cũng có thể chỉ định endpoint Docker thông qua `DOCKER_HOST`, các tùy chọn CLI hoặc cấu hình tích hợp.

Các lệnh quan sát:

```bash
docker context ls
docker context show
docker version
docker info
```

Nếu muốn xem một context đã cấu hình:

```bash
docker context inspect remote-dev
```

Tên `remote-dev` chỉ là ví dụ; trên máy thật phải thay bằng context tồn tại. Output của `context inspect` có thể chứa thông tin endpoint và đường dẫn tới dữ liệu chứng thực; không chia sẻ nguyên văn lên log công khai mà chưa xem xét dữ liệu nhạy cảm.

Một cách chỉ định Engine cho **một lệnh** là:

```bash
docker --context remote-dev ps
```

Điểm cần nhớ:

- `docker context show` cho biết lựa chọn context đang hoạt động, nhưng **các cờ/env override có thể ảnh hưởng endpoint thực tế**.
- `docker version`/`docker info` cung cấp thông tin về **server** đang được kết nối, không chỉ client.
- Docker context trỏ tới host từ xa qua SSH/TCP có thể khiến các thao tác container/mount xảy ra ở host đó.
- Nếu CI runner, Docker Desktop, WSL hoặc môi trường phát triển có nhiều Engine, không được suy luận host daemon từ tên máy trong terminal.
- Kiểm tra endpoint thực trước khi dùng lệnh có quyền ghi như mount host filesystem.

### Ví dụ tình huống với `DOCKER_HOST`

```bash
# Ví dụ minh họa; địa chỉ và credential là giả định.
export DOCKER_HOST=ssh://operator@docker-host.example

docker info
```

Khi Docker CLI thực sự kết nối tới Engine trên `docker-host.example`, **bind source path thuộc filesystem host của Engine**, không thuộc máy chạy shell chứa biến `DOCKER_HOST`.

Dùng SSH tới Docker Engine cần cấu hình quyền truy cập thích hợp. Không để daemon TCP mở không xác thực ra mạng; API Docker là bề mặt quyền lực cao trên host. Không đưa credential vào ví dụ được lưu trong source code.

## 4. Hai cú pháp bind mount: `--mount` và `-v`

Có hai cách phổ biến để khai báo cùng loại bind mount:

```bash
docker run --rm \
  --mount type=bind,src=/srv/demo-data,dst=/data,readonly \
  alpine:3.21 ls /data
```

```bash
docker run --rm \
  -v /srv/demo-data:/data:ro \
  alpine:3.21 ls /data
```

Nếu `/srv/demo-data` là đường dẫn hợp lệ trên host daemon, hai cách có thể gắn cùng dữ liệu vào `/data` với chế độ chỉ đọc. Tuy nhiên cách xử lý **đường dẫn nguồn không tồn tại** là khác biệt rất quan trọng.

| Tiêu chí | `--mount type=bind` | `-v`/`--volume` dạng host path |
| --- | --- | --- |
| Cú pháp | `type=bind,src=...,dst=...` | `HOST_PATH:CONTAINER_PATH[:OPTIONS]` |
| Chỉ đọc | `readonly` hoặc `ro` theo cú pháp hỗ trợ | `:ro` |
| Nguồn không tồn tại | Thường **báo lỗi** | Có thể **tạo thư mục nguồn** trên host daemon |
| Ý nghĩa nguồn | Bind tới đường dẫn host | Bind nếu trường bên trái là host path; nếu là tên volume thì đó là named volume |
| Khả năng tránh nhầm tên volume | Có khai báo `type=bind` rõ ràng | Cần phân biệt `my-data:/data` với `/srv/data:/data` |

**Nên ưu tiên `--mount type=bind` trong các ví dụ quản trị** vì khai báo loại mount rõ ràng và giúp phát hiện sớm đường dẫn source thiếu. Không nên chọn `-v` với hy vọng Docker tự tạo đúng file cấu hình cần thiết: Docker có thể tạo **một thư mục trống** thay vì file, dẫn tới lỗi khó chẩn đoán.

### Đường dẫn nguồn thường cần là đường dẫn tuyệt đối

Với lệnh:

```bash
docker run --rm \
  --mount type=bind,src=/srv/demo-data,dst=/data \
  alpine:3.21 ls /data
```

`/srv/demo-data` là đường dẫn tuyệt đối theo host daemon Linux. Một số môi trường client hỗ trợ cách viết đường dẫn tương đối cho các workflow nhất định, nhưng **không được phụ thuộc vào việc hai máy sẽ tự giải quyết đường dẫn tương đối giống nhau**. Đặc biệt khi kết nối Engine từ xa, nên dùng đường dẫn tuyệt đối, đã xác minh trên host thực.

**Lưu ý shell expansion:** trong một terminal Bash:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/demo-data,dst=/data" \
  alpine:3.21 ls /data
```

`$(pwd)` được **shell trên máy chạy CLI** thay thế trước khi Docker nhận câu lệnh. Kết quả trở thành một chuỗi source path truyền cho daemon. Nó không khiến daemon tự đọc thư mục của CLI, nếu daemon ở một host khác.

## 5. Thực hành A: bind mount khi CLI và Engine ở cùng máy Linux

Bài thực hành minh họa hành vi dễ quan sát nhất. Dùng một **máy Linux thử nghiệm có Engine cục bộ** hoặc một Docker Desktop đã cấu hình chia sẻ file. Nếu CLI đang trỏ tới Engine remote, **không áp dụng giả định đường dẫn cục bộ** trong bài này.

### 5.1. Chuẩn bị nguồn

Ở terminal Bash/sh, tạo một thư mục chỉ dùng cho bài tập:

```bash
mkdir -p ./bind-lab-data
printf 'hello from host directory\n' > ./bind-lab-data/message.txt
```

Kiểm tra path thực:

```bash
pwd
ls -la ./bind-lab-data
```

Cú pháp `$(pwd)` và các lệnh `mkdir`, `printf` trong ví dụ dành cho môi trường shell kiểu Linux/macOS; PowerShell có cú pháp khác.

### 5.2. Mount chỉ đọc rồi quan sát file

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/bind-lab-data,dst=/data,readonly" \
  alpine:3.21 \
  cat /data/message.txt
```

Kết quả mong đợi:

```text
hello from host directory
```

Container Alpine đọc file nằm trong nguồn host mà Engine truy cập. Lệnh `cat` có sẵn trong Alpine; với image `scratch` hoặc distroless, lệnh tương tự có thể không tồn tại dù mount đã thành công.

### 5.3. Kiểm chứng cả hai phía nhìn thấy cùng thay đổi

Dùng mount **read-write** chỉ trong thư mục bài tập:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd)/bind-lab-data,dst=/data" \
  alpine:3.21 \
  sh -c 'printf "written by container\n" > /data/result.txt'
```

Kiểm tra từ host có cùng filesystem:

```bash
cat ./bind-lab-data/result.txt
```

Kết quả dự kiến:

```text
written by container
```

Container đã kết thúc và bị xóa do `--rm`, nhưng file ở thư mục host vẫn còn. Nguyên nhân là dữ liệu nằm **ngoài writable layer riêng của container**, chứ không phải Docker tự sao lưu file sau khi container bị xóa.

Nếu gặp `Permission denied`, phải xem owner/permissions/UID/GID trên host; không tự động dùng quyền root hoặc `chmod -R 777` để sửa.

### 5.4. Xem nguồn thực mà Engine đã mount

Tạo container chạy lâu để inspect:

```bash
docker run -d \
  --name bind-path-lab \
  --mount "type=bind,src=$(pwd)/bind-lab-data,dst=/data,readonly" \
  alpine:3.21 sleep 3600
```

Kiểm tra:

```bash
docker container inspect --format \
  '{{json .Mounts}}' bind-path-lab
```

Trường cần chú ý:

- `Type` phải là `bind`.
- `Source` là đường dẫn host mà daemon đã dùng.
- `Destination` là `/data`.
- `RW` là `false` với mount readonly.

Dọn container đúng bài lab:

```bash
docker stop bind-path-lab
docker rm bind-path-lab
```

Thư mục `bind-lab-data` và file trên host vẫn tồn tại. Chỉ xóa chúng nếu đã xác nhận đây là dữ liệu thử nghiệm, không dùng thao tác dọn toàn bộ thư mục cha.

## 6. Thực hành B: Docker CLI ở máy A nhưng Engine ở máy B

Giả sử:

```text
Máy A (laptop):
  /home/alice/work/config/settings.json

Máy B (Docker Engine):
  /srv/service-config/settings.json

Container do máy B tạo:
  /etc/service/settings.json
```

Bạn muốn container đọc **file trên máy B**. Cần đặt file ở đúng nguồn daemon trước khi chạy hoặc sử dụng giải pháp chia sẻ filesystem đáng tin cậy.

### 6.1. Kiểm tra và chuẩn bị file trên daemon host

Một ví dụ shell nếu người dùng có quyền SSH tới **đúng host chứa filesystem của Engine**:

```bash
ssh operator@docker-host.example \
  'ls -la /srv/service-config'
```

Nếu thư mục không tồn tại, công việc chuẩn bị nguồn phải được thực hiện **trên máy B** bởi người có quyền tương ứng; chẳng hạn provisioning/config management hoặc một bước triển khai bảo mật. Không nên dùng `mkdir -p` tùy tiện trong `/srv` production hoặc cấp quyền ghi rộng để khiến ví dụ hoạt động.

Khi file tồn tại trên máy B và được phép đọc, xác minh nội dung không nhạy cảm:

```bash
ssh operator@docker-host.example \
  'test -f /srv/service-config/settings.json && echo "source is ready"'
```

Nếu SSH server và daemon không nằm trên cùng host/VM/filesystem (ví dụ Engine phía sau VM hoặc dịch vụ Docker từ xa), cần xác định chính xác nơi daemon thực sự mount. **SSH vào một máy cùng tên gần giống không phải bằng chứng đã kiểm tra đúng filesystem**.

### 6.2. Yêu cầu daemon remote mount nguồn của máy B

Giả sử context tên `remote-dev` đã được cấu hình và trỏ đúng Engine:

```bash
docker --context remote-dev run --rm \
  --mount type=bind,src=/srv/service-config,dst=/etc/service,readonly \
  alpine:3.21 \
  ls -la /etc/service
```

Docker CLI ở máy A gửi yêu cầu; Engine trên máy B mở `/srv/service-config`, sau đó container nhìn thấy nó tại `/etc/service`.

Nếu chạy lệnh tương tự nhưng thay `src` bằng `/home/alice/work/config` chỉ tồn tại ở laptop, Engine trên máy B thường báo lỗi đường dẫn không tồn tại. Nếu một thư mục khác cùng tên tình cờ tồn tại ở máy B, Docker có thể mount sai nguồn mà không biết bạn muốn dữ liệu từ laptop.

### 6.3. Muốn dùng file trên laptop với daemon remote thì làm gì?

Có ba hướng khác với việc kỳ vọng bind mount tự truyền dữ liệu:

1. **Chuyển file lên đúng host daemon** bằng cơ chế được phê duyệt, như hệ thống CI/CD, configuration management, SCP/SSH có kiểm soát; sau đó mount đường dẫn **của host đó**.
2. **Dùng nguồn lưu trữ chia sẻ** mà daemon/container truy cập được qua volume driver, network filesystem hoặc dịch vụ cấu hình phù hợp; quản lý quyền và tính nhất quán.
3. **Đóng gói những file tĩnh, không nhạy cảm vào image** qua Dockerfile `COPY` và build context. Cách này phù hợp với source/binary/assets bất biến, không phải cơ chế đồng bộ file đang chỉnh sửa hoặc truyền secret.

Không nên mount Docker socket của host vào một container chỉ để container tự giải quyết vấn đề đường dẫn, vì việc đó có thể trao quyền rất lớn lên Docker Engine/host.

## 7. Docker Desktop: vì sao đôi khi đường dẫn laptop vẫn mount được?

Docker Desktop trên macOS hoặc Windows thường chạy Docker Engine Linux trong **một máy ảo hoặc môi trường Linux do Desktop quản lý**. Nếu hiểu máy ảo theo nghĩa chặt, đường dẫn macOS/Windows không phải tự nhiên tồn tại trong Linux VM. Docker Desktop triển khai **cơ chế chia sẻ file giữa host và VM** để nhiều lệnh bind mount từ thư mục máy người dùng hoạt động thuận tiện.

```mermaid
flowchart LR
    H["Host macOS / Windows"] --> F["Cơ chế file sharing của Docker Desktop"]
    F --> VM["Linux VM chạy Docker Engine"]
    VM --> C["Container: /workspace"]
```

Điều quan trọng:

- Tính năng này là **lớp tích hợp của Docker Desktop**, không phải định nghĩa chung rằng Docker daemon remote luôn đọc được mọi file laptop.
- Chỉ những đường dẫn được Desktop hỗ trợ/chia sẻ theo cấu hình mới mount được; đường dẫn không được chia sẻ có thể báo lỗi quyền hoặc file sharing.
- Hiệu năng I/O của bind mount qua VM/file sharing có thể khác native Linux, nhất là rất nhiều file nhỏ.
- Đường dẫn nguồn có thể được CLI/Desktop chuyển đổi ánh xạ; không suy luận vị trí nội bộ của VM chỉ từ path xuất hiện ở host.
- Nếu Docker CLI chuyển sang **context của một Linux server khác**, cơ chế chia sẻ file Docker Desktop không tự áp dụng cho server đó.

### Windows và PowerShell

Ở Windows, đường dẫn host thường có dạng:

```text
C:\Users\alice\project
```

Trong Linux container, đường dẫn đích vẫn là đường dẫn Linux, ví dụ `/app`. Với Docker Desktop chạy Linux containers, ví dụ cú pháp PowerShell minh họa:

```powershell
docker run --rm `
  --mount "type=bind,source=$($PWD.Path),target=/workspace,readonly" `
  alpine:3.21 ls /workspace
```

Lệnh phù hợp khi Docker Desktop và quyền file sharing được cấu hình đúng, terminal đang đứng trong thư mục cần mount, và image Alpine dành cho Linux được phép tải. **Không dùng nguyên đường dẫn Windows này làm source của một Linux daemon ở server remote**.

Với WSL 2, cần phân biệt thư mục nằm trong filesystem WSL, thư mục Windows được mount vào WSL và Docker Engine do Docker Desktop tích hợp. Cách Docker Desktop chuyển đổi đường dẫn và hiệu năng có thể khác nhau tùy vị trí mã nguồn. Khi gặp lỗi, kiểm tra cả Docker context và chính sách WSL/Desktop thay vì mặc định lỗi là do `-v`.

## 8. Compose: giải quyết đường dẫn tương đối chưa đủ để remote daemon có file

Ví dụ cấu trúc dự án:

```text
project/
├── compose.yaml
├── app/
│   └── Dockerfile
└── config/
    └── service.yaml
```

Compose file:

```yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /etc/app-config
        read_only: true
```

Với workflow Compose cục bộ thông thường, `./config` được giải quyết **dựa trên thư mục của Compose file được chọn làm cơ sở** (khi dùng nhiều file `-f`, đường dẫn tương đối thông thường tính theo file Compose gốc/đầu tiên, trừ khi cơ chế `--project-directory` hoặc cấu hình liên quan thay đổi cơ sở). Nó **không đơn giản lấy từ `WORKDIR` của Dockerfile**.

Kiểm tra cấu hình mà Compose đã xử lý:

```bash
docker compose config
```

Lệnh này có thể hiển thị `source` đã chuyển thành đường dẫn tuyệt đối. Tuy nhiên, **Compose giải quyết một chuỗi đường dẫn không đồng nghĩa Engine từ xa đã có dữ liệu ở đường dẫn đó**. Với runtime không cục bộ, tính hỗ trợ relative bind paths có thể bị hạn chế hoặc bị từ chối tùy triển khai Compose; không mặc định nó sẽ đồng bộ thư mục dự án sang remote host.

### Khi dùng Compose với daemon remote

Nên thực hiện theo trình tự:

1. Xác định Compose đang dùng **Docker context/Engine nào**.
2. Xác định đường dẫn `source` sau khi xử lý bằng `docker compose config`.
3. Kiểm tra **đường dẫn đó trên filesystem host của daemon**, hoặc cơ chế file sharing đang hỗ trợ.
4. Đảm bảo file tồn tại, đúng owner/permissions và không chứa dữ liệu nhạy cảm ngoài dự kiến.
5. Chạy service rồi xác minh mount thực tế bằng `docker inspect`.

Nếu cần deploy Compose sang nhiều host, đường dẫn tuyệt đối kiểu `/srv/app/config` chỉ đáng tin khi **mọi host đích** đều được provision đúng thư mục và quyền. Dùng volume driver/dịch vụ cấu hình phù hợp nếu cần dữ liệu dùng chung hoặc quản lý tập trung.

### `build.context` khác bind `source`

Trong cùng một Compose service:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: app/Dockerfile
    volumes:
      - ./config:/etc/api-config:ro
```

`build.context` cung cấp **nguồn cho builder lúc tạo image**. `volumes` thiết lập **nguồn cho container lúc chạy**. Hai trường có thể trông đều bắt đầu bằng `./`, nhưng cơ chế xử lý và thời điểm sử dụng **khác nhau**. Không dùng kết quả `docker compose build` thành công làm bằng chứng bind mount runtime sẽ hoạt động.

## 9. Nguồn không tồn tại: lỗi rõ ràng và lỗi “thành công giả”

Giả sử thư mục `/srv/not-here` **không tồn tại trên daemon host Linux**.

Cú pháp dài:

```bash
docker run --rm \
  --mount type=bind,src=/srv/not-here,dst=/data \
  alpine:3.21 ls /data
```

Thường trả lỗi `bind source path does not exist`. Đây là hành vi dễ chẩn đoán, vì Engine không tạo một thư mục mới trái kỳ vọng.

Cú pháp ngắn:

```bash
docker run --rm \
  -v /srv/not-here:/data \
  alpine:3.21 ls /data
```

Trong hành vi phổ biến của `-v`, daemon **có thể tự tạo `/srv/not-here` thành một thư mục trên host** rồi mount nó. Container thấy `/data` trống, dù ứng dụng chờ dữ liệu cấu hình. Đó có thể là một lỗ hổng vận hành: thao tác sai path không thất bại sớm.

**Không thực thi ví dụ với `/srv/not-here` trên máy sản xuất.** Đây là ví dụ giải thích ngữ nghĩa; nó có thể làm thay đổi filesystem host. Trong thực tế, dùng một thư mục lab được phê duyệt và xác minh path trước.

### Trường hợp cần mount một file thay vì một thư mục

Nếu Dockerfile/app mong `/etc/app/config.yaml` là **file**, còn host source không tồn tại, việc `-v` tự tạo thư mục có thể khiến Engine báo lỗi kiểu “not a directory” hoặc ứng dụng không đọc được config.

Trước khi chạy:

```bash
# Trên đúng host daemon, kiểm tra loại nguồn:
test -f /srv/app/config.yaml
test -d /srv/app/config
```

Dùng `--mount` để phát hiện thiếu nguồn sớm, và cấu hình CI/provisioning tạo đúng **file hoặc directory** theo hợp đồng triển khai. Với Docker Desktop, phải tính thêm cơ chế file sharing host–VM.

## 10. Mount có thể che dữ liệu trong image, không phải xóa image

Giả sử Dockerfile tạo file:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /app \
    && printf "from image\n" > /app/default.txt
```

Nếu chạy container với **bind mount một thư mục host rỗng** tại `/app`, góc nhìn filesystem của container ở `/app` sẽ là nội dung từ host. File `/app/default.txt` của image bị **che khuất** bởi mount, không phải bị xóa khỏi image.

```text
Image chứa:
  /app/default.txt

Daemon host có:
  /srv/empty/  (rỗng)

Bind mount:
  /srv/empty -> /app

Container nhìn thấy:
  /app/  (nội dung từ /srv/empty)
```

Đây là nguyên nhân thường gặp khi mount source code lên thư mục chứa các dependencies được cài ở image: các file cài sẵn bị che khuất và ứng dụng báo không tìm thấy chúng. Cần chọn target mount chính xác hoặc thiết kế container dùng volume riêng cho dependencies khi cần.

Khác với một **named volume mới rỗng** gắn vào directory trong image có dữ liệu: Docker thường có cơ chế sao chép dữ liệu sẵn từ image sang volume lúc đầu, trừ khi dùng tùy chọn không sao chép. Bind mount **không** tự sao chép dữ liệu image vào host directory theo cách đó.

## 11. `tmpfs` khác bind mount: không có đường dẫn source trên host

Tên chương là **Bind mount và tmpfs**, nhưng hai cơ chế có bản chất khác nhau.

**Bind mount:** dùng một **đường dẫn đã có trong filesystem host daemon** làm nguồn dữ liệu. Dữ liệu thường tồn tại theo vòng đời filesystem đó, kể cả sau khi container bị xóa.

**Tmpfs mount:** yêu cầu Linux runtime tạo một vùng filesystem tạm được hỗ trợ bởi bộ nhớ cho container. **Không có `source=/home/...` của host** để chỉ định; thay vào đó chỉ định nơi mount bên trong container.

```bash
docker run --rm \
  --mount type=tmpfs,dst=/work,tmpfs-size=67108864 \
  alpine:3.21 \
  sh -c 'printf "temporary\n" > /work/note.txt && cat /work/note.txt'
```

`67108864` byte tương đương 64 MiB. Ví dụ này dành cho môi trường Linux containers có hỗ trợ tmpfs. Khi container kết thúc và bị xóa, không có named volume/host directory nào được Docker tự tạo để giữ `/work/note.txt`.

Cú pháp khác trên Linux:

```bash
docker run --rm \
  --tmpfs /work:rw,noexec,nosuid,size=64m \
  alpine:3.21 \
  sh -c 'echo temp > /work/x && cat /work/x'
```

Khả năng hỗ trợ tùy chọn mount có thể khác theo nền tảng, runtime và phiên bản Docker; kiểm tra thực tế trước khi áp dụng production.

| Tiêu chí | Bind mount | Tmpfs |
| --- | --- | --- |
| Có host source path? | **Có**, ví dụ `/srv/data` | **Không** |
| Đích trong container? | Có, ví dụ `/data` | Có, ví dụ `/tmp` |
| Dữ liệu ở đâu? | Filesystem host hoặc hệ được host truy cập | Bộ nhớ/tầng tmpfs của Linux kernel; có thể chịu cơ chế swap tùy hệ thống |
| Sống qua container recreate? | Có thể, nếu cùng host/path và dữ liệu chưa bị xóa | Không |
| Truy cập file từ host? | Có thể qua nguồn host và quyền tương ứng | Không có host path thông thường để quản lý như bind |
| Mục đích | Source code, cấu hình, tích hợp host, dữ liệu được quản lý ngoài container | File tạm, scratch space, giảm ghi đĩa cho dữ liệu không cần giữ |
| Rủi ro chính | Mount nhầm đường dẫn, lộ file host, host coupling | Mất dữ liệu khi dừng/xóa, chiếm bộ nhớ, giới hạn hỗ trợ |

### Tmpfs không phải bảo đảm xóa bí mật tuyệt đối

Tmpfs tránh một số dạng ghi trực tiếp tới filesystem host, nhưng không nên tuyên bố dữ liệu **không bao giờ** bị ghi ra đĩa hoặc chắc chắn bị xóa an toàn khi mất điện: swap, hibernation, core dump, process memory và các cơ chế host khác có thể ảnh hưởng. Với secret, nên dùng cơ chế secret management được hỗ trợ, giới hạn quyền truy cập và cơ chế mã hóa khi cần.

**Tài nguyên tmpfs:** dung lượng dữ liệu và page cache có thể được tính vào memory usage/cgroup của container trên Linux. Đặt `size` phù hợp, theo dõi memory pressure, và tránh dùng tmpfs làm nơi lưu database production.

## 12. Phân biệt bind mount với volume khi daemon ở xa

Có thể tránh phụ thuộc host path bằng **named volume**:

```bash
docker --context remote-dev volume create app-data
```

```bash
docker --context remote-dev run --rm \
  --mount type=volume,src=app-data,dst=/data \
  alpine:3.21 ls /data
```

Nếu Docker context `remote-dev` trỏ tới remote Engine, named volume `app-data` thuộc Engine/volume driver **ở phía remote**, không được tạo trên laptop. Nó có vòng đời riêng với container, nhưng **local volume driver không tự phân phối dữ liệu giữa nhiều Docker hosts**.

| Tình huống | Nên xem xét |
| --- | --- |
| Mount một thư mục source khi phát triển trên Engine cục bộ | Bind mount theo đường dẫn host đã xác minh |
| Dùng Docker Desktop với thư mục host | Bind mount qua file sharing/Desktop integration |
| Deploy một file config lên remote Engine | Provision file trên daemon host hoặc dùng config/secret distribution phù hợp |
| Dữ liệu ứng dụng sống qua recreate trên cùng Engine | Named volume và backup/restore |
| Dữ liệu chia sẻ giữa nhiều hosts | External storage hoặc volume driver phù hợp, có cơ chế consistency |
| File tạm không cần persistence | Tmpfs nếu Linux runtime hỗ trợ |
| Đưa source vào image bất biến | Dockerfile `COPY` trong build context |

Đừng mặc định **bind mount = persistent storage an toàn**. Nó giữ dữ liệu khỏi bị xóa cùng container nhưng vẫn phụ thuộc máy host, quyền và backup. Nếu chuyển service sang host khác mà không chuyển thư mục/volume, container mới có thể thấy dữ liệu trống.

## 13. Quyền truy cập và rủi ro bảo mật của đường dẫn nguồn

Bind mount mặc định thường **read-write**. Một container có quyền ghi vào source path có thể sửa hoặc xóa tệp trên host theo quyền mà kernel/runtime cho phép. Điều này đặc biệt nguy hiểm nếu mount nhầm một thư mục chứa credential, cấu hình host hoặc dữ liệu của nhiều ứng dụng.

### Ưu tiên chỉ đọc cho cấu hình

```bash
docker run --rm \
  --mount type=bind,src=/srv/app/config,dst=/etc/app/config,readonly \
  alpine:3.21 ls /etc/app/config
```

Mount `readonly` giảm nguy cơ tiến trình trong container sửa trực tiếp nguồn qua đường mount đó; tuy nhiên **không phải sandbox bảo mật hoàn chỉnh** nếu container có thêm quyền đặc biệt, mount khác hoặc khả năng truy cập host theo đường khác.

### Tránh nguồn quá rộng

Không mount cả `/`, thư mục home của người vận hành, private key, đường dẫn socket Docker hoặc thư mục chứa nhiều secrets vào một container không tin cậy chỉ vì tiện debug. Một container được cấp truy cập Docker socket có thể điều khiển Docker Engine và ảnh hưởng nghiêm trọng tới host, bất kể container ban đầu chỉ được dùng để “xem file”.

### Quyền UID/GID, user namespaces và SELinux

- Với Linux Engine, quyền filesystem nguồn chịu ảnh hưởng **UID/GID**, ACL, filesystem mode và có thể cả chính sách SELinux/AppArmor.
- Container chạy root không đồng nghĩa luôn có quyền trên mọi host path: rootless Docker, user namespace remapping và chính sách bảo mật có thể giới hạn.
- Trên host dùng SELinux, bind mount có thể cần cấu hình label cho thư mục được mount. Các lựa chọn `:z`/`:Z` ở dạng `-v` có thể phục vụ mục đích relabel trong môi trường hỗ trợ nhưng **có thể làm thay đổi nhãn bảo mật host**; không áp dụng bừa bãi lên thư mục hệ thống.
- Với Docker Desktop hoặc remote volumes, quyền và ownership có thể chịu thêm lớp ánh xạ của nền tảng.

Khi gặp `Permission denied`, đừng dùng `chmod -R 777` hay `--privileged` như một bước mặc định. Hãy xác định chính xác host, source, user process, loại mount và chính sách filesystem.

## 14. Chẩn đoán lỗi với mount paths

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Source tồn tại trên laptop nhưng Docker báo không tồn tại | Engine ở remote host không thấy path laptop | `docker context show`, `docker info`; kiểm tra path trên daemon host |
| Docker chạy không lỗi nhưng `/data` có nội dung khác | Trùng path trên remote host nhưng dữ liệu không phải của laptop | `docker inspect .Mounts`, kiểm tra nguồn trên đúng host |
| `-v` làm container thấy thư mục rỗng | Source không tồn tại và daemon đã tạo thư mục trống | Inspect `Source`, kiểm tra host path và loại file |
| Cần mount file nhưng báo `not a directory` | Host source bị tạo thành directory hoặc target type không phù hợp | `test -f`/`test -d` trên daemon host; dùng `--mount` |
| Windows/Mac Desktop báo file sharing lỗi | Host path chưa được share/không được phép | Xem cấu hình Desktop, đường dẫn và quyền |
| Chạy qua WSL nhưng mount khác khi dùng PowerShell | Đường dẫn/Engine integration và filesystem khác | Xác nhận CLI/Engine/WSL/Windows path |
| Compose dùng `./config` nhưng remote host không thấy | Compose resolve relative path trên client/config; daemon không có source | `docker compose config`, kiểm tra Engine thực tế |
| File đã có trong image biến mất sau mount | Bind mount che nội dung image tại target | Thử container không mount, inspect target |
| Container sửa file khiến host thay đổi | Bind mount là RW theo mặc định | Chuyển `readonly`, xem quyền và mount scope |
| Container không ghi được vào bind mount | UID/GID, ACL, SELinux, readonly mount hoặc rootless setup | Inspect `RW`, user và host permissions |
| Tạo lại container mất dữ liệu | Source là tmpfs hoặc writable layer, không phải bind/volume | Inspect `.Mounts`, xem vòng đời container |
| `docker exec sh` thất bại khi kiểm tra mount | Image không có shell hoặc container đã dừng | Dùng `docker inspect`, image debug được phép |
| Remote host không thấy named volume của host khác | Volume local thuộc từng daemon/host | Xem Docker context và volume driver |
| Mount directory gây lỗi hiệu năng trên Desktop | File sharing qua VM và nhiều file nhỏ | Đo I/O, cân nhắc volume/cache/cơ chế đồng bộ phù hợp |
| Tmpfs dùng quá nhiều RAM/OOM | Đặt tmpfs quá lớn hoặc không kiểm soát ghi | Giới hạn `size`, theo dõi memory/cgroups |

### Checklist điều tra có thứ tự

Khi một đường dẫn mount không hoạt động, đi theo thứ tự sau:

1. **Xác nhận Docker Engine:** `docker context show`, `docker version`, endpoint/Engine thực tế.
2. **Xác nhận nguồn:** chuỗi source thực sau shell expansion hoặc Compose resolution là gì?
3. **Xác nhận trên host daemon:** source path có tồn tại không, là file hay directory, quyền truy cập thế nào?
4. **Xác nhận kiểu mount:** `bind`, `volume` hay `tmpfs`? Đường dẫn target có đúng không?
5. **Đọc mount thật:** `docker container inspect --format '{{json .Mounts}}' TEN_CONTAINER`.
6. **Kiểm tra nội dung bị che:** có file image ở target bị mount đè không?
7. **Kiểm tra quyền:** `RW`, UID/GID, rootless/userns, SELinux/Desktop file sharing.
8. **Kiểm tra vòng đời:** file nằm ở host bind, volume, lớp ghi container hay tmpfs?
9. **Thử lại trong lab an toàn:** dùng một host path riêng, tạo source rõ ràng, mount readonly rồi mới cho phép write.

Không xóa hay đổi quyền hàng loạt filesystem host khi chưa xác định chính xác `Source` trên daemon.

## 15. Quy trình triển khai có kiểm soát

Với một service cần đọc cấu hình từ bind mount khi triển khai trên remote Linux Engine:

1. **Quyết định storage contract:** tên source path, loại file/directory, chủ sở hữu, quyền read/write và đường dẫn trong container.
2. **Provision nguồn trên đúng host Engine:** qua config management/CI có quyền thích hợp, không phụ thuộc laptop developer.
3. **Kiểm chứng nội dung và quyền:** file tồn tại, đúng phiên bản/định dạng, không chứa secret ngoài kênh cho phép.
4. **Dùng mount explicit:** `--mount type=bind,src=/srv/app/config,dst=/etc/app/config,readonly`.
5. **Đối chiếu Docker context/Compose config:** tránh dùng nhầm daemon hoặc source path.
6. **Tạo container rồi inspect `.Mounts`:** xác nhận `Type`, `Source`, `Destination` và `RW`.
7. **Chạy smoke test:** ứng dụng đọc đúng config, không ghi được nếu readonly, log không tiết lộ credential.
8. **Theo dõi cập nhật:** nếu thay đổi nguồn/config, xác định app có tự reload hay cần recreate container.
9. **Tổ chức backup/migration:** nếu dữ liệu cần bền vững, backup, thử restore và thiết kế khi chuyển host.
10. **Dọn dẹp an toàn:** xóa container không được tự suy ra có thể xóa source host; host directory có vòng đời riêng.

Nếu service chạy nhiều host, một path `/srv/app/config` chỉ ổn định khi quá trình provisioning ở **mọi host** được kiểm tra. Trong mô hình orchestrator, nên cân nhắc các cơ chế phân phối cấu hình, secrets và lưu trữ có phạm vi cluster thay vì bind trực tiếp đường dẫn laptop.

## 16. Câu hỏi tự kiểm tra

1. Trong một bind mount, `src` được diễn giải trên máy chạy Docker CLI hay máy chạy Docker daemon?
2. Nếu CLI trên laptop kết nối tới daemon remote qua SSH, file ở laptop có tự truyền khi dùng `-v` không?
3. Vì sao một mount có thể “thành công” nhưng đưa nhầm dữ liệu của host khác?
4. Đường dẫn `dst` thuộc filesystem của đối tượng nào?
5. `docker build .` gửi build context và `docker run --mount type=bind` khác nhau thế nào?
6. Shell `$(pwd)` được thực thi ở client hay server?
7. `docker context show`, `docker context inspect` và `docker info` giúp chẩn đoán điều gì?
8. Sự khác nhau quan trọng giữa `--mount type=bind` và `-v` khi source path không tồn tại?
9. Vì sao mount một file cấu hình có thể lỗi nếu `-v` tự tạo một directory rỗng?
10. Với Compose, `./config` được giải quyết dựa trên đâu; vì sao remote Engine vẫn có thể không tìm thấy?
11. Docker Desktop làm cách nào để thư mục macOS/Windows xuất hiện trong Linux containers?
12. Docker Desktop file sharing có tự áp dụng cho một daemon Linux remote khác không?
13. Vì sao file trong image có thể bị “biến mất” khi bind mount vào cùng target?
14. Bind mount và named volume khác nhau như thế nào khi chuyển workload sang host khác?
15. `tmpfs` có cần `src=/some/host/path` không, và file trong tmpfs có bền vững sau recreate không?
16. Tại sao tmpfs không nên được coi là cơ chế lưu secret chắc chắn không bao giờ dùng disk?
17. Vì sao bind mount read-write vào thư mục host nhạy cảm có thể gây rủi ro nghiêm trọng?
18. Những quyền nào cần kiểm tra nếu container non-root không thể ghi vào host path?
19. Vì sao `docker container inspect .Mounts` hữu ích hơn chỉ nhìn lệnh `docker run` đã nhập?
20. Trước khi deploy một Compose project lên ba host, cần chuẩn bị gì để các bind mount tới `/srv/app/config` hoạt động nhất quán?

**Ghi nhớ:** Với **bind mount**, nguồn `src`/`source` được truy cập từ **filesystem của host chạy Docker daemon**, không tự động từ máy chạy Docker CLI. Docker Desktop có lớp file sharing đặc biệt, nhưng một daemon từ xa không tự có file laptop. **`--mount type=bind`** giúp làm rõ mount và phát hiện source thiếu; **`-v`** có thể tạo thư mục host ngoài ý muốn; **Compose resolve đường dẫn tương đối không thay thế việc provision dữ liệu trên daemon**. **Tmpfs không có host source path** và chỉ dùng cho dữ liệu tạm. Trước mọi thao tác mount, hãy xác minh Engine, đường dẫn nguồn, loại mount, quyền truy cập và vòng đời dữ liệu.
