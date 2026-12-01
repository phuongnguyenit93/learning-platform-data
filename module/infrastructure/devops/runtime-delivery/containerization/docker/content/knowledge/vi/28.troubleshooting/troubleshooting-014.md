# Xác minh sau sửa và lưu tình huống tái hiện để phòng ngừa

## 1. Sửa xong chưa có nghĩa sự cố đã được giải quyết

Một Docker container từng liên tục restart, một API trả HTTP 503, một worker không đọc được volume hoặc một service Compose không kết nối được database. Sau khi người vận hành thay một dòng cấu hình, lệnh `docker compose up -d` thành công và màn hình báo container `Up`. Có thể kết luận sự cố đã khắc phục chưa?

**Chưa đủ bằng chứng.** Container đang chạy chỉ cho thấy tiến trình container chưa dừng tại thời điểm quan sát. Ứng dụng vẫn có thể chưa sẵn sàng nhận request, lặp lỗi sau vài phút, mất dữ liệu khi recreate, hoặc vẫn giữ cấu hình sai trên một node khác.

Một quy trình xử lý sự cố có chất lượng cần trả lời ba câu hỏi **riêng biệt**:

1. **Fix đã được áp dụng đúng nơi chưa?** Image, Compose config, Docker context, container được recreate hay chỉ restart, quyền volume và môi trường thực tế có đúng với thay đổi dự kiến?
2. **Lỗi đã hết và hành vi nghiệp vụ được phục hồi chưa?** Có kiểm thử tích cực, tiêu chí chấp nhận, quan sát độ ổn định và xác nhận không có hồi quy ngoài phạm vi sửa?
3. **Lần sau có nhận biết và tái hiện được sự cố không?** Có hồ sơ trước/sau, tình huống tái hiện tối thiểu (*minimal reproducible example*), regression test, runbook và biện pháp phòng ngừa?

Ví dụ: thay `restart: always` giúp một API crash được khởi động liên tục, nhưng **không chứng minh bug khiến API crash đã được chữa**. Tăng `stop_grace_period` có thể làm hết exit 137 lúc shutdown, nhưng vẫn cần kiểm tra cleanup đã hoàn thành. Tạo lại một volume rỗng có thể khiến container healthy mà dữ liệu cần thiết đã biến mất.

```mermaid
flowchart TD
    A["Phát hiện triệu chứng"] --> B["Ghi baseline + giả thuyết"]
    B --> C["Tái hiện có kiểm soát"]
    C --> D["Áp dụng một thay đổi có căn cứ"]
    D --> E{"Xác nhận fix đã áp dụng?"}
    E -->|"Không"| D
    E -->|"Có"| F{"Behavior + invariants + stability đạt?"}
    F -->|"Không"| B
    F -->|"Có"| G["Ghi evidence trước/sau"]
    G --> H["Lưu reproducer tối thiểu"]
    H --> I["Thêm regression test / cảnh báo / runbook"]
    I --> J["Đóng sự cố với owner và tiêu chí rõ ràng"]
```

Trong module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, cách làm này gắn trực tiếp với Docker Engine, image, runtime config, network, volume, BuildKit, Compose, security và tài nguyên. Mục tiêu không phải học thêm một lệnh debug đơn lẻ, mà học **chứng minh kết quả sửa chữa và biến sự cố thành tài sản tri thức có thể kiểm thử**.

## 2. Phân biệt triệu chứng, nguyên nhân gốc, fix và phòng ngừa

Một incident có ít nhất bốn lớp:

| Lớp | Câu hỏi | Ví dụ minh họa |
|---|---|---|
| **Triệu chứng** | Người dùng hoặc hệ thống thấy gì sai? | `GET /ready` trả `503`; healthcheck `unhealthy` |
| **Nguyên nhân gốc** | Điều kiện nào tạo ra lỗi? | Service dùng `APP_MODE=broken` thay vì `ready` |
| **Sửa chữa trực tiếp** | Thay đổi nào làm hệ thống hoạt động trở lại? | Sửa environment trong Compose, recreate container |
| **Phòng ngừa** | Điều gì ngăn lỗi lặp lại hoặc phát hiện sớm hơn? | Validate env, smoke test `/ready` trong CI, alert health |

Không phải lúc nào root cause cũng được biết ngay khi khôi phục dịch vụ. Trong tình huống khẩn cấp, có thể dùng một **mitigation** để giảm ảnh hưởng trước, nhưng phải ghi rõ “đã giảm tác động, còn điều tra nguyên nhân” thay vì tuyên bố đã sửa tận gốc.

### 2.1. Fix thực sự phải thay đổi điều kiện gây lỗi

Ví dụ một image bị `exec format error` khi chạy trên ARM64. Chỉ liên tục restart container không chữa được vấn đề kiến trúc. Fix có thể là phát hành image multi-platform đúng `linux/arm64` hoặc triển khai trên node phù hợp; xác minh bằng manifest, kiến trúc node và chạy smoke test thực tế.

Một bind mount `/data` không ghi được do UID/GID không khớp cũng không nên “chữa” bằng cách chuyển ứng dụng về root, `chmod 777` toàn bộ host directory hoặc bật `privileged`. Biện pháp đó có thể che triệu chứng bằng cách làm giảm an toàn. Fix cần giữ đúng ràng buộc least privilege và được kiểm tra qua owner/mode/mount.

### 2.2. Acceptance criteria phải có trước khi bấm “resolved”

Tiêu chí tốt phải **quan sát được** và kiểm tra lại được:

- API trả status/response đúng ở endpoint nghiệp vụ và endpoint readiness.
- Container dùng đúng image digest/config mới, ở Engine/context đúng.
- Không tăng restart count bất thường trong cửa sổ quan sát đã xác định.
- Healthcheck `healthy` nếu service có healthcheck; không chỉ `Up`.
- Worker nhận và xác nhận job theo đúng hợp đồng, không tạo side effect trùng.
- Dữ liệu trên volume vẫn đủ, có thể đọc/ghi theo quyền dự kiến và sống qua recreate nếu cần.
- Kết nối mạng và TLS hoạt động từ **đúng client/service**, không chỉ từ laptop operator.
- Các giới hạn bảo mật, secret scope, user/capabilities không bị nới rộng ngoài ý định.

Thời lượng theo dõi, số request và ngưỡng pass phải dựa vào **SLO/workload thực**, không chọn tùy ý một lần curl thành công là đủ cho mọi tình huống.

## 3. Cố định baseline trước khi thay đổi để có điểm so sánh

Baseline là bằng chứng về trạng thái *trước fix*: triệu chứng, môi trường, cấu hình, timestamp và các giới hạn đã biết. Thiếu baseline, sau khi container bị recreate hoặc log bị rotate sẽ khó phân biệt “fix có hiệu lực” với “sự cố tự hết do ngẫu nhiên”.

### 3.1. Trước hết xác định đúng Engine và project

```bash
# Chỉ đọc; chạy cùng context và tham số -f/-p như deployment thật.
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker compose ps -a
docker compose config --services
```

Không suy luận rằng tên service `api` chỉ tương ứng một container trên toàn tổ chức. Các Compose projects có thể trùng service name; một Docker CLI có thể trỏ tới remote host. Với `-f` và `-p`, phải dùng **cùng tham số** trong tất cả thao tác baseline, fix và verify.

### 3.2. Ghi nhận dữ liệu thay đổi được sau recreate

```bash
# Dùng cho đúng project đang kiểm tra.
docker compose ps -a
docker compose logs --timestamps --tail=100 api
docker compose images
docker compose config
```

`docker compose config` là cấu hình cuối sau merge/nội suy, **có thể chứa secret/environment nhạy cảm**. Không đưa nguyên output lên ticket công khai. Chỉ giữ các trường có liên quan và đã che dữ liệu.

Thông tin hữu ích gồm: image reference/digest, container ID, thời điểm created/started, exit code, restart count, health status, mount paths/modes, port, effective user, network endpoints, resource limits và thay đổi Compose/Dockerfile có liên quan.

### 3.3. Vì sao phải ghi thời điểm và phạm vi?

Nếu log `connection refused` xảy ra lúc 10:15, nhưng người vận hành xem DNS/connection ở 10:25 sau khi service được deploy lại, kết quả lúc 10:25 không chứng minh trạng thái lúc 10:15. Cần phân biệt:

- **Thời điểm phát hiện** và thời điểm lỗi đầu tiên.
- **Thời điểm bắt đầu/hoàn tất fix**.
- **Khoảng thời gian verify** và độ dài theo dõi.
- **Host, container ID và image digest** trước/sau.
- **Múi giờ** của logs/metrics và hệ thống ghi incident.

Nên dùng timestamp ISO 8601 có timezone, ví dụ `2026-11-30T10:15:00+07:00`, thay vì chỉ ghi “sáng nay”. Đồng bộ đồng hồ là điều kiện để so sánh Docker events, reverse proxy logs, metrics và CI records.

## 4. Xác minh theo nhiều tầng, không dừng ở `docker ps`

| Tầng xác minh | Chỉ báo quan sát | Sai lầm cần tránh |
|---|---|---|
| **Engine/context** | Kết nối Docker Server đúng host và version | Verify nhầm laptop thay vì remote daemon |
| **Release identity** | Image reference, digest, platform, version config | Cùng tag nhưng image khác |
| **Container lifecycle** | `running`, exit code, restart count | Coi container running là app ready |
| **Process/application** | Readiness, request/response, worker job, transaction | Health probe chỉ kiểm tra process PID |
| **Network/TLS** | DNS, port, routing, TLS/auth từ client thật | Curl trong container khác với đường từ load balancer |
| **Storage/data** | Mount, owner/mode, dữ liệu, restore/cross-recreate | Tạo volume mới rồi mất dữ liệu cũ |
| **Performance/resources** | CPU, RSS, OOM, latency, error rate | Fix hết crash nhưng bắt đầu throttle |
| **Security/operability** | UID/GID, capabilities, secret handling, log pipeline | Mở toàn quyền root/host chỉ để “chạy được” |
| **Regression/observability** | Automated tests, alert, runbook, ổn định theo thời gian | Đóng incident không để lại khả năng phát hiện lặp |

