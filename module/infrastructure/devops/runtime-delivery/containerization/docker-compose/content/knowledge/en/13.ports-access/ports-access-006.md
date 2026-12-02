# Xử lý cổng host bị trùng khi chạy nhiều project hoặc nhiều replica

## Mục tiêu và bối cảnh

Trong chương **Cổng và truy cập** của module **DEVOPS_DOCKER_COMPOSE**, ta sử dụng Docker Compose để dựng stack phát triển hoặc kiểm thử tích hợp nhiều container: `web`, `api`, Redis, cơ sở dữ liệu, network, volume, biến môi trường và healthcheck. Khi cần chạy **hai bản sao ứng dụng trên cùng Docker Engine** hoặc tăng `web` lên **nhiều replica**, một cấu hình `ports:` tưởng như hợp lệ có thể gây lỗi:

~~~text
Bind for 0.0.0.0:8080 failed: port is already allocated
~~~

Thông điệp thực tế có thể khác nhau tùy Docker Engine, hệ điều hành và phiên bản Compose, nhưng bản chất thường là: một điểm lắng nghe trên **host** đã được chiếm.

Một hiểu nhầm phổ biến là: “Đã dùng hai project name khác nhau thì mỗi project có riêng cổng 8080”. **Không đúng.** Project name giúp Compose tách định danh container, network và nhiều volume theo project, **không tạo không gian cổng TCP/UDP riêng trên cùng host**.

Sau bài học, bạn có thể:

- Phân biệt **host IP**, **host port**, **container port**, giao thức `tcp`/`udp` và project name.
- Đọc đúng cú pháp `ports` ngắn/dài, phân biệt publish port, `expose` và giao tiếp nội bộ theo tên service.
- Xác định cổng đang bị container hoặc tiến trình host nào chiếm, không vội dừng nhầm ứng dụng.
- Chạy song song hai Compose project bằng cổng host khác nhau.
- Nhận biết vì sao `docker compose up --scale web=3` xung đột nếu các replica cùng publish một cổng host **cố định**.
- Giải quyết bằng cổng host tự động, `docker compose port --index`, hoặc kiến trúc một reverse proxy/gateway làm điểm vào duy nhất.
- Thực hành và dọn các tài nguyên có chủ đích, không vô tình xóa named volume chứa dữ liệu.

## 1. Một ánh xạ cổng trong Compose có nghĩa gì?

Xét cấu hình:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18101:80"
~~~

Cách đọc:

~~~text
Client trên Docker host
        |
        | HTTP tới 127.0.0.1:18101
        v
Địa chỉ host:   127.0.0.1
Host port:      18101
Protocol:       TCP (mặc định)
        |
        | Quy tắc publish port do Docker thiết lập
        v
Container web:  cổng 80
        |
        v
Nginx phải thực sự lắng nghe cổng 80 trong container
~~~

- **`127.0.0.1` ở bên trái** là địa chỉ bind trên host. Trên môi trường Docker thông thường, kết nối tới điểm publish này dành cho truy cập cục bộ trên host.
- **`18101`** là **host port**. Nó thuộc không gian cổng của Docker host, không thuộc riêng Compose project.
- **`80`** là **container port**. Mỗi container có network namespace riêng trong chế độ bridge thông thường, nên nhiều container có thể cùng lắng nghe cổng 80.
- **TCP** là giao thức mặc định của `ports`; nếu ứng dụng dùng UDP, cần khai báo đúng giao thức.
- `ports` chỉ publish và chuyển tiếp lưu lượng: nó **không tự khởi chạy một HTTP server**. Nginx hoặc chương trình của bạn phải lắng nghe đúng container port và địa chỉ phù hợp, thường là `0.0.0.0`.

### Host port và container port không cần giống nhau

Hai project có thể dùng:

~~~text
Project A: host 127.0.0.1:18101  -->  web-A:80/tcp
Project B: host 127.0.0.1:18102  -->  web-B:80/tcp
~~~

Cả hai container cùng dùng cổng 80 **bên trong** là bình thường. Chỉ điểm publish trên host phải không xung đột.

Nếu hai project cùng cấu hình:

~~~yaml
ports:
  - "127.0.0.1:18101:80"
~~~

thì **hai container đều yêu cầu bind điểm host giống nhau**. Khi cùng chạy, một container thường không thể khởi động phần publish port thành công.

## 2. Quy tắc xung đột: host IP + host port + protocol

Về nguyên tắc, Docker cần tạo một điểm lắng nghe có thể sử dụng được trên host. Hãy đánh giá tổ hợp:

**`(giao thức, địa chỉ host được bind, host port)`**

Các ví dụ:

