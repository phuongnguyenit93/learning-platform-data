# Phân biệt bind mount với volume do Docker quản lý

Trong Docker Compose, dữ liệu bên trong container có thể nằm ở lớp ghi tạm của container, ở thư mục thật trên máy host, trong một **volume do Docker Engine quản lý**, hoặc ở một vùng lưu trữ tạm như `tmpfs`. Các lựa chọn này đều có thể xuất hiện dưới `services.<service>.volumes` nhưng khác nhau về **ai quản lý vị trí dữ liệu, quyền truy cập, vòng đời và khả năng tái tạo**.

Ví dụ, nếu muốn chỉnh mã nguồn trên máy và thấy ứng dụng cập nhật ngay trong container, bind mount thường phù hợp. Nếu muốn database giữ dữ liệu qua nhiều lần `docker compose down` rồi `up`, named volume thường là lựa chọn đơn giản hơn. Nếu chỉ cần dữ liệu tạm trong bộ nhớ cho một container đang chạy, có thể cân nhắc `tmpfs`. Chọn sai có thể dẫn tới dữ liệu “biến mất”, ghi nhầm vào thư mục host, hoặc xóa nhầm dữ liệu quan trọng khi dọn stack.

Bài thuộc chương **Bind mount và tmpfs** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là **phân biệt bind mount với volume do Docker quản lý**, kèm tmpfs để thấy rõ ba vòng đời dữ liệu. Kiến thức áp dụng khi dựng ứng dụng nhiều container có service, network, volume, biến môi trường, healthcheck, secrets và dữ liệu bền vững trong môi trường phát triển hoặc kiểm thử tích hợp.

## 1. Điểm khác biệt cốt lõi: ai quyết định vị trí dữ liệu?

Hình dung một service có thư mục `/app/data` bên trong container:

```text
Container: /app/data
       │
       ├── Bind mount ──► /home/dev/project/data  (đường dẫn host cụ thể)
       │
       ├── Named volume ─► Docker Engine quản lý nơi lưu volume "app_data"
       │
       └── Tmpfs ───────► Vùng lưu trữ tạm gắn với vòng đời container
```

**Bind mount** là cách gắn một file hoặc thư mục có sẵn ở phía host vào đường dẫn trong container. Người vận hành chọn **đường dẫn nguồn** và tự chịu trách nhiệm tạo, phân quyền, sao lưu, dọn thư mục host.

**Docker volume** là đối tượng được đặt tên hoặc định danh riêng trong Docker Engine. Với local volume driver mặc định, Engine chọn nơi lưu trong vùng dữ liệu của daemon; với volume driver/plugin khác, backend có thể là hệ lưu trữ khác. Người dùng quản lý qua các lệnh `docker volume ...` và khai báo `volumes:` của Compose, thay vì tự chỉnh trực tiếp thư mục lưu nội bộ của Docker.

**Tmpfs mount** là một mount tạm thường dựa vào bộ nhớ ở môi trường Linux. Nội dung không được thiết kế để giữ qua việc container dừng/xóa; không phải named volume và không phải thư mục host. Tmpfs có thể chịu ảnh hưởng của bộ nhớ/swap và cấu hình host, nên **không mặc định là nơi lưu secrets an toàn tuyệt đối**.

| Tiêu chí | Bind mount | Named volume (Docker-managed) | Tmpfs |
| --- | --- | --- | --- |
| Nguồn dữ liệu | File/thư mục host do bạn chỉ định | Volume object do Docker Engine quản lý | Mount tạm trong môi trường container |
| Ví dụ nguồn | `./src`, `./host-data`, `/srv/project/data` | `db_data`, `cache_data` | Không có đường dẫn nguồn bền vững trên host |
| Vị trí quản lý | Do người vận hành quyết định | Docker/volume driver quyết định | Hệ điều hành/runtime quản lý mount tạm |
| Sau khi **container bị xóa** | File host vẫn tồn tại nếu không bị xóa riêng | Named volume thường vẫn tồn tại | Nội dung mất |
| Sau `docker compose down` thông thường | Giữ file host | Giữ named volume | Không giữ dữ liệu tmpfs |
| Sau `docker compose down --volumes` | Không xóa thư mục bind mount | **Có thể xóa named volume managed được khai báo** | Nội dung đã mất theo container |
| Chia sẻ với container khác | Có, khi cùng mount đường dẫn host phù hợp | Có, khi cùng mount volume | Không dùng như phương thức chia sẻ dữ liệu bền vững |
| Quan sát từ host | Trực tiếp tại đường dẫn host | Qua Docker API, container hoặc vị trí do driver quản lý | Không phải dữ liệu lâu dài để duyệt từ host |
| Phù hợp với | Mã nguồn, config dev, dữ liệu đầu vào do host quản lý | Database, uploads, dữ liệu ứng dụng bền vững | Scratch, tệp tạm không cần giữ |
| Rủi ro nổi bật | Phụ thuộc đường dẫn, quyền và rủi ro tác động lên file host | Dọn nhầm volume, nhầm tên volume, thiếu backup | Mất dữ liệu khi container dừng, áp lực bộ nhớ |

