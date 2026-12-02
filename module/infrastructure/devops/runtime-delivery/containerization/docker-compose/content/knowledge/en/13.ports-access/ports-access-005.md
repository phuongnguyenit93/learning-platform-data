# Hiểu vì sao expose không thay thế tường lửa hoặc phân tách mạng trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Cổng và truy cập  
> **Bài học:** Hiểu vì sao expose không thay thế tường lửa hoặc phân tách mạng

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ứng dụng đang lắng nghe cổng**, `expose` trong Compose, `EXPOSE` trong Dockerfile và `ports` để publish cổng lên host.
2. Giải thích vì sao **bỏ `expose` không chặn kết nối** giữa các container đã cùng tham gia một Docker network.
3. Phân tích đường truy cập từ **container cùng mạng**, **container khác mạng**, **host** và **máy ở ngoài host**.
4. Sử dụng `networks`, `internal: true`, phân tách service và quyền truy cập ứng dụng theo nguyên tắc ít đặc quyền nhất.
5. Dựng stack thử nghiệm có web, Adminer, PostgreSQL và container kiểm tra trên hai mạng, quan sát sự khác biệt bằng phép thử DNS/TCP/HTTP.
6. Nhận diện giới hạn của `127.0.0.1`, `0.0.0.0`, firewall/NAT do Docker quản lý và các cấu hình runtime đặc biệt.
7. Chẩn đoán sự cố kết nối mà không nhầm lỗi application bind, publish port, DNS, healthcheck, secrets hay chính sách mạng.

## 1. Bài toán: “Tôi chỉ expose cổng, sao container khác vẫn truy cập được?”

Khi dùng Docker Compose để vận hành nhiều container, ta thường thấy:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    expose:
      - "5432"
~~~

Một người có thể hiểu nhầm rằng:

- `expose: ["5432"]` chỉ **cho phép** các container khác truy cập cổng 5432.
- Xóa dòng `expose` thì database được **đóng cổng**.
- Chỉ các cổng được liệt kê trong `expose` mới có thể đi qua Docker network.

**Cả ba suy luận đều không đúng.** `expose` chủ yếu khai báo/ghi nhận các cổng mà service dự kiến cung cấp cho liên lạc nội bộ; nó **không tạo firewall rule để chỉ cho phép những cổng đó**, cũng không ngăn các container cùng mạng kết nối tới cổng khác đang được ứng dụng lắng nghe.

Vì thế, câu hỏi đúng không phải “Đã khai báo `expose` chưa?”, mà là:

1. Ứng dụng có **lắng nghe** trên địa chỉ/cổng phù hợp không?
2. Hai container có **cùng network** hay có đường mạng khác cho phép kết nối không?
3. Có ràng buộc truy cập ở tầng network/host/firewall hoặc chính ứng dụng không?
4. Service có publish cổng ra **host** thông qua `ports` không?

### Tình huống điển hình

Một stack gồm:

- `web`: HTTP server phục vụ ứng dụng.
- `adminer`: giao diện quản trị database.
- `db`: PostgreSQL chứa dữ liệu bền vững.
- `test`: container chạy kiểm thử tích hợp.

Nếu tất cả được nối vào một mạng, việc DB không có `ports` và không có `expose` **không đồng nghĩa** chỉ ứng dụng web mới gọi được DB. Container `test` trên cùng mạng vẫn có thể thử kết nối đến `db:5432`.

Đó là lý do cần **phân tách mạng và xác thực**, thay vì dùng `expose` như một ranh giới bảo mật.

## 2. Bốn khái niệm rất dễ bị trộn lẫn

| Thành phần | Ví dụ | Tác dụng thực |
| --- | --- | --- |
| **Tiến trình lắng nghe** | Web server bind `0.0.0.0:8000` | Quyết định socket nào thực sự nhận kết nối |
| **Compose `expose`** | `expose: ["8000"]` | Khai báo cổng dự kiến dùng nội bộ; không publish lên host, không lọc cổng |
| **Dockerfile `EXPOSE`** | `EXPOSE 8000` | Metadata của image về cổng dự kiến; không tự mở/chặn firewall |
| **Compose `ports`** | `"127.0.0.1:8088:8080"` | Yêu cầu Docker publish cổng container 8080 qua cổng host 8088 trên địa chỉ host chỉ định |

### `expose` không phải `ports`

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    expose:
      - "80"
~~~

Trên user-defined network, những container khác cùng mạng có thể gọi `http://web:80` nếu Nginx đang lắng nghe. Đoạn này **không** tạo mapping `HOST_PORT:80` để trình duyệt trên máy ngoài Docker gọi vào bằng một cổng đã publish.

Ngược lại:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

Tại đây Docker publish cổng **8088 của host** tới **80 của container** trên loopback host. Trên cùng network, container khác vẫn gọi `http://web:80`, **không phải** `http://web:8088` trừ khi ứng dụng cũng lắng nghe cổng 8088 trong container.

### `EXPOSE` trong Dockerfile không phải “mở cổng”

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY . .
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
~~~

`EXPOSE 8000` ghi metadata để công cụ/người đọc biết ứng dụng dự kiến dùng cổng 8000. Nó **không làm ứng dụng tự lắng nghe**, không publish ra host và không cấp quyền đặc biệt.

Với Docker CLI, một số thao tác như `docker run -P` có thể dùng thông tin cổng được expose để publish tự động. Điều này **khác** với việc `EXPOSE` hay `expose` tự tạo cổng host trong một stack Compose thông thường.

### Một sơ đồ đường kết nối

