# Vòng đời và lệnh CLI

## Sử dụng tùy chọn build, no-deps và force-recreate đúng tình huống

Một lệnh thường thấy khi phát triển ứng dụng nhiều container là **docker compose up -d**. Tuy nhiên, khi sửa mã nguồn, thay đổi cấu hình runtime hoặc muốn khởi tạo lại riêng một container, lệnh **up** mặc định không phải lúc nào cũng thể hiện rõ ý định của người vận hành. Docker Compose cung cấp ba tùy chọn quan trọng:

- **--build:** chủ động build image cho những service có cấu hình **build** trước khi khởi chạy.
- **--no-deps:** không khởi động các service phụ thuộc của service được chỉ định trong lần chạy lệnh đó.
- **--force-recreate:** tạo lại container ngay cả khi Compose không phát hiện thay đổi cấu hình hoặc image.

Đây là nội dung thuộc chương **Vòng đời và lệnh CLI** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng tới việc khai báo và vận hành stack nhiều container với service, network, volume, biến môi trường và healthcheck; xử lý quan hệ phụ thuộc, secrets, dữ liệu bền vững và sự cố trong môi trường phát triển hoặc kiểm thử tích hợp có thể tái tạo.

Bài học tập trung vào **quyết định dùng tùy chọn nào theo tình huống**, cách kết hợp chúng an toàn và cách chứng minh kết quả bằng trạng thái container, log, healthcheck và yêu cầu HTTP.

### 1. Mục tiêu sau bài học

Hoàn thành bài này, bạn có thể:

1. Phân biệt **build image**, **tạo/recreate container**, **khởi động container** và **restart tiến trình/container**.
2. Chọn **--build** khi mã nguồn hoặc Dockerfile đã thay đổi và cần image mới.
3. Dùng **--no-deps** khi chỉ thao tác với một service và đã xác nhận các phụ thuộc cần thiết đang sẵn sàng.
4. Dùng **--force-recreate** khi cần container mới dù cấu hình và image không đổi.
5. Kết hợp **--build --no-deps --force-recreate** đúng mục tiêu, không nhầm chúng với lệnh xóa dữ liệu.
6. Chẩn đoán lỗi do dependency chưa sẵn sàng, image chưa được build lại hoặc cấu hình container chưa được áp dụng.

### 2. Nắm rõ ba trạng thái của vòng đời

Docker Compose mô tả service trong **compose.yaml**, nhưng những phần tử được tạo ra từ cấu hình đó có vòng đời khác nhau.

| Đối tượng | Được tạo bằng thao tác nào? | Thay đổi nào đòi hỏi hành động mới? |
|---|---|---|
| **Image** | Pull image có sẵn hoặc build từ Dockerfile và source | Sửa source, Dockerfile hay nội dung được COPY vào image thường cần build lại |
| **Container** | Docker Engine tạo từ image với cấu hình runtime của service | Thay đổi image hoặc cấu hình container cần tạo lại để áp dụng |
| **Tiến trình trong container** | Chạy lệnh CMD/ENTRYPOINT khi container start | Có thể restart cùng container mà không đổi image/cấu hình |
| **Network/volume** | Compose tạo hoặc tham chiếu tài nguyên đã khai báo | Thường tồn tại độc lập với việc tạo lại một container; vòng đời tùy loại và lệnh dọn dẹp |

Ví dụ: Dockerfile chứa **COPY app.py .**. Sau khi sửa **app.py** trên máy host, container đang chạy vẫn dùng bản code đã được COPY vào image cũ. **docker compose restart api** chỉ dừng rồi chạy lại container hiện tại; nó **không build lại image**. Muốn đưa source mới vào container, cần **build lại image** và **recreate container** từ image mới.

Ngược lại, nếu chỉ đổi **environment** trong Compose thì thông thường **docker compose up -d api** có thể phát hiện thay đổi cấu hình và tạo lại container; không cần build image nếu source và Dockerfile không đổi.