**Lưu ý:** Cả bind mount lẫn volume có thể được gắn ở chế độ chỉ đọc. Cả hai đều không phải cơ chế sao lưu hoặc phân quyền độc lập theo mặc định. Việc dữ liệu tồn tại sau `down` không có nghĩa nó được nhân bản sang máy khác, chống hỏng đĩa hoặc được bảo vệ khỏi thao tác xóa nhầm.

## 2. Nhận biết qua cú pháp Compose: `source` là đường dẫn hay tên volume?

### 2.1. Dạng ngắn

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - ./source-code:/workspace            # bind mount
      - app_data:/var/lib/app                # named volume

volumes:
  app_data:
```

- `./source-code` là một **đường dẫn tương đối**, nên được hiểu là bind mount theo quy tắc Compose. Nó được giải quyết thành đường dẫn host dựa trên thư mục cơ sở của cấu hình Compose.
- `app_data` là **tên volume**, không phải thư mục `app_data` nằm cạnh file Compose. Compose tạo hoặc tìm volume managed tương ứng với project.
- `/workspace` và `/var/lib/app` là **đường dẫn đích bên trong container**. Hai mount ở hai đích khác nhau không ghi đè nhau.

Nếu viết `- /var/lib/app` mà không có source, đó là một **anonymous volume**: Docker tạo volume không có tên ổn định do người dùng chọn. Đừng nhầm cách viết này với named volume, cũng không nên dùng cho dữ liệu cần được tái gắn theo tên một cách rõ ràng.

### 2.2. Dạng dài — rõ nghĩa và dễ review hơn

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./source-code
        target: /workspace
        read_only: true
        bind:
          create_host_path: false

      - type: volume
        source: app_data
        target: /var/lib/app

      - type: tmpfs
        target: /run/temporary
        tmpfs:
          size: 16777216

volumes:
  app_data:
```

Trong dạng dài, `type` nêu rõ mount loại gì:

- `type: bind` cần `source` là đường dẫn file/thư mục host. `create_host_path: false` giúp phát hiện nguồn chưa có thay vì âm thầm tạo một thư mục sai; nên dùng cho các mount quan trọng khi phiên bản Compose hỗ trợ. `read_only: true` ngăn container ghi qua mount đó theo quyền mount thông thường.
- `type: volume` tham chiếu `source: app_data` là volume Docker. `target` là thư mục ứng dụng sẽ đọc/ghi. Ở cấu hình này, quyền ghi vẫn phụ thuộc UID/GID, user chạy process và filesystem thực.
- `type: tmpfs` không dùng một named volume hay thư mục host làm `source`. `size: 16777216` là ví dụ giới hạn kích thước mount tạm ở mức 16 MiB; cần kiểm tra khả năng hỗ trợ của runtime và platform.

Dạng dài đặc biệt hữu ích cho người đọc bài review YAML: không cần đoán `./cache:/data` và `cache:/data` khác nhau thế nào chỉ từ vài ký tự.

### 2.3. Đường dẫn tương đối không đơn giản là thư mục terminal hiện tại

Thông thường Compose giải quyết nguồn bind mount tương đối từ thư mục cơ sở của Compose project/tệp Compose đầu tiên. Khi sử dụng nhiều tệp `-f` hoặc `--project-directory`, hãy xác minh đường dẫn thực:

```bash
docker compose -p mount-lab -f compose.yaml config --quiet
docker compose -p mount-lab -f compose.yaml config
```

Output `config` thường chuẩn hóa `source` của bind mount thành đường dẫn tuyệt đối, trong khi named volume vẫn là tham chiếu volume ở cấp Compose. Khi Docker daemon nằm trên host từ xa hoặc chạy trong máy ảo Docker Desktop, filesystem có thể khác nơi terminal nhìn thấy. Không lấy đường dẫn `/var/lib/docker/volumes/...` từ một máy Linux rồi mặc định dùng được trên Docker Desktop/Windows.