~~~mermaid
flowchart LR
    H["Trình duyệt trên host"] -->|"localhost:8088"| P["Host port 8088"]
    P -->|"ports mapping"| W["Container web :80"]
    X["Container cùng network"] -->|"web:80"| W
    Y["Container khác network"] -.->|"Không có đường kết nối trực tiếp trong sơ đồ"| W
    E["expose: 80"] -.->|"Metadata, không phải firewall"| W
~~~

Đường từ host thông qua `ports` và đường container-to-container trên user-defined network là **hai kiểu truy cập khác nhau**.

## 3. `expose` làm gì và không làm gì?

### 3.1. Cú pháp `expose`

Trong Compose:

~~~yaml
services:
  api:
    image: example/api:tested
    expose:
      - "8080"
      - "9090"
~~~

Đây là **ví dụ cú pháp**, image `example/api:tested` chỉ là tên minh họa. Nếu ứng dụng không thực sự lắng nghe cổng 8080 hoặc 9090 thì việc khai báo `expose` không làm những cổng đó hoạt động.

Một số triển khai Compose cho phép các chuỗi có thông tin protocol như `"8080/tcp"`. Muốn xác minh cú pháp và mô hình chuẩn hóa trên phiên bản Compose bạn đang dùng, hãy chạy:

~~~bash
docker compose config --quiet
docker compose config
~~~

### 3.2. Thứ mà `expose` không làm

- Không tạo một socket lắng nghe thay cho ứng dụng.
- Không tự publish cổng ra host.
- Không chặn cổng **không được** liệt kê.
- Không giới hạn những container nào trên cùng network được phép kết nối.
- Không tự xác thực người gọi.
- Không phân đoạn network giữa API, database và worker.
- Không thay thế firewall, network policy, mật khẩu hoặc TLS.

### 3.3. Vì sao xóa `expose` vẫn truy cập được?

Hãy tưởng tượng `web` thực sự lắng nghe tại `0.0.0.0:8000` và `test` cùng nằm trong network `frontend`.

- Có `expose: ["8000"]`: `test` có thể gọi `http://web:8000`.
- Không có `expose`: `test` **vẫn** có thể gọi `http://web:8000` nếu mọi điều kiện mạng và ứng dụng khác không đổi.

Lý do: **Docker network cho phép container tham gia kết nối**, còn `expose` không phải danh sách kiểm soát truy cập.

Một image có thể đã khai báo `EXPOSE` ngay trong Dockerfile. Vì vậy khi kiểm thử việc bỏ `expose`, đừng chỉ nhìn cột `PORTS` của `docker ps` để suy ra khả năng kết nối: phải **thực hiện kết nối thực sự** từ một container cùng mạng.

## 4. `ports` tạo đường truy cập từ host và cần đánh giá rủi ro riêng

### 4.1. Short syntax

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

Giải thích:

- `127.0.0.1`: địa chỉ trên host được yêu cầu bind cổng publish.
- `8088`: cổng host.
- `80`: cổng container.
- Protocol mặc định của mapping dạng này thường là TCP.

Trình duyệt chạy trên host có thể gọi `http://127.0.0.1:8088`. Với container khác cùng network, thông thường dùng `http://web:80`.

### 4.2. Long syntax

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - target: 80
        published: "8088"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Long syntax diễn đạt cùng ý nghĩa trong ví dụ trên và dễ mở rộng khi cần thêm thuộc tính.

### 4.3. Bỏ địa chỉ host có thể mở phạm vi publish rộng hơn

~~~yaml
ports:
  - "8088:80"
~~~

Khi không giới hạn `host_ip`, Docker thường publish trên các địa chỉ host theo cấu hình daemon/network hiện hành, có thể gồm mọi interface IPv4/IPv6 có liên quan. Điều này **rộng hơn** so với chủ đích chỉ bind loopback.

Đối với công cụ quản trị như Adminer, dashboard thử nghiệm hoặc console nội bộ, ưu tiên:

~~~yaml
ports:
  - "127.0.0.1:8088:8080"
~~~

nếu chỉ cần truy cập từ chính máy host. Tuy nhiên, **loopback binding không phải cơ chế xác thực**: tiến trình khác trên host vẫn có thể truy cập; port forwarding, proxy hoặc cấu hình mạng đặc biệt còn có thể mở đường khác.

Đặc biệt, phiên bản Docker Engine cũ có những khác biệt về khả năng truy cập tới port publish trên loopback từ host cùng phân đoạn mạng lớp 2. Với yêu cầu bảo mật thật, hãy kiểm tra phiên bản Engine, đường kết nối thực tế và chính sách firewall thay vì chỉ nhìn một dòng YAML.

### 4.4. Không publish không đồng nghĩa không ai truy cập được

Khi service không khai báo `ports`:

- Các **container cùng network** vẫn có thể kết nối đến cổng ứng dụng đang lắng nghe.
- Trên một số Docker Engine Linux, **host** có thể có đường kết nối trực tiếp tới địa chỉ IP container/bridge; Docker Desktop và cấu hình mạng khác có thể có hành vi khác.
- Service không tự có một **host published port** chỉ vì `expose` được khai báo.

Không dùng “không có `ports`” làm luận cứ duy nhất rằng dữ liệu đã được bảo vệ trước mọi tác nhân trên host.

## 5. Vai trò của interface ứng dụng: `127.0.0.1` trong container khác `0.0.0.0`

Một bước kiểm tra quan trọng là ứng dụng **bind ở đâu trong container**.

Ví dụ Python HTTP server:

~~~bash
python -m http.server 8000 --bind 0.0.0.0
~~~

