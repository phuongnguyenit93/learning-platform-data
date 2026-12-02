# Cổng và truy cập

## Phân biệt ứng dụng bind 127.0.0.1 với 0.0.0.0 bên trong container

Khi chạy ứng dụng bằng Docker Compose, một lỗi rất phổ biến là **container đang chạy, healthcheck nội bộ có thể thành công, nhưng máy host hoặc một service khác vẫn không truy cập được API**. Người mới thường đổi cổng trong phần **ports** hoặc thử publish cổng ra mọi địa chỉ của host mà không sửa được lỗi. Nguyên nhân có thể nằm ở chính **địa chỉ IP mà tiến trình ứng dụng đang lắng nghe bên trong container**.

Hai cấu hình sau trông giống nhau nhưng có tác dụng rất khác nhau:

- Ứng dụng bind **127.0.0.1:8000**: chỉ lắng nghe trên **loopback IPv4 của chính network namespace container**.
- Ứng dụng bind **0.0.0.0:8000**: lắng nghe trên **mọi địa chỉ IPv4 cục bộ của container**, gồm loopback và địa chỉ của network interface được Docker gắn cho container.

Trong module **DEVOPS_DOCKER_COMPOSE**, mục tiêu là khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc và secrets; từ đó dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo. Bài này tập trung vào tầng **truy cập và cổng**, giải thích mối liên hệ giữa bind address của tiến trình, network nội bộ Compose và ánh xạ cổng ra host. Bạn sẽ tự chạy một lab có hai API giống nhau nhưng khác **BIND_HOST**, quan sát trạng thái, kiểm tra DNS/TCP rồi sửa lỗi đúng chỗ.

### 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **127.0.0.1**, **0.0.0.0**, IP riêng của container và địa chỉ host.
2. Giải thích tại sao **localhost** trong container không phải **localhost** của máy host hoặc của container khác.
3. Đọc cú pháp **ports: "HOST_IP:HOST_PORT:CONTAINER_PORT"** và phân biệt phía host với phía container.
4. Dự đoán service có truy cập được từ máy host và container cùng network khi ứng dụng bind **127.0.0.1** hoặc **0.0.0.0**.
5. Chẩn đoán tình huống **container healthy nhưng published port không hoạt động**.
6. Sửa đúng cấu hình ứng dụng, không nhầm với việc publish rộng ra **0.0.0.0** trên host.
7. Áp dụng nguyên tắc **chỉ publish cổng thực sự cần thiết**, kiểm soát dữ liệu và secrets trong stack nhiều service.

### 2. Địa chỉ bind thuộc về tiến trình, không thuộc về Compose

Khi một tiến trình server khởi động, nó thường gọi hệ điều hành để **bind** socket lên một địa chỉ và một cổng. Trong container dùng mạng bridge thông dụng, tiến trình có network namespace riêng, bao gồm loopback của nó và một hoặc nhiều interface do Docker cấp.

| Server bên trong container | Phạm vi lắng nghe IPv4 | Truy cập từ cùng container | Truy cập từ container khác cùng network |
|---|---|---|---|
| **127.0.0.1:8000** | Chỉ loopback của container đó | Có, khi gọi **127.0.0.1:8000** | **Không**, vì gói tin đến IP mạng của container, không đến loopback |
| **0.0.0.0:8000** | Tất cả địa chỉ IPv4 cục bộ của container | Có | **Có thể**, nếu cùng network, route hợp lệ và server đang hoạt động |
| **IP riêng của container:8000** | Một interface/IP cụ thể của container | Tùy đường gọi | Có thể từ mạng chứa interface đó, nhưng IP có thể đổi khi recreate |

**0.0.0.0 là địa chỉ wildcard khi bind socket**, không phải địa chỉ đích mà client nên gọi. Để kết nối, client dùng **tên service**, **network alias**, địa chỉ IP định tuyến được hoặc **host:published-port** tùy vị trí gọi. Không dùng **http://0.0.0.0:8000** làm hostname cấu hình cho một service phụ thuộc.

**127.0.0.1** là loopback IPv4. Trong mỗi network namespace khác nhau, **127.0.0.1** trỏ về chính namespace đó:

- Trên **máy host**, **127.0.0.1** trỏ về host.
- Trong container **api**, **127.0.0.1** trỏ về container api.
- Trong container **worker**, **127.0.0.1** trỏ về container worker, **không** phải container api.

Vì vậy khi một worker gọi API qua **api:8000**, Docker DNS phân giải **api** thành địa chỉ của endpoint trên network chung. Nếu tiến trình API chỉ bind **127.0.0.1:8000**, kết nối tới IP endpoint đó thường bị từ chối, dù API vẫn phục vụ request gửi tới loopback từ bên trong chính container API.

### 3. Ba lớp cần tách khi đánh giá khả năng truy cập

Hãy xét ba tầng:

~~~mermaid
flowchart LR
    Host["Máy host<br/>127.0.0.1:8082"] --> Publish["Docker publish port<br/>8082 → 8000"]
    Publish --> Interface["IP mạng của container api:8000"]
    Peer["Container worker<br/>api:8000"] --> Interface
    Interface --> Listener{"Ứng dụng có lắng nghe trên IP mạng đó?"}
    Listener -->|"BIND_HOST=0.0.0.0"| OK["Nhận kết nối"]
    Listener -->|"BIND_HOST=127.0.0.1"| FAIL["Không nhận kết nối qua interface đó"]
