# Nhận diện bind mount phụ thuộc filesystem của máy chạy Docker daemon

> **Chương:** Quản lý nhiều môi trường  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Trên laptop, một ứng dụng Docker Compose đọc được file cấu hình nhờ dòng `./config:/app/config:ro`. Khi chuyển chính `compose.yaml` sang máy CI, một server từ xa hoặc Docker Desktop chạy qua backend khác, container lại báo `No such file or directory`, đọc nhầm dữ liệu, hoặc nhận một thư mục rỗng tại nơi lẽ ra phải có file. Vì sao cùng source code, cùng image và cùng YAML lại cho kết quả khác nhau?

Lý do thường nằm ở **bind mount**: nó kết nối một đường dẫn trên **filesystem mà Docker daemon có quyền truy cập** với một đường dẫn trong container. Khác với source code được đóng gói vào image hoặc named volume do Docker quản lý, bind mount **phụ thuộc vào máy, đường dẫn, file tồn tại, quyền truy cập và cơ chế chia sẻ filesystem tại thời điểm chạy**. Docker CLI/Compose client có thể thực thi trên một máy, trong khi Docker daemon chạy trên máy khác; hai nơi không mặc nhiên có cùng filesystem.

Ví dụ:

```yaml
services:
  api:
    image: example/api:demo
    volumes:
      - ./config:/app/config:ro
```

Đây chỉ là ví dụ về cú pháp, không phải image runnable. `./config` không có nghĩa Docker sẽ tự tải thư mục trên laptop của bạn lên mọi Docker host từ xa. Compose có quy tắc giải quyết **relative path** và kiểm tra ngữ cảnh triển khai; sau cùng, container chỉ thấy nội dung được mount từ nguồn mà **daemon/runtime thực sự truy cập được**.

Bài học hướng dẫn truy vết đường dẫn từ Compose file đến host mount, phân biệt Docker Engine local, Docker Desktop/WSL, remote context và CI/Docker-in-Docker; giải thích rủi ro short syntax tự tạo thư mục; xây dựng lab chỉ đọc dễ tái tạo; đưa ra tiêu chí chọn bind mount, named volume, image, configs/secrets hoặc cơ chế đồng bộ tệp. Mục tiêu là **không nhầm một stack chạy được trên máy cá nhân với một stack di động giữa các môi trường**.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài này, bạn có thể:

1. Giải thích **filesystem phía Docker daemon** khác filesystem của terminal chạy Docker CLI như thế nào.
2. Phân biệt **bind mount** với **named volume**, **image content**, **tmpfs**, **configs/secrets** và đồng bộ tệp.
3. Hiểu đường dẫn tương đối trong Compose được chuẩn hóa dựa trên **base Compose file/project directory**, thay vì luôn dựa vào thư mục terminal hoặc thư mục override.
4. Nhận diện vì sao relative bind paths không phải lựa chọn mặc định đáng tin cho **non-local deployment**.
5. Sử dụng **long syntax** với `type: bind`, `source`, `target`, `read_only` và `bind.create_host_path: false` để kiểm soát nguồn mount.
6. Kiểm tra `docker context`, `docker compose config`, `docker inspect .Mounts`, file tồn tại và quyền đọc mà **không xóa dữ liệu để thử**.
7. Giải thích khác biệt của Docker Desktop, Linux VM, WSL2, đường dẫn Windows, remote SSH/TCP daemon và Docker-in-Docker.
8. Thực hành lab với một thư mục `fixtures` chỉ đọc, quan sát cùng image nhưng dữ liệu khác theo vị trí source host.
9. Phân tích rủi ro mount Docker socket, home directory, secrets, quyền UID/GID, SELinux và file bị che bởi mount.
10. Chọn thiết kế phù hợp cho local development, CI integration tests, staging và production, có checklist phát hiện rủi ro trước deploy.

**Điều kiện:** Docker Engine hoặc Docker Desktop đang chạy Linux containers, Docker Compose V2 và một terminal:

```bash
docker compose version
docker version
docker context show
```

Lab sử dụng image `python:3.12-alpine`; lần đầu cần kết nối registry để pull image. Phần lệnh dành cho Bash/WSL/macOS trừ khi có ví dụ PowerShell riêng. Chỉ chạy lab trên **Docker daemon local hoặc Docker Desktop được phép dùng**, trong thư mục dữ liệu giả; remote daemon chỉ dùng để phân tích tình huống, **không được chạy thử với host path không thuộc quyền sở hữu**.

## 2. Mô hình đúng: CLI/Compose client khác Docker daemon

### 2.1. Hai phía có thể ở hai máy khác nhau

```text
MÁY A: nơi bạn chạy terminal/Compose
  /home/alice/repo/compose.yaml
  /home/alice/repo/fixtures/marker.txt
             |
             | Docker API: tạo container + cấu hình mount
             | (Unix socket / SSH / TLS TCP tùy context)
             v
MÁY B: Docker daemon / Linux runtime
  Filesystem mà daemon có thể truy cập
  /srv/ci/fixtures/marker.txt   (có thể KHÔNG tồn tại)
             |
             | bind mount host source -> container target
             v
CONTAINER trên máy B
  /fixtures/marker.txt
```

Lệnh `docker compose` được thực thi ở phía client để đọc Compose file và chuẩn hóa cấu hình. Docker Engine tạo container và mount thông qua **daemon/runtime**. Một source path có ý nghĩa trên máy A không tự được tạo, copy hoặc đồng bộ tới máy B.

Nếu máy A và B chính là một Linux host, sự khác biệt khó nhận ra: file ở workspace của bạn cũng nằm trên filesystem của daemon. Khi chuyển sang remote context, Docker-in-Docker hoặc máy ảo Docker Desktop, giả định “hai nơi giống nhau” bắt đầu sai.

### 2.2. Ba lớp cần kiểm tra riêng

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| **Compose file** | `source` viết gì, relative path dựa trên đâu? | File YAML, `-f`, `--project-directory` |
| **Resolved Compose model** | Compose đã hiểu source/target/type/flags thành gì? | `docker compose ... config`, `config --format json` trong môi trường có quyền |
| **Runtime mount** | Container thực sự mount từ nguồn nào, có read-only không? | `docker inspect .Mounts`, kiểm tra dữ liệu và quyền |

Một `docker compose config --quiet` trả 0 chỉ có nghĩa model được Compose chấp nhận theo phạm vi validation của nó; **không bảo đảm host source hiện hữu, nội dung đúng, có quyền đọc hoặc cùng dữ liệu giữa các máy**.

### 2.3. Docker Desktop là một trường hợp có cầu nối filesystem

Trên Docker Desktop, daemon Linux thường chạy **bên trong Linux VM/backend**. Docker Desktop triển khai cơ chế **chia sẻ file từ host/WSL vào môi trường daemon**, nhờ vậy mount từ workspace laptop có thể hoạt động như thể daemon ở cùng máy. Đây là một cơ chế do sản phẩm hỗ trợ, **không phải quy tắc mọi Docker daemon từ xa đều có thể đọc file của client**.

Nếu một đường dẫn không được chia sẻ, backend thay đổi, WSL distro/đường dẫn không tương thích, permission bị chặn hoặc đồng bộ file bị chậm, bind mount có thể khác với Docker Engine Linux local.

## 3. Bind mount khác những kiểu lưu trữ nào?

### 3.1. Bảng so sánh theo nơi sở hữu dữ liệu

| Cơ chế | Nguồn dữ liệu chủ yếu | Di động giữa host? | Trường hợp phù hợp |
|---|---|---|---|
| **Bind mount** | Đường dẫn xác định trên host/daemon filesystem | **Không tự động**; host khác phải có source tương ứng | Source code dev, fixture có sẵn, config host được quản lý |
| **Named volume** | Dữ liệu do Docker/volume driver quản lý | Compose model di động hơn, **nội dung volume không tự di chuyển** | PostgreSQL/broker data, dữ liệu cần tồn tại qua recreate |
| **Anonymous volume** | Volume do Docker tạo không có tên ổn định trong Compose | Khó kiểm soát vòng đời hơn | Dữ liệu tạm do image/runtime yêu cầu |
| **Image content** | File được đóng gói trong image tại build time | **Có thể phân phối cùng image digest** | Code, static assets, fixtures cố định đã kiểm thử |
| **tmpfs** | Bộ nhớ tạm của runtime, không là host disk bind | Nội dung không bền vững | Scratch/sensitive temporary data theo policy |
| **Compose configs** | File/config được cấp cho service | Tùy cơ chế backend, vẫn phải quản lý nguồn | Cấu hình không nhạy cảm |
| **Compose secrets** | Secret được cấp cho service, thường dưới dạng file | Tùy nguồn cấp/runtime; **không tự là vault** | Password/token/certificate runtime |
| **Compose Watch sync** | Workspace client đồng bộ vào container trong vòng đời watcher | Phụ thuộc watcher/daemon và runtime | Dev hot-reload, không phải artifact production |

