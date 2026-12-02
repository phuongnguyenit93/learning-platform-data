# Rà soát cấu hình hiệu lực trước khi dùng ở môi trường quan trọng

> **Chương:** Bảo mật ứng dụng Compose  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một tệp `compose.yaml` có thể trông an toàn: ứng dụng chạy dưới user không phải root, chỉ publish cổng tại `127.0.0.1`, root filesystem read-only và không mount Docker socket. Nhưng khi triển khai, pipeline lại truyền thêm `-f compose.release.yaml`, bật profile `debug` hoặc cấp biến môi trường khác. **Cấu hình mà Docker Compose cuối cùng sử dụng** có thể khác đáng kể so với file gốc: một cổng mới được publish ra mọi interface, quyền `privileged` xuất hiện trong một service tùy chọn hoặc một bind mount trỏ tới đường dẫn host ngoài dự kiến.

Trong môi trường quan trọng — production, staging có dữ liệu nhạy cảm, CI chạy trên runner dùng chung hoặc máy tích hợp với dịch vụ nội bộ — **không được phê duyệt chỉ vì một file YAML riêng lẻ có vẻ đúng**. Phải rà soát **mô hình Compose đã được gộp và nội suy**, kiểm tra các giả định về quyền truy cập mạng, process, filesystem, image, secrets, dữ liệu và tài nguyên; sau đó xác nhận Docker Engine **thực sự tạo container với các thông số dự kiến**.

Bài này trình bày một quy trình rà soát có thể lặp lại, bảng kiểm về các nhóm rủi ro, ví dụ đối chiếu cấu hình trước/sau gộp và **lab an toàn** có bộ kiểm tra chính sách bằng JSON. Lab chủ động tạo một file override rủi ro **chỉ để kiểm tra cấu hình**, không khởi chạy file đó.

## 1. Mục tiêu và phạm vi kiểm tra

Sau bài học, bạn có thể:

1. Giải thích **cấu hình hiệu lực**: mô hình mà Compose tạo sau khi xử lý file, override, nội suy biến, profile, đường dẫn và các quy tắc chuẩn hóa.
2. Sử dụng `docker compose config --quiet`, `config --services`, `config --profiles` và `config --format json` với **đúng tổ hợp option sẽ dùng khi triển khai**.
3. Nhận diện thay đổi bảo mật do nhiều file `-f`, biến môi trường shell/`.env`/`--env-file`, profile và các mục có quy tắc merge đặc biệt.
4. Rà soát `ports`, network, `network_mode`, `privileged`, `user`, `cap_add`/`cap_drop`, `security_opt`, `read_only`, `volumes` và Docker socket.
5. Phân biệt **secret thật** với biến môi trường/`.env` và nguồn secret mount trên host; tránh làm lộ credential khi xuất cấu hình để kiểm tra.
6. Kiểm tra rủi ro image/tag/digest, build context, dependencies, healthcheck, restart, resource limits, dữ liệu bền vững và external resources.
7. Dùng một bộ **policy gate** tối giản để phát hiện host port mở công khai, quyền đặc biệt, Docker socket mount và sự suy giảm một số thiết lập hardening.
8. Hiểu giới hạn của `docker compose config`: YAML hợp lệ **không đồng nghĩa** workload an toàn, image sạch lỗ hổng, secret được bảo vệ hoặc runtime không bị drift.
9. Lập quy trình phê duyệt, kiểm chứng runtime và rollback dựa trên bằng chứng mà không lộ dữ liệu nhạy cảm.

**Điều kiện:** Docker Engine hoặc Docker Desktop đang hoạt động, Docker Compose V2. Lab dùng image `python:3.12-alpine` và có thể dùng Python 3 **trên host** để chạy file kiểm tra JSON; phần kiểm tra bằng Compose CLI vẫn làm được khi host không có Python.

```bash
docker compose version
docker version
docker context show
```

**Ranh giới an toàn:** Chỉ khởi động **cấu hình cơ sở an toàn của lab** sau khi đã kiểm tra. Cấu hình override có `privileged`, Docker socket hoặc cổng public được cung cấp để phân tích **tĩnh** và **tuyệt đối không dùng trong lệnh `up`**. Không tự lấy secret, file production hoặc dữ liệu khách hàng làm đầu vào thử nghiệm.

## 2. Cấu hình hiệu lực là gì và khác file YAML ra sao?

### 2.1. Một lệnh Compose có nhiều đầu vào

```text
Lệnh triển khai thực tế
  docker compose \
    --project-name <tên project> \
    --env-file <nguồn biến> \
    -f compose.yaml \
    -f compose.release.yaml \
    --profile <profile> \
    up -d
             |
             v
  +-------------------------------+
  | Nạp Compose files theo thứ tự |
  | Merge maps/lists/unique items |
  | Nội suy biến môi trường       |
  | Chọn profile/service         |
  | Chuẩn hóa paths/giá trị      |
  +-------------------------------+
             |
             v
    Mô hình Compose hiệu lực
             |
             v
   Docker Engine tạo/cập nhật
       container/resources
             |
             v
  Runtime thực tế còn phụ thuộc
  image, host, kernel, quyền,
  DNS, secrets, state đã có
```

**Ba cấp phải phân biệt:**

| Cấp | Nguồn bằng chứng | Có thể kết luận điều gì? |
|---|---|---|
| **Source Compose** | `compose.yaml`, override, templates | Ý định của tác giả; có thể chưa phải cấu hình được dùng |
| **Resolved/effective model** | `docker compose ... config` với đúng args | Compose đã hiểu kết quả của gộp và nội suy như thế nào |
| **Runtime thực tế** | `docker inspect`, `docker compose ps`, image ID, logs và host/network checks | Docker Engine đã tạo resource ra sao và service đang chạy thế nào |

Không nên dùng cụm từ “cấu hình hiệu lực” để ngụ ý nó chứng minh **mọi kiểm soát bảo mật thực sự có hiệu lực**. Ví dụ `read_only: true` trong model cần được kiểm tra trên container được tạo; ngay cả khi đúng, những bind mount writable vẫn có thể cho ứng dụng ghi host filesystem.

### 2.2. Cùng source, khác invocation có thể khác kết quả

Hai lệnh dưới đây **không tương đương**:

```bash
docker compose -f compose.yaml config --quiet

docker compose \
  --env-file ./release.env \
  -f compose.yaml \
  -f compose.release.yaml \
  --profile debug \
  config --quiet
```

Lệnh thứ hai có thêm nguồn biến, override và profile. File `release.env`/`compose.release.yaml` trong ví dụ này chỉ là **đường dẫn minh họa**, không phải file của lab. Khi review một deployment thật, phải dùng **chính xác** các file/tên profile/biến mà pipeline triển khai sử dụng.

**Cẩn thận:** `config --quiet` chỉ xác minh cấu hình có thể được phân tích/kiểm tra theo mức mà Compose hỗ trợ; **không phải một security scanner** và không cho thấy các vấn đề do image hoặc ứng dụng.

## 3. Quy trình kiểm tra trước tiên: cố định ngữ cảnh triển khai

Trước khi đọc model, ghi lại các đầu vào **không nhạy cảm**:

| Thông tin | Câu hỏi phải trả lời |
|---|---|
| Docker context/daemon | Đang trỏ tới host thử nghiệm hay production? |
| Compose version | Những feature/flags/merge semantics nào được hỗ trợ? |
| Working directory | Relative path và file mặc định được giải quyết theo đâu? |
| Danh sách `-f` theo đúng thứ tự | Có override nào được áp ngoài dự kiến không? |
| Project name `-p`/`COMPOSE_PROJECT_NAME` | Có nguy cơ chạm container/network/volume của project khác không? |
| Profile flags/`COMPOSE_PROFILES` | Optional services nào sẽ được chọn? |
| `--env-file`/shell vars/`.env` | Nguồn nội suy là gì, có dữ liệu nhạy cảm không? |
| Service được target | Chạy toàn project hay `up -d SERVICE`, có dependency bị bỏ qua không? |
| Image identifier | Tag/digest thực sự được pull/build là gì? |

Một bộ lệnh mở đầu ít tiết lộ giá trị bí mật:

```bash
docker context show
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --profiles
```

