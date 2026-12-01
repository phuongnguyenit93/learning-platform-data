# Khai báo configs và cấp cho từng service cần đọc

Một ứng dụng nhiều container thường có các tệp cấu hình như quy tắc xử lý request, tính năng đang bật, ngưỡng retry hoặc lịch chạy worker. Không phải service nào cũng cần cùng một tệp: `api` cần cấu hình HTTP, `worker` cần cấu hình hàng đợi, còn một số thiết lập chung được dùng bởi cả hai. Docker Compose có cơ chế **`configs`** để khai báo các nguồn cấu hình và gắn đúng tệp vào từng service cần đọc.

Điểm quan trọng nhất của bài: **khai báo `configs:` ở cấp cao nhất không tự cấp cấu hình cho mọi container**. Service phải liệt kê config trong `services.<service>.configs`. Cấu hình được cấp sẽ xuất hiện dưới dạng tệp bên trong container, thường được mount chỉ đọc. Đây là một cách phân phối cấu hình **không nhạy cảm**, tách khỏi image, nhưng không thay cho hệ thống lưu secrets, quyền truy cập Docker daemon hay sao lưu dữ liệu.

Bài thuộc chương **Configs và secrets** của module **DEVOPS_DOCKER_COMPOSE**. Sau khi học, bạn có thể đọc và viết cấu hình Compose có `configs`, chỉ cấp tệp cần thiết cho mỗi service, kiểm tra mount thực tế, phân biệt configs với environment, volumes và secrets, và xử lý việc thay đổi cấu hình khi xây dựng stack phát triển/kiểm thử tích hợp có network, healthcheck, phụ thuộc và dữ liệu bền vững.

## 1. Vì sao dùng `configs` thay vì đóng gói tệp vào image?

Giả sử cùng một image ứng dụng được dùng cho dev và integration test. Nếu Dockerfile `COPY` trực tiếp mọi cấu hình vào image, thay một ngưỡng retry có thể buộc build lại image, và image dễ mang các giá trị đặc thù của môi trường. Khi khai báo `configs`, image giữ nguyên, còn Compose cấp tệp cấu hình phù hợp tại lúc tạo container.

```text
     File cấu hình trên host / nền tảng triển khai
                │                   │
                ▼                   ▼
       configs: common_cfg    configs: api_cfg
                │                   │
                ├────┐              │
                ▼    ▼              ▼
           service api        service worker
         common + api_cfg     common + worker_cfg
                │                   │
                └── network nội bộ ─┘
```

Trong hình, `api` và `worker` dùng chung `common_cfg` nhưng chỉ nhận tệp riêng của mình. Việc chúng cùng network không tự cho phép container này đọc filesystem của container kia.

| Cách cấp cấu hình | Dạng dữ liệu bên trong container | Phù hợp nhất |
| --- | --- | --- |
| Dockerfile `COPY config ...` | Tệp nằm trong layer image | Cấu hình cố định, là một phần của artifact ứng dụng. |
| `environment` / `env_file` | Biến môi trường của tiến trình | Giá trị ngắn như cổng, feature flag hoặc URL; tránh bí mật trong env. |
| Compose `configs` | Tệp cấu hình được cấp cho service | Tệp văn bản/JSON/YAML/INI không nhạy cảm, cần tách khỏi image và giới hạn theo service. |
| Bind mount `volumes:` | Tệp hoặc thư mục host gắn vào container | Phát triển/hot reload hoặc dữ liệu host quản lý; có thể read-write tùy cấu hình. |
| Compose `secrets` | Tệp secret được cấp cho service | Password, token, certificate key; vẫn cần bảo vệ nguồn và quyền trên host. |
| Named volume | Không gian lưu dữ liệu do Docker quản lý | Database, uploads, dữ liệu có trạng thái cần giữ qua recreate. |

`configs` và `secrets` có cú pháp cấp tệp khá giống nhau, nhưng **phải phân loại nội dung trước khi chọn**: config là dữ liệu cấu hình không bí mật; secret là thông tin nhạy cảm cần biện pháp bảo vệ riêng. Một tệp có nội dung như `DB_PASSWORD=...` không trở nên an toàn chỉ vì được gọi là config.

## 2. Hai vị trí của `configs` trong Compose

Compose dùng cùng từ khóa `configs` ở **hai cấp khác nhau**, với ý nghĩa khác nhau:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - api_settings             # CẤP config cho service api