| Cấu hình A | Cấu hình B | Kỳ vọng |
| --- | --- | --- |
| `127.0.0.1:18101:80/tcp` | `127.0.0.1:18101:80/tcp` | **Trùng điểm publish**, thường thất bại |
| `127.0.0.1:18101:80/tcp` | `127.0.0.1:18102:80/tcp` | Không trùng host port |
| `127.0.0.1:18101:80/tcp` | `127.0.0.1:18101:53/udp` | TCP và UDP là các không gian bind khác nhau; không xung đột chỉ vì cùng số cổng |
| `0.0.0.0:18101:80/tcp` | `127.0.0.1:18101:80/tcp` | Có thể **xung đột**: `0.0.0.0` thường bind mọi địa chỉ IPv4 trên host |
| `192.0.2.10:18101:80/tcp` | `192.0.2.11:18101:80/tcp` | Về nguyên tắc có thể tách bằng hai IP host **thực sự tồn tại và được cấu hình phù hợp** |

Hai địa chỉ `192.0.2.10`, `192.0.2.11` là **địa chỉ ví dụ**, không phải gợi ý paste vào máy của bạn. Một số Docker host, Docker Desktop, thiết lập firewall hoặc quy tắc bind có giới hạn riêng. Phương án dễ tái tạo nhất trong dev/CI vẫn là **cổng host khác nhau** hoặc **cổng được cấp tự động**.

### Không ghi host IP thì sao?

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "18101:80"
~~~

Nếu không ghi địa chỉ host, Docker thường bind cổng công bố lên **mọi interface** (`0.0.0.0`, và có thể cả IPv6 tùy cấu hình). Điều này có thể làm ứng dụng truy cập được từ máy khác, nên **không mặc định an toàn** cho database hoặc dịch vụ đang thử nghiệm.

Trong lab, ưu tiên:

~~~yaml
ports:
  - "127.0.0.1:18101:80"
~~~

để giới hạn điểm vào ở loopback của Docker host khi phù hợp. Dù vậy, không dùng loopback publish như cơ chế bảo mật duy nhất: còn phụ thuộc phiên bản Docker, đường mạng, firewall, cấu hình host và quyền truy cập Docker Engine.

## 3. Project name tách container, không tách cổng host

Project name có thể được chọn bởi:

~~~bash
docker compose -p app_alpha up -d
docker compose -p app_beta up -d
~~~

Hoặc từ `COMPOSE_PROJECT_NAME`, trường `name:` trong Compose file và quy tắc tên thư mục mặc định. Project name giúp tài nguyên thường có định danh tách biệt, chẳng hạn:

| Tài nguyên | Project `app_alpha` | Project `app_beta` |
| --- | --- | --- |
| Container web tự sinh | `app_alpha-web-1` | `app_beta-web-1` |
| Default network | `app_alpha_default` | `app_beta_default` |
| Named volume `cache_data` mặc định | `app_alpha_cache_data` | `app_beta_cache_data` |
| Host port `18101` | **Chung không gian cổng host** | **Chung không gian cổng host** |

Vì vậy:

~~~bash
docker compose -p app_alpha up -d
docker compose -p app_beta up -d
~~~

không tự đổi `ports: ["18101:80"]` thành cổng khác ở project B. `-p` ở vị trí này là viết tắt của **`--project-name`**, không phải tùy chọn tự cấp port.

**Cẩn thận với một lệnh khác:** trong `docker compose run -p 18101:80 ...`, `-p` lại là tùy chọn **publish port cho container chạy một lần** vì nó nằm ở vị trí của lệnh con `run`. Tránh sao chép các lệnh mà không nhìn vị trí và phạm vi tùy chọn.

## 4. Phân biệt `ports`, `expose` và kết nối nội bộ

Một mô hình thường gặp:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    ports:
      - "127.0.0.1:18110:8000"
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    networks:
      - app_net

networks:
  app_net: {}
~~~

Từ container `api`, chương trình Redis có thể được gọi theo hostname `cache` và **container port** `6379` khi cả hai ở `app_net`. Redis **không cần** `ports: ["6379:6379"]` để các container cùng network giao tiếp.

| Thuộc tính | Công dụng | Có chiếm host port không? |
| --- | --- | --- |
| `ports: ["18110:8000"]` | Publish cổng 8000 của container ra cổng 18110 trên host | **Có** |
| `ports: ["8000"]` | Publish cổng container 8000 ra **một host port được Docker tự chọn** | **Có, nhưng host port được cấp động** |
| `expose: ["8000"]` | Khai báo metadata về cổng container được dùng | **Không** |
| Không có `ports` lẫn `expose` | Container vẫn có thể lắng nghe và giao tiếp qua network chung | **Không** |
| `networks: [app_net]` | Gắn container vào network, cho phép giao tiếp theo topology | **Không** |

`expose` **không phải firewall** và không tự làm tiến trình lắng nghe cổng. Ngay cả khi không có `expose`, container cùng một mạng phù hợp vẫn có thể kết nối tới cổng mà ứng dụng đang mở.

