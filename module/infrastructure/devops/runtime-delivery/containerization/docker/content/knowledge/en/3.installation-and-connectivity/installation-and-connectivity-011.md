# Phân biệt cấu hình CLI, cấu hình daemon và cấu hình ứng dụng

## 1. Vì sao cần tách ba lớp cấu hình?

Lệnh `docker run -e APP_MODE=staging nginx:alpine` được gõ trong terminal nhưng giá trị `APP_MODE` không phải cấu hình của chương trình Docker CLI. CLI chỉ là nơi nhận lệnh và gửi yêu cầu; Docker daemon quản lý Engine; container nhận biến môi trường; còn ứng dụng bên trong container quyết định cách sử dụng giá trị này.

Nhầm các lớp cấu hình là nguyên nhân phổ biến của những tình huống: đổi Docker context nhưng ứng dụng vẫn kết nối sai database; chỉnh `daemon.json` rồi chờ container cũ nhận biến môi trường mới; sửa `.env` nhưng tiến trình vẫn chạy với cấu hình được chốt từ lần tạo container trước; hoặc đặt proxy trong container rồi thắc mắc vì sao Engine không kéo được image.

Trong chương **Cài đặt và kết nối** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, bài học này cung cấp nền tảng để vận hành Docker Engine, image, container, network, volume, Dockerfile, BuildKit và Compose, đồng thời hỗ trợ tối ưu tài nguyên, bảo mật chuỗi cung ứng và xử lý sự cố triển khai.

Sau bài học, người học có thể:

- Xác định **ai đọc**, **đọc ở đâu**, **áp dụng cho phạm vi nào** và **có hiệu lực lúc nào** đối với một thiết lập Docker.
- Phân biệt `~/.docker/config.json` và Docker context với `daemon.json`, `compose.yaml`, Dockerfile và tệp cấu hình ứng dụng.
- Sử dụng lệnh kiểm tra CLI, Engine và container để xác định chính xác tầng gặp lỗi.
- Giải thích sự khác nhau giữa biến môi trường của tiến trình CLI, daemon và ứng dụng.
- Chọn cách thay đổi cấu hình an toàn, tái lập được giữa môi trường phát triển, kiểm thử và sản xuất.

## 2. Mô hình ba tầng

```mermaid
flowchart TB
    U["Người dùng hoặc CI"] --> CLI["Docker CLI / plugin"]
    CLICFG["CLI: flags, context, DOCKER_HOST, DOCKER_CONFIG, config.json"] --> CLI
    CLI -->|"Docker Engine API"| D["Docker daemon (dockerd)"]
    DCFG["Daemon: daemon.json, service flags, daemon environment"] --> D
    D -->|"Tạo / quản lý"| C["Container và runtime config"]
    APP["Dockerfile ENV, -e, --env-file, Compose, app config, secrets"] --> C
    C --> PROC["Tiến trình ứng dụng"]
    D --> R["Network / volume / logging / image management"]
```

Các thành phần có trách nhiệm khác nhau:

| Tiêu chí | Cấu hình CLI | Cấu hình daemon | Cấu hình ứng dụng/container |
| --- | --- | --- | --- |
| Ai đọc? | Tiến trình `docker` hoặc plugin CLI | Tiến trình `dockerd` ở Engine server | Runtime khi tạo container và/hoặc tiến trình ứng dụng |
| Nhằm mục đích gì? | Chọn endpoint, context, xác thực client, định dạng hiển thị | Quy tắc mặc định và chính sách vận hành Engine | Khởi chạy workload, biến môi trường, file, network/mount, tham số chương trình |
| Ở đâu? | Máy chạy CLI, hồ sơ người dùng hoặc phiên shell | Máy chạy daemon/Engine | Tệp triển khai, image và cấu hình container/ứng dụng |
| Ví dụ | `docker --context staging ps`, `DOCKER_HOST` | `/etc/docker/daemon.json`, cấu hình systemd của Docker | `docker run -e`, `compose.yaml`, `ENV`, file `config.yaml` |
| Kiểm tra | `docker context show`, `docker context ls` | `docker info`, trạng thái/log dịch vụ | `docker inspect`, `docker compose config`, log và hành vi ứng dụng |
| Khi nào đổi có hiệu lực? | Thường ở các lệnh CLI kế tiếp | Sau khi daemon nhận cấu hình, có thể cần reload/restart | Thường khi tạo lại container hoặc khi ứng dụng đọc/reload cấu hình |

