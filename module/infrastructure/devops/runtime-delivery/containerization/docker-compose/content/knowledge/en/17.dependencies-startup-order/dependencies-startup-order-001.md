# Hiểu `depends_on` mô tả quan hệ giữa các service trong Docker Compose

## Mục tiêu học tập

Một ứng dụng nhiều container thường có quan hệ phụ thuộc: API cần database, web gateway cần API, tác vụ kiểm thử cần web sẵn sàng, hoặc một bước khởi tạo phải chạy xong trước khi ứng dụng chính bắt đầu. Nếu khởi động mọi container mà không mô tả các quan hệ này, ứng dụng có thể thất bại vì dependency chưa được tạo, chưa lắng nghe cổng hoặc chưa hoàn thành khởi tạo dữ liệu.

Trong Docker Compose, `depends_on` giúp **mô tả quan hệ phụ thuộc giữa các service**. Từ mô hình đó, Compose biết thứ tự cần tạo/khởi động và dừng/xóa service, và với cú pháp dài có thể đợi một điều kiện cụ thể như dependency đạt trạng thái `healthy` hoặc một job hoàn thành với mã thoát thành công.

Điều quan trọng nhất cần học ngay từ đầu là:

> **`depends_on` mô tả thứ tự và điều kiện khởi động; nó không tự tạo kết nối mạng, không bảo đảm mọi thao tác nghiệp vụ thành công và không tự khắc phục toàn bộ lỗi dependency trong suốt thời gian ứng dụng chạy.**

Sau bài này, bạn có thể:

- Đọc `depends_on` như một **đồ thị phụ thuộc có hướng** giữa các service.
- Viết cú pháp ngắn và dài; giải thích `service_started`, `service_healthy` và `service_completed_successfully`.
- Phân biệt trạng thái *đã chạy* (`running`), *đã sẵn sàng* (`healthy`) và *đã hoàn thành thành công* (`exit 0`).
- Hiểu thứ tự khởi động và thứ tự dừng ngược chiều phụ thuộc; không dựa vào thứ tự khai báo trong YAML.
- Dựng một stack thực hành gồm MariaDB, job khởi tạo, HTTP API và job smoke test, có network, volume, runtime secrets và healthcheck.
- Kiểm tra hiệu lực của cấu hình, quan sát các bước bằng `docker compose ps -a` và `logs`, xử lý lỗi ở CI.
- Nhận diện các giới hạn của `depends_on`, kể cả restart policy, biến môi trường, Docker DNS, dependency mất kết nối sau khởi động và các tùy chọn Compose khác phiên bản.

> Ví dụ sử dụng Docker Compose v2 (`docker compose`) với Docker Engine chạy Linux containers. Các trường nâng cao như `depends_on.restart` và `depends_on.required` cần phiên bản Compose đủ mới; luôn kiểm tra `docker compose version` và `docker compose config` trên môi trường thực tế.

## 1. Quan hệ phụ thuộc là một đồ thị, không phải thứ tự dòng YAML

Giả sử một stack có các service:

- `db` lưu dữ liệu.
- `init` tạo tài nguyên cần thiết cho API.
- `api` phục vụ HTTP, cần `db` và `init`.
- `smoke` gọi API để xác minh hành vi.

Ta nói **api phụ thuộc vào db và init**, còn **smoke phụ thuộc vào api**.

~~~mermaid
flowchart TD
    DB["db<br/>MariaDB"]
    INIT["init<br/>job khởi tạo"]
    API["api<br/>HTTP server"]
    SMOKE["smoke<br/>integration test"]
    DB -->|"đợi DB healthy"| API
    INIT -->|"đợi job exit 0"| API
    API -->|"đợi API healthy"| SMOKE
~~~

Cách đọc các mũi tên: dependency phải đạt điều kiện được yêu cầu trước khi service phía sau bắt đầu. Ở đây `db` và `init` là **hai nhánh độc lập**, Compose có thể tiến hành chúng song song; không có cam kết `db` luôn bắt đầu trước `init` hoặc ngược lại.

Một vài quy tắc nền tảng:

1. `depends_on` nằm **dưới service phụ thuộc**, không phải dưới service được phụ thuộc. `api.depends_on.db` nghĩa là **api chờ db**, không phải db chờ api.
2. Quan hệ tạo thành một **đồ thị phụ thuộc**. Vòng như `api → worker → api` là cấu hình không hợp lệ về quan hệ khởi động và phải thiết kế lại.
3. Không nên dựa vào vị trí service trong `compose.yaml`. Viết `api` ở đầu file hay cuối file không thay thế `depends_on`.
4. Khi Compose điều phối teardown có xét quan hệ phụ thuộc, service phụ thuộc thường được dừng/xóa **trước** dependency: ví dụ API dừng trước database.
5. Quan hệ phụ thuộc **không tự cấp biến môi trường**, mật khẩu, quyền mount volume hoặc membership network. Các cơ chế đó phải khai báo riêng.

### Phân biệt ba câu hỏi

| Câu hỏi | Cơ chế chính | Vì sao không giống nhau? |
|---|---|---|
| Service nào nên được khởi động trước? | `depends_on` | Mô tả quan hệ điều phối giữa các service. |
| Hai service có thể tìm nhau và trao đổi TCP/HTTP không? | `networks`, tên service DNS và app đang lắng nghe cổng | Cùng project hoặc có `depends_on` chưa chắc đã có mạng chung. |
| Dependency đã thực sự sẵn sàng phục vụ yêu cầu chưa? | `healthcheck`, phép thử kết nối/transaction, retry ứng dụng | Process chạy không đồng nghĩa database/schema/API đã sẵn sàng. |

## 2. Cú pháp ngắn: chờ service được khởi động

Dạng cơ bản nhất:

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      - db

  db:
    image: mariadb:11.4
~~~

Đây là **trích đoạn mô tả quan hệ**, chưa phải project chạy độc lập vì image `example/api:dev` chỉ minh họa. Khi Compose khởi động API cùng dependency, nó cần khởi động `db` trước. Khi dừng/xóa các service liên quan, API là bên phải được xử lý trước DB.

Dạng ngắn về bản chất tương ứng với điều kiện `service_started` trong cú pháp dài:

~~~yaml
services:
  api:
    depends_on:
      db:
        condition: service_started
~~~

