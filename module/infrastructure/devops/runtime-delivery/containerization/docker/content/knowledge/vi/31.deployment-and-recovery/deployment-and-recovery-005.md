# Phối hợp dừng mềm với cập nhật phiên bản

## 1. Vì sao triển khai image mới có thể làm mất request dù container cũ vẫn đang chạy?

Một API chạy trong Docker được cập nhật từ phiên bản `v1` lên `v2`. Pipeline đã build/push image mới, kiểm thử thành công và gọi `docker compose up -d`. Người vận hành nhìn thấy container `v2` đã chạy và nghĩ rằng việc phát hành hoàn tất. Nhưng trong vài giây chuyển đổi, người dùng gặp lỗi HTTP 502, một tác vụ xử lý đơn hàng bị làm lại và một WebSocket bị ngắt.

Nguyên nhân thường không nằm ở image mới. **Container cũ bị yêu cầu dừng khi vẫn đang xử lý công việc**, còn phía proxy/worker/queue chưa phối hợp:

- Reverse proxy vẫn chuyển kết nối mới vào container đang chuẩn bị dừng.
- Ứng dụng nhận `SIGTERM` nhưng entrypoint không chuyển tín hiệu tới process thật.
- Request cần 20 giây, còn thời gian dừng mặc định hoặc cấu hình chỉ cho vài giây.
- Process bị buộc kết thúc trước khi hoàn thành request, flush logs, commit transaction hoặc trả lại message chưa ACK.
- Phiên bản mới chạy nhưng dependency hoặc database migration chưa tương thích.
- Hệ thống đánh đồng process **running**, container **healthy**, ứng dụng **ready** và nghiệp vụ **an toàn để nhận traffic**.

Chủ đề **“Phối hợp dừng mềm với cập nhật phiên bản”** thuộc chương **Triển khai và phục hồi** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Mục tiêu không chỉ hiểu Docker Engine, image/container, mạng/volume, Dockerfile, BuildKit và Compose, mà còn ứng dụng kiến thức đó để cập nhật dịch vụ với mức gián đoạn, mất dữ liệu và rủi ro bảo mật có thể kiểm soát.

Sau bài học, bạn có thể:

1. Giải thích dừng mềm (*graceful shutdown*) khác dừng cưỡng bức, restart và recreate container thế nào.
2. Mô tả đường đi `SIGTERM → ngừng nhận công việc → drain → hoàn tất/rollback công việc → đóng tài nguyên → exit`.
3. Hiểu vai trò của `PID 1`, Dockerfile exec-form, `STOPSIGNAL`, `init: true` và signal forwarding.
4. Phối hợp **thời gian drain** với `docker stop --timeout`, Compose `stop_grace_period` và thời hạn dừng thực tế.
5. Thiết kế readiness/healthcheck, load balancer draining, connection timeout, long-lived streams và retry.
6. Bảo vệ transactions, worker queues, message acknowledgment và dữ liệu trên volumes khi cập nhật.
7. Phân biệt **Compose recreate** với **Swarm rolling update**, hiểu `start-first`/`stop-first` và giới hạn của mỗi cơ chế.
8. Thực hành với ứng dụng Node.js nhỏ có handler `SIGTERM` để quan sát HTTP request đang xử lý khi cập nhật image.
9. Chuẩn bị **rollback/fix-forward**, version compatibility, schema migration và kiểm chứng runtime image digest.
10. Dùng runbook/troubleshooting để điều tra lỗi ngắt kết nối, task pending, bị `SIGKILL`, deploy chậm hoặc replay công việc.

**Giả định quan trọng:** Graceful shutdown **giảm rủi ro** chứ không bảo đảm zero-downtime, exactly-once processing hoặc giữ mọi kết nối vô thời hạn. Kết quả phụ thuộc thời lượng công việc, topology, health/readiness, số replicas, load balancer và chính sách timeout.

## 2. Chu kỳ sống container khi cập nhật phiên bản

### 2.1 “Thay image” không phải sửa filesystem trong container cũ

Một Docker image là artifact dùng để tạo container. Khi build/pull một image mới:

- Container đang chạy **không tự đổi** filesystem/binary.
- `docker restart` hoặc `docker compose restart` khởi động lại container hiện có, **không tự nhận image mới**.
- Việc tạo container từ image `v2` và thay container `v1` cần thao tác deploy/recreate/rolling update tương ứng.
- Nếu thay đổi cờ bảo mật, environment, mounts, networks, logging hoặc healthcheck, chỉ sửa file Compose mà `restart` chưa chắc áp những thuộc tính chỉ được cấu hình khi container được tạo.

Vì vậy deployment có ít nhất hai việc: **phát hành đúng image mới** và **chuyển workload/traffic từ container cũ sang container mới**.

### 2.2 Dòng thời gian lý tưởng

```mermaid
sequenceDiagram
    participant U as Client
    participant L as Edge proxy / LB
    participant O as Deploy controller
    participant V1 as Container v1
    participant V2 as Container v2
    O->>V2: Tạo v2 / startup / warm-up
    V2-->>O: Ready theo tiêu chí ứng dụng
    O->>L: Cho v2 vào backend pool
    O->>L: Ngừng gửi traffic mới tới v1
    L-->>V1: Các request đang xử lý tiếp tục
    O->>V1: Gửi tín hiệu dừng (thường SIGTERM)
    V1->>V1: Drain, hoàn tất request/job, flush
    V1-->>O: Exit 0 khi hoàn tất
    L->>V2: Các request mới
    U->>L: Request sau cutover
```

Sơ đồ là **quy trình phối hợp về mặt nghiệp vụ**. Không được hiểu rằng mỗi lệnh Docker Compose hoặc Swarm **tự thực hiện đầy đủ tất cả các bước**. Ví dụ Compose standalone không cung cấp canary traffic routing hoặc external LB draining; những việc này phải được vận hành tại lớp proxy/LB theo thiết kế.

### 2.3 Dòng thời gian khi dừng không mềm

```mermaid
flowchart LR
    OLD["Container v1 xử lý 1 request 20 giây"] --> TERM["Docker gửi SIGTERM"]
    TERM --> IGNORE["Process không nhận signal / không drain"]
    IGNORE --> TIMEOUT["Hết thời gian chờ"]
    TIMEOUT --> KILL["SIGKILL / cưỡng bức kết thúc"]
    KILL --> ERR["Request đứt, transaction cần recovery / message có thể replay"]
    ERR --> RETRY["Client retry hoặc operator phục hồi"]
```

Tương tự, nếu ứng dụng xử lý signal nhưng thời gian grace **nhỏ hơn** thời gian hoàn tất công việc, kết quả vẫn có thể là dừng cưỡng bức. Việc chỉ thêm handler mà không thiết kế timeout là chưa đủ.

### 2.4 Ba mốc triển khai phải đo riêng

| Mốc | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Artifact ready** | Image `v2` đúng source, dependency, digest và qua test chưa? | Registry digest, CI tests, SBOM/scan |
| **New process ready** | Container mới đã khởi động và phục vụ được request thực tế chưa? | App readiness, dependency checks, smoke tests |
| **Old process drained** | Container cũ đã ngừng nhận việc mới và hoàn tất phần việc đang xử lý chưa? | In-flight metrics, process logs, queue offsets, exit status |

Một pipeline chỉ nhìn `docker compose ps` thấy `Up` sẽ không tự chứng minh ba mốc này.

## 3. Dừng mềm là một giao thức phối hợp

### 3.1 Định nghĩa thao tác

*Graceful shutdown* là quá trình ứng dụng **nhận yêu cầu dừng**, chuyển sang trạng thái không nhận công việc mới, giải quyết đúng những công việc còn lại và thoát một cách dự đoán được.

Một API thường cần:

1. Đánh dấu `draining=true` để readiness/edge không nhận backend mới.
2. Ngừng accept connections hoặc ngừng nhận request mới ở tầng HTTP.
3. Đợi các request đang xử lý tới một deadline.
4. Kết thúc transaction/flush state theo công cụ của DB.
5. Ngừng background schedulers và consumer loops.
6. Đóng DB pools, sockets, streams và telemetry exporters theo thứ tự.
7. Ghi log tóm tắt **không chứa secrets** rồi exit với mã phù hợp.

Một worker queue có thể cần thứ tự khác: **ngừng fetch message mới → hoàn tất/ACK các job có thể hoàn tất → NACK/requeue hoặc để visibility timeout xử lý job chưa xong → exit**.

### 3.2 Graceful shutdown không có nghĩa chờ vô hạn

Nếu có request upload kéo dài hàng giờ, một container không thể giữ deployment mãi không kết thúc. Phải có **deadline** và định nghĩa nghiệp vụ:

- Request ngắn: thường cho hoàn thành trong grace window.
- Request dài: trả ID để async processing, cho resume/chunking hoặc checkpoint.
- WebSocket/stream: thông báo server going away, client reconnect theo protocol.
- Queue job: cooperative cancellation, idempotency, checkpoint và retry.
- DB transaction: có timeout phù hợp; commit/rollback trước deadline.
- Bắt buộc kill sau deadline: ghi rõ điều gì sẽ được **replay/recover** khi process chết.

Một hệ thống tốt không dựa vào chuyện **mọi task đều kết thúc trước khi Docker gửi SIGKILL**; nó cũng phải bảo vệ correctness khi có mất điện hoặc kernel crash không hề có SIGTERM.

### 3.3 Drain ở ứng dụng và drain ở load balancer khác nhau

**Application draining**: process tự từ chối công việc mới, giữ/đóng các resource phù hợp.

**Traffic draining**: edge proxy/LB loại backend cũ khỏi danh sách chuyển request mới, có thể chờ existing connections/draining timeout trước khi ngắt.

Nếu ứng dụng bắt đầu drain **sau** khi LB vẫn gửi connection mới, client có thể gặp `503` hoặc reset; đôi khi đây là kết quả có chủ đích thay vì xử lý công việc nguy hiểm, nhưng không phải zero-downtime.

**Quy trình nên chủ động gỡ backend cũ trước khi gửi SIGTERM**, chờ propagation/connection draining theo LB, rồi dừng process với grace đủ dài. Compose không có một cơ chế “pre-stop hook và external LB lifecycle” tiêu chuẩn thay bạn làm toàn bộ.

### 3.4 Các trạng thái readiness nên có ý nghĩa rõ

| Trạng thái | Process đang chạy? | Nhận việc mới? | Hành động điều phối mong muốn |
| --- | --- | --- | --- |
| Starting | Có | Chưa | Không route traffic production |
| Ready | Có | Có | Cho nhận traffic |
| Draining | Có | **Không** | LB ngừng gửi traffic mới, đợi in-flight |
| Stopping | Có thể | Không | Chờ close/flush tới deadline |
| Exited | Không | Không | Thay task/container, ghi trạng thái |
| Failed | Có/không | Không đáng tin | Không route, điều tra/restart/rollback |

**Healthcheck trả thành công không nhất thiết đồng nghĩa readiness**. Docker healthchecks thường là probe được thực thi trong container; Compose/Engine không tự quản lý external LB backend pool chỉ nhờ trạng thái `healthy`.

## 4. Docker Engine gửi tín hiệu dừng như thế nào?

### 4.1 `docker stop` thường bắt đầu bằng tín hiệu mềm

Với Linux container, Docker Engine thường gửi **stop signal** của container tới process chính (theo cấu hình `STOPSIGNAL`/`StopSignal`, mặc định phổ biến là `SIGTERM`), đợi một thời gian timeout, rồi cưỡng bức dừng nếu process chưa thoát.

Ví dụ trên **container lab thuộc quyền sở hữu**:

```bash
docker stop --timeout 30 <verified-lab-container>
```

Lệnh yêu cầu đợi khoảng 30 giây trước khi buộc dừng nếu cần. Thực tế còn phụ thuộc daemon/OS/container stop behavior. Đừng dùng `--timeout -1` (đợi vô hạn nếu CLI cho phép) như cách chữa production mà không đánh giá timeouts/upstream availability.

### 4.2 Stop signal, timeouts và forced termination

| Thành phần | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| `SIGTERM` | Thông báo tiến trình cần kết thúc | Ứng dụng phải xử lý hoặc thoát theo hành vi mặc định |
| `STOPSIGNAL` | Chỉ định tín hiệu Docker dùng khi stop nếu phù hợp | Không tăng thời gian chờ |
| `docker stop --timeout N` | Cho container một grace window khi stop | Không bảo đảm app ngừng nhận traffic mới đúng lúc |
| Compose `stop_signal` | Điều chỉnh tín hiệu stop cho service | Cần biết ứng dụng xử lý tín hiệu đó |
| Compose `stop_grace_period` | Điều chỉnh thời gian chờ trước khi buộc stop | Phải lớn hơn thời gian drain dự kiến và vừa với SLO |
| `SIGKILL` | Kết thúc tiến trình không thể bắt hoặc xử lý theo cách thông thường | Không chạy cleanup user-space |
| Exit code | Tín hiệu kết thúc tiến trình/container | 137 thường gắn với SIGKILL nhưng **có thể do OOM**, không tự chứng minh Docker stop timeout |

Docker Engine trên Linux thường có thời gian chờ dừng mặc định khoảng **10 giây** nếu không được cấu hình khác; Windows containers và các công cụ orchestration có thể có mặc định riêng. Dùng cấu hình rõ ràng thay vì dựa hoàn toàn vào default trong workload có request/job dài.

### 4.3 `docker kill` không phải cách dừng có chủ đích

```bash
# KHÔNG dùng làm thao tác rollout mặc định trên production.
docker kill <verified-container-id>
```

