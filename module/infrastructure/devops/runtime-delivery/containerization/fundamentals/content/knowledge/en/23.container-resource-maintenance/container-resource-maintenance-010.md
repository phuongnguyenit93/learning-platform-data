# Thiết lập quy trình kết thúc bài thực hành và xác nhận tài nguyên đã thu hồi

Trong chương **Bảo trì tài nguyên và giữ môi trường thực hành ổn định**, bài học này hướng dẫn thiết lập quy trình kết thúc một bài thực hành container và xác nhận các tài nguyên tạm đã được thu hồi. Một buổi lab có thể tạo container, network, volume, image, build cache, port mapping và process nền. Chỉ đóng terminal hoặc dừng container chính chưa chắc đã dọn sạch các tài nguyên đó; ngược lại, xóa nhầm volume hoặc image dùng chung có thể làm mất dữ liệu và ảnh hưởng project khác.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Kết thúc lab có kiểm soát giúp trả lại CPU, RAM, port, network và storage cho môi trường; đồng thời giữ lại dữ liệu hoặc artifact mà bài học yêu cầu tiếp tục sử dụng.

## 1. Kết thúc lab là một quy trình có kiểm chứng

Một quy trình cleanup tốt cần trả lời bốn câu hỏi:

1. **Lab đã tạo những gì?** Container, Compose project, network, volume, image, cache, port binding, process hoặc file tạm.
2. **Tài nguyên nào thuộc lab?** Dựa vào project name, label, tên đã quy ước, đường dẫn và ghi nhận lúc tạo.
3. **Tài nguyên nào cần giữ?** Source code, output, database snapshot, named volume, image hoặc báo cáo mà bài thực hành yêu cầu.
4. **Làm sao xác nhận đã thu hồi?** Kiểm tra container/process, network, port, volume, image/cache và mức sử dụng tài nguyên sau cleanup.

Cleanup không chỉ là chạy một lệnh xóa. Cần kiểm kê trước, dừng workload có trật tự, xóa đúng phạm vi, xác minh kết quả và ghi nhận những gì được giữ lại.

```mermaid
flowchart TD
    A[Lab kết thúc] --> B[Kiểm kê tài nguyên và ownership]
    B --> C[Phân loại: giữ lại hay thu hồi]
    C --> D[Dừng ứng dụng và worker có kiểm soát]
    D --> E[Thu hồi container và network của lab]
    E --> F[Quyết định với volume, image và cache]
    F --> G[Xác minh process, port, storage và Docker state]
    G --> H{Còn tài nguyên ngoài dự kiến?}
    H -->|Có| I[Điều tra owner và xử lý đúng phạm vi]
    I --> G
    H -->|Không| J[Ghi nhận cleanup hoàn tất]
```

## 2. Nhận diện các loại tài nguyên do lab tạo ra

Container runtime tạo nhiều loại tài nguyên có vòng đời khác nhau. Không phải mọi thứ đều bị xóa khi container dừng.

| Tài nguyên | Khi container dừng | Khi xóa container | Có thể cần cleanup riêng? |
|---|---|---|---|
| Process trong container | Process chính kết thúc hoặc container chuyển stopped | Không còn process thuộc container | Kiểm tra child process/daemon chạy ngoài container nếu có |
| Container metadata và writable layer | Container vẫn tồn tại ở trạng thái stopped | Container và writable layer được xóa | Có, nếu container được tạo ngoài Compose |
| Compose network do project tạo | Thường vẫn tồn tại khi chỉ stop service | `compose down` xóa network project được quản lý | Có, nếu là external/shared network |
| Named volume | Vẫn tồn tại | Mặc định vẫn tồn tại sau `compose down` | Chỉ xóa khi dữ liệu không cần giữ và xác định đúng owner |
| Anonymous volume | Có thể còn sau khi container dừng/xóa | Có thể còn tùy lệnh và tùy chọn | Cần kiểm tra rõ, đặc biệt khi dùng `down -v` hoặc `--renew-anon-volumes` |
| Bind mount | Thư mục/file vẫn nằm trên host | Dữ liệu host không bị xóa theo container | Có thể cần xóa file lab trong đúng thư mục đã tạo |
| Image | Vẫn nằm trong image store | Không tự mất chỉ vì container bị xóa | Có thể xóa nếu không dùng bởi container khác và không cần giữ |
| Build cache | Vẫn được builder quản lý | Không tự mất khi xóa container | Có thể prune theo builder và retention policy |
| Port mapping | Không còn được publish khi container dừng | Binding được giải phóng sau khi container dừng/xóa | Kiểm tra listener khác trên host |
| Docker network endpoint | Endpoint ngừng hoạt động khi container disconnect | Endpoint được gỡ cùng container | Network có thể còn nếu vẫn được project/endpoint khác dùng |