**Không** tự in toàn bộ shell environment, file `.env`, `docker compose config --environment` hoặc `docker compose config` ra log CI: chúng có thể chứa token/password đã nội suy. `--quiet` tốt cho tính hợp lệ cấu trúc, nhưng muốn review quyền/port/mount vẫn cần xem một **bản xuất đã chọn lọc hoặc được bảo vệ**.

## 4. Gộp nhiều file: vì sao các giá trị “an toàn” có thể bị thay đổi?

### 4.1. Quy tắc merge không phải luôn “file sau thay file trước”

Compose thường **gộp mapping**, thay thế nhiều giá trị scalar bằng giá trị ở file sau, và kết hợp danh sách theo các quy tắc của Compose Specification. Một số danh sách như `ports` có **khóa định danh duy nhất** riêng; phần tử có khóa khác nhau có thể cùng tồn tại sau merge.

Ví dụ file cơ sở:

```yaml
services:
  web:
    image: python:3.12-alpine
    read_only: true
    ports:
      - "127.0.0.1:18080:8080"
```

Một file override chỉ chứa:

```yaml
services:
  web:
    read_only: false
    ports:
      - "0.0.0.0:18081:8080"
```

Sau gộp, `read_only` có thể thành `false`; cổng mới trên mọi interface có thể **được thêm** chứ không tự xóa mapping loopback cũ, vì các entry có khóa xuất bản khác nhau.

Hãy kết luận dựa trên **`docker compose -f ... -f ... config` thực tế**, không tự đoán từ cú pháp của một file. Đặc biệt không coi việc bổ sung một port trong override là “thay duy nhất port cũ”.

### 4.2. Các nhóm cấu hình cần đối chiếu sau merge

| Nhóm | Nguy cơ khi override | Điểm cần so |
|---|---|---|
| `ports` | Thêm cổng bind `0.0.0.0`/`::` không mong muốn | Mọi host IP/published port/target/protocol |
| `volumes` | Gắn writable host path, Docker socket hoặc đè target | Source, target, type, read_only, external |
| `user` | Đổi từ non-root sang root | Giá trị hiệu lực và UID/GID runtime |
| `privileged`/`cap_add` | Bổ sung quyền kernel/daemon mạnh | Danh sách quyền hiện có |
| `security_opt` | Tắt seccomp hoặc AppArmor | Những profile/option cuối cùng |
| `read_only` | Cho phép ghi root filesystem | Rootfs còn read-only không? |
| `environment` | Inject debug flags, credential hoặc thay endpoint | Tên biến và nguồn cấp; không xuất giá trị secret |
| `networks`/`network_mode` | Service nối vào mạng không mong muốn hoặc host | Network thực, aliases, internal/external |
| `build`/`image` | Build từ context khác, tag động hoặc image không tin cậy | Build context, Dockerfile, nguồn image/digest |
| `depends_on`/healthcheck | Bỏ gating, readiness yếu | Điều kiện và phép thử thực tế |
| `profiles` | Kích hoạt debug/admin/job nguy hiểm | Tập service được chọn cho lệnh deploy |

### 4.3. `!reset` và `!override` không thay thế review

Compose hỗ trợ các YAML tag có ngữ nghĩa đặc biệt để xóa/ghi đè giá trị ở một số phiên bản, ví dụ `!reset` và `!override`. Chúng giúp diễn đạt ý định thay vì dựa vào append ngầm, nhưng **tính khả dụng phụ thuộc phiên bản Docker Compose**. `!override` cần bản Compose V2 hỗ trợ tính năng này (theo tài liệu Compose file merging); phải xác minh phiên bản trước khi áp dụng.

Trong môi trường quan trọng, một override phức tạp nên đi kèm kiểm tra model cuối cùng. **Không sử dụng** `!reset`/`!override` trong bài lab để tránh phụ thuộc vào khác biệt phiên bản.

### 4.4. Relative path có thể không tính theo file override

Khi gộp nhiều file bằng `-f`, các relative paths của Compose được giải quyết theo **base Compose file/project directory** theo quy tắc hỗ trợ (thường là file đầu tiên), không mặc nhiên theo thư mục chứa từng override. Điều này đặc biệt quan trọng với `build.context`, bind mount và `env_file`.

Một override chứa `./secrets` nhưng trỏ sai thư mục có thể làm service lấy **file khác** hoặc tạo host directory rỗng. Nếu dùng `docker compose -f -` hoặc `--project-directory`, quy tắc giải quyết đường dẫn còn phụ thuộc invocation. Hãy xem source path đã chuẩn hóa, không phê duyệt dựa trên chuỗi tương đối chưa xử lý.

## 5. Nội suy biến: `.env` có thể thay đổi cả cổng lẫn quyền truy cập

### 5.1. Phân biệt ba tầng biến

```yaml
services:
  web:
    image: python:3.12-alpine
    ports:
      - "${WEB_BIND_IP:-127.0.0.1}:${WEB_PORT:-18080}:8080"
    environment:
      APP_MODE: "${APP_MODE:-production}"
```

Giá trị của `WEB_BIND_IP` và `WEB_PORT` được **Compose nội suy** thành port mapping cuối. `APP_MODE` được đưa vào môi trường container vì `environment` khai báo nó.

Một `.env` ở project có thể đặt `WEB_BIND_IP=0.0.0.0` và vô tình mở cổng từ loopback ra mọi interface mà **không sửa một dòng YAML**. Do đó **chỉ review text `compose.yaml` là chưa đủ**.

Các nguồn cần phân biệt:

- **Shell environment** khi gọi Compose và các quy tắc ưu tiên nội suy.
- **`.env` hoặc `--env-file`** dùng làm nguồn cho nội suy Compose; có thể có nhiều file và thứ tự nếu bản Compose hỗ trợ.
- **`environment`/`env_file` của service** quyết định những key xuất hiện bên trong container, với quy tắc ưu tiên riêng.

`--env-file` ở cấp CLI không tự giống `env_file` bên trong service. Kiểm tra cụ thể **giá trị sau nội suy** và **biến app thực nhận** là hai công việc khác nhau.

### 5.2. Tránh biến “giá trị mặc định” thành security policy duy nhất

Sử dụng:

```yaml
ports:
  - "${WEB_BIND_IP:-127.0.0.1}:${WEB_PORT:-18080}:8080"
```

giúp môi trường local mặc định bind loopback, nhưng nếu `WEB_BIND_IP` được người khác cấp thành `0.0.0.0` thì policy vẫn bị vi phạm. Với cổng không được phép public, cần **policy gate kiểm tra kết quả hiệu lực**, không chỉ nhìn default.

### 5.3. Phát hiện biến thiếu mà không log secret

Với biến bắt buộc:

```yaml
environment:
  APP_DATABASE_HOST: "${DB_HOST:?DB_HOST is required}"
```

`${DB_HOST:?message}` buộc Compose báo lỗi nếu giá trị thiếu/rỗng. Điều này giúp phát hiện cấu hình thiếu từ sớm, nhưng chưa kiểm tra DB thực sự truy cập được hoặc giá trị có an toàn.

Không dùng output `docker compose config --environment` trong CI log công khai chỉ để xem biến có tồn tại. Có thể xác nhận key hoặc kiểm tra lược đồ cấu hình trong script riêng mà **không in giá trị**.

## 6. Rà soát bề mặt mạng: cổng, network và DNS

### 6.1. `ports`: host bind mới là cánh cửa ra ngoài

```yaml
services:
  api:
    image: example/api:demo
    ports:
      - "127.0.0.1:18080:8080"
```

Đây là **ví dụ cấu hình**, không phải image chạy trong lab. Ý nghĩa: cổng container `8080` được publish lên **loopback của Docker host** tại `18080`.

So sánh:

| Mapping | Ý nghĩa vận hành | Nhận xét review |
|---|---|---|
| `127.0.0.1:18080:8080` | Host loopback IPv4 | Phù hợp một số công cụ dev nội bộ; vẫn phải xét host/VM, SSH tunnel và local users |
| `0.0.0.0:18080:8080` | Bind mọi interface IPv4 của Docker host | Chỉ chấp nhận nếu đã phê duyệt firewall, auth, TLS và exposure |
| `18080:8080` | Không chỉ rõ bind address; có thể dùng mọi interface theo cấu hình daemon/network | **Không được mặc định coi là private** |
| `[::1]:18080:8080` | Host loopback IPv6 (nếu được hỗ trợ) | Kiểm tra cách daemon xử lý IPv6 |
| `expose: ["8080"]` | Khai báo container port, **không publish ra host** như `ports` | Các container cùng network vẫn có thể truy cập port lắng nghe |

