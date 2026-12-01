# Hiểu đường dẫn tương đối, đường dẫn tuyệt đối và thư mục gốc để phân giải

> **Chương:** Bind mount và tmpfs  
> **Module:** DEVOPS_DOCKER_COMPOSE — Khai báo và vận hành stack Docker Compose nhiều container gồm service, network, volume, biến môi trường và healthcheck; tổ chức môi trường phát triển và kiểm thử tích hợp có thể tái tạo.

Trong Docker Compose, cấu hình `./src:/app` trông đơn giản: chia sẻ source code với container. Nhưng **`./src` được tính từ thư mục nào** khi bạn chạy lệnh ở một vị trí khác? Nếu dùng `-f compose.yaml -f overrides/dev.yaml`, liệu `./src` bên trong `dev.yaml` được tính từ `overrides/`? Một đường dẫn như `data:/var/lib/data` có phải bind mount cùng kiểu với `./data:/var/lib/data`? Và với `tmpfs`, “đường dẫn nguồn” nằm ở đâu?

Các câu hỏi này quyết định container có thật sự đọc đúng cấu hình, artifact, source code hay dữ liệu bền vững hay không. Một đường dẫn giải sai có thể dẫn đến **mount nhầm thư mục**, tạo thư mục trống ngoài ý muốn, che khuất file trong image, lỗi `permission denied`, hoặc nghiêm trọng hơn là cấp quyền đọc/ghi vào một thư mục host chứa secrets.

Bài học tập trung vào **cách phân giải đường dẫn** cho bind mount và tmpfs trong Docker Compose, phân biệt rõ **ngữ cảnh CLI, Compose file, host/daemon và container**. Nội dung có ví dụ nhiều file `-f`, cách kiểm chứng bằng `docker compose config` và `docker inspect`, cùng một bài thực hành Alpine không sử dụng thông tin nhạy cảm.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài học, bạn có thể:

1. Nhận ra đường dẫn nào là **source trên host**, đường dẫn nào là **target trong container**, và đường dẫn nào là **tên volume logic**.
2. Giải thích cách Compose giải quyết source bind mount **tương đối** khi dùng một file hoặc nhiều file `-f`.
3. Biết tác động của thư mục làm việc (PWD), `--project-directory`, file Compose đầu tiên và đường dẫn tuyệt đối.
4. Viết mount bằng short/long syntax, chủ động tránh việc tạo host directory khi đánh sai đường dẫn.
5. Phân biệt tmpfs target với bind source; hiểu tmpfs không có đường dẫn source host và không giữ dữ liệu qua vòng đời container.
6. Kiểm tra source/target thực tế trên Docker Engine và đánh giá hạn chế khi sử dụng Docker Desktop, WSL, Windows containers hoặc remote daemon.
7. Sử dụng nguyên tắc chọn path trong stack API, database, worker, CI và local development mà không mount nhầm dữ liệu.

**Chuẩn bị:** Docker Compose V2 và Docker Engine/Docker Desktop. Các lệnh kiểm tra cấu hình có thể thực hiện trước khi tạo container; thực hành `up`/`exec` cần daemon hoạt động:

```bash
docker compose version
docker version
```

Ví dụ sử dụng Linux container `alpine:3.20`; lần chạy đầu có thể cần tải image. Tạo thư mục bài lab **riêng**, không dùng đường dẫn tới dữ liệu production.

## 2. Bốn hệ quy chiếu đường dẫn khác nhau

Muốn hiểu một cấu hình mount, đừng gộp các đường dẫn lại thành khái niệm mơ hồ “thư mục hiện tại”.

```text
Terminal / CI shell
  PWD: /work/repo
        |
        +-- Gọi: docker compose -f deploy/compose.yaml up
        |
        v
Compose file (file đầu / base)
  /work/repo/deploy/compose.yaml
  Thư mục gốc mặc định cho bind source tương đối:
  /work/repo/deploy
        |
        +-- source: ./assets
        |       -> /work/repo/deploy/assets
        |
        v
Docker Engine / host file sharing
  Bind mount nguồn được phân giải, phải truy cập được từ daemon
        |
        v
Container
  target: /opt/app/assets
  -> Đường dẫn TUYỆT ĐỐI bên trong container

tmpfs:
  target: /run/temporary
  -> Không có source path trên host để phân giải
```

| Khái niệm | Ví dụ | Nó điều khiển gì? |
|---|---|---|
| **PWD** | `/work/repo` | Nơi shell đang đứng; tác động đến việc tìm file `-f` và đường dẫn CLI như `--env-file` |
| **Base directory của Compose** | `/work/repo/deploy` | Cơ sở phân giải các đường dẫn tương đối trong cấu hình Compose khi dùng file |
| **Bind source** | `./assets` hoặc `/srv/app/assets` | Thư mục/file nguồn ở phía host/daemon mà Docker sẽ mount |
| **Mount target** | `/opt/app/assets` | Vị trí **bên trong container**, không tính từ PWD hay `WORKDIR` |
| **Named volume source** | `db_data` | Tên tài nguyên volume Docker, **không phải host path tương đối** |
| **Tmpfs target** | `/run/temporary` | Đích mount tạm trong container; **không có bind source** |

Một service có thể cùng lúc dùng nhiều loại mount: bind mount source code cho live reload, named volume cho PostgreSQL, tmpfs cho file tạm. Quy tắc giải đường dẫn khác nhau giữa các loại, nên phải nhận diện loại mount **trước** khi tính đường dẫn.

## 3. Cách Compose phân biệt bind source và named volume

