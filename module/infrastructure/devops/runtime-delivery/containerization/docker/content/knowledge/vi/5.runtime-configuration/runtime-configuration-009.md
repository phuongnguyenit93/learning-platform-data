# Kiểm tra cấu hình đã áp dụng bằng docker inspect

Khi một container chạy không đúng mong đợi, câu hỏi đầu tiên thường là: **Docker Engine thực sự đang quản lý container đó với cấu hình gì?** File Compose, Dockerfile hoặc lệnh `docker run` thể hiện cấu hình dự định; trong khi `docker inspect` trả về metadata mà Docker daemon đang lưu về đối tượng đã tạo. Nhờ vậy, người vận hành có thể kiểm tra biến môi trường, image, lệnh khởi chạy, giới hạn CPU/RAM, ánh xạ cổng, mạng, mount, quyền bảo mật, restart policy và trạng thái container.

Bài này thuộc chương **Cấu hình chạy** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Đây là một kỹ năng nền tảng để đối chiếu yêu cầu cấu hình runtime với thực tế, hỗ trợ vận hành Docker Engine, Dockerfile, BuildKit, Compose, network, volume, kiểm soát tài nguyên và điều tra lỗi triển khai. Cần nhớ rằng **`inspect` cho biết cấu hình và trạng thái theo góc nhìn Docker Engine tại thời điểm truy vấn**; với một số thuộc tính, muốn khẳng định hiệu lực thực tế còn phải kiểm tra bên trong tiến trình, host, cgroup hoặc đường truyền mạng.

## 1. `docker inspect` dùng để làm gì?

Lệnh cơ bản:

```bash
docker inspect TEN_HOAC_ID_CONTAINER
```

Theo mặc định, CLI trả về **mảng JSON** gồm thông tin chi tiết về một hoặc nhiều đối tượng Docker. Đối tượng có thể là container, image, network, volume và một số kiểu khác. Nếu tên trùng giữa các kiểu, lựa chọn đối tượng có thể gây nhầm lẫn; khi đang kiểm tra cấu hình chạy, ưu tiên:

```bash
docker container inspect TEN_CONTAINER
# Hoặc chỉ rõ type khi dùng lệnh tổng quát:
docker inspect --type container TEN_CONTAINER
```

Lệnh `docker inspect` **đọc metadata** và không tự khởi động, dừng hay sửa container. Để dùng được, Docker CLI phải kết nối đến daemon mục tiêu với quyền phù hợp. Nếu Docker context đang trỏ đến host khác, thông tin bạn đọc là của **daemon tại host đó**, không nhất thiết là Docker Engine trên máy đang ngồi.

### 1.1. “Đã áp dụng” khác “đã khai báo” như thế nào?

| Nguồn thông tin | Nói lên điều gì? | Giới hạn cần hiểu |
| --- | --- | --- |
| `Dockerfile` | Cấu hình mặc định được đóng gói vào image: `ENV`, `WORKDIR`, `USER`, `CMD`, `ENTRYPOINT`, `EXPOSE`... | Tham số khi tạo container có thể ghi đè; Dockerfile không cho biết cấu hình host |
| `compose.yaml` / `docker compose config` | Cấu hình mong muốn sau khi Compose xử lý YAML, nội suy biến và hợp nhất file | Không chứng minh container đang tồn tại được tái tạo theo cấu hình mới |
| `docker run ...` | Các tùy chọn gửi đến daemon khi tạo container | Lệnh thực tế có thể khác lệnh trong tài liệu hoặc script hiện tại |
| `docker container inspect` | Metadata container mà daemon ghi nhận: cấu hình tạo/chạy, mount, network, trạng thái | Không phải bằng chứng đầy đủ về hiệu lực kernel, ứng dụng hoặc hệ thống bên ngoài |
| `docker exec`, kiểm tra host/cgroup, probe mạng | Quan sát tiến trình và kết quả hoạt động đang diễn ra | Cần chọn phép kiểm tra theo vấn đề, quyền và thời điểm |

Ví dụ: một nhóm sửa `mem_limit` trong Compose nhưng chưa chạy lại bước triển khai. File YAML thể hiện giá trị mới; container cũ có thể vẫn giữ cấu hình ban đầu. Kiểm tra `docker inspect` cho container đang chạy sẽ giúp phát hiện khác biệt này.

## 2. Những nhóm trường JSON quan trọng

Một kết quả inspect container có thể dài hàng trăm dòng. Bảng sau là bản đồ để tìm đúng nơi thay vì đọc tuần tự toàn bộ JSON.

