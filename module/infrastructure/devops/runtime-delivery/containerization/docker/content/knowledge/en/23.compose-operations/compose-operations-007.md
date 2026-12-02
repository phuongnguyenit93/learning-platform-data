# Dừng project bằng stop so với dỡ tài nguyên bằng down

Sau khi chạy `docker compose up -d`, bạn muốn tạm dừng hệ thống để tiết kiệm tài nguyên hoặc chờ buổi thực hành tiếp theo. Lúc khác, bạn cần gỡ một môi trường review khỏi Docker host để giải phóng container và mạng. Hai trường hợp này **không nên dùng cùng một lệnh theo thói quen**: `docker compose stop` và `docker compose down` có phạm vi tác động khác nhau.

**Nguyên tắc cốt lõi:** `stop` **dừng** các container hiện có nhưng **giữ chúng** để `start` lại; `down` **dừng và xóa** các service container cùng các network do Compose quản lý theo phạm vi mặc định. Cả hai lệnh đều **không mặc định xóa named volumes**. Nhưng nếu thêm `down -v`, dữ liệu trong named volumes thuộc cấu hình có thể bị xóa vĩnh viễn.

Bài thuộc chương **Vận hành Compose** của module Docker. Nội dung kết nối vòng đời container, writable layer, named/anonymous volumes, bind mount, network, image, healthcheck và thao tác CI/CD. Người học sẽ thực hành để tự trả lời: sau mỗi lệnh, **container ID còn không, IP/network còn không, file nào còn và cách khởi động lại thế nào?**

> **Giới hạn bài lab:** Dùng Docker Compose v2 trên Docker Engine hoặc Docker Desktop với Linux containers; các lệnh host viết theo Bash/Linux/macOS/WSL. Mọi đối tượng ví dụ dùng project `ops-stop-down-lab`. Chỉ thử trên môi trường học tập, không chạy `down -v`, `--remove-orphans` hay `--rmi all` trên dữ liệu dùng chung. Bài không yêu cầu tự tạo hoặc xóa file nào trong workspace module ngoài Markdown/YAML đã được giao.

## 1. Định nghĩa chính xác: stop và down

```bash
# Dừng các container service đang chạy trong project, không xóa chúng.
docker compose stop

# Dừng và dỡ các service container cùng network Compose quản lý.
docker compose down
```

Theo Docker Docs:

- `docker compose stop` dừng các container đang chạy **mà không xóa**. Bạn có thể dùng `docker compose start` để chạy lại **chính các container đã tồn tại**.
- `docker compose down` dừng và xóa container của các service trong cấu hình và xóa các mạng do Compose quản lý trong phạm vi của lệnh, gồm network mặc định nếu được dùng. **External networks** không bị xóa.
- Mặc định, `down` **không xóa named volumes hoặc anonymous volumes**. Tuy vậy, anonymous volume không có tên ổn định để `up` tiếp theo tự gắn lại.
- `down` mặc định **không xóa image** được dùng để tạo container. Chỉ các tùy chọn xóa image có chủ đích mới mở rộng phạm vi này.

```mermaid
flowchart TD
    U["docker compose up -d<br/>Tạo và chạy services"] --> R["Các containers RUNNING<br/>network/volume đang gắn"]
    R -->|"docker compose stop"| S["Containers STOPPED<br/>vẫn tồn tại"]
    S -->|"docker compose start"| R
    R -->|"docker compose down"| D["Containers bị xóa<br/>project network bị dỡ"]
    S -->|"docker compose down"| D
    D -->|"docker compose up -d"| N["Containers mới được tạo<br/>named volumes cũ có thể được gắn lại"]
    D -.-> V["Named volume còn mặc định<br/>bind source nằm ở host"]
    D -. "down -v có thể xóa named/anonymous volumes" .-> X["Nguy cơ mất dữ liệu"]
```

Vì `down` tạo sự khác biệt **về identity của container**, không chỉ về việc ứng dụng có đang chạy hay không, cần chọn lệnh dựa trên mục tiêu vòng đời và yêu cầu giữ dữ liệu.

## 2. Bảng so sánh phạm vi tác động

| Thành phần | `docker compose stop` | `docker compose down` (không có `-v`) |
| --- | --- | --- |
| Tiến trình chính trong container | Được yêu cầu dừng | Được yêu cầu dừng trước khi dỡ |
| **Service container** | **Giữ lại**, chuyển sang trạng thái stopped/exited | **Xóa** theo phạm vi dỡ project |
| Container ID | Giữ nguyên để `start` lại | ID cũ không còn; `up` tạo ID mới |
| Writable layer | **Còn** với chính container đã dừng | **Mất** khi container bị xóa |
| Named volume do Compose quản lý | Giữ lại | **Giữ lại** mặc định |
| Anonymous volume | Tiếp tục gắn vào container đã dừng | Thường vẫn tồn tại nhưng không tự được gắn lại ở lần `up` sau |
| Bind mount | Giữ định nghĩa/nguồn gắn với container | Container bị xóa, **file host vẫn còn** nếu không bị xóa riêng |
| Project networks | Vẫn tồn tại | Mạng mặc định và mạng Compose quản lý được dỡ khi có thể |
| External networks/volumes | Không xóa | **Không xóa** bởi Compose down |
| Image local | Giữ nguyên | Giữ nguyên mặc định |
| Port publishing | Container dừng nên không còn service chạy qua mapping | Container và mapping của nó bị xóa |
| `docker compose start` | Dùng được với container còn tồn tại | Không tạo lại được container đã xóa; cần `up` |
| Log gắn với container | Container còn để inspect/log theo logging driver | Container/log local gắn với nó không còn; central logs tách biệt tùy cấu hình |

Các dòng liên quan dữ liệu là **hành vi mặc định**. Trong thực tế có thể có file bị ứng dụng xóa khi shutdown, volume driver đặc biệt, host bị lỗi hoặc người quản trị xóa tài nguyên trực tiếp. Đừng hiểu “giữ volume” là có backup hoặc không thể bị mất dữ liệu.

