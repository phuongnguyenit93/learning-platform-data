# Thực hành stop, restart và down mà không làm hỏng dữ liệu

> **Chương:** Tiến trình và dừng an toàn  
> **Module:** DEVOPS_DOCKER_COMPOSE — Khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; xây dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Khi cần bảo trì một stack Docker Compose, chúng ta thường sử dụng `docker compose stop`, `docker compose restart` hoặc `docker compose down`. Ba lệnh này đều làm gián đoạn tiến trình đang chạy, nhưng **không có cùng ảnh hưởng tới container, mạng, volume và dữ liệu**. Dùng sai lệnh có thể khiến ứng dụng mất những file chỉ nằm trong lớp ghi container, khiến công việc đang xử lý bị ngắt giữa chừng, hoặc nghiêm trọng hơn là xóa cả named volume khi vô tình thêm `-v`.

Ngay cả khi named volume vẫn còn, việc “dữ liệu không bị xóa” **chưa đồng nghĩa** dữ liệu đã được ghi nhất quán hoặc có bản sao lưu để khôi phục. An toàn khi dừng cần kết hợp ba lớp:

1. **Tiến trình nhận được tín hiệu dừng và có thời gian hoàn tất công việc quan trọng.**
2. **Ứng dụng/database sử dụng transaction, cơ chế ghi bền và mount đúng đường dẫn dữ liệu.**
3. **Người vận hành chọn đúng lệnh, kiểm tra trạng thái và có backup/restore phù hợp.**

Bài học này diễn giải chính xác cơ chế stop/restart/down, đưa ra một bài thực hành **PostgreSQL + worker nhận SIGTERM** và một quy trình thao tác có thể áp dụng cho stack phát triển, kiểm thử tích hợp và môi trường vận hành thật.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau khi hoàn thành, bạn có thể:

1. Phân biệt `stop`, `start`, `restart`, `up`, `down`, `down -v` và `kill` về vòng đời container và dữ liệu.
2. Mô tả trình tự **stop signal → thời gian chờ → buộc dừng** và ý nghĩa của `stop_signal`, `stop_grace_period`.
3. Giải thích vai trò của PID 1, `exec`, shell trap và `init: true` đối với signal forwarding và thu dọn tiến trình con.
4. Phân biệt dữ liệu trong **writable layer**, **named volume**, **bind mount**, **anonymous volume** và **tmpfs** khi dừng/recreate.
5. Tạo giao dịch PostgreSQL mẫu, xác minh dữ liệu còn sau `stop/start`, `restart` và `down/up`.
6. Thử dừng một worker có handler SIGTERM và đọc log để biết chương trình đã nhận tín hiệu.
7. Lập checklist trước khi dừng database/worker, thiết kế graceful shutdown cho request và job đang xử lý.
8. Nhận diện rủi ro mà restart policy, healthcheck và named volume **không tự giải quyết**, đặc biệt là backup và data integrity.

**Chuẩn bị:** Docker Engine hoặc Docker Desktop đang chạy, Docker Compose V2 có sẵn và hỗ trợ Linux containers:

```bash
docker compose version
docker version
```

Bài lab dùng image `postgres:16-alpine` và `alpine:3.20`. Lần đầu có thể cần truy cập registry để tải image. Mọi mật khẩu và dữ liệu minh họa đều **giả lập**; không chạy ví dụ này trên database production.

## 2. Hiểu quá trình dừng an toàn từ Docker tới ứng dụng

### 2.1. Stop không phải xóa container

Với Linux containers, lệnh yêu cầu dừng như `docker compose stop SERVICE` thường khiến Docker gửi **stop signal** cho tiến trình chính của container, mặc định là **SIGTERM** nếu image/service không cấu hình tín hiệu khác. Docker chờ tiến trình kết thúc trong khoảng thời gian cho phép. Nếu container không dừng kịp, Docker có thể buộc kết thúc bằng **SIGKILL**.

```text
Người vận hành
   |
   +-- docker compose stop service
   |
   v
Docker Engine gửi stop signal (thường SIGTERM)
   |
   v
Tiến trình trong container nhận tín hiệu?
   |
   +-- Có, xử lý graceful
   |      |
   |      +-- Ngừng nhận việc mới
   |      +-- Hoàn tất / rollback giao dịch đang dở
   |      +-- Ack/nack queue theo ngữ nghĩa ứng dụng
   |      +-- Flush/đóng tài nguyên và thoát
   |      |
   |      v
   |   Container stopped
   |
   +-- Không hoặc dừng quá lâu
          |
          +-- Hết stop grace period
          |
          v
       Bị buộc dừng (SIGKILL)
          |
          v
       Phải dựa vào recovery, transaction và dữ liệu bền vững
```

**SIGKILL không thể bị process bắt để chạy cleanup.** Do đó một ứng dụng chỉ ghi dữ liệu lúc xử lý tín hiệu mà không có khả năng phục hồi khi crash vẫn chưa đủ an toàn. Phải kết hợp cơ chế giao dịch, write-ahead log nếu có, idempotency và kiểm soát dữ liệu ngoài container.

### 2.2. Các tùy chọn Compose

```yaml
services:
  worker:
    image: example/worker:demo
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

Đoạn trên chỉ minh họa vì image `example/worker:demo` không phải image lab được cung cấp. Ý nghĩa:

- `stop_signal` chọn tín hiệu dừng phù hợp với ứng dụng. Mặc định thường là `SIGTERM` trên Linux; một số chương trình hoặc image có thể dùng tín hiệu khác.
- `stop_grace_period` đặt khoảng thời gian tối đa cho shutdown trước khi Docker buộc dừng; Compose mặc định thường là **10 giây** nếu không có thiết lập khác.
- Không đặt `stop_grace_period: 0s` chỉ để thao tác nhanh với database hoặc worker đang xử lý công việc.
- Cấu hình thời gian cần dựa trên thời gian hoàn tất request, giao dịch và job **trong điều kiện tải thực**, nhưng vẫn phải có giới hạn rõ ràng.

Lệnh CLI như `docker compose stop -t 5` có thể yêu cầu timeout khác cho lần thao tác đó. Khi vận hành, cần kiểm tra tùy chọn trên phiên bản Compose đang dùng và tránh vô tình áp timeout ngắn hơn runbook của database.

### 2.3. Graceful shutdown không bảo đảm toàn hệ thống không gián đoạn

Compose có thể dừng container đúng thứ tự phụ thuộc và Docker có thể cho process thời gian xử lý tín hiệu, nhưng **Compose local không tự cung cấp load balancer draining, transaction coordinator hay hệ thống failover**. Ứng dụng HTTP phải biết ngừng nhận request mới; worker cần ngừng nhận message mới; client phải có timeout/retry khi backend tạm mất kết nối.

Một tín hiệu dừng được xử lý tốt làm giảm rủi ro, **không tạo cam kết zero downtime** cho một service đơn lẻ.

## 3. PID 1, shell và tín hiệu: tại sao chương trình không chịu dừng?

### 3.1. Exec form và shell form không luôn tương đương

Nếu chạy tiến trình ứng dụng trực tiếp:

```yaml
services:
  api:
    image: example/api:demo
    command: ["my-api", "--config", "/etc/my-api/config.yaml"]
