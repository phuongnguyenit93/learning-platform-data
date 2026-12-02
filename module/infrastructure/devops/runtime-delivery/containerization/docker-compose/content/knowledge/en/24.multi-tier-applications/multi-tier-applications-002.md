# Phân chia network cho dịch vụ công khai và dịch vụ nội bộ trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Ứng dụng nhiều tầng  
> **Bài học:** Phân chia network cho dịch vụ công khai và dịch vụ nội bộ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thiết kế một stack Docker Compose nhiều tầng theo luồng **client → reverse proxy → API → database**, với những service chỉ được nối vào network cần thiết.
2. Phân biệt **cổng công khai qua `ports`**, **cổng ứng dụng lắng nghe bên trong container**, **`expose`** và **quyền truy cập giữa các container cùng network**.
3. Khai báo các network `edge`, `app_net` và `data_net`; biết khi nào đặt `internal: true` và hiểu giới hạn của nó.
4. Giải thích Docker DNS có phạm vi theo network, vì sao một container chỉ ở `edge` không tự phân giải `db`, và vì sao container nối nhiều network có thể liên lạc với service ở từng network đó.
5. Phân biệt **phân tách topology** với **tường lửa, chính sách network, xác thực, TLS và phân quyền**; tránh kết luận một network nội bộ đương nhiên là vùng bảo mật tuyệt đối.
6. Dựng lab chạy được gồm Nginx reverse proxy, Python HTTP API, PostgreSQL, secret, named volume, healthcheck và các probe service nằm trên network riêng.
7. Kiểm chứng đường đi **được phép** và **không được phép** bằng Docker DNS, HTTP, TCP, `docker compose config` và `docker network inspect`.
8. Điều tra các lỗi thường gặp: host port không mở, service name không phân giải, API kết nối DB sai network, bind `127.0.0.1` bên trong container, healthcheck sai hoặc một service bị nối vào quá nhiều network.
9. Áp dụng thiết kế vào dev/test/CI: project name riêng, probe dùng một lần, không publish database ra host, giữ dữ liệu bằng volume và dọn môi trường an toàn.

## 1. Bài toán: Không phải container nào cũng nên nhìn thấy mọi tầng

Một ứng dụng Compose đơn giản đôi khi khai báo tất cả service trong cùng một network mặc định:

~~~yaml
services:
  gateway:
    image: nginx:1.27-alpine

  api:
    image: python:3.12-alpine

  db:
    image: postgres:17-alpine
~~~

Nếu không chỉ định network, Compose thường đặt các service vào một **network mặc định của project**. Khi đó gateway, API và database đều là các peer cùng network. Một container ở gateway có thể có đường kết nối TCP trực tiếp tới database nếu DB lắng nghe và không có chính sách khác ngăn cản.

Điều đó có thể chưa gây lỗi trong một lab nhỏ, nhưng **không thể hiện rõ kiến trúc nhiều tầng**: thành phần tiếp xúc với request từ người dùng không nhất thiết cần kết nối trực tiếp tới data plane.

### Mục tiêu của phân tách

- Reverse proxy nhận HTTP từ người dùng.
- API nhận request từ reverse proxy và sử dụng database.
- Database chỉ giao tiếp với các service thuộc tầng dữ liệu theo thiết kế.
- Các công cụ kiểm thử/chẩn đoán chỉ được nối vào network cần kiểm tra.
- Host chỉ publish cổng thực sự cần thiết; PostgreSQL không có host port trong cấu hình mặc định.

Đối với module `DEVOPS_DOCKER_COMPOSE`, việc khai báo **service, network, volume, biến môi trường, secret và healthcheck** phải phối hợp thành một stack có thể dựng lại và chẩn đoán được, chứ không chỉ tách network trên giấy.

### Mô hình ba tầng đề xuất

~~~mermaid
flowchart LR
    USER["Client / host"] -->|"HTTP tới published port"| PROXY["proxy<br/>Nginx"]
    PROXY -->|"HTTP: api:8000"| API["api<br/>Python"]
    API -->|"TCP: db:5432"| DB["db<br/>PostgreSQL"]
    PGDATA[("pg_data<br/>named volume")] --- DB
    SECRET["db_password<br/>Compose secret"] --> DB
~~~

Các đường kết nối được thiết kế theo nhu cầu **ứng dụng thực tế**, không phải chỉ theo việc hai container cùng chạy trên một máy.

## 2. Tách ba khái niệm thường bị nhầm: listener, network và host port

### 2.1. Ứng dụng phải lắng nghe đúng interface bên trong container

API trong container thường cần lắng nghe:

~~~python
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

`0.0.0.0` tại đây là **mọi interface IPv4 bên trong network namespace của container**, không phải lệnh publish cổng 8000 ra host.

Nếu ứng dụng chỉ bind:

~~~python
ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
~~~

nó chỉ nhận kết nối qua loopback **của chính container đó**. Reverse proxy ở container khác sẽ không thể kết nối qua IP Docker network của API, dù chúng đã cùng network.

### 2.2. Network xác định tập các peer có đường kết nối trực tiếp

Compose network do Docker Engine quản lý. Những service cùng user-defined network có thể dùng Docker DNS để gọi nhau theo **service name/alias**, ví dụ:

~~~text
proxy → api:8000
api   → db:5432
~~~

Một service không được gắn vào network chứa DB thường **không được Docker DNS cấp bản ghi service `db` trong phạm vi network của nó**.

Điều này giới hạn reachability trực tiếp, nhưng **không tương đương** chính sách firewall deny-by-default theo từng cặp service bên trong một network.

### 2.3. `ports` publish cổng tới host

Ví dụ:

~~~yaml
services:
  proxy:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

Đọc từ trái sang phải:

| Thành phần | Ý nghĩa |
| --- | --- |
| `127.0.0.1` | Host IP được yêu cầu bind cho published port |
| `8088` | Port trên host |
| `80` | Port trong container `proxy` |

Trên máy local, người dùng mở `http://127.0.0.1:8088`, không cần biết tên network `edge` hay IP container.

Đây là cách bài lab mô phỏng **đường vào công khai của ứng dụng** mà vẫn giới hạn published port vào host loopback. Ở production, nếu cần client từ Internet, phải có thiết kế TLS, ingress/reverse proxy, firewall, authentication và phương án publish cụ thể; không chỉ thay bừa host IP thành `0.0.0.0`.

### 2.4. `expose` không cấp hoặc cấm truy cập

~~~yaml
services:
  api:
    expose:
      - "8000"
~~~

`expose` mô tả cổng dự kiến mở cho kết nối giữa các container. Nó **không publish cổng ra host**, cũng **không phải ACL/tường lửa** giới hạn container nào được truy cập.

Nếu API đang lắng nghe `0.0.0.0:8000` và hai container cùng network, container kia thường vẫn có thể kết nối dù không khai báo `expose`.

### Bảng đối chiếu nhanh

| Tính năng | Giải quyết câu hỏi | Có thay tường lửa không? |
| --- | --- | --- |
| App bind `0.0.0.0` / `127.0.0.1` | Tiến trình nhận kết nối trên interface nào **trong container**? | Không |
| `networks` | Container tham gia nhóm mạng nào? | Không phải policy chi tiết theo service |
| `ports` | Cổng nào được publish từ container ra host? | Không; có thể tạo đường truy cập mới |
| `expose` | Metadata về cổng container dự kiến sử dụng | Không |
| `internal: true` | Một network được cấu hình để hạn chế kết nối ra/vào ngoài phạm vi network theo cơ chế Engine | Không phải ranh giới bảo mật tuyệt đối |
| App auth/TLS | Ai được dùng API/DB và dữ liệu được bảo vệ thế nào? | Bổ sung lớp bảo vệ ở tầng ứng dụng/giao thức |

## 3. Ba network cho ba vùng: `edge`, `app_net`, `data_net`

Ta sẽ dùng:

~~~yaml
networks:
  edge: {}
  app_net:
    internal: true
  data_net:
    internal: true
~~~

### 3.1. `edge`: nơi có gateway nhận kết nối host

