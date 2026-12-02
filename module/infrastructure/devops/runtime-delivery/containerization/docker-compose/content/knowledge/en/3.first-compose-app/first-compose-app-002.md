# Chạy ứng dụng bằng docker compose up và chế độ tách terminal

## 1. Mục tiêu của bài học

Trong chương **Ứng dụng Compose đầu tiên** thuộc module **DEVOPS_DOCKER_COMPOSE**, chúng ta sẽ chạy một ứng dụng gồm nhiều container bằng lệnh `docker compose up`. Đây là thao tác nền tảng để dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo: Docker Compose đọc khai báo service, tạo network và volume, cung cấp biến môi trường, thực hiện healthcheck và khởi chạy các container cần thiết.

Sau bài học, bạn có thể:

- Chạy stack với `docker compose up` để theo dõi log ngay trong terminal.
- Chạy stack với `docker compose up -d` (hay `--detach`) để lấy lại quyền sử dụng terminal mà các container vẫn tiếp tục hoạt động.
- Hiểu chính xác tác dụng của `Ctrl+C` trong chế độ gắn terminal, so với `Ctrl+C` khi chỉ đang theo dõi log bằng `docker compose logs -f`.
- Kiểm tra service, đọc log, thực thi lệnh bên trong container và quản lý vòng đời bằng `ps`, `logs`, `exec`, `stop`, `start` và `down`.
- Phân biệt dữ liệu trong container với dữ liệu trên named volume; xử lý lỗi thường gặp về cổng, cấu hình và healthcheck.

> **Phạm vi:** Bài này sử dụng **Docker Compose V2** với cú pháp `docker compose` (có dấu cách). Các lệnh được thực thi tại thư mục chứa `compose.yaml`; Docker Engine phải đang chạy.

## 2. Chuẩn bị stack thực hành

Để quan sát rõ việc khởi động theo phụ thuộc, ta dựng hai service:

- `db`: PostgreSQL lưu dữ liệu trong named volume `pgdata` và có healthcheck.
- `adminer`: giao diện quản trị cơ sở dữ liệu trên trình duyệt, chỉ khởi động sau khi `db` báo healthy.

Mô hình hoạt động:

```mermaid
flowchart LR
    B["Trình duyệt trên máy của bạn"] -->|"localhost:8080"| A["adminer :8080"]
    subgraph P["Dự án Compose: first-compose-app"]
        A -->|"DNS nội bộ: db:5432"| D["db: PostgreSQL"]
        D --> V[("Volume: pgdata")]
    end
```

### 2.1. Kiểm tra Docker và Compose

Mở terminal, chạy:

```bash
docker version
docker compose version
```

`docker version` cho biết Docker CLI có kết nối tới Docker Engine hay không; `docker compose version` xác nhận Compose plugin đã có. Nếu Engine chưa chạy, khởi động Docker Desktop hoặc Docker daemon phù hợp trước khi thực hành.

Tạo thư mục `first-compose-app` và đặt **hai file** `compose.yaml`, `.env` trong đó. Có thể tạo thư mục bằng:

```bash
mkdir first-compose-app
cd first-compose-app
```

### 2.2. Khai báo ứng dụng trong compose.yaml

Nội dung `compose.yaml`:

```yaml
name: first-compose-app

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set_DB_PASSWORD_in_.env}
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 12

  adminer:
    image: adminer:4
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

volumes:
  pgdata:

networks:
  backend:
```

Nội dung `.env` **để thực hành trên máy cá nhân**:

```dotenv
DB_PASSWORD=local_demo_change_me
ADMINER_PORT=8080
```

Giữ `.env` ngoài Git và không dùng mật khẩu minh họa này ở môi trường thực. Ở môi trường cần bảo vệ thông tin nhạy cảm, hãy xem xét secret từ file hoặc hệ thống quản lý secret. **`.env` không tự động là kho bí mật**; giá trị được thay vào `environment` vẫn có thể xuất hiện trong metadata container.