### 2.1. Câu ghi nhớ

- **`stop` = tắt máy nhưng giữ máy và ổ đĩa container** để bật lại.
- **`down` = dỡ máy ảo/container và mạng do project tạo**, nhưng mặc định giữ những volume cần dùng tiếp.
- **`down -v` = dỡ cả volumes thuộc phạm vi**: phải xem như thao tác phá hủy dữ liệu.

So sánh chỉ mang tính hình tượng; Docker container không phải máy ảo nguyên chiếc và các lớp filesystem có quy tắc riêng.

## 3. Phân biệt các lệnh liền kề: up, start, restart, stop, down

| Lệnh | Hoạt động chính | Dùng khi |
| --- | --- | --- |
| `docker compose up -d` | Tạo/chạy services; có thể **recreate** khi cấu hình hoặc image thay đổi | Deploy, lần đầu chạy, áp dụng thay đổi cấu hình |
| `docker compose start` | Chạy lại **container đã tạo và đang dừng**; không tạo container mới | Tiếp tục project sau `stop` |
| `docker compose restart` | Restart service containers; **không áp dụng thay đổi Compose config** | Khởi động lại tiến trình/container sau thay đổi ở ngoài cấu hình tạo container |
| `docker compose stop` | Dừng container; **không xóa** | Tạm ngừng môi trường |
| `docker compose down` | Dừng/xóa containers và dỡ networks Compose quản lý | Kết thúc vòng đời project hoặc cần clean recreate |
| `docker compose rm` | Xóa **service containers đã dừng**; tùy chọn phạm vi riêng | Dọn container dừng, không đồng nghĩa dỡ toàn project |
| `docker compose kill` | Gửi signal dừng cưỡng bức (mặc định SIGKILL) | Xử lý khẩn cấp có kiểm soát, không thay cho shutdown bình thường |

**Thay `environment:`, `ports:`, `volumes:` hoặc `networks:` trong `compose.yaml` rồi gọi `start`/`restart` không làm container được tạo lại theo cấu hình mới.** Sử dụng `docker compose up -d` khi cần Compose đối chiếu model và recreate container bị thay đổi.

`docker compose up -d` cũng có thể giữ nguyên container nếu không có thay đổi, nên đừng coi mọi lần `up` đều tự xóa writable layer. Nếu muốn buộc recreate để kiểm thử, có `--force-recreate`, nhưng chỉ dùng khi hiểu rằng dữ liệu chỉ nằm trong writable layer sẽ bị mất.

## 4. Stop và down khác nhau ngay khi xem docker ps

Với một service tên `app`:

```bash
# Trạng thái sau khi up.
docker compose ps

# Dừng containers nhưng giữ chúng.
docker compose stop
docker compose ps -a

# Có thể thấy containers stopped/exited.
docker compose start
docker compose ps

# Dỡ project.
docker compose down
docker compose ps -a
```

Sau `stop`, container thường còn trong `docker compose ps -a` và `docker ps -a`, còn `docker ps` mặc định chỉ liệt kê container đang chạy. Sau `down`, các container thuộc phạm vi dỡ thông thường không còn được liệt kê.

**Vì sao phải thêm `-a`?** Nếu chỉ nhìn `docker ps` sau `stop`, bạn có thể lầm tưởng container đã bị xóa. `docker ps -a` phân biệt **exited** và **đã không tồn tại**.

## 5. Bài lab: dựng cùng project với ba nơi lưu file

Ta dùng một Compose project gồm hai service:

- `app`: BusyBox chạy lâu, có **named volume** tại `/data`, **bind mount** tại `/hostdata`, **anonymous volume** tại `/scratch`; đồng thời ghi file không có mount ở `/tmp` để biểu diễn writable layer.
- `helper`: BusyBox chạy lâu, giúp quan sát `stop app` chỉ dừng **một service** chứ không buộc dừng helper.

Các file kiểm thử sẽ được tạo **bởi container lúc chạy lab**, không tồn tại sẵn trong Docker image. Chúng chỉ phục vụ quan sát vòng đời storage, không chứa dữ liệu nhạy cảm.

### 5.1. Chuẩn bị thư mục lab và Compose file

Tạo một **thư mục mới dành riêng cho lab** và vào đó. Trong Bash:

```bash
mkdir -p ./ops-stop-down-host
```

Tạo file `compose.yaml`:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      # Named volume, tự có prefix project khi tạo.
      - ops-lab-data:/data
      # Bind mount tới thư mục host trong chính thư mục lab.
      - ./ops-stop-down-host:/hostdata
      # Anonymous volume, tên do Docker cấp.
      - /scratch

  helper:
    image: busybox:1.36
    command: ["sleep", "3600"]

volumes:
  ops-lab-data: {}
```

Không cần khai báo `networks:`, vì Compose sẽ tự tạo mạng mặc định cho project. **Không khai báo `ports:`**: bài lab không phục vụ HTTP và không cần mở cổng trên Docker host.

**An toàn tên project:** Trong tất cả lệnh sau, dùng `-p ops-stop-down-lab`. Trước khi chạy `up`, cần kiểm tra project/named volume cùng tên chưa thuộc người khác:

```bash
docker compose -p ops-stop-down-lab config
docker compose -p ops-stop-down-lab ps -a
docker volume ls --filter name=ops-stop-down-lab
docker network ls --filter name=ops-stop-down-lab
```

Nếu đã có một project cùng tên hoặc volume có dữ liệu không phải của bạn, hãy **chọn một tên project khác và thay đồng bộ ở mọi lệnh**, không ghi đè chỉ để làm lab. `docker compose config` là bước kiểm tra cấu hình, không tạo containers.

### 5.2. Khởi chạy và ghi dấu vết vào từng nơi

```bash
docker compose -p ops-stop-down-lab up -d

