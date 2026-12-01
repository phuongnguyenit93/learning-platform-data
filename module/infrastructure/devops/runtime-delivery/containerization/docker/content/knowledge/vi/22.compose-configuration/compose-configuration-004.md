# Tách cấu hình nền với cấu hình bổ sung theo môi trường

Một dự án dùng Docker Compose thường có cùng một tập service ở máy lập trình viên, môi trường kiểm thử và production, nhưng **không nên có cùng mọi giá trị cấu hình**. Development cần bind mount mã nguồn, log chi tiết và publish cổng vào loopback để debug. Production thường dùng image đã phát hành theo digest, giới hạn tài nguyên rõ ràng, ít cổng được công bố và secrets được cấp qua kênh kiểm soát. Nếu sao chép toàn bộ file Compose cho mỗi môi trường, cấu hình có thể **trôi lệch**: một service được sửa ở development nhưng production vẫn dùng command, healthcheck hoặc network cũ.

Docker Compose cho phép xây một **cấu hình nền (base)** dùng chung và bổ sung **các file override theo môi trường**. Điểm khó không phải tạo thêm `compose.dev.yaml`, mà là hiểu **thứ tự nạp file, quy tắc merge, giá trị được thay thế hay nối thêm, cách xử lý đường dẫn, nội suy biến và cách chứng minh cấu hình cuối thực sự đúng**.

Bài học thuộc chương **Cấu hình Compose** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung gắn với Docker Engine, image, container lifecycle, Dockerfile/BuildKit, Compose, network, volume, resource limits, healthcheck và bảo mật chuỗi cung ứng. Trọng tâm là **một mô hình cấu hình có thể kiểm tra được**, không phải chỉ đặt tên file theo `dev`, `test`, `prod`.

## 1. Vì sao cần base và override?

Giả sử hệ thống có ba service:

- `gateway` nhận request HTTP.
- `api` xử lý nghiệp vụ.
- `db` lưu dữ liệu.

Các môi trường có **cấu trúc chung** nhưng mục tiêu khác nhau:

| Thành phần | Development | Staging | Production |
| --- | --- | --- | --- |
| Tên service và cổng nội bộ | Giữ nhất quán | Giữ nhất quán | Giữ nhất quán |
| Nguồn image API | Có thể build từ Dockerfile | Image CI đã phát hành | Image được duyệt theo digest |
| Mã nguồn | Có thể bind mount để hot reload | Không mount source developer | Không mount source developer |
| Log | Debug có kiểm soát | Info | Info/warn, log tập trung |
| Host published ports | Loopback để thử | Hạn chế theo mạng test | Chỉ ingress có chủ đích |
| Secrets | Giá trị thử nghiệm | Secret staging | Secret production, quyền tối thiểu |
| Volume | Dữ liệu phát triển | Dữ liệu thử nghiệm | Dữ liệu có backup/restore |
| Memory/CPU | Nhẹ, phù hợp máy dev | Gần production | Theo kết quả sizing |
| Healthcheck | Có, có thể điều chỉnh nhịp | Điều kiện phát hành | Dùng cho quan sát và điều phối |

**Base** nên mô tả những điều đúng ở mọi môi trường: định danh service, cổng bên trong container, kết nối nội bộ, điều kiện sức khỏe và một số defaults an toàn. **Override** chỉ nên mô tả phần thật sự khác biệt: image/tag, môi trường chạy, published port, mounts, limits, chính sách restart hoặc cấu hình kiểm thử.

```mermaid
flowchart TD
    BASE["compose.yaml: cấu hình chung"] --> DEV["+ compose.dev.yaml"]
    BASE --> TEST["+ compose.test.yaml"]
    BASE --> PROD["+ compose.prod.yaml"]
    DEV --> CD["Compose model cho development"]
    TEST --> CT["Compose model cho test"]
    PROD --> CP["Compose model cho production"]
    CD --> ENGINE["Docker Engine"]
    CT --> ENGINE
    CP --> ENGINE
```

Điểm quan trọng: mỗi lần chạy chọn **một tập file xác định**. Không mặc định kết hợp cả ba override cho dev, test và prod vào cùng một cấu hình.

## 2. Mô hình cấu hình Compose: không phải ba file độc lập

Một file Compose là một phần khai báo của **Compose application model**. Khi cung cấp nhiều file với `-f`, Compose phân tích và kết hợp chúng thành **một cấu hình cuối** trước khi tạo container.

Ví dụ:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

Lệnh trên **chỉ đọc/resolve cấu hình** và in ra kết quả (với các lưu ý về nội suy biến/secrets ở những phần sau). Nó không tự khởi động container. Khi thay `config` bằng `up -d`, Compose dùng model đã hợp nhất để tạo/cập nhật dịch vụ.

### Cấu trúc khuyến nghị

```text
my-project/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── compose.prod.yaml
├── .env.example
├── dev-site/
│   └── index.html
└── app/
    ├── Dockerfile
    └── src/
```

Không bắt buộc phải có đủ mọi file. Cần tránh lặp lại cấu hình chung chỉ để tạo cảm giác các môi trường được tách biệt. Nếu một trường chỉ xuất hiện ở development, đặt nó trong file development. Nếu một trường là ràng buộc an toàn **chung**, đặt trong base hoặc áp dụng thêm policy kiểm tra cấu hình cuối.

### Những phần phù hợp để đặt trong base

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      LOG_FORMAT: json
    networks:
      - backend
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 15s
      timeout: 3s
      retries: 3

networks:
  backend: {}
```

Đây là mẫu minh họa: `example/api:1.0` và `/app/healthcheck` phải được thay bằng artifact thực. **Không nên coi một đường healthcheck giả định là có sẵn trong mọi image**. Với một service có Dockerfile, có thể đặt healthcheck trong image hoặc Compose theo chính sách, rồi kiểm tra giá trị cuối qua `docker compose config` và `docker inspect`.

## 3. Cách chọn file: mặc định, `-f`, thứ tự và `COMPOSE_FILE`

Docker Compose hiện đại nhận diện file cấu hình mặc định như `compose.yaml`/`compose.yml` (và trong một số môi trường các tên legacy `docker-compose.yml`). Khi chạy không nêu `-f`, Compose có thể tự dùng file override mặc định như `compose.override.yaml` nếu hiện diện.

```bash
docker compose up -d
```

Vì vậy **một file `compose.override.yaml` vô tình tồn tại** có thể làm kết quả trên máy một developer khác với CI hoặc production. Đừng chỉ đọc `compose.yaml` rồi khẳng định đó là cấu hình đang chạy.

### Chỉ định rõ tập file

Development:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  up -d
```

Staging:

```bash
docker compose \
  -f compose.yaml \
  -f compose.test.yaml \
  up -d
```