| Thành phần trong cấu hình | Ý nghĩa khi chạy `up` |
|---|---|
| `services` | Hai container ứng với hai service `db` và `adminer` được tạo/khởi động. |
| `image` | Docker dùng image tại máy hoặc pull từ registry nếu cần. |
| `environment` | Truyền cấu hình cho tiến trình trong container; `${...}` được Compose nội suy trước khi khởi tạo container. |
| `ports` | Cổng 8080 của Adminer được đưa ra địa chỉ loopback 127.0.0.1 của host; PostgreSQL không cần mở cổng ra host. |
| `networks` | Cùng kết nối `backend` nên Adminer truy cập PostgreSQL qua tên DNS service `db`. |
| `volumes` | Thư mục dữ liệu PostgreSQL được gắn với named volume `pgdata` để giữ dữ liệu qua các lần tạo lại container. |
| `healthcheck` | Docker thực thi `pg_isready` định kỳ để xác định PostgreSQL có đang nhận kết nối. |
| `depends_on: condition: service_healthy` | Compose chờ `db` healthy rồi mới khởi tạo/khởi chạy `adminer` trong thao tác khởi động. |

**Lưu ý về phụ thuộc:** `depends_on` ở đây giúp điều phối *lúc khởi động*, không bảo đảm database luôn sẵn sàng. Khi kết nối tới database bị gián đoạn trong quá trình chạy, ứng dụng thực tế vẫn cần cơ chế thử lại (retry/backoff). `pg_isready` cũng chỉ kiểm tra khả năng nhận kết nối, không thay thế kiểm thử nghiệp vụ.

Trước khi chạy, kiểm tra cú pháp và biến đã được khai báo:

```bash
docker compose config --quiet
```

Không có output và mã thoát thành công nghĩa là Compose đã phân tích được cấu hình; lệnh này **chưa** chứng minh image chạy tốt hay service đã healthy. Nếu muốn xem cấu hình đã nội suy, dùng `docker compose config`, nhưng tránh chia sẻ output vì nó có thể chứa mật khẩu từ biến môi trường.

## 3. Chạy gắn terminal: docker compose up

Tại đúng thư mục chứa hai file, chạy:

```bash
docker compose up
```

Docker Compose sẽ lần lượt thực hiện những việc cần thiết:

1. Đọc và hợp nhất cấu hình Compose của dự án; nội suy biến như `DB_PASSWORD`.
2. Dùng image có sẵn hoặc tải image còn thiếu; tạo network `backend` và named volume `pgdata` nếu chưa tồn tại.
3. Tạo container cho các service hoặc tái tạo container khi cấu hình/image thay đổi và cần áp dụng.
4. Khởi động `db`, theo dõi healthcheck và khởi động `adminer` khi điều kiện phụ thuộc được thỏa mãn.
5. **Gắn terminal hiện tại vào luồng log tổng hợp** của các service; lệnh tiếp tục chạy ở foreground.

Bạn sẽ thấy log của các service có tiền tố gần tương tự `db-1 |` và `adminer-1 |`. Thông tin và thứ tự log thực tế tùy phiên bản image và thời điểm khởi động.

Sau khi các service sẵn sàng, mở `http://localhost:8080` trên máy đang chạy Docker. Tại Adminer, chọn hệ quản trị **PostgreSQL**, server `db`, user `appuser`, mật khẩu trong `.env` và database `appdb`. Nếu đặt `ADMINER_PORT` khác 8080 thì thay bằng cổng tương ứng.

### Ctrl+C trong cửa sổ docker compose up làm gì?

Khi `docker compose up` đang gắn terminal, nhấn **`Ctrl+C`** để yêu cầu Compose dừng các container của ứng dụng một cách có kiểm soát rồi kết thúc lệnh. Terminal trả lại dấu nhắc. Các container có thể vẫn tồn tại ở trạng thái stopped/exited; network và named volume không bị xóa chỉ vì bạn nhấn `Ctrl+C`.

Kiểm tra:

```bash
docker compose ps --all
```

Điểm cần nhớ: việc terminal đang hiển thị log khi chạy `up` không có nghĩa container chỉ là một dòng lệnh tạm thời; tuy vậy, thao tác ngắt lệnh `up` **ở chế độ gắn terminal** sẽ khiến Compose dừng stack. Điều này khác với chạy detached.

