# Kiểm tra container tối giản không có shell hoặc công cụ chẩn đoán

Nhiều image dùng trong production được xây dựng với `FROM scratch`, image *distroless* hoặc các base image tối giản. Chúng có thể chỉ chứa chương trình cần chạy và một số dữ liệu thiết yếu, **không có `/bin/sh`, `bash`, `ps`, `curl`, `netstat` hay package manager**. Vì vậy, lệnh quen thuộc `docker exec -it app sh` có thể thất bại dù ứng dụng vẫn chạy đúng.

Để kiểm tra những container như vậy, cần phân biệt hai việc: **quan sát từ bên ngoài thông qua Docker Engine** và **chạy công cụ bên trong filesystem/namespace của container**. `docker inspect`, `docker logs`, `docker top`, `docker stats` và `docker events` hoạt động thông qua Docker API; chúng không yêu cầu image ứng dụng phải có shell. Khi thật sự cần công cụ mạng hoặc tiến trình, có thể dùng một **container chẩn đoán riêng** với quyền và phạm vi chia sẻ được kiểm soát.

Bài thuộc chương **Kiểm tra và nhật ký** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Đây là kỹ năng quan trọng để vận hành Docker Engine, image và container, xác định lỗi mạng/volume, kiểm soát tài nguyên, bảo mật image và chuỗi cung ứng, đồng thời chẩn đoán sự cố trong Dockerfile, BuildKit và Compose.

## 1. Vì sao image tối giản không có shell?

Một image container không bắt buộc phải chứa một bản phân phối Linux hoàn chỉnh. Image chỉ cần có những tệp và metadata cần thiết để runtime khởi chạy tiến trình mục tiêu, cùng các phụ thuộc thực sự của ứng dụng.

| Kiểu image | Nội dung điển hình | Khả năng có shell/công cụ |
| --- | --- | --- |
| Base image đa dụng, ví dụ Ubuntu/Debian | Shell, thư viện hệ thống và một số tiện ích | Thường có shell; không bảo đảm mọi tiện ích chẩn đoán đều cài sẵn |
| Alpine | Môi trường tối giản với BusyBox và thư viện phù hợp | Thường có `/bin/sh`, nhưng nhiều công cụ nâng cao có thể vắng mặt |
| Distroless | Runtime và thư viện cần cho ứng dụng, giảm thành phần không cần thiết | Nhiều biến thể production không có shell hoặc package manager |
| `scratch` | Image nền rỗng; chỉ có những gì Dockerfile sao chép vào | Không có shell, lệnh hệ thống hay CA certificate nếu không được thêm |
| Image tùy biến đã loại bỏ tiện ích | Thành phần ứng dụng được chọn lọc | Phụ thuộc nội dung image, không thể đoán chỉ từ tên/tag |

Các mục tiêu phổ biến của image tối giản là giảm kích thước artifact, giảm thành phần có thể chứa lỗ hổng, giới hạn công cụ sẵn có và giúp quản lý dependency rõ ràng. Tuy nhiên:

- **Ít tệp không đồng nghĩa bảo mật tuyệt đối**: kernel, runtime, quyền container, mount, network và ứng dụng vẫn cần được kiểm soát.
- **Thiếu shell không ngăn ai đó kiểm soát Docker daemon**: người có quyền quản trị daemon có thể dùng các API hoặc cấu hình runtime mạnh khác.
- **Không có `sh` không có nghĩa không có tiến trình**: container chạy executable được khai báo qua `ENTRYPOINT` hoặc `CMD`.
- **Image có thể không phải “tĩnh”**: ứng dụng có thể phụ thuộc shared libraries, linker, CA, timezone hoặc tệp cấu hình, ngay cả khi không có shell. Một image thiếu dependency có thể khởi chạy thất bại.

Điểm cần học là **sự tối giản của image thay đổi phương pháp quan sát**, chứ không loại bỏ khả năng chẩn đoán.

## 2. Mô hình chẩn đoán: control plane và bên trong container

```mermaid
flowchart LR
    O["Người vận hành"] --> CLI["Docker CLI"]
    CLI --> API["Docker Engine API"]
    API --> I["inspect / ps / top / stats / events"]
    API --> LOG["Logging driver → docker logs"]
    API --> R["Container ứng dụng<br/>image tối giản, không shell"]
    O -->|khi cần và được phép| T["Container công cụ riêng"]
    T -->|"chia sẻ network namespace<br/>có chủ đích"| R
```

Phần lớn câu hỏi điều tra ban đầu có thể trả lời **mà không cần `exec`**.

