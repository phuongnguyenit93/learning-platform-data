# Luồng yêu cầu từ Docker CLI qua Docker Engine API đến container

Khi chạy lệnh `docker run`, người dùng đang yêu cầu một hệ thống gồm nhiều thành phần phối hợp để biến cấu hình image thành một tiến trình được cô lập trên máy chủ. Docker CLI tiếp nhận lệnh, Docker Engine API chuyển yêu cầu đến Docker daemon, daemon điều phối containerd và runtime tương thích OCI, sau đó runtime nhờ Linux kernel tạo môi trường thực thi.

Hiểu luồng này giúp người học DevOps containerization fundamentals xác định đúng thành phần chịu trách nhiệm khi một container không khởi động, image không tải được, cổng không truy cập được hoặc tài nguyên bị giới hạn. Nó cũng làm rõ ranh giới giữa Docker Engine API và các chuẩn OCI trong hệ sinh thái container.

## 1. Bức tranh tổng thể

Trong một cài đặt Docker Engine điển hình trên Linux, luồng xử lý có thể khái quát như sau:

1. **Docker CLI** phân tích lệnh và lựa chọn Docker context để xác định Engine đích.
2. **Docker Engine API** cung cấp giao diện HTTP để CLI gửi yêu cầu đến daemon.
3. **Docker daemon (`dockerd`)** xác thực và kiểm tra yêu cầu, quản lý đối tượng Docker rồi điều phối các thành phần bên dưới.
4. **containerd** quản lý vòng đời container ở mức thấp hơn, nội dung image, snapshot hệ thống tệp và task.
5. **OCI runtime**, thường là `runc` thông qua `containerd-shim-runc-v2`, thiết lập môi trường chạy theo cấu hình OCI.
6. **Linux kernel** tạo tiến trình và áp dụng cơ chế cô lập, giới hạn tài nguyên cũng như kiểm soát quyền.

```mermaid
flowchart TD
    A[Người dùng chạy lệnh docker] --> B[Docker CLI]
    B --> C[Docker Engine API<br/>HTTP qua Unix socket, named pipe hoặc TCP TLS]
    C --> D[dockerd]
    D --> E[containerd]
    E --> F[containerd-shim]
    F --> G[OCI runtime: runc]
    G --> H[Linux kernel]
    H --> I[Tiến trình trong container]
    D --> J[Quản lý image, network, volume và cấu hình Engine]
    E --> K[Content store, snapshotter và task]
```

Đây là mô hình kiến trúc phổ biến của Docker Engine hiện đại. Tên tiến trình, cách phân chia một số trách nhiệm và runtime được sử dụng có thể thay đổi theo phiên bản, nền tảng, cấu hình hoặc runtime được cài đặt. Trên Windows, macOS hoặc khi dùng Docker Desktop, daemon thường chạy trong một môi trường máy ảo hoặc Linux backend; CLI vẫn gửi yêu cầu đến Engine thông qua endpoint mà context đã cấu hình.

## 2. Vai trò của từng thành phần

### 2.1. Docker CLI: giao diện dòng lệnh của người vận hành

Docker CLI là chương trình người dùng tương tác trong terminal, thường được gọi bằng lệnh `docker`. CLI nhận tham số, kiểm tra cú pháp ở phía client, đọc cấu hình và chuyển thao tác thành yêu cầu API. CLI không tự tạo namespace, mount filesystem hay khởi chạy tiến trình container.

Ví dụ:

```bash
docker run --name web -d -p 8080:80 nginx:alpine
```

CLI phân tích các lựa chọn:

- `--name web`: đặt tên container là `web`.
- `-d`: chạy ở chế độ detached, trả quyền điều khiển terminal về cho người dùng.
- `-p 8080:80`: yêu cầu công bố cổng TCP 80 của container qua cổng 8080 trên host.
- `nginx:alpine`: image và tag cần dùng để tạo container.