### 3.1. Short syntax: dấu `./` có ý nghĩa

Giả sử file `compose.yaml` nằm trong `/work/project`:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - ./data:/data
      - ../shared:/shared:ro
      - /srv/assets:/assets:ro
      - app_data:/state

volumes:
  app_data: {}
```

| Cấu hình short | Loại mount | Cách hiểu nguồn |
|---|---|---|
| `./data:/data` | **Bind** | `/work/project/data` |
| `../shared:/shared:ro` | **Bind** | `/work/shared` |
| `/srv/assets:/assets:ro` | **Bind** | Đường dẫn tuyệt đối trên host Linux/daemon |
| `app_data:/state` | **Named volume** | Volume logic `app_data` của Compose project |
| `/cache` (chỉ đích) | **Anonymous volume** | Docker tạo volume không có tên nguồn logic trong Compose |

Với short syntax, đường dẫn host **tương đối** nên bắt đầu bằng `.` hoặc `..`, ví dụ `./data` hoặc `../shared`, để phân biệt rõ với named volume. Viết `data:/data` thường có nghĩa mount **volume tên `data`**, không phải thư mục `./data` của repository.

**Hãy viết rõ mục đích**, đừng dựa vào việc Docker “đoán”:

```yaml
# Bind: source trên host
volumes:
  - ./data:/data
```

Khác với:

```yaml
# Named volume: source do Docker quản lý
volumes:
  - data:/data
```

Đoạn thứ hai chỉ hợp lệ như ví dụ Compose đầy đủ khi named volume `data` được khai báo ở top-level `volumes` hoặc được cấu hình theo schema phù hợp.

### 3.2. Dấu `:ro` không thay đổi cách phân giải source

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - ./config:/etc/api:ro
```

`:ro` đặt mount ở chế độ read-only trong container, nhưng **không** làm `./config` được tính từ `/etc/api` hay từ `WORKDIR` của image. Source vẫn là đường dẫn host tương đối với base directory của Compose, target vẫn là đường dẫn tuyệt đối trong container.

`:ro` cũng không ngăn user/process khác trên host sửa file nguồn. Nó chỉ giới hạn việc ghi **qua mount đó** từ container theo quy tắc hệ thống file.

### 3.3. Long syntax loại bỏ nhiều sự mơ hồ

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /etc/api
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: api_data
        target: /var/lib/api

volumes:
  api_data: {}
```

- `type: bind` làm rõ nguồn là **file/thư mục host**.
- `source: ./config` vẫn được giải theo base directory của Compose; long syntax **không** biến source tương đối thành source tính từ target.
- `target: /etc/api` là vị trí trong container.
- `create_host_path: false` giúp phát hiện host source không tồn tại thay vì âm thầm tạo thư mục do gõ sai.
- `type: volume` và `source: api_data` tham chiếu volume Docker, không phải đường dẫn host.

Long syntax đặc biệt có ích trong tài liệu nội bộ và CI vì khi review, người đọc không phải suy luận từ dấu hai chấm xem mount là loại gì.

## 4. Một Compose file: đường dẫn tương đối được tính từ đâu?

### 4.1. Thư mục cha của Compose file làm gốc mặc định

Ví dụ:

```text
/home/dev/catalog/
  source/
  deploy/
    compose.yaml
    config/
      app.yaml
```

Nội dung `deploy/compose.yaml`:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - ./config:/etc/api:ro
      - ../source:/opt/app/source
```

Nếu bạn chạy từ `/home/dev/catalog`:

```bash
docker compose -f deploy/compose.yaml config
```

hai bind source được giải như sau:

```text
./config  -> /home/dev/catalog/deploy/config
../source -> /home/dev/catalog/source
```

**Không phải**:

```text
./config -> /home/dev/catalog/config
```

vì PWD ở ví dụ là `/home/dev/catalog` nhưng base path của Compose file là `/home/dev/catalog/deploy`.

### 4.2. Đổi nơi chạy lệnh không nhất thiết đổi bind source

Nếu chuyển terminal tới `deploy/`:

```bash
cd deploy
docker compose -f compose.yaml config
```

vẫn sẽ có source `deploy/config` và `catalog/source`. Với một file Compose có vị trí cố định, việc đổi PWD rồi chỉnh lại đường dẫn `-f` đúng cách **không làm bind mount tự đổi sang thư mục mới**.

PWD **vẫn quan trọng** vì:

- Đường dẫn tương đối truyền cho `-f` phải tìm được tệp Compose mong muốn.
- Đường dẫn tương đối sau CLI `--env-file` được tính theo thư mục làm việc khi gọi lệnh.
- Cách tìm file Compose mặc định, file `.env` và project directory có thể phụ thuộc vị trí gọi lệnh và các tùy chọn.

Đừng gộp các quy tắc này lại: **đường dẫn CLI** và **đường dẫn bên trong mô hình Compose** không phải lúc nào cũng có cùng gốc.

### 4.3. Khi không dùng `-f`

Nếu chạy `docker compose up` trong một thư mục chứa `compose.yaml`, Compose tìm file cấu hình theo cơ chế mặc định. Nếu chạy ở nơi khác, nó có thể tìm file ở thư mục cha hoặc một đường dẫn được chỉ định qua `COMPOSE_FILE` tùy ngữ cảnh.

Để tránh chạy nhầm stack và mount nhầm host path, các script vận hành nên chỉ rõ file Compose bằng `-f` hoặc cố định thư mục làm việc dự kiến. Trước `up`, xác nhận lại `docker compose config`.

## 5. Nhiều file `-f`: file đầu tiên là cơ sở phân giải