**Không suy ra:** `db` đã chấp nhận kết nối SQL khi trạng thái chuyển sang `running`. MariaDB có thể vẫn đang khởi tạo datadir, chạy upgrade, thiết lập account và tạo schema.

Nếu API lập tức mở kết nối rồi thoát vì `Connection refused`, Compose đã hoàn thành điều kiện **started** nhưng **ứng dụng vẫn thất bại**. Đó là lý do cần phân biệt thứ tự khởi động với readiness.

### Ví dụ thứ tự dừng

Giả sử:

~~~yaml
services:
  gateway:
    depends_on:
      - api

  api:
    depends_on:
      - db

  db:
    image: mariadb:11.4
~~~

Với các service có định nghĩa runnable phù hợp, chuỗi quan hệ là `gateway → api → db`. Compose bảo đảm xử lý dependency trước dependent khi khởi động, còn khi dừng/xóa stack thì điều phối theo thứ tự ngược: xử lý `gateway` trước `api`, rồi `db`.

Điều này hữu ích để giảm khả năng gateway gọi API đang dừng hoặc API ghi vào DB đã bị dừng. Nhưng **nó không thay thế graceful shutdown**: ứng dụng vẫn cần xử lý SIGTERM, hoàn tất giao dịch đang thực hiện và dừng nhận request đúng cách.

## 3. Cú pháp dài: mô tả điều kiện cần đạt

Khi yêu cầu phức tạp hơn “đã bắt đầu chạy”, dùng dạng mapping:

~~~yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
      init:
        condition: service_completed_successfully
~~~

Từng dependency có điều kiện riêng; API chỉ nên được bắt đầu khi các dependency bắt buộc đã đạt điều kiện tương ứng.

### Ba điều kiện cốt lõi

| `condition` | Compose đợi điều gì? | Phù hợp với | Không bảo đảm |
|---|---|---|---|
| `service_started` | Dependency đã được khởi động theo ngữ nghĩa của Compose. | Service không cần readiness đặc biệt, hoặc app có retry tốt. | Không bảo đảm port, DB, API hay dữ liệu sẵn sàng. |
| `service_healthy` | Dependency đạt `healthy` theo **healthcheck** của nó. | Database, HTTP API, cache cần thời gian khởi tạo. | Không bảo đảm mọi chức năng/credential đều hợp lệ; chỉ đúng với nội dung healthcheck. |
| `service_completed_successfully` | Dependency dạng job đã kết thúc **thành công (exit code 0)**. | Migration, seed, bootstrap/one-shot job. | Không bảo đảm job đã làm đúng nghiệp vụ nếu script báo exit 0 sai. |

### 3.1. `service_healthy` cần một healthcheck có ý nghĩa

Để Compose biết DB healthy, service phải có healthcheck phù hợp:

~~~yaml
services:
  db:
    image: mariadb:11.4
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  api:
    image: example/api:dev
    depends_on:
      db:
        condition: service_healthy
~~~

Câu lệnh `healthcheck.sh` trong ví dụ là công cụ có sẵn ở những image MariaDB chính thức phù hợp; khi đổi image/version, hãy kiểm tra công cụ thực tế. Healthcheck chỉ hữu ích nếu nó đo đúng điều mà dependent cần.

**Phân biệt:**

- `running`: process chính đã chạy.
- `healthy`: các lần kiểm tra healthcheck gần đây đạt yêu cầu.
- `ready cho nghiệp vụ`: API có thể mở kết nối bằng credential thật, kiểm tra schema, thực hiện query/transaction; có thể cần phép thử sâu hơn healthcheck.

Nếu healthcheck chỉ chạy `echo ok` thì Compose có thể đợi được trạng thái healthy, nhưng đó không chứng minh database hay HTTP service có hoạt động.

### 3.2. `service_completed_successfully` dành cho job một lần

Một tác vụ khởi tạo khác với service chạy lâu dài:

~~~yaml
services:
  init:
    image: alpine:3.20
    command: ["/bin/sh", "-ec", "echo preparing; exit 0"]

  api:
    image: example/api:dev
    depends_on:
      init:
        condition: service_completed_successfully
~~~

Job `init` được thiết kế để chạy xong và thoát. Exit code `0` biểu thị thành công theo quy ước; exit code khác `0` làm điều kiện hoàn thành thành công không được thỏa mãn.

Không dùng `service_completed_successfully` để chờ MariaDB, web server hoặc worker daemon đang được thiết kế chạy liên tục. Những service ấy không nên thoát thành công chỉ để API bắt đầu.

Cũng đừng coi **exit 0** của script khởi tạo là bằng chứng tự động cho tính đúng đắn của migration. Script phải kiểm tra lỗi và trả mã thoát đúng, có log phù hợp và cần bảo đảm idempotent khi chạy lặp lại.

## 4. Bài lab: database + init job + API + smoke test

Bài thực hành này tạo một stack tái sử dụng được trên máy phát triển:

- `db`: MariaDB, có runtime secrets, named volume và healthcheck.
- `init`: job dùng Alpine ghi file khởi tạo vào named volume rồi thoát `0`.
- `api`: Python HTTP server chỉ bắt đầu sau khi `db` healthy và `init` hoàn thành thành công.
- `smoke`: job thuộc profile `tests`, đợi `api` healthy rồi gọi HTTP để kiểm tra file đã được tạo.

**Lưu ý giới hạn cố ý của lab:** API minh họa bằng Python HTTP server và **chưa thực hiện query SQL**. Quan hệ `api → db` chứng minh Compose chờ healthcheck DB; để kiểm thử nghiệp vụ thật, bạn phải dùng API/driver có kết nối và xác thực SQL. Mô hình phân biệt đúng điều kiện khởi động với readiness nghiệp vụ.

### 4.1. Cấu trúc project

~~~text
depends-on-lab/
├── compose.yaml
├── .env
├── .gitignore
└── secrets/
    ├── db_password.txt
    └── db_root_password.txt
~~~

Tạo hai file mật khẩu riêng bằng công cụ tạo giá trị ngẫu nhiên phù hợp. Ví dụ trên Linux/macOS/WSL có OpenSSL:

~~~bash
mkdir -p secrets
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

Không sử dụng cùng password ngắn cho tài khoản ứng dụng và root. Các file phải được bảo vệ quyền đọc của host/daemon và không được commit lên Git.

Trong `.gitignore`:

~~~gitignore
secrets/
.env.local
~~~

Trong `.env` (chỉ chứa giá trị không nhạy cảm):

~~~dotenv
WEB_PORT=8080
~~~

### 4.2. File `compose.yaml` đầy đủ

~~~yaml
name: depends-on-lab

services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: lab
      MARIADB_USER: lab
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  init:
    image: alpine:3.20
    network_mode: "none"
    restart: "no"
    volumes:
      - site_data:/seed
    command:
      - /bin/sh
      - -ec
      - |
        mkdir -p /seed
        printf '%s\n' 'initialized-by-init-job' > /seed/index.html
        echo "init completed"

  api:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    environment:
      DB_HOST: db
      DB_PORT: "3306"
      APP_MODE: development
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    volumes:
      - site_data:/srv:ro
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
      init:
        condition: service_completed_successfully
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  smoke:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        wget -q -O /tmp/index.html http://api:8000/
        grep -q "initialized-by-init-job" /tmp/index.html
        echo "smoke passed"

networks:
  backend:

volumes:
  db_data:
  site_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

Trong cấu hình này, `smoke` có profile nên không chạy khi gọi `docker compose up -d` thông thường. Mục đích là giữ một job kiểm thử có thể chủ động gọi sau khi stack sẵn sàng.

### 4.3. Diễn giải quan hệ trong lab

~~~mermaid
flowchart LR
    DB["db<br/>healthcheck"] -->|"service_healthy"| API["api<br/>HTTP :8000"]
    INIT["init<br/>exit 0"] -->|"service_completed_successfully"| API
    API -->|"service_healthy"| SMOKE["smoke<br/>one-shot test"]
~~~

| Service | Có `depends_on` không? | Điều kiện trước khi được bắt đầu |
|---|---|---|
| `db` | Không | Không bị ràng buộc bởi service khác trong mô hình này. |
| `init` | Không | Không bị ràng buộc; có thể khởi động song song với DB. |
| `api` | Có: `db` và `init` | DB healthy **và** init hoàn thành thành công. |
| `smoke` | Có: `api` | API healthy; job chỉ được chạy khi chủ động bật profile/nhắm đúng service. |

**Vì sao có `network_mode: "none"` cho init?** Job `init` chỉ ghi file vào named volume, không cần trao đổi mạng. Cấu hình này làm rõ rằng **quan hệ `depends_on` không yêu cầu các service phải chia sẻ network**. `init` cung cấp dữ liệu qua volume, không qua TCP/HTTP. Ngược lại, `api` và `db` cùng ở `backend` để API thực tế có thể truy cập DB qua tên service `db`.

**Vì sao cả DB và init đều liên quan đến api?** Chúng là hai điều kiện khác bản chất: DB là server chạy lâu dài cần readiness, còn init là tác vụ phải kết thúc thành công.

### 4.4. Kiểm tra cấu hình trước khi khởi động

Từ thư mục lab:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose config --services
~~~

Khi Compose hiểu cú pháp dài, mô hình hiệu lực cho `api` cần giữ các điều kiện:

~~~yaml
depends_on:
  db:
    condition: service_healthy
  init:
    condition: service_completed_successfully
~~~

Kết quả của `docker compose config` có thể được chuẩn hóa và thêm một số field mặc định theo phiên bản. Quan trọng là **quan hệ và condition phải còn đúng**.

`docker compose config -q` trả `0` không chứng minh MariaDB đã tạo schema hay file secret có thể mount trên Docker Engine. Cần kiểm thử runtime tiếp theo.

### 4.5. Khởi động stack

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=80 db init api
~~~

Một diễn tiến hợp lý:

1. Compose tạo network, named volumes và các container cần thiết.
2. `db` khởi động; MariaDB có thể cần thời gian khởi tạo datadir, user và database.
3. `init` chạy lệnh ghi `/seed/index.html` vào volume `site_data` rồi thoát với exit code `0`.
4. Compose đợi `db` healthy và `init` hoàn thành thành công rồi mới khởi động `api`.
5. `api` nhận volume `site_data` tại `/srv` và HTTP server cung cấp file `index.html`.
6. `smoke` không tự chạy vì được đặt trong profile `tests`.

Trên `docker compose ps -a`, một kết quả **bình thường** là `db`/`api` đang running (và đạt healthy sau vài chu kỳ), còn `init` ở trạng thái `Exited (0)`. Đừng nhầm việc `init` đã exited với sự cố: đó là kết quả mong đợi của một **one-shot job**.

### 4.6. Kiểm tra endpoint HTTP và network

Từ host:

~~~bash
docker compose port api 8000
curl -i http://127.0.0.1:8080/
~~~

Nếu `WEB_PORT` không bị ghi đè, request `/` phải trả HTTP `200` và body chứa:

~~~text
initialized-by-init-job
~~~

Nếu Compose publish cổng host khác, sử dụng kết quả `docker compose port api 8000` thay vì đoán cổng. Chẳng hạn `127.0.0.1:8090` nghĩa là phải truy cập `http://127.0.0.1:8090/`. Không dùng `localhost:3306` trong API để kết nối MariaDB: bên trong container, `localhost` chỉ chính container đó. Địa chỉ logic DB là `db:3306` trên network `backend`.

Thử kiểm tra DNS và kết nối TCP từ API bằng thư viện chuẩn Python:

~~~bash
docker compose exec -T api python -c "import socket; print(socket.gethostbyname('db'))"

docker compose exec -T api python -c "import socket; s=socket.create_connection(('db',3306),timeout=5); print('db TCP reachable'); s.close()"
~~~

Hai phép thử này chứng minh API có thể phân giải tên và mở TCP tới DB. Chúng **không** kiểm tra xác thực SQL hoặc tính đúng của schema; để hoàn thiện integration test của ứng dụng thật, cần một truy vấn database bằng driver và credential hợp lệ.

### 4.7. Chạy smoke test sau khi API healthy

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Kỳ vọng:

~~~text
smoke passed
~~~

Job `smoke` chạy trong network `backend`, truy cập `http://api:8000/` và kiểm tra file do `init` tạo. Nó không dùng host port 8080. Đây là một minh họa trực tiếp cho hai cơ chế khác nhau:

- `depends_on: api: condition: service_healthy` giúp điều phối việc bắt đầu smoke.
- `wget` và `grep` quyết định **bài kiểm thử có thực sự pass không**, qua mã thoát của job.

