# Đánh giá hiệu năng vòng lặp sửa mã và khả năng tái hiện trên máy khác bằng Docker Compose

## Mục tiêu học tập

Một môi trường phát triển Docker Compose tốt không chỉ có thể chạy được lệnh `docker compose up -d`. Nó còn phải hỗ trợ nhà phát triển **sửa mã → quan sát kết quả → kiểm tra lỗi → sửa tiếp** với độ trễ phù hợp, đồng thời cho phép đồng nghiệp hoặc CI dựng lại cùng hệ thống mà không phải tự đoán quá nhiều bước thủ công.

Hai mục tiêu này liên quan nhưng không đồng nhất:

- **Hiệu năng vòng lặp sửa mã (development feedback loop):** kể từ lúc lưu thay đổi ở mã nguồn cho đến khi phiên bản mới thực sự phản hồi HTTP, mất bao lâu và có ổn định qua nhiều lần lặp không?
- **Khả năng tái hiện (reproducibility):** từ cùng commit, cấu hình, image/dependency và dữ liệu đầu vào đã được kiểm soát, máy khác có thể dựng stack, chạy test và nhận kết quả tương đương hay không?

Nếu chỉ tối ưu một bên, ta dễ gặp hai cực đoan: bind mount cho cảm giác sửa mã nhanh nhưng tùy máy lại chậm hoặc lỗi quyền file; hoặc build image cực kỳ ổn định nhưng mỗi lần sửa một dòng Python lại mất nhiều thời gian.

Bài thuộc chương **Quy trình phát triển** của module Docker Compose. Sau bài học, bạn có thể:

1. Tách vòng lặp sửa mã thành **sửa file, đồng bộ mã, reload/restart process, khởi tạo dependency và kiểm tra đầu ra**.
2. So sánh ba chiến lược: **rebuild image sau mỗi sửa đổi**, **bind mount + framework auto-reload**, và **Compose Watch + auto-reload**.
3. Định nghĩa và đo các chỉ số `edit-to-visible`, p50/p95, cold build, warm build, startup-to-ready, HTTP round-trip và tài nguyên CPU/RAM.
4. Dựng một lab nhiều container có API Flask, Redis, network, named volume, healthcheck, profile kiểm thử và port publish hạn chế ở loopback.
5. Chạy cùng một phép benchmark sửa một module Python rồi polling HTTP để phát hiện bản mã mới, không lấy “đã lưu file” hoặc “container running” làm kết quả.
6. Thiết kế thử nghiệm công bằng: tách cold/warm cache, cố định commit, biến môi trường, trạng thái dữ liệu, hardware, Docker context và thứ tự chạy.
7. Đánh giá khả năng tái hiện trên Linux/macOS/Windows/WSL2, hiểu ảnh hưởng của file sharing, CPU architecture, DNS, image tag/digest và dependency locking.
8. Xây dựng checklist bàn giao và CI smoke test để phát hiện “chạy được trên máy tôi” nhưng không chạy được ở máy khác.
9. Nhận diện rủi ro bảo mật khi dùng Flask debug server, bind mount, secrets và cổng host trong môi trường phát triển.

> Phạm vi: Docker Compose v2 trên Docker Engine. Compose Watch và một số cờ CLI chỉ có ở những bản Compose đủ mới; hãy kiểm tra `docker compose version` và `docker compose watch --help` khi thử. Lab dùng các image public và phiên bản minh họa; để đạt khả năng tái hiện mạnh ở dự án thực tế còn cần khóa **toàn bộ dependency và image digest**, không chỉ sao chép file Compose.

## 1. Vòng lặp sửa mã gồm những chặng nào?

Ta cần đo **kết quả mà người phát triển thực sự đợi**. Với một ứng dụng HTTP, điểm kết thúc hợp lý là: *endpoint trả nội dung mới và phép kiểm thử liên quan vẫn pass*.

~~~mermaid
flowchart LR
    A["Sửa và lưu<br/>src/message.py"]
    B["File vào container<br/>COPY / bind / Watch"]
    C["Tiến trình dùng mã mới<br/>rebuild+recreate / auto-reload"]
    D["API và dependency<br/>sẵn sàng"]
    E["HTTP phản hồi<br/>message mới"]
    F["Smoke test<br/>nghiệp vụ"]
    A --> B --> C --> D --> E --> F
~~~

Nếu đo thời gian của một vòng, có thể chia:

\[
T_{\text{edit-to-visible}}
  = T_{\text{sync/build}}
  + T_{\text{reload/recreate}}
  + T_{\text{ready}}
  + T_{\text{request/observe}}
\]

Đây là mô hình để phân tích, không phải lời khẳng định các chặng luôn tuần tự hoàn toàn: việc đồng bộ, reload và kết nối lại dependency có thể chồng lên nhau. Khi benchmark thực tế, đồng hồ nên bắt đầu **ngay trước hoặc ngay lúc ghi file thay đổi** và dừng **khi HTTP trả đúng mã nhận diện phiên bản mới**.

### Những mốc không đủ để tuyên bố vòng lặp đã hoàn thành

| Mốc quan sát | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Editor báo “saved” | File phía host đã được ghi theo hành vi editor. | File đã đến container chưa? |
| Compose Watch báo sync | Công cụ đồng bộ đã thực hiện thao tác được ghi nhận. | Python đã reload module chưa? |
| Image build thành công | Bước build được thực hiện thành công. | Container đang dùng image mới chưa? |
| `docker compose up -d` trả 0 | Compose đã thực hiện thao tác khởi động/đối chiếu cấu hình. | App đã ready hoặc trả mã mới chưa? |
| Container `running` | PID 1 còn hoạt động. | Code mới đã được nạp hoặc test pass chưa? |
| Container `healthy` | Healthcheck hiện tại đạt điều kiện. | Endpoint vừa sửa đã phản hồi kết quả mới chưa? |
| `GET /message` chứa token mới | Luồng HTTP thấy mã mới ở thời điểm thử. | Tất cả tính năng khác đều hoạt động đúng chưa? |
| Smoke/integration test pass | Những hành vi được test đã đúng. | Những đường chưa test, tải lớn hoặc môi trường khác có đúng không? |

Do đó bài sử dụng **một marker thay đổi nằm trong mã nguồn** và xác minh từ phía client HTTP, thay vì chỉ đếm số lần build.

## 2. Ba chiến lược cần so sánh

### 2.1. Build image rồi tạo lại container mỗi khi sửa mã

Quy trình:

~~~text
Sửa src/message.py
    ↓
docker compose up -d --build api
    ↓
Docker build, COPY mã mới vào image
    ↓
Compose cập nhật/tạo lại container khi cần
    ↓
Đợi API ready và request trả nội dung mới
~~~

Ưu điểm: mã chạy trong image gần với cách đóng gói để phát hành; không phụ thuộc host bind mount để nhìn thấy code. Nhược điểm: mỗi lần sửa code có thể kéo theo build, recreate process, gián đoạn request và chi phí đồng bộ filesystem/image layer.

Docker build cache giúp `RUN pip install` không phải chạy lại khi chỉ sửa mã nếu Dockerfile tách bước copy dependency và bước copy source đúng cách. Nhưng **cache hit không có nghĩa tốc độ rebuild bằng auto-reload**; phần tạo lại container và readiness vẫn có chi phí.

### 2.2. Bind mount + framework tự reload

Ví dụ override:

~~~yaml
services:
  api:
    volumes:
      - ./src:/app:ro
    command: ["flask", "--app", "app", "run", "--debug", "--host=0.0.0.0", "--port=8000"]
~~~

Khi lưu file trên host, file được thấy qua bind mount trong container; Flask debug reloader phát hiện thay đổi module rồi restart tiến trình phục vụ.

Ưu điểm: không rebuild image cho mỗi thay đổi file Python; đơn giản và dễ hình dung. Hạn chế:

- Hiệu năng filesystem/bind mount rất khác giữa Linux native và đường dẫn shared folder của Docker Desktop hoặc Windows/WSL2.
- File watcher có thể không nhận event như dự kiến; quyền file/UID/GID hoặc symbolic link có thể gây rắc rối.
- Thay `requirements.txt` hoặc Dockerfile vẫn cần rebuild image để cập nhật môi trường Python.
- Debug server và reloader **chỉ phù hợp cho phát triển**, không phải cách chạy production.

### 2.3. Compose Watch + auto-reload

Compose Watch dùng cấu hình `develop.watch` để theo dõi nguồn trên host và thực hiện hành động như `sync`, `rebuild` hoặc hành động mới hơn theo phiên bản.

~~~yaml
services:
  api:
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app
~~~

Với `sync`, mã được đồng bộ vào filesystem container qua cơ chế Watch, không cần bind mount tương ứng. Flask reloader trong container tiếp tục chịu trách nhiệm nạp lại module.

Ưu điểm: trên một số môi trường, đặc biệt filesystem host/container có cơ chế chia sẻ chậm, sync có thể giảm chi phí. Hạn chế: thêm một tiến trình Watch đang chạy; phụ thuộc phiên bản Compose, quy tắc ignore, sự kiện filesystem và các file thật được copy vào container.

**Không thể khẳng định Watch luôn nhanh hơn bind mount.** Phải benchmark trên đúng OS/filesystem/loại thay đổi của đội ngũ. Cũng không nên cấu hình Watch `sync` và bind mount **cùng thư mục đích** trong một phép thử rồi quy tốc độ quan sát được cho một cơ chế riêng.