Sau khi phân tích lệnh, CLI chọn endpoint của Docker Engine. Endpoint này được quyết định bởi Docker context và cấu hình client, chẳng hạn biến môi trường `DOCKER_HOST`. Vì vậy, lệnh được nhập trên máy cá nhân có thể điều khiển một daemon ở máy chủ từ xa.

### 2.2. Docker Engine API: hợp đồng giao tiếp giữa client và Engine

Docker Engine API là giao diện HTTP dạng REST để client yêu cầu Engine thực hiện các thao tác như liệt kê image, tạo container, khởi động, dừng, đọc log hoặc quản lý network và volume. Docker CLI là một client của API này; các công cụ khác cũng có thể gọi API nếu tuân thủ giao thức và quyền truy cập.

API thường được truy cập qua một trong các kiểu endpoint sau:

| Endpoint | Cách hoạt động | Trường hợp thường gặp |
|---|---|---|
| Unix domain socket, thường là `/var/run/docker.sock` | Trao đổi HTTP qua socket cục bộ | Docker Engine trên Linux |
| Named pipe, thường là `npipe:////./pipe/docker_engine` | Trao đổi qua pipe của Windows | Docker Engine trên Windows |
| TCP có TLS | Gửi HTTP qua kết nối mạng được mã hóa và xác thực | Điều khiển Engine từ xa |
| SSH context | CLI dùng SSH để kết nối máy từ xa và chuyển tiếp đến socket của daemon | Quản trị máy chủ mà không mở API TCP công khai |

Các đường dẫn API thường có phiên bản, ví dụ `/v1.47/containers/create`. Số phiên bản trong ví dụ chỉ minh họa; client và daemon có thể thương lượng hoặc chọn phiên bản API tương thích tùy cấu hình. API version khác với phiên bản image và cũng khác phiên bản OCI runtime.

Khi gọi API, client nhận mã trạng thái HTTP cùng dữ liệu phản hồi. Một yêu cầu tạo container có thể trả về ID container; yêu cầu thất bại có thể trả về lỗi cho biết image không tồn tại, tham số không hợp lệ, daemon không sẵn sàng hoặc người gọi không đủ quyền.

### 2.3. Docker daemon (`dockerd`): điều phối Docker Engine

`dockerd` là tiến trình nền nhận yêu cầu từ Docker Engine API. Nó kiểm tra dữ liệu, quản lý trạng thái và điều phối các chức năng cấp Engine, bao gồm:

- Quản lý metadata và vòng đời các đối tượng Docker như container, image, network và volume.
- Xử lý thao tác build, pull, push và các yêu cầu liên quan đến image.
- Phối hợp cấu hình mạng, ánh xạ cổng và volume khi tạo container.
- Gọi các thành phần bên dưới để chuẩn bị filesystem và khởi chạy tiến trình.
- Trả kết quả, trạng thái và sự kiện về cho client.

Daemon thường hoạt động liên tục để tiếp nhận yêu cầu. Nếu daemon dừng hoặc CLI không kết nối được đến endpoint, lệnh quản trị có thể thất bại ngay cả khi tiến trình của một số container đang chạy vẫn còn tồn tại. Khả năng tiếp tục hoạt động và cách phục hồi phụ thuộc vào cấu hình Engine, containerd và hệ điều hành.

### 2.4. containerd: quản lý vòng đời container ở lớp runtime

Docker Engine hiện đại thường giao nhiều thao tác vòng đời mức thấp cho `containerd`. containerd quản lý nội dung image, tải và giải nén các lớp filesystem, làm việc với snapshotter, tạo task và phối hợp với runtime để chạy tiến trình.

Một số khái niệm quan trọng:

- **Content store** lưu các nội dung image theo digest, chẳng hạn manifest, config và layer blob.
- **Snapshotter** chuẩn bị filesystem root cho container bằng cách kết hợp các lớp image và snapshot có thể ghi. Cách triển khai cụ thể tùy snapshotter và storage backend.
- **Task** đại diện cho tiến trình container đang được quản lý ở lớp containerd.
- **Runtime handler** xác định runtime được dùng để tạo và chạy container.

