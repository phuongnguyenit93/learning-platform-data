# Phân biệt up, create và start trong vòng đời ứng dụng

Trong chương **Vòng đời và lệnh CLI**, ba lệnh Docker Compose dễ bị nhầm là `docker compose up`, `docker compose create` và `docker compose start`. Cả ba đều làm việc với các service được khai báo trong `compose.yaml`, nhưng **mục đích và điều kiện thực hiện khác nhau**:

- **`up`**: đưa stack về mô hình service đang chạy theo cấu hình hiện tại; có thể tạo container mới hoặc tạo lại container cần cập nhật.
- **`create`**: chuẩn bị các container từ mô hình Compose nhưng **chưa khởi động** chúng.
- **`start`**: khởi động các container Compose **đã được tạo trước đó**; không tạo container còn thiếu và không áp dụng các thay đổi cấu hình.

Hiểu khác biệt này giúp bạn chọn lệnh đúng trong môi trường phát triển, kiểm thử tích hợp và vận hành nhiều container, nhất là khi stack có network, volume, biến môi trường, secret, healthcheck và quan hệ phụ thuộc.

## 1. Tư duy vòng đời: mô hình khác container đang tồn tại

Docker Compose sử dụng tệp khai báo để mô tả **trạng thái mong muốn**. Docker Engine lưu **trạng thái thực tế** dưới dạng container, network, volume, image, mount và trạng thái chạy. Hai lớp này không tự đồng bộ chỉ vì bạn sửa YAML.

Một service có thể đi qua các tình trạng:

1. **Chưa có container**: định nghĩa có trong YAML nhưng Docker Engine chưa tạo đối tượng container tương ứng.
2. **Created**: container đã được tạo với cấu hình image, network, mount, môi trường và cổng; tiến trình ứng dụng **chưa chạy**.
3. **Running**: container đã được khởi động; ứng dụng bên trong có thể cần thời gian để sẵn sàng.
4. **Exited/Stopped**: container còn tồn tại nhưng tiến trình đã kết thúc hoặc được yêu cầu dừng.
5. **Removed**: container đã bị xóa; có thể vẫn còn named volume chứa dữ liệu và image trong cache.

~~~mermaid
flowchart LR
    A["Chưa có container"] -->|"docker compose create"| B["Created"]
    B -->|"docker compose start"| C["Running"]
    A -->|"docker compose up -d"| C
    B -->|"docker compose up -d"| C
    C -->|"docker compose stop"| D["Stopped / Exited"]
    D -->|"docker compose start"| C
    D -->|"docker compose up -d"| C
    C -->|"docker compose down"| A
    D -->|"docker compose down"| A
    C -->|"Sửa cấu hình + docker compose up -d"| E["Container được tạo lại khi cần"]
    E --> C
~~~

Sơ đồ là mô hình đơn giản để học. **Trạng thái thực tế có thể có nhiều container cho một service**, container có thể tự thoát do lỗi, hoặc đạt trạng thái `running` nhưng healthcheck báo `unhealthy`. Khi `up` tạo lại container, container ID mới khác ID cũ; network hoặc named volume có thể được sử dụng lại.

### Vì sao “Created” chưa phải “Ready”?

Một container được tạo ở trạng thái `created` đã có cấu hình chạy nhưng chưa có tiến trình ứng dụng đang phục vụ. Khi container đã `running`, tiến trình đang hoạt động nhưng ứng dụng vẫn có thể chưa sẵn sàng nhận kết nối. **Healthy** là kết quả của phép thử do `healthcheck` khai báo, không đồng nhất với Running.

Ví dụ, PostgreSQL có thể đang khởi động và chưa nhận kết nối; hoặc Nginx đã running nhưng endpoint nghiệp vụ chưa sẵn sàng. Vì vậy sau `start` hoặc `up`, cần quan sát `docker compose ps` và `docker compose logs`, hay chờ healthcheck khi cần.

## 2. Bảng so sánh: up, create và start

