# Giới hạn CPU, bộ nhớ và số tiến trình theo khả năng triển khai

Trong chương **Quy mô và tài nguyên**, Docker Compose không chỉ mô tả những container nào cần chạy mà còn cho phép người vận hành khai báo **ngân sách tài nguyên** của từng service: dùng tối đa bao nhiêu CPU, tối đa bao nhiêu bộ nhớ, và được tạo bao nhiêu tiến trình/luồng. Những giới hạn này rất hữu ích khi dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo: một tác vụ xử lý quá nhiều dữ liệu không nên làm cả máy phát triển mất phản hồi, một worker lỗi không nên sinh tiến trình vô hạn, và nhiều replica cần được tính toán tổng sức chứa trước khi nhân bản.

Tuy nhiên, **khai báo được trong Compose YAML không đồng nghĩa kernel đang thực thi giới hạn**. Kết quả phụ thuộc Docker Compose CLI, Docker Engine, loại container, chế độ rootless, cgroups của Linux, môi trường Docker Desktop hoặc nền tảng triển khai khác. Ví dụ, `cpus: "0.50"` giới hạn ngân sách CPU của một container khi runtime hỗ trợ, còn `cpu_shares` chỉ là **trọng số tương đối khi tranh chấp CPU**, không phải giới hạn cứng. `mem_limit` là ranh giới bộ nhớ được áp dụng theo cơ chế runtime; `mem_reservation` không bảo đảm luôn có sẵn từng ấy RAM. `pids_limit` kiểm soát số tác vụ Linux được tạo trong container/cgroup, không phải số request HTTP hay số replica Compose.

Bài học hướng dẫn cách đọc chính xác từng cấu hình, xác minh qua **`docker compose config` → `docker inspect` → cgroup runtime → `docker stats`**, rồi thực hành trên stack **Python API + PostgreSQL + probe tạo tải có kiểm soát**. Lab có network, named volume, secret và healthcheck để thấy giới hạn tài nguyên ảnh hưởng thế nào tới ứng dụng nhiều container. Bạn cũng sẽ học cách chọn giới hạn an toàn, xử lý OOM/CPU throttling/không tạo được process, và không nhầm scale replica với tài nguyên của một container.

## 1. Ba câu hỏi phải trả lời trước khi đặt giới hạn

Giới hạn CPU, bộ nhớ và PID không cùng một loại bảo đảm:

| Câu hỏi | Ví dụ cấu hình | Ý nghĩa |
| --- | --- | --- |
| **Giới hạn cứng nào cần áp dụng?** | `cpus: "0.50"`, `mem_limit: 192m`, `pids_limit: 64` | Runtime cố gắng giới hạn mức tiêu thụ theo cgroup/Engine hỗ trợ. |
| **Mức ưu tiên/đề xuất nào cần có?** | `cpu_shares: 512`, `mem_reservation: 96m` | Ảnh hưởng ưu tiên hoặc áp lực tài nguyên; **không** tương đương quota cứng. |
| **Nền tảng đích có thực thi không?** | Linux Engine + cgroup v2, Docker Desktop VM, rootless, Swarm… | Phải xem giới hạn sau khi tạo container và quan sát hành vi thực tế. |

Giả sử bạn dành 0,5 CPU và 192 MiB cho một API. Điều đó **không có nghĩa** API luôn được cấp một nửa lõi CPU vật lý hoặc luôn được giữ sẵn 192 MiB RAM. CPU quota đặt một mức trần tiêu thụ trung bình theo cơ chế scheduler/cgroup; máy đang quá tải vẫn có thể khiến ứng dụng được phục vụ chậm hơn. Giới hạn memory đặt một ranh giới kiểm soát sử dụng; khi ứng dụng không thu hồi được bộ nhớ dưới áp lực, nó có thể bị OOM-kill.

### Các lớp cấu hình và thực thi

~~~mermaid
flowchart TD
    Y["Compose YAML<br/>cpus / mem_limit / pids_limit"]
    C["docker compose config<br/>Đọc và chuẩn hóa mô hình"]
    E["Docker Engine<br/>Tạo container và HostConfig"]
    K["Kernel / cgroups / runtime<br/>Thực thi quota, memory, PID"]
    O["Quan sát ứng dụng<br/>docker stats / inspect / logs"]
    Y --> C --> E --> K --> O
    C -.->|"YAML hợp lệ chưa đủ"| O
    K --> P{"Giới hạn có hiệu lực?"}
    P -->|"Có"| T["Đo tải và điều chỉnh"]
    P -->|"Không / không chắc"| R["Kiểm tra Engine, rootless, cgroups<br/>và khả năng nền tảng"]
~~~

**Không đánh dấu PASS chỉ vì `docker compose config -q` trả 0.** Nó giúp kiểm tra cách Compose hiểu YAML; nó không thử tăng bộ nhớ tới ngưỡng, không xác nhận controller của kernel có được cấp quyền và không chứng minh một môi trường triển khai khác sẽ áp dụng cùng quy tắc.

## 2. CPU: quota, trọng số và ghim lõi là ba cơ chế khác nhau

### 2.1. Giới hạn CPU bằng `cpus`

Ví dụ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    cpus: "0.50"
~~~

Với Docker Compose/Engine hỗ trợ, `cpus: "0.50"` thể hiện ngân sách tối đa tương đương **0,5 CPU** cho container. Một tiến trình luôn muốn tính toán có thể bị **CPU throttling** khi tiêu thụ hết quota trong chu kỳ được kernel quản lý.

- `cpus: "1.0"`: tương đương tối đa khoảng một CPU theo quota.
- `cpus: "2.0"`: có thể sử dụng tới tổng tương đương hai CPU, nếu host/VM thực sự có năng lực và cgroup hỗ trợ.
- `cpus: "0.25"`: ngân sách nhỏ, thích hợp để thử ảnh hưởng của throttling với worker đơn giản.

**Không đọc đây là “một core vật lý dành riêng”.** Quota CPU là trần thời gian chạy, không bảo đảm core riêng, không pin CPU và không cam kết độ trễ. Một container có nhiều thread có thể chạy song song trong thời gian ngắn, rồi bị throttle khi đã dùng hết quota.

### 2.2. `cpu_shares` chỉ là trọng số tương đối

~~~yaml
services:
  api:
    cpu_shares: 512
~~~

`cpu_shares` định nghĩa mức ưu tiên tương đối khi những container cùng tranh chấp CPU theo khả năng runtime. Nó **không cấm** container sử dụng nhiều CPU hơn một con số cố định khi host đang rảnh.

Ví dụ: hai container có shares 512 và 1024 có thể được phân phối CPU theo tỷ lệ tương đối khi thực sự tranh chấp cùng loại tài nguyên. Kết quả còn phụ thuộc cgroup hierarchy, tác vụ, CPU affinity và scheduler; không suy ra tỷ lệ ổn định 1:2 cho mọi tải/host.

Để nói “container không được dùng trung bình quá khoảng 0,5 CPU”, `cpus`/CPU quota phù hợp hơn `cpu_shares`. Trong môi trường cần fairness giữa nhiều service, có thể dùng cả hai theo chính sách rõ ràng, nhưng vẫn phải đo kết quả.

### 2.3. Các tham số CPU khác

Compose có thể hỗ trợ một số trường liên quan:

| Trường | Vai trò | Cần tránh nhầm |
| --- | --- | --- |
| `cpus` | Giới hạn số CPU tương đương | Không phải số core vật lý được cấp riêng. |
| `cpu_shares` | Trọng số ưu tiên khi CPU tranh chấp | Không phải CPU hard limit. |
| `cpu_period` | Chu kỳ CFS quota trong cấu hình Linux phù hợp | Cần hiểu scheduler; không chỉnh chỉ vì “nhanh hơn”. |
| `cpu_quota` | Tổng thời gian CPU cho phép trong một period | Nếu dùng cùng `cpus`, tránh tạo giới hạn mâu thuẫn. |
| `cpuset` | Tập CPU logic được phép chạy | Không bảo đảm CPU đó luôn rảnh hoặc tồn tại trên mọi máy. |
| `deploy.resources.limits.cpus` | Khai báo giới hạn dưới mô hình Deploy | Mức hỗ trợ phụ thuộc nền tảng/Compose implementation. |

Ví dụ kỹ thuật tương đương ý tưởng CPU quota trên Linux với một chu kỳ cụ thể:

~~~yaml
services:
  api:
    cpu_period: 100000
    cpu_quota: 50000
~~~

Nó mô tả khoảng 50.000 microseconds CPU trong 100.000 microseconds chu kỳ ở nơi runtime áp dụng quy tắc này. **Không đưa đồng thời ví dụ này và `cpus: "0.50"` vào lab chính** để tránh hai nguồn cấu hình quota khó bảo trì. Với đa số stack dev/test, dùng `cpus` rõ ràng hơn.

## 3. Bộ nhớ: hard limit, soft reservation và swap

### 3.1. `mem_limit`: giới hạn bộ nhớ

~~~yaml
services:
  api:
    mem_limit: 192m
~~~

`mem_limit` đặt giới hạn bộ nhớ cho container qua Docker Engine/cgroups khi hỗ trợ. Khi ứng dụng dùng vượt ngưỡng và kernel không thể thu hồi đủ trang bộ nhớ trong phạm vi cgroup, tiến trình có thể bị **OOM-kill**, container có thể thoát hoặc một tiến trình con bị kill.

Cần phân biệt:

- **Khai báo giới hạn** không đồng nghĩa container được cấp sẵn từng ấy RAM.
- **RSS của một tiến trình** không luôn bằng tổng memory được cgroup tính, vì page cache, memory mapped files và nhiều thành phần khác có thể ảnh hưởng.
- Một service có thể bị OOM dù một lần `docker stats` trước đó thấy sử dụng chưa chạm ngưỡng; có thể có spike ngắn giữa các lần quan sát.
- Khi memory bị giới hạn quá thấp, PostgreSQL, JVM, Node.js hoặc Python có thể khởi động được nhưng lỗi khi chạy tác vụ thực tế.

Đặt memory limit phải dựa trên **đo tải, peak, cache/buffer và phương án xử lý lỗi**, không chỉ dựa vào dung lượng image hoặc mức tiêu thụ lúc idle.

### 3.2. `mem_reservation`: không phải hard limit hay bảo đảm giữ RAM

~~~yaml
services:
  api:
    mem_limit: 192m
    mem_reservation: 96m
~~~

`mem_reservation` là một cơ chế **soft reservation/soft limit** có ý nghĩa tùy theo runtime và mức độ memory pressure. Nó không bảo đảm kernel “giữ riêng” 96 MiB cho API, cũng không tự bắt API dừng ở 96 MiB. Container vẫn có thể dùng nhiều hơn reservation, nhưng nên chịu ràng buộc của `mem_limit` khi đạt hard limit.

Không coi `mem_reservation` là một giá trị SLA về RAM luôn sẵn có. Cấu hình reservation trong một số nền tảng orchestration còn liên quan đến scheduling/admission control; cần biết cơ chế cụ thể của nền tảng đó thay vì áp nghĩa từ một môi trường khác.

### 3.3. `memswap_limit` và ảnh hưởng của swap

Trong một số cấu hình Linux Engine, giới hạn memory có thể được ghép với giới hạn **memory + swap**. Ví dụ tham khảo:

~~~yaml
services:
  api:
    mem_limit: 192m
    memswap_limit: 384m
~~~

Khi hỗ trợ và swap khả dụng, giá trị `memswap_limit` thường biểu thị **tổng memory và swap** cho container, chứ không phải thêm 384 MiB swap ngoài 192 MiB RAM. Khả năng thực thi còn phụ thuộc swap trên host/VM, cgroup controller và phiên bản Docker.

Đừng dùng swap như cách giải quyết chính cho memory leak. Swap có thể tránh crash trong một số tình huống nhưng làm tăng latency và khó dự đoán throughput. Trên môi trường test, bạn có thể thử chính sách swap khi cần, nhưng phải đo **độ trễ và khả năng chịu tải** của ứng dụng thật.

### 3.4. Chú ý OOM-kill và dữ liệu bền vững

Một process bị OOM-kill thường **không có cơ hội thực hiện graceful shutdown**. Đối với API/worker, các request hoặc job đang xử lý có thể bị gián đoạn; với database, cần cơ chế transaction/WAL/recovery thích hợp. Named volume giúp giữ dữ liệu đã được ghi bền vững theo semantics của DB, nhưng **không tự bảo đảm** job còn trong RAM được thực hiện lại hoặc mọi lần ghi chưa commit sẽ tồn tại.

Không sửa OOM bằng cách chạy `docker compose down --volumes`. Thao tác đó có thể xóa dữ liệu database mà không giải quyết nguyên nhân bộ nhớ.

## 4. `pids_limit`: giới hạn số process/thread, không phải số request

Trên Linux, một container có thể tạo process mới bằng fork/exec hoặc tạo thread. Cơ chế PID cgroup giới hạn số **task** được tính trong cgroup, thường bao gồm cả process và thread.

~~~yaml
services:
  worker:
    pids_limit: 64
~~~

Giới hạn này hữu ích để giảm tác động của lỗi tạo process/thread mất kiểm soát (ví dụ fork bomb), nhưng cần hiểu phạm vi:

- **Không tương đương** giới hạn `replicas` của Compose.
- **Không tương đương** số request HTTP đồng thời; một server event-loop có thể xử lý nhiều request với ít thread, trong khi JVM có thể tạo nhiều thread dù lượng request thấp.
- **Không phải** một giới hạn user account chung; nó được áp dụng theo cgroup/container hierarchy và còn chịu các giới hạn của host.
- Nếu ứng dụng cố tạo thêm task khi đã chạm limit, lời gọi tạo process/thread có thể thất bại, thường là lỗi kiểu `Resource temporarily unavailable` hoặc tương đương.
- Một container có nhiều subprocess, thread pool, database backends hoặc agent giám sát cần dư địa đủ lớn. Đặt `pids_limit: 8` cho một hệ thống phức tạp có thể khiến service lỗi ngẫu nhiên.

Giá trị không giới hạn như `-1` có thể được một số cấu hình/runtime chấp nhận, nhưng **không có nghĩa host không còn bất kỳ giới hạn hệ thống nào**. Trong lab này dùng số hữu hạn hợp lý để học quan sát, không tạo tải process bừa bãi.

## 5. Compose có hai nhóm cú pháp giới hạn tài nguyên

### 5.1. Trường trực tiếp dưới `services`

Với Docker Compose chạy các container thông thường, một cách khai báo rõ ràng là:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    cpus: "0.50"
    mem_limit: 192m
    mem_reservation: 96m
    pids_limit: 64
~~~

Đây là dạng dùng xuyên suốt lab vì dễ tìm trong mô hình service và đối chiếu với Docker Engine.

### 5.2. `deploy.resources` trong Compose Deploy Specification

Một cách thể hiện khác:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 192M
          pids: 64
        reservations:
          memory: 96M
~~~