Ở Docker Desktop/remote daemon, `127.0.0.1` của port publishing gắn với cách host/daemon nhận và chuyển tiếp cổng. Nó **không phải bảo đảm bảo mật tuyệt đối**, nhất là khi có tunnel/proxy hoặc phiên bản Docker/network đặc thù. Luôn kiểm tra exposure thực tế trên hạ tầng định triển khai.

### 6.2. Service nào thật sự cần publish port?

Trong stack API + PostgreSQL + Redis + RabbitMQ:

```text
Host/public client -> reverse proxy/API
                         |
              +----------+-----------+
              |          |           |
          db:5432    cache:6379  broker:5672
          (private)    (private)   (private)
```

Thường chỉ gateway/API cần endpoint host hoặc load balancer. Database/cache/broker trao đổi trong network Compose bằng **service name + container port**; không cần publish cổng host chỉ để API kết nối.

### 6.3. Network không phải tường lửa cho toàn bộ rủi ro

Kiểm tra:

- Những service nào cùng network và có thể nói chuyện với nhau?
- Có service nào dùng `network_mode: host` không?
- Có external network chung với dự án khác?
- Có aliases trùng tên hoặc endpoint DNS dễ nhầm?
- `internal: true` có được dùng đúng mục đích và đã thử tính năng cần truy cập Internet chưa?

Network riêng, `internal` hoặc profiles **không thay thế** xác thực, TLS, policy của Docker host hoặc cô lập multi-tenant ở cấp hạ tầng.

## 7. Quyền tiến trình: root, privileged, capability và security profiles

### 7.1. `privileged: true` là dấu hiệu phải chặn/giải trình

```yaml
services:
  debug_agent:
    image: alpine:3.20
    profiles: ["debug"]
    privileged: true
```

Đây là **mẫu rủi ro để review, không chạy**. `privileged` nới lỏng đáng kể cách ly của container, tăng khả năng tương tác với thiết bị/kernel. Một service debug thuộc profile không làm quyền này tự trở nên an toàn: người có quyền triển khai vẫn có thể bật profile hoặc gọi đích danh service đó.

Quy tắc thực tế: không cho phép `privileged: true` trong một workload thông thường trừ khi có lý do được phê duyệt, phương án hạn chế quyền cụ thể, cách ly runner/host và kiểm chứng bổ sung.

### 7.2. `user` và UID/GID

```yaml
services:
  web:
    image: python:3.12-alpine
    user: "65534:65534"
```

Chạy tiến trình dưới UID/GID không phải root giảm thiểu nhiều rủi ro **trong container**. Nhưng nó không bảo đảm bảo mật toàn diện: UID có thể truy cập bind-mounted file theo quyền host, vẫn có thể có khả năng network và app có thể có lỗ hổng.

Việc không khai báo `user` **không đủ để kết luận image chạy root** (image có thể có `USER` trong Dockerfile). Tuy nhiên, khi review một image không rõ nguồn gốc, cần kiểm tra image config và **UID thực tế trong container**. Đừng tin rằng `container_name`, tên role ứng dụng hoặc network riêng tự thể hiện quyền user.

### 7.3. Linux capabilities

```yaml
services:
  web:
    image: python:3.12-alpine
    cap_drop:
      - ALL
```

`cap_drop: [ALL]` giảm các Linux capabilities được cấp; `cap_add` có thể thêm lại quyền cụ thể. Những capability như `SYS_ADMIN` hoặc `NET_ADMIN` có thể mở rộng bề mặt tấn công đáng kể và cần review nghiêm ngặt.

Không thêm toàn bộ capability chỉ để tránh lỗi permission. Hãy xác định ứng dụng thực sự cần thao tác nào và xem có thể chạy bằng user/cổng/file permission đúng thay vì cấp quyền kernel.

### 7.4. `security_opt`, seccomp, AppArmor/SELinux

Ví dụ hardening:

```yaml
security_opt:
  - "no-new-privileges:true"
```

`no-new-privileges` giúp hạn chế tăng đặc quyền qua cơ chế thực thi trên Linux. Ngược lại, những cấu hình như `seccomp:unconfined` hoặc vô hiệu hóa profile bảo mật hệ điều hành làm giảm cách ly; cần bị phát hiện trong review.

Không ngầm coi một giá trị `security_opt` là bằng chứng toàn bộ seccomp/AppArmor/SELinux và user namespace đều đã hoạt động như mong đợi. Tác dụng còn phụ thuộc Docker Engine, kernel, policy trên host và cách container được tạo.

## 8. Filesystem: root read-only không có nghĩa mọi volume read-only

### 8.1. `read_only` bảo vệ root filesystem ở mức container

```yaml
services:
  web:
    image: python:3.12-alpine
    read_only: true
    tmpfs:
      - /tmp:size=16m
```

`read_only: true` giúp ngăn ghi vào nhiều đường dẫn của root filesystem ở runtime. Khi ứng dụng cần file tạm, có thể cấp tmpfs có kích thước và quyền phù hợp. Nhưng điều này **không** có nghĩa những volume/mount bổ sung cũng trở thành read-only.

### 8.2. Bind mount có thể cho quyền ghi trên host

```yaml
services:
  worker:
    image: example/worker:demo
    read_only: true
    volumes:
      - type: bind
        source: ./outputs
        target: /app/outputs
        read_only: false
```

Đây là ví dụ khái niệm. Dù root filesystem read-only, process có thể ghi vào `/app/outputs` nếu mount và permission cho phép. Vì vậy review cần xem **từng mount source/target/mode**, không chỉ kiểm tra `read_only: true`.

Với source code hoặc config chỉ cần đọc, ưu tiên:

```yaml
volumes:
  - type: bind
    source: ./config
    target: /app/config
    read_only: true
    bind:
      create_host_path: false
```

`create_host_path: false` giúp giảm rủi ro Compose tự tạo thư mục host rỗng do gõ sai đường dẫn. Không mặc định mount `/`, home directory, `~/.ssh` hoặc thư mục secrets vào service để thuận tiện debug.

### 8.3. Docker socket là điểm có rủi ro cao

**Không triển khai** mẫu dưới nếu chưa có kiến trúc bảo mật được phê duyệt:

```yaml
services:
  admin:
    image: alpine:3.20
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

Truy cập Docker socket thường cho phép điều khiển Docker daemon, từ đó có thể tạo container mới, mount các đường dẫn host và tăng ảnh hưởng ra ngoài service hiện tại. Gắn socket dưới dạng `:ro` **không biến API Docker thành read-only về mặt quyền điều khiển**. Nếu cần build/test với Docker, ưu tiên runner cách ly, cơ chế ủy quyền hoặc giải pháp build ít đặc quyền được thẩm định.

### 8.4. Volumes bền vững và external resources

Rà soát:

- Named volume nào chứa PostgreSQL, broker, uploads và secret-related state?
- `external: true` có làm service truy cập một volume/network được dùng chung ngoài project?
- Có `name: fixed_name` khiến nhiều Compose project cùng truy cập tài nguyên không?
- Nếu dùng `down --volumes` trong CI, có nguy cơ xóa dữ liệu quan trọng không?
- Dữ liệu có backup/restore, retention, encryption-at-rest và quyền truy cập phù hợp không?
- Bind mount có path chuẩn hóa đúng trên Docker daemon/host không?

**Cấu hình hiệu lực** giúp phát hiện mount, nhưng **không xác minh** volume thực tế trống, dữ liệu đúng owner hay backup đã thử restore thành công.

## 9. Secrets, môi trường và chuỗi kết nối

### 9.1. Secret trong `environment` không thành bí mật chỉ nhờ đặt tên

```yaml
services:
  api:
    image: example/api:demo
    environment:
      DB_PASSWORD: "do-not-put-a-real-password-here"