### 4.1. Container đang chạy khác với ứng dụng sẵn sàng

`docker compose ps -a` cho biết trạng thái container. Với healthcheck, Docker có thể báo `starting`, `healthy` hoặc `unhealthy`. Nhưng:

- Không có healthcheck không có nghĩa ứng dụng healthy.
- Healthcheck quá nông có thể xanh dù database transaction đang fail.
- `unhealthy` không tự làm Docker Engine restart container chỉ nhờ service-level `restart: always`.
- `docker compose up --wait` (với Compose version hỗ trợ) chờ service đạt trạng thái running/healthy theo semantics của Compose, **không phải kiểm thử nghiệp vụ đầy đủ**.

Readiness/health phải gắn với mục tiêu: web server trả response, queue consumer xử lý được job, database đọc/ghi/commit khi được phép. Không dùng một test ghi vào production database mà không có thiết kế dữ liệu an toàn.

### 4.2. Quan sát image và config thực của container

```bash
# Lấy ID thật của service đã được tạo; ví dụ dùng POSIX shell.
docker compose ps -a -q api

# Thay TEN_CONTAINER bằng ID thực, không chạy với placeholder.
docker inspect TEN_CONTAINER \
  --format 'Id={{.Id}} Image={{.Image}} Started={{.State.StartedAt}}'

docker inspect TEN_CONTAINER \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'

docker inspect TEN_CONTAINER \
  --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'
```

`.Image` là image ID/config digest mà container tham chiếu trong local Engine; nó **không luôn tương đương registry manifest/index digest**. Khi cần kiểm tra artifact release, đối chiếu `docker image inspect`/`RepoDigests`, registry metadata và provenance theo policy.

### 4.3. Đọc health status và log đúng lúc

```bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api

# Chỉ nếu tên/ID container tồn tại và có healthcheck.
docker inspect TEN_CONTAINER \
  --format '{{json .State.Health}}'
```

`Health.Log` có thể chứa output probe và thông tin nhạy cảm; cần che khi lưu evidence. Container mới recreate sẽ có health history mới: baseline phải lưu trước hoặc trích xuất từ log collector.

### 4.4. Kiểm tra đường kết nối thật

Một API có thể trả `200` trên `127.0.0.1` **bên trong container** nhưng không truy cập được từ reverse proxy hoặc máy người dùng. Cần phân biệt:

```text
Inside container: 127.0.0.1:8080
Peer container:   http://api:8080  (cùng Docker network)
Host published:   http://127.0.0.1:18080 (nếu ports map ở loopback)
External client:  endpoint thực của ingress/proxy/load balancer
```

Chỉ kiểm tra những endpoint được phép, dùng TLS và authentication đúng chính sách; không mở `0.0.0.0:8080` trên production host chỉ để demo. Với Docker remote context, `127.0.0.1` trên laptop không tự là localhost của host Engine.

### 4.5. Xác minh dữ liệu và bảo mật không bị hồi quy

Sau sửa một lỗi permission/volume, cần kiểm tra **cả điều được phép và điều bị cấm**. Ví dụ process UID 10001 được quyền ghi `/data/uploads`, nhưng không nên ghi `/etc` hoặc đường dẫn secret. Tuy nhiên, chỉ thử thao tác ghi vào vùng cần thiết trên lab hoặc tập dữ liệu test; production phải dùng phép thử không phá hoại và theo runbook.

Sửa xong nhưng phải đổi `cap_drop: [ALL]` thành `privileged: true` có thể làm app chạy được với rủi ro mới. Một fix chất lượng phải ghi nhận các giới hạn an toàn được giữ nguyên hoặc lý do ngoại lệ được phê duyệt.

## 5. Ma trận bằng chứng: trước → sau → kết luận

Một mẫu ghi nhận có thể là:

| Tiêu chí | Trước fix | Sau fix | Điều kiện PASS |
|---|---|---|---|
| Compose config | `APP_MODE=broken` | `APP_MODE=ready` | Config cuối đúng trên đúng project |
| Container identity | Container A, cấu hình cũ | Container B, cấu hình mới | Có bằng chứng recreate khi env/image đổi |
| HTTP readiness | `GET /ready → 503` | `GET /ready → 200` | Response/status đúng và latency trong ngưỡng |
| Docker health | `unhealthy` | `healthy` | Probe có ý nghĩa và ổn định |
| Logs | Lỗi lặp | Startup đúng; không còn lỗi cùng nguyên nhân | Không chỉ lọc mất lỗi |
| Restart/OOM | Có restart hoặc OOM | Không tăng bất thường trong window | Theo dõi đủ thời gian đã định |
| Data persistence | Dữ liệu cũ còn tồn tại | Dữ liệu được giữ nguyên | Không mất dữ liệu do volume mới |
| Security | UID non-root; mount chỉ đọc | Không nới đặc quyền | Security invariants vẫn đúng |
| CI regression | Chưa có test bắt lỗi | Test fail khi config sai và pass khi đúng | Tái hiện fail-before/pass-after |

**PASS theo một cột không thay cho toàn bộ ma trận.** Một service chuyển `unhealthy → healthy` nhưng vẫn mất dữ liệu hoặc mở port ngoài dự kiến thì chưa đủ để đóng sự cố.

Khi dùng số liệu “không còn lỗi”, cần nêu mẫu thử và khoảng thời gian. “Không thấy lỗi ở 5 dòng log cuối” không mạnh bằng “đã chạy 500 request, không phát sinh 5xx trong 15 phút, không tăng restart count và data checksum không đổi” — với điều kiện những tiêu chí đó phù hợp workload và môi trường thực.

## 6. Tình huống tái hiện tối thiểu cần chứa những gì?

Một *reproducer* tốt không phải toàn bộ dữ liệu và cấu hình production. Đó là một **ví dụ nhỏ nhất còn giữ được cơ chế gây lỗi**, có thể chạy lại mà không phải đoán các tiền điều kiện.

### 6.1. Bộ sáu thành phần cơ bản

1. **Mục tiêu:** lỗi nào cần tái hiện và có dấu hiệu PASS/FAIL nào?
2. **Điều kiện chạy:** Docker Engine/Compose version, OS/architecture, image/digest, nguồn mạng/volume cần thiết.
3. **Tệp tối thiểu:** `compose.yaml`, Dockerfile/code tối giản, dữ liệu giả hoặc mẫu cấu hình phi nhạy cảm.
4. **Các bước chạy theo thứ tự:** lệnh tạo, kiểm tra, sửa, dọn; lưu lại giá trị flags `-f`, `-p`, Docker context.
5. **Kết quả thực tế và mong đợi:** exit code, HTTP status, log, health, image/container identity trước/sau.
6. **Phạm vi và giới hạn:** không được chạy production, những thao tác có thể tạo/xóa dữ liệu, sự phụ thuộc network/registry, cách dọn riêng tài nguyên lab.

Nếu người khác chỉ cần “chạy vài bước rồi đọc được lỗi tương tự” nhưng không phân biệt lỗi DNS từ CI với lỗi DNS bên trong container, reproducer chưa đủ chính xác.

### 6.2. Thu nhỏ theo từng bước, không đổi nhiều biến cùng lúc

Ví dụ production có 8 services, 4 volumes và một reverse proxy. Nếu nghi endpoint readiness sai vì biến môi trường, trước hết tách còn **một service HTTP tối giản** và một biến `APP_MODE`.

```text
Production stack (nhiều service)
       ↓ giữ đúng triệu chứng
Một service + healthcheck + env
       ↓ bỏ các dependency không cần
Hai file Compose + một app đơn giản
       ↓ test: fail trước, pass sau
Reproducer ổn định và an toàn
```

Việc tối giản phải **giữ điều kiện tạo lỗi**. Nếu vấn đề chỉ xảy ra khi dùng bind mount trên SELinux enforcing host, bỏ mount hoặc đổi sang Docker Desktop có thể làm mất yếu tố gây lỗi; reproducer sẽ không còn đại diện cho incident.

### 6.3. Reproducer không được chứa bí mật sản xuất

Trước khi đưa reproducer vào repository/ticket:

- Thay mật khẩu, token, private key, TLS key, cloud credentials bằng giá trị giả.
- Thay dữ liệu khách hàng bằng dữ liệu tổng hợp; không dùng database dump production nguyên bản.
- Ẩn hostnames/IP nội bộ khi chính sách không cho công bố; giữ thông tin topology cần thiết dưới dạng nhãn chung.
- Không sao chép toàn bộ `docker inspect`/`docker compose config` nếu có `Env`, mount paths hoặc labels nhạy cảm.
- Không gắn Docker socket hoặc mount thư mục host quan trọng chỉ để “làm giống production”.
- Nếu có dữ liệu nhạy cảm đã bị đưa vào log/artifact, xử lý theo chính sách báo cáo sự cố và thu hồi credential.

**Mức tối giản là tối giản nguyên nhân, không phải tối giản kiểm soát bảo mật.**

## 7. Lab A — Tái hiện ứng dụng chạy nhưng chưa sẵn sàng