| Trường hoặc nhóm trường | Nội dung thường gặp | Dùng để xác minh |
| --- | --- | --- |
| `.Id`, `.Name`, `.Created` | ID, tên và thời điểm tạo container | Đúng instance, có tái tạo sau triển khai hay chưa |
| `.Image` | ID image mà container tham chiếu | Artifact thực tế dùng để tạo container |
| `.Config.Image` | Chuỗi tên/tag image được ghi khi tạo | Nguồn tham chiếu dự định, có thể là tag thay đổi theo thời gian |
| `.Config.Env` | Danh sách biến môi trường lúc tạo container | Giá trị khởi tạo, thiếu biến hoặc ghi đè sai |
| `.Config.Entrypoint`, `.Config.Cmd`, `.Config.WorkingDir`, `.Config.User` | Cấu hình tiến trình và user mặc định | Lệnh khởi chạy, thư mục làm việc, quyền user |
| `.Config.Labels` | Metadata do công cụ hoặc người dùng gắn | Service Compose, phiên bản, nhãn vận hành |
| `.HostConfig` | Ràng buộc do host áp dụng: resource, restart, security, port bindings... | RAM, CPU, PID, quyền, chế độ root filesystem và policy |
| `.Mounts` | Các mount có hiệu lực theo góc nhìn daemon | Volume/bind/tmpfs, nguồn, đích và read-only |
| `.NetworkSettings` | Network, IP, gateway, cổng được xuất bản | Container đang nối vào mạng nào, port thực tế trên host |
| `.State` | Running, status, PID, exit code, thời gian, health, OOM | Vòng đời và trạng thái quan sát được |
| `.LogPath`, `.HostConfig.LogConfig` | Vị trí hoặc cấu hình logging tùy driver | Chẩn đoán cơ chế log; không thay thế `docker logs` |

Tên trường cụ thể có thể phụ thuộc phiên bản Docker Engine và loại đối tượng. Đừng lấy cấu trúc JSON của **image** rồi áp dụng y nguyên cho **container**: chẳng hạn image không có `.HostConfig` hoặc `.NetworkSettings` theo nghĩa của một container đã tạo.

### 2.1. Góc nhìn hình thành cấu hình

```mermaid
flowchart TD
    A["Image và metadata mặc định<br/>CMD, ENV, USER, EXPOSE"] --> C["Tạo container"]
    B["Tham số docker run<br/>hoặc mô hình Compose"] --> C
    C --> D["Docker Engine lưu metadata container"]
    D --> E["docker container inspect"]
    E --> F["Config: image, env, command, user"]
    E --> G["HostConfig: limits, restart, security, port"]
    E --> H["Mounts và NetworkSettings"]
    E --> I["State: lifecycle, health, exit"]
    G --> J["Kiểm chứng bổ sung ở host / kernel khi cần"]
    H --> J
    I --> J
```

Không nên hiểu sơ đồ là phép cộng cơ học của các trường. Docker còn áp dụng quy tắc mặc định, giá trị kế thừa từ image, cấu hình của daemon và cơ chế runtime. `inspect` cho thấy cấu hình mà daemon lưu cho đối tượng sau quá trình tạo hoặc cập nhật được hỗ trợ.

## 3. Thực hành tạo container có cấu hình dễ kiểm tra

Ví dụ dùng Docker Engine đang hoạt động, terminal Bash/WSL/Linux và quyền quản lý container. Các tên sau dành cho môi trường thực hành; hãy chọn tên khác nếu máy đã có container hoặc volume trùng tên.

### Bước 1. Tạo volume và chạy ứng dụng Nginx

```bash
docker volume create inspect-lab-data

docker run -d \
  --name inspect-lab \
  --restart unless-stopped \
  --memory 256m \
  --cpus 0.5 \
  --pids-limit 64 \
  --env APP_MODE=training \
  --label purpose=inspect-lab \
  --mount type=volume,source=inspect-lab-data,target=/data \
  -p 127.0.0.1:8088:80 \
  nginx:stable-alpine
```

Các tùy chọn được chọn để có thể tự kiểm tra:

- `--name inspect-lab`: tên container.
- `--restart unless-stopped`: policy tự khởi động lại theo quy tắc Docker.
- `--memory 256m`: hạn mức bộ nhớ kiểu hard limit do Docker yêu cầu.
- `--cpus 0.5`: giới hạn CPU tương đương nửa năng lực của một CPU logic theo cơ chế quota mà daemon/runtime cấu hình.
- `--pids-limit 64`: giới hạn số task/process theo chính sách pids controller.
- `--env APP_MODE=training`: biến môi trường truyền vào cấu hình container.
- `--label purpose=inspect-lab`: nhãn để nhận diện.
- `--mount ...`: gắn named volume vào `/data`.
- `-p 127.0.0.1:8088:80`: publish cổng 80/tcp của container ra cổng 8088 trên địa chỉ loopback IPv4 của host.
- `nginx:stable-alpine`: image được dùng tại thời điểm tạo; tag có thể được cập nhật ở registry trong tương lai.

Nếu hệ thống hỗ trợ đầy đủ giới hạn cgroup và cổng 8088 còn trống, Docker sẽ tạo container rồi in ID. Khi Nginx đã sẵn sàng, có thể thử:

```bash
docker ps --filter "name=inspect-lab"
curl -I http://127.0.0.1:8088
```

Cấu hình thực hành không yêu cầu `APP_MODE` có ý nghĩa đối với Nginx; mục đích của nó là minh họa giá trị lưu trong `.Config.Env`. Kết quả HTTP thành công chỉ cho thấy có dịch vụ phản hồi trên cổng đã publish, **không tự chứng minh mọi giới hạn tài nguyên đang được thực thi đúng**.

