# Phân biệt `run` tạo container dùng một lần với `exec` chạy trong container đang có

> **Chương:** Vòng đời và lệnh CLI  
> **Module:** DEVOPS_DOCKER_COMPOSE — Khai báo và vận hành stack nhiều container bằng service, network, volume, biến môi trường, phụ thuộc và healthcheck.

Trong môi trường Docker Compose, một nhóm phát triển thường cần mở shell, chạy migration, thực thi test hoặc kiểm tra cấu hình của ứng dụng. Hai lệnh trông gần giống nhau — `docker compose run` và `docker compose exec` — thực tế tác động đến **hai vòng đời khác nhau**:

- **`run` tạo một container mới** theo cấu hình service để thực thi một tác vụ, thường dùng cho công việc có điểm bắt đầu và kết thúc rõ ràng.
- **`exec` tạo một tiến trình mới trong container đang chạy**, còn tiến trình chính và danh tính container hiện tại vẫn giữ nguyên.

Nhầm lẫn giữa hai lệnh có thể khiến migration được thực hiện trên nhầm database, tệp tạm biến mất sau khi xóa container one-off, cổng host bị xung đột hoặc câu lệnh debug không chạy được vì container chính đã dừng. Bài học này giúp bạn chọn đúng lệnh và kiểm chứng hành vi thay vì dựa vào tên service.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài học, bạn có thể:

1. Phân biệt **service**, **container chính do `up` tạo**, **container one-off do `run` tạo** và **tiến trình được `exec` khởi chạy**.
2. Dự đoán ảnh hưởng của mỗi lệnh lên image, môi trường, network, volume, host ports, phụ thuộc và trạng thái tiến trình chính.
3. Dùng đúng `--rm`, `--no-deps`, `--service-ports`, `-T`, `-e`, `-u`, `-w` và `--index`.
4. Thực hành quan sát hostname/container ID và chứng minh một named volume có thể được hai container chia sẻ.
5. Lựa chọn `up`, `run` và `exec` khi chạy test, migration, debug ứng dụng, tác vụ quản trị hoặc tích hợp trong CI.

**Điều kiện:** Docker Engine hoặc Docker Desktop đang hoạt động và Docker Compose V2 đã cài. Kiểm tra:

```bash
docker compose version
docker version
```

`docker version` cần hiển thị cả **Client** và **Server**. Lần đầu chạy ví dụ có thể cần kết nối mạng để tải image `alpine:3.20`.

## 2. Sơ đồ vòng đời: `up`, `run` và `exec`

Giả sử project có service `api`:

```text
compose.yaml
   |
   +-- docker compose up -d api
   |       |
   |       +-- Container A của service api
   |               +-- PID 1: ứng dụng chính, chạy dài hạn
   |               +-- Network / volumes / host ports theo service
   |
   +-- docker compose exec api COMMAND
   |       |
   |       +-- COMMAND chạy như tiến trình mới trong Container A
   |           (PID 1 và container A không bị thay thế)
   |
   +-- docker compose run --rm api COMMAND
           |
           +-- Container B mới (one-off) theo cấu hình api
                   +-- PID 1: lệnh COMMAND
                   +-- Network / volumes theo service
                   +-- Không publish host ports theo mặc định
                   +-- COMMAND kết thúc -> Container B bị xóa vì --rm
```

| Tiêu chí | `docker compose run SERVICE COMMAND` | `docker compose exec SERVICE COMMAND` |
|---|---|---|
| Đối tượng | **Container mới** cho lần chạy | **Container đang chạy** của service |
| Điều kiện trước | Chưa cần container chính; cần Docker daemon và image khả dụng | Phải có container service đang hoạt động |
| Process | `COMMAND` thay command service **cho one-off container** | Khởi chạy **process mới**, không thay PID 1/command gốc |
| Environment/mounts/network | Lấy từ cấu hình service khi tạo container mới; có thể override một số giá trị | Dùng môi trường, filesystem, mounts/network đã có của container đang chạy |
| Host ports | Không tự publish các cổng trong `ports` | Không tạo host port mới, chỉ dùng ánh xạ hiện có |
| Dependency | Có thể khởi động service phụ thuộc; có `--no-deps` để bỏ qua | Không tự khởi động dependency |
| Khi COMMAND kết thúc | One-off container dừng; có thể tự xóa với `--rm` | Process được thêm kết thúc; container chính vẫn chạy nếu PID 1 còn sống |
| Dùng điển hình | Test, migration, CLI job, tác vụ một lần | Shell debug, kiểm tra trạng thái và file trong ứng dụng đang chạy |