Service `proxy` được nối vào `edge` và `app_net`. `edge` là một user-defined Docker network thông thường, **không phải tự động là public Internet** chỉ vì tên gọi.

Nó có trách nhiệm làm phần mạng cho container gateway, có thể phục vụ thêm một edge probe trong lab. Khả năng client trên host kết nối gateway là nhờ `ports` của proxy.

### 3.2. `app_net`: đường nối giữa proxy và API

~~~yaml
services:
  proxy:
    networks:
      - edge
      - app_net

  api:
    networks:
      - app_net
      - data_net
~~~

Proxy và API cùng `app_net`, nên proxy gọi `http://api:8000`. Database không tham gia `app_net`, nên proxy không có đường DNS/service trực tiếp từ app_net tới `db`.

### 3.3. `data_net`: đường nối giữa API và PostgreSQL

~~~yaml
services:
  api:
    networks:
      - app_net
      - data_net

  db:
    networks:
      - data_net
~~~

API và DB cùng `data_net`. API gọi `db:5432`. Proxy **không** có `data_net`, vì vậy không cần và không nên gọi database trực tiếp.

### 3.4. Quy tắc network attachment

| Service | `edge` | `app_net` | `data_net` |
| --- | :---: | :---: | :---: |
| `proxy` | ✓ | ✓ | — |
| `api` | — | ✓ | ✓ |
| `db` | — | — | ✓ |
| `edge-probe` *(profile probe)* | ✓ | — | — |
| `app-probe` *(profile probe)* | — | ✓ | — |
| `data-probe` *(profile probe)* | — | — | ✓ |

Mỗi service production chỉ tham gia **những network cần thiết**. Những service probe được giữ trong một profile tùy chọn, không chạy trong `docker compose up -d` mặc định.

### 3.5. Đường đi không được đồng nhất với một chiều

Network Docker bridge thông thường là **mạng peer-to-peer giữa các container gắn cùng network**, không tự tạo quy tắc “proxy chỉ được gọi API, không được gọi ngược lại”.

Ví dụ:

- `proxy` và `api` đều thuộc `app_net` → về topology, cả hai có đường kết nối trực tiếp với nhau nếu có listener và không bị chính sách khác ngăn.
- `api` và `db` đều thuộc `data_net` → DB có đường TCP tới API nếu API đang lắng nghe trên interface thích hợp; đó **không có nghĩa** DB được phép gọi một endpoint bảo mật của API khi ứng dụng đã kiểm tra auth.
- `edge-probe` không thuộc `app_net` → không tự có Docker DNS alias `api` trong phạm vi network của edge probe.

**Phân tách network làm giảm tập peer nhìn thấy nhau trực tiếp; nó không tự quy định hướng gọi hoặc quyền nghiệp vụ.**

## 4. `internal: true` là gì và không phải là gì?

### 4.1. Mục đích

~~~yaml
networks:
  data_net:
    internal: true
~~~

Với Docker Engine và network driver hỗ trợ tính năng này, `internal: true` tạo network có mức cô lập với các đường kết nối bên ngoài network theo ngữ nghĩa của Engine/driver. Điều đó hữu ích khi DB và service dữ liệu chỉ cần giao tiếp nội bộ.

Trong lab:

- `app_net` và `data_net` được đặt `internal: true`.
- `api` chỉ nối hai network **internal**, nên không được thiết kế có đường egress Internet trực tiếp.
- `db` chỉ ở `data_net`, không cần host port hoặc egress ngoài.
- `proxy` có `edge` (network thông thường) để đảm nhận đường vào từ host, và `app_net` để gọi API.

### 4.2. Không thể suy ra “mọi container thuộc internal network đều không ra Internet”

Một container có thể được gắn **nhiều network**. Nếu nó vừa nối `data_net` internal, vừa nối một network khác có đường egress, traffic của container có thể đi qua **network còn lại**.

Trong lab, `proxy` vừa thuộc `edge` vừa thuộc `app_net`. Nói “proxy ở internal network nên không thể ra ngoài” là không chính xác: proxy còn có `edge`.

Ngược lại, `db` chỉ có `data_net` internal nên không được thiết kế cần egress Internet. Nếu DB phải tải dữ liệu từ một nguồn ngoài, cần một quy trình được thiết kế riêng thay vì mở tùy tiện network.

### 4.3. Không tự có firewall giữa các service cùng internal network

Giả sử `api` và `db` đều ở `data_net`. Dù mạng `data_net` có `internal: true`, một peer thứ ba cũng được gắn vào network này vẫn có thể thử kết nối đến cổng DB.

Vì vậy:

- Không đưa service không tin cậy vào `data_net`.
- PostgreSQL vẫn cần password, role và chính sách `pg_hba.conf` phù hợp.
- API vẫn cần authentication/authorization; TLS theo yêu cầu threat model.
- Các yêu cầu cô lập mạnh hơn có thể cần firewall rules, chính sách egress, network policies của nền tảng triển khai, phân tách host hoặc hạ tầng riêng.

### 4.4. Không biến network thành cơ chế lưu trữ hoặc secret

`internal: true` không giữ dữ liệu qua recreate, không làm mật khẩu “an toàn” nếu ai đó có quyền đọc secret, và không ngăn một ứng dụng bị xâm nhập gửi dữ liệu ra ngoài thông qua service khác mà nó vẫn có thể gọi.

Một thành phần nằm trên hai network có thể hoạt động như **gateway ở tầng ứng dụng**. Trong lab, API cố ý làm cầu nối nghiệp vụ giữa HTTP phía trước và database phía sau. Đây là kiến trúc đúng, nhưng yêu cầu API kiểm soát dữ liệu/đầu vào nghiêm túc.

## 5. Container nối nhiều network: kết nối được nhưng không phải router tự động

Để proxy chuyển HTTP vào API, proxy cần đường kết nối tới `api`. Để API sử dụng PostgreSQL, API cần đường kết nối tới `db`.

~~~mermaid
flowchart TD
    HOST["Host / client"] -->|"127.0.0.1:8088"| G["proxy"]
    subgraph E["edge network"]
      G
      EP["edge-probe"]
    end
    subgraph APP["app_net (internal)"]
      AP["app-probe"]
      API["api"]
    end
    subgraph DATA["data_net (internal)"]
      DP["data-probe"]
      DB["db"]
    end
    G -->|"HTTP qua app_net"| API
    API -->|"TCP qua data_net"| DB
~~~

Sơ đồ minh họa sự tham gia nhiều network; các nút `proxy` và `api` được vẽ ở vùng chính theo vai trò, không có ý nghĩa chúng chỉ có một network.

### 5.1. Cơ chế đúng

- `proxy` dùng **HTTP reverse proxy** để nhận request trên cổng 80 rồi chủ động gửi request mới tới `api:8000`.
- `api` dùng **TCP client/driver** để mở kết nối mới tới `db:5432`.
- Đây là các quyết định ở tầng ứng dụng.

### 5.2. Điều không được giả định

Chỉ gắn `api` vào hai network **không mặc định biến nó thành một router IP** chuyển mọi packet tùy ý giữa `app_net` và `data_net`. Không nên giả định edge probe có thể ping thẳng database qua container API chỉ vì API đa mạng.

Ngược lại, **nếu chính ứng dụng API có một endpoint proxy tùy ý hoặc lỗ hổng SSRF**, nó có thể truy cập tài nguyên trong `data_net` thay cho request phía trước. Network topology không chặn rủi ro logic đó.

### 5.3. Tránh mở rộng network vì “đỡ lỗi DNS”

Nếu Nginx không gọi được `db` và một người đề xuất:

~~~yaml
services:
  proxy:
    networks:
      - edge
      - app_net
      - data_net
~~~

đó thường là **điều chỉnh sai mục tiêu**. Gateway không cần quyền kết nối trực tiếp vào database. Hãy kiểm tra vì sao gateway lại cố gọi DB và sửa service graph/application route, thay vì cho mọi tầng cùng network để tránh phải debug.

## 6. DNS trong Compose: service name có phạm vi network

