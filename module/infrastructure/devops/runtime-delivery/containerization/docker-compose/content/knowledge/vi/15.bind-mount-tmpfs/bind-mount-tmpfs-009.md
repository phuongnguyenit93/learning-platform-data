# Nhận diện rủi ro tạo nhầm thư mục host hoặc ghi dữ liệu ngoài ý muốn

## 1. Một lỗi đường dẫn có thể thay đổi filesystem của máy chủ

Giả sử ứng dụng cần đọc file cấu hình `./config/app.conf` từ máy host. Bạn khai báo Docker Compose như sau:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - ./config/app.confg:/etc/app/app.conf
```

Ở đây `app.confg` là lỗi gõ nhầm của `app.conf`. Với **bind mount dạng ngắn**, Docker Compose giữ hành vi tương thích cũ: nếu đường dẫn nguồn trên host chưa tồn tại, công cụ có thể **tự tạo một thư mục** tại chính đường dẫn đó. Kết quả là host xuất hiện một **directory tên `app.confg`**, dù người vận hành muốn mount một file. Khi Docker cố gắng gắn directory ấy lên đường dẫn file trong container, nó có thể báo lỗi *not a directory / are you trying to mount a directory onto a file?*.

Thậm chí nếu container vẫn khởi động ở một trường hợp khác, bind mount mặc định thường cho phép **ghi hai chiều**. Tiến trình trong container có thể tạo, sửa hoặc xóa file trong phần thư mục host đã được chia sẻ. Một câu lệnh nhầm, quyền tiến trình quá rộng hoặc path sai có thể khiến dữ liệu ngoài ý muốn được ghi **trên máy chủ thật**.

Bài **“Nhận diện rủi ro tạo nhầm thư mục host hoặc ghi dữ liệu ngoài ý muốn”** thuộc chương **Bind mount và tmpfs** của module **DEVOPS_DOCKER_COMPOSE**. Bài tập trung vào cách nhận diện và phòng tránh hai nhóm sự cố:

1. **Sai nguồn mount:** gõ sai path, file chưa tồn tại, relative path trỏ nhầm thư mục, tự tạo thư mục host, mount file như directory hoặc che file đã có trong image.
2. **Sai phạm vi ghi:** mount đọc-ghi khi chỉ cần đọc, chia sẻ quá nhiều thư mục host, tiến trình container ghi nhầm file, nhầm vùng lưu tạm với dữ liệu bền vững.

Sau bài này, bạn sẽ biết chọn bind mount hay tmpfs, khai báo `bind.create_host_path: false` khi thích hợp, dùng `read_only: true`, kiểm tra đường dẫn nguồn thật và giới hạn dữ liệu ghi ra host. Kiến thức áp dụng cho stack phát triển, kiểm thử tích hợp có thể tái tạo và triển khai một máy chủ có service, network, volume, healthcheck và secrets.

> **Phạm vi an toàn:** Mọi ví dụ ghi/xóa file chỉ thực hiện trong **thư mục lab mới, có thể bỏ**. Không thử với `/etc`, `/var/lib`, thư mục người dùng thật, Docker socket hay dữ liệu production.

## 2. Phân biệt bind mount, named volume và tmpfs

Ba loại mount cùng đưa một filesystem vào đường dẫn của container, nhưng nguồn và vòng đời khác nhau.

| Tiêu chí | Bind mount | Named volume | Tmpfs mount |
| --- | --- | --- | --- |
| Nguồn | File/thư mục cụ thể của **Docker host** | Vùng lưu trữ do Docker Engine/volume driver quản lý | Filesystem tạm, thường dựa trên bộ nhớ ở host |
| Cú pháp ví dụ | `./host-config:/app/config` | `app_data:/var/lib/app` | `type: tmpfs`, `target: /run/app` |
| Ghi từ container có thể xuất hiện trên host path đã chọn? | **Có**, nếu mount RW và quyền filesystem cho phép | Ghi vào Docker volume, không phải thư mục project thông thường | Không tạo dữ liệu bền vững ở source path host |
| Sống qua việc tạo lại container? | Có nếu file host vẫn còn | Có nếu volume không bị xóa | **Không**; mount mới bắt đầu với nội dung tạm mới |
| Có nguy cơ host path typo tự tạo directory? | **Có** ở cú pháp ngắn và một số cấu hình cho phép tạo | Không theo cách bind path của project | Không có source path host để tự tạo |
| Mount che file cùng đường dẫn trong image? | Có | Có; volume rỗng có thể được populate tùy cấu hình | Có |
| Dùng khi nào? | Chia sẻ source dev, file cấu hình host, folder trao đổi có chủ đích | Database/state/upload bền vững | Cache, scratch, dữ liệu trung gian không cần lưu |
| Bảo vệ dữ liệu | Xác nhận path, `read_only`, quyền host, giới hạn mount | Backup, permission, migration, vòng đời volume | Giới hạn kích thước, chấp nhận mất dữ liệu, bảo vệ nội dung nhạy cảm |

**Không nên chọn mount chỉ dựa vào cú pháp ngắn nhất.** Hãy hỏi:

- Dữ liệu này **có cần tồn tại** sau khi container dừng hoặc được tạo lại không?
- Container chỉ **đọc** hay phải **ghi**?
- Nguồn file/thư mục có thật trên **Docker host đang chạy Engine** không?
- Nếu gõ nhầm nguồn, tôi muốn Compose **thất bại rõ ràng** hay tự tạo directory?
- Nếu application chạy với quyền cao, những file nào trên host có thể bị ảnh hưởng?

Trong bài này, **named volume** là lựa chọn đối chiếu về dữ liệu bền vững; trọng tâm thực hành là bind mount và tmpfs.

## 3. Vì sao bind mount có thể tự tạo thư mục host?

### 3.1. Dạng ngắn `HOST_PATH:CONTAINER_PATH[:MODE]`

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - ./config/app.conf:/app/config/app.conf:ro
```

Với dạng ngắn, Compose duy trì hành vi tương thích: nếu `./config/app.conf` chưa tồn tại ở phía Docker host, Compose/Docker có thể **tạo đường dẫn nguồn thành một thư mục**. Hậu quả:

- Host xuất hiện thư mục `config/app.conf/` ngoài dự kiến.
- Docker có thể không mount được directory ấy vào **file** `/app/config/app.conf` trong image.
- Nếu target trong container không có sẵn dưới dạng file, container có thể nhận một directory thay cho file cấu hình ứng dụng cần đọc.
- Đổi tên trong YAML về đúng `app.conf` **không tự xóa** directory nhầm đã tạo trên host.

Phần `:ro` chỉ làm mount **read-only từ phía container**; nó **không ngăn hành vi tạo source directory trước khi mount**. Đây là hai quyết định hoàn toàn khác nhau.

### 3.2. Dạng dài và `bind.create_host_path: false`

Khi muốn **thiếu file host thì phải báo lỗi**, dùng cú pháp dài:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./config/app.conf
        target: /app/config/app.conf
        read_only: true
        bind:
          create_host_path: false
