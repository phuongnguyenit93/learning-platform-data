# Giới hạn cổng công bố và cô lập các nhóm dịch vụ bằng network

Trong chương **Bảo mật ứng dụng Compose**, một hệ thống Docker Compose thường có nhiều service nhưng **không phải service nào cũng cần có cổng truy cập từ bên ngoài Docker host**. Người dùng có thể cần mở frontend hoặc reverse proxy; trong khi đó API, PostgreSQL, Redis và các worker chỉ cần giao tiếp nội bộ theo những đường đi đã thiết kế. Nếu mọi service đều khai báo `ports`, hoặc nếu mọi container cùng tham gia một network duy nhất, ta có thể vô tình mở rộng phạm vi kết nối nhiều hơn nhu cầu thực tế.

Hai nguyên tắc cốt lõi của bài học:

1. **Giới hạn cổng được công bố ra host:** chỉ publish những endpoint có người dùng hoặc hệ thống bên ngoài thật sự cần. Khi dùng trên máy phát triển, ưu tiên host bind `127.0.0.1` thay vì mở mọi interface; khi triển khai ra mạng, có kế hoạch riêng về firewall, TLS, xác thực và cổng ingress.
2. **Phân tách các nhóm service bằng Docker network:** frontend chỉ cần tiếp cận API, API cần tiếp cận database, nhưng frontend không nhất thiết phải tiếp cận database trực tiếp. Khai báo network membership theo đường giao tiếp tối thiểu, thay vì nối tất cả service vào mọi mạng.

Bài học đặt các nguyên tắc này vào đúng phạm vi **DEVOPS_DOCKER_COMPOSE**: khai báo và vận hành stack nhiều container có service, network, volume, environment, secrets và healthcheck; tạo môi trường phát triển hoặc kiểm thử tích hợp có thể tái tạo. Bạn sẽ dựng lab **Nginx frontend → Python API → PostgreSQL** cùng các probe để kiểm tra kết nối được phép và không được phép, rồi đối chiếu cấu hình Compose với runtime thật.

**Giới hạn quan trọng:** phân tách network trong một Docker Engine **không phải ranh giới bảo mật tuyệt đối**. Người có quyền quản trị Docker, process có đặc quyền trên host, container được cấp Docker socket, kernel exploit hoặc API nghiệp vụ bị khai thác có thể vượt qua nhiều giả định về “mạng nội bộ”. Bảo mật hiệu quả cần nhiều lớp: network, cổng, identity, authorization, secrets, cấu hình container và chính sách host.

## 1. Bắt đầu từ luồng giao tiếp cần thiết, không từ danh sách cổng

Giả sử hệ thống có ba tầng:

- **Frontend/reverse proxy:** nhận HTTP request từ trình duyệt và chuyển `/api/*` tới API.
- **API:** xử lý request, truy cập database và trả kết quả.
- **Database:** lưu dữ liệu bền vững; chỉ API và các công cụ quản trị được cho phép mới cần kết nối.
- **Probe kiểm thử:** chỉ được kết nối vào network cụ thể trong phiên thử để xác minh những đường đi dự kiến.

Ta muốn các luồng:

~~~text
Browser / công cụ trên host
              |
       127.0.0.1:8080
              |
           frontend
              |
       app_net: api:8000
              |
             api
              |
       data_net: db:5432
              |
              db
          named volume
~~~

Ta **không muốn** những đường đi mặc định sau:

- Browser truy cập trực tiếp PostgreSQL qua host port 5432.
- Browser gọi hostname Docker `db` hoặc `api` như thể đó là DNS công cộng.
- Nginx kết nối trực tiếp `db:5432` khi nghiệp vụ không cần.
- Một container công cụ chỉ ở `app_net` nhìn thấy database trên `data_net`.
- Một service không liên quan được cấp thêm secret hoặc quyền đọc thư mục dữ liệu database.
- Database phụ thuộc vào việc mở port ra `0.0.0.0` để API cùng network kết nối được.

~~~mermaid
flowchart LR
    B["Browser / host<br/>127.0.0.1:8080"]
    subgraph APP["app_net: frontend + api"]
        F["frontend: nginx :80"]
        A["api: Python :8000"]
    end
    subgraph DATA["data_net: internal<br/>api + db"]
        D["db: PostgreSQL :5432"]
        V[("db_data named volume")]
    end
    B -->|"Chỉ frontend publish host port"| F
    F -->|"http://api:8000"| A
    A -->|"db:5432"| D
    D --> V
    X["probe_app<br/>chỉ app_net"] --> F
    X --> A
    X -.->|"Không có membership data_net"| D
~~~

Một thiết kế có quyền tiếp cận tối thiểu nên bắt đầu bằng **ma trận cần giao tiếp**:

| Nguồn | Đích | Cổng đích | Có cần không? | Cách cấp đường đi |
| --- | --- | --- | --- | --- |
| Browser trên host lab | Frontend | Host `8080` → container `80` | Có | Publish **chỉ frontend**, bind host loopback. |
| Frontend | API | Container `8000` | Có | Cùng `app_net`, DNS service `api`. |
| API | PostgreSQL | Container `5432` | Có | Cùng `data_net`, DNS service `db`. |
| Frontend | PostgreSQL | `5432` | Không | Không nối frontend vào `data_net`. |
| Browser trên host | API trực tiếp | Container `8000` | Không trong lab | Không có `api.ports`. |
| Browser trên host | PostgreSQL trực tiếp | Container `5432` | Không trong lab | Không có `db.ports`. |
| Probe kiểm tra phía ứng dụng | API | `8000` | Có khi test | Chỉ gắn `probe_app` vào `app_net`. |
| Probe kiểm tra phía dữ liệu | DB TCP | `5432` | Có khi test | Gắn `probe_data` vào `data_net` có chủ đích. |

**Network membership giảm đường kết nối trực tiếp**, nhưng bản thân nó không xác thực người dùng của API hoặc giới hạn câu SQL mà một client đã được vào `data_net` có thể thực hiện. Điều đó thuộc các lớp bảo vệ tiếp theo.

## 2. Ba loại cổng dễ bị nhầm: lắng nghe, expose và publish

Để bảo vệ một service, trước hết phải tách rõ ba khái niệm:

| Khái niệm | Ví dụ | Ý nghĩa | Tạo host port? |
| --- | --- | --- | --- |
| **Ứng dụng lắng nghe** | Python bind `0.0.0.0:8000` trong container | Tiến trình mở socket trong network namespace của container. | Không. |
| **`expose` của Compose** | `expose: ["8000"]` | Khai báo/ghi nhận cổng dự kiến dùng giữa các service; không phải ACL chặn cổng khác. | Không. |
| **`ports` của Compose** | `"127.0.0.1:8080:80"` | Yêu cầu Docker công bố container port `80` qua host `127.0.0.1:8080`. | Có. |
| **`EXPOSE` trong Dockerfile** | `EXPOSE 8000` | Metadata mô tả cổng image sử dụng, không tự publish khi chạy Compose. | Không tự động. |

Ví dụ API nội bộ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    expose:
      - "8000"
    networks:
      - app_net
~~~

Container khác **được nối vào `app_net`** có thể gọi `api:8000` nếu tiến trình API đang lắng nghe. Việc khai báo hoặc bỏ `expose` **không tự biến Docker network thành firewall theo từng cổng**.

Ví dụ frontend có đường vào host:

~~~yaml
services:
  frontend:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - app_net
~~~

Lệnh trên yêu cầu Docker publish **host loopback port 8080** đến **cổng 80 trong container Nginx**. Nó **không** bắt Nginx phải listen 8080, và cũng không thay cổng API 8000 thành 8080.

### Vì sao API không cần `ports` để Nginx gọi được?

Do `frontend` và `api` tham gia chung `app_net`, Docker cung cấp đường kết nối trực tiếp giữa hai container. Nginx sử dụng:

~~~nginx
proxy_pass http://api:8000/;
~~~