| Cần biết | Công cụ ưu tiên | Yêu cầu shell trong image ứng dụng? |
| --- | --- | --- |
| Container có tồn tại, đang chạy hay đã dừng? | `docker ps -a`, `docker inspect` | Không |
| Lệnh khởi chạy, user, environment, restart policy? | `docker container inspect` | Không |
| Ứng dụng in gì lên stdout/stderr? | `docker logs` | Không |
| PID 1 đã thoát với mã gì, có OOM? | `docker inspect .State` | Không |
| CPU/RAM đang sử dụng? | `docker stats` | Không |
| Các tiến trình container nhìn từ host? | `docker top` | Không |
| Container kết nối network, publish port nào? | `docker inspect`, `docker port` | Không |
| Có những volume/bind mount nào? | `docker inspect .Mounts`, `docker volume inspect` | Không |
| Lịch sử sự kiện create/start/die/restart? | `docker events` (trong giới hạn lịch sử còn giữ) | Không |
| Gọi HTTP từ cùng network namespace? | Container công cụ với `--network container:<name>` | Không, nhưng phải có image công cụ riêng |
| Đọc một tệp ở filesystem container? | `docker cp` nếu đường dẫn tồn tại | Không |
| Xem thư viện, tiến trình hoặc socket bên trong namespace? | Công cụ chẩn đoán phù hợp, phiên debug được phép | Có thể cần quyền/namespace bổ sung |

Các lệnh trên cần **quyền truy cập Docker API**, có thể là quyền quản trị rất mạnh trên host dùng Docker Engine rootful. Không nên cấp quyền tới `docker.sock` cho ứng dụng thông thường chỉ vì cần đọc log hoặc chẩn đoán.

## 3. Thực hành: tạo container thực sự không có shell

Ví dụ này sử dụng **Go và multi-stage Dockerfile**. Stage build có compiler; stage runtime dùng `scratch` chỉ chứa executable Go đã build theo cách không phụ thuộc libc. Container sẽ phục vụ HTTP trên cổng 8080 và ghi startup log lên stdout/stderr.

Điều kiện: Docker Engine đã khởi động, có quyền dùng Docker CLI, kết nối registry để tải base image nếu chưa cache, và host còn trống cổng 18080. Trong Docker Desktop, chọn chế độ **Linux containers**.

### 3.1. Viết chương trình Go

Tạo thư mục `shellless-demo/` có hai tệp:

```text
shellless-demo/
├── Dockerfile
└── main.go
```

Nội dung `main.go`:

```go
package main

import (
    "log"
    "net/http"
)

func main() {
    mux := http.NewServeMux()

    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("ok\n"))
    })

    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        _, _ = w.Write([]byte("hello from scratch\n"))
    })

    log.Println("listening on :8080")
    log.Fatal(http.ListenAndServe(":8080", mux))
}
```

Ứng dụng không cần thực thi lệnh shell; nó tự mở HTTP server và ghi log qua package `log`. Đường dẫn `/healthz` cho phép kiểm chứng HTTP từ bên ngoài container.

### 3.2. Tạo Dockerfile nhiều stage

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY main.go .
RUN CGO_ENABLED=0 GOOS=linux go build \
    -trimpath -ldflags="-s -w" -o /out/server main.go

FROM scratch
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

Trong ví dụ:

- Stage `build` chứa Go toolchain và môi trường đủ để biên dịch.
- `CGO_ENABLED=0` giúp tạo Go binary không phụ thuộc C runtime trong trường hợp chương trình chỉ dùng các thư viện ở ví dụ.
- Stage cuối là `scratch`, nên **không kế thừa `/bin/sh`, `ps`, `curl` hoặc package manager** từ stage build.
- `USER 65532:65532` đặt UID/GID không phải root cho tiến trình. Không cần username xuất hiện trong `/etc/passwd` nếu chương trình không phụ thuộc việc tra tên user.
- `EXPOSE 8080` là metadata mô tả cổng; việc publish cổng từ host cần tham số `-p`.
- `ENTRYPOINT` dạng exec khởi chạy trực tiếp binary; không cần shell diễn giải command.

Đây là ứng dụng HTTP đơn giản. Với dịch vụ thật dùng HTTPS, DNS phức tạp, múi giờ hoặc thư viện native, cần đóng gói những tệp/chứng chỉ/thư viện tương ứng. Không suy ra rằng `scratch` phù hợp với mọi chương trình chỉ bằng cách đổi `FROM`.

### 3.3. Build và chạy

Trong thư mục chứa hai tệp:

```bash
docker build -t shellless-demo:1.0 .

docker run -d \
  --name shellless-demo \
  --restart=no \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  -p 127.0.0.1:18080:8080 \
  shellless-demo:1.0
```

