# Volume hoặc network do project tạo so với tài nguyên external

## 1. Cùng dùng Docker volume/network nhưng khác trách nhiệm quản lý

Một ứng dụng Docker Compose thường dùng **volume** để lưu trạng thái và **network** để kết nối service. Compose có thể tạo những tài nguyên đó như một phần của **project**, hoặc tham chiếu **tài nguyên đã tồn tại** mà bên ngoài project chịu trách nhiệm cấp phát, sao lưu, phân quyền và xóa.

Hai kiểu khai báo nhìn tương tự nhưng có vòng đời khác nhau:

```yaml
# Volume do project Compose quản lý:
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - app_data:/data
volumes:
  app_data:
```

```yaml
# Volume có sẵn, được quản lý bên ngoài project:
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - app_data:/data
volumes:
  app_data:
    external: true
    name: company-app-data
```

Trong ví dụ thứ nhất, Compose có thể tạo volume `tenproject_app_data`. Trong ví dụ thứ hai, Compose yêu cầu volume có tên thật `company-app-data` **đã tồn tại trên Docker Engine đang kết nối**; nếu chưa có, `up` báo lỗi chứ không tự tạo dữ liệu trống.

Điểm rất dễ nhầm:

- **`name` quyết định tên thật** của Docker resource, không tự thay đổi quyền quản lý vòng đời.
- **`external: true` xác định resource được cấp phát/quản lý bên ngoài project**, Compose chỉ tham chiếu.
- `docker compose down` mặc định giữ named volumes do project quản lý nhưng thường dọn networks của project.
- `docker compose down --volumes` (hoặc `-v`) có thể xóa named volumes **do project quản lý**, song không xóa volume đã khai báo external.
- External không tự tạo backup, HA, quyền truy cập hay bảo đảm cùng dữ liệu giữa hai Docker hosts.

```mermaid
flowchart LR
    P["Compose project"] --> M["Managed resources"]
    P --> E["External resources"]
    M --> V["Volume: project_data"]
    M --> N["Network: project_default"]
    E --> EV["Existing volume: shared-data"]
    E --> EN["Existing network: shared-backend"]
    V -->|"down giữ; down -v có thể xóa"| C["Compose lifecycle"]
    N -->|"down thường xóa"| C
    EV --> X["Lifecycle của đơn vị cấp phát"]
    EN --> X
```

**Mục tiêu bài:** phân biệt ownership, cách đặt tên, hành vi `up`/`down`/`down -v`, tình huống hai project dùng chung tài nguyên, các giới hạn liên host và quy trình kiểm tra an toàn.

## 2. Đối tượng được quản lý ở phạm vi nào?

| Đối tượng | Vai trò | Ví dụ |
|---|---|---|
| **Compose project** | Nhóm services và resources được mô tả trong một cấu hình triển khai | `shop-dev` |
| **Service** | Mẫu tạo container, image, command, mount và network | `api`, `worker` |
| **Named volume** | Vùng dữ liệu theo Docker volume driver | `shop-dev_db_data` |
| **Network** | Kết nối giữa những container được tham gia | `shop-dev_default` |
| **Managed resource** | Resource Compose tạo/quản lý theo khai báo | `volumes: db_data:` |
| **External resource** | Resource Docker đã có, Compose chỉ tham chiếu | `external: true` |

Compose là lớp khai báo dùng **Docker Engine**, không phải hệ thống filesystem hay mạng độc lập. Tài nguyên được liệt kê và inspect bằng:

```bash
docker context show
docker volume ls
docker network ls
docker compose ps -a
```

Toàn bộ tài nguyên tồn tại theo **Docker Engine mà context hiện tại đang kết nối**. Nếu CLI ở laptop điều khiển server từ xa, volume và network được tạo trên Engine của server, không phải laptop.

### 2.1. Một resource được nhiều project tham chiếu chưa chắc có một owner rõ ràng

Nếu hai project cùng sử dụng một external volume, Compose không định đoạt project nào “sở hữu” dữ liệu. Cần có đơn vị vận hành hoặc hạ tầng quyết định việc cấp phát, backup, quota, phân quyền và xóa. Nhãn như `com.docker.compose.project` trên managed resources hỗ trợ nhận diện, **không phải cơ chế bảo vệ dữ liệu**.

## 3. Tên logic Compose và tên resource thật

File:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - data:/data
    networks:
      - backend
volumes:
  data:
networks:
  backend:
```

Nếu project tên `shop-dev`, resource managed thông thường có tên thật:

```text
shop-dev_data       # Docker volume
shop-dev_backend    # Docker network
```

`data` và `backend` trong file là **khóa logic** để service tham chiếu. Khi kiểm tra trên Docker Engine, phải dùng tên thật:

```bash
# Ví dụ chỉ chạy sau khi đã up project shop-dev tương ứng.
docker volume inspect shop-dev_data
docker network inspect shop-dev_backend
```

Project name có thể được xác định bằng `-p`, biến môi trường, top-level `name:` hoặc tên thư mục theo quy tắc ưu tiên của Compose. Trong phần lab bên dưới dùng `-p` để đảm bảo tên dễ nhận biết.

### 3.1. `name:` không đồng nghĩa `external: true`

```yaml
volumes:
  data:
    name: important-data