Đây là request **container-to-container**. Không cần vòng qua host port và không cần publish API ra tất cả interface của host. Cách này còn tránh va chạm host port khi nhiều Compose project cùng chạy.

### `expose` không phải “chỉ người được phép mới truy cập”

Một container đã ở chung user-defined Docker network thường có thể kết nối tới **các cổng mà peer lắng nghe** theo chính sách của network/host, không chỉ các cổng liệt kê trong `expose`. Vì vậy:

~~~yaml
expose:
  - "8000"
~~~

**không tương đương** một rule cho phép TCP 8000 và từ chối TCP 9000. Nếu ứng dụng cùng container vô tình lắng nghe debug port 9000 trên interface container, những peer phù hợp vẫn có thể tiếp cận nó tùy chính sách thực tế. Cần bảo vệ thêm ở lớp ứng dụng, không xem `expose` là cơ chế enforcement.

## 3. Host bind address quyết định phạm vi publish ban đầu

Hai cấu hình sau **không giống nhau**:

~~~yaml
services:
  frontend:
    ports:
      - "127.0.0.1:8080:80"
~~~

~~~yaml
services:
  frontend:
    ports:
      - "8080:80"
~~~

Trong trường hợp thông thường, mapping không chỉ định host IP có thể được Docker publish trên các interface của host theo cấu hình daemon/network (có thể gồm IPv4, IPv6). Điều này làm dịch vụ có thể được truy cập từ ngoài host nếu routing, firewall và chính sách nền tảng cho phép.

Còn `127.0.0.1:8080:80` yêu cầu bind vào loopback IPv4 trên host; đây là lựa chọn phù hợp khi **chỉ trình duyệt/công cụ trên chính host đó** cần truy cập.

### Cách đọc cú pháp ngắn

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

| Phần | Vai trò |
| --- | --- |
| `127.0.0.1` | Host bind address, không phải IP container. |
| `8080` | Published port trên Docker host. |
| `80` | Target port bên trong container frontend. |
| `tcp` | Giao thức mặc định trong ví dụ; có thể viết rõ khi cần. |

Dạng dài dễ review:

~~~yaml
ports:
  - target: 80
    published: "8080"
    host_ip: "127.0.0.1"
    protocol: tcp
~~~

**Nên đặt số port trong dấu nháy** ở Compose YAML khi dùng dạng ngắn; điều này giúp tránh cách diễn giải scalar không mong muốn và giữ định dạng rõ ràng.

### Các phạm vi truy cập thường gặp

| Cách publish | Ý định | Cảnh báo |
| --- | --- | --- |
| `127.0.0.1:8080:80` | Dùng trên host phát triển | Không tự cho máy khác trong LAN truy cập; vẫn cần auth nếu có dữ liệu nhạy cảm. |
| `0.0.0.0:8080:80` | Lắng nghe mọi interface IPv4 thích hợp | Có thể tăng bề mặt truy cập; cần firewall, identity, TLS và kiểm tra thực tế. |
| `8080:80` | Cho Docker/daemon chọn host bind theo defaults | Không mặc định an toàn như loopback; phải xem `inspect`. |
| `[::1]:8080:80` | Dùng IPv6 loopback nếu Engine/network hỗ trợ | Không đồng nghĩa IPv4 loopback; kiểm tra IPv6 và daemon behavior. |
| Không có `ports` | Service chỉ cần mạng container | Container cùng mạng vẫn có thể gọi service; người quản trị Docker/host vẫn có đặc quyền. |

**Cảnh báo phiên bản và nền tảng:** hành vi cổng published liên quan Docker Engine, bridge driver, IPv6, host firewall, Docker Desktop/VM và phiên bản runtime. Một số phiên bản Docker Engine cũ từng có rủi ro truy cập tới port gắn loopback từ thiết bị cùng phân đoạn mạng trong các điều kiện nhất định. Vì vậy, khi dữ liệu quan trọng, **không coi bind loopback là cơ chế xác thực duy nhất**; cập nhật Engine, kiểm tra thực tế từ đúng vị trí mạng và bổ sung firewall/authorization.

### Phân biệt `127.0.0.1` trên host và bên trong container

- Browser chạy trên **host Docker lab** có thể gọi `http://127.0.0.1:8080` nếu port được publish ở host ấy.
- Nginx trong container cần **listen 80** và gọi API bằng `api:8000`, không dùng `localhost:8080` để tìm API.
- API trong container gọi DB bằng `db:5432`, không dùng `localhost:5432` để tìm PostgreSQL ở container khác.
- Browser trên **điện thoại hoặc máy thứ hai** gọi `127.0.0.1` sẽ tới **chính thiết bị đó**, không phải Docker host.

Nếu Docker Engine chạy trên một máy từ xa, `127.0.0.1` trong `ports` là loopback của **máy host nơi Engine công bố cổng**, không nhất thiết là laptop nơi bạn gõ `docker compose`. Cần hiểu Docker context và networking của nền tảng trước khi kết luận endpoint sẽ hiện ở đâu.

## 4. Cách Docker Compose tạo và dùng network

Theo mặc định, một Compose project có thể tạo network project mặc định, cho các service không chỉ định network tham gia. Đây là cách thuận tiện cho lab nhỏ, nhưng **có thể rộng hơn yêu cầu truy cập tối thiểu** của một ứng dụng nhiều tầng.

Ví dụ tất cả ở một mạng:

~~~yaml
services:
  frontend:
    image: nginx:1.27-alpine

  api:
    image: python:3.12-alpine

  db:
    image: postgres:16-alpine
~~~

Khi cả ba ở cùng default network, service `frontend` có thể có đường kết nối trực tiếp tới `db` nếu DB lắng nghe mạng và policy cho phép — dù frontend không cần quyền đó.

Để phân tầng:

~~~yaml
services:
  frontend:
    image: nginx:1.27-alpine
    networks:
      - app_net

  api:
    image: python:3.12-alpine
    networks:
      - app_net
      - data_net

  db:
    image: postgres:16-alpine
    networks:
      - data_net

networks:
  app_net: {}
  data_net:
    internal: true
~~~

Khi được áp dụng trên Docker Engine bridge network tương ứng:

- `frontend` và `api` có **network chung `app_net`**; frontend có thể gọi hostname `api`.
- `api` và `db` có **network chung `data_net`**; API có thể gọi hostname `db`.
- `frontend` **không tham gia `data_net`**, vì vậy không có kết nối trực tiếp tới DB qua mạng đó theo topology dự định.
- `api` là container **dual-homed**: có mặt trên hai network để làm tầng trung gian giữa frontend và dữ liệu.
- `data_net.internal: true` yêu cầu một network có tính chất **cô lập khỏi kết nối bên ngoài** theo khả năng của Docker Engine/network driver; chi tiết giới hạn ở mục tiếp theo.

### DNS tên service có phạm vi network

Tên `api` và `db` không phải DNS công cộng. Docker cung cấp name resolution cho container tham gia network phù hợp. Container ngoài Docker không tự phân giải `db`; container chỉ ở `app_net` cũng không được Docker đăng ký service `db` qua `data_net`.

Trong tình huống bị lỗi DNS, không nên tự thêm `ports` vào DB để “sửa phân giải”. `ports` publish ra host, trong khi vấn đề gốc có thể là **không cùng network** hoặc sai tên service.

Đừng hard-code IP container như `172.20.0.5`: IP có thể đổi khi Compose recreate, project/network thay đổi hoặc Engine khởi động lại. Sử dụng tên service để giữ hợp đồng kết nối ổn định hơn.

## 5. `internal: true` là công cụ hữu ích, nhưng có giới hạn

Có thể khai báo:

~~~yaml
networks:
  data_net:
    internal: true
~~~

Nó yêu cầu Docker tạo một network ở chế độ **internal** theo driver và Engine hỗ trợ; mục tiêu là hạn chế kết nối ra/vào bên ngoài network đó. Với một database chỉ cần được API truy cập trên mạng riêng, đây là một lớp cấu hình hữu ích.

Nhưng cần tránh những kết luận quá mức:

