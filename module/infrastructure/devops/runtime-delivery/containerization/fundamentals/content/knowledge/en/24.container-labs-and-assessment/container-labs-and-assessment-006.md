# Lab kết nối ứng dụng với cơ sở dữ liệu qua user-defined network

Trong chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng**, bài lab này xây dựng một mạng bridge do người dùng định nghĩa, khởi chạy PostgreSQL và kết nối một ứng dụng container tới cơ sở dữ liệu bằng tên DNS nội bộ. Người học quan sát cách các container giao tiếp qua network namespace, địa chỉ IP và cổng của service, đồng thời xác minh rằng database không cần publish cổng ra host để ứng dụng trong cùng mạng truy cập được.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Lab này kết nối kiến thức về network namespace, bridge, veth pair, DNS và port mapping với một tình huống triển khai thực tế gồm application tier và database tier.

## Mục tiêu thực hành

Sau khi hoàn thành, người học có thể:

- Tạo và kiểm tra một user-defined bridge network.
- Hiểu vai trò của network namespace, bridge và veth pair trong kết nối container.
- Kết nối container bằng tên hoặc network alias thay vì ghi cứng địa chỉ IP.
- Phân biệt cổng nội bộ của container với cổng được publish ra host.
- Khởi chạy PostgreSQL có named volume và health check.
- Build image ứng dụng và truyền cấu hình kết nối qua environment variables.
- Kiểm tra DNS, TCP connectivity và truy vấn database từ ứng dụng.
- Nhận diện các lỗi sai hostname, sai port, khác network, database chưa sẵn sàng và sai credential.
- Thu thập log, inspect và network metadata để chẩn đoán.
- Dọn môi trường lab mà vẫn kiểm soát dữ liệu trong volume.

## 1. Kiến trúc lab

Ta dựng hai container trên cùng một user-defined bridge network:

- **lab-db:** chạy PostgreSQL, lắng nghe cổng 5432 trong container.
- **lab-app:** chạy HTTP API mẫu, lắng nghe cổng 8080 trong container.
- **lab-net:** user-defined bridge network kết nối hai container.
- **lab-db-data:** named volume lưu dữ liệu PostgreSQL.

Ứng dụng kết nối database qua hostname **database** và cổng 5432. Hostname này được khai báo làm network alias của container database. Chỉ cổng HTTP của ứng dụng được publish ra loopback host để người học gọi thử. Cổng PostgreSQL không publish ra host.

~~~mermaid
flowchart LR
    U["Trình duyệt / curl trên host"] -->|"127.0.0.1:18080"| A
    subgraph H["Docker host"]
      subgraph N["User-defined bridge: lab-net"]
        A["lab-app<br/>HTTP :8080"]
        D["lab-db<br/>PostgreSQL :5432"]
        A -->|"DNS: database<br/>TCP :5432"| D
      end
      V[("Named volume<br/>lab-db-data")] --- D
    end
~~~

Luồng kết nối:

1. Client trên host gọi 127.0.0.1:18080.
2. Docker chuyển kết nối qua port publishing tới cổng 8080 của lab-app.
3. Ứng dụng nhận request và mở kết nối PostgreSQL tới database:5432.
4. DNS nội bộ của user-defined network phân giải database thành địa chỉ container database trên mạng đó.
5. PostgreSQL xử lý truy vấn và trả kết quả cho ứng dụng.
6. Ứng dụng trả JSON cho client.

Địa chỉ IP của container có thể thay đổi khi container được tạo lại. Dùng tên service hoặc network alias giúp cấu hình ứng dụng ổn định hơn.

## 2. Phân biệt các loại địa chỉ và cổng

| Giá trị | Được dùng ở đâu? | Ý nghĩa |
|---|---|---|
| database | Từ lab-app tới PostgreSQL | DNS name/network alias của database |
| 5432 | Giữa hai container | Cổng PostgreSQL bên trong network |
| 8080 | Trong lab-app | Cổng HTTP ứng dụng lắng nghe |
| 127.0.0.1:18080 | Từ host tới lab-app | Host address và host port được publish |
| IP của lab-db | Bên trong lab-net | Địa chỉ động do Docker cấp cho endpoint |

Trong container lab-app, localhost chỉ trỏ tới chính network namespace của lab-app. Vì vậy, cấu hình DB_HOST=localhost sẽ khiến ứng dụng tìm PostgreSQL trong chính container ứng dụng và thường thất bại.

