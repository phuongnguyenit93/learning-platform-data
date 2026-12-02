# Phân biệt scale thủ công với autoscaling và tự phục hồi đa máy

Khi một ứng dụng Docker Compose bị quá tải, người vận hành có thể chạy `docker compose up -d --scale api=3` để tăng từ một lên ba container của service `api`. Đây là **scale thủ công**: người hoặc một hệ thống bên ngoài đưa ra số lượng replica cần chạy. Nó **không đồng nghĩa autoscaling**, tức cơ chế tự theo dõi tải rồi thay đổi số replica theo một chính sách; và càng **không đồng nghĩa tự phục hồi đa máy**, tức hệ điều phối có thể phát hiện một máy bị lỗi rồi bố trí workload lên những máy còn đủ năng lực.

Một nhầm lẫn phổ biến khác là: “Tôi đặt `restart: always` và `healthcheck` nên Compose sẽ tự tăng replica, thay container unhealthy và chuyển container sang máy khác khi host chết”. Ba kết luận này đều không đúng với mô hình **`docker compose up` trên một Docker Engine độc lập**. Restart policy thường chỉ hỗ trợ khởi động lại container trên **daemon hiện tại** khi tiến trình thoát theo điều kiện chính sách; healthcheck cung cấp **tín hiệu trạng thái**, không tự biến Compose thành bộ điều phối cluster.

Bài thuộc chương **Quy mô và tài nguyên** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là dùng Compose khai báo và vận hành ứng dụng nhiều container có service, network, volume, biến môi trường và healthcheck, đồng thời biết giới hạn thực tế của phép scale trong stack phát triển/kiểm thử tích hợp có thể tái tạo. Sau bài này, bạn sẽ phân biệt được **số replica mong muốn**, **restart cùng host**, **autoscaling theo metrics**, **tự phục hồi theo trạng thái mong muốn** và **di chuyển workload giữa các máy**, rồi chọn công cụ phù hợp thay vì gán cho Compose những chức năng nó không có.

> **Phạm vi:** Những lệnh trong bài dùng Docker Compose V2, Docker Engine Linux containers và project lab riêng. Các chính sách restart, giới hạn tài nguyên và cách Docker Engine báo trạng thái có thể khác theo phiên bản/nền tảng. Đây là bài hướng dẫn; chưa có thao tác Docker runtime nào được thực hiện trong quá trình soạn STEP 4.

## 1. Năm khái niệm cần tách riêng

```text
              Nhu cầu tăng/giảm tải
                       │
       ┌───────────────┴───────────────────┐
       ▼                                   ▼
 Người vận hành chọn N             Controller đo metrics
       │                                   │
       ▼                                   ▼
 docker compose --scale=N          Autoscaling quyết định N
       │                                   │
       ▼                                   ▼
 N container trên daemon             N workload theo chính sách
 Compose đang kết nối                của một orchestrator

       Khi một tiến trình lỗi          Khi một NODE bị mất
                 │                             │
                 ▼                             ▼
        restart policy Docker           Cluster scheduler và
        trên cùng daemon/host            reconciliation đa node
```

| Khái niệm | Tín hiệu đầu vào | Hành động | Compose standalone có tự làm không? |
| --- | --- | --- | --- |
| **Scale thủ công** | Người/CI chọn `N` | Tăng/giảm số container của một service | **Có**, bằng `docker compose up --scale service=N`. |
| **Giới hạn tài nguyên** | `cpus`, `mem_limit`, `pids_limit` | Giới hạn tài nguyên mỗi container | Có, trong phạm vi engine/nền tảng hỗ trợ; **không** đổi `N`. |
| **Restart khi tiến trình thoát** | Container exit và `restart` policy | Khởi động lại container cùng daemon | Docker Engine hỗ trợ theo policy, không phải chức năng đa máy. |
| **Autoscaling** | CPU, memory, queue length, latency, RPS… | Controller tự tính số replica cần chạy | **Không có vòng điều khiển autoscale tích hợp** trong `docker compose up`. |
| **Tự phục hồi đa máy** | Task/node mất, sai trạng thái mong muốn | Scheduler tạo task/workload thay thế ở node còn sống | **Không** với một Docker Engine độc lập và Compose local. |

Đừng gộp **high availability (HA)** với **scale**. Ba replica trên **cùng một host** vẫn cùng chịu rủi ro mất host, nguồn điện, ổ đĩa hoặc Docker daemon. Ba replica trên nhiều host có thể giảm rủi ro một host, nhưng còn cần ingress/load balancing, dữ liệu bền vững, quorum, readiness và cơ chế phát hiện lỗi.

### Một ví dụ với tải tăng đột ngột

Giả sử service API đang có một replica:

- Người vận hành thấy CPU cao và gõ `--scale api=3`: **manual scaling**, dù lý do đến từ metrics.
- Một script do team tự viết cứ 30 giây đọc metrics rồi gọi `docker compose up --scale ...`: **một hệ điều khiển bên ngoài do team tự xây**, không phải tính năng autoscaling có sẵn của Compose. Script vẫn bị giới hạn vào daemon mà Compose điều khiển.
- Kubernetes HPA có metrics pipeline và policy để điều chỉnh số pod của Deployment: đây là **autoscaling** khi đã được cấu hình.
- Docker Swarm hoặc Kubernetes bố trí lại task/pod khi node hỏng trong cluster phù hợp: đây là **khôi phục workload đa node**, nhưng không bảo đảm tức thì, không tự chuyển dữ liệu cục bộ và không đồng nghĩa tự tăng số replica theo tải.

## 2. `docker compose up --scale` thực sự làm gì?

Với một service tên `api`, cú pháp chính:

```bash
docker compose -p scale-manual-lab -f compose.yaml up -d --scale api=3 api
```

Ý nghĩa: Compose đối chiếu project và cấu hình hiệu lực, rồi cố duy trì **ba container của service `api` trên Docker daemon mà CLI đang kết nối**. Nếu trước đó có một container, lệnh có thể tạo thêm hai; nếu đang có năm, giảm xuống ba sẽ yêu cầu loại bỏ hai container thừa theo hành vi Compose. Đây là một quyết định **tại thời điểm chạy lệnh**, không phải policy tự đo tải CPU để tăng/giảm tiếp về sau.

Lệnh cũng có thể chỉ định nhiều service:

```bash
docker compose -p scale-manual-lab -f compose.yaml up -d \
  --scale api=3 --scale worker=2
```

Đoạn này chỉ là **ví dụ cú pháp**, yêu cầu tệp Compose thật có cả `api` và `worker`. Không chạy nguyên lệnh khi project chỉ định nghĩa một service; trong lab chính bên dưới chúng ta chỉ scale `api`.

### Khác biệt giữa `--scale` và `deploy.replicas`

Compose Specification cũng mô tả trường `deploy.replicas`:

```yaml
services:
  api:
    image: example/api:1.0
    deploy:
      replicas: 3
```