~~~mermaid
flowchart TD
    A["Có thay đổi cần áp dụng?"] --> B{"Thay source/Dockerfile được đóng gói trong image?"}
    B -- "Có" --> C["docker compose up -d --build api"]
    B -- "Không" --> D{"Đổi cấu hình container?"}
    D -- "Có" --> E["docker compose up -d api"]
    D -- "Không" --> F{"Muốn thay container dù không có thay đổi?"}
    F -- "Có" --> G["docker compose up -d --force-recreate api"]
    F -- "Không" --> H["Giữ container hiện có"]
    C --> I{"Chỉ xử lý api và phụ thuộc đã sẵn sàng?"}
    E --> I
    G --> I
    I -- "Có" --> J["Thêm --no-deps"]
    I -- "Không" --> K["Cho Compose xử lý dependencies theo khai báo"]
~~~

Lưu ý: sơ đồ chỉ chỉ dẫn lựa chọn ở mức vận hành. Cả build, recreate và khởi động đều có thể thất bại vì registry, quyền filesystem, port host, dependency hoặc lỗi ứng dụng.

### 3. Chính xác ba tùy chọn làm gì?

#### 3.1. **--build**: build image trước khi chạy service

Ví dụ:

~~~bash
docker compose up -d --build api
~~~

Lệnh trên yêu cầu Compose **build image** cho service liên quan có khai báo **build**, sau đó khởi chạy hoặc cập nhật các container cần thiết. Nếu build tạo image mới, Compose có thể tạo lại container để dùng image đó.

**--build không có nghĩa là bỏ qua build cache.** Builder vẫn có thể dùng lớp cache nếu đầu vào tương ứng không thay đổi. Khi thực sự cần điều tra lỗi cache, có thể dùng:

~~~bash
docker compose build --no-cache api
docker compose up -d api
~~~

Với service chỉ khai báo **image** và không có **build**, **--build** không tự sinh ra Dockerfile hay build lại image lấy từ registry. Việc pull một tag image từ registry là bài toán khác, được xử lý bằng **docker compose pull** hoặc chính sách pull phù hợp.

Khi sửa **app.py** và Dockerfile dùng **COPY app.py .**, cách gọn để vừa build vừa chạy là **docker compose up -d --build api**. Nếu không sửa image mà chỉ đổi biến môi trường, thêm **--build** thường không cần thiết.

#### 3.2. **--no-deps**: bỏ bước khởi động dependency

Ví dụ:

~~~bash
docker compose up -d --no-deps api
~~~

Compose xử lý service **api** mà không khởi động những service được khai báo là dependency của nó trong lệnh đó, chẳng hạn **redis** hoặc **db** trong **depends_on**. Điều này hữu ích nếu database/cache **đang chạy và đủ khỏe**, bạn chỉ cần cập nhật API.

**--no-deps không xóa, không dừng và không cách ly dependency đang chạy.** Nó cũng không loại bỏ nhu cầu kết nối database/cache trong ứng dụng. Nếu dependency chưa tồn tại hoặc đang dừng, API vẫn có thể bắt đầu nhưng trả lỗi kết nối hoặc trở thành **unhealthy**.

Có **depends_on: condition: service_healthy** trong YAML cũng không có nghĩa **--no-deps** sẽ tự chạy và chờ service phụ thuộc; chính tùy chọn này yêu cầu bỏ qua bước khởi động dependency. Vì vậy phải kiểm tra dependency sẵn sàng trước khi dùng.

#### 3.3. **--force-recreate**: ép tạo lại container

Ví dụ:

~~~bash
docker compose up -d --force-recreate api
~~~

Thông thường, **up** so sánh cấu hình/image mong muốn với container hiện có và chỉ tạo lại khi cần. **--force-recreate** yêu cầu tạo lại container kể cả khi không phát hiện thay đổi.

Phân biệt:

- **Restart:** chạy lại **cùng container**, không tự cập nhật cấu hình hoặc image.
- **Recreate:** loại bỏ container cũ và tạo **container mới** từ image/cấu hình được Compose dùng.
- **Rebuild:** tạo hoặc cập nhật **image** từ Dockerfile/source.

**--force-recreate tự nó không rebuild image.** Nếu code mới chưa được build vào image, container được tạo lại vẫn chạy code cũ.