Lệnh `docker kill` thường dùng `SIGKILL` mặc định trên Linux, không cho process chạy cleanup thông thường. Có thể gửi signal khác bằng `--signal` khi cần test trong **lab**; tuy nhiên, để thay version có kiểm soát, ưu tiên stop/recreate/rolling update có signal/grace phù hợp.

**Không dùng `docker kill` để “tăng tốc deploy”** khi trong container còn transaction, write queue hoặc trạng thái phải flush.

### 4.4 `docker restart` khác `docker compose up`

```bash
# Restart container hiện hữu, KHÔNG thay image.
docker restart <verified-container-id>
```

`docker restart` dừng rồi khởi động lại container đã có. `docker compose restart` tương tự ở cấp service Compose: không tự đổi image/code/config theo cách recreate.

Muốn áp image `v2`, cần tạo container mới từ artifact mới qua Compose/Swarm/deployment tool. Graceful stop hữu ích ở cả restart và recreate, nhưng **mục tiêu deploy và rủi ro thay phiên bản** chỉ có ở trường hợp thích hợp.

### 4.5 Deadline thực có thể ngắn hơn tưởng tượng

Nếu cả pipeline lẫn Docker Engine và load balancer đều có timeout:

```text
CI job timeout           = 120 giây
Deployment step timeout  = 60 giây
LB connection drain      = 20 giây
Docker stop grace        = 30 giây
App hard shutdown        = 25 giây
DB transaction timeout   = 15 giây
```

Đây là số liệu **minh họa**, không phải khuyến nghị mặc định. Nếu CI job bị hủy sau 15 giây nhưng app cần 25 giây để drain, kế hoạch “grace 30 giây” có thể bị phá bởi cơ chế bên ngoài.

Nên xác định **budget theo tầng**, ví dụ app hard deadline ngắn hơn stop grace một khoảng dự phòng, đồng thời deployment timeout đủ bao gồm startup, drain và kiểm chứng. Đừng đặt tất cả timeout bằng nhau rồi mặc định chúng chạy nối tiếp hoàn toàn.

## 5. PID 1, ENTRYPOINT và xử lý tín hiệu trong container

### 5.1 Process nhận tín hiệu là process chính

Docker gửi stop signal tới process được quản lý là process chính của container, thường là **PID 1 trong PID namespace**. Nếu ứng dụng không phải PID 1 mà bị bọc qua một shell script, phải biết wrapper có **forward signals** hay không.

Dockerfile không phù hợp nếu muốn signal đi thẳng đến Node:

```dockerfile
# Shell form: có thể thông qua /bin/sh -c và ảnh hưởng signal forwarding.
CMD node server.mjs
```

Mẫu tốt hơn cho Node application:

```dockerfile
# Exec form: tiến trình ứng dụng được thực thi trực tiếp.
CMD ["node", "server.mjs"]
```

**Không phải mọi trường hợp shell form đều “không thể dừng”**, nhưng nó thêm một lớp shell và dễ tạo lỗi signal/child process khi shell không `exec` chương trình.

### 5.2 Entrypoint script phải dùng `exec` khi phù hợp

Ví dụ entrypoint shell có thể chạy một bước chuẩn bị rồi thay chính nó bằng app:

```sh
#!/bin/sh
set -eu

# Chuẩn bị không chứa secret output...
echo "starting service" >&2

exec node /app/server.mjs
```

`exec` làm process shell được thay bằng process Node, giúp signal đến đúng app và exit status phản ánh app.

Nếu entrypoint cần quản lý **nhiều child processes**, chỉ `exec` một child là chưa đủ: nên sử dụng process supervisor/init được thiết kế đúng, signal forwarding, zombie reaping và chính sách shutdown các child tasks.

### 5.3 Tín hiệu cho shell wrapper nhiều process

Ví dụ không nên:

```sh
#!/bin/sh
node /app/server.mjs &
node /app/worker.mjs &
wait
```

Không có signal traps/forwarding và wait/error handling phù hợp, shell có thể thoát trong khi children không hoàn tất drain như mong muốn. Docker không tự hiểu cấu trúc worker nội bộ của shell.

Các lựa chọn tốt hơn:

- Mỗi container có **một main service process** theo mô hình phù hợp.
- Dùng một init/supervisor tin cậy và đã kiểm thử khi phải có nhiều processes.
- Chuyển các workers thành **services/containers riêng** để điều phối lifecycle rõ.
- Thiết kế SIGTERM forwarding và child completion tests, không chỉ nhìn container exit.

### 5.4 `init: true` giúp việc gì?

Trong Compose, một service có thể cấu hình:

```yaml
services:
  api:
    image: example/api:lab
    init: true
```

Cờ này yêu cầu Docker sử dụng một init process tối giản để hỗ trợ **signal forwarding và reaping orphaned child processes** theo khả năng Engine.

Nó **không tự tạo graceful shutdown logic** cho app, không khiến mọi child process tự flush state, và không khắc phục việc DB transaction bị kill khi hết thời gian. Với app đã được viết xử lý SIGTERM, init giúp giảm một số vấn đề PID 1/child-process; vẫn phải kiểm tra bằng lệnh stop thực tế.

### 5.5 `STOPSIGNAL` và `stop_signal` phải phù hợp framework

Dockerfile:

```dockerfile
STOPSIGNAL SIGTERM
```

Compose:

```yaml
services:
  api:
    image: example/api:lab
    stop_signal: SIGTERM
    stop_grace_period: 40s
```

Nếu app framework dùng `SIGINT` hoặc một tín hiệu khác cho shutdown mềm thì có thể cấu hình cụ thể. Không đổi sang `SIGKILL` rồi kỳ vọng cleanup chạy.

Khi Dockerfile và Compose có những stop signal khác nhau, cần kiểm tra **cấu hình container thực tế** và cách trình điều phối áp dụng, thay vì đoán dựa vào file cũ.

### 5.6 Phản ứng của PID 1 có đặc thù Linux

Các process PID 1 trong Linux namespace có những đặc điểm xử lý default signal khác tiến trình thông thường ở một số tình huống. Do đó **không nên dựa vào giả định “SIGTERM mặc định luôn làm process chết ngay”** khi app không có handler. Thử bằng container thật:

```bash
docker inspect \
  --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}} {{.Config.StopSignal}}' \
  <verified-container-id>
```

Output phản ánh cấu hình image/container, không chứng minh app đã hoàn tất cleanup. Phải quan sát logs, signals, in-flight work và exit code trong lab.

## 6. Readiness, healthcheck và ngừng nhận traffic

### 6.1 Liveness, startup và readiness giải quyết khác nhau

| Loại probe | Câu hỏi | Tín hiệu thất bại nên có nghĩa gì? |
| --- | --- | --- |
| Startup | App đã khởi tạo đủ để bắt đầu kiểm tra tiếp chưa? | Chưa nhận production traffic |
| Liveness | Process có bị kẹt/hỏng cần xử lý không? | Tùy hệ điều phối, có thể restart |
| Readiness | App có nên **nhận công việc mới ngay lúc này** không? | Loại khỏi backend pool, giữ process để drain |
| Business health | Đường nghiệp vụ quan trọng có hoạt động đúng không? | Điều tra downstream/schema/behavior |

Docker `HEALTHCHECK` là một cơ chế kiểm tra container được Engine hỗ trợ. Nó **không cung cấp đầy đủ các probe semantics và LB routing giống Kubernetes**. Trong Compose standalone, service `unhealthy` không tự có nghĩa external reverse proxy đã bỏ route tới nó.

### 6.2 API nên phản ánh trạng thái draining

Ví dụ ứng dụng có:

```text
GET /live
  -> 200 nếu process còn hoạt động và event loop đáp ứng

GET /ready
  -> 200 nếu startup hoàn tất và đang nhận request mới
  -> 503 nếu draining hoặc chưa sẵn sàng

GET /version
  -> revision, image build metadata không nhạy cảm
```

Khi nhận `SIGTERM`, app chuyển `ready=false` trước khi đóng listener. Nếu LB có health checks, nó có thể phát hiện backend không ready và ngừng route traffic mới. Tuy vậy, propagation delay và probe interval có thể dài hơn khoảng app còn lắng nghe.

**Đừng chỉ dựa vào polling readiness để dừng traffic đúng lúc.** Với release có yêu cầu cao, nên có thủ tục báo/loại backend ở LB trước khi gửi SIGTERM hoặc cho một **pre-drain window** đã đo.

### 6.3 Graceful HTTP đóng listener không tự duy trì TCP connections

Một HTTP server khi shutdown cần:

- Ngừng accept kết nối mới.
- Từ chối các request mới chưa vào xử lý hoặc chờ proxy ngừng route.
- Đợi response cho in-flight requests trong thời hạn.
- Xử lý keep-alive idle connections theo API của framework.
- Thông báo khách hàng về reconnect khi dùng WebSocket/gRPC streaming.
- Đóng pools/telemetry sau khi các requests thực sự xong.

**Không thể giữ kết nối khi process đã exit**. Long-lived connections phải có reconnection protocol; server có thể báo “going away” theo protocol và client biết resume từ checkpoint.

### 6.4 Retry chỉ an toàn với idempotency

Nếu request `POST /orders` bị reset sau khi server đã commit DB transaction nhưng chưa kịp trả response, client không thể biết chắc server đã xử lý chưa. Retry mù có thể tạo đơn hàng thứ hai.

Giải pháp:

- **Idempotency key** và unique constraint hoặc durable deduplication.
- Transaction boundaries rõ, commit/response semantics nhất quán.
- Client timeout/retry có backoff và giới hạn.
- Logging với correlation ID mà không ghi PII/secrets.
- Business recovery/reconciliation khi kết quả không chắc chắn.

Graceful drain làm giảm xác suất request bị ngắt nhưng **không thay exactly-once/business idempotency design**.

## 7. Worker queue, jobs và giao dịch khi tắt process

### 7.1 HTTP request và queue message có vòng đời khác nhau

Một HTTP API thường chịu áp lực từ **client timeout** và external LB. Một queue worker lại phụ thuộc vào **acknowledgment, visibility timeout, consumer group ownership và message redelivery**.

Ví dụ worker đang xử lý 10 jobs. Khi nhận SIGTERM:

1. Đặt `accepting=false` để ngừng poll/fetch các jobs mới.
2. Không ACK các jobs chưa hoàn thành một cách chắc chắn.
3. Đợi các jobs đang chạy tới deadline.
4. Commit dữ liệu/side effects và ACK jobs hoàn tất theo giao thức queue.
5. Với jobs chưa hoàn thành, rollback/requeue/nack hoặc để lease/visibility timeout hết theo **queue semantics**.
6. Đóng connection sạch, ghi checkpoint cần thiết.
7. Thoát trước stop grace; nếu bị kill vẫn cần redelivery/idempotency.

### 7.2 Không ACK quá sớm và không giả định exactly-once

Nếu worker ACK ngay khi nhận message rồi mới ghi DB, SIGKILL giữa hai bước có thể làm **mất công việc không còn được queue giao lại**.

Nếu worker ghi DB trước rồi ACK, SIGKILL ngay sau commit có thể làm queue giao lại message, gây xử lý lặp.

Không có một thứ tự đơn giản đảm bảo exactly-once trên mọi hệ thống. Thường cần **idempotent consumers, transactional outbox/inbox, deduplication hoặc broker transaction** theo khả năng backend.

### 7.3 Long jobs nên có checkpoint và cooperative cancellation

Giả sử job tạo report trong 15 phút, còn stop grace chỉ 30 giây. Không nên tăng `stop_grace_period` lên 20 phút rồi chặn deployment indefinitely nếu app có thể checkpoint:

- Chia thành các bước nhỏ có trạng thái durable.
- Ghi checkpoint và xác minh tính nguyên tử.
- Hỗ trợ retry từ bước chưa hoàn thành.
- Không ghi intermediate result cuối cùng trước khi đủ dữ liệu.
- Dùng lease/heartbeat và có khả năng reclaim job sau process crash.

**Dừng mềm không biến container thành nơi lưu state bền vững.** Dữ liệu cần nằm ở database/volume/object store hoặc queue được thiết kế phù hợp, không chỉ ở writable layer của container.

### 7.4 Scheduled jobs trong nhiều replicas

Khi cập nhật có khoảng overlap giữa v1 và v2 (ví dụ Swarm `start-first`), hai replicas có thể cùng chạy scheduler định kỳ nếu ứng dụng không có cơ chế leader election/distributed lock.

Hậu quả có thể là:

- Gửi email/notification hai lần.
- Tính phí hai lần.
- Ghi report trùng.
- Hai DB migrations chạy đồng thời.

Giải pháp: tách scheduled worker khỏi API replicas, dùng queue/leader lease, idempotency, unique constraints và job ownership hợp lệ. **Không dựa vào “chỉ một container tồn tại” nếu release strategy cho phép hai phiên bản cùng chạy.**

### 7.5 Redis streams, RabbitMQ, Kafka: mỗi loại có semantics riêng

Không có runbook shutdown chung áp dụng y nguyên cho mọi message broker:

- Kafka consumer group có rebalance, offset commit và partition assignment.
- RabbitMQ có manual ACK/NACK, prefetch và requeue.
- Redis Streams có pending entries, consumer groups và cơ chế claim/retry.
- Cloud queues có visibility timeout/dead-letter queue và lease extension.

Khi viết handler SIGTERM cho queue worker, phải xem **API của thư viện/driver đang dùng** và khẳng định được cách khôi phục khi bị kill bất ngờ. Không chỉ gọi `connection.close()` rồi mặc định mọi message sẽ được xử lý đúng một lần.

## 8. Database, volumes và tính nhất quán khi rollout

### 8.1 Không sửa volume trực tiếp để cập nhật code

Một ứng dụng nên phát hành code dưới dạng image mới, còn dữ liệu bền vững ở named volume, bind mount có quản trị hoặc external database. Khi container bị recreate, data volume có thể tiếp tục tồn tại.