**Phân biệt:** `exec` không “thay thế command” của service. Nó tạo **thêm** một tiến trình trong container hiện hữu. `run` không tự “đi vào” container do `up` tạo chỉ vì bạn nhập cùng tên service.

### 2.1. Service không đồng nghĩa với tên container

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
```

`api` là **tên service**. Compose có thể tạo container có tên tự phát sinh như `project-api-1`; container ID và tên thực tế phụ thuộc project, replica và lần tạo. `docker compose exec api ...` tìm container hoạt động thuộc service `api`. `docker compose run api ...` đọc cùng cấu hình service nhưng tạo **container khác**.

Vì thế, khi debug hãy dùng `docker compose ps` hoặc `docker compose ps -q api` để xác định container hiện tại, thay vì suy đoán tên.

## 3. `run`: tạo container one-off theo cấu hình service

Cú pháp:

```text
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

Ví dụ service `api`:

```bash
docker compose run --rm api sh -c 'echo "Bat dau mot tac vu"; exit 0'
```

Compose dùng image và các cài đặt phù hợp của service, tạo container mới, rồi chạy command được chỉ định. `COMMAND` truyền sau tên service sẽ thay `command` khai báo trong Compose **cho lần chạy one-off**, nhưng `entrypoint` của service vẫn được áp dụng trừ khi bạn override bằng `--entrypoint`. Đây là lý do có image không chấp nhận một command tùy ý khi entrypoint là script có logic riêng.

Nếu không truyền `COMMAND`, container one-off sử dụng `command` của service. Khi command chạy server liên tục, `docker compose run api` cũng có thể chạy lâu. “One-off” là **cách tạo và sử dụng container**, không phải bảo đảm lệnh kết thúc nhanh.

### 3.1. Những tùy chọn quan trọng của `run`

| Tùy chọn | Tác dụng | Ví dụ sử dụng |
|---|---|---|
| `--rm` | Xóa container one-off khi thoát, kể cả khi service có restart policy | Job ngắn, migration, test |
| `--no-deps` | Không khởi động container phụ thuộc | Kiểm tra config khi không cần DB/cache |
| `-T` hoặc `--no-tty` | Không cấp pseudo-TTY | Script, CI, pipe |
| `-e KEY=value` | Đặt biến môi trường cho container mới | Tăng log level của job |
| `-u USER` | Chạy dưới user/UID chỉ định | Debug quyền truy cập file |
| `-w DIR` | Đặt working directory trong container mới | Chạy script theo đường dẫn tương đối |
| `--entrypoint EXEC` | Đổi entrypoint cho container one-off | Chạy chương trình thay script khởi tạo image |
| `--service-ports` | Publish toàn bộ host ports của service | One-off cần truy cập từ host |
| `-p HOST:CONTAINER` | Publish một host port cụ thể | Cấp cổng khác để tránh trùng |
| `-d` | Chạy detached, trả container ID | Tác vụ nền cần theo dõi/dọn riêng |

### 3.2. Vì sao `run` không publish port theo mặc định?

Giả sử service khai báo:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
```

Nếu `docker compose up -d web` đã giữ host port `18080`, một container mới cố giữ cổng đó sẽ gây xung đột. Vì vậy `docker compose run --rm web COMMAND` **không tự công bố** các host port này. Khi thật sự cần, dùng:

```bash
docker compose run --service-ports web COMMAND
```

hoặc chọn ánh xạ riêng:

```bash
docker compose run -p 127.0.0.1:18081:80 web COMMAND
```

`COMMAND` trong hai dòng trên chỉ là **giữ chỗ để minh họa cú pháp**, phải thay bằng command hợp lệ của image. Lệnh `run --service-ports` vẫn có thể thất bại nếu host port đã bị chiếm. Đối với test/migration không mở HTTP server, thường **không cần** publish bất kỳ cổng nào.

### 3.3. `run` có thể khởi động dependency

Ví dụ một API phụ thuộc database:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
  db:
    image: postgres:16
    # Chỉ là minh họa dependency; còn thiếu thiết lập DB/healthcheck
```