Điểm quan trọng là phân biệt **container stopped**, **container removed** và **persistent data removed**. Ba trạng thái này không đồng nghĩa.

## 3. Xác định ownership trước khi xóa

Trước khi cleanup, xác định project hoặc lab sở hữu tài nguyên. Tránh xóa dựa trên tên chung như `db`, `redis`, `backend` hoặc chỉ vì một network/volume hiện không có container đang sử dụng.

### 3.1. Dùng Compose project name

Compose gắn label cho tài nguyên do project quản lý. Có thể xem container và project:

```bash
docker compose ps -a
docker ps -a --filter label=com.docker.compose.project=orders-lab
```

Thay `orders-lab` bằng project name đã dùng lúc khởi chạy. Nếu dùng `-p`, `COMPOSE_PROJECT_NAME` hoặc thư mục khác, project name có thể khác tên folder.

Xem label của container:

```bash
docker inspect orders-api --format '{{json .Config.Labels}}'
```

Các label Compose thường giúp xác định project, service và working directory. Không giả định mọi tài nguyên Docker đều có label Compose; tài nguyên tạo bằng `docker run` hoặc script riêng có thể không có.

### 3.2. Gắn nhãn tài nguyên cho lab

Với container tạo trực tiếp, dùng label rõ ràng:

```bash
docker run -d \
  --name cleanup-lab-web \
  --label purpose=training-lab \
  --label lab=container-basics-01 \
  nginx:alpine
```

Label hỗ trợ kiểm kê và lọc tài nguyên:

```bash
docker ps -a --filter label=lab=container-basics-01
```

Với network/volume, có thể dùng label khi tạo nếu driver/API hỗ trợ. Ghi lại tên tài nguyên trong hướng dẫn lab để cleanup không cần đoán.

### 3.3. Ghi lại tài nguyên lúc bắt đầu

Một checklist hoặc log bắt đầu lab nên lưu:

- Compose project name.
- Container names/IDs.
- Network names.
- Named/anonymous volume names và mục đích.
- Image references/digests được build hoặc pull.
- Host ports được publish.
- Thư mục bind mount và output cần giữ.
- Process/service nền được khởi chạy ngoài Docker.

Ghi nhận ban đầu giúp phân biệt tài nguyên do lab tạo với tài nguyên có trước trên máy.

## 4. Dừng workload theo thứ tự an toàn

Trước khi xóa container, dừng ứng dụng và worker có trật tự để tránh mất dữ liệu đang ghi.

Một trình tự phổ biến:

1. Ngừng gửi request hoặc message mới đến lab service.
2. Dừng scheduler, producer hoặc job tạo thêm công việc.
3. Chờ worker hoàn tất hoặc trả message về queue theo yêu cầu bài lab.
4. Flush dữ liệu và đóng kết nối ứng dụng.
5. Dừng database/cache/broker sau khi client đã ngừng ghi.
6. Dừng các container còn lại.

Docker gửi tín hiệu dừng đến process chính và chờ grace period. Ví dụ:

```bash
docker stop --time 20 cleanup-lab-web
```

Nếu ứng dụng xử lý SIGTERM đúng cách, nó có thể drain request và đóng tài nguyên trước khi runtime buộc kết thúc. Nếu container không dừng trong thời gian chờ, Docker có thể gửi SIGKILL. Tăng timeout không thay thế logic graceful shutdown trong ứng dụng.

Với Compose:

```bash
docker compose stop
```

Lệnh này dừng service container nhưng giữ container, network và volume để có thể khởi động lại. Khi đã xác nhận lab kết thúc và muốn xóa container/network do project quản lý, dùng `docker compose down` ở bước tiếp theo.

## 5. Thu hồi container và network bằng Docker Compose

Nếu lab được chạy bằng Compose, ưu tiên cleanup theo đúng project file và project name:

```bash
docker compose ps -a
docker compose down --remove-orphans
```

`docker compose down` dừng và xóa container thuộc project, cùng network do Compose tạo cho project. `--remove-orphans` xóa container thuộc cùng project nhưng không còn được định nghĩa trong Compose model hiện tại.

Lệnh cần chạy từ đúng thư mục Compose hoặc cung cấp `-f` và `-p` rõ ràng:

```bash
docker compose -f ./compose.yaml -p orders-lab down --remove-orphans
```

Trước khi chạy, xác minh file và project name đúng lab cần kết thúc. Không chạy `down` trong một thư mục không rõ project vì Compose có thể chọn project khác.

### 5.1. `down` không xóa mọi loại tài nguyên

Mặc định, `docker compose down`:

- Dừng và xóa container của service trong project.
- Xóa network do Compose quản lý cho project, gồm default network.
- Giữ named volume.
- Giữ image.
- Không xóa external network hoặc external volume.
- Không xóa dữ liệu trong bind mount trên host.

Đây là hành vi hữu ích khi dữ liệu cần được giữ lại để tiếp tục lab hoặc kiểm tra sau buổi học.

### 5.2. Xóa volume chỉ khi đã xác nhận dữ liệu không cần giữ

```bash
docker compose down -v
```

Tùy chọn `-v` yêu cầu Compose xóa named volume được khai báo trong project và anonymous volume gắn với container. External volume không bị xóa. Lệnh này có thể xóa database data và upload; chỉ dùng khi volume thuộc lab tạm, dữ liệu có thể bỏ và đúng project đã được xác nhận.

Nếu muốn giữ database để buổi học tiếp theo tiếp tục, chạy `docker compose down` không có `-v`. Ghi lại tên volume được giữ để người học biết dữ liệu vẫn còn.

### 5.3. External network và volume

Compose không xóa tài nguyên được khai báo `external: true` vì chúng nằm ngoài vòng đời project. Nếu lab tạo external resource riêng, cần cleanup bằng lệnh tương ứng sau khi xác nhận không còn project khác sử dụng.

Không xóa shared network hoặc volume chỉ vì lab hiện tại đã kết thúc. Một tài nguyên external có thể được nhiều project dùng chung.

## 6. Thu hồi container tạo bằng Docker CLI

Nếu container được tạo bằng `docker run`, liệt kê trước:

```bash
docker ps -a --filter label=lab=container-basics-01
```

Sau khi xác nhận đúng container:

```bash
docker stop cleanup-lab-web
docker rm cleanup-lab-web
```

Nếu container đã dừng, `docker rm` có thể xóa trực tiếp. Với nhiều container, dùng danh sách ID đã kiểm tra thay vì một lệnh xóa rộng.

Có thể lọc theo label để dừng/xóa đúng nhóm:

```bash
docker stop $(docker ps -q --filter label=lab=container-basics-01)
docker rm $(docker ps -aq --filter label=lab=container-basics-01)
```

Các lệnh command substitution trên phù hợp shell Unix-like khi danh sách có thể rỗng cần được xử lý cẩn thận. Trong PowerShell, nên lấy danh sách rõ ràng rồi kiểm tra trước khi gọi `docker stop`/`docker rm`, ví dụ:

```powershell
$ids = docker ps -aq --filter "label=lab=container-basics-01"
if ($ids) {
  docker rm -f $ids
}
```

`docker rm -f` gửi tín hiệu kill và xóa container ngay sau đó; chỉ dùng khi đã chấp nhận bỏ qua graceful shutdown hoặc container không còn chạy. Với ứng dụng có dữ liệu, ưu tiên stop bình thường trước.

## 7. Xử lý volume và bind mount