| Tiêu chí | `docker compose up` | `docker compose create` | `docker compose start` |
| --- | --- | --- | --- |
| Mục tiêu | Tạo/cập nhật và chạy stack theo cấu hình | Tạo container từ mô hình, **chưa chạy** | Chạy lại container **đã tồn tại** |
| Khi chưa có container | Tạo và khởi động | Tạo, để trạng thái created | Không có container để khởi động |
| Khi container đã dừng | Khởi động và áp dụng cấu hình cần thiết | Chuẩn bị/tạo lại nếu cần, **không chạy** | Khởi động container cũ |
| Khi sửa YAML (image, cổng, environment...) | Có thể tạo lại container để áp dụng | Có thể chuẩn bị lại container theo cấu hình và tùy chọn | **Không áp dụng** thay đổi vào container cũ |
| Có chạy tiến trình ứng dụng sau lệnh? | Có, trừ khi dùng tùy chọn không khởi động | Không | Có |
| Quan sát log trực tiếp mặc định | `up` không có `-d` gắn vào log | Không | Không gắn log liên tục |
| Dùng khi nào | Dựng môi trường lần đầu, cập nhật stack | Chuẩn bị container cho bước chạy sau | Tiếp tục stack đã `stop`, không đổi cấu hình |

**Quy tắc chọn nhanh:** muốn đảm bảo service được tạo và chạy theo `compose.yaml` hiện tại, dùng `up`; muốn tạo sẵn container mà chưa chạy, dùng `create`; muốn bật lại container từng dừng mà không thay đổi cấu hình, dùng `start`.

### Các lệnh khác dễ bị nhầm

- `docker compose stop`: dừng container hiện có **nhưng giữ container**.
- `docker compose restart`: khởi động lại container hiện có, **không áp dụng YAML mới**.
- `docker compose down`: dừng và **xóa container cùng network** Compose quản lý; mặc định **giữ named volume**.
- `docker compose build`: build image cho service có `build`, chưa phải khởi động cả stack.
- `docker compose run`: tạo container chạy tác vụ một lần theo service; mục đích khác với `up` duy trì các service của stack.
- `docker compose exec`: chạy lệnh **bên trong container đang chạy**, không phải lệnh tạo hoặc khởi động container mới.

## 3. Môi trường thực hành PostgreSQL + Adminer

Ta dùng stack hai service để quan sát rõ trạng thái created, running và stopped. PostgreSQL có named volume lưu dữ liệu, mật khẩu được cấp qua secret file và healthcheck; Adminer phụ thuộc DB để truy cập từ trình duyệt. Các ví dụ phù hợp với môi trường phát triển hoặc kiểm thử tích hợp, không phải cấu hình production đầy đủ.

**Yêu cầu:** Docker Engine/Docker Desktop và Docker Compose CLI v2 hoạt động. Xác minh bằng:

~~~bash
docker compose version
docker info
~~~

Tạo thư mục lab:

~~~text
compose-lifecycle-lab/
├── compose.yaml
├── .env
└── secrets/
    └── db_password.txt
~~~

Nội dung `compose.yaml`:

~~~yaml
name: compose-lifecycle-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${DB_USER:-demo}
      POSTGRES_DB: ${DB_NAME:-demo_db}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:4
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Nội dung `.env`:

~~~dotenv
DB_USER=demo
DB_NAME=demo_db
ADMINER_PORT=8080
~~~

Tạo `secrets/db_password.txt` chứa một mật khẩu mạnh trên một dòng. Không đưa tệp mật khẩu vào Git; thêm `secrets/` vào `.gitignore` và bảo vệ quyền đọc file. Secret từ file cục bộ được mount trong container được cấp quyền; nó không tự biến thành kho secret mã hóa hoặc dịch vụ Docker Swarm secret.

**Đọc cấu hình trước khi chạy:**

~~~bash
docker compose config -q
docker compose config
docker compose config --services
~~~

- `config -q` giúp phát hiện lỗi cú pháp/schema cơ bản mà không in toàn bộ cấu hình.
- `config` cho thấy mô hình sau nội suy các giá trị từ `.env`; lệnh này **không tạo container**.
- `--services` liệt kê `db` và `adminer`, là tên logic để tham chiếu trong lệnh Compose.
- `.env` phục vụ nội suy `${...}`; không tự động đưa tất cả biến vào container nếu chúng không được khai báo tại `environment` hoặc `env_file`.

Các phần quan trọng của mô hình:

