# Vai trò của Docker CLI, Docker Engine và Docker daemon

## 1. Mục tiêu và bối cảnh

Trong Docker, thao tác `docker run` trông như một lệnh duy nhất, nhưng thực tế có nhiều thành phần phối hợp: chương trình nhận lệnh, dịch vụ quản lý đối tượng Docker và các thành phần thực thi container. Hiểu ranh giới giữa chúng giúp giải thích vì sao một máy có thể cài lệnh `docker` nhưng không chạy được container, vì sao lệnh có thể điều khiển máy từ xa và nên kiểm tra đâu khi gặp lỗi.

Bài học thuộc phạm vi **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**: nền tảng kiến trúc Docker Engine trước khi đi sâu vào image, container, network, volume, Dockerfile, BuildKit, Compose, tối ưu tài nguyên và bảo mật vận hành.

Sau bài học, người học có thể:

- Phân biệt **Docker CLI (client)**, **Docker Engine (nền tảng)** và **Docker daemon (`dockerd`, tiến trình phía server)**.
- Giải thích một lệnh `docker run` hoặc `docker ps` đi từ terminal tới container như thế nào.
- Nhận diện vai trò của Docker Engine API, `containerd`, OCI runtime và Linux kernel ở mức kiến trúc.
- Kiểm tra client, server, Docker context; khoanh vùng lỗi kết nối và lựa chọn cấu hình kết nối an toàn.

## 2. Ba khái niệm dễ bị nhầm

| Thành phần | Bản chất | Trách nhiệm chính | Điều cần nhớ |
| --- | --- | --- | --- |
| **Docker CLI** | Chương trình dòng lệnh `docker` chạy tại nơi người dùng gõ lệnh | Nhận tham số, xác định Docker context, gửi yêu cầu tới Docker Engine API và trình bày kết quả | CLI là **client**; bản thân lệnh `docker` không phải tiến trình tạo container |
| **Docker Engine** | Nền tảng client–server để xây dựng và vận hành container | Cung cấp daemon, API và hệ sinh thái giao tiếp để quản lý image, container, network, volume | Theo cách mô tả sản phẩm, Engine bao gồm **daemon, API và CLI**; trong trao đổi vận hành, “Engine đang chạy” thường ám chỉ **dịch vụ Engine phía server** |
| **Docker daemon (`dockerd`)** | Tiến trình chạy nền phía server của Docker Engine | Phục vụ Engine API, quản lý trạng thái các đối tượng Docker, điều phối tác vụ liên quan tới image, container, mạng và lưu trữ | `dockerd` là **một thành phần của Engine**, không đồng nghĩa với toàn bộ Engine |

Một cách hình dung: CLI là bảng điều khiển, daemon là dịch vụ nhận và xử lý yêu cầu, còn Engine là hệ thống bao gồm các giao diện và thành phần đó. Ví dụ, `docker ps` chạy trên laptop có thể gửi yêu cầu đến `dockerd` của máy chủ ở trung tâm dữ liệu nếu người dùng chọn Docker context thích hợp.

> **Phân biệt tên gọi:** Docker CLI có thể được cài độc lập với nơi chạy daemon. Vì vậy, sơ đồ triển khai thường vẽ CLI ở bên ngoài máy chủ Engine, dù tài liệu mô tả cấu phần của sản phẩm Docker Engine có liệt kê CLI.

## 3. Kiến trúc client–server và luồng giao tiếp

```mermaid
flowchart TB
    U["Người dùng / CI pipeline"] --> CLI["Docker CLI: docker ..."]
    CLI -->|"Engine API qua Unix socket, named pipe, SSH hoặc TCP/TLS"| D
    subgraph Host["Máy chạy Docker Engine (Engine server)"]
        D["dockerd: Docker daemon"]
        D --> Obj["Quản lý image, network, volume, container metadata"]
        D --> CT["containerd"]
        CT --> OCI["OCI runtime, ví dụ runc"]
        OCI --> CP["Các tiến trình trong container"]
    end
    CP --> K["Linux kernel: namespaces, cgroups, filesystem, network"]
```

Sơ đồ là mô hình khái niệm của cách triển khai Docker Engine điển hình trên Linux; các phiên bản và cấu hình có thể khác về chi tiết nội bộ. `containerd` và OCI runtime thực hiện các nhiệm vụ vòng đời container ở tầng thấp, còn `dockerd` là đầu mối nhận yêu cầu từ client và quản lý tài nguyên Docker. Container sau cùng là **các tiến trình** chạy trên kernel, được cách ly và giới hạn tài nguyên bằng cơ chế hệ điều hành; chúng không tự mang theo một kernel riêng.

