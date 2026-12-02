# Khai báo nhiều network để phân chia các nhóm dịch vụ trong Docker Compose

## Mục tiêu học tập

Một ứng dụng nhiều container thường có các nhóm giao tiếp khác nhau: reverse proxy nhận request từ máy người dùng; API trao đổi với proxy và database; database chỉ phục vụ các thành phần xử lý dữ liệu. Nếu tất cả service đều dùng chung một mạng Compose, cấu hình vẫn có thể chạy được nhưng ranh giới giao tiếp không thể hiện rõ trong mô hình.

Trong chương **Mạng và phân giải tên**, bài này tập trung vào cách khai báo **nhiều network** và gắn từng service vào đúng nhóm mạng. Sau khi hoàn thành, bạn có thể:

- Giải thích vì sao network của Compose là **phạm vi kết nối và phân giải tên**, không chỉ là một tên tùy ý trong YAML.
- Khai báo hai network `front` và `back`, với một service nằm trên **cả hai** để làm cầu nối ở tầng ứng dụng.
- Hiểu cách truy cập service bằng **tên service** như `api` hoặc `db`, thay vì hardcode IP container.
- Phân biệt `ports` (publish ra host), `expose` (mô tả cổng nội bộ) và việc các container cùng network kết nối trực tiếp.
- Sử dụng `internal: true` đúng mục đích, hiểu giới hạn của cách phân tách mạng và lý do network không phải cơ chế bảo mật duy nhất.
- Xem mô hình bằng `docker compose config`, quan sát membership với `docker network inspect` và thử DNS/TCP/HTTP để xác minh kết nối thật.
- Xử lý lỗi DNS, thiếu network chung, sai cổng nội bộ và thay đổi IP khi container được tạo lại.

> Phạm vi: Docker Compose v2 với Docker Engine đang chạy, minh họa trên network driver `bridge` thông dụng của Docker Engine. Hành vi chi tiết có thể khác với Docker Desktop, hệ điều hành hoặc driver mạng khác. Ví dụ được thiết kế cho môi trường phát triển/kiểm thử tích hợp; muốn triển khai production cần bổ sung chính sách bảo mật và quan sát phù hợp.

## 1. Tại sao một project Compose cần nhiều network?

Nếu không chỉ định network riêng cho các service, Compose thường kết nối chúng vào một **default network** do project quản lý. Trên mạng chung đó, các service có thể tìm nhau qua DNS theo tên service và giao tiếp đến cổng mà tiến trình đang lắng nghe.

Đây là điểm khởi đầu tiện lợi, nhưng trong stack có reverse proxy, API, database và worker, ta thường muốn thể hiện rõ:

- **Mạng phía trước (`front`):** dành cho reverse proxy và API; chỉ proxy publish cổng ra host.
- **Mạng phía sau (`back`):** dành cho API và database; database không cần xuất hiện trên mạng của proxy.
- **Service giao giữa hai mạng (`api`):** tham gia cả `front` và `back` vì API phải nhận request từ proxy, đồng thời kết nối DB.
- **Service chỉ có mạng sau (`db`):** không chia sẻ network với proxy.

~~~mermaid
flowchart LR
    User["Máy host / trình duyệt<br/>127.0.0.1:8080"]
    subgraph Front["Network front"]
      Gateway["gateway: Nginx<br/>cổng 80"]
      ApiFront["api: Python HTTP<br/>cổng 8000"]
    end
    subgraph Back["Network back<br/>internal: true"]
      ApiBack["api: cùng container<br/>giao diện mạng thứ hai"]
      DB["db: MariaDB<br/>cổng 3306"]
    end
    User -->|"HTTP qua port mapping"| Gateway
    Gateway -->|"http://api:8000"| ApiFront
    ApiFront --- ApiBack
    ApiBack -.->|"db:3306"| DB
~~~

Hai ô `api` trong sơ đồ chỉ **một service/container có hai giao diện mạng**, không phải hai bản sao của API.

### Điều mô hình này cho phép và không cho phép

| Cặp service | Có mạng chung? | Khả năng giao tiếp mong đợi |
|---|---|---|
| `gateway` → `api` | Có, `front` | Proxy dùng `api:8000` trên mạng front. |
| `api` → `db` | Có, `back` | API dùng `db:3306` trên mạng back. |
| `gateway` → `db` | Không | Gateway không tự có đường DNS/kết nối trực tiếp qua các network Compose này. |
| Máy host → `gateway` | Qua `ports` | Truy cập `127.0.0.1:8080`, được chuyển tới `gateway:80`. |
| Máy host → `db` | Không publish cổng | Không có mapping `localhost:3306` do Compose tạo cho DB. |

