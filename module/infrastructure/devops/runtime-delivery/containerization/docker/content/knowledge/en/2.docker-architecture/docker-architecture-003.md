# Vai trò của containerd và runtime trong chuỗi chạy container

Khi chạy `docker run`, Docker không trực tiếp biến image thành một tiến trình bằng một thao tác duy nhất. Docker Engine tiếp nhận yêu cầu, chuẩn bị cấu hình container rồi giao phần quản lý vòng đời và khởi chạy tiến trình cho các thành phần ở tầng thấp hơn, nổi bật là **containerd**, **containerd-shim** và **OCI runtime** như **runc**. Hiểu ranh giới trách nhiệm này giúp tìm đúng nguyên nhân khi container không tạo được, dừng bất ngờ, thiếu tài nguyên hoặc gặp lỗi cách ly.

> **Phạm vi:** Bài tập trung vào Linux container được điều phối bởi Docker Engine. Trên Docker Desktop chạy Linux container, các tiến trình quản lý và nhân Linux thường nằm trong máy ảo Linux của Docker Desktop. Windows container sử dụng cơ chế runtime và cách ly khác.

## 1. Các thành phần trong kiến trúc

### 1.1. Sơ đồ tổng quan

```mermaid
flowchart TD
    A["docker CLI / Docker Compose / ứng dụng gọi API"] --> B["Docker Engine API: dockerd"]
    B --> C["containerd: quản lý vòng đời container và task"]
    C --> D["containerd-shim: theo dõi task và I/O"]
    D --> E["runc: OCI runtime cấp thấp"]
    E --> F["Linux kernel: namespaces, cgroups, mount, bảo mật"]
    F --> G["Tiến trình ứng dụng trong container"]
    D -. "giữ kết nối, nhận trạng thái thoát" .-> G
    B -. "chuẩn bị mạng, volume, cấu hình Docker" .-> H["Docker networking / storage / logging"]
    C -. "khi dùng containerd image store" .-> I["Content store và snapshotter"]
```

Các mũi tên thể hiện **quan hệ trách nhiệm**, không khẳng định mọi thành phần luôn là một tiến trình hệ điều hành riêng biệt. Ví dụ, Docker Engine có chế độ thử nghiệm nhúng máy chủ containerd vào tiến trình `dockerd`; chức năng containerd và shim vẫn hiện diện. Trên cách triển khai phổ biến, `dockerd`, `containerd`, shim và ứng dụng là những tiến trình khác nhau.

| Thành phần | Trách nhiệm chính | Điều không nên nhầm lẫn |
| --- | --- | --- |
| `docker` CLI, Compose | Gửi yêu cầu tới Docker Engine API; Compose chuyển mô tả nhiều service thành các thao tác Docker | Không trực tiếp tạo Linux namespaces hay cgroups |
| `dockerd` (Docker daemon) | Cung cấp Engine API; quản lý đối tượng Docker, cấu hình container, mạng, volume và chính sách vận hành | Không phải OCI runtime cấp thấp |
| `containerd` | Cung cấp API quản lý container/task; phối hợp image/snapshot (tùy cấu hình), tạo và điều phối shim | Không phải chương trình ứng dụng chạy bên trong container |
| `containerd-shim` | Là cầu nối giữa containerd và runtime; duy trì I/O, theo dõi tiến trình, thu trạng thái thoát, xử lý các thao tác vòng đời | Không phải image hay Dockerfile; thường tiếp tục tồn tại sau khi `runc` kết thúc |
| `runc` (mặc định phổ biến) | Đọc cấu hình OCI runtime và thực hiện thao tác tạo, chạy, `exec` hoặc dừng tiến trình theo yêu cầu | Không phải daemon dài hạn giữ toàn bộ container hoạt động |
| Linux kernel | Thực thi tiến trình, kiểm soát tài nguyên và cách ly nhờ namespaces, cgroups, mount, capabilities, seccomp, LSM | Container dùng chung nhân Linux với môi trường Linux nơi nó chạy |