**Kết luận:** Khi cần tránh tranh chấp cổng host, hãy hỏi trước: *service này có thực sự cần publish ra host hay chỉ cần giao tiếp với service khác?* Nhiều database, cache và worker không cần host publishing trong môi trường Compose.

## 5. Cấu hình `ports` theo cú pháp ngắn và dài

### Cú pháp ngắn: host port cố định

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18101:80"
      - "127.0.0.1:18443:443"
~~~

Hai điểm publish khác nhau, thường dành cho HTTP/HTTPS. Cú pháp `HOST_IP:HOST_PORT:CONTAINER_PORT` nên **đặt trong dấu nháy** để YAML không suy diễn sai một số chuỗi có dấu `:`.

Với UDP, ghi rõ:

~~~yaml
services:
  resolver:
    image: example/resolver:dev
    ports:
      - "127.0.0.1:18553:53/udp"
~~~

Image trên là **minh họa cú pháp**, không phải image được yêu cầu pull trong lab. Cùng số cổng TCP và UDP không đồng nghĩa cùng một socket.

### Cú pháp ngắn: Docker tự cấp host port

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "80"
~~~

Chỉ ghi `80` nghĩa là muốn publish **container port 80** nhưng không khóa host port nào. Docker chọn một host port còn trống, chẳng hạn `52743`. Giá trị thực tế **không đoán trước được** và có thể đổi sau khi container được tạo lại.

Mặc định kiểu này có thể publish trên mọi interface. Nếu chỉ muốn loopback, dùng dạng dài với `host_ip`.

### Cú pháp dài: tường minh và linh hoạt

Cổng cố định:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "18101"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

- `target`: cổng bên trong container.
- `published`: cổng host mong muốn; thường ghi dạng chuỗi.
- `host_ip`: địa chỉ bind trên host.
- `protocol`: `tcp` hoặc `udp`; mặc định TCP.

Để Docker **chọn host port**, có thể **bỏ `published`**:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Đây là mẫu hữu ích cho **nhiều replica** trên cùng một máy: tất cả cùng phục vụ cổng container 80, nhưng Docker cấp **host port khác nhau**. Tra kết quả thật bằng `docker compose port`, không hard-code một cổng ngẫu nhiên vào bài kiểm thử.

Compose cũng hỗ trợ khoảng `published: "18200-18220"` để chọn một cổng còn trống trong phạm vi cho phép, nhưng khoảng quá hẹp vẫn có thể hết cổng. Nếu dùng dải cổng, phải tính đủ số service/replica và những tiến trình khác trên host.

## 6. Vì sao `--scale` gặp lỗi với host port cố định?

Giả sử:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18101:80"
~~~

Lệnh:

~~~bash
docker compose up -d --scale web=3
~~~

yêu cầu tạo ba container cho **cùng service**. Mỗi replica đều nhận cùng cấu hình `ports`, tức mỗi container đòi cùng điểm publish `127.0.0.1:18101/tcp`.

~~~mermaid
flowchart TB
    H["Docker host<br/>127.0.0.1:18101/tcp"]
    A["web-1:80"] -->|"Xin bind 18101"| H
    B["web-2:80"] -->|"Xin bind 18101"| H
    C["web-3:80"] -->|"Xin bind 18101"| H
    H --> E["Chỉ một điểm bind hợp lệ<br/>không thể cấp cùng cổng cho cả ba"]
~~~

Lệnh có thể thất bại ở một replica trong khi container khác đã tạo được; không nên giả định thất bại là **không có tài nguyên nào thay đổi**. Luôn kiểm tra `docker compose ps -a` và dọn đúng project khi cần.

### Hai cách triển khai hợp lý

**Phương án A — Mỗi replica một host port động**

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

~~~bash
docker compose up -d --scale web=3
docker compose ps
docker compose port --index 1 web 80
docker compose port --index 2 web 80
docker compose port --index 3 web 80
~~~

Kết quả có dạng `127.0.0.1:52xxx`, mỗi replica dùng một **host port khác**. Lệnh `port` có `--index` để chọn đúng replica. Cách này phù hợp với automation/integration test có thể đọc cổng được cấp động.

**Phương án B — Một gateway/reverse proxy giữ host port cố định**

~~~mermaid
flowchart LR
    CLIENT["Client / Test runner"] -->|"host:18110"| GW["gateway / reverse proxy<br/>một published port"]
    GW -->|"Docker network"| W1["web replica 1:80"]
    GW -->|"Docker network"| W2["web replica 2:80"]
    GW -->|"Docker network"| W3["web replica 3:80"]
~~~

Trong phương án này, **chỉ gateway** publish cổng host. Các replica `web` không khai báo `ports` cố định; gateway gọi các replica qua Docker network và cổng container. Đây là thiết kế phù hợp khi cần **một URL ổn định** nhưng có nhiều replica.