Khi chạy `docker compose run api ...`, Compose có thể khởi động các service phụ thuộc theo cấu hình của project. Nếu command không cần chúng và muốn tránh khởi động DB/cache:

```bash
docker compose run --rm --no-deps api sh -c 'echo "Khong goi dependency"'
```

Tên image `example/api:1.0` chỉ để minh họa. Trích đoạn YAML **không phải stack PostgreSQL hoàn chỉnh để chạy**. `--no-deps` không cung cấp một DB giả; command vẫn thất bại nếu cần kết nối database thật. Với `depends_on.condition: service_healthy`, dependency phải có healthcheck phù hợp, nhưng healthcheck pass không đồng nghĩa mọi nghiệp vụ đã sẵn sàng.

### 3.4. `--rm` chỉ xóa container one-off

Giả sử service có named volume `app_data:/data`. Một command:

```bash
docker compose run --rm api sh -c 'echo "finished" >> /data/task.log'
```

nếu có quyền ghi, sẽ để lại `/data/task.log` **trong volume**, ngay cả khi container one-off đã bị xóa. Dữ liệu viết vào writable layer riêng của container (không nằm trong volume/bind mount) thường mất cùng container.

`--rm` không xóa image, volume, database, dữ liệu trên bind mount hoặc thay đổi đã gửi tới một external API. **Không coi `run --rm` là một môi trường không ảnh hưởng dữ liệu**. Các tác vụ migration hoặc xóa cache có thể tác động cùng database đang được ứng dụng phục vụ.

## 4. `exec`: mở process bên trong container đang chạy

Cú pháp:

```text
docker compose exec [OPTIONS] SERVICE COMMAND [ARGS...]
```

Ví dụ:

```bash
docker compose up -d api
docker compose exec api sh
```

Lệnh đầu khởi động service. Lệnh thứ hai mở shell **trong container hiện hữu** nếu image chứa `sh`. Khi bạn gõ `exit` để thoát shell, container chính vẫn hoạt động nếu PID 1 còn chạy.

**`exec` không tự pull image, không tạo container mới, không thay CMD/ENTRYPOINT**, cũng không tự áp dụng các thay đổi trong `compose.yaml` lên container đã được tạo trước đó. Nó cho bạn quan sát và thao tác trong filesystem/network namespace **của container đang chạy**.

### 4.1. Chế độ tương tác và chạy trong CI

`docker compose exec` mặc định mở chế độ tương tác và cấp TTY, phù hợp để vào shell:

```bash
docker compose exec api sh
```

Trong pipeline hoặc script không có terminal tương tác, dùng:

```bash
docker compose exec -T api sh -c 'echo "Kiem tra trong container"'
```

`-T` vô hiệu pseudo-TTY; nó không dừng container và không thay đổi service command. Khi cần vô hiệu cả input tương tác, Compose còn hỗ trợ `--interactive=false` ở các phiên bản phù hợp. Tránh lệnh hỏi đáp người dùng trong CI nếu không có cơ chế cung cấp input.

### 4.2. Tùy chọn thường dùng của `exec`

| Tùy chọn | Tác dụng |
|---|---|
| `-T` | Tắt TTY cho automation |
| `-e KEY=value` | Đặt biến **cho process exec**, không thay environment của PID 1 |
| `-u USER` | Chọn user/UID của process mới |
| `-w DIR` | Chọn working directory cho process mới |
| `--index N` | Chọn replica thứ N của service đã scale |
| `-d` | Chạy command trong container ở background |

Ví dụ:

```bash
docker compose exec -T -u 0 api id
```