### 3.1 Docker CLI làm gì?

Khi chạy:

```bash
docker ps
```

CLI phân tích lệnh, xác định endpoint đang được chọn rồi gọi API của Engine để lấy danh sách container đang chạy. CLI hiển thị thông tin phản hồi thành bảng trong terminal. Nếu CLI được cài đúng nhưng không kết nối tới server, lệnh vẫn không thể liệt kê container.

Một số lệnh và vai trò của chúng:

| Lệnh | Ý nghĩa tại phía client/server |
| --- | --- |
| `docker --version` | In phiên bản **CLI**; không chứng minh daemon đang chạy |
| `docker version` | In phần **Client** và, nếu kết nối thành công, cả **Server** |
| `docker info` | Yêu cầu daemon cung cấp thông tin Engine và môi trường đang phục vụ |
| `docker ps` | Gửi yêu cầu lấy danh sách container đang chạy tới daemon |
| `docker image ls` | Yêu cầu daemon liệt kê image trong kho lưu trữ của Engine đã chọn |
| `docker context ls` | Liệt kê các cấu hình endpoint mà CLI có thể sử dụng |

Docker CLI còn hỗ trợ plugin như `docker compose` và `docker buildx`. Chúng mở rộng chức năng phía client; không nên xem mỗi plugin là một Docker daemon riêng. Compose chuyển mô tả nhiều dịch vụ thành các thao tác với Engine API. Buildx điều phối các builder dùng BuildKit; vị trí chạy builder phụ thuộc driver và cấu hình.

### 3.2 Docker Engine API làm gì?

**Engine API** là hợp đồng giao tiếp giữa client và server. CLI không cần trực tiếp sửa thư mục image hay khởi động các tiến trình container. Nó gửi yêu cầu qua API; daemon xử lý và phản hồi trạng thái hoặc lỗi.

Trên máy Linux dùng daemon cục bộ, endpoint thường là Unix socket `/var/run/docker.sock`. Trên Windows có thể dùng named pipe; Docker Desktop còn cung cấp context đưa lệnh tới Engine trong môi trường Linux do Desktop quản lý. Với daemon từ xa, CLI có thể kết nối qua SSH hoặc TCP có TLS, tùy cách cấu hình.

**Không nhầm endpoint với lệnh:** câu lệnh `docker ps` có thể giống hệt nhau trên hai máy, nhưng nếu Docker context khác nhau thì kết quả lấy từ **hai daemon khác nhau**. Image hoặc container của daemon A không tự xuất hiện trên daemon B.

### 3.3 Docker daemon làm gì?

`dockerd` là tiến trình nhận yêu cầu từ Docker Engine API, duy trì thông tin quản lý và điều phối các công việc như:

- Quản lý vòng đời container: tạo, khởi động, dừng, xóa và truy vấn trạng thái.
- Quản lý image: lấy từ registry, gắn thẻ, liệt kê và xóa khi phù hợp.
- Thiết lập tài nguyên runtime như network, volume, mount và chính sách giới hạn tài nguyên.
- Phối hợp với `containerd`, runtime OCI và các thành phần khác để chạy tiến trình container.
- Trả thông tin kết quả, lỗi và sự kiện vận hành cho client.

Một daemon có thể phục vụ nhiều client. Ngược lại, một CLI có thể chuyển giữa nhiều daemon thông qua context; tại một thời điểm, mỗi lệnh hướng tới endpoint được chọn hoặc được chỉ định rõ.

### 3.4 containerd, OCI runtime và kernel nằm ở đâu?

`dockerd` không tự mình trực tiếp thực hiện mọi thao tác ở mức kernel. Trong hệ thống phổ biến:

1. **`dockerd`** tiếp nhận yêu cầu và điều phối nghiệp vụ Docker.
2. **`containerd`** quản lý các tác vụ vòng đời container ở tầng thấp và giao tiếp với runtime.
3. **OCI runtime** như `runc` tạo môi trường thực thi container theo đặc tả OCI.
4. **Linux kernel** cung cấp namespaces để cách ly góc nhìn tài nguyên, cgroups để quản lý/giới hạn tài nguyên cùng các cơ chế mạng, mount và bảo mật.

