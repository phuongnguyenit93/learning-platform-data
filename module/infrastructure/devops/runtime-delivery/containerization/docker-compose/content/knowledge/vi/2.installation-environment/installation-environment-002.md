# Cài đặt Compose CLI plugin và kiểm tra bằng `docker compose version`

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt Docker Engine, Docker CLI và Docker Compose CLI plugin.
- Chọn cách cài Compose phù hợp với Windows, macOS hoặc bản phân phối Linux đang sử dụng.
- Kiểm tra Docker đã nhận diện Compose bằng lệnh `docker compose version`, biết đọc kết quả và xác định khi nào việc cài đặt thành công.
- Xử lý các lỗi phổ biến: thiếu plugin, thiếu kho gói Docker, sai kiến trúc tệp thực thi hoặc Docker Engine chưa chạy.

Đây là bước chuẩn bị cho module **DEVOPS_DOCKER_COMPOSE**. Trong module này, bạn sẽ dùng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; sau đó dựng stack phát triển/kiểm thử có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và các sự cố vận hành. Vì mọi thao tác tiếp theo đều dùng `docker compose ...`, việc xác minh đúng CLI ngay từ đầu giúp tránh nhầm lẫn khi thực hành.

## 1. Hiểu thành phần cần cài

| Thành phần | Vai trò | Cách kiểm tra thường dùng |
| --- | --- | --- |
| **Docker Engine** | Chạy và quản lý container, image, network, volume qua Docker daemon. | `docker info` (cần kết nối được daemon). |
| **Docker CLI** | Chương trình `docker` mà bạn gõ trong terminal để giao tiếp với Docker Engine. | `docker --version`. |
| **Docker Compose CLI plugin** | Bổ sung nhóm lệnh `docker compose` vào Docker CLI để quản lý ứng dụng gồm nhiều service mô tả trong `compose.yaml`. | `docker compose version`. |
| **Docker Desktop** | Bộ cài cho máy trạm Windows, macOS và Linux; đã bao gồm Docker CLI, Engine và Compose. | Khởi động Docker Desktop, rồi chạy các lệnh kiểm tra tương ứng. |

Compose hiện đại được gọi qua **hai từ tách nhau**:

```bash
docker compose version
```

Lệnh `docker-compose` (có dấu gạch nối) có thể trỏ đến bản standalone cũ hoặc cơ chế tương thích của một số bản cài. Việc `docker-compose --version` chạy được **không đủ chứng minh** Docker CLI đã nhận plugin `compose`. Trong khóa học này, hãy dùng cú pháp `docker compose`.

Một điểm quan trọng: **`docker compose version` kiểm tra CLI/plugin và thường không cần Docker daemon đang chạy**. Ngược lại, muốn tạo hoặc chạy container bằng `docker compose up`, bạn cần Docker Engine đang hoạt động và tài khoản hiện tại có quyền truy cập daemon.

## 2. Kiểm tra môi trường trước khi cài

Mở terminal phù hợp: PowerShell/Windows Terminal trên Windows, Terminal trên macOS, hoặc terminal Bash trên Linux.

```bash
docker --version
docker compose version
```

Diễn giải kết quả:

1. Nếu cả hai lệnh đều trả về phiên bản hợp lệ, Compose CLI plugin đã sẵn sàng; bạn có thể chuyển sang phần **5. Xác minh và kiểm tra thực tế**.
2. Nếu `docker` không được nhận diện, bạn cần cài Docker CLI hoặc Docker Desktop trước.
3. Nếu `docker --version` chạy được nhưng `docker compose version` báo không có lệnh `compose`, hãy cài hoặc sửa Compose CLI plugin bằng một trong các cách bên dưới.

Các lệnh trong ví dụ không yêu cầu một số phiên bản Compose cố định: phiên bản hiển thị phụ thuộc thời điểm và kênh cài đặt. Với máy học tập cá nhân, ưu tiên bản ổn định được phân phối chính thức; với CI hoặc môi trường nhóm, có thể thống nhất phiên bản theo chính sách dự án.

## 3. Windows và macOS: dùng Docker Desktop

**Docker Desktop đã đi kèm Compose**, vì vậy thông thường bạn **không phải tải riêng tệp thực thi Compose** trên Windows hoặc macOS.

