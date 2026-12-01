# Phân biệt dừng có kiểm soát với bị cưỡng chế kết thúc trong Docker Compose

## Mục tiêu học tập

Trong một stack Docker Compose, việc container **ngừng chạy** chưa đủ để kết luận ứng dụng **đã dừng an toàn**. Một HTTP server có thể đang trả lời request, worker có thể đang xử lý message, database có thể đang commit transaction và tiến trình có thể đang ghi file vào named volume. Nếu ứng dụng nhận được tín hiệu dừng và có đủ thời gian hoàn tất công việc, kết quả khác đáng kể so với khi tiến trình bị kết thúc ngay lập tức.

Bài thuộc chương **Tiến trình và dừng an toàn** của module Docker Compose. Trọng tâm là phân biệt:

- **Dừng có kiểm soát (graceful shutdown):** tiến trình nhận yêu cầu dừng có thể xử lý, ngừng nhận việc mới, hoàn tất hoặc bàn giao việc đang thực hiện, đồng bộ trạng thái cần thiết rồi tự thoát.
- **Bị cưỡng chế kết thúc (forced termination):** tiến trình bị kết thúc khi chưa hoàn tất trình tự dọn dẹp; ví dụ container nhận `SIGKILL` trực tiếp, hoặc bị `SIGKILL` sau khi hết thời gian chờ của lệnh stop.

Sau bài này, bạn có thể:

1. Giải thích trình tự `docker compose stop`: gửi tín hiệu dừng → chờ grace period → cưỡng chế kết thúc khi cần.
2. Phân biệt `SIGTERM` với `SIGKILL`, `stop_signal`, `stop_grace_period` và `docker compose stop -t`.
3. Hiểu tác động của PID 1, cách viết `command`/`ENTRYPOINT` và quy tắc chuyển tiếp tín hiệu khi có shell wrapper hoặc `init: true`.
4. Thiết kế trình tự dừng của HTTP API, worker xử lý hàng đợi và database: ngừng nhận việc, drain, flush/commit/ack, đóng kết nối, trả mã thoát phù hợp.
5. Dựng lab Python HTTP server có request chạy dài, healthcheck, network và named volume để đối chiếu `stop -t 15`, `stop -t 2` và `docker compose kill`.
6. Dùng `ps -a`, `logs`, `docker inspect`, request thật và file dữ liệu để xác nhận kết quả, không suy diễn chỉ từ exit code.
7. Phân biệt dừng container với xóa container, xóa volume và restart; xử lý an toàn khi ứng dụng có dữ liệu bền vững hoặc runtime secrets.
8. Xây dựng kiểm thử tích hợp/CI và runbook không báo thành công khi một công việc đang xử lý bị cắt ngang.

> Các ví dụ hướng đến Docker Compose v2 trên Docker Engine với Linux containers. Thời gian chờ, signal và một số tùy chọn CLI có thể phụ thuộc phiên bản và nền tảng. Kiểm tra `docker compose version`, `docker compose stop --help` và `docker compose config` trong môi trường thực tế. **Không áp dụng lệnh cưỡng chế kết thúc ở bài thực hành lên workload production.**

## 1. Container `exited` không có nghĩa ứng dụng đã dừng an toàn

Hãy hình dung API đang xử lý yêu cầu tạo đơn hàng:

~~~text
Client gửi POST /orders
        │
        ▼
API nhận request và xác thực
        │
        ▼
Ghi dữ liệu vào database
        │
        ▼
Gửi sự kiện vào message broker
        │
        ▼
Trả HTTP response cho client
~~~

Nếu container biến mất giữa bước ghi dữ liệu và gửi sự kiện, hệ thống có thể còn bản ghi nhưng thiếu sự kiện. Nếu kết thúc khi đang gửi response, client có thể không biết server đã ghi thành công hay chưa và gửi lại request. Với worker, một job có thể được lấy khỏi queue nhưng chưa được xác nhận hoàn tất. Với file trên volume, một phần dữ liệu có thể đã được ghi nhưng thao tác cuối chưa xong.

**Hai câu hỏi phải tách riêng:**

- *Container đã dừng chưa?* — quan sát trạng thái `exited`, `running`, `restarting` bằng Docker.
- *Ứng dụng đã xử lý an toàn phần việc đang dở chưa?* — kiểm tra log dừng, request/job cụ thể, transaction, bản ghi dữ liệu và trạng thái hệ thống phụ thuộc.

Một lệnh stop thành công cho biết Docker đã hoàn tất thao tác dừng theo cơ chế của nó; **không tự chứng minh** ứng dụng đã flush mọi dữ liệu hay hoàn tất mọi request.

### Trình tự dừng có kiểm soát

~~~mermaid
flowchart TD
    A["Ứng dụng đang phục vụ<br/>nhận request và job"] --> B["Nhận tín hiệu dừng<br/>thường là SIGTERM"]
    B --> C["Đánh dấu draining<br/>readiness có thể chuyển false"]
    C --> D["Ngừng nhận công việc mới"]
    D --> E["Đợi request/job đang chạy<br/>hoàn tất hoặc bàn giao an toàn"]
    E --> F["Flush/commit/ack đúng thứ tự<br/>đóng connection và file"]
    F --> G["Process tự thoát<br/>container stopped"]
    B -.-> H["Hết grace period<br/>trước khi process thoát"]
    H --> I["Docker gửi SIGKILL<br/>kết thúc cưỡng chế"]
~~~

Một tiến trình có thể chọn trả exit code `0` khi dừng bình thường. Tuy nhiên, exit code đơn lẻ không đủ chứng minh các bước trên đã được làm đúng.

## 2. `docker compose stop` thực hiện những gì?

Lệnh:

~~~bash
docker compose stop app
~~~

yêu cầu Compose dừng container của service `app` trong project đang chọn, **không xóa container**. Với Linux container thông thường, đường đi là:

1. Docker gửi tín hiệu dừng được cấu hình cho container. Mặc định là `SIGTERM`, trừ khi image khai báo `STOPSIGNAL` hoặc Compose ghi đè bằng `stop_signal`.
2. Runtime cho tiến trình cơ hội xử lý tín hiệu và thoát trong khoảng thời gian chờ.
3. Nếu tiến trình không thoát trước khi hết thời gian chờ, Docker sử dụng `SIGKILL` để kết thúc cưỡng chế.
4. Khi container đã dừng, có thể gọi `docker compose start app` để khởi động lại cùng container và cấu hình hiện có.

Điểm dễ nhầm: **`docker compose stop` là lời yêu cầu dừng có kiểm soát, không phải lời hứa dừng thành công theo cách có kiểm soát.** Nếu ứng dụng bỏ qua `SIGTERM` hoặc thời gian drain dài hơn timeout, chính lệnh stop cũng có thể dẫn đến `SIGKILL`.

### Đối chiếu các lệnh phổ biến

| Lệnh | Mục đích | Có cơ hội graceful? | Container/volume sau lệnh |
|---|---|---|---|
| `docker compose stop app` | Dừng service đang chạy | Có: gửi stop signal và đợi theo timeout | Container vẫn tồn tại ở trạng thái stopped; volume không tự bị xóa. |
| `docker compose stop -t 20 app` | Dừng với thời gian chờ do CLI chỉ định | Có, tối đa khoảng thời gian được cấu hình | Tương tự `stop`; có thể force kill nếu quá thời gian. |
| `docker compose down` | Dừng và xóa container/network thuộc project | Có trong giai đoạn dừng | Named volume thường được giữ nếu không dùng `-v`. |
| `docker compose down -t 20` | Dừng/xóa với thời gian chờ trước khi force | Có trong giai đoạn dừng | Có xóa container và network; không mặc định xóa named volume. |
| `docker compose kill app` | Gửi tín hiệu cưỡng chế mặc định cho container | Không theo trình tự graceful `stop`; mặc định thường là `SIGKILL` | Container bị kết thúc; không tự xóa volume. |
| `docker compose kill -s SIGTERM app` | Chỉ gửi tín hiệu `SIGTERM` | Ứng dụng có thể tự xử lý; lệnh này **không** thay thế quy trình wait/force của `stop` | Phụ thuộc phản ứng của tiến trình với signal. |
| `docker compose restart app` | Dừng rồi khởi động lại service | Giai đoạn dừng có cơ chế chờ tương ứng | Không tạo lại cấu hình environment mới chỉ vì file Compose đã thay đổi. |
| `docker compose down -v` | Dừng/xóa project và các volume thuộc phạm vi xóa của cờ `-v` | Giai đoạn dừng có thể graceful | **Có rủi ro mất dữ liệu named/anonymous volume**; external volume được xử lý khác. |

Không dùng `kill` thay cho `stop` trong runbook thông thường chỉ vì thấy kết quả nhanh hơn. `kill` có vai trò trong tình huống khẩn cấp/ứng dụng không đáp ứng, nhưng có rủi ro cắt ngang công việc.

### Nhìn theo trục thời gian

~~~mermaid
sequenceDiagram
    participant O as Người vận hành
    participant C as Docker Compose
    participant P as Tiến trình trong container
    participant D as Dữ liệu/queue/DB
    O->>C: docker compose stop app
    C->>P: stop signal, thường SIGTERM
    P->>P: chuyển sang draining
    P->>D: hoàn tất request, commit/ack, flush
    P-->>C: tự thoát trước timeout
    C-->>O: dừng hoàn tất
    Note over C,P: Nếu process chưa thoát trước timeout
    C-xP: SIGKILL
~~~