`--read-only`, `--cap-drop=ALL` và `--security-opt=no-new-privileges` minh họa một số cấu hình giảm quyền cho ứng dụng không cần ghi tệp. Trong môi trường thực, phải xác minh nhu cầu ghi filesystem và quyền của chương trình. Các tùy chọn này không bảo đảm mọi hệ thống và ứng dụng đều chạy được.

Kiểm tra HTTP từ host:

```bash
curl -fsS http://127.0.0.1:18080/healthz
# Mong đợi: ok

curl -fsS http://127.0.0.1:18080/
# Mong đợi: hello from scratch
```

Với Docker daemon trên một **máy từ xa**, cổng publish là cổng của **daemon host**, không nhất thiết là cổng trên máy chạy Docker CLI. Hãy kiểm tra Docker context và địa chỉ đích trước khi thử `localhost`.

### 3.4. Thử exec shell và quan sát lỗi có chủ đích

```bash
docker exec -it shellless-demo sh
```

Với image `scratch` vừa build, Docker thường báo lỗi dạng:

```text
exec: "sh": executable file not found in $PATH
```

Hoặc nếu yêu cầu đường dẫn cụ thể:

```bash
docker exec shellless-demo /bin/sh
```

Kết quả có thể là lỗi “no such file or directory”. **Đây là lỗi của yêu cầu khởi chạy `sh` trong container**, không tự chứng minh HTTP server đã chết. Kiểm tra lại:

```bash
docker ps --filter "name=shellless-demo"
docker logs --tail 20 shellless-demo
curl -fsS http://127.0.0.1:18080/healthz
```

Nếu `docker exec` báo `container is not running` thì nguyên nhân lại khác: đối tượng đã dừng; cần xem `docker ps -a`, `.State.ExitCode` và log.

**Lưu ý khác:** lỗi “no such file or directory” khi khởi chạy executable *có thật* đôi khi liên quan dynamic loader/thư viện thiếu, sai kiến trúc hoặc interpreter được khai báo trong shebang. Không nên kết luận mọi thông báo như vậy đều chỉ do thiếu shell.

## 4. Kiểm tra trạng thái, tiến trình và tài nguyên không cần exec

### 4.1. Đọc cấu hình và trạng thái qua inspect

```bash
docker container inspect -f \
  'Name={{.Name}} Status={{.State.Status}} Running={{.State.Running}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' \
  shellless-demo

docker container inspect -f \
  'Image={{.Config.Image}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} User={{.Config.User}}' \
  shellless-demo

docker container inspect -f \
  'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} Privileged={{.HostConfig.Privileged}}' \
  shellless-demo
```

`.State.Status` phân biệt `running`, `exited` hoặc `restarting`. `.State.ExitCode` chỉ nên diễn giải như kết quả cuối sau khi tiến trình chính đã kết thúc; giá trị `0` khi container đang chạy **không chứng minh job đã thành công**. `.State.OOMKilled` hữu ích để điều tra thiếu RAM, nhưng phải đối chiếu metric, sự kiện và giới hạn tài nguyên.

Với ứng dụng trong ví dụ, `.Config.Entrypoint` cho thấy `/server`, `.Config.User` phản ánh UID/GID khai báo; đó là cấu hình runtime Docker ghi nhận, **không thay thế việc kiểm tra quyền thực thi của tiến trình khi cần**.

### 4.2. Xem tiến trình qua Docker Engine

```bash
docker top shellless-demo
```

`docker top` trả danh sách tiến trình container dựa trên thông tin do Docker daemon/host cung cấp. Nó **không thực thi `ps` ở bên trong image**, do đó không cần image có `/bin/ps`.

Có thể quan sát PID 1 tương ứng và các tiến trình phụ nếu tồn tại. Cột và cách biểu diễn UID/PID có thể khác theo hệ điều hành host và runtime. Với Docker Desktop, daemon và tiến trình Linux thường nằm trong VM; `docker top` vẫn hoạt động qua Docker API, nhưng PID theo host VM không đồng nhất với PID của máy Windows/macOS.

### 4.3. Xem tài nguyên mà không cần `top` trong container

```bash
docker stats --no-stream shellless-demo

docker container inspect -f \
  'MemoryLimit={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  shellless-demo
```

`docker stats --no-stream` lấy một mẫu sử dụng CPU, RAM, network và I/O. `inspect` lại mô tả **giới hạn được cấu hình**. Đừng nhầm mức sử dụng tài nguyên ở một thời điểm với mức giới hạn hoặc hiệu năng trung bình trong nhiều giờ. Thông tin cgroup thực tế và cách thống kê chịu ảnh hưởng phiên bản Docker/host.

### 4.4. Xem sự kiện vòng đời

```bash
docker events --since 10m --filter container=shellless-demo
```

