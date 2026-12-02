# Quy trình khoanh vùng lỗi từ build đến pull, create và run

Khi một container không chạy được, thông báo lỗi có thể xuất hiện ở nhiều thời điểm: lúc build image, lúc pull image từ registry, lúc tạo container hoặc khi khởi chạy tiến trình bên trong. Mỗi giai đoạn sử dụng những thành phần khác nhau của Docker Engine và hệ điều hành. Nếu xác định đúng giai đoạn thất bại trước, người vận hành có thể thu hẹp phạm vi kiểm tra, thu thập bằng chứng phù hợp và tránh thay đổi cấu hình không liên quan.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này xây dựng quy trình chẩn đoán xuyên suốt vòng đời image và container, từ build, pull, create đến start/run, cùng các lệnh kiểm tra và cách diễn giải kết quả.

## 1. Nhìn vòng đời theo các giai đoạn

Một quy trình triển khai Docker thường gồm:

~~~text
Dockerfile + build context
          |
          v
        BUILD
          |
          v
       IMAGE
          |
          +----------------------+
          |                      |
          v                      v
   PUSH lên registry        PULL từ registry
                                 |
                                 v
                              IMAGE
                                 |
                                 v
                              CREATE
                                 |
                                 v
                         Container đã tạo
                                 |
                                 v
                               START
                                 |
                                 v
                        Process trong container
                                 |
                     +-----------+-----------+
                     |                       |
                     v                       v
                  RUNNING                  EXITED
~~~

Các lệnh có vai trò khác nhau:

| Lệnh | Giai đoạn | Kết quả chính |
|---|---|---|
| docker build | Build | Tạo image từ Dockerfile và build context |
| docker pull | Pull | Tải manifest và các layer của image |
| docker create | Create | Tạo container từ image và cấu hình |
| docker start | Start | Khởi chạy container đã tạo |
| docker run | Pull nếu cần, create và start | Thực hiện chuỗi thao tác để chạy container |

Lưu ý rằng docker run là lệnh cấp cao kết hợp nhiều bước. Khi lệnh thất bại, cần xác định nó dừng ở pull, create hay start. Có thể tách các bước bằng docker pull, docker create và docker start để tìm đúng điểm lỗi.

## 2. Bắt đầu bằng việc xác định trạng thái và thông báo lỗi

Trước khi sửa cấu hình, ghi lại:

- Lệnh chính xác đã chạy, bao gồm toàn bộ option.
- Thư mục làm việc và tên Dockerfile nếu build.
- Image name, tag và digest nếu có.
- Docker Engine và Docker CLI version.
- Hệ điều hành, kiến trúc CPU và cgroup version nếu lỗi liên quan runtime.
- Thời điểm lỗi, exit code và toàn bộ thông báo đầu tiên.
- Container ID, image ID và log nếu container đã được tạo.

Một số lệnh kiểm tra nền:

~~~bash
docker version
docker info
docker context show
docker ps -a
docker image ls
~~~

docker version cho biết phiên bản client/server. docker info cung cấp cấu hình daemon, storage driver, runtime, cgroup driver/version và các giới hạn môi trường. docker context show xác nhận CLI đang gửi lệnh tới daemon nào; lỗi đôi khi xuất hiện vì người vận hành đang thao tác nhầm Docker context.

Không xóa container, image hoặc volume ngay khi thấy lỗi. Trước hết thu thập inspect, logs, events và trạng thái hiện tại để giữ lại bằng chứng.

## 3. Xác định lỗi thuộc build, pull, create hay run

Thông báo lỗi thường cho biết stage:

| Dấu hiệu | Giai đoạn cần kiểm tra trước |
|---|---|
| Dockerfile parse error, failed to solve, checksum hoặc COPY failed | Build |
| denied, unauthorized, manifest unknown, TLS hoặc connection timeout | Pull/push registry |
| Conflict, invalid mount config, port is already allocated | Create |
| OCI runtime create failed, exec format error, permission denied | Start/runtime |
| Container vừa chạy đã exited, application exception | Process run |
| Container running nhưng request timeout hoặc health unhealthy | Ứng dụng, network, dependency hoặc health check |

Một lỗi có thể xuất hiện ở nhiều lớp. Ví dụ permission denied có thể xảy ra khi đọc build context, mount volume lúc create hoặc mở device/file lúc process chạy. Cần dựa vào dòng lỗi cụ thể và thời điểm xảy ra, không chỉ dựa vào tên lỗi.

## 4. Chẩn đoán giai đoạn BUILD

Build sử dụng Dockerfile, build context, builder, cache, base image và các nguồn dependency. Một lỗi build có thể do cú pháp Dockerfile, đường dẫn, quyền đọc, mạng, registry, kiến trúc hoặc lệnh trong build step.

### 4.1. Xác minh đúng Dockerfile và build context

Lệnh:

~~~bash
docker build -t example/api:dev .
~~~

Dấu chấm cuối lệnh chỉ định build context là thư mục hiện tại. Nếu Dockerfile ở vị trí khác:

~~~bash
docker build -f docker/Dockerfile -t example/api:dev .
~~~

Các lỗi thường gặp:

- Dockerfile không tồn tại hoặc sai chữ hoa/thường.
- Build context được chọn sai thư mục.
- COPY hoặc ADD tham chiếu file nằm ngoài build context.
- File bị loại khỏi context bởi .dockerignore.
- Người dùng chạy build từ một working directory khác với dự kiến.

Kiểm tra file và context:

~~~bash
pwd
ls -la
find . -maxdepth 2 -type f
~~~

Trên PowerShell:

~~~powershell
Get-Location
Get-ChildItem -Force
Get-ChildItem -Recurse -File | Select-Object -First 100 FullName
~~~

Đường dẫn trong COPY/ADD được tính từ build context, không phải tùy ý từ thư mục chứa Dockerfile. Nếu file nằm ngoài context, hãy chọn context phù hợp hoặc thay đổi cấu trúc build.

### 4.2. Kiểm tra .dockerignore

File .dockerignore loại file khỏi build context. Một pattern quá rộng có thể khiến file cần COPY không được gửi tới builder.

Ví dụ:

~~~text
*
!src/
!pom.xml
~~~

Với cấu hình này, các file không được allow rõ ràng có thể bị loại. Nếu Dockerfile cần COPY README.md nhưng file bị ignore, build có thể báo không tìm thấy nguồn.

Kiểm tra:

~~~bash
cat .dockerignore
~~~

Chỉ bỏ ignore cho các file thực sự cần. Không đưa .env chứa secret, private key, thư mục .git hoặc artifact nhạy cảm vào build context nếu không cần thiết.

### 4.3. Đọc log build theo đúng bước

Chạy build với output rõ hơn:

~~~bash
docker build --progress=plain -t example/api:debug .
~~~

Với Buildx:

~~~bash
docker buildx build --progress=plain -t example/api:debug .
~~~

Tìm bước đầu tiên thất bại, không chỉ dòng cuối cùng. Các bước sau có thể chỉ là hệ quả của lỗi trước.

Một số ví dụ:

| Thông báo | Nguyên nhân có thể |
|---|---|
| failed to calculate checksum | File nguồn không tồn tại, bị ignore hoặc builder không đọc được |
| COPY failed: file not found | Sai context hoặc sai path |
| RUN command returned non-zero | Lệnh build bên trong image thất bại |
| no space left on device | Hết dung lượng hoặc inode ở storage của builder |
| failed to resolve source metadata | Không lấy được metadata của base image |
| network timeout | DNS, proxy, firewall hoặc registry/mirror |
| exec format error trong build step | Binary/script không tương thích kiến trúc hoặc shebang |

### 4.4. Kiểm tra base image và kiến trúc

Dockerfile có thể dùng FROM trỏ tới image không tồn tại, tag sai hoặc registry không truy cập được.

Kiểm tra manifest:

~~~bash
docker buildx imagetools inspect alpine:3.20
~~~

Kiểm tra kiến trúc host:

~~~bash
docker info
~~~

Build cho platform cụ thể:

~~~bash
docker buildx build --platform linux/amd64 -t example/api:amd64 .
~~~

Nếu build trên ARM nhưng image hoặc binary chỉ có amd64, cần kiểm tra khả năng emulation, build platform và target platform. Không mặc định mọi lệnh RUN trong Dockerfile sẽ chạy native trên target platform.

### 4.5. Kiểm tra lỗi dependency và package repository

Lệnh RUN có thể thất bại vì package repository không truy cập được, package bị đổi tên, metadata cũ hoặc phiên bản không còn trong repository.

Ví dụ:

~~~dockerfile
RUN apt-get update && apt-get install -y curl
~~~

Nếu apt-get update thất bại, hãy đọc lỗi DNS/TLS/repository signature trước khi sửa tên package. Không bỏ kiểm tra chữ ký package để làm build qua nhanh.

Với Alpine:

~~~dockerfile
RUN apk add --no-cache curl
~~~

Với RPM-based image:

~~~dockerfile
RUN dnf install -y curl && dnf clean all
~~~

Đảm bảo repository phù hợp với base image và phiên bản distribution.

### 4.6. Kiểm tra build secrets và build arguments

Build args được dùng để truyền tham số, nhưng không nên dùng ARG hoặc ENV để đưa password/token vào image. Giá trị có thể xuất hiện trong metadata, history hoặc build logs tùy cách sử dụng.

BuildKit hỗ trợ secret mount:

~~~bash
docker build \
  --secret id=npmrc,src=.npmrc \
  -t example/api:dev .
~~~

Trong Dockerfile:

~~~dockerfile
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
~~~

Nếu build không đọc được secret, kiểm tra file nguồn, secret ID và cú pháp RUN mount. Không copy secret vào layer chỉ để khắc phục lỗi tạm thời.

### 4.7. Kiểm tra cache và builder

Cache có thể khiến build tái sử dụng kết quả cũ hoặc làm người vận hành hiểu sai bước nào được thực thi. Thử build không dùng cache khi cần xác minh:

~~~bash
docker build --no-cache --progress=plain -t example/api:debug .
~~~

Không xóa toàn bộ builder cache nếu chưa xác định dung lượng hoặc nguyên nhân. Kiểm tra builder:

~~~bash
docker buildx ls
docker buildx inspect
docker builder du
~~~

Nếu builder remote hoặc containerized, lỗi có thể xảy ra ở môi trường builder chứ không phải daemon đang chạy container production.

## 5. Chẩn đoán giai đoạn PULL

Pull lấy manifest và các layer của image từ registry. Lỗi thường thuộc xác thực, quyền truy cập repository, tên/tag, manifest/platform, DNS/TLS/proxy, giới hạn registry hoặc dung lượng.

### 5.1. Xác minh image reference

Một image reference thường có dạng:

~~~text
[registry[:port]/][namespace/]repository[:tag]
~~~

