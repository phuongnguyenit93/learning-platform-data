# Kiểm tra môi trường bằng docker version, docker info và hello-world

Sau khi cài Docker Engine hoặc Docker Desktop, cần xác nhận **ba điều khác nhau**: máy có Docker CLI phù hợp, CLI kết nối được tới Docker Engine (daemon) và Engine thực sự tạo/chạy được một container. Ba lệnh `docker version`, `docker info` và `docker run hello-world` lần lượt giúp kiểm tra những điều này.

Bài học thuộc chương **Cài đặt và kết nối** của module Docker, là bước chuẩn bị trước khi thực hành Dockerfile, BuildKit, Compose, image, mạng, volume, giới hạn tài nguyên và bảo mật. Ví dụ hướng đến người dùng Docker trên Linux hoặc Docker Desktop chạy Linux container; một số lệnh quản lý dịch vụ chỉ dành cho Linux có systemd.

## 1. Mục tiêu và sơ đồ kiểm tra

Hoàn thành bài, người học có thể:

1. Giải thích sự khác biệt giữa **Docker CLI**, **Docker Engine API**, **daemon** và **container đang chạy**.
2. Dùng `docker version` để nhận biết phiên bản Client/Server và phát hiện CLI không kết nối được daemon.
3. Dùng `docker info` để xác nhận context, hệ điều hành/kiến trúc của Engine, runtime và một số thiết lập vận hành.
4. Chạy `hello-world`, đọc thông báo thành công, mã thoát và xác định bước bị lỗi nếu chạy thất bại.
5. Kiểm tra an toàn quyền truy cập Docker socket, Docker context và các hạn chế khi thử nghiệm môi trường.

```mermaid
flowchart TD
    A["docker --version: có CLI?"] --> B["docker version: có Client + Server?"]
    B -->|Có| C["docker info: truy cập và đọc cấu hình Engine?"]
    B -->|Không| E["Kiểm tra daemon, context, socket, quyền hoặc TLS"]
    C -->|Có| D["docker run --rm hello-world: container chạy được?"]
    C -->|Không| E
    D -->|Có, in Hello from Docker!| F["Xác nhận đường chạy container cơ bản hoạt động"]
    D -->|Không| G["Phân loại lỗi tải image / tạo task / runtime"]
```

**Quy tắc đọc kết quả:** một lệnh thành công chỉ xác nhận đúng phần nó kiểm tra. Việc `docker --version` chạy được chưa chứng minh daemon có mặt; `docker info` chạy được chưa chứng minh một image bất kỳ khởi động được; `hello-world` chạy được chưa chứng minh mạng ứng dụng, volume, BuildKit hay Compose đã cấu hình chính xác.

## 2. Hiểu Client, Engine và context trước khi kiểm tra

Docker thường sử dụng mô hình **client–server**:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Docker CLI | Chương trình `docker` mà bạn gõ trong terminal; gửi yêu cầu qua Docker Engine API | `docker version`, `docker ps` |
| Docker daemon / Engine | Máy chủ xử lý yêu cầu về image, container, network, volume và runtime | `dockerd` trên Linux hoặc Engine bên trong Docker Desktop |
| Docker context | Cấu hình đầu kết nối tới Engine; có thể trỏ đến máy local, VM hoặc máy từ xa | `default`, `desktop-linux`, context SSH |
| Container runtime | Lớp phía sau Engine để thực thi tiến trình container, thường thông qua containerd và `runc` | Bắt đầu tiến trình của `hello-world` |

CLI và daemon **không bắt buộc ở cùng máy**. Chẳng hạn Docker Desktop trên Windows/macOS cung cấp Docker CLI trên máy chủ giao diện nhưng Linux Engine có thể chạy trong một máy ảo Linux. CLI trên laptop cũng có thể được cấu hình để điều khiển một Engine trên server. Vì thế, thông tin **Client OS/Arch** và **Server OS/Arch** có thể khác nhau mà không phải là lỗi.

Trước khi đi sâu hơn, xem context đang được CLI lựa chọn:

```bash
docker context ls
docker context show
```

