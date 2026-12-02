# Đọc cấu hình hiệu lực để phát hiện mặc định bị ghi đè ngoài ý muốn

Khi dự án Docker Compose có nhiều tệp YAML, tệp `.env` và cấu hình riêng cho từng môi trường, **nội dung của một tệp riêng lẻ chưa chắc là cấu hình Docker Compose thực sự sử dụng**. Một tệp ghi `read_only: true` có thể bị tệp override đổi thành `false`; một named volume có thể bị thay bằng bind mount; một cổng chỉ mở trên localhost có thể được bổ sung cổng công khai. Nếu chỉ review tệp nền, ta dễ bỏ sót các thay đổi đó.

Bài thuộc chương **Khai báo service** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là sử dụng `docker compose config` để đọc cấu hình **hiệu lực** sau khi Compose nạp các tệp, nội suy biến và hợp nhất khai báo. Ta sẽ thực hành phát hiện những mặc định bị ghi đè, phân biệt lỗi ở lớp cấu hình với lỗi runtime, và xây dựng quy trình kiểm tra trước khi dựng stack phát triển hoặc kiểm thử tích hợp có service, network, volume, healthcheck, secrets và dữ liệu bền vững.

## 1. Cấu hình hiệu lực là gì?

Giả sử dự án có ba đầu vào:

```text
compose.base.yaml   ──┐
compose.dev.yaml    ──┼─> Docker Compose CLI ──> mô hình Compose sau hợp nhất
biến môi trường     ──┘                         └─> yêu cầu tạo container/network/volume
```

Trong thực tế, Compose CLI xử lý nhiều bước như đọc YAML, nội suy biến môi trường, hợp nhất tệp theo thứ tự, giải quyết các giá trị mặc định/đường dẫn và chuẩn hóa mô hình. `docker compose config` là công cụ quan trọng để **xem kết quả cấu hình mà CLI hiểu** trước khi tạo tài nguyên.

Ví dụ:

```bash
docker compose -f compose.base.yaml -f compose.dev.yaml config
```

Lệnh in mô hình Compose được tổng hợp từ **đúng hai tệp theo thứ tự đã nêu**. Nó khác với việc mở trực tiếp `compose.base.yaml` bằng trình soạn thảo: kết quả đã tính đến những giá trị trong tệp `compose.dev.yaml` và các biến được nội suy.

| Thao tác | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| Mở `compose.base.yaml` | Mặc định của tác giả là gì? | Chưa biết có override nào được áp dụng. |
| Mở `compose.dev.yaml` | Người tạo môi trường muốn thay đổi gì? | Chưa thấy giá trị giữ lại từ tệp nền hoặc quy tắc merge. |
| `docker compose ... config` | CLI hiểu cấu hình tổng hợp cuối cùng thế nào? | Không tự chứng minh image pull được, container chạy được hay ứng dụng đã sẵn sàng. |
| `docker compose ... config --quiet` | Cấu hình có parse/validate được không? | Thành công không cho thấy một mặc định đã bị đổi ngoài ý muốn. |
| `docker compose ... up -d`, `ps`, `logs` | Container thực tế có khởi tạo/chạy được không? | Đây là kiểm tra runtime; có thể tạo/sửa tài nguyên và cần cân nhắc dữ liệu. |

**Điểm mấu chốt:** `config --quiet` hữu ích cho kiểm tra cú pháp trong CI, nhưng muốn phát hiện một giá trị âm thầm bị ghi đè, phải **đọc cấu hình hiệu lực đầy đủ hoặc trích chính xác trường cần so sánh**.

## 2. Biết Compose đã nạp những tệp nào

### 2.1. Tệp mặc định và tệp override tự động

Khi gọi `docker compose` mà không chỉ định `-f`, Compose tìm tệp cấu hình mặc định (thường là `compose.yaml`/`compose.yml`, hoặc biến thể `docker-compose.yaml`/`docker-compose.yml`) theo quy tắc tìm kiếm của CLI. Nếu có tệp override mặc định tương ứng như `compose.override.yaml`, Compose có thể tự kết hợp nội dung của nó.

