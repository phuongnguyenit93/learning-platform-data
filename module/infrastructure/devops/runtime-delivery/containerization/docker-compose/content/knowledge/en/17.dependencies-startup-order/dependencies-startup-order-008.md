# Tránh vòng phụ thuộc và giả định thứ tự chỉ dựa vào vị trí trong YAML

Khi dùng Docker Compose để dựng stack gồm database, API, worker và giao diện web, nhiều người đặt `db` ở đầu tệp `compose.yaml`, `api` ở giữa và `web` ở cuối rồi kỳ vọng container sẽ được khởi động theo đúng thứ tự các dòng. **Vị trí xuất hiện trong YAML không phải hợp đồng thứ tự khởi động.** YAML mô tả cấu hình; Docker Compose xác định quan hệ phụ thuộc dựa trên **đồ thị các service và những ràng buộc được khai báo**, không dựa vào thứ tự trình bày.

Một sai lầm khác là để `api` phụ thuộc `worker`, đồng thời để `worker` phụ thuộc `api` với lý do “hai service cần nhau”. Khi đó không còn một service nào có thể bắt đầu trước: cấu hình tạo thành **vòng phụ thuộc** (dependency cycle). Bỏ qua vòng phụ thuộc hoặc chỉ thay đổi thứ tự các khối YAML không giải quyết được vấn đề thiết kế.

Bài thuộc chương **Phụ thuộc và thứ tự chạy** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là đọc, thiết kế và kiểm tra đồ thị phụ thuộc có hướng, không chu trình; phân biệt “container được start” với “ứng dụng thực sự sẵn sàng”; sử dụng `depends_on`, `healthcheck` và job một lần đúng ngữ nghĩa; đồng thời biết xử lý vòng phụ thuộc, race condition và sự cố khởi động trong môi trường phát triển hoặc kiểm thử tích hợp có nhiều container, network, volume, biến môi trường và secrets.

## 1. Compose không chạy service theo vị trí dòng trong YAML

Hãy xem tệp sau:

```yaml
services:
  web:
    image: nginx:stable-alpine

  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "demo-only"
```

Tệp được viết theo thứ tự `web → api → db`. Điều này **không có nghĩa** Compose nhất định start `web` trước `api`, cũng không có nghĩa `db` sẽ chờ sau cùng. Không có cạnh phụ thuộc nào được mô tả giữa ba service. Compose có thể tạo/khởi động các service độc lập theo cách tối ưu của CLI và Engine, kể cả song song hoặc theo thứ tự khác nhau trong các lần chạy.

Muốn thể hiện ý định **`api` cần `db` trước khi khởi tạo** và **`web` cần `api`**, hãy khai báo quan hệ:

```yaml
services:
  web:
    image: nginx:stable-alpine
    depends_on:
      - api

  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      - db

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "demo-only"
```

Tại đây, đồ thị phụ thuộc là:

```text
db ──► api ──► web
     (cạnh biểu thị "phải được khởi động trước")
```

Kể cả khi đặt `web` ở đầu tệp, Compose vẫn phải tôn trọng quan hệ `depends_on` khi tạo và khởi động các service trong phạm vi lệnh hỗ trợ. **Tuy nhiên, `depends_on` dạng ngắn chỉ đợi service phụ thuộc đạt điều kiện khởi động, không tự đợi database/API sẵn sàng xử lý request.** Đó là vấn đề readiness mà các phần sau sẽ xử lý.

### Ba mức khác nhau của “đã chạy”

| Mức trạng thái | Ý nghĩa | Ví dụ vẫn có thể lỗi |
| --- | --- | --- |
| Container đã được tạo | Docker Engine có cấu hình container và tài nguyên liên quan | Tiến trình chưa được start. |
| Container đã được start | PID 1 đã được khởi động; container có thể ở trạng thái `running` | PostgreSQL đang khởi tạo dữ liệu, chưa nhận kết nối. |
| Service đã ready/healthy | Healthcheck hoặc phép thử ứng dụng xác nhận điều kiện sẵn sàng phù hợp | Database có thể mất kết nối sau đó; healthcheck không bảo đảm luôn sẵn sàng. |

Một dịch vụ `running` nhưng chưa `healthy` là trạng thái bình thường trong một khoảng thời gian. Nếu `api` khởi động quá sớm và chỉ thử database **một lần**, có thể thất bại dù thứ tự tạo container đúng.

## 2. Đồ thị phụ thuộc (DAG) thay cho danh sách thứ tự

Mô hình hóa service như một **đỉnh** và quan hệ “service A cần B” như một **cạnh có hướng từ B sang A**:

```text
       db ───────► migration ───────► api ───────► web
        └──────────────────────────────► api
                   └───────────────────► worker
```

Đồ thị được phép có nhiều nhánh và nhiều đường đến cùng một service. Điều quan trọng là **không có đường đi nào quay trở lại một service đã gặp**. Khi không có chu trình, đồ thị là **directed acyclic graph (DAG)** và có thể sắp xếp topo: mọi service có điều kiện tiên quyết được xử lý trước những service phụ thuộc nó.

Ví dụ, có thể có nhiều thứ tự topo hợp lệ:

```text
db → migration → api → web → worker
db → worker → migration → api → web
```

Hai thứ tự trên chỉ hợp lệ nếu `worker` chỉ phụ thuộc `db` và không cần chờ `migration`. Chúng minh họa điều quan trọng: **DAG chỉ ràng buộc các cạnh bắt buộc**, không quy định một thứ tự duy nhất giữa các service không phụ thuộc nhau. Nếu `worker` thật sự cần schema đã migrate, bạn phải khai báo thêm cạnh `migration → worker`.

### Một vòng phụ thuộc là gì?

```text
api ──cần──► worker
 ▲             │
 └────cần──────┘
```

Hai service cùng yêu cầu service còn lại hoàn thành điều kiện khởi động trước mình là mâu thuẫn. Với cách diễn đạt quan hệ từ “phụ thuộc” về phía “tiên quyết”, đó cũng là một chu trình. Vòng có thể dài hơn:

```text
api → worker → scheduler → api
```

Không có vị trí nào trong YAML có thể xóa chu trình này. Cần **thay đổi kiến trúc phụ thuộc**: bỏ cạnh không cần thiết, phân tách giai đoạn bootstrap, đưa công việc khởi tạo thành one-shot job, hoặc cho phép service khởi động độc lập rồi kết nối lại khi peer đã sẵn sàng.

## 3. `depends_on` dạng ngắn và ba điều kiện của dạng dài

### Dạng ngắn: thứ tự start/stop cơ bản

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      - db

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "demo-only"
```

`api` được start sau khi `db` đã được khởi động. Nếu database mất nhiều giây để tạo database cluster, user/schema hay lắng nghe TCP, `api` vẫn có thể nhận `connection refused`. Không coi thứ tự `depends_on` dạng ngắn là một bài kiểm thử kết nối.

### Dạng dài: mô tả điều kiện tiên quyết rõ ràng

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "demo-only"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
```

Ba điều kiện thường dùng:

| `depends_on.condition` | Compose chờ điều gì? | Tình huống |
| --- | --- | --- |
| `service_started` | Service phụ thuộc được khởi động | Giống ý nghĩa cơ bản của `depends_on` dạng ngắn; không đợi readiness. |
| `service_healthy` | Container phụ thuộc có healthcheck và được đánh giá healthy | Database, broker hoặc HTTP API cần sẵn sàng trước khi client tạo. |
| `service_completed_successfully` | Service phụ thuộc kết thúc với mã thoát thành công | Migration, seed data hoặc job khởi tạo chạy một lần. |

Đối với `service_healthy`, service phụ thuộc cần có healthcheck có ý nghĩa. Không nên đặt healthcheck luôn trả `exit 0` chỉ để vượt điều kiện: làm vậy đánh mất mục đích bảo vệ thứ tự sẵn sàng.

Đối với `service_completed_successfully`, service phụ thuộc phải là **job có thể kết thúc thành công**, không phải server chạy `sleep infinity` mãi. Nếu job exit khác `0`, điều kiện chưa được đáp ứng và service phía sau không được coi đã đủ điều kiện khởi động. Compose CLI/plugin cũ có thể có khác biệt về khả năng hỗ trợ; kiểm tra `docker compose version` trước khi dùng dạng dài trong CI.

### `restart: true` trong cạnh phụ thuộc không phải chính sách restart của container

Trong Compose V2 có hỗ trợ, cú pháp sau yêu cầu Compose xem xét khởi động lại service phụ thuộc khi dependency được Compose cập nhật hoặc restart một cách **tường minh**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

Đây là `depends_on.db.restart`, **khác** `services.api.restart: unless-stopped` — chính sách restart container do Docker Engine thực hiện. `depends_on.restart: true` không có nghĩa Compose luôn restart API khi database bị crash rồi được Docker Engine tự khởi động lại. Tính năng và phạm vi của trường này phụ thuộc phiên bản Compose; không dùng nó để thay thế retry/reconnect trong ứng dụng.

## 4. Nhận diện và gỡ vòng phụ thuộc ngay từ mô hình