configs:
  api_settings:                 # KHAI BÁO nguồn config
    file: ./config/api.conf
```

Đọc từ dưới lên:

1. `configs.api_settings.file` ở cấp cao nhất chọn tệp nguồn `./config/api.conf` từ máy có Compose project. Tệp đó phải tồn tại khi Compose cần triển khai nguồn cấu hình.
2. `services.api.configs` đưa config `api_settings` vào **container của service `api`**.
3. Nếu có service `worker` nhưng không liệt kê `api_settings`, worker **không nhận mount config này** chỉ vì config đã tồn tại ở cấp cao nhất.

Nếu service tham chiếu một config chưa khai báo hoặc không tồn tại trên nền tảng, việc tạo stack sẽ không hợp lệ hoặc thất bại. Nếu chỉ khai báo top-level config nhưng không có service nào dùng, không được suy rằng các container vẫn sẽ có tệp đó.

### Cú pháp ngắn: tên config đồng thời xác định đích mặc định

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - api_settings

configs:
  api_settings:
    file: ./config/api.conf
```

Với container Linux theo Compose Specification, cú pháp ngắn thường mount config dưới `/api_settings`. Trên Windows containers, vị trí mặc định có quy tắc khác. Vì ứng dụng thực tế thường đòi một đường dẫn rõ ràng như `/etc/app/config.yaml`, dạng dài sau đây dễ kiểm soát hơn.

### Cú pháp dài: chỉ rõ `source` và `target`

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - source: api_settings
        target: /tmp/api.conf

configs:
  api_settings:
    file: ./config/api.conf
```

- `source` là **tên config logic** đã khai báo ở top-level, không phải đường dẫn host.
- `target` là **đường dẫn tệp trong container**, nơi ứng dụng có thể đọc bằng filesystem API.
- `file` là **đường dẫn nguồn** bên phía máy/nền tảng triển khai; đừng nhầm với `target`.
- Tệp được cấp theo cơ chế config là **read-only theo thiết kế**. Đừng để ứng dụng cố ghi sửa config này ngay trong container; nên thay nguồn và có quy trình áp dụng thay đổi thích hợp.

Có thể đặt `target` khác nhau cho cùng một config ở các service khác nhau nếu mỗi ứng dụng kỳ vọng đường dẫn riêng. Chọn đường dẫn có tên rõ ràng, không chồng lên file quan trọng đã có trong image nếu chưa xác minh hậu quả của mount.

## 3. Phòng lab: hai service nhận ba tệp cấu hình theo nguyên tắc tối thiểu

Lab này dùng Alpine, không cần Dockerfile, registry riêng hoặc thông tin bí mật. Mỗi service chạy nền để ta `exec` vào kiểm tra. Các tệp `.conf` chỉ chứa dữ liệu mẫu công khai, không phải mật khẩu.

Tạo một thư mục mới với cấu trúc:

```text
configs-grants-lab/
├── compose.yaml
└── config/
    ├── common.conf
    ├── api.conf
    └── worker.conf
```

Đừng dùng một thư mục chứa dữ liệu thật vì một số lệnh trong các bài lab Docker khác có thể thay đổi/xóa tài nguyên ngoài ý muốn. Phần thực hành ở đây chỉ dùng project riêng và không publish cổng host.

### Bước 1 — Tạo ba tệp nguồn

Nội dung `config/common.conf`:

```ini
APP_ENV=integration
RETRY_LIMIT=3
```

Nội dung `config/api.conf`:

```ini
HTTP_PORT=8080
API_FEATURE=enabled
```

Nội dung `config/worker.conf`:

```ini
WORKER_CONCURRENCY=2
QUEUE_NAME=jobs
```

Cả ba là **tệp thường** trên máy đang chứa project; đây không phải biến môi trường được Compose tự đọc để đặt vào container. Ứng dụng phải **tự đọc tệp được mount** hoặc được chỉ đường dẫn qua một biến env. Trong lab, ta dùng `cat` để xem nội dung; không tự động `source` các tệp `.conf` như shell script vì cấu hình thực tế có thể không phải cú pháp shell và file từ nguồn không tin cậy.

### Bước 2 — Viết `compose.yaml`

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "while :; do sleep 60; done"]
    configs:
      - source: common_cfg
        target: /tmp/common.conf
      - source: api_cfg
        target: /tmp/api.conf
    healthcheck:
      test: ["CMD-SHELL", "test -r /tmp/common.conf && test -r /tmp/api.conf"]
      interval: 5s
      timeout: 3s
      retries: 5

  worker:
    image: alpine:3.20
    command: ["sh", "-c", "while :; do sleep 60; done"]
    configs:
      - source: common_cfg
        target: /tmp/common.conf
      - source: worker_cfg
        target: /tmp/worker.conf
    healthcheck:
      test: ["CMD-SHELL", "test -r /tmp/common.conf && test -r /tmp/worker.conf"]
      interval: 5s
      timeout: 3s
      retries: 5

configs:
  common_cfg:
    file: ./config/common.conf
  api_cfg:
    file: ./config/api.conf
  worker_cfg:
    file: ./config/worker.conf
```