1. **Nó không phải tường lửa giữa hai container cùng network.** Nếu `worker` và `db` cùng ở `data_net`, worker vẫn có đường trực tiếp tới DB, trừ khi chính sách mạng/ứng dụng khác ngăn chặn.
2. **Nó không bảo vệ khỏi người có quyền quản trị Docker host.** Người điều khiển Docker Engine có thể inspect, exec, nối container khác vào network hoặc thay đổi cấu hình theo quyền của họ.
3. **Container có nhiều network vẫn có thể có đường ra qua network khác.** Trong lab, `api` tham gia cả `app_net` và `data_net`. `internal: true` trên `data_net` **không có nghĩa API không thể tạo kết nối outbound bằng các đường khác**.
4. **Nó không thay authentication và database authorization.** Một peer được phép kết nối tới TCP 5432 vẫn phải dùng đúng user/password và quyền SQL.
5. **Nó không thay firewall/ingress policy của host hoặc cloud.** Các driver, rootless, Docker Desktop, network mode khác nhau có semantics riêng; phải xác minh trên runtime đích.
6. **Nó không chặn việc dữ liệu bị lộ qua API hợp lệ nhưng thiếu kiểm soát truy cập.** Frontend không cần kết nối SQL trực tiếp để một API lỗi có thể trả dữ liệu nhạy cảm.

Vì vậy, nên mô tả `internal: true` là **một phần của defense-in-depth**, không phải một “vùng an toàn tuyệt đối”.

### `network_mode: host` và quyền đặc biệt có thể phá giả định

Một service khai báo `network_mode: host` chạy theo mô hình mạng khác với service dùng user-defined Compose bridge networks thông thường. Nó không thể được coi là một peer cô lập theo `app_net`/`data_net` như sơ đồ trên; cách publish cổng và DNS service cũng khác. Nếu bài toán của bạn cần phân đoạn traffic, **không chọn host networking chỉ để làm cho một request “kết nối được”**.

Tương tự, cấp `privileged: true`, mount Docker socket `/var/run/docker.sock`, thêm `cap_add: NET_ADMIN` hoặc chạy container với quyền quá rộng có thể làm suy yếu mạnh tính cô lập. Bài lab **không cần** những quyền này.

## 6. Thiết kế lab: Nginx, API, PostgreSQL và hai vị trí probe

Bài lab sẽ có:

- `frontend`: Nginx phục vụ static page và proxy `/api/*` sang `api:8000`. **Service duy nhất có `ports`**; host bind `127.0.0.1`.
- `api`: Python HTTP server ở port container `8000`; kiểm tra TCP tới PostgreSQL và trả JSON minh họa. Thuộc `app_net` và `data_net`.
- `db`: PostgreSQL ở `data_net`, có healthcheck, **named volume** cho PGDATA và **secret** cho password. Không publish host port.
- `probe_app`: công cụ Python chạy một lần ở `app_net` để kiểm tra có thể thấy API nhưng **không phải thành viên data_net**.
- `probe_data`: công cụ Python chạy một lần ở `data_net` để kiểm tra TCP tới PostgreSQL khi được chủ đích cấp membership.
- `app_net` và `data_net` là hai network tách biệt; `data_net` khai báo `internal: true`.

**Giới hạn chức năng:** API chỉ kiểm tra **TCP reachability** của DB, chưa đăng nhập SQL bằng credential. Điều này đủ để minh họa network segmentation và cổng, nhưng **không phải một bài kiểm thử quyền SQL**. Trong hệ thống thật, API sẽ cần driver, secret và kiểm thử auth/query riêng.

### 6.1. Cấu trúc thư mục

Tạo trên máy phát triển:

~~~text
compose-security-net-lab/
├── compose.yaml
├── .env
├── frontend/
│   ├── index.html
│   └── nginx.conf
├── api/
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Trước khi chạy, cần tạo đủ ba thư mục `frontend`, `api`, `secrets` và các file nguồn đã liệt kê. File `db_password.txt` chứa **một mật khẩu thử nghiệm riêng, mạnh, không rỗng**, không tái sử dụng production secret. Nếu đây là Git repository, thêm `secrets/` vào ignore policy và đừng đưa mật khẩu vào code, ảnh chụp màn hình hoặc log.

`.env`:

~~~dotenv
WEB_PORT=8080
~~~

`WEB_PORT` chỉ phục vụ **nội suy Compose** cho host port. File `.env` không tự đưa toàn bộ biến vào environment container và không phải kho secret an toàn.

### 6.2. API Python `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


API_NAME = os.environ.get("API_NAME", "security-lab-api")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def database_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health":
            ready = database_tcp_reachable()
            self.respond(200 if ready else 503, {
                "status": "ok" if ready else "db_unreachable"
            })
            return

        if path == "/info":
            self.respond(200, {
                "api": API_NAME,
                "api_port": 8000,
                "db_host": DB_HOST,
                "db_port": DB_PORT,
                "db_tcp_reachable": database_tcp_reachable(),
            })
            return

        self.respond(404, {"error": "not_found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API listening on container port 8000", flush=True)
    server.serve_forever()
~~~

API cố ý lắng nghe `0.0.0.0:8000` **trong container** để nhận request từ Nginx qua `app_net`. Điều này **không** đồng nghĩa host Docker tự publish port 8000. Chỉ có `frontend.ports` trong Compose mới tạo mapping host của lab.

Biến `DB_HOST=db` và `DB_PORT=5432` dành cho API kết nối database qua **network `data_net`**. Việc API có thể mở TCP không khẳng định PostgreSQL username/password, schema hoặc câu query đúng; bài này không cấp database secret cho API vì demo không cần đăng nhập SQL.

### 6.3. Nginx reverse proxy `frontend/nginx.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
        proxy_pass http://api:8000/;
    }
}
~~~

Nginx gọi `api:8000` qua Docker DNS của `app_net`. Cấu hình `location /api/` kết hợp `proxy_pass http://api:8000/;` (có dấu slash sau port) khiến request browser `GET /api/info` được forward tới backend path **`/info`**. Nếu bỏ dấu slash sau hostname/port mà không hiểu ngữ nghĩa rewrite, API có thể nhận `/api/info` và trả 404.

**Nginx chỉ có app_net, không có data_net.** Nếu ai đó vô tình viết `proxy_pass http://db:5432/;`, đây vừa là sai protocol, vừa không phù hợp topology; không nên sửa bằng cách đưa frontend vào mọi mạng cho “dễ chạy”.

### 6.4. Trang web `frontend/index.html`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Compose network security lab</title>
</head>
<body>
  <h1>Frontend: chỉ publish một cổng</h1>
  <p>Trình duyệt gọi API bằng đường dẫn tương đối <code>/api/info</code>.</p>
  <pre id="result">Đang kết nối...</pre>

  <script>
    async function load() {
      const output = document.getElementById("result");
      try {
        const response = await fetch("/api/info");
        const json = await response.json();
        if (!response.ok) {
          throw new Error("HTTP " + response.status);
        }
        output.textContent = JSON.stringify(json, null, 2);
      } catch (error) {
        output.textContent = "Request failed: " + error.message;
      }
    }
    load();
  </script>
</body>
</html>
~~~

Không dùng `fetch("http://api:8000/info")` trong JavaScript chạy ở browser: hostname `api` thuộc Docker DNS của container, không phải DNS mà trình duyệt bình thường sử dụng. Với `fetch("/api/info")`, browser gửi request tới **cùng origin** nơi trang được tải; trong lab, đó là host published port của Nginx.

Sử dụng same-origin proxy giúp tránh cần một public API port riêng chỉ để JavaScript gọi backend. Tuy vậy, **same-origin không tự thay authentication/authorization hoặc phòng chống CSRF**. Mọi endpoint nghiệp vụ thật vẫn phải kiểm tra danh tính và quyền.

## 7. Compose YAML đầy đủ: chỉ publish frontend

Nội dung `compose.yaml`:

~~~yaml
name: security-net-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /opt/app
    command: ["python", "-u", "/opt/app/app.py"]
    environment:
      API_NAME: "security-lab-api"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api/app.py:/opt/app/app.py:ro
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
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    stop_grace_period: 15s

  frontend:
    image: nginx:1.27-alpine
    volumes:
      - ./frontend/nginx.conf:/etc/nginx/conf.d/default.conf:ro
      - ./frontend/index.html:/usr/share/nginx/html/index.html:ro
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  probe_app:
    image: python:3.12-alpine
    profiles:
      - tools
    command: ["python", "-c", "print('probe_app ready')"]
    networks:
      - app_net
    restart: "no"

  probe_data:
    image: python:3.12-alpine
    profiles:
      - tools
    command: ["python", "-c", "print('probe_data ready')"]
    networks:
      - data_net
    restart: "no"

networks:
  app_net: {}
  data_net:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Lưu ý thực hành:** những image/tags trên là ví dụ minh họa. Ở môi trường có yêu cầu chuỗi cung ứng, cần kiểm tra image provenance, cập nhật bảo mật và pin digest/version theo chính sách; không coi tag `alpine` hoặc việc không publish port là đủ để một hệ thống production an toàn.

### Bảng rà soát từng service

| Service | Có `ports`? | Network | Secret / volume | Lý do |
| --- | --- | --- | --- | --- |
| `frontend` | **Có**, host loopback → 80 | `app_net` | Read-only static/config bind | Điểm vào cho browser trên host. |
| `api` | **Không** | `app_net`, `data_net` | Read-only mã nguồn | Nhận từ frontend và tiếp cận DB. |
| `db` | **Không** | Chỉ `data_net` | `db_password` và `db_data` | Lưu dữ liệu, không có yêu cầu host truy cập trực tiếp. |
| `probe_app` | Không | Chỉ `app_net` | Không có secret DB | Đóng vai client trong mạng ứng dụng. |
| `probe_data` | Không | Chỉ `data_net` | Không có secret DB | Kiểm thử network database bằng TCP khi được cấp membership. |

### Hai ý quan trọng về `secrets` và `volumes`

**Secret file**: top-level `secrets.db_password.file` trỏ đến nguồn file trên host/đường dẫn của môi trường Compose; service `db` được cấp secret tại target mặc định `/run/secrets/db_password`. Image PostgreSQL hỗ trợ `POSTGRES_PASSWORD_FILE` để đọc file password trong quá trình khởi tạo. Những service không khai báo `secrets: - db_password` **không được Compose cấp file secret đó** theo cấu hình lab.

**Named volume**: `db_data:/var/lib/postgresql/data` giữ dữ liệu database qua `stop`, `start` và `down` thông thường. **Không dùng `docker compose down --volumes` để sửa lỗi mạng/cổng**, vì có thể xóa dữ liệu đang cần. Nếu đã khởi tạo PostgreSQL trên volume cũ, thay password file không tự đổi password SQL của role đã tồn tại.

### Phạm vi `data_net.internal: true`

`db` chỉ tham gia `data_net`, còn `api` có hai network. Khi dùng network internal trên Docker Engine hỗ trợ, database chỉ cần nhận kết nối nội bộ theo topology; API có thể nối tới nó. Nhưng `api` vẫn có đường mạng khác qua `app_net`, vì vậy **không suy rằng toàn bộ ứng dụng đã bị cắt hoàn toàn khỏi Internet**. Cần kiểm tra thực tế egress, host policy và platform trước khi đưa ra kết luận bảo mật.

## 8. Preflight: kiểm tra dữ liệu nguồn và mô hình trước khi `up`

Trong thư mục `compose-security-net-lab`:

~~~bash
test -f ./api/app.py
test -f ./frontend/nginx.conf
test -f ./frontend/index.html
test -s ./secrets/db_password.txt
docker compose version
docker compose --profile tools config -q
docker compose --profile tools config
~~~

Trong shell tương tác, một lệnh `test` trả lỗi **không tự ngăn** bạn gõ các lệnh sau. Trong CI, dùng shell script có kiểm tra exit code/`set -e` phù hợp; không khởi động stack nếu thiếu file hoặc secret.

Đặc biệt kiểm tra kết quả `config`:

- Chỉ `services.frontend.ports` có host publish; không có `services.api.ports` hoặc `services.db.ports`.
- `host_ip` của frontend được chuẩn hóa thành `127.0.0.1`.
- `api.networks` chứa cả `app_net` và `data_net`.
- `frontend.networks` chỉ chứa `app_net`.
- `db.networks` chỉ chứa `data_net`.
- `networks.data_net.internal` là `true`.
- `db.secrets` có `db_password`, còn frontend/probes không có grant secret.
- `db.volumes` chứa named volume cho PGDATA, không phải host source cần chia sẻ.

`docker compose config -q` có thể xác minh mô hình cú pháp nhưng **không chứng minh network isolation đang được thực thi bởi Engine**. Sau `up` phải xem container runtime, port bindings và network membership.

### Đường dẫn bind mount và quyền file

Với `./api/app.py:/opt/app/app.py:ro`, Python chạy UID `10001` cần đọc được file trên host thông qua bind mount. Nếu file mode/ACL không cho đọc, API có thể không khởi động. Khắc phục bằng quyền tối thiểu phù hợp, không mặc định chuyển sang chạy root hay `chmod -R 777`.

Docker Desktop chia sẻ file host qua Linux VM, còn remote Engine đọc source từ filesystem mà daemon có quyền truy cập. Khi nghi ngờ file không tồn tại, xem Docker context và source path sau `docker compose config`.

## 9. Khởi động và xác minh cổng public duy nhất

~~~bash
docker compose up -d --wait db api frontend
docker compose ps -a
docker compose logs --tail=60 db
docker compose logs --tail=60 api
docker compose logs --tail=60 frontend
~~~

Với Compose CLI hỗ trợ `--wait`, lệnh chờ service running/healthy; nếu không hỗ trợ, dùng `docker compose up -d db api frontend` rồi theo dõi `ps`/`logs`.

Nếu mọi nguồn đã đúng, thứ tự logic:

1. Database khởi tạo nếu PGDATA chưa có dữ liệu; healthcheck PostgreSQL báo sẵn sàng nhận kết nối theo `pg_isready`.
2. API khởi động, kiểm tra TCP `db:5432` và healthcheck trả 200.
3. Nginx khởi động sau API healthy và đọc cấu hình `proxy_pass http://api:8000/`.
4. Host có **một port mapping được cấu hình** thuộc service `frontend`: `127.0.0.1:8080` đến Nginx container port 80.

Dùng:

~~~bash
docker compose ps
docker compose port frontend 80
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/info
curl -i http://127.0.0.1:8080/api/health
~~~

Với `WEB_PORT=8080`, `/api/info` dự kiến trả JSON tương tự:

~~~json
{
  "api": "security-lab-api",
  "api_port": 8000,
  "db_host": "db",
  "db_port": 5432,
  "db_tcp_reachable": true
}
~~~

Trong browser, mở `http://127.0.0.1:8080/`. Trang JavaScript gọi `/api/info` qua **cùng origin**; Nginx proxy nội bộ đến `api:8000/info`. Browser không cần phân giải hostname `api` và không cần API publish host port.

**Không dùng `curl http://127.0.0.1:8000` thành công/thất bại như bằng chứng duy nhất.** Nếu trên host có chương trình khác lắng nghe port 8000, request ấy có thể nhận dữ liệu của **service khác**. Điều cần đối chiếu là Compose model + host port bindings của đúng container/API project.

## 10. Kiểm tra runtime: published ports và network membership

### 10.1. `docker compose ps` và `docker inspect`

~~~bash
docker compose ps -a
docker compose ps -q frontend
docker compose ps -q api
docker compose ps -q db
~~~

Lấy ID thực của từng container, rồi:

~~~bash
docker container inspect <FRONTEND_CONTAINER_ID>
docker container inspect <API_CONTAINER_ID>
docker container inspect <DB_CONTAINER_ID>
~~~

Tìm những vùng thông tin quan trọng:

| Nơi đọc | Trường thường thấy | Mục đích kiểm tra |
| --- | --- | --- |
| Frontend inspect | `HostConfig.PortBindings` / `NetworkSettings.Ports` | Có host binding loopback đúng port. |
| API inspect | `HostConfig.PortBindings` | Không publish port API ở host. |
| DB inspect | `HostConfig.PortBindings` | Không publish PostgreSQL ra host. |
| Mỗi container inspect | `NetworkSettings.Networks` | Container đang tham gia đúng `app_net`/`data_net`. |
| DB inspect | `Mounts` | Named volume PGDATA và file secret/mount theo implementation. |
| Mỗi container inspect | `Config.Env` | Chỉ dùng để kiểm tra biến không nhạy cảm; tránh làm lộ secrets. |

`<..._CONTAINER_ID>` là chỗ giữ chỗ, không chạy nguyên văn. Container image có thể khai báo metadata `ExposedPorts`, ví dụ PostgreSQL `5432/tcp`. **`ExposedPorts` không đồng nghĩa có host `PortBindings`.** Hãy phân biệt “container advertises/exposes” với “Docker published host port”.

### 10.2. Inspect network do Compose tạo

Với tên project `security-net-lab`, network mặc định do Compose tạo thường có tên chứa project:

~~~bash
docker network ls --filter "label=com.docker.compose.project=security-net-lab"
docker network inspect security-net-lab_app_net
docker network inspect security-net-lab_data_net
~~~

Tên runtime có thể khác nếu người vận hành đã đặt `-p`, thay network `name:` hoặc dùng external network. Hãy **lấy tên thực từ `docker network ls`** trước khi inspect.

Trong output, kiểm tra:

- `app_net` có `frontend` và `api` (thêm `probe_app` khi đang chạy).
- `data_net` có `api` và `db` (thêm `probe_data` khi đang chạy).
- `frontend` không có endpoint trên `data_net`.
- Network `data_net` có thuộc tính `Internal` theo Engine hỗ trợ.
- Các IP của container có thể thay đổi và **không nên được hard-code** vào proxy hoặc application config.

Nếu một container xuất hiện trên network ngoài dự kiến, xem lại Compose file cuối, `network_mode`, các override `-f`, profile và các thao tác `docker network connect` thủ công đã thực hiện.

## 11. Phép thử cho phép: proxy tới API trên `app_net`

Nginx chạy trong container frontend nhưng không có host port riêng cho API. Để chứng minh app-to-app traffic:

~~~bash
docker compose --profile tools run --rm --no-deps probe_app \
  python -c "import socket; print(socket.getaddrinfo('api',8000,type=socket.SOCK_STREAM)[0][4])"
~~~

Lệnh chạy Python trong container `probe_app` thuộc `app_net`. Docker DNS có thể phân giải tên `api` thành địa chỉ hiện tại trong network đó. IP in ra chỉ để quan sát, **không dùng làm cấu hình lâu dài**.

Thử HTTP thực tế từ probe:

~~~bash
docker compose --profile tools run --rm --no-deps probe_app \
  python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/info', timeout=3).read().decode())"
~~~

Kỳ vọng nhận JSON từ API. Lệnh này **không** đi qua host published port hoặc Nginx; nó đi trực tiếp qua Docker network.

Một phép thử bổ sung từ frontend:

~~~bash
docker compose exec frontend nginx -t
docker compose exec frontend wget -qO- http://api:8000/info
~~~

Nếu image Nginx ở phiên bản đang dùng có tiện ích `wget`, lệnh thứ hai in JSON. Nếu công cụ không có, dùng `probe_app`; **không cần cài package mới vào container frontend** chỉ để debug.

### Vì sao Nginx không cần secret PostgreSQL?

Nginx chỉ cần host và port của API. Dù nó có thể gửi HTTP request tới API, nó không cần database password và không nằm trên `data_net`. Nếu API thật sự thực hiện SQL, chỉ API/worker được cấp credential tương ứng, với quyền SQL tối thiểu theo nhu cầu nghiệp vụ. Không cấp secret cho frontend chỉ vì “cùng ứng dụng”.

## 12. Phép thử không cho phép: probe ở app network không có đường data network

Chạy từ `probe_app`:

~~~bash
docker compose --profile tools run --rm --no-deps probe_app \
  python -c "import socket; print(socket.getaddrinfo('db',5432,type=socket.SOCK_STREAM))"
~~~

**Dự kiến trên Docker network thông thường:** probe chỉ thuộc `app_net` nên Docker DNS của mạng đó **không có endpoint `db`**; Python báo lỗi phân giải hostname hoặc không tìm được endpoint mong muốn. Đây là **phép thử cố ý thất bại**.

Điểm quan trọng:

- Nếu hệ thống có DNS bên ngoài trả về một tên `db` tình cờ trùng, đầu ra có thể không đơn giản là NXDOMAIN. Hãy dựa thêm vào **`docker network inspect`** để xác minh đúng network membership.
- Phép thử này không khẳng định mọi packet từ probe đến mọi IP database đều bất khả thi trước mọi quyền/host firewall. Nó kiểm tra khả năng phân giải/tiếp cận service bằng topology Compose đã cấu hình.
- Không dùng một kết quả DNS lỗi để kết luận dữ liệu DB đã được bảo vệ đủ. PostgreSQL vẫn cần auth, quyền SQL, backup và chính sách network/host phù hợp.

### Chứng minh peer được cấp đúng network có thể tiếp cận DB

Chạy probe **đã được gắn vào `data_net`**:

~~~bash
docker compose --profile tools run --rm --no-deps probe_data \
  python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); print('DB TCP connected'); s.close()"
~~~

Dự kiến in:

~~~text
DB TCP connected
~~~

Điều này chứng minh **việc tham gia data_net tạo đường TCP tới DB**. Nhưng `probe_data` không được cấp secret, vì vậy **không có bằng chứng probe đăng nhập và thực hiện SQL thành công**. TCP reachability và authentication là hai lớp riêng biệt.

**Bài học bảo mật:** đừng cho một container tham gia network DB nếu không có nhu cầu. Khi được nối vào network, nó có thể thử kết nối tới socket DB và những service cùng network khác; phân quyền SQL/secret là lớp bảo vệ tiếp theo.

## 13. Các biến thể sai để thấy bề mặt truy cập thay đổi

Các thí nghiệm trong mục này chỉ dành cho **lab riêng có thể xóa**, không áp dụng nguyên văn vào stack chứa dữ liệu thật.

### 13.1. Sai: publish PostgreSQL lên mọi interface để “API thấy DB”

Đoạn cấu hình không nên thêm khi chỉ API cần DB:

~~~yaml
services:
  db:
    ports:
      - "5432:5432"
~~~

Nếu Engine cho phép, Docker có thể mở host port 5432 rộng hơn dự kiến theo mặc định binding. Điều này **không cần thiết** cho API: API dùng `db:5432` trên `data_net`.

Rủi ro:

- Cổng DB có thể tiếp cận được từ host/LAN hoặc mạng rộng hơn khi routing/firewall cho phép.
- Người vận hành có thể quên authentication/TLS hoặc cấu hình PostgreSQL phù hợp trước khi dịch vụ được phát hiện.
- Cổng host 5432 có thể xung đột với PostgreSQL khác đang chạy.
- Khi copy Compose file sang CI hoặc máy đồng đội, phạm vi host networking có thể khác.
- Phải bảo vệ thêm database port mặc dù nghiệp vụ ban đầu không yêu cầu truy cập từ ngoài.

Nếu có nhu cầu phát triển dùng `psql` trên host, lựa chọn giới hạn hơn là một **override riêng cho dev**:

~~~yaml
services:
  db:
    ports:
      - "127.0.0.1:5433:5432"
~~~

Khi ấy, client trên host gọi `127.0.0.1:5433`, còn API trong `data_net` vẫn dùng `db:5432`. Đây không phải thay đổi bắt buộc trong lab chính. Vẫn cần kiểm tra Docker version, host firewall và quyền database; localhost bind không phải cơ chế auth.