### Mẫu sai: hai service phụ thuộc chéo

```yaml
# PHẢN VÍ DỤ: không dùng để chạy
services:
  api:
    image: alpine:3.20
    depends_on:
      - worker

  worker:
    image: alpine:3.20
    depends_on:
      - api
```

Nếu Compose phát hiện vòng phụ thuộc, lệnh đọc/khởi chạy project có thể báo lỗi về circular dependency. Không sửa bằng cách chuyển khối `worker` lên trước `api`: hai cạnh vẫn tồn tại.

### Mẫu đúng: hai service khởi động độc lập rồi kết nối qua mạng

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      WORKER_HOST: worker

  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      API_HOST: api
```

Hai service có thể **biết hostname của nhau** mà không cần chặn quá trình khởi động của nhau. Tên service phân giải được trên network chung khi endpoint đã tồn tại; ứng dụng cần có retry/reconnect nếu peer chưa ready. `depends_on` là **điều kiện orchestration khởi động**, không phải cách khai báo mọi mối quan hệ nghiệp vụ hoặc toàn bộ các kết nối mạng.

Nếu một API dùng queue worker nhưng worker cần gọi ngược API để báo trạng thái, cách tốt hơn thường là:

1. Mỗi service khởi động phần lõi mà không chờ peer phải healthy trước.
2. Cơ chế kết nối ra ngoài thực hiện retry có backoff và timeout.
3. Healthcheck đo **độ sẵn sàng thật sự của chính service** cho vai trò nó cung cấp, tránh phụ thuộc lẫn nhau gây bế tắc.
4. Nếu cần một bước chuẩn bị chung, tách thành job bootstrap/migration riêng, sau đó cho các service phụ thuộc job đó thay vì phụ thuộc chéo vào nhau.

### Vòng “readiness” dù YAML không có chu trình

Ngay cả khi YAML không có `depends_on` cycle, ứng dụng có thể tự tạo **vòng chờ logic**:

```text
api healthcheck: chỉ healthy sau khi gọi được worker
worker startup: chờ api healthy trước khi start
             │
             └─► Không ai đạt điều kiện mà bên kia cần
```

Trong tình huống này, mở file YAML để tìm vòng là chưa đủ; phải xem **nội dung healthcheck và logic startup**. Một healthcheck nên phân biệt:

- **Liveness:** tiến trình còn sống và có thể tiếp tục hoạt động không?
- **Readiness:** service có khả năng phục vụ loại request mà caller cần không?
- **Dependency checks:** các hệ thống phụ thuộc có sẵn sàng ở mức cần thiết không?

Không biến mọi healthcheck thành một lệnh kiểm tra toàn bộ stack rồi bắt tất cả service chờ lẫn nhau. Với service có thể hoạt động suy giảm (degraded mode), hãy đặt tiêu chí health rõ ràng thay vì buộc toàn hệ thống healthy đồng thời mới cho một service start.

## 5. Phòng lab: thay thứ tự YAML nhưng vẫn tôn trọng DAG

Lab sau có ba service:

- `upstream`: Python HTTP server cố ý khởi động **chậm** trong vài giây, rồi đạt healthcheck `service_healthy`.
- `prepare`: job chạy một lần. Nó đợi upstream healthy, gọi thử upstream và ghi dấu `ready.txt` vào named volume. Job kết thúc với exit code `0` khi thành công.
- `app`: service chạy nền, chỉ được start sau khi upstream healthy và prepare hoàn thành thành công; nó xác nhận dấu khởi tạo trong volume.

**Mục đích:** quan sát Compose điều phối theo quan hệ, không theo thứ tự các block trong YAML. Dữ liệu trong named volume chỉ là marker học tập, không phải mật khẩu hay database thật.

### Bước 1 — Tạo tệp `compose.yaml`

Tạo thư mục thực hành riêng, tránh chạy trên Docker daemon production và lưu tệp:

```yaml
services:
  # Cố tình đặt app trước: thứ tự YAML KHÔNG quyết định startup.
  app:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        test -f /shared/ready.txt
        echo "app sees initialization marker:"
        cat /shared/ready.txt
        exec sleep 3600
    depends_on:
      upstream:
        condition: service_healthy
      prepare:
        condition: service_completed_successfully
    volumes:
      - demo_state:/shared
    healthcheck:
      test: ["CMD-SHELL", "test -r /shared/ready.txt"]
      interval: 5s
      timeout: 3s
      retries: 5

  # Cố tình đặt prepare trước upstream: dependency graph vẫn đúng.
  prepare:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        wget -q -O /dev/null http://upstream:8000/
        printf 'prepared\n' > /shared/ready.txt
        echo "prepare completed successfully"
    restart: "no"
    depends_on:
      upstream:
        condition: service_healthy
    volumes:
      - demo_state:/shared

  upstream:
    image: python:3.12-alpine
    command:
      - sh
      - -ec
      - |
        echo "upstream warming up..."
        sleep 8
        exec python -m http.server 8000 --bind 0.0.0.0
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"
      interval: 2s
      timeout: 3s
      retries: 15
      start_period: 4s