```

Đây là ví dụ phản diện với giá trị giả. Giá trị môi trường có thể xuất hiện qua cấu hình đã render, inspect và các công cụ quan sát container. Không đưa password/token thật vào Git, Dockerfile `ARG`/`ENV`, dòng lệnh hoặc CI logs.

### 9.2. `secrets` của Compose là cơ chế cấp file

```yaml
services:
  api:
    image: example/api:demo
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Compose local cấp secret cho service theo cơ chế mount file được hỗ trợ, thường dưới `/run/secrets/...`. **Ứng dụng phải chủ động đọc file đó** hoặc image hỗ trợ biến kiểu `*_FILE`; không tự biến thành biến môi trường `DB_PASSWORD`.

Compose local secrets **không mặc nhiên** có mã hóa tập trung, rotation, IAM và audit như một secret manager. File `./secrets/db_password.txt` trên host, máy CI và quyền người chạy Docker vẫn phải được bảo vệ. Thêm secret vào danh sách chỉ giải quyết cách phân phối **trong phạm vi Compose**, không chứng minh data-at-rest an toàn.

### 9.3. Không xuất cấu hình đầy đủ ra artifact

Những thao tác như:

```bash
docker compose config
docker compose config --format json
docker compose config --environment
docker inspect CONTAINER_ID
```

có thể chứa biến môi trường, đường dẫn bí mật, địa chỉ nội bộ hoặc thông tin vận hành nhạy cảm. Chỉ dùng chúng ở terminal/runner có quyền và **lọc hoặc redact** trước khi lưu hay gửi ra ngoài.

Một lệnh `config --format json` được đưa trực tiếp qua pipe tới script policy có thể tránh **in** giá trị vào console, nhưng script vẫn xử lý nội dung nhạy cảm **trong bộ nhớ**. Không tự gửi dữ liệu đó tới dịch vụ bên ngoài hoặc cho kết quả debug in toàn bộ JSON khi parser gặp lỗi.

### 9.4. Rà soát credential lifecycle, không chỉ nơi chứa

- Credential nào được tạo **lần đầu** bởi image database/broker và có bị volume cũ làm thay đổi ý nghĩa bootstrap không?
- Role có đủ quyền cần thiết nhưng không dư quyền không?
- App/worker dùng identity riêng hay tái sử dụng superuser?
- TLS certificate/CA có được kiểm tra, có tắt verification ở môi trường quan trọng không?
- Secret được rotate/revoke thế nào, service nạp lại credential qua restart hay reload?
- CI/job logs, crash dumps và error messages có nguy cơ tiết lộ secret không?

Một cấu hình trông đúng vẫn có thể kết nối vào **database sai** hoặc dùng credential đã hết hạn; cần kiểm tra runtime và runbook rotation.

## 10. Image, build context và nguồn cung ứng phần mềm

### 10.1. Image tag không phải định danh bất biến

```yaml
services:
  web:
    image: example/web:latest
```

`latest` hoặc một tag mutable có thể trỏ đến image mới theo thời gian; lệnh `pull` sau này có thể tạo artifact khác dù Compose file không đổi. Với môi trường quan trọng, xem xét:

1. Dùng image được quản lý bởi registry đáng tin cậy.
2. Ghi nhận **digest** hoặc provenance/signature theo quy trình supply-chain của tổ chức.
3. Quét lỗ hổng và chính sách cập nhật định kỳ.
4. Đánh giá user mặc định, entrypoint, packages, CA trust store và capabilities cần thiết.
5. Kiểm chứng image ID/digest **thực đang chạy** sau deploy.

Digest pin giúp tăng tính tái tạo, nhưng **không** tự sửa lỗ hổng bảo mật. Phải có quy trình nâng cấp digest, không pin vĩnh viễn một image lỗi thời.

### 10.2. Build context và secrets trong image layer

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
```

Khi `build.context: .` bao gồm toàn repository, một Dockerfile `COPY . .` có thể đưa secret hoặc dữ liệu nhạy cảm vào image nếu `.dockerignore` thiếu. Rà soát:

- `.dockerignore` loại `.env` thật, private keys, `secrets/`, artifact không cần thiết?
- Có secret nào đi qua `ARG`/`ENV` hoặc lệnh build và lưu vào layer/history không?
- Có dùng BuildKit secrets khi cần secret ở build-time không?
- Build đang chạy trên runner đáng tin cậy, với quyền registry/token tối thiểu?
- Dockerfile có cài package/tải script bên ngoài mà không kiểm tra nguồn không?

`docker compose config` có thể chỉ ra build context/Dockerfile, nhưng **không phân tích** các lệnh `RUN`, dependencies hoặc nội dung layer. Vì vậy bước audit image/build phải được thực hiện riêng.

## 11. Healthcheck, dependencies, tài nguyên và độ an toàn vận hành

### 11.1. Healthcheck không phải phép chứng minh an toàn

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      db:
        condition: service_healthy
```

Ví dụ khái niệm. `service_healthy` chờ điều kiện được định nghĩa bởi healthcheck của `db`; không chứng minh quyền SQL của app đúng, migration hoàn tất, transport được mã hóa hoặc DB cho phép đúng tenant.

Kiểm tra:

- Probe có được thiết kế đúng tầng (process, TCP, authenticated query, schema/app readiness)?
- Có timeout/retries/start_period hợp lý, tránh đánh dấu healthy quá sớm?
- Có vô tình dùng password thật trong lệnh healthcheck hiển thị qua inspect?
- Có healthcheck nào ghi dữ liệu hoặc gửi message liên tục không?

### 11.2. Resource limits giúp giảm blast radius

```yaml
services:
  web:
    image: python:3.12-alpine
    mem_limit: 256m
    cpus: 0.50
    pids_limit: 128
```

Các giới hạn tài nguyên nên dựa trên **đo đạc thực tế**. Chúng giúp giảm rủi ro một process sử dụng quá nhiều CPU/RAM/PIDs, nhưng giới hạn quá thấp có thể gây OOM kill, latency hoặc false healthcheck failure. Tác dụng phụ thuộc runtime/Engine và phải được xác nhận qua HostConfig/cgroup sau khi tạo container.

`mem_reservation` là ngưỡng mềm, không phải lượng RAM đã đặt trước. `restart: always` có thể che restart loop do OOM; một container unhealthy không tự được restart chỉ vì Docker restart policy.

### 11.3. Vòng đời dữ liệu và khả năng khôi phục

Một Compose model có named volume PostgreSQL không chứng minh dữ liệu đã được backup, transaction an toàn hoặc restore thành công. Rà soát thêm migration, init scripts một lần, restore drill, shutdown grace period, worker ack/retry/idempotency và chiến lược thay image.

Đối với môi trường quan trọng, **security review không tách khỏi reliability review**: mất dữ liệu, lộ dữ liệu, quyền truy cập quá rộng và sự cố OOM có thể là các dạng tác động cùng mức nghiêm trọng.

## 12. Bài lab: một cấu hình cơ sở tốt và một override cố ý rủi ro

Lab chỉ dùng một static HTTP server đơn giản và một service debug tùy chọn. Mục tiêu **không phải chứng minh mô hình đạt tiêu chuẩn production**, mà là quan sát chính xác điều Compose sẽ dùng sau merge. Ta tạo hai file Compose:

- `compose.yaml`: cấu hình cơ sở có loopback port, non-root, root filesystem read-only, drop capabilities, bind mount read-only.
- `compose.review-risky.yaml`: **chỉ để kiểm tra tĩnh**, cố ý mở thêm cổng public, chuyển user về root, tắt read-only, thêm `seccomp:unconfined` và gắn Docker socket vào service debug có `privileged`.

**Tuyệt đối không chạy `docker compose ... -f compose.review-risky.yaml up`, `run` hoặc `create`.** Ngay cả khi một profile đang tắt, người khác vẫn có thể chọn service bằng tên. Ví dụ nguy hiểm chỉ để thấy bộ kiểm tra chính sách chặn được nó.

### 12.1. Cấu trúc thư mục

```text
compose-effective-security-lab/
  compose.yaml
  compose.review-risky.yaml   # TUYỆT ĐỐI KHÔNG START
  audit-config.py
  public/
    index.html
```

Trên Bash:

```bash
mkdir -p compose-effective-security-lab/public
cd compose-effective-security-lab
```

Trên PowerShell, tạo thư mục bằng `New-Item -ItemType Directory -Force compose-effective-security-lab/public` rồi chuyển vào thư mục lab. Dùng editor tạo nội dung các file dưới đây.

### 12.2. File `public/index.html`

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Security config review lab</title></head>
  <body><h1>Compose review: safe base only</h1></body>
</html>
```

### 12.3. File `compose.yaml` — cấu hình cơ sở

```yaml
name: compose-effective-security-lab

services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8080"
      - --bind
      - "0.0.0.0"
      - --directory
      - /srv
    user: "65534:65534"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    volumes:
      - type: bind
        source: ./public
        target: /srv
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /tmp:size=16m
    ports:
      - "127.0.0.1:${WEB_PORT:-18080}:8080"
    networks:
      - frontend

  tools:
    image: alpine:3.20
    profiles:
      - debug
    command: ["sleep", "3600"]
    user: "65534:65534"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    networks:
      - frontend

networks:
  frontend: {}
```

**Lưu ý:** `web` lắng nghe `0.0.0.0:8080` **trong container**, nhưng Compose chỉ publish tới `127.0.0.1:18080` của Docker host. Đây là hai tầng bind khác nhau. `tools` thuộc profile `debug` và không start mặc định, nhưng vẫn phải review cấu hình của nó nếu pipeline có thể kích hoạt profile hoặc gọi đích danh service.

Đây vẫn là **lab**, chưa phải chuẩn production hoàn chỉnh: image tag chưa pin digest, chưa có reverse proxy/TLS, audit logging, image scanning hoặc kiểm thử nhu cầu tài nguyên thực tế.

### 12.4. File `compose.review-risky.yaml` — chỉ để phân tích

```yaml
# REVIEW-ONLY. DO NOT START/CREATE THIS COMPOSE COMBINATION.
services:
  web:
    # Có thể được thêm bên cạnh mapping 127.0.0.1:18080:8080.
    ports:
      - "0.0.0.0:18081:8080"
    user: "0:0"
    read_only: false
    security_opt:
      - "seccomp:unconfined"

  tools:
    privileged: true
    pid: host
    volumes:
      - type: bind
        source: /var/run/docker.sock
        target: /var/run/docker.sock
```

**Những tín hiệu phải được phát hiện:**

1. `web` có thêm cổng **public bind** `0.0.0.0:18081`.
2. `web` trở lại UID 0, dù base đặt `65534:65534`.
3. `web` không còn root filesystem read-only.
4. `web` có tùy chọn `seccomp:unconfined`.
5. `tools` nhận `privileged: true`, `pid: host` và bind Docker socket.

Việc file được gọi là `review-risky` **không ngăn Compose chạy nó** nếu ai đó gõ `-f` và `up`. Chính quy trình kiểm soát phải cấm triển khai tổ hợp này.

### 12.5. Kiểm tra mô hình cơ sở mà không chạy container

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --profiles
```

Kỳ vọng:

- `config --quiet` không báo lỗi khi Docker Compose hỗ trợ các trường trên.
- Không bật profile, `--services` thường hiển thị `web` trong tập service được chọn.
- `--profiles` cho biết profile **được khai báo** là `debug`, không có nghĩa nó đã được kích hoạt.

Lệnh `-f compose.yaml` được ghi **tường minh** để tránh việc Compose tự tìm và áp một file override mặc định ở thư mục khác. Bài lab không có file `compose.override.yaml`.

### 12.6. Kiểm tra tổ hợp rủi ro ở chế độ config-only

```bash
docker compose \
  --profile debug \
  -f compose.yaml \
  -f compose.review-risky.yaml \
  config --quiet
```

Kỳ vọng model vẫn **hợp lệ về cú pháp**, dù chứa nhiều thiết lập không được phép theo policy. Đây là bài học trọng tâm: **`config --quiet` PASS không có nghĩa security review PASS**.

**Không** thay `config` bằng `up`/`create` ở bước này. Mục đích là phân tích đầu ra của model, không thực thi đặc quyền hoặc mount Docker socket trên máy người học.

## 13. Bộ kiểm tra chính sách tối thiểu qua JSON

### 13.1. Vì sao cần tự động hóa một phần?

Khi project có nhiều services và overrides, kiểm tra thủ công dễ bỏ sót một port mới, quyền `privileged` hoặc mount lạ. Compose có thể xuất model dưới dạng JSON:

```bash
docker compose -f compose.yaml config --format json
```

**Lệnh trên chỉ dùng trong môi trường lab với dữ liệu giả.** Ở hệ thống thật, không in JSON thô ra log vì có thể chứa `environment` và giá trị bí mật. Thay vào đó, truyền đầu ra trực tiếp vào policy scanner trong CI với quyền đọc, lưu trữ và log được kiểm soát.

Mẫu kiểm tra dưới đây có phạm vi **cố ý hẹp**: phát hiện public port, quyền root/privileged, Docker socket, host PID/network, seccomp unconfined, và việc `web` mất read-only. Nó **không phải công cụ chứng nhận chuẩn CIS, không thay thế scanner chuyên dụng**.

### 13.2. File `audit-config.py`

```python
#!/usr/bin/env python3
"""Read a resolved Docker Compose JSON model from stdin.

Print only policy findings, never the raw model or environment values.
Exit 0 if accepted by this small LAB policy; exit 2 if rejected.
"""

import json
import sys


def reject_findings(model):
    problems = []
    services = model.get("services", {})
    if not isinstance(services, dict) or not services:
        return ["model has no services"]

    for name, svc in services.items():
        if svc.get("privileged") is True:
            problems.append(f"{name}: privileged=true")

        if svc.get("pid") == "host":
            problems.append(f"{name}: shares host PID namespace")

        if svc.get("network_mode") == "host":
            problems.append(f"{name}: uses host network")

        cap_add = [str(x).upper() for x in (svc.get("cap_add") or [])]
        dangerous = {"SYS_ADMIN", "NET_ADMIN", "SYS_MODULE"}
        for cap in sorted(dangerous.intersection(cap_add)):
            problems.append(f"{name}: cap_add={cap}")

        for opt in svc.get("security_opt") or []:
            if str(opt).lower() in (
                "seccomp:unconfined",
                "apparmor:unconfined",
            ):
                problems.append(f"{name}: security profile disabled")

        for mount in svc.get("volumes") or []:
            if isinstance(mount, dict):
                source = str(mount.get("source") or "")
                target = str(mount.get("target") or "")
                if (
                    source.endswith("/docker.sock")
                    or target.endswith("/docker.sock")
                ):
                    problems.append(f"{name}: Docker socket mount")

        for port in svc.get("ports") or []:
            if isinstance(port, dict):
                ip = str(port.get("host_ip") or "0.0.0.0")
                # Chỉ cho phép IPv4/IPv6 loopback trong lab.
                if ip not in ("127.0.0.1", "::1"):
                    problems.append(f"{name}: published port not loopback")
            else:
                # Normalized JSON ports are normally objects.
                problems.append(f"{name}: unrecognized ports format")

        if name == "web":
            if svc.get("read_only") is not True:
                problems.append("web: root filesystem not read-only")
            if str(svc.get("user", "")).split(":")[0] in ("", "0", "root"):
                problems.append("web: root or unspecified user")

    return problems


def main():
    try:
        model = json.load(sys.stdin)
    except (ValueError, TypeError) as exc:
        print(f"INVALID_MODEL_JSON: {type(exc).__name__}", file=sys.stderr)
        return 2

    problems = reject_findings(model)
    if problems:
        for problem in problems:
            print("POLICY_DENIED:", problem, file=sys.stderr)
        return 2

    print("POLICY_PASS: lab checks only; not a full security approval")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**Giới hạn quan trọng của scanner:**

- Phép kiểm tra mount chỉ phát hiện đường dẫn kết thúc bằng `/docker.sock`; nó **không** phát hiện mọi cách truy cập Docker API/host devices, socket tên khác, bind path root hay quyền qua external service.
- Chỉ kiểm tra `web` bắt buộc non-root/read-only; một service khác có thể còn cấu hình chưa được review.
- Chưa phân tích user mặc định trong image, `devices`/`device_cgroup_rules`, `sysctls`, `ulimits`, `ipc`, cấu hình `deploy`, secrets, image digest hoặc vulnerability.
- Một script Python tự viết không tự tạo ra approval chính thức. Chính sách quan trọng cần được version-control, test với các fixture pass/fail và quản trị ngoại lệ.
- Không nên dùng biểu thức regex đơn giản trên raw YAML để review merge; đầu ra JSON đã giải quyết làm giảm nhầm lẫn nhưng vẫn phải chạy trên **đúng profile và file set**.

### 13.3. Kiểm thử cấu hình cơ sở: dự kiến PASS

Trên Bash/macOS/WSL có Python 3:

```bash
set -o pipefail
docker compose -f compose.yaml config --format json | python3 audit-config.py
```

Kỳ vọng:

```text
POLICY_PASS: lab checks only; not a full security approval
```

Trong bộ kiểm tra này, `web` có `read_only: true`, UID `65534`, không có `privileged`, và port bind vào `127.0.0.1`.

### 13.4. Kiểm thử override rủi ro: dự kiến FAIL

**Chỉ dùng `config`; tuyệt đối không khởi động tổ hợp rủi ro.**

```bash
set -o pipefail
docker compose \
  --profile debug \
  -f compose.yaml \
  -f compose.review-risky.yaml \
  config --format json | python3 audit-config.py