Các tầng này giải thích vì sao cần phân biệt “CLI gọi API”, “daemon quản lý” và “container thực sự chạy”. Không cần gọi trực tiếp `containerd` hoặc `runc` để vận hành ứng dụng Docker thông thường.

## 4. Điều gì xảy ra khi chạy `docker run`?

Giả sử đã chọn đúng Engine và chạy:

```bash
docker run --rm hello-world
```

Luồng xử lý ở mức tổng quát:

1. **CLI đọc tham số:** tên image là `hello-world`; tùy chọn `--rm` yêu cầu tự xóa container sau khi nó kết thúc.
2. **CLI gửi yêu cầu qua Engine API:** daemon đích nhận yêu cầu tạo và chạy container. Một thao tác CLI có thể tương ứng nhiều yêu cầu API.
3. **Daemon chuẩn bị image:** nếu image cần thiết chưa có ở Engine đích, Docker tìm và tải từ registry theo cấu hình. Bước này có thể thất bại vì mạng, quyền truy cập hoặc tên image.
4. **Daemon chuẩn bị môi trường chạy:** xử lý filesystem, metadata và cấu hình container; phối hợp với `containerd` và OCI runtime để tạo tiến trình được cách ly trên kernel.
5. **Ứng dụng bên trong container chạy:** chương trình của image `hello-world` in thông điệp rồi thoát. CLI chuyển kết quả hiển thị về terminal.
6. **Dọn dẹp:** vì đã dùng `--rm`, Docker tự xóa đối tượng container sau khi tiến trình kết thúc; image đã tải vẫn có thể được giữ lại để tái sử dụng.

**Image khác container:** image là gói nội dung và cấu hình dùng làm cơ sở tạo container; container là một thực thể chạy (hoặc đã dừng) sinh ra từ image. CLI chỉ yêu cầu thao tác; Engine đích giữ các image và đối tượng container của nó.

Tương tự, `docker build` xử lý quá trình dựng image từ Dockerfile, thường thông qua BuildKit; `docker run` tạo và chạy container từ image. Đây là hai luồng liên quan nhưng không cùng một thao tác. Trong môi trường có builder bên ngoài daemon, việc build có thể thực hiện ở vị trí khác nơi image cuối cùng được sử dụng.

## 5. Thực hành xác định đúng từng thành phần

**Điều kiện:** có Docker CLI và quyền kết nối đến một Docker Engine đang hoạt động. Lệnh ví dụ có thể chạy từ terminal Linux/macOS hoặc PowerShell, trừ phần có ghi rõ chỉ dành cho Linux.

### Bước 1 — Kiểm tra CLI và endpoint được chọn

```bash
docker --version
docker context ls
docker context show
```

- `docker --version` trả về phiên bản client ngay cả khi Engine không hoạt động.
- `docker context ls` cho biết các endpoint đã cấu hình; dấu `*` đánh dấu context hiện được chọn.
- `docker context show` in tên context đang dùng. Context `default` không mặc định đồng nghĩa daemon ở một máy Linux vật lý; Docker Desktop và biến môi trường cấu hình có thể ảnh hưởng endpoint thực tế của lệnh.

### Bước 2 — Xác minh có kết nối được daemon

```bash
docker version
docker info
```

Trong `docker version`, kiểm tra hai phần **Client** và **Server**. Nếu có thông tin Client nhưng phần Server báo lỗi kết nối, CLI đã chạy được nhưng chưa liên lạc thành công với daemon. `docker info` chỉ lấy được thông tin server khi daemon đích có phản hồi.

Lệnh `docker context inspect` có thể dùng để xem cấu hình endpoint của context, nhưng cần cẩn thận trước khi chia sẻ đầu ra vì nó chứa thông tin kết nối.

### Bước 3 — Tạo và quan sát một container

Ví dụ sau chạy Nginx ở nền, ánh xạ cổng **127.0.0.1:8080 trên máy chạy Engine/host được cấu hình** sang cổng 80 trong container:

```bash
docker run -d --name architecture-demo -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker logs architecture-demo
docker inspect architecture-demo
```

Giải thích:

- `-d` để container chạy nền; lệnh `run` trả về ID container nếu tạo thành công.
- `--name` đặt tên dễ truy vấn; `docker ps` hiển thị container đang chạy trên Engine đích.
- `-p` công bố cổng theo giao diện loopback đã chỉ định. Nếu dùng **Engine từ xa**, cổng thuộc về **máy chạy Engine**, không phải laptop đang chạy CLI; truy cập `localhost:8080` trên laptop có thể không tới được dịch vụ đó.
- `docker logs` đọc log ứng dụng qua Engine; `docker inspect` trả về metadata, network, mount và trạng thái container.