```

Các trường cần hiểu:

| Trường | Ý nghĩa |
| --- | --- |
| `type: bind` | Dùng file/thư mục của host làm nguồn |
| `source: ./config/app.conf` | Đường dẫn host cần tồn tại và đúng loại |
| `target: /app/config/app.conf` | Đường dẫn mount trong container |
| `read_only: true` | Không cho container ghi thông qua mount theo cách thông thường |
| `bind.create_host_path: false` | **Không tự tạo** host source nếu source chưa có |

Nếu source thiếu, thao tác tạo container sẽ thất bại thay vì ngầm sinh thư mục sai. Đây là kiểu **fail fast** phù hợp với file cấu hình bắt buộc, khóa/certificate, hoặc các mount cần bảo vệ cấu trúc host.

**Không nhầm hai tùy chọn:** `create_host_path: false` ngăn **tạo source host**, còn `read_only: true` ngăn **ghi vào source qua mount**. Một cấu hình cần cả hai khi ứng dụng chỉ đọc file có sẵn.

### 3.3. Khi nào cần tạo thư mục host có chủ đích?

Có những bài toán cần thư mục host để trao đổi kết quả, ví dụ export báo cáo kiểm thử sang `./artifacts`. Khi đó hãy **tạo thư mục trước bằng thao tác có kiểm soát**, kiểm tra đúng vị trí, rồi dùng bind mount dạng dài:

```yaml
services:
  reporter:
    image: example/reporter:1.0   # image minh họa
    volumes:
      - type: bind
        source: ./artifacts
        target: /out
        bind:
          create_host_path: false
```

Cấu hình này vẫn cho phép container ghi vào `./artifacts` theo mặc định. Sự khác biệt là người vận hành đã **chủ động tạo và kiểm tra** nguồn, thay vì dựa vào hành vi tự tạo directory khi tên bị sai.

## 4. Đường dẫn tương đối: đúng trên laptop nhưng sai trong CI

### 4.1. Nguồn mount là đường dẫn trên máy chạy Docker Engine

Với Compose chạy trên máy cục bộ:

```yaml
volumes:
  - ./config:/app/config
```

`./config` được hiểu là host path tương đối theo quy tắc đường dẫn của Compose project/file, **không phải** `./config` bên trong image. Cú pháp mount không tự chuyển thư mục nguồn Git thành filesystem riêng được quản lý an toàn bởi Docker.

Ở môi trường Docker Desktop, Engine thường chạy trong Linux VM và Docker Desktop chuyển tiếp các đường dẫn host được hỗ trợ. Ở môi trường **remote Docker daemon**, nguồn bind mount phải có ý nghĩa trên **host của daemon**, không phải tùy ý trên laptop chạy CLI. Cấu hình relative host path cũng có thể không được hỗ trợ theo quy tắc Compose đối với triển khai phi local.

### 4.2. File Compose nhiều lớp và `--project-directory`

Khi kết hợp nhiều file:

```bash
docker compose -f compose.yaml -f compose.override.yaml config
```

Quy tắc đường dẫn tương đối thường dựa trên vị trí **file Compose đầu tiên** (base file) trong lệnh, trừ khi chọn project directory theo cách phù hợp. Không nên giả định mọi source path trong file override tự lấy thư mục chứa **file override đó** làm gốc.

Vì vậy, thay đổi working directory, đổi thứ tự `-f`, dùng `--project-directory` hoặc chạy trong CI workspace khác có thể thay đổi ý nghĩa đường dẫn. Cần xem **cấu hình hiệu lực**:

```bash
docker compose -p mount-demo -f compose.yaml config
```

Đầu ra `config` giúp kiểm tra mount source và target sau khi hợp nhất file/nội suy. Lệnh này **không chứng minh** mọi source file đã tồn tại hoặc có đúng quyền; trước khi `up` phải kiểm tra filesystem host.

### 4.3. Cẩn thận với biến nội suy trong đường dẫn

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: "${CONFIG_DIR:?Phai_cung_cap_CONFIG_DIR}"
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
```

Toán tử `:?` làm Compose báo lỗi khi `CONFIG_DIR` chưa được đặt hoặc rỗng. Nhưng nó **không xác minh** giá trị đó có nằm trong thư mục an toàn hay không. Ví dụ một đường dẫn tuyệt đối ngoài workspace vẫn có thể được cung cấp. Khi chạy CI, cần giới hạn đường dẫn đầu vào về vùng cho phép và kiểm tra canonical path theo chính sách của hệ thống.

Đừng in giá trị secrets qua `docker compose config`; các biến đã nội suy có thể xuất hiện trong output. Đường dẫn tên file secret cũng có thể tiết lộ cấu trúc host nội bộ dù không in nội dung file.

## 5. Rủi ro ghi dữ liệu ngoài ý muốn: bind mount mặc định là đọc-ghi

Ví dụ này cho phép container ghi vào thư mục làm việc trên host:

```yaml
services:
  worker:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./workspace
        target: /work
        bind:
          create_host_path: false
```

Với mount RW, nếu tiến trình trong container chạy:

```sh
printf 'generated\n' > /work/report.txt
```

thì file được ghi vào **`./workspace/report.txt` trên host**. Nếu file đó đã tồn tại và quyền cho phép, dấu `>` **ghi đè** nội dung cũ. Nếu script gọi `rm` hoặc chạy công cụ format/clean trên đường dẫn này, dữ liệu host trong phạm vi mount cũng có thể bị sửa/xóa.

Rủi ro tăng lên khi:

- Mount cả repository bằng `.:/app` và tiến trình có quyền ghi mã nguồn, lockfile, cache, generated files.
- Mount thư mục host rộng hơn cần thiết, chẳng hạn thư mục chứa cả cấu hình production hoặc artifact nhạy cảm.
- Container chạy với user có quyền ghi mạnh; UID/GID hoặc mapping trên Docker Desktop khiến file host được tạo với owner bất ngờ.
- Một công việc CI chạy trên workspace dùng chung; container này ghi đè output của công việc khác.
- Ứng dụng nhận file/path từ người dùng nhưng thiếu kiểm tra đường dẫn hoặc không ngăn path traversal.
- Nhầm thư mục host với volume nội bộ rồi chạy lệnh xóa dữ liệu.

### 5.1. `read_only: true` ở mount khác với `read_only: true` ở service

Hai ví dụ sau không giống nhau.

**Chỉ làm bind mount đọc-only:**

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
```

Container không thể ghi trực tiếp qua mount `/app/config` theo cách thông thường, **nhưng filesystem root của container vẫn có thể ghi ở đường dẫn khác** nếu không bị giới hạn.

**Làm root filesystem container read-only:**

```yaml
services:
  app:
    image: alpine:3.20
    read_only: true
    volumes:
      - type: tmpfs
        target: /run/app
        tmpfs:
          size: 16777216