Đây là **ví dụ riêng**, không được chép chồng thêm vào lab chính. `deploy.resources.limits` và `deploy.resources.reservations` diễn đạt giới hạn và tài nguyên đề xuất dưới cấu trúc deploy.

**Cẩn trọng về khả năng triển khai:**

- Compose Specification có phần Deploy Specification; **nền tảng triển khai có thể không hỗ trợ đầy đủ** các thuộc tính deploy. Không nên khẳng định mọi bản Compose local đều bỏ qua `deploy`, cũng không nên khẳng định mọi implementation đều thực thi giống nhau.
- Trên các bản Docker Compose CLI hiện đại, một số giá trị `deploy.resources` có thể được ánh xạ sang Docker Engine. Hãy **đọc kết quả sau khi container được tạo**, không dựa vào thông tin truyền miệng rằng “deploy luôn bị ignore”.
- Với Docker Swarm, `docker stack deploy` và giới hạn tài nguyên của orchestrator có cách vận hành/scheduling khác Compose local. Không dùng kết quả trong một CLI làm chứng cứ cho CLI kia.
- Nếu khai báo đồng thời `mem_limit` và `deploy.resources.limits.memory`, hoặc `cpus` và `deploy.resources.limits.cpus`, những giá trị liên quan **phải nhất quán** theo quy tắc Compose. Cách thực tế dễ review là **chọn một cách biểu diễn chủ đạo** cho môi trường mà bạn vận hành.
- Có thể có khác biệt với Windows containers, rootless, VM hay hệ thống không có controller tương ứng. Luôn kiểm tra runtime đích.

### Quy trình chọn kiểu cấu hình

| Bối cảnh | Hướng tiếp cận |
| --- | --- |
| Docker Compose local cho Linux containers, CI runner dùng Docker Engine | Có thể dùng `cpus`/`mem_limit`/`pids_limit` trực tiếp, rồi kiểm chứng Engine/cgroups. |
| Dự án đã chuẩn hóa `deploy.resources` | Giữ nhất quán với chuẩn dự án và xác minh khả năng thực thi trên từng nền tảng. |
| Docker Swarm hoặc orchestrator khác | Dùng giới hạn/scheduling theo đặc tả và công cụ triển khai tương ứng; không suy từ lab local. |
| Docker Desktop trên macOS/Windows | Giới hạn tác động lên Linux VM của Docker; cân nhắc ngân sách VM và file sharing. |
| Rootless Engine / môi trường bị hạn chế controller | Kiểm tra `docker info`, cgroup delegation, Engine warnings và cgroup thực tế. |

## 6. Quy trình kiểm chứng nhiều tầng

Khi đã khai báo giới hạn, làm lần lượt:

1. **Compose model:** `docker compose config -q` và `docker compose config` để xem cú pháp, nội suy, service config.
2. **Engine config:** `docker inspect` container để xem `HostConfig.Memory`, `HostConfig.NanoCpus`, `HostConfig.PidsLimit` và các trường phù hợp.
3. **Kernel/cgroup:** đọc các file quota/limit thực tế trong container Linux nếu được mount/được phép.
4. **Runtime measurement:** chạy workload có kiểm soát, xem `docker stats`, logs, trạng thái exit/OOM.
5. **Ứng dụng:** kiểm tra latency, error rate, readiness, số kết nối DB, hoạt động nghiệp vụ.
6. **Deployment environment:** lặp lại trên CI/Engine đích, không suy từ laptop.

| Bước | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| `config` | Compose hiểu cấu hình được khai báo | Kernel đang ép memory/CPU/PID limit. |
| `inspect HostConfig` | Engine đã nhận các giá trị tương ứng | Có tải đủ để đánh giá ứng dụng chịu giới hạn. |
| `/sys/fs/cgroup/*` | Controller đang phơi bày quota/limit tại cgroup cụ thể | Mọi workload thật đều thành công. |
| `docker stats` | Mẫu sử dụng CPU, memory, PIDs tại thời điểm quan sát | Peak nằm giữa hai lần lấy mẫu, nguyên nhân OOM chắc chắn. |
| App health/integration tests | Một số luồng nghiệp vụ hoạt động dưới tải đã chọn | Mức an toàn tuyệt đối trong production. |

**Đừng dùng một tầng để thay thế tất cả tầng còn lại.** Ví dụ, `docker stats` có thể hiển thị một giới hạn memory nhưng nếu không thử tải và kiểm tra OOM behavior, bạn vẫn chưa biết ứng dụng sẽ ra sao khi gặp peak.

## 7. Lab: API + PostgreSQL + probe tài nguyên có kiểm soát

Mục tiêu lab là:

- Dựng **service `api`** có giới hạn CPU/bộ nhớ/PIDs, trả HTTP response và healthcheck.
- Dựng **service `db`** có giới hạn riêng, secret password và named volume giữ dữ liệu.
- Dùng **service `probe`** với profile `tools` để tạo tải CPU, cấp phát khoảng 64 MiB bộ nhớ hoặc tạo vài process ngắn hạn **dưới limit**, không cố tình fork bomb/OOM.
- Quan sát giới hạn khai báo, những giá trị Engine nhận và thực tế kernel thể hiện.
- Thực hành điều chỉnh giới hạn/recreate rồi đo lại; phân biệt giới hạn **mỗi container** với ngân sách **toàn stack**.

### 7.1. Cấu trúc project

~~~text
compose-resource-lab/
├── compose.yaml
├── .env
├── api/
│   └── app.py
├── probe/
│   └── probe.py
└── secrets/
    └── db_password.txt
~~~

Cần Docker Engine/Docker Desktop đang chạy Linux containers, Docker Compose CLI v2, khả năng pull image `python:3.12-alpine` và `postgres:16-alpine`. Các cgroup/controller có thể khác giữa các máy; nếu một trường không được nền tảng hỗ trợ, hãy **ghi nhận giới hạn và cảnh báo**, không ép các lệnh phá hủy để “chứng minh”.

File `.env`:

~~~dotenv
API_HOST_PORT=8080
~~~

Đây là giá trị nội suy Compose cho host port. Nó không tự truyền vào mọi container như một environment variable runtime.

File `secrets/db_password.txt` được tạo **riêng cho lab**, chứa mật khẩu thử nghiệm mạnh, một dòng không rỗng; không tái sử dụng credential thật và không commit lên Git. Có thể thêm `secrets/` vào `.gitignore` của repository. Không in nội dung file trong log hoặc báo cáo.

### 7.2. API Python: endpoint đơn giản và kiểm tra DB qua TCP

Nội dung `api/app.py`:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