| Thành phần | Điều gì diễn ra khi container chạy? |
| --- | --- |
| `services.db` | PostgreSQL chạy trên cổng nội bộ `5432`, không publish cổng ra host. |
| `services.adminer` | Web Adminer chạy cổng `8080` trong container, map ra `127.0.0.1:8080` trên host. |
| `networks.backend` | Hai service cùng network, Adminer truy cập DB qua hostname `db`. |
| `volumes.db_data` | Docker named volume gắn vào nơi PostgreSQL lưu dữ liệu, tồn tại qua lần tạo lại container. |
| `secrets.db_password` | Cấp file `/run/secrets/db_password` cho DB; image PostgreSQL đọc qua `POSTGRES_PASSWORD_FILE`. |
| `healthcheck` | `pg_isready` kiểm tra DB có chấp nhận kết nối; trả healthy/unhealthy sau khi container chạy. |
| `depends_on` | Khi Compose khởi động theo phụ thuộc, yêu cầu DB healthy trước khi khởi động Adminer. |

`$$POSTGRES_USER` và `$$POSTGRES_DB` trong healthcheck giữ dấu `$` cho shell **bên trong container**, tránh nội suy quá sớm ở máy host.

## 4. Thí nghiệm A: create tạo container nhưng chưa chạy

Trong thư mục lab, sau khi cấu hình hợp lệ:

~~~bash
docker compose create
docker compose ps -a
docker compose ps -a -q db
docker compose ps -a -q adminer
~~~

`docker compose create` chuẩn bị container theo định nghĩa các service. Nếu image chưa sẵn có, Compose cần lấy hoặc xây dựng image theo chính sách và tùy chọn tương ứng. Các tài nguyên cần thiết như network và volume có thể được chuẩn bị trong giai đoạn tạo. Nhưng **create không khởi động tiến trình PostgreSQL hoặc Adminer**.

Kết quả quan sát dự kiến:

| Hạng mục | Sau `create` |
| --- | --- |
| Container DB | Tồn tại trong Docker Engine; trạng thái `created`. |
| Container Adminer | Tồn tại; trạng thái `created`. |
| Tiến trình PostgreSQL | Chưa chạy, chưa khởi tạo database từ image. |
| Healthcheck DB | Chưa có chu kỳ kiểm tra khi tiến trình chưa chạy. |
| Cổng Adminer trên host | Chưa có ứng dụng Adminer đang phục vụ kết nối. |
| Network Compose | Được chuẩn bị để kết nối container theo cấu hình. |
| Named volume DB | Có thể đã được tạo và mount theo cấu hình, chưa có dữ liệu do tiến trình DB ghi. |

**Quan sát bằng `ps -a` thay vì chỉ `ps`:** lệnh `docker compose ps` mặc định tập trung container đang chạy; với `-a` nó cho thấy cả container đã tạo nhưng chưa chạy hoặc đã thoát. Tên container ở Compose v2 thông thường có dạng `compose-lifecycle-lab-db-1` và `compose-lifecycle-lab-adminer-1`, song hãy lấy tên thực tế từ `ps -a`.

Muốn quan sát chi tiết trạng thái bằng Docker Engine, có thể dùng:

~~~bash
docker container inspect compose-lifecycle-lab-db-1
docker network ls --filter "label=com.docker.compose.project=compose-lifecycle-lab"
docker volume ls --filter "label=com.docker.compose.project=compose-lifecycle-lab"
~~~

Trong kết quả container inspect, tìm `State.Status`, `Config.Image`, `Config.Labels`, `NetworkSettings` và `Mounts`. Đừng nhầm **container đã được tạo** với **database đã chạy**: chưa thể chạy `docker compose exec db ...` khi DB vẫn `created`, vì `exec` cần container đang hoạt động.

> Khi ứng dụng chưa chạy, bạn vẫn có thể kiểm tra cấu hình container và tài nguyên đã cấp, nhưng không thể kết luận healthcheck đạt hoặc endpoint web trả lời.

### Khi nào `create` có ích?