`--rm` xóa container smoke sau khi job kết thúc, nhưng không xóa named volume `site_data` hay database volume `db_data`. Để xem trạng thái đầy đủ sau test, dùng `docker compose ps -a` và `logs` của các service dài hạn.

### 4.8. Dừng stack và lưu ý dữ liệu

~~~bash
docker compose down
~~~

`down` bình thường dọn container và network theo project, **giữ named volumes** `db_data` và `site_data`. Không dùng `down -v` nếu bạn muốn giữ dữ liệu database hoặc file của job init giữa các lần chạy.

Nếu chạy lại `init`, script đang viết cùng đường dẫn `/seed/index.html` và có thể ghi đè file cũ. Trong hệ thống thực tế, migration/seed job phải có thiết kế **idempotent** (chạy nhiều lần không làm sai dữ liệu), khóa/transaction phù hợp và cơ chế rollback khi cần. `depends_on` không tự cung cấp các bảo đảm đó.

## 5. `service_started`, `service_healthy` và `service_completed_successfully` khác gì trong thực tế?

### Tình huống A — API bị lỗi vì DB mới ở `running`

~~~yaml
services:
  api:
    depends_on:
      - db
~~~

Nếu MariaDB chưa sẵn sàng ở thời điểm API kết nối, API có thể nhận `Connection refused`, `timeout` hoặc lỗi SQL. Cú pháp ngắn không sai; điều kiện của nó chỉ ở mức `service_started`.

Các hướng xử lý:

- Có healthcheck DB phù hợp và dùng `condition: service_healthy` khi API thực sự cần DB sẵn sàng trước lúc start.
- Có retry/backoff khi API mở kết nối để chịu được thời điểm DB khởi động chậm và các lỗi sau startup.
- Kiểm tra credential, DNS, network và quyền SQL; healthcheck thành công không tự bảo đảm user ứng dụng có quyền truy vấn.

### Tình huống B — Job khởi tạo trả exit code khác 0

~~~yaml
services:
  init:
    image: alpine:3.20
    command: ["/bin/sh", "-ec", "echo init failed; exit 23"]

  api:
    image: example/api:dev
    depends_on:
      init:
        condition: service_completed_successfully
~~~

Đây là ví dụ mô phỏng lỗi, không phải cấu hình lab chính. Vì `init` trả `23`, nó không hoàn thành thành công; Compose không thể coi điều kiện của API là đã thỏa mãn. Hãy xem `docker compose ps -a` và `docker compose logs init` thay vì sửa API thành `service_started` chỉ để chạy cho qua.

Bài học quan trọng: một job **được phép kết thúc**, nhưng cần kết thúc với **exit code đúng**. Mã thoát của process khác với trạng thái healthcheck; one-shot job không cần ở trạng thái `healthy` sau khi đã hoàn thành.

### Tình huống C — Healthcheck quá nông

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "echo ok"]
~~~

Nếu healthcheck luôn trả `0`, container có thể được đánh dấu healthy dù API không lắng nghe HTTP hoặc database không nhận truy vấn. `depends_on` chỉ tin vào trạng thái mà healthcheck cung cấp; nó không tự suy luận readiness.

Đối với HTTP service, nên kiểm tra một endpoint phù hợp; đối với database nên dùng công cụ healthcheck của engine, và với yêu cầu nghiệp vụ quan trọng cần kiểm thử xác thực/query khi thích hợp. Thiết kế healthcheck sao cho nó nhanh, có timeout và không in credential ra log.

## 6. `depends_on` không tự tạo network, volume hay secret

Trong thực tế, service phụ thuộc có thể dùng các cơ chế khác nhau:

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_PORT: "3306"
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - backend

  db:
    image: mariadb:11.4
    networks:
      - backend
    volumes:
      - db_data:/var/lib/mysql

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đây chỉ là một **đoạn minh họa các cơ chế**, không phải stack MariaDB hoàn chỉnh: database còn cần cấu hình init/credential thích hợp, image API phải tồn tại và chủ động đọc `DB_PASSWORD_FILE`. Điều cần rút ra là:

| Vấn đề | Thuộc tính nào giải quyết? | `depends_on` có làm thay không? |
|---|---|---|
| Thứ tự API khởi động sau DB | `depends_on` | **Có**, đây là mục đích chính. |
| DB và API có thể phân giải tên nhau | `networks` và Docker DNS | **Không**. |
| API biết hostname DB | `environment.DB_HOST` | **Không**. |
| API được đọc password | `services.api.secrets` + nguồn secret + code đọc file | **Không**. |
| Dữ liệu DB được giữ khi recreate | `volumes.db_data` | **Không**. |
| DB được đo mức sẵn sàng | `healthcheck` | **Không**, nhưng condition `service_healthy` dựa vào nó. |
| API chịu được DB mất kết nối sau startup | Retry, reconnect, timeout trong ứng dụng | **Không**. |

Đặc biệt, `depends_on` không truyền biến `DB_HOST` hoặc password từ container DB sang API. Trong cùng Compose network, hostname nên là **tên service** `db`, không phải IP tĩnh của container. Runtime secrets phục vụ cấp credential, còn named volume giữ dữ liệu; không nhập nhằng ba trách nhiệm này.

## 7. Thứ tự shutdown và giới hạn trong vòng đời chạy dài

Compose có thể điều phối khởi động và dừng/xóa theo quan hệ phụ thuộc, nhưng startup ordering chỉ là **một giai đoạn** trong vòng đời ứng dụng.

### 7.1. Khi DB tự khởi động lại sau sự cố

Giả sử sau khi API đã chạy, MariaDB bị crash rồi Docker Engine khởi động lại DB do chính sách restart. `depends_on` **không phải watchdog tự động khởi động lại API**, và cũng không bảo đảm mọi connection pool của API còn hợp lệ.

API cần:

- Timeout khi kết nối/query.
- Retry có backoff và giới hạn số lần hoặc thời gian.
- Khôi phục connection pool khi socket cũ hỏng.
- Healthcheck và readiness phản ánh khả năng phục vụ.
- Circuit breaker hoặc phương án giảm chức năng nếu dependency tạm thời lỗi, tùy yêu cầu hệ thống.

**Trạng thái healthy ở lúc start không phải hợp đồng dependency sẽ healthy mãi mãi.**

