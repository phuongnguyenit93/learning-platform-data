# Kiểm tra cổng được gán bằng `docker compose port`

## Mục tiêu học tập

Khi chạy ứng dụng bằng Docker Compose, bạn thường khai báo `ports` để người dùng hoặc công cụ kiểm thử trên **máy host** truy cập một service. Tuy nhiên, số cổng viết trong `compose.yaml` chưa chắc là cổng thực tế được gán sau khi container khởi động: bạn có thể dùng biến môi trường, để Docker chọn **cổng host động**, đổi tên project hoặc chạy nhiều bản sao service.

Lệnh `docker compose port` trả lời một câu hỏi cụ thể:

> **Cổng bên trong container của một service đã được publish ra địa chỉ và cổng nào trên máy host?**

Bài thuộc chương **Cổng và truy cập**, tập trung vào cách dùng lệnh này trong quá trình vận hành một stack Docker Compose nhiều container. Sau bài học, bạn có thể:

- Dùng đúng cú pháp `docker compose port SERVICE PRIVATE_PORT` để tra cứu host IP và host port đang được gán.
- Phân biệt **container port (private/target port)** với **host port (published port)** và **host IP**.
- Hiểu khác biệt giữa cấu hình dự kiến qua `docker compose config` và port mapping thực tế qua `docker compose port` hoặc `ps`.
- Biết kết quả với cổng tĩnh, cổng host động, service chưa chạy, service không publish cổng và các bản sao service.
- Phân biệt kết nối **host → container** với kết nối **container → container** qua tên service và network.
- Kết hợp `config`, `port`, `ps`, `logs` và HTTP request để chẩn đoán lỗi truy cập; hiểu các rủi ro khi publish cổng ra mọi interface.

> Các ví dụ dùng Docker Compose v2 với lệnh `docker compose`. Hãy kiểm tra `docker compose version` và `docker compose port --help` trên máy đang sử dụng, nhất là khi môi trường phát triển, Docker Desktop hoặc runner CI có phiên bản khác nhau.

## 1. Host port, container port và ba góc nhìn khác nhau

Giả sử một web server lắng nghe ở cổng **80 bên trong container**, còn bạn muốn truy cập từ máy phát triển qua `http://127.0.0.1:8080`. Cấu hình:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

Có thể đọc dưới dạng:

~~~text
127.0.0.1 : 8080 : 80
   │         │     │
   │         │     └── target/container port: Nginx lắng nghe trong container
   │         └──────── published/host port: ứng dụng trên host kết nối tới đây
   └────────────────── host IP: chỉ bind địa chỉ loopback IPv4 của máy host
~~~

~~~mermaid
flowchart LR
    Browser["Ứng dụng trên host<br/>127.0.0.1:8080"] -->|"Port được publish"| Host["Docker Engine<br/>host IP + published port"]
    Host -->|"Port forwarding"| Web["Container web<br/>Nginx :80"]
    Web -.->|"Network nội bộ"| Api["Container api<br/>:8000"]
~~~

Với container đang chạy và port mapping tạo thành công:

~~~bash
docker compose port web 80
~~~

Kết quả kỳ vọng cho cấu hình trên là dạng:

~~~text
127.0.0.1:8080
~~~

Kết quả này là **địa chỉ host mà Docker đã publish**, không phải URL hoàn chỉnh và cũng không phải `container IP:80`. Để kiểm tra HTTP, bạn bổ sung scheme `http://`:

~~~bash
curl -i http://127.0.0.1:8080/
~~~

### Ba giá trị cần tránh nhầm

| Khái niệm | Trong ví dụ | Ai dùng? |
|---|---|---|
| Host IP | `127.0.0.1` | Docker bind địa chỉ ở phía host. |
| Published/host port | `8080` | Trình duyệt, `curl` và công cụ trên host gọi vào. |
| Target/private/container port | `80` | Nginx đang lắng nghe **trong** container; đối số `80` của lệnh `docker compose port web 80`. |

Lệnh `docker compose port web 8080` thường là **sai đối số** trong ví dụ: `8080` là cổng host, còn `port` yêu cầu **cổng bên trong container**. Khi kiểm tra cổng đang được gán, hãy bắt đầu từ số phía **bên phải** của mapping `HOST:CONTAINER`.

### Khi nào kết quả không giống ví dụ?

Nếu không khai báo host IP, Docker thường publish trên địa chỉ wildcard như `0.0.0.0` hoặc kết hợp IPv4/IPv6 tùy môi trường. Nếu không chỉ định host port, Docker có thể gán một cổng khả dụng. Với một bản sao service được chọn bằng `--index`, kết quả cũng có thể khác bản sao còn lại.

Không mặc định rằng output chỉ có một hình dạng chuỗi duy nhất để xử lý bằng cách cắt các ký tự cuối; hãy xem cả **IP, protocol và published port**.

## 2. Cú pháp và ý nghĩa của `docker compose port`

Cú pháp thông dụng:

~~~bash
docker compose port [OPTIONS] SERVICE PRIVATE_PORT
~~~

Ví dụ:

~~~bash
docker compose port web 80
~~~

Trong đó:

- `SERVICE` là **tên service trong mô hình Compose** (ví dụ `web`), không phải image name hoặc tên host DNS tự đặt.
- `PRIVATE_PORT` là **cổng nội bộ của container** được publish, ví dụ `80`. Đây là port số của transport protocol bạn muốn tra cứu.
- Giá trị trả về cho biết **host IP:host port** của mapping tương ứng với container/service đang được chọn.

Những tùy chọn hữu ích (kiểm tra hỗ trợ bằng `--help`):

| Tùy chọn | Dùng khi nào? | Ví dụ |
|---|---|---|
| `--protocol tcp` | Tra cứu mapping TCP (thường là mặc định). | `docker compose port --protocol tcp web 80` |
| `--protocol udp` | Service publish UDP, chẳng hạn DNS/telemetry, và muốn tìm host port cho UDP. | `docker compose port --protocol udp dns 53` |
| `--index N` | Service có nhiều container/replica; chọn instance thứ `N`. | `docker compose port --index 2 web 80` |

Lệnh `port` **không** có nhiệm vụ: tạo container, publish thêm cổng, kiểm tra HTTP `200`, kiểm tra quyền truy cập firewall hay đo độ sẵn sàng của ứng dụng. Nó đọc thông tin port mapping của container mà Compose quản lý.

Nếu service chưa có container được tạo hoặc cổng yêu cầu chưa được publish, lệnh có thể không trả về mapping và/hoặc báo lỗi tùy phiên bản và trạng thái. **Không tự suy diễn rằng kết quả trống đồng nghĩa service chết:** có thể service vẫn hoạt động tốt nhưng chỉ phục vụ traffic nội bộ.

## 3. Lab: tra cứu cổng của Nginx và đối chiếu với API nội bộ

Ta dùng một stack nhỏ có hai service:

- `web`: Nginx nhận request từ host ở cổng publish và reverse proxy sang API.
- `api`: Python HTTP server phục vụ cổng 8000 **chỉ trong network Compose**.
- Hai service cùng network `appnet`, có healthcheck để kiểm tra readiness.
- `api` dùng named volume `api_data` để có thể ghi file thử và giữ lại khi tạo lại container.

Cấu trúc thư mục:

~~~text
port-check-lab/
├── compose.yaml
├── .env
└── nginx/
    └── default.conf
~~~

### 3.1. File `compose.yaml`

~~~yaml
name: port-check-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    expose:
      - "8000"
    networks:
      - appnet
    volumes:
      - api_data:/srv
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

  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

networks:
  appnet:

volumes:
  api_data:
~~~

Chọn file `.env`:

~~~dotenv
WEB_PORT=8080
~~~

Cấu hình trên có một port mapping từ host tới `web`. Service `api` chỉ có `expose: ["8000"]` để mô tả cổng nội bộ, **không khai báo `ports`**, nên nó không có host port do Compose publish.

### 3.2. File `nginx/default.conf`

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

`web` dùng `http://api:8000` qua mạng nội bộ; không dùng `localhost:8000` và không cần biết cổng host mà người dùng sẽ truy cập. Đây là lợi ích khi tách **cổng phía host** và **kết nối giữa service**.

Chuỗi `$host` trong file Nginx là biến của **Nginx**, không phải nội suy biến trong `compose.yaml`. Compose chỉ đọc đường dẫn bind mount trỏ tới file này; trong lab, Nginx đọc nội dung của file khi container khởi động.

### 3.3. Kiểm tra cấu hình dự kiến

Trước khi tạo container:

~~~bash
docker compose config -q
docker compose config
docker compose config --services
~~~

Kết quả `config` thường cho biết phần port của `web` đã được chuẩn hóa từ:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

sang đối tượng có các trường tương đương:

~~~yaml
ports:
  - mode: ingress
    target: 80
    published: "8080"
    host_ip: 127.0.0.1
    protocol: tcp
~~~

Đây chỉ là **trích đoạn minh họa**; thứ tự field và thuộc tính mặc định có thể khác theo phiên bản. `docker compose config` cho thấy **ý định sau nội suy**, chưa phải cổng đang có container chạy.

### 3.4. Khởi động và tra cứu cổng thực tế

Từ thư mục `port-check-lab/`:

~~~bash
docker compose up -d
docker compose ps -a
docker compose port web 80
docker compose port --protocol tcp web 80
~~~

Kết quả kỳ vọng cho `docker compose port web 80`:

~~~text
127.0.0.1:8080
~~~

Nếu đã đặt `WEB_PORT` khác 8080 trên shell hoặc dùng `--env-file` khác, output sẽ phản ánh mapping thực sự của container được tạo bằng invocation đó. Hãy dùng **cùng project name, danh sách `-f` và nguồn biến** trong các lệnh `config`, `up`, `ps` và `port`.

**Lưu ý:** `docker compose port` chỉ có ý nghĩa khi mapping đã được tạo; trước `up`, `config` là công cụ kiểm tra giá trị dự kiến.

### 3.5. Xác minh bằng HTTP thực tế

Tạo file thử trong named volume của `api`:

~~~bash
docker compose exec -T api sh -c \
  'printf "%s\n" "hello-from-api-through-web" > /srv/index.html'