`-u 0` chạy lệnh `id` với UID 0 trong container, chỉ nên dùng khi có mục đích quản trị cụ thể. Nó không thay đổi user mặc định của container/image.

Khi scale:

```bash
docker compose ps
docker compose exec --index 2 api sh
```

Lệnh thứ hai chỉ phù hợp **khi service thực sự có replica 2**. Chọn đúng replica là quan trọng vì writable layer, trạng thái process và dữ liệu trong bộ nhớ của mỗi replica có thể khác nhau.

### 4.3. Một phiên exec không thể sống độc lập với container

`exec` khởi tạo process bổ sung. Nó không thay PID 1, không sửa `Config.Cmd`/`Config.Entrypoint` và không tự chạy lại nếu container restart. Nếu PID 1 kết thúc, process exec gắn với container đó không thể tiếp tục như một dịch vụ độc lập.

Một worker hoặc scheduler dài hạn cần mô hình thành **service riêng** với command, restart policy và healthcheck/giám sát phù hợp. Đừng dựa vào `docker compose exec -d` thủ công để tạo thành phần vận hành lâu dài.

## 5. Bài thực hành có thể tái tạo: cùng service, hai container khác nhau

Tạo thư mục riêng, ví dụ `compose-run-exec-lab`, và tệp `compose.yaml`:

```yaml
name: compose-run-exec-lab

services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    environment:
      APP_MODE: "training"
    volumes:
      - lab_data:/data
    networks:
      - lab_net
    healthcheck:
      test: ["CMD-SHELL", "test -d /data"]
      interval: 10s
      timeout: 3s
      retries: 3

networks:
  lab_net: {}

volumes:
  lab_data: {}
```

Service `app` giữ container chính chạy bằng `sleep 3600` để tiện quan sát; image Alpine có `sh`, `hostname` và `cat`. Cả container chính và one-off có thể dùng cùng named volume `lab_data`. Healthcheck chỉ kiểm tra thư mục mount `/data` tồn tại, **không đại diện cho độ sẵn sàng của API hoặc database thật**.

### Bước 1 — Kiểm tra cấu hình và khởi động service

```bash
docker compose config --quiet
docker compose up -d app
docker compose ps
docker compose ps -q app
```

`docker compose ps -q app` trả về ID của container chính. Lưu lại ID này để đối chiếu; nếu image chưa tải, `up` có thể pull qua registry. Sau hơn một giờ, `sleep` có thể kết thúc và bạn cần `docker compose up -d app` để khởi động lại trước khi `exec`.

### Bước 2 — `exec` trong container chính

```bash
docker compose exec -T app hostname
docker compose exec -T app sh -c 'echo from-exec >> /data/events.log'
docker compose exec -T app cat /data/events.log
```

Kỳ vọng: `hostname` hiển thị danh tính của container chính; `cat` in `from-exec`. Sau các lệnh này, ID từ `docker compose ps -q app` **không đổi**, vì chỉ có các process mới được tạo trong cùng container.

### Bước 3 — `run` trong container one-off

```bash
docker compose run --rm -T app hostname
docker compose run --rm -T app sh -c 'echo from-run >> /data/events.log'
docker compose exec -T app cat /data/events.log
```

Kỳ vọng:

1. `hostname` từ `run` khác hostname của `exec` trong ví dụ này (không cấu hình hostname chung), bởi `run` tạo một container khác.
2. Container one-off biến mất sau khi command kết thúc vì có `--rm`.
3. File `/data/events.log` hiện có cả `from-exec` và `from-run`: dù là hai container, chúng cùng mount named volume của project.

Bạn vừa chứng minh **danh tính/vòng đời tách biệt** nhưng **dữ liệu mount dùng chung**. Nếu ghi tệp không nằm dưới volume, thay đổi writable layer sẽ nằm riêng trong container thực hiện thao tác.

### Bước 4 — Đối chiếu biến môi trường

```bash
docker compose exec -T app printenv APP_MODE
docker compose run --rm -T app printenv APP_MODE
```