### Bước 2. Xác định đúng container và daemon

```bash
docker context show
docker container ls -a --filter "name=inspect-lab"
docker container inspect inspect-lab
```

Nếu sử dụng nhiều Docker context (local, rootless, SSH hoặc Docker Desktop), hãy xác nhận context trước. `docker container inspect` có thể đọc cấu hình của container đang chạy lẫn container đã dừng, miễn là container chưa bị xóa.

## 4. Trích xuất đúng trường bằng `--format`

In toàn bộ JSON rất hữu ích khi điều tra sâu, nhưng trong vận hành thường cần một vài trường. Docker hỗ trợ **Go template** với `--format` (viết tắt `-f`).

Cú pháp cơ bản:

```bash
docker container inspect --format '{{.Name}}' inspect-lab
docker container inspect --format '{{.State.Status}}' inspect-lab
docker container inspect --format '{{.Config.Image}}' inspect-lab
```

Trong shell kiểu Bash, **dấu nháy đơn** giữ nguyên cặp ngoặc `{{...}}` để Docker CLI xử lý. Nếu dùng PowerShell, CMD hoặc các shell khác, cách escape/quote có thể thay đổi; kiểm tra cú pháp phù hợp shell trước khi chuyển các lệnh này sang script đa nền tảng.

### 4.1. Các lệnh kiểm tra cấu hình cốt lõi

```bash
# Đúng container và image hay chưa?
docker container inspect -f 'Name={{.Name}} ImageID={{.Image}}' inspect-lab
docker container inspect -f 'ImageRef={{.Config.Image}}' inspect-lab

# Vòng đời
docker container inspect -f 'Status={{.State.Status}} Running={{.State.Running}}' inspect-lab

# Restart policy
docker container inspect -f 'Restart={{.HostConfig.RestartPolicy.Name}}' inspect-lab

# Hạn mức tài nguyên (đơn vị sẽ giải thích ở phần sau)
docker container inspect -f 'MemoryBytes={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' inspect-lab

# Nhãn do lệnh chạy đặt
docker container inspect -f 'Purpose={{index .Config.Labels "purpose"}}' inspect-lab

# Thông tin mount, network và cổng
docker container inspect -f '{{json .Mounts}}' inspect-lab
docker container inspect -f '{{json .NetworkSettings.Networks}}' inspect-lab
docker container inspect -f '{{json .NetworkSettings.Ports}}' inspect-lab
```

Hàm `json` giúp biểu diễn một map/slice thành JSON trong một dòng để dễ đọc hoặc chuyển tới công cụ xử lý tiếp theo. Hàm `index` truy cập key trong map, hữu ích cho label hoặc tên mạng có dấu chấm/gạch nối mà cú pháp truy cập bằng dấu chấm không phù hợp.

**Đọc đúng template trước khi tự động hóa:** nếu key không tồn tại, kết quả có thể rỗng, `<no value>` hoặc lỗi template tùy biểu thức. Không giả định một giá trị rỗng luôn có nghĩa là Docker đã áp dụng mặc định mong muốn.

### 4.2. Đọc JSON bằng công cụ phân tích thay vì dựa vào vị trí dòng

Trên máy có `jq`:

```bash
docker container inspect inspect-lab \
  | jq '.[0] | {name: .Name, image: .Image, state: .State.Status, memory: .HostConfig.Memory, mounts: .Mounts}'
```

Đầu ra của `docker container inspect` là mảng JSON; vì vậy `.[0]` chọn đối tượng đầu tiên trong ví dụ đang inspect một container. Với nhiều container, phải xử lý từng phần tử và gắn đúng tên/ID. Không đọc JSON bằng cách `grep` một từ rồi đoán cấu trúc, vì cùng tên field có thể xuất hiện ở nhiều vị trí khác nhau.

## 5. Kiểm tra cấu hình tiến trình và môi trường

Nhóm `.Config` phản ánh các thiết lập được lưu khi tạo container, gồm giá trị kế thừa từ image và giá trị ghi đè khi chạy.

| Trường | Cần hỏi điều gì? | Cách đối chiếu |
| --- | --- | --- |
| `.Config.Image` | Container được tạo từ tên image/tag nào? | So sánh với image tham chiếu trong pipeline hoặc Compose |
| `.Image` | ID image thực tế tại thời điểm container được tạo là gì? | So sánh image ID; tránh chỉ dựa vào tag mutable |
| `.Config.Entrypoint` | Chương trình chính nào được cấu hình? | So sánh Dockerfile và giá trị `--entrypoint` nếu dùng |
| `.Config.Cmd` | Đối số/lệnh mặc định hoặc phần bị ghi đè là gì? | So sánh command thực tế khi tạo container |
| `.Config.WorkingDir` | Working directory mặc định là đâu? | So sánh với `WORKDIR` và tham số `-w` |
| `.Config.User` | Docker cấu hình user nào cho tiến trình? | So sánh với `USER` và `--user`; xem UID/GID thực tế trong container |
| `.Config.Env` | Các biến môi trường được khai báo lúc tạo? | Đối chiếu danh sách khóa/giá trị dự kiến |
| `.Config.Labels` | Container thuộc service/stack/phát hành nào? | Kiểm tra label từ Compose/CI |

