# Đọc trạng thái service bằng ps, ls và thông tin container liên quan

Khi một Docker Compose stack gặp sự cố, câu hỏi đầu tiên thường là: **“Service nào đang chạy, service nào đã dừng, và chúng thuộc project nào?”** Nhưng ba câu trả lời “container còn tồn tại”, “tiến trình đang chạy” và “ứng dụng phục vụ nghiệp vụ bình thường” **không đồng nghĩa**. Một container có thể `running` nhưng `unhealthy`; một job có thể ở trạng thái `exited` với exit code `0` và thực tế đã thành công; hoặc bạn có thể không thấy container nào vì đang dùng sai Docker context hay Compose project.

Docker Compose cung cấp hai lệnh quan sát cơ bản nhưng khác phạm vi: **`docker compose ps`** để xem **container/service trong một project**, và **`docker compose ls`** để xem **các Compose project trên Docker daemon hiện tại**. Khi cần điều tra sâu, kết hợp chúng với `docker ps`, `docker inspect`, `docker compose logs` và thông tin container liên quan như ID, exit code, healthcheck, port, network, mount và labels.

Bài thuộc chương **Quan sát và chẩn đoán** trong module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là xây dựng quy trình quan sát stack nhiều container có service, network, volume, biến môi trường, healthcheck và dependencies; thực hành trên một lab có **API đang chạy**, **job kết thúc thành công** và **job cố tình lỗi**, rồi rút ra cách đọc trạng thái đúng khi dựng môi trường phát triển hoặc kiểm thử tích hợp có thể tái tạo.

> **Phạm vi:** Các ví dụ dùng Docker Compose V2 và Docker Engine chạy Linux containers. Kết quả hiển thị có thể khác nhẹ theo phiên bản Compose, hệ điều hành và thời điểm đọc. Những câu lệnh trong bài là hướng dẫn thực hành; trong STEP 4 này không có Docker runtime nào được chạy.

## 1. Bản đồ quan sát: project, service và container

Một Compose file mô tả **service**, trong khi Docker Engine vận hành các **container** thật. Một Compose project có thể chứa nhiều service và mỗi service có thể có nhiều replica. Nếu các container đã được gỡ bỏ, định nghĩa trong `compose.yaml` vẫn còn, nhưng không còn container để `ps` quan sát.

```text
                 Docker context / Docker daemon
                              │
                    docker compose ls
                              │
              ┌───────────────┴────────────────┐
              ▼                                ▼
        Project observe-lab              Project another-lab
              │
        docker compose ps
              │
      ┌───────┼─────────────┐
      ▼       ▼             ▼
   service  service      service
     api      task        faulty
      │       │             │
      ▼       ▼             ▼
 container  container     container
  running    exited 0      exited 23
      │       │             │
      └───────┴─────────────┘
              │
         docker inspect
    state, health, exit code,
   labels, networks, mounts...
```

| Câu hỏi | Lệnh nên dùng đầu tiên | Phạm vi |
| --- | --- | --- |
| Trên daemon đang kết nối có project Compose nào? | `docker compose ls` | Nhiều project |
| Project đã dừng có còn container không? | `docker compose ls --all` rồi `docker compose ps -a` | Project và container đã dừng |
| Service `api` hiện có những container nào? | `docker compose -p ... -f ... ps -a api` | Một service trong một project |
| Chỉ muốn xem container đang chạy của project? | `docker compose ps` | Project hiện tại |
| Vì sao container thoát? | `docker compose ps -a`, `docker inspect`, `docker compose logs` | Từng container |
| Có container ngoài Compose trên cùng daemon không? | `docker ps -a` | Toàn daemon |
| Container thuộc project/service nào? | `docker inspect` labels hoặc `docker ps --filter label=...` | Metadata container |
| Ứng dụng thật sự sẵn sàng phục vụ? | Healthcheck cộng với truy vấn nghiệp vụ | Cần kiểm tra bên trong/qua mạng, không chỉ `ps` |

**Nguyên tắc:** Bắt đầu từ **Docker context → Compose project → service → container → ứng dụng**. Nếu nhảy thẳng vào logs của một tên container cũ, bạn có thể điều tra nhầm môi trường, replica hoặc một container đã bị recreate.

## 2. `docker compose ps` trả lời điều gì?

Cú pháp thường dùng:

```bash
docker compose ps
docker compose ps -a
docker compose ps api
```

`docker compose ps` liệt kê các container thuộc **Compose project đang được chọn**; mặc định thường hiển thị container còn chạy. `-a` hay `--all` mở rộng sang các container đã dừng, bao gồm job hoàn tất và container lỗi. Đối số `api` giới hạn danh sách về service đó.

Các cột thường gặp ở chế độ bảng gồm:

| Cột/thuộc tính | Ý nghĩa | Cần lưu ý |
| --- | --- | --- |
| `NAME` | Tên container do Compose quản lý | Có thể đổi sau recreate; tránh hard-code tên làm định danh bền vững. |
| `IMAGE` | Image thực dùng để tạo container | Có thể khác tag vừa sửa trong YAML nếu chưa recreate. |
| `COMMAND` | Lệnh chính container được tạo để chạy | Có thể bị rút gọn; không đủ để biết mọi process đang chạy. |
| `SERVICE` | Tên service trong Compose model | Một service có thể có nhiều container replica. |
| `CREATED` | Thời gian kể từ khi container được tạo | Không phải thời điểm ứng dụng bắt đầu phục vụ. |
| `STATUS` | Ví dụ `Up`, `Up (healthy)`, `Exited (0)` | Trạng thái Engine/health; không phải kết quả kiểm thử nghiệp vụ. |
| `PORTS` | Ánh xạ host ↔ container nếu được publish | Không hiển thị mọi kết nối nội bộ hoặc quyền firewall thực tế. |

Tên cột, độ rộng và thông tin bổ sung có thể thay đổi theo phiên bản CLI. Không nên viết script CI bằng cách cắt cột từ output bảng theo vị trí ký tự; khi cần máy đọc, ưu tiên **`--format json`** rồi kiểm tra schema của phiên bản đang dùng.

### `ps` không phải danh sách service được khai báo

