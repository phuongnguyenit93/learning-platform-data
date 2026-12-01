# Kiểm tra biến thực tế trong container mà không làm lộ bí mật

> **Chương:** Biến môi trường container  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck và phụ thuộc; tạo stack phát triển hoặc kiểm thử tích hợp có thể tái tạo.

Khi một API không kết nối được tới PostgreSQL, worker không nhận job, hoặc healthcheck liên tục thất bại, nguyên nhân thường liên quan đến **biến môi trường container**: tên biến sai, biến không được truyền, giá trị rỗng, container chưa được tạo lại sau khi sửa Compose, hay ứng dụng mong đợi secret dạng file nhưng chỉ nhận environment. Kiểm tra vội bằng `docker compose exec api env`, `printenv` hoặc `docker inspect` có thể in toàn bộ password, token, khóa API và thông tin nhạy cảm ra terminal, transcript hỗ trợ, log CI hoặc lịch sử sao chép.

Bài học này trình bày cách kiểm chứng cấu hình **đúng container, đúng thời điểm và đúng process**, nhưng chỉ công bố **trạng thái cần thiết**, không công bố giá trị secret. Các ví dụ dùng dữ liệu giả, không sử dụng credential thật và có thể áp dụng làm quy trình kiểm thử trước khi chạy hoặc khi xử lý sự cố stack Compose.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt biến dùng để **nội suy `compose.yaml`** với biến được **cấp cho container** và biến được một process **thiết lập sau khi chạy**.
2. Xác định nguồn có thể tạo biến runtime: `environment`, `env_file` của service, `ENV` của image và override cho lệnh `docker compose run`/`exec`.
3. Dùng `docker compose exec -T` để kiểm tra biến **có tồn tại** hay **có khác rỗng** bằng thông báo trạng thái hoặc exit code, không in giá trị nhạy cảm.
4. Nhận biết giới hạn của `docker compose config`, `docker inspect`, `printenv`, `/proc/.../environ` và `docker compose logs` trong điều tra an toàn.
5. Kiểm tra secret được mount thành file mà không mở/in nội dung, đồng thời biết rằng kiểm tra quyền với một user chưa chắc mô phỏng đúng ứng dụng.
6. Thực hành một service Compose có giá trị giả, mô phỏng biến vắng mặt, biến rỗng, biến có nội dung và cấu hình cũ sau khi thay tệp.

**Điều kiện:** Docker Compose V2 và Docker Engine hoặc Docker Desktop đang hoạt động:

```bash
docker compose version
docker version
```

`docker version` phải thấy cả Client và Server khi muốn kiểm tra container. Nếu chưa kết nối được daemon hoặc thiếu quyền sử dụng Docker socket, cần xử lý riêng trước khi áp dụng hướng dẫn này.

## 2. Cần kiểm tra điều gì, ở tầng nào?

Một biến có thể tồn tại trong nhiều không gian khác nhau. Tránh kết luận biến “có trong Docker” chỉ vì nhìn thấy nó trong một tệp hoặc một lệnh.

```text
Shell trên host / CI
      |
      +-- .env / --env-file (nguồn nội suy Compose)
      |          |
      |          v
      +----> docker compose đọc compose.yaml
                   |
                   +-- services.api.environment
                   +-- services.api.env_file
                   +-- Giá trị mặc định từ ENV của image
                   |
                   v
             Docker Engine tạo container
                   |
                   +-- Environment khi container được tạo
                   |       |
                   |       +-- PID 1: ứng dụng có thể đọc hoặc sửa trạng thái riêng
                   |       +-- docker compose exec: process mới
                   |
                   +-- Runtime secrets được mount thành file
                           (không tự xuất hiện như biến môi trường)
```

| Tầng | Ví dụ | Cần nhớ |
|---|---|---|
| Nguồn **nội suy** | `.env`, CLI `--env-file`, biến shell | Dùng khi Compose đọc các biểu thức `${VAR}`; không tự đưa mọi biến vào container |
| Mô hình Compose | `services.api.environment`, `services.api.env_file` | Khai báo môi trường service nhưng chưa chứng minh container hiện tại đã được tạo lại |
| Cấu hình container đã tạo | Docker Engine `Config.Env` | Có thể chứa giá trị thật; xem nguyên trạng dễ gây lộ |
| Process trong container | `docker compose exec api COMMAND` | Process mới nhận môi trường container và override riêng; không nhất thiết đồng nhất với thay đổi riêng sau khởi động của PID 1 |
| Secret file runtime | `/run/secrets/<ten>` hoặc đích mount được cấu hình | Là **file**, không phải biến environment; ứng dụng cần biết đường dẫn/cách đọc |