Một cách ghi nhớ theo nhiệm vụ: **Docker Engine quyết định chạy cái gì và cấu hình thế nào; containerd quản lý task; shim giữ liên lạc và quan sát task; runc thực hiện bước tạo/chạy tiến trình; Linux kernel thực thi và áp đặt cách ly.**

### 1.2. Phân biệt hai nghĩa của “runtime”

Từ **container runtime** được dùng ở hai mức:

- **Runtime cấp cao**: containerd cung cấp giao diện quản lý vòng đời, image và snapshot qua các dịch vụ của nó.
- **OCI runtime cấp thấp**: runc nhận một **OCI runtime bundle** (thường gồm root filesystem và `config.json`) rồi thiết lập môi trường để chạy tiến trình container.

Trong cấu hình runtime v2 thường gặp, plugin `io.containerd.runc.v2` khiến containerd khởi chạy binary shim có tên `containerd-shim-runc-v2`. Shim này mới gọi `runc`. Tên plugin của containerd, tên shim và tên binary OCI runtime liên quan nhau nhưng **không đồng nhất**.

## 2. Điều gì xảy ra khi chạy `docker run`?

Xét ví dụ:

```bash
docker run -d --name runtime-demo --memory=128m --pids-limit=64 \
  --read-only --tmpfs /tmp \
  busybox:1.36 sleep 3600
```

Lệnh yêu cầu chạy một tiến trình `sleep` ở chế độ nền, giới hạn bộ nhớ và số PID, đặt root filesystem ở chế độ chỉ đọc, đồng thời tạo một `tmpfs` có thể ghi tại `/tmp`. Luồng xử lý về mặt khái niệm như sau:

1. **Client gửi yêu cầu.** CLI gọi Docker Engine API. `dockerd` nhận image, lệnh khởi động, giới hạn tài nguyên, thiết lập bảo mật, tên container và các tham số khác.
2. **Xác định image và root filesystem.** Nếu image chưa sẵn có, Engine tải từ registry theo cấu hình. Các lớp image được chuẩn bị thành filesystem có lớp ghi riêng cho container; chi tiết bước này phụ thuộc image store và snapshotter/storage driver đang dùng.
3. **Chuẩn bị cấu hình Docker.** Engine kết hợp cấu hình image (`ENTRYPOINT`, `CMD`, biến môi trường, user, working directory) với các tùy chọn `docker run`; phối hợp thiết lập network, bind mount/volume và giới hạn tài nguyên.
4. **Giao việc cho containerd.** Engine yêu cầu containerd điều phối việc tạo/chạy container và **task** tương ứng. Trong thuật ngữ containerd, metadata của container và task đang thực thi là hai khái niệm khác nhau.
5. **Shim được khởi tạo.** Containerd sử dụng plugin runtime đã chọn để khởi động shim, ví dụ `containerd-shim-runc-v2`. Shim nhận lệnh vòng đời qua giao thức nội bộ và chuẩn bị gọi OCI runtime.
6. **OCI runtime thiết lập container.** Shim gọi runc với cấu hình OCI. runc phối hợp với kernel để tạo hoặc tham gia namespaces, thiết lập mount/root filesystem, cgroups, quyền hạn, bộ lọc syscall và tiến trình theo cấu hình được hỗ trợ.
7. **Tiến trình ứng dụng bắt đầu chạy.** Tiến trình `sleep` trở thành tiến trình chính của container. `runc` hoàn tất thao tác và có thể thoát; container không cần một tiến trình runc chạy liên tục.
8. **Shim và các lớp quản lý tiếp tục làm việc.** Shim theo dõi vòng đời tiến trình, giữ các kênh I/O cần thiết và báo sự kiện thoát cho containerd; Docker Engine cung cấp các thao tác `logs`, `exec`, `stop`, `inspect` ở API cấp cao.
9. **Khi container kết thúc**, mã thoát và sự kiện được chuyển lên các lớp quản lý. Việc xóa container, giải phóng snapshot/mount, mạng và tài nguyên đi theo chính sách và lệnh Docker, chẳng hạn `docker rm` hoặc `--rm`.