Trường `deploy` biểu diễn mong muốn triển khai ở mức mô hình và được hiện thực tùy nền tảng/Compose CLI. Với Docker Compose V2 có hỗ trợ replicas, nó có thể ảnh hưởng số container khi `up`; cờ `--scale` tường minh của lệnh có quyền ưu tiên trong lần thao tác tương ứng. **Không** suy rằng chỉ cần `deploy.replicas: 3` là bạn đã có Swarm, Kubernetes scheduler, multi-node HA hoặc autoscaling.

Đối với bài lab kiểm chứng **scale thủ công**, dùng `--scale` để thấy rõ người vận hành chọn số lượng. Khi làm production, kiểm tra hỗ trợ `deploy` trên đúng backend và dùng mô hình vận hành phù hợp với nền tảng, thay vì trộn lẫn ý nghĩa của `docker compose up` và `docker stack deploy`.

### Vì sao có service scale được, service khác không?

Một replica của API thường là một tiến trình phục vụ request tương đối độc lập. Ba replica cùng image, command, environment có thể cùng lắng nghe **cổng 8000 bên trong mỗi container** vì mỗi container có network namespace riêng.

Ngược lại, hai khai báo dưới đây dễ ngăn scale:

```yaml
# PHẢN VÍ DỤ: container_name cố định cản trở scale > 1.
services:
  api:
    image: example/api:1.0
    container_name: one-fixed-api
```

```yaml
# PHẢN VÍ DỤ: nhiều replica tranh một host IP/protocol/port.
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18080:8000"
```

`container_name` cố định khiến Compose không thể tạo nhiều container cùng tên service bằng cách scale như thông thường. Host port cố định `127.0.0.1:18080` cũng không thể đồng thời được bind bởi nhiều container trên cùng IP/protocol/port.

**Thiết kế dễ scale hơn:** Để Compose tự đặt tên container, cho backend nghe cổng **nội bộ**, không publish một host port cố định ở mỗi replica; nếu cần một địa chỉ client, đặt gateway/reverse proxy ở phía trước với cơ chế discovery/load balancing phù hợp. `expose` không bắt buộc để các service cùng network kết nối tới cổng container; Docker network và tiến trình lắng nghe mới là điều kiện chính.

## 3. Ba replica không tự mang lại cân bằng tải đúng

Giả sử `api` có ba container, cùng đăng ký tên service trên một network Compose:

```text
Client ngoài Docker
        │
        ▼
gateway :80 (một cổng host)
        │   service DNS / upstream discovery
        ├────────► api-1 :8000
        ├────────► api-2 :8000
        └────────► api-3 :8000
                       │
                 database / queue
```

Docker networking có service-name DNS; khi nhiều replica thuộc cùng service, truy vấn tên `api` có thể trả nhiều địa chỉ container. Tuy nhiên, **có nhiều địa chỉ DNS không có nghĩa mọi HTTP client/proxy sẽ chia traffic đều, loại endpoint unhealthy hoặc tự cập nhật IP đúng lúc**. Cách client cache DNS, giữ keep-alive connection, thời điểm resolve và thuật toán chọn upstream đều ảnh hưởng kết quả.

Ví dụ một Nginx cấu hình `proxy_pass http://api:8000;` theo cách resolve tĩnh có thể giữ một địa chỉ upstream trong suốt vòng đời cấu hình. Sau khi container API được recreate và IP thay đổi, gateway có thể trả `502` dù ba container mới đều healthy. Muốn hỗ trợ scale/recreate liên tục phải thiết kế **dynamic upstream resolution/service discovery** hoặc reload/đổi cấu hình proxy theo nền tảng được chọn, không suy ra load balancing chỉ vì tên DNS giống nhau.

### Điều kiện để ứng dụng thực sự có thể nhân bản

| Chủ đề | Một replica | Nhiều replica và rủi ro |
| --- | --- | --- |
| Session | Có thể giữ session trong RAM | Request tới replica khác mất session; dùng session store chung hoặc token phù hợp. |
| File upload | Có thể lưu trong container | Replica khác không thấy file; dùng object storage/shared storage có thiết kế đúng. |
| Cache | Cache trong RAM tiến trình | Mỗi replica có cache riêng; cần xử lý consistency/invalidation. |
| Cron/job định kỳ | Một tiến trình chạy một lần | Nhân bản thành ba có thể chạy job **ba lần**; tách job hoặc dùng lock/leader election. |
| Worker queue | Một worker consume job | Nhiều worker cần queue/ack/idempotency để tránh xử lý trùng. |
| DB connection | Một pool | N pool có thể vượt `max_connections`; tính tổng và giới hạn từng pool. |
| Tài nguyên CPU/RAM | Một container | N container cùng tranh host; tăng replica không tạo thêm CPU/RAM vật lý. |

Không scale một database stateful bằng `--scale db=3` rồi nghĩ đó là cụm PostgreSQL có replication. Ba process PostgreSQL độc lập không tự chia sẻ leader, WAL, dữ liệu và failover an toàn. Database HA cần mô hình chuyên dụng và volume/replication/quorum, thường không phù hợp với một thao tác scale đơn giản.

## 4. Tài nguyên mỗi container khác với quyết định autoscale

Một service Compose có thể khai báo giới hạn:

```yaml
services:
  api:
    image: python:3.12-alpine
    cpus: "0.50"
    mem_limit: 256m
    pids_limit: 128
```

Các giá trị được hiểu **trên từng container** nếu Docker Engine và nền tảng hỗ trợ:

- `cpus: "0.50"` đặt giới hạn thời lượng CPU tương đương khoảng nửa core khi có tải và điều kiện scheduler tương ứng; không đặt trước/chỉ định độc quyền một nửa core vật lý.
- `mem_limit: 256m` đặt trần bộ nhớ cho container; vượt giới hạn có thể gây OOM kill. Không phải **256 MiB luôn được cấp sẵn** cho mỗi container.
- `pids_limit: 128` giới hạn số PID/task trong namespace theo cơ chế kernel; hữu ích để tránh một process tự sinh quá nhiều child processes, nhưng phải phù hợp đặc tính ứng dụng.

Nếu có **ba replica**, tổng khả năng tiêu thụ theo các giới hạn có thể lên tới khoảng **3 × 0,5 = 1,5 CPU** và **3 × 256 MiB = 768 MiB** (không tính toàn bộ overhead của image, network, daemon và các service khác). Đây là phép tính **trần/nhu cầu có thể xảy ra**, không phải CPU/RAM được Docker tự tạo thêm.

```text
Một host có tài nguyên hữu hạn
          CPU/RAM
            │
    ┌───────┼────────┐
    ▼       ▼        ▼
  api-1   api-2    api-3
  0.5CPU  0.5CPU   0.5CPU  (limit/replica)
  256m    256m     256m    (limit/replica)
```