Volume là phần dễ gây mất dữ liệu nhất trong cleanup.

### 7.1. Liệt kê và inspect volume

```bash
docker volume ls
docker volume inspect orders-lab_db-data
```

Kiểm tra:

- Tên volume và driver.
- Label/project nếu có.
- Mountpoint do Docker quản lý.
- Container nào đang gắn volume.
- Dữ liệu có cần giữ cho bài học hoặc lần chạy sau không.

Không truy cập trực tiếp hoặc chỉnh sửa file trong Docker Desktop VM storage nếu không có hướng dẫn phù hợp. Dùng ứng dụng hoặc container helper để backup/export dữ liệu.

### 7.2. Xóa một named volume cụ thể

Chỉ sau khi xác nhận volume thuộc lab và dữ liệu không cần giữ:

```bash
docker volume rm orders-lab_cache
```

Nếu volume đang được container sử dụng, Docker sẽ từ chối xóa. Không tìm cách cưỡng ép xóa khi còn workload phụ thuộc; xác định container đang dùng và dừng đúng project trước.

### 7.3. Bind mount không được Docker tự xóa

Ví dụ:

```yaml
volumes:
  - ./lab-output:/output
```

Thư mục `lab-output` là thư mục trên host. `docker compose down` không xóa nội dung của nó. Nếu cần thu hồi, chỉ xóa đúng thư mục output do lab tạo sau khi kiểm tra không chứa kết quả cần nộp hoặc dữ liệu người dùng.

Không xóa thư mục source repository chỉ vì nó từng được bind mount vào container.

### 7.4. Anonymous volume

Anonymous volume thường có tên khó nhớ và có thể tồn tại sau khi container bị xóa. Dùng `docker inspect` để xem mounts của container trước khi xóa. Nếu cần giữ dữ liệu, copy/export trước. Nếu chỉ là dữ liệu tạm và đã xác định đúng ownership, có thể xóa volume cụ thể hoặc dùng `compose down -v` trong đúng project.

## 8. Thu hồi image và build cache

Image và build cache có thể chiếm nhiều dung lượng, nhưng có thể được dùng chung giữa nhiều container hoặc project.

### 8.1. Xem image trước khi xóa

```bash
docker image ls
docker image inspect registry.example.com/lab/orders-api:1.0
```

Image được tham chiếu bởi container đang tồn tại có thể chưa xóa được. Một image local có thể được dùng bởi lab khác hoặc cần giữ để rollback.

### 8.2. Xóa image cụ thể

```bash
docker image rm registry.example.com/lab/orders-api:1.0
```

Chỉ xóa image thuộc lab khi đã xác nhận không cần giữ và không được container khác tham chiếu. Nếu layer được chia sẻ bởi image khác, xóa một image không nhất thiết giải phóng toàn bộ dung lượng layer.

### 8.3. Xem và thu hồi build cache

```bash
docker builder du
docker builder prune
```

`docker builder prune` xóa cache không còn được sử dụng theo chính sách builder. Cache giúp tăng tốc lần build sau, vì vậy không nhất thiết phải xóa sau mọi lab. Nếu máy dùng chung hoặc builder phục vụ nhiều project, xem dung lượng và retention trước.

Buildx có thể quản lý builder/cache riêng. Kiểm tra builder hiện tại và dung lượng trước khi prune; cache của builder khác có thể không bị ảnh hưởng bởi lệnh chạy trên builder hiện tại.

## 9. Dùng prune có phạm vi và hiểu rõ tác động

Docker cung cấp các lệnh prune tiện lợi, nhưng phạm vi thường rộng hơn một Compose project.