### 13.2. Sai: nối frontend vào network dữ liệu

Đoạn cấu hình dưới đây mở rộng membership:

~~~yaml
services:
  frontend:
    networks:
      - app_net
      - data_net
~~~

Nếu áp dụng, frontend có thể có đường network trực tiếp tới `db`, làm mất một ranh giới phân tầng không cần thiết. Việc Nginx có gọi DB hay không vẫn phụ thuộc tiến trình/cấu hình, nhưng **khả năng tiếp cận TCP** có thể được mở rộng.

Hướng sửa đúng không phải chỉ thêm `expose` trên DB. Hãy **bỏ `data_net` khỏi frontend** và để API là service cần truy cập database. Duy trì auth trên DB và API vì network segmentation không kiểm tra được quyền nghiệp vụ.

### 13.3. Sai: dùng `localhost` để thay DNS service

Ví dụ Nginx proxy:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:8000/;
}
~~~

Ở trong Nginx container, `127.0.0.1` trỏ về **chính Nginx**, không phải API. Browser có thể nhận `502 Bad Gateway` khi Nginx không tìm thấy upstream. Không nên “chữa” bằng cách publish API trên host chỉ để Nginx đi vòng qua host; với network chung, dùng `http://api:8000/`.

### 13.4. Sai: tin rằng `expose` cấm mọi cổng khác

~~~yaml
services:
  api:
    expose:
      - "8000"
~~~

Điều này không tạo rule từ chối mọi traffic đến những port khác. Nếu app/debug service trong container vẫn lắng nghe trên các interface, peer cùng network có thể tiếp cận theo network policy thực tế. Để giảm attack surface, **tắt debug listener không cần thiết**, dùng auth, chia network theo nhu cầu và đánh giá firewall/chính sách mạng của môi trường.

### 13.5. Sai: thêm `network_mode: host` để tránh lỗi DNS

`network_mode: host` thay đổi topology mạng container theo chế độ host, khiến nhiều giả định về Compose service networking và `ports` không còn phù hợp. Nó không phải cách sửa DNS service `api`/`db`. Hãy xác định service nào ở network nào, kiểm tra tên/cổng, và chỉ dùng host networking nếu có một yêu cầu kỹ thuật riêng được review.

## 14. Network segmentation không thay bảo mật ứng dụng

Thiết kế mạng giúp giảm **đường TCP trực tiếp** nhưng không hiểu **người dùng, tenant hay quyền dữ liệu**. Cần kết hợp:

| Lớp | Ví dụ kiểm soát | Điều Compose network không giải quyết |
| --- | --- | --- |
| Ingress | Chỉ publish frontend, reverse proxy, TLS, firewall | Route public có endpoint nhạy cảm không được bảo vệ. |
| API identity | Session/token, authentication, authorization | Ai được phép đọc, ghi, xóa tài nguyên nghiệp vụ. |
| Database identity | User riêng theo app, password/secret, quyền SQL hạn chế | Query quá quyền hoặc SQL injection từ API đã có credential. |
| Container runtime | Non-root, read-only mount, drop capabilities, không mount Docker socket | Khai thác tiến trình container với quyền quá rộng. |
| Secrets | Cấp secret đúng service, tránh environment plaintext/log | Quyền đọc bí mật sau khi service đã bị chiếm quyền. |
| Data persistence | Named volume, backup, migration, transaction | Mất dữ liệu do lỗi ứng dụng hoặc `down --volumes`. |
| Observability | Network/HTTP logs, alerting, audit truy cập | Phát hiện một request độc hại đã qua ingress hợp lệ. |
| Host/platform | Engine updates, firewall, isolation, policy, access to Docker API | Đặc quyền quản trị host hoặc lỗ hổng kernel/container escape. |

Một ứng dụng có thể dùng mạng đúng mà vẫn lộ dữ liệu nếu API trả về secret trong `GET /info`. Ngược lại, một API có auth tốt vẫn không nên mở PostgreSQL port ra mọi interface khi chẳng có nhu cầu. Đây là lý do cần **defense-in-depth**.

### Tránh chia sẻ Docker socket cho service thông thường

Mount:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
~~~

có thể trao cho tiến trình trong container khả năng điều khiển Docker Engine theo quyền socket, bao gồm xem/thay đổi container khác hoặc truy cập tài nguyên nhạy cảm. **Không thêm mount socket** vào Nginx/API/worker chỉ để lấy danh sách container hoặc sửa network lúc runtime. Khi cần automation có quyền quản trị, phải cách ly và đánh giá quyền như một hệ thống đặc quyền.

## 15. Network nhiều file Compose và những cấu hình bị giữ lại ngoài ý muốn

Trong thực tế, project thường dùng `compose.yaml` cùng `compose.dev.yaml` hoặc `compose.prod.yaml`. Docker Compose **merge theo quy tắc của từng trường**, không tự thay toàn bộ service trong file sau.

Giả sử file nền chứa:

~~~yaml
services:
  db:
    ports:
      - "127.0.0.1:5433:5432"
~~~

và file prod chỉ viết:

~~~yaml
services:
  db:
    networks:
      - data_net
~~~

**Không thể suy rằng cổng host 5433 đã được xóa** chỉ vì prod không nhắc lại `ports`. Cổng nền có thể tiếp tục tồn tại trong mô hình đã merge. Tương tự, network membership được kế thừa có thể khiến service vẫn tham gia network rộng hơn dự kiến.

Vì vậy phải kiểm tra bằng **đúng bộ file triển khai**:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config -q
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Các file `compose.prod.yaml` trong đoạn trên là **ví dụ kiến trúc**; không phải file cần tạo cho lab chính. Với phiên bản Compose hỗ trợ, `!reset` và `!override` có thể hữu ích khi muốn xóa/thay toàn bộ một trường; ví dụ `ports: !reset []` hoặc `ports: !override [...]`. **`!override` cần Docker Compose phiên bản hỗ trợ (từ 2.24.4 theo đặc tả triển khai tương ứng)** và phải được kiểm tra trên CLI thực tế.

Một cách ít phụ thuộc custom tag hơn là **đưa mọi cổng debug và bind mount dev vào file dev riêng**, để file nền tối thiểu không có host publish không cần thiết. File prod không ghép file dev, nhờ vậy không phải “xóa” cấu hình không được khai báo ở nền.

### Không kiểm tra một bộ file rồi deploy bộ file khác

Nếu review bằng:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

nhưng vận hành bằng:

~~~bash
docker compose up -d
~~~

bạn có thể đang tạo một mô hình khác, không giống bản vừa kiểm tra. Chuẩn hóa command trong script CI và dùng cùng thứ tự file, project name, profiles và nguồn environment cho `config`, `up`, `ps`, `inspect` và `down`.

## 16. Phân biệt lỗi DNS, cổng và phân đoạn mạng

Khi một kết nối thất bại, trước tiên cần xác định **client đang chạy ở đâu** và **đã tới lớp nào**.