**Điểm cốt lõi:** Named volume giúp tránh hard-code đường dẫn nguồn của laptop trong YAML, nhưng vẫn có dữ liệu cụ thể nằm ở **Docker host/volume backend**. `docker compose down` mặc định thường giữ named volumes; project khác hoặc host khác không tự có cùng dữ liệu. Muốn chuyển dữ liệu phải có backup/restore, replication hoặc volume driver được thiết kế cho điều đó.

### 3.2. Mount có thể che file đã nằm trong image

Giả sử Dockerfile tạo `/app/config/default.yaml`, nhưng Compose lại mount thư mục host vào `/app/config`:

```yaml
services:
  api:
    image: example/api:demo
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

Tại runtime, nội dung host source sẽ xuất hiện ở `/app/config`, **che** nội dung được đóng gói sẵn tại mount target của image. Nếu host `./config` rỗng hoặc thiếu file, app có thể báo “không thấy default.yaml” dù build image có file đó.

Không chữa bằng cách build lại image liên tục nếu mount vẫn che nó. Phải xác minh mounts/đường dẫn nguồn hoặc bỏ mount khi app nên lấy config từ image.

### 3.3. Bind mount không phải “copy một lần”

Bind mount nhìn vào filesystem nguồn đang được chia sẻ; việc thay file host có thể được container quan sát mà **không build lại image**. Nhưng thời gian và tính nhất quán của file events/hot-reload có thể khác theo Linux local, Docker Desktop, network filesystem và toolchain.

**Nội dung file đổi** không đồng nghĩa ứng dụng tự reload cấu hình: server có thể cache dữ liệu trong RAM, cần watcher/restart riêng hoặc cần tạo lại container khi đường dẫn mount thay đổi. Với Docker Desktop và WSL, file sharing/sự kiện filesystem có thể cần kiểm chứng thực tế.

## 4. Cấu trúc `volumes`: nhìn vào source thay vì đoán theo tên

### 4.1. Short syntax

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - ./fixtures:/fixtures:ro
```

Trong ví dụ này:

- `./fixtures` là **bind source** mang dạng relative host path.
- `/fixtures` là **target path** bên trong container.
- `ro` yêu cầu mount read-only.
- Dấu `./` giúp Compose nhận biết đây là host path. Trong short syntax, chuỗi `fixtures:/fixtures` thường được hiểu là **named volume** tên `fixtures`, không phải thư mục `./fixtures`.

Short syntax ngắn gọn nhưng có một điểm nguy hiểm: vì lý do tương thích, Compose có thể **tạo thư mục source còn thiếu** cho bind mount short syntax. Một typo như `./fixture` thay vì `./fixtures` có thể tạo thư mục rỗng trên host và khiến app gặp lỗi khó hiểu.

### 4.2. Long syntax giúp kiểm soát việc tạo host path

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

Ý nghĩa:

| Trường | Vai trò |
|---|---|
| `type: bind` | Tuyên bố rõ nguồn host filesystem, không phải named volume |
| `source: ./fixtures` | Đường dẫn nguồn được Compose chuẩn hóa theo base path |
| `target: /fixtures` | Đường dẫn hiển thị trong container |
| `read_only: true` | Container không được ghi qua mount theo cấu hình runtime |
| `bind.create_host_path: false` | **Không tự tạo source host path** còn thiếu |

Đây là lựa chọn tốt cho fixture/config cần tồn tại sẵn: nếu source không có, fail sớm thay vì “sửa sai” bằng cách tự tạo thư mục rỗng. Hành vi cụ thể cần được kiểm chứng với phiên bản Compose/Engine đang chạy; **đừng chỉ nhìn `config --quiet` rồi cho rằng source đã được kiểm tra**.

### 4.3. Khác biệt mount một file và một thư mục

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./config/settings.json
        target: /app/settings.json
        read_only: true
        bind:
          create_host_path: false
```

Nếu source dự kiến là **file** nhưng không tồn tại, short syntax có thể tạo **directory** tại host source; container sau đó có thể báo lỗi kiểu “not a directory” hoặc ứng dụng đọc nhầm. Long syntax `create_host_path: false` làm lỗi thiếu file rõ hơn.

Phải kiểm tra cả **loại object** (file/directory/symlink) và quyền truy cập, không chỉ kiểm tra `Path.exists()`. Một directory có tên `settings.json` không phải file JSON hợp lệ.

### 4.4. `read_only` bảo vệ mount, không biến cả container thành read-only

```yaml
services:
  web:
    image: python:3.12-alpine
    read_only: true
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

Hai cờ có phạm vi khác nhau:

- `read_only: true` ở cấp **service** hạn chế ghi vào root filesystem container.
- `read_only: true` trong **volume mount** hạn chế ghi vào target bind mount đó.

Một container có root filesystem read-only vẫn có thể ghi vào **mount khác** được cấp writable; ngược lại, một mount readonly không tự làm toàn bộ root filesystem thành readonly. Phải rà soát từng mount.

## 5. Đường dẫn tương đối trong Compose được giải quyết theo đâu?

### 5.1. Không mặc định theo nơi người dùng đang đứng

Ví dụ:

```text
repo/
  deploy/
    compose.yaml
    fixtures/
      marker.txt
  scripts/
    run.sh
```

Nếu `deploy/compose.yaml` có:

```yaml
services:
  verify:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
```

thì trong cơ chế local Compose thông thường, đường `./fixtures` được giải quyết từ **thư mục base Compose file/project directory**, không mặc định từ `repo/scripts` chỉ vì bạn gọi lệnh trong `scripts`.

Vì vậy:

```bash
docker compose -f ../deploy/compose.yaml config
```

chạy trong `repo/scripts` có thể cho source dựa trên `repo/deploy/fixtures`. Để biết thực tế, xem **model đã resolve** và kiểm tra nguồn trên daemon, không tự đoán.

### 5.2. Với nhiều file `-f`, base thường là file đầu tiên

Giả sử:

```text
repo/
  compose.yaml
  fixtures/
  deploy/
    compose.ci.yaml
```

Trong `deploy/compose.ci.yaml` có:

```yaml
services:
  tests:
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
```

Khi chạy:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
```

Compose file được gộp theo thứ tự; relative paths của nhiều file được giải quyết theo **base file/project directory** theo quy tắc Compose, thường là file đầu tiên, **không mặc nhiên theo thư mục của file override**. Do đó `./fixtures` ở override có thể trỏ tới `repo/fixtures`, không phải `repo/deploy/fixtures`.

`--project-directory` có thể điều chỉnh base directory, nên đó cũng là một đầu vào cần ghi nhận trong pipeline. Với `-f -` đọc stdin và các trường hợp đặc biệt, phải đối chiếu tài liệu phiên bản Compose đang dùng.

### 5.3. Quy tắc merge của `volumes` cũng có thể gây bất ngờ

Với nhiều file, một override có thể thay hoặc gộp mount theo **target path** trong các quy tắc unique-resource của Compose. Đừng tin rằng cứ thêm:

```yaml
volumes:
  - ./other:/fixtures:ro