```

Docker có thể gửi stop signal trực tiếp tới tiến trình chính. Ngược lại, nếu dùng shell wrapper:

```yaml
services:
  api:
    image: example/api:demo
    command: ["/bin/sh", "-c", "my-api --config /etc/my-api/config.yaml"]
```

shell có thể trở thành tiến trình quản lý ở phía trước. Tùy shell và cách khởi động, tín hiệu gửi tới shell **không bảo đảm** được chuyển đúng tới ứng dụng con. Điều này có thể khiến API không chạy cleanup trước khi bị Docker buộc dừng.

Khi không cần shell để xử lý logic đặc biệt, ưu tiên command dạng danh sách chạy ứng dụng trực tiếp. Nếu phải dùng shell wrapper và chỉ có một process chính, cân nhắc:

```yaml
services:
  api:
    image: example/api:demo
    command: ["/bin/sh", "-c", "exec my-api --config /etc/my-api/config.yaml"]
```

`exec` thay shell bằng chương trình `my-api`, giúp tránh thêm một lớp shell không cần thiết giữa Docker và ứng dụng. **Không** dùng `exec` rồi kỳ vọng chạy thêm các lệnh cleanup sau đó trong chính shell: shell đã bị thay thế.

### 3.2. Nếu thực sự cần shell quản lý nhiều process

Một script PID 1 phải có handler cho stop signal, quản lý tiến trình con và chờ chúng kết thúc. Mẫu tối giản:

```sh
#!/bin/sh

shutdown() {
  echo "STOP_REQUESTED"
  # Thông báo process con ngừng nhận việc và chờ phù hợp.
  exit 0
}

trap shutdown TERM INT

echo "WORKER_STARTED"
while :; do
  sleep 1 &
  wait
done
```

Ví dụ này chỉ chứng minh **nhận tín hiệu và thoát**; ứng dụng thật phải dừng các tiến trình con đang thực thi job một cách đúng nghĩa. Đừng biến một script mẫu có `exit 0` thành khẳng định rằng các giao dịch ngoài đời đều đã được hoàn tất.

### 3.3. `init: true` giúp gì?

```yaml
services:
  worker:
    image: example/worker:demo
    init: true
```

Khi được Docker Engine hỗ trợ, `init: true` chèn một init process nhỏ làm PID 1 để **forward signal** và thu gom (reap) các tiến trình con đã kết thúc. Nó hữu ích với một số chương trình sinh child processes nhưng **không tự biến chương trình không có shutdown handler thành graceful**. Ứng dụng vẫn phải biết dừng công việc đúng cách.

Trên Windows containers hoặc runtime đặc thù, tín hiệu và khả năng `init` có thể khác Linux. Bài lab dưới đây cố ý chọn **Linux containers**.

## 4. Ma trận hành vi của stop, restart và down

Giả sử trong container có ba file:

- `/tmp/in-container.txt` thuộc **writable layer**, không có mount.
- `/var/lib/postgresql/data/...` thuộc **named volume**.
- `/app/output/result.txt` nằm trên **bind mount** trỏ tới thư mục host.

| Lệnh | Container sau thao tác | Writable layer | Named volume | Bind mount host |
|---|---|---|---|---|
| `docker compose stop` | **Dừng nhưng còn container** | **Còn** | **Còn** | **Còn** |
| `docker compose start` | Start lại **cùng container** | **Còn** | **Còn** | **Còn** |
| `docker compose restart` | Stop rồi start **cùng container** | **Còn** | **Còn** | **Còn** |
| `docker compose up -d` | Tạo/start; có thể recreate nếu cấu hình/image thay đổi | **Phụ thuộc có recreate hay không** | **Còn** nếu tái gắn cùng volume | **Còn** ở host path |
| `docker compose up -d --force-recreate` | Xóa/thay container cũ, tạo container mới | **Mất lớp ghi cũ** | **Còn** nếu mount cùng volume | **Còn** |
| `docker compose down` | **Dừng và xóa container**, thường xóa network project | **Mất** | **Còn theo mặc định** | **Còn** |
| `docker compose down -v` | Như `down`, thêm xóa volumes thuộc phạm vi lệnh | **Mất** | **Có thể bị xóa** | **Không xóa file nguồn host** |
| `docker compose kill` (mặc định SIGKILL trên Linux) | Tiến trình bị chấm dứt không qua thời gian dừng graceful thông thường | Còn nếu container chưa bị remove | Còn về mặt mount, nhưng ứng dụng có thể cần recovery | Còn về mặt file, nhưng nội dung có thể đang ghi dở |

**Giới hạn cần nhớ:**

1. `stop` và `restart` không tự xóa file trong writable layer vì container **vẫn là container đó**. Nhưng chúng không hứa rằng **ghi đang dở** đã hoàn tất chính xác.
2. `down` xóa container, khiến lớp ghi cũ không còn. Named volume được khai báo vẫn tồn tại mặc định; dữ liệu ở đó **không tự thành backup**.
3. `down -v`/`down --volumes` có thể xóa **named volumes được khai báo trong phần `volumes` của Compose project** và anonymous volumes gắn với container được xóa. Volume đánh dấu `external: true` không bị xóa bởi cơ chế này. Đừng mặc định thêm `-v` khi dọn stack có dữ liệu quan trọng.
4. Anonymous volume có hành vi tái sử dụng và gắn lại khác named volume; một số lần recreate có thể tái sử dụng anonymous volume, nhưng `down` rồi `up` không tự lấy lại đúng một anonymous volume cũ. Không dùng anonymous volume làm nơi lưu database cần vòng đời ổn định.
5. `tmpfs` là dữ liệu tạm, không nên kỳ vọng còn sau khi container dừng, kể cả khi container được `start` lại.
6. `down` không xóa bind source trên host, nhưng process trong container **có thể đã sửa/xóa file host trước đó** nếu bind có quyền ghi.

### 4.1. Dữ liệu bền vững không đồng nghĩa toàn vẹn hoặc có thể phục hồi

| Khái niệm | Câu hỏi đặt ra | Công cụ/chính sách liên quan |
|---|---|---|
| **Persistence** | Dữ liệu có còn khi thay container? | Named volume/bind mount/storage backend |
| **Consistency** | Dữ liệu có ở trạng thái hợp lệ sau dừng/crash? | Transaction, WAL, fsync, app shutdown, recovery |
| **Durability** | Dữ liệu đã commit có được ghi bền theo cam kết hệ quản trị? | Thiết lập DB, filesystem, storage, đồng bộ ghi |
| **Recoverability** | Có khôi phục được khi volume/host hỏng hoặc bị xóa? | Backup nhất quán, kiểm tra restore, off-host copies |
| **Availability** | Có tiếp tục phục vụ request khi một instance dừng? | HA, rolling deploy, reconnect, load balancer |

**Kết luận:** Chỉ chạy `docker compose stop` đúng không chứng minh database đã có backup; chỉ có named volume đúng cũng không ngăn ứng dụng ghi sai dữ liệu nghiệp vụ.

## 5. Dữ liệu PostgreSQL: vì sao cần transaction và shutdown đúng?

### 5.1. PostgreSQL và dữ liệu đang ghi

PostgreSQL sử dụng các cơ chế transaction và write-ahead log (WAL) để duy trì tính nhất quán và phục hồi khi process/host bị gián đoạn trong những điều kiện lưu trữ được hỗ trợ. Khi nhận tín hiệu shutdown có kiểm soát, database có cơ hội hoàn tất các bước dừng cần thiết. Nếu bị SIGKILL/mất điện, database có thể thực hiện crash recovery khi khởi động lại.

Tuy nhiên:

- Không được coi WAL là bản sao lưu độc lập với cùng ổ đĩa.
- Một giao dịch chưa commit không nên được coi là đã ghi thành công.
- Nếu ứng dụng dùng nhiều hệ thống (DB và queue/API ngoài), transaction SQL không tự bao phủ tác động ở hệ thống khác.
- Cơ chế khôi phục phụ thuộc cấu hình PostgreSQL, tính toàn vẹn filesystem/storage và điều kiện lỗi; không cam kết “không bao giờ mất dữ liệu” chỉ nhờ restart.

### 5.2. Một thao tác SQL an toàn hơn phải có kết quả rõ ràng

```sql
BEGIN;