API_NAME = os.environ.get("API_NAME", "resource-lab-api")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health":
            ready = database_tcp_ready()
            self.send_json(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if path == "/info":
            self.send_json(200, {
                "api": API_NAME,
                "db_host": DB_HOST,
                "db_port": DB_PORT,
                "db_tcp_reachable": database_tcp_ready(),
            })
            return

        self.send_json(404, {"error": "not_found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API ready on container port 8000", flush=True)
    server.serve_forever()
~~~

`/health` chỉ kiểm tra TCP tới database. Nó **không thử đăng nhập SQL bằng mật khẩu**, không chứng minh schema đúng và không thay thế integration test thật. API dùng tên service `db` trên Compose network `backend`. Không cần publish PostgreSQL ra host.

### 7.3. Probe Python: đo cgroup và tạo tải hữu hạn

Nội dung `probe/probe.py`:

~~~python
import os
import subprocess
import sys
import time


MODE = os.environ.get("MODE", "info")


def read_cgroup(name):
    path = "/sys/fs/cgroup/" + name
    try:
        with open(path, "r", encoding="utf-8") as stream:
            return stream.read().strip()
    except OSError:
        return "(not available on this cgroup layout)"


def report():
    print("mode=" + MODE, flush=True)
    for key in (
        "cpu.max",
        "memory.max",
        "memory.current",
        "memory.events",
        "pids.max",
        "pids.current",
    ):
        print(key + "=" + read_cgroup(key), flush=True)


def cpu_test():
    deadline = time.monotonic() + 8
    value = 17
    while time.monotonic() < deadline:
        value = (value * 1103515245 + 12345) % 2147483647
    print("CPU test finished; checksum=" + str(value), flush=True)


def memory_test():
    chunks = []
    for _ in range(8):
        chunk = bytearray(8 * 1024 * 1024)
        for offset in range(0, len(chunk), 4096):
            chunk[offset] = 1
        chunks.append(chunk)
    print("Allocated/touched 64 MiB in short-lived probe", flush=True)
    time.sleep(5)
    print("memory.current=" + read_cgroup("memory.current"), flush=True)


def process_test():
    children = []
    try:
        for _ in range(6):
            children.append(
                subprocess.Popen([
                    sys.executable,
                    "-c",
                    "import time; time.sleep(5)",
                ])
            )
        print("Launched 6 short-lived child processes", flush=True)
        print("pids.current=" + read_cgroup("pids.current"), flush=True)
        for child in children:
            child.wait(timeout=10)
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


if __name__ == "__main__":
    report()

    if MODE == "info":
        print("No resource stress in info mode", flush=True)
    elif MODE == "cpu":
        cpu_test()
    elif MODE == "memory":
        memory_test()
    elif MODE == "processes":
        process_test()
    else:
        print("Unknown MODE; choose info/cpu/memory/processes",
              file=sys.stderr)
        sys.exit(2)

    print("Probe completed successfully", flush=True)
~~~

**Vì sao tải thử này tương đối an toàn cho môi trường học?**

- CPU loop có deadline **8 giây**, không chạy vô hạn.
- Memory test cấp phát/touch tổng **64 MiB**, thấp hơn `mem_limit: 128m` của probe; còn overhead của interpreter, nên vẫn phải xem giới hạn thực tế và không chạy trên host đang thiếu tài nguyên nghiêm trọng.
- Process test tạo **6 child processes**, chờ chúng thoát rồi cleanup, thấp hơn `pids_limit: 48`. Nó **không thử sinh 48 hoặc 480 tiến trình**.
- `MODE=info` là mặc định; không tạo stress nếu người học chỉ muốn xem cgroup.
- Script in **số liệu/quota**, không truy cập hoặc hiển thị secret DB.

Các đường `/sys/fs/cgroup/cpu.max`, `memory.max`, `pids.max` là ví dụ của **cgroup v2**. Trên máy dùng cgroup v1, các controller/file có thể nằm tại đường dẫn khác, như `cpu.cfs_quota_us`, `memory.limit_in_bytes` và `pids.max` trong từng cây controller. Trường hợp script in “not available” **không tự chứng minh Compose đã bỏ qua giới hạn**; cần đối chiếu Docker Engine/kernel layout.

### 7.4. `compose.yaml` cho lab

~~~yaml
name: resource-lab

services:
  db:
    image: postgres:16-alpine
    cpus: "1.0"
    mem_limit: 512m
    mem_reservation: 256m
    pids_limit: 128
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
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
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    cpus: "0.50"
    mem_limit: 192m
    mem_reservation: 96m
    pids_limit: 64
    environment:
      API_NAME: "resource-lab-api"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api/app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:${API_HOST_PORT:-8080}:8000"
    networks:
      - backend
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

  probe:
    image: python:3.12-alpine
    profiles:
      - tools
    user: "10001:10001"
    working_dir: /work
    command: ["python", "-u", "/work/probe.py"]
    cpus: "0.30"
    mem_limit: 128m
    mem_reservation: 64m
    pids_limit: 48
    environment:
      MODE: "info"
    volumes:
      - ./probe/probe.py:/work/probe.py:ro
    networks:
      - backend
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Giới hạn ở đây là **mỗi container**. Khi chỉ `db` và `api` chạy, probe chưa được tạo vì ở profile `tools`; tổng ngân sách trần đang khai báo là `1.0 + 0.50 = 1.50` CPU tương đương và `512 + 192 = 704 MiB` memory, **không phải tài nguyên được giữ riêng**. Khi probe chạy cùng lúc, các trần cộng theo cấu hình thành **1.80 CPU** và **832 MiB** memory, chưa tính Docker Engine, kernel, page cache ngoài ngữ nghĩa thống kê và những container khác.

### 7.5. Vai trò các mục trong stack

| Service | CPU cap | Memory hard limit | Memory reservation | PID limit | Mục đích |
| --- | ---: | ---: | ---: | ---: | --- |
| `db` | 1.0 CPU | 512 MiB | 256 MiB | 128 | Database bền vững, healthcheck và secret. |
| `api` | 0.50 CPU | 192 MiB | 96 MiB | 64 | HTTP service non-root, có healthcheck, publish loopback. |
| `probe` | 0.30 CPU | 128 MiB | 64 MiB | 48 | Tải kiểm thử hữu hạn, chỉ dùng khi bật profile. |

Đây là **giá trị minh họa**, không phải khuyến nghị production cho mọi ứng dụng. PostgreSQL thực tế có thể cần nhiều memory/PID hơn tùy `shared_buffers`, connection count, query plan và hoạt động maintenance. Một API có nhiều worker/thread cũng có footprint khác một HTTP server nhỏ.

**Giới hạn không phải đặt tên theo service:** cả `db`, `api` và `probe` dùng network chung nhưng mỗi container được Engine áp dụng giới hạn riêng. Không có một “pool 832 MiB” mà Compose tự phân phối công bằng giữa các service. Nếu host thiếu RAM hoặc CPU, các container vẫn cạnh tranh và có thể ảnh hưởng nhau.

## 8. Preflight trước khi chạy

Tại thư mục `compose-resource-lab`, xác nhận:

~~~bash
test -f ./api/app.py
test -f ./probe/probe.py
test -s ./secrets/db_password.txt
docker compose version
docker compose --profile tools config -q
docker compose --profile tools config
~~~

Nếu dùng shell tương tác, mỗi lệnh `test` thất bại chỉ trả exit code khác 0, **không tự dừng shell**; trong CI nên dùng script có `set -e`/kiểm tra mã lỗi để không tạo container khi thiếu nguồn.

Xem mô hình Compose cuối:

- `cpus`, `mem_limit`, `mem_reservation` và `pids_limit` thuộc đúng service.
- Không vô tình có `deploy.resources` chứa giá trị **mâu thuẫn**.
- `api` có healthcheck/`depends_on`, `DB_HOST=db` và port host bind loopback.
- `db` có secret/file và named volume.
- `probe` chỉ chạy khi bật profile `tools` hoặc được nhắm tới theo quy tắc của Compose CLI.

Cũng nên kiểm tra:

~~~bash
docker context show
docker info
~~~

`docker info` cho biết nhiều thông tin về Engine, cgroups và những cảnh báo liên quan khả năng quản lý tài nguyên. Đầu ra có thể chứa thông tin môi trường và endpoint; **không đăng toàn bộ lên nơi công khai** khi đang dùng máy/tài khoản của tổ chức.

Nếu môi trường dùng **remote Docker Engine**, những giá trị `cpus`/`mem_limit` được thực thi trên **máy chạy Engine**, không nhất thiết là chiếc laptop nơi bạn gõ Compose. File nguồn bind mount cần nằm ở nơi Engine truy cập được hoặc sử dụng cơ chế chia sẻ/sync phù hợp.

## 9. Khởi động API và database, xem giới hạn thực tế

~~~bash
docker compose up -d --wait db api
docker compose ps -a
docker compose logs --tail=60 db
docker compose logs --tail=60 api
~~~

Khi `--wait` được CLI hỗ trợ, Compose chờ service running/healthy; nếu không có, dùng `docker compose up -d db api` và quan sát `ps`/`logs`. Đây là bước khởi động stack, **không phải phép thử quota đã được thực thi**.

Kiểm tra API trên host:

~~~bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/info
docker compose port api 8000
~~~

Khi healthy, `/info` có nội dung tương tự:

~~~json
{
  "api": "resource-lab-api",
  "db_host": "db",
  "db_port": 5432,
  "db_tcp_reachable": true
}
~~~

Nếu thay `API_HOST_PORT`, dùng host port thực. `db_tcp_reachable: true` chỉ là TCP probe, chưa chứng minh PostgreSQL password hoặc SQL quyền truy cập.

### 9.1. Kiểm tra Docker Engine `HostConfig`

Lấy container ID từ Compose:

~~~bash
docker compose ps -q api
docker compose ps -q db
~~~

Dùng **ID thật** trong Docker inspect (ví dụ thay `<API_CONTAINER_ID>` bằng giá trị vừa nhận):

~~~bash
docker container inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}} MemoryReservation={{.HostConfig.MemoryReservation}} PidsLimit={{.HostConfig.PidsLimit}}' \
  <API_CONTAINER_ID>