Trong một container thông thường, server lắng nghe trên mọi interface IPv4 của **container**, bao gồm interface nối Docker network. Do đó container khác cùng network có thể truy cập qua tên service và cổng 8000, nếu không có chặn khác.

Nếu đổi thành:

~~~bash
python -m http.server 8000 --bind 127.0.0.1
~~~

server chỉ lắng nghe loopback **bên trong container**. Container khác thường không kết nối được đến server qua IP trên Docker network, dù bạn khai báo:

~~~yaml
expose:
  - "8000"
~~~

và ngay cả khi bạn cố publish cổng, đường forward tới IP network của container cũng có thể không đến được socket chỉ bind loopback.

### Ba “localhost” cần tách bạch

| Nơi gõ địa chỉ | `127.0.0.1` trỏ đến |
| --- | --- |
| Terminal trên máy host | Loopback của host |
| Shell bên trong container `web` | Loopback của chính container `web` |
| Shell bên trong container `tester` | Loopback của container `tester`, **không phải web** |

Muốn `tester` gọi `web` qua Docker network, dùng hostname theo service, chẳng hạn `web:8000`. Nếu cả hai chỉ giao tiếp nội bộ, không cần publish cổng host để khắc phục sự nhầm lẫn này.

## 6. Docker networks mới là một phần ranh giới truy cập

Một Compose project mặc định thường có network riêng. Nếu hai service cùng gắn vào network đó, chúng có thể liên lạc với nhau bằng địa chỉ/cổng phù hợp **bất kể `expose`**.

Để tránh mọi service cùng nhìn thấy database, hãy khai báo những network riêng và gắn **đúng service cần dùng**.

### 6.1. Mô hình frontend và backend

~~~mermaid
flowchart TB
    U["Host / Browser"] -->|"127.0.0.1:8088"| A["Adminer :8080"]
    F["frontend network"] --- A
    B["backend network (internal)"] --- A
    B --- D["PostgreSQL :5432"]
    F --- W["Web :8000"]
    F --- T1["frontend-probe"]
    B --- T2["backend-probe"]
    T1 -.->|"Không có network chung với db"| D
    T2 -.->|"Không có network chung với web"| W
~~~

Trong mô hình:

- `web` chỉ tham gia `frontend`.
- `db` chỉ tham gia `backend`.
- `adminer` tham gia **cả hai** để vừa có giao diện truy cập từ môi trường thử nghiệm, vừa kết nối DB.
- `frontend-probe` chỉ tham gia `frontend`.
- `backend-probe` chỉ tham gia `backend`.

Việc không chung network là một **cơ chế giảm phạm vi kết nối**. Nó không phải một firewall rule chi tiết cho từng port, và không ngăn ứng dụng bị chiếm quyền trên service có kết nối cả hai mạng thực hiện kết nối trái phép theo quyền nó đã có.

### 6.2. `internal: true` có vai trò gì?

~~~yaml
networks:
  frontend: {}
  backend:
    internal: true
~~~

Trên mạng Docker hỗ trợ tùy chọn này, `internal: true` yêu cầu tạo **mạng cô lập với mạng bên ngoài** theo cơ chế của Docker network driver. Nó hữu ích khi database không cần kết nối trực tiếp ra ngoài.

Nhưng **internal không có nghĩa các container cùng backend bị chặn liên lạc**. `adminer` và `backend-probe` vẫn có thể gọi `db:5432` qua mạng `backend`.

Không gọi `internal: true` là firewall toàn diện: phạm vi thực tế phụ thuộc Engine, network driver, container nối nhiều mạng, các đường đi trên host và chính sách bảo mật tổng thể.

### 6.3. Một service thuộc hai network mở đường ở tầng ứng dụng

`adminer` gắn cả `frontend` và `backend`, nên các client trên frontend có thể gọi giao diện Adminer, còn Adminer có đường kết nối đến PostgreSQL ở backend. **Adminer trở thành điểm cần kiểm soát truy cập quan trọng.**

Điều này không có nghĩa Docker tự biến Adminer thành router chuyển mọi packet giữa hai mạng. Nhưng nếu ứng dụng có chức năng proxy/quản trị, hoặc bị xâm nhập, nó có thể dùng những đường mạng mà chính nó được phép truy cập.

Một kiến trúc bảo mật tốt cần thêm authentication/authorization, hạn chế người dùng có thể truy cập Adminer và cân nhắc **không chạy Adminer** trong production nếu không có nhu cầu quản trị rõ ràng.

## 7. Thực hành có thể tái tạo: so sánh `expose` và phân tách mạng

Bài lab dùng image công khai và không cần Dockerfile tùy chỉnh:

- `web`: Python HTTP server lắng nghe cổng 8000 trên frontend.
- `adminer`: UI database tham gia frontend và backend, có cổng host chỉ bind loopback.
- `db`: PostgreSQL trên backend, dữ liệu lưu trong named volume, mật khẩu lấy từ secret.
- `frontend-probe` và `backend-probe`: container Python nhỏ dùng để kiểm tra DNS/HTTP/TCP từ **hai vị trí network khác nhau**.

Mục tiêu là đo **có thể kết nối hay không**, không phải chỉ suy từ cột `PORTS`.

### 7.1. Chuẩn bị thư mục

~~~text
expose-security-lab/
├── compose.yaml
├── .env
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Tạo thư mục `expose-security-lab`, đặt terminal trong đó và tạo mật khẩu demo:

**Bash/Zsh:**