Vì vậy, việc mở `compose.yaml` và không thấy `ports` không chứng minh service không publish cổng: cấu hình có thể được bổ sung trong `compose.override.yaml`. Với dự án đã tồn tại, luôn kiểm tra **tập tệp thực sự được dùng**, kể cả tùy chọn `-f`, biến `COMPOSE_FILE`, lệnh trong script/CI và tệp override tự động.

Để phép thử có thể lặp lại và không phụ thuộc việc auto-discovery, bài này sẽ dùng `-f` tường minh. Ví dụ:

```bash
docker compose -p config-lab -f compose.base.yaml config
docker compose -p config-lab -f compose.base.yaml -f compose.dev.yaml config
```

### 2.2. Thứ tự `-f` quan trọng

Khi chỉ định nhiều tệp bằng `-f`, Compose dùng tệp bên trái làm nền, rồi hợp nhất các tệp phía sau vào mô hình trước đó. Có những trường bị thay thế trực tiếp, có những trường được bổ sung hoặc hợp nhất theo khóa; **tệp cuối không đơn giản thay thế toàn bộ tệp đầu**.

```bash
# Tệp dev áp dụng sau base
docker compose -f compose.base.yaml -f compose.dev.yaml config

# Đảo thứ tự: cấu hình hiệu lực có thể khác
docker compose -f compose.dev.yaml -f compose.base.yaml config
```

Trong trường hợp nhiều tệp, các đường dẫn tương đối trong cấu hình thông thường được giải quyết theo **thư mục chứa tệp Compose đầu tiên** (hoặc project directory được chỉ định bằng `--project-directory`). Điều này rất quan trọng với `build.context`, `env_file` và bind mount. Đừng suy đoán `./data` của tệp override luôn trỏ tới thư mục chứa chính tệp override.

Các lựa chọn như `-p`/`--project-name`, `--env-file`, `--profile` và biến môi trường `COMPOSE_FILE` cũng làm thay đổi ngữ cảnh. Khi so sánh hai lần xuất cấu hình, hãy bảo đảm **cùng thư mục làm việc, cùng thứ tự tệp, cùng biến môi trường và cùng phiên bản Compose CLI**.

### 2.3. Phân biệt thay đổi cấu hình với đổi project

`-p config-lab` đặt tên project, không thay thế quy tắc merge của service. Tuy nhiên, project name ảnh hưởng tới tên mặc định của container, network và volume; nếu đổi project name rồi chạy `up`, bạn có thể tạo **một tập tài nguyên khác**. Vì vậy dùng cùng `-p` khi so sánh cấu hình, và không thay đổi project name vô ý trong lúc điều tra tình trạng dữ liệu bền vững.

## 3. Các quy tắc hợp nhất dễ gây bất ngờ

Không nên áp dụng quy tắc “tệp sau thắng” cho mọi khóa. Theo cách merge Compose hiện đại, các loại trường có quy tắc riêng:

| Dạng trường | Ví dụ | Kết quả điển hình khi tệp sau có giá trị |
| --- | --- | --- |
| Giá trị đơn (scalar) | `image`, `restart`, `read_only`, `user` | Giá trị sau thay giá trị trước. |
| Mapping | `environment`, `labels`, một số thuộc tính `healthcheck` | Hợp nhất theo khóa; chỉ khóa trùng mới bị ghi đè. |
| Danh sách thông thường | Một số khóa dạng list như `dns`, `env_file`, `security_opt` | Thường cộng dồn theo quy tắc riêng, không mặc định xóa giá trị cũ. |
| Danh sách tài nguyên có khóa định danh | `volumes` (theo target), `ports` (theo IP/target/published/protocol), `secrets`, `configs` (theo target) | Mục có cùng khóa định danh được hợp nhất hoặc thay theo quy tắc tài nguyên; mục khác khóa vẫn có thể cùng tồn tại. |
| Ngoại lệ dạng lệnh | `command`, `entrypoint` và `healthcheck.test` | Giá trị sau thay toàn bộ trường trước, kể cả khi thể hiện dưới dạng list. |