`create` hữu ích khi quy trình vận hành tách rõ **bước chuẩn bị** và **bước chạy**, chẳng hạn muốn quan sát container, mount, environment hoặc port mapping trước khi tiến trình ứng dụng bắt đầu; hoặc công cụ điều phối bên ngoài sẽ phát lệnh `start` sau. Trong quy trình thường ngày chỉ cần dựng stack đang chạy, `up -d` gọn hơn vì thực hiện cả việc chuẩn bị và khởi động.

Một cách gần tương đương về ý định là `docker compose up --no-start`: áp dụng bước tạo nhưng để container chưa khởi động. Tuy nhiên khi học phân biệt CLI, `create` làm rõ hành động “tạo, chưa chạy”.

## 5. Thí nghiệm B: start chạy container đã có

Tiếp tục ngay sau `create`:

~~~bash
docker compose start
docker compose ps
docker compose logs --tail=80 db
~~~

`docker compose start` yêu cầu Docker Engine **khởi động các container Compose đang tồn tại**. Sau lệnh, các container có thể chuyển sang `running`. PostgreSQL có thể cần thời gian khởi tạo dữ liệu lần đầu; xem `ps` và log để biết DB đã nhận kết nối chưa. Nếu service không khởi động được do thiếu file, lỗi bind port hoặc lỗi ứng dụng, lệnh có thể thất bại hay container thoát sớm, cần kiểm tra `ps -a` và log.

Xác nhận trạng thái:

~~~bash
docker compose ps -a
docker compose exec db pg_isready -U demo -d demo_db
docker compose logs --tail=50 adminer
~~~

Nếu DB chưa ready, `pg_isready` có thể trả mã lỗi; kiểm tra lại log và chờ hoàn thành khởi tạo. Dùng giá trị user/database thực tế nếu đã thay `DB_USER` hoặc `DB_NAME`.

Khi Adminer phục vụ, mở **http://localhost:8080** trên máy chạy Docker. Trong Adminer, chọn PostgreSQL, server `db`, user `demo`, database `demo_db` và mật khẩu trong file secret. Trình duyệt kết nối vào cổng publish của Adminer; bên trong network Compose, Adminer kết nối tới hostname `db` và cổng `5432`.

**Giới hạn quan trọng của `start`:** nó khởi động cấu hình container **đã được tạo từ trước**. Nếu bạn sửa `compose.yaml` hoặc `.env` sau khi `create`, `start` không tạo lại container để áp dụng cổng, image, biến môi trường hoặc mount mới. Để đồng bộ định nghĩa service, chạy lại `docker compose up -d`.

### Vì sao healthcheck và phụ thuộc vẫn đáng quan sát?

`depends_on: condition: service_healthy` diễn tả yêu cầu phụ thuộc giữa service, rõ nhất khi Compose thực hiện quy trình tạo/khởi động bằng `up`. Nó không tự thay thế các cơ chế ứng dụng phải có như retry kết nối DB. Một container có thể đang `running` nhưng healthcheck báo `unhealthy`; chính sách điều phối khởi động không bảo đảm ứng dụng duy trì khỏe mạnh vĩnh viễn.

Khi cần chờ sẵn sàng sau khi tạo/khởi động theo mô hình, dùng một lần:

~~~bash
docker compose up -d --wait
docker compose ps
~~~

Tùy phiên bản Compose, `--wait` đợi các service đạt running hoặc healthy theo healthcheck của chúng. Với Adminer chưa có healthcheck trong ví dụ, chỉ biết container running chứ chưa chắc mọi HTTP request đã đáp ứng. Nếu CLI không hỗ trợ `--wait`, chạy `up -d` rồi theo dõi `ps` và log.

## 6. Thí nghiệm C: up tự tạo và chạy theo cấu hình

Giả sử bạn chưa tạo gì, hoặc đã `down` xóa các container. Thông thường chỉ cần:

~~~bash
docker compose up -d
docker compose ps
~~~

`up` kết hợp các bước cần thiết để ứng dụng chạy theo mô hình Compose hiện tại:

1. Đọc và nội suy cấu hình.
2. Chuẩn bị image theo chính sách/tùy chọn, tạo network, volume và container còn thiếu.
3. Đối chiếu container service đang có với cấu hình/image được yêu cầu, tạo lại những container cần thay đổi.
4. Khởi động các service chưa chạy và xử lý các quan hệ phụ thuộc mà Compose hỗ trợ.
5. Với `-d`, trả terminal về để container tiếp tục chạy ở nền.