**Không dùng `docker compose down --volumes` để cập nhật version** trên stack có database/uploads; cờ đó có thể xóa dữ liệu của project. Tương tự không xóa `/var/lib/docker/volumes` hay database WAL để “reset” ứng dụng trước rollout.

### 8.2 Shutdown mềm chưa đủ nếu DB transaction vượt deadline

Một request có thể đã bắt đầu transaction và lock bảng. Khi SIGTERM đến:

- Không nhận transaction mới.
- Đợi in-flight transaction có thể hoàn tất.
- Có query/transaction timeout hợp lý.
- Nếu deadline sắp hết, thực hiện rollback/cancel theo driver khi an toàn.
- Đóng connection pool sau khi requests hoàn tất.
- Nếu process bị kill, DB thường phải dùng cơ chế transaction rollback/crash recovery riêng.

Đừng viết handler SIGTERM chỉ gọi `process.exit(0)` ngay khi nhận signal: app có thể còn commit chưa xác nhận hoặc message chưa ACK.

### 8.3 Không nhầm app rollout với database recovery

Graceful shutdown giúp tránh một số lỗi khi thay process, nhưng không thay:

- Backup và restore drills.
- WAL/PITR và high availability của database.
- Schema migration planning.
- Idempotent commands/workers.
- Credentials rotation và certificate lifecycle.
- Khả năng phục hồi sau host crash/kill -9 mà không có cảnh báo.

Với dịch vụ stateful, rollback image có thể không rollback schema/dữ liệu một cách an toàn.

### 8.4 Phối hợp thay schema cùng thay image

Nếu `v2` cần cột mới nhưng `v1` không hiểu cột đó, hãy cân nhắc **expand → migrate → contract**:

1. **Expand:** thay schema theo cách v1 vẫn hoạt động, ví dụ thêm cột nullable/feature flag.
2. **Deploy v2:** application có thể chạy song song v1/v2 trong một khoảng.
3. **Migrate/backfill:** thực hiện có kiểm soát, quan sát, tránh lock lớn.
4. **Verify:** cả nghiệp vụ và telemetry đạt.
5. **Contract:** chỉ xóa fields/constraints cũ khi không còn v1/consumer cũ và rollback window đã qua.

Không đặt DB migration phá tương thích trực tiếp trong startup của từng replica; khi `start-first`, hai phiên bản có thể sống đồng thời.

### 8.5 Tại sao “rollback image” không phải luôn rollback hệ thống?

Image `v1` có thể vẫn có trong registry, nhưng trong lúc chạy v2:

- Schema đã thay đổi theo cách v1 không tương thích.
- Dữ liệu mới đã được ghi theo một format khác.
- Event payload version mới đã được gửi ra queue.
- Credentials/certificates đã rotate.
- Downstream API contract đã thay.

Vì vậy rollback phải xét **data compatibility và external side effects**. Trong vài trường hợp, **fix-forward** nhanh hơn/ít rủi ro hơn rollback về phiên bản cũ.

## 9. Resource limits, OOM và thời gian dừng

### 9.1 OOM kill không chạy graceful handler

Nếu container vượt memory limit hoặc host OOM killer chọn tiến trình của nó, process có thể bị kill bất ngờ và **không chạy SIGTERM cleanup**.

```bash
docker inspect \
  --format '{{.State.OOMKilled}} {{.State.ExitCode}} {{.State.FinishedAt}}' \
  <verified-container-id>
```

Một exit code `137` không đủ phân biệt **Docker forced SIGKILL sau timeout** với **OOM kill** hoặc tín hiệu khác. Cần kiểm tra `OOMKilled`, container events, kernel/host logs và stop timeline. Một số histories/metadata có thể không còn sau recreate, vì vậy nên thu log/metrics từ trước.

### 9.2 Drain cần CPU, memory và network headroom

Khi shutdown, ứng dụng có thể đồng thời:

- Hoàn thành các request đang giữ memory.
- Flush buffer, telemetry và DB operations.
- Đóng nhiều connections.
- Ghi checkpoint/state.
- Mở version mới đang warm-up và tạo các pools mới.

Nếu release chạy hai versions một lúc (`start-first`), cần tính **đủ tài nguyên cho overlap**, không chỉ một replica. Nếu cluster thiếu CPU/RAM, service mới có thể pending hoặc OOM; chiến lược start-first sẽ không đạt mục tiêu availability.

### 9.3 Grace period không nên vượt budget release vô hạn

Với request 8 giây và shutdown app hard deadline 20 giây, có thể đặt stop grace 30 giây để có dự phòng. Nhưng nếu app có request 2 phút và stop grace 30 giây, phải quyết định:

- Có thể giảm request duration hoặc chuyển sang async API không?
- Có thể drain với pre-stop 2 phút ở edge không?
- Có nên tăng stop grace và deployment/CI timeouts phù hợp SLO không?
- Nếu bị kill, retry và dữ liệu có vẫn nhất quán không?

**Không chỉ tăng timeout để che application deadlock.** Timeout là cơ chế giới hạn thiệt hại; lỗi shutdown cần được quan sát và sửa.

### 9.4 Tín hiệu cần được thử cả trong điều kiện lỗi

Kiểm thử ít nhất:

- Container không có request.
- Container có một request chậm.
- Nhiều requests đồng thời.
- DB query chậm.
- Queue worker có job sắp ACK.
- Upstream LB còn kết nối idle/keep-alive.
- OOM/SIGKILL mô phỏng **chỉ trong lab** để kiểm tra crash safety; không dùng trên production.

Phải đảm bảo app không phụ thuộc tuyệt đối vào SIGTERM để giữ correctness khi có host mất điện hoặc kernel crash.

## 10. Docker Compose: áp dụng dừng mềm khi container được recreate

### 10.1 Compose quản lý một ứng dụng trên một Engine

Docker Compose standalone thường quản lý containers/networks/volumes trên **một Docker Engine context**. Khi `docker compose up` thấy image/config thay đổi, nó có thể dừng và **recreate containers** theo desired model.

Điều này **không tự biến Compose thành orchestrator rolling multi-node**. Với **một replica và một published host port**, sẽ có khoảng container cũ dừng và container mới khởi động; không thể mặc định zero-downtime. Muốn tránh gián đoạn, cần kiến trúc nhiều backend sau LB và quy trình chuyển traffic có kiểm soát.

### 10.2 Các trường Compose liên quan

```yaml
services:
  api:
    image: example/api:v2
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s
    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.mjs"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s
    restart: unless-stopped
```

Bảng giải thích:

| Trường | Tác dụng | Điều không tự bảo đảm |
| --- | --- | --- |
| `init: true` | Init nhỏ cho signal/child reaping | Không tự viết app shutdown handler |
| `stop_signal` | Tín hiệu Docker gửi khi stop | Không tự tăng grace |
| `stop_grace_period` | Khoảng chờ trước khi dừng cưỡng bức | Không tự drain external LB |
| `healthcheck` | Đánh giá health của container | Không làm Compose standalone tự thay backend LB |
| `restart` | Chính sách restart container sau lỗi/dừng theo Engine | Không phải rollout image mới |
| `ports` | Publish cổng host theo Docker Engine | Không cân bằng request giữa nhiều phiên bản theo URL |

Một số fields/behaviors phụ thuộc phiên bản Docker Compose/Engine; cần kiểm tra model với `docker compose config --quiet`, runtime config và probe thực tế, không chỉ nhìn file.

### 10.3 Những lệnh deployment dễ bị nhầm

```bash
# Lấy image của services có image: từ registry theo policy.
docker compose pull

# Build image cho services có build: ở Compose.
docker compose build

# Áp model; có thể recreate containers khi image/config khác.
docker compose up -d

# Force recreate ngay cả khi Engine nghĩ image/config không đổi.
docker compose up -d --force-recreate

# Chỉ restart containers hiện có, không đổi image.
docker compose restart
```

**Lưu ý:** `docker compose pull` không tự xây lại image app chứa `build:` từ Dockerfile/base mới; `docker compose build` không tự thay container đang chạy; `restart` không triển khai artifact mới. Phải thực hiện chuỗi phù hợp source-of-truth của image và sau đó xác minh đúng container image.

### 10.4 `docker compose stop` và `down` khác nhau

```bash
# Stop mà vẫn giữ các container/resources theo phạm vi lệnh.
docker compose stop

# Dừng và gỡ containers/networks thuộc project theo vòng đời Compose.
docker compose down
```

Cả hai có thể cần stop grace, nhưng `down` có thêm lifecycle teardown. `docker compose down --volumes` **có thể xóa named/anonymous volumes theo phạm vi**, nguy hiểm nếu database/uploads. Không dùng `down -v` như mặc định khi update image.

Nếu muốn stop một service cụ thể:

```bash
docker compose stop api
```

Hãy kiểm tra service dependencies, jobs và LB trước khi dừng. Một app healthcheck pass không bảo đảm background queue jobs đã được drain.

### 10.5 Các bước pre-release cho Compose single-host

1. Build/pull image đã duyệt, lưu digest và kiểm tra compatibility.
2. Có backup DB và kế hoạch schema migration tương thích.
3. Kiểm tra `stop_grace_period` phù hợp request/job duration.
4. Ngừng traffic/đưa service vào maintenance qua **proxy/LB bên ngoài** nếu cần.
5. Đợi in-flight requests xuống mức cho phép theo metrics.
6. `docker compose up -d` để áp image/model mới.
7. Kiểm tra container mới running/healthy và business smoke tests.
8. Đưa traffic trở lại, giám sát error/latency.
9. Xác minh image ID/digest thật và giữ rollback plan.

Compose một replica **không tự có bước 4 và 5**. Đây là bước vận hành cần tích hợp với network/edge architecture; không suy ra `stop_grace_period` một mình loại bỏ downtime.

## 11. Lab A — Viết một HTTP service biết xử lý SIGTERM và request đang chạy

**Mục tiêu:** xây một HTTP service Node.js không dùng dependency ngoài. Service trả `/ready`, `/live`, `/version` và một request `/slow` xử lý 12 giây. Khi Docker gửi SIGTERM, app ngừng nhận kết nối mới, đợi in-flight requests tới deadline rồi exit; log cho biết những mốc chính.

**Điều kiện:** Docker Engine Linux containers, Docker Compose plugin hoặc Docker CLI có quyền trên **host lab cá nhân/cách ly**, có thể pull image `node:24-alpine`, đủ một cổng loopback `18095` chưa bị dùng, POSIX shell cho các lệnh demo. Không chạy trên Engine production hoặc runner dùng chung. Dữ liệu ví dụ là fixture, không có secret/DB thật.

### 11.1 Cấu trúc tệp của lab

```text
graceful-update-lab-005/
├── Dockerfile
├── server.mjs
├── healthcheck.mjs
├── compose.yaml
└── .dockerignore
```

Trước khi tạo tài nguyên, bảo đảm Compose project `graceful-update-lab-005` chưa tồn tại ở Engine đang dùng. Nếu có tên trùng, chọn tên lab khác rồi đổi ở mọi lệnh thay vì xóa môi trường của người khác.

### 11.2 Dockerfile dùng exec-form

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

WORKDIR /app

ARG APP_VERSION=v1
ENV APP_VERSION=${APP_VERSION}
ENV NODE_ENV=production

COPY --chown=node:node server.mjs healthcheck.mjs ./

USER node
EXPOSE 8080
STOPSIGNAL SIGTERM
CMD ["node", "/app/server.mjs"]
```

Giải thích:

- Chọn một image Node.js có runtime, **không cần npm install** cho lab.
- `CMD` dùng **exec form**, không bọc thêm `sh -c`; Node xử lý tín hiệu trực tiếp hoặc qua init của Docker nếu bật.
- `STOPSIGNAL SIGTERM` cho biết signal dự kiến của app.
- `USER node` tránh chạy application process bằng root.
- `APP_VERSION` ở đây là dữ liệu version **không nhạy cảm**; đừng dùng Docker build ARG cho password/token.
- `EXPOSE 8080` là metadata; cổng loopback host do Compose `ports` khai báo sau.
- Với production nên pin image digest/lock và rà quét CVE, không mặc định tag `node:24-alpine` bất biến theo thời gian.

### 11.3 Mã nguồn có deadline và log SIGTERM

Tạo `server.mjs`:

```javascript
import http from "node:http";

const version = process.env.APP_VERSION || "unknown";
const port = 8080;
const slowMs = 12_000;
const shutdownDeadlineMs = 20_000;

let ready = false;
let draining = false;
let active = 0;
let shutdownStarted = false;

const server = http.createServer((req, res) => {
  if (req.url === "/live") {
    res.writeHead(200, { "content-type": "text/plain" });
    res.end("alive\n");
    return;
  }

  if (req.url === "/ready") {
    const status = ready && !draining ? 200 : 503;
    res.writeHead(status, { "content-type": "text/plain" });
    res.end(status === 200 ? "ready\n" : "draining\n");
    return;
  }

  if (!ready || draining) {
    res.writeHead(503, {
      "content-type": "text/plain",
      "connection": "close"
    });
    res.end("service unavailable\n");
    return;
  }

  active += 1;
  res.once("close", () => {
    active -= 1;
    console.log("request closed; active=" + active);
  });

  const delay = req.url === "/slow" ? slowMs : 0;

  setTimeout(() => {
    if (res.destroyed) return;
    res.writeHead(200, { "content-type": "text/plain" });
    res.end("version=" + version + " active=" + active + "\n");
  }, delay);
});

server.listen(port, "0.0.0.0", () => {
  ready = true;
  console.log("listening port=" + port + " version=" + version);
});