Các quy tắc này không đồng nhất với quy tắc merge YAML thông thường bằng anchor/alias (ví dụ `<<: *defaults`), vì anchor xử lý bên trong YAML còn việc hợp nhất `-f` là một bước của Compose. Không dựa vào thói quen “cứ là list thì thay list” để đánh giá `ports` hay `volumes`.

### Ví dụ 1 — Mapping giữ lại những giá trị bạn không nhìn thấy trong override

Tệp nền:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: production
      LOG_LEVEL: warn
      CACHE_ENABLED: "true"
```

Tệp phía sau chỉ khai báo:

```yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
```

Trong cấu hình hiệu lực, `LOG_LEVEL=debug` nhưng `APP_MODE=production` và `CACHE_ENABLED=true` **vẫn tồn tại**. Tệp override không có nghĩa xóa toàn bộ mapping `environment`.

### Ví dụ 2 — Port mới có thể được cộng thêm thay vì thay port cũ

Tệp nền:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Tệp override:

```yaml
services:
  web:
    ports:
      - "8081:80"
```

Hai khai báo port có khóa định danh khác nhau, nên Compose có thể giữ **cả hai mapping** trong mô hình hiệu lực. Port `8080` chỉ bind địa chỉ loopback trong cấu hình nền; port `8081` không chỉ định host IP và thông thường publish ra mọi interface của host. Hệ quả là phạm vi truy cập bị mở rộng ngoài dự định. Đừng kết luận tệp sau đã “đổi 8080 thành 8081” cho tới khi nhìn vào output `config`.

Khi cần thay toàn bộ danh sách, một số phiên bản Compose hỗ trợ tag `!override`; `!reset` được dùng để xóa giá trị hợp nhất. Hãy kiểm tra khả năng hỗ trợ của **phiên bản Compose CLI đang chạy** trước khi sử dụng các tag này, và luôn xem cấu hình hiệu lực sau khi đổi:

```yaml
services:
  web:
    ports: !override
      - "127.0.0.1:8081:80"
```

Đây chỉ là đoạn override cho tình huống có plugin hỗ trợ `!override`. Một cách ít phụ thuộc tính năng hơn là chỉnh sửa tệp nền hoặc thiết kế lại các lớp Compose để không khai báo port cũ trong tổ hợp đang chạy.

### Ví dụ 3 — Volume trùng đích mount bị đổi nguồn

Tệp nền:

```yaml
services:
  db:
    image: alpine:3.20
    volumes:
      - db_data:/data

volumes:
  db_data:
```

Tệp override:

```yaml
services:
  db:
    volumes:
      - ./local-data:/data
```

Vì hai entry cùng target `/data`, mount hiệu lực dùng bind mount `./local-data` theo quy tắc hợp nhất cho `volumes`. Named volume `db_data` có thể vẫn được khai báo ở cấp cao nhất nhưng service không còn gắn nó vào `/data`. Đây là lỗi rất khó nhận ra nếu chỉ mở `compose.base.yaml`, đặc biệt với database hoặc upload cần dữ liệu bền vững.

**Không dùng `docker compose down --volumes` để “sửa” lỗi trên**: lệnh này có thể xóa named volume được khai báo trong project và làm mất dữ liệu thật. Trước hết phải xác định mount hiệu lực, project name và volume chứa dữ liệu cần giữ.

## 4. Phòng lab: phát hiện bốn thay đổi ngoài ý muốn

Ta xây dựng một service nhỏ để xem Compose merge mà **không cần khởi động container trong bước kiểm tra đầu tiên**. Bài này sử dụng plugin Docker Compose V2 và image `alpine:3.20` khi thực hành chạy thật.

Tạo một thư mục thực hành mới và lưu tệp `compose.base.yaml`:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    read_only: true
    restart: unless-stopped
    environment:
      APP_MODE: stable
      LOG_LEVEL: warn
    volumes:
      - worker_data:/state
    healthcheck:
      test: ["CMD-SHELL", "test -d /state"]
      interval: 10s
      timeout: 3s
      retries: 3

volumes:
  worker_data:
```