docker compose -p ops-stop-down-lab ps
docker volume ls --filter name=ops-stop-down-lab
docker network ls --filter name=ops-stop-down-lab

# Ghi vào writable layer, named volume, bind mount và anonymous volume.
docker compose -p ops-stop-down-lab exec -T app sh -c \
  'printf "writable-layer\n" > /tmp/layer-only.txt; printf "named-volume\n" > /data/named.txt; printf "host-bind\n" > /hostdata/bind.txt; printf "anonymous-volume\n" > /scratch/anonymous.txt'
```

Đọc kết quả:

```bash
docker compose -p ops-stop-down-lab exec -T app sh -c \
  'cat /tmp/layer-only.txt; cat /data/named.txt; cat /hostdata/bind.txt; cat /scratch/anonymous.txt'

# File bind mount cũng hiện trên máy host, trong thư mục lab.
cat ./ops-stop-down-host/bind.txt
```

Kỳ vọng:

```text
writable-layer
named-volume
host-bind
anonymous-volume
host-bind
```

**Lưu ý:** `/tmp` trong image BusyBox của bài lab **không được cấu hình tmpfs mount**. File `/tmp/layer-only.txt` vì thế thuộc writable layer của container trong ví dụ, không phải tmpfs. Với image khác hoặc môi trường có mount `/tmp` riêng, kết luận có thể thay đổi; luôn kiểm tra `.Mounts` thực tế.

### 5.3. Lưu lại container ID và anonymous volume name

Trong **cùng terminal Bash**:

```bash
APP_ID_BEFORE="$(docker compose -p ops-stop-down-lab ps -q app)"

ANON_BEFORE="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/scratch"}}{{.Name}}{{end}}{{end}}' \
  "$APP_ID_BEFORE")"

printf 'Container before stop: %s\n' "$APP_ID_BEFORE"
printf 'Anonymous volume before stop: %s\n' "$ANON_BEFORE"

docker inspect --format '{{json .Mounts}}' "$APP_ID_BEFORE"
```

`APP_ID_BEFORE` là ID container service app; `ANON_BEFORE` là tên ngẫu nhiên của anonymous volume được gắn vào `/scratch`. **Giữ hai biến này trong terminal** để so sánh sau `stop` và `down`.

Nếu `ANON_BEFORE` rỗng, đừng gọi các lệnh xóa volume sau này. Kiểm tra `docker inspect` và xác nhận Compose file đã thật sự khai báo `- /scratch`.

## 6. Thí nghiệm A — Stop không xóa container và dữ liệu

Dừng cả project:

```bash
docker compose -p ops-stop-down-lab stop

docker compose -p ops-stop-down-lab ps -a
docker inspect --format \
  'id={{.Id}} status={{.State.Status}}' \
  "$APP_ID_BEFORE"

docker network inspect ops-stop-down-lab_default
docker volume inspect ops-stop-down-lab_ops-lab-data
```

Quan sát quan trọng:

1. `app` và `helper` **đã dừng**; các container vẫn tồn tại để inspect.
2. `APP_ID_BEFORE` vẫn là ID hợp lệ, không bị đổi khi gọi `stop`.
3. Mạng `ops-stop-down-lab_default` vẫn là tài nguyên trên Docker Engine. Endpoint của container dừng có thể hiển thị khác tùy driver/trạng thái; đừng dùng riêng một IP đang thấy để suy tính khả dụng.
4. Named volume `ops-stop-down-lab_ops-lab-data` và anonymous volume cũ vẫn tồn tại.
5. Host directory `./ops-stop-down-host` không bị Docker xóa.

**Điểm tinh tế:** Khi container dừng, các kết nối mạng và process không hoạt động, nhưng **định nghĩa network membership** của container vẫn được giữ để start lại. Không nhầm “container không trả HTTP” với “mạng project đã bị xóa”.

### 6.1. Dùng start để chạy lại đúng container cũ

```bash
docker compose -p ops-stop-down-lab start

APP_ID_AFTER_START="$(docker compose -p ops-stop-down-lab ps -q app)"

printf 'Before: %s\nAfter:  %s\n' "$APP_ID_BEFORE" "$APP_ID_AFTER_START"

docker compose -p ops-stop-down-lab exec -T app sh -c \
  'cat /tmp/layer-only.txt; cat /data/named.txt; cat /hostdata/bind.txt; cat /scratch/anonymous.txt'
```

Kỳ vọng: **container ID trước và sau start bằng nhau**, và cả bốn file vẫn còn. Vì đây là **cùng container**, writable layer và volume mounts cũ vẫn được dùng lại.

Nếu process `sleep 3600` đã chạy đủ lâu rồi tự kết thúc, `start` vẫn có thể khởi động lại container hiện có; chỉ cần xem `docker compose ps -a` để xác định lý do service không chạy.

### 6.2. Stop chỉ một service

```bash
docker compose -p ops-stop-down-lab stop app

# App stopped; helper không bị dừng chỉ bởi lệnh trên.
docker compose -p ops-stop-down-lab ps -a

docker compose -p ops-stop-down-lab start app
docker compose -p ops-stop-down-lab ps
```

`stop app` là thao tác **theo service**, khác `stop` không tham số trong bài này (dừng những service đang chạy thuộc project). Việc chọn đúng service hữu ích khi muốn tạm dừng một worker mà vẫn giữ các thành phần còn lại; tuy nhiên dependency/traffic có thể bị gián đoạn và cần kế hoạch giảm tải trước khi dừng.

## 7. Thí nghiệm B — Down xóa container và network, giữ dữ liệu nào?

Đảm bảo bạn đã hoàn tất mục 6 và **đang có một container app chạy bình thường**. Ghi lại ID:

```bash
APP_ID_BEFORE_DOWN="$(docker compose -p ops-stop-down-lab ps -q app)"
printf 'Container before down: %s\n' "$APP_ID_BEFORE_DOWN"