**Đừng hiểu nhầm:** Phân tách network giúp giới hạn **kết nối trực tiếp mặc định** giữa các nhóm container. Nó không phải firewall ứng dụng hoàn chỉnh, cơ chế phân quyền SQL, chính sách chống SSRF hay bảo đảm tuyệt đối không có đường chuyển tiếp khác. `api` cùng tham gia hai mạng nên chính phần mềm trong API (hoặc một proxy chạy trên nó) vẫn có thể chuyển tiếp dữ liệu giữa các phía; đây là lý do phải kết hợp xác thực, quyền tối thiểu và kiểm soát đầu vào.

## 2. Cú pháp khai báo nhiều network

Trong Compose, định nghĩa network ở cấp cao nhất:

~~~yaml
networks:
  front:
  back:
    internal: true
~~~

Sau đó mỗi service khai báo danh sách network sẽ tham gia:

~~~yaml
services:
  gateway:
    networks:
      - front

  api:
    networks:
      - front
      - back

  db:
    networks:
      - back
~~~

Đây là **khung minh họa membership**; để chạy được, mỗi service còn phải có `image` hoặc `build` và các cấu hình ứng dụng khác.

Các nguyên tắc:

1. `networks` cấp cao **định nghĩa tài nguyên mạng**; `services.<service>.networks` **chọn network** cho một service.
2. Một service có thể tham gia nhiều mạng; Compose/Docker gắn thêm network endpoint cho container đó.
3. Khi một service khai báo `networks:` riêng, nó không tự được gắn thêm default network chỉ vì default network tồn tại. Hãy khai báo đủ những mạng nó cần.
4. Tên `front` và `back` là **tên logic trong project**. Khi Compose tự quản lý network, tên thực trên Docker Engine thường có tiền tố project, chẳng hạn `split-network-lab_front`.
5. Các service phải có ít nhất một mạng chung để trực tiếp kết nối qua tên service trong phạm vi network đó. Nếu không, một tên như `db` thường không được phân giải từ container chỉ ở `front`.

Mạng `internal: true` yêu cầu Docker tạo một network có tính chất cô lập khỏi kết nối bên ngoài theo driver hỗ trợ. Nó đặc biệt hữu ích khi một DB hoặc cache chỉ cần trao đổi nội bộ, nhưng không thay thế thiết lập quyền cho DB và không ngăn một service **đồng thời nối với mạng khác** truy cập tài nguyên mà nó có quyền.

## 3. Lab có thể dựng: gateway + API + MariaDB

Ta dùng ba service:

- `gateway`: Nginx nhận HTTP từ host và reverse proxy tới API.
- `api`: Python HTTP server dùng image công khai, đồng thời có quyền truy cập mạng của database để thử kết nối.
- `db`: MariaDB dùng named volume, mật khẩu từ file secret và healthcheck.

Để bài tập có thể tái tạo, dùng các file sau:

~~~text
split-network-lab/
├── compose.yaml
├── .env
├── .gitignore
├── nginx/
│   └── default.conf
└── secrets/
    ├── db_password.txt
    └── db_root_password.txt
~~~

### 3.1. Chuẩn bị file secret cục bộ

Trên Linux, macOS hoặc WSL có OpenSSL:

~~~bash
mkdir -p nginx secrets
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

Mỗi file chứa một giá trị mật khẩu riêng, dùng trong lab. Nếu máy không có OpenSSL, hãy tạo hai giá trị mạnh bằng công cụ đáng tin cậy thay vì dùng cùng một mật khẩu ngắn cho root và user ứng dụng.

Trong `.gitignore`:

~~~gitignore
secrets/
.env.local
~~~

Trong `.env` (chỉ cấu hình không nhạy cảm):

~~~dotenv
WEB_PORT=8080
~~~

Không commit file secret hoặc in nội dung mật khẩu ra log. Compose secrets ở môi trường local sử dụng file trên host; chúng cần được bảo vệ quyền truy cập và không tự mang chức năng của một hệ thống vault.

### 3.2. File `compose.yaml` đầy đủ

~~~yaml
name: split-network-lab

services:
  gateway:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - front
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

  api:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    environment:
      DB_HOST: db
      DB_PORT: "3306"
    volumes:
      - api_data:/srv
    networks:
      front:
        aliases:
          - api-edge
      back: {}
    depends_on:
      db:
        condition: service_healthy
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
      - back
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true

volumes:
  api_data:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

Đây là cấu hình của một project phát triển nhỏ. Image dùng tag cố định theo dòng phát hành, nhưng tag có thể được cập nhật trên registry; để kiểm thử tái tạo chặt chẽ hơn, cần pin digest và kiểm soát nguồn image theo quy trình tổ chức.

### 3.3. File `nginx/default.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    access_log /dev/stdout;
    error_log /dev/stderr warn;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        proxy_pass http://api:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Nginx dùng `api:8000` vì `gateway` và `api` đều nằm trên `front`. Nó **không** cần dùng IP container hoặc publish cổng 8000 ra host. `/healthz` là endpoint riêng của Nginx; `/` được proxy sang Python HTTP server.