Production (khi đã đáp ứng quy trình phát hành):

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  up -d
```

**Thứ tự có ý nghĩa:** file đầu tạo nền; file sau được dùng để bổ sung hoặc thay thế giá trị theo quy tắc merge. Đảo thứ tự có thể làm đổi environment variables, command, image, host ports hoặc service options.

### `-f` và `COMPOSE_FILE`

Có thể khai báo danh sách file qua biến môi trường `COMPOSE_FILE` theo cú pháp/phân cách danh sách của nền tảng. Tuy nhiên khi viết CI hoặc runbook, nhiều nhóm ưu tiên `-f` tường minh để nhìn thấy ngay **đang áp dụng những file nào**.

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

Không nên đồng thời sử dụng các biến môi trường, aliases và cờ CLI chồng chéo mà không ghi rõ thứ tự ưu tiên. Nếu gặp kết quả bất ngờ, kiểm tra `COMPOSE_FILE`, `COMPOSE_PROJECT_NAME`, các cờ `-f`, `-p`, `--project-directory`, Docker context và shell environment.

## 4. Quy tắc merge cốt lõi: mapping, scalar và sequence

Một sai lầm phổ biến là xem file override như hành vi **thay toàn bộ service**. Compose thường merge **theo cấu trúc**: các thuộc tính không bị ghi đè vẫn được giữ lại.

### 4.1. Scalar: giá trị phía sau thay giá trị phía trước

Base:

```yaml
services:
  api:
    image: example/api:1.0
    restart: "no"
```

Override:

```yaml
services:
  api:
    image: example/api:2.0
    restart: unless-stopped
```

Kết quả logic:

```yaml
services:
  api:
    image: example/api:2.0
    restart: unless-stopped
```

Giá trị `image` và `restart` của override thay bản trước. Nếu override không nhắc đến `restart`, giá trị base được giữ.

### 4.2. Mapping: merge theo khóa

Base:

```yaml
services:
  api:
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      LOG_FORMAT: json
```

Override:

```yaml
services:
  api:
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
```

Kết quả logic:

```yaml
services:
  api:
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
      LOG_FORMAT: json
```

`LOG_FORMAT` còn lại, bởi `environment` là tập khóa/giá trị được merge theo tên biến. Các trường như `labels` cũng có hành vi merge theo khóa tương ứng. Giá trị mới cho một khóa chỉ thay khóa đó, không xóa các khóa khác.

### 4.3. Sequence: nhiều trường được bổ sung thay vì thay thế

Base:

```yaml
services:
  api:
    ports:
      - "127.0.0.1:18091:8080"
```

Override:

```yaml
services:
  api:
    ports:
      - "127.0.0.1:18092:8080"
```

**Không được mặc định** override sẽ xóa cổng `18091`. Với quy tắc merge của Compose, hai port mappings khác nhau có thể cùng tồn tại trong cấu hình cuối. Điều đó có thể mở thêm đường ingress ngoài ý muốn.

Một số sequence được hợp nhất với **khóa duy nhất** riêng, chứ không đơn giản nối mọi phần tử. Ví dụ trong Compose, `ports`, `volumes`, `secrets`, `configs` có quy tắc định danh phần tử; các bản ghi trùng định danh có thể được merge thay vì xuất hiện hai lần.

| Loại trường | Nguyên tắc cần nhớ | Hệ quả |
| --- | --- | --- |
| `image`, `command` ở dạng giá trị đơn, `restart` | Giá trị file sau có thể thay giá trị file trước | Thứ tự file quan trọng |
| `environment`, `labels` | Merge theo khóa | Khóa không bị ghi đè vẫn còn |
| `ports` | Có unique-key semantics; entries khác biệt có thể cùng tồn tại | Dễ publish nhiều cổng |
| `volumes` (service) | Unique key thường liên quan mount target | Cùng target cần kiểm tra bản ghi sau merge |
| `secrets`, `configs` | Unique key theo target | Không coi là append vô điều kiện |
| `command`, `entrypoint`, `healthcheck.test` | Các ngoại lệ đặc biệt, không phải nối mảng tùy tiện | Probe/command có thể bị thay toàn bộ |
| `cap_add`, `dns`, những list khác | Nhiều trường có quy tắc sequence riêng | Xác minh bằng `config` thay vì dự đoán |

**Không lấy YAML merge thuần túy làm thước đo duy nhất.** Docker Compose có **Compose model merge rules**, trong đó một số trường đã được chuẩn hóa về dạng có ý nghĩa riêng.

## 5. Các trường đặc biệt: `command`, `entrypoint`, `healthcheck.test`

Với nhiều trường dạng list, người đọc dễ nghĩ Compose sẽ nối danh sách. Nhưng một số trường có **ngữ nghĩa override trực tiếp**.

Ví dụ base:

```yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
```

Override:

```yaml
services:
  worker:
    command: ["sh", "-c", "echo development; sleep 3600"]
```

Kết quả service chạy command mới, không thực thi tuần tự cả hai commands. Tương tự, `entrypoint` có cơ chế thay thế được định nghĩa riêng. Đừng dùng kiểu “thêm một phần tử command” để mong nó chạy sau lệnh gốc.

Ví dụ với healthcheck:

```yaml
services:
  api:
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 20s
      timeout: 3s
```

File bổ sung:

```yaml
services:
  api:
    healthcheck:
      test: ["CMD", "/app/healthcheck", "--mode", "ready"]
```

`healthcheck.test` được thay theo quy tắc dành cho trường đặc biệt. Các tùy chọn khác như `interval` và `timeout` có thể vẫn kế thừa vì chúng nằm trong mapping `healthcheck`. Nếu muốn thay toàn bộ healthcheck, hãy kiểm tra kết quả sau merge hoặc dùng cơ chế override thích hợp của phiên bản Compose.

**An toàn:** nếu image final không chứa `/app/healthcheck`, healthcheck sẽ luôn fail. Các ví dụ này minh họa semantics, không phải cấu hình có thể chạy với một image bất kỳ.

## 6. Xóa hoặc thay hoàn toàn giá trị: `!reset` và `!override`

Khi chỉ thêm khóa mới, merge mặc định rất hữu ích. Nhưng khi cần **xóa một cấu hình nguy hiểm đã kế thừa**, phải có thao tác rõ ràng.

### `!reset`: đưa trường về giá trị mặc định/rỗng

Ví dụ base có published port:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "0.0.0.0:8080:8080"
```

Trong file override có hỗ trợ custom YAML tag:

```yaml
services:
  api:
    ports: !reset []
```

Mục tiêu là làm rỗng phần `ports` thay vì tiếp tục kế thừa public port. Với một trường mapping hoặc scalar, có thể dùng dạng thích hợp như `!reset null`, tùy trường và phiên bản Compose.

### `!override`: thay toàn bộ, không merge

Một cách khác:

```yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18090:8080"
```

Ở cấu hình hỗ trợ, trường `ports` sau merge chỉ còn danh sách override. Đây là cách diễn đạt “thay hoàn toàn” thay vì “thêm cổng”.

**Tương thích phiên bản:** `!override` yêu cầu Docker Compose mới (được ghi nhận từ Compose 2.24.4 trở đi); `!reset` cũng phụ thuộc parser/Compose version. Không đưa các custom tags vào dự án dùng Compose cũ mà không kiểm tra `docker compose version` và `docker compose config`.