Một dự án thường tách cấu hình chung và override:

```text
project/
  compose.yaml
  host-data/
  overrides/
    dev.yaml
```

File `project/compose.yaml`:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
```

File `project/overrides/dev.yaml`:

```yaml
services:
  app:
    volumes:
      - ./host-data:/mnt/host
```

Chạy từ thư mục `project/`:

```bash
docker compose -f compose.yaml -f overrides/dev.yaml config
```

`./host-data` trong `overrides/dev.yaml` được giải theo **thư mục cha của file Compose đầu tiên** (`project/compose.yaml`), vì các file khi merge dùng chung một base path. Kết quả là:

```text
project/host-data
```

**Không phải:**

```text
project/overrides/host-data
```

### 5.1. Tại sao Compose chọn một base path?

Các file override được thiết kế để ghép/thay đổi mô hình Compose. Khi cùng một service có cấu hình ở nhiều file, Docker Compose xử lý chúng thành một mô hình chung. Để tránh việc cùng một biểu thức `./data` mang hai ý nghĩa tùy file khai báo, Compose dùng **base path của file đầu tiên trong danh sách `-f`** theo cơ chế file merge thông thường.

Đây là nguồn lỗi phổ biến khi một kỹ sư đặt `./config` trong `overrides/dev.yaml` rồi tạo thư mục `overrides/config`, nhưng thực tế Compose đang mount `project/config`.

### 5.2. Đổi thứ tự `-f` có thể đổi ý nghĩa

```bash
# Dự kiến:
docker compose -f compose.yaml -f overrides/dev.yaml config
```

Không nên tùy tiện đảo thành `-f overrides/dev.yaml -f compose.yaml`. File đầu tiên vừa là **cơ sở phân giải path**, vừa có vai trò trong thứ tự merge; thay đổi thứ tự có thể khiến model cuối khác với mục đích thiết kế.

Với các file override được tổ chức theo môi trường, giữ một file base ổn định và thứ tự `-f` nhất quán giữa local và CI.

### 5.3. `--project-directory`: thay base directory khi cần

Docker Compose hỗ trợ tùy chọn CLI `--project-directory` để chỉ định project directory thay cho giá trị mặc định (thường là thư mục của file Compose đầu tiên). Tùy chọn này cũng có thể tác động đến việc giải quyết các đường dẫn tương đối trong cấu hình.

Ví dụ về cú pháp, với điều kiện đường dẫn thật tồn tại:

```bash
docker compose \
  --project-directory /absolute/path/to/project \
  -f /absolute/path/to/project/compose.yaml \
  config
```

Khi đặt `--project-directory`, hãy coi đây là **một thay đổi có chủ đích của base path**, không đơn thuần là cách đổi tên project. Luôn chạy `config` để xác nhận mọi bind source, build context, file cấu hình và volume path đúng thư mục dự kiến.

Một số mô hình Compose đặc biệt như `-f -` (đọc Compose file từ standard input) có quy tắc dùng PWD làm cơ sở. Đừng dựa vào một shell pipeline hoặc việc chạy từ thư mục bất kỳ rồi cho rằng đường dẫn vẫn được giải như khi đọc file từ ổ đĩa.

## 6. Đường dẫn tuyệt đối: rõ ràng hơn nhưng kém di động

### 6.1. Đường dẫn tuyệt đối trên Linux

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: /srv/myapp/artifacts
        target: /artifacts
        bind:
          create_host_path: false
```

`source: /srv/myapp/artifacts` **không cần ghép với thư mục chứa Compose file**. Nhưng nó chỉ hoạt động nếu đường dẫn đó tồn tại và Docker daemon có thể dùng nó. Nếu laptop, CI runner và production host không có cùng cấu trúc thư mục, cấu hình sẽ khó dùng lại.

Một đường dẫn host tuyệt đối nên được sử dụng khi môi trường triển khai quy định rõ thư mục mount, ví dụ một máy build chuyên dụng có partition lưu artifact riêng. Không dùng path tuyệt đối cá nhân như `/home/alice/project` làm mặc định cho tài liệu chia sẻ nhiều người.

### 6.2. Windows và Docker Desktop

Trên Windows, đường dẫn tuyệt đối có thể có dạng `C:\work\project\data`; các ký tự `:` và `\` khiến short syntax khó đọc hoặc bị xử lý khác giữa shell, YAML và runtime. Với Compose hỗ trợ Windows host path, ưu tiên long syntax và dấu nháy rõ ràng:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: 'C:\work\project\data'
        target: /data
```

Đây là **ví dụ đặc thù Windows host**, không phải đường dẫn hợp lệ để sao chép nguyên xi lên native Linux Engine. Docker Desktop chạy Linux containers có cơ chế chia sẻ đường dẫn từ Windows/macOS vào Linux VM; đường dẫn mà Docker daemon nhìn thấy có thể khác biểu diễn trên host. Phải xác minh bằng `docker compose config` và mount thực tế.

Trên Windows PowerShell, nên dùng đường dẫn mà Compose/Docker Desktop của phiên bản đang sử dụng hỗ trợ. Khi làm việc trong WSL, hãy nhất quán giữa đường dẫn Linux trong distro (`/home/...`) và đường dẫn Windows (`C:\...`); tránh kết hợp ngẫu nhiên vì có thể làm mount sai hoặc giảm hiệu năng.

### 6.3. Remote Docker context: máy gọi CLI không nhất thiết là máy chứa source