Ví dụ các lệnh tương đối an toàn khi in ra console:

```bash
docker container inspect -f 'User={{.Config.User}} WorkDir={{.Config.WorkingDir}}' inspect-lab
docker container inspect -f 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' inspect-lab
docker container inspect -f 'Purpose={{index .Config.Labels "purpose"}}' inspect-lab
```

Trong image Nginx, user có thể được cấu hình là chuỗi rỗng, mang nghĩa Docker sử dụng mặc định tương ứng (thường là root trong container), nhưng tiến trình Nginx worker có thể tự chuyển quyền sang user khác. Vì vậy, `.Config.User` **không chứng minh tất cả tiến trình đang chạy với đúng một UID**. Khi cần, kiểm tra thêm `docker top inspect-lab` hoặc quan sát từ trong container theo khả năng của image.

### 5.1. Biến môi trường có thể chứa bí mật

`.Config.Env` là mảng chuỗi dạng `KEY=VALUE`. Ví dụ `APP_MODE=training` sẽ xuất hiện trong cấu hình container. Bạn có thể đọc:

```bash
docker container inspect -f '{{range .Config.Env}}{{println .}}{{end}}' inspect-lab
```

**Không chạy cách in toàn bộ biến môi trường lên log CI, ticket hoặc kênh chat nếu container có secret.** Nhiều hệ thống đưa token, mật khẩu hoặc connection string qua environment; `docker inspect` có thể làm lộ giá trị đó. Khi cần xác minh chỉ một khóa không nhạy cảm, sử dụng công cụ lọc phù hợp và tránh công bố dữ liệu thô. Trong vận hành production, ưu tiên secret được cung cấp qua cơ chế thích hợp, kiểm soát người được xem metadata Docker API và kiểm tra quy tắc log/redaction.

Giá trị `.Config.Env` phản ánh **cấu hình environment được Docker lưu**, không nhất thiết là toàn bộ environment cuối cùng của mọi tiến trình: entrypoint hoặc ứng dụng có thể sửa, bỏ hoặc tạo thêm biến khi chạy. Docker không thể suy ra trạng thái biến riêng của từng process chỉ từ `inspect`.

## 6. Kiểm tra tài nguyên, restart policy và ràng buộc bảo mật

### 6.1. CPU, RAM và giới hạn PID

Với container thực hành:

```bash
docker container inspect -f \
  'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' \
  inspect-lab
```

Ý nghĩa các trường:

- `.HostConfig.Memory`: hard memory limit cấu hình bằng **byte**. Giá trị `256m` trong Docker CLI thường tương ứng `268435456` byte (256 MiB). `0` thường thể hiện không đặt hard limit qua trường này.
- `.HostConfig.NanoCpus`: chỉ số CPU quota theo đơn vị **một phần tỷ CPU**. `--cpus 0.5` thường được ghi thành `500000000`. Một số cấu hình dùng `CpuQuota`/`CpuPeriod`, `CpuShares` hoặc các cách điều khiển CPU khác; cần kiểm tra trường liên quan với kiểu cấu hình đã chọn.
- `.HostConfig.PidsLimit`: giới hạn task/process theo thiết lập của Docker. Giá trị âm, `0` hoặc `null` có thể mang ý nghĩa riêng tùy trường, phiên bản API và nền tảng; cần đối chiếu tài liệu thay vì coi một số là luôn “không giới hạn”.
- `.HostConfig.MemorySwap`: cấu hình giới hạn tổng memory + swap theo quy tắc Docker; không nên nhầm với số byte swap thuần túy.

Để kiểm tra các trường CPU khác:

```bash
docker container inspect -f \
  'CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} CpuShares={{.HostConfig.CpuShares}} MemorySwap={{.HostConfig.MemorySwap}}' \
  inspect-lab
```

`inspect` cho biết giá trị **daemon ghi nhận**, nhưng hiệu lực hard limit còn phụ thuộc môi trường hỗ trợ cgroups, quyền runtime và cấu hình host. Khi nghi ngờ cấu hình bị bỏ qua hoặc không được kernel thực thi, kiểm tra tài nguyên thực tế và cgroup trên host/VM cùng với sự kiện, log của daemon. `docker stats` cung cấp quan sát mức sử dụng, **không phải bản thay thế** cho giới hạn cấu hình.

### 6.2. Chính sách khởi động lại

```bash
docker container inspect -f '{{json .HostConfig.RestartPolicy}}' inspect-lab
docker container inspect -f 'RestartCount={{.RestartCount}}' inspect-lab
```

`unless-stopped` thường được ghi trong `.HostConfig.RestartPolicy.Name`. Thông tin `.RestartCount` giúp nhận ra container từng khởi động lại nhiều lần; nếu số lần tăng, kiểm tra `docker logs`, `docker events`, healthcheck và exit code. Restart policy **không đảm bảo ứng dụng đã sẵn sàng**, cũng không thay thế readiness/health probe.