Ví dụ:

~~~text
registry.example.com/team/api:1.4.2
~~~

Nếu không chỉ định registry, Docker thường mặc định dùng Docker Hub. Nếu không chỉ định tag, tag mặc định thường là latest; điều này có thể khiến pull nhầm phiên bản.

Kiểm tra lại:

- Registry hostname và port.
- Namespace/organization.
- Repository name.
- Tag hoặc digest.
- Chữ hoa/thường trong repository path.

### 5.2. Xác thực và quyền truy cập registry

Đăng nhập:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/api:1.4.2
~~~

Các thông báo thường gặp:

| Thông báo | Khả năng |
|---|---|
| unauthorized | Chưa xác thực hoặc token hết hạn |
| denied | Tài khoản đã xác thực nhưng thiếu quyền pull |
| repository does not exist | Sai tên repository hoặc repository private không được phép thấy |
| no basic auth credentials | CLI chưa có credential phù hợp cho registry |

Không gửi password/token trong command line hoặc ticket. Dùng docker login tương tác hoặc credential helper/store phù hợp. Với CI, dùng secret của pipeline và tài khoản service có quyền pull tối thiểu.

### 5.3. Kiểm tra tag, manifest và digest

Lỗi manifest unknown thường cho biết tag hoặc manifest không tồn tại trong repository được hỏi. Kiểm tra lại tên/tag và nguồn phát hành.

Xem manifest:

~~~bash
docker manifest inspect registry.example.com/team/api:1.4.2
~~~

Hoặc dùng Buildx:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Tag có thể bị di chuyển. Khi cần đảm bảo dùng đúng artifact, pull theo digest:

~~~bash
docker pull registry.example.com/team/api@sha256:0123456789abcdef
~~~

Digest ở ví dụ phải được thay bằng digest thật từ registry hoặc manifest đã xác minh.

### 5.4. Lỗi platform không có manifest phù hợp

Thông báo no matching manifest for linux/arm64/v8 có thể xảy ra khi registry không có image manifest cho platform được yêu cầu.

Kiểm tra danh sách platform:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Nếu image chỉ có linux/amd64 nhưng host là ARM64, lựa chọn gồm:

- Phát hành multi-platform image có cả kiến trúc cần dùng.
- Chọn image tag có platform phù hợp.
- Dùng emulation nếu workload và môi trường hỗ trợ.
- Build image cho target platform.

Không dùng --platform để che lỗi binary không tương thích. Phải xác minh mọi executable trong image có thể chạy trên target.

### 5.5. DNS, proxy, TLS và firewall

Pull có thể thất bại trước khi registry trả manifest:

- DNS không phân giải hostname.
- Proxy chưa cấu hình cho Docker daemon.
- Firewall chặn kết nối HTTPS.
- TLS certificate không được tin cậy hoặc hết hạn.
- Đồng hồ host sai khiến chứng chỉ bị xem là chưa hiệu lực/hết hạn.
- Registry mirror không truy cập được.

Kiểm tra DNS và kết nối từ host:

~~~bash
nslookup registry.example.com
curl -Iv https://registry.example.com/v2/
~~~

Endpoint /v2/ có thể trả về 200 hoặc 401 tùy cơ chế xác thực; phản hồi 401 không nhất thiết là lỗi mạng. Nó cho biết server đã phản hồi và yêu cầu xác thực.

Docker daemon có thể dùng proxy riêng với shell hiện tại. Nếu curl trong terminal thành công nhưng docker pull thất bại, kiểm tra cấu hình proxy của daemon/service chứ không chỉ biến môi trường của terminal.

Không tắt TLS verification hoặc đánh dấu registry là insecure chỉ để vượt qua lỗi certificate. Sửa CA trust, hostname, certificate chain hoặc cấu hình registry đúng cách.

### 5.6. Rate limit và dung lượng

Registry có thể giới hạn số request hoặc băng thông. Kiểm tra response code, retry-after và thông báo từ registry. Đăng nhập có thể thay đổi quota áp dụng.

Nếu pull báo no space left on device, kiểm tra filesystem chứa Docker data root:

~~~bash
docker info
df -h
df -i
docker system df
~~~

Hết inode có thể gây lỗi dù dung lượng byte còn. Không chạy prune rộng ngay lập tức; xác định image/container/volume nào đang dùng và dữ liệu nào có thể xóa an toàn.

## 6. Chẩn đoán giai đoạn CREATE

Create tạo container metadata và cấu hình runtime dựa trên image cùng các tùy chọn như environment, command, port, network, mount, user, capability và resource limit. Container có thể được tạo nhưng chưa chạy.

Tách bước:

~~~bash
docker create --name api-debug \
  -p 8080:8080 \
  example/api:1.4.2
~~~

Nếu lệnh create thất bại, tập trung vào cấu hình container và tài nguyên host thay vì log ứng dụng.

### 6.1. Xung đột tên container

Thông báo Conflict có thể xuất hiện khi tên container đã được sử dụng, kể cả container cũ đang ở trạng thái exited.

Kiểm tra:

~~~bash
docker ps -a --filter name=api-debug
~~~

Nếu container cũ cần giữ lại, dùng tên khác. Nếu đã xác nhận có thể bỏ container cũ:

~~~bash
docker rm api-debug
~~~

Không xóa container chưa kiểm tra mount hoặc dữ liệu quan trọng. Dữ liệu trong writable layer có thể mất khi container bị xóa.

### 6.2. Xung đột port