Bài lab sử dụng một HTTP service Python nhỏ, image công khai và Docker Compose. Lỗi được tạo có chủ đích: biến `APP_MODE` có giá trị `broken`, khiến `/ready` trả HTTP 503 dù tiến trình Python vẫn chạy và `/live` trả 200.

Sau đó dùng file override sửa `APP_MODE=ready`, **recreate container** và chứng minh endpoint chuyển sang 200 cùng health status `healthy`. Bài thực hành không dùng production database, không mount Docker socket và không cần đặc quyền host.

### 7.1. Chuẩn bị môi trường và giới hạn an toàn

Điều kiện: Docker Engine chạy Linux containers và có Docker Compose plugin; có quyền pull `python:3.13-alpine` khi image chưa có trong local store. Dùng thư mục mới và project name `verify-fix-lab` **chỉ khi chưa thuộc người khác**. Port host `18080` phải còn trống; nếu trùng, chọn port khác và cập nhật lệnh curl tương ứng.

```text
verify-fix-lab/
├── app.py
├── compose.yaml
└── compose.fixed.yaml
```

Không cần build image riêng vì ví dụ dùng Python standard library được mount dạng read-only. Các lệnh bên dưới minh họa POSIX shell; trên Windows PowerShell, dùng `curl.exe` thay alias `curl` khi muốn hành vi tương tự.

### 7.2. Tạo file `app.py`

```python
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODE = os.environ.get("APP_MODE", "broken")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            code, message = 200, "live\n"
        elif self.path == "/ready":
            if MODE == "ready":
                code, message = 200, "ready\n"
            else:
                code, message = 503, "not ready\n"
        else:
            code, message = 404, "not found\n"

        payload = message.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
print("boot: APP_MODE=" + MODE, flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Ứng dụng có hai endpoint với mục tiêu khác nhau:

- `/live`: luôn trả `200` khi server xử lý request, minh họa *liveness* đơn giản.
- `/ready`: chỉ trả `200` khi `APP_MODE=ready`, ngược lại `503` để minh họa điều kiện *readiness*.

Trong ứng dụng thật, readiness có thể phụ thuộc database/cache/queue và trạng thái drain, nhưng **không nên thực hiện thao tác có tác dụng phụ nguy hiểm trong healthcheck**. Lab chỉ dùng một cờ environment để tái hiện dễ kiểm soát.

### 7.3. Tạo file `compose.yaml` — cấu hình lỗi có chủ đích

```yaml
name: verify-fix-lab

services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - type: bind
        source: ./app.py
        target: /app/app.py
        read_only: true
    environment:
      APP_MODE: "broken"
    ports:
      - "127.0.0.1:18080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).close()"
      interval: 4s
      timeout: 2s
      start_period: 3s
      retries: 2
    restart: "no"
```

`read_only: true` ở bind mount chỉ áp dụng **file nguồn code**, không đặt root filesystem toàn container thành read-only. `ports` bind lên loopback host để hạn chế phơi bày endpoint demo. Healthcheck dùng Python urllib: HTTP 503 tạo exception, nên probe exit khác 0 và Docker đánh dấu không healthy sau các lần kiểm tra thất bại.

### 7.4. Tạo file `compose.fixed.yaml` — chỉ ghi thay đổi

```yaml
services:
  api:
    environment:
      APP_MODE: "ready"
```

Đây là file override, không phải file Compose hoàn chỉnh chạy riêng. Khi truyền `-f compose.yaml -f compose.fixed.yaml` theo thứ tự, Compose hợp nhất cấu hình và `APP_MODE` của file sau ghi đè giá trị ở file đầu.

**Dùng cùng project name** cho cả hai phiên bản để so sánh đúng service. Phần lab luôn chỉ rõ `-p verify-fix-lab` nhằm tránh vô tình tác động một Compose project khác khi thư mục thay đổi.

### 7.5. Preflight trước khi tạo container

```bash
docker context show
docker compose version
docker compose -p verify-fix-lab -f compose.yaml config
docker compose -p verify-fix-lab -f compose.yaml ps -a
```

Đọc config sau nội suy, xác nhận `APP_MODE: broken`, mount path `app.py` và host port. Kiểm tra project/port không trùng workload của người khác; nếu trùng, chọn tên/port riêng trước khi tiếp tục. `docker compose config` chỉ đọc/normalize cấu hình, **không chứng minh container đã chạy với cấu hình đó**.

### 7.6. Chạy bản lỗi và ghi baseline

```bash
docker compose -p verify-fix-lab -f compose.yaml up -d
docker compose -p verify-fix-lab -f compose.yaml ps -a
docker compose -p verify-fix-lab -f compose.yaml logs --tail=40 api

# Trên máy có Engine local / Docker Desktop với port mapping tương ứng:
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
```

Kỳ vọng:

```text
GET /live  -> HTTP 200, body "live"
GET /ready -> HTTP 503, body "not ready"
```

`curl -i` hiển thị HTTP status nhưng **không tự trả shell exit code khác 0 khi server trả 503**. Nếu cần assert thất bại theo mã HTTP, dùng `curl -f`/`--fail` hoặc kiểm tra status trong test. Nhận định “lệnh curl không báo lỗi” không đồng nghĩa API đã sẵn sàng.

Healthcheck được thực hiện theo chu kỳ; ngay sau `up` có thể thấy `health: starting`. Sau đủ lần kiểm tra thất bại, Docker thường đánh dấu `unhealthy`:

```bash
docker compose -p verify-fix-lab -f compose.yaml ps -a
docker compose -p verify-fix-lab -f compose.yaml logs --timestamps --tail=50 api
```

Nếu vẫn ở `starting`, kiểm tra lại sau khi thời gian healthcheck trôi qua, **không giả định chỉ cần một vài mili-giây**. Trong lab, container có thể vẫn `Up` khi health là `unhealthy` — đó chính là triệu chứng cần chứng minh.

### 7.7. Lưu bằng chứng trước fix

```bash
# Các lệnh đọc được áp dụng lên đúng project lab.
docker compose -p verify-fix-lab -f compose.yaml ps -a -q api

# POSIX shell. Kiểm tra lệnh trên có trả container ID trước.
docker inspect "$(docker compose -p verify-fix-lab -f compose.yaml ps -a -q api)" \
  --format 'ID={{.Id}} Status={{.State.Status}} Image={{.Image}}'

docker inspect "$(docker compose -p verify-fix-lab -f compose.yaml ps -a -q api)" \
  --format 'Health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}'
```

Ghi nhận container ID, `APP_MODE=broken` trong config **lab**, HTTP `200/503` và trạng thái health sau thời gian đủ. Khi làm production, không đăng toàn bộ `docker inspect` lên ticket vì field `Env` có thể chứa secret.

## 8. Lab B — Áp dụng một fix và chứng minh đủ ba điều kiện

Lỗi lab có nguyên nhân rõ: `APP_MODE` không phải `ready`. Fix là **thay cấu hình environment của service và recreate container**, không phải “chạy lại curl đến khi may mắn 200”.

### 8.1. Kiểm tra diff logic của Compose

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml \
  -f compose.fixed.yaml \
  config
```

Trước khi áp dụng, xác nhận output cuối có `APP_MODE: ready`, còn image, mount, healthcheck và host port không thay đổi ngoài dự kiến. Nếu YAML chứa secret thực, phải che trước khi lưu output.

### 8.2. Áp dụng bằng `up -d`, không chỉ `restart`

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml \
  -f compose.fixed.yaml \
  up -d
```

Khi Compose nhận ra cấu hình service đã thay đổi, nó thường **recreate container** để sử dụng environment mới. Chỉ chạy `docker compose restart api` trên container cũ **không bảo đảm áp dụng thay đổi `environment` từ YAML**; restart là stop/start container hiện có.

Kiểm tra thực:

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml ps -a

docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml exec -T api \
  python -c 'import os; print(os.environ.get("APP_MODE"))'
```

Kết quả phải là `ready`. Đừng chỉ đọc lại file YAML: cần chứng minh **process trong container mới** đang dùng cấu hình đúng.

### 8.3. Kiểm thử hành vi đã sửa

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready

# Trả exit khác 0 nếu HTTP >= 400; dùng làm smoke test.
curl -fsS http://127.0.0.1:18080/ready
```

Kỳ vọng:

```text
GET /live  -> HTTP 200, body "live"
GET /ready -> HTTP 200, body "ready"
curl -fsS  -> exit code 0
```

Kế tiếp quan sát healthcheck:

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml ps -a

docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml logs --timestamps --tail=60 api
```

Health thường chuyển sang `healthy` sau khi probe chạy. Nếu HTTP 200 nhưng health vẫn `unhealthy`, kiểm tra **healthcheck thực sự kiểm tra endpoint nào**, image có đủ công cụ probe không, và cấu hình mới đã được recreate chưa. Không xóa healthcheck để che dấu sự không nhất quán.

### 8.4. Đối chiếu container identity trước/sau