Trên user-defined network, Docker cung cấp DNS tích hợp cho service/container có alias phù hợp. Tên `api` có thể được phân giải từ `proxy` do hai bên cùng `app_net`. Tên `db` có thể được phân giải từ `api` do cùng `data_net`.

### 6.1. Những hostname nào phù hợp?

| Container nguồn | Đích mong muốn | Hostname / cổng | Kỳ vọng theo topology |
| --- | --- | --- | --- |
| `proxy` | `api` | `api:8000` | Kết nối được qua `app_net` |
| `api` | `db` | `db:5432` | Kết nối được qua `data_net` |
| `edge-probe` | `proxy` | `proxy:80` | Kết nối được qua `edge` |
| `edge-probe` | `api` | `api:8000` | Không có đường service-DNS trực tiếp qua `edge` |
| `edge-probe` | `db` | `db:5432` | Không có đường service-DNS trực tiếp |
| `app-probe` | `api` | `api:8000` | Kết nối được |
| `app-probe` | `db` | `db:5432` | Không có đường service-DNS trực tiếp |
| `data-probe` | `db` | `db:5432` | Kết nối được |
| `data-probe` | `api` | `api:8000` | **Kết nối được**, vì API cũng thuộc data_net |
| `data-probe` | `proxy` | `proxy:80` | Không có đường service-DNS trực tiếp |

**Điểm dễ bị bỏ qua:** `data-probe` gọi được API là kết quả đúng của việc API đa mạng. Đừng thiết kế bài test giả định API “chỉ nghe phía frontend” nếu nó đang bind `0.0.0.0` trên cả hai network.

### 6.2. `localhost` trong mỗi container có nghĩa khác nhau

Trong `api`:

~~~text
127.0.0.1:8000 → API của chính container api
127.0.0.1:5432 → Không tự là PostgreSQL container db
db:5432        → PostgreSQL qua Docker network
~~~

Trong `proxy`:

~~~text
127.0.0.1:80   → Nginx trong container proxy
api:8000       → Python API container qua app_net
~~~

Trên **host**:

~~~text
127.0.0.1:8088 → Published port của proxy
~~~

Không dùng host port `8088` cho `proxy → api`. Hai container cùng network cần gọi **cổng container 8000**, không phải host published port.

### 6.3. Kết quả DNS thất bại cần được diễn giải cẩn thận

Khi một service name không tồn tại trong các network mà container tham gia, Docker DNS thường không cung cấp bản ghi nội bộ tương ứng. Tuy nhiên một hostname ngắn cũng có thể được gửi đến resolver bên ngoài, search domain hoặc hạ tầng DNS đặc biệt tùy môi trường.

Do đó:

- Lỗi phân giải `db` từ edge probe là bằng chứng có ích về network scope trong lab.
- Nhưng nếu cái tên tình cờ phân giải thành một địa chỉ khác, **đừng coi đó là Docker đã nối hai network**.
- Đối chiếu thêm `docker network inspect`, IP/alias và thử TCP/HTTP tới **đúng service** với response đặc trưng.
- Không dựa vào việc DNS lookup thất bại như chính sách bảo mật duy nhất.

## 7. Thực hành: Stack Nginx → Python API → PostgreSQL

Bài lab chạy trên Docker Engine hỗ trợ Linux containers hoặc Docker Desktop Linux containers có Compose plugin. Cấu hình cố ý:

- Chỉ `proxy` publish một host port, và bind loopback cho lab local.
- `api` không có `ports`, chỉ nhận HTTP trực tiếp từ các peer cùng network.
- `db` không publish cổng 5432 ra host.
- `app_net` và `data_net` có `internal: true`.
- `db` có named volume, secret và healthcheck; API có healthcheck phụ thuộc TCP reachability tới DB.
- Ba probe được đặt trong profile `probe`, chạy một lần để quan sát DNS/HTTP/TCP theo từng network.

### 7.1. Cấu trúc thư mục

~~~text
multi-tier-network-lab/
├── compose.yaml
├── .gitignore
├── nginx/
│   └── default.conf
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Tạo thư mục trên Bash/Zsh:

~~~bash
mkdir -p multi-tier-network-lab/{nginx,api,secrets}
cd multi-tier-network-lab
printf '%s' 'local-lab-password-only' > secrets/db_password.txt
~~~

Trên PowerShell:

~~~powershell
New-Item -ItemType Directory -Force multi-tier-network-lab\nginx | Out-Null
New-Item -ItemType Directory -Force multi-tier-network-lab\api | Out-Null
New-Item -ItemType Directory -Force multi-tier-network-lab\secrets | Out-Null
Set-Location multi-tier-network-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-lab-password-only',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Tệp `.gitignore`:

~~~gitignore
secrets/
.env
~~~

Mật khẩu chỉ dành cho lab. Không commit secret thật, không đưa mật khẩu vào Dockerfile/command line hoặc logs. Trong môi trường thật cần secret store/permission/rotation phù hợp.

### 7.2. File `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`EXPOSE 8000` không publish cổng ra host. Python chạy bằng user số không phải root; ứng dụng chỉ đọc code, không ghi dữ liệu nghiệp vụ vào lớp ghi container.