**`up` có thể tạo lại container đang tồn tại.** Ví dụ, sửa ánh xạ cổng `adminer` từ `8080` sang `8081` rồi chạy `up -d`, Compose cần thay container Adminer vì mapping cổng thuộc cấu hình khi tạo container. Việc thay container có thể gây gián đoạn ngắn. Volume DB vẫn có thể được gắn lại mà không xóa dữ liệu.

### `up` ở foreground và detached khác nhau

~~~bash
docker compose up
~~~

Dạng mặc định gắn terminal vào output từ các service để theo dõi log. Nếu bạn nhấn `Ctrl+C` để dừng lệnh foreground theo cách thông thường, Compose cũng dừng các container của phiên đó. Đối với môi trường cần chạy ở nền khi terminal được trả về, dùng:

~~~bash
docker compose up -d
docker compose logs -f
~~~

Lệnh `logs -f` chỉ theo dõi log; nhấn `Ctrl+C` ở màn hình log không có nghĩa dừng các container đang chạy ở chế độ detached. Cần dừng stack thì dùng `docker compose stop` hoặc `docker compose down` tùy mục tiêu.

### Cờ CLI của `up` cần hiểu đúng

| Tùy chọn | Hành vi chính | Dùng khi |
| --- | --- | --- |
| `-d` / `--detach` | Chạy container ở nền, trả terminal. | Môi trường dev/test. |
| `--wait` | Đợi service running/healthy; chế độ này hoạt động detached. | Kịch bản kiểm thử cần kiểm tra sẵn sàng cơ bản. |
| `--build` | Build image trước khi khởi động các service có `build`. | Mã nguồn ứng dụng thay đổi. |
| `--force-recreate` | Buộc tạo lại container dù Compose không phát hiện thay đổi cấu hình/image. | Chủ động làm mới container. |
| `--no-recreate` | Không tạo lại container hiện có. | Có lý do rõ ràng để giữ container đang tồn tại. |
| `--no-start` | Tạo/chuẩn bị container nhưng không khởi động. | Muốn chuẩn bị trước tương tự mục đích `create`. |
| `--remove-orphans` | Dọn container của service không còn trong mô hình hiện tại. | Đã xác nhận các service cũ có thể bỏ. |

Một số cờ có thể xung đột về ý nghĩa hoặc không phù hợp khi dùng cùng nhau. Trước khi dùng `--force-recreate`, cân nhắc tác động lên kết nối và các tác vụ đang chạy; **tạo lại container không tự xóa named volume**, nhưng tiến trình trong container bị thay thế.

### Tải image mới từ registry có tự động không?

Không nên hiểu `up` là một bộ giám sát tự động cập nhật mọi tag image từ xa. Nếu image đang ở local và chính sách pull không yêu cầu kiểm tra bản mới, Compose có thể dùng image hiện có. Khi chủ động muốn lấy image cập nhật rồi áp dụng:

~~~bash
docker compose pull
docker compose up -d
~~~

Đối với môi trường kiểm thử có yêu cầu tái tạo chính xác, nên dùng phiên bản image cụ thể hoặc digest, đồng thời quản lý dữ liệu volume, biến môi trường và secret. Một image tag cố định theo số phiên bản vẫn có thể bị cập nhật trên registry nếu nhà phát hành thay đổi tag.

## 7. Thí nghiệm D: stop → start; down → up

Điểm dễ nhớ nhất là **`stop` giữ container, còn `down` xóa container**.

### Trường hợp 1: tạm dừng rồi tiếp tục

~~~bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
~~~

Sau `stop`, container DB/Adminer còn tồn tại và thường có trạng thái `exited`. `start` khởi động lại chính các container đó. Nếu không có thay đổi yêu cầu áp dụng, quy trình này phù hợp với việc tạm dừng stack và tiếp tục sau đó.

Bạn có thể so container ID trước/sau:

~~~bash
docker compose ps -q db
docker compose stop
docker compose start
docker compose ps -q db
~~~

Đối với một container chỉ bị stop rồi start, ID giữ nguyên vì đối tượng container không bị xóa. Nếu container đã bị tạo lại bằng lệnh khác ở giữa, kết luận này không còn đúng.