### Không xóa bằng cách chỉ đặt `ports: []`

Trong nhiều merge cases, một danh sách rỗng **không có nghĩa xóa các phần tử đã có trong base**. Ví dụ:

```yaml
services:
  api:
    ports: []
```

không phải cách an toàn để khẳng định “không còn cổng publish”. Dùng cơ chế reset/override được hỗ trợ hoặc đặt base **không có published port**, rồi chỉ môi trường cần công bố mới bổ sung.

**Khuyến nghị kiến trúc:** với cổng nhạy cảm, bind mounts và secrets, thiết kế base theo nguyên tắc **không cấp quyền quá rộng** để việc “xóa đi quyền thừa” trong production ít xảy ra nhất.

## 7. Đường dẫn tương đối: tính theo file Compose cơ sở

Nhiều file Compose không đồng nghĩa mỗi file tự lấy thư mục của nó làm gốc cho mọi relative paths.

Giả sử:

```text
repo/
├── compose.yaml
├── env/
│   └── compose.dev.yaml
├── site/
│   └── index.html
└── api/
    └── Dockerfile
```

Base:

```yaml
services:
  api:
    build:
      context: ./api
```

Override trong `env/compose.dev.yaml`:

```yaml
services:
  api:
    volumes:
      - ./site:/app/site:ro
```

Khi gọi:

```bash
docker compose \
  -f compose.yaml \
  -f env/compose.dev.yaml \
  config
```

Các relative paths trong **mô hình multi-file merge thông dụng** được giải quyết theo thư mục gốc của **file Compose đầu tiên được chỉ định** (`compose.yaml`), chứ không mặc định theo thư mục chứa từng override. Vì vậy `./site` trong override ở ví dụ này muốn trỏ tới `repo/site`, không phải `repo/env/site`.

### Vì sao quy tắc này có ích?

Mọi file override có một gốc path nhất quán, giúp cấu hình không thay đổi nguồn code/mount chỉ vì file bổ sung được cất trong `env/`.

### Những tình huống phải kiểm tra kỹ

- Dùng `--project-directory` có thể ảnh hưởng việc xác định thư mục cơ sở.
- Dùng Compose file từ stdin (`-f -`) hoặc `include` có quy tắc đường dẫn/phạm vi khác; không mở rộng suy luận mù quáng.
- File được chọn bằng đường dẫn tuyệt đối nhưng người chạy đứng ở cwd khác.
- `build.context` thuộc **build-time**, còn `volumes` bind mount thuộc **runtime**.
- Với Docker Engine ở xa, path nguồn bind mount phải được daemon truy cập; việc Compose resolve ra đường dẫn tuyệt đối trên máy chạy CLI **không tự truyền thư mục laptop lên remote host**.

Kiểm chứng:

```bash
docker compose -f compose.yaml -f env/compose.dev.yaml config
```

Xem các trường `build.context`, `volumes.source`, `env_file` và Docker context đang sử dụng. Không sửa quyền rộng hoặc tạo host path trong production chỉ để khiến một mount bị sai “chạy được”.

## 8. Nội suy biến và merge: hai bước có thể cho kết quả bất ngờ

Compose hỗ trợ nội suy cú pháp như:

```yaml
services:
  api:
    image: "registry.example.com/team/api:${APP_TAG:-dev}"
```

Biến `APP_TAG` được lấy theo nguồn interpolation mà Compose hỗ trợ (shell environment, `.env`, `--env-file` và các quy tắc ưu tiên tương ứng).

**Điểm dễ bỏ qua:** Compose thực hiện **interpolation trên từng file trước khi merge** trong mô hình nhiều file. Vì thế một giá trị không có biến trong một file có thể đã được thay bằng mặc định/rỗng trước khi nội dung của file sau được hợp nhất. Không giả định `environment:` của override sẽ cung cấp biến để nội suy `${APP_TAG}` trong phần `image:` của base.

### Ví dụ lỗi dễ gặp

Base:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
```

Override:

```yaml
services:
  api:
    environment:
      APP_TAG: stable
```

`APP_TAG: stable` trong `environment` là **biến runtime của container**. Nó không mặc nhiên trở thành biến **interpolation của Compose CLI** khi phân tích `image:`. Nếu shell/.env không cung cấp `APP_TAG`, `image` có thể vẫn thành `example/api:dev`.

### Ba lớp biến cần phân biệt

| Nguồn | Thời điểm | Công dụng |
| --- | --- | --- |
| Shell environment hoặc `.env`/`--env-file` dành cho Compose CLI | Khi parse Compose | Nội suy `${VAR}` trong cấu hình |
| `environment:` dưới service | Khi tạo container | Cấp biến cho tiến trình runtime |
| `env_file:` dưới service | Khi tạo container | Nạp các runtime environment variables từ file |
| `build.args:` | Khi build image | Truyền Dockerfile ARG, không tự thành runtime env |
| Secrets của môi trường triển khai | Khi runtime/build tùy cơ chế | Dữ liệu nhạy cảm được bảo vệ theo phạm vi |

Một file `.env` **không tự động** đồng nghĩa tất cả biến trong đó đều có mặt trong container. Muốn chuyển một giá trị tới tiến trình, phải khai báo `environment` hoặc `env_file` phù hợp.

### Cách kiểm tra

```bash
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  config
```

Lệnh trên minh họa cách chọn một file biến dành cho Compose CLI. Vị trí file của `--env-file` thường được giải quyết từ thư mục làm việc khi gọi lệnh; với `env_file` trong service lại cần xét path rules của Compose model. **Không đánh đồng hai cơ chế**.

**Bảo mật:** output của `docker compose config` có thể chứa giá trị đã nội suy hoặc runtime environment, kể cả thông tin nhạy cảm. Không đăng toàn bộ output vào issue công khai hay CI log không được che dữ liệu.

## 9. Khi nào dùng `profiles`, khi nào dùng override?

Compose `profiles` cho phép **bật hoặc tắt một nhóm service tùy chọn**, không phải một cơ chế thay đổi mọi thuộc tính của cùng service qua môi trường.

Ví dụ:

```yaml
services:
  api:
    image: example/api:1.0

  debug-ui:
    image: example/debug-ui:1.0
    profiles:
      - debug
