# Profiles và dịch vụ tùy chọn

## Phân biệt service không gắn profile với service tùy chọn

Một dự án Docker Compose thường có các service bắt buộc như **API, database hoặc Redis** và các service chỉ cần ở một số tình huống như **công cụ chẩn đoán, giao diện quản trị, tác vụ smoke test, trình tạo dữ liệu mẫu**. Nếu mọi service đều được khởi động mỗi lần chạy **docker compose up**, stack vừa tốn tài nguyên, vừa tăng bề mặt truy cập và khiến kết quả chạy local hoặc CI khó dự đoán.

Docker Compose giải quyết nhu cầu đó bằng thuộc tính **profiles** dưới từng service. Quy tắc cơ bản là:

- **Service không khai báo profiles** thuộc mô hình được kích hoạt mặc định. Với lệnh **docker compose up -d** không chỉ đích danh service và không có profile bổ sung, các service loại này được khởi động.
- **Service có khai báo profiles** là service tùy chọn theo profile. Nếu không có profile nào phù hợp được kích hoạt, nó **không tham gia tập service khởi động mặc định**.
- Một service gắn profile vẫn có thể được **chạy khi chỉ đích danh nó trên CLI**, ngay cả khi chưa kích hoạt profile tương ứng. Việc gọi đích danh **không đồng nghĩa tự khởi động tất cả service khác có cùng profile**.

Bài thuộc chương **Profiles và dịch vụ tùy chọn** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu module là sử dụng Docker Compose để khai báo và vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc và secrets, từ đó tái tạo môi trường phát triển/kiểm thử tích hợp và xử lý sự cố. Trong bài này, ta tập trung vào **phân loại service mặc định và service tùy chọn**, kích hoạt profile đúng cách, kiểm tra dependencies và tránh nhầm profile với môi trường hoặc cơ chế bảo mật.

### 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhìn vào **services.<service>.profiles** để xác định service mặc định hay tùy chọn.
2. Dự đoán tập service được chọn khi chạy **docker compose up -d** không bật profile.
3. Kích hoạt dịch vụ tùy chọn bằng **--profile** hoặc **COMPOSE_PROFILES**.
4. Hiểu ý nghĩa của việc khai báo **nhiều profile cho cùng một service**: chỉ cần **một** profile phù hợp được bật.
5. Giải thích tình huống **gọi đích danh một service** có profile mà **các service khác cùng profile vẫn không tự được chạy**.
6. Phân biệt profile activation với **depends_on**, healthcheck, network và lệnh chỉ định service cụ thể.
7. Vận hành lab gồm **API + Redis** mặc định, **inspector/trace_helper** tùy chọn và **smoke test** theo profile.
8. Kiểm chứng kết quả bằng **docker compose config --profiles**, **ps -a**, **logs** và các lệnh thực tế bên trong container.
9. Phát hiện thiết kế dependency sai khi một service bắt buộc lại phụ thuộc vào service đang bị profile lọc khỏi mô hình.
10. Sử dụng profiles an toàn trong local, CI và production mà không dựa vào profile như một biện pháp phân quyền.

### 2. Profiles thay đổi tập service được chọn, không làm đổi cách network vận hành

Ví dụ đơn giản:

~~~yaml
services:
  api:
    image: example/api:dev

  cache:
    image: redis:7-alpine

  inspector:
    image: python:3.12-slim
    profiles:
      - tools
~~~

Với cấu hình này:

| Service | Có trường profiles? | Khi chạy up mặc định | Khi kích hoạt tools |
|---|---|---|---|
| **api** | Không | Được chọn | Vẫn được chọn |
| **cache** | Không | Được chọn | Vẫn được chọn |
| **inspector** | **tools** | Không được chọn | Được chọn |

Từ đây, bạn có thể rút ra ba kết luận quan trọng:

**Thứ nhất:** Service mặc định **không cần ghi** profiles: [] để biểu thị rằng nó là mặc định; chỉ cần không khai báo thuộc tính **profiles**.

**Thứ hai:** Bật **tools** không tắt **api/cache**. Profile bổ sung các service phù hợp vào mô hình đang hoạt động; nó không tạo một Compose project khác theo mặc định.

**Thứ ba:** Profiles không tự tạo network riêng, không đổi cổng và không thay đổi image. Service inspector khi được bật vẫn cần đúng network, biến môi trường và đường dẫn để kết nối tới API; tên **tools** không cung cấp đặc quyền hay kết nối mạng đặc biệt.

**Phân biệt “được bật trong mô hình” và “đang chạy”:** Một service không gắn profile luôn có mặt trong tập mặc định, nhưng lệnh **docker compose up -d api** được gọi với service đích sẽ không nhất thiết chạy tất cả service mặc định khác; nó chủ yếu chạy service đích và dependencies cần thiết. Do đó câu “service mặc định luôn chạy” là không chính xác nếu không nói rõ ngữ cảnh lệnh.

### 3. Profile được khai báo ở đâu?

Compose profiles được khai báo **dưới từng service**, với kiểu danh sách:

~~~yaml
services:
  api:
    image: example/api:dev

  debug_shell:
    image: python:3.12-slim
    profiles:
      - tools

  smoke:
    image: python:3.12-slim
    profiles:
      - qa
~~~

Không có ý nghĩa tương đương khi tự thêm một top-level block tùy ý:

