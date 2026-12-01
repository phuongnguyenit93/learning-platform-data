# Tái sử dụng service bằng `extends` và kiểm tra tài nguyên liên quan

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích `extends` dùng để **kế thừa các thuộc tính của một service Docker Compose**, không phải nhập nguyên ứng dụng hoặc tự tạo các tài nguyên mà service tham chiếu.
- Khai báo `extends.service` khi service mẫu nằm cùng file và `extends.file` khi mẫu nằm ở file khác.
- Dự đoán kết quả merge mapping, scalar và sequence; phân biệt các ngoại lệ như `command`, `entrypoint`, `healthcheck.test` và mount có cùng `target`.
- Kiểm tra những tài nguyên được một service kế thừa nhắc tới: service `depends_on`, named volumes, networks, configs, secrets, `links`, `volumes_from` và các tham chiếu namespace.
- Phát hiện lỗi thiếu tài nguyên được tham chiếu, sai đường dẫn tới service mẫu, tên service sai, vòng kế thừa và cấu hình bảo mật được kế thừa ngoài ý muốn.
- Dùng `docker compose config` và các tùy chọn `--quiet`, `--services`, `--volumes`, `--images` để kiểm tra mô hình cuối trước `up`.
- Chọn hợp lý giữa `extends`, ghép nhiều file bằng `-f`, `include` và YAML anchors/`x-`.
- Thực hành stack Alpine + Redis có healthcheck, network, named volume, config và secret để chứng minh phải khai báo **đầy đủ tài nguyên liên quan**.

Bài thuộc chương **Ghép và tái sử dụng cấu hình** trong module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; quản lý phụ thuộc, secrets, dữ liệu bền vững và sự cố. Tái sử dụng cấu hình giúp giảm trùng lặp nhưng có thể khiến ứng dụng dùng nhầm volume, lộ cổng hoặc thiếu dependency nếu không xem mô hình đã được Compose resolve.

## 1. `extends` kế thừa service, không nhập toàn bộ Compose file

Một ứng dụng có thể dùng cùng image cho `api` và `worker` nhưng khác command. Sao chép toàn bộ cấu hình giữa chúng khiến giá trị chung như `LOG_LEVEL`, user, network hay restart policy dễ lệch theo thời gian.

`extends` cho phép tạo service dựa trên một **service mẫu** và ghi đè những trường cần khác:

```yaml
# compose.yaml: ví dụ cấu trúc trong một file
services:
  base:
    image: alpine:3.20
    environment:
      LOG_LEVEL: info
      APP_MODE: base

  worker:
    extends:
      service: base
    environment:
      APP_MODE: worker
    command: ["sh", "-c", "echo worker-started"]
```

Sau kế thừa, service `worker` có `image: alpine:3.20`, `LOG_LEVEL=info`, `APP_MODE=worker` và command riêng. Nhưng **`base` cũng là service được khai báo trực tiếp dưới `services` của file chính**. Khi chạy toàn bộ project, Compose có thể cố chạy cả `base` và `worker`. `extends` **không tự biến** một service cùng file thành template ẩn.

Nếu muốn lấy cấu hình mẫu mà không để service mẫu thành một service được chạy trong project, cách đơn giản là đặt mẫu ở **file riêng**.

### 1.1. Hai trường của `extends`

```yaml
services:
  api:
    extends:
      file: ./common.yaml
      service: app_base
    environment:
      APP_MODE: development
```

| Trường | Chức năng |
| --- | --- |
| `extends.service` | **Bắt buộc**: tên service mẫu. |
| `extends.file` | **Tùy chọn**: file Compose chứa service mẫu. Nếu không có, tìm mẫu trong file đang tham chiếu. |
| Các trường khác của `api` | Giá trị riêng của service con, có thể bổ sung/ghi đè trường ở mẫu. |

File và tên service phải tồn tại. Kế thừa nhiều cấp như `A → B → C` có thể dùng nếu hợp lệ, nhưng **tham chiếu vòng tròn `A → B → A` bị cấm**.

### 1.2. Mẫu trong file riêng

Cấu trúc:

```text
example/
├── compose.yaml
└── common.yaml
```

`common.yaml`:

```yaml
services:
  app_base:
    image: alpine:3.20
    working_dir: /work
    environment:
      LOG_LEVEL: info
      APP_MODE: base
```

`compose.yaml`:

```yaml
name: extends-basic

services:
  app:
    extends:
      file: ./common.yaml
      service: app_base
    environment:
      APP_MODE: integration
    command: ["sh", "-c", "echo app-started"]
```

Chạy:

```bash
docker compose config --quiet
docker compose config --services
docker compose config
```

Kỳ vọng:

- `config --services` chỉ liệt kê `app` nếu file chính không khai báo service nào khác.
- `app` kế thừa `image: alpine:3.20`, `working_dir: /work`, `LOG_LEVEL=info`.
- `APP_MODE` trở thành `integration` từ service con.
- `app_base` trong `common.yaml` **không tự xuất hiện** như service của project cuối.

Đây là điểm khác với lệnh `docker compose -f compose.yaml -f common.yaml config`: khi bạn **chủ động ghép** cả hai file bằng `-f`, các định nghĩa service/top-level nằm trong những file được chọn có thể được đưa vào mô hình. `extends.file` không phải thao tác merge toàn bộ file.