networks:
  backend:
    name: important-backend
```

`name` chỉ yêu cầu **tên tài nguyên thực không bị thêm prefix project**. Khi chưa khai báo external, chúng vẫn có thể là resources do Compose quản lý:

- `docker compose up` có thể tạo tài nguyên mang tên cố định.
- `docker compose down` có thể dọn managed network mang tên cố định.
- `docker compose down --volumes` có thể xóa managed named volume mang tên cố định và dữ liệu của nó.

Vì vậy việc đặt `name: important-data` rồi cho rằng `down -v` sẽ không xóa dữ liệu là **giả định nguy hiểm**. Nếu project chỉ được phép *sử dụng* volume do hệ thống khác cấp phát, cần khai báo `external: true` đúng ý định.

### 3.2. `name` trong resource external

```yaml
volumes:
  data:
    external: true
    name: shared-real-volume

networks:
  backend:
    external: true
    name: shared-real-network
```

Khi đó service vẫn dùng tên logic `data`/`backend`, nhưng Compose tìm **đúng tên thật** `shared-real-volume` và `shared-real-network`. Không tự thêm prefix project vào chúng.

## 4. Managed volume: tồn tại qua container recreate nhưng có thể bị dọn

Một named volume được Compose quản lý:

```yaml
services:
  db:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - db_data:/data
volumes:
  db_data:
    driver: local
```

Compose có thể tạo volume với driver `local` khi chạy project. Dữ liệu trong named volume **thường tồn tại khi container bị stop, remove và recreate** nếu volume không bị xóa và backend vẫn giữ dữ liệu.

Quan trọng về các lệnh:

| Lệnh | Hành vi với managed named volume |
|---|---|
| `docker compose up -d` | Tạo nếu cần và dùng lại volume đúng tên khi đã tồn tại |
| `docker compose restart` | Không có chủ đích xóa volume |
| `docker compose stop` | Dừng container nhưng không xóa volume |
| `docker compose down` | Mặc định **giữ named volume** |
| `docker compose down -v` | Yêu cầu xóa named volumes khai báo và một số anonymous volumes theo semantics Compose |
| `docker volume rm NAME` | Lệnh bên ngoài Compose, có thể xóa volume cụ thể nếu không còn bị dùng |

**Named volume không phải backup.** Nếu ổ lưu trữ hỏng hoặc volume bị xóa, dữ liệu có thể mất. Dữ liệu database cần backup nhất quán và thử khôi phục riêng.

### 4.1. Named và anonymous volume không giống nhau

Anonymous volume có thể được Docker tạo với tên ngẫu nhiên; nó khó tìm/gắn lại hơn khi container bị recreate. Khi dùng `down -v`, Compose có thể xóa anonymous volumes gắn vào các container theo phạm vi lệnh. Đừng dùng anonymous volume để lưu dữ liệu quan trọng mà không có cơ chế quản lý riêng.

### 4.2. Driver/metadata được chọn khi cấp phát

Compose-managed volume có thể khai báo `driver`, `driver_opts` và `labels` theo khả năng volume driver và Compose implementation. Các tùy chọn tạo resource phải được rà soát theo backend: không phải chọn driver `local` thì storage tự sao chép sang server khác.

Nếu volume đã tồn tại nhưng cấu hình driver/options mong muốn khác trước, không nên giả định `up` sẽ biến đổi dữ liệu lưu trữ tại chỗ một cách an toàn. Cần quy trình migration riêng.

## 5. External volume: tài nguyên đã có trước lúc `up`

Ví dụ:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: shared_data
        target: /data

volumes:
  shared_data:
    external: true
    name: company-app-data
```

Volume `company-app-data` phải tồn tại trên Docker Engine đích:

```bash
# Ví dụ cho môi trường riêng, không tự tạo tài nguyên production.
docker volume create company-app-data
docker volume inspect company-app-data
```

Compose không tạo, thay driver hoặc xóa `company-app-data` thay đơn vị vận hành. `docker compose down -v` cũng không xóa volume external này **theo ngữ nghĩa Compose**, nhưng `docker volume rm` từ bên ngoài vẫn có thể xóa khi thỏa điều kiện của Docker.

### 5.1. Không dùng thuộc tính tạo volume cùng external

Ví dụ **không hợp lệ theo Compose specification**:

```yaml
volumes:
  shared_data:
    external: true
    name: company-app-data
    driver: local
    driver_opts:
      type: none
```

Khi `external: true`, các thuộc tính định nghĩa resource ngoài `name` không nên xuất hiện; Compose có thể từ chối cấu hình như trên. Driver/options phải được cấp phát **trước đó**, ngoài vòng đời project.

### 5.2. External volume không tự di chuyển dữ liệu xuyên host