```

Kỳ vọng các cảnh báo tương tự:

```text
POLICY_DENIED: web: published port not loopback
POLICY_DENIED: web: security profile disabled
POLICY_DENIED: web: root filesystem not read-only
POLICY_DENIED: web: root or unspecified user
POLICY_DENIED: tools: privileged=true
POLICY_DENIED: tools: shares host PID namespace
POLICY_DENIED: tools: Docker socket mount
```

**Thứ tự và số dòng thông báo có thể khác**, tùy giá trị Compose đã chuẩn hóa. Điều quan trọng là scanner trả **exit 2**, ngăn pipeline triển khai theo policy lab. Phép kiểm tra này không in password/URI vì chỉ in loại vi phạm.

### 13.5. Nếu dùng PowerShell

PowerShell không có Bash `set -o pipefail`. Có thể chạy:

```powershell
docker compose -f compose.yaml config --format json | python audit-config.py
$LASTEXITCODE
```

Với PowerShell 5.1 và các lệnh native trong pipeline, cần kiểm tra exit code của cả **Compose** lẫn script policy và cách truyền mã ra hệ thống CI; chỉ đọc `$LASTEXITCODE` ở cuối chưa tự bảo đảm mọi lỗi command upstream đều được phát hiện như Bash `pipefail`. Khi thực thi gate production, có thể dùng PowerShell `try/finally` hoặc bước riêng ghi model vào file **được bảo vệ và xóa an toàn** theo policy rồi kiểm tra từng exit code. Không lưu JSON thô vào thư mục artifact công khai.

## 14. Chỉ chạy cấu hình cơ sở đã review, không chạy override

Sau khi **cấu hình cơ sở** vượt các kiểm tra ở trên, có thể chạy một static HTTP server thử nghiệm:

```bash
docker compose -f compose.yaml up -d web
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --no-color --tail=30 web
```

Không thêm `-f compose.review-risky.yaml` và không bật profile debug trong lệnh `up` này.

Kiểm tra từ host:

```bash
curl -fsS http://127.0.0.1:18080/
```

Kỳ vọng HTML chứa `Compose review: safe base only`. Nếu cổng 18080 đã bị sử dụng, chọn cổng loopback khác bằng một giá trị `WEB_PORT` phù hợp và **audit lại cấu hình đã nội suy** trước khi chạy; không tự chuyển sang `0.0.0.0` để “cho nhanh”.

### 14.1. Xem container thực tế đã nhận quyền gì

Lấy đúng container ID:

```bash
web_id="$(docker compose -f compose.yaml ps -q web)"
docker inspect --format \
  'user={{.Config.User}} readonly_rootfs={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} network_mode={{.HostConfig.NetworkMode}}' \
  "$web_id"
```

Kỳ vọng `user=65534:65534`, `readonly_rootfs=true` và `privileged=false`. Kiểm tra thêm `ports` và mounts với các trường được lọc:

```bash
docker inspect --format '{{json .HostConfig.PortBindings}}' "$web_id"
docker inspect --format '{{json .Mounts}}' "$web_id"
docker compose -f compose.yaml exec -T web id
```

Đối chiếu:

- HostConfig port chỉ publish container 8080 lên loopback host 18080 theo cấu hình lab.
- Mount `/srv` là bind source từ `./public`, ở chế độ read-only.
- Process là UID/GID `65534`, không phải UID 0.

Đây là kiểm chứng runtime cho **một số thuộc tính**. Muốn phê duyệt production còn phải kiểm tra image provenance, hosts, filesystem permissions, TLS/auth, scanner, monitoring và dữ liệu.

### 14.2. Dọn project lab an toàn

```bash
docker compose -f compose.yaml down
```

Lab không có named volume dữ liệu quan trọng. `down` sẽ dừng/xóa container/network mà project quản lý theo phạm vi Compose, nhưng vẫn giữ thư mục `./public` trên host và có thể giữ image trong cache. Không cần `docker system prune`; không chạy lệnh dọn project thật hoặc thêm `-v` theo thói quen.

## 15. Từ lab tới policy gate trong CI/CD

### 15.1. Kiểm tra trong pipeline theo đúng cấu hình deploy

Một pipeline bảo mật tối thiểu có thể tổ chức:

```text
Checkout commit đã được review
          |
          v
Xác nhận Docker/Compose version, context, file set, profiles
          |
          v
docker compose ... config --quiet
          |
          v
docker compose ... config --format json
          |
          v
Policy gate / lược đồ cấu hình / allowlist
          |
          +-- FAIL --> không deploy; chỉ xuất loại vi phạm
          |
          +-- PASS --> quét image/build/dependencies/secrets
                          |
                          v
                      Phê duyệt thay đổi
                          |
                          v
                 Deploy bằng CÙNG inputs
                          |
                          v
                 Inspect runtime + health/smoke tests
                          |
                          v
                    Monitor và rollback