Lưu ý:

- `api` được cấp `common_cfg` và `api_cfg`; **không** được cấp `worker_cfg`.
- `worker` được cấp `common_cfg` và `worker_cfg`; **không** được cấp `api_cfg`.
- Cả hai đều có target `/tmp/common.conf` nhưng đây là **hai filesystem/container khác nhau**, không phải một file chung có thể sửa từ container.
- Tên file `/tmp/*.conf` được dùng để dễ kiểm tra trên Alpine; trong một ứng dụng thật, có thể đổi sang đường dẫn mà ứng dụng hỗ trợ, ví dụ `/etc/myapp/config.yaml`.
- Healthcheck chỉ xác nhận tệp có thể được đọc bằng quyền của lệnh kiểm tra; nó **không xác nhận cú pháp và ngữ nghĩa cấu hình hợp lệ**. Một ứng dụng thật nên bổ sung bước parse/validate config.

### Bước 3 — Kiểm tra mô hình hiệu lực

Từ thư mục `configs-grants-lab`, chạy:

```bash
docker context show
docker compose version
docker compose -p configs-grants-lab -f compose.yaml config --quiet
docker compose -p configs-grants-lab -f compose.yaml config
```

Ở output, hãy tìm `services.api.configs` và `services.worker.configs`. Kết quả mong đợi là mỗi service nhận **hai** config với `source` và `target` như trong ví dụ. Phần `configs:` cấp cao nhất có **ba** nguồn file; không phải cả ba đều được cấp cho mỗi service.

`docker compose config --quiet` có thể giúp phát hiện lỗi cú pháp hoặc tham chiếu config không hợp lệ, nhưng **không chứng minh rằng Docker daemon có thể mount tệp và ứng dụng đọc được**. Muốn kiểm chứng runtime phải dựng service và thử đọc trong container.

### Bước 4 — Dựng service và xem trạng thái

```bash
docker compose -p configs-grants-lab -f compose.yaml up -d
docker compose -p configs-grants-lab -f compose.yaml ps
```

Với Docker Compose V2 và Docker Engine tương thích, hai service có thể khởi động và đạt trạng thái healthy sau một vài chu kỳ healthcheck. Nếu gặp lỗi, kiểm tra `docker compose ... ps -a` và `docker compose ... logs`. Docker có thể phải pull image Alpine nếu chưa có trong cache.

### Bước 5 — Đọc đúng các config đã cấp

Trong service `api`:

```bash
docker compose -p configs-grants-lab -f compose.yaml exec -T api \
  sh -c 'cat /tmp/common.conf /tmp/api.conf; if test -e /tmp/worker.conf; then echo "UNEXPECTED: worker config mounted"; else echo "worker config not mounted"; fi'
```

Kỳ vọng thấy:

```text
APP_ENV=integration
RETRY_LIMIT=3
HTTP_PORT=8080
API_FEATURE=enabled
worker config not mounted
```

Trong service `worker`:

```bash
docker compose -p configs-grants-lab -f compose.yaml exec -T worker \
  sh -c 'cat /tmp/common.conf /tmp/worker.conf; if test -e /tmp/api.conf; then echo "UNEXPECTED: api config mounted"; else echo "api config not mounted"; fi'
```

Kỳ vọng:

```text
APP_ENV=integration
RETRY_LIMIT=3
WORKER_CONCURRENCY=2
QUEUE_NAME=jobs
api config not mounted
```

Kết quả chứng minh phạm vi **mount config theo service**: service không được khai báo config thì không thấy tệp tại target đó. Đây là cơ chế phân phối file và giảm quyền truy cập ở mức thiết kế Compose; **không phải ranh giới bảo mật tuyệt đối** đối với người có quyền Docker daemon hoặc quyền đọc nguồn file trên host.