~~~bash
mkdir -p expose-security-lab/secrets
cd expose-security-lab
printf '%s' 'local-test-only-change-me' > secrets/db_password.txt
~~~

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force expose-security-lab\secrets | Out-Null
Set-Location expose-security-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-test-only-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Ví dụ chỉ dùng mật khẩu thử nghiệm. Không commit vào Git. Nội dung `.gitignore`:

~~~gitignore
.env
secrets/
~~~

Nội dung `.env`:

~~~dotenv
ADMINER_PORT=8088
~~~

Trong CI, biến `ADMINER_PORT` có thể được nội suy từ shell hoặc tệp env theo quy tắc Compose. Nếu nhiều job dùng chung host, cần dùng port khác nhau hoặc bỏ publish cổng host và chạy bài kiểm tra hoàn toàn trên network nội bộ.

### 7.2. Nội dung `compose.yaml`

~~~yaml
name: expose_security_lab

services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    expose:
      - "8000"
    networks:
      - frontend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5

  adminer:
    image: adminer:latest
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8088}:8080"
    networks:
      - frontend
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    expose:
      - "5432"
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  frontend-probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - frontend

  backend-probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 7.3. Đọc ý nghĩa bảo mật của từng khai báo

| Cấu hình | Hành vi mong đợi | Giới hạn |
| --- | --- | --- |
| `web.expose: ["8000"]` | Ghi nhận cổng web dự kiến dùng | Không cấp/chặn quyền kết nối |
| `web.networks: [frontend]` | Web chỉ thuộc network frontend | Mọi container khác cùng frontend có thể thử kết nối các cổng của web |
| `db.expose: ["5432"]` | Ghi nhận cổng PostgreSQL | Không ngăn backend-probe kết nối, không publish DB lên host |
| `db.networks: [backend]` | DB không tham gia frontend | Không thay thế authentication PostgreSQL |
| `backend.internal: true` | Yêu cầu cô lập network backend với mạng ngoài theo driver | Không chặn traffic giữa container cùng backend |
| `adminer.networks: [frontend, backend]` | Adminer có kết nối tới cả UI network lẫn DB network | Đây là service hai mạng có quyền truy cập rộng hơn |
| `adminer.ports: ["127.0.0.1:8088:8080"]` | Publish Adminer qua loopback host | Tiến trình trên host vẫn truy cập; cần bảo vệ giao diện |
| `db.secrets` và `POSTGRES_PASSWORD_FILE` | DB lấy mật khẩu từ file secret lúc chạy | Secret file không thay thế network access control |
| `dbdata` | Giữ dữ liệu khi container DB được tạo lại | Named volume không phải backup |

Tại đây **chỉ Adminer có `ports`**. `web` có `expose`, còn `db` cũng có `expose`, nhưng cả hai không có host published port. Quan trọng hơn, kết quả các phép thử sau sẽ phụ thuộc **network membership**.

### 7.4. Khởi động và quan sát

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=30 web
docker compose logs --tail=30 db
~~~

Nếu cổng 8088 trên host đã bị chiếm, đặt `ADMINER_PORT=8089` trong `.env` và chạy lại. Cổng container của Adminer vẫn là 8080.

Khi web và database chạy sẵn sàng, hãy kiểm tra từng đường kết nối. Các lệnh sử dụng Python có sẵn trong image của probe để tránh phụ thuộc công cụ `curl` hoặc `nc` không chắc được cài.

### 7.5. Trường hợp 1 — Cùng frontend, gọi web bằng HTTP

~~~bash
docker compose exec frontend-probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:8000/',timeout=3).status)"
~~~

Kết quả mong đợi là **200**. `frontend-probe` phân giải tên `web` qua Docker DNS trên `frontend` và kết nối cổng 8000 của container.

Hãy nhìn lại: `web` không có `ports`, nhưng `frontend-probe` vẫn gọi được web. `ports` chỉ quyết định host publish, không phải điều kiện bắt buộc để hai container cùng mạng giao tiếp.

### 7.6. Trường hợp 2 — Cùng backend, gọi DB qua TCP

~~~bash
docker compose exec backend-probe python -c "import socket; s=socket.create_connection(('db',5432),3); print('DB TCP OK'); s.close()"
~~~

Nếu database đang healthy, kết quả mong đợi là `DB TCP OK`. Đây là phép thử **mở được TCP socket**, không xác thực tài khoản database và không chứng minh có thể đọc/ghi dữ liệu.

`backend-probe` kết nối thành công vì nó **cùng mạng backend** với `db` và PostgreSQL đang lắng nghe; `expose` chỉ là metadata.

### 7.7. Trường hợp 3 — Frontend không có tên DB trên network chung

~~~bash
docker compose exec frontend-probe python -c "import socket; print(socket.gethostbyname('db'))"
~~~

Trong cấu hình lab này, phép thử dự kiến **thất bại** vì `frontend-probe` chỉ tham gia `frontend` còn `db` chỉ tham gia `backend`. Docker DNS của user-defined network không tự cung cấp hostname service thuộc network khác cho container không chia sẻ network đó.

Nếu DNS không phân giải được, **chưa cần thay `expose`**: phải kiểm tra network membership, alias hoặc endpoint. Lưu ý một hệ thống thực tế có thể có DNS riêng, route bổ sung hoặc các cấu hình mạng khác; đó là lý do kết luận bảo mật luôn cần được kiểm tra theo môi trường cụ thể.

### 7.8. Trường hợp 4 — Backend không phân giải tên web

~~~bash
docker compose exec backend-probe python -c "import socket; print(socket.gethostbyname('web'))"
~~~

Kết quả dự kiến thất bại theo lý do tương tự: `web` chỉ ở frontend, trong khi `backend-probe` chỉ ở backend.