**Quy tắc điều tra:** Câu hỏi “`API_TOKEN` có được khai báo trong YAML?” khác với “container hiện tại có `API_TOKEN`?” và cũng khác với “ứng dụng thật đang dùng đúng credential và có quyền tới API đích?”. Cần xác nhận đúng câu hỏi, tránh thu thập giá trị bí mật khi chỉ cần biết trạng thái.

## 3. Vì sao một số lệnh kiểm tra quen thuộc có rủi ro?

| Lệnh/cách làm | Thông tin có thể hiển thị | Mức độ thận trọng |
|---|---|---|
| `docker compose exec api env` | Tất cả biến environment mà lệnh `env` nhìn thấy | **Không dùng** để chẩn đoán trên container có secret |
| `docker compose exec api printenv API_TOKEN` | Giá trị đầy đủ của một biến | **Không dùng** cho token/mật khẩu |
| `docker inspect <container>` | Metadata container, bao gồm `Config.Env` với giá trị | Output nguyên trạng có thể lộ secret |
| `docker compose config` | Cấu hình đã nội suy, có thể gồm biến `environment`/`build.args` chứa giá trị nhạy cảm | Chỉ chia sẻ bản đã xử lý bảo mật; đừng dán nguyên trạng |
| `docker compose config --environment` | Giá trị biến nguồn được Compose dùng cho nội suy | Có thể lộ secret từ host/CI |
| `cat /proc/1/environ` hoặc giải mã dữ liệu này | Biến môi trường của process; có thể chứa secret | Không đọc/in nguyên trạng để debug |
| `docker compose logs api` | Output ứng dụng; ứng dụng có thể vô tình log credential | Chỉ xem/chia sẻ trên kênh được bảo vệ; cần redaction |
| `set -x`, `env`/`printenv` trong CI | Lệnh/và toàn bộ environment có thể ghi vào job log | Tránh bật trace quanh secret; không dump environment |

**Thay bằng kiểm tra chỉ trả thông tin cần thiết**: `present/absent`, `non-empty/empty-or-missing`, exit code 0/1 hoặc trạng thái healthcheck. Những tín hiệu này vẫn có thể tiết lộ **sự tồn tại** của một secret, vì vậy chỉ chạy trên hệ thống bạn được phép điều tra và không đưa tên biến nhạy cảm vào báo cáo công khai nếu chính sách không cho phép.

### 3.1. Không nhầm Docker CLI với công cụ xem bí mật an toàn

Người dùng có quyền truy cập Docker Engine thường có quyền rất mạnh đối với container và host. Việc ẩn giá trị trên terminal **không thay thế** kiểm soát truy cập Docker socket, RBAC của CI, mã hóa secrets hay giới hạn quyền truy cập registry/log. Quy trình kiểm tra dưới đây là để **giảm mức tiết lộ ngoài ý muốn**, không phải cơ chế cách ly đối với người đã có quyền quản trị daemon.

### 3.2. Khi nào được in giá trị?

Chỉ in giá trị **được xác nhận là không nhạy cảm** — chẳng hạn `APP_MODE=development`, cổng hoặc feature flag công khai — trong phạm vi phù hợp. Ngay cả biến có tên như `URL` có thể chứa user/password hoặc access token trong query string; không đánh giá độ nhạy chỉ qua tên biến.

## 4. Kiểm tra biến có tồn tại mà không in nội dung

Các ví dụ dưới đây sử dụng `sh` có sẵn trong image Linux thông thường. Chúng chạy **bên trong container đang hoạt động**, không giả định `.env` của host chính là environment container.

### 4.1. Biến **có được đặt hay không?**

Đối với Bash trên host (Linux/macOS/WSL), chạy:

```bash
docker compose exec -T api sh -c 'if [ "${DB_PASSWORD+x}" = x ]; then echo "DB_PASSWORD: present"; else echo "DB_PASSWORD: absent"; fi'
```

Thay `api` bằng tên service được phép kiểm tra. Ví dụ không in `DB_PASSWORD`; nó chỉ in một trong hai trạng thái:

```text
DB_PASSWORD: present
```

hoặc:

```text
DB_PASSWORD: absent
```

Giải thích:

- `${DB_PASSWORD+x}` là cú pháp **shell POSIX bên trong container**. Khi biến đã tồn tại (kể cả chuỗi rỗng), biểu thức trả `x`; nếu chưa đặt, biểu thức trả chuỗi rỗng.
- Dấu nháy đơn của **shell trên host** bảo toàn ký tự `$` để script được `sh -c` xử lý trong container. Đây là một **lệnh CLI**, không phải nội dung trong `compose.yaml`, nên không có lớp nội suy Compose của tệp YAML.
- `-T` tắt pseudo-TTY để output gọn và dùng được trong CI.

Trên PowerShell, dấu nháy đơn cũng giữ nguyên ký tự `$` trong đoạn đối số trên. Trên `cmd.exe` của Windows, quy tắc quote khác; dùng PowerShell, Bash hoặc chuyển đoạn kiểm tra vào script trong image thay vì sao chép cú pháp nguyên xi.

### 4.2. Biến **không rỗng** hay rỗng/chưa đặt?

```bash
docker compose exec -T api sh -c 'if [ -n "${DB_PASSWORD:-}" ]; then echo "DB_PASSWORD: non-empty"; else echo "DB_PASSWORD: empty-or-absent"; fi'
```

`-n` kiểm tra chuỗi có ít nhất một ký tự, nhưng **không** in chuỗi ra output. Biểu thức `${DB_PASSWORD:-}` cho chuỗi rỗng khi biến chưa đặt hoặc đã đặt rỗng, vì vậy phép thử này chỉ phân biệt **khác rỗng** với **rỗng/không tồn tại**.

Nếu cần phân biệt cả ba trường hợp:

```bash
docker compose exec -T api sh -c '
  if [ "${DB_PASSWORD+x}" != x ]; then
    echo "DB_PASSWORD: absent"
  elif [ -z "${DB_PASSWORD}" ]; then
    echo "DB_PASSWORD: present-but-empty"
  else
    echo "DB_PASSWORD: present-and-non-empty"
  fi
'
```

Không dùng `echo "$DB_PASSWORD"`, `printf "%s" "$DB_PASSWORD"` hoặc `set` để “xác nhận lại giá trị” sau phép thử: việc in nội dung chính là điều cần tránh.

### 4.3. Dùng exit code thay vì tên hoặc trạng thái trong log

Trong CI, đôi khi chỉ cần kết quả pass/fail. Ví dụ kiểm tra biến khác rỗng:

```bash
docker compose exec -T api sh -c 'test -n "${DB_PASSWORD:-}"'
```

Lệnh trả exit code **0** khi biến có nội dung, **1** khi rỗng hoặc không tồn tại (cũng có thể có mã lỗi khác nếu không thể `exec`). Không có output giá trị secret. Nếu pipeline dùng `set -e`, exit code 1 có thể dừng job: đó là hành vi dự kiến khi biến là bắt buộc.

Nếu cần xác định **chỉ tồn tại**:

```bash
docker compose exec -T api sh -c 'test "${DB_PASSWORD+x}" = x'
```

Hãy kiểm tra **trạng thái container trước** để không nhầm lệnh `exec` thất bại với biến absent. Chẳng hạn:

```bash
docker compose ps -a
```

Nếu service đã dừng hoặc image không chứa `sh`, cần xử lý lỗi chạy command chứ không kết luận secret thiếu.

### 4.4. Giới hạn của phép thử

Kiểm tra `present`/`non-empty` không chứng minh secret **đúng giá trị, còn hiệu lực hay có quyền đối với tài nguyên bên ngoài**. Một token hết hạn vẫn là chuỗi non-empty. Khi cần xác minh ứng dụng có kết nối thành công, ưu tiên phép thử chức năng (ví dụ healthcheck xác thực DB connection) và chỉ ghi trạng thái **thành công/thất bại**, không ghi credential hoặc thông báo lỗi chứa thông tin nhạy cảm.