```

Root filesystem được yêu cầu chỉ đọc, nhưng ứng dụng vẫn có thể ghi vào `/run/app` vì đó là **tmpfs mount riêng** với chính sách ghi riêng. Đây là mô hình hữu ích cho scratch file khi ứng dụng không cần lưu trạng thái.

**Giới hạn bảo vệ:** `read_only` không phải một sandbox tuyệt đối chống container/daemon bị chiếm quyền. Quản trị viên host, daemon có đặc quyền hoặc cấu hình mount/namespace đặc biệt có thể làm thay đổi mô hình rủi ro. Vẫn phải kiểm soát user, capabilities, mạng, secrets, image và quyền đối với nguồn trên host.

### 5.2. Khi nào dùng bind mount ghi được?

Bind mount RW có thể hợp lý với:

- Thư mục build output của CI được chủ động tạo, đặt tên riêng và cho phép xóa.
- Thư mục upload/export được quản lý rõ ràng trên host.
- Workspace dev cần hot reload hay code generation.

Khi dùng, hãy giới hạn source **nhỏ nhất có thể**, đặt đường dẫn rõ ràng, phân biệt dữ liệu có thể bỏ và dữ liệu cần backup, xem xét quyền của user tiến trình và kiểm tra file host được tạo sau mỗi lượt.

## 6. Tmpfs: nơi ghi tạm không tạo đường dẫn nguồn host

Tmpfs là một filesystem tạm được gắn vào container mà **không có host source path kiểu bind mount**. Dữ liệu thường nằm trong bộ nhớ và có vòng đời gắn với container/mount. Khi container bị dừng hoặc tạo lại, dữ liệu trong tmpfs **không được bảo toàn** như named volume hay bind mount.

Ví dụ dạng dài:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: tmpfs
        target: /run/app
        tmpfs:
          size: 16777216   # 16 MiB
```

- `type: tmpfs`: mount tạm, không phải bind hoặc Docker volume.
- `target: /run/app`: đường dẫn container có thể ghi nếu quyền cho phép.
- `tmpfs.size`: giới hạn dung lượng mount tính bằng byte trong ví dụ.
- **Không có `source: ./...`** vì tmpfs không lấy dữ liệu từ thư mục host.

Tmpfs phù hợp với cache có thể tái tạo, file tạm, scratch data và một số tình huống giảm dữ liệu vô tình ghi bền vững. Nhưng:

1. **Dữ liệu mất sau khi container bị dừng/tạo lại.** Không lưu database, báo cáo cuối cùng hoặc dữ liệu người dùng cần giữ vào tmpfs.
2. **Dung lượng có giới hạn.** Ghi vượt mức có thể thất bại; sử dụng tmpfs cũng có thể gây áp lực lên bộ nhớ của host/container.
3. **Tmpfs không mặc nhiên là kho secrets an toàn tuyệt đối.** Dữ liệu tạm có thể chịu ảnh hưởng bởi cơ chế swap, crash dump, memory inspection hoặc chính sách của host. Không thay thế secret manager hay quy trình quản lý credentials.
4. **Hỗ trợ phụ thuộc nền tảng.** Tmpfs theo kiểu Linux containers; Windows containers hoặc một số backend/runtime có thể không hỗ trợ tương đương. Kiểm tra Docker Engine và Compose thực tế.
5. **Tmpfs cũng che nội dung sẵn có tại target trong image.** Nếu mount `/app/config` lên thư mục có file bắt buộc trong image, ứng dụng có thể mất quyền truy cập các file đó ở đường dẫn mount.

### 6.1. So sánh “không để lại dữ liệu” với “không lộ dữ liệu”

Tmpfs giúp **không lưu file vào named volume hoặc bind path có thể tồn tại lâu dài**. Nó **không** có nghĩa không ai có thể xem dữ liệu lúc container đang chạy. Một process cùng quyền hoặc một tác nhân có quyền quản trị thích hợp vẫn có thể đọc dữ liệu. Vì thế chỉ dùng tmpfs cho secrets nếu threat model và cơ chế cấp secret cho phép; ưu tiên `secrets` hoặc secret manager phù hợp.

### 6.2. Tmpfs và healthcheck

Healthcheck không cần kiểm tra tmpfs còn dữ liệu của lượt trước. Ngược lại, một ứng dụng dựa vào temp state sẽ phải tự tạo lại file sau restart. Nếu readiness phụ thuộc một file tạm được tạo khi khởi động, healthcheck nên phản ánh điều kiện ứng dụng sẵn sàng **trong lượt container hiện tại**, không coi file ấy là bền vững.

## 7. Lab thực nghiệm: mount an toàn, ghi host có chủ đích và path typo

Lab dùng Alpine và một file cấu hình giả. Bạn sẽ quan sát **bốn hành vi**:

1. Bind một **file host có thật** vào container dưới dạng read-only, và yêu cầu nguồn bắt buộc tồn tại.
2. Tmpfs nhận file tạm; sau khi **recreate** container, dữ liệu tạm biến mất.
3. Một bind directory **read-write** cho phép container tạo file thật trên host.
4. Một bind mount ngắn bị **gõ sai đường dẫn file** có thể tạo directory host sai và làm container không dựng được.

Phép thử thứ năm đối chiếu **bind cả directory** với **bind một file** để thấy phạm vi dữ liệu image bị che.

### 7.1. Chuẩn bị thư mục lab riêng

Yêu cầu Docker Engine đang hoạt động, Compose V2 và có thể tải `alpine:3.20` khi build. Tạo một thư mục **mới, chỉ dành cho lab**, ví dụ `compose-mount-safety-lab/`. Không tái sử dụng thư mục chứa cấu hình thật hoặc dữ liệu production.

Trong thư mục đó, tạo hai thư mục `host-input` và `host-output`. Với **bash/zsh**:

```bash
mkdir -p host-input host-output
printf 'origin=host\n' > host-input/app.conf
```

Với **PowerShell**:

```powershell
New-Item -ItemType Directory -Force -Path .\host-input, .\host-output | Out-Null
Set-Content -LiteralPath .\host-input\app.conf -Value 'origin=host' -Encoding Ascii
```

Chỉ chạy các lệnh tạo file ở **thư mục lab vừa kiểm tra**, vì `printf >` và `Set-Content` có thể **ghi đè** file `app.conf` nếu file cùng tên đã có. Trong thư mục lab:

```text
compose-mount-safety-lab/
├── Dockerfile
├── compose.yaml
├── host-input/
│   └── app.conf          # origin=host
└── host-output/          # thư mục rỗng
```

### 7.2. Dockerfile có file mẫu để phân biệt image và bind mount

Tạo `Dockerfile`:

```dockerfile
FROM alpine:3.20

RUN mkdir -p /app/config /app/output /run/app \
    && printf 'origin=image\n' > /app/config/app.conf \
    && printf 'image-only=yes\n' > /app/config/image-only.txt

CMD ["sh", "-c", "while :; do sleep 3600; done"]
```