**Đây là sự khác biệt mà `expose` không tạo ra.** Tách network giúp tránh kết nối trực tiếp từ container không có cùng network; xóa `expose` khỏi một service đã cùng network không tạo được ranh giới ấy.

### 7.9. Trường hợp 5 — Adminer nằm trên cả hai network

Từ frontend:

~~~bash
docker compose exec frontend-probe python -c "import urllib.request; print(urllib.request.urlopen('http://adminer:8080/',timeout=3).status)"
~~~

Nếu Adminer đã sẵn sàng, yêu cầu HTTP sẽ nhận status từ service. Cũng có thể mở từ trình duyệt **trên host**:

~~~text
http://127.0.0.1:8088
~~~

Để đăng nhập vào PostgreSQL khi dùng UI Adminer, điền:

| Trường | Giá trị |
| --- | --- |
| System | PostgreSQL |
| Server | `db` |
| Username | `app` |
| Password | Nội dung file `secrets/db_password.txt` |
| Database | `appdb` |

Adminer kết nối `db:5432` qua backend. Nếu một ứng dụng có quyền kết nối hai network, cần đánh giá phạm vi dịch vụ mà nó có thể truy cập. **Không nên chạy Adminer trên môi trường production chỉ vì bài lab minh họa cách kết nối DB.**

### 7.10. Xem network endpoints thay vì suy từ `expose`

~~~bash
docker network ls --filter "label=com.docker.compose.project=expose_security_lab"
docker network inspect expose_security_lab_frontend
docker network inspect expose_security_lab_backend
~~~

Hai tên network trên là tên Compose **thường** tạo khi project là `expose_security_lab`; nếu được override bằng `-p`, tên thực tế có thể khác. Hãy lấy tên đúng từ `docker network ls` thay vì đoán.

Inspect cho thấy container nào gắn từng mạng. Mỗi network có tập endpoint riêng, độc lập với việc service khai báo `expose` hay không.

### 7.11. Thử bỏ `expose` mà không đổi network

Đây là phép thử trực tiếp nhất để bác bỏ hiểu nhầm “`expose` là allowlist”.

1. Ghi lại kết quả `frontend-probe` gọi `http://web:8000/`.
2. Xóa riêng hai dòng `expose` dưới service `web` khỏi `compose.yaml`:

~~~yaml
    expose:
      - "8000"
~~~

3. Chạy:

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate web
docker compose exec frontend-probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:8000/',timeout=3).status)"
~~~

Kết quả vẫn dự kiến **200**. Chúng ta chỉ thay metadata `expose`, trong khi web vẫn lắng nghe `0.0.0.0:8000` và hai container vẫn ở `frontend`.

Nếu bạn thử quá sớm, container mới có thể chưa sẵn sàng; kiểm tra `docker compose ps` và healthcheck trước khi kết luận. Khi hoàn thành, có thể thêm lại `expose` nếu muốn dùng nó để tài liệu hóa cổng.

### 7.12. Thử thay đổi bind address

Trong service `web`, thay địa chỉ bind của Python server từ `0.0.0.0` thành `127.0.0.1`, giữ nguyên `expose`, rồi tạo lại `web`:

~~~bash
docker compose up -d --force-recreate web
~~~

Kiểm tra từ trong container web:

~~~bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/',timeout=3).status)"
~~~

Lệnh từ **chính web** dự kiến thành công.

Kiểm tra từ `frontend-probe`:

~~~bash
docker compose exec frontend-probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:8000/',timeout=3).status)"
~~~

Lệnh này dự kiến thất bại vì server không lắng nghe trên interface network. `expose` vẫn tồn tại, nhưng nó không tạo ra socket lắng nghe hay nới binding của ứng dụng.

Khôi phục `--bind 0.0.0.0` sau phép thử nếu muốn giữ stack hoạt động theo cấu hình ban đầu.

### 7.13. Dọn lab an toàn

~~~bash
docker compose down
~~~

Lệnh này xóa container và network do Compose tạo, nhưng **giữ named volume** `dbdata` theo mặc định. Không dùng `down -v` nếu còn cần dữ liệu PostgreSQL. Khi cần reset dữ liệu test, chỉ xóa volume sau khi đã xác nhận đây là môi trường dùng một lần.

## 8. Tại sao Docker network không giống tường lửa cấp ứng dụng?

Docker có cơ chế network isolation và quy tắc firewall/NAT ở tầng Engine, nhưng Compose `networks` thường được dùng để **gom và phân tách vùng kết nối**, không phải để viết một bộ chính sách chi tiết “container A được gọi container B chỉ ở cổng 5432”.

### 8.1. Cùng network thường có phạm vi truy cập rộng

Nếu một service lắng nghe nhiều cổng trong container, các peer cùng user-defined bridge network thường có thể thử kết nối tới những cổng đó. Khai báo:

~~~yaml
expose:
  - "8080"
~~~

không chặn peer cùng network truy cập thêm cổng `9000` nếu một tiến trình trong container cũng đang lắng nghe `0.0.0.0:9000`.

Nếu cần chỉ cho phép một tập nguồn/đích/cổng cụ thể, phải có cơ chế chính sách phù hợp với hạ tầng: firewall, network policy do nền tảng hỗ trợ, sidecar/proxy có kiểm soát, hoặc chính ứng dụng từ chối kết nối không hợp lệ.

### 8.2. Host firewall và publish ports cần được đánh giá cùng Docker

Docker Engine quản lý các quy tắc mạng, NAT và firewall của container tùy backend và môi trường triển khai. Vì vậy:

- Đừng giả định chỉ cấu hình công cụ firewall trên host là đã kiểm soát đầy đủ mọi **published port** của Docker.
- Trên Linux Engine, đường đi qua Docker-managed chains/rules có thể khác với đường đi qua một tiến trình bind trực tiếp trên host.
- Với Engine dùng iptables/nftables và các chính sách ingress, vị trí áp dụng rule phải phù hợp với luồng packet thật. Trong một số triển khai, chain `DOCKER-USER` là điểm kiểm soát riêng được Docker cung cấp cho chính sách lọc chuyển tiếp; chi tiết phụ thuộc backend/version.
- Docker Desktop dùng VM và tích hợp mạng riêng; cách truy cập port có thể khác Engine Linux native.

Bài học không hướng dẫn viết rule firewall trên host, vì thao tác đó phải tuân theo chính sách hạ tầng và có thể làm gián đoạn service khác. Nhưng **việc thiếu `expose` không thể thay cho bài toán firewall**.

### 8.3. Các lớp bảo vệ có chức năng khác nhau

| Lớp | Kiểm soát gì? | Ví dụ |
| --- | --- | --- |
| Listener/interface | Ứng dụng nhận kết nối ở địa chỉ/cổng nào | Bind `0.0.0.0:8000` hay `127.0.0.1:8000` |
| Network attachment | Container nào cùng phạm vi network | `frontend`, `backend` |
| Docker port publishing | Host có cổng được forward vào container hay không | `ports: ["127.0.0.1:8088:8080"]` |
| Host/network firewall | Luồng kết nối nào được đi qua theo chính sách hạ tầng | Ingress rules, host filtering phù hợp với Docker |
| Authentication/authorization | Ai được sử dụng chức năng/dữ liệu của ứng dụng | Database user, API token, RBAC |
| TLS và quản lý secret | Bảo vệ dữ liệu trao đổi và thông tin xác thực | TLS, Compose secrets, secret manager |
| Healthcheck/monitoring | Service có phản hồi như mong đợi không | `pg_isready`, HTTP health endpoint |

Không có một dòng `expose` nào thay thế tất cả các lớp trên.

## 9. Các ngoại lệ và điểm cần xác minh trên môi trường thực tế

### 9.1. `network_mode: host` thay đổi mô hình truy cập

Trên nền tảng/Engine hỗ trợ host networking:

~~~yaml
services:
  collector:
    image: example/collector:tested
    network_mode: host
~~~

Service chia sẻ network namespace của host theo cách runtime hỗ trợ. Khi ấy khái niệm publish cổng bằng `ports` không áp dụng như bridge networking thông thường; khai báo `ports` cùng host networking có thể bị từ chối hoặc không có ý nghĩa.

**Đây là trích đoạn minh họa, không phải cấu hình nên áp dụng cho ứng dụng thông thường.** `network_mode: host` mở rộng phạm vi truy cập mạng và cần đánh giá riêng. `expose` không biến host networking thành mạng cô lập.

### 9.2. External network có thể làm phạm vi chia sẻ lớn hơn

Một service gắn vào network khai báo:

~~~yaml
networks:
  shared:
    external: true
    name: team_shared_bridge
~~~

có thể nhìn thấy và liên lạc với các service/project khác trên network thật `team_shared_bridge`, tùy chính sách mạng. `external` chỉ có nghĩa network đã tồn tại và không do project hiện tại quản lý; **nó không có nghĩa đã được bảo mật hoặc public**.

Nếu DB gắn external network dùng chung, mọi container khác cũng có quyền tham gia mạng đó có thể thử kết nối DB, dù DB không publish port và dù `expose` bị xóa.

### 9.3. DNS thành công chưa chứng minh kết nối được

Tên service hoặc network alias có thể phân giải được nhưng:

- Ứng dụng chưa lắng nghe.
- Ứng dụng bind nhầm `127.0.0.1` trong container.
- Cổng bị nhập sai.
- Container vừa được tạo lại và client đang giữ IP cũ.
- Có thêm chính sách filtering ở host/network hoặc trong ứng dụng.

Vì vậy cần kiểm tra **DNS → TCP → protocol → authentication/authorization**, không dừng ở `nslookup`.

### 9.4. Healthcheck không làm nhiệm vụ firewall

`healthcheck` báo tín hiệu về tình trạng service. Nó **không mở hay đóng cổng** theo mặc định. Tương tự, `depends_on: condition: service_healthy` hỗ trợ thứ tự khởi tạo trong một Compose project; không tạo quy tắc truy cập, và không bảo đảm một service luôn sẵn sàng sau khi đã start.

### 9.5. Chạy Docker trong CI

Một pipeline có thể chạy nhiều Compose projects song song trên cùng Engine. Khi đó:

- Project name riêng giúp tách network/volume **mặc định**.
- `ports` có thể vẫn xung đột nếu hai job publish cùng host port.
- External network dùng chung có thể làm các job nhìn thấy nhau ngoài ý muốn.
- Aliases/service names trùng nhau có thể gây phân giải tới endpoint không mong đợi.

Đối với kiểm thử tích hợp, ưu tiên **network riêng theo job**, không publish những cổng không cần thiết, và dùng container kiểm thử cùng network thay vì mở mọi service ra host.

## 10. Phân tích ba cấu hình dễ gây hiểu nhầm

### 10.1. Không có `expose`, vẫn gọi được cùng mạng

~~~yaml
services:
  a:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    networks: [shared]

  b:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks: [shared]

networks:
  shared: {}
~~~