ID trong mục 7.7 là ID trước fix. Đọc ID hiện tại:

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml ps -a -q api
```

ID thường thay đổi nếu container được recreate. **Không lấy việc ID khác làm tiêu chí thành công duy nhất**: API vẫn phải trả đúng 200, logs và health phải phù hợp. Ngược lại, trong các sửa chữa không cần recreate (ví dụ sửa external network ACL), ID giữ nguyên cũng không đồng nghĩa fix chưa áp dụng.

### 8.5. Chứng minh không làm hỏng yêu cầu khác

Trong lab, một vài invariant cần được giữ:

- `/live` vẫn trả HTTP 200.
- `/ready` trả HTTP 200 thay vì 503.
- Port host vẫn chỉ bind loopback `127.0.0.1:18080`.
- Source code vẫn được mount read-only.
- Không có secret, volume dữ liệu hoặc đặc quyền Docker socket được thêm vào.
- Healthcheck thực phản ánh readiness và không báo `unhealthy` sau thời gian quan sát phù hợp.

Đây là ví dụ về **kiểm tra điều đã sửa và điều không được phép thay đổi**. Với production, invariants cần lấy từ yêu cầu của từng service, security controls và data integrity.

## 9. Lab C — Thử hồi quy trong môi trường cách ly

Một reproducer có giá trị nếu nó có thể **fail khi lỗi được đưa trở lại và pass khi fix được áp dụng lại**. Chỉ thử thao tác tái tạo lỗi trên project lab riêng; **không bao giờ cố ý phá cấu hình production** để “chứng minh regression test”.

### 9.1. Đưa lab về trạng thái sai ban đầu

```bash
# Không truyền file override: APP_MODE trở về "broken".
docker compose -p verify-fix-lab -f compose.yaml up -d

curl -i http://127.0.0.1:18080/ready
```

Compose thường recreate khi nhận thấy môi trường đã đổi từ `ready` trở lại `broken`. Dòng `curl -i` nên hiển thị 503; đây là **negative test dự kiến**, không phải incident thật.

### 9.2. Áp dụng lại fix

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml up -d

curl -fsS http://127.0.0.1:18080/ready
```

Nếu fix đúng, test pass lại. Ta có mô hình:

```text
Trước fix:  /ready = 503   → FAIL (đúng kỳ vọng tái hiện)
Sau fix:    /ready = 200   → PASS (đúng kỳ vọng sửa)
Revert lab: /ready = 503   → FAIL (phát hiện hồi quy)
Fix lại:    /ready = 200   → PASS (phục hồi)
```

Trong hệ thống thực, **không phải mọi root cause đều có thể tái hiện bằng một biến đơn giản**. Với data races, OOM, network partition hoặc expired certificates, test cần mô phỏng điều kiện môi trường có kiểm soát và thu evidence khi thất bại không ổn định.

### 9.3. Dọn đúng phạm vi

```bash
docker compose -p verify-fix-lab \
  -f compose.yaml -f compose.fixed.yaml down
```

Lab không dùng named volume chứa dữ liệu, vì vậy không cần `down -v`. Lệnh `down` dừng/xóa container và network thuộc project theo semantics Compose; không tự xóa file `app.py`, `compose.yaml` hay `compose.fixed.yaml` trên host.

Không chạy `docker system prune` hoặc xóa image/container của dự án khác để “dọn sạch” bài tập.

## 10. Phân tích lab thành một hồ sơ incident nhỏ

| Trường | Giá trị trong lab |
|---|---|
| Phạm vi | Project `verify-fix-lab`, service `api`, Linux container |
| Triệu chứng | Process running; `/live` 200; `/ready` 503; health `unhealthy` sau các probe |
| Cơ chế tạo lỗi | `APP_MODE=broken` khi khởi động process |
| Giả thuyết | Readiness phụ thuộc giá trị env, không phụ thuộc liveness |
| Fix | Compose override `APP_MODE=ready` và `up -d` để recreate |
| Bằng chứng fix áp dụng | `exec` đọc `APP_MODE=ready`, container ID/config mới |
| Bằng chứng hành vi | `/ready` 200, `curl -fsS` exit 0, health `healthy` |
| Negative regression | Không dùng override → `/ready` trở lại 503 trong lab |
| Biện pháp phòng ngừa | Config validation, readiness smoke test, CI fail khi HTTP 503 |
| Cleanup | `docker compose down` trên đúng project lab |

**Không đánh đồng mô hình này với cách phục hồi ứng dụng production:** một biến không hợp lệ là ví dụ lý tưởng để học xác minh. Trong hệ thống thật, cần điều tra vì sao biến sai được phát hành (drift, template, secret manager, pipeline override), không chỉ sửa giá trị trên một host.

## 11. Lưu tình huống tái hiện thành tài liệu có thể sử dụng lâu dài

Đừng chỉ gửi một đoạn chat “đã sửa được rồi”. Một hồ sơ tốt cần người khác **làm lại phép thử**, **hiểu vì sao lỗi xảy ra** và **biết điều kiện nào chứng minh fix không bị hồi quy**.

### 11.1. Mẫu hồ sơ tình huống

```markdown
# INC-EXAMPLE: API running nhưng readiness HTTP 503

## Phạm vi
- Service: api; Compose project: verify-fix-lab
- Môi trường: Linux container, Docker Engine + Compose plugin
- Tác động: readiness fail; service chưa được tiếp nhận traffic
- Thời điểm: ghi timestamp có timezone khi chạy thực tế

## Hành vi sai
- GET /live: HTTP 200
- GET /ready: HTTP 503
- Docker health: unhealthy sau các lần probe

## Các bước tái hiện
1. Mở thư mục chứa app.py, compose.yaml, compose.fixed.yaml.
2. Kiểm tra Docker context, port 18080 và tên project.
3. Chạy Compose chỉ với compose.yaml.
4. Gọi /live, /ready; kiểm tra logs và health.

## Nguyên nhân được xác nhận
- APP_MODE=broken được đưa vào process lúc tạo container.
- Readiness yêu cầu APP_MODE=ready.

## Sửa chữa
- Áp dụng compose.fixed.yaml để đổi APP_MODE.
- Chạy docker compose up -d với đủ hai file để recreate.

## Tiêu chí xác minh
- APP_MODE=ready trong process mới.
- /live vẫn trả 200; /ready chuyển sang 200.
- Health healthy; không phát sinh regression đã biết.

## Phòng ngừa
- Kiểm tra config trong CI.
- Kiểm thử /ready sau rollout.
- Lưu negative test và runbook.

## Giới hạn
- Chỉ áp dụng trong project lab riêng.
- Không có database, dữ liệu production hay token thật.
```

Đây là **mẫu nội dung**, không phải file incident được tạo tự động. Khi đưa vào dự án thật, thay ví dụ bằng bằng chứng thực đã rà soát dữ liệu nhạy cảm và gắn ticket/PR/commit cụ thể.

### 11.2. Tối thiểu phải giữ được input, action, output

Một reproducer hữu ích có cấu trúc:

```text
Inputs:
  compose.yaml, override, app.py, image reference,
  Engine/Compose version, platform, biến phi nhạy cảm.

Action:
  Preflight → start broken → test fail → apply fix → test pass.

Outputs:
  HTTP code, health, container/config identity, time and logs.

Cleanup:
  Chỉ dọn project lab, không xóa resources của người khác.
```

Nếu test cần host port, DNS hay volume bên ngoài, phải ghi rõ các tiền điều kiện và cách kiểm tra chúng. Nếu test phụ thuộc “máy A có sẵn file từ tháng trước” mà không có cách tạo dữ liệu test, nó chưa tự chứa.

### 11.3. Phân biệt artifact hiện trường với reproducer

| Loại hồ sơ | Dùng để làm gì? | Nội dung phù hợp |
|---|---|---|
| **Evidence snapshot** | Chứng minh lỗi tại thời điểm incident | Timestamp, log đã che secret, inspect chọn lọc, metrics |
| **Minimal reproducer** | Tạo lại cơ chế lỗi ở môi trường cô lập | Dockerfile/Compose/code/dữ liệu giả và steps |
| **Regression test** | Phát hiện lỗi được đưa trở lại | Assertion có exit code rõ, lệnh CI chạy lặp lại |
| **Runbook** | Hướng dẫn ứng cứu và phục hồi | Trigger, owner, kiểm tra, fix được phép, rollback |
| **Post-incident review** | Học từ sự cố và giảm khả năng lặp | Timeline, cause, contributing factors, action items |

Một sự cố production có thể không tái hiện hoàn toàn do traffic ngẫu nhiên hoặc race condition. Khi ấy nên **lưu cả bằng chứng hiện trường và test tái hiện được phần cơ chế quan trọng**, không bịa rằng test đã mô phỏng đầy đủ mọi điều kiện.

## 12. Gói bằng chứng cần an toàn, nhất quán và dễ truy vết

### 12.1. Những thông tin nên ghi nhận

Một evidence packet thường có:

- Incident ID, môi trường, owner và thời điểm có timezone.
- Reference release: image repository, digest, source commit, Compose/Git revision.
- Docker Engine/client version, OS/architecture, Compose version.
- Container/service trước và sau fix: ID, start time, exit/restart/health.
- Cấu hình đã **rút gọn và redacted**, chẳng hạn các trường logging, mounts, networks, resource limits hoặc image.
- Lệnh kiểm thử, exit code, HTTP status và kết quả mong đợi.
- Metric trong khoảng lỗi và khoảng đã ổn định.
- Thay đổi áp dụng: commit, PR, IaC change, ticket approval, người thực hiện.
- Kết quả rollback test hoặc tiêu chí rollback, nếu relevant.

Nên giữ mối liên hệ giữa các record qua **incident ID, release digest, timestamp và test run ID**; không chỉ lưu screenshot vô danh.

### 12.2. Một số lệnh đọc giúp tạo evidence chọn lọc

```bash
# Chỉ chạy trên đúng project/context, không tự động upload output.
docker context show
docker version
docker compose version
docker compose ps -a
docker compose images
docker compose logs --timestamps --tail=80 api
```

Với container thực:

```bash
docker inspect TEN_CONTAINER \
  --format 'ID={{.Id}} Image={{.Image}} Started={{.State.StartedAt}}'

docker inspect TEN_CONTAINER \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'

docker inspect TEN_CONTAINER \
  --format 'OOMKilled={{.State.OOMKilled}}'
```

Các placeholder phải thay bằng resource đã được xác minh; không chạy `inspect` lên container ID rỗng sau `down`. Nếu image được retag hoặc store chỉ giữ config digest, cần đối chiếu thêm registry digest thay vì coi `.Image` là tất cả thông tin release.

### 12.3. Che thông tin nhạy cảm theo nguồn, không chỉ tìm chữ “password”

| Nguồn | Dữ liệu có thể lộ | Cách xử lý |
|---|---|---|
| `docker inspect` | `Env`, mounts, labels, image registry path | Chọn field cần thiết thay vì chia sẻ toàn JSON |
| `docker compose config` | Biến môi trường, credential có thể được nội suy | Sanitize hoặc chỉ trích config diff phi nhạy cảm |
| `docker logs` | Header Authorization, token, dữ liệu khách hàng | Redact trước khi upload/ticket |
| HTTP traces | Cookie, access token, query string | Xóa hoặc thay bằng dữ liệu tổng hợp |
| Network/TLS dump | Hostnames, cert chain, định danh tổ chức | Phân loại và giới hạn quyền xem |
| Volume snapshot | Dữ liệu ứng dụng, PII, DB credentials | Dùng dữ liệu giả cho reproducer; snapshot production quản lý riêng |
| Build provenance/SBOM | Đường dẫn CI, repository nội bộ, build params | Xem sensitivity và quyền chia sẻ |

Không dùng **private key, token thực hoặc database dump chưa ẩn danh** trong ticket hoặc repository dành cho thực hành. Nếu incident liên quan credential bị lộ, cần thực hiện rotation/revocation theo chính sách chứ không chỉ xóa file lưu bằng chứng.

### 12.4. Metadata về độ tin cậy của bằng chứng

Một log đã qua chỉnh sửa để che secret không còn là bản bytes nguyên thủy. Có thể lưu **bản gốc trong kho truy cập hạn chế** và bản redacted dùng để chia sẻ, cùng mô tả thao tác redaction, thời gian tạo và checksum/ký bằng chứng nếu quy trình audit yêu cầu.

Checksum giúp phát hiện file bằng chứng bị thay đổi sau lưu, **không tự chứng minh log ban đầu do nguồn đáng tin tạo ra**. Cần có access control, provenance nguồn thu thập và chain-of-custody thích hợp cho các incident nghiêm trọng.

### 12.5. Quy tắc retention và quyền truy cập

Không lưu mọi log vô hạn. Retention nên theo mức độ sự cố, yêu cầu pháp lý/nội bộ và chính sách bảo vệ dữ liệu. Hồ sơ cần đủ cho điều tra hồi quy nhưng không mở rộng quyền truy cập những dữ liệu nhạy cảm từ production sang repository công khai.

## 13. Biến một bước xác minh thành regression test trong CI

Một bài học chỉ nằm trong wiki vẫn có thể bị bỏ qua. Đối với lỗi có thể kiểm thử bằng máy, hãy chuyển điều kiện PASS thành **assertion có exit code**, và chạy lại khi thay image/Compose/config liên quan.

### 13.1. Test phải fail khi lỗi tồn tại

Ở lab, lệnh sau trả mã lỗi khi endpoint trả 503:

```bash
curl -fsS http://127.0.0.1:18080/ready
```

Ngược lại, `curl -i` chỉ hiển thị HTTP response và thường trả 0 dù status là 503. Với CI, một script coi `curl -i` không lỗi là PASS có thể tạo **false positive**.

Các kiểu assertion thường cần:

- HTTP status/response schema/latency trong phạm vi cho phép.
- Process exit 0 cho job thành công hoặc mã lỗi dự kiến cho negative test.
- Không có restart loop, health đạt trạng thái mong muốn.
- Dữ liệu/checksum/transaction invariants không thay đổi sai.
- Những quyền bị cấm tiếp tục bị cấm.

### 13.2. Mẫu script kiểm thử *bản đã sửa* trong môi trường CI cô lập

Sau khi tạo đúng ba file lab ở phần 7:

```sh
#!/bin/sh
set -eu

# Chỉ chạy trên runner/Engine test được cấp phép.
# Đảm bảo host port 18080 chưa được job khác sử dụng.
PROJECT=verify-fix-ci

cleanup() {
  docker compose -p "$PROJECT" \
    -f compose.yaml -f compose.fixed.yaml down
}
trap cleanup EXIT

docker compose -p "$PROJECT" \
  -f compose.yaml -f compose.fixed.yaml \
  config --quiet

# Yêu cầu Compose phiên bản hỗ trợ --wait/--wait-timeout.
docker compose -p "$PROJECT" \
  -f compose.yaml -f compose.fixed.yaml \
  up -d --wait --wait-timeout 60

# Kiểm thử từ trong container để không phụ thuộc localhost của remote daemon.
docker compose -p "$PROJECT" \
  -f compose.yaml -f compose.fixed.yaml \
  exec -T api python -c \
  'import urllib.request; r=urllib.request.urlopen("http://127.0.0.1:8080/ready", timeout=3); assert r.status == 200; r.close()'
```

Script minh họa logic kiểm thử; cần runner, Docker/Compose version phù hợp và quyền pull image. Nó **không tự test từ góc nhìn reverse proxy/người dùng bên ngoài**; phải bổ sung end-to-end test ở đường ingress nếu đó là rủi ro sự cố.

Trong CI có nhiều job đồng thời, **không dùng chung host port 18080** trên một daemon; cần tách runner/Engine hoặc cấu hình port cấp phát động và lấy port thật để test. Project name duy nhất chỉ cô lập tên containers/networks, **không loại bỏ xung đột host port**.

### 13.3. Có nên chạy “negative test” trực tiếp trong pipeline deploy?

Không nên cố tình đưa cấu hình hỏng lên production chỉ để kiểm tra test sẽ fail. Có thể:

1. Chạy một test suite riêng trên Engine/lab cô lập, dùng fixture `APP_MODE=broken` để assert lỗi 503.
2. Chạy suite khác với override `APP_MODE=ready` để assert 200.
3. Chỉ cho triển khai production sau khi kết quả được kiểm duyệt.

Ví dụ negative test được viết theo logic:

```text
Given: APP_MODE=broken
When:  GET /ready
Then:  HTTP status phải là 503

Given: APP_MODE=ready
When:  GET /ready
Then:  HTTP status phải là 200
```

Các test trên chứng minh **oracle kiểm thử phân biệt đúng hai trạng thái**. Không thay cho kiểm thử hợp đồng nghiệp vụ, load test, data integrity hoặc failover nếu incident thuộc các lớp đó.

### 13.4. Tránh flaky tests và các giả định thời gian

Nguyên nhân CI test không ổn định thường gồm:

- Dựa vào `sleep 2` rồi giả định ứng dụng đã ready.
- Dùng `curl -i` nhưng không assert HTTP status.
- Dùng tag mutable khiến image bytes khác giữa các lần chạy.
- Bị trùng host port/project name với job song song.
- Dùng Docker context/builder không cố định.
- Dùng network, DNS, registry hoặc external service không kiểm soát được.
- Không dọn tài nguyên khi script thất bại.

Ưu tiên wait theo **trạng thái health/readiness** với timeout hữu hạn, log diagnostics khi timeout, và cleanup đáng tin cậy. Với image quan trọng, pin digest đã được review; với test networking, dùng service names trên network Compose thay vì IP container có thể đổi.

### 13.5. Đo hiệu quả của test

Một regression test có giá trị khi:

1. **Đã fail** trên bản lỗi được tái hiện hoặc một fixture tương đương.
2. **Pass** trên bản fix.
3. Không phụ thuộc vào thao tác sửa tay bí mật.
4. Chạy được trên CI và người khác có thể hiểu lý do fail.
5. Bảo vệ một hợp đồng hành vi lâu dài, không chỉ khớp ngẫu nhiên một dòng log cụ thể.

Test pass liên tục không đủ nếu chưa từng chứng minh nó **phát hiện được lỗi mục tiêu**.

## 14. Mẫu xác minh sau sửa cho các nhóm sự cố Docker phổ biến

Với mỗi nhóm lỗi, cần chọn **observable** phản ánh đúng nguyên nhân. “Container chạy” là một dấu hiệu quá yếu cho đa số vấn đề phức tạp.

### 14.1. Container crash loop hoặc bị OOM

**Triệu chứng:** container nhiều lần chuyển `exited → restarting`, exit code 137 hoặc ứng dụng dừng bất ngờ.

Các bước:

```bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api

# Với ID container cụ thể:
docker inspect TEN_CONTAINER \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}'
```

**Sau fix phải kiểm tra**:

- Nguyên nhân crash/OOM đã thay đổi phù hợp với giả thuyết: memory leak, giới hạn tài nguyên, signal hoặc lỗi config?
- Container thực sự sử dụng image/resource limits mới?
- Restart count không tiếp tục tăng trong khoảng quan sát đủ dài?
- Workload phục hồi mà không gây error rate/latency/CPU throttling vượt ngưỡng?
- Có mất job, request hoặc dữ liệu không?

Một container không còn crash vì người vận hành đặt `restart: "no"` **không có nghĩa lỗi đã hết**; nó có thể chỉ dừng hẳn sau crash đầu tiên. Tăng memory limit mà không điều tra memory leak cũng có thể chỉ hoãn lỗi.