### Ma trận lựa chọn ban đầu

| Cách làm | Thay đổi mã ứng dụng | Thay dependency | Điểm mạnh | Rủi ro đo lường |
|---|---|---|---|---|
| Rebuild image | Build + cập nhật container | Build lại để cài package | Gần với artifact phát hành; dễ kiểm soát nội dung image | Cache/layer, pull và recreation chi phối thời gian. |
| Bind mount + reload | File host hiện trong container; reloader nạp lại | Build lại image | Vòng lặp ngắn, ít thao tác | Độ trễ file sharing/watcher, quyền filesystem. |
| Compose Watch sync + reload | Watch đồng bộ file; reloader nạp lại | Build/rebuild theo cơ chế phù hợp | Có thể phù hợp Docker Desktop/remote workflows | Phải giữ Watch chạy, cấu hình ignore và phiên bản. |

## 3. Thiết kế phép đo trước khi cài môi trường

Đừng đo chung “Docker Compose nhanh/chậm”. Chọn đúng đại lượng:

| Chỉ số | Định nghĩa thao tác | Đơn vị | Vì sao cần |
|---|---|---|---|
| `edit-to-visible` | Từ lúc ghi thay đổi vào file Python đến khi GET `/message` trả marker mới. | Giây | Sát trải nghiệm sửa mã–thấy kết quả. |
| `edit-to-test-green` | Từ lúc ghi thay đổi đến khi smoke test xác nhận chức năng liên quan. | Giây | Gắn hiệu năng với độ tin cậy. |
| Cold build | Build trên môi trường/cache được định nghĩa là cold. | Giây | Biết chi phí onboarding/CI mới. |
| Warm build | Build khi cache dependencies/base image đã có, nhưng source thực sự đổi. | Giây | Phản ánh vòng rebuild hàng ngày. |
| Startup-to-ready | Từ lệnh start/recreate đến HTTP health endpoint pass. | Giây | Đánh giá chi phí khởi động và dependencies. |
| HTTP round-trip | GET một endpoint đơn giản khi app ổn định. | Mili giây | Tách chi phí request khỏi edit/reload. |
| p50/p95 | Trung vị và phân vị cao của nhiều lượt đo cùng phương pháp. | Giây | Nhìn cả trải nghiệm thường gặp và lượt chậm bất thường. |
| CPU/RAM/disk | Tài nguyên tiêu thụ trong idle, watch và build. | %, MiB, GB | Tránh tối ưu độ trễ bằng chi phí nền quá lớn. |
| Reproducibility pass rate | Số máy dựng được stack + smoke test pass / tổng số máy hợp lệ. | Tỉ lệ | Cho biết workflow có chuyển giao được không. |

**Kịch bản thử nên giống nhau:** cùng một chỉnh sửa module Python, cùng endpoint, cùng số lượt, cùng mức cache, cùng project và cấu hình nguồn. Với `p95`, nên có đủ mẫu (ví dụ ít nhất 20–30 lượt) và ghi rõ số mẫu; 3 lần thử không cho kết luận đáng tin về tail latency.

Khi so sánh giữa các máy, **khác biệt phần cứng và cơ chế filesystem có thể là đặc điểm của môi trường**, không phải “lỗi benchmark”. Ghi nhận chúng thay vì âm thầm xóa số đo bất lợi.

## 4. Lab nhiều container: Flask API, Redis và smoke test

Lab này cố ý nhỏ để bạn có thể đo trên nhiều máy. Các service:

- `redis`: key-value store lưu state của counter, có named volume và healthcheck. Redis không publish cổng ra host.
- `api`: Flask HTTP API với `/healthz`, `/message` và `/counter`, dùng Redis qua tên service trên network.
- `smoke`: job thuộc profile `tests` kiểm tra HTTP và counter trên network nội bộ; không chạy mặc định.
- `backend`: network cho các service.
- `redis_data`: named volume, giúp quan sát dữ liệu bền vững và đồng thời nhắc rằng state có thể gây sai lệch phép thử giữa máy.

Mã Python tách `message.py` chứa giá trị `MESSAGE`. Bộ đo sẽ **sửa chính module này**, chờ endpoint phản hồi marker mới rồi lặp lại.

### 4.1. Cấu trúc project

~~~text
compose-dev-cycle/
├── compose.yaml
├── compose.dev.yaml
├── compose.watch.yaml
├── Dockerfile
├── requirements.txt
├── .dockerignore
├── .env
├── src/
│   ├── app.py
│   └── message.py
└── bench_reload.py
~~~

`compose.yaml` là mô hình nền tương tự image-based. `compose.dev.yaml` chỉ thêm bind mount và Flask auto-reload. `compose.watch.yaml` chỉ thêm Compose Watch và Flask auto-reload. Hai file override này **là hai phương án thử riêng**, không gộp cả hai vào một invocation.

### 4.2. `requirements.txt`

~~~text
Flask==3.1.0
redis==5.2.1
~~~

Đây là ví dụ **pin trực tiếp hai thư viện**, đủ để người học hiểu cấu trúc lab. Nó **chưa phải lockfile tái hiện mạnh** vì phụ thuộc bắc cầu có thể được resolver chọn phiên bản khác theo thời điểm và nền tảng.

Ở dự án cần khả năng tái hiện cao, tạo lockfile đã xác minh/kiểm soát có đầy đủ phiên bản transitive và, khi phù hợp, hashes; triển khai bằng cơ chế cài đặt từ lockfile được đội ngũ chấp thuận. Không coi hai dòng pin trực tiếp này là cam kết kết quả bit-for-bit trên mọi OS/architecture.

### 4.3. `Dockerfile`

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY src/ /app/

EXPOSE 8000

CMD ["flask", "--app", "app", "run", "--host=0.0.0.0", "--port=8000"]
~~~

Thứ tự rất quan trọng:

1. Copy `requirements.txt` trước rồi cài dependency.
2. Copy `src/` sau bước cài dependency.

Khi chỉ sửa `src/message.py`, bước `RUN pip install` có thể sử dụng build cache, thay vì cài lại Flask/Redis. Khi đổi dependency, bước cài sẽ được thực thi lại theo cơ chế cache.

`PYTHONDONTWRITEBYTECODE=1` giảm nhu cầu ghi `__pycache__` trong thư mục mã nguồn được bind mount read-only. Image nền `python:3.12-slim` chỉ được pin theo tag **minor**, chưa pin bằng digest. Để tăng độ tái hiện, dùng digest có chủ đích và ghi nhận architecture/platform tương ứng.

### 4.4. `.dockerignore`

~~~dockerignore
.git/
.env
.env.*
__pycache__/
**/__pycache__/
*.pyc
bench_reload.py
compose*.yaml
~~~

Mục tiêu là tránh gửi file không liên quan và file env nhạy cảm vào build context. `.dockerignore` không tự xóa các secret có thể đã đi vào lịch sử Git hoặc image layer trước đó; không đưa token/mật khẩu thật vào source, Dockerfile `ARG` hay log build.

### 4.5. `src/message.py` — mã mà benchmark sẽ thay đổi

~~~python
MESSAGE = "v1"
~~~

Mỗi lượt benchmark sẽ thay dòng này bằng một chuỗi nhận diện mới rồi đợi API thực sự trả chuỗi đó.

### 4.6. `src/app.py` — Flask API

~~~python
import os

from flask import Flask, jsonify
from redis import Redis
from redis.exceptions import RedisError

from message import MESSAGE

app = Flask(__name__)

redis_client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


@app.get("/healthz")
def healthz():
    try:
        redis_client.ping()
    except RedisError:
        return jsonify(status="not-ready", dependency="redis"), 503
    return jsonify(status="ready")


@app.get("/message")
def message():
    return jsonify(message=MESSAGE)


@app.get("/counter")
def get_counter():
    try:
        return jsonify(counter=int(redis_client.get("counter") or 0))
    except RedisError:
        return jsonify(error="redis-unavailable"), 503


@app.post("/counter")
def increment_counter():
    try:
        return jsonify(counter=int(redis_client.incr("counter")))
    except RedisError:
        return jsonify(error="redis-unavailable"), 503
~~~

Lưu ý:

- `/message` cố ý đọc một hằng từ **module đã import**. Khi bạn sửa `message.py` trên host, app chỉ trả giá trị mới sau khi code thực sự được nạp lại. Điều này tốt hơn việc endpoint đọc file raw mỗi request, vì cách đó không kiểm tra độ trễ của reloader.
- `/healthz` ping Redis; container API không chỉ được coi là healthy do process Flask còn chạy.
- `/counter` có tác dụng nghiệp vụ nhỏ: ghi state Redis. Nó giúp phân biệt mã có phản hồi với dependency hoạt động.
- Không có authentication trong lab. API chỉ được publish ở loopback host; **không dùng Flask debug server để phục vụ internet hoặc production**.
- Trong ứng dụng thật, healthcheck không nên bị biến thành phép thử nghiệp vụ đắt tiền hoặc có side effect; `PING` là thao tác nhẹ của lab.

### 4.7. `compose.yaml` — cấu hình nền

~~~yaml
name: compose-dev-cycle