Một bind mount do **Docker daemon** thực hiện. Với một Docker Engine từ xa, đường dẫn host của mount cần có ý nghĩa **ở phía daemon** (hoặc được môi trường phân phối file hỗ trợ), không phải chỉ tồn tại trên laptop người gọi CLI.

Ví dụ: bạn chạy Docker CLI trên laptop nhưng chọn Docker context trỏ tới server `build-01`. Đường dẫn `/home/me/workspace` trên laptop **không tự xuất hiện** trên server. Một bind source chỉ đúng với filesystem laptop sẽ gây lỗi hoặc gắn vào đường dẫn khác trên server.

Compose Specification giới hạn **đường dẫn host tương đối** cho các trường hợp triển khai trên **container runtime cục bộ**; triển khai không phải local có thể từ chối relative host paths. Khi dùng remote daemon, hãy ưu tiên backend lưu trữ/volume hoặc giải pháp đưa artifact tới host thật một cách có kiểm soát.

## 7. Đường dẫn đích luôn được hiểu trong container

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    working_dir: /app
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /etc/myapp
```

`working_dir: /app` **không** khiến `target: /etc/myapp` được tính từ `/app`. Target là đường dẫn tuyệt đối bên trong container. Tương tự:

- `WORKDIR /app` trong Dockerfile không quyết định base của bind source trên host.
- `pwd` trong một shell mà bạn mở bằng `docker compose exec` là working directory của process, không phải vị trí source mount.
- Source và target có thể có tên khác nhau, không cần trùng thư mục.

**Sai tư duy:** “Tôi đang ở `/app` trong container, nên `./data:/data` lấy source từ `/app/data`.” Source `./data` được Compose phân giải ở phía host, **không** qua filesystem trong container.

### 7.1. Mount có thể che khuất file có sẵn trong image

Nếu image có `/app/config.yaml`, sau đó bind một thư mục host rỗng vào `/app`, file trong image sẽ bị **che** tại mount point. Không nhất thiết file image bị xóa; bạn đang nhìn một filesystem đã được mount đè.

Một lỗi thực tế khác là mount `./source:/app` khi image có dependency ở `/app/node_modules`: bind mount có thể che các dependency đó, khiến ứng dụng báo thiếu package. Hãy chọn chính xác target hoặc đặt dependency/cache ở một vị trí/mount riêng.

### 7.2. Source là file hay thư mục?

Khi mount một **file** như `./config/app.yaml` vào `/etc/app/app.yaml`, file nguồn cần thực sự tồn tại và là file. Khi mount một **thư mục** `./config` vào `/etc/app`, source cần là thư mục. Không nên tạo trống một host directory rồi mount vào vị trí container **đang mong đợi một file**.

Với bind source bị gõ sai, short syntax Compose có thể tạo một thư mục mới do tương thích cũ; khi target đòi file, kết quả có thể là lỗi `not a directory` hoặc một mount không như kỳ vọng. Long syntax với `create_host_path: false` giúp bắt lỗi sớm.

## 8. Tmpfs: chỉ có target trong container, không có source host

Tmpfs khác hoàn toàn với bind mount.

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "3600"]
    tmpfs:
      - /run/work
```

`/run/work` ở đây là **đường dẫn mount bên trong container**. Không có tệp/thư mục nguồn trên host như `./run/work` hoặc `/srv/run/work` để Compose giải quyết. Vì vậy câu hỏi “`tmpfs` lấy source tương đối từ đâu?” không áp dụng.

### 8.1. Dùng long syntax cho tmpfs

Compose volume mount long syntax cũng có thể mô tả tmpfs:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: tmpfs
        target: /run/work
        tmpfs:
          size: 16777216
```

Ví dụ đặt kích thước giới hạn khoảng 16 MiB. Tùy phiên bản/nền tảng, hỗ trợ tham số và cách áp giới hạn thực tế cần được kiểm tra với Docker daemon đang chạy.

**Nhận diện rõ:**

| Trường | Bind mount | Tmpfs |
|---|---|---|
| `source` | Có, là path host/daemon | **Không** |
| `target` | Có, là đường dẫn container | Có, là đường dẫn container |
| Phải phân giải `./` theo base Compose? | **Có**, nếu source tương đối | **Không**, vì không có source |
| Dữ liệu sau container stop/recreate | Phụ thuộc dữ liệu host, thường còn | **Không còn** |
| Mục tiêu phổ biến | Source code, config, artifact, file host | File tạm, scratch, dữ liệu không cần persistence |

### 8.2. Tmpfs không phải named volume và không tự bảo đảm bí mật

Tmpfs thường tồn tại trong bộ nhớ/kernel của Linux container runtime, không phải dữ liệu trong image hay named volume. Nó chỉ tồn tại trong vòng đời mount; khi container dừng hoặc bị xóa, dữ liệu tmpfs không tồn tại để được mount lại như named volume.

Tuy nhiên, tmpfs **không tự biến một ứng dụng thành môi trường an toàn tuyệt đối**: dữ liệu có thể đi qua swap tùy cấu hình host, chương trình có thể log/in nội dung, process có quyền có thể đọc file, và container có thể có quyền/mount khác. Với secret, ưu tiên cơ chế Compose secrets hoặc secret store được phép; tmpfs là lựa chọn cho dữ liệu tạm, không thay thế quản lý credential.

Trên Windows containers và các môi trường Docker đặc biệt, tính năng tmpfs có thể không được hỗ trợ theo cách của Linux. Hãy kiểm tra OS của daemon/container trước khi sử dụng.

## 9. Tệp `.env`, `--env-file` và nội suy đường dẫn

Compose có thể nội suy biến vào giá trị `source`:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: "${HOST_DATA_DIR:-./host-data}"
        target: /data
        bind:
          create_host_path: false
```