**Một lệnh CLI có thể chứa tham số thuộc tầng khác.** `docker run --memory 512m -e APP_MODE=prod ...` là CLI chuyển thông số giới hạn tài nguyên và biến môi trường vào yêu cầu tạo container. Nó không sửa file cấu hình CLI hoặc thay đổi mặc định toàn cục của daemon.

**Một máy CLI có thể điều khiển nhiều Engine**, kể cả Engine từ xa. Khi dùng Docker Desktop, Engine chạy trong môi trường do Desktop quản lý; đường dẫn cấu hình daemon Linux không nhất thiết nằm trên hệ điều hành host đang chạy terminal.

## 3. Cấu hình Docker CLI

### 3.1 CLI là chương trình phía client

Docker CLI nhận lệnh, chọn endpoint và gọi Docker Engine API. Nó không trực tiếp làm nhiệm vụ chạy container hoặc quản lý các file dữ liệu của daemon. Hai lệnh sau trả lời những câu hỏi khác nhau:

```bash
docker --version
docker version
```

`docker --version` xác nhận CLI có mặt và cho biết phiên bản **client** ngay cả khi không kết nối được daemon. `docker version` có thể cho biết cả **Client** và **Server** khi giao tiếp với Engine thành công. Có phần Client nhưng không có Server là dấu hiệu cần xem kết nối, quyền truy cập hoặc trạng thái daemon.

### 3.2 Nguồn cấu hình CLI

| Nguồn | Ví dụ | Tác động |
| --- | --- | --- |
| Tùy chọn dòng lệnh | `docker --context staging ps` | Chọn Engine cho lệnh cụ thể |
| Biến môi trường CLI | `DOCKER_HOST`, `DOCKER_CONTEXT` | Chọn endpoint hoặc context khi chạy lệnh |
| Biến/chỉ định thư mục cấu hình | `DOCKER_CONFIG` hoặc `docker --config ...` | Chọn nơi CLI đọc cấu hình của người dùng |
| Docker context | `default`, `desktop-linux` hoặc context tự tạo | Gom thông tin endpoint/cách kết nối tới Engine |
| Tệp cấu hình client | `~/.docker/config.json` | Tùy biến hành vi CLI, thông tin credential helper, định dạng đầu ra |
| Plugin CLI | `docker compose`, `docker buildx` | Có thêm tệp dự án và cấu hình riêng theo plugin/builder |

Trên Windows, vị trí mặc định thường tương ứng `%USERPROFILE%\.docker\config.json`. Trên Linux và macOS, vị trí mặc định thường là `~/.docker/config.json`. Nội dung context có thể được lưu trong cấu trúc riêng dưới thư mục Docker config; không giả định tất cả thông tin nằm trong một JSON duy nhất.

Ví dụ **một khóa** trong cấu hình client dùng để đổi cách in danh sách container:

```json
{
  "psFormat": "table {{.ID}}\t{{.Names}}\t{{.Status}}"
}
```

Ví dụ minh họa `config.json` không phải toàn bộ nội dung cần ghi đè: khi có cấu hình thực tế, phải giữ các khóa đang sử dụng khác, đặc biệt phần credential helper và context. `psFormat` là tùy chọn phía CLI, không thay đổi hành vi lưu trữ container của Engine.

### 3.3 Kiểm tra Docker context

```bash
docker context ls
docker context show
docker context inspect default
```

- `docker context ls` hiển thị các context và đánh dấu context đang được chọn.
- `docker context show` in tên context hiện tại.
- `docker context inspect default` mô tả context tên `default`; thay bằng tên khác khi cần kiểm tra endpoint đích khác. Đầu ra có thể chứa thông tin kết nối cần giới hạn người xem.

Ví dụ, nếu đã được cấp context `staging`:

```bash
docker --context staging ps
```