Cả hai dự kiến in `training`. Nếu sau này sửa `APP_MODE` trong Compose nhưng chưa recreate container chính, `run` mới có thể nhìn thấy giá trị mới trong khi `exec` vào container cũ vẫn dùng cấu hình lúc container được tạo. Đây là khác biệt do **thời điểm tạo container**.

### Bước 5 — Dọn tài nguyên thử nghiệm

```bash
docker compose down
```

`down` mặc định dừng/xóa container và network project, nhưng **không tự xóa named volume `lab_data`**. Nếu chạy lại lab, dữ liệu `events.log` có thể vẫn tồn tại; đây là bằng chứng volume có vòng đời riêng. Chỉ xóa volume khi biết chắc dữ liệu có thể bỏ; trên stack PostgreSQL không tùy tiện dùng `down --volumes`.

## 6. Dữ liệu, network và cấu hình: điều gì được dùng chung?

### 6.1. Writable layer khác named volume

**Container writable layer** là phần file thay đổi riêng của từng container: process `exec` sửa writable layer của container đang hoạt động; process `run` sửa writable layer của container one-off. Hai writable layer **không tự đồng bộ** dù dùng cùng image.

**Named volume/bind mount** là vùng dữ liệu gắn từ bên ngoài writable layer: cả container chính và container one-off có thể đọc/ghi vùng này. Ví dụ một lệnh backup trong `run --rm` ghi `/tmp/backup.sql` nhưng `/tmp` không mount: file backup có thể mất khi one-off container bị xóa. Cần ghi ra mount hoặc xuất dữ liệu đúng cách và thử đọc lại file.

Với database, sự khác nhau còn rõ hơn: `run` một container migration mới vẫn có thể kết nối **đúng database production** qua network và credentials. Xóa container migration không tự đảo ngược schema hoặc dữ liệu đã thay đổi.

### 6.2. Network và host port

Container one-off được gắn vào network theo cấu hình service, vì vậy vẫn có thể gọi `db:5432` từ mạng Compose nếu dependency hoạt động và quyền truy cập cho phép; không cần publish port ra host để container nói chuyện với container.

`exec` sử dụng network namespace của container hiện hữu. Nó không thêm ánh xạ port vào container đang chạy. Nếu cần thay `ports`, điều chỉnh Compose và dùng quy trình recreate phù hợp (thường `docker compose up -d`), sau khi cân nhắc tác động với kết nối đang phục vụ.

### 6.3. Environment và secrets

- `run -e KEY=value` đặt biến cho container one-off mới, không đổi biến của container chính.
- `exec -e KEY=value` đặt biến cho **lệnh exec**, không cập nhật environment của PID 1 hoặc image.
- Cả hai có thể tiếp cận secrets mount, volumes và network theo cấu hình/đặc quyền của container liên quan.
- Nếu vừa đổi `environment`, `secrets` hoặc mount trong YAML nhưng container cũ chưa recreate, `exec` vẫn thấy cấu hình hiện có, không tự cập nhật.

Đừng đưa password/token thật lên command line của terminal chia sẻ hoặc CI logs. Dùng secret store hay cơ chế secrets được cấp phép của stack.

## 7. Chọn `run` hay `exec` trong các tình huống thực tế

### 7.1. Migration cơ sở dữ liệu

Ví dụ ứng dụng Python có script `manage.py` bên trong image:

```bash
docker compose run --rm api python manage.py migrate
```

`run` tạo container mới theo cấu hình `api` và có thể truy cập **cùng database** của hệ thống. Với môi trường có dữ liệu quan trọng, cần xem lịch triển khai, khóa migration, backup và tính tương thích giữa schema mới với API đang chạy. `--rm` chỉ xóa container migration, không rollback dữ liệu.

### 7.2. Debug service đang chạy

```bash
docker compose ps -a
docker compose logs --tail=100 api
docker compose exec -T api sh -c 'pwd; ls -la'
```

`exec` phù hợp nếu bạn muốn quan sát chính xác filesystem/môi trường của container API đang hoạt động. Nếu image không có shell (một số image tối giản), sử dụng executable hiện có, logs hoặc công cụ debug khác. Nếu service đã `exited`, bạn không thể `exec` vào container đang dừng; trước hết phân tích logs, exit code, dependency và cân nhắc `run` cho tác vụ chẩn đoán không cần tiến trình server.