```

Khi không bật profile, `debug-ui` thường không được khởi chạy tự động; với:

```bash
docker compose --profile debug up -d
```

Compose cho phép service profile `debug` tham gia mô hình chạy theo quy tắc được hỗ trợ.

| Nhu cầu | Cơ chế thường phù hợp |
| --- | --- |
| Bật công cụ debug/monitoring tùy chọn | `profiles` |
| Đổi log level của `api` ở dev và prod | File override hoặc biến môi trường |
| Đổi host port, mount, resources của cùng service | File override |
| Tạo cấu hình deployment chỉ dùng registry digest | File triển khai riêng hoặc override có kiểm chứng |
| Phối hợp nhiều service cùng optional feature | `profiles`, có thể kết hợp overrides |
| Chặn tuyệt đối một service production | Không chỉ dựa vào profile; có CI/policy kiểm tra model cuối |

**Cẩn thận:** `profiles` có quy tắc riêng với dependency graph, service được nhắm tới trực tiếp và cách khởi động service phụ thuộc. Đừng dùng profile như một security boundary. Một service có profile không phải bí mật hoặc bị cấm truy cập, chỉ là tùy chọn tham gia mô hình khởi động.

## 10. Lab thực hành: base + development + production

Lab dùng **Nginx có sẵn**, không cần biên dịch source, để người học tập trung quan sát cấu hình merge. Ta tạo:

- `compose.yaml`: service `web`, `probe`, network và healthcheck dùng chung.
- `compose.dev.yaml`: thêm bind mount trang HTML, port loopback và log level dev.
- `compose.prod.yaml`: thêm cấu hình mô phỏng production như giới hạn bộ nhớ, restart policy và một port loopback khác.

**Giới hạn của lab:** Nginx không đọc `APP_MODE` hoặc `LOG_LEVEL` theo cách được dùng ở đây; hai biến chỉ phục vụ quan sát **kết quả merge** qua inspect/`printenv`. File production chỉ minh họa cách tách cấu hình, **không phải một cấu hình production hoàn chỉnh** với TLS, registry digest, secrets hay ingress thực tế.

### Điều kiện trước khi chạy

- Docker Engine hoặc Docker Desktop ở chế độ Linux containers.
- Docker Compose CLI plugin (`docker compose version`).
- Quyền pull image `nginx:alpine` và `alpine:3.21`.
- Thư mục mới riêng cho lab; không dùng project `compose-overlay-lab` nếu có workload cùng tên đang chạy.
- Port `18095` và `18096` của Docker host chưa được sử dụng.
- Câu lệnh tạo file ở phần sau dùng Bash/sh; trên Windows PowerShell phải dùng cú pháp tương ứng.
- Không áp dụng `docker compose down -v` trong môi trường chứa volume/dữ liệu quan trọng.

### 10.1. Cấu trúc file

```text
compose-overlay-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.prod.yaml
└── dev-site/
    └── index.html
```

Tạo thư mục và trang test:

```bash
mkdir -p dev-site
printf 'Hello from development override\n' > dev-site/index.html
```

Không tạo file `.env` chứa secrets cho bài lab. Các biến trong ví dụ chỉ là thông số không nhạy cảm.

### 10.2. File `compose.yaml` — cấu hình nền

```yaml
name: compose-overlay-lab

services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    labels:
      com.example.training: "compose-merge"
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/ || exit 1"
      interval: 10s
      timeout: 3s
      retries: 3
    networks:
      - frontend

  probe:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - frontend

networks:
  frontend: {}
```

Đặc điểm của base:

- **Không có `ports`**: chưa công bố cổng Nginx lên Docker host.
- **Không có bind mount**: chưa phụ thuộc thư mục development.
- Hai service được attach cùng `frontend` network, nên `probe` có thể gọi `web:80` mà không cần port mapping.
- `healthcheck` dùng `wget` có trong image Nginx Alpine thông dụng. Nếu image/tag thay đổi và công cụ không có mặt, phải điều chỉnh probe.
- `APP_MODE=base` và `LOG_LEVEL=info` chỉ là values để quan sát merge; chúng **không đổi cấu hình Nginx trong lab**.
- Network `frontend` thuộc project; project name được cố định bằng top-level `name` và có thể được override bằng `-p` khi cần.

### 10.3. File `compose.dev.yaml` — bổ sung cho development

```yaml
services:
  web:
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
    ports:
      - "127.0.0.1:18095:80"
    volumes:
      - type: bind
        source: ./dev-site
        target: /usr/share/nginx/html
        read_only: true
    labels:
      com.example.stage: "dev"
```

Điều đáng chú ý:

- Không cần lặp `image: nginx:alpine`, `healthcheck`, `networks` hay cấu hình của `probe`.
- `APP_MODE` và `LOG_LEVEL` thay các giá trị ở base.
- `com.example.training` từ base vẫn còn, đồng thời thêm label `com.example.stage`.
- Bind mount thay góc nhìn ở `/usr/share/nginx/html`, nên Nginx sẽ phục vụ trang từ thư mục `dev-site/` trên host có hỗ trợ mount.
- Published port chỉ bind `127.0.0.1` phía host nhằm giảm phạm vi public cho bài lab.

### 10.4. File `compose.prod.yaml` — mô phỏng ràng buộc production

```yaml
services:
  web:
    environment:
      APP_MODE: production
      LOG_LEVEL: warning
    labels:
      com.example.stage: "production"
    ports:
      - "127.0.0.1:18096:80"
    restart: unless-stopped
    mem_limit: 256m
```

File này **không có bind mount development**. Nó thay đổi một số runtime policies mà không copy toàn bộ cấu hình nền.

**Lưu ý:** ở đây port production vẫn là loopback để tránh vô tình mở dịch vụ ra mạng; hệ thống production thực phải đi qua ingress/reverse proxy/load balancer có TLS và firewall phù hợp. `mem_limit` cần được kiểm tra Engine thực và sizing theo workload, không chọn 256 MiB như một khuyến nghị chung.

Nếu chọn **cả** file dev và prod trong một lệnh, port bind mount của dev **không tự bị xóa** chỉ vì file prod không nhắc lại. Đó là lý do phải dùng đúng tổ hợp file.

## 11. Đọc cấu hình cuối trước khi chạy — bước quan trọng nhất

### 11.1. Chỉ base

```bash
docker compose -f compose.yaml config
```

Điểm cần xác minh:

- Service `web` có `image: nginx:alpine`.
- Không có host port mapping trong `web.ports`.
- Không có bind mount từ `dev-site`.
- `APP_MODE=base`, `LOG_LEVEL=info`.
- Có network `frontend` và service `probe`.

### 11.2. Base cộng development

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

Dự kiến phần quan trọng của `web` tương đương:

```yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
    ports:
      - target: 80
        published: "18095"
        host_ip: 127.0.0.1
        protocol: tcp
    volumes:
      - type: bind
        source: /ABSOLUTE/PATH/TO/compose-overlay-lab/dev-site
        target: /usr/share/nginx/html
        read_only: true
```

Đây là **trích đoạn minh họa về ý nghĩa**, không phải bản dump chuẩn cố định. `docker compose config` có thể bổ sung nhiều trường chuẩn hóa khác và định dạng cụ thể tùy phiên bản. `source` thực là đường dẫn được resolve trên môi trường người gọi, không phải literal `/ABSOLUTE/PATH/...`.

### 11.3. Base cộng production

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config
```

Điểm phải xác nhận:

- `APP_MODE=production`, `LOG_LEVEL=warning`.
- Host port chỉ là `127.0.0.1:18096:80`.
- **Không** có mount `./dev-site`.
- Có `restart: unless-stopped` và `mem_limit`.
- Các trường base `healthcheck`, `labels.com.example.training`, network vẫn có.