Tệp `api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__/
*.pyc
secrets/
~~~

### 7.3. File `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def db_tcp_reachable() -> bool:
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status = 200
            payload = {"service": "api", "live": True}
        elif self.path == "/ready":
            db_ok = db_tcp_reachable()
            status = 200 if db_ok else 503
            payload = {
                "service": "api",
                "ready": db_ok,
                "dbTcpReachable": db_ok,
            }
        elif self.path == "/":
            status = 200
            payload = {
                "service": "api",
                "tiers": ["edge", "app_net", "data_net"],
            }
        else:
            status = 404
            payload = {"error": "not found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"API listening at 0.0.0.0:8000; DB host={DB_HOST}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Trong code:

- `/live` trả 200 nếu tiến trình HTTP server còn trả lời.
- `/ready` thử **TCP tới `db:5432`**. Nó giúp minh họa đường app → data, không chứng minh PostgreSQL authentication hoặc SQL query thành công.
- `/` trả JSON nhận diện API, hữu ích để biết Nginx đang proxy tới đúng service.
- API bind `0.0.0.0` **bên trong container**.
- Không có password DB trong image/biến môi trường API, vì lab chỉ kiểm tra TCP reachability. Ứng dụng SQL thật cần credential theo cơ chế được quản lý và driver phù hợp.

### 7.4. File `nginx/default.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    # Docker embedded DNS; resolve lại khi container API được recreate.
    resolver 127.0.0.11 valid=5s ipv6=off;

    location / {
        set $api_backend "api:8000";
        proxy_pass http://$api_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Điểm cần hiểu:

- Nginx lắng nghe trên cổng **80 trong container proxy**.
- `api:8000` là tên service và container port trên `app_net`.
- `resolver 127.0.0.11` sử dụng DNS tích hợp của Docker Engine trong network user-defined. Dùng biến trong `proxy_pass` giúp Nginx phân giải động lại tên upstream thay vì chỉ dựa vào IP phân giải lúc Nginx khởi động.
- `$api_backend`, `$host` và `$proxy_add_x_forwarded_for` ở đây là **biến cấu hình Nginx**. Chúng nằm trong **file được bind mount**, không phải biến Compose trong YAML.
- File được mount read-only; container proxy không cần sửa cấu hình từ bên trong.

Giá trị `valid=5s` là thiết lập minh họa cache DNS ngắn cho môi trường test. Với production, cần kiểm tra timeout, keepalive, retry upstream, TLS và hành vi reload theo đặc tính Nginx/image/traffic thật.

### 7.5. File `compose.yaml` đầy đủ

~~~yaml
name: multi_tier_net_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: multi-tier-api:dev
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - app_net
      - data_net
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  proxy:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8088}:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    networks:
      - edge
      - app_net
    depends_on:
      api:
        condition: service_healthy

  edge-probe:
    profiles: ["probe"]
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - edge

  app-probe:
    profiles: ["probe"]
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - app_net

  data-probe:
    profiles: ["probe"]
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - data_net

networks:
  edge: {}
  app_net:
    internal: true
  data_net:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 7.6. Đọc cấu hình theo từng tầng

| Service | Vai trò | Network | Host port | Dữ liệu/secret |
| --- | --- | --- | --- | --- |
| `proxy` | Ingress HTTP | `edge` + `app_net` | `127.0.0.1:8088:80` | Bind file Nginx read-only |
| `api` | Business/API tier | `app_net` + `data_net` | **Không có** | Không nhận secret DB trong demo TCP |
| `db` | Data tier | Chỉ `data_net` | **Không có** | `pg_data` + `db_password` |
| `edge-probe` | Probe cạnh proxy | Chỉ `edge` | Không | Không |
| `app-probe` | Probe cạnh API | Chỉ `app_net` | Không | Không |
| `data-probe` | Probe cạnh DB | Chỉ `data_net` | Không | Không |

Các probe có profile `probe` nên không được chạy trong lần `docker compose up -d` thông thường. Khi gọi `run --rm` cho một probe, nó tạo container một lần và xóa sau khi hoàn thành; project network vẫn được dùng lại.

### 7.7. Bốn quyết định bảo mật trong file

1. **Chỉ gateway có `ports`**. Cả API và database không publish cổng trực tiếp ra host.
2. **Database không gắn `edge` hay `app_net`**. Điều này giảm tập peer có đường network trực tiếp tới PostgreSQL.
3. **API chỉ nối vào mạng thực sự dùng**. Nó cần app và data, không cần edge.
4. **Secret DB chỉ cấp cho `db`**. Probe và proxy không được mount secret; một công cụ cần đọc SQL thực sự sẽ phải có cơ chế cấp credential riêng với quyền nhỏ nhất.

Đây mới là **mức bảo vệ cơ bản theo thiết kế**. Khi triển khai ứng dụng Internet thật, còn cần TLS, auth, hardening, firewall/ingress policy, secret lifecycle, logging và backup.

## 8. Khởi động lab và xem Compose model

### 8.1. Kiểm tra môi trường

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config
~~~

Lệnh `config --quiet` giúp xác nhận YAML và các tham chiếu được Compose xử lý. `config` cho biết model cuối sau interpolation, ví dụ `WEB_PORT`.

**Không in toàn bộ cấu hình vào CI log công khai** nếu project thật có môi trường chứa secret. Ở lab này secret là file nguồn, nhưng vẫn cần quy tắc an toàn khi chuyển sang môi trường thật.

### 8.2. Build API và chạy stack lõi

~~~bash
docker compose build api
docker compose up -d
docker compose ps
~~~

Ba service chính là `db`, `api` và `proxy`. Profile `probe` chưa được bật, nên các probe không được khởi động bởi lệnh `up -d`.

Dùng logs để xem startup và readiness:

~~~bash
docker compose logs --timestamps --tail=50 db
docker compose logs --timestamps --tail=50 api
docker compose logs --timestamps --tail=50 proxy
~~~

Đợi `db` và `api` healthy. Với Compose plugin hỗ trợ:

~~~bash
docker compose up -d --wait
~~~

Nếu plugin không hỗ trợ `--wait`, dùng `ps` và một vòng kiểm tra có deadline. Không coi `up -d` trả về thành công là chứng cứ DB/API đã sẵn sàng.

### 8.3. Gọi API từ host qua gateway

Bash/Zsh:

~~~bash
curl -fsS http://127.0.0.1:8088/
curl -fsS http://127.0.0.1:8088/live
curl -fsS http://127.0.0.1:8088/ready
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/
Invoke-RestMethod http://127.0.0.1:8088/live
Invoke-RestMethod http://127.0.0.1:8088/ready
~~~

Ví dụ response của `/`:

~~~json
{"service": "api", "tiers": ["edge", "app_net", "data_net"]}
~~~

Response minh họa của `/ready` khi DB nghe TCP:

~~~json
{"service": "api", "ready": true, "dbTcpReachable": true}
~~~

Nếu `WEB_PORT` được override trong shell hoặc `.env`, dùng giá trị host port tương ứng. Không dùng `localhost:8000` trên host vì API không có `ports`.

### 8.4. Có thể nhìn thấy API trực tiếp từ host không?

Trong lab, API không publish port. Lệnh:

~~~bash
curl -i http://127.0.0.1:8000/
~~~

**Không được kỳ vọng** gọi được API qua Docker Compose, trừ khi host đang có một ứng dụng khác nghe cổng 8000 hoặc bạn đã cấu hình đường truy cập riêng. Nếu bất ngờ nhận HTTP 200, đừng kết luận API bị expose: kiểm tra tiến trình/port thực tế trên host và model Compose.

Đường duy nhất được bài lab chủ động publish là `127.0.0.1:8088 → proxy:80`.

## 9. Kiểm chứng DNS và TCP từ ba vùng network

Các lệnh sau giả định stack lõi đã chạy và healthy. Ta **không bật toàn bộ profile probe bằng `up -d`**; thay vào đó gọi từng probe một lần bằng:

~~~bash
docker compose --profile probe run --rm --no-deps edge-probe ...
~~~

Tùy CLI, chỉ định trực tiếp tên service có profile có thể kích hoạt service đó mà không phải bật cả profile; tuy nhiên dùng `--profile probe` tường minh giúp runbook dễ đọc.

`--no-deps` hợp lý ở đây vì proxy/API/DB đã được khởi động, không cần tự động start dependency trong lúc điều tra. `--rm` dọn probe container khi kết thúc.

### 9.1. Edge probe → proxy: thành công

~~~bash
docker compose --profile probe run --rm --no-deps edge-probe python -c "import urllib.request; print(urllib.request.urlopen('http://proxy:80/live', timeout=5).read().decode())"
~~~

Kỳ vọng JSON từ API qua Nginx:

~~~json
{"service": "api", "live": true}
~~~

Điều đó chứng minh chuỗi:

~~~text
edge-probe → proxy:80 → api:8000
~~~

Edge probe **không cần** nằm trong `app_net` hoặc `data_net`; proxy chủ động làm trung gian HTTP theo thiết kế.

### 9.2. Edge probe → API/DB trực tiếp: không có Docker service path

Thử phân giải `api`:

~~~bash
docker compose --profile probe run --rm --no-deps edge-probe python -c "import socket; print(socket.gethostbyname('api'))"
~~~

Thử phân giải `db`:

~~~bash
docker compose --profile probe run --rm --no-deps edge-probe python -c "import socket; print(socket.gethostbyname('db'))"
~~~

Trong lab thông thường, cả hai phép thử **thất bại DNS** vì edge probe chỉ thuộc `edge`, còn `api`/`db` không gắn network đó.

**Các lệnh lỗi ở đây là kết quả mong đợi của bài kiểm tra âm tính**, không phải lý do để chạy `docker compose down`. Nếu tên ngắn `api`/`db` bị DNS ngoài resolve bất ngờ, hãy đối chiếu IP, Docker network inspect và kết quả HTTP/TCP đến service thật trước khi kết luận.

### 9.3. App probe → API: thành công

~~~bash
docker compose --profile probe run --rm --no-deps app-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/ready', timeout=5).read().decode())"
~~~

Kỳ vọng:

~~~json
{"service": "api", "ready": true, "dbTcpReachable": true}
~~~

App probe chỉ cần `app_net` để gọi API. Việc API từ bên trong kiểm tra DB không làm app probe tự có quyền truy cập DB.

### 9.4. App probe → DB trực tiếp: không được gắn data network

~~~bash
docker compose --profile probe run --rm --no-deps app-probe python -c "import socket; print(socket.gethostbyname('db'))"
~~~

Thông thường lệnh thất bại DNS theo service scope. Đừng “sửa” bằng cách thêm `data_net` cho app probe nếu mục tiêu của probe là chứng minh tầng ứng dụng **không có đường DB trực tiếp**.

Nếu bạn cần chạy SQL integration test thật, hãy thiết kế **một test client có quyền dữ liệu thích hợp** đặt trên `data_net`, thay vì mở toàn bộ `app_net`.

### 9.5. Data probe → DB: thành công ở tầng TCP

~~~bash
docker compose --profile probe run --rm --no-deps data-probe python -c "import socket; s=socket.create_connection(('db', 5432), timeout=3); print('DB TCP OK'); s.close()"
~~~

Kỳ vọng:

~~~text
DB TCP OK
~~~

Đây mới chỉ chứng minh cổng TCP sẵn sàng, **không chứng minh login PostgreSQL**. Kiểm tra SQL bên trong DB container bằng:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT current_database(), current_user;"
~~~

Lab dựa vào cách image PostgreSQL 17 cấu hình local socket authentication khi khởi tạo mặc định. Nếu môi trường của bạn đã tùy biến auth, cần cung cấp credential qua phương thức được phép.

### 9.6. Data probe → API: cũng có đường kết nối!

~~~bash
docker compose --profile probe run --rm --no-deps data-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/live', timeout=5).read().decode())"
~~~

Dù tên mạng là `data_net`, probe vẫn có thể truy cập API vì **API cũng tham gia `data_net`** và lắng nghe `0.0.0.0:8000`.

Đây là phép thử đặc biệt quan trọng:

> **Network segmentation theo membership, không mặc nhiên theo chiều dữ liệu một chiều.**

Nếu chính sách yêu cầu DB không thể gọi API, chỉ dùng ba network Compose như ví dụ này **chưa đủ**. Cần thêm firewall/network policy hoặc application-level auth, và xác minh chiều lưu lượng thực tế.

### 9.7. Data probe → proxy: không có Docker service path

~~~bash
docker compose --profile probe run --rm --no-deps data-probe python -c "import socket; print(socket.gethostbyname('proxy'))"
~~~

Trong lab thông thường, lookup `proxy` thất bại theo scope của `data_net`. Cặp service này không chia sẻ network nào.

### 9.8. Bảng ghi nhận kết quả

| Nguồn chỉ nối một network | `proxy:80` | `api:8000` | `db:5432` |
| --- | --- | --- | --- |
| `edge-probe` | **Được** | Không trực tiếp | Không trực tiếp |
| `app-probe` | **Được** | **Được** | Không trực tiếp |
| `data-probe` | Không trực tiếp | **Được** | **Được** |

`app-probe` có thể gọi `proxy` vì `proxy` cũng thuộc `app_net` và Nginx lắng nghe trên interface container. Một bài test security không nên kỳ vọng “app probe hoàn toàn không thấy gateway”, vì đó không phải network membership đã khai báo.

Bảng mô tả reachability theo topology và listener của lab, không phải tuyên bố **bất kỳ** endpoint nào cũng cho phép mọi phương thức HTTP hoặc truy vấn SQL. Ở hệ thống thật, quyền truy cập ứng dụng phải được kiểm soát riêng.

## 10. Xác minh network ở Docker Engine thay vì đoán IP

### 10.1. Xem network theo project

~~~bash
docker network ls --filter "label=com.docker.compose.project=multi_tier_net_lab"
~~~

Với tên project `multi_tier_net_lab`, network thực thường có tên gần như:

~~~text
multi_tier_net_lab_edge
multi_tier_net_lab_app_net
multi_tier_net_lab_data_net
~~~

Không dựa hoàn toàn vào prefix: nếu thay `-p`, `COMPOSE_PROJECT_NAME` hoặc `networks.<key>.name`, tên thực có thể khác. Lấy đúng tên từ output `docker network ls`.

### 10.2. Inspect từng network

~~~bash
docker network inspect multi_tier_net_lab_edge
docker network inspect multi_tier_net_lab_app_net
docker network inspect multi_tier_net_lab_data_net
~~~

Hãy quan sát:

- `Driver`, thường là `bridge` trên Docker Engine local.
- `Internal`, kỳ vọng `true` cho `app_net` và `data_net`, `false` cho `edge`.
- `Containers`, danh sách container đang gắn vào network tại thời điểm inspect.
- `Labels`, có thể gồm metadata Compose project/network.
- `IPAM` và subnet/IP được cấp phát; **không nên hardcode các IP động này** trong cấu hình ứng dụng.

Nếu các probe được chạy bằng `run --rm` rồi kết thúc, chúng sẽ không còn trong danh sách network members lúc bạn inspect. Đó là hành vi đúng; nếu muốn thấy một probe đang chạy, khởi tạo probe theo cơ chế khác trong lab rồi dọn khi xong.

### 10.3. Inspect network attachment của một container

Lấy ID:

~~~bash
docker compose ps -q proxy
docker compose ps -q api
docker compose ps -q db
~~~

Thay `API_CID` bằng ID của container API:

~~~bash
docker container inspect API_CID --format '{{json .NetworkSettings.Networks}}'
~~~

Kỳ vọng API có **hai network** `app_net` và `data_net`; proxy có `edge` và `app_net`; DB chỉ có `data_net`.

Nên dùng **service names và Docker DNS** thay vì lấy IP từ inspect để gọi từ ứng dụng: sau `up --force-recreate`, IP container có thể thay đổi.

### 10.4. Sơ đồ kiểm tra nhiều lớp

~~~text
docker compose config
        │
        ▼
Service networks + ports theo khai báo
        │
        ▼
docker network inspect → Internal / Containers
        │
        ▼
docker container inspect → NetworkSettings.Networks
        │
        ▼
DNS lookup từ từng probe
        │
        ▼
HTTP/TCP theo đúng service name và container port
        │
        ▼
Xác thực/SQL và integration test nghiệp vụ nếu cần
~~~

Không dùng chỉ `docker compose config --quiet` để kết luận policy đã hoạt động: nó mới kiểm tra model, không thực hiện phép thử network runtime.

## 11. Healthcheck, depends_on và lỗi đường mạng

### 11.1. Chọn healthcheck theo điều kiện cần phục vụ

Ở lab:

- `db.healthcheck` dùng `pg_isready -h 127.0.0.1` để biết PostgreSQL có đang chấp nhận kết nối theo công cụ này không.
- `api.healthcheck` gọi `/ready` qua loopback **của chính API container**; endpoint đó thử TCP tới `db:5432`.
- `proxy` dùng `depends_on.api.condition: service_healthy` để chờ API khỏe tại lúc khởi tạo.

Điều này tăng tính tái tạo khi chạy `up` trong lab, nhưng cần nhớ:

- `pg_isready` không chứng minh mật khẩu API đúng hoặc bảng/schema đã sẵn sàng.
- `/ready` demo chỉ kiểm tra TCP, không thực hiện transaction SQL thật.
- `depends_on` không tự bảo đảm service còn sẵn sàng mãi mãi sau startup.
- Healthcheck `unhealthy` **không mặc nhiên khiến Docker Engine restart container**.
- Một vòng lặp restart thường liên quan tiến trình thoát và restart policy, không phải chỉ healthcheck.

### 11.2. Thử lỗi DB tạm dừng

Trong lab riêng, sau khi stack đang hoạt động:

~~~bash
docker compose stop db
docker compose ps -a
~~~

Gọi lại API qua proxy:

~~~bash
curl -i http://127.0.0.1:8088/live
curl -i http://127.0.0.1:8088/ready
~~~

Kỳ vọng khi DB dừng:

- `/live` vẫn 200 nếu API còn sống.
- `/ready` trả 503 vì không còn kết nối TCP tới DB.
- API có thể chuyển `unhealthy` theo healthcheck; Nginx có thể vẫn đang chạy và proxy response theo ứng dụng.
- Không nhất thiết phải restart API để thấy DB mất kết nối.

Khôi phục:

~~~bash
docker compose start db
docker compose ps
curl -i http://127.0.0.1:8088/ready
~~~

Sau khi PostgreSQL ready trở lại, API có cơ sở trả 200. Nếu bạn đã đổi `WEB_PORT`, dùng cổng phù hợp.

### 11.3. Khi API không kết nối DB: kiểm tra đúng tầng

1. `db` có thực sự chạy và healthy không?
2. `api` có thuộc cùng `data_net` với `db` không?
3. `api` sử dụng hostname `db` và cổng **5432** hay dùng sai `localhost`?
4. PostgreSQL lắng nghe trên container interface phù hợp không?
5. Credential/`pg_hba.conf` có đúng không (nếu đã đi tới bước xác thực)?
6. Có chính sách firewall/network tùy chỉnh ở Engine/host không?
7. Có log hoặc metrics cho thời điểm network thay đổi không?

Không “chữa” mọi lỗi bằng cách gắn DB vào `edge` hoặc publish `5432:5432`.

## 12. Phân tách network khác authentication và firewall

### 12.1. Threat model đơn giản

| Sự cố cần hạn chế | Network topology trong lab giúp gì? | Còn cần gì? |
| --- | --- | --- |
| Người dùng host kết nối DB trực tiếp | DB không publish host port | Host/firewall policy, DB auth, quản trị truy cập |
| Proxy bị xâm nhập rồi gọi DB | Proxy không cùng `data_net` với DB | Giới hạn quyền runtime, cập nhật image, auth, egress policy |
| API bị xâm nhập | API vốn có đường tới DB; segmentation không ngăn API truy cập DB | Least-privilege DB role, input validation, monitoring, encryption |
| Container lạ cùng `data_net` | **Không được ngăn bởi tên network** | Không cấp membership, auth, policy theo workload |
| Nghe lén/đánh cắp dữ liệu ở tầng ứng dụng | Network membership không tự mã hóa lưu lượng | TLS/mTLS khi cần, secret storage, encryption at rest |
| Data mất sau recreate | Network không liên quan đến persistence | Named volume đúng path, backup/restore |
| DDoS hoặc quá tải request | Gateway là điểm vào, nhưng không tự rate-limit | Rate limits, load balancer, WAF/IDS khi phù hợp |
| Gọi HTTP upstream tùy ý qua API | API vẫn nối hai tầng | Chống SSRF, allowlist outbound, quyền dịch vụ |

### 12.2. Cẩn trọng khi publish cổng Docker

Docker Engine có thể cấu hình NAT và firewall rules để publish ports. Trên một số setup, traffic tới Docker published ports có thể không đi qua những quy tắc firewall host theo cách người vận hành kỳ vọng.

Do đó:

- Kiểm tra host port thật bằng `docker compose ps` và thông tin binding.
- Xem chính sách firewall/NAT của Docker Engine và môi trường triển khai.
- Với Engine sử dụng iptables, cơ chế như chuỗi `DOCKER-USER` có thể liên quan đến việc lọc traffic theo thiết kế, nhưng cần hiểu thứ tự xử lý và địa chỉ/port sau NAT; không copy một rule mù quáng.
- Trong bài dev local, `127.0.0.1:8088:80` giúp giảm bề mặt publish so với bind mọi interface, nhưng vẫn cần lưu ý khác biệt Docker Engine/phiên bản và những cơ chế tiếp cận từ host/local network đặc thù.

Nếu cần một ranh giới bảo mật mạnh, dùng firewall/routing, policy, private subnet và kiểm tra reachability thực tế, **không chỉ đặt tên network là `private`**.

### 12.3. `internal` không phải “đường một chiều”

Docker Compose network trong lab chưa triển khai quy tắc “frontend → backend được, backend → frontend bị chặn”. Trong một network chung, các peer đều có thể thử kết nối theo cơ chế mạng.

Muốn kiểm soát **hướng và đối tượng** ở độ hạt cao, hãy xem các biện pháp phù hợp với nền tảng chạy: host firewall, policy của orchestrator, service mesh, application authorization hoặc network appliances. Không nhận xét rằng `internal: true` tự động thay toàn bộ các cơ chế đó.

### 12.4. Đừng cấp quá nhiều network cho tool debug

Một công cụ tiện lợi được gắn cả ba network có thể nhìn thấy toàn bộ stack và làm giảm giá trị segmentation. Trong lab, các probe **cố ý được chia ba service**, mỗi probe chỉ một network.

Ở production, tool chẩn đoán cần thời gian sống giới hạn, quyền nhỏ nhất và kiểm soát ai được chạy. Profile `probe` không phải RBAC: người có quyền Docker/Compose có thể chạy hoặc sửa topology nếu được phép.

## 13. Biến thể kiến trúc và đánh đổi

### 13.1. Hai network thay vì ba

Mẫu nhỏ hơn:

~~~yaml
services:
  proxy:
    networks: [frontend]
  api:
    networks: [frontend, backend]
  db:
    networks: [backend]

networks:
  frontend: {}
  backend:
    internal: true
~~~

Đây cũng là một thiết kế phổ biến: proxy chia sẻ frontend với API, API chia sẻ backend với DB. Nếu chỉ cần một gateway và không có nhóm edge peers khác, hai network có thể đủ.

Lab ba network nhấn mạnh ranh giới **edge** với **app** và **data**. Đừng tạo thêm network chỉ để tăng số lượng; mỗi ranh giới phải có lý do rõ về peer membership và đường traffic.

### 13.2. API cần gọi dịch vụ ngoài Internet

Trong lab, API chỉ thuộc hai network internal. Nếu ứng dụng cần gọi OAuth provider, payment API hoặc dịch vụ SaaS bên ngoài, cần thiết kế đường egress riêng.

Một hướng là nối API vào network có egress được kiểm soát hoặc dùng egress proxy. Khi làm vậy, **đừng khẳng định API không còn đường Internet chỉ vì nó vẫn có `data_net.internal: true`**: một network khác có thể tạo đường egress.

Cần kết hợp allowlist, TLS, timeout, DNS, secret handling và logging cho các request đi ra.

### 13.3. Nhiều API services dùng chung một tầng

~~~yaml
services:
  api:
    networks: [app_net, data_net]

  worker:
    networks: [data_net]

  proxy:
    networks: [edge, app_net]
~~~

Đây có thể là kiến trúc hợp lý nếu worker thật sự cần trực tiếp đến DB. Nhưng nếu worker chỉ cần nhận job từ queue, có thể phân tách queue network riêng; đừng gắn mọi service với data network nếu không cần.

### 13.4. External network dùng chung nhiều Compose projects

Một project khác có thể gắn vào network `external: true` đã được tạo sẵn. Điều này hữu ích khi cần chia sẻ ingress network giữa các dự án, nhưng làm thay đổi phạm vi peer có thể truy cập nhau.

Nếu tạo một network dùng chung gateway và nhiều project, hãy review:

- Ai có quyền attach container vào network?
- Service alias/hostname có thể bị trùng không?
- Có service nội bộ nào bị gắn nhầm network shared?
- Có cần reverse proxy, TLS và auth ở trước mỗi project không?
- Quy trình tạo/xóa network external thuộc ai?

**Không externalize `data_net` của DB chỉ để xử lý một lỗi DNS nhanh**, vì điều đó có thể tăng tập container có đường vào data plane.

### 13.5. Network ≠ volume ≠ project

| Khái niệm | Công dụng | Có tự cung cấp điều gì? |
| --- | --- | --- |
| Compose project name | Namespace quản lý resources như service/network/volume | Không phải boundary bảo mật tuyệt đối |
| User-defined network | Phạm vi kết nối và DNS giữa container members | Không phải RBAC/authorization |
| Named volume | Dữ liệu bền qua recreate khi tái gắn đúng | Không phải backup hoặc encryption |
| Secret mount | Cấp dữ liệu nhạy cảm cho service cần dùng | Không quản lý mọi khía cạnh rotation/auth mặc định |
| Healthcheck | Kiểm tra tín hiệu sẵn sàng/sức khỏe | Không thay integration test |
| Profiles | Chọn service tùy chọn theo mục đích | Không phải firewall hoặc phân quyền |

## 14. Dữ liệu PostgreSQL và network phải được review cùng nhau

Đối với DB, mạng an toàn mà dữ liệu không bền vẫn là một stack lỗi. Lab khai báo:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - data_net

volumes:
  pg_data: {}
~~~

### 14.1. Recreate DB không nên xóa dữ liệu

Sau khi ghi một dòng thử nghiệm:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "CREATE TABLE IF NOT EXISTS net_lab_marker (id integer PRIMARY KEY, note text NOT NULL);"
docker compose exec -T db psql -U app -d appdb -c "INSERT INTO net_lab_marker (id, note) VALUES (1, 'before-recreate') ON CONFLICT (id) DO UPDATE SET note=EXCLUDED.note;"
~~~

Lưu ID:

~~~bash
docker compose ps -q db
~~~

Tạo lại:

~~~bash
docker compose up -d --force-recreate db
docker compose ps
~~~

Đợi DB healthy và đọc lại:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM net_lab_marker;"
~~~

Nếu cùng named volume được gắn lại đúng data directory của PostgreSQL 17, marker có cơ sở còn nguyên.

### 14.2. Inspect mount và network sau recreate

~~~bash
docker compose ps -q db
~~~

Thay `DB_CID` bằng ID thực tế:

~~~bash
docker container inspect DB_CID --format '{{json .Mounts}}'
docker container inspect DB_CID --format '{{json .NetworkSettings.Networks}}'
~~~

Kỳ vọng:

- `.Mounts` có named volume `pg_data` tại `/var/lib/postgresql/data`.
- `.NetworkSettings.Networks` chỉ có `data_net` đối với DB.
- API vẫn có `app_net` và `data_net`.

Bằng chứng dữ liệu bền và network segmentation nên được ghi **song song** trong test tích hợp để tránh một thay đổi Compose vô tình phá phần còn lại.

### 14.3. `down` và `down -v` có tác động hoàn toàn khác

~~~bash
docker compose down
~~~

Mặc định dừng/xóa container và network do Compose quản lý nhưng **giữ named volumes**. Lần `up` sau với cùng project/volume name có thể gắn lại dữ liệu.

~~~bash
docker compose down -v
~~~

Lệnh này yêu cầu xóa volume thuộc phạm vi Compose và có thể phá hủy dữ liệu. **Không chạy nếu vẫn muốn giữ PostgreSQL database**. Nếu cần reset lab dùng một lần, hãy xác nhận đúng project/Engine và không còn dữ liệu cần thiết.

## 15. Sự cố thường gặp và đường điều tra

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra phù hợp |
| --- | --- | --- |
| Host gọi `127.0.0.1:8088` không được | Proxy chưa chạy, host port bị chiếm, `WEB_PORT` khác | `docker compose ps`, `config`, logs proxy |
| Nginx trả 502/504 | API chưa ready, sai upstream name/port, lỗi DNS, API đổi IP | Logs proxy/api, test `api:8000` từ app probe |
| Proxy gọi `db` được khi không mong đợi | Proxy đã bị gắn `data_net` hoặc có đường ứng dụng/phân giải khác | `.NetworkSettings.Networks`, routing, Docker DNS |
| API `ready=false` nhưng `live=true` | API còn chạy, DB/TCP chưa reachable | Check DB health, app→data membership, DB listener |
| API resolve `db` lỗi | Không cùng network `data_net`, service name sai | `docker compose config`, `docker network inspect` |
| API gọi `localhost:5432` thất bại | `localhost` là API container, không phải DB | Dùng `DB_HOST=db` và container port |
| App probe tìm `db` không thấy | App probe không có `data_net` theo thiết kế | Đây là negative test bình thường |
| Data probe gọi `api` thành công | API là member của `data_net` và bind toàn interface | Đây là kết quả đúng; muốn cấm cần policy khác |
| DB bị truy cập từ service lạ | Service lạ cùng `data_net` hoặc policy ngoài Compose mở đường | Inspect network membership, auth, firewall |
| Không có Internet egress từ API | API chỉ nối vào các internal networks | Thiết kế egress có kiểm soát khi nghiệp vụ cần |
| Nginx không gọi upstream sau API recreate | DNS caching/resolution của reverse proxy | Kiểm tra resolver/reload và service DNS |
| Host port publish ra ngoài rộng hơn dự định | `ports` bind mọi interface hoặc firewall/NAT rules | Review host bindings và policy |
| DB bị `unhealthy` | PostgreSQL chưa ready, sai probe/PGDATA/secret/permission | `logs db`, `.State.Health.Log`, SQL |
| Đổi project name, DB “trống” | Named volume mới theo project prefix | `docker volume ls/inspect`, `.Mounts` |
| DB mất sau cleanup | Dùng `down -v` hoặc xóa volume | Restore backup, review cleanup script |
| Hai CI jobs đụng port 8088 | Cùng Engine và host published port cố định | Dùng project riêng và tránh host port khi có thể |
| DNS hoạt động nhưng HTTP 403 | App-level authorization hoặc proxy rule | Xem log ứng dụng, không đổ lỗi cho network |
| HTTP kết nối được nhưng DB auth lỗi | Network đúng nhưng credentials/role sai | SQL client, secret, DB authentication logs |

### Chuỗi chẩn đoán đề xuất

~~~text
1. Xác định cặp nguồn → đích và cổng cần đi qua
                      │
                      ▼
2. docker compose config: service networks, ports, internal
                      │
                      ▼
3. docker compose ps -a + logs: các service có chạy?
                      │
                      ▼
4. docker network inspect: actual members, Internal, aliases
                      │
                      ▼
5. docker container inspect: NetworkSettings.Networks
                      │
                      ▼
6. DNS lookup từ đúng container nguồn
                      │
                      ▼
7. TCP/HTTP đến đúng hostname và container port
                      │
                      ▼
8. Authentication, SQL/application semantics và health
                      │
                      ▼
9. Sửa đúng tầng và thử lại, không nối tất cả vào một mạng
~~~

Cách này giúp phân biệt **lỗi network attachment**, **lỗi listener/port**, **lỗi ứng dụng** và **lỗi database** thay vì luôn đổi YAML ở nhiều nơi rồi khó xác định nguyên nhân.

## 16. CI: kiểm chứng topology như một hợp đồng

Một pipeline kiểm thử tích hợp có thể kiểm tra không chỉ API trả 200 mà còn **service không được gắn sai network**.

### 16.1. Những điều cần cố định trong CI

- Docker context/Engine và Compose plugin version.
- Project name duy nhất theo job.
- Image tags/digests đã được kiểm thử.
- `compose.yaml` cùng thứ tự file `-f` nếu có override CI.
- Biến nội suy như `WEB_PORT`; tránh host port cố định trong runner dùng chung.
- File secret cấp cho DB và quyền truy cập của runner.
- Kiểm tra readiness có timeout, logs/inspect khi lỗi.
- Chính sách cleanup không xóa nhầm volume khác job.

### 16.2. Quy trình test

1. Khởi động project CI với tên riêng, ví dụ `-p net_ci_42`.
2. Chạy `config --quiet` rồi `up -d --wait` nếu CLI hỗ trợ.
3. Chạy edge probe: truy cập proxy thành công; không có đường trực tiếp đến DB theo network scope.
4. Chạy app probe: gọi API thành công; không có direct service path tới DB.
5. Chạy data probe: TCP tới DB và HTTP tới API thành công; không có direct service path tới proxy.
6. Chạy SQL integration test hoặc query marker nếu ứng dụng có state.
7. Nếu test lỗi, lưu output đã khử secret từ `ps`, `logs`, network/container inspect.
8. Dọn project ở bước `finally`/`always` của CI.

### 16.3. Ví dụ lệnh có project name riêng

~~~bash
docker compose -p net_ci_42 config --quiet
docker compose -p net_ci_42 up -d --build --wait
docker compose -p net_ci_42 --profile probe run --rm --no-deps edge-probe python -c "import urllib.request; print(urllib.request.urlopen('http://proxy/live',timeout=5).status)"
docker compose -p net_ci_42 --profile probe run --rm --no-deps data-probe python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); s.close(); print('DB TCP OK')"
docker compose -p net_ci_42 down
~~~

