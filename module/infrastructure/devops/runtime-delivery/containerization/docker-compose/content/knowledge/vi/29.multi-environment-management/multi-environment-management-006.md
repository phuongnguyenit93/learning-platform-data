# Kiểm tra cấu hình hiệu lực trước khi chạy trên host đích

## 1. Một file Compose đúng chưa bảo đảm host đích sẽ chạy đúng

Giả sử nhóm phát triển đang chuẩn bị triển khai một API cùng PostgreSQL bằng Docker Compose. Trên laptop, lệnh `docker compose up -d` hoạt động. Trước khi chạy trên máy chủ staging, nhóm đổi một file `.env` và chọn thêm `compose.staging.yaml`. Mọi file YAML đều trông hợp lệ, nhưng kết quả thực tế có thể khác mong đợi:

- API publish cổng `0.0.0.0:8000` vì một override cũ vẫn có `ports`.
- Service nhận `APP_ENV=development` do biến shell ghi đè giá trị trong `--env-file`.
- Bind mount `./config/app.txt` trỏ đến một file **không tồn tại trên Docker daemon host**.
- Lệnh dùng nhầm `-p`, nên PostgreSQL gắn **named volume của project khác** hoặc khởi tạo một cluster mới.
- Secret file đã được nội suy thành một đường dẫn hợp lệ, nhưng file không tồn tại hoặc không đọc được.
- `image: myapp:release` ở host đích trỏ đến một phiên bản khác với image đã kiểm thử.
- Service không nằm trong profile được kích hoạt, hoặc một job migration nằm trong profile lại bị chạy ngoài ý định.
- Container đã có từ phiên triển khai trước; `restart` không áp dụng environment, mount hoặc image mới.

**Kiểm tra cấu hình hiệu lực** nghĩa là xác minh **mô hình Compose cuối cùng** được tạo bởi đúng tập file, nguồn biến, project name và profile, rồi đối chiếu những giả định đó với **Docker host đích** trước khi đưa hệ thống vào chạy.

Bài **“Kiểm tra cấu hình hiệu lực trước khi chạy trên host đích”** thuộc chương **Quản lý nhiều môi trường**, module **DEVOPS_DOCKER_COMPOSE**. Trong module này, Docker Compose được dùng để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck, dựng stack phát triển/kiểm thử tích hợp có thể tái tạo và xử lý dependencies, secrets, dữ liệu bền vững và sự cố lúc chạy. Vì vậy, preflight phải kiểm tra **tính đúng đắn vận hành** chứ không chỉ cú pháp YAML.

**Sau bài học, bạn có thể:**

1. Phân biệt Compose source files, mô hình sau merge/interpolation, cấu hình container đang chạy và năng lực host đích.
2. Dùng `docker compose config --quiet`, `config` và `config --format json` để xác nhận các giá trị cuối.
3. Cố định `-f`, `--env-file`, `-p`, profiles, working directory và Docker context cho từng môi trường.
4. Kiểm tra source/target của bind mount, secret file, published ports, network, named volume và image/build platform.
5. Biết những lỗi `config` phát hiện được và những điều chỉ có thể kiểm chứng trên host đích.
6. Chạy lab Python HTTP + PostgreSQL với cấu hình nền và staging/production overlays; **chỉ khởi chạy staging giả lập** sau preflight.
7. Thiết kế gate tự động trong CI/CD: mô hình phải hợp lệ, chính sách an toàn đạt, các đường dẫn/secret có thật, image đúng phiên bản, có phương án rollback và xác nhận host.
8. Tránh các thao tác nguy hiểm như đổi volume source, chạy nhầm project hoặc `down --volumes` khi chỉ cần chẩn đoán cấu hình.

> **Ranh giới an toàn:** Bài không trực tiếp triển khai lên host production. Mọi lệnh `up`, `exec` hoặc `down` trong lab chỉ dùng với project thử nghiệm đã xác nhận quyền sở hữu. Một lần `config --quiet` đạt **không phải** sự cho phép triển khai hay bảo đảm dữ liệu không bị ảnh hưởng.

## 2. Ba loại “cấu hình đúng” cần tách biệt

### 2.1. Source YAML hợp lệ

Ví dụ:

```yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_ENV: "${APP_ENV:-development}"
```

YAML được parse và Compose chấp nhận model là **điều kiện cần**. Nhưng biểu thức `${APP_ENV:-development}` có thể tạo giá trị khác nhau giữa máy dev, CI và host staging.

### 2.2. Mô hình Compose hiệu lực theo một ngữ cảnh

Khi chạy:

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config
```

Compose đọc **đúng các file đã chọn**, nội suy biến theo môi trường và quy tắc ưu tiên, merge cấu hình, resolve path và xuất mô hình cuối. Đây là mô hình cần kiểm tra cho mỗi môi trường.

Không lấy output từ:

```bash
docker compose -f compose.yaml config
```

rồi coi nó đại diện cho lệnh triển khai **base + staging**. Hai lệnh có thể khác môi trường, override, project name, profiles và path.

### 2.3. Container và host đích thực tế

Một model đúng vẫn có thể fail vì:

- Docker Engine trên host đích không chạy, thiếu dung lượng hoặc không hỗ trợ platform/image dự kiến.
- Host port đang bị chiếm.
- Registry không truy cập được hoặc credentials/pull policy không phù hợp.
- Source bind mount được resolve trên máy chạy CLI nhưng không có tại Docker daemon host.
- Volume đã chứa dữ liệu khác dự kiến.
- Secret đã cấp cho Compose nhưng tiến trình trong container không đọc được hoặc ứng dụng không sử dụng đúng.
- PostgreSQL chưa sẵn sàng, healthcheck sai, migration chưa hoàn tất.

Do đó cần hai cửa kiểm tra riêng:

```text
Preflight A: Compose model đúng?
    |  -- config --quiet / config JSON / policy assertions
    v
Preflight B: Host và dữ liệu đích sẵn sàng?
    |  -- Docker context, path, volume, port, image, secrets, backup
    v
Thực thi có kiểm soát
    |  -- pull/build, up, health, tests, logs, rollback decision
    v
Xác minh runtime khớp model kỳ vọng
```

**Điểm mấu chốt:** `docker compose config` không cần start container; `docker inspect` chỉ mô tả container **đã được tạo**. Cả hai bổ sung cho nhau, không thay thế nhau.

## 3. Khóa chặt ngữ cảnh: lệnh nào tạo ra mô hình nào?

### 3.1. Sáu đầu vào cần ghi nhận

| Đầu vào | Ví dụ | Nếu khác môi trường có thể xảy ra |
| --- | --- | --- |
| Working directory | `/srv/apps/orders` | `--env-file` hoặc đường dẫn file CLI không tìm thấy |
| Tập file và thứ tự `-f` | `compose.yaml` rồi `overlays/compose.staging.yaml` | Port, mount, environment hoặc command bị merge khác |
| Nguồn biến | `--env-file env/staging.env` và shell env | Thay image tag, secret path, port hoặc feature flags |
| Project name | `-p orders-staging` | Container/network/named volume đổi danh tính |
| Profiles | `--profile migration` hoặc không có | Service/job được khởi động khác |
| Docker context/daemon | `docker --context staging-vm ...` | Container, volume, port và host bind path nằm ở host khác |

Không nhất thiết có một profile hay một override cho mỗi tình huống; điều quan trọng là **đưa mọi lựa chọn làm thay đổi kết quả vào một lệnh có thể tái tạo**, thay vì ngầm phụ thuộc laptop đang mở.

### 3.2. Lệnh `-f` phải nhất quán từ config tới up

Chọn một mô hình cho staging:

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet
```

Nếu sau đó chạy:

```bash
docker compose -p orders-staging up -d
```

thì thao tác sau có thể dùng **tập file mặc định khác**, không phải mô hình vừa validate. Khi thực thi thật, truyền **cùng `-p`, `--env-file`, `-f`, thứ tự file và profiles** hoặc tạo wrapper đã được kiểm toán để tránh lệch tham số.

### 3.3. `--project-directory` và thứ tự file nền

Với nhiều `-f`, đường dẫn tương đối trong Compose files theo quy tắc được resolve dựa trên **base file** (thường là file đầu tiên) và project directory. `--project-directory` có thể làm thay đổi ngữ cảnh resolve. Không đảo thứ tự file chỉ vì muốn một override “thắng” mà bỏ qua hệ quả với path.

Ví dụ:

```text
repo/
  compose.yaml
  config/staging.txt
  overlays/compose.staging.yaml
```

Trong `overlays/compose.staging.yaml`, `./config/staging.txt` không mặc nhiên chỉ đến `overlays/config/staging.txt`. Hãy đọc đường source đã resolve bằng `docker compose ... config`, không suy từ vị trí file override trên editor.

### 3.4. Profiles không đồng nghĩa mỗi service đã được chạy

Một service có:

```yaml
services:
  migrate:
    profiles: ["migration"]
    image: example/migration-tool:1.0
```

có thể nằm trong **định nghĩa Compose** nhưng không được tạo ở lệnh `up` mặc định nếu profile không được kích hoạt. Ngược lại, khi truyền `--profile migration` hoặc target service trực tiếp, nó có thể được chạy.

**Cần kiểm tra cả định nghĩa và tập service sẽ start.** `docker compose config --services` (theo phiên bản đang dùng) hữu ích để liệt kê service trong model; nhưng không nên coi danh sách đó một mình là bằng chứng chính xác về những tiến trình đã chạy. Đối chiếu profiles, targets và lệnh `up` thực tế.

## 4. Đọc mô hình hiệu lực với `docker compose config`

### 4.1. Kiểm tra nhanh mà không in toàn bộ config

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet
```

Nếu model không hợp lệ, lệnh trả mã lỗi. Nó có thể phát hiện:

- Lỗi cú pháp YAML hoặc Compose schema.
- Biến bắt buộc thiếu/rỗng qua `${VAR:?message}`.
- Một số lỗi env file/config source ở giai đoạn resolve.
- Cấu trúc field sai kiểu, resource tham chiếu không hợp lệ.

Nó **không** chứng minh một host port đang rảnh, mount có tồn tại ở remote daemon, image có thể pull hoặc database đã migrate.

### 4.2. Xem YAML đã merge và nội suy

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config
```

Đọc các trường quan trọng:

- `services.*.image` và `build`: tên image/tag, build context/Dockerfile.
- `environment`, `env_file`: các biến runtime đã resolve.
- `ports`: host IP, published port, container target và protocol.
- `volumes`: **type, source, target, read-only** và tên volume.
- `secrets/configs`: file/target, service có được cấp hay không.
- `networks`, `depends_on`, `healthcheck`, `profiles`.
- `restart`, `user`, `read_only`, `privileged`, `cap_add`, `network_mode` và các quyền vận hành nhạy cảm nếu có.

Output có thể hiển thị thứ tự key khác source hoặc path tuyệt đối. Đây không phải lỗi; hãy so **nghĩa của giá trị**.