Giả sử file có ba định nghĩa `api`, `task`, `faulty` nhưng chỉ `api` đang chạy, `task` đã hoàn tất và `faulty` chưa được tạo. `docker compose ps` có thể chỉ hiện `api`; `docker compose ps -a` có thể hiện `api` và `task`; **không hiện `faulty` nếu chưa từng có container**.

Muốn xem tên service trong mô hình Compose, dùng:

```bash
docker compose config --services
```

Lệnh này đọc **cấu hình service**, không kiểm kê container thật. Một định nghĩa trong model không chứng minh service đã được chọn chạy, healthy hay thậm chí đã kéo image về. Với service có `profiles`, điều kiện lựa chọn còn phụ thuộc profile và đích của lệnh `up`/`run`; phải phân biệt cấu hình với runtime.

### Các tùy chọn chẩn đoán hữu ích

```bash
# Cả container đang chạy và đã dừng
docker compose ps --all

# Lấy ID thay vì bảng
docker compose ps -q api
docker compose ps -a -q task

# Xem tên service có container trong phạm vi kết quả
docker compose ps --services

# Lọc theo trạng thái nếu CLI hỗ trợ
docker compose ps -a --status exited

# Định dạng có thể xử lý trong script
docker compose ps -a --format json

# Không rút gọn các giá trị dài trong bảng, khi phiên bản hỗ trợ
docker compose ps -a --no-trunc
```

`-q` thường dùng để truyền container ID sang lệnh kiểm tra sâu. Với job đã thoát, nhớ dùng **`-a -q`** để không lấy một chuỗi rỗng rồi kết luận container “biến mất”. `--services` chỉ hiển thị tên service theo kết quả quan sát, không đếm số replica; nếu cần đếm container thật, dùng container ID hoặc JSON.

## 3. `docker compose ls` trả lời câu hỏi ở cấp project

`docker compose ls` không phải là `ps` viết ngắn. Nó liệt kê các **Compose projects** mà Docker Compose có thể nhận diện trên **Docker daemon hiện tại**, thường kèm tên project, trạng thái tổng hợp và tập file cấu hình liên quan nếu metadata có sẵn.

```bash
docker compose ls
docker compose ls --all
docker compose ls --format json
```

| Lệnh | Nhìn thấy gì? | Tình huống sử dụng |
| --- | --- | --- |
| `docker compose ls` | Các project đang hoạt động theo cách Compose CLI nhận diện | Biết daemon hiện có stack nào. |
| `docker compose ls --all` | Mở rộng để thấy project có container đã dừng khi còn được nhận diện | Tìm project “mất khỏi danh sách đang chạy”. |
| `docker compose ls --format json` | Metadata project có cấu trúc theo phiên bản CLI | Tạo báo cáo CI hoặc kiểm kê nhiều project. |
| `docker compose ps -a` | **Container** thuộc một project cụ thể | Xác định service nào đang running/exited. |

Nếu một project đã bị `docker compose down` và container/network đã được gỡ, nó thường **không còn hiển thị trong `ls`**, ngay cả khi một named volume cũ vẫn nằm trên daemon. Đó là lý do `ls` không phải công cụ kiểm kê **toàn bộ volume** hoặc mọi Compose file trên ổ đĩa.

Ngược lại, `docker compose ls --all` có thể tìm thấy một project mà mọi container đều đã stop nhưng chưa bị xóa. Trạng thái tổng hợp ở cấp project **không** nói rõ API nào lỗi, replica nào unhealthy hoặc job nào đã kết thúc mã `0`; bước tiếp theo là chọn đúng `-p`/`-f` rồi xem `ps -a`.

**Đặc biệt:** `ls` và `ps` đều phụ thuộc Docker context/daemon. Nếu CLI đang trỏ sang một daemon khác, output có thể “trống” dù stack vẫn chạy ở daemon ban đầu. Đừng suy từ việc không thấy project rằng dữ liệu đã bị xóa.

## 4. Phòng lab: có `healthy`, `Exited (0)` và `Exited (23)`

Ta sẽ tạo một Compose project riêng tên `observe-lab`. Ba service:

1. `api`: HTTP server Python chạy liên tục và có healthcheck; dùng một named volume để quan sát mount.
2. `task`: lệnh chạy một lần, in dấu mốc và **thoát thành công** với exit code `0`.
3. `faulty`: lệnh chạy một lần nhưng **thoát lỗi** với exit code `23`; có profile `fault` để không tự chạy trong baseline.

Lab không cần Dockerfile, database hoặc secrets. Chỉ `api` publish port `127.0.0.1:18086` phục vụ kiểm tra từ chính host. Nếu host port này đã bị dùng, đổi nó **trong Compose file và mọi lệnh kiểm tra có liên quan**, không dùng `network_mode: host` để “chữa” lỗi bind port.

### Bước 1 — Tạo `compose.yaml`

Trong một thư mục thực hành mới, lưu đúng nội dung:

```yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_MODE: diagnostics
    command:
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import socket

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                ok = self.path == "/health"
                body = b"ok\n" if ok else b"not-found\n"
                self.send_response(200 if ok else 404)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        print("API_READY hostname=" + socket.gethostname(), flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18086:8000"
    volumes:
      - type: volume
        source: scratch_data
        target: /data
    networks:
      - app_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  task:
    image: alpine:3.20
    command: ["sh", "-c", "echo TASK_COMPLETE; exit 0"]
    restart: "no"
    networks:
      - app_net

  faulty:
    image: alpine:3.20
    profiles: ["fault"]
    command: ["sh", "-c", "echo FAIL_ON_PURPOSE >&2; exit 23"]
    restart: "no"
    networks:
      - app_net

networks:
  app_net: {}

volumes:
  scratch_data: {}
```

Giải thích:

- `api` có tiến trình Python phục vụ `GET /health` và không kết thúc bình thường. `APP_MODE` là biến demo, không phải secret.
- `task` **chủ động exit code 0**. Không được coi tất cả container `exited` là sự cố; với job một lần, `Exited (0)` thường là kết quả thành công.
- `faulty` **chủ động exit code 23**, khác với crash do thiếu bộ nhớ hoặc bị `SIGKILL`. Nó chỉ chạy khi được nhắm trực tiếp hoặc profile `fault` được bật.
- `scratch_data` là named volume để minh họa thông tin `Mounts`; không chứa dữ liệu quan trọng trong lab. Volume có thể còn sau `down` bình thường.
- Healthcheck của `api` chỉ xác nhận server trả `200` ở `/health`; nó **không xác minh nghiệp vụ** hoặc khả năng kết nối database (lab này không có DB).
- `127.0.0.1` hạn chế publish port về loopback ở host dùng Docker; khi dùng Docker Desktop/remote daemon, cách truy cập từ máy gọi CLI phụ thuộc networking của nền tảng và endpoint được chọn.