> `docker run` có thể hiểu như thao tác kết hợp **tạo** và **khởi động** một container. Tách thành `docker create` rồi `docker start` sẽ giúp thấy rõ container đã được khai báo nhưng chưa có tiến trình chạy.

### Ba điểm thường bị hiểu nhầm

**Image không phải container đang chạy.** Image chứa nội dung filesystem cùng metadata khởi động. Một image có thể tạo nhiều container độc lập với nhau; mỗi container có trạng thái, tiến trình, tài nguyên và lớp ghi riêng.

**runc không phải tiến trình PID 1 của ứng dụng.** runc thường chỉ thực hiện thao tác tạo, chạy hoặc thao tác bổ sung rồi thoát. PID 1 *bên trong PID namespace của container* là tiến trình do cấu hình image/lệnh chạy quy định. PID đó có thể khác PID mà host Linux nhìn thấy.

**Việc “tạo namespaces” chưa đủ tạo cách ly hoàn chỉnh.** Network namespace và Docker bridge/network driver, bind mount/volume, policy seccomp, AppArmor/SELinux, cgroup controller đều phải được cấu hình đúng. Kernel mới là nơi thực thi những giới hạn đó.

## 3. containerd, shim và OCI runtime phối hợp như thế nào?

### 3.1. containerd: quản lý container, task và sự kiện

containerd là một daemon/nhóm dịch vụ có API hướng tới quản lý vòng đời container. Một số khái niệm hữu ích:

| Khái niệm | Cách hiểu |
| --- | --- |
| **Container metadata** | Định danh và đặc tả cần thiết của đối tượng container; tồn tại không đồng nghĩa đang chạy |
| **Task** | Thực thể thực thi, chứa tiến trình chính và các tiến trình `exec` liên quan |
| **Content store** | Lưu nội dung theo digest, ví dụ blobs của image, khi được image store/snapshotter sử dụng |
| **Snapshotter** | Chuẩn bị các snapshot filesystem từ layers, hỗ trợ root filesystem của container |
| **Events** | Phát sự kiện như task bắt đầu, thoát; các lớp cấp trên có thể quan sát và cập nhật trạng thái |
| **Namespace của containerd** | Phân vùng logic để tách metadata, đối tượng, tác vụ giữa những client của containerd |

**Namespace của containerd không phải Linux namespace.** Ví dụ tên `moby` có thể xuất hiện trong containerd được Docker quản lý; đó là một vùng phân chia đối tượng của containerd. Trong khi đó **PID**, **mount**, **network**, **IPC**, **UTS**, **user** và **cgroup namespaces** là cơ chế cách ly do Linux kernel hỗ trợ.

Khi Docker Engine có **containerd image store**, containerd quản lý nội dung image và filesystem qua content store/snapshotter. Với Engine 29.0 trở lên ở *bản cài mới*, Docker dùng backend này theo mặc định; hệ thống nâng cấp từ bản cũ vẫn có thể dùng **classic image store** với graph driver như `overlay2` cho tới khi chủ động chuyển đổi. Vì vậy, không thể kết luận “Docker luôn dùng snapshotter của containerd để lưu image” chỉ từ việc thấy tiến trình containerd. Hai trách nhiệm **image storage** và **runtime lifecycle** cần được kiểm tra riêng.

### 3.2. Shim: giữ container hoạt động và có thể quan sát

Shim thường tồn tại trong lúc task chạy, dù lệnh `runc` đã kết thúc. Nó giúp:

- Giữ và chuyển tiếp I/O/terminal cần thiết của tiến trình.
- Theo dõi trạng thái task, thu mã thoát, xử lý việc dọn tiến trình con theo thiết kế runtime.
- Thực hiện các yêu cầu liên quan tới vòng đời, như chạy thêm process trong container, theo giao diện runtime v2.
- Giảm sự gắn chặt giữa vòng đời task và tiến trình quản lý containerd; tạo điều kiện cho containerd kết nối lại sau khi khởi động lại trong những kịch bản được hỗ trợ.

Số shim và cách tổ chức task có thể thay đổi theo plugin/runtime. Trong cấu hình Docker + runc phổ biến, ta thường quan sát shim phục vụ từng container.

**Không suy ra rằng container chắc chắn còn chạy nếu `dockerd` ngừng.** Khả năng tiếp tục chạy khi Docker daemon không khả dụng còn phụ thuộc chế độ vận hành, nhất là tùy chọn `live-restore`. Đặc tính shim giúp giải thích cơ chế, nhưng không thay thế cấu hình khả dụng cao của Docker Engine.

### 3.3. runc: chuyển OCI config thành tiến trình Linux

**OCI (Open Container Initiative)** chuẩn hóa nhiều giao diện độc lập, trong đó có:

- **OCI Image Specification**: hình thức mô tả image, manifests, cấu hình và các lớp nội dung.
- **OCI Runtime Specification**: cách mô tả môi trường và vòng đời chạy container, bao gồm cấu hình `config.json`.
- **OCI Distribution Specification**: giao thức trao đổi image với registry.

Trong OCI runtime bundle, `config.json` thường mô tả chương trình sẽ chạy, biến môi trường, user, thư mục gốc, mounts, namespaces và các hạn chế tài nguyên/đặc quyền. Ví dụ **rút gọn để minh họa cấu trúc, không phải bundle đầy đủ để chạy**:

```json
{
  "ociVersion": "1.2.0",
  "process": {
    "terminal": false,
    "args": ["/bin/sleep", "3600"],
    "cwd": "/",
    "env": ["PATH=/usr/bin:/bin"]
  },
  "root": {
    "path": "rootfs",
    "readonly": true
  },
  "linux": {
    "namespaces": [
      {"type": "pid"},
      {"type": "mount"},
      {"type": "network"}
    ]
  }
}
```

Docker Engine/containerd tạo ra cấu hình chạy thích hợp; người vận hành thông thường **không cần tự ghi OCI bundle**. runc nhận cấu hình và thực hiện các bước vòng đời tương ứng, chẳng hạn tạo và khởi động tiến trình. Khi gọi `docker exec`, các lớp quản lý dùng cơ chế runtime để tạo **một tiến trình bổ sung trong container hiện có**; thao tác đó không tạo một container mới.

### 3.4. Kernel thực thi điều gì?

| Cơ chế Linux | Ví dụ tác động thực tế |
| --- | --- |
| PID namespace | Tiến trình thấy cây PID riêng; PID 1 trong container có thể là PID khác trên host |
| Mount namespace và root filesystem | Container nhìn thấy hệ thống mount phù hợp với image cùng các bind mount/volume được cấp |
| Network namespace | Tách giao diện, địa chỉ, bảng định tuyến và socket; Docker cấu hình kết nối mạng tương ứng |
| Cgroups | Tính toán/giới hạn tài nguyên như memory, CPU, số tiến trình khi controller và cấu hình cho phép |
| Capabilities | Giảm đặc quyền của tiến trình so với đặc quyền root truyền thống |
| Seccomp, AppArmor/SELinux và các LSM | Lọc syscall và/hoặc áp chính sách bắt buộc tùy host và cấu hình |

Đây là lý do một container **không mặc nhiên tương đương máy ảo**: tiến trình container vẫn là tiến trình do cùng nhân Linux thực thi. VM có lớp ảo hóa với nhân riêng; các runtime như Kata Containers có thể dùng VM làm lớp cách ly, vì vậy không nên áp cùng một mô hình nhân chia sẻ cho mọi runtime thay thế.