Đừng nhầm **--force-recreate** với **docker compose down -v**. Recreate container không có nghĩa xóa named volume. Tuy nhiên dữ liệu chỉ nằm trong lớp filesystem ghi của container cũ sẽ mất khi container bị thay thế; dữ liệu trong anonymous volume có quy tắc tái sử dụng riêng, cần kiểm tra cấu hình mount. Không thêm **--renew-anon-volumes** hoặc **down -v** khi chưa chủ ý xử lý dữ liệu tương ứng.

### 4. Đặt các lệnh cạnh nhau

| Lệnh | Build lại image? | Bỏ xử lý dependency? | Ép tạo container mới dù không đổi? | Tình huống |
|---|---|---|---|---|
| **docker compose up -d api** | Không chủ động build lại | Không | Không | Áp dụng cấu hình đã đổi hoặc chạy service |
| **docker compose up -d --build api** | Có, nếu service có **build** | Không | Không; recreate khi cần | Source/Dockerfile thay đổi |
| **docker compose up -d --no-deps api** | Không chủ động build lại | Có | Không | Chỉ cập nhật service khi dependency đã sẵn sàng |
| **docker compose up -d --force-recreate api** | Không chủ động build lại | Không | Có | Muốn thay container theo cấu hình/image hiện có |
| **docker compose up -d --build --no-deps api** | Có, nếu có **build** | Có | Không; recreate khi cần | Phát triển API mà không tác động khởi động dependency |
| **docker compose up -d --no-deps --force-recreate api** | Không chủ động build lại | Có | Có | Thay riêng API để reset trạng thái container/runtime |
| **docker compose up -d --build --no-deps --force-recreate api** | Có, nếu có **build** | Có | Có | Cần build mới và chắc chắn thay riêng API |
| **docker compose restart api** | Không | Không áp dụng quy trình **up** | Không | Chỉ cần khởi động lại container hiện tại |

**Lưu ý về phạm vi:** Trong những lệnh có **--no-deps**, Compose không khởi động dependency theo **depends_on**. Ở những lệnh còn lại, Compose có thể xét và xử lý service phụ thuộc theo cấu hình. Khi muốn cập nhật **riêng một service**, viết tên service ở cuối lệnh và cân nhắc **--no-deps** sau khi xác nhận dependency đã chạy.

**Không nên mặc định sử dụng cả ba tùy chọn cho mọi lần deploy.** Build lại gây tốn tài nguyên khi source không đổi; force recreate gây gián đoạn container không cần thiết; no-deps có thể bỏ qua dependency đang hỏng hoặc chưa chạy.

### 5. Bài thực hành: API Python và Redis

Ta dựng stack gồm hai service:

- **api**: HTTP API Python được build từ source; endpoint **/** tăng bộ đếm trong Redis, **/health** kiểm tra kết nối Redis.
- **redis**: sử dụng image **redis:7-alpine**, có healthcheck, named volume và lưu AOF để thuận tiện quan sát dữ liệu khi container được tạo lại.

Mục tiêu của lab là chủ động thay image API và tạo lại container API, trong khi Redis tiếp tục phục vụ yêu cầu.

#### 5.1. Điều kiện và cấu trúc thư mục

Cần Docker Engine và Compose v2 hoạt động, Internet để pull image/build dependency lần đầu, cổng **8000** của host trống, trình soạn thảo và terminal. Dùng thư mục riêng:

~~~text
compose-flags-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
~~~

Chạy mọi lệnh Compose tiếp theo **từ thư mục compose-flags-lab**.

#### 5.2. Tạo source của service api

Tạo **api/requirements.txt**:

~~~text
redis==6.2.0
~~~

Tạo **api/app.py**:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from redis import Redis
from redis.exceptions import RedisError


client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/", "/health"):
            return self.respond(404, {"error": "not found"})

        try:
            if self.path == "/health":
                client.ping()
                return self.respond(200, {"status": "ok"})

            count = client.incr("visit_count")
            return self.respond(200, {
                "source": "v1",
                "message": os.getenv("APP_MESSAGE", "Hello Compose"),
                "visits": count,
            })
        except RedisError as exc:
            self.log_error("Redis unavailable: %s", exc)
            return self.respond(503, {"status": "unhealthy"})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Tạo **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