function gracefulStop(signal) {
  if (shutdownStarted) return;
  shutdownStarted = true;
  draining = true;
  ready = false;
  console.log("shutdown signal=" + signal + " active=" + active);

  // Ngừng nhận kết nối mới; để requests đang xử lý hoàn tất.
  server.close((err) => {
    if (err) {
      console.error("server close error:", err.message);
      process.exitCode = 1;
    } else {
      console.log("graceful shutdown complete");
      process.exitCode = 0;
    }
  });

  // Node 24: đóng các HTTP idle keep-alive connections nếu còn.
  server.closeIdleConnections?.();

  const hardDeadline = setTimeout(() => {
    console.error("shutdown deadline exceeded; active=" + active);
    // Lab: cắt các HTTP connections còn lại, exit lỗi.
    server.closeAllConnections?.();
    process.exit(1);
  }, shutdownDeadlineMs);
  hardDeadline.unref();
}

process.once("SIGTERM", () => gracefulStop("SIGTERM"));
process.once("SIGINT", () => gracefulStop("SIGINT"));
```

**Ý nghĩa của mẫu Node:** khi `SIGTERM` tới, `server.close()` ngừng accept connections mới và chờ requests hiện hữu theo hành vi HTTP server Node được hỗ trợ. Timeout 20 giây là **deadline nội bộ lab**, nhỏ hơn Compose grace 30 giây sẽ khai báo. App không mở DB/queue nên không có thêm bước transaction/ACK. Nếu dùng WebSocket, HTTP/2, gRPC, uploads hoặc worker threads, cần API draining riêng; **`server.closeAllConnections()` không tự đóng upgraded WebSocket connections**.

Code được thiết kế cho Node 24; các API đóng idle/all connections phụ thuộc phiên bản Node. Đây là ví dụ giáo dục, chưa thay cho stress test hay production server có TLS, auth, timeouts và memory caps.

### 11.4 Healthcheck dùng Node standard library

Tạo `healthcheck.mjs`:

```javascript
import http from "node:http";

const req = http.get(
  "http://127.0.0.1:8080/ready",
  { timeout: 2000 },
  (res) => {
    res.resume();
    res.on("end", () => {
      process.exit(res.statusCode === 200 ? 0 : 1);
    });
  }
);

req.on("timeout", () => req.destroy(new Error("timeout")));
req.on("error", () => process.exit(1));
```

Healthcheck chạy **trong container app**, nên `127.0.0.1:8080` là loopback trong app container. Nó không phản ánh khả năng client ngoài host kết nối qua published port hoặc external LB.

### 11.5 Tại sao dùng `close` event cho active requests?

Một request có thể hoàn thành bình thường hoặc bị client hủy kết nối. `res.once("close", ...)` giúp giảm `active` khi response đóng. Mẫu dùng biến đếm để quan sát lab; trong hệ thống thật phải quản lý metrics concurrency, request timeouts và resource cleanup chính xác cho từng framework.

Nếu app dùng stream/chunked response, request handler có thể cần abort signal riêng để ngừng download/backend work khi client đã đóng socket. Không tiếp tục ghi dữ liệu nhạy cảm hoặc side effects sau khi request bị cancel mà không có business semantics rõ.

## 12. Lab B — Compose thay v1 bằng v2 và quan sát graceful stop

### 12.1 Compose file cho hai phiên bản image

Tạo `compose.yaml` trong thư mục `graceful-update-lab-005`:

```yaml
name: graceful-update-lab-005

services:
  api:
    image: graceful-update-lab-005:${IMAGE_TAG:-v1}
    build:
      context: .
      dockerfile: Dockerfile
      args:
        APP_VERSION: "${IMAGE_TAG:-v1}"
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s
    ports:
      - "127.0.0.1:18095:8080"
    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.mjs"]
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 5s
    restart: "no"
```

Dòng `IMAGE_TAG` dùng **Compose variable interpolation**; chọn giá trị bằng environment của lệnh Compose tại thời điểm chạy. Project dùng **một replica** và cổng loopback host, nên **không minh họa zero-downtime**. Nếu Docker Engine remote, địa chỉ loopback thuộc **daemon host**, không phải máy CLI; lab này giả định local Engine.

### 12.2 .dockerignore

```dockerignore
.git
node_modules/
.env
.env.*
secrets/
backups/
*.pem
*.key
*.log
```

Loại file không cần thiết/nhạy cảm khỏi build context. Không đặt token vào `ARG`, `ENV`, code sample hoặc logs.

### 12.3 Preflight

Trong thư mục lab:

```bash
docker context show
docker version
docker compose version
docker compose config --quiet
docker compose config --services
```

Kiểm tra port TCP `18095` chưa có listener không thuộc bạn. Nếu có, dùng port lab khác đồng bộ trong YAML và curl. Không xóa container service đang dùng port trên một Engine chung.

### 12.4 Build và chạy v1

```bash
IMAGE_TAG=v1 docker compose build api
IMAGE_TAG=v1 docker compose up -d --no-build api

docker compose ps
curl -i http://127.0.0.1:18095/ready
curl -i http://127.0.0.1:18095/
```

Kỳ vọng `/ready` HTTP 200, `/` body chứa `version=v1`. Nếu lần đầu Docker cần pull base image, phải có registry access. `--no-build` bảo đảm bước `up` sử dụng image đã build trong lab; yêu cầu Compose CLI hỗ trợ tùy chọn này.

Kiểm tra container image ID:

```bash
docker inspect \
  --format '{{.Image}}' \
  "$(docker compose ps -q api)"
```

Ghi nhận giá trị làm bằng chứng **container v1** sử dụng image nào; đây là **local image ID**, không mặc định giống registry manifest digest.

### 12.5 Build v2 trước khi chuyển traffic

```bash
IMAGE_TAG=v2 docker compose build api
docker image ls graceful-update-lab-005
```

Điều quan trọng: build image v2 **không tự recreate container v1**. Lần này `APP_VERSION` đổi thành `v2`, image tag v2 được tạo, nhưng request `/` vẫn dự kiến trả `version=v1` cho đến khi chạy `up` đúng config.

Không dùng `docker compose restart` để thay image; nó restart container đang có.

### 12.6 Quan sát một request chậm khi Compose recreate

Trên POSIX shell của máy lab, chạy một đoạn liên tục:

```bash
# Tạo request /slow đang xử lý trong container v1.
curl --no-buffer -sS \
  http://127.0.0.1:18095/slow > slow-response.txt &
REQ_PID=$!

# Đợi 1 giây để request bắt đầu, sau đó thay bằng image v2.
sleep 1
IMAGE_TAG=v2 docker compose up -d --no-build api

# Chờ request phía client hoàn tất (hoặc lỗi); xem kết quả.
wait "$REQ_PID"
cat slow-response.txt

# Kiểm tra app version hiện tại.
curl -i http://127.0.0.1:18095/
```

**Kỳ vọng trong điều kiện lab khỏe:**

- Khi Compose dừng v1, Node nhận SIGTERM, không nhận connections mới, đợi `/slow` của v1 hoàn tất trong **12 giây**.
- App v1 in log start/drain/complete, rồi thoát trước grace **30 giây**.
- Compose tạo/chạy v2, `/` trả `version=v2`.
- Trong thời điểm chuyển, client khác **vẫn có thể gặp gián đoạn** vì project chỉ có một backend và Compose không tự điều phối external load balancer.

Kết quả không được bảo đảm nếu request chưa vào app trước khi SIGTERM, port bị chiếm, runtime chậm hoặc CLI/Engine dùng phiên bản/driver khác. Nếu `wait` trả lỗi, không coi đó là thất bại của cú pháp Shell; cần quan sát timeline và trạng thái network/app để hiểu.

### 12.7 Xem logs và trạng thái

```bash
docker compose ps -a
docker compose logs --tail=100 api
docker image inspect \
  --format '{{.Id}}' \
  graceful-update-lab-005:v2
```

**Lưu ý về logs:** sau recreate, container cũ có thể đã bị xóa theo lifecycle Compose nên `docker compose logs` không nhất thiết giữ toàn bộ logs v1. Khi muốn điều tra chính xác, thu logs ra **logging backend tập trung** hoặc theo dõi từ trước; đừng coi absence of old logs là bằng chứng signal handler không chạy.

Nếu có quyền trong lab, có thể mở một terminal chạy `docker events` với filter theo container/project để ghi stop/die/create/start timeline, nhưng cần hiểu output events là **mô tả vòng đời Engine**, không tự chứng minh transaction ở app đã commit.

### 12.8 Thử dừng mềm chủ động

Khi v2 đang chạy:

```bash
docker compose stop api
docker compose ps -a
```

Node nhận stop signal, bắt đầu graceful shutdown và thoát khi không còn requests, thay vì phải đợi hết 30 giây. Sau đó có thể khởi động lại container hiện tại:

```bash
docker compose start api
curl -i http://127.0.0.1:18095/ready
```

`start` dùng container đã tồn tại, **không phải deploy image v3**. Để test SIGKILL/OOM scenarios, chỉ dùng VM lab và scenario recovery riêng, không dùng `docker kill` trên service có dữ liệu thật.

### 12.9 Vì sao lab này không chứng minh zero-downtime?

Vì một container/ngõ vào:

- Không có replica v2 ready **trước** khi v1 stop.
- Không có external LB chuyển request mới tới v2 trước khi dừng v1.
- Port `18095` được publish theo lifecycle container standalone.
- Healthcheck có thể báo v2 healthy nhưng không tự duy trì availability cho các kết nối trong khoảng chuyển.

Lab chứng minh **SIGTERM handling và in-flight draining**, không phải một rollout không gián đoạn. Với yêu cầu zero-downtime thực tế, cần nhiều replicas/blue-green hoặc Swarm/other orchestration + LB/readiness phù hợp.

### 12.10 Dọn đúng project lab

```bash
docker compose down
```

Không có named volumes trong lab này. Nếu không cần giữ hai images nữa và đã xác minh chúng không được container nào khác tham chiếu:

```bash
docker image rm graceful-update-lab-005:v1
docker image rm graceful-update-lab-005:v2
```

Không dùng `docker system prune -a --volumes` trên một Engine chia sẻ. `slow-response.txt` là dữ liệu giả, có thể giữ để so sánh hoặc xóa theo quyền sở hữu của thư mục lab.



## 13. Docker Swarm: rolling update với start-first và stop-first

### 13.1 Vì sao Swarm khác Compose standalone?

Docker Swarm quản lý **services** và **tasks** trên các nodes. Một service replicated có thể có nhiều tasks; khi cập nhật image/service spec, Swarm có **rolling-update policy** để thay từng nhóm tasks thay vì luôn thay toàn bộ cùng lúc.

Một số trường quan trọng:

- `deploy.replicas`: số task mong muốn.
- `deploy.update_config.parallelism`: số tasks được cập nhật đồng thời theo policy.
- `deploy.update_config.delay`: khoảng trễ giữa các nhóm cập nhật.
- `deploy.update_config.order`: `stop-first` hoặc `start-first`.
- `deploy.update_config.failure_action`: khi update thất bại, pause/continue/rollback theo khả năng Swarm.
- `deploy.update_config.monitor`: khoảng giám sát failures sau update theo Swarm update semantics.
- `deploy.rollback_config`: chiến lược thay tasks khi rollback.
- `stop_grace_period`: khoảng thời gian container được phép hoàn tất stop trước cưỡng bức.

Các trường trong **Stack file** phải nằm ở nơi phù hợp với cú pháp được `docker stack deploy` hỗ trợ. Docker Compose local và Docker Stack **không có cùng mọi tính năng**; kiểm tra công cụ/version và thực tế `docker service inspect`.

### 13.2 Stop-first

```mermaid
sequenceDiagram
    participant O as Swarm scheduler
    participant A as Task v1
    participant B as Task v2
    O->>A: Stop v1 (SIGTERM theo stop policy)
    A->>A: Drain in-flight work
    A-->>O: Exit hoặc hết grace
    O->>B: Tạo task v2
    B-->>O: Startup, health
    Note over A,B: Có khoảng trống backend nếu chỉ 1 replica
```

**Stop-first** thường là mặc định trong nhiều cấu hình Swarm: ngừng old task trước khi khởi tạo replacement task trong update group.

Ưu điểm:

- Không cần hai tasks cùng lúc trên một node cho update group đó.
- Phù hợp với một số service giữ exclusive resource/host port.
- Dễ giữ **một active writer** ở một node nếu ứng dụng được thiết kế đúng.

Nhược điểm:

- Với **một replica**, có thể có downtime cho tới khi task mới ready.
- Với nhiều replicas, parallelism/tải backend phải được chọn để còn capacity.
- Không tự bảo vệ in-flight requests nếu app không drain.

### 13.3 Start-first

```mermaid
sequenceDiagram
    participant O as Swarm scheduler
    participant A as Task v1
    participant B as Task v2
    O->>B: Tạo task v2 trước
    B-->>O: Task chạy, qua checks theo cơ chế Swarm
    O->>A: Yêu cầu dừng v1
    A->>A: Xử lý SIGTERM / drain
    A-->>O: Exit hoặc hết grace
    Note over A,B: Có một khoảng v1 và v2 cùng tồn tại