```

thì nó sẽ tạo thêm một mount độc lập: cùng target `/fixtures` cần được xem trong **kết quả merge**. Rà soát toàn bộ `services.*.volumes` sau `config`, đặc biệt khi đổi giữa dev/staging/prod.

### 5.4. Relative host path và non-local deployments

Compose Specification lưu ý **relative host paths chỉ được hỗ trợ cho triển khai tới local container runtime**; implementation phải từ chối relative host paths với non-local deployments theo đặc tả. Vì vậy không nên thiết kế remote Compose deployment dựa trên giả định `./fixtures` ở laptop sẽ tự chuyển thành source ở remote host.

Kể cả khi một phiên bản CLI/daemon cho phép một kiểu đường dẫn nào đó, hãy kiểm chứng **filesystem thực của daemon** và tính tái tạo của dữ liệu thay vì dựa vào hành vi tình cờ.

## 6. Docker context quyết định daemon nào đang nhận lệnh

### 6.1. Xem context trước khi chẩn đoán

```bash
docker context show
docker context ls
docker info --format 'Name={{.Name}} OSType={{.OSType}}'
```

Các lệnh này giúp biết CLI đang kết nối với daemon nào. Một người có thể:

- Chạy Compose trên laptop nhưng context trỏ tới Docker Engine qua SSH.
- Chạy Docker CLI trong CI container nhưng daemon nằm trong một service Docker-in-Docker.
- Chạy Docker Desktop với backend Linux VM và file-sharing.
- Chạy Docker CLI trong WSL distro, dùng Docker Desktop integration.

**Không chuyển Docker context hoặc chạy `up`/`down` trên context production chỉ để kiểm tra bind mount.** Với môi trường quan trọng, dùng đúng context đã được phê duyệt và ưu tiên bước read-only trước.

### 6.2. Vì sao `docker context ls` chưa đủ?

Context cho biết **endpoint daemon**, không chứng minh:

- Source host path tồn tại.
- Path hiện có nội dung giống workspace của client.
- UID/GID và Linux security policy cho phép đọc.
- Docker Desktop đã chia sẻ directory đó vào VM.
- File events/hot reload đi qua cơ chế file-sharing.
- Source có đang là symlink trỏ tới dữ liệu ngoài project hay không.

Phải ghép context với `docker compose config`, `docker inspect .Mounts` và phép thử đọc file đã được kiểm soát.

### 6.3. Ví dụ remote daemon qua SSH

Giả sử Docker context có tên `build-remote` trỏ tới server Linux B. Compose dùng absolute bind:

```yaml
services:
  tests:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: /srv/ci-fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

`/srv/ci-fixtures` phải tồn tại và có dữ liệu đúng **trên filesystem mà daemon B truy cập được**. Nó không phải đường dẫn `/srv/ci-fixtures` chỉ có trên laptop A. Nếu cần đồng bộ dữ liệu, hãy dùng một bước chuẩn bị/upload/checkout **được quản lý trên host B**, image đóng gói fixture hoặc storage có ownership rõ.

Không thay bằng `/home/alice/repo` của laptop rồi kỳ vọng Docker SSH tự copy tất cả file. Docker API tạo mount không phải API truyền workspace.

## 7. Docker Desktop, Windows và WSL2: đường dẫn giống nhau về chữ chưa chắc giống nhau về nguồn

### 7.1. Docker Desktop chia sẻ filesystem qua VM

Docker Desktop thường có daemon Linux chạy trong VM/backend. Khi bind một thư mục trên Windows/macOS/WSL, Docker Desktop có thể ánh xạ đường dẫn host thông qua cơ chế file sharing vào môi trường Linux.

Điều này giải thích vì sao `./src:/app/src` thường hoạt động trên laptop dù daemon không chạy trực tiếp trên filesystem Windows/macOS. Nhưng cần nhớ:

- Một directory chưa được cấp quyền chia sẻ có thể bị từ chối.
- Truy cập file qua shared mount có thể chậm hơn Linux filesystem local, nhất là project có rất nhiều file nhỏ.
- File watcher/inotify hoặc case sensitivity có thể khác.
- Permission, symlink, executable bit và ownership có thể được biểu diễn khác nhau qua backend.
- Nếu chuyển cùng Compose file sang **daemon Linux từ xa không có Desktop file sharing**, hành vi có thể khác hoàn toàn.

Đừng xem Docker Desktop file sharing là cơ chế di động tự động cho remote production.

### 7.2. Windows paths và Linux container paths

Ví dụ Windows host có source:

```text
C:\Users\alice\repo\fixtures
```

Trong Linux container, target vẫn là một Linux path:

```text
/fixtures
```

Khi truyền path Windows qua Compose, cần chú ý cú pháp dấu hai chấm, backslash, quote và cách Docker Desktop/Compose nhận path. Long syntax thường rõ ràng hơn short syntax cho những đường dẫn host phức tạp.

Ví dụ **chỉ để minh họa cấu trúc**:

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: "C:\\Users\\alice\\repo\\fixtures"
        target: /fixtures
        read_only: true
```

Không copy nguyên example path vào máy khác: tên user, drive, backend và quyền chia sẻ đều khác. Khi làm việc trực tiếp trong WSL, ưu tiên dùng đường dẫn POSIX thuộc filesystem distro nếu đó là workspace thực và integration được cấu hình đúng.

### 7.3. WSL distro path và đường dẫn `/mnt/c`

Trên WSL2, project có thể ở:

```text
/home/alice/project
```

hoặc trên ổ Windows:

```text
/mnt/c/Users/alice/project
```

Cùng một repository nhưng vị trí lưu thật khác; performance, permission và file events có thể khác. Với workflow build/test Linux container cần rất nhiều I/O file nhỏ, đặt source trong filesystem distro WSL thường hiệu quả hơn việc truy cập NTFS qua `/mnt/c`, tùy workload và phiên bản Docker Desktop.

Không chỉ nhìn file `compose.yaml`; kiểm tra workspace thực, context và mount source sau chuẩn hóa.

### 7.4. Case sensitivity và line endings

Một file `Settings.json` trên filesystem không phân biệt hoa/thường có thể “có vẻ chạy” khi code tìm `settings.json`, nhưng fail trên Linux filesystem phân biệt hoa/thường. Tương tự script có CRLF/permission executable bit có thể hoạt động khác.

Đây là **khác biệt filesystem**, không phải bằng chứng Docker Compose tự sửa tên file. Nên chuẩn hóa naming/case, newline và test trên runtime gần giống production.

## 8. CI/CD: checkout trên runner chưa có nghĩa daemon nhìn thấy checkout

### 8.1. CI dùng Docker Engine local

Một CI runner Linux có Docker Engine chạy ngay trên máy runner thường có checkout tại đường dẫn như:

```text
/home/runner/work/repo/repo
```

Khi Compose xử lý `./tests/fixtures` từ repository checkout, source có thể hiện diện trên **cùng filesystem của daemon** và bind mount hoạt động.

Tuy nhiên, không nên hard-code `/home/runner/work/repo/repo` vào YAML cho mọi CI provider. Dùng relative path với **base Compose file rõ ràng**, kiểm tra nguồn và tránh lưu dữ liệu khách hàng/secret trong fixture.

### 8.2. CI dùng Docker-in-Docker

```text
CI job container
  /builds/repo/fixtures
       |
       | Docker API tới docker:dind service
       v
DinD daemon container
  filesystem riêng, có thể KHÔNG có /builds/repo/fixtures
       |
       v
App/test container được DinD tạo
  /fixtures -> source của DinD daemon
```

Khi Docker daemon chạy trong một container/VM khác, workspace CI job **không tự chia sẻ** vào daemon. Nếu bạn mount một path chỉ tồn tại trong job container, daemon không thể đọc nó hoặc có thể tạo path rỗng trong filesystem của chính nó (tùy syntax/config).

Giải pháp cần thiết kế rõ:

- Cấu hình **shared workspace mount** tới daemon/runner nếu kiến trúc và chính sách bảo mật cho phép.
- Đưa fixture tĩnh đã review vào **test image** ở build time.
- Copy/seed dữ liệu vào **named volume** qua một init job trên đúng daemon, có kiểm soát quyền và dữ liệu.
- Sử dụng storage/backend được cấp cho cả hai phía, với đường dẫn và ownership rõ ràng.
- Cân nhắc runner dùng Docker Engine local/ephemeral VM nếu đơn giản và an toàn hơn.

**Không** đặt `privileged: true` hoặc mount Docker socket production chỉ để né lỗi file path mà chưa đánh giá blast radius.

### 8.3. CI dùng remote Docker context

Lệnh Compose có thể chạy ở client runner, nhưng daemon ở host khác. Khi đó:

- Relative bind path có thể bị Compose từ chối vì non-local deployment.
- Absolute path là đường dẫn được daemon/runtime đọc, không phải “absolute trên laptop” theo ý định của người viết.
- Checkout của runner không tự được tải lên remote host.
- Tên project riêng không giải quyết thiếu file hoặc permission.

**Khuyến nghị:** Với remote deployment, cố gắng thiết kế Compose services chỉ dùng **image digest đã kiểm chứng**, named volumes/configs/secrets cấp theo chính sách, và bỏ bind source code/fixtures cục bộ khỏi production model.

## 9. Rủi ro khi source path không tồn tại hoặc sai loại

### 9.1. Tự tạo một thư mục rỗng làm che lỗi

Giả sử app mong `/app/settings.yaml` là file nhưng người viết cấu hình:

```yaml
services:
  app:
    image: example/app:demo
    volumes:
      - ./conf/settings.yaml:/app/settings.yaml:ro