Lưu ý: cấu hình **load balancing, service discovery, health checking và cập nhật địa chỉ replica** phải được gateway/proxy hỗ trợ và cấu hình đúng. Chỉ thêm một Nginx proxy đơn giản không bảo đảm nó tự cập nhật địa chỉ của mọi replica khi scale hay tái tạo container.

### Đừng dùng `container_name` tĩnh khi scale

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: fixed-web
~~~

Compose không cho scale service có `container_name` tĩnh vượt một container, vì mỗi container cần một tên riêng trong Docker Engine. Hãy để Compose tự sinh tên từ project/service/index. **Sửa vấn đề host port nhưng vẫn giữ `container_name` có thể khiến scale thất bại vì nguyên nhân khác**.

## 7. Quy trình chẩn đoán an toàn trước khi sửa cổng

Lỗi bind có thể do container từ project khác, replica cùng service, tiến trình chạy trực tiếp trên host hoặc cấu hình Docker đặc thù. Đừng vội chạy `docker kill`, `down -v` hay dừng các container không rõ chủ sở hữu.

### Bước 1: Xác nhận Docker context và project

~~~bash
docker context show
docker compose ls --all
docker compose config --quiet
docker compose config
~~~

`config` giúp xác nhận Compose đã nội suy `${WEB_PORT}` thành số nào, nhưng **không kiểm tra được tất cả cổng đang bị chiếm ở runtime**. Hai file Compose riêng lẻ đều hợp lệ vẫn có thể tranh nhau một host port.

### Bước 2: Xem cổng của các container đang chạy

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

Quan sát các ánh xạ như:

~~~text
127.0.0.1:18101->80/tcp
0.0.0.0:8080->80/tcp
~~~

Nếu cần xem cả container của một project đã dừng hoặc tạo lỗi:

~~~bash
docker compose -p app_alpha ps -a
docker compose -p app_beta ps -a
~~~

`docker ps` mặc định chỉ hiển thị container đang chạy. `docker compose ps -a` hiển thị thêm container đã dừng, hữu ích khi `up` thất bại giữa chừng.

### Bước 3: Kiểm tra đúng mapping của service

~~~bash
docker compose -p app_alpha port web 80
~~~

Lệnh này hiển thị địa chỉ/cổng host tương ứng với **container port 80** của service `web` trong project đã chỉ định. Với nhiều replica, dùng `--index`:

~~~bash
docker compose -p app_alpha port --index 1 web 80
docker compose -p app_alpha port --index 2 web 80
~~~

Nếu container chưa khởi chạy thành công hoặc không có published port, lệnh có thể không trả được mapping mong muốn. `docker compose port` không tạo mới cổng và không giải quyết xung đột; nó chỉ **cho biết mapping đang có**.

### Bước 4: Kiểm tra tiến trình host nếu Docker không phải thủ phạm

Trên Linux, ví dụ:

~~~bash
ss -ltnp
~~~

Có thể lọc/quan sát cổng `18101` trong đầu ra. Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 18101 -ErrorAction SilentlyContinue
~~~

Trên macOS hoặc Linux có `lsof`:

~~~bash
lsof -nP -iTCP:18101 -sTCP:LISTEN
~~~

Cách hiển thị PID/socket phụ thuộc quyền quản trị và hệ điều hành; Docker Desktop còn có lớp chuyển tiếp cổng riêng nên tiến trình nhìn thấy trên host có thể không mang tên container. Kiểm tra **cả Docker lẫn host**, không suy đoán từ một công cụ.

### Bước 5: Chọn cách xử lý không ảnh hưởng nhầm dữ liệu

- Nếu cổng đang phục vụ một project **còn cần chạy**, đổi host port cho bản sao mới, không dừng project cũ.
- Nếu cổng bị chiếm bởi **project thử nghiệm của chính bạn** đã hết vòng đời, dùng `docker compose -p TEN_PROJECT down` để dọn đúng project.
- Nếu muốn giữ container và chỉ tạm nhả cổng, `docker compose -p TEN_PROJECT stop` có thể dừng container; lệnh `start` sau đó vẫn có thể gặp xung đột nếu cổng lại bị chiếm.
- Nếu service không cần truy cập từ host, bỏ `ports` và dùng giao tiếp nội bộ.
- Nếu cần nhiều replica, chọn dynamic published port hoặc gateway/proxy phù hợp.
- **Không dùng `down -v` chỉ để giải phóng cổng:** tùy chọn `-v` còn xóa volume trong phạm vi quản lý và có thể làm mất dữ liệu database.

## 8. Lab A: chạy hai project song song, cố ý tạo và sửa xung đột

Lab tạo **cùng một stack Nginx–Redis** hai lần trên cùng Docker Engine. Hai project có tên khác nhau, Redis có healthcheck và named volume riêng; Nginx cần host port riêng cho từng bản sao.

