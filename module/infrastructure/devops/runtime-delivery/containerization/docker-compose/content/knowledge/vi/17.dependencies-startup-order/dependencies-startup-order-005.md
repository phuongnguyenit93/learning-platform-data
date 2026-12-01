# Dùng service_completed_successfully cho công việc khởi tạo một lần

> **Chương:** Phụ thuộc và thứ tự chạy  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Trong một stack Compose có API, PostgreSQL và worker, có những công việc **phải hoàn thành trước khi ứng dụng phục vụ request**: tạo schema, chạy database migration, nạp dữ liệu mẫu, thiết lập quyền truy cập hoặc tạo cấu trúc thư mục ban đầu. Những công việc này không phải server chạy liên tục. Chúng thường là **job khởi tạo một lần trong một lượt triển khai** (*one-shot initialization job*): thực hiện xong thì **thoát với mã 0** nếu thành công, hoặc **mã khác 0** nếu thất bại.

Nếu chỉ viết `depends_on: [db]`, Compose sắp xếp thứ tự tạo/khởi động container, nhưng không bắt buộc database đã sẵn sàng, càng không yêu cầu migration đã thành công. Để mô tả đúng hợp đồng phụ thuộc, Compose có điều kiện **`depends_on.<service>.condition: service_completed_successfully`**. Service phía sau chỉ được khởi động sau khi service job phụ thuộc **chạy xong thành công** trong quá trình Compose giải quyết chuỗi phụ thuộc.

Bài học này hướng dẫn sử dụng điều kiện đó một cách chính xác, kết hợp với `service_healthy` cho database, xử lý mã lỗi, vòng đời recreate và tính lặp lại an toàn. Một bài thực hành PostgreSQL tự chứa minh họa cả **luồng thành công** lẫn **luồng thất bại** mà không sử dụng dữ liệu hay credential thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `service_started`, `service_healthy` và `service_completed_successfully` theo **tín hiệu điều kiện** mà Compose chờ.
2. Thiết kế đồ thị `db → init → app`: database đạt healthcheck, job khởi tạo hoàn tất mã 0, rồi mới mở bước khởi chạy ứng dụng.
3. Viết job chỉ chạy một công việc hữu hạn, trả **exit code tin cậy**, không lặng lẽ bỏ qua lỗi SQL/shell.
4. Giải thích vì sao `service_completed_successfully` **không bảo đảm “exactly once”** trong mọi lần `up`, `down`, recreate, scale hoặc CI retry.
5. Kiểm tra trạng thái `exited (0)`/`exited (nonzero)`, logs, container IDs và dependency graph; biết cách thử lại sau khi job lỗi.
6. Lập kế hoạch idempotency, transaction/lock và rollback cho migration thực tế.
7. Tránh nhầm lẫn giữa `depends_on`, healthcheck, restart policy, `docker compose run --rm` và cơ chế orchestrator khác.

**Điều kiện chuẩn bị:** Docker Compose V2, Docker Engine hoặc Docker Desktop đang chạy và cho phép tải image Linux `postgres:16-alpine`:

```bash
docker compose version
docker version
```

Lệnh `docker compose version` xác nhận đang dùng Compose V2. Hãy kiểm tra hỗ trợ của bản Compose cụ thể với `docker compose config --quiet`; những phiên bản Compose/triển khai thay thế quá cũ có thể không hiểu điều kiện long syntax này.

## 2. Vấn đề: khởi động đúng thứ tự chưa đủ

Giả sử một API cần bảng `accounts` do migration tạo trước khi tiếp nhận request:

```text
Tình huống thiếu điều kiện:

db container được start -----> API start
         |
         +-- PostgreSQL còn khởi tạo dữ liệu/chưa accept TCP
         |
         +-- Chưa ai chạy migration tạo bảng accounts

Hệ quả: API có thể gặp lỗi kết nối hoặc "relation does not exist".
```

`depends_on` dạng danh sách ngắn chỉ nêu quan hệ thứ tự giữa các service:

```yaml
services:
  app:
    image: example/app:demo
    depends_on:
      - db
```

Compose đảm bảo container `db` được khởi động trước `app` trong luồng khởi động, **không** tự đợi PostgreSQL chấp nhận kết nối có xác thực hay schema đã được tạo. Đây là ví dụ giải thích cấu trúc, không phải stack có thể chạy vì image và service `db` chưa được khai báo đầy đủ.

Việc thêm một service migration với chỉ thứ tự ngắn cũng chưa giải quyết được vấn đề:

```yaml
services:
  app:
    image: example/app:demo
    depends_on:
      - init
```

`init` có thể mới được *start* và vẫn đang chạy SQL trong khi `app` đã khởi động. Điều mà ứng dụng thật cần là: **init đã kết thúc thành công**, không phải chỉ “init đã bắt đầu chạy”.

## 3. Ba điều kiện của depends_on long syntax

| Điều kiện | Compose chờ gì trước khi khởi động service phụ thuộc? | Trường hợp phù hợp |
|---|---|---|
| `service_started` | Service phụ thuộc đã được khởi động theo trình tự Compose; **không bảo đảm readiness** | Service không có tín hiệu readiness cần đợi, hoặc client có retry |
| `service_healthy` | Container của service phụ thuộc đạt trạng thái **healthy** theo `healthcheck` | Database/cache/message broker cần sẵn sàng cho kết nối |
| **`service_completed_successfully`** | Service phụ thuộc **chạy xong và exit code = 0** | Migration, bootstrap schema, seed/init job, job chuẩn bị dữ liệu |

Một đồ thị điển hình:

```text
               Docker Compose up
                      |
                      v
              +---------------+
              | db            |
              | long-running  |
              +---------------+
                      |
             service_healthy
                      |
                      v
              +---------------+
              | init          |
              | one-shot job  |
              +---------------+
                 |          |
            exit 0       exit != 0
                 |          |
                 v          v
       service_completed   phụ thuộc không
           successfully    đạt điều kiện
                 |          |
                 v          v
              +------+    app không được
              | app  |    mở gate khởi động
              +------+
```

Trong triển khai:

```yaml
services:
  init:
    depends_on:
      db:
        condition: service_healthy

  app:
    depends_on:
      init:
        condition: service_completed_successfully
```

Đây là **mô hình phụ thuộc**: `init` chỉ chạy khi `db` healthy, còn `app` chờ `init` hoàn tất thành công. Trong project thật, mỗi service còn cần image/build, command, environment, secrets, volume, network và healthcheck thích hợp.

### 3.1. `service_started` không thay thế readiness

Container có thể ở trạng thái `running` trong lúc ứng dụng bên trong vẫn chuẩn bị certificate, load config, chạy recovery hoặc khởi tạo listener. Một `depends_on` ngắn hoặc `condition: service_started` không chứng minh rằng nó đã sẵn sàng cho request.

### 3.2. `service_healthy` chờ tín hiệu từ healthcheck

Ví dụ cho PostgreSQL:

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
  interval: 3s
  timeout: 3s
  retries: 20
  start_period: 5s
```

Ở đây kiểm tra qua **TCP localhost của container database**, giúp tránh nhầm với một PostgreSQL tạm chỉ lắng nghe Unix socket trong một số giai đoạn khởi tạo image. `pg_isready` chủ yếu xác nhận server đang chấp nhận kết nối, **không bảo đảm mật khẩu có quyền đầy đủ, migration đã chạy hay schema tồn tại**. Job init vẫn phải thực hiện phép thử SQL có xác thực và tự xử lý lỗi.

### 3.3. `service_completed_successfully` là một “cổng kết thúc”, không phải healthcheck

Job init nên:

- Có **điểm bắt đầu và điểm kết thúc rõ ràng**.
- Hoàn tất tác vụ rồi **thoát 0**.
- Khi thất bại, **thoát khác 0**, không giữ process sống bằng `sleep infinity` để né lỗi.
- Không yêu cầu container job phải giữ trạng thái healthy mãi sau khi đã hoàn tất.

Một job được thiết kế như daemon chạy vô hạn **không phù hợp** với `service_completed_successfully` vì nó không có thời điểm thành công để mở gate.

## 4. Cách khai báo đúng long syntax

Ví dụ chỉ rõ hợp đồng khởi động:

```yaml
services:
  db:
    image: postgres:16-alpine
    # database env, volume, healthcheck...

  init:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    restart: "no"
    # command chạy SQL và kết thúc

  app:
    image: example/app:demo
    depends_on:
      db:
        condition: service_healthy
      init:
        condition: service_completed_successfully
```

**Giải thích các vị trí YAML:**

- `depends_on` nằm **trong service phụ thuộc**; ví dụ `app` phụ thuộc `init`, không phải viết ở `init` để chỉ app.
- `condition` nằm **bên dưới tên service dependency** (ở đây `init`), không phải là thuộc tính cùng cấp với `depends_on`.
- `restart: "no"` ở **cấp service `init`** là restart policy của container job. Nó không phải tùy chọn `depends_on.restart`.
- `service_completed_successfully` là một chuỗi điều kiện của Compose Specification, không phải health status `healthy`/`unhealthy`.
- Không đưa job init vào vòng lặp chờ vô hạn; nếu backend lỗi, job nên trả mã thất bại để người vận hành phát hiện.

### 4.1. Hai thuộc tính khác dễ bị nhầm

Compose long syntax còn có các thuộc tính như:

```yaml
services:
  app:
    depends_on:
      db:
        condition: service_healthy
        restart: true
        required: true
```

**`depends_on.<name>.restart: true`** đề cập tới việc Compose chủ động restart dependent sau một số thao tác Compose cập nhật/restart dependency theo thiết kế hỗ trợ; nó **không có nghĩa** “bất cứ khi nào database crash và tự khởi động lại, Compose sẽ restart app”. Đây cũng **không** phải restart policy của job.

**`required: false`** cho phép đánh dấu dependency không bắt buộc ở phiên bản Compose hỗ trợ, thường dành cho optional service. **Không sử dụng nó cho job migration mà app bắt buộc phải chờ**, vì sẽ phá ý nghĩa gate. `required: true` là mặc định cho dependency bắt buộc.

Một số khóa long syntax được bổ sung ở các phiên bản Compose V2 khác nhau; nếu team dùng nhiều môi trường, hãy chốt phiên bản CLI đã kiểm tra và tránh suy diễn từ một bản Compose cũ.

## 5. “Một lần” nghĩa là gì? Không phải exactly-once

Cụm “công việc khởi tạo một lần” thường được hiểu là **process kết thúc sau khi thực thi tác vụ**, thay vì chạy suốt vòng đời ứng dụng. Nó **không mặc nhiên** có nghĩa:

- Chỉ chạy một lần duy nhất trong lịch sử database.
- Chỉ chạy một lần trên mọi máy, mọi project name hoặc CI job.
- Không chạy lại sau khi container bị xóa, recreate hoặc image/config thay đổi.
- Compose tự giữ một sổ cái “migration version này đã chạy” trong PostgreSQL.
- Hai deployment độc lập cùng trỏ tới một DB sẽ được khóa tự động để không đụng nhau.

Các tình huống khiến job có thể thực thi lại:

| Tình huống | Tác động cần dự đoán |
|---|---|
| Khởi tạo một Compose project mới | Job container mới được tạo và có thể chạy |
| `docker compose down` rồi `up` | Các container đã bị xóa; job có thể chạy lại dù named volume DB còn |
| `up --force-recreate` hoặc thay image/config job | Job container có thể bị tạo lại và command thực thi lại |
| Xóa container job thủ công rồi chạy Compose | Không còn trạng thái thành công của container cũ để dựa vào |
| CI retry hoặc runner khác chạy cùng project/backend | Có thể có các lần chạy job độc lập |
| Người vận hành gọi `docker compose run --rm init` | Tạo **one-off container** riêng; không phải cam kết job trong dependency graph chỉ chạy một lần |

**Chốt nguyên tắc:** Hãy thiết kế init job theo **ít nhất một lần có thể thực thi** (*at-least-once possible*) và **idempotent** khi có thể: chạy lặp lại không tạo kết quả sai, trùng dữ liệu hoặc phá schema.

### 5.1. Ví dụ idempotent ở mức đơn giản

```sql
CREATE TABLE IF NOT EXISTS bootstrap_marker (
  id integer PRIMARY KEY,
  label text NOT NULL
);