EXPOSE 8000

CMD ["python", "-u", "app.py"]
~~~

Đoạn **COPY app.py .** là điểm then chốt: code đã được đóng gói vào image khi build. Thay **app.py** trên host không tự thay phiên bản code đang có trong container.

#### 5.3. Khai báo Compose

Tạo **compose.yaml**:

~~~yaml
name: compose-flags-lab

services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    build:
      context: ./api
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      APP_MESSAGE: "Hello Compose"
    depends_on:
      redis:
        condition: service_healthy
    ports:
      - "127.0.0.1:8000:8000"
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

volumes:
  redis_data:
~~~

Không khai báo network riêng vì Compose tạo **default network** cho project; hai service giao tiếp qua DNS nội bộ, trong đó API gọi **redis:6379**. Redis không publish cổng ra host. Service **api** chỉ publish cổng 8000 tại loopback của host cho bài lab.

**Healthcheck** của Redis chạy **redis-cli ping**; healthcheck của API gọi **/health** rồi kiểm thử Redis thông qua client Python. **depends_on** với **service_healthy** giúp Compose đợi Redis khỏe khi bắt đầu API trong các thao tác không bỏ qua dependency. Nó **không thay thế cơ chế chịu lỗi khi Redis mất kết nối sau đó**.

Redis trong lab không bật xác thực, chỉ dùng trong project phát triển cục bộ. Đừng mở Redis ra môi trường bên ngoài hoặc dùng nguyên cấu hình này với dữ liệu thật. Ở stack thực tế cần kiểm soát secrets, xác thực, quyền truy cập, backup và giới hạn tài nguyên.

#### 5.4. Khởi động lần đầu

~~~bash
docker compose version
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 api redis
~~~

Lệnh **up -d --build** build API và khởi động các service. Chờ healthcheck hoàn thành, sau đó gọi từ máy host:

~~~bash
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
~~~

Nếu dùng PowerShell có alias **curl**, hãy gọi **curl.exe**. Kết quả **/** dạng:

~~~json
{"source": "v1", "message": "Hello Compose", "visits": 1}
~~~

Giá trị **visits** sẽ tăng sau mỗi request thành công. Endpoint **/health** có kết quả **{"status":"ok"}** khi Redis sẵn sàng. Số đếm không nhất thiết bắt đầu ở 1 nếu bạn đã chạy lab và giữ nguyên named volume từ lần trước.

### 6. Tình huống A: mã nguồn thay đổi, cần **--build**

Mở **api/app.py**, thay:

~~~python
"source": "v1",
~~~

bằng:

~~~python
"source": "v2",
~~~

Chạy:

~~~bash
docker compose up -d --build api
docker compose ps
curl http://127.0.0.1:8000/
~~~

**Kỳ vọng:** trường **source** đổi thành **v2**. Compose build lại image cho API; nếu image thay đổi, **up** tạo container sử dụng image mới. Tham số **--force-recreate** thường **không cần** trong bước này vì Compose nhận biết image đã được cập nhật.

Để đối chiếu, nếu chỉ chạy:

~~~bash
docker compose restart api
~~~

thì Docker chỉ restart container đang có. Nếu phiên bản source mới **chưa từng được build và áp dụng**, API vẫn trả nội dung từ image cũ. Không nên thử kiểm chứng sự khác biệt này sau khi đã build thành công, vì lúc đó image mới đã được áp dụng; muốn tự thử hãy đổi **v2** thành **v3** rồi chạy **restart** trước khi **up --build**.

Có thể tách thao tác thành hai lệnh tương đương về ý định:

~~~bash
docker compose build api
docker compose up -d api
~~~

**--build** trên **up** chỉ là cách yêu cầu build trước khi chạy; nó không đồng nghĩa bỏ cache. Nếu build thấy source vẫn cũ, kiểm tra đường dẫn **build.context**, tệp **COPY**, **.dockerignore**, build output và image được container sử dụng.

### 7. Tình huống B: chỉ cập nhật API, dùng **--no-deps**