Lỗi port is already allocated hoặc bind: address already in use cho biết host port đã được tiến trình/container khác sử dụng.

Kiểm tra container:

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

Trên Linux:

~~~bash
ss -ltnp
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen
~~~

Đổi host port hoặc dừng service đang giữ port sau khi xác định chủ sở hữu. Ví dụ:

~~~bash
docker create --name api-debug -p 8081:8080 example/api:1.4.2
~~~

Ở đây 8081 là port host và 8080 là port container. Cần bảo đảm ứng dụng thực sự lắng nghe trên port 8080 trong container.

### 6.3. Lỗi bind mount và volume

Lỗi invalid mount config, bind source path does not exist hoặc permission denied thường liên quan source path, loại mount hoặc quyền filesystem.

Kiểm tra source path trên host:

~~~bash
ls -ld /srv/app/config
findmnt -T /srv/app/config
~~~

Ví dụ mount read-only:

~~~bash
docker create --name api-debug \
  --mount type=bind,source=/srv/app/config,target=/app/config,readonly \
  example/api:1.4.2
~~~

Phân biệt:

- Bind mount dùng đường dẫn cụ thể trên host.
- Named volume do Docker quản lý.
- tmpfs lưu dữ liệu tạm trong memory.

Trên Windows/macOS với Docker Desktop, source path phải được chia sẻ hoặc nằm trong vùng được phép mount. Quyền filesystem và path mapping có thể khác Linux native.

Nếu dùng --mount, Docker thường báo lỗi khi source path không tồn tại. Với cú pháp -v, một số trường hợp Docker có thể tự tạo thư mục host, khiến mount thành công nhưng ứng dụng không tìm thấy file mong đợi.

### 6.4. Kiểm tra network và DNS lúc create

Nếu chỉ định network không tồn tại, container create có thể thất bại:

~~~bash
docker network ls
docker network inspect app-net
~~~

Tạo network nếu cần:

~~~bash
docker network create app-net
~~~

Nếu container dùng network alias, static IP hoặc network external trong Compose, kiểm tra network và subnet có phù hợp, không trùng với route hiện có.

### 6.5. Kiểm tra user, capabilities và security options

Các cấu hình như user, read-only rootfs, cap-drop, seccomp, AppArmor/SELinux và device mapping có thể làm container không tạo hoặc không khởi chạy được trên một host cụ thể.

Kiểm tra image user:

~~~bash
docker image inspect example/api:1.4.2
~~~

Kiểm tra tùy chọn create đã dùng. Nếu lỗi permission xuất hiện ở start, đừng vội bật privileged. Xác định file/device/system call nào bị từ chối và điều chỉnh UID/GID, group, capability hoặc policy cần thiết.

## 7. Chẩn đoán giai đoạn START và RUN

Khi container đã được tạo, start sẽ yêu cầu runtime khởi chạy process theo cấu hình Entrypoint và Cmd. Lỗi có thể xuất hiện ở runtime setup hoặc bên trong ứng dụng.

Tách bước:

~~~bash
docker start api-debug
docker ps -a --filter name=api-debug
~~~

Nếu container chuyển sang exited, lấy exit code, logs và inspect trước khi thay đổi.

### 7.1. Đọc trạng thái và exit code

~~~bash
docker ps -a
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' \
  api-debug
~~~

Exit code chỉ là tín hiệu, không tự giải thích nguyên nhân. Một số quy ước thường gặp:

| Exit code | Cách hiểu thường gặp |
|---:|---|
| 0 | Tiến trình kết thúc thành công |
| 1 | Lỗi ứng dụng chung |
| 2 | Cách dùng tham số hoặc lỗi cú pháp theo ứng dụng |
| 126 | Có thể tìm thấy command nhưng không thực thi được |
| 127 | Không tìm thấy command |
| 137 | Tiến trình kết thúc bởi SIGKILL; có thể do OOM hoặc thao tác kill |
| 139 | Có thể là SIGSEGV |
| 143 | Có thể là SIGTERM |

Ý nghĩa phụ thuộc chương trình và cách shell/runtime chuyển signal thành exit code. Ví dụ exit 137 không tự chứng minh OOM; cần kiểm tra OOMKilled, kernel log và sự kiện.

### 7.2. Đọc logs

~~~bash
docker logs --timestamps --tail=200 api-debug
~~~

Theo dõi log:

~~~bash
docker logs -f api-debug
~~~

Nếu logs trống:

- Ứng dụng có thể ghi log vào file thay vì stdout/stderr.
- Process có thể chưa chạy tới bước khởi tạo logger.
- Container có thể thất bại trước khi process khởi chạy.
- Logging driver hoặc cấu hình log có thể ảnh hưởng khả năng đọc.

Ưu tiên ứng dụng ghi log vào stdout/stderr để Docker logging driver thu thập. Nếu ghi file, cần mount và quản lý rotation, permission, dung lượng.

### 7.3. Kiểm tra Entrypoint và Cmd

Docker dùng Entrypoint và Cmd để xác định process khởi chạy. Kiểm tra image:

~~~bash
docker image inspect --format \
  'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}} workdir={{.Config.WorkingDir}} user={{.Config.User}}' \
  example/api:1.4.2
~~~

Kiểm tra container:

~~~bash
docker inspect --format \
  'path={{.Path}} args={{json .Args}}' \
  api-debug
~~~

Các lỗi thường gặp:

- Entrypoint trỏ tới file không tồn tại.
- Script không có executable bit.
- Shebang trỏ tới interpreter không có trong image.
- File dùng line ending CRLF khiến shell báo lỗi interpreter.
- WorkingDir không tồn tại hoặc ứng dụng giả định sai thư mục.
- CMD override vô tình thay tham số cần thiết.

Có thể thử override command để chẩn đoán nếu image có shell:

~~~bash
docker run --rm --entrypoint sh example/api:1.4.2 -c 'pwd; ls -la'
~~~

Image distroless có thể không có shell. Khi đó dùng debug image tương thích, công cụ phân tích filesystem hoặc một image chẩn đoán được cấu hình có chủ đích. Không sửa image production bằng cách cài shell tùy tiện.

### 7.4. Lỗi exec format error

Lỗi này thường xuất hiện khi binary không phù hợp kiến trúc CPU hoặc script có shebang không hợp lệ.

Kiểm tra platform image:

~~~bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' example/api:1.4.2
docker info
~~~

Kiểm tra file binary trong môi trường có công cụ:

~~~bash
file /path/to/app
~~~

Build đúng target platform hoặc phát hành multi-platform manifest. Nếu dùng script, kiểm tra dòng đầu, interpreter và line ending.

### 7.5. Permission denied lúc ứng dụng chạy

Nguyên nhân có thể:

- Process chạy bằng UID/GID không có quyền đọc/ghi file.
- Bind mount có owner/group khác với container user.
- File script không có execute bit.
- Root filesystem read-only.
- SELinux/AppArmor chặn truy cập.
- Seccomp hoặc capability không cho phép system call.
- Device cgroup hoặc permission node chặn device access.

Kiểm tra user:

~~~bash
docker inspect --format '{{.Config.User}}' api-debug
~~~

Kiểm tra mount:

~~~bash
docker inspect --format '{{json .Mounts}}' api-debug
~~~

Không dùng chmod 777 hoặc privileged như biện pháp đầu tiên. Xác định UID/GID và quyền cần thiết rồi sửa ở phạm vi nhỏ nhất.

### 7.6. OOM và giới hạn tài nguyên

Container có thể bị kernel kill khi vượt memory limit. Kiểm tra:

~~~bash
docker inspect --format \
  'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} memory={{.HostConfig.Memory}}' \
  api-debug
~~~

Xem mức sử dụng:

~~~bash
docker stats api-debug
~~~

Trên Linux, có thể xem kernel log nếu có quyền:

~~~bash
dmesg -T
~~~

Nếu OOMKilled là true, đối chiếu memory limit, working set, heap, cache, số worker và các process con. Tăng limit có thể là một biện pháp, nhưng cần xác định leak hoặc cấu hình ứng dụng trước.

CPU throttling có thể khiến ứng dụng chậm hoặc timeout dù container vẫn running. Kiểm tra CPU quota/period, CPU usage và cgroup cpu.stat nếu nghi ngờ giới hạn CPU.

### 7.7. Container running nhưng ứng dụng không phục vụ

Trạng thái running chỉ cho biết process chính còn tồn tại. Nó không chứng minh ứng dụng sẵn sàng nhận request.

Kiểm tra:

- Ứng dụng có listen đúng địa chỉ và port không?
- Port host đã publish đúng chưa?
- Health check có thành công không?
- DNS và network tới dependency có hoạt động không?
- Database, queue hoặc external API có sẵn sàng không?
- TLS certificate, secret và environment có đúng không?

Kiểm tra port:

~~~bash
docker port api-debug
docker inspect --format '{{json .NetworkSettings.Ports}}' api-debug
~~~

Kiểm tra health:

~~~bash
docker inspect --format '{{json .State.Health}}' api-debug
~~~

Nếu health status là unhealthy, đọc log của health check và so sánh với trạng thái process. Health check command chạy bên trong container nên binary hoặc shell được tham chiếu phải có trong image.

## 8. Dùng inspect để xem cấu hình cuối cùng

docker inspect là điểm kiểm tra quan trọng vì cấu hình runtime có thể khác suy nghĩ ban đầu do default, override hoặc Compose merge.

~~~bash
docker inspect api-debug
~~~

Các vùng cần xem:

| Vùng | Nội dung |
|---|---|
| Config | Entrypoint, Cmd, Env, User, WorkingDir, Healthcheck |
| State | Status, ExitCode, Error, OOMKilled, StartedAt, FinishedAt |
| HostConfig | Port bindings, mounts, restart policy, resource limits, security options |
| NetworkSettings | Network, IP, port mapping |
| Mounts | Source, destination, read/write |
| Image | Image ID/digest được dùng |

Lọc trường cần thiết:

~~~bash
docker inspect --format \
  'image={{.Image}} status={{.State.Status}} user={{.Config.User}} workdir={{.Config.WorkingDir}}' \
  api-debug
~~~

Output inspect có thể chứa environment variable hoặc path nhạy cảm. Chỉ chia sẻ các trường cần thiết và che secret trước khi đưa vào ticket.

## 9. Dùng events để dựng lại trình tự lỗi

Docker events ghi lại các thay đổi như create, start, die, oom, destroy và pull.

~~~bash
docker events --since 30m
~~~

Lọc theo container:

~~~bash
docker events --filter container=api-debug
~~~

Events giúp xác định container có được tạo, start, die hoặc bị kill bởi OOM hay không. Đây là nguồn bằng chứng hữu ích khi lỗi xảy ra trong pipeline tự động và người vận hành không quan sát trực tiếp.