INSERT INTO bootstrap_marker (id, label)
VALUES (1, 'ready')
ON CONFLICT (id)
DO UPDATE SET label = EXCLUDED.label;
```

Chạy hai lần vẫn có **một dòng với `id = 1`** và giá trị mong muốn. Ví dụ này phù hợp lab, nhưng **không thay thế** hệ thống migration versioning của một ứng dụng thật.

### 5.2. Vì sao migration thật cần thêm cơ chế bảo vệ?

Migration có thể gồm nhiều bước thay đổi schema/dữ liệu và tác động giữa các phiên bản ứng dụng. Một migration “CREATE TABLE IF NOT EXISTS” có thể che giấu chuyện bảng tồn tại nhưng có cấu trúc sai. Trong production:

- Sử dụng công cụ migration có **schema history/version ledger** (tùy công nghệ).
- Dùng **transaction** khi thao tác hỗ trợ; với bước không giao dịch được, thiết kế khả năng hồi phục khi fail giữa chừng.
- Bảo vệ việc chạy đồng thời bằng **migration lock/advisory lock** hoặc cơ chế điều phối được kiểm chứng.
- Quy hoạch thứ tự **schema migration → application rollout → data backfill** theo tính tương thích tiến/lùi.
- Backup, thử restore và có kế hoạch rollback khi thay đổi dữ liệu phá vỡ tương thích.

Compose không tự tạo database transaction hay distributed lock chỉ vì bạn khai báo `service_completed_successfully`.

## 6. Exit code là hợp đồng quan trọng nhất của init job

Compose dựa vào việc container job **kết thúc với mã thoát 0**. Một script ghi `echo "migration failed"` rồi vẫn `exit 0` sẽ khiến Compose hiểu sai là init thành công.

### 6.1. Mẫu shell script nên dùng

```sh
#!/bin/sh
set -eu

# Làm việc thật: kiểm tra kết nối, chạy migration có kiểm soát.
run_migrations

# Nếu run_migrations thất bại và trả mã khác 0,
# set -e giúp script kết thúc thay vì tiếp tục.
echo "INITIALIZATION_SUCCEEDED"
```

Đây là **mẫu diễn giải**, hàm `run_migrations` phải có thật trong image/script khi triển khai. Trong nhiều shell, `set -e` có ngoại lệ ở các vị trí như điều kiện `if`, `&&`/`||` và pipeline; không xem nó là cơ chế chống nuốt lỗi tuyệt đối.

### 6.2. PostgreSQL psql phải trả lỗi khi SQL thất bại

`psql` có tùy chọn `-v ON_ERROR_STOP=1`:

```bash
psql -h db -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "CREATE TABLE IF NOT EXISTS bootstrap_marker (id integer PRIMARY KEY, label text NOT NULL)"
```

Khi SQL lỗi, tùy chọn giúp `psql` dừng và trả trạng thái lỗi theo cơ chế của client. Nếu chỉ log lỗi mà script chạy tiếp và command cuối thành công, shell có thể trả `0` dù migration đã hỏng.

Không thực hiện những kiểu sau khi muốn gate thất bại chính xác:

```sh
# Ví dụ SAI về mặt kiểm soát lỗi; không dùng cho migration thật:
psql -h db -U lab -d labdb -c "INVALID SQL" || true
echo "done"
```

`|| true` biến lỗi SQL thành thành công của biểu thức, khiến process dễ thoát mã 0. Tương tự, một command `; echo done` có thể che mã lỗi trước đó nếu script không xử lý đúng.

### 6.3. Không giấu lỗi bằng retry vô hạn

Một init job có thể retry kết nối một số lần theo thời gian giới hạn, nhưng nếu backend không bao giờ sẵn sàng, job nên **kết thúc khác 0** và báo nguyên nhân đủ để chẩn đoán. Để job ngủ vô hạn hoặc restart vô hạn khiến `service_completed_successfully` không bao giờ mở gate, đồng thời làm automation/CI không có điểm dừng hữu ích.

## 7. Bài thực hành: db healthy → init exit 0 → app start

Lab dùng **ba service** trong một `compose.yaml` và một **named volume**. Không cần cài PostgreSQL trên máy host. Database và client đều là các container thuộc Compose project.

Mục tiêu quan sát:

1. PostgreSQL phải **healthy** trước khi `init` được chạy.
2. `init` tạo bảng đánh dấu và **kết thúc mã 0**.
3. `app` chỉ bắt đầu khi điều kiện `service_completed_successfully` của `init` đã đạt, rồi tự kiểm tra bảng.
4. Nếu cố ý làm `init` trả mã 17, `app` **không được mở gate** trong lượt khởi động đó.

Tất cả tên và mật khẩu trong lab đều là **dữ liệu giả dùng cho học tập**. Không dùng chúng trong môi trường có dữ liệu thật.

### 7.1. Cấu trúc thư mục

Tạo thư mục riêng:

```text
compose-one-shot-init-lab/
  compose.yaml