### Bước 2 — Kiểm tra context và mô hình trước khi chạy

```bash
docker context show
docker info --format '{{.Name}}'
docker compose version
docker compose -p observe-lab -f compose.yaml config --quiet
docker compose -p observe-lab -f compose.yaml config --services
```

`docker context show` cho biết context được chọn; `docker info` cho biết daemon đang trả lời. Tên context hoặc daemon nghe giống “dev” **không phải bằng chứng tuyệt đối** rằng đó là môi trường an toàn; trong công việc có dữ liệu thật, cần kiểm chứng endpoint đã được phê duyệt trước khi chạy lệnh ghi/xóa.

`docker compose config --quiet` xác minh cấu hình có thể được Compose đọc. `config --services` liệt kê service trong mô hình cấu hình; đừng nhầm nó với danh sách container đã được tạo. Một service nằm dưới profile có thể xuất hiện trong thông tin cấu hình dù chưa bao giờ chạy.

### Bước 3 — Khởi động baseline

```bash
docker compose -p observe-lab -f compose.yaml up -d
docker compose -p observe-lab -f compose.yaml ps
docker compose -p observe-lab -f compose.yaml ps -a
docker compose ls
```

Kỳ vọng, sau khi các tiến trình có thời gian khởi động:

| Service | `ps` mặc định | `ps -a` | Giải thích |
| --- | --- | --- | --- |
| `api` | Thường có mặt, `Up`; sau đó có thể `healthy` | Có mặt | HTTP server còn chạy, healthcheck chuyển từ `starting` sang `healthy`. |
| `task` | Thường không còn vì đã exit nhanh | Có mặt, thường `Exited (0)` | Job hoàn tất; không phải ứng dụng bị crash. |
| `faulty` | Không có | Không có | Service chưa được chọn vì profile `fault` chưa bật. |

Trạng thái `api` có thể vẫn là `health: starting` khi bạn xem quá sớm. `task` có thể xuất hiện trong `ps` đúng thời điểm nó chưa kịp thoát; vì vậy muốn kết luận phải xem `ps -a` và, khi cần, đọc lại sau một khoảng hợp lý. **Không đánh giá phép thử dựa vào thứ tự hàng, tên container hoặc một snapshot tức thì.**

Bạn có thể thử:

```bash
curl -i http://127.0.0.1:18086/health
docker compose -p observe-lab -f compose.yaml port api 8000
```

Kỳ vọng HTTP `200` với body `ok`. `docker compose port api 8000` cho biết host port được publish cho container port `8000` trong project, nếu mapping có hiệu lực. Lệnh `port` là dữ liệu bổ sung cho cột `PORTS` của `ps`; nó không tự kiểm tra rằng ứng dụng đang thực sự lắng nghe hoặc trả về nội dung đúng.

## 5. Đọc bảng `ps`: trạng thái chính xác của từng service

### Mở rộng sang các container đã thoát

```bash
docker compose -p observe-lab -f compose.yaml ps -a
docker compose -p observe-lab -f compose.yaml ps -a task
docker compose -p observe-lab -f compose.yaml logs --tail=20 task
```

Job `task` đã in `TASK_COMPLETE` và exit code `0`. Điều này nghĩa là **tiến trình chính kết thúc thành công theo quy ước exit code**, không nói rằng toàn bộ ứng dụng đã vượt qua mọi kiểm thử nghiệp vụ. Nếu đây là migration thật, vẫn cần kiểm tra schema và dữ liệu sau khi job chạy.

Khi một service chạy lâu, `running` chỉ chứng tỏ PID chính đang hoạt động; nó có thể bị deadlock hoặc trả HTTP 503. Khi `healthcheck` báo `healthy`, chỉ có thể khẳng định **phép kiểm tra đó** đã vượt qua. Ví dụ healthcheck chỉ gọi `/health` sẽ không phát hiện việc một endpoint khác đang trả sai dữ liệu.

### Dùng `--status` để thu hẹp phạm vi

Với Compose CLI hỗ trợ:

```bash
docker compose -p observe-lab -f compose.yaml ps -a --status running
docker compose -p observe-lab -f compose.yaml ps -a --status exited
```

Các trạng thái Engine thông thường gồm `created`, `running`, `restarting`, `paused`, `exited`, `dead` và một số trạng thái chuyển tiếp. **`unhealthy` không phải một Engine lifecycle state giống `exited`**; đó là health status khi container đang chạy. Để biết healthy/unhealthy, xem cột trạng thái có health text hoặc `docker inspect .State.Health`.

Nếu phiên bản CLI không hỗ trợ đúng tùy chọn này, kiểm tra `docker compose ps --help` và dùng `ps -a --format json` kết hợp lọc trên dữ liệu có cấu trúc; đừng đoán rằng mọi phiên bản có cùng filter.

### Một service có nhiều replica

Trong một project khác, nếu `api` được scale lên ba replica:

```bash
docker compose ps -a api
docker compose ps -a -q api
```

Có thể nhận **ba container ID** cho cùng tên service. `docker compose ps --services` lại chỉ liệt kê tên `api` theo service, không phải ba hàng replica. Phân biệt **service definition**, **container/replica**, **số replica chạy** và **số replica healthy**. Không scale lab hiện tại nếu còn mapping host port cố định `127.0.0.1:18086:8000`: các replica sẽ tranh cùng host port. Muốn scale cần bỏ mapping cố định backend hoặc đặt gateway/load balancer phù hợp.

## 6. Tạo một container lỗi để đọc exit code chính xác

Chúng ta đã có `task` Exited(0). Bây giờ tạo container `faulty`, vốn thuộc profile `fault`, bằng cách **chỉ định trực tiếp** service:

```bash
docker compose -p observe-lab -f compose.yaml up -d faulty
docker compose -p observe-lab -f compose.yaml ps -a
docker compose -p observe-lab -f compose.yaml logs --tail=30 faulty
```