Ứng dụng phải dùng hostname database và cổng nội bộ 5432. Host port 18080 chỉ dành cho client bên ngoài gọi API. Không dùng 18080 làm cổng PostgreSQL.

Chỉ thị EXPOSE trong Dockerfile là metadata mô tả cổng ứng dụng dự kiến sử dụng; nó không tự publish cổng ra host. Port publishing được thiết lập khi tạo container bằng tùy chọn -p hoặc cấu hình tương đương.

## 3. Chuẩn bị môi trường

Cần có:

- Docker Engine hoặc Docker Desktop đang hoạt động.
- Docker CLI và quyền truy cập daemon.
- Terminal có thể chạy các lệnh Docker.
- Python không bắt buộc cài trên host vì ứng dụng sẽ được build trong image.
- Công cụ gọi HTTP như curl hoặc PowerShell Invoke-RestMethod.

Kiểm tra daemon và context:

~~~bash
docker version
docker context show
docker info
~~~

Nếu Docker CLI đang điều khiển remote context, các container và network sẽ được tạo trên daemon tương ứng, không nhất thiết nằm trên máy local. Xác nhận đúng host trước khi thực hiện lab.

Tạo thư mục làm việc, ví dụ:

~~~text
container-network-lab/
├── Dockerfile
├── requirements.txt
└── app.py
~~~

Các file bên dưới là nội dung mẫu để tạo trong thư mục này.

## 4. Tạo user-defined bridge network

Tạo mạng:

~~~bash
docker network create --driver bridge lab-net
~~~

Kiểm tra:

~~~bash
docker network ls
docker network inspect lab-net
~~~

Một user-defined bridge network tạo miền kết nối riêng trên cùng Docker host. Các container được nối vào mạng có thể giao tiếp với nhau qua địa chỉ IP và DNS name do Docker quản lý.

So với default bridge network, user-defined bridge cung cấp khả năng phân giải tên container và network alias thuận tiện hơn. Ứng dụng không cần biết IP database đã được cấp là bao nhiêu.

Có thể kiểm tra driver và subnet:

~~~bash
docker network inspect \
  --format 'Name={{.Name}} Driver={{.Driver}} IPAM={{json .IPAM.Config}}' \
  lab-net
~~~

Docker thường cấp một subnet riêng cho bridge network. Không nên giả định subnet cố định; hãy xem kết quả inspect trên host đang thực hành.

### Network namespace và bridge hoạt động thế nào?

Mỗi container có network namespace riêng, chứa interface, route table và thông tin mạng riêng. Khi Docker kết nối container vào bridge network, runtime thiết lập một đầu veth trong namespace của container và đầu còn lại ở phía host. Đầu phía host được nối vào Linux bridge tương ứng.

Với hai container trên cùng bridge:

- Mỗi container có interface và địa chỉ IP riêng.
- Linux bridge chuyển frame giữa các endpoint trong cùng mạng.
- Docker cung cấp DNS nội bộ để phân giải tên container hoặc alias.
- Traffic tới cổng container có thể đi trực tiếp qua mạng bridge.
- Port publishing tạo đường truy cập từ host hoặc mạng ngoài theo cấu hình.

Không cần tạo veth pair hoặc cấu hình bridge bằng tay trong lab này; Docker quản lý các thành phần đó khi container được kết nối vào network.

## 5. Tạo named volume cho PostgreSQL

Tạo volume:

~~~bash
docker volume create lab-db-data
docker volume inspect lab-db-data
~~~

Volume tách dữ liệu database khỏi writable layer của container. Khi xóa và tạo lại container database, dữ liệu có thể tiếp tục tồn tại nếu volume được gắn lại và không bị xóa.

Trong lab này, volume được mount vào /var/lib/postgresql/data, là vị trí dữ liệu mặc định của image PostgreSQL được dùng trong ví dụ.

Không dùng volume này cho dữ liệu production. Mật khẩu minh họa và dữ liệu lab chỉ phục vụ thực hành.

## 6. Khởi chạy PostgreSQL trên lab-net

Chạy database:

~~~bash
docker run -d \
  --name lab-db \
  --network lab-net \
  --network-alias database \
  --env POSTGRES_DB=labdb \
  --env POSTGRES_USER=labuser \
  --env POSTGRES_PASSWORD=lab-only-password \
  --mount source=lab-db-data,target=/var/lib/postgresql/data \
  --health-cmd "pg_isready -U labuser -d labdb" \
  --health-interval 5s \
  --health-timeout 3s \
  --health-retries 12 \
  postgres:16-alpine
~~~

Các tùy chọn chính:

| Tùy chọn | Mục đích |
|---|---|
| --name lab-db | Đặt tên container để inspect và xem log |
| --network lab-net | Kết nối database vào user-defined network |
| --network-alias database | Tạo DNS alias database trong network |
| POSTGRES_DB | Tạo database ban đầu |
| POSTGRES_USER | Tạo user ban đầu |
| POSTGRES_PASSWORD | Đặt password cho user lab |
| --mount | Lưu dữ liệu trong named volume |
| --health-cmd | Kiểm tra PostgreSQL đã sẵn sàng nhận kết nối hay chưa |

Mật khẩu ở đây là giá trị minh họa. Trong môi trường thực tế, không ghi password trực tiếp vào shell history, file Compose được commit hoặc log pipeline. Dùng secret manager hoặc cơ chế secret injection phù hợp.

Kiểm tra container:

~~~bash
docker ps -a --filter name=lab-db
docker logs lab-db
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' lab-db
~~~

Database có thể cần vài giây để khởi tạo lần đầu. Container ở trạng thái running không đồng nghĩa PostgreSQL đã sẵn sàng nhận truy vấn. Chờ health status chuyển sang healthy trước khi chạy ứng dụng.

Trên Bash, có thể chờ theo vòng lặp:

~~~bash
for attempt in $(seq 1 30); do
  DB_HEALTH=$(docker inspect --format '{{.State.Health.Status}}' lab-db)
  if [ "$DB_HEALTH" = "healthy" ]; then
    echo "PostgreSQL is healthy"
    break
  fi
  sleep 2
done

test "$(docker inspect --format '{{.State.Health.Status}}' lab-db)" = "healthy"
~~~

Trên PowerShell:

~~~powershell
$dbHealth = ""
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    $dbHealth = docker inspect --format '{{.State.Health.Status}}' lab-db
    if ($dbHealth -eq "healthy") {
        break
    }
    Start-Sleep -Seconds 2
}
if ($dbHealth -ne "healthy") {
    docker logs lab-db
    throw "PostgreSQL did not become healthy"
}
~~~

Nếu hết thời gian chờ, xem docker logs lab-db, kiểm tra volume và thông tin cấu hình trước khi tiếp tục.

## 7. Tạo ứng dụng mẫu kết nối PostgreSQL

Ứng dụng mẫu là HTTP server nhỏ viết bằng Python. Nó cung cấp hai endpoint:

- /health: kiểm tra HTTP process đã phản hồi.
- /db-check: mở kết nối PostgreSQL và chạy truy vấn đọc thông tin database/user.

Tạo file requirements.txt:

~~~text
psycopg[binary]==3.2.3
~~~

Tạo file app.py:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg

DB_HOST = os.getenv("DB_HOST", "database")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "labdb")
DB_USER = os.getenv("DB_USER", "labuser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok"})
            return

        if self.path == "/db-check":
            try:
                with psycopg.connect(
                    host=DB_HOST,
                    port=DB_PORT,
                    dbname=DB_NAME,
                    user=DB_USER,
                    password=DB_PASSWORD,
                    connect_timeout=3,
                ) as connection:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SELECT current_database(), current_user"
                        )
                        row = cursor.fetchone()

                self.send_json(
                    200,
                    {
                        "status": "connected",
                        "database": row[0],
                        "user": row[1],
                        "db_host": DB_HOST,
                        "db_port": DB_PORT,
                    },
                )
            except Exception as error:
                self.send_json(
                    503,
                    {
                        "status": "db_unavailable",
                        "error_type": type(error).__name__,
                    },
                )
            return

        self.send_json(404, {"error": "not_found"})

    def log_message(self, format_string, *args):
        print(format_string % args, flush=True)


server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
print("Application listening on 0.0.0.0:8080", flush=True)
server.serve_forever()
~~~

Ứng dụng bind vào 0.0.0.0 trong container để nhận kết nối qua interface mạng của container. Nếu chỉ bind vào 127.0.0.1, request từ host qua port publishing hoặc từ container khác có thể không tới được listener.