CREATE TABLE IF NOT EXISTS shutdown_lab (
  id integer PRIMARY KEY,
  note text NOT NULL
);

INSERT INTO shutdown_lab (id, note)
VALUES (1, 'committed-before-stop')
ON CONFLICT (id)
DO UPDATE SET note = EXCLUDED.note;

COMMIT;
```

Bài lab sẽ thực thi câu lệnh trên với `psql -v ON_ERROR_STOP=1`. Nếu thao tác SQL thất bại, người học phải thấy lỗi thay vì một script cứ in “thành công” rồi kết thúc mã 0. Việc dùng cùng `id` và `ON CONFLICT` cũng giúp phép thử có thể chạy lại mà không tạo dòng trùng.

**Không áp dụng `CREATE TABLE IF NOT EXISTS` như chiến lược migration production hoàn chỉnh**: schema có thể tồn tại nhưng khác version mong muốn. Production cần migration history/versioning, lock và backup/restore theo quy trình.

### 5.3. Khi dừng API/worker và database, thứ tự nên ra sao?

Với ứng dụng đang tiếp nhận lưu lượng:

1. Ngừng nhận request/job mới hoặc rút instance khỏi cân bằng tải **nếu hạ tầng hỗ trợ**.
2. Để request/transaction đang xử lý hoàn tất hoặc rollback an toàn trong thời hạn đã định.
3. Dừng worker/API trước khi dừng database, giảm việc một tác vụ cố ghi vào DB đang shutdown.
4. Dừng database theo stop signal hợp lệ, với grace period đủ phù hợp.
5. Xác minh trạng thái và log dừng, **không dùng `kill -9` như thói quen**.

Compose có quan hệ `depends_on` và thông thường xử lý stop theo thứ tự ngược lại dependency, nhưng **không thay thế** việc thiết kế dừng nhận traffic hay xử lý job tại ứng dụng. Khi bảo trì production, dùng runbook được kiểm chứng thay vì chỉ trông vào thứ tự của Compose.

## 6. Bài lab: PostgreSQL bền dữ liệu và worker nhận SIGTERM

Lab có hai service:

- `db`: PostgreSQL 16, lưu data trên named volume `pg_data`, healthcheck qua TCP localhost, stop grace period 45 giây.
- `worker`: Alpine shell chạy vòng lặp an toàn, trap SIGTERM, ghi **chỉ log minh họa** và thoát mã 0; phụ thuộc `db` healthy.

Lab **không publish cổng PostgreSQL ra host**, không dùng dữ liệu thật, không cài thêm package và không tạo job có tác động nghiệp vụ ngoài hệ thống. Mật khẩu trong YAML là một chuỗi giả để test, không được sao chép vào dự án thật.

### 6.1. Tạo dự án riêng

Tạo thư mục `compose-graceful-data-lab` với cấu trúc:

```text
compose-graceful-data-lab/
  compose.yaml
  backup/
```

Trên Bash:

```bash
mkdir -p compose-graceful-data-lab/backup
cd compose-graceful-data-lab
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force compose-graceful-data-lab/backup
Set-Location compose-graceful-data-lab
```

### 6.2. Tạo `compose.yaml`

```yaml
name: compose-graceful-data-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-not-a-real-password
      POSTGRES_DB: labdb
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 5s
    stop_grace_period: 45s
    restart: "no"

  worker:
    image: alpine:3.20
    init: true
    command:
      - /bin/sh
      - -c
      - |
        trap 'echo WORKER_RECEIVED_SIGTERM; echo WORKER_EXITED_GRACEFULLY; exit 0' TERM
        echo WORKER_STARTED
        while :; do
          sleep 1 &
          wait
        done
    depends_on:
      db:
        condition: service_healthy
    stop_grace_period: 15s
    restart: "no"

volumes:
  pg_data: {}