Không nên tính toán thời điểm chính xác chỉ từ `interval` healthcheck hoặc thời gian chờ mặc định: khi dừng, scheduling của host và thời gian cleanup thực tế có thể thay đổi.

## 3. `SIGTERM` và `SIGKILL` khác nhau ở đâu?

Cơ chế tín hiệu là cốt lõi của graceful shutdown trên Linux.

| Tín hiệu | Vai trò thường gặp | Ứng dụng có bắt/xử lý được không? | Kết quả cần lưu ý |
|---|---|---|---|
| `SIGTERM` | Yêu cầu tiến trình kết thúc một cách có kiểm soát | **Có**, khi ứng dụng đăng ký handler phù hợp | Có thể drain và tự thoát; nếu không xử lý đúng, có thể thoát ngay hoặc không đáp ứng. |
| `SIGINT` | Tín hiệu ngắt, thường gặp khi người dùng nhấn Ctrl+C ở terminal | Có | Thường dùng khi phát triển; không được mặc định tất cả runtime xử lý giống `SIGTERM`. |
| `SIGQUIT` | Tín hiệu thoát, hành vi tùy ứng dụng/ngôn ngữ | Có trong nhiều trường hợp | Không nên đổi `stop_signal` sang đây nếu chưa kiểm tra app hỗ trợ. |
| `SIGKILL` | Buộc kernel kết thúc tiến trình | **Không thể bắt, bỏ qua hoặc xử lý cleanup trong user space** | Không còn cơ hội chạy handler, flush buffer hoặc trả response đang dở. |

`SIGTERM` **không tự thực thi quy trình graceful**. Nó chỉ là tín hiệu. Ứng dụng phải thực hiện các bước phù hợp khi tín hiệu đến.

Ngược lại, `SIGKILL` làm tiến trình mất cơ hội chạy cleanup code. Một số hệ thống lưu trữ/database vẫn có journal, WAL hoặc transaction recovery sau crash, nhưng đây là **cơ chế phục hồi của hệ thống lưu trữ/ứng dụng**, không phải kết quả graceful shutdown.

### Vì sao `kill -9` đặc biệt nguy hiểm?

Trên Linux, `kill -9 PID` gửi `SIGKILL`. Với container do Compose quản lý, lệnh gần tương đương về ý định cưỡng chế là:

~~~bash
docker compose kill -s SIGKILL app
~~~

Không dùng trong quy trình bình thường khi có request hoặc transaction đang chạy. Nếu cần kết thúc một service bị kẹt, phải xác định tác động lên dữ liệu, queue, file lock và độ sẵn sàng của các service phụ thuộc.

**Lưu ý:** OOM killer của hệ thống, process crash, host mất điện hoặc daemon/container runtime gặp lỗi cũng có thể gây kết thúc bất thường. Không phải mọi trường hợp `exit 137` đều do quản trị viên chạy `docker compose kill`; cần xem thêm trạng thái OOM và sự kiện runtime.

## 4. `stop_signal` và `stop_grace_period`: hai tham số có chức năng khác nhau

Compose cho phép cấu hình theo service:

~~~yaml
services:
  app:
    image: example/app:dev
    stop_signal: SIGTERM
    stop_grace_period: 30s
~~~

Đây là snippet minh họa; image `example/app:dev` không phải image lab có thể dùng nguyên văn.

- `stop_signal` chọn tín hiệu mà Docker gửi **đầu tiên** khi dừng container theo cơ chế stop. Với Linux, mặc định thường là `SIGTERM`; image có thể khai báo `STOPSIGNAL`. Khai báo ở service cho phép định nghĩa ý định rõ ràng.
- `stop_grace_period` là **thời gian cho phép ứng dụng tự thoát** sau stop signal trước khi runtime có thể dùng `SIGKILL`. Khi không đặt, Compose thường dùng giá trị mặc định 10 giây trong ngữ cảnh Linux/Compose tương ứng.
- Cú pháp duration có thể là `15s`, `30s`, `1m` hoặc `1m30s` theo Compose Specification.
- Đây là **thời gian chờ**, không phải tín hiệu đặc biệt và cũng không là lời bảo đảm tất cả request sẽ hoàn thành.

### Thời gian chờ phải phù hợp với công việc thực tế

Giả sử API có request dài tối đa 12 giây khi đã bắt đầu, cộng thêm 2 giây để flush state và đóng kết nối. `stop_grace_period: 3s` sẽ quá ngắn nếu ứng dụng cố hoàn tất mọi request trước khi thoát. `stop_grace_period: 20s` hợp lý hơn trong ví dụ đó, **nhưng vẫn phải đo bằng request thật**.

Không nên đặt `stop_grace_period: 2h` chỉ để tránh điều tra lỗi shutdown. Một timeout quá dài có thể giữ tài nguyên, chặn triển khai và làm quá trình khắc phục sự cố mất nhiều thời gian nếu ứng dụng treo vô hạn. Với job dài, cân nhắc checkpoint/ack/retry an toàn thay vì luôn bắt tất cả job chạy cho hết trong một lần stop.

### `docker compose stop -t` có ý nghĩa gì?

~~~bash
docker compose stop -t 20 app
~~~

`-t`/`--timeout` đặt số giây chờ cho thao tác stop này. Nó hữu ích khi thử nghiệm hoặc cần thay đổi thời gian cho một lần vận hành cụ thể. Nếu muốn ứng dụng có behavior nhất quán trong project, khai báo `stop_grace_period` dưới service và kiểm tra `docker compose config`.

**Không nhầm thời gian chờ stop với healthcheck timeout:**

~~~yaml
healthcheck:
  timeout: 3s
stop_grace_period: 20s
~~~

- `healthcheck.timeout` giới hạn **một lần kiểm tra sức khỏe**.
- `stop_grace_period` giới hạn **khoảng đợi tiến trình kết thúc khi dừng**.

Hai tham số đo hai mục tiêu khác nhau, không tự điều chỉnh lẫn nhau.

## 5. Tại sao PID 1 và cách gọi lệnh trong container ảnh hưởng tín hiệu?

Docker thường gửi stop signal tới **tiến trình chính của container** (PID 1 trong PID namespace). Nếu PID 1 chỉ là shell wrapper không chuyển tiếp tín hiệu tới ứng dụng, ứng dụng có thể không nhận được `SIGTERM` như bạn mong muốn.

### Cách viết dễ gây vấn đề

~~~dockerfile
# Dockerfile minh họa: shell form tạo lớp shell
CMD python /app/server.py
~~~

Hoặc cấu hình Compose:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command: ["/bin/sh", "-c", "python /app/server.py"]
~~~

Ở các cấu hình này, shell có thể là tiến trình chính và ứng dụng là child process. Tùy shell/image, tín hiệu Docker gửi cho PID 1 có thể không được chuyển tiếp đúng cho child. Khi hết thời gian chờ, runtime cưỡng chế kết thúc container, cắt ngang ứng dụng.

### Ưu tiên exec form

~~~dockerfile
CMD ["python", "-u", "/app/server.py"]
~~~

Hoặc Compose:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
~~~

Dạng exec chạy ứng dụng trực tiếp, không qua một shell trung gian không cần thiết. Nếu ứng dụng là PID 1 và có handler `SIGTERM` phù hợp, nó có thể bắt đầu graceful shutdown.

Nếu cần shell để chuẩn bị môi trường:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command:
      - /bin/sh
      - -c
      - |
        echo "preparing application"
        exec python -u /app/server.py
~~~

`exec` thay shell bằng Python trong cùng tiến trình, giúp ứng dụng nhận tín hiệu trực tiếp hơn. Không nhầm từ khóa `exec` của shell ở đây với lệnh `docker compose exec` (lệnh mở một process mới bên trong container).

### `init: true` giúp gì?

~~~yaml
services:
  app:
    image: example/app:dev
    init: true
~~~

Khi hỗ trợ, `init: true` đặt một init process nhỏ làm PID 1 để **chuyển tiếp tín hiệu và thu gom zombie child processes**. Đây là công cụ hữu ích cho ứng dụng có child process, nhưng:

- Init shim **không tự viết logic drain request, commit database hoặc ack queue**.
- Ứng dụng vẫn phải xử lý tín hiệu được chuyển tới nó.
- Một shell wrapper cố tình không forward signal, hoặc tiến trình con phức tạp, vẫn cần kiểm tra cây process và tín hiệu thực tế.
- Cách dừng phải được kiểm chứng trên image/runtime mà project sử dụng.

**Không biến `init: true` thành lời hứa rằng mọi container sẽ dừng an toàn.** Nó giải quyết một phần bài toán quản lý process, không thay thế logic nghiệp vụ.

### PID 1 có hành vi Linux đặc biệt

Trên Linux, tiến trình PID 1 có một số khác biệt trong cách các tín hiệu với default action được xử lý. Một ứng dụng không đăng ký handler phù hợp có thể không phản ứng như khi nó được chạy trực tiếp trong terminal. Vì vậy đừng dựa vào giả định “gửi SIGTERM là process sẽ tự thoát đúng hạn” nếu chưa đo trên container thật.

## 6. Ngừng nhận việc mới trước khi dọn việc đang chạy

Một trình tự dừng thường được gọi là **drain**:

1. **Đánh dấu đang dừng**: ứng dụng ghi nhận stop signal và chuyển trạng thái nội bộ sang `stopping`.
2. **Ngừng nhận công việc mới**: request mới có thể được từ chối/định tuyến sang replica khác; worker ngừng lấy message mới khỏi queue.
3. **Giữ công việc đã nhận**: request đang chạy được tiếp tục đến điểm nhất quán, hoặc được hủy/bàn giao có chủ đích.
4. **Hoàn tất thứ tự ghi/ack**: commit transaction, ghi dữ liệu bền vững rồi mới xác nhận message hoàn tất nếu mô hình yêu cầu.
5. **Đóng tài nguyên**: listener/socket, connection pool, file handles, telemetry buffers.
6. **Process tự thoát** trước khi grace period hết hạn.

~~~mermaid
flowchart TD
    A["SIGTERM"] --> B["State = stopping"]
    B --> C["Không nhận work mới"]
    C --> D{"Còn request/job đang xử lý?"}
    D -->|Có| E["Đợi hoàn tất/rollback/<br/>checkpoint và retry-safe"]
    E --> D
    D -->|Không| F["Flush/commit, đóng kết nối"]
    F --> G["Exit có kiểm soát"]
    A -.-> H["Grace period hết"]
    H --> I["SIGKILL: không chạy tiếp cleanup"]
~~~

### Liveness và readiness trong thời gian drain

Readiness thường nên chuyển sang trạng thái **không sẵn sàng nhận việc mới** khi ứng dụng bắt đầu shutdown. Liveness có thể vẫn trả `200` trong lúc tiến trình đang drain. Hai tín hiệu trả lời các câu hỏi khác nhau:

- Liveness: tiến trình có còn vận hành tối thiểu không?
- Readiness: có nên điều hướng công việc mới tới instance này nữa không?

Docker Compose local không tự cung cấp bộ định tuyến biết readiness giống một hệ thống orchestration chuyên biệt. Chuyển readiness sang 503 **không bảo đảm** mọi client hoặc reverse proxy đã ngừng gửi request đến container. Ứng dụng vẫn phải từ chối request mới hoặc có cơ chế giảm tải thích hợp.

### Không phải mọi công việc cần chờ đến khi hoàn tất

Với job kéo dài hàng giờ, chờ toàn bộ job xong trong grace period có thể bất khả thi. Khi đó nên dùng checkpoint, cơ chế lease/visibility timeout, idempotency key, lưu trạng thái progress và phục hồi khi worker mới nhận lại job. Mục tiêu là **kết thúc an toàn hoặc bàn giao an toàn**, không phải bất cứ giá nào cũng đợi process cũ chạy mãi.

## 7. Lab tự chứa: chứng minh graceful stop và forced stop bằng file dữ liệu

Lab sau có thể dựng trực tiếp bằng Docker Compose để so sánh hai đường dừng. Một Python HTTP server nhận request dài, ghi hai mốc `BEGIN`/`DONE` vào named volume. Khi nhận `SIGTERM`, app ngừng nhận request mới, chờ request đang chạy xong, sau đó ghi `CLEAN_STOP` rồi tự thoát.

Khi bị `SIGKILL` trước khi request kết thúc, bạn thường thấy `BEGIN` nhưng **không có `DONE` cho job đó**; app cũng không kịp ghi `CLEAN_STOP` của lần dừng ấy.

### 7.1. Các thành phần

- `app`: Python HTTP server, lắng nghe `8000` trong container và publish `127.0.0.1:8080` trên host.
- `probe`: container chạy một lần, kiểm tra API qua tên service `app` trên network `backend`.
- `work_data`: named volume giữ `/state/events.log` qua các lần dừng hoặc tạo lại container.
- Healthcheck: kiểm tra `/health/ready`; khi app đã nhận tín hiệu dừng, readiness chuyển false.
- `restart: "no"`: cố ý tắt auto-restart để dễ quan sát process sau từng phép thử. Bài sẽ phân biệt restart policy ở phần sau.

Cấu trúc:

~~~text
graceful-stop-lab/
├── compose.yaml
├── app.py
└── .env
~~~

### 7.2. Mã nguồn `app.py`

~~~python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import os
import signal
import threading
import time

STATE_DIR = Path("/state")
EVENTS = STATE_DIR / "events.log"
STATE_DIR.mkdir(parents=True, exist_ok=True)

stopping = threading.Event()
write_lock = threading.Lock()