```

**Start-first** tạo replacement task trước khi stop old task theo update strategy. Nó hữu ích cho nhiều dịch vụ stateless với **ingress routing** và đủ resources.

Tuy nhiên:

- **Start-first không tự có nghĩa LB đã test sâu và công nhận v2 ready ở tầng nghiệp vụ**.
- Trong khoảng overlap, hai phiên bản có thể nhận traffic hoặc chạy background jobs.
- Cần memory/CPU/network headroom cho old và new tasks.
- Nếu app có **fixed host-published port** trên node, task v2 có thể không đặt được vì old task còn giữ port.
- Một app dùng một mounted block device/DB writer độc quyền có thể không cho hai instances cùng hoạt động.
- Healthcheck chỉ là một tín hiệu; cần business smoke checks và traffic policy khác khi SLO cao.

### 13.4 Một replica với start-first chưa chắc zero downtime

Với service có đúng một replica và một published ingress port, `start-first` có thể giảm khoảng trống backend so với `stop-first`. Nhưng nếu app v2 `running` trước khi cache warm-up/migrations xong, Swarm hoặc proxy có thể đưa request đến v2 quá sớm.

**Giải pháp:** thiết kế startup/readiness đúng, healthcheck có ý nghĩa, kế hoạch prewarm, retry/timeouts hợp lý và LB traffic gates khi cần. Không tự dán nhãn "zero-downtime" chỉ vì Stack có `order: start-first`.

### 13.5 Update monitoring không phải synthetic business QA

Cấu hình:

```yaml
deploy:
  update_config:
    monitor: 30s
    failure_action: rollback
```

có thể giúp Swarm phản ứng khi tasks update thất bại theo dấu hiệu mà Swarm quan sát được. Nhưng một phiên bản có thể không crash, healthcheck vẫn pass, trong khi thanh toán lỗi hoặc latency tăng gấp 5 lần.

Vì thế cần thêm **external monitoring, synthetic transactions, manual/automated approval gates** cho business quality. `failure_action: rollback` không thay thế logic phát hiện sai nghiệp vụ và không tự đảo migration dữ liệu.

## 14. Stack file mẫu kết hợp graceful stop và rolling update

### 14.1 Cấu hình đầy đủ mang tính tham khảo

Giả sử ứng dụng Node trong lab đã được build, scan/test và **push tới registry mà mọi Swarm node truy cập được**. Một Stack file dạng:

```yaml
version: "3.8"

services:
  api:
    # Thay placeholder bằng digest của image thực đã được kiểm thử.
    image: registry.example.invalid/team/graceful-api@sha256:<approved-manifest-digest>

    ports:
      - target: 8080
        published: 18096
        protocol: tcp
        mode: ingress

    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s

    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.mjs"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s

    deploy:
      mode: replicated
      replicas: 3

      update_config:
        parallelism: 1
        delay: 8s
        order: start-first
        failure_action: rollback
        monitor: 40s
        max_failure_ratio: 0

      rollback_config:
        parallelism: 1
        delay: 5s
        order: stop-first
        monitor: 40s

      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3

      resources:
        reservations:
          cpus: "0.25"
          memory: 128M
        limits:
          cpus: "1.0"
          memory: 512M

    networks:
      - app_net

networks:
  app_net:
    driver: overlay
```

**Không chạy nguyên file này:** registry domain và digest đều là placeholders; cần environment được cấp quyền, images phù hợp OS/CPU, overlay networking và resource headroom. Docker Stack sử dụng parser/model triển khai của Swarm; một số Compose spec features có thể không được hỗ trợ đồng nhất giữa versions, vì vậy cần kiểm tra trường nào thật sự được áp vào service spec.

### 14.2 Ý nghĩa của các cổng kiểm soát

| Trường | Điều nó kiểm soát | Không tự kiểm soát |
| --- | --- | --- |
| `replicas: 3` | Desired count của service | Traffic chỉ tới tasks app-ready |
| `parallelism: 1` | Tốc độ thay từng nhóm task | Business validation giữa các nhóm |
| `delay: 8s` | Khoảng trễ giữa update groups | Tự đợi hết mọi request |
| `order: start-first` | New task được tạo trước old task stop | Không có downtime tuyệt đối |
| `failure_action: rollback` | Phản ứng theo Swarm task failure criteria | Rollback DB migrations |
| `monitor` | Cửa sổ quan sát failure theo update mechanism | Không đo đầy đủ 5xx/latency/transactions |
| `stop_grace_period: 30s` | Cho old task thời gian stop | Không tự báo external LB drain |
| `healthcheck` | Probe từ trong container | Không là end-to-end readiness/edge routing |
| `resources` | Reservation/limit theo scheduler/runtime | Không tự cấp thêm CPU/RAM khi overlap |
| `mode: ingress` | Service published port qua Swarm routing mesh | Không là HTTP L7 proxy/TLS |

### 14.3 Kiểm tra cấu hình đang có

Trên **manager được phép** sau khi deploy thật:

```bash
docker service inspect \
  --pretty <verified-service-name>

docker service inspect \
  --format '{{json .Spec.UpdateConfig}}' \
  <verified-service-name>

docker service inspect \
  --format '{{json .Spec.TaskTemplate.ContainerSpec}}' \
  <verified-service-name>
```

Đây là các lệnh **quan sát**, nhưng output đầy đủ từ service spec có thể có thông tin cấu hình nội bộ; tránh đăng raw inspect chứa sensitive metadata. Nếu Stack YAML nói 30s mà runtime không có, phải xác minh parser/Engine version, service thực và cách deployment đã được thực hiện.

### 14.4 Có những trường hợp không nên dùng start-first

- Service được thiết kế **single writer** mà không có leader election/transaction fencing.
- Host-mode publishing dùng **fixed port** không cho old/new tasks cùng node.
- Host không đủ CPU/memory cho hai phiên bản cùng lúc.
- External dependency giới hạn số connections hoặc licenses nghiêm ngặt.
- Schema migration chưa cho phép chạy v1 và v2 song song.
- Background tasks có tác dụng một lần nhưng không có deduplication.
- Storage/network volume không hỗ trợ hai containers cùng attach/write.

Khi gặp các tình huống này, có thể dùng stop-first với maintenance window, áp blue-green ở lớp khác, dùng leader/lock hoặc thiết kế ứng dụng lại. Đừng hy sinh data correctness chỉ để tránh một vài giây gián đoạn.

## 15. Lab C — Quan sát rolling update và stop grace trên Swarm lab (tùy chọn)

**Mục tiêu:** thực hành Swarm cập nhật 3 replicas theo `parallelism=1` với `start-first` và container xử lý SIGTERM. Lab **không đo production SLO** và chỉ làm khi có Swarm lab riêng cùng registry được cấp quyền.

### 15.1 Điều kiện và chuẩn bị

Cần:

- Linux Swarm cluster lab một hoặc nhiều nodes, có manager và đủ resources để chạy **cả old/new tasks** trong khoảng overlap.
- Ingress published TCP port `18096` chưa được dùng và được firewall giới hạn trong mạng lab.
- Registry có hai images ứng dụng Node ở mục 11, ví dụ `graceful-api:v1` và `graceful-api:v2`, **được push đúng digest** để mọi nodes pull được.
- Có thể truy vấn healthcheck/logs và biết image digest của từng version.
- Quyền thay services trong **cluster lab thuộc sở hữu**; không thử trên Swarm production/shared.

Không dùng `docker swarm init`/`leave --force` trên cluster đang chạy workloads khác. Không lấy image tag từ local image store của manager rồi kỳ vọng workers tự có image đó.

### 15.2 Tạo bản cấu hình triển khai

Thay placeholder `image:` trong Stack mẫu của mục 14 bằng **manifest digest v1 thực** đã được quét và kiểm thử. Đặt project/stack name riêng, ví dụ:

```text
graceful-stack-lab-005
```

Trên manager lab:

```bash
docker stack deploy \
  -c stack.yml \
  graceful-stack-lab-005

docker stack services graceful-stack-lab-005
docker stack ps graceful-stack-lab-005
```

Đợi service có đủ replicas; xem `docker service ps --no-trunc` nếu task không pull được image, port conflict hoặc thiếu resources.

### 15.3 Ghi nhận baseline v1

```bash
docker service ls
docker service ps --no-trunc graceful-stack-lab-005_api

docker service inspect \
  --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' \
  graceful-stack-lab-005_api

docker service inspect \
  --format '{{json .Spec.UpdateConfig}}' \
  graceful-stack-lab-005_api
```

So sánh image spec với digest đã phê duyệt. Trên mỗi node/task, có thể xác minh local image ID theo nhu cầu; **không đánh đồng local config image ID với registry manifest/index digest**.

### 15.4 Triển khai v2 có controlled rollout

Cập nhật `image:` trong Stack file **tại môi trường lab** sang digest v2 đã được duyệt, sau đó:

```bash
docker stack deploy \
  -c stack.yml \
  graceful-stack-lab-005

docker service ps --no-trunc graceful-stack-lab-005_api
docker service ls
```

Swarm thay tasks theo update_config. Quan sát task histories/desired states và new image references. Với `parallelism: 1` và `order: start-first`, kỳ vọng từng update group được xử lý, old/new tasks có thể overlap.

Một cách khác trong lab là dùng `docker service update --image <approved-digest-ref> ...`, nhưng thay qua Stack giữ **cấu hình khai báo là source of truth**. Nếu dùng CLI update rồi không sửa Stack file, lần deploy Stack sau có thể ghi đè thay đổi.

### 15.5 Theo dõi lỗi thực tế

Trong terminal quan sát:

```bash
docker service ps --no-trunc graceful-stack-lab-005_api
docker service inspect --pretty graceful-stack-lab-005_api
docker service logs --tail 100 graceful-stack-lab-005_api
```

`docker service logs` chỉ khả dụng với logging drivers được Swarm hỗ trợ cho lệnh này; tùy runtime nên dùng centralized logging. Nếu các task cũ đã dừng và bị garbage-collected theo task history retention, không tự kết luận chúng không nhận SIGTERM chỉ vì logs không còn trong CLI.

Quan sát:

- Có giai đoạn v1 và v2 cùng chạy hay không?
- Mỗi lần có bao nhiêu tasks bị thay?
- Có task nào failed/rollback vì health/startup/resource không?
- Requests chậm có bị ngắt hay được drain?
- Sau rollout, tất cả active tasks dùng v2 chưa?
- Khi ngừng v1, có kết quả client errors/5xx tăng không?

### 15.6 Không giả định task history là business acceptance

Task update có thể hoàn tất theo Swarm, nhưng client bên ngoài vẫn báo lỗi nếu:

- Cache warm-up lâu hơn health/start period.
- DB migration không tương thích.
- Proxy vẫn route old task ở giai đoạn draining.
- Long-lived stream bị ngắt không có reconnect.
- Session chỉ nằm trong RAM của v1.
- Code v2 trả sai business data dù healthcheck HTTP 200.

Kết hợp **synthetic requests, error rate, latency, events và DB state** để kiểm định chất lượng triển khai.

### 15.7 Dọn riêng stack lab

Sau khi xác minh stack name đúng và không có dữ liệu phải giữ:

```bash
docker stack rm graceful-stack-lab-005
docker stack services graceful-stack-lab-005
```

Việc gỡ Stack có thể xử lý bất đồng bộ; chờ tasks/networks được tháo đúng. Không gọi `docker swarm leave --force` hoặc `docker system prune -a --volumes` để dọn một stack thử nghiệm.

## 16. Phối hợp reverse proxy và load balancer để drain traffic

### 16.1 Tầng L4/L7 làm gì trong lúc release?

Một **L4 load balancer** thường điều phối các TCP connections tới backends theo health status/policy. Một **L7 proxy** hiểu HTTP, có thể làm path/host routing, TLS termination, retries, timeouts, connection draining và header normalization.

Swarm ingress routing mesh giúp phân phối kết nối tới service tasks nhưng **không thay thế mọi hành vi L7**. Compose standalone thậm chí không có Swarm routing mesh. Vì vậy cần biết edge nào đang chịu trách nhiệm chuyển traffic trước khi stop container.

### 16.2 Một quy trình pre-drain an toàn hơn

```mermaid
sequenceDiagram
    participant D as Deployment controller
    participant LB as External LB
    participant OLD as v1
    participant NEW as v2
    D->>NEW: Start new process, prewarm
    NEW-->>D: Business readiness PASS
    D->>LB: Add v2 backend / enable v2 route
    LB-->>D: v2 health and route confirmed
    D->>LB: Mark v1 draining/remove new traffic
    LB-->>D: Existing connections drained or deadline
    D->>OLD: Graceful stop signal
    OLD->>OLD: Flush, ack, close pools
    OLD-->>D: Exit / release