## 5. Biến thực tế đến từ đâu?

### 5.1. `environment` trong Compose

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: "development"
      RETRY_LIMIT: "3"
      OPTIONAL_FLAG: ""
    command: ["sleep", "3600"]
```

Các khóa dưới `environment` được truyền vào environment của container khi Docker tạo container. `OPTIONAL_FLAG` có tồn tại nhưng rỗng. Nên đặt giá trị chuỗi trong dấu nháy khi dễ bị YAML hiểu thành boolean/số.

### 5.2. `env_file` của service

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "development"
    command: ["sleep", "3600"]
```

Tệp `runtime.env` cấp biến **cho container**. Nó khác với `.env` mà CLI Compose dùng để nội suy `${VAR}`, và cũng khác tham số CLI `--env-file`. Nếu một biến có ở cả `env_file` lẫn `environment`, `environment` thường có ưu tiên hơn. Biến trùng tên từ `ENV` trong image có ưu tiên thấp hơn những cấu hình runtime tường minh của Compose.

**Chú ý:** Tệp `env_file` có thể chứa dữ liệu nhạy cảm ở dạng plaintext. Không commit nó vào Git công khai hoặc in toàn bộ file trong log. Nếu ứng dụng hỗ trợ secret file, dùng Compose secrets hoặc secret store thích hợp thay cho environment chứa mật khẩu.

### 5.3. `.env`/`--env-file` cho nội suy Compose

Ví dụ:

```dotenv
# .env
APP_MODE=staging
```

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

Compose lấy giá trị `APP_MODE` từ nguồn nội suy, sau đó đặt vào `environment.APP_MODE`. Nếu tệp `.env` có `DB_PASSWORD` mà service **không tham chiếu hoặc truyền** biến đó qua cơ chế runtime, container **không tự nhận** `DB_PASSWORD` chỉ vì file tồn tại trên host.

### 5.4. `ENV` của image và override lúc chạy

Dockerfile có thể khai báo `ENV APP_MODE=default`. Container nhận mặc định này nếu không bị runtime config ghi đè. Còn:

```bash
docker compose run --rm -e APP_MODE=one-off api printenv APP_MODE
```

minh họa cách đặt biến cho **container one-off**. Lệnh `printenv` ở đây chỉ được dùng cho giá trị `one-off` không nhạy cảm. Nó không sửa container API hiện tại của service.

Tương tự, `docker compose exec -e APP_MODE=diagnostic api ...` truyền biến cho **process exec** mới, không thay environment của PID 1. Không dùng `-e SECRET=value` với secret thật trong câu lệnh nếu thông tin đó có thể xuất hiện trong shell history, danh sách process hoặc log.

## 6. Container đang chạy có thể chứa cấu hình cũ

Giả sử bạn sửa `APP_MODE` hoặc tệp `runtime.env`, rồi chạy:

```bash
docker compose config --quiet
docker compose config
```

`docker compose config` có thể hiển thị **mô hình Compose mới**, nhưng container đang chạy được tạo **trước** khi bạn sửa file. `docker compose exec` vào container cũ vẫn dùng môi trường/cấu hình container hiện tại, không tự cập nhật chỉ vì YAML đổi.

Để áp dụng thay đổi môi trường cho service, thường cần **recreate** container bằng:

```bash
docker compose up -d api
```

Compose có thể recreate khi nhận thấy cấu hình hoặc image thay đổi. Nếu cần một lần recreate có chủ đích trong môi trường thử nghiệm, có thể dùng `docker compose up -d --force-recreate api` sau khi xem xét tác động. Không mặc định `docker compose restart api` sẽ áp dụng giá trị mới của `environment`/`env_file`.

**Cẩn trọng:** Việc recreate service có thể làm gián đoạn request/worker và làm mất dữ liệu trong writable layer không được mount. Trong stack database, cần bảo đảm volume/bind mount đúng và hiểu cách ứng dụng dừng sạch trước khi thao tác.

### 6.1. `exec` không nhất thiết mô tả toàn bộ môi trường của PID 1