services:
  redis:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: compose-dev-cycle-api:local
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      APP_MODE: "${APP_MODE:-development}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    networks:
      - backend
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        from urllib.request import Request, urlopen
        with urlopen("http://api:8000/healthz", timeout=5) as response:
            assert response.status == 200
        with urlopen("http://api:8000/message", timeout=5) as response:
            assert "message" in json.load(response)
        req = Request("http://api:8000/counter", data=b"", method="POST")
        with urlopen(req, timeout=5) as response:
            assert int(json.load(response)["counter"]) >= 1
        print("smoke passed")

networks:
  backend:

volumes:
  redis_data:
~~~

Cấu hình cố ý chỉ publish API trên `127.0.0.1`, còn Redis không có `ports`. `smoke` gọi API bằng `http://api:8000` thông qua Docker DNS nội bộ. `redis_data` lưu state, còn `depends_on.service_healthy` giúp API đợi Redis sẵn sàng ở startup.

Các image Redis/Python ở đây được pin bằng **tag**, không phải digest bất biến. Điều đó phù hợp để minh họa quy trình; để đánh giá độ tái hiện nghiêm ngặt, phải ghi nhận digest thực tế và khóa version dependency/builder tương ứng.

### 4.8. `.env`

~~~dotenv
WEB_PORT=8080
APP_MODE=development
~~~

`WEB_PORT` chỉ được dùng cho nội suy host port. `APP_MODE` được khai báo trong `services.api.environment` nên có trong environment của container API.

Một biến đã được export ở shell có thể ghi đè giá trị tương ứng trong `.env` khi Compose nội suy. Trước khi so sánh hai máy, hãy kiểm tra giá trị **cấu hình hiệu lực** bằng `docker compose config` và nguồn environment đang sử dụng. Không đưa credential thật vào `.env` rồi commit để “đồng bộ môi trường”.

## 5. Chạy baseline: workflow build image

Từ thư mục `compose-dev-cycle`, trước tiên kiểm tra:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --build
docker compose ps -a
docker compose port api 8000
~~~

Khi Redis đã healthy và Flask API đang chạy, kiểm tra:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/message
curl -i http://127.0.0.1:8080/counter
curl -i -X POST http://127.0.0.1:8080/counter
~~~

Kỳ vọng:

- `/healthz` trả HTTP 200 với `status=ready`.
- `/message` trả JSON có `"message": "v1"` (khoảng trắng tùy JSON serializer).
- `GET /counter` trả giá trị hiện tại.
- `POST /counter` tăng counter trong Redis và trả giá trị mới.

Job smoke trên network:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Kỳ vọng:

~~~text
smoke passed
~~~

Nếu API chưa healthy, xem:

~~~bash
docker compose logs --tail=100 redis api
docker compose ps -a
~~~

**Baseline không có auto-reload** vì Dockerfile dùng `flask run` thường và mã đã được `COPY` vào image. Nếu sửa `src/message.py` trên host, container đang chạy **không tự thấy mã mới**. Để áp dụng:

~~~bash
docker compose up -d --build --no-deps api
docker compose port api 8000
curl -fsS http://127.0.0.1:8080/message
~~~

`--no-deps` tránh yêu cầu Compose tự start dependency trong lần rebuild được nhắm đích; Redis phải **đang chạy và sẵn sàng từ trước**. Tùy chọn này phù hợp benchmark riêng API, không phải mẹo dùng khi dependency thiếu.

Nếu image mới được build nhưng container chưa được tạo lại/không chạy đúng image, `/message` vẫn có thể trả mã cũ; đo phản hồi HTTP mới là kết luận.

## 6. Workflow bind mount: sửa code không rebuild

Tạo file `compose.dev.yaml`:

~~~yaml
services:
  api:
    command:
      - flask
      - --app
      - app
      - run
      - --debug
      - --host=0.0.0.0
      - --port=8000
    volumes:
      - type: bind
        source: ./src
        target: /app
        read_only: true
~~~

Chạy với **hai file theo đúng thứ tự**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config -q
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
docker compose -f compose.yaml -f compose.dev.yaml ps -a
~~~

Compose đọc file nền rồi gộp override. `/app` trong API trỏ tới `./src` trên host. Flask `--debug` bật reloader phục vụ phát triển; khi `src/message.py` được sửa, reloader phát hiện thay đổi và nạp lại ứng dụng.

Thử sửa:

~~~python
MESSAGE = "changed-with-bind-mount"
~~~

Sau khi lưu, polling:

~~~bash
curl -fsS http://127.0.0.1:8080/message
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=50 api
~~~

Kỳ vọng sau khi reload hoàn thành, response chứa `changed-with-bind-mount`. **Không lấy việc một file xuất hiện trong container làm bằng chứng reloader đã áp dụng mã mới**; cần HTTP trả đúng chuỗi mới.

Kiểm tra bind mount trong container:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec -T api \
  python -c "from pathlib import Path; print(Path('/app/message.py').read_text())"
~~~

Lệnh này chỉ đọc **mã demo**, không phải secret. Với ứng dụng thật, không in file nhạy cảm.

### Vì sao bind mount có thể rất nhanh trên Linux nhưng chậm trên Docker Desktop?

Trên Linux native, bind mount thường sử dụng filesystem tương đối trực tiếp. Với Docker Desktop, container Linux chạy trong VM và truy cập file host qua cơ chế chia sẻ giữa host và VM. Độ trễ filesystem metadata, số file, inotify/file watching, antivirus và vị trí source đều ảnh hưởng.

Trên Windows/WSL2, việc đặt source trong filesystem Linux của WSL2 thường có đặc điểm khác so với đặt project trong ổ Windows được mount dưới `/mnt/c`. Không nên công bố một con số tốc độ chung cho mọi máy; hãy đo ở đường dẫn thực tế mà đội ngũ sử dụng.

**Bảo mật:** Flask debug server có thể cung cấp debugger tương tác rất nhạy cảm nếu bị truy cập trái phép. Chỉ dùng trên máy phát triển được kiểm soát và giữ port host ở loopback như lab. Không đưa `--debug` vào cấu hình phát hành.

## 7. Workflow Compose Watch: đồng bộ code rồi auto-reload

Tạo `compose.watch.yaml`:

~~~yaml
services:
  api:
    command:
      - flask
      - --app
      - app
      - run
      - --debug
      - --host=0.0.0.0
      - --port=8000
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app
          ignore:
            - __pycache__/
            - "*.pyc"
~~~

Ở chế độ này, source `src/` được copy vào image từ Dockerfile lúc build ban đầu, sau đó Compose Watch phát hiện thay đổi để đồng bộ file vào `/app`. Flask reloader phát hiện mã trong container thay đổi và restart tiến trình ứng dụng.

**Điểm khác bind mount:** `compose.watch.yaml` **không thêm `volumes: ./src:/app`**. Nếu hai cơ chế cùng áp dụng cho đúng đường dẫn, phép thử không còn cô lập và có thể tạo xung đột hành vi.

Chạy Watch ở một terminal **giữ mở**:

~~~bash
docker compose -f compose.yaml -f compose.watch.yaml config -q
docker compose -f compose.yaml -f compose.watch.yaml up --build --watch
~~~

Trên bản Compose hỗ trợ, `up --watch` kết hợp dựng stack và theo dõi thay đổi. Ở những phiên bản khác, có thể chạy `up -d --build` trước, sau đó `docker compose -f compose.yaml -f compose.watch.yaml watch` ở terminal riêng. Kiểm tra `docker compose watch --help` để biết cách được bản hiện tại hỗ trợ.

Trong terminal khác, sửa `src/message.py`:

~~~python
MESSAGE = "changed-with-compose-watch"
~~~

Rồi kiểm tra:

~~~bash
curl -fsS http://127.0.0.1:8080/message
~~~

Kỳ vọng API trả mã mới sau khi Watch sync và Flask reload. Nếu Watch chỉ báo sync mà HTTP vẫn trả mã cũ, cần phân biệt **file đã được đồng bộ** hay chưa với **process có đang chạy reloader** hay không.

### Khi thay dependency

Trong lab, `requirements.txt` được cài trong Dockerfile. Thay một version trong `requirements.txt` không thể được giải quyết chỉ bằng việc `sync` thư mục `src`. Cần build image để cài phiên bản mới.

Một cấu hình Watch nâng cao có thể dùng hành động `rebuild` cho Dockerfile/requirements nếu phiên bản Compose hỗ trợ:

~~~yaml
develop:
  watch:
    - action: sync
      path: ./src
      target: /app
    - action: rebuild
      path: ./requirements.txt
~~~

Đây là **mẫu mở rộng**, không phải phần bắt buộc của lab chính. Cần thử hành vi thực tế của Compose Watch, thứ tự event và phản ứng khi image/container được thay thế; không tự giả định một file dependency mới đã có hiệu lực chỉ vì watcher đang chạy.

## 8. Benchmark có thể lặp lại: sửa `message.py` rồi đợi HTTP trả marker mới

Để tránh đo theo cảm giác, tạo file `bench_reload.py` ở thư mục project. Đây là script **chạy trên host**, không phải service trong Compose. Nó chỉ dùng standard library của Python 3.

Script thực hiện:

1. Kiểm tra API `/healthz` đã sẵn sàng.
2. Đọc và lưu nội dung `src/message.py` hiện tại.
3. Mỗi lượt tạo marker duy nhất và **ghi đè mã Python** trong file này.
4. Nếu chọn `rebuild`, gọi `docker compose up -d --build --no-deps api` để build/recreate.
5. Nếu chọn `bind` hoặc `watch`, để cơ chế đang chạy xử lý thay đổi.
6. Poll `GET /message` cho đến khi thấy marker chính xác, ghi thời gian bằng `time.perf_counter()`.
7. Bỏ các lượt warm-up, in p50, p95, min/max; khôi phục file source gốc trong `finally`.

### 8.1. File `bench_reload.py`

~~~python
#!/usr/bin/env python3

import argparse
import json
import math
import statistics
import subprocess
import time
import uuid

from pathlib import Path
from urllib.request import urlopen

SOURCE = Path("src/message.py")


def get_json(url: str):
    """Trả JSON hoặc None khi service chưa sẵn sàng trong lúc reload."""
    try:
        with urlopen(url, timeout=1.5) as response:
            return json.load(response)
    except (OSError, ValueError, KeyError):
        return None


def wait_for_health(base: str, seconds: float = 30) -> None:
    deadline = time.perf_counter() + seconds
    while time.perf_counter() < deadline:
        data = get_json(base + "/healthz")
        if data is not None and data.get("status") == "ready":
            return
        time.sleep(0.15)
    raise TimeoutError("API did not become ready")


def wait_for_message(base: str, marker: str, deadline: float) -> None:
    while time.perf_counter() < deadline:
        data = get_json(base + "/message")
        if data is not None and data.get("message") == marker:
            return
        time.sleep(0.15)
    raise TimeoutError("New source code did not become visible over HTTP")