containerd không thay thế toàn bộ chức năng của Docker Engine. Docker vẫn cung cấp giao diện và các khái niệm cấp cao như lệnh CLI, cấu hình network, publish port, volume và API dành cho người vận hành.

### 2.5. containerd-shim và OCI runtime

Với runtime `runc` phổ biến, containerd thường làm việc thông qua shim như `containerd-shim-runc-v2`. Shim hỗ trợ quản lý tiến trình container, luồng standard input/output, trạng thái thoát và liên lạc giữa containerd với tiến trình đang chạy. Nó giúp vòng đời của tiến trình container không phụ thuộc hoàn toàn vào thời gian sống của một tiến trình `runc` ngắn hạn.

`runc` là một OCI runtime. Nó nhận một runtime bundle gồm cấu hình `config.json` và filesystem root, rồi yêu cầu kernel thiết lập môi trường thực thi theo cấu hình đó. Các thao tác có thể bao gồm tạo namespace, thiết lập mount, cấu hình user và capability, áp dụng giới hạn cgroup, cấu hình seccomp hoặc cơ chế bảo mật được chỉ định, rồi khởi chạy tiến trình.

`runc` thường tham gia ở giai đoạn tạo và bắt đầu container; sau khi tiến trình chính đã được khởi chạy, shim tiếp tục theo dõi và quản lý trạng thái của nó. Vì vậy, không nên hiểu `runc` là một daemon thường trực đứng giữa mọi lệnh của người dùng và container.

### 2.6. Linux kernel: nơi thực thi cô lập và giới hạn

Container không phải là một máy ảo có kernel riêng. Tiến trình container sử dụng kernel của host, còn kernel cung cấp các cơ chế để phân tách và kiểm soát tiến trình:

| Cơ chế | Vai trò trong container |
|---|---|
| Namespaces | Tạo góc nhìn cô lập về PID, network, mount, IPC, UTS, user và các tài nguyên namespace khác được hỗ trợ |
| cgroups | Theo dõi và giới hạn tài nguyên như CPU, bộ nhớ, I/O và số tiến trình |
| Capabilities | Chia nhỏ quyền đặc biệt vốn thuộc về root thành các nhóm quyền riêng |
| Seccomp | Lọc các system call mà tiến trình được phép thực hiện |
| Linux Security Modules (ví dụ AppArmor hoặc SELinux) | Áp dụng chính sách kiểm soát truy cập bổ sung |

Các cơ chế này được áp dụng theo cấu hình container và khả năng của host. Một container chạy với quyền cao, dùng privileged mode hoặc được cấp nhiều capability có thể làm suy yếu đáng kể ranh giới cô lập.

## 3. Theo dấu một lệnh `docker run`

Xét lệnh:

```bash
docker run --name web -d -p 8080:80 nginx:alpine
```

Lệnh `docker run` là thao tác cấp cao. Về mặt vòng đời, nó kết hợp việc chuẩn bị image, tạo container và khởi động container. Có thể chia quá trình thành các giai đoạn sau.

### Giai đoạn 1: CLI chọn Engine và gửi yêu cầu

CLI đọc lệnh, cấu hình client và Docker context. Sau khi xác định endpoint, CLI kết nối tới daemon. Với cài đặt Linux cục bộ phổ biến, kết nối đi qua Unix socket; với Engine từ xa, kết nối có thể đi qua TCP/TLS hoặc SSH context.

Client có thể kiểm tra thông tin daemon và xử lý phiên bản API trước khi gọi endpoint cụ thể. Dữ liệu được gửi qua HTTP, kể cả khi lớp truyền tải bên dưới là Unix socket hoặc named pipe.

### Giai đoạn 2: Engine bảo đảm image sẵn sàng

Daemon kiểm tra image `nginx:alpine` đã có trong kho image cục bộ chưa. Nếu chưa có, Engine thực hiện luồng pull từ registry theo cấu hình và thông tin xác thực hiện có.

Ở mức khái niệm, luồng pull gồm các bước:

1. Xác định registry, repository và tag được yêu cầu.
2. Lấy manifest để biết config và danh sách layer cần thiết.
3. Tải các blob layer và dữ liệu cấu hình còn thiếu.
4. Kiểm tra nội dung dựa trên digest, lưu nội dung và chuẩn bị các lớp filesystem.
5. Đánh dấu image sẵn sàng để tạo container.

Trong Docker Engine hiện đại, containerd thường tham gia quản lý content store và giải nén image. Việc tải, xác thực và lưu trữ cụ thể phụ thuộc registry, credential helper, phiên bản Engine và cấu hình snapshotter. Nếu image đã tồn tại và hợp lệ trong cache cục bộ, daemon có thể bỏ qua bước tải.

### Giai đoạn 3: Engine tạo container

Sau khi image sẵn sàng, CLI yêu cầu tạo container. Ở mức API, thao tác này tương ứng với endpoint tạo container, thường có dạng:

```http
POST /v1.47/containers/create?name=web
```

Đường dẫn và phiên bản ở đây chỉ là ví dụ. Phần thân yêu cầu chứa cấu hình image, lệnh khởi chạy, biến môi trường, mount, giới hạn tài nguyên, cấu hình mạng và các tùy chọn host. Với lệnh mẫu, thông tin ánh xạ cổng `8080:80` được chuyển thành cấu hình publish port.

Daemon kiểm tra cấu hình, tạo metadata và phối hợp containerd chuẩn bị filesystem cho container. Filesystem nhìn từ container thường có các lớp image chỉ đọc kết hợp với một lớp ghi riêng của container. Engine cũng chuẩn bị các cấu hình mạng và mount cần thiết. Ở thời điểm này, container đã được tạo nhưng tiến trình chính chưa nhất thiết chạy.

### Giai đoạn 4: Engine yêu cầu khởi động container

CLI tiếp tục gửi yêu cầu start, thường có dạng:

```http
POST /v1.47/containers/{container-id}/start
```

Daemon phối hợp thiết lập phần cấu hình còn lại như network endpoint, địa chỉ IP, route, DNS, port publishing và các mount cần thiết. Cách triển khai phụ thuộc network driver và nền tảng. Trên Linux, một bridge network thường dùng cặp veth để nối network namespace của container với bridge trên host; quy tắc firewall hoặc NAT có thể được cấu hình để publish cổng.

Sau đó, daemon yêu cầu containerd tạo task. containerd chuẩn bị runtime bundle và làm việc với shim/runtime handler. Với `runc`, runtime đọc cấu hình OCI, yêu cầu kernel tạo các namespace, mount root filesystem, áp dụng cgroup và chính sách bảo mật, rồi khởi chạy tiến trình được chỉ định bởi image hoặc cấu hình container.

### Giai đoạn 5: Tiến trình chạy và trạng thái được trả về

Khi tiến trình chính khởi chạy thành công, container chuyển sang trạng thái running. Shim tiếp tục theo dõi tiến trình, chuyển tiếp luồng I/O và thông báo trạng thái cho containerd. Daemon cập nhật trạng thái đối tượng Docker và phản hồi cho CLI.

Với tùy chọn `-d`, CLI thường in container ID rồi trả terminal về cho người dùng. Nếu chạy ở chế độ foreground, CLI có thể gắn vào luồng output và input theo cấu hình. Log có thể được truy xuất qua `docker logs`, tùy logging driver.

Nếu tiến trình chính kết thúc, container chuyển sang trạng thái exited. Container vẫn có thể tồn tại dưới dạng đối tượng đã dừng cho đến khi được xóa. Lệnh `docker stop web` yêu cầu Engine dừng container theo cơ chế tín hiệu và thời gian chờ; `docker rm web` xóa đối tượng container sau khi nó đã dừng, theo các quy tắc của Engine.

## 4. Các lời gọi API tiêu biểu

Một lệnh CLI cấp cao có thể tạo ra nhiều lời gọi API. Bảng sau mô tả các thao tác thường gặp; tên endpoint có thể thay đổi theo phiên bản API và không phải mọi lệnh đều chỉ tạo đúng một request.