Lệnh gửi yêu cầu tới **Engine mà context staging trỏ đến**. Nó không đổi `APP_MODE` và không khiến ứng dụng tự dùng cơ sở dữ liệu staging. Các biến `DOCKER_HOST`, `DOCKER_CONTEXT` và cờ CLI có thể ảnh hưởng endpoint được chọn; nên tránh thiết lập mâu thuẫn và kiểm tra đầu ra trước khi chạy lệnh thay đổi tài nguyên. Không kết hợp `--host` với `--context` cho cùng một lệnh.

### 3.4 Registry credentials không đồng nghĩa quyền vào daemon

`docker login` liên quan tới việc xác thực với **container registry**. CLI có thể dùng credential helper/store để lưu bí mật riêng. Nếu không dùng cơ chế lưu phù hợp, một phần thông tin xác thực có thể nằm trong `config.json` ở dạng mã hóa đảo ngược được, không phải lưu trữ bí mật an toàn độc lập.

Đăng nhập registry thành công không chứng minh daemon đã kết nối được; ngược lại, `docker ps` thành công không có nghĩa bạn được phép kéo mọi image private. Cần phân biệt **tài khoản chạy CLI**, **quyền truy cập Docker API** và **tài khoản registry**.

## 4. Cấu hình Docker daemon

### 4.1 Daemon nhận cấu hình ở đâu?

`dockerd` là tiến trình dịch vụ phía **Engine server**. Nó thường nhận cấu hình từ tệp JSON, cờ khởi động dịch vụ và biến môi trường của tiến trình daemon.

| Môi trường | Vị trí/cách cấu hình phổ biến |
| --- | --- |
| Linux Engine rootful | `/etc/docker/daemon.json` |
| Linux rootless | Thường là `~/.config/docker/daemon.json` của tài khoản chạy daemon, phụ thuộc `XDG_CONFIG_HOME` nếu có |
| Windows Server Docker Engine | Thường là `C:\ProgramData\docker\config\daemon.json` |
| Docker Desktop | Cài đặt Engine thông qua giao diện Desktop và cơ chế do Desktop quản lý, tùy phiên bản |

Nếu CLI trên laptop điều khiển daemon qua SSH ở máy chủ, sửa `/etc/docker/daemon.json` trên **laptop** không làm thay đổi daemon ở máy chủ đó. Cần xác định đúng host và cơ chế quản lý dịch vụ trước khi thao tác.

### 4.2 Ví dụ thiết lập logging mặc định

Một ví dụ phần nội dung `daemon.json` dành cho logging driver `json-file`:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Ý nghĩa:

- `log-driver` chỉ định logging driver mặc định cho **container mới**.
- `max-size` giới hạn dung lượng file log trước khi xoay vòng theo driver.
- `max-file` xác định số file giữ lại khi xoay vòng.
- Giá trị của `log-opts` trong JSON là **chuỗi**, kể cả giá trị trông như số.

Đây là ví dụ để hiểu cú pháp, không phải chỉ dẫn ghi đè `daemon.json` hiện có. Các container đã được tạo trước khi daemon áp dụng logging mặc định mới thường **không** tự cập nhật logging driver và các tùy chọn đã chốt.

Sau khi sửa cấu hình daemon, có tham số có thể reload, có tham số cần restart; khả năng này phụ thuộc từng khóa và phiên bản Docker. Phải xác thực cấu hình và tránh xung đột với cờ khởi động `dockerd`: nếu một tùy chọn được chỉ định cả trong JSON và flags, daemon có thể từ chối khởi động.

### 4.3 Kiểm tra trạng thái và mặc định của daemon

```bash
docker info
docker info --format '{{.LoggingDriver}}'
docker version
```

`docker info` trả dữ liệu của **Engine đang được CLI chọn**, kể cả khi đó là Engine từ xa. `LoggingDriver` thể hiện driver mặc định do daemon báo cáo, còn container cụ thể có thể có cấu hình logging riêng.

Trên Linux host có systemd và Docker Engine được quản lý như dịch vụ:

```bash
systemctl status docker
```

Lệnh này kiểm tra **dịch vụ cục bộ của Linux host**; nó không tự truy vấn daemon từ xa mà CLI đang dùng. Không thể áp dụng nguyên xi lệnh này trên Windows/macOS chạy Docker Desktop.

### 4.4 Những gì thường thuộc daemon