Không mount file Nginx này vào một đường dẫn không tồn tại hoặc mount nhầm một thư mục thay vì file. Với Compose, đường dẫn `./nginx/default.conf` được hiểu tương đối theo ngữ cảnh của file cấu hình/project; hãy tạo file trước khi chạy.

### 3.4. Đọc cấu hình hiệu lực trước khi `up`

~~~bash
docker compose config -q
docker compose config --networks
docker compose config --services
docker compose config
~~~

Cần quan sát trong `config`:

| Thành phần | Điều phải thấy |
|---|---|
| `gateway.networks` | Chỉ có `front`. |
| `api.networks` | Có cả `front` và `back`; alias `api-edge` chỉ khai báo trên `front`. |
| `db.networks` | Chỉ có `back`. |
| `networks.back.internal` | `true`. |
| `gateway.ports` | Cổng host nội suy từ `WEB_PORT`, mặc định 8080; target 80 trong container. |
| `db.secrets` | Hai file secret được cấp cho DB; **không** được cấp cho gateway. |
| `db.volumes` | Named volume `db_data` được gắn vào `/var/lib/mysql`. |

`docker compose config` kiểm tra mô hình cấu hình đã nội suy và chuẩn hóa; nó không tạo network hay container và không bảo đảm image, secret, cổng host hoặc kết nối mạng thực tế luôn hợp lệ. Nếu output có thông tin nhạy cảm từ environment hay build args của project khác, đừng chia sẻ nguyên kết quả.

## 4. Khởi động và xác minh đường đi HTTP

Từ thư mục `split-network-lab/`:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=80 db api gateway
~~~

Thứ tự phụ thuộc theo ví dụ:

1. `db` bắt đầu khởi tạo dữ liệu và cần đạt `healthy`.
2. `api` được bắt đầu khi `db` healthy; Python server đạt healthcheck tại `127.0.0.1:8000`.
3. `gateway` khởi động khi `api` healthy và bắt đầu nhận request.

Điều kiện `depends_on: condition: service_healthy` giúp đợi readiness ở **thời điểm khởi động**, không bắt Compose liên tục sửa mọi lỗi dependency về sau. Khi DB/HTTP server chết sau đó, ứng dụng thật vẫn cần xử lý timeout, reconnect và retry.

### 4.1. Tạo nội dung để biết request thật đến API

Ghi file HTML vào named volume của `api`:

~~~bash
docker compose exec -T api sh -c \
  'printf "%s\n" "response-from-api-network" > /srv/index.html'
~~~

Sau đó thử từ host:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
~~~

Kết quả mong đợi:

- `/healthz` trả mã HTTP `200` và body `ok` từ **Nginx**.
- `/` trả mã HTTP `200` và body chứa `response-from-api-network` do **Python HTTP server** cung cấp.
- Log gateway ghi nhận request; log Python có thể ghi request GET từ mạng Compose.

Nếu `WEB_PORT` khác 8080, dùng cổng đã được phân giải trong `docker compose config` hoặc xác định bằng `docker compose port gateway 80`. Trên PowerShell, có thể sử dụng `curl.exe -i` thay cho `curl` để tránh alias của một số phiên bản.

**Bằng chứng của phép thử:** Có thể truy cập từ host đến `gateway` qua port mapping, và `gateway` liên hệ được `api` trên network `front`. Phép thử này **chưa** xác nhận tài khoản database hoặc truy vấn SQL. Ta sẽ kiểm tra riêng kết nối DB từ API.

### 4.2. Kiểm tra gateway nhìn thấy API qua `front`

Bên trong image Nginx Alpine, dùng `wget`:

~~~bash
docker compose exec -T gateway wget -qO- http://api:8000/
docker compose exec -T gateway wget -qO- http://api-edge:8000/
~~~

Cả `api` (tên service) và `api-edge` (alias được khai báo trên `front`) cùng tham chiếu service API trên mạng mà gateway chia sẻ. Kết quả mong đợi chứa chuỗi của `index.html`.

Alias `api-edge` không phải tên global cho toàn hệ thống; đó là tên **trong phạm vi network front**. Khi một service tham gia nhiều mạng, alias có thể khác nhau theo từng mạng.

## 5. Kiểm tra phân giải tên và kết nối ở mạng `back`

Service `api` tham gia cả `front` và `back`; do đó nó có thể tìm `db` bằng tên service trên `back`.

### 5.1. Thử DNS và TCP từ container API

Image Python có module chuẩn `socket`. Chạy:

~~~bash
docker compose exec -T api python -c "import socket; print('db resolves to', socket.gethostbyname('db'))"
~~~