Khi image được build, `/app/config/app.conf` có nội dung `origin=image` và `image-only.txt` có nội dung `image-only=yes`. Hai file này sẽ giúp bạn biết mount che **một file** hay **cả directory**.

### 7.3. File `compose.yaml` với các service theo profile

```yaml
services:
  safe:
    build:
      context: .
    image: bind-risk-lab:dev
    read_only: true
    volumes:
      - type: bind
        source: ./host-input/app.conf
        target: /app/config/app.conf
        read_only: true
        bind:
          create_host_path: false
      - type: tmpfs
        target: /run/app
        tmpfs:
          size: 16777216
    healthcheck:
      test: ["CMD-SHELL", "test -f /app/config/app.conf && test -d /run/app"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  writer-rw:
    profiles: ["rw-demo"]
    image: bind-risk-lab:dev
    volumes:
      - type: bind
        source: ./host-output
        target: /app/output
        bind:
          create_host_path: false

  dir-bind:
    profiles: ["dir-demo"]
    image: bind-risk-lab:dev
    volumes:
      - type: bind
        source: ./host-input
        target: /app/config
        read_only: true
        bind:
          create_host_path: false

  typo-short:
    profiles: ["typo-demo"]
    image: bind-risk-lab:dev
    volumes:
      - ./host-input/typo.conf:/app/config/app.conf:ro
```

Giải thích:

- `safe` có root filesystem **read-only**, file cấu hình host **read-only**, nguồn file **bắt buộc tồn tại** và vùng ghi tạm **tmpfs** ở `/run/app`.
- `writer-rw` chỉ được bật qua profile `rw-demo`. Nó chia sẻ `./host-output` kiểu **read-write mặc định**, để chứng minh file ghi từ container xuất hiện trên host.
- `dir-bind` dùng profile `dir-demo` để mount **cả `./host-input`** lên `/app/config`. Nó giúp quan sát khác biệt giữa bind một file và bind nguyên thư mục.
- `typo-short` dùng profile `typo-demo`. Đường dẫn `./host-input/typo.conf` **cố ý không tồn tại** ở đầu lab; cú pháp ngắn cho phép hành vi tự tạo directory sai. Chỉ chạy bước này khi bạn đã kiểm tra chắc chắn không có dữ liệu ở path đó.
- Không dùng `ports` vì lab chỉ kiểm tra filesystem; không cần publish service ra host. Healthcheck của `safe` chỉ kiểm tra các mount có mặt, **không** khẳng định dữ liệu runtime bền vững hoặc ứng dụng nghiệp vụ đã sẵn sàng.

### 7.4. Bước A — build và chạy cấu hình an toàn

Trong thư mục lab:

```bash
docker compose -p mount-safety-lab -f compose.yaml config --quiet
docker compose -p mount-safety-lab -f compose.yaml build safe
docker compose -p mount-safety-lab -f compose.yaml up -d --no-build --wait safe
docker compose -p mount-safety-lab -f compose.yaml ps
```

Nếu bản Compose cũ không hỗ trợ `--wait`, dùng `up -d --no-build safe` rồi kiểm tra `ps` và `logs`. Image đã được build từ Dockerfile ở bước trước; ba service có profile có thể sử dụng cùng tag local khi bạn kích hoạt chúng.

Đọc file từ host và file còn lại trong image:

```bash
docker compose -p mount-safety-lab exec -T safe cat /app/config/app.conf
docker compose -p mount-safety-lab exec -T safe cat /app/config/image-only.txt
```

Kết quả mong đợi:

```text
origin=host
image-only=yes
```

**Vì sao vẫn thấy `image-only.txt`?** Ở `safe`, bạn chỉ bind **một file** `/app/config/app.conf`; file `/app/config/image-only.txt` nằm ngoài đúng target file ấy nên vẫn được đọc từ filesystem của image.

Thử ghi vào file cấu hình read-only:

```bash
# DỰ KIẾN THẤT BẠI: không nên được phép sửa file host từ container
docker compose -p mount-safety-lab exec -T safe \
  sh -c 'printf "changed-by-container\n" >> /app/config/app.conf'
```

Lệnh dự kiến trả lỗi **Read-only file system** hoặc tương đương. Đây là kết quả bảo vệ mong muốn, không phải lỗi của lab. Xác nhận file host vẫn là `origin=host` bằng cách mở lại chính file `host-input/app.conf` trên máy host.

### 7.5. Bước B — tmpfs ghi được nhưng không bền vững

Trong `safe`:

```bash
docker compose -p mount-safety-lab exec -T safe \
  sh -c 'printf "temporary-state\n" > /run/app/session.txt'

docker compose -p mount-safety-lab exec -T safe \
  cat /run/app/session.txt
```

Kết quả mong đợi: `temporary-state`. Mặc dù `safe` có `read_only: true` cho root filesystem, **tmpfs là mount riêng cho phép ghi** trong giới hạn đã khai báo.

Tạo lại container để chứng minh dữ liệu tmpfs không bền vững:

```bash
docker compose -p mount-safety-lab -f compose.yaml \
  up -d --no-build --no-deps --force-recreate --wait safe

docker compose -p mount-safety-lab exec -T safe \
  sh -c 'if test -e /run/app/session.txt; then echo STILL_PRESENT; else echo TEMP_GONE; fi'
```

Kết quả mong đợi: **`TEMP_GONE`**. Sau recreate, container mới có một tmpfs mới. Không dùng tmpfs để lưu kết quả kiểm thử cần nộp, database hoặc file upload của người dùng.

Ở một số môi trường, chỉ `restart` container có thể làm dữ liệu tmpfs mất theo lifecycle stop/start, nhưng **`--force-recreate` là phép thử dứt khoát** về việc thay container; vì vậy lab dùng recreate thay vì dựa vào chi tiết implementation restart.

### 7.6. Bước C — RW bind khiến container ghi file lên host

Service `writer-rw` chưa hoạt động vì profile chưa được bật. Trước khi chạy, kiểm tra `host-output` **đúng là thư mục lab được phép ghi** và không chứa dữ liệu cần giữ.

```bash
docker compose -p mount-safety-lab --profile rw-demo \
  -f compose.yaml up -d --no-build writer-rw

docker compose -p mount-safety-lab --profile rw-demo \
  exec -T writer-rw sh -c \
  'printf "created-by-container\n" > /app/output/result.txt'
```

Trên host, xem file **`host-output/result.txt`**. Với bash/zsh:

```bash
cat host-output/result.txt
```

Với PowerShell:

```powershell
Get-Content -LiteralPath .\host-output\result.txt
```

Kết quả mong đợi:

```text
created-by-container
```

File này được **tạo trên host thông qua bind mount RW**, không phải trong named volume hay tmpfs. Nếu bạn mount nhầm một thư mục host khác vào `/app/output`, file sẽ được tạo ở thư mục khác ấy nếu quyền cho phép. Đây là lý do việc xác định `source` thực sự quan trọng hơn tên service.