Hai Docker Engines A và B cùng có volume `company-app-data` vẫn có thể chứa dữ liệu **khác nhau** nếu mỗi Engine dùng driver `local` mặc định. `external: true` chỉ nói Compose tham chiếu resource đã có trên Engine hiện tại; nó không sao lưu, chuyển file, đồng bộ hoặc cấu hình high availability.

Muốn B có dữ liệu của A, cần backup/restore, replication database hoặc storage backend được thiết kế dùng chung.

## 6. Managed và external network

Network managed điển hình:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - backend
networks:
  backend:
    driver: bridge
```

Compose tạo network cho project và gắn container. Khi `down`, network đó thường được dọn **nếu không còn endpoint khác sử dụng**.

Với external network:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - shared_net
networks:
  shared_net:
    external: true
    name: shared-backend
```

Network `shared-backend` phải được cấp phát trước:

```bash
docker network create --driver bridge shared-backend
docker network inspect shared-backend
```

Compose chỉ kết nối container vào network có sẵn và sẽ **không xóa network external** trong `down`. Nếu external network không tồn tại, Compose báo lỗi thay vì tự tạo resource khác.

### 6.1. `external` khác `internal`

```yaml
networks:
  private_backend:
    internal: true
```

`internal: true` là lựa chọn cấu hình mạng cô lập bên ngoài theo khả năng network driver khi **tạo** network; không đồng nghĩa external. `external: true` chỉ mô tả vòng đời/sở hữu resource và **không tự bật network isolation, TLS hay authentication**.

### 6.2. External network dùng chung được, nhưng có phạm vi

Hai Compose projects trên **cùng Engine** có thể kết nối container vào cùng một external bridge network. Như vậy DNS/alias trên network có thể cho phép các service gọi nhau theo thiết kế. Tuy nhiên:

- Mỗi project không còn hoàn toàn cô lập về khả năng kết nối mạng.
- Tên service hoặc network alias giống nhau giữa các project có thể gây đụng độ/phân giải tới nhiều endpoint.
- Cần xác thực, phân quyền, TLS khi phù hợp; chia sẻ network không tự bảo vệ data.
- Bridge network trên hai Docker Engines khác nhau **không tự nối xuyên host**, kể cả cùng tên.
- Khi một project `down`, các container của project đó bị tháo nhưng network external phải còn để những project khác sử dụng.

## 7. Ma trận vòng đời: học thuộc trước khi dọn dữ liệu

| Tài nguyên | `up -d` | `down` | `down --volumes` |
|---|---|---|---|
| Container thuộc project | Tạo/chạy | Dừng/xóa | Dừng/xóa |
| Managed network | Tạo/kết nối khi cần | Thường xóa nếu không còn endpoint cản trở | Tương tự |
| **External network** | Tìm network đã có, gắn container | **Không xóa** | **Không xóa** |
| Managed named volume | Tạo khi cần hoặc gắn lại | **Giữ** | **Có thể xóa, mất dữ liệu** |
| **External named volume** | Tìm volume đã có, gắn vào container | **Giữ** | **Giữ, Compose không xóa** |
| Anonymous volume | Có thể được tạo | Không bảo đảm dễ gắn lại vào container mới | Có thể xóa |
| Bind-mounted host file | Gắn file/thư mục host | Không xóa file nguồn host | Không xóa file nguồn host |

Đây là semantics mặc định của Compose trong trường hợp thông thường; lệnh có thể thất bại nếu resource đang được container ngoài project sử dụng, driver đặc thù hoặc lỗi quyền. **Không cố xóa tài nguyên chung để “sửa” lỗi down**.

Một checklist trước khi dùng `down -v`:

1. Đọc `docker context show`: CLI đang quản lý Engine nào?
2. Đọc `docker compose config` sau merge và nội suy env.
3. Xác định volume nào chứa database, file upload hoặc dữ liệu còn cần.
4. Xác định volume nào `external: true` và ai cấp phát nó.
5. Kiểm tra `docker volume inspect`, container references và bản backup có thể khôi phục.
6. Chỉ chạy lệnh dọn có phạm vi đã được cho phép.

## 8. Lab A — Project tạo volume và network

Điều kiện: Docker Engine và Compose plugin hoạt động, có thể pull `alpine:3.20`, dùng thư mục lab riêng. Các lệnh đa dòng viết theo POSIX shell; khi dùng PowerShell, có thể gộp lệnh Docker thành một dòng. Không dùng tên volume/network của hệ thống thật.

Tạo thư mục mới `compose-resources-lab` và file `compose.managed.yaml`:

```yaml
services:
  worker:
    image: alpine:3.20
    command:
      - sh
      - -c
      - |
        if [ ! -f /data/marker.txt ]; then
          printf 'from-managed\n' > /data/marker.txt
        fi
        exec sleep 3600
    volumes:
      - type: volume
        source: data
        target: /data
    networks:
      - project_net
volumes:
  data:
networks:
  project_net:
```

`worker` ghi file `marker.txt` **chỉ khi chưa tồn tại**, rồi giữ tiến trình bằng `sleep`. Không có `external: true`: cả hai tài nguyên được quản lý theo project.

### 8.1. Kiểm tra và chạy