def event(message: str) -> None:
    """Ghi sự kiện vào named volume để kiểm tra sau khi process đã dừng."""
    with write_lock:
        with EVENTS.open("a", encoding="utf-8") as stream:
            stream.write(message + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    now = datetime.now(timezone.utc).isoformat()
    print(f"{now} {message}", flush=True)


class DrainingHTTPServer(ThreadingHTTPServer):
    # ThreadingHTTPServer mặc định có thể dùng daemon worker threads.
    # Chọn non-daemon và đợi khi close để không cắt ngang request đã nhận.
    daemon_threads = False
    block_on_close = True


class Handler(BaseHTTPRequestHandler):
    def reply(self, status: int, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            print("client disconnected before response completed", flush=True)

    def do_GET(self) -> None:
        url = urlsplit(self.path)

        if url.path == "/health/live":
            self.reply(200, "alive\n")
            return

        if url.path == "/health/ready":
            status = 503 if stopping.is_set() else 200
            self.reply(status, "stopping\n" if stopping.is_set() else "ready\n")
            return

        if url.path != "/work":
            self.reply(404, "not found\n")
            return

        if stopping.is_set():
            self.reply(503, "server is draining; no new work\n")
            return

        query = parse_qs(url.query)
        job = query.get("job", ["demo"])[0]
        raw_seconds = query.get("seconds", ["8"])[0]

        # Đầu vào chỉ phục vụ lab, giới hạn để tránh job quá dài.
        if not job or len(job) > 40 or not all(
            ch.isalnum() or ch in "-_" for ch in job
        ):
            self.reply(400, "invalid job id\n")
            return

        try:
            seconds = int(raw_seconds)
        except ValueError:
            self.reply(400, "invalid seconds\n")
            return

        if not 1 <= seconds <= 25:
            self.reply(400, "seconds must be in [1, 25]\n")
            return

        event(f"BEGIN {job}")
        time.sleep(seconds)
        event(f"DONE {job}")
        self.reply(200, f"completed {job}\n")

    def log_message(self, fmt: str, *args) -> None:
        print(f"http {self.client_address[0]}: {fmt % args}", flush=True)


server = DrainingHTTPServer(("0.0.0.0", 8000), Handler)


def handle_termination(signum, _frame) -> None:
    if stopping.is_set():
        return
    stopping.set()
    print(f"received {signal.Signals(signum).name}; draining", flush=True)
    # shutdown() phải chạy từ thread khác thread đang chạy serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, handle_termination)

event("APP_START")
print("listening on 0.0.0.0:8000", flush=True)
server.serve_forever(poll_interval=0.1)

# Chờ các non-daemon request threads đã nhận kết thúc.
server.server_close()
event("CLEAN_STOP")
~~~

**Giải thích những chi tiết quan trọng:**

- `signal.signal(SIGTERM, ...)` đăng ký handler cho tín hiệu dừng. Khi tín hiệu đến, ứng dụng đánh dấu `stopping`.
- `server.shutdown()` được chạy trong **thread khác** để tránh deadlock khi dừng `serve_forever()`. Đây là yêu cầu của API server Python, không nên gọi `shutdown()` trực tiếp trong cùng thread đang chạy `serve_forever()`.
- Class `DrainingHTTPServer` đặt `daemon_threads = False` và `block_on_close = True`; `server_close()` sẽ đợi các worker thread không phải daemon kết thúc. Nếu để worker daemon không được chờ, process có thể thoát khi request vẫn đang `sleep`.
- Các request `/work` đã được nhận tiếp tục chạy; những request mới sau khi `stopping` được bật bị từ chối hoặc không còn được listener nhận.
- `event()` ghi `BEGIN`/`DONE`/`CLEAN_STOP` vào file trong named volume. Có `flush` và `os.fsync` để giảm tình huống chỉ nhìn thấy dữ liệu còn trong buffer của process; đây là công cụ giảng dạy, **không thay thế transaction/backup hay bảo đảm phần cứng lưu trữ tuyệt đối**.
- Server không phải framework production: nó không xử lý TLS, auth, giới hạn concurrent requests, reverse proxy drain hoặc idempotency phân tán. Không đưa nguyên mẫu này lên internet.

### 7.3. File `compose.yaml`

~~~yaml
name: graceful-stop-lab

services:
  app:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app.py:/app/app.py:ro
      - work_data:/state
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
    networks:
      - backend
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  probe:
    image: python:3.12-alpine
    profiles: ["tools"]
    networks:
      - backend
    depends_on:
      app:
        condition: service_healthy
    command:
      - python
      - -c
      - "import urllib.request; print(urllib.request.urlopen('http://app:8000/health/ready', timeout=3).status)"

networks:
  backend:

volumes:
  work_data:
~~~

File `.env`:

~~~dotenv
WEB_PORT=8080
APP_MODE=development
~~~

Không có credential thật trong lab. Nếu ứng dụng nhiều service cần MariaDB/Redis hoặc API token, hãy dùng `secrets` cho credential, không nhét token vào URL `/work`, log hay file `events.log`.

Một số chi tiết của cấu hình:

- `app` chạy Python trực tiếp theo exec-form command; signal có cơ hội đến handler của Python.
- `stop_grace_period: 15s` cho request dài `8s` đủ thời gian drain khi stop được gọi sau khi request đã bắt đầu.
- `work_data` nằm **ngoài lớp ghi tạm của container**, giúp so sánh dữ liệu sau khi container dừng/khởi động lại.
- `probe` ở cùng network `backend`, gọi `app:8000`; nó không cần host port.
- Healthcheck dùng loopback `127.0.0.1:8000` **bên trong app container**, không gọi host `8080`.
- `restart: "no"` giúp kết quả stop/kill được giữ lại để quan sát, tránh một chính sách auto-restart che mất trạng thái `exited`.
- `stop_signal: SIGTERM` được khai báo rõ ràng dù đây thường là default; mục đích là cho người học thấy contract dừng giữa Compose và ứng dụng.

### 7.4. Kiểm tra cấu hình trước khi chạy

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose config --services
~~~

Xem kỹ các trường hiệu lực:

| Trường | Giá trị mong đợi |
|---|---|
| `services.app.command` | Python exec-form, không đi qua `sh -c` trung gian. |
| `services.app.stop_signal` | `SIGTERM`. |
| `services.app.stop_grace_period` | `15s`. |
| `services.app.restart` | `"no"`. |
| `services.app.healthcheck` | Probe HTTP `/health/ready` ở cổng container 8000. |
| `services.app.volumes` | `app.py` read-only và named volume `work_data` gắn vào `/state`. |
| `services.probe.depends_on.app` | `condition: service_healthy`. |
| `networks.backend` | Hai service giao tiếp nội bộ qua tên `app`. |

`docker compose config -q` chỉ kiểm tra cấu hình, không chứng minh request đã được drain hoặc Docker có đủ quyền bind mount `app.py`. Hãy thử runtime mới kiểm chứng được.

### 7.5. Khởi động và thử request ngắn

~~~bash
docker compose up -d app
docker compose ps -a
docker compose port app 8000
docker compose logs --tail=50 app
~~~

Nếu chưa đổi `WEB_PORT`, kiểm tra:

~~~bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
curl -i "http://127.0.0.1:8080/work?job=baseline&seconds=1"
~~~

Kết quả mong đợi: hai endpoint health trả HTTP `200`; `/work` trả body `completed baseline` sau khoảng một giây.

Kiểm tra trạng thái volume khi container còn chạy:

~~~bash
docker compose exec -T app cat /state/events.log
~~~

Các dòng quan trọng:

~~~text
APP_START
BEGIN baseline
DONE baseline
~~~

Log ứng dụng cũng ghi các sự kiện tương ứng. `APP_START` nằm ở đầu mỗi lần ứng dụng khởi động, giúp bạn phân chia các lượt thử khi file volume đã tích lũy dữ liệu cũ.

Kiểm tra từ container cùng network:

~~~bash
docker compose --profile tools run --rm -T probe
~~~

Kỳ vọng in `200`. Phép thử này xác nhận service discovery và readiness **lúc đó**, chưa nói gì về graceful shutdown.

## 8. Thử nghiệm A: dừng có kiểm soát khi còn request đang chạy

Mục tiêu: làm một request `8s` đang chạy, sau đó gọi `stop -t 15` và xác nhận request được hoàn tất **trước khi process kết thúc**.

### 8.1. Terminal A: bắt đầu request dài

Mở một terminal ở thư mục `graceful-stop-lab`:

~~~bash
curl -i "http://127.0.0.1:8080/work?job=grace-1&seconds=8"
~~~

Lệnh `curl` giữ kết nối trong lúc app mô phỏng công việc. **Không chạy tiếp phép thử dừng trước khi app đã ghi `BEGIN grace-1`**; nếu chưa có request nào đang chạy, bạn sẽ không kiểm tra được việc drain.

### 8.2. Terminal B: xác minh request đã bắt đầu rồi dừng

Trong một terminal thứ hai, cùng thư mục project:

~~~bash
docker compose exec -T app tail -n 10 /state/events.log
~~~

Đảm bảo đã thấy:

~~~text
BEGIN grace-1
~~~

Sau đó mới gọi:

~~~bash
docker compose stop -t 15 app
docker compose ps -a
~~~

Lệnh `stop` gửi `SIGTERM` và đợi đến 15 giây. Ứng dụng nhận tín hiệu, bắt đầu shutdown listener và đợi request thread đã nhận; request `8s` có thời gian hoàn thành, rồi Python ghi `CLEAN_STOP` và tự thoát.

### 8.3. Quan sát kết quả

Tại Terminal A, kỳ vọng HTTP response chứa:

~~~text
completed grace-1
~~~

Tại Terminal B, container đã dừng, nên `docker compose exec app ...` không còn phù hợp. Có thể đọc volume bằng một container **one-off** dùng cùng service config, không khởi động dependency:

~~~bash
docker compose run --rm -T --no-deps app \
  sh -c 'tail -n 20 /state/events.log'
~~~

Lệnh `run` trên **chạy `tail` thay cho command ứng dụng** trong một container tạm mới, mount cùng named volume. Nó không cần publish cổng host và không tự xóa volume khi `--rm` xóa container tạm.

Kỳ vọng thấy một chuỗi như:

~~~text
APP_START
BEGIN baseline
DONE baseline
BEGIN grace-1
DONE grace-1
CLEAN_STOP
~~~

Bạn có thể thấy thêm sự kiện từ các lần chạy trước; hãy đối chiếu đúng `job=grace-1`. Dấu hiệu có ý nghĩa nhất là **`DONE grace-1` được ghi trước khi process kết thúc**, đồng thời client nhận response thành công.

**Không suy ra graceful chỉ vì `ps -a` hiển thị `Exited (0)`.** Một app có thể thoát `0` khi chưa ghi bền vững hoặc chưa ack đúng; phải kiểm tra kết quả của công việc cụ thể.

## 9. Thử nghiệm B: timeout quá ngắn khiến `stop` trở thành forced termination

Lần này ta dùng đúng lệnh `stop`, nhưng cố ý cho timeout ngắn hơn công việc đang chạy để quan sát đường `SIGTERM → chờ → SIGKILL`.

### 9.1. Khởi động lại service

~~~bash
docker compose start app
docker compose ps -a
~~~

`start` khởi động lại container đã dừng với volume và cấu hình hiện có. Chờ service sẵn sàng theo healthcheck hoặc thử:

~~~bash
curl -fsS http://127.0.0.1:8080/health/ready
~~~

### 9.2. Terminal A: request dài hơn grace period

~~~bash
curl -i "http://127.0.0.1:8080/work?job=forced-1&seconds=12"
~~~

Chờ app ghi `BEGIN forced-1`. Tại Terminal B:

~~~bash
docker compose exec -T app tail -n 10 /state/events.log
~~~

Khi đã thấy marker BEGIN, chạy:

~~~bash
docker compose stop -t 2 app
docker compose ps -a
~~~

Thời gian chờ `2s` **ngắn hơn** thời gian request `12s`. Python đã nhận `SIGTERM` và bắt đầu drain, nhưng chưa hoàn tất job. Khi thời gian đợi hết, Docker có thể gửi `SIGKILL` để buộc container dừng.

### 9.3. Kiểm tra bằng chứng

Terminal A có thể nhận lỗi kiểu `Empty reply from server`, `connection reset` hoặc mất kết nối, thay vì body `completed forced-1`. Loại lỗi cụ thể phụ thuộc thời điểm tiến trình bị kết thúc.

Xem file sau khi container dừng:

~~~bash
docker compose run --rm -T --no-deps app \
  sh -c 'tail -n 25 /state/events.log'
~~~

Trong lượt thử này, bạn thường thấy:

~~~text
APP_START
BEGIN forced-1
~~~

nhưng **không** có dòng `DONE forced-1`, và không có `CLEAN_STOP` **của lần dừng bị cưỡng chế đó**. File có thể vẫn chứa `CLEAN_STOP` từ thử nghiệm graceful trước, nên **không được** chỉ tìm một dòng `CLEAN_STOP` ở bất kỳ đâu rồi kết luận lần cưỡng chế cũng đã dừng an toàn.

Kiểm tra exit code và OOM flag trên container thật:

~~~bash
cid="$(docker compose ps -a -q app)"
docker inspect --format '{{.State.Status}} / exit={{.State.ExitCode}} / oom={{.State.OOMKilled}}' "$cid"
~~~

Một kết quả thường gặp sau `SIGKILL` là `exit=137`, tương ứng mã thoát được biểu diễn như `128 + 9` cho tín hiệu 9. **Đây không phải định luật đủ để xác định nguyên nhân**: OOM kill hoặc các cách kết thúc bằng SIGKILL khác cũng có thể cho 137. `.State.OOMKilled` và logs/sự kiện Engine giúp phân biệt các giả thuyết.

**Mấu chốt:** Lệnh `docker compose stop` không phải lúc nào cũng dẫn đến graceful shutdown. Nó cho cơ hội dừng có kiểm soát, rồi cưỡng chế kết thúc nếu tiến trình không thoát trong timeout.

## 10. Thử nghiệm C: `docker compose kill` bỏ qua thời gian chờ graceful

Bật lại app:

~~~bash
docker compose start app
docker compose ps -a
~~~

Terminal A:

~~~bash
curl -i "http://127.0.0.1:8080/work?job=kill-1&seconds=12"
~~~

Sau khi Terminal B xác nhận file đã có `BEGIN kill-1`:

~~~bash
docker compose kill app
docker compose ps -a
~~~

Thông thường, `docker compose kill` sử dụng `SIGKILL` mặc định. Ứng dụng không có cơ hội chạy `handle_termination` rồi chờ `server_close()`, nên kết quả thường là request mất kết nối, file log có `BEGIN kill-1` nhưng không có `DONE kill-1`.

Bạn có thể dùng explicit signal để tránh nhập nhằng:

~~~bash
docker compose kill -s SIGKILL app
~~~

Lệnh này chỉ minh họa nghĩa cưỡng chế, **không cần chạy thêm nếu container đã bị kill**. Không thử trên service có dữ liệu thật hoặc người dùng đang thao tác.

### `docker compose kill -s SIGTERM` có tương đương `stop` không?

Không nên coi hai lệnh là tương đương.

~~~bash
docker compose kill -s SIGTERM app
~~~

Lệnh trên gửi một tín hiệu `SIGTERM`; ứng dụng **có thể** bắt tín hiệu và tự thoát có kiểm soát. Nhưng lệnh `kill -s SIGTERM` không đồng nghĩa với quy trình `stop` có stop timeout và bước buộc kết thúc nếu process không thoát trong khoảng đã chọn.

Trong vận hành thông thường, muốn **dừng** service và bảo đảm lệnh có hành vi chờ/timeout rõ ràng, dùng `docker compose stop` hoặc `down` với cấu hình grace period thích hợp.

## 11. Dấu hiệu quan sát: exit code 0, 143, 137 và OOM

Mã thoát rất hữu ích, nhưng **không phải chứng chỉ đảm bảo toàn vẹn dữ liệu**.

| Quan sát | Ý nghĩa thường gặp | Điều cần kiểm tra thêm |
|---|---|---|
| `Exited (0)` | Process tự thoát và báo thành công. | Có `DONE`/`CLEAN_STOP` hoặc commit/ack đúng không? Ứng dụng có che lỗi bằng `exit 0` không? |
| `Exited (143)` | Thường tương ứng tiến trình kết thúc do `SIGTERM` (128 + 15) theo cách biểu diễn của shell/runtime. | Có handler graceful hay process bị terminate trực tiếp? Exit 143 tự nó không chứng minh đã drain. |
| `Exited (137)` | Thường tương ứng kết thúc do `SIGKILL` (128 + 9). | Vì stop timeout, `kill`, OOM hay sự cố khác? Xem `OOMKilled` và logs. |
| `running` sau khi nhận stop signal | Process có thể chưa xử lý hoặc còn drain/treo. | Kiểm tra handler, in-flight work, grace period và command/PID 1. |
| `unhealthy` nhưng `running` | Healthcheck không pass trong khi process còn chạy. | Healthcheck không phải signal dừng; không tự suy ra cưỡng chế kết thúc. |

Trong lab, Python có handler `SIGTERM` và tự kết thúc bình thường sau `server_close()` nên thường thấy exit code `0` khi dừng đủ thời gian. Với một chương trình **không** xử lý `SIGTERM` và bị chấm dứt bằng signal mặc định, mã thoát có thể là 143.

Kiểm tra:

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=100 app
~~~

Khi container còn tồn tại:

~~~bash
cid="$(docker compose ps -a -q app)"
docker inspect --format '{{.State.ExitCode}}' "$cid"
docker inspect --format '{{.State.OOMKilled}}' "$cid"
docker inspect --format '{{.State.FinishedAt}}' "$cid"
~~~

Nếu vừa `docker compose down` thì container có thể đã bị **xóa**, không còn đối tượng để `inspect`. Thu thập bằng chứng trước khi xóa container hoặc lưu logs/sự kiện theo chính sách quan sát của tổ chức.

**Không tuyên bố “OOM” chỉ từ 137.** Ngược lại, nếu `OOMKilled=true`, cần điều tra bộ nhớ, giới hạn container và hệ thống, không chỉ tăng stop timeout.

## 12. Dừng có kiểm soát không đồng nghĩa xóa dữ liệu hoặc đổi cấu hình

Dừng, xóa container và xóa volume là ba thao tác khác nhau.

### 12.1. `stop` và `start` giữ container

~~~bash
docker compose stop app
docker compose start app
~~~

`stop` không xóa container. `start` khởi động lại container hiện có; cấu hình environment và bind mount/volume của container vẫn dựa trên lần tạo container đó. Nếu bạn sửa `compose.yaml` hoặc `.env`, chỉ gọi `stop` rồi `start` chưa chắc áp dụng mô hình mới như bạn mong muốn; hãy dùng `docker compose up -d` để Compose đối chiếu và recreate khi cần.

### 12.2. `down` xóa container nhưng thường giữ named volume

~~~bash
docker compose down
~~~

Compose dừng rồi xóa container/network của project, nhưng **không mặc định xóa named volumes**. Trong lab, `work_data` vẫn giữ các dòng `BEGIN`/`DONE` nếu không được xóa bằng cờ hoặc thao tác khác.

Có thể xác minh volume theo tên thực thường được tạo từ project:

~~~bash
docker volume inspect graceful-stop-lab_work_data
~~~

Nếu bạn đổi project name bằng `-p` hoặc cấu hình tên volume thực, cần dùng tên đúng ở Docker Engine thay vì giả định tiền tố như trên.

### 12.3. `down -v` có thể xóa dữ liệu dù process đã dừng rất đẹp

~~~bash
docker compose down -v
~~~

Lệnh trên có cờ xóa named volumes được khai báo trong Compose và anonymous volumes liên quan theo quy tắc Compose. Do đó, **graceful shutdown không bảo vệ dữ liệu khỏi một lệnh dọn volume có chủ đích**.

Trong ứng dụng có MariaDB/PostgreSQL, không dùng `down -v` khi cần giữ dữ liệu. External volumes được khai báo đúng `external: true` không bị Compose xóa bằng `down -v`, nhưng người quản trị vẫn chịu trách nhiệm về lệnh `docker volume rm`, prune, retention và backup riêng.

### 12.4. Có volume không có nghĩa ghi dữ liệu hoàn toàn an toàn khi SIGKILL

Named volume bảo vệ dữ liệu khỏi việc xóa lớp ghi của container; nó **không tự bảo vệ một thao tác ghi đang dở**. Khi process bị `SIGKILL`, buffer user-space chưa flush hoặc transaction chưa commit có thể bị mất/rollback. File có thể tồn tại nhưng thiếu phần cuối.

Trong lab, mỗi event dùng `flush` và `fsync` nên marker `BEGIN` đã ghi thường còn trên volume sau khi kill, còn marker `DONE` chưa được ghi. Đây là bằng chứng của một công việc bị cắt ngang, **không phải chứng minh volume hỏng**. Với database thật, phải dựa trên transaction và cơ chế recovery/backup của chính database.

## 13. Với HTTP API: ngừng nhận mới, hoàn tất đang xử lý, ngừng được traffic định tuyến

Khi một HTTP API nhận `SIGTERM`, trình tự hợp lý thường là:

1. Đánh dấu instance không còn ready.
2. Thông báo hoặc cập nhật thành phần điều hướng request để không gửi traffic mới, nếu hệ thống có cơ chế đó.
3. Ngừng accept request mới hoặc trả lỗi có kiểm soát cho request mới.
4. Cho request đang xử lý hoàn tất trong giới hạn thời gian, hoặc hủy an toàn.
5. Flush logs/metrics, đóng client kết nối DB/queue và giải phóng resource.
6. Thoát process trước khi hết `stop_grace_period`.

### Trường hợp có reverse proxy

Nếu có `gateway` Nginx ở trước `api`:

~~~text
Client -> gateway -> api -> database
~~~

`api` có thể đã chuyển readiness sang false nhưng gateway **chưa biết** hoặc chưa cập nhật upstream; một số request mới vẫn có thể được chuyển tới API. Compose local không cung cấp draining traffic hoàn chỉnh như một load balancer tích hợp. Cần phối hợp readiness, cấu hình proxy/service discovery và cách API từ chối request mới.

### Khi client đã timeout nhưng server còn xử lý

Một vấn đề khác: client có thể hủy request sau khi chờ lâu, trong khi server đã commit kết quả. Nếu client gửi lại request, có thể tạo bản ghi trùng. Graceful shutdown giảm xác suất cắt ngang, nhưng **không giải quyết trùng lặp giao dịch**. Nên có idempotency key hoặc cơ chế giao dịch phù hợp cho thao tác tạo thanh toán/đơn hàng.

### Quan sát request drain thực sự

Một test tốt không chỉ đợi process exited mà còn:

- Bắt đầu một request có ID duy nhất.
- Xác nhận server đã nhận request trước khi gửi tín hiệu.
- Dừng service với grace period đủ lớn.
- Kiểm tra client nhận kết quả hoặc cách hủy được định nghĩa.
- Kiểm tra dữ liệu/transaction tương ứng được commit hoặc rollback đúng cách.
- Kiểm tra request mới không được nhận sau khi draining bắt đầu, theo thiết kế.

Lab `grace-1` và `forced-1` là bản thu nhỏ của chuỗi kiểm tra này.

## 14. Với worker/queue: bảo đảm không mất và không xử lý trùng việc

Một worker thường lặp:

~~~text
Nhận message -> xử lý -> ghi kết quả -> xác nhận ACK
~~~

Khi nhận `SIGTERM`, lựa chọn an toàn tùy queue:

- Ngừng fetch message mới.
- Hoàn tất message đang xử lý trong grace period, **chỉ ACK sau khi side effect đã được commit** nếu mô hình queue yêu cầu.
- Nếu không thể hoàn tất, không ACK vội; dùng visibility timeout/lease, NACK hoặc requeue để job được xử lý lại.
- Bảo đảm job idempotent để xử lý lặp không phá dữ liệu.
- Đóng kết nối queue sau khi đã xử lý/bàn giao message.

### Hai lỗi kinh điển

| Thứ tự sai | Rủi ro |
|---|---|
| ACK message trước, rồi mới ghi DB | Khi SIGKILL giữa hai bước, message đã bị xóa khỏi queue nhưng dữ liệu chưa được ghi → **mất việc**. |
| Ghi DB trước, nhưng client chưa nhận ACK thì process chết | Message có thể được giao lại → **xử lý trùng**, nếu không có idempotency/deduplication. |

Không có một thứ tự đơn giản bảo đảm “exactly once” trong mọi hệ thống phân tán. Graceful shutdown là một phần của chiến lược, còn transaction/outbox/idempotency là các cơ chế giải quyết tính nhất quán khi lỗi vẫn xảy ra.

### Khi job dài hơn thời gian shutdown

Nếu job xử lý trong 30 phút nhưng grace period là 30 giây, không nên mặc định tăng timeout lên 30 phút. Hãy thiết kế checkpoint, lưu trạng thái, giới hạn lease và xử lý lại an toàn. Khi có yêu cầu thật sự chạy cho xong, phải cân nhắc thời gian triển khai, tải hạ tầng và rủi ro treo.

## 15. Với database: transaction, WAL và volume không thay signal handler

Một database như MariaDB hoặc PostgreSQL có cơ chế phục hồi khi gặp crash, nhưng đó **không phải lý do** để cố ý dùng SIGKILL trong triển khai thông thường.

Giả sử:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    stop_grace_period: 1m
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

Đây là **snippet minh họa**; trước khi chạy phải tạo hai file secret bảo mật, bảo đảm cấu hình DB hợp lệ và kiểm tra image/driver tương ứng. Nó nhấn mạnh:

- `stop_grace_period: 1m` cho database thời gian dừng có kiểm soát theo quy trình engine DB và trạng thái thực tế. Không lấy một phút này làm chuẩn bắt buộc cho mọi database.
- `db_data` giữ file dữ liệu qua recreate container, nhưng không bảo đảm transaction đang viết đã commit đúng vào thời điểm SIGKILL.
- `healthcheck` đo readiness/khả năng chấp nhận kết nối theo script của image, không tự phục hồi từ crash hoặc bảo đảm backup.
- `MARIADB_*_FILE` giúp image đọc mật khẩu từ secret mount thay vì plaintext trong Compose. Nếu dữ liệu DB đã khởi tạo, thay file secret không tự đổi account/password trong DB cũ.
- Nếu workload của DB vẫn đang hoạt động khi process dừng, ứng dụng phía trên cần xử lý timeout/retry/transaction rollback thay vì giả định kết nối còn dùng được.

**Với production, phải có backup/restore được kiểm thử, giám sát disk space, kế hoạch nâng cấp và runbook shutdown của engine DB.** Một lệnh stop có timeout đủ lớn vẫn không thay thế recovery policy.

## 16. Quan hệ `depends_on` và thứ tự dừng nhiều service

Một stack nhiều service có thể mô tả:

~~~yaml
services:
  gateway:
    image: nginx:1.27-alpine
    depends_on:
      api:
        condition: service_healthy

  api:
    image: example/api:dev
    depends_on:
      db:
        condition: service_healthy

  db:
    image: mariadb:11.4
~~~

Đây là trích đoạn minh họa quan hệ; chưa bao gồm đầy đủ cấu hình database/API.

Khi dựng stack, Compose điều phối startup theo dependency: `db` trước `api`, rồi `gateway`. Khi stop/down stack theo đồ thị phụ thuộc, Compose thường xử lý service phụ thuộc trước dependency: gateway trước API, API trước DB.

Mục đích là giảm khả năng một service còn cần DB nhưng DB đã bị tắt. Tuy nhiên:

- `depends_on` không tạo network, cấp secret hay sao chép biến môi trường.
- `depends_on.condition: service_healthy` chủ yếu giúp điều phối điều kiện startup; nó **không theo dõi và tự restart** API khi DB mất kết nối về sau.
- Thứ tự stop không bảo đảm toàn bộ request đã drain nếu timeout của API quá ngắn.
- API có thể đang có background job sau khi gateway đã dừng; chính API phải tự xử lý job còn dở.
- Lệnh dừng chỉ một service, ví dụ `docker compose stop db`, có thể gây mất kết nối cho API còn chạy; đừng coi dependency graph là cơ chế quản trị giao dịch.

### Ưu tiên thời gian dừng theo vai trò

Thông thường cần nghĩ theo chuỗi:

1. Ngừng nguồn request/job mới ở phía trước.
2. Chờ service xử lý in-flight work.
3. Dừng worker/API sau khi đã hoàn tất hoặc bàn giao công việc.
4. Để database/queue có đủ thời gian dừng an toàn.
5. Sau đó mới dọn container/network hoặc triển khai phiên bản mới.

Cấu hình `stop_grace_period` theo từng service giúp đáp ứng nhu cầu khác nhau. Không cần và không nên đặt một thời gian giống nhau cho gateway, API, worker và database nếu chu kỳ công việc khác nhau.

## 17. `restart`, `stop`, `kill` và healthcheck không thể thay nhau

Trong Compose, những cơ chế này phục vụ những câu hỏi khác nhau.

| Cơ chế | Câu hỏi mà nó giải quyết | Giới hạn |
|---|---|---|
| `stop_signal` | Dùng tín hiệu nào để **yêu cầu** tiến trình dừng? | Ứng dụng phải hiểu và xử lý đúng. |
| `stop_grace_period` | Đợi tối đa bao lâu trước khi buộc kết thúc? | Không tự drain hoặc commit dữ liệu. |
| `services.app.restart` | Khi process/container thoát, runtime có thử khởi động lại không? | Không tự restart chỉ vì `unhealthy`, không sửa dữ liệu đã ghi dở. |
| `healthcheck` | Probe cho biết trạng thái healthy/unhealthy? | Không tự dừng hoặc force kill container. |
| `depends_on` | Dịch vụ nào cần chạy trước và theo điều kiện nào? | Không thay thế shutdown handler hoặc retry sau startup. |
| `docker compose kill` | Cần gửi signal ngay cho container? | Mặc định có thể cắt ngang cleanup; không phải graceful stop. |
| `docker compose down` | Cần dừng và xóa container/network của project? | Không bảo đảm data consistency nếu app không shutdown đúng. |

### Restart policy và dừng có chủ đích

Service có thể khai báo:

~~~yaml
services:
  worker:
    image: example/worker:dev
    restart: unless-stopped
~~~

`unless-stopped` hướng đến việc giữ service chạy sau những lần thoát ngoài ý muốn, nhưng **dừng do người vận hành yêu cầu** được xử lý khác crash. Đừng dùng restart policy để biện minh cho việc kill process đang xử lý transaction: dù worker lên lại, phần việc đang dở vẫn cần idempotency/replay và xác minh.

Trong lab, `restart: "no"` giúp quan sát rõ sự khác nhau mà không bị một lần restart tự động đưa container trở lại trạng thái `running` ngay sau khi kill.

### `docker compose restart` không áp dụng environment mới theo cách `up` recreate

Nếu sửa `.env` hoặc `compose.yaml`, chạy:

~~~bash
docker compose restart app
~~~

chỉ làm vòng dừng/khởi động lại container theo quy tắc Compose, không mặc định tạo container mới với environment đã thay. Khi cần áp dụng cấu hình mới, dùng `docker compose config` để kiểm tra rồi `docker compose up -d` để Compose xác định việc recreate. Cả hai trường hợp cần thời gian dừng phù hợp nếu có request đang chạy.

## 18. Chẩn đoán khi dừng không an toàn

### 18.1. Trình tự điều tra

~~~mermaid
flowchart TD
    A["Container dừng nhưng dữ liệu/<br/>request không hoàn chỉnh"] --> B["Kiểm tra lệnh dừng:<br/>stop, down, restart hay kill?"]
    B --> C["Kiểm tra stop_signal,<br/>stop_grace_period/-t"]
    C --> D["Kiểm tra PID 1 và<br/>handler SIGTERM thực tế"]
    D --> E{"Có log bắt đầu drain?"}
    E -->|Không| F["Shell wrapper, signal sai,<br/>process crash hoặc log thiếu"]
    E -->|Có| G{"Có log hoàn tất job/<br/>commit và CLEAN_STOP?"}
    G -->|Không| H["Timeout quá ngắn, job treo,<br/>SIGKILL, OOM hoặc app lỗi"]
    G -->|Có| I["Kiểm tra client result,<br/>database/queue/file thật"]
    I --> J["Đánh giá an toàn theo<br/>kết quả nghiệp vụ"]
~~~

### 18.2. Bảng lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách điều tra/khắc phục |
|---|---|---|
| `stop` mất gần đúng timeout rồi container exit 137 | App chưa thoát trước deadline, Docker dùng `SIGKILL`. | Xem log drain, request đang chạy, `stop_grace_period` và handler. |
| `kill` làm mất log cleanup | `SIGKILL` không cho chạy handler, buffer có thể chưa flush. | Dùng `stop` cho vận hành thường lệ; kiểm tra dữ liệu/queue sau force. |
| Gửi SIGTERM nhưng app không ghi log dừng | PID 1 là shell không forward, app chưa có handler hoặc tín hiệu không đúng. | Kiểm tra `command`/`ENTRYPOINT`, `exec`, `init: true` và `stop_signal`. |
| App vẫn nhận request mới trong khi shutdown | Không có state draining hoặc proxy tiếp tục định tuyến. | Chuyển readiness, từ chối việc mới và phối hợp routing. |
| App trả exit 0 nhưng request chưa xong | Handler tự thoát sớm, worker daemon thread bị cắt, hoặc code báo success sai. | Kiểm tra request ID, file/DB marker, worker threads và client status. |
| `Exited (143)` sau stop | Process kết thúc do SIGTERM theo xử lý mặc định. | Không tự gọi đó là graceful; cần bằng chứng cleanup. |
| `Exited (137)` nhưng chưa ai dùng `kill` | Stop timeout, OOM hoặc một nguồn SIGKILL khác. | `docker inspect .State.OOMKilled`, event/log Engine và lệnh vận hành. |
| Named volume vẫn còn nhưng file thiếu `DONE` | Job bị cắt ngang trước khi ghi, không phải nhất thiết volume mất. | Kiểm tra `BEGIN`, nguyên nhân kill và thiết kế transaction/checkpoint. |
| App không restart sau `docker compose stop` | Dừng có chủ đích được runtime xử lý khác process crash. | Dùng `docker compose start` hoặc `up -d` phù hợp. |
| App lại chạy sau khi process crash | Có restart policy; bằng chứng state bị che sau lần restart. | Đọc logs và restart count, kiểm tra exit code/lịch sử khi có thể. |
| `docker compose down` rồi không inspect được container | `down` đã xóa đối tượng container. | Thu `ps`/`inspect` trước khi `down` hoặc dùng hệ thống log/event. |
| `down -v` làm mất dữ liệu DB | Cờ `-v` xóa named/anonymous volume thuộc phạm vi quản lý. | Khôi phục từ backup; tránh `-v` ở workflow cần giữ dữ liệu. |
| Worker bị xử lý trùng job sau restart | Message được phát lại sau crash, logic thiếu idempotency. | Dùng ACK sau commit, deduplication, transaction/outbox/checkpoint. |
| Tăng grace period nhưng ứng dụng vẫn treo | Process không xử lý SIGTERM hoặc deadlock/lock lâu dài. | Sửa code/handler, instrument shutdown, đặt timeout có căn cứ. |
| Healthcheck chuyển unhealthy khi đang drain | Readiness được đặt false, có thể là thiết kế dự kiến. | Đối chiếu log SIGTERM và request đang drain; không coi nó tự là nguyên nhân force kill. |
| CI báo PASS dù request bị reset | Script bỏ qua exit code của curl hoặc chỉ nhìn exit code `stop`. | Kiểm tra status/response của client và marker/transaction, giữ mã thoát test. |

### 18.3. Lệnh quan sát cốt lõi

Khi container đang chạy:

~~~bash
docker compose ps -a
docker compose config
docker compose logs --timestamps --tail=100 app
docker compose port app 8000
~~~

Khi còn container ID:

~~~bash
cid="$(docker compose ps -a -q app)"
docker inspect --format '{{.State.Status}} / {{.State.ExitCode}} / {{.State.OOMKilled}}' "$cid"
~~~

Khi container đã dừng nhưng volume vẫn tồn tại:

~~~bash
docker compose run --rm -T --no-deps app \
  sh -c 'tail -n 30 /state/events.log'
~~~

**Không đưa toàn bộ `docker inspect`, `printenv` hay health logs lên issue công khai** nếu chứa thông tin nhạy cảm. Với hệ thống thật, lọc đúng trường cần thiết và không in secrets vào log shutdown.

## 19. Kiểm thử shutdown trong CI: chứng minh kết quả, không chỉ đếm thời gian

Nếu một workflow kiểm thử tích hợp chỉ làm:

~~~bash
docker compose up -d
docker compose stop
echo "shutdown passed"
~~~

thì nó chưa kiểm tra request đã hoàn tất trước khi container dừng. Lệnh `stop` có thể đã phải dùng `SIGKILL`. Cần **bằng chứng từ cả phía client và phía dữ liệu**.

### 19.1. Quy trình CI được khuyến nghị

1. Kiểm tra `docker compose config -q`.
2. Khởi động app và đợi readiness/healthcheck.
3. Bắt đầu request có ID duy nhất, chủ động tạo công việc chưa hoàn thành.
4. **Xác minh server đã ghi BEGIN** trước khi gửi stop signal.
5. Dùng `docker compose stop -t` với timeout dựa trên SLA shutdown.
6. Đợi client hoàn thành và kiểm tra exit code/status/response.
7. Đọc volume hoặc DB/queue để xác nhận marker/transaction tương ứng.
8. Thu logs/`ps -a`/exit code khi test fail, giữ đúng mã lỗi bài test.
9. Dọn stack bằng `down` đúng project, không xóa volume dữ liệu khi còn cần phân tích.

### 19.2. Ví dụ Bash kiểm thử request dài

Ví dụ sau dành cho **lab**, từ thư mục có `compose.yaml` và `app.py`. Chỉ dùng trên project thử nghiệm:

~~~bash
#!/usr/bin/env bash
set -u

rc=0
docker compose config -q || rc=$?
if [ "$rc" -eq 0 ]; then
  docker compose up -d app || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  # Đợi app ready với số lần thử hữu hạn; up -d chưa bảo đảm readiness.
  ready=0
  for ((i=0; i<60; i++)); do
    if curl -fsS http://127.0.0.1:8080/health/ready >/dev/null 2>&1; then
      ready=1
      break
    fi
    sleep 0.2
  done
  if [ "$ready" -ne 1 ]; then
    echo "Application never became ready" >&2
    rc=1
  fi
fi

if [ "$rc" -eq 0 ]; then
  # Dùng ID khác nhau để không nhận nhầm marker ở lần chạy cũ trên volume.
  job_id="ci-grace-${RANDOM}-$$"
  curl -fsS "http://127.0.0.1:8080/work?job=${job_id}&seconds=8" &
  request_pid=$!

  # Chỉ gửi stop sau khi chắc chắn server đã nhận request.
  started=0
  for ((i=0; i<60; i++)); do
    if docker compose exec -T app grep -Fqx "BEGIN ${job_id}" \
        /state/events.log 2>/dev/null; then
      started=1
      break
    fi
    sleep 0.2
  done

  if [ "$started" -eq 0 ]; then
    echo "Server did not confirm BEGIN" >&2
    rc=1
  else
    docker compose stop -t 15 app || rc=$?
  fi

  wait "$request_pid" || rc=$?

  # Đọc volume sau stop bằng container chạy một lần, không cần app running.
  docker compose run --rm -T --no-deps app \
    grep -Fqx "DONE ${job_id}" /state/events.log || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=100 app
fi

docker compose down || true
exit "$rc"
~~~

**Giới hạn và lưu ý của script:**

- Đây là ví dụ Bash/Linux/macOS/WSL, không phải cú pháp PowerShell. `curl -fsS` trả nonzero khi request gặp lỗi HTTP thông thường hoặc lỗi kết nối. Với API thật cần thêm assertion về payload và transaction.
- Script có bước đợi readiness hữu hạn. Nếu port host khác 8080, cần lấy cổng thật bằng `docker compose port app 8000` và dùng đúng endpoint; ví dụ giả định `.env` sử dụng `WEB_PORT=8080`.
- Loop chờ `BEGIN` có hạn định, tránh gửi stop trước khi request được nhận và tránh chờ vô hạn.
- `rc` giữ mã lỗi quan trọng; bước thu log và `down` không nên chuyển test fail thành pass.
- Một marker `DONE` cho job ID riêng xác nhận logic lab đã chạy tới cuối, nhưng trong ứng dụng thật cần kiểm tra dữ liệu/transaction đã commit và outcome phía client.
- CI chạy song song nên dùng tên project riêng, host port không trùng và volume dữ liệu cô lập; đừng để nhiều job test cùng ghi vào một volume external cố định.

### 19.3. Thử forced path trong CI

Có thể biến bài test trên thành bài test **kỳ vọng bị ngắt** bằng cách dùng `seconds=12` và `docker compose stop -t 2 app`, rồi kiểm tra:

- Có marker `BEGIN` của job.
- **Không có marker `DONE`** cho job đó.
- Client không báo request hoàn tất thành công.
- Container đã dừng và lý do/exit code được ghi nhận.
- Ứng dụng thiết kế có khả năng retry, rollback hoặc bàn giao công việc dở khi được khởi động lại.

Với sản phẩm thật, test cần xác minh điều kiện **recovery** sau forced shutdown, không dừng ở việc xác nhận “server bị kill như mong đợi”. Một hệ thống đáng tin cậy cần khôi phục hoặc giải quyết công việc chưa hoàn tất.

## 20. Runbook vận hành an toàn khi cần dừng một stack

Trước một lần bảo trì hoặc triển khai thay image, người vận hành nên kiểm tra:

| Câu hỏi | Lý do |
|---|---|
| Service đang xử lý request/job loại nào và tối đa bao lâu? | Chọn grace period phù hợp hoặc cần cơ chế bàn giao. |
| Có thể ngừng traffic mới từ gateway/load balancer trước không? | Giảm số request mới đến trong lúc shutdown. |
| Ứng dụng có handler `SIGTERM` và hỗ trợ drain không? | Nếu không, tăng timeout đơn thuần không giải quyết. |
| `command`/`ENTRYPOINT` có làm tín hiệu tới app đúng không? | Tránh shell wrapper nuốt tín hiệu. |
| Database/queue có timeout, ACK và transaction đúng không? | Bảo vệ tính nhất quán khi có lỗi không thể tránh. |
| Dữ liệu quan trọng nằm trong named/external volume và có backup không? | Dừng an toàn không thay backup và retention. |
| Các service phụ thuộc có thứ tự dừng hợp lý không? | API không nên mất DB trước khi hoàn tất công việc nếu còn điều phối được. |
| Có thể quan sát log, exit code, OOM và request ID không? | Phân biệt shutdown thật và kill sau timeout. |
| Khi forced shutdown không tránh được, kế hoạch recovery là gì? | Xử lý message phát lại, transaction rollback, migration và file dở. |
| Có ai đang định dùng `down -v` hoặc prune không? | Tránh xóa dữ liệu không liên quan đến mục tiêu stop. |

### Quy trình ngắn gọn

~~~bash
# 1. Xem cấu hình thực tế và các container.
docker compose config
docker compose ps -a

# 2. Yêu cầu dừng có kiểm soát.
docker compose stop -t 30 app

# 3. Kiểm tra quá trình và mã thoát.
docker compose ps -a
docker compose logs --timestamps --tail=100 app

# 4. Chỉ sau khi đã xác minh dữ liệu, mới thực hiện bước tiếp theo.
# docker compose down
~~~

Đừng mặc định 30 giây là chuẩn cho mọi service; thay bằng một timeout đã được xác nhận qua đo đạc và yêu cầu nghiệp vụ. Nếu lệnh stop kết thúc nhưng bằng chứng cho thấy job chưa hoàn thành, hãy điều tra và thực hiện recovery thay vì coi bước 2 đã thành công về nghiệp vụ.

## 21. Bài tập thực hành

### Bài A — Đọc chính xác trình tự `stop`

Một service có:

~~~yaml
services:
  app:
    image: example/app:dev
    stop_signal: SIGTERM
    stop_grace_period: 20s
~~~

Hãy trả lời:

1. Tín hiệu Docker gửi đầu tiên khi stop là gì?
2. Nếu process tự thoát sau 5 giây, Docker có cần dùng `SIGKILL` không?
3. Nếu process không thoát sau 20 giây, điều gì có thể xảy ra?
4. Vì sao `docker compose stop` thành công không bảo đảm ứng dụng đã commit tất cả transaction?

**Tiêu chí đạt:** Phân biệt lệnh stop tạo cơ hội graceful và hành vi thực tế do app quyết định.

### Bài B — Chứng minh graceful bằng in-flight request

Với `graceful-stop-lab`:

~~~bash
docker compose up -d app
~~~

Terminal A gọi `/work?job=grace-a&seconds=8`, Terminal B đợi `BEGIN grace-a` rồi chạy:

~~~bash
docker compose stop -t 15 app
~~~

Đọc `/state/events.log` bằng one-off container như phần 8.

**Tiêu chí đạt:** Có `BEGIN grace-a`, `DONE grace-a` và `CLEAN_STOP` của lượt dừng này; client nhận kết quả thành công. Nêu vì sao chỉ kiểm tra `Exited (0)` chưa đủ.

### Bài C — Chứng minh timeout biến `stop` thành forced stop

Khởi động lại app, bắt đầu job `forced-a` kéo dài 12 giây. Sau khi thấy BEGIN:

~~~bash
docker compose stop -t 2 app
~~~

**Tiêu chí đạt:** Nhận diện request bị cắt ngang, thiếu `DONE forced-a`, có thể exit 137; giải thích vì sao việc dùng lệnh `stop` không bảo đảm graceful khi timeout quá ngắn.

### Bài D — So sánh `kill` với `stop`

Hãy nêu khác biệt giữa:

~~~bash
docker compose stop -t 20 app
docker compose kill -s SIGKILL app
docker compose kill -s SIGTERM app
~~~

**Tiêu chí đạt:** Trình bày được đường đợi/force của `stop`, bản chất không thể bắt của `SIGKILL` và việc `kill -s SIGTERM` chỉ gửi tín hiệu chứ không thay thế chính sách stop grace.

### Bài E — Sửa shell wrapper nuốt tín hiệu

Giả sử service chạy:

~~~yaml
command: ["/bin/sh", "-c", "python /app/server.py"]
~~~

Viết lại bằng exec-form hoặc shell có `exec`. Sau đó mô tả cách kiểm tra app nhận `SIGTERM` bằng log handler và test request dài. Giải thích `init: true` hỗ trợ gì, và vì sao nó không tự drain request.

### Bài F — Worker queue và ACK

Worker nhận message `order-42`, cập nhật DB, rồi ACK queue. Phân tích hai trường hợp bị SIGKILL: trước DB commit và sau DB commit nhưng trước ACK. Đề xuất cách dùng transaction, idempotency key và redelivery để tránh mất hoặc xử lý trùng đơn hàng.

**Tiêu chí đạt:** Không khẳng định chỉ cần tăng `stop_grace_period` sẽ giải quyết mọi lỗi phân tán.

### Bài G — Nhận diện nguyên nhân `exit 137`

Một container exit 137. Lập checklist: lệnh vận hành gần nhất, `stop_grace_period`, thời gian drain, `.State.OOMKilled`, logs và sự kiện Docker. Giải thích vì sao không thể kết luận “đã bị SIGKILL do timeout” chỉ từ số 137.

### Bài H — Dữ liệu trên volume và dừng cưỡng chế

Trong lab, sau khi job bị force kill, chạy lại container và đọc file `events.log`. Giải thích vì sao `BEGIN` có thể tồn tại còn `DONE` không có, mặc dù named volume vẫn được giữ. Phân biệt durability của dữ liệu **đã ghi** với atomicity của **một công việc đang thực hiện**.

### Bài I — CI giữ mã lỗi và thu bằng chứng

Viết một test chạy request dài, đợi BEGIN, gọi stop, kiểm tra response và marker DONE. Nếu thiếu DONE, script phải trả exit code khác 0 và in `ps -a`/`logs` trước khi dọn project.

**Tiêu chí đạt:** Không viết `docker compose stop; echo PASS` mà thiếu kiểm thử nghiệp vụ.

### Bài J — Review một kế hoạch bảo trì nhiều service

Một stack gồm `gateway` → `api` → `db`, cùng `worker` đọc queue và ghi DB. Đề xuất thứ tự tạm dừng traffic, drain request/job, stop service và cuối cùng stop DB. Ghi rõ nơi cần secret, network, healthcheck, volume, backup và phép thử recovery.

**Tiêu chí đạt:** Phân biệt thứ tự Compose có thể hỗ trợ với các bước app/operator vẫn phải tự triển khai.

## 22. Câu hỏi ôn tập

1. Dừng container và dừng ứng dụng an toàn khác nhau ở điểm nào?
2. Trình tự Docker Compose thường thực hiện khi gọi `docker compose stop` là gì?
3. Vì sao `SIGTERM` chỉ là yêu cầu dừng, không phải lời bảo đảm graceful shutdown?
4. Tại sao `SIGKILL` không thể được dùng để chạy cleanup handler?
5. `stop_signal` khác `stop_grace_period` như thế nào?
6. Điều gì xảy ra nếu tiến trình không thoát trước khi `stop_grace_period` kết thúc?
7. Vì sao shell wrapper không dùng `exec` có thể khiến app không nhận đúng tín hiệu?
8. `init: true` hỗ trợ tín hiệu và zombie processes ra sao? Nó có tự commit transaction không?
9. Vì sao một server nên ngừng nhận request mới trước khi đợi request đang chạy?
10. Vì sao readiness có thể chuyển `503` trong lúc app vẫn còn sống và đang drain?
11. `docker compose kill -s SIGTERM` có hoàn toàn tương đương `docker compose stop` không?
12. Exit code `143` thường liên quan tới signal nào? Nó có đủ chứng minh dừng an toàn không?
13. Vì sao exit code `137` cần được đối chiếu với `OOMKilled` và logs?
14. Nếu named volume còn tồn tại, vì sao một job bị SIGKILL vẫn có thể thiếu kết quả cuối?
15. Vì sao `docker compose down -v` có thể làm mất dữ liệu dù ứng dụng shutdown bình thường?
16. Với worker queue, tại sao ACK trước commit và commit trước ACK đều có rủi ro trong những trường hợp crash khác nhau?
17. `depends_on` giúp thứ tự dừng thế nào và điều gì nó không bảo đảm?
18. Vì sao chỉ nhìn `docker compose ps -a` hoặc exit code `0` là chưa đủ đánh giá tính đúng đắn của một transaction?
19. Khi nào nên tăng stop timeout và khi nào cần thiết kế checkpoint/idempotency?
20. Một bài kiểm thử graceful shutdown cần quan sát ít nhất những bằng chứng nào từ client, process và dữ liệu?

**Ghi nhớ:** **Dừng có kiểm soát** là ứng dụng nhận tín hiệu có thể xử lý, ngừng nhận việc mới, hoàn tất/bàn giao việc đang chạy, flush/commit đúng cách và tự thoát trước deadline. **Cưỡng chế kết thúc** cắt mất cơ hội đó, dù container cuối cùng cũng ở trạng thái `exited`. Với Docker Compose, `stop_signal` và `stop_grace_period` giúp **tạo cơ hội graceful**, còn `docker compose kill` hoặc timeout quá ngắn có thể khiến process bị `SIGKILL`. Phải kiểm tra request, transaction, queue và dữ liệu thực tế; volume, healthcheck, network, secrets, restart policy và dependency order đều có vai trò riêng nhưng không thay thế logic shutdown an toàn của ứng dụng.