~~~yaml
# Sai cách diễn đạt mong đợi; không tạo profile cho service.
profiles:
  tools:
    - debug_shell
~~~

Hãy gắn danh sách profiles trực tiếp cho từng service. Một profile có thể được nhiều service chia sẻ. Tên profile nên đơn giản, ví dụ **tools**, **qa**, **observability**, **loadtest**; tuân thủ quy tắc đặt tên hợp lệ của Compose, tránh khoảng trắng và ký tự đặc biệt khó xử lý qua CLI.

**Không nhầm singular và plural:** trường của Compose là **profiles**, không phải **profile**. Kiểm tra schema bằng **docker compose config --quiet** để phát hiện các khóa sai.

### 4. Ba cách kích hoạt service tùy chọn

#### 4.1. Kích hoạt qua CLI --profile

~~~bash
docker compose --profile tools up -d
~~~

Lệnh trên chọn các service không có profile cùng tất cả service có chứa **tools** trong danh sách profiles, rồi áp dụng lệnh up cho mô hình được bật.

Kích hoạt nhiều profile:

~~~bash
docker compose --profile tools --profile qa up -d
~~~

Với plugin hỗ trợ wildcard profiles:

~~~bash
docker compose --profile "*" up -d
~~~

Dấu nháy quanh **"*"** ngăn một số shell mở rộng wildcard thành danh sách tên file. Chỉ bật mọi profile khi biết các service tùy chọn có tác dụng gì; một số profile có thể chứa job chạy một lần, load test hoặc công cụ dùng nhiều tài nguyên.

**Thứ tự lệnh dễ nhớ:** **docker compose --profile tools up -d**, trong đó **--profile** là tùy chọn của Compose CLI trước subcommand **up**.

#### 4.2. Kích hoạt qua COMPOSE_PROFILES

Trên shell tương thích POSIX, có thể dùng:

~~~bash
COMPOSE_PROFILES=tools docker compose up -d
COMPOSE_PROFILES=tools,qa docker compose config --profiles
~~~

Ở dòng thứ hai, hai profile được phân tách bằng **dấu phẩy**, không phải dấu hai chấm dùng cho một số trường hợp **COMPOSE_FILE**.

Trên PowerShell, ví dụ:

~~~powershell
$env:COMPOSE_PROFILES = "tools,qa"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
~~~

Xóa biến sau lab giúp các lệnh Compose tiếp theo không bị ảnh hưởng ngoài dự định. Compose có thể đọc các biến cấu hình CLI từ môi trường shell hoặc tệp **.env** theo quy tắc của nó, vì vậy **không có --profile trên lệnh không bảo đảm tất cả profile đang tắt** nếu **COMPOSE_PROFILES** đã được đặt.

Ví dụ nội dung **.env** dùng trong một dự án có chủ đích:

~~~dotenv
COMPOSE_PROFILES=tools
~~~

Tệp này có thể làm tools được bật trong các lệnh Compose chạy từ ngữ cảnh tương ứng. Không lẫn với **services.api.env_file**, vì **env_file** cấp biến cho tiến trình container, không phải công cụ chính để chọn profiles trong Compose CLI.

#### 4.3. Chỉ đích danh một service có profile

~~~bash
docker compose up -d debug_shell
~~~

Khi service **debug_shell** được nhắm đích danh, Compose có thể kích hoạt profile của **chính service đích** để chạy nó, dù bạn không gõ **--profile tools**.

Nhưng giả sử còn một service **inspector** cũng dùng profile tools: lệnh đích danh **debug_shell** **không tự chuyển thành “chạy mọi service profile tools”**. Compose lựa chọn service đích và dependencies mà nó cần; các service khác chỉ cùng nhãn profile không mặc nhiên được chạy.

Đây là ngoại lệ rất quan trọng đối với quy tắc “service có profiles bị loại khỏi up mặc định”. Ngoại lệ chỉ áp dụng **khi người dùng chủ động nhắm service**, không phải một cơ chế đổi tất cả service cùng profile thành mặc định.

### 5. Nhiều profile trên một service: logic HOẶC

Một service có thể khai báo:

~~~yaml
services:
  inspector:
    image: python:3.12-slim
    profiles:
      - tools
      - qa
~~~

**inspector được kích hoạt nếu tools hoặc qa được bật**; không cần kích hoạt cả hai. Nói theo logic:

~~~text
enabled(inspector)
  = profile "tools" đang hoạt động
    HOẶC profile "qa" đang hoạt động
    HOẶC inspector được nhắm đích danh theo thao tác phù hợp
~~~

Một sự nhầm lẫn thường gặp là nghĩ **profiles: [tools, qa]** có nghĩa chỉ chạy khi **tools VÀ qa** cùng bật. Nó không phải biểu thức AND.

Trong hệ thống thực tế, một inspector hữu ích cả khi developer debug (**tools**) lẫn khi pipeline integration test (**qa**). Nhưng cần xác nhận việc chạy inspector trong QA không làm lộ secrets hoặc tạo endpoint ngoài ý muốn.

### 6. Sơ đồ quyết định một service được chọn hay không