### Trường hợp 2: xóa container rồi tạo lại

~~~bash
docker compose down
docker compose ps -a
docker compose start
~~~

Sau `down`, container của project không còn; vì vậy `start` **không thể tự tạo lại stack**. Cách phù hợp là:

~~~bash
docker compose up -d --wait
docker compose ps
~~~

Sau `up`, DB và Adminer được tạo lại với container ID mới. Named volume `db_data` vẫn thường tồn tại vì `down` **mặc định giữ named volume**, nhờ đó dữ liệu DB có thể tiếp tục được dùng. Network do Compose quản lý sẽ được tạo lại nếu đã bị xóa.

### Bảng vòng đời tài nguyên

| Lệnh | Container | Network do Compose quản lý | Named volume | Dữ liệu ứng dụng |
| --- | --- | --- | --- | --- |
| `create` | Tạo, chưa chạy | Chuẩn bị khi cần | Tạo/gắn khi cần | Chưa có dữ liệu do ứng dụng đang chạy tạo |
| `start` | Khởi động container đang có | Dùng network của container | Dùng mount đã cấu hình | Giữ theo trạng thái lưu trữ hiện tại |
| `up -d` | Tạo/khởi động/tạo lại khi cần | Tạo/dùng lại khi cần | Tạo/dùng lại khi cần | Named volume vẫn lưu dữ liệu nếu không xóa |
| `stop` | Dừng, giữ container | Giữ | Giữ | Giữ trên volume |
| `down` | Xóa container | Xóa network project có thể xóa | **Giữ mặc định** | Thường giữ nếu lưu trên named volume |
| `down --volumes` | Xóa container | Xóa network project | **Xóa named volume khai báo và anonymous volume liên quan** | Có thể **mất dữ liệu không thể khôi phục** nếu chưa sao lưu |

Không chạy `docker compose down --volumes` trên môi trường chứa dữ liệu cần giữ. Trong thực hành, muốn reset hoàn toàn cơ sở dữ liệu để kiểm thử từ đầu thì cần chủ động quyết định và sao lưu nếu cần. Lệnh `down` không xóa secret file ở máy host hoặc image cục bộ theo mặc định.

## 8. Thí nghiệm E: sửa cấu hình và kiểm tra lệnh nào áp dụng

Khi container đã được tạo với cổng `8080`, thay dòng trong `.env`:

~~~dotenv
ADMINER_PORT=8081
~~~

Sau đó thực hiện:

~~~bash
docker compose config
docker compose stop adminer
docker compose start adminer
docker compose ps
~~~

`docker compose config` lúc này cho thấy cổng host **mong muốn** là `8081`. Nhưng `start adminer` khởi động container cũ với port mapping đã được tạo trước đó, nên nó vẫn dùng mapping cũ `8080`. Đây là ví dụ điển hình cho việc **file Compose đã đổi nhưng container thực tế chưa đổi**.

Áp dụng bằng:

~~~bash
docker compose up -d
docker compose ps
docker compose port adminer 8080
~~~

Lúc này Compose có thể tạo lại container Adminer và map cổng host theo giá trị mới, dự kiến `127.0.0.1:8081`. Kiểm tra URL mới trên trình duyệt. Cách này cũng áp dụng với thay đổi image, environment, mount, healthcheck và phần cấu hình service cần tạo lại.

**Cần phân biệt cập nhật cấu hình với dữ liệu DB:** đổi `DB_USER`, `DB_NAME` hoặc file mật khẩu sau khi PostgreSQL đã khởi tạo volume không tự đổi người dùng/database/mật khẩu trong dữ liệu cũ. Các biến khởi tạo của official PostgreSQL image chủ yếu có tác dụng khi thư mục dữ liệu trống. Muốn sửa dữ liệu DB phải dùng SQL/migration hoặc quy trình quản trị, không dùng `up` như một lệnh sửa nội dung database.

### Khi nào `create` cần dùng lại?