~~~

Kiểm tra từ máy host:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
~~~

Kết quả mong đợi:

- `/healthz` trả HTTP `200` và body `ok` từ Nginx.
- `/` trả HTTP `200`, body chứa `hello-from-api-through-web` từ Python HTTP server qua reverse proxy.

Nếu `docker compose port web 80` trả một host port khác, hãy thay `8080` trong URL bằng port **vừa kiểm tra**. Trên Windows PowerShell, có thể dùng `curl.exe -i` để bảo đảm gọi chương trình curl thay vì alias.

Thử từ container `web`:

~~~bash
docker compose exec -T web wget -qO- http://api:8000/
~~~

Kết quả sẽ chứa `hello-from-api-through-web`. Lệnh này dùng **DNS tên service + container port**, không dùng published host port.

### 3.6. Thử `docker compose port` với service không publish cổng

Chạy:

~~~bash
docker compose port api 8000
~~~

Vì `api` chỉ khai báo `expose` và không có `ports`, **không có ánh xạ host port 8000** để báo. Tùy bản Compose, bạn có thể thấy kết quả trống hoặc lỗi không tìm thấy port mapping.

Trong khi đó, lệnh sau vẫn hoạt động khi cả hai service chung network:

~~~bash
docker compose exec -T web wget -qO- http://api:8000/
~~~

**Bài học:** Service có thể truy cập được từ **container khác cùng network** mà không có host port để `docker compose port` hiển thị.

## 4. Đối chiếu `config`, `port`, `ps`, `logs` và `curl`

Những lệnh này trả lời **các câu hỏi khác nhau**:

| Công cụ | Câu hỏi mà nó giải quyết | Nó không bảo đảm điều gì? |
|---|---|---|
| `docker compose config` | Compose đọc `ports` và biến môi trường thành mô hình như thế nào? | Chưa chắc Docker đã tạo mapping hoặc cổng host còn trống. |
| `docker compose port web 80` | Port 80 của container web được publish ra host IP/port nào? | Không chứng minh service có phản hồi HTTP đúng. |
| `docker compose ps -a` | Container thuộc project đang running, exited, healthy hay unhealthy? | Không chứng minh request nghiệp vụ hoàn chỉnh. |
| `docker compose logs web api` | Tiến trình và reverse proxy báo gì khi khởi động hoặc nhận request? | Một dòng log `OK` không bảo đảm cổng host thực sự truy cập được. |
| `curl -i http://127.0.0.1:8080/` | Từ host có nhận phản hồi HTTP qua mapping và proxy không? | Không tự chứng minh truy vấn DB/queue nghiệp vụ thành công. |
| `docker network inspect ...` | Các container đã gắn vào network nào? | Không tự kiểm tra app lắng nghe port phù hợp. |

Sơ đồ kiểm tra:

~~~mermaid
flowchart TD
    A["docker compose config<br/>Cổng cấu hình dự kiến"] --> B["docker compose up -d<br/>Tạo container và mapping"]
    B --> C["docker compose port web 80<br/>Host IP + host port thực tế"]
    C --> D["docker compose ps -a<br/>Trạng thái container"]
    D --> E["curl tới host IP:port<br/>Phản hồi HTTP thực tế"]
    E --> F["Nếu lỗi: logs, exec,<br/>network và app dependencies"]
~~~

Bạn nên dùng `port` **trước** khi hardcode URL test. Nếu Compose cấp cổng động, lấy kết quả thực tế trước rồi mới gửi request. Trong pipeline CI, việc `port` thành công mới là bước định tuyến; phải thêm test HTTP/TCP và kiểm tra mã thoát để biết ứng dụng đã sẵn sàng.

## 5. Static host port và dynamic host port

### 5.1. Cổng host cố định

Khai báo:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

Nghĩa là bạn **yêu cầu** Docker publish port container 80 tại host `127.0.0.1:8080`. Nếu địa chỉ/cổng này đang bị một tiến trình hoặc container khác chiếm, `docker compose up` có thể thất bại với thông báo dạng `port is already allocated` hoặc `bind: address already in use`.

`docker compose config -q` vẫn có thể PASS trước đó vì YAML hợp lệ. Đây là lỗi **runtime khi bind cổng**, không phải lỗi cú pháp Compose.

Lúc cần chạy hai bản test song song, đặt `WEB_PORT` khác nhau, ví dụ:

~~~bash
WEB_PORT=8081 docker compose -p port-check-alt up -d
WEB_PORT=8081 docker compose -p port-check-alt port web 80
~~~

Cú pháp gán biến trước lệnh là của Bash. Với PowerShell, dùng `$env:WEB_PORT = "8081"` trước khi chạy. `-p port-check-alt` tách tài nguyên theo project, còn `WEB_PORT=8081` tránh xung đột cổng trên cùng host.

**Lưu ý:** Với ví dụ hai project chung thư mục, thư mục bind mount chứa config Nginx có thể dùng chung theo thiết kế, nhưng named volume của mỗi project có tên riêng trừ khi bạn tự đặt tên cố định. Không dựa vào tên project mới để tránh xung đột **cổng host** nếu cả hai vẫn publish 8080.