```

Thứ tự phải phù hợp hạ tầng và update policy; không có một lệnh duy nhất thực hiện đúng mọi bước cho mọi LB.

**Nếu dùng Swarm routing mesh nội bộ**, external LB chỉ biết các Swarm nodes chứ không biết cụ thể từng task. Khi đó "loại v1 backend" có thể yêu cầu cơ chế orchestrator/proxy nội bộ hoặc phiên bản xanh-lam tách thành **hai services** để điều khiển route. Không được mô tả như thể edge LB trỏ thẳng một IP task Swarm mà không có cách quản lý/discovery.

### 16.3 Sticky session và state theo connection

Nếu app dùng:

- WebSocket hoặc server-sent events.
- HTTP/2 multiplexing hay gRPC streaming.
- Session state trong RAM của một replica.
- Long polling và chunked uploads.

thì drain phải biết thời lượng/khả năng chuyển kết nối. Có thể cần:

1. Phát tín hiệu ứng dụng ở tầng protocol (ví dụ WebSocket close code phù hợp).
2. Client reconnect và resume bằng cursor/event ID.
3. Shared session store hoặc stateless auth token.
4. Drain timeout có giới hạn và close stale connections.
5. Metrics active connections by backend.
6. Retry policy không nhân đôi lệnh ghi.

**Không giả định tăng stop grace sẽ giữ WebSocket qua process exit.** Kết nối phải được thiết kế reconnect.

### 16.4 Healthcheck interval và propagation delay

Một external LB probe mỗi 10 giây, cần ba lần fail để loại backend thì có thể vẫn gửi traffic mới trong **hàng chục giây** sau khi app đặt readiness=false. Nếu app gọi `server.close()` ngay khi SIGTERM, các requests đến trong khoảng đó có thể bị reset.

Các biện pháp:

- Thủ tục deregister API của LB trước SIGTERM.
- Pre-drain delay phù hợp health-check propagation/TTL.
- Proxy retry an toàn cho các request idempotent khi backend bị từ chối.
- Có capacity còn lại để nhận load khi rút một backend.
- Theo dõi 5xx và active connections thực, không chỉ health status.
- Test timing khi lỗi host và khi rolling update trong staging.

Không chọn delay cố định 5 giây mà không đo health/propagation thực tế của LB.

### 16.5 DNS cutover và TTL không thay connection draining

Với blue-green deployments dùng DNS, thay DNS record có thể chuyển traffic mới dần theo client cache TTL. Nhưng connections hiện hữu có thể vẫn giữ IP cũ, DNS caches có thể không tuân thủ TTL như kỳ vọng và routing policies khác vẫn tồn tại.

Do đó, **DNS cutover không phải phương pháp drain đủ mạnh cho mọi request/connection**. Nếu cần đảm bảo, quản lý edge backends và timeout/connection behavior ở proxy/LB.

## 17. Tương thích phiên bản và chiến lược triển khai

### 17.1 Rolling, blue-green và canary khác nhau

| Chiến lược | Cách cập nhật | Tác động tới shutdown | Điều kiện quan trọng |
| --- | --- | --- | --- |
| **Recreate** | Dừng v1 rồi tạo v2 | Có downtime nếu một backend | Maintenance window/clients retry |
| **Rolling** | Thay từng nhóm replicas | Drain từng task | Đủ replicas, resource headroom, compatibility |
| **Start-first rolling** | Tạo v2 trước khi dừng v1 | Có overlap v1/v2 | Readiness, duplicate worker prevention |
| **Blue-green** | Chạy hai môi trường/services rồi chuyển traffic | Drain cả blue sau cutover | LB control, data compatibility, chi phí |
| **Canary** | Chuyển một phần traffic tới v2 | Drain old/canary theo kế hoạch | Metrics/gating, route weights, rollback |
| **Feature flag** | Thay đổi hành vi không nhất thiết đổi image ngay | Ít tạo lifecycle stop hơn nhưng vẫn cần phát hành code | Flag safety, config rollout, audit |

Không lầm `docker compose up -d --build` với canary hoặc rolling update. Nó thường là **recreate/update model trên một Engine**, không có logic weighted traffic bằng chính command đó.

### 17.2 Khả năng tương thích ngược là điều kiện của overlap

Trong rolling/start-first, có thể tồn tại:

- v1 API process và v2 API process cùng lúc.
- v1 queue consumer và v2 queue consumer cùng đọc cùng topic.
- Clients cũ và mới gọi chung backend.
- DB schema ở giữa quá trình expand/migrate.
- Events cũ và mới trong cùng queue.
- Cache keys/schema do hai versions cùng sử dụng.

Vì vậy cần **forward/backward compatibility window** cho API, event schema, DB migrations và session formats. Nếu v2 ghi dữ liệu mà v1 không đọc được, rollback về v1 có thể thất bại ngay cả khi image cũ vẫn pull được.

### 17.3 Database migration theo expand-contract

Ví dụ an toàn hơn thay tên cột trực tiếp:

```text
Release A:
  - Thêm cột mới nullable, giữ cột cũ
  - v1 vẫn hoạt động

Release B:
  - v2 có thể đọc dữ liệu cũ và mới
  - Dual-read/write hoặc backfill theo kế hoạch được review

Migration job:
  - Backfill dữ liệu từng batch, không khóa bảng dài
  - Kiểm tra số bản ghi, invariants và replica lag

Release C:
  - Tất cả clients/workers đã dùng schema mới
  - Sau rollback window mới loại bỏ cột cũ
```

Không phải hệ thống nào cũng cần dual-write; cách cụ thể phải xét DB/ORM/transaction semantics và tác động dữ liệu. Quan trọng là tránh migration phá tương thích đúng lúc v1 và v2 cùng chạy.

### 17.4 HTTP API compatibility

Khi rolling update:

- Giữ endpoint cũ đủ lâu để clients cũ hoạt động.
- Có phiên bản payload/contract phù hợp.
- Không thay semantics của idempotency keys.
- Không đổi format session/cookie khiến users bị logout hàng loạt nếu không có kế hoạch.
- Kiểm tra mixed-version behavior với load balancer chọn bất kỳ replica.
- Đảm bảo v2 vẫn hiểu events/request từ v1 trong một thời gian.

Nếu deployment có request/stream dài, version nào xử lý nó phải có thể hoàn tất mà không bị backend mới/DB schema phá giữa chừng.

### 17.5 Các services stateful cần trình tự riêng

Với database, broker, search cluster hoặc replicated stateful workload, Rolling update Docker container chỉ là **một phần**. Các hệ thống này thường có:

- Protocol/replication compatibility giữa versions.
- Leader election/quorum và membership changes.
- Persisted schema/storage format.
- Recovery sequence và snapshot/WAL/backups.
- Lưu lượng replication/compaction bất thường khi node mới vào cluster.

Không áp một policy `start-first, replicas=3` cho DB chỉ vì nó tốt cho HTTP stateless API. Mỗi backend cần quy trình upgrade chính thức và restore drill.

## 18. Kiểm soát artifact, config và secrets khi chuyển phiên bản

### 18.1 Dùng image digest làm nguồn phát hành

Một pipeline nên ghi rõ:

```text
source commit -> CI tests -> build image -> SBOM/scan
   -> registry manifest digest -> deploy config
   -> running container/task image verification
```

Không dùng `latest` làm bằng chứng phiên bản đang chạy. Một tag có thể trỏ tới manifest khác sau khi CI kết thúc; với multi-platform images, một index digest có thể trỏ tới nhiều platform-specific manifests.

Dùng **digest đã phê duyệt** trong deployment record, đối chiếu đúng cấp registry manifest/index và local image ID khi kiểm tra runtime.

### 18.2 Không cấp secrets cho app cũ lâu hơn cần thiết

Trong thời gian v1/v2 overlap:

- App v1 có thể giữ DB sessions/credentials cũ.
- App v2 có thể cần new credentials hoặc rotated certificates.
- Rollback có thể phụ thuộc credential cũ còn hợp lệ.
- Secret manager rotation có thể cắt v1 trước khi drain xong.

Thiết kế rotation/rollout theo thứ tự: support new/old credential window nếu policy cho phép, cập nhật consumers, verify rồi revoke credential cũ, không duy trì key cũ vô hạn. Không in secrets qua environment/logs khi debug signal.

### 18.3 Docker config changes có thể cần recreate

Thay `stop_grace_period`, `healthcheck`, `USER`, capabilities, mounts hoặc network có thể cần thay container. `docker compose restart` chỉ restart container hiện hữu, **không phải áp model mới**.

Vì vậy trước deploy, kiểm tra:

- CI-generated Compose/Stack model được review.
- Image digest và platform.
- Runtime user/UID/GID cho volumes.
- Stop signal/grace đang có thật trong container/task spec.
- Healthcheck readiness behavior.
- Proxy/network/port exposure và tài nguyên.
- Secrets đều được cấp từ nguồn tin cậy.

### 18.4 Data volume vẫn là nguồn riêng với image

Một image cập nhật có thể thay owner/working directory hoặc đường dẫn lưu dữ liệu. Khi recreate, volume cũ vẫn có dữ liệu nhưng app mới không đọc được vì permission/path/schema không tương thích.

Không sửa bằng `chmod -R 777` hoặc xóa volume rồi tạo mới. Cần xem mounts thực tế, UID/GID, SELinux labeling, DB migration và backup trước khi tiếp tục rollout.

### 18.5 Lỗi supply-chain có thể làm shutdown/recovery thất bại

Một image base mới có thể đổi:

- Runtime signal handling hoặc init behavior.
- System libraries/TLS defaults.
- CA certificates và DB connection behavior.
- PID 1/entrypoint từ upstream base.
- Architecture/platform compatibility.
- File permissions và default user.
- Process memory footprint.

Test dừng mềm phải chạy lại **với artifact phiên bản mới**, không chỉ unit-test signal handler trên source cũ. Security patch đáng được phát hành, nhưng vẫn cần xác minh tương thích và khả năng rollback.

## 19. Rollback, fail-forward và phục hồi sau deploy lỗi

### 19.1 Rollback thực chất phải khôi phục những gì?

Một rollback có thể cần:

1. Xác định image digest trước đó vẫn được phép triển khai.
2. Đảm bảo schema/data còn tương thích.
3. Chuyển LB/route từ v2 về v1 nếu cần.
4. Dừng mềm những tasks v2 có in-flight work.
5. Tạo/restart tasks v1 từ đúng artifact/config.
6. Kiểm tra integration/business invariants.
7. Xác minh logs/metrics/errors đã hồi phục.
8. Ghi incident timeline và nguyên nhân.

Không tự suy luận `docker compose down` rồi `up` là rollback an toàn nếu database đã có migration hoặc data writes của v2.

### 19.2 Compose rollback có giới hạn

Trong **lab** dùng hai local image tags:

```bash
# Chỉ mô phỏng rollback image lab nếu app/data cho phép.
IMAGE_TAG=v1 docker compose up -d --no-build api
```

Với production, thay reference bằng **digest v1 đã duyệt** trong deployment source/config; dùng `up` hoặc pipeline rollout phù hợp để recreate container. Kiểm tra runtime image sau áp.

**Compose standalone có thể gây downtime lần nữa khi rollback.** Nếu cần giảm thời gian gián đoạn, kiến trúc blue-green/dual backend sau LB phải có sẵn trước incident.

### 19.3 Swarm rollback theo service update policy

Swarm có các cơ chế rollback khi cập nhật service thất bại theo định nghĩa của Swarm, ví dụ `failure_action: rollback` hoặc lệnh rollback có kiểm soát:

```bash
# Chỉ trên Swarm lab/service được quyền quản trị.
docker service rollback <verified-lab-service>
```

Lệnh rollback xử lý service configuration/task templates theo trạng thái trước đó mà Swarm biết, **không tự đảo DB migrations, message processing hoặc external APIs**. Một rollback tự động có thể được kích hoạt bởi task failure nhưng không bao quát mọi business regression.

Nếu source-of-truth là Stack YAML, phải đồng bộ lại image digest/config đã chọn, tránh lần `stack deploy` sau áp ngược reference mà operator vừa rollback.

### 19.4 Khi nào fix-forward ít rủi ro hơn?

Cân nhắc sửa tiến về phía trước khi:

- DB đã có schema/data không thể rollback nhanh an toàn.
- v2 đã gửi events mà v1 không hiểu.
- Credentials đã rotate và v1 không còn hỗ trợ.
- Lỗ hổng bảo mật trong v1 không còn chấp nhận được.
- Regression ở v2 giới hạn rõ và có hotfix nhanh đã test.
- Rollback gây outage lớn hơn rollback window được phép.

Quyết định phải căn cứ risk/SLO/data invariants, không phải thói quen “mọi lỗi đều rollback”.

### 19.5 Thất bại trong thời gian drain cần phục hồi nghiệp vụ

Nếu task bị SIGKILL khi đang ghi DB hoặc xử lý message:

- DB dùng transaction recovery, nhưng external side effects có thể không được rollback.
- Queue có thể redeliver message sau lease/visibility timeout.
- Client có thể retry request không biết server đã commit chưa.
- Distributed lock/lease có thể cần hết hạn hoặc được chuyển giao.
- Hệ thống cần reconciliation và deduplication.

Đây là lý do idempotency, queues/DB transactions và observability **không thể được thay bằng grace timeout dài**.

## 20. Metrics, logs và test nghiệm thu rollout

### 20.1 Các chỉ số nên quan sát

| Chỉ số | Mô tả | Cần xem khi nào? |
| --- | --- | --- |
| `ready_backends` | Số backend thật có thể nhận traffic | Trước/during/after rollout |
| `inflight_requests` | Requests đang xử lý tại v1/v2 | Khi pre-drain và stop |
| `active_connections` | HTTP/WebSocket/gRPC connections | Khi drain long-lived connections |
| `shutdown_duration_seconds` | Từ SIGTERM đến exit | So với stop grace |
| `forced_termination_count` | Stop timeout/SIGKILL incidents | Điều tra deadline/OOM |
| `request_5xx_rate` | Client errors trong update | Phát hiện downtime/backend gaps |
| `request_latency_p95_p99` | Slowdowns do cold start/capacity | So với baseline |
| `queue_inflight/lag` | Jobs đang chạy và queue backlog | Khi dừng/khởi động consumers |
| `duplicate_job_count` | Replay không idempotent | Sau task failures/rollout |
| `db_connections/transactions` | Connection pool/draining DB state | Trong pre-stop và post-start |
| `running_image_digest` | Artifact đang phục vụ | Xác minh deployment thực |
| `oom/restart_count` | Resource constraints/task churn | Khi start-first overlap |

Chỉ có log "received SIGTERM" chưa chứng minh graceful shutdown hoàn tất. Cần mốc **last work completed, resources closed, exit status** và bằng chứng client/business.

### 20.2 Một shutdown log không có secrets

Ví dụ expected output:

```text
2026-11-30T10:00:00Z version=v1 event=shutdown_received signal=SIGTERM inflight=2
2026-11-30T10:00:04Z version=v1 event=request_finished request_id=fixture-1 inflight=1
2026-11-30T10:00:09Z version=v1 event=request_finished request_id=fixture-2 inflight=0
2026-11-30T10:00:09Z version=v1 event=shutdown_complete duration_ms=9000 exit_code=0
```

Đây là **output minh họa**, không phải dữ liệu đã quan sát trên một hệ thống thật. Không log Authorization headers, database passwords, private keys hoặc raw personal data để debug drain.

### 20.3 Kiểm tra từ client thực ngoài hệ thống

Trong môi trường staging:

- Gửi requests ngắn và chậm ở mức tải có kiểm soát.
- Bắt đầu rollout trong khi còn in-flight requests.
- Đếm response success/errors/retries.
- Test request ghi có idempotency key.
- Test queue job đang chạy/ACK.
- Test WebSocket reconnect hoặc gRPC stream restart.
- Test v1/v2 mixed-version compatibility.
- Test startup fails/healthcheck fails để xem update behavior.
- Test rollout lại từ digest cũ/new theo rollback plan.

**Không mô phỏng lỗi trên production bằng cách kill container đang có dữ liệu thật**, trừ change window/runbook đã được cấp phép riêng.

### 20.4 Kiểm tra daemon và container image hiện thực

Compose:

```bash
docker context show
docker compose ps -a
docker compose logs --tail=100 api
docker inspect --format '{{.Image}}' \
  "$(docker compose ps -q api)"