```

**Cạm bẫy lớn:** Review bằng `docker compose -f compose.yaml config`, nhưng triển khai bằng `docker compose -f compose.yaml -f compose.prod.yaml --profile admin up -d`. Lúc đó gate không đánh giá cấu hình thật. CI phải **dùng lại chính xác danh sách file, env source, project scope và profile** trong cả hai bước.

### 15.2. Cách thiết kế policy có thể quản trị

| Kiểm soát | Quy tắc đề xuất | Ngoại lệ cần gì? |
|---|---|---|
| Public port | Mặc định deny cổng không thuộc allowlist | Chủ sở hữu, TLS/auth, firewall, đánh giá exposure |
| Privileged/Docker socket | Mặc định deny | Kiến trúc đã phê duyệt, host/runner isolation |
| Host PID/network/device | Mặc định deny workload thường | Lý do kỹ thuật và giảm quyền |
| Root process | Ưu tiên non-root | Giải thích và biện pháp bù trừ nếu image cần root |
| Filesystem | Rootfs read-only nếu khả thi; writable mounts có phạm vi | Đường ghi thật sự cần thiết và ownership |
| Images | Approved registry/digest/provenance | Exception có hạn định và quét lỗ hổng |
| Secret exposure | Không dùng plaintext trong source/CI artifact | Secret store và rotation đã kiểm tra |
| External volumes/networks | Allowlist rõ owner/data classification | Hợp đồng chia sẻ và teardown |
| Resources/healthchecks | Limit/timeout/monitoring theo SLO | Test tải và chấp nhận rủi ro |

Không tự chọn một cấu hình “chuẩn cứng” cho mọi ứng dụng: có service cần ghi disk, có service cần capability riêng, có database yêu cầu named volume và có gateway thật sự cần cổng public. **Ngoại lệ phải có lý do, chủ sở hữu và ngày rà soát**, không mở quyền rộng toàn project để một service chạy được.

### 15.3. Ngăn leak output của policy gate

Nếu scanner đọc model qua stdin, mặc định **chỉ in finding tổng hợp**: service, loại vấn đề, severity, hướng khắc phục. Không in `environment` đầy đủ, chuỗi kết nối, private registry token hoặc các giá trị secret.

Một pipeline nên:

1. Dùng runner với quyền tối thiểu và thư mục làm việc cô lập.
2. Không bật shell tracing `set -x` khi thao tác credential.
3. Không upload bản `config --format json` thô làm artifact nếu chưa có cơ chế bảo vệ.
4. Giới hạn retention, ACL và audit của logs.
5. Dùng policy-as-code có kiểm thử chính bộ quy tắc; xác nhận đường **deny** thực sự làm job thất bại.
6. Tách quyền **review cấu hình** khỏi quyền **deploy tới daemon production** khi phù hợp.

### 15.4. Gate PASS không có nghĩa được deploy ngay

Ngoài cấu hình Compose, còn cần:

- Quét image, packages và SBOM theo policy.
- Review code ứng dụng, authentication/authorization, input validation, logging.
- Xác nhận secrets/trust roots, TLS/certificate rotation.
- Kiểm tra backup/restore, migration, healthchecks và SLO.
- Xác minh firewall/LB/DNS thật, egress policy và giám sát.
- Kiểm tra host Docker daemon, plugin/volume driver, rootless/userns và chính sách kernel.
- Đánh giá rủi ro đồng thời giữa các CI jobs, project names và tài nguyên external.

`docker compose config` là **điểm xuất phát cần thiết** nhưng không đủ để cấp giấy chứng nhận an toàn cho toàn bộ ứng dụng.

## 16. Đối chiếu sau deploy: runtime drift và tài nguyên đã tồn tại

### 16.1. Vì sao cấu hình render đúng nhưng container vẫn khác?

Các nguyên nhân có thể gồm:

- Bước deploy dùng sai `-f`, `--env-file`, `--profile` hoặc tên project.
- Đã sửa YAML nhưng chỉ chạy `docker compose restart` nên container cũ vẫn giữ HostConfig của lần tạo trước.
- Image tag đã thay đổi nhưng container hiện tại dùng image ID/digest cũ.
- Một người vận hành chạy `docker update` hoặc thao tác trực tiếp với Docker daemon.
- Volume đã có dữ liệu từ deployment trước; thay `POSTGRES_*` không tự đổi database.
- Một service debug cũ còn chạy từ lệnh trước dù profile hiện tại không được bật.
- Một resource external hoặc host path trỏ tới nguồn dữ liệu khác với dự kiến.

### 16.2. Quy trình kiểm chứng runtime

Sau khi deploy bằng đúng input đã phê duyệt:

```bash
docker compose ps -a
docker compose images
docker compose logs --no-color --tail=50
```

Với container ID **đúng service và đúng project**, đọc những trường cần thiết:

```bash
docker inspect --format \
  'image={{.Image}} user={{.Config.User}} privileged={{.HostConfig.Privileged}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  CONTAINER_ID
docker inspect --format '{{json .HostConfig.PortBindings}}' CONTAINER_ID
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

Những lệnh này là ví dụ cho môi trường có quyền truy cập Docker; không dump toàn bộ inspect nếu container có secrets trong environment. Nếu service scale, kiểm tra **tất cả replicas**, không chỉ container đầu tiên.

### 16.3. Không nhầm live network với config network

Container có thể tham gia external network, port được expose qua firewall/load balancer, hoặc có reverse proxy phục vụ endpoint ngoài Compose model. Phải kiểm tra cả network/host policy ở runtime. Rà soát Compose thuần không chứng minh endpoint **thực sự unreachable** từ một vùng mạng không tin cậy.

### 16.4. Quy trình rollback khi phát hiện sai lệch

Nếu phát hiện cấu hình hiệu lực có cổng public ngoài dự kiến hoặc quyền quá rộng:

1. Đánh giá **mức độ ảnh hưởng và thời gian đã phơi lộ**; không chỉ sửa YAML rồi bỏ qua incident.
2. Hạn chế exposure ở firewall/LB/daemon theo thẩm quyền; không thao tác tùy tiện trên host dùng chung.
3. Chuẩn bị bản Compose đã phê duyệt và image định danh rõ ràng; tạo/cập nhật container theo change procedure.
4. Kiểm chứng HostConfig/ports/mounts **sau** khi thay container.
5. Nếu credential có nguy cơ lộ, thực hiện rotation/revoke và điều tra truy cập.
6. Theo dõi logs, metrics và chức năng; ghi lại nguyên nhân gốc và bổ sung policy gate để tránh tái diễn.

**Không mặc định** `docker compose down -v` là một phần của rollback: nó có thể xóa named volume dữ liệu quan trọng. Rollback image không đồng nghĩa rollback schema/database.

## 17. Lỗi rà soát thường gặp và cách xử lý

| Triệu chứng | Nhầm lẫn/nguồn gốc | Hành động đúng |
|---|---|---|
| File gốc bind localhost nhưng container mở cổng public | Override có thêm mapping `0.0.0.0` hoặc biến đổi `WEB_BIND_IP` | Review danh sách `ports` sau merge và runtime PortBindings |
| `config --quiet` PASS nhưng có `privileged: true` | Chỉ kiểm tra cú pháp/model | Dùng security policy gate và phê duyệt ngoại lệ |
| Service debug không có trong `config --services` mặc định | Profile chưa bật | Review mọi profile có thể được deploy; thử `--profile debug` ở config-only |
| Đặt `read_only: true` nhưng app ghi được host | Writable bind/named volume | Kiểm tra từng mount, quyền và target |
| `.env` có password nhưng app không có biến đó | Nội suy khác `environment`/`env_file` | Kiểm tra contract và các biến được đưa vào service |
| `docker compose config` làm lộ secret trong CI log | In mô hình đã nội suy không lọc | Dùng `--quiet`/policy redaction, hạn chế artifact/ACL |
| Đổi image tag nhưng code cũ vẫn chạy | Container cũ chưa recreate/pull | Đối chiếu image ID, deploy đúng quy trình |
| Đổi `user`/`mem_limit` rồi chỉ `restart` | Restart không đảm bảo áp HostConfig mới | `up` để update/recreate, inspect lại |
| Audit chạy trên dev nhưng deploy prod | Sai file list/env/profile/context | Cố định cùng invocation từ CI gate tới deploy |
| App không truy cập DB dù có network | DNS/service name, credentials hoặc readiness sai | Chẩn đoán DNS, TCP, auth, SQL; không mở public DB port |
| Port mở nhưng người kiểm tra tưởng `127.0.0.1` là laptop | Docker daemon từ xa/VM | Kiểm tra endpoint thật trên Docker host |
| Hai CI job làm hỏng dữ liệu nhau | Cùng project, external resource, fixed volume/port | Tách project name, volume, backend và quyền |
| Volume bị xóa trong cleanup | `down --volumes` trên resource không phải test | Chỉ xóa tài nguyên job-owned, có backup và guard |
| Image đã pin digest vẫn bị khai thác | Digest pin không sửa CVE | Cập nhật image/patch, scan, runtime hardening |
| Scanner báo PASS nhưng mount nguy hiểm tên khác | Chính sách chỉ nhận ra một pattern | Cập nhật policy, manual review và kiểm thử với fixture mới |
| Xem `config --profiles` rồi tưởng tất cả profile active | Lệnh liệt kê profile khai báo | Xác định profile được bật bởi invocation hoặc service target |
| Healthcheck xanh nhưng secret/app sai | Healthcheck không chứng minh mọi quyền/truy vấn | Kiểm thử xác thực, schema và nghiệp vụ thực |

## 18. Quy trình phê duyệt trước khi dùng ở môi trường quan trọng

Một bản ghi review nên có **đầu vào, kết quả, quyết định và người chịu trách nhiệm**.

### 18.1. Bước 1 — Ghi lại bối cảnh

Ghi:

- Môi trường, owner, thời điểm, yêu cầu thay đổi và mức độ nhạy cảm của dữ liệu.
- Docker Engine/Compose version và context được dùng để review.
- Git commit, tất cả file Compose/override theo **đúng thứ tự**, profile, nguồn biến (chỉ ghi tên/ID nguồn, không lưu mật khẩu).
- Project name và chính sách chia sẻ network/volume.