```

**Lưu ý kỹ thuật:**

- Image `postgres:16-alpine` lưu dữ liệu chính tại `/var/lib/postgresql/data` ở cấu hình này. Không tự chuyển mount sang một đường dẫn khác mà chưa kiểm tra version/image.
- Không ép `stop_signal: SIGTERM` lên PostgreSQL chỉ vì SIGTERM là mặc định Docker thường gặp: official PostgreSQL image có thể khai báo stop signal riêng (thường là SIGINT để thực hiện fast shutdown có kiểm soát). Hãy kiểm tra signal hiệu dụng của image/container và hướng dẫn engine DB trước khi thay đổi.
- `POSTGRES_PASSWORD` ở đây là **giá trị giả, công khai trong bài lab**. Môi trường thật cần cơ chế cấp secret phù hợp, không commit credential vào Compose file hoặc logs.
- `init: true` giúp forward signal và xử lý các tiến trình con cho `worker`. Script shell vẫn cần `trap` để quyết định dừng khi nhận tín hiệu.
- Shell vòng lặp `sleep 1 & wait` giữ `worker` sống và cho phép lệnh `wait` bị gián đoạn khi có SIGTERM; script ghi dấu trong log rồi kết thúc. Nó **không phải implementation hoàn chỉnh của queue consumer production**.
- `restart: "no"` làm lab dễ quan sát thao tác dừng. Không có policy tự bật lại ngay khi chúng ta muốn kiểm tra trạng thái stopped.
- `depends_on: db: condition: service_healthy` giúp worker khởi động sau khi DB đạt healthcheck ở lượt `up`. Nó **không bảo đảm** DB luôn khỏe sau đó.

Các ví dụ CLI xuống dòng bằng dấu `\` sử dụng cú pháp **Bash/WSL**. Trên PowerShell, hãy đặt lệnh `docker compose exec ... psql ... -c "SQL"` trên một dòng hoặc dùng cú pháp nối dòng phù hợp với PowerShell; không sao chép nguyên dấu `\` cuối dòng của Bash. Tất cả các ví dụ `docker compose up/stop/start/restart/down` trên một dòng có thể dùng trực tiếp ở cả hai môi trường.

### 6.3. Kiểm tra cấu hình và khởi động

Từ thư mục chứa `compose.yaml`:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps -a
docker compose logs --no-color --tail=30 db worker
```

Kỳ vọng `db` đạt `healthy`, `worker` ghi `WORKER_STARTED`. Lần đầu PostgreSQL có thể cần thời gian khởi tạo data directory; Compose sẽ chờ điều kiện health của `db` trước khi start worker.

Nếu `db` không healthy, hãy xem `docker compose logs db` và xác minh image, host filesystem, thời gian chờ, quyền volume. Đừng thử `down -v` để “sửa” DB trước khi hiểu nguyên nhân.

### 6.4. Ghi một transaction đã commit

Thực hiện SQL từ chính container `db`, không cần publish cổng 5432:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "BEGIN; CREATE TABLE IF NOT EXISTS shutdown_lab (id integer PRIMARY KEY, note text NOT NULL); INSERT INTO shutdown_lab (id, note) VALUES (1, 'committed-before-stop') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note; COMMIT;"
```

Kết quả mong đợi có thông báo tạo bảng, insert và `COMMIT`. Xác minh:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT id, note FROM shutdown_lab ORDER BY id;"
```

Kỳ vọng:

```text
 id |         note
----+-----------------------
  1 | committed-before-stop
```

Đây là marker vô hại chứng minh dữ liệu đã commit trong database. Không sử dụng kết quả của một truy vấn đơn lẻ để khẳng định đã có backup hoặc hệ thống đã chống được mất điện.

### 6.5. Tạo bản backup lab trước khi thử thao tác vòng đời

Với database thật, việc có backup được xác minh là yêu cầu quan trọng trước thay đổi rủi ro. Trong lab, tạo một **custom-format dump** để minh họa cách tách bản sao khỏi named volume.

```bash
docker compose exec -T db pg_dump -U lab -d labdb \
  -Fc -f /tmp/labdb-before-stop.dump
docker compose cp db:/tmp/labdb-before-stop.dump ./backup/labdb-before-stop.dump
```

Lệnh `pg_dump` ghi file vào `/tmp` của container đang chạy; `docker compose cp` sao chép file backup ra thư mục `backup/` của máy chạy CLI. Cách dùng `cp` tránh phải redirect luồng **binary dump** bằng `>` trong Windows PowerShell 5.1, nơi định dạng encoding của shell có thể làm hỏng file nhị phân.

**Không coi việc sao chép file thành công là đã thử restore.** Với dự án thật, phải:

- Bảo vệ file backup vì nội dung có thể chứa dữ liệu nghiệp vụ nhạy cảm.
- Lưu bản sao trên hạ tầng có retention và quyền truy cập phù hợp, tốt nhất tách khỏi cùng điểm lỗi với dữ liệu gốc.
- Kiểm tra tính đầy đủ của backup và **thử khôi phục vào một database cô lập**, không ghi đè database nguồn.
- Chọn phương thức backup nhất quán với engine, version, kích thước DB và yêu cầu RPO/RTO.

Đường dẫn `/tmp` chỉ dùng để xuất dump lab ngắn hạn, không phải nơi lưu backup dài hạn đáng tin cậy.

## 7. Thử `stop` và `start`: giữ nguyên container

### 7.1. Ghi nhận container ID trước khi dừng

```bash
docker compose ps -q db
docker compose ps -q worker
```

Ghi lại hai ID để so sánh. Các lệnh `stop`/`start` không tạo lại container nếu không có thao tác remove/recreate khác.

### 7.2. Dừng worker trước, quan sát tín hiệu

```bash
docker compose stop worker
docker compose ps -a worker
docker compose logs --no-color --tail=20 worker
```

Kỳ vọng log có `WORKER_RECEIVED_SIGTERM` và `WORKER_EXITED_GRACEFULLY`, còn container ở trạng thái `exited` hoặc `stopped` tùy cách hiển thị.

**Ý nghĩa:** Worker biết có yêu cầu dừng và hoàn thành handler mẫu. Nhưng trong ứng dụng queue thật, bạn còn phải kiểm tra message đang thực thi đã hoàn tất/rollback/ack đúng, không chỉ tìm một dòng log đẹp.

### 7.3. Dừng database bằng stop an toàn

```bash
docker compose stop db
docker compose ps -a
docker compose logs --no-color --tail=40 db
```

Docker sẽ cấp cho PostgreSQL khoảng thời gian theo `stop_grace_period: 45s`, trừ khi có tham số thao tác/tình huống khác can thiệp. Kiểm tra log shutdown, không mặc định kết luận “đã dừng clean” chỉ từ việc container biến mất khỏi danh sách `docker compose ps`.