| Lệnh | Phạm vi chính | Điều cần chú ý |
|---|---|---|
| `docker container prune` | Tất cả container đã dừng trên Docker Engine | Có thể xóa container stopped của project khác |
| `docker network prune` | Network không được container sử dụng | Có thể xóa network không có endpoint nhưng được dự định dùng sau |
| `docker image prune` | Image dangling | Có thể giữ image chưa dùng nhưng còn tag |
| `docker image prune -a` | Image không được container nào tham chiếu | Có thể xóa image cần cho lần chạy sau/rollback |
| `docker volume prune` | Volume không được container sử dụng theo quy tắc Engine | Rủi ro mất dữ liệu trong volume không gắn container |
| `docker system prune` | Container stopped, network không dùng, dangling image và build cache | Phạm vi nhiều loại tài nguyên, không giới hạn một project |
| `docker system prune -a` | Mở rộng image prune sang image không được container dùng | Có thể phải pull/build lại nhiều image |
| `docker system prune --volumes` | Thêm anonymous volume không được container dùng theo hành vi Engine | Có nguy cơ xóa dữ liệu tạm hoặc volume không còn gắn container |

Không chạy các lệnh prune rộng như bước mặc định sau mỗi lab trên máy dùng chung. Trước tiên, kiểm kê tài nguyên cụ thể và dùng `rm`/`volume rm` theo tên đã xác nhận. Nếu cần prune, đọc prompt xác nhận và kiểm tra Docker context đang trỏ đến Engine nào.

### 9.1. `docker system df` để xem dung lượng

```bash
docker system df
docker system df -v
```

Output cho biết dung lượng image, container, local volumes và build cache, cùng phần có thể reclaim theo cách Docker tính toán. `RECLAIMABLE` không đồng nghĩa mọi byte có thể được thu hồi ngay bởi filesystem host; layer dùng chung hoặc storage backend có thể ảnh hưởng kết quả.

### 9.2. Không có dry-run chung cho mọi prune

Không giả định lệnh prune có chế độ dry-run. Hãy dùng `docker ps -a`, `docker network ls`, `docker volume ls`, `docker image ls` và inspect để xem đối tượng trước. Nếu prompt xác nhận liệt kê số lượng/dung lượng sẽ xóa, đọc kỹ trước khi đồng ý.

## 10. Xác nhận port và process đã được giải phóng

Container dừng sẽ ngừng publish port mapping của nó, nhưng một process khác trên host có thể vẫn giữ cùng port. Cần kiểm tra từ host.

### 10.1. Kiểm tra Docker port mapping

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port cleanup-lab-web
```

Nếu container đã bị xóa, `docker port` sẽ không còn tìm thấy container đó. Kiểm tra danh sách container còn publish host port đã dùng trong lab.

### 10.2. Kiểm tra Linux host

```bash
sudo ss -ltnp
sudo ss -lunp
```

Kiểm tra riêng port lab, ví dụ TCP 18080:

```bash
sudo ss -ltnp 'sport = :18080'
```

Nếu vẫn có listener, xác định process/PID trước khi xử lý. Có thể đó là service host khác và không liên quan đến lab.

### 10.3. Kiểm tra Windows host

Trong PowerShell:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 18080 -ErrorAction SilentlyContinue
Get-NetUDPEndpoint -LocalPort 18080 -ErrorAction SilentlyContinue
```

Nếu Docker Desktop dùng WSL2/VM, port forwarding có thể đi qua thành phần Desktop. Kết hợp kiểm tra Docker mapping, listener Windows và trạng thái Docker Desktop/WSL.

### 10.4. Kiểm tra process còn chạy

```bash
docker ps
docker top cleanup-lab-web
```

`docker top` chỉ dùng được khi container còn tồn tại. Sau khi container bị xóa, kiểm tra process host đã khởi chạy riêng bởi script/lab, như dev server, tunnel, proxy hoặc helper. Không kill process chỉ dựa trên tên hoặc port mà chưa xác định owner.

## 11. Xác nhận CPU, RAM và storage đã được trả lại

### 11.1. Container state

```bash
docker ps -a
docker stats --no-stream
```

Container đã xóa không còn xuất hiện trong danh sách. `docker stats` cho thấy mức sử dụng của container còn chạy; không có container lab trong output là một dấu hiệu, nhưng vẫn cần kiểm tra process ngoài Docker.

### 11.2. Storage của Docker

```bash
docker system df -v
docker volume ls
docker image ls
docker builder du
```

So sánh trước và sau lab nếu có baseline. Kiểm tra volume nào được giữ, image nào được xóa và cache có được prune theo mục tiêu hay không.