### 6.3. User, quyền và root filesystem

Một số trường quan trọng:

```bash
docker container inspect -f 'Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' inspect-lab
docker container inspect -f 'CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}}' inspect-lab
docker container inspect -f 'SecurityOpt={{json .HostConfig.SecurityOpt}}' inspect-lab
```

- `Privileged` cho biết container có được tạo ở chế độ privileged theo cấu hình Docker không.
- `ReadonlyRootfs` phản ánh tùy chọn gắn root filesystem chỉ đọc. Một mount riêng vẫn có thể ghi được nếu cấu hình mount cho phép.
- `CapAdd`/`CapDrop` và `SecurityOpt` phản ánh một số điều chỉnh quyền/cơ chế bảo mật runtime.
- `User` trong `.Config` chỉ là user mặc định cho tiến trình; quyền thực tế còn phụ thuộc UID/GID, Linux capabilities, user namespace, host mount và chính sách của kernel.

**Không kết luận một container “an toàn” chỉ vì `Privileged=false`**. Kiểm tra khả năng truy cập socket Docker, mount nhạy cảm, namespace, user, capabilities, chính sách bảo mật và thiết lập môi trường tương ứng. Ngay cả `ReadonlyRootfs=true` cũng không có nghĩa volume, bind mount hoặc tmpfs đã được đặt read-only.

## 7. Kiểm tra mạng, port mapping và mount

### 7.1. `EXPOSE`, PortBindings và Ports khác nhau

Các trường dễ nhầm:

| Trường | Ý nghĩa | Ví dụ cần nhớ |
| --- | --- | --- |
| `.Config.ExposedPorts` | Các cổng được khai báo trong cấu hình image/container | Có `80/tcp` không có nghĩa host đã publish cổng |
| `.HostConfig.PortBindings` | Yêu cầu ánh xạ cổng từ container ra host khi tạo/chạy | `80/tcp` → `127.0.0.1:8088` |
| `.NetworkSettings.Ports` | Kết quả port mapping Docker Engine ghi nhận | Dùng kiểm tra cổng host được gán thực tế, đặc biệt khi `-p 0:80`/cổng động |
| `.NetworkSettings.Networks` | Các mạng container đang tham gia cùng địa chỉ và metadata | Tìm đúng network, IP, gateway và endpoint |

Ví dụ:

```bash
docker container inspect -f 'Exposed={{json .Config.ExposedPorts}}' inspect-lab
docker container inspect -f 'Bindings={{json .HostConfig.PortBindings}}' inspect-lab
docker container inspect -f 'Published={{json .NetworkSettings.Ports}}' inspect-lab
docker container inspect -f 'Networks={{json .NetworkSettings.Networks}}' inspect-lab
docker port inspect-lab
```

Trong bài thực hành, mục tiêu là một binding dạng `80/tcp` trên host `127.0.0.1:8088`. Nếu thấy `0.0.0.0` hoặc `::` trên các máy khác, phạm vi địa chỉ lắng nghe có thể khác dự kiến và phải xem thêm firewall, NAT, Docker Desktop và chính sách mạng. **Port mapping tồn tại không đảm bảo ứng dụng đang lắng nghe hoặc request từ bên ngoài đi qua được**; hãy kiểm tra tiến trình và kết nối thực tế.

Các địa chỉ IP trong `.NetworkSettings.Networks` cũng có thể thay đổi khi container bị tái tạo hoặc kết nối mạng thay đổi. Trong Compose, ứng dụng nên dùng tên service/DNS khi phù hợp thay vì đóng đinh một IP container.

### 7.2. Volume, bind mount và tmpfs

```bash
docker container inspect -f '{{json .Mounts}}' inspect-lab
docker container inspect -f 'Binds={{json .HostConfig.Binds}}' inspect-lab
docker volume inspect inspect-lab-data
```

Một phần tử trong `.Mounts` thường có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `Type` | `volume`, `bind`, `tmpfs` hoặc kiểu mount được hỗ trợ |
| `Name` | Tên volume khi áp dụng cho named volume |
| `Source` | Đường dẫn nguồn hoặc vị trí Docker quản lý, theo góc nhìn daemon |
| `Destination` | Đường dẫn được mount **bên trong container** |
| `RW` | Giá trị boolean cho biết mount có quyền ghi theo cấu hình hiện hành |
| `Propagation` | Thông tin mount propagation khi thích hợp |

Trong thực hành, sẽ thấy volume `inspect-lab-data` mount vào `/data`. `.HostConfig.Binds` thường phản ánh các khai báo theo cú pháp bind/`-v`; nó có thể rỗng khi mount được khai báo bằng `--mount`. Vì vậy, với câu hỏi **container hiện có những mount nào**, ưu tiên đọc `.Mounts`; khi cần tìm hiểu nguồn khai báo hoặc tùy chọn chi tiết, xem thêm `.HostConfig.Mounts` cùng các trường liên quan.