`b` vẫn có thể gọi `http://a:8000`. Không có `expose` cũng không có `ports`; ứng dụng lắng nghe và cả hai service cùng network là đủ trong môi trường bridge thông thường.

### 10.2. Có `expose` nhưng không cùng network

~~~yaml
services:
  a:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    expose: ["8000"]
    networks: [net_a]

  b:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks: [net_b]

networks:
  net_a: {}
  net_b: {}
~~~

`b` không tự phân giải hoặc gọi trực tiếp `a` bằng service DNS qua một network mà hai service không chia sẻ. Thêm `expose` không tự kết nối hai mạng.

### 10.3. Publish `ports` nhưng ứng dụng chỉ bind loopback trong container

~~~yaml
services:
  a:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "127.0.0.1"]
    ports:
      - "127.0.0.1:8088:8000"
~~~

Khi ứng dụng chỉ lắng nghe loopback trong container, đường publish forward tới địa chỉ mạng của container thường không đến được socket này. Lệnh `docker compose ps` có thể hiển thị port mapping nhưng ứng dụng vẫn không phản hồi từ host.

Ba cấu hình minh họa ba nguyên nhân riêng: **khai báo cổng**, **topology network** và **listener thực tế**.

## 11. Chẩn đoán lỗi kết nối theo từng lớp

| Triệu chứng | Điều nên kiểm tra | Không nên kết luận vội |
| --- | --- | --- |
| `Connection refused` tới `web:8000` | Web có lắng nghe 8000 trên interface network không? Container có ready không? | Thiếu `expose` |
| `Name or service not known` cho `db` | Hai container có chung network? Tên service/alias đúng? | Phải publish DB ra host |
| Từ host không mở được `localhost:8088` | `ports` đã publish? Host port bận? Docker context khác? Adminer chạy chưa? | `expose` sẽ tự mở cổng host |
| Cùng network gọi được cổng không khai báo trong `expose` | Ứng dụng đang lắng nghe cổng đó; network cho phép kết nối | Docker đã bỏ qua “firewall” |
| `docker compose ps` hiện `5432/tcp` | Đây có thể chỉ là cổng exposed; chưa chắc publish lên host | Mọi máy ngoài có thể vào DB |
| `frontend-probe` gọi `db` thất bại | Network membership, DNS scope, chính sách route | Vì DB chưa có `expose` |
| DNS thành công nhưng request HTTP timeout | Listener, firewall/network, service chưa sẵn sàng | DNS tự chứng minh truy cập ứng dụng |
| Bật `ports` thì host gọi được nhưng container khác vẫn lỗi | Container khác dùng sai hostname/cổng hoặc không cùng network | Host port sẽ sửa mọi loại kết nối |
| DB không có `ports` nhưng container lạ vẫn kết nối | Container đó cùng network hoặc có route khác | Không publish là đủ cách ly |
| Dùng `internal: true` nhưng peer backend vẫn gọi được DB | Internal network vẫn cho phép traffic giữa thành viên | `internal` chặn mọi kết nối |
| Host firewall rule không chặn như kỳ vọng | Đường packet/NAT/filter do Docker quản lý | `expose` là chỗ viết firewall rule |
| Hai job CI dùng cùng cổng host | Port binding conflict trên Engine | Khác project name tự giải quyết host port |

### Bộ lệnh kiểm tra thực tế

~~~bash
docker context show
docker compose config --quiet
docker compose ps
docker compose logs --tail=100 web
docker compose logs --tail=100 db
docker network ls
~~~

Khi cần inspect container:

~~~bash
docker compose ps -q web
docker compose ps -q db
~~~

Sao chép ID đúng từ lệnh trên, rồi:

~~~bash
docker container inspect CONTAINER_ID
~~~

Quan sát:

- `Config.ExposedPorts`: metadata cổng exposed; **không đồng nghĩa host publish**.
- `HostConfig.PortBindings`: các yêu cầu publish/binding host port.
- `NetworkSettings.Networks`: các network mà container tham gia.
- `State.Health` (nếu có): kết quả healthcheck gần đây.

Không dùng nội dung `inspect` để đưa password/token vào log vì metadata môi trường container có thể chứa giá trị nhạy cảm.

### Một luồng điều tra dễ nhớ

~~~text
Xác định client đang nằm ở host hay container nào
                         │
                         ▼
Kiểm tra DNS/địa chỉ và đúng CỔNG CONTAINER hoặc HOST
                         │
                         ▼
Kiểm tra listener: 0.0.0.0 / 127.0.0.1 / protocol
                         │
                         ▼
Kiểm tra network chung và endpoints
                         │
                         ▼
Kiểm tra ports publishing, host firewall/NAT khi liên quan
                         │
                         ▼
Kiểm tra health, authentication và logs của ứng dụng
~~~

Nếu nghi ngờ chỉ một bước, hãy thiết kế phép thử tối thiểu cho bước đó. Ví dụ: `socket.create_connection(('db',5432),3)` kiểm tra TCP, trong khi lệnh SQL thành công còn kiểm chứng được thông tin đăng nhập và trạng thái database.

## 12. Checklist bảo mật trước khi đưa stack vào dùng chung