~~~

1. **Application bind:** server trong container mở socket ở đâu? Đây là câu hỏi về **BIND_HOST** hoặc tham số tương đương trong framework.
2. **Container networking:** các container có chung user-defined network không, và tên service có phân giải đúng địa chỉ không?
3. **Host port publishing:** Docker có publish **HOST_IP:HOST_PORT** tới **CONTAINER_PORT** để host truy cập không?

Thành công ở tầng trên không đảm bảo tầng dưới đã đúng. Ví dụ **docker compose ps** có thể báo port mapping **127.0.0.1:8082->8000/tcp**, trong khi tiến trình bên trong chỉ nghe **127.0.0.1:8000**; Docker có quy tắc chuyển tiếp cổng, nhưng tiến trình không lắng nghe trên IP đích của interface container.

**Published port không tạo ra listener mới bên trong container.** Docker chỉ chuẩn bị đường chuyển tiếp đến cổng container. Server vẫn phải lắng nghe trên địa chỉ mà đường chuyển tiếp đó có thể truy cập.

### 4. Đọc đúng cú pháp ports trong Compose

Giả sử service **api** có cấu hình:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8082:8000"
~~~

Ba thành phần của chuỗi trên:

~~~text
127.0.0.1 : 8082 : 8000
│           │      │
│           │      └── cổng đích BÊN TRONG container
│           └───────── cổng publish trên máy host
└───────────────────── địa chỉ IP bind trên máy host
~~~

**127.0.0.1 ở bên trái là địa chỉ của host**, không phải tham số yêu cầu ứng dụng trong container bind loopback. Đổi nó thành **0.0.0.0** chỉ thay đổi phạm vi cổng được publish trên host:

~~~yaml
ports:
  - "0.0.0.0:8082:8000"
~~~

Cấu hình này thường khiến cổng host lắng nghe trên mọi interface IPv4 phù hợp, có thể mở khả năng truy cập từ thiết bị khác qua địa chỉ mạng của host nếu firewall, route và môi trường cho phép. **Nó không sửa ứng dụng đang bind sai 127.0.0.1 bên trong container**, đồng thời có thể tạo rủi ro bảo mật không cần thiết.

Nếu bỏ phần **HOST_IP**:

~~~yaml
ports:
  - "8082:8000"
~~~

Docker thường publish cổng host theo địa chỉ mặc định của Engine/network; trong nhiều cấu hình đó là tất cả địa chỉ host phù hợp. Vì mục đích lab local, khai báo **127.0.0.1:8082:8000** rõ ràng hơn.

Với cú pháp long form, có thể viết tương đương:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - target: 8000
        published: "8082"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

| Trường | Nghĩa |
|---|---|
| **target** | Cổng của tiến trình trong container |
| **published** | Cổng trên host |
| **host_ip** | Địa chỉ IP trên host dùng để publish |
| **protocol** | **tcp** hoặc **udp** theo dịch vụ |

Mọi ví dụ của bài dùng **TCP**. Với UDP, kiểm tra kết nối và hành vi của ứng dụng khác TCP; không dùng lệnh **curl HTTP/TCP** để xác thực dịch vụ UDP.

**Luôn đặt chuỗi port mapping trong dấu nháy** để tránh sự mơ hồ khi YAML xử lý cú pháp có dấu hai chấm.

### 5. Phân biệt ports, expose và EXPOSE

Các cơ chế thường bị nhầm:

| Cơ chế | Nơi viết | Công dụng | Có sửa bind address của server? |
|---|---|---|---|
| **ports** | **compose.yaml** dưới service | Publish cổng container qua cổng host | **Không** |
| **expose** | **compose.yaml** dưới service | Khai báo cổng container dùng nội bộ; không publish cổng lên host | **Không** |
| **EXPOSE 8000** | **Dockerfile** | Metadata mô tả cổng mà image dự kiến sử dụng | **Không** |
| **BIND_HOST=0.0.0.0** hoặc tham số server tương đương | Cấu hình **tiến trình ứng dụng** | Yêu cầu ứng dụng lắng nghe trên mọi interface IPv4 cục bộ | **Có** |
| **networks** | **compose.yaml** dưới service | Quyết định container tham gia network nào | **Không** |

Trong user-defined network thông dụng, các container có thể kết nối nhau qua cổng mà tiến trình đang lắng nghe **ngay cả khi không khai báo expose hoặc ports**. **expose** không phải firewall hay ACL bảo mật. Để cách ly, cần thiết kế network membership, quyền truy cập ứng dụng, xác thực, firewall và secrets phù hợp.

Ví dụ database **postgres** có thể phục vụ API cùng network qua **db:5432** mà **không publish 5432 ra host**. Nhưng tiến trình database vẫn cần lắng nghe trên interface mà API kết nối được. Đây là cùng một nguyên lý với API của bài học.

### 6. Lab đầy đủ: hai API cùng Dockerfile, khác địa chỉ bind

Ta tạo một stack với ba service:

- **loopback**: HTTP server Python bind **127.0.0.1:8000** bên trong container, publish **127.0.0.1:8081:8000** ra host.
- **reachable**: HTTP server Python bind **0.0.0.0:8000** bên trong container, publish **127.0.0.1:8082:8000** ra host.
- **client**: container Python cùng network để chủ động truy cập **loopback:8000** và **reachable:8000**.

Cả **loopback** và **reachable** sử dụng **cùng một Dockerfile** và **cùng source code**. Sự khác biệt duy nhất làm thay đổi khả năng tiếp nhận request từ network là **BIND_HOST**. Lab dùng cổng host 8081 và 8082 để quan sát song song, không bị trùng cổng.

#### 6.1. Điều kiện chuẩn bị

Cần Docker Engine đang chạy, Docker Compose v2, kết nối Internet lần đầu để pull base image, terminal và trình soạn thảo. Hai cổng host TCP **8081** và **8082** phải chưa bị ứng dụng khác chiếm.

Tạo thư mục:

~~~text
container-bind-lab/
├── compose.yaml
└── app/
    ├── Dockerfile
    ├── .dockerignore
    └── server.py
~~~

Mọi lệnh **docker compose** trong bài chạy từ thư mục **container-bind-lab**.

#### 6.2. Viết HTTP server có thể thay đổi địa chỉ bind