### 11.3. Disk của host và Docker Desktop

Trên Linux, kiểm tra:

```bash
df -h
du -sh ./lab-output
```

Trên Windows:

```powershell
Get-PSDrive -PSProvider FileSystem
```

Trên macOS:

```bash
df -h
```

Với Docker Desktop, Docker Engine lưu dữ liệu trong disk image của VM. Xóa image/container/volume có thể làm dung lượng khả dụng bên trong Docker tăng lên, nhưng file disk image trên host không nhất thiết giảm kích thước ngay. Cơ chế sparse disk, compaction và vị trí lưu trữ phụ thuộc nền tảng/phiên bản. Không xóa thủ công disk image hoặc thư mục nội bộ của Docker Desktop để cố thu hồi dung lượng.

### 11.4. CPU và RAM của VM

Khi container dừng/xóa, process và phần lớn memory của nó được trả lại cho kernel/VM. Docker Desktop VM vẫn có thể giữ một phần memory/disk allocation cho cache hoặc runtime. Vì vậy, số liệu RAM host không nhất thiết giảm đúng bằng memory usage cuối cùng của container. Xác nhận container/process đã dừng và quan sát tài nguyên theo cơ chế quản lý của Desktop.

## 12. Thu hồi tài nguyên trong môi trường Docker Desktop

Docker Desktop có thêm lớp Linux VM/WSL2 nên cần xác minh cả Docker Engine state và host integration.

Quy trình kiểm tra:

1. Chạy `docker compose down` cho đúng project.
2. Kiểm tra `docker ps -a`, `docker network ls`, `docker volume ls`.
3. Kiểm tra port listener trên Windows/macOS.
4. Kiểm tra process dev server hoặc terminal task còn chạy trên host/WSL.
5. Dùng `docker system df` để xác định image/cache/volume còn lại.
6. Nếu cần dừng WSL distribution hoặc VM, chỉ làm khi xác nhận không có workload khác đang dùng.

Trên Windows, `wsl --list --running` có thể giúp kiểm tra distribution còn hoạt động. Không chạy `wsl --shutdown` như một bước cleanup mặc định nếu các project khác hoặc dịch vụ Docker Desktop còn cần WSL.

Trên macOS, thoát Docker Desktop hoặc dừng VM chỉ khi tất cả container/project cần thiết đã kết thúc. Đóng giao diện terminal không bảo đảm process nền đã dừng.

## 13. Giữ lại kết quả học tập trước khi cleanup

Trước khi xóa resource, phân loại dữ liệu:

| Dữ liệu | Quyết định thường gặp | Cách bảo toàn |
|---|---|---|
| Source code đã sửa | Giữ | Commit hoặc lưu patch theo workflow |
| Test report/log cần nộp | Giữ | Copy/export vào thư mục output của bài |
| Database state dùng cho buổi tiếp theo | Giữ | Named volume hoặc backup nhất quán |
| Database tạm tạo trong lab một lần | Xóa sau khi xác nhận | `compose down -v` đúng project hoặc xóa volume cụ thể |
| Container writable layer | Thường thu hồi | Copy file cần thiết ra ngoài trước khi xóa |
| Image được dùng lại ở bài sau | Giữ | Ghi tag/digest và không prune |
| Build cache | Tùy dung lượng và nhu cầu | Giữ cache có giá trị hoặc prune có chọn lọc |
| Bind mount source directory | Giữ | Không xóa repository; chỉ dọn file output tạm đã xác định |

Nếu cần lưu log, lấy log trước khi xóa container:

```bash
docker logs --timestamps cleanup-lab-web > ./lab-output/container.log
```

Đường dẫn output cần nằm trong thư mục đã chuẩn bị và được phép ghi. Không lưu secret, token hoặc dữ liệu cá nhân trong log được nộp.

## 14. Quy trình cleanup mẫu cho một Compose lab

Giả sử lab có `api`, `db`, network mặc định và named volume `db-data`. Mục tiêu là xóa container/network nhưng giữ database để buổi học tiếp theo tiếp tục.

### Bước 1: Kiểm kê