### 7.2. `stop_grace_period` và graceful shutdown

Nếu API cần thời gian hoàn tất request hoặc flush dữ liệu, bạn có thể cấu hình:

~~~yaml
services:
  api:
    image: example/api:dev
    stop_grace_period: 30s
    depends_on:
      - db
~~~

Compose có thể dừng API trước DB theo quan hệ phụ thuộc, nhưng còn cần process API xử lý tín hiệu dừng và giải phóng tài nguyên. `stop_grace_period` đặt thời gian chờ trước khi dừng cưỡng bức theo hỗ trợ của runtime; nó không viết thay logic shutdown của ứng dụng.

Với service stateful, thiết kế **shutdown đúng** quan trọng không kém **startup đúng**. Đừng dựa vào `depends_on` để thay thế transaction commit, queue acknowledgment hoặc chính sách dữ liệu.

## 8. Hai tùy chọn nâng cao: `restart` và `required` trong dạng dài

Ngoài `condition`, những phiên bản Docker Compose v2 đủ mới hỗ trợ các tùy chọn mô tả quan hệ bổ sung.

### 8.1. `depends_on.<service>.restart: true`

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

Ý nghĩa của thuộc tính `restart: true` **bên trong `depends_on`**: khi Compose thực hiện một thao tác được hỗ trợ cập nhật/khởi động lại dependency theo cách rõ ràng, Compose có thể khởi động lại dependent để nó thiết lập lại kết nối.

Đừng nhầm với chính sách:

~~~yaml
services:
  api:
    restart: unless-stopped
~~~

Hai `restart` này có vai trò khác nhau:

| Vị trí | Ý nghĩa |
|---|---|
| `services.api.depends_on.db.restart: true` | Điều phối khởi động lại API **theo thao tác Compose có kiểm soát trên DB**, khi implementation hỗ trợ. |
| `services.api.restart: unless-stopped` | Chính sách của Docker Engine đối với container API khi process dừng hoặc daemon khởi động lại, theo quy tắc runtime. |

`depends_on.restart: true` **không kích hoạt khi runtime tự restart dependency sau crash**. Không nên dùng nó thay retry/reconnect của ứng dụng. Tùy chọn này cần Compose phiên bản hỗ trợ (được đưa vào dòng Compose v2 từ khoảng v2.17), và hành vi cụ thể nên được xác minh với câu lệnh Compose thực tế.

### 8.2. `depends_on.<service>.required: false`

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      metrics:
        condition: service_started
        required: false

  metrics:
    image: alpine:3.20
    profiles: ["observability"]
    command: ["/bin/sh", "-c", "sleep 3600"]
~~~

Ý định của `required: false` là biến dependency thành **tùy chọn**; Compose có thể cảnh báo nếu dependency không được khởi động/có sẵn, thay vì coi đó là dependency bắt buộc trong các điều kiện được implementation hỗ trợ. Điều này phù hợp cho thành phần quan sát hoặc tính năng phụ, không phù hợp với database bắt buộc để API phục vụ nghiệp vụ.

Cần lưu ý:

- `required` mặc định là `true`.
- Tùy chọn `required: false` được hỗ trợ trong những phiên bản Docker Compose v2 mới hơn (khoảng v2.20 trở đi); xác minh bằng `docker compose config -q` và tài liệu phiên bản thực tế.
- Nếu service `metrics` không được bật do profile, tổ hợp `profiles`/`depends_on` cần được kiểm tra với đúng bản Compose; một quan hệ optional không đồng nghĩa mọi cấu hình profile đều tự trở nên hợp lệ.
- **Ứng dụng API phải hoạt động được khi metrics vắng mặt.** Nếu code vẫn xem metrics là bắt buộc, `required: false` chỉ chuyển lỗi từ Compose sang runtime.

**Không sử dụng `required: false` cho DB chỉ để che một lỗi healthcheck.** Việc bỏ qua điều kiện dependency không sửa được một hệ thống không thể xử lý request khi DB vắng mặt.

## 9. Profiles, chạy service riêng và đồ thị phụ thuộc hiệu lực

Compose có thể chứa các job test, debug hoặc observability mà không muốn khởi động trong lần chạy thông thường.

Ví dụ trong lab:

~~~yaml
smoke:
  profiles: ["tests"]
  depends_on:
    api:
      condition: service_healthy
~~~

Khi chạy:

~~~bash
docker compose up -d
~~~

profile `tests` chưa bật nên `smoke` không tự chạy.

Khi muốn chạy job:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Compose áp dụng profile và quan hệ phụ thuộc phù hợp với lệnh được gọi. Mô hình phải hợp lệ sau khi chọn profile; nếu service bắt buộc bị tắt bởi profile không tương thích, cần bật profile tương ứng hoặc thiết kế lại quan hệ.

### `run --no-deps` bỏ qua việc tự khởi động dependency

Nếu muốn chạy một service **mà không yêu cầu Compose tự start các dependency** trong một tình huống có chủ đích, lệnh `docker compose run` có tùy chọn `--no-deps` trong những phiên bản hỗ trợ:

~~~bash
docker compose --profile tests run --rm -T --no-deps smoke
~~~

Ở lab, nếu API chưa chạy, job có thể thất bại vì không truy cập được `api:8000`. Điều này **không chứng minh `depends_on` bị lỗi**; bạn đã yêu cầu lệnh run không tự khởi động dependency.

Dùng `--no-deps` khi các dependency đã được quản lý bởi quy trình khác hoặc khi bạn cố ý kiểm thử hành vi lúc thiếu dependency. Không dùng nó làm mặc định cho integration test mà không có bước dựng các service nền.

### Một service được nhắm đích có thể kéo theo dependency

Khi bạn chạy:

~~~bash
docker compose up -d api
~~~

Compose có thể tạo/khởi động các dependency `db` và `init` theo đồ thị hiệu lực, dù bạn không liệt kê tên của chúng trong câu lệnh. Đây là lợi ích của việc mô tả quan hệ rõ ràng thay vì viết script thủ công kiểu “start db; sleep 10; start api”.

Nếu muốn thay đổi quan hệ giữa các môi trường, dùng các file Compose bổ sung và kiểm tra `docker compose -f compose.yaml -f compose.test.yaml config`. Đừng dựa vào việc file override chỉ thêm biến môi trường để sửa được một dependency mà code ứng dụng thực sự yêu cầu.