Tạo **app/server.py**:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIND_HOST = os.environ.get("BIND_HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        if self.path == "/health":
            payload = {"status": "ok"}
        else:
            payload = {
                "service": os.environ.get("SERVICE_LABEL", "unknown"),
                "bind_host": BIND_HOST,
                "port": PORT,
                "client_address": self.client_address[0],
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"Starting server at {BIND_HOST}:{PORT}", flush=True)
    ThreadingHTTPServer((BIND_HOST, PORT), Handler).serve_forever()
~~~

Điểm quyết định nằm ở dòng:

~~~python
ThreadingHTTPServer((BIND_HOST, PORT), Handler).serve_forever()
~~~

Nếu **BIND_HOST=127.0.0.1**, Python mở socket trên loopback của container. Nếu **BIND_HOST=0.0.0.0**, Python mở socket wildcard IPv4, nên request đến IP thuộc network interface container có thể được xử lý.

Trường **client_address** chỉ phục vụ quan sát; địa chỉ mà ứng dụng nhìn thấy có thể bị ảnh hưởng bởi cơ chế NAT/proxy của Docker và không nhất thiết là IP gốc của máy người dùng. Không dùng trường này làm bằng chứng xác thực danh tính client.

Tạo **app/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY server.py .

EXPOSE 8000
CMD ["python", "-u", "server.py"]
~~~

Tạo **app/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

Lab dùng Python standard library nên không cần cài thêm dependency. Dòng **EXPOSE 8000** chỉ cung cấp thông tin metadata, không tự publish cổng hay quyết định địa chỉ bind.

#### 6.3. Khai báo compose.yaml

~~~yaml
name: container-bind-lab

services:
  loopback:
    build:
      context: ./app
    environment:
      BIND_HOST: "127.0.0.1"
      PORT: "8000"
      SERVICE_LABEL: "loopback-only"
    ports:
      - "127.0.0.1:8081:8000"
    networks:
      - lab_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  reachable:
    build:
      context: ./app
    environment:
      BIND_HOST: "0.0.0.0"
      PORT: "8000"
      SERVICE_LABEL: "all-ipv4-interfaces"
    ports:
      - "127.0.0.1:8082:8000"
    networks:
      - lab_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  client:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - lab_net

networks:
  lab_net:
~~~

**Đọc bảng này trước khi chạy**:

| Cấu hình | Service loopback | Service reachable |
|---|---|---|
| **BIND_HOST** bên trong container | **127.0.0.1** | **0.0.0.0** |
| **PORT** mà server nghe | **8000** | **8000** |
| Cổng host được publish | **127.0.0.1:8081** | **127.0.0.1:8082** |
| Tên DNS trên network chung | **loopback** | **reachable** |
| Endpoint healthcheck trong chính container | **127.0.0.1:8000/health** | **127.0.0.1:8000/health** |
| Dự kiến từ container client | **Không kết nối được qua loopback:8000** | **Kết nối được qua reachable:8000** |
| Dự kiến từ host qua published port | **Không kết nối được qua 8081** | **Kết nối được qua 8082** |

Đặc biệt, **cả hai healthcheck đều gọi localhost bên trong chính container**, nên healthcheck có thể trả **healthy cho cả hai**, dù service loopback không nhận được traffic từ network. Đây là ví dụ về **healthcheck chỉ chứng minh điều mà phép kiểm tra thực sự đo**, không tự chứng minh khả năng truy cập từ các client khác.

**Tại sao client không có ports?** Container **client** chỉ cần thực hiện lệnh kiểm thử từ bên trong network Docker. Để gọi **reachable:8000**, nó không cần publish cổng nào ra host.

**Tại sao không khai báo depends_on?** Mục tiêu là tách rõ trạng thái network và bind; ta sẽ chờ server khởi động qua **ps/logs** trước khi thử. **depends_on** có thể hỗ trợ trình tự khởi tạo, nhưng không thay đổi địa chỉ server lắng nghe.

### 7. Khởi động và quan sát kết quả

Đứng tại thư mục **container-bind-lab**:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps
docker compose logs --tail=30 loopback reachable
~~~

**Kỳ vọng:**

- **config --quiet** không báo lỗi schema.
- **config --services** có **loopback**, **reachable**, **client**.
- **up -d --build** build hai image service từ cùng Dockerfile, rồi tạo các container.
- Log **loopback** có **Starting server at 127.0.0.1:8000**.
- Log **reachable** có **Starting server at 0.0.0.0:8000**.
- Sau khi healthcheck chạy, **loopback** và **reachable** có thể **đều healthy**.

Nếu **client** đã dừng do hết thời gian sleep, có thể khởi động lại nó bằng **docker compose up -d client** trước các lệnh **exec**.

### 8. Kiểm chứng từ máy host

Trên máy host có cài **curl**, thử hai published ports:

~~~bash
curl -i --max-time 4 http://127.0.0.1:8081/
curl -i --max-time 4 http://127.0.0.1:8082/
~~~

Kết quả dự kiến trong mô hình bridge network thông thường:

| Đích trên host | Kỳ vọng | Giải thích |
|---|---|---|
| **127.0.0.1:8081** | **Thất bại**: có thể là connection reset/refused hoặc timeout tùy cơ chế chuyển tiếp | Docker publish tới IP mạng của container loopback, nơi server không lắng nghe |
| **127.0.0.1:8082** | **HTTP 200**, JSON có **"bind_host": "0.0.0.0"** | Server reachable đang nghe trên interface mạng của container |

Ví dụ một kết quả thành công:

~~~json
{
  "service": "all-ipv4-interfaces",
  "bind_host": "0.0.0.0",
  "port": 8000,
  "client_address": "172.x.x.x"
}
~~~

Địa chỉ trong **client_address** chỉ minh họa và không cố định. Trên Windows PowerShell, dùng **curl.exe** nếu **curl** không phải chương trình curl thông thường.

**Đừng suy luận rằng cổng 8081 chưa được publish chỉ vì curl thất bại.** Compose có thể đã tạo ánh xạ host port thành công; lỗi nằm ở listener không nhận request trên interface đích. Đọc **docker compose ps** và log server để xác nhận hai tầng riêng biệt.

Nếu kết quả khác kỳ vọng, kiểm tra Docker Engine/OS đang dùng, proxy/firewall và lệnh curl thực sự gọi đúng cổng. Bài lab giả định bridge network thông thường, không dùng **network_mode: host**.

### 9. Kiểm chứng từ một container khác

Container **client** có cùng network **lab_net** với hai server. Đầu tiên kiểm tra DNS:

~~~bash
docker compose exec client python -c "import socket; print(socket.gethostbyname('loopback'))"
docker compose exec client python -c "import socket; print(socket.gethostbyname('reachable'))"
~~~

Cả hai lệnh dự kiến trả IP nội bộ hợp lệ. Điều đó chứng minh **tên service đã phân giải**, nhưng chưa chứng minh có tiến trình chấp nhận kết nối trên cổng 8000.

Kiểm tra TCP bằng hàm Python **socket.create_connection**:

~~~bash
docker compose exec client python -c "import socket; s=socket.create_connection(('reachable',8000),timeout=3); print('TCP reachable OK'); s.close()"
~~~

Kỳ vọng: **TCP reachable OK**.

Tiếp theo:

~~~bash
docker compose exec client python -c "import socket; s=socket.create_connection(('loopback',8000),timeout=3); print('TCP loopback OK'); s.close()"
~~~

**Kỳ vọng lệnh này thất bại** với một lỗi kết nối như **ConnectionRefusedError** hoặc timeout, vì client gửi gói TCP đến IP mạng của container loopback, nhưng server loopback chỉ nghe **127.0.0.1** của chính nó.

Thử request HTTP tới service reachable:

~~~bash
docker compose exec client python -c "import urllib.request; print(urllib.request.urlopen('http://reachable:8000/', timeout=3).read().decode())"
~~~

Kỳ vọng là JSON có **"service": "all-ipv4-interfaces"**.

Bạn cũng có thể thử HTTP tới **http://loopback:8000/** từ client và quan sát lỗi; không có điều kiện nào biến **loopback** thành địa chỉ **127.0.0.1 của container loopback** trong client. Tên **loopback** phân giải tới IP endpoint service, không phải địa chỉ loopback của tiến trình đang nghe.

### 10. Tại sao healthcheck bên trong container có thể đánh lừa?

Thử gọi HTTP từ **chính container loopback**:

~~~bash
docker compose exec loopback python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3).read().decode())"
~~~

Kết quả dự kiến **thành công**, có JSON với **"bind_host": "127.0.0.1"**. Vì lệnh này chạy trong cùng container với server, loopback IPv4 của container trỏ về chính nó.

Điều này giải thích vì sao healthcheck:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
~~~

có thể đánh dấu container **healthy**, dù các request từ bên ngoài container không đi vào được.

**Hai câu hỏi khác nhau:**