### 11.4. Tránh merge nhầm cả dev và prod

Lệnh sau **không phù hợp cho mục tiêu tách môi trường**:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  -f compose.prod.yaml \
  config
```

Nó có thể cho kết quả chứa đồng thời:

- Cả hai host port mappings `18095` và `18096` nếu chúng là entries khác nhau.
- Bind mount `dev-site` do file prod **không xóa**.
- Environment của file prod vì scalar/mapping keys được override sau cùng.

Một service với `APP_MODE=production` nhưng vẫn gắn thư mục development là một **ví dụ configuration drift nguy hiểm**. Dùng CI kiểm tra deny rules, không chỉ tìm string `"production"` trong output.

## 12. Chạy lab development và xác minh thực tế

Trong thư mục chứa các file đã tạo, xác minh Engine:

```bash
docker context show
docker compose version
```

Sau đó:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  up -d
```

Kiểm tra:

```bash
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=30 web
```

Từ **Docker host** (hoặc Docker Desktop host-forwarding phù hợp):

```bash
curl --fail --show-error http://127.0.0.1:18095/
```

Kết quả dự kiến:

```text
Hello from development override
```

Nginx đang phục vụ `dev-site/index.html` nhờ bind mount. Đây là **runtime mount**, không phải thao tác build image.

### Kiểm chứng environment và DNS nội bộ

```bash
docker compose -f compose.yaml -f compose.dev.yaml \
  exec web sh -c 'printf "APP_MODE=%s LOG_LEVEL=%s\n" "$APP_MODE" "$LOG_LEVEL"'
```

Dự kiến:

```text
APP_MODE=development LOG_LEVEL=debug
```

Từ service `probe`:

```bash
docker compose -f compose.yaml -f compose.dev.yaml \
  exec probe wget -qO- http://web:80/
```

Vì `probe` và `web` cùng network, `probe` gọi tên service `web` và **cổng 80 bên trong container**; nó không cần host port 18095.

Nếu Docker context là **daemon từ xa**, source của bind mount phải tồn tại theo cơ chế host daemon. Việc `docker compose config` hiển thị một absolute path trên laptop không tự đồng bộ thư mục đó sang remote host. Không thử sửa bằng cách cấp quyền host quá rộng.

### Xác minh mount từ Engine

Lấy tên/ID container thực:

```bash
docker compose -f compose.yaml -f compose.dev.yaml ps -q web
```

Sau đó:

```bash
docker container inspect --format '{{json .Mounts}}' CONTAINER_ID
```

`CONTAINER_ID` là placeholder thay bằng output trước. Phần mount cần có `Type=bind`, `Destination=/usr/share/nginx/html`, `RW=false` và source path đúng.

### Dọn project dev trước khi thử prod

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  down
```

Lab không khai báo volumes dữ liệu. Dù vậy, tránh dùng `down -v` thành thói quen ở project khác, vì cờ đó có thể xóa volumes quan trọng.

## 13. Chạy lab production mô phỏng và kiểm chứng

Sau khi đã `down` cấu hình development, chạy:

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  up -d
```

Kiểm tra:

```bash
docker compose -f compose.yaml -f compose.prod.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml \
  exec web sh -c 'printf "APP_MODE=%s LOG_LEVEL=%s\n" "$APP_MODE" "$LOG_LEVEL"'
```

Kỳ vọng:

```text
APP_MODE=production LOG_LEVEL=warning
```

Từ host:

```bash
curl --fail --show-error http://127.0.0.1:18096/
```

Dự kiến thấy trang HTML mặc định của Nginx từ image, **không phải** `Hello from development override`, vì file prod không gắn `dev-site`.

Nếu điều kiện môi trường đáp ứng, xem resource limit thực:

```bash
docker compose -f compose.yaml -f compose.prod.yaml ps -q web
```

```bash
docker container inspect --format \
  'memory={{.HostConfig.Memory}} restart={{.HostConfig.RestartPolicy.Name}}' \
  CONTAINER_ID
```

Giá trị memory theo Docker được biểu diễn bằng **byte**; `256m` theo ngữ nghĩa thông dụng tương ứng 268435456 byte. Nếu không thấy limit thực được áp dụng, kiểm tra Engine, cgroups và Compose version thay vì khẳng định file YAML đã đủ.

### Dọn sau thử nghiệm

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  down
```

Chỉ dọn đúng project lab. Nếu đã đổi `name` hoặc `-p`, kiểm tra tên project trước khi `down` để tránh ảnh hưởng project khác.

## 14. Vì sao không nên dùng override để “xóa” quyền không an toàn trong base?

Xét base không phù hợp:

```yaml
services:
  db:
    image: postgres:17-alpine
    ports:
      - "0.0.0.0:15432:5432"
    volumes:
      - ./local-db-data:/var/lib/postgresql/data
```

Đây là **ví dụ phản diện để phân tích**, không phải hướng dẫn chạy database production. Nó công bố cổng DB lên mọi IPv4 interfaces phù hợp và gắn host path có thể là dữ liệu development. Ngoài ra image database thực cần cấu hình authentication và phiên bản dữ liệu phù hợp.

Nếu file prod chỉ thêm:

```yaml
services:
  db:
    ports:
      - "127.0.0.1:15433:5432"
```

thì không được mặc định cổng public cũ đã bị xóa: các port entries khác định danh có thể **cùng tồn tại**. Bind mount cũ cũng vẫn còn nếu không được reset/override.

### Thiết kế an toàn hơn

Base:

```yaml
services:
  db:
    image: postgres:17-alpine
    networks:
      - data

networks:
  data:
    internal: true
```

Dev override chỉ thêm cổng hoặc volume thử nghiệm khi thật sự cần. Prod override khai báo storage và secrets phù hợp production, không kéo theo mặc định cổng public từ base.

**Nhưng ngay cả cách này cũng chưa phải cấu hình DB chạy hoàn chỉnh**: database cần credentials/secrets, volume, migration, resource limits, backups và policy theo môi trường. Mục tiêu của ví dụ là nguyên tắc **base an toàn theo mặc định**, tránh phải xóa các quyền đã cấp trong base.

## 15. Tách `build` ở development và `image` ở production

Một hệ thống có thể dùng Dockerfile trong dev:

```yaml
# compose.dev.yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: team/api:local-dev
```

Và dùng image đã được CI phát hành trong production:

```yaml
# compose.prod.yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<DIGEST_DA_KIEM_TRA>
```

`<DIGEST_DA_KIEM_TRA>` là placeholder, không copy nguyên để chạy. Cần thay bằng digest thực từ registry sau kiểm thử.

### Cạm bẫy: thêm `image` không tự xóa `build`

Nếu base đã có:

```yaml
services:
  api:
    build:
      context: ./api