| Nhóm | Ví dụ | Tác động |
| --- | --- | --- |
| Logging mặc định | `log-driver`, `log-opts` | Quy tắc log cho container tạo mới |
| Mạng Engine | Default address pools, bridge và thiết lập DNS được hỗ trợ | Cách Engine cung cấp network |
| Registry | Mirror, proxy hoặc cài đặt tin cậy TLS theo cơ chế được hỗ trợ | Cách daemon liên lạc với nguồn image |
| Lưu trữ Engine | Data root, một số thiết lập storage | Nơi daemon quản lý image/metadata và filesystem của container |
| Kết nối API | Socket, TLS, các tùy chọn lắng nghe | Cách client được phép truy cập daemon |
| Chế độ chạy daemon | Rootless/rootful và cài đặt dịch vụ | Quyền và mô hình vận hành của Engine |

Không phải mọi giới hạn tài nguyên container đều phải khai báo trong `daemon.json`. Ví dụ `--memory` hay giới hạn CPU thường là **cấu hình của workload cụ thể** được truyền khi tạo container, rồi daemon/runtime áp dụng.

## 5. Cấu hình ứng dụng và container

### 5.1 Biến môi trường runtime

Lệnh dưới đây tạo một container tạm từ Alpine và truyền một biến môi trường **vào container**:

```bash
docker run --rm --name config-demo-011 -e APP_MODE=staging alpine:3.21 printenv APP_MODE
```

Kết quả mong đợi:

```text
staging
```

`-e APP_MODE=staging` không thay đổi `DOCKER_CONTEXT`, `DOCKER_HOST` hay môi trường của tiến trình `dockerd`. Nó là tham số tạo **container**, dù được người dùng nhập thông qua CLI. `--rm` khiến Docker xóa container khi tiến trình kết thúc; image Alpine đã pull có thể vẫn được giữ ở Engine.

### 5.2 Dockerfile ARG và ENV

Một Dockerfile minh họa:

```dockerfile
FROM alpine:3.21
ARG BUILD_VARIANT=standard
ENV APP_MODE=production
CMD ["printenv", "APP_MODE"]
```

- `ARG BUILD_VARIANT` là build argument phục vụ quá trình dựng image; nó không mặc nhiên tồn tại trong môi trường runtime.
- `ENV APP_MODE=production` được lưu thành **giá trị mặc định trong image** và container tạo từ image có thể kế thừa nó.
- `docker run -e APP_MODE=staging image-name` sẽ ghi đè giá trị ENV mặc định khi **tạo container**.
- `ARG` và `ENV` không thích hợp để giữ mật khẩu hoặc token. Với BuildKit, dùng secret mount/SSH mount thích hợp cho các bước build cần quyền truy cập bí mật.

Build lại image sau khi sửa Dockerfile không làm container đang chạy tự nhận image hoặc ENV mới. Triển khai bản mới cần cập nhật image và **tạo lại container** bằng quy trình phù hợp.

### 5.3 Compose là công cụ CLI; compose.yaml chứa mô tả workload

`docker compose` là plugin phía client, đọc mô hình trong `compose.yaml` và gọi Docker API để tạo các đối tượng như container, network và volume. Những khóa như `environment`, `command`, `ports`, `volumes` mô tả **cấu hình runtime ứng dụng**, không phải cấu hình của tiến trình `dockerd`.

Ví dụ `compose.yaml`:

```yaml
services:
  demo:
    image: alpine:3.21
    command: ["printenv", "APP_MODE"]
    environment:
      APP_MODE: ${APP_MODE:-development}
```

Tệp `.env` trong cùng dự án:

```dotenv
APP_MODE=staging
```

Quan sát mô hình và chạy tác vụ:

```bash
docker compose config
docker compose run --rm demo
docker compose down
```

Khi không có nguồn nào ưu tiên hơn ghi đè, Compose nội suy biến `APP_MODE` từ `.env` thành `staging`. Container nhận biến đó vì mô hình đã khai báo trong `environment`. Lệnh `docker compose run --rm demo` in `staging` rồi xóa container chạy tạm.

**Ba khái niệm dễ nhầm:**