Kỳ vọng: lệnh in địa chỉ IP nội bộ hiện tại của container DB. IP cụ thể phụ thuộc project, network, lần chạy; **không hardcode địa chỉ được in ra** vào config hay chương trình.

Thử kết nối TCP đến MariaDB:

~~~bash
docker compose exec -T api python -c "import socket; s = socket.create_connection(('db', 3306), timeout=5); print('db TCP reachable'); s.close()"
~~~

Nếu DB thực sự lắng nghe trên cổng 3306 và mạng ổn định, lệnh sẽ in `db TCP reachable`.

**Giới hạn:** TCP kết nối được chỉ chứng minh có đường mạng tới socket MariaDB, không chứng minh username/password hợp lệ, schema tồn tại hoặc truy vấn SQL thành công. Khi viết API thực, cần thực hiện một truy vấn có xác thực để kiểm tra lớp nghiệp vụ.

### 5.2. Thử từ gateway tới tên DB

Ở gateway chỉ tham gia `front`, thử một phép kiểm tra DNS bằng công cụ có sẵn trong image:

~~~bash
docker compose exec -T gateway sh -c 'nslookup db'
~~~

Trên image Nginx Alpine có BusyBox `nslookup`, phép thử này thường thất bại với lỗi không tìm thấy tên `db` vì DB chỉ nằm trên network `back`. **Mã thoát khác 0 là kết quả dự kiến của phép thử cô lập**, không phải service gateway bị hỏng.

Nếu image bạn dùng không có `nslookup`, hãy chạy một công cụ DNS tương đương trong container chẩn đoán được gắn vào đúng network; đừng coi thông báo `command not found` là bằng chứng network đã cô lập.

Ngược lại:

~~~bash
docker compose exec -T gateway sh -c 'nslookup api'
docker compose exec -T api python -c "import socket; print(socket.gethostbyname('db'))"
~~~

Các phép thử trên giúp phân biệt hai câu hỏi: **có tên DNS trong phạm vi mạng không?** và **dịch vụ ở đích có đang lắng nghe cổng cần thiết không?**

Đừng dùng `ping` làm bằng chứng duy nhất: nhiều image không cài `ping`, chính sách ICMP có thể khác TCP, và một container có thể trả lời ICMP nhưng ứng dụng cổng 3306 vẫn hỏng.

## 6. Quan sát network thực tế bằng Docker CLI

Compose cấp tên network logic; Docker Engine tạo đối tượng network với tên thực. Trong lab với `name: split-network-lab`, các tên thường là:

~~~text
split-network-lab_front
split-network-lab_back
~~~

Quan sát:

~~~bash
docker network ls
docker network inspect split-network-lab_front
docker network inspect split-network-lab_back
~~~

Đọc các trường:

- `Driver`: thường là `bridge` trong lab.
- `Internal`: `false` cho `front` và `true` cho `back` trong mô hình này.
- `Containers`: những container/endpoint đang gắn với network.
- `IPAM.Config`: thông tin dải địa chỉ Docker chọn cho network.

**Kỳ vọng membership:**

| Network | Container liên quan |
|---|---|
| `split-network-lab_front` | `gateway` và `api`. |
| `split-network-lab_back` | `api` và `db`. |

Nếu tên thực khác (do `-p`, `COMPOSE_PROJECT_NAME` hoặc tên network được custom), lấy từ `docker network ls` hoặc `docker compose config` rồi inspect đúng đối tượng, thay vì cố đoán tiền tố.

Có thể xem container cụ thể với `docker inspect`, nhưng hãy chọn tên/ID thật lấy từ `docker compose ps -a`. Nếu môi trường chứa biến/secret nhạy cảm, không đăng nguyên output `docker inspect` lên diễn đàn vì nó có thể chứa thông tin cấu hình, kể cả environment.

### Vì sao cần cả `config` và `network inspect`?

`config` cho thấy Compose **định tạo** network và membership thế nào. `docker network inspect` cho thấy Docker Engine **đã tạo** network nào và container nào đang gắn vào đó. Nếu `config` đúng nhưng runtime sai, điều tra bước `up`, network tồn tại trước đó, trạng thái container và lỗi Engine thay vì chỉ sửa YAML.

## 7. Phân biệt `ports`, `expose` và mạng nội bộ

Ví dụ:

~~~yaml
services:
  gateway:
    ports:
      - "127.0.0.1:8080:80"

  api:
    expose:
      - "8000"

  db:
    # Không khai báo ports hoặc expose
    image: mariadb:11.4
~~~

Đoạn này là ví dụ về **các trường liên quan cổng**, không phải stack độc lập hoàn chỉnh.

| Khai báo | Ý nghĩa |
|---|---|
| `ports: ["127.0.0.1:8080:80"]` | Publish cổng 80 của container tới cổng 8080 trên loopback host. |
| `expose: ["8000"]` | Khai báo cổng nội bộ để mô tả/chia sẻ thông tin cấu hình, **không** publish ra host. |
| Không khai báo `ports`/`expose` | Container cùng network vẫn có thể kết nối đến cổng mà ứng dụng đang lắng nghe. |