| Triệu chứng | Lớp sai có thể gặp | Bước kiểm tra |
| --- | --- | --- |
| Browser không mở được `127.0.0.1:8080` | Frontend không chạy, host port không bind, port thay đổi | `docker compose ps`, `port frontend 80`, logs Nginx. |
| Browser từ máy khác không mở được host loopback | `127.0.0.1` trỏ về máy khác | Xác định host/route, không tự mở `0.0.0.0` nếu chưa bảo vệ. |
| Browser gọi `http://api:8000` bị DNS error | Browser không tham gia Docker DNS | Dùng `/api/info` qua Nginx/public endpoint. |
| Nginx `502 Bad Gateway` | API down, sai upstream, DNS cache hoặc network | Kiểm tra `api:8000` từ frontend/probe. |
| `GET /api/info` trả 404 nhưng probe `/info` trả 200 | Nginx path rewrite sai | Kiểm tra dấu slash của `proxy_pass`. |
| Probe `app_net` không resolve `db` | Không cùng network dữ liệu, theo thiết kế | Kiểm tra membership; **không sửa** nếu app probe không cần DB. |
| Probe `data_net` không kết nối `db:5432` | DB down, TCP/listen/network sai | `ps`, `logs db`, healthcheck, `network inspect`. |
| Database healthy nhưng API trả lỗi DB | DB chỉ chấp nhận TCP, config API sai, endpoint tạm lỗi | Đọc `DB_HOST`/`DB_PORT` và test từ API. |
| DB có `5432/tcp` trong image inspect và tưởng public | Nhầm `ExposedPorts` với `PortBindings` | Xem `HostConfig.PortBindings` và `NetworkSettings.Ports`. |
| Xóa `db.ports` trong override nhưng host port vẫn còn | Port kế thừa sau Compose merge | Chạy `config` với đúng bộ `-f`, sửa cấu trúc file. |
| Sửa `ports` nhưng runtime chưa đổi | Chỉ `restart` container cũ | Dùng `up -d` để áp dụng/recreate rồi inspect. |
| Container không giải quyết tên service sau recreate | Cache DNS/upstream hoặc network đổi | Kiểm tra runtime mạng; reload proxy nếu cần. |
| `data_net.internal` nhưng API vẫn truy cập Internet | API có `app_net` là network khác | Kiểm tra toàn bộ mạng, route, policy; đừng suy từ một flag. |
| Container có thể truy cập DB dù không cấp secret | TCP access khác database authentication | Test quyền SQL riêng; hạn chế network membership. |
| Host port đang bị chiếm | Process/project khác dùng cổng | Đổi `WEB_PORT`, giữ loopback, xem port thực. |
| DB mất dữ liệu sau khi “reset network” | Dùng `down --volumes` hoặc đổi named volume | Kiểm tra volume/backup, không xóa dữ liệu để sửa DNS. |

### Lệnh chẩn đoán theo thứ tự

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=80 frontend
docker compose logs --tail=80 api
docker compose logs --tail=80 db
docker compose port frontend 80
docker network ls --filter "label=com.docker.compose.project=security-net-lab"
docker stats --no-stream
~~~

`docker stats` giúp quan sát liệu CPU/memory pressure có làm service unhealthy/timeout, nhưng nó không xác minh chính sách mạng. Khi cần, kiểm tra `NetworkSettings.Networks` và `HostConfig.PortBindings` trong container inspect với ID thật.

### Lỗi auth không phải lỗi network

Nếu PostgreSQL từ chối password của API thật dù `db:5432` kết nối TCP thành công, **đó không phải bằng chứng Docker DNS sai**. Hãy xem secret target, SQL user, password rotation và quyền DB. Tăng port publish hoặc nối thêm network không sửa được authentication failure.

## 17. Vận hành khi container bị recreate hoặc thay cấu hình

Các thay đổi có vòng đời khác nhau:

| Thay đổi | Cách áp dụng thường dùng | Điều phải kiểm chứng |
| --- | --- | --- |
| Sửa `frontend/index.html` đang bind mount | Reload browser | Browser gửi đúng `/api/info`. |
| Sửa `frontend/nginx.conf` đang bind | `nginx -t` rồi reload Nginx, hoặc restart phù hợp | Upstream `api:8000` và path rewrite đúng. |
| Sửa `api/app.py` đang bind | Restart/recreate API process (lab không có hot reload) | API mới phục vụ `/info` và healthcheck. |
| Đổi `WEB_PORT` | `docker compose up -d frontend` | Host binding mới được Engine áp dụng. |
| Bỏ `db.ports` | `docker compose up -d db` để áp dụng cấu hình; kiểm tra recreate | Không còn binding DB trên đúng container/project. |
| Đổi `networks` của service | `docker compose up -d <service>` | Membership runtime theo thiết kế. |
| Đổi database password trên volume đã có | Quy trình rotation SQL + secrets | Không coi thay file là đổi password role đã tồn tại. |
| Đổi network internal mode | Thẩm định tác động kết nối và áp dụng network/container theo khả năng Compose | Runtime network thực có `Internal` và không làm hỏng dependency. |

**Không suy rằng `docker compose restart` áp dụng mọi thay đổi YAML**: restart thường chỉ khởi động lại container đã được tạo, còn `ports`/`networks`/environment cần được Compose áp dụng qua create/recreate khi thay đổi cấu hình. Hãy đối chiếu ID và inspect sau `up`.

### Nginx có thể giữ IP upstream khi API đổi container

Khi Nginx đọc `proxy_pass http://api:8000/;`, hành vi phân giải hostname phụ thuộc cấu hình/vòng đời Nginx. Nếu API bị recreate và được cấp IP khác, Nginx có thể tiếp tục giữ địa chỉ cũ cho đến khi reload hoặc dùng cơ chế dynamic DNS resolution thích hợp.

Thử trên lab:

~~~bash
docker compose up -d --force-recreate api
docker compose ps -a
curl -i http://127.0.0.1:8080/api/info
~~~

Nếu nhận 502 nhưng API healthy, kiểm tra:

~~~bash
docker compose logs --tail=80 frontend
docker compose exec frontend nginx -t
docker compose exec frontend nginx -s reload
curl -i http://127.0.0.1:8080/api/info
~~~

Đây là kiểm thử khả năng phục hồi DNS/proxy, **không có nghĩa API phải publish host port khi bị recreate**. Trong production cần thiết kế proxy discovery, thời gian drain, health và rolling deployment phù hợp.

## 18. Dọn lab mà không làm mất dữ liệu

Sau khi kết thúc:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=security-net-lab"
~~~

Với `down` thông thường, Compose dừng/xóa container và network project nhưng **không tự xóa named volume `db_data`**. Lần khởi động sau có thể dùng lại PostgreSQL data directory đã tạo.

Ngược lại:

~~~bash
docker compose down --volumes
~~~

có thể xóa named volume và khiến dữ liệu PostgreSQL mất. **Không sử dụng lệnh này như một cách “tắt port nguy hiểm” hoặc “làm sạch network”**, vì không liên quan tới nguyên nhân cấu hình và có rủi ro mất dữ liệu.

Nếu cần tạo lại lab thật sự từ đầu, chỉ làm vậy khi đã chắc chắn project/volume hoàn toàn dùng cho bài thực hành và không chứa dữ liệu cần giữ. Với hệ thống thật, phải có backup, migration và thủ tục kiểm soát thay đổi trước khi xóa storage.

## 19. Checklist bảo mật Compose trước khi CI/deploy

Một checklist có thể áp dụng cho review pull request hoặc pipeline:

~~~text
[ ] Đã liệt kê tất cả inbound flows thật sự cần: ai → service nào → port nào.
[ ] Chỉ các service edge/ingress cần thiết có ports publish ra host.
[ ] Host IP của từng port được chỉ định rõ; không vô ý dùng wildcard.
[ ] Không publish PostgreSQL/Redis/queue/debug port nếu không có nhu cầu.
[ ] Không coi expose hoặc Dockerfile EXPOSE là firewall.
[ ] App và data services thuộc đúng user-defined networks.
[ ] Frontend không tham gia network database nếu nghiệp vụ không cần.
[ ] Đã đánh giá internal: true và giới hạn với service đa network.
[ ] Không sử dụng network_mode: host/privileged/Docker socket ngoài yêu cầu được duyệt.
[ ] Chỉ service cần thiết được cấp secrets và volume nhạy cảm.
[ ] Các service có authentication và authorization ở lớp ứng dụng/database.
[ ] Host firewall, TLS và IP routing phù hợp vị trí triển khai.
[ ] Có healthcheck và kiểm thử end-to-end cho route public qua proxy.
[ ] Đã thử negative case: service không có membership không thấy data endpoint.
[ ] Đã chạy config bằng đúng tập -f/profile/project/env của deployment.
[ ] Đã xác minh PortBindings/NetworkSettings trên container và network thực.
[ ] Biết kế hoạch rotate secret, recreate service, proxy reload và crash recovery.
[ ] Cleanup không xóa named volume chứa dữ liệu cần bảo vệ.
~~~