```

Nếu `./conf/settings.yaml` không có, short syntax có thể tự tạo **directory** ở source. App có thể báo `Is a directory` hoặc Docker không mount đúng loại path. Kết quả là một lỗi cấu hình host trông giống lỗi app/image.

Đổi sang:

```yaml
services:
  app:
    image: example/app:demo
    volumes:
      - type: bind
        source: ./conf/settings.yaml
        target: /app/settings.yaml
        read_only: true
        bind:
          create_host_path: false
```

Như vậy đường source thiếu sẽ là **lỗi được phát hiện**, thay vì âm thầm tạo folder.

### 9.2. Có path nhưng sai dữ liệu

`./config` có thể tồn tại trên dev, staging và CI, nhưng:

| Máy/daemon | Nội dung `./config` | Hiệu ứng |
|---|---|---|
| Laptop dev | File với endpoint dev | App vào DB dev |
| CI runner | Fixture rỗng hoặc test config | App fail/mode khác |
| Staging | File stale từ deploy trước | App có thể dùng credential/config cũ |
| Remote prod | Directory khác tên giống | Nguy cơ đọc sai service/secret |

**Việc tồn tại cùng path không chứng minh cùng nội dung.** Với config quan trọng, xác minh checksum/phiên bản/provenance, schema và phân quyền; ưu tiên đóng gói vào image hoặc cấp config/secret được quản lý thay vì file host tùy ý.

### 9.3. Symlink có thể đổi phạm vi dữ liệu được mount

Một path trông nằm trong repository có thể là symlink ra ngoài workspace. Cách daemon/runtime xử lý symlink ở source phụ thuộc cơ chế mount, namespace và nền tảng. Người review phải kiểm tra **đường dẫn thực/canonical path và ownership**, tránh cho phép trỏ tới `/etc`, home directory hoặc secret ngoài dự kiến.

Không dùng symlink như cách vượt security policy khi host path không được chia sẻ; cần đường dẫn hợp lệ đã được quản trị.

## 10. Quyền UID/GID, rootless, SELinux và mount flags

### 10.1. Host file permissions vẫn áp dụng

Trên Linux Docker Engine local, process trong container sử dụng UID/GID theo model kernel/user namespace. Ví dụ:

```yaml
services:
  reader:
    image: python:3.12-alpine
    user: "65534:65534"
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

Nếu thư mục host chỉ cho UID 1000 đọc/execute mà user 65534 không có quyền, app có thể gặp `Permission denied` dù source path tồn tại. Không “sửa” bằng `chmod -R 777` trên toàn repository hoặc chạy app root khi chưa đánh giá.

Các hướng xử lý có kiểm soát: đặt ACL/permission đúng cho fixture, mount read-only, image/app chạy UID tương thích, dùng init copy với quyền được quản lý hoặc chuyển data sang image/config mechanism. Với Docker Desktop/rootless/userns-remap, mapping UID/GID có thể khác — phải kiểm chứng từ runtime.

### 10.2. `ro` không bảo vệ host khỏi mọi rủi ro

`read_only: true` chặn ghi qua mount, nhưng:

- App vẫn có thể **đọc/trích xuất** dữ liệu trong source mà nó có quyền đọc.
- Một container có network egress có thể làm lộ nội dung đọc được.
- Mount target có thể che file của image và làm app dùng config sai.
- Mount khác vẫn có thể writable; rootfs có thể không read-only.
- Người có quyền Docker daemon thường có mức quyền rất cao trên host; mount read-only trong một service không thay thế bảo mật daemon.

Vì vậy không bind mount `$HOME`, thư mục SSH, cloud credentials hoặc Docker socket vào app thông thường, kể cả để `:ro`, nếu không có lý do và biện pháp được phê duyệt.

### 10.3. Docker socket là trường hợp nguy hiểm đặc biệt

```yaml
# CHỈ MINH HỌA MẪU RỦI RO; KHÔNG KHỞI CHẠY.
services:
  debug:
    image: alpine:3.20
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Gắn Docker socket làm container có thể giao tiếp với Docker API nếu quyền socket cho phép. `:ro` chỉ giới hạn ghi ở mount filesystem; nó **không bảo đảm các API gọi qua Unix socket đều read-only**. Quyền điều khiển daemon có thể mở rộng quyền tới host. Hãy dùng giải pháp quản trị builder/agent được kiểm soát thay vì mount socket tùy tiện.

### 10.4. SELinux `z`/`Z` không phải lựa chọn mặc định chung

Trên Linux host bật SELinux, container có thể bị chặn đọc/ghi bind path dù Unix permissions có vẻ đúng. Docker hỗ trợ tùy chọn relabel cho bind mount trong những môi trường phù hợp, ví dụ `z`/`Z`, hoặc cấu hình SELinux có quản trị.

**Cảnh báo:** Relabel có thể thay security label của file host và gây tác động tới service khác; không áp dụng lên `/home`, `/usr`, `/etc` hoặc thư mục hệ thống theo cách thử mò. Cú pháp/hiệu lực phụ thuộc nền tảng, Compose/Engine và chế độ mount; cần hướng dẫn của đội vận hành host trước khi sử dụng.

### 10.5. Mount propagation và nested mounts

Trên Linux, một directory source có thể chứa các filesystem mount con. Docker có tùy chọn bind propagation như `rprivate`/`rshared`, nhưng hỗ trợ khác nhau tùy host, mount, Docker Desktop và kernel. **Không tự giả định** container sẽ thấy mọi nested mount được thêm sau khi container start.

Với use case bình thường (source/config/fixtures), không cần thay propagation. Nếu cần nested mounts, phải thiết kế/thẩm định riêng và không mở đặc quyền chỉ để làm một test đơn giản chạy được.

## 11. Bài lab: đọc một fixture bind từ máy local Docker daemon

Lab này có **hai service dùng cùng image**:

- `viewer`: static HTTP server đọc file từ bind mount `./fixtures`, chỉ publish HTTP qua `127.0.0.1:18088` của **host đang chạy daemon**.
- `verify`: one-shot test qua profile `test`, đọc file `/fixtures/marker.txt` và trả exit code 0 khi đúng định dạng.

Cả hai dùng **long syntax** với `create_host_path: false` và mount read-only. Không dùng database, named volume, Docker socket, secrets, privileged mode hay global cleanup.

**Điều kiện an toàn:** Thực hành với Docker Engine local hoặc Docker Desktop được phép và trong thư mục `compose-bind-host-lab` mới, không trỏ tới remote production daemon. Nếu port `18088` đang được sử dụng, dùng `HOST_PORT` khác và kiểm tra model trước khi start. Dữ liệu lab chỉ là chuỗi `origin=...`.

### 11.1. Cấu trúc thư mục

```text
compose-bind-host-lab/
  compose.yaml
  fixtures/
    marker.txt
```

Trên Bash:

```bash
mkdir -p compose-bind-host-lab/fixtures
cd compose-bind-host-lab
printf 'origin=host-a\n' > fixtures/marker.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force compose-bind-host-lab/fixtures
Set-Location compose-bind-host-lab
Set-Content -Path fixtures/marker.txt -Value "origin=host-a" -Encoding ascii
```

`Set-Content` ở đây ghi dữ liệu ASCII thử nghiệm để tránh khác biệt BOM. Trên Linux, directory/file được tạo bằng quyền mặc định của user/umask; đảm bảo user non-root trong container có thể **đọc** file. Không thay đổi permission của dữ liệu thật.

### 11.2. File `compose.yaml` đầy đủ

```yaml
services:
  viewer:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - "0.0.0.0"
      - --directory
      - /fixtures
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${HOST_PORT:-18088}:8000"
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/marker.txt',timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s

  verify:
    image: python:3.12-alpine
    profiles:
      - test
    user: "65534:65534"
    read_only: true
    cap_drop:
      - ALL
    command:
      - python
      - -c
      - |
        from pathlib import Path

        p = Path("/fixtures/marker.txt")
        data = p.read_text(encoding="utf-8").strip()
        assert data.startswith("origin="), "invalid fixture content"
        print("FIXTURE_OK:", data, flush=True)
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
    restart: "no"