### 4.3. JSON tiện cho kiểm tra policy tự động

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --format json
```

Trên runner đã có `jq`, có thể kiểm tra bằng điều kiện kiểu:

```bash
docker compose -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --format json |
  jq -e '.services.api != null and .services.db != null'
```

**Không xuất nguyên JSON vào artifact/log công khai.** `config` có thể chứa environment values, đường dẫn secret hoặc thông tin hạ tầng không nên chia sẻ. CI nên dùng `--quiet` hoặc chỉ đưa kết quả policy đạt/không đạt ra stdout.

### 4.4. Những tùy chọn hỗ trợ khác

Tùy phiên bản Docker Compose V2, `docker compose config --help` có thể cho phép:

| Tùy chọn | Giá trị chẩn đoán |
| --- | --- |
| `--services` | Liệt kê tên các service theo model |
| `--images` | Liệt kê image tham chiếu trong model; **không** chứng minh image đã pull |
| `--profiles` | Quan sát tên profile |
| `--format json` | Đầu vào cho kiểm tra có cấu trúc |
| `--environment` | Kiểm tra nguồn biến phục vụ nội suy khi có hỗ trợ |
| `--no-interpolate` | Quan sát biểu thức chưa được nội suy khi cần debug |
| `--no-path-resolution` | Quan sát đường dẫn trước khi resolve khi cần debug |

Không dùng output `--no-interpolate`/`--no-path-resolution` làm mô hình cuối để triển khai. Đối với một quyết định chạy thật, quay về `config` mặc định với đúng input đã chọn.

## 5. Nội suy biến: đúng file nhưng sai giá trị là lỗi rất phổ biến

### 5.1. Phân biệt nguồn biến dùng nội suy và môi trường container

Ba cơ chế dễ nhầm:

```yaml
services:
  api:
    image: "myorg/api:${RELEASE_TAG:?RELEASE_TAG required}"
    env_file:
      - ./runtime/api.env
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV required}"
```

- `--env-file env/staging.env` là một nguồn biến **cho Compose CLI nội suy YAML**.
- `env_file: ./runtime/api.env` là một nguồn environment **cho service container**.
- `environment` khai báo trực tiếp environment trong service; cùng key thường ưu tiên hơn giá trị từ `env_file`.

Chỉ đặt `RELEASE_TAG` trong `env_file` của service **không phải cách đáng tin cậy để Compose nội suy `image:${RELEASE_TAG}`**. Chỉ đặt APP_ENV ở shell cũng không tự đưa biến vào container nếu service không khai báo dùng nó.

### 5.2. Unset khác empty

| Cú pháp trong YAML | Biến không được đặt | Biến đặt bằng chuỗi rỗng |
| --- | --- | --- |
| `${X}` | Rỗng, có thể cảnh báo | Rỗng |
| `${X:-fallback}` | `fallback` | `fallback` |
| `${X-fallback}` | `fallback` | Rỗng |
| `${X:?required}` | Fail preflight | Fail preflight |
| `${X?required}` | Fail preflight | Rỗng |
| `$$X` trong Compose command | Giữ `$X` cho bước shell container | Không nội suy bởi Compose |

Những biến nhạy cảm hoặc quyết định đích triển khai như `APP_ENV`, `RELEASE_TAG`, `DB_PASSWORD_FILE` và `CONFIG_FILE` thường nên dùng `:?` nếu **không được phép rỗng**.

### 5.3. Shell có thể ghi đè env file

Giả sử:

```dotenv
# env/staging.env
APP_ENV=staging
RELEASE_TAG=staging-001
```

Nhưng CI runner hoặc shell cá nhân đang export `APP_ENV=development`. Tùy quy tắc ưu tiên nguồn nội suy của Compose, biến shell có thể thắng giá trị file. Do đó `--env-file` **không tự cô lập bạn khỏi shell environment**.

Preflight nên kiểm soát những biến đầu vào hoặc chạy trong môi trường runner được quản lý, thay vì đoán rằng “file staging chắc chắn được dùng”.

Trong bash/zsh, kiểm tra **chỉ trạng thái** của biến nhạy cảm:

```bash
if [ "${APP_ENV+x}" = x ]; then
  printf '%s\n' "APP_ENV is set"
else
  printf '%s\n' "APP_ENV is unset"
fi
```

Với biến **không nhạy cảm** có thể đọc giá trị từ `config`. Không in toàn bộ `env` hoặc `docker inspect .Config.Env` vào CI log khi có secrets.

### 5.4. Escape `$$` khi shell trong container phải đọc biến

```yaml
services:
  worker:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        message="inside-container"
        printf '%s\n' "$$message"
```

`$$message` trong Compose YAML sẽ giữ `$message` cho shell trong container. Nếu dùng `$message`, Compose có thể cố nội suy từ host, khiến command bị thay đổi trước khi container chạy.

Ngược lại, trong file shell `deploy.sh` chạy **bên ngoài YAML**, sử dụng `$message` bình thường; không copy double-dollar từ Compose command vào shell script.

## 6. Merge nhiều file: output cuối không phải bản chép file override

Giả sử base có:

```yaml
services:
  api:
    environment:
      APP_ENV: base
      LOG_LEVEL: info
    ports:
      - "127.0.0.1:18080:8000"
```

Và overlay có:

```yaml
services:
  api:
    environment:
      APP_ENV: staging
      FEATURE_FLAG: "0"
    ports:
      - "127.0.0.1:28080:8000"
```

Sau merge:

- `APP_ENV` có thể thành `staging`; `LOG_LEVEL=info` từ base vẫn có mặt; `FEATURE_FLAG=0` được thêm.
- Hai port mappings có **published port khác nhau**, nên không được giả định mapping cũ đã bị xóa. Compose có quy tắc uniqueness cho `ports`.
- Mounts `volumes` có uniqueness theo target; overlay có thể thay source mount cùng target.
- `command`/`entrypoint` và một số field khác có quy tắc đặc biệt, không đơn giản là ghép văn bản.

**Cách thiết kế an toàn:** Không khai báo host ports hoặc bind mounts cá nhân trong base nếu chỉ cần ở một môi trường. Đưa chúng vào đúng overlay; với các trường cần reset, dùng cơ chế Compose phù hợp và **bắt buộc đọc model cuối**.

### 6.1. Nội suy từng file trước khi merge

Nếu base dùng:

```yaml
environment:
  APP_ENV: "${APP_ENV:-base-default}"
```

và overlay dùng:

```yaml
environment:
  APP_ENV: "${APP_ENV:-staging-default}"
```

thì khi `APP_ENV` unset, giá trị cuối dự kiến từ overlay có thể là `staging-default`; còn khi shell export `APP_ENV=production`, cả hai file được nội suy theo biến đó. Đừng coi giá trị cuối chỉ phụ thuộc thứ tự merge mà không kiểm tra **nguồn biến trước merge**.

### 6.2. Một cấu hình production phải có “chính sách khác biệt”

Ví dụ khác biệt được phép:

| Field | Staging | Production |
| --- | --- | --- |
| `APP_ENV` | `staging` | `production` |
| `RELEASE_TAG` | Tag của release ứng viên | Digest/tag đã được phê duyệt |
| `ports` | Loopback port staging | Loopback port/proxy production |
| `secrets` | Secret staging | Secret production |
| `db_data` | Named volume project staging | Persistent DB volume project production |
| `restart` | Có thể `"no"` cho lab | Chọn theo chính sách vận hành |
| `healthcheck` | Đo đúng readiness | Đo đúng readiness và có alert |
| `debug` | Có thể thêm thông tin test đã lọc | Không vô tình bật debug nhạy cảm |

Hãy **liệt kê những khác biệt chủ đích**. Nếu `config` có một khác biệt ngoài danh sách như `privileged: true`, host bind root, port công khai, hoặc dùng chung data volume, đừng deploy cho đến khi lý do được xác minh.

## 7. Đường dẫn: host của CLI không nhất thiết là host của Engine

### 7.1. Bốn nhóm path cần phân biệt

| Path | Ví dụ | Nằm ở đâu / resolve như thế nào? |
| --- | --- | --- |
| File Compose | `-f overlays/compose.staging.yaml` | CLI tìm theo ngữ cảnh working directory |
| CLI env file | `--env-file env/staging.env` | Thường tương đối với working directory gọi CLI |
| Source trong Compose | `source: ./config/staging.txt` | Resolve theo base/project directory khi ghép `-f` |
| Target trong container | `/run/app/message.txt` | Đường dẫn **bên trong container** |
| Bind mount tại runtime | Source host đã resolve | Docker Engine phải truy cập được trên **daemon host** |
| Named volume | `db_data:/var/lib/postgresql/data` | Docker Engine quản lý, thường namespace theo Compose project |

Nếu dùng Docker context trỏ tới VM từ laptop, `config` có thể tạo đường source tuyệt đối trên laptop, trong khi daemon trên VM không có đường dẫn tương ứng. Remote bind mounts cần được thiết kế có chủ đích: file tồn tại ở **nơi Engine yêu cầu**, đường path có nghĩa và được cấp quyền đúng.

### 7.2. Không nhầm bind mount với named volume

```yaml
volumes:
  - ./data:/var/lib/app  # bind directory host
```

khác với:

```yaml
volumes:
  - data:/var/lib/app    # named volume
```

Khi thiếu `./`, dữ liệu có thể đi vào named volume khác thay vì thư mục host mong đợi. Khi đổi `-p`, tên named volume mặc định cũng thay đổi. **Không kết luận “Docker đã xóa dữ liệu” chỉ vì container mới không thấy file**; kiểm tra mount source/volume hiện hữu trước.

### 7.3. Tránh tự tạo nhầm host directory

Đối với file cấu hình bắt buộc đã được provision:

```yaml
volumes:
  - type: bind
    source: ./config/staging.txt
    target: /run/app/message.txt
    read_only: true
    bind:
      create_host_path: false
```

`create_host_path: false` giúp tránh tự tạo một directory khi host source không tồn tại. Vẫn phải kiểm tra source là **file**, target đúng loại, parent directory trong image có tồn tại và user container có quyền đọc.

Không tạo file rỗng hoặc `mkdir` bừa chỉ để `up` qua lỗi path, nhất là với database path, TLS certificate hoặc secret.

### 7.4. Secret file và bind source có đường đời khác nhau

`secrets.*.file` trỏ tới file mà Compose sử dụng để cấp secret cho service theo môi trường. Nó **không đồng nhất** với một host bind mount tùy ý. Khi dùng Docker context remote, kiểm tra cách phiên bản Compose/runtime hỗ trợ file-backed secret và đường truyền/quyền đọc; đừng mặc định mọi file local tự xuất hiện trên remote daemon.

Đối với production, phù hợp hơn là secret manager/runner provision có kiểm soát, không hard-code secret vào YAML hoặc gửi qua log.

## 8. Kiểm tra host đích: những điều `config` không thể xác nhận

### 8.1. Chọn đúng Docker context

`docker context show` cho biết context mặc định của phiên CLI. Khi cần dùng remote context, nên chỉ định tường minh ở bước truy vấn host:

```bash
docker --context staging-vm info
docker --context staging-vm ps
```

`staging-vm` chỉ là tên context minh họa; không giả định đã tồn tại. **Không gọi `docker context use` tùy tiện trên shell chia sẻ** vì nó đổi context mặc định cho các lệnh sau.

Khi đã được phép deploy, các lệnh quản lý nên dùng **cùng context**:

```bash
docker --context staging-vm compose \
  -p orders-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  up -d