Một policy CI tự động có thể đọc **mô hình Compose cuối ở dạng JSON** (tùy CLI hỗ trợ) rồi so với allowlist/denylist: service nào được có `ports`, cổng host nào được phép, `host_ip` nào được chấp nhận, membership network nào là hợp lệ và service nào được nhận secrets. **Không chỉ grep một chuỗi trong file gốc**, vì Compose có interpolation và merge nhiều file; YAML trông an toàn có thể ra mô hình cuối khác dự kiến.

### Vẫn cần xác minh ở runtime đích

Một pipeline có thể kiểm tra cấu hình nhưng runner/Engine đích mới quyết định việc tạo bridge, port bindings, IPv6 hoặc `internal` thật sự. Trên Docker Desktop, môi trường Linux VM có đường đi khác Linux host trực tiếp; trên rootless/remote Engine còn có giới hạn triển khai riêng. Vì vậy:

~~~text
Review YAML → docker compose config → deploy test → inspect bindings
→ test allowed flow → test denied flow → review logs → deploy thật
~~~

Đó là quy trình phát hiện cấu hình mở rộng bề mặt truy cập ngoài ý muốn trước khi phát hành.

## 20. Bài tập thực hành

**Bài 1 — Ma trận truy cập.** Với ba service `frontend`, `api`, `db`, hãy vẽ bảng ai cần nói chuyện với ai và cổng đích. Vì sao frontend thường không cần đường TCP trực tiếp tới PostgreSQL?

**Bài 2 — Phân biệt cổng.** Giải thích khác biệt giữa ứng dụng bind `0.0.0.0:8000` trong container, `expose: ["8000"]`, Dockerfile `EXPOSE 8000` và `ports: ["127.0.0.1:8080:80"]`. Cái nào tạo host binding?

**Bài 3 — Dựng lab.** Tạo `compose.yaml`, Nginx config, HTML, Python API và secret file. Chạy `docker compose config -q`, `up -d --wait`, mở `http://127.0.0.1:8080/` và ghi lại browser request URL của `/api/info`.

**Bài 4 — Audit published ports.** Dùng `docker compose ps`, `port frontend 80` và `docker inspect` xác nhận chỉ frontend publish host port. Vì sao `ExposedPorts` trong image DB chưa đủ để kết luận DB công khai?

**Bài 5 — Đọc network membership.** Dùng `docker network ls` và `docker network inspect` để ghi lại các container tham gia `app_net` và `data_net`. Service nào dual-homed và vì sao?

**Bài 6 — Thử client được phép.** Chạy `probe_app` gọi `http://api:8000/info`. Request dùng port host hay container? Có đi qua Nginx không?

**Bài 7 — Thử client không được nối data network.** Dùng `probe_app` phân giải `db`. Dự kiến ra sao? Tại sao phải đối chiếu network membership thay vì chỉ dựa vào một lỗi DNS?

**Bài 8 — Chủ động cấp data membership.** Dùng `probe_data` mở TCP `db:5432`. Vì sao việc TCP thành công không chứng minh probe có thể đăng nhập SQL nếu không có credential?

**Bài 9 — `internal: true`.** Giải thích lợi ích của `data_net.internal: true` và ba giới hạn quan trọng. API thuộc cả hai network có nhất thiết bị chặn mọi outbound traffic không?

**Bài 10 — Sửa một lỗi `localhost`.** Trong Nginx thay `proxy_pass http://api:8000/;` bằng `http://127.0.0.1:8000/;`. Browser có thể thấy lỗi gì? Vì sao hướng sửa đúng là quay về DNS service, không cần publish port API?

**Bài 11 — Reverse proxy path rewrite.** So `proxy_pass http://api:8000/;` với `proxy_pass http://api:8000;` ở `location /api/`. Hãy dự đoán backend path khi browser gọi `/api/info` và lý do một biến thể có thể trả 404.

**Bài 12 — Host loopback và LAN.** Tại sao `127.0.0.1:8080:80` phù hợp cho dev trên host, còn `8080:80` có thể làm rộng phạm vi truy cập? Nếu cần người dùng LAN, phải đánh giá thêm những biện pháp bảo vệ nào?

**Bài 13 — Xử lý DB port không cần thiết.** Một đồng đội thêm `5432:5432` cho PostgreSQL chỉ vì API không kết nối được. Bạn sẽ kiểm tra Docker DNS, `DB_HOST`, cổng nội bộ, network và DB logs ra sao trước khi xem xét publish?

**Bài 14 — Chống “lộ port” do merge.** File dev nền có `db.ports`, file prod chỉ sửa `networks`. Vì sao không thể suy cổng host đã biến mất? Hãy dùng `docker compose -f ... -f ... config` để kiểm tra model cuối và đề xuất base tối thiểu + override dev/prod.

**Bài 15 — Least privilege.** Tại sao `frontend` không được cấp `db_password` trong lab? Nếu API sau này phải thực hiện SQL, những nguyên tắc cấp secret, user SQL và auth cần thêm là gì?

**Bài 16 — Container đặc quyền.** Giải thích rủi ro của `privileged: true`, `network_mode: host` và mount `/var/run/docker.sock` trong một kiến trúc cần phân tầng network. Vì sao network segmentation không còn đáng tin nếu container có quyền quản trị host/Engine?

**Bài 17 — Recreate và DNS cache.** Sau `docker compose up -d --force-recreate api`, probe gọi `api:8000` được nhưng Nginx vẫn 502. Bạn sẽ đọc log, kiểm tra upstream và reload Nginx thế nào để khôi phục route mà không mở host port API?

**Bài 18 — Xóa dữ liệu có đúng mục đích?** Một người đề xuất `docker compose down --volumes` để “reset lỗi network”. Nêu rủi ro với PostgreSQL và quy trình thay đổi network/cổng an toàn hơn.

**Bài 19 — CI network policy.** Viết checklist tự động cho stack: chỉ frontend được có `ports`, DB chỉ `data_net`, frontend không có `data_net`, API có hai network, `data_net.internal=true`, secret chỉ cấp cho DB và integration route `/api/info` vẫn hoạt động.

**Bài 20 — Đánh giá production.** Giả sử ứng dụng chuyển từ Docker Compose local sang môi trường được truy cập công khai. Bạn sẽ thay đổi ingress, public DNS/TLS, firewall, xác thực, database private connectivity, secrets và quan sát như thế nào mà không công bố mọi service?

**Tiêu chí đạt:** bạn phân biệt được port ứng dụng lắng nghe, `expose` và `ports`; hiểu host loopback so với wildcard binding; cấu hình được mạng ứng dụng và mạng dữ liệu tách biệt với service dual-homed; kiểm tra tên service DNS theo network; dùng `internal: true` đúng giới hạn; chứng minh luồng được phép/không được phép; và biết rằng network segmentation **không thay** auth, secrets, host security hoặc bảo vệ dữ liệu bền vững.

## Ghi nhớ

**Giới hạn cổng công bố và cô lập network phải xuất phát từ ma trận truy cập tối thiểu của ứng dụng.** Trong một stack Compose nhiều tầng, thường chỉ cần publish frontend/reverse proxy; Nginx gọi `api:8000` và API gọi `db:5432` qua **tên service và cổng nội bộ**, không cần host port riêng cho API/database. Dùng `127.0.0.1` khi chỉ cần truy cập từ host phát triển, và kiểm soát kỹ wildcard/IPv6/remote access khi triển khai. Chia `app_net` cho frontend–API và `data_net` cho API–DB; `internal: true` có thể bổ sung lớp cô lập nhưng không phải firewall tuyệt đối, đặc biệt với service tham gia nhiều network. Luôn xác minh cả `docker compose config`, `docker inspect`, network membership và các phép thử kết nối từ đúng vị trí; cuối cùng vẫn phải bảo vệ API bằng identity/authorization, bảo vệ DB bằng secrets/quyền SQL và giữ dữ liệu trong volume một cách có kiểm soát.