Đây là mẫu cho runner có Compose plugin hỗ trợ `--wait`. CI thực tế cần thêm kiểm tra âm tính, exit codes, deadline và bước cleanup khi test fail. Các lệnh ở cuối **không phải** script CI toàn diện nếu runner dừng khi một lệnh trả mã non-zero.

### 16.4. Host port là tài nguyên chung của Engine

Dù hai jobs dùng `-p` khác nhau, nếu cả hai có:

~~~yaml
ports:
  - "127.0.0.1:8088:80"
~~~

chúng vẫn cạnh tranh cổng 8088 trên cùng host. Có thể:

- Dùng `WEB_PORT` khác theo job.
- Thiết kế file Compose CI không publish host port và dùng client container bên trong network.
- Dùng runner/Engine riêng cho từng job.

**Project name không tự tách host TCP port**.

## 17. Checklist review phân chia network

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Có sơ đồ client → proxy → API → DB không? | Đường gọi đúng chức năng từng tầng |
| Service công khai duy nhất là gì? | Chỉ gateway/ingress thật sự cần host port |
| Proxy có cần data network không? | **Không** trong thiết kế này |
| API có cần edge network không? | **Không**, proxy làm cầu HTTP |
| DB có nằm ở edge/app network không? | **Không**, chỉ ở data network |
| API và DB có network chung không? | Có, `data_net` |
| Proxy và API có network chung không? | Có, `app_net` |
| `internal: true` đặt ở đâu? | Theo nhu cầu egress và isolation thực, không theo cảm tính |
| Có hiểu multi-homed container không? | Biết API thuộc hai network, các peer cùng data_net có thể gọi API |
| Có service không tin cậy trong data_net? | Tránh attach dư thừa |
| API/DB có vô tình publish host ports? | Không |
| Host loopback binding có phù hợp dev local? | Có, và không coi nó là toàn bộ bảo mật |
| Có dùng Docker service DNS thay IP cứng? | `api`, `db` thay vì IP container |
| API lắng nghe đúng container interface? | `0.0.0.0:8000` |
| Có kiểm tra DNS/TCP từ từng vùng? | Ba probe dương và âm theo mô hình |
| Secrets có cấp đúng service? | `db_password` chỉ cho DB trong lab |
| Database data mount có đúng target? | `pg_data:/var/lib/postgresql/data` cho PostgreSQL 17 |
| Healthcheck có kiểm tra điều cần thiết? | `pg_isready`, API ready, SQL test nếu cần |
| Có backup/restore ngoài volume? | Có kế hoạch khi dữ liệu quan trọng |
| CI có tách project/ports/secrets? | Có, cleanup theo ownership |
| Cần kiểm soát hướng traffic sâu hơn? | Dùng firewall/policy/auth phù hợp, không chỉ `internal` |