### Bước 6 — Đọc metadata để xác minh đường dẫn mount

```bash
docker compose -p configs-grants-lab -f compose.yaml ps -q api
docker compose -p configs-grants-lab -f compose.yaml ps -q worker
```

Lấy container ID trả về và thay vào lệnh sau:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

Trong output của mỗi container, tìm các mount có `Destination` tương ứng `/tmp/common.conf` và tệp riêng. Với triển khai **Docker Compose local và file-backed configs**, tệp config có thể được hiện thực thông qua bind mount; kiểu trong `docker inspect` có thể được báo là `bind`. Điều này **không biến khai báo `configs` thành `volumes` về mặt ý định và phạm vi cấp tệp**, nhưng cho thấy bản chất của cơ chế hiện thực trên nền tảng này.

`CONTAINER_ID` là placeholder phải thay bằng ID thật. Không dán nguyên văn vào shell. Đừng sử dụng lệnh inspect này để suy ra volume dữ liệu đã được backup hoặc config đã được mã hóa: inspect chỉ cho biết Docker đã tạo mount ra sao.

### Bước 7 — Dọn lab

```bash
docker compose -p configs-grants-lab -f compose.yaml down
```

Compose dừng/xóa container và network của project; các tệp `config/common.conf`, `config/api.conf`, `config/worker.conf` vẫn là **tệp trên host** và không bị `down` xóa. Bài lab không có named volume; khi làm việc trong stack thật, tránh `down --volumes` nếu database/ứng dụng cần giữ dữ liệu.

## 4. Kiểm soát phạm vi: top-level config không đồng nghĩa quyền đọc của service

Xét cấu hình ngắn:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - public_settings

  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]

configs:
  public_settings:
    file: ./config/public.conf
```

Trong mô hình này, `api` được cấp `public_settings`; `worker` không có `configs:` nên không được cấp mount. Khi chỉ cần thêm config cho `worker`, sửa **cấu hình cấp quyền của worker**:

```yaml
services:
  worker:
    configs:
      - public_settings
```

Đoạn sau chỉ minh họa **phần khai báo bổ sung** trong Compose, không phải một file độc lập đủ để chạy nếu thiếu khai báo service/image và nguồn config. Cần xác minh output `docker compose config` sau khi hợp nhất các tệp Compose.

Phạm vi cấp tệp nên bám nguyên tắc **least privilege**: service chỉ có những config cần dùng. Tuy nhiên, service được cấp config có thể đọc nội dung theo quyền filesystem bên trong container; một process có quyền thích hợp trong container đó có thể đọc toàn bộ file. Không nên dựa vào config mount để phân quyền giữa hai tiến trình **cùng container**.

### Không nhầm mạng với quyền đọc config

Hai service cùng network có thể kết nối qua tên service và cổng nội bộ, nhưng không mặc nhiên có mount hoặc quyền đọc file của nhau. Ngược lại, một service được cấp file config không cần publish `ports` để đọc file đó. Tài nguyên mạng và filesystem là hai lớp độc lập:

| Thuộc tính | Điều khiển | Không điều khiển |
| --- | --- | --- |
| `services.api.networks` | Network mà API tham gia | File configs có được cấp hay không |
| `services.api.ports` | Cổng được publish ra host | Quyền đọc config nội bộ |
| `services.api.configs` | Config nào được mount vào API | Khả năng network route tới database |
| `services.api.secrets` | Secret nào được cấp cho API | Quyền đọc config khác chưa cấp |
| `volumes` | Mount nguồn dữ liệu với vòng đời tương ứng | Mặc định phân loại dữ liệu thành secret an toàn |

Nếu một tệp cấu hình chỉ cần cho `worker`, không nên cấp cho `api` chỉ vì “hai service cùng một project”. Giảm mount thừa giúp giảm phạm vi ảnh hưởng khi ứng dụng có lỗi hoặc bị xâm nhập, dù vẫn cần quyền host/daemon và chính sách vận hành chặt chẽ.

## 5. Khi cần thay đổi đường dẫn, quyền truy cập và dạng nguồn config

### Đường dẫn nguồn `file` được giải quyết ở phía Compose

Với:

```yaml
configs:
  api_cfg:
    file: ./config/api.conf