### 5.2. Cổng host được Docker cấp động

Trong những bài kiểm thử song song hoặc nhiều replica, việc cố định port host đôi khi gây xung đột. Compose cho phép bỏ phần `published` để Docker chọn một cổng host đang khả dụng. Một ví dụ độc lập (không gộp với lab trước) trong file `compose.dynamic.yaml`:

~~~yaml
name: dynamic-port-lab

services:
  demo:
    image: nginx:1.27-alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Ở dạng `ports` dài:

- `target: 80` là cổng bên trong container.
- Không có `published` nên Docker có thể chọn một host port động.
- `host_ip: 127.0.0.1` giới hạn mapping ở loopback IPv4 khi driver/Engine hỗ trợ yêu cầu này.
- `protocol: tcp` chọn giao thức.

Thử nghiệm (từ thư mục có file `compose.dynamic.yaml`):

~~~bash
docker compose -f compose.dynamic.yaml up -d
docker compose -f compose.dynamic.yaml port demo 80
docker compose -f compose.dynamic.yaml ps
~~~

Ví dụ **minh họa** output:

~~~text
127.0.0.1:49160
~~~

**Số 49160 không phải giá trị bảo đảm**. Docker có thể chọn số khác ở mỗi lần tạo container; bản Compose/Engine và cấu hình host cũng ảnh hưởng tới hành vi. Vì vậy hãy đọc `docker compose port demo 80` thay vì dự đoán số cổng.

Có thể kiểm tra endpoint do lệnh trả về:

~~~bash
curl -i http://127.0.0.1:49160/
~~~

Nhưng **chỉ dùng port 49160 khi đó đúng là port được trả về trên máy của bạn**.

Dọn stack động:

~~~bash
docker compose -f compose.dynamic.yaml down
~~~

> Dạng rút gọn `ports: ["80"]` cũng yêu cầu publish cổng container 80 với host port được chọn tự động, nhưng thường không giới hạn host IP ở loopback. Chỉ dùng trong môi trường bạn đã hiểu và kiểm soát phạm vi truy cập. Nếu driver không hỗ trợ `host_ip` với cú pháp dài, hãy xử lý thông báo của Engine/Compose thay vì giả định port luôn được bind an toàn.

### Cổng động và tính tái tạo

Cổng host động không làm ứng dụng **không thể tái tạo** nếu script test biết cách khám phá nó. Quy trình hợp lý là:

1. `docker compose up -d` tạo container.
2. `docker compose port SERVICE TARGET_PORT` lấy endpoint thật.
3. Test dùng endpoint đó thay vì URL hardcode.
4. `docker compose down` dọn project sau khi test hoàn tất.

Dữ liệu nội bộ và kết nối giữa container vẫn nên dùng tên service và target port ổn định. Không cần truyền published host port vào API chỉ để API gọi database hoặc worker.

## 6. Một service có nhiều replica: dùng `--index`

Một service có thể được scale thành nhiều container. Khi đó mỗi container có thể có port mapping riêng, đặc biệt khi dùng **host port động**.

Tiếp tục ví dụ `compose.dynamic.yaml`:

~~~bash
docker compose -f compose.dynamic.yaml up -d --scale demo=2
docker compose -f compose.dynamic.yaml ps
docker compose -f compose.dynamic.yaml port --index 1 demo 80
docker compose -f compose.dynamic.yaml port --index 2 demo 80
~~~

Tùy phiên bản, tên container có dạng `dynamic-port-lab-demo-1` và `dynamic-port-lab-demo-2`. Hai lệnh `port --index` tra mapping của **instance tương ứng**; host port được cấp có thể khác nhau.

Điều cần hiểu:

- `--index 1` hoặc `--index 2` chọn container của service theo chỉ số replica mà Compose quản lý.
- **Không scale hai replica với cùng mapping host port cố định `127.0.0.1:8080:80`** trên cùng host: hai container không thể cùng bind một endpoint host giống nhau.
- Nếu muốn truy cập nhiều replica qua một URL ổn định, cần reverse proxy/load balancer ở phía trước; việc `port` liệt kê hai endpoint không tự tạo cơ chế cân bằng tải.
- Một số trường cấu hình như `container_name` có thể hạn chế scale; tránh dùng tên container cố định khi cần nhiều replica.

Dọn ví dụ khi xong:

~~~bash
docker compose -f compose.dynamic.yaml down
~~~

Trong stack thực tế, service `api` có thể scale mà không publish cổng ra host; proxy trên cùng network phải được cấu hình hợp lý để phân phối request tới các replica. `docker compose port api 8000` vẫn không có host mapping nếu API không khai báo `ports`.

## 7. Giao thức TCP, UDP và nhiều mapping

### 7.1. `PRIVATE_PORT` không đủ nếu có nhiều giao thức

Docker port mapping gồm **số cổng và giao thức**, không chỉ số cổng. Với HTTP thông thường, TCP là lựa chọn phù hợp:

~~~yaml
ports:
  - "127.0.0.1:8080:80/tcp"
~~~

Tra cứu:

~~~bash
docker compose port --protocol tcp web 80
~~~