```

Chỉ dùng lệnh cuối khi đã xác nhận đúng quyền/host và hoàn tất preflight. Trong bài lab ở phần sau, sẽ chạy trên Docker context local, không dùng host production.

### 8.2. Checklist host trước khi tạo container

| Hạng mục | Câu hỏi cần trả lời |
| --- | --- |
| Docker daemon | Context có trỏ đúng VM/host/cluster được phép không? Engine hoạt động không? |
| OS/architecture | Host chạy Linux containers? Image có bản phù hợp CPU architecture không? |
| CPU/RAM/disk | Có đủ resources cho image, volume, database init, logs và backup không? |
| Registry/network | Host có pull được exact image/digest, credentials và TLS đúng không? |
| Published ports | Host IP và cổng cần bind có đang bị process/container khác chiếm không? |
| Bind mounts | Source tồn tại trên đúng daemon host, đúng loại và permission? |
| Named volumes | Volume nào đã tồn tại? Có data cũ? Tên thật có đổi theo project không? |
| Secrets | File/secret được cấp đúng môi trường, service đúng quyền đọc? |
| Network | App/DB dùng đúng service DNS, các external networks có tồn tại và được cho phép? |
| Runtime policy | `privileged`, `user`, `read_only`, `cap_add`, `restart` có đúng chính sách? |
| Database | Backup, migration, data compatibility, readiness và rollback đã được xét chưa? |

**Đừng suy rằng `docker compose config` đã kiểm tra mọi ô trong bảng.** Nhiều ô chỉ có thể kiểm tra qua quyền truy cập host/registry và quy trình vận hành.

### 8.3. Image tag, digest và build

`config --images` liệt kê tên image trong model, **không xác minh** tag đang trỏ đến digest nào ở registry hoặc image đã có trên host. Với môi trường production:

- Ưu tiên tham chiếu image bất biến bằng **digest đã được build/test/phê duyệt** theo chính sách.
- Kiểm tra đúng architecture/platform, registry, provenance/signing nếu tổ chức áp dụng.
- Ghi nhận digest/image ID trước và sau rollout.
- Đừng dùng `latest` hoặc một tag mutable làm bằng chứng tính tái tạo.

Trong lab sẽ dùng `build: ./app` và tag theo `RELEASE_TAG` để tự chạy được trên máy học. Đây là **ngoại lệ phục vụ học tập**. Trong deployment thật, thông thường build/test/push image ở CI rồi pull exact artifact trên host đích; không build một image mới không kiểm soát trên production server.

### 8.4. Mô phỏng kế hoạch chạy không phải kiểm chứng tuyệt đối

Một số bản Compose V2 có `--dry-run` cho một số thao tác, ví dụ:

```bash
docker compose --dry-run up -d
```

Cần kiểm tra `docker compose --help`/version để biết hỗ trợ và giới hạn. Dry-run hữu ích để **xem kế hoạch**, nhưng không thể bảo đảm mọi port/secret/image/volume vẫn hợp lệ tại lúc thực thi, không thay smoke tests hoặc phê duyệt thay đổi dữ liệu.

Nếu dry-run và lệnh triển khai dùng **khác tập file/env/context/project**, kết quả mô phỏng cũng không có giá trị làm bằng chứng cho rollout thực.

## 9. Lab: hai môi trường, một cấu hình nền, một host thử nghiệm

Lab tạo một API HTTP Python và một PostgreSQL. Hai môi trường có **base Compose chung** nhưng khác nguồn env, secret, file cấu hình host, host port và project name:

| Thành phần | Staging thử nghiệm | Production mô phỏng |
| --- | --- | --- |
| File override | `overlays/compose.staging.yaml` | `overlays/compose.production.yaml` |
| CLI env file | `env/staging.env` | `env/production.env` |
| Project name | `preflight-staging` | `preflight-production` |
| `APP_ENV` | `staging` | `production` |
| `RELEASE_TAG` | `stg-001` | `prd-001` |
| Host HTTP port | `127.0.0.1:18088` | `127.0.0.1:18089` |
| Config bind source | `./config/staging-message.txt` | `./config/production-message.txt` |
| DB secret file | `./secrets/staging-db-password.txt` | `./secrets/production-db-password.txt` |
| DB volume | `preflight-staging_db_data` (thường) | `preflight-production_db_data` (thường) |
| Runtime | **Cho phép chạy chỉ khi preflight đạt** | **Chỉ kiểm tra model, không `up`** |

**Quan trọng:** “Production” ở đây là **tên của cấu hình mô phỏng** trong thư mục học tập. Các password và image tags trong lab không phải thông tin production thật. Bạn **không được** dùng lệnh lab để deploy trên server production.

### 9.1. Yêu cầu

- Docker Engine/Compose V2 hoạt động; khi chạy lab sử dụng **local Docker context có chủ đích**.
- Có thể tải `python:3.12-alpine` và `postgres:16-alpine`.
- Port `18088` trên `127.0.0.1` của Docker host thử nghiệm chưa bị chiếm.
- Có quyền tạo file, thư mục, image test, network và named volume mới trên Engine thử nghiệm.
- Chọn project name `preflight-staging` chỉ khi nó chưa thuộc stack/dữ liệu hiện có; nếu đã có, đổi tên lab riêng và dùng nhất quán.
- Không dùng external volume/database, không truy cập production, không dùng credential thật.

### 9.2. Cây thư mục

```text
target-preflight-lab/
├── compose.yaml
├── .gitignore
├── app/
│   ├── Dockerfile
│   └── server.py
├── config/
│   ├── staging-message.txt
│   └── production-message.txt
├── env/
│   ├── staging.env
│   └── production.env
├── secrets/
│   ├── staging-db-password.txt
│   └── production-db-password.txt
└── overlays/
    ├── compose.staging.yaml
    └── compose.production.yaml
```

Từ một thư mục lab mới, trong bash/zsh:

```bash
mkdir -p app config env secrets overlays
```

Trên PowerShell, tạo thư mục bằng File Explorer hoặc `New-Item -ItemType Directory`. Phần lớn lệnh Compose có thể chạy trên các hệ điều hành khi viết một dòng; ví dụ dùng `\` nối dòng là cú pháp shell kiểu bash/zsh, **không** dùng nguyên trên PowerShell.

### 9.3. File `.gitignore`

```gitignore
secrets/
*.dump
artifacts/
```

`.gitignore` giảm khả năng commit nhầm nhưng **không mã hóa**, không xóa dữ liệu đã từng commit và không chống người có quyền đọc filesystem. Trong CI/prod thật cần secret store, ACL, log redaction và rotation.

### 9.4. Hai file cấu hình cho host bind mount

File `config/staging-message.txt`:

```text
STAGING-ONLY-CONFIG
```

File `config/production-message.txt`:

```text
PRODUCTION-MODEL-ONLY
```

Chúng là file text giả. Chúng ta sẽ kiểm tra **đường source khác nhau trong model**; API staging đọc file `STAGING-ONLY-CONFIG` sau khi start. Không có container production nào được chạy.

### 9.5. Hai CLI env files

File `env/staging.env`:

```dotenv
APP_ENV=staging
RELEASE_TAG=stg-001
HOST_PORT=18088
CONFIG_FILE=./config/staging-message.txt
DB_PASSWORD_FILE=./secrets/staging-db-password.txt
```

File `env/production.env`:

```dotenv
APP_ENV=production
RELEASE_TAG=prd-001
HOST_PORT=18089
CONFIG_FILE=./config/production-message.txt
DB_PASSWORD_FILE=./secrets/production-db-password.txt
```

**Cả hai chỉ chứa giá trị không nhạy cảm và đường dẫn secret**, không chứa mật khẩu DB. `--env-file` dùng các giá trị này để nội suy các trường YAML. Nếu biến cùng tên đã được export trong shell, chúng có thể bị ghi đè theo quy tắc ưu tiên; trước khi bắt đầu test cần dùng terminal sạch hoặc kiểm soát environment.

### 9.6. Secret files giả cho lab

Chỉ trong thư mục học tập, tạo hai file bằng mật khẩu test **không dùng ở nơi khác**:

```bash
printf '%s\n' 'lab-staging-only-pass' > secrets/staging-db-password.txt
printf '%s\n' 'lab-production-model-only-pass' > secrets/production-db-password.txt
chmod 600 secrets/staging-db-password.txt secrets/production-db-password.txt
```

Trên Windows dùng editor tạo file UTF-8 với một dòng password và quyền ACL thích hợp. Không copy các chuỗi giả trên thành mật khẩu production. Khi dùng CI thật, runner/secret manager phải provision file theo chính sách bảo mật, không gửi nội dung qua chat, commit hoặc stdout.

**Vì sao có file secret giả của production trong lab?** Để bạn có thể kiểm tra cấu hình và đường dẫn của hai môi trường mà không dùng secret thật. Một project đích thực cần dùng nguồn secret riêng được phê duyệt và cấp tại thời điểm triển khai.

## 10. API mẫu: HTTP response cho biết đã chạy đúng cấu hình hay chưa

### 10.1. File `app/server.py`

```python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


MESSAGE_FILE = Path("/run/app/message.txt")


class Handler(BaseHTTPRequestHandler):
    def respond(self, code: int, text: str) -> None:
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/ready":
            host = os.environ.get("DB_HOST", "db")
            port = int(os.environ.get("DB_PORT", "5432"))
            try:
                with socket.create_connection((host, port), timeout=2):
                    pass
            except OSError:
                self.respond(503, "db-tcp-unavailable\n")
                return
            self.respond(200, "ready\n")
            return

        if self.path != "/":
            self.respond(404, "not-found\n")
            return

        try:
            message = MESSAGE_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            self.respond(500, "config-file-unavailable\n")
            return

        body = (
            f"app_env={os.environ.get('APP_ENV', 'unset')}\n"
            f"deploy_tier={os.environ.get('DEPLOY_TIER', 'unset')}\n"
            f"release={os.environ.get('RELEASE_TAG', 'unset')}\n"
            f"config={message}\n"
        )
        self.respond(200, body)