Một số tệp trong thư mục mount có thể bị volume che nội dung nền từ image. Dữ liệu ghi vào volume không nằm trong writable layer thông thường của container; khi container bị xóa, named volume có thể vẫn tồn tại. `docker inspect` giúp xác định đường dẫn lưu trữ, nhưng **không tự xác nhận dữ liệu đã được backup hay đồng bộ chính xác**.

### 7.3. Phân biệt read-only rootfs và read-only mount

Một container có thể dùng `--read-only` để hạn chế ghi vào root filesystem nhưng vẫn gắn một volume có thể ghi vào `/data`. Ngược lại, container có root filesystem mặc định có thể ghi nhưng một bind mount riêng đặt `readonly`.

Muốn kiểm chứng phải đọc **cả**:

```bash
docker container inspect -f 'RootFSReadOnly={{.HostConfig.ReadonlyRootfs}}' inspect-lab
docker container inspect -f '{{json .Mounts}}' inspect-lab
```

Sau đó, nếu cần kiểm tra quyền thực tế, thực hiện thử nghiệm an toàn tại đường dẫn dành riêng cho test. Không thử ghi dữ liệu lên đường dẫn chứa secret hoặc dữ liệu production.

## 8. Kiểm tra vòng đời, healthcheck và kết quả thực thi

Cấu hình đã lưu không đồng nghĩa container đang hoạt động ổn định. Nhóm `.State` là nơi bắt đầu điều tra.

```bash
docker container inspect -f \
  'Status={{.State.Status}} Running={{.State.Running}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' \
  inspect-lab

docker container inspect -f \
  'StartedAt={{.State.StartedAt}} FinishedAt={{.State.FinishedAt}}' \
  inspect-lab
```

- `Status`: thường là `created`, `running`, `exited`, `restarting` hoặc trạng thái tương ứng.
- `Running`: boolean cho biết container đang ở trạng thái chạy theo daemon.
- `ExitCode`: có ý nghĩa như kết quả lần chạy khi tiến trình chính đã kết thúc. **Đừng coi ExitCode bằng 0 trong khi container còn chạy là bằng chứng job thành công**.
- `OOMKilled`: daemon ghi nhận tình huống OOM kill nếu thuộc trường hợp được Docker theo dõi. Mã thoát `137` có thể do nhiều nguyên nhân, không đủ để khẳng định OOM.
- `StartedAt`/`FinishedAt`: hỗ trợ kiểm tra thời gian chạy và việc tái khởi động; giá trị “zero time” có thể xuất hiện nếu sự kiện chưa từng xảy ra.

Đọc healthcheck mà không giả định image có cấu hình health:

```bash
docker container inspect -f \
  '{{if .State.Health}}Health={{.State.Health.Status}}{{else}}Health=not-configured{{end}}' \
  inspect-lab
```

Một container có thể `running` nhưng health là `unhealthy`; ngược lại, `docker inspect` không tự kiểm thử HTTP hoặc database readiness. Muốn biết vì sao ứng dụng lỗi, đối chiếu `docker logs`, healthcheck output, sự kiện và phép thử dịch vụ. Healthcheck chỉ có khi image/container được cấu hình tương ứng.

## 9. Đối chiếu cấu hình Compose với container thực tế

Trong môi trường triển khai nhiều service, Compose là nguồn cấu hình dự định, còn container do Docker Engine tạo là đối tượng cần xác minh.

Ví dụ `compose.yaml` tối giản:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8090:80"
    environment:
      APP_MODE: "compose-demo"
    restart: unless-stopped
    mem_limit: 256m
    pids_limit: 64
    labels:
      team: "platform"