| Ý định của người dùng | Lệnh CLI ví dụ | Thao tác API thường gặp |
|---|---|---|
| Kiểm tra Engine | `docker version`, `docker info` | Lấy thông tin phiên bản hoặc thông tin hệ thống daemon |
| Liệt kê container | `docker ps -a` | Liệt kê container |
| Tải image | `docker pull nginx:alpine` | Tạo yêu cầu pull image |
| Tạo container | Phần tạo trong `docker run` | `POST /containers/create` |
| Khởi động container | Phần start trong `docker run`, `docker start` | `POST /containers/{id}/start` |
| Xem log | `docker logs web` | Lấy log của container |
| Dừng container | `docker stop web` | Gửi yêu cầu stop container |
| Xóa container | `docker rm web` | Xóa container đã dừng |

Để minh họa, hai request cốt lõi khi tạo và chạy container có thể được biểu diễn như sau:

```http
POST /v1.47/containers/create?name=web
Content-Type: application/json

{
  "Image": "nginx:alpine",
  "ExposedPorts": {
    "80/tcp": {}
  },
  "HostConfig": {
    "PortBindings": {
      "80/tcp": [
        { "HostPort": "8080" }
      ]
    }
  }
}
```

API trả về ID container. Client dùng ID đó cho request start:

```http
POST /v1.47/containers/{container-id}/start
```

Ví dụ này tập trung vào cấu trúc giao tiếp. Một request thực tế có thể cần thêm cấu hình mạng, mount, restart policy, biến môi trường, command, user, health check hoặc các trường khác tùy ứng dụng.

## 5. Sơ đồ tuần tự của yêu cầu

Sơ đồ dưới đây thể hiện thứ tự khái quát khi chạy container từ image đã có hoặc được pull thành công:

```mermaid
sequenceDiagram
    actor User as Người vận hành
    participant CLI as Docker CLI
    participant API as Docker Engine API
    participant D as dockerd
    participant C as containerd
    participant S as containerd-shim
    participant R as runc
    participant K as Linux kernel

    User->>CLI: docker run --name web -d -p 8080:80 nginx:alpine
    CLI->>API: Kết nối endpoint theo Docker context
    API->>D: Request kiểm tra/pull image nếu cần
    D->>C: Lấy nội dung và chuẩn bị snapshot image
    C-->>D: Image và filesystem sẵn sàng
    D-->>API: Kết quả chuẩn bị image
    API-->>CLI: Tiếp tục tạo container
    CLI->>API: POST /containers/create
    API->>D: Cấu hình container
    D->>C: Chuẩn bị rootfs và metadata task
    C-->>D: Tạo container thành công
    D-->>CLI: Trả container ID
    CLI->>API: POST /containers/{id}/start
    API->>D: Khởi động container
    D->>C: Tạo task với cấu hình OCI
    C->>S: Tạo shim và yêu cầu runtime
    S->>R: Tạo và bắt đầu container
    R->>K: Thiết lập namespace, mount, cgroup và tiến trình
    K-->>R: Tiến trình được khởi chạy
    R-->>S: Kết quả khởi chạy
    S-->>C: Theo dõi task
    C-->>D: Task đang chạy
    D-->>API: Trạng thái running
    API-->>CLI: Kết quả start
    CLI-->>User: In container ID ở chế độ detached
```

Trong thực tế, CLI có thể thực hiện thêm các request phụ như kiểm tra image, thương lượng phiên bản API hoặc lấy thông tin container. Việc pull image có thể diễn ra trước request create, và một số bước nội bộ được thực hiện bất đồng bộ. Sơ đồ tập trung vào quan hệ trách nhiệm thay vì mô tả mọi request mạng.

## 6. Docker Engine API và các chuẩn OCI liên quan như thế nào?

Docker Engine API và OCI giải quyết các lớp vấn đề khác nhau. Docker Engine API là giao diện quản trị do Docker cung cấp cho client. OCI định nghĩa các đặc tả mở để image và runtime có thể tương tác qua những hợp đồng chung.