volumes:
  demo_state:
```

Giải thích các điểm quan trọng:

1. **Thứ tự ghi YAML cố ý là `app → prepare → upstream`**, ngược với quan hệ khởi động mong muốn.
2. `prepare.depends_on.upstream.condition: service_healthy` tạo cạnh `upstream → prepare`. Python server còn `sleep 8` nên có khoảng thời gian container đang running nhưng HTTP chưa ready.
3. `app` đợi cả `upstream` healthy và `prepare` hoàn thành thành công. Đây là các cạnh `upstream → app` và `prepare → app`.
4. `prepare` ghi marker vào named volume `demo_state`; `app` đọc cùng volume đó. Named volume được Docker quản lý và tồn tại qua `down` thông thường, khác lớp ghi tạm của container.
5. `restart: "no"` ở `prepare` ngăn Docker Engine tự lặp vô hạn job khi nó kết thúc. Nếu `prepare` exit khác `0`, service phụ thuộc điều kiện hoàn thành thành công chưa thể được khởi động theo đúng ý định.
6. `upstream` không khai báo `ports`. Các service cùng project dùng default network nên `prepare` có thể gọi `http://upstream:8000/` bằng tên service và **cổng container**, không cần publish cổng lên host.

**Phạm vi:** Các lệnh chỉ minh họa việc điều phối thứ tự, không thực hiện migration database thật. Phiên bản Docker Compose quá cũ có thể chưa hỗ trợ một số điều kiện trong `depends_on`; kiểm tra `docker compose version` trước lab.

### Bước 2 — Kiểm tra cấu hình hiệu lực

Từ thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p startup-dag-lab -f compose.yaml config --quiet
docker compose -p startup-dag-lab -f compose.yaml config
docker compose -p startup-dag-lab -f compose.yaml config --services
```

Xem cấu hình hiệu lực để xác nhận tên service, `depends_on.condition`, `healthcheck`, named volume và mạng. `config --services` chỉ liệt kê tên service trong mô hình; **không dùng thứ tự các dòng nó in ra để suy ra trình tự start**. `config --quiet` xác minh cấu hình được CLI chấp nhận, nhưng chưa chứng minh healthcheck và lệnh khởi tạo thành công trong runtime.

### Bước 3 — Dựng stack và quan sát

```bash
docker compose -p startup-dag-lab -f compose.yaml up -d
docker compose -p startup-dag-lab -f compose.yaml ps -a
docker compose -p startup-dag-lab -f compose.yaml logs --timestamps upstream prepare app
```

Kết quả mong đợi:

- `upstream` in `upstream warming up...`, chạy HTTP sau khoảng thời gian `sleep`, rồi healthcheck trở thành healthy.
- `prepare` sau đó gọi thành công `http://upstream:8000/`, ghi `ready.txt` và in `prepare completed successfully`, rồi **thoát với mã 0**.
- `app` được start sau các điều kiện, in `app sees initialization marker:` và `prepared`, rồi tiếp tục chạy `sleep 3600`. Healthcheck của app nhìn thấy marker.

Lệnh `docker compose ps` mặc định có thể không hiển thị một container one-shot đã exit. Dùng `ps -a` để xem cả `prepare` đã kết thúc. Dòng log có timestamp là bằng chứng hữu ích, nhưng không phải mọi bộ đệm log in liên service đều có thể dùng để chứng minh chính xác từng nano-giây; điều cần xác nhận là **điều kiện được đáp ứng trước khi service phía sau bắt đầu**.

### Bước 4 — Kiểm tra kết quả từ bên trong container

```bash
docker compose -p startup-dag-lab -f compose.yaml exec -T app \
  cat /shared/ready.txt

docker compose -p startup-dag-lab -f compose.yaml exec -T app \
  wget -q -O /dev/null http://upstream:8000/
```

Lệnh đầu dự kiến in `prepared`. Lệnh thứ hai kiểm tra kết nối HTTP giữa `app` và `upstream` qua service DNS của Compose. Kiểm tra này làm rõ: **startup order, filesystem marker và khả năng kết nối mạng là các điều kiện riêng**, dù chúng cùng góp phần tạo một ứng dụng hoạt động được.