```

Sau khi khởi chạy bằng `docker compose up -d` ở thư mục chứa cấu hình, kiểm tra:

```bash
docker compose config
docker compose ps
docker compose ps -q web
```

`docker compose config` cho biết mô hình cấu hình Compose đã xử lý. `docker compose ps -q web` thường in container ID của service `web`; nếu scale nhiều replica, có thể có nhiều ID. Để kiểm tra từng container, chuyển ID cụ thể vào lệnh inspect:

```bash
container_id=$(docker compose ps -q web | head -n 1)
docker container inspect -f 'Name={{.Name}} Image={{.Config.Image}} Memory={{.HostConfig.Memory}}' "$container_id"
docker container inspect -f '{{json .NetworkSettings.Ports}}' "$container_id"
```

Đoạn này lấy **replica đầu tiên để minh họa**; trong hệ thống có nhiều replica, phải duyệt và kiểm tra **tất cả** container, bởi chúng có thể được tạo ở những thời điểm hoặc cấu hình khác nhau. `head` và cú pháp gán biến là lệnh kiểu Bash/Linux/WSL.

### Vì sao có thể thấy “drift”?

- File Compose đã sửa nhưng container chưa được tái tạo sau khi thay đổi.
- Deploy nhắm một Docker context hoặc Compose project khác dự kiến.
- Giá trị biến môi trường bị nội suy khác giữa máy build, runner CI và host triển khai.
- Container được tạo bằng lệnh thủ công hoặc tùy chọn override riêng.
- Tag image được push lại, nhưng container hiện tại vẫn dùng image ID cũ.
- Có cập nhật runtime được hỗ trợ như `docker update` mà file Compose chưa phản ánh.

Các bước đối chiếu hữu ích:

1. Xác minh **project và context** bằng `docker context show`, `docker compose ls`, `docker compose ps`.
2. Ghi lại cấu hình dự định qua `docker compose config` (đầu ra có thể chứa dữ liệu nhạy cảm).
3. Lấy đúng ID service/replica cần kiểm tra bằng `docker compose ps -q`.
4. Đọc `.Image`, `.Config.Image`, `.HostConfig`, `.Mounts`, `.NetworkSettings` và `.State` theo yêu cầu.
5. Chỉ thực hiện bước tái triển khai sau khi đã hiểu khác biệt, kế hoạch cập nhật và tác động đến dữ liệu/traffic.

`docker inspect` không tự cho biết **ai** đã thay đổi file cấu hình, **commit** nào làm phát sinh thay đổi hoặc **vì sao** drift xuất hiện. Cần kết hợp nhãn, log CI/CD, Git và hệ thống theo dõi triển khai.

## 10. Giới hạn, an toàn và cách làm báo cáo kiểm tra

### 10.1. Những điều không thể suy ra chỉ từ `inspect`

**Metadata không phải phép đo đầy đủ.** Ví dụ:

- `.HostConfig.Memory=268435456` cho biết hạn mức Docker ghi nhận; để chứng minh kernel đang cưỡng chế cần xác minh cgroup và cấu hình host khi có nghi ngờ.
- `.NetworkSettings.Ports` có binding không chứng minh firewall, routing hay ứng dụng thực sự cho phép truy cập.
- `.Config.Env` không chứng minh environment hiện tại của mọi process hoặc giá trị được ứng dụng sử dụng đúng cách.
- `.State.Running=true` không đồng nghĩa service đã sẵn sàng; cần health/readiness và test nghiệp vụ.
- `.Config.User` không chứng minh mọi process con đều dùng cùng UID hay không có privilege escalation.
- `.Mounts` thể hiện thiết lập mount nhưng không chứng minh bản sao lưu, dữ liệu đồng bộ hay quyền hiệu lực của mọi đường dẫn.
- `.Config.Image` là chuỗi tham chiếu lúc tạo, thường có tag; muốn truy vết artifact chính xác phải đối chiếu ID/digest và metadata phát hành.

### 10.2. Không tiết lộ cấu hình nhạy cảm

Bản JSON `docker inspect` có thể chứa environment, label, mount path, network metadata và thông tin có giá trị với người tấn công. Một số trường có thể chứa **mật khẩu, token hoặc tên endpoint nội bộ** nếu chúng được đưa vào cấu hình.

Khi gửi báo cáo sự cố, nên trích **những trường cần thiết**, che dữ liệu nhạy cảm và tránh tải nguyên bản JSON đầy đủ lên kho log công khai. Quyền truy cập Docker daemon/socket trong chế độ rootful cũng có mức đặc quyền quản trị host; chỉ cấp cho người và hệ thống thực sự cần.

Ví dụ tập hợp kết quả gọn, ít nhạy cảm hơn:

```bash
docker container inspect -f \
  'Name={{.Name}} ImageID={{.Image}} Status={{.State.Status}} Restart={{.HostConfig.RestartPolicy.Name}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  inspect-lab