Nếu daemon chạy cục bộ và môi trường có đường truy cập cổng phù hợp, mở `http://localhost:8080` sẽ thấy trang mặc định của Nginx. Ví dụ có thể thất bại khi không tải được image hoặc cổng 8080 đã được dùng.

Dọn dẹp đúng đối tượng đã tạo:

```bash
docker rm -f architecture-demo
```

Lệnh này yêu cầu daemon dừng và xóa container thử nghiệm; nó không xóa image `nginx:alpine` hay thay đổi cấu hình daemon.

### Bước 4 — Nhận diện dịch vụ daemon trên Linux

Trên Linux cài Docker Engine như một dịch vụ systemd, có thể kiểm tra:

```bash
systemctl status docker
```

Lệnh trên xem trạng thái dịch vụ quản lý `dockerd` của máy Linux hiện tại. Nó **không** kiểm tra daemon từ xa được CLI chọn. Trên Docker Desktop cho macOS/Windows, Engine chạy trong môi trường do Docker Desktop quản lý nên không thể áp dụng nguyên xi cách kiểm tra `systemctl` của Linux host.

## 6. Kết nối từ xa, Docker context và ranh giới tin cậy

CLI có thể gửi lệnh đến daemon cục bộ hoặc từ xa. Docker context lưu một tập cấu hình endpoint để người dùng chuyển qua lại.

```bash
docker context ls
docker context use default
docker context show
```

`docker context use default` thay đổi context mặc định đang chọn của CLI. Trong hệ thống thực tế, không nên chạy lệnh thay đổi hoặc xóa tài nguyên nếu chưa xác minh đang kết nối đúng Engine. Ngoài context, tùy chọn như `--context` hoặc biến môi trường Docker cũng có thể ảnh hưởng endpoint đích; kiểm tra cấu hình thực tế khi kết quả bất ngờ.

Ví dụ cú pháp tạo context truy cập daemon qua SSH, khi đã có SSH và quyền truy cập hợp lệ:

```bash
docker context create staging --docker "host=ssh://deploy@staging.example.com"
docker --context staging ps
```

Ở đây `staging.example.com` chỉ là tên minh họa, không phải máy chủ thật. Lệnh `docker --context staging ps` hướng tới daemon ở đầu xa; nó không khởi động daemon mới trên laptop. SSH cần xác thực phù hợp và đầu xa phải cho phép truy cập Docker Engine.

**Bảo mật liên quan trực tiếp đến kiến trúc:**

- Quyền truy cập Docker Engine API có thể dẫn tới quyền quản lý container, mount và tài nguyên nhạy cảm trên host. Trên cấu hình Linux daemon rootful thông thường, quyền truy cập `/var/run/docker.sock` hoặc nhóm `docker` có mức rủi ro tương đương đặc quyền rất cao trên máy.
- Không mở socket Docker ra mạng công khai hoặc dùng kết nối TCP không mã hóa/không xác thực. Nếu cần truy cập từ xa, ưu tiên SSH hoặc TLS với kiểm soát danh tính và phân quyền phù hợp.
- Không sửa socket thành `chmod 666` để xử lý lỗi quyền. Hãy dùng cơ chế cấp quyền được quản trị phê duyệt hoặc cân nhắc **rootless Docker** khi đáp ứng yêu cầu; rootless có các giới hạn riêng về mạng, tài nguyên và tính năng.
- Docker Desktop chạy Linux containers trong môi trường Linux do Desktop quản lý. Quyền trên máy cài CLI, quyền trong container và quyền trên host chạy daemon là ba ngữ cảnh cần phân biệt.

## 7. Chẩn đoán lỗi theo đúng tầng kiến trúc