Với PostgreSQL chính thức, bạn thường thấy log về việc nhận yêu cầu shutdown và database system shutdown. Nội dung chính xác tùy version, workload và thời điểm. Tránh suy rằng mọi câu trong log sẽ giống hệt ví dụ.

### 7.4. Start lại cùng container

```bash
docker compose start db
docker compose ps -a db
```

Khi `db` đã healthy, kiểm tra marker:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT id, note FROM shutdown_lab ORDER BY id;"
```

Kỳ vọng dòng `committed-before-stop` vẫn còn. Nếu `psql` báo không kết nối được ngay sau `start`, đừng vội coi data mất: database có thể vẫn đang khởi động. Dựa vào healthcheck và log, sau đó chạy lại phép kiểm tra.

Start worker khi DB sẵn sàng:

```bash
docker compose start worker
docker compose ps -a
docker compose ps -q db
docker compose ps -q worker
```

Hai container ID dự kiến giống lúc trước. Đây là bằng chứng rằng `stop/start` giữ **cùng container** và mount data volume cũ.

## 8. Thử `restart`: dừng và khởi động lại cùng container

Lệnh:

```bash
docker compose restart db
docker compose ps -a db
```

sẽ yêu cầu dừng rồi start lại **container `db` đang có**, theo cơ chế dừng được cấu hình. Khi database ready, kiểm tra:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT count(*) AS row_count FROM shutdown_lab;"
```

Kỳ vọng `row_count = 1`. Container ID của `db` không đổi trong thao tác `restart` thông thường, volume `pg_data` vẫn được mount.

### 8.1. Restart không phải recreate

`docker compose restart` **không tự áp dụng** những thay đổi mới trong `compose.yaml` như `environment`, `volumes` hoặc image. Nếu bạn sửa Compose file rồi muốn cập nhật container, thường cần `docker compose up -d` để Compose kiểm tra và tạo lại container khi cần.

Đây là lý do một ứng dụng có thể tiếp tục dùng biến môi trường/secret file mount cũ sau `restart`, tùy cách cấu hình. Với secret rotation, phải có quy trình cấp lại source/mount và reload/recreate được kiểm chứng.

### 8.2. Restart database không bảo đảm mọi client tự kết nối lại

Trong lab, `worker` chỉ log; nó không mở kết nối PostgreSQL. Trong ứng dụng thật, khi `db` restart:

- Kết nối TCP đang mở có thể bị cắt.
- API/worker cần retry/reconnect có giới hạn và kiểm soát transaction đang dở.
- `depends_on.condition: service_healthy` chỉ hỗ trợ readiness trong luồng khởi động được Compose điều phối; nó không bảo đảm mọi kết nối mãi hoạt động.
- Một số thao tác Compose với `depends_on.<dependency>.restart: true` có thể kích hoạt restart dependent theo cấu hình/phiên bản hỗ trợ, nhưng **không thay thế** reconnect logic.

Không dừng database một cách tùy tiện chỉ để giải quyết lỗi của một client nếu có thể sửa client riêng.

## 9. Thử `down` rồi `up`: thay container nhưng giữ named volume

### 9.1. Dừng/xóa các container project

```bash
docker compose down
docker compose ps -a
```

`down` thường dừng container theo quan hệ phụ thuộc rồi **xóa** các container và network do Compose project quản lý. Đối với lab:

- `db` và `worker` không còn là container cũ.
- Named volume `pg_data` vẫn còn vì **không dùng `--volumes`**.
- File backup `backup/labdb-before-stop.dump` trên host vẫn còn.
- File nằm trong writable layer container (ví dụ dump tạm `/tmp/labdb-before-stop.dump`) không còn cùng container cũ.

Có thể xem danh sách volume Docker:

```bash
docker volume ls
```

Tên volume thực tế có thể có tiền tố project, thường dạng `compose-graceful-data-lab_pg_data`. Không phụ thuộc cứng vào tên physical volume nếu project name thay đổi.

### 9.2. Tạo container mới

```bash
docker compose up -d
docker compose ps -a
```

Compose tạo container mới và mount lại named volume đã có. PostgreSQL nhận ra data directory hiện hữu và mở database hiện tại thay vì bootstrap một database mới từ các biến `POSTGRES_*`.

Khi DB healthy:

```bash
docker compose exec -T db psql -U lab -d labdb \
  -v ON_ERROR_STOP=1 \
  -c "SELECT id, note FROM shutdown_lab ORDER BY id;"
```

Kỳ vọng dòng `committed-before-stop` vẫn tồn tại, trong khi container ID sau `down/up` **thường khác** ID trước `down`. Như vậy dữ liệu nằm trên volume, không chỉ trên writable layer của container cũ.

### 9.3. Vì sao `down -v` nguy hiểm?

**Đừng chạy lệnh sau trên stack có dữ liệu cần giữ:**

```bash
# LỆNH CÓ THỂ XÓA DỮ LIỆU: chỉ cân nhắc cho lab cô lập,
# sau khi đã kiểm tra tên project, volume và phương án khôi phục.
docker compose down --volumes
```

Với lab này, `--volumes` có thể xóa named volume `pg_data` do project quản lý. Lần `up` sau, PostgreSQL có thể khởi tạo một data directory mới **không có bảng `shutdown_lab`**. Đây là kết quả do volume bị xóa, **không** phải do PostgreSQL “không lưu được dữ liệu khi down”.

Không dùng `down --volumes` để chữa lỗi healthcheck, permission hoặc SQL trên dữ liệu thật. Volume đánh dấu external có chính sách khác, nhưng tuyệt đối không giả định mọi dữ liệu đều an toàn khi thêm `-v`.

### 9.4. Kết thúc bài lab

Dừng/xóa container và network nhưng **giữ** dữ liệu để có thể kiểm tra lại:

```bash
docker compose down
```

Bạn có thể giữ volume và bản backup lab hoặc dọn chúng trong quy trình riêng khi chắc chắn đó là **tài nguyên bài lab, không có dữ liệu thật**. Không chạy `docker volume prune` hoặc `docker system prune --volumes` trên Docker Engine dùng chung chỉ vì muốn dọn một bài thực hành.

## 10. So sánh với các cách dừng có rủi ro

### 10.1. `docker compose kill` và SIGKILL

```bash
# KHÔNG chạy đối với database có dữ liệu quan trọng:
docker compose kill db
```