**Điều quan trọng:** `expose` không phải “mở cổng cho các service cùng network” theo nghĩa một danh sách ACL bắt buộc. Các container chia sẻ network có thể kết nối đến cổng đang lắng nghe dù `expose` không được khai báo; Dockerfile `EXPOSE` cũng chủ yếu là thông tin mô tả. Việc có đường mạng không đủ để ứng dụng phục vụ đúng: tiến trình còn phải bind địa chỉ phù hợp (ví dụ `0.0.0.0:8000`, không chỉ `127.0.0.1:8000` của chính container).

### Vì sao không publish cổng database trong lab?

`db` chỉ có `networks: [back]` và không có `ports`. API vẫn truy cập qua `db:3306` vì chúng chia sẻ network back. Khi không publish `3306`, Compose không tạo ánh xạ `127.0.0.1:3306` trên host cho DB, giúp giảm bề mặt tiếp xúc không cần thiết.

Nếu công cụ quản trị trên host cần kết nối DB trong môi trường phát triển, bạn có thể cân nhắc publish có kiểm soát (chẳng hạn chỉ bind loopback), dùng port forwarding/tunnel hoặc chạy công cụ quản trị trong cùng mạng Compose. Đừng đổi thiết kế chỉ để “dễ gọi” bằng cách publish DB ra mọi interface `0.0.0.0` mà không đánh giá xác thực và chính sách truy cập.

## 8. `internal: true`: mục tiêu và giới hạn

Trong lab, `back` được khai báo:

~~~yaml
networks:
  back:
    driver: bridge
    internal: true
~~~

Theo khả năng của driver Docker, một network internal được tạo để cô lập các container kết nối với network đó khỏi kết nối bên ngoài qua chính network ấy. Cách này phù hợp cho các service chỉ trao đổi nội bộ như DB, cache, hoặc worker xử lý dữ liệu.

Tuy nhiên phải phân biệt:

- `db` **chỉ** ở mạng `back` nên không có đường ra ngoài thông thường qua một mạng Compose khác trong lab.
- `api` ở **cả `front` và `back`**. Dù `back` internal, API có thể có đường ra ngoài qua `front` nếu môi trường và driver cho phép. Không thể suy ra “API hoàn toàn không có internet”.
- `gateway` không chia sẻ `back` nên không trực tiếp tìm `db` qua DNS của network đó; nhưng gateway có thể gửi request cho API, và API có thể kết nối DB theo nghiệp vụ.
- Internal network không thay thế xác thực DB, mật khẩu mạnh, giới hạn quyền user SQL, firewall cấp host, policy network bổ sung, kiểm soát container đặc quyền hay quy tắc bảo mật ứng dụng.

**Quy tắc thiết kế:** Chỉ đưa một service vào những network thật sự cần. Một service đang nối hai nhóm mạng là **điểm giao tiếp có chủ đích**; cần review quyền của nó và traffic mà nó cho phép chuyển tiếp.

## 9. Tên service, alias và DNS khi có nhiều network

### 9.1. Dùng tên service thay cho IP

Trong lab:

~~~text
gateway -> http://api:8000
api     -> db:3306
~~~

Compose thiết lập phân giải tên trong phạm vi các network do Docker quản lý. Tên service là địa chỉ ổn định hơn so với IP container. Khi container được thay thế, IP có thể đổi; ứng dụng nên **phân giải lại tên và xử lý retry** thay vì cache một IP vô thời hạn.

Việc gọi `localhost:3306` từ container `api` thường **không** đến database, mà tìm cổng 3306 của **chính container API**. Tương tự, từ host không thể tự dùng hostname `db` nếu máy host không có DNS riêng được cấu hình cho tên đó.

### 9.2. Alias theo từng network

Trong `api` của lab:

~~~yaml
networks:
  front:
    aliases:
      - api-edge
  back: {}
~~~

Tên `api-edge` chỉ được khai báo làm alias trên `front`. Cả `gateway` và `api` chung `front` nên `gateway` có thể gọi `http://api-edge:8000`.

Nếu bạn muốn một tên khác dùng ở mạng `back`, phải khai báo alias **trên back** tương ứng. Không nên dùng cùng một alias cho nhiều service trên một network nếu bạn cần ánh xạ đích rõ ràng; khi alias được chia sẻ, việc hostname trỏ tới container nào có thể không xác định theo ý định của bạn.

### 9.3. Khi scale hoặc tạo lại container

Nếu scale một service lên nhiều replica, DNS cho tên service có thể trả về nhiều địa chỉ tùy driver/cách triển khai. Đừng dựa vào thứ tự trả kết quả hoặc IP cố định. Cần dùng load balancing, retry và thiết kế ứng dụng thích hợp.