Mỗi process có environment riêng. `docker compose exec` mở process mới dựa trên cấu hình môi trường container, cộng các override do `exec -e` cấp. Nếu ứng dụng PID 1 thay đổi trạng thái riêng của nó sau khởi động, process `exec` không nhất thiết kế thừa được những sửa đổi đó. Vì vậy, phép thử hiện diện qua `exec` hữu ích để xác nhận **cấu hình environment được cấp cho container**, nhưng chưa đủ để chứng minh mọi thư viện trong ứng dụng thật đang sử dụng một giá trị cụ thể.

Không khuyến khích đọc `/proc/1/environ` nguyên trạng để “so với PID 1”: dữ liệu đó có thể chứa credential; hơn nữa nội dung environment mà hệ điều hành phơi bày theo cách này có những giới hạn khi process tự sửa môi trường.

## 7. Bí mật dạng file: kiểm tra mount mà không đọc nội dung

Biến environment không phải cách duy nhất ứng dụng nhận secret. Docker Compose có cơ chế **secrets** để cấp thông tin nhạy cảm cho container dưới dạng file.

Ví dụ minh họa (không dùng secret thật trong tài liệu):

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    secrets:
      - api_key

secrets:
  api_key:
    file: ./api-key.txt
```

Khi chạy Compose trên Linux container, secret có tên `api_key` thường được mount tại `/run/secrets/api_key`, trừ khi cấu hình target khác. **Không tự động** tạo biến môi trường `API_KEY`. Ứng dụng cần biết cách đọc file đó, chẳng hạn qua tham số `--secret-file` hoặc một biến không nhạy cảm như `API_KEY_FILE=/run/secrets/api_key` nếu image hỗ trợ.

### 7.1. Kiểm tra file tồn tại, đọc được và có nội dung

```bash
docker compose exec -T api sh -c '
  if [ ! -e /run/secrets/api_key ]; then
    echo "api_key: missing"
  elif [ ! -r /run/secrets/api_key ]; then
    echo "api_key: not-readable"
  elif [ ! -s /run/secrets/api_key ]; then
    echo "api_key: empty"
  else
    echo "api_key: present-readable-nonempty"
  fi
'
```

Lệnh chỉ trả **trạng thái**, không `cat`, không `head` và không đưa secret vào shell history. `-e` kiểm tra đường dẫn tồn tại, `-r` kiểm tra khả năng đọc từ user đang chạy lệnh, `-s` kiểm tra file có kích thước lớn hơn 0. Không phải mọi shell và môi trường đều giống nhau; ví dụ giả định container có `/bin/sh` hỗ trợ các phép thử này.

**Giới hạn:** User thực thi lệnh `exec` có thể khác user của ứng dụng, vì vậy trạng thái `readable` của process debug không bảo đảm ứng dụng có quyền đọc. Nếu cần chẩn đoán permission, xác định user của process ứng dụng và thực hiện phép thử theo quyền tương ứng, không tùy tiện dùng root để làm “thành công” một phép kiểm tra. Docker Compose ở chế độ local cũng có những khác biệt về cách mount secret từ file so với cơ chế quản lý secret của nền tảng orchestration.

### 7.2. Không dùng command debug làm rò đường dẫn và secret

Đường dẫn `/run/secrets/api_key` trong bài chỉ là **tên minh họa**. Trong một tổ chức, tên secret hoặc cấu trúc mount cũng có thể là thông tin cần giới hạn truy cập. Tránh in danh sách toàn bộ file trong `/run/secrets` lên ticket công khai; chỉ báo trạng thái của đúng secret đã được phép kiểm tra.

## 8. Bài thực hành an toàn: biến present, empty và absent

Bài lab dưới đây chỉ dùng **giá trị giả, không phải credential thật**. Bạn sẽ tạo một container Alpine, kiểm tra trạng thái biến và thay cấu hình để thấy sự khác nhau giữa cấu hình mới với container cũ.

### 8.1. Chuẩn bị các file ví dụ

Tạo thư mục riêng `compose-safe-env-lab` với cấu trúc:

```text
compose-safe-env-lab/
  compose.yaml
  runtime.env