- **Ứng dụng có phục vụ request local trong container không?** Healthcheck kiểu localhost xác nhận điều này.
- **Ứng dụng có phục vụ request từ network mà client dùng không?** Cần một probe từ container khác hoặc một end-to-end test qua đúng đường truy cập.

Nếu mục tiêu healthcheck là phát hiện sai bind interface, có thể xây dựng phép thử phù hợp với IP network của container hoặc kiểm tra end-to-end từ service probe khác. Tuy nhiên không có một healthcheck nội bộ đơn giản nào mặc định chứng minh mọi đường kết nối từ host, load balancer hoặc network ngoài đều hoạt động.

**Không nên bỏ healthcheck vì phát hiện hạn chế này.** Hãy hiểu ý nghĩa từng probe và bổ sung integration test ở điểm truy cập thực tế khi cần.

### 11. Sửa lỗi bằng cách đổi bind address bên trong ứng dụng

Tình huống của lab: bạn muốn service **loopback** cũng nhận request từ host tại **127.0.0.1:8081** và từ container **client** tại **loopback:8000**.

Thay cấu hình service **loopback** trong **compose.yaml** từ:

~~~yaml
environment:
  BIND_HOST: "127.0.0.1"
  PORT: "8000"
  SERVICE_LABEL: "loopback-only"
~~~

thành:

~~~yaml
environment:
  BIND_HOST: "0.0.0.0"
  PORT: "8000"
  SERVICE_LABEL: "loopback-fixed"
~~~

Giữ nguyên port mapping:

~~~yaml
ports:
  - "127.0.0.1:8081:8000"
~~~

Kiểm tra và áp dụng:

~~~bash
docker compose config --quiet
docker compose up -d loopback
docker compose ps
curl -i --max-time 4 http://127.0.0.1:8081/
docker compose exec client python -c "import urllib.request; print(urllib.request.urlopen('http://loopback:8000/', timeout=3).read().decode())"
~~~

**Kỳ vọng:** cả hai request thành công và phản hồi có **"bind_host": "0.0.0.0"**.

Tại sao **docker compose up -d loopback** phù hợp? **BIND_HOST** là biến môi trường runtime. Thay giá trị dưới **environment** làm thay đổi cấu hình container; Compose có thể phát hiện và recreate container tương ứng. Không cần **--build** nếu chỉ đổi environment mà không sửa source/Dockerfile. Nếu muốn chủ động bắt buộc tạo lại container để chắc chắn áp dụng môi trường mới trong lab, dùng:

~~~bash
docker compose up -d --force-recreate loopback
~~~

**Không chỉ chạy docker compose restart loopback** rồi kỳ vọng biến môi trường mới tự xuất hiện: restart container hiện tại không làm mới tập biến được truyền vào lúc container được tạo.

Nếu service có named volume, việc recreate container thường giữ volume theo mount đã khai báo; dữ liệu chỉ nằm trong writable layer của container cũ có thể bị mất. Không dùng **down -v** để sửa lỗi bind address.

### 12. Điều gì xảy ra nếu chỉ đổi HOST_IP trong ports?

Giữ server loopback bind **127.0.0.1** bên trong container và thử đổi Compose từ:

~~~yaml
ports:
  - "127.0.0.1:8081:8000"
~~~

thành:

~~~yaml
ports:
  - "0.0.0.0:8081:8000"
~~~

Thay đổi này nói với Docker rằng cổng host **8081** có thể được publish trên mọi interface IPv4 host phù hợp. Nó **không thay đổi BIND_HOST của ứng dụng**. Trong bridge network thông thường, ứng dụng vẫn không nhận được request được chuyển tiếp đến IP mạng container.

Đây là một cách “sửa” nguy hiểm: nó **có thể tăng phạm vi phơi bày cổng host mà không giải quyết nguyên nhân**. Ngoài ra, nếu về sau bạn sửa ứng dụng bind **0.0.0.0**, cổng host đã publish rộng có thể lập tức trở nên truy cập được từ thiết bị khác, tùy firewall và network.

**Hai quyết định nên tách biệt:**

1. **Server trong container nghe ở đâu?** Với service cần được gọi từ các container khác hoặc qua published port, thường dùng **0.0.0.0** cho IPv4 trong mô hình bridge.
2. **Host cho phép ai truy cập qua cổng publish?** Với lab chỉ trên máy cá nhân, ưu tiên **127.0.0.1:HOST_PORT:CONTAINER_PORT**; chỉ publish ra interface rộng hơn khi đã đánh giá yêu cầu và bảo mật.

**Không có gì mâu thuẫn khi ứng dụng bind 0.0.0.0 bên trong container nhưng Docker chỉ publish 127.0.0.1 trên host.** Đây chính là tổ hợp đúng cho nhiều lab phát triển local: server nhận kết nối trên network nội bộ container, còn host không cố ý mở cổng ra mạng bên ngoài.

### 13. Một số cấu hình framework hay gặp

Mỗi framework có cách truyền listen host khác nhau, nhưng nguyên tắc socket giống nhau.