Exit 137 thường liên quan `SIGKILL`, nhưng **không đủ để kết luận OOM**. Có thể do hết `stop_grace_period` hoặc lệnh kill. Kết hợp `OOMKilled`, memory metrics, Docker events và log host khi cần.

### 14.2. Lỗi DNS, networking và port publishing

**Triệu chứng:** service A không gọi được B, hoặc API hoạt động trong container nhưng host/proxy không kết nối được.

Đối chiếu từng đoạn đường:

```text
A process → DNS / service name → Docker network → B:port
Host client → published host port → container:port
External client → ingress/TLS → host/service route → container:port
```

**Sau fix phải kiểm tra**:

1. Docker network thực của cả hai service đúng, không chỉ cùng viết tên trong YAML.
2. Process B lắng nghe đúng interface/port; `127.0.0.1` trong B không tự nhận kết nối từ A.
3. DNS/service discovery phân giải đúng **từ container A**, không phải chỉ từ Docker host.
4. TCP/TLS/auth trên đường ứng dụng thật thành công.
5. Không vô ý publish database port ra `0.0.0.0` hoặc mở rộng network access để “thử sửa”.
6. Có kiểm tra sau recreate/restart vì container IP có thể đổi.

Trong Compose, ưu tiên service names trên shared network, không hardcode IP container. Một lần ping thành công chưa chứng minh HTTP path, TLS, certificate hoặc auth đã đúng.

### 14.3. Lỗi bind mount, named volume và quyền file

**Triệu chứng:** `Permission denied`, file dữ liệu mất sau recreate hoặc process không tìm thấy dữ liệu mong muốn.

Quan sát:

```bash
docker volume ls
docker volume inspect TEN_VOLUME
docker inspect TEN_CONTAINER --format '{{json .Mounts}}'

# Nếu container đang chạy và đường dẫn đúng:
docker exec TEN_CONTAINER id
docker exec TEN_CONTAINER ls -ldn /data
```

**Sau fix phải kiểm tra**:

- Source/target mount là đường dẫn đúng, cùng Docker Engine/context?
- Volume đó là tài nguyên cũ chứa dữ liệu cần giữ hay một volume mới rỗng?
- UID/GID, ACL, read-only flag, mount driver và filesystem policy cho phép **đúng** thao tác?
- Dữ liệu test hoặc bản backup có thể khôi phục, checksum/count/file owner còn phù hợp?
- Dữ liệu phải bền vững có tồn tại sau container recreate theo runbook?
- Những đường dẫn không cần ghi vẫn bị hạn chế?

Không tự `docker compose down -v` để “khởi tạo lại volume” trước khi xác minh dữ liệu có thể xóa. Trong nhiều tình huống, container lên được sau khi tạo volume mới chính là một **hồi quy mất dữ liệu**.

### 14.4. Lỗi pull image, mismatch kiến trúc hoặc tag trôi

**Triệu chứng:** `manifest unknown`, `unauthorized`, `x509`, `exec format error` hoặc hai node chạy cùng tag nhưng khác hành vi.

**Sau fix phải kiểm tra**:

- Registry/repository/tag/digest có đúng release record?
- Auth scope chỉ cấp `pull` cho identity cần thiết, không nâng thành admin?
- Docker daemon/BuildKit builder có trust đúng CA và còn xác minh TLS?
- Platform manifest phù hợp kiến trúc node?
- Digest của image đã deploy là digest đã test/được phê duyệt?
- Build provenance/chữ ký/SBOM được verify theo policy nếu quy trình yêu cầu?

Không thay bằng `latest` hoặc thêm `insecure-registries` chỉ để lệnh pull qua. Một image mới được tải thành công nhưng khác artifact đã kiểm thử là kết quả **không đạt acceptance**.

### 14.5. Lỗi healthcheck hoặc service readiness

**Triệu chứng:** container `Up` nhưng Docker báo `unhealthy`, hoặc health màu xanh dù người dùng vẫn nhận lỗi.

**Sau fix phải kiểm tra**:

- Probe thực sự chạy trong container được tạo và dùng command/path/port đúng?
- Thời gian `start_period`, `interval`, `timeout`, `retries` phù hợp startup/cấp tài nguyên?
- Readiness/liveness không bị trộn: một service sống không nhất thiết sẵn sàng.
- API/worker/database đạt tiêu chí nghiệp vụ ngoài probe?
- Probe không tạo dữ liệu hoặc side effects nguy hiểm?
- Restart policy có đang che restart loop hay không?

Chỉ sửa healthcheck từ `/ready` sang `/live` để “xanh” có thể làm mất khả năng phát hiện thiếu dependency. Mọi thay đổi probe phải được đánh giá theo hợp đồng sẵn sàng của service.

### 14.6. Lỗi BuildKit cache hoặc Dockerfile không cập nhật

**Triệu chứng:** đổi source nhưng image cuối vẫn chạy mã cũ; build cache hoặc context làm mất file.

**Sau fix phải kiểm tra**:

- Build context/`.dockerignore` có chứa file dự kiến?
- Dockerfile `COPY`/multi-stage lấy đúng file/stage?
- Image digest/tag sau build đã được phát hành và container thực sự recreate với image đó?
- Rebuild có tái hiện được từ source/lockfiles/base image đã pin?
- Không phải chỉ “bỏ cache” mà bỏ qua nguyên nhân build context hoặc dependency chưa cố định?

Nếu dùng `--no-cache` để debug, ghi rõ đây là **thao tác điều tra**; không kết luận mọi pipeline production nên build không cache vĩnh viễn. Tìm nguyên nhân cache key hoặc missing inputs và bổ sung regression test artifact/behavior.

### 14.7. Lỗi Docker daemon settings

**Triệu chứng:** đổi `daemon.json` rồi Engine không start hoặc logging/network default chưa đổi.

**Sau fix phải kiểm tra**:

- Cấu hình file hiện hành có đúng host, Engine mode và `--config-file`?
- JSON parse/`dockerd --validate` đã qua trên binary được hỗ trợ?
- Có conflict giữa daemon flags và file không?
- `docker info` và service manager phản ánh cấu hình mới?
- Container **mới tạo** có thực nhận defaults mới không (nếu thuộc tính chỉ áp dụng khi tạo)?
- Workloads cũ có gián đoạn, thay đổi networking/volume hoặc mất log không?

Đừng khởi động lại Docker daemon trên production chỉ để xem một giá trị `docker info` đổi. Phải có change window, baseline và rollback; một số tùy chọn không hỗ trợ hot reload.

## 15. Xử lý các lỗi khó tái hiện: race, intermittent và phụ thuộc môi trường

Không phải mọi sự cố đều giống `APP_MODE=broken`. Có những lỗi chỉ xảy ra khi tải cao, một node nhất định, một phiên bản kernel hoặc khoảng trễ mạng ngắn.

### 15.1. Tái hiện *đúng cơ chế*, không chỉ tạo cùng câu lỗi

Ví dụ incident có thông báo `context deadline exceeded`. Bạn có thể tạo một endpoint luôn ngủ để nhận lại câu timeout, nhưng như vậy **chưa chứng minh** nguyên nhân production là cùng cơ chế (DNS, TLS, firewall, connection pool, throttling hay server overload).

Reproducer cần ghi:

- Điều kiện cần thiết: số concurrent requests, network latency, CPU/memory quotas, image version.
- Trigger: thao tác nào, sau bao lâu, thứ tự sự kiện và mức tải.
- Observable: lỗi xảy ra ở client hay server, trong phase nào.
- Control group: chạy lại khi **chỉ một biến** được sửa.
- Tỷ lệ tái hiện: ví dụ 7/10 lần trong môi trường test, không tuyên bố luôn luôn.

Với race condition, giữ sequence/timestamps và instrumentation. Với network partition, sử dụng **network fault injection có giới hạn, được cho phép** trong môi trường thử nghiệm riêng, không chặn traffic production để diễn lại sự cố.

### 15.2. Tạo test không phụ thuộc IP và thời gian ngẫu nhiên

Ưu tiên:

- Docker Compose service name thay vì IP container thay đổi.
- Image digest được phê duyệt thay vì tag mutable.
- Fixture data tổng hợp với input/seed ghi lại.
- Wait theo health/readiness với deadline, không chỉ `sleep` cố định.
- Named project/ports độc lập theo test run khi chạy song song.
- Cleanup bằng project scope thay vì `prune` toàn Engine.

**Repeatable** không có nghĩa mỗi timestamp, PID hay container ID đều giống nhau. Reproducer cần tái hiện **hợp đồng hành vi lỗi**, còn những giá trị ngẫu nhiên cần được chuẩn hóa hoặc ghi thành metadata.

### 15.3. Phân biệt “không tái hiện” với “đã chứng minh không còn lỗi”

Một bug xảy ra 1 lần trên 10.000 request không thể được tuyên bố đã hết chỉ vì bạn chạy 20 request sau fix. Cần dùng mức confidence phù hợp, load/stress testing, observability và thời gian theo dõi dựa vào mức độ rủi ro.

Nếu không thể tái hiện, hãy ghi rõ **NOT REPRODUCED** cùng điều kiện đã thử, thay vì thay nguyên nhân bằng giả thuyết được coi là chắc chắn. Có thể giữ incident ở trạng thái mitigated/monitoring, bổ sung telemetry, rồi đánh giá tiếp theo quy trình owner đã định.

## 16. Quy trình sửa–xác minh–phòng ngừa có thể giao cho cả nhóm