1. Tệp **`.env` của Compose** thường cung cấp biến cho **nội suy mô hình**. Có biến trong `.env` không có nghĩa mọi container đều tự nhận biến đó.
2. Thuộc tính **`env_file:` của một service** là cách đưa biến từ file chỉ định vào **môi trường container**.
3. Thuộc tính **`environment:`** khai báo trực tiếp biến trong mô hình service; với cùng một khóa trong `environment` và `env_file`, `environment` thường có quyền ưu tiên theo ngữ nghĩa Compose.

Biến môi trường của tiến trình chạy Compose cũng có thể ưu tiên hơn giá trị trong `.env` khi nội suy. Vì vậy cùng một `compose.yaml` nhưng CI và laptop có thể cho ra cấu hình khác nhau. `docker compose config` hữu ích để quan sát mô hình đã xử lý, nhưng đầu ra có thể chứa giá trị nhạy cảm: không đăng lên log công khai.

### 5.4 Tệp cấu hình ứng dụng và bind mount

Ứng dụng cũng có thể đọc file YAML/JSON riêng, secret hoặc flags của chính chương trình. Ví dụ một host Linux đã có file `/srv/myapp/config.yaml`, có thể gắn file đó vào container dưới dạng chỉ đọc:

```bash
docker run --rm --mount type=bind,src=/srv/myapp/config.yaml,dst=/app/config.yaml,readonly my-app-image:1.0
```

`my-app-image:1.0` chỉ là tên image minh họa, muốn thực thi cần có image và ứng dụng phù hợp. Đường dẫn nguồn bind mount nằm trên **host chạy daemon**, không mặc nhiên là đường dẫn laptop chạy CLI. Read-only hạn chế sửa file từ container, nhưng không thay thế việc bảo vệ dữ liệu bí mật.

Nếu ứng dụng chỉ đọc file một lần khi startup, việc thay nội dung file host không đảm bảo ứng dụng nhận thay đổi. Ứng dụng có thể cần tín hiệu reload, restart hoặc tạo lại container, tùy cơ chế hỗ trợ.

### 5.5 Biến môi trường, config file và secrets khác nhau

Biến môi trường thuận tiện cho cấu hình không nhạy cảm nhưng có thể hiện trong output inspect, log, báo cáo sự cố hoặc hệ thống giám sát nếu xử lý không cẩn thận. Secret nên được cấp qua cơ chế được hỗ trợ và kiểm soát quyền đọc. Không xem `-e PASSWORD=...` là cách bảo vệ bí mật đủ an toàn chỉ vì giá trị không nằm trong source code.

Các thuộc tính container như network, mounts, CPU/RAM limit, published port cũng là **cấu hình của workload**, được Engine thực hiện khi tạo/chạy container. Nội dung config ứng dụng, chẳng hạn tên database hoặc cổng mà chương trình lắng nghe, lại cần được chính ứng dụng hiểu và áp dụng.

## 6. Hiệu lực và thứ tự ưu tiên

Ba tầng không có một “thứ tự ưu tiên chung” vì mỗi tầng trả lời câu hỏi riêng:

- CLI trả lời: **“Gửi yêu cầu tới Engine nào?”**
- Daemon trả lời: **“Engine vận hành như thế nào?”**
- Container/ứng dụng trả lời: **“Chạy workload với cấu hình gì?”**

Trong từng tầng có thể có nguồn ghi đè nhau:

| Tình huống | Nguồn chi phối | Kết quả |
| --- | --- | --- |
| Context mặc định đang là `dev`, lệnh dùng `--context staging` | Tham số CLI của lệnh | Yêu cầu gửi tới Engine staging đã khai báo |
| CLI có `DOCKER_HOST` hoặc `DOCKER_CONTEXT` trong phiên shell | Biến môi trường và tùy chọn CLI theo quy tắc chọn endpoint | Có thể dùng endpoint khác context ghi trong cấu hình mặc định |
| Daemon đặt driver log mặc định; container tạo với `--log-driver` khác | Tùy chọn tạo container so với mặc định daemon | Container có thể có driver log riêng |
| Dockerfile đặt `ENV APP_MODE=production`, `docker run -e APP_MODE=staging` | Giá trị runtime khi tạo container | Ứng dụng nhận `staging` |
| Compose dùng `environment: APP_MODE: ${APP_MODE}` và `.env` | Nội suy Compose rồi tạo container | Giá trị nội suy được gửi tới container |
| App lắng nghe cổng 8080, Docker publish `-p 9090:8080` | Cấu hình ứng dụng và kết nối host riêng biệt | Container nghe 8080; host có thể nhận truy cập qua 9090 khi mạng cho phép |