Nếu một service DNS thực sự publish UDP ở cổng 53, bạn có thể tra cứu:

~~~bash
docker compose port --protocol udp dns 53
~~~

Ví dụ này là **tình huống giả định**: service `dns` chỉ tồn tại nếu bạn khai báo nó và có mapping UDP. Không áp dụng `curl http://...` để kiểm chứng một service chỉ phục vụ UDP; phải dùng client phù hợp với giao thức ứng dụng.

### 7.2. Một cổng container có thể được publish theo nhiều địa chỉ

Trong cấu hình nâng cao, có thể có nhiều binding cho cùng cổng/giao thức trên những host IP hoặc port khác nhau, hoặc một service nhiều replica. Hành vi hiển thị của `docker compose port` phụ thuộc phiên bản Compose và thông tin binding mà Docker cung cấp.

Nếu bạn cần kiểm kê **tất cả** binding thay vì chỉ endpoint được trả về trong một lệnh, kết hợp:

~~~bash
docker compose ps -a
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

Hoặc lấy container ID thật rồi chạy:

~~~bash
docker port CONTAINER_ID 80/tcp
~~~

Thay `CONTAINER_ID` bằng ID có thật từ `docker compose ps -q web` hoặc `docker ps`. Lệnh `docker port` là Docker Engine CLI cho một **container cụ thể**, trong khi `docker compose port` tra cứu theo **service và project Compose**.

### 7.3. IPv4 và IPv6

Với bind IPv6, output có thể sử dụng ký hiệu địa chỉ trong ngoặc vuông, ví dụ `[::]:8080`. Không thể chỉ dựa vào chuỗi `0.0.0.0` hoặc `[::]` mà khẳng định mọi máy trong mạng đều truy cập được: quyền truy cập thực tế còn phụ thuộc Docker Engine, Docker Desktop, firewall, routing và chính sách hệ điều hành.

Khi cần kiểm thử, dùng đúng host IP, giao thức và network path của đối tượng kiểm thử. Với `127.0.0.1`, bạn đang kiểm tra từ **chính host**; một máy khác không thể dùng địa chỉ loopback của chính nó để đến host của bạn.

## 8. `ports` khác `expose` và kết nối nội bộ giữa service

Đây là nguồn nhầm lẫn phổ biến khi dùng `docker compose port`.

| Khai báo | Cấp host port? | Service cùng network có thể truy cập? |
|---|---|---|
| `ports: ["127.0.0.1:8080:80"]` | Có: host `127.0.0.1:8080` → container `80`. | Có, nếu app lắng nghe trên địa chỉ thích hợp và network cho phép. |
| `ports: ["80"]` | Có: Docker chọn host port, thường không hạn chế loopback. | Có. |
| `expose: ["8000"]` | **Không.** | Có, nếu app thực sự lắng nghe ở cổng đó và hai container chung network. |
| Không khai báo `ports` hoặc `expose` | Không. | Vẫn có thể, nếu app lắng nghe và container chung network. |

`expose` chỉ mô tả cổng dùng bên trong môi trường container; nó không phải danh sách ACL bắt buộc. Ngay cả khi không `expose`, container A cùng network vẫn có thể gọi container B tại cổng mà B lắng nghe. Ngược lại, khai báo `expose: ["8000"]` không tự làm server khởi động hoặc mở cổng.

Trong lab:

~~~text
Host: 127.0.0.1:8080  --->  web:80
web (trên appnet)      --->  api:8000
~~~

Do đó:

- Chạy `docker compose port web 80` để biết endpoint truy cập từ **host**.
- Gọi `http://api:8000` từ `web` để kiểm tra kết nối **nội bộ**.
- Không gọi `http://localhost:8000` trong container `web` để đến `api`: `localhost` tại đó là **chính container web**.
- Không gọi `http://api:8000` trực tiếp từ host nếu host không có DNS/cấu hình mạng riêng hỗ trợ tên đó.

### Khi có nhiều network

Mỗi service cần tham gia những network phù hợp với luồng giao tiếp. Nếu `web` thuộc mạng `front`, `api` thuộc `front` và `back`, còn `db` chỉ thuộc `back`, web gọi API được nhưng không tự có đường trực tiếp đến DB. Việc publish một cổng của `web` ra host không tự nối tất cả các service vào cùng một network.

**Ranh giới quan trọng:** `ports` là cơ chế cho phép traffic tới container qua host; `networks` quyết định khả năng kết nối trực tiếp và phân giải tên trong nhóm container. Chúng có vai trò khác nhau, dù cùng ảnh hưởng truy cập.

## 9. Bảo mật khi publish cổng

### 9.1. Bind vào loopback thay vì mọi interface khi chỉ dùng trên máy cá nhân

So sánh:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

với:

~~~yaml
ports:
  - "8080:80"
~~~

Dòng đầu yêu cầu bind trên loopback IPv4 của host. Dòng sau không chỉ định host IP, nên Docker có thể publish trên các interface host theo cấu hình mặc định. `docker compose port web 80` cho biết host binding thực tế; hãy đối chiếu với yêu cầu an toàn của dự án.