~~~mermaid
flowchart TD
    Start["Xét một service trong compose.yaml"] --> Default{"Có khai báo profiles?"}
    Default -->|"Không"| Base["Được bật trong mô hình mặc định"]
    Default -->|"Có"| Target{"Đang được nhắm đích danh?"}
    Target -->|"Có"| Explicit["Có thể chạy service đích và dependencies"]
    Target -->|"Không"| Active{"Có ít nhất một profile đang bật?"}
    Active -->|"Có"| Opt["Được chọn bởi profile"]
    Active -->|"Không"| Skip["Không nằm trong tập up mặc định"]
    Base --> Up["Áp dụng theo subcommand/targets"]
    Explicit --> Up
    Opt --> Up
~~~

**Tập profile hoạt động** là đầu vào của Compose; nó có thể đến từ **--profile**, **COMPOSE_PROFILES** hoặc ngữ cảnh lệnh. **Tập service cần tạo** còn chịu ảnh hưởng của tên service được chỉ định và **depends_on**.

Vì vậy, khi debug hãy tự hỏi riêng:

1. Profile nào đang hoạt động?
2. Lệnh có chỉ tên service đích không?
3. Service có dependencies nào?
4. Container nào thực sự đang tồn tại từ các lần chạy trước?

Chỉ một câu trả lời “đang bật tools” là chưa đủ để kết luận mọi container trong project đang ở trạng thái running.

### 7. Profiles tương tác với depends_on thế nào?

Một thiết kế hợp lý: service tùy chọn phụ thuộc service mặc định.

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: example/api:dev
    depends_on:
      - cache

  inspector:
    image: python:3.12-slim
    profiles:
      - tools
    depends_on:
      - api
~~~

- **docker compose up -d** không kích hoạt inspector nhưng vẫn chạy api và cache.
- **docker compose --profile tools up -d** chọn inspector và các service mặc định; quan hệ phụ thuộc được xử lý.
- **docker compose up -d inspector** nhắm inspector và có thể chạy các dependencies **api/cache** theo đúng đồ thị.

Tình huống cần tránh: **service bắt buộc lại phụ thuộc một service tùy chọn**.

~~~yaml
# Chỉ minh họa cấu hình có rủi ro; không dùng trong lab chính.
services:
  api:
    image: example/api:dev
    depends_on:
      - debug_helper

  debug_helper:
    image: python:3.12-slim
    profiles:
      - tools
~~~

Khi không bật **tools**, service **debug_helper** không có trong mô hình mặc định; nhưng api lại yêu cầu nó. Điều này có thể làm Compose báo mô hình dependency **không hợp lệ**. Không nên nghĩ **depends_on** luôn tự bật mọi profile bị thiếu để cứu cấu hình.

Giải pháp thường là **đảo chiều phụ thuộc**: chính công cụ tùy chọn phụ thuộc API. Nếu dependency thực sự bắt buộc cho chức năng chính, hãy xem xét bỏ profiles của dependency đó. Với các service tùy chọn phụ thuộc service tùy chọn khác, cần bảo đảm **các profile hoạt động và điều kiện phụ thuộc tạo nên một đồ thị hợp lệ**. Không dựa vào tên profile như một cơ chế tự giải quyết lỗi topology.

**Thứ tự khởi động:** **depends_on** dạng ngắn thường chỉ quản lý thứ tự start. Khi cần readiness thật, dùng healthcheck cho dependency cùng **condition: service_healthy**. **Profiles quyết định chọn ai**, còn **depends_on** quyết định mối phụ thuộc trong tập đã chọn; hai cơ chế không thay thế nhau.

### 8. Lab hoàn chỉnh: hai service mặc định và ba service tùy chọn

Ta tạo project **compose-profiles-lab** gồm năm service:

| Service | Vai trò | Profiles | Loại |
|---|---|---|---|
| **cache** | Redis, có named volume và healthcheck | Không có | Mặc định |
| **api** | HTTP API tự build, gọi Redis, có healthcheck | Không có | Mặc định |
| **inspector** | Container Python dùng để kiểm tra API/Redis | **tools**, **qa** | Tùy chọn; OR giữa hai profile |
| **trace_helper** | Container Python giữ sống để quan sát DNS/kết nối | **tools** | Tùy chọn |
| **smoke** | Job Python one-shot kiểm tra API rồi exit 0/1 | **qa** | Tùy chọn |

Ta sẽ chạy **up mặc định**, sau đó bật tools, qa và thử **chỉ đích danh inspector**. Các profile names không làm Docker tự tạo network riêng; service nào được chạy đều tham gia network mặc định của project khi không khai báo network khác.

#### 8.1. Chuẩn bị

Cần Docker Engine và Docker Compose plugin v2 hiện đại đang chạy, trình soạn thảo, terminal và kết nối mạng lần đầu để pull image. Host TCP **8080** cần đang rảnh; nếu đã bị chiếm, đổi phần **HOST_PORT** trong **api.ports** của lab.

~~~bash
docker version
docker compose version
docker info
~~~

Tạo thư mục:

~~~text
compose-profiles-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

Toàn bộ lệnh **docker compose** bên dưới chạy **từ thư mục compose-profiles-lab**. Để kết quả profile không bị thay đổi ngoài dự định, trước khi bắt đầu hãy kiểm tra không có biến **COMPOSE_PROFILES** từ shell hoặc **.env** của project đang được áp dụng. Bài lab không cần tạo file **.env**.

#### 8.2. Tạo API tự kiểm tra Redis