def percentile(values, fraction: float):
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["rebuild", "bind", "watch"], required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--warmups", type=int, default=2)
    args = parser.parse_args()

    if args.iterations < 1 or args.warmups < 0:
        parser.error("iterations must be >= 1 and warmups >= 0")

    base = args.url.rstrip("/")
    original = SOURCE.read_text(encoding="utf-8")
    samples = []

    try:
        wait_for_health(base)
        total = args.warmups + args.iterations

        for i in range(total):
            marker = "edit-" + uuid.uuid4().hex[:12]
            start = time.perf_counter()

            # Đây là thay đổi SOURCE CODE, không chỉ thay file dữ liệu đọc mỗi request.
            SOURCE.write_text(f'MESSAGE = "{marker}"\n', encoding="utf-8")

            if args.mode == "rebuild":
                subprocess.run(
                    [
                        "docker", "compose", "up", "-d",
                        "--build", "--no-deps", "api",
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                )

            wait_for_message(base, marker, start + 120)
            elapsed = time.perf_counter() - start

            if i >= args.warmups:
                samples.append(elapsed)
                print(f"sample {len(samples):02d}: {elapsed:.3f}s", flush=True)
            else:
                print(f"warmup {i + 1}: {elapsed:.3f}s", flush=True)

        print(f"mode={args.mode}; n={len(samples)}")
        print(f"min={min(samples):.3f}s")
        print(f"p50={statistics.median(samples):.3f}s")
        print(f"p95={percentile(samples, 0.95):.3f}s")
        print(f"max={max(samples):.3f}s")

    finally:
        # Chỉ khôi phục file mã nguồn trên host; image rebuild đã tạo không tự đổi lại.
        SOURCE.write_text(original, encoding="utf-8")


if __name__ == "__main__":
    main()
~~~

**Giới hạn rõ ràng của benchmark:**

- Đây là phép đo trên **một endpoint**, một container API và một kích thước thay đổi mã nhỏ. Nó không đại diện toàn bộ source tree nhiều nghìn file.
- Polling mỗi 150 ms tạo một sai số lượng tử hóa nhất định, nhưng đủ để so sánh vòng lặp cấp giây. Với phép đo độ trễ mili giây, cần cơ chế có độ phân giải và phương pháp khác.
- Script bao gồm thao tác ghi source + rebuild/reload + HTTP; không tách riêng chi phí từng chặng. Muốn phân tích nguyên nhân, thu thêm build timings và logs.
- Với mode `rebuild`, command `docker compose up -d --build --no-deps api` giả định Redis đã chạy; không dùng nếu dependency chưa tồn tại.
- Với mode `watch`, terminal Compose Watch phải tiếp tục chạy để sync. Đóng watcher thì file đổi trên host có thể không vào container.
- Script **phục hồi `src/message.py` trên host** sau test, nhưng ở mode rebuild, **image/container đang chạy có thể vẫn chứa marker cuối cùng** cho đến khi được build lại. Ở mode bind/watch, việc restore có thể kích hoạt một lượt reload/sync nữa.
- Không chạy nhiều benchmark đồng thời sửa cùng một file. Mỗi phép thử cần project và source riêng hoặc phải chạy tuần tự.
- Không so sánh kết quả khi thay đổi thêm IDE, antivirus, disk location, VPN, build cache hoặc giới hạn CPU mà không ghi chúng vào báo cáo.

### 8.2. Đo workflow rebuild

Đảm bảo ở chế độ nền, không dùng override dev/watch:

~~~bash
docker compose up -d --build
python3 bench_reload.py --mode rebuild --iterations 20 --warmups 2
~~~

Với mỗi thay đổi mã, script đo cả thời gian rebuild image, thay container khi cần và chờ HTTP phản hồi marker mới.

Sau khi script kết thúc, nếu muốn container khớp lại file nguồn `MESSAGE = "v1"` hoặc giá trị cũ đã được khôi phục:

~~~bash
docker compose up -d --build --no-deps api
curl -fsS http://127.0.0.1:8080/message
~~~

Đừng lấy kết quả từ một container image cũ còn chạy rồi nghĩ đó là phiên bản source hiện tại.

### 8.3. Đo workflow bind mount

Đổi sang override dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
python3 bench_reload.py --mode bind --iterations 20 --warmups 2
~~~

Trong mode này, script **không** gọi build sau mỗi lần ghi file. Nếu HTTP chưa phản hồi marker mới trong giới hạn 120 giây, benchmark fail: đó là dữ liệu cần điều tra, không được tự xếp mẫu lỗi vào nhóm “rất nhanh” hoặc loại bỏ âm thầm.

### 8.4. Đo workflow Compose Watch

Mở Terminal A:

~~~bash
docker compose -f compose.yaml -f compose.watch.yaml up --build --watch
~~~

Giữ Terminal A hoạt động để watcher tiếp tục sync. Ở Terminal B:

~~~bash
python3 bench_reload.py --mode watch --iterations 20 --warmups 2
~~~

Nếu Compose version chưa hỗ trợ `up --watch`, xem hướng dẫn `watch --help` và chạy Watch bằng invocation tương ứng; **không gộp override bind mount** vào benchmark mode này.

### 8.5. Lưu kết quả

Kết quả minh họa **về hình thức**, không phải số đo đã thực hiện:

~~~text
mode=bind; n=20
min=<giá trị đo>
p50=<giá trị đo>
p95=<giá trị đo>
max=<giá trị đo>
~~~

Không điền những con số giả để báo cáo “Compose Watch nhanh hơn X lần”. Hãy lưu output thực tế cùng metadata máy và commit; nếu muốn CSV/JSON để phân tích, mở rộng script nhưng giữ cùng định nghĩa mốc đầu-cuối và cách xử lý lỗi.

## 9. Đo build, startup và tài nguyên riêng với edit-to-visible

Nếu bind mount cho kết quả chậm, độ trễ có thể ở filesystem event, Flask reloader hoặc Python startup. Nếu rebuild chậm, có thể là Docker build cache miss, gửi build context quá lớn, pull image hoặc thay container. Một phép đo tổng không xác định được nguyên nhân.

### 9.1. Cold build và warm build phải tách biệt

**Warm build**: image nền và layer cài dependency đã có; chỉ source thay đổi. Có thể dùng:

~~~bash
docker compose build api
docker compose up -d api
~~~

Lưu timestamp/timing bằng công cụ shell phù hợp (chẳng hạn `time` trên Bash). Sau khi đo, luôn kiểm tra `/message` để chứng minh artifact mới chạy.

**Cold build** cần định nghĩa rõ “cold”: không có cache layer của project, không có image nền trên máy, không có package download cache hay một tổ hợp cụ thể. **Không tùy tiện chạy `docker builder prune -a` hoặc `docker system prune -a` trên máy dùng chung** để giả lập cold cache: có thể xóa tài nguyên không thuộc project và ảnh hưởng người khác. Hãy dùng builder/VM/runner cô lập hoặc một môi trường mới đã được cấp phát riêng.

Nếu so sánh các máy, phải nói rõ:

- Image nền đã được pull hay chưa?
- Cache build/dependency có sẵn hay không?
- Có dùng `--pull` hoặc `--no-cache` không?
- Build context chứa bao nhiêu file và dung lượng?
- Network registry có cùng chính sách mirror/proxy không?

Không dùng thời gian build có tải image qua internet ở máy A để so trực tiếp với build warm cache hoàn toàn ở máy B.

### 9.2. Startup-to-ready

Một phép đo startup nên kết thúc ở readiness/healthcheck hoặc HTTP request thật, không phải thời điểm `up -d` trả về.

Có thể quan sát:

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=100 redis api
curl -fsS http://127.0.0.1:8080/healthz
~~~

Các bản Compose v2 hỗ trợ `docker compose up -d --wait` có thể đợi service đạt trạng thái running/healthy phù hợp, nhưng **không thay thế** smoke test nghiệp vụ. Khi đo startup, hãy ghi lệnh và điều kiện kết thúc cụ thể; không trộn thời gian Redis khởi tạo volume mới với thời gian Flask restart đơn thuần.

### 9.3. Tài nguyên khi idle và khi thay mã

Đo từ cùng thời điểm và cùng tải:

~~~bash
docker stats --no-stream
docker compose ps -a
docker compose logs --tail=50 api
~~~

Watch/reloader có thể dùng CPU hoặc memory khi idle, đặc biệt trên source tree lớn. Ghi mức CPU/RAM của Docker daemon/VM và process watcher ở host nếu hệ điều hành hỗ trợ. `docker stats` cho bạn thống kê container, **không bao gồm đầy đủ chi phí của tiến trình Compose Watch trên host**.

Nếu một cơ chế giảm `edit-to-visible` 0,5 giây nhưng khiến filesystem watcher ăn CPU liên tục, cần đánh giá tác động đến pin laptop, nhiệt độ, tải máy và những service khác.

## 10. Làm thử nghiệm công bằng và có thể lặp lại

### 10.1. Chọn một “đơn vị thay đổi” cố định

Ví dụ của bài là đổi duy nhất:

~~~python
MESSAGE = "v1"
~~~

thành một marker mới trong file đã được import. Đừng so sánh:

- Mode bind: sửa một dòng trong module nhỏ.
- Mode rebuild: nâng phiên bản dependency và chạy migrate DB.
- Mode Watch: thay hàng trăm file, xóa thư mục cache.

Ba thao tác có chi phí khác nhau. Khi muốn đo trường hợp thay dependency, hãy tổ chức một phép thử **riêng**, ví dụ đổi phiên bản một package trong `requirements.txt` rồi đo thời gian image build và kiểm tra package trong container.

### 10.2. Tách warm-up khỏi mẫu đo

Lượt đầu có thể chịu chi phí pull image, Python import, filesystem cache, Redis startup hoặc Watch khởi tạo. Script loại một số lượt `warmups` khỏi thống kê, nhưng phải ghi chúng lại để hiểu onboarding/cold-start.

Nếu mục tiêu là trải nghiệm **lần đầu vào dự án**, đừng chỉ lấy p50 của warm loop. Báo cáo cả “từ clone tới smoke pass” và “từ save tới HTTP thấy mã mới”.

### 10.3. Chạy nhiều lượt và đổi thứ tự

Một trình tự chỉ chạy `rebuild → bind → watch` có thể tạo thiên lệch: cache ấm dần, CPU nóng, antivirus đã scan, Docker VM đã khởi động hoặc registry đã được cache.

Đề xuất:

1. Chạy từng chế độ theo vòng độc lập và ghi thời điểm.
2. Đảo thứ tự các chế độ giữa các vòng, ví dụ A/B/C rồi C/A/B.
3. Đảm bảo không có watcher/bind mount của mode cũ đang ảnh hưởng mode mới.
4. Xác định trạng thái cache được so sánh; nếu cần, dùng runner sạch thay vì dọn bừa.
5. So p50, p95 và tỉ lệ timeout/fail, không chỉ số nhanh nhất.
6. Giữ kết quả của các lần lỗi để điều tra; không loại chúng chỉ vì “không đẹp”.

### 10.4. Dữ liệu trạng thái phải được định nghĩa rõ

Lab có Redis AOF và named volume `redis_data`. Nếu máy A có counter=1000, máy B counter=0, cùng commit vẫn cho output `GET /counter` khác nhau; đó là **state khác**, chưa chắc là image không tái hiện.

Có hai kiểu test:

- **Test state sạch:** tạo project/volume test hoàn toàn mới theo quy trình đã cho phép, xác nhận counter bắt đầu từ giá trị biết trước.
- **Test dữ liệu được giữ:** chạy `POST /counter`, recreate API/Redis theo điều kiện đã định rồi xác nhận giá trị còn, không reset volume.

Nếu muốn dọn **toàn bộ dữ liệu của lab**, `docker compose down -v` có thể xóa named volume `redis_data` và mất counter. **Chỉ dùng khi chắc đây là project lab dùng dữ liệu bỏ được; không sao chép lệnh vào môi trường có DB thật.**

## 11. Khả năng tái hiện trên máy khác phải được định nghĩa theo cấp độ

Không phải mọi mục tiêu reproducibility đều có độ nghiêm ngặt giống nhau:

| Cấp độ | Mục tiêu | Cần kiểm tra |
|---|---|---|
| Khởi động được | Một đồng nghiệp clone repo và chạy stack, endpoint sẵn sàng. | `config -q`, `up -d --build`, `ps` và `/healthz`. |
| Hành vi giống nhau | Các request/smoke test với input được kiểm soát trả kết quả tương đương. | Test assertions, state/seed, environment, feature flags. |
| Dependency tương đương | Cùng các package và image version đã được chọn. | Lockfile, image digest, platform, output dependency inventory. |
| Build tái tạo mạnh | Artifact không thay đổi ngoài những yếu tố đã khai báo. | Toolchain, digest, build args, timestamps, architecture, supply-chain controls. |
| Hiệu năng so sánh được | Độ trễ đo bằng cùng phương pháp với metadata phần cứng/OS phù hợp. | Benchmark protocol, cache, CPU/RAM, filesystem, Docker resource limits. |

Bài lab chủ yếu đạt **khởi động được + hành vi tương đương** khi thực hiện đúng các bước. Muốn đạt build **bit-for-bit** giống nhau còn cần kiểm soát nhiều yếu tố hơn như compiler/build tool, timestamp, deterministic build artifacts và sự khác biệt nền tảng.

### 11.1. Khóa dependency đầy đủ

Ví dụ `Flask==3.1.0` và `redis==5.2.1` pin dependency trực tiếp, nhưng `pip` còn cài thư viện bắc cầu như Werkzeug, Jinja2 và các package liên quan theo resolver. Nếu các dependency bắc cầu thay phiên bản, hai máy chạy build vào hai ngày khác nhau có thể ra image khác.

Trong dự án thật, nên:

- Dùng một lockfile được tạo bằng công cụ phù hợp với Python/package manager của dự án.
- Khóa cả dependency bắc cầu; khi có chính sách cao hơn, dùng hashes và nguồn package được kiểm soát.
- Review việc cập nhật lockfile như thay đổi mã.
- Kiểm tra `pip freeze` hoặc công cụ inventory tương đương **trong container build thực tế**, không suy diễn chỉ từ requirements gốc.

Tính tái hiện phải được chứng minh qua kết quả build/test, không phải chỉ dựa vào việc file lock có tồn tại.

### 11.2. Khóa image theo digest khi cần

Các tag:

~~~dockerfile
FROM python:3.12-slim
~~~

và:

~~~yaml
image: redis:7.4-alpine
~~~

đọc dễ, nhưng tag có thể trỏ tới image mới qua thời gian. Đối với CI/onboarding cần so sánh chặt, sử dụng digest đã xác minh của image và lưu rõ platform/architecture.

Mẫu cú pháp:

~~~text
python:3.12-slim@sha256:<digest-đã-xác-minh>
redis:7.4-alpine@sha256:<digest-đã-xác-minh>
~~~

Đây là **mẫu minh họa**, không chứa digest thật; đừng copy `<digest-đã-xác-minh>` vào Dockerfile/Compose. Cần tra digest chính xác từ nguồn image tin cậy, phù hợp với platform mà nhóm sử dụng.

Cũng phải phân biệt manifest digest đa kiến trúc với image cụ thể theo `linux/amd64`/`linux/arm64`. Hai máy arm64 và amd64 có thể kéo các image khác nhau từ một multi-arch tag dù cùng tên; benchmark hiệu năng càng phải ghi metadata kiến trúc.

### 11.3. Environment và Compose file phải minh bạch

Một file `compose.yaml` có thể đọc biến môi trường từ shell, `.env`, `--env-file` và các file Compose override. Hai máy dùng cùng repo nhưng shell export `WEB_PORT` hoặc `APP_MODE` khác nhau có thể có mô hình runtime khác.

Trước khi so sánh, thực hiện:

~~~bash
docker compose config -q
docker compose config
docker compose config --services
docker compose config --volumes
~~~

Khi dùng override, phải truyền **cùng tập file, cùng thứ tự**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Không coi `docker compose config` là output vô hại trong mọi project: nếu có biến môi trường/args nhạy cảm được nội suy, việc đăng toàn bộ cấu hình lên log có thể lộ credential. Hãy lọc và xử lý an toàn.

### 11.4. Docker context và resource limits

Hai máy có thể cùng cài Docker CLI nhưng kết nối tới **hai Docker Engine khác nhau** (local, Docker Desktop VM, remote). Hãy kiểm tra:

~~~bash
docker context show
docker version
docker compose version
docker info
~~~

Đặc biệt quan trọng khi một máy sử dụng remote Docker context: bind mount path được hiểu trong môi trường Docker daemon, không nhất thiết là filesystem của laptop đang chạy CLI. Điều này có thể làm lab bind mount fail, trong khi image build/watch đi qua cơ chế khác.

`docker info` có thể chứa metadata không phù hợp đăng công khai; chỉ ghi những trường cần thiết cho báo cáo, tránh tiết lộ thông tin hạ tầng nội bộ.

Giới hạn CPU/RAM của Docker Desktop hoặc VM cũng ảnh hưởng build và reloader. Khi đo trên hai máy, ghi số vCPU/giới hạn RAM của Docker Engine, không chỉ cấu hình phần cứng host.

### 11.5. Named volumes, seed và quyền file

Một project mới sạch với named volume rỗng khác một project đã có Redis AOF chứa counter từ tuần trước. Nếu yêu cầu cùng output cho cùng input:

- Khởi tạo state/seed có kiểm soát.
- Tách test độc lập giữa các project hoặc định nghĩa quá trình reset dữ liệu demo.
- Không dùng volume external chung có dữ liệu production cho benchmark.
- Ghi quyền sở hữu file (UID/GID) và các bind mounts khác nhau trên Linux/Windows.
- Bảo đảm time zone, locale, encoding và line ending được xử lý nếu ứng dụng phụ thuộc các yếu tố đó.

**Không dùng `down -v` để “sửa mọi lỗi” nếu chưa xác định volume có thể xóa.** Trạng thái dữ liệu và vòng đời volume là một phần của khả năng tái hiện, không phải chi tiết phụ.

## 12. Quy trình kiểm chứng trên hai máy

Giả sử Máy A chạy Linux native, Máy B chạy Docker Desktop hoặc WSL2. Cần một bản báo cáo đủ thông tin để xác định khác biệt là **mã/cấu hình** hay **điều kiện môi trường**.

### 12.1. Biên bản đầu vào

Mỗi máy ghi:

| Nhóm thông tin | Máy A | Máy B |
|---|---|---|
| Commit hash / branch | Điền giá trị thật | Điền giá trị thật |
| Docker Engine version | Giá trị đo | Giá trị đo |
| Docker Compose version | Giá trị đo | Giá trị đo |
| Docker context/OS/arch | Giá trị đo | Giá trị đo |
| vCPU/RAM giới hạn Docker | Giá trị đo | Giá trị đo |
| Vị trí source | Linux FS / mount / shared folder | Linux FS / mount / shared folder |
| Build image digest và dependency lock | Giá trị đã xác minh | Giá trị đã xác minh |
| Compose files và thứ tự `-f` | Ghi invocation | Ghi invocation |
| Nguồn `.env`/biến shell có liên quan | Giá trị không nhạy cảm | Giá trị không nhạy cảm |
| Cache state: cold/warm | Ghi cách định nghĩa | Ghi cách định nghĩa |
| Redis volume state/seed | Clean hoặc seed xác định | Clean hoặc seed xác định |

Không nhất thiết hai máy phải có phần cứng giống nhau để đánh giá **khả năng khởi động/hành vi tái hiện**; nhưng để so sánh **hiệu năng**, khác biệt hardware/OS/filesystem phải được nêu ra và tính đến khi kết luận.

### 12.2. Cùng một quy trình chạy

Trên mỗi máy, từ đúng commit và thư mục project:

~~~bash
docker compose config -q
docker compose up -d --build
docker compose ps -a
curl -fsS http://127.0.0.1:8080/healthz
curl -fsS http://127.0.0.1:8080/message
docker compose --profile tests run --rm -T smoke
~~~

Nếu mọi lệnh pass, đã có bằng chứng về **mô hình hợp lệ, startup và vài chức năng cụ thể**. Sau đó mới đo vòng edit với cùng override và script.

Để đo mode bind:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
python3 bench_reload.py --mode bind --iterations 20 --warmups 2
~~~

Để đo mode Watch, giữ terminal watcher riêng và chạy script tương ứng như phần 8.

### 12.3. Ghi kết quả theo dạng không thiên lệch

Bảng báo cáo:

| Máy | Workflow | Số mẫu hợp lệ | Số timeout/lỗi | p50 edit→HTTP | p95 edit→HTTP | Ghi chú |
|---|---|---:|---:|---:|---:|---|
| A | Rebuild | Điền | Điền | Điền | Điền | Cache state và CPU |
| A | Bind | Điền | Điền | Điền | Điền | Source path |
| A | Watch | Điền | Điền | Điền | Điền | Watch version |
| B | Rebuild | Điền | Điền | Điền | Điền | Cache state và CPU |
| B | Bind | Điền | Điền | Điền | Điền | Source path |
| B | Watch | Điền | Điền | Điền | Điền | Watch version |

Không “tối ưu” bảng bằng cách bỏ lượt timeout hoặc giữ lại chỉ một lần nhanh nhất. Những lần watch không cập nhật file, Docker build lỗi hoặc reload không ra mã mới là **sự cố độ tin cậy của vòng lặp**, cần báo cáo song song với latency.

### 12.4. Tiêu chí chấp nhận

Đội ngũ nên tự chọn ngưỡng theo kích thước project và phần cứng mục tiêu. Một ví dụ **tiêu chí mẫu**, không phải chuẩn ngành:

- Tất cả máy mục tiêu dựng được stack và smoke pass từ cùng commit/lockfile.
- Không có lượt benchmark nào timeout trong tập đo đại diện.
- p95 edit-to-visible của workflow phát triển đã chọn nằm dưới ngưỡng do nhóm định nghĩa (ví dụ 3 giây cho module nhỏ), trên **môi trường mục tiêu**, không chỉ laptop nhanh nhất.
- Thời gian onboarding/cold build đạt ngân sách nhóm chấp nhận được.
- Quy trình refresh dependency và reset state được tài liệu hóa, không cần “chạy thêm vài lệnh bí mật”.
- Không phát lộ credential hay publish debug service ngoài phạm vi yêu cầu.

Nếu một máy không đạt vì giới hạn filesystem, có thể chọn Compose Watch cho platform đó hoặc khuyến nghị đặt source trong filesystem phù hợp. Không cần ép cả đội dùng cùng workflow nếu có bằng chứng cho thấy các nền tảng cần cấu hình khác nhau, nhưng phải giữ **cùng semantics về dependency, test và bảo mật**.

## 13. Khi kết quả trên hai máy khác nhau: quy trình chẩn đoán

### 13.1. Build pass ở máy A nhưng fail ở máy B

Kiểm tra:

1. Cùng commit, Dockerfile và `requirements.txt` chưa?
2. Máy B dùng architecture khác và image có hỗ trợ không?
3. Base image tag có trỏ digest khác do build ở thời điểm khác không?
4. Có proxy/certificate/registry mirror hoặc DNS khác khiến pip/apt/pull lỗi?
5. Build context có file không được commit (ví dụ local-only config) mà máy A vô tình dựa vào không?
6. Có dependency transitive chưa lock, version resolver khác hoặc package yêu cầu native compile không?

Không sửa bằng cách copy nguyên thư mục `site-packages` của máy A sang máy B nếu không đánh giá ABI, OS và architecture.

### 13.2. Bind mode chậm hoặc không thấy mã mới

Kiểm tra:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml ps -a
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=100 api
~~~

Sau khi sửa `src/message.py`, so sánh file thực trong container:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec -T api \
  python -c "from pathlib import Path; print(Path('/app/message.py').read_text())"
~~~

Nếu file đã đổi nhưng HTTP vẫn cũ, tập trung vào Flask reloader, Python import/cache, process thực sự đang phục vụ HTTP hoặc code path đang gọi. Nếu file chưa đổi, kiểm tra mount source/target, Docker context, shared filesystem, quyền và cách IDE ghi file (ghi đè, atomic rename, symbolic link).

Với Docker Desktop/WSL2, thử đặt project trong filesystem được khuyến nghị cho Linux containers rồi đo lại; **ghi rõ thay đổi điều kiện thử** thay vì trộn số đo cũ/mới.

### 13.3. Compose Watch báo sync nhưng API không đổi

Kiểm tra:

- Watch có còn chạy trong terminal hoặc tiến trình được điều phối đúng không?
- Có dùng đúng `-f compose.yaml -f compose.watch.yaml` không?
- `develop.watch.path` có trỏ đến `./src` thật không?
- `target` có phải `/app` — nơi Flask import module — không?
- Quy tắc `ignore` có bỏ nhầm `message.py` không?
- Có bind mount đè lên `/app` khiến sync vào layer khác không?
- File đã vào container chưa? Reloader có log restart không?
- Compose version có hỗ trợ action đang dùng và không báo lỗi watcher không?

Tách bài toán thành **sync thành công** và **reload thành công**. Đừng chỉ nhìn log Watch mà đánh dấu pass; benchmark dùng token trên `/message` để xác minh cuối luồng.

### 13.4. API `running` nhưng healthcheck không pass

Có thể Redis chưa healthy, Redis image không chạy, API không resolve được `redis`, healthcheck đang gọi sai cổng, dependency thiếu quyền, hoặc app trả HTTP 503 do Redis `PING` fail. Kiểm tra:

~~~bash
docker compose ps -a
docker compose logs --tail=100 redis api
docker compose port api 8000
curl -i http://127.0.0.1:8080/healthz
~~~

`depends_on.condition: service_healthy` giúp API **đợi Redis lúc khởi động**, không tự bảo đảm Redis không gặp sự cố về sau. API và smoke test vẫn cần xử lý lỗi runtime.

### 13.5. Smoke test cho kết quả khác vì dữ liệu Redis

`POST /counter` tăng biến đếm; nếu volume Redis đã có dữ liệu từ lần trước, giá trị counter sẽ khác. Lab smoke chỉ assert counter ≥1 vì không giả định state sạch.

Nếu cần một test so sánh output **chính xác**, hãy định nghĩa seed/cleanup của key dùng riêng cho test hoặc cấp volume riêng cho từng run. Không sửa test thành luôn pass, và không dùng lệnh xóa toàn bộ Redis volume nếu còn dữ liệu người khác.

### 13.6. Host port xung đột hoặc khác nhau

Nếu máy A đã có process dùng port 8080, `up` có thể lỗi bind. `WEB_PORT` có thể được đổi:

~~~bash
WEB_PORT=8081 docker compose up -d --build
docker compose port api 8000
~~~

Cú pháp gán biến trước lệnh là của Bash; PowerShell cần thiết lập `$env:WEB_PORT` trước khi gọi Compose. Sau khi đổi port, benchmark phải dùng `--url http://127.0.0.1:8081`; đừng báo watcher hỏng chỉ vì script vẫn polling cổng cũ.

## 14. Quy trình phát triển có thể tái hiện: phân chia file theo trách nhiệm

Một mô hình thường hợp lý:

~~~text
compose.yaml         -> runtime topology: api, redis, network, volume, healthcheck
compose.dev.yaml     -> bind mount + auto-reload trên máy phát triển
compose.watch.yaml   -> Compose Watch + auto-reload khi filesystem phù hợp
compose.test.yaml    -> override cho integration test/CI khi cần
Dockerfile           -> môi trường image và dependency
requirements.lock    -> dependency chính xác (dự án thực tế)
.env.example         -> tên biến và giá trị không nhạy cảm
README / runbook     -> lệnh chuẩn để dựng, test và dọn môi trường
~~~

Trong bài lab, file `requirements.lock` và `.env.example` được nêu như **thành phần khuyến nghị ở dự án thật**, không phải file bắt buộc để chạy ví dụ đã cung cấp. Nếu tổ chức dùng Makefile, Taskfile hoặc script `dev up`, các wrapper đó nên gọi những lệnh Compose minh bạch, bảo toàn mã thoát và tránh phụ thuộc trạng thái bí mật của laptop.

### Không để dev override thay đổi nghiệp vụ cốt lõi

Ví dụ tốt: override chỉ thay command Flask, mount source hoặc bật Watch. Nó **không** thay REDIS_HOST từ `redis` thành một IP bí mật chỉ có trên laptop của một cá nhân, và không tự thêm quyền privileged.

Nếu test trên image-based, bind và Watch cho kết quả nghiệp vụ khác nhau dù cùng code, hãy xem đó là **độ lệch môi trường** cần khắc phục, không chỉ là chênh lệch hiệu năng.

### Lệnh phải có tính xác định và được ghi lại

Ví dụ hai thao tác khác nghĩa:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
docker compose -f compose.yaml -f compose.watch.yaml up --build --watch
~~~

Hãy chọn một workflow rõ ràng và truyền cùng tập `-f` khi chạy `config`, `up`, `ps` và `down` trong quy trình cần đối chiếu. Đổi thứ tự override có thể đổi cấu hình hiệu lực; đừng ghi chung “chạy Compose” mà không nêu invocation.

## 15. CI kiểm chứng khả năng tái hiện thay vì kiểm tra mỗi build

Pipeline nên dựng từ mã và cấu hình đã commit, không dựa vào bind mount chỉ có trên laptop. Ví dụ Bash trên runner có Docker Engine:

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose config -q || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose up -d --build || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=120 redis api
fi

docker compose down || true
exit "$rc"
~~~

Ý nghĩa:

- `config -q` kiểm tra mô hình nhưng chưa bảo đảm dependency runtime.
- `up -d --build` dựng image API và stack gồm Redis/API.
- `smoke` được điều phối sau API healthy rồi kiểm tra HTTP thực tế và thao tác counter.
- `rc` giữ lỗi build/startup/test; bước thu log/cleanup thành công không làm pipeline biến FAIL thành PASS.
- `down` giữ named volume theo mặc định. Với runner CI cô lập có dữ liệu disposable, quy trình riêng có thể chọn dọn volume có kiểm soát; không tự đưa `down -v` vào mọi pipeline.

Nếu job chạy song song trên cùng daemon, cần project name riêng và port host không xung đột. Một CI nên tránh chia sẻ **external volume có quyền ghi** giữa các job nếu không có thiết kế rõ ràng. Khi cần so sánh hoàn toàn độc lập, dùng runner sạch hoặc tạo state/volume riêng có tên duy nhất theo job.

### Kiểm tra hai loại thay đổi

1. **Thay code:** verify source thay đổi → build artifact/image thay đổi khi dùng mode build; bind/watch trả nội dung mới khi phát triển.
2. **Thay dependency:** verify lockfile thay đổi → image build lại, package version trong image đúng, smoke/integration pass.

Đừng chỉ chạy test trên bind mount rồi tuyên bố image phát hành cũng có cùng code: một image cũ có thể đang chạy nhờ bind mount đè lên thư mục mã nguồn. CI nên ít nhất có một lượt chạy **không có dev override** để chứng minh image chứa source đúng.

## 16. Bảo mật và tính nhất quán trong workflow phát triển

### 16.1. Không publish Redis hoặc debug server ra internet

Lab chỉ publish API loopback:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:8000"
~~~

Redis chỉ có network nội bộ. Flask `--debug` có debugger phục vụ phát triển và có thể rất nhạy cảm nếu người khác truy cập được. **Đừng biến `ports: ["8080:8000"]` với wildcard host binding thành cấu hình mặc định cho dev debug** khi không có nhu cầu và đánh giá bảo mật.

Loopback giảm phạm vi truy cập, nhưng không thay authentication khi endpoint chứa dữ liệu nhạy cảm, và cần đánh giá Docker Engine/host firewall nếu có yêu cầu nghiêm ngặt.

### 16.2. Không dùng secret thật trong benchmark

Benchmark ghi mã vào `src/message.py` và poll `/message`. Marker chỉ là chuỗi ngẫu nhiên vô hại, **không phải token xác thực**. Không làm phép thử tương tự bằng cách ghi mật khẩu vào mã rồi đọc qua HTTP.

Nếu dự án cần database credential, dùng Compose runtime `secrets` và file nguồn được bảo vệ hoặc secret store phù hợp. Không cho CI in `docker compose config` chứa giá trị nội suy nhạy cảm hoặc `printenv` đầy đủ lên log.

### 16.3. Chỉ mount thư mục cần thiết

Bind mount `./src:/app:ro` trong lab là một mẫu quyền hẹp. Không mount cả home directory, Docker socket hoặc thư mục có private keys vào container dev chỉ để tiết kiệm một bước thiết lập.

Compose Watch `sync` cũng cần chính sách ignore: không đồng bộ `.env` chứa credential, cache ứng dụng hoặc file nhạy cảm nếu không thật sự cần. Một tool đồng bộ nhanh **không tự biến dữ liệu được đồng bộ thành an toàn**.

### 16.4. Build reproducible còn là supply-chain concern

Lockfile, digest, trusted registries, review dependency updates, provenance và kiểm thử image mới quan trọng đối với bảo mật. Kết quả `edit-to-visible` tốt không nói gì về CVE, malicious dependency hay quyền container. Đừng đánh đổi toàn bộ kiểm soát dependency/secret chỉ để cải thiện vài giây vòng lặp.

## 17. Bảng quyết định: chọn workflow nào cho đội ngũ?

Không có một workflow tối ưu cho mọi project.

| Điều kiện | Hướng thường phù hợp | Cách xác minh |
|---|---|---|
| Source nhỏ, Linux native, bind mount ổn định | Bind mount + auto-reload | p50/p95 edit-to-visible và smoke test. |
| Docker Desktop/WSL2 chia sẻ file chậm | Thử Compose Watch sync, hoặc đặt source trong filesystem phù hợp | Chạy A/B benchmark trên đúng source path và workload. |
| Thay Dockerfile/dependency thường xuyên | Tối ưu layer cache, lockfile và build process | Cold/warm build; không dùng chỉ số edit Python để kết luận. |
| CI hoặc staging cần xác nhận image thực | Build/recreate từ source đã commit | Smoke trên image **không** có dev bind mount. |
| Công việc debug ít dùng | Service có profile tùy chọn và quyền tối thiểu | Kiểm tra service không tự chạy, nhưng không coi profile là ACL. |
| Nhiều máy/OS/architecture | Ghi matrix môi trường; pin image/digest/lock; test từng platform | Repro pass rate và metadata kết quả. |
| Dữ liệu DB/Redis cần giữ | Named volume/external volume có owner và backup | Test restart/recreate, kiểm tra state, không dùng `down -v` tùy tiện. |
| Test chạy song song | Project riêng, port riêng/động, state riêng | Không xung đột hostname/port/volume, giữ exit code. |

### Một quy tắc lựa chọn dựa trên bằng chứng

Một workflow chỉ nên được gọi là **tốt hơn** khi nó đáp ứng đồng thời:

- Đạt yêu cầu nghiệp vụ và bảo mật.
- Có độ trễ p50/p95 phù hợp trên **các máy được hỗ trợ**, không chỉ một máy.
- Có tỉ lệ lỗi/sync timeout chấp nhận được.
- Khả năng onboarding và CI tái hiện được.
- Không làm tiêu tốn CPU/RAM, quyền và tài nguyên vận hành vượt ngân sách.
- Khi lỗi, có đường chẩn đoán rõ ràng, không phải “xóa sạch Docker rồi thử lại”.

## 18. Bài thực hành

### Bài A — Phân biệt các mốc của vòng lặp

Một người lưu `message.py`, Compose Watch log “sync complete” sau 0,3 giây, Flask reload sau 0,8 giây, và HTTP `/message` trả marker mới sau 1,2 giây.

Hãy trả lời:

1. `edit-to-visible` theo định nghĩa bài là bao lâu?
2. Tại sao không dùng riêng 0,3 giây làm thời gian vòng lặp?
3. Nếu healthcheck pass nhưng `/message` vẫn trả marker cũ, phép đo đã hoàn thành chưa?

**Tiêu chí đạt:** Điểm kết thúc phải là HTTP trả **đúng marker mới**, không phải chỉ file đã sync.

### Bài B — Tự đo ba workflow

Dựng lab, chạy lần lượt:

~~~bash
python3 bench_reload.py --mode rebuild --iterations 20 --warmups 2
python3 bench_reload.py --mode bind --iterations 20 --warmups 2
python3 bench_reload.py --mode watch --iterations 20 --warmups 2
~~~

**Chú ý:** Đây là **ba lệnh đo trong ba môi trường Compose khác nhau**; phải chuẩn bị đúng baseline/override/watcher theo phần 8 trước từng lệnh, không chạy liên tiếp trong cùng một cấu hình container.

Ghi p50, p95, min/max, số lỗi và phiên bản Docker/Compose. **Tiêu chí đạt:** Không tuyên bố cơ chế nhanh hơn khi chưa có số đo đáng tin và cùng định nghĩa đầu-cuối.

### Bài C — Phân biệt source sync với dependency build

Đổi một dòng trong `src/message.py`, sau đó đổi version một package trong `requirements.txt`. Hãy giải thích cơ chế nào phải reload, cơ chế nào phải rebuild. Kiểm tra rằng package thực sự đổi phiên bản trong image mới chứ không chỉ thay file yêu cầu trên host.

**Tiêu chí đạt:** Nhận ra bind/watch sync chỉ giúp thay source; phụ thuộc cài trong image không tự cập nhật bởi việc reload file Python.

### Bài D — So sánh máy Linux và Docker Desktop

Hai máy cùng commit và file Compose, nhưng p95 bind trên Linux FS thấp hơn nhiều so với source đặt trên ổ host được chia sẻ vào Docker Desktop. Đề xuất cách kiểm tra: source path, watcher event, I/O metadata, CPU/RAM limit, filesystem, antivirus và vị trí repo. Thử Compose Watch sync trên máy thứ hai, giữ nguyên phần còn lại.

**Tiêu chí đạt:** Không quy chênh lệch cho “Docker Compose bản nào cũng chậm”; có dữ liệu và kiểm soát biến.

### Bài E — Tái hiện dữ liệu Redis

Máy A có counter=12, máy B có counter=0 dù cùng mã. Hãy giải thích vì sao chưa thể kết luận build không tái hiện. Thiết kế hai loại test: state sạch với seed cố định và state bền vững sau recreate.

**Tiêu chí đạt:** Không dùng `down -v` trên volume không rõ quyền sở hữu chỉ để làm hai số bằng nhau.

### Bài F — Tìm lỗi image bị cũ nhưng bind mount che đi

Máy dev chạy `compose.dev.yaml` và thấy code mới, nhưng CI chạy `compose.yaml` trả `v1`. Nêu giả thuyết về image cũ, build context, COPY, .dockerignore, build cache, command và commit. Đề xuất một phép thử image-based bắt buộc.

**Tiêu chí đạt:** Hiểu rằng dev bind mount có thể che lỗi đóng gói image.

### Bài G — Chọn tiêu chí p50/p95 và tốc độ onboarding

Đề xuất một SLO nội bộ gồm: cold clone-to-green, p95 edit-to-visible trên phần cứng mục tiêu, tỉ lệ timeout Watch/bind, smoke pass rate trên hai OS và tiêu thụ tài nguyên idle. Xác định các ngưỡng theo nhu cầu thực tế và giải thích vì sao không chỉ chọn phương án có sample nhỏ nhất.

### Bài H — Thiết kế CI an toàn

Từ script CI ở phần 15, hãy thêm:

- Project name riêng mỗi job.
- Port host không trùng hoặc cơ chế đo endpoint động.
- Bảo toàn exit code khi thu logs và cleanup.
- Không mount Docker socket, không publish Redis.
- Không dùng debug server cho production.
- Lockfile/digest và ghi metadata build.
- Dọn volume chỉ khi chắc toàn bộ dữ liệu thuộc job disposable.

**Tiêu chí đạt:** CI kiểm tra được cả tính chạy đúng và khả năng tái hiện, đồng thời không làm lộ credential hay xóa nhầm dữ liệu.

### Bài I — Kiểm tra độ tin cậy khi watcher mất event

Cố ý tắt terminal Watch trong lúc benchmark mode watch (chỉ trên lab), rồi sửa `message.py`. Theo dõi timeout và so sánh file host/container. Hãy chỉ ra vì sao tình huống này phải được thống kê là **lỗi vòng lặp**, không được loại khỏi bảng p95 như “outlier”.

### Bài J — Viết hướng dẫn onboarding có thể tự kiểm tra

Viết một README ngắn hướng dẫn đồng nghiệp: prerequisites, phiên bản Compose, nguồn code và lockfile, file env mẫu, lệnh build/up, smoke test, lựa chọn bind/watch, benchmark, cách giữ/xóa named volume và troubleshooting. Chuyển tài liệu cho một người **chưa có stack trên máy**, yêu cầu họ làm theo mà không nhắn hỏi “còn cần lệnh bí mật nào không?”.

## 19. Câu hỏi ôn tập

1. `edit-to-visible` bắt đầu và kết thúc ở mốc nào? Vì sao “file đã save” là chưa đủ?
2. Ba cơ chế rebuild, bind mount và Compose Watch khác nhau ở bước nào của vòng edit?
3. Vì sao khi sửa `requirements.txt` có thể cần rebuild image dù Flask reloader vẫn chạy?
4. Vì sao bind mount thường chịu ảnh hưởng lớn từ OS, Docker Desktop/WSL2 và vị trí source?
5. Compose Watch `sync` có tự nạp lại module Python không, hay ứng dụng/reloader vẫn chịu trách nhiệm?
6. Vì sao không nên đo bind và Watch cùng lúc khi cả hai cùng ghi/mount `/app`?
7. Vì sao cần p50/p95 và tỷ lệ timeout thay vì chỉ so sánh thời gian nhanh nhất?
8. Cold build và warm build khác nhau ở cache, image và dependency như thế nào?
9. `docker compose up -d` trả 0 đã chứng minh HTTP endpoint trả mã mới chưa?
10. Vì sao Redis named volume có thể làm kết quả smoke/state khác nhau giữa hai máy dù cùng commit?
11. Pin dependency trực tiếp có giống lock tất cả dependency bắc cầu không?
12. Pin image theo tag có chặt như pin theo digest không? Architecture có liên quan ra sao?
13. Hai máy có cùng Docker CLI version nhưng khác Docker context có thể gặp vấn đề gì với bind mount?
14. Vì sao `docker compose config` cần được chạy với cùng danh sách `-f` và nguồn biến môi trường như `up`?
15. Trong benchmark, một lần Watch timeout nên được xử lý và báo cáo thế nào?
16. Vì sao Flask `--debug` không được đưa lên internet hoặc môi trường production?
17. Vì sao `docker stats` chưa đo đầy đủ tài nguyên của Compose Watch trên host?
18. Khi nào nên chọn bind, Watch hoặc rebuild workflow dựa trên bằng chứng thay vì cảm tính?
19. Vì sao CI cần chạy ít nhất một lần **image-based không có dev bind mount**?
20. Những bằng chứng tối thiểu nào cần giữ để nhóm khác tái hiện một lỗi “máy tôi chạy, máy bạn không chạy”?

**Ghi nhớ:** Vòng lặp phát triển nhanh phải được đo từ **thay đổi mã nguồn đến phản hồi ứng dụng đã dùng mã mới**, và phải có smoke test chứng minh chức năng vẫn đúng. Khả năng tái hiện đòi hỏi **commit, image/dependency, cấu hình hiệu lực, trạng thái dữ liệu và môi trường chạy được kiểm soát**. Rebuild, bind mount và Compose Watch đều có vị trí phù hợp; hãy đo p50/p95, lỗi, tài nguyên và hành vi trên đúng các máy mục tiêu trước khi chọn workflow. Docker Compose giúp khai báo stack có thể dựng lại, nhưng không tự khóa mọi dependency, dữ liệu, quyền truy cập hay khác biệt filesystem trên các hệ điều hành.