```

Các dữ liệu PostgreSQL của lab sẽ nằm trên named volume `db_data` do Compose quản lý. Không cần file migration bên ngoài vì SQL nhỏ được nhúng trực tiếp trong command của service init.

### 7.2. Tạo `compose.yaml`

```yaml
name: compose-one-shot-init-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-not-a-real-secret
      POSTGRES_DB: labdb
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 5s

  init:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    restart: "no"
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
      LAB_INIT_FAIL: "${LAB_INIT_FAIL:-false}"
    command:
      - /bin/sh
      - -ec
      - |
        if [ "$$LAB_INIT_FAIL" = "true" ]; then
          echo "SIMULATED_INIT_FAILURE" >&2
          exit 17
        fi

        psql -h db -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "CREATE TABLE IF NOT EXISTS bootstrap_marker (id integer PRIMARY KEY, label text NOT NULL)" \
          -c "INSERT INTO bootstrap_marker (id, label) VALUES (1, 'ready') ON CONFLICT (id) DO UPDATE SET label = EXCLUDED.label"

        echo "INIT_SUCCEEDED"

  app:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
      init:
        condition: service_completed_successfully
    environment:
      PGPASSWORD: lab-only-not-a-real-secret
    command:
      - /bin/sh
      - -ec
      - |
        psql -h db -U lab -d labdb -v ON_ERROR_STOP=1 -At \
          -c "SELECT label FROM bootstrap_marker WHERE id = 1" \
          | grep -qx "ready"
        echo "APP_STARTED_AFTER_INIT"
        sleep 3600

volumes:
  db_data: {}
```

**Vai trò của từng service:**

| Service | Loại workload | Điều kiện cần chờ | Kết quả dự kiến |
|---|---|---|---|
| `db` | PostgreSQL long-running | Không phụ thuộc service nào | Sẵn sàng qua TCP healthcheck |
| `init` | Job one-shot | `db: service_healthy` | Tạo/cập nhật bảng, in `INIT_SUCCEEDED` rồi **exited (0)** |
| `app` | Ứng dụng mô phỏng long-running | `db: service_healthy` và `init: service_completed_successfully` | Kiểm tra marker bằng SQL, in `APP_STARTED_AFTER_INIT` rồi tiếp tục `sleep` |

**Vì sao dùng cùng image PostgreSQL cho `db`, `init` và `app`?** Image `postgres:16-alpine` chứa công cụ `psql` để minh họa một dependency graph tự chứa, không cần viết Dockerfile hay cài thêm package. Trong dự án thật, image ứng dụng sẽ là image riêng và job migration có thể dùng cùng image release của ứng dụng để tránh lệch version.

**Vì sao `db` có volume?** PostgreSQL vẫn giữ dữ liệu qua recreate container trong phạm vi cùng Compose project. Điều đó giúp kiểm tra việc job có thể chạy lại trên dữ liệu đã có. Đừng dùng `down -v` khi chưa chắc muốn xóa volume.

**Vì sao escape `$$LAB_INIT_FAIL`?** Trong giá trị `compose.yaml`, `$$` yêu cầu Compose giữ lại `$` để **shell trong container** xử lý `$LAB_INIT_FAIL`. Nếu viết `$LAB_INIT_FAIL` trực tiếp trong command YAML, Compose có thể nội suy từ môi trường **host**, khiến bài thử kiểm tra nhầm tầng.

**Vì sao dùng `restart: "no"`?** Job cần kết thúc và để lại exit code. Tránh restart tự động liên tục làm bạn không xác định được thất bại. Đây là chính sách restart của container init, không phải một lệnh bảo đảm exactly-once.

### 7.3. Kiểm tra cấu hình trước khi chạy

Trong thư mục bài lab:

```bash
docker compose config --quiet
docker compose config
```

`config --quiet` phát hiện lỗi mô hình và YAML. `config` hiển thị mô hình sau nội suy để bạn kiểm tra các điều kiện `service_healthy`, `service_completed_successfully` và giá trị `LAB_INIT_FAIL`.

**Chú ý:** Bài lab cố ý dùng mật khẩu giả hiển thị trong YAML. Với stack thật, `docker compose config` có thể phơi lộ bí mật từ `environment`, `env_file` hoặc nguồn nội suy; không đăng output nguyên trạng lên ticket/log công khai.

Nếu Compose báo không hỗ trợ `service_completed_successfully`, hãy kiểm tra `docker compose version` và phiên bản Compose V2 phù hợp, không xóa điều kiện để “cho chạy qua” vì như vậy bạn sẽ mất hợp đồng chờ migration thành công.

### 7.4. Khởi động toàn bộ stack

```bash
docker compose up -d
docker compose ps -a
docker compose logs --no-color db init app
```

Lần đầu có thể cần Docker tải image và PostgreSQL khởi tạo database trong named volume. Compose sẽ xử lý graph phụ thuộc theo thứ tự:

1. Tạo/khởi động `db`.
2. Đợi healthcheck `db` chuyển thành `healthy`.
3. Chạy `init`. Nếu SQL thành công, init in `INIT_SUCCEEDED` và **kết thúc mã 0**.
4. Khi điều kiện hoàn tất thành công được đáp ứng, khởi động `app`. App đọc bảng và in `APP_STARTED_AFTER_INIT`.

Lệnh `docker compose ps -a` có thể cho thấy:

```text
db    running (healthy)
init  exited (0)
app   running
```

Đây là **mô tả trạng thái mong đợi**, không phải output Docker đầy đủ; tên container, thời điểm và cách hiển thị phụ thuộc phiên bản Compose.

### 7.5. Kiểm chứng init đã hoàn thành và app thấy dữ liệu

```bash
docker compose logs --no-color init
docker compose logs --no-color app
docker compose ps -a init app
```

Kiểm tra hai mốc:

- `init` có `INIT_SUCCEEDED`, kết thúc với **exit code 0**.
- `app` có `APP_STARTED_AFTER_INIT`, nghĩa là trong bài lab nó đã đọc marker thành công.

Có thể truy vấn database từ chính container `db` qua công cụ `psql`:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -c "SELECT id, label FROM bootstrap_marker"
```