| Câu hỏi | Kiểm tra đề xuất |
| --- | --- |
| Những service nào thực sự cần gọi DB? | Chỉ gắn những service đó vào network backend |
| Service nào phải được truy cập từ host? | Chỉ khai báo `ports` khi có nhu cầu rõ |
| Có vô tình publish DB/Adminer ra mọi interface? | Kiểm tra `ports`, `host_ip` và Docker Engine |
| Có dùng `expose` như “allowlist cổng” không? | Loại bỏ giả định sai; đánh giá network và firewall |
| Ứng dụng bind đúng interface chưa? | Kiểm tra listener thực và phép thử từ peer |
| Shared network có container không tin cậy? | Xem thành viên, tách network khi cần |
| Service hai mạng có quyền quá rộng không? | Review API, reverse proxy, Adminer và kết nối tới backend |
| Database có mật khẩu, phân quyền và TLS phù hợp? | Không dựa vào network isolation đơn lẻ |
| Secret được cấp và bảo vệ ra sao? | Dùng Compose secrets/secret manager, tránh log bí mật |
| Healthcheck có phản ánh trạng thái thật? | Kiểm tra kết quả và khả năng phục hồi sau mất kết nối |
| CI có cô lập network/port/volume theo job? | Tránh dùng chung tài nguyên không cần thiết |
| Có quy trình dọn dữ liệu? | `down` giữ named volume; chỉ xóa dữ liệu khi đã xác nhận |

Với module `DEVOPS_DOCKER_COMPOSE`, điều này gắn trực tiếp với mục tiêu dựng stack có thể tái tạo: **cấu hình cổng rõ ràng, network đúng phạm vi, volume bền vững, biến môi trường/secrets an toàn và healthcheck có ích**.

## 13. Bài tập tự kiểm tra và thực hành

**Bài 1 — Khái niệm.** `expose: ["5000"]` có ngăn container cùng network thử kết nối cổng 6000 nếu ứng dụng cũng đang lắng nghe cổng 6000 không? Vì sao?

**Bài 2 — Có hay không host port?** Với `expose: ["80"]` và không có `ports`, phân biệt khả năng truy cập từ một container cùng network, từ host và từ máy bên ngoài host. Nêu vì sao kết luận về host cần xét Engine/network thực tế.

**Bài 3 — Phân tích port mapping.** Service khai báo `ports: ["127.0.0.1:8088:80"]`. Khi container khác cùng network muốn gọi HTTP server, nó nên dùng cổng 80 hay 8088? Trình duyệt trên host dùng URL nào?

**Bài 4 — Listener.** Server bind `127.0.0.1:8000` bên trong container, Compose khai báo `expose: ["8000"]`. Vì sao container khác cùng network có thể không truy cập được? Cần thay ở lớp nào?

**Bài 5 — Thực hành kết nối.** Dựng lab ở mục 7. Chạy phép thử HTTP `frontend-probe → web` và TCP `backend-probe → db`; kiểm chứng kết nối thành công dù cả web và DB không publish cổng host.

**Bài 6 — Xóa `expose`.** Bỏ riêng `expose` của `web`, tạo lại service rồi gọi `http://web:8000` từ frontend-probe. Kết quả có gì thay đổi? Rút ra ý nghĩa của `expose`.

**Bài 7 — Tách mạng.** Kiểm tra `frontend-probe` không phân giải `db` và `backend-probe` không phân giải `web`. Điều gì có thể thay đổi nếu nối cả hai probe vào cùng một network? Việc thêm `expose` có giải quyết được yêu cầu bảo mật không?

**Bài 8 — Internal network.** Với `backend: {internal: true}`, vì sao `backend-probe` vẫn có thể gọi `db:5432`? Vì sao `internal: true` không phải firewall rule theo cổng?

**Bài 9 — Audit Adminer.** Adminer gắn cả frontend và backend, publish cổng host trên loopback. Nêu ít nhất ba rủi ro hoặc điểm cần bảo vệ trước khi dùng mô hình đó ngoài môi trường demo.

**Bài 10 — CI đồng thời.** Hai job dùng project name khác nhau nhưng đều publish `127.0.0.1:8088:8080` trên cùng Engine. Lỗi nào có thể xảy ra? Đề xuất cách kiểm thử nội bộ không cần publish Adminer.

**Bài 11 — Điều tra theo lớp.** `docker compose ps` báo service healthy và cổng `8000/tcp`, nhưng request từ laptop thất bại. Bạn sẽ kiểm tra `ports`, listener, host networking và Docker context theo thứ tự nào?

**Bài 12 — Thiết kế an toàn.** Một API cần truy cập PostgreSQL, còn web client chỉ gọi API. Hãy thiết kế network frontend/backend để web không trực tiếp kết nối database; nêu vai trò của `ports`, `secrets` và authentication.

**Tiêu chí hoàn thành:** Bạn chỉ ra được `expose` không phải allowlist/firewall, dùng phép thử kết nối thực tế để chứng minh, phân biệt cổng host và container, tổ chức network phù hợp, và đánh giá được các lớp bảo vệ cần bổ sung cho service nhạy cảm.

## Kết luận

Trong Docker Compose, **`expose` là khai báo cổng dành cho mục đích mô tả và phối hợp cấu hình, không phải tường lửa**. Các container có thể kết nối tới cổng ứng dụng đang lắng nghe khi chúng có đường mạng phù hợp, ngay cả khi cổng không xuất hiện trong `expose`. `ports` chỉ định đường publish ra host và phải được đánh giá riêng; `networks` giúp giảm phạm vi kết nối; `internal: true` tăng mức cô lập mạng ngoài nhưng không chặn các peer cùng mạng. Để bảo vệ stack thật sự, hãy kết hợp **network segmentation, cấu hình listener, firewall phù hợp với Docker, authentication/authorization, secret management và kiểm thử truy cập thực tế**. Đây là nền tảng để xây dựng môi trường phát triển và kiểm thử tích hợp nhiều container vừa có thể tái tạo vừa dễ chẩn đoán khi xảy ra sự cố.