### Bước 5 — Dọn lab không xóa nhầm dữ liệu

```bash
docker compose -p startup-dag-lab -f compose.yaml down
docker volume inspect startup-dag-lab_demo_state
```

Volume `startup-dag-lab_demo_state` thường vẫn tồn tại sau `down`; nó chứa marker từ lab. Vì vậy nếu dựng lại, marker cũ có thể đã có sẵn **trước khi `prepare` chạy lần mới**. Trong bài lab, `app` vẫn bị ràng buộc phải chờ `prepare` hoàn thành thành công, nhưng trong hệ thống thật, migration/seed job phải được thiết kế **idempotent** để không gây lỗi khi chạy lại hoặc gặp dữ liệu cũ.

Không dùng `down --volumes` để chữa lỗi điều phối. Lệnh đó có thể xóa named volume managed; chỉ dọn volume riêng của lab khi bạn chắc chắn không còn dữ liệu cần giữ và đã xác nhận đúng tên volume.

## 6. Thực tế thiết kế migration và bootstrap không tạo vòng

Một mô hình phổ biến là database cần sẵn sàng, migration chạy thành công, sau đó API/worker mới dùng schema mới:

```text
        ┌───────────────┐
        │ db (healthy)  │
        └──────┬────────┘
               ▼
        migration (exit 0)
             │       │
             ▼       ▼
            api    worker
             │
             ▼
            web
```

Ở mô hình này:

- `db` **không** phụ thuộc `migration`, vì `migration` cần kết nối tới `db` để thao tác.
- `migration` đợi `db` healthy, thực hiện công việc rồi kết thúc thành công.
- `api` và `worker` phụ thuộc việc migration hoàn thành, thay vì chờ lẫn nhau.
- `web` có thể đợi API theo điều kiện ứng dụng cần; nếu web có thể tải tĩnh và retry API, không nhất thiết phải chặn startup web đến lúc API healthy.

Ví dụ cấu hình rút gọn:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "demo-only"
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 12

  migration:
    image: postgres:16-alpine
    environment:
      PGPASSWORD: "demo-only"
    command:
      - sh
      - -ec
      - |
        psql -h db -U postgres -d postgres -v ON_ERROR_STOP=1 \
          -c 'CREATE TABLE IF NOT EXISTS lesson_marker (id integer primary key);'
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      migration:
        condition: service_completed_successfully

volumes:
  db_data:
```

Đây là **mẫu giảng dạy riêng** để hiểu thứ tự. Password công khai chỉ là placeholder học tập; không đưa mật khẩu thật vào YAML hay log. Production nên dùng secrets/secret store, công cụ migration có quản lý phiên bản/schema, lock tránh chạy song song và backup dữ liệu trước các thay đổi không tương thích. Nếu migration thất bại, đừng cho API tiếp tục với schema không được kiểm chứng chỉ bằng cách bỏ điều kiện `depends_on`.

Không nên dùng healthcheck PostgreSQL chỉ để kiểm tra tiến trình PID còn sống; lệnh `pg_isready` kiểm tra mức độ chấp nhận kết nối nhưng **không chứng minh schema đã migrate**. Bởi vậy migration là một job riêng có kết quả thành công, không phải một side effect ẩn trong startup của API.

## 7. Những quan hệ phụ thuộc khác và phạm vi áp dụng

### Quan hệ có thể phát sinh từ cách cấu hình tài nguyên

`depends_on` là cách rõ nhất để khai báo thứ tự, nhưng các tham chiếu đến tài nguyên/namespace của một service khác cũng có thể hình thành phụ thuộc trong mô hình Compose, tùy cơ chế và CLI:

- `network_mode: "service:<ten-service>"`: dùng chung network namespace của service khác.
- `ipc: "service:<ten-service>"` hoặc `pid: "service:<ten-service>"` khi được nền tảng hỗ trợ: chia sẻ namespace tương ứng.
- `volumes_from` và `links` là các cấu hình cũ/đặc thù có thể mang ràng buộc và tác động đến đồ thị.

Trước khi tự kết luận không có vòng, cần xem **cấu hình hiệu lực** từ tất cả tệp `-f`, không chỉ phần `depends_on` của một tệp. Tuy nhiên, không nên lạm dụng các cơ chế chia sẻ namespace hoặc `links` làm cách thay thế `depends_on` hiện đại. Chúng có tác động vận hành/bảo mật khác nhiều so với việc chỉ chờ healthcheck.

### `profiles` và service tùy chọn

Giả sử `debug-ui` chỉ chạy trong profile `debug`; nếu service `api` phụ thuộc bắt buộc vào `debug-ui` nhưng profile đó không được bật, Compose có thể coi mô hình đang chọn không hợp lệ vì dependency không có mặt. Do đó:

1. Các service cốt lõi không nên phụ thuộc một công cụ debug chỉ xuất hiện khi bật profile.
2. Rà soát DAG cho **từng tập profile** sẽ chạy trong dev, integration và CI.
3. Tùy phiên bản Compose, dạng dài có `required: false` (hỗ trợ ở các CLI mới hơn) để mô tả phụ thuộc không bắt buộc, nhưng nó không biến một kiến trúc có vòng thành thiết kế đúng.

`docker compose --profile debug config` có thể giúp xem mô hình đã chọn, còn `docker compose ... config --services` không tự chứng minh mọi profile đã được khởi động. Điều kiện `depends_on` chỉ áp dụng trong tập service thực sự tham gia lệnh triển khai.

### `--no-deps` có thể bỏ qua ràng buộc khi chạy một service

Ví dụ:

```bash
docker compose -p startup-dag-lab -f compose.yaml up -d --no-deps app
```

`--no-deps` được dùng khi người vận hành **có lý do xác thực rằng dependencies đã sẵn sàng và không cần được Compose khởi chạy/kiểm tra trong thao tác này**. Nó không phải công cụ chữa vòng phụ thuộc hay sửa một healthcheck không hoạt động. Khi lạm dụng, `app` có thể fail dù YAML có khai báo điều kiện đúng.

## 8. Từ khởi động đúng đến hệ thống chịu lỗi sau khi chạy

`depends_on` giải quyết một phần **thời điểm khởi động**, chứ không phải toàn bộ vòng đời của hệ thống phân tán. Sau khi tất cả service đã lên:

- Database có thể bị restart do lỗi hoặc do Docker Engine áp dụng restart policy.
- Một container được recreate và đổi IP; ứng dụng khác phải kết nối bằng service name, có retry/reconnect thay vì giữ IP cứng.
- Healthcheck có thể chuyển từ healthy sang unhealthy sau khi phụ thuộc đã start. Không mặc định Compose sẽ tự dừng toàn bộ các service phụ thuộc hoặc tự chạy lại thứ tự như lúc đầu.
- Hệ thống có thể có nhu cầu shutdown theo thứ tự ngược phụ thuộc; Compose thường dừng/gỡ các service phụ thuộc trước dependency khi thao tác quản lý project, nhưng ứng dụng vẫn cần xử lý SIGTERM, timeout shutdown và hoàn thành công việc dang dở.
- Worker đọc queue có thể khởi động trước khi API nhận request; đó có thể là thiết kế hợp lệ nếu queue đã sẵn sàng, không cần ép mọi service khởi động thành một hàng duy nhất.

### Retry và backoff tại lớp ứng dụng

Đối với kết nối database hoặc API, một chiến lược thường tốt hơn việc cố kéo dài `sleep 30` cố định:

```text
Lặp với giới hạn:
  thử DNS + kết nối/handshake tới dependency
  nếu thành công → tiếp tục
  nếu là lỗi có thể hồi phục → đợi tăng dần, thử lại
  nếu quá thời hạn hoặc lỗi không thể hồi phục → báo lỗi rõ ràng
```

Ví dụ minh họa một entrypoint dành cho môi trường thử nghiệm dùng Python standard library (không phải đoạn cần chạy trong lab Alpine):

```python
import socket
import time

target = ("db", 5432)
for attempt in range(1, 9):
    try:
        with socket.create_connection(target, timeout=2):
            print("TCP dependency reachable")
            break
    except OSError as exc:
        if attempt == 8:
            raise RuntimeError("Dependency not reachable") from exc
        time.sleep(min(2 ** (attempt - 1), 10))