Giả sử Redis là dịch vụ đang chạy ổn định; bạn không muốn Compose khởi động hoặc xử lý lại dependency khi sửa API.

Trước tiên xác minh Redis thực sự đang chạy và sẵn sàng:

~~~bash
docker compose ps
docker compose exec redis redis-cli ping
~~~

Kỳ vọng **PONG** từ Redis và healthcheck **healthy** trong **docker compose ps** sau khi trạng thái ổn định.

Tiếp tục sửa **api/app.py** từ **"source": "v2"** thành **"source": "v3"**, rồi chạy:

~~~bash
docker compose ps -q redis
docker compose up -d --build --no-deps api
docker compose ps -q redis
docker compose ps
curl http://127.0.0.1:8000/
~~~

Hai lệnh **ps -q redis** trước/sau cho phép so sánh **container ID**: nếu Redis không bị thao tác bởi lệnh khác, ID Redis giữ nguyên. API đã build code mới, và **source** trở thành **v3**. Tùy chọn **--no-deps** bảo đảm thao tác **up** này không tự khởi động dependency Redis của API.

**Tình huống nên dùng:** sửa bug ở API, deploy lại một worker hoặc chạy một service mục tiêu trong stack kiểm thử tích hợp khi database và các dependency đều đang phục vụ ổn định.

**Tình huống không nên dùng:** khởi động stack mới trên máy sạch khi Redis chưa có, hoặc khi phụ thuộc đang lỗi. Nếu chạy **docker compose up -d --build --no-deps api** mà Redis chưa chạy, API có thể khởi động nhưng endpoint cần Redis trả HTTP 503 và healthcheck không đạt. Khi cần Compose tự xét phụ thuộc, bỏ **--no-deps** và dùng **docker compose up -d --build api** hoặc khởi chạy cả stack.

### 8. Tình huống C: không đổi image nhưng cần **--force-recreate**

Trong một số bài kiểm thử, bạn muốn chắc chắn container API là một thực thể mới dù Compose cho rằng image và cấu hình không đổi. Ví dụ: cần kiểm tra ứng dụng có khởi động đúng từ trạng thái container sạch hay không, thay container sau can thiệp thủ công trong container, hoặc xác minh một container mới gắn lại network và volume theo khai báo.

Ghi lại ID của API và Redis:

~~~bash
docker compose ps -q api
docker compose ps -q redis
~~~

Sau đó chạy:

~~~bash
docker compose up -d --no-deps --force-recreate api
docker compose ps -q api
docker compose ps -q redis
curl http://127.0.0.1:8000/
~~~

**Kỳ vọng:** container ID của **api** thay đổi; container ID của **redis** không đổi; API vẫn dùng code **v3** vì không có build source mới. Số đếm **visits** tiếp tục tăng do dữ liệu Redis ở service riêng vẫn tồn tại.

Tại sao kết hợp **--no-deps**? Vì bạn muốn phạm vi thao tác nằm ở **api**. Nếu không chỉ rõ, **up** có thể xét cả các dependency; trong bài lab không có nhu cầu đụng đến Redis.

**Cảnh báo về dữ liệu:** recreate container thay thế lớp ghi của container cũ. Mọi dữ liệu chỉ nằm trong lớp ghi đó, không được lưu ra volume hoặc hệ thống ngoài, sẽ mất. Named volume vẫn tồn tại qua việc recreate thông thường. Với **anonymous volume**, Compose có thể giữ volume đã gắn trước đó khi recreate; tùy chọn **-V / --renew-anon-volumes** là một cơ chế khác dùng để tạo anonymous volume mới. Không nhầm hành vi này với **down -v**, vốn có thể xóa dữ liệu volume của project.

### 9. Tình huống D: khi nào kết hợp cả ba tùy chọn?

Một câu lệnh có đủ ba tùy chọn là:

~~~bash
docker compose up -d --build --no-deps --force-recreate api
~~~

Câu lệnh thể hiện ba yêu cầu độc lập:

1. **--build:** build lại image của API từ source.
2. **--no-deps:** không khởi động Redis chỉ vì API khai báo dependency.
3. **--force-recreate:** tạo container API mới bất kể Compose có phát hiện khác biệt hay không.