```

và file production chỉ thêm `image`, trường `build` **có thể vẫn còn trong model merged**. Điều đó gây rủi ro:

- `up --build` trong production có thể build từ source local ngoài ý muốn.
- CI hoặc operator có thể chạy image khác digest đã được kiểm duyệt.
- Build context có thể không tồn tại trên deployment host.
- Hệ thống khó chứng minh artifact đã test chính là artifact đang chạy.

**Chiến lược tốt:** base không chứa `build` nếu môi trường triển khai không cần; đặt `build` chỉ trong dev override hoặc dùng hai cấu hình triển khai độc lập khi ranh giới build/deploy cần rất rõ.

Nếu tổ chức dùng custom tag hỗ trợ:

```yaml
services:
  api:
    build: !reset null
    image: registry.example.com/team/api@sha256:<DIGEST_DA_KIEM_TRA>
```

Về ý định, file sau xóa cấu hình build được kế thừa. Nhưng hãy kiểm tra version Compose và **kết quả model qua `config`**, không giả định mọi bản parser hỗ trợ `!reset`. Với production nghiêm ngặt, file cấu hình deployment riêng không có `build` giúp đơn giản hóa kiểm soát.

## 16. Tách secrets, configs và biến môi trường cho từng môi trường

Không nên đưa database password, signing keys, API tokens vào file Compose base hoặc override được commit công khai.

### Khác biệt giữa cấu hình không nhạy cảm và secret

| Loại dữ liệu | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Cấu hình thường | Log level, feature flag thử nghiệm, cổng nội bộ | `environment`, Compose file hoặc config file |
| Giá trị nội suy | Registry name, tag, project suffix | Shell/.env/`--env-file` theo policy |
| Cấu hình file | Cấu hình proxy/app không nhạy cảm | Bind readonly, Compose `configs` khi phù hợp |
| Secret | Password, token, private key | Secret manager/Compose secrets/CI secret mechanism thích hợp |
| Dữ liệu ứng dụng | Database files, uploads | Named volume/managed storage có backup |

Một cách mô tả secret runtime với Compose:

```yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - app_token

secrets:
  app_token:
    file: ./secrets/app_token.txt
```

Đây là **ví dụ về cấu trúc**, không phải image hoặc file có sẵn. Trên Compose local, secret từ file có thể được cung cấp cho container dưới dạng mount đọc hạn chế theo cơ chế Engine/Compose; không được suy luận bảo mật giống hệt secret store của Swarm hoặc cloud KMS. Cần xem quyền filesystem host, quyền trong container, secret rotation và bản sao lưu/log.

### Không đưa secret vào output `config`

Vì Compose có thể hiển thị các runtime values đã resolve, pipeline không nên in toàn bộ `docker compose config` ra log công khai nếu chứa credentials. Có thể lưu kết quả validation vào artifact có quyền hạn chế hoặc chạy kiểm tra mục tiêu với dữ liệu đã được redacted.

Thực hành phù hợp:

1. Dùng giá trị **không nhạy cảm** ở file mẫu hoặc CI validation.
2. Cấp secrets tại deployment bằng kênh được phê duyệt.
3. Kiểm tra đường dẫn, permission và sự tồn tại của secret trên đúng Docker host.
4. Không commit file secret thật hay dùng `build.args` để truyền token.
5. Thay credentials khi có dấu hiệu lộ; tránh đưa giá trị secret vào error messages.

## 17. Project name và môi trường: tránh ghi đè tài nguyên của nhau

Docker Compose dùng **project name** để nhóm container, networks và nhiều tài nguyên đi kèm. Cùng thư mục/file cấu hình nhưng khác project name có thể tạo các bộ tài nguyên khác nhau.

Trong lab đã dùng:

```yaml
name: compose-overlay-lab
```

Có thể override project name khi cần:

```bash
docker compose -p overlay-dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d
```

```bash
docker compose -p overlay-stage \
  -f compose.yaml -f compose.prod.yaml \
  up -d
```

Tên project khác nhau giúp tránh một số xung đột tên tài nguyên. Nhưng **không tự ngăn host port collision**, vì hai project cùng publish `127.0.0.1:18095` thì vẫn tranh cùng cổng host. External networks, explicit volume names và bind mounts tới cùng host path cũng có thể chia sẻ tài nguyên giữa các projects.

### Cần ghi nhớ thứ tự ưu tiên của tên project

Compose có các nguồn xác định project name như `-p`, `COMPOSE_PROJECT_NAME`, top-level `name` và tên thư mục dự án. Khi nhiều nguồn hiện diện, cờ CLI thường có mức ưu tiên cao. Đừng chỉ nhìn `name:` rồi khẳng định chắc chắn mọi container được tạo dưới cùng project.

Kiểm tra:

```bash
docker compose -p overlay-dev \
  -f compose.yaml -f compose.dev.yaml \
  config
```

Với hệ thống dùng cùng host cho nhiều môi trường, đặt tên project, networks, volumes và host ports có chủ đích, tránh thao tác `down` trên nhầm môi trường. Quan trọng hơn, **production không nên chia sẻ Docker daemon/host với code dev không tin cậy** chỉ vì đã dùng project name khác.

## 18. Dùng `x-*`, anchors, `extends` và `include`: khi nào nên cân nhắc?

Khi có nhiều services giống nhau, file Compose có thể dài. Có các cơ chế giảm lặp khác với `-f`.

### Extension fields `x-*` và YAML anchors

Ví dụ trong **cùng một file YAML**:

```yaml
x-common-env: &common-env
  LOG_FORMAT: json
  TZ: UTC

services:
  api:
    image: example/api:1.0
    environment:
      <<: *common-env
      APP_ROLE: api

  worker:
    image: example/worker:1.0
    environment:
      <<: *common-env
      APP_ROLE: worker
```

Anchors và YAML merge key hữu ích để tái sử dụng mapping trong **một YAML document**. **Không giả định một anchor định nghĩa trong `compose.yaml` có thể được tham chiếu trực tiếp bằng alias trong `compose.prod.yaml`**: mỗi file được parse riêng theo cơ chế YAML. Và merge key YAML `<<` không đồng nghĩa hoàn toàn với Compose multi-file merge.

### `extends`

`extends` cho phép tái sử dụng cấu hình service theo quy tắc Compose. Nhưng cần xem quan hệ giữa service kế thừa, tài nguyên phụ thuộc và khả năng hợp nhất; một file được extends không tự tạo toàn bộ network/volume cần thiết theo cách người dùng tưởng.

### `include`

`include` trong Compose hiện đại cho phép đưa vào những mô hình Compose khác như thành phần ứng dụng, có quy tắc path/project riêng. **Không được đánh đồng `include` với một `-f` override thông thường**. Mức hỗ trợ phụ thuộc phiên bản Compose; khi dùng cần kiểm tra tài liệu và `config` trên phiên bản thực tế.

**Nguyên tắc lựa chọn:** với vài môi trường và cùng service graph, `-f base -f env` là điểm khởi đầu rõ ràng. Chỉ tăng mức trừu tượng bằng `x-*`, `extends`, `include` khi nó thực sự giảm trùng lặp mà không che giấu quyền, mounts, ports hoặc image sources.

## 19. Kiểm tra cấu hình cuối trong CI/CD

Một pipeline ổn định nên kiểm tra **Compose model đã hợp nhất**, không chỉ lint YAML từng file.

### Quy trình gợi ý

```mermaid
flowchart TD
    SRC["Commit Compose + Dockerfile"] --> VAL["Validate từng tổ hợp file"]
    VAL --> MERGE["Inspect merged model"]
    MERGE --> POLICY{"Policy đạt?"}
    POLICY -->|Không| FAIL["Fail CI / sửa cấu hình"]
    POLICY -->|Có| TEST["Build/pull + integration tests"]
    TEST --> ART["Ghi image digest, logs, results"]
    ART --> RELEASE["Phê duyệt và triển khai"]