```bash
docker compose -p orders-lab ps -a
docker network ls
docker volume ls
docker system df
```

Ghi nhận container, network và volume thuộc `orders-lab`. Xác định volume nào cần giữ.

### Bước 2: Lưu kết quả cần nộp

```bash
mkdir -p ./lab-output
docker compose -p orders-lab logs --timestamps > ./lab-output/compose.log
```

Nếu có test report hoặc file output trong container, copy ra thư mục được chỉ định trước khi xóa.

### Bước 3: Dừng và xóa project container/network

```bash
docker compose -p orders-lab down --remove-orphans
```

Không thêm `-v` vì `db-data` cần được giữ lại.

### Bước 4: Xác minh volume và container

```bash
docker compose -p orders-lab ps -a
docker volume inspect orders-lab_db-data
docker network ls
```

Xác nhận container project đã biến mất, network project không còn nếu nó do Compose quản lý và volume `orders-lab_db-data` vẫn tồn tại.

### Bước 5: Ghi nhận trạng thái

Ghi rõ: container/network đã thu hồi; database volume được giữ có chủ đích; image và build cache được giữ để tái sử dụng. Không tuyên bố mọi tài nguyên đã bị xóa nếu còn volume/image cần giữ.

## 15. Quy trình cleanup mẫu cho lab dùng một lần

Nếu toàn bộ dữ liệu là tạm và không cần giữ:

```bash
docker compose -p disposable-lab ps -a
docker compose -p disposable-lab down --remove-orphans -v
```

Sau đó kiểm tra:

```bash
docker ps -a --filter label=com.docker.compose.project=disposable-lab
docker network ls
docker volume ls
```

Lệnh `down -v` chỉ xóa volume do Compose project quản lý theo quy tắc của Compose; nó không xóa external volume, bind mount folder hoặc mọi image/cache. Nếu cần xóa image do lab tạo, inspect và xóa image cụ thể sau khi xác định không có container/project khác dùng.

## 16. Bằng chứng xác nhận cleanup

Một bài thực hành nên kết thúc bằng một cleanup record ngắn, gồm:

| Hạng mục | Bằng chứng |
|---|---|
| Container | `docker ps -a` không còn container thuộc project/label lab |
| Network | Network tạm đã được xóa hoặc ghi rõ network shared được giữ |
| Volume | Volume đã xóa hoặc được ghi nhận giữ lại có chủ đích |
| Image | Image tạm đã xóa hoặc giữ lại để tái sử dụng/rollback |
| Build cache | Dung lượng trước/sau hoặc quyết định giữ cache |
| Host port | Không còn Docker mapping của lab; listener khác được xác định rõ |
| Process | Không còn process lab ngoài Docker |
| Storage | `docker system df` và dung lượng output/host được ghi nhận |
| Kết quả học tập | Log/report/source đã lưu đúng nơi |

Ví dụ cleanup record:

```text
Lab: container-basics-01
Compose project: orders-lab
Containers: removed
Project network: removed
Database volume: retained for next exercise
Temporary output: exported to ./lab-output
Images: retained for reuse
Build cache: retained
Published port 18080: released by lab container
Host processes: no remaining lab process found
Verification: docker ps/network/volume/system df checked
```

Record phải phản ánh đúng kết quả kiểm tra thực tế. Không đánh dấu “all resources removed” khi vẫn còn volume/image/cache được giữ lại.