**Sử dụng khi:** đã kiểm tra Redis sẵn sàng, source/Dockerfile có thể thay đổi và tác vụ yêu cầu **đảm bảo tạo lại riêng API** (ví dụ thử nghiệm tái khởi tạo một container từ image vừa build). Đây là tổ hợp hữu ích để thể hiện ý định rõ trong pipeline/test script.

**Không sử dụng máy móc khi:** chỉ cần khởi động stack lần đầu, dependency chưa chạy, có data tạm trong lớp ghi container cần giữ, hoặc chỉ đổi biến môi trường mà không cần rebuild image. Tổ hợp này có thể gây gián đoạn request trong lúc thay container; ở hệ thống phục vụ người dùng thật cần có chiến lược triển khai và kiểm thử phù hợp.

### 10. Bổ sung tình huống: đổi cấu hình mà không đổi source

Sửa trong **compose.yaml**:

~~~yaml
environment:
  REDIS_HOST: redis
  REDIS_PORT: "6379"
  APP_MESSAGE: "Config updated"
~~~

Đây là thay đổi **cấu hình runtime**, không sửa code được **COPY** vào image. Sau khi đảm bảo Redis đang healthy:

~~~bash
docker compose up -d --no-deps api
curl http://127.0.0.1:8000/
~~~

**Kỳ vọng:** trường **message** chuyển thành **Config updated** vì Compose phát hiện khác biệt cấu hình và tạo lại container để truyền environment mới. Không cần **--build**. **--force-recreate** cũng thường không cần bởi Compose đã có nguyên nhân để recreate.

Tương tự, dùng **docker compose restart api** không phải cách đáng tin để áp dụng thay đổi **environment** trong Compose vì nó chỉ restart container hiện tại, giữ cấu hình lúc container được tạo.

### 11. Kiểm chứng có hệ thống bằng CLI

| Kiểm tra | Lệnh | Điều xác minh |
|---|---|---|
| YAML có hợp lệ? | **docker compose config --quiet** | Compose parse và kiểm tra cấu hình hiệu lực |
| Những service nào có trong project? | **docker compose config --services** | Tên service để chỉ định ở cuối lệnh |
| Container nào đang chạy? | **docker compose ps** | State, health, cổng public |
| API đã được recreate? | **docker compose ps -q api** trước/sau | Container ID có đổi hay không |
| Redis có bị thay? | **docker compose ps -q redis** trước/sau | Dependency có giữ nguyên container ID không |
| Redis đã sẵn sàng? | **docker compose exec redis redis-cli ping** | Redis có phản hồi kết nối lệnh không |
| Lỗi build hay chạy? | **docker compose logs --tail=80 api redis** | Lỗi do ứng dụng/phụ thuộc khi container chạy |
| Container dùng image nào? | **docker compose images** | Image hiện gắn với container project |
| API trả đúng phiên bản? | **curl http://127.0.0.1:8000/** | Trường **source**, **message** và bộ đếm thực tế |
| API phụ thuộc có khỏe? | **curl -i http://127.0.0.1:8000/health** | HTTP 200 khi kết nối Redis được; 503 khi không |

Nếu **docker compose up** báo lỗi trước khi container chạy, hãy xem log của thao tác build/pull và đường dẫn build context. Nếu container chạy nhưng API trả 503, hãy xem healthcheck Redis, network service name **redis**, log API và cấu hình environment; **--force-recreate** sẽ không tự chữa được Redis đang hỏng.

### 12. Thí nghiệm có kiểm soát: rủi ro khi dùng **--no-deps**

Để quan sát giới hạn, hãy chủ động dừng Redis **trong lab**:

~~~bash
docker compose stop redis
docker compose up -d --no-deps --force-recreate api
docker compose ps
curl -i http://127.0.0.1:8000/health
~~~

Compose có thể tạo lại API dù Redis đang dừng, nhưng vì **--no-deps** nên không tự start Redis. Endpoint **/health** của API trả **503** khi không kết nối được; sau các lần probe, trạng thái có thể chuyển sang **unhealthy**. Điều này khẳng định **--no-deps không có nghĩa bỏ qua nhu cầu của API đối với Redis**.