```

Khi chạy script kiểm toán, cần đặt chính sách quản lý lỗi: nếu `docker inspect` trả exit status khác 0 hoặc không tìm thấy container, không được gán kết quả mặc định rồi báo “PASS”. Với nhiều container, lặp theo ID rõ ràng để tránh trộn nhầm dữ liệu giữa các service.

### 10.3. Bộ câu hỏi trước khi chốt cấu hình đã áp dụng

| Câu hỏi | Nguồn kiểm tra |
| --- | --- |
| Có đúng container và daemon được chọn? | Context, `.Id`, `.Name`, project labels |
| Đúng bản image đã phát hành? | `.Image` và thông tin build/digest trong pipeline |
| Lệnh, user và biến môi trường có đúng không? | `.Config.Entrypoint`, `.Config.Cmd`, `.Config.User`, các key environment cần thiết |
| Resource và restart policy đã được daemon ghi nhận? | `.HostConfig.Memory`, CPU, PIDs, `.HostConfig.RestartPolicy` |
| Cổng đã publish vào đúng host IP/port? | `.NetworkSettings.Ports`, `docker port`, probe mạng |
| Volume có gắn đúng đường dẫn, đúng quyền? | `.Mounts`, `docker volume inspect`, kiểm tra quyền thực tế |
| Có security flags ngoài ý muốn? | `.HostConfig.Privileged`, `.HostConfig.ReadonlyRootfs`, capabilities, security opts |
| Container có chạy và phục vụ bình thường? | `.State`, healthcheck, log và kiểm tra chức năng |

## 11. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Khả năng liên quan | Cách xác minh |
| --- | --- | --- |
| `docker inspect` báo `No such object` | Sai tên/ID, bị xóa, khác context | `docker context show`, `docker ps -a`, dùng container ID chính xác |
| JSON dài và khó phân biệt các đối tượng | Inspect nhầm image/network/volume hoặc nhiều đối tượng | `docker container inspect`, `--type container`, `--format` |
| Thấy memory `0` dù file cấu hình ghi `256m` | Container cũ, deploy sai hoặc giới hạn chưa được gửi như nghĩ | Đối chiếu `docker compose config`, ID, `.HostConfig.Memory` |
| Cổng có trong `ExposedPorts` nhưng không truy cập từ host | `EXPOSE` chỉ là khai báo, chưa publish hoặc service không nghe | `.NetworkSettings.Ports`, `docker port`, probe kết nối |
| Có `PortBindings` nhưng không thấy dịch vụ phản hồi | Ứng dụng chưa sẵn sàng, crash, sai interface/port hoặc firewall | `.State`, logs, healthcheck và kết nối thực |
| `.HostConfig.Binds` trống dù có volume | Mount tạo bằng `--mount` hoặc cơ chế khác | Kiểm tra `.Mounts` và `.HostConfig.Mounts` |
| Sửa Compose nhưng inspect vẫn là giá trị cũ | Container chưa được tái tạo hoặc thuộc project/context khác | So sánh `Created`, service ID, Compose project |
| `Health` rỗng hoặc không có | Container/image không cấu hình healthcheck | Kiểm tra `.Config.Healthcheck`; không mặc định coi “healthy” |
| `.Config.User` là chuỗi rỗng | Không có user override rõ ràng trong config | Xem default của image và UID thực của tiến trình |
| ExitCode `0` nhưng server vẫn đang chạy | Container chưa kết thúc, mã thoát chưa là kết quả cuối | Kiểm tra `.State.Status`, `.State.Running` |
| Kết quả thay đổi giữa hai lần inspect | Restart, cập nhật cấu hình runtime hoặc thao tác network/mount/lifecycle | Ghi timestamp, container ID, `docker events` và thay đổi triển khai |

### Câu hỏi tự kiểm tra

1. **File Compose đã ghi `mem_limit: 256m` có đủ để chứng minh container đang chịu giới hạn đó?** Chưa. Xác minh container cụ thể bằng `docker inspect`, rồi kiểm tra hiệu lực cgroup khi cần.
2. **Vì sao cần kiểm tra cả `.Config.Image` và `.Image`?** `.Config.Image` lưu tên/tag tham chiếu; `.Image` lưu ID image mà container thực sự dùng khi tạo.
3. **`ExposedPorts` có `80/tcp`, nhưng `NetworkSettings.Ports` không có binding host. Cổng đã được publish chưa?** Chưa thể kết luận đã publish; cần kiểm tra binding thực tế.
4. **`ReadonlyRootfs=true` có đồng nghĩa volume mount cũng read-only?** Không. Kiểm tra `.Mounts[].RW` và quyền tại nơi mount.
5. **Thấy `.Config.Env` chứa token có nên dán nguyên JSON lên ticket công khai?** Không. Trích trường cần thiết và bảo vệ dữ liệu nhạy cảm.
6. **Một container `running` nhưng healthcheck `unhealthy` có được coi là sẵn sàng phục vụ không?** Không; phải kiểm tra health/probe và dịch vụ thực.
7. **Nếu `docker inspect` không tìm thấy container, script nên báo PASS với giá trị mặc định?** Không. Phải xử lý đây là lỗi truy vấn hoặc sai đối tượng cần kiểm tra.

### Dọn môi trường thực hành

Khi đã kiểm tra xong đúng hai tài nguyên tạo ở mục 3:

```bash
docker rm -f inspect-lab
docker volume rm inspect-lab-data
```

`docker rm -f` sẽ dừng và xóa container; named volume chỉ bị xóa ở lệnh thứ hai. **Không dùng lệnh xóa volume nếu đã đưa dữ liệu quan trọng vào volume đó.** Nếu tên tài nguyên đã tồn tại từ trước và không phải của bài thực hành, không thực hiện cleanup trên đối tượng đó.

## Tài liệu tham khảo

- [Docker Docs – docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): truy vấn metadata Docker và định dạng đầu ra.
- [Docker Docs – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): thông tin dành cho container.
- [Docker Docs – docker run](https://docs.docker.com/reference/cli/docker/container/run/): cấu hình tiến trình và giới hạn tại thời điểm tạo.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU, RAM và giới hạn tài nguyên.
- [Docker Docs – Docker Compose CLI](https://docs.docker.com/reference/cli/docker/compose/): kiểm tra cấu hình và service Compose.

**Mô hình ghi nhớ:** `docker inspect` là **bản ghi cấu hình và trạng thái từ Docker Engine**. Hãy xác định đúng daemon/container, chọn nhóm trường `Config`, `HostConfig`, `Mounts`, `NetworkSettings` hoặc `State` tương ứng với câu hỏi, đối chiếu với cấu hình mong muốn rồi kiểm chứng hiệu lực qua tiến trình, cgroup, volume hoặc probe mạng nếu cần. Nhờ đó có thể phát hiện sai lệch triển khai mà không nhầm metadata với kết quả thực thi của ứng dụng.