### 7.3. Test tích hợp trong CI

Ví dụ pipeline có service `test` đóng gói script test:

```bash
docker compose up -d db
docker compose run --rm -T test sh -c './run-tests.sh'
```

Ví dụ giả định script có trong image và service `db` đã cấu hình hợp lệ. `-T` tránh lỗi terminal ở CI; `--rm` dọn container test sau khi kết thúc. Runner nên có project/database test riêng vì container test có thể thay đổi database hoặc volume dù được xóa.

**Lưu ý sẵn sàng:** `up -d db` không bảo đảm DB đã nhận được kết nối. Dùng healthcheck/`depends_on.condition: service_healthy` hoặc cơ chế chờ phù hợp trước khi thực thi test. Một job chạy sai sẽ trả exit code lỗi; CI nên để exit code này quyết định pass/fail.

### 7.4. Quản trị production và dữ liệu bền vững

`exec` có thể sửa trực tiếp container đang phục vụ traffic. `run` có thể tạo instance thứ hai cùng đọc/ghi database, volume, queue hoặc service bên ngoài. **Cả hai có thể ảnh hưởng hệ thống thực**. Chỉ chạy lệnh quản trị sau khi xác nhận project/context, endpoint DB, trạng thái backup, quyền thay đổi và khả năng rollback nghiệp vụ.

Tránh dùng `exec -d` như cách triển khai một worker dài hạn: khi container khởi động lại, process exec không tự được tạo lại. Hãy khai báo worker riêng trong Compose với `command`, healthcheck và restart policy phù hợp.

## 8. Chẩn đoán sự cố điển hình

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `service "api" is not running` khi `exec` | Chưa khởi động, PID 1 đã thoát, container crash/restart | `docker compose ps -a`, `docker compose logs api`; chỉ `up` khi phù hợp |
| `exec: "bash": executable file not found` | Image chỉ có `sh` hoặc không chứa shell | Chọn executable thật có trong image |
| `run` tạo container khác dù service đang running | Hành vi đúng của `run` | Dùng `exec` nếu mục đích là vào container hiện tại |
| `run --rm` xong mất file tạm | File ghi vào writable layer của one-off bị xóa | Ghi ra volume/bind mount và kiểm tra đường dẫn |
| `run --rm` xong database vẫn bị thay đổi | DB/volume nằm ngoài container | Backup, cân nhắc migration và rollback nghiệp vụ |
| `run --service-ports` báo cổng bị chiếm | `up` hoặc process khác đã publish host port | Không publish khi không cần; hoặc đổi `-p` |
| `run` tự khởi động DB/cache | Service có dependency | Xem `depends_on`; `--no-deps` nếu task không cần chúng |
| `exec` thấy biến cũ sau khi sửa YAML | Container chưa recreate | Kiểm tra `docker compose config`; cập nhật/recreate bằng `up -d` khi phù hợp |
| `exec` lỗi TTY trong CI | Không có terminal tương tác | Thêm `-T` |
| `exec sh -c '...'` chạy sai | Host shell hoặc container shell xử lý quote khác dự kiến | Kiểm tra đối số, escape; dùng script rõ ràng khi phức tạp |
| Lệnh `exec -d` mất sau khi restart | Exec process không được restart cùng container | Tạo service/job quản lý vòng đời riêng |
| Thao tác nhầm replica | Service có nhiều container | `docker compose ps` và `exec --index N` |

### Quy trình chọn hướng xử lý

```text
Cần làm việc với service?
  |
  +-- Muốn kiểm tra/chỉnh trạng thái container đang chạy?
  |       |
  |       +-- Có container running? -- Có --> docker compose exec SERVICE COMMAND
  |       |                         |
  |       |                         +-- Không --> ps -a / logs trước, sửa lỗi khởi động
  |
  +-- Muốn chạy một task riêng (test, migration, shell one-off)?
          |
          +-- docker compose run --rm [-T] SERVICE COMMAND
          +-- Kiểm tra dependency, dữ liệu dùng chung và quyền
          +-- Chỉ publish ports khi thật sự cần
```