| Đặc tả | Phạm vi | Vai trò trong luồng |
|---|---|---|
| Docker Engine API | Giao diện HTTP của Docker Engine | CLI yêu cầu daemon pull image, tạo, chạy, dừng và quan sát container |
| OCI Image Specification | Cấu trúc image, manifest, config và layer | Mô tả image để công cụ có thể phân phối và giải nén theo định dạng thống nhất |
| OCI Distribution Specification | Giao thức phân phối artifact qua registry | Quy định cách client trao đổi manifest và blob với registry |
| OCI Runtime Specification | Cấu hình runtime bundle và môi trường thực thi | Mô tả cách runtime tạo container, tiến trình, mount và các thuộc tính cô lập |

Khi pull image, hệ thống làm việc với registry và dữ liệu image theo các định dạng/giao thức tương ứng. Khi chạy container, Engine và containerd chuyển cấu hình cần thiết thành runtime bundle theo OCI Runtime Specification để runtime như `runc` thực thi.

Điều này giúp phân biệt ba khái niệm thường bị nhầm:

- **Image** là mẫu filesystem và metadata dùng để tạo container; image chưa phải là tiến trình đang chạy.
- **Container** là một môi trường thực thi được tạo từ image cùng cấu hình cụ thể, có filesystem, namespace, giới hạn tài nguyên và tiến trình riêng.
- **Runtime** là thành phần thiết lập và khởi chạy môi trường thực thi đó theo cấu hình; runtime không đồng nghĩa với toàn bộ Docker Engine.

OCI thúc đẩy khả năng tương tác giữa các công cụ và runtime. Tuy vậy, việc tuân thủ OCI không có nghĩa mọi công cụ đều có cùng CLI, API quản trị, cách cấu hình network hoặc trải nghiệm vận hành.

## 7. Kết nối mạng, lưu trữ và tài nguyên nằm ở đâu trong luồng?

Khi container được tạo và khởi động, nhiều cấu hình đi theo các nhánh phối hợp khác nhau. Chúng cùng góp phần tạo nên container hoạt động hoàn chỉnh.

**Mạng:** Docker Engine xử lý cấu hình network và port publishing thông qua network driver. Trên Linux, bridge network phổ biến có thể dùng network namespace, cặp veth, bridge và quy tắc NAT/firewall. Khi dùng host network, overlay network hoặc driver khác, đường đi sẽ khác. Việc `-p 8080:80` hoạt động hay không phụ thuộc cấu hình publish port, firewall, địa chỉ bind và network driver.

**Lưu trữ:** Các layer image thường được dùng làm nền chỉ đọc. Container có lớp ghi riêng để lưu thay đổi phát sinh trong vòng đời của nó. Nếu dữ liệu cần tồn tại độc lập với container, người vận hành nên khai báo volume hoặc bind mount. Snapshotter chuẩn bị filesystem root; volume driver và cơ chế mount xử lý dữ liệu được gắn vào container.

**Tài nguyên:** Các giới hạn CPU, memory, PID và I/O được biểu diễn trong cấu hình container, được Engine chuyển xuống lớp runtime và áp dụng thông qua cgroups mà kernel hỗ trợ. Khai báo giới hạn không bảo đảm ứng dụng luôn dùng hết phần tài nguyên được cấp; nó đặt ra ngưỡng hoặc trọng số mà kernel thực thi theo loại controller và cấu hình host.

**Bảo mật:** Cấu hình user, capabilities, seccomp, AppArmor/SELinux, read-only root filesystem và quyền mount được chuyển thành thiết lập cho runtime. Mỗi tùy chọn có phạm vi riêng. Việc dùng image đáng tin cậy và giới hạn quyền container vẫn cần được thực hiện ngay cả khi runtime hỗ trợ các cơ chế cô lập của kernel.

## 8. Chẩn đoán sự cố theo từng lớp

Khi một lệnh Docker thất bại, hãy xác định request dừng ở lớp nào. Một số biểu hiện thường gặp:

| Biểu hiện | Lớp nên kiểm tra trước | Hướng kiểm tra |
|---|---|---|
| `Cannot connect to the Docker daemon` | Endpoint, context, daemon | Kiểm tra `docker context ls`, context đang dùng, trạng thái dịch vụ và endpoint socket/pipe |
| `permission denied` khi truy cập socket | Quyền truy cập API | Kiểm tra quyền socket và nhóm người dùng; quyền điều khiển daemon rootful thường tương đương quyền quản trị rất cao trên host |
| `manifest unknown` hoặc lỗi xác thực khi pull | Registry và image | Kiểm tra tên repository, tag, registry, credential và kết nối mạng |
| Container được tạo nhưng không chạy | Cấu hình container, containerd, runtime | Dùng `docker inspect`, `docker logs` và sự kiện Engine để xem trạng thái, exit code và thông báo lỗi |
| Container chạy nhưng không truy cập được cổng | Network, publish port, firewall và ứng dụng | Kiểm tra `docker port`, network inspect, địa chỉ bind và việc ứng dụng lắng nghe đúng cổng trong container |
| Container bị dừng do thiếu bộ nhớ | cgroup và ứng dụng | Kiểm tra giới hạn memory, trạng thái OOM, log hệ thống và mức sử dụng bộ nhớ của tiến trình |

Một quy trình kiểm tra cơ bản có thể bắt đầu bằng:

```bash
docker context ls
docker version
docker info
docker ps -a
docker inspect web
docker logs web
docker events
```

Các lệnh này giúp phân biệt lỗi kết nối client-daemon, lỗi image, lỗi cấu hình container và lỗi xảy ra sau khi tiến trình đã chạy. Khi cần kiểm tra sâu hơn, quản trị viên có thể xem log của daemon, containerd và thông tin kernel trên host, tùy quyền truy cập và nền tảng triển khai.

### Lưu ý bảo mật đối với Docker Engine API

Endpoint API là cổng quản trị host. Trên cài đặt Linux rootful, người có quyền ghi vào `/var/run/docker.sock` thường có thể yêu cầu daemon tạo container với quyền rất cao và truy cập filesystem của host. Vì vậy:

- Chỉ cấp quyền truy cập socket cho người dùng và tiến trình thực sự cần quản trị Engine.
- Không mở Docker API qua TCP không mã hóa và không xác thực, thường được cấu hình ở cổng 2375.
- Khi cần truy cập từ xa, dùng TLS với xác thực phù hợp hoặc SSH context và kiểm soát danh tính truy cập.
- Cân nhắc rootless mode khi phù hợp với yêu cầu vận hành; mode này thay đổi mô hình quyền và có một số giới hạn tính năng.
- Giới hạn capability, quyền mount, quyền truy cập thiết bị và đặc quyền của container theo nhu cầu ứng dụng.

## 9. Những điểm cần ghi nhớ

- Docker CLI là client; nó chuyển thao tác của người dùng thành các request gửi đến Docker Engine API.
- Docker Engine API là giao diện HTTP quản trị daemon; endpoint có thể là socket cục bộ, named pipe, TCP/TLS hoặc kết nối SSH.
- `dockerd` điều phối các đối tượng và chức năng cấp Engine, rồi phối hợp với containerd cho nhiều thao tác vòng đời mức thấp.
- containerd quản lý content, snapshot và task; shim theo dõi tiến trình container; runtime như `runc` thiết lập môi trường thực thi theo OCI Runtime Specification.
- Linux kernel cung cấp namespaces, cgroups và các cơ chế bảo mật để cô lập, giới hạn tiến trình container.
- `docker run` thường bao gồm chuẩn bị image, tạo container và khởi động container; tạo thành công chưa đồng nghĩa tiến trình đã chạy thành công.
- OCI Image, Distribution và Runtime Specification chuẩn hóa các phần khác nhau của hệ sinh thái; chúng không phải là tên gọi khác của Docker Engine API.

Khi có thể lần theo đường đi từ CLI đến API, daemon, containerd, runtime và kernel, người vận hành sẽ khoanh vùng sự cố chính xác hơn và hiểu rõ thành phần nào cần được kiểm tra hoặc cấu hình.