print("API started on container port 8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Giới hạn cố ý:** Endpoint `/ready` chỉ thử mở **TCP connection tới PostgreSQL**, không xác thực user, truy vấn bảng, kiểm tra migrations hoặc transaction. Lab còn có SQL test riêng trên DB container. Production phải định nghĩa readiness sâu hơn tùy ứng dụng.

Response `/` hiển thị **các biến không nhạy cảm** và file config để người học xác minh môi trường. Không triển khai endpoint debug in env/secret như thế này trong ứng dụng production thật.

### 10.2. File `app/Dockerfile`

```dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /opt/app
RUN mkdir -p /run/app
COPY server.py /opt/app/server.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/opt/app/server.py"]
```

Tại sao:

- API được build từ code tại `./app`; không cần bind source cá nhân khi chạy.
- `/run/app` tồn tại sẵn trong image để file config bind mount vào `/run/app/message.txt`.
- Non-root UID 10001 có thể đọc file config host nếu permission cho phép.
- Python không cần ghi `__pycache__` vào read-only rootfs do `PYTHONDONTWRITEBYTECODE=1`.
- Image chỉ là **artifact lab**, không phải release image đã pin digest/provenance như production yêu cầu.

## 11. `compose.yaml`: base nhiều service nhưng chưa publish cổng host

Tạo file `compose.yaml` tại root lab:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: "no"

  api:
    build:
      context: ./app
    image: "preflight-demo-api:${RELEASE_TAG:?RELEASE_TAG is required}"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV is required}"
      RELEASE_TAG: "${RELEASE_TAG:?RELEASE_TAG is required}"
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - type: bind
        source: "${CONFIG_FILE:?CONFIG_FILE is required}"
        target: /run/app/message.txt
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/ready", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 3s
    restart: "no"

volumes:
  db_data:

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE is required}"
```

### 11.1. Ý nghĩa với preflight

| Field | Lý do phải kiểm tra |
| --- | --- |
| `db.image` | PostgreSQL major ảnh hưởng data directory và nâng cấp dữ liệu |
| `db.volumes` | Named volume chứa cluster cần đúng project/source; không tự reset khi recreate |
| `db.secrets` | Password file dùng lúc init; file đã có cluster không tự đổi password khi thay secret |
| `api.image` | Tag phản ánh `RELEASE_TAG` đã được nội suy; lab build locally |
| `api.environment` | `APP_ENV`/`RELEASE_TAG` phải đúng môi trường được chọn |
| `api.depends_on` | PostgreSQL phải đạt healthcheck trước khi API được tạo theo điều kiện |
| `api.read_only` và `user` | Hạn chế rootfs write, chạy non-root; mount config vẫn đọc được |
| `api.volumes` | Bind source khác nhau theo môi trường, target cố định và RO |
| `api.healthcheck` | HTTP readiness đo API + TCP tới DB, không chỉ process running |
| `secrets.db_password.file` | Source secret được nội suy nhưng cần xác minh file và quyền thật |

Đáng chú ý: **base không chứa `ports`**. Vì thế mỗi overlay chỉ cần thêm **một** host mapping mà không phải xóa một mapping dev cũ. PostgreSQL cũng không publish host port 5432; API sử dụng DNS service `db` và container port 5432 trên Compose network.

### 11.2. Vì sao database không dùng tmpfs?

`/var/lib/postgresql/data` là storage bền vững: PostgreSQL ghi database files/WAL vào đó. Nó được gắn named volume `db_data`. Tmpfs chỉ có ở `/tmp` của API để phục vụ scratch nếu cần, không chứa dữ liệu DB.

**Không dùng `down --volumes` để sửa lỗi config**, vì nó có thể xóa cluster đã tạo. Khi chạy staging giả lập, ta sẽ giữ volume qua `down` mặc định.

## 12. Hai overlays: staging và production mô phỏng

### 12.1. File `overlays/compose.staging.yaml`

```yaml
services:
  api:
    environment:
      DEPLOY_TIER: staging
    ports:
      - "127.0.0.1:${HOST_PORT:?HOST_PORT is required}:8000"
```

Host port chỉ được bind trên loopback. Với `env/staging.env`, đây là `127.0.0.1:18088:8000`. Trong một container khác cùng Compose project, dùng `api:8000`; không dùng `localhost:18088` để kết nối giữa các container.

### 12.2. File `overlays/compose.production.yaml`

```yaml
services:
  api:
    environment:
      DEPLOY_TIER: production
    ports:
      - "127.0.0.1:${HOST_PORT:?HOST_PORT is required}:8000"
    restart: unless-stopped

  db:
    restart: unless-stopped
```

Đây chỉ là **chính sách minh họa cho một cấu hình production**, không phải cấu hình có thể đưa thẳng vào một công ty bất kỳ. Với production thật:

- Host port có thể đi qua reverse proxy hoặc ingress, không nhất thiết publish trực tiếp.
- Restart policy cần phù hợp supervisor/monitoring và lifecycle, không dùng để che crash loop.
- Cần backup, database migration, auth, TLS, resource limits, observability và quyền truy cập theo chính sách.
- Secret thật, image digest và storage path phải được phê duyệt riêng.

**Trong lab chỉ `config` cho overlay production, không gọi `up`.**

### 12.3. Không ghép hai overlay cùng lúc

Đừng chạy:

```bash
docker compose -f compose.yaml \
  -f overlays/compose.staging.yaml \
  -f overlays/compose.production.yaml \
  config
```

rồi nghĩ đó là “cấu hình chung đầy đủ”. Hai overlay đều khai báo `ports` và `DEPLOY_TIER`; file sau có thể thay mapping environment nhưng `ports` có thể giữ cả hai published mappings nếu chúng khác nhau.

Cần chọn **đúng một đường triển khai**:

```text
Staging:     compose.yaml + overlays/compose.staging.yaml
Production:  compose.yaml + overlays/compose.production.yaml
```

## 13. Lab A — preflight staging không tạo container

### 13.1. Xác minh CLI, host và context hiện tại

Từ thư mục `target-preflight-lab`:

```bash
docker compose version
docker context show
docker info --format '{{.OperatingSystem}} / {{.Architecture}}'
```

Chạy các lệnh host query trên **Docker Engine thử nghiệm được phép**, không trên host production chưa được ủy quyền. Nếu đang ở remote context không có hỗ trợ cho các host paths của lab, **không chạy `up`**; dùng context local hoặc sửa lại điều kiện lab một cách có chủ đích.

### 13.2. Validate model với đúng file/env/project

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config
```

Với PowerShell một dòng:

```powershell
docker compose -p preflight-staging --env-file env/staging.env -f compose.yaml -f overlays/compose.staging.yaml config --quiet
docker compose -p preflight-staging --env-file env/staging.env -f compose.yaml -f overlays/compose.staging.yaml config
```

**Chưa có container nào được tạo chỉ vì chạy `config`.**

### 13.3. Checklist output staging

| Trường trong effective model | Kết quả dự kiến |
| --- | --- |
| `name`/project | `preflight-staging` |
| `api.image` | `preflight-demo-api:stg-001` |
| `api.environment.APP_ENV` | `staging` |
| `api.environment.DEPLOY_TIER` | `staging` |
| `api.environment.RELEASE_TAG` | `stg-001` |
| `api.ports` | **Đúng một** mapping `127.0.0.1:18088→8000` |
| `api.user` | `10001:10001` |
| `api.read_only` | `true` |
| `api.volumes` | Một bind source trỏ tới `config/staging-message.txt`, target `/run/app/message.txt`, RO |
| `db.image` | `postgres:16-alpine` |
| `db.ports` | Không publish cổng host |
| `db.volumes` | Named volume `db_data` thuộc project staging |
| `secrets.db_password.file` | Source trỏ tới file secret **staging**, không phải production |
| `depends_on.db.condition` | `service_healthy` |

Đừng chỉ đọc dòng `APP_ENV=staging`. Một host port công khai hoặc volume sai source quan trọng không kém và có thể gây sự cố nghiêm trọng hơn.

### 13.4. Tự động kiểm tra một số invariant bằng JSON