```bash
docker context show
docker compose -p managed-lab -f compose.managed.yaml config
docker volume ls
docker network ls

# Chỉ làm khi tên project/tài nguyên chưa thuộc workload khác.
docker compose -p managed-lab -f compose.managed.yaml up -d
docker compose -p managed-lab -f compose.managed.yaml ps
```

Tên tài nguyên dự kiến:

```text
managed-lab_data
managed-lab_project_net
```

Kiểm tra:

```bash
docker volume inspect managed-lab_data
docker network inspect managed-lab_project_net
docker compose -p managed-lab -f compose.managed.yaml exec -T worker \
  cat /data/marker.txt
```

File cần có nội dung:

```text
from-managed
```

Đường `Mountpoint` của volume thuộc Docker Engine/driver; không sửa trực tiếp dưới thư mục dữ liệu nội bộ Docker chỉ vì đã thấy đường dẫn trong `inspect`.

### 8.2. Down và recreate

```bash
docker compose -p managed-lab -f compose.managed.yaml down
docker volume inspect managed-lab_data
docker network ls

docker compose -p managed-lab -f compose.managed.yaml up -d
docker compose -p managed-lab -f compose.managed.yaml exec -T worker \
  cat /data/marker.txt
```

Sau `down` lần đầu, network managed thường được gỡ, nhưng volume `managed-lab_data` vẫn tồn tại. Lần `up` tiếp theo tạo container mới và network mới, **dùng lại volume cũ** nên file `from-managed` vẫn đọc được.

Nếu thay `down` thành `down --volumes`, managed named volume có thể bị xóa và mất file. **Không chạy `down -v` chỉ để thử trên dữ liệu có giá trị**.

Để kết thúc lab A:

```bash
docker compose -p managed-lab -f compose.managed.yaml down
docker volume inspect managed-lab_data

# Chỉ khi đã xác minh đây là volume lab có thể xóa:
# docker volume rm managed-lab_data
```

Các lệnh xóa dữ liệu được comment có chủ đích, không phải yêu cầu bắt buộc hoàn thành lab.

## 9. Lab B — Dùng volume và network external đã có

Tạo file `compose.external.yaml` **trong cùng thư mục lab**, nhưng chạy dưới tên project khác `external-lab`. Trước tiên phải tạo volume/network bằng Docker CLI; Compose sẽ chỉ tham chiếu chúng.

### 9.1. Cấp phát tài nguyên từ bên ngoài Compose

```bash
docker context show
docker volume ls
docker network ls

# Các tên sau CHỈ dành cho môi trường lab và phải chưa thuộc ai khác.
docker volume create \
  --label purpose=compose-external-lab \
  lab-share-volume

docker network create --driver bridge \
  --label purpose=compose-external-lab \
  lab-share-network

docker volume inspect lab-share-volume
docker network inspect lab-share-network
```

**Nếu tên `lab-share-volume` hoặc `lab-share-network` đã tồn tại mà bạn chưa biết owner, không thực hiện lệnh tạo hoặc xóa; chọn tên riêng cho lab rồi chỉnh tương ứng trong Compose.** Nhãn `purpose` giúp ghi chú nhưng không bảo vệ resource trước thao tác quản trị.

### 9.2. Nội dung `compose.external.yaml`

```yaml
services:
  worker:
    image: alpine:3.20
    command:
      - sh
      - -c
      - |
        if [ ! -f /data/marker.txt ]; then
          printf 'from-external\n' > /data/marker.txt
        fi
        exec sleep 3600
    volumes:
      - type: volume
        source: shared_data
        target: /data
    networks:
      - shared_net

volumes:
  shared_data:
    external: true
    name: lab-share-volume

networks:
  shared_net:
    external: true
    name: lab-share-network
```

Khi đọc cấu hình:

- `shared_data`/`shared_net` là khóa logic để service tham chiếu trong YAML.
- `lab-share-volume`/`lab-share-network` mới là **resource thật** trên Docker Engine.
- Không có tiền tố `external-lab_` trước tên external resources.
- Compose **không cấp phát** driver, subnet, metadata hay backend cho hai resource đó; chúng đã được tạo trước.
- `worker` dùng volume có sẵn và mạng có sẵn để chạy, không phụ thuộc project khác tạo network trước.

### 9.3. Kiểm tra và chạy

```bash
docker compose -p external-lab -f compose.external.yaml config
docker compose -p external-lab -f compose.external.yaml up -d
docker compose -p external-lab -f compose.external.yaml ps

docker compose -p external-lab -f compose.external.yaml exec -T worker \
  cat /data/marker.txt

docker volume inspect lab-share-volume
docker network inspect lab-share-network
```

Output nội dung file dự kiến:

```text
from-external
```

Inspect network cho biết container `worker` có endpoint trên `lab-share-network`; volume inspect xác nhận tên `lab-share-volume`. Không có nghĩa dữ liệu này được lưu trên host khác hoặc đã có backup.

### 9.4. `down --volumes` không xóa external resources

Thực hành trên **project lab**:

```bash
docker compose -p external-lab -f compose.external.yaml down --volumes

# Vẫn inspect được resource do bên ngoài project cấp phát.
docker volume inspect lab-share-volume
docker network inspect lab-share-network
```

Kỳ vọng: container của `external-lab` bị dừng/xóa, nhưng hai resource external **vẫn tồn tại**. Đây là khác biệt quan trọng với managed named volume khi dùng `down --volumes` và managed network khi dùng `down`.

Tạo lại project để kiểm tra dữ liệu cũ:

```bash
docker compose -p external-lab -f compose.external.yaml up -d
docker compose -p external-lab -f compose.external.yaml exec -T worker \
  cat /data/marker.txt
```

File `from-external` vẫn tồn tại nếu không có bên nào khác sửa/xóa volume. Nhưng ***external vẫn có thể mất dữ liệu do ổ đĩa lỗi, lệnh xóa ngoài Compose hoặc lỗi ứng dụng***.

### 9.5. Dọn riêng project và external resources

```bash
docker compose -p external-lab -f compose.external.yaml down

# Kiểm tra nguồn gốc và những container còn dùng.
docker volume inspect lab-share-volume
docker network inspect lab-share-network
docker ps -a --filter volume=lab-share-volume

# CHỈ khi chắc chắn đây là tài nguyên lab có thể xóa:
# docker volume rm lab-share-volume
# docker network rm lab-share-network
```

Lệnh `docker volume rm` có thể xóa dữ liệu không thể phục hồi nếu không có backup. `docker network rm` có thể bị từ chối khi network còn container/endpoint sử dụng. Không dùng `docker volume prune`, `docker system prune` hoặc cưỡng bức gỡ tài nguyên trên host dùng chung chỉ để dọn bài tập.

## 10. Thử hai project cùng dùng external resource

Đây là phần mở rộng tùy chọn, giúp thấy việc **chung external volume** khác với việc **chung project**. Chỉ thực hiện nếu đã hoàn thành lab B và chưa xóa `lab-share-volume`/`lab-share-network`.

Tạo file `compose.peer.yaml`:

```yaml
services:
  reader:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: shared_data
        target: /data
        read_only: true
    networks:
      - shared_net

volumes:
  shared_data:
    external: true
    name: lab-share-volume

networks:
  shared_net:
    external: true
    name: lab-share-network
```

Khởi động project `peer-lab`:

```bash
docker compose -p peer-lab -f compose.peer.yaml up -d
docker compose -p peer-lab -f compose.peer.yaml exec -T reader \
  cat /data/marker.txt
docker network inspect lab-share-network
```

`reader` có thể đọc `from-external` mà project `external-lab` đã ghi, vì cả hai tham chiếu **cùng tên Docker volume trên cùng Engine**. `read_only: true` ngăn ghi qua mount của reader, nhưng không biến backend thành immutable storage; một writer khác vẫn có thể sửa dữ liệu.

**Kiểm thử lifecycle:** ngay cả khi bạn chạy:

```bash
docker compose -p external-lab -f compose.external.yaml down --volumes

# Peer-lab vẫn là project riêng và tiếp tục tham chiếu resource.
docker compose -p peer-lab -f compose.peer.yaml ps
docker compose -p peer-lab -f compose.peer.yaml exec -T reader \
  cat /data/marker.txt
```

thì Compose của `external-lab` không xóa external volume/network. Container `reader` vẫn có thể đọc file khi hai tài nguyên còn tồn tại và backend không gặp sự cố.

Cuối cùng dừng project peer:

```bash
docker compose -p peer-lab -f compose.peer.yaml down
docker volume inspect lab-share-volume
docker network inspect lab-share-network
```

Resource external vẫn được quản trị **ngoài cả hai Compose projects**. Nếu chưa muốn xóa lab data, chỉ dừng ở bước kiểm tra; nếu muốn xóa, dùng quy trình xác nhận trong phần 9.5.

### 10.1. Không dùng shared volume như một database cluster

Việc hai container gắn cùng volume không đảm bảo:

- Hai writer có thể cập nhật cùng file mà không xảy ra race condition.
- Hai database instances có thể dùng chung một data directory để ghi đồng thời.
- Dữ liệu trên volume đã được replicate, backup hoặc tự khôi phục khi host hỏng.
- File ownership, UID/GID và quyền của các tiến trình giống nhau.

Một cách dùng thông thường là **một writer và nhiều reader** khi ứng dụng hỗ trợ consistency và file locking thích hợp. Database cần replication/failover theo thiết kế của hệ quản trị, không thể thay bằng cách mount chung.

## 11. External network cho nhiều project: DNS và bảo mật

Ví dụ hai project dùng chung network `shared-backend`:

```yaml
# Dự án cung cấp dịch vụ; đoạn minh họa về network.
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      shared_net:
        aliases:
          - learning-api

networks:
  shared_net:
    external: true
    name: shared-backend
```

```yaml
# Dự án consumer; đoạn minh họa về network.
services:
  client:
    image: alpine:3.20
    command: ["sleep", "3600"]
    networks:
      - shared_net

networks:
  shared_net:
    external: true
    name: shared-backend
```