Các giới hạn **không phải autoscaling threshold**. Khi API có CPU usage 90%, Compose không tự tăng từ ba lên bốn container. Nếu cả ba cùng bị memory pressure, host có thể rơi vào swap/thrashing/OOM và hệ thống còn chậm hơn sau khi tăng replica.

### Kiểm tra giới hạn và mức dùng thực tế

```bash
docker compose -p scale-manual-lab -f compose.yaml ps -a
docker stats
```

`docker stats` quan sát CPU/memory/network/I/O hiện tại của các container Docker được daemon cung cấp; có thể có cả container **không thuộc project lab**. Không dùng kết quả một thời điểm làm bằng chứng đủ để định kích thước production. Trên Docker Desktop, CPU/RAM của VM chứa Docker cũng là giới hạn quan trọng.

Khi cần xác minh resource limit cụ thể, lấy container ID từ `docker compose ps -q api` rồi dùng `docker inspect`. Một số thuộc tính resource và cách enforcement khác nhau theo kernel/cgroup/Engine; kiểm chứng từ container thật thay vì chỉ đọc YAML.

## 5. Restart policy và healthcheck không phải bộ điều phối tự phục hồi

### `restart: on-failure` phản ứng với tiến trình thoát lỗi

Ví dụ:

```yaml
services:
  api:
    image: python:3.12-alpine
    restart: "on-failure:3"
```

Khi **tiến trình chính** của container thoát với mã lỗi khác 0 vì ứng dụng crash, Docker Engine có thể restart container theo policy, tối đa số lần thử được cấu hình. Tình huống này khác với người vận hành chủ động chạy `docker compose stop`: thao tác dừng có chủ đích thường làm Docker tạm bỏ qua restart policy cho đến khi container/daemon được khởi động lại theo quy tắc của Engine.

Các policy phổ biến:

| Policy | Ý nghĩa chính | Không bảo đảm |
| --- | --- | --- |
| `"no"` | Không tự restart theo policy | Không tự phục hồi process crash. |
| `always` | Cố gắng restart theo quy tắc Engine khi container dừng, trừ các trường hợp dừng thủ công có hành vi đặc biệt | Không chuyển container sang host khác. |
| `unless-stopped` | Tương tự `always`, nhưng tôn trọng trạng thái dừng thủ công qua daemon restart theo quy tắc policy | Không thay thế health-aware cluster scheduler. |
| `"on-failure:3"` | Restart khi PID 1 exit nonzero, với giới hạn số lần | Không restart chỉ vì healthcheck `unhealthy`. |

Các policy thuộc **cơ chế restart của Docker Engine trên daemon hiện tại**. Nếu cả host bị mất điện hoặc máy không thể khởi động, không có Docker Compose standalone nào tự di chuyển workload của host đó sang máy khác.

### `healthcheck` phát tín hiệu trạng thái, không tự đổi số replica

Một healthcheck có thể chạy:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
  interval: 5s
  timeout: 3s
  retries: 3