Nếu muốn chuẩn bị container theo YAML mới nhưng **chưa cho ứng dụng chạy**, có thể dùng `docker compose create` để chuẩn bị và quan sát trạng thái. Tuy nhiên việc kiểm soát container có sẵn, tạo lại hay giữ lại cần xem các tùy chọn như `--no-recreate` và `--force-recreate` mà phiên bản Compose hỗ trợ. Với nhu cầu thông thường là **áp dụng cấu hình và chạy**, `up -d` dễ truyền đạt ý định nhất. `start` là lệnh rõ nghĩa khi **không có yêu cầu cập nhật**.

## 9. Tình huống lỗi thực tế và lệnh phù hợp

| Tình huống | Nên dùng/kiểm tra | Lý do |
| --- | --- | --- |
| Mới clone repository, chưa có container | `docker compose config -q`, rồi `up -d` | Cần tạo và chạy ứng dụng. |
| Muốn chuẩn bị container rồi kiểm tra inspect trước khi tiến trình chạy | `docker compose create`, `ps -a`, `docker container inspect` | Chỉ tạo; chưa phục vụ HTTP/DB. |
| Vừa `docker compose stop`, không sửa cấu hình | `docker compose start` | Container còn tồn tại, chỉ cần khởi động lại. |
| Vừa `docker compose down`, muốn chạy lại | `docker compose up -d` | `down` đã xóa container, `start` không tạo mới. |
| Đổi biến cổng/entrypoint/image trong Compose YAML | `docker compose up -d` | Cần đối chiếu và có thể tạo lại container. |
| Dựng stack cho bài test tích hợp cần DB healthy | `up -d --wait`, `ps`, `logs` | Chờ tín hiệu running/healthy, rồi mới chạy test nghiệp vụ. |
| Container running nhưng healthcheck unhealthy | `docker compose ps -a`, `logs db`, `exec db ...` | Phải chẩn đoán DB; `start` không tự sửa health lỗi. |
| DB mất kết nối sau khi Adminer đã chạy | Log ứng dụng, retry kết nối, healthcheck | `depends_on` không thay thế cơ chế phục hồi runtime. |
| Muốn dọn container nhưng giữ DB | `docker compose down` | Giữ named volume mặc định. |
| Muốn xóa toàn bộ data lab | Xem volume/sao lưu trước; chỉ khi có chủ ý mới `down --volumes` | Tránh mất dữ liệu. |

### Quan sát thay vì đoán

Dùng các lệnh sau khi một thao tác không cho kết quả mong đợi:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
docker compose ls
~~~

- `config` giúp xác nhận **mô hình Compose hiện tại**.
- `ps -a` cho thấy **trạng thái container thực tế**; phân biệt created, running, exited và health.
- `logs` giải thích tại sao tiến trình DB/web không khởi động hoặc thoát.
- `ls` giúp kiểm tra có đang nhìn đúng project Compose hay không.

Có thể so tên hoặc ID container trước/sau `up` bằng `docker compose ps -q <service>` để xác nhận container có bị thay thế. Khi có nhiều project, dùng `docker compose -p <project> ...` đúng nhất quán để tránh xem hoặc sửa nhầm tài nguyên.

## 10. Các hiểu lầm thường gặp

**Hiểu lầm 1: “create đã mở cổng web vì container có cấu hình ports.”** Một container có `HostConfig.PortBindings` nhưng chưa running thì chưa có ứng dụng web đang phục vụ. Tạo container và khởi động tiến trình là hai bước khác nhau.

**Hiểu lầm 2: “start là phiên bản ngắn của up.”** `start` chỉ khởi động container hiện có. `up` còn có thể tạo và tạo lại container để khớp với mô hình Compose mới.

**Hiểu lầm 3: “đổi .env rồi start là đủ.”** Biến môi trường và ánh xạ cổng được cố định trong cấu hình container khi nó được tạo. Cần `up` để áp dụng các phần thay đổi yêu cầu tạo lại.

**Hiểu lầm 4: “down giống stop.”** `stop` giữ container; `down` xóa container và network do project tạo, nhưng mặc định giữ named volume. Sự khác biệt quyết định `start` còn chạy được hay không.

**Hiểu lầm 5: “running là healthy.”** Running nói rằng tiến trình container đang hoạt động; healthy nói rằng phép healthcheck thành công. Một service có thể running nhưng unhealthy.