Trong `docker context ls`, dấu `*` chỉ context được chọn. Các biến môi trường như `DOCKER_HOST` và `DOCKER_CONTEXT`, hoặc các tùy chọn `--context` / `--host`, có thể ảnh hưởng tới endpoint mà lệnh thực sự sử dụng. Khi đang chẩn đoán, hãy kiểm tra cả biến môi trường và các tùy chọn dòng lệnh; đừng chỉ dựa vào tên context hiển thị.

## 3. Bước 1 — Kiểm tra CLI và kết nối bằng docker version

Chạy lần lượt:

```bash
docker --version
docker version
```

Hai lệnh có mục đích khác nhau:

| Lệnh | Câu hỏi được trả lời | Giới hạn |
| --- | --- | --- |
| `docker --version` | Terminal có tìm được Docker CLI và CLI có thể in phiên bản? | **Chỉ** kiểm tra CLI, không kết nối daemon |
| `docker version` | CLI báo phiên bản gì, có liên lạc và lấy được phiên bản Engine không? | Chưa chạy thử container |

Đầu ra thành công của `docker version` thường chia hai phần, tương tự ví dụ giản lược sau. Các số chỉ để minh họa, không phải yêu cầu về phiên bản cần cài:

```text
Client: Docker Engine - Community
 Version:           <client-version>
 API version:       <client-api-version>
 OS/Arch:           linux/amd64
 Context:           default

Server: Docker Engine - Community
 Engine:
  Version:          <server-version>
  API version:      <server-api-version>
  OS/Arch:          linux/amd64
 containerd:
  Version:          <containerd-version>
 runc:
  Version:          <runc-version>
```

Các trường cần quan sát:

- **Client / Version:** phiên bản Docker CLI bạn đang gọi.
- **Server / Engine / Version:** phiên bản Docker Engine mà CLI đã kết nối.
- **API version:** phiên bản giao thức Docker Engine API được hỗ trợ hoặc thương lượng; Client và Server không cần có cùng số phiên bản sản phẩm. Docker CLI thông thường thực hiện **API version negotiation** để chọn API tương thích.
- **Context:** ngữ cảnh kết nối đang dùng; có thể là local, Docker Desktop hoặc Engine từ xa.
- **OS/Arch:** hệ điều hành và kiến trúc tương ứng với Client hoặc Server.
- **containerd/runc:** nếu được liệt kê, cho thấy phiên bản các thành phần thực thi liên quan; danh sách thực tế phụ thuộc kiểu cài đặt.

Để trích xuất một vài thông tin gọn phục vụ ghi chú vận hành:

```bash
docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'
docker version --format '{{.Server.Version}}'
```

Các mẫu `--format` dùng **Go template**. Lệnh trích xuất thông tin Server đòi hỏi CLI kết nối được Engine.

### Nếu chỉ có Client hoặc xuất hiện lỗi kết nối

Ví dụ thông báo có thể có phần:

```text
Client:
 ...
Server:
 ERROR: Cannot connect to the Docker daemon ...
```

Đây là dấu hiệu CLI đã được cài và chạy được, nhưng chưa truy cập thành công Engine theo endpoint đang chọn. Nguyên nhân có thể là Docker daemon chưa chạy, Docker Desktop chưa sẵn sàng, context trỏ sai, socket không có quyền truy cập hoặc kết nối TLS/SSH từ xa gặp lỗi. Lỗi này **chưa phải bằng chứng image hay ứng dụng bị hỏng**.

Trường hợp terminal báo `docker: command not found` hoặc `docker is not recognized` thì vấn đề xảy ra **trước khi** gọi tới Engine: Docker CLI chưa được cài, chưa có trên `PATH` hoặc terminal chưa nhận thay đổi môi trường.

## 4. Bước 2 — Kiểm tra môi trường Engine bằng docker info

Sau khi `docker version` đã hiện thông tin Server, chạy:

```bash
docker info
```

`docker info` lấy thông tin cấu hình và trạng thái Engine. Tùy phiên bản, loại image store và hệ điều hành, danh sách trường có thể khác nhau. Ví dụ **minh họa**, không phải đầu ra chuẩn cho mọi máy:

```text
Client:
 Context:    default

Server:
 Containers: 2
  Running: 1
  Paused: 0
  Stopped: 1
 Images: 8
 Server Version: <engine-version>
 Storage Driver: overlay2
 Cgroup Driver: systemd
 Cgroup Version: 2
 Runtimes: io.containerd.runc.v2 runc
 Default Runtime: runc
 Operating System: Ubuntu ...
 OSType: linux
 Architecture: x86_64
 CPUs: 4
 Total Memory: ...
 Docker Root Dir: /var/lib/docker
```

Một số cài đặt hiện đại dùng **containerd image store**, có cách hiển thị storage/snapshotter khác ví dụ `overlay2` ở trên. Không nên xem tên storage driver hoặc đường dẫn dữ liệu minh họa là điều kiện bắt buộc.

### Cách đọc các nhóm thông tin quan trọng

| Nhóm | Các trường có thể gặp | Ý nghĩa khi kiểm tra |
| --- | --- | --- |
| Kết nối | `Client / Context`, `Server` | CLI đã đọc được thông tin Engine nào |
| Phiên bản | `Server Version` | Phiên bản Engine thực tế; hữu ích khi so tài liệu và tính năng |
| Hệ điều hành | `Operating System`, `OSType`, `Architecture`, `Kernel Version` | Engine đang chạy Linux hay Windows, kiến trúc của **Server** là gì |
| Tồn kho | `Containers`, `Running`, `Paused`, `Stopped`, `Images` | Số lượng container và image hiện có; số này không đánh giá trực tiếp độ khỏe của Engine |
| Lưu trữ | `Storage Driver` hoặc thông tin snapshotter, `Docker Root Dir` | Cơ chế lưu dữ liệu Docker và nơi lưu dữ liệu trong môi trường Engine |
| Runtime | `Runtimes`, `Default Runtime` | Runtime được cấu hình và runtime mặc định |
| Tài nguyên | `CPUs`, `Total Memory`, `Cgroup Driver`, `Cgroup Version` | Tài nguyên Engine nhìn thấy và cách quản lý giới hạn trên Linux |
| Bảo mật / mạng | `Security Options`, `Registry Mirrors`, cấu hình proxy nếu có | Cơ chế bảo mật và các thành phần liên quan tới registry/network |

Đặc biệt với Docker Desktop, `Total Memory` và `CPUs` thường phản ánh phần tài nguyên được cấp cho **môi trường Linux của Docker Engine**, không nhất thiết là toàn bộ RAM/CPU của máy Windows/macOS.

Có thể in ra vài trường máy chủ để lưu checklist:

```bash
docker info --format 'Engine={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'
docker info --format 'Runtime={{.DefaultRuntime}}'
```

Chỉ cần thấy `docker info` hoàn thành thành công là biết CLI truy cập và đọc được thông tin Engine. Tuy nhiên, `docker info` **không thực hiện một lần khởi chạy container**; bước tiếp theo mới kiểm tra đường chạy thật.

> **Bảo mật thông tin:** Đầu ra `docker info` có thể chứa hostname, đường dẫn, cấu hình registry/proxy, registry mirrors, thông tin runtime và trạng thái môi trường. Khi gửi log vào issue hoặc trao đổi công khai, hãy rà soát và che dữ liệu nội bộ liên quan. Tránh công khai file cấu hình hoặc khóa truy cập Docker daemon.

## 5. Bước 3 — Chạy container kiểm thử hello-world

Lệnh kiểm thử cơ bản:

```bash
docker run --rm hello-world
```

`hello-world` là image kiểm thử nhỏ được Docker dùng trong tài liệu cài đặt. Nếu image chưa có tại local, Engine cần tải image thích hợp từ registry. Tùy mạng và cấu hình registry, lần chạy đầu có thể chậm hơn hoặc dừng ở bước tải.

Đường đi của yêu cầu:

```mermaid
sequenceDiagram
    participant U as Terminal / Docker CLI
    participant E as Docker Engine
    participant R as Registry
    participant C as containerd / runtime
    participant P as hello-world process
    U->>E: docker run --rm hello-world
    E->>E: Tìm image local
    opt Chưa có image phù hợp
        E->>R: Pull image và nội dung cần thiết
        R-->>E: Trả image/layers
    end
    E->>C: Tạo và bắt đầu container
    C->>P: Chạy tiến trình hello-world
    P-->>U: In thông điệp xác nhận
    P-->>C: Thoát thành công
    C-->>E: Thông báo kết thúc
    E->>E: Xóa container do có --rm
```