## 4. Ai phụ trách việc gì trong vận hành?

| Tình huống | Thành phần chủ đạo | Dấu hiệu hoặc thao tác |
| --- | --- | --- |
| Build image từ Dockerfile | Docker Build/BuildKit | `docker build`; tạo image trước khi chạy |
| Khởi chạy nhiều service | Compose gọi Engine API; Engine/containerd/runtime chạy từng container | `docker compose up -d` |
| Tải, lưu và giải nén image | Image store của Engine, có thể là containerd store/snapshotter | `docker pull`, `docker info` |
| Tạo và chạy tiến trình container | Engine → containerd → shim → OCI runtime → kernel | `docker run`, `docker start` |
| Thêm tiến trình vào container | Engine/containerd/shim/runtime | `docker exec` |
| Kiểm soát bộ nhớ, CPU, PID | Tham số Docker chuyển xuống runtime; kernel cgroups thực thi | `docker stats`, `docker inspect` |
| Kết nối container với bridge network | Docker networking phối hợp với runtime/kernel network namespace | `docker network inspect` |
| Mount volume/bind mount | Docker Engine quản lý ánh xạ; runtime/kernel thiết lập mounts | `docker inspect` trường `Mounts` |
| Thu mã thoát tiến trình | Shim/containerd báo trạng thái lên Engine | `docker inspect` trường `State` |

Trách nhiệm về **network** và **volume** minh họa một điểm quan trọng: runc nhận cấu hình môi trường cần tạo, nhưng không có nghĩa runc tự quyết định DNS, địa chỉ IP, luật mạng Docker hay toàn bộ vòng đời Docker volume.

## 5. Thực hành quan sát chuỗi runtime

Các lệnh sau chạy trên máy có Docker Engine đang hoạt động và quyền sử dụng Docker CLI. Ví dụ dùng Linux container `busybox:1.36` và không cần công bố cổng mạng.

### Bước 1: Xem runtime mặc định và tạo container

```bash
docker info --format '{{.DefaultRuntime}}'
docker run -d --name runtime-demo --memory=128m --pids-limit=64 \
  --read-only --tmpfs /tmp \
  busybox:1.36 sleep 3600
docker ps --filter name=runtime-demo
```

Trên hệ Linux thông thường, runtime mặc định hay là `runc`. Nếu có runtime thay thế được cấu hình, kết quả có thể khác. Lệnh `docker run` trả về container ID; `docker ps` hiển thị container và trạng thái đang chạy.

### Bước 2: Đọc trạng thái và PID do Docker báo

```bash
docker inspect --format '{{.State.Status}}' runtime-demo
docker inspect --format '{{.State.Pid}}' runtime-demo
docker inspect --format '{{.State.OOMKilled}}' runtime-demo
docker top runtime-demo
docker stats --no-stream runtime-demo
```

- `State.Pid` là PID của tiến trình chính theo góc nhìn host Linux chạy Engine; trên Docker Desktop Linux container, đó là PID trong máy ảo Linux, không nhất thiết là PID của hệ điều hành máy tính cá nhân.
- `docker top` cho biết tiến trình thuộc container; `docker stats` hiển thị mức sử dụng tài nguyên.
- `State.OOMKilled` cho biết Docker ghi nhận container bị OOM kill hay không. Riêng mã thoát `137` chỉ cho biết tiến trình bị `SIGKILL` trong nhiều trường hợp, không đủ để kết luận nguyên nhân là thiếu bộ nhớ.

### Bước 3: Tạo tiến trình mới *trong cùng container*

```bash
docker exec runtime-demo sh -c 'echo "PID trong container: $$"; ps'
docker inspect --format '{{.State.Pid}}' runtime-demo
```

`docker exec` thêm process với môi trường cách ly của container hiện hữu. Nó không tạo thêm một đối tượng Docker container và không thay PID của tiến trình chính. Trên host Linux thực sự, có thể quan sát tiến trình quản lý bằng lệnh chỉ đọc sau:

```bash
ps -eo pid,ppid,comm,args | grep -E 'dockerd|containerd|shim|runc'
```

Thường sẽ thấy `dockerd`, `containerd` và các shim liên quan. Có thể **không** thấy `runc` vì tiến trình runc chạy rất ngắn. Với Docker Desktop, phải quan sát bên trong môi trường Linux của Engine mới thấy đúng chuỗi tiến trình; trên phiên bản Engine có containerd nhúng, tiến trình `containerd` riêng có thể không tồn tại.

### Bước 4: Dừng và dọn dẹp

```bash
docker stop runtime-demo
docker inspect --format '{{.State.Status}} (exit={{.State.ExitCode}})' runtime-demo
docker rm runtime-demo
```

Lệnh `docker stop` mặc định gửi tín hiệu dừng phù hợp cho tiến trình chính rồi chờ một khoảng trước khi buộc dừng nếu cần. Sau khi xóa container, image `busybox:1.36` vẫn có thể còn trong local image store.

## 6. Chẩn đoán lỗi theo đúng tầng

Thay vì xem mọi lỗi chạy container là “lỗi Docker”, hãy định vị lệnh đã đi được tới tầng nào:

| Triệu chứng | Tầng nên kiểm tra trước | Cách xác minh |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | CLI ↔ Engine API; daemon hoặc quyền socket | `docker info`, trạng thái dịch vụ Docker, Docker context |
| Lỗi xác thực registry, DNS, TLS khi tải image | Registry/network/image store | `docker pull <image>`, cấu hình registry/proxy, kết nối mạng |
| `failed to create task`, `OCI runtime create failed` | containerd/shim/OCI runtime cùng cấu hình mount, quyền và cgroups | Xem đầy đủ thông báo lỗi, `docker inspect`, log daemon/containerd tương ứng |
| Container tạo được nhưng thoát ngay | Tiến trình chính và cấu hình `ENTRYPOINT`/`CMD` | `docker ps -a`, `docker logs`, `docker inspect` trường `State` |
| Container bị kill hoặc không đạt tài nguyên mong muốn | Kernel cgroups, giới hạn Docker, tải host | `docker stats`, `docker inspect` trường `HostConfig` / `State.OOMKilled` |
| Ứng dụng chạy nhưng không truy cập được cổng | Docker networking, publish port, firewall, cấu hình ứng dụng | `docker port`, `docker network inspect`, kiểm tra địa chỉ ứng dụng đang listen |
| Không đọc/ghi được dữ liệu qua mount | Bind mount/volume, filesystem permissions, cấu hình read-only | `docker inspect` trường `Mounts`, quyền trên đường dẫn host/container |

Phân biệt hai thời điểm xử lý lỗi:

1. **Không tạo được task**: ứng dụng chưa chắc đã chạy nên `docker logs` có thể trống; kiểm tra lỗi trả về từ Engine, daemon, containerd/shim hoặc OCI runtime.
2. **Task đã chạy rồi thoát**: ưu tiên log ứng dụng, exit code, OOM, healthcheck và tín hiệu dừng. `docker inspect` và `docker logs` thường hữu ích hơn việc truy ngược vào runc.

Ví dụ: `OCI runtime create failed: ... permission denied` có thể bắt nguồn từ mount, executable, policy bảo mật hoặc đặc quyền của host. Cụm “OCI runtime” giúp định vị **giai đoạn** lỗi; phần nguyên nhân chi tiết phía sau mới quyết định cách sửa. Không nên tắt seccomp hoặc chạy `--privileged` theo phản xạ.

## 7. Ý nghĩa với hiệu năng, bảo mật và độ tin cậy

**Hiệu năng.** containerd và shim giảm công việc quản lý trực tiếp của Engine; snapshotter quyết định cách truy cập lớp image. Thời gian khởi động container còn phụ thuộc tải image, giải nén/snapshot, thiết lập mount và mạng, thời gian khởi động ứng dụng. Việc thay runtime không đảm bảo mọi container chạy nhanh hơn nếu điểm nghẽn nằm ở registry, filesystem hoặc ứng dụng.