```

Ví dụ các phép kiểm có thể chạy trong CI với một project test không có secrets thật:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.test.yaml config
docker compose -f compose.yaml -f compose.prod.yaml config
```

Chỉ chạy tổ hợp file **tồn tại trong repository**; `compose.test.yaml` trong ví dụ ở đây là tùy chọn, không thuộc lab bắt buộc. Để dùng trong CI, có thể thay `config` bằng bước kiểm tra machine-readable output khi phiên bản hỗ trợ và viết assertions trong ngôn ngữ/hệ thống CI của tổ chức.

### Các điều kiện nên chặn phát hành

- Production **không** có bind mount vào thư mục source developer.
- Database/admin/debug services **không** có published ports rộng ngoài ý định.
- Production `api` chỉ dùng image đã được phát hành từ registry hoặc build đã được phê duyệt; digest được ghi nhận.
- Không có `privileged: true`, Docker socket mounts, host networking hoặc capability rộng nếu chưa có ngoại lệ được phê duyệt.
- Không có literal passwords, tokens và private keys trong Compose/environment output.
- Network, volume, healthcheck và resource limits đúng policy.
- Không có `profiles` vô tình bật debug endpoints.
- Compose version, image platforms và deployment Engine tương thích.
- Biến cần thiết phải được nội suy đầy đủ và không rơi về giá trị mặc định nguy hiểm.
- Có smoke/integration tests xác nhận runtime image/config phù hợp với model.

### `config` là điều kiện cần, chưa phải bằng chứng đủ

`docker compose config` có thể cho model hợp lệ trong khi:

- Image không có trong registry hoặc quyền pull không đủ.
- Dockerfile không build được, build context thiếu file.
- Host port bị chiếm hoặc bind source path không tồn tại trên daemon host.
- Healthcheck trong image thiếu lệnh được gọi.
- Container chạy nhưng ứng dụng không xử lý request.
- Memory limit không được kernel/cgroup hỗ trợ như kỳ vọng.

Sau khi cấu hình tĩnh đạt, vẫn cần **test trên Docker Engine và nền tảng thực tế** và đọc `docker inspect` để xác nhận cấu hình đã được áp dụng.

## 20. Các lỗi thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| `up` trên laptop khác với CI | Tự động nạp `compose.override.yaml`, env vars hoặc phiên bản Compose khác | Dùng `-f` rõ ràng, ghi `docker compose version` |
| Dev dùng log debug nhưng prod cũng debug | Chọn nhầm override hoặc biến nội suy bị ghi đè | `docker compose -f ... config`, kiểm tra `environment` |
| Prod có cả cổng dev và prod | `ports` được merge, không tự thay danh sách | Base không publish; dùng reset/override khi cần |
| Prod vẫn mount source từ laptop | File dev bị đưa vào tổ hợp prod hoặc mount chưa bị reset | Kiểm tra `.volumes` trong model cuối |
| `ports: []` không xóa port base | Empty list không mặc định làm reset | Dùng `!reset` hoặc thiết kế lại base |
| `!override` gây parse error | Compose quá cũ hoặc custom tag không được hỗ trợ | Kiểm tra Compose version, dùng file độc lập |
| Prod override `image` nhưng vẫn còn `build` | Multi-file merge giữ mapping chưa bị reset | Tách `build` sang dev, hoặc reset được kiểm chứng |
| `APP_TAG` trong service environment không đổi image tag | Runtime env khác Compose CLI interpolation | Cấp biến qua shell/.env/`--env-file` |
| `.env` có biến nhưng process trong container không thấy | `.env` không tự cấp toàn bộ runtime vars | Dùng `environment` hoặc `env_file` rõ ràng |
| Bind mount trong override ở thư mục `env/` sai nguồn | Relative path được xử lý theo base file | `config` rồi xác minh source trên daemon host |
| Compose config đúng nhưng bind mount remote thất bại | Daemon không có đường dẫn của laptop | Provision source trên host daemon hoặc đổi storage |
| Nginx trả trang mặc định thay vì file dev | Dev override không được chọn hoặc mount không đúng | `config`, inspect `.Mounts`, kiểm tra file source |
| `labels` của base không mất khi override thêm label | Mapping merge theo key | Ghi đè/xóa key có chủ đích |
| `command` override làm mất command gốc | Trường command được thay trực tiếp | Định nghĩa command hoàn chỉnh trong override |
| Healthcheck vẫn dùng timeout base | Override chỉ thay `test`, không thay mọi field | Inspect merged `healthcheck` |
| Port loopback không truy cập được từ laptop | Docker Engine ở remote server | Kiểm tra context, host firewall và routing |
| Hai Compose projects vẫn xung đột | Cùng host port, external volume hoặc bind source | Kiểm tra tài nguyên chia sẻ ngoài project name |
| Deploy image tag cũ | Pull policy/cache hoặc tag mutable | Kiểm tra digest và `docker compose pull` theo policy |
| `docker compose restart` không áp dụng override mới | Restart không recreate container với model mới | `up -d`/recreate có kiểm soát, kiểm tra image ID |
| DB mất dữ liệu sau recreate | File ở writable layer hoặc volume khác tên | Inspect mounts, backup và volume names |
| `config` để lộ credentials trong CI logs | Đã nội suy hoặc resolve environment nhạy cảm | Không in secrets; che log và dùng secret manager |
| `profiles` làm service debug chạy ngoài ý muốn | Profile được bật hoặc service được nhắm trực tiếp | Kiểm tra active profiles và model chạy |
| Production job chạy nhầm project | `-p`/`COMPOSE_PROJECT_NAME`/top-level `name` khác | In project ID và chọn đúng target trước deploy |
| Giá trị `mem_limit` có trong YAML nhưng không hiệu lực | Runtime/cgroup hoặc phiên bản không hỗ trợ | `docker inspect` và cgroup metrics |
| `docker compose config` hợp lệ nhưng app unhealthy | Probe, app startup, dependency, CPU/RAM, mạng | Đọc logs, health status, thực thi test |

### Quy trình điều tra có thứ tự