```

Tệp `runtime.env`:

```dotenv
LAB_FAKE_SECRET=training-placeholder-only
LAB_FROM_ENV_FILE=yes
```

Giá trị `training-placeholder-only` cố ý là text vô hại, **không sử dụng token/mật khẩu thật**. Trong môi trường sản xuất, không lưu credential trong ví dụ hoặc source control.

Tệp `compose.yaml`:

```yaml
name: compose-safe-env-lab

services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "development"
      LAB_EMPTY: ""
      LAB_DISABLED: "false"
    healthcheck:
      test: ["CMD-SHELL", "test -d /tmp"]
      interval: 10s
      timeout: 3s
      retries: 3
```

Giải thích:

- `LAB_FAKE_SECRET` và `LAB_FROM_ENV_FILE` đến từ `env_file` của service.
- `APP_MODE`, `LAB_EMPTY` và `LAB_DISABLED` đến từ `environment`.
- `LAB_EMPTY` tồn tại nhưng là chuỗi rỗng; `LAB_NOT_DEFINED` cố ý **không được khai báo**.
- Healthcheck chỉ xác nhận thư mục `/tmp` tồn tại, không phải readiness của một API thật.
- Lệnh `sleep 3600` giữ container chạy để thực hành `exec`.

### 8.2. Khởi động và kiểm tra chỉ biến công khai

```bash
docker compose config --quiet
docker compose up -d app
docker compose ps
docker compose exec -T app printenv APP_MODE
```

`printenv APP_MODE` trong bài lab dự kiến trả `development`. Đây là **giá trị công khai** nên việc in để so sánh là phù hợp. Không thay `APP_MODE` bằng một biến mật khẩu thật khi sao chép lệnh.

### 8.3. Kiểm tra có/không có biến mà không in giá trị

```bash
docker compose exec -T app sh -c 'test "${LAB_FAKE_SECRET+x}" = x && echo "LAB_FAKE_SECRET: present"'
docker compose exec -T app sh -c 'test -n "${LAB_FAKE_SECRET:-}" && echo "LAB_FAKE_SECRET: non-empty"'
docker compose exec -T app sh -c 'test "${LAB_EMPTY+x}" = x && echo "LAB_EMPTY: present"'
docker compose exec -T app sh -c 'test -z "${LAB_EMPTY:-}" && echo "LAB_EMPTY: empty"'
docker compose exec -T app sh -c 'test "${LAB_NOT_DEFINED+x}" != x && echo "LAB_NOT_DEFINED: absent"'
```

Kỳ vọng tất cả năm lệnh đều in đúng **trạng thái** ở cuối dòng, không in `training-placeholder-only`. Nếu cần lấy exit code của một điều kiện, dùng riêng `test ...` mà không kèm `echo`.

### 8.4. Chứng minh container cũ chưa tự nhận biến mới

Đổi trong `runtime.env` từ:

```dotenv
LAB_FROM_ENV_FILE=yes
```

thành:

```dotenv
LAB_FROM_ENV_FILE=updated
```

Không chạy lại `up` ngay. Nếu bạn dùng:

```bash
docker compose exec -T app printenv LAB_FROM_ENV_FILE
```

container **đang chạy** thường vẫn in `yes`, vì biến được xác lập tại thời điểm container được tạo. Giá trị này không nhạy cảm nên được phép in trong bài lab.

Sau đó recreate service:

```bash
docker compose up -d --force-recreate app
docker compose exec -T app printenv LAB_FROM_ENV_FILE
```

Kết quả mới dự kiến là `updated`. Trên project thực, không dùng `--force-recreate` bừa bãi vì có thể gây gián đoạn hoặc ảnh hưởng dữ liệu không được mount.

### 8.5. Dọn tài nguyên

```bash
docker compose down
```

Lệnh này dừng/xóa container và network thuộc project lab; image có thể được cache. Bài lab không tạo named volume. Với stack chứa PostgreSQL và dữ liệu bền vững, không tự động thêm `--volumes` vào lệnh dọn dẹp.

## 9. Đọc log và dùng healthcheck mà không rò thông tin

### 9.1. Healthcheck chỉ nên trả trạng thái nghiệp vụ tối thiểu

Ứng dụng thực có thể kiểm tra kết nối database, queue hoặc dịch vụ phụ thuộc. Healthcheck nên dùng biến/secret **mà không in** chúng, trả exit code 0 khi thành công và khác 0 khi thất bại.

Ví dụ minh họa chỉ kiểm tra một biến bắt buộc có giá trị:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      REQUIRED_SETTING: "configured"
    command: ["sleep", "3600"]
    healthcheck:
      test: ["CMD-SHELL", "test -n \"$$REQUIRED_SETTING\""]
      interval: 10s
      timeout: 3s
      retries: 3
```