Đối với Linux, permission/ownership và SELinux/AppArmor có thể ảnh hưởng mount. Với Windows/WSL2, dấu `:` của drive letter, dấu `\` và cơ chế chia sẻ thư mục của Docker Desktop cũng là những yếu tố cần kiểm tra. Dùng dạng dài để làm rõ source và target, rồi xác minh trên Docker context thực tế.

## 3. Vòng đời và định danh named, anonymous, external volumes

### Named volume do Compose quản lý

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "lab-only"
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Nếu project name là `billing-dev`, volume managed thông thường có tên `billing-dev_db_data`. Khi `docker compose down`, container và network do project quản lý bị gỡ, nhưng **named volume vẫn còn**. Lần `up` tiếp theo cùng project và cùng khai báo có thể gắn lại volume đó, giúp dữ liệu database được bảo toàn.

Đây là lý do named volume phù hợp cho dữ liệu có trạng thái, nhưng không phải giải pháp backup hoàn chỉnh. Database cần lưu dữ liệu đúng đường dẫn do image quy định, có chính sách backup/restore và có thể cần migration schema khi đổi version image. Mật khẩu mẫu trên chỉ dành cho lab; trong dự án thật, không ghi secrets trực tiếp vào YAML.

### Anonymous volume

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - /cache
```

Docker sẽ tạo volume có ID/tên do hệ thống sinh. Một lần recreate container có thể tái sử dụng anonymous volume từ container cũ theo cơ chế Compose; tuy nhiên, sau `down` rồi `up`, anonymous volume **không có tên ổn định để tự gắn lại một cách có chủ đích**, nên dễ tạo volume mới và bỏ lại dữ liệu cũ. Khi cần kiểm soát và khôi phục theo tên, hãy khai báo **named volume**.

### External volume — tài nguyên ngoài vòng đời project

```yaml
services:
  job:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - shared_reports:/reports

volumes:
  shared_reports:
    external: true
    name: org-shared-reports
```

Volume `org-shared-reports` phải được tạo/quản lý bên ngoài Compose file này; nếu không có, `up` sẽ báo lỗi thay vì tự tạo. Compose **không xóa external volume** bằng `down`, kể cả khi có `--volumes`. Tính năng này phù hợp khi nhiều project được **chủ động** cho phép dùng chung dữ liệu, nhưng cần quy định quyền truy cập, locking, backup và chủ sở hữu dọn dẹp.

Đừng nhầm `name: org-shared-reports` trên một volume **managed** với `external: true`. Thuộc tính `name` cố định làm volume không mang project prefix, nhưng **không tự thay đổi cơ chế sở hữu/xóa** của một tài nguyên managed. Hai project vô tình trỏ cùng tên có thể đụng nhau hoặc chia sẻ dữ liệu ngoài ý muốn. Với tài nguyên cần cô lập, ưu tiên tên tự sinh theo project; với tài nguyên cần chia sẻ, khai báo và quản lý external có kiểm soát.

## 4. Phòng lab: tự kiểm tra vị trí và vòng đời của ba loại mount

Lab dùng một container Alpine với ba mount: một bind mount để quan sát file trực tiếp trên host, một named volume để giữ dữ liệu qua `down/up`, và một tmpfs để chứng minh dữ liệu tạm biến mất khi container bị thay.

**Điều kiện:** Docker Engine/Desktop đang chạy, plugin Docker Compose V2 phù hợp và có thể pull image `alpine:3.20` nếu chưa được cache. Hãy chọn một Docker context dùng cho thực hành, không phải daemon production. Lab không publish cổng hay yêu cầu secrets.

### Bước 1 — Chuẩn bị thư mục nguồn bind mount

Tạo một thư mục thực hành mới và bên trong có `compose.yaml` cùng thư mục `host-data`:

```text
mount-compare-lab/
├── compose.yaml
└── host-data/
```

Trong Bash, Zsh hoặc WSL2:

```bash
mkdir -p host-data
```

Trong Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\host-data' | Out-Null
```

Điểm quan trọng: `host-data` là thư mục host **do người học tạo**, không phải volume Docker. Chọn một thư mục mới để không vô tình đè lên dữ liệu sẵn có.

### Bước 2 — Tạo Compose file có ba mount

Lưu thành `compose.yaml`:

```yaml
services:
  inspector:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./host-data
        target: /mnt/bind
        bind:
          create_host_path: false

      - type: volume
        source: app_data
        target: /mnt/volume

      - type: tmpfs
        target: /mnt/volatile
        tmpfs:
          size: 16777216

volumes:
  app_data:
```

Không khai báo `container_name`: Compose sẽ tự đặt tên dựa trên project, dễ chạy nhiều lab mà không va chạm. Không cần `ports` vì service chỉ được truy cập qua `docker compose exec`. Named volume `app_data` nằm dưới khóa `volumes:` cấp cao nhất, khác với các mount cụ thể dưới `services.inspector.volumes`.

### Bước 3 — Xem cấu hình hiệu lực trước khi tạo tài nguyên

```bash
docker context show
docker compose version
docker compose -p mount-compare-lab -f compose.yaml config --quiet
docker compose -p mount-compare-lab -f compose.yaml config
```

Đọc phần mount của service `inspector` trong output `config`:

- `/mnt/bind` có `type: bind` và source là đường dẫn tuyệt đối trỏ đến `host-data`.
- `/mnt/volume` có `type: volume` với nguồn từ named volume `app_data`.
- `/mnt/volatile` có `type: tmpfs` và giới hạn kích thước như cấu hình.

Lệnh `config` không tạo container hoặc đảm bảo mount đã thành công. Nếu phiên bản Compose CLI/Engine không hỗ trợ một trường, hãy kiểm tra lỗi do parser trả về; đừng kết luận về dữ liệu khi chưa xác định runtime hỗ trợ `tmpfs`.

### Bước 4 — Tạo container và ghi dữ liệu vào từng mount

```bash
docker compose -p mount-compare-lab -f compose.yaml up -d
docker compose -p mount-compare-lab -f compose.yaml ps

docker compose -p mount-compare-lab -f compose.yaml exec -T inspector \
  sh -c 'printf "bind-stays\n" > /mnt/bind/bind.txt; printf "volume-stays\n" > /mnt/volume/volume.txt; printf "tmpfs-only\n" > /mnt/volatile/tmpfs.txt'
```

Đọc lại từ bên trong container:

```bash
docker compose -p mount-compare-lab -f compose.yaml exec -T inspector \
  sh -c 'cat /mnt/bind/bind.txt; cat /mnt/volume/volume.txt; cat /mnt/volatile/tmpfs.txt'
```

Kỳ vọng:

```text
bind-stays
volume-stays
tmpfs-only
```

Từ host, hãy mở tệp `host-data/bind.txt` bằng trình soạn thảo hoặc lệnh đọc file. Nó có nội dung `bind-stays` vì bind mount đang dùng **chính thư mục host**. Ngược lại, bạn sẽ không thấy thư mục `app_data` tự xuất hiện ngay bên cạnh `compose.yaml`: named volume được Docker Engine quản lý theo tên volume.

### Bước 5 — Xác định volume và mount mà Docker đã tạo

```bash
docker volume ls --filter label=com.docker.compose.project=mount-compare-lab
docker volume inspect mount-compare-lab_app_data
docker compose -p mount-compare-lab -f compose.yaml ps -q inspector
```

Với Compose naming mặc định, volume thật thường là `mount-compare-lab_app_data`. `docker volume inspect` cho biết driver, mountpoint và nhãn của volume. Trên Docker Desktop, mountpoint có thể là đường dẫn **bên trong VM của Docker**, không phải thư mục duyệt được bằng File Explorer hoặc Finder.

Để xem các mount của container, lấy ID từ `ps -q` rồi thay vào lệnh sau:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

`CONTAINER_ID` là placeholder cần thay, không phải một chuỗi cố định. Trong output `.Mounts`, tìm các bản ghi có `Type` là `bind`, `volume` và `tmpfs`; `Source`/`Destination` cho biết nguồn và đích tương ứng. Cách này giúp phân biệt **cấu hình mong muốn** (`docker compose config`) với **mount thật đang được daemon gắn vào container** (`docker inspect`).

### Bước 6 — Hạ và dựng lại project, kiểm tra dữ liệu nào còn

```bash
docker compose -p mount-compare-lab -f compose.yaml down

# Dựng lại cùng project và cùng Compose file
docker compose -p mount-compare-lab -f compose.yaml up -d

docker compose -p mount-compare-lab -f compose.yaml exec -T inspector \
  sh -c 'cat /mnt/bind/bind.txt; cat /mnt/volume/volume.txt; if test -e /mnt/volatile/tmpfs.txt; then echo "unexpected tmpfs data"; else echo "tmpfs is empty"; fi'