```

`./config/api.conf` là đường dẫn **tệp nguồn** theo ngữ cảnh Compose; trong dự án dùng nhiều `-f`, đường dẫn tương đối thường được giải quyết theo thư mục cơ sở của tệp Compose đầu tiên hoặc `--project-directory` nếu được chỉ định. Nếu CI chạy từ workspace khác hoặc dùng Docker context khác, phải xác minh file nguồn thực sự tồn tại và có thể được nền tảng sử dụng.

Một lỗi thường gặp là container có đường dẫn `/tmp/api.conf` trong Compose file nhưng file `./config/api.conf` trên máy không tồn tại: cú pháp YAML có thể hợp lệ, nhưng quá trình tạo container sẽ thất bại. Tạo đúng tệp nguồn hoặc sửa `file:`, **không** thay target bên trong container để chữa lỗi đường dẫn host.

### `uid`, `gid`, `mode` trong cú pháp dài

Compose Specification cho phép các trường truy cập trong dạng dài, ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - source: api_cfg
        target: /tmp/api.conf
        uid: "1000"
        gid: "1000"
        mode: 0444

configs:
  api_cfg:
    file: ./config/api.conf
```

Tuy nhiên, **đừng giả định các thuộc tính này được thực thi giống nhau trên mọi nền tảng**. Với Docker Compose local dùng config nguồn từ `file:`, tài liệu Docker nêu `uid`, `gid` và `mode` không được thực thi đầy đủ theo khai báo vì cơ chế bind mount không hỗ trợ remapping quyền sở hữu theo cách config store chuyên dụng. Hãy kiểm tra UID/GID/mode thực tế **bên trong container** bằng công cụ phù hợp trước khi phụ thuộc vào chúng. Giá trị `mode` trong spec không nên được xem là thay thế cho bảo vệ quyền tệp nguồn trên host.

Tệp config có thể mặc định khả dụng cho tiến trình trong container dưới quyền đọc thông thường; nó không phải nơi phù hợp để đặt mật khẩu chỉ vì bạn ghi `mode: 0400`. Nếu app chạy non-root, kiểm tra quyền đọc file, quyền truy cập thư mục đích và filesystem backend.

### Dạng nguồn `external`

Ngoài file source, một cấu hình có thể tham chiếu **config đã tồn tại trên nền tảng triển khai**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - source: org_policy
        target: /tmp/policy.conf

configs:
  org_policy:
    external: true
    name: organization-policy-v3