Lệnh trên có thể hiển thị các sự kiện `create`, `start`, `die` hoặc `destroy` nếu vẫn còn trong phần lịch sử mà daemon cung cấp. Đây là **kênh quan sát sự kiện**, không phải hệ thống lưu audit đầy đủ lâu dài. Để liên hệ với một instance cụ thể sau khi deploy thay thế, nên ghi lại container ID thay vì chỉ dựa vào tên.

### 4.5. Xem log và tình trạng hoàn thành

```bash
docker logs --timestamps --tail 50 shellless-demo
docker logs --follow --tail 20 shellless-demo
```

Ứng dụng Go ghi dòng `listening on :8080` qua stderr. Docker logging driver sẽ thu dữ liệu đó nếu được cấu hình phù hợp. **Không cần `cat` hoặc `tail` bên trong image** để đọc luồng log.

Nếu container chạy nền dài hạn, `docker wait shellless-demo` sẽ **chờ nó dừng**, nên không phù hợp để kiểm tra readiness. Khi container đã dừng, `docker wait` có thể trả mã thoát của tiến trình chính; còn `curl /healthz` hoặc healthcheck do ứng dụng hỗ trợ mới giúp đánh giá khả năng phục vụ HTTP.

## 5. Chẩn đoán mạng mà không thêm công cụ vào image production

Một ứng dụng HTTP có thể ghi “listening” nhưng vẫn không truy cập được. Lỗi có thể nằm ở interface bind, cổng, DNS, routing, policy, firewall, hoặc dịch vụ chưa sẵn sàng. Có hai hướng kiểm tra độc lập:

1. **Từ host hoặc một client bên ngoài** để xác nhận đường đi tới địa chỉ/cổng đã publish.
2. **Từ một container công cụ dùng chung network namespace** để kiểm tra network theo góc nhìn gần ứng dụng hơn.

### 5.1. Kiểm tra network metadata và cổng publish

```bash
docker container inspect -f '{{json .NetworkSettings.Networks}}' shellless-demo
docker container inspect -f '{{json .NetworkSettings.Ports}}' shellless-demo
docker port shellless-demo
```

`.NetworkSettings.Ports` cho biết binding mà Docker Engine ghi nhận, còn `docker port` cung cấp cách xem nhanh. Dù cổng được publish, kết quả này **không chứng minh server đang lắng nghe hay firewall cho phép đường đi**.

Nếu `docker run -p 127.0.0.1:18080:8080` trên Linux, ứng dụng phải lắng nghe địa chỉ phù hợp trong container (ví dụ `:8080`); lắng nghe riêng `127.0.0.1:8080` **bên trong container** có thể khiến host port mapping không kết nối tới được trong cấu hình bridge thông thường.

### 5.2. Dùng container công cụ chia sẻ network namespace

Với container `shellless-demo` đang chạy, thực hiện:

```bash
docker run --rm \
  --network container:shellless-demo \
  busybox:1.36 \
  wget -qO- http://127.0.0.1:8080/healthz
```

Đây là lệnh minh họa chẩn đoán HTTP:

- Image `busybox:1.36` chứa công cụ `wget` của BusyBox; **image ứng dụng `shellless-demo:1.0` vẫn không thay đổi**.
- `--network container:shellless-demo` cho container công cụ dùng chung **network namespace** với container ứng dụng, nên hai bên nhìn cùng không gian địa chỉ loopback và các interface mạng trong namespace đó.
- URL `127.0.0.1:8080` ở đây trỏ đến server trong **network namespace được chia sẻ**, không phải host port `18080`.
- `--rm` xóa container công cụ sau khi lệnh hoàn thành, không xóa container ứng dụng.
- Chỉ **network namespace** được yêu cầu chia sẻ; helper **không tự nhận filesystem, PID namespace, environment hay process list** của ứng dụng.

Nếu lệnh này thành công nhưng truy cập từ máy khác qua cổng publish thất bại, hãy tập trung vào host binding, routing, firewall và đường đi từ client. Nếu helper cũng không kết nối được, điều tra server đang nghe cổng nào, có crash/restart không và log ứng dụng có gì.

**Giới hạn và quyền:** Chế độ `--network container:...` phụ thuộc platform và network mode; không phải mọi cấu hình Docker Desktop, rootless, policy hoặc container runtime đều cho phép. Image helper phải đến từ nguồn tin cậy và được kiểm soát phiên bản/digest theo chính sách tổ chức. Dùng chung namespace mạng có thể cho phép helper quan sát hoặc giao tiếp với các dịch vụ nội bộ mà container ứng dụng truy cập được, nên chỉ thực hiện trong phạm vi được phép.

### 5.3. Khi ứng dụng đang ở Docker Compose