1. Truy cập [trang cài Docker Desktop chính thức](https://docs.docker.com/desktop/), chọn bộ cài tương ứng hệ điều hành và kiến trúc máy.
2. Cài đặt theo trình hướng dẫn. Trên Windows, làm theo yêu cầu về WSL 2/ảo hóa nếu bộ cài thông báo; trên macOS, chọn đúng bản cho Apple silicon hoặc Intel.
3. **Khởi động Docker Desktop** và chờ ứng dụng thông báo Docker Engine đã sẵn sàng.
4. Mở một **terminal mới** để nhận đúng biến môi trường và đường dẫn lệnh, rồi chạy:

```powershell
docker --version
docker compose version
docker info
```

`docker compose version` xác nhận plugin được nhận diện. `docker info` kiểm tra thêm việc CLI kết nối được Docker Engine để chuẩn bị chạy ứng dụng nhiều container.

Nếu Windows đang sử dụng WSL 2, hãy phân biệt nơi chạy lệnh: PowerShell trên Windows và terminal của bản phân phối Linux trong WSL là **hai môi trường shell khác nhau**. Khi muốn chạy Docker từ WSL, kiểm tra Docker Desktop đã bật tính năng tích hợp WSL cho bản phân phối đó theo [hướng dẫn Docker Desktop WSL](https://docs.docker.com/desktop/features/wsl/).

Trên Linux desktop, Docker Desktop cũng là một lựa chọn có sẵn Compose. Tuy nhiên, với Linux server hoặc máy ảo chỉ có terminal, cách cài bằng package bên dưới thường phù hợp hơn.

## 4. Linux: cài Docker Compose CLI plugin bằng package

Phần này dành cho Linux đã có **Docker Engine và Docker CLI**. Nếu chưa cài hai thành phần đó, thực hiện theo [hướng dẫn cài Docker Engine cho bản phân phối của bạn](https://docs.docker.com/engine/install/) trước. Các gói `docker-compose-plugin` dưới đây được cung cấp qua **kho package chính thức của Docker**; nếu máy chỉ có kho mặc định của hệ điều hành, lệnh cài có thể báo không tìm thấy gói.

### 4.1. Ubuntu và Debian

Sau khi đã cấu hình kho Docker phù hợp với bản phân phối:

```bash
sudo apt-get update
sudo apt-get install docker-compose-plugin
```

Kiểm tra ngay sau khi cài:

```bash
docker compose version
```

Không cần chạy `sudo` với `docker compose version` trong trường hợp thông thường. Việc cài package bằng `sudo` và việc chạy plugin bằng tài khoản người dùng là hai thao tác khác nhau.

### 4.2. Fedora, RHEL và các bản phân phối dựa trên RPM

Sau khi cấu hình kho Docker chính thức cho bản phân phối:

```bash
sudo dnf install docker-compose-plugin
docker compose version
```

Trên hệ thống sử dụng `yum` thay vì `dnf`, có thể dùng:

```bash
sudo yum install docker-compose-plugin
docker compose version
```

Tên trình quản lý gói và việc thiết lập repository phụ thuộc hệ điều hành; không nên thay lệnh của Ubuntu/Debian bằng lệnh RPM hoặc ngược lại.

### 4.3. Khi cần cài thủ công trên Linux

Nếu máy không dùng được repository Docker, có thể cài plugin vào thư mục mà Docker CLI tìm kiếm. Cách này đòi hỏi tự quản lý việc cập nhật, nên ưu tiên **package** nếu có thể.

Ví dụ cho **Linux x86_64**, sử dụng một phiên bản cụ thể được chọn từ [Docker Compose Releases](https://github.com/docker/compose/releases):

```bash
# Thay vX.Y.Z bằng một tag release có thật, ví dụ v5.6.0.
COMPOSE_VERSION="vX.Y.Z"
DOCKER_CONFIG="${DOCKER_CONFIG:-$HOME/.docker}"
mkdir -p "$DOCKER_CONFIG/cli-plugins"

curl -fSL \
  "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64" \
  -o "$DOCKER_CONFIG/cli-plugins/docker-compose"

chmod +x "$DOCKER_CONFIG/cli-plugins/docker-compose"
docker compose version
```

Lưu ý khi thực hiện:

- **Phải thay** `vX.Y.Z` bằng tag release tồn tại trước khi chạy; chuỗi này là ký hiệu minh họa, không phải phiên bản dùng được. Kiểm tra nguồn tải và checksum/chữ ký phát hành khi chính sách môi trường yêu cầu.
- Kiểm tra kiến trúc bằng `uname -m`. Với máy ARM64, chọn đúng tài sản phát hành tương ứng, chẳng hạn `docker-compose-linux-aarch64`; không dùng binary x86_64 cho ARM64.
- Đường dẫn `$HOME/.docker/cli-plugins/docker-compose` chỉ cài cho người dùng hiện tại (nếu không đặt `DOCKER_CONFIG` khác). Để cài dùng chung trên Linux, tài liệu Docker hướng dẫn dùng thư mục `/usr/local/lib/docker/cli-plugins` với quyền phù hợp.
- Sau này cần tự cập nhật tệp binary khi nâng cấp Compose; bản cài thủ công không tự cập nhật qua `apt`, `dnf` hay Docker Desktop.

Không đặt plugin Compose vào đường dẫn `/usr/local/bin/docker-compose` rồi mặc định cho rằng `docker compose` sẽ hoạt động: đường dẫn này thường gắn với cách cài **standalone**, không phải cách Docker CLI nhận plugin.

## 5. Xác minh và kiểm tra thực tế

### 5.1. Bằng chứng cài đặt thành công

Trong terminal đang sử dụng để thực hành, chạy:

```bash
docker compose version
```

Ví dụ kết quả (chỉ minh họa định dạng, số phiên bản thực tế có thể khác):

```text
Docker Compose version v5.x.y
```

Nếu lệnh hoàn tất với mã thoát `0` và in ra thông tin phiên bản Compose, **Docker CLI đã nhận diện và có thể gọi Compose plugin**. Bạn không cần một kết quả phiên bản trùng khớp với ví dụ để đạt mục tiêu bài học.

Bạn cũng có thể xem nhóm lệnh và các tùy chọn:

```bash
docker compose --help
```

Điều này giúp xác nhận terminal đang sử dụng đúng cú pháp `docker compose` và thấy các lệnh sau này như `config`, `up`, `ps`, `logs`, `down`.

### 5.2. Phân biệt kiểm tra plugin với kiểm tra daemon

```bash
docker --version
docker compose version
docker info
```

| Lệnh | Kiểm tra điều gì? | Cần daemon đang chạy? |
| --- | --- | --- |
| `docker --version` | Docker CLI có thể chạy. | Không. |
| `docker compose version` | Docker CLI tìm và thực thi được Compose plugin. | Thông thường không. |
| `docker info` | CLI giao tiếp được Docker Engine/context hiện tại. | Có. |

Vì vậy, nếu `docker compose version` chạy đúng nhưng `docker info` trả về `Cannot connect to the Docker daemon`, **bài kiểm tra cài Compose đã đạt**, song hệ thống **chưa sẵn sàng chạy container**. Hãy khởi động Docker Desktop hoặc kiểm tra dịch vụ Docker Engine trên Linux.

### 5.3. Thử đọc một tệp Compose tối giản (tùy chọn)

Tạo thư mục thử nghiệm riêng, rồi tạo tệp `compose.yaml` có nội dung:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
```

Mở terminal tại đúng thư mục đó và chạy:

```bash
docker compose config
```

Lệnh trên đọc và chuẩn hóa cấu hình, giúp kiểm tra CLI có thể xử lý tệp Compose mà **chưa cần khởi chạy container**. Khi Docker Engine đã sẵn sàng, nếu muốn kiểm tra sâu hơn, bạn có thể chạy:

```bash
docker compose up -d
docker compose ps
docker compose down
```

`up -d` cần quyền truy cập Docker Engine, có thể tải image từ mạng và yêu cầu cổng `8080` chưa bị ứng dụng khác chiếm. Lệnh `down` dọn container và network do stack thử nghiệm tạo. Không cần chạy phần mở rộng này để chứng minh **Compose CLI plugin đã được cài đặt**.

## 6. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể gặp | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `docker: 'compose' is not a docker command` hoặc thông báo `compose` không được nhận diện | Chưa cài plugin; Docker CLI chưa thấy plugin; terminal dùng Docker CLI khác dự kiến. | Chạy `docker --version`; cài plugin đúng cách; mở terminal mới; kiểm tra vị trí cài plugin hoặc Docker Desktop. |
| `docker: command not found` (Linux/macOS), hoặc PowerShell báo không nhận `docker` | Docker CLI chưa cài hoặc chưa có trong `PATH`. | Cài Docker CLI/Docker Desktop; khởi động lại terminal; kiểm tra đường dẫn thực thi của `docker`. |
| `Unable to locate package docker-compose-plugin` hoặc `No match for argument` | Chưa cấu hình kho Docker chính thức hoặc metadata gói chưa cập nhật. | Cấu hình Docker repository đúng bản phân phối; chạy cập nhật chỉ mục gói rồi cài lại. |
| `permission denied` khi thực thi plugin cài thủ công | Tệp thiếu quyền thực thi hoặc bị hạn chế truy cập. | Kiểm tra quyền tệp; dùng `chmod +x` cho binary trong `cli-plugins`; xác minh vị trí và quyền sở hữu. |
| `exec format error` khi dùng plugin cài thủ công | Tải sai binary cho kiến trúc/hệ điều hành. | Chạy `uname -m`, tải đúng release asset và cài lại. |
| `docker compose version` chạy được nhưng `docker compose up` báo không kết nối Docker daemon | Engine chưa chạy, sai Docker context hoặc tài khoản không có quyền truy cập socket. | Kiểm tra `docker info`, `docker context ls`; khởi động Docker Desktop/Engine và xử lý quyền truy cập Docker theo hướng dẫn quản trị máy. |
| `docker-compose --version` chạy được nhưng `docker compose version` thất bại | Có standalone/alias nhưng Docker CLI chưa nhận Compose plugin. | Cài đúng Compose CLI plugin; xác minh lại bằng cú pháp hai từ `docker compose version`. |

Trên Linux, nếu cài thủ công theo tài khoản người dùng, lệnh `sudo docker compose version` có thể thấy bộ plugin **khác** so với `docker compose version`, bởi `sudo` thường dùng thư mục cấu hình của root. Hãy xác minh trong cùng tài khoản và terminal mà bạn dự định sử dụng.

Nếu nghi ngờ có nhiều bản Compose cùng tồn tại, trên một số bản Docker CLI có thể xem đường dẫn plugin đang được nhận diện bằng:

```bash
docker info --format '{{range .ClientInfo.Plugins}}{{if eq .Name "compose"}}{{.Path}}{{end}}{{end}}'
```

Lệnh này truy vấn thông tin Docker và có thể không hoạt động khi không kết nối được daemon; hãy dùng `docker compose version` làm tiêu chí chính của bài học.

## 7. Bài thực hành tự kiểm tra

**Tình huống:** Nhóm DevOps chuẩn bị máy phát triển để chạy stack gồm API, cơ sở dữ liệu và dịch vụ phụ trợ bằng một tệp `compose.yaml`. Trước khi nhận source code dự án, bạn cần xác nhận máy có Compose CLI plugin phù hợp.

1. Xác định hệ điều hành và hình thức cài đặt thích hợp: Docker Desktop, package Docker trên Linux, hoặc cài thủ công khi thực sự cần.
2. Chạy `docker --version` và ghi lại kết quả.
3. Chạy `docker compose version`; ghi lại **lệnh chính xác**, **phiên bản hiển thị** và việc lệnh thành công hay thất bại.
4. Chạy `docker info` để xác định **thêm** khả năng kết nối Docker Engine; phân biệt kết quả này với kết quả cài plugin.
5. Nếu muốn, tạo `compose.yaml` ví dụ ở phần 5.3 và kiểm tra cú pháp bằng `docker compose config`.

**Tiêu chí hoàn thành:** Bạn gọi được `docker compose version` và nhận dòng phiên bản Compose hợp lệ. Nếu chưa kết nối được daemon, hãy ghi nhận riêng sự cố Engine; không coi đó là bằng chứng cài plugin thất bại.

**Câu hỏi củng cố:** Vì sao lệnh `docker --version` thành công chưa chứng minh Compose đã được cài? Vì sao `docker compose version` có thể thành công trong khi `docker compose up` thất bại? Trả lời bằng cách chỉ rõ thành phần mà từng lệnh kiểm tra.

## Tài liệu tham khảo

- [Docker Docs — Overview of installing Docker Compose](https://docs.docker.com/compose/install/): lựa chọn cài theo hệ điều hành và phân biệt plugin với standalone.
- [Docker Docs — Install the Docker Compose plugin](https://docs.docker.com/compose/install/linux/): cách cài package và thủ công trên Linux, cùng lệnh xác minh.
- [Docker Docs — Install Docker Engine](https://docs.docker.com/engine/install/): thiết lập Docker Engine, Docker CLI và repository chính thức theo bản phân phối.
- [Docker Compose — GitHub Releases](https://github.com/docker/compose/releases): tra cứu phiên bản và binary phát hành chính thức nếu bắt buộc cài thủ công.