Kỳ vọng bảng chỉ có một dòng:

```text
 id | label
----+-------
  1 | ready
```

Trong lab, truy vấn qua socket của container `db` sử dụng cơ chế xác thực local mà image PostgreSQL thiết lập. Với triển khai thật, phải kiểm tra phương thức xác thực và quyền truy vấn của môi trường cụ thể, không coi cách truy vấn này là phương án bảo mật chung.

### 7.6. Thử thực thi lại và kiểm chứng idempotency

Trong một project lab không chứa dữ liệu thật, hãy dừng/xóa container nhưng **giữ named volume**:

```bash
docker compose down
docker compose up -d
docker compose ps -a
docker compose exec -T db psql -U lab -d labdb \
  -c "SELECT count(*) FROM bootstrap_marker"
```

Kết quả `count(*)` vẫn phải là `1`. Đó là nhờ SQL `ON CONFLICT` và `CREATE TABLE IF NOT EXISTS` trong job demo, **không phải vì Compose bảo đảm chỉ chạy một lần vĩnh viễn**.

Lưu ý: `docker compose down` mặc định giữ **named volume** `db_data`. Nếu bạn dùng `down -v`, dữ liệu DB của lab có thể bị xóa; đừng thêm tùy chọn đó khi chưa muốn xóa dữ liệu.

## 8. Thử đường thất bại: init exit 17 thì app bị chặn

Để quan sát gate thất bại một cách có kiểm soát, bài lab có biến `LAB_INIT_FAIL`. Khi biến này bằng `true`, script `init` thoát mã `17` **trước khi chạy SQL**.

### 8.1. Dừng stack cũ, giữ volume

```bash
docker compose down
```

Điều này đảm bảo container `app` cũ không còn chạy, tránh hiểu nhầm nó vẫn chạy dù lượt khởi động mới đang bị gate chặn.

### 8.2. Chạy bài thử trên Bash

```bash
LAB_INIT_FAIL=true docker compose up -d
docker compose ps -a
docker compose logs --no-color init
```

Lệnh `up` được kỳ vọng **báo không thể hoàn thành khởi động toàn bộ graph**, vì `init` kết thúc khác 0. Sau đó `ps -a` cho thấy `init` thất bại và `app` không được khởi động trong lượt này; các chi tiết output phụ thuộc phiên bản Compose.

### 8.3. Chạy bài thử tương đương trên PowerShell

```powershell
$env:LAB_INIT_FAIL = "true"
docker compose up -d
docker compose ps -a
docker compose logs --no-color init
Remove-Item Env:LAB_INIT_FAIL
```

Lệnh cuối xóa biến thử nghiệm trong PowerShell. Nếu phiên shell trước đó đã có biến này với một giá trị quan trọng, hãy lưu và khôi phục giá trị cũ thay vì xóa.

### 8.4. Diễn giải thất bại

`init` có thể in:

```text
SIMULATED_INIT_FAILURE
```

và kết thúc với mã `17`. Compose **không được xem điều kiện `service_completed_successfully` là đạt**, dù `db` vẫn healthy. Đây chính là tác dụng của gate: ngăn ứng dụng dựa trên một bước khởi tạo mà bạn biết là đã thất bại.

**Không suy rằng DB chưa có bảng:** named volume vẫn giữ `bootstrap_marker` từ lượt thành công trước đó. Gate kiểm tra **thành công của job trong luồng hiện tại**, không phải phép kiểm chứng toàn bộ lịch sử database.

### 8.5. Khôi phục bài lab

Sau khi quan sát, hãy bỏ biến mô phỏng lỗi, dọn container cũ và chạy lại:

```bash
docker compose down
docker compose up -d
docker compose ps -a
docker compose logs --no-color init app
```

Kết quả mong đợi khi `LAB_INIT_FAIL` không còn được đặt là `init` kết thúc 0 rồi `app` khởi động. Nếu môi trường shell vẫn giữ `LAB_INIT_FAIL=true`, phải loại bỏ/đổi biến đó trước khi chạy, vì biến shell có ưu tiên cao trong nội suy Compose.

**Với hệ thống thật:** trước khi retry, hãy kiểm tra job dừng ở đâu và đã tạo tác động gì. Không nên tự động retry một migration phá schema hoặc một bootstrap job gửi email/thanh toán nếu chưa thiết kế idempotency.

### 8.6. Dọn lab

```bash
docker compose down
```

Lệnh này xóa container/network project nhưng để lại named volume `db_data` theo mặc định. Nếu muốn dọn volume **chỉ của bài lab**, xác nhận đúng project, dữ liệu không cần giữ, rồi dùng quy trình xóa volume đã được phê duyệt. Đừng lấy `docker compose down -v` làm mặc định cho stack có database thật.

## 9. Những ranh giới mà depends_on không tự xử lý

### 9.1. Startup gating khác availability liên tục

`depends_on` điều phối một phần **chuỗi tạo/khởi động service**. Khi `app` đã chạy:

- `db` có thể crash, restart, mất kết nối hoặc chuyển `unhealthy`.
- Credential có thể hết hạn; secret file có thể được rotate.
- Network có thể bị gián đoạn; DB có thể chuyển primary/failover.
- Init job đã thành công trước đó **không chứng minh** trạng thái schema vẫn đúng sau thay đổi ngoài Compose.

`service_completed_successfully` **không phải** cơ chế theo dõi liên tục “init vẫn thành công” hoặc “app sẽ tự restart khi DB không khỏe”. Ứng dụng vẫn cần timeout, retry có giới hạn, circuit breaker, graceful degradation và kiểm tra readiness phù hợp.

### 9.2. Healthcheck tốt phải đo đúng thứ ứng dụng cần

`pg_isready` trả trạng thái database nhận kết nối, không có nghĩa migration đã chạy. Ngược lại, `init` exited 0 không có nghĩa API đã lắng nghe HTTP hoặc worker đã bắt đầu xử lý queue.

Một chuỗi kiểm tra có trách nhiệm:

```text
db healthcheck: server nhận kết nối
          |
          v
init SQL: schema/data bootstrap được xác minh
          |
          v
app startup: app đọc được schema và khởi động
          |
          v
app healthcheck: HTTP/readiness/queue connectivity tùy chức năng
```

Các tầng này hỗ trợ nhau chứ không thay thế nhau.

### 9.3. `--no-deps` có thể bỏ qua hợp đồng phụ thuộc

Một lệnh như:

```bash
docker compose up -d --no-deps app
```

được yêu cầu bỏ tự động khởi động các dependency. Đừng dùng nó để “sửa” lỗi init chưa đạt điều kiện trong một triển khai mới; khi đó app có thể chạy thiếu DB/schema hoặc ở trạng thái lỗi. Tùy chọn chỉ phù hợp khi người vận hành hiểu chắc các dependency đã được chuẩn bị độc lập và hệ thống có kiểm tra bổ sung.

### 9.4. `docker compose run --rm init` không phải job trong đồ thị `up`

`docker compose run --rm init` tạo một container **one-off** để chạy service command. Nó có thể tự khởi động dependency theo hành vi Compose, nhưng **không nên xem nó là bằng chứng `init` của project đã hoàn tất thành công cho mọi lần `up` sau đó**.

Lệnh này có ích cho migration thủ công, nhưng phải ghi rõ ai có quyền thực thi, migration version nào đang chạy, backend nào được tác động và làm sao tránh chạy song song với deployment tự động. Tránh chạy lại một migration nguy hiểm chỉ để ép `app` start.

### 9.5. Restart policy không phải retry policy của migration

Hai cấu hình:

```yaml
services:
  init:
    restart: "no"

  app:
    depends_on:
      init:
        condition: service_completed_successfully
        restart: true
```

không có cùng ý nghĩa. `init.restart` là restart policy của container. `app.depends_on.init.restart` liên quan tới phản ứng của Compose trước một số thao tác do Compose điều phối trên dependency. **Không cấu hình restart loop vô hạn để che một job liên tục fail**.

### 9.6. Không đồng nhất Compose với orchestrator phân tán

Compose chủ yếu điều phối các container gắn với một Docker Engine/project. Nó không tự cung cấp distributed lock hoặc cơ chế singleton job trên nhiều host/cluster. Khi chuyển kiến trúc sang Kubernetes, Swarm hoặc nền tảng khác, phải kiểm tra lại **job semantics, startup ordering, readiness, retries và ownership của migration** theo công cụ mới.

## 10. Các mẫu khởi tạo một lần thường gặp

| Công việc | Vì sao phù hợp one-shot job? | Điều kiện thành công nên được chứng minh |
|---|---|---|
| **Database migration** | Chạy các phiên bản schema cần có trước release | Migration framework hoàn tất, schema version đúng, không lỗi SQL |
| **Seed dữ liệu tham chiếu** | Nạp roles/currencies/country codes/bảng tra cứu | Có ràng buộc unique, upsert hoặc ledger để không tạo bản ghi trùng |
| **Tạo bucket/queue/topic** | Service phụ thuộc cần tài nguyên tồn tại | API trả thành công hoặc tài nguyên đã tồn tại với cấu hình tương thích |
| **Chuẩn bị certificate hoặc key material được phép** | Ứng dụng cần file đúng quyền/định dạng | File tồn tại, định dạng hợp lệ, quyền đọc phù hợp; không in khóa |
| **Đồng bộ cấu hình khởi tạo** | Cần config ở đúng version trước app startup | Đã publish version mong muốn; rollback/partial failure được xử lý |
| **Chạy preflight môi trường test** | Test runner cần DB fixture và mock service đã sẵn sàng | Kết thúc mã 0 khi fixture nhất quán; lỗi trả khác 0 |

**Không phải mọi việc đều cần job riêng.** Một ứng dụng đơn giản có thể tự tạo schema lúc khởi động nếu quy trình đã được thiết kế và kiểm soát. Tuy nhiên, tách migration thành job riêng làm trạng thái thành công/thất bại và thứ tự triển khai dễ quan sát hơn.

### 10.1. Đừng lẫn với `/docker-entrypoint-initdb.d`

Một số image database (ví dụ PostgreSQL official image) hỗ trợ các script khởi tạo chỉ khi **data directory còn trống** ở lần tạo database đầu. Đây là một cơ chế khác:

- Các script đó chạy trong quá trình **bootstrap DB lần đầu**.
- Khi named volume đã có database, việc recreate container **không tự chạy lại** những script bootstrap đó.
- Một service `init` với `service_completed_successfully` là job **riêng trong đồ thị Compose**, có thể chạy lại khi job container bị thay thế, tùy luồng triển khai.