```

Kỳ vọng:

```text
bind-stays
volume-stays
tmpfs is empty
```

**Vì sao?**

1. Bind mount vẫn trỏ về `./host-data` trên host; `down` không xóa thư mục đó.
2. `app_data` là named volume managed. `down` thông thường không xóa nó; cùng project name khiến lần `up` kế tiếp gắn lại đúng volume.
3. Tmpfs thuộc vòng đời container/mount tạm. Sau khi container cũ bị dừng/xóa rồi tạo mới, `/mnt/volatile/tmpfs.txt` không còn.

Đây là phép thử cốt lõi để thấy **vị trí dữ liệu**, không chỉ tên trường YAML, quyết định vòng đời. Nếu kết quả khác, trước tiên kiểm tra đúng Docker context, project name, nguồn mount và lỗi ghi file từ các bước trước.

### Bước 7 — Dọn container/network mà không xóa dữ liệu bền vững

```bash
docker compose -p mount-compare-lab -f compose.yaml down
docker volume inspect mount-compare-lab_app_data
```

Lệnh inspect sau `down` vẫn phải thấy named volume. Tệp `host-data/bind.txt` vẫn ở host. Lab không yêu cầu xóa chúng ngay. Nếu muốn dọn triệt để sau khi **xác nhận được phép mất dữ liệu**, hãy xem lại phần vòng đời và sao lưu dưới đây trước khi sử dụng lệnh phá hủy dữ liệu.

## 5. Các lệnh dọn dẹp có tác động khác nhau

| Thao tác | Bind mount của project | Named volume managed | Tmpfs |
| --- | --- | --- | --- |
| `docker compose stop` | File host còn | Volume còn | Không dựa vào dữ liệu tmpfs sau khi container bị dừng |
| `docker compose start` | Gắn theo container cũ | Gắn theo container cũ | Dữ liệu tmpfs trước đó không được bảo đảm còn |
| `docker compose restart` | File host còn | Volume còn | Không sử dụng tmpfs để lưu dữ liệu cần vượt qua restart |
| `docker compose down` | Không xóa file/thư mục host | Giữ named volume | Container bị xóa, dữ liệu tạm mất |
| `docker compose down --volumes` | Không xóa bind source trên host | **Xóa các named volume managed được khai báo** nếu xóa được; còn ảnh hưởng tới anonymous volumes | Không có dữ liệu lâu dài |
| `docker volume rm <name>` | Không tác động trực tiếp tới bind source | Có thể xóa đúng volume chỉ định nếu không còn được container sử dụng | Không liên quan |
| `docker volume prune` | Không xóa bind source | Có nguy cơ xóa các volume không còn được sử dụng, tùy tùy chọn và phiên bản Docker | Không liên quan |

**Không dùng `down --volumes` như cách “reset container” khi dữ liệu cần giữ.** Tùy chọn này có thể xóa database, file upload hoặc cache quan trọng đã được đặt trong managed volumes. Tương tự, `docker system prune` và `docker volume prune` là thao tác dọn diện rộng, không phù hợp làm giải pháp mặc định cho một bài lab.

Đối với `external: true`, Compose không có quyền xóa vòng đời tài nguyên đó bằng `down --volumes`. Nhưng nếu người vận hành dùng `docker volume rm` thủ công thì external volume vẫn có thể bị xóa sau khi không còn container giữ nó. `external` xác định **ai chịu trách nhiệm quản lý**, không tạo một khóa chống xóa ở Docker Engine.

Đối với bind mount, `down --volumes` không xóa thư mục nguồn. Tuy nhiên **container hoặc script có quyền ghi** có thể sửa/xóa file host **trong khi đang chạy**. Nguy cơ mất dữ liệu của bind mount đến từ thao tác ghi hoặc xóa trên host/through mount, không chỉ từ `down`.

## 6. Khác biệt về nội dung ban đầu khi mount chồng lên đường dẫn có sẵn

Giả sử image đã có file `/app/default.conf` và thư mục `/app/data` chứa một số dữ liệu mẫu. Khi mount vào những đường dẫn đó:

- **Bind mount:** nội dung của file/thư mục host được hiển thị tại đích. Dữ liệu ban đầu trong image ở đích đó bị che khuất trong container đang mount; không có cơ chế copy dữ liệu ban đầu từ image sang host khi mount bind.
- **Named volume mới, còn rỗng:** khi mount lần đầu vào thư mục container có dữ liệu sẵn, Docker có thể **sao chép dữ liệu ban đầu của thư mục đó vào volume** theo cơ chế mặc định. Đây thường được gọi là copy-up/population; không được nhầm nó với một quy trình backup.
- **Named volume đã có dữ liệu:** nội dung của volume được hiển thị ở đích; dữ liệu image nằm bên dưới mount không trực tiếp thấy được.
- **Tmpfs:** khi được gắn vào đích, nó thể hiện một vùng tạm, che nội dung vốn có ở đích trong container tương tự các mount khác.

Trong Compose, có thể yêu cầu **không sao chép** nội dung image vào một volume mới bằng tùy chọn `nocopy`:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: volume
        source: app_data
        target: /app/data
        volume:
          nocopy: true

volumes:
  app_data:
```

Không nên bật `nocopy: true` chỉ vì muốn volume “rỗng sạch” trong một ứng dụng bất kỳ. Nhiều image dựa vào cơ chế khởi tạo dữ liệu lần đầu; thay đổi có thể làm ứng dụng không tìm thấy file cần thiết. Cần hiểu image và đường dẫn đích thực tế trước khi dùng.

## 7. Quyền truy cập và an toàn: bind mount dễ chạm trực tiếp host

### Quyền ghi và quyền sở hữu

Đối với cả bind mount và named volume, tiến trình container thực thi dưới một UID/GID cụ thể. Nếu UID/GID đó không có quyền trên nguồn dữ liệu, ứng dụng có thể báo `Permission denied` dù Compose YAML hoàn toàn hợp lệ. Chạy container dưới `root` để vượt quyền một cách máy móc có thể tạo file host thuộc root hoặc nới rủi ro bảo mật.