Endpoint /health chỉ kiểm tra HTTP server. Endpoint /db-check mới kiểm tra kết nối database. Tách hai endpoint giúp phân biệt process còn phản hồi với dependency đã sẵn sàng.

## 8. Build image ứng dụng

Tạo file Dockerfile:

~~~dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

USER 10001:10001

EXPOSE 8080

CMD ["python", "app.py"]
~~~

Build image:

~~~bash
docker build -t lab-db-client:1.0 .
~~~

Kiểm tra image:

~~~bash
docker image inspect \
  --format 'Id={{.Id}} User={{.Config.User}} ExposedPorts={{json .Config.ExposedPorts}}' \
  lab-db-client:1.0
~~~

Image chạy ứng dụng bằng UID/GID 10001. Ứng dụng mẫu không cần ghi file trong thư mục làm việc, nên có thể chạy dưới user không đặc quyền.

EXPOSE 8080 mô tả cổng ứng dụng sử dụng. Nó không tự tạo port mapping; port sẽ được publish ở bước chạy container.

## 9. Chạy ứng dụng trên cùng user-defined network

Khởi chạy app:

~~~bash
docker run -d \
  --name lab-app \
  --network lab-net \
  --publish 127.0.0.1:18080:8080 \
  --env DB_HOST=database \
  --env DB_PORT=5432 \
  --env DB_NAME=labdb \
  --env DB_USER=labuser \
  --env DB_PASSWORD=lab-only-password \
  lab-db-client:1.0
~~~

Điểm cần chú ý:

- --network lab-net đặt app vào cùng network với database.
- DB_HOST=database dùng network alias đã khai báo cho PostgreSQL.
- DB_PORT=5432 là cổng PostgreSQL bên trong network.
- --publish 127.0.0.1:18080:8080 chỉ mở HTTP app trên loopback host.
- Database không cần -p 5432:5432 để app truy cập qua bridge network.

Kiểm tra:

~~~bash
docker ps --filter name=lab-app
docker logs lab-app
docker inspect --format '{{json .NetworkSettings.Networks}}' lab-app
docker inspect --format '{{json .NetworkSettings.Networks}}' lab-db
~~~

Hai container cần xuất hiện trong network lab-net. Nếu một container không có network này, chúng không thể dùng DNS nội bộ của network đó để tìm nhau.

## 10. Kiểm tra DNS nội bộ

Từ container ứng dụng, phân giải alias database:

~~~bash
docker exec lab-app python -c "import socket; print(socket.gethostbyname('database'))"
~~~

Lệnh sẽ in ra địa chỉ IP mà DNS nội bộ trả về cho tên database. IP là thông tin quan sát tại thời điểm hiện tại, không nên ghi cứng vào cấu hình ứng dụng.

Có thể xem endpoint và alias của network:

~~~bash
docker network inspect lab-net
~~~

Kiểm tra chi tiết bằng format:

~~~bash
docker network inspect \
  --format '{{json .Containers}}' \
  lab-net
~~~

Nếu cần kiểm tra DNS từ một container tạm thời:

~~~bash
docker run --rm --network lab-net python:3.12-slim \
  python -c "import socket; print(socket.getaddrinfo('database', 5432))"
~~~

Container tạm thời cũng phải được nối vào lab-net. Nếu chạy lệnh tương tự trên host mà không có DNS record tương ứng, kết quả sẽ khác vì DNS nội bộ này dành cho các endpoint trên network của Docker.

## 11. Kiểm tra TCP và PostgreSQL readiness

Dùng công cụ pg_isready có sẵn trong image PostgreSQL để kiểm tra từ một container khác trên cùng network:

~~~bash
docker run --rm --network lab-net postgres:16-alpine \
  pg_isready -h database -p 5432 -U labuser -d labdb -t 3
~~~

Kết quả xác nhận client trong network có thể tìm hostname và kết nối tới PostgreSQL listener. pg_isready kiểm tra trạng thái server nhận kết nối; nó không thay thế một truy vấn nghiệp vụ hoặc xác minh mọi quyền truy cập.

Kiểm tra từ endpoint ứng dụng:

~~~bash
curl --fail --show-error http://127.0.0.1:18080/health
curl --fail --show-error http://127.0.0.1:18080/db-check
~~~

Trên PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:18080/health
Invoke-RestMethod http://127.0.0.1:18080/db-check
~~~

Kết quả mong đợi của /health:

~~~json
{
  "status": "ok"
}
~~~

Kết quả mong đợi của /db-check có dạng:

~~~json
{
  "status": "connected",
  "database": "labdb",
  "user": "labuser",
  "db_host": "database",
  "db_port": 5432
}
~~~

Giá trị IP hoặc metadata server có thể khác giữa các lần chạy; ví dụ này chỉ xác nhận ứng dụng kết nối đúng database và user.

## 12. Quan sát đường đi của kết nối

Kiểm tra port publishing của ứng dụng:

~~~bash
docker port lab-app
~~~

Kết quả mong đợi thể hiện host port 18080 được ánh xạ tới container port 8080. Với database:

~~~bash
docker port lab-db
~~~

Không có port mapping được khai báo cho PostgreSQL. Điều này không cản trở lab-app kết nối tới database:5432 vì hai container giao tiếp trực tiếp qua lab-net.

Có thể xem địa chỉ IP của hai container:

~~~bash
docker inspect \
  --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' \
  lab-app

docker inspect \
  --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' \
  lab-db
~~~

Địa chỉ này hữu ích khi chẩn đoán, nhưng ứng dụng vẫn nên dùng hostname. Khi container database được thay thế, Docker có thể cấp IP khác và cập nhật DNS nội bộ.

## 13. Thử nghiệm cô lập network

Tạo một network thứ hai:

~~~bash
docker network create isolated-net
~~~

Chạy một container PostgreSQL client trong network mới và thử phân giải tên database:

~~~bash
docker run --rm --network isolated-net postgres:16-alpine \
  pg_isready -h database -p 5432 -U labuser -d labdb -t 2
~~~

Kết quả dự kiến là không thể phân giải hoặc kết nối tới database trong lab-net, vì container thử nghiệm không được nối vào mạng đó. Đây là cách quan sát ranh giới kết nối của user-defined network.

Xóa network thử nghiệm:

~~~bash
docker network rm isolated-net
~~~

Nếu một container được nối vào cả hai network, nó có thể giao tiếp với endpoint thuộc cả hai miền mạng theo route và policy tương ứng. Vì vậy, việc gắn container vào network nào cần được thiết kế theo nguyên tắc chỉ cấp kết nối cần thiết.

## 14. Thử nghiệm lỗi có chủ đích

Các bài tập nhỏ dưới đây giúp nhận biết từng lớp lỗi. Sau mỗi thay đổi, khôi phục cấu hình đúng trước khi sang bước tiếp theo.

### Bài tập A: Sai hostname

Tạo lại container app thử nghiệm với DB_HOST=wrong-database, sau đó gọi endpoint /db-check và quan sát lỗi phân giải tên. Ứng dụng mẫu trả HTTP 503 cùng loại exception, không trả chi tiết credential hoặc chuỗi kết nối.

Ví dụ chạy một container kiểm tra DNS trong network:

~~~bash
docker run --rm --network lab-net python:3.12-slim \
  python -c "import socket; print(socket.gethostbyname('wrong-database'))"
~~~

Lệnh dự kiến thất bại vì alias này chưa được khai báo.

### Bài tập B: Sai port

Đặt DB_PORT=5433 trong cấu hình app. Gọi /db-check. Kết nối sẽ thất bại vì PostgreSQL đang lắng nghe cổng 5432 trong network.

### Bài tập C: Database chưa sẵn sàng

Khởi chạy app ngay sau khi tạo database lần đầu, trước khi database health chuyển healthy. Quan sát /health có thể trả thành công trong khi /db-check tạm thời trả 503. Đây là lý do health của process và readiness của dependency cần được quan sát riêng.

### Bài tập D: Khác network

Ngắt app khỏi network:

~~~bash
docker network disconnect lab-net lab-app
~~~

Kiểm tra phân giải alias từ network namespace của app:

~~~bash
docker exec lab-app python -c "import socket; print(socket.gethostbyname('database'))"
~~~

Lệnh dự kiến thất bại vì app không còn endpoint trên lab-net để sử dụng DNS alias database. Kết nối lại:

~~~bash
docker network connect lab-net lab-app
~~~

Sau đó gọi lại /db-check. Request mới sẽ tạo kết nối mới và có thể thành công khi network được khôi phục.

## 15. Chẩn đoán khi ứng dụng không kết nối được database

Bắt đầu từ thông tin trạng thái:

~~~bash
docker ps -a
docker logs lab-app
docker logs lab-db
docker inspect lab-app
docker inspect lab-db
docker network inspect lab-net
~~~

Bảng phân loại lỗi:

| Biểu hiện | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| could not translate host name | Sai hostname hoặc app không cùng network | Kiểm tra DB_HOST, alias và network inspect |
| connection refused | PostgreSQL chưa listen, sai port hoặc container đã dừng | Kiểm tra health, logs và DB_PORT |
| timeout expired | Route/network bị gián đoạn hoặc server không phản hồi | Kiểm tra membership, IP, firewall và trạng thái DB |
| password authentication failed | Sai user/password hoặc volume đã khởi tạo với credential cũ | Kiểm tra biến môi trường và dữ liệu volume |
| database does not exist | DB_NAME sai hoặc database chưa được tạo | Kiểm tra POSTGRES_DB và database hiện có |
| App health pass nhưng DB check fail | HTTP process hoạt động nhưng dependency lỗi | Kiểm tra riêng /health và /db-check |
| Host gọi app không được | Chưa publish port, bind sai interface hoặc app chưa listen | Kiểm tra docker port và log app |
| DNS hoạt động nhưng truy vấn thất bại | TCP/auth/database/schema hoặc quyền SQL | Kiểm tra lỗi cụ thể ở tầng PostgreSQL |

### Một số nguyên nhân cần phân biệt

**Hostname:** Dùng tên container hoặc network alias đúng trong cùng network. Không dùng tên service tùy ý nếu alias chưa được khai báo.

**Port:** Container-to-container dùng port mà tiến trình database lắng nghe, không dùng host port được publish cho client bên ngoài.

**Network membership:** Cả hai container phải cùng tham gia ít nhất một network có thể định tuyến giữa chúng.

**Readiness:** PostgreSQL có thể cần thời gian khởi tạo. Dùng health check và retry có giới hạn.

**Credential:** Biến POSTGRES_PASSWORD chỉ được dùng khi image khởi tạo data directory lần đầu. Nếu named volume đã chứa database được tạo trước đó, thay đổi environment variable không tự đổi password của user đã tồn tại. Cần thay credential bằng lệnh SQL phù hợp hoặc tạo volume lab mới sau khi xác nhận dữ liệu cũ có thể bỏ.

**DNS/IP:** IP container có thể thay đổi khi tạo lại. Dùng DNS alias thay vì lưu IP trong biến môi trường hoặc file cấu hình.

## 16. Tái tạo database và kiểm tra persistence

Named volume giúp dữ liệu tồn tại sau khi container database bị xóa. Có thể kiểm tra trong lab:

1. Gọi /db-check để xác nhận database đang hoạt động.
2. Ghi nhận volume lab-db-data.
3. Xóa container database sau khi đã xác định đây chỉ là môi trường lab.
4. Tạo lại database container với cùng volume và cùng cấu hình khởi tạo tương thích.
5. Kiểm tra lại dữ liệu và kết nối.

Xóa container database:

~~~bash
docker rm -f lab-db
~~~

Tạo lại container với cùng volume:

~~~bash
docker run -d \
  --name lab-db \
  --network lab-net \
  --network-alias database \
  --env POSTGRES_DB=labdb \
  --env POSTGRES_USER=labuser \
  --env POSTGRES_PASSWORD=lab-only-password \
  --mount source=lab-db-data,target=/var/lib/postgresql/data \
  --health-cmd "pg_isready -U labuser -d labdb" \
  --health-interval 5s \
  --health-timeout 3s \
  --health-retries 12 \
  postgres:16-alpine
~~~

Đợi health healthy rồi gọi lại /db-check. Nếu volume đã được khởi tạo, image PostgreSQL dùng dữ liệu hiện có thay vì tạo database mới từ các biến POSTGRES_* ban đầu. Vì vậy, thay đổi biến môi trường không phải cách đổi password/database của một data directory đã tồn tại.

Trong hệ thống thật, phải backup database theo quy trình phù hợp trước khi thay container hoặc thay đổi storage. Lab này chỉ dùng dữ liệu thử nghiệm.

## 17. Tùy chọn triển khai cùng topology bằng Docker Compose

Sau khi hiểu các lệnh riêng lẻ, có thể mô tả cùng topology bằng Compose. Ví dụ file compose.yaml:

~~~yaml
services:
  database:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD: lab-only-password
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U labuser -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks:
      - app-db-net

  app:
    build: .
    environment:
      DB_HOST: database
      DB_PORT: "5432"
      DB_NAME: labdb
      DB_USER: labuser
      DB_PASSWORD: lab-only-password
    ports:
      - "127.0.0.1:18080:8080"
    depends_on:
      database:
        condition: service_healthy
    networks:
      - app-db-net

networks:
  app-db-net:
    driver: bridge

volumes:
  db-data:
~~~

Trong Compose, service name database được dùng làm hostname nội bộ trên network chung. Compose tạo network cho project và gắn các service vào network đó.

Khởi chạy:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs
~~~

Kiểm tra endpoint:

~~~bash
curl --fail http://127.0.0.1:18080/db-check
~~~

Dừng container và network của project:

~~~bash
docker compose down
~~~

Lệnh down mặc định giữ named volume. Nếu dùng docker compose down --volumes, dữ liệu trong volume của project sẽ bị xóa. Chỉ dùng tùy chọn đó khi chủ động reset dữ liệu lab và đã xác nhận không cần giữ.

Compose là cách mô tả topology có thể tái tạo. Lab dùng Docker CLI ở các bước đầu để người học quan sát rõ network, alias, volume và port mapping được thiết lập như thế nào.

## 18. Nguyên tắc bảo mật và vận hành

Khi kết nối application với database, cần giới hạn đường truy cập:

- Chỉ nối app và database vào network chung cần thiết.
- Không publish cổng database ra host nếu không có yêu cầu vận hành rõ ràng.
- Dùng credential riêng cho ứng dụng, cấp quyền tối thiểu trên database.
- Không lưu password production trong image layer hoặc Dockerfile.
- Truyền secret bằng secret manager hoặc cơ chế được nền tảng hỗ trợ.
- Không dùng password lab trong môi trường thật.
- Chạy app bằng user không đặc quyền.
- Giới hạn quyền ghi và mount volume đúng thư mục dữ liệu.
- Ghi log lỗi kết nối nhưng không in password hoặc connection string có secret.
- Dùng health/readiness check có timeout và retry hợp lý.
- Theo dõi dung lượng volume và có backup/restore plan cho dữ liệu quan trọng.

User-defined network cung cấp miền kết nối và DNS nội bộ, nhưng không tự thay thế authentication, authorization hoặc mã hóa ứng dụng. Nếu threat model yêu cầu, cần thêm TLS giữa app và database, network policy ở nền tảng hỗ trợ, và kiểm soát quyền ở tầng database.

## 19. Dọn dẹp lab

Dừng và xóa hai container:

~~~bash
docker rm -f lab-app lab-db
~~~

Xóa user-defined network sau khi không còn endpoint kết nối:

~~~bash
docker network rm lab-net
~~~

Named volume được giữ độc lập sau khi xóa container. Kiểm tra:

~~~bash
docker volume inspect lab-db-data
docker system df -v
~~~

Nếu muốn reset hoàn toàn dữ liệu lab, chỉ xóa volume sau khi xác nhận không cần dữ liệu:

~~~bash
docker volume rm lab-db-data
~~~

Không dùng docker system prune --volumes để dọn lab một cách tùy tiện vì lệnh tổng hợp có thể tác động tới volume không liên quan trên daemon. Xóa đúng tài nguyên có tên riêng giúp giảm nguy cơ ảnh hưởng project khác.

## 20. Kết quả cần nộp

Một bài thực hành hoàn chỉnh nên lưu lại:

- Kết quả docker network inspect lab-net khi network còn tồn tại.
- Trạng thái healthy của lab-db.
- Image ID của lab-db-client:1.0.
- Kết quả phân giải DNS database từ lab-app.
- Kết quả pg_isready từ container client trong lab-net.
- Response của /health và /db-check.
- Kết quả thử nghiệm khi app bị ngắt khỏi network và sau khi kết nối lại.
- Log nếu có lỗi, kèm nguyên nhân và cách khắc phục.
- Kết quả cleanup, xác nhận volume được giữ hoặc xóa theo yêu cầu.

Không đưa password thật vào báo cáo. Có thể thay credential bằng ký hiệu đã che khi nộp kết quả.

## 21. Checklist đánh giá lab