# Dỡ đúng project này, KHÔNG thêm -v.
docker compose -p ops-stop-down-lab down

docker compose -p ops-stop-down-lab ps -a
docker network ls --filter name=ops-stop-down-lab
docker volume ls --filter name=ops-stop-down-lab
cat ./ops-stop-down-host/bind.txt
```

Kết quả kỳ vọng:

- Container app và helper của project **đã bị xóa**, nên `APP_ID_BEFORE_DOWN` không còn inspect được. Lệnh `docker compose ps -a` không liệt kê những service container cũ.
- Network mặc định `ops-stop-down-lab_default` **đã được dỡ**, nếu không bị một endpoint bên ngoài giữ lại hoặc có lỗi dọn network.
- Named volume `ops-stop-down-lab_ops-lab-data` vẫn còn vì **không dùng `-v`**.
- Bind source ở host **vẫn chứa `bind.txt`**.
- Anonymous volume `ANON_BEFORE` thường **vẫn còn** (Docker không xóa theo mặc định), nhưng không có reference ổn định trong Compose file để tự dùng lại.
- Image `busybox:1.36` vẫn nằm ở image store local nếu trước đó đã được pull.

**Không kết luận file writable layer còn chỉ vì volume còn.** File `/tmp/layer-only.txt` gắn với container vừa bị xóa; nó không thuộc named volume hay bind mount nào trong lab.

### 7.1. Up lại: container mới và dữ liệu khác nhau

```bash
docker compose -p ops-stop-down-lab up -d

APP_ID_AFTER_DOWN="$(docker compose -p ops-stop-down-lab ps -q app)"
ANON_AFTER_DOWN="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/scratch"}}{{.Name}}{{end}}{{end}}' \
  "$APP_ID_AFTER_DOWN")"

printf 'Old container: %s\nNew container: %s\n' \
  "$APP_ID_BEFORE_DOWN" "$APP_ID_AFTER_DOWN"
printf 'Old anon volume: %s\nNew anon volume: %s\n' \
  "$ANON_BEFORE" "$ANON_AFTER_DOWN"

docker compose -p ops-stop-down-lab exec -T app sh -c \
  'test ! -e /tmp/layer-only.txt && echo "writable-layer-gone"; cat /data/named.txt; cat /hostdata/bind.txt; test ! -e /scratch/anonymous.txt && echo "new-anonymous-volume"'
```

Kỳ vọng:

```text
writable-layer-gone
named-volume
host-bind
new-anonymous-volume
```

**Giải thích từng dòng:**

1. `APP_ID_AFTER_DOWN` khác `APP_ID_BEFORE_DOWN` vì `down` đã xóa container cũ, `up` tạo container mới. Tên hiển thị của container có thể lại giống trước, nhưng **ID mới**.
2. `/tmp/layer-only.txt` mất vì file được ghi trong writable layer container cũ.
3. `/data/named.txt` còn vì cùng named volume được gắn lại theo tên logic `ops-lab-data` và project name không đổi.
4. `/hostdata/bind.txt` còn vì file vẫn nằm trên host.
5. `/scratch/anonymous.txt` không tự xuất hiện trong anonymous volume mới. `ANON_BEFORE` có thể vẫn là volume cũ trong `docker volume ls`, chỉ không được tự gắn lại.

Đây là sự khác biệt quan trọng nhất giữa `stop → start` và `down → up`: **cùng tiến trình có thể chạy lại nhưng dữ liệu chỉ nằm trong container filesystem không có tính bền vững sau khi container bị xóa**.

### 7.2. Nếu dùng một project name khác thì sao?

Giả sử bạn đã có volume `ops-stop-down-lab_ops-lab-data`, nhưng lần sau chạy `docker compose -p ops-stop-down-lab-new up -d`. Compose sẽ xem đây là **project khác**, thường tạo network và named volume riêng `ops-stop-down-lab-new_ops-lab-data`.

Vì vậy **thay project name không phải thao tác resume môi trường cũ**. Dữ liệu ở named volume cũ không tự di chuyển. Đồng thời bind path `./ops-stop-down-host` có thể vẫn trùng nếu cả hai project chạy từ cùng thư mục. Chỉ thử project mới trên lab riêng nếu bạn đã đánh giá rủi ro tránh dùng chung bind path.

## 8. Down có các tùy chọn mở rộng tác động cần xem rất kỹ

Theo Docker CLI, lệnh có dạng:

```text
docker compose down [OPTIONS] [SERVICES]
```

Khả năng chỉ định `SERVICES` ở cuối phụ thuộc phiên bản Compose CLI hiện có; trên hầu hết quy trình **dỡ toàn project**, lệnh không có service argument. Bài lab chỉ dùng `down` không tham số và **không phỏng đoán** mức độ an toàn khi truyền tham số service trong một version cụ thể.

| Lựa chọn | Tác dụng | Rủi ro/cách dùng |
| --- | --- | --- |
| `down` | Xóa containers và networks thuộc phạm vi; giữ volumes/images mặc định | Dữ liệu writable layer và local container logs mất |
| `down -v` / `--volumes` | **Xóa named volumes khai báo trong top-level `volumes:` và anonymous volumes gắn với containers** | **Có thể xóa database/uploads**; không dùng làm cleanup thường xuyên |
| `down --rmi local` | Thêm bước xóa images được dùng bởi services mà không có custom tag | Có thể làm lần khởi động sau phải build/pull lại |
| `down --rmi all` | Cố xóa tất cả images dùng bởi services | Dễ ảnh hưởng cache/hệ thống khác; chỉ dùng khi thật sự cần và không còn consumer |
| `down --remove-orphans` | Xóa các containers có project label tương ứng nhưng service không nằm trong model hiện tại | Nguy cơ xóa service từ Compose file khác dùng trùng project name |
| `down -t SECONDS` | Thiết lập thời gian chờ shutdown trước khi cưỡng bức dừng | Quá ngắn làm gián đoạn ghi dữ liệu/transaction |

**Cần phân biệt hai ngoại lệ:**

- **External volumes và external networks** được khai báo với `external: true` **không bị `compose down` xóa**, kể cả dùng `-v`, vì vòng đời được quản trị riêng. Điều này không bảo vệ tài nguyên khỏi một lệnh `docker volume rm`/`docker network rm` do người có quyền chạy trực tiếp.
- **Bind mount** tham chiếu file/thư mục trên Docker daemon host; `down -v` không biến bind mount thành Docker volume để xóa thư mục host. Nhưng dữ liệu host vẫn có thể bị ứng dụng hoặc thao tác ngoài Compose xóa.

### 8.1. Vì sao down -v nguy hiểm với database?

```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_PASSWORD: "example-only-not-a-real-secret"
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data: {}
```

Đây chỉ là **mẫu mô tả volume, không phải hướng dẫn vận hành PostgreSQL thực**; volume path/image version cần được kiểm tra theo hướng dẫn Postgres đã chọn. Với dữ liệu thật, `db-data` có thể chứa toàn bộ database của project. `docker compose down` mặc định **giữ lại** named volume; `docker compose down -v` **yêu cầu xóa named volume** được khai báo và dữ liệu bên trong.

Lệnh `down -v` không có nút Undo. Khi cần đổi schema hoặc triển khai bản DB mới, hãy dùng backup/migration phù hợp, **không xóa volume để “khởi động từ đầu”** nếu dữ liệu có giá trị.

### 8.2. Down --rmi không phải bước mặc định của deploy

Image là artifact độc lập với container. Khi `down` thông thường, image vẫn tồn tại. Tùy chọn `--rmi` mở rộng cleanup sang images; nếu image đang được container khác dùng hoặc hệ thống có policy giữ image, thao tác xóa có thể bị từ chối hoặc ảnh hưởng khả năng rollback.

**Không thử `down --rmi all` trên shared host** chỉ vì thấy image cũ còn trong `docker image ls`. Dọn image cần chính sách retention, digest/provenance và xác nhận người tiêu thụ.

## 9. Shutdown có grace period: stop và down đều có thể chờ

Khi một container đang chạy, Compose thường cố dừng bằng tín hiệu shutdown của container, theo cấu hình stop signal/runtime, rồi chờ một khoảng để tiến trình hoàn thành công việc. Nếu hết thời gian mà tiến trình chưa kết thúc, runtime có thể buộc kết thúc. Đây là cơ chế cần cho HTTP server ngừng nhận request, worker hoàn tất job và database flush dữ liệu.

```bash
# Ví dụ cú pháp: cho service thời gian tối đa 30 giây để shutdown.
docker compose -p ops-stop-down-lab stop -t 30