### 6.1 Thay đổi lúc nào mới có tác dụng?

| Thay đổi | Thường có hiệu lực khi |
| --- | --- |
| `docker context use ...` | Các lệnh CLI tiếp theo nếu không bị nguồn khác ghi đè |
| Cấu hình `~/.docker/config.json` | CLI mới đọc lại cấu hình liên quan |
| `daemon.json` | Daemon nhận cấu hình qua reload/restart khi khóa và phiên bản hỗ trợ |
| Logging mặc định daemon | Container tạo **sau khi** cấu hình được áp dụng; container cũ thường giữ thiết lập trước |
| `-e` hoặc `--env-file` của `docker run` | Tạo **container mới** với giá trị mới |
| `compose.yaml` hoặc `.env` | Compose tái áp dụng mô hình và tái tạo container khi cần |
| Dockerfile `ENV` | Build image mới rồi triển khai container mới từ image đó |
| Tệp config được bind mount | Dữ liệu trong container có thể thay đổi; ứng dụng có nhận hay không tùy cách đọc/reload |

`docker restart <container>` chỉ khởi động lại **container hiện có**, không giúp nạp một tập tham số `docker run -e` mới. Để đổi ENV hoặc cấu hình tạo container, thường phải thay container bằng một container được tạo với thông số mới. Tương tự, Docker Compose có thể tái tạo service container khi cấu hình khai báo thay đổi và chạy lệnh áp dụng phù hợp.

## 7. Trường hợp dễ nhầm: proxy

Proxy thể hiện rõ sự độc lập giữa các tầng.

| Cấu hình | Ai áp dụng? | Tác dụng |
| --- | --- | --- |
| `HTTP_PROXY` / `HTTPS_PROXY` đặt cho tiến trình `dockerd` theo cơ chế hỗ trợ | Daemon | Daemon dùng proxy khi cần liên lạc ra ngoài, chẳng hạn với registry |
| Proxy dành cho builder theo driver và cấu hình liên quan | Builder/BuildKit | Các bước build hoặc nguồn dữ liệu có thể sử dụng proxy được cấp |
| Mục `proxies` trong `~/.docker/config.json` | Docker CLI truyền thiết lập phù hợp cho container/build | Hỗ trợ biến proxy cho container/build; **không** đồng nghĩa cấu hình proxy của daemon |
| `docker run -e HTTP_PROXY=...` | Tiến trình trong container | Chỉ ảnh hưởng chương trình trong container có đọc biến proxy đó |
| Proxy của terminal chạy CLI | Tiến trình client có hỗ trợ các biến đó | Phạm vi khác daemon và app |

Nếu `docker pull` thất bại vì daemon không truy cập được registry, chỉ thêm `HTTP_PROXY` vào **container ứng dụng** không giải quyết đường mạng của tiến trình thực hiện pull. Nếu ứng dụng trong container không gọi được API ngoài, daemon có thể vẫn kéo image bình thường; cần kiểm tra proxy tại tầng ứng dụng.

Cách khai báo proxy daemon và builder khác nhau theo phiên bản, hệ điều hành và driver. Xác định **tiến trình thực hiện kết nối mạng** trước khi sửa cấu hình.

## 8. Thực hành: kiểm tra ba phạm vi mà không sửa daemon

Điều kiện: CLI đã cài, truy cập được Engine thử nghiệm và có thể pull image `alpine:3.21` nếu chưa lưu. Các lệnh dưới đây chỉ đọc thông tin hoặc tạo container tạm rồi tự xóa; không yêu cầu sửa `daemon.json`.

### Bước 1 — Xem cấu hình CLI và kết nối

```bash
docker --version
docker context ls
docker context show
docker version
```

Ghi lại tên context, endpoint dự kiến và trạng thái Client/Server. Nếu phần Server báo lỗi, phải xử lý kết nối hoặc quyền truy cập daemon trước khi thử tạo container.

### Bước 2 — Xem daemon đích

```bash
docker info
docker info --format '{{.LoggingDriver}}'
```