Một vấn đề thực tế của reverse proxy: một số cấu hình Nginx phân giải hostname upstream **khi khởi động** và có thể giữ IP cũ. Nếu `api` được tạo lại trong khi gateway còn chạy, proxy có thể mất kết nối tới IP cũ dù DNS của Compose đã cập nhật. Trong lab, có thể khởi động lại gateway sau khi API đổi để chẩn đoán; trong hệ thống chạy lâu dài, cấu hình cơ chế DNS resolver/re-resolution phù hợp với phiên bản proxy và thử nghiệm failover thật.

Không dùng `container_name` hoặc static IP chỉ để tránh xử lý DNS/reconnect. `container_name` còn hạn chế cách scale một số service; cơ chế service discovery và retry thường là lựa chọn tốt hơn.

## 10. Khi nào dùng network bên ngoài project?

Mặc định Compose tạo và quản lý các network được khai báo của project; `docker compose down` có thể xóa network do project quản lý sau khi container đã rời mạng, nhưng không xóa network được đánh dấu external.

Trong trường hợp hai project thật sự cần dùng chung một mạng do đội hạ tầng quản lý, có thể dùng **external network**. Ví dụ một project có:

~~~yaml
services:
  proxy:
    image: nginx:1.27-alpine
    networks:
      - shared_edge

networks:
  shared_edge:
    external: true
    name: organization-dev-edge
~~~

Network `organization-dev-edge` **phải tồn tại trước** khi `docker compose up`:

~~~bash
docker network create organization-dev-edge
~~~

Ví dụ này là tình huống độc lập với lab `front/back`; không chạy lệnh tạo network trên nếu bạn không có mục đích chia sẻ giữa project. Với `external: true`, Compose không tự tạo network ấy và không tự xóa nó khi down.

**Cảnh báo kiến trúc:** Dùng chung network giữa nhiều project làm tăng phạm vi kết nối và khả năng trùng alias/tên; nó có thể phá ranh giới cô lập vốn có giữa các project. Chỉ chọn khi thực sự có yêu cầu, quyền quản lý và quy tắc đặt tên rõ ràng.

`name:` ở cấp network cũng cho phép dùng một tên network xác định thay vì tên được prefix theo project; hãy cân nhắc nguy cơ trùng tên và môi trường CI chạy song song. Với các stack test độc lập, để Compose tạo network theo project name thường dễ tránh xung đột hơn.

## 11. Chẩn đoán sự cố khi chia nhiều network

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
|---|---|---|
| `gateway` báo không tìm thấy hostname `api` | Hai service không chung `front`; API chưa gắn network; hoặc proxy khởi động trước khi tên sẵn sàng. | Xem `docker compose config`, `ps -a`, `docker network inspect ..._front`, `logs gateway` và thứ tự phụ thuộc. |
| `api` không phân giải được `db` | API thiếu `back` hoặc DB không gắn network. | Kiểm tra membership của cả hai trên `back`; chạy `socket.gethostbyname('db')` từ API. |
| Phân giải được `db` nhưng TCP 3306 bị từ chối | DB chưa lắng nghe/khởi tạo xong, container lỗi hoặc đang dùng sai cổng. | `docker compose ps -a`, `logs db`, healthcheck và thử `socket.create_connection` sau khi DB ready. |
| `gateway` không phân giải `db` | Theo thiết kế gateway chỉ ở `front`, DB chỉ ở `back`. | Xác nhận đây là kết quả mong muốn, không tự thêm gateway vào `back` chỉ để phép thử qua. |
| Host gọi `localhost:8000` không được | API không publish cổng 8000 ra host. | Gọi qua `gateway:8080` đã publish hoặc dùng `docker compose exec` để kiểm tra nội bộ. |
| Host gọi `localhost:8080` không được | Cổng host nội suy khác, gateway chưa running/healthy hoặc Nginx không listen. | `docker compose port gateway 80`, `ps`, `logs gateway`, `curl /healthz`. |
| `/healthz` trả 200 nhưng `/` trả 502 | Nginx chạy nhưng upstream API không truy cập được, IP cache cũ hoặc API chưa ready. | Thử `wget http://api:8000/` từ gateway, xem `logs api gateway` và quá trình recreate. |
| DB không truy cập internet để tải thêm gói | `back` internal và DB chỉ nối back; hành vi cô lập có thể là chủ đích. | Không thêm network ngoài nếu không cần; đưa dependency vào image trước khi chạy hoặc xét lại yêu cầu vận hành. |
| Một service không thấy network default | Service đã khai báo `networks` riêng nên không tự nối default. | Liệt kê tường minh mọi network service cần trong YAML. |
| `docker network inspect` báo network không tồn tại | Chưa `up`, project name khác hoặc đối tượng bị xóa. | Chạy `config`, xác định project và tên network thực bằng `docker network ls`. |
| IP của API đổi rồi kết nối cũ hỏng | Container recreate làm IP thay đổi, client/proxy cache IP hoặc connection cũ. | Dùng hostname, re-resolve, retry và kiểm tra cấu hình proxy; không hardcode IP. |
| `config -q` PASS nhưng ứng dụng lỗi | YAML hợp lệ không bảo đảm DNS, port, secret hoặc DB thực tế đã sẵn sàng. | Kết hợp `ps`, `logs`, `network inspect` và request/TCP/SQL thật. |