Các service Compose thường tham gia một hay nhiều network của project. Có hai cách phổ biến để kiểm tra:

- Khởi chạy công cụ ở **cùng Docker network** và truy cập service qua tên DNS của Compose, ví dụ `http://api:8080/healthz`.
- Nếu cần kiểm tra loopback của **một container cụ thể**, sử dụng `--network container:<container-id>` khi runtime hỗ trợ.

Ví dụ với một mạng đã biết tên `myproject_default` và service `api`:

```bash
docker run --rm --network myproject_default \
  busybox:1.36 wget -qO- http://api:8080/healthz
```

`myproject_default` và `api` chỉ là tên minh họa; phải xác minh tên network/service thực tế qua `docker network ls`, `docker network inspect` và `docker compose ps`. Chế độ “cùng network Docker” **khác** với “cùng network namespace”: cùng network thường có interface/IP riêng và có thể dùng service DNS; cùng namespace thì chia sẻ cả loopback/interface.

## 6. Kiểm tra tệp, image và mount mà không cần `ls` hoặc `cat` trong container

### 6.1. Sao chép tệp từ container bằng `docker cp`

`docker cp` do Docker Engine thực hiện để sao chép tệp/thư mục từ filesystem container, **không phụ thuộc việc image có `cp`, `tar` hoặc shell**.

Ví dụ ứng dụng Go đã build có tệp `/server`:

```bash
docker cp shellless-demo:/server ./server-from-container
```

Đường dẫn `./server-from-container` ở máy chạy CLI là tệp kết quả. Nếu tệp không tồn tại trong container hoặc người gọi thiếu quyền truy cập Docker API/đích ghi cục bộ, lệnh có thể lỗi. `docker cp` hoạt động với container đang chạy và nhiều trường hợp container đã dừng nhưng **chưa bị xóa**.

Nên sử dụng thao tác này cho **đúng tệp không nhạy cảm** khi cần kiểm chứng artifact hoặc thu thập bằng chứng. Không tùy tiện copy cả `/etc`, biến môi trường, khóa riêng hay thư mục chứa dữ liệu người dùng ra máy cá nhân. Tệp lấy từ container có thể thay đổi trong quá trình ứng dụng ghi; muốn bản chụp nhất quán cần quy trình riêng.

Nếu tệp nằm trong **mounted volume**, Docker có thể hiển thị nội dung qua namespace filesystem của container; kiểm tra lại `.Mounts` để biết nguồn dữ liệu thật và tránh hiểu nhầm đó là dữ liệu thuộc image.

### 6.2. Kiểm tra các mount mà Docker ghi nhận

```bash
docker container inspect -f '{{json .Mounts}}' shellless-demo
docker container inspect -f '{{json .HostConfig.Mounts}}' shellless-demo
```

Trong bài thực hành, ứng dụng không khai báo volume/bind mount nên kết quả có thể rỗng. Với hệ thống thực, `.Mounts` có thể cho biết `Type`, `Source`, `Destination` và `RW` của từng mount. Đường dẫn nguồn trên Docker Desktop có thể thuộc VM hoặc lớp chia sẻ với host. Những dữ liệu bền vững phải được kiểm tra trong **volume hoặc hệ thống lưu trữ tương ứng**, không coi lớp ghi container là nơi lưu lâu dài.

Nếu cần quan sát nội dung **named volume** mà không có shell trong image ứng dụng, có thể chạy một helper được phép, mount volume dưới chế độ chỉ đọc:

```bash
docker run --rm \
  --mount type=volume,source=example-data,target=/mnt/data,readonly \
  busybox:1.36 ls -la /mnt/data
```

Đây là **ví dụ dùng named volume đã tồn tại** `example-data`. Docker có thể tạo volume khi tên chưa tồn tại tùy cách lệnh được dùng; do đó phải xác minh bằng `docker volume inspect example-data` trước nếu mục tiêu là kiểm tra volume sản xuất. Dùng `readonly` để hạn chế ghi, đồng thời vẫn kiểm soát ai được xem dữ liệu vì quyền đọc có thể làm lộ nội dung nhạy cảm.

### 6.3. Xem thay đổi filesystem và metadata image

```bash
docker diff shellless-demo

docker image inspect shellless-demo:1.0 \
  --format 'OS={{.Os}} Arch={{.Architecture}} Entrypoint={{json .Config.Entrypoint}} User={{.Config.User}}'

docker image history shellless-demo:1.0
```

- `docker diff` liệt kê các thay đổi của writable filesystem layer (thường biểu diễn `A`, `C`, `D`); **không liệt kê đầy đủ thay đổi dữ liệu bên trong mounted volume**.
- `docker image inspect` cho biết metadata image và một số thông tin platform, **không yêu cầu shell tồn tại trong image**.
- `docker image history` hỗ trợ nhận diện các bước tạo image nhưng không thay thế kiểm tra provenance, SBOM hoặc quét lỗ hổng của các lớp image.