Với Docker Compose V2 hỗ trợ explicit targeting service profiled, lệnh `up -d faulty` được phép chọn `faulty` dù không truyền `--profile fault`. Nó **không tự bật mọi service cùng profile**. Trong lab, `faulty` in `FAIL_ON_PURPOSE` ra stderr rồi exit `23`, nên `ps -a` dự kiến hiển thị trạng thái `Exited (23)`.

Đối chiếu:

| Container | Trạng thái mong đợi | Ý nghĩa |
| --- | --- | --- |
| `api` | `Up (healthy)` sau warm-up | Process chạy và phép kiểm tra HTTP thành công. |
| `task` | `Exited (0)` | Job đã kết thúc bình thường. |
| `faulty` | `Exited (23)` | Process kết thúc với mã lỗi do chương trình cố tình tạo. |

Khi muốn xem riêng:

```bash
docker compose -p observe-lab -f compose.yaml ps -a faulty
docker compose -p observe-lab -f compose.yaml ps -a -q faulty
```

**Exit code khác 0 là một dấu hiệu, không phải chẩn đoán hoàn chỉnh.** Một mã `137` thường liên quan đến `SIGKILL` và có thể do OOM hoặc nguyên nhân khác; một mã `143` thường liên quan đến `SIGTERM`. Không suy từ mã thoát đơn lẻ rằng nguyên nhân chắc chắn là bộ nhớ hay thời hạn graceful shutdown. Cần xem logs, `OOMKilled` và dấu mốc thời gian/sự kiện.

### Nếu `ps` không thấy container lỗi

Ba khả năng phổ biến:

1. Bạn quên `-a`, nên container `exited` bị lọc khỏi chế độ mặc định.
2. Lệnh `up -d faulty` không tạo container do lỗi image, cấu hình hoặc đang dùng sai project.
3. Container đã bị `rm`, `down` hoặc được tạo dưới project/daemon khác.

Hãy xác minh `docker context show`, tên project `-p observe-lab`, `ps -a` và `logs` trước khi kết luận rằng lỗi chưa xảy ra.

## 7. `docker compose ls` trước và sau khi dừng project

Trong khi `api` còn chạy:

```bash
docker compose ls
docker compose ls --all
docker compose ls --format json
```

Project `observe-lab` thường xuất hiện ở danh sách các project đang hoạt động. Cột trạng thái có thể tổng hợp trạng thái container thuộc project, nhưng bạn vẫn phải dùng `ps -a` để biết service nào bị lỗi.

Bây giờ chỉ dừng service `api` (đây là lab riêng):

```bash
docker compose -p observe-lab -f compose.yaml stop api
docker compose -p observe-lab -f compose.yaml ps
docker compose -p observe-lab -f compose.yaml ps -a
docker compose ls
docker compose ls --all
```

Ở thời điểm này `api` đã dừng, `task` và `faulty` cũng đã exit, nhưng **container vẫn tồn tại**. `docker compose ls` mặc định có thể không còn hiển thị project như một project đang hoạt động; `docker compose ls --all` là nơi phù hợp hơn để tìm project chứa các container đã dừng. `ps -a` trên đúng project mới cho biết từng container.

Khởi động lại `api`:

```bash
docker compose -p observe-lab -f compose.yaml start api
docker compose -p observe-lab -f compose.yaml ps -a
```

`start` khởi động container đã tồn tại và dùng cấu hình được lưu trong container đó; nó **không tự áp dụng thay đổi YAML mới**. Nếu đã đổi image, mount, environment hoặc command trong file, cần dùng `up` để Compose đối chiếu/recreate theo cấu hình hiệu lực.

Cuối lab, sau khi đã kiểm tra mọi trạng thái, sẽ dùng `down` để gỡ container/network. Khi đó `ls --all` thường không còn tìm thấy project, dù named volume có thể vẫn nằm trên Docker daemon.

## 8. Khi `ps` chưa đủ: đọc `docker inspect` đúng container

`docker compose ps` là lớp tóm tắt; `docker inspect` cho phép đọc trạng thái Engine và cấu hình đã được ghi lên **một container cụ thể**. Trước tiên lấy container ID:

```bash
docker compose -p observe-lab -f compose.yaml ps -a -q api
docker compose -p observe-lab -f compose.yaml ps -a -q task
docker compose -p observe-lab -f compose.yaml ps -a -q faulty
```

Trong các ví dụ sau, **thay `CONTAINER_ID` bằng ID thật** nhận từ một lệnh trên. Không chạy chữ `CONTAINER_ID` nguyên văn.

### 8.1. Xem state, exit code và số lần restart

```bash
docker inspect CONTAINER_ID \
  --format 'name={{.Name}} status={{.State.Status}} running={{.State.Running}} exit={{.State.ExitCode}} restarts={{.RestartCount}}'
```

Diễn giải:

- `.State.Status`: lifecycle state như `running` hay `exited`.
- `.State.Running`: boolean cho biết process container đang chạy theo Engine.
- `.State.ExitCode`: mã kết thúc gần nhất của tiến trình chính; đối với container **đang chạy**, giá trị này không phải mã thành công của một bài test nghiệp vụ.
- `.RestartCount`: số lần Docker Engine đã restart container theo thông tin Engine. Nó không phải “số lần một người gọi `docker compose up`”, cũng không phải thước đo hệ thống sẵn sàng.

Muốn kiểm tra thêm nguyên nhân kill:

```bash
docker inspect CONTAINER_ID \
  --format 'exit={{.State.ExitCode}} oomKilled={{.State.OOMKilled}} error={{.State.Error}}'
```

`OOMKilled=true` là bằng chứng hữu ích khi nghi thiếu bộ nhớ; cần kết hợp giới hạn tài nguyên, events và logs để hiểu nguyên nhân đầy đủ. `State.Error` có thể rỗng ngay cả khi ứng dụng đã thất bại, vì lỗi ứng dụng thường xuất hiện trong stderr/log thay vì metadata lỗi khởi chạy của Engine.

### 8.2. Đọc health status và lịch sử healthcheck