## 10. Cách kiểm tra và chẩn đoán khi khởi động

### 10.1. Những lệnh quan sát quan trọng

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 db init api
docker compose port api 8000
~~~

Mỗi lệnh trả lời một câu hỏi riêng:

| Lệnh | Giải đáp | Không chứng minh |
|---|---|---|
| `config -q` | YAML và quan hệ Compose được chấp nhận về mặt cấu hình? | Database có đang chạy và healthy không? |
| `config` | `depends_on` sau khi Compose đọc/gộp file có đúng không? | Healthcheck và init job có thực sự thành công không? |
| `ps -a` | Container nào đang running, exited, healthy/unhealthy? | Mọi request nghiệp vụ đều đúng không? |
| `logs db init api` | Process và healthcheck liên quan báo lỗi gì? | Exit code của lệnh logs có đại diện kết quả nghiệp vụ không? |
| `port api 8000` | Port 8000 bên trong API đã publish ra host ở đâu? | HTTP đã sẵn sàng và nội dung trả đúng không? |
| `curl /` và test SQL thật | Đường HTTP/SQL có đáp ứng yêu cầu không? | Chỉ kiểm tra đúng phạm vi endpoint/test được gọi. |

Một lỗi phổ biến là thấy `docker compose logs` trả exit code `0` rồi kết luận ứng dụng không lỗi. `logs` thành công nghĩa là thao tác **đọc log** thành công; nội dung log có thể chứa lỗi nghiêm trọng.

### 10.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng điều tra |
|---|---|---|
| API khởi động trước DB sẵn sàng | Dùng short syntax hoặc `service_started` trong khi API không có retry. | Thêm healthcheck có ý nghĩa và `service_healthy`; bổ sung retry của API. |
| API không được khởi động vì DB unhealthy | Healthcheck DB báo thất bại, timeout/retries chưa đủ hoặc DB chưa init xong. | Xem `ps -a`, `logs db`, script healthcheck, file secret và named volume. |
| API chờ init mãi hoặc Compose báo dependency không hoàn thành thành công | `init` exited non-zero hoặc command của job còn chạy. | `docker compose ps -a`, `logs init` và exit code process; không đổi điều kiện bừa bãi. |
| Init job exited 0 nhưng ứng dụng vẫn lỗi | Job báo success nhưng không thực hiện đúng hoặc không idempotent. | Kiểm tra artifact, file/DB schema và nội dung script. |
| API healthy nhưng DB query của API lỗi | Healthcheck API chỉ gọi HTTP, không kiểm tra DB credential/SQL. | Thử truy vấn có xác thực và kiểm tra cấu hình DB trong ứng dụng. |
| API không phân giải được `db` | API và DB không cùng network hoặc sai hostname. | Kiểm tra `service.networks`, Docker DNS, tên service và `socket.gethostbyname`. |
| API không có password file dù chờ DB healthy | `depends_on` không cấp secret. | Kiểm tra `services.api.secrets`, top-level `secrets`, đường dẫn `_FILE` và quyền. |
| Thay password file mà API vẫn từ chối xác thực | DB cũ trên volume giữ account/password, hoặc app không reload secret. | Làm rotation đúng phía DB + consumer, không chỉ sửa file nguồn. |
| Một service restart khiến service khác không tự reconnect | `depends_on` không tự sửa connection pool sau runtime failure. | Thêm retry/reconnect; phân biệt `restart` của Engine và của `depends_on`. |
| Khi bật profile tests, Compose báo dependency không hợp lệ | Profile/dependency graph hiệu lực không đồng bộ. | Kiểm tra `--profile`, `config --profiles` nếu có và `depends_on` bắt buộc. |
| Job smoke không chạy khi `up -d` | Job thuộc profile `tests` bị tắt theo mặc định. | Chủ động `--profile tests run --rm -T smoke`. |
| `docker compose up -d` thành công nhưng integration test thất bại | Up chỉ tạo/khởi động stack, không tự kiểm tra endpoint nghiệp vụ. | Dùng smoke test và kiểm tra mã thoát, logs, healthcheck và SQL/HTTP thật. |

### 10.3. Quy trình điều tra theo tầng

~~~mermaid
flowchart TD
    A["Dependent không khởi động<br/>hoặc request thất bại"] --> B["docker compose config<br/>Kiểm tra tên, depends_on, condition"]
    B --> C{"Dependency có container?"}
    C -->|Không| D["Kiểm tra profile, lệnh up,<br/>--no-deps và lỗi tạo resource"]
    C -->|Có| E{"Condition đã thỏa mãn?"}
    E -->|Chưa| F["service_started: process?<br/>service_healthy: healthcheck?<br/>completed: exit code?"]
    E -->|Đã| G["Kiểm tra network/DNS,<br/>secret, volume và app logs"]
    G --> H["HTTP/TCP/SQL hoặc nghiệp vụ thật"]
    H --> I{"Test pass?"}
    I -->|Không| J["Retry/permission/schema/<br/>request và dependency runtime"]
    I -->|Có| K["Ghi nhận stack sẵn sàng<br/>theo phạm vi phép thử"]
~~~

## 11. Dùng `depends_on` trong pipeline CI một cách đáng tin cậy

Một lỗi thường gặp trong CI là chỉ dùng:

~~~bash
docker compose up -d
echo "Integration test passed"
~~~

Lệnh `up -d` thành công không có nghĩa job test đã chạy hoặc mọi dependency đã phục vụ request đúng. Đồ thị `depends_on` giúp **sắp thứ tự**, nhưng CI vẫn cần thực hiện phép thử và giữ **mã thoát của test**.

### 11.1. Quy trình test được khuyến nghị cho lab

Với Bash:

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose up -d api || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=120 db init api
fi

docker compose down || true
exit "$rc"
~~~

Giải thích:

1. `up -d api` kéo theo dependency `db` và `init`, kiểm tra điều kiện của chúng.
2. Chỉ khi startup thành công, job `smoke` được chạy và kiểm tra HTTP qua network.
3. Biến `rc` giữ mã lỗi của lệnh `up` hoặc `smoke`; việc thu log hoặc cleanup sau đó **không che mất lỗi test**.
4. `down` giữ named volumes theo mặc định; trong CI có thể cần dọn dữ liệu theo chính sách môi trường, nhưng không tự thêm `-v` khi có dữ liệu cần bảo vệ.
5. Nếu pipeline chạy song song, nên cấp project name riêng cho từng job và cân nhắc port host động/khác nhau để tránh xung đột.