Nếu cần chia sẻ output với host, giữ mount giới hạn ở đúng `./host-output` và dùng project/workspace riêng cho từng job CI. Nếu chỉ cần **đọc** cấu hình, không dùng một mount RW như ví dụ này.

### 7.7. Bước D — mount directory che file trong image

Kích hoạt profile `dir-demo`:

```bash
docker compose -p mount-safety-lab --profile dir-demo \
  -f compose.yaml up -d --no-build dir-bind

docker compose -p mount-safety-lab --profile dir-demo \
  exec -T dir-bind cat /app/config/app.conf

docker compose -p mount-safety-lab --profile dir-demo \
  exec -T dir-bind sh -c \
  'if test -e /app/config/image-only.txt; then echo IMAGE_FILE_VISIBLE; else echo IMAGE_FILE_HIDDEN; fi'
```

Kết quả mong đợi:

```text
origin=host
IMAGE_FILE_HIDDEN
```

Vì `dir-bind` mount **cả thư mục `/app/config`**, file `image-only.txt` trong image bị che. Không có bước tự sao chép file image sang bind directory. So với `safe` chỉ mount một file, đây là khác biệt đáng kể khi ứng dụng có nhiều default config được đóng trong image.

### 7.8. Bước E — minh họa lỗi typo tự tạo directory

**Chỉ thực hiện trên thư mục lab:** trước hết bảo đảm `./host-input/typo.conf` **chưa tồn tại**. Nếu đường dẫn đã tồn tại từ lượt lab trước, **không xóa bừa** và không dùng kết quả đó để suy ra điều gì xảy ra khi source thiếu.

Chạy service có bind dạng ngắn:

```bash
# DỰ KIẾN CÓ THỂ THẤT BẠI DO MOUNT DIRECTORY LÊN FILE
docker compose -p mount-safety-lab --profile typo-demo \
  -f compose.yaml up -d --no-build typo-short
```

Khi Compose/Docker tự tạo source path theo cú pháp ngắn, `host-input/typo.conf` có thể trở thành **một directory trên host**. Vì target `/app/config/app.conf` là file đã được build trong image, Docker thường từ chối gắn directory lên file, với lỗi kiểu `not a directory` hoặc `are you trying to mount a directory onto a file?`. Mã lỗi cụ thể phụ thuộc Engine/backend; điều cần kiểm tra là **filesystem host đã thay đổi ra sao**, kể cả khi `up` thất bại.

Với bash/zsh:

```bash
test -d host-input/typo.conf && echo "HOST_DIRECTORY_CREATED"
test -f host-input/typo.conf && echo "HOST_FILE_EXISTS"
```

Với PowerShell:

```powershell
Test-Path -LiteralPath .\host-input\typo.conf -PathType Container
Test-Path -LiteralPath .\host-input\typo.conf -PathType Leaf
```

Nếu kết quả là **directory** dù ban đầu bạn định mount file, đó chính là rủi ro cần nhận diện. **Lệnh `up` thất bại không bảo đảm mọi thay đổi host trước đó đều được rollback.**

Phương án sửa đúng:

1. Ngừng dùng `typo-short` trong cấu hình thật.
2. Xác định file host đúng `./host-input/app.conf` đang tồn tại và là **file**.
3. Dùng `type: bind`, `bind.create_host_path: false` và `read_only: true` như `safe`.
4. Chỉ sau khi kiểm tra đúng path trong **thư mục lab**, xem xét loại bỏ thư mục sai `typo.conf` nếu nó thật sự rỗng và không còn được dùng. Không đưa vào script xóa một đường dẫn tính toán mà chưa xác minh.

Thử đổi `typo.conf` thành `app.conf` mà không xem lại host là chưa đủ: thư mục typo có thể vẫn nằm trên host, làm rác workspace hoặc khiến một script khác diễn giải sai.

### 7.9. Bảng kết quả lab

| Service / bước | Nguồn mount | Quyền | Hiện tượng chính |
| --- | --- | --- | --- |
| `safe`, bind file | `./host-input/app.conf` | Read-only, không auto-create | Đọc `origin=host`; không sửa được host file từ container |
| `safe`, tmpfs | Không có host source | Ghi tạm | Viết `session.txt` được; recreate làm mất |
| `writer-rw` | `./host-output` | Read-write | Container tạo `result.txt`, host nhìn thấy file |
| `dir-bind` | `./host-input` | Read-only | Che cả `/app/config`, không thấy `image-only.txt` của image |
| `typo-short` | `./host-input/typo.conf` không tồn tại | Có `:ro` nhưng cho phép tự tạo source | Có thể tạo directory host sai; mount vào file target thường lỗi |

**Kết luận:** Những thuộc tính bảo vệ giải quyết **các rủi ro khác nhau**. `read_only` hạn chế ghi qua mount, `create_host_path: false` ngăn tự sinh đường dẫn source, còn `tmpfs` phục vụ dữ liệu tạm không cần bền vững. Không có một thuộc tính đơn lẻ thay cho việc kiểm tra đúng đường dẫn.

## 8. Chứng minh mount thực tế bằng `inspect`

### 8.1. Xem cấu hình hiệu lực trước khi tạo container

```bash
docker compose -p mount-safety-lab -f compose.yaml config
docker compose -p mount-safety-lab -f compose.yaml config --quiet
```

Hãy tìm `services.safe.volumes` để kiểm tra `source`, `target`, `read_only`, `bind.create_host_path` và `type: tmpfs`. Nếu dùng nhiều file `-f` hoặc biến nội suy, luôn dùng đúng bộ tham số như khi `up`.

`docker compose config` xác nhận **cấu hình sau nội suy**, nhưng chưa xác minh file thực sự có trên host, owner, quyền đọc hay type file/directory.

### 8.2. Inspect container đang chạy

Trên bash/zsh:

```bash
cid="$(docker compose -p mount-safety-lab -f compose.yaml ps -q safe)"
docker inspect --format '{{json .Mounts}}' "$cid"
```

Trên PowerShell:

```powershell
$cid = docker compose -p mount-safety-lab -f compose.yaml ps -q safe
docker inspect --format '{{json .Mounts}}' $cid
```

Trong kết quả, đối chiếu:

- `Type`: `bind` hay `tmpfs`.
- `Source`: đường dẫn thật ở phía daemon host đối với bind.
- `Destination`: target trong container.
- `RW`: mount có quyền ghi từ container hay không.
- Các trường mount tùy phiên bản/runtime có thể phản ánh cấu hình mount bổ sung.

Đừng kết luận chỉ từ `docker compose ps` rằng file là mount RO; `ps` chủ yếu hiển thị container và cổng, không phải tất cả chi tiết filesystem. `inspect .Mounts` và phép thử đọc/ghi có kiểm soát đáng tin cậy hơn.

### 8.3. Container rootfs read-only không có nghĩa mọi mount đều read-only

Trong `safe`, `read_only: true` áp dụng cho rootfs container, nhưng tmpfs có thể ghi. Trong `writer-rw`, rootfs không bị đánh dấu read-only và bind mount vào host-output cũng có thể ghi. Khi debug một lỗi “Read-only file system”, phải phân biệt:

- Rootfs có bị đặt read-only không?
- Mount cụ thể có `read_only: true` không?
- Filesystem host có quyền/owner phù hợp không?
- Ứng dụng đang ghi đúng target nào, hay dùng path khác do biến môi trường?

## 9. Các bẫy vận hành thường bị bỏ qua

### 9.1. Một path kết thúc bằng `.conf` chưa chắc là file

Tên `app.conf` chỉ là chuỗi ký tự; nó có thể là tên **directory** nếu bị tạo sai bởi mount hoặc thao tác script. Trước khi chạy Compose, kiểm tra **loại filesystem object**, không chỉ kiểm tra “path có tồn tại”.

Trên bash/zsh:

```bash
test -f host-input/app.conf && echo FILE_OK
test -d host-input/app.conf && echo WRONG_DIRECTORY
```

Trên PowerShell:

```powershell
Test-Path -LiteralPath .\host-input\app.conf -PathType Leaf
Test-Path -LiteralPath .\host-input\app.conf -PathType Container
```

### 9.2. Mount sai cấp thư mục che file trong image

Bind mount `./config:/app/config` che **toàn bộ** `/app/config`. Bind mount `./config/app.conf:/app/config/app.conf` chỉ che file đích. Nếu Dockerfile đã tạo file mặc định hoặc binary trong `/app/config`, mount cả thư mục có thể khiến ứng dụng không khởi động.

Khắc phục bằng cách xem cây file của image **không mount** và của container **có mount**, sau đó giảm phạm vi mount. Với dữ liệu mẫu cần giữ, named volume trống có quy tắc populate riêng; bind mount trống **không** tự copy dữ liệu từ image.

### 9.3. Container chạy root tạo file “khó xóa” ở host

Trên Linux, UID/GID của process và cách user namespace hoạt động có thể khiến file trong bind source xuất hiện với owner mà user thông thường khó sửa hoặc xóa. Trên Docker Desktop, ánh xạ quyền có thể khác do VM và sharing layer.

Không khắc phục bằng việc mặc định cấp `chmod 777` cho thư mục host. Hãy chọn UID/GID phù hợp, dùng ownership/permission tối thiểu, kiểm tra driver/backend và thiết kế nơi ghi dữ liệu.

### 9.4. Mount RW không phải cách truyền secret mặc định

Mount cả thư mục chứa credentials như `~/.ssh` hay thư mục cloud tokens vào container có thể để lộ nhiều dữ liệu hơn cần thiết, thậm chí cho phép sửa file host nếu RW. Cũng không nên mount `/var/run/docker.sock` chỉ để “dễ thao tác Docker”: quyền truy cập socket có thể tương đương quyền điều khiển Docker daemon và tạo rủi ro đặc quyền lớn.

Với ứng dụng cần secret, cân nhắc runtime `secrets` hoặc secret manager, giới hạn quyền file và tránh in nội dung trong log. **Bind mount read-only không làm file host tự động được mã hóa.**

### 9.5. File được ghi ở đường dẫn khác với bạn nghĩ

Ứng dụng có biến `OUTPUT_DIR`, nhưng Compose mount `./artifacts:/out`. Nếu `OUTPUT_DIR=/tmp/report` thì output có thể nằm trong writable layer hoặc tmpfs khác, **không** nằm trên host path `./artifacts`. Ngược lại, nếu `OUTPUT_DIR=/out`, ứng dụng sẽ ghi vào bind source host.

Hãy đối chiếu **đường dẫn runtime thực sự của ứng dụng** với `Destination` của mount. Việc chỉ nhìn `volumes` mà không đọc command, environment và log dễ dẫn đến nhầm “dữ liệu đã được lưu” hoặc “dữ liệu chỉ là tạm”.

### 9.6. Symlink, canonical path và phạm vi được phép

Một đường dẫn trông như `./safe-data` có thể chứa thành phần là symlink trỏ đến nơi khác trên host. Với script CI nhận path từ đầu vào, hãy kiểm tra canonical path theo chính sách môi trường, xử lý symlink có chủ đích và không tin rằng chuỗi bắt đầu bằng `./` luôn nằm bên trong workspace.

Đối với đường dẫn mount nhạy cảm, thiết kế chính sách allowlist cho thư mục nguồn, dùng tài khoản/container có quyền tối thiểu và kiểm tra kết quả từ daemon host. `bind.create_host_path: false` **không** ngăn các rủi ro khác như chọn nhầm một path **đang tồn tại** nhưng không được phép.

## 10. Lựa chọn theo dev, CI và triển khai một máy chủ

| Môi trường | Ví dụ dữ liệu | Mount phù hợp | Kiểm soát chính |
| --- | --- | --- | --- |
| Dev | Source code để hot reload | Bind một thư mục repo có chủ đích | Giới hạn đường dẫn, tách dependency/output, ghi có kiểm soát |
| Dev | File cấu hình đọc-only | Bind **file** với `read_only` và `create_host_path: false` | File phải tồn tại, đúng type, không lộ secret |
| Dev | Cache có thể mất khi tạo lại container | Tmpfs hoặc cache theo thiết kế ứng dụng | Giới hạn size, không cần backup |
| CI | Báo cáo test cần thu thập | Bind một thư mục artifact **riêng cho mỗi job** | Tạo path trước, RW có chủ đích, quyền và cleanup |
| CI | Dữ liệu test tạm | Named volume riêng project hoặc tmpfs nếu phù hợp | Phân biệt dữ liệu cần giữ để debug |
| Một máy chủ | Database hoặc file upload | Named volume / storage bền vững phù hợp | Backup, restore, migration, quyền truy cập |
| Một máy chủ | Temp state không cần bền vững | Tmpfs nếu nền tảng hỗ trợ | Memory limit, lifecycle, chấp nhận mất dữ liệu |
| Một máy chủ | Chứng chỉ và cấu hình cấp từ host | Bind file RO hoặc secret facility | Đúng path, permissions, rotation, audit |

### 10.1. Dev: bind source không đồng nghĩa nên cho phép mọi ghi

Ví dụ `.:/app` có thể giúp ứng dụng nhìn source thay đổi tức thời, nhưng cũng làm package manager hoặc compiler ghi vào project. Có thể:

- Mount một số thư mục con thay vì toàn repo.
- Dùng mount RO với code chỉ cần đọc và một mount khác cho output có chủ đích.
- Giữ dependency/cache ở named volume hoặc trong image nếu workflow cho phép.
- Kiểm tra file Git bị đổi sau khi chạy container; không lẫn với file sinh ra do công cụ host.

### 10.2. CI: tạo path artifact có chủ đích

Với job CI, đừng để mỗi service tự tạo thư mục nguồn trong một workspace mơ hồ. Nên:

1. Chọn project name riêng, ví dụ `-p ci-4821`, đồng thời workspace/artifact directory riêng.
2. Tạo trước artifact directory và xác minh nó nằm trong vùng cho phép.
3. Mount đúng thư mục đó vào container RW; cấu hình `create_host_path: false` để fail fast nếu chưa chuẩn bị.
4. Chạy test, lưu exit code và thu artifact trước khi cleanup.
5. Dọn đúng project và **không** xóa output cần giữ bằng script quá rộng.

Project name tách container/network/volume Compose, nhưng **không tự tách bind source host**. Hai job khác `-p` vẫn có thể cùng ghi một thư mục host nếu cấu hình `source` giống nhau.

### 10.3. Triển khai một máy chủ: chọn tính bền vững có chủ đích

Tmpfs và writable bind không phải lựa chọn thay thế mặc định cho named volume chứa database. Nếu ứng dụng mất điện hoặc host restart:

- Tmpfs không phải chỗ giữ dữ liệu quan trọng.
- Bind mount có thể giữ dữ liệu host nhưng phụ thuộc chính sách backup/permissions và cấu trúc filesystem.
- Named volume thường tồn tại qua `docker compose down` nếu không dùng `--volumes`, nhưng **sự tồn tại trên host không phải bản backup**.

Với service database/cache, cần phân tích đường dẫn lưu thực tế, backup nhất quán, khôi phục thử nghiệm và migration. Healthcheck kiểm tra readiness, không bảo đảm dữ liệu đã được backup.

## 11. Chẩn đoán các lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách xác minh / xử lý |
| --- | --- | --- |
| `up` lỗi *not a directory* khi mount file | Source host thiếu và bị tự tạo thành directory; hoặc source/target khác loại | Kiểm tra type file/dir ở host, sửa `source` và dùng `create_host_path: false` |
| Trên host xuất hiện directory tên `app.conf` | Bind dạng ngắn với source file chưa tồn tại | Xác minh path trong lab, không xóa nếu chưa biết ai sử dụng; sửa mount |
| Thêm `:ro` nhưng vẫn xuất hiện directory sai | `:ro` chỉ hạn chế ghi từ container, không ngăn tạo host source | Dùng dạng dài `bind.create_host_path: false` |
| Container vô tình sửa file repository | Bind RW quá rộng, script ghi vào target được chia sẻ | Xem `.Mounts`, command/env; chuyển RO hoặc thu hẹp source |
| Container rootfs read-only nhưng vẫn ghi được file | Có tmpfs/volume/bind RW ở đường dẫn đó | Phân biệt rootfs và quyền của từng mount |
| File mặc định image biến mất trong container | Bind thư mục host che nội dung image | Kiểm tra đường dẫn target; mount file con thay vì cả thư mục |
| Viết file rồi recreate, file biến mất | File nằm trong tmpfs hoặc writable layer container | Dùng named volume/bind có chủ đích nếu cần bền vững |
| File ghi trong container xuất hiện trên host | Đường dẫn runtime nằm trong bind mount RW | Kiểm tra source host và quyền; đây là hành vi dự kiến của bind |
| `Permission denied` dù file host có tồn tại | UID/GID, mode, quyền host, SELinux hoặc nền tảng sharing | Kiểm tra ownership, mount RW/RO, policy; không dùng `chmod 777` bừa bãi |
| Tmpfs hết dung lượng | Đã chạm `tmpfs.size` hoặc bộ nhớ bị giới hạn | Kiểm tra usage, giảm scratch data, điều chỉnh giới hạn có kiểm soát |
| CI job B ghi đè report của job A | Hai job dùng chung bind source host | Tách artifact directory theo job/commit |
| Chạy `config` đúng nhưng `up` vẫn không thấy file | `config` chỉ xác thực model; host path không tồn tại hoặc sai type | Kiểm tra file host trước `up`; bật fail-fast |
| Đường dẫn host khác mong đợi | Base directory, `-f`, `--project-directory`, Docker context hoặc symlink | Xem `config`, canonical path và inspect mount source |
| Data nằm trong container nhưng host không có report | App ghi ra path khác bind target hoặc vào tmpfs | Kiểm tra biến đường dẫn output, `.Mounts.Destination` và log |

### Chuỗi kiểm tra không phá hủy

```bash
# Xem Compose model, source/target và kiểu mount
docker compose -p mount-safety-lab -f compose.yaml config

# Kiểm tra trạng thái và service log
docker compose -p mount-safety-lab -f compose.yaml ps -a
docker compose -p mount-safety-lab -f compose.yaml logs --tail=50 safe

# Xem Docker context hiện tại
docker context show

# Xác định ID container cần inspect
docker compose -p mount-safety-lab -f compose.yaml ps -q safe
```

Trước khi dùng câu lệnh xóa, cần phân loại chính xác **đâu là bind source của host**, **đâu là tmpfs** và **đâu là named volume**. Lệnh `docker compose config` có thể in đường dẫn hoặc giá trị môi trường nhạy cảm; không đưa output đầy đủ lên log công khai.

## 12. Dọn lab mà không xóa nhầm dữ liệu host

Sau khi đã thu đủ kết quả, dừng các container thuộc project với các profile dùng trong lab:

```bash
docker compose -p mount-safety-lab \
  --profile rw-demo --profile dir-demo --profile typo-demo \
  -f compose.yaml down
```

`down` của project **không tự xóa nội dung bind source host** như `host-input/app.conf` hoặc `host-output/result.txt`. Tmpfs của container đã bị gỡ không giữ `session.txt`. Image local đã build có thể còn trong image store; không cần xóa image để hoàn thành bài.

Sau đó kiểm tra **bằng mắt và filesystem host**:

- `host-input/app.conf` phải là file cấu hình bạn tạo, chứa `origin=host`.
- `host-output/result.txt` là file được tạo có chủ đích ở bước RW demo.
- `host-input/typo.conf` có thể là **directory bị tạo nhầm** ở bước typo demo; chỉ xử lý nó nếu bạn xác nhận nằm trong **thư mục lab**, không chứa dữ liệu cần giữ, không có service sử dụng.

Không có lệnh `rm -rf`, `Remove-Item -Recurse` hay `down --volumes` tự động trong hướng dẫn dọn vì mục đích chính là **nhận diện và tránh xóa nhầm**. Nếu bạn muốn xóa file lab, hãy làm sau khi xác định đường dẫn tuyệt đối và xác nhận từng đối tượng. Nếu một directory typo rỗng đã được xác minh, có thể dùng `rmdir` trên **đường dẫn cụ thể trong lab**; lệnh này từ chối xóa directory không rỗng trong điều kiện thông thường.

**Không nhầm cleanup Compose với cleanup host:** xóa container/network không hoàn tác các thay đổi mà container đã ghi qua bind mount.

## 13. Bài tập đánh giá rủi ro

### Bài 1. Sai một ký tự trong đường dẫn file

File đúng ở host là `./config/api.yaml`. Compose dùng:

```yaml
volumes:
  - ./config/api.yam:/etc/api/api.yaml:ro
```