`$$REQUIRED_SETTING` rất quan trọng: trong giá trị `compose.yaml`, `$$` giữ ký tự `$` để **shell trong container** mở rộng biến, thay vì Compose nội suy từ shell trên host. Lệnh `test` tự nó không in giá trị. **Tuy nhiên** tình trạng healthy ở ví dụ chỉ có nghĩa biến không rỗng; nó không chứng minh kết nối thực hoặc token hợp lệ.

Với healthcheck dùng thông tin xác thực, tránh cấu hình command chứa literal credential hoặc lệnh có thể in header, response body hay thông tin truy cập. Output healthcheck lỗi có thể được lưu trong metadata kiểm tra trạng thái và được người có quyền inspect nhìn thấy.

### 9.2. Log ứng dụng có thể chứa secret ngoài ý muốn

`docker compose logs` có thể trả thông tin do chính ứng dụng ghi ra. Nếu ứng dụng in URL chứa mật khẩu, toàn bộ environment hoặc exception có chứa token, log đã trở thành dữ liệu nhạy cảm. Do đó:

- Không tự động dán log nguyên trạng vào issue công khai.
- Giới hạn quyền truy cập log, cấu hình masking/redaction ở nguồn và trong hệ thống thu thập log.
- Khi báo lỗi, ưu tiên mô tả loại lỗi, thời điểm, mã trạng thái, tên service và bước kiểm tra thay vì sao chép credential.
- Nếu từng nghi secret đã bị log/push lên registry, thực hiện quy trình xử lý sự cố và rotate credential, không chỉ xóa dòng log mới.

## 10. Những lầm tưởng và tình huống hay gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra an toàn |
|---|---|---|
| `docker compose config` có biến nhưng container báo thiếu | Container cũ, biến chỉ dùng cho nội suy hoặc cấu hình runtime chưa cấp biến | Kiểm tra đúng service, `environment`/`env_file` và phép thử `present` trong container |
| `.env` có `DB_PASSWORD` nhưng `exec` báo absent | `.env` chủ yếu cấp giá trị cho nội suy, không tự động inject mọi biến | Kiểm tra service có `environment: DB_PASSWORD: "${DB_PASSWORD}"` hay cơ chế runtime thích hợp chưa; tránh in giá trị |
| Biến `LAB_EMPTY` được báo present nhưng non-empty fail | Biến tồn tại với chuỗi rỗng | Phân biệt `${VAR+x}` và `-n "${VAR:-}"` |
| `exec -T api sh -c ...` báo service không chạy | Container PID 1 đã thoát, service chưa `up` hoặc đang restart | `docker compose ps -a`, xem log theo kênh bảo mật |
| `sh: not found` | Image tối giản không có shell | Dùng binary/healthcheck có sẵn hoặc công cụ debug phù hợp, không ép cài shell tùy tiện lên production |
| Sau đổi `runtime.env`, `exec` vẫn thấy cấu hình cũ | Container chưa recreate | `docker compose up -d` phù hợp; kiểm tra sau recreate |
| Secret file tồn tại nhưng ứng dụng báo permission denied | User app khác user debug; quyền mount không đúng | Thử quyền đọc bằng user ứng dụng, không mở file |
| `printenv APP_MODE` khác giá trị app thật dùng | Ứng dụng có thể thay trạng thái riêng hoặc đọc nguồn cấu hình khác | Kiểm tra logic ứng dụng, tham số khởi động và cơ chế cấu hình, không suy từ một process debug |
| CI bị rò token qua log | Dump environment, `docker compose config --environment` hoặc shell trace | Dừng dump, redaction, đánh giá và rotate credential |
| Healthcheck healthy nhưng DB login thất bại | Phép thử chỉ nhìn thấy biến hoặc kiểm tra TCP, chưa chứng minh xác thực | Dùng healthcheck phù hợp chức năng mà không in secret |
| Biến tồn tại nhưng sai credential | Chuỗi khác rỗng không đồng nghĩa token hợp lệ | Kiểm chứng quyền/đăng nhập bằng thao tác ứng dụng chỉ trả mã trạng thái |