Với bind mount chứa mã nguồn hoặc file cấu hình, ưu tiên `read_only: true` khi ứng dụng chỉ cần đọc:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./config/app.conf
        target: /etc/app/app.conf
        read_only: true
        bind:
          create_host_path: false
```

Đây là **mẫu cấu hình**, đòi `./config/app.conf` thật sự tồn tại trước khi `up`. Nếu không, `create_host_path: false` giúp fail sớm thay vì tạo sai loại đường dẫn. `read_only` chỉ giới hạn truy cập ghi qua mount trong container; nó không ngăn một tiến trình có quyền trực tiếp trên host sửa tệp đó.

### Mount nhầm đường dẫn nhạy cảm

Không bind mount rộng cả thư mục home, thư mục chứa credential, Docker socket `/var/run/docker.sock` hoặc root filesystem vào container mà không có lý do và kiểm soát bảo mật đặc biệt. Khi container có quyền ghi trên bind mount, nó có thể sửa hoặc xóa file host trong phạm vi quyền được cấp. Mount Docker socket cho phép thao tác với daemon và là một mức quyền rất cao, không phải biện pháp tiện dụng vô hại.

Nếu dùng SELinux trên host Linux, có trường hợp bind mount cần nhãn phù hợp, thường được biểu diễn bằng option `z`/`Z` ở cú pháp mount. Các option đó có thể relabel dữ liệu host và ảnh hưởng container khác; không thêm bừa bãi vào mount của thư mục hệ thống. Kiểm tra chính sách host và tác động trước khi áp dụng.

### Tmpfs không thay cho secret store

Tmpfs phù hợp với file tạm cần tránh ghi bền vững ra thư mục host hoặc layer ghi container. Nhưng dữ liệu tmpfs có thể chịu ảnh hưởng của cơ chế swap/host memory và vẫn được tiến trình có quyền truy cập mount đọc được. Nếu cần cấp password, token hoặc khóa ứng dụng, hãy dùng cơ chế **Compose secrets / secret store** phù hợp, phân quyền tối thiểu và hạn chế log nội dung. Việc chọn tmpfs không tự biến file thành secret được quản lý an toàn.

## 8. Hiệu năng và tính di động giữa local, CI, Docker Desktop

**Bind mount** có ưu thế cho vòng lặp lập trình: sửa file trên host và thấy container dùng lại nội dung, phù hợp cho code, template, bộ dữ liệu test. Trên Docker Desktop, mount file từ filesystem của host vào VM/container có thể có độ trễ hoặc hành vi theo dõi thay đổi file khác so với Linux native. Khi có hiệu năng I/O thấp, cần đo đạc theo cấu hình cụ thể, không kết luận mọi bind mount đều chậm hay mọi named volume đều nhanh hơn.

**Named volume** tách vị trí lưu khỏi cấu trúc thư mục source, thường phù hợp cho database và dữ liệu ứng dụng cần tồn tại qua recreate. Tuy nhiên, local volume mặc định vẫn nằm trên Docker daemon tương ứng. Chuyển Compose project sang daemon khác **không tự chuyển dữ liệu**. CI runner dùng daemon mới mỗi lần có thể tạo lại named volume rỗng, dù tên Compose giống hệt.

**Tmpfs** giảm việc lưu lâu dài dữ liệu scratch nhưng tiêu thụ tài nguyên bộ nhớ/host; không phù hợp cho database, file upload cần giữ hoặc artifact build phải tồn tại sau khi container tắt. Khả năng hỗ trợ và các tùy chọn như `size` có thể phụ thuộc nền tảng, đặc biệt với Windows containers hoặc môi trường Docker không phải Linux.

| Tình huống | Lựa chọn thường phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Hot reload code ở local | Bind mount thư mục source | Quyền file, file watcher, hiệu năng trên Docker Desktop |
| Config chỉ đọc từ host | Bind mount file read-only | File tồn tại, đường dẫn đúng, không lộ secrets |
| Dữ liệu PostgreSQL/MySQL cần giữ | Named volume | Đường dẫn image, backup, quyền ghi, migration schema |
| Dữ liệu test cần cô lập từng job CI | Named volume theo project/job hoặc bind vào thư mục riêng của job | Project name duy nhất, cleanup sau test, không chia sẻ nhầm |
| Cache dự án có thể tái tạo | Named volume hoặc bind mount có chính sách | Có được phép dùng chung và xóa không, invalidation thế nào |
| Scratch nhỏ không cần tồn tại | Tmpfs | Kích thước, giới hạn tài nguyên, platform |
| Chia sẻ dữ liệu giữa nhiều project | External volume có chủ sở hữu | Truy cập đồng thời, locking, backup, quyền |
| Mang dữ liệu sang host/runner khác | Cơ chế backup/restore hoặc storage driver phù hợp | Dữ liệu không tự di chuyển chỉ vì dùng cùng tên Compose |

Trong CI, một bài kiểm thử thành công nên tự tạo dữ liệu đầu vào và volume cần thiết từ cấu hình được kiểm soát, tránh phụ thuộc vào một volume hoặc thư mục host mà chỉ máy tác giả có sẵn. Tên project riêng giúp cô lập named volumes, nhưng không tự cô lập bind mount nếu nhiều job cùng trỏ tới một đường dẫn host.

## 9. Sao lưu và phục hồi named volume có kiểm chứng

Docker-managed volume không có nghĩa dữ liệu được sao lưu. Một bản sao lưu cần được lưu **ngoài volume nguồn** và kiểm tra khả năng khôi phục. Khi sao lưu database, nên dùng công cụ snapshot/backup phù hợp hoặc tạm dừng writer để có trạng thái nhất quán; sao chép file khi tiến trình database đang ghi có thể tạo bản backup không sử dụng được.

Ví dụ **minh họa dành cho Bash/WSL2** để sao lưu volume của lab sau khi đã `down` và xác nhận có dữ liệu:

```bash
mkdir -p backups