```

Khi endpoint trả HTTP 503, container có thể chuyển sang `unhealthy` nhưng **tiến trình vẫn chạy**. Trong `docker compose up` trên Docker Engine standalone, **Engine không mặc định restart một container chỉ do healthcheck unhealthy**, và Compose không liên tục reconcile bằng cách thay nó hoặc scale thêm replica. Cơ chế giám sát bên ngoài có thể đọc health status và quyết định hành động, nhưng đó là tính năng bổ sung mà bạn phải thiết kế.

Nếu app chết hẳn và PID 1 exit nonzero, restart policy có thể hoạt động. Nếu app deadlock nhưng vẫn còn PID 1 và healthcheck fail, policy `on-failure` không được kích hoạt chỉ bởi nhãn `unhealthy`.

### Tự phục hồi không đồng nghĩa dữ liệu luôn nhất quán

Ngay cả khi một container tự restart thành công, application state trong RAM bị mất, request đang xử lý có thể gián đoạn, queue job có thể được nhận lại và connection pool cần reconnect. Khả năng phục hồi đúng đòi hỏi **readiness, retry có giới hạn, idempotency, queue ack, transaction và graceful shutdown**. Restart policy chỉ là một mảnh nhỏ.

## 6. Phòng lab: scale ba API replica trên một daemon

Lab chỉ dùng **một file `compose.yaml`** và image `python:3.12-alpine`, không cần build image riêng, không dùng database, không publish host port và không có volume cần bảo vệ. Service `api` cung cấp ba nhóm endpoint:

- `GET /id`: trả hostname của container để nhận diện replica.
- `GET /health`: trả HTTP 200 khi bình thường; có thể được đặt thành 503 để mô phỏng `unhealthy`.
- `POST /debug/unhealthy`, `POST /debug/healthy` và `POST /debug/crash`: **chỉ dành cho lab** để tạo tình huống healthcheck thất bại hoặc PID 1 thoát lỗi.

Service `probe` là client Python one-off cùng network, thuộc profile `tools`; bạn có thể gọi nó trực tiếp bằng `docker compose run --rm -T probe` mà không bật toàn bộ profile. **Không giữ các endpoint debug/crash trong production.** Trên Docker context có người dùng khác hoặc dữ liệu thật, không thực hiện thử nghiệm crash.

### Bước 1 — Tạo `compose.yaml`

Trong một thư mục mới, lưu:

```yaml
services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import json
        import os
        import socket
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        healthy = True

        class Handler(BaseHTTPRequestHandler):
            def respond(self, status, payload):
                data = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/id":
                    self.respond(200, {"container": socket.gethostname()})
                elif self.path == "/health":
                    self.respond(
                        200 if healthy else 503,
                        {"healthy": healthy, "container": socket.gethostname()},
                    )
                else:
                    self.respond(404, {"error": "not_found"})

            def do_POST(self):
                global healthy
                if self.path == "/debug/unhealthy":
                    healthy = False
                    self.respond(200, {"healthy": False})
                elif self.path == "/debug/healthy":
                    healthy = True
                    self.respond(200, {"healthy": True})
                elif self.path == "/debug/crash":
                    self.respond(202, {"status": "crashing"})
                    print("intentional nonzero exit", flush=True)
                    os._exit(17)
                else:
                    self.respond(404, {"error": "not_found"})

        print("API started; hostname=" + socket.gethostname(), flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    restart: "on-failure:3"
    cpus: "0.50"
    mem_limit: 256m
    pids_limit: 128
    networks:
      - lab_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 4s

  probe:
    image: python:3.12-alpine
    profiles: ["tools"]
    command: ["python", "-c", "print('probe ready')"]
    networks:
      - lab_net

networks:
  lab_net: {}
```

**Vì sao ví dụ này có thể scale:**

1. `api` không có `container_name` cố định.
2. Mỗi container đều nghe `0.0.0.0:8000` **bên trong namespace riêng**, không publish một host port chung.
3. Các replica dùng cùng image và cấu hình, nhưng hostname/container ID khác nhau. Biến `healthy` chỉ nằm trong RAM của **từng process**, nên có thể làm một replica unhealthy mà không thay các replica khác.
4. `restart: "on-failure:3"` minh họa restart khi tiến trình chính cố ý `exit 17`; không phải bộ autoscaler.
5. Resource limits áp dụng cho mỗi instance theo hỗ trợ của Engine. Không có `deploy.replicas`, vì người học sẽ quyết định số replica bằng CLI.
6. `probe` dùng network cùng `api` và gọi bằng service name; không có host port hay credential nhạy cảm.

Các path `/debug/*` làm thay đổi trạng thái ứng dụng hoặc kết thúc process, **không được publish/đưa vào hệ thống thật**. Trên lab, chỉ những container cùng network `lab_net` mới được thiết kế để sử dụng chúng; đây vẫn không phải phân quyền có xác thực.

### Bước 2 — Kiểm tra cấu hình hiệu lực và bắt đầu với một replica

Từ thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p scale-manual-lab -f compose.yaml config --quiet
docker compose -p scale-manual-lab -f compose.yaml up -d api
docker compose -p scale-manual-lab -f compose.yaml ps -a
```

Trước khi chạy, xác nhận Docker context đúng là môi trường thực hành, không phải daemon production/shared chứa workload quan trọng. Kỳ vọng chỉ có một container `api` được tạo và sau vài chu kỳ healthcheck chuyển `healthy`. `probe` chưa chạy vì có profile `tools` và ta chưa target nó.

Kiểm tra kết nối từ một container client mới:

```bash
docker compose -p scale-manual-lab -f compose.yaml run --rm -T --no-deps probe \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://api:8000/id", timeout=3).read().decode())'
```

Kỳ vọng là JSON dạng:

```json
{"container": "some-container-hostname"}
```

`--no-deps` ở đây chỉ nhằm chứng minh client **không yêu cầu Compose tự start dependency**; `api` đã được dựng ở bước trước. Nó không là biện pháp làm tăng mức cô lập network hay bỏ qua healthcheck của API.

### Bước 3 — Scale thủ công từ một lên ba replica

```bash
docker compose -p scale-manual-lab -f compose.yaml \
  up -d --scale api=3 api

docker compose -p scale-manual-lab -f compose.yaml ps -a
docker compose -p scale-manual-lab -f compose.yaml ps -q api
```

Kỳ vọng có **ba container `api`** trong cùng project trên cùng Docker Engine. Thời điểm mỗi replica chuyển `healthy` có thể khác nhau. Lệnh `ps -q api` giúp kiểm tra có ba container ID, không nên chỉ nhìn số dòng in ra của `docker compose config --services` (nó liệt kê service definition, không liệt kê replica).

Quan sát từng replica qua `exec --index` của Docker Compose V2:

```bash
docker compose -p scale-manual-lab -f compose.yaml exec -T --index 1 api \
  python -c 'import socket; print(socket.gethostname())'

docker compose -p scale-manual-lab -f compose.yaml exec -T --index 2 api \
  python -c 'import socket; print(socket.gethostname())'

docker compose -p scale-manual-lab -f compose.yaml exec -T --index 3 api \
  python -c 'import socket; print(socket.gethostname())'
```

Kết quả phải là **các hostname khác nhau**, vì đó là ba container riêng. Nếu một index chưa sẵn sàng hoặc Compose CLI cũ không có tùy chọn tương ứng, kiểm tra `docker compose ps -a` và nâng/điều chỉnh CLI thay vì kết luận scale thất bại.

### Bước 4 — Quan sát service DNS và truy cập từng replica

Chạy client `probe` sau khi ba replica đang hoạt động:

```bash
docker compose -p scale-manual-lab -f compose.yaml run --rm -T --no-deps probe \
  python -c 'import socket,urllib.request; ips=sorted({x[4][0] for x in socket.getaddrinfo("api",8000,type=socket.SOCK_STREAM)}); print("addresses:",ips); [print(ip,urllib.request.urlopen("http://"+ip+":8000/id",timeout=3).read().decode().strip()) for ip in ips]'
```

Trong mạng Compose thông thường, DNS của tên `api` có thể trả nhiều địa chỉ gắn với các replica. Nếu truy vấn trả một tập con vì thời điểm/caching/implementation, vẫn cần dùng `ps` và inspect container/network để khẳng định số replica; **đừng dựa vào việc một câu lệnh DNS luôn trả đúng ba record**.

Đoạn code gọi trực tiếp IP **chỉ để chẩn đoán** và minh họa mỗi IP có hostname riêng. Trong ứng dụng thật không lưu hard-code địa chỉ container vì chúng có thể đổi khi recreate. Hãy dùng service discovery và HTTP client/load balancer có thể cập nhật upstream.

### Bước 5 — Tăng tải không làm Compose tự scale

Bạn có thể chạy thêm nhiều request đọc `/id` từ client:

```bash
docker compose -p scale-manual-lab -f compose.yaml run --rm -T --no-deps probe \
  python -c 'import urllib.request; [urllib.request.urlopen("http://api:8000/id", timeout=3).read() for _ in range(20)]; print("20 requests sent")'

docker compose -p scale-manual-lab -f compose.yaml ps -q api
```

Kỳ vọng số container vẫn là **ba**, không tự tăng lên bốn hay năm. Đây **không phải benchmark tải**: 20 request rất nhẹ, có thể cùng đi vào một replica do DNS/connection; nó chỉ minh họa rằng lệnh gửi request **không kích hoạt cơ chế autoscaling trong Compose**. Muốn phân tích capacity cần công cụ load test và đo latency/CPU/RPS, không suy từ ví dụ này rằng ứng dụng chịu được một mức tải cụ thể.

## 7. Phòng lab: unhealthy không đồng nghĩa crash, crash không đồng nghĩa multi-node

### Bước 1 — Cố tình làm một replica `unhealthy`

Nhắm chính xác **replica thứ hai** bằng `exec --index 2`:

```bash
docker compose -p scale-manual-lab -f compose.yaml exec -T --index 2 api \
  python -c 'import urllib.request; u="http://127.0.0.1:8000/debug/unhealthy"; print(urllib.request.urlopen(urllib.request.Request(u,data=b""),timeout=3).status)'

docker compose -p scale-manual-lab -f compose.yaml ps -a
```

Sau đủ số lần healthcheck thất bại, một replica có thể báo `unhealthy` nhưng container của nó **vẫn running**, vì Python process chưa thoát. Hai replica còn lại vẫn có thể healthy. **Docker Engine không tự restart container chỉ vì healthcheck trả unhealthy**, và Docker Compose local không tự tạo replica mới để thay thế như một orchestrator có bộ điều khiển health-aware.

Đừng kết luận ngay khi vừa gửi request mà `ps` vẫn báo `healthy`: Docker cần chạy healthcheck theo `interval`, `timeout` và `retries`. Có thể xem logs healthcheck bằng `docker inspect` trên đúng container ID.

Khôi phục trạng thái của replica thứ hai:

```bash
docker compose -p scale-manual-lab -f compose.yaml exec -T --index 2 api \
  python -c 'import urllib.request; u="http://127.0.0.1:8000/debug/healthy"; print(urllib.request.urlopen(urllib.request.Request(u,data=b""),timeout=3).status)'

docker compose -p scale-manual-lab -f compose.yaml ps -a
```

Sau chu kỳ healthcheck thành công, replica có thể trở lại `healthy` mà **không hề được recreate hoặc di chuyển sang host khác**.

### Bước 2 — Cố tình làm PID 1 thoát lỗi

Chỉ thực hiện trong **project lab disposable**. Endpoint `/debug/crash` gọi `os._exit(17)`, làm tiến trình Python chính thoát với mã khác 0:

```bash
docker compose -p scale-manual-lab -f compose.yaml exec -T --index 2 api \
  python -c 'import urllib.request; u="http://127.0.0.1:8000/debug/crash"; urllib.request.urlopen(urllib.request.Request(u,data=b""),timeout=3).read()'
```

**Lệnh `exec` có thể trả lỗi hoặc bị ngắt** khi container/process bị kết thúc; đó là tác động được cố tình tạo trong lab, không phải bằng chứng HTTP endpoint hoạt động sai. Chờ Docker Engine xử lý restart policy rồi quan sát:

```bash
docker compose -p scale-manual-lab -f compose.yaml ps -a
docker compose -p scale-manual-lab -f compose.yaml logs --tail=60 api
```

Với `restart: "on-failure:3"`, khi PID 1 thoát lỗi và đủ điều kiện policy, Docker Engine thường restart **chính container đó trên cùng daemon**, không tạo replica trên máy khác. Trong logs của một replica có thể thấy `intentional nonzero exit` và `API started; hostname=...` sau lần start lại. Bạn có thể xem `RestartCount` của container bằng Docker inspect:

```bash
docker compose -p scale-manual-lab -f compose.yaml ps -q api
docker inspect CONTAINER_ID --format 'restarts={{.RestartCount}} status={{.State.Status}}'
```

Thay `CONTAINER_ID` bằng ID của replica đã crash; `ps -q api` trả nhiều ID nên cần chọn đúng qua `ps -a` và tên/label container. Không dùng `docker kill` trên production để thử policy, và không suy rằng thao tác dừng thủ công luôn kích hoạt cùng chính sách restart như crash tự nhiên.

**Bài học:** restart cùng host có thể phục hồi PID 1, nhưng không tăng số replica ngoài mục tiêu `3`, không bảo đảm healthcheck luôn xanh, không thay thế readiness ứng dụng và không có khả năng cứu workload nếu host hoàn toàn biến mất.

### Bước 3 — Scale xuống một replica và dọn lab

```bash
docker compose -p scale-manual-lab -f compose.yaml \
  up -d --scale api=1 api
docker compose -p scale-manual-lab -f compose.yaml ps -a

docker compose -p scale-manual-lab -f compose.yaml down
```

Lệnh scale xuống yêu cầu Compose dừng/gỡ các replica dư theo quá trình hội tụ về một container; **không phải hệ autoscaler kết luận tải đã thấp**. Khi một replica đang xử lý request hoặc job, giảm số replica có thể cắt công việc đang chạy nếu app không xử lý stop signal, drain và retry đúng cách.

Lab không có named volume nên `down` không cần `--volumes`. Trong stack thật, không dùng `down --volumes` để “scale lại từ đầu” nếu có database/queue/uploads cần giữ.

## 8. Autoscaling thực sự cần một vòng điều khiển

Một hệ autoscaler theo metrics thường có các bước:

```text
Metrics collector (CPU / RPS / queue lag / latency)
                     │
                     ▼
              Controller tính N
              min / max / target
                     │
                     ▼
           Scheduler/Orchestrator
             tạo hoặc gỡ workload
                     │
                     ▼
            Readiness / traffic
            cập nhật endpoints
                     │
                     ▼
           Quan sát tải sau thay đổi
                 (vòng lặp)
```

Compose `up --scale api=3` chỉ thực hiện **một lệnh điều chỉnh số replica**, không có sẵn các bước đo metrics, tính toán, ngưỡng hysteresis, cooldown, chống dao động, quota hoặc phân bổ đa node liên tục như một autoscaler đầy đủ.

### Ví dụ tính số replica (minh họa)

Trong mô hình autoscaling theo CPU utilization, một cách tính **xấp xỉ để hiểu ý tưởng** là:

\[
\text{desiredReplicas} \approx
\left\lceil \text{currentReplicas}
\times \frac{\text{currentUtilization}}{\text{targetUtilization}} \right\rceil
\]

Giả sử đang có `3` replica, utilization đo được `80%` trên mục tiêu `50%`:

\[
\lceil 3 \times 80/50 \rceil = \lceil 4.8 \rceil = 5
\]

Một controller **có thể** đề xuất tăng lên `5` replica, sau khi xét min/max, metric windows, điều kiện readiness, giới hạn tài nguyên và chính sách ổn định. Ví dụ này minh họa gần với tư duy HPA dựa metrics trong Kubernetes; **không phải công thức mà Docker Compose tự chạy**. Kubernetes HPA thật có thuật toán, dung sai, dữ liệu metrics bị thiếu và cơ chế stabilization; không dùng phép tính đơn giản này để ước lượng chính xác hành vi production.

### CPU, queue length và latency có phù hợp như nhau?

| Workload | Tín hiệu có thể hữu ích | Rủi ro khi autoscale |
| --- | --- | --- |
| HTTP API stateless | CPU utilization, RPS/replica, latency và error rate | Replica mới có thời gian warm-up; DB connection pool bị nhân lên. |
| Worker xử lý queue | Số message đang chờ, độ trễ xử lý, throughput | Retry/ack và idempotency phải đúng; không scale vượt quota downstream. |
| WebSocket / kết nối dài | Concurrent connections, memory/session state | Scale-down cần drain và quản lý sticky routing nếu có. |
| Job CPU-bound | CPU utilization và backlog | Có thể bị giới hạn CPU host trước khi thêm replica giúp được. |
| Database stateful | Throughput, replication lag, connection utilization | Không scale bằng cách nhân container một cách đơn giản; cần topology và cơ chế dữ liệu chuyên dụng. |

Một HPA thay đổi số pod/workload không đồng nghĩa cluster tự có đủ **node**. Khi node thiếu CPU/RAM, workload mới có thể pending. Mở rộng **số node** là một lớp khác, có thể cần Cluster Autoscaler, Karpenter hoặc cơ chế cloud/cluster tương ứng — không tự suy rằng HPA đã giải quyết cả hai.

## 9. Tự phục hồi đa máy: phải có cluster scheduler và trạng thái mong muốn

### Một daemon đơn lẻ không thể bảo vệ trước lỗi cả host

```text
       Docker Engine trên host A
             ┌───────────────┐
             │ api-1 api-2   │
             │ api-3 db      │
             └───────────────┘
                      │
                  Host A mất
                      │
                      ▼
          Cả 3 replica và DB đều
          không còn phục vụ trên host A
```

`restart: unless-stopped` không làm container tự xuất hiện trên host B. `docker compose up` khi kết nối daemon A cũng không có cluster scheduler để chọn B. Nếu A hoàn toàn offline, daemon của A không thể thực hiện lệnh restart ở đó.

### Multi-node orchestrator điều phối replica theo trạng thái mong muốn

```text
          Orchestrator control plane
              desired replicas = 3
                     │
          ┌──────────┼──────────┐
          ▼          ▼          ▼
        host A      host B      host C
         api-1       api-2       api-3
          │
     host A mất
          │
          ▼
  Controller phát hiện task/pod thiếu
      và tìm node còn năng lực
          │
          ▼
  api thay thế được schedule
  trên node khả dụng nếu phù hợp
```

Trong Docker Swarm, hệ thống `service` có desired replica count, manager và scheduler quản lý các tasks trong cluster. Trong Kubernetes, Deployment/ReplicaSet duy trì số pod mong muốn, scheduler chọn node cho pod mới; HPA (nếu triển khai và có metrics phù hợp) có thể **điều chỉnh số replica mục tiêu** dựa trên tải. Hai nền tảng có chức năng/cú pháp/semantics khác nhau, nhưng đều khác với `docker compose up` quản lý container trực tiếp trên một daemon.

**Điều kiện và giới hạn:**

- Cluster phải có **nhiều node còn hoạt động và đủ tài nguyên**; nếu tất cả node đều hỏng hoặc không đủ capacity, pod/task có thể không được tạo thành công.
- Control plane/quorum và hạ tầng mạng, image registry, DNS, ingress/load balancing phải hoạt động. Khi control plane gặp sự cố, hành vi recovery có thể bị giới hạn.
- Node failure detection có độ trễ; không nên hứa “zero downtime” chỉ vì có ba replica.
- Workload cần health/readiness, graceful shutdown, retry và xử lý mất connection; scheduler không tự sửa bug nghiệp vụ.
- **Dữ liệu cục bộ không tự di chuyển giữa máy.** Nếu replica gắn host-path hoặc local volume, task được reschedule sang node khác có thể không thấy dữ liệu cũ. Stateful workloads cần storage topology, replication/backup và cơ chế failover riêng.
- Nên phân bố replica qua **failure domains** (node/rack/zone) thay vì cùng một máy, có placement/anti-affinity thích hợp; nếu mọi replica tập trung một node thì mất node vẫn mất toàn bộ service.

### Docker Swarm không tự nhiên có HPA CPU

Docker Swarm có thể giữ desired replicas cho service, reschedule task và hỗ trợ update/rollback theo cấu hình phù hợp. Nhưng bản thân việc khai báo `deploy.replicas` trong một stack Swarm **không có nghĩa Swarm sẽ tự tăng replicas dựa trên CPU/queue length** như Kubernetes HPA. Nếu muốn autoscaling theo metrics với Swarm, thường cần một controller/công cụ bên ngoài và quy trình vận hành rõ ràng.

Docker Compose file có thể chứa trường `deploy`, nhưng lệnh **`docker stack deploy`** của Swarm và **`docker compose up`** của Compose standalone không phải hai cách gọi tương đương của cùng một bộ điều phối.

## 10. So sánh Compose, Swarm và Kubernetes theo nhu cầu vận hành

| Tiêu chí | Docker Compose trên một Engine | Docker Swarm service | Kubernetes Deployment + HPA (nếu cấu hình) |
| --- | --- | --- | --- |
| Đối tượng quản lý | Container thuộc project | Tasks/services trong cluster | Pods/controllers trong cluster |
| Tăng/giảm số instance | `up --scale service=N` do người/CI gọi | Chỉnh desired replica count | Chỉnh `replicas` thủ công hoặc HPA tự chỉnh |
| Autoscale theo CPU/queue mặc định | **Không** | Không có HPA CPU built-in tương đương | Có thể dùng HPA với metrics pipeline và policy phù hợp |
| Restart khi process crash | Docker Engine restart policy | Orchestrator xử lý task theo trạng thái service | Pod/container restart & controller replacement theo chính sách |
| Thay workload trên node khác | **Không** qua Compose local | Có thể khi cluster còn node đủ điều kiện | Có thể khi scheduler/controller và cluster đủ điều kiện |
| Healthcheck và routing | Health signal; proxy/discovery phải thiết kế | Service discovery/routing theo Swarm | Probes, Service/Endpoints và ingress theo cấu hình |
| Stateful storage đa node | Không tự cung cấp | Cần backend storage/replication phù hợp | Cần PVC/storage class/StatefulSet hoặc DB service phù hợp |
| Phù hợp nhất | Dev, integration test, demo, host nhỏ/quản trị đơn giản | Một số cluster triển khai Docker service | Hệ thống cần orchestration/hệ sinh thái policy/metrics đa node |

Bảng này là **so sánh khái niệm**, không phải khuyến nghị luôn chọn Kubernetes. Một ứng dụng nội bộ tải thấp trên một host có thể dùng Compose hiệu quả nếu downtime/khôi phục thủ công chấp nhận được và có backup/monitoring. Ngược lại, thêm ba replica trong một file Compose không giải quyết yêu cầu SLA đa zone, failover tự động và autoscaling theo queue.

### Ba câu hỏi khi chọn nền tảng

1. **Nếu CPU tăng gấp đôi, ai sẽ quyết định số replica mới?** Nếu đáp án là người vận hành/CI, đó vẫn là manual scaling trừ khi bạn có controller tự động.
2. **Nếu Docker host đang chạy mọi replica mất hoàn toàn, workload sẽ xuất hiện ở đâu?** Nếu không có scheduler trên cluster khác, đó không phải multi-node self-healing.
3. **Nếu một replica bị đánh dấu unhealthy nhưng process chưa thoát, ai sẽ loại nó khỏi traffic và thay nó?** Nếu chỉ có Compose/Engine standalone, cần hệ thống ngoài hoặc can thiệp; healthcheck không tự làm tất cả.

## 11. Các bẫy thường gặp khi scale service trong Compose

### Tên tài nguyên cố định và host port

Như đã thấy, `container_name` cố định và host port cố định thường cản trở scale. Các biến thể cũng cần review:

- `hostname` tùy chỉnh giống nhau ở mọi replica có thể làm logs khó phân biệt; không dùng hostname như identity duy nhất nếu bạn chủ động đặt trùng.
- `volumes.name` cố định hoặc external volume có thể khiến các replica **dùng chung dữ liệu mà chưa thiết kế concurrency**.
- Bind mount vào cùng thư mục host có thể tạo tranh chấp file và quyền, nhất là khi nhiều process cùng ghi.
- Một backend có thể có `expose: ["8000"]` mà không có `ports`; service cùng network vẫn truy cập được bằng `api:8000` khi ứng dụng lắng nghe đúng địa chỉ.

### `depends_on` và healthcheck không thay autoscaler

`depends_on.condition: service_healthy` có thể giúp service phụ thuộc start sau khi API/DB healthy theo mô hình Compose. Nó không theo dõi từng instance để luôn giữ `3` replica healthy, không đo CPU và không thay đổi số instance khi throughput giảm.

Khi scale backend, healthcheck từng container giúp chẩn đoán. Tuy nhiên gateway/proxy cần có **cơ chế chọn endpoint healthy**; một proxy chỉ cache một IP có thể gây lỗi ngay cả khi nhiều replica đang running.

### Stateful service, database và volume

**Không chạy `docker compose up --scale postgres=3` để “tạo PostgreSQL cluster HA”**. Các replica cần:

1. Một giao thức replication và vai trò primary/replica phù hợp.
2. Quản lý WAL, conflict, failover và split-brain theo giải pháp database.
3. Storage tách biệt/replicated đúng thiết kế, backup/restore đã kiểm thử.
4. Client routing tới primary và cơ chế failover.

Nếu vô tình cho ba tiến trình PostgreSQL cùng truy cập một data directory qua shared volume mà không có giải pháp được DB hỗ trợ, rủi ro hỏng dữ liệu rất lớn. Dữ liệu bền vững và distributed database là hai bài toán khác với manual horizontal scaling của stateless API.

### Scale không tạo thêm năng lực downstream

Khi tăng API từ 1 lên 5 replica, mỗi replica có pool 20 connection thì tối đa có thể tới **100 connection** từ API, chưa kể worker và tool khác. Nếu database cho phép ít connection hơn hoặc trở thành bottleneck, latency có thể xấu đi. Tương tự, scale worker không giúp khi queue đã bị giới hạn throughput hay gọi một external API có rate limit thấp.

Một kế hoạch scale phải xem **capacity toàn chuỗi**, không chỉ số container:

```text
HTTP clients → gateway → N API replicas → DB pool → PostgreSQL
                                      ↘ queue → workers
```

Đo throughput/latency/error rate ở các bước, đặt resource limits, và kiểm tra concurrency/idempotency thay vì cho rằng tăng N luôn tăng năng lực tuyến tính.

## 12. Ma trận chẩn đoán scaling, restart và recovery

| Triệu chứng | Khả năng cao | Cách kiểm tra hoặc xử lý |
| --- | --- | --- |
| `--scale api=3` nhưng chỉ một container tạo được | `container_name` cố định, config lỗi, image/start fail hoặc thiếu tài nguyên | `docker compose config`, `ps -a`, logs và kiểm tra tên/container resource. |
| Replica thứ hai lỗi publish port | Mọi replica tranh cùng host port cố định | Bỏ host port backend; dùng một gateway và discovery phù hợp. |
| `docker compose config --services` chỉ có một dòng `api` | Nó liệt kê tên **service**, không phải replica | Dùng `docker compose ps -q api` và `ps -a` để đếm container. |
| Có ba replica nhưng request vẫn đến một replica | DNS/proxy cache, keep-alive/sticky routing | Kiểm tra service DNS, gateway dynamic resolver và phân phối traffic bằng công cụ quan sát thật. |
| Scale lên rồi CPU host vẫn 100% | Tất cả replica dùng cùng host, quá tải CPU vật lý hoặc downstream | `docker stats`, capacity host và profile ứng dụng; thêm node cần nền tảng khác. |
| `mem_limit` bật nhưng container bị OOM | Limit quá thấp hoặc memory leak | Inspect OOMKilled, logs, memory profile; không chỉ tăng replica. |
| Healthcheck báo unhealthy mà không tự restart | Process vẫn running; restart policy không kích hoạt theo health | Xem health output và sửa nguyên nhân; cần controller nếu muốn replace theo health. |
| Process crash rồi restart liên tục | `restart` policy đang phản ứng nhưng bug chưa sửa | Xem exit code/RestartCount và logs; đừng coi vòng lặp restart là phục hồi thành công. |
| Docker host chết làm mất mọi replica | Toàn bộ replica cùng host, không có multi-node scheduler | Xem kiến trúc HA/cluster, failure domains, backup và failover. |
| Scale database làm phát sinh dữ liệu khác nhau | Tạo nhiều DB độc lập hoặc shared storage sai cách | Dừng thử nghiệm, bảo vệ volume, thiết kế replication/failover DB chuyên dụng. |
| Giảm replica làm mất job | App chưa drain/ack/checkpoint khi dừng | `stop_grace_period`, signal handler, queue retry/idempotency và kiểm tra nghiệp vụ. |
| Autoscaler đề xuất N mới nhưng pod pending | Cluster không có node đủ CPU/RAM hoặc placement không hợp lệ | Xem scheduler events, quota, node autoscaler/capacity, không coi replica count là đã chạy. |
| `--scale api=3` chạy trên daemon khác | Docker context/endpoint bị thay | `docker context show`, `docker info`; không suy từ directory hay project name. |
| Docker Swarm không tự tăng replicas theo CPU | Swarm không có HPA built-in như Kubernetes | Xây/dùng controller metrics phù hợp, có rate limit/cooldown; phân biệt desired count và autoscale. |

### Quy trình điều tra nên theo lớp

```bash
# 1. Xác nhận đang làm việc với daemon/project nào
docker context show
docker compose -p scale-manual-lab -f compose.yaml config --quiet

# 2. Xem container và sức khỏe từng replica
docker compose -p scale-manual-lab -f compose.yaml ps -a
docker compose -p scale-manual-lab -f compose.yaml ps -q api

# 3. Xem log service sau khi scale/crash
docker compose -p scale-manual-lab -f compose.yaml logs --tail=80 api

# 4. Quan sát tài nguyên nếu lab vẫn còn chạy
docker stats
```

Phân biệt **số replica mong muốn từ lệnh gần nhất**, **số container đang tồn tại**, **số container running** và **số replica healthy/ready thực sự phục vụ**. Chúng có thể khác nhau trong quá trình tạo, chờ readiness, crash/restart, hoặc do người vận hành chưa chạy lệnh scale lại.

## 13. Thiết kế kiểm thử tải và tài nguyên có thể tái tạo trong CI

Trong môi trường CI, một bài test scaling có thể có các giai đoạn:

1. **Cô lập daemon và project:** chọn Docker context kiểm thử, tên project duy nhất theo job; không nhầm production endpoint hay xóa volume thật.
2. **Kiểm tra cấu hình:** chạy `docker compose config --quiet`, xác minh không có `container_name` cố định/host port tranh chấp khi scale.
3. **Dựng một replica:** xác nhận endpoint `/id` và healthcheck của container hoạt động.
4. **Scale lên N:** gọi `up -d --scale api=N api` với N cố định, có giới hạn tài nguyên runner; xác minh thực tế có N container và cả N đạt điều kiện sẵn sàng sau deadline hợp lý.
5. **Thử phân phối traffic:** dùng client/gateway đúng con đường thật; đo ID replica đã phục vụ và latency/error rate. **Không dùng chỉ một request** để kết luận load balancer phân phối đúng.
6. **Thử lỗi trong môi trường disposable:** làm một instance unhealthy rồi kiểm chứng Compose không tự thay nó; chủ động làm một process exit nonzero và kiểm chứng restart policy ở cùng host.
7. **Scale xuống:** quan sát stop/drain, bảo đảm request hoặc queue job đang xử lý không bị mất trái hợp đồng ứng dụng.
8. **Thu bằng chứng:** logs, health states, CPU/memory và kết quả test; che secrets, không in credential của database/cloud.
9. **Dọn đúng scope:** `docker compose down` trên project lab; không xóa named volume bừa bãi.

**Một file Compose test không phải tài liệu chứng minh autoscaling.** Muốn kiểm thử autoscaler thật, phải dựng controller và metrics pipeline, mô phỏng tải đủ điều kiện, quan sát quyết định thay `replicas`, việc scheduler tạo workload, readiness, load distribution và scale-down stabilization. Đó là một bài kiểm thử **nền tảng orchestration**, khác phép thử `up --scale` thủ công.

### Không cố chứng minh multi-node HA trên một host

Nếu CI chỉ có một daemon, bạn có thể xác minh syntax Compose, scale và restart policy local. Nhưng **không thể chứng minh failover qua mất node** chỉ bằng việc kill một container trên host đó. Bài kiểm thử multi-node HA cần cluster ít nhất nhiều node, phân tán replica, kịch bản node failure được kiểm soát, theo dõi recovery và xác minh storage/ingress. Chỉ thử khi được phép vận hành môi trường test tương ứng.

## 14. Checklist vận hành và câu hỏi tự kiểm tra

- [ ] Phân biệt scale thủ công `docker compose up --scale service=N` với controller autoscaling theo metrics.
- [ ] Biết Compose standalone tạo nhiều container trên **daemon đang kết nối**, không tự chia workload qua nhiều host.
- [ ] Không gắn `container_name` cố định hoặc host port cố định cho service muốn scale nhiều replica.
- [ ] Biết cùng service name trên Docker network không bảo đảm load balancing/health-aware proxy đúng.
- [ ] Kiểm tra ứng dụng có stateless hoặc quản lý session, cache, uploads và job concurrency phù hợp trước khi tăng N.
- [ ] Hiểu `cpus`, `mem_limit` và `pids_limit` là giới hạn tài nguyên, không phải trigger autoscaling.
- [ ] Tính capacity tổng của nhiều replica và downstream như database connection pool, queue, external API.
- [ ] Phân biệt `restart` policy khi process thoát với healthcheck trạng thái `unhealthy`.
- [ ] Không coi restart cùng daemon là tự phục hồi khi **cả host** bị mất.
- [ ] Không scale database bằng cách nhân container nếu chưa có topology replication/HA được DB hỗ trợ.
- [ ] Biết autoscaling cần metrics, controller, min/max, stabilization, scheduler và capacity.
- [ ] Hiểu Swarm/Kubernetes có desired state reconciliation, nhưng autoscaling CPU của Swarm không mặc định như HPA.
- [ ] Phân biệt pod/workload autoscaling với **node autoscaling**.
- [ ] Có kế hoạch graceful stop, retry, readiness và data durability khi scale lên/xuống hoặc phục hồi lỗi.
- [ ] Dùng project/daemon test riêng, quan sát `ps`/logs/metrics và dọn tài nguyên đúng phạm vi.

**Câu hỏi 1:** Bạn chạy `docker compose up -d --scale api=3`. Nếu lưu lượng tăng gấp đôi sau đó, Compose có tự tạo replica thứ tư không? **Không.** Lệnh chỉ đặt số replica tại lần thao tác đó. Cần người vận hành hoặc một controller bên ngoài đưa ra quyết định mới.

**Câu hỏi 2:** Đặt `restart: always` có bảo đảm API chuyển từ host A sang host B khi A mất điện không? **Không.** Restart policy do daemon hiện tại thực thi; cần hệ điều phối đa node và hạ tầng còn hoạt động để có khả năng reschedule.

**Câu hỏi 3:** API có `healthcheck` trả unhealthy nhưng process vẫn chạy. Docker Compose local có tự kill và replace replica không? **Không mặc định.** Health status là tín hiệu; Engine restart policy không kích hoạt chỉ vì unhealthy.

**Câu hỏi 4:** Vì sao ba container `api` cùng publish `127.0.0.1:18080:8000` không cùng hoạt động trên một host? **Vì tranh một host IP/protocol/port**. Để backend nghe cổng nội bộ và có gateway/load balancer riêng.

**Câu hỏi 5:** Nếu chạy ba replica với `mem_limit: 256m`, có phải Docker đã dành sẵn chính xác 768 MiB cho chúng? **Không.** Đó là trần cấu hình có thể cộng lại, không phải bộ nhớ đã được reserve hay capacity của host tự tăng.

**Câu hỏi 6:** Kubernetes HPA tăng số replica từ 3 lên 5, nhưng cluster không còn node đủ tài nguyên. Kết quả nào có thể xảy ra? **Pod mới có thể pending**, vì tăng replica count không đồng nghĩa tự có thêm node. Cần capacity/node autoscaling phù hợp.

**Câu hỏi 7:** Có thể scale PostgreSQL bằng `--scale db=3` để có HA database không? **Không.** Multi-primary/replication/failover/storage cần thiết kế chuyên dụng; nhân ba container database có thể tạo ba DB độc lập hoặc rủi ro dữ liệu nghiêm trọng nếu dùng chung PGDATA sai cách.

**Câu hỏi 8:** Lệnh `docker compose up --scale api=3` thành công nhưng Nginx tiếp tục gửi mọi request tới một IP cũ. Có chắc scaling đã thất bại không? **Chưa đủ kết luận.** Kiểm tra số container/health bằng Compose, rồi xem cơ chế DNS/upstream cache và load balancing của proxy.

**Kết luận:** **Scale thủ công** bằng Docker Compose điều chỉnh số container của một service trên Docker daemon hiện tại. **Autoscaling** cần metrics và controller chủ động thay đổi số replica theo tải; **tự phục hồi đa máy** cần cluster scheduler, nhiều node và reconciliation khi workload/node hỏng. `restart` và `healthcheck` trong Compose hữu ích cho vận hành một host nhưng không tự biến nó thành hệ thống HA đa node. Hãy thiết kế ứng dụng có thể nhân bản, quản lý tài nguyên và dữ liệu đúng cách, rồi chọn Compose, Swarm hoặc Kubernetes dựa trên nhu cầu thực tế về capacity, uptime và độ phức tạp vận hành.