**Yêu cầu:** Docker Engine/Desktop hoạt động, `docker compose version` thành công, pull được `nginx:alpine` và `redis:7-alpine`. Chọn thư mục lab riêng. Các cổng `18101`, `18102` được dùng để minh họa; nếu máy đã có ứng dụng sử dụng, chọn hai cổng trống khác.

### Bước 1: Tạo `compose.yaml`

~~~yaml
name: port-collision-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:?Set WEB_PORT in the env file}:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

**Giải thích:** `WEB_PORT` là biến để **Compose nội suy host port**; nó không được tự đưa vào container. Redis không có `ports`, vì lab chỉ cần Redis trong network riêng từng project. Nginx mặc định **không chủ động gọi Redis**, do đó không khai báo một quan hệ `depends_on` giả tạo giữa hai service.

### Bước 2: Tạo ba file môi trường

File `.env.alpha`:

~~~dotenv
WEB_PORT=18101
~~~

File `.env.beta`:

~~~dotenv
WEB_PORT=18102
~~~

File `.env.clash`:

~~~dotenv
WEB_PORT=18101
~~~

`.env.clash` cố ý dùng **cùng host port** với project alpha. Những file này chỉ phục vụ nội suy Compose; không chứa secrets.

### Bước 3: Kiểm tra hai cấu hình trước khi chạy

~~~bash
docker compose --env-file .env.alpha -p ports_alpha config --quiet
docker compose --env-file .env.beta -p ports_beta config --quiet

docker compose --env-file .env.alpha -p ports_alpha config
docker compose --env-file .env.beta -p ports_beta config
~~~

Hãy xác nhận:

- Project alpha dùng `127.0.0.1:18101:80`.
- Project beta dùng `127.0.0.1:18102:80`.
- Cả hai có service tên `web`, `cache`, nhưng thuộc project **khác nhau**.

`config --quiet` có thể trả thành công ở cả hai, kể cả khi sau đó bạn chọn `.env.clash`, vì công cụ này **không đặt chỗ host port** trước khi chạy.

### Bước 4: Khởi động alpha và beta

~~~bash
docker compose --env-file .env.alpha -p ports_alpha up -d
docker compose --env-file .env.beta -p ports_beta up -d

docker compose --env-file .env.alpha -p ports_alpha ps
docker compose --env-file .env.beta -p ports_beta ps

docker compose --env-file .env.alpha -p ports_alpha port web 80
docker compose --env-file .env.beta -p ports_beta port web 80
~~~

Kết quả kỳ vọng: hai `web` chạy độc lập, lần lượt publish cổng 18101 và 18102. Dùng trình duyệt hoặc:

~~~bash
curl http://127.0.0.1:18101/
curl http://127.0.0.1:18102/
~~~

Cả hai có thể hiển thị trang Nginx mặc định **giống nhau**, dù là hai container khác nhau. Nếu cần phân biệt nội dung theo instance trong ứng dụng thật, mỗi instance phải có cấu hình hoặc nội dung riêng.

Kiểm tra dữ liệu cache độc lập theo project:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha exec cache redis-cli SET lab_owner alpha
docker compose --env-file .env.beta -p ports_beta exec cache redis-cli SET lab_owner beta

docker compose --env-file .env.alpha -p ports_alpha exec cache redis-cli GET lab_owner
docker compose --env-file .env.beta -p ports_beta exec cache redis-cli GET lab_owner
~~~

Kết quả tương ứng là `"alpha"` và `"beta"`. Named volume mặc định thường mang tiền tố project, nên dữ liệu Redis không trộn vào nhau chỉ vì hai project cùng dùng tên logical `cache_data`.

### Bước 5: Cố ý tạo xung đột bằng project thứ ba

Khi alpha vẫn đang chạy cổng `18101`, thử:

~~~bash
docker compose --env-file .env.clash -p ports_clash config --quiet
docker compose --env-file .env.clash -p ports_clash up -d
~~~

Lệnh `config` có thể thành công. Lệnh `up` sau đó **dự kiến thất bại** khi container web của `ports_clash` muốn publish cổng host 18101 đã được alpha sử dụng.

Kiểm tra:

~~~bash
docker compose --env-file .env.clash -p ports_clash ps -a
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

**Quan trọng:** trong lần `up` lỗi, Redis/network/container khác của `ports_clash` có thể đã được tạo hoặc khởi động. Hãy dọn **đúng project thử gây lỗi**, không dừng alpha hoặc beta:

~~~bash
docker compose --env-file .env.clash -p ports_clash down
~~~

Giữ nguyên alpha và beta. Bài học ở đây là **project name không tự giải quyết tranh chấp host port**.

### Bước 6: Sửa một project đang dùng sai cổng