Nếu hai project chạy trên cùng Engine, dùng **chính network có sẵn** và server lắng nghe cổng 8080, client có thể gọi `http://learning-api:8080` khi Docker DNS giải alias.

Cần hiểu các giới hạn:

1. Network alias hoạt động **trong network**, không phải hostname DNS công cộng.
2. Alias trùng ở nhiều endpoints có thể gây phân giải không ổn định; dùng tên được quản lý theo service/team.
3. Một service tham gia network chung làm tăng bề mặt kết nối nội bộ. Thiết kế auth, TLS, secret, network access policy riêng.
4. `ports:` không bắt buộc cho traffic giữa các container cùng network, nhưng việc không publish port cũng **không tự bảo đảm tất cả các client khác đều bị chặn**.
5. Network bridge tên `shared-backend` trên host A khác network cùng tên trên host B; cần multi-host networking hoặc service endpoint được quản trị.

### 11.1. Vì sao không nên chia sẻ default network của mọi project?

Network mặc định do Compose tạo có mục tiêu cô lập theo project. Buộc mọi project vào một shared network lớn có thể làm:

- Dịch vụ không liên quan có thể thấy các cổng nội bộ khác.
- Các service names chung như `db`, `api` hoặc `redis` xung đột.
- Khó kiểm soát quyền truy cập khi nhiều nhóm triển khai độc lập.
- Sự cố mạng hoặc thay đổi subnet/driver ảnh hưởng nhiều project.

Chỉ chia sẻ network khi có yêu cầu kết nối thật, cấp quyền tham gia rõ ràng và có người quản lý tên/định tuyến.

## 12. External không giải quyết bài toán khác Engine hoặc khác host

`external: true` chỉ là một **khai báo lookup resource**. Nó không phải:

- Mạng overlay tự động.
- Công cụ replicate file.
- Cơ chế đảm bảo dữ liệu bền vững qua mất host.
- Cơ chế permission/authorization tự động.
- Registry phân phối Docker volume tương tự như image.

Giả sử host A và host B cùng có `lab-share-volume` nhưng dùng driver `local` thông thường. Chúng có thể chứa những file khác nhau. Thậm chí Compose `up` trên B thành công và container được đánh dấu healthy, ứng dụng có thể khởi tạo một tập dữ liệu rỗng — **không chứng minh dữ liệu A đã được chuyển**.

Với migration:

| Nhu cầu | Giải pháp cần bổ sung |
|---|---|
| Di chuyển file của ứng dụng từ A sang B | Backup/restore hoặc công cụ sao chép có kiểm chứng checksum, quyền và consistency |
| Database phải sẵn sàng khi đổi node | Native replication/managed database, failover và kế hoạch cutover |
| Nhiều node dùng chung một backend | Remote/shared storage được thiết kế access mode/locking phù hợp |
| Kết nối service trên nhiều host | Overlay network/service discovery/ingress hoặc routing phù hợp với hạ tầng |
| Mất node không được mất dữ liệu | Backup ngoài node, replication, snapshot và thử khôi phục theo RPO/RTO |

Không nên dùng tar trực tiếp lên thư mục dữ liệu database đang ghi và mặc định bản sao nhất quán. Khi cần thay đổi backend, hãy dùng runbook theo ứng dụng và storage provider.

## 13. Dùng biến môi trường và file override mà không đổi nhầm ownership

Cấu hình thường khác giữa dev/staging/production. Ví dụ production có thể dùng external volume, còn dev dùng Compose-managed volume. Khi dùng các file Compose kết hợp, phải kiểm tra **kết quả cuối cùng sau merge**:

```bash
# Ví dụ cú pháp, yêu cầu hai file thật sự tồn tại.
docker compose -f compose.yaml -f compose.prod.yaml config
```

Đừng chỉ đọc từng file riêng lẻ rồi suy ra Compose sẽ dùng nguồn lưu trữ nào. Đặc biệt kiểm tra `volumes`, `networks`, `external`, `name`, `ports`, `driver` và `driver_opts`.

Ví dụ yêu cầu tên volume external từ environment:

```yaml
volumes:
  data:
    external: true
    name: ${DATA_VOLUME_NAME:?DATA_VOLUME_NAME_must_be_set}
```

Biểu thức `:?` yêu cầu biến `DATA_VOLUME_NAME` phải có giá trị không rỗng, nếu không Compose báo lỗi khi xử lý cấu hình. Ví dụ trên chỉ chạy khi bạn cấp đúng biến và external volume mang tên đó đã tồn tại. **Tên thật sau nội suy phải được xem lại bằng `docker compose config`** để tránh trỏ vào volume của sai môi trường.

**Phân biệt:** biến dùng nội suy cấu hình Compose được xử lý khi Compose đọc file; còn `environment:` cấp biến cho **process bên trong container**. Chúng không tự mang cùng giá trị hoặc vòng đời.

## 14. Bảo mật và vận hành nhiều project