- [ ] Tạo được user-defined bridge network tên lab-net.
- [ ] Tạo named volume cho PostgreSQL.
- [ ] Chạy PostgreSQL trong lab-net với alias database.
- [ ] Không publish cổng 5432 ra host.
- [ ] Xác nhận PostgreSQL healthy trước khi kiểm thử app.
- [ ] Build image ứng dụng từ Dockerfile.
- [ ] Chạy app trong cùng network với database.
- [ ] Cấu hình DB_HOST bằng alias database.
- [ ] Phân biệt DB_PORT 5432 với host port 18080.
- [ ] Phân giải được DNS name từ container app.
- [ ] Kết nối và chạy truy vấn tới PostgreSQL thành công.
- [ ] Gọi được HTTP endpoint từ host qua loopback.
- [ ] Quan sát được lỗi khi app không còn chung network.
- [ ] Kết nối lại network và xác nhận phục hồi.
- [ ] Dọn container/network đúng phạm vi.
- [ ] Giữ hoặc xóa named volume theo quyết định có chủ đích.

## Những nhầm lẫn thường gặp

### Dùng localhost làm hostname database

Trong container ứng dụng, localhost trỏ về chính container app. Dùng network alias hoặc service name của database.

### Dùng host port để kết nối giữa hai container

Container trong cùng user-defined network gọi cổng nội bộ của service. Host port chỉ dành cho kết nối đi qua host.

### Phải publish port database thì app mới truy cập được

Các container trên cùng network có thể giao tiếp trực tiếp qua cổng container. Publish chỉ cần khi client từ host hoặc mạng ngoài cần truy cập.

### Container chạy nghĩa là database đã sẵn sàng

PostgreSQL có thể vẫn đang khởi tạo. Kiểm tra health hoặc readiness trước khi chạy truy vấn.

### IP container luôn cố định

IP có thể đổi khi container được tạo lại hoặc network thay đổi. Dùng DNS name/alias.

### Tên container tự động phân giải trên mọi network

Tên và alias chỉ có ý nghĩa trong network mà endpoint tham gia. Container ở network khác không mặc nhiên phân giải được tên đó.

### EXPOSE tự mở cổng ra host

EXPOSE chỉ là metadata của image. Cần port publishing nếu muốn truy cập qua host.

### Đổi POSTGRES_PASSWORD sẽ đổi password trong volume cũ

Các biến khởi tạo chỉ được áp dụng khi data directory chưa được khởi tạo. Dữ liệu đã có cần đổi credential bằng thao tác database phù hợp.

### Xóa container sẽ xóa named volume

Named volume có vòng đời riêng và thường còn sau khi container bị xóa. Kiểm tra volume trước khi cleanup.

### User-defined network thay thế bảo mật database

Network giới hạn miền kết nối nhưng không thay thế xác thực, phân quyền, TLS hoặc secret management.

## Tự kiểm tra

1. User-defined bridge network khác default bridge ở điểm nào liên quan DNS?
2. Network namespace cung cấp ranh giới gì cho mỗi container?
3. Veth pair và Linux bridge tham gia vào đường kết nối như thế nào?
4. Vì sao app dùng hostname database thay vì IP của container PostgreSQL?
5. Trong lab, DB_HOST và DB_PORT phải nhận giá trị nào?
6. Vì sao database không cần publish cổng 5432 ra host?
7. Host port 18080 được ánh xạ tới cổng nào trong container app?
8. EXPOSE trong Dockerfile có tự tạo port mapping không?
9. Làm thế nào phân biệt HTTP process khỏe với database connection khỏe?
10. Vì sao container ở network isolated-net không phân giải được alias thuộc lab-net?
11. Nếu app phân giải được DNS nhưng nhận connection refused, cần kiểm tra những gì?
12. Vì sao thay POSTGRES_PASSWORD không tự đổi password của database đã tồn tại trong volume?
13. Khi xóa container database, named volume có bị xóa không?
14. Hãy mô tả cách chẩn đoán khi app không kết nối được database sau khi container được tạo lại.
15. Hãy mở rộng lab để thêm một worker container chỉ có quyền truy cập database và không publish port ra host.

Khi hoàn thành lab, người học có thể tự dựng một mạng container riêng, kết nối ứng dụng với database bằng DNS nội bộ, xác minh đường truyền ở từng lớp và xử lý lỗi mà không phụ thuộc vào địa chỉ IP cố định hoặc publish database ra host.