Events không thay thế logs của ứng dụng. Chúng mô tả sự kiện ở Docker Engine, còn logs mô tả output do process ghi.

## 10. Kiểm tra Docker daemon và runtime

Nếu nhiều container cùng gặp lỗi create/start, nguyên nhân có thể nằm ở Docker daemon, containerd, OCI runtime, storage driver hoặc host kernel.

Kiểm tra:

~~~bash
docker info
docker version
~~~

Trên Linux dùng systemd:

~~~bash
systemctl status docker
journalctl -u docker --since "30 minutes ago"
~~~

Tùy phiên bản, containerd có service log riêng:

~~~bash
systemctl status containerd
journalctl -u containerd --since "30 minutes ago"
~~~

Không restart daemon ngay khi thấy lỗi một container. Restart có thể ảnh hưởng các workload đang chạy và làm mất một phần bằng chứng. Trước tiên xác định lỗi có lặp lại ở nhiều container, có liên quan daemon hay chỉ một image/application.

## 11. Kiểm tra storage và filesystem

Lỗi create hoặc start có thể do Docker storage driver, filesystem backing, inode hoặc dung lượng.

~~~bash
docker info
docker system df
df -h
df -i
~~~

Các dấu hiệu:

- no space left on device: có thể hết dung lượng hoặc inode.
- read-only file system: filesystem bị remount read-only hoặc mount option không cho ghi.
- overlay mount failed: vấn đề storage driver, backing filesystem hoặc kernel.
- device or resource busy: mount/namespace hoặc tiến trình còn giữ tài nguyên.

Kiểm tra Docker Root Dir và filesystem chứa nó. Không xóa thủ công thư mục overlay hoặc metadata bên trong Docker data root. Dùng Docker CLI và quy trình bảo trì phù hợp.

## 12. Kiểm tra network sau khi container chạy

Nếu process running nhưng không truy cập được:

~~~bash
docker network ls
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' api-debug
~~~

Kiểm tra từ container nếu có công cụ:

~~~bash
docker exec api-debug getent hosts database
docker exec api-debug sh -c 'cat /etc/resolv.conf'
~~~

Nếu image không có shell hoặc getent, dùng container debug tạm trên cùng network hoặc công cụ chẩn đoán có sẵn.

Các nguyên nhân thường gặp:

- Container không cùng user-defined network.
- Dùng IP thay vì service name khiến địa chỉ thay đổi.
- DNS resolver sai hoặc không truy cập được.
- Ứng dụng chỉ bind 127.0.0.1 bên trong container thay vì 0.0.0.0.
- Host firewall hoặc network policy chặn.
- Port mapping sai chiều host:container.
- Dependency chưa healthy hoặc chưa sẵn sàng.

## 13. Kiểm tra environment và cấu hình ứng dụng

Ứng dụng có thể start rồi thoát vì thiếu biến môi trường, sai URL dependency hoặc secret không được mount.

Xem tên biến đã cấu hình mà không in giá trị nhạy cảm:

~~~bash
docker inspect --format '{{range .Config.Env}}{{println (index (split . "=") 0)}}{{end}}' api-debug
~~~

Nếu cần xem giá trị, chỉ làm trong môi trường có quyền phù hợp và không đưa secret vào log/ticket.

Các vấn đề thường gặp:

- Biến bắt buộc chưa được truyền.
- File env không được load.
- Compose nội suy thành chuỗi rỗng.
- Sai tên biến hoặc khác chữ hoa/thường.
- Secret path không tồn tại hoặc process không đọc được.
- Giá trị URL/hostname/port của dependency sai.

So sánh cấu hình runtime với tài liệu của ứng dụng và môi trường đã biết hoạt động.

## 14. Kiểm tra health check và restart loop

Container có restart policy có thể lặp lại chu kỳ start/exit. Kiểm tra:

~~~bash
docker ps -a
docker inspect --format \
  'restart={{.HostConfig.RestartPolicy.Name}} count={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}}' \
  api-debug
~~~

Xem log và events theo thời gian:

~~~bash
docker logs --timestamps --tail=200 api-debug
docker events --filter container=api-debug --since 15m
~~~

Restart loop thường là triệu chứng, không phải nguyên nhân. Tìm lỗi đầu tiên khiến process thoát: thiếu config, dependency unavailable, migration thất bại, permission, OOM hoặc lỗi ứng dụng.

Health check không restart container chỉ vì trạng thái unhealthy trong mọi cấu hình. Restart policy chủ yếu phản ứng với process exit; cần phân biệt unhealthy với exited.

## 15. Tách container để tái hiện lỗi

Khi chưa rõ lỗi do image hay cấu hình deploy, chạy container với cấu hình tối thiểu:

~~~bash
docker run --rm --name api-minimal example/api:1.4.2
~~~

Sau đó thêm lần lượt:

1. Environment variables.
2. Network.
3. Volume/mount.
4. Port binding.
5. User/group và security options.
6. Resource limits.
7. Health check hoặc restart policy.

Khi lỗi xuất hiện sau một thay đổi, tập trung vào phần vừa thêm. Đây là cách giảm số biến số khi khoanh vùng.

Nếu cần giữ container để inspect sau khi process thoát, không dùng --rm:

~~~bash
docker run --name api-debug example/api:1.4.2
docker inspect api-debug
docker logs api-debug
~~~

Xóa container sau khi đã lưu bằng chứng và xác nhận không cần dữ liệu trong writable layer:

~~~bash
docker rm api-debug
~~~