## 17. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `docker compose down` xong vẫn thấy volume | Compose mặc định giữ named volume | Inspect volume và quyết định giữ/xóa có chủ đích |
| Container stopped vẫn xuất hiện trong `docker ps -a` | Stop không xóa container | Xóa đúng container bằng `compose down` hoặc `docker rm` |
| Port vẫn đang được sử dụng | Process host hoặc container khác giữ listener | Kiểm tra `docker ps` và `ss`/PowerShell listener trước khi xử lý |
| Network vẫn tồn tại | Network external/shared hoặc còn endpoint | Inspect network, label và container attachment |
| Volume không thể xóa | Còn container đang gắn volume | Xác định container owner, dừng đúng workload rồi thử lại |
| Disk host không giảm sau khi xóa image | Layer dùng chung, cache hoặc Docker Desktop disk image chưa compact | Xem `docker system df`; kiểm tra cơ chế disk reclaim của Desktop |
| CPU/RAM host vẫn cao | Process ngoài Docker, WSL/VM hoặc service khác còn chạy | Kiểm tra host process và các workload còn lại |
| `docker system prune` xóa nhiều hơn dự kiến | Lệnh áp dụng cho toàn Docker Engine, không giới hạn Compose project | Kiểm kê trước, tránh prune rộng trên host dùng chung |
| Log cần nộp biến mất sau `rm` | Chưa export log/output trước khi xóa | Thu thập log và artifact trước cleanup |
| Dữ liệu database mất sau `down -v` | Named volume đã bị xóa theo yêu cầu `-v` | Restore từ backup nếu có; lần sau phân loại volume trước cleanup |
| WSL vẫn chạy sau lab | Distribution hoặc Docker Desktop còn workload khác | Xác minh workload trước khi shutdown WSL/VM |

## 18. Checklist kết thúc bài thực hành

**Trước khi cleanup**

- Xác định đúng Compose project hoặc lab label.
- Liệt kê container, network, volume, image, port và process liên quan.
- Xác định dữ liệu cần giữ và dữ liệu có thể xóa.
- Export log, test report và file output cần nộp.
- Kiểm tra có project khác dùng chung network/volume/image không.

**Trong cleanup**

- Dừng producer/worker và drain workload.
- Dừng container với grace period phù hợp.
- Xóa container và network đúng project.
- Chỉ xóa volume sau khi xác nhận dữ liệu không cần giữ.
- Xóa image/cache có chọn lọc theo ownership và retention.
- Không dùng prune toàn Engine như mặc định trên máy dùng chung.

**Sau cleanup**

- Kiểm tra `docker ps -a` và Compose project.
- Kiểm tra network/volume/image còn lại và lý do giữ.
- Xác minh host port không còn bị lab chiếm.
- Xác minh process lab ngoài Docker đã dừng.
- Kiểm tra Docker disk usage và tài nguyên host.
- Ghi cleanup record và lưu artifact học tập.

## 19. Nguyên tắc vận hành

- Mỗi lab nên có project name, label và quy ước tên tài nguyên rõ ràng.
- Kiểm kê và xác định ownership trước khi xóa.
- Dừng ứng dụng theo thứ tự, ưu tiên graceful shutdown.
- Dùng `docker compose down` để thu hồi container/network của đúng project.
- Hiểu rõ `down -v` có thể xóa dữ liệu volume.
- Phân biệt named volume, anonymous volume và bind mount.
- Xóa image và build cache theo nhu cầu; cân nhắc layer dùng chung và khả năng tái sử dụng.
- Dùng prune rộng chỉ khi đã kiểm kê toàn Docker Engine và có chủ đích.
- Xác minh port, process, network, volume, disk, CPU và RAM sau cleanup.
- Giữ log/output cần nộp trước khi xóa container.
- Ghi rõ tài nguyên đã thu hồi và tài nguyên được giữ lại.

## 20. Kết luận

Kết thúc một bài thực hành container cần một quy trình có thể lặp lại: kiểm kê và xác định ownership, phân loại dữ liệu, dừng workload có kiểm soát, thu hồi container/network, quyết định rõ với volume/image/cache, rồi xác minh process, port và storage. `docker compose down` là điểm bắt đầu phù hợp cho tài nguyên do một Compose project quản lý; `down -v` chỉ dùng khi đã xác nhận dữ liệu volume có thể xóa. Các lệnh prune áp dụng phạm vi rộng và cần được cân nhắc trên host dùng chung.

Việc cleanup chỉ được coi là hoàn tất khi có bằng chứng cho thấy tài nguyên tạm đã được thu hồi theo mục tiêu, dữ liệu cần giữ vẫn an toàn và không còn process/port lab ngoài dự kiến. Ghi cleanup record giúp người học chứng minh trạng thái môi trường, dễ tiếp tục buổi lab sau và tránh ảnh hưởng đến project khác.