Và lưu `compose.dev.yaml`:

```yaml
services:
  worker:
    read_only: false
    restart: "no"
    environment:
      LOG_LEVEL: debug
    volumes:
      - ./scratch:/state
    healthcheck:
      test: ["CMD", "false"]
```

Tệp override trên cố tình tạo ra thay đổi đáng nghi để bạn phát hiện bằng mắt:

1. `read_only` từ `true` thành `false`, làm mất hạn chế ghi trong lớp filesystem container.
2. `restart` từ `unless-stopped` thành `"no"`, thay chính sách tự khởi động lại.
3. `LOG_LEVEL` từ `warn` thành `debug`, còn `APP_MODE: stable` được giữ.
4. Mount `/state` từ named volume `worker_data` chuyển sang bind mount `./scratch`; healthcheck đổi từ kiểm tra thư mục thành một lệnh luôn trả mã thất bại.

### Bước 1 — Xem cấu hình nền

```bash
docker compose -p effective-lab -f compose.base.yaml config --quiet
docker compose -p effective-lab -f compose.base.yaml config
```

Quan sát những trường cần kiểm soát: `read_only`, `restart`, `environment`, `volumes` và `healthcheck`. Output đã chuẩn hóa có thể hiển thị mount dạng dài với `type: volume`, `source: worker_data` và `target: /state`, thay vì giữ nguyên cú pháp ngắn `worker_data:/state`.

### Bước 2 — Xem cấu hình sau override

```bash
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --quiet
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config
```

Khi đọc output, hãy tìm những giá trị sau (đây là **các trường được trích**, không phải toàn bộ output chuẩn hóa):

```yaml
services:
  worker:
    read_only: false
    restart: "no"
    environment:
      APP_MODE: stable
      LOG_LEVEL: debug
    volumes:
      - type: bind
        source: <duong-dan-tuyet-doi-den-scratch>
        target: /state
    healthcheck:
      test:
        - CMD
        - "false"
      interval: 10s
      timeout: 3s
      retries: 3
```

`source` của bind mount thường được Compose chuẩn hóa thành đường dẫn tuyệt đối; định dạng đường dẫn sẽ khác nhau giữa Linux, Windows và macOS. Trường `command` và image từ tệp nền vẫn có mặt. Named volume `worker_data` có thể vẫn xuất hiện tại khóa `volumes:` cấp cao nhất trong mô hình, dù `worker` không còn mount nó.

Để phát hiện lỗi, cần đối chiếu **giá trị hiệu lực với ý định vận hành**, không chỉ kiểm tra YAML hợp lệ. Với cấu hình này, `config --quiet` có thể thành công trong khi service bị nới `read_only`, đổi nguồn dữ liệu và đặt healthcheck luôn thất bại.

### Bước 3 — Thử đổi thứ tự tệp để thấy sự khác biệt

```bash
docker compose -p effective-lab -f compose.dev.yaml -f compose.base.yaml config
```

Lúc này `read_only: true`, `restart: unless-stopped` và `LOG_LEVEL: warn` từ base có thể ghi đè các giá trị tương ứng trong tệp dev vì base được áp dụng sau. Tuy nhiên, **đổi thứ tự không phải cách sửa mặc định**: các mục danh sách và đường dẫn vẫn có quy tắc merge riêng; đảo thứ tự cũng có thể làm đổi kết quả nhiều trường khác. Cách sửa đúng là chọn thứ tự có chủ đích và thiết kế override chỉ thay những trường được phép.

### Bước 4 — Tùy chọn: xác minh dữ liệu của cấu hình nền