`docker compose kill` mặc định dùng tín hiệu mạnh trên Linux (thường là SIGKILL). Process không có thời gian chạy handler dừng như với `stop`. Với PostgreSQL, cơ chế WAL có thể hỗ trợ crash recovery sau lần dừng không sạch, nhưng việc cố tình kill database không phải quy trình bảo trì thường xuyên.

Nếu một container không chịu dừng, hãy đọc logs, xác minh process/signal/timeout, kiểm tra I/O rồi mới dùng biện pháp mạnh theo runbook. Không “thử kill xem sao” trên production.

### 10.2. Hết `stop_grace_period`

Một ứng dụng nhận được SIGTERM nhưng còn xử lý batch dài hơn khoảng chờ có thể bị Docker buộc dừng. Cách khắc phục **không chỉ** là tăng timeout:

- Đặt giới hạn thời gian tối đa của một đơn vị công việc.
- Ngừng nhận job/request mới ngay khi có tín hiệu.
- Lưu trạng thái/checkpoint/transaction để retry an toàn.
- Cấu hình `stop_grace_period` theo thời gian cleanup được đo thực tế.
- Thiết kế idempotency để recover khi **vẫn bị buộc dừng**.

### 10.3. Không đồng nhất `restart: always` và lệnh `docker compose restart`

`restart: always`, `restart: unless-stopped` và `restart: on-failure` là **chính sách Engine** phản ứng khi process chính dừng trong những điều kiện nhất định. `docker compose restart` là **lệnh người vận hành chủ động gọi** để stop/start service.

Nếu người vận hành gọi `docker compose stop`, Docker không lập tức bật lại container vì có `restart: always`. Khi Docker daemon restart sau một manual stop, `always` và `unless-stopped` có thể khác nhau: `always` có thể đưa container hoạt động trở lại, còn `unless-stopped` duy trì trạng thái dừng thủ công. Khi cần bảo trì, phải biết policy hiệu dụng.

### 10.4. Mất nguồn đột ngột khác stop được điều phối

Khi host mất điện, process thường không có cơ hội nhận SIGTERM/chạy cleanup. Khi Docker Engine trở lại, một số container có restart policy có thể được bật lại, nhưng dữ liệu vẫn phải dựa vào transaction, filesystem, storage và recovery. Không thể đánh giá khả năng phục hồi khi mất điện chỉ bằng việc `docker compose stop` hoạt động tốt.

Đối với môi trường có yêu cầu cao, cần thực hành khôi phục tại sandbox, giám sát WAL/checkpoint, kiểm tra backup và cân nhắc replication/HA. Không thực hiện thí nghiệm rút điện hoặc SIGKILL database production chỉ để “chứng minh”.

## 11. Dừng worker/consumer mà không mất hoặc nhân đôi công việc

Ví dụ một queue worker xử lý đơn hàng:

```text
Nhận message M
    |
    +--> Bắt đầu transaction
    |      |
    |      +--> Ghi DB
    |      +--> Commit
    |
    +--> Ack message
    |
    +--> Chờ message tiếp theo
```

Nếu worker nhận SIGTERM giữa chừng, cần xác định:

1. **Ngừng nhận message mới** để giảm khối lượng còn phải hoàn tất.
2. **Hoàn tất hoặc rollback** transaction của message đang xử lý.
3. **Ack chỉ sau khi đã thực hiện bền vững** hành động cần thiết theo ngữ nghĩa queue/ứng dụng.
4. Nếu không hoàn tất kịp, để message được requeue/nack theo cơ chế broker, **không ack giả để tránh lỗi**.
5. Tạo **idempotency key** hoặc unique constraint để một message bị phát lại không gây tác động nghiệp vụ nhân đôi.

Một shutdown handler in `WORKER_EXITED_GRACEFULLY` chỉ chứng minh **handler đã chạy**, chứ không chứng minh bất kỳ yêu cầu nào ở trên đã được xử lý. Kiểm thử thật cần mô phỏng message đang xử lý, graceful stop, replay và kiểm tra kết quả DB/queue.

Đối với consumer có tác động bên ngoài DB như gọi API thanh toán, cần thiết kế transaction/outbox/idempotency của API; Docker Compose không cung cấp giao dịch phân tán chỉ bằng cách stop container có thứ tự.

## 12. Runbook dừng stack có dữ liệu thật

Mỗi hệ thống có chính sách riêng, nhưng thứ tự kiểm tra dưới đây giúp tránh nhiều lỗi thường gặp.

### 12.1. Trước khi dừng

1. **Xác định đúng môi trường**: Docker context, Compose project name, file `-f`/`--env-file`, service và host đích. Không dùng lệnh ở project sai.
2. **Xác định dữ liệu nằm ở đâu**: `docker inspect` mount của database; biết named volume, bind source và đường dẫn app thật sự ghi.
3. **Xác định thao tác định thực hiện**: bảo trì tạm thời (`stop`), nạp lại process (`restart`), thay image/config (`up` và có thể recreate), hay xóa stack (`down`).
4. **Có backup phù hợp**: lựa chọn công cụ DB để tạo backup nhất quán, kiểm tra vị trí lưu, chính sách truy cập và khả năng restore.
5. **Báo và kiểm soát traffic/job**: tạm ngừng ingest/dequeue hoặc drain instance theo hạ tầng; ngăn dữ liệu mới đi vào khi backend sắp dừng.
6. **Kiểm tra timeout**: grace period cho app/worker và DB, khả năng hoàn tất transaction dài, healthcheck và signal handlers.

Ví dụ một số lệnh quan sát **không hiển thị secret**:

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=50
docker compose ps -q db
```

Khi kiểm tra mount/stop settings của một container, có thể chọn đúng trường:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
docker inspect --format 'stop-signal={{.Config.StopSignal}} state={{.State.Status}} exit={{.State.ExitCode}}' CONTAINER_ID
```

`.Config.StopSignal` có thể trống khi đang dùng giá trị mặc định; đừng coi chuỗi trống là “Docker không gửi signal”. Tránh đăng nguyên output `docker inspect` hoặc `docker compose config --environment` lên ticket công khai vì có thể chứa credential/đường dẫn nhạy cảm.

### 12.2. Khi dừng

```bash
# Ví dụ thứ tự khi app/worker phụ thuộc db:
docker compose stop worker
docker compose stop api
docker compose stop db
```

`api` ở đây là **service minh họa của một stack lớn**, không có trong lab hai service. Trong project thật, chỉ chạy lệnh trên service đã tồn tại và phù hợp với đồ thị phụ thuộc. Đôi khi một worker cần hoàn tất việc đang chờ API; thứ tự dừng phải dựa vào kiến trúc thật.