```

Mẫu này chỉ thử **kết nối TCP**, không kiểm chứng credential, schema database hay transaction. Trong ứng dụng thật, dùng cơ chế kết nối của driver và retry cho đúng loại lỗi, có timeout, logging và kiểm soát tải tránh “thundering herd” khi nhiều replica cùng kết nối lại.

### Vì sao `sleep 10` không phải giải pháp đủ tốt?

`sleep` có thể hữu ích để mô phỏng chậm trong lab, nhưng độ trễ thực tế thay đổi theo máy, image, disk, việc khôi phục volume và khởi tạo dữ liệu. `sleep 10` chạy ổn trên laptop không bảo đảm ổn trên CI hoặc máy mới. Dùng healthcheck thật để điều phối giai đoạn đầu, và retry ứng dụng để chịu lỗi sau đó.

## 9. Quy trình điều tra và sửa cấu hình phụ thuộc

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh và xử lý |
| --- | --- | --- |
| Thêm service ở cuối YAML nhưng nó vẫn start trước | Thứ tự YAML không phải thứ tự khởi động | Thiết kế cạnh `depends_on` theo nhu cầu thực; không dựa vào dòng file. |
| Compose báo circular dependency | A phụ thuộc B và B phụ thuộc A, hoặc vòng dài qua nhiều service | Vẽ graph, tìm đường quay về đỉnh cũ, gỡ cạnh không cần hoặc tách bootstrap job. |
| API kết nối DB thất bại khi `up -d` | `service_started` chưa bảo đảm DB ready | Thêm DB healthcheck phù hợp và `condition: service_healthy`; bổ sung retry ứng dụng. |
| `api` đợi mãi một service đang chạy | Phụ thuộc yêu cầu `service_healthy` nhưng healthcheck không đạt | Xem `ps`, logs và healthcheck của dependency, thay vì tăng timeout vô hạn. |
| Chờ `service_completed_successfully` không kết thúc | Dependency là server chạy lâu hoặc job luôn lỗi | Biến dependency thành one-shot job có exit code rõ ràng; xem logs và sửa nguyên nhân fail. |
| Config hợp lệ nhưng profile CI không chạy được | Service phụ thuộc nằm sau profile chưa bật | Xem profile được chọn và tập service hiệu lực; không đặt dependency bắt buộc lên service tùy chọn. |
| Một service tự động restart nhưng peer không restart | `restart` của Engine khác `depends_on.restart` | Thiết kế reconnect ở ứng dụng; kiểm tra phiên bản Compose và thao tác explicit. |
| Sau `up --no-deps app`, app lỗi vì thiếu upstream | Lệnh cố tình bỏ dependency | Dựng dependency trước hoặc bỏ `--no-deps` khi không kiểm soát được readiness. |
| `db` healthy nhưng migration thất bại | DB nhận kết nối nhưng schema/permission/SQL có lỗi | Đọc logs migration, mã thoát và quyền; không coi DB healthy là migration thành công. |
| Recreate service khiến client giữ IP cũ | Runtime cache DNS/connection quá lâu | Dùng service name, TTL/retry/reconnect và chẩn đoán mạng từ đúng container. |
| Stack vẫn có lỗi sau khi đảo vị trí các khối YAML | Bản chất graph/healthcheck/runtime chưa thay đổi | So sánh cấu hình hiệu lực; sửa cạnh và logic readiness thay vì sửa thứ tự dòng. |

Các lệnh chẩn đoán thường dùng (thay `-p` và `-f` cho đúng project):

```bash
docker compose -p startup-dag-lab -f compose.yaml config --quiet
docker compose -p startup-dag-lab -f compose.yaml config
docker compose -p startup-dag-lab -f compose.yaml ps -a
docker compose -p startup-dag-lab -f compose.yaml logs --timestamps upstream prepare app
```

Khi cần đọc tình trạng chi tiết của healthcheck, lấy container ID thực từ:

```bash
docker compose -p startup-dag-lab -f compose.yaml ps -q upstream
```

Rồi thay vào:

```bash
docker inspect CONTAINER_ID --format '{{json .State.Health}}'
```

`CONTAINER_ID` là placeholder. Kiểm tra này trả trạng thái và các lần thực thi healthcheck do Docker Engine lưu; **nội dung healthcheck/log có thể chứa thông tin nhạy cảm** tùy thiết kế ứng dụng. Không sao chép nguyên output chứa secrets vào log CI hoặc ticket công khai.

## 10. Checklist thiết kế DAG cho dev và CI

1. **Liệt kê service và điều kiện thực:** ghi rõ service nào cần bên nào **đã start**, **healthy** hoặc **hoàn thành job**. Không tạo `depends_on` chỉ vì một service có gọi API của service khác trong runtime.
2. **Vẽ DAG trước khi viết YAML:** tìm các vòng A→B→…→A và các quan hệ thừa. Mỗi cạnh nên có lý do nghiệp vụ/khởi tạo rõ ràng.
3. **Thiết kế healthcheck đúng vai trò:** kiểm tra có ý nghĩa hơn `pgrep`, nhưng không buộc healthcheck phụ thuộc chéo tạo bế tắc.
4. **Tách job một lần:** migration, seed, tạo schema hoặc bootstrap nên có exit code rõ ràng, idempotent và có quyền/secrets phù hợp; service phía sau dùng `service_completed_successfully` khi cần.
5. **Không nhầm thứ tự khởi động với độ bền runtime:** ứng dụng cần retry, DNS theo tên service, reconnect sau network failure và timeout có giới hạn.
6. **Xem cấu hình hiệu lực:** chạy `docker compose config --quiet` và đọc `depends_on` sau khi merge các tệp `-f`/profiles; không chỉ kiểm tra một file YAML.
7. **Kiểm thử trên môi trường sạch:** dựng project name riêng, volume riêng và các file config/secrets test phù hợp; không phụ thuộc container còn sót từ lần trước.
8. **Quan sát one-shot job:** kiểm tra `ps -a`, exit code và logs; đừng coi một job đã thoát `0` là container “crashed”.
9. **Giới hạn ảnh hưởng khi triển khai:** khi recreate một service, xem dependencies và shutdown; giữ named volumes và backup dữ liệu database.
10. **Ghi nhận kết quả:** log thứ tự trạng thái, healthcheck và kết quả smoke test; STEP khởi động không kết thúc chỉ vì `up -d` trả mã `0`.

Một cách tổ chức công việc CI cơ bản:

```text
CI job
  ├─ docker compose config --quiet
  ├─ docker compose up -d
  ├─ docker compose ps -a
  ├─ smoke test API → DB / HTTP endpoint
  ├─ collect logs khi lỗi
  └─ docker compose down (giữ volume nếu còn dữ liệu cần kiểm tra)