docker run --rm \
  --mount type=volume,source=mount-compare-lab_app_data,target=/data,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.20 \
  tar -czf /backup/app_data.tgz -C /data .
```

Đoạn này dùng container Alpine tạm để đọc volume `mount-compare-lab_app_data` **chỉ đọc** và ghi archive ra thư mục `backups` trên host. Trước khi chạy, cần kiểm tra chính xác tên volume và đường dẫn host, nhất là với Docker Desktop, shell Windows và Docker context từ xa. Không mặc định cú pháp `$(pwd)` của Bash phù hợp với PowerShell.

Kiểm tra archive có được tạo và đọc được:

```bash
tar -tzf backups/app_data.tgz
```

Liệt kê archive là bước kiểm tra sơ bộ, chưa đủ chứng minh restore thực sự thành công. Với dữ liệu quan trọng, cần **thử khôi phục sang một volume/test project khác**, kiểm tra nội dung và quyền, rồi mới dựa vào bản sao lưu cho thay đổi phá hủy. Không khôi phục đè vào volume đang được database sử dụng.

Bind mount thường được sao lưu bằng công cụ backup của filesystem host tại đường dẫn nguồn, còn external volume cần tuân theo quy trình của bên sở hữu nó. Tmpfs không phải dữ liệu cần sao lưu vì nó được thiết kế chỉ tồn tại tạm thời.

## 10. Chẩn đoán lỗi liên quan mount và dữ liệu

| Triệu chứng | Nguyên nhân có khả năng | Hướng kiểm tra |
| --- | --- | --- |
| `bind source path does not exist` | Đường dẫn host chưa tạo hoặc sai thư mục cơ sở, `create_host_path: false` đang chặn tạo ngầm | Kiểm tra `docker compose config`, đường dẫn host, context và tạo đúng nguồn trước `up`. |
| Container chạy nhưng thư mục mount rỗng | Bind vào thư mục host khác, mount che dữ liệu image, hoặc volume mới | `docker inspect ... .Mounts`, kiểm tra source/target và vòng đời dữ liệu. |
| File sửa trên host xuất hiện trong container | Bind mount trỏ đúng đường dẫn host | Đây là hành vi mong đợi; đảm bảo chỉ mount những gì container cần. |
| Dữ liệu tồn tại sau `down` nhưng mất sau `down -v` | Dữ liệu nằm trong managed named volume bị xóa | Không dùng `-v` khi cần giữ dữ liệu; khôi phục từ backup nếu có. |
| Dữ liệu “mất” sau khi đổi `-p` | Named volume mới có prefix project khác | Kiểm kê project/volume cũ trước; không xóa volume “cũ” khi chưa xác minh. |
| Thư mục host có file thuộc root sau khi app ghi | UID/GID trong container khác user host | Xem user của process và quyền thư mục; hạn chế chạy root không cần thiết. |
| `Permission denied` khi ghi vào volume | Quyền POSIX/UID/GID, policy SELinux, read-only mount hoặc driver | Inspect mount, kiểm tra user, mode, nhãn và quyền bên trong container. |
| Tệp bên trong image không nhìn thấy sau mount | Mount đang che nội dung của image ở target | Đánh giá target; với volume mới xem cơ chế copy-up/`nocopy`. |
| Tmpfs trở về rỗng sau recreate | Đúng vòng đời của tmpfs | Chuyển dữ liệu cần giữ sang volume/bind mount. |
| Container hoạt động local nhưng CI không tìm thấy file | Bind mount phụ thuộc đường dẫn host/workdir hoặc runner khác | Xác định đường dẫn cơ sở, kiểm tra file có được cấp trong CI, cân nhắc data volume/fixtures. |
| Thấy `/var/lib/docker/volumes/...` nhưng không mở được từ host | Vùng dữ liệu do daemon/VM quản lý | Dùng `docker volume inspect`, container tạm hoặc công cụ backup phù hợp; không sửa trực tiếp dữ liệu nội bộ của daemon. |
| Hai project vô tình dùng chung dữ liệu | Volume `name` cố định, external volume chung hoặc cùng bind source | Kiểm tra tên resource thực và vị trí nguồn; tách theo project/job nếu cần cô lập. |

Trình tự điều tra nên là: **đúng context/project → Compose config hiệu lực → Docker inspect mounts → quyền và nội dung thực tế → vòng đời lệnh dọn**. Khi gặp sự cố, không nên đổi sang `privileged`, chmod `777` hoặc dùng prune diện rộng ngay lập tức; các bước đó dễ làm mất dấu lỗi gốc hoặc tăng rủi ro bảo mật.

## 11. Checklist và câu hỏi tự kiểm tra

- [ ] Phân biệt bind mount là đường dẫn host cụ thể, named volume là đối tượng Docker quản lý, tmpfs là vùng dữ liệu tạm.
- [ ] Nhận diện `./data:/data` là bind mount còn `data:/data` là named volume nếu `data` được khai báo phù hợp.
- [ ] Biết dùng cú pháp `type: bind`, `type: volume` và `type: tmpfs` để tránh hiểu nhầm source/target.
- [ ] Biết named volume managed thường được đặt tên theo project; `external: true` làm rõ việc quản lý tài nguyên ngoài vòng đời project.
- [ ] Hiểu dữ liệu bind/named volume có thể tồn tại qua `down/up`, còn tmpfs không.
- [ ] Biết `down --volumes` có thể xóa named volume managed và anonymous volume; không dùng khi chưa chắc dữ liệu được phép mất.
- [ ] Biết dùng `docker compose config`, `docker volume inspect` và `docker inspect .Mounts` để xác nhận đường dẫn/tài nguyên thực.
- [ ] Phân biệt copy-up của named volume mới với việc bind mount che nội dung image.
- [ ] Hiểu rủi ro quyền ghi từ container lên host, UID/GID, mount read-only và bảo mật secrets.
- [ ] Có thể chọn mount phù hợp cho code hot reload, dữ liệu database, CI test fixtures và scratch.
- [ ] Biết local named volume không tự nhân bản hoặc sao lưu sang Docker daemon khác.

**Câu hỏi 1:** Hai service Compose cùng dùng `app_data:/var/lib/app` ở **hai project khác tên** và không đặt `volumes.app_data.name` cố định. Chúng có dùng chung dữ liệu không? **Thông thường không**: Compose tạo tên managed volume theo project; hãy kiểm tra volume thực để xác nhận.

**Câu hỏi 2:** Sau `docker compose down` và `up`, tệp trong `./host-data` còn, tệp trong `app_data` còn, nhưng tệp ở `tmpfs` mất. Đó có phải lỗi không? **Không.** Đây là vòng đời dự kiến của ba mount.

**Câu hỏi 3:** Bạn muốn mount một file cấu hình do developer sửa được từ host nhưng container chỉ cần đọc. Chọn gì? **Bind mount file với `read_only: true`**, kiểm tra source tồn tại và giới hạn quyền truy cập.

**Câu hỏi 4:** Database dùng named volume nên có cần backup không? **Có.** Named volume giúp dữ liệu tồn tại qua việc tạo/xóa container, nhưng không bảo vệ khỏi lỗi ứng dụng, thao tác xóa volume, hỏng host hoặc sự cố storage.

**Câu hỏi 5:** Cùng một Compose file chạy trên laptop và CI runner có tự dùng chung named volume không? **Không.** Volume thuộc Docker daemon/storage backend tương ứng; muốn chia sẻ hay chuyển dữ liệu cần thiết kế nguồn lưu/backup/restore phù hợp.

**Kết luận:** Chọn mount trong Compose không chỉ là chọn cú pháp ngắn hay dài, mà là chọn **ranh giới sở hữu và vòng đời dữ liệu**. Bind mount trao quyền truy cập tới một đường dẫn host cụ thể; Docker-managed volume tách dữ liệu khỏi cấu trúc source code và giúp giữ trạng thái qua recreate; tmpfs dành cho dữ liệu tạm không cần lưu. Luôn kiểm tra cấu hình hiệu lực và mount thật, rồi xác định rõ điều gì được giữ, điều gì được phép xóa, và ai chịu trách nhiệm sao lưu trước khi vận hành stack nhiều container.