## 4. Chạy nền: docker compose up -d

Sau khi đã dừng lệnh `up` ở mục trước, chạy:

```bash
docker compose up -d
```

`-d` là viết tắt của `--detach`. Compose tạo/khởi động các service theo khai báo, nhưng sau khi xử lý việc khởi động, lệnh **trả terminal về cho bạn** thay vì tiếp tục chiếm terminal để hiển thị log. Container vẫn chạy trong Docker Engine, kể cả khi bạn đóng cửa sổ terminal, miễn Docker Engine và host vẫn hoạt động bình thường.

Không nên hiểu “lệnh đã trả prompt” là toàn bộ ứng dụng đã sẵn sàng về nghiệp vụ. Có thể một service còn đang `starting`, healthcheck chưa hoàn tất hoặc ứng dụng mới khởi tạo tài nguyên.

Kiểm tra service và trạng thái:

```bash
docker compose ps
docker compose ps --all
```

Với stack mẫu, `db` thường chuyển từ trạng thái khởi động sang `healthy` sau khi PostgreSQL sẵn sàng; `adminer` sẽ được chạy theo điều kiện phụ thuộc. Nếu service bị thoát hoặc không thể khởi động, `ps --all` giúp thấy các container đã dừng.

### Xem log của container đang chạy nền

```bash
docker compose logs --tail=50
docker compose logs -f --tail=50
docker compose logs -f db
```

- `logs --tail=50` hiển thị 50 dòng log gần nhất cho mỗi service, rồi kết thúc.
- `logs -f` tiếp tục theo dõi log mới, tương tự trải nghiệm xem log khi chạy foreground.
- `logs -f db` giới hạn log vào service `db`.

**Khác biệt quan trọng:** Nhấn `Ctrl+C` khi đang chạy **`docker compose logs -f`** chỉ dừng việc theo dõi log. Các container đã khởi chạy bằng `up -d` **không bị dừng**. Hãy mở terminal khác và thử `docker compose ps` để tự kiểm chứng.

### Chạy lệnh bên trong service

Khi database đã chạy, kiểm tra kết nối bằng công cụ `psql` có sẵn trong image PostgreSQL:

```bash
docker compose exec db psql -U appuser -d appdb -c "SELECT current_database();"
```

Nếu thành công, kết quả trả về tên database `appdb`. `exec` chạy một tiến trình mới trong container **đang chạy**; nó không khởi động lại service. Khi có lỗi, kiểm tra `docker compose ps --all` và `docker compose logs db` trước.

## 5. So sánh hai chế độ chạy

| Khía cạnh | `docker compose up` | `docker compose up -d` |
|---|---|---|
| Chế độ lệnh | Gắn với terminal (attached/foreground). | Tách terminal (detached/background). |
| Sau khi khởi động | Tiếp tục hiện log và giữ terminal bận. | Trả prompt để tiếp tục nhập lệnh. |
| Xem log | Log xuất hiện trực tiếp trong cửa sổ đang chạy. | Dùng `docker compose logs` hoặc `logs -f`. |
| `Ctrl+C` khi lệnh đang chạy | Compose dừng các container trong stack. | Lệnh `up -d` thường đã kết thúc; `Ctrl+C` của `logs -f` không dừng container. |
| Thời điểm nên dùng | Muốn quan sát log trực tiếp khi thử nghiệm lỗi, chạy thử lần đầu. | Cần dịch vụ chạy lâu trong lúc dùng tiếp terminal, lập trình, thử API hoặc chạy kiểm thử. |
| Dữ liệu trên volume | Vẫn tồn tại sau stop thông thường. | Vẫn tồn tại sau stop thông thường. |

Hai lệnh cùng đọc **một file Compose** và tạo cùng loại tài nguyên. Cờ `-d` thay đổi cách Compose gắn với terminal; nó **không** biến stack thành cụm nhiều node, không thêm khả năng chịu lỗi và không thay thế cơ chế healthcheck hay restart policy.

## 6. Quản lý vòng đời sau khi đã chạy