Khôi phục:

~~~bash
docker compose start redis
docker compose exec redis redis-cli ping
curl -i http://127.0.0.1:8000/health
docker compose ps
~~~

Sau khi Redis thực sự sẵn sàng, API của lab có thể kết nối lại ở các request mới. Trong một ứng dụng thực tế, cần kiểm soát timeout, backoff, retry và hành vi khi phụ thuộc tạm mất kết nối. **depends_on** với điều kiện healthy hỗ trợ trình tự **khởi động**, không bảo đảm tự phục hồi cho mọi tình huống khi stack đang chạy.

### 13. Lỗi phổ biến và cách xử lý

| Triệu chứng | Lý do thường gặp | Hướng xử lý |
|---|---|---|
| Sửa **app.py** nhưng API vẫn trả **source** cũ | Chưa build image mới hoặc đang dùng image/container cũ | Kiểm tra **build.context**, **COPY**, chạy **up -d --build api** |
| **--build** có chạy nhưng code vẫn cũ | Sửa nhầm file, build context khác vị trí, **.dockerignore** loại file, cache/đầu vào không như mong đợi | Xem đường dẫn context, output build, nội dung trong image/container; nếu cần dùng **docker compose build --no-cache api** |
| **--force-recreate** nhưng API vẫn dùng code cũ | Tùy chọn này tạo container mới từ image hiện có, không rebuild | Thêm **--build** hoặc build thủ công trước |
| **--no-deps** và API **unhealthy** | Redis/database chưa chạy hoặc mất kết nối | Kiểm tra **docker compose ps**, **logs**, start/up dependency; xác nhận mạng và hostname |
| Dùng **restart** nhưng environment vẫn cũ | Container cũ giữ nguyên environment khi tạo | Dùng **docker compose up -d api** để áp dụng thay đổi cấu hình |
| Có code/config mới nhưng request vẫn lỗi | Lỗi ứng dụng hoặc healthcheck, không còn là lỗi CLI | Xem **logs**, kiểm thử endpoint và kết nối Redis |
| Cổng 8000 báo **already allocated** | Một process khác đã bind cổng host | Đổi cổng host hoặc giải phóng cổng rồi **up** lại |
| Redis mất dữ liệu sau khi dọn project | Volume bị xóa hoặc không cấu hình persistence đúng | Kiểm tra volume/AOF/backup; tránh dùng **down -v** khi cần giữ dữ liệu |
| Container ID không đổi sau **up -d api** | Compose không thấy thay đổi image hoặc cấu hình | Đây có thể là hành vi đúng; chỉ thêm **--force-recreate** nếu cần container mới |
| Muốn thay mọi container nhưng chỉ thay được API | Đã chỉ định **api** và/hoặc **--no-deps** | Xác định rõ phạm vi cần cập nhật; thao tác trên cả stack nếu thật sự cần |

**Lỗi chẩn đoán thường gặp:** thấy ứng dụng không phản hồi rồi liên tục chạy **--build --force-recreate**. Cách đó không sửa được cổng host bị chiếm, tên DNS sai, database chưa healthy hay secret không đúng. Trước tiên cần xác định lỗi nằm ở image, container hay dependency.

### 14. Quản lý dữ liệu và phạm vi tác động

Một số lệnh trông giống nhau nhưng khác nhau rõ về hậu quả:

| Lệnh | Container | Image | Named volume do Compose khai báo |
|---|---|---|---|
| **docker compose stop** | Dừng nhưng vẫn còn | Giữ | Giữ |
| **docker compose restart api** | Restart container API hiện tại | Giữ | Giữ |
| **docker compose up -d --force-recreate api** | Thay container khi áp dụng | Dùng image hiện có | Giữ theo mount đã khai báo |
| **docker compose down** | Xóa container/network của project | Thông thường giữ image | Mặc định giữ named volume |
| **docker compose down -v** | Xóa container/network và volume liên quan | Thông thường giữ image | Xóa volume được khai báo/anonymous volume gắn container, có thể mất dữ liệu |