```

Để bảo đảm khả năng tái tạo, dùng image tag/digest được chọn, nguồn biến môi trường ổn định, tên project cô lập cho mỗi job và dữ liệu test được khởi tạo có kiểm soát. Các thao tác `down --volumes`, xóa database hoặc prune toàn daemon không phải bước “sửa thứ tự” an toàn.

## 11. Câu hỏi tự kiểm tra

**Câu hỏi 1:** `web` được ghi đầu tiên, `db` ghi cuối cùng trong YAML nhưng không có `depends_on`. Compose có bảo đảm `web` start đầu tiên không? **Không.** Thứ tự các khối YAML không phải cơ chế điều phối startup; cần khai báo quan hệ thực sự nếu có.

**Câu hỏi 2:** `api` có `depends_on: [db]` nhưng đôi khi báo `connection refused` lúc khởi động. Tại sao? **Vì dạng ngắn chỉ ràng buộc giai đoạn start, không đảm bảo PostgreSQL đã sẵn sàng.** Dùng healthcheck thích hợp/`service_healthy` và retry trong API.

**Câu hỏi 3:** `api` phụ thuộc `worker`, còn `worker` phụ thuộc `api`. Đảo chỗ hai service trong tệp có sửa được không? **Không.** Phải phá vòng bằng cách bỏ ràng buộc khởi động không cần, cho phép kết nối lại hoặc tách bước khởi tạo ra một service/job thứ ba.

**Câu hỏi 4:** Migration là job chạy xong rồi exit `0`. Service API nên dùng điều kiện nào để chờ migration hoàn thành? **`service_completed_successfully`.** `service_started` không chứng minh migration hoàn tất và `service_healthy` thường không phù hợp cho một job ngắn chỉ chạy rồi kết thúc.

**Câu hỏi 5:** Database từng healthy rồi bị restart sau khi API đã khởi động. `depends_on.condition: service_healthy` có tự duy trì kết nối DB cho API không? **Không.** API phải có retry/reconnect; `depends_on` không phải bộ giám sát và phục hồi phụ thuộc liên tục.

**Câu hỏi 6:** Một healthcheck của API chỉ trả healthy khi worker healthy; worker lại có `depends_on.api.condition: service_healthy`. Đây có thể là vấn đề gì? **Vòng chờ readiness**, kể cả khi phần `depends_on` trong YAML không hiện ra hai cạnh đối xứng. Nên sửa healthcheck và quan hệ khởi động theo trách nhiệm thật của mỗi service.

**Kết luận:** Thứ tự trình bày trong `compose.yaml` chỉ giúp con người đọc cấu hình; **đồ thị phụ thuộc mới quyết định những ràng buộc khởi động**. Giữ đồ thị không có chu trình, dùng `service_started`, `service_healthy` hoặc `service_completed_successfully` theo đúng nhu cầu, và tách những công việc một lần ra khỏi các server sống lâu. Sau startup, ứng dụng vẫn cần chịu lỗi mạng, retry và phục hồi kết nối. Đó là cách thiết kế stack Docker Compose nhiều container có thể tái tạo, dễ kiểm thử và ít sự cố hơn.