Chỉ thực hiện bước này khi `docker context show` trỏ đúng daemon thực hành và đã kiểm tra không có project cùng tên đang tồn tại. **Chạy tệp nền, không kèm tệp dev đang cố tình làm hỏng healthcheck và mount**:

```bash
docker context show
docker compose -p effective-lab -f compose.base.yaml up -d
docker compose -p effective-lab -f compose.base.yaml ps

docker compose -p effective-lab -f compose.base.yaml exec -T worker sh -c 'printf "giu-lai\n" > /state/proof.txt'
docker compose -p effective-lab -f compose.base.yaml exec -T worker cat /state/proof.txt

docker compose -p effective-lab -f compose.base.yaml down
docker volume inspect effective-lab_worker_data
```

Kết quả mong đợi: service có thể ghi tệp `proof.txt` vào named volume dù `read_only: true` (vì mount `/state` có quyền ghi). Sau `down` thông thường, named volume `effective-lab_worker_data` vẫn tồn tại. Nếu sau đó bạn chuyển sang cấu hình dev, `/state` sẽ trỏ vào bind mount khác, khiến tệp tưởng như “biến mất” khỏi container, dù volume cũ có thể vẫn chứa tệp.

Đừng thử dọn volume bằng `down -v` để xác nhận giả thuyết. Hãy inspect nguồn mount và đọc cấu hình hiệu lực; dữ liệu trong volume có thể là thứ bạn cần giữ để khôi phục.

## 5. Biến môi trường: hai lớp dễ nhầm

Biến môi trường tác động tới Compose theo **hai cách khác nhau**:

1. **Nội suy cấu hình**: Compose thay các biểu thức như `${IMAGE_TAG:-3.20}` hoặc `${HTTP_PORT:-8080}` trước khi hợp nhất mô hình. Nguồn có thể là environment của shell và file môi trường được CLI dùng để nội suy, trong đó shell thường có ưu tiên cao hơn giá trị trong `.env`.
2. **Môi trường bên trong container**: `environment:` và `env_file:` của service cung cấp biến cho tiến trình container. Với cùng một biến, khai báo `environment:` có độ ưu tiên cao hơn `env_file:` của service, kể cả trong những trường hợp giá trị rỗng/chưa xác định theo cú pháp Compose.

Ví dụ:

```yaml
services:
  api:
    image: "alpine:${IMAGE_TAG:-3.20}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: info
    env_file:
      - ./app.env
```

`--env-file .env.dev` trên dòng lệnh được dùng làm **nguồn giá trị cho việc nội suy của CLI**; nó không tự đồng nghĩa với `env_file: ./app.env` bên trong service. Nếu dự án có cả hai, không nên suy luận chỉ từ tên file. Mặt khác, một tệp override có thể đổi `environment.APP_MODE` và vô hiệu hóa giá trị mặc định từ `app.env`.

Ví dụ cách kiểm tra:

```bash
docker compose --env-file .env.dev -f compose.yaml config --quiet
docker compose --env-file .env.dev -f compose.yaml config
```

Khi điều tra sai giá trị biến, kiểm tra cả **shell hiện tại**, tệp `.env`/`--env-file` dùng cho nội suy, `environment` của service và `env_file` của service. Một biến đã được nội suy trong tệp nền có thể bị giá trị của tệp sau ghi đè; quá trình nội suy diễn ra theo từng tệp trước khi merge.

**Bảo mật:** Output `docker compose config` có thể in giá trị môi trường đã nội suy hoặc nội dung env-file. Không paste output đầy đủ vào issue/chat/log công khai khi có password, token, endpoint riêng hoặc secrets. `config --quiet` phù hợp khi chỉ kiểm tra hợp lệ; khi cần xem chi tiết, phải che giá trị nhạy cảm.

## 6. Profiles, network, volumes và healthcheck cũng phải kiểm tra

Ngay cả với một service, cấu hình hiệu lực có thể phụ thuộc vào lựa chọn profiles hoặc các tệp Compose khác nhau:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]

  debug:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    profiles: ["debug"]