### 18.2. Bước 2 — Kết xuất và đánh giá model đã resolve

- Chạy `docker compose ... config --quiet` để xác nhận model phân tích được.
- Chạy chính tổ hợp `config --format json`, đưa qua policy gate kiểm tra `ports`, `privileged`, host namespaces, mounts, user, rootfs và security options.
- Đánh giá phần policy chưa bao phủ bằng manual review: images/build, secrets, networks/external, resources, dependencies, profiles và dữ liệu.
- Không đưa JSON chứa secret vào tài liệu phê duyệt; chỉ lưu **danh sách finding đã redact**.

### 18.3. Bước 3 — Phê duyệt ngoại lệ

Nếu thật sự cần một quyền đặc biệt, tài liệu ngoại lệ phải có: service, quyền cần, mục đích, tác động, biện pháp bù trừ, owner, môi trường áp dụng, thời hạn và kế hoạch loại bỏ. Không nới policy toàn bộ hệ thống chỉ để một dịch vụ chạy được.

### 18.4. Bước 4 — Deploy và kiểm chứng

- Triển khai bằng **chính đầu vào đã được review**.
- Kiểm tra trạng thái/health, image ID, HostConfig, networks, ports, mounts, user và security settings.
- Thử smoke test theo yêu cầu nghiệp vụ; xác minh auth/TLS từ phía client thực.
- Ghi log thay đổi và trạng thái rollback/monitoring.

### 18.5. Bước 5 — Rà soát lại khi có thay đổi

Review không chỉ xảy ra khi thêm service mới. Cần kích hoạt lại khi đổi:

- Compose file, override, profile, `.env`/env source hoặc CI runner.
- Image tag/digest, Dockerfile, base image hoặc package.
- Host networking/firewall, DNS, volume driver, Docker context hoặc Engine version.
- Quyền service account, secrets, certificate, database access hoặc data classification.
- Quy mô replica, ports, resources, dependencies và retry/restart policy.

Một config được phê duyệt tháng trước không tự động phù hợp với topology và mối đe dọa hôm nay.

## 19. Checklist bảo mật Compose trước triển khai

- [ ] Tôi biết **đúng Docker context/host**, working directory, Compose version và project name.
- [ ] Tôi kiểm tra **đủ danh sách `-f` theo thứ tự**, không chỉ file gốc.
- [ ] Tôi xác minh shell/`.env`/`--env-file` và `environment`/`env_file` không bị nhầm lẫn.
- [ ] Tôi dùng `config --quiet` để kiểm tra tính hợp lệ nhưng không xem đó là security approval.
- [ ] Tôi đã review model sau merge/nội suy/profile, không đánh giá raw YAML riêng lẻ.
- [ ] Tôi đã kiểm tra `config --services` cho invocation chính thức và cả những profile có thể được kích hoạt.
- [ ] Tôi không xuất raw `config`/`inspect` chứa environment secrets ra logs/artifacts công khai.
- [ ] Tôi rà soát mọi host port, host IP, protocol và service mở cổng; không giả định `18080:8080` là private.
- [ ] Database/cache/broker không publish host port khi chỉ cần giao tiếp nội bộ.
- [ ] Tôi rà soát shared/external networks, host network và network aliases.
- [ ] Mọi `privileged`, host PID/IPC/network, `devices` và capabilities mạnh đều có lý do/ngoại lệ được phê duyệt.
- [ ] Service thường chạy non-root nếu khả thi; tôi đã kiểm tra UID thực tế của image/container.
- [ ] Root filesystem và các bind/named volumes được review riêng về khả năng ghi.
- [ ] Không mount Docker socket hoặc host path nhạy cảm vào workload thông thường.
- [ ] `security_opt` không vô hiệu hóa seccomp/AppArmor không có lý do được phê duyệt.
- [ ] Secret thật được cấp bằng cơ chế quản lý phù hợp và không có trong Git/Dockerfile/CI logs.
- [ ] Tôi hiểu Compose local secrets không mặc nhiên có mã hóa/rotation/audit tập trung.
- [ ] Image có nguồn tin cậy, version/digest rõ, quét CVE và có quy trình cập nhật.
- [ ] Dockerfile/build context/`.dockerignore` không đưa secret vào image layer.
- [ ] Healthchecks, dependencies, resource limits và restart policy được đánh giá theo nhu cầu thật.
- [ ] Named/external volumes và mount paths đúng owner, có backup/restore/teardown phù hợp.
- [ ] CI dùng project name riêng và không share nhầm host ports/volumes/backend.
- [ ] Chính sách tự động **chặn cấu hình không được phép** và không lộ dữ liệu nhạy cảm.
- [ ] Gate và bước deploy dùng **cùng file set, env sources và profiles**.
- [ ] Sau deploy đã đối chiếu HostConfig/image/ports/mounts của **mọi replica**.
- [ ] Có owner phê duyệt, ngày review, ngoại lệ có thời hạn và phương án rollback.

**Câu hỏi tự kiểm tra**

1. Cấu hình hiệu lực khác một file `compose.yaml` ban đầu ở những bước xử lý nào?
2. Vì sao `docker compose config --quiet` PASS vẫn có thể đi kèm `privileged: true`?
3. Nếu file gốc có `127.0.0.1:18080:8080`, override thêm `0.0.0.0:18081:8080`, có thể có bao nhiêu port mapping sau merge?
4. `config --profiles` có nghĩa các profile đó đều đang bật không?
5. Tại sao cấu hình `WEB_BIND_IP=0.0.0.0` từ shell/`.env` có thể thay đổi mức exposure dù YAML không đổi?
6. Khác nhau giữa `--env-file` ở CLI và `env_file` của service là gì?
7. Một service có `read_only: true` nhưng mount `./data:/data` RW có thể ghi vào `/data` không?
8. Tại sao mount Docker socket với `:ro` vẫn là rủi ro lớn?
9. Vì sao một image pin digest vẫn cần scan và nâng cấp?
10. Tại sao `docker compose restart` có thể không áp dụng thay đổi `user` hoặc `mem_limit`?
11. Nếu app chỉ cần nói chuyện với PostgreSQL trong Compose network, có cần publish 5432 lên host không?
12. Tại sao `config --format json` cần được bảo vệ/giảm dữ liệu đầu ra trong môi trường có secrets?
13. Khi CI job pass policy trên file base nhưng deploy thêm profile `debug`, vấn đề ở quy trình review là gì?
14. Một scanner chỉ kiểm tra `privileged`, ports và Docker socket có thể bỏ sót loại rủi ro nào?
15. Sau khi cấu hình được phê duyệt, tại sao vẫn cần `docker inspect` và kiểm tra runtime?
16. Khi phát hiện bind public ngoài ý muốn, ngoài việc sửa YAML còn cần những hoạt động incident response nào?

## 20. Tài liệu tham khảo chính thức

- [Docker Compose — Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Docker Compose — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Compose Specification — Merge and override](https://docs.docker.com/reference/compose-file/merge/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — Main options and environment variables](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Environment variable precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose — Profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/)
- [Compose Specification — Networks](https://docs.docker.com/reference/compose-file/networks/)
- [Compose Specification — Volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine — Security overview](https://docs.docker.com/engine/security/)
- [Docker Engine — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/)
- [Docker Engine CLI — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Build — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/)
- [Docker Build — Secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Scout — Vulnerability analysis](https://docs.docker.com/scout/)

**Ghi nhớ:** **Review phải bắt đầu từ mô hình Compose sau khi gộp file, nội suy biến và chọn profile, chứ không dừng ở một YAML riêng lẻ.** `docker compose config --quiet` kiểm tra tính hợp lệ cấu hình, **không phải chứng nhận bảo mật**. Hãy soi public ports, quyền root/privileged, Docker socket, mounts, networks, secrets, image và resource settings trong **kết quả hiệu lực**, dùng policy gate có kiểm soát, rồi đối chiếu với Docker runtime thực tế. **Không in secrets ra log; không chạy override rủi ro chỉ để chứng minh scanner đúng; và không deploy cho tới khi cùng tập đầu vào đã vượt review.**