**Đặc biệt chú ý:** dữ liệu quan trọng phải được lưu vào named volume/bind mount hoặc dịch vụ lưu trữ bên ngoài với backup/restore phù hợp. Recreate container không phải một thao tác backup. Trên môi trường dùng nhiều replica, hệ thống phục vụ request thật có thể cần cơ chế rolling update hoặc giải pháp orchestration chuyên dụng; một lệnh Compose **up --force-recreate** không tự bảo đảm zero downtime.

### 15. Bài tập tự thực hành

**Bài 1 – Chọn lệnh đúng.** Ghép tình huống với câu lệnh thích hợp:

| Tình huống | Câu lệnh gợi ý |
|---|---|
| Đổi source **api/app.py**, Redis cần được Compose khởi động nếu chưa chạy | **docker compose up -d --build api** |
| Đổi source API và Redis đang healthy, muốn hạn chế xử lý dependency | **docker compose up -d --build --no-deps api** |
| Không đổi source/config nhưng bắt buộc dùng một container API mới, Redis đang healthy | **docker compose up -d --no-deps --force-recreate api** |
| Muốn build lại API và ép một container API mới, không đụng khởi động Redis đang healthy | **docker compose up -d --build --no-deps --force-recreate api** |
| Chỉ đổi **APP_MESSAGE** trong Compose và Redis đang healthy | **docker compose up -d --no-deps api** |
| Chỉ cần restart API với image và environment hiện có | **docker compose restart api** |

**Bài 2 – Chứng minh recreate.** Ghi container ID của API và Redis, chạy **docker compose up -d --no-deps --force-recreate api**, ghi lại cả hai ID. Giải thích vì sao chỉ ID API đổi; dùng **curl** chứng minh dữ liệu đếm lượt vẫn còn ở Redis.

**Bài 3 – Xác định lỗi thao tác.** Một đồng đội sửa code API rồi chạy **docker compose restart api**, nhưng nội dung phản hồi vẫn cũ. Hãy nêu nguyên nhân, câu lệnh phù hợp và lệnh kiểm chứng. Gợi ý: đối chiếu mã được **COPY** vào image với lệnh **up -d --build api**, sau đó kiểm tra HTTP output.

**Bài 4 – Dependency dừng.** Thử dừng Redis, dùng **--no-deps --force-recreate** cho API và quan sát HTTP 503. Giải thích tại sao **depends_on** không tự sửa tình huống này, rồi khôi phục Redis.

**Bài 5 – Không đánh mất dữ liệu.** Giải thích tại sao không nên dùng **docker compose down -v** chỉ để triển khai code API mới. Chỉ rõ dữ liệu trong **redis_data** khác dữ liệu trong lớp ghi container API thế nào.

### 16. Checklist quyết định trước khi chạy

- [ ] Tôi biết **service mục tiêu** là gì và cần thao tác toàn stack hay chỉ một service.
- [ ] Nếu source/Dockerfile thay đổi, tôi đã quyết định **có cần --build**.
- [ ] Nếu chọn **--no-deps**, tôi đã xác minh dependency đang chạy và sẵn sàng.
- [ ] Nếu chọn **--force-recreate**, tôi biết vì sao bắt buộc cần container mới và những dữ liệu tạm nào có thể mất.
- [ ] Tôi biết **--build** không có nghĩa **--no-cache**, và **--force-recreate** không có nghĩa rebuild.
- [ ] Tôi đã kiểm tra **docker compose config --quiet**, đủ quyền truy cập image và cổng host.
- [ ] Tôi biết cách xác nhận kết quả qua **ps**, container ID, log, healthcheck và endpoint.
- [ ] Tôi không dùng **down -v** trên volume chứa dữ liệu cần giữ.

**Kết quả mong đợi:** Bạn có thể chọn và kết hợp **--build**, **--no-deps** và **--force-recreate** theo yêu cầu thực tế của một stack Compose nhiều container. Quyết định dựa trên thứ đã thay đổi — image, cấu hình container hay trạng thái dependency — và được kiểm chứng bằng đầu ra CLI, không dựa vào việc chạy lệnh thật nhiều lần.