## 18. Câu hỏi tự kiểm tra và bài tập

**Bài 1 — Topology.** Với ba service `proxy`, `api` và `db`, hãy vẽ ba vùng `edge`, `app_net` và `data_net`. Mỗi service phải tham gia những vùng nào để hỗ trợ đúng luồng client → proxy → API → DB mà không kết nối thừa?

**Bài 2 — `ports` so với `expose`.** Giải thích vì sao `expose: ["5432"]` không publish PostgreSQL ra host nhưng cũng không phải firewall giữa các container cùng `data_net`. Trong lab, service nào có `ports` và vì sao?

**Bài 3 — Bind interface.** API chỉ lắng nghe `127.0.0.1:8000` trong container. Nginx cùng `app_net` có thể kết nối đến `api:8000` không? Cần sửa điều gì?

**Bài 4 — DNS.** Vì sao `edge-probe` có thể gọi `proxy`, nhưng không tự thấy `db` theo Docker service-DNS? Vì sao việc lookup tên ngắn có thể không phải bằng chứng bảo mật tuyệt đối?

**Bài 5 — Multi-homed API.** API thuộc cả `app_net` và `data_net`. `data-probe` gọi `api:8000` được không? Điều này chứng minh điều gì về chiều lưu lượng của user-defined bridge network?