# Down cũng hỗ trợ timeout, nhưng thao tác sẽ XÓA container sau khi dừng.
docker compose -p ops-stop-down-lab down -t 30
```

**Không chạy liên tiếp hai lệnh trên khi chỉ muốn quan sát stop**: lệnh thứ hai sẽ phá hủy container hiện có. Đó là hai ví dụ cú pháp **dùng cho hai mục tiêu khác nhau**.

Trong Compose model, `stop_grace_period` và `stop_signal` có thể mô tả yêu cầu ứng dụng:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    stop_grace_period: 30s
    stop_signal: SIGTERM
```

Các giá trị trên **không khiến ứng dụng tự trở nên graceful**. PID 1 cần xử lý signal thích hợp, ngừng nhận việc mới, hoàn tất phần cần thiết và thoát đúng cách. Nếu lệnh bắt đầu ứng dụng được bọc qua shell không forward signal, container có thể buộc bị kill ở hết timeout.

### 9.1. Tính nhất quán của dữ liệu

`stop` giúp không làm mất writable layer, nhưng **không phải bản backup hay snapshot atomic**. Một ứng dụng có thể đang ghi file dở dang khi nhận signal hoặc bị kill. `down` cũng dừng tiến trình trước, nhưng dữ liệu writable layer sẽ mất khi container bị xóa.

Với database, cần cơ chế transaction, journal, shutdown đúng cách, backup nhất quán và kiểm tra restore. Không coi việc Compose in `Stopped` là bằng chứng mọi transaction đã được lưu bền vững.

## 10. Khi nào nên dùng stop, start, down hoặc up?

```mermaid
flowchart TD
    Q["Bạn định làm gì với Compose project?"] --> A{"Chỉ tạm dừng<br/>và sẽ dùng lại container cũ?"}
    A -->|"Có"| STOP["docker compose stop"]
    STOP --> START["Khi cần tiếp tục:<br/>docker compose start"]
    A -->|"Không"| B{"Bạn cần áp dụng<br/>image/config mới?"}
    B -->|"Có"| UP["docker compose up -d<br/>Compose so sánh và recreate nếu cần"]
    B -->|"Không"| C{"Muốn kết thúc deployment<br/>và gỡ resources?"}
    C -->|"Có"| DOWN["docker compose down<br/>giữ named volumes mặc định"]
    C -->|"Không"| CHECK["Kiểm tra scope, data và project name"]
    DOWN --> DATA{"Có ý định xóa dữ liệu volume?"}
    DATA -->|"Không"| KEEP["Không dùng -v"]
    DATA -->|"Có, đã xác minh/backup"| CLEAN["Quy trình xóa volume<br/>có chủ đích và phê duyệt"]
```