Vì vậy không thể lấy script chạy “lần đầu của volume” để thay thế hoàn toàn migration cần chạy theo version ứng dụng, và ngược lại cũng không nên cho init job chạy lại một bước bootstrap không idempotent.

### 10.2. Tách schema migration và data backfill nếu thời lượng khác nhau

Một migration thêm cột có thể kết thúc nhanh; backfill nhiều triệu dòng có thể mất hàng giờ. Nếu app chỉ cần schema mới nhưng không bắt buộc đợi toàn bộ backfill, nên tách giai đoạn và thiết kế tương thích dữ liệu theo release, thay vì buộc `app` đứng chờ một job dài không cần thiết.

Nếu app thật sự cần hoàn tất backfill trước khi đọc, gate có thể hợp lý, nhưng phải tính timeout CI, tài nguyên, rollback, giám sát và tác động tới thời gian ngừng dịch vụ.

## 11. Quy trình xử lý khi init job bị lỗi

Đừng bắt đầu bằng việc xóa volume hoặc chạy `up --force-recreate` nhiều lần. Hãy xác định **lỗi ở đâu và có thể retry an toàn không**.

### 11.1. Bước chẩn đoán

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=100 db init app
```

Kiểm tra:

1. `db` đã healthy chưa? Healthcheck có sai host/port, user/database hoặc thiếu binary không?
2. `init` đã **bắt đầu** chưa hay đang chờ `db` healthy?
3. `init` đã **exited (0)** hay exited với mã khác 0? Mã lỗi có phản ánh lỗi SQL/credential thật không?
4. Script có dùng `set -e`, `psql -v ON_ERROR_STOP=1` và kiểm tra các bước quan trọng không?
5. Job đã tạo một phần schema/dữ liệu chưa? Có lock/version ledger hoặc transaction không?
6. `app` bị chặn bởi gate hay được start rồi fail vì lý do khác?
7. Compose CLI version và project name có đúng với môi trường dự kiến không?

### 11.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Biện pháp |
|---|---|---|
| `app` start trước khi migration xong | Chỉ dùng `depends_on` ngắn hoặc `service_started` | Dùng `condition: service_completed_successfully` với dependency là job |
| `init` bắt đầu khi DB chưa sẵn sàng | Chưa có `service_healthy` hoặc healthcheck DB chưa đo đúng | Thêm healthcheck và điều kiện cho `init` |
| `init` chạy vô hạn, `app` không start | Job chứa daemon/sleep vô hạn hoặc retry loop không giới hạn | Tách job hữu hạn, đặt timeout/retry có giới hạn |
| Log SQL có lỗi nhưng `init` exited 0 | Script nuốt lỗi (`|| true`), thiếu `ON_ERROR_STOP`, exit code sai | Sửa script để propagate mã lỗi |
| `init` exited nonzero, `app` bị chặn | Đây là hành vi đúng của gate | Đọc log, sửa root cause, đánh giá tác động từng phần trước khi retry |
| `db` healthy nhưng `psql` migration auth fail | `pg_isready` không chứng minh quyền/mật khẩu | Kiểm tra identity/credential, scope và kết nối SQL thật |
| `down`/`up` khiến init chạy lại | Container job cũ bị xóa; Compose không giữ once-ledger vĩnh viễn | Làm job idempotent, dùng migration history/lock |
| Seed tạo dữ liệu trùng khi retry | Không có unique key/upsert/transaction | Thiết kế upsert và ràng buộc dữ liệu |
| Hai CI jobs cùng migration một DB | Không có distributed lock hoặc môi trường test riêng | Tách DB/project hoặc dùng migration locking được hỗ trợ |
| `init` đọc secret cũ sau rotation | Container chưa recreate, mount/cache chưa cập nhật | Cấp lại secret có kiểm soát; kiểm tra bằng auth test không in giá trị |
| Job exit 0 nhưng schema sai | Command chỉ echo success hoặc kiểm tra thiếu | Thêm phép kiểm tra schema/version làm exit code quyết định |
| `docker compose run --rm init` đã chạy mà `up` vẫn xử lý init | One-off container và graph `up` không phải một lần thực thi duy nhất | Không dùng `run` làm ledger; kiểm soát migration ở backend |
| Dùng `--no-deps app` nhưng app lỗi | Cố ý bỏ dependency startup | Chạy đúng graph hoặc xác minh dependency đã sẵn sàng ngoài Compose |

### 11.3. Một chiến lược retry an toàn

Khi job fail:

1. Dừng thao tác retry tự động nếu công việc có side effect khó đảo ngược.
2. Đọc log và mã lỗi, xác định bước SQL nào thành công một phần.
3. Xác nhận dữ liệu/volume/secret/network trước khi sửa.
4. Sửa **nguồn lỗi thực sự**: migration script, quyền DB, thứ tự readiness hoặc cấu hình.
5. Dùng migration ledger/transaction/lock để bảo đảm retry không tạo tác động nhân đôi.
6. Recreate hoặc chạy lại **job có chủ đích**, rồi đợi exit 0 trước khi khởi động dependent.
7. Chạy kiểm tra ứng dụng và xác nhận không còn trạng thái không nhất quán.

Trong lab, có thể dùng `docker compose down` rồi `docker compose up -d` để tạo graph mới trên cùng named volume. Trong production, thao tác này cũng dừng database và app, nên không coi đây là cách sửa lỗi chung.

## 12. Bảo mật, dữ liệu bền vững và khả năng tái tạo

### 12.1. Không đưa credential thật vào YAML hoặc log

Password trong bài lab là chuỗi giả nhằm làm ví dụ tự chứa. Trong môi trường thật:

- Ưu tiên secret manager/Compose secrets và cơ chế đọc `*_FILE` khi image hỗ trợ.
- Không hard-code token/password trong `compose.yaml`, `Dockerfile ARG/ENV`, script migration commit Git hoặc command CLI có thể bị ghi lịch sử.
- Không bật `set -x` quanh câu lệnh dùng credential; không xuất connection string chứa password.
- Không công khai `docker compose config` hay `docker inspect` nguyên trạng nếu cấu hình có giá trị nhạy cảm.
- Không nhầm việc job container đã bị xóa với việc secret đã được revoke.

### 12.2. Named volume giữ dữ liệu, không bảo đảm backup

Trong lab, `db_data` tồn tại độc lập với vòng đời job/app container. Điều này giúp kiểm tra idempotency sau `down`/`up`. Tuy nhiên, trong production:

- Named volume không tự tạo backup/restore có thể kiểm chứng.
- Một migration hỏng có thể ghi dữ liệu sai **vào chính volume bền vững**.
- Không giải quyết migration fail bằng `docker compose down -v` trừ khi đó là môi trường test cô lập và bạn chủ động muốn xóa dữ liệu.
- Thực hiện backup nhất quán và thử restore trước những migration rủi ro.

### 12.3. CI phải phân biệt khởi tạo và kiểm thử

Một pipeline test tích hợp thường có:

```text
docker compose config --quiet
           |
           v