Khi chạy script có `set -e` hoặc dùng pipeline qua `tee`, cần cẩn trọng cách bảo toàn exit code; một câu lệnh log/cleanup thành công không được làm báo cáo test chuyển từ fail sang pass.

### 11.2. Cẩn trọng với `up --exit-code-from` khi có job init

Một lựa chọn khác của Compose trong test là `up --exit-code-from SERVICE`, thường kéo theo chế độ abort khi container kết thúc. Điều này phù hợp với stack mà bạn kiểm soát rõ service test là job kết thúc cần được theo dõi.

Nhưng ở lab này, **`init` chủ động thoát `0` trước khi `api` bắt đầu**. Nếu kết hợp tùy tiện `docker compose up --exit-code-from smoke` (kèm profile) với một one-shot init, chế độ abort-on-container-exit có thể phản ứng với việc `init` kết thúc quá sớm. Do đó, để người học quan sát quan hệ `service_completed_successfully`, cách rõ ràng hơn là **khởi động dependency ở chế độ detached trước rồi dùng `run --rm` cho smoke** như phần trên.

Nếu bạn chọn `up --exit-code-from` trong hệ thống thật, hãy thiết kế tập service, điều kiện dừng và hành vi job hoàn thành phù hợp; đừng giả định cờ này tương đương với `docker compose run --rm SERVICE`.

### 11.3. `up --wait` giúp gì?

Những bản Compose v2 hỗ trợ:

~~~bash
docker compose up -d --wait
~~~

Tùy chọn này đợi các service đang được điều phối đạt trạng thái running/healthy theo khả năng và mô hình của Compose, thay vì chỉ chờ lệnh tạo container kết thúc. Với stack chứa one-shot job, cần kiểm tra hành vi phiên bản cụ thể và không thay thế việc xác minh exit code của job cũng như request nghiệp vụ.

**Không nhầm lẫn:**

- `depends_on.condition: service_healthy`: ràng buộc **service phụ thuộc** phải đợi một dependency nhất định healthy trước khi khởi động.
- `up --wait`: điều chỉnh cách **lệnh CLI trả về** sau khi đợi trạng thái của các service được khởi động.
- Smoke test/SQL test: xác nhận một **hành vi nghiệp vụ hoặc tích hợp** đã thực sự thành công.

## 12. Các nguyên tắc thiết kế tốt

### 12.1. Chỉ khai báo dependency thật sự cần thiết

Không phải mọi service đều cần `depends_on` tới mọi service khác. Một dashboard chỉ đọc log có thể chạy độc lập; một worker không cần web gateway thì không nên phụ thuộc vào gateway chỉ để “xếp cho đẹp”.

Các dependency thừa làm đồ thị khó hiểu, tăng thời gian khởi động và khiến lỗi một service không liên quan có thể chặn startup của phần khác. Hãy vẽ luồng yêu cầu thực tế trước khi thêm cạnh vào đồ thị.

### 12.2. Đừng biến `depends_on` thành thời gian chờ cố định

Ví dụ dùng:

~~~yaml
command: ["/bin/sh", "-c", "sleep 30; start-app"]
~~~

có thể đôi khi chạy được, nhưng **không phải cơ chế sẵn sàng đáng tin cậy**: trên máy nhanh bạn lãng phí thời gian, trên CI tải cao 30 giây có thể vẫn không đủ.

Tốt hơn là có healthcheck phản ánh readiness và logic retry của consumer. Cũng không nên tăng `start_period`/`retries` thật lớn để che lỗi schema hoặc credential; trước tiên đọc logs để xác định nguyên nhân.

### 12.3. Thiết kế job one-shot rõ ràng và idempotent

Với migration/seed job:

- Script phải trả exit code `0` **chỉ khi hoàn thành yêu cầu**.
- Trả nonzero khi không thể tiếp tục; đừng thêm `|| true` sau lệnh quan trọng rồi báo success.
- Nên có khóa hoặc cơ chế loại trừ đồng thời nếu nhiều job có thể chạy chung database.
- Phải phân biệt “không cần chạy vì đã hoàn thành” với “bị bỏ qua do lỗi”.
- Tránh ghi đè dữ liệu bền vững khi project restart hoặc một job chạy lại.

`service_completed_successfully` quản lý **điều kiện kết thúc**, không tự làm migration idempotent.

### 12.4. Tách healthcheck khỏi hành vi nghiệp vụ ở nơi phù hợp

Một HTTP `/healthz` có thể chỉ cho biết process lắng nghe. Nếu hệ thống cần database để phục vụ request, hãy xác định xem readiness endpoint có nên kiểm tra DB hay không, cân nhắc tránh tạo tải hoặc dependency cascade quá mức. Kết hợp:

- Liveness: process có cần được restart không?
- Readiness: service có nhận request được không?
- Business test: luồng thực tế có đúng không?

Docker Compose healthcheck thường phản ánh trạng thái container và có một định nghĩa kiểm tra mỗi service; phân chia các lớp này là quyết định thiết kế ứng dụng, không phải các condition riêng của `depends_on`.

### 12.5. Bảo vệ secrets và dữ liệu

Không đặt plaintext DB password vào `environment` chỉ để lab nhanh. Khi dùng image có hỗ trợ `*_FILE`, cấp secret cho đúng service và bảo vệ file nguồn. Với MariaDB, named volume giữ dữ liệu; đừng xóa bằng `down -v` nếu còn cần dữ liệu, và đừng mong thay file password tự thay credential trong DB đã khởi tạo.

Dùng network rõ ràng để giới hạn luồng service, tránh publish DB ra host nếu không có nhu cầu. `depends_on` có ích cho thứ tự nhưng không phải cơ chế bảo mật.

## 13. Bài tập thực hành

### Bài A — Vẽ đồ thị phụ thuộc

Cho cấu hình:

~~~yaml
services:
  gateway:
    depends_on:
      - api
  api:
    depends_on:
      - db
      - cache
  worker:
    depends_on:
      - db
  db:
    image: mariadb:11.4
  cache:
    image: redis:7-alpine
~~~