### Trình tự điều tra khuyến nghị

~~~mermaid
flowchart TD
    Start["Service A không gọi được service B"] --> Config["Kiểm tra docker compose config"]
    Config --> Common{"A và B chung network?"}
    Common -->|Không| Fix["Sửa service.networks<br/>theo ranh giới mong muốn"]
    Common -->|Có| Runtime["ps -a và network inspect"]
    Runtime --> Attached{"Hai container thực sự đã gắn mạng?"}
    Attached -->|Không| Check["Đọc logs, trạng thái<br/>và lỗi docker compose up"]
    Attached -->|Có| DNS["Kiểm tra DNS tên service<br/>từ bên trong A"]
    DNS --> Resolve{"Phân giải được?"}
    Resolve -->|Không| Name["Kiểm tra tên, aliases<br/>và network scope"]
    Resolve -->|Có| TCP["Kiểm tra cổng nội bộ,<br/>process listen, healthcheck"]
    TCP --> App["Kiểm tra HTTP/SQL<br/>và xác thực nghiệp vụ"]
~~~

Trong lúc điều tra, tránh coi một lệnh `docker compose logs` trả exit code 0 là bằng chứng service không lỗi. `logs` chỉ đọc dấu vết; kết quả request hoặc phép thử nghiệp vụ phải được kiểm tra riêng.

## 12. Kết hợp network với phụ thuộc, biến, secret và volume

Phân chia network chỉ là một phần của cấu hình Compose đa service:

| Thành phần | Vai trò trong mô hình ba tầng | Điều cần kiểm tra |
|---|---|---|
| `services.*.networks` | Chọn service được phép có kết nối trực tiếp trên `front`/`back`. | Membership bằng `config` và `network inspect`. |
| `depends_on` + `healthcheck` | Giúp thứ tự khởi động phù hợp khi DB/API cần thời gian khởi tạo. | `ps`, `logs` và thử request sau khi healthy. |
| `environment.DB_HOST=db` | Đưa hostname logic cho ứng dụng API. | Giá trị trong container và DNS `db` từ API; không phải địa chỉ `localhost`. |
| `secrets` của `db` | Cấp đường dẫn file mật khẩu cho image MariaDB. | File host tồn tại/được bảo vệ; MariaDB khởi tạo thành công; không in mật khẩu. |
| `volumes.db_data` | Giữ dữ liệu DB khi container được tạo lại. | Kiểm thử ghi → `down`/`up` → đọc lại; tránh `down -v` nếu cần dữ liệu. |
| `ports` của gateway | Chỉ định đường từ host vào reverse proxy. | `docker compose port gateway 80` và HTTP request thật. |

Nếu ứng dụng thật cần query MariaDB, hãy đặt driver DB phù hợp trong image API và kiểm thử SQL bằng tài khoản có quyền tối thiểu. Lab Python HTTP server ở đây **chỉ chứng minh HTTP và kết nối TCP**, chưa thực hiện xác thực SQL. Với kiểm thử tích hợp đầy đủ, phải thêm phép đọc/ghi dữ liệu qua API để chứng minh cả luồng **gateway → API → DB**.

Trong CI, có thể chạy các bước theo thứ tự: `docker compose config -q` → `docker compose up -d --wait` (nếu phiên bản hỗ trợ) → thử DNS/TCP/HTTP/SQL theo yêu cầu → lưu `ps -a`/`logs` khi lỗi → `docker compose down`. Giữ tên project, nguồn biến môi trường và network theo từng job CI để các lần chạy song song không chồng tài nguyên.

## 13. Bài tập thực hành

### Bài A — Vẽ lại ranh giới mạng

Với lab đã dựng, lập bảng ba service và hai network, chỉ rõ mỗi cặp nào có network chung. Trả lời:

1. Vì sao `gateway` không cần nằm trên `back`?
2. Vì sao `api` phải nằm trên cả `front` và `back`?
3. Vì sao `db` không cần publish `3306` ra host để API dùng được?
4. Tại sao `internal: true` cho `back` không chứng minh API không thể đi ra internet qua network khác?

**Tiêu chí đạt:** Trả lời đúng dựa trên membership và luồng yêu cầu, không dựa vào việc “cùng project thì chắc chắn nhìn thấy nhau”.