Nếu muốn chạy project mới, hãy chọn một host port còn trống, ví dụ `18103`, trong file env của project đó. Kiểm tra:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha config
docker compose --env-file .env.beta -p ports_beta config
~~~

Trên thực tế, khi đổi `WEB_PORT` trong file env của một project đã chạy, cần dùng **`docker compose up -d`** với cùng project và file env để áp dụng thay đổi; `docker compose restart` không thay đổi port mapping của container hiện có. Không sửa cổng trong file env rồi chỉ gọi `start` để mong Docker tự đổi cổng.

## 9. Lab B: tạo nhiều replica mà không tranh cùng host port

Lab tiếp theo dùng **một Compose file riêng**, nhằm tách trường hợp scale khỏi hai project đang chạy. Không cần dừng alpha và beta nếu máy đủ tài nguyên.

### Bước 1: Thử scale với published port cố định

Dùng cấu hình `compose.yaml` của Lab A cho `ports_alpha` (đang publish 18101) và thử:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha up -d --scale web=2
~~~

Lệnh này **dự kiến thất bại do cổng 18101 bị tranh chấp giữa hai replica**, hoặc báo lỗi không thể thực hiện cấu hình như yêu cầu. Không giả định toàn bộ stack sẽ bị rollback tự động.

Quan sát trạng thái và quay về đúng một replica:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha ps -a
docker compose --env-file .env.alpha -p ports_alpha up -d --scale web=1
~~~

Nếu trạng thái lỗi phức tạp, sau khi xác định không có tiến trình cần giữ, có thể `down` riêng alpha rồi `up -d --scale web=1` lại; named volume Redis vẫn được giữ khi không thêm `-v`.

### Bước 2: Tạo `compose.scale.yaml` dùng cổng động

~~~yaml
name: ports-scale-lab

services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Ở đây **không khai báo `published`**. Docker sẽ chọn một host port khả dụng cho mỗi replica. Tất cả vẫn lắng nghe cổng 80 trong container.

### Bước 3: Scale và tra cổng mỗi replica

~~~bash
docker compose -f compose.scale.yaml -p ports_scale config --quiet
docker compose -f compose.scale.yaml -p ports_scale up -d --scale web=3
docker compose -f compose.scale.yaml -p ports_scale ps

docker compose -f compose.scale.yaml -p ports_scale port --index 1 web 80
docker compose -f compose.scale.yaml -p ports_scale port --index 2 web 80
docker compose -f compose.scale.yaml -p ports_scale port --index 3 web 80
~~~

Kết quả có dạng **minh họa**:

~~~text
127.0.0.1:52131
127.0.0.1:52132
127.0.0.1:52133
~~~

Các số `52131`, `52132`, `52133` chỉ là ví dụ, **không phải giá trị bảo đảm**. Hãy dùng đúng địa chỉ và cổng do `docker compose port` in ra, rồi thử `curl http://127.0.0.1:<cong-thuc-te>/` hoặc mở địa chỉ trong trình duyệt.

Mỗi replica có điểm publish riêng. **Không có một URL host cố định duy nhất tự cân bằng tải** giữa cả ba replica trong lab này. Nếu cần một URL ổn định, hãy thêm gateway/reverse proxy và cấu hình phân phối lưu lượng phù hợp.

### Bước 4: Dọn tài nguyên ba project

Khi đã hoàn thành các phép thử:

~~~bash
docker compose -f compose.scale.yaml -p ports_scale down
docker compose --env-file .env.alpha -p ports_alpha down
docker compose --env-file .env.beta -p ports_beta down
~~~

Các lệnh này dừng và gỡ container/network của **đúng project**, giải phóng những host port tương ứng. Named volume Redis của `ports_alpha`, `ports_beta` **vẫn còn** theo mặc định.

**Chỉ khi chắc chắn dữ liệu trong lab có thể xóa**, dùng riêng từng project:

~~~bash
docker compose --env-file .env.alpha -p ports_alpha down -v
docker compose --env-file .env.beta -p ports_beta down -v
~~~

`-v` xóa named volume trong phạm vi quản lý của Compose và có nguy cơ làm mất dữ liệu. Không dùng `-v` để giải quyết lỗi port trên môi trường có database cần bảo toàn.

## 10. Chọn giải pháp theo yêu cầu vận hành