Ở đây có **hai bước khác nhau**:

1. Compose nội suy `${HOST_DATA_DIR:-./host-data}` từ shell/`.env`/`--env-file`, hoặc dùng fallback `./host-data`.
2. Nếu kết quả là source **tương đối**, Compose phân giải nó theo **base directory của cấu hình Compose**, không phải mặc nhiên theo nơi đặt tệp `.env`.

Giả sử `env/dev.env` chứa:

```dotenv
HOST_DATA_DIR=./data-dev
```

Chạy:

```bash
docker compose --env-file ./env/dev.env config
```

Giá trị `./data-dev` là một **giá trị được truyền vào cấu hình**, không phải chỉ thị “lấy thư mục `data-dev` bên cạnh file `env/dev.env`”. Nếu nó còn tương đối sau nội suy, base để resolve vẫn theo Compose model.

**Phân biệt:** Đường dẫn **tới file `--env-file`** được giải theo PWD khi gọi CLI; còn **giá trị source bind tương đối nằm bên trong file đó**, sau khi nội suy vào Compose, theo base path của Compose. Đây là hai đường dẫn khác nhau.

Để tránh nhầm trong CI:

- Đặt path rõ ràng, có thể dùng absolute path nếu runner/daemon có layout cố định.
- Giữ thứ tự `-f` và `--project-directory` nhất quán.
- Không cố dùng `~` làm tên viết tắt home trong Compose rồi giả định shell sẽ luôn mở rộng; nếu cần, cung cấp đường dẫn thực đã được xác minh.
- Không đưa dữ liệu nhạy cảm vào biến được in trong `docker compose config` hoặc log; mount một host path chứa secret có thể làm lộ cả cây thư mục.

## 10. Source tồn tại, symlink và quyền truy cập

### 10.1. Hạn chế việc tự tạo host directory

Short syntax như:

```yaml
volumes:
  - ./data:/data
```

có thể tạo host directory `./data` nếu nó chưa tồn tại, nhằm tương thích cách hoạt động lịch sử. Điều này tiện cho demo nhưng nguy hiểm nếu bạn **gõ nhầm source**. Một service có thể khởi động với thư mục rỗng và ứng dụng tưởng dữ liệu đã bị mất.

Đối với đường dẫn bắt buộc tồn tại, ưu tiên:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /etc/app
        read_only: true
        bind:
          create_host_path: false
```

Khi `./config` không có, Compose/daemon báo lỗi thay vì âm thầm tạo một directory rỗng. Hãy tạo và kiểm tra nguồn đúng mục đích **trước** khi `up`.

### 10.2. Path traversal và symlink

`../` là cú pháp hợp lệ để trỏ lên thư mục cha, nhưng một path như `../../../../` có thể mở phạm vi mount vượt khỏi repository. Ngoài ra, nguồn bind có thể đi qua **symbolic link** ở phía host. Nếu symlink hoặc directory target thay đổi, Docker có thể gắn tới vị trí không như người review nghĩ ban đầu.

Hãy review **đường dẫn đã được chuẩn hóa và nơi nó trỏ tới**. Trong môi trường nhiều người dùng, không mount thư mục cấp cao như `/`, toàn bộ `/home` hoặc thư mục chứa SSH keys/secrets khi không thật sự cần. Kiểm soát quyền Docker daemon vì user có quyền tạo bind mount rộng có khả năng truy cập dữ liệu rất nhạy cảm trên host.

### 10.3. UID/GID, read-only và host file sharing

Một bind mount đúng path vẫn có thể báo `permission denied` nếu process container chạy dưới UID/GID không có quyền đọc/ghi source. Trên Linux native, các UID/GID và permission bits rất quan trọng; trên Docker Desktop có thêm lớp chia sẻ file và chính sách cấp quyền của macOS/Windows.

Không dùng `chmod -R 777` hoặc cho toàn container chạy root như giải pháp mặc định. Xác định:

1. User thực của process trong container.
2. Owner/quyền của file hoặc thư mục nguồn.
3. Mount có `read_only` hay không.
4. Docker context và quyền truy cập file tại daemon.

## 11. Thực hành tái tạo: kiểm tra path từ hai Compose file

Bài lab được thiết kế để kiểm tra chính xác chủ đề **base directory của Compose**, đồng thời so sánh bind source, named volume và tmpfs. Dùng giá trị text vô hại, không cần database hoặc secrets.

### 11.1. Tạo cấu trúc thư mục

Tạo thư mục riêng `compose-path-lab`:

```text
compose-path-lab/
  compose.yaml
  config/
    message.txt
  host-data/
  override-data/
  overrides/
    dev.yaml
```

Trên Bash:

```bash
mkdir -p compose-path-lab/config \
         compose-path-lab/host-data \
         compose-path-lab/override-data \
         compose-path-lab/overrides
cd compose-path-lab
printf 'Hello from root config\n' > config/message.txt
```

Trên PowerShell, tạo các thư mục tương đương bằng `New-Item -ItemType Directory -Force`, chuyển vào `compose-path-lab` và tạo `config/message.txt` chứa dòng `Hello from root config`. Không tạo file ở thư mục `overrides/config` vì lab cố ý kiểm tra gốc của file Compose đầu tiên.

### 11.2. Tạo file base `compose.yaml`

```yaml
name: compose-path-lab