```

`external: true` có nghĩa Compose **không tạo config từ file này**; nền tảng phải có đối tượng config `organization-policy-v3` trước khi deploy. Nếu không có, quá trình triển khai sẽ thất bại. **Hỗ trợ external configs phụ thuộc backend/đích triển khai**: ví dụ Docker Swarm có cơ chế quản lý config objects, trong khi Docker Compose local với file-based configs có cơ chế triển khai khác. Đừng lấy ví dụ này làm lệnh chắc chắn chạy trên một standalone daemon không hỗ trợ external config store.

External config có chủ sở hữu/vòng đời ngoài Compose project hiện tại; cần quy định ai được tạo, cập nhật và xóa nó. Trong hệ thống lưu config bất biến, thay nội dung thường cần **tạo phiên bản config mới**, cập nhật tham chiếu rồi redeploy thay vì ghi đè đối tượng đang dùng.

## 6. Thay đổi config đã cấp: reload, restart hay recreate?

Có hai loại thay đổi cần phân biệt:

1. **Thay nội dung tệp nguồn:** đối với file-backed config trong Docker Compose local, tệp có thể được bind mount, nên có thể thấy thay đổi nội dung khi file nguồn được sửa *tại chỗ*. Tuy nhiên, hành vi khi công cụ editor thay thế file bằng inode mới, cách đồng bộ giữa Docker Desktop/daemon từ xa và khả năng reload của ứng dụng có thể khác nhau. Đừng dựa vào việc thay file trên host tự động cập nhật mọi tiến trình đang chạy.
2. **Thay danh sách config được cấp hoặc `target`:** đây là thay đổi **định nghĩa container**. `docker compose restart` chỉ restart container hiện có; nó không bổ sung mount mới hay đổi target. Cần dùng `docker compose up -d` để Compose áp dụng cấu hình mới, có thể recreate service; dùng `--force-recreate` nếu cần chắc chắn tạo mới.

Ví dụ sau khi sửa file `config/api.conf` trong lab:

```bash
docker compose -p configs-grants-lab -f compose.yaml config --quiet
docker compose -p configs-grants-lab -f compose.yaml up -d --force-recreate --no-deps api
docker compose -p configs-grants-lab -f compose.yaml exec -T api cat /tmp/api.conf
```

Chỉ chạy đoạn này nếu lab còn hoạt động hoặc sau khi dựng lại. `--no-deps` cố gắng giới hạn thao tác vào service `api`; trong lab nó không có dependency. Với stack production, đừng bỏ qua phụ thuộc khi cần cập nhật service có liên quan.

Nếu ứng dụng cần nạp lại cấu hình, phải dùng cơ chế thích hợp của ứng dụng: gửi tín hiệu reload, reload endpoint hoặc tạo lại container. **Recreate không tự chứng minh ứng dụng đã parse đúng file mới**; kiểm tra log, healthcheck hoặc hành vi thật sau khi áp dụng.

### Các điểm cần xem trước khi đổi config

- **Giá trị nhạy cảm:** nếu tệp đã chứa token/password, phải chuyển sang secrets/secret store, không tiếp tục phân phối như config công khai.
- **Tính nhất quán:** thay nhiều file riêng lẻ có thể tạo khoảng thời gian các service đọc các phiên bản không tương thích. Nên version hóa cấu hình, kiểm thử rồi cập nhật có kế hoạch.
- **Rolling update:** Docker Compose local không tự triển khai cơ chế rolling/zero-downtime cho mọi ứng dụng. Recreate có thể ngắt kết nối; chuẩn bị retry và khả năng rollback.
- **Dữ liệu:** đổi tệp config không phải lý do xóa named volume. Nếu config thay database schema hoặc thư mục lưu dữ liệu, cần kế hoạch migration và backup riêng.
- **Nguồn quyền truy cập:** người có quyền sửa file config trên host có thể làm thay đổi hành vi container được mount file đó; cần kiểm soát Git review và filesystem permissions.

## 7. Phân biệt `configs` với `secrets`, `environment` và `volumes`

Trong stack Compose, các cơ chế có thể cùng tồn tại:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      APP_ENV: integration
      CONFIG_PATH: /tmp/api.conf
    configs:
      - source: api_cfg
        target: /tmp/api.conf
    secrets:
      - db_password
    volumes:
      - api_data:/var/lib/app

configs:
  api_cfg:
    file: ./config/api.conf

secrets:
  db_password:
    file: ./local-secrets/db_password

volumes:
  api_data:
```

Đoạn cấu hình này **minh họa sự khác nhau**, không phải lab tiếp theo: nếu muốn chạy phải tạo nguồn config và tệp secret, đảm bảo ứng dụng đọc đúng các đường dẫn. Các lớp có vai trò riêng:

| Cơ chế | Đích sử dụng | Lưu ý |
| --- | --- | --- |
| `environment.CONFIG_PATH` | Chuỗi chỉ ra vị trí config | Không tự mount hay tạo tệp config. |
| `configs.api_cfg` | File cấu hình không nhạy cảm | Chỉ cấp cho service đã liệt kê; ứng dụng cần tự đọc file. |
| `secrets.db_password` | Tệp chứa mật khẩu do service được cấp | Tránh in nội dung qua `cat`/log; bảo vệ file nguồn, quyền và secret store. |
| `volumes.api_data` | Dữ liệu ghi bền vững của ứng dụng | Tồn tại qua recreate/down thông thường; cần backup. |

Một secret được cấp trong Compose thường có đường dẫn mặc định kiểu `/run/secrets/<secret_name>` trên Linux hoặc target được cấu hình, nhưng cách bảo mật **khác nhau giữa Docker Compose local và nền tảng orchestration**. Không nên cho rằng secret file trên host đã được mã hóa bởi Docker chỉ vì dùng khóa `secrets`. Với môi trường production, áp dụng chính sách quản lý bí mật phù hợp và quyền cấp theo từng service.

Nếu config của ứng dụng là file YAML dài, việc biến mọi dòng thành environment sẽ làm review khó hơn. Nếu ứng dụng chỉ cần `LOG_LEVEL`, `DATABASE_HOST` và vài giá trị đơn giản, environment có thể thuận tiện hơn một file config riêng. Chọn theo nhu cầu của chương trình, nhưng không trộn secrets nhạy cảm vào configs không bảo vệ.

## 8. Tích hợp vào stack nhiều service, network và healthcheck