```

`profiles` chi phối service nào được kích hoạt khi chạy `up`; khi đánh giá cấu hình phải xem **profile thực sự được chọn** bằng `--profile` hoặc `COMPOSE_PROFILES`. Đừng suy rằng mọi service xuất hiện trong output `config` đều sẽ chạy trong một lệnh `up` không bật profile.

Đối với stack nhiều container, những trường cần review ngoài `image` và `command` gồm:

| Nhóm | Điều cần tìm trong cấu hình hiệu lực | Hệ quả nếu bị override |
| --- | --- | --- |
| Service | `image`, `build`, `entrypoint`, `command`, `user`, `read_only`, `restart` | Chạy image khác, user khác hoặc vô hiệu hóa giới hạn ghi. |
| Mạng | `networks`, `network_mode`, `ports`, `expose` | Service có thể mất cô lập mạng hoặc publish port ngoài dự kiến. |
| Dữ liệu | `volumes`, bind mount source/target, `tmpfs` | Dữ liệu có thể chuyển nơi lưu, ghi vào thư mục host hoặc không còn bền vững. |
| Môi trường | `environment`, `env_file`, `secrets`, `configs` | Dùng sai thông tin cấu hình hoặc thiếu đường dẫn secrets; làm lộ giá trị nếu log không kiểm soát. |
| Sẵn sàng và phụ thuộc | `healthcheck`, `depends_on` | Service có thể được coi là ready quá sớm hoặc không bao giờ healthy. |
| Phân nhóm chạy | `profiles`, project name, các file `-f` | Service ngoài ý muốn xuất hiện hoặc biến mất khỏi lệnh thực thi. |

**Ví dụ về `depends_on`:** Nếu một bản override đổi điều kiện `service_healthy` thành dạng phụ thuộc chỉ đợi service được khởi động, API có thể kết nối database trước khi database sẵn sàng. Cũng có thể healthcheck bị thay bằng lệnh kiểm tra sai. Đọc cấu hình hiệu lực cả ở service phụ thuộc **và** service cung cấp healthcheck, rồi mới chạy thử tích hợp.

## 7. Những lệnh đọc cấu hình hữu ích

Luôn giữ cùng tổ hợp `-f` và `-p` khi so sánh:

```bash
# Kiểm tra parse/validate, không in toàn bộ nội dung
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --quiet

# Xem mô hình hiệu lực ở định dạng YAML
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config

# Xem mô hình ở dạng JSON nếu CLI hỗ trợ
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --format json