docker compose up (db -> init -> app)
           |
           v
Xác minh app healthy / integration tests
           |
           v
Thu logs, test artifacts (không chứa secrets)
           |
           v
Cleanup container/network/volume đúng chính sách
```

Phải quyết định rõ test data có cần giữ để điều tra lỗi không. Với CI job độc lập, dùng project name và volume tách biệt để tránh hai job ghi cùng database. Các job init **không tự được serialize xuyên qua nhiều project** chỉ vì cùng dùng `service_completed_successfully`.

## 13. Checklist triển khai one-shot initialization

- [ ] Công việc thật sự **hữu hạn**, không phải một daemon cần chạy liên tục.
- [ ] Job được khai báo là **service** riêng, với `command` rõ ràng và exit code quyết định kết quả.
- [ ] Database/broker dependency có `healthcheck` phù hợp và job dùng `condition: service_healthy` khi cần.
- [ ] Ứng dụng phụ thuộc job với **`condition: service_completed_successfully`**, không chỉ `service_started`.
- [ ] Script không nuốt lỗi, dùng cơ chế dừng khi SQL/command thất bại và trả mã khác 0.
- [ ] Job có thể **chạy lại an toàn** hoặc có migration version ledger/lock để chống trùng tác động.
- [ ] Tôi không kỳ vọng Compose bảo đảm exactly-once xuyên mọi lần recreate, CI runner hoặc daemon.
- [ ] Tôi biết sửa job lỗi phải kiểm tra side effects trước khi retry/recreate.
- [ ] `restart: "no"` của job và `depends_on.restart` được hiểu là hai khái niệm khác nhau.
- [ ] Tôi không dùng `required: false` hoặc `--no-deps` để bỏ qua một migration bắt buộc.
- [ ] App vẫn có retry/timeouts/readiness checks khi dependency bị lỗi **sau** lúc startup gate đã mở.
- [ ] Image và công cụ migration phù hợp version/schema của ứng dụng, không trộn migration từ release khác.
- [ ] Có backup/restore phù hợp trước migration tác động dữ liệu bền vững.
- [ ] Không in mật khẩu/token trong Compose YAML production, log, CI hay build image.
- [ ] Tôi đã chạy `docker compose config --quiet`, `ps -a`, đọc logs và quan sát exit code trước khi xác nhận triển khai thành công.

**Câu hỏi tự kiểm tra**

1. Điểm khác biệt giữa `service_started` và `service_completed_successfully` đối với một migration job là gì?
2. Vì sao `init` phụ thuộc `db: service_healthy` nhưng `app` phụ thuộc `init: service_completed_successfully`?
3. Một job chỉ ghi “Migration failed” rồi `exit 0` gây ra sai lệch nào trong graph Compose?
4. Vì sao phải dùng `psql -v ON_ERROR_STOP=1` và truyền lỗi shell ra exit code?
5. Nếu `init` đã exited (0), điều này có bảo đảm `db` vẫn khỏe ở mọi thời điểm sau đó không?
6. Vì sao `docker compose down` rồi `up` có thể làm chạy lại job dù volume PostgreSQL vẫn giữ dữ liệu?
7. `CREATE TABLE IF NOT EXISTS` có đủ để đảm bảo mọi migration production idempotent và chạy đồng thời an toàn không?
8. Tác dụng của `restart: "no"` trên job khác gì `depends_on.init.restart: true`?
9. Khi job init thất bại, tại sao không nên lập tức xóa named volume để thử lại?
10. Vì sao `docker compose run --rm init` không tự tạo một ledger exactly-once cho các lần `docker compose up`?

## Tài liệu tham khảo chính thức

- [Compose Specification — services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose Specification — services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Compose Specification — services: restart](https://docs.docker.com/reference/compose-file/services/#restart)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [PostgreSQL — psql documentation](https://www.postgresql.org/docs/current/app-psql.html)
- [PostgreSQL — pg_isready documentation](https://www.postgresql.org/docs/current/app-pg-isready.html)

**Ghi nhớ:** Dùng `service_completed_successfully` để biểu diễn đúng yêu cầu **“job khởi tạo phải chạy xong với exit code 0 trước khi app được start”**. Ghép `service_healthy` cho dependency cần readiness, viết job có exit code đáng tin và idempotent, rồi kiểm chứng bằng `docker compose ps -a`, logs và phép thử SQL/ứng dụng. **Compose điều phối thứ tự cho một lượt khởi động; nó không tự bảo đảm exactly-once, transaction, migration lock hoặc tính sẵn sàng liên tục sau đó.**