1. **Ghi lại lệnh Compose chính xác:** thứ tự `-f`, `-p`, env file, profiles và CLI flags.
2. **Kiểm tra context:** Engine local hay remote, Docker Desktop/VM hay Linux native.
3. **In model cuối trong phạm vi an toàn:** `docker compose ... config`; không lộ secrets.
4. **So sánh từng trường quan trọng:** image/build, ports, volumes, networks, labels, environment, health, resources.
5. **Kiểm tra paths:** relative path dựa theo base file; bind path cần tồn tại ở daemon host.
6. **Đọc trạng thái runtime:** `docker compose ... ps`, `logs`, `docker inspect` container thực.
7. **Phân loại lỗi:** cấu hình merge, image source, container recreate, network, storage hay app.
8. **Sửa một nguyên nhân tại một thời điểm:** chạy lại `config`, kiểm thử trên môi trường đích và lưu bằng chứng.

Đừng dùng `docker system prune -a`, `docker compose down -v`, đổi `--privileged` hoặc tắt firewall như “cách sửa” chung cho lỗi Compose merge. Các thao tác đó có thể phá dữ liệu hoặc làm tăng bề mặt tấn công.

## 21. Checklist thiết kế cấu hình đa môi trường

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Những gì thực sự dùng chung? | Được đặt trong base mà không chứa khác biệt môi trường |
| Mỗi môi trường có file bổ sung rõ ràng? | `compose.dev.yaml`, `compose.prod.yaml` hoặc quy ước tương đương |
| Lệnh CI/deploy có `-f` tường minh? | Không phụ thuộc implicit override hoặc biến môi trường khó quan sát |
| Thứ tự file đúng? | Base trước, override của môi trường sau |
| Các scalar và mappings có được hiểu đúng? | Image/env/labels/command không bị đổi ngầm |
| Các sequences có gây lộ quyền thừa? | Ports, volumes, networks, secrets và configs sau merge |
| Có dùng custom reset/override tags? | Compose version hỗ trợ và `config` xác nhận |
| Relative paths có đúng gốc? | Build context, bind mounts, env_file và `--project-directory` |
| Đã phân biệt CLI interpolation và runtime env? | `${VAR}`, `.env`, `--env-file`, `environment`, `env_file` |
| Có secrets trong model/log? | Secret manager, quyền truy cập, redaction |
| Production có build local ngoài ý muốn? | Không có `build` hoặc build policy được duyệt |
| Image được định danh đúng? | Registry, digest, manifest/platform và provenance |
| Project name có tránh trùng lặp? | `-p`, top-level name, networks và volume names |
| Published ports có đúng phạm vi? | Host IP, IPv4/IPv6, firewall và ingress |
| Volumes có được bảo vệ? | Mount paths, backup/restore, không xóa bằng `down -v` |
| Health/resources có thực thi? | Inspect Engine, cgroup/health status |
| Có test negative cases? | Dev mounts/public debug endpoints không xuất hiện ở prod |
| Có kiểm thử end-to-end? | Compose up, smoke test, integration và readiness |
| Có rollback và release record? | Image digest, Compose model/version, artifacts |
| Có runbook xử lý cấu hình trôi? | Exact command, env inputs, config output, runtime inspect |

## 22. Câu hỏi tự kiểm tra

1. Vì sao một dự án nên dùng cấu hình nền và file bổ sung thay vì copy toàn bộ Compose file cho từng môi trường?
2. Docker Compose xử lý những file `-f` theo thứ tự nào?
3. Tại sao `docker compose config` là bước quan trọng trước khi chạy `up`?
4. Khi base đặt `LOG_FORMAT: json` nhưng dev chỉ ghi đè `LOG_LEVEL`, biến `LOG_FORMAT` có còn không?
5. Vì sao thêm `ports: ["127.0.0.1:18092:8080"]` có thể **không** xóa cổng `18091` từ base?
6. Compose merge mapping và sequence khác nhau như thế nào?
7. `command` và `healthcheck.test` có luôn nối danh sách khi override không?
8. Khi muốn xóa toàn bộ `ports` kế thừa, vì sao `ports: []` có thể chưa đủ?
9. `!reset` và `!override` giải quyết hai nhu cầu khác nhau thế nào?
10. Tại sao phải kiểm tra phiên bản Compose trước khi dùng custom YAML tags?
11. Với `-f compose.yaml -f env/compose.dev.yaml`, `./site` trong override thường được giải quyết theo thư mục nào?
12. Vì sao Compose resolve bind path thành absolute path không bảo đảm remote daemon đọc được thư mục laptop?
13. Nội suy `${APP_TAG}` diễn ra trước hay sau khi các Compose files được merge?
14. `environment: {APP_TAG: stable}` của service có tự cung cấp `APP_TAG` cho `image: example/api:${APP_TAG}` không?
15. Khác biệt giữa `.env`, `--env-file`, `env_file` và `environment`?
16. `profiles` phù hợp với bật service tùy chọn hay thay toàn bộ cấu hình môi trường?
17. Trong lab, vì sao file dev chỉ cần khai báo `environment`, `ports` và `volumes` cho `web`?
18. Vì sao trong lab prod không hiển thị nội dung `dev-site/index.html` sau khi đã dừng project dev?
19. Nếu chạy cả dev override lẫn prod override, điều gì có thể tồn tại ngoài ý muốn?
20. Tại sao thêm một `image` trong prod override không tự xóa `build` từ base?
21. Vì sao tách `build` sang dev override giúp xác minh artifact production?
22. Có thể coi `docker compose config` thành công là runtime health test đạt không?
23. Vì sao một project name khác không tự ngăn xung đột host published ports?
24. Khi nào dùng `x-*` và YAML anchors? Chúng có chia sẻ alias xuyên file không?
25. `include` có hoàn toàn giống `-f` merge không?
26. Nếu CI log toàn bộ `docker compose config`, những rủi ro nào xuất hiện?
27. Production nên chặn những loại bind mounts, network modes hoặc published ports nào?
28. Nếu service vẫn dùng image cũ sau khi thay override, cần kiểm tra `restart`, `up`, pull và recreate thế nào?
29. Những bằng chứng nào cần giữ để rollback một deployment Compose có nhiều file cấu hình?
30. Vì sao cấu hình nền “an toàn mặc định” thường dễ duy trì hơn cấu hình nền rộng rồi cố reset trong production?

**Ghi nhớ:** Tách cấu hình Compose thành **base + override theo môi trường** chỉ có giá trị khi hiểu **merge rules**. File sau **ghi đè một số giá trị**, **hợp nhất các mappings** và **có thể nối thêm các sequences**; do đó một cổng hoặc bind mount không tự biến mất chỉ vì override không nhắc lại. Hãy chọn **đúng thứ tự `-f`**, xác minh **đường dẫn theo file cơ sở**, phân biệt **Compose interpolation với runtime environment**, và sử dụng `!reset`/`!override` chỉ trên phiên bản hỗ trợ. Giữ **base ít đặc quyền**, tách **build/dev mounts** khỏi production, kiểm tra model cuối bằng **`docker compose config`** và xác minh thực tế bằng **runtime inspect + smoke tests** trước khi phát hành.