### 10.1. Sơ đồ quyết định ngắn

```text
Ứng dụng báo thiếu/sai cấu hình?
   |
   +-- Container có đang chạy? -- Không --> ps -a / logs, xử lý lỗi khởi động
   |
   +-- Có --> Biến được cấp bằng environment hay secret file?
                |
                +-- Environment --> kiểm tra present / empty / non-empty
                |                      |
                |                      +-- Thiếu --> kiểm tra env_file,
                |                      |              environment, nguồn nội suy,
                |                      |              thời điểm recreate
                |                      |
                |                      +-- Có --> kiểm tra ứng dụng, quyền truy cập,
                |                                     endpoint/credential có hiệu lực
                |
                +-- Secret file --> kiểm tra path/permission/non-empty
                                      |
                                      +-- Hợp lệ ở mức file --> kiểm tra
                                          app có được cấu hình đọc file đó không
```

## 11. Kiểm tra bảo mật trước khi ghi log hoặc chia sẻ kết quả

- [ ] Tôi biết chính xác **service/project/context** và container đang chạy mà mình được phép kiểm tra.
- [ ] Tôi chỉ cần trạng thái `present`/`absent`/`non-empty` hoặc exit code, không cần đọc giá trị secret.
- [ ] Tôi không chạy `env`, `printenv SECRET`, `docker inspect` nguyên trạng hoặc `docker compose config --environment` rồi công khai output.
- [ ] Tôi đã phân biệt `.env` của nội suy, `env_file` của service, `environment` và `ENV` trong image.
- [ ] Nếu biến mới được thêm hoặc tệp env đã đổi, tôi biết container có cần recreate hay không.
- [ ] Tôi không nhầm environment của process `exec` với mọi thay đổi riêng của PID 1.
- [ ] Nếu secret là file, tôi chỉ kiểm tra file tồn tại/đọc được/có nội dung, theo quyền thích hợp; không `cat` file.
- [ ] Healthcheck không in credential và không nhúng literal token vào command.
- [ ] Script CI không dump toàn bộ environment, không bật shell trace quanh secrets và không để giá trị lọt vào artifact.
- [ ] Nếu secret đã lộ qua log/ảnh chụp/issue/image, tôi xử lý thu hồi hoặc rotate theo quy trình an ninh.

**Câu hỏi tự kiểm tra**

1. Vì sao `docker compose exec api env` là cách kiểm tra nhiều rủi ro khi container chứa secrets?
2. `${VAR+x}` và `${VAR:-}` khác nhau thế nào nếu `VAR` tồn tại nhưng có giá trị rỗng?
3. Tại sao `.env` có mật khẩu chưa chắc làm container nhận biến mật khẩu?
4. Vì sao `docker compose config` hiển thị môi trường mới nhưng một phiên `exec` trong container đang chạy vẫn thấy giá trị cũ?
5. Tại sao `test -s /run/secrets/api_key` chưa chứng minh API key còn hiệu lực?
6. Khi kiểm tra file secret, vì sao user chạy `exec` cần phù hợp với user của ứng dụng?
7. Một lệnh `docker compose exec -e X=1 api ...` có đổi environment PID 1 không?
8. Khi nào nên kiểm tra healthcheck chức năng thay vì chỉ kiểm tra biến hiện diện?

## Tài liệu tham khảo chính thức

- [Compose file reference — environment và env_file](https://docs.docker.com/reference/compose-file/services/#environment)
- [Docker Compose — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Compose CLI — exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Compose file reference — Healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)

**Ghi nhớ:** Cần phân biệt **nguồn nội suy Compose**, **environment được cấp lúc tạo container**, **environment của process thực tế** và **secret file runtime**. Khi điều tra sự cố, ưu tiên kiểm tra bằng **trạng thái hoặc exit code**, không xuất toàn bộ biến môi trường hoặc giá trị credential. Sau khi xác nhận cấu hình được cấp đúng, mới kiểm tra hành vi ứng dụng và phụ thuộc với logging được bảo vệ.
