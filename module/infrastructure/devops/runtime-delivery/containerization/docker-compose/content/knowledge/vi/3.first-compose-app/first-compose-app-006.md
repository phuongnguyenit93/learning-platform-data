# Ứng dụng Compose đầu tiên

## Thêm dịch vụ thứ hai và kết nối bằng tên service

Khi ứng dụng chỉ có một container, ta thường truy cập nó qua cổng được publish trên máy host. Nhưng ứng dụng thực tế hiếm khi chỉ có một tiến trình: một web API có thể cần Redis để đếm lượt truy cập, PostgreSQL để lưu dữ liệu hoặc một message broker để chuyển tác vụ. **Docker Compose** cho phép khai báo từng thành phần thành một **service** và để các container giao tiếp qua một mạng do Compose quản lý.

Trong module **DEVOPS_DOCKER_COMPOSE**, chúng ta học cách khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dần xây dựng một stack phát triển/kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và lỗi vận hành. Bài này tập trung vào kỹ năng nền tảng: **thêm service thứ hai và gọi nó bằng tên service**, không cần đoán địa chỉ IP của container.

### Mục tiêu sau bài học

Sau khi hoàn thành bài, người học có thể:

1. Tạo một stack Compose gồm hai service: ứng dụng web và Redis.
2. Hiểu vì sao web kết nối tới **redis:6379** trong mạng Compose, thay vì **localhost:6379**.
3. Phân biệt **tên service**, **tên container**, **cổng container** và **cổng publish ra host**.
4. Khởi động stack theo điều kiện healthcheck; xác minh kết nối bằng endpoint HTTP và lệnh chạy bên trong container.
5. Chẩn đoán lỗi DNS, sai hostname, service chưa sẵn sàng hoặc network không chung.

### 1. Từ một service đến ứng dụng hai service

Giả sử web API cần ghi một bộ đếm lượt gọi. Nếu lưu bộ đếm trong bộ nhớ của chính web, dữ liệu sẽ gắn với vòng đời tiến trình web. Ta có thể chuyển thao tác đếm sang Redis. Khi đó cần **hai tiến trình độc lập**, mỗi tiến trình chạy trong một container:

| Service | Nhiệm vụ | Cổng bên trong container | Có publish ra host? |
|---|---|---|---|
| **web** | Nhận yêu cầu HTTP; gọi Redis để tăng và đọc bộ đếm | TCP **8000** | Có: **127.0.0.1:8000** |
| **redis** | Cung cấp bộ lưu trữ key-value cho web | TCP **6379** | Không; chỉ web truy cập qua mạng Compose |

~~~mermaid
flowchart LR
    Client["Trình duyệt/curl trên máy host"] -->|"127.0.0.1:8000"| Web
    subgraph Net["Mạng app_net của Compose"]
        Web["Service web: cổng 8000"] -->|"redis:6379"| Redis["Service redis: cổng 6379"]
    end
~~~

Có hai góc nhìn địa chỉ hoàn toàn khác nhau:

- Từ **máy host**, ta gọi **http://127.0.0.1:8000** vì Compose publish cổng của service web.
- Từ **container web**, ta gọi **redis:6379**. Docker cung cấp phân giải tên service trong mạng chung; địa chỉ IP thực của container Redis có thể thay đổi khi container được tạo lại.
- Từ **container web**, địa chỉ **localhost** hoặc **127.0.0.1** chính là container web. Nó không đại diện cho Redis hay máy host.
- Từ **máy host**, tên **redis** thường không được phân giải bằng DNS của Docker. DNS service là tính năng dành cho các container tham gia mạng tương ứng.

Nhờ đó, web không cần biết IP của Redis và Redis không cần publish cổng 6379 ra máy host để phục vụ web.

### 2. Điều kiện chuẩn bị

Cần Docker Engine đang chạy, **Docker Compose v2** (lệnh **docker compose**), trình soạn thảo văn bản, quyền tạo thư mục, kết nối mạng để tải image lần đầu và cổng TCP **8000** trên host đang trống. Trên Windows/macOS có thể dùng Docker Desktop; trên Linux cần Docker Engine và Compose plugin.

Kiểm tra nhanh:

~~~bash
docker version
docker compose version
docker info
~~~

Nếu không kết nối được daemon, hãy xử lý Docker Engine trước khi tiếp tục. Bài lab sử dụng **Flask** trong image Python để làm web API và image **Redis 7** cho service thứ hai. Các phiên bản được chọn nhằm minh họa kỹ thuật, có thể cập nhật theo chính sách image và thư viện của dự án sau này.