```

**Giải thích:**

| Cấu hình | Tác dụng |
|---|---|
| `source: ./fixtures` | Phụ thuộc một directory hiện hữu ở base Compose path, được daemon/runtime truy cập |
| `target: /fixtures` | Path dùng trong Linux container |
| `create_host_path: false` | Không âm thầm tạo một source directory rỗng |
| `read_only: true` trong mount | Chỉ cho đọc directory qua mount |
| `read_only: true` trong service | Hạn chế ghi root filesystem container |
| `user: "65534:65534"` | Tiến trình non-root; host phải cấp quyền đọc thích hợp |
| `profiles: [test]` | `verify` chỉ được chọn chủ đích trong lab |
| `ports: 127.0.0.1...` | Chỉ publish viewer tới loopback của Docker host |
| `restart: "no"` | Không che lỗi bằng restart loop |

Image được pull từ registry nếu chưa có. Nó **không chứa `marker.txt`**: dữ liệu này thuộc `fixtures` trên filesystem host, được nhìn thấy qua bind mount.

### 11.3. Kiểm tra đường dẫn và dữ liệu trước khi start

Trên Bash, trong thư mục lab:

```bash
pwd
test -d fixtures
test -f fixtures/marker.txt
cat fixtures/marker.txt
docker context show
docker compose -p bindproof-a -f compose.yaml config --quiet
```

Trên PowerShell:

```powershell
Get-Location
Test-Path -Path fixtures -PathType Container
Test-Path -Path fixtures/marker.txt -PathType Leaf
Get-Content fixtures/marker.txt
docker context show
docker compose -p bindproof-a -f compose.yaml config --quiet
```

Đừng chỉ kiểm tra `config --quiet`; hãy xác nhận file đúng loại và chứa nội dung giả đã chuẩn bị. Nếu Docker context là remote daemon không thuộc lab, **dừng trước bước `up`**.

### 11.4. Xem bind source Compose đã resolve

Chỉ trong lab **không có secrets**, có thể in model:

```bash
docker compose -p bindproof-a -f compose.yaml config
```

Quan sát mục `services.viewer.volumes`. Compose có thể hiển thị `source` thành **absolute path trên hệ local** dựa trên base Compose directory. Đó là path Compose dự định truyền cho runtime; **không phải bằng chứng** nó tồn tại ở một remote Docker daemon.

Trong dự án thật, `docker compose config` có thể hiển thị password, connection URL hoặc host path nhạy cảm. Không upload output nguyên vẹn lên CI log/ticket công khai; ưu tiên xuất/soi **chỉ mounts** trong môi trường được cấp quyền.

### 11.5. Chạy viewer từ image đã có

```bash
docker compose -p bindproof-a -f compose.yaml up -d viewer
docker compose -p bindproof-a -f compose.yaml ps -a
docker compose -p bindproof-a -f compose.yaml logs --no-color --tail=30 viewer
```

Kỳ vọng viewer chạy trên port host 18088 và trả file demo qua HTTP. Từ **chính host có cổng được publish**:

```bash
curl -fsS http://127.0.0.1:18088/marker.txt
```

Kết quả mong đợi:

```text
origin=host-a
```

Trên PowerShell:

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:18088/marker.txt"
```

**Lưu ý remote context:** `127.0.0.1:18088` ở máy client **không** tự chuyển tới loopback của một Docker daemon xa. Lab chỉ giả định daemon local/Desktop đã thiết lập forwarding. Nếu dùng remote daemon, phải thiết kế cách truy cập endpoint đúng, có firewall/TLS/SSH tunnel phù hợp; không tự mở port public để “test cho nhanh”.

### 11.6. Kiểm tra mount runtime qua `docker inspect`

Lấy ID container `viewer`:

```bash
viewer_id="$(docker compose -p bindproof-a -f compose.yaml ps -q viewer)"
test -n "$viewer_id"
docker inspect --format '{{json .Mounts}}' "$viewer_id"
```

Trong output, chú ý:

```text
Type:        bind
Source:      <đường dẫn nguồn trên host mà daemon dùng>
Destination: /fixtures
RW:          false
```

Đây là **mẫu ý nghĩa của các field**, không phải một JSON blob nguyên văn. Kết quả thực có thể chứa thêm `Propagation` và các trường khác. `RW=false` cho biết mount của container được cấu hình read-only; `Source` là đường dẫn thực được Docker báo nhận diện cho mount.

Xem user và rootfs read-only mà không dump toàn bộ environment:

```bash
docker inspect --format \
  'user={{.Config.User}} readonly_rootfs={{.HostConfig.ReadonlyRootfs}}' \
  "$viewer_id"
```

Kỳ vọng `user=65534:65534` và `readonly_rootfs=true`. Nhưng các giá trị này không bảo đảm app có thể đọc mọi file nếu Unix permissions/SELinux ngăn truy cập.

### 11.7. Thay file host, không build lại image

Từ **chính thư mục lab** trên host:

```bash
printf 'origin=host-a-updated\n' > fixtures/marker.txt
curl -fsS http://127.0.0.1:18088/marker.txt
```

Kỳ vọng:

```text
origin=host-a-updated
```

Server HTTP trong lab đọc file cho mỗi request, nên quan sát được bản mới mà không build/recreate container. Một ứng dụng khác có cache, giữ file descriptor cũ hoặc cơ chế reload riêng **có thể không** thấy thay đổi tương tự; khi đó chẩn đoán app và file-sharing, không mặc định bind mount hỏng.

Trên PowerShell:

```powershell
Set-Content -Path fixtures/marker.txt -Value "origin=host-a-updated" -Encoding ascii
Invoke-WebRequest -Uri "http://127.0.0.1:18088/marker.txt"
```

### 11.8. Chạy one-shot verify trong container riêng

```bash
docker compose -p bindproof-a -f compose.yaml --profile test run --rm verify
```

Kỳ vọng:

```text
FIXTURE_OK: origin=host-a-updated
```

Phép thử `verify` đọc **cùng source path trên daemon** với viewer; điều này giúp phân biệt “HTTP routing lỗi” với “file thực sự không đọc được trong container”.

`run --rm` xóa one-off container sau khi hoàn thành, nhưng `viewer` vẫn đang chạy; muốn dọn cả project phải dùng `down` ở cuối lab.

## 12. Thử trường hợp thiếu source: fail rõ thay vì tự tạo thư mục rỗng

Đây là bước **tùy chọn**, chỉ làm với thư mục `fixtures` **của lab** và sau khi đã dừng viewer. Không xóa hoặc đổi tên source path ở một stack đang phục vụ dữ liệu thật.

### 12.1. Dừng project lab trước

```bash
docker compose -p bindproof-a -f compose.yaml down
```

### 12.2. Di chuyển tạm thư mục fixture của lab

Trên Bash:

```bash
mv fixtures fixtures.parked
```

Trong Windows PowerShell dùng `Rename-Item -Path fixtures -NewName fixtures.parked`. Chỉ đổi tên thư mục test vừa tạo; không thao tác lên directory ngoài project.

### 12.3. Thử chạy khi source thiếu

```bash
docker compose -p bindproof-a -f compose.yaml --profile test run --rm verify
```

**Dự kiến lệnh thất bại** vì `./fixtures` không tồn tại và `create_host_path: false`. Thông báo cụ thể phụ thuộc phiên bản Compose/Engine, nhưng nguồn không nên bị âm thầm tạo thành thư mục rỗng. Lệnh lỗi là **kết quả mong đợi của bài thử**, không phải lỗi của người học.

Kiểm tra host:

```bash
test ! -e fixtures
test -d fixtures.parked
```

Nếu Docker runtime bất ngờ tạo `fixtures`, dừng thử nghiệm, kiểm tra **model đã resolve/độ hỗ trợ của `create_host_path`** và ownership trước khi xử lý; không xóa thư mục nếu chưa chắc dữ liệu do lab tạo.