**Tài nguyên.** Cờ `--memory`, `--cpus`, `--pids-limit` được Docker diễn giải và truyền xuống cơ chế hệ thống thích hợp; cgroups mới thực sự thực thi giới hạn. Quyền áp dụng và mức hỗ trợ phụ thuộc kernel, phiên bản cgroups và môi trường Docker đang chạy.

**Bảo mật.** OCI runtime giúp thiết lập không gian tên, filesystem và các cơ chế hạn chế quyền, nhưng không tự bảo đảm an toàn tuyệt đối. Các biện pháp nên phối hợp gồm image nguồn tin cậy và đã quét, chạy dưới user ít đặc quyền, loại bỏ capabilities không cần thiết, dùng filesystem chỉ đọc khi phù hợp, giới hạn CPU/memory/PID và hạn chế quyền truy cập Docker socket. Nếu ai có toàn quyền với Docker daemon ở chế độ root, họ thường có quyền rất lớn trên host.

**Khả dụng.** Shim tách tác vụ chạy khỏi một số tiến trình quản lý, nhưng độ tin cậy tổng thể còn phụ thuộc Docker daemon, cấu hình `live-restore`, chính sách restart, trạng thái storage/network và sự sống của tiến trình ứng dụng. Những yếu tố này cần được kiểm tra riêng khi vận hành production.

**Runtime khác runc.** Docker Engine hỗ trợ cấu hình runtime thay thế, ví dụ `crun` (một OCI runtime), hoặc các giải pháp như gVisor và Kata Containers thông qua cơ chế tích hợp phù hợp. Không phải runtime nào cũng tạo chính xác cùng một mô hình cách ly; việc thay runtime có thể đổi hiệu năng, mức tương thích kernel và ranh giới bảo mật. Kiểm tra `docker info` và tài liệu của runtime trước khi lựa chọn.

## 8. Câu hỏi tự kiểm tra

1. Vì sao container vẫn có thể chạy sau khi lời gọi `runc` kết thúc? Trong lúc đó shim làm gì?
2. Một image tồn tại nhưng container không thể tạo task. Bạn sẽ kiểm tra Docker Engine, containerd/shim hay log ứng dụng trước, và vì sao?
3. Điểm khác nhau giữa **namespace của containerd** và **PID/network namespace của Linux** là gì?
4. Hai Docker host đều dùng containerd để chạy task. Vì sao cách chúng lưu image và sử dụng snapshotter có thể khác nhau?
5. Một container trả về exit code `137`. Cần thêm bằng chứng gì trước khi khẳng định container đã bị OOM kill?

**Bài tập mở rộng:** Thử tách `docker run` thành `docker create` và `docker start`. So sánh đầu ra của `docker inspect --format '{{.State.Status}}'` ở từng thời điểm. Giải thích sự khác nhau giữa **container metadata** và **task đang chạy** dựa trên kết quả quan sát.

## Tài liệu tham khảo

- [Docker Docs — Alternative container runtimes](https://docs.docker.com/engine/daemon/alternative-runtimes/): runtime mặc định và cách tích hợp runtime thay thế.
- [Docker Docs — containerd image store](https://docs.docker.com/engine/storage/containerd/): phân biệt containerd image store với classic store, snapshotter và cách lưu image.
- [Docker Docs — Run containerd in the Docker daemon](https://docs.docker.com/engine/daemon/embedded-containerd/): chế độ thử nghiệm containerd nhúng.
- [containerd — Runtime v2](https://containerd.io/docs/main/runtime-v2/): ranh giới giữa containerd, shim và runtime engine.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) và [runc](https://github.com/opencontainers/runc): đặc tả runtime và triển khai OCI runtime phổ biến.