| Pha | Hành động | Điều kiện để đi tiếp |
|---|---|---|
| **P0. Triaging** | Xác định ảnh hưởng, mức độ, owner, deadline và phương án giảm tác động | Có incident scope rõ |
| **P1. Baseline** | Chốt thời điểm, Engine/context, version, container, logs và metrics | Evidence đủ để so sánh |
| **P2. Giả thuyết** | Nêu cơ chế lỗi, tiêu chí bác bỏ và tín hiệu cần tìm | Không chỉ đoán theo một error string |
| **P3. Reproduce** | Thu nhỏ điều kiện trong sandbox; ghi expected/actual | Lỗi tái hiện hoặc giới hạn được ghi trung thực |
| **P4. Fix** | Áp dụng thay đổi nhỏ, review impact, backup/rollback | Fix được áp dụng đúng môi trường |
| **P5. Verify** | Test behavior, release/config identity, data và security invariants | Tiêu chí chấp nhận đạt |
| **P6. Observe** | Theo dõi dưới tải và khoảng thời gian rủi ro phù hợp | Không tái phát theo ngưỡng xác định |
| **P7. Prevent** | Lưu MRE, regression test, alert và runbook | Có owner/action items |
| **P8. Close** | Ghi link evidence, quyết định rollback, kết quả và bài học | Không có blocker chưa được chấp nhận |

### 16.1. Dùng một fix cho một giả thuyết khi có thể

Nếu đồng thời thay image, DNS, memory limit, user, port và healthcheck rồi ứng dụng chạy được, rất khó biết nguyên nhân là gì. Trong sandbox, nên thay **một biến liên quan** theo giả thuyết và ghi diff. Trong production có thể cần nhiều thay đổi đồng thời để phục hồi nhanh, nhưng phải **ghi rõ giới hạn kết luận nguyên nhân gốc**.

### 16.2. Tiêu chí rollback phải được chuẩn bị trước

Ví dụ rollback khi:

- Error rate hoặc latency sau deploy cao hơn ngưỡng đã duyệt.
- Container restart/OOM tiếp tục tăng.
- Có bất thường data integrity hoặc file permission.
- Health probe báo green nhưng smoke test nghiệp vụ fail.
- Cần nới quyền quá mức để fix chạy được.
- Bằng chứng release identity/image digest không khớp.
- Một phụ thuộc khác bị ảnh hưởng ngoài phạm vi thay đổi.

Rollback image/config chưa chắc rollback dữ liệu đã migrate. Đối với database schema, volume hoặc storage driver, phải có kế hoạch tương thích và backup/restore, không chỉ chạy lại `docker compose up -d` với image cũ.

### 16.3. Không đóng incident chỉ vì “không có alert”

Alert có thể tạm tắt, sai ngưỡng, không thu metrics hoặc monitoring agent cũng lỗi. Xác minh cần **positive evidence** từ hành vi dịch vụ và dữ liệu, đồng thời nhìn vào telemetry để đánh giá ổn định.

### 16.4. Quyền phê duyệt và ownership

Tùy hệ thống, người có quyền sửa Docker Compose không nhất thiết có quyền đổi firewall, cấp registry token, chỉnh daemon hoặc xóa volume. Runbook nên chỉ rõ:

- Ai điều tra và ai được áp dụng fix?
- Ai xác nhận business behavior phục hồi?
- Ai được quyết định rollback?
- Ai lưu evidence, cập nhật regression test và alert?
- Ai theo dõi những action items còn lại sau khi incident khép lại?

Không coi việc tái hiện/kiểm thử là lý do để vượt quyền truy cập hoặc tạm mở private registry/production volume cho mọi developer.

## 17. Troubleshooting khi “fix đã áp dụng nhưng test vẫn thất bại”

| Triệu chứng | Giả thuyết | Bước kiểm tra |
|---|---|---|
| YAML đã sửa, app vẫn thấy env cũ | Container chỉ được `restart`, chưa recreate | `docker compose config` + inspect/exec env trên container thực |
| `up -d` thành công nhưng readiness 503 | Process running, app dependency/config chưa ready | `/ready`, logs, healthcheck và backend dependency |
| `docker ps` có `Up` nhưng health `unhealthy` | Healthcheck fail theo chu kỳ | Inspect Health.Log, probe command/port và thời gian |
| API trả 200 trong container, host không gọi được | Sai port binding/interface/firewall | Compose ports, lắng nghe `0.0.0.0` trong container và host path |
| Host gọi được, user ngoài vẫn 502 | Ingress/TLS/upstream routing không đúng | Test từ đường ingress thực, proxy logs và route |
| Cùng tag nhưng hai node khác hành vi | Tag đã đổi hoặc platform khác | Release digest/index, platform manifest và runtime config |
| Volume mới viết được nhưng dữ liệu cũ mất | Fix đã thay sang volume trống | Inspect mounts, tên volume thật, backup và dữ liệu gốc |
| Đổi UID rồi app chạy nhưng secret đọc được quá rộng | Fix đã nới permissions sai | UID/GID, ACL, mount read-only, secret scope |
| Exit 137 vẫn xuất hiện | OOM, `SIGKILL` do stop timeout hoặc yếu tố khác | `OOMKilled`, thời điểm stop, metrics và logs |
| Retry giúp một pull thành công nhưng CI vẫn fail | Rate limiting, mạng/CA/token theo runner | So sánh đúng runner/builder, logs và quyền |
| Verify image digest thất bại | Image store chỉ có ID khác registry digest hoặc artifact khác | Đối chiếu `RepoDigests`, registry index/manifest và platform |
| Regression test lúc pass lúc fail | Port collision, race, sleep fixed, external dependency | Isolation, wait bounded, test fixture, artifacts lúc fail |
| Test pass nhưng production còn lỗi | MRE thiếu điều kiện thực hoặc test scope quá hẹp | Xác định missing precondition, bổ sung integration/load test |
| Log đã rotate, không còn bằng chứng trước fix | Capture quá muộn, retention ngắn | Central logging, timestamped baseline, retention phù hợp |
| `docker compose logs` không thấy lỗi | Log driver khác, process không flush hoặc service khác | Inspect LogConfig, log collector, container ID đúng |
| Không tái hiện dù incident thật | Lỗi intermittent, khác kernel/network/load | Ghi NOT REPRODUCED, giữ telemetry, kiểm tra khác biệt môi trường |
| CI đỏ sau khi thêm test | Test assertion sai, fixture hoặc platform thiếu | Xác minh negative test thật fail và positive pass, đừng bỏ gate |
| Sửa một service làm service khác fail | Shared volume/network/secret hoặc rollout dependency | Inventory consumers, smoke test lân cận, rollback có kế hoạch |

### 17.1. Nếu health vẫn `starting`

Không kết luận lỗi ngay sau một vài mili-giây. Xem `start_period`, `interval`, `timeout` và `retries` cùng với logs. Nếu test pipeline cần chờ, sử dụng polling có deadline hoặc tùy chọn `docker compose up --wait --wait-timeout` trên phiên bản hỗ trợ; không chờ vô hạn.

### 17.2. Nếu test pass một lần nhưng error rate vẫn cao

Một request thành công không chứng minh system ổn định dưới tải. Đối chiếu traffic mix, concurrency, latency percentiles, pool saturation, DB connections, CPU/memory và network I/O. Cần test phù hợp rủi ro, không cố tăng tải lên production mà chưa được phép.

### 17.3. Nếu phải xóa dữ liệu để làm lỗi biến mất

Đây là **tín hiệu cảnh báo nghiêm trọng**. Một migration hoặc recovery có thể cần thao tác dữ liệu có kiểm soát, nhưng `docker compose down -v`, xóa database directory hoặc `docker system prune` không phải “fix chung” cho mọi lỗi Docker. Dừng thao tác, xác định owner/backup/retention và đánh giá khả năng mất dữ liệu trước khi tiếp tục.

## 18. Checklist trước khi tuyên bố sự cố đã khắc phục

### 18.1. Điều kiện sửa lỗi

1. Đã xác định đúng **Docker context**, host và Compose project/service đang bị ảnh hưởng?
2. Đã thu baseline có timestamp, lỗi thực, image/config và trạng thái trước sửa?
3. Đã tách rõ **triệu chứng**, **giả thuyết**, **nguyên nhân đã xác nhận**, **mitigation** và **fix**?
4. Đã nêu acceptance criteria quan sát được thay vì “chạy được là xong”?
5. Nếu fix cần recreate, đã dùng `docker compose up -d` theo đúng file override/project và xác minh container mới?
6. Nếu thay image, đã đối chiếu digest, platform, source commit/release đã được phê duyệt?
7. Nếu sửa mạng/registry/TLS, đã kiểm tra từ **đúng Engine/builder/consumer**?
8. Nếu sửa volume/data, đã xác minh dữ liệu gốc không bị mất và quyền phù hợp?
9. Nếu sửa tài nguyên CPU/memory, đã quan sát lỗi dưới tải đại diện thay vì chỉ idle?
10. Nếu sửa daemon, đã kiểm tra config path, validation, change window và rollback?

### 18.2. Điều kiện xác minh và không hồi quy

11. Có **positive test** cho hành vi đúng, exit code rõ ràng?
12. Có **negative test** hoặc reproducer đã chứng minh lỗi mục tiêu sẽ bị phát hiện?
13. Có health/readiness test có ý nghĩa ngoài `docker ps` báo running?
14. Có kiểm tra startup, restart/recreate và shutdown khi chúng liên quan lỗi?
15. Có kiểm tra security invariants như UID, capabilities, TLS, secret scope và mount modes?
16. Có kiểm tra data integrity, backup/restore hoặc checksum nếu trạng thái dữ liệu liên quan?
17. Có quan sát đủ lâu để loại bỏ một restart loop hoặc lỗi intermittent theo ngưỡng đã định?
18. Có so sánh metrics/logs trước–sau, không chỉ xem một log line cuối?
19. Có smoke test dịch vụ phụ thuộc hoặc consumer bị ảnh hưởng bởi fix?
20. Có tiêu chí rollback và trạng thái backup/migration đã được xác nhận?