| Công nghệ | Cấu hình chỉ loopback (không phù hợp khi cần truy cập từ network ngoài container) | Cấu hình thường dùng cho service container |
|---|---|---|
| **Python http.server** | **python -m http.server 8000 --bind 127.0.0.1** | **python -m http.server 8000 --bind 0.0.0.0** |
| **Flask development server** | **app.run(host="127.0.0.1", port=5000)** | **app.run(host="0.0.0.0", port=5000)** |
| **Uvicorn/FastAPI** | **uvicorn app:app --host 127.0.0.1 --port 8000** | **uvicorn app:app --host 0.0.0.0 --port 8000** |
| **Gunicorn** | **gunicorn --bind 127.0.0.1:8000 app:app** | **gunicorn --bind 0.0.0.0:8000 app:app** |
| **Node.js HTTP server** | **server.listen(3000, "127.0.0.1")** | **server.listen(3000, "0.0.0.0")** |

Đây là ví dụ cách cấu hình listen address, **không phải hướng dẫn dùng development server Flask trong production**. Ở môi trường thật cần chọn server/runtime phù hợp, quy trình shutdown, giới hạn tài nguyên, log, monitoring, TLS/ingress và xác thực theo yêu cầu.

**Không phải mọi framework đều mặc định giống nhau.** Hãy đọc log startup và cấu hình runtime thực tế; đừng giả định app đang nghe **0.0.0.0** chỉ vì Dockerfile có **EXPOSE** hoặc Compose có **ports**.

### 14. Không publish cổng, service khác vẫn truy cập được không?

Có, khi cả hai ở cùng Docker network và server lắng nghe trên IP đích phù hợp.

Ví dụ:

~~~yaml
services:
  api:
    build: ./app
    environment:
      BIND_HOST: "0.0.0.0"
      PORT: "8000"
    networks:
      - backend

  worker:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - backend

networks:
  backend:
~~~

Không service nào có **ports**. Dù vậy, từ **worker** có thể gọi **http://api:8000/**, nếu API đã chạy và có network chung, vì giao tiếp nội bộ **không đi qua cổng được publish trên host**.

Điều này giúp giảm bề mặt tiếp xúc: database, cache và internal API thường không cần được publish ra host. Tuy nhiên **cùng network không đồng nghĩa bảo mật đầy đủ**; hãy kiểm soát network membership và bảo vệ ứng dụng bằng xác thực/TLS/secrets khi phù hợp.

Nếu API chỉ bind **127.0.0.1** trong ví dụ này, worker vẫn không truy cập được **api:8000** mặc dù chúng dùng chung **backend**. Vậy không có **ports** cũng không phải nguyên nhân lỗi trong trường hợp đó.

### 15. Gỡ lỗi từ đúng vị trí

Khi request từ host thất bại, đừng bắt đầu bằng cách thay toàn bộ cổng. Chẩn đoán theo thứ tự:

1. **Kiểm tra cấu hình Compose:** **docker compose config --quiet** có hợp lệ không? **ports**, **environment** và network được khai báo ra sao?
2. **Kiểm tra container:** **docker compose ps** cho biết đang running/healthy hay exited? Cổng publish hiển thị thế nào?
3. **Đọc log ứng dụng:** **docker compose logs --tail=80 api** cho biết app đang nghe **127.0.0.1** hay **0.0.0.0**, và trên cổng nào?
4. **Thử trong chính container:** gọi **http://127.0.0.1:CONTAINER_PORT/**. Nếu thất bại, app có thể chưa chạy/đang nghe sai cổng.
5. **Thử từ container chung network:** gọi **http://SERVICE:CONTAINER_PORT/** hoặc TCP connect tới tên service. Nếu local chạy nhưng peer lỗi, kiểm tra **bind address** và network membership.
6. **Thử từ máy host:** gọi **http://HOST_IP:HOST_PORT/**. Nếu peer chạy nhưng host không, kiểm tra **ports**, host firewall, proxy, Docker Engine và xung đột cổng.
7. **Kiểm tra từ máy khác** chỉ khi thực sự có yêu cầu publish ra mạng ngoài và đã chuẩn bị các kiểm soát bảo mật phù hợp.

Bảng tra nhanh:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
|---|---|---|
| **curl localhost** trong API thành công, nhưng **curl api:8000** từ worker thất bại | API chỉ bind **127.0.0.1** | Xem log/app bind host; đổi sang **0.0.0.0** nếu muốn nhận traffic từ network |
| **docker compose ps** báo **healthy** nhưng host không truy cập được | Healthcheck chỉ gọi loopback trong container | Kiểm thử từ peer/host; kiểm tra bind address và port mapping |
| **Connection refused** từ peer, DNS vẫn trả IP | Đúng tên service nhưng không có listener trên IP/cổng mạng hoặc app chưa sẵn sàng | Kiểm tra socket bind, cổng, log và readiness |
| **Name or service not known** | Sai tên service/alias hoặc không chung network | Kiểm tra **services**, **networks**, DNS từ client; chưa cần sửa **ports** |
| **port is already allocated** khi **up** | Cổng host đã bị tiến trình/container khác giữ | Dừng tiến trình phù hợp hoặc đổi **HOST_PORT**, không đổi **CONTAINER_PORT** tùy tiện |
| Host **127.0.0.1:8082** chạy được nhưng máy khác không truy cập | Port được cố ý bind vào loopback của host | Đây thường là hành vi mong muốn cho dev; nếu cần remote access hãy thiết kế host bind/firewall có chủ đích |
| API bind **0.0.0.0** nhưng worker vẫn không truy cập | Khác network, sai tên/cổng, process lỗi hoặc bị chặn bởi chính sách khác | Kiểm tra membership, DNS, TCP, healthcheck và log |
| **docker compose restart** không áp dụng BIND_HOST mới | Restart không tạo lại cấu hình container | Dùng **docker compose up -d SERVICE** để áp dụng thay đổi hoặc force recreate khi cần |
| Host publish **8082:8000** nhưng ứng dụng nghe 9000 | Sai **CONTAINER_PORT** so với port ứng dụng | Sửa mapping thành cổng thực sự đang nghe, hoặc chỉnh port của ứng dụng |
| Chỉ thay **EXPOSE** trong Dockerfile nhưng truy cập vẫn lỗi | **EXPOSE** không điều khiển listen socket hay publish port | Sửa server bind/cổng và **ports** theo topology |
| Docker Desktop/WSL có hành vi truy cập khác Linux host | Có lớp chuyển tiếp hoặc network đặc thù của môi trường | Kiểm tra đúng địa chỉ host/VM/WSL, Docker context và firewall trước khi kết luận |