Từ thư mục dự án, các lệnh sau dùng cùng cấu hình và project name (`first-compose-app` trong ví dụ):

| Lệnh | Tác dụng | Điều cần nhớ |
|---|---|---|
| `docker compose up -d` | Tạo/khởi động và cập nhật container khi cần. | Phù hợp để áp dụng thay đổi cấu hình Compose. |
| `docker compose ps --all` | Liệt kê cả container đang chạy và đã dừng trong dự án. | Kiểm tra tên service, trạng thái, cổng được publish. |
| `docker compose logs -f adminer` | Theo dõi log service Adminer. | `Ctrl+C` chỉ ngắt theo dõi log. |
| `docker compose stop` | Dừng container của dự án. | Không xóa container, network hoặc named volume. |
| `docker compose start` | Khởi động lại các container đã được tạo trước đó. | Không tạo container mới, không áp dụng cấu hình Compose đã sửa. |
| `docker compose restart db` | Khởi động lại container service `db` hiện có. | Không cập nhật biến môi trường hay cấu hình mới trong file. |
| `docker compose down` | Dừng và xóa container cùng network do Compose tạo cho dự án. | Theo mặc định **không xóa named volume** `pgdata`. |
| `docker compose down --volumes` | Xóa thêm các volume khai báo của dự án. | **Mất dữ liệu** trên named volume; chỉ dùng khi muốn reset môi trường. |

Thử chuỗi thao tác an toàn:

```bash
docker compose stop
docker compose ps --all
docker compose start
docker compose ps
docker compose down
docker compose up -d
```

Sau `down` rồi `up -d`, Compose tạo lại các container và network cần thiết; database vẫn dùng named volume `pgdata` đã có. Đó là lý do giữ được dữ liệu ngay cả khi container cũ đã bị xóa. Hãy dùng `down --volumes` **chỉ** khi chắc chắn dữ liệu thử nghiệm không còn cần thiết.

### Khi thay đổi file Compose thì chạy lệnh gì?

Nếu đổi `ADMINER_PORT=8080` thành `ADMINER_PORT=8081` trong `.env`, chạy:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

Compose sẽ dùng cấu hình đã nội suy ở lần gọi mới và cập nhật container khi cần; sau đó truy cập `http://localhost:8081`. Nếu cổng cũ vẫn hiện, kiểm tra xem có biến môi trường shell đang ghi đè `.env`, và kiểm tra output `docker compose ps`.

Để yêu cầu **tái tạo** container kể cả khi Compose không phát hiện thay đổi cần áp dụng, có thể dùng `docker compose up -d --force-recreate`. Việc tái tạo container không tự xóa named volume.

Khi service có trường `build:` trỏ tới Dockerfile, có thể dùng `docker compose up -d --build` để build image trước khi khởi động. **Stack mẫu chỉ dùng `image:`**, vì vậy `--build` không thêm giá trị ở ví dụ này.

> **Đặc điểm của PostgreSQL:** Biến `POSTGRES_USER`, `POSTGRES_DB` và `POSTGRES_PASSWORD` được image dùng để **khởi tạo** database khi thư mục dữ liệu còn trống. Thay `DB_PASSWORD` sau khi volume `pgdata` đã có dữ liệu **không tự đổi mật khẩu** của user PostgreSQL đã tạo. Muốn đổi mật khẩu cho database đang có dữ liệu, hãy thực hiện thao tác quản trị SQL phù hợp thay vì xóa volume.

## 7. Chẩn đoán các lỗi thường gặp

### a. Không tìm thấy file cấu hình

Thông báo như `no configuration file provided` thường xuất hiện khi bạn chạy lệnh không đúng thư mục hoặc không truyền file. Hãy trở lại thư mục có `compose.yaml`; nếu muốn chỉ rõ file, dùng:

```bash
docker compose -f compose.yaml up -d
```

### b. Không thể kết nối Docker Engine

Nếu Docker CLI báo không kết nối được daemon, kiểm tra Docker Desktop hoặc dịch vụ Docker Engine. `docker compose version` xác nhận plugin Compose, còn `docker version` giúp nhận ra sự cố kết nối với Engine.

### c. Cổng 8080 đã được dùng