**Bài 6 — Internal network.** `data_net.internal: true` có tự chặn mọi egress từ một container còn được gắn network khác không? Nêu một phản ví dụ.

**Bài 7 — Bài lab.** Tạo các file ở mục 7, chạy `docker compose config --quiet` và `up -d`. Kiểm tra host `127.0.0.1:8088`, rồi giải thích vì sao `127.0.0.1:8000` không phải cổng API được publish theo cấu hình mẫu.

**Bài 8 — Probe dương.** Dùng edge probe gọi `proxy/live`, app probe gọi `api:8000/ready` và data probe tạo TCP tới `db:5432`. Chỉ ra network và container port của từng phép thử.

**Bài 9 — Probe âm.** Thử phân giải `db` từ edge/app probe, `proxy` từ data probe. Khi một phép tra DNS bất ngờ thành công, những bước kiểm tra nào cần thực hiện trước khi kết luận hai network đã thông nhau?

**Bài 10 — Network inspect.** Dùng `docker network inspect` và `docker container inspect .NetworkSettings.Networks` để ghi lại membership của proxy/API/DB. Tại sao không nên hardcode IP container vào Nginx hoặc API?

**Bài 11 — Service có quá nhiều network.** Một đồng đội thêm `data_net` cho `proxy` để “debug DB”. Tại sao điều này làm giảm tính phân tách? Đề xuất cách test DB riêng bằng probe có quyền phù hợp.