Đây là thông tin từ **Engine được CLI chọn**. Nếu sử dụng Engine từ xa, lệnh không kiểm tra daemon cục bộ của laptop.

### Bước 3 — Cấu hình ứng dụng lần thứ nhất

```bash
docker run --rm -e APP_MODE=practice alpine:3.21 printenv APP_MODE
```

Kết quả dự kiến: `practice`.

### Bước 4 — Chỉ đổi cấu hình ứng dụng

```bash
docker run --rm -e APP_MODE=review alpine:3.21 printenv APP_MODE
docker context show
docker info --format '{{.LoggingDriver}}'
```

Kết quả đầu tiên dự kiến: `review`. Context và logging driver của Engine không đổi chỉ vì bạn đã thay giá trị một biến môi trường trong container mới.

### Bước 5 — Câu hỏi dự đoán

Nếu một container đang chạy đã có `APP_MODE=practice` và bạn gõ `docker restart` mà không tạo lại container, nó có nhận `APP_MODE=review` không? **Không.** Restart dùng cấu hình của chính container đã được tạo. Muốn đổi môi trường runtime cần tạo lại với cấu hình mới.

## 9. Chẩn đoán lỗi theo tầng cấu hình

| Triệu chứng | Nên kiểm tra trước | Cách khoanh vùng |
| --- | --- | --- |
| Không có lệnh `docker` | CLI | Kiểm tra cài đặt và `PATH` |
| `docker --version` hoạt động nhưng `docker ps` không kết nối | Endpoint/daemon/quyền | `docker context show`, `docker version`, trạng thái daemon đích |
| `docker ps` trả về container của “nhầm máy” | CLI | Kiểm tra context, `DOCKER_HOST`, `DOCKER_CONTEXT` và cờ lệnh |
| `docker login` thành công nhưng pull image private thất bại | Registry/daemon/builder | Kiểm tra danh tính registry, tên image, mạng từ phía thực hiện pull |
| Sửa `daemon.json` khiến daemon không khởi động | Daemon | Kiểm tra cú pháp JSON, cờ trùng nhau, log dịch vụ và khả năng hỗ trợ |
| Đổi logging mặc định mà container cũ vẫn không đổi | Daemon và cấu hình container | Xem `HostConfig.LogConfig` trong `docker inspect`; đánh giá việc tạo lại |
| Sửa `.env`/Compose nhưng ứng dụng vẫn nhận biến cũ | Compose/container | `docker compose config`, xác nhận service đã được tái tạo |
| Container gọi DB ở `localhost` nhưng thất bại | Ứng dụng/network | `localhost` bên trong container thường là chính container; kiểm tra DNS/tên dịch vụ và network |
| Docker pull lỗi khi chỉ thiết lập proxy bằng `docker run -e` | Daemon/builder | Kiểm tra proxy của tiến trình thực hiện pull |
| Thay file bind mount mà ứng dụng vẫn dùng giá trị cũ | Ứng dụng | Kiểm tra ứng dụng có hỗ trợ reload hay phải restart, cùng đường dẫn/quyền đọc |
| CI chạy khác laptop dù dùng cùng compose.yaml | CLI/Compose/daemon | So sánh context, builder, shell environment, `.env` và secrets cấp cho workload |

Quy trình chẩn đoán thực tế:

1. **CLI đang kết nối Engine nào?** Chạy `docker context show`, `docker version`.
2. **Daemon đó có phản hồi không?** Chạy `docker info`; nếu lỗi, kiểm tra quyền, endpoint và dịch vụ.
3. **Container thực tế nhận cấu hình nào?** Xem `docker inspect <container>` ở trường `Config`, `HostConfig`, `Mounts`, `NetworkSettings`. Không công khai ENV có secrets.
4. **Ứng dụng lấy cấu hình ở đâu?** Đối chiếu biến môi trường, file, secret, tham số chương trình và thứ tự ưu tiên của chính ứng dụng.
5. **Thành phần nào cần được reload hoặc tái tạo?** Đổi context, sửa daemon, đổi image hay sửa Compose dẫn tới hành động khác nhau.

## 10. Bảo mật và quản trị cấu hình

**CLI:** bảo vệ thư mục cấu hình người dùng, khóa SSH và credential store/helper. Quyền truy cập Docker API cần được kiểm soát riêng; với daemon rootful, quyền dùng Docker socket có thể tương đương đặc quyền rất cao trên host.