Configs chỉ là lớp **cấp nội dung file**, không điều phối kết nối tới service khác. Ví dụ `api` nhận `/tmp/api.conf` với `DB_HOST=db` bên trong, nhưng việc đọc được file không bảo đảm tên `db` phân giải được, PostgreSQL đã chạy hoặc mật khẩu chính xác.

Khi xây một stack hoàn chỉnh, kiểm tra theo thứ tự:

1. **Nguồn config có tồn tại không?** Đúng `file`, đúng thư mục cơ sở, tên logic không trùng hoặc thiếu.
2. **Service được cấp đúng config không?** Xem `services.<service>.configs` trong output `docker compose config`.
3. **Container thấy file ở đâu?** Dùng `exec`/`inspect` để xác nhận `target` và quyền đọc trong đúng container.
4. **Ứng dụng có parse và sử dụng file không?** Kiểm tra startup log, validation, healthcheck; không đồng nhất “file tồn tại” với “cấu hình đã được áp dụng”.
5. **Network và phụ thuộc có đúng không?** Dùng service name/port nội bộ, kiểm tra `depends_on` và healthcheck, không nhầm lỗi ứng dụng chưa ready thành lỗi mount.
6. **Dữ liệu và secrets có tách riêng không?** File config không nên ghi đè named volume, password không nên chứa trong config công khai.

Trong CI, lệnh `docker compose config --quiet` có thể dùng để bắt lỗi cấu hình sớm; nhưng việc mount, quyền đọc và ứng dụng khởi động chỉ được xác nhận sau `up` và smoke test. Mỗi job chạy trên daemon riêng hoặc project name riêng cần tự tạo các file config nguồn cần thiết: chúng **không được build vào image chỉ vì đã có top-level configs**.

### Cấu hình theo môi trường và tính tái tạo

Một dự án có thể có `config/dev.conf` và `config/integration.conf`, sau đó chọn file thông qua nhiều Compose files hoặc một biến nội suy. Ví dụ:

```yaml
configs:
  api_cfg:
    file: "./config/${APP_ENV:-dev}.conf"
```

Đây là ví dụ chỉ minh họa **phần top-level**. Cần chắc chắn biến `APP_ENV` đã được kiểm soát, tệp đích tồn tại và service cấp config `api_cfg`. Không dùng một giá trị biến không được kiểm soát để trỏ file config vào đường dẫn tùy ý chứa dữ liệu nhạy cảm. Khi review CI, xem `docker compose config` để biết đường dẫn file cuối cùng.

Với config file source, việc định phiên bản nội dung bằng Git, checksum hoặc quy trình release giúp tái tạo môi trường tốt hơn việc sửa tay file trực tiếp trên một server. Cần tránh commit thông tin bí mật cùng những file cấu hình công khai này.

## 9. Lỗi thường gặp và cách chẩn đoán

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Container không thấy `/tmp/api.conf` | Service chưa có `configs:`, source/target sai hoặc đã dùng project khác | Xem `docker compose config`, `ps` và đúng `services.api.configs`; inspect mount. |
| File khai báo top-level nhưng service không đọc được | Top-level chỉ định nghĩa nguồn, chưa cấp cho service | Thêm config ở `services.<name>.configs` cho đúng service. |
| `config not found` / undefined config | Tên `source` sai hoặc chưa khai báo top-level | So khớp tên logic và output `docker compose config --quiet`. |
| Lỗi mount vì source không tồn tại | `file: ./config/...` trỏ nhầm đường dẫn hoặc CI không có file | Xác nhận path cơ sở và file trên host/runner đúng context. |
| `Permission denied` khi app đọc config | UID/GID/mode thực tế của file mount không cho phép đọc | Kiểm tra quyền nguồn và quyền trong container; đừng dựa duy nhất vào `uid/gid/mode` khai báo. |
| Ứng dụng báo config invalid dù tệp tồn tại | YAML/JSON/INI sai, đường dẫn app đọc khác, key không được hỗ trợ | Validate định dạng và kiểm tra log ứng dụng. |
| Sửa file config trên host nhưng app giữ giá trị cũ | App cache config hoặc file mount chưa cập nhật như mong đợi | Kiểm tra file thực trong container; reload app hoặc recreate theo kế hoạch. |
| Sau `restart` vẫn thiếu config mới được thêm vào YAML | Restart không thêm mount vào container hiện có | Dùng `docker compose up -d`, nếu cần `--force-recreate` để tạo mới. |
| `external config does not exist` | Dùng `external: true` nhưng đối tượng config chưa có hoặc backend không hỗ trợ | Kiểm tra đích triển khai và chủ sở hữu config; không trộn tùy tiện local Compose/Swarm. |
| Config được cấp cho service không cần | Copy-paste `configs` từ service khác | Rà soát least privilege và xóa grant thừa. |
| Password xuất hiện trong config hoặc log | Nhầm configs với secrets hoặc in file để debug | Phân loại lại dữ liệu, thu hồi secret đã lộ, chuyển sang secret store phù hợp. |
| Local chạy được nhưng CI báo không tìm thấy config | Tệp host không có trong checkout, path khác, bind mount/daemon từ xa | Bảo đảm source file được cấp trong CI và kiểm tra đường dẫn hiệu lực. |