### Bài B — Chứng minh DNS phụ thuộc network scope

Chạy:

~~~bash
docker compose exec -T gateway sh -c 'nslookup api'
docker compose exec -T gateway sh -c 'nslookup db'
docker compose exec -T api python -c "import socket; print(socket.gethostbyname('db'))"
~~~

**Tiêu chí đạt:** Gateway tìm được API nhưng không tìm được DB trên network front, còn API tìm được DB trên back. Ghi lại lý do kỹ thuật cho phép thử thất bại như mong đợi; không sửa cấu hình để “làm xanh” mọi lệnh.

### Bài C — Xác minh đúng HTTP host → proxy → API

Từ host:

~~~bash
docker compose port gateway 80
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
~~~

**Tiêu chí đạt:** `/healthz` từ Nginx trả `ok`; `/` mang nội dung file `index.html` của API; giải thích được cổng 8080 trên host khác cổng 80 của gateway và 8000 của API.

### Bài D — Chủ động tạo lỗi network

Trong bản lab thử nghiệm, tạm bỏ `back` khỏi `api.networks` nhưng vẫn giữ `depends_on: db`. Chạy:

~~~bash
docker compose config
docker compose up -d
docker compose ps -a
~~~

Sau đó thử `socket.gethostbyname('db')` từ API. Với network membership mới, API không còn mạng chung với DB nên DNS `db` từ API không còn như mong đợi. Điều này cho thấy `depends_on` **không tự tạo một kết nối mạng** giữa các service; nó chủ yếu điều phối thứ tự/điều kiện khởi động.

Khôi phục `back` cho API và chạy lại `docker compose up -d`. Nếu điều chỉnh làm container được tạo lại, kiểm tra mạng thực tế bằng `network inspect` chứ không chỉ xem file cấu hình.

### Bài E — Tách nhóm mới cho monitoring

Giả sử thêm service `metrics` chỉ cần truy cập API để lấy số liệu nhưng không cần database. Hãy đề xuất mạng `observability`: gắn `metrics` và `api` vào mạng này, không gắn `db` và `gateway` trừ khi có lý do. Nêu rõ endpoint metrics và healthcheck sẽ được kiểm tra như thế nào. Đừng dùng `ports` để mở mọi endpoint ra host nếu không có yêu cầu truy cập từ bên ngoài.

### Bài F — Dữ liệu bền vững không phụ thuộc IP

Trong một ứng dụng có kết nối DB thật, ghi dữ liệu mẫu vào `db_data` rồi dùng `docker compose down` và `up -d` để xác nhận dữ liệu còn. Đối chiếu với IP container DB trước và sau. **Tiêu chí đạt:** Giải thích vì sao ứng dụng dùng hostname `db` thay vì IP động, và vì sao named volume là cơ chế giữ dữ liệu chứ không phải network.

## Câu hỏi tự kiểm tra

1. Khi service không khai báo network, Compose thường dùng mạng nào? Khi tự khai báo `networks: [front]`, service có tự được gắn thêm default network không?
2. Trong mô hình ba tầng, service nào là điểm nối giữa `front` và `back`, và tại sao điều đó cần thiết?
3. Vì sao `gateway` gọi được `api:8000` mà không cần `ports: ["8000:8000"]` trong service API?
4. `expose` có tạo cổng publish trên host hoặc đóng vai trò firewall ACL giữa các container cùng network không?
5. `internal: true` có ý nghĩa gì với network `back`? Vì sao nó không tự bảo vệ toàn bộ hệ thống?
6. Phạm vi hoạt động của `aliases` là gì? Điều gì xảy ra nếu nhiều service chia sẻ cùng alias?
7. Muốn chứng minh `api` thực sự truy cập được MariaDB, vì sao kiểm tra DNS thôi chưa đủ? Phép thử TCP còn thiếu kiểm chứng nghiệp vụ gì?
8. Tại sao không nên ghi IP container vào `DB_HOST`? Khi container được tạo lại, ứng dụng/proxy cần làm gì?
9. Khi nào nên dùng `external: true` cho network và rủi ro chia sẻ network giữa project là gì?
10. Nếu `docker compose config -q` PASS nhưng `gateway` trả `502`, bạn sẽ dùng những lệnh nào để khoanh vùng lỗi?

**Ghi nhớ:** Khai báo nhiều network trong Compose là cách biểu diễn **những nhóm service cần giao tiếp với nhau**. Đặt `gateway` ở mạng trước, `db` ở mạng sau, `api` nối cả hai; truy cập bằng tên service và cổng nội bộ, chỉ publish những cổng cần thiết ra host. Dùng `docker compose config` để đọc ý định, `docker network inspect` để xác minh membership, rồi kiểm tra DNS/TCP/HTTP/SQL thực tế để chắc rằng stack nhiều container hoạt động đúng.