Nếu có `jq`:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --format json |
  jq -e '
    .services.api.image == "preflight-demo-api:stg-001"
    and .services.api.environment.APP_ENV == "staging"
    and .services.api.environment.DEPLOY_TIER == "staging"
    and .services.api.read_only == true
    and .services.api.user == "10001:10001"
    and ((.services.api.ports // []) | length == 1)
    and .services.api.ports[0].host_ip == "127.0.0.1"
    and ((.services.api.ports[0].published | tostring) == "18088")
    and ((.services.db.ports // []) | length == 0)
    and (.services.api.volumes |
         any(.type == "bind" and
             .target == "/run/app/message.txt" and
             .read_only == true))
  '
```

`jq -e` trả nonzero khi một điều kiện không đạt. Lệnh không in nguyên model nếu điều kiện thành công (thường chỉ in `true`), nhưng model JSON vẫn được tạo trong pipeline nội bộ, nên phải kiểm soát quyền/log/tiến trình tương ứng.

Trường `host_ip`/`published` là cách Compose JSON thường thể hiện host mapping; nếu CLI có biểu diễn khác, kiểm tra output phiên bản đó thay vì xóa assertion mà chưa hiểu. `jq` không bắt buộc cho lab.

### 13.5. Kiểm tra đường source đã resolve

Trong output `config`, bind source nên là đường dẫn tuyệt đối tương ứng:

```text
.../target-preflight-lab/config/staging-message.txt
```

Không phải `overlays/config/staging-message.txt`, không phải `config/production-message.txt`. Đường nguồn secret staging cũng phải thuộc thư mục `secrets` đúng file.

**Đừng dựa vào mỗi tên source.** Kiểm tra file thật tồn tại, đúng kiểu và có quyền đọc trên môi trường Docker Engine phù hợp. Trong bash:

```bash
test -f config/staging-message.txt
test -f secrets/staging-db-password.txt
test -f app/Dockerfile
test -f app/server.py
```

Những lệnh này kiểm tra file **trên máy đang chạy shell**. Với **remote Docker daemon**, chúng chưa chứng minh bind source hiện diện trên daemon host. Không đổi context để “xem có chạy không” nếu chưa có quyền.

### 13.6. Đối chiếu project name với tài nguyên đã có

Trước khi tạo container/volume, cần bảo đảm `preflight-staging` không đụng dữ liệu thật. Có thể truy vấn **Docker Engine thử nghiệm**:

```bash
docker ps -a --filter label=com.docker.compose.project=preflight-staging
docker volume ls --filter label=com.docker.compose.project=preflight-staging
docker network ls --filter label=com.docker.compose.project=preflight-staging
```

Nếu thấy tài nguyên cũ không nhận diện được, dừng lại; không xóa chúng để “lấy chỗ” cho lab. Chọn project name thử nghiệm mới và cập nhật nhất quán mọi lệnh hoặc hỏi người quản trị. Với production, việc đã tồn tại volume là bình thường nhưng **phải xác nhận đó đúng là dữ liệu cần giữ**.

## 14. Lab B — preflight production mô phỏng, tuyệt đối không `up`

### 14.1. Chỉ kiểm tra hiệu lực cấu hình

```bash
docker compose -p preflight-production \
  --env-file env/production.env \
  -f compose.yaml -f overlays/compose.production.yaml \
  config --quiet

docker compose -p preflight-production \
  --env-file env/production.env \
  -f compose.yaml -f overlays/compose.production.yaml \
  config
```

Đối chiếu:

- `APP_ENV=production` và `DEPLOY_TIER=production`.
- `api.image=preflight-demo-api:prd-001`.
- **Một** host mapping `127.0.0.1:18089:8000`.
- Bind source trỏ tới `config/production-message.txt`.
- Secret source trỏ tới `secrets/production-db-password.txt`.
- Không có host port cho PostgreSQL.
- Project name là `preflight-production`, không trùng staging.
- `restart: unless-stopped` được áp dụng ở hai service theo overlay.

Hai lệnh trên không tạo `preflight-production_db_data`, không pull image, không khởi chạy database và không tạo bất kỳ container production mô phỏng nào.

### 14.2. Nếu output production đang chứa giá trị staging thì sao?

Các giả thuyết theo thứ tự:

1. Có export `APP_ENV`/`RELEASE_TAG`/`CONFIG_FILE`/`HOST_PORT`/`DB_PASSWORD_FILE` từ shell, ưu tiên hơn file prod.
2. Dùng nhầm `--env-file env/staging.env`.
3. Nạp nhầm `overlays/compose.staging.yaml` hoặc cả hai overlays.
4. Có key trong file sau ghi đè giá trị từ file trước ngoài ý định.
5. Working directory hoặc `--project-directory` làm path không như dự kiến.

**Không chạy `up` để thử.** Chỉnh ngữ cảnh và kiểm tra `config` lại; chỉ tiến đến target-host preflight khi model đã khớp.

### 14.3. Vì sao không nên xem “production config pass” là “có thể triển khai”?

Trong lab, image `preflight-demo-api:prd-001` chỉ là tên cho **build local nếu thực thi**. Nó chưa được CI build/test/sign/push vào registry của tổ chức. Secret file lab cũng chỉ là mật khẩu giả. Host production thật có thể khác path, OS/CPU, image availability, volume state và network.

Do đó **model hợp lệ là điều kiện cần chứ không đủ**. Với môi trường thật, bước tiếp theo là inventory target host, kiểm tra exact image digest, dữ liệu/backup, secret provisioning, thay đổi hạ tầng và phê duyệt cutover.

## 15. Lab C — chỉ khởi động staging sau khi mọi preflight đạt

### 15.1. Tạo stack staging trên Engine thử nghiệm

Chỉ tiếp tục nếu:

1. Cấu hình staging đã pass `config --quiet`.
2. Output mô hình khớp bảng phần 13.
3. `preflight-staging` là project lab được phép tạo, không có volume/data thật không rõ chủ sở hữu.
4. Host port `127.0.0.1:18088` chưa bị chiếm.
5. Docker context được chọn là **Engine thử nghiệm có quyền truy cập các file lab**, không phải production.

Sau đó:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  up -d --build --wait --wait-timeout 120 db api

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps
```

`up --build` xây API image trong lab từ Dockerfile, tạo PostgreSQL và named volume staging, mount config/secret theo model, đợi healthchecks. Nếu CLI của bạn chưa hỗ trợ `--wait`, có thể dùng `up -d --build db api` rồi kiểm tra `ps`, `logs` và health theo cách tương đương; **không** tự thêm sleep rồi coi database chắc chắn sẵn sàng.

**Không đổi `-p` hoặc bỏ `--env-file` giữa preflight và `up`.** Đó là lỗi nguy hiểm vì có thể tạo project khác hoặc dùng nguồn biến khác.

### 15.2. Kiểm tra HTTP response từ staging

```bash
curl -fsS http://127.0.0.1:18088/ready
curl -fsS http://127.0.0.1:18088/
```

Kết quả dự kiến:

```text
ready
```

và:

```text
app_env=staging
deploy_tier=staging
release=stg-001
config=STAGING-ONLY-CONFIG
```

Trên PowerShell dùng `curl.exe` thay cho `curl` nếu `curl` được ánh xạ tới `Invoke-WebRequest`.

Điều quan trọng là kết quả chứng minh:

- API container đang có `APP_ENV=staging` và `DEPLOY_TIER=staging`.
- Image/tag runtime tương ứng với giá trị `RELEASE_TAG` của lab.
- Bind source được chọn từ file **staging**, không phải production.
- HTTP traffic đi vào cổng staging dự kiến.

Endpoint này là **công cụ học tập**, không nên bê nguyên cách in biến môi trường vào API thật. Với production, đưa thông tin cần thiết vào metadata kiểm soát truy cập, health/metrics hoặc deployment record phù hợp.

### 15.3. Kiểm tra PostgreSQL và volume thực tế

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  exec -T db psql -U appuser -d appdb \
  -c "SELECT current_database(), current_user;"

docker volume ls \
  --filter label=com.docker.compose.project=preflight-staging
```

Lệnh `psql` là kiểm tra **database có thể nhận truy vấn SQL**. Nó mạnh hơn `pg_isready` nhưng vẫn không thay thế migration/schema tests của ứng dụng thực.

Named volume `db_data` thường có tên `preflight-staging_db_data`. Đừng chỉ đọc tên YAML `db_data`; khi tìm dữ liệu thật, phải xác minh **tên volume và mount source thực tế**.

### 15.4. Kiểm tra Docker runtime bằng `inspect`

Bash/zsh:

```bash
api_id="$(docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps -q api)"

db_id="$(docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps -q db)"

docker inspect --format '{{json .Mounts}}' "$api_id"
docker inspect --format '{{json .Mounts}}' "$db_id"
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' "$api_id"
docker inspect --format '{{.Config.Image}}' "$api_id"
```

PowerShell:

```powershell
$apiId = docker compose -p preflight-staging --env-file env/staging.env -f compose.yaml -f overlays/compose.staging.yaml ps -q api
$dbId = docker compose -p preflight-staging --env-file env/staging.env -f compose.yaml -f overlays/compose.staging.yaml ps -q db
docker inspect --format '{{json .Mounts}}' $apiId
docker inspect --format '{{json .Mounts}}' $dbId
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' $apiId
docker inspect --format '{{.Config.Image}}' $apiId
```

Kỳ vọng:

- API có bind source `config/staging-message.txt` → target `/run/app/message.txt`, `RW=false`.
- API có `ReadonlyRootfs=true`.
- DB có named volume source của **project staging** → `/var/lib/postgresql/data`.
- Image name của API được cấu hình là `preflight-demo-api:stg-001`; nếu cần danh tính image bất biến, còn phải so **image ID/digest**.

**`config` là ý định; `inspect` là trạng thái container hiện tại.** Nếu chúng khác nhau, có thể container chưa recreate, sai context, sai project hoặc người vận hành đã thay model sau preflight.

### 15.5. Kiểm tra container health và log

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps -a

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  logs --timestamps --tail=50 db api
```

Nếu API hoặc DB không healthy, đọc healthcheck và logs trước khi thay cấu hình. Với PostgreSQL, healthcheck chỉ kiểm tra server nhận kết nối; nếu schema ứng dụng sai hoặc secret không đúng với cluster đã có, smoke/integration test vẫn có thể fail.

## 16. Lab D — chủ động tạo lỗi preflight trước khi chạm Engine

Các phép thử dưới đây chỉ thay file **lab**, không thực hiện trên tài nguyên production. Mỗi lần thử, cần khôi phục file đúng trước khi quay lại phần runtime.

### 16.1. Thiếu biến bắt buộc

Tạo file `env/missing-port.env` chỉ cho bài tập:

```dotenv
APP_ENV=staging
RELEASE_TAG=stg-001
CONFIG_FILE=./config/staging-message.txt
DB_PASSWORD_FILE=./secrets/staging-db-password.txt
```

Không có `HOST_PORT`. Nếu shell cũng không export `HOST_PORT`, chạy:

```bash
docker compose -p preflight-staging \
  --env-file env/missing-port.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet
```

**Kỳ vọng:** lệnh trả lỗi required variable với thông điệp `HOST_PORT is required` trước khi tạo container. Nếu nó vẫn pass, kiểm tra shell env có đang cấp `HOST_PORT` không; đừng bỏ `:?` chỉ để làm preflight xanh.

### 16.2. Biến shell làm môi trường sai

Trong terminal lab riêng:

```bash
export APP_ENV=development

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config

unset APP_ENV
```

Trong output tạm thời, `APP_ENV` có thể thành `development` dù file `env/staging.env` chứa `staging`. Điều này chứng minh tại sao một CI preflight **phải có assertion giá trị cuối**, không chỉ check “file staging tồn tại”.

Không xóa/mất giá trị shell thật trước khi lưu; hãy dùng terminal riêng cho thử nghiệm hoặc khôi phục nó sau bài.

### 16.3. Config file source sai

Trong `env/staging.env` của **bản lab**, tạm sửa:

```diff
-CONFIG_FILE=./config/staging-message.txt
+CONFIG_FILE=./config/missing-message.txt
```

Chạy `config` có thể vẫn ra model hợp lệ vì nó **không bảo đảm file bind source tồn tại**. Khi kiểm tra đường source, bạn sẽ thấy một đường tuyệt đối tới file không tồn tại. Đây đã là **đủ bằng chứng chặn deployment** — không cần `up` trên host đích để “chứng minh lỗi”.

Trong bash/zsh:

```bash
test -f config/missing-message.txt
```

Lệnh trên được **kỳ vọng thất bại**. Khôi phục file env ngay sau đó. `create_host_path: false` trong model sẽ giúp hạn chế việc Docker tự tạo một host directory sai nếu ai đó cố chạy `up`.

### 16.4. Nhầm staging và production overlay

Chạy **chỉ `config`** với cả hai overlays:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml \
  -f overlays/compose.staging.yaml \
  -f overlays/compose.production.yaml \
  config
```

Quan sát:

- `DEPLOY_TIER` có thể trở thành `production` do file cuối ghi đè.
- `ports` không nhất thiết chỉ còn mapping cuối; do cả hai overlay dùng **cùng `HOST_PORT`** trong lệnh này, một số trường hợp hai mapping trùng uniqueness key sẽ hợp nhất, nhưng đừng dựa vào tình cờ đó để coi việc nạp cả hai là hợp lệ.
- `restart` từ production có thể áp dụng vào staging dù người vận hành không chủ ý.

**Kết luận:** Tập file sai có thể tạo một model **vẫn hợp lệ về cú pháp** nhưng sai chính sách. Kiểm tra `config --quiet` không phát hiện được ý định kinh doanh; cần assertions trên field cuối và quy ước chỉ cho phép đúng overlay.

### 16.5. Thiếu secret file và giới hạn của `config`

Không đổi hoặc in nội dung password. Chỉ xác minh:

1. `DB_PASSWORD_FILE` trong model trỏ đúng nguồn staging.
2. File host thực sự tồn tại ở nơi Compose cần đọc.
3. Quyền đọc phù hợp với cách cấp file secret của runtime/daemon.
4. Container đã nhận mount tại `/run/secrets/db_password` nếu runtime được phép chạy.

`config --quiet` có thể kiểm tra model nhưng không thay thế việc cấp secret thật. Với production, một file secret “đã tồn tại” **cũng chưa chứng minh** password phù hợp với role PostgreSQL trong volume có dữ liệu từ trước.

## 17. Preflight gate trước khi thực sự chạy trên host đích

Một preflight tốt không nên là một nút “Run config” duy nhất. Hãy nhóm thành các cổng có **bằng chứng đầu ra** và điều kiện chặn:

```text
G0. Quyền và danh tính môi trường
       |
G1. Compose inputs: -f, --env-file, -p, profiles, context
       |
G2. Model: YAML/schema/interpolation/merge/path
       |
G3. Chính sách: image, ports, secrets, mounts, privileges, networks
       |
G4. Host đích: daemon, arch, filesystem, port, registry, resources
       |
G5. Dữ liệu: volumes, backup, migrations, rollback boundary
       |
G6. Phê duyệt rollout -> thực thi đúng model đã kiểm tra
       |
G7. Runtime: inspect, health, SQL/HTTP/integration tests
```

### 17.1. Gate 0–1: Host và ý định triển khai

Yêu cầu biết:

- Tên môi trường, owner, change ticket/release và thời điểm triển khai.
- Docker context target và xác thực context ấy thuộc đúng host.
- Duy nhất một bộ Compose files có thứ tự xác định.
- `--env-file` và project name không rỗng/không trùng lẫn.
- Không có biến shell làm lệch các giá trị nhạy cảm với môi trường.
- Profiles, target services và dự kiến có/không chạy migration job.

**Chặn** nếu không xác minh được host, image, DB volume hoặc phạm vi thay đổi. Việc `config` đạt không làm mất yêu cầu phê duyệt.

### 17.2. Gate 2–3: Model và chính sách cấu hình

Kiểm tra `config --quiet` rồi trích các fields cuối cho policy:

| Nhóm | Điều kiện ví dụ |
| --- | --- |
| Env/release | `APP_ENV` và release khớp change request; không dùng `latest` ngoài policy |
| Ports | Chỉ published ports đã duyệt; không thêm `0.0.0.0` ngoài ý muốn |
| Mounts | Không bind Docker socket/host root; config file RO; DB data source đúng |
| Secrets | Đúng nguồn/target, không hard-code password vào `environment` |
| User/capabilities | Không tự bật `privileged`; chạy non-root/read-only khi phù hợp |
| Networks | Không vô tình dùng `network_mode: host` hoặc external network ngoài policy |
| Health/dependency | Healthcheck có ý nghĩa; dependencies không chỉ startup order khi cần readiness |
| Project/resources | Project name, volume/network identity đúng môi trường |
| Service selection | Profiles không chạy migration/admin tools ngoài yêu cầu |

Một file có thể **pass schema** nhưng chứa host bind RW nguy hiểm hoặc dùng secret của môi trường khác. Chính sách **không thể suy ra hoàn toàn từ cú pháp**.

### 17.3. Gate 4: Host thực tế

Tùy quyền được cấp, xác minh Docker context, OS/arch, resources, port, image digest và source path **trên đúng host đích**. Với remote host, đường tuyệt đối do Compose resolve trên laptop có thể không tồn tại trên VM.

Giải pháp có thể là:

- Đưa cấu hình cần mount vào image/config mechanism được quản lý và triển khai artifact tới host trước.
- Chạy preflight từ runner đặt trên host đích, với working directory và files đã provision.
- Dùng deployment workflow remote có khả năng cấp file tương ứng.
- Hạn chế host bind mounts không được quản lý khi môi trường thay đổi thường xuyên.

Process đang giữ port **có thể xuất hiện sau thời điểm preflight**; check port trước deployment không bảo đảm tránh mọi race. Khi thực thi, phải xử lý lỗi bind rõ ràng.

### 17.4. Gate 5: Dữ liệu và rollback

Đặc biệt với PostgreSQL:

- Xác nhận volume source và project name trước khi recreate.
- Xác nhận image major tương thích data directory; đổi major cần migration được hỗ trợ.
- Có backup/restore drill theo RPO/RTO.
- Có kế hoạch migrations và chặn/đồng bộ writes.
- Không kỳ vọng đổi `POSTGRES_DB`/`POSTGRES_PASSWORD_FILE` sẽ tự sửa cluster đã khởi tạo.
- Rollback sau khi DB mới nhận writes có thể làm mất dữ liệu nếu chỉ đổi API về DB cũ.

Preflight Compose **không thay thế đánh giá dữ liệu**. Nếu thiếu backup hoặc nghi ngờ mount dữ liệu sai, dừng rollout thay vì thử `up --force-recreate` trực tiếp.

### 17.5. Gate 6–7: Điều kiện kết thúc rollout

Sau khi được phép thực thi:

1. Chạy đúng command đã được phê duyệt và lưu release reference/image digest.
2. Xem `docker compose ps -a`, `logs` và healthchecks.
3. Inspect container/mount/image thực tế.
4. Chạy smoke test HTTP và SQL/migration assertions phù hợp.
5. Theo dõi error rate, latency, connection pool, database disk/locks tùy workload.
6. Mở lưu lượng hoặc hoàn tất cutover theo quy trình; nếu lỗi, dùng rollback tính tới dữ liệu mới.

**`healthy` là bằng chứng một phép healthcheck đạt, không phải bằng chứng ứng dụng đã tương thích toàn bộ schema và dữ liệu.**

## 18. Tự động hóa kiểm tra mô hình trong CI mà không deploy

Một pipeline có thể fail-fast ngay từ pull request hoặc trước maintenance window. Nó không cần tạo container chỉ để xác minh tên môi trường, số port hay loại mount.

### 18.1. Mẫu script chỉ kiểm tra staging

Ví dụ lưu trong repo triển khai thành `ci/preflight-staging.sh` nếu tổ chức muốn tái sử dụng. Đoạn sau **chỉ validate**, không `up`, không `down`:

```sh
#!/bin/sh
set -eu

: "${CI_PROJECT:?CI_PROJECT is required}"

case "$CI_PROJECT" in
  ci-*) ;;
  *)
    echo "Refusing non-CI project name" >&2
    exit 2
    ;;
esac

case "$CI_PROJECT" in
  *[!a-z0-9_-]*)
    echo "Invalid project name characters" >&2
    exit 2
    ;;
esac

# Ví dụ này cố ý không kế thừa các override của shell.
# Chỉ áp dụng khi pipeline được thiết kế để lấy 5 giá trị từ env/staging.env.
unset APP_ENV RELEASE_TAG HOST_PORT CONFIG_FILE DB_PASSWORD_FILE

test -f app/Dockerfile
test -f app/server.py
test -f config/staging-message.txt
test -f secrets/staging-db-password.txt

docker compose -p "$CI_PROJECT" \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --quiet

docker compose -p "$CI_PROJECT" \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  config --format json |
  jq -e '
    .services.api.environment.APP_ENV == "staging"
    and .services.api.environment.DEPLOY_TIER == "staging"
    and .services.api.image == "preflight-demo-api:stg-001"
    and .services.api.read_only == true
    and ((.services.api.ports // []) | length == 1)
    and .services.api.ports[0].host_ip == "127.0.0.1"
    and ((.services.api.ports[0].published | tostring) == "18088")
    and ((.services.db.ports // []) | length == 0)
  ' >/dev/null

echo "PREFLIGHT_PASS: staging Compose model matches policy"
```

**Điều kiện để sử dụng đúng:**

- Runner có Docker Compose V2 và `jq`; working directory là root repository có các file.
- `CI_PROJECT` đã được CI cấp với tên duy nhất như `ci-4821-2`, không trùng tài nguyên thật.
- File `secrets/staging-db-password.txt` đã được runner tạo bằng secret manager. Không commit secret.
- Năm biến shell được `unset` ở đây **chỉ vì** hợp đồng của ví dụ quy định env file là nguồn duy nhất cho năm giá trị ấy. Nếu quy trình thật cho CI inject một release tag đã duyệt, đừng âm thầm `unset` nó; phải thay bằng contract và assertion phù hợp.
- Script chỉ kiểm tra file tồn tại trên **runner**, không xác minh file bind source trên remote daemon host.
- `jq` kiểm tra một tập policy minh họa, **không** phải security scanner đầy đủ.

**Đặc biệt:** Trong file shell `.sh`, dùng `$CI_PROJECT` với **một** dấu `$`. Cú pháp `$$VAR` chỉ dành cho giá trị `command` trong Compose YAML khi muốn giữ biến cho shell **bên trong container**.

### 18.2. Không lưu nguyên effective model chứa secrets trong CI log

Để debug, có thể dùng `docker compose config` nhưng cần đánh giá nội dung environment/file paths trước khi xuất. Nếu model có biến chứa secret hoặc metadata nhạy cảm, ưu tiên:

- `config --quiet` để validate.
- `config --format json | jq -e '...policy...' >/dev/null` để chỉ trả exit code.
- Log tên project/release/commit và kết quả PASS/FAIL, không log password.
- Artifact cấu hình đã redacted nếu thật sự cần review.

Nếu một secret từng bị in vào log, phải xử lý như sự cố rò rỉ có thể cần thu hồi/rotation, không chỉ xóa dòng log mới nhất.

### 18.3. Policy gate và phê duyệt không phải một bước

Một CI job có thể khẳng định “file Compose dùng `APP_ENV=staging`, host port theo policy, bind RO”. Nó **không thể tự cấp phép** dùng volume production, đổi PostgreSQL major hoặc chặn giao dịch người dùng trong cutover.

Với môi trường thật, gate tự động tạo bằng chứng cho người/phần mềm phê duyệt. Sau approval, công cụ triển khai phải chạy đúng artifact và đúng context đã duyệt, tránh thay đổi inputs giữa lúc kiểm tra và thực thi.

### 18.4. Ghi nhận cấu hình hiệu lực để đối chiếu drift

Một biên bản triển khai có thể giữ:

| Thuộc tính | Ví dụ lưu trong deployment record |
| --- | --- |
| Commit/release | Git commit hoặc build ID đã được phê duyệt |
| Compose CLI | Version chính xác |
| File set | `compose.yaml` + đúng một overlay theo thứ tự |
| Env source | Tên nguồn, phiên bản; không lưu secret values |
| Project/context | `-p`, target context/host identity |
| Image | Repo, tag và **digest được kiểm chứng** |
| Volumes | Tên/logical source, backup checkpoint |
| Ports/network | Published host IP/port, external resources liên quan |
| Validation | Config/policy checks PASS, smoke/integration tests |

Nếu cần fingerprint của mô hình, có thể tính hash của **bản đã ẩn thông tin nhạy cảm** theo quy trình đã thiết kế; đừng đưa raw effective JSON chứa secret vào artifact công khai chỉ để lấy hash. Hash bằng nhau cũng chưa chứng minh runtime và data giống nhau: host state và volume contents vẫn là những biến độc lập.

## 19. Phát hiện drift giữa model và runtime

### 19.1. Có ba loại drift thường gặp

1. **Source drift:** File Git/env/config đang ở một commit khác với artifact từng triển khai.
2. **Effective-model drift:** Cùng file source nhưng shell variables, project name, profiles hoặc Compose version làm output `config` khác.
3. **Runtime drift:** `config` hiện tại đúng nhưng container cũ đang chạy image/env/mount khác vì chưa recreate, thao tác ngoài Compose hoặc nhầm context.

Ví dụ:

```text
Repository: APP_ENV=production
config output: APP_ENV=production
runtime container: APP_ENV=staging
```

Không nên sửa YAML để “thay” một cấu hình vốn đã đúng. Kiểm tra container ID, image ID, thời điểm tạo, Compose labels và cách lần triển khai trước được thực hiện.

### 19.2. `restart` không áp dụng thay đổi model

Giả sử bạn đổi `APP_ENV` từ `staging` sang `production` rồi chạy:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  restart api
```

`restart` không tự tạo container mới để áp environment, mount, published ports hay image đã thay trong model. Dùng `up` với đúng inputs để Compose hội tụ/recreate khi cần, sau đó kiểm chứng `inspect` và application tests.

**Không dùng bước này trong lab để đổi service staging thành production.** Ví dụ chỉ giải thích vì sao runtime có thể lệch một effective model mới.

### 19.3. `docker compose config` không thay `docker inspect`

| Câu hỏi | Công cụ phù hợp |
| --- | --- |
| Model sau merge có port nào? | `docker compose ... config` |
| Secret source path được nội suy thế nào? | `config` (tránh in giá trị nhạy cảm) |
| Container hiện tại gắn mount nào? | `docker inspect .Mounts` |
| Container đang dùng image nào? | `docker inspect .Image`/`Config.Image` và image ID/digest |
| Có service nào exited hoặc unhealthy? | `docker compose ps -a`, `logs`, health state |
| DB schema và ứng dụng đúng không? | `psql`/migrations/HTTP/integration tests |
| Volume có dữ liệu đúng không? | Inspect source, query dữ liệu, backup/reconciliation |

Trong sự cố, đừng xóa container cũ trước khi lấy `logs`/`inspect` nếu những thông tin ấy cần phục vụ điều tra.

## 20. Bảng chẩn đoán khi mô hình đúng nhưng triển khai sai

| Triệu chứng | Giả thuyết cần kiểm tra | Bước xử lý có kiểm soát |
| --- | --- | --- |
| `config --quiet` báo lỗi YAML | Indent, mapping/list, dấu `: `, tab, duplicate keys | Sửa parser/model trước khi truy cập Engine |
| `required variable is missing` | `${VAR:?}` thiếu hoặc rỗng | Xác định nguồn biến shell/`--env-file`, cấp đúng giá trị |
| Output dùng biến dev dù chọn staging env | Biến shell export ưu tiên hoặc dùng nhầm overlay | Kiểm tra environment có kiểm soát, `-f` và final model |
| Config in thêm host port ngoài ý muốn | `ports` được merge, dev overlay vẫn nạp | Đưa port vào đúng overlay, kiểm tra toàn bộ list |
| `DEPLOY_TIER=production` trong staging | Nạp cả hai overlay hoặc file order sai | Chọn duy nhất staging overlay, assert field cuối |
| `APP_ENV` đúng nhưng API vẫn dùng mode cũ | Container chưa recreate; `restart` không áp env mới | `up` với đúng bộ inputs rồi `inspect`/test |
| `build.context` trỏ sai thư mục | Path resolve theo base/project directory khác dự kiến | Xem `config` source path, kiểm tra Dockerfile và build inputs |
| `--env-file` không tìm thấy file | Lệnh chạy từ working directory khác | Dùng đường env file đúng theo cwd hoặc cố định cwd |
| Bind source `config` trỏ laptop, daemon ở VM | Remote Docker context, host path không được provision | Dựng artifact/file trên daemon host hoặc dùng cơ chế phân phối phù hợp |
| `config` đạt nhưng `up` báo bind source missing | Model không xác minh sự tồn tại trên daemon host | Kiểm tra host path, quyền, file vs directory; không tự mkdir dữ liệu thật |
| Source file bị biến thành directory | Short bind syntax với host source chưa tồn tại | Dùng long syntax, `create_host_path: false`, sửa đường đúng |
| Secret path đúng nhưng DB khởi tạo lỗi | File không đọc được hoặc secret source sai | Kiểm tra provisioning/permissions, không in password vào logs |
| Đổi secret nhưng password role không đổi | PostgreSQL cluster đã khởi tạo | Rotation qua quy trình DB/SQL phù hợp, không xóa volume |
| DB được tạo “mới” dù tưởng dùng dữ liệu cũ | Project name/volume source/mount target thay | Inspect volume source và container mount; dừng trước khi ghi thêm |
| PostgreSQL major mới từ chối volume cũ | Data directory không tương thích major | Backup và `pg_upgrade`/logical migration theo hướng dẫn chính thức |
| Cổng host đang bận | Một process/container khác đã bind | Xác định owner, đổi mapping/phối hợp vận hành; không kill tùy tiện |
| `localhost:5432` trong API không đến DB | Container localhost không phải service `db` | Dùng `db:5432` trên Compose network phù hợp |
| API `running` nhưng chưa ready | Healthcheck chưa đạt, phụ thuộc đang init | Đọc `ps`, `logs`, `State.Health`, sửa readiness |
| `pg_isready` healthy nhưng API SQL lỗi | Schema, role, migration hoặc connection string sai | Chạy query/integration tests, không chỉ tăng timeout |
| Image tag đúng nhưng code khác release đã test | Tag mutable, cache, build tại host đích | Kiểm tra digest/image ID, provenance, release artifact |
| Pull lỗi trên host đích | Registry/auth/TLS/network/architecture | Kiểm tra quyền pull, platform, exact image reference |
| CI kiểm tra staging đúng, lệnh triển khai dùng base-only | Tập `-f` không nhất quán giữa gate và rollout | Dùng wrapper/manifest inputs cố định, ghi lại command |
| `down --volumes` làm dữ liệu mất | Cleanup sai project hoặc policy | Không dùng để debug; khôi phục từ backup theo quy trình |
| Test CI pass nhưng rollout fail vì file host thiếu | Runner path khác daemon host | Kiểm tra target host riêng, thiết kế artifact provisioning |
| Cấu hình vượt chính sách quyền | `privileged`, socket mount, published port public, bind RW | Chặn gate, yêu cầu review và sửa model trước rollout |

### 20.1. Nguyên tắc xử lý theo lớp

Khi gặp lỗi, thử phân loại:

```text
config fail -> parser/schema/interpolation/merge/path
config pass, host preflight fail -> filesystem/port/image/secret/volume
host preflight pass, up fail -> Engine/create/startup/config permissions
up pass, healthy fail -> process/probe/dependency/readiness
healthy pass, business fail -> schema/data/auth/contract/migration
```

Một giải pháp sửa đúng tầng sẽ giải quyết **nguyên nhân**, thay vì che triệu chứng bằng `restart: always`, tăng `sleep`, mở host ports hoặc bỏ healthcheck.

### 20.2. Đọc log trước khi kết luận thiếu biến

Ví dụ PostgreSQL không start có thể do:

- Secret file thiếu/không đọc được trong lần init đầu.
- Named volume đã chứa cluster khác version.
- Data directory có ownership hoặc filesystem permission sai.
- Disk đầy hoặc cấu hình không phù hợp.

`docker compose config` chỉ kiểm tra những trường mô tả các nguyên nhân ấy; `docker compose logs db`, `docker inspect .Mounts` và query DB mới giúp xác định lỗi runtime thật.

## 21. Bài tập tự đánh giá

### Câu 1. Kiểm tra base-only rồi triển khai base+prod

Một pipeline chạy `docker compose -f compose.yaml config --quiet`, sau đó deploy với `-f compose.yaml -f overlays/compose.production.yaml`. Đây có phải kiểm tra cấu hình hiệu lực của production không?

**Đáp án:** Không. Nó chỉ validate base; production overlay có thể thêm port, volume, biến môi trường hoặc quyền khác. Cần cùng tập file/thứ tự/env/project/profiles để kết quả preflight đại diện cho rollout.

### Câu 2. Vì sao `--env-file` không bảo đảm giá trị staging?

`env/staging.env` chứa `APP_ENV=staging`, nhưng model cuối in `APP_ENV=development`. Giả thuyết đầu tiên là gì?

**Đáp án:** Có thể shell/runner export `APP_ENV=development` với ưu tiên cao hơn file, hoặc tập file/env bị chọn nhầm. Kiểm tra nguồn biến và output hiệu lực, không chỉ nội dung env file.

### Câu 3. Cùng file override nhưng hai đường source khác nhau

Developer chạy từ thư mục khác, thay `--project-directory` hoặc đảo thứ tự `-f`, và bind source đổi. Tại sao?

**Đáp án:** Compose path resolution phụ thuộc base/project directory và ngữ cảnh chọn file. Không dựa vào vị trí overlay trong editor; xem `source` trong `docker compose config` của đúng lệnh.

### Câu 4. `config` đạt nhưng secret vẫn thiếu

Model có `file: /some/path/db-password.txt` nhưng lúc start DB báo không đọc được secret. Có mâu thuẫn không?

**Đáp án:** Không. Một model có path hợp lệ về cú pháp chưa chứng minh file thật tồn tại/đọc được tại runtime. Cần kiểm tra provisioning, môi trường Docker context và cơ chế mount secrets của Compose/runtime.

### Câu 5. Hai host ports sau khi ghép file

Base publish `127.0.0.1:18080:8000`, overlay publish `127.0.0.1:28080:8000`. Có bảo đảm kết quả chỉ còn 28080 không?

**Đáp án:** Không. `ports` là sequence có quy tắc uniqueness; hai mappings khác published port có thể cùng xuất hiện. Kiểm tra danh sách cuối và chuyển port riêng môi trường ra khỏi base khi có thể.

### Câu 6. Đổi project name làm “mất database”?

Staging cũ dùng `-p preflight-staging`, người vận hành đổi thành `-p staging-new`. PostgreSQL healthy nhưng không có dữ liệu cũ. Dữ liệu cũ chắc chắn mất chưa?

**Đáp án:** Chưa. Named volume được namespace theo project thường đổi tên thực. DB mới có thể vừa được initialize trên volume mới; phải inspect source của cả hai project/volumes, không xóa hoặc ghi đè trước khi xác nhận.

### Câu 7. Có nên mở cổng 5432 ra host để API kết nối?

API và PostgreSQL cùng Compose network, API đặt `DB_HOST=db`. Có cần `ports: ["5432:5432"]` ở DB?

**Đáp án:** Không. API kết nối `db:5432` qua container network. Host port chỉ cần khi client bên ngoài mạng container phải truy cập và được policy cho phép.

### Câu 8. `--env-file` và service `env_file` khác thế nào?

Một người đặt `RELEASE_TAG` chỉ trong `services.api.env_file`, còn `image: "api:${RELEASE_TAG}"`. Vì sao image tag không như họ nghĩ?

**Đáp án:** Service `env_file` cấp môi trường **cho container**, còn interpolation của Compose dùng shell/`.env`/CLI `--env-file` theo ngữ cảnh. Nên đặt release tag ở nguồn nội suy được kiểm soát và kiểm tra qua `config`.

### Câu 9. Chính xác `healthy` chứng minh điều gì?

API `healthy` vì `/ready` mở TCP được tới DB, nhưng request SQL thật lỗi thiếu bảng. Có thể tuyên bố rollout pass không?

**Đáp án:** Không. Healthcheck TCP chỉ kiểm tra DB có thể được kết nối ở mức socket. Cần migrations, xác thực, query/schema và integration tests trước khi chấp nhận rollout.

### Câu 10. Mô hình đúng trên laptop, remote host thiếu bind source

`docker compose config` giải quyết `./config/prod.txt` thành `/Users/dev/repo/config/prod.txt`, trong khi Docker context trỏ Linux VM. Nên xử lý?

**Đáp án:** Kiểm tra đường source trên daemon host. File trên laptop không mặc nhiên có trên VM. Provision artifact theo workflow đúng, dùng runner trên host hoặc bỏ host bind nếu không phù hợp; không chạy thử và tạo host directory vô nghĩa.

### Câu 11. Image name đúng nhưng image artifact sai

Model ghi `myorg/api:release-8`; CI test image A, nhưng registry tag mutable giờ trỏ image B. `config --images` có phát hiện không?

**Đáp án:** Không nhất thiết. Nó liệt kê tên tham chiếu, không xác minh digest/provenance. Production nên dùng image digest/artifact bất biến đã phê duyệt và kiểm tra tại host.

### Câu 12. Đổi YAML rồi chỉ `restart`

`config` in port mới và `APP_ENV=production`, nhưng container vẫn có port/env cũ. Nguyên nhân?

**Đáp án:** `restart` không recreate container để áp runtime configuration mới. Dùng `up` với đúng model đã được phê duyệt, rồi inspect/test; không đổi project ngẫu nhiên.

### Câu 13. Dùng `--dry-run` đã đủ phê duyệt?

Dry-run in kế hoạch tạo container thành công. Có thể bỏ qua backup và kiểm tra disk/port/secret vì thế không?

**Đáp án:** Không. Dry-run không thay kiểm chứng host thực, policy, backup, data compatibility hoặc smoke tests; còn có rủi ro thay đổi trạng thái host giữa preflight và triển khai.

### Câu 14. Production env file có password ở dạng plain text

Nhóm muốn đặt `POSTGRES_PASSWORD=real-password` trong `env/production.env` và upload output `config` làm artifact công khai. Có ổn không?

**Đáp án:** Không. Cần cơ chế secrets/permissions phù hợp, tránh lộ credential qua config/log/artifact. Nếu lỡ tiết lộ, xử lý như sự cố bảo mật và cân nhắc rotation.

### Câu 15. CI gate đạt nhưng stage DB volume không rõ nguồn

JSON policy của Compose đạt tất cả checks, nhưng `docker volume ls` trên host đích thấy một volume theo project name đã có và không rõ chủ sở hữu. Nên `down --volumes` để làm sạch?

**Đáp án:** Không. Chặn rollout, xác nhận owner và dữ liệu trước. Một gate model thành công không cấp quyền xóa volume ngoài phạm vi; đổi project name cho lab nếu cần.

### Câu 16. Giá trị rỗng có được chấp nhận?

`HOST_PORT=` trong env file, YAML dùng `${HOST_PORT:?HOST_PORT required}`. Compose sẽ dùng một port ngẫu nhiên hay fail?

**Đáp án:** Fail khi nội suy vì `:?` yêu cầu biến không unset và không empty. Đây là guard có chủ đích; muốn host port ngẫu nhiên phải thiết kế khai báo/điều kiện riêng và kiểm tra output cuối.

### Câu 17. File prod và staging cùng được nạp

Lệnh `config --quiet` vẫn đạt nhưng `DEPLOY_TIER=production` trong mô hình staging. Điều đó chứng minh gì?

**Đáp án:** Schema hợp lệ không đồng nghĩa đúng ý định. Cần guard chỉ một overlay, kiểm tra danh sách inputs và assertion `APP_ENV`/`DEPLOY_TIER`/ports/secret source.

## 22. Checklist ký duyệt cấu hình hiệu lực

Trước khi chạy trên host đích, nhóm vận hành có thể dùng checklist này như một **gate review**:

- [ ] Tôi biết owner, release/commit, môi trường và máy chủ/container host đích.
- [ ] Docker context/daemon được xác minh, không dựa vào context mặc định chưa kiểm tra.
- [ ] Tôi cố định working directory, `--project-directory` (nếu dùng), file set và thứ tự `-f`.
- [ ] Tôi chỉ chọn đúng overlay của môi trường; không vô tình ghép dev/staging/prod cùng lúc.
- [ ] `-p` là đúng project name và không xung đột tài nguyên/dữ liệu khác.
- [ ] Tôi biết profiles/target services nào được kích hoạt và job migration nào có thể chạy.
- [ ] Nguồn `--env-file`, shell variables và Compose `.env` được kiểm soát.
- [ ] Tôi phân biệt CLI `--env-file` với service `env_file`/`environment`.
- [ ] Tôi dùng toán tử `:?` cho biến bắt buộc không được rỗng và kiểm tra giá trị cuối.
- [ ] Tôi không đưa giá trị secret thật vào log, image, Dockerfile hay artifact config công khai.
- [ ] `docker compose config --quiet` đạt cho **đúng command dự kiến**.
- [ ] Tôi đã đọc effective model qua `config`/`--format json`, không chỉ đọc từng file source.
- [ ] Image reference/build context và release tag/digest khớp bản đã test/phê duyệt.
- [ ] Published ports đã được review cả host IP, host port, target và protocol.
- [ ] Không có `privileged`/socket mount/host network/bind RW ngoài chính sách.
- [ ] Bind sources đã resolve đúng **base/project directory** và tồn tại/đọc được trên daemon host.
- [ ] File config/secrets mount read-only khi phù hợp và không tạo nhầm thư mục host.
- [ ] Tên named volume và mount target đúng; không có đổi project khiến dùng volume mới sai ý định.
- [ ] Database image major tương thích dữ liệu đang có; backup/restore/migration đã được chuẩn bị.
- [ ] External networks/volumes đã được kiểm chứng ownership và lifecycle.
- [ ] CPU, RAM, disk, registry auth, network và platform của host đích đáp ứng yêu cầu.
- [ ] Healthchecks và dependencies phản ánh readiness thích hợp; không chỉ chờ `running`.
- [ ] Có test nghiệp vụ/SQL sau deploy để kiểm tra schema, role và dữ liệu thực.
- [ ] Kế hoạch rollback xét tới ghi mới, schema/data migration và lưu lượng người dùng.
- [ ] CI gate policy đạt, nhưng quyết định triển khai vẫn theo đúng approval process.
- [ ] Lệnh deployment sử dụng chính xác `-p`, `--env-file`, `-f`, profiles và Docker context đã kiểm tra.
- [ ] Có cách ghi nhận image digest, runtime mounts, health, logs và mốc triển khai phục vụ audit.
- [ ] Không dùng `restart` để kỳ vọng áp environment/mount/ports/image mới.
- [ ] Không dùng `down --volumes` hoặc thay volume source trong lúc chỉ debug config.
- [ ] Tôi phân biệt điều `config` chứng minh với điều phải kiểm tra ở host/runtime.

## 23. Dọn lab an toàn và kết luận

### 23.1. Thu bằng chứng của staging trước khi dọn

Trong thư mục `target-preflight-lab`:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  ps -a

docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  logs --timestamps --tail=50 db api

docker volume ls \
  --filter label=com.docker.compose.project=preflight-staging
```

Nếu cần giữ log/ảnh trạng thái phục vụ bài tập, lưu vào nơi được phép và **không đính kèm secret file**. Không dump toàn bộ container environment để chứng minh một biến duy nhất.

### 23.2. Dừng stack staging mà không xóa named volume

Chỉ khi đã xác nhận project là lab thuộc quyền sở hữu của bạn:

```bash
docker compose -p preflight-staging \
  --env-file env/staging.env \
  -f compose.yaml -f overlays/compose.staging.yaml \
  down
```

Theo mặc định, `down` gỡ container/network nhưng **không xóa named volume** `db_data`. Vì vậy lần chạy lại cùng project có thể dùng PostgreSQL cluster cũ. Muốn một lab mới sạch, chọn project name mới hoặc thực hiện quy trình cleanup dữ liệu test **được phép bỏ** sau khi xác minh owner và backup; không xóa bừa theo thói quen.

### 23.3. Không cần “dọn” production mô phỏng

Trong lab, bạn chỉ chạy `config` cho `preflight-production`, không chạy `up`. Vì thế nó **không được tạo container, network hay volume để dọn**. Không gọi `down --volumes` trên project production mô phỏng hoặc bất kỳ project production thật nào chỉ để chắc chắn “đã dọn sạch”.

### 23.4. Điều lab đã chứng minh và chưa chứng minh

| Bằng chứng | Kết luận hợp lệ |
| --- | --- |
| `config --quiet` đạt | Model có thể được parse/chuẩn hóa ở ngữ cảnh đã chọn |
| `config` staging có đúng env, port, source | Model hiệu lực phù hợp các giá trị dự kiến của staging |
| `config` production khác staging có chủ đích | Hai overlays/env sources tạo ra hai model khác nhau |
| `jq` policy checks đạt | Một tập invariant cụ thể được xác minh tự động |
| Staging `up --wait` và HTTP/SQL smoke đạt | Một triển khai lab đã vận hành với health/connectivity/schema cơ bản |
| `inspect .Mounts` trỏ đúng source | Runtime lab thực sự đang dùng mount được dự kiến |
| Named volume staging có prefix project | Project isolation vận hành đã tạo storage riêng trong lab |
| Production chỉ có output config | **Chưa có** deployment/backup/host acceptance cho production thật |

**Không có gì trong lab chứng minh** một remote host production bất kỳ có cùng filesystem, registry credentials, OS/arch, data volume, backup, secret policies hoặc điều kiện an toàn để nâng cấp. Những yếu tố đó cần kiểm tra riêng và phê duyệt trước rollout.

**Ghi nhớ:** Kiểm tra cấu hình hiệu lực trước khi chạy trên host đích là quá trình **khóa đúng ngữ cảnh triển khai** (Compose file set/thứ tự, env sources, project name, profiles, Docker context), **đọc model cuối** bằng `docker compose config`, rồi **đối chiếu host, image, ports, paths, secrets, volumes, quyền và dữ liệu đang có**. `config --quiet` giúp chặn lỗi sớm, nhưng không chứng minh host đã sẵn sàng hoặc ứng dụng đã đúng nghiệp vụ. Chỉ thực thi sau khi cả model, chính sách, host và kế hoạch dữ liệu/rollback đã đạt; sau đó xác minh lại bằng `inspect`, healthchecks, logs và smoke/integration tests. Điều quan trọng không phải “file YAML có chạy được không”, mà là **nó có chạy đúng release, đúng môi trường, đúng dữ liệu, trên đúng host mà nhóm đã phê duyệt hay không**.