services:
  inspector:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./host-data
        target: /mnt/host
        bind:
          create_host_path: false
      - type: bind
        source: ./config/message.txt
        target: /mnt/message.txt
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: lab_data
        target: /mnt/volume
      - type: tmpfs
        target: /mnt/scratch
        tmpfs:
          size: 16777216

volumes:
  lab_data: {}
```

**Giải thích:**

- `./host-data` và `./config/message.txt` được giải từ thư mục của `compose.yaml`.
- `/mnt/host` và `/mnt/message.txt` là **container targets**, không có liên quan đến PWD của host.
- `lab_data` là named volume, không phải thư mục `compose-path-lab/lab_data`.
- `/mnt/scratch` là tmpfs target, **không có source path host**.
- `create_host_path: false` làm lab báo lỗi sớm nếu quên tạo source.

Lab giả định Linux containers có hỗ trợ tmpfs. Nếu nền tảng không hỗ trợ, hãy bỏ đúng đoạn `type: tmpfs` để tiếp tục phần kiểm chứng bind source và base path.

### 11.3. Tạo override `overrides/dev.yaml`

```yaml
services:
  inspector:
    environment:
      LAB_MODE: "from-override"
    volumes:
      - type: bind
        source: ./override-data
        target: /mnt/override
        bind:
          create_host_path: false
```

**Điểm cốt lõi:** `source: ./override-data` trong `overrides/dev.yaml` trỏ tới **`compose-path-lab/override-data`**, **không** phải `compose-path-lab/overrides/override-data`, vì file base `compose.yaml` được nêu đầu tiên trong `-f`.

### 11.4. Xem cấu hình trước khi tạo container

Từ thư mục `compose-path-lab`:

```bash
docker compose -f compose.yaml -f overrides/dev.yaml config --quiet
docker compose -f compose.yaml -f overrides/dev.yaml config
```

Quan sát các `source` bind trong output `config`; với Docker Compose V2 thông thường, đường dẫn này được phân giải thành đường dẫn tuyệt đối theo base path. Bạn nên thấy nguồn tương ứng:

```text
<ABS>/compose-path-lab/host-data
<ABS>/compose-path-lab/config/message.txt
<ABS>/compose-path-lab/override-data
```

Đây là **ví dụ đường dẫn**, không phải output y nguyên của `config`. Với cấu hình chuẩn hóa, `volume` có `source: lab_data` và `tmpfs` chỉ có `target: /mnt/scratch`.

Để quan sát mô hình khi **không tự resolve path**, phiên bản Compose hỗ trợ:

```bash
docker compose -f compose.yaml -f overrides/dev.yaml config --no-path-resolution
```

Nếu phiên bản của bạn không hỗ trợ tùy chọn, dùng `docker compose config --help` để kiểm tra khả năng tương ứng; không tự giả định cờ này có mặt ở mọi bản Compose.

### 11.5. Khởi động và kiểm tra bên trong container

```bash
docker compose -f compose.yaml -f overrides/dev.yaml up -d inspector
docker compose -f compose.yaml -f overrides/dev.yaml ps
docker compose -f compose.yaml -f overrides/dev.yaml exec -T inspector sh -c '
  echo "File from bind:"
  cat /mnt/message.txt
  echo "Mount destinations:"
  for path in /mnt/host /mnt/override /mnt/volume /mnt/scratch; do
    test -d "$path" && echo "$path: present"
  done
'
```

Kỳ vọng:

- `cat /mnt/message.txt` in `Hello from root config` vì file nguồn là `config/message.txt` của thư mục base.
- `/mnt/host`, `/mnt/override`, `/mnt/volume` và `/mnt/scratch` đều có mặt.
- `docker compose ... exec -T inspector printenv LAB_MODE` trả `from-override`, chứng minh file override đã được merge vào model.

### 11.6. Ghi thử vào bind mount và so với tmpfs

```bash
docker compose -f compose.yaml -f overrides/dev.yaml exec -T inspector sh -c '
  echo "from container" > /mnt/override/from-container.txt
  echo "temporary" > /mnt/scratch/temporary.txt
  echo "named" > /mnt/volume/persistent.txt
'
```

Sau đó quan sát `override-data/from-container.txt` từ máy host. File đó tồn tại ở thư mục **gốc project** chứ không nằm trong `overrides/`. Không tìm thấy nội dung tmpfs trong một thư mục source host tương ứng, vì tmpfs không có bind source.

Thử recreate:

```bash
docker compose -f compose.yaml -f overrides/dev.yaml up -d --force-recreate inspector
docker compose -f compose.yaml -f overrides/dev.yaml exec -T inspector sh -c '
  test -f /mnt/override/from-container.txt && echo "bind: persisted"
  test -f /mnt/volume/persistent.txt && echo "volume: persisted"
  test ! -e /mnt/scratch/temporary.txt && echo "tmpfs: cleared"