~~~

Trên Windows PowerShell có thể đặt template trong dấu nháy đơn và thay ID thật bằng biến/giá trị tương ứng. Giá trị `Memory` thường được Engine biểu diễn bằng **bytes**; `NanoCpus` là đơn vị nano-CPU, ví dụ `0.50 CPU` tương ứng khoảng `500000000` nano-CPU nếu Engine sử dụng trường này. `PidsLimit` là số task được cấu hình. Một Engine có thể biểu diễn giới hạn CPU bằng những trường quota/period khác; vì vậy đừng kết luận sai chỉ từ một trường JSON nếu runtime khác nhau.

**Không tự tính bytes từ chữ `192m` bằng phép nhân thập phân rồi đòi bằng đúng chuỗi in ra.** Cách Docker diễn giải hậu tố memory và giá trị Engine sử dụng cần kiểm tra theo parser/runtime. Kết luận ở đây là **giá trị đã được truyền và có quy mô tương ứng**, sau đó mới xem cgroup.

### 9.2. Kiểm tra cgroups từ trong container

~~~bash
docker compose exec api sh -c 'cat /sys/fs/cgroup/cpu.max 2>/dev/null || true'
docker compose exec api sh -c 'cat /sys/fs/cgroup/memory.max 2>/dev/null || true'
docker compose exec api sh -c 'cat /sys/fs/cgroup/pids.max 2>/dev/null || true'
~~~

Trên **cgroup v2**, `cpu.max` thường có dạng:

~~~text
50000 100000
~~~

nghĩa là quota CPU 50.000 trong period 100.000 microseconds, tương đương 0,5 CPU. Các giá trị thực tế có thể khác vì Engine có thể chọn period khác; tỷ lệ quota/period mới là điều cần xem. `memory.max` thường ghi giới hạn bytes hoặc `max` nếu không có limit; `pids.max` ghi số hoặc `max`.