### 12.4. Khôi phục fixture

Trên Bash:

```bash
mv fixtures.parked fixtures
docker compose -p bindproof-a -f compose.yaml --profile test run --rm verify
```

Kỳ vọng lần cuối pass. Với PowerShell, dùng `Rename-Item -Path fixtures.parked -NewName fixtures`. Nếu file vẫn thiếu/quyền sai, hãy kiểm tra lại `fixtures/marker.txt` thay vì dùng short syntax để “tạo giúp”.

## 13. Thử hai đường dẫn project khác nhau trên cùng Docker Engine

Một Compose file tương đối có thể **đi theo project directory** khi bạn di chuyển repository, nhưng dữ liệu được đọc vẫn phụ thuộc thư mục host mà file đó trỏ tới. Ta làm thử trên cùng local daemon, **không dùng remote host**.

### 13.1. Tạo bản sao project thứ hai có fixture khác

Từ `compose-bind-host-lab`, trên Bash:

```bash
mkdir -p ../compose-bind-host-lab-b/fixtures
cp compose.yaml ../compose-bind-host-lab-b/compose.yaml
printf 'origin=host-b\n' > ../compose-bind-host-lab-b/fixtures/marker.txt
```

Đây là thao tác **tạo thư mục test mới ở cạnh thư mục lab**, không copy database hay dữ liệu thật. Nếu dùng PowerShell, có thể tạo folder, copy riêng `compose.yaml` và tạo `fixtures/marker.txt` với `Set-Content -Encoding ascii`.

### 13.2. Chạy từ thư mục mới với project/host port khác

Trên Bash:

```bash
(
  cd ../compose-bind-host-lab-b
  HOST_PORT=18089 docker compose -p bindproof-b -f compose.yaml up -d viewer
  docker compose -p bindproof-b -f compose.yaml ps -a
  curl -fsS http://127.0.0.1:18089/marker.txt
)
```

Kỳ vọng:

```text
origin=host-b
```

Hai project dùng cùng `python:3.12-alpine` và cùng Compose model cơ sở, nhưng source bind mount là **hai thư mục host khác nhau**. Đây chính là bản chất của host-dependent configuration.

Nếu muốn quan sát đồng thời A và B, khởi động lại A bằng cổng 18088, rồi so hai `Source` trong `docker inspect .Mounts`. Đừng chỉ so image ID: image giống nhau **không** bảo đảm nội dung host mount giống.

### 13.3. Dọn hai project và dữ liệu lab có kiểm soát

```bash
docker compose -p bindproof-a -f compose.yaml down
(
  cd ../compose-bind-host-lab-b
  HOST_PORT=18089 docker compose -p bindproof-b -f compose.yaml down
)
```

`down` dừng/xóa container và network của đúng project, nhưng **không xóa** các thư mục `fixtures` trên host hoặc image `python:3.12-alpine`. Nếu muốn tự xóa thư mục lab sau này, phải xác định chính xác các directory mình đã tạo và chỉ xóa **dữ liệu giả** đã chủ động kiểm tra; không cần `docker system prune`.

## 14. Vì sao source path hợp lệ trên máy A vẫn sai trên máy B?

### 14.1. Một ma trận thay đổi môi trường

| Tình huống | Source `./fixtures` trong ý định | Nguy cơ thực tế |
|---|---|---|
| Linux local Engine | Workspace cùng filesystem daemon | Thường chạy, nhưng permission/SELinux vẫn quan trọng |
| Docker Desktop macOS | Host path được share vào Linux VM | Thiếu quyền share, I/O/file events và path mapping |
| Docker Desktop Windows | NTFS/WSL path qua backend | Case sensitivity, drive/path syntax, permission mapping |
| WSL2 Docker integration | Workspace distro hoặc `/mnt/c` được share | Distro path/NTFS performance và file event khác |
| Docker SSH remote | Client source ở laptop, daemon ở server | Relative paths có thể bị từ chối; absolute source phải nằm trên server |
| Docker-in-Docker CI | Checkout ở job container, daemon ở service khác | Daemon không tự thấy checkout |
| CI runner local Engine | Checkout của runner cùng host với daemon | Tương đối dễ nhưng path/checkouts thay theo job |
| Production image-only | File nằm trong image, không bind host source | Không phụ thuộc workspace, nhưng image/config phải được quản lý |

### 14.2. Bảng phản chứng “cùng YAML”

Giả sử hai host cùng có:

```yaml
volumes:
  - ./fixtures:/fixtures:ro
```

Điều gì chắc chắn giống nhau? **Chỉ là quy tắc ánh xạ ý định** (nếu cả hai Compose implementation chấp nhận cú pháp). Những thứ **không được chứng minh**: source bytes, host permission, SELinux labels, data update timing, path canonicalization và sự tồn tại của source.

Do đó “Compose model có thể tái sử dụng” **khác** với “application state và filesystem dependency được tái tạo hoàn toàn”.

## 15. Khi nào nên thay bind mount bằng lựa chọn khác?

### 15.1. Dev source code: bind mount hoặc Compose Watch

**Bind mount** tốt khi:

- Docker Engine local/Desktop có thể truy cập source.
- Developer cần thay code và xem thay đổi ngay.
- Không có dữ liệu nhạy cảm hoặc host path ngoài workspace.
- File-sharing performance và permissions được chấp nhận.

**Compose Watch** có thể hữu ích khi không muốn mount cả workspace hoặc cần sync/rebuild theo quy tắc `develop.watch`. Tuy nhiên, watcher là **workflow development**, phải chạy đúng phiên bản Compose/CLI và không biến local workspace thành artifact production đáng tin.

Ví dụ ý tưởng Watch:

```yaml
services:
  app:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
        - action: rebuild
          path: ./Dockerfile
```

Đây là fragment **khái niệm**, cần Dockerfile/source và ứng dụng hỗ trợ reload, không chạy độc lập. Với remote daemon/desktop, cần xác minh phiên bản và khả năng đồng bộ; không tự suy rằng Watch luôn giải quyết mọi yêu cầu data volume.

### 15.2. Fixtures bất biến cho integration tests: đưa vào test image

Thay vì mount fixture từ runner:

```dockerfile
FROM python:3.12-alpine
WORKDIR /tests
COPY fixtures/ /tests/fixtures/
COPY test_runner.py /tests/test_runner.py
CMD ["python", "/tests/test_runner.py"]
```

Ví dụ cấu trúc, không chạy vì `test_runner.py` chưa được cung cấp. Sau khi build/push **test image theo digest**, CI ở các host có thể pull đúng bytes của fixture/test code, không cần mount workspace từ client. Phải tránh đưa secrets/test data cá nhân vào image; image digest không thay thế kiểm soát bảo mật.

### 15.3. PostgreSQL/broker và dữ liệu bền vững: named volume

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

Đây là fragment **minh họa**; PostgreSQL lần đầu cần cấu hình bootstrap/credential hợp lệ. Named volume giúp Compose quản lý địa chỉ dữ liệu theo project/driver thay vì cần `/home/alice/data`. Tuy nhiên:

- Volume chứa **state cụ thể** của một daemon/volume driver.
- Host khác không tự có volume/data tương đương.
- `docker compose down` mặc định thường giữ named volume.
- `docker compose down --volumes` có thể xóa dữ liệu, không dùng tùy tiện.
- Backup/restore, permissions và retention vẫn cần quy trình riêng.

### 15.4. Config và secret runtime

Với file cấu hình không nhạy cảm:

```yaml
services:
  api:
    image: example/api:demo
    configs:
      - source: api_config
        target: /app/config.yaml

configs:
  api_config:
    file: ./config/api.yaml
```

Đây là **ví dụ cấu trúc**; Compose local với `file:` vẫn cần nguồn file có mặt khi triển khai và có thể dùng mount nội bộ theo implementation. Nó giúp biểu diễn **ý nghĩa config và cấp file cho service**, không biến file client thành “đã được phân phối khắp mọi daemon” nếu chưa có cơ chế quản lý.

Với secret, dùng `secrets` và secret store/runtime injection phù hợp. Compose local secret dựa trên file host cũng cần bảo vệ nguồn và không tự cung cấp encryption/rotation/audit tập trung. Trong production, đừng bind nguyên thư mục credentials host vào app để tránh thiết kế cấp secret đúng quy trình.