Nội dung **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def redis_ping():
    try:
        with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            return conn.recv(64).startswith(b"+PONG\r\n")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        ok = redis_ping()
        payload = (
            {"status": "ok" if ok else "unhealthy"}
            if self.path == "/health"
            else {
                "service": "api",
                "cache_host": CACHE_HOST,
                "redis_ok": ok,
            }
        )

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200 if ok else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("API listening at 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API trả HTTP 200 khi Redis phản hồi PONG và 503 nếu không. Điều này giúp healthcheck kiểm tra một điều kiện có ý nghĩa hơn là chỉ xem tiến trình Python còn chạy. Nhưng **Redis PING vẫn không chứng minh mọi nghiệp vụ đều thành công**. Các thông tin JSON trong bài không chứa secrets; không xuất biến môi trường hay token thực tế ra endpoint debug.

Tạo **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Tạo **api/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

API nghe **0.0.0.0:8000 trong container**, còn Compose chỉ publish host loopback **127.0.0.1:8080**, nhằm hạn chế truy cập từ các interface host khác trong lab. Redis không publish cổng host; API vẫn gọi được **cache:6379** nhờ DNS service trên network Compose.

#### 8.3. Tạo compose.yaml

~~~yaml
name: compose-profiles-lab

services:
  cache:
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
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    ports:
      - "127.0.0.1:8080:8000"
    depends_on:
      cache:
        condition: service_healthy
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

  inspector:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    profiles:
      - tools
      - qa
    depends_on:
      api:
        condition: service_healthy

  trace_helper:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    profiles:
      - tools

  smoke:
    image: python:3.12-slim
    profiles:
      - qa
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -u
      - -c
      - |
        import json
        import urllib.request

        with urllib.request.urlopen("http://api:8000/", timeout=3) as response:
            payload = json.load(response)
            assert response.status == 200
            assert payload["redis_ok"] is True
            print("SMOKE PASS: api and Redis are reachable", flush=True)

volumes:
  redis_data:
~~~

**Giải thích cấu hình:**

- **api/cache** không có **profiles**, nên được chọn khi chạy **docker compose up -d** mặc định.
- **inspector** có **hai profile tools và qa**. Bật **một trong hai** là đủ để inspector tham gia.
- **trace_helper** chỉ có **tools**. Bật qa không làm trace_helper chạy.
- **smoke** chỉ có **qa**, chạy một lần để kiểm tra HTTP và kết thúc thành công nếu API/Redis hoạt động.
- Các optional service không có **ports**; chúng gọi API qua **api:8000** trên network nội bộ.
- **depends_on: api: service_healthy** trong inspector/smoke bảo đảm Compose chờ API healthy lúc khởi tạo theo ngữ cảnh dependency áp dụng.
- **redis_data** giữ dữ liệu Redis qua recreate/down thông thường. **Persistence này không phải backup**.

Hai container inspector và trace_helper cố tình dùng **sleep(3600)** để tồn tại đủ lâu cho bài thử. Trong production, không dùng container chỉ sleep làm hệ thống giám sát; thay chúng bằng công cụ thực có purpose, giới hạn tài nguyên và bảo mật phù hợp. Sau khoảng một giờ, container sleep có thể tự thoát; nếu cần thử tiếp, khởi động lại service tùy chọn.

Service smoke là một **one-shot job**, nên sau khi hoàn tất nó có thể hiển thị **Exited (0)** trong **docker compose ps -a**, không phải running. **Exited (0) đối với một job kiểm thử thành công không đồng nghĩa job bị lỗi**.

### 9. Thí nghiệm A: chạy không profile

Đảm bảo không có COMPOSE_PROFILES đang được áp dụng, rồi kiểm tra cấu hình và profiles đã khai báo:

~~~bash
docker compose config --quiet
docker compose config --profiles
~~~

**config --profiles** dùng để liệt kê các tên profile trong model; với lab, mong đợi có **tools** và **qa**. **Liệt kê profile khả dụng không đồng nghĩa những profile ấy đã được bật**.

Khởi động mặc định:

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=30 api cache
~~~

Sau khi API/Redis healthy:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Trên PowerShell, nếu **curl** là alias khác, có thể dùng **curl.exe**.

Ví dụ phản hồi:

~~~json
{
  "service": "api",
  "cache_host": "cache",
  "redis_ok": true
}
~~~

**Kỳ vọng của lần chạy đầu tiên từ project sạch:** Có container cho **api** và **cache**; **inspector**, **trace_helper** và **smoke** chưa được tạo chỉ vì chúng tồn tại trong tệp YAML.

Đừng suy luận bằng cách đếm danh sách service xuất ra từ **docker compose config --services**: lệnh này mô tả các service trong model theo tùy chọn/profile của phiên bản CLI, **không xác nhận container nào đã được tạo**. Bằng chứng vận hành là **docker compose ps -a** và các lệnh kiểm tra container thực tế.

**Nhấn mạnh:** Mặc dù inspector không chạy, API vẫn truy cập Redis. Profiles không làm mất dependency bắt buộc giữa hai service mặc định.

### 10. Thí nghiệm B: chỉ bật tools

Tiếp tục trên project đã chạy mặc định:

~~~bash
docker compose --profile tools up -d
docker compose --profile tools ps -a
~~~

Kỳ vọng:

| Service | Khi bật tools | Lý do |
|---|---|---|
| **cache** | Chạy | Không gắn profile |
| **api** | Chạy | Không gắn profile |
| **inspector** | Chạy | Chứa **tools** trong danh sách profiles |
| **trace_helper** | Chạy | Chứa **tools** |
| **smoke** | Không tự chạy | Chỉ gắn **qa** |

Kiểm tra từ chính inspector, không cần cài curl vì Python standard library có urllib:

~~~bash
docker compose --profile tools exec inspector python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/', timeout=3).read().decode())"
~~~

Và từ trace_helper:

~~~bash
docker compose --profile tools exec trace_helper python -c "import socket; print(socket.gethostbyname('api'))"
~~~

Nếu cả hai thành công, bạn đã chứng minh service tùy chọn được chọn bởi profile **vẫn dùng network/DNS của project**, chứ không được chuyển vào một network tên tools.

**Không hiểu nhầm:** Lệnh có **--profile tools** đã kích hoạt toàn bộ service gắn tools trong model. Cách này khác với chỉ đích danh inspector ở thí nghiệm tiếp theo.

### 11. Thí nghiệm C: nhắm một service, không bật tất cả service cùng profile

Để so sánh có kiểm soát, dừng project lab sau thí nghiệm B. Đối với lab này có cả tools và qa, có thể dùng tập profile đầy đủ ở lệnh dọn:

~~~bash
docker compose --profile tools --profile qa down
~~~

Lệnh **down** mặc định giữ named volume **redis_data**. Không thêm **-v** nếu muốn giữ dữ liệu. Lưu ý rằng khi đổi tập profile, các container tùy chọn đã được tạo ở lần chạy trước **không nhất thiết tự biến mất** chỉ vì một lệnh sau không kích hoạt chúng; vì vậy cần reset có chủ đích trước khi so sánh trạng thái từ một project sạch.

Bây giờ **không bật --profile** nhưng nhắm inspector:

~~~bash
docker compose up -d --build inspector
docker compose --profile tools --profile qa ps -a
~~~

Kỳ vọng:

- **inspector** được tạo vì bạn **chỉ đích danh nó**, dù nó có profiles **tools, qa**.
- **api** và **cache** được khởi tạo theo **depends_on** của inspector và API.
- **trace_helper** **không tự chạy**, dù cũng gắn tools.
- **smoke** **không tự chạy**, dù cũng gắn qa.

Đây là điểm phân biệt trọng tâm: **targeting inspector không tương đương chạy --profile tools --profile qa up**. Trong lệnh targeting, Compose có thể kích hoạt profile của service được nhắm để chọn nó, nhưng **không tự kéo mọi peer chỉ cùng profile** vào tập service chạy.

Kiểm chứng inspector:

~~~bash
docker compose --profile tools exec inspector python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/health', timeout=3).status)"
~~~

Kỳ vọng HTTP status **200** sau khi API và cache khỏe.

**Cảnh báo về dependencies:** Nếu inspector phụ thuộc một service khác đang bị loại do profile không phù hợp, mô hình có thể không hợp lệ. Trong lab, inspector chỉ phụ thuộc **api** không gắn profile, nên lệnh targeting có dependency graph hợp lệ.

### 12. Thí nghiệm D: bật qa và chạy một one-shot smoke test

Reset lại để dễ quan sát:

~~~bash
docker compose --profile tools --profile qa down
~~~

Bật qa:

~~~bash
docker compose --profile qa up -d --build
docker compose --profile qa ps -a
docker compose --profile qa logs --tail=30 smoke
~~~

Kỳ vọng:

| Service | Kết quả thông thường khi bật qa |
|---|---|
| **cache** | Running/healthy |
| **api** | Running/healthy |
| **inspector** | Running: có **qa** trong danh sách profiles |
| **smoke** | Chạy một lần rồi **Exited (0)** nếu PASS |
| **trace_helper** | Không được chọn vì chỉ có tools |

Log smoke mong đợi có:

~~~text
SMOKE PASS: api and Redis are reachable
~~~

Nếu job trả exit code khác 0, xem **docker compose logs smoke**, trạng thái API và Redis, healthcheck và DNS nội bộ. **Không khẳng định PASS chỉ vì lệnh up chạy xong**; cần kiểm chứng exit status của smoke job và thông điệp thực tế.

Để chạy riêng smoke theo yêu cầu, thay vì bật profile qa cho cả project, có thể dùng lệnh nhắm service:

~~~bash
docker compose run --rm smoke
~~~

Khi nhắm đích danh **smoke**, Compose cho phép chạy service đó dù chưa có **--profile qa**, và sẽ xét dependencies của smoke. **run --rm** tạo container one-off và dọn container one-off sau khi kết thúc; nó không giống hệt vòng đời của **up**, và sẽ không tự khởi động các service khác chỉ cùng profile qa, chẳng hạn inspector, nếu chúng chưa chạy.

**Lưu ý kết quả thí nghiệm:** Nếu inspector vẫn đang chạy do bước bật qa ngay trước đó, lệnh **run --rm smoke** không có tác dụng xóa inspector. Muốn chứng minh smoke targeting chỉ chọn smoke và dependency từ trạng thái sạch, hãy reset bằng **down** rồi chạy lệnh targeting.

### 13. Thí nghiệm E: bật nhiều profile và logic OR

Sau khi dừng/reset các container thử nghiệm, chạy:

~~~bash
docker compose --profile tools --profile qa up -d --build
docker compose --profile tools --profile qa ps -a
~~~

Tất cả service của bài lab được chọn: api, cache, inspector, trace_helper và smoke (smoke có thể đã kết thúc sau khi chạy). **inspector vẫn chỉ là một service**, không tự tạo hai bản sao vì cả tools và qa đều bật.

| Profiles hoạt động | Inspector (tools, qa) | Trace helper (tools) | Smoke (qa) |
|---|---|---|---|
| Không có | Không | Không | Không |
| **tools** | Có | Có | Không |
| **qa** | Có | Không | Có |
| **tools, qa** | Có (một service) | Có | Có |

Mô hình này tương đương phép toán **OR** trên danh sách profiles của từng service. Không phải một hệ thống cấp quyền: chọn qa không cho service API quyền mới, và tắt qa cũng không cấm người có quyền Docker truy cập image/secret hay trực tiếp chạy một service.

### 14. Profiles không phải công cụ bật/tắt container đang chạy liên tục

Một tình huống dễ gây nhầm:

1. Bạn chạy **docker compose --profile tools up -d**, inspector và trace_helper được tạo.
2. Tiếp theo bạn chạy **docker compose up -d** không có profile.
3. Bạn mong inspector và trace_helper tự bị xóa hoặc tự dừng vì tools đã không còn bật.

**Không nên kỳ vọng như vậy.** Profiles chủ yếu xác định **tập service của lệnh Compose hiện tại**. Chúng không phải một bộ điều khiển liên tục cưỡng chế trạng thái của mọi container đã tạo ở các lần chạy trước. Muốn dừng service tùy chọn, hãy làm có chủ đích:

~~~bash
docker compose --profile tools stop inspector trace_helper
~~~

Tùy ngữ cảnh CLI/phiên bản và tập profile đang hoạt động, khi thao tác theo tên service có profile, bạn có thể cần chỉ rõ profile hoặc đảm bảo service được nhận diện như target. Để dọn toàn bộ project lab, dùng nhất quán một lệnh có tập profile đầy đủ:

~~~bash
docker compose --profile tools --profile qa down
~~~

**Không dùng down -v chỉ để “tắt profile”.** Đây là lựa chọn có thể xóa volume Redis, không phải công tắc bật/tắt optional service.

Cũng cần phân biệt **restart: unless-stopped** với **profiles**. Restart policy quyết định Docker xử lý container đã được tạo khi tiến trình chính kết thúc; profile quyết định service có được chọn trong lệnh Compose hay không. Profile không bảo đảm một container đã tạo sẽ ngừng theo một tín hiệu liên tục.

### 15. Tương tác với healthcheck, network, volume và secrets

Profiles thay đổi **service selection**, không thay các quy tắc sau:

| Cơ chế | Profiles có thay thế không? | Ví dụ |
|---|---|---|
| **depends_on** | Không | Inspector tùy chọn vẫn chờ API healthy khi được chọn |
| **healthcheck** | Không | API cần Redis PING thành công trước khi healthy |
| **DNS/service name** | Không | Inspector gọi **api:8000** từ network nội bộ |
| **ports** | Không | API publish **127.0.0.1:8080** trên host độc lập với việc bật tools |
| **volumes** | Không | Redis dùng **redis_data**, không có backup tự động do profile |
| **secrets/configs** | Không | Một service chỉ nhận secret nếu được cấp resource trong Compose |
| **restart policy** | Không | Tùy chọn profile không làm container tự restart do unhealthy |
| **backup/restore** | Không | Không bật profile nào tự tạo bản sao lưu của database |

**Profiles không giới hạn ai có thể chạy dịch vụ.** Bất cứ ai có quyền điều khiển Docker Engine trong project thường có quyền thao tác container rất mạnh. Một service debug nếu được bật có thể truy cập các tài nguyên cùng network mà runtime cho phép. Trên hệ thống thật phải có authentication, least privilege, network segmentation, secrets và kiểm soát quyền Engine riêng.

Ví dụ, đừng gắn **profiles: [admin]** cho một dashboard không xác thực rồi coi dashboard đã được bảo vệ. Profile chỉ khiến service không được chọn bởi một số lệnh up; nó không tạo access control list, firewall hoặc cơ chế xác thực.

### 16. Thiết kế profiles cho local, integration test và production

Một cấu trúc thực tế có thể là:

~~~yaml
services:
  api:
    build: ./api

  db:
    image: postgres:16-alpine

  admin_ui:
    image: example/admin-ui:dev
    profiles: ["tools"]

  smoke:
    image: example/test-runner:dev
    profiles: ["qa"]

  loadgen:
    image: example/load-generator:dev
    profiles: ["performance"]
~~~

Các image **example/** là minh họa về cấu trúc, **không phải image thật để kéo và chạy**. Trước khi dùng cần thay bằng artifact của dự án.

Quy tắc vận hành gợi ý:

- **Base service** nên là những thành phần bắt buộc để ứng dụng cốt lõi hoạt động: database, cache, backend, reverse proxy cần thiết. Không gắn profile cho dependency bắt buộc rồi quên bật nó.
- **Local tools** nên có profile riêng; hạn chế publish cổng debug và không đưa credentials thật vào image.
- **QA smoke/integration** nên chạy bằng **--profile qa** hoặc target job đích danh trong CI, rồi kiểm tra exit code thực tế.
- **Load tests** cần profile riêng và giới hạn tài nguyên; không vô tình bật khi deploy.
- **Production deployment** cần chọn rõ lệnh, project name, file set và profile hoạt động; không coi việc bỏ --profile là một chính sách bảo mật.
- **Cleanup** cần giữ an toàn named volumes và backup. Tắt profile hoặc xóa container không đồng nghĩa có thể xóa dữ liệu.

Nếu chỉ muốn đổi biến môi trường hoặc port giữa dev/prod mà không thêm/bớt service, **tệp override** hoặc cấu hình environment có thể phù hợp hơn. Profiles đặc biệt hữu ích khi **một số service là tùy chọn theo workflow**.

### 17. Khi nào nên dùng profiles và khi nào không?

| Nhu cầu | Profiles có phù hợp? | Ghi chú |
|---|---|---|
| Chỉ chạy công cụ chẩn đoán khi cần | **Có** | Dùng **tools** |
| Chạy smoke test job trong CI | **Có** | Dùng **qa** hoặc target service |
| Không khởi động load generator mặc định | **Có** | Dùng **performance**, giới hạn truy cập/tài nguyên |
| Tắt Redis bắt buộc của API trong mặc định | **Không** nếu API vẫn bắt buộc Redis | Dễ tạo dependency graph không hợp lệ |
| Đổi hostname/port cấu hình giữa môi trường | Có thể không cần | Dùng override/env phù hợp |
| Giới hạn quyền truy cập dịch vụ quản trị | **Không đủ** | Cần auth, network/firewall và quyền Engine |
| Đảm bảo worker chỉ chạy khi database ready | Không đủ | Dùng **depends_on service_healthy** và retry |
| Tự shutdown service khi profile không còn bật | **Không** | Profiles không phải controller liên tục |
| Duy trì backup định kỳ | Không đủ | Cần cơ chế backup/restore/retention và automation phù hợp |

### 18. Lỗi thường gặp và quy trình xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| **docker compose up** không tạo inspector | Inspector có **profiles: [tools]**, chưa bật profile | **docker compose --profile tools up -d** |
| Dùng **--profile tools** nhưng smoke không chạy | Smoke chỉ thuộc **qa** | Bật qa hoặc nhắm smoke |
| Bật **qa** làm inspector chạy | Inspector có **profiles: [tools, qa]**; logic OR | Hành vi đúng |
| Nhắm **inspector** nhưng **trace_helper** không chạy | Targeting không tự chạy mọi peer cùng profile | Chỉ đích danh trace_helper hoặc bật tools |
| Job smoke **Exited (0)** | Job chạy xong thành công | Kiểm tra logs/exit code; không ép nó chạy mãi |
| **docker compose config --profiles** in tools/qa nhưng chưa có optional containers | Lệnh liệt kê tên profile, không phải trạng thái runtime | Dùng **docker compose ps -a** |
| Bỏ **--profile tools** nhưng inspector vẫn tồn tại | Đó là container đã được tạo ở lần chạy trước | Dừng/dọn có chủ đích, không chờ profile tự cleanup |
| Core API phụ thuộc debug service bị profile lọc | Thiết kế dependency sai | Không gắn profile cho dependency bắt buộc; đảo chiều nếu hợp lý |
| Error do profile dependency khác nhau | Dependencies không khả dụng trong tập model đang bật | Kiểm tra profiles và **depends_on**, thiết kế nhóm hợp lệ |
| Bật profiles nhưng API không healthy | Healthcheck/runtime Redis lỗi, không phải chỉ chọn service | **ps**, **logs**, **exec**, DNS và readiness |
| CLI không gõ --profile nhưng tools vẫn bật | Có **COMPOSE_PROFILES** trong shell hoặc .env | Kiểm tra nguồn cấu hình CLI |
| Có file compose.qa.yaml nhưng qa không bật | File override khác profile; cả hai không tự suy ra nhau | Chọn **-f** đúng file và **--profile qa** khi cần |
| **docker compose up inspector** lỗi vì service không tìm thấy | Tên service sai hoặc file Compose không phải project mong muốn | **config --services**, cwd, **-f**, **COMPOSE_FILE** |
| Dùng **docker compose down -v** để reset profile | Xóa dữ liệu volume không liên quan | Không dùng -v nếu không cố ý xóa dữ liệu |
| Inspector dùng được local nhưng lộ service nhạy cảm trên prod | Profiles không phải phân quyền, network quá rộng | Kiểm soát network, secrets, quyền Engine và policy vận hành |

Quy trình debug gợi ý:

1. Xem tệp **compose.yaml** và xác định service nào **không có profiles**, service nào có.
2. Kiểm tra giá trị **COMPOSE_PROFILES** và cờ **--profile** trong lệnh hiện tại.
3. Xác định lệnh có **chỉ tên service** hay không.
4. Chạy **docker compose config --quiet** và **docker compose config --profiles** để kiểm tra cấu hình và các tên profile.
5. Kiểm tra **depends_on**: dependency nào bắt buộc, có bị profile lọc không?
6. Chạy **docker compose ps -a** và **logs** để phân biệt chưa được tạo, đang chạy, unhealthy hay job đã exit.
7. Khi cần thay đổi tập container, dùng **up/stop/down** với profile/project tương ứng, không thao tác xóa volume một cách phỏng đoán.

### 19. Bài tập tự kiểm tra

**Bài 1 — Mặc định hay tùy chọn?** Một Compose model có **api**, **cache** không gắn profile, **admin** gắn tools và **smoke** gắn qa. Chạy **docker compose up -d** từ project sạch, không có COMPOSE_PROFILES. Service nào được khởi tạo? **Đáp án:** api và cache.

**Bài 2 — Logic OR.** **inspector** có **profiles: [tools, qa]**. Chỉ bật **qa** thì inspector có được chọn không? **Đáp án:** Có. Chỉ cần một profile khớp.

**Bài 3 — Targeting không kéo mọi peer.** Hai service inspector và trace_helper cùng có tools. Chạy **docker compose up -d inspector** từ project sạch và không bật tools. Có phải trace_helper cũng chạy? **Đáp án:** Không. Inspector được nhắm đích danh và các dependencies cần thiết của nó mới được xét.

**Bài 4 — Phân biệt selection với dependency.** API không có profiles nhưng **depends_on: debug_helper** trong khi debug_helper có **profiles: [tools]**. Hãy giải thích vì sao mô hình mặc định có thể không hợp lệ; đề xuất cấu hình thay thế với **debug_helper depends_on api**.

**Bài 5 — Chạy tất cả optional services của lab.** Viết lệnh bật **tools** và **qa** cùng lúc. **Đáp án:** **docker compose --profile tools --profile qa up -d**. Giải thích vì sao inspector chỉ có một container.

**Bài 6 — Smoke test.** Tại sao smoke có thể **Exited (0)** trong **ps -a** sau khi bật qa mà vẫn là một lần kiểm thử thành công? Nêu bước xác minh bằng **docker compose logs smoke** và exit status.

**Bài 7 — COMPOSE_PROFILES.** Một đồng đội không gõ **--profile**, nhưng inspector vẫn được tạo khi up. Hãy nêu ít nhất hai nguồn cần kiểm tra: biến shell **COMPOSE_PROFILES**, file **.env** và container tồn tại từ lần chạy trước.

**Bài 8 — Tắt tools sau khi đã bật.** Chạy tools trước rồi chạy up mặc định. Vì sao không được kết luận inspector đã dừng chỉ vì lần thứ hai không có --profile? Viết cách dừng/dọn có chủ đích.

**Bài 9 — Cấu hình nhiều môi trường.** Thiết kế profiles **tools**, **qa** và **performance** cho admin UI, smoke job và load generator. Nêu lý do API/database bắt buộc nên ở mặc định, đồng thời đề xuất cách giới hạn cổng và secrets của optional services.

**Bài 10 — Không nhầm profile với bảo mật.** Một dashboard quản trị không có authentication nhưng mang profile **admin**. Vì sao cấu hình này chưa đủ bảo vệ dữ liệu? Hãy nêu các lớp kiểm soát cần có ngoài profiles.

### 20. Checklist hoàn thành

- [ ] Tôi giải thích được service **không gắn profiles** nằm trong mô hình mặc định.
- [ ] Tôi giải thích được service **có profiles** thường không chạy khi up mặc định.
- [ ] Tôi biết bật một profile bằng **--profile tools**.
- [ ] Tôi biết bật nhiều profile bằng nhiều cờ **--profile** hoặc **COMPOSE_PROFILES**.
- [ ] Tôi hiểu **profiles: [tools, qa]** là điều kiện **HOẶC**, không phải **VÀ**.
- [ ] Tôi hiểu **nhắm đích danh service** là ngoại lệ cho profile activation.
- [ ] Tôi biết việc nhắm inspector không tự khởi động mọi service khác cùng profile.
- [ ] Tôi không nhầm **profiles** với **depends_on**, healthcheck hoặc network.
- [ ] Tôi biết vì sao core service không nên phụ thuộc một optional service đang bị lọc.
- [ ] Tôi kiểm tra được profiles bằng **docker compose config --profiles**.
- [ ] Tôi dùng **ps -a/logs** để xác minh container thực tế, không chỉ xem model.
- [ ] Tôi chạy được lab API/Redis mặc định, tools và qa tùy chọn.
- [ ] Tôi hiểu smoke one-shot **Exited (0)** có thể là kết quả thành công.
- [ ] Tôi biết profile không tự xóa những container đã được tạo trước đó.
- [ ] Tôi không coi profiles là xác thực, firewall hoặc một secret manager.
- [ ] Tôi không dùng **down -v** chỉ để tắt optional services hoặc dọn bài thử.

Khi hoàn tất tất cả thí nghiệm, dọn project lab với tập profile đầy đủ:

~~~bash
docker compose --profile tools --profile qa down
~~~

Lệnh **down** mặc định không xóa named volume **redis_data**. Nếu cần bảo toàn dữ liệu Redis để thử tiếp, không thêm **-v**; dữ liệu vẫn có thể bị mất do các sự cố khác, vì **volume persistence không phải backup**. Khi quay lại, dùng **docker compose up -d --build** để chạy hai service mặc định, hoặc thêm **--profile** phù hợp để bổ sung optional services.

**Kết quả mong đợi:** Bạn phân biệt chính xác **service luôn được bật trong mô hình mặc định vì không khai báo profiles** với **service tùy chọn chỉ được chọn khi profile phù hợp được kích hoạt hoặc khi được nhắm đích danh**. Bạn cũng biết kiểm chứng bằng lệnh Compose và trạng thái container, không nhầm việc bật profile với bắt buộc phụ thuộc, tự dừng container, phân quyền hay khôi phục khi service gặp sự cố.