**Câu hỏi:** Với `./config/api.yam` chưa tồn tại, điều gì có thể xuất hiện trên host? `:ro` có ngăn hiện tượng này không?

**Đáp án gợi ý:** Một directory `api.yam` có thể được tạo tự động do cú pháp bind ngắn. `:ro` chỉ ngăn container ghi vào mount sau khi tạo; nó không ngăn tạo directory nguồn. Sửa path, kiểm tra file tồn tại, dùng dạng dài `create_host_path: false` và `read_only: true`.

### Bài 2. Đọc được nhưng vẫn có thể bị ghi nhầm

Một container chỉ cần đọc certificate, nhưng Compose mount toàn bộ thư mục cấu hình với quyền RW. Nêu ít nhất ba nguy cơ và cách giảm.

**Đáp án gợi ý:** Container có thể ghi đè certificate, sửa file cấu hình khác và làm lộ dữ liệu không cần thiết. Thu hẹp nguồn thành **file** cần đọc, đặt `read_only: true`, `create_host_path: false`, giới hạn user/permissions và quản lý rotation có chủ đích.

### Bài 3. File output có thật ở host

Service `reporter` gắn `./artifacts:/out` RW. Lệnh trong container ghi `/out/report.json`. File ở đâu sau khi container bị xóa bằng `down`?

**Đáp án gợi ý:** File vẫn tồn tại ở `./artifacts/report.json` trên host nếu ghi thành công và không bị quy trình khác xóa. `down` không tự rollback dữ liệu đã ghi qua bind mount.

### Bài 4. Tmpfs có thay named volume không?

Database lưu file ở `/var/lib/app` và cần giữ dữ liệu sau khi container được tạo lại. Có nên mount `type: tmpfs` vào đó chỉ vì nhanh không?

**Đáp án gợi ý:** Không nếu dữ liệu phải bền vững. Tmpfs bị mất theo vòng đời mount/container. Chọn storage bền vững và có backup/restore; tmpfs chỉ phù hợp dữ liệu tạm có thể tái tạo.

### Bài 5. Root filesystem read-only nhưng ghi file vẫn thành công

Service có:

```yaml
read_only: true
volumes:
  - type: tmpfs
    target: /run/app
```

Ứng dụng ghi được `/run/app/cache.txt`. Có phải `read_only: true` bị Docker bỏ qua?

**Đáp án gợi ý:** Không. Root filesystem read-only là một phạm vi; tmpfs là mount riêng và có thể ghi. Kiểm tra từng mount thay vì suy luận toàn container bất biến.

### Bài 6. Hai job CI khác project nhưng vẫn xung đột dữ liệu

Job A dùng `-p ci-a` và job B dùng `-p ci-b`, nhưng cả hai mount `./artifacts:/out` từ cùng một workspace. Vì sao hai job vẫn có thể ghi đè lẫn nhau?

**Đáp án gợi ý:** Project name phân biệt tài nguyên Compose, **không namespace đường dẫn bind host**. Cả hai có thể chia sẻ một directory thật trên host. Tạo artifact directory riêng cho mỗi job và kiểm soát quyền.

### Bài 7. Thiếu file cấu hình trên một server mới

Compose dùng dạng dài với `create_host_path: false` và `read_only: true` cho `/srv/app/config.yml`. Máy chủ mới chưa có file này nên `up` thất bại. Có nên bỏ `create_host_path: false` để service chạy không?

**Đáp án gợi ý:** Không. Lỗi có giá trị: file cấu hình bắt buộc chưa được cấp. Hãy chuẩn bị file đúng tại host với nội dung, owner và quyền phù hợp, rồi chạy lại; đừng tự tạo directory thay file và che lỗi.

### Bài 8. Tmpfs cho dữ liệu nhạy cảm

Nhóm định lưu token ngắn hạn trong tmpfs và nói: “Vì nằm trên RAM nên tuyệt đối không thể bị đọc hoặc ghi vào swap.” Nhận định này đúng không?

**Đáp án gợi ý:** Không. Tmpfs không tự là secret store an toàn tuyệt đối; threat model còn phụ thuộc process permissions, quyền quản trị host, swap, memory dump và backend. Dùng cơ chế cấp secrets phù hợp, hạn chế quyền, rotation và tránh log nhạy cảm.

## 14. Checklist trước khi cho container chạm filesystem host

- [ ] Tôi biết mount là **bind**, **named volume** hay **tmpfs**, và hiểu vòng đời dữ liệu.
- [ ] Tôi xác nhận **host source path thực tế**, kể cả base path, `-f`, project directory và Docker context.
- [ ] Tôi kiểm tra file nguồn là **file**, directory nguồn là **directory**, không chỉ dựa vào phần mở rộng tên.
- [ ] Nếu source host bắt buộc tồn tại, tôi dùng `type: bind` và `bind.create_host_path: false`.
- [ ] Nếu container chỉ đọc cấu hình, tôi đặt `read_only: true` ở đúng bind mount.
- [ ] Tôi không hiểu `:ro` là cơ chế ngăn Docker tạo nhầm source directory.
- [ ] Tôi tránh mount toàn bộ filesystem host hoặc repository khi chỉ cần một file/thư mục con.
- [ ] Tôi biết bind mount RW có thể khiến container **ghi/xóa dữ liệu host thật**.
- [ ] Tôi có đường dẫn output riêng và được phép bỏ cho từng job kiểm thử tích hợp.
- [ ] Tôi biết `read_only: true` ở rootfs không nhất thiết cấm ghi vào tmpfs hoặc mount riêng.
- [ ] Tôi dùng tmpfs chỉ cho dữ liệu **có thể mất** và đã giới hạn dung lượng phù hợp.
- [ ] Tôi không xem tmpfs hay bind mount RO là cơ chế bảo mật secrets hoàn chỉnh.
- [ ] Tôi kiểm tra `docker compose config` và `docker inspect .Mounts` trước khi kết luận nguyên nhân lỗi.
- [ ] Tôi không để container chạy quyền quá rộng hoặc ghi vào thư mục host nhạy cảm.
- [ ] Tôi không xóa thư mục host hay volume khi chưa xác minh đường dẫn, nguồn dữ liệu và backup.

**Ghi nhớ:** Bind mount là **liên kết trực tiếp đến đường dẫn host**, không phải bản sao vô hại. Cú pháp ngắn có thể **tự tạo directory source sai** khi file không tồn tại; mount RW có thể **ghi đè hoặc xóa dữ liệu thật trên host**. Với file bắt buộc chỉ để đọc, ưu tiên dạng dài với **`create_host_path: false` + `read_only: true`**, xác minh đúng loại/path trước khi `up`. Với dữ liệu tạm có thể mất, dùng **tmpfs** phù hợp và chấp nhận rằng recreate container sẽ xóa nội dung. Sự cẩn trọng ở ranh giới filesystem này là nền tảng để Docker Compose tái tạo được, an toàn và dễ khắc phục sự cố.