| Tình huống | Lựa chọn thường phù hợp | Vì sao |
| --- | --- | --- |
| Tạm dừng lab hôm nay, tiếp tục ngày mai | `stop` rồi `start` | Giữ container ID và writable layer |
| Tạm dừng worker, các service khác vẫn chạy | `stop worker` rồi `start worker` | Tác động vào service đã chọn |
| Sửa `compose.yaml` và cần áp dụng | `up -d` | So sánh cấu hình và recreate nếu thay đổi |
| Kết thúc môi trường review, dọn container/network | `down` | Dỡ tài nguyên chạy, vẫn giữ volume nếu cần |
| Xóa toàn bộ dữ liệu test đã hết hạn | Quy trình xóa volume riêng hoặc `down -v` **đã được đánh giá** | Dữ liệu mất; phải có owner/retention rõ |
| Host còn image dùng cho rollback | Không thêm `--rmi` theo thói quen | Giữ artifact cho recovery |
| Một service `unhealthy` nhưng process còn chạy | Chẩn đoán healthcheck/app trước | `stop`/`down` không tự sửa nguyên nhân |

**Không dùng `down` thay cho `restart` chỉ để “làm mới dịch vụ”** khi chưa đánh giá dữ liệu writable layer, IP, port mapping và những kết nối đang hoạt động. Nếu có nhu cầu recreate có kiểm soát, dùng Compose `up` theo kế hoạch và kiểm tra những volume được mount.

## 11. Compose project name và nguy cơ tác động nhầm môi trường

Tên project là cách Compose nhóm containers, networks và named volumes. Nếu hai người chạy `docker compose up` từ hai thư mục khác nhau nhưng **dùng cùng `-p` hoặc `COMPOSE_PROJECT_NAME`**, chúng có thể thao tác trên **cùng một project** theo labels tại Docker daemon.

### 11.1. Dùng -p nhất quán trong toàn bộ vòng đời

```bash
# Các thao tác ví dụ trong cùng một project.
docker compose -p ops-stop-down-lab config
docker compose -p ops-stop-down-lab ps -a
docker compose -p ops-stop-down-lab stop
docker compose -p ops-stop-down-lab start
docker compose -p ops-stop-down-lab down
```

Nếu `up` từng dùng `-p app-staging` nhưng `down` dùng mặc định tên thư mục `app`, lệnh dỡ có thể không tác động gì đến staging hoặc tác động nhầm project khác. **Cả tên project và tập Compose files (`-f`) đều cần nhất quán** trong workflow.

### 11.2. Orphan containers và --remove-orphans

Khi một project name được dùng cho hai cấu hình có **tập service khác nhau**, container mang project label nhưng không thuộc file hiện tại có thể bị xem là orphan. `down --remove-orphans` mở rộng phạm vi dỡ để xóa chúng.

Trước khi dùng:

```bash
# Các lệnh read-only để kiểm kê trước khi xóa.
docker compose -p ops-stop-down-lab config
docker compose -p ops-stop-down-lab ps -a
docker ps -a --filter label=com.docker.compose.project=ops-stop-down-lab
docker network ls --filter label=com.docker.compose.project=ops-stop-down-lab
docker volume ls --filter label=com.docker.compose.project=ops-stop-down-lab
```

Không chạy `--remove-orphans` chỉ vì gặp warning nếu bạn chưa xác nhận container orphan không phải service đang được một Compose file khác quản lý. Cơ chế này có thể xóa các container hợp lệ của cùng project khi triển khai sai project naming.

## 12. Dữ liệu nào cần backup trước khi dỡ?

| Dữ liệu/metadata | `stop` | `down` | Hướng bảo vệ |
| --- | --- | --- | --- |
| Database trong named volume | Còn | Còn mặc định | Backup ứng dụng/DB và thử restore |
| File upload trong named volume | Còn | Còn mặc định | Sao lưu, chính sách retention và ACL |
| File chỉ ở writable layer | Còn với container cũ | **Mất** | Chuyển dữ liệu quan trọng sang volume/bind trước khi dỡ |
| File trên bind mount | Còn trên host | Còn trên host | Backup host path; tránh hai môi trường ghi vào cùng nơi |
| File trong anonymous volume | Gắn lại khi start | Volume có thể còn, không auto remount | Đặt tên volume nếu dữ liệu phải dùng lại; kiểm kê volume ngẫu nhiên |
| File trong tmpfs | **Mất khi stop** | Mất | Không lưu dữ liệu cần khôi phục ở tmpfs |
| Local container logs | Còn nếu container/log driver còn | Không còn truy cập bằng container ID đã xóa | Thu thập log tập trung trước cleanup |
| DNS name/container IP | Container được start lại theo network | Container/network được tạo lại khi up | Dùng service name, retry/reconnect, không hardcode IP |

**Đặc biệt với database:** Dữ liệu nằm trên volume là điều kiện cần chứ chưa đủ. Xóa nhầm volume, hỏng storage của host, backup không nhất quán hoặc corruption vẫn khiến mất dữ liệu. Trước khi dỡ một môi trường quan trọng cần xác nhận backup, restore, migration và kế hoạch rollback.

### 12.1. Nếu vô tình down nhưng không dùng -v

Đừng ngay lập tức tạo volume mới có cùng tên không rõ nguồn. Điều tra:

```bash
docker volume ls
docker volume inspect ops-stop-down-lab_ops-lab-data
docker compose -p ops-stop-down-lab config
```

Nếu named volume cũ còn và Compose file/project name khớp, `docker compose up -d` thường sẽ tạo container mới rồi gắn lại volume. Tuy nhiên **writable layer và local container logs của container cũ đã bị xóa không tự khôi phục**. Nếu cần rollback image, dùng digest/tag đã kiểm soát chứ không giả định `down` đã lưu mọi state.

### 12.2. Nếu vô tình down -v

Khi named volume đã bị xóa, **không có lệnh Docker Compose “undo down -v”**. Ngừng ngay các thao tác có thể ghi đè storage, báo người quản trị và thực hiện quy trình restore từ backup/snapshot có sẵn. Không chạy các lệnh `prune` hoặc tạo vô số volume mới để thử đoán dữ liệu.