Không buộc mọi container cùng lúc nhận SIGKILL. Đọc log sau khi stop, kiểm tra process đã thoát trong grace period và đánh dấu trạng thái bảo trì.

### 12.3. Khi khởi động lại

```bash
docker compose start db
# Chỉ start app/worker sau khi database đã sẵn sàng,
# có thể kiểm tra bằng healthcheck và truy vấn chức năng.
```

Với Compose `up -d`, `depends_on.condition: service_healthy` giúp điều phối readiness ban đầu nếu được khai báo và hỗ trợ. Nhưng `docker compose start` trên container cũ không tự cập nhật YAML. Nếu cần đổi image/config/secret, chọn workflow triển khai **có recreate và backup** thay vì chỉ restart.

### 12.4. Sau thao tác

- Xác minh service/process đã running và healthy theo healthcheck phù hợp.
- Thử kết nối DB, kiểm tra schema/migration version và một truy vấn đọc nghiệp vụ không nhạy cảm.
- Kiểm tra worker tiếp tục lấy job, không có message bị bỏ sót hoặc xử lý trùng.
- Kiểm tra log recovery, error rate, latency, queue lag và số lần restart.
- Xác nhận dữ liệu bền vững (khi có recreate) **và** backup/restore đúng chính sách.
- Ghi nhận thao tác, thời điểm, kết quả và phương án rollback/khôi phục.

## 13. Chẩn đoán khi stop/restart/down gây sự cố

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Container cần thời gian dừng rất lâu | Process chưa xử lý SIGTERM, còn child process, I/O treo hoặc transaction dài | Kiểm tra PID 1, signal, stop grace period và logs |
| `stop` hết timeout rồi process bị buộc dừng | Cleanup dài hơn thời gian chờ hoặc app kẹt | Cải thiện shutdown handler, giới hạn job, cấu hình grace phù hợp |
| Worker log không có SIGTERM marker | Shell không nhận/forward signal, process quá sớm kết thúc hoặc log không flush | Kiểm tra `command`, `exec`/`init`, trap và timeout |
| `restart` không nhận env/image mới | Restart chỉ stop/start container hiện tại | Áp cấu hình bằng `up -d`, xác minh recreate |
| `stop/start` còn file nhưng `down/up` mất file | File thuộc writable layer container cũ | Mount named volume/bind ở đúng data path |
| `down/up` mất PostgreSQL schema | Data không nằm ở named volume đúng path, dùng anonymous volume, đổi project name/volume | Xem Compose `volumes`, Docker inspect mounts và tên volume thực |
| `down -v` làm mất DB | Volume do project quản lý đã bị xóa | Dừng thao tác, dùng quy trình restore từ backup nếu có |
| DB báo recovery sau restart đột ngột | Trước đó không shutdown clean hoặc host/process bị kill | Đọc log PostgreSQL, xác minh recovery và tính nhất quán |
| API kết nối DB thất bại sau `restart db` | Connection pool cũ mất kết nối; chưa reconnect | Cài retry/timeouts và kiểm tra readiness sau phục hồi |
| Một message được xử lý hai lần sau restart | Worker ack không nhất quán, broker redelivery | Dùng idempotency/transaction/outbox và quản lý ack đúng |
| Named volume vẫn còn nhưng data sai | Ứng dụng ghi sai, migration lỗi hoặc transaction logic | Restore từ backup nếu cần; sửa logic, không chỉ restart |
| Docker daemon lên nhưng service không tự chạy | Restart policy/điều kiện manual stop, container đã bị remove | Kiểm tra `restart`, `stop`/`down` và trạng thái Engine |
| Docker Desktop host không thấy data ở một thư mục local | Dữ liệu là named volume nằm trong VM/daemon | Dùng Docker volume tooling và backup đúng cách |
| `psql` không kết nối được ngay sau start | DB đang boot/recovery, chưa healthy | Đợi readiness và kiểm tra logs; không vội xóa volume |

### 13.1. Quy trình điều tra nhanh

```text
Sau stop/restart/down, ứng dụng thiếu dữ liệu?
   |
   +-- Container cũ còn tồn tại không?
   |      |
   |      +-- Có --> kiểm tra trạng thái process, mount, app data path
   |      |
   |      +-- Không --> writable layer cũ đã mất
   |
   +-- File/database nằm trên mount loại nào?
   |      |
   |      +-- Named volume --> kiểm tra tên volume và project/daemon
   |      +-- Bind mount  --> kiểm tra host path và quyền
   |      +-- Anonymous   --> có được mount lại đúng volume không?
   |      +-- Tmpfs       --> dữ liệu tạm, không lưu qua stop
   |
   +-- Có data nhưng không đọc được?
          |
          +-- Kiểm tra DB startup, permissions, schema, recovery logs
          +-- Không xóa volume hoặc chạy migration bừa để thử
          +-- Nếu data hỏng: dùng quy trình restore được kiểm chứng
```

### 13.2. Những hành động nên tránh lúc chưa rõ nguyên nhân

- Không tự chạy `docker compose down -v` hay `docker volume prune`.
- Không sửa trực tiếp file database trong `Mountpoint` của volume khi DB đang chạy.
- Không lặp `kill -9` để “đẩy nhanh” việc dừng transaction.
- Không copy sống nguyên data directory PostgreSQL rồi giả định đó là backup nhất quán.
- Không commit credential vào YAML hoặc in `docker inspect` toàn bộ để chia sẻ công khai.
- Không chuyển mount path/database version tùy tiện khi upgrade image.
- Không khẳng định dữ liệu an toàn chỉ vì container hiện `running`.

## 14. Câu hỏi thường gặp

### 14.1. “`docker compose restart db` có làm mất database không?”

Thông thường **không**, nếu PostgreSQL lưu dữ liệu ở named volume/bind mount đúng đường dẫn và không có sự cố khác. `restart` dừng rồi start cùng container, không xóa volume. Tuy nhiên, thao tác này **có thể gián đoạn các transaction và kết nối đang hoạt động**; cần graceful shutdown, reconnect và backup phù hợp.

### 14.2. “`docker compose stop` có làm mất file trong lớp ghi không?”

Không chỉ vì lệnh stop: container vẫn tồn tại, writable layer vẫn còn. File đó có thể mất khi container bị **remove/recreate**, ví dụ sau `down`/`up`, vì lớp ghi thuộc về container cũ. Vì vậy không lưu upload/database quan trọng vào writable layer.

### 14.3. “`docker compose down` có làm mất named volume không?”