**Cảnh báo:** `0.0.0.0:8080` nghĩa là socket được publish trên các địa chỉ host IPv4, **không phải** URL để nhập nguyên văn vào trình duyệt. Để truy cập, dùng địa chỉ cụ thể mà client có thể đi tới và chịu kiểm soát của firewall/routing.

Ngay cả port bind trên `127.0.0.1` cũng cần đánh giá mô hình mạng, phiên bản Docker Engine, nền tảng Docker Desktop và chính sách máy host. Đừng xem một host IP trong output là cam kết bảo mật tuyệt đối độc lập với cấu hình hệ thống.

### 9.2. Không publish database nếu không cần

Trong ứng dụng có MariaDB, PostgreSQL hoặc Redis, API/worker ở cùng network thường kết nối trực tiếp bằng tên service và container port. Không cần thêm `ports: ["3306:3306"]` chỉ để API kết nối MariaDB.

Nếu công cụ quản trị trên host cần truy cập DB trong môi trường dev, chỉ publish có kiểm soát (ví dụ bind loopback, xác thực mạnh, tài khoản ít quyền, thời gian sử dụng hữu hạn). Với CI, có thể chạy client kiểm thử trong network Compose để DB không phải lộ cổng ra host.

### 9.3. Port mapping không thay cho secrets và healthcheck

- `ports` không bảo vệ mật khẩu hoặc token. Dùng `secrets`/cơ chế runtime credential phù hợp với image.
- `docker compose port` trả endpoint host, không tự cho biết container `healthy`. Kiểm tra `docker compose ps` và request thật.
- Port publish thành công không nói gì về dữ liệu có được giữ trong named volume hay không. Muốn xác nhận dữ liệu bền vững cần kiểm thử ghi/đọc qua các lần tạo lại container.

## 10. Khi `docker compose port` không có kết quả như mong đợi

### 10.1. Đang ở sai project hoặc dùng khác bộ file `-f`

Compose xác định project theo tên project và các tùy chọn CLI. Nếu bạn đã chạy:

~~~bash
docker compose -p demo-a -f compose.yaml up -d
~~~

nhưng tra cứu:

~~~bash
docker compose port web 80
~~~

thì lệnh sau có thể đang nhắm **project khác**. Phải dùng nhất quán:

~~~bash
docker compose -p demo-a -f compose.yaml port web 80
~~~

Tương tự, `--env-file .env.test` ảnh hưởng giá trị nội suy trong các lần gọi Compose. Một container đang chạy không tự đổi port mapping chỉ vì bạn gọi `config` với `WEB_PORT` mới; cần `up` áp dụng mô hình mới và có thể tạo lại container.

### 10.2. Service không có container đang chạy

Nếu bạn mới có `compose.yaml` nhưng chưa `up`, lệnh `port` không có mapping runtime. Kiểm tra:

~~~bash
docker compose config -q
docker compose up -d
docker compose ps -a
docker compose port web 80
~~~

Nếu container `web` báo `Exited`, đọc `docker compose logs web`. Sai đường dẫn bind mount Nginx, lỗi config server hoặc executable hỏng có thể làm container không chạy đủ lâu để bạn truy cập HTTP.

### 10.3. Dùng nhầm host port làm đối số

Với:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

lệnh đúng là:

~~~bash
docker compose port web 80
~~~

không phải:

~~~bash
docker compose port web 8080
~~~

`PRIVATE_PORT` là cổng **trong container**. Số phía host chỉ xuất hiện trong **output**.

### 10.4. Service chỉ khai báo `expose`

`docker compose port api 8000` không tìm thấy host binding nếu API không có `ports`. Nhưng điều này không có nghĩa `api:8000` không truy cập được từ web; hãy thử:

~~~bash
docker compose exec -T web wget -qO- http://api:8000/
~~~

Khi thử thất bại, cần phân biệt thiếu network chung, DNS không phân giải được, tiến trình API chưa lắng nghe hoặc API tự trả lỗi. Đừng thêm `ports` ra host chỉ để sửa lỗi kết nối nội bộ nếu chính lỗi nằm ở network/ứng dụng.

### 10.5. Cổng được publish nhưng `curl` vẫn lỗi

`docker compose port web 80` có thể trả đúng `127.0.0.1:8080`, nhưng:

- Nginx không lắng nghe cổng 80 hoặc container đã dừng ngay sau đó.
- Request gửi bằng `https://` tới cổng chỉ phục vụ HTTP.
- Dùng `localhost` nhưng ứng dụng/host chọn IPv6 `::1` trong khi binding chỉ có IPv4 `127.0.0.1`.
- Nginx trả `502 Bad Gateway` do API không sẵn sàng hoặc DNS/upstream lỗi.
- Firewall, VPN hoặc khác biệt host/VM làm đường truy cập không giống giả định.
- Container có healthcheck `healthy` đơn giản nhưng endpoint nghiệp vụ khác vẫn lỗi.

Hãy dùng đúng `127.0.0.1`, đúng scheme và port từ `port`, rồi kiểm tra log và yêu cầu HTTP ở cả hai lớp.

### 10.6. `port` báo địa chỉ wildcard nhưng máy khác không truy cập được