Với container `api` có `healthcheck`:

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}'
```

`healthy`, `unhealthy` và `starting` là các trạng thái healthcheck phổ biến. Trong những container **không khai báo healthcheck**, `.State.Health` có thể không tồn tại; biểu thức có nhánh `else` tránh lỗi khi đọc field vắng mặt.

Để điều tra vì sao healthcheck thất bại:

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

Các bản ghi healthcheck có thể cho biết command, exit code, thời gian chạy và output gần đây. **Không đăng nguyên logs/inspect lên kênh công khai**: healthcheck command hoặc output đôi khi làm lộ endpoint nội bộ, đường dẫn secret hay thông tin ứng dụng.

**Không nhầm:** `.State.Health.Status=healthy` chỉ có nghĩa healthcheck đã thành công; không bảo đảm request thật qua reverse proxy hoặc truy vấn DB dùng đúng account. Một container có `State.Status=running` mà `State.Health.Status=unhealthy` vẫn có PID chính đang sống.

### 8.3. Đọc labels để xác định project và service

Compose gắn metadata labels vào container. Hai nhãn đặc biệt hữu ích là:

- `com.docker.compose.project`: tên Compose project.
- `com.docker.compose.service`: tên service mà container thuộc về.

Đọc nhãn:

```bash
docker inspect CONTAINER_ID \
  --format '{{index .Config.Labels "com.docker.compose.project"}}'

docker inspect CONTAINER_ID \
  --format '{{index .Config.Labels "com.docker.compose.service"}}'
```

Với API của lab, kỳ vọng lần lượt là `observe-lab` và `api`. Với `task` hoặc `faulty`, giá trị service sẽ khác. Các nhãn Compose khác có thể cho biết container-number, config hash hoặc một số metadata nội bộ; **không viết automation phụ thuộc vào mọi nhãn nội bộ đều cố định qua mọi phiên bản CLI**.

Labels giúp kiểm tra một container có đúng thuộc project/service dự kiến hay không, nhất là khi nhiều project chứa service cùng tên `api` trên một daemon.

### 8.4. Đọc image, restart policy, mạng và mount

```bash
docker inspect CONTAINER_ID \
  --format 'image={{.Config.Image}} restart={{.HostConfig.RestartPolicy.Name}}'

docker inspect CONTAINER_ID \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect CONTAINER_ID \
  --format '{{json .Mounts}}'
```

`.Config.Image` cho biết image lúc container được tạo; nếu vừa sửa tag trong `compose.yaml` nhưng chưa recreate, nó vẫn có thể là image cũ. `.HostConfig.RestartPolicy.Name` là policy của Docker Engine trên container. `.NetworkSettings.Networks` cho biết network và địa chỉ trong phạm vi Docker Engine; `.Mounts` cho biết loại mount, nguồn, đích và quyền.

Trong lab, API có mount tên logic `scratch_data`, thường được Compose đặt thành named volume thật `observe-lab_scratch_data`. Quan sát volume:

```bash
docker volume inspect observe-lab_scratch_data
```

Không mặc định đường dẫn `Mountpoint` từ Docker Engine là thư mục host có thể sửa trực tiếp; với Docker Desktop, dữ liệu volume có thể nằm trong VM. Khi cần đọc/backup dữ liệu, dùng một container phù hợp hoặc công cụ backup có kiểm soát thay vì thao tác trực tiếp vào thư mục nội bộ daemon.

### 8.5. Khi cần JSON đầy đủ và những gì không nên in

```bash
docker inspect CONTAINER_ID
```

Lệnh trên có thể trả rất nhiều dữ liệu, bao gồm network details, mounts và **các biến môi trường container đã lưu**. Trong môi trường có secrets, tránh in/sao chép toàn bộ kết quả vào log CI/ticket. Ưu tiên `--format` chỉ lấy trường cần thiết và che giá trị nhạy cảm. `docker compose config` cũng có thể chứa environment đã nội suy; cấu hình hiệu lực không phải một tài liệu công khai mặc định.

## 9. `docker ps` khác gì `docker compose ps`?

`docker ps` là lệnh **Docker Engine** và kiểm kê container trên **daemon hiện tại**, không giới hạn vào Compose project. Nó có thể thấy:

- Container do Compose project `observe-lab` tạo.
- Container của các Compose project khác.
- Container tạo trực tiếp bằng `docker run` hoặc bởi công cụ khác trên cùng Docker Engine.

```bash
docker ps
docker ps -a
```

Trong khi đó:

```bash
docker compose -p observe-lab -f compose.yaml ps -a
```

chỉ xem container thuộc **project `observe-lab`** theo phạm vi Compose. Khi có nhiều stack chạy chung một daemon, dùng `docker ps -a` đơn thuần có thể gây nhiễu và làm bạn sửa nhầm container. Hãy lọc bằng labels:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=observe-lab"

docker ps -a \
  --filter "label=com.docker.compose.project=observe-lab" \
  --filter "label=com.docker.compose.service=api"
```

Lệnh thứ nhất lấy container của project; lệnh thứ hai giới hạn vào `api`. Labels hữu ích ngay cả khi bạn không còn nhớ chính xác thư mục Compose file, nhưng vẫn phải xác nhận đúng Docker context và ownership trước bất kỳ thao tác thay đổi/xóa nào.

### `docker compose ls` không thay cho `docker ps -a`

`docker compose ls` chỉ nhóm các tài nguyên **được nhận diện là project Compose**. Nó không phải danh sách mọi container, mọi process hoặc mọi image trên daemon. Ngược lại, `docker ps -a` không tự giải thích toàn bộ cấu trúc service, profile, secrets hay cách các Compose file được ghép. Muốn hiểu “container này thuộc đâu”, dùng **labels** và so với đúng Compose project.

## 10. Output JSON cho script, báo cáo CI và kiểm kê

Nếu cần tự động hóa, dùng JSON thay vì parse bảng bằng khoảng trắng:

```bash
docker compose -p observe-lab -f compose.yaml ps -a --format json
docker compose ls --all --format json
```

Tùy phiên bản Compose, `ps --format json` có thể biểu diễn mỗi container bằng một object với những trường kiểu như project, service, name, state, health, exit code và port publishers; `ls --format json` chứa metadata project. **Hình dạng chính xác và cách gom JSON cần được xác minh trên phiên bản CLI đang dùng.** Không giả định mọi phiên bản sẽ in một JSON array hoặc JSON Lines giống nhau nếu chưa thử parser.