**Không theo mặc định.** `down` xóa container/network do project quản lý, còn named volume được khai báo thường tồn tại. Nhưng `down --volumes` có thể xóa named volume thuộc phạm vi project. Volume external có quy tắc quản lý riêng. Cần kiểm tra Docker context, project name và dữ liệu thật trước khi thao tác.

### 14.4. “Có named volume thì có thể tắt DB bằng SIGKILL bất kỳ lúc nào không?”

Không nên. Volume bảo vệ vòng đời file khi container bị thay thế, **không bảo đảm** mọi thao tác đang ghi đã commit hoặc backup đã tồn tại. PostgreSQL có WAL/crash recovery nhưng không thay thế shutdown đúng quy trình hay thiết kế phục hồi dữ liệu.

### 14.5. “Cần dừng Docker daemon để thử `unless-stopped` không?”

Không cần trong bài lab này. Thử restart daemon trên máy dùng chung có thể ảnh hưởng nhiều project khác. Nếu cần kiểm tra hành vi `always`/`unless-stopped` qua daemon reboot, dùng máy/VM thử nghiệm riêng và làm theo runbook quản trị Docker.

### 14.6. “Tại sao `docker compose restart` không cập nhật biến môi trường?”

Vì nó start lại **container hiện có**, với cấu hình container hiện hành. Muốn Compose áp thay đổi trong `compose.yaml` hoặc thay image, dùng quy trình `docker compose up -d` có kiểm tra model và recreate khi cần; luôn đánh giá writable layer/volume trước khi recreate.

## 15. Checklist trước và sau khi dừng

- [ ] Tôi đã chọn đúng Docker context, Compose project và service đang thao tác.
- [ ] Tôi biết mình cần **stop**, **restart**, **up/recreate** hay **down** và hiểu tác động khác nhau.
- [ ] Tôi **không** dùng `down -v` nếu có dữ liệu cần giữ hoặc chưa có backup/restore được xác minh.
- [ ] Dữ liệu ứng dụng/database quan trọng nằm trên volume/bind mount **đúng đường dẫn**, không phải writable layer.
- [ ] Có bản backup nhất quán với chính sách bảo vệ, có khả năng restore, không chỉ “volume còn”.
- [ ] Process nhận được stop signal và có handler graceful; PID 1/shell/child processes được thiết kế đúng.
- [ ] `stop_grace_period` đủ cho cleanup quan trọng nhưng có giới hạn; không dùng SIGKILL mặc định cho bảo trì DB.
- [ ] Worker dừng nhận job mới, xử lý ack/rollback/idempotency và ngữ nghĩa message replay.
- [ ] API không nhận thêm traffic khi shutdown, hoặc có cơ chế drain của hạ tầng phù hợp.
- [ ] Database và dependent services có thứ tự dừng/khởi động đã được kiểm chứng.
- [ ] Tôi biết `restart` không tự nạp cấu hình Compose mới; recreate có thể làm mất writable layer.
- [ ] Restart policy không tự giải quyết dữ liệu hỏng, healthcheck unhealthy hoặc lỗi logic ứng dụng.
- [ ] Tôi đã kiểm tra logs, Docker container status, healthcheck và mã thoát thay vì chỉ xem “đang chạy”.
- [ ] Sau khởi động, tôi xác nhận một truy vấn DB/kiểm thử chức năng không nhạy cảm thành công.
- [ ] Tôi đã kiểm tra queue lag, retry, lỗi kết nối và trạng thái transaction sau thao tác.
- [ ] Tôi không in secret, sửa trực tiếp volume filesystem hoặc dọn Docker volumes ngoài phạm vi dự án.

**Câu hỏi tự kiểm tra**

1. Vì sao `stop/start` giữ writable layer còn `down/up` thường mất writable layer cũ?
2. Thứ tự Docker dừng container bằng tín hiệu và timeout diễn ra thế nào? Sau grace period điều gì có thể xảy ra?
3. Tại sao việc dùng `/bin/sh -c "my-app"` có thể khiến signal handling khác với `exec my-app`?
4. `init: true` giúp tiến trình trong container điều gì và tại sao nó không thay thế shutdown handler?
5. Vì sao ghi một dòng PostgreSQL bằng transaction rồi thấy nó sau `restart` không đủ chứng minh đã có backup?
6. Nếu chạy `docker compose down -v` trên stack PostgreSQL dùng named volume, rủi ro cụ thể nào cần cảnh báo?
7. Vì sao một worker có thể xử lý trùng một message sau khi restart, ngay cả khi có graceful shutdown?
8. Khác biệt giữa `docker compose restart` và `docker compose up -d` khi sửa image/biến môi trường là gì?
9. Lý do nào khiến bạn nên dừng worker/API nhận request mới trước khi dừng PostgreSQL?
10. Sau khi database restart, vì sao API vẫn cần retry/reconnect dù ban đầu có `depends_on: condition: service_healthy`?
11. Vì sao không nên chỉ copy trực tiếp thư mục dữ liệu PostgreSQL đang chạy để coi là backup?
12. Khi thấy container stop không hoàn tất đúng thời gian, cần điều tra những điều gì trước khi dùng SIGKILL?

## Tài liệu tham khảo chính thức

- [Docker Compose CLI — stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker Compose CLI — start](https://docs.docker.com/reference/cli/docker/compose/start/)
- [Docker Compose CLI — restart](https://docs.docker.com/reference/cli/docker/compose/restart/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — cp](https://docs.docker.com/reference/cli/docker/compose/cp/)
- [Compose Specification — services: stop_grace_period, stop_signal](https://docs.docker.com/reference/compose-file/services/#stop_grace_period)
- [Compose Specification — services: init](https://docs.docker.com/reference/compose-file/services/#init)
- [Compose Specification — services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker — Stop containers](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker Engine — Volume storage](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [PostgreSQL — Reliability and Write-Ahead Log](https://www.postgresql.org/docs/current/wal-reliability.html)
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html)
- [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html)

**Ghi nhớ:** `stop` dừng **container hiện có**, `restart` dừng rồi chạy lại **chính container đó**, còn `down` dừng **và xóa container/network** của project nhưng thường giữ named volume; `down -v` có thể xóa cả dữ liệu volume. Dừng an toàn bắt đầu từ **SIGTERM, grace period và handler đúng**, tiếp tục bằng **transaction/storage đúng**, và kết thúc ở **kiểm tra dữ liệu cùng backup/restore**. Không đánh đồng “container đã dừng”, “volume còn tồn tại” và “dữ liệu chắc chắn không hỏng”.