Ví dụ output `0.0.0.0:8080` cho biết binding phía Docker; nó **không bảo đảm** máy khác có route tới host, được firewall cho qua hoặc dịch vụ đã sẵn sàng. Kiểm tra network host, interface có IP thật, firewall và client trên mạng được phép. Đừng tắt firewall chỉ để làm bài test thành công; thay vào đó xác định chính sách truy cập mong muốn.

## 11. Quy trình chẩn đoán có hệ thống

Khi người dùng báo “không vào được web”, thực hiện theo thứ tự:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose port web 80
docker compose logs --tail=100 web api
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
~~~

Trong đó, thay `8080` bằng port thực tế từ lệnh `port` nếu khác.

| Quan sát | Có thể kết luận | Bước tiếp theo |
|---|---|---|
| `config -q` lỗi | Cấu hình/biến/file Compose chưa hợp lệ. | Sửa YAML, interpolation và đường dẫn. |
| `config` đúng nhưng `up` lỗi bind | Host port cố định đã bị dùng hoặc không được phép bind. | Đổi host port, kiểm tra tiến trình chiếm cổng và chính sách host. |
| `port` không tìm thấy mapping của `web:80` | Sai service/target port/project; chưa có container; hoặc service không publish. | Xem `ps -a`, `config` và tham số invocation. |
| `port` có endpoint nhưng `ps` là `Exited` | Mapping từng được cấu hình, tiến trình không còn phục vụ. | Đọc `logs`, command, mount, cấu hình Nginx. |
| `curl /healthz` trả 200 nhưng `curl /` trả 502 | Nginx sẵn sàng, upstream API lỗi. | Thử `wget http://api:8000/` từ web, xem log API và DNS. |
| `curl /` từ host thất bại nhưng `wget api:8000` từ web OK | Kết nối nội bộ tốt; vấn đề ở web/proxy/host mapping. | Kiểm tra Nginx config, host IP, protocol, firewall. |
| `curl /` OK nhưng app nghiệp vụ lỗi | HTTP căn bản hoạt động, dependency/logic có thể lỗi. | Thử truy vấn DB/queue và end-to-end test. |
| Container `unhealthy` nhưng có port mapping | Port được publish không đồng nghĩa readiness. | Đọc healthcheck, logs, request thực tế và trạng thái dependency. |

~~~mermaid
flowchart TD
    Start["Không truy cập được service từ host"] --> Config["docker compose config<br/>Cổng dự kiến và đúng project"]
    Config --> PS["docker compose ps -a<br/>Container chạy chưa?"]
    PS --> Port["docker compose port SERVICE TARGET<br/>Endpoint host thực tế"]
    Port --> HasPort{"Có host binding?"}
    HasPort -->|Không| Scope["Kiểm tra ports vs expose,<br/>sai target, project, replica"]
    HasPort -->|Có| Curl["curl tới host IP:port"]
    Curl --> Response{"Có HTTP response?"}
    Response -->|Không| Host["Kiểm tra app listen, port, firewall,<br/>IPv4/IPv6 và logs"]
    Response -->|Có nhưng 502| Upstream["Kiểm tra DNS/network và API<br/>từ bên trong web"]
    Response -->|Có và đúng| Done["Tiếp tục kiểm thử nghiệp vụ,<br/>healthcheck và dữ liệu"]
~~~

**Mẹo:** `docker compose logs` có thể trả mã thoát 0 vì đọc log thành công dù nội dung có `ERROR`. Cần dựa vào mã phản hồi test và trạng thái runtime, không nhầm exit code của lệnh quan sát với kết quả nghiệp vụ.

## 12. Mở rộng sang kiểm thử tích hợp và CI

Một pipeline CI thường muốn tránh xung đột cổng khi nhiều job chạy trên cùng host. Có hai chiến lược:

| Chiến lược | Ưu điểm | Điều cần quản lý |
|---|---|---|
| Host port tĩnh nhưng khác nhau theo job | Dễ đọc URL; dễ thao tác bằng công cụ ngoài Compose. | Phải cấp số port không trùng và giới hạn host IP hợp lý. |
| Host port động | Giảm xung đột khi khởi tạo nhiều instance. | Script phải khám phá endpoint bằng `docker compose port` trước khi gọi HTTP. |

Dù dùng chiến lược nào, vẫn cần:

1. Dùng project name riêng cho mỗi phiên CI (`-p` hoặc biến tương đương), tránh các tài nguyên project chồng nhau.
2. Giữ cùng `-f`, `--env-file` và các biến áp dụng giữa `up`, `port`, `ps` và `down`.
3. Đợi service sẵn sàng bằng healthcheck/`up --wait` khi bản Compose hỗ trợ, thay vì chỉ đợi lệnh `up -d` trả 0.
4. Chạy phép thử thực tế qua host endpoint và/hoặc trong network Compose; không coi port đã publish là pass.
5. Ghi lại logs nếu thất bại nhưng lưu đúng exit code của test trước khi dọn dẹp.
6. Dùng `docker compose down` đúng project sau test. Không thêm `-v` nếu muốn giữ dữ liệu trong named volume.