'
```

Kỳ vọng cả ba thông báo tương ứng. **Recreate** làm tmpfs trống trở lại; bind mount và named volume vẫn dùng dữ liệu nằm ngoài writable layer của container.

### 11.7. Xem mount thực tế bằng Docker inspect

```bash
docker compose -f compose.yaml -f overrides/dev.yaml ps -q inspector
```

Lấy ID vừa trả về để thay `CONTAINER_ID` dưới đây:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

Trong `.Mounts`, tập trung xem:

| Thuộc tính | Ý nghĩa |
|---|---|
| `Type` | `bind`, `volume` hoặc `tmpfs` |
| `Source` | Path nguồn mà daemon đã mount (với bind); volume có nguồn riêng do Docker quản lý |
| `Destination` | Đường dẫn đích trong container |
| `Name` | Tên volume Docker (nếu `Type=volume`) |
| `RW` | Mount có quyền ghi hay không |

Không dùng mountpoint nội bộ của Docker volume để chỉnh sửa trực tiếp dữ liệu trên host khi container đang hoạt động; xem thông tin này chủ yếu để chẩn đoán.

### 11.8. Chạy lệnh từ thư mục khác nhưng vẫn cùng base

Chuyển vào `compose-path-lab/overrides` rồi kiểm tra:

```bash
cd overrides
docker compose -f ../compose.yaml -f dev.yaml config
```

Vì file **đầu** vẫn là `../compose.yaml` nằm ở gốc `compose-path-lab`, `./override-data` trong `dev.yaml` vẫn trỏ về `compose-path-lab/override-data`, dù PWD lúc này là `compose-path-lab/overrides`.

Sau phép thử, quay lại thư mục gốc để cleanup:

```bash
cd ..
docker compose -f compose.yaml -f overrides/dev.yaml down
```

`down` mặc định xóa container/network của project nhưng **không tự xóa named volume** `lab_data` hay file `override-data/from-container.txt` trên host. Chỉ xóa dữ liệu bài lab khi bạn biết chắc không cần giữ; không mặc định thêm `-v` vào cleanup trên hệ thống có dữ liệu quan trọng.

## 12. Các lỗi thường gặp khi phân giải đường dẫn

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
|---|---|---|
| Thư mục host rỗng xuất hiện ngoài ý muốn | Short syntax tự tạo source khi path bị gõ sai | Xem `docker compose config`, dùng `create_host_path: false` |
| `./data` bị lấy từ thư mục khác kỳ vọng | Nhầm PWD với base Compose hoặc file `-f` đầu | Xem thứ tự `-f` và đường dẫn `source` sau `config` |
| Override file trong `overrides/` không thấy `./config` | Source của override giải theo base của **file đầu** | Tạo thư mục ở base đúng hoặc sửa source thành path từ base |
| Container không thấy config file dù file có trên host | Bind sai source, source là directory thay vì file, mount che nội dung image | Xem `.Mounts` và loại file/dir nguồn |
| `not a directory` hoặc `is a directory` | Mount file lên thư mục hoặc ngược lại; đường dẫn bị tự tạo | Kiểm tra `source` thực, dùng long syntax không auto-create |
| `data:/data` tạo volume mới thay vì chia sẻ `./data` | `data` được hiểu là **named volume** | Đổi thành `./data:/data` hoặc `type: bind` |
| `permission denied` | UID/GID, policy chia sẻ host, read-only | Kiểm tra quyền source, user process và `RW` |
| Bind source tuyệt đối chạy local nhưng lỗi trong CI | Runner/daemon dùng layout filesystem khác | Chuẩn hóa workspace, path hoặc dùng volume/artifact thích hợp |
| Docker context remote không thấy file local | Path phải có nghĩa với daemon ở xa | Không giả định bind mount từ laptop; dùng cơ chế phân phối dữ liệu phù hợp |
| Windows path với dấu `:` được parse khó hiểu | Cú pháp ngắn va chạm ký tự ổ đĩa hoặc shell/YAML quoting | Dùng long syntax, kiểm tra Desktop path mapping |
| Tmpfs trống sau restart/recreate | Đây là hành vi đúng của tmpfs | Không dùng tmpfs để giữ dữ liệu cần bền vững |
| Container có file nhưng host không thấy | File nằm trong writable layer, named volume hoặc tmpfs, không phải bind | Xem `docker inspect .Mounts` và đường dẫn ghi thực tế |
| `docker compose config` có nguồn đúng nhưng app vẫn không đọc được | Lỗi quyền, đường dẫn target sai hoặc ứng dụng không dùng target đó | Kiểm tra chính xác đường dẫn ứng dụng đọc, mount và logs |

### 12.1. Thứ tự xử lý có thể tái sử dụng

```text
File không xuất hiện đúng nơi?
  |
  +-- Có mount bao phủ đường dẫn file trong container không?
  |       |
  |       +-- Không --> file thuộc image/writable layer
  |       |
  |       +-- Có --> Type?
  |                    |
  |                    +-- bind: kiểm tra Source sau khi resolve path
  |                    +-- volume: kiểm tra Name, không nhầm với host dir
  |                    +-- tmpfs: không có source host, dữ liệu tạm
  |
  +-- Bind Source chính xác chưa?
  |       |
  |       +-- Đối chiếu file đầu trong -f / --project-directory
  |       +-- Kiểm tra path tồn tại, file hay directory, symlink
  |
  +-- Mount đúng nhưng app vẫn lỗi?
          |
          +-- Xác minh Target, user/UID/GID, read_only, nội dung file