Nếu thành công, terminal thường nhận thông điệp bắt đầu bằng:

```text
Hello from Docker!
This message shows that your installation appears to be working correctly.
```

Thông điệp xác nhận **đúng đường chạy container cơ bản**: CLI gửi được lệnh, daemon nhận yêu cầu, image khả dụng, runtime tạo/chạy được tiến trình và stdout quay về terminal. Không cần ép container này chạy lâu: chương trình kiểm thử in thông điệp rồi **thoát ngay theo thiết kế**.

Ở lệnh trên, `--rm` tự xóa **đối tượng container** sau khi hoàn tất. Nó không có nghĩa Docker phải xóa image `hello-world` vừa tải. Vì container đã thoát và bị xóa, `docker ps` có thể không hiển thị gì liên quan: đó là điều bình thường.

### Quan sát vòng đời và mã thoát

Muốn xem lại container đã chạy, thử cách **không dùng** `--rm`:

```bash
docker run --name docker-check-hello hello-world
docker ps -a --filter name=docker-check-hello
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}}' docker-check-hello
docker logs docker-check-hello
docker rm docker-check-hello
```

Kết quả kỳ vọng sau lần chạy thành công:

- `docker ps -a` cho thấy container đã thoát, thường với trạng thái `Exited (0)`.
- `docker inspect` báo `status=exited exit=0`: tiến trình chính đã kết thúc thành công.
- `docker logs` in lại thông điệp của `hello-world`.
- `docker rm` xóa container kiểm thử. Nếu dùng lại tên mà chưa xóa, Docker có thể báo **name conflict**.

**Exit code 0** cho biết chương trình trong container kết thúc thành công. Nếu `docker run` thất bại **trước khi** tiến trình được khởi động (ví dụ không tải được image), bạn có thể không có container hợp lệ để xem `docker logs` hay `State.ExitCode`.

## 6. Chẩn đoán lỗi theo ba phép kiểm tra

### 6.1. Cây quyết định khi kiểm tra thất bại

```mermaid
flowchart TD
    A["docker --version"] --> B{"Có phiên bản CLI?"}
    B -->|Không| C["Kiểm tra cài Docker CLI và PATH"]
    B -->|Có| D["docker version"]
    D --> E{"Có phần Server?"}
    E -->|Không| F["Kiểm tra context, daemon, socket, quyền, SSH/TLS"]
    E -->|Có| G["docker info"]
    G --> H{"Truy xuất thông tin Server thành công?"}
    H -->|Không| F
    H -->|Có| I["docker run --rm hello-world"]
    I --> J{"In Hello from Docker!?"}
    J -->|Có| K["Cơ bản: PASS"]
    J -->|Không| L["Phân biệt pull image, quyền/cgroups/mount và lỗi runtime"]
```

| Triệu chứng | Điểm kiểm tra trước | Hướng xử lý có căn cứ |
| --- | --- | --- |
| `docker: command not found` / `docker is not recognized` | CLI cài đặt và `PATH` | Kiểm tra gói Docker CLI/Docker Desktop, mở terminal mới sau cài đặt |
| `Cannot connect to the Docker daemon` | Engine, context, endpoint | Kiểm tra Docker Desktop đã chạy hoặc dịch vụ Docker trên Linux; xác nhận `docker context ls` |
| `permission denied ... docker.sock` | Quyền truy cập Unix socket | Kiểm tra user, socket và mô hình quyền; chỉ dùng `sudo` để chẩn đoán khi phù hợp |
| Lỗi kết nối `npipe` trên Windows | Docker Desktop / Windows Engine endpoint | Kiểm tra Docker Desktop đã khởi động, Docker Engine sẵn sàng và context phù hợp |
| SSH/TLS handshake, certificate error | Endpoint của daemon từ xa | Kiểm tra context, DNS/SSH, CA/chứng chỉ TLS và thời gian hệ thống |
| `pull access denied`, lỗi auth/rate-limit | Registry/image | Kiểm tra tên image, quyền pull, chính sách Docker Hub, thông tin đăng nhập |
| Timeout, DNS, proxy, TLS khi pull image | Kết nối registry | Kiểm tra DNS, proxy, registry mirror, firewall, chứng chỉ tin cậy |
| `no matching manifest for ...` | Nền tảng của image và Engine | So sánh `docker info` trường `OSType`/`Architecture` với các platform của image |
| `OCI runtime create failed` / `failed to create task` | containerd, shim, OCI runtime, mount/cgroups | Đọc toàn bộ thông báo lỗi và log daemon; kiểm tra kernel, runtime và quyền |
| Thấy `Exited (0)` và không thấy trong `docker ps` | Vòng đời `hello-world` | Đây là hành vi bình thường: tiến trình hoàn thành và thoát |