**Ví dụ sai vị trí sửa lỗi:** Nếu **loopback** đang bind **127.0.0.1:8000**, đổi **8081:8000** thành **8083:8000** chỉ thay host port; vấn đề listener vẫn còn. Để khắc phục, trước tiên sửa **BIND_HOST** bên trong ứng dụng.

### 16. Phạm vi IPv4, IPv6 và network mode cần hiểu

Bài lab cố ý dùng IPv4. Có một số trường hợp ngoài phạm vi thông thường:

- **0.0.0.0** là wildcard **IPv4**. Nó không tự bảo đảm ứng dụng sẽ lắng nghe trên IPv6. Địa chỉ wildcard IPv6 thường là **::**, nhưng hành vi dual-stack phụ thuộc hệ điều hành, cấu hình socket và framework.
- **127.0.0.1** là loopback IPv4; **::1** là loopback IPv6. Nếu client thử **localhost**, bộ resolver có thể chọn IPv6 hoặc IPv4 theo môi trường. Khi chẩn đoán nên thử **127.0.0.1** rõ ràng, như bài lab.
- **network_mode: host** (ở nơi được hỗ trợ) khiến container dùng network namespace của host thay vì bridge riêng; khi đó cách hiểu loopback và hành vi port publishing khác. Không áp dụng bảng kỳ vọng của bài lab bridge cho cấu hình host networking.
- **Docker Desktop, WSL, rootless Docker, môi trường NAT, reverse proxy hoặc proxy của Docker** có thể có lớp chuyển tiếp khác. Hãy kiểm chứng qua client ở đúng vị trí và kiểm tra cấu hình Engine; đừng coi IP minh họa hay thông báo lỗi TCP là bất biến.

Các khác biệt này không thay đổi nguyên lý trọng tâm: **địa chỉ mà tiến trình bind** và **địa chỉ mà Docker publish trên host** là hai thiết lập độc lập, phải được kiểm tra riêng.

### 17. Bảo mật: 0.0.0.0 trong container không đồng nghĩa công khai Internet

Một ứng dụng bind **0.0.0.0** có nghĩa nó lắng nghe trên các interface IPv4 **của container**. Điều đó **không tự tạo published port trên host**. Tuy nhiên:

- Các container chung network với service có thể truy cập nếu giao thức và chính sách cho phép.
- Nếu có **ports: "0.0.0.0:8082:8000"** hoặc mapping không giới hạn host IP, service có thể xuất hiện trên các interface host phù hợp; cần kiểm tra firewall, LAN, cloud security group và phiên bản Engine.
- **ports: "127.0.0.1:8082:8000"** thường là lựa chọn phù hợp cho lab local vì hạn chế đường truy cập qua host vào loopback. Nhưng đây không phải thay thế cho xác thực, phân quyền, firewall và kiểm soát network. Các phiên bản/kiểu network khác nhau có thể có hành vi ngoại lệ; không xem host-loopback bind là bảo đảm an ninh tuyệt đối.
- Chỉ cho service tham gia network cần thiết. Không publish database/cache ra host nếu service khác có thể dùng tên service trong network nội bộ.
- Không đưa password/token vào URL query hay response của endpoint chẩn đoán. Biến môi trường có thể xuất hiện trong cấu hình/log/container metadata; dữ liệu nhạy cảm nên dùng cơ chế secrets phù hợp và bảo vệ tệp nguồn.
- Sửa cấu hình bind không thay cho kiểm tra healthcheck, backup/restore của named volume và phương án nâng cấp image khi vận hành stack có trạng thái.

Với ví dụ thực tế có Nginx reverse proxy, API nội bộ có thể bind **0.0.0.0** trong container để proxy kết nối theo tên service, trong khi **chỉ proxy** publish cổng ra host. Đây là cách bố trí giúp hạn chế số điểm public mà vẫn cho phép service trao đổi nội bộ.

### 18. Bài tập tự thực hành