## 16. Dùng docker create và start để tách lỗi khỏi docker run

docker run thực hiện pull nếu cần, create và start. Có thể tách:

~~~bash
docker pull example/api:1.4.2
docker create --name api-debug example/api:1.4.2
docker inspect api-debug
docker start api-debug
docker logs api-debug
~~~

Diễn giải:

- Pull thất bại: kiểm tra registry, auth, manifest, network và storage.
- Create thất bại: kiểm tra cấu hình container, port, mount, network và resource.
- Start thất bại: kiểm tra OCI runtime, user, capabilities, mount, device và kernel.
- Start thành công nhưng process exited: kiểm tra entrypoint, command, config và log ứng dụng.
- Process running nhưng không sẵn sàng: kiểm tra health, network và dependency.

Việc tách lệnh giúp gắn lỗi với đúng giai đoạn và giữ lại container metadata khi cần.

## 17. Quy trình xử lý lỗi theo decision tree

~~~text
Lệnh Docker thất bại
        |
        v
Lỗi xảy ra ở build?
   | Có
   v
Dockerfile / context / ignore / RUN / base image / builder
   |
   +-- Không
        |
        v
Lỗi xảy ra ở pull?
   | Có
   v
Reference / auth / permission / manifest / platform / DNS / TLS
   |
   +-- Không
        |
        v
Container đã được tạo?
   | Không
   v
Create config / name / port / mount / network / resource
   |
   +-- Có
        |
        v
Container đã start?
   | Không
   v
Runtime / namespace / security / filesystem / device
   |
   +-- Có
        |
        v
Process còn chạy?
   | Không
   v
Exit code / logs / entrypoint / env / permission / OOM
   |
   +-- Có
        |
        v
Ứng dụng healthy và reachable?
   | Không
   v
Health check / port / DNS / network / dependency / resource
~~~

## 18. Ví dụ khoanh vùng: build thành công nhưng pull thất bại

Giả sử:

~~~bash
docker build -t registry.example.com/team/api:1.4.2 .
docker push registry.example.com/team/api:1.4.2
~~~

Build thành công nhưng máy triển khai chạy:

~~~bash
docker pull registry.example.com/team/api:1.4.2
~~~

và nhận unauthorized.

Quy trình:

1. Xác nhận registry/repository/tag đúng.
2. Chạy docker login tới đúng registry.
3. Xác nhận tài khoản có quyền pull repository.
4. Kiểm tra credential helper hoặc secret CI.
5. Thử pull lại và ghi nhận response.

Không rebuild image để xử lý lỗi xác thực pull. Image đã build không phải nguyên nhân nếu registry từ chối quyền truy cập.

## 19. Ví dụ khoanh vùng: pull thành công nhưng create thất bại

Giả sử:

~~~bash
docker pull example/api:1.4.2
docker create --name api -p 8080:8080 example/api:1.4.2
~~~

Create báo port 8080 đã được sử dụng.

Quy trình:

1. Xem docker ps để xác định container đang publish port.
2. Kiểm tra socket trên host bằng ss hoặc công cụ hệ điều hành.
3. Xác định service sở hữu port.
4. Chọn host port khác hoặc thay đổi cấu hình service hiện tại.
5. Create lại và inspect port mapping.

Không thay đổi Dockerfile hoặc image vì lỗi nằm ở cấu hình host port.

## 20. Ví dụ khoanh vùng: create thành công nhưng start thất bại

Giả sử container đã tạo nhưng start báo permission denied khi mở file mount:

~~~bash
docker inspect api-debug
docker start api-debug
docker logs api-debug
~~~

Quy trình:

1. Xem Mounts để xác định host source và container destination.
2. Kiểm tra owner, group, mode và ACL của source path.
3. Xem Config.User để biết UID/GID trong container.
4. Kiểm tra SELinux/AppArmor nếu host bật.
5. Thử mount read-only nếu ứng dụng chỉ cần đọc.
6. Điều chỉnh ownership/group hoặc policy ở đúng path.

Không bật privileged hoặc chmod 777 toàn bộ thư mục host để bỏ qua lỗi.

## 21. Ví dụ khoanh vùng: container chạy rồi thoát

Giả sử:

~~~bash
docker run -d --name api example/api:1.4.2
docker ps -a
~~~

Container ở trạng thái exited với code 1.

Quy trình:

1. Đọc docker logs --timestamps api.
2. Kiểm tra State.Error, ExitCode và OOMKilled.
3. Kiểm tra Entrypoint, Cmd, Env, User và WorkingDir.
4. Xác minh dependency, database URL và secret.
5. Chạy command chẩn đoán nếu image hỗ trợ.
6. Tái hiện với cấu hình tối thiểu rồi thêm từng phần.

Không tăng restart policy để che lỗi process exit. Tìm nguyên nhân đầu tiên và sửa nó.

## 22. Thu thập bộ bằng chứng tối thiểu cho ticket

Một báo cáo lỗi nên đủ để người khác tái hiện:

| Bằng chứng | Lệnh hoặc nguồn |
|---|---|
| Docker client/server | docker version |
| Daemon config | docker info |
| Docker context | docker context show |
| Image reference | Lệnh pull/build và image inspect |
| Container state | docker ps -a, docker inspect |
| Exit code/OOM | State trong inspect |
| Application logs | docker logs |
| Runtime events | docker events |
| Port mapping | docker port và NetworkSettings |
| Mounts | Mounts trong inspect |
| Storage | docker system df, df -h, df -i |
| Host daemon log | journalctl hoặc log hệ điều hành |