# Liệt kê tên service và named volume trong mô hình
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --services
docker compose -p effective-lab -f compose.base.yaml -f compose.dev.yaml config --volumes
```

Với các phiên bản Compose V2 hỗ trợ, `config --no-interpolate` giúp xem biểu thức biến trước nội suy, `config --no-path-resolution` giúp tránh chuẩn hóa đường dẫn thành tuyệt đối, và `config --environment` cho biết môi trường nội suy Compose đang dùng. **Chỉ dùng `--environment` trong nơi có quyền truy cập phù hợp** vì output có thể chứa giá trị nhạy cảm.

Không cần ghi file trung gian để phát hiện một thay đổi đơn giản: bạn có thể so sánh trực tiếp hai output. Nếu pipeline CI lưu cấu hình đã chuẩn hóa để diff với bản chuẩn, phải bảo vệ artifact, loại bỏ secrets và chuẩn hóa đầu vào (thư mục, đường dẫn, biến môi trường, phiên bản CLI), vì các yếu tố này ảnh hưởng tới output.

### Cách đọc cấu hình theo “kỳ vọng” thay vì nhìn cho có

Một bảng kỳ vọng trước khi deploy rất hữu ích:

| Khóa trong bài lab | Giá trị kỳ vọng từ base | Giá trị quan sát khi thêm dev | Kết luận |
| --- | --- | --- | --- |
| `worker.read_only` | `true` | `false` | Cần review lý do nới quyền ghi. |
| `worker.restart` | `unless-stopped` | `"no"` | Chính sách khởi động lại đã đổi. |
| `worker.environment.LOG_LEVEL` | `warn` | `debug` | Mức log bị thay; có thể tăng lưu lượng log. |
| `worker.environment.APP_MODE` | `stable` | `stable` | Mapping giữ giá trị không bị ghi đè. |
| Mount target `/state` | Named volume `worker_data` | Bind mount `./scratch` | Dữ liệu trước đó không còn được mount vào service. |
| `worker.healthcheck.test` | Kiểm tra `/state` tồn tại | `false` | Container sẽ không đạt trạng thái healthy nếu healthcheck chạy. |

Phân biệt **giá trị khác với dự kiến** và **lỗi cú pháp**. Tất cả các override trên có thể tạo ra YAML hợp lệ, nhưng thay đổi behavior mà tác giả không chủ đích.

## 8. Các tình huống chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| `config --quiet` thành công nhưng ứng dụng chạy sai | Override hợp lệ về YAML nhưng sai ý định | Xem output `config` đầy đủ và so với bảng giá trị kỳ vọng. |
| Port localhost đột nhiên có thể truy cập từ ngoài | Một tệp sau bổ sung port không chỉ rõ host IP | Xem toàn bộ `services.<name>.ports` trong cấu hình hiệu lực. |
| Database “mất dữ liệu” sau khi thêm override | Named volume bị thay bằng bind mount ở cùng target, hoặc project name thay đổi | Kiểm tra `volumes` hiệu lực, mount thực tế và tên volume trước khi dọn. |
| Biến `LOG_LEVEL` không đúng | Merge `environment` hoặc shell/`.env` ghi đè nội suy | Xem nguồn biến, thứ tự `-f`, `environment` và `env_file`. |
| Container không healthy | `healthcheck.test`, `interval`, `timeout` hoặc image bị override | Xem `healthcheck` hiệu lực, sau đó kiểm tra `ps` và logs runtime. |
| Không thấy service debug chạy | Profile chưa bật hoặc file chứa service chưa được nạp | Kiểm tra `profiles`, `--profile`/`COMPOSE_PROFILES` và danh sách `-f`. |
| Đường dẫn `./data` trỏ nhầm thư mục | Nhầm thư mục gốc khi dùng nhiều `-f` | Xem đường dẫn tuyệt đối trong `docker compose config` và vị trí tệp đầu tiên. |
| CI khác laptop dù cùng Git commit | CLI khác phiên bản, biến môi trường khác, thứ tự/tập file khác | Ghi nhận lệnh Compose thực tế, version, workdir và nguồn biến của hai môi trường. |
| `config` đúng nhưng `up` lỗi | Image/registry, Docker daemon, network, quyền volume hoặc tài nguyên host | Dùng `docker version`, `docker compose ps`, logs, thông báo lỗi của `up`. |

Khi nhiều nguyên nhân cùng tồn tại, thứ tự điều tra hiệu quả là **lệnh và tệp được nạp → biến môi trường → cấu hình hiệu lực → Docker context/daemon → trạng thái runtime**. Cách này giúp không sửa nhầm quyền volume hoặc image khi nguồn gốc thực tế là một tệp override.

## 9. Quy trình kiểm tra trước khi merge hoặc chạy CI

1. **Chốt lệnh thực thi:** xác định rõ `docker compose` đang được gọi với các `-f`, `-p`, `--env-file`, `--profile` nào; không suy đoán từ một tệp duy nhất.
2. **Xác minh Compose CLI:** ghi nhận `docker compose version`. Các tính năng mới như tag `!override` phụ thuộc phiên bản plugin.
3. **Kiểm tra cú pháp:** chạy `docker compose ... config --quiet` cho từng tổ hợp môi trường (dev, test, integration).
4. **Đọc mô hình hiệu lực:** đặc biệt đối chiếu `image`, `command`, `environment`, `ports`, `volumes`, `secrets`, `healthcheck`, `depends_on`, `profiles`.
5. **Bắt những thay đổi có rủi ro cao:** port đổi sang mọi interface, volume đổi nguồn, user/root hoặc `read_only` bị nới, mật khẩu/secret lộ, healthcheck bị tắt, project name bị đổi.
6. **Thử runtime trong môi trường an toàn:** dùng daemon/project riêng, chạy `up -d`, `ps`, `logs` và kiểm tra dữ liệu/mạng theo nhu cầu. `config` không đảm bảo healthcheck pass hay dữ liệu bền vững.
7. **Dọn đúng phạm vi:** `docker compose ... down` thông thường giữ named volume; không thêm `--volumes` nếu còn dữ liệu cần giữ hoặc chưa có backup.

Với CI, ví dụ kiểm tra cơ bản:

```bash
docker compose version
docker compose -p ci-check -f compose.base.yaml -f compose.dev.yaml config --quiet
```

Nếu cần tự động chặn thay đổi nhạy cảm, có thể dùng output `--format json` và một công cụ kiểm tra chính sách trong pipeline để khẳng định các điều kiện như `read_only=true`, không có cổng public ngoài allowlist, mount target chỉ được dùng nguồn đã phê duyệt, healthcheck phù hợp. Cấu hình cần được kiểm tra **theo ý định ứng dụng**, vì không có quy tắc duy nhất đúng cho mọi service.

## 10. Checklist tự kiểm tra

- [ ] Biết `docker compose config` cho thấy mô hình sau merge và nội suy, còn `--quiet` chỉ kiểm tra hợp lệ.
- [ ] Biết Compose có thể tự đọc tệp override mặc định hoặc nhận các tệp theo thứ tự `-f`.
- [ ] Biết scalar có thể bị thay, mapping thường merge theo key và list có quy tắc riêng.
- [ ] Có thể chỉ ra tình huống `ports` bị cộng thêm và `volumes` bị thay nguồn do trùng target.
- [ ] Phân biệt `--env-file` cho Compose CLI với `env_file` của service; xác định nguồn nội suy và ưu tiên `environment`.
- [ ] Biết xem đường dẫn hiệu lực của bind mount và project name thực tế.
- [ ] Kiểm tra `healthcheck`, `depends_on`, profiles và secrets khi dự án có nhiều service.
- [ ] Không coi `config --quiet` thành công là bảo đảm ứng dụng chạy đúng hoặc dữ liệu được bảo toàn.
- [ ] Không dọn named volume chỉ vì service không còn dùng nó sau override.

**Câu hỏi 1:** `compose.base.yaml` có `LOG_LEVEL: warn` và `APP_MODE: stable`; `compose.dev.yaml` chỉ có `LOG_LEVEL: debug`. Hai biến sau merge là gì? **`LOG_LEVEL=debug` và `APP_MODE=stable`**, vì mapping merge theo khóa.

**Câu hỏi 2:** Tệp nền gắn `db_data:/data`, tệp sau gắn `./data:/data`. Khi chạy, service nhìn thấy nguồn dữ liệu nào? **Bind mount `./data`** ở target `/data` theo quy tắc merge volume; named volume cũ có thể vẫn tồn tại nhưng không được mount vào vị trí đó.

**Câu hỏi 3:** Hai lần `docker compose config --quiet` đều trả mã `0`. Có thể kết luận hai stack có cùng quyền ghi, port và healthcheck không? **Không**. Phải đọc hoặc so sánh các giá trị cấu hình hiệu lực và kiểm thử runtime phù hợp.

Kỹ năng đọc cấu hình hiệu lực là bước nối giữa **khai báo YAML** và **hành vi thực tế của Compose**. Một review đáng tin cậy luôn kiểm tra giá trị cuối cùng được Compose hiểu trong đúng ngữ cảnh thực thi, đặc biệt ở những trường kiểm soát quyền truy cập, cổng mạng, dữ liệu bền vững và thứ tự sẵn sàng của nhiều container.