Đây là trích đoạn mô tả quan hệ; một số image/service khác cần định nghĩa đầy đủ để chạy. Hãy vẽ đồ thị, chỉ ra những service có thể khởi động song song, và giải thích thứ tự dừng hợp lý.

**Tiêu chí đạt:** `db` và `cache` không có cạnh phụ thuộc với nhau; không áp đặt thứ tự tuyệt đối giữa chúng. `gateway` phụ thuộc API, còn `worker` không cần phụ thuộc gateway.

### Bài B — Phân biệt started và healthy

Trong lab, thay tạm thời điều kiện của API với DB thành:

~~~yaml
depends_on:
  db:
    condition: service_started
  init:
    condition: service_completed_successfully
~~~

Dự đoán khả năng API khởi động khi DB chưa healthy. Sau đó khôi phục `condition: service_healthy` và quan sát `docker compose ps -a` cùng `logs db api`.

**Tiêu chí đạt:** Giải thích vì sao không thể khẳng định DB đã sẵn sàng chỉ từ việc process started. Không sửa file secret hoặc xóa named volume để tạo lỗi thử nghiệm này.

### Bài C — Tạo một job init thất bại có kiểm soát

Trong **bản sao lab thử nghiệm**, đổi command của `init` để kết thúc với `exit 17` thay vì `0`. Tạo lại stack theo quy trình an toàn của project, rồi quan sát:

~~~bash
docker compose ps -a
docker compose logs --tail=80 init api
~~~

**Tiêu chí đạt:** Giải thích vì sao `service_completed_successfully` không được thỏa mãn và API không nên được coi là đã khởi động theo điều kiện. Khôi phục command đúng sau bài; không dùng `down -v` nếu muốn giữ data volume.

### Bài D — Chứng minh network không được tạo bởi `depends_on`

Trong bản lab thử nghiệm, tạm bỏ `backend` khỏi `api.networks` hoặc chuyển API sang một mạng không chung với DB, nhưng vẫn giữ `depends_on: db: condition: service_healthy`. Sau khi cấu hình hợp lệ và service khởi động, thử:

~~~bash
docker compose exec -T api python -c "import socket; print(socket.gethostbyname('db'))"
~~~

**Tiêu chí đạt:** Nêu vì sao Compose có thể thỏa mãn quan hệ startup nhưng API không phân giải/không kết nối DB qua network đã tách. Khôi phục cấu hình và kiểm chứng lại khi hoàn tất.

### Bài E — Viết test CI giữ mã lỗi

Từ lab, viết Bash script chạy `docker compose up -d api`, sau đó `docker compose --profile tests run --rm -T smoke`. Khi test fail, thu `ps -a` và `logs`, dọn project, cuối cùng trả **mã thoát của test**.

**Tiêu chí đạt:** Script không báo PASS chỉ vì lệnh `logs` hoặc `down` chạy thành công.

### Bài F — Phân biệt hai ý nghĩa của `restart`

So sánh:

~~~yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

**Tiêu chí đạt:** Giải thích `services.api.restart` do Docker runtime áp dụng, còn `depends_on.db.restart` gắn với thao tác Compose rõ ràng trên dependency; cả hai không thay thế retry/reconnect khi DB mất kết nối.

### Bài G — Review một stack production

Một API phụ thuộc DB, Redis và dịch vụ telemetry không bắt buộc. Hãy phân loại:

- DB cần healthy trước khi khởi tạo API; API vẫn cần retry nếu DB lỗi về sau.
- Redis có thể cần một healthcheck đáp ứng mục tiêu nghiệp vụ.
- Telemetry có thể được khai báo dependency tùy chọn ở phiên bản hỗ trợ hoặc tách khỏi startup graph, miễn app chịu được việc telemetry vắng mặt.
- Migration cần là job có exit code đúng, schema version, kiểm soát concurrency và rollback.
- DB data cần named/external volume phù hợp; mật khẩu qua secrets; network tách nhóm theo luồng thực tế.

**Tiêu chí đạt:** Đưa ra lý do cho từng cạnh dependency; không thêm dependency vì các service đơn thuần cùng chạy trong project.

## Câu hỏi ôn tập

1. Khi viết `api.depends_on: [db]`, service nào là dependent, service nào là dependency?
2. Compose dùng quan hệ `depends_on` để điều phối startup và shutdown ra sao? Nó có quyết định thứ tự giữa hai dependency hoàn toàn độc lập không?
3. Cú pháp ngắn khác gì `condition: service_healthy`?
4. `service_completed_successfully` phù hợp với job nào? Vì sao không phù hợp cho database server chạy lâu dài?
5. Nếu DB healthy lúc API start nhưng sau đó DB crash, `depends_on` có tự sửa connection pool của API không?
6. Vì sao một API cần `DB_HOST=db` và cùng network với DB dù đã có `depends_on`?
7. Vì sao top-level `secrets` và `depends_on` chưa đủ để API đọc được DB password?
8. `depends_on.restart: true` và `services.api.restart: unless-stopped` khác nhau thế nào?
9. Một job `init` exited `0` có bảo đảm schema đúng không? Nếu không, ai chịu trách nhiệm kiểm tra?
10. Tại sao `docker compose config -q` trả `0` không chứng minh toàn bộ stack đã sẵn sàng?
11. Vì sao khi có một one-shot init job, phải cẩn trọng với `up --exit-code-from` và chế độ abort-on-container-exit?
12. Trong CI, bạn sẽ kết hợp `up`, `ps`, `logs` và job smoke test như thế nào để không che mã lỗi?
13. Khi nào `required: false` có thể hữu ích, và vì sao không nên dùng nó để bỏ qua database bắt buộc?
14. Phân biệt vai trò của healthcheck, restart policy, timeout/retry và application readiness trong một hệ thống nhiều container.

**Ghi nhớ:** `depends_on` là bản mô tả **đồ thị quan hệ phụ thuộc** của Docker Compose. Dạng ngắn chỉ cung cấp điều phối khởi động cơ bản; dạng dài cho phép đợi dependency `service_started`, `service_healthy` hoặc `service_completed_successfully`. Nhưng **dependency chạy đúng thứ tự không đồng nghĩa toàn bộ ứng dụng đã hoạt động đúng**. Hãy kết hợp network, environment, secrets, volume, healthcheck, retry và các phép thử HTTP/SQL thực tế để dựng một stack phát triển hoặc kiểm thử tích hợp có thể tái tạo và chẩn đoán được.