Nếu file báo không tồn tại, đừng chỉ ghi “giới hạn không có hiệu lực”. Trên **cgroup v1**, cần tìm file ở controller tương ứng, ví dụ `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `memory.limit_in_bytes` và `pids.max` trong các thư mục cgroup v1. Nếu máy dùng rootless/container runtime khác, cấu trúc mount/cgroup delegation có thể thay đổi.

### 9.3. Xem `docker stats`

~~~bash
docker stats --no-stream
~~~

Các cột thường gồm CPU %, memory usage/limit, network I/O, block I/O và PIDs. Dùng để quan sát các container sau khi thực sự chạy.

Không diễn giải CPU % theo một hằng số tuyệt đối giữa mọi máy. Trên Docker, CPU % thường thể hiện mức sử dụng quy đổi theo năng lực CPU logic và có thể vượt 100% nếu container dùng nhiều CPU tương đương. Khi một tiến trình đơn làm việc bận và bị giới hạn `0.30 CPU`, CPU usage có thể tiến gần mức khoảng 30% **trong điều kiện phép đo/tải đủ phù hợp**, nhưng không bắt buộc mỗi mẫu đều chính xác 30,0%.

## 10. Chạy probe: bốn kịch bản quan sát an toàn

Service `probe` có profile `tools` và chạy một lần. Không cần giữ một process vô hạn để “test giới hạn”. Mỗi lệnh dưới đây tạo container tạm, chạy `probe.py` rồi dọn container với `--rm`.

### 10.1. Chỉ xem cấu hình cgroup

~~~bash
docker compose --profile tools run --rm probe
~~~

Output có thể tương tự:

~~~text
mode=info
cpu.max=30000 100000
memory.max=134217728
memory.current=...
memory.events=...
pids.max=48
pids.current=...
No resource stress in info mode
Probe completed successfully
~~~

Đây là **ví dụ trên cgroup v2 khi các giới hạn thực sự được áp dụng**. Output có thể khác hoàn toàn khi chạy trên cgroup v1, rootless hay một Engine không hỗ trợ controller. Quan sát đó là dữ liệu cần ghi lại, không phải lý do tự sửa kernel/host tùy tiện.

### 10.2. Kiểm tra CPU quota với tải hữu hạn

**Terminal A** chạy:

~~~bash
docker compose --profile tools run --rm -e MODE=cpu probe
~~~

Trong khoảng 8 giây script thực hiện vòng tính toán liên tục. **Terminal B** quan sát lúc probe còn chạy:

~~~bash
docker stats --no-stream
~~~

Dưới giới hạn `cpus: "0.30"`, probe có thể bị CPU throttling và CPU % thường không tăng như một process có quyền dùng trọn một CPU logic, nhưng kết quả số phụ thuộc host, mẫu đo và cgroup. Để phân tích sâu trên cgroup v2, xem `cpu.stat`, đặc biệt thông tin throttling như `nr_throttled` và `throttled_usec` nếu kernel cung cấp.

**Không đặt quota `0.01` hoặc chạy nhiều vòng tải vô hạn** trên host đang phục vụ công việc quan trọng. Mục đích là nhìn thấy nguyên tắc, không làm benchmark throughput chính xác cho mọi nền tảng.

### 10.3. Quan sát memory dưới ngưỡng

~~~bash
docker compose --profile tools run --rm -e MODE=memory probe
~~~

Script cấp phát và chạm vào 64 MiB, ngủ 5 giây rồi in `memory.current` khi dùng cgroup v2. Trong terminal khác, quan sát `docker stats` lúc script đang chạy.

Trong lab, hard limit probe là 128 MiB. Nếu interpreter và overhead thấp, tổng memory có thể vẫn ở dưới limit. Tuy nhiên, kết quả **không được bảo đảm** nếu Docker Desktop VM thiếu RAM, các thông số nền tảng khác biệt hoặc container có nhiều chi phí phát sinh. Nếu thấy dấu hiệu thiếu tài nguyên, **dừng phép thử và nâng giới hạn hợp lý**, không cố tình đẩy tới OOM.

`mem_reservation: 64m` không ngăn phép thử cấp phát hơn 64 MiB nếu chưa chạm hard limit và runtime cho phép. Đó là bằng chứng thực tế để phân biệt **soft reservation** với **hard limit**.

### 10.4. Quan sát PID count mà không tạo process flood

~~~bash
docker compose --profile tools run --rm -e MODE=processes probe
~~~

Script tạo tối đa **6 process con** chạy vài giây, in `pids.current` rồi chờ chúng thoát. Tổng PIDs cao hơn 6 vì còn process Python chính và có thể có task khác trong cgroup.

`pids_limit: 48` là trần quản lý, **không phải mục tiêu nên tạo đủ 48 process**. Đừng thử fork bomb, vòng lặp `while :; do ... & done` hoặc payload stress không có điểm dừng chỉ để xác nhận một limit. Bạn có thể xác minh cấu hình pids qua `inspect`/`pids.max` mà không cần đưa máy vào trạng thái hết process.

### 10.5. Phân biệt lỗi kiểm thử với lỗi nền tảng

Nếu `docker compose run --rm probe` thành công nhưng `cpu.max` in “not available”, có thể có cgroup v1 hoặc mount khác; đừng sửa script theo hướng đọc file host bị cấm. Nếu `docker compose run` không tạo container vì quyền mount hoặc unsupported resource option, đọc **lỗi Engine/Compose** và kiểm tra cấu hình/khả năng triển khai, thay vì đổ lỗi cho logic Python.

## 11. Scale làm thay đổi ngân sách tổng, không nới giới hạn mỗi replica

Compose có thể nhân bản service, ví dụ:

~~~bash
docker compose up -d --scale worker=3
~~~

Lệnh trên **chỉ minh họa** với một service `worker` có thể scale; lab chính **không khai báo service `worker`**. Số replica làm thay đổi tổng nhu cầu host dù giới hạn của mỗi replica không đổi.

Giả sử service worker có:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    cpus: "0.50"
    mem_limit: 256m
    pids_limit: 80
    networks:
      - backend
~~~

Nếu scale thành 3 replica, tổng mức trần khai báo có thể là:

| Tài nguyên | Mỗi replica | 3 replica |
| --- | ---: | ---: |
| CPU quota | 0,50 CPU | 1,50 CPU |
| Memory hard limit | 256 MiB | 768 MiB |
| PID limit | 80 | 240 task tối đa theo cộng các cgroup |
| Địa chỉ IP | Một endpoint/container | Mỗi replica có endpoint riêng |

**Không coi các tổng này là reservation bảo đảm cấp phát.** Host còn phải chạy database, API, Docker Engine và hệ điều hành; scheduler có thể cho nhiều replica cạnh tranh một năng lực CPU hạn chế. Cũng không giả định tăng replica sẽ tăng throughput tuyến tính: database connection pool, lock contention, broker partition, storage I/O và network có thể trở thành nút cổ chai.

### Cảnh báo với `ports` khi scale API

Lab `api` publish cố định `127.0.0.1:8080:8000`. Nếu cố dùng:

~~~bash
docker compose up -d --scale api=2
~~~

hai replica không thể đồng thời bind cùng **host IP + host port 8080** một cách thông thường; Compose/Engine có thể báo va chạm port. Muốn scale service HTTP, có thể:

- Bỏ host port cố định trên từng replica và đặt **reverse proxy/load balancer** riêng publish một cổng duy nhất.
- Dùng cơ chế routing/service discovery phù hợp với nền tảng.
- Đảm bảo application stateless hoặc có session store/shared storage thích hợp; không giả định mỗi replica sở hữu database riêng.
- Kiểm tra healthcheck/readiness và graceful shutdown khi scale up/down.
- Dự trù **tổng CPU/memory/PIDs và connection count** trước khi tăng replica.

**Resource limit và scaling là hai trục khác nhau:** limit bảo vệ từng container; scale thay đổi số container. Cả hai cần được kiểm tra cùng dependency.

## 12. Rootless, Docker Desktop và khác biệt nền tảng

### 12.1. Docker Desktop dùng năng lực Linux VM

Trên macOS/Windows chạy Docker Desktop ở chế độ Linux containers, CPU/memory thực tế được cung cấp trong môi trường Linux VM/WSL liên quan. Một container có `mem_limit: 512m` không thể vượt qua tổng ngân sách VM mà Desktop được cấp.

Ví dụ, nếu VM chỉ có 2 GiB cho Docker và bạn chạy nhiều container cùng peak memory, host/laptop có thể thiếu tài nguyên ngay cả khi **từng container không vượt giới hạn**. Memory limit không phải cơ chế tự cân bằng tải cho cả stack. Cần so cả ngân sách VM và tổng tải của project.

### 12.2. Rootless Engine và cgroup delegation

Rootless Docker giảm đặc quyền của daemon, nhưng khả năng thực thi cgroup CPU/memory/PIDs phụ thuộc host kernel, cgroup version và controller có được systemd/cgroup manager giao cho user hay không. Một trường có thể được CLI parse nhưng không hoạt động như mong đợi nếu controller không khả dụng.

Kiểm tra:

~~~bash
docker info
docker compose config
docker compose ps -a
~~~

Sau đó đối chiếu `docker inspect` và cgroup thực tế. Đọc warning về `cgroup`/`memory`/`swap` nếu có. Không đổi quyền controller hoặc chỉnh host systemd chỉ để “chạy theo bài học” trên máy quản trị của người khác; hãy yêu cầu cấu hình phù hợp ở môi trường có quyền quản trị.

### 12.3. Linux containers khác Windows containers

Các thuộc tính `cpus`, `mem_limit` và `pids_limit` trong bài được giải thích theo **cơ chế Linux Engine/cgroups**. Windows containers có cơ chế giới hạn tài nguyên, process isolation và runtime constraints khác; không dùng đường dẫn `/sys/fs/cgroup` để kiểm chứng Windows container.

Đối với Kubernetes/Swarm hoặc nền tảng cloud, còn có admission/scheduling, request/limit, eviction và policy riêng. Bài này không khẳng định toàn bộ các nền tảng ấy chấp nhận cùng YAML hoặc thực thi giống Docker Compose local.

## 13. Triệu chứng khi giới hạn quá chặt

### CPU quota quá thấp

- HTTP latency tăng dưới tải nhưng service vẫn healthy khi ít request.
- Healthcheck bắt đầu timeout dù CPU không “bị lỗi”.
- Worker xử lý backlog chậm hơn và có thể tích lũy queue.
- `cpu.stat` có thời gian throttling tăng trên cgroup v2, hoặc `docker stats` cho thấy CPU usage bị khống chế khi workload muốn chạy liên tục.

**Cách xử lý:** đo latency/throughput và throttling, giảm chi phí CPU của tác vụ, chỉnh concurrency, hoặc tăng `cpus` theo ngân sách host. Không tăng quota một cách mù quáng nếu nút cổ chai thật nằm ở database I/O.

### Bộ nhớ quá thấp

- Process bị kill đột ngột, container exit code thường có thể là 137 khi chịu SIGKILL.
- `State.OOMKilled` trong `docker inspect` có thể cho biết Docker ghi nhận OOM; đọc kèm log và memory events vì exit 137 **không đồng nghĩa chắc chắn do OOM**.
- API/DB restart lặp, khách gặp connection reset.
- Workload có thể pass lúc idle nhưng fail khi load test hoặc chạy migration.

**Cách xử lý:** đo peak memory, tìm leak/cấu trúc dữ liệu lớn, giới hạn batch/concurrency, tính lại memory overhead và tăng hard limit hợp lý. Với database, không xóa data volume. Với ứng dụng stateful, bảo đảm crash recovery và transaction consistency.

### PID limit quá thấp

- App không tạo được thread/process, log có thể xuất hiện `fork: Resource temporarily unavailable`, `can't start new thread` hoặc lỗi driver tương đương.
- Python/Java/Node worker pool, PostgreSQL connection processes hoặc supervisor không khởi tạo đủ child tasks.
- Healthcheck có thể lỗi vì không tạo được subprocess kiểm tra, dù process chính còn sống.