**Hiểu lầm 6: “up -d tự theo dõi và sửa mọi thay đổi mãi mãi.”** `up` áp dụng trạng thái tại thời điểm gọi; chỉnh sửa YAML không được tự triển khai khi lệnh kết thúc. Docker Engine có chính sách restart và ứng dụng có thể có retry, nhưng chúng có mục đích khác một vòng điều khiển liên tục.

**Hiểu lầm 7: “tạo lại container xóa hết dữ liệu.”** Dữ liệu trong writable layer của container có thể mất khi container bị thay, còn dữ liệu trong named volume được giữ nếu không xóa volume và service gắn lại đúng volume. Cần phân biệt **vòng đời container** với **vòng đời dữ liệu**.

## 11. Bài tập thực hành tự kiểm tra

Thực hiện lần lượt với stack `compose-lifecycle-lab`:

1. **Phân biệt mô hình và runtime.** Trước khi chạy, dùng `docker compose config -q` và `config --services`. Vì sao các lệnh này chưa thể khiến `http://localhost:8080` hoạt động?
2. **Tạo nhưng chưa chạy.** Chạy `docker compose create` rồi `ps -a`. Ghi lại trạng thái của `db` và `adminer`. Vì sao `docker compose exec db ...` chưa phù hợp ở thời điểm này?
3. **Khởi động container cũ.** Chạy `start` rồi `ps` và log. Phân biệt trạng thái running của PostgreSQL với việc kiểm tra `pg_isready`. Nêu hành vi dự kiến của `depends_on`/healthcheck ở giai đoạn khởi động.
4. **Stop và start.** Ghi container ID của `db`, `stop` rồi `start`, so lại ID. Vì sao nó thường giữ nguyên?
5. **Down và start.** Chạy `down` rồi `start`. Giải thích vì sao không thể khôi phục stack bằng `start` và thay bằng `up -d`. Kiểm tra named volume còn hay không.
6. **Sửa cấu hình.** Đổi `ADMINER_PORT` sang `8081`, thử `stop adminer`/`start adminer` rồi quan sát cổng. Tiếp theo `up -d` và quan sát sự khác biệt.
7. **Dữ liệu bền vững.** Tạo một bảng/record thử trong PostgreSQL, chạy `down` rồi `up`; giải thích vì sao record còn nếu volume được giữ. Nêu nguy cơ khi chạy `down --volumes`.

Ví dụ tạo dữ liệu (giả định vẫn dùng `demo`/`demo_db`):

~~~bash
docker compose exec db psql -U demo -d demo_db -c "CREATE TABLE IF NOT EXISTS lifecycle_probe (id integer PRIMARY KEY);"
docker compose exec db psql -U demo -d demo_db -c "INSERT INTO lifecycle_probe (id) VALUES (1) ON CONFLICT DO NOTHING;"
docker compose down
docker compose up -d --wait
docker compose exec db psql -U demo -d demo_db -c "SELECT * FROM lifecycle_probe;"
~~~

Kết quả có hàng `id = 1` khi volume cũ được dùng lại. Nếu dữ liệu đã tồn tại trước bài lab và đang dùng tên project khác, tránh chạy các lệnh dọn dẹp trên project chưa xác minh.

**Tiêu chí đạt:** bạn có thể dự đoán đúng thao tác nào sẽ tạo container, thao tác nào chỉ khởi động container, thao tác nào có thể tạo lại để áp dụng YAML, giải thích trạng thái created/running/healthy/exited, và chọn lệnh đúng để tiếp tục hoặc dựng lại stack mà không làm mất dữ liệu ngoài ý muốn.

## Ghi nhớ

Ba lệnh chủ chốt thể hiện ba ý định khác nhau: **`create` chuẩn bị container chưa chạy; `start` chạy container đã có; `up` tạo, cập nhật khi cần và chạy service theo mô hình Compose hiện tại**. `stop` giữ container để `start` được; `down` xóa container nên cần `up` để tạo lại. Việc ứng dụng hoạt động ổn định còn phụ thuộc network, volume, secret, healthcheck, xử lý kết nối, cấu hình image và dữ liệu thực tế. Khi chưa rõ trạng thái, so `docker compose config` với `docker compose ps -a` và `logs` trước khi quyết định hành động.