Không kết luận nguyên nhân chỉ từ một cụm như `OCI runtime create failed`. Nó chỉ giúp khoanh vùng giai đoạn. Thông báo nguyên nhân chi tiết (ví dụ mount không tồn tại, thiếu quyền, thiếu controller cgroups) mới là bằng chứng để sửa.

### 6.2. Đoạn lệnh chẩn đoán tối thiểu

Dùng cho mọi hệ điều hành có Docker CLI:

```bash
docker --version
docker context ls
docker context show
docker version
docker info
docker run --rm hello-world
```

Nếu daemon chưa sẵn sàng trên Linux **cài Docker Engine dạng dịch vụ systemd**, có thể kiểm tra:

```bash
sudo systemctl status docker
sudo systemctl status containerd
```

Khi xác định dịch vụ Docker đã cài nhưng chưa chạy, trên máy bạn được phép quản trị có thể khởi động:

```bash
sudo systemctl start docker
docker version
```

Các lệnh `systemctl` trên không phù hợp với Docker Desktop, host không dùng systemd hoặc cách triển khai Docker rootless có dịch vụ thuộc user. Với Docker rootless, có thể cần `systemctl --user status docker` và socket riêng; hãy dùng hướng dẫn của kiểu cài đặt đó.

### 6.3. Một số tình huống cụ thể

**Tình huống A — Có CLI nhưng thiếu Server.** `docker --version` in phiên bản, còn `docker version` báo không kết nối được. Hãy xem `docker context ls` và trạng thái daemon/Desktop. Nếu context đang trỏ tới máy từ xa, khởi động Docker Desktop local sẽ không giải quyết được lỗi của endpoint remote.

**Tình huống B — Đổi context rồi “mất” image cũ.** Lần trước `docker images` thấy `hello-world`, sau khi dùng context khác thì không thấy. Mỗi Engine có image store riêng; đổi context nghĩa là có thể đang xem một daemon khác. Xác nhận bằng `docker context show` và `docker info`.

**Tình huống C — `docker info` thành công nhưng hello-world không pull được.** Đường CLI → Engine vẫn hoạt động; kiểm tra DNS, proxy, TLS, Docker Hub/registry và chính sách kết nối. Đừng vội gỡ/cài lại Docker.

**Tình huống D — hello-world chạy xong, `docker ps` trống.** Lệnh `docker ps` mặc định chỉ hiển thị container đang chạy. Sử dụng `docker ps -a` khi chạy không có `--rm`, hoặc thêm `docker logs` để xem kết quả trước khi dọn dẹp.

**Tình huống E — Linux báo `permission denied` ở Docker socket.** Trước tiên kiểm tra quyền sở hữu socket và user chạy lệnh. Docker group thường có quyền điều khiển daemon ở mức rất cao (gần tương đương quyền root trên host có daemon chạy root). Không sửa socket thành quyền ghi cho tất cả user bằng `chmod 666`. Nếu cơ quan có chính sách phân quyền, hãy dùng phương án được quản trị viên chấp thuận hoặc cấu hình rootless phù hợp.

## 7. Ghi nhận kết quả trong checklist môi trường

Một checklist ngắn đủ để người khác xem lại môi trường trước khi làm bài:

| Bước | Lệnh | Điều kiện đạt |
| --- | --- | --- |
| 1. CLI | `docker --version` | CLI in được phiên bản |
| 2. Client ↔ Server | `docker version` | Có thông tin Client và Server, không lỗi kết nối |
| 3. Chọn đúng Engine | `docker context show` | Context/endpoint phù hợp nơi dự kiến chạy container |
| 4. Engine info | `docker info` | Đọc được Server, biết OS/Arch, runtime và cấu hình chính |
| 5. Container thực tế | `docker run --rm hello-world` | In thông điệp `Hello from Docker!` và lệnh kết thúc thành công |

Nếu muốn ghi đầu ra rút gọn cho báo cáo kiểm tra:

```bash
docker context show
docker version --format 'CLI={{.Client.Version}} Engine={{.Server.Version}}'
docker info --format 'OS={{.OSType}} Arch={{.Architecture}} Runtime={{.DefaultRuntime}}'
docker run --rm hello-world
```

**Không chèn kết quả giả định vào báo cáo.** Các giá trị phiên bản, OS, architecture, runtime, context và trạng thái container phải lấy từ máy thực tế. Nếu kiểm tra trong CI, script nên dừng khi một bước thất bại và báo lại lệnh/exit code tương ứng; đừng xem mỗi việc có Docker CLI là đủ điều kiện triển khai.

### Những điều hello-world chưa chứng minh

Ngay cả khi ba lệnh đều thành công, các phần sau vẫn cần bài kiểm tra riêng theo mục tiêu triển khai:

- **Build:** `docker build`/BuildKit có thể gặp lỗi Dockerfile, cache, thiếu tài nguyên hoặc registry.
- **Compose:** `docker compose version` và một bài chạy nhiều service mới xác nhận plugin và cấu hình Compose.
- **Network:** thử `-p`, DNS nội bộ, kết nối giữa container và kết nối từ ngoài; `hello-world` không mở cổng.
- **Storage:** thử bind mount/volume với quyền đọc/ghi thích hợp; `hello-world` không kiểm tra tính bền vững dữ liệu.
- **Resource/security:** kiểm tra giới hạn CPU/RAM/PID, rootless, quyền user, filesystem chỉ đọc và chính sách tổ chức cho từng workload.

## 8. Câu hỏi tự đánh giá và bài tập

1. Vì sao `docker --version` chạy được nhưng `docker version` vẫn có thể thất bại? Bạn sẽ kiểm tra gì tiếp theo?
2. Trong `docker version`, thông tin **Client OS/Arch** và **Server OS/Arch** khác nhau có nhất thiết là lỗi không? Nêu một ví dụ.
3. `docker info` thành công nhưng `docker run hello-world` báo timeout khi pull. Nên kiểm tra daemon hay đường tới registry trước? Giải thích.
4. Sau khi chạy `hello-world`, `docker ps` không liệt kê container. Làm sao chứng minh container đã chạy và thoát thành công?
5. Vì sao không nên đặt quyền Docker socket thành `chmod 666` chỉ để khắc phục lỗi permission denied?

**Bài tập thực hành:** Chạy các bước checklist trên môi trường học tập được cấp quyền. Ghi lại tên context, phiên bản Client/Server, `OSType`, `Architecture`, `DefaultRuntime`, kết quả chạy `hello-world` và mã thoát (nếu dùng cách quan sát ở mục 5). Giải thích mỗi thông tin cho biết điều gì về đường chạy Docker và giới hạn xác nhận của nó.

## Tài liệu tham khảo

- [Docker CLI — docker version](https://docs.docker.com/reference/cli/docker/version/): phần Client/Server, thương lượng phiên bản API, định dạng đầu ra.
- [Docker CLI — docker system info](https://docs.docker.com/reference/cli/docker/system/info/): nội dung và các lựa chọn của `docker info`.
- [Docker Engine — Quick install / Check the installation](https://docs.docker.com/get-docker/engine/): cách kiểm tra cài đặt bằng image `hello-world`.
- [Docker Engine — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): quyền Docker socket và thực hành dành cho Linux.
- [Docker Engine — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): kết nối an toàn bằng SSH hoặc TLS tới daemon.
- [Docker CLI — docker context](https://docs.docker.com/reference/cli/docker/context/): quản lý ngữ cảnh kết nối tới Engine.