**Bài 1 — Dự đoán khả năng truy cập.** Giả sử hai container **api** và **worker** ở cùng network Compose; API có:

~~~yaml
environment:
  BIND_HOST: "127.0.0.1"
ports:
  - "127.0.0.1:8080:8000"
~~~

Server đang thực sự lắng nghe **127.0.0.1:8000** trong container. Hãy dự đoán kết quả từ **chính api**, từ **worker** gọi **api:8000**, và từ host gọi **127.0.0.1:8080**. Đáp án trong bridge network thông thường: **api local thành công**; **worker thất bại**; **host qua port publish thất bại**.

**Bài 2 — Sửa đúng hai lớp.** Muốn host chỉ truy cập trên loopback, nhưng worker cũng gọi được API bằng tên service, cấu hình nào phù hợp? Đáp án:

~~~yaml
environment:
  BIND_HOST: "0.0.0.0"
ports:
  - "127.0.0.1:8080:8000"
~~~

Ứng dụng lắng nghe các interface IPv4 của container, còn Docker chỉ publish cổng host qua loopback cho lab.

**Bài 3 — Healthcheck có đủ không?** Hai API của lab đều có thể **healthy** nhưng chỉ **reachable** truy cập được từ host. Giải thích healthcheck đang đo gì, và thiết kế thêm một integration test từ **client** để kiểm tra luồng thật qua network.

**Bài 4 — Chẩn đoán sai cổng.** Một API trong container bind **0.0.0.0:9000**, nhưng Compose publish **8080:8000**. Nêu lý do thất bại và hai cách sửa có chủ đích. Đáp án: đổi mapping thành **8080:9000** hoặc cấu hình ứng dụng lắng nghe cổng **8000**.

**Bài 5 — Không cần ports.** Hai service **web** và **database** cùng network, web cần kết nối **database:5432**, database không cần truy cập từ host. Có phải khai báo **ports: "5432:5432"** cho database không? Đáp án: **không**; quan trọng là database lắng nghe interface mạng thích hợp và web có network/hostname đúng.

**Bài 6 — Tự kiểm chứng bản sửa.** Trong lab, đổi **BIND_HOST** của service loopback sang **0.0.0.0**, chạy **docker compose up -d loopback**. Chụp/ghi lại bằng chứng: log startup, kết quả **curl 127.0.0.1:8081**, kết quả **docker compose exec client** gọi **loopback:8000**, và trạng thái **docker compose ps**.

**Bài 7 — Phân biệt mức phơi bày.** So sánh hai mapping host **127.0.0.1:8080:8000** và **0.0.0.0:8080:8000** khi server trong container đã bind đúng. Hãy nêu rủi ro của mapping thứ hai, và vì sao việc chọn **0.0.0.0** trong container không tự động yêu cầu mapping thứ hai.

### 19. Checklist kiểm tra trước khi kết thúc

- [ ] Tôi biết **localhost trong container** khác **localhost trên host**.
- [ ] Tôi phân biệt được server bind **127.0.0.1** với **0.0.0.0** trong network namespace container.
- [ ] Tôi biết đọc **HOST_IP:HOST_PORT:CONTAINER_PORT** và không nhầm HOST_IP với BIND_HOST của ứng dụng.
- [ ] Tôi chứng minh được API bind loopback truy cập được từ chính container nhưng không qua tên service trên network.
- [ ] Tôi chứng minh được API bind 0.0.0.0 truy cập được từ peer và từ published host port phù hợp.
- [ ] Tôi hiểu vì sao **healthcheck localhost** có thể báo healthy dù đường truy cập thật thất bại.
- [ ] Tôi biết **ports**, **expose** và Dockerfile **EXPOSE** không thay đổi server listener.
- [ ] Tôi không publish database/cache không cần thiết và không tự mở cổng host ra mọi interface để thử sửa lỗi.
- [ ] Tôi biết dùng **config**, **ps**, **logs**, DNS và TCP tests theo thứ tự chẩn đoán.
- [ ] Tôi biết đổi **environment** có thể cần recreate container; **restart** không tự cập nhật cấu hình đã thay.
- [ ] Tôi đã cân nhắc IPv4/IPv6, network mode và đặc thù Docker Desktop/WSL khi kết quả khác lab.
- [ ] Tôi phân biệt lỗi truy cập với lỗi dữ liệu volume, secrets hay dependency.

Khi hoàn thành thí nghiệm, kết thúc project:

~~~bash
docker compose down
~~~

Bài lab không sử dụng named volume. Với những project khác chứa dữ liệu bền vững, **docker compose down** mặc định giữ named volume; **không dùng down -v** chỉ để sửa hoặc kiểm thử lỗi địa chỉ bind, vì có thể xóa dữ liệu cần giữ.

**Kết quả mong đợi:** Bạn có thể xác định nhanh một service đang lắng nghe ở đâu, hiểu vì sao port đã publish chưa đủ để client kết nối, và chọn tổ hợp đúng giữa **ứng dụng bind 0.0.0.0 trong container** với **cổng host được publish có giới hạn**. Kỹ năng này giúp xây dựng stack Compose nhiều service dễ kết nối, kiểm thử được, tránh phơi bày cổng không cần thiết và giảm thời gian xử lý sự cố truy cập.