Có thể dùng `docker export` để xuất filesystem của container khi thực sự cần kiểm tra offline, nhưng thao tác này có thể tạo tệp rất lớn, chứa dữ liệu nhạy cảm và **không bao gồm dữ liệu của mounted volume theo cách người mới thường mong đợi**. Với chẩn đoán thường ngày, ưu tiên `inspect`, `logs`, `cp` đúng đường dẫn và helper có giới hạn phạm vi.

## 7. Những lựa chọn debug nâng cao

### 7.1. `docker debug` khi môi trường hỗ trợ

Một số môi trường Docker có lệnh hoặc plugin **Docker Debug** giúp mở phiên chẩn đoán với bộ công cụ riêng để kiểm tra image/container tối giản. Cần kiểm tra **khả năng hỗ trợ, phiên bản và quyền sử dụng** tại nơi triển khai:

```bash
docker debug --help
```

Nếu công cụ được cài đặt và cho phép dùng, hãy đọc tài liệu tương ứng để biết nó gắn vào container/image bằng cơ chế gì và có thể truy cập những filesystem, network hoặc process nào. Không mặc định rằng mọi Docker Engine Linux thuần đều có sẵn `docker debug` hoặc rằng công cụ này luôn có cùng quyền và hành vi trên Docker Desktop/host khác nhau.

**Điểm cốt lõi:** một bộ công cụ debug bên ngoài có thể hỗ trợ kiểm tra image tối giản mà không yêu cầu cài shell vào image đã phát hành. Tuy nhiên, phiên debug có thể cần đặc quyền bổ sung; nên ghi nhận người thực hiện, phạm vi truy cập và bằng chứng điều tra.

### 7.2. Tạo debug image như một build target riêng

Với multi-stage Dockerfile ở mục 3, có thể bổ sung một **stage debug riêng** vào cuối Dockerfile (thay vì sửa production runtime stage):