Ghi lại timestamp, múi giờ, host/daemon context và image digest. Che token, password, secret, dữ liệu cá nhân và các biến môi trường nhạy cảm trước khi chia sẻ.

## 23. Các lệnh chẩn đoán nhanh theo giai đoạn

~~~bash
# Build
docker build --progress=plain -t example/api:debug .

# Pull
docker login registry.example.com
docker pull registry.example.com/team/api:1.4.2

# Create
docker create --name api-debug -p 8081:8080 example/api:1.4.2
docker inspect api-debug

# Start
docker start api-debug

# Runtime evidence
docker ps -a
docker logs --timestamps --tail=200 api-debug
docker inspect api-debug
docker events --filter container=api-debug --since 15m
docker stats api-debug
~~~

Thực hiện từng lệnh và ghi lại stage đầu tiên thất bại. Không chạy toàn bộ chuỗi một cách mù quáng nếu bước trước đã lỗi.

## 24. Khi nào nên dùng exec, khi nào nên dùng debug container?

Nếu container đang chạy và có shell:

~~~bash
docker exec -it api-debug sh
~~~

Có thể kiểm tra:

- Process và file descriptor.
- File config và permission.
- DNS resolver.
- Route và kết nối dependency.
- Environment mà process nhìn thấy.

Không phải image nào cũng có shell hoặc công cụ như curl, ping, nslookup. Với distroless, hãy dùng debug image tương thích trên cùng network hoặc cơ chế ephemeral debug mà nền tảng hỗ trợ. Không thêm công cụ debug vào production image chỉ để xử lý một sự cố tạm thời.

Nếu container đã exited, docker exec không thể chạy. Dùng logs, inspect, image inspect hoặc tạo container debug mới với command override phù hợp.

## 25. Phân biệt lỗi Docker Engine và lỗi ứng dụng

| Dấu hiệu | Lớp có khả năng |
|---|---|
| Daemon không phản hồi, nhiều lệnh Docker cùng timeout | Docker Engine/service/socket/context |
| Pull nhiều image đều timeout | DNS/proxy/firewall/registry/network |
| Nhiều container không mount được cùng một filesystem | Host storage/kernel/driver |
| Một image cụ thể luôn exec format error | Platform hoặc binary trong image |
| Container tạo được nhưng app exit với stack trace | Ứng dụng hoặc cấu hình |
| Container running nhưng dependency timeout | Network, DNS, dependency readiness |
| Nhiều container bị OOM cùng lúc | Host memory pressure hoặc giới hạn cấp cha |

Phân lớp giúp chọn đúng chủ sở hữu xử lý: nhóm image/build, registry/platform, host/container runtime hay nhóm ứng dụng.

## 26. Những thao tác nên tránh khi chưa có bằng chứng

- Không dùng docker system prune -a hoặc xóa volume để thử vận may.
- Không xóa thủ công dữ liệu trong Docker Root Dir.
- Không bật privileged để xử lý mọi lỗi permission.
- Không tắt TLS verification để pull qua registry.
- Không chmod 777 thư mục host diện rộng.
- Không tăng memory/CPU limit trước khi kiểm tra OOM, throttling và mức dùng thực tế.
- Không restart Docker daemon khi chưa đánh giá ảnh hưởng workload khác.
- Không thay tag image production bằng latest để thử.
- Không xóa container trước khi lấy logs, inspect và dữ liệu cần thiết.

Các thao tác dọn dẹp, recreate hoặc restart có thể làm mất bằng chứng hoặc ảnh hưởng dịch vụ khác. Chỉ thực hiện sau khi hiểu phạm vi tác động và xác nhận dữ liệu quan trọng đã được bảo vệ.

## 27. Checklist kết thúc một phiên troubleshooting

Một sự cố chỉ nên được đóng khi:

- Đã xác định stage đầu tiên thất bại.
- Đã lưu lệnh tái hiện và thông báo lỗi.
- Đã ghi image digest và container ID liên quan.
- Đã phân loại lỗi thuộc build, registry, create, runtime hay ứng dụng.
- Đã kiểm tra cấu hình thực tế bằng inspect.
- Đã đọc logs/events và trạng thái exit/OOM nếu container đã chạy.
- Đã xác định nguyên nhân gốc hoặc ghi rõ giả thuyết còn mở.
- Đã áp dụng thay đổi nhỏ nhất cần thiết.
- Đã tái hiện lại và xác nhận stage đó thành công.
- Đã kiểm tra các stage tiếp theo và health của ứng dụng.
- Đã đánh giá ảnh hưởng tới workload, volume và host.
- Đã cập nhật runbook hoặc cảnh báo để tránh tái diễn.

## Kết luận

Quy trình troubleshooting Docker hiệu quả bắt đầu bằng việc xác định chính xác lệnh thất bại ở build, pull, create hay start/run. Build cần kiểm tra Dockerfile, context, .dockerignore, builder, base image và dependency; pull cần kiểm tra image reference, xác thực, manifest, platform, DNS, TLS và storage; create cần kiểm tra tên, port, mount, network và cấu hình runtime; start/run cần kiểm tra OCI runtime, entrypoint, user, permission, resource, logs, exit code và dependency. Tách docker run thành pull, create và start, sau đó kết hợp inspect, logs, events và số liệu host sẽ giúp khoanh vùng theo bằng chứng, sửa đúng lớp và giảm thay đổi ngoài phạm vi sự cố.