Trong Bash CI, một kịch bản đơn giản:

```bash
set -eu

docker compose -p observe-lab -f compose.yaml config --quiet
docker compose -p observe-lab -f compose.yaml ps -a --format json
docker compose ls --all --format json
```

Đây chỉ là **thu bằng chứng**, chưa phải assertion trạng thái. Để kiểm thử CI chính xác, script cần đọc JSON theo schema được xác minh, kiểm tra số lượng container dự kiến, trạng thái/health/exit code và trả mã lỗi khác `0` nếu không đạt. Không đánh dấu job xanh chỉ vì lệnh `ps` hoặc `ls` trả exit code `0`: các lệnh đó có thể thành công khi liệt kê **một container lỗi**.

### Vì sao không nên dựa vào tên container mặc định?

Compose có thể đặt tên container theo project, service và replica index, nhưng quy ước tên có thể thay đổi theo CLI, phiên bản hoặc cấu hình custom. Khi container được recreate, **container ID chắc chắn là một đối tượng mới**; nếu bạn giữ ID cũ trong script, `docker inspect` sẽ kiểm tra container không còn tồn tại.

Với automation, ưu tiên truy xuất ID động bằng `docker compose ps -a -q SERVICE` hoặc lọc theo labels, và đặt trước guard kiểm tra kết quả có đúng số lượng kỳ vọng. Khi scale nhiều replica, mỗi service sẽ có nhiều ID; đừng lấy ID đầu tiên rồi tuyên bố đại diện cho cả service.

## 11. Dùng trạng thái và logs để phân biệt lỗi vận hành với lỗi ứng dụng

`ps` và `inspect` cho biết container **đang ở trạng thái nào**; `logs` giúp hiểu **điều gì dẫn tới trạng thái đó**:

```bash
docker compose -p observe-lab -f compose.yaml logs --tail=50 api
docker compose -p observe-lab -f compose.yaml logs --tail=50 task
docker compose -p observe-lab -f compose.yaml logs --tail=50 faulty
```

| Quan sát | Diễn giải ban đầu | Bước tiếp theo |
| --- | --- | --- |
| `api Up (healthy)` | Process chạy và health endpoint đạt | Thử `curl /health` hoặc kiểm thử nghiệp vụ qua entrypoint đúng. |
| `api Up (unhealthy)` | PID vẫn chạy, healthcheck liên tiếp fail | Inspect health log, app logs, cổng nội bộ, dependency. |
| `task Exited (0)` | Tác vụ một lần kết thúc bình thường | Xác minh output/side effect mong muốn; không restart vô cớ. |
| `faulty Exited (23)` | Lỗi được mô phỏng bởi chương trình | Xem stderr, command, exit code. |
| `Restarting` | Docker Engine đang thử start lại theo policy | Kiểm tra exit code, RestartCount và lỗi lặp. |
| `Created` nhưng không chạy | Container được tạo nhưng start chưa thành công/chưa gọi start | Xem lỗi start và cấu hình runtime. |
| Không thấy service trong `ps -a` | Chưa có container hoặc đang nhìn sai project/daemon | Xem `config --services`, `-p`, `-f`, profile và Docker context. |

### Healthcheck khác liveness và nghiệp vụ

Một ứng dụng có thể trả `GET /health` 200 dù database của nó không kết nối được. Khi đó Docker vẫn báo `healthy`, nhưng luồng tạo đơn hàng có thể lỗi. Vì vậy quy trình quan sát tốt phân cấp:

```text
Container exists?     → compose ps -a / docker inspect
Process running?      → State.Status / Running
Healthcheck passing?  → State.Health.Status / Health.Log
Service reachable?    → port / DNS / HTTP / TCP probe
Business flow correct?→ request + database/queue state readback
```

Đặt healthcheck có nghĩa, nhưng đừng biến nó thành một giao dịch ghi dữ liệu chạy mỗi vài giây. Với stack có database hoặc queue, healthcheck nên phản ánh readiness phù hợp và phép thử tích hợp nên kiểm tra riêng những luồng nghiệp vụ có side effect.

## 12. Chuyển trạng thái và vòng đời container khi restart, recreate, down

Các lệnh vận hành có tác động khác nhau đến kết quả quan sát:

| Thao tác | Tác động thường gặp lên container | Bạn sẽ thấy gì? |
| --- | --- | --- |
| `docker compose stop api` | Dừng container hiện tại nhưng không xóa | `ps` mặc định có thể ẩn; `ps -a` thấy `Exited`. |
| `docker compose start api` | Chạy lại container đã dừng | ID container thường giữ nguyên; state chuyển lại `running`. |
| `docker compose restart api` | Dừng rồi start container hiện tại | Không nạp lại YAML/env mới; healthcheck cần warm-up lại. |
| `docker compose up -d api` | Hội tụ cấu hình service; có thể recreate khi cấu hình/image thay đổi | ID có thể đổi nếu container được recreate. |
| `docker compose up -d --force-recreate api` | Buộc tạo lại container | ID mới; dữ liệu chỉ trong writable layer cũ không tự được mang sang. |
| `docker compose rm task` | Gỡ container đã dừng của service được chỉ định | Không còn thấy `task` trong `ps -a`. |
| `docker compose down` | Dừng và gỡ container/network project | `ps -a` không còn container project; `ls` thường không còn project. |
| `docker compose down --volumes` | Ngoài tác động của `down` còn xóa một số volume managed | **Có thể xóa dữ liệu bền vững**; không dùng để “làm sạch trạng thái quan sát”. |

Sau khi hoàn tất các phép thử lab, thực hiện:

```bash
docker compose -p observe-lab -f compose.yaml down
docker compose ls --all
docker volume inspect observe-lab_scratch_data
```

Với lab không thay đổi project/volume name, named volume `observe-lab_scratch_data` thường vẫn còn sau `down` thông thường. Đừng hiểu việc `docker compose ls --all` không còn hiển thị project là dữ liệu volume đã bị xóa. Nếu muốn dọn volume test, phải xác minh **đúng Docker daemon, project, tên volume và việc được phép mất dữ liệu** trước khi chạy lệnh xóa.