Nếu service `adminer` báo lỗi bind/publish port, một tiến trình khác có thể đang nghe trên `127.0.0.1:8080`. Đổi `ADMINER_PORT=8081` trong `.env` rồi chạy `docker compose up -d` và truy cập địa chỉ mới.

### d. Service không chạy hoặc không healthy

Dùng:

```bash
docker compose ps --all
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
```

Nếu `db` chưa healthy, Compose có thể chưa khởi động được `adminer` vì điều kiện `depends_on`. Kiểm tra log lỗi khởi tạo database, cấu hình mật khẩu, tài nguyên host hoặc vấn đề volume. Healthcheck báo lỗi nhiều lần không đồng nghĩa Docker Compose tự sửa được lỗi ứng dụng.

### e. Mở được Adminer nhưng không đăng nhập được database

Trong Adminer, server phải là **`db`** (tên service trong network Compose), không phải `localhost`. `localhost` ở bên trong container Adminer trỏ về chính container đó. Kiểm tra user `appuser`, database `appdb` và mật khẩu đã dùng lúc khởi tạo volume PostgreSQL. Nếu đã sửa `DB_PASSWORD` sau khi database khởi tạo, lưu ý giới hạn nêu ở mục 6.

### f. Thấy mất dữ liệu khi tạo lại stack

Phân biệt `docker compose down` với `docker compose down --volumes`. Trong ví dụ, dữ liệu chỉ bền vững nhờ thư mục PostgreSQL được mount vào `pgdata`. Dữ liệu ghi ở các đường dẫn khác bên trong container mà không có volume có thể mất khi container bị tái tạo.

## 8. Bài thực hành tự kiểm tra

**Bài A – Foreground và `Ctrl+C`**

1. Chạy `docker compose up` và theo dõi log cho đến khi database sẵn sàng.
2. Mở giao diện Adminer, sau đó nhấn `Ctrl+C` ở terminal đang chạy `up`.
3. Dùng `docker compose ps --all` và giải thích vì sao container đã dừng nhưng vẫn còn tồn tại.

**Bài B – Detached và xem log**

1. Chạy `docker compose up -d`; kiểm tra cổng Adminer bằng `docker compose ps`.
2. Chạy `docker compose logs -f db` và nhấn `Ctrl+C`.
3. Chạy lại `docker compose ps`. **Kết quả mong đợi:** `db` vẫn chạy; chỉ tiến trình theo dõi log đã kết thúc.

**Bài C – Volume và vòng đời**

1. Trên Adminer, đăng nhập PostgreSQL và tạo một bảng nhỏ trong `appdb`.
2. Chạy `docker compose down` rồi `docker compose up -d`.
3. Đăng nhập lại và xác nhận bảng vẫn tồn tại nhờ volume `pgdata`. Không dùng `down --volumes` khi muốn giữ dữ liệu.

**Bài D – Cập nhật cổng**

1. Đổi `ADMINER_PORT` từ `8080` sang `8081` trong `.env`.
2. Chạy `docker compose config --quiet` rồi `docker compose up -d`.
3. Kiểm tra `docker compose ps` và truy cập Adminer ở cổng mới; giải thích vì sao `docker compose start` đơn thuần không đủ để áp dụng thay đổi này.

## 9. Ghi nhớ

- **`docker compose up`** tạo/khởi động stack và gắn terminal để hiển thị log; **`Ctrl+C` ở phiên `up` này dừng container**.
- **`docker compose up -d`** chạy stack ở chế độ tách terminal. Xem log bằng **`docker compose logs -f`**; `Ctrl+C` ở phiên xem log không dừng container.
- **`stop` giữ container**, **`start` khởi động container đã tồn tại**, còn **`down` xóa container/network của dự án**. Named volume được giữ theo mặc định và chỉ bị xóa khi có yêu cầu tương ứng như `down --volumes`.
- Compose giúp tái tạo nhiều service cùng network, volume, biến môi trường và healthcheck; ứng dụng vẫn cần xử lý lỗi kết nối và quản lý secrets/dữ liệu bền vững phù hợp với môi trường sử dụng.