### 3. Tạo cấu trúc dự án

Tạo một thư mục mới tên **two-service-lab** với cấu trúc:

~~~text
two-service-lab/
├── compose.yaml
└── web/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
~~~

Chạy toàn bộ lệnh Compose bên dưới **tại thư mục two-service-lab** (nơi chứa **compose.yaml**). Đây là một project lab độc lập; không cần thêm Dockerfile cho Redis vì service Redis sử dụng image đã được xuất bản.

### 4. Viết service web

Tạo **web/requirements.txt**:

~~~text
Flask==3.1.1
redis==6.2.0
~~~

Flask xử lý HTTP; gói **redis** là thư viện client Python để gọi Redis qua TCP.

Tạo **web/app.py**:

~~~python
import os

from flask import Flask, jsonify
from redis import Redis
from redis.exceptions import RedisError

app = Flask(__name__)

redis_host = os.environ.get("REDIS_HOST", "redis")
redis_port = int(os.environ.get("REDIS_PORT", "6379"))

client = Redis(
    host=redis_host,
    port=redis_port,
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


@app.get("/")
def index():
    try:
        visits = client.incr("page_visits")
    except RedisError:
        app.logger.exception("Khong the ket noi Redis")
        return jsonify(error="Redis chua san sang"), 503

    return jsonify(
        message="Web da ket noi Redis",
        redis_host=redis_host,
        visits=visits,
    )


@app.get("/health")
def health():
    try:
        client.ping()
    except RedisError:
        return jsonify(status="unhealthy"), 503
    return jsonify(status="ok"), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
~~~

Giải thích luồng xử lý:

1. Khi khởi tạo, web đọc **REDIS_HOST** và **REDIS_PORT** từ biến môi trường. Giá trị kết nối dự kiến là **redis:6379**.
2. Mỗi yêu cầu **GET /** thực hiện **INCR page_visits** trong Redis. Redis trả về một số nguyên đã tăng.
3. **GET /health** gọi **PING** để kiểm tra web có thật sự giao tiếp được với Redis không.
4. Nếu Redis mất kết nối, API trả **HTTP 503** thay vì để lỗi kết nối làm hỏng luồng trả lời HTTP.

Lệnh **app.run** với server tích hợp của Flask chỉ phù hợp cho bài thực hành phát triển. Khi triển khai hệ thống thực tế, nên sử dụng HTTP server production và bổ sung giám sát, xác thực, giới hạn tài nguyên và cơ chế retry phù hợp.

Tạo **web/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 8000
CMD ["python", "app.py"]
~~~

Lệnh **EXPOSE 8000** mô tả cổng ứng dụng lắng nghe trong image; nó **không tự publish** cổng đó ra host. Việc publish cổng được khai báo riêng trong Compose.

### 5. Khai báo service thứ hai trong Compose

Tạo **compose.yaml** tại thư mục gốc dự án:

~~~yaml
name: two-service-lab

services:
  web:
    build:
      context: ./web
    ports:
      - "127.0.0.1:8000:8000"
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    networks:
      - app_net
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

  redis:
    image: redis:7-alpine
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  app_net:
~~~

Các trường quan trọng có ý nghĩa như sau:

| Cấu hình | Ý nghĩa thực tế |
|---|---|
| **services.web** và **services.redis** | Khai báo hai service có vòng đời riêng trong cùng project |
| **build.context: ./web** | Docker build image của web từ Dockerfile trong thư mục web |
| **image: redis:7-alpine** | Chạy Redis từ image có sẵn; không phải tự viết Dockerfile |
| **networks: [app_net]** | Cả hai cùng tham gia một mạng; có thể gọi nhau bằng tên service |
| **REDIS_HOST: redis** | Web gọi Redis qua hostname chính là **tên service redis** |
| **REDIS_PORT: "6379"** | Cổng Redis đang lắng nghe **bên trong container Redis** |
| **ports: 127.0.0.1:8000:8000** | Chỉ publish web ra cổng 8000 trên loopback của host |
| **depends_on + service_healthy** | Compose chờ Redis vượt healthcheck trước khi khởi tạo web |
| **healthcheck** | Đánh giá trạng thái sẵn sàng theo điều kiện kiểm tra đã định nghĩa |

**Vì sao không có mục ports của Redis?** Vì giao tiếp giữa **web** và **redis** diễn ra trên **app_net**. Khi web mở kết nối TCP tới **redis:6379**, nó dùng cổng trong container Redis; không liên quan tới một cổng host nào. Nếu thêm **6379:6379** vào Redis, đó là việc công bố thêm bề mặt truy cập ra host, không phải điều kiện để web kết nối. Redis trong ví dụ không bật xác thực và chỉ dành cho bài lab local; không nên dùng nguyên trạng để phục vụ lưu lượng không tin cậy.

**Vì sao không dùng IP cố định?** Compose tạo và thay thế container khi cần. Khi container Redis được tạo lại, IP có thể khác; Docker DNS tiếp tục phân giải tên **redis** thành địa chỉ hiện tại trong mạng chung. Client có kết nối TCP cũ vẫn cần kết nối lại sau khi Redis bị thay thế.

**Vì sao không khai báo container_name?** Compose đã cung cấp tên service để tìm nhau. Đặt tên container thủ công không cần thiết cho bài này, có thể gây xung đột tên với project khác và cản trở một số phương án scale service.

### 6. Khởi động và xác nhận hai service hoạt động

Trước tiên, kiểm tra YAML và tên service Compose nhìn thấy:

~~~bash
docker compose config --quiet
docker compose config --services
~~~

Lệnh thứ hai phải liệt kê **web** và **redis**. **config --quiet** kiểm tra cấu hình nhưng không thể chứng minh kết nối mạng thực tế đã hoạt động.

Tiếp tục build và khởi động cả stack:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=40 web redis
~~~

Trong lần đầu, Docker cần tải image Python/Redis và cài thư viện Python. Sau khi healthcheck chạy thành công, **docker compose ps** hiển thị hai service đang chạy; khi Docker đã thu thập đủ kết quả healthcheck, trạng thái của chúng là **healthy**.

Từ máy host, thử gọi web API:

~~~bash
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
~~~

Trên Windows PowerShell, có thể dùng **curl.exe** nếu **curl** bị ánh xạ sang lệnh khác. Hai yêu cầu **/** liên tiếp, khi không có truy cập xen giữa, cho kết quả tương tự:

~~~json
{"message":"Web da ket noi Redis","redis_host":"redis","visits":1}
{"message":"Web da ket noi Redis","redis_host":"redis","visits":2}
~~~

Endpoint **/health** trả **{"status":"ok"}**. Số đếm tăng chứng minh web đã gửi lệnh sang Redis, thay vì tự tăng một biến trong bộ nhớ web.

Nếu API không phản hồi ngay, chạy **docker compose ps** và **docker compose logs --tail=60 web redis**. Redis cần khởi động và vượt healthcheck trước khi web bắt đầu; healthcheck của web cũng chạy theo chu kỳ, nên thời điểm trạng thái chuyển sang **healthy** có thể chậm hơn lúc web bắt đầu nghe cổng.

### 7. Kiểm tra DNS và TCP từ bên trong container

Kiểm thử từ host thông qua HTTP xác minh toàn tuyến. Để xem kết nối nội bộ, chạy lệnh **exec** bên trong service web:

~~~bash
docker compose exec web python -c "import os; print(os.environ['REDIS_HOST'])"
docker compose exec web python -c "import socket; print(socket.gethostbyname('redis'))"
docker compose exec web python -c "import redis; print(redis.Redis(host='redis', port=6379).ping())"
docker compose exec redis redis-cli ping
~~~

Kết quả mong đợi theo thứ tự:

1. Dòng **redis**: biến môi trường được truyền đúng vào container web.
2. Một địa chỉ IP nội bộ: DNS trong mạng Compose phân giải được tên service **redis**. Không nên ghi cứng IP này vào cấu hình.
3. **True**: client Python mở được kết nối TCP và gửi **PING** thành công.
4. **PONG**: Redis bên trong container tự phản hồi.

Để quan sát mạng, có thể chạy:

~~~bash
docker network ls
docker network inspect two-service-lab_app_net
~~~

Với tên project trong ví dụ, Compose thường tạo mạng mang tên **two-service-lab_app_net**. Nếu project name đã được ghi đè bằng tùy chọn **-p** hoặc biến môi trường liên quan, tên tài nguyên thực tế có thể khác. Hãy lấy tên trong **docker network ls** rồi kiểm tra mạng tương ứng.

Một phép thử chủ ý cho thấy khác biệt giữa hostname service và localhost:

~~~bash
docker compose exec web python -c "import redis; print(redis.Redis(host='localhost', port=6379, socket_connect_timeout=2).ping())"
~~~

Lệnh cuối **được kỳ vọng thất bại** với lỗi kết nối, vì Redis không chạy trong chính container web. Phép thử không làm thay đổi cấu hình dự án. Nếu đang dùng container khác, **localhost** cũng luôn chỉ container đang chạy lệnh đó.

### 8. Thứ tự khởi động khác với khả năng phục hồi

Khi chỉ khai báo phụ thuộc theo kiểu bắt đầu trước, web có thể được khởi tạo lúc Redis mới ở trạng thái **running** nhưng chưa phục vụ kết nối. Ở ví dụ này:

~~~yaml
depends_on:
  redis:
    condition: service_healthy
~~~

Compose chờ healthcheck **redis-cli ping** trả kết quả thành công rồi mới khởi tạo web. Đây là giải pháp cho **phụ thuộc lúc khởi động**, không phải bảo đảm Redis sẽ luôn sẵn sàng về sau.

Hãy quan sát sự cố khi Redis đang chạy bị dừng:

~~~bash
docker compose stop redis
docker compose ps
curl -i http://127.0.0.1:8000/
curl -i http://127.0.0.1:8000/health
~~~

Web vẫn có thể nhận HTTP request nhưng sẽ trả **503 Service Unavailable**, vì client không thể truy cập Redis. Sau một số chu kỳ healthcheck, web có thể chuyển sang **unhealthy**. Compose không tự khởi động lại web hay xử lý lại request thất bại chỉ vì Redis ngừng hoạt động.

Khôi phục Redis:

~~~bash
docker compose start redis
docker compose ps
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/
~~~

Sau khi Redis sẵn sàng, client của web có thể mở kết nối mới và các request tiếp theo hoạt động trở lại. Nếu gọi quá sớm, hãy kiểm tra trạng thái Redis và gọi lại. Với ứng dụng thực tế, cần thiết kế timeout, retry có giới hạn, backoff và cách trả lỗi rõ ràng cho caller; không nên coi **depends_on** là giải pháp cho mọi lỗi runtime.

### 9. Các tình huống cấu hình sai thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra và sửa |
|---|---|---|
| Web trả 503; log chứa lỗi kết nối **localhost:6379** | Đang dùng localhost trong container web | Đặt **REDIS_HOST: redis**, áp dụng lại cấu hình bằng **docker compose up -d** |
| Lỗi **Name or service not known** | Sai tên service; hai service không cùng network | So khớp **REDIS_HOST** với khóa **services.redis**; kiểm tra **networks** và DNS |
| Lỗi **Connection refused** tới redis:6379 | Redis chưa sẵn sàng, đã dừng hoặc cổng sai | **docker compose ps**, **docker compose logs redis**, kiểm tra healthcheck và cổng 6379 |
| Web không bắt đầu vì dependency failed | Redis không đạt điều kiện **service_healthy** | Đọc log Redis và kết quả healthcheck trước khi sửa web |
| Lỗi **port is already allocated** | Host đã dùng cổng 8000 | Đổi cổng bên trái thành **127.0.0.1:8001:8000**, sau đó truy cập host qua 8001 |
| Host không kết nối được tới **redis:6379** | Docker DNS chỉ dùng trong network container; Redis không publish cổng | Dùng **docker compose exec** để kiểm tra từ container; chỉ publish Redis nếu có nhu cầu được kiểm soát |
| Web chạy mã nguồn cũ | App đã được COPY vào image; image chưa build lại | Chạy **docker compose up -d --build web** |
| Web đang chạy nhưng báo **unhealthy** | Healthcheck gọi **/health** thấy Redis lỗi hoặc endpoint không đáp ứng | Kiểm tra **docker compose logs web redis** và gọi **/health** |

**Quy trình khoanh vùng sự cố nên đi theo thứ tự:** xác nhận **docker compose config** → đọc **docker compose ps** → xem **docker compose logs** → kiểm tra DNS bằng **socket.gethostbyname('redis')** → kiểm tra kết nối bằng **PING** từ web → gọi endpoint HTTP từ host. Cách này phân biệt được lỗi cấu hình, lỗi phân giải tên, lỗi kết nối TCP và lỗi xử lý trong ứng dụng.

### 10. Tự mở rộng và những giới hạn cần biết

Hai service đã có thể giao tiếp bằng tên service; đó là phần cốt lõi của bài. Khi mở rộng thành stack phát triển hoặc kiểm thử tích hợp nghiêm túc, hãy lưu ý:

- **Network:** hai service phải có ít nhất một network chung để web gọi **redis**. Khai báo rõ **app_net** giúp người học nhìn thấy ranh giới mạng. Nếu không khai báo network, Compose tự cấp một default network chung cho các service thuộc project theo mặc định.
- **Volume:** Redis của lab chưa khai báo named volume và cơ chế lưu bền vững riêng. Vì thế **không dựa vào bộ đếm của lab như dữ liệu cần bảo toàn** sau khi container được thay thế hoặc xóa. Để giữ dữ liệu Redis lâu dài, cần cấu hình persistence phù hợp (ví dụ AOF/RDB), mount volume ở thư mục dữ liệu và kiểm thử restore.
- **Biến môi trường:** **REDIS_HOST** và **REDIS_PORT** là cấu hình kết nối của web. Khi đổi tên service **redis** thành **cache**, cần thay đổi cả tên trong **depends_on** lẫn giá trị **REDIS_HOST: cache**.
- **Secrets:** lab cố ý không có mật khẩu để tập trung vào DNS nội bộ. Hệ thống dùng Redis ngoài phạm vi lab cần đánh giá xác thực, quyền truy cập, mã hóa kết nối và quản lý thông tin bí mật phù hợp; không hardcode credential trong image hoặc Git.
- **Healthcheck:** **redis-cli ping** cho biết Redis phản hồi lệnh; endpoint web **/health** còn kiểm tra được phụ thuộc Redis. Tùy ứng dụng, có thể cần thiết kế riêng mức kiểm tra liveness và readiness.
- **Tính tái tạo:** cùng một **compose.yaml**, Dockerfile và mã nguồn giúp dựng lại topology/service; nếu cần tái tạo chính xác hơn, cần khóa phiên bản image theo digest, quản lý phiên bản dependency và cung cấp dữ liệu test ổn định.

Kết thúc bài lab, dùng:

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa container cùng network do Compose tạo cho project. Bài lab chưa khai báo named volume, nên không cần **down -v**; trong những project có dữ liệu bền vững, tùy chọn **-v** có thể xóa volume và dữ liệu liên quan.

### 11. Bài tập tự kiểm tra

**Bài tập A – Xác nhận DNS.** Chạy **docker compose config --services**, **docker compose exec web** để in biến **REDIS_HOST**, rồi phân giải tên **redis** thành IP. Giải thích vì sao IP có thể thay đổi mà cấu hình web vẫn dùng **redis**.

**Bài tập B – Phân biệt host/container.** Chỉ ra ý nghĩa ba địa chỉ sau:

| Địa chỉ | Dùng từ đâu? | Kết quả mong đợi |
|---|---|---|
| **http://127.0.0.1:8000/** | Máy host | Gọi web qua cổng đã publish |
| **redis:6379** | Container web trên **app_net** | Kết nối tới Redis nội bộ |
| **localhost:6379** | Container web | Không kết nối được Redis trong lab |

**Bài tập C – Gây lỗi có kiểm soát.** Thử đổi **REDIS_HOST** của web thành **localhost**, chạy lại **docker compose up -d**, quan sát HTTP 503 và log, sau đó khôi phục **REDIS_HOST: redis** và chạy lại. Giải thích vì sao không phải lỗi do Redis chưa publish cổng.

**Bài tập D – Mất phụ thuộc khi đang chạy.** Dừng Redis bằng **docker compose stop redis**, kiểm tra **/health**, khởi động lại Redis và xác nhận web hồi phục. Phân biệt vai trò của **depends_on** trong giai đoạn khởi động với xử lý lỗi trong ứng dụng.

**Tiêu chí hoàn thành:** hai service chạy trên cùng network; web kết nối thành công bằng **redis:6379**; bộ đếm tăng qua các HTTP request; người học chứng minh được DNS hoạt động từ bên trong web, lý giải được localhost/ports và chẩn đoán được một lỗi kết nối có chủ đích.

Khi nắm vững cách thêm service thứ hai và kết nối bằng tên service, bạn đã có nền tảng để tiếp tục mở rộng Compose với database, worker, volume, secrets và các bài kiểm thử tích hợp nhiều container có thể tái tạo.