**Bài 12 — Sự cố 502.** Nginx trả 502 sau khi API recreate. Hãy phân biệt lỗi API chưa sẵn sàng, upstream port sai và DNS cache. Cấu hình Nginx trong lab giải quyết phần nào?

**Bài 13 — Dependency outage.** Dừng PostgreSQL trong lab, quan sát `/live` và `/ready`. Tại sao API có thể vẫn sống dù readiness fail? `depends_on` có tự reconnect DB cho API không?

**Bài 14 — Persistence.** Ghi SQL marker, recreate DB, inspect volume và query lại. Vì sao network segmentation và volume persistence là hai phép kiểm tra độc lập?

**Bài 15 — Security.** Nếu API bị khai thác và có quyền truy cập `db:5432`, việc DB không nằm trên `edge` có đủ bảo vệ dữ liệu không? Nêu các biện pháp DB role, auth, input validation và monitoring.

**Bài 16 — External network.** Một team muốn nhiều Compose projects cùng sử dụng `data_net` external. Hãy phân tích ảnh hưởng tới membership, DNS và tập peer có thể gọi database; khi nào nên từ chối thiết kế này?

**Bài 17 — CI.** Thiết kế test pipeline có project riêng, xác minh DNS/HTTP/TCP từ từng tầng, timeout, logs và cleanup. Vì sao project khác nhau vẫn có thể xung đột host port 8088?

**Bài 18 — Chọn số tầng.** Khi nào dùng hai network `frontend/backend` là đủ, khi nào ba network `edge/app/data` giúp diễn đạt tốt hơn? Những điều kiện bảo mật nào vẫn cần bất kể số network?

**Tiêu chí hoàn thành:** Bạn vẽ được topology ba tầng, khai báo `networks` với membership tối thiểu, biết ai có host `ports`, chứng minh các đường DNS/HTTP/TCP dương và âm bằng probe, đọc network membership thực tế qua `inspect`, và không nhầm `internal: true` với firewall/authorization.

## Kết luận

Trong ứng dụng Docker Compose nhiều tầng, **network nên phản ánh đúng đường giao tiếp thực tế**: gateway nhận HTTP từ host, API xử lý nghiệp vụ, database chỉ nằm trên vùng dữ liệu. Với mô hình `edge` → `app_net` → `data_net`, proxy được nối edge/app, API nối app/data, DB chỉ nối data; chỉ proxy publish host port. `internal: true` hỗ trợ cô lập network theo cơ chế Engine, nhưng **không thay firewall, TLS, auth hoặc chính sách chi tiết giữa các peer**. Container đa mạng vẫn có thể giao tiếp qua từng network mà nó tham gia, vì vậy không được suy ra mạng có hướng một chiều. Cách xác minh đáng tin cậy là **đọc Compose model, inspect membership và thử DNS/HTTP/TCP từ từng network**, rồi kiểm tra tiếp secrets, healthcheck, SQL và named volume. Nhờ vậy stack phát triển hoặc CI nhiều container vừa dễ tái tạo, vừa thể hiện rõ boundary và dễ điều tra sự cố.