Đừng khắc phục lỗi config bằng cách mở cổng công khai, cấp `privileged` hoặc xóa volume. Những thao tác đó không sửa quyền cấp file đúng service và có thể làm tăng rủi ro bảo mật hoặc mất dữ liệu.

## 10. Checklist triển khai và câu hỏi tự kiểm tra

- [ ] Đã phân loại file: **config không nhạy cảm** hay **secret** cần bảo vệ.
- [ ] Mỗi config được khai báo ở top-level `configs` với nguồn phù hợp.
- [ ] Mỗi service chỉ liệt kê những configs nó thực sự cần trong `services.<name>.configs`.
- [ ] Biết phân biệt `source` (tên config logic), `file` (đường dẫn nguồn) và `target` (đường dẫn trong container).
- [ ] Hiểu cú pháp ngắn và dài, đồng thời chọn target tường minh khi ứng dụng cần đường dẫn ổn định.
- [ ] Kiểm tra tồn tại của file nguồn và quyền đọc trên môi trường Docker thực.
- [ ] Không mặc định `uid/gid/mode` được thực thi với file-backed configs của Docker Compose local.
- [ ] Dùng `docker compose config` để xác minh grant và `exec`/`inspect` để kiểm tra file mount thực tế.
- [ ] Biết cần recreate khi thay danh sách configs hoặc target; cập nhật nội dung file có thể cần reload ứng dụng riêng.
- [ ] Không nhầm configs với runtime environment, named volumes hoặc secrets.
- [ ] Bảo vệ dữ liệu bền vững và không dùng `down --volumes` chỉ để cập nhật config.

**Câu hỏi 1:** Tệp Compose khai báo `configs.api_cfg.file` nhưng không service nào có `configs: [api_cfg]`. Container `api` có tự nhận file không? **Không.** Top-level chỉ khai báo nguồn, service phải được cấp rõ ràng.

**Câu hỏi 2:** Trong lab, vì sao `worker` không nhìn thấy `/tmp/api.conf` dù `api` và `worker` thuộc cùng project? **Vì `worker` không được cấp `api_cfg`.** Network/project chung không đồng nghĩa dùng chung toàn bộ mount.

**Câu hỏi 3:** `source: api_cfg` trong `services.api.configs` có trỏ tới `./config/api.conf` trên host không? **Gián tiếp có, qua định nghĩa top-level `configs.api_cfg.file`.** `source` là tên logic, `file` mới là đường dẫn thực trên host.

**Câu hỏi 4:** Bạn thêm `worker_cfg` vào service `api` trong Compose file rồi chỉ chạy `docker compose restart api`. Mount mới có xuất hiện không? **Không nên kỳ vọng.** Restart giữ cấu hình container cũ; cần `docker compose up -d` để áp dụng và recreate khi cần.

**Câu hỏi 5:** Có nên để private API token trong `configs` rồi bảo vệ bằng `mode: 0400`? **Không.** Config file không phải cơ chế quản lý secrets; quyền của file-backed configs local có giới hạn và không thay bảo vệ nguồn. Dùng `secrets`/secret store phù hợp.

**Kết luận:** Với Docker Compose, quy tắc cơ bản là **khai báo nguồn ở top-level `configs`, rồi cấp tệp có chọn lọc trong `services.<name>.configs`**. Cú pháp dài giúp định rõ đường dẫn ứng dụng đọc; công cụ `config` và `inspect` giúp kiểm chứng thiết kế và mount thực. Tách file config khỏi image tạo thuận lợi cho phát triển/kiểm thử tái tạo, nhưng cần quản lý nguồn, quyền đọc, phiên bản và vòng đời cập nhật như một phần của quy trình vận hành nhiều container.