**Không dùng `docker system prune` hoặc `docker volume prune` để giải quyết lỗi “không thấy project trong ls”.** Những lệnh đó có phạm vi toàn daemon, có thể ảnh hưởng tài nguyên của project khác.

## 13. Ma trận khắc phục sự cố khi đọc trạng thái Compose

| Triệu chứng | Nguyên nhân có thể | Hành động chẩn đoán |
| --- | --- | --- |
| `docker compose ls` không hiển thị stack dự kiến | Sai Docker context hoặc project đã stop/down | `docker context show`, `ls --all`, kiểm tra đúng daemon. |
| `docker compose ps` trống nhưng `config --services` có service | Chưa tạo container, đã stop, hoặc service thuộc profile chưa chạy | `ps -a`, `up` có chủ đích nếu được phép. |
| `ps` không có job vừa chạy | Job đã `exited` và mặc định bị ẩn | `docker compose ps -a task`, logs và exit code. |
| `ps -a` thấy `Exited (0)` nhưng CI báo lỗi | Job thoát bình thường nhưng assertion nghiệp vụ không đạt | Đọc output và kiểm tra dữ liệu thực; không xem exit code 0 là bằng chứng đầy đủ. |
| `ps -a` thấy `Exited (23)` | Ứng dụng/script chủ động trả lỗi | Logs và inspect `State.ExitCode`; tìm lệnh gây lỗi. |
| `api running` nhưng HTTP không tới được | App chỉ bind loopback trong container, port mapping sai hoặc network/firewall | `docker compose port`, logs, URL và bind address. |
| `api running` nhưng `unhealthy` | Endpoint health sai, timeout, dependency lỗi hoặc chưa qua start period | `inspect .State.Health.Log` và logs app; không suy rằng Engine sẽ tự restart. |
| Tên container trong tài liệu không tồn tại | Container đã recreate, tên thay đổi hoặc khác project | Dùng `ps -a -q SERVICE` để lấy ID mới. |
| `docker ps -a` thấy container lạ | Đây là danh sách toàn Docker daemon, không chỉ Compose project | Lọc label `com.docker.compose.project`. |
| Hai service tên `api` ở hai stack | Cùng service name nhưng project khác nhau | Xem `-p`, label `com.docker.compose.project` và Docker context. |
| `docker compose ps --services` chỉ một tên nhưng có ba replica | Tùy chọn trả tên service, không phải số container | `ps -a -q api` và inspect container numbers. |
| `ls --all` không còn project sau `down` nhưng volume vẫn tồn tại | Container/project resources đã gỡ, named volume còn | `docker volume inspect` trên đúng project volume. |
| `ps -a --format json` không parse được như script dự đoán | Phiên bản CLI/kiểu JSON khác giả định | Kiểm tra output thực và parser theo schema; không parse bảng thủ công. |
| `OOMKilled=false` nhưng container exit nonzero | Lỗi ứng dụng, signal hoặc nguyên nhân khác | Logs, exit code, `State.Error`, thời điểm và events. |
| `docker compose restart` xong nhưng env vẫn cũ | Restart không recreate container theo YAML đã sửa | `docker compose config` và `up -d` để apply cấu hình có kiểm soát. |
| Volume/port trong `ps` khác file vừa sửa | Container hiện tại tạo từ model cũ | So sánh `docker compose config` với `docker inspect` của container thực. |
| Không thấy lệnh `ps` trả lỗi nhưng ứng dụng vẫn không phục vụ | `ps` chỉ truy xuất trạng thái Engine, không phải business test | Gọi endpoint qua đường client thật, kiểm tra readiness và dữ liệu. |

### Quy trình xử lý có thứ tự

```bash
# 1. Chắc chắn đang nhìn đúng Docker daemon.
docker context show
docker compose ls --all

# 2. Chắc chắn file/project đúng và Compose model hợp lệ.
docker compose -p observe-lab -f compose.yaml config --quiet

# 3. Xem cả container đã dừng, rồi thu hẹp service.
docker compose -p observe-lab -f compose.yaml ps -a
docker compose -p observe-lab -f compose.yaml ps -a api

# 4. Xem logs của service cần điều tra.
docker compose -p observe-lab -f compose.yaml logs --tail=80 api

# 5. Lấy ID cho inspect state/health/mount/network.
docker compose -p observe-lab -f compose.yaml ps -a -q api
```

Đừng bắt đầu bằng xóa container hoặc volume. **Quan sát trước, nhận diện đúng đối tượng, sau đó mới chọn thao tác khắc phục**. Khi môi trường có database, queue và secrets, sai project/daemon có thể gây mất dữ liệu hoặc truy cập nhầm hệ thống thật.

## 14. Dùng quan sát trong CI mà không biến “trạng thái tốt” thành kết luận sai

Với test tích hợp, một chuỗi kiểm tra tối thiểu:

1. **Xác nhận daemon và project test riêng.** Không dùng Docker context production; tên project phải đủ duy nhất để không đụng stack khác trên cùng daemon.
2. **Đọc cấu hình hiệu lực:** `docker compose -p ... -f ... config --quiet` trước khi tạo container.
3. **Khởi động các service mong đợi:** `docker compose up -d`; nếu cần readiness, chờ healthcheck bằng một cơ chế có timeout thay vì chỉ ngủ cố định.
4. **Ghi nhận container thực:** `ps -a --format json`, đếm theo service, kiểm tra state/health/exit code.
5. **Chạy bài test nghiệp vụ:** gọi API qua gateway hoặc chạy one-off tester, đối chiếu kết quả và dữ liệu. Không chỉ kiểm tra `ps`.
6. **Thu logs và trạng thái khi lỗi:** cần cả container `exited` để đọc exit code; không đưa secrets vào artifacts.
7. **Cleanup đúng phạm vi:** dùng project name của job; giữ hoặc xóa volume test theo chính sách, không prune toàn daemon.

Ví dụ phần **thu thông tin**, không phải assertion đầy đủ:

```bash
docker compose -p observe-lab -f compose.yaml config --quiet
docker compose -p observe-lab -f compose.yaml up -d
docker compose -p observe-lab -f compose.yaml ps -a --format json
docker compose -p observe-lab -f compose.yaml logs --tail=50 api
```