Nếu không có backup đáng tin cậy, không hứa hẹn khôi phục được toàn bộ dữ liệu; khả năng recovery phụ thuộc storage, volume driver, filesystem và các thao tác đã thực hiện.

## 13. Những tình huống không đi theo kết quả mặc định

### 13.1. Resource được dùng chung hoặc external

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    volumes:
      - shared:/data
    networks:
      - shared-net

volumes:
  shared:
    external: true
    name: approved-shared-data

networks:
  shared-net:
    external: true
    name: approved-shared-network
```

Đây là **mẫu minh họa**, yêu cầu external volume/network được quản trị tạo trước. Compose **không tự tạo** external resource thiếu. `down` không xóa chúng theo vòng đời của project, nhưng container khác vẫn có thể đang sử dụng. Không xóa trực tiếp external volume/network chỉ vì bạn muốn dọn một project.

### 13.2. Network có endpoint ngoài project

Nếu một container không thuộc project được connect thủ công vào network do Compose quản lý, `down` có thể không xóa được network vì vẫn còn **active endpoints**. Đây không phải lý do để dùng `docker network prune` hoặc ngắt mạng container khác tùy tiện. Hãy kiểm tra `docker network inspect` và xác minh chủ sở hữu endpoint trước.

### 13.3. Restart policy và healthcheck

`stop` là thao tác được người vận hành yêu cầu. Restart policies của Docker và healthcheck có ngữ nghĩa riêng; một container `unhealthy` vẫn có thể đang `running`, và Docker standalone không tự restart chỉ vì healthcheck báo đỏ. Sau `down`, container không còn để restart policy áp dụng.

Thay đổi `healthcheck` hay `restart:` trong Compose model thường cần `up` để cập nhật container; chỉ `start` container cũ không tự nạp cấu hình tạo container mới.

## 14. Bảng sự cố và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `docker ps` không thấy container sau stop | Container ở trạng thái exited | Dùng `docker compose ps -a` hoặc `docker ps -a` |
| `docker compose start` báo không có container | Project đã được `down` hoặc chưa từng `up` | Dùng `docker compose up -d` để tạo |
| File dưới `/tmp` còn sau stop/start | Thuộc writable layer của cùng container | Hành vi đúng; đừng coi là storage bền vững qua down |
| File dưới `/tmp` mất sau down/up | Writable layer bị xóa cùng container | Dùng named volume/bind cho dữ liệu phải giữ |
| Named volume còn sau down | `down` mặc định không xóa volumes | Kiểm tra volume name và mount, không tự xóa |
| Anonymous volume “mất” sau down/up | Volume cũ có thể còn nhưng không được tự gắn vào container mới | Xem volume name cũ, chuyển sang named volume hoặc migration |
| `docker compose down` không xóa project network | Network còn endpoint bên ngoài, network external hoặc lỗi dỡ | `docker network inspect`, xác minh ownership |
| `down -v` làm mất database | Tùy chọn yêu cầu xóa volumes | Dừng thao tác, restore backup theo quy trình |
| `up` sau stop không giữ container ID | Compose nhận thấy config/image đã đổi và recreate | Kiểm tra `config` và lịch sử thay đổi; phân biệt với `start` |
| `restart` không nhận biến môi trường mới | Restart không cập nhật container definition | Dùng `up -d` để reconcile config |
| Service không dừng trong thời gian chờ | Ứng dụng không xử lý shutdown signal, job dài | Điều chỉnh graceful shutdown/stop_grace_period; tránh giảm timeout bừa |
| Hai project bị ảnh hưởng bởi một lệnh down | Trùng project name hoặc dùng tập `-f` không nhất quán | Kiểm tra `-p`, Compose config, labels và orphans |
| Logs cũ không xem được sau down | Container log local bị dỡ cùng container | Thu thập log trước teardown, dùng logging backend tập trung |
| Host port bị dùng dù đã stop một service khác | Container khác/project khác vẫn đang publish cùng port | `docker ps`, xác định đúng container và owner |
| `down --rmi all` gây thiếu image sau đó | Image đã bị xóa theo yêu cầu tùy chọn | Rebuild/pull từ registry đáng tin, kiểm tra digest/artifact |
| `stop` vẫn làm tmpfs trống | tmpfs mất dữ liệu sau khi container stop | Không lưu state cần persist vào tmpfs |

### 14.1. Quy trình kiểm tra trước và sau

```mermaid
flowchart TD
    A["Chuẩn bị dừng/dỡ project"] --> B["Xác định project name, -f, config"]
    B --> C["docker compose ps -a,<br/>inspect container/networks/volumes"]
    C --> D{"Cần tiếp tục cùng containers?"}
    D -->|"Có"| E["stop rồi start"]
    D -->|"Không"| F{"Dữ liệu đã được kiểm kê/backup?"}
    F -->|"Chưa"| G["Dừng thao tác phá hủy,<br/>kiểm tra volumes và writable files"]
    F -->|"Có"| H["down không -v theo mặc định"]
    H --> I["Kiểm tra project containers/networks đã dỡ,<br/>volumes được giữ đúng"]
    E --> J["Kiểm tra PID/process,<br/>container ID và app health"]
    I --> K["Khi cần: up -d + kiểm thử<br/>DNS/data/application"]
```

Các lệnh kiểm kê **chỉ đọc** cho project lab:

```bash
docker compose -p ops-stop-down-lab config
docker compose -p ops-stop-down-lab ps -a
docker ps -a --filter label=com.docker.compose.project=ops-stop-down-lab
docker network ls --filter label=com.docker.compose.project=ops-stop-down-lab
docker volume ls --filter label=com.docker.compose.project=ops-stop-down-lab
```

Các lệnh kiểm kê không bảo đảm đủ để quyết định xóa mọi resource: external volumes, bind paths và services ngoài Compose có thể không mang labels tương tự. Với production, kết hợp manifest, backup inventory và xác nhận chủ sở hữu.

## 15. Dọn dẹp bài lab đúng và chỉ đúng phạm vi

Sau mục 7, project đang được `up` lại. Để dọn:

```bash
# Dừng/xóa app/helper và project network, GIỮ volumes mặc định.
docker compose -p ops-stop-down-lab down