**Cách xử lý:** đo `pids.current`, kích thước thread/worker pool, xem giới hạn per-container và giới hạn hệ thống khác (`ulimit`, host PIDs, cgroup parent), rồi chọn `pids_limit` có headroom. Không dùng `pids_limit` để thay application concurrency limit.

## 14. Quan sát đúng lớp khi container lỗi

Một chuỗi điều tra:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 db
docker stats --no-stream
docker compose ps -q api
docker compose ps -q db
~~~

Nếu container vẫn còn:

~~~bash
docker container inspect <CONTAINER_ID>
~~~

Trong JSON, kiểm tra các trường như `HostConfig.Memory`, `HostConfig.MemoryReservation`, `HostConfig.NanoCpus`, `HostConfig.PidsLimit`, `State.ExitCode` và `State.OOMKilled`. **Không dùng một trường duy nhất để kết luận**, đặc biệt khi container đã bị dừng bởi tín hiệu thủ công, hết stop timeout hoặc host bị OOM.

| Triệu chứng | Nhầm lẫn thường gặp | Kiểm tra/khắc phục |
| --- | --- | --- |
| `config -q` PASS nhưng không thấy memory limit ở runtime | Coi parse YAML là thực thi | Xem `inspect HostConfig`, cgroups và warning Engine. |
| `cpu_shares: 512` mà app vẫn dùng nhiều CPU khi máy rảnh | Tưởng shares là hard cap | Dùng `cpus`/quota nếu cần giới hạn cứng. |
| `cpus: 0.5` mà request latency vẫn cao | Tưởng CPU quota bảo đảm hiệu năng | Đo throttling, host contention, DB I/O, timeouts. |
| `mem_reservation: 96m` nhưng process dùng 150 MiB | Tưởng reservation là hard limit | Phân biệt soft reservation và `mem_limit`. |
| `mem_limit` đã đặt nhưng app vẫn bị OOM | Tưởng limit ngăn ứng dụng crash | Hard limit có thể dẫn tới kill; đo peak và xử lý leak. |
| Exit 137 và kết luận ngay “do memory” | Exit 137 cũng có thể do SIGKILL khác | Xem `OOMKilled`, `memory.events`, logs và thao tác dừng. |
| Container không tạo được thread/process | Chỉ nghĩ do CPU | Xem `pids_limit`/`pids.current`, `ulimit` và thread pool. |
| `pids.max` không có ở đường dẫn ví dụ | Tưởng Compose không hỗ trợ PID limit | Kiểm tra cgroup v1/v2, đường mount/controller. |
| Docker Desktop chạy ít tài nguyên dù host RAM nhiều | Quên ngân sách VM | Kiểm tra cấu hình Desktop/WSL và tổng tải. |
| Rootless nhận YAML nhưng quota không đúng | Bỏ qua controller delegation | Xem `docker info`, cgroups, quyền runtime. |
| Khi scale API lên 2 báo port conflict | Cùng publish host port cố định | Dùng proxy/load balancer hoặc thay chiến lược publish. |
| Scale 3 workers khiến DB chậm | Chỉ cộng CPU/memory, quên DB connections | Điều chỉnh pool, concurrency, DB sizing và giới hạn replicas. |
| Healthcheck fail khi CPU quá thấp | Nghĩ endpoint luôn lỗi logic | Kiểm tra thời gian CPU, health timeout và load. |
| DB mất dữ liệu sau dọn test | Dùng `down --volumes` để “sửa” tài nguyên | Phục hồi backup nếu có, thiết kế cleanup không xóa dữ liệu. |
| Worker memory thấp nhưng host vẫn thiếu RAM | Limit từng container không đồng nghĩa admission control toàn host | Tính tổng peak, dự phòng OS/Engine và các dự án khác. |

## 15. Chọn giới hạn bằng quan sát và headroom

Một quy trình lựa chọn thực tế:

1. **Đo baseline:** khởi động stack, quan sát CPU/memory/PIDs lúc idle và tải bình thường.
2. **Đo tải dự kiến:** dùng workload gần với pattern thật (request concurrency, batch size, số kết nối, thời gian xử lý).
3. **Đo peak/tail:** quan sát p95/p99 latency, memory peak và pids peak; không chỉ dựa vào một ảnh chụp `docker stats`.
4. **Đặt giới hạn an toàn:** memory hard limit phải đủ cho peak có headroom; PID limit đủ cho thread/process pools và tăng đột biến có kiểm soát; CPU cap phù hợp với throughput/latency mục tiêu.
5. **Thử failure path:** timeout, dependency restart, OOM recovery (mô phỏng ở môi trường cách ly được cấp phép), PID exhaustion handling và graceful shutdown.
6. **Tính tổng khi scale:** cộng các hạn mức mỗi replica và tài nguyên database, broker, proxy, OS/VM; bảo đảm host/cluster thực sự có năng lực.
7. **Kiểm tra môi trường đích:** CLI/Engine/cgroup thật, đặc biệt rootless, Desktop, CI runner hoặc orchestrator khác.
8. **Giám sát và điều chỉnh:** limits là điểm bắt đầu, không phải cấu hình hoàn hảo vĩnh viễn.

### Ví dụ ra quyết định

Giả sử đo API dưới tải cho thấy thường dùng 80 MiB, peak 140 MiB và 10–25 thread/process tasks. `mem_limit: 192m` và `pids_limit: 64` **có thể** là điểm thử ban đầu cho service API nhỏ, nhưng chỉ khi còn đủ headroom khi traffic tăng, runtime tạo thread khác hoặc code thay đổi. Nếu API bị OOM lúc peak 210 MiB, cách giải quyết có thể là **tối ưu buffer/concurrency**, hoặc nâng giới hạn lên mức được cân đối với ngân sách host, không phải tắt mọi giới hạn.

Đối với database, tăng `mem_limit` cần cân nhắc cấu hình `shared_buffers`, cache và query workload. Một số ứng dụng Java hoặc Node có heap setting riêng; hard limit container không tự tối ưu heap/GC của ứng dụng. Giới hạn PID cũng cần phù hợp thread pool do runtime tạo.

**Không lấy các số trong lab làm mặc định production**. Chúng được chọn để người học quan sát các cơ chế trên một môi trường nhỏ.

## 16. Kiểm thử thay đổi cấu hình và giữ dữ liệu an toàn

Để tăng memory API trong lab từ 192 MiB lên 256 MiB, có thể sửa duy nhất:

~~~yaml
services:
  api:
    mem_limit: 256m
~~~

Đây là **đoạn cần thay trong file đã có**, không phải file Compose hoàn chỉnh mới. Sau đó kiểm tra:

~~~bash
docker compose config -q
docker compose config
docker compose up -d api
docker compose ps -a
docker compose ps -q api
~~~

Khi thay giá trị có hiệu lực, Compose có thể tạo lại container để Engine áp dụng limit mới. **`docker compose restart api` không phải cách bảo đảm áp dụng thay đổi của Compose YAML**; nó thường khởi động lại container đã được tạo với HostConfig cũ. Xác minh ID/HostConfig và cgroup sau `up`.