```dockerfile
FROM alpine:3.21 AS debug
RUN apk add --no-cache curl
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

Sau khi thêm stage này, có thể build rõ target:

```bash
docker build --target debug -t shellless-demo:debug .
```

Stage `debug` chứa Alpine và công cụ bổ sung, trong khi stage production trước đó chỉ có binary. Trong pipeline thực, nên **chỉ định `--target` khi build** nếu Dockerfile có nhiều stage cuối, tránh vô tình phát hành image debug thay cho production. Nếu dùng `FROM scratch AS production` cho stage runtime chính, có thể build `--target production` để thể hiện mục đích rõ ràng.

Debug image có cấu trúc filesystem và tập dependency khác production, vì thế **không thể chứng minh mọi sự cố production sẽ xuất hiện y hệt**. Dùng nó để cô lập lỗi ứng dụng, kiểm tra giả thuyết, rồi kiểm tra lại trên artifact production. Không triển khai debug image lên production chỉ vì cần một lệnh shell, trừ khi có quy trình phê duyệt và tác động đã được đánh giá.

### 7.3. Kiểm tra namespace bằng công cụ host

Trên Linux, quản trị viên có thể dùng công cụ hệ thống như `nsenter`, `strace`, công cụ eBPF hoặc trình giám sát cgroup để xem namespace/tiến trình của container. Những phương pháp này có thể yêu cầu quyền host mạnh, phụ thuộc kernel, chính sách bảo mật và môi trường daemon.

**Không nên bắt đầu bằng cách bật `--privileged`, mount toàn bộ root filesystem hoặc Docker socket**. Hãy dùng quan sát Docker API và phép thử mạng ít quyền trước; chỉ nâng mức can thiệp nếu cần, dưới quyền quản trị phù hợp, có phạm vi và quy trình khôi phục rõ ràng.

Trong Kubernetes, cơ chế **ephemeral containers** qua `kubectl debug` là một lựa chọn thuộc nền tảng orchestration, với điều kiện RBAC/policy và runtime hỗ trợ. Đó là thao tác khác với Docker CLI trên một Docker Engine độc lập.

## 8. Chẩn đoán lỗi theo hiện tượng

| Hiện tượng | Nguyên nhân có thể | Thao tác ưu tiên |
| --- | --- | --- |
| `docker exec -it app sh` báo không tìm thấy executable | Image không chứa shell hoặc `PATH` không tìm thấy | Xem `docker inspect .Config.Entrypoint`, logs; không coi đây là bằng chứng container chết |
| `docker exec app /bin/sh` báo `no such file or directory` | Thiếu shell; đôi khi thiếu loader/interpreter hoặc sai kiến trúc | Kiểm tra nội dung image, executable cần chạy và platform |
| `docker exec` báo container không chạy | Tiến trình chính đã thoát hoặc container chưa start | `docker ps -a`, `.State`, `docker logs` |
| Container chạy nhưng log trống | Ứng dụng không in ra stdout/stderr, log bị buffer hoặc driver khác | `HostConfig.LogConfig`, cấu hình logger, trạng thái ứng dụng |
| Host publish port nhưng HTTP request timeout | Server chưa bind đúng interface/port, network/firewall hoặc lỗi bên ngoài | `docker port`, `NetworkSettings`, helper chia sẻ namespace, request từ host |
| Helper chia sẻ network vẫn không truy cập localhost | Server không nghe đúng cổng, crash/restart hoặc helper dùng sai namespace | `docker ps`, `logs`, inspect port và command |
| `docker top` thấy process, ứng dụng vẫn trả 500 | Tiến trình sống nhưng xử lý nghiệp vụ lỗi | Kiểm tra log theo request ID, health/readiness và dependency |
| Container dừng với `137` | Có thể bị SIGKILL do OOM, `docker kill` hoặc stop timeout | `State.OOMKilled`, events, cgroup/memory metrics và lịch sử thao tác |
| Đã đổi cấu hình Compose nhưng inspect vẫn giá trị cũ | Container chưa tái tạo, sai project/context hoặc override | `docker compose config`, `docker compose ps -q`, container ID |
| `docker cp` không tìm thấy file | Đường dẫn thực tế khác, mount che nội dung hoặc file chưa được tạo | `inspect .Mounts`, image history, đường dẫn trong Dockerfile |
| Không truy cập được dịch vụ qua DNS ở Compose | Helper không cùng network hoặc sai service name | Inspect network/service aliases; kiểm tra Docker network được chọn |
| Chạy helper nhưng không thấy process của app | Chỉ chia sẻ network namespace, không chia sẻ PID namespace | Dùng `docker top`; chỉ chia sẻ PID khi có nhu cầu và quyền rõ ràng |
| Image debug chạy, image `scratch` không chạy | Thiếu thư viện, CA, user database, tệp cấu hình hoặc đường dẫn trên runtime stage | Inspect exit/log và kiểm tra dependency của binary được copy |

### 8.1. Quy trình điều tra ít can thiệp trước

Thứ tự hợp lý khi một image tối giản có lỗi:

1. **Xác nhận đích:** `docker context show`, lấy container ID chính xác để tránh kiểm tra nhầm host hoặc instance.
2. **Quan sát lifecycle:** `docker ps -a`, `docker inspect .State`, `.RestartCount`, `.Config.Entrypoint`.
3. **Đọc log:** `docker logs --timestamps --tail 100`, kiểm tra driver nếu log trống.
4. **Kiểm tra tài nguyên:** `docker top`, `docker stats --no-stream`, giới hạn memory/PID/CPU và OOM.
5. **Kiểm tra mạng:** inspect network/port, thử URL từ host; chỉ dùng helper khi cần thu hẹp giả thuyết.
6. **Kiểm tra filesystem/mount:** inspect, `docker diff` và `docker cp` tệp cụ thể nếu phù hợp.
7. **Chẩn đoán sâu có kiểm soát:** debug target, công cụ chuyên dụng hoặc phương pháp host-level nếu bằng chứng hiện có chưa đủ.

Ở mỗi bước, ghi nhận **thời điểm, container ID, image ID/digest, context, lệnh truy vấn và kết quả quan trọng**. Khi image tag được cập nhật hoặc Compose tái tạo container, chỉ tên/tag không đủ để chứng minh bạn đang điều tra cùng một artifact và instance.

## 9. Thiết kế ứng dụng để dễ quan sát ngay cả khi không có shell

Một image production tối giản có thể dễ vận hành nếu **khả năng quan sát được thiết kế sẵn**:

- **In log có cấu trúc ra stdout/stderr**, có timestamp, severity, service version, request/trace ID và mã lỗi; tránh in secret hoặc dữ liệu cá nhân không cần thiết.
- **Cung cấp endpoint readiness/liveness hoặc health** mà hệ thống có thể kiểm tra từ bên ngoài. Với `scratch`, không dùng `HEALTHCHECK CMD-SHELL` giả định có shell. Nếu dùng Docker `HEALTHCHECK` trong image, command cần là executable có thật và được thiết kế để trả mã thoát thích hợp.
- **Xử lý SIGTERM và shutdown có kiểm soát**, để container có thể dừng và khởi động lại an toàn, ghi nhận kết quả.
- **Cấu hình port, user, working directory, volume và resource limits rõ ràng**; kiểm tra chúng bằng `docker inspect` sau deploy.
- **Giữ image và binary theo phiên bản/digest có thể truy vết**, chạy kiểm thử và quét thành phần chuỗi cung ứng ở pipeline build.
- **Phân biệt dữ liệu bền vững với writable layer**, lưu state quan trọng vào volume hoặc dịch vụ chuyên trách và có quy trình backup/restore.
- **Chuẩn bị quy trình debug ngoài tiến trình**: helper image đáng tin cậy, quyền tối thiểu, hướng dẫn network/namespace và thời hạn lưu bằng chứng.

Tính tối giản không bắt buộc hi sinh khả năng chẩn đoán. Mục tiêu là chuyển các thông tin cần vận hành ra những giao diện quan sát ổn định: Docker API, log, metric, tracing và health probes.

## 10. Tự kiểm tra kiến thức

1. **Container `scratch` không có `sh`, vậy `docker logs` có hoạt động không?** Có, nếu Docker Engine/logging driver thu được log từ stdout/stderr của tiến trình; lệnh `docker logs` không dùng `sh` bên trong image.
2. **`docker exec -it app sh` báo không tìm thấy shell. Container có chắc chắn bị lỗi?** Không. Cần kiểm tra `docker ps -a`, `.State` và probe ứng dụng.
3. **Tại sao `docker top app` vẫn trả danh sách tiến trình nếu không có `ps` trong image?** Docker daemon lấy thông tin tiến trình ở lớp host/runtime và trả qua API.
4. **`--network container:app` cho helper những gì?** Chia sẻ network namespace, bao gồm địa chỉ loopback/interface; không tự chia sẻ filesystem, environment hoặc PID namespace.
5. **Nếu helper gọi được `127.0.0.1:8080` nhưng host không gọi được port publish, nên kiểm tra lớp nào?** Binding của host, đường mạng, NAT/firewall và endpoint từ phía client.
6. **`docker cp` có đòi hỏi container cài lệnh `cp` không?** Không. Docker Engine thực hiện việc sao chép.
7. **Vì sao không nên đưa `curl`, shell và debug agent vào production image chỉ để điều tra một lần?** Điều đó thay đổi artifact và tập dependency đang triển khai, có thể làm tăng bề mặt tấn công; có các lựa chọn quan sát và helper riêng.
8. **Một image `scratch` chạy trên máy A nhưng fail trên máy B, cần kiểm tra gì?** Platform/architecture của image và host, entrypoint, quyền, phụ thuộc binary, mount, network, logs và trạng thái runtime.
9. **Image không có shell có bảo đảm container không thể bị thao tác không?** Không. Docker daemon/host và các quyền runtime vẫn quyết định phạm vi thao tác.
10. **Vì sao không thể dùng `docker wait` để kiểm tra readiness của web server chạy dài hạn?** Vì `docker wait` chờ container kết thúc; readiness cần probe hoặc phép thử chức năng.

### Dọn môi trường thực hành

Khi đã xác nhận `shellless-demo` là container do bài thực hành tạo:

```bash
docker rm -f shellless-demo
docker image rm shellless-demo:1.0
```

Nếu bạn đã tạo thêm image `shellless-demo:debug`, có thể xóa riêng sau khi kết thúc chẩn đoán. Đừng xóa image/container/volume có thể đang được service khác sử dụng; kiểm tra ID và phạm vi Docker context trước.

## Tài liệu tham khảo

- [Docker Docs – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): metadata container, cấu hình và trạng thái.
- [Docker Docs – docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): đọc log từ stdout/stderr.
- [Docker Docs – docker container top](https://docs.docker.com/reference/cli/docker/container/top/): xem tiến trình thông qua Docker Engine.
- [Docker Docs – docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): theo dõi CPU/RAM và tài nguyên.
- [Docker Docs – docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/): sao chép tệp không cần công cụ `cp` trong image.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): các lựa chọn namespace/network tại runtime.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách môi trường build và runtime.
- [Docker Docs – Docker Debug](https://docs.docker.com/reference/cli/docker/debug/): khả năng và yêu cầu khi dùng bộ công cụ debug được hỗ trợ.

**Mô hình ghi nhớ:** **Không có shell** chỉ là thuộc tính của filesystem image. Hãy **quan sát qua Docker Engine** trước (`inspect`, `logs`, `ps`, `top`, `stats`, `events`), sau đó dùng **container công cụ riêng** nếu cần kiểm tra mạng, hoặc thu tệp bằng `docker cp` khi phù hợp. Cách làm này giữ image production gọn, tạo bằng chứng điều tra có thể kiểm chứng và giảm việc can thiệp trực tiếp vào tiến trình đang phục vụ.