### 15.5. Dữ liệu chia sẻ giữa nhiều host: cần tầng storage thực sự

Nếu hai host cần cùng data, hãy đánh giá object storage, database service, shared filesystem/volume driver, replication hoặc init/backup restore theo use case. Không coi:

```yaml
volumes:
  - /srv/shared:/data
```

là “đã có shared storage”. `/srv/shared` có thể là **hai filesystem cục bộ hoàn toàn khác nhau** trên hai host. Chỉ khi storage được mount/cấu hình đúng bên dưới và quyền/locking/consistency được thiết kế, dữ liệu mới thực sự chia sẻ.

## 16. Chính sách bind mount theo môi trường

### 16.1. Ma trận khuyến nghị

| Môi trường | Bind mount nên dùng cho | Điều nên tránh | Phương án thường tốt hơn |
|---|---|---|---|
| **Local development** | Source code, config giả, test fixture | Home/SSH/cloud keys, Docker socket, mount RW quá rộng | Read-only bind, Watch sync, named volume |
| **CI local daemon** | Fixture checkout đã kiểm tra có mặt trên daemon host | Hard-code runner workspace, data xuyên job | Build test image, project-scoped volume |
| **CI Docker-in-Docker** | Chỉ source đã được chia sẻ rõ với daemon | Giả định job filesystem = dind filesystem | Bake fixture vào image, seed volume, controlled shared workspace |
| **Staging** | Host config có ownership và quy trình cấp/kiểm chứng | Bind source code tùy biến ngoài release | Image digest + configs/secrets |
| **Production** | Một số host integration được phê duyệt, tối thiểu và rõ quyền | Workspace laptop, writable host root, data path tự phát | Image + managed storage/config/secrets |
| **Remote Docker Engine** | Absolute daemon-host path thực sự được quản trị | Relative client paths và auto-copy ảo tưởng | Remote provisioning, artifact registry, named volumes |

Đây là **khuyến nghị vận hành**, không phải quy tắc “bind mount luôn sai ở production”. Có workload cần host path (agent thu thập log, thiết bị hoặc cấu hình đặc biệt), nhưng cần security review, ownership, permission và giới hạn rõ.

### 16.2. Không đẩy toàn bộ source code vào container production

Một image đã qua kiểm thử có thể được che bởi:

```yaml
services:
  api:
    image: registry.example.com/team/api:release
    volumes:
      - ./src:/app/src
```

Nếu staging/prod có `./src` khác source tại build, app thực chạy có thể khác image đã phê duyệt. Lúc này digest của image **không còn là bằng chứng đầy đủ về code được thực thi**. Tránh source bind mount ngoài workflow dev.

### 16.3. Rà soát paths sau gộp file và nội suy

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  --env-file env/prod.env \
  config --quiet
```

Đây là **mẫu lệnh cho project có các file tương ứng**, không thuộc lab. Phải kiểm tra thêm model đã resolve (chỉ các trường mount cần thiết, output được bảo vệ). Một override có thể thêm bind mount bất ngờ, đổi source, đổi target hoặc làm mount writable; `config --quiet` không phải security policy gate.

## 17. Bảo mật: xem bind mount như cấp quyền truy cập tài nguyên host

### 17.1. Câu hỏi bắt buộc trước khi chấp nhận một bind mount

- **Tại sao** service cần nhìn thấy directory/file host này?
- Source có được daemon truy cập không, và **trên host nào**?
- Đường dẫn được resolve/canonicalize thành gì; có symlink hoặc escape khỏi workspace không?
- Chỉ cần đọc hay thật sự cần ghi?
- Container chạy UID/GID nào, có quyền gì trên source?
- Có file secret, SSH key, token, log dữ liệu cá nhân hoặc volume backup trong source không?
- Source có thể bị thay đổi bởi CI job/người dùng khác không?
- Mount target có che file quan trọng bên trong image không?
- Có cần SELinux/AppArmor/userns/rootless adjustment được phê duyệt không?
- Khi rollback/recreate, source và nội dung còn đúng không?

Không thể trả lời những câu hỏi này bằng cách chỉ nhìn một dòng `./data:/data`.

### 17.2. Least privilege với host filesystem

Ưu tiên theo thứ tự:

1. Không mount nếu app có thể dùng image/config/secret abstraction.
2. Mount **đúng file hoặc directory nhỏ nhất** cần thiết.
3. Chọn `read_only: true` khi có thể.
4. Chọn `create_host_path: false` để fail khi nguồn không tồn tại.
5. Dùng non-root UID/GID và host ACL/permissions rõ.
6. Tránh mount path hệ thống, Docker socket, thiết bị và directory có secrets.
7. Tách project/volumes/runner nếu dữ liệu thuộc mức tin cậy khác.
8. Theo dõi quyền và kiểm chứng mounts runtime bằng `docker inspect`.

### 17.3. Đừng cho mount source chứa secret vào artifacts

`docker compose config` và `docker inspect .Mounts` có thể làm lộ **host paths**, dù không in trực tiếp file contents. Host paths có thể tiết lộ account, directory cấu trúc nội bộ hoặc nơi chứa credential. Không đăng output thô lên issue/public CI logs; lọc field và redact path khi cần.

Tương tự, không mount thư mục log nhạy cảm rồi chạy `cat` để “xác minh”. Trong bài lab chỉ dùng `origin=host-a`/`origin=host-b` nên có thể in để học.

## 18. Quy trình chẩn đoán khi mount đọc sai hoặc không thấy file

### 18.1. Thứ tự điều tra khuyến nghị

```text
App không thấy file /fixtures/marker.txt?
    |
    +-- (1) Docker context đang trỏ tới daemon nào?
    |        docker context show / docker info
    |
    +-- (2) Compose đã resolve source thành gì?
    |        -f order, project directory, config --format json
    |
    +-- (3) Path có tồn tại TRÊN HOST CỦA DAEMON không?
    |        đúng file/dir, quyền đọc, symlink?
    |
    +-- (4) Container đã được tạo thành công chưa?
    |        docker compose ps -a / logs
    |
    +-- (5) Runtime mount thật là gì?
    |        docker inspect .Mounts: Type/Source/Destination/RW
    |
    +-- (6) Process container đọc được không?
    |        UID/GID, SELinux, path, case, file type
    |
    +-- (7) Mount có che nội dung image không?
    |        kiểm tra target và Dockerfile COPY
    |
    +-- (8) App có cache/reload logic riêng không?
             thử đọc trực tiếp qua client có quyền