```

Swarm (manager):

```bash
docker service ls
docker service ps --no-trunc <verified-service>
docker service inspect \
  --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' \
  <verified-service>
```

Đối chiếu với release record. Local image ID, manifest digest và multi-platform index digest **không luôn là cùng một giá trị**, cần so đúng cấp và đúng host/task. Không gửi raw environment/container inspect lên chat công khai.

### 20.5 Phải ghi trạng thái rollback/khả năng khôi phục

Một release record tối thiểu có thể gồm:

```yaml
release_id: "<approved-release-id>"
source_revision: "<git-commit>"
old_image_digest: "<verified-v1-digest>"
new_image_digest: "<verified-v2-digest>"
schema_compatibility: "<review-result>"
deployment_strategy: "rolling-start-first"
stop_signal: "SIGTERM"
stop_grace: "30s"
app_shutdown_deadline: "20s"
lb_drain_policy: "<approved-policy>"
test_outcome: "PASS"
observed_shutdown_duration: "<measured-seconds>"
observed_5xx_rate: "<measured-rate>"
rollback_feasible: "<yes/no + reason>"
owner: "<release-owner>"
```

Các giá trị là **placeholders**, không phải kết quả đo. Nếu rollback không khả thi do migration, điều đó phải được chấp thuận **trước khi phát hành**.

## 21. Bảng sự cố thường gặp khi cập nhật phiên bản và dừng mềm

| Triệu chứng | Nguyên nhân thường gặp | Chẩn đoán | Khắc phục |
| --- | --- | --- | --- |
| Container nhận SIGTERM nhưng không thoát | Handler treo, connection pool không close, long-lived socket | App logs, active handles, stop timeline | Đặt deadline, close resources, sửa handler |
| Container kết thúc ngay khi SIGTERM | App gọi `process.exit()` sớm, không đợi requests | Logs start/finish, client requests | Dùng server.close/drain và hoàn tất in-flight |
| Exit code 137 khi deploy | Forced SIGKILL do timeout hoặc OOM | State.OOMKilled, kernel logs, events | Phân biệt nguyên nhân, sửa grace/capacity |
| Dockerfile CMD shell-form làm app không nhận signal | Shell PID1 không forward | Inspect Entrypoint/Cmd và process tree | Exec-form hoặc exec từ script |
| Đã dùng `init: true` mà vẫn mất request | Init chỉ forward/reap, không viết handler | App shutdown logs | Thiết kế app drain |
| `stop_grace_period` 30s nhưng app chạy 60s | Grace nhỏ hơn công việc dài | Request duration histogram | Checkpoint/async jobs hoặc budget lại |
| SIGTERM tới nhưng LB vẫn route traffic | Health propagation chậm, chưa pre-drain | LB backend metrics/route config | Dỡ route trước stop và chờ drain |
| `/ready` trả 503 nhưng external LB vẫn route | LB không dùng probe đó | LB healthcheck config | Gắn readiness vào LB hoặc control plane |
| Healthcheck pass nhưng API trả 500 | Probe chỉ check process, DB lỗi | Business smoke tests, DB traces | Deep readiness/quality gates |
| Compose `up` gây 502 ngắn | Single container bị recreate, không có spare backend | Timeline stop/start, LB logs | Blue-green/maintenance/retry hoặc Swarm |
| `docker compose restart` vẫn là v1 | Restart container cũ | Image ID, compose config | Build/pull và recreate đúng image v2 |
| `docker compose build` xong khách vẫn gọi v1 | Chưa recreate app container | Runtime container image ID | `up -d` áp image mới |
| `docker compose pull` không vá image app build local | Compose service dùng `build:` | Compose config, image ref | Rebuild từ Dockerfile/base đã vá |
| Docker Compose service còn stopped | Startup/dependency/port issue | `compose ps -a`, logs, port owner | Sửa image/config/ports |
| Swarm `start-first` task mới pending | Thiếu CPU/memory/nodes | `service ps --no-trunc`, resource reservations | Capacity hoặc đổi update strategy |
| Swarm host-mode fixed port xung đột | Old task giữ host port, start-first cần thêm task | Service ports/mode/placement | Stop-first hoặc thay port/LB architecture |
| Swarm `failure_action: rollback` không cứu business bug | Task vẫn healthy, lỗi nghiệp vụ không được Swarm nhận | 5xx/business metrics | External policy gate và rollback thủ công |
| Rollback image vẫn lỗi DB | v2 migration phá tương thích với v1 | Schema/diff/migration record | Expand-contract, restore/fix-forward |
| v1 và v2 cùng chạy cron job | Start-first overlap, thiếu leader/idempotency | Job logs, duplicate events | Leader election/queue/deduplication |
| Một message được xử lý hai lần | ACK sau commit rồi task bị kill | Queue offsets, DB idempotency | Dedupe/outbox/transaction design |
| Một message bị mất | ACK trước side effect, task chết | Queue ACK trace, DB state | ACK đúng thời điểm; recovery mechanism |
| Giao dịch bị ngắt, dữ liệu không nhất quán giữa services | Cross-service operations thiếu saga/idempotency | DB/event traces | Business reconciliation, retry an toàn |
| WebSocket bị rớt khi rollout | Process exit không thể giữ TCP connection | Active sockets, client close events | Close reason, reconnect/resume protocol |
| gRPC stream không phục hồi | Client không retry/reconnect | Stream logs/timeout | Retry/resume theo semantics |
| Healthcheck Node trong lab không chạy | Copy file sai, runtime/path/permissions | Dockerfile COPY, health logs | Kiểm tra image thực và path |
| App bind 127.0.0.1 trong container | Published port không reach target | App listen config | Bind network interface container phù hợp |
| Graceful shutdown bị chậm không ổn định | Socket idle/DB pool không đóng | Active handles, connection metrics | Close idle connections, pool drain |
| CI job timeout giữa deploy | Pipeline timeout nhỏ hơn rollout+grace | CI logs và release timeline | Điều chỉnh budgets/gating |
| Docker service reports replicas đủ nhưng request fail | Backend not actually ready, overlay/LB lỗi | End-to-end curl, network metrics | Chẩn đoán LB/overlay/app từng lớp |
| Swarm update chỉ thay vài tasks | Update paused/failed/placement | `service ps`, update status | Xem task failures, approval/rollback |
| Scale up rồi OOM trong start-first | Overlap vượt memory | Host memory/oom metrics | Reservations/limits/capacity |
| DB mới chưa sẵn sàng, API khởi động sớm | Startup dependency và readiness không khớp | DB health, API connect logs | Retry/backoff, readiness checks |
| Image digest đúng nhưng app config cũ | Container chưa recreate, env cũ | Service spec/Compose model | Áp model đúng, verify config |
| Không thấy log SIGTERM của container v1 | Container old bị xóa/log driver không lưu | Central logging, events | Thu logs trước, logging retention |
| Dừng bằng `docker kill` khiến mất work | SIGKILL không chạy handler | Command/host events | Dùng stop policy; thiết kế crash safety |
| Restart policy kéo app lỗi liên tục | Crash loop, không ready | Restart count/health/events | Fix root cause, không lạm dụng restart |
| Rollback xong error rate vẫn cao | Cache/session/events chưa hồi phục | Edge/app metrics và downstream | Reconciliation và readiness kiểm tra lại |
| Thay `STOPSIGNAL` nhưng runtime không đổi | Chưa recreate container | Docker inspect Config.StopSignal | Recreate với image/config mới |
| Host-port cũ vẫn bị chiếm | Container chưa stop hoặc workload khác | `docker ps`, port owner | Xác minh owner, không kill mù |
| Rolling update được ghi success nhưng user mất session | Session trong RAM của v1 | User session metrics | Shared store/affinity/reconnect |
| TLS cert rotate làm v1 ngừng phục vụ trước khi drain | Credential cũ bị revoke sớm | Auth handshake logs | Rotation window theo deployment plan |
| Production traffic chuyển lại quá sớm | Warm-up/DB health chưa thực sự đạt | Synthetic tests, p95/p99 | Gate cutover theo readiness/business |
| Downstream giới hạn DB connections bị quá tải | v1/v2 overlap mở hai pool | DB connection count | Giảm pool, capacity planning cho overlap |

### 21.1 Phân biệt hai loại lỗi dễ bị trộn

**Lỗi lifecycle/shutdown**: xuất hiện quanh SIGTERM, stop timeout, process exit, task replacement, mất kết nối cũ.

**Lỗi ứng dụng/phiên bản**: xuất hiện ngay cả khi container mới đã ready, ví dụ schema sai, feature flag, dependency hoặc response contract đổi.

Hai loại có thể đồng thời xảy ra, nhưng cách sửa khác: tăng grace không chữa SQL sai; rollback code không tự khôi phục request đã bị mất hoặc transaction đã commit.

### 21.2 Khi thấy exit 137, đừng chẩn đoán theo một con số

Dòng điều tra:

1. Có sự kiện `docker stop`/Compose recreate/Swarm update không?
2. App có log nhận SIGTERM không?
3. Stop timeout cấu hình thực là bao nhiêu?
4. Container có `OOMKilled=true` không?
5. Kernel/container logs có OOM event không?
6. CPU/memory usage trước stop có bất thường?
7. Graceful handler còn active work/handles nào?
8. Có host/daemon shutdown hoặc external kill signal khác?

Chỉ sau khi phân biệt nguyên nhân mới quyết định đổi `stop_grace_period`, sửa app shutdown hoặc tăng resource limits.

## 22. Runbook triển khai và phục hồi có kiểm soát

### 22.1 Giai đoạn A — Chuẩn bị trước deployment

```text
[ ] A1. Xác minh đúng Docker Engine/context và environment
[ ] A2. Có image v2 digest, source revision, scan/test và release approval
[ ] A3. Biết v1 digest, phương án rollback, thời hạn giữ image
[ ] A4. Đã review schema/data/event/API compatibility v1-v2
[ ] A5. Có backup/restore plan nếu cập nhật đụng dữ liệu bền vững
[ ] A6. Có SLO downtime/error và phương án bảo vệ người dùng
[ ] A7. Có đủ CPU/RAM/ports cho overlap nếu start-first/blue-green
[ ] A8. App xử lý SIGTERM, có grace budget và hard deadline
[ ] A9. LB/proxy readiness/draining/retry/connection timeouts rõ
[ ] A10. Worker queue ACK/retry/idempotency và scheduled jobs rõ
```

### 22.2 Giai đoạn B — Áp phiên bản mới

**Compose single-host**:

```text
1. Build/pull image v2, kiểm tra artifact digest.
2. Chuyển external traffic vào maintenance/alternate backend nếu cần.
3. Drain công việc v1 theo metrics/endpoint runbook.
4. Chạy docker compose up -d với model v2.
5. Kiểm tra health, image ID, HTTP/DB/worker smoke tests.
6. Mở traffic tới v2; theo dõi error và latency.
```

**Swarm replicated service**:

```text
1. Push digest v2 vào registry accessible bởi mọi nodes.
2. Apply stack/service spec có update_config phù hợp.
3. Theo dõi từng update group (desired/running tasks, image).
4. Gating bằng health/metrics/business checks theo policy.
5. Đảm bảo old tasks drain và có strategy cho long-lived connections.
6. Hoàn tất rollout, xác minh tất cả active tasks dùng v2.
```

Đây là **runbook ở mức kiến trúc**. Chưa thay bằng một lệnh thực thi trên production; mỗi môi trường có owner, LB, registry và quyền riêng.

### 22.3 Giai đoạn C — Phát hiện regression

Nếu 5xx/latency/duplicate jobs tăng:

1. Tạm dừng rollout/canary nếu cơ chế cho phép.
2. Đảm bảo giữ evidence: image digests, logs, request IDs, metrics.
3. Phân biệt network/health/traffic drain với lỗi code/schema.
4. Kiểm tra compatibility của dữ liệu đã ghi và migrations.
5. Quyết định rollback hay fix-forward cùng owner/incident commander.
6. Bảo vệ dữ liệu trước khi đổi schema/restore.
7. Không xóa volume hoặc `docker system prune` để “reset” app.
8. Theo dõi trạng thái sau remediate và ghi timeline.

### 22.4 Giai đoạn D — Xác minh hậu triển khai

```text
[ ] D1. Tất cả running containers/tasks được xác minh image v2
[ ] D2. Readiness và business smoke tests PASS
[ ] D3. Old tasks không còn nhận công việc mới
[ ] D4. In-flight work cũ đã hoàn tất hoặc recover được
[ ] D5. Không có tăng đáng kể HTTP errors/connection resets
[ ] D6. Queue backlog/duplicate job metrics ổn định
[ ] D7. DB transaction/replication/migration trạng thái đúng
[ ] D8. Latency, CPU/RAM và network nằm trong ngưỡng SLO
[ ] D9. Backup, logs, monitoring vẫn hoạt động
[ ] D10. Rollback/fix-forward decision và release record hoàn chỉnh
```

**Definition of done:** ứng dụng **phục vụ phiên bản được duyệt**, công việc cũ được kết thúc/khôi phục theo nghiệp vụ, error budget còn chấp nhận được và có bằng chứng hậu kiểm. Không đóng ticket chỉ vì CLI báo `done`.

## 23. Bảo mật và ranh giới quản trị trong shutdown/deploy

### 23.1 Tín hiệu stop phải được gửi từ quyền đúng

Người có quyền điều khiển Docker Engine thường có thể dừng/xóa container và thay image/services. Trên Linux rootful, quyền Docker API rất mạnh, nên pipeline deploy phải có **identity riêng với quyền có phạm vi** hoặc isolated runner; không giao production Docker socket cho PR build không tin cậy.

### 23.2 Không dùng debugging làm lộ cấu hình

Trong lúc sự cố deploy:

- `docker inspect` có thể hiển thị environment/host paths và secret-related metadata.
- `docker compose config` có thể nội suy environment values chứa credentials.
- Logs có thể chứa Authorization headers, connection strings, payloads.
- `env` hoặc shell tracing `set -x` có thể in bí mật.
- Config release có thể chứa network topology/private hostnames.

Chỉ trích xuất trường cần thiết và dùng kênh thu thập có kiểm soát. Khi cần credential mới cho v2, lấy từ secret manager, không lưu password trong Dockerfile `ARG` hoặc CI logs.

### 23.3 Grace period dài tạo rủi ro gì?

Một app lỗi có thể giữ connection/locks quá lâu trong khi deployments tiếp tục, làm:

- Tăng số phiên bản cùng hoạt động và consumption của CPU/RAM.
- Giữ DB locks/transactions.
- Trì hoãn security patch khẩn cấp.
- Kéo dài thời gian sử dụng credential cũ.
- Làm cạn deployment timeout/CI slots.
- Che hung shutdown handlers.

Cần **đo thực tế** và đặt upper bound. Graceful shutdown là một giao thức có deadline, không phải quyền chạy mãi.

### 23.4 Security patch cần cùng tiêu chuẩn rollout

Nếu bản vá ở base image/runtime, cùng source code có thể tạo artifact khác. Hãy xác minh:

- Base image và package fixed versions theo advisory.
- SBOM/vulnerability scan phù hợp image digest và platform.
- Startup/healthcheck và signal handling vẫn hoạt động.
- Rollback không trở lại image có CVE không chấp nhận được nếu thiếu đánh giá rủi ro.
- Secrets/certificates/mount permissions tương thích.

Không đánh đổi bảo mật lấy zero-downtime được tuyên bố mà chưa kiểm thử.

### 23.5 Không phát triển “tắt tất cả” khi đụng sự cố

Những phản ứng cần tránh:

```bash
# CÁC LỆNH SAU KHÔNG PHẢI RUNBOOK TRIỂN KHAI AN TOÀN MẶC ĐỊNH:
docker kill <prod-container>
docker compose down --volumes
docker system prune -a --volumes
```

`docker kill` có thể bỏ qua cleanup; `down --volumes` hoặc `system prune --volumes` có thể đụng dữ liệu cần giữ. Một incident deployment cần **thu hẹp phạm vi và bảo vệ dữ liệu**, không phải xóa dữ liệu để làm CLI báo xanh.

## 24. Checklist và câu hỏi tự kiểm tra

### 24.1 Checklist kỹ thuật cho Dockerfile và app

- [ ] Dùng exec-form `CMD`/`ENTRYPOINT` hoặc wrapper có signal forwarding đúng.
- [ ] Ứng dụng thật sự nhận `SIGTERM` hoặc stop signal tương ứng.
- [ ] Có trạng thái `draining`/`ready=false` và ngừng nhận công việc mới.
- [ ] Đã thiết kế behavior cho HTTP slow requests, keep-alive và websockets/streams.
- [ ] Graceful handler đợi in-flight requests/jobs theo deadline.
- [ ] DB transactions/ACK/flush được xử lý theo semantics thật.
- [ ] Không ACK queue job trước khi hoàn tất side effect nếu có nguy cơ mất job.
- [ ] Có idempotency/retry/reconciliation cho crash bất ngờ.
- [ ] Có hard shutdown deadline ngắn hơn stop grace được duyệt.
- [ ] Log shutdown không chứa token/PII/password.
- [ ] Test shutdown khi không có tải và khi có tải.
- [ ] Test process bị kill/OOM recovery trên môi trường lab.

### 24.2 Checklist cho Compose/Swarm/proxy

- [ ] Biết Compose recreate khác Swarm rolling update.
- [ ] Không dùng `docker compose restart` làm lệnh cập nhật image.
- [ ] `stop_grace_period` và `stop_signal` phản ánh app behavior.
- [ ] Healthcheck có ý nghĩa, không đồng nhất với external readiness gate.
- [ ] Có pre-drain/traffic removal ở LB/proxy khi SLO yêu cầu.
- [ ] Với start-first, có CPU/RAM và compatibility cho v1/v2 cùng tồn tại.
- [ ] Với host-published fixed port, đã xét conflict khi start-first.
- [ ] Với stateful service, dùng upgrade procedure riêng, không áp rolling stateless mù quáng.
- [ ] Có rollback hoặc fix-forward plan và backup/data migration review.
- [ ] Mỗi node có thể pull image digest đúng platform.
- [ ] Có metrics về in-flight work, stop duration, 5xx và restarts.
- [ ] Không xóa DB volumes khi triển khai.
- [ ] Có giới hạn timeouts cho app, LB, CI và deployment phù hợp.
- [ ] Đã test node/task failure và đường hồi phục đúng environment.
- [ ] Release record ghi image digest, version, migration và kết quả nghiệm thu.

### 24.3 Câu hỏi tự kiểm tra

1. **Graceful shutdown là gì?** App dừng nhận công việc mới, xử lý/khôi phục việc đang chạy và thoát trong thời hạn đã xác định.
2. **Vì sao build/pull image v2 chưa làm container v1 dùng code mới?** Container gắn với image khi được tạo; cần recreate/rollout.
3. **`docker compose restart` có tự nhận image mới không?** Không; restart container hiện tại.
4. **Tín hiệu stop mặc định thường là gì với Linux Docker container?** `SIGTERM` nếu không cấu hình stop signal khác.
5. **Sau timeout Docker có thể làm gì?** Gửi signal cưỡng bức như `SIGKILL` để kết thúc container.
6. **Vì sao `docker kill` không thích hợp cho rollout bình thường?** Không cho ứng dụng chạy cleanup mềm thông thường khi dùng SIGKILL.
7. **PID 1 ảnh hưởng gì?** Tín hiệu stop đến process chính; wrapper/PID 1 behavior quyết định app có nhận/handle signal đúng không.
8. **Tại sao Dockerfile exec-form tốt cho app một process?** Giảm lớp shell trung gian có thể làm mất signal forwarding.
9. **Entrypoint shell dùng `exec` có tác dụng gì?** Thay shell bằng app process, giúp truyền tín hiệu/exit status đúng.
10. **`init: true` tự đợi DB transactions xong không?** Không; nó hỗ trợ signal forwarding/reaping, app phải xử lý nghiệp vụ.
11. **`STOPSIGNAL` khác `stop_grace_period` như thế nào?** Một cái chỉ định signal, cái kia giới hạn thời gian stop mềm.
12. **Vì sao đặt grace 60 giây không bảo đảm request 30 giây hoàn tất?** LB/CI timeout, readiness, app signal handler, tài nguyên và crash có thể can thiệp.
13. **Readiness khác liveness thế nào?** Readiness chỉ app nên nhận việc mới hay không, liveness kiểm tra process có còn hoạt động lành mạnh không.
14. **Healthcheck Compose có tự gỡ backend khỏi external LB không?** Không.
15. **Khi app đặt ready=false ngay lúc SIGTERM, LB có ngừng route tức thì không?** Không chắc; có probe interval/propagation delay.
16. **Tại sao nên có pre-drain trước SIGTERM?** Ngừng traffic mới tới backend cũ trước khi listener đóng.
17. **Có thể giữ WebSocket sau process exit không?** Không; cần close/reconnect/resume protocol.
18. **HTTP keep-alive có thể ảnh hưởng shutdown không?** Có; idle/active connections cần xử lý đúng.
19. **Vì sao POST retry có thể tạo bản ghi trùng?** Server có thể commit trước khi response bị mất; client không biết và gửi lại.
20. **Idempotency key giúp gì?** Dedupe một hành động nghiệp vụ khi request được retry.
21. **Worker queue cần làm gì trước khi stop?** Ngừng fetch, hoàn tất/ACK hoặc requeue jobs, đóng consumer theo semantics.
22. **ACK trước khi ghi DB có nguy cơ gì?** Mất job nếu process chết sau ACK nhưng trước side effect.
23. **ACK sau commit có nguy cơ gì?** Job có thể được giao lại, cần idempotency.
24. **Stop grace có thay crash safety không?** Không; OOM/kill/power failure vẫn có thể làm process mất đột ngột.
25. **Một replica Compose có tự zero-downtime khi `up` recreate không?** Không; thường có khoảng gián đoạn.
26. **`docker compose build` có thay container đang phục vụ không?** Không; cần `up`/recreate theo model.
27. **`docker compose pull` có thay `build` của app tự build không?** Không.
28. **Tại sao không dùng `down --volumes` để deploy DB app?** Có thể xóa volumes dữ liệu.
29. **Swarm stop-first nghĩa là gì?** Dừng old task trước khi tạo replacement trong update group.
30. **Swarm start-first nghĩa là gì?** Tạo replacement trước khi dừng old task.
31. **start-first có tự đảm bảo LB business readiness không?** Không.
32. **Vì sao start-first có thể thiếu resources?** Old và new tasks cùng chiếm CPU/RAM trong overlap.
33. **Vì sao host-mode fixed published port dễ xung đột khi start-first?** Old task giữ host port, new task không thể bind cùng port trên node.
34. **`failure_action: rollback` có tự rollback database migration không?** Không.
35. **Một v2 healthy có thể vẫn là regression không?** Có, probe có thể không bao phủ business/API.
36. **Rollback image có thể bất khả thi khi nào?** Khi schema, events, credentials hoặc data formats đã thay đổi không tương thích.
37. **Expand-contract giúp gì?** Cho v1/v2 cùng tồn tại trong cửa sổ migration có kiểm soát.
38. **Scheduled job nào dễ chạy trùng khi start-first?** Cron/background scheduler trong cả old và new replicas nếu thiếu leader/deduplication.
39. **Exit code 137 có luôn là Docker stop timeout không?** Không; có thể là OOM hoặc SIGKILL từ nguyên nhân khác.
40. **Cách xác minh OOM?** Xem `State.OOMKilled`, kernel/container events và resource metrics.
41. **Lab Node dùng `server.close()` nhằm mục đích gì?** Ngừng accept connections mới, đợi in-flight HTTP requests trong giới hạn.
42. **Lab Compose có bao nhiêu giây grace và app hard deadline?** Compose 30 giây, app deadline 20 giây, slow request 12 giây.
43. **Tại sao cần build v2 trước khi bắt đầu request chậm?** Tách thời gian build image khỏi thời điểm stop v1 để quan sát drain.
44. **`docker service ps --no-trunc` dùng khi nào?** Xem task status/errors khi Swarm rolling update.
45. **Tại sao không chỉ đọc image tag?** Tag có thể mutable, cần digest/source-of-truth và runtime verification.
46. **External LB nhận traffic qua Swarm ingress có biết trực tiếp từng task không?** Không nhất thiết; phụ thuộc kiến trúc LB/routing mesh.
47. **Vì sao monitor timeout của Swarm không bằng business QA?** Nó theo cơ chế task failures/update health, không hiểu mọi lỗi nghiệp vụ.
48. **Khi nào fix-forward có thể tốt hơn rollback?** Khi rollback vi phạm schema/data compatibility hoặc tái đưa security bug nghiêm trọng.
49. **Tiêu chí đóng deployment ticket là gì?** Phiên bản/digest đúng đang phục vụ, công việc cũ an toàn, errors/latency đáp ứng SLO, đủ bằng chứng khôi phục.
50. **Thông điệp trọng tâm của bài là gì?** **Thay phiên bản phải phối hợp traffic/drain, signal/grace, data correctness và chính sách rollout/rollback; không chỉ thay image tag hay restart container.**

**Ghi nhớ:** **Dừng mềm là một giao thức giữa Docker Engine, process và hệ thống điều phối traffic/work**: nhận stop signal, ngừng nhận request/job mới, hoàn tất hoặc cho phép phục hồi công việc đang xử lý, đóng resources và thoát **trước stop deadline**. Sử dụng exec-form/PID 1 phù hợp, `stop_grace_period` đủ nhưng có giới hạn, readiness thật và pre-drain ở load balancer. **Docker Compose recreate một container không mặc định zero-downtime**; Swarm có `start-first`/`stop-first` và rolling update nhưng vẫn cần đủ tài nguyên, compatibility v1/v2, health/business gates và kế hoạch rollback/fix-forward. Hãy đo **in-flight work, shutdown duration, HTTP errors, queue state và runtime image digest**; bảo vệ dữ liệu/volumes và đừng dùng `docker kill` hay prune để giải quyết một deployment lỗi mà chưa phân tích nguyên nhân.