Nếu cần mở rộng chẩn đoán, sử dụng:

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100
docker compose images
```

Các lệnh này giúp tách lỗi cấu hình, lỗi container đã dừng, image và runtime. Không dùng `exec` để “cứu” một PID 1 đã chết; nó không tồn tại độc lập với vòng đời container.

## 9. So sánh thêm các lệnh quản lý vòng đời

| Lệnh | Tác dụng |
|---|---|
| `docker compose up -d` | Tạo/khởi động service, có thể recreate container khi cấu hình hoặc image thay đổi |
| `docker compose start` | Chỉ khởi động container đã được tạo nhưng đang dừng |
| `docker compose stop` | Dừng container, giữ lại để có thể start |
| `docker compose restart` | Restart container hiện tại; không áp tất cả thay đổi mới trong Compose như môi trường |
| `docker compose run --rm SERVICE COMMAND` | Tạo one-off container, chạy task, xóa container khi xong |
| `docker compose exec SERVICE COMMAND` | Tạo thêm process trong container service đang chạy |
| `docker compose down` | Dừng/xóa container và network project; named volumes giữ lại theo mặc định |

Trong môi trường dùng chung, lệnh cấp project như `up`/`down` có thể ảnh hưởng nhiều service. Luôn kiểm tra đúng thư mục, tên project và Docker context trước khi thao tác; dùng project riêng cho thí nghiệm để tránh ảnh hưởng stack khác.

## 10. Checklist và câu hỏi tự kiểm tra

- [ ] Tôi biết service nào và container của service đang ở trạng thái gì (`docker compose ps -a`).
- [ ] Tôi cần **container mới** cho job (`run`) hay **process trong container đang chạy** (`exec`)?
- [ ] Với `run`, tôi đã cân nhắc `--rm`, các dependency và host ports.
- [ ] Với `exec`, container đang running, executable tồn tại và replica được chọn đúng.
- [ ] Trong CI, tôi dùng `-T` khi không cần TTY và xử lý exit code của job.
- [ ] Tôi hiểu writable layer khác volume/bind mount/database; không coi `--rm` là xóa mọi thay đổi.
- [ ] Tôi biết container hiện có không tự nhận các thay đổi `compose.yaml` nếu chưa recreate.
- [ ] Tôi biết xem `ps`, `logs`, `config` và dọn đúng tài nguyên bài tập.

**Câu hỏi tự kiểm tra**

1. Đã có `docker compose up -d api`. Vì sao `docker compose run --rm api python manage.py migrate` không chạy lệnh **bên trong container API đang phục vụ**?
2. Nếu `api` đã `exited`, `exec` có hoạt động không? Nên kiểm tra bước nào trước khi chạy command chẩn đoán?
3. Vì sao `run --rm` có thể làm đổi dữ liệu PostgreSQL kể cả khi container one-off đã biến mất?
4. Vì sao `run --service-ports` có thể gây xung đột cổng trong khi `run` mặc định không publish?
5. Tại sao `exec` vào container cũ có thể thấy `APP_MODE` cũ sau khi file Compose được sửa?
6. Vì sao nên thêm `-T` cho `docker compose exec` và `docker compose run` trong script CI?
7. Một background worker cần chạy liên tục và nhận tín hiệu dừng nên là service Compose riêng hay một lệnh `exec -d` thủ công? Vì sao?

## Tài liệu tham khảo chính thức

- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — start](https://docs.docker.com/reference/cli/docker/compose/start/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose — FAQ: up, run, start](https://docs.docker.com/compose/support-and-feedback/faq/)
- [Docker Compose — Startup order, depends_on và healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Engine CLI — docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/)
- [Compose file reference — services](https://docs.docker.com/reference/compose-file/services/)

**Điểm cốt lõi:** `run` tạo **container mới** để chạy một tác vụ; `exec` tạo **process mới** trong **container đang chạy**. Khi lựa chọn, hãy xác định container nào đang được dùng, dữ liệu nằm ở đâu và vòng đời nào kết thúc khi command hoàn thành.