### Giữ nguyên named volume DB

Trong lab:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=resource-lab"
~~~

`down` dừng/xóa container và network project theo phạm vi mặc định nhưng **không tự xóa named volume `db_data`**. Nếu bạn gọi `down --volumes`, volume có thể bị xóa, khiến dữ liệu PostgreSQL không còn. Điều này không phải một phần cần thiết khi đổi CPU/memory/PID của API.

### Cẩn thận với thay đổi resource limits trong CI

Nếu pipeline dùng cùng Compose file trên laptop và runner, mức trần có thể phù hợp ở máy này nhưng quá cao/thấp ở máy kia. Với nhiều file Compose theo môi trường, hãy kiểm tra **mô hình đã ghép** bằng đúng thứ tự `-f` và biến nội suy. Một override chỉ thay `mem_limit` có thể giữ lại `cpus`/`pids_limit` ở file nền theo quy tắc Compose merge; đừng dựa vào việc thiếu một key trong override để kết luận nó đã bị xóa.

Khi CI cần chạy nhiều job song song, dùng **project name riêng**, không publish port không cần thiết và tính cả ngân sách host runner. Resource limits không thay thế project isolation và cleanup.

## 17. Bài tập thực hành

**Bài 1 — Phân biệt hard/soft.** So `cpus`, `cpu_shares`, `mem_limit`, `mem_reservation` và `pids_limit`. Trường nào đặt trần, trường nào chỉ mang ý nghĩa ưu tiên hoặc soft reservation?

**Bài 2 — Đọc ngân sách.** Với bảng `db`, `api` và `probe` của lab, tính tổng CPU quota và memory hard limit khi probe chưa chạy và khi probe chạy đồng thời. Vì sao tổng đó không phải RAM/CPU đã được giữ riêng?

**Bài 3 — Dựng lab.** Tạo `compose.yaml`, `api/app.py`, `probe/probe.py` và file secret. Chạy `docker compose --profile tools config -q`, `up -d --wait db api` rồi gọi `/info` từ host.

**Bài 4 — Xác minh qua Engine.** Lấy container ID của API, dùng `docker inspect` đọc `HostConfig.Memory`, `NanoCpus` và `PidsLimit`. Những giá trị nào tương ứng với `192m`, `0.50 CPU` và `64 tasks`?

**Bài 5 — Đọc cgroup v2.** Trong container API, xem `cpu.max`, `memory.max` và `pids.max`. Nếu dùng cgroup v1 và không có file v2, bạn sẽ tìm controller nào thay vì kết luận limit không tồn tại?

**Bài 6 — Thử tải CPU.** Chạy probe `MODE=cpu` trong một terminal và `docker stats` ở terminal khác. So `cpus: "0.30"` với CPU usage; giải thích vì sao không nên khẳng định mẫu stats luôn đúng 30,0%.

**Bài 7 — Memory reservation.** Chạy probe `MODE=memory` và quan sát `memory.current`. Vì sao có thể dùng hơn `64m` reservation mà vẫn chưa vượt `128m` hard limit?

**Bài 8 — PID count.** Chạy probe `MODE=processes`, quan sát `pids.current`. Vì sao con số này không giống chính xác số child processes được tạo? Tại sao không nên thử fork bomb để chạm `pids_limit`?

**Bài 9 — CPU shares.** Giả sử API có `cpu_shares: 512` nhưng không có quota cứng. Khi host rảnh, nó có thể dùng trên 0,5 CPU hay không? Khi nào shares có ý nghĩa?

**Bài 10 — Thay memory limit.** Đổi `api.mem_limit` thành `256m`, chạy `up -d api` rồi kiểm tra HostConfig. Vì sao `restart api` đơn thuần không phải cách bảo đảm áp dụng thay đổi?

**Bài 11 — OOM và exit code.** Một container exit 137. Nêu các bằng chứng cần thu trước khi kết luận OOM, và vì sao một tiến trình bị SIGKILL không thể làm graceful cleanup?

**Bài 12 — Scale và cổng.** Nếu scale API thành 2 replicas nhưng mỗi replica đều publish `127.0.0.1:8080:8000`, lỗi gì có thể xảy ra? Thiết kế một proxy publish port duy nhất trước nhiều replicas.

**Bài 13 — Rootless/desktop.** Một YAML chạy được trên Docker Desktop nhưng `pids.max` không như dự kiến trên Linux rootless. Liệt kê các lớp cần kiểm tra: CLI, Engine, cgroup version, controller delegation, mount và runtime user.

**Bài 14 — Deploy syntax.** Viết cùng yêu cầu `0.50 CPU`, `192 MiB memory` và `64 PIDs` bằng `deploy.resources.limits` trên nền tảng được hỗ trợ. Vì sao vẫn phải xác minh runtime, và tại sao không nên khai báo hai bộ giá trị mâu thuẫn?

**Bài 15 — Kịch bản CI.** Thiết kế workflow kiểm tra Compose model, startup/health, workload giới hạn, Docker stats/inspect, thu log, cleanup và giữ named volume an toàn. Bạn sẽ chọn ngân sách runner thế nào khi chạy ba job cùng lúc?

**Bài 16 — Tuning theo p95/p99.** API healthy khi idle nhưng timeout khi tăng request concurrency. Đề xuất cách phân biệt CPU throttling, memory pressure, PID exhaustion và database bottleneck trước khi tăng resource limits.

**Bài 17 — Tác vụ background.** Một worker dùng 20 threads khi idle nhưng có thể lên 80 threads dưới tải. `pids_limit: 32` có hợp lý không? Bạn sẽ đo nhu cầu, giới hạn concurrency và chọn headroom ra sao?

**Bài 18 — Quyền dữ liệu.** Trong khi chỉnh `mem_limit` của API, một đồng đội đề xuất `docker compose down --volumes` để “làm sạch môi trường”. Nêu vì sao thao tác này không cần thiết và có thể gây mất dữ liệu PostgreSQL.

**Tiêu chí đạt:** bạn đọc và dùng đúng `cpus`/`cpu_shares`, `mem_limit`/`mem_reservation` và `pids_limit`; phân biệt giới hạn cứng với ưu tiên/soft reservation; hiểu `deploy.resources` không có bảo đảm hỗ trợ đồng nhất; biết kiểm chứng bằng Compose config, Engine HostConfig, cgroups và đo runtime; làm tải thử hữu hạn, phân biệt OOM/SIGKILL, tính ngân sách khi scale và bảo vệ dữ liệu database.

## Ghi nhớ

**Giới hạn CPU, bộ nhớ và số tiến trình trong Docker Compose chỉ có giá trị vận hành khi nền tảng đích thực sự áp dụng chúng.** `cpus` đặt CPU quota, không phải CPU core được giữ riêng; `cpu_shares` là trọng số. `mem_limit` đặt ranh giới memory có thể dẫn đến OOM-kill, còn `mem_reservation` là soft reservation, không bảo đảm dành RAM. `pids_limit` giới hạn task/process/thread ở cgroup, không phải số replica hay request. Hãy bắt đầu từ tải thực tế, đặt headroom và tính tổng ngân sách khi scale; sau đó xác minh theo chuỗi **`docker compose config` → `docker inspect` → cgroups → `docker stats` → integration tests**. Với rootless, Docker Desktop và các nền tảng triển khai khác, luôn kiểm tra controller/runtime thay vì suy từ YAML. Khi đổi giới hạn, áp dụng bằng `up` và kiểm tra container mới; không dùng xóa named volume để giải quyết lỗi tài nguyên.