| Tình huống | Rủi ro | Nguyên tắc xử lý |
|---|---|---|
 External volume chứa dữ liệu nhạy cảm | Service được gắn volume có thể đọc dữ liệu | Least privilege, mount read-only khi có thể, UID/GID, mã hóa và backup |
 External network có nhiều dự án | Tăng bề mặt truy cập vào service nội bộ | Segment mạng, auth/TLS, quy hoạch tên service/alias |
 Resource đã tồn tại nhưng sai backend | Compose `up` có thể sử dụng sai dữ liệu/mạng | Inspect driver, options, subnet và owner trước deploy |
 Nhiều writer cùng gắn volume | Race condition, corruption | Single-writer/locking hoặc replication phù hợp |
 Xóa project bằng `down -v` | Dữ liệu managed named volumes có thể bị xóa | Backup, xác định ownership, kiểm tra diff/config |
 Resource external bị xóa ngoài Compose | Các project vẫn phụ thuộc sẽ lỗi | Runbook thay đổi có phê duyệt, inventory consumer |
 Dùng tên resource không có prefix | Dễ va chạm giữa nhiều projects | Quy hoạch tên, không nhầm `name` với `external` |
 Cùng tên resource trên nhiều Engine | Sai kỳ vọng dùng chung dữ liệu | Xác định Docker context, driver/backend, migration |

### 14.1. Cần một chủ sở hữu vòng đời rõ ràng

Với resource external, tổ chức nên xác định:

- Ai được **tạo và đổi cấu hình** volume/network?
- Ai được **attach** container vào network và **mount** dữ liệu?
- Ai đảm nhiệm **backup, kiểm thử restore, retention và rotation** (nếu có)?
- Ai theo dõi **capacity, latency, errors, storage backend**?
- Các Compose projects nào đang phụ thuộc và ai cần được thông báo khi thay đổi?
- Ai được **xóa** resource và cần bằng chứng gì trước khi xóa?

Việc ghi `external: true` trong YAML không tự triển khai bất kỳ cơ chế quản trị nào ở trên.

## 15. Troubleshooting theo lỗi và nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `up` báo external volume không tồn tại | Tên sai, chưa provision hoặc đang kết nối Engine khác | `docker context show`, `docker volume inspect`, cấp phát đúng nơi |
| `up` báo external network không tồn tại | Network chưa tạo hoặc tên/Engine khác | `docker network inspect`, kiểm tra deployment target |
| External volume khai báo driver bị lỗi validate | Trộn `external` với thuộc tính tạo resource | Để driver/options trong quy trình cấp phát ngoài Compose |
| Resource managed bị thêm prefix project | Không đặt `name` tường minh | Kiểm tra `docker compose config` và tên thật |
| Đặt `name` rồi vẫn bị `down -v` xóa | Volume chưa khai báo external | Phân biệt name với ownership, backup, sửa lifecycle |
| `down` còn volume managed | Named volume mặc định được giữ | Đây là hành vi bình thường; chỉ dọn khi có chủ đích |
| `down -v` không xóa external volume | Compose không sở hữu resource đó | Dùng runbook quản trị external riêng |
| `down` lỗi không xóa được managed network | Endpoint/container khác vẫn gắn mạng | Inspect endpoints, tránh ép xóa |
| Hai projects dùng shared volume nhưng nội dung bị ghi đè | Nhiều writer không coordination | Phân quyền/readonly, single-writer hoặc cơ chế ứng dụng phù hợp |
| DNS trên shared network trỏ sai | Trùng aliases hoặc service names | Quy hoạch alias, inspect network |
| Cùng tên external trên server mới mà data rỗng | Local volumes độc lập theo Engine | Backup/restore/replication; xác minh backend |
| External network cùng tên trên hai hosts không kết nối | Bridge chỉ có scope host | Overlay/multi-host networking hoặc service endpoint |
| Compose labels không có trên resource | Resource được tạo ngoài Compose | Xác định owner từ IaC/inventory; không yêu cầu Compose labels |
| Bind mount vẫn còn sau `down -v` | Dữ liệu thuộc host path | Quản lý filesystem host theo quy trình riêng |
| Dữ liệu mất sau người vận hành chạy `docker volume rm` | External không chống thao tác ngoài Compose | Khôi phục từ backup; bổ sung quyền/approval/retention |
| `up` thành công nhưng dịch vụ không đọc đúng dữ liệu | Mount sai target, volume khác, permission/schema lỗi | Inspect `.Mounts`, ứng dụng và backend, không chỉ xem `ps` |

### 15.1. Bộ lệnh kiểm tra ưu tiên

```bash
# Đọc cấu hình đang áp dụng và Docker Engine.
docker context show
docker compose config
docker compose ps -a

# Đọc tài nguyên thật trên Engine.
docker volume ls
docker network ls

# Thay bằng các resource thực từ config và ls.
docker volume inspect TEN_VOLUME
docker network inspect TEN_NETWORK

# Thay bằng tên/ID container hiện có.
docker inspect TEN_CONTAINER --format '{{json .Mounts}}'
docker inspect TEN_CONTAINER --format '{{json .NetworkSettings.Networks}}'
```