Nguồn: [Docker Docs — extends](https://docs.docker.com/reference/compose-file/services/#extends) và [Extend your Compose file](https://docs.docker.com/compose/how-tos/multiple-compose-files/extends/).

## 2. Compose ghép thuộc tính service như thế nào?

Không nên hiểu kế thừa như phép nối văn bản YAML. Compose có quy tắc theo **kiểu dữ liệu và thuộc tính**.

### 2.1. Mapping: cùng tên khóa thì service con thắng

Mẫu:

```yaml
services:
  app_base:
    image: alpine:3.20
    environment:
      LOG_LEVEL: info
      APP_MODE: base
      FEATURE_FLAG: "false"
    labels:
      training.owner: platform
      training.stage: base
```

Service kế thừa:

```yaml
services:
  app:
    extends:
      file: ./common.yaml
      service: app_base
    environment:
      APP_MODE: integration
      FEATURE_FLAG: "true"
    labels:
      training.stage: ci
```

Các trường có kết quả tương đương:

```yaml
environment:
  LOG_LEVEL: info
  APP_MODE: integration
  FEATURE_FLAG: "true"
labels:
  training.owner: platform
  training.stage: ci
```

`environment` và `labels` thường được merge theo khóa; khóa trong mẫu không bị ghi đè vẫn còn. Cần kiểm tra biến môi trường nhạy cảm trong mẫu để tránh kế thừa vào service không nên có quyền truy cập.

### 2.2. Scalar: lấy giá trị của service con nếu đã khai báo

`image`, `working_dir`, `restart` và nhiều thuộc tính scalar lấy giá trị của service con khi cả hai bên đều có. Nếu service con **không khai báo**, giá trị từ mẫu vẫn được giữ.

Ví dụ mẫu `restart: "no"`, con `restart: unless-stopped` thì con dùng `unless-stopped`. Không xem các giá trị kế thừa về giới hạn tài nguyên, quyền container hoặc restart policy là mặc nhiên an toàn cho mọi môi trường.

### 2.3. `command`, `entrypoint` và `healthcheck.test` không phải nối mảng

Mẫu:

```yaml
services:
  app_base:
    image: alpine:3.20
    command: ["sh", "-c", "echo base"]
```

Con:

```yaml
services:
  app:
    extends:
      file: ./common.yaml
      service: app_base
    command: ["sh", "-c", "echo child"]
```

`app.command` cuối chỉ là lệnh `echo child`, **không** phải nối sáu phần tử từ hai command. `entrypoint` và `healthcheck.test` cũng có quy tắc override đặc biệt. Với `healthcheck.disable`, việc một service con chuyển healthcheck từ bật sang tắt còn có hạn chế theo Compose Specification; không giả định mọi tổ hợp override đều được phép.

### 2.4. Sequence và các resource có khóa duy nhất

Một số danh sách như `dns` hoặc `cap_add` có quy tắc kết hợp theo chuỗi. Nhưng với mount và port, Compose sử dụng khóa duy nhất:

| Thuộc tính trong service | Khóa xác định phần tử trùng |
| --- | --- |
| `volumes` | Đường dẫn đích `target` trong container. |
| `configs` | Đường dẫn đích `target`. |
| `secrets` | Đường dẫn đích `target`. |
| `ports` | Bộ `ip, target, published, protocol`. |

Ví dụ mẫu có:

```yaml
volumes:
  - old_data:/data
```

Service con có:

```yaml
volumes:
  - new_data:/data
```

Hai mount dùng **cùng target `/data`**, nên entry mới được merge/ghi đè theo target: kết quả dùng `new_data` tại `/data`. Phải khai báo top-level `volumes.new_data` ở model cuối.

Với port, mẫu publish `8080:80` còn service con thêm `18080:80`: vì hai mục có khóa published khác nhau, **cả hai port có thể cùng tồn tại**. Không nghĩ service con tự thay toàn bộ danh sách port; đây là rủi ro mở cổng không cần thiết.

**Nguyên tắc vận hành:** luôn xem `docker compose config` sau merge, nhất là khi template chứa `volumes`, `ports`, `configs`, `secrets`, `network_mode` hoặc bind mount. Tham khảo [Compose Merge Specification](https://docs.docker.com/reference/compose-file/merge/).

## 3. Quan trọng nhất: `extends` không nhập tài nguyên liên quan

Xét service mẫu:

```yaml
# common.yaml — chỉ là service fragment
services:
  app_base:
    image: alpine:3.20
    networks:
      - backend
    volumes:
      - shared_data:/data
    configs:
      - source: app_settings
        target: /etc/settings.ini
    secrets:
      - demo_token
    depends_on:
      cache:
        condition: service_healthy
```

Khi service `app` kế thừa `app_base`, các **trường tham chiếu** trên có thể trở thành một phần của `app`. Nhưng `extends` **không tự khai báo hoặc nhập**:

- Top-level `networks.backend`.
- Top-level `volumes.shared_data`.
- Top-level `configs.app_settings`.
- Top-level `secrets.demo_token`.
- Service `cache` được nhắc trong `depends_on`.

Ngay cả nếu `common.yaml` cũng có thêm các definitions khác ở ngoài `services.app_base`, việc dùng `extends` để lấy `app_base` **không đồng nghĩa import nguyên mô hình đó**.

### 3.1. Bảng kiểm tài nguyên sau kế thừa

| Trường kế thừa | Được sao chép vào cấu hình service con? | Cần bảo đảm riêng |
| --- | --- | --- |
| `depends_on: cache` | Quan hệ với `cache`. | Service `cache` phải có trong model cuối; nếu chờ `service_healthy`, cache cần healthcheck. |
| `networks: [backend]` | Service con tham gia `backend`. | Top-level `networks.backend` hoặc network hợp lệ phải được cung cấp. |
| `volumes: [shared_data:/data]` | Mount tên logic `shared_data` ở `/data`. | Top-level `volumes.shared_data` và đúng lifecycle dữ liệu. |
| `secrets: [demo_token]` | Quyền mount secret cho service con. | Top-level `secrets.demo_token`, nguồn secret thật và quyền file. |
| `configs: [app_settings]` | Quyền mount config cho service con. | Top-level `configs.app_settings`, nguồn config. |
| `links` hoặc `volumes_from` | Tham chiếu tới service/tài nguyên khác có thể nằm trong cấu hình. | Kiểm tra target service và semantics của công cụ/runtime. |
| `network_mode: service:sidecar` | Tham chiếu network namespace service khác. | Service `sidecar` hiện diện và cơ chế chia sẻ tương thích. |
| `pid: service:...` hoặc `ipc: service:...` | Tham chiếu namespace của service khác. | Service được tham chiếu phải có trong project; đánh giá rủi ro cô lập. |

Việc có **tên** tài nguyên trong cấu hình service không đồng nghĩa Compose đã có **định nghĩa** tài nguyên đó. Nếu thiếu, `docker compose config --quiet` thường sẽ báo lỗi mô hình tham chiếu không hợp lệ.

### 3.2. Ví dụ sai: model cuối thiếu resource

`compose.yaml`:

```yaml
services:
  app:
    extends:
      file: ./common.yaml
      service: app_base
```

Giả sử `common.yaml` chứa mẫu `app_base` tham chiếu tới `backend`, `shared_data`, `demo_token`, `app_settings` và `cache` như ở trên. Khi chạy:

```bash
docker compose config --quiet
```

Compose có thể từ chối mô hình vì service `cache` chưa được khai báo hoặc top-level resources còn thiếu. Không giải quyết lỗi bằng cách xóa hết security/secret/dependency bắt buộc chỉ để YAML qua validation; phải khai báo đúng resource trong model chính.

### 3.3. Bài học về biên trách nhiệm

| Lớp | Compose làm được | Điều vẫn phải kiểm tra |
| --- | --- | --- |
| **Kế thừa service** | Ghép thuộc tính từ `app_base` sang `app`. | Service có thừa port, quyền, mount hoặc biến không cần thiết không? |
| **Định nghĩa tài nguyên** | Nhận top-level `volumes`, `networks`, `configs`, `secrets` và services trong mô hình chính. | Tham chiếu tới đúng tài nguyên và đúng môi trường không? |
| **Tạo runtime** | Tạo container/network/volume, mount config/secret theo cấu hình hỗ trợ. | File, quyền, image, Docker context có sẵn không? |
| **Ứng dụng** | Có thể chờ dependency healthy khi `depends_on` yêu cầu. | Ứng dụng có đọc secret, kết nối Redis, retry sau outage và lưu dữ liệu đúng không? |

`docker compose config` kiểm tra mô hình, **không chứng minh** mọi thao tác runtime đều hoạt động được.

### 3.4. Tài nguyên `external`: khai báo không đồng nghĩa Docker sẽ tạo

Nếu mô hình chính khai báo một volume hoặc network là `external: true`, Compose hiểu rằng tài nguyên đã được chuẩn bị và quản lý **bên ngoài project**. Ví dụ độc lập với lab phía dưới:

```yaml
volumes:
  shared_data:
    external: true
    name: organization-shared-data
```

Với trường hợp này, `extends` vẫn chỉ kế thừa mount `shared_data:/data`; định nghĩa `volumes.shared_data` phải nằm trong model chính, và **volume vật lý `organization-shared-data` phải tồn tại trên Docker daemon đích**. Compose không tự tạo external volume bị thiếu. Tương tự, `networks.backend.external: true` yêu cầu network đã được cấp trước. `docker compose config --quiet` có thể kiểm tra cú pháp và tham chiếu, nhưng không thay thế kiểm tra sự tồn tại, quyền sử dụng và nội dung dữ liệu của external resource khi runtime.

**Không đổi volume lab thành `external: true`** nếu chưa tự chuẩn bị tài nguyên tương ứng. External volume không bị Compose tự xóa qua `docker compose down -v`, nhưng vẫn cần backup và quy trình quản trị riêng.

## 4. Bài thực hành: mẫu có đủ dependency, network, volume, config và secret

Bài lab có chủ đích sử dụng `extends` trên một service fragment **có nhiều tham chiếu** để chứng minh trách nhiệm khai báo resource ở project chính. Sử dụng Alpine + Redis, không có mật khẩu thật và không publish cổng Redis ra host.

### 4.1. Chuẩn bị

Điều kiện: Docker Engine hoặc Docker Desktop đang chạy Linux containers, có Compose plugin và có thể tải `alpine:3.20` và `redis:7-alpine`.

Tạo cấu trúc:

```text
compose-extends-lab/
├── compose.yaml
├── common.yaml
├── config/
│   └── settings.ini
└── secrets/
    └── demo-token.txt
```

Các file lab chỉ có dữ liệu giả, không dùng repository production hoặc credential thật. File `common.yaml` nằm cùng thư mục chính để loại bỏ sự mơ hồ về đường dẫn tương đối.

### 4.2. File mẫu `common.yaml`

```yaml
services:
  app_base:
    image: alpine:3.20
    working_dir: /work
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      CACHE_HOST: cache
    networks:
      - backend
    volumes:
      - shared_data:/data
    configs:
      - source: app_settings
        target: /etc/settings.ini
    secrets:
      - demo_token
    depends_on:
      cache:
        condition: service_healthy
```

Mẫu chỉ chứa **service `app_base`**, không phải stack có thể chạy độc lập. Nó tham chiếu tên network `backend`, named volume `shared_data`, config `app_settings`, secret `demo_token` và dependency `cache`, nhưng chưa định nghĩa các tài nguyên tương ứng.

### 4.3. File chính `compose.yaml`

```yaml
name: compose-extends-lab

services:
  app:
    extends:
      file: ./common.yaml
      service: app_base

    environment:
      APP_MODE: integration

    command:
      - /bin/sh
      - -c
      - |
        test -r /run/secrets/demo_token || exit 10
        test -r /etc/settings.ini || exit 11
        test -d /data || exit 12
        echo "app-ready:$${APP_MODE}:$${LOG_LEVEL}"
        sleep 600

  cache:
    image: redis:7-alpine
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 5s

networks:
  backend:

volumes:
  shared_data:

configs:
  app_settings:
    file: ./config/settings.ini

secrets:
  demo_token:
    file: ./secrets/demo-token.txt
```

**Từng tài nguyên đã được khai báo rõ:**

1. Service `cache` tồn tại và có Redis healthcheck; `depends_on.cache.condition: service_healthy` được kế thừa.
2. Top-level `networks.backend` để `app` và `cache` có thể cùng tham gia network.
3. Top-level `volumes.shared_data` để mount vào `/data` cho `app`.
4. Top-level `configs.app_settings` từ file `config/settings.ini`.
5. Top-level `secrets.demo_token` từ file `secrets/demo-token.txt`.
6. Service `app` ghi đè `APP_MODE=integration`; `LOG_LEVEL=info` vẫn kế thừa từ mẫu.

**Dấu `$$` trong command:** trong YAML, `$${APP_MODE}` ngăn Compose nội suy trên máy gọi CLI và giữ biểu thức `${APP_MODE}` cho shell chạy **trong container**. Đây là cách quan sát biến môi trường runtime thay vì giá trị shell trên host.

### 4.4. File config và secret thử nghiệm

`config/settings.ini`:

```ini
[application]
title = Extends Lab
feature_enabled = false
```

`secrets/demo-token.txt`:

```text
demo-only-not-a-real-token
```

Đây là **chuỗi demo công khai**, không phải token thật. Trong dự án thực, secret phải được cấp từ nguồn có kiểm soát, không commit, không đưa vào Docker build context và không in nội dung ra log/CI artifact.

### 4.5. Bước 1 — Kiểm tra tĩnh trước `up`

Đứng tại `compose-extends-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config --volumes
```

Kỳ vọng:

| Kiểm tra | Kết quả dự kiến |
| --- | --- |
| `config --quiet` | Thành công nếu các file nguồn, YAML và tham chiếu hợp lệ. |
| `config --services` | Có `app`, `cache`, **không có `app_base`**. |
| `config --volumes` | Có `shared_data`. |
| `app.environment.APP_MODE` | `integration`. |
| `app.environment.LOG_LEVEL` | `info`. |
| `app.environment.CACHE_HOST` | `cache`. |
| `app.depends_on.cache.condition` | `service_healthy`. |
| `app.networks` | Có `backend`. |
| `app.volumes` | Có named volume `shared_data` tại `/data`. |
| `app.configs` | Có target `/etc/settings.ini`. |
| `app.secrets` | Có secret `demo_token`. |

Với lab **không có giá trị nhạy cảm**, có thể xem thêm:

```bash
docker compose config
```

Đừng lưu nguyên output cấu hình trong CI khi mô hình thật có biến nội suy, config hoặc secret nhạy cảm. Dùng `config --quiet` cho bước validation thường xuyên.

### 4.6. Bước 2 — Chứng minh thiếu resource gây lỗi

Trên **bản sao riêng của lab**, thử bỏ top-level `networks.backend` trong `compose.yaml` mà không sửa `common.yaml`, rồi chạy `docker compose config --quiet`. Kỳ vọng báo thiếu network dù `app_base` vẫn có `networks: [backend]`.

Thử tương tự với `volumes.shared_data`, `configs.app_settings` hoặc `secrets.demo_token`. Khi bỏ service `cache`, `depends_on.cache` của `app` có thể khiến mô hình không hợp lệ.

Các phép thử này là lỗi **cố ý** để hiểu giới hạn `extends`. Đừng xóa resource trên project đang có dữ liệu. Khôi phục model hoàn chỉnh trước khi gọi `up`.

### 4.7. Bước 3 — Khởi chạy và kiểm tra runtime

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 app
docker compose logs --tail=30 cache
```

Sau khi Redis healthy, Compose có thể start `app`. `app` kiểm tra khả năng đọc secret/config và thư mục data, sau đó in thông điệp:

```text
app-ready:integration:info
```

Lệnh `sleep 600` giữ container hoạt động để bạn dùng `exec` quan sát. Khi khoảng ngủ kết thúc, container thoát bình thường; đây **không phải** ví dụ daemon production.

Nếu `app` thoát mã `10`, `11` hoặc `12`, xem lại đường dẫn secret, config hoặc volume theo điều kiện tương ứng, không vội kết luận kế thừa sai.

### 4.8. Bước 4 — Xác minh các mount mà không in bí mật

```bash
docker compose exec app sh -c 'test -f /run/secrets/demo_token && echo secret-mounted'
docker compose exec app sh -c 'test -f /etc/settings.ini && echo config-mounted'
docker compose exec app sh -c 'test -d /data && echo volume-mounted'
docker compose exec app sh -c 'printf "mode=%s level=%s\n" "$APP_MODE" "$LOG_LEVEL"'
docker compose exec cache redis-cli ping
```

Kỳ vọng các dòng:

```text
secret-mounted
config-mounted
volume-mounted
mode=integration level=info
PONG
```

Đây là kiểm tra đường dẫn và biến **không nhạy cảm**, không in giá trị secret. Tồn tại một file secret không tự chứng minh ứng dụng biết sử dụng nó, cũng như lệnh `PING` chưa chứng minh mọi truy vấn nghiệp vụ Redis thành công.

### 4.9. Bước 5 — Dọn lab

```bash
docker compose down
```

`down` mặc định giữ named volume `shared_data`. Chỉ dùng `down -v` nếu bạn đã xác nhận toàn bộ dữ liệu trong volume **thật sự có thể xóa** và chọn đúng project/context. Không đem thói quen này sang database test có dữ liệu cần giữ.

## 5. Đường dẫn và phạm vi tham chiếu file

### 5.1. Vị trí của `extends.file`

Ví dụ:

```text
repository/
├── compose.yaml
└── templates/
    ├── services.yaml
    └── runtime.env
```

`compose.yaml`:

```yaml
services:
  api:
    extends:
      file: ./templates/services.yaml
      service: api_base
```

Theo Compose Specification, `extends.file` dạng tương đối được xác định trong quan hệ với **Compose file chính**. Nếu chuyển file template sang đường dẫn khác, lệnh có thể lỗi không tìm thấy file hoặc không tìm thấy service mẫu.

### 5.2. Đường dẫn bên trong file mẫu cần kiểm tra riêng

Giả sử `templates/services.yaml` có:

```yaml
services:
  api_base:
    image: alpine:3.20
    env_file:
      - ./runtime.env
```

Tài liệu Docker mô tả đường dẫn tương đối của các thuộc tính được kế thừa có thể được điều chỉnh để vẫn trỏ tới nguồn tương ứng khi template ở thư mục khác. Đồng thời, với **merge bằng nhiều `-f`**, quy tắc đường dẫn gắn với file cơ sở đầu tiên.

Để tránh suy đoán sai giữa hai cơ chế, hãy chạy:

```bash
docker compose -f compose.yaml config
```

Rồi kiểm tra đường dẫn đã resolve trong mô hình, xác minh file có tồn tại và có thể truy cập trên môi trường daemon đích. Tránh đường dẫn tuyệt đối gắn với home directory của một người phát triển.

### 5.3. Remote Docker daemon khác laptop chạy CLI

Trong Docker Desktop, source file có thể được chia sẻ qua VM của Desktop. Với remote Docker context, daemon có thể chạy trên máy khác, nên **bind mount host path** phải có ý nghĩa trên máy chạy daemon chứ không tự được copy từ laptop.

`docker compose config --quiet` hợp lệ **không chứng minh** remote daemon mount được source file hay secret đúng quyền. Với CI, xác định runner/daemon, file provisioning và Docker context trước khi `up`.

## 6. `extends` khác `-f`, `include` và YAML anchor thế nào?

| Cơ chế | Tái sử dụng đơn vị nào? | Tác động tới top-level resources/service |
| --- | --- | --- |
| **`extends`** | Thuộc tính của **một service mẫu**. | **Không tự nhập** dependencies/resources được tham chiếu. |
| **`docker compose -f base.yaml -f ci.yaml`** | Toàn bộ các file được ghép theo thứ tự. | Có thể thêm/merge service và top-level definitions từ các file được chọn. |
| **`include`** | Một mô hình Compose khác có project directory riêng. | Copy definitions từ model được include; xung đột tên có cảnh báo/xử lý theo quy tắc include. |
| **YAML anchors và `x-`** | Fragment YAML trong cùng tài liệu. | Là cách tái sử dụng cấu trúc YAML; không tự tạo dependency runtime hoặc nhập file khác. |

### 6.1. Khi nào nên dùng `extends`?

Khi API và worker dùng cùng image hoặc nhiều runtime options nhưng có command khác nhau:

```yaml
# common.yaml
services:
  app_base:
    image: example/app:1.0
    environment:
      LOG_LEVEL: info
      CACHE_HOST: cache
```

```yaml
# compose.yaml
services:
  api:
    extends:
      file: ./common.yaml
      service: app_base
    command: ["/app/api"]

  worker:
    extends:
      file: ./common.yaml
      service: app_base
    command: ["/app/worker"]
```

Đây là cấu hình **khái niệm**, không thể chạy nếu chưa có image và executable tương ứng. Nếu cả hai cần service `cache`, bạn còn phải khai báo nó trong project chính.

### 6.2. Khi nào `-f` phù hợp hơn?

Khi cần base + override cho dev/CI:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config
```

Các file được merge **theo thứ tự**, file sau có thể ghi đè hoặc bổ sung. Cần chú ý sequence có thể được append chứ không phải thay toàn bộ, đặc biệt `ports` và một số mounts.

`-f` thích hợp khi yêu cầu thêm service CI, đổi port và môi trường ở cấp mô hình, không chỉ kế thừa thuộc tính một service.

### 6.3. Khi nào dùng `include`?

Nếu muốn nhập **cả sub-project database** bao gồm PostgreSQL service, network, volume, config và secret, `extends` không đủ. `include` có thể là lựa chọn vì nó tải một Compose model và copy các definitions vào model lớn hơn.

```yaml
include:
  - ./modules/database/compose.yaml

services:
  api:
    image: example/api:1.0
```

File module và image là minh họa. Docker Docs yêu cầu Compose CLI hỗ trợ `include` (tính năng được bổ sung từ **2.20.3**); không dùng tính năng này nếu công cụ triển khai đích không hỗ trợ.

### 6.4. YAML anchor: tái sử dụng fragment trong cùng tài liệu

```yaml
x-common-env: &common-env
  LOG_LEVEL: info
  APP_MODE: development

services:
  api:
    image: alpine:3.20
    environment:
      <<: *common-env
      ROLE: api

  worker:
    image: alpine:3.20
    environment:
      <<: *common-env
      ROLE: worker
```

Anchor `&common-env` và alias `*common-env` chỉ là cơ chế YAML trong cùng tài liệu; không phải cách tham chiếu xuyên file Compose tùy ý. `x-` là namespace extension thường dùng để giữ fragment.

### 6.5. Không dùng `extends` với `docker stack deploy`

Theo Docker Docs, `extends` **không được hỗ trợ khi dùng `docker stack deploy`**. Bài này nói về Docker Compose CLI `docker compose`. Nếu môi trường production sử dụng Swarm stack, phải chọn mô hình cấu hình và công cụ phù hợp thay vì mong tệp Compose hoạt động giống hệt.

## 7. Tài nguyên kế thừa cũng là một vấn đề bảo mật

Khi sửa `common.yaml`, thay đổi có thể lan sang mọi service kế thừa nó.

### 7.1. Đừng đặt mọi quyền vào một template “chung”

Ví dụ nguy hiểm:

```yaml
# Chỉ minh họa thiết kế KHÔNG nên dùng cho template chung
services:
  app_base:
    image: alpine:3.20
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    secrets:
      - production_token
```

Nếu `api` và `worker` đều kế thừa mẫu, cả hai có thể thừa hưởng cấu hình cấp quyền rộng hoặc file nhạy cảm không cần thiết. Đừng chỉ kiểm tra `config --quiet` rồi kết luận an toàn: nó chủ yếu đánh giá mô hình hợp lệ, không đánh giá toàn bộ security posture.

Nên tách:

- Template runtime **không nhạy cảm**: image, log level, resource defaults.
- Mount/secret/port theo nhu cầu của **từng service cụ thể**.
- Network/volume dùng chung nếu có thiết kế rõ về owner, quyền và data lifecycle.
- Kiểm tra diff của model cuối cho mỗi service khi cập nhật template.

### 7.2. Cẩn thận với volumes và ports

Một named volume chứa dữ liệu database không nên được kế thừa vô tình bởi hai database instance độc lập: nhiều tiến trình cùng ghi một data directory có thể gây **hỏng dữ liệu**.

`ports` được merge theo khóa duy nhất. Khi mẫu publish `0.0.0.0:8080:80`, service con có thể giữ port đó dù tác giả chỉ muốn publish cổng riêng của service con. Với local dev, bind `127.0.0.1` khi chỉ cần host truy cập, đồng thời review mô hình cuối và host firewall.

### 7.3. Bảo vệ secret và config

Một file mẫu từ nguồn khác có thể tham chiếu `env_file`, `secrets.file`, `configs.file` hoặc bind mount host path. Các đường dẫn này có thể khiến Compose đọc file trên máy host và cấp dữ liệu vào container. Trước khi chạy `up`, hãy đánh giá:

- File nào được đọc?
- Service nào nhận file/biến đó?
- Đường dẫn có thể trỏ vào tài liệu cá nhân hoặc secret do người khác cấp không?
- Output `docker compose config` có thể làm lộ dữ liệu nhạy cảm khi chia sẻ không?
- Có service nào được phép truy cập Docker socket, host network hay quyền đặc biệt không?

Đừng đưa token thật vào YAML, dùng file mẫu có giá trị công khai cho lab và secret manager/CI secret store cho môi trường thật.

## 8. Quy trình kiểm tra trước khi chạy và trong CI

Một quy trình DevOps thực tế nên có:

1. **Khóa đầu vào:** chọn đúng main Compose file, template file, các override `-f`, `--env-file`, project name và Docker context.
2. **Kiểm tra tĩnh:** dùng `docker compose ... config --quiet` để bắt lỗi cấu trúc, vòng kế thừa, tham chiếu và nguồn file mà Compose kiểm tra được.
3. **Kiểm tra services:** `config --services` xem service mẫu có vô tình được đưa vào model như container chạy thực không.
4. **Kiểm tra network/volume:** xem top-level definitions và mounts thực tế sau kế thừa; không coi tên trong template là resource đã được tạo.
5. **Kiểm tra config/secret:** cấp nguồn file đúng quyền, đúng service; không đưa nội dung bí mật vào log.
6. **Kiểm tra security:** review `ports`, `privileged`, `cap_add`, `network_mode`, bind mounts, `secrets` và image cuối.
7. **Kiểm thử runtime:** chạy trên môi trường thử nghiệm, xem `ps`/healthcheck/logs và kiểm tra kết nối service, config/secret file, data persistence.
8. **Dọn đúng project:** dùng cùng `-f`, `-p`, Docker context; không dùng `down -v` trên volume có dữ liệu cần giữ.

Ví dụ lệnh CI **khi các file đó đã tồn tại**:

```bash
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  config --services
```

Nếu pipeline dùng `up`, cần dùng **đúng bộ file và nguồn biến đã validation**. Không kiểm tra một cấu hình rồi chạy một bộ file khác.

**Nội suy:** Các giá trị như `image: "example/app:${IMAGE_TAG:-dev}"` được Compose nội suy dựa trên shell/`.env`/`--env-file`; với nhiều Compose files, nội suy diễn ra theo từng file trước khi merge. Luôn xem mô hình sau resolve bằng đúng môi trường của CI.

## 9. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Không tìm thấy `extends.file` | Đường dẫn sai hoặc file bị di chuyển. | Kiểm tra main file và template path, chạy `config --quiet`. |
| Không tìm thấy `extends.service` | Tên `app_base` không tồn tại trong file mẫu. | Kiểm tra tên chính xác dưới `services` của template. |
| `Circular reference` | `A extends B` và `B extends A` trực tiếp/gián tiếp. | Tổ chức lại chuỗi kế thừa một chiều. |
| `app_base` xuất hiện trong `config --services` | Template được định nghĩa trong file chính hoặc file template được ghép bằng `-f`. | Tách template ra file chỉ được tham chiếu bằng `extends.file` nếu không muốn chạy nó. |
| `undefined network backend` | Service con kế thừa network nhưng project thiếu top-level khai báo. | Bổ sung `networks.backend` trong model chính. |
| `undefined volume shared_data` | Có mount named volume nhưng không có top-level `volumes`. | Khai báo volume đúng và kiểm tra target dữ liệu. |
| Secret/config chưa được khai báo | Service con kế thừa `secrets`/`configs`, nhưng model thiếu definitions. | Bổ sung top-level resource và chuẩn bị file nguồn an toàn. |
| `depends_on` trỏ tới service thiếu | Template nhắc `cache` nhưng project không khai báo cache. | Bổ sung service cache và healthcheck nếu dùng `service_healthy`. |
| Port bất ngờ bị publish | `ports` của mẫu và service con được merge chứ không phải luôn thay hết. | Xem model cuối; bỏ port khỏi template nếu không dùng chung. |
| Lệnh chạy khác dự kiến | `command` bị override, không nối mảng như tưởng. | Kiểm tra `command` trong `config` và runtime logs. |
| Volume `/data` trỏ nhầm source | Mount của mẫu và con trùng target, con ghi đè source. | Kiểm tra `services.<name>.volumes` và `docker inspect` khi chạy. |
| File config/secret không mount được trong CI | Source chưa được tạo, sai đường dẫn, runner/daemon khác máy dev. | Provision file đúng job; kiểm tra context, quyền và path. |
| Model hợp lệ nhưng app không kết nối Redis | Validation không thay smoke test, DNS/network/runtime/logic retry. | Xem `ps`, healthcheck, logs và kiểm thử qua service DNS. |
| Service kế thừa quyền quá rộng | Template chứa mount Docker socket, `privileged` hoặc token không cần thiết. | Review security diff và tách cấu hình nhạy cảm khỏi mẫu dùng chung. |
| `docker stack deploy` báo thuộc tính cấm | `extends` không hỗ trợ trên Swarm stack deploy. | Chọn cấu trúc/công cụ triển khai tương thích. |

## 10. Bài tập tự đánh giá

### Câu 1 — Service mẫu có tự chạy không?

`compose.yaml` dùng:

```yaml
services:
  api:
    extends:
      file: ./common.yaml
      service: app_base
```

`common.yaml` chỉ có `services.app_base.image: alpine:3.20`.

**Đáp án:** `app_base` không tự được nhập thành service của project chỉ vì `api` kế thừa nó. `docker compose config --services` sẽ chỉ liệt kê những service thực trong model chính, ví dụ `api`.

### Câu 2 — Mapping merge

Mẫu đặt `LOG_LEVEL=info`, `APP_MODE=base`; service con chỉ đặt `APP_MODE=ci`.

**Đáp án:** Service con có `LOG_LEVEL=info` và `APP_MODE=ci`. Những khóa mapping không bị ghi đè vẫn được giữ.

### Câu 3 — Command có được nối không?

Mẫu: `command: ["echo", "base"]`. Con: `command: ["echo", "child"]`.

**Đáp án:** Con có command `["echo", "child"]`, không phải mảng bốn phần tử.

### Câu 4 — Named volume có cùng mount target

Mẫu mount `old_data:/data`, con mount `new_data:/data`.

**Đáp án:** Mount `/data` được merge theo target và dùng source `new_data`. Top-level `volumes.new_data` phải có trong model cuối nếu đây là named volume.

### Câu 5 — `depends_on` có tạo dependency không?

Mẫu có `depends_on.cache.condition: service_healthy`. File chính kế thừa mẫu nhưng không định nghĩa `cache`.

**Đáp án:** Không. `extends` chỉ mang quan hệ tham chiếu; service `cache` phải được khai báo trong project. Nếu đợi healthy, cache phải có healthcheck phù hợp.

### Câu 6 — Có secret trong mẫu là đủ chưa?

Mẫu có `secrets: [api_token]` và file chính chỉ dùng `extends`.

**Đáp án:** Chưa đủ. File chính phải cung cấp top-level `secrets.api_token`, nguồn credential có kiểm soát và service phải được cấp quyền theo mô hình. Không dùng secret thật trong bài lab hoặc commit YAML/`.env` chứa token.

### Câu 7 — Nên chọn `extends` hay `include`?

Nhóm muốn tái sử dụng một template app cho web/worker và **nhập toàn bộ module database** gồm service, network và volume.

**Đáp án:** Dùng `extends` cho template service app; cân nhắc `include` hoặc ghép `-f` khi cần nhập cả module database. `extends` không tự mang mọi resource liên quan vào project.

### Câu 8 — Lỗi security lan từ mẫu

Template chung được sửa để thêm `privileged: true` và mount `/var/run/docker.sock`, các service con không chỉnh gì.

**Đáp án:** Cấu hình nhạy cảm có thể được kế thừa sang mọi service con. Cần review model cuối từng service và tách quyền đó khỏi template chung, không coi `config --quiet` thành công là bằng chứng an toàn.

### Checklist hoàn thành

- Tôi hiểu `extends` kế thừa **một service**, không nhập cả Compose file.
- Tôi biết `extends.service` bắt buộc, `extends.file` tùy chọn và phân biệt mẫu cùng file/khác file.
- Tôi dự đoán được merge mapping, scalar, command và mount/port theo khóa duy nhất.
- Tôi chủ động khai báo dependencies, network, volumes, configs, secrets và namespace references sau kế thừa.
- Tôi biết tại sao file mẫu không tự tạo service `cache` hoặc top-level resource.
- Tôi kiểm tra `docker compose config --quiet` và mô hình đầy đủ trước `up`.
- Tôi xem các trường bảo mật được thừa hưởng như port, bind mount, privileges và secrets.
- Tôi biết lựa chọn giữa `extends`, `-f`, `include` và YAML anchor.
- Tôi có thể hoàn thành lab Alpine + Redis và kiểm chứng cả cấu hình lẫn runtime.

## Tài liệu tham khảo

- [Docker Docs — Define services: extends](https://docs.docker.com/reference/compose-file/services/#extends) — cú pháp, merge, giới hạn resource references và circular references.
- [Docker Docs — Extend your Compose file](https://docs.docker.com/compose/how-tos/multiple-compose-files/extends/) — dịch vụ mẫu trong/ngoài file và đường dẫn tương đối.
- [Docker Docs — Compose Merge Specification](https://docs.docker.com/reference/compose-file/merge/) — mapping, sequence, command và unique resources.
- [Docker Docs — Merge multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — thứ tự `-f` và path resolution của base file.
- [Docker Docs — Include Compose applications](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/) — nhập sub-model và tài nguyên liên quan.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) và [networks](https://docs.docker.com/reference/compose-file/networks/) — khai báo tài nguyên ở top-level.
- [Docker Docs — Compose secrets](https://docs.docker.com/reference/compose-file/secrets/) và [configs](https://docs.docker.com/reference/compose-file/configs/) — quyền cấp file dữ liệu và bảo mật.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — kiểm tra cấu hình được Compose resolve trước runtime.
- [Docker Docs — Trust model for Compose files](https://docs.docker.com/compose/trust-model/) — đánh giá rủi ro host paths, privileges, secrets và templates.