| Nhu cầu | Giải pháp nên cân nhắc | Đánh đổi |
| --- | --- | --- |
| Hai bản sao dev trên cùng host, mỗi bản có URL riêng | Cấp **host port riêng** bằng biến `${WEB_PORT:?}` | Phải quản lý bảng cổng để tránh trùng |
| Nhiều CI job trên một Docker Engine | Project name riêng **và** cổng host động | Test runner phải tra cổng thực tế sau khi `up` |
| Scale 3 replica nhưng muốn truy cập từng replica độc lập | `ports` không chỉ định `published` | Mỗi replica có host port khác, có thể đổi khi recreate |
| Scale 3 replica và muốn một URL host cố định | Gateway/reverse proxy publish một cổng; replicas không publish trực tiếp | Cần thiết kế khám phá service, cân bằng tải và healthcheck |
| Redis/DB chỉ phục vụ API trong Compose network | **Không publish** Redis/DB lên host | Muốn debug từ host cần dùng `exec`, tunnel hoặc cấu hình truy cập tạm thời |
| Cùng số host port trên nhiều địa chỉ IP | Bind **IP host cụ thể** khác nhau, nếu host hỗ trợ | Cần quản lý NIC/IP và firewall, không phổ quát trên mọi môi trường |
| Tách ứng dụng lên Docker hosts/VM riêng | Mỗi host có không gian cổng riêng | Tăng chi phí vận hành, không còn chạy trên cùng Engine |

**Lưu ý về Swarm:** khái niệm ingress/routing mesh của Docker Swarm là mô hình triển khai khác. Không giả định một lệnh `docker compose up --scale` trên Docker Engine thông thường tự tạo routing mesh chia sẻ cổng cố định cho mọi replica.

## 11. Những lỗi thường gặp và cách phân biệt

| Dấu hiệu | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `port is already allocated` khi chạy project B | B dùng cùng host IP/port/protocol với A | Đổi published host port của B; kiểm tra `docker ps` |
| Scale `web=3` thì replica thứ hai không lên | `ports` cố định cùng host port cho mọi replica | Chuyển published port sang động hoặc dùng proxy một điểm vào |
| Scale báo lỗi dù không còn cổng trùng | Có `container_name` cố định | Bỏ `container_name`, dùng tên Compose tự sinh |
| Port 18101 còn bị chiếm dù `docker ps` không thấy | Có thể là tiến trình host, Docker context khác hoặc chuyển tiếp Docker Desktop | Xem `docker context show`, `ss`/`lsof`/`Get-NetTCPConnection` |
| `docker compose config` thành công nhưng `up` lỗi | `config` không đặt chỗ port và không chạy container | Dùng `ps`, log Engine, quan sát bind tại runtime |
| `curl localhost:18101` thất bại nhưng container running | Ứng dụng không lắng nghe đúng container port/giao diện, chưa sẵn sàng hoặc port chưa publish | Đối chiếu `ports`, `docker compose port`, log và healthcheck |
| Đổi `WEB_PORT` trong `.env` rồi `restart` vẫn là cổng cũ | Port mapping cố định khi tạo container | `docker compose up -d` để tạo lại container cần thiết |
| Không có `ports` nhưng API vẫn gọi được Redis | Hai service chia sẻ Docker network, dùng container port | Hành vi bình thường; không cần publish Redis |
| Host thấy ứng dụng mở ra ngoài LAN ngoài ý muốn | `ports: ["18101:80"]` có thể bind trên mọi interface | Chỉ định `127.0.0.1` khi thích hợp, kết hợp firewall |
| Project B bị ảnh hưởng khi dọn A | Dùng nhầm project name, bind mount/external resource chung | Kiểm tra `-p`, `config`, volume và network trước `down` |
| Cấp cổng động nhưng test cứ gọi 18101 | Test đang hard-code host port cố định | Tra `docker compose port web 80` hoặc `--index` mỗi lần khởi tạo |
| `docker compose run` không publish service port như `up` | `run` không tự publish mọi service ports theo mặc định | Dùng `run --service-ports` hoặc `run --publish` khi thật sự cần, tránh trùng cổng |

### Phân biệt ba loại lỗi có triệu chứng gần nhau

**1. Lỗi bind host port:** Docker không thể cấp điểm publish vì đã có chủ sở hữu; sửa `HOST_PORT` hoặc ứng dụng đang chiếm cổng.

**2. Lỗi container chạy nhưng không lắng nghe:** Port publishing đã tạo nhưng tiến trình chưa mở đúng `CONTAINER_PORT`, hoặc chỉ bind `127.0.0.1` *trong container*. Phải sửa cấu hình lắng nghe của **ứng dụng**, không nhất thiết sửa host port.

**3. Lỗi kết nối giữa container:** Hai service có thể không chung network, DNS không phân giải hoặc service chưa healthy. Thao tác `ports` ở host thường **không khắc phục** nguyên nhân này; hãy dùng đúng service name, container port, network và kiểm tra healthcheck.

## 12. Checklist trước khi chạy nhiều project hoặc scale