Nếu dùng `-f` hay `-p` ở bước `up`, hãy dùng **cùng tham số** khi kiểm tra `config`/`ps`/`down`. Một lệnh `docker compose config` không có `-f` có thể đọc file khác so với lệnh deployment trước đó.

## 16. Checklist trước khi deploy hoặc xóa

1. Đã xác định project, Docker context và nơi Docker Engine chạy?
2. Đã đọc `docker compose config` **sau merge/biến môi trường**?
3. Đã đối chiếu tên logic `volumes/networks` với tên thật của Engine?
4. Resource nào do Compose tạo và resource nào `external: true`?
5. Có trường hợp chỉ đặt `name` nhưng tưởng external không?
6. Các external resources đã tồn tại và có đúng driver/options/subnet/permissions?
7. Đã xác định dự án khác có cùng dùng external resources không?
8. Với shared volume, đã làm rõ writer/reader và cách tránh data corruption?
9. Với shared network, đã kiểm tra service aliases, DNS và least privilege?
10. Managed volume có dữ liệu thật cần giữ khi `down -v` không?
11. Có backup, thử restore và kế hoạch rollback trước khi đổi storage?
12. Remote Docker context hoặc đổi host có làm tên resource trỏ sang dữ liệu khác?
13. Có lệnh `prune` hoặc xóa hàng loạt nào đang được dùng sai phạm vi?
14. Đã kiểm tra trạng thái mount, network và ứng dụng **sau `up`**?
15. Có owner rõ ràng để duyệt xóa external resource ngoài Compose?

## 17. Câu hỏi tự kiểm tra

1. Compose-managed volume và external volume khác nhau chủ yếu ở đâu?
2. `down` và `down --volumes` có cùng ảnh hưởng lên managed named volume không?
3. `down` có xóa managed network sau khi dừng container không? External network thì sao?
4. `name: shared-data` có tự làm volume external không?
5. Với project `shop-dev` và khóa `data`, tên managed volume mặc định thường là gì?
6. Nếu external volume không tồn tại, `up` có nên tự tạo volume trống không?
7. Tại sao `external: true` không đi cùng `driver_opts` để yêu cầu tạo resource?
8. Hai project trên cùng Engine có thể dùng chung external volume không?
9. Vì sao không nên để hai database instances tự do ghi chung một data directory?
10. Một consumer dùng mount read-only có ngăn writer khác sửa volume không?
11. Shared external network có tự tạo authentication hoặc TLS cho services không?
12. Hai project dùng chung network và trùng alias `api` có thể gặp lỗi gì?
13. Hai Docker hosts có external bridge network cùng tên có tự thông nhau không?
14. External named volume driver `local` có tự có backup khi host lỗi không?
15. Tại sao `docker volume ls`/`inspect` cần chạy đúng Docker context?
16. Resource external không có Compose labels có phải lỗi provisioning không?
17. Vì sao không nên dọn mọi resource bằng `docker system prune` sau khi `down`?
18. Làm sao kiểm tra tên/`external` đã được nội suy đúng từ file override?
19. Khi project B vẫn dùng external volume, `down -v` ở project A nên xử lý volume đó thế nào?
20. Ai phải chịu trách nhiệm cấp phát, migration, backup và xóa shared volume/network?

### Gợi ý đối chiếu

- **Câu 1–3:** Compose quản lý vòng đời tài nguyên managed; `down` giữ named volume, `down -v` có thể xóa; managed network thường bị dọn, external được giữ.
- **Câu 4–7:** `name` chỉ định tên resource, không thay `external`. External cần tồn tại sẵn, không cấu hình driver/options lúc `up`.
- **Câu 8–10:** Có thể dùng chung volume trên cùng Engine, nhưng nhiều writers phải phối hợp; read-only mount chỉ giới hạn quyền qua mount của container đó.
- **Câu 11–14:** Shared network không thay auth/TLS, alias có thể trùng. Bridge không tự kết nối cross-host; external local volume không tự backup hay replicate.
- **Câu 15–17:** Mọi lookup thuộc Docker Engine/context; labels không phải nguồn sự thật duy nhất; prune có thể xóa tài nguyên ngoài phạm vi mong muốn.
- **Câu 18–20:** `docker compose config` cho cấu hình cuối, `down -v` không xóa volume external; đội vận hành phải có owner/runbook quản lý tài nguyên chung.

**Kết luận:** Điểm quyết định không phải tên tài nguyên có prefix hay không, mà là **Compose có chịu trách nhiệm cấp phát/xóa nó hay chỉ sử dụng tài nguyên bên ngoài**. Với volume/network managed, Compose tạo và xử lý theo lifecycle project; với `external: true`, resource phải được provision từ trước và được giữ khi project `down`, kể cả `down --volumes`. Đọc đúng `name`, `external`, Docker context và trạng thái thật qua `inspect` sẽ giúp nhóm triển khai chia sẻ tài nguyên giữa nhiều dự án mà không vô tình làm mất dữ liệu hoặc gián đoạn mạng.