```

Nếu một bước xác nhận thiếu dữ liệu/source không đúng, **dừng ở đó để sửa nguồn**; không tăng privileges, mở Docker socket hoặc xóa volume nhằm che lỗi.

### 18.2. Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| `invalid mount config for type "bind"` | Source không hợp lệ/không tồn tại/quy tắc runtime | Kiểm tra source resolved, file vs directory, `create_host_path` |
| `bind source path does not exist` | Host/daemon không có source cần thiết | Xác định daemon/context, provision đúng source |
| `not a directory` hoặc `is a directory` | Nhầm file source thành directory, short syntax đã auto-create | Kiểm tra loại source và target; dùng long syntax |
| Container đọc directory rỗng | Mount che nội dung image; host path sai/rỗng | `inspect .Mounts`, so source bytes/loại |
| Dev chạy, CI fail | Checkout/daemon filesystem khác hoặc DinD | Đối chiếu job workspace và daemon host |
| Local Docker Desktop chạy, remote Linux fail | Desktop file sharing không tồn tại trên remote daemon | Provision source trên remote hoặc đổi sang image/config |
| `Permission denied` | UID/GID, ACL, SELinux/AppArmor, host sharing | Kiểm tra user/process và permissions/labels |
| File host sửa nhưng app không thấy | App cache, file watcher, VM sharing, source mount khác | Đọc trực tiếp qua container và kiểm tra runtime |
| Relative mount trỏ sai thư mục khi dùng override | Base Compose file/project directory khác mong đợi | `-f` order, `--project-directory`, resolved source |
| Source file mất sau `up`/recreate | File host đã bị đổi/xóa, không nằm trong image | Kiểm tra host source và ownership |
| Bind RW ghi làm hỏng host source | Quyền mount quá rộng, process chạy root | Giảm mount scope, RO, quyền UID/GID và restore backup |
| `read_only: true` nhưng app vẫn ghi được đâu đó | Một mount khác writable hoặc rootfs không read-only | Inspect tất cả mounts/HostConfig |
| `localhost` HTTP trên laptop không truy cập remote viewer | Port publish ở remote Docker host | Xác định host/SSH tunnel, không mở public port bừa bãi |
| Cache/DB data biến mất trên host khác | Named volume/host path là state cục bộ | Thiết kế backup/replication/storage rõ |
| Windows có path sai drive/colon | Short syntax path parsing, backend không share | Long syntax, Compose resolved model và Desktop file sharing |
| Linux case-sensitive làm mất file | Tên path khác hoa/thường | So đúng tên thật trên daemon filesystem |
| App trong image có file nhưng sau mount biến mất | Bind che target image | Kiểm tra target và loại bỏ/chuyển mount |

### 18.3. Lệnh chẩn đoán đọc-only trước khi tác động

```bash
docker context show
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --no-color --tail=100
```

Nếu không có file `compose.yaml` ở thư mục hiện tại, cần chỉ rõ `-f` và project directory thích hợp. Với Compose project production, **không** dùng `down -v`, `system prune` hoặc `chmod -R 777` làm bước chẩn đoán.

### 18.4. Kiểm chứng model và runtime là hai phép thử khác nhau

Ví dụ có `viewer`:

```bash
docker compose -p bindproof-a -f compose.yaml config --quiet
docker compose -p bindproof-a -f compose.yaml ps -a
docker compose -p bindproof-a -f compose.yaml ps -q viewer
```

Lệnh `config` giúp biết mô hình hợp lệ. Container ID và `docker inspect` giúp biết runtime mount. Nếu project đang chạy bằng `-p` khác, phải dùng **đúng tên project** để không inspect nhầm container.

## 19. Checklist thiết kế bind mount giữa nhiều môi trường

- [ ] Tôi biết **Docker context/daemon host** và terminal Compose có ở cùng filesystem hay không.
- [ ] Tôi không giả định Docker daemon từ xa tự đọc/copy được file trên laptop của tôi.
- [ ] Tôi hiểu Docker Desktop có file-sharing/VM backend đặc biệt, không phải quy tắc cho mọi remote daemon.
- [ ] Tôi đã xác định path dựa trên base Compose file, `-f` order và `--project-directory` khi dùng nhiều file.
- [ ] Tôi phân biệt `./fixtures:/fixtures` là bind, còn `fixtures:/fixtures` thường là named volume.
- [ ] Tôi dùng `type: bind`/`source`/`target` rõ ràng cho config/fixtures quan trọng.
- [ ] Tôi đặt `bind.create_host_path: false` khi source phải tồn tại, không muốn tự tạo directory rỗng.
- [ ] Tôi xác minh đúng **file vs directory**, symlink/canonical path, case và nội dung source.
- [ ] Tôi kiểm tra nguồn nằm trên filesystem mà **daemon** có quyền truy cập, không chỉ client.
- [ ] Tôi biết Docker-in-Docker/remote CI có workspace khác với Docker daemon.
- [ ] Tôi không dùng bind mount source code host để ghi đè image đã kiểm thử ở staging/prod.
- [ ] Tôi chỉ mount phạm vi tối thiểu, ưu tiên `read_only: true` nếu không cần ghi.
- [ ] Tôi phân biệt root filesystem read-only với read-only của từng mount.
- [ ] Tôi kiểm tra UID/GID, file permissions, SELinux/ACL và Desktop file-sharing.
- [ ] Tôi không đưa Docker socket, home directory hoặc thư mục secrets vào workload chỉ để debug.
- [ ] Tôi hiểu named volume không tự chuyển dữ liệu sang host khác; có backup/restore/replication theo yêu cầu.
- [ ] Tôi cân nhắc image, configs, secrets, named volume hoặc Compose Watch thay bind mount theo mục tiêu.
- [ ] Tôi kiểm tra `docker compose config` với đúng env/profile/override và tránh lộ secret trong output.
- [ ] Tôi kiểm tra `docker inspect .Mounts`: source/target/type/RW trên container thực.
- [ ] Tôi phân biệt lỗi file-sharing với app không tự reload config khi source đổi.
- [ ] Tôi không dùng `down --volumes` hoặc Docker global prune để sửa lỗi đường dẫn.
- [ ] Tôi có thử nghiệm tương đương trên môi trường thực tế trước khi đưa vào production/CI.
- [ ] Tôi đã cô lập project/host ports/data của lab và dọn đúng project sau thực hành.

**Câu hỏi tự kiểm tra**

1. Vì sao Docker CLI chạy trên laptop không đồng nghĩa Docker daemon từ xa có thể đọc `./fixtures` của laptop?
2. Docker Desktop đã bổ sung cơ chế gì khiến local bind mount hoạt động dù daemon Linux nằm trong VM?
3. `source: ./config` trong Compose được resolve dựa trên những yếu tố nào?
4. Trong multi-file `-f compose.yaml -f deploy/compose.ci.yaml`, relative path ở override thường được tính từ đâu?
5. Vì sao short syntax `./settings.yaml:/app/settings.yaml` có thể gây lỗi “is a directory” khi source chưa tồn tại?
6. Long syntax `bind.create_host_path: false` giúp phát hiện sai sót gì?
7. `fixtures:/fixtures` và `./fixtures:/fixtures` có cùng kiểu volume không?
8. `read_only: true` ở cấp service khác gì ở cấp bind mount?
9. Docker-in-Docker có thể không thấy thư mục checkout trong CI job container vì sao?
10. Tại sao named volume dễ tái sử dụng Compose model hơn bind path nhưng **không tự** đảm bảo dữ liệu đa host?
11. Khi mount `./config` vào `/app/config`, tại sao file đã `COPY` vào image có thể không còn được app nhìn thấy?
12. Trong lab, tại sao thay `marker.txt` trên host đổi response HTTP dù image không đổi?
13. Tại sao hai project A/B dùng cùng Python image nhưng đọc hai chuỗi `origin=...` khác nhau?
14. Vì sao `docker compose config --quiet` pass chưa chứng minh source path tồn tại trên daemon host?
15. Khi `docker inspect .Mounts` báo `RW=false`, có thể kết luận toàn bộ container hoàn toàn không ghi được dữ liệu không?
16. Điều gì cần xem xét trước khi dùng `:z`/`:Z` với host SELinux?
17. Vì sao mount Docker socket `:ro` vẫn không có nghĩa Docker API chỉ cho phép đọc?
18. Với production multi-environment, khi nào nên dùng image/configs/secrets thay cho source bind mount?

## 20. Tài liệu tham khảo chính thức

- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Engine — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/)
- [Docker Compose — Networking and service discovery](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose — Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Docker Compose — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Compose Specification — Services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Compose Specification — Services: bind mounts](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Compose Specification — Volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Compose Specification — Configs](https://docs.docker.com/reference/compose-file/configs/)
- [Compose Specification — Secrets](https://docs.docker.com/reference/compose-file/secrets/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Compose — Watch / sync](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Compose CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Engine CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Desktop — File sharing](https://docs.docker.com/desktop/settings-and-maintenance/settings/#file-sharing)
- [Docker Desktop — WSL 2 backend on Windows](https://docs.docker.com/desktop/features/wsl/)
- [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Engine — User namespace isolation](https://docs.docker.com/engine/security/userns-remap/)

**Ghi nhớ:** **Bind mount là một phụ thuộc vào filesystem mà Docker daemon/runtime có thể truy cập**, không phải một bản copy tự động từ máy chạy Docker CLI. Compose xử lý relative path và merge file ở phía cấu hình, nhưng runtime chỉ mount được nguồn thực sự tồn tại, đúng loại và có quyền trên host/backend tương ứng. Với local development, bind mount thường tiện; với CI, remote daemon và production, cần xác minh context, file sharing, absolute/resolved source và ownership — hoặc chuyển sang **image đã kiểm chứng, named volume, configs/secrets hoặc cơ chế đồng bộ được quản lý**. Dùng `create_host_path: false` để tránh tạo folder rỗng âm thầm, kiểm tra `docker inspect .Mounts` và đừng chữa lỗi path bằng cách mở rộng đặc quyền hay xóa dữ liệu.