# Xác minh named volume thuộc đúng lab trước khi xóa nó riêng.
docker volume inspect ops-stop-down-lab_ops-lab-data

# Chỉ nếu chắc chắn volume này do lab của bạn tạo và không cần dữ liệu:
docker volume rm ops-stop-down-lab_ops-lab-data
```

Để dọn anonymous volumes có tên ngẫu nhiên, cần xác nhận chính xác `ANON_BEFORE` và `ANON_AFTER_DOWN` đã lưu trong **cùng Bash terminal**:

```bash
# Chỉ dùng khi biến đã được ghi lại từ các container lab,
# không rỗng, và bạn đã xác minh chúng thực sự thuộc lab.
printf 'old=%s new=%s\n' "$ANON_BEFORE" "$ANON_AFTER_DOWN"
docker volume inspect "$ANON_BEFORE"
docker volume inspect "$ANON_AFTER_DOWN"

# Sau khi đã xác minh, xóa đúng hai anonymous volumes của lab:
docker volume rm "$ANON_BEFORE" "$ANON_AFTER_DOWN"
```

**Không chạy khối xóa anonymous volumes nếu biến rỗng hoặc phiên terminal đã thay đổi.** `docker volume rm` không tự biết volume nào là “của bài lab”; bạn phải xác định đúng tên/ID và chủ sở hữu. Nếu bất kỳ volume nào đang được một container khác gắn, Docker có thể từ chối xóa.

Thư mục `./ops-stop-down-host` ở trên host **không bị `down` xóa**, nên chỉ xóa thủ công khi đã chắc chắn nó thuộc lab và không còn cần. **Không dùng `docker volume prune` / `docker system prune`** trên host dùng chung.

## 16. Câu hỏi tự đánh giá và bài tập mở rộng

### 16.1. Câu hỏi

1. Khác biệt cốt lõi giữa `docker compose stop` và `docker compose down` là gì?
2. Vì sao `docker ps` không thấy container sau stop nhưng `docker ps -a` vẫn thấy?
3. `docker compose start` có tạo container mới không? Nếu container đã bị `down` thì dùng lệnh nào?
4. Khi `stop → start`, ID của container và file trong writable layer thay đổi thế nào?
5. Khi `down → up`, tại sao file trong writable layer mất nhưng file trong named volume có thể còn?
6. Anonymous volume có luôn bị `down` xóa không? Vì sao lần `up` tiếp theo không tự gắn lại volume cũ?
7. `down` mặc định xóa những network nào và giữ lại những network nào?
8. `down -v` xóa những loại volume nào? External volume có bị xóa không?
9. `down --rmi all` khác `down` ở phạm vi nào, và tại sao không nên dùng nó cho mọi deployment?
10. Vì sao `docker compose restart` không áp dụng biến môi trường hoặc mount mới trong `compose.yaml`?
11. `stop app` khác `stop` không có tham số như thế nào?
12. Khi process nhận SIGTERM nhưng không thoát kịp, Compose có thể xử lý ra sao sau timeout?
13. Tại sao không nên dùng `--remove-orphans` nếu có nguy cơ hai Compose files cùng dùng project name?
14. Nếu lỡ `down` mà không có `-v`, những loại dữ liệu nào có thể khôi phục và loại nào đã mất?
15. Vì sao named volume còn sau `down` vẫn không thay thế được backup database?
16. Một service `unhealthy` nhưng process vẫn chạy: dùng `down` liệu có tự sửa được lỗi healthcheck không?

### 16.2. Bài tập thực hành

1. Chạy lab `app` và `helper`. Ghi dữ liệu ở writable layer, named volume, bind mount và anonymous volume.
2. Lưu `APP_ID_BEFORE` rồi `stop` và `start`. Chứng minh ID không đổi và bốn file còn nguyên.
3. Chỉ `stop app` rồi quan sát `helper` vẫn running; sau đó `start app`.
4. Chạy `down` không `-v`, dùng `ps -a`, `network ls` và `volume ls` để xác minh tác động.
5. Gọi `up -d` và ghi ID container mới, volume name mới ở `/scratch`. So sánh từng file.
6. Giải thích vì sao cùng named volume có thể được dùng lại trong hai lần triển khai nhưng đổi project name có thể tạo một volume mới.
7. Phân tích trên giấy (không chạy) điều gì sẽ xảy ra nếu thêm `-v`, `--rmi all` hoặc `--remove-orphans` khi `down`.
8. Soạn một checklist teardown môi trường review trên CI: project name, artifact logs, volumes, external dependencies, graceful shutdown và dọn tài nguyên.

## 17. Tài liệu tham khảo

- [Docker CLI — docker compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/): dừng service containers nhưng không xóa, có `-t`.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): phạm vi xóa containers/networks, default volumes, external resources, `-v`, `--rmi`, `--remove-orphans`.
- [Docker CLI — docker compose start](https://docs.docker.com/reference/cli/docker/compose/start/): chỉ chạy các container đã tồn tại, không tự tạo mới.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): build/(re)create/start và `--no-recreate`/`--force-recreate`.
- [Docker CLI — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restart không cập nhật thay đổi trong Compose configuration.
- [Docker CLI — docker compose rm](https://docs.docker.com/reference/cli/docker/compose/rm/): xóa service containers đã dừng; tùy chọn xóa anonymous volumes.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, vòng đời và cách quản lý.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): default network và service discovery theo project.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/): `stop_grace_period`, `stop_signal`, khai báo volumes/networks và restart policies.
- [Docker Compose — Project name](https://docs.docker.com/compose/how-tos/project-name/): chọn project name để tránh thao tác nhầm stack.