```

## 13. Lựa chọn đường dẫn theo tình huống

| Tình huống | Cấu hình thường phù hợp | Cần tránh |
|---|---|---|
| Local dev, cần sửa source và thấy ngay trong container | Bind source tương đối như `./src:/app/src` | Viết `src:/app/src` rồi vô tình tạo named volume |
| CI có workspace cố định | Dùng base Compose rõ, `-f` thứ tự ổn định, bind source được resolve và xác minh | Giả định script đang chạy cùng PWD với laptop |
| Cấu hình read-only cho service | Long bind mount với `read_only: true` và `create_host_path: false` | Mount cả repo/secrets hoặc để Docker tạo source trống |
| Database cần dữ liệu bền sau recreate | Named volume tại **đúng data directory** của engine DB | Lưu DB trong writable layer hoặc tmpfs |
| Cache/build artifacts muốn lấy về host | Bind mount một thư mục output rõ ràng | Hard-code home path của một người trong repo dùng chung |
| File tạm không cần lưu | Tmpfs (Linux containers được hỗ trợ) hoặc storage tạm phù hợp | Xem `/run/tmp` là host source khi dùng tmpfs |
| Chia sẻ dữ liệu giữa nhiều service | Named volume hoặc bind mount được quản lý có chủ đích | Cho nhiều writer cùng sửa một file DB không có locking |
| Deploy qua remote Docker context | Storage backend/volume phù hợp với daemon remote; path tuyệt đối của daemon nếu thực sự cần | Mong source trên laptop tự có trên server |
| Windows/macOS Docker Desktop | Kiểm tra file sharing và host path mapping, dùng long syntax cho path phức tạp | Sao chép Linux absolute path và coi chúng tương đương |

Đối với một stack phát triển nhiều container, có thể chọn bind mount cho source API, named volume cho PostgreSQL, tmpfs cho scratch của worker và network mặc định cho kết nối giữa service. **Healthcheck** và `depends_on` xử lý khả năng sẵn sàng tương đối của service, còn mount paths quyết định **file thật sự được lấy từ và ghi tới đâu**.

## 14. Checklist trước khi chạy một cấu hình mount

- [ ] Tôi xác định **file Compose đầu tiên**, thứ tự `-f` và giá trị `--project-directory` nếu có.
- [ ] Tôi biết source bind tương đối đang được giải từ **base path của Compose**, không suy theo vị trí của file override.
- [ ] Tôi phân biệt PWD khi gọi CLI với thư mục chứa file Compose và thư mục của `--env-file`.
- [ ] Tôi viết `./data` hoặc `../shared` nếu muốn bind source tương đối, không nhầm với named volume `data`.
- [ ] Tôi dùng long syntax `type: bind` khi cấu hình cần rõ ràng hoặc có path Windows phức tạp.
- [ ] Tôi biết bind **source** nằm trên host/daemon còn **target** luôn nằm trong container.
- [ ] Tôi không tính target theo Dockerfile `WORKDIR` hay current directory của tiến trình.
- [ ] Tmpfs chỉ có target trong container và không cần/tồn tại source host.
- [ ] Tôi đã kiểm tra source **có tồn tại**, đúng loại file/directory, không đi qua symlink đáng ngờ.
- [ ] Tôi đã cân nhắc `bind.create_host_path: false` để tránh tự tạo thư mục do đánh sai.
- [ ] Tôi kiểm tra read-only, UID/GID và chính sách host file sharing trước khi cấp quyền ghi.
- [ ] Tôi đã chạy `docker compose config --quiet`, xem source paths đã resolve và kiểm tra `docker inspect .Mounts` khi container chạy.
- [ ] Tôi không mount thư mục host chứa secrets một cách quá rộng và không tự bật thêm quyền container để chữa lỗi mount.
- [ ] Tôi đã xác minh Docker context/daemon nằm ở đâu; không giả định remote daemon truy cập được path laptop.
- [ ] Với dữ liệu quan trọng, tôi ưu tiên named volume/storage thích hợp và có phương án backup/restore riêng.

**Câu hỏi tự kiểm tra**

1. Nếu `compose.yaml` nằm ở `/work/repo/deploy`, bạn đứng ở `/work/repo` rồi chạy `docker compose -f deploy/compose.yaml config`, `./config` trong bind source trỏ tới đâu?
2. Sự khác nhau giữa `./data:/data`, `data:/data` và `/cache` trong short syntax là gì?
3. Vì sao một source `./override-data` viết trong `overrides/dev.yaml` vẫn được giải từ thư mục của `compose.yaml` nếu file đó đứng đầu trong danh sách `-f`?
4. `--project-directory` thay đổi điều gì cần kiểm tra lại trong các bind mounts?
5. `WORKDIR /app` của Dockerfile có làm `target: /etc/app` được giải từ `/app` hay không?
6. Một file source gõ sai biến thành thư mục trống sau `up`. Tùy chọn nào có thể giúp phát hiện lỗi này sớm?
7. Vì sao `tmpfs: ["/run/work"]` không có khái niệm “source `./run/work` trên host”?
8. Tại sao path tuyệt đối `/srv/data` có thể chạy được trên Linux Engine cục bộ nhưng thất bại với Docker context từ xa?
9. Khi source lấy từ `${HOST_DATA_DIR}` trong một file `--env-file`, gốc để giải path **sau nội suy** có nhất thiết là thư mục chứa file env không?
10. Vì sao named volume phù hợp hơn tmpfs để giữ database sau khi service được recreate?

## Tài liệu tham khảo chính thức

- [Docker Compose — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Compose — Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Docker Compose — Merge configuration files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Docker Compose CLI — docker compose và --project-directory](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Compose Specification — Service volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Compose Specification — tmpfs của service](https://docs.docker.com/reference/compose-file/services/#tmpfs)
- [Docker Engine — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker CLI — Container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)

**Ghi nhớ:** Với **bind mount**, source tương đối được giải từ **base directory của cấu hình Compose** (thông thường là thư mục của file `-f` đầu tiên), không đơn thuần từ PWD hay thư mục chứa override. Source tuyệt đối chỉ rõ một path ở phía host/daemon; **target luôn là path trong container**. Với **tmpfs**, chỉ có target, hoàn toàn không có source host để phân giải. Luôn xem mô hình đã resolve bằng `docker compose config` và mount thực bằng `docker inspect` trước khi tin rằng container đang đọc hoặc ghi đúng chỗ.