### 18.3. Điều kiện phòng ngừa và bàn giao

21. Reproducer có **tệp, phiên bản, input, steps, expected/actual, cleanup** rõ ràng?
22. Không có secret, dữ liệu khách hàng, Docker socket hoặc quyền host nguy hiểm trong reproducer?
23. Đã đưa điều kiện PASS/FAIL thành regression test ở CI khi phù hợp?
24. Pipeline có giữ log/artifact hữu ích khi test fail và dọn đúng tài nguyên test?
25. Có owner cho alert, runbook, policy/config validation và các action items?
26. Evidence packet có timestamp, image/config revision, môi trường và cách redaction?
27. Có kết luận trung thực nếu **chưa tái hiện được** hoặc **chưa chứng minh root cause**?
28. Đã ghi vấn đề còn tồn tại/giới hạn của fix, không tuyên bố an toàn tuyệt đối?
29. Đã cập nhật nguồn cấu hình chính thức (Git/IaC/pipeline), tránh fix tay bị ghi đè?
30. Có người sở hữu hoặc người dùng liên quan xác nhận hành vi nghiệp vụ đã phục hồi?

Không nhất thiết tất cả incident đều phải có 30 bằng chứng riêng; checklist là khung chọn **những gì có liên quan và rủi ro cao**. Với hệ thống critical, cần quy trình phê duyệt và bộ bằng chứng nghiêm ngặt hơn lab.

## 19. Bài tập tình huống và câu hỏi tự kiểm tra

### 19.1. Tình huống 1 — API `Up` nhưng phản hồi 503

Bạn chạy `docker compose up -d` sau khi đổi `APP_MODE` và thấy container `Up`, nhưng `curl /ready` vẫn trả 503.

Hãy tự trả lời:

- Bạn đã dùng đúng `-f`/`-p` và đúng Docker context chưa?
- `docker compose config` cuối cùng có giá trị gì?
- Container đã được recreate với env mới hay chỉ restart?
- `docker compose exec` đọc `APP_MODE` trong process/container được gì?
- Healthcheck đang gọi `/live` hay `/ready`?

**Hướng giải:** đối chiếu config cuối, container thực, HTTP status và health log. Không xóa healthcheck hoặc tăng `restart` để che readiness 503.

### 19.2. Tình huống 2 — Volume permission được “sửa” bằng root

Một worker UID 10001 không ghi được `/data`. Người vận hành đổi service thành `user: "0:0"` và worker chạy được.

**Hướng giải:** symptom có thể đã hết nhưng security invariant bị phá. Cần kiểm tra volume mount, owner/ACL/user namespace và cấp quyền tối thiểu đúng đường dẫn; xác minh worker UID 10001 ghi được dữ liệu test nhưng không có quyền truy cập các vùng không cần thiết. Không coi root runtime là fix hoàn chỉnh.

### 19.3. Tình huống 3 — Restart count vẫn tăng

API được tăng memory limit, 10 phút đầu ổn định nhưng sau đó vẫn OOM.

**Hướng giải:** baseline cần capture RSS/heap/CPU, OOM flags, workload và khoảng thời gian lỗi. Regression test phải phản ánh tải/chu kỳ phát sinh. Tăng memory có thể là mitigation; cần điều tra leak hoặc tăng trưởng memory theo thời gian và theo dõi thêm.

### 19.4. Tình huống 4 — Cùng một tag, khác binary trên node khác

Node A `amd64` chạy image `app:stable` thành công, node B `arm64` lỗi.

**Hướng giải:** kiểm tra tag/digest registry, image index/platform manifests và kiến trúc Engine. Không suy từ tag giống nhau rằng binary giống nhau. Kiểm tra multi-platform build/test, pin release digest và smoke test trên platform thật.

### 19.5. Câu hỏi kiến thức

1. Vì sao `docker compose up -d` thành công chưa chứng minh bug đã được sửa?
2. Sự khác nhau giữa triệu chứng, nguyên nhân gốc, mitigation, fix và phòng ngừa?
3. Acceptance criteria nên được viết dưới dạng nào để người khác có thể kiểm tra lại?
4. Tại sao Docker context và project name cần được chốt trước khi lấy baseline?
5. Vì sao timestamp và image digest quan trọng khi so sánh log trước–sau?
6. `running`, `healthy` và `ready` khác nhau về ý nghĩa như thế nào?
7. Tại sao một probe `/live` 200 chưa chắc ứng dụng đã xử lý được request nghiệp vụ?
8. Tại sao `docker compose restart` không đảm bảo áp dụng environment mới từ YAML?
9. Ở lab, vì sao `curl -i /ready` có thể trả shell exit 0 dù HTTP status 503?
10. Nên dùng cách nào để CI fail nếu HTTP 503?
11. Tại sao thay image digest không đồng nghĩa dữ liệu/volume đã đúng?
12. Cần kiểm tra những gì khi fix lỗi `Permission denied` trên bind mount?
13. Khi nào `docker compose down -v` là lựa chọn nguy hiểm?
14. Tại sao không nên tăng `restart: always` để tuyên bố OOM đã được giải quyết?
15. Vì sao một image theo tag `stable` có thể khác giữa các lần deploy?
16. Tại sao mạng hoạt động từ laptop không chứng minh traffic từ reverse proxy/remote Engine cũng được?
17. Một minimal reproducer nên chứa những thành phần nào?
18. Phải che những loại thông tin nào khi chia sẻ `docker inspect`/`docker compose config`?
19. Evidence snapshot khác regression test như thế nào?
20. Vì sao test chỉ pass trên bản fix mà chưa từng fail trên bản lỗi là chưa đủ mạnh?
21. Tại sao không nên đưa dữ liệu production thật vào fixture?
22. Với flaky test phụ thuộc `sleep 2`, nên thay bằng cơ chế chờ nào?
23. Tại sao project name khác nhau chưa đủ tránh xung đột host port trong CI song song?
24. Khi không thể tái hiện một lỗi intermittent, nên ghi trạng thái và bằng chứng ra sao?
25. Vì sao cùng câu `context deadline exceeded` không đủ chứng minh cùng root cause?
26. Khi fix phải nới TLS hoặc capabilities, nên đánh giá điều gì trước khi chấp nhận?
27. Vì sao một rollout được gọi “thành công” còn cần theo dõi sau thời điểm deploy?
28. Rollback image có luôn rollback được database schema không?
29. Ai nên xác nhận rằng hành vi nghiệp vụ đã phục hồi?
30. Những tài liệu và test nào cần lưu để sự cố lần sau được phát hiện sớm hơn?

### Gợi ý đối chiếu

- **Câu 1–5:** Docker CLI xác nhận thao tác đã thực hiện, không xác nhận toàn bộ mục tiêu nghiệp vụ. Baseline cần đúng environment, thời gian, release identity và giả thuyết.
- **Câu 6–10:** Process running khác Docker health/readiness. Thay environment cần recreate khi muốn nhận config mới. CI cần assert HTTP status bằng exit code, ví dụ `curl -fsS`.
- **Câu 11–16:** Image, volume, permissions, restart và network là các lớp độc lập. Dùng tag mutable, quyền root rộng hoặc xóa volume chỉ để làm lỗi biến mất có thể tạo hồi quy nghiêm trọng.
- **Câu 17–21:** Reproducer chứa input, phiên bản, steps, expected/actual và cleanup; bằng chứng hiện trường cần redaction. Test tốt cần fail-before/pass-after.
- **Câu 22–25:** Wait theo readiness có deadline, cô lập host ports, ghi rõ tỷ lệ tái hiện và điều kiện môi trường; một error string không quyết định root cause.
- **Câu 26–30:** Security controls và dữ liệu là acceptance invariants. Theo dõi đủ lâu, rollback có giới hạn với dữ liệu, có owner chịu trách nhiệm xác minh và phòng ngừa.

## 20. Kết luận: một fix tốt phải chứng minh được và tái sử dụng được

Đóng sự cố Docker không nên dựa vào câu “container đã Up”. Quy trình đáng tin cậy là **ghi lại baseline**, xác định giả thuyết có thể kiểm tra, **áp dụng thay đổi đúng Engine/container**, xác minh **ứng dụng, dữ liệu, mạng, tài nguyên và các giới hạn bảo mật**, theo dõi một khoảng thời gian phù hợp, rồi lưu **tình huống tái hiện tối thiểu, evidence đã che dữ liệu nhạy cảm và regression test**.

Trong bài lab, `/live` vẫn xanh khi `/ready` đỏ, nên việc chỉ nhìn container running hoặc chỉ test liveness sẽ bỏ sót lỗi. Sau khi đổi `APP_MODE` bằng Compose override và recreate, ta chứng minh fix qua env thực, HTTP 200, Docker health và negative regression test. Cách tư duy đó có thể áp dụng cho lỗi pull, network, volume, OOM, BuildKit và Docker Engine với observable phù hợp.

Giá trị lâu dài nằm ở việc **một incident không phải được giải quyết lại từ đầu trong lần tiếp theo**: đội vận hành có evidence, mô hình tái hiện, bài kiểm thử bắt đúng lỗi và runbook đủ rõ để vừa phục hồi dịch vụ vừa hạn chế sự cố tái phát.