| Hiện tượng | Tầng cần kiểm tra | Cách khoanh vùng |
| --- | --- | --- |
| `docker: command not found` hoặc không nhận dạng được lệnh | **CLI** | Kiểm tra cài đặt CLI và biến môi trường `PATH`; chưa thể kết luận daemon có lỗi |
| `docker --version` chạy được nhưng `docker ps` báo không kết nối daemon | **Endpoint/API/daemon** | Chạy `docker context ls`, `docker version`; xem daemon đích có hoạt động không, context/endpoint có đúng không |
| `permission denied` khi kết nối `/var/run/docker.sock` | **Quyền vào Engine API** | Kiểm tra quyền truy cập socket theo chính sách host; tránh mở quyền socket bừa bãi |
| CLI thấy container hoặc image “biến mất” sau khi đổi context | **Context/Engine đích** | Chạy `docker context show`, `docker info`; đối chiếu đang kết nối daemon nào |
| Lỗi `pull access denied`, lỗi DNS hay registry khi `docker run` | **Image/registry/network** | Xác minh tên image, quyền registry và đường mạng của daemon/builder liên quan |
| Container tạo được nhưng thoát ngay | **Ứng dụng bên trong container** | Chạy `docker ps -a`, `docker logs <container>`, `docker inspect <container>`; daemon có thể vẫn hoàn toàn khỏe |
| Không truy cập được cổng đã publish khi dùng Engine từ xa | **Networking và vị trí host** | Xác định port được bind ở host của daemon, routing/firewall và endpoint thực tế; không mặc định `localhost` của CLI là host đó |

Một chuỗi chẩn đoán ngắn thường có hiệu quả:

```bash
docker --version
docker context show
docker version
docker info
docker ps -a
```

Diễn giải lần lượt: **CLI có tồn tại không?** → **đang trỏ tới đâu?** → **server trả lời không?** → **server đang ở trạng thái nào?** → **container có đang chạy hoặc đã dừng?**. Đừng bắt đầu bằng việc xóa image/volume hay khởi động lại toàn bộ dịch vụ khi chưa xác định lỗi nằm ở client, API, daemon hay ứng dụng.

## 8. Liên hệ với các chủ đề Docker tiếp theo

| Chủ đề | Vai trò của CLI, Engine và daemon |
| --- | --- |
| **Dockerfile, BuildKit** | CLI/`buildx` yêu cầu builder tạo image; BuildKit xử lý đồ thị bản dựng và cache. Builder có thể chạy theo những driver/vị trí khác nhau, không phải mọi bước build đều nằm trong tiến trình `dockerd`. |
| **Image và registry** | Engine quản lý image trong môi trường của daemon đích; khi cần, nó tương tác với registry để tải hoặc đẩy image. |
| **Container và giới hạn tài nguyên** | Daemon nhận cấu hình qua API; runtime và kernel áp dụng cơ chế thực thi/cách ly/giới hạn tương ứng. |
| **Network và volume** | CLI gửi yêu cầu khai báo/gắn tài nguyên; daemon quản lý tài nguyên ở phía host chạy Engine. |
| **Docker Compose** | `docker compose` là plugin phía client, đọc cấu hình nhiều dịch vụ và điều phối lệnh qua Engine API. |
| **Bảo mật chuỗi cung ứng** | Bảo mật image, quá trình build và registry cần đi kèm bảo vệ Engine API và quyền truy cập daemon; chỉ có image an toàn là chưa đủ. |

## 9. Tự kiểm tra

1. Máy A có `docker --version` nhưng `docker ps` báo lỗi kết nối. Điều này chứng minh gì? **Chỉ chứng minh CLI hiện diện; chưa chứng minh daemon đích hoạt động hoặc có thể truy cập.**
2. Chạy `docker --context staging ps` trên laptop thì container được liệt kê thuộc máy nào? **Thuộc Engine mà context `staging` trỏ tới, không mặc nhiên thuộc laptop.**
3. Docker CLI có phải thành phần trực tiếp dùng namespaces và cgroups để tạo tiến trình container không? **Không.** CLI gọi Engine API; daemon và các runtime điều phối, kernel thực thi cơ chế cách ly và quản lý tài nguyên.
4. Vì sao `docker ps` thành công nhưng ứng dụng trong container vẫn không hoạt động? **Vì daemon hoạt động không đồng nghĩa tiến trình ứng dụng khỏe.** Kiểm tra trạng thái, log, healthcheck (nếu cấu hình), network và cổng của container.
5. Vì sao không nên cấp quyền truy cập `docker.sock` tùy tiện? **Vì người có quyền gọi API có thể điều khiển những tài nguyên Docker mang quyền rất cao trên host**, đặc biệt ở cấu hình daemon rootful.

**Ghi nhớ:** Docker CLI là điểm nhập lệnh của client; Docker Engine là nền tảng client–server; `dockerd` là dịch vụ phía server nhận Engine API và quản lý đối tượng Docker. Mọi phân tích vận hành nên bắt đầu bằng việc xác định **CLI nào đang gọi Engine nào**, sau đó mới kiểm tra container, image, network hoặc volume của Engine đó.