**Daemon:** quản lý `daemon.json` và cài đặt dịch vụ theo quy trình thay đổi, kiểm tra trước khi restart; tránh mở Docker API qua TCP không xác thực/không mã hóa hoặc cấp quyền socket tùy tiện. Khi cần truy cập từ xa, ưu tiên SSH hoặc TLS phù hợp.

**Ứng dụng:** phiên bản hóa cấu hình không nhạy cảm trong Compose và repository; đưa secret qua cơ chế quản lý bí mật được hỗ trợ. Tránh commit `.env` có mật khẩu, nhúng thông tin mật vào Dockerfile `ARG`/`ENV`, ghi secret vào log hoặc build cache. Mount chỉ đọc cho cấu hình tĩnh khi phù hợp và bảo vệ quyền trên host.

**Triển khai:** cấu hình cần tái tạo được qua image, Compose/pipeline và hệ thống quản lý cấu hình. Không coi những thay đổi thủ công bên trong container đang chạy là nguồn cấu hình lâu dài.

### Chọn đúng vị trí cấu hình

| Nhu cầu | Tầng cần sửa |
| --- | --- |
| Chuyển từ Engine dev sang staging | CLI context/endpoint |
| Định dạng cách `docker ps` hiển thị | CLI config hoặc flag |
| Logging mặc định cho container mới | Daemon |
| Nơi lưu image và dữ liệu Engine | Daemon/storage và quy trình migration |
| `APP_MODE=production` cho dịch vụ | Cấu hình container/ứng dụng |
| Địa chỉ DB ứng dụng sử dụng | Cấu hình ứng dụng và network phù hợp |
| Mount file cấu hình cho ứng dụng | Cấu hình container/Compose |
| Cấu hình proxy để daemon pull image | Daemon và kết nối registry |
| Cấu hình proxy trong bước dựng image | Builder/BuildKit/build |
| Xác thực tài khoản registry khi dùng CLI | CLI credential helper và cơ chế registry |

## 11. Câu hỏi tự kiểm tra

1. **Đổi context từ dev sang staging có tự thay `APP_MODE` không?** Không. Context chọn Engine; ứng dụng nhận giá trị riêng khi container được tạo.
2. **`docker --version` thành công nhưng `docker ps` lỗi chứng minh điều gì?** CLI hiện diện, còn kết nối Engine hoặc quyền API chưa bảo đảm.
3. **`~/.docker/config.json` có thay thế `daemon.json` không?** Không. Hai file do hai tiến trình khác nhau đọc, có thể nằm ở hai máy khác nhau.
4. **Đổi `ENV` trong Dockerfile rồi build lại có làm container cũ nhận giá trị mới không?** Không; cần triển khai image mới và tạo lại container nếu muốn thay cấu hình image/runtime.
5. **Biến trong `.env` của Compose có tự vào mọi container không?** Không. Biến chủ yếu phục vụ nội suy; phải được mô hình truyền vào container khi cần.
6. **Đặt proxy trong `docker run -e` có giúp daemon kéo image không?** Không. Biến đó dành cho tiến trình container, không phải môi trường của daemon.
7. **Sửa logging mặc định daemon có làm mọi container đang chạy đổi driver không?** Thông thường không. Container cũ giữ cấu hình đã chốt khi tạo.
8. **Ứng dụng không kết nối được database thì nên sửa gì?** Kiểm tra cấu hình địa chỉ DB, quyền/secret, network và cách ứng dụng nạp cấu hình; không mặc định lỗi ở CLI hoặc `daemon.json`.
9. **Vì sao không nên đăng toàn bộ `docker compose config` hay `docker inspect` lên kênh công khai?** Đầu ra có thể chứa biến môi trường, thông tin kết nối hoặc dữ liệu nhạy cảm.

**Ghi nhớ:** **CLI** xác định cách gửi yêu cầu và Engine đích; **daemon** quyết định cách Engine hoạt động; **cấu hình container/ứng dụng** xác định workload. Khi có một thay đổi, hãy hỏi **ai đọc giá trị, đọc tại đâu, có hiệu lực khi nào và thành phần nào phải được reload hoặc tạo lại**.