Nếu mọi phép kiểm thử đều chạy từ **container test trong cùng network**, bạn có thể **không cần publish port API ra host**: container test gọi `http://api:8000` trực tiếp. Trong trường hợp đó, `docker compose port api 8000` không có mapping là hoàn toàn phù hợp với thiết kế.

## 13. Bài thực hành

### Bài A — Đọc đúng port được gán

Với file `compose.yaml` của lab ở phần 3:

~~~bash
docker compose config -q
docker compose up -d
docker compose port web 80
docker compose ps -a
~~~

**Tiêu chí đạt:** Giải thích được vì sao đối số phải là `80`, vì sao output chứa `127.0.0.1:8080` khi không có override và vì sao chỉ đọc `config` chưa xác nhận runtime mapping.

### Bài B — Phân biệt `ports` và `expose`

Chạy:

~~~bash
docker compose port api 8000
docker compose exec -T web wget -qO- http://api:8000/
~~~

**Tiêu chí đạt:** Lệnh `port` không có host binding của `api`, nhưng web vẫn truy cập API qua network. Giải thích vì sao không nên thêm `ports: ["8000:8000"]` cho API nếu không có nhu cầu host truy cập trực tiếp.

### Bài C — Đổi host port bằng biến môi trường

Đặt `WEB_PORT=8081` trong file `.env`, rồi chạy:

~~~bash
docker compose config
docker compose up -d
docker compose port web 80
curl -i http://127.0.0.1:8081/healthz
~~~

**Tiêu chí đạt:** Mapping thay đổi sang `127.0.0.1:8081`, target port Nginx vẫn 80, và HTTP hoạt động ở cổng mới. Nếu shell đã export `WEB_PORT` khác, hãy xử lý thứ tự ưu tiên trước khi kết luận file `.env` không có tác dụng.

### Bài D — Dùng port động

Tạo file `compose.dynamic.yaml` ở phần 5, chạy `up -d`, lấy endpoint bằng `port demo 80` và gửi HTTP tới port được trả về. Tạo lại container trong một lần chạy khác và quan sát port có thể khác. **Tiêu chí đạt:** Không viết kiểm thử phụ thuộc một con số port động được đoán trước.

### Bài E — Scale và dùng `--index`

Với project dynamic:

~~~bash
docker compose -f compose.dynamic.yaml up -d --scale demo=2
docker compose -f compose.dynamic.yaml port --index 1 demo 80
docker compose -f compose.dynamic.yaml port --index 2 demo 80
~~~

**Tiêu chí đạt:** Mỗi instance có thể có một host port riêng. Giải thích vì sao không thể bind đồng thời hai replica vào cùng `127.0.0.1:8080` và khi nào nên đặt reverse proxy phía trước.

### Bài F — Dò lỗi kết nối có phương pháp

Giả sử `docker compose port web 80` trả `127.0.0.1:8080` nhưng `curl /` trả `502`, còn `curl /healthz` trả `200`. Hãy nêu kế hoạch kiểm tra `docker compose ps -a`, `logs web api` và `docker compose exec -T web wget -qO- http://api:8000/` để khoanh vùng. **Tiêu chí đạt:** Phân biệt mapping host đúng với upstream API không hoạt động.

## Câu hỏi tự kiểm tra

1. Trong mapping `"127.0.0.1:8080:80"`, vì sao lệnh đúng là `docker compose port web 80` chứ không phải `docker compose port web 8080`?
2. `docker compose config`, `docker compose port` và `docker compose ps` khác nhau về nguồn thông tin và thời điểm quan sát thế nào?
3. Vì sao `api` có `expose: ["8000"]` vẫn không có host port cho `docker compose port api 8000`?
4. Khi publish port động, vì sao test phải tra cứu endpoint sau `up` thay vì hardcode?
5. `--index 2` dùng cho trường hợp nào, và tại sao port host cố định gây xung đột khi scale nhiều replica?
6. Nếu output là `0.0.0.0:8080`, bạn có thể chắc chắn mọi máy khác trên mạng đều truy cập được không? Vì sao?
7. Vì sao `curl /healthz` trả 200 chưa đủ để kết luận request qua reverse proxy tới API luôn thành công?
8. API và database trong cùng network có cần publish cổng database ra host để kết nối không?
9. `docker compose port` có thay thế kiểm tra TLS, xác thực, secret, readiness hoặc dữ liệu bền vững không?
10. Khi dùng `-p` hoặc `--env-file`, vì sao các lệnh `up`, `port` và `down` phải cùng tham chiếu đúng project?

**Ghi nhớ:** `docker compose port SERVICE PRIVATE_PORT` tra cứu **endpoint phía host đã thực sự được publish** cho một cổng container. Đối số `PRIVATE_PORT` luôn là cổng **bên trong** container; số port mà người dùng truy cập nằm trong **kết quả**. Kết hợp `config` để đọc ý định, `ps` để kiểm tra vòng đời, `port` để biết host mapping và `curl`/`logs`/`exec` để xác nhận kết nối thật. Không publish các service nội bộ ra host khi không cần, đặc biệt database và các dịch vụ chứa dữ liệu nhạy cảm.