Lệnh `up -d` có thể trả mã `0` trước khi healthcheck hoàn tất. Lệnh `ps` có thể trả mã `0` dù `task` exit và một container `faulty` đã thất bại. Test CI cần assertion rõ cho **service daemon còn running/healthy**, **job một lần exit 0**, và **business flow đúng**; mỗi loại có điều kiện pass khác nhau.

Một pattern phổ biến là **fail-closed**: nếu không tìm được đúng container ID, số lượng replica không khớp, health status chưa đạt trong deadline hoặc job exit code khác dự kiến, CI phải báo lỗi và lưu đủ bằng chứng. Nhưng vẫn cần tránh đọc/hiển thị environment và secrets trong log công khai.

### Quan sát khi scale nhiều replica

Khi API được scale, `docker compose ps -a api` có thể trả nhiều container với các trạng thái khác nhau: hai `healthy`, một `restarting` hoặc `unhealthy`. **Trạng thái tổng hợp ở `ls` không có đủ độ chi tiết** để quyết định toàn bộ backend đã sẵn sàng.

Trong CI, cần tính riêng số lượng container đang tồn tại, số lượng running, số lượng healthy và endpoint thật mà client sử dụng. Một gateway có thể vẫn gửi traffic tới replica lỗi nếu upstream discovery không cập nhật. Kết quả E2E quan trọng hơn việc chỉ nhìn tất cả container có tên trong `ps`.

## 15. Checklist và câu hỏi tự kiểm tra

- [ ] Phân biệt **`docker compose ps`** (container/service của một project) với **`docker compose ls`** (danh sách Compose project trên daemon).
- [ ] Biết **`docker ps`** nhìn toàn daemon, không tự giới hạn theo Compose project.
- [ ] Khi không thấy container lỗi/job đã xong, nhớ dùng `docker compose ps -a`.
- [ ] Hiểu `docker compose config --services` là định nghĩa service trong cấu hình, không phải danh sách container đang chạy.
- [ ] Biết trạng thái `running`, `exited`, `restarting` khác với health `starting`/`healthy`/`unhealthy`.
- [ ] Không xem job `Exited (0)` là thất bại chỉ vì container không còn chạy.
- [ ] Không xem `healthy` là bằng chứng mọi nghiệp vụ đều thành công.
- [ ] Biết dùng `ps -a -q SERVICE` lấy ID đúng của container đã dừng.
- [ ] Có thể đọc `State.Status`, `State.ExitCode`, `State.OOMKilled`, `RestartCount` và `State.Health.Status` từ `docker inspect`.
- [ ] Biết dùng labels `com.docker.compose.project` và `com.docker.compose.service` để kiểm chứng ownership container.
- [ ] Có thể đọc `.Mounts`, `.NetworkSettings.Networks`, `.Config.Image` và restart policy của container thật.
- [ ] Phân biệt `docker compose port` (mapping) với phép thử HTTP hoặc TCP thực tế.
- [ ] Nhận thức rằng `docker compose ls --all` không bảo đảm liệt kê named volume còn sót sau `down`.
- [ ] Khi viết CI, ưu tiên `--format json` và kiểm tra schema thực thay vì parse cột bảng.
- [ ] Không chạy `down --volumes`/`prune` để khắc phục vấn đề quan sát khi chưa xác minh tài nguyên được phép xóa.

**Câu hỏi 1:** `docker compose ps` không hiển thị `task`, nhưng `docker compose ps -a` cho thấy `Exited (0)`. Có nghĩa task thất bại không? **Không.** Đây thường là kết thúc bình thường của job một lần; cần kiểm tra output và hệ quả nghiệp vụ nếu có.

**Câu hỏi 2:** `docker compose ls` không thấy project `observe-lab` sau khi mọi container đã dừng, nhưng bạn chưa dùng `down`. Phải kiểm tra gì tiếp? **Dùng `docker compose ls --all` và `docker compose -p observe-lab -f compose.yaml ps -a`**, đồng thời xác nhận Docker context.

**Câu hỏi 3:** Vì sao `docker compose config --services` có tên `faulty` nhưng `docker compose ps -a` không có nó ở lần khởi động baseline? **Vì `faulty` mới là định nghĩa trong file, thuộc profile tùy chọn và chưa được tạo thành container.**

**Câu hỏi 4:** `api` hiển thị `Up (healthy)`, nhưng một request đặt hàng vẫn trả `503`. Có mâu thuẫn không? **Không.** Healthcheck có thể chỉ kiểm tra HTTP `/health` mà không xác minh database, quyền hoặc logic nghiệp vụ.

**Câu hỏi 5:** Bạn muốn biết một container có thật sự thuộc project `observe-lab` hay không. Nên xem gì? **Labels `com.docker.compose.project` và `com.docker.compose.service`** qua `docker inspect` hoặc filter của `docker ps`.

**Câu hỏi 6:** Container `faulty` báo `Exited (23)`. Có thể kết luận đó là OOM không? **Không.** Lab cố tình exit code `23`; với trường hợp thật cần logs, `OOMKilled`, exit code và sự kiện Engine.

**Câu hỏi 7:** `docker compose down` đã gỡ container, nhưng `docker volume inspect observe-lab_scratch_data` vẫn trả thông tin. Có bất thường không? **Không.** Named volume thường được giữ qua `down` mặc định; vòng đời container và dữ liệu là hai lớp khác nhau.

**Câu hỏi 8:** Tại sao CI không nên kiểm tra thành công chỉ bằng exit code `0` của lệnh `docker compose ps`? **Vì lệnh liệt kê có thể thành công ngay cả khi container bên trong đang `exited` hoặc `unhealthy`.** CI phải parse trạng thái, health, exit code và chạy kiểm thử nghiệp vụ.

**Kết luận:** Để đọc trạng thái Docker Compose chính xác, bắt đầu bằng **`docker compose ls` để tìm project**, rồi dùng **`docker compose ps -a` để xem từng container**, và **`docker inspect` để xác minh state, health, exit code, labels, network, mounts**. `docker ps` bổ sung góc nhìn toàn daemon; logs và phép thử HTTP/SQL bổ sung bằng chứng nguyên nhân và nghiệp vụ. Phân biệt các lớp này giúp phát hiện service chưa chạy, job đã hoàn tất, container bị lỗi hoặc sai Docker context mà không cần xóa tài nguyên và không đánh đồng “container khỏe” với “ứng dụng đúng”.