1. Xác nhận đúng **Docker context** và **project name**; các bản sao cần project riêng nếu muốn quản lý độc lập.
2. Dùng `docker compose config` để xem giá trị host IP, published port, target port **sau nội suy**.
3. Kiểm tra với `docker ps` hoặc công cụ mạng host xem cổng cố định có đang được dùng.
4. Phân biệt service thật sự cần truy cập từ host và service chỉ cần giao tiếp trong Docker network.
5. Với nhiều project: đặt các published host port **không trùng** hoặc cấp động.
6. Với nhiều replica: tránh một published host port cố định trên tất cả replica; không dùng `container_name` tĩnh.
7. Nếu cần một URL chung cho nhiều replica: dùng gateway/proxy duy nhất publish host port, và cấu hình cân bằng tải/phát hiện service phù hợp.
8. Nếu dùng cổng động: sau khi `up`, lấy mapping thật từ `docker compose port`, `--index` khi có replica; không đoán port.
9. Dùng `healthcheck` và thử HTTP/TCP thực tế; published port tồn tại không có nghĩa ứng dụng khỏe.
10. Khi dọn lab: dùng `down` **đúng project**; chỉ dùng `down -v` nếu được phép xóa named volume/dữ liệu.

## 13. Tự kiểm tra kiến thức

**Câu 1.** Hai project có thể cùng chạy Nginx lắng nghe cổng 80 trong container không?  
**Đáp án:** Có. Container port thuộc network namespace riêng; điều cần tránh là hai container yêu cầu cùng một điểm publish trên host.

**Câu 2.** Nếu hai project cùng dùng `127.0.0.1:18101:80`, đổi `-p` từ `app_alpha` sang `app_beta` có tự giải quyết xung đột không?  
**Đáp án:** Không. Project name không tạo không gian host port riêng.

**Câu 3.** Cấu hình `ports: ["80"]` khác `ports: ["18101:80"]` thế nào?  
**Đáp án:** Cả hai publish container port 80, nhưng dạng đầu để Docker cấp host port động, dạng sau yêu cầu host port 18101 cố định.

**Câu 4.** Một service khai báo `expose: ["6379"]` có chiếm host port 6379 không?  
**Đáp án:** Không. `expose` không publish ra host.

**Câu 5.** Vì sao `docker compose up -d --scale web=3` thường lỗi với `18101:80`?  
**Đáp án:** Cả ba replica đòi bind cùng host port 18101, nhưng Docker không thể cấp trùng điểm bind cho nhiều container trong tình huống đó.

**Câu 6.** Dùng lệnh nào để tìm published host port của replica thứ hai của service `web`?  
**Đáp án:** `docker compose port --index 2 web 80` trong đúng ngữ cảnh project và Compose file.

**Câu 7.** Cần một URL `localhost:18110` ổn định nhưng có ba replica `web`; nên làm thế nào?  
**Đáp án:** Để một gateway/reverse proxy publish `18110`, còn các replica web phục vụ cổng nội bộ qua network; proxy cần được cấu hình cân bằng tải và theo dõi replica.

**Câu 8.** `docker compose config --quiet` thành công có bảo đảm `18101` trống không?  
**Đáp án:** Không. Đây là kiểm tra cấu hình; xung đột bind xảy ra khi Engine thực sự tạo/khởi động container.

**Câu 9.** Nếu cổng host bị chiếm, có nên chạy `docker compose down -v` cho một project bất kỳ không?  
**Đáp án:** Không. Trước tiên phải xác định chủ sở hữu cổng; `-v` có thể xóa dữ liệu và không cần thiết để giải phóng host port.

**Câu 10.** Hai project cùng dùng Redis tại container port 6379 mà không khai báo `ports`. Chúng có xung đột host port không?  
**Đáp án:** Không. Chúng không publish 6379 ra host; các service truy cập Redis qua network riêng của project.

**Ghi nhớ:** Một Compose project định danh **tập tài nguyên ứng dụng**, còn published host port là tài nguyên **của Docker host**. Khi chạy nhiều bản sao: **cấp cổng riêng, cấp cổng động, hoặc đặt gateway duy nhất phía trước các replica**; luôn kiểm tra mapping thực tế trước khi kết luận.

## Tài liệu tham khảo

- Docker Docs — [Workload Specification: `ports` và `expose`](https://docs.docker.com/reference/compose-file/workload-spec/): short syntax, long syntax, `target`, `published`, `host_ip`, giao thức và dải cổng.
- Docker Docs — [Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): host/container port, bind IP và ephemeral ports.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, host port vs container port, cổng được cấp động cho replica.
- Docker Docs — [`docker compose port`](https://docs.docker.com/reference/cli/docker/compose/port/): tra published port và chọn replica bằng `--index`.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): `--scale`, tạo/cập nhật container.
- Docker Docs — [Compose services: `container_name`](https://docs.docker.com/reference/compose-file/services/#container_name): giới hạn scale khi đặt tên container tĩnh.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): xác minh model và giá trị nội suy trước khi chạy.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): gỡ container/network và phân biệt với `-v`.
